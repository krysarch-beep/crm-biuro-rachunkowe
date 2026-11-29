from django import forms

from accounts.models import User
from clients.models import Client

from .models import DayOff, Deadline, ObligationTemplate

CHECKBOXES = forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"})

CONDITION_FIELDS = {
    "cond_legal_forms": ("Forma prawna", Client.LegalForm.choices),
    "cond_bookkeeping": ("Ewidencja", Client.Bookkeeping.choices),
    "cond_income_tax": ("Podatek dochodowy", Client.IncomeTax.choices),
    "cond_advance_payments": ("Zaliczki", Client.AdvancePayments.choices),
    "cond_vat": ("VAT", Client.Vat.choices),
    "cond_zus_days": ("Termin ZUS", [("15", "15. dnia"), ("20", "20. dnia")]),
}


def _style(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.CheckboxSelectMultiple):
            continue
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault("class", "form-check-input")
        elif isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")


class ObligationTemplateForm(forms.ModelForm):
    class Meta:
        model = ObligationTemplate
        fields = [
            "name", "short_name", "code", "cycle", "months_after", "due_day",
            "last_period_months_after", "last_period_due_day", "shift_to_working_day",
            *CONDITION_FIELDS, "cond_vat_eu", "cond_oss", "cond_ioss", "cond_opp",
            "description", "sort_order", "is_active",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}
        help_texts = {"code": "Krótki identyfikator techniczny (małe litery, cyfry, podkreślenia)."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, (label, choices) in CONDITION_FIELDS.items():
            self.fields[name] = forms.MultipleChoiceField(
                label=label, choices=choices, required=False, widget=CHECKBOXES,
                help_text="Nic nie zaznaczone = dowolna wartość.",
            )
            self.initial[name] = [str(v) for v in (getattr(self.instance, name) or [])]
        if self.instance.pk:
            self.fields["code"].disabled = True
        _style(self)

    def clean_cond_zus_days(self):
        return [int(v) for v in self.cleaned_data["cond_zus_days"]]

    def clean(self):
        cleaned = super().clean()
        months, day = cleaned.get("last_period_months_after"), cleaned.get("last_period_due_day")
        if (months is None) != (day is None):
            self.add_error("last_period_due_day", "Wypełnij oba pola wyjątku dla ostatniego okresu albo żadne.")
        return cleaned


class DayOffForm(forms.ModelForm):
    class Meta:
        model = DayOff
        fields = ["date", "name"]
        widgets = {"date": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})}
        labels = {"name": "Opis (np. dzień wolny za święto w sobotę)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class DeadlineForm(forms.ModelForm):
    class Meta:
        model = Deadline
        fields = ["status", "due_date", "responsible", "comment"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 3}),
                   "due_date": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})}
        help_texts = {"due_date": "Zmieniaj tylko wyjątkowo (np. wcześniejsze zatwierdzenie sprawozdania)."}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is None or not user.is_owner:
            del self.fields["responsible"]  # przydział zmienia tylko właściciel
        else:
            self.fields["responsible"].queryset = User.objects.filter(is_active=True)
            self.fields["responsible"].empty_label = "opiekun klienta"
        _style(self)


class DeadlineFilterForm(forms.Form):
    STATUS_CHOICES = [("open", "niezamknięte"), ("", "wszystkie")] + list(Deadline.Status.choices)

    responsible = forms.ModelChoiceField(label="Odpowiedzialny", queryset=User.objects.all(), required=False,
                                         empty_label="każdy")
    client = forms.ModelChoiceField(label="Klient", queryset=Client.objects.none(), required=False,
                                    empty_label="każdy")
    template = forms.ModelChoiceField(label="Obowiązek", queryset=ObligationTemplate.objects.all(),
                                      required=False, empty_label="każdy")
    status = forms.ChoiceField(label="Status", choices=STATUS_CHOICES, required=False)
    date_from = forms.DateField(label="Termin od", required=False,
                                widget=forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}))
    date_to = forms.DateField(label="Termin do", required=False,
                              widget=forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = Client.objects.visible_to(user)
        _style(self)

    def filter(self, queryset):
        if not self.is_valid():
            return queryset.open()
        data = self.cleaned_data
        if data.get("responsible"):
            queryset = queryset.assigned_to(data["responsible"])
        if data.get("client"):
            queryset = queryset.filter(client=data["client"])
        if data.get("template"):
            queryset = queryset.filter(obligation__template=data["template"])
        status = data.get("status")
        if status == "open":
            queryset = queryset.open()
        elif status:
            queryset = queryset.filter(status=status)
        if data.get("date_from"):
            queryset = queryset.filter(due_date__gte=data["date_from"])
        if data.get("date_to"):
            queryset = queryset.filter(due_date__lte=data["date_to"])
        return queryset
