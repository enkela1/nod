from django.shortcuts import render, get_object_or_404, redirect
from .services import can_access
from .models import Chat, Message
from .forms import SendMessageForm
from django.http import HttpResponseForbidden
from django.contrib.auth.decorators import login_required
from groups.models import GroupMember

# Create your views here.
@login_required(login_url="accounts:signup")
def room(request, id): 
    
    chat = get_object_or_404(Chat, pk=id)
  
    if not can_access(request.user, chat):
        return HttpResponseForbidden("You are not allowed to view this chat")

    messages = Message.objects.filter(chat=chat).order_by("-created_at")[:50]
    messages = list(reversed(messages))   
    form = SendMessageForm()

    

    return render(request, 'chat/room.html', {"chat": chat, "messages": messages, "form": form})


@login_required(login_url="accounts:signup")
def send(request, id): 
    if request.method == "POST": 
        form = SendMessageForm(request.POST)
        if form.is_valid(): 
            message = Message(chat=get_object_or_404(Chat, pk=id), sender=request.user, body=form.cleaned_data["message"])
            message.save()
            return redirect("chat:chats_room", id=message.chat_id)


@login_required
def chat_list(request): 
    chats = Chat.objects.filter(
        group__members__user=request.user, 
        group__members__status=GroupMember.Status.ACCEPTED
    ).select_related("group")

    return render(request, "chat/list.html", {"chats": chats})