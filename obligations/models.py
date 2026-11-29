from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from clients.models import Client


class DayOff(models.Model):
    """Dodatkowy dzień wolny dodany ręcznie przez właściciela (święta ustawowe są wbudowane)."""

    date = models.DateField("data", unique=True)
    name = models.CharField("opis", max_length=100)

    class Meta:
        verbose_name = "dzień wolny"
        verbose_name_plural = "dni wolne"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date:%d.%m.%Y} — {self.name}"


class Cycle(models.TextChoices):
    MONTHLY = "monthly", "miesięczny"
    QUARTERLY = "quarterly", "kwartalny"
    YEARLY = "yearly", "roczny"


class ObligationTemplate(models.Model):
    """Szablon obowiązku: jak wyliczać termin i których klientów dotyczy."""

    code = models.SlugField("kod", max_length=40, unique=True)
    name = models.CharField("nazwa", max_length=150)
    short_name = models.CharField("skrót (nagłówek tabeli)", max_length=20)
    description = models.TextField("uwagi", blank=True)
    cycle = models.CharField("cykl", max_length=10, choices=Cycle.choices)
    months_after = models.PositiveSmallIntegerField(
        "miesięcy po końcu okresu", validators=[MaxValueValidator(24)],
        help_text="0 = w miesiącu, w którym kończy się okres; 1 = w następnym miesiącu itd.",
    )
    due_day = models.PositiveSmallIntegerField(
        "dzień miesiąca", validators=[MinValueValidator(1), MaxValueValidator(31)],
        help_text="31 = ostatni dzień miesiąca (dla krótszych miesięcy termin wypada w ostatnim dniu).",
    )
    last_period_months_after = models.PositiveSmallIntegerField(
        "ostatni okres roku: miesięcy po końcu okresu", null=True, blank=True, validators=[MaxValueValidator(24)],
        help_text="Wypełnij tylko, gdy ostatni okres roku ma inny termin (np. ryczałt za grudzień — do końca lutego).",
    )
    last_period_due_day = models.PositiveSmallIntegerField(
        "ostatni okres roku: dzień miesiąca", null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
    )
    shift_to_working_day = models.BooleanField(
        "przesuwać na najbliższy dzień roboczy", default=True,
        help_text="Gdy termin wypada w sobotę, niedzielę lub dzień wolny.",
    )

    # Warunki przypisania: pusta lista = dowolna wartość.
    cond_legal_forms = models.JSONField("forma prawna", default=list, blank=True)
    cond_bookkeeping = models.JSONField("ewidencja", default=list, blank=True)
    cond_income_tax = models.JSONField("podatek dochodowy", default=list, blank=True)
    cond_advance_payments = models.JSONField("zaliczki", default=list, blank=True)
    cond_vat = models.JSONField("VAT", default=list, blank=True)
    cond_zus_days = models.JSONField("termin ZUS", default=list, blank=True)
    cond_vat_eu = models.BooleanField("tylko klienci z VAT-UE", default=False)
    cond_oss = models.BooleanField("tylko klienci z OSS", default=False)
    cond_ioss = models.BooleanField("tylko klienci z IOSS", default=False)
    cond_opp = models.BooleanField("tylko organizacje OPP", default=False)

    is_active = models.BooleanField("aktywny", default=True)
    sort_order = models.PositiveSmallIntegerField("kolejność", default=100)

    class Meta:
        verbose_name = "szablon obowiązku"
        verbose_name_plural = "szablony obowiązków"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def conditions_summary(self) -> list[str]:
        """Warunki przypisania w czytelnej postaci, np. ["VAT: czynny miesięczny (JPK_V7M)"]."""
        lists = [
            ("forma prawna", self.cond_legal_forms, Client.LegalForm),
            ("ewidencja", self.cond_bookkeeping, Client.Bookkeeping),
            ("podatek", self.cond_income_tax, Client.IncomeTax),
            ("zaliczki", self.cond_advance_payments, Client.AdvancePayments),
            ("VAT", self.cond_vat, Client.Vat),
            ("ZUS", self.cond_zus_days, Client.ZusPaymentDay),
        ]
        lines = []
        for label, values, choices in lists:
            if values:
                names = dict(choices.choices)
                lines.append(f"{label}: " + ", ".join(str(names.get(v, v)) for v in values))
        flags = [("VAT-UE", self.cond_vat_eu), ("OSS", self.cond_oss), ("IOSS", self.cond_ioss),
                 ("status OPP", self.cond_opp)]
        lines += [f"tylko {name}" for name, required in flags if required]
        return lines

    @property
    def rule_label(self) -> str:
        day = "ostatniego dnia" if self.due_day == 31 else f"{self.due_day}. dnia"
        if self.months_after == 0:
            when = "miesiąca, w którym kończy się okres"
        elif self.months_after == 1:
            when = "następnego miesiąca po okresie"
        else:
            when = f"{self.months_after}. miesiąca po okresie"
        return f"{day} {when}"


