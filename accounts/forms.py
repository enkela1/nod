from django import forms
from django.contrib.auth import get_user_model
from django.core.validators import MaxValueValidator
from datetime import date
from django.db import models
from django.core.validators import RegexValidator
from .models import Tag, TagType


def eighteen_years_ago():
    today = date.today()
    try:
        return today.replace(year=today.year - 18)
    except ValueError:  # today is Feb 29 and that year had no Feb 29
        return today.replace(year=today.year - 18, day=28)

this_year = date.today().year


class SignUpForm(forms.Form): 
    name = forms.CharField(label="Name", max_length=80)
    username = forms.CharField(label="Username", max_length=150)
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

    def clean_username(self):
        username = self.cleaned_data["username"]
        User = get_user_model()
        username = User.normalize_username(username)
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("This username is already in use.")
        return username

    def clean_email(self):
        User = get_user_model()
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("This email address is already in use.")
        return email


class LoginForm(forms.Form): 
    username = forms.CharField(label="Username", max_length=150)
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

class TagMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class AboutForm(forms.Form):
    city_context = TagMultipleChoiceField(
        label="What brings you to Munich?",
        queryset=Tag.objects.filter(type=TagType.CITY_CONTEXT),
        widget=forms.CheckboxSelectMultiple,
    )
    interest = TagMultipleChoiceField(
        label="Interests & hobbies",
        queryset=Tag.objects.filter(type=TagType.INTEREST),
        widget=forms.CheckboxSelectMultiple,
    )
    personality_trait = TagMultipleChoiceField(
        label="Interests & hobbies",
        queryset=Tag.objects.filter(type=TagType.PERSONALITY_TRAIT),
        widget=forms.CheckboxSelectMultiple,
    )
    min_age_pref = forms.IntegerField(label="Minimum age", min_value=18, initial=22)
    max_age_pref = forms.IntegerField(label="Maximum age", min_value=18, initial=30)


    
class QuestionsForm(forms.Form): 
    sunday_text = forms.CharField(label="A Sunday for me looks like...", max_length=200, widget=forms.Textarea, required=False)
    looking_for_text = forms.CharField(label="Right now I'm looking for...", max_length=200,widget=forms.Textarea, required=False)