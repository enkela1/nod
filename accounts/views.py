from django.shortcuts import render, redirect
from .forms import SignUpForm, DetailsForm, AboutForm, QuestionsForm, LoginForm
from django.contrib.auth import get_user_model, login, authenticate, logout
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from .models import ONBOARDING_COMPLETE, TagType, ProfileAnswer
from ranking.services import update_user_embedding


@login_not_required
def signup(request):
    User = get_user_model()
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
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


@login_not_required
def login_user(request): 
    if request.method == "POST": 
        form = LoginForm(request.POST)
        if form.is_valid():
            password = form.cleaned_data["password"]
            user = authenticate(request, email=form.cleaned_data["email"], password=password)
            if user is not None: 
                login(request, user)
                return redirect("activities:list")
            else: 
                form = LoginForm()
                return render(request, "accounts/login.html", {"form": form, "error_message": "Your password or email is incorrect"})
    else: 
        form = LoginForm()   
    return render(request, "accounts/login.html", {"form": form})         
                # no backend authenticated the credentials


def logout_user(request): 
    logout(request)
    return redirect("accounts:login")


def profile(request):
    return render(request, "accounts/profile.html", {
        "created_communities": request.user.created_communities.all(),
        "profile_tags": request.user.tags.order_by("type", "position", "name"),
    })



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



def onboarding_about(request):
    user = request.user
    if request.method == "POST":
        form = AboutForm(request.POST)
        if form.is_valid():
            city_context = form.cleaned_data["city_context"]
            interest = form.cleaned_data["interest"]
            personality_trait = form.cleaned_data["personality_trait"]
            user.tags.set([*city_context, *interest, *personality_trait])
            min_age_pref = form.cleaned_data["min_age_pref"]
            max_age_pref = form.cleaned_data["max_age_pref"]
            user.min_age_pref = min_age_pref
            user.max_age_pref = max_age_pref
            user.save(update_fields=[
                             "min_age_pref", "max_age_pref"
                        ])
            return redirect("accounts:onboarding_questions")
    else:
        form = AboutForm(initial={
            "city_context": user.tags.filter(type=TagType.CITY_CONTEXT),
            "interest": user.tags.filter(type=TagType.INTEREST),
            "personality_trait": user.tags.filter(type=TagType.PERSONALITY_TRAIT),
            "min_age_pref": user.min_age_pref,
            "max_age_pref": user.max_age_pref,
        })
    return render(request, "accounts/about.html", {"form": form})


def onboarding_questions(request):
    user = request.user
    if request.method == "POST":
        form = QuestionsForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user.profile_answers.all().delete()
                ProfileAnswer.objects.bulk_create([
                    ProfileAnswer(user=user, prompt=prompt, answer=answer)
                    for prompt, answer in form.cleaned_data.items() if answer
                ])
                user.onboarding_progress = ONBOARDING_COMPLETE
                user.save(update_fields=["onboarding_progress"])
            update_user_embedding(user)
            return redirect("accounts:onboarding_complete")
    else:
        form = QuestionsForm(initial=dict(user.profile_answers.values_list("prompt", "answer")))
    return render(request, "accounts/questions.html", {"form": form})


def onboarding_complete(request):
    if request.user.onboarding_progress != ONBOARDING_COMPLETE:
        return redirect("accounts:onboarding_questions")
    return render(request, "accounts/onboarding_complete.html")
