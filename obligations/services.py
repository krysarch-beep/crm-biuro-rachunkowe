"""Logika obowiązków i terminów: dobór szablonów do klienta, wyliczanie dat, generowanie terminów."""

import datetime
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from audit.models import AuditEntry
from audit.services import log_create, log_update, snapshot
from clients.models import Client

from .calendar import add_months, day_in_month, month_last_day, next_working_day
from .models import ClientObligation, Cycle, DayOff, Deadline, GenerationRun, ObligationTemplate

# Ile miesięcy naprzód generujemy terminy (bieżący + 2 kolejne).
HORIZON_MONTHS = 2


# --- Dobór obowiązków ------------------------------------------------------------------------

def template_applies(template: ObligationTemplate, client: Client) -> bool:
    """Czy szablon pasuje do profilu podatkowego klienta."""
    list_conditions = [
        (template.cond_legal_forms, client.legal_form),
        (template.cond_bookkeeping, client.bookkeeping),
        (template.cond_income_tax, client.income_tax),
        (template.cond_advance_payments, client.advance_payments),
        (template.cond_vat, client.vat),
        (template.cond_zus_days, client.zus_payment_day),
    ]
    if any(allowed and value not in allowed for allowed, value in list_conditions):
        return False
    flag_conditions = [
        (template.cond_vat_eu, client.vat_eu),
        (template.cond_oss, client.oss),
        (template.cond_ioss, client.ioss),
        (template.cond_opp, client.is_opp),
    ]
    return all(client_has for required, client_has in flag_conditions if required)


@dataclass
class ObligationReview:
    """Porównanie obowiązków klienta z tym, co wynika z profilu."""

    active: list          # aktywne obowiązki klienta (ClientObligation)
    inactive: list        # wyłączone obowiązki klienta
    to_add: list          # szablony pasujące do profilu, których klient nie ma aktywnych
    not_matching: list    # aktywne obowiązki, które nie pasują już do profilu

    @property
    def has_differences(self) -> bool:
        return bool(self.to_add or self.not_matching)


def review_obligations(client: Client) -> ObligationReview:
    obligations = list(client.obligations.select_related("template"))
    active = [o for o in obligations if o.is_active]
    active_templates = {o.template_id for o in active}
    templates = ObligationTemplate.objects.filter(is_active=True)
    to_add = [t for t in templates if t.id not in active_templates and template_applies(t, client)]
    not_matching = [o for o in active if not template_applies(o.template, client)]
    return ObligationReview(active, [o for o in obligations if not o.is_active], to_add, not_matching)


def add_obligations(client: Client, templates, user, today=None) -> list[ClientObligation]:
    """Dodaje (lub ponownie włącza) obowiązki i od razu generuje dla nich terminy."""
    changed = []
    with transaction.atomic():
        for template in templates:
            obligation, created = ClientObligation.objects.get_or_create(client=client, template=template)
            if created:
                log_create(user, obligation, client=client)
            elif not obligation.is_active:
                before = snapshot(obligation)
                obligation.is_active = True
                obligation.save(update_fields=["is_active"])
                log_update(user, obligation, before, client=client)
            else:
                continue
            changed.append(obligation)
        if changed:
            generate_deadlines(today=today, clients=[client], user=user)
    return changed


def deactivate_obligation(obligation: ClientObligation, user, today=None) -> int:
    """Wyłącza obowiązek. Przyszłe niezamknięte terminy dostają status „nie dotyczy” (nic nie znika)."""
    today = today or timezone.localdate()
    with transaction.atomic():
        before = snapshot(obligation)
        obligation.is_active = False
        obligation.save(update_fields=["is_active"])
        log_update(user, obligation, before, client=obligation.client)
        future = obligation.deadlines.open().filter(due_date__gte=today)
        count = 0
        for deadline in future:
            set_status(deadline, Deadline.Status.NOT_APPLICABLE, user, comment="Obowiązek wyłączony.")
            count += 1
    return count


# --- Wyliczanie dat --------------------------------------------------------------------------

def extra_days_off() -> frozenset:
    return frozenset(DayOff.objects.values_list("date", flat=True))


def period_end_month(template: ObligationTemplate, client: Client, year: int, month: int, quarter: int):
    """(rok, miesiąc) końca okresu."""
    if template.cycle == Cycle.MONTHLY:
        return year, month
    if template.cycle == Cycle.QUARTERLY:
        return year, quarter * 3
    return year, client.fiscal_year_end_month


def is_last_period_of_year(template: ObligationTemplate, client: Client, end_month: int) -> bool:
    return template.cycle != Cycle.YEARLY and end_month == client.fiscal_year_end_month


def compute_due_date(template, client, year, month=0, quarter=0, days_off=frozenset()):
    """Zwraca (termin wg reguły, termin po przesunięciu na dzień roboczy)."""
    end_year, end_month = period_end_month(template, client, year, month, quarter)
    months_after, due_day = template.months_after, template.due_day
    if template.last_period_months_after is not None and is_last_period_of_year(template, client, end_month):
        months_after = template.last_period_months_after
        due_day = template.last_period_due_day or due_day
    due_year, due_month = add_months(end_year, end_month, months_after)
    rule_date = day_in_month(due_year, due_month, due_day)
    shifted = next_working_day(rule_date, days_off) if template.shift_to_working_day else rule_date
    return rule_date, shifted


