from django.db import models
from django.db.models import Q
from django.conf import settings
from activities.models import Activity
from communities.models import Community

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
    community = models.OneToOneField(
        Community,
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
                    Q(activity__isnull=False, user__isnull=True, community__isnull=True)
                    |
                    Q(activity__isnull=True, user__isnull=False, community__isnull=True)
                    |
                    Q(activity__isnull=True, user__isnull=True, community__isnull=False)
                ), 
                name="exactly_one_embedding_owner"
            )
        ]
     