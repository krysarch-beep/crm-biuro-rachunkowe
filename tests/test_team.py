import datetime as dt

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import Absence
from audit.models import AuditEntry
from clients.models import Client
from obligations import services as obligation_services
from obligations.models import Deadline, ObligationTemplate
from tasks import services
from tasks.models import Task

from .conftest import login, make_client


@pytest.fixture
def today():
    return timezone.localdate()


@pytest.fixture
def client_a(anna, bartek):
    """Opiekun Anna, zastępca Bartek."""
    return make_client(anna, bartek, nip="9990000014", name="Klient Anny", zus_payment_day=20)


def deadline_for(client, due, responsible=None, period=None):
    template = ObligationTemplate.objects.get(code="zus_20")
    obligation, _ = client.obligations.get_or_create(template=template)
    year, month, quarter = period or (due.year, due.month, 0)
    return Deadline.objects.create(client=client, obligation=obligation, period_year=year, period_month=month,
                                   period_quarter=quarter, due_date=due, rule_due_date=due, responsible=responsible)


def absent(user, start, end, by=None):
    return Absence.objects.create(user=user, start=start, end=end, created_by=by or user)


# --- Zastępstwa (kryterium MVP nr 5) ----------------------------------------------------------

def test_absence_moves_deadlines_to_deputy_dashboard(client, anna, bartek, client_a, today):
    in_absence = deadline_for(client_a, today + dt.timedelta(days=2))
    after_absence = deadline_for(client_a, today + dt.timedelta(days=6), period=(2000, 0, 1))
    login(client, bartek)
    assert client.get(reverse("home")).context["substitutions"] == 0
    login(client, anna)
    client.post(reverse("tasks:absences"), {"start": today.strftime("%d.%m.%Y"),
                                            "end": (today + dt.timedelta(days=3)).strftime("%d.%m.%Y"), "note": "urlop"})
    assert Absence.objects.get().user == anna
    login(client, bartek)
    response = client.get(reverse("home"))
    items = response.context["overdue"] + response.context["due_today"] + response.context["upcoming"]
    assert in_absence in items and after_absence not in items
    assert next(i for i in items if i == in_absence).substitute_for == anna
    assert "zastępstwo za" in response.content.decode()


def test_overdue_deadline_goes_to_deputy_while_absent(anna, bartek, client_a, today):
    overdue = deadline_for(client_a, today - dt.timedelta(days=3))
    absent(anna, today, today + dt.timedelta(days=5))
    assert services.substitution_deadlines(bartek, today) == [overdue]


def test_finished_absence_does_not_move_deadlines(anna, bartek, client_a, today):
    deadline_for(client_a, today - dt.timedelta(days=3))
    absent(anna, today - dt.timedelta(days=10), today - dt.timedelta(days=1))
    assert services.substitution_deadlines(bartek, today) == []


def test_cancelled_absence_ignored(anna, bartek, client_a, today):
    deadline_for(client_a, today + dt.timedelta(days=1))
    absence = absent(anna, today, today + dt.timedelta(days=3))
    absence.is_cancelled = True
    absence.save()
    assert services.substitution_deadlines(bartek, today) == []


def test_absent_deputy_responsible_goes_to_primary_owner(anna, bartek, client_a, today):
    d = deadline_for(client_a, today + dt.timedelta(days=1), responsible=bartek)
    absent(bartek, today, today + dt.timedelta(days=3))
    assert services.substitution_deadlines(anna, today) == [d]
    assert services.substitution_deadlines(bartek, today) == []


def test_task_of_absent_person_goes_to_client_deputy(anna, bartek, celina, client_a, today):
    task = Task.objects.create(title="Wezwanie US", due_date=today + dt.timedelta(days=1), assigned_to=anna,
                               client=client_a, created_by=anna)
    Task.objects.create(title="Bez klienta", due_date=today, assigned_to=anna, created_by=anna)
    absent(anna, today, today + dt.timedelta(days=3))
    assert services.substitution_tasks(bartek, today) == [task]
    assert services.substitution_tasks(celina, today) == []


def test_employee_can_only_enter_own_absence(client, anna, bartek, today):
    login(client, anna)
    form = client.get(reverse("tasks:absences")).context["form"]
    assert "user" not in form.fields
    client.post(reverse("tasks:absences"), {"user": bartek.pk, "start": today.strftime("%d.%m.%Y"),
                                            "end": today.strftime("%d.%m.%Y")})
    assert Absence.objects.get().user == anna


def test_absence_cancel_permissions(client, anna, bartek, today):
    absence = absent(bartek, today, today)
    login(client, anna)
    assert client.post(reverse("tasks:absence_cancel", args=[absence.pk])).status_code == 403
    login(client, bartek)
    client.post(reverse("tasks:absence_cancel", args=[absence.pk]))
    absence.refresh_from_db()
    assert absence.is_cancelled and Absence.objects.count() == 1


def test_absence_end_before_start_rejected(client, owner, anna):
    login(client, owner)
    response = client.post(reverse("tasks:absences"), {"user": anna.pk, "start": "10.12.2026", "end": "01.12.2026"})
    assert "end" in response.context["form"].errors


# --- Zadania ad hoc ---------------------------------------------------------------------------

def test_task_create_toggle_and_log(client, anna, bartek, client_a, today):
    login(client, anna)
    response = client.post(reverse("tasks:create"), {
        "title": "Odpowiedzieć na wezwanie US", "due_date": today.strftime("%d.%m.%Y"),
        "assigned_to": bartek.pk, "client": client_a.pk, "description": "",
    })
    assert response.status_code == 302
    task = Task.objects.get()
    assert task.created_by == anna and task.status == "todo"
    client.post(reverse("tasks:toggle", args=[task.pk]))
    task.refresh_from_db()
    assert task.status == "done" and task.done_by == anna
    assert AuditEntry.objects.filter(object_type="zadanie", client=client_a).count() == 2


