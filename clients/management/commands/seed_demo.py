"""Dane demonstracyjne — WYŁĄCZNIE zmyślone osoby i firmy.

Uruchomienie:  python manage.py seed_demo
Polecenie można uruchomić wielokrotnie — nie tworzy duplikatów.
"""

import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Role, User
from clients.models import Client, ContactPerson, Note
from clients.validators import NIP_WEIGHTS

# Wspólne hasło kont demonstracyjnych (tylko do testów na komputerze deweloperskim).
DEMO_PASSWORD = "Demo-haslo-2026"

DEMO_USERS = [
    # login, imię, nazwisko, rola
    ("wlasciciel", "Barbara", "Szefowa", Role.OWNER),
    ("anowak", "Anna", "Testowa", Role.EMPLOYEE),
    ("bkowal", "Bartosz", "Próbny", Role.EMPLOYEE),
    ("cwisniewska", "Celina", "Przykładowa", Role.EMPLOYEE),
    ("dlis", "Dariusz", "Fikcyjny", Role.EMPLOYEE),
    ("ezajac", "Ewa", "Zmyślona", Role.EMPLOYEE),
]


def demo_nip(prefix: str) -> str:
    """Dopisuje cyfrę kontrolną do 9 cyfr; prefiks dobrany tak, by suma nie wynosiła 10."""
    checksum = sum(int(d) * w for d, w in zip(prefix, NIP_WEIGHTS)) % 11
    if checksum == 10:
        raise ValueError(f"Prefiks {prefix} nie daje poprawnego NIP")
    return prefix + str(checksum)


C = Client
# nazwa, skrót, prefiks NIP, forma, ewidencja, PIT/CIT, zaliczki, VAT, opiekun, zastępca, dodatki
DEMO_CLIENTS = [
    ("Piekarnia Pod Kłosem Jan Testowy", "Piekarnia Pod Kłosem", "999000001", C.LegalForm.JDG, C.Bookkeeping.KPIR,
     C.IncomeTax.PIT_SCALE, C.AdvancePayments.MONTHLY, C.Vat.MONTHLY, "anowak", "bkowal", {"zus_payment_day": 20}),
    ("Usługi Remontowe Adam Próbka", "Remonty Próbka", "999000002", C.LegalForm.JDG, C.Bookkeeping.LUMP_SUM,
     C.IncomeTax.LUMP_SUM, C.AdvancePayments.MONTHLY, C.Vat.QUARTERLY, "anowak", "cwisniewska", {"zus_payment_day": 20}),
    ("Gabinet Fizjoterapii Ola Fikcja", "Fizjo Fikcja", "999000003", C.LegalForm.JDG, C.Bookkeeping.LUMP_SUM,
     C.IncomeTax.LUMP_SUM, C.AdvancePayments.QUARTERLY, C.Vat.EXEMPT, "bkowal", "anowak", {"zus_payment_day": 20}),
    ("Programista Tomasz Wymyślony", "IT Wymyślony", "999000004", C.LegalForm.JDG, C.Bookkeeping.LUMP_SUM,
     C.IncomeTax.LUMP_SUM, C.AdvancePayments.MONTHLY, C.Vat.MONTHLY, "bkowal", "dlis",
     {"zus_payment_day": 20, "vat_eu": True}),
    ("Sklep Internetowy Zielony Listek Marta Nibyła", "Zielony Listek", "999000015", C.LegalForm.JDG,
     C.Bookkeeping.KPIR, C.IncomeTax.PIT_LINEAR, C.AdvancePayments.MONTHLY, C.Vat.MONTHLY, "cwisniewska", "ezajac",
     {"zus_payment_day": 20, "oss": True}),
    ("Transport Ciężki Spółka z o.o.", "Transport Ciężki", "999000006", C.LegalForm.LLC, C.Bookkeeping.FULL,
     C.IncomeTax.CIT, C.AdvancePayments.MONTHLY, C.Vat.MONTHLY, "cwisniewska", "dlis",
     {"zus_payment_day": 15, "vat_eu": True, "krs": "0000999001"}),
    ("Nowe Technologie Testowe Spółka z o.o.", "NTT", "999000007", C.LegalForm.LLC, C.Bookkeeping.FULL,
     C.IncomeTax.CIT_ESTONIAN, C.AdvancePayments.NONE, C.Vat.MONTHLY, "dlis", "ezajac",
     {"zus_payment_day": 15, "krs": "0000999002"}),
    ("Hurtownia Owoców Sad Spółka z o.o.", "Hurtownia Sad", "999000008", C.LegalForm.LLC, C.Bookkeeping.FULL,
     C.IncomeTax.CIT, C.AdvancePayments.QUARTERLY, C.Vat.MONTHLY, "dlis", "anowak",
     {"zus_payment_day": 15, "fiscal_year_end_month": 6, "krs": "0000999003", "ioss": True}),
    ("Fundacja Pomocy Zwierzętom Łapa", "Fundacja Łapa", "999000009", C.LegalForm.FOUNDATION, C.Bookkeeping.FULL,
     C.IncomeTax.CIT, C.AdvancePayments.NONE, C.Vat.EXEMPT, "ezajac", "cwisniewska",
     {"is_opp": True, "krs": "0000999004"}),
    ("Stowarzyszenie Miłośników Gór Szczyt", "Stow. Szczyt", "999000010", C.LegalForm.ASSOCIATION,
     C.Bookkeeping.FULL, C.IncomeTax.CIT, C.AdvancePayments.NONE, C.Vat.EXEMPT, "ezajac", "bkowal",
     {"krs": "0000999005"}),
    ("Kwiaciarnia Róża Halina Zmyślona", "Kwiaciarnia Róża", "999000013", C.LegalForm.JDG, C.Bookkeeping.KPIR,
     C.IncomeTax.PIT_SCALE, C.AdvancePayments.MONTHLY, C.Vat.EXEMPT, "anowak", "ezajac",
     {"zus_payment_day": 20, "status": C.Status.SUSPENDED}),
    ("Biuro Projektowe Linia Spółka Jawna", "BP Linia", "999000012", C.LegalForm.OTHER_COMPANY, C.Bookkeeping.FULL,
     C.IncomeTax.PIT_LINEAR, C.AdvancePayments.MONTHLY, C.Vat.MONTHLY, "wlasciciel", "cwisniewska",
     {"zus_payment_day": 20, "krs": "0000999006"}),
]


