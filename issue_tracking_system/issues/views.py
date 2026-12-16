from datetime import date
import json

from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from accounts.decorators import session_login_required
from accounts.models import User
from projects.models import Project
from task.models import Task
from .models import Issue, Sprint, Epic


def _current_user(request):
    """Return the signed-in user, if the session has one."""
    user_id = request.session.get('user_id')
    if user_id:
        try:
            return User.objects.get(pk=user_id)
        except (User.DoesNotExist, ValueError, TypeError):
            pass
    return None


def _active_sprint():
    return (
        Sprint.objects.select_related('project')
        .filter(status='Active')
        .order_by('-created_at')
        .first()
    )


def _parse_issue_form(request):
    form = {
        'issue_title': request.POST.get('issue_title', '').strip(),
        'description': request.POST.get('description', '').strip(),
        'project': request.POST.get('project', '').strip(),
        'task': request.POST.get('task', '').strip(),
        'epic': request.POST.get('epic', '').strip(),
        'assigned_to': request.POST.get('assigned_to', '').strip(),
        'priority': request.POST.get('priority', 'Medium').strip(),
        'status': request.POST.get('status', 'Open').strip(),
    }
    errors = []
    valid_priorities = {value for value, _ in Issue.PRIORITY_CHOICES}
    valid_statuses = {value for value, _ in Issue.STATUS_CHOICES}

    if not form['issue_title']:
        errors.append('Issue title is required.')
    elif len(form['issue_title']) > 150:
        errors.append('Issue title must be 150 characters or fewer.')

    if form['priority'] not in valid_priorities:
        errors.append('Please select a valid priority.')

    if form['status'] not in valid_statuses:
        errors.append('Please select a valid status.')

    project = None
    if not form['project']:
        errors.append('Please select a project.')
    else:
        try:
            project = Project.objects.get(pk=int(form['project']))
        except (Project.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid project.')

    task = None
    if form['task']:
        try:
            task = Task.objects.get(pk=int(form['task']))
        except (Task.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid task.')

    assigned_to = None
    if form['assigned_to']:
        try:
            assigned_to = User.objects.get(pk=int(form['assigned_to']))
        except (User.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid assignee.')

    epic = None
    if form['epic']:
        try:
            epic = Epic.objects.get(pk=int(form['epic']))
        except (Epic.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid epic.')

    return form, errors, project, task, epic, assigned_to


# Sprint board
@session_login_required
def issues(request):
    issue_list = Issue.objects.select_related(
        'project', 'assigned_to', 'reported_by', 'project__manager', 'task'
    )

    query = request.GET.get('q', '').strip()
    priority = request.GET.get('priority', '').strip()
    assignee = request.GET.get('assignee', '').strip()
    project_id = request.GET.get('project', '').strip()
    manager_id = request.GET.get('manager', '').strip()

    if query:
        issue_list = issue_list.filter(
            Q(issue_title__icontains=query) | Q(description__icontains=query)
        )

    if priority in {value for value, _ in Issue.PRIORITY_CHOICES}:
        issue_list = issue_list.filter(priority=priority)
    else:
        priority = ''

    if assignee:
        if assignee == 'unassigned':
            issue_list = issue_list.filter(assigned_to__isnull=True)
        else:
            try:
                issue_list = issue_list.filter(assigned_to_id=int(assignee))
            except (ValueError, TypeError):
                assignee = ''

    if project_id:
        try:
            issue_list = issue_list.filter(project_id=int(project_id))
        except (ValueError, TypeError):
            project_id = ''

    if manager_id:
        try:
            issue_list = issue_list.filter(project__manager_id=int(manager_id))
        except (ValueError, TypeError):
            manager_id = ''

    # Role-based epic restriction: only show issues whose epic allows the user's role.
    current_user = _current_user(request)
    if current_user is not None and current_user.role != 'Admin':
        allowed_ids = [iss.issue_id for iss in issue_list if iss.epic is None or iss.epic.is_visible_to(current_user)]
        issue_list = issue_list.filter(issue_id__in=allowed_ids)

    active_sprint = _active_sprint()
    current_project = active_sprint.project if active_sprint else Project.objects.first()

    open_issues = issue_list.filter(status='Open')
    in_progress_issues = issue_list.filter(status='In Progress')
    resolved_issues = issue_list.filter(status='Resolved')
    closed_issues = issue_list.filter(status='Closed')

    days_remaining = None
    if active_sprint and active_sprint.end_date:
        days_remaining = (active_sprint.end_date - date.today()).days

    managers = (
        User.objects.filter(managed_projects__isnull=False)
        .distinct()
        .order_by('full_name')
    )

    params = request.GET.copy()
    params.pop('manager', None)
    filter_query = params.urlencode()

    recent_issues = (
        Issue.objects.select_related('project')
        .order_by('-created_at')[:5]
    )
    high_priority_issues = (
        Issue.objects.select_related('project')
        .filter(priority='High')
        .order_by('-created_at')[:5]
    )

    context = {
        'issues': issue_list,
        'open_issues': open_issues,
        'in_progress_issues': in_progress_issues,
        'resolved_issues': resolved_issues,
        'closed_issues': closed_issues,
        'total_issues': issue_list.count(),
        'active_sprint': active_sprint,
        'current_project': current_project,
        'days_remaining': days_remaining,
        'managers': managers,
        'users': User.objects.order_by('full_name'),
        'projects': Project.objects.order_by('project_name'),
        'epics': Epic.objects.order_by('name'),
        'tasks': Task.objects.order_by('task_title'),
        'priorities': Issue.PRIORITY_CHOICES,
        'query': query,
        'selected_priority': priority,
        'selected_assignee': assignee,
        'selected_project': project_id,
        'selected_manager': manager_id,
        'selected_manager_name': next(
            (m.full_name for m in managers if str(m.user_id) == manager_id), ''
        ),
        'filter_query': filter_query,
        'recent_issues': recent_issues,
        'high_priority_issues': high_priority_issues,
        'first_issue': issue_list.first(),
        'filters_active': bool(
            query or priority or assignee or project_id or manager_id
        ),
    }
    return render(request, 'sprint_board.html', context)


@session_login_required
def issue_detail(request, issue_id):
    issue = get_object_or_404(
        Issue.objects.select_related(
            'project', 'task', 'assigned_to', 'reported_by'
        ),
        pk=issue_id,
    )
    return render(request, 'issue_detail.html', {'issue': issue})


@session_login_required
def create_issue(request):
    projects = Project.objects.order_by('project_name')
    users = User.objects.order_by('full_name')
    tasks = Task.objects.select_related('project').order_by('task_title')

    form = {
        'issue_title': '',
        'description': '',
        'project': request.GET.get('project', '').strip(),
        'task': '',
        'assigned_to': '',
        'priority': 'Medium',
        'status': 'Open',
    }
    errors = []

    if request.method == 'POST':
        form, errors, project, task, epic, assigned_to = _parse_issue_form(request)

        if not errors:
            reporter = _current_user(request) or project.manager
            Issue.objects.create(
                issue_title=form['issue_title'],
                description=form['description'] or None,
                project=project,
                task=task,
                epic=epic,
                assigned_to=assigned_to,
                reported_by=reporter,
                priority=form['priority'],
                status=form['status'],
                resolved_at=timezone.now()
                if form['status'] in {'Resolved', 'Closed'}
                else None,
            )
            messages.success(
                request,
                f'Issue “{form["issue_title"]}” was created successfully.',
            )
            return redirect('sprint_board')

    context = {
        'projects': projects,
        'users': users,
        'tasks': tasks,
        'epics': Epic.objects.order_by('name'),
        'priorities': Issue.PRIORITY_CHOICES,
        'statuses': Issue.STATUS_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': False,
    }
    return render(request, 'issue_form.html', context)


@session_login_required
def edit_issue(request, issue_id):
    issue = get_object_or_404(Issue, pk=issue_id)
    projects = Project.objects.order_by('project_name')
    users = User.objects.order_by('full_name')
    tasks = Task.objects.select_related('project').order_by('task_title')

    form = {
        'issue_title': issue.issue_title,
        'description': issue.description or '',
        'project': str(issue.project_id),
        'task': str(issue.task_id or ''),
        'epic': str(issue.epic_id or ''),
        'assigned_to': str(issue.assigned_to_id or ''),
        'priority': issue.priority,
        'status': issue.status,
    }
    errors = []

    if request.method == 'POST':
        form, errors, project, task, epic, assigned_to = _parse_issue_form(request)

        if not errors:
            issue.issue_title = form['issue_title']
            issue.description = form['description'] or None
            issue.project = project
            issue.task = task
            issue.epic = epic
            issue.assigned_to = assigned_to
            issue.priority = form['priority']
            issue.status = form['status']
            if form['status'] in {'Resolved', 'Closed'}:
                issue.resolved_at = issue.resolved_at or timezone.now()
            else:
                issue.resolved_at = None
            issue.save()
            messages.success(
                request,
                f'Issue “{issue.issue_title}” was updated successfully.',
            )
            return redirect('issue_detail', issue_id=issue.issue_id)

    context = {
        'issue': issue,
        'projects': projects,
        'users': users,
        'tasks': tasks,
        'epics': Epic.objects.order_by('name'),
        'priorities': Issue.PRIORITY_CHOICES,
        'statuses': Issue.STATUS_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': True,
    }
    return render(request, 'issue_form.html', context)


@session_login_required
def delete_issue(request, issue_id):
    issue = get_object_or_404(Issue, pk=issue_id)

    if request.method == 'POST':
        title = issue.issue_title
        issue.delete()
        messages.success(request, f'Issue “{title}” was deleted.')
        return redirect('sprint_board')

    return redirect('issue_detail', issue_id=issue.issue_id)


@session_login_required
def create_sprint(request):
    projects = Project.objects.order_by('project_name')
    form = {
        'name': '',
        'project': request.GET.get('project', '').strip(),
        'start_date': '',
        'end_date': '',
    }
    errors = []

    if request.method == 'POST':
        form = {
            'name': request.POST.get('name', '').strip(),
            'project': request.POST.get('project', '').strip(),
            'start_date': request.POST.get('start_date', '').strip(),
            'end_date': request.POST.get('end_date', '').strip(),
        }

        if not form['name']:
            errors.append('Sprint name is required.')
        elif len(form['name']) > 100:
            errors.append('Sprint name must be 100 characters or fewer.')

        project = None
        if not form['project']:
            errors.append('Please select a project.')
        else:
            try:
                project = Project.objects.get(pk=int(form['project']))
            except (Project.DoesNotExist, ValueError, TypeError):
                errors.append('Please select a valid project.')

        start_date = None
        end_date = None

        if form['start_date']:
            start_date = parse_date(form['start_date'])
            if start_date is None:
                errors.append('Please enter a valid start date.')

        if form['end_date']:
            end_date = parse_date(form['end_date'])
            if end_date is None:
                errors.append('Please enter a valid end date.')

        if start_date and end_date and end_date < start_date:
            errors.append('End date cannot be earlier than the start date.')

        if not errors:
            Sprint.objects.filter(status='Active').update(status='Completed')
            Sprint.objects.create(
                name=form['name'],
                project=project,
                start_date=start_date,
                end_date=end_date,
                status='Active',
            )
            messages.success(
                request,
                f'Sprint “{form["name"]}” was created and is now active.',
            )
            return redirect('sprint_board')

    context = {
        'projects': projects,
        'form': form,
        'errors': errors,
    }
    return render(request, 'sprint_form.html', context)


@session_login_required
def complete_sprint(request, sprint_id):
    sprint = get_object_or_404(Sprint, pk=sprint_id)

    if request.method == 'POST':
        sprint.status = 'Completed'
        sprint.save(update_fields=['status'])
        messages.success(
            request,
            f'Sprint “{sprint.name}” was completed.',
        )

    return redirect('sprint_board')


@session_login_required
@require_POST
def update_issue_status(request, issue_id):
    """AJAX endpoint used by the sprint board to move cards between columns."""
    issue = get_object_or_404(Issue, pk=issue_id)

    status = (request.POST.get('status') or '').strip()
    if not status:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            payload = {}
        status = (payload.get('status') or '').strip()

    valid_statuses = {value for value, _ in Issue.STATUS_CHOICES}
    if status not in valid_statuses:
        return JsonResponse({'ok': False, 'error': 'Invalid status.'}, status=400)

    issue.status = status
    if status in {'Resolved', 'Closed'}:
        issue.resolved_at = issue.resolved_at or timezone.now()
    else:
        issue.resolved_at = None
    issue.save(update_fields=['status', 'resolved_at'])

    return JsonResponse({
        'ok': True,
        'issue_id': issue.issue_id,
        'status': issue.status,
    })


@session_login_required
def epic_list(request):
    """List epics and create a new one (with role-based restrictions)."""
    projects = Project.objects.order_by('project_name')
    epics = Epic.objects.select_related('project', 'created_by').order_by('name')
    errors = []

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        project_id = request.POST.get('project', '').strip()
        description = request.POST.get('description', '').strip()
        allowed_roles = request.POST.getlist('allowed_roles')

        if not name:
            errors.append('Epic name is required.')
        project = None
        if project_id:
            try:
                project = Project.objects.get(pk=int(project_id))
            except (Project.DoesNotExist, ValueError, TypeError):
                errors.append('Please select a valid project.')

        if not errors:
            reporter = _current_user(request)
            Epic.objects.create(
                name=name,
                project=project,
                description=description or None,
                allowed_roles=','.join(allowed_roles),
                created_by=reporter,
            )
            messages.success(request, f'Epic "{name}" created successfully.')
            return redirect('epic_list')

    context = {
        'projects': projects,
        'epics': epics,
        'errors': errors,
        'role_choices': [r[0] for r in User.ROLE_CHOICES] if hasattr(User, 'ROLE_CHOICES') else ['Admin', 'Manager', 'HR', 'Project Manager', 'Developer', 'Tester', 'Client'],
        'is_admin': (_current_user(request) is not None and _current_user(request).role == 'Admin'),
    }
    return render(request, 'epic_list.html', context)
