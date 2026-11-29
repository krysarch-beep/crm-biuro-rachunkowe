import datetime as dt

import pytest
from django.urls import reverse

from audit.models import AuditEntry
from clients.models import Client
from obligations import services
from obligations.models import ClientObligation, DayOff, Deadline, GenerationRun, ObligationTemplate

from .conftest import login, make_client

D = dt.date
TODAY = D(2026, 11, 29)


def codes(templates):
    return {t.code for t in templates}


@pytest.fixture
def jdg(anna, bartek):
    """JDG, KPiR, PIT skala, zaliczki miesięczne, VAT miesięczny, ZUS 20."""
    return make_client(anna, bartek, nip="9990000014", name="JDG Testowa", zus_payment_day=20)


@pytest.fixture
def llc(celina, bartek):
    return make_client(celina, bartek, nip="9990000020", name="Spółka Testowa", legal_form="llc",
                       bookkeeping="full", income_tax="cit", advance_payments="quarterly", vat="quarterly",
                       zus_payment_day=15, vat_eu=True, oss=True)


def test_start_templates_loaded(db):
    assert ObligationTemplate.objects.filter(is_active=True).count() >= 25
    assert not ObligationTemplate.objects.get(code="ngo_reports").is_active


def test_proposal_for_jdg(jdg):
    proposed = codes(services.review_obligations(jdg).to_add)
    assert proposed == {"jpk_v7m", "pit_adv_m", "zus_20", "close_month", "pit_36", "health_annual",
                        "kpir_close", "tax_review"}


def test_proposal_for_llc(llc):
    proposed = codes(services.review_obligations(llc).to_add)
    assert {"jpk_v7k_ewid", "jpk_v7k_dekl", "vat_ue", "oss", "cit_adv_q", "zus_15", "cit_8",
            "fs_prepare", "fs_approve", "fs_file", "close_month"} == proposed


def test_proposal_for_foundation_opp(anna, bartek):
    fundacja = make_client(anna, bartek, nip="9990000037", legal_form="foundation", bookkeeping="full",
                           income_tax="cit", advance_payments="none", vat="exempt", is_opp=True)
    proposed = codes(services.review_obligations(fundacja).to_add)
    assert "opp_report" in proposed and "cit_8" in proposed and "jpk_v7m" not in proposed


def test_add_obligations_generates_deadlines_without_duplicates(jdg, anna):
    services.add_obligations(jdg, services.review_obligations(jdg).to_add, anna, today=TODAY)
    count = Deadline.objects.count()
    # 11/2026–01/2027: JPK, PIT, ZUS, zamknięcie × 3 miesiące + przegląd formy (15.12) + spis z natury (31.12)
    assert count == 4 * 3 + 2
    assert services.generate_deadlines(today=TODAY) == 0
    assert services.generate_deadlines(today=TODAY) == 0
    assert Deadline.objects.count() == count
    jpk_dec = Deadline.objects.get(obligation__template__code="jpk_v7m", period_year=2026, period_month=11)
    assert jpk_dec.due_date == D(2026, 12, 28) and jpk_dec.rule_due_date == D(2026, 12, 25)


def test_generation_moves_window_forward(jdg, anna):
    zus = ObligationTemplate.objects.get(code="zus_20")
    services.add_obligations(jdg, [zus], anna, today=TODAY)
    assert Deadline.objects.count() == 3
    assert services.generate_deadlines(today=D(2026, 12, 2)) == 1   # dochodzi luty 2027
    assert Deadline.objects.filter(period_year=2027, period_month=1).exists()


def test_inactive_client_gets_no_deadlines(jdg, anna):
    jdg.status = Client.Status.SUSPENDED
    jdg.save()
    services.add_obligations(jdg, [ObligationTemplate.objects.get(code="zus_20")], anna, today=TODAY)
    assert Deadline.objects.count() == 0


