from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from clients.models import Client


class ClientRate(models.Model):
    """Stawka ryczałtu miesięcznego netto. Historia: nowa stawka obowiązuje od wskazanej daty."""

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="rates")
    amount = models.DecimalField("stawka netto (zł)", max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.00"))])
    valid_from = models.DateField("obowiązuje od")
    note = models.CharField("uwagi", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "stawka ryczałtu"
        verbose_name_plural = "stawki ryczałtu"
        ordering = ["-valid_from", "-id"]
        constraints = [models.UniqueConstraint(fields=["client", "valid_from"], name="unique_rate_per_date")]

    def __str__(self):
        return f"{self.amount} zł od {self.valid_from:%d.%m.%Y}"


class Charge(models.Model):
    """Naliczenie: comiesięczny ryczałt albo pozycja jednorazowa (usługa dodatkowa)."""

    class Kind(models.TextChoices):
        MONTHLY = "monthly", "ryczałt miesięczny"
        ONE_TIME = "one_time", "jednorazowa"

    class Status(models.TextChoices):
        TO_INVOICE = "to_invoice", "do zafakturowania"
        INVOICED = "invoiced", "zafakturowano"
        PAID = "paid", "zapłacono"
        CANCELLED = "cancelled", "anulowane"

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="charges")
    period_year = models.PositiveSmallIntegerField("rok")
    period_month = models.PositiveSmallIntegerField("miesiąc")
    kind = models.CharField("rodzaj", max_length=10, choices=Kind.choices, default=Kind.MONTHLY)
    description = models.CharField("opis", max_length=200)
    amount = models.DecimalField("kwota netto (zł)", max_digits=10, decimal_places=2,
                                 validators=[MinValueValidator(Decimal("0.00"))])
    status = models.CharField("status", max_length=12, choices=Status.choices, default=Status.TO_INVOICE)
    invoice_number = models.CharField("numer faktury", max_length=50, blank=True)
    invoice_date = models.DateField("data faktury", null=True, blank=True)
    payment_due = models.DateField("termin płatności", null=True, blank=True)
    paid_on = models.DateField("data zapłaty", null=True, blank=True)
    notes = models.CharField("uwagi", max_length=300, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="utworzył(a)", null=True, blank=True,
                                   on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "naliczenie"
        verbose_name_plural = "naliczenia"
        ordering = ["-period_year", "-period_month", "client__name", "id"]
        constraints = [
            # Jeden ryczałt na klienta i miesiąc (pozycji jednorazowych może być dowolnie wiele).
            models.UniqueConstraint(fields=["client", "period_year", "period_month"], condition=Q(kind="monthly"),
                                    name="unique_monthly_charge"),
        ]

    def __str__(self):
        return f"{self.description} — {self.client} ({self.period_label})"

    @property
    def period_label(self) -> str:
        return f"{self.period_month:02d}/{self.period_year}"

    def is_overdue(self, today) -> bool:
        return self.status == self.Status.INVOICED and self.payment_due is not None and self.payment_due < today

    def display_status(self, today) -> str:
        return "po terminie" if self.is_overdue(today) else self.get_status_display()
