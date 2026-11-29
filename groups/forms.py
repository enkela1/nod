from django import forms
from .models import Group


class GroupForm(forms.ModelForm):

    class Meta:
        model = Group
        fields = ["name", "description", "max_members", "usual_location", "tags"]
        labels = {
            "max_members": "Max members",
            "usual_location": "Usual location",
        }
        help_texts = {
            "max_members": "Leave the field empty for unlimited members.",
            "description": "What the group is about and when you usually meet.",}

        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "tags": forms.CheckboxSelectMultiple,
        }
