from rest_framework import serializers

from .models import User, UserProfile
from .validators import validate_full_name


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ["created_at", "updated_at"]
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the User model, including the related UserProfile."""

    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "is_email_verified",
            "created_at",
            "last_login",
            "profile",
        ]
        read_only_fields = fields


class AdminUserSerializer(UserSerializer):
    """Serializer for the User model used in the admin panel, including additional fields."""

    class Meta(UserSerializer.Meta):
        fields = [*UserSerializer.Meta.fields, "status", "is_active", "locked_until"]
        read_only_fields = fields


class UserUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating user information."""

    full_name = serializers.CharField(max_length=100)

    class Meta:
        model = User
        fields = ["full_name"]

    def validate_full_name(self, value):
        value = " ".join(value.split())
        validate_full_name(value)  # raises ValidationError, which DRF turns into a 400
        return value