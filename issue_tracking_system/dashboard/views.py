
from django.http import Http404
from django.shortcuts import render, redirect
from django.apps import apps
from django.contrib import messages
from django.db.models import Q

from accounts.decorators import session_login_required
from accounts.models import (
    User,
    RolePermission,
    PERMISSION_CATALOG,
    DEFAULT_ROLE_PERMISSIONS,
    ensure_role_permissions,
)
from projects.models import Project
from task.models import Task
from issues.models import Issue


# Presentation metadata for each role shown in the governance matrix.
ROLE_META = {
    'Admin': {
        'icon': 'admin_panel_settings',
        'badge': 'Root Admin',
        'description': 'Full system control, user provisioning, global settings and audit logs.',
        'reports_to': 'Executive Sponsor / Director',
        'responsibilities': [
            'Configure global settings, licensing and system integrations',
            'Provision, deactivate and audit user accounts',
            'Define roles and grant or revoke permissions',
            'Review audit logs, security alerts and access requests',
            'Approve backups, upgrades and incident response',
        ],
    },
    'Manager': {
        'icon': 'supervisor_account',
        'badge': 'Operations',
        'description': 'Team oversight, approvals and cross-project reporting.',
        'reports_to': 'Admin / Department Head',
        'responsibilities': [
            'Allocate capacity and team members across projects',
            'Approve timelines, scope changes and operational budgets',
            'Cross-project status reporting and escalation handling',
            'Track delivery health: milestones, risks and dependencies',
            'Coach delivery teams and review performance',
        ],
    },
    'HR': {
        'icon': 'badge',
        'badge': 'People Ops',
        'description': 'People directory, onboarding and account lifecycle management.',
        'reports_to': 'Admin / Head of People',
        'responsibilities': [
            'Onboarding and offboarding: account creation and deprovisioning',
            'Maintain the employee directory, records and org structure',
            'Leave, attendance, training and compliance tracking',
            'Process role changes and access requests on transfers/exits',
            'Support managers with staffing and capacity planning',
        ],
    },
    'Project Manager': {
        'icon': 'assignment_ind',
        'badge': 'Delivery Lead',
        'description': 'Project creation, task assignment, sprint management and reporting.',
        'reports_to': 'Manager / Portfolio Lead',
        'responsibilities': [
            'Plan projects: scope, schedule, budget and resources',
            'Run sprint planning, stand-ups and retrospectives',
            'Assign tasks, balance workload and remove blockers',
            'Communicate status, risks and milestones to stakeholders',
            'Approve deliverables and close projects',
        ],
    },
    'Developer': {
        'icon': 'code',
        'badge': 'Engineering',
        'description': 'Task updates, bug fixes, code linkage and comment collaboration.',
        'reports_to': 'Project Manager / Tech Lead',
        'responsibilities': [
            'Build, test and document features',
            'Fix defects and link pull requests to tasks and issues',
            'Keep task status and the sprint board up to date',
            'Participate in code reviews and estimation',
            'Flag blockers and technical risks early',
        ],
    },
    'Tester': {
        'icon': 'checklist_rtl',
        'badge': 'Quality Assurance',
        'description': 'Bug reporting, test suites creation, defect verification and issue triage.',
        'reports_to': 'Project Manager / QA Lead',
        'responsibilities': [
            'Create test plans, cases and regression suites',
            'Execute tests and file defects with reproduction steps',
            'Verify fixes and sign off releases for quality',
            'Triage issues and manage severity/priority',
            'Report test coverage and quality trends',
        ],
    },
    'Client': {
        'icon': 'visibility',
        'badge': 'External Stakeholder',
        'description': 'Read-only project progress, milestone dashboards and approvals.',
        'reports_to': 'Account Manager / Project Manager',
        'responsibilities': [
            'Review milestones and progress in read-only dashboards',
            'Provide timely feedback, change requests and clarifications',
            'Approve deliverables and give UAT sign-off',
            'Raise business priorities and issues from the client side',
            'Escalate concerns to the project manager',
        ],
    },
}


