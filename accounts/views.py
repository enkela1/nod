from django.shortcuts import render, redirect
from .forms import SignUpForm, DetailsForm
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required

def signup(request):
    User = get_user_model()
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data["username"],
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password"],
                name=form.cleaned_data["name"],
                birthdate=form.cleaned_data["birthdate"],
                onboarding_progress="1",
            )
            login(request, user)
            return redirect("accounts:onboarding_details")
    else:  
        form = SignUpForm()       
    return render(request, "accounts/signup.html", {"form": form})




@login_required(login_url="accounts:signup")
def onboarding_details(request):
    if request.method == "POST":
        form = DetailsForm(request.POST)
        if form.is_valid():
            user = request.user
            user.gender = form.cleaned_data["gender"]
            user.phone_number = form.cleaned_data["phone_number"]
            user.instagram = form.cleaned_data["instagram"]
            user.linkedin = form.cleaned_data["linkedin"]
            user.onboarding_progress = "2"
            user.save(update_fields=[
                "gender", "phone_number", "instagram", "linkedin",
                "onboarding_progress",
            ])
            return redirect("accounts:onboarding_about")
    else: 
        form = DetailsForm()  
    return render(request, "accounts/details.html", {"form": form})      


@login_required(login_url="accounts:signup")
def onboarding_about(request):
    return render(request, "accounts/about.html")
