import io

from django.urls import reverse
from openpyxl import Workbook, load_workbook

from audit.models import AuditEntry
from clients.excel import COLUMNS, parse_import
from clients.models import Client

from .conftest import login

HEADERS = [c.header for c in COLUMNS]


def row(**values):
    defaults = {
        "Nazwa pełna": "Firma Importowa", "NIP": "999-000-00-14", "Forma prawna": "JDG", "Ewidencja": "KPiR",
        "Podatek dochodowy": "PIT skala", "Zaliczki": "miesięczne", "VAT": "czynny miesięczny (JPK_V7M)",
        "Opiekun": "anna", "Zastępca": "bartek",
    }
    defaults.update(values)
    return [defaults.get(h) for h in HEADERS]


def xlsx(*rows, headers=HEADERS) -> io.BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Klienci"
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = "klienci.xlsx"
    return buf


def test_parse_valid_rows(anna, bartek):
    results = parse_import(xlsx(
        row(),
        [None] * len(HEADERS),  # pusty wiersz jest pomijany
        row(**{"Nazwa pełna": "Druga", "NIP": 9990000020, "VAT": "kwartalny", "VAT-UE": "tak",
               "Termin ZUS": 20, "Opiekun": "Bartek", "Zastępca": "anna", "Status": "zawieszony"}),
    ))
    assert [r.ok for r in results] == [True, True], [r.errors for r in results]
    second = results[1].form.cleaned_data
    assert second["vat"] == "quarterly" and second["vat_eu"] is True and second["zus_payment_day"] == 20
    assert second["status"] == "suspended"
    assert Client.objects.count() == 0  # podgląd niczego nie zapisuje


def test_parse_reports_errors(anna, bartek, client_of_anna):
    results = parse_import(xlsx(
        row(**{"NIP": "1234567890"}),                                   # zła suma kontrolna
        row(**{"NIP": "9990000020", "Forma prawna": "korporacja"}),     # nieznana wartość
        row(**{"NIP": "9990000037", "Opiekun": "ktos", "VAT-UE": "może"}),
        row(**{"NIP": "9990000043", "Zastępca": "anna"}),               # zastępca = opiekun
        row(**{"NIP": client_of_anna.nip}),                             # już w systemie
        row(**{"NIP": "9990000066", "E-mail": "zly-adres"}),
        row(**{"NIP": "9990000072"}),
        row(**{"NIP": "9990000072"}),                                   # duplikat w pliku
    ))
    errors = ["; ".join(r.errors) for r in results]
    assert "Niepoprawny NIP" in errors[0]
    assert "korporacja" in errors[1]
    assert "ktos" in errors[2] and "może" in errors[2]
    assert "Zastępca musi być inną osobą" in errors[3]
    assert "już jest w systemie" in errors[4]
    assert "E-mail" in errors[5]
    assert results[6].ok
    assert "powtarza się w pliku" in errors[7]


def test_missing_required_columns(anna):
    from clients.excel import ImportFileError
    import pytest

    with pytest.raises(ImportFileError, match="NIP"):
        parse_import(xlsx(["Firma"], headers=["Nazwa pełna"]))


def test_import_flow_preview_then_save(client, owner, anna, bartek):
    login(client, owner)
    upload = xlsx(row(**{"Osoba kontaktowa": "Jan Kontakt", "Telefon": "500 100 200"}), row(**{"NIP": "9990000020"}))
    response = client.post(reverse("clients:import"), {"file": upload})
    assert response.status_code == 200
    assert response.context["error_count"] == 0
    assert Client.objects.count() == 0
    response = client.post(reverse("clients:import_confirm"))
    assert response.status_code == 302
    assert Client.objects.count() == 2
    first = Client.objects.get(nip="9990000014")
    assert first.contacts.get().full_name == "Jan Kontakt"
    assert AuditEntry.objects.filter(action=AuditEntry.Action.IMPORT, object_type="klient").count() == 2


def test_import_with_errors_saves_nothing(client, owner, anna, bartek):
    login(client, owner)
    client.post(reverse("clients:import"), {"file": xlsx(row(), row(**{"NIP": "1234567890"}))})
    response = client.post(reverse("clients:import_confirm"))
    assert response.status_code == 302
    assert Client.objects.count() == 0


def test_template_and_export_roundtrip(client, owner, client_of_anna, client_of_celina, anna, bartek):
    login(client, owner)
    template = load_workbook(io.BytesIO(client.get(reverse("clients:import_template")).content))
    assert template.sheetnames == ["Klienci", "Instrukcja"]
    assert template["Klienci"]["C1"].value == "NIP *"

    exported = client.get(reverse("clients:export"))
    assert exported["Content-Type"].startswith("application/vnd.openxmlformats")
    wb = load_workbook(io.BytesIO(exported.content))
    assert wb["Klienci"].max_row == 3  # nagłówek + 2 klientów

    # Wyeksportowany plik przechodzi walidację importu (poza tym, że NIP-y już są w bazie).
    Client.objects.all().delete()
    results = parse_import(io.BytesIO(exported.content))
    assert all(r.ok for r in results), [r.errors for r in results]


def test_export_respects_filters(client, owner, client_of_anna, client_of_celina, celina):
    login(client, owner)
    exported = client.get(reverse("clients:export"), {"owner": celina.pk})
    wb = load_workbook(io.BytesIO(exported.content))
    assert wb["Klienci"].max_row == 2
    assert wb["Klienci"]["A2"].value == "Sklep Celiny"
