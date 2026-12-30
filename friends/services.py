from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import Friendship


def are_friends(a, b):
    """Check for an accepted friendship in either direction. Example: are_friends(user, host)."""
    if not a or not b or not a.is_authenticated or not b.is_authenticated or a == b:
        return False
    return Friendship.objects.filter(
        Q(from_user=a, to_user=b) | Q(from_user=b, to_user=a),
        status=Friendship.Status.ACCEPTED,
    ).exists()


def friends_of(user):
    """Return a queryset of accepted friends. Example: friends_of(user).order_by('name')."""
    users = get_user_model().objects
    if not user or not user.is_authenticated:
        return users.none()
    accepted = Friendship.objects.filter(status=Friendship.Status.ACCEPTED)
    return users.filter(
        Q(pk__in=accepted.filter(from_user=user).values('to_user'))
        | Q(pk__in=accepted.filter(to_user=user).values('from_user'))
    )
