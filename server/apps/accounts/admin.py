from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User, UserProfile, SignInLog

# ProfileInline class to display UserProfile inline in the User admin interface
class ProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False

# Register the User model with the custom UserAdmin class to customize the admin interface for User management
@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ["-created_at"]
    list_display = ["email", "full_name", "role", "status", "is_active", "is_email_verified"]
    list_filter = ["role", "status", "is_active", "is_email_verified"]
    search_fields = ["email", "full_name"]
    readonly_fields = ["created_at", "last_login"]
    inlines = [ProfileInline]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal", {"fields": ("full_name",)}),
        ("Access", {"fields": ("role", "status", "is_active", "is_staff", "is_superuser")}),
        (
            "Verification",
            {"fields": ("is_email_verified", "google_subject", "privacy_accepted_at")},
        ),
        (
            "Security",
            {"fields": ("failed_login_count", "locked_until", "last_login", "created_at")},
        ),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "full_name", "password1", "password2")}),
    )

@admin.register(SignInLog)
class SignInLogAdmin(admin.ModelAdmin):
    list_display = [
        "created_at", "email_attempted", "method", "success", "failure_reason", "event", "ip_address",
    ]
    list_filter = ["event", "success", "method", "failure_reason"]
    search_fields = ["email_attempted", "ip_address"]
    ordering = ["-created_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False