import calendar as pycalendar
import datetime
from urllib.parse import urlsplit

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.permissions import owner_required
from audit.models import AuditEntry
from audit.services import log_create, log_event, log_update, snapshot
from clients.models import Client
from clients.views import get_visible_client

from . import services
from .calendar import statutory_holidays
from .forms import DayOffForm, DeadlineFilterForm, DeadlineForm, ObligationTemplateForm
from .models import ClientObligation, DayOff, Deadline, ObligationTemplate

MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
          "październik", "listopad", "grudzień"]


def _safe_next(request, fallback):
    """Adres powrotu z formularza — tylko w obrębie aplikacji."""
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return target
    return fallback


def _deadlines_for(user):
    return Deadline.objects.visible_to(user).select_related(
        "client", "client__primary_owner", "obligation__template", "responsible",
    )


def get_visible_deadline(user, pk) -> Deadline:
    return get_object_or_404(_deadlines_for(user), pk=pk)


# --- Pulpit „mój dzień” ----------------------------------------------------------------------

def my_day(request):
    """Zaległe / na dziś / 7 dni: terminy i zadania ad hoc — własne i w zastępstwie."""
    from clients.models import Client
    from contracts.services import expiring
    from documents.views import dashboard_late_records
    from tasks.models import Task
    from tasks.services import substitution_deadlines, substitution_tasks
    from tasks.views import visible_client_ids

    services.ensure_daily_generation()
    today = timezone.localdate()
    week_end = today + datetime.timedelta(days=7)
    items = list(_deadlines_for(request.user).assigned_to(request.user).open().filter(due_date__lte=week_end))
    items += substitution_deadlines(request.user, today, week_end)
    for d in items:
        d.kind = "deadline"
    tasks = list(Task.objects.open().filter(assigned_to=request.user, due_date__lte=week_end)
                 .select_related("client", "assigned_to"))
    tasks += substitution_tasks(request.user, today, week_end)
    for t in tasks:
        t.kind = "task"
    items = sorted(items + tasks, key=lambda i: (i.due_date, str(i.client) if i.client else ""))
    return render(request, "obligations/my_day.html", {
        "today": today,
        "late_documents": dashboard_late_records(request.user, today),
        "expiring": expiring(Client.objects.filter(primary_owner=request.user), today),
        "overdue": [i for i in items if i.due_date < today],
        "due_today": [i for i in items if i.due_date == today],
        "upcoming": [i for i in items if i.due_date > today],
        "substitutions": sum(1 for i in items if getattr(i, "substitute_for", None)),
        "visible_client_ids": visible_client_ids(request.user),
    })


# --- Tabela „klienci × obowiązki” ------------------------------------------------------------

def _month_param(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("rok", today.year))
        month = int(request.GET.get("miesiac", today.month))
        datetime.date(year, month, 1)
    except (TypeError, ValueError):
        raise Http404
    return year, month


def deadline_grid(request):
    services.ensure_daily_generation()
    year, month = _month_param(request)
    first = datetime.date(year, month, 1)
    last = datetime.date(year, month, pycalendar.monthrange(year, month)[1])
    deadlines = _deadlines_for(request.user).filter(due_date__range=(first, last))
    only_mine = request.GET.get("moje") == "1"
    if only_mine:
        deadlines = deadlines.assigned_to(request.user)

    templates, rows = {}, {}
    for d in deadlines:
        template = d.obligation.template
        templates[template.id] = template
        rows.setdefault(d.client, {}).setdefault(template.id, []).append(d)
    columns = sorted(templates.values(), key=lambda t: (t.sort_order, t.name))
    table = [
        (client, [cells.get(t.id, []) for t in columns])
        for client, cells in sorted(rows.items(), key=lambda item: item[0].name.casefold())
    ]
    prev_y, prev_m = (year, month - 1) if month > 1 else (year - 1, 12)
    next_y, next_m = (year, month + 1) if month < 12 else (year + 1, 1)
    return render(request, "obligations/grid.html", {
        "columns": columns, "table": table, "year": year, "month": month, "month_name": MONTHS[month - 1],
        "prev": (prev_y, prev_m), "next": (next_y, next_m), "only_mine": only_mine,
        "today": timezone.localdate(),
    })


# --- Lista terminów --------------------------------------------------------------------------

def deadline_list(request):
    data = request.GET.copy()
    if "status" not in data:
        data["status"] = "open"
    form = DeadlineFilterForm(data, user=request.user)
    deadlines = form.filter(_deadlines_for(request.user))
    page = Paginator(deadlines, 100).get_page(request.GET.get("strona"))
    query = data.copy()
    query.pop("strona", None)
    return render(request, "obligations/deadline_list.html", {
        "form": form, "page": page, "today": timezone.localdate(), "query": query.urlencode(),
    })


# --- Pojedynczy termin -----------------------------------------------------------------------

def deadline_detail(request, pk):
    deadline = get_visible_deadline(request.user, pk)
    before = snapshot(deadline)
    old_status = deadline.status
    form = DeadlineForm(request.POST or None, instance=deadline, user=request.user)
    if request.method == "POST" and form.is_valid():
        new_status = form.cleaned_data["status"]
        deadline = form.save(commit=False)
        if new_status != old_status:
            if new_status == Deadline.Status.DONE:
                deadline.done_by, deadline.done_at = request.user, timezone.now()
            else:
                deadline.done_by = deadline.done_at = None
        deadline.save()
        log_update(request.user, deadline, before, client=deadline.client)
        messages.success(request, "Zapisano termin.")
        return redirect(_safe_next(request, "obligations:deadline_list"))
    history = AuditEntry.objects.filter(object_type="termin", object_id=str(deadline.pk)).select_related("user")
    return render(request, "obligations/deadline_detail.html", {
        "deadline": deadline, "form": form, "history": history, "today": timezone.localdate(),
        "next": request.GET.get("next", ""),
    })


