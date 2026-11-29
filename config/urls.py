from django.contrib.auth import views as auth_views
from django.urls import include, path, reverse_lazy

from audit.views import audit_log
from obligations.views import my_day

urlpatterns = [
    path("", my_day, name="home"),
    path("logowanie/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("wyloguj/", auth_views.LogoutView.as_view(), name="logout"),
    path("haslo/", auth_views.PasswordChangeView.as_view(success_url=reverse_lazy("password_change_done")),
         name="password_change"),
    path("haslo/zmienione/", auth_views.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("klienci/", include("clients.urls")),
    path("", include("obligations.urls")),
    path("", include("documents.urls")),
    path("", include("tasks.urls")),
    path("", include("contracts.urls")),
    path("", include("billing.urls")),
    path("ustawienia/uzytkownicy/", include("accounts.urls")),
    path("ustawienia/dziennik/", audit_log, name="audit_log"),
]
