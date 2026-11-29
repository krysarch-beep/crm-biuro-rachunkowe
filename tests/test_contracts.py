import datetime as dt

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from audit.models import AuditEntry
from clients.models import Client
from contracts import services
from contracts.models import Contract, ContractAnnex, PowerOfAttorney

from .conftest import login, make_client

D = dt.date
TODAY = D(2026, 11, 29)
PDF = b"%PDF-1.4\n% plik testowy\n%%EOF\n"


@pytest.fixture(autouse=True)
def media_in_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "zalaczniki"


@pytest.fixture
def client_a(anna, bartek):
    return make_client(anna, bartek, nip="9990000014", name="Klient Anny")


@pytest.fixture
def client_c(celina, bartek):
    return make_client(celina, bartek, nip="9990000020", name="Klient Celiny")


def pdf(name="skan.pdf", content=PDF):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


# --- Logika ------------------------------------------------------------------------------------

def test_contract_active_rules(client_a):
    c = Contract.objects.create(client=client_a, signed_on=D(2024, 1, 1), valid_to=D(2026, 12, 31))
    assert c.is_active(TODAY) and not c.is_active(D(2027, 1, 1)) and not c.is_active(D(2023, 12, 31))
    c.terminated_on = D(2026, 12, 1)
    c.save()
    assert c.is_active(D(2026, 11, 30)) and not c.is_active(D(2026, 12, 1))
    assert list(Contract.objects.active_on(D(2026, 11, 30))) == [c]
    assert not Contract.objects.active_on(D(2026, 12, 1)).exists()


def test_poa_status(client_a, anna):
    p = PowerOfAttorney.objects.create(client=client_a, kind="upl1", proxy=anna, valid_until=D(2026, 12, 31))
    assert p.status(TODAY) == "aktywne" and p.status(D(2027, 1, 1)) == "wygasłe"
    p.revoked_on = D(2026, 12, 10)
    assert p.status(D(2026, 12, 10)) == "odwołane"
    indefinite = PowerOfAttorney.objects.create(client=client_a, kind="pps1")
    assert indefinite.status(D(2040, 1, 1)) == "aktywne"


def test_expiring_60_and_30_days(client_a, client_c, anna):
    soon = Contract.objects.create(client=client_a, signed_on=D(2024, 1, 1), valid_to=TODAY + dt.timedelta(days=20))
    later = PowerOfAttorney.objects.create(client=client_c, kind="upl1", valid_until=TODAY + dt.timedelta(days=45))
    PowerOfAttorney.objects.create(client=client_a, kind="pps1", valid_until=TODAY + dt.timedelta(days=61))
    PowerOfAttorney.objects.create(client=client_a, kind="zus_pel", valid_until=TODAY + dt.timedelta(days=10),
                                   revoked_on=TODAY - dt.timedelta(days=1))  # odwołane — bez alertu
    items = services.expiring(Client.objects.all(), TODAY)
    assert [i.obj for i in items] == [soon, later]
    assert items[0].urgent and not items[1].urgent
    assert [i.obj for i in services.expiring(Client.objects.filter(pk=client_a.pk), TODAY)] == [soon]


def test_missing_contract_and_upl1(client_a, client_c, anna):
    Contract.objects.create(client=client_a, signed_on=D(2024, 1, 1))
    PowerOfAttorney.objects.create(client=client_a, kind="upl1", proxy=anna)
    PowerOfAttorney.objects.create(client=client_c, kind="upl1", valid_until=TODAY - dt.timedelta(days=1))  # wygasłe
    rows = services.missing(Client.objects.all(), TODAY)
    assert [(r.client, r.no_contract, r.no_upl1) for r in rows] == [(client_c, True, True)]
    client_c.status = Client.Status.ENDED
    client_c.save()
    assert services.missing(Client.objects.all(), TODAY) == []


def test_proxy_powers(client_a, client_c, anna, bartek):
    active = PowerOfAttorney.objects.create(client=client_a, kind="upl1", proxy=anna)
    PowerOfAttorney.objects.create(client=client_c, kind="upl1", proxy=anna, revoked_on=TODAY)
    PowerOfAttorney.objects.create(client=client_c, kind="pps1", proxy=bartek)
    assert list(services.proxy_powers(anna, TODAY)) == [active]


# --- Widoki, skany, uprawnienia ---------------------------------------------------------------

def test_add_contract_with_scan_and_download(client, anna, client_a):
    login(client, anna)
    response = client.post(reverse("contracts:contract_create", args=[client_a.pk]), {
        "kind": "Umowa o prowadzenie KPiR", "signed_on": "01.02.2024", "valid_to": "", "notice_period": "3 miesiące",
        "terminated_on": "", "notes": "", "scan": pdf(),
    })
    assert response.status_code == 302
    contract = Contract.objects.get()
    assert contract.client == client_a and contract.scan.name.startswith(f"klient_{client_a.pk}/")
    assert "skan" not in contract.scan.name  # losowa nazwa pliku
    download = client.get(reverse("contracts:scan", args=["umowa", contract.pk]))
    assert download.status_code == 200 and download["Content-Type"] == "application/pdf"
    assert b"".join(download.streaming_content) == PDF
    assert AuditEntry.objects.filter(object_type="umowa", client=client_a).exists()


