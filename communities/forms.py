from django import forms
from .models import Community


class CommunityForm(forms.ModelForm):

    class Meta:
        model = Community
        fields = ["name", "description", "max_members", "usual_location", "tags"]
        labels = {
            "max_members": "Max members",
            "usual_location": "Usual location",
        }
        help_texts = {
            "max_members": "Leave the field empty for unlimited members.",
            "description": "What the community is about and when you usually meet.",}

        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "tags": forms.CheckboxSelectMultiple,
        }
