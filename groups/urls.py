from django.urls import path
from . import views

app_name = "groups"

urlpatterns = [
    path('', views.group_list, name="list"),
    path('new/', views.create, name="create"),
    path('<int:group_id>/', views.detail, name="detail"),
    path('<int:group_id>/join/', views.join, name="join"),
]
