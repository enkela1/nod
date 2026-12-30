from calendar import monthrange
from datetime import timedelta
from django import forms
from django.utils import timezone

from accounts.models import Tag, TagType
from .models import Activity


class ActivityForm(forms.ModelForm):

    class Meta:
        model = Activity
        fields = ["title", "tags", "description", "starts_at", "ends_at", "area", "address", "capacity", "join_mode"]
        labels = {
            "tags": "Category",
            "description": "The plan",
            "starts_at": "Start date and time",
            "ends_at": "End date and time",
            "area": "Neighborhood",
            "capacity": "Spots",
            "join_mode": "Who can join?",
        }
        help_texts = {
            "capacity": "Including you. Leave empty for unlimited spots.",
            "join_mode": "Ask to join: you choose who joins. Join: anyone can join straight away.",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "tags": forms.CheckboxSelectMultiple,
            "join_mode": forms.RadioSelect,
        }

    def __init__(self, *args, community=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.community = community
        # same as community creation: only interest tags as categories
        self.fields["tags"].queryset = Tag.objects.filter(type=TagType.INTEREST).order_by("name")
        if community is not None:
            # community activities: members always join straight away, so no choice here
            del self.fields["join_mode"]
        else:
            self.fields["join_mode"].choices = [(k, v) for k, v in Activity.JoinMode.choices
                                                if k != Activity.JoinMode.MEMBERS]

    def clean_starts_at(self):
        starts_at = self.cleaned_data["starts_at"]
        now = timezone.localtime()
        if starts_at <= now:
            raise forms.ValidationError("Pick a date and time in the future.")
        year_delta, month = divmod(now.month - 1 + 3, 12)
        year = now.year + year_delta
        last_day = monthrange(year, month + 1)[1]
        if starts_at > now.replace(year=year, month=month + 1, day=min(now.day, last_day)):
            raise forms.ValidationError("Pick a date within three months.")
        return starts_at

    def clean_ends_at(self):
        start = self.cleaned_data.get("starts_at")
        end = self.cleaned_data["ends_at"]
        if start and not timedelta(minutes=15) <= end - start <= timedelta(hours=24):
            raise forms.ValidationError("An activity must last between 15 minutes and 24 hours.")
        return end

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity is not None and capacity < 2:
            raise forms.ValidationError("An activity needs at least 2 spots, including you.")
        return capacity


class AskToJoinForm(forms.Form):
    note = forms.CharField(
        label="Your note",
        max_length=200,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Add a short note so the host knows a bit about you (optional).",
    )
