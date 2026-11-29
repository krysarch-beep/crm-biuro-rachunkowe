from django.urls import path

from . import views

app_name = "obligations"

urlpatterns = [
    path("terminy/", views.deadline_list, name="deadline_list"),
    path("terminy/tabela/", views.deadline_grid, name="grid"),
    path("terminy/<int:pk>/", views.deadline_detail, name="deadline_detail"),
    path("terminy/<int:pk>/przelacz/", views.deadline_toggle, name="deadline_toggle"),
    path("terminy/<int:pk>/status/", views.deadline_set_status, name="deadline_set_status"),
    path("klienci/<int:pk>/obowiazki/dodaj/", views.obligations_add, name="obligations_add"),
    path("klienci/<int:pk>/obowiazki/<int:obligation_pk>/wylacz/", views.obligation_deactivate,
         name="obligation_deactivate"),
    path("ustawienia/szablony/", views.template_list, name="template_list"),
    path("ustawienia/szablony/nowy/", views.template_form, name="template_create"),
    path("ustawienia/szablony/<int:pk>/", views.template_form, name="template_edit"),
    path("ustawienia/dni-wolne/", views.days_off, name="days_off"),
    path("ustawienia/dni-wolne/<int:pk>/usun/", views.day_off_remove, name="day_off_remove"),
    path("ustawienia/generuj-terminy/", views.generate_now, name="generate_now"),
]
