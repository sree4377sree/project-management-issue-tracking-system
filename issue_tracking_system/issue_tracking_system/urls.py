"""
URL configuration for issue_tracking_system project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts.views import login, logout, register, dashboard, forgot_password, reset_password
from dashboard.views import (
    home,
    admin_dashboard,
    admin_users,
    admin_user_detail,
    admin_user_edit,
    admin_user_delete,
    role_permissions,
    search,
    reports,
    notifications,
    profile,
    team,
    help,
    excel_export,
)
from comments.views import comments, edit_comment, delete_comment
from projects.views import projects, create_project, project_detail, edit_project, delete_project
from issues.views import (
    issues,
    issue_detail,
    epic_list,
    create_issue,
    edit_issue,
    delete_issue,
    create_sprint,
    complete_sprint,
    update_issue_status,
)
from task.views import task, create_task, task_detail, edit_task, delete_task


urlpatterns = [
   path('', home, name='home'),
   path('admin/', admin.site.urls),
   path('login/', login, name='login'),
   path('logout/', logout, name='logout'),
   path('register/', register, name='register'),
   path('forgot-password/', forgot_password, name='forgot_password'),
   path('reset-password/<str:token>/', reset_password, name='reset_password'),
   path('dashboard/', dashboard, name='dashboard'),
   path('search/', search, name='search'),
   path('comments/', comments, name='comments'),
   path('comment/<int:comment_id>/edit/', edit_comment, name='edit_comment'),
   path('comment/<int:comment_id>/delete/', delete_comment, name='delete_comment'),
   path('reports/', reports, name='reports'),
  path('reports/export/', excel_export, name='excel_export'),
   path('notifications/', notifications, name='notifications'),
   path('profile/', profile, name='profile'),
   path('team/', team, name='team'),
   path('help/', help, name='help'),
   path('sprint-board/', issues, name='sprint_board'),
   path('dashboard/admin/', admin_dashboard, name='admin_dashboard'),
   path('dashboard/admin/users/', admin_users, name='admin_users'),
   path('dashboard/admin/users/<int:user_id>/', admin_user_detail, name='admin_user_detail'),
   path('dashboard/admin/users/<int:user_id>/edit/', admin_user_edit, name='admin_user_edit'),
   path('dashboard/admin/users/<int:user_id>/delete/', admin_user_delete, name='admin_user_delete'),
   path('dashboard/admin/roles/', role_permissions, name='role_permissions'),
   path('projects/', projects, name='projects'),
   path('project/', create_project, name='create_project'),
   path('project/<int:project_id>/', project_detail, name='project_detail'),
   path('project/<int:project_id>/edit/', edit_project, name='edit_project'),
   path('project/<int:project_id>/delete/', delete_project, name='delete_project'),
   path('issues/', issues, name='issues'),
   path('epics/', epic_list, name='epic_list'),
   path('issue/new/', create_issue, name='create_issue'),
   path('issue/<int:issue_id>/', issue_detail, name='issue_detail'),
   path('issue/<int:issue_id>/edit/', edit_issue, name='edit_issue'),
   path('issue/<int:issue_id>/delete/', delete_issue, name='delete_issue'),
   path('issue/<int:issue_id>/status/', update_issue_status, name='update_issue_status'),
   path('sprint/new/', create_sprint, name='create_sprint'),
   path('sprint/<int:sprint_id>/complete/', complete_sprint, name='complete_sprint'),
   path('tasks/', task, name='tasks'),
   path('task/new/', create_task, name='create_task'),
   path('task/<int:task_id>/', task_detail, name='task_detail'),
   path('task/<int:task_id>/edit/', edit_task, name='edit_task'),
   path('task/<int:task_id>/delete/', delete_task, name='delete_task'),
   path('api/', include('accounts.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
