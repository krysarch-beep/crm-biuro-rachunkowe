from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    path("dokumenty/", views.documents_table, name="table"),
    path("dokumenty/spoznieni/", views.late_list, name="late"),
    path("dokumenty/karta/<int:pk>/", views.record_detail, name="record"),
    path("dokumenty/karta/<int:pk>/monit/", views.reminder_add, name="reminder_add"),
    path("dokumenty/pozycja/<int:pk>/status/", views.item_set_status, name="item_set_status"),
    path("dokumenty/klient/<int:client_pk>/<int:year>/<int:month>/", views.record_open, name="record_open"),
    path("klienci/<int:pk>/dokumenty/lista/dodaj/", views.client_item_add, name="client_item_add"),
    path("klienci/<int:pk>/dokumenty/lista/domyslne/", views.client_items_load_defaults, name="client_items_defaults"),
    path("klienci/<int:pk>/dokumenty/lista/<int:item_pk>/wylacz/", views.client_item_deactivate,
         name="client_item_deactivate"),
    path("ustawienia/dokumenty/", views.default_items, name="default_items"),
    path("ustawienia/dokumenty/<int:pk>/", views.default_items, name="default_item_edit"),
]
