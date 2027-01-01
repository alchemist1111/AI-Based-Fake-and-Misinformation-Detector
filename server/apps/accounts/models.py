import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from .managers import UserManager
from .validators import validate_email_length, validate_full_name

# Role model for user roles
class Role(models.TextChoices):
    USER = "user", "User"
    ADMIN = "admin", "Admin"
    SUPER_ADMIN =  "super_admin", "Super Admin"

# Status model for user status
class Status(models.TextChoices):
    ACTIVE = "active", "Active"
    SUSPENDED = "suspended", "Suspended"
    DELETED = "deleted", "Deleted"

# User model for custom user authentication
class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    full_name = models.CharField(max_length=100, validators=[validate_full_name])
    email = models.EmailField(max_length=254, unique=True, validators=[validate_email_length])  
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    google_subject = models.CharField(max_length=255, unique=True, null=True, blank=True)
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    privacy_accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    
    objects = UserManager() # Custom user manager for handling user creation and management
    
    USERNAME_FIELD = "email" # Set email as the unique identifier for authentication
    REQUIRED_FIELDS = ["full_name"] # Set full_name as a required field for user creation
    
    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(email=Lower("email")), name="email_lowercase"
            ),
        ]   
    
    # Save method override to ensure email is stored in lowercase and stripped of whitespace
    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)  

    # String representation of the User model
    def __str__(self):
        return self.email
    
    # Property to check if the user is a super admin
    @property
    def is_super_admin(self) -> bool:
        return self.role == Role.SUPER_ADMIN
    
    # Property to check if the user has an admin role (either admin or super admin)
    @property
    def is_admin_role(self) -> bool:
        """True for admins and super admins."""
        return self.role in (Role.ADMIN, Role.SUPER_ADMIN)
    
    # Property to check if the user account is locked based on the locked_until field 
    @property
    def is_locked(self) -> bool:
        return self.locked_until is not None and self.locked_until > timezone.now()
    
    @property
    def is_pending_invite(self):
        """An invited admin who has not yest set a password."""
        return (
            self.role == Role.ADMIN
            and not self.is_active
            and self.status == Status.ACTIVE
            and not self.has_usable_password()
        )
    
    # Property to check if the user can sign in based on their active status, account status, and lock status
    @property
    def can_sign_in(self) -> bool:
        return self.is_active and self.status == Status.ACTIVE and not self.is_locked
    

# UserProfile model for storing additional user information
class UserProfile(models.Model):
    """Created automatically when a user is created."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    picture_url = models.URLField(max_length=500, blank=True)
    bio = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # String representation of the UserProfile model
    def __str__(self):
        return f"Profile of {self.user.email}"    

# One time token model 
class OneTimeToken(models.Model):
    """Model for one-time tokens used for email verification, password reset, and admin invites."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        abstract = True

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > timezone.now()


# Token models for email verification, inheriting from OneTimeToken
class EmailVerificationToken(OneTimeToken):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="verification_tokens")


# Token models for password reset, inheriting from OneTimeToken
class PasswordResetToken(OneTimeToken):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")



# Token models for admin invites, inheriting from OneTimeToken
class AdminInviteToken(OneTimeToken):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invite_tokens")


# Sign in log activity
class SignInLog(models.Model):
    """Every sign-in attempt, successful or not. 
        - The password is never recorded.
    """

    class Method(models.TextChoices):
        PASSWORD = "password", "Password"
        GOOGLE = "google", "Google"
    
    class Event(models.TextChoices):
        SIGN_IN = "sign_in", "Sign-in attempt"
        RESET_REQUESTED = "reset_requested", "Password reset requested"
        RESET_COMPLETED = "reset_completed", "Password reset completed"
        PASSWORD_CHANGED = "password_changed", "Password changed"  
        INVITE_ACCEPTED = "invite_accepted", "Admin invitation accepted"  
        ACCESS_DENIED = "access_denied", "Access refused"
        STATUS_CHANGED = "status_changed", "Account status changed"
        AUDIT_EXPORTED = "audit_exported", "Audit log exported"
        ACCOUNT_UNLOCKED = "account_unlocked", "Account unlocked"
        SESSIONS_ENDED = "sessions_ended", "Sessions ended"
        INVITE_RESENT = "invite_resent", "Admin invitation resent"
        SETTINGS_CHANGED = "settings_changed", "System settings changed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="sign_in_logs")
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="actions_logged")
    email_attempted = models.CharField(max_length=254, blank=True)
    method = models.CharField(max_length=10, choices=Method.choices)
    event = models.CharField(max_length=20, choices=Event.choices, default=Event.SIGN_IN)
    success = models.BooleanField()
    failure_reason = models.CharField(max_length=30, null=True, blank=True)
    detail = models.CharField(max_length=200, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["email_attempted", "created_at"])]

    def __str__(self):
        outcome = "ok" if self.success else self.failure_reason
        return f"{self.method} {outcome} {self.email_attempted}"
