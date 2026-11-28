from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path('signup/', views.signup, name="signup"),
    path('onboarding/details/', views.onboarding_details, name="onboarding_details"),
    path("onboarding/about/", views.onboarding_about, name="onboarding_about"),
]
