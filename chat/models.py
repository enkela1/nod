from django.db import models
from groups.models import Group
from accounts.models import User

# Create your models here.
class Chat(models.Model):
    group = models.OneToOneField(
        Group, 
        on_delete=models.CASCADE,
    )
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model): 
    chat = models.ForeignKey(
        Chat, models.CASCADE, max_length=400
    )
    sender = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True
    )
    body = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
