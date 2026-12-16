import datetime
from django.contrib.auth.hashers import make_password
from accounts.models import User
from projects.models import Project
from task.models import Task
from issues.models import Issue

# 1. Ensure Key Demo Users exist
admin_user, _ = User.objects.get_or_create(
    email='admin@projectflow.com',
    defaults={'full_name': 'System Administrator', 'password': make_password('admin123'), 'role': 'Admin'}
)
pm_user, _ = User.objects.get_or_create(
    email='elena@projectflow.com',
    defaults={'full_name': 'Elena Vance', 'password': make_password('pm12345'), 'role': 'Project Manager'}
)
dev_user, _ = User.objects.get_or_create(
    email='marcus@projectflow.com',
    defaults={'full_name': 'Marcus Chen', 'password': make_password('dev12345'), 'role': 'Developer'}
)
qa_user, _ = User.objects.get_or_create(
    email='aria@projectflow.com',
    defaults={'full_name': 'Aria Stark', 'password': make_password('qa12345'), 'role': 'Tester'}
)

print(f"Users created/verified: {admin_user.email}, {pm_user.email}, {dev_user.email}, {qa_user.email}")

# 2. Ensure Projects exist
p1, _ = Project.objects.get_or_create(
    project_name='Phoenix Platform',
    defaults={
        'description': 'Core microservices enterprise management platform',
        'start_date': datetime.date(2026, 10, 14),
        'end_date': datetime.date(2026, 11, 28),
        'status': 'In Progress',
        'manager': pm_user,
    }
)
p2, _ = Project.objects.get_or_create(
    project_name='Zero Trust Auth Engine',
    defaults={
        'description': 'Enterprise identity, OAuth2 refresh rotation and token family rotation backend',
        'start_date': datetime.date(2026, 10, 1),
        'end_date': datetime.date(2026, 11, 15),
        'status': 'In Progress',
        'manager': pm_user,
    }
)
p3, _ = Project.objects.get_or_create(
    project_name='Client Billing Portal',
    defaults={
        'description': 'Real-time billing grid, invoicing pipeline, and ledger export sync',
        'start_date': datetime.date(2026, 9, 15),
        'end_date': datetime.date(2026, 12, 1),
        'status': 'In Progress',
        'manager': pm_user,
    }
)

print(f"Projects verified: {Project.objects.count()} projects")

# 3. Create realistic Tasks if table is empty
if Task.objects.count() == 0:
    tasks_to_create = [
        # To Do
        ('Refactor MySQL connection pool timeout handling', 'Optimize connection recycling and prevent thread starvation under high concurrency load', 'High', 'To Do', dev_user, p1),
        ('Update Celery worker concurrency for report generation', 'Increase asynchronous task execution throughput for batch ledger reports', 'Medium', 'To Do', dev_user, p1),
        ('Audit CORS whitelist for subdomain staging deployment', 'Ensure correct domain origins and allow credentials headers for API requests', 'Low', 'To Do', qa_user, p2),
        ('Design token synchronization pipeline for tokens studio', 'Automate export of Figma design primitives into Tailwind CSS configurations', 'Medium', 'To Do', qa_user, p1),

        # In Progress
        ('Implement OAuth2 refresh token rotation in Django auth backend', 'RFC 6749 security compliance: invalidate previous refresh tokens upon new token generation with Redis blacklist', 'Critical', 'In Progress', dev_user, p2),
        ('Fix memory leak in WebSocket notification dispatcher', 'Resolve uncollected connection references during abrupt client disconnects', 'High', 'In Progress', dev_user, p1),
        ('Design responsive data grid for client billing invoices', 'Create high-density responsive table with filtering, sorting, and pagination', 'Medium', 'In Progress', qa_user, p3),
        ('Configure OpenTelemetry headers for distributed traces', 'Propagate traceparent headers across microservices requests', 'Medium', 'In Progress', dev_user, p1),

        # Completed
        ('Rebalance AWS ElastiCache cluster slot assignments', 'Migrate high-traffic key slots across shards to eliminate node hotspots', 'Medium', 'Completed', dev_user, p1),
        ('Sync enterprise typography scale and color primitives', 'Align Tailwind design tokens with enterprise design system specifications', 'High', 'Completed', qa_user, p1),
        ('Bump PyJWT version to 2.8.0 to mitigate algorithm confusion', 'Patch security vulnerability and update JWT validation logic', 'Low', 'Completed', dev_user, p2),
    ]

    for title, desc, prio, status, assignee, proj in tasks_to_create:
        Task.objects.create(
            project=proj,
            assigned_to=assignee,
            created_by=pm_user,
            task_title=title,
            description=desc,
            priority=prio,
            status=status,
            due_date=datetime.date(2026, 11, 25),
        )

print(f"Tasks verified: {Task.objects.count()} tasks")

# 4. Create realistic Issues if table is empty
if Issue.objects.count() == 0:
    first_task = Task.objects.first()
    issues_to_create = [
        ('WebSocket connection drops unexpectedly after 60s idle timeout', 'Heartbeat ping-pong frames not sent during low traffic periods', 'High', 'In Progress', dev_user, p1, first_task),
        ('Redis session serialization mismatch on distributed cluster', 'Pickle deserialization failure on specific user profile objects with custom dataclasses', 'Critical', 'Open', dev_user, p2, None),
        ('Special UTF-8 characters corrupted in CSV export reports', 'Missing UTF-8 BOM encoding causes Excel to display accented characters improperly', 'Medium', 'Resolved', qa_user, p3, None),
        ('Twilio Verify SMS timeout callbacks failing on staging environment', 'Webhook endpoint returns 403 CSRF error on external provider POST requests', 'High', 'Open', dev_user, p2, None),
        ('Database deadlocks during parallel ledger batch insertions', 'Transactions acquiring row locks in differing sequence leading to graph cycle', 'High', 'Closed', dev_user, p1, None),
    ]

    for title, desc, prio, status, assignee, proj, task_ref in issues_to_create:
        Issue.objects.create(
            project=proj,
            task=task_ref,
            reported_by=pm_user,
            assigned_to=assignee,
            issue_title=title,
            description=desc,
            priority=prio,
            status=status,
        )

print(f"Issues verified: {Issue.objects.count()} issues")
print("ALL SEED DATA SUCCESSFULLY INITIALIZED!")

