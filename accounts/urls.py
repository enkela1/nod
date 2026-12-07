from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.login_user, name="home"),
    path("profile/", views.profile, name="profile"),
    path('signup/', views.signup, name="signup"),
    path('onboarding/details/', views.onboarding_details, name="onboarding_details"),
    path("onboarding/about/", views.onboarding_about, name="onboarding_about"),
    path("onboarding/questions/", views.onboarding_questions, name="onboarding_questions"),
    path("onboarding/complete/", views.onboarding_complete, name="onboarding_complete"),
    path('login/', views.login_user, name="login"), 
    path("logout/", views.logout_user, name="logout")
]
