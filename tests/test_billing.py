import datetime as dt
from decimal import Decimal

import pytest
from django.db import IntegrityError
from django.urls import reverse

from audit.models import AuditEntry
from billing import services
from billing.models import Charge, ClientRate
from billing.templatetags.money import zl

from .conftest import login, make_client

D = dt.date


@pytest.fixture
def client_a(anna, bartek):
    return make_client(anna, bartek, nip="9990000014", name="Klient Anny")


@pytest.fixture
def client_b(celina, bartek):
    return make_client(celina, bartek, nip="9990000020", name="Klient Celiny")


def test_money_format():
    assert zl(Decimal("1234.5")) == "1\xa0234,50\xa0zł"
    assert zl(Decimal("0")) == "0,00\xa0zł"
    assert zl(Decimal("1234567.891")) == "1\xa0234\xa0567,89\xa0zł"
    assert zl(None) == "—"


def test_rate_history(client_a):
    ClientRate.objects.create(client=client_a, amount=Decimal("500"), valid_from=D(2025, 1, 1))
    ClientRate.objects.create(client=client_a, amount=Decimal("600"), valid_from=D(2026, 7, 1))
    ClientRate.objects.create(client=client_a, amount=Decimal("650"), valid_from=D(2026, 11, 15))  # w trakcie miesiąca
    assert services.rate_for(client_a, 2024, 12) is None
    assert services.rate_for(client_a, 2026, 6).amount == Decimal("500")
    assert services.rate_for(client_a, 2026, 7).amount == Decimal("600")
    assert services.rate_for(client_a, 2026, 11).amount == Decimal("600")   # zmiana od 15.11 → od grudnia
    assert services.rate_for(client_a, 2026, 12).amount == Decimal("650")


def test_monthly_charges_created_once_and_skip_clients_without_rate(client_a, client_b, owner):
    ClientRate.objects.create(client=client_a, amount=Decimal("800.00"), valid_from=D(2026, 1, 1))
    created, without_rate = services.create_monthly_charges(2026, 11, owner)
    assert created == 1 and without_rate == [client_b]
    charge = Charge.objects.get()
    assert charge.amount == Decimal("800.00") and charge.description == "Ryczałt za listopad 2026"
    assert services.create_monthly_charges(2026, 11, owner)[0] == 0
    assert Charge.objects.count() == 1
    with pytest.raises(IntegrityError):
        Charge.objects.create(client=client_a, period_year=2026, period_month=11, kind="monthly", description="x",
                              amount=1)


def test_inactive_clients_get_no_charge(client_a, owner):
    ClientRate.objects.create(client=client_a, amount=Decimal("800"), valid_from=D(2026, 1, 1))
    client_a.status = "suspended"
    client_a.save()
    assert services.create_monthly_charges(2026, 11, owner) == (0, [])


def test_one_time_charges_allowed_many_per_month(client_a):
    for i in range(2):
        Charge.objects.create(client=client_a, period_year=2026, period_month=11, kind="one_time",
                              description=f"Usługa {i}", amount=Decimal("100"))
    assert Charge.objects.count() == 2


def test_invoice_paid_and_overdue(client_a, owner):
    charge = Charge.objects.create(client=client_a, period_year=2026, period_month=10, description="Ryczałt",
                                   amount=Decimal("700"))
    services.mark_invoiced(charge, owner, "FV/1/2026", D(2026, 11, 3))
    assert charge.payment_due == D(2026, 11, 17)  # domyślnie 14 dni
    assert not charge.is_overdue(D(2026, 11, 17)) and charge.is_overdue(D(2026, 11, 18))
    assert charge.display_status(D(2026, 11, 20)) == "po terminie"
    services.mark_paid(charge, owner, D(2026, 11, 25))
    assert charge.status == "paid" and not charge.is_overdue(D(2026, 12, 1))
    assert AuditEntry.objects.filter(object_type="naliczenie", client=client_a).count() == 2


def test_totals_and_revenue(client_a, client_b):
    today = D(2026, 11, 29)
    c1 = Charge.objects.create(client=client_a, period_year=2026, period_month=10, description="a", amount=Decimal("100"),
                               status="invoiced", invoice_number="1", payment_due=D(2026, 11, 1))
    c2 = Charge.objects.create(client=client_b, period_year=2026, period_month=10, description="b", amount=Decimal("200"),
                               status="paid", invoice_number="2")
    c3 = Charge.objects.create(client=client_a, period_year=2026, period_month=11, description="c", amount=Decimal("50.50"))
    Charge.objects.create(client=client_b, period_year=2026, period_month=11, description="d", amount=Decimal("999"),
                          status="cancelled")
    t = services.totals([c1, c2, c3], today)
    assert t == {"to_invoice": Decimal("50.50"), "invoiced": Decimal("100"), "overdue": Decimal("100"),
                 "paid": Decimal("200")}
    revenue = {r["month"]: r for r in services.monthly_revenue(2026)}
    assert revenue[10]["total"] == Decimal("300") and revenue[10]["unpaid"] == Decimal("100")
    assert revenue[11]["total"] == Decimal("50.50")  # anulowane się nie liczy
    overdue = services.overdue_by_client(today)
    assert [(c, total) for c, _, total in overdue] == [(client_a, Decimal("100"))]


