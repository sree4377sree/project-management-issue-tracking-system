from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import session_login_required
from accounts.models import User
from projects.models import Project
from task.models import Task
from issues.models import Issue
from .models import Comment


def _current_user(request):
    user_id = request.session.get('user_id')
    if user_id:
        try:
            return User.objects.get(pk=user_id)
        except (User.DoesNotExist, ValueError, TypeError):
            pass
    return None


@session_login_required
def comments(request):
    user = _current_user(request)

    if request.method == 'POST':
        text = request.POST.get('comment_text', '').strip()
        project_id = request.POST.get('project', '').strip()
        task_id = request.POST.get('task', '').strip()
        issue_id = request.POST.get('issue', '').strip()

        errors = []
        if not text:
            errors.append('Comment text is required.')
        elif not user:
            errors.append('Please sign in to post a comment.')

        task = None
        issue = None

        if not errors:
            if task_id:
                try:
                    task = Task.objects.get(pk=int(task_id))
                except (Task.DoesNotExist, ValueError, TypeError):
                    errors.append('Please select a valid task.')

            if issue_id:
                try:
                    issue = Issue.objects.get(pk=int(issue_id))
                except (Issue.DoesNotExist, ValueError, TypeError):
                    errors.append('Please select a valid issue.')

            if project_id:
                # Validate the selected project exists (kept for form consistency).
                try:
                    Project.objects.get(pk=int(project_id))
                except (Project.DoesNotExist, ValueError, TypeError):
                    errors.append('Please select a valid project.')

        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            Comment.objects.create(
                user=user,
                task=task,
                issue=issue,
                comment_text=text,
            )
            messages.success(request, 'Comment posted successfully.')
            return redirect('comments')

    query = request.GET.get('q', '').strip()
    project_id = request.GET.get('project', '').strip()
    related = request.GET.get('related', '').strip()

    comment_list = (
        Comment.objects.select_related('user', 'task', 'task__project', 'issue', 'issue__project')
        .order_by('-created_at')
    )

    if query:
        comment_list = comment_list.filter(Q(comment_text__icontains=query) | Q(user__full_name__icontains=query))

    if project_id:
        try:
            comment_list = comment_list.filter(
                Q(task__project_id=int(project_id)) | Q(issue__project_id=int(project_id))
            )
        except (ValueError, TypeError):
            project_id = ''

    if related == 'tasks':
        comment_list = comment_list.filter(task__isnull=False)
    elif related == 'issues':
        comment_list = comment_list.filter(issue__isnull=False)

    projects = Project.objects.order_by('project_name')
    tasks = Task.objects.select_related('project').order_by('task_title')
    issues = Issue.objects.select_related('project').order_by('issue_title')

    all_comments = comment_list

    task_activity = Task.objects.select_related('project', 'assigned_to', 'created_by').order_by('-created_at')[:8]
    issue_activity = Issue.objects.select_related('project', 'reported_by', 'assigned_to').order_by('-created_at')[:8]

    context = {
        'comments': all_comments,
        'projects': projects,
        'tasks': tasks,
        'issues': issues,
        'query': query,
        'selected_project': project_id,
        'selected_related': related,
        'task_activity': task_activity,
        'issue_activity': issue_activity,
        'total_comments': all_comments.count(),
        'filters_active': bool(query or project_id or related),
    }
    return render(request, 'comments.html', context)


@session_login_required
def edit_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    user = _current_user(request)
    if not user or comment.user_id != user.user_id:
        messages.error(request, 'You can only edit your own comments.')
        return redirect('comments')

    if request.method == 'POST':
        text = request.POST.get('comment_text', '').strip()
        if not text:
            messages.error(request, 'Comment text is required.')
        else:
            comment.comment_text = text
            comment.save(update_fields=['comment_text', 'updated_at'])
            messages.success(request, 'Comment updated successfully.')
            return redirect('comments')

    return render(request, 'comment_form.html', {'comment': comment})


@session_login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    user = _current_user(request)
    if not user or (comment.user_id != user.user_id and user.role != 'Admin'):
        messages.error(request, 'You are not allowed to delete this comment.')
        return redirect('comments')

    if request.method == 'POST':
        comment.delete()
        messages.success(request, 'Comment deleted successfully.')

    return redirect('comments')