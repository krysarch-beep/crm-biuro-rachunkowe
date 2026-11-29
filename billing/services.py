"""Rozliczanie usług biura: stawki, comiesięczne naliczenia, statusy, zestawienia."""

import datetime
from collections import defaultdict
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.models import AuditEntry
from audit.services import log_update, snapshot
from clients.models import Client

from .models import Charge, ClientRate

DEFAULT_PAYMENT_DAYS = 14
MONTH_NAMES = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
               "październik", "listopad", "grudzień"]


def rate_for(client: Client, year: int, month: int):
    """Stawka obowiązująca 1. dnia miesiąca (zmiana w trakcie miesiąca działa od następnego)."""
    first = datetime.date(year, month, 1)
    return client.rates.filter(valid_from__lte=first).order_by("-valid_from").first()


def create_monthly_charges(year: int, month: int, user=None) -> tuple[int, list[Client]]:
    """Tworzy brakujące naliczenia ryczałtu dla aktywnych klientów. Zwraca (utworzone, klienci bez stawki)."""
    existing = set(Charge.objects.filter(kind=Charge.Kind.MONTHLY, period_year=year, period_month=month)
                   .values_list("client_id", flat=True))
    created, without_rate = 0, []
    for client in Client.objects.filter(status=Client.Status.ACTIVE).exclude(id__in=existing):
        rate = rate_for(client, year, month)
        if rate is None:
            without_rate.append(client)
            continue
        try:
            with transaction.atomic():
                Charge.objects.create(
                    client=client, period_year=year, period_month=month, kind=Charge.Kind.MONTHLY,
                    description=f"Ryczałt za {MONTH_NAMES[month - 1]} {year}", amount=rate.amount,
                    created_by=user if user is not None and user.is_authenticated else None,
                )
        except IntegrityError:  # równoczesne utworzenie w innej przeglądarce
            continue
        created += 1
    if created:
        AuditEntry.objects.create(
            user=user if user is not None and user.is_authenticated else None, action=AuditEntry.Action.CREATE,
            object_type="naliczenia", object_repr=f"Naliczenia ryczałtu za {month:02d}/{year}: {created}",
        )
    return created, without_rate


def ensure_current_month(today=None, user=None):
    today = today or timezone.localdate()
    return create_monthly_charges(today.year, today.month, user)


def clients_without_rate(today=None) -> list[Client]:
    today = today or timezone.localdate()
    return [c for c in Client.objects.filter(status=Client.Status.ACTIVE) if rate_for(c, today.year, today.month) is None]


# --- Zmiany statusu ----------------------------------------------------------------------------

def mark_invoiced(charge: Charge, user, number: str, invoice_date, payment_due=None) -> Charge:
    before = snapshot(charge)
    charge.status = Charge.Status.INVOICED
    charge.invoice_number = number
    charge.invoice_date = invoice_date
    charge.payment_due = payment_due or invoice_date + datetime.timedelta(days=DEFAULT_PAYMENT_DAYS)
    charge.paid_on = None
    charge.save()
    log_update(user, charge, before, client=charge.client)
    return charge


def mark_paid(charge: Charge, user, paid_on=None) -> Charge:
    before = snapshot(charge)
    charge.status = Charge.Status.PAID
    charge.paid_on = paid_on or timezone.localdate()
    charge.save()
    log_update(user, charge, before, client=charge.client)
    return charge


# --- Zestawienia -------------------------------------------------------------------------------

def totals(charges, today=None) -> dict:
    today = today or timezone.localdate()
    result = {"to_invoice": Decimal("0"), "invoiced": Decimal("0"), "overdue": Decimal("0"), "paid": Decimal("0")}
    for c in charges:
        if c.status == Charge.Status.TO_INVOICE:
            result["to_invoice"] += c.amount
        elif c.status == Charge.Status.INVOICED:
            result["invoiced"] += c.amount
            if c.is_overdue(today):
                result["overdue"] += c.amount
        elif c.status == Charge.Status.PAID:
            result["paid"] += c.amount
    return result


def monthly_revenue(year: int) -> list[dict]:
    """Przychód netto per miesiąc roku (naliczenia nieanulowane), z podziałem na status."""
    rows = {m: {"month": m, "name": MONTH_NAMES[m - 1], "total": Decimal("0"), "paid": Decimal("0"),
                "unpaid": Decimal("0"), "to_invoice": Decimal("0")} for m in range(1, 13)}
    for c in Charge.objects.filter(period_year=year).exclude(status=Charge.Status.CANCELLED):
        row = rows[c.period_month]
        row["total"] += c.amount
        if c.status == Charge.Status.PAID:
            row["paid"] += c.amount
        elif c.status == Charge.Status.INVOICED:
            row["unpaid"] += c.amount
        else:
            row["to_invoice"] += c.amount
    return list(rows.values())


def overdue_by_client(today=None) -> list[tuple[Client, list[Charge], Decimal]]:
    today = today or timezone.localdate()
    groups = defaultdict(list)
    for c in Charge.objects.filter(status=Charge.Status.INVOICED, payment_due__lt=today).select_related("client"):
        groups[c.client].append(c)
    return sorted(((client, items, sum((i.amount for i in items), Decimal("0"))) for client, items in groups.items()),
                  key=lambda row: -row[2])
