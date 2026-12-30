from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import SendMessageForm
from .models import Chat, Message
from .services import chats_for


def _accessible_chat(user, id):
    chat = get_object_or_404(Chat.objects.select_related('community', 'activity'), pk=id)
    if not chats_for(user).filter(pk=id).exists():
        raise PermissionDenied
    return chat


def _render_room(request, chat, form):
    messages = Message.objects.filter(chat=chat).order_by('-created_at')[:50]
    return render(request, 'chat/room.html', {
        'chat': chat, 'messages': list(reversed(messages)), 'form': form,
    })


def room(request, id):
    return _render_room(request, _accessible_chat(request.user, id), SendMessageForm())


@require_POST
def send(request, id):
    chat = _accessible_chat(request.user, id)
    form = SendMessageForm(request.POST)
    if form.is_valid():
        Message.objects.create(chat=chat, sender=request.user, body=form.cleaned_data['message'])
        return redirect('chat:chats_room', id=id)
    return _render_room(request, chat, form)


def chat_list(request):
    return render(request, 'chat/list.html', {'chats': chats_for(request.user)})
