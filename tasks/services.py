"""Zespół: zastępstwa, zadania ad hoc, obciążenie, masowe przepisanie klientów."""

import datetime
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from accounts.models import Absence, User
from audit.services import log_update, snapshot
from clients.models import Client
from obligations.models import Deadline

from .models import Task


# --- Zastępstwa ------------------------------------------------------------------------------

def substitute_for(client: Client, absent_user):
    """Kto zastępuje nieobecnego przy danym kliencie: zastępca klienta, a gdy to on jest nieobecny — opiekun."""
    return client.primary_owner if absent_user.pk == client.deputy_id else client.deputy


def _absences_by_user(start, end) -> dict:
    """Nieobecności trwające w okresie [start, end] (zakończone przed `start` nie przenoszą terminów)."""
    result = defaultdict(list)
    for absence in Absence.objects.active().filter(start__lte=end, end__gte=start):
        result[absence.user_id].append(absence)
    return result


def _is_covered(absences, due_date, today) -> bool:
    """Termin przechodzi na zastępcę, gdy przypada w czasie nieobecności albo jest zaległy, a osoba jest nieobecna dziś."""
    return any(a.covers(due_date) or (due_date < today and a.covers(today)) for a in absences)


def substitution_deadlines(user, today=None, until=None) -> list[Deadline]:
    """Niezamknięte terminy nieobecnych osób, które użytkownik przejmuje (zaległe i do `until`)."""
    today = today or timezone.localdate()
    until = until or today + datetime.timedelta(days=7)
    absences = _absences_by_user(today, until)
    if not absences:
        return []
    candidates = Deadline.objects.visible_to(user).open().filter(due_date__lte=until).select_related(
        "client", "client__primary_owner", "client__deputy", "obligation__template", "responsible",
    )
    result = []
    for deadline in candidates:
        absent = deadline.effective_responsible
        if absent.pk == user.pk or absent.pk not in absences:
            continue
        if _is_covered(absences[absent.pk], deadline.due_date, today) and substitute_for(deadline.client, absent) == user:
            deadline.substitute_for = absent
            result.append(deadline)
    return result


def substitution_tasks(user, today=None, until=None) -> list[Task]:
    """Otwarte zadania nieobecnych osób dotyczące klientów, przy których użytkownik jest zastępstwem."""
    today = today or timezone.localdate()
    until = until or today + datetime.timedelta(days=7)
    absences = _absences_by_user(today, until)
    if not absences:
        return []
    candidates = Task.objects.open().filter(due_date__lte=until, client__in=Client.objects.visible_to(user)) \
        .exclude(assigned_to=user).select_related("client", "assigned_to", "client__deputy", "client__primary_owner")
    result = []
    for task in candidates:
        absent = task.assigned_to
        if absent.pk in absences and _is_covered(absences[absent.pk], task.due_date, today) \
                and substitute_for(task.client, absent) == user:
            task.substitute_for = absent
            result.append(task)
    return result


# --- Zadania ad hoc --------------------------------------------------------------------------

def set_task_status(task: Task, status: str, user) -> Task:
    before = snapshot(task)
    task.status = status
    if status == Task.Status.DONE:
        task.done_by, task.done_at = user, timezone.now()
    else:
        task.done_by = task.done_at = None
    task.save()
    log_update(user, task, before, client=task.client)
    return task


def toggle_task(task: Task, user) -> Task:
    if task.status == Task.Status.DONE:
        return set_task_status(task, Task.Status.TODO, user)
    if task.is_open:
        return set_task_status(task, Task.Status.DONE, user)
    return task


# --- Obciążenie ------------------------------------------------------------------------------

def workload(today=None) -> list[dict]:
    """Zestawienie per aktywny użytkownik: klienci, terminy, zadania."""
    today = today or timezone.localdate()
    week_end = today + datetime.timedelta(days=7)
    users = list(User.objects.filter(is_active=True))
    rows = {u.pk: {"user": u, "clients": 0, "kpir": 0, "lump_sum": 0, "full": 0, "deputy": 0,
                   "open": 0, "overdue": 0, "week": 0, "tasks_open": 0, "tasks_overdue": 0,
                   "absent_today": False} for u in users}
    for client in Client.objects.filter(status=Client.Status.ACTIVE):
        if client.primary_owner_id in rows:
            row = rows[client.primary_owner_id]
            row["clients"] += 1
            row[client.bookkeeping] += 1
        if client.deputy_id in rows:
            rows[client.deputy_id]["deputy"] += 1
    for deadline in Deadline.objects.open().select_related("client"):
        row = rows.get(deadline.responsible_id or deadline.client.primary_owner_id)
        if row:
            row["open"] += 1
            row["overdue"] += deadline.due_date < today
            row["week"] += today <= deadline.due_date <= week_end
    for task in Task.objects.open():
        row = rows.get(task.assigned_to_id)
        if row:
            row["tasks_open"] += 1
            row["tasks_overdue"] += task.due_date < today
    for absence in Absence.objects.covering(today):
        if absence.user_id in rows:
            rows[absence.user_id]["absent_today"] = True
    return sorted(rows.values(), key=lambda r: (-r["clients"], str(r["user"])))


# --- Masowe przepisanie klientów -------------------------------------------------------------

SCOPE_PRIMARY, SCOPE_DEPUTY, SCOPE_BOTH = "primary", "deputy", "both"


def reassign_clients(clients, from_user, to_user, scope, by_user, move_explicit_deadlines=False):
    """Przepisuje klientów z jednej osoby na drugą. Zwraca (zmienieni, pominięci z powodem)."""
    changed, skipped = [], []
    with transaction.atomic():
        for client in clients:
            before = snapshot(client)
            if scope in (SCOPE_PRIMARY, SCOPE_BOTH) and client.primary_owner_id == from_user.pk:
                client.primary_owner = to_user
            if scope in (SCOPE_DEPUTY, SCOPE_BOTH) and client.deputy_id == from_user.pk:
                client.deputy = to_user
            if client.primary_owner_id == client.deputy_id:
                skipped.append((client, f"{to_user} byłby jednocześnie opiekunem i zastępcą"))
                client.refresh_from_db()
                continue
            client.save()
            if log_update(by_user, client, before, client=client, description="Masowe przepisanie klientów"):
                changed.append(client)
            if move_explicit_deadlines:
                for deadline in client.deadlines.open().filter(responsible=from_user):
                    d_before = snapshot(deadline)
                    deadline.responsible = to_user
                    deadline.save(update_fields=["responsible", "updated_at"])
                    log_update(by_user, deadline, d_before, client=client, description="Masowe przepisanie klientów")
    return changed, skipped
