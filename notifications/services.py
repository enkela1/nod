from .models import Notification


def notify(users, kind, text, activity=None, community=None, from_user=None):
    """Notify each recipient once. Example: notify(users, 'activity_changed', 'New time', activity=run)."""
    if kind not in Notification.Kind.values:
        raise ValueError(f"Unknown notification kind: {kind}")
    if from_user is not None and kind != Notification.Kind.FRIEND_REQUEST:
        raise ValueError("Only friend requests may include from_user.")

    Notification.objects.bulk_create([
        Notification(user=user, kind=kind, text=text, activity=activity,
                     community=community, from_user=from_user)
        for user in dict.fromkeys(users)
    ])