def generation_window(today: datetime.date) -> tuple[datetime.date, datetime.date]:
    """Od 1. dnia bieżącego miesiąca do końca miesiąca za HORIZON_MONTHS miesięcy."""
    end_year, end_month = add_months(today.year, today.month, HORIZON_MONTHS)
    return today.replace(day=1), month_last_day(end_year, end_month)


def candidate_periods(template: ObligationTemplate, start: datetime.date, end: datetime.date):
    """Okresy (rok, miesiąc, kwartał), których termin może wypaść w oknie [start, end].

    Termin wypada najwyżej 25 miesięcy po końcu okresu, więc sprawdzamy okresy od ~2 lat wstecz.
    """
    first_year, last_year = start.year - 3, end.year
    if template.cycle == Cycle.MONTHLY:
        for year in range(first_year, last_year + 1):
            for month in range(1, 13):
                yield year, month, 0
    elif template.cycle == Cycle.QUARTERLY:
        for year in range(first_year, last_year + 1):
            for quarter in range(1, 5):
                yield year, 0, quarter
    else:
        for year in range(first_year, last_year + 1):
            yield year, 0, 0


# --- Generowanie terminów --------------------------------------------------------------------

def generate_deadlines(today=None, clients=None, user=None) -> int:
    """Tworzy brakujące terminy w oknie generowania. Bezpieczne do wielokrotnego wywołania."""
    today = today or timezone.localdate()
    start, end = generation_window(today)
    days_off = extra_days_off()
    obligations = ClientObligation.objects.filter(
        is_active=True, template__is_active=True, client__status=Client.Status.ACTIVE,
    ).select_related("template", "client")
    if clients is not None:
        obligations = obligations.filter(client__in=clients)

    new = []
    for obligation in obligations:
        existing = set(obligation.deadlines.values_list("period_year", "period_month", "period_quarter"))
        for year, month, quarter in candidate_periods(obligation.template, start, end):
            if (year, month, quarter) in existing:
                continue
            rule_date, due = compute_due_date(obligation.template, obligation.client, year, month, quarter, days_off)
            if start <= due <= end:
                new.append(Deadline(
                    client=obligation.client, obligation=obligation, period_year=year, period_month=month,
                    period_quarter=quarter, due_date=due, rule_due_date=rule_date,
                ))
    if new:
        with transaction.atomic():
            Deadline.objects.bulk_create(new, ignore_conflicts=True)
            AuditEntry.objects.create(
                user=user if user is not None and user.is_authenticated else None,
                action=AuditEntry.Action.CREATE, object_type="terminy",
                object_repr=f"Wygenerowano terminy: {len(new)}",
                client=clients[0] if clients is not None and len(clients) == 1 else None,
                description=f"Okno: {start:%d.%m.%Y}–{end:%d.%m.%Y}",
            )
    return len(new)


def ensure_daily_generation(today=None) -> int | None:
    """Generuje terminy przy pierwszym wywołaniu danego dnia. Zwraca liczbę nowych albo None."""
    today = today or timezone.localdate()
    if GenerationRun.objects.filter(day=today).exists():
        return None
    try:
        with transaction.atomic():
            run = GenerationRun.objects.create(day=today)
            run.created_count = generate_deadlines(today=today)
            run.save(update_fields=["created_count"])
    except IntegrityError:  # równoczesne wywołanie z innej przeglądarki — już wygenerowano
        return None
    return run.created_count


def recalculate_open_deadlines(template: ObligationTemplate, user, today=None) -> int:
    """Po zmianie reguły szablonu przelicza daty niezamkniętych terminów od dziś."""
    today = today or timezone.localdate()
    days_off = extra_days_off()
    changed = 0
    deadlines = Deadline.objects.open().filter(obligation__template=template, due_date__gte=today)
    for deadline in deadlines.select_related("client"):
        rule_date, due = compute_due_date(template, deadline.client, deadline.period_year,
                                          deadline.period_month, deadline.period_quarter, days_off)
        if (rule_date, due) != (deadline.rule_due_date, deadline.due_date):
            before = snapshot(deadline)
            deadline.rule_due_date, deadline.due_date = rule_date, due
            deadline.save(update_fields=["rule_due_date", "due_date", "updated_at"])
            log_update(user, deadline, before, client=deadline.client,
                       description="Przeliczono po zmianie szablonu")
            changed += 1
    return changed


def recalculate_for_days_off(user, today=None) -> int:
    """Po dodaniu/usunięciu dnia wolnego przelicza niezamknięte przyszłe terminy wszystkich szablonów."""
    return sum(recalculate_open_deadlines(t, user, today) for t in ObligationTemplate.objects.all())


# --- Zmiana statusu --------------------------------------------------------------------------

def set_status(deadline: Deadline, status: str, user, comment: str | None = None) -> Deadline:
    before = snapshot(deadline)
    deadline.status = status
    if status == Deadline.Status.DONE:
        deadline.done_by, deadline.done_at = user, timezone.now()
    else:
        deadline.done_by, deadline.done_at = None, None
    if comment:
        deadline.comment = f"{deadline.comment}\n{comment}".strip()
    deadline.save()
    log_update(user, deadline, before, client=deadline.client)
    return deadline


def toggle_done(deadline: Deadline, user) -> Deadline:
    """Jedno kliknięcie: niezamknięty → zrobione; zrobione → do zrobienia."""
    if deadline.status == Deadline.Status.DONE:
        return set_status(deadline, Deadline.Status.TODO, user)
    if deadline.is_open:
        return set_status(deadline, Deadline.Status.DONE, user)
    return deadline
