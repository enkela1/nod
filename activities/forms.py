from django import forms
from django.utils import timezone

from accounts.models import Tag, TagType
from .models import Activity


class ActivityForm(forms.ModelForm):

    class Meta:
        model = Activity
        fields = ["title", "tags", "description", "starts_at", "area", "capacity", "join_mode"]
        labels = {
            "tags": "Category",
            "description": "The plan",
            "starts_at": "Date and time",
            "capacity": "Spots",
            "join_mode": "Who can join?",
        }
        help_texts = {
            "capacity": "Including you.",
            "join_mode": "Ask to join: you choose who joins. Join: anyone can join straight away.",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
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

    def clean_starts_at(self):
        starts_at = self.cleaned_data["starts_at"]
        if starts_at < timezone.now():
            raise forms.ValidationError("Pick a date and time in the future.")
        return starts_at

    def clean_capacity(self):
        capacity = self.cleaned_data["capacity"]
        if capacity < 2:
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