def _row_or_cell(request, deadline):
    template = "obligations/_deadline_cell.html" if request.POST.get("view") == "cell" \
        else "obligations/_deadline_row.html"
    # Odpowiedź HTMX: link „szczegóły” ma wracać na stronę, z której kliknięto, a nie na adres akcji.
    current = urlsplit(request.headers.get("HX-Current-URL", ""))
    return_url = f"{current.path}?{current.query}" if current.query else current.path
    return render(request, template, {"d": deadline, "today": timezone.localdate(), "return_url": return_url,
                                      "show_period": request.POST.get("period") == "1"})


@require_POST
def deadline_toggle(request, pk):
    deadline = services.toggle_done(get_visible_deadline(request.user, pk), request.user)
    return _row_or_cell(request, deadline)


@require_POST
def deadline_set_status(request, pk):
    deadline = get_visible_deadline(request.user, pk)
    status = request.POST.get("status")
    if status not in Deadline.Status.values:
        raise Http404
    if status != deadline.status:
        services.set_status(deadline, status, request.user)
    return _row_or_cell(request, deadline)


# --- Obowiązki na karcie klienta -------------------------------------------------------------

def client_deadlines_context(client, today=None):
    """Dane do zakładki „Terminy” na karcie klienta."""
    today = today or timezone.localdate()
    review = services.review_obligations(client)
    active_ids = {o.template_id for o in review.active}
    deadlines = client.deadlines.select_related("obligation__template", "responsible", "client__primary_owner")
    return {
        "review": review,
        "addable_templates": ObligationTemplate.objects.filter(is_active=True).exclude(id__in=active_ids),
        "open_deadlines": deadlines.open(),
        "closed_deadlines": deadlines.exclude(status__in=Deadline.OPEN_STATUSES).order_by("-due_date")[:24],
        "client_tasks": client.tasks.open().select_related("assigned_to"),
        "today": today,
    }


def _back_to_terms(client):
    return redirect("clients:detail_tab", pk=client.pk, tab="terminy")


@require_POST
def obligations_add(request, pk):
    client = get_visible_client(request.user, pk)
    ids = [int(i) for i in request.POST.getlist("template") if i.isdigit()]
    templates = list(ObligationTemplate.objects.filter(id__in=ids, is_active=True))
    if not templates:
        messages.error(request, "Nie wybrano żadnego obowiązku.")
        return _back_to_terms(client)
    if client.status != Client.Status.ACTIVE:
        messages.warning(request, "Klient nie jest aktywny — obowiązki zapisano, ale terminy nie będą generowane.")
    added = services.add_obligations(client, templates, request.user)
    messages.success(request, f"Dodano obowiązki: {len(added)}. Terminy wygenerowano na bieżący i 2 kolejne miesiące.")
    return _back_to_terms(client)


@require_POST
def obligation_deactivate(request, pk, obligation_pk):
    client = get_visible_client(request.user, pk)
    obligation = get_object_or_404(ClientObligation, pk=obligation_pk, client=client, is_active=True)
    count = services.deactivate_obligation(obligation, request.user)
    messages.success(request, f"Wyłączono: {obligation.template}. Przyszłe terminy oznaczone „nie dotyczy”: {count}.")
    return _back_to_terms(client)


# --- Ustawienia: szablony, dni wolne, generowanie (tylko właściciel) -------------------------

@owner_required
def template_list(request):
    return render(request, "obligations/template_list.html", {"templates": ObligationTemplate.objects.all()})


@owner_required
def template_form(request, pk=None):
    template = get_object_or_404(ObligationTemplate, pk=pk) if pk else None
    before = snapshot(template) if template else None
    form = ObligationTemplateForm(request.POST or None, instance=template)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        if template:
            log_update(request.user, saved, before)
            changed = services.recalculate_open_deadlines(saved, request.user)
            messages.success(request, f"Zapisano szablon. Przeliczone terminy: {changed}.")
        else:
            log_create(request.user, saved)
            messages.success(request, "Dodano szablon. Pojawi się w propozycjach dla pasujących klientów.")
        return redirect("obligations:template_list")
    title = f"Szablon: {template}" if template else "Nowy szablon obowiązku"
    return render(request, "obligations/template_form.html", {"form": form, "title": title, "template": template})


@owner_required
def days_off(request):
    form = DayOffForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        day = form.save()
        log_create(request.user, day)
        changed = services.recalculate_for_days_off(request.user)
        messages.success(request, f"Dodano dzień wolny {day}. Przeliczone terminy: {changed}.")
        return redirect("obligations:days_off")
    year = timezone.localdate().year
    try:
        year = int(request.GET.get("rok", year))
    except ValueError:
        pass
    return render(request, "obligations/days_off.html", {
        "form": form, "year": year, "holidays": statutory_holidays(year).items(),
        "manual": DayOff.objects.all(),
    })


@owner_required
@require_POST
def day_off_remove(request, pk):
    day = get_object_or_404(DayOff, pk=pk)
    log_event(request.user, day, AuditEntry.Action.OTHER, "Usunięto ręcznie dodany dzień wolny")
    day.delete()
    changed = services.recalculate_for_days_off(request.user)
    messages.success(request, f"Usunięto dzień wolny. Przeliczone terminy: {changed}.")
    return redirect("obligations:days_off")


@owner_required
@require_POST
def generate_now(request):
    created = services.generate_deadlines(user=request.user)
    messages.success(request, f"Wygenerowano nowych terminów: {created}.")
    return redirect(_safe_next(request, "obligations:grid"))
