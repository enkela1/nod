from django.db.models import Q
from activities.models import ActivityParticipant
from groups.models import Group, GroupMember
from .models import Chat


def create_chat_for(group: Group): 
    chat, created = Chat.objects.get_or_create(
        group = group
    )

    return chat
    

def chats_for(user):
    return Chat.objects.filter(
        Q(group__members__user=user, group__members__status=GroupMember.Status.ACCEPTED)
        | Q(activity__host=user)
        | Q(activity__participants__user=user, activity__participants__status=ActivityParticipant.Status.ACCEPTED)
    ).select_related('activity', 'group').distinct()
