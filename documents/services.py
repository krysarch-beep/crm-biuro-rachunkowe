"""Dokumenty od klientów: listy kontrolne, karty miesiąca, statusy, spóźnienia."""

import datetime

from django.db import transaction
from django.utils import timezone

from audit.services import log_create, log_update, snapshot
from clients.models import Client
from obligations.calendar import add_months

from .models import ClientDocumentItem, DefaultDocumentItem, MonthlyRecord, MonthlyRecordItem

Item = MonthlyRecordItem.Status


def collection_period(today: datetime.date) -> tuple[int, int]:
    """Okres, za który zbieramy teraz dokumenty — poprzedni miesiąc."""
    return add_months(today.year, today.month, -1)


def recent_periods(today: datetime.date, count: int = 12) -> list[tuple[int, int]]:
    """Ostatnie `count` okresów, od najstarszego do okresu zbierania dokumentów."""
    year, month = collection_period(today)
    return [add_months(year, month, -i) for i in reversed(range(count))]


# --- Lista kontrolna klienta -----------------------------------------------------------------

def default_items_for(client: Client) -> list[DefaultDocumentItem]:
    return [d for d in DefaultDocumentItem.objects.filter(is_active=True) if d.applies_to(client)]


def add_client_item(client: Client, name: str, user, sort_order: int = 100, today=None) -> ClientDocumentItem:
    """Dodaje pozycję do listy klienta i do jego niekompletnych kart od okresu zbierania wzwyż."""
    today = today or timezone.localdate()
    with transaction.atomic():
        item = ClientDocumentItem.objects.create(client=client, name=name, sort_order=sort_order)
        log_create(user, item, client=client)
        year, month = collection_period(today)
        records = client.monthly_records.exclude(docs_status=MonthlyRecord.DocsStatus.COMPLETE).filter(
            period_year__gte=year).exclude(period_year=year, period_month__lt=month)
        for record in records:
            MonthlyRecordItem.objects.create(record=record, client_item=item, name=item.name, sort_order=sort_order)
            recompute_status(record)
    return item


def load_default_items(client: Client, user, today=None) -> int:
    existing = {i.name.casefold() for i in client.document_items.all()}
    added = 0
    for default in default_items_for(client):
        if default.name.casefold() not in existing:
            add_client_item(client, default.name, user, default.sort_order, today=today)
            added += 1
    return added


def deactivate_client_item(item: ClientDocumentItem, user, today=None) -> None:
    """Wyłącza pozycję; w niekompletnych kartach od okresu zbierania oznacza ją „nie dotyczy”."""
    today = today or timezone.localdate()
    with transaction.atomic():
        before = snapshot(item)
        item.is_active = False
        item.save(update_fields=["is_active"])
        log_update(user, item, before, client=item.client)
        year, month = collection_period(today)
        open_items = item.record_items.filter(status=Item.MISSING).select_related("record")
        for record_item in open_items:
            record = record_item.record
            if (record.period_year, record.period_month) >= (year, month):
                set_item_status(record_item, Item.NOT_APPLICABLE, user)


# --- Karty miesiąca --------------------------------------------------------------------------

def create_record(client: Client, year: int, month: int) -> MonthlyRecord:
    """Tworzy kartę miesiąca z pozycjami z aktualnej listy klienta (albo zwraca istniejącą)."""
    with transaction.atomic():
        record, created = MonthlyRecord.objects.get_or_create(client=client, period_year=year, period_month=month)
        if created:
            MonthlyRecordItem.objects.bulk_create([
                MonthlyRecordItem(record=record, client_item=i, name=i.name, sort_order=i.sort_order)
                for i in client.document_items.filter(is_active=True)
            ])
    return record


def ensure_records(today=None) -> int:
    """Karty za okres zbierania dokumentów dla wszystkich aktywnych klientów (bez duplikatów)."""
    today = today or timezone.localdate()
    year, month = collection_period(today)
    have = set(MonthlyRecord.objects.filter(period_year=year, period_month=month).values_list("client_id", flat=True))
    missing = Client.objects.filter(status=Client.Status.ACTIVE).exclude(id__in=have)
    count = 0
    for client in missing:
        create_record(client, year, month)
        count += 1
    return count


def recompute_status(record: MonthlyRecord, today=None) -> MonthlyRecord:
    """Status dokumentów wynika z pozycji listy (pomija „nie dotyczy”).

    Karta bez pozycji (klient bez listy kontrolnej) — status ustawia się ręcznie.
    """
    today = today or timezone.localdate()
    relevant = [i for i in record.items.all() if i.status != Item.NOT_APPLICABLE]
    if not relevant:
        return record
    delivered = sum(1 for i in relevant if i.status == Item.DELIVERED)
    if delivered == 0:
        status = MonthlyRecord.DocsStatus.MISSING
    elif delivered == len(relevant):
        status = MonthlyRecord.DocsStatus.COMPLETE
    else:
        status = MonthlyRecord.DocsStatus.PARTIAL
    apply_docs_status(record, status, today)
    record.save()
    return record


def apply_docs_status(record: MonthlyRecord, status: str, today) -> None:
    """Ustawia status i daty wpływu (pierwszych dokumentów i kompletu)."""
    record.docs_status = status
    if status != MonthlyRecord.DocsStatus.MISSING and record.first_received_on is None:
        record.first_received_on = today
    if status == MonthlyRecord.DocsStatus.COMPLETE:
        record.complete_on = record.complete_on or today
    else:
        record.complete_on = None


def set_item_status(item: MonthlyRecordItem, status: str, user, today=None) -> MonthlyRecordItem:
    today = today or timezone.localdate()
    with transaction.atomic():
        before = snapshot(item)
        item.status = status
        item.delivered_on = today if status == Item.DELIVERED else None
        item.save()
        log_update(user, item, before, client=item.record.client)
        record = item.record
        record_before = snapshot(record)
        recompute_status(record, today)
        log_update(user, record, record_before, client=record.client)
    return item


def missing_items_text(records) -> str:
    """Zbiorcza lista braków do skopiowania do e-maila (pisanego ręcznie)."""
    lines = []
    for record in records:
        missing = [i.name for i in record.items.all() if i.status == Item.MISSING]
        if missing:
            lines.append(f"Za {record.period_label}:")
            lines.extend(f"- {name}" for name in missing)
        elif record.docs_status != MonthlyRecord.DocsStatus.COMPLETE and not record.items.exists():
            lines.append(f"Za {record.period_label}: dokumenty za miesiąc (brak listy kontrolnej)")
    return "\n".join(lines)


def late_records(queryset, today=None) -> list[MonthlyRecord]:
    """Karty po umówionym dniu dostarczenia bez kompletu dokumentów."""
    today = today or timezone.localdate()
    candidates = queryset.exclude(docs_status=MonthlyRecord.DocsStatus.COMPLETE).filter(
        client__documents_due_day__isnull=False, client__status=Client.Status.ACTIVE,
    ).select_related("client", "client__primary_owner").prefetch_related("items", "reminders")
    return sorted((r for r in candidates if r.is_late(today)),
                  key=lambda r: (r.due_date, r.client.name.casefold()))
