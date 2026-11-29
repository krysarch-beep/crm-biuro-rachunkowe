"""Startowy zestaw szablonów obowiązków (załącznik A spec.md, zaakceptowany 2026-11-29).

To konfiguracja startowa, nie porada podatkowa — szablony edytuje właściciel w ustawieniach.
Migracja dodaje tylko brakujące kody, niczego nie nadpisuje.
"""

from django.db import migrations

VERIFY = "Propozycja do weryfikacji przez właściciela."

# kod, nazwa, skrót, cykl, mies. po okresie, dzień, {dodatkowe pola}
TEMPLATES = [
    ("jpk_v7m", "JPK_V7M + zapłata VAT", "JPK_V7M", "monthly", 1, 25, {"cond_vat": ["monthly"]}),
    ("jpk_v7k_ewid", "JPK_V7K — część ewidencyjna", "V7K ewid.", "monthly", 1, 25, {"cond_vat": ["quarterly"]}),
    ("jpk_v7k_dekl", "JPK_V7K — deklaracja + zapłata VAT", "V7K dekl.", "quarterly", 1, 25,
     {"cond_vat": ["quarterly"]}),
    ("vat_ue", "VAT-UE", "VAT-UE", "monthly", 1, 25, {"cond_vat_eu": True}),
    ("oss", "VAT OSS (VIU-DO) — deklaracja + zapłata", "OSS", "quarterly", 1, 31,
     {"cond_oss": True, "description": VERIFY + " Sprawdzić, czy termin przesuwa się na dzień roboczy."}),
    ("ioss", "VAT IOSS (VIOSS-DO) — deklaracja + zapłata", "IOSS", "monthly", 1, 31,
     {"cond_ioss": True, "description": VERIFY + " Sprawdzić, czy termin przesuwa się na dzień roboczy."}),
    ("pit_adv_m", "Zaliczka PIT — miesięczna", "PIT mies.", "monthly", 1, 20,
     {"cond_income_tax": ["pit_scale", "pit_linear"], "cond_advance_payments": ["monthly", "simplified"]}),
    ("pit_adv_q", "Zaliczka PIT — kwartalna", "PIT kw.", "quarterly", 1, 20,
     {"cond_income_tax": ["pit_scale", "pit_linear"], "cond_advance_payments": ["quarterly"]}),
    ("lump_m", "Ryczałt ewidencjonowany — miesięczny", "Ryczałt mies.", "monthly", 1, 20,
     {"cond_income_tax": ["lump_sum"], "cond_advance_payments": ["monthly", "simplified"],
      "last_period_months_after": 2, "last_period_due_day": 31,
      "description": "Za ostatni okres roku — do końca lutego (razem z PIT-28)."}),
    ("lump_q", "Ryczałt ewidencjonowany — kwartalny", "Ryczałt kw.", "quarterly", 1, 20,
     {"cond_income_tax": ["lump_sum"], "cond_advance_payments": ["quarterly"],
      "last_period_months_after": 2, "last_period_due_day": 31,
      "description": "Za ostatni kwartał roku — do końca lutego (razem z PIT-28)."}),
    ("cit_adv_m", "Zaliczka CIT — miesięczna", "CIT mies.", "monthly", 1, 20,
     {"cond_income_tax": ["cit"], "cond_advance_payments": ["monthly", "simplified"]}),
    ("cit_adv_q", "Zaliczka CIT — kwartalna", "CIT kw.", "quarterly", 1, 20,
     {"cond_income_tax": ["cit"], "cond_advance_payments": ["quarterly"],
      "description": "Kwartały kalendarzowe."}),
    ("zus_15", "ZUS — deklaracja i składki (do 15.)", "ZUS 15", "monthly", 1, 15, {"cond_zus_days": [15]}),
    ("zus_20", "ZUS — deklaracja i składki (do 20.)", "ZUS 20", "monthly", 1, 20, {"cond_zus_days": [20]}),
    ("close_month", "Zamknięcie miesiąca w księgach", "Zamknięcie", "monthly", 1, 10,
     {"description": "Termin wewnętrzny biura."}),
    ("pit_36", "PIT-36 / PIT-36L", "PIT-36", "yearly", 4, 30,
     {"cond_legal_forms": ["jdg"], "cond_income_tax": ["pit_scale", "pit_linear"]}),
    ("pit_28", "PIT-28", "PIT-28", "yearly", 4, 30, {"cond_legal_forms": ["jdg"], "cond_income_tax": ["lump_sum"]}),
    ("health_annual", "Roczne rozliczenie składki zdrowotnej", "Zdrowotna roczna", "yearly", 5, 20,
     {"cond_legal_forms": ["jdg"], "description": "Wraz z deklaracją ZUS za kwiecień."}),
    ("cit_8", "CIT-8", "CIT-8", "yearly", 3, 31, {"cond_income_tax": ["cit"]}),
    ("cit_8e", "CIT-8E (estoński CIT)", "CIT-8E", "yearly", 3, 31,
     {"cond_income_tax": ["cit_estonian"], "description": VERIFY}),
    ("fs_prepare", "Sprawozdanie finansowe — sporządzenie", "SF sporządz.", "yearly", 3, 31,
     {"cond_bookkeeping": ["full"]}),
    ("fs_approve", "Sprawozdanie finansowe — zatwierdzenie", "SF zatw.", "yearly", 6, 31,
     {"cond_bookkeeping": ["full"]}),
    ("fs_file", "Sprawozdanie finansowe — złożenie do KRS / Szefa KAS", "SF złożenie", "yearly", 7, 15,
     {"cond_bookkeeping": ["full"],
      "description": "15 dni od zatwierdzenia — liczone od najpóźniejszego terminu zatwierdzenia. "
                     "Przy wcześniejszym zatwierdzeniu popraw datę w terminie."}),
    ("kpir_close", "Zamknięcie roku w KPiR / spis z natury", "Spis z natury", "yearly", 0, 31,
     {"cond_bookkeeping": ["kpir"]}),
    ("opp_report", "Sprawozdanie merytoryczne i finansowe OPP — publikacja", "OPP", "yearly", 7, 15,
     {"cond_opp": True, "description": VERIFY}),
    ("ngo_reports", "Sprawozdania organizacji (fundacje / stowarzyszenia)", "Spr. NGO", "yearly", 6, 30,
     {"cond_legal_forms": ["foundation", "association"], "is_active": False,
      "description": "Termin do ustalenia per typ organizacji — uzupełnij regułę i włącz szablon."}),
    ("tax_review", "Przegląd formy opodatkowania i limitów", "Przegląd formy", "yearly", 0, 15,
     {"cond_legal_forms": ["jdg"], "description": "Termin wewnętrzny biura (15 grudnia) — do potwierdzenia."}),
]


def load(apps, schema_editor):
    ObligationTemplate = apps.get_model("obligations", "ObligationTemplate")
    for order, (code, name, short, cycle, months_after, day, extra) in enumerate(TEMPLATES, start=1):
        if ObligationTemplate.objects.filter(code=code).exists():
            continue
        ObligationTemplate.objects.create(
            code=code, name=name, short_name=short, cycle=cycle, months_after=months_after, due_day=day,
            sort_order=order * 10, **extra,
        )


class Migration(migrations.Migration):
    dependencies = [("obligations", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
