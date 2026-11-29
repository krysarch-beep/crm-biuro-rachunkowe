from django import forms
from django.utils import timezone

from clients.models import Client

from .models import Charge, ClientRate

DATE = forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})


def _style(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")


class AmountField(forms.DecimalField):
    """Kwota wpisana z przecinkiem i spacjami („1 234,56”)."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.replace("\xa0", "").replace(" ", "").replace("zł", "").replace(",", ".")
        return super().to_python(value)


class RateForm(forms.ModelForm):
    amount = AmountField(label="Stawka netto (zł)", max_digits=10, decimal_places=2, min_value=0)

    class Meta:
        model = ClientRate
        fields = ["amount", "valid_from", "note"]
        widgets = {"valid_from": DATE}
        help_texts = {"valid_from": "Stawka liczy się dla miesięcy, których 1. dzień przypada w tej dacie lub później."}

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.client = client
        self.fields["valid_from"].initial = timezone.localdate().replace(day=1)
        _style(self)

    def clean_valid_from(self):
        valid_from = self.cleaned_data["valid_from"]
        if self.client and self.client.rates.filter(valid_from=valid_from).exists():
            raise forms.ValidationError("Ten klient ma już stawkę od tej daty.")
        return valid_from


class ChargeForm(forms.ModelForm):
    """Pozycja jednorazowa albo edycja naliczenia."""

    amount = AmountField(label="Kwota netto (zł)", max_digits=10, decimal_places=2, min_value=0)

    class Meta:
        model = Charge
        fields = ["client", "period_year", "period_month", "description", "amount", "status", "invoice_number",
                  "invoice_date", "payment_due", "paid_on", "notes"]
        widgets = {"invoice_date": DATE, "payment_due": DATE, "paid_on": DATE}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["client"].queryset = Client.objects.exclude(status=Client.Status.ENDED) | \
            Client.objects.filter(pk=self.instance.client_id if self.instance.pk else None)
        self.fields["period_month"] = forms.TypedChoiceField(
            label="Miesiąc", coerce=int, choices=[(m, f"{m:02d}") for m in range(1, 13)], initial=today.month)
        self.fields["period_year"].initial = today.year
        if self.instance.pk:
            self.fields["client"].disabled = True
            if self.instance.kind == Charge.Kind.MONTHLY:
                self.fields["period_year"].disabled = True
                self.fields["period_month"].disabled = True
        else:
            for name in ["status", "invoice_number", "invoice_date", "payment_due", "paid_on"]:
                del self.fields[name]
        _style(self)

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get("status")
        if status in (Charge.Status.INVOICED, Charge.Status.PAID) and not cleaned.get("invoice_number"):
            self.add_error("invoice_number", "Podaj numer faktury.")
        if status == Charge.Status.PAID and not cleaned.get("paid_on"):
            cleaned["paid_on"] = timezone.localdate()
        return cleaned


class InvoiceForm(forms.Form):
    invoice_number = forms.CharField(label="Numer faktury", max_length=50)
    invoice_date = forms.DateField(label="Data faktury", widget=DATE)
    payment_due = forms.DateField(label="Termin płatności", widget=DATE, required=False,
                                  help_text="Puste = 14 dni od daty faktury.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["invoice_date"].initial = timezone.localdate()
        _style(self)
