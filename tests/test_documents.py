import datetime as dt

import pytest
from django.urls import reverse

from audit.models import AuditEntry
from documents import services
from documents.models import DefaultDocumentItem, MonthlyRecord, MonthlyRecordItem, Reminder

from .conftest import login, make_client

D = dt.date
TODAY = D(2026, 11, 29)
S = MonthlyRecordItem.Status


@pytest.fixture
def kpir(anna, bartek):
    return make_client(anna, bartek, nip="9990000014", name="JDG Dokumenty", documents_due_day=10)


@pytest.fixture
def full_books(celina, bartek):
    return make_client(celina, bartek, nip="9990000020", name="Spółka Dokumenty", legal_form="llc",
                       bookkeeping="full", income_tax="cit", documents_due_day=7, documents_channel="ksef")


def test_periods():
    assert services.collection_period(D(2026, 11, 29)) == (2026, 10)
    assert services.collection_period(D(2027, 1, 3)) == (2026, 12)
    periods = services.recent_periods(D(2027, 1, 3), 12)
    assert periods[0] == (2026, 1) and periods[-1] == (2026, 12) and len(periods) == 12


def test_default_items_by_type(kpir, full_books):
    kpir_names = {d.name for d in services.default_items_for(kpir)}
    full_names = {d.name for d in services.default_items_for(full_books)}
    assert "Raporty kasowe" in full_names and "Raporty kasowe" not in kpir_names
    assert "Wyciągi bankowe" in kpir_names
    assert not any("kasy fiskalnej" in n for n in kpir_names)  # pozycja domyślnie wyłączona


def test_record_gets_items_and_status_follows_checklist(kpir, anna):
    services.load_default_items(kpir, anna, today=TODAY)
    record = services.create_record(kpir, 2026, 10)
    items = list(record.items.all())
    assert len(items) == kpir.document_items.count() > 2
    assert record.docs_status == "missing"
    services.set_item_status(items[0], S.DELIVERED, anna, today=TODAY)
    record.refresh_from_db()
    assert record.docs_status == "partial" and record.first_received_on == TODAY and record.complete_on is None
    services.set_item_status(items[1], S.NOT_APPLICABLE, anna, today=TODAY)
    for item in items[2:]:
        services.set_item_status(item, S.DELIVERED, anna, today=D(2026, 11, 30))
    record.refresh_from_db()
    assert record.docs_status == "complete" and record.complete_on == D(2026, 11, 30)
    assert record.first_received_on == TODAY
    services.set_item_status(items[0], S.MISSING, anna, today=TODAY)
    record.refresh_from_db()
    assert record.docs_status == "partial" and record.complete_on is None


def test_create_record_is_idempotent_and_ensure_records(kpir, full_books, anna):
    services.load_default_items(kpir, anna, today=TODAY)
    first = services.create_record(kpir, 2026, 10)
    again = services.create_record(kpir, 2026, 10)
    assert first.pk == again.pk and again.items.count() == kpir.document_items.count()
    assert services.ensure_records(today=TODAY) == 1      # brakowało tylko spółki
    assert services.ensure_records(today=TODAY) == 0
    assert MonthlyRecord.objects.count() == 2


def test_suspended_client_gets_no_automatic_record(kpir):
    kpir.status = "suspended"
    kpir.save()
    assert services.ensure_records(today=TODAY) == 0


def test_due_date_and_late(kpir, full_books):
    record = services.create_record(kpir, 2026, 10)
    assert record.due_date == D(2026, 11, 10)
    assert not record.is_late(D(2026, 11, 10)) and record.is_late(D(2026, 11, 11))
    dec = services.create_record(kpir, 2026, 12)
    assert dec.due_date == D(2027, 1, 10)  # przełom roku
    late = services.late_records(MonthlyRecord.objects.all(), today=TODAY)
    assert record in late and dec not in late
    kpir.documents_due_day = 31
    kpir.save()
    jan = services.create_record(kpir, 2027, 1)
    assert jan.due_date == D(2027, 2, 28)


