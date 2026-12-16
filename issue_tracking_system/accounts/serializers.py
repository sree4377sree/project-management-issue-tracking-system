from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    """Serialize the custom User model for the REST API.

    Passwords are write-only and hashed before they reach the database.
    """

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        required=False,
        style={'input_type': 'password'},
    )

    class Meta:
        model = User
        fields = [
            'user_id',
            'full_name',
            'email',
            'password',
            'role',
            'created_at',
        ]
        read_only_fields = ['user_id', 'created_at']
        extra_kwargs = {
            # Uniqueness is validated case-insensitively below.
            'email': {'validators': []},
        }

    def validate_email(self, value):
        email = value.strip().lower()

        existing = User.objects.filter(email__iexact=email)
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise serializers.ValidationError(
                'An account with this email already exists.'
            )

        return email

    def validate_role(self, value):
        if value == 'Admin':
            raise serializers.ValidationError(
                'Admin accounts cannot be created through this endpoint.'
            )
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError(
                {'password': 'This field is required.'}
            )
        return attrs

    def create(self, validated_data):
        validated_data['password'] = make_password(validated_data.pop('password'))
        return User.objects.create(**validated_data)

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)

        for field, value in validated_data.items():
            setattr(instance, field, value)

        if password:
            instance.password = make_password(password)

        instance.save()
        return instance
