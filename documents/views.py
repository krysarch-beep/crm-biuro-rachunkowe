from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import owner_required
from audit.services import log_create, log_update, snapshot
from clients.models import Client
from clients.views import get_visible_client

from . import services
from .forms import ClientItemForm, DefaultDocumentItemForm, MonthlyRecordForm, ReminderForm
from .models import ClientDocumentItem, DefaultDocumentItem, MonthlyRecord, MonthlyRecordItem


def _records_for(user):
    return MonthlyRecord.objects.filter(client__in=Client.objects.visible_to(user))


def get_visible_record(user, pk) -> MonthlyRecord:
    return get_object_or_404(_records_for(user).select_related("client", "client__primary_owner"), pk=pk)


# --- Tabela „klienci × miesiące” -------------------------------------------------------------

def documents_table(request):
    services.ensure_records()
    today = timezone.localdate()
    periods = services.recent_periods(today, 12)
    only_mine = request.GET.get("moje") == "1"
    clients = Client.objects.visible_to(request.user).exclude(status=Client.Status.ENDED)
    if only_mine:
        clients = clients.filter(primary_owner=request.user)
    first_year, first_month = periods[0]
    records = _records_for(request.user).filter(client__in=clients, period_year__gte=first_year).select_related("client")
    by_key = {}
    for r in records:
        r.late = r.is_late(today)  # do kolorowania komórek w szablonie
        by_key[(r.client_id, r.period_year, r.period_month)] = r
    table = [(c, [(y, m, by_key.get((c.id, y, m))) for y, m in periods])
             for c in clients.select_related("primary_owner")]
    return render(request, "documents/table.html", {
        "periods": periods, "table": table, "today": today, "only_mine": only_mine,
        "collection": services.collection_period(today),
    })


def late_list(request):
    services.ensure_records()
    today = timezone.localdate()
    records = services.late_records(_records_for(request.user), today)
    if request.GET.get("moje") == "1":
        records = [r for r in records if r.client.primary_owner_id == request.user.id]
    return render(request, "documents/late_list.html", {
        "records": records, "today": today, "only_mine": request.GET.get("moje") == "1",
    })


# --- Karta miesiąca --------------------------------------------------------------------------

def record_open(request, client_pk, year, month):
    """Otwiera kartę miesiąca klienta; nową zakłada dopiero po potwierdzeniu (POST)."""
    client = get_visible_client(request.user, client_pk)
    if not (1 <= month <= 12 and 2000 <= year <= 2100):
        raise Http404
    existing = client.monthly_records.filter(period_year=year, period_month=month).first()
    if existing:
        return redirect("documents:record", pk=existing.pk)
    if request.method == "POST":
        record = services.create_record(client, year, month)
        return redirect("documents:record", pk=record.pk)
    return render(request, "documents/record_confirm.html", {
        "client": client, "period_label": f"{month:02d}/{year}",
    })


def record_detail(request, pk):
    record = get_visible_record(request.user, pk)
    before = snapshot(record)
    form = MonthlyRecordForm(request.POST or None, instance=record)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if "docs_status" in form.changed_data:
            services.apply_docs_status(saved, saved.docs_status, timezone.localdate())
        saved.save()
        log_update(request.user, saved, before, client=record.client)
        messages.success(request, "Zapisano kartę miesiąca.")
        return redirect("documents:record", pk=record.pk)
    return render(request, "documents/record_detail.html", _record_context(record, form))


def _record_context(record, form=None, reminder_form=None):
    return {
        "record": record, "form": form or MonthlyRecordForm(instance=record),
        "reminder_form": reminder_form or ReminderForm(),
        "items": record.items.all(), "reminders": record.reminders.select_related("user"),
        "missing_text": services.missing_items_text([record]), "today": timezone.localdate(),
    }


