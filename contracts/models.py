import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from clients.models import Client


def scan_path(instance, filename):
    """Losowa nazwa pliku w podfolderze klienta — nazwa nie zdradza treści ani nazwiska."""
    return f"klient_{instance.client_id}/{uuid.uuid4().hex}.pdf"


def annex_scan_path(instance, filename):
    return f"klient_{instance.contract.client_id}/{uuid.uuid4().hex}.pdf"


class ContractQuerySet(models.QuerySet):
    def active_on(self, day):
        return self.filter(signed_on__lte=day).filter(Q(valid_to__isnull=True) | Q(valid_to__gte=day)).filter(
            Q(terminated_on__isnull=True) | Q(terminated_on__gt=day))


class Contract(models.Model):
    """Umowa z klientem. Nie usuwa się jej — zakończoną oznacza się datą rozwiązania."""

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="contracts")
    kind = models.CharField("rodzaj umowy", max_length=150, default="Umowa o świadczenie usług księgowych")
    signed_on = models.DateField("data zawarcia")
    valid_to = models.DateField("obowiązuje do", null=True, blank=True, help_text="Puste = na czas nieokreślony.")
    notice_period = models.CharField("okres wypowiedzenia", max_length=50, blank=True, help_text="np. 3 miesiące")
    terminated_on = models.DateField("rozwiązana z dniem", null=True, blank=True)
    scan = models.FileField("skan (PDF)", upload_to=scan_path, blank=True)
    notes = models.TextField("uwagi", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ContractQuerySet.as_manager()

    class Meta:
        verbose_name = "umowa"
        verbose_name_plural = "umowy"
        ordering = ["-signed_on", "-id"]

    def __str__(self):
        return f"{self.kind} z {self.signed_on:%d.%m.%Y}"

    def is_active(self, day) -> bool:
        return (self.signed_on <= day and (self.valid_to is None or self.valid_to >= day)
                and (self.terminated_on is None or self.terminated_on > day))

    @property
    def end_date(self):
        """Najbliższa data końca (rozwiązanie albo koniec okresu), jeśli jest."""
        dates = [d for d in (self.valid_to, self.terminated_on) if d]
        return min(dates) if dates else None


class ContractAnnex(models.Model):
    contract = models.ForeignKey(Contract, verbose_name="umowa", on_delete=models.PROTECT, related_name="annexes")
    signed_on = models.DateField("data aneksu")
    description = models.CharField("czego dotyczy", max_length=300)
    scan = models.FileField("skan (PDF)", upload_to=annex_scan_path, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "aneks"
        verbose_name_plural = "aneksy"
        ordering = ["signed_on", "id"]

    def __str__(self):
        return f"Aneks z {self.signed_on:%d.%m.%Y}: {self.description}"

    @property
    def client(self):
        return self.contract.client


class PowerOfAttorneyQuerySet(models.QuerySet):
    def active_on(self, day):
        return self.filter(Q(revoked_on__isnull=True) | Q(revoked_on__gt=day)).filter(
            Q(valid_until__isnull=True) | Q(valid_until__gte=day))


class PowerOfAttorney(models.Model):
    """Pełnomocnictwo lub uprawnienie (UPL-1, PPS-1, ZUS PEL, KSeF, podpis...)."""

    class Kind(models.TextChoices):
        UPL1 = "upl1", "UPL-1"
        PPS1 = "pps1", "PPS-1"
        PPO1 = "ppo1", "PPO-1"
        ZUS_PEL = "zus_pel", "ZUS PEL"
        KSEF_PERMISSION = "ksef_perm", "uprawnienia w KSeF"
        KSEF_CERT = "ksef_cert", "certyfikat KSeF"
        QUALIFIED_SIGNATURE = "signature", "podpis kwalifikowany klienta"
        OTHER = "other", "inne"

    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="powers_of_attorney")
    kind = models.CharField("rodzaj", max_length=15, choices=Kind.choices)
    description = models.CharField("opis", max_length=200, blank=True, help_text="np. zakres, numer certyfikatu")
    proxy = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="pełnomocnik (pracownik biura)", null=True,
                              blank=True, on_delete=models.PROTECT, related_name="powers_of_attorney")
    filed_on = models.DateField("data złożenia / nadania", null=True, blank=True)
    valid_until = models.DateField("ważne do", null=True, blank=True, help_text="Puste = bezterminowo.")
    revoked_on = models.DateField("odwołane z dniem", null=True, blank=True)
    scan = models.FileField("skan (PDF)", upload_to=scan_path, blank=True)
    notes = models.TextField("uwagi", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PowerOfAttorneyQuerySet.as_manager()

    class Meta:
        verbose_name = "pełnomocnictwo"
        verbose_name_plural = "pełnomocnictwa"
        ordering = ["kind", "-filed_on", "-id"]

    def __str__(self):
        return f"{self.get_kind_display()}{f' ({self.description})' if self.description else ''}"

    def status(self, day) -> str:
        if self.revoked_on and self.revoked_on <= day:
            return "odwołane"
        if self.valid_until and self.valid_until < day:
            return "wygasłe"
        return "aktywne"
