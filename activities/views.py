from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Tag
from groups.models import Group
from .forms import ActivityForm, AskToJoinForm
from .models import Activity, ActivityParticipant

Status = ActivityParticipant.Status


def activity_list(request):
    activities = Activity.upcoming().select_related("host", "group").prefetch_related("tags")
    selected_tag = request.GET.get("tag")
    if selected_tag:
        activities = activities.filter(tags__name=selected_tag)

    # TODO: ranking app orders these by match; for now soonest first
    tags = Tag.objects.filter(activities__isnull=False).distinct().order_by("name")
    return render(request, "activities/activity_list.html", {
        "activities": activities,
        "tags": tags,
        "selected_tag": selected_tag,
    })


@login_required(login_url="accounts:signup")
def create(request, group_id=None):
    group = None
    if group_id is not None:
        group = get_object_or_404(Group, pk=group_id)
        if not group.is_admin(request.user):
            raise PermissionDenied("Only the group admin can create group activities.")

    if request.method == "POST":
        form = ActivityForm(request.POST, group=group)
        if form.is_valid():
            with transaction.atomic():
                activity = form.save(commit=False)
                activity.host = request.user
                activity.group = group
                if group is not None:
                    activity.join_mode = Activity.JoinMode.OPEN
                activity.save()
                form.save_m2m()
                # TODO: when chat app is ready, this should create the chat at the same moment the activity is saved
            messages.success(request, "Your activity is live.")
            return redirect("activities:detail", activity_id=activity.pk)
    else:
        form = ActivityForm(group=group)
    return render(request, "activities/activity_form.html", {"form": form, "group": group})


def detail(request, activity_id):
    activity = get_object_or_404(Activity.objects.select_related("host", "group"), pk=activity_id)
    participation = activity.participation_for(request.user)
    is_host = activity.is_host(request.user)
    return render(request, "activities/activity_detail.html", {
        "activity": activity,
        "going": activity.accepted_participants().select_related("user"),
        "requests": activity.pending_requests().select_related("user") if is_host else [],
        "participation": participation,
        "is_host": is_host,
        "blocked_reason": activity.why_cannot_join(request.user),
        "ask_form": AskToJoinForm(),
    })


def _set_participation(activity, user, status, note=""):
    ActivityParticipant.objects.update_or_create(
        activity=activity,
        user=user,
        defaults={"status": status, "note": note, "responded_at": timezone.now() if status == Status.ACCEPTED else None},
    )


@login_required(login_url="accounts:signup")
@require_POST
def join(request, activity_id):
    """'Join': open activities and group activities for members. No request needed."""
    with transaction.atomic():
        # lock the row so two people can't take the last spot at the same time
        activity = get_object_or_404(Activity.objects.select_for_update(), pk=activity_id)
        reason = activity.why_cannot_join(request.user)
        if reason:
            messages.error(request, reason)
        elif not activity.joins_straight_away():
            messages.error(request, "This activity needs a request. Use Ask to join.")
        else:
            _set_participation(activity, request.user, Status.ACCEPTED)
            messages.success(request, "You're in! Say hi to confirm your spot.")
    return redirect("activities:detail", activity_id=activity_id)


@login_required(login_url="accounts:signup")
@require_POST
def ask_to_join(request, activity_id):
    """'Ask to join': sends a request with an optional note; the host accepts or declines."""
    activity = get_object_or_404(Activity, pk=activity_id)
    form = AskToJoinForm(request.POST)
    reason = activity.why_cannot_join(request.user)
    participation = activity.participation_for(request.user)

    if reason:
        messages.error(request, reason)
    elif activity.joins_straight_away():
        messages.error(request, "No request needed here. Use Join.")
    elif participation and participation.status == Status.REQUESTED:
        messages.info(request, f"You already asked. Waiting for {activity.host.name or activity.host.username}.")
    elif participation and participation.status == Status.DECLINED:
        messages.error(request, "The host can't take you this time.")
    elif form.is_valid():
        _set_participation(activity, request.user, Status.REQUESTED, note=form.cleaned_data["note"])
        messages.success(request, f"Request sent. Waiting for {activity.host.name or activity.host.username}.")
    return redirect("activities:detail", activity_id=activity.pk)


@login_required(login_url="accounts:signup")
@require_POST
def cancel_request(request, activity_id):
    ActivityParticipant.objects.filter(
        activity_id=activity_id, user=request.user, status=Status.REQUESTED
    ).delete()
    messages.info(request, "Request cancelled.")
    return redirect("activities:detail", activity_id=activity_id)


@login_required(login_url="accounts:signup")
@require_POST
def leave(request, activity_id):
    updated = ActivityParticipant.objects.filter(
        activity_id=activity_id, user=request.user, status=Status.ACCEPTED
    ).update(status=Status.LEFT)
    if updated:
        messages.info(request, "You left the activity. Your spot is free for someone else.")
    return redirect("activities:detail", activity_id=activity_id)


@login_required(login_url="accounts:signup")
@require_POST
def respond(request, activity_id, participant_id):
    """Host accepts or declines a request."""
    with transaction.atomic():
        activity = get_object_or_404(Activity.objects.select_for_update(), pk=activity_id)
        if not activity.is_host(request.user):
            raise PermissionDenied("Only the host can answer requests.")
        participant = get_object_or_404(
            ActivityParticipant, pk=participant_id, activity=activity, status=Status.REQUESTED
        )
        name = participant.user.name or participant.user.username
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


@login_required(login_url="accounts:signup")
@require_POST
def cancel_activity(request, activity_id):
    activity = get_object_or_404(Activity, pk=activity_id)
    if not activity.is_host(request.user):
        raise PermissionDenied("Only the host can cancel this activity.")
    activity.status = Activity.Status.CANCELLED
    activity.save(update_fields=["status"])
    messages.info(request, "Activity cancelled. Everyone going will see it in their plans.")
    return redirect("activities:detail", activity_id=activity.pk)


@login_required(login_url="accounts:signup")
def plans(request):
    """Simple version of the Plans tab: hosting, going and waiting for an answer."""
    upcoming = Activity.upcoming().select_related("host", "group")
    mine = ActivityParticipant.objects.filter(
        user=request.user, activity__in=upcoming
    ).select_related("activity", "activity__host")
    return render(request, "activities/plans.html", {
        "hosting": upcoming.filter(host=request.user),
        "going": [p.activity for p in mine if p.status == Status.ACCEPTED],
        "waiting": [p for p in mine if p.status == Status.REQUESTED],
    })
