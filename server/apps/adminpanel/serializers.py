from rest_framework import serializers
from apps.accounts.models import Role, SignInLog
from .services import PERIOD_CHOICES
from apps.common.models import SystemSettings


class StatsQuerySerializer(serializers.Serializer):
    """?days=7, 30 or 90. The default is 30."""

    days = serializers.ChoiceField(choices=PERIOD_CHOICES, default=30)

    def to_internal_value(self, data):
        # Query strings arrive as text, so "30" is turned into 30 before the choice is checked
        data = data.copy()
        if "days" in data:
            try:
                data["days"] = int(data["days"])
            except (TypeError, ValueError):
                pass
        return super().to_internal_value(data)


def _counts():
    """A dictionary of whole numbers, such as {"user": 12, "admin": 2, "super_admin": 1}."""
    return serializers.DictField(child=serializers.IntegerField())


class UserFiguresSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    verified = serializers.IntegerField()
    unverified = serializers.IntegerField()
    locked_now = serializers.IntegerField()
    pending_invites = serializers.IntegerField()
    new_in_period = serializers.IntegerField()
    signed_in_in_period = serializers.IntegerField()
    by_role = _counts()
    by_status = _counts()


class RegistrationDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    count = serializers.IntegerField()


class SignInDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    successful = serializers.IntegerField()
    failed = serializers.IntegerField()


class FailureReasonSerializer(serializers.Serializer):
    reason = serializers.CharField()
    count = serializers.IntegerField()


class DashboardStatsSerializer(serializers.Serializer):
    generated_at = serializers.DateTimeField()
    period_days = serializers.IntegerField()
    users = UserFiguresSerializer()
    registrations = RegistrationDaySerializer(many=True)
    sign_ins = SignInDaySerializer(many=True)
    sign_in_methods = _counts()
    failure_reasons = FailureReasonSerializer(many=True)


#  Audit log 

class AuditQuerySerializer(serializers.Serializer):
    """The filters, search and order of the audit log. Bad values are a 400, not ignored."""

    ORDERINGS = ("created_at",)

    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    event = serializers.ChoiceField(choices=SignInLog.Event.choices, required=False)
    method = serializers.ChoiceField(choices=SignInLog.Method.choices, required=False)
    success = serializers.ChoiceField(choices=["true", "false"], required=False)
    reason = serializers.CharField(required=False, max_length=30)
    user = serializers.UUIDField(required=False)
    ip = serializers.IPAddressField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    ordering = serializers.CharField(required=False, default="-created_at")

    def validate_ordering(self, value):
        if value.lstrip("-") not in self.ORDERINGS:
            raise serializers.ValidationError("Order by created_at, newest or oldest first.")
        return value

    def validate_ip(self, value):
        # Addresses are shown to the super admin only, so only the super admin may search them
        request = self.context.get("request")
        if not (request and request.user.role == Role.SUPER_ADMIN):
            raise serializers.ValidationError("Only the super admin can filter by address.")
        return value

    def validate(self, attrs):
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if start and end and start > end:
            raise serializers.ValidationError({"date_to": "This date is before the start date."})
        return attrs


class AuditPersonSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    full_name = serializers.CharField()


class AuditEntrySerializer(serializers.ModelSerializer):
    """One log entry as administrators see it: no network address, no browser details."""

    event_label = serializers.CharField(source="get_event_display", read_only=True)
    user = AuditPersonSerializer(read_only=True, allow_null=True)
    actor = AuditPersonSerializer(read_only=True, allow_null=True)

    class Meta:
        model = SignInLog
        fields = [
            "id",
            "created_at",
            "event",
            "event_label",
            "method",
            "success",
            "failure_reason",
            "detail",
            "email_attempted",
            "user",
            "actor",
        ]
        read_only_fields = fields


class AuditEntryFullSerializer(AuditEntrySerializer):
    """The same, with the network address and browser, for the super admin."""

    class Meta(AuditEntrySerializer.Meta):
        fields = AuditEntrySerializer.Meta.fields + ["ip_address", "user_agent"]
        read_only_fields = fields


class SystemSettingsSerializer(serializers.ModelSerializer):
    """The editable limits, with the allowed range and factory value of each, so a form can show them. 
       - Used to read the settings and to change some of them with PATCH.
    """

    updated_by = AuditPersonSerializer(read_only=True, allow_null=True)
    limits = serializers.SerializerMethodField()
    defaults = serializers.SerializerMethodField()

    class Meta:
        model = SystemSettings
        fields = [*SystemSettings.LIMITS, "updated_at", "updated_by", "limits", "defaults"]
        read_only_fields = ["updated_at", "updated_by", "limits", "defaults"]

    def get_limits(self, obj) -> dict:
        return {name: {"min": low, "max": high} for name, (low, high) in obj.LIMITS.items()}

    def get_defaults(self, obj) -> dict:
        return obj.factory_values()

    def validate(self, data):
        unknown = sorted(set(self.initial_data) - set(SystemSettings.LIMITS))
        if unknown:
            raise serializers.ValidationError(f"These are not settings: {', '.join(unknown)}.")
        if not data:
            raise serializers.ValidationError("Send at least one setting to change.")
        # Administrators sign out sooner than users, so their time cannot be the longer one
        users = data.get("session_minutes_user", self.instance.session_minutes_user)
        admins = data.get("session_minutes_admin", self.instance.session_minutes_admin)
        if admins > users:
            raise serializers.ValidationError(
                {
                    "session_minutes_admin": (
                        "Administrators cannot stay signed in longer than users."
                    )
                }
            )
        return data        