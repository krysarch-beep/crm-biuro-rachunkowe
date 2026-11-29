from django.urls import path

from . import views, views_excel

app_name = "clients"

urlpatterns = [
    path("", views.client_list, name="list"),
    path("nowy/", views.client_create, name="create"),
    path("eksport/", views_excel.export_clients, name="export"),
    path("import/", views_excel.import_upload, name="import"),
    path("import/szablon/", views_excel.import_template, name="import_template"),
    path("import/zapisz/", views_excel.import_confirm, name="import_confirm"),
    path("<int:pk>/", views.client_detail, name="detail"),
    path("<int:pk>/edycja/", views.client_edit, name="edit"),
    path("<int:pk>/notatki/dodaj/", views.note_add, name="note_add"),
    path("<int:pk>/kontakty/nowy/", views.contact_form, name="contact_create"),
    path("<int:pk>/kontakty/<int:contact_pk>/", views.contact_form, name="contact_edit"),
    path("<int:pk>/kontakty/<int:contact_pk>/archiwizuj/", views.contact_archive, name="contact_archive"),
    path("<int:pk>/<slug:tab>/", views.client_detail, name="detail_tab"),
]
