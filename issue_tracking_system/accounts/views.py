from urllib.parse import quote, urlparse

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.shortcuts import render, redirect
from django.urls import reverse

from .decorators import session_login_required
from .models import User
from projects.models import Project
from issues.models import Issue
from task.models import Task


def _safe_next_url(request):
    """Return a local URL to resume after login, or an empty string."""
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if (
        next_url.startswith('/')
        and not next_url.startswith('//')
        and '\\' not in next_url
        and not urlparse(next_url).netloc
    ):
        return next_url
    return ''


def _login_url_with_next(next_url):
    login_url = reverse('login')
    if next_url:
        return f'{login_url}?next={quote(next_url, safe="/")}'
    return login_url


def register(request):
    next_url = _safe_next_url(request)

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        role = 'Developer'
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        context = {
            'full_name': full_name,
            'email': email,
            'next': next_url,
        }

        error = None

        if not full_name or not email or not password or not confirm_password:
            error = 'Please fill in all fields.'
        elif len(full_name) > 100:
            error = 'Full name must be 100 characters or fewer.'
        elif password != confirm_password:
            error = 'Passwords do not match.'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters long.'
        else:
            try:
                validate_email(email)
            except ValidationError:
                error = 'Please enter a valid email address.'

            if error is None and User.objects.filter(email__iexact=email).exists():
                error = 'An account with this email already exists.'

        if error is not None:
            messages.error(request, error)
            return render(request, 'register.html', context)

        User.objects.create(
            full_name=full_name,
            email=email,
            password=make_password(password),
            role=role,
        )
        messages.success(
            request,
            'Your account has been created. Please sign in.'
        )
        return redirect(_login_url_with_next(next_url))

    return render(request, 'register.html', {'next': next_url})


def login(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        context = {'email': email, 'next': _safe_next_url(request)}

        if not email or not password:
            messages.error(request, 'Please enter both email and password.')
            return render(request, 'login.html', context)

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'login.html', context)

        if not user.is_active:
            messages.error(request, 'This account has been deactivated. Please contact your administrator.')
            return render(request, 'login.html', context)

        # Check hashed password or plaintext fallback
        is_valid = check_password(password, user.password) or (user.password == password)
        if not is_valid:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'login.html', context)

        # Store user details in session
        request.session['user_id'] = user.user_id
        request.session['user_name'] = user.full_name
        request.session['user_email'] = user.email
        request.session['user_role'] = user.role

        messages.success(request, f'Welcome back, {user.full_name}!')

        # Return to the page the visitor originally asked for, when safe.
        next_url = _safe_next_url(request)
        if next_url:
            return redirect(next_url)

        # Role-based redirection
        if user.role in ['Developer', 'Tester']:
            return redirect('tasks')
        elif user.role == 'Admin':
            return redirect('admin_dashboard')
        else:
            return redirect('dashboard')

    return render(request, 'login.html', {'next': _safe_next_url(request)})


def logout(request):
    request.session.flush()
    messages.info(request, 'You have been successfully signed out.')
    return redirect('login')


