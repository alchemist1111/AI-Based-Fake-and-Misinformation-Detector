from rest_framework import serializers

from .services import PERIOD_CHOICES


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