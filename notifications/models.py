from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        ACTIVITY_CHANGED = "activity_changed", "Activity changed"
        ACTIVITY_CANCELLED = "activity_cancelled", "Activity cancelled"
        REMOVED = "removed", "Removed"
        COMMUNITY_DELETED = "community_deleted", "Community deleted"
        FRIEND_REQUEST = "friend_request", "Friend request"
        COMMUNITY_CHANGED = "community_changed", "Community changed"
        PARTICIPANT_LEFT = "participant_left", "Participant left"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30, choices=Kind.choices)
    text = models.TextField(max_length=500)
    activity = models.ForeignKey("activities.Activity", null=True, blank=True, on_delete=models.SET_NULL)
    community = models.ForeignKey("communities.Community", null=True, blank=True, on_delete=models.SET_NULL)
    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                                 related_name="sent_notifications")
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
