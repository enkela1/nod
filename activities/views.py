from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Tag
from communities.models import Community
from .forms import ActivityForm, AskToJoinForm
from .models import Activity, ActivityParticipant
from ranking.services import rank_activities, update_activity_embedding

Status = ActivityParticipant.Status
Role = ActivityParticipant.Role


def activity_list(request):
    activities = Activity.upcoming().select_related("community").prefetch_related("tags")
    hosting = request.user.activity_participations.filter(role=Role.HOST, status=Status.ACCEPTED)
    activities = activities.exclude(pk__in=hosting.values("activity_id"))
    tags = Tag.objects.filter(activities__in=activities).distinct().order_by("name")

    selected_tag = request.GET.get("tag")
    if selected_tag:
        activities = activities.filter(tags__name=selected_tag)

    ranked = rank_activities(request.user, activities)
    top_activities = [activity for _, activity in ranked[:30]]
    return render(request, "activities/activity_list.html", {
        "activities": top_activities,
        "tags": tags,
        "selected_tag": selected_tag,
    })


def create(request, community_id=None):
    community = None
    if community_id is not None:
        community = get_object_or_404(Community, pk=community_id)
        if not community.is_admin(request.user):
            raise PermissionDenied("Only the community admin can create community activities.")

    if request.method == "POST":
        form = ActivityForm(request.POST, community=community)
        if form.is_valid():
            with transaction.atomic():
                activity = form.save(commit=False)
                activity.created_by = request.user
                activity.community = community
                if community is not None:
                    activity.join_mode = Activity.JoinMode.MEMBERS
                activity.save()
                form.save_m2m()
            messages.success(request, "Your activity is live.")
            update_activity_embedding(activity)
            return redirect("activities:detail", activity_id=activity.pk)
    else:
        form = ActivityForm(community=community)
    return render(request, "activities/activity_form.html", {"form": form, "community": community})


def detail(request, activity_id):
    activity = get_object_or_404(Activity.objects.select_related("community"), pk=activity_id)
    participation = activity.participation_for(request.user)
    is_host = activity.is_host(request.user)
    return render(request, "activities/activity_detail.html", {
        "activity": activity,
        "going": activity.accepted_participants().select_related("user"),
        "requests": activity.pending_requests().select_related("user") if is_host else [],
        "participation": participation,
        "is_host": is_host,
        "joins_directly": activity.joins_directly(request.user),
        "blocked_reason": activity.why_cannot_join(request.user),
        "ask_form": AskToJoinForm(),
    })


def _set_participation(activity, user, status, note=""):
    ActivityParticipant.objects.update_or_create(
        activity=activity,
        user=user,
        defaults={"status": status, "note": note, "requested_at": timezone.now(),
                  "responded_at": timezone.now() if status == Status.ACCEPTED else None},
    )


@require_POST
def join(request, activity_id):
    """'Join': open activities and community activities for members. No request needed."""
    with transaction.atomic():
        # lock the row so two people can't take the last spot at the same time
        activity = get_object_or_404(Activity.objects.select_for_update(), pk=activity_id)
        reason = activity.why_cannot_join(request.user)
        if reason:
            messages.error(request, reason)
        elif not activity.joins_directly(request.user):
            messages.error(request, "This activity needs a request. Use Ask to join.")
        else:
            _set_participation(activity, request.user, Status.ACCEPTED)
            messages.success(request, "You're in! Say hi to confirm your spot.")
    return redirect("activities:detail", activity_id=activity_id)


@require_POST
@transaction.atomic
def ask_to_join(request, activity_id):
    """'Ask to join': sends a request with an optional note; the host accepts or declines."""
    activity = get_object_or_404(Activity.objects.select_for_update(), pk=activity_id)
    form = AskToJoinForm(request.POST)
    reason = activity.why_cannot_join(request.user)
    participation = activity.participation_for(request.user)

    if reason:
        messages.error(request, reason)
    elif activity.joins_directly(request.user):
        messages.error(request, "No request needed here. Use Join.")
    elif participation and participation.status == Status.REQUESTED:
        messages.info(request, f"You already asked. Waiting for {activity.host_names()}.")
    elif participation and participation.status == Status.DECLINED:
        messages.error(request, "The host can't take you this time.")
    elif form.is_valid():
        _set_participation(activity, request.user, Status.REQUESTED, note=form.cleaned_data["note"])
        messages.success(request, f"Request sent. Waiting for {activity.host_names()}.")
    return redirect("activities:detail", activity_id=activity.pk)


@require_POST
def cancel_request(request, activity_id):
    updated = ActivityParticipant.objects.filter(
        activity_id=activity_id, user=request.user, status=Status.REQUESTED, role=Role.PARTICIPANT
    ).update(status=Status.WITHDRAWN)
    if updated:
        messages.info(request, "Request cancelled.")
    return redirect("activities:detail", activity_id=activity_id)


@require_POST
def leave(request, activity_id):
    updated = ActivityParticipant.objects.filter(
        activity_id=activity_id, user=request.user, status=Status.ACCEPTED, role=Role.PARTICIPANT
    ).update(status=Status.LEFT)
    if updated:
        messages.info(request, "You left the activity. Your spot is free for someone else.")
    return redirect("activities:detail", activity_id=activity_id)


@require_POST
def respond(request, activity_id, participant_id):
    """Host accepts or declines a request."""
    with transaction.atomic():
        activity = get_object_or_404(Activity.objects.select_for_update(), pk=activity_id)
        if not activity.is_host(request.user):
            raise PermissionDenied("Only the host can answer requests.")
        if activity.is_cancelled():
            raise PermissionDenied("This activity was cancelled.")
        participant = get_object_or_404(activity.pending_requests().select_for_update(), pk=participant_id)
        name = participant.user.name
        if request.POST.get("decision") == "accept":
            if activity.is_full():
                messages.error(request, "Your activity is full.")
            else:
                participant.status = Status.ACCEPTED
                participant.responded_at = timezone.now()
                participant.save(update_fields=["status", "responded_at"])
                messages.success(request, f"{name} is in. Waiting for them to say hi.")
        else:
            participant.status = Status.DECLINED
            participant.responded_at = timezone.now()
            participant.save(update_fields=["status", "responded_at"])
            messages.info(request, f"You declined {name}.")
    return redirect("activities:detail", activity_id=activity_id)


@require_POST
def cancel_activity(request, activity_id):
    activity = get_object_or_404(Activity, pk=activity_id)
    if not activity.is_host(request.user):
        raise PermissionDenied("Only the host can cancel this activity.")
    activity.status = Activity.Status.CANCELLED
    activity.save(update_fields=["status"])
    messages.info(request, "Activity cancelled. Everyone going will see it in their plans.")
    return redirect("activities:detail", activity_id=activity.pk)


def plans(request):
    """Simple version of the Plans tab: hosting, going and waiting for an answer."""
    upcoming = Activity.upcoming()
    mine = ActivityParticipant.objects.filter(
        user=request.user, activity__in=upcoming
    ).select_related("activity", "activity__community").order_by("activity__starts_at")
    return render(request, "activities/plans.html", {
        "hosting": [p.activity for p in mine if p.role == Role.HOST and p.status == Status.ACCEPTED],
        "going": [p.activity for p in mine if p.role == Role.PARTICIPANT and p.status == Status.ACCEPTED],
        "waiting": [p for p in mine if p.role == Role.PARTICIPANT and p.status == Status.REQUESTED],
    })