def test_non_pdf_scan_rejected(client, anna, client_a):
    login(client, anna)
    response = client.post(reverse("contracts:poa_create", args=[client_a.pk]), {
        "kind": "upl1", "description": "", "proxy": anna.pk, "filed_on": "", "valid_until": "", "revoked_on": "",
        "notes": "", "scan": pdf("wirus.pdf", b"MZ\x90\x00 to nie pdf"),
    })
    assert response.status_code == 200
    assert "scan" in response.context["form"].errors
    assert not PowerOfAttorney.objects.exists()


def test_scan_size_limit(client, anna, client_a, settings):
    settings.MAX_SCAN_SIZE = 10
    login(client, anna)
    response = client.post(reverse("contracts:contract_create", args=[client_a.pk]), {
        "kind": "Umowa", "signed_on": "01.02.2024", "scan": pdf(),
    })
    assert "za duży" in str(response.context["form"].errors["scan"])


def test_employee_cannot_access_other_clients_contracts_or_scans(client, anna, celina, client_c):
    contract = Contract.objects.create(client=client_c, signed_on=D(2024, 1, 1),
                                       scan=SimpleUploadedFile("x.pdf", PDF))
    poa = PowerOfAttorney.objects.create(client=client_c, kind="upl1", scan=SimpleUploadedFile("y.pdf", PDF))
    annex = ContractAnnex.objects.create(contract=contract, signed_on=D(2025, 1, 1), description="stawka",
                                         scan=SimpleUploadedFile("z.pdf", PDF))
    login(client, anna)
    for kind, obj in [("umowa", contract), ("pelnomocnictwo", poa), ("aneks", annex)]:
        assert client.get(reverse("contracts:scan", args=[kind, obj.pk])).status_code == 404
    assert client.get(reverse("contracts:contract_edit", args=[client_c.pk, contract.pk])).status_code == 404
    assert client.get(reverse("contracts:poa_create", args=[client_c.pk])).status_code == 404
    assert client.get(reverse("contracts:annex_add", args=[client_c.pk, contract.pk])).status_code == 404
    assert client.get(reverse("clients:detail_tab", args=[client_c.pk, "umowy"])).status_code == 404
    login(client, celina)
    assert client.get(reverse("contracts:scan", args=["umowa", contract.pk])).status_code == 200


def test_cannot_edit_contract_through_other_client_url(client, anna, client_a, client_c):
    contract = Contract.objects.create(client=client_c, signed_on=D(2024, 1, 1))
    login(client, anna)
    assert client.get(reverse("contracts:contract_edit", args=[client_a.pk, contract.pk])).status_code == 404


def test_lists_respect_visibility(client, anna, client_a, client_c):
    PowerOfAttorney.objects.create(client=client_c, kind="upl1", valid_until=dt.date.today() + dt.timedelta(days=5))
    login(client, anna)
    assert client.get(reverse("contracts:expiring")).context["items"] == []
    rows = client.get(reverse("contracts:missing")).context["rows"]
    assert [r.client for r in rows] == [client_a]


def test_proxy_list_owner_only(client, anna, owner):
    login(client, anna)
    assert client.get(reverse("contracts:proxy_list")).status_code == 403
    login(client, owner)
    assert client.get(reverse("contracts:proxy_list"), {"pracownik": anna.pk}).status_code == 200


def test_annex_and_client_tab(client, anna, client_a):
    contract = Contract.objects.create(client=client_a, signed_on=D(2024, 1, 1))
    login(client, anna)
    client.post(reverse("contracts:annex_add", args=[client_a.pk, contract.pk]),
                {"signed_on": "01.01.2026", "description": "Zmiana stawki"})
    assert contract.annexes.get().description == "Zmiana stawki"
    tab = client.get(reverse("clients:detail_tab", args=[client_a.pk, "umowy"]))
    assert tab.context["has_active_contract"] and not tab.context["has_active_upl1"]
    assert "Zmiana stawki" in tab.content.decode()


def test_dashboards_show_expiring(client, anna, owner, client_a):
    Contract.objects.create(client=client_a, signed_on=D(2024, 1, 1), valid_to=dt.date.today() + dt.timedelta(days=15))
    login(client, anna)
    assert len(client.get(reverse("home")).context["expiring"]) == 1
    login(client, owner)
    assert len(client.get(reverse("tasks:owner_dashboard")).context["expiring"]) == 1


def test_backup_mirrors_scans(settings, tmp_path, monkeypatch):
    import sqlite3

    from maintenance import backup

    db = tmp_path / "crm.sqlite3"
    sqlite3.connect(db).close()
    monkeypatch.setattr(backup, "database_path", lambda: db)
    settings.DATA_DIR = tmp_path
    settings.BACKUP_LOCAL_DIR = tmp_path / "kopie"
    scan = settings.MEDIA_ROOT / "klient_1" / "abc.pdf"
    scan.parent.mkdir(parents=True)
    scan.write_bytes(PDF)
    usb = tmp_path / "usb"
    result = backup.make_backup(external_dir=str(usb))
    assert result.attachments_copied == 1 and (usb / "zalaczniki" / "klient_1" / "abc.pdf").read_bytes() == PDF
    assert backup.make_backup(external_dir=str(usb)).attachments_copied == 0  # bez zmian — nic nie kopiuje
