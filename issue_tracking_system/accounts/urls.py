from django.urls import path

from .api import UserDetailAPIView, UserListCreateAPIView

urlpatterns = [
    path('users/', UserListCreateAPIView.as_view(), name='api-user-list'),
    path(
        'users/<int:user_id>/',
        UserDetailAPIView.as_view(),
        name='api-user-detail',
    ),
]
