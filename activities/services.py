from django.db import transaction

from .models import Activity


@transaction.atomic
def drop_community(activity):
    """Detach an activity, switching members to ask. Example: drop_community(run)."""
    if activity.community_id is None:
        return
    activity.community = None
    fields = ['community']
    if activity.join_mode == Activity.JoinMode.MEMBERS:
        activity.join_mode = Activity.JoinMode.ASK
        fields.append('join_mode')
    activity.save(update_fields=fields)
