from django import forms
from django.contrib.auth import get_user_model
from django.core.validators import MaxValueValidator
from datetime import date
from itertools import groupby
from django.db import models
from django.core.validators import RegexValidator
from django.forms.models import ModelChoiceIterator
from .models import PROMPTS, Tag, TagLimit, TagType


def eighteen_years_ago():
    today = date.today()
    try:
        return today.replace(year=today.year - 18)
    except ValueError:  # today is Feb 29 and that year had no Feb 29
        return today.replace(year=today.year - 18, day=28)

this_year = date.today().year


class SignUpForm(forms.Form): 
    name = forms.CharField(label="Name", max_length=80)
    birthdate = forms.DateField(validators=[MaxValueValidator(eighteen_years_ago, message="You need to be at least 18 years old to use this app")],widget=forms.SelectDateWidget(
        years=range(this_year - 18, this_year - 101, -1)
    ))
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    agree_to_terms = forms.BooleanField(
        label="I accept the Terms & Conditions and Privacy Policy, including the no-harrasment rules",
        required=True,
        error_messages={'required': 'You must accept the terms to proceed.'}
    )

    def clean_email(self):
        User = get_user_model()
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("This email address is already in use.")
        return email


class LoginForm(forms.Form): 
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)



class Gender(models.TextChoices):
    WOMAN = "woman", "Woman"
    MAN = "man", "Man"
    NON_BINARY = "non_binary", "Non-binary"
    PREFER_NOT_TO_SAY = "prefer_not_to_say", "Prefer not to say"


class DetailsForm(forms.Form): 
    gender = forms.ChoiceField(label="Gender", choices=Gender)
    phone_number = forms.CharField(label="Phone Number",max_length=32,validators=[RegexValidator(r"^[0-9]+$", "Enter a valid phone number.")])
    instagram = forms.CharField(label="Instagram",max_length=30, required=False)
    linkedin = forms.CharField(label="LinkedIn", max_length=255, required=False)

class TagChoiceIterator(ModelChoiceIterator):
    def __iter__(self):
        for category, tags in groupby(self.queryset, key=lambda tag: tag.category):
            choices = [self.choice(tag) for tag in tags]
            if category is None:
                yield from choices
            else:
                yield (category.name, choices)


class TagCheckboxSelectMultiple(forms.CheckboxSelectMultiple):
    template_name = "accounts/widgets/tag_checkboxes.html"
    max_choices = None

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["max_choices"] = self.max_choices
        return context


class TagMultipleChoiceField(forms.ModelMultipleChoiceField):
    iterator = TagChoiceIterator
    widget = TagCheckboxSelectMultiple

    def __init__(self, tag_type, **kwargs):
        self.tag_type = tag_type
        self.max_choices = None
        queryset = (
            Tag.objects.filter(type=tag_type)
            .select_related("category")
            .order_by("category__position", "category__name", "position", "name")
        )
        super().__init__(queryset=queryset, **kwargs)

    def label_from_instance(self, obj):
        return obj.name

    def clean(self, value):
        tags = super().clean(value)
        if self.max_choices is not None and len(tags) > self.max_choices:
            raise forms.ValidationError(f"You can pick up to {self.max_choices}.", code="max_choices")
        return tags


class AboutForm(forms.Form):
    city_context = TagMultipleChoiceField(TagType.CITY_CONTEXT, label="What brings you to Munich?")
    interest = TagMultipleChoiceField(TagType.INTEREST, label="Interests & hobbies")
    personality_trait = TagMultipleChoiceField(TagType.PERSONALITY_TRAIT, label="What describes you best?")
    min_age_pref = forms.IntegerField(label="Minimum age", min_value=18, initial=22)
    max_age_pref = forms.IntegerField(label="Maximum age", min_value=18, initial=30)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        limits = dict(TagLimit.objects.values_list("type", "max_choices"))
        for field in self.fields.values():
            if isinstance(field, TagMultipleChoiceField):
                field.max_choices = limits.get(field.tag_type)
                field.widget.max_choices = field.max_choices
                if field.max_choices is None:
                    field.help_text = "Pick as many as you like."
                else:
                    field.help_text = f"Pick up to {field.max_choices}."


    
class QuestionsForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sections = []
        for title, prompts in PROMPTS:
            fields = []
            for key, label in prompts:
                self.fields[key] = forms.CharField(label=label, max_length=200, required=False,
                                                   widget=forms.Textarea(attrs={"rows": 2}))
                fields.append(self[key])
            self.sections.append((title, fields))

    def clean(self):
        data = super().clean()
        if not self.errors and not any(data.values()):
            raise forms.ValidationError("Answer at least one question.")
        return data
