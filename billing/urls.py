from django.urls import path

from . import views

app_name = "billing"

urlpatterns = [
    path("rozliczenia/", views.charge_list, name="list"),
    path("rozliczenia/nowa-pozycja/", views.charge_form, name="create"),
    path("rozliczenia/utworz-miesiac/", views.create_month, name="create_month"),
    path("rozliczenia/zestawienia/", views.reports, name="reports"),
    path("rozliczenia/eksport/", views.export_charges, name="export"),
    path("rozliczenia/<int:pk>/", views.charge_form, name="edit"),
    path("rozliczenia/<int:pk>/faktura/", views.charge_invoice, name="invoice"),
    path("rozliczenia/<int:pk>/zaplacono/", views.charge_paid, name="paid"),
    path("klienci/<int:client_pk>/stawki/dodaj/", views.rate_add, name="rate_add"),
]