def test_late_list_skips_complete_and_clients_without_due_day(kpir, full_books, anna):
    full_books.documents_due_day = None
    full_books.save()
    services.create_record(full_books, 2026, 10)
    record = services.create_record(kpir, 2026, 10)
    assert services.late_records(MonthlyRecord.objects.all(), today=TODAY) == [record]
    record.docs_status = MonthlyRecord.DocsStatus.COMPLETE
    record.save()
    assert services.late_records(MonthlyRecord.objects.all(), today=TODAY) == []


def test_missing_items_text(kpir, anna):
    services.add_client_item(kpir, "Wyciąg bankowy", anna, today=TODAY)
    services.add_client_item(kpir, "Faktury kosztowe", anna, today=TODAY)
    sep = services.create_record(kpir, 2026, 9)
    oct_ = services.create_record(kpir, 2026, 10)
    services.set_item_status(sep.items.get(name="Wyciąg bankowy"), S.DELIVERED, anna, today=TODAY)
    text = services.missing_items_text([sep, oct_])
    assert text == ("Za 09/2026:\n- Faktury kosztowe\n"
                    "Za 10/2026:\n- Faktury kosztowe\n- Wyciąg bankowy")  # kolejność: sort_order, potem nazwa


def test_new_client_item_added_to_open_current_records_only(kpir, anna):
    old = services.create_record(kpir, 2026, 8)
    current = services.create_record(kpir, 2026, 10)
    services.add_client_item(kpir, "Raport kasowy", anna, today=TODAY)
    assert current.items.count() == 1 and old.items.count() == 0


def test_deactivate_item_marks_current_missing_as_not_applicable(kpir, anna):
    item = services.add_client_item(kpir, "Raport kasowy", anna, today=TODAY)
    services.add_client_item(kpir, "Wyciąg", anna, today=TODAY)
    record = services.create_record(kpir, 2026, 10)
    services.deactivate_client_item(item, anna, today=TODAY)
    assert record.items.get(name="Raport kasowy").status == S.NOT_APPLICABLE
    assert services.create_record(kpir, 2026, 11).items.count() == 1  # nowe karty bez wyłączonej pozycji
    assert kpir.document_items.count() == 2  # nic nie usunięto


def test_changes_are_logged(kpir, anna):
    services.add_client_item(kpir, "Wyciąg", anna, today=TODAY)
    record = services.create_record(kpir, 2026, 10)
    services.set_item_status(record.items.get(), S.DELIVERED, anna, today=TODAY)
    types = set(AuditEntry.objects.filter(client=kpir).values_list("object_type", flat=True))
    assert {"pozycja listy dokumentów klienta", "dokument w karcie miesiąca", "karta miesiąca"} <= types


# --- Widoki i uprawnienia ---------------------------------------------------------------------

def test_employee_cannot_see_other_clients_records(client, anna, kpir, full_books):
    services.ensure_records()
    other = MonthlyRecord.objects.get(client=full_books)
    login(client, anna)
    assert client.get(reverse("documents:record", args=[other.pk])).status_code == 404
    assert client.get(reverse("documents:record_open", args=[full_books.pk, 2026, 10])).status_code == 404
    services.add_client_item(full_books, "Wyciąg", other.client.primary_owner)
    services.create_record(full_books, 2026, 1)
    item = MonthlyRecordItem.objects.filter(record__client=full_books).first()
    assert client.post(reverse("documents:item_set_status", args=[item.pk]), {"status": "delivered"}).status_code == 404
    assert client.post(reverse("documents:reminder_add", args=[other.pk]), {"date": "29.11.2026", "channel": "phone"}).status_code == 404
    assert client.post(reverse("documents:client_item_add", args=[full_books.pk]), {"name": "X"}).status_code == 404
    table = client.get(reverse("documents:table")).context["table"]
    assert [row[0] for row in table] == [kpir]
    late = client.get(reverse("documents:late")).context["records"]
    assert all(r.client == kpir for r in late)


