from django.db import models
from communities.models import Community
from accounts.models import User

# Create your models here.
class Chat(models.Model):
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
        constraints = [models.CheckConstraint(
            condition=(models.Q(community__isnull=False, activity__isnull=True) |
                       models.Q(community__isnull=True, activity__isnull=False)),
            name='chat_has_one_owner',
        )]

    def __str__(self):
        return f'Activity: {self.activity.title}' if self.activity_id else f'Community: {self.community.name}'


class Message(models.Model): 
    chat = models.ForeignKey(
        Chat, models.CASCADE
    )
    sender = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True
    )
    body = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