# --- Uprawnienia: pracownik nie widzi niczego z modułu ----------------------------------------

def test_employee_sees_nothing_from_billing(client, anna, client_a):
    charge = Charge.objects.create(client=client_a, period_year=2026, period_month=11, description="Ryczałt",
                                   amount=Decimal("700"), status="invoiced", invoice_number="FV/1")
    login(client, anna)
    for url in [reverse("billing:list"), reverse("billing:create"), reverse("billing:reports"),
                reverse("billing:export"), reverse("billing:edit", args=[charge.pk]),
                reverse("billing:invoice", args=[charge.pk])]:
        assert client.get(url).status_code == 403, url
    for url in [reverse("billing:paid", args=[charge.pk]), reverse("billing:create_month"),
                reverse("billing:rate_add", args=[client_a.pk])]:
        assert client.post(url, {"okres": "2026-11", "amount": "1", "valid_from": "01.11.2026"}).status_code == 403, url
    charge.refresh_from_db()
    assert charge.status == "invoiced" and not ClientRate.objects.exists()
    # zakładka klienta i menu
    assert client.get(reverse("clients:detail_tab", args=[client_a.pk, "rozliczenia"])).status_code == 404
    page = client.get(reverse("clients:detail", args=[client_a.pk])).content.decode()
    assert "Rozliczenia" not in page and "/rozliczenia/" not in page
    home = client.get(reverse("home")).content.decode()
    assert "/rozliczenia/" not in home and "zł" not in home


# --- Widoki właściciela -----------------------------------------------------------------------

def test_owner_flow(client, owner, client_a):
    login(client, owner)
    client.post(reverse("billing:rate_add", args=[client_a.pk]),
                {"amount": "1 250,00", "valid_from": "01.01.2026", "note": "start"})
    assert ClientRate.objects.get().amount == Decimal("1250.00")
    page = client.get(reverse("billing:list"))  # tworzy naliczenie za bieżący miesiąc
    charge = Charge.objects.get(kind="monthly")
    assert charge.amount == Decimal("1250.00") and charge in page.context["charges"]
    client.post(reverse("billing:invoice", args=[charge.pk]),
                {"invoice_number": "FV/11/2026/1", "invoice_date": "30.11.2026", "payment_due": ""})
    charge.refresh_from_db()
    assert charge.status == "invoiced" and charge.payment_due == D(2026, 12, 14)
    client.post(reverse("billing:paid", args=[charge.pk]))
    charge.refresh_from_db()
    assert charge.status == "paid" and charge.paid_on is not None
    client.post(reverse("billing:create"), {"client": client_a.pk, "period_year": 2026, "period_month": 11,
                                            "description": "Wniosek o dotację", "amount": "350,50", "notes": ""})
    one_time = Charge.objects.get(kind="one_time")
    assert one_time.amount == Decimal("350.50") and one_time.created_by == owner
    tab = client.get(reverse("clients:detail_tab", args=[client_a.pk, "rozliczenia"]))
    assert tab.status_code == 200 and "1\xa0250,00\xa0zł" in tab.content.decode()


def test_duplicate_rate_date_rejected(client, owner, client_a):
    ClientRate.objects.create(client=client_a, amount=Decimal("500"), valid_from=D(2026, 1, 1))
    login(client, owner)
    client.post(reverse("billing:rate_add", args=[client_a.pk]), {"amount": "600", "valid_from": "01.01.2026"})
    assert ClientRate.objects.count() == 1


def test_cancel_instead_of_delete(client, owner, client_a):
    charge = Charge.objects.create(client=client_a, period_year=2026, period_month=11, kind="one_time",
                                   description="Pomyłka", amount=Decimal("10"))
    login(client, owner)
    client.post(reverse("billing:edit", args=[charge.pk]), {
        "period_year": 2026, "period_month": 11, "description": "Pomyłka", "amount": "10", "status": "cancelled",
        "invoice_number": "", "invoice_date": "", "payment_due": "", "paid_on": "", "notes": "",
    })
    charge.refresh_from_db()
    assert charge.status == "cancelled" and Charge.objects.count() == 1


def test_export_and_owner_dashboard(client, owner, client_a):
    Charge.objects.create(client=client_a, period_year=2026, period_month=9, description="Ryczałt",
                          amount=Decimal("700"), status="invoiced", invoice_number="FV/9",
                          payment_due=dt.date.today() - dt.timedelta(days=5))
    login(client, owner)
    response = client.get(reverse("billing:export"), {"status": "all"})
    assert response["Content-Type"].startswith("application/vnd.openxmlformats")
    from io import BytesIO

    from openpyxl import load_workbook
    ws = load_workbook(BytesIO(response.content)).active
    assert ws["A2"].value == "Klient Anny" and ws["F2"].value == 700 and ws["G2"].value == "po terminie"
    dash = client.get(reverse("tasks:owner_dashboard"))
    assert dash.context["overdue_payments"][0][0] == client_a