def test_task_visibility(client, anna, bartek, celina, client_a, today):
    other_client = make_client(celina, bartek, nip="9990000020", name="Klient Celiny")
    assigned = Task.objects.create(title="Dla Anny u Celiny", due_date=today, assigned_to=anna,
                                   client=other_client, created_by=celina)
    hidden = Task.objects.create(title="Celiny", due_date=today, assigned_to=celina, client=other_client,
                                 created_by=celina)
    on_my_client = Task.objects.create(title="Bartka u Anny", due_date=today, assigned_to=bartek,
                                       client=client_a, created_by=bartek)
    assert set(Task.objects.visible_to(anna)) == {assigned, on_my_client}
    login(client, anna)
    assert client.get(reverse("tasks:edit", args=[hidden.pk])).status_code == 404
    assert client.post(reverse("tasks:toggle", args=[hidden.pk])).status_code == 404
    page = client.get(reverse("tasks:list")).content.decode()
    assert "Dla Anny u Celiny" in page
    # zadanie u cudzego klienta nie daje linku do karty tego klienta
    assert reverse("clients:detail_tab", args=[other_client.pk, "terminy"]) not in page


def test_task_client_choices_limited_to_visible(client, anna, celina, bartek):
    other_client = make_client(celina, bartek, nip="9990000020")
    login(client, anna)
    form = client.get(reverse("tasks:create")).context["form"]
    assert other_client not in form.fields["client"].queryset


def test_dashboard_includes_own_tasks(client, anna, today):
    Task.objects.create(title="Moje zadanie", due_date=today, assigned_to=anna, created_by=anna)
    login(client, anna)
    response = client.get(reverse("home"))
    assert [i.title for i in response.context["due_today"] if i.kind == "task"] == ["Moje zadanie"]


# --- Obciążenie, pulpit właściciela, przepisanie ----------------------------------------------

def test_workload(anna, bartek, client_a, today):
    make_client(anna, bartek, nip="9990000020", bookkeeping="full")
    deadline_for(client_a, today - dt.timedelta(days=1))
    Task.objects.create(title="x", due_date=today - dt.timedelta(days=1), assigned_to=bartek, created_by=anna)
    rows = {r["user"]: r for r in services.workload(today)}
    assert rows[anna]["clients"] == 2 and rows[anna]["kpir"] == 1 and rows[anna]["full"] == 1
    assert rows[anna]["overdue"] == 1 and rows[bartek]["deputy"] == 2
    assert rows[bartek]["tasks_overdue"] == 1


@pytest.mark.parametrize("name", ["tasks:owner_dashboard", "tasks:workload", "tasks:reassign"])
def test_team_owner_pages(client, anna, owner, name):
    login(client, anna)
    assert client.get(reverse(name)).status_code == 403
    login(client, owner)
    assert client.get(reverse(name)).status_code == 200


def test_owner_dashboard_groups_overdue(client, owner, anna, client_a, today):
    deadline_for(client_a, today - dt.timedelta(days=2))
    login(client, owner)
    response = client.get(reverse("tasks:owner_dashboard"))
    assert response.context["overdue_count"] == 1
    assert response.context["groups"][0][0] == anna


def test_reassign_clients(client, owner, anna, bartek, celina, client_a, today):
    second = make_client(anna, celina, nip="9990000020", name="Drugi klient Anny")
    explicit = deadline_for(client_a, today + dt.timedelta(days=3), responsible=anna)
    login(client, owner)
    preview = client.get(reverse("tasks:reassign"), {"from_user": anna.pk, "to_user": celina.pk, "scope": "primary"})
    assert set(preview.context["clients"]) == {client_a, second}
    response = client.post(reverse("tasks:reassign"), {
        "from_user": anna.pk, "to_user": celina.pk, "scope": "primary",
        "client": [client_a.pk, second.pk], "move_deadlines": "on",
    })
    assert response.status_code == 302
    client_a.refresh_from_db()
    second.refresh_from_db()
    assert client_a.primary_owner == celina
    assert second.primary_owner == anna  # pominięty: Celina jest tam zastępcą
    explicit.refresh_from_db()
    assert explicit.responsible == celina
    assert AuditEntry.objects.filter(client=client_a, description="Masowe przepisanie klientów").exists()


def test_reassign_skips_same_person(owner, anna, bartek, client_a):
    changed, skipped = services.reassign_clients([client_a], anna, bartek, "primary", owner)
    assert changed == [] and len(skipped) == 1
    client_a.refresh_from_db()
    assert client_a.primary_owner == anna


def test_mvp_employee_has_no_access_to_settings_by_url(client, anna):
    """Kryterium MVP nr 6 — zbiorczo: wszystkie ustawienia i moduły właściciela."""
    login(client, anna)
    for name in ["accounts:user_list", "audit_log", "obligations:template_list", "obligations:days_off",
                 "documents:default_items", "clients:import", "clients:export", "tasks:owner_dashboard",
                 "tasks:workload", "tasks:reassign"]:
        assert client.get(reverse(name)).status_code == 403, name


def test_generation_unaffected_by_client_reassign(owner, anna, celina, client_a, bartek):
    obligation_services.add_obligations(client_a, [ObligationTemplate.objects.get(code="zus_20")], anna)
    count = Deadline.objects.count()
    services.reassign_clients([client_a], anna, celina, "primary", owner)
    assert obligation_services.generate_deadlines() == 0 and Deadline.objects.count() == count
    assert Deadline.objects.assigned_to(celina).count() == count
    assert Client.objects.get(pk=client_a.pk).primary_owner == celina