class Command(BaseCommand):
    help = "Tworzy zmyślonych użytkowników i klientów do testów (bez duplikatów)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true",
                            help="Uruchom mimo wyłączonego trybu deweloperskiego (CRM_DEBUG=0).")

    @transaction.atomic
    def handle(self, *args, force=False, **options):
        if not settings.DEBUG and not force:
            raise CommandError("To polecenie służy tylko do testów (CRM_DEBUG=1). Na serwerze biura go nie uruchamiaj.")

        users = {}
        for username, first, last, role in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username, defaults={"first_name": first, "last_name": last, "role": role},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[username] = user

        created_clients = 0
        for idx, (name, short, prefix, form, books, tax, adv, vat, owner, deputy, extra) in enumerate(DEMO_CLIENTS):
            client, created = Client.objects.get_or_create(
                nip=demo_nip(prefix),
                defaults={
                    "name": name, "short_name": short, "legal_form": form, "bookkeeping": books,
                    "income_tax": tax, "advance_payments": adv, "vat": vat,
                    "primary_owner": users[owner], "deputy": users[deputy],
                    "street": f"ul. Przykładowa {idx + 1}", "postal_code": "00-950", "city": "Testowo",
                    "cooperation_start": datetime.date(2020 + idx % 6, 1 + idx % 12, 1),
                    "documents_due_day": 10 if idx % 2 else 7,
                    **extra,
                },
            )
            if created:
                created_clients += 1
                ContactPerson.objects.create(
                    client=client, full_name=f"Kontakt Testowy {idx + 1}", role="właściciel",
                    phone=f"500 000 {idx + 1:03d}", email=f"kontakt{idx + 1}@example.com",
                )
                Note.objects.create(client=client, author=users[owner],
                                    text="Klient demonstracyjny — dane zmyślone.")

        # Obowiązki wg profilu (tak, jakby pracownik zatwierdził propozycję) + terminy.
        from obligations.services import add_obligations, generate_deadlines, review_obligations

        for client in Client.objects.filter(nip__in=[demo_nip(c[2]) for c in DEMO_CLIENTS]):
            if not client.obligations.exists():
                add_obligations(client, review_obligations(client).to_add, client.primary_owner)
        generate_deadlines()

        # Dokumenty: domyślna lista kontrolna + karty za 2 ostatnie okresy z różnym stanem.
        from django.utils import timezone

        from documents.models import MonthlyRecord, MonthlyRecordItem
        from documents.services import collection_period, create_record, load_default_items, recompute_status
        from obligations.calendar import add_months

        today = timezone.localdate()
        current = collection_period(today)
        previous = add_months(*current, -1)
        demo_clients = Client.objects.filter(nip__in=[demo_nip(c[2]) for c in DEMO_CLIENTS], status=Client.Status.ACTIVE)
        for idx, client in enumerate(demo_clients.order_by("nip")):
            if client.document_items.exists():
                continue
            load_default_items(client, client.primary_owner)
            old = create_record(client, *previous)
            old.items.update(status=MonthlyRecordItem.Status.DELIVERED, delivered_on=today.replace(day=1))
            recompute_status(old)
            old.booking_status = MonthlyRecord.BookingStatus.CLOSED
            old.save()
            record = create_record(client, *current)
            items = list(record.items.all())
            delivered = items if idx % 3 == 0 else items[:1] if idx % 3 == 1 else []
            for item in delivered:
                item.status, item.delivered_on = MonthlyRecordItem.Status.DELIVERED, today
                item.save()
            recompute_status(record)

        # Zespół: przykładowa nieobecność i zadania ad hoc (tylko przy pierwszym uruchomieniu).
        from accounts.models import Absence
        from tasks.models import Task

        if not Absence.objects.exists() and not Task.objects.exists():
            Absence.objects.create(user=users["bkowal"], start=today, end=today + datetime.timedelta(days=4),
                                   note="urlop (demo)", created_by=users["wlasciciel"])
            by_short = {c.short_name: c for c in Client.objects.all()}
            Task.objects.create(title="Odpowiedzieć na wezwanie US", due_date=today + datetime.timedelta(days=3),
                                assigned_to=users["anowak"], client=by_short.get("Piekarnia Pod Kłosem"),
                                created_by=users["wlasciciel"])
            Task.objects.create(title="Estoński CIT — podatek od wypłaconej dywidendy",
                                due_date=today + datetime.timedelta(days=5), assigned_to=users["dlis"],
                                client=by_short.get("NTT"), created_by=users["dlis"],
                                description="Termin: 20. dnia miesiąca po wypłacie — sprawdzić datę wypłaty.")
            Task.objects.create(title="Zmiana formy opodatkowania — złożyć oświadczenie",
                                due_date=today - datetime.timedelta(days=1), assigned_to=users["bkowal"],
                                client=by_short.get("Fizjo Fikcja"), created_by=users["bkowal"])

        # Umowy i pełnomocnictwa: część wygasa wkrótce, części brakuje (tylko przy pierwszym uruchomieniu).
        from contracts.models import Contract, PowerOfAttorney

        if not Contract.objects.exists():
            for idx, client in enumerate(Client.objects.filter(nip__in=[demo_nip(c[2]) for c in DEMO_CLIENTS]).order_by("nip")):
                if idx == 3:
                    continue  # klient bez umowy — pojawi się w „Brakach”
                Contract.objects.create(
                    client=client, signed_on=client.cooperation_start or datetime.date(2022, 1, 1),
                    valid_to=today + datetime.timedelta(days=25) if idx == 1 else None, notice_period="3 miesiące",
                )
                if idx != 5:  # klient bez UPL-1
                    PowerOfAttorney.objects.create(
                        client=client, kind=PowerOfAttorney.Kind.UPL1, proxy=client.primary_owner,
                        filed_on=datetime.date(2023, 1, 15),
                        valid_until=today + datetime.timedelta(days=50) if idx == 2 else None,
                    )
                PowerOfAttorney.objects.create(
                    client=client, kind=PowerOfAttorney.Kind.ZUS_PEL, proxy=client.deputy,
                    filed_on=datetime.date(2023, 2, 1),
                )

        # Rozliczenia: stawki i naliczenia za 3 ostatnie miesiące w różnych stanach (tylko przy pierwszym uruchomieniu).
        from decimal import Decimal

        from billing.models import Charge, ClientRate
        from billing.services import create_monthly_charges, mark_invoiced, mark_paid

        if not ClientRate.objects.exists():
            owner_user = users["wlasciciel"]
            demo = list(Client.objects.filter(nip__in=[demo_nip(c[2]) for c in DEMO_CLIENTS]).order_by("nip"))
            for idx, client in enumerate(demo):
                if idx == 4:
                    continue  # klient bez stawki — ostrzeżenie na liście naliczeń
                ClientRate.objects.create(client=client, amount=Decimal(400 + 150 * (idx % 6)), valid_from=datetime.date(2025, 1, 1))
            months = [add_months(today.year, today.month, -i) for i in (2, 1, 0)]
            for year, month in months:
                create_monthly_charges(year, month, owner_user)
            for n, charge in enumerate(Charge.objects.order_by("period_year", "period_month", "client__nip")):
                year, month = charge.period_year, charge.period_month
                if (year, month) == months[0] or ((year, month) == months[1] and n % 3):
                    invoice_day = datetime.date(*add_months(year, month, 1), 3)
                    mark_invoiced(charge, owner_user, f"FV/{month:02d}/{year}/{n + 1}", invoice_day)
                    if (year, month) == months[0] and n % 4 == 0:
                        continue  # nieopłacona po terminie
                    if (year, month) == months[0]:
                        mark_paid(charge, owner_user, invoice_day + datetime.timedelta(days=10))
            Charge.objects.create(client=demo[0], period_year=today.year, period_month=today.month,
                                  kind=Charge.Kind.ONE_TIME, description="Sporządzenie wniosku o dotację",
                                  amount=Decimal("350.00"), created_by=owner_user)

        self.stdout.write(self.style.SUCCESS(
            f"Gotowe. Użytkowników demo: {len(users)}, nowych klientów: {created_clients}. "
            f"Hasło kont demo jest zapisane w pliku clients/management/commands/seed_demo.py."
        ))
