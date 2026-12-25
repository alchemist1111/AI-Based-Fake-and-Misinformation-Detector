from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.utils import timezone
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


#  Registration and email verification serializers
# User registration serializer
class RegisterSerializer(serializers.Serializer):
    """Sign-up form."""

    full_name = serializers.CharField(max_length=100)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accept_terms = serializers.BooleanField()

    def validate_full_name(self, value):
        value = " ".join(value.split())
        validate_full_name(value)
        return value

    def validate_email(self, value):
        value = value.strip().lower()  # the same address in any case is one address
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError(
                "You must accept the terms of use and the privacy notice."
            )
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "The password and its confirmation do not match."}
            )
        try:
            validate_password(
                attrs["password"], User(email=attrs["email"], full_name=attrs["full_name"])
            )
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": list(error.messages)}) from error
        return attrs

    def create(self, validated_data):
        try:
            return User.objects.create_user(
                email=validated_data["email"],
                full_name=validated_data["full_name"],
                password=validated_data["password"],
                privacy_accepted_at=timezone.now(),
            )
        except IntegrityError as error:  # two sign-ups with the same email at the same moment
            raise serializers.ValidationError(
                {"email": "An account with this email already exists."}
            ) from error


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)


class ResendVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.strip().lower()


# Sign-in serializer
class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().lower()