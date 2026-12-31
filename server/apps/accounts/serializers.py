from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.utils import timezone
from rest_framework import serializers

from .models import Role, Status, User, UserProfile
from .validators import validate_full_name


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = ["picture_url", "created_at", "updated_at"]
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """Serializer for the User model, including the related UserProfile."""

    profile = UserProfileSerializer(read_only=True)
    has_password = serializers.SerializerMethodField()
    
    def get_has_password(self, user) -> bool:
        return user.has_usable_password()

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
            "has_password",
            "profile",
        ]
        read_only_fields = fields


class AdminUserSerializer(UserSerializer):
    """What an admin sees in the user list: adds the account state."""

    is_pending_invite = serializers.BooleanField(read_only=True)
    has_google = serializers.SerializerMethodField()

    def get_has_google(self, user) -> bool:
        return bool(user.google_subject)

    class Meta(UserSerializer.Meta):
        fields = [
            *UserSerializer.Meta.fields,
            "status",
            "is_active",
            "is_pending_invite",
            "has_google",
            "locked_until",
        ]
        read_only_fields = fields


class AccountActionResultSerializer(serializers.Serializer):
    """The answer to unlock, end sessions and resend invitation: a message and the account."""

    message = serializers.CharField()
    user = AdminUserSerializer()
    sessions_ended = serializers.IntegerField(required=False)  # only when sessions were ended        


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


# Password reset and password change serializers
def _check_new_password(password, confirm, confirm_field):
    """The same password rules as registration."""
    if password != confirm:
        raise serializers.ValidationError(
            {confirm_field: "The password and its confirmation do not match."}
        )
    try:
        validate_password(password)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"password": list(error.messages)}) from error


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        _check_new_password(attrs["password"], attrs["password_confirm"], "password_confirm")
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["user"].check_password(value):
            raise serializers.ValidationError("The current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError(
                {"new_password": "The new password must be different from the current one."}
            )
        try:
            _check_new_password(
                attrs["new_password"], attrs["new_password_confirm"], "new_password_confirm"
            )
        except serializers.ValidationError as error:
            detail = error.detail
            if "password" in detail:  # report a rule failure under new_password
                detail = {"new_password": detail["password"]}
            raise serializers.ValidationError(detail) from error
        return attrs    


class GoogleLoginSerializer(serializers.Serializer):
    credential = serializers.CharField(max_length=4096, trim_whitespace=True)
    accept_terms = serializers.BooleanField(required=False, default=False) # Needed only when the Google sign-in creates a new account
    

#                       Admin invitation 


class InviteAdminSerializer(serializers.Serializer):
    """What the super admin sends to invite an admin."""

    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=100)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_full_name(self, value):
        value = " ".join(value.split())
        validate_full_name(value)
        return value


class AcceptInviteSerializer(serializers.Serializer):
    """The invited admin sets a password. The same rules as registration."""

    token = serializers.CharField(max_length=200)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        _check_new_password(attrs["password"], attrs["password_confirm"], "password_confirm")
        return attrs    


#                        User management 

class UserListQuerySerializer(serializers.Serializer):
    """The filters, search and order of the user list."""

    ORDERINGS = ("created_at", "full_name", "email", "last_login")

    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    role = serializers.ChoiceField(choices=Role.choices, required=False)
    status = serializers.ChoiceField(choices=Status.choices, required=False)
    is_email_verified = serializers.ChoiceField(choices=["true", "false"], required=False)
    ordering = serializers.CharField(required=False, default="-created_at")

    def validate_ordering(self, value):
        if value.lstrip("-") not in self.ORDERINGS:
            raise serializers.ValidationError(f"Order by one of: {', '.join(self.ORDERINGS)}.")
        return value


class UserStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Status.choices)