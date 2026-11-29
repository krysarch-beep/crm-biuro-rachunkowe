from django import forms

from accounts.models import User

from .models import Client, ContactPerson, Note
from .validators import normalize_digits

PROFILE_FIELDS = [
    "legal_form", "bookkeeping", "income_tax", "advance_payments", "vat",
    "vat_eu", "oss", "ioss", "zus_payment_day", "fiscal_year_end_month", "is_opp", "ngo_business_activity",
]
IDENTITY_FIELDS = [
    "name", "short_name", "nip", "regon", "krs", "street", "postal_code", "city", "status", "cooperation_start",
]
SERVICE_FIELDS = ["documents_channel", "documents_due_day"]
ASSIGNMENT_FIELDS = ["primary_owner", "deputy"]


class ActiveUserChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return str(obj)


class ClientForm(forms.ModelForm):
    """Pełny formularz klienta — dla właściciela (z przydziałem opiekuna i zastępcy)."""

    # Szersze pola niż w bazie, żeby przyjąć np. „PL 123-456-32-18” i oczyścić zapis.
    nip = forms.CharField(label="NIP", max_length=20)
    regon = forms.CharField(label="REGON", max_length=20, required=False)
    krs = forms.CharField(label="KRS", max_length=20, required=False)

    class Meta:
        model = Client
        fields = IDENTITY_FIELDS + PROFILE_FIELDS + ASSIGNMENT_FIELDS + SERVICE_FIELDS
        widgets = {"cooperation_start": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ASSIGNMENT_FIELDS:
            if name in self.fields:
                current = getattr(self.instance, f"{name}_id", None)
                self.fields[name].queryset = User.objects.filter(is_active=True) | User.objects.filter(pk=current)
        if "zus_payment_day" in self.fields:
            self.fields["zus_payment_day"].choices = [("", "nie dotyczy")] + list(Client.ZusPaymentDay.choices)
            self.fields["zus_payment_day"].help_text = ""
        if "fiscal_year_end_month" in self.fields:
            self.fields["fiscal_year_end_month"] = forms.TypedChoiceField(
                label="Miesiąc końca roku obrotowego", coerce=int,
                choices=[(m, f"{m:02d}" + (" (rok kalendarzowy)" if m == 12 else "")) for m in range(1, 13)],
                initial=12,
            )
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")

    def clean_nip(self):
        return normalize_digits(self.cleaned_data["nip"])

    def clean_regon(self):
        return normalize_digits(self.cleaned_data.get("regon"))

    def clean_krs(self):
        return normalize_digits(self.cleaned_data.get("krs"))

    def clean(self):
        cleaned = super().clean()
        owner, deputy = cleaned.get("primary_owner"), cleaned.get("deputy")
        if owner and deputy and owner == deputy:
            self.add_error("deputy", "Zastępca musi być inną osobą niż opiekun.")
        return cleaned


class ClientEmployeeForm(ClientForm):
    """Formularz dla pracownika — bez zmiany opiekuna i zastępcy (to robi tylko właściciel)."""

    class Meta(ClientForm.Meta):
        fields = IDENTITY_FIELDS + PROFILE_FIELDS + SERVICE_FIELDS


def client_form_class_for(user):
    return ClientForm if user.is_owner else ClientEmployeeForm


class ContactPersonForm(forms.ModelForm):
    class Meta:
        model = ContactPerson
        fields = ["full_name", "role", "phone", "email", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
            field.widget.attrs.setdefault("class", css)


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ["text"]
        widgets = {"text": forms.Textarea(attrs={"rows": 3, "class": "form-control",
                                                 "placeholder": "Ustalenia z klientem, nietypowe sytuacje…"})}
        labels = {"text": "Nowa notatka"}


class ClientFilterForm(forms.Form):
    STATUS_CHOICES = [("current", "aktywni i zawieszeni"), ("", "wszyscy")] + list(Client.Status.choices)

    q = forms.CharField(label="Szukaj", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "nazwa lub NIP", "class": "form-control",
                                                      "type": "search", "autofocus": True}))
    owner = forms.ModelChoiceField(label="Opiekun", queryset=User.objects.all(), required=False,
                                   empty_label="każdy", widget=forms.Select(attrs={"class": "form-select"}))
    legal_form = forms.ChoiceField(label="Forma prawna", required=False,
                                   choices=[("", "każda")] + list(Client.LegalForm.choices),
                                   widget=forms.Select(attrs={"class": "form-select"}))
    bookkeeping = forms.ChoiceField(label="Ewidencja", required=False,
                                    choices=[("", "każda")] + list(Client.Bookkeeping.choices),
                                    widget=forms.Select(attrs={"class": "form-select"}))
    status = forms.ChoiceField(label="Status", required=False, choices=STATUS_CHOICES, initial="current",
                               widget=forms.Select(attrs={"class": "form-select"}))

    def filter(self, queryset):
        from django.db.models import Q

        if not self.is_valid():
            return queryset.exclude(status=Client.Status.ENDED)
        data = self.cleaned_data
        if q := data.get("q", "").strip():
            digits = normalize_digits(q)
            if digits.isdigit():
                queryset = queryset.filter(nip__contains=digits)
            elif q.isascii():
                queryset = queryset.filter(Q(name__icontains=q) | Q(short_name__icontains=q))
            else:
                # SQLite nie porównuje polskich liter bez względu na wielkość (Ł/ł) —
                # przy ~100 klientach filtrujemy w Pythonie.
                needle = q.casefold()
                ids = [c.pk for c in queryset if needle in f"{c.name} {c.short_name}".casefold()]
                queryset = queryset.filter(pk__in=ids)
        if owner := data.get("owner"):
            queryset = queryset.filter(Q(primary_owner=owner) | Q(deputy=owner))
        if data.get("legal_form"):
            queryset = queryset.filter(legal_form=data["legal_form"])
        if data.get("bookkeeping"):
            queryset = queryset.filter(bookkeeping=data["bookkeeping"])
        status = data.get("status")
        if status == "current" or (status is None):
            queryset = queryset.exclude(status=Client.Status.ENDED)
        elif status:
            queryset = queryset.filter(status=status)
        return queryset
