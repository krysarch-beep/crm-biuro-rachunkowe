from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from .validators import validate_krs, validate_nip, validate_postal_code, validate_regon


class ClientQuerySet(models.QuerySet):
    def visible_to(self, user):
        """Klienci, których użytkownik może zobaczyć.

        Właściciel — wszyscy; pracownik — tylko ci, u których jest opiekunem lub zastępcą.
        KAŻDE zapytanie o klientów w widokach musi przechodzić przez tę metodę.
        """
        if not user.is_authenticated or not user.is_active:
            return self.none()
        if user.is_owner:
            return self.all()
        return self.filter(Q(primary_owner=user) | Q(deputy=user))


class Client(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "aktywny"
        SUSPENDED = "suspended", "zawieszony"
        ENDED = "ended", "zakończona współpraca"

    class LegalForm(models.TextChoices):
        JDG = "jdg", "JDG"
        LLC = "llc", "spółka z o.o."
        OTHER_COMPANY = "other_company", "inna spółka"
        FOUNDATION = "foundation", "fundacja"
        ASSOCIATION = "association", "stowarzyszenie"
        OTHER = "other", "inne"

    class Bookkeeping(models.TextChoices):
        KPIR = "kpir", "KPiR"
        LUMP_SUM = "lump_sum", "ryczałt ewidencjonowany"
        FULL = "full", "pełne księgi"

    class IncomeTax(models.TextChoices):
        PIT_SCALE = "pit_scale", "PIT skala"
        PIT_LINEAR = "pit_linear", "PIT liniowy"
        LUMP_SUM = "lump_sum", "ryczałt"
        CIT = "cit", "CIT"
        CIT_ESTONIAN = "cit_estonian", "CIT estoński"
        EXEMPT = "exempt", "zwolniony"

    class AdvancePayments(models.TextChoices):
        MONTHLY = "monthly", "miesięczne"
        QUARTERLY = "quarterly", "kwartalne"
        SIMPLIFIED = "simplified", "uproszczone"
        NONE = "none", "brak"

    class Vat(models.TextChoices):
        MONTHLY = "monthly", "czynny miesięczny (JPK_V7M)"
        QUARTERLY = "quarterly", "czynny kwartalny (JPK_V7K)"
        EXEMPT = "exempt", "zwolniony"

    class ZusPaymentDay(models.IntegerChoices):
        DAY_15 = 15, "15. dnia miesiąca"
        DAY_20 = 20, "20. dnia miesiąca"

    class DocumentsChannel(models.TextChoices):
        EMAIL = "email", "e-mail / skany"
        KSEF = "ksef", "KSeF"
        BOTH = "both", "oba"

    # --- Identyfikacja ---
    name = models.CharField("nazwa pełna", max_length=300)
    short_name = models.CharField("nazwa skrócona", max_length=100, blank=True)
    nip = models.CharField("NIP", max_length=10, unique=True, validators=[validate_nip],
                           error_messages={"unique": "Klient o tym NIP już jest w systemie."})
    regon = models.CharField("REGON", max_length=14, blank=True, validators=[validate_regon])
    krs = models.CharField("KRS", max_length=10, blank=True, validators=[validate_krs])
    street = models.CharField("ulica i numer", max_length=200, blank=True)
    postal_code = models.CharField("kod pocztowy", max_length=6, blank=True, validators=[validate_postal_code])
    city = models.CharField("miejscowość", max_length=100, blank=True)
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.ACTIVE)
    cooperation_start = models.DateField("początek współpracy", null=True, blank=True)

    # --- Profil podatkowy ---
    legal_form = models.CharField("forma prawna", max_length=20, choices=LegalForm.choices)
    bookkeeping = models.CharField("ewidencja", max_length=20, choices=Bookkeeping.choices)
    income_tax = models.CharField("podatek dochodowy", max_length=20, choices=IncomeTax.choices)
    advance_payments = models.CharField("zaliczki", max_length=20, choices=AdvancePayments.choices)
    vat = models.CharField("VAT", max_length=20, choices=Vat.choices)
    vat_eu = models.BooleanField("VAT-UE", default=False)
    oss = models.BooleanField("OSS", default=False)
    ioss = models.BooleanField("IOSS", default=False)
    zus_payment_day = models.PositiveSmallIntegerField(
        "termin płatności ZUS", choices=ZusPaymentDay.choices, null=True, blank=True,
        help_text="Puste = nie dotyczy.",
    )
    fiscal_year_end_month = models.PositiveSmallIntegerField(
        "miesiąc końca roku obrotowego", default=12,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text="12 = rok kalendarzowy.",
    )
    is_opp = models.BooleanField("status OPP", default=False, help_text="Dotyczy fundacji i stowarzyszeń.")
    ngo_business_activity = models.BooleanField(
        "działalność gospodarcza (NGO)", default=False, help_text="Dotyczy fundacji i stowarzyszeń.",
    )

    # --- Obsługa ---
    primary_owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="opiekun", on_delete=models.PROTECT,
        related_name="clients_as_owner",
    )
    deputy = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="zastępca", on_delete=models.PROTECT,
        related_name="clients_as_deputy",
    )
    documents_channel = models.CharField(
        "kanał dostarczania dokumentów", max_length=10, choices=DocumentsChannel.choices,
        default=DocumentsChannel.EMAIL,
    )
    documents_due_day = models.PositiveSmallIntegerField(
        "dzień dostarczenia dokumentów", null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
        help_text="Umówiony dzień miesiąca, np. 10 = do 10. dnia.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ClientQuerySet.as_manager()

    class Meta:
        verbose_name = "klient"
        verbose_name_plural = "klienci"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(primary_owner=models.F("deputy")),
                name="client_deputy_differs_from_owner",
                violation_error_message="Zastępca musi być inną osobą niż opiekun.",
            ),
        ]

    def __str__(self):
        return self.short_name or self.name

    def get_absolute_url(self):
        return reverse("clients:detail", args=[self.pk])

    @property
    def is_ngo(self) -> bool:
        return self.legal_form in {self.LegalForm.FOUNDATION, self.LegalForm.ASSOCIATION}

    def clean(self):
        from django.core.exceptions import ValidationError

        from .validators import normalize_digits

        self.nip = normalize_digits(self.nip)
        self.regon = normalize_digits(self.regon)
        self.krs = normalize_digits(self.krs)
        if self.primary_owner_id and self.deputy_id and self.primary_owner_id == self.deputy_id:
            raise ValidationError({"deputy": "Zastępca musi być inną osobą niż opiekun."})


class ContactPerson(models.Model):
    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="contacts")
    full_name = models.CharField("imię i nazwisko", max_length=200)
    role = models.CharField("rola", max_length=100, blank=True, help_text="np. właściciel, księgowa, prezes")
    phone = models.CharField("telefon", max_length=50, blank=True)
    email = models.EmailField("e-mail", blank=True)
    is_active = models.BooleanField("aktualny", default=True)

    class Meta:
        verbose_name = "osoba kontaktowa"
        verbose_name_plural = "osoby kontaktowe"
        ordering = ["-is_active", "full_name"]

    def __str__(self):
        return self.full_name


class Note(models.Model):
    client = models.ForeignKey(Client, verbose_name="klient", on_delete=models.PROTECT, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="autor", on_delete=models.PROTECT)
    created_at = models.DateTimeField("data", auto_now_add=True)
    text = models.TextField("treść")

    class Meta:
        verbose_name = "notatka"
        verbose_name_plural = "notatki"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.text[:60]
