from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models, transaction
from django.utils import timezone


class Activity(models.Model):

    class JoinMode(models.TextChoices):
        ASK = "ask", "Ask to join"
        OPEN = "open", "Join"
        MEMBERS = "members", "Members join directly, others ask"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL, null=True, blank=True,
        related_name="created_activities"
    )

    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities"
    )
    title = models.CharField(max_length=80)
    description = models.TextField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    area = models.CharField(max_length=100)
    address = models.CharField(max_length=200)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    hide_address = models.BooleanField(default=False)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    women_only = models.BooleanField(default=False)
    join_mode = models.CharField(max_length=10, choices=JoinMode.choices, default=JoinMode.ASK)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    tags = models.ManyToManyField("accounts.Tag", blank=True, related_name="activities")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        verbose_name_plural = "activities"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self._state.adding or not self.created_by_id:
            return super().save(*args, **kwargs)
        with transaction.atomic(using=kwargs.get("using")):
            super().save(*args, **kwargs)
            self.participants.create(user_id=self.created_by_id, role=ActivityParticipant.Role.HOST,
                                     status=ActivityParticipant.Status.ACCEPTED, responded_at=timezone.now())

    @classmethod
    def upcoming(cls):
        return cls.objects.filter(status=cls.Status.ACTIVE, starts_at__gte=timezone.now())

    # who is in:

    def accepted_participants(self):
        return self.participants.filter(status=ActivityParticipant.Status.ACCEPTED)

    def pending_requests(self):
        return self.participants.filter(status=ActivityParticipant.Status.REQUESTED,
                                        role=ActivityParticipant.Role.PARTICIPANT)

    def going_count(self):
        return self.accepted_participants().count()

    def spots_left(self):
        if self.capacity is None:
            return None
        return max(self.capacity - self.going_count(), 0)

    def is_full(self):
        return self.spots_left() == 0

    def is_past(self):
        return self.starts_at < timezone.now()

    def is_cancelled(self):
        return self.status == self.Status.CANCELLED

    def hosts(self):
        return self.accepted_participants().filter(role=ActivityParticipant.Role.HOST)

    def host_names(self):
        return ", ".join(self.hosts().values_list("user__name", flat=True)) or "the host"

    def is_host(self, user):
        return user.is_authenticated and self.hosts().filter(user=user).exists()

    def participation_for(self, user):
        if not user.is_authenticated:
            return None
        return self.participants.filter(user=user).first()

    def is_going(self, user):
        p = self.participation_for(user)
        return p is not None and p.status == ActivityParticipant.Status.ACCEPTED

    # joining rules:

    def joins_directly(self, user):
        return self.join_mode == self.JoinMode.OPEN or (
            self.join_mode == self.JoinMode.MEMBERS and self.community_id is not None
            and self.community.has_member(user)
        )

    def why_cannot_join(self, user):
        """Returns a reason the user can't join or ask, or None if they can."""
        if not user.is_authenticated:
            return "Log in to join."
        if self.is_cancelled():
            return "This activity was cancelled."
        if self.is_past():
            return "This activity has already happened."
        row = self.participation_for(user)
        if row and row.status == ActivityParticipant.Status.REMOVED:
            return "You can't rejoin this activity."
        if row and row.role == ActivityParticipant.Role.HOST:
            return "You're hosting this activity."
        if row and row.status == ActivityParticipant.Status.ACCEPTED:
            return "You're already going."
        if self.is_full():
            return "This activity is full."
        return None


class ActivityParticipant(models.Model):
    class Role(models.TextChoices):
        HOST = "host", "Host"
        PARTICIPANT = "participant", "Participant"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Waiting"
        ACCEPTED = "accepted", "Going"
        DECLINED = "declined", "Declined"
        LEFT = "left", "Left"
        REMOVED = "removed", "Removed"
        WITHDRAWN = "withdrawn", "Withdrawn"

    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activity_participations"
    )
    role = models.CharField(max_length=11, choices=Role.choices, default=Role.PARTICIPANT)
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


class ActivityRating(models.Model):
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    stars = models.PositiveSmallIntegerField(null=True, blank=True,
                                             validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["activity", "user"], name="unique_activity_rating")]
