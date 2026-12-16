from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date

from accounts.decorators import session_login_required
from accounts.models import User
from projects.models import Project
from .models import Task


def _current_user(request):
    """Return the signed-in user, if the session has one."""
    user_id = request.session.get('user_id')
    if user_id:
        try:
            return User.objects.get(pk=user_id)
        except (User.DoesNotExist, ValueError, TypeError):
            pass
    return None


def _parse_task_form(request):
    """Read and validate the task form from a POST request."""
    form = {
        'task_title': request.POST.get('task_title', '').strip(),
        'description': request.POST.get('description', '').strip(),
        'project': request.POST.get('project', '').strip(),
        'assigned_to': request.POST.get('assigned_to', '').strip(),
        'priority': request.POST.get('priority', 'Medium').strip(),
        'status': request.POST.get('status', 'To Do').strip(),
        'due_date': request.POST.get('due_date', '').strip(),
    }
    errors = []
    valid_priorities = {value for value, _ in Task.PRIORITY_CHOICES}
    valid_statuses = {value for value, _ in Task.STATUS_CHOICES}

    if not form['task_title']:
        errors.append('Task title is required.')
    elif len(form['task_title']) > 150:
        errors.append('Task title must be 150 characters or fewer.')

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

    assigned_to = None
    if form['assigned_to']:
        try:
            assigned_to = User.objects.get(pk=int(form['assigned_to']))
        except (User.DoesNotExist, ValueError, TypeError):
            errors.append('Please select a valid assignee.')

    due_date = None
    if form['due_date']:
        due_date = parse_date(form['due_date'])
        if due_date is None:
            errors.append('Please enter a valid due date.')

    return form, errors, project, assigned_to, due_date


# Create your views here.
@session_login_required
def task(request):
    tasks = Task.objects.select_related('assigned_to', 'project')

    query = request.GET.get('q', '').strip()
    assignee = request.GET.get('assignee', '').strip()
    priority = request.GET.get('priority', '').strip()
    project_id = request.GET.get('project', '').strip()

    if query:
        tasks = tasks.filter(
            Q(task_title__icontains=query) | Q(description__icontains=query)
        )

    if assignee:
        if assignee == 'unassigned':
            tasks = tasks.filter(assigned_to__isnull=True)
        else:
            try:
                tasks = tasks.filter(assigned_to_id=int(assignee))
            except (ValueError, TypeError):
                assignee = ''

    if priority in {value for value, _ in Task.PRIORITY_CHOICES}:
        tasks = tasks.filter(priority=priority)
    else:
        priority = ''

    if project_id:
        try:
            tasks = tasks.filter(project_id=int(project_id))
        except (ValueError, TypeError):
            project_id = ''

    pending = tasks.filter(status='To Do')
    in_progress = tasks.filter(status='In Progress')
    completed = tasks.filter(status__in=['Completed', 'Done'])
    active_count = pending.count() + in_progress.count()

    context = {
        'projects': Project.objects.order_by('project_name'),
        'users': User.objects.order_by('full_name'),
        'priorities': Task.PRIORITY_CHOICES,
        'tasks': tasks,
        'pending_tasks': pending,
        'in_progress_tasks': in_progress,
        'completed_tasks': completed,
        'active_count': active_count,
        'query': query,
        'selected_assignee': assignee,
        'selected_priority': priority,
        'selected_project': project_id,
        'filters_active': bool(query or assignee or priority or project_id),
        'developer_users': User.objects.filter(role='Developer').order_by('full_name'),
    }
    return render(request, 'task.html', context)


@session_login_required
def task_detail(request, task_id):
    task_item = get_object_or_404(
        Task.objects.select_related('project', 'assigned_to', 'created_by'),
        pk=task_id,
    )
    return render(request, 'task_detail.html', {'task': task_item})


@session_login_required
def create_task(request):
    users = User.objects.order_by('full_name')
    projects = Project.objects.order_by('project_name')
    form = {
        'task_title': '',
        'description': '',
        'project': '',
        'assigned_to': '',
        'priority': 'Medium',
        'status': 'To Do',
        'due_date': '',
    }
    errors = []

    if request.method == 'POST':
        form, errors, project, assigned_to, due_date = _parse_task_form(request)

        if not errors:
            creator = _current_user(request) or project.manager
            Task.objects.create(
                task_title=form['task_title'],
                description=form['description'] or None,
                project=project,
                assigned_to=assigned_to,
                created_by=creator,
                priority=form['priority'],
                status=form['status'],
                due_date=due_date,
            )
            messages.success(
                request,
                f'Task “{form["task_title"]}” was created successfully.'
            )
            return redirect('tasks')

    context = {
        'users': users,
        'projects': projects,
        'priorities': Task.PRIORITY_CHOICES,
        'statuses': Task.STATUS_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': False,
    }
    return render(request, 'task_form.html', context)


@session_login_required
def edit_task(request, task_id):
    task_item = get_object_or_404(Task, pk=task_id)
    users = User.objects.order_by('full_name')
    projects = Project.objects.order_by('project_name')

    form = {
        'task_title': task_item.task_title,
        'description': task_item.description or '',
        'project': str(task_item.project_id),
        'assigned_to': str(task_item.assigned_to_id or ''),
        'priority': task_item.priority,
        'status': task_item.status,
        'due_date': task_item.due_date.isoformat() if task_item.due_date else '',
    }
    errors = []

    if request.method == 'POST':
        form, errors, project, assigned_to, due_date = _parse_task_form(request)

        if not errors:
            task_item.task_title = form['task_title']
            task_item.description = form['description'] or None
            task_item.project = project
            task_item.assigned_to = assigned_to
            task_item.priority = form['priority']
            task_item.status = form['status']
            task_item.due_date = due_date
            task_item.save()
            messages.success(
                request,
                f'Task “{task_item.task_title}” was updated successfully.'
            )
            return redirect('task_detail', task_id=task_item.task_id)

    context = {
        'task': task_item,
        'users': users,
        'projects': projects,
        'priorities': Task.PRIORITY_CHOICES,
        'statuses': Task.STATUS_CHOICES,
        'form': form,
        'errors': errors,
        'is_edit': True,
    }
    return render(request, 'task_form.html', context)


@session_login_required
def delete_task(request, task_id):
    task_item = get_object_or_404(Task, pk=task_id)

    if request.method == 'POST':
        title = task_item.task_title
        task_item.delete()
        messages.success(request, f'Task “{title}” was deleted.')
        return redirect('tasks')

    return redirect('task_detail', task_id=task_item.task_id)
