from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.user_list, name="user_list"),
    path("nowy/", views.user_create, name="user_create"),
    path("<int:pk>/edycja/", views.user_edit, name="user_edit"),
    path("<int:pk>/aktywnosc/", views.user_toggle_active, name="user_toggle_active"),
    path("<int:pk>/haslo/", views.user_set_password, name="user_set_password"),
]
