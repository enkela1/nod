from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Tag
from chat.services import create_chat_for
from .forms import GroupForm
from .models import Group, GroupMember
from ranking.services import rank_groups, update_group_embedding


def group_list(request):
    groups = Group.objects.prefetch_related("tags")
    groups = groups.exclude(created_by=request.user)
    selected_tag = request.GET.get("tag")
    if selected_tag:
        groups = groups.filter(tags__name=selected_tag)

    # only offer tags that at least one group actually uses
    tags = Tag.objects.filter(groups__isnull=False).distinct().order_by("name")

    ranked = rank_groups(request.user, groups)
    top_groups = [group for _, group in ranked[:30]]
    return render(request, "groups/group_list.html", {
        "groups": top_groups,
        "tags": tags,
        "selected_tag": selected_tag,
    })


def my_groups_list(request): 
    groups = Group.objects
    created_groups = groups.filter(created_by=request.user)
    joined_groups = groups.filter(
        members__user=request.user,
        members__status=GroupMember.Status.ACCEPTED
    ).exclude(created_by=request.user)

    return render(request, "groups/my_groups_list.html", {
        "created_groups": created_groups, 
        "joined_groups": joined_groups
    })
    




def create(request):
    if request.method == "POST":
        form = GroupForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                group = form.save(commit=False)
                group.created_by = request.user
                group.save()
                form.save_m2m()
                GroupMember.objects.create(
                    group=group,
                    user=request.user,
                    role=GroupMember.Role.ADMIN,
                    status=GroupMember.Status.ACCEPTED,
                    joined_at=timezone.now()
                )
                create_chat_for(group=group)
            update_group_embedding(group)
            return redirect("groups:detail", group_id=group.pk)
    else:
        form = GroupForm()
    return render(request, "groups/group_form.html", {"form": form})


def detail(request, group_id):
    group = get_object_or_404(Group, pk=group_id)
    members = group.accepted_members().select_related("user")

    return render(request, "groups/group_detail.html", {
        "group": group,
        "members": members,
        "is_member": group.has_member(request.user),
    })


@require_POST
def join(request, group_id):
    group = get_object_or_404(Group, pk=group_id)

    if group.has_member(request.user):
        messages.info(request, "You are already a member of this group.")
    elif group.is_full():
        messages.error(request, "This group is full.")
    else:
        # update_or_create also covers someone who has an old requested/declined row
        GroupMember.objects.update_or_create(
            group=group,
            user=request.user,
            defaults={
                "status": GroupMember.Status.ACCEPTED,
                "joined_at": timezone.now(),
            }
        )
        messages.success(request, f"You joined {group.name}.")

    return redirect("groups:detail", group_id=group.pk)
