from django.shortcuts import redirect
from django.urls import reverse
from urllib.parse import quote

from .models import User


class ActiveUserMiddleware:
    """Sign out users whose account has been deactivated (or deleted)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user_id = request.session.get('user_id')
        if user_id and not User.objects.filter(user_id=user_id, is_active=True).exists():
            request.session.flush()
            target = request.get_full_path()
            if target and target != reverse('login'):
                return redirect(f"{reverse('login')}?next={quote(target, safe='/')}")
            return redirect('login')
        return self.get_response(request)
