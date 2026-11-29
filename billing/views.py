"""Rozliczanie usług biura — WYŁĄCZNIE dla właściciela (każdy widok ma @owner_required)."""

import datetime
import io

from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from openpyxl import Workbook
from openpyxl.styles import Font

from accounts.permissions import owner_required
from audit.models import AuditEntry
from audit.services import log_create, log_update, snapshot
from clients.models import Client

from . import services
from .forms import ChargeForm, InvoiceForm, RateForm
from .models import Charge

STATUS_FILTERS = [("open", "do zafakturowania i nieopłacone"), ("to_invoice", "do zafakturowania"),
                  ("invoiced", "zafakturowane (nieopłacone)"), ("overdue", "po terminie"), ("paid", "zapłacone"),
                  ("cancelled", "anulowane"), ("all", "wszystkie")]


def _back(request, fallback="billing:list"):
    target = request.POST.get("back", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(fallback)


def _filtered(request, today):
    charges = Charge.objects.select_related("client")
    status = request.GET.get("status", "open")
    if status == "open":
        charges = charges.filter(status__in=[Charge.Status.TO_INVOICE, Charge.Status.INVOICED])
    elif status == "overdue":
        charges = charges.filter(status=Charge.Status.INVOICED, payment_due__lt=today)
    elif status in Charge.Status.values:
        charges = charges.filter(status=status)
    month = request.GET.get("okres", "")
    if month:
        try:
            year, mon = (int(x) for x in month.split("-"))
            charges = charges.filter(period_year=year, period_month=mon)
        except ValueError:
            month = ""
    client_id = request.GET.get("klient", "")
    if client_id.isdigit():
        charges = charges.filter(client_id=int(client_id))
    return charges, status, month, client_id


@owner_required
def charge_list(request):
    today = timezone.localdate()
    created, _ = services.ensure_current_month(today, request.user)
    if created:
        messages.info(request, f"Utworzono naliczenia ryczałtu za bieżący miesiąc: {created}.")
    charges, status, month, client_id = _filtered(request, today)
    charges = list(charges)
    for c in charges:
        c.overdue = c.is_overdue(today)
    periods = [(f"{y}-{m:02d}", f"{m:02d}/{y}") for y, m in sorted(
        set(Charge.objects.values_list("period_year", "period_month")), reverse=True)]
    return render(request, "billing/charge_list.html", {
        "charges": charges, "totals": services.totals(charges, today), "today": today,
        "status": status, "status_filters": STATUS_FILTERS, "month": month, "client_id": client_id,
        "periods": periods, "clients": Client.objects.exclude(status=Client.Status.ENDED),
        "without_rate": services.clients_without_rate(today), "query": request.GET.urlencode(),
    })


@owner_required
def charge_form(request, pk=None):
    charge = get_object_or_404(Charge, pk=pk) if pk else None
    before = snapshot(charge) if charge else None
    initial = {}
    if not charge and request.GET.get("klient", "").isdigit():
        initial["client"] = request.GET["klient"]
    form = ChargeForm(request.POST or None, instance=charge, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            saved = form.save(commit=False)
            if charge:
                saved.save()
                log_update(request.user, saved, before, client=saved.client)
            else:
                saved.kind, saved.created_by = Charge.Kind.ONE_TIME, request.user
                saved.save()
                log_create(request.user, saved, client=saved.client)
        messages.success(request, "Zapisano naliczenie.")
        return redirect("billing:list")
    title = f"Naliczenie: {charge}" if charge else "Nowa pozycja jednorazowa"
    return render(request, "billing/charge_form.html", {"form": form, "title": title, "charge": charge})


@owner_required
def charge_invoice(request, pk):
    charge = get_object_or_404(Charge, pk=pk, status=Charge.Status.TO_INVOICE)
    form = InvoiceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        services.mark_invoiced(charge, request.user, data["invoice_number"], data["invoice_date"], data["payment_due"])
        messages.success(request, f"Zapisano fakturę {charge.invoice_number} — termin płatności {charge.payment_due:%d.%m.%Y}.")
        return _back(request)
    return render(request, "billing/invoice_form.html", {"form": form, "charge": charge})


@owner_required
@require_POST
def charge_paid(request, pk):
    charge = get_object_or_404(Charge, pk=pk, status=Charge.Status.INVOICED)
    services.mark_paid(charge, request.user)
    messages.success(request, f"Oznaczono jako zapłacone: {charge}.")
    return _back(request)


@owner_required
@require_POST
def create_month(request):
    try:
        year, month = (int(x) for x in request.POST.get("okres", "").split("-"))
        datetime.date(year, month, 1)
    except ValueError:
        messages.error(request, "Wybierz miesiąc.")
        return redirect("billing:list")
    created, without_rate = services.create_monthly_charges(year, month, request.user)
    messages.success(request, f"Utworzono naliczenia za {month:02d}/{year}: {created}.")
    if without_rate:
        messages.warning(request, "Bez stawki (pominięci): " + ", ".join(str(c) for c in without_rate))
    return redirect(f"{reverse('billing:list')}?okres={year}-{month:02d}&status=all")


@owner_required
def reports(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("rok", today.year))
    except ValueError:
        year = today.year
    revenue = services.monthly_revenue(year)
    return render(request, "billing/reports.html", {
        "year": year, "revenue": revenue, "year_total": sum(r["total"] for r in revenue),
        "overdue": services.overdue_by_client(today), "today": today,
        "to_invoice": Charge.objects.filter(status=Charge.Status.TO_INVOICE).select_related("client"),
    })


@owner_required
def export_charges(request):
    today = timezone.localdate()
    charges, *_ = _filtered(request, today)
    wb = Workbook()
    ws = wb.active
    ws.title = "Naliczenia"
    headers = ["Klient", "NIP", "Okres", "Rodzaj", "Opis", "Kwota netto", "Status", "Nr faktury", "Data faktury",
               "Termin płatności", "Data zapłaty"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for c in charges:
        ws.append([c.client.name, c.client.nip, c.period_label, c.get_kind_display(), c.description, c.amount,
                   c.display_status(today), c.invoice_number, c.invoice_date, c.payment_due, c.paid_on])
    for row in ws.iter_rows(min_row=2):
        row[5].number_format = '#,##0.00 "zł"'
        for idx in (8, 9, 10):
            row[idx].number_format = "DD.MM.YYYY"
    for letter, width in zip("ABCDEFGHIJK", [40, 12, 9, 18, 36, 14, 18, 16, 13, 15, 13]):
        ws.column_dimensions[letter].width = width
    ws.freeze_panes = "A2"
    buffer = io.BytesIO()
    wb.save(buffer)
    AuditEntry.objects.create(user=request.user, action=AuditEntry.Action.OTHER, object_type="naliczenia",
                              object_repr="Eksport naliczeń do Excela")
    response = HttpResponse(buffer.getvalue(),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="naliczenia_{today:%Y-%m-%d}.xlsx"'
    return response


# --- Zakładka „Rozliczenia” na karcie klienta (tylko właściciel) ------------------------------

def client_billing_context(client, today=None):
    today = today or timezone.localdate()
    charges = list(client.charges.all()[:36])
    for c in charges:
        c.overdue = c.is_overdue(today)
    return {
        "rates": client.rates.all(), "rate_form": RateForm(client=client), "charges": charges,
        "current_rate": services.rate_for(client, today.year, today.month), "today": today,
        "billing_totals": services.totals(charges, today),
    }


@owner_required
@require_POST
def rate_add(request, client_pk):
    client = get_object_or_404(Client, pk=client_pk)
    form = RateForm(request.POST, client=client)
    if form.is_valid():
        rate = form.save(commit=False)
        rate.client = client
        rate.save()
        log_create(request.user, rate, client=client)
        messages.success(request, f"Dodano stawkę {rate}.")
    else:
        errors = "; ".join(e for errs in form.errors.values() for e in errs)
        messages.error(request, f"Nie zapisano stawki: {errors}")
    return redirect("clients:detail_tab", pk=client.pk, tab="rozliczenia")