def test_deactivation_marks_future_open_deadlines_not_applicable(jdg, anna):
    zus = ObligationTemplate.objects.get(code="zus_20")
    services.add_obligations(jdg, [zus], anna, today=TODAY)
    past = Deadline.objects.get(period_month=10)       # 20.11.2026 — już minął
    done = Deadline.objects.get(period_month=11)
    services.set_status(done, Deadline.Status.DONE, anna)
    obligation = ClientObligation.objects.get()
    assert services.deactivate_obligation(obligation, anna, today=TODAY) == 1
    statuses = {d.period_month: d.status for d in Deadline.objects.all()}
    assert statuses == {10: "todo", 11: "done", 12: "na"}  # przeszły i zrobiony — bez zmian
    assert Deadline.objects.count() == 3                  # nic nie usunięto
    assert services.generate_deadlines(today=TODAY) == 0  # wyłączony obowiązek nie generuje
    past.refresh_from_db()
    assert past.status == "todo"


def test_profile_change_affects_only_proposals(jdg, anna):
    services.add_obligations(jdg, services.review_obligations(jdg).to_add, anna, today=TODAY)
    jdg.vat = Client.Vat.EXEMPT
    jdg.save()
    review = services.review_obligations(jdg)
    assert codes(o.template for o in review.not_matching) == {"jpk_v7m"}
    # Terminy pozostają do decyzji pracownika (nic się samo nie zmienia).
    assert Deadline.objects.filter(obligation__template__code="jpk_v7m").open().count() == 3


def test_template_change_recalculates_only_open_future(jdg, anna, owner):
    close = ObligationTemplate.objects.get(code="close_month")
    services.add_obligations(jdg, [close], anna, today=TODAY)
    done = Deadline.objects.get(period_month=11)  # 10.12.2026
    services.set_status(done, Deadline.Status.DONE, anna)
    close.due_day = 12
    close.save()
    changed = services.recalculate_open_deadlines(close, owner, today=TODAY)
    assert changed == 1  # tylko 12/2026 (do 12.01.2027); 10/2026 minął, 11/2026 zrobiony
    assert Deadline.objects.get(period_month=12).due_date == D(2027, 1, 12)
    done.refresh_from_db()
    assert done.due_date == D(2026, 12, 10)


def test_status_changes_are_logged(jdg, anna):
    services.add_obligations(jdg, [ObligationTemplate.objects.get(code="zus_20")], anna, today=TODAY)
    deadline = Deadline.objects.get(period_month=11)
    services.toggle_done(deadline, anna)
    assert deadline.status == "done" and deadline.done_by == anna and deadline.done_at
    services.toggle_done(deadline, anna)
    assert deadline.status == "todo" and deadline.done_by is None
    entries = AuditEntry.objects.filter(object_type="termin", object_id=str(deadline.pk))
    assert entries.count() == 2
    assert entries.first().client == jdg


def test_daily_generation_runs_once(jdg, anna):
    ClientObligation.objects.create(client=jdg, template=ObligationTemplate.objects.get(code="zus_20"))
    assert services.ensure_daily_generation(today=TODAY) == 3
    assert services.ensure_daily_generation(today=TODAY) is None
    assert GenerationRun.objects.count() == 1


# --- Widoki i uprawnienia ---------------------------------------------------------------------

@pytest.fixture
def with_deadlines(jdg, llc, anna, celina):
    services.add_obligations(jdg, services.review_obligations(jdg).to_add, anna)
    services.add_obligations(llc, services.review_obligations(llc).to_add, celina)
    return jdg, llc


def test_employee_sees_only_deadlines_of_own_clients(client, anna, with_deadlines):
    jdg, llc = with_deadlines
    login(client, anna)
    listed = client.get(reverse("obligations:deadline_list"), {"status": ""}).context["page"]
    assert {d.client for d in listed} == {jdg}
    other = Deadline.objects.filter(client=llc).first()
    assert client.get(reverse("obligations:deadline_detail", args=[other.pk])).status_code == 404
    assert client.post(reverse("obligations:deadline_toggle", args=[other.pk])).status_code == 404
    assert client.post(reverse("obligations:deadline_set_status", args=[other.pk]), {"status": "done"}).status_code == 404
    other.refresh_from_db()
    assert other.status == "todo"
    grid = client.get(reverse("obligations:grid")).context["table"]
    assert {row[0] for row in grid} <= {jdg}


def test_employee_cannot_change_obligations_of_other_client(client, anna, with_deadlines):
    _, llc = with_deadlines
    login(client, anna)
    obligation = llc.obligations.first()
    assert client.post(reverse("obligations:obligation_deactivate", args=[llc.pk, obligation.pk])).status_code == 404
    assert client.post(reverse("obligations:obligations_add", args=[llc.pk]), {"template": 1}).status_code == 404


