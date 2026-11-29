from django.contrib.auth import views as auth_views
from django.shortcuts import render
from django.urls import include, path, reverse_lazy

from audit.views import audit_log
from clients.models import Client


def home(request):
    clients = Client.objects.visible_to(request.user).exclude(status=Client.Status.ENDED)
    return render(request, "home.html", {
        "my_clients": clients.filter(primary_owner=request.user).count(),
        "deputy_clients": clients.filter(deputy=request.user).count(),
    })


urlpatterns = [
    path("", home, name="home"),
    path("logowanie/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("wyloguj/", auth_views.LogoutView.as_view(), name="logout"),
    path("haslo/", auth_views.PasswordChangeView.as_view(success_url=reverse_lazy("password_change_done")),
         name="password_change"),
    path("haslo/zmienione/", auth_views.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("klienci/", include("clients.urls")),
    path("ustawienia/uzytkownicy/", include("accounts.urls")),
    path("ustawienia/dziennik/", audit_log, name="audit_log"),
]
