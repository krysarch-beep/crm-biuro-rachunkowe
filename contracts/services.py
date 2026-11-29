"""Umowy i pełnomocnictwa: alerty o wygasaniu, braki, kontrola przy odejściu pracownika."""

import datetime
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.utils import timezone

from clients.models import Client

from .models import Contract, PowerOfAttorney

ALERT_DAYS = 60
URGENT_DAYS = 30


def validate_pdf(uploaded):
    """Skan musi być plikiem PDF (sprawdzamy zawartość, nie tylko nazwę) i nie może być zbyt duży."""
    from django.conf import settings

    if not uploaded:
        return
    if uploaded.size > settings.MAX_SCAN_SIZE:
        raise ValidationError(f"Plik jest za duży (limit {settings.MAX_SCAN_SIZE // (1024 * 1024)} MB).")
    head = uploaded.read(5)
    uploaded.seek(0)
    if head != b"%PDF-":
        raise ValidationError("To nie jest plik PDF. Zeskanuj dokument do formatu PDF.")


@dataclass
class ExpiringItem:
    kind: str           # "umowa" / "pełnomocnictwo"
    obj: object
    client: Client
    end: datetime.date
    days_left: int

    @property
    def urgent(self) -> bool:
        return self.days_left <= URGENT_DAYS


def expiring(clients, today=None, days=ALERT_DAYS) -> list[ExpiringItem]:
    """Aktywne umowy i pełnomocnictwa, które wygasają w ciągu `days` dni."""
    today = today or timezone.localdate()
    limit = today + datetime.timedelta(days=days)
    items = []
    for c in Contract.objects.active_on(today).filter(client__in=clients, valid_to__lte=limit).select_related("client"):
        items.append(ExpiringItem("umowa", c, c.client, c.valid_to, (c.valid_to - today).days))
    poas = PowerOfAttorney.objects.active_on(today).filter(client__in=clients, valid_until__lte=limit)
    for p in poas.select_related("client", "proxy"):
        items.append(ExpiringItem("pełnomocnictwo", p, p.client, p.valid_until, (p.valid_until - today).days))
    return sorted(items, key=lambda i: (i.end, i.client.name.casefold()))


@dataclass
class MissingRow:
    client: Client
    no_contract: bool
    no_upl1: bool


def missing(clients, today=None) -> list[MissingRow]:
    """Aktywni klienci bez aktywnej umowy lub bez aktywnego UPL-1."""
    today = today or timezone.localdate()
    active_clients = clients.filter(status=Client.Status.ACTIVE).select_related("primary_owner")
    with_contract = set(Contract.objects.active_on(today).values_list("client_id", flat=True))
    with_upl1 = set(PowerOfAttorney.objects.active_on(today).filter(kind=PowerOfAttorney.Kind.UPL1)
                    .values_list("client_id", flat=True))
    rows = [MissingRow(c, c.id not in with_contract, c.id not in with_upl1) for c in active_clients]
    return [r for r in rows if r.no_contract or r.no_upl1]


def proxy_powers(user, today=None):
    """Aktywne pełnomocnictwa, w których pracownik jest pełnomocnikiem (np. przy jego odejściu)."""
    today = today or timezone.localdate()
    return PowerOfAttorney.objects.active_on(today).filter(proxy=user).select_related("client", "client__primary_owner")
