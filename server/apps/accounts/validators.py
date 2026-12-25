import re

from django.core.exceptions import ValidationError

# Letters (any language), spaces, apostrophes, hyphens and full stops
NAME_PATTERN = re.compile(r"^[^\W\d_]+(?:[ '.\-][^\W\d_]+)*\.?$", re.UNICODE)


def validate_full_name(value: str) -> None:
    value = (value or "").strip()
    if len(value) < 2:
        raise ValidationError("Full name must be at least 2 characters.")
    if len(value) > 100:
        raise ValidationError("Full name must be at most 100 characters.")
    if not NAME_PATTERN.match(value):
        raise ValidationError(
            "Full name may contain only letters, spaces, apostrophes, hyphens and full stops."
        )


def validate_email_length(value: str) -> None:
    if len(value) > 254:
        raise ValidationError("Email must be at most 254 characters.")


class LetterAndNumberValidator:
    """Password rule: at least one letter and one number."""

    def validate(self, password, user=None):
        has_letter = any(ch.isalpha() for ch in password)
        has_number = any(ch.isdigit() for ch in password)
        if not (has_letter and has_number):
            raise ValidationError(
                "Password must contain at least one letter and one number.",
                code="password_no_letter_or_number",
            )

    def get_help_text(self):
        return "Your password must contain at least one letter and one number."