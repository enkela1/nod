from django.urls import path
from . import views

app_name = "communities"

urlpatterns = [
    path('', views.community_list, name="list"),
    path('new/', views.create, name="create"),
    path('<int:community_id>/', views.detail, name="detail"),
    path('<int:community_id>/join/', views.join, name="join"),
]