def _require_admin(request):
    """Return (admin_user, None) or (None, redirect_response)."""
    user_id = request.session.get('user_id')
    if not user_id:
        return None, redirect('login')
    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return None, redirect('login')
    if user.role != 'Admin':
        return None, redirect('dashboard')
    return user, None


# Home Page
@session_login_required
def home(request):
    return render(request, 'home.html')


# Normal Dashboard
@session_login_required
def dashboard(request):
    projects = Project.objects.all().select_related('manager')
    tasks = Task.objects.all().select_related('project', 'assigned_to')
    issues = Issue.objects.all().select_related('project', 'assigned_to')

    total_projects = projects.count()
    open_issues = issues.filter(status__in=['Open', 'In Progress']).count()
    completed_tasks_count = tasks.filter(status__in=['Done', 'Completed', 'Closed']).count()
    team_members_count = User.objects.filter(
        role__in=['Developer', 'Tester', 'Project Manager', 'Manager', 'HR']
    ).distinct().count() or User.objects.count()

    project_progress = []
    for project in projects:
        p_tasks = tasks.filter(project=project)
        p_total = p_tasks.count()
        p_done = p_tasks.filter(status__in=['Done', 'Completed', 'Closed']).count()
        if p_total == 0:
            p_issues = issues.filter(project=project)
            p_total = p_issues.count()
            p_done = p_issues.filter(status__in=['Resolved', 'Closed', 'Done', 'Completed']).count()
        pct = int((p_done / p_total * 100)) if p_total > 0 else 0
        project_progress.append({
            'project': project,
            'total': p_total,
            'done': p_done,
            'pct': pct,
        })

    recent_tasks = tasks.order_by('-created_at')[:5]
    recent_issues = issues.order_by('-created_at')[:5]

    context = {
        'total_projects': total_projects,
        'open_issues': open_issues,
        'completed_tasks_count': completed_tasks_count,
        'team_members_count': team_members_count,
        'project_progress': project_progress,
        'recent_tasks': recent_tasks,
        'recent_issues': recent_issues,
    }
    return render(request, 'dashboard.html', context)


# Global Search
@session_login_required
def search(request):
    query = request.GET.get('q', '').strip()

    projects = Project.objects.none()
    tasks = Task.objects.none()
    issues = Issue.objects.none()
    project_count = task_count = issue_count = 0

    if query:
        projects = Project.objects.filter(
            Q(project_name__icontains=query) | Q(description__icontains=query)
        ).select_related('manager')
        tasks = Task.objects.filter(
            Q(task_title__icontains=query) | Q(description__icontains=query)
        ).select_related('project', 'assigned_to')
        issues = Issue.objects.filter(
            Q(issue_title__icontains=query) | Q(description__icontains=query)
        ).select_related('project', 'assigned_to')

        project_count = projects.count()
        task_count = tasks.count()
        issue_count = issues.count()

        projects = projects[:20]
        tasks = tasks[:20]
        issues = issues[:20]

    context = {
        'query': query,
        'projects': projects,
        'tasks': tasks,
        'issues': issues,
        'project_count': project_count,
        'task_count': task_count,
        'issue_count': issue_count,
        'total_results': project_count + task_count + issue_count,
    }
    return render(request, 'search_results.html', context)


# Profile Page
@session_login_required
def profile(request):
    return render(request, 'profile.html')


# Team Page
@session_login_required
def team(request):
    users = User.objects.all().order_by('full_name')
    return render(request, 'team.html', {'users': users})


# Help Page
@session_login_required
def help(request):
    return render(request, 'help.html')


