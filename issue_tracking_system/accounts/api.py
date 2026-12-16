from rest_framework import generics
from rest_framework.permissions import BasePermission

from .models import User
from .serializers import UserSerializer


class SessionAuthenticated(BasePermission):
    """Allow access only to signed-in, active users (custom session auth)."""

    def has_permission(self, request, view):
        user_id = request.session.get('user_id')
        if not user_id:
            return False
        return User.objects.filter(user_id=user_id, is_active=True).exists()


class UserListCreateAPIView(generics.ListCreateAPIView):
    """GET /api/users/ - list users. POST /api/users/ - create a user."""

    queryset = User.objects.all().order_by('-created_at')
    serializer_class = UserSerializer
    permission_classes = [SessionAuthenticated]


class UserDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /api/users/<user_id>/."""

    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [SessionAuthenticated]
    lookup_field = 'user_id'
