from django.db import models
from communities.models import Community
from accounts.models import User

# Create your models here.
class Chat(models.Model):
    class Kind(models.TextChoices):
        ACTIVITY = "activity", "Activity"
        COMMUNITY = "community", "Community"
        PRIVATE = "private", "Private"

    class RequestStatus(models.TextChoices):
        OPEN = "open", "Open"
        PENDING = "pending", "Pending"
        CLOSED = "closed", "Closed"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    user_a = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="chats_a")
    user_b = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="chats_b")
    request_status = models.CharField(max_length=10, choices=RequestStatus.choices, default=RequestStatus.OPEN)
    requested_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="requested_chats")
    requested_at = models.DateTimeField(null=True, blank=True)
    community = models.OneToOneField(
        Community,
        on_delete=models.CASCADE,
        null=True, blank=True,
    )
    activity = models.OneToOneField(
        'activities.Activity', on_delete=models.CASCADE, null=True, blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(kind="community", community__isnull=False, activity__isnull=True) |
                           models.Q(kind="activity", community__isnull=True, activity__isnull=False) |
                           models.Q(kind="private", community__isnull=True, activity__isnull=True)),
                name="chat_kind_matches_owner",
            ),
            models.UniqueConstraint(fields=["user_a", "user_b"], name="unique_private_chat"),
        ]

    def save(self, *args, **kwargs):
        if (self.kind == self.Kind.PRIVATE and self.user_a_id is not None
                and self.user_b_id is not None and self.user_a_id > self.user_b_id):
            self.user_a_id, self.user_b_id = self.user_b_id, self.user_a_id
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"user_a", "user_b"}
        super().save(*args, **kwargs)

    def __str__(self):
        if self.kind == self.Kind.PRIVATE:
            return f"{self.user_a or 'Deleted user'} / {self.user_b or 'Deleted user'}"
        return f'Activity: {self.activity.title}' if self.activity_id else f'Community: {self.community.name}'


class Message(models.Model): 
    class Kind(models.TextChoices):
        TEXT = "text", "Text"
        SYSTEM = "system", "System"
        REQUEST = "request", "Request"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TEXT)
    activity_request = models.ForeignKey("activities.ActivityParticipant", null=True, blank=True, on_delete=models.SET_NULL)
    community_request = models.ForeignKey("communities.CommunityMember", null=True, blank=True, on_delete=models.SET_NULL)
    chat = models.ForeignKey(
        Chat, models.CASCADE
    )
    sender = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, blank=True
    )
    body = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["chat", "id"])]
