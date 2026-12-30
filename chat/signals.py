from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Chat


@receiver(post_save, sender='activities.Activity')
def create_activity_chat(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        Chat.objects.using(using).create(activity=instance, kind=Chat.Kind.ACTIVITY)
