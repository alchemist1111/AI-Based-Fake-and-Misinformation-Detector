from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.core.validators import validate_email
from django.utils import timezone

from .validators import validate_email_length, validate_full_name


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _clean(self, email, full_name):
        email = (email or "").strip().lower()
        full_name = " ".join((full_name or "").split())
        if not email:
            raise ValueError("An email is required.")
        validate_email(email)
        validate_email_length(email)
        validate_full_name(full_name)
        return email, full_name

    def _create(self, email, full_name, password, **extra):
        email, full_name = self._clean(email, full_name)
        user = self.model(email=email, full_name=full_name, **extra)
        if password:
            validate_password(password, user)  # raises ValidationError if too weak
            user.set_password(password)  # hashes the password
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email, full_name, password=None, **extra):
        """A normal user: role user, active, email not yet verified."""
        extra.setdefault("role", "user")
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        extra.setdefault("is_active", True)
        return self._create(email, full_name, password, **extra)

    def create_pending_admin(self, email, full_name):
        """An invited admin: staff and inactive, with no usable password until accepted."""
        return self._create(
            email,
            full_name,
            None,
            role="admin",
            is_staff=True,
            is_superuser=False,
            is_active=False,
        )

    def create_superuser(self, email, full_name, password=None, **extra):
        """Used by `manage.py createsuperuser`: super admin, active and verified at once."""
        if not password:
            raise ValueError("A super admin needs a password.")
        extra.update(
            role="super_admin",
            is_staff=True,
            is_superuser=True,
            is_active=True,
            is_email_verified=True,
        )
        extra.setdefault("privacy_accepted_at", timezone.now())
        return self._create(email, full_name, password, **extra)