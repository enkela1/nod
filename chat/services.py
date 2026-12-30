from django.db.models import Q
from activities.models import ActivityParticipant
from communities.models import Community, CommunityMember
from .models import Chat


def create_chat_for(community: Community):
    chat, created = Chat.objects.get_or_create(
        community=community, defaults={"kind": Chat.Kind.COMMUNITY}
    )

    return chat
    

def chats_for(user):
    return Chat.objects.filter(
        Q(community__members__user=user, community__members__status=CommunityMember.Status.ACCEPTED)
        | Q(activity__participants__user=user, activity__participants__status=ActivityParticipant.Status.ACCEPTED)
    ).select_related('activity', 'community').distinct()
