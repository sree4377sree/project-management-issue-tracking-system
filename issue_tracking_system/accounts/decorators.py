"""Access helpers for the custom session-based authentication system."""
from functools import wraps
from urllib.parse import quote

from django.shortcuts import redirect
from django.urls import reverse

from .models import User


def session_login_required(view_func):
    """Allow only signed-in, active users; send everyone else to the login screen.

    A session is trusted only while it points at a user that still exists and is
    active, so deleted or deactivated accounts lose access immediately.
    """

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user_id = request.session.get('user_id')
        user = None

        if user_id:
            try:
                user = User.objects.filter(pk=user_id, is_active=True).first()
            except (TypeError, ValueError):
                user = None

        if user is None:
            if user_id:
                # Stale or disabled account: clear the dead session.
                request.session.flush()
            target = request.get_full_path()
            return redirect(f"{reverse('login')}?next={quote(target, safe='/')}")

        return view_func(request, *args, **kwargs)

    return _wrapped
