from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


REASONS = {
    "user": ["harassment_or_bullying", "fake_profile_or_impersonation", "hate_or_discrimination",
             "inappropriate_behaviour", "scam_or_fraud", "threats_or_violence", "underage_user", "other"],
    "activity": ["misleading_information", "unsafe_activity", "inappropriate_content", "spam_or_advertising",
                 "scam_or_fraud", "illegal_activity", "discrimination", "other"],
    "community": ["misleading_information", "hate_or_discrimination", "inappropriate_content", "spam_or_advertising",
                  "scam_or_fraud", "illegal_activity", "unsafe_behaviour", "other"],
    "message": ["harassment_or_bullying", "hate_or_discrimination", "sexual_content", "spam_or_advertising",
                "scam_or_fraud", "threats_or_violence", "sharing_private_information", "other"],
}
REASON_CHOICES = {key: key.replace("_", " ").capitalize() for reasons in REASONS.values() for key in reasons}


class Report(models.Model):
    class TargetType(models.TextChoices):
        USER = "user", "User"
        ACTIVITY = "activity", "Activity"
        COMMUNITY = "community", "Community"
        MESSAGE = "message", "Message"

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    target_type = models.CharField(max_length=10, choices=TargetType.choices)
    target_id = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    comment = models.TextField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.reason not in REASONS.get(self.target_type, ()):
            raise ValidationError({"reason": "Choose a reason for this target type."})
        if self.reason == "other" and not self.comment.strip():
            raise ValidationError({"comment": "Explain your reason when choosing Other."})