# Admin Dashboard
@session_login_required
def admin_dashboard(request):

    user_id = request.session.get('user_id')

    if not user_id:
        return redirect('login')

    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')

    if user.role != 'Admin':
        return redirect('dashboard')

    total_issues = Issue.objects.count()
    recent_users = User.objects.order_by('-created_at')[:5]

    role_matrix, role_counts = _build_role_matrix()

    active_users = User.objects.filter(is_active=True).count()
    inactive_users = User.objects.filter(is_active=False).count()

    from comments.models import Comment
    total_comments = Comment.objects.count()
    recent_comments = (
        Comment.objects.select_related('user', 'task', 'issue')
        .order_by('-created_at')[:6]
    )

    notification_count = Issue.objects.filter(status='Open').count() + Task.objects.filter(status='To Do').count()

    context = {
        'total_users': User.objects.count(),
        'active_users': active_users,
        'inactive_users': inactive_users,
        'active_pct': int(active_users / User.objects.count() * 100) if User.objects.count() else 0,
        'total_projects': Project.objects.count(),
        'completed_projects': Project.objects.filter(status='Completed').count(),
        'total_tasks': Task.objects.count(),
        'pending_tasks': Task.objects.filter(status='To Do').count(),
        'total_issues': total_issues,
        'open_issues': Issue.objects.filter(status='Open').count(),
        'resolved_issues': Issue.objects.filter(status__in=['Resolved', 'Closed']).count(),
        'total_roles': len(User.ROLE_CHOICES),
        'role_counts': role_counts,
        'role_matrix': role_matrix,
        'recent_users': recent_users,
        'users': User.objects.all().order_by('-created_at'),
        'total_comments': total_comments,
        'recent_comments': recent_comments,
        'notification_count': notification_count,
    }

    return render(request, 'admin_dashboard.html', context)


# Admin User Management
@session_login_required
def admin_users(request):

    user_id = request.session.get('user_id')

    if not user_id:
        return redirect('login')

    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')

    if user.role != 'Admin':
        return redirect('dashboard')

    users = User.objects.all().order_by('-created_at')

    return render(request, 'admin_users.html', {
        'users': users,
        'role_counts': {role: User.objects.filter(role=role).count() for role, _ in User.ROLE_CHOICES},
    })


