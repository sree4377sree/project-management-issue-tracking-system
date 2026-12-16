from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.dateparse import parse_date

from accounts.decorators import session_login_required
from accounts.models import User
from .models import Project


def _parse_project_form(request):
    """Read and validate the project form from a POST request."""
    form = {
        'project_name': request.POST.get('project_name', '').strip(),
        'description': request.POST.get('description', '').strip(),
        'start_date': request.POST.get('start_date', '').strip(),
        'end_date': request.POST.get('end_date', '').strip(),
        'status': request.POST.get('status', 'Not Started').strip(),
        'manager': request.POST.get('manager', '').strip(),
        'priority': request.POST.get('priority', 'Medium').strip(),
        'team_members': request.POST.getlist('team_members'),
    }
    errors = []
    valid_statuses = {value for value, _ in Project.STATUS_CHOICES}
    valid_priorities = {value for value, _ in Project.PRIORITY_CHOICES}

    if not form['project_name']:
        errors.append('Project name is required.')
    elif len(form['project_name']) > 150:
        errors.append('Project name must be 150 characters or fewer.')

    if form['status'] not in valid_statuses:
        errors.append('Please select a valid status.')

    if form['priority'] not in valid_priorities:
        errors.append('Please select a valid priority.')

    manager = None
    if not form['manager']:
        errors.append('Please select a project manager.')
    else:
        try:
            manager = User.objects.get(pk=int(form['manager']))
        except (User.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid project manager.')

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

    return form, errors, manager, start_date, end_date


def _get_team_members():
    return User.objects.order_by('full_name')


# Create your views here.
@session_login_required
def projects(request):
    all_projects = Project.objects.select_related('manager').all()
    return render(request, 'projects.html', {'projects': all_projects})


@session_login_required
def create_project(request):
    managers = User.objects.order_by('full_name')
    team_members = _get_team_members()
    form = {
        'project_name': '',
        'description': '',
        'start_date': '',
        'end_date': '',
        'status': 'Not Started',
        'manager': '',
        'priority': 'Medium',
        'team_members': [],
    }
    errors = []

    if request.method == 'POST':
        form, errors, manager, start_date, end_date = _parse_project_form(request)

        if not errors:
            project = Project.objects.create(
                project_name=form['project_name'],
                description=form['description'] or None,
                start_date=start_date,
                end_date=end_date,
                status=form['status'],
                priority=form['priority'],
                manager=manager,
            )
            if form.get('team_members'):
                from .models import ProjectMember

                members = User.objects.filter(pk__in=form['team_members'])
                ProjectMember.objects.bulk_create(
                    [ProjectMember(project=project, user=u) for u in members],
                    ignore_conflicts=True,
                )
            messages.success(
                request,
                f'Project “{form["project_name"]}” was created successfully.'
            )
            return redirect('projects')

    context = {
        'managers': managers,
        'team_members': team_members,
        'status_choices': Project.STATUS_CHOICES,
        'priority_choices': Project.PRIORITY_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': False,
        'cancel_url': 'projects',
    }
    return render(request, 'create_project.html', context)


@session_login_required
def project_detail(request, project_id):
    project = get_object_or_404(
        Project.objects.select_related('manager'),
        pk=project_id,
    )
    tasks = project.tasks.select_related('assigned_to').all()
    issues = project.issues.select_related('assigned_to').all()
    members = project.members.select_related('user').all()

    context = {
        'project': project,
        'tasks': tasks,
        'issues': issues,
        'members': members,
    }
    return render(request, 'project_detail.html', context)


@session_login_required
def edit_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    managers = User.objects.order_by('full_name')
    team_members = _get_team_members()

    form = {
        'project_name': project.project_name,
        'description': project.description or '',
        'start_date': project.start_date.isoformat() if project.start_date else '',
        'end_date': project.end_date.isoformat() if project.end_date else '',
        'status': project.status,
        'manager': str(project.manager_id),
        'priority': project.priority or 'Medium',
        'team_members': [str(u.user_id) for u in project.members.select_related('user').order_by('user__full_name')],
    }
    errors = []

    if request.method == 'POST':
        form, errors, manager, start_date, end_date = _parse_project_form(request)

        if not errors:
            project.project_name = form['project_name']
            project.description = form['description'] or None
            project.start_date = start_date
            project.end_date = end_date
            project.status = form['status']
            project.priority = form['priority']
            project.manager = manager
            project.save()
            from .models import ProjectMember

            ProjectMember.objects.filter(project=project).delete()
            if form.get('team_members'):
                sel = User.objects.filter(pk__in=form['team_members'])
                ProjectMember.objects.bulk_create(
                    [ProjectMember(project=project, user=u) for u in sel],
                    ignore_conflicts=True,
                )
            messages.success(
                request,
                f'Project “{project.project_name}” was updated successfully.'
            )
            return redirect('project_detail', project_id=project.project_id)

    context = {
        'managers': managers,
        'team_members': team_members,
        'status_choices': Project.STATUS_CHOICES,
        'priority_choices': Project.PRIORITY_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': True,
        'project': project,
        'cancel_url': 'project_detail',
    }
    return render(request, 'create_project.html', context)


@session_login_required
def delete_project(request, project_id):
    project = get_object_or_404(Project, pk=project_id)

    if request.method == 'POST':
        project_name = project.project_name
        project.delete()
        messages.success(
            request,
            f'Project “{project_name}” was deleted.'
        )
        return redirect('projects')

    return redirect('project_detail', project_id=project.project_id)