@session_login_required
def dashboard(request):
    total_projects = Project.objects.count()
    active_projects_qs = Project.objects.filter(status__in=['In Progress', 'Active', 'Completed']).select_related('manager')
    open_issues = Issue.objects.filter(status__in=['Open', 'In Progress']).count()
    completed_tasks = Task.objects.filter(status__in=['Done', 'Completed', 'Closed']).count()
    total_members = User.objects.count()

    recent_tasks = Task.objects.select_related('assigned_to', 'project').order_by('-created_at')[:6]
    recent_issues = Issue.objects.select_related('assigned_to', 'project', 'reported_by').order_by('-created_at')[:6]
    all_projects = Project.objects.all().select_related('manager')

    project_progress = []
    for project in active_projects_qs:
        if project.status == 'Completed':
            project_progress.append({
                'project': project,
                'total': 1,
                'done': 1,
                'pct': 100,
                'issues_count': Issue.objects.filter(project=project).count(),
                'open_issues': Issue.objects.filter(project=project, status__in=['Open', 'In Progress']).count(),
            })
            continue
        p_tasks = Task.objects.filter(project=project)
        p_total = p_tasks.count()
        p_done = p_tasks.filter(status__in=['Done', 'Completed', 'Closed']).count()
        if p_total == 0:
            p_issues = Issue.objects.filter(project=project)
            p_total = p_issues.count()
            p_done = p_issues.filter(status__in=['Resolved', 'Closed', 'Done', 'Completed']).count()
        pct = int((p_done / p_total * 100)) if p_total > 0 else 0
        project_issues_count = Issue.objects.filter(project=project).count()
        project_open_issues = Issue.objects.filter(project=project, status__in=['Open', 'In Progress']).count()
        project_progress.append({
            'project': project,
            'total': p_total,
            'done': p_done,
            'pct': pct,
            'issues_count': project_issues_count,
            'open_issues': project_open_issues,
        })

    context = {
        'total_projects': total_projects,
        'active_projects_count': active_projects_qs.count(),
        'open_issues': open_issues,
        'completed_tasks_count': completed_tasks,
        'team_members_count': total_members,
        'recent_tasks': recent_tasks,
        'recent_issues': recent_issues,
        'projects': all_projects,
        'project_progress': project_progress,
    }
    return render(request, 'dashboard.html', context)


PASSWORD_RESET_SALT = 'projecthub.password-reset'
PASSWORD_RESET_MAX_AGE = 60 * 60  # reset links stay valid for one hour


def _build_reset_token(user):
    """Signed, stateless reset token tied to the current password hash."""
    return signing.dumps(
        {'uid': user.user_id, 'fingerprint': user.password[-16:]},
        salt=PASSWORD_RESET_SALT,
    )


def _user_from_reset_token(token):
    data = signing.loads(
        token,
        salt=PASSWORD_RESET_SALT,
        max_age=PASSWORD_RESET_MAX_AGE,
    )
    if not isinstance(data, dict):
        raise signing.BadSignature('Malformed reset token.')
    user = User.objects.filter(user_id=data.get('uid')).first()
    if user is None or user.password[-16:] != data.get('fingerprint'):
        raise signing.BadSignature('Password has changed since the link was issued.')
    return user


def forgot_password(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()

        if not email:
            messages.error(request, 'Please enter your email address.')
            return render(request, 'forgot_password.html', {'email': email})

        # Always show the same confirmation, even for unknown emails, so the
        # form cannot be used to discover which addresses have accounts.
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        reset_link = None

        if user is not None:
            token = _build_reset_token(user)
            reset_link = request.build_absolute_uri(
                reverse('reset_password', args=[token])
            )
            try:
                send_mail(
                    'Reset your ProjectFlow password',
                    (
                        f'Hi {user.full_name},\n\n'
                        'We received a request to reset your ProjectFlow password.\n'
                        'Open this link to choose a new password (valid for 1 hour):\n\n'
                        f'{reset_link}\n\n'
                        "If you didn't request this, you can safely ignore this email."
                    ),
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )
            except Exception:
                messages.error(
                    request,
                    'We could not send the reset email right now. Please try again later.',
                )
                return render(request, 'forgot_password.html', {'email': email})

        return render(request, 'forgot_password.html', {
            'sent': True,
            'email': email,
            # Console email backend is used in development, so surface the link
            # on-screen to keep the flow testable without an inbox.
            'reset_link': reset_link if settings.DEBUG else None,
        })

    return render(request, 'forgot_password.html')


def reset_password(request, token):
    try:
        user = _user_from_reset_token(token)
    except signing.BadSignature:
        return render(request, 'reset_password.html', {'invalid': True}, status=400)

    if request.method == 'POST':
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not password or not confirm_password:
            messages.error(request, 'Please fill in both password fields.')
        elif len(password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        elif password != confirm_password:
            messages.error(request, 'Passwords do not match.')
        else:
            user.password = make_password(password)
            user.save(update_fields=['password'])
            messages.success(
                request,
                'Your password has been reset. Please sign in with your new password.',
            )
            return redirect('login')

    return render(request, 'reset_password.html', {'token': token, 'email': user.email})


