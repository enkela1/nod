from django import forms
from .models import Community


class CommunityForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tags"].queryset = self.fields["tags"].queryset.exclude(type="language")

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
