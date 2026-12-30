from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Tag
from chat.services import create_chat_for
from .forms import CommunityForm
from .models import Community, CommunityMember
from ranking.services import rank_communities, update_community_embedding


def community_list(request):
    communities = Community.objects.prefetch_related("tags")
    communities = communities.exclude(created_by=request.user)
    selected_tag = request.GET.get("tag")
    if selected_tag:
        communities = communities.filter(tags__name=selected_tag)

    # only offer tags that at least one community actually uses
    tags = Tag.objects.filter(communities__isnull=False).distinct().order_by("name")

    ranked = rank_communities(request.user, communities)
    top_communities = [community for _, community in ranked[:30]]
    return render(request, "communities/community_list.html", {
        "communities": top_communities,
        "tags": tags,
        "selected_tag": selected_tag,
    })


def create(request):
    if request.method == "POST":
        form = CommunityForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                community = form.save(commit=False)
                community.created_by = request.user
                community.save()
                form.save_m2m()
                CommunityMember.objects.create(
                    community=community,
                    user=request.user,
                    role=CommunityMember.Role.ADMIN,
                    status=CommunityMember.Status.ACCEPTED,
                    joined_at=timezone.now()
                )
                create_chat_for(community=community)
            update_community_embedding(community)
            return redirect("communities:detail", community_id=community.pk)
    else:
        form = CommunityForm()
    return render(request, "communities/community_form.html", {"form": form})


def detail(request, community_id):
    community = get_object_or_404(Community, pk=community_id)
    members = community.accepted_members().select_related("user")

    return render(request, "communities/community_detail.html", {
        "community": community,
        "members": members,
        "is_member": community.has_member(request.user),
        "can_join": community.join_mode == Community.JoinMode.OPEN and not community.members.filter(
            user=request.user, status=CommunityMember.Status.REMOVED).exists(),
    })


@require_POST
@transaction.atomic
def join(request, community_id):
    community = get_object_or_404(Community.objects.select_for_update(), pk=community_id)

    if community.has_member(request.user):
        messages.info(request, "You are already a member of this community.")
    elif community.members.filter(user=request.user, status=CommunityMember.Status.REMOVED).exists():
        messages.error(request, "You can't rejoin this community.")
    elif community.join_mode != Community.JoinMode.OPEN:
        messages.error(request, "This community is not open for direct joining.")
    elif community.is_full():
        messages.error(request, "This community is full.")
    else:
        # update_or_create also covers someone who has an old requested/declined row
        CommunityMember.objects.update_or_create(
            community=community,
            user=request.user,
            defaults={
                "role": CommunityMember.Role.MEMBER,
                "status": CommunityMember.Status.ACCEPTED,
                "joined_at": timezone.now(),
            }
        )
        messages.success(request, f"You joined {community.name}.")

    return redirect("communities:detail", community_id=community.pk)