@session_login_required
def admin_user_detail(request, user_id):
    admin_id = request.session.get('user_id')
    if not admin_id:
        return redirect('login')
    try:
        admin_user = User.objects.get(user_id=admin_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')
    if admin_user.role != 'Admin':
        return redirect('dashboard')
    try:
        target = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        raise Http404('User not found')
    return render(request, 'admin_user_detail.html', {'u': target})


@session_login_required
def admin_user_edit(request, user_id):
    admin_id = request.session.get('user_id')
    if not admin_id:
        return redirect('login')
    try:
        admin_user = User.objects.get(user_id=admin_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')
    if admin_user.role != 'Admin':
        return redirect('dashboard')
    try:
        target = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        raise Http404('User not found')

    if request.method == 'POST':
        target.full_name = request.POST.get('full_name', target.full_name).strip() or target.full_name
        target.email = request.POST.get('email', target.email).strip() or target.email
        role = request.POST.get('role')
        if role in [r for r, _ in User.ROLE_CHOICES]:
            target.role = role
        target.is_active = request.POST.get('is_active') == 'on'
        target.save()
        return redirect('admin_users')

    return render(request, 'admin_user_edit.html', {
        'u': target,
        'roles': [r for r, _ in User.ROLE_CHOICES],
    })


def _build_role_matrix():
    """Build the 7-role matrix: members, enabled permissions and responsibilities."""
    ensure_role_permissions()
    permission_labels = dict(PERMISSION_CATALOG)
    enabled_by_role = {}
    for rp in RolePermission.objects.filter(enabled=True):
        enabled_by_role.setdefault(rp.role, []).append(rp.permission_key)

    role_counts = {role: User.objects.filter(role=role).count() for role, _ in User.ROLE_CHOICES}
    matrix = []
    for role, label in User.ROLE_CHOICES:
        meta = ROLE_META.get(role, {
            'icon': 'person',
            'badge': 'Role',
            'description': 'Standard system role.',
            'reports_to': 'Managerial chain',
            'responsibilities': ['Standard access as configured for this role.'],
        })
        keys = enabled_by_role.get(role, [])
        matrix.append({
            'role': role,
            'label': label,
            'count': role_counts.get(role, 0),
            'permission_count': len(keys),
            'permissions': [permission_labels.get(k, k) for k in keys],
            'icon': meta['icon'],
            'badge': meta['badge'],
            'description': meta['description'],
            'reports_to': meta['reports_to'],
            'responsibilities': meta['responsibilities'],
        })
    return matrix, role_counts


def _user_deletion_blockers(user):
    """Return (blockers, total) for records that prevent hard-deleting this user."""
    from projects.models import Project
    from task.models import Task
    from issues.models import Issue

    blockers = []

    def add(qs, url_name, label_fn):
        for obj in qs:
            blockers.append({
                'url_name': url_name,
                'pk': obj.pk,
                'label': label_fn(obj),
            })

    add(Project.objects.filter(manager=user).order_by('project_id'),
        'project_detail', lambda p: f'Project: {p.project_name}')
    add(Task.objects.filter(created_by=user).order_by('task_id'),
        'task_detail', lambda t: f'Task #{t.task_id}: {t.task_title}')
    add(Issue.objects.filter(reported_by=user).order_by('issue_id'),
        'issue_detail', lambda i: f'Issue #{i.issue_id}: {i.issue_title}')

    total = len(blockers)
    return blockers[:20], total


@session_login_required
def admin_user_delete(request, user_id):
    admin_user, response = _require_admin(request)
    if response:
        return response

    try:
        target = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        raise Http404('User not found')

    is_self = target.user_id == admin_user.user_id
    blockers, blockers_total = _user_deletion_blockers(target)

    if request.method == 'POST':
        action = request.POST.get('action', 'delete')

        if is_self:
            messages.error(request, 'You cannot delete or deactivate your own administrator account.')
            return redirect('admin_users')

        if action == 'deactivate':
            target.is_active = False
            target.save(update_fields=['is_active'])
            messages.success(request, f'{target.full_name} has been deactivated and can no longer sign in.')
            return redirect('admin_users')

        if blockers_total:
            messages.error(
                request,
                'This user created or reported records, so permanent deletion is not allowed. Deactivate the account instead.',
            )
            return redirect('admin_user_delete', user_id=target.user_id)

        target.delete()
        messages.success(request, f'{target.full_name} was permanently deleted.')
        return redirect('admin_users')

    return render(request, 'admin_user_delete.html', {
        'u': target,
        'blockers': blockers,
        'blockers_total': blockers_total,
        'is_self': is_self,
    })


@session_login_required
def role_permissions(request):
    admin_user, response = _require_admin(request)
    if response:
        return response

    ensure_role_permissions()

    if request.method == 'POST':
        if request.POST.get('action') == 'reset':
            RolePermission.objects.all().delete()
            ensure_role_permissions()
            messages.success(request, 'Role permissions reset to system defaults.')
            return redirect('role_permissions')

        for index, (role, _label) in enumerate(User.ROLE_CHOICES):
            selected = set(request.POST.getlist(f'role__{index}'))
            for key, _perm_label in PERMISSION_CATALOG:
                RolePermission.objects.update_or_create(
                    role=role,
                    permission_key=key,
                    defaults={'enabled': key in selected},
                )
        messages.success(request, 'Role permissions updated successfully.')
        return redirect('role_permissions')

    role_rows = []
    for index, (role, label) in enumerate(User.ROLE_CHOICES):
        enabled = set(
            RolePermission.objects.filter(role=role, enabled=True)
            .values_list('permission_key', flat=True)
        )
        role_rows.append({
            'index': index,
            'role': role,
            'label': label,
            'enabled': enabled,
            'count': User.objects.filter(role=role).count(),
        })

    return render(request, 'admin_role_permissions.html', {
        'role_rows': role_rows,
        'permission_catalog': PERMISSION_CATALOG,
    })


# Generic renderer for the remaining UI screens.
PAGE_TEMPLATES = {
    'project_detail': 'project_detail.html',
    'project_create': 'project_create.html',
    'project_edit': 'project_edit.html',
    'task_detail': 'task_detail.html',
    'task_create': 'task_create.html',
    'issue_detail': 'issue_detail.html',
    'issue_create': 'issue_create.html',
    'team': 'team.html',
    'member_add': 'member_add.html',
    'comments': 'comments.html',
    'reports': 'reports.html',
    'profile': 'profile.html',
    'notifications': 'notifications.html',
    'search': 'search.html',
    'help': 'help.html',
}


def page(request, slug):
    template = PAGE_TEMPLATES.get(slug)
    if not template:
        raise Http404
    return render(request, template)


@session_login_required
def reports(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login')
    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')

    from datetime import date
    from django.db.models import Count

    projects = Project.objects.all().select_related('manager')
    tasks = Task.objects.all().select_related('project', 'assigned_to')
    issues = Issue.objects.all().select_related('project', 'assigned_to', 'reported_by')

    total_projects = projects.count()
    completed_projects = projects.filter(status='Completed').count()
    pending_tasks = tasks.filter(status='To Do').count()
    overdue_tasks = tasks.filter(due_date__lt=date.today()).exclude(status='Completed').count()
    open_issues = issues.filter(status='Open').count()
    resolved_issues = issues.filter(status__in=['Resolved', 'Closed']).count()

    project_filter = request.GET.get('project', '').strip()
    from_date = request.GET.get('from_date', '').strip()
    to_date = request.GET.get('to_date', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if project_filter:
        try:
            pid = int(project_filter)
            projects = projects.filter(project_id=pid)
            tasks = tasks.filter(project_id=pid)
            issues = issues.filter(project_id=pid)
        except (ValueError, TypeError):
            project_filter = ''

    if from_date:
        from django.utils.dateparse import parse_date
        d = parse_date(from_date)
        if d:
            tasks = tasks.filter(created_at__date__gte=d)
            issues = issues.filter(created_at__date__gte=d)
            projects = projects.filter(created_at__date__gte=d)

    if to_date:
        from django.utils.dateparse import parse_date
        d = parse_date(to_date)
        if d:
            tasks = tasks.filter(created_at__date__lte=d)
            issues = issues.filter(created_at__date__lte=d)
            projects = projects.filter(created_at__date__lte=d)

    if status_filter:
        tasks = tasks.filter(status=status_filter)
        issues = issues.filter(status=status_filter)
        projects = projects.filter(status=status_filter)

    project_progress = []
    for project in projects:
        p_tasks = Task.objects.filter(project=project)
        p_issues = Issue.objects.filter(project=project)
        p_task_total = p_tasks.count()
        p_task_done = p_tasks.filter(status__in=['Done', 'Completed', 'Closed']).count()
        p_issue_total = p_issues.count()
        p_issue_done = p_issues.filter(status__in=['Resolved', 'Closed', 'Done', 'Completed']).count()

        # Show ALL projects (including empty ones at 0%) so the progress report
        # matches the Total Projects count
        p_total = p_task_total + p_issue_total
        p_done = p_task_done + p_issue_done
        pct = int((p_done / p_total * 100)) if p_total > 0 else 0
        project_progress.append({
            'project': project,
            'total': p_total,
            'done': p_done,
            'pct': pct,
            'task_total': p_task_total,
            'task_done': p_task_done,
            'issue_total': p_issue_total,
            'issue_done': p_issue_done,
        })

    # Sort by progress descending so most active projects show first
    project_progress.sort(key=lambda x: x['pct'], reverse=True)

    task_status_counts = {s: tasks.filter(status=s).count() for s in ['To Do', 'In Progress', 'Completed']}
    issue_priority_counts = {p: issues.filter(priority=p).count() for p in ['Low', 'Medium', 'High', 'Critical']}
    pending_list = tasks.filter(status='To Do').order_by('due_date')[:10]
    overdue_list = tasks.filter(due_date__lt=date.today()).exclude(status='Completed').order_by('due_date')[:10]
    developer_summary = (
        User.objects.filter(role='Developer')
        .annotate(task_count=Count('assigned_tasks'))
        .order_by('-task_count')[:8]
    )

    role_matrix, _role_counts = _build_role_matrix()
    context = {
        'role_matrix': role_matrix,
        'total_projects': projects.count(),
        'completed_projects': projects.filter(status='Completed').count(),
        'pending_tasks': tasks.filter(status='To Do').count(),
        'overdue_tasks': tasks.filter(due_date__lt=date.today()).exclude(status='Completed').count(),
        'open_issues': issues.filter(status='Open').count(),
        'resolved_issues': issues.filter(status__in=['Resolved', 'Closed']).count(),
        'project_progress': project_progress,
        'task_status_counts': task_status_counts,
        'issue_priority_counts': issue_priority_counts,
        'pending_list': pending_list,
        'overdue_list': overdue_list,
        'developer_summary': developer_summary,
        'projects': Project.objects.all().order_by('project_name'),
        'selected_project': project_filter,
        'from_date': from_date,
        'to_date': to_date,
        'selected_status': status_filter,
    }
    return render(request, 'reports.html', context)




@session_login_required
def excel_export(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login')
    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')

    from datetime import date
    from django.http import HttpResponse
    from django.db.models import Count
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    from issues.models import Issue
    from task.models import Task

    project_filter = request.GET.get('project', '').strip()
    from_date = request.GET.get('from_date', '').strip()
    to_date = request.GET.get('to_date', '').strip()
    status_filter = request.GET.get('status', '').strip()

    projects = Project.objects.all().select_related('manager')
    tasks = Task.objects.all().select_related('project', 'assigned_to')
    issues = Issue.objects.all().select_related('project', 'assigned_to', 'reported_by')

    if project_filter:
        projects = projects.filter(project_name__icontains=project_filter)
        tasks = tasks.filter(project__project_name__icontains=project_filter)
        issues = issues.filter(project__project_name__icontains=project_filter)

    if from_date:
        tasks = tasks.filter(created_at__date__gte=from_date)
        issues = issues.filter(created_at__date__gte=from_date)
        projects = projects.filter(created_at__date__gte=from_date)

    if to_date:
        tasks = tasks.filter(created_at__date__lte=to_date)
        issues = issues.filter(created_at__date__lte=to_date)
        projects = projects.filter(created_at__date__lte=to_date)

    if status_filter:
        tasks = tasks.filter(status=status_filter)
        issues = issues.filter(status=status_filter)

    # === Worksheet 1: Project Progress Report ===
    wb = Workbook()
    ws1 = wb.active
    ws1.title = 'Project Progress'

    headers = ['Project Name', 'Status', 'Progress %', 'Tasks Total', 'Tasks Done', 'Issues Total', 'Issues Done']
    font = Font(bold=True, color='FFFFFF')
    for col, header in enumerate(headers, 1):
        cell = ws1.cell(row=1, column=col, value=header)
        cell.font = font
        cell.fill = PatternFill(start_color='1B3A5C', end_color='1B3A5C', fill_type='solid')

    project_progress = []
    for project in projects:
        p_tasks = Task.objects.filter(project=project)
        p_issues = Issue.objects.filter(project=project)
        p_task_total = p_tasks.count()
        p_task_done = p_tasks.filter(status__in=['Done', 'Completed', 'Closed']).count()
        p_issue_total = p_issues.count()
        p_issue_done = p_issues.filter(status__in=['Resolved', 'Closed', 'Done', 'Completed']).count()

        p_total = p_task_total + p_issue_total
        p_done = p_task_done + p_issue_done
        pct = int((p_done / p_total * 100)) if p_total > 0 else 0

        project_progress.append({
            'project': project,
            'total': p_total,
            'done': p_done,
            'pct': pct,
            'task_total': p_task_total,
            'task_done': p_task_done,
            'issue_total': p_issue_total,
            'issue_done': p_issue_done,
        })

    project_progress.sort(key=lambda x: x['pct'], reverse=True)

    for row_idx, item in enumerate(project_progress, 2):
        ws1.cell(row=row_idx, column=1, value=item['project'].project_name)
        ws1.cell(row=row_idx, column=2, value=item['project'].status)
        ws1.cell(row=row_idx, column=3, value=item['pct'])
        ws1.cell(row=row_idx, column=4, value=item['task_total'])
        ws1.cell(row=row_idx, column=5, value=item['task_done'])
        ws1.cell(row=row_idx, column=6, value=item['issue_total'])
        ws1.cell(row=row_idx, column=7, value=item['issue_done'])

    for col in range(1, 8):
        max_length = 0
        for row in ws1.iter_rows(min_row=1, max_row=len(project_progress) + 1, min_col=col, max_col=col):
            for cell in row:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
        ws1.column_dimensions[get_column_letter(col)].width = min(max_length + 3, 20)

    # === Worksheet 2: Task Status Summary ===
    ws2 = wb.create_sheet('Task Status')
    ws2.cell(row=1, column=1, value='Status').font = font
    ws2.cell(row=1, column=2, value='Count').font = font
    ws2.cell(row=1, column=2).fill = PatternFill(start_color='1B3A5C', end_color='1B3A5C', fill_type='solid')

    task_status_counts = {s: tasks.filter(status=s).count() for s in ['To Do', 'In Progress', 'Completed']}
    for row_idx, (status, count) in enumerate(task_status_counts.items(), 2):
        ws2.cell(row=row_idx, column=1, value=status)
        ws2.cell(row=row_idx, column=2, value=count)

    # === Worksheet 3: Issue Priority Summary ===
    ws3 = wb.create_sheet('Issue Priority')
    ws3.cell(row=1, column=1, value='Priority').font = font
    ws3.cell(row=1, column=2, value='Count').font = font
    ws3.cell(row=1, column=2).fill = PatternFill(start_color='1B3A5C', end_color='1B3A5C', fill_type='solid')

    issue_priority_counts = {p: issues.filter(priority=p).count() for p in ['Low', 'Medium', 'High', 'Critical']}
    for row_idx, (priority, count) in enumerate(issue_priority_counts.items(), 2):
        ws3.cell(row=row_idx, column=1, value=priority)
        ws3.cell(row=row_idx, column=2, value=count)

    # === Worksheet 4: Summary ===
    ws4 = wb.create_sheet('Summary')
    ws4.cell(row=1, column=1, value='Report Summary').font = Font(bold=True, size=14, color='1B3A5C')
    ws4.cell(row=3, column=1, value='Total Projects:').font = Font(size=12)
    ws4.cell(row=3, column=2, value=projects.count()).font = Font(size=12)
    ws4.cell(row=4, column=1, value='Completed Projects:').font = Font(size=12)
    ws4.cell(row=4, column=2, value=projects.filter(status='Completed').count()).font = Font(size=12)
    ws4.cell(row=5, column=1, value='Pending Tasks:').font = Font(size=12)
    ws4.cell(row=5, column=2, value=tasks.filter(status='To Do').count()).font = Font(size=12)
    ws4.cell(row=6, column=1, value='Overdue Tasks:').font = Font(size=12)
    ws4.cell(row=6, column=2, value=tasks.filter(due_date__lt=date.today()).exclude(status='Completed').count()).font = Font(size=12)
    ws4.cell(row=7, column=1, value='Open Issues:').font = Font(size=12)
    ws4.cell(row=7, column=2, value=issues.filter(status='Open').count()).font = Font(size=12)
    ws4.cell(row=8, column=1, value='Resolved Issues:').font = Font(size=12)
    ws4.cell(row=8, column=2, value=issues.filter(status__in=['Resolved', 'Closed']).count()).font = Font(size=12)

    # === Worksheet 5: Roles & Responsibilities ===
    from openpyxl.styles import Alignment
    role_matrix, _role_counts = _build_role_matrix()
    wrap = Alignment(wrap_text=True, vertical='top')
    ws5 = wb.create_sheet('Roles & Responsibilities')
    headers5 = ['Role', 'Function', 'Reports To', 'Members', 'Responsibilities']
    for col, header in enumerate(headers5, 1):
        cell = ws5.cell(row=1, column=col, value=header)
        cell.font = font
        cell.fill = PatternFill(start_color='1B3A5C', end_color='1B3A5C', fill_type='solid')
        cell.alignment = wrap
    for row_idx, role in enumerate(role_matrix, 2):
        ws5.cell(row=row_idx, column=1, value=role['label']).alignment = wrap
        ws5.cell(row=row_idx, column=2, value=role['badge']).alignment = wrap
        ws5.cell(row=row_idx, column=3, value=role['reports_to']).alignment = wrap
        ws5.cell(row=row_idx, column=4, value=role['count']).alignment = wrap
        ws5.cell(row=row_idx, column=5, value='\n'.join('• ' + item for item in role['responsibilities'])).alignment = wrap
        ws5.row_dimensions[row_idx].height = max(90, 18 * len(role['responsibilities']) + 8)
    ws5.column_dimensions['A'].width = 18
    ws5.column_dimensions['B'].width = 22
    ws5.column_dimensions['C'].width = 34
    ws5.column_dimensions['D'].width = 10
    ws5.column_dimensions['E'].width = 110
    ws5.freeze_panes = 'A2'

    filename = 'ProjectFlow_Reports_{}.xlsx'.format(date.today().strftime('%Y%m%d'))
    from io import BytesIO
    buffer = BytesIO()
    wb.save(buffer)
    response = HttpResponse(
        content=buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=' + filename
    return response
@session_login_required
def notifications(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login')
    try:
        user = User.objects.get(user_id=user_id)
    except User.DoesNotExist:
        request.session.flush()
        return redirect('login')

    from issues.models import Issue
    from task.models import Task
    from comments.models import Comment

    items = []

    for t in Task.objects.select_related('project').order_by('-created_at')[:10]:
        items.append({
            'type': 'Task',
            'title': 'Task Assigned',
            'message': f'"{t.task_title}" in {t.project.project_name}',
            'url': f'/task/{t.task_id}/',
            'when': t.created_at,
            'badge': 'New',
        })

    for i in Issue.objects.select_related('project').order_by('-created_at')[:10]:
        items.append({
            'type': 'Issue',
            'title': 'New Issue Reported',
            'message': f'{i.issue_title} — {i.priority} priority',
            'url': f'/issue/{i.issue_id}/',
            'when': i.created_at,
            'badge': 'New',
        })

    for c in Comment.objects.select_related('user').order_by('-created_at')[:10]:
        items.append({
            'type': 'Comment',
            'title': 'New Comment',
            'message': f'{c.user.full_name} commented: "{c.comment_text[:60]}..."',
            'url': '/comments/',
            'when': c.created_at,
            'badge': 'New',
        })

    items.sort(key=lambda x: x['when'], reverse=True)
    items = items[:12]

    return render(request, 'notifications.html', {'notifications': items})
