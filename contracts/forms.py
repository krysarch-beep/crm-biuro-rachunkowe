from django import forms

from accounts.models import User

from .models import Contract, ContractAnnex, PowerOfAttorney
from .services import validate_pdf

DATE = forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})


def _style(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs.setdefault("class", "form-check-input")
        elif isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")
        if isinstance(widget, forms.ClearableFileInput):
            widget.attrs["accept"] = "application/pdf,.pdf"


class ScanMixin:
    def clean_scan(self):
        scan = self.cleaned_data.get("scan")
        if scan and hasattr(scan, "content_type"):  # nowy plik (nie istniejący z bazy)
            validate_pdf(scan)
        return scan


class ContractForm(ScanMixin, forms.ModelForm):
    class Meta:
        model = Contract
        fields = ["kind", "signed_on", "valid_to", "notice_period", "terminated_on", "scan", "notes"]
        widgets = {"signed_on": DATE, "valid_to": DATE, "terminated_on": DATE,
                   "notes": forms.Textarea(attrs={"rows": 2}), "scan": forms.FileInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.scan:
            self.fields["scan"].help_text = "Jest już skan — wybierz plik tylko, aby go zastąpić (poprzedni zostaje w archiwum)."
        _style(self)

    def clean(self):
        cleaned = super().clean()
        signed, valid_to = cleaned.get("signed_on"), cleaned.get("valid_to")
        if signed and valid_to and valid_to < signed:
            self.add_error("valid_to", "Data końca nie może być wcześniejsza niż data zawarcia.")
        return cleaned


class AnnexForm(ScanMixin, forms.ModelForm):
    class Meta:
        model = ContractAnnex
        fields = ["signed_on", "description", "scan"]
        widgets = {"signed_on": DATE, "scan": forms.FileInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)


class PowerOfAttorneyForm(ScanMixin, forms.ModelForm):
    class Meta:
        model = PowerOfAttorney
        fields = ["kind", "description", "proxy", "filed_on", "valid_until", "revoked_on", "scan", "notes"]
        widgets = {"filed_on": DATE, "valid_until": DATE, "revoked_on": DATE,
                   "notes": forms.Textarea(attrs={"rows": 2}), "scan": forms.FileInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current = self.instance.proxy_id if self.instance.pk else None
        self.fields["proxy"].queryset = User.objects.filter(is_active=True) | User.objects.filter(pk=current)
        self.fields["proxy"].empty_label = "— nie dotyczy —"
        if self.instance.pk and self.instance.scan:
            self.fields["scan"].help_text = "Jest już skan — wybierz plik tylko, aby go zastąpić (poprzedni zostaje w archiwum)."
        _style(self)
