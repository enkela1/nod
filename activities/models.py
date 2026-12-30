from django.conf import settings
from django.db import models
from django.utils import timezone


class Activity(models.Model):

    class JoinMode(models.TextChoices):
        ASK = "ask", "Ask to join"
        OPEN = "open", "Join"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"

    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hosted_activities"
    )

    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities"
    )
    title = models.CharField(max_length=80)
    description = models.TextField(max_length=200)
    starts_at = models.DateTimeField()
    area = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(default=4)  # including the host
    join_mode = models.CharField(max_length=10, choices=JoinMode.choices, default=JoinMode.ASK)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    tags = models.ManyToManyField("accounts.Tag", blank=True, related_name="activities")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        verbose_name_plural = "activities"

    def __str__(self):
        return self.title

    @classmethod
    def upcoming(cls):
        return cls.objects.filter(status=cls.Status.ACTIVE, starts_at__gte=timezone.now())

    # who is in:

    def accepted_participants(self):
        return self.participants.filter(status=ActivityParticipant.Status.ACCEPTED)

    def pending_requests(self):
        return self.participants.filter(status=ActivityParticipant.Status.REQUESTED)

    def going_count(self):
        # the host always counts as going
        return self.accepted_participants().count() + 1

    def spots_left(self):
        return max(self.capacity - self.going_count(), 0)

    def is_full(self):
        return self.spots_left() == 0

    def is_past(self):
        return self.starts_at < timezone.now()

    def is_cancelled(self):
        return self.status == self.Status.CANCELLED

    def is_host(self, user):
        return user.is_authenticated and user.pk == self.host_id

    def participation_for(self, user):
        if not user.is_authenticated:
            return None
        return self.participants.filter(user=user).first()

    def is_going(self, user):
        if self.is_host(user):
            return True
        p = self.participation_for(user)
        return p is not None and p.status == ActivityParticipant.Status.ACCEPTED

    # joining rules:

    def joins_straight_away(self):
        return self.community_id is not None or self.join_mode == self.JoinMode.OPEN

    def why_cannot_join(self, user):
        """Returns a reason the user can't join or ask, or None if they can."""
        if not user.is_authenticated:
            return "Log in to join."
        if self.is_cancelled():
            return "This activity was cancelled."
        if self.is_past():
            return "This activity has already happened."
        if self.is_host(user):
            return "You're hosting this activity."
        if self.is_going(user):
            return "You're already going."
        if self.is_full():
            return "This activity is full."
        if self.community_id and not self.community.has_member(user):
            return "Only members can join community activities. Ask to join the community to take part."
        return None


class ActivityParticipant(models.Model):

    class Status(models.TextChoices):
        REQUESTED = "requested", "Waiting"
        ACCEPTED = "accepted", "Going"
        DECLINED = "declined", "Declined"
        LEFT = "left", "Left"

    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activity_participations"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    note = models.CharField(max_length=200, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    # TODO: add said_hi_at once chat exists ("Say hi to confirm", spot held for 47 h)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["activity", "user"], name="unique_activity_participant")
        ]
        ordering = ["requested_at"]

    def __str__(self):
        return f"{self.user} in {self.activity} ({self.status})"
