from django.urls import path

from . import views

app_name = "tasks"

urlpatterns = [
    path("zadania/", views.task_list, name="list"),
    path("zadania/nowe/", views.task_form, name="create"),
    path("zadania/<int:pk>/", views.task_form, name="edit"),
    path("zadania/<int:pk>/przelacz/", views.task_toggle, name="toggle"),
    path("zespol/nieobecnosci/", views.absence_list, name="absences"),
    path("zespol/nieobecnosci/<int:pk>/odwolaj/", views.absence_cancel, name="absence_cancel"),
    path("zespol/obciazenie/", views.workload_view, name="workload"),
    path("zespol/przepisanie-klientow/", views.reassign, name="reassign"),
    path("pulpit-wlasciciela/", views.owner_dashboard, name="owner_dashboard"),
]