def test_default_items_settings_owner_only(client, anna, owner):
    login(client, anna)
    assert client.get(reverse("documents:default_items")).status_code == 403
    login(client, owner)
    response = client.post(reverse("documents:default_items"), {
        "name": "Ewidencja przebiegu pojazdu", "cond_bookkeeping": ["kpir"], "sort_order": 200, "is_active": "on",
    })
    assert response.status_code == 302
    assert DefaultDocumentItem.objects.get(name="Ewidencja przebiegu pojazdu").cond_bookkeeping == ["kpir"]


def test_record_page_flow(client, anna, kpir):
    services.add_client_item(kpir, "Wyciąg", anna)
    login(client, anna)
    confirm = client.get(reverse("documents:record_open", args=[kpir.pk, 2026, 10]))
    assert confirm.status_code == 200 and not MonthlyRecord.objects.exists()  # GET niczego nie zakłada
    response = client.post(reverse("documents:record_open", args=[kpir.pk, 2026, 10]))
    record = MonthlyRecord.objects.get()
    assert response.url == reverse("documents:record", args=[record.pk])
    page = client.get(response.url)
    assert "Wyciąg" in page.content.decode()
    item = record.items.get()
    partial = client.post(reverse("documents:item_set_status", args=[item.pk]), {"status": "delivered"},
                          HTTP_HX_REQUEST="true")
    assert 'id="record-items"' in partial.content.decode()
    record.refresh_from_db()
    assert record.docs_status == "complete"
    client.post(reverse("documents:reminder_add", args=[record.pk]),
                {"date": "28.11.2026", "channel": "email", "note": "Prośba o wyciąg"})
    reminder = Reminder.objects.get()
    assert reminder.user == anna and reminder.date == D(2026, 11, 28)


def test_manual_status_when_no_checklist(client, anna, kpir):
    login(client, anna)
    record = services.create_record(kpir, 2026, 10)
    client.post(reverse("documents:record", args=[record.pk]),
                {"docs_status": "complete", "booking_status": "booked", "first_received_on": "", "complete_on": "",
                 "comment": ""})
    record.refresh_from_db()
    assert record.docs_status == "complete" and record.complete_on is not None
    assert record.booking_status == "booked"


def test_status_field_locked_when_checklist_exists(client, anna, kpir):
    services.add_client_item(kpir, "Wyciąg", anna)
    record = services.create_record(kpir, 2026, 10)
    login(client, anna)
    client.post(reverse("documents:record", args=[record.pk]),
                {"docs_status": "complete", "booking_status": "in_progress", "comment": ""})
    record.refresh_from_db()
    assert record.docs_status == "missing" and record.booking_status == "in_progress"


def test_ksef_fields_only_for_ksef_clients(client, celina, full_books, kpir, anna):
    login(client, celina)
    record = services.create_record(full_books, 2026, 10)
    form = client.get(reverse("documents:record", args=[record.pk])).context["form"]
    assert "ksef_downloaded" in form.fields
    client.post(reverse("documents:record", args=[record.pk]),
                {"docs_status": "missing", "booking_status": "not_started", "ksef_downloaded": "on", "comment": ""})
    record.refresh_from_db()
    assert record.ksef_downloaded and record.ksef_downloaded_on is not None
    login(client, anna)
    other = services.create_record(kpir, 2026, 10)
    assert "ksef_downloaded" not in client.get(reverse("documents:record", args=[other.pk])).context["form"].fields


def test_client_tab_and_dashboard(client, anna, kpir):
    services.add_client_item(kpir, "Wyciąg", anna)
    services.create_record(kpir, 2026, 1)  # dawno po terminie
    login(client, anna)
    tab = client.get(reverse("clients:detail_tab", args=[kpir.pk, "dokumenty"]))
    assert tab.status_code == 200
    assert "Za 01/2026" in tab.context["client_missing_text"]
    home = client.get(reverse("home"))
    assert any(r.client == kpir for r in home.context["late_documents"])
