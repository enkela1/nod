from django.conf import settings
from django.db import models


class Community(models.Model):
    name = models.CharField(max_length=80)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_communities"
    )
    description = models.TextField(max_length=200)
    max_members = models.PositiveIntegerField(null=True, blank=True)
    usual_location = models.CharField(max_length=100, blank=True)
    tags = models.ManyToManyField("accounts.Tag", blank=True, related_name="communities")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "communities"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def accepted_members(self):
        return self.members.filter(status=CommunityMember.Status.ACCEPTED)

    def has_member(self, user):
        if not user.is_authenticated:
            return False
        return self.accepted_members().filter(user=user).exists()

    def is_admin(self, user):
        if not user.is_authenticated:
            return False
        return self.accepted_members().filter(user=user, role=CommunityMember.Role.ADMIN).exists()

    def is_full(self):
        if self.max_members is None:
            return False
        return self.accepted_members().count() >= self.max_members

    # TODO: add upcoming_activities() once the Activity model exists in the activities app


class CommunityMember(models.Model):

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_memberships"
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    note = models.CharField(max_length=200, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    joined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["community", "user"], name="unique_community_member")
        ]

    def __str__(self):
        return f"{self.user} in {self.community}"