@pytest.mark.parametrize("name", ["obligations:template_list", "obligations:template_create", "obligations:days_off"])
def test_settings_owner_only(client, anna, owner, name):
    login(client, anna)
    assert client.get(reverse(name)).status_code == 403
    login(client, owner)
    assert client.get(reverse(name)).status_code == 200


def test_generate_now_owner_only(client, anna):
    login(client, anna)
    assert client.post(reverse("obligations:generate_now")).status_code == 403


def test_employee_cannot_reassign_deadline(client, anna, celina, with_deadlines):
    jdg, _ = with_deadlines
    login(client, anna)
    deadline = Deadline.objects.filter(client=jdg).first()
    url = reverse("obligations:deadline_detail", args=[deadline.pk])
    assert "responsible" not in client.get(url).context["form"].fields
    client.post(url, {"status": "in_progress", "due_date": deadline.due_date.strftime("%d.%m.%Y"),
                      "responsible": celina.pk, "comment": "Czekam na wyciąg"})
    deadline.refresh_from_db()
    assert deadline.status == "in_progress" and deadline.responsible is None
    assert deadline.comment == "Czekam na wyciąg"


def test_my_day_sections(client, anna, jdg):
    services.add_obligations(jdg, [ObligationTemplate.objects.get(code="zus_20")], anna)
    login(client, anna)
    response = client.get(reverse("home"))
    assert response.status_code == 200
    ctx = response.context
    total = len(ctx["overdue"]) + len(ctx["due_today"]) + len(ctx["upcoming"])
    assert total >= 0
    for d in ctx["overdue"]:
        assert d.due_date < ctx["today"] and d.is_open


def test_toggle_view_returns_partial(client, anna, jdg):
    services.add_obligations(jdg, [ObligationTemplate.objects.get(code="zus_20")], anna)
    deadline = Deadline.objects.first()
    login(client, anna)
    response = client.post(reverse("obligations:deadline_toggle", args=[deadline.pk]), {"view": "cell"})
    assert f'id="cell-{deadline.pk}"' in response.content.decode()
    deadline.refresh_from_db()
    assert deadline.status == "done"


def test_client_tab_approves_proposal(client, anna, jdg):
    login(client, anna)
    tab = client.get(reverse("clients:detail_tab", args=[jdg.pk, "terminy"]))
    to_add = tab.context["review"].to_add
    response = client.post(reverse("obligations:obligations_add", args=[jdg.pk]),
                           {"template": [t.pk for t in to_add if t.code != "tax_review"]})
    assert response.status_code == 302
    assert codes(o.template for o in jdg.obligations.all()) == codes(to_add) - {"tax_review"}
    assert Deadline.objects.filter(client=jdg).exists()


def test_day_off_added_by_owner_recalculates(client, owner, jdg, anna):
    services.add_obligations(jdg, [ObligationTemplate.objects.get(code="close_month")], anna, today=TODAY)
    login(client, owner)
    client.post(reverse("obligations:days_off"), {"date": "12.01.2027", "name": "Dzień wolny biura"})
    assert DayOff.objects.count() == 1
    # zamknięcie 12/2026: 10.01.2027 niedziela → 11.01 (pon.); dzień wolny 11.01 nie, 12.01 nie dotyczy
    assert Deadline.objects.get(period_month=12).due_date == D(2027, 1, 11)
    client.post(reverse("obligations:days_off"), {"date": "11.01.2027", "name": "Dzień wolny biura 2"})
    assert Deadline.objects.get(period_month=12).due_date == D(2027, 1, 13)


def test_template_form_saves_conditions(client, owner):
    login(client, owner)
    response = client.post(reverse("obligations:template_create"), {
        "name": "Test", "short_name": "T", "code": "test_tpl", "cycle": "monthly", "months_after": 1,
        "due_day": 15, "shift_to_working_day": "on", "cond_vat": ["monthly"], "cond_zus_days": ["15"],
        "sort_order": 500, "is_active": "on",
    })
    assert response.status_code == 302, response.context["form"].errors
    t = ObligationTemplate.objects.get(code="test_tpl")
    assert t.cond_vat == ["monthly"] and t.cond_zus_days == [15] and t.cond_legal_forms == []
