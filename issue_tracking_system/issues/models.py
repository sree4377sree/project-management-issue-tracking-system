from django.db import models
from accounts.models import User
from projects.models import Project
from task.models import Task
# Create your models here.

ROLE_CHOICES = [
    ('Admin', 'Admin'),
    ('Manager', 'Manager'),
    ('HR', 'HR'),
    ('Project Manager', 'Project Manager'),
    ('Developer', 'Developer'),
    ('Tester', 'Tester'),
    ('Client', 'Client'),
]


class Epic(models.Model):
    """High-level feature that groups issues and restricts access by role."""

    epic_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=150, null=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='epics',
        null=True,
        blank=True,
    )
    description = models.TextField(null=True, blank=True)
    # Comma-separated list of roles allowed to view/work on issues in this epic.
    # Empty means visible to everyone.
    allowed_roles = models.CharField(max_length=300, blank=True, default='')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_epics',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'epics'
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def allowed_role_list(self):
        return [r.strip() for r in self.allowed_roles.split(',') if r.strip()]

    def is_visible_to(self, user):
        # No role-based restriction: all issues are visible to everyone.
        return True


class Issue(models.Model):
    PRIORITY_CHOICES = [
        ('Low', 'Low'),
        ('Medium', 'Medium'),
        ('High', 'High'),
        ('Critical', 'Critical'),
    ]
    STATUS_CHOICES = [
        ('Open', 'Open'),
        ('In Progress', 'In Progress'),
        ('Resolved', 'Resolved'),
        ('Closed', 'Closed'),
    ]
    issue_id = models.AutoField(primary_key=True)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='issues')
    task = models.ForeignKey(
        Task,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issues')
    epic = models.ForeignKey(
        Epic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='issues')
    reported_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='reported_issues')
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_issues')
    issue_title = models.CharField(max_length=150, null=False)
    description = models.TextField(null=True, blank=True)
    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='Medium')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Open')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'issues'


class Sprint(models.Model):
    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Completed', 'Completed'),
    ]

    sprint_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, null=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='sprints')
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'sprints'
        ordering = ['-created_at']