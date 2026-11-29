import datetime

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import Absence
from accounts.permissions import owner_required
from audit.services import log_create, log_update, snapshot
from clients.models import Client
from billing.services import overdue_by_client
from contracts.services import expiring as expiring_contracts
from documents.models import MonthlyRecord
from documents.services import late_records
from maintenance.backup import read_status
from obligations.models import Deadline

from . import services
from .forms import AbsenceForm, ReassignForm, TaskForm
from .models import Task


def _tasks_for(user):
    return Task.objects.visible_to(user).select_related("client", "assigned_to", "created_by")


def visible_client_ids(user) -> set:
    """Do szablonów: przy których klientach zadania pokazać link do karty klienta."""
    return set(Client.objects.visible_to(user).values_list("id", flat=True))


def get_visible_task(user, pk) -> Task:
    return get_object_or_404(_tasks_for(user), pk=pk)


# --- Zadania ad hoc --------------------------------------------------------------------------

def task_list(request):
    tasks = _tasks_for(request.user)
    show = request.GET.get("pokaz", "moje")
    if show == "moje":
        tasks = tasks.filter(assigned_to=request.user)
    elif show == "zlecone":
        tasks = tasks.filter(created_by=request.user).exclude(assigned_to=request.user)
    if request.GET.get("zamkniete") != "1":
        tasks = tasks.open()
    return render(request, "tasks/task_list.html", {
        "tasks": tasks, "show": show, "closed": request.GET.get("zamkniete") == "1",
        "today": timezone.localdate(), "visible_client_ids": visible_client_ids(request.user),
    })


def task_form(request, pk=None):
    task = get_visible_task(request.user, pk) if pk else None
    before = snapshot(task) if task else None
    initial = {"assigned_to": request.user, "due_date": timezone.localdate()}
    if not task and request.GET.get("klient", "").isdigit():
        initial["client"] = request.GET["klient"]
    form = TaskForm(request.POST or None, instance=task, initial=initial, user=request.user)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        if task:
            if "status" in form.changed_data:
                services.set_task_status(saved, saved.status, request.user)
            else:
                saved.save()
                log_update(request.user, saved, before, client=saved.client)
        else:
            saved.created_by = request.user
            saved.save()
            log_create(request.user, saved, client=saved.client)
        messages.success(request, "Zapisano zadanie.")
        return redirect("tasks:list")
    return render(request, "tasks/task_form.html", {"form": form, "task": task,
                                                    "title": f"Zadanie: {task}" if task else "Nowe zadanie"})


@require_POST
def task_toggle(request, pk):
    task = services.toggle_task(get_visible_task(request.user, pk), request.user)
    return render(request, "tasks/_task_row.html", {"t": task, "today": timezone.localdate(),
                                                    "visible_client_ids": visible_client_ids(request.user)})


# --- Nieobecności ----------------------------------------------------------------------------

def absence_list(request):
    form = AbsenceForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        absence = form.save(commit=False)
        if not request.user.is_owner:
            absence.user = request.user
        absence.created_by = request.user
        absence.save()
        log_create(request.user, absence)
        messages.success(request, f"Zapisano nieobecność: {absence}. Terminy w tym czasie zobaczą zastępcy klientów.")
        return redirect("tasks:absences")
    today = timezone.localdate()
    absences = Absence.objects.select_related("user").filter(end__gte=today - datetime.timedelta(days=60))
    return render(request, "tasks/absences.html", {"form": form, "absences": absences, "today": today})


@require_POST
def absence_cancel(request, pk):
    absence = get_object_or_404(Absence, pk=pk, is_cancelled=False)
    if not (request.user.is_owner or absence.user_id == request.user.pk):
        raise PermissionDenied
    before = snapshot(absence)
    absence.is_cancelled = True
    absence.save(update_fields=["is_cancelled"])
    log_update(request.user, absence, before)
    messages.success(request, f"Odwołano nieobecność: {absence}.")
    return redirect("tasks:absences")


# --- Pulpit właściciela i obciążenie ---------------------------------------------------------

@owner_required
def owner_dashboard(request):
    today = timezone.localdate()
    overdue_deadlines = Deadline.objects.open().filter(due_date__lt=today).select_related(
        "client", "client__primary_owner", "obligation__template", "responsible")
    groups = {}
    for d in overdue_deadlines:
        groups.setdefault(d.effective_responsible, []).append(d)
    overdue_tasks = Task.objects.open().filter(due_date__lt=today).select_related("assigned_to", "client")
    late_docs = late_records(MonthlyRecord.objects.all(), today)
    backup = read_status()
    if backup:
        backup["stale"] = (timezone.localtime().replace(tzinfo=None) - backup["created_at"]).days >= 2
    return render(request, "tasks/owner_dashboard.html", {
        "today": today,
        "groups": sorted(groups.items(), key=lambda item: -len(item[1])),
        "overdue_count": len(overdue_deadlines),
        "overdue_tasks": overdue_tasks,
        "workload": services.workload(today),
        "late_docs_count": len(late_docs),
        "absences": Absence.objects.active().filter(end__gte=today).select_related("user").order_by("start")[:10],
        "visible_client_ids": visible_client_ids(request.user),
        "backup": backup,
        "expiring": expiring_contracts(Client.objects.all(), today),
        "overdue_payments": overdue_by_client(today),
    })


@owner_required
def workload_view(request):
    return render(request, "tasks/workload.html", {"workload": services.workload(), "today": timezone.localdate()})


# --- Masowe przepisanie klientów -------------------------------------------------------------

@owner_required
def reassign(request):
    form = ReassignForm(request.POST or request.GET or None)
    clients = []
    if form.is_bound and form.is_valid():
        data = form.cleaned_data
        condition = Q()
        if data["scope"] in (services.SCOPE_PRIMARY, services.SCOPE_BOTH):
            condition |= Q(primary_owner=data["from_user"])
        if data["scope"] in (services.SCOPE_DEPUTY, services.SCOPE_BOTH):
            condition |= Q(deputy=data["from_user"])
        clients = Client.objects.filter(condition).select_related("primary_owner", "deputy")
        if request.method == "POST":
            ids = [int(i) for i in request.POST.getlist("client") if i.isdigit()]
            selected = [c for c in clients if c.pk in ids]
            if not selected:
                messages.error(request, "Zaznacz klientów do przepisania.")
            else:
                changed, skipped = services.reassign_clients(
                    selected, data["from_user"], data["to_user"], data["scope"], request.user,
                    move_explicit_deadlines=request.POST.get("move_deadlines") == "on",
                )
                messages.success(request, f"Przepisano klientów: {len(changed)}.")
                for client, reason in skipped:
                    messages.warning(request, f"Pominięto {client}: {reason}.")
                return redirect("tasks:reassign")
    return render(request, "tasks/reassign.html", {"form": form, "clients": clients})

