from django.conf import settings
from django.db import models

from clients.models import Client
from obligations.calendar import add_months, day_in_month


class DefaultDocumentItem(models.Model):
    """Domyślna pozycja listy kontrolnej (wg typu klienta) — konfiguruje właściciel."""

    name = models.CharField("nazwa dokumentu", max_length=150)
    cond_legal_forms = models.JSONField("forma prawna", default=list, blank=True)
    cond_bookkeeping = models.JSONField("ewidencja", default=list, blank=True)
    is_active = models.BooleanField("aktywna", default=True)
    sort_order = models.PositiveSmallIntegerField("kolejność", default=100)

    class Meta:
        verbose_name = "domyślna pozycja listy dokumentów"
        verbose_name_plural = "domyślne pozycje listy dokumentów"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    def applies_to(self, client: Client) -> bool:
        if self.cond_legal_forms and client.legal_form not in self.cond_legal_forms:
            return False
        return not (self.cond_bookkeeping and client.bookkeeping not in self.cond_bookkeeping)

    @property
    def conditions_summary(self) -> str:
        parts = []
        if self.cond_legal_forms:
            names = dict(Client.LegalForm.choices)
            parts.append("forma: " + ", ".join(names.get(v, v) for v in self.cond_legal_forms))
        if self.cond_bookkeeping:
            names = dict(Client.Bookkeeping.choices)
            parts.append("ewidencja: " + ", ".join(names.get(v, v) for v in self.cond_bookkeeping))
        return "; ".join(parts) or "wszyscy klienci"


class ClientDocumentItem(models.Model):
    """Pozycja listy kontrolnej konkretnego klienta (czego od niego oczekujemy co miesiąc)."""

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="document_items")
    name = models.CharField("nazwa dokumentu", max_length=150)
    is_active = models.BooleanField("aktywna", default=True)
    sort_order = models.PositiveSmallIntegerField("kolejność", default=100)

    class Meta:
        verbose_name = "pozycja listy dokumentów klienta"
        verbose_name_plural = "lista dokumentów klienta"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class MonthlyRecord(models.Model):
    """Karta miesiąca: dokumenty klienta za okres (rok + miesiąc) i stan księgowania."""

    class DocsStatus(models.TextChoices):
        MISSING = "missing", "brak"
        PARTIAL = "partial", "częściowe"
        COMPLETE = "complete", "komplet"

    class BookingStatus(models.TextChoices):
        NOT_STARTED = "not_started", "nie rozpoczęto"
        IN_PROGRESS = "in_progress", "w toku"
        BOOKED = "booked", "zaksięgowano"
        CLOSED = "closed", "zamknięto"

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="monthly_records")
    period_year = models.PositiveSmallIntegerField("rok")
    period_month = models.PositiveSmallIntegerField("miesiąc")
    docs_status = models.CharField("status dokumentów", max_length=10, choices=DocsStatus.choices,
                                   default=DocsStatus.MISSING)
    first_received_on = models.DateField("pierwsze dokumenty", null=True, blank=True)
    complete_on = models.DateField("komplet dokumentów", null=True, blank=True)
    ksef_downloaded = models.BooleanField("pobrano z KSeF", default=False)
    ksef_downloaded_on = models.DateField("data pobrania z KSeF", null=True, blank=True)
    booking_status = models.CharField("status księgowania", max_length=15, choices=BookingStatus.choices,
                                      default=BookingStatus.NOT_STARTED)
    comment = models.TextField("uwagi", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "karta miesiąca"
        verbose_name_plural = "karty miesiąca"
        ordering = ["-period_year", "-period_month", "client__name"]
        constraints = [models.UniqueConstraint(fields=["client", "period_year", "period_month"],
                                               name="unique_monthly_record")]

    def __str__(self):
        return f"Dokumenty za {self.period_label} — {self.client}"

    @property
    def period_label(self) -> str:
        return f"{self.period_month:02d}/{self.period_year}"

    @property
    def due_date(self):
        """Umówiony dzień dostarczenia: w miesiącu po okresie (None, gdy nie ustalono)."""
        if not self.client.documents_due_day:
            return None
        year, month = add_months(self.period_year, self.period_month, 1)
        return day_in_month(year, month, self.client.documents_due_day)

    def is_late(self, today) -> bool:
        due = self.due_date
        return self.docs_status != self.DocsStatus.COMPLETE and due is not None and today > due

    @property
    def uses_ksef(self) -> bool:
        return self.client.documents_channel in {Client.DocumentsChannel.KSEF, Client.DocumentsChannel.BOTH}


class MonthlyRecordItem(models.Model):
    class Status(models.TextChoices):
        MISSING = "missing", "brak"
        DELIVERED = "delivered", "dostarczono"
        NOT_APPLICABLE = "na", "nie dotyczy"

    record = models.ForeignKey(MonthlyRecord, verbose_name="karta miesiąca", on_delete=models.PROTECT,
                               related_name="items")
    client_item = models.ForeignKey(ClientDocumentItem, verbose_name="pozycja listy", null=True, blank=True,
                                    on_delete=models.PROTECT, related_name="record_items")
    name = models.CharField("dokument", max_length=150)
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.MISSING)
    delivered_on = models.DateField("dostarczono dnia", null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        verbose_name = "dokument w karcie miesiąca"
        verbose_name_plural = "dokumenty w karcie miesiąca"
        ordering = ["sort_order", "name"]
        constraints = [models.UniqueConstraint(fields=["record", "client_item"], name="unique_record_item")]

    def __str__(self):
        return f"{self.name} ({self.record.period_label}, {self.record.client})"

    @property
    def status_choices(self):
        return self.Status.choices


class Reminder(models.Model):
    """Monit: kiedy i kto przypomniał klientowi o dokumentach (wpis ręczny — system nic nie wysyła)."""

    class Channel(models.TextChoices):
        PHONE = "phone", "telefon"
        EMAIL = "email", "e-mail"
        OTHER = "other", "inny"

    record = models.ForeignKey(MonthlyRecord, verbose_name="karta miesiąca", on_delete=models.PROTECT,
                               related_name="reminders")
    date = models.DateField("data")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="kto", on_delete=models.PROTECT)
    channel = models.CharField("kanał", max_length=10, choices=Channel.choices, default=Channel.PHONE)
    note = models.CharField("notatka", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "monit"
        verbose_name_plural = "monity"
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"Monit {self.date:%d.%m.%Y} ({self.get_channel_display()}) — {self.record}"
