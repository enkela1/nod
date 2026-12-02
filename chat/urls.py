from django.urls import path 
from . import views



app_name = "chat"

urlpatterns = [
    path("", views.chat_list, name="chat_list"),
    path('<int:id>/', views.room, name="chats_room"), 
    path('<int:id>/send', views.send, name="send_message")
]