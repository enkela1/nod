from django.db.models import Q
from activities.models import ActivityParticipant
from communities.models import Community, CommunityMember
from .models import Chat, Message


def create_chat_for(community: Community | None = None, *, activity=None):
    """Get or create a chat for one owner. Example: create_chat_for(activity=run)."""
    if (community is None) == (activity is None):
        raise ValueError("Provide exactly one community or activity.")
    if activity is not None:
        chat, _ = Chat.objects.get_or_create(activity=activity, defaults={"kind": Chat.Kind.ACTIVITY})
    else:
        chat, _ = Chat.objects.get_or_create(community=community, defaults={"kind": Chat.Kind.COMMUNITY})
    return chat


def post_system_message(activity, text):
    """Save a senderless chat update. Example: post_system_message(run, 'Start moved to 10:00')."""
    return Message.objects.create(chat=create_chat_for(activity=activity), kind=Message.Kind.SYSTEM, body=text)


def chats_for(user):
    return Chat.objects.filter(
        Q(community__members__user=user, community__members__status=CommunityMember.Status.ACCEPTED)
        | Q(activity__participants__user=user, activity__participants__status=ActivityParticipant.Status.ACCEPTED)
    ).select_related('activity', 'community').distinct()
