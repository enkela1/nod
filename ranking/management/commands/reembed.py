from django.core.management.base import BaseCommand

from accounts.models import User
from activities.models import Activity
from communities.models import Community
from ranking.services import (
    update_activity_embedding, update_community_embedding, update_user_embedding,
)


class Command(BaseCommand):
    help = "Refresh missing or outdated embeddings for users, activities, and communities."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Rebuild unchanged embeddings too.")

    def handle(self, *args, **options):
        for model, update in ((User, update_user_embedding), (Activity, update_activity_embedding),
                              (Community, update_community_embedding)):
            count = 0
            for obj in model.objects.order_by("pk").iterator():
                update(obj, force=options["force"])
                count += 1
            self.stdout.write(f"Checked {count} {model._meta.verbose_name_plural}.")