class ClientObligation(models.Model):
    """Przypisanie szablonu do klienta (zatwierdzone przez pracownika lub właściciela)."""

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="obligations")
    template = models.ForeignKey(ObligationTemplate, verbose_name="obowiązek", on_delete=models.PROTECT,
                                 related_name="client_obligations")
    is_active = models.BooleanField("aktywny", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "obowiązek klienta"
        verbose_name_plural = "obowiązki klienta"
        ordering = ["template__sort_order", "template__name"]
        constraints = [models.UniqueConstraint(fields=["client", "template"], name="unique_client_obligation")]

    def __str__(self):
        return f"{self.template} — {self.client}"


class DeadlineQuerySet(models.QuerySet):
    def visible_to(self, user):
        return self.filter(client__in=Client.objects.visible_to(user))

    def open(self):
        return self.filter(status__in=Deadline.OPEN_STATUSES)

    def assigned_to(self, user):
        """Terminy, za które odpowiada użytkownik (wprost albo jako opiekun klienta)."""
        return self.filter(Q(responsible=user) | Q(responsible__isnull=True, client__primary_owner=user))


class Deadline(models.Model):
    """Termin: konkretne wystąpienie obowiązku za okres, np. „JPK_V7M za 10/2026 — do 25.11.2026”."""

    class Status(models.TextChoices):
        TODO = "todo", "do zrobienia"
        IN_PROGRESS = "in_progress", "w toku"
        WAITING = "waiting", "czeka na klienta"
        DONE = "done", "zrobione"
        NOT_APPLICABLE = "na", "nie dotyczy"

    OPEN_STATUSES = (Status.TODO, Status.IN_PROGRESS, Status.WAITING)

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="deadlines")
    obligation = models.ForeignKey(ClientObligation, verbose_name="obowiązek", on_delete=models.PROTECT,
                                   related_name="deadlines")
    # Okres rozliczeniowy: rok + miesiąc albo kwartał (0 = nie dotyczy). Dla okresu rocznego —
    # rok, w którym kończy się rok obrotowy klienta.
    period_year = models.PositiveSmallIntegerField("rok okresu")
    period_month = models.PositiveSmallIntegerField("miesiąc okresu", default=0)
    period_quarter = models.PositiveSmallIntegerField("kwartał okresu", default=0)
    due_date = models.DateField("termin", db_index=True)
    rule_due_date = models.DateField("termin wg reguły (przed przesunięciem)")
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="osoba odpowiedzialna", null=True, blank=True,
        on_delete=models.PROTECT, related_name="deadlines", help_text="Puste = opiekun klienta.",
    )
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.TODO, db_index=True)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="wykonał(a)", null=True, blank=True,
                                on_delete=models.PROTECT, related_name="+")
    done_at = models.DateTimeField("wykonano", null=True, blank=True)
    comment = models.TextField("komentarz", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = DeadlineQuerySet.as_manager()

    class Meta:
        verbose_name = "termin"
        verbose_name_plural = "terminy"
        ordering = ["due_date", "client__name"]
        constraints = [
            models.UniqueConstraint(fields=["obligation", "period_year", "period_month", "period_quarter"],
                                    name="unique_deadline_per_period"),
        ]

    def __str__(self):
        return f"{self.obligation.template.short_name} za {self.period_label} — {self.client}"

    @property
    def period_label(self) -> str:
        if self.period_month:
            return f"{self.period_month:02d}/{self.period_year}"
        if self.period_quarter:
            return f"{'I II III IV'.split()[self.period_quarter - 1]} kw. {self.period_year}"
        return f"rok {self.period_year}"

    @property
    def status_choices(self):
        """Dla szablonów (klasa Status jest „wywoływalna”, więc szablon nie odczyta jej wprost)."""
        return self.Status.choices

    @property
    def is_open(self) -> bool:
        return self.status in self.OPEN_STATUSES

    @property
    def effective_responsible(self):
        return self.responsible or self.client.primary_owner

    def is_overdue(self, today) -> bool:
        return self.is_open and self.due_date < today


class GenerationRun(models.Model):
    """Ślad automatycznego generowania terminów (raz dziennie)."""

    day = models.DateField("dzień", unique=True)
    ran_at = models.DateTimeField("uruchomiono", auto_now_add=True)
    created_count = models.PositiveIntegerField("utworzono terminów", default=0)

    class Meta:
        verbose_name = "generowanie terminów"
        verbose_name_plural = "generowanie terminów"
        ordering = ["-day"]
