from django import forms
from django.core.validators import MaxValueValidator
from datetime import date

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


class DetailsForm(forms.Form): 
    birth_date = forms.DateField(label="Date of Birth")
    pass