@require_POST
def item_set_status(request, pk):
    item = get_object_or_404(MonthlyRecordItem.objects.select_related("record__client"), pk=pk)
    get_visible_record(request.user, item.record_id)  # sprawdzenie dostępu (404 dla cudzego klienta)
    status = request.POST.get("status")
    if status not in MonthlyRecordItem.Status.values:
        raise Http404
    services.set_item_status(item, status, request.user)
    if request.headers.get("HX-Request"):
        record = get_visible_record(request.user, item.record_id)
        return render(request, "documents/_record_items.html", _record_context(record))
    return redirect("documents:record", pk=item.record_id)


@require_POST
def reminder_add(request, pk):
    record = get_visible_record(request.user, pk)
    form = ReminderForm(request.POST)
    if form.is_valid():
        reminder = form.save(commit=False)
        reminder.record, reminder.user = record, request.user
        reminder.save()
        log_create(request.user, reminder, client=record.client)
        messages.success(request, "Zapisano monit.")
    else:
        messages.error(request, "Monit nie został zapisany — sprawdź datę (DD.MM.RRRR).")
    if request.POST.get("back") == "late":
        return redirect("documents:late")
    return redirect("documents:record", pk=record.pk)


# --- Lista kontrolna na karcie klienta -------------------------------------------------------

def client_documents_context(client, today=None):
    today = today or timezone.localdate()
    year, month = services.collection_period(today)
    records = list(client.monthly_records.prefetch_related("items").order_by("-period_year", "-period_month"))
    for r in records:
        r.late = r.is_late(today)
    open_records = [r for r in records if r.docs_status != MonthlyRecord.DocsStatus.COMPLETE]
    return {
        "doc_items": client.document_items.all(),
        "default_doc_items": [d for d in services.default_items_for(client)
                              if d.name.casefold() not in {i.name.casefold() for i in client.document_items.all()}],
        "item_form": ClientItemForm(),
        "records": records[:12],
        "collection_record": next((r for r in records if (r.period_year, r.period_month) == (year, month)), None),
        "client_missing_text": services.missing_items_text(sorted(open_records, key=lambda r: (r.period_year, r.period_month))),
        "collection": (year, month),
        "today": today,
    }


def _back_to_docs(client):
    return redirect("clients:detail_tab", pk=client.pk, tab="dokumenty")


@require_POST
def client_item_add(request, pk):
    client = get_visible_client(request.user, pk)
    form = ClientItemForm(request.POST)
    if form.is_valid():
        services.add_client_item(client, form.cleaned_data["name"].strip(), request.user,
                                 sort_order=client.document_items.count() * 10 + 100)
        messages.success(request, "Dodano pozycję listy dokumentów.")
    return _back_to_docs(client)


@require_POST
def client_items_load_defaults(request, pk):
    client = get_visible_client(request.user, pk)
    added = services.load_default_items(client, request.user)
    messages.success(request, f"Dodano domyślne pozycje: {added}.")
    return _back_to_docs(client)


@require_POST
def client_item_deactivate(request, pk, item_pk):
    client = get_visible_client(request.user, pk)
    item = get_object_or_404(ClientDocumentItem, pk=item_pk, client=client, is_active=True)
    services.deactivate_client_item(item, request.user)
    messages.success(request, f"Wyłączono pozycję „{item}”.")
    return _back_to_docs(client)


# --- Ustawienia: domyślne pozycje (tylko właściciel) -----------------------------------------

@owner_required
def default_items(request, pk=None):
    item = get_object_or_404(DefaultDocumentItem, pk=pk) if pk else None
    before = snapshot(item) if item else None
    form = DefaultDocumentItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        if item:
            log_update(request.user, saved, before)
        else:
            log_create(request.user, saved)
        messages.success(request, "Zapisano domyślną pozycję listy dokumentów.")
        return redirect("documents:default_items")
    return render(request, "documents/default_items.html", {
        "form": form, "item": item, "items": DefaultDocumentItem.objects.all(),
    })


def dashboard_late_records(user, today=None):
    """Na pulpit „mój dzień”: moi klienci bez kompletu dokumentów po umówionym dniu."""
    services.ensure_records(today)
    return services.late_records(_records_for(user).filter(client__primary_owner=user), today)

