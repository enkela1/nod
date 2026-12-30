from django.urls import path
from . import views

app_name = "activities"

urlpatterns = [
    path("", views.activity_list, name="list"),
    path("new/", views.create, name="create"),
    path("new/community/<int:community_id>/", views.create, name="create_for_community"),
    path("plans/", views.plans, name="plans"),
    path("<int:activity_id>/", views.detail, name="detail"),
    path("<int:activity_id>/join/", views.join, name="join"),
    path("<int:activity_id>/ask/", views.ask_to_join, name="ask_to_join"),
    path("<int:activity_id>/cancel-request/", views.cancel_request, name="cancel_request"),
    path("<int:activity_id>/leave/", views.leave, name="leave"),
    path("<int:activity_id>/cancel/", views.cancel_activity, name="cancel"),
    path("<int:activity_id>/requests/<int:participant_id>/", views.respond, name="respond"),
]
