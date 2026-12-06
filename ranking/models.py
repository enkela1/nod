from django.db import models
from django.db.models import Q
from django.conf import settings
from activities.models import Activity
from groups.models import Group

# Create your models here.
class Embedding(models.Model): 
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE,
        null=True, blank=True,
    )
    activity = models.OneToOneField(
        Activity, 
        on_delete=models.CASCADE, 
        null=True, blank=True
    )
    group = models.OneToOneField(
        Group, 
        on_delete=models.CASCADE, 
        null=True, blank=True
    )
    vector = models.JSONField()
    model_name = models.CharField(max_length=100)
    source_hash = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta: 
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(activity__isnull=False, user__isnull=True, group__isnull=True)
                    |
                    Q(activity__isnull=True, user__isnull=False, group__isnull=True)
                    |
                    Q(activity__isnull=True, user__isnull=True, group__isnull=False)
                ), 
                name="exactly_one_embedding_owner"
            )
        ]
     