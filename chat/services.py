from accounts.models import User
from groups.models import Group
from .models import Chat


def create_chat_for(group: Group): 
    chat, created = Chat.objects.get_or_create(
        group = group
    )

    return chat
    

def can_access(user: User, chat: Chat): 
    group = chat.group

    return group.has_member(user)
        