from django.db import models

# Create your models here.
from django.db import models
class User(models.Model):
    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Manager', 'Manager'),
        ('HR', 'HR'),
        ('Project Manager', 'Project Manager'),
        ('Developer', 'Developer'),
        ('Tester', 'Tester'),
        ('Client', 'Client'),
    ]
    user_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100, null=False)
    email = models.EmailField(max_length=100, unique=True)
    password = models.CharField(max_length=255, null=False)
    role = models.CharField(max_length=50, choices=ROLE_CHOICES)
    is_active = models.BooleanField(default=True, db_column='is_active')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'users'


# Catalogue of permissions that can be granted to a role.
PERMISSION_CATALOG = [
    ('user_provisioning', 'User Provisioning'),
    ('role_configuration', 'Role Configuration'),
    ('audit_logs', 'Audit Logs'),
    ('billing', 'Billing & License'),
    ('system_override', 'Full System Override'),
    ('project_create', 'Project Creation'),
    ('task_assignment', 'Task Assignment'),
    ('sprint_management', 'Sprint Management'),
    ('reporting', 'Reports & Analytics'),
    ('team_management', 'Team Management'),
    ('onboarding', 'Onboarding & HR Records'),
    ('account_lifecycle', 'Account Lifecycle'),
    ('task_updates', 'Task Updates'),
    ('bug_fixes', 'Bug Fixes'),
    ('comment_collaboration', 'Comment Collaboration'),
    ('bug_reporting', 'Bug Reporting'),
    ('test_suites', 'Test Suite Execution'),
    ('issue_triage', 'Issue Triage'),
    ('release_signoff', 'Release Sign-off'),
    ('read_only_visibility', 'Read-Only Visibility'),
    ('approval_signoff', 'Approval Sign-off'),
]

# Permissions a role receives the first time the matrix is initialised.
DEFAULT_ROLE_PERMISSIONS = {
    'Admin': [key for key, _label in PERMISSION_CATALOG],
    'Manager': [
        'project_create', 'task_assignment', 'sprint_management', 'reporting',
        'team_management', 'issue_triage', 'read_only_visibility',
    ],
    'HR': [
        'user_provisioning', 'onboarding', 'account_lifecycle', 'team_management', 'reporting',
    ],
    'Project Manager': [
        'project_create', 'task_assignment', 'sprint_management', 'reporting',
        'team_management', 'approval_signoff',
    ],
    'Developer': [
        'task_updates', 'bug_fixes', 'comment_collaboration', 'reporting',
    ],
    'Tester': [
        'bug_reporting', 'test_suites', 'issue_triage', 'release_signoff', 'comment_collaboration',
    ],
    'Client': [
        'read_only_visibility', 'approval_signoff',
    ],
}


class RolePermission(models.Model):
    role = models.CharField(max_length=50)
    permission_key = models.CharField(max_length=100)
    enabled = models.BooleanField(default=True)

    class Meta:
        db_table = 'role_permissions'
        unique_together = ('role', 'permission_key')

    def __str__(self):
        return f'{self.role}: {self.permission_key}'


def ensure_role_permissions():
    """Create any missing role/permission rows using the default matrix."""
    existing = set(RolePermission.objects.values_list('role', 'permission_key'))
    to_create = []
    for role, _label in User.ROLE_CHOICES:
        defaults = DEFAULT_ROLE_PERMISSIONS.get(role, [])
        for key, _perm_label in PERMISSION_CATALOG:
            if (role, key) not in existing:
                to_create.append(
                    RolePermission(role=role, permission_key=key, enabled=key in defaults)
                )
    if to_create:
        RolePermission.objects.bulk_create(to_create)
