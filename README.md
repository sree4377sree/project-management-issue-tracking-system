# ProjectFlow – Project Management & Issue Tracking System

A Django-based web application for managing projects, tasks, issues, sprints, comments, team users, and reports.

## Live Demo

- **Live URL:** https://project-management-issue-tracking-system-cnmr.onrender.com/login/
- **Register:** https://project-management-issue-tracking-system-cnmr.onrender.com/register/

## Tech Stack

- **Backend:** Python, Django 6.1.2, Django REST Framework
- **Frontend:** Django Templates, HTML, CSS, JavaScript (Tailwind CDN / Material Symbols on some pages)
- **Database:** MySQL (default), PostgreSQL supported via `DATABASE_URL` (for deployment)
- **Other:** WhiteNoise (static files), Gunicorn (production server), OpenPyXL (Excel export)

## Screenshots

_Add screenshots here (Home, Login, Dashboard, Projects, Sprint Board, Reports)._

## Main Features

- User registration, login, logout, forgot/reset password
- Role-based users (Admin, Manager, HR, Project Manager, Developer, Tester, Client)
- Admin dashboard, user management, role permissions
- Project creation, listing, detail, edit, delete
- Task management (create/edit/delete/status/priority/assignee/due date)
- Issue management and sprint board
- Sprint creation and completion
- Drag-and-drop issue status update on sprint board (AJAX)
- Comments on tasks/issues
- Dashboard, reports, notifications, search, team, profile pages
- Excel report export
- Basic REST API for users (`/api/users/`)

## Project Structure

```text
project management system/
├── requirements.txt
├── .env.example
├── README.md
└── issue_tracking_system/          # Django project root (manage.py here)
    ├── manage.py
    ├── issue_tracking_system/      # settings/urls/wsgi/asgi
    ├── accounts/
    ├── projects/
    ├── issues/
    ├── task/
    ├── comments/
    ├── dashboard/
    ├── templates/
    └── static/
```

## Local Setup (Windows)

### 1. Prerequisites

- Python 3.12+ (project was tested with Python 3.14)
- MySQL Server (or use SQLite fallback for local testing)

### 2. Clone and open project

```powershell
git clone https://github.com/sree4377sree/project-management-issue-tracking-system.git
cd project-management-issue-tracking-system
```

### 3. Create and activate virtual environment

```powershell
python -m venv myenv
myenv\Scripts\activate
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Configure environment

Copy `.env.example` to `.env` and update values as needed.

Default local DB settings (from `settings.py`) are:
- DB: `issuetrackingsystem`
- User: `root`
- Password: `root`
- Host: `127.0.0.1`
- Port: `3306`

For quick local testing without MySQL:

```env
USE_SQLITE=True
DEBUG=True
```

### 6. Run migrations

```powershell
cd issue_tracking_system
python manage.py migrate
```

### 7. Create admin/superuser (optional, for Django admin)

```powershell
python manage.py createsuperuser
```

### 8. Run the app

```powershell
python manage.py runserver
```

Open:
- http://127.0.0.1:8000/
- http://127.0.0.1:8000/login/
- http://127.0.0.1:8000/register/

## Environment Variables

See `.env.example`. Important ones:

```env
SECRET_KEY=your-secret-key
DEBUG=False
ALLOWED_HOSTS=your-domain.com
CSRF_TRUSTED_ORIGINS=https://your-domain.com

# MySQL
DB_ENGINE=django.db.backends.mysql
DB_NAME=issuetrackingsystem
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_HOST=127.0.0.1
DB_PORT=3306

# PostgreSQL (Render/managed DB)
DATABASE_URL=postgresql://user:password@host:port/dbname
```

Notes:
- `DATABASE_URL` (if set) is used automatically.
- `RENDER_EXTERNAL_HOSTNAME` is supported automatically for Render deployments.
- Set `USE_SQLITE=True` only for local testing.

## Deployment (Render)

### Build Command

```bash
pip install -r requirements.txt && cd issue_tracking_system && python manage.py collectstatic --noinput && python manage.py migrate
```

### Start Command

```bash
cd issue_tracking_system && gunicorn issue_tracking_system.wsgi:application --bind 0.0.0.0:$PORT
```

### Required Render Environment Variables

```env
DATABASE_URL=<Render Postgres Internal Database URL>
SECRET_KEY=<long-random-secret>
DEBUG=False
ALLOWED_HOSTS=<your-service>.onrender.com
CSRF_TRUSTED_ORIGINS=https://<your-service>.onrender.com
```

After deploy, open:
- `https://<your-service>.onrender.com/login/`

## Useful Commands

Run from `issue_tracking_system/`:

```powershell
python manage.py check
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py runserver
```

## Notes

- This project uses a custom session-based user model (`accounts.User`) for app authentication.
- A fresh database will not contain demo users; register a user from `/register/`.
- Do not commit `.env`, `myenv/`, `__pycache__/`, or `staticfiles/`.
