from django.urls import path

from . import views

app_name = "contracts"

urlpatterns = [
    path("klienci/<int:pk>/umowy/nowa/", views.contract_form, name="contract_create"),
    path("klienci/<int:pk>/umowy/<int:contract_pk>/", views.contract_form, name="contract_edit"),
    path("klienci/<int:pk>/umowy/<int:contract_pk>/aneks/", views.annex_add, name="annex_add"),
    path("klienci/<int:pk>/pelnomocnictwa/nowe/", views.poa_form, name="poa_create"),
    path("klienci/<int:pk>/pelnomocnictwa/<int:poa_pk>/", views.poa_form, name="poa_edit"),
    path("skany/<slug:kind>/<int:pk>/", views.scan_download, name="scan"),
    path("umowy/wygasajace/", views.expiring_list, name="expiring"),
    path("umowy/braki/", views.missing_list, name="missing"),
    path("zespol/pelnomocnictwa/", views.proxy_list, name="proxy_list"),
]
