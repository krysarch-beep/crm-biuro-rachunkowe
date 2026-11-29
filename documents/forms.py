from django import forms
from django.utils import timezone

from clients.models import Client

from .models import DefaultDocumentItem, MonthlyRecord, Reminder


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


class MonthlyRecordForm(forms.ModelForm):
    class Meta:
        model = MonthlyRecord
        fields = ["docs_status", "first_received_on", "complete_on", "ksef_downloaded", "ksef_downloaded_on",
                  "booking_status", "comment"]
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 2}),
            "first_received_on": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}),
            "complete_on": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}),
            "ksef_downloaded_on": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        record = self.instance
        if record.pk and record.items.exists():
            # Status wynika z listy kontrolnej — zmienia się przez odhaczanie dokumentów.
            self.fields["docs_status"].disabled = True
            self.fields["docs_status"].help_text = "Wynika z listy dokumentów poniżej."
        if not record.uses_ksef:
            del self.fields["ksef_downloaded"]
            del self.fields["ksef_downloaded_on"]
        _style(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("ksef_downloaded") and not cleaned.get("ksef_downloaded_on"):
            cleaned["ksef_downloaded_on"] = timezone.localdate()
        return cleaned


class ReminderForm(forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ["date", "channel", "note"]
        widgets = {"date": forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"}),
                   "note": forms.TextInput(attrs={"placeholder": "np. obiecał wysłać do piątku"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].initial = timezone.localdate()
        _style(self)


class ClientItemForm(forms.Form):
    name = forms.CharField(label="Nowa pozycja", max_length=150,
                           widget=forms.TextInput(attrs={"class": "form-control form-control-sm",
                                                         "placeholder": "np. wyciąg z drugiego rachunku"}))


class DefaultDocumentItemForm(forms.ModelForm):
    class Meta:
        model = DefaultDocumentItem
        fields = ["name", "cond_legal_forms", "cond_bookkeeping", "sort_order", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, label, choices in [("cond_legal_forms", "Forma prawna", Client.LegalForm.choices),
                                     ("cond_bookkeeping", "Ewidencja", Client.Bookkeeping.choices)]:
            self.fields[name] = forms.MultipleChoiceField(
                label=label, choices=choices, required=False,
                widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
                help_text="Nic nie zaznaczone = wszyscy klienci.",
            )
            self.initial[name] = list(getattr(self.instance, name) or [])
        _style(self)
