from django import forms

from accounts.models import Absence, User
from clients.models import Client

from .models import Task
from .services import SCOPE_BOTH, SCOPE_DEPUTY, SCOPE_PRIMARY


def _style(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
            widget.attrs.setdefault("class", "form-check-input")
        elif isinstance(widget, forms.Select):
            widget.attrs.setdefault("class", "form-select")
        else:
            widget.attrs.setdefault("class", "form-control")


DATE = forms.DateInput(attrs={"placeholder": "DD.MM.RRRR"})


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "due_date", "assigned_to", "client", "description", "status"]
        widgets = {"due_date": DATE, "description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(is_active=True)
        current_client = self.instance.client_id if self.instance.pk else None
        self.fields["client"].queryset = (Client.objects.visible_to(user).exclude(status=Client.Status.ENDED)
                                          | Client.objects.filter(pk=current_client))
        self.fields["client"].empty_label = "— bez klienta —"
        if not self.instance.pk:
            del self.fields["status"]
        _style(self)


class AbsenceForm(forms.ModelForm):
    class Meta:
        model = Absence
        fields = ["user", "start", "end", "note"]
        widgets = {"start": DATE, "end": DATE, "note": forms.TextInput(attrs={"placeholder": "np. urlop"})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user.is_owner:
            self.fields["user"].queryset = User.objects.filter(is_active=True)
        else:
            # Pracownik wpisuje tylko własną nieobecność.
            del self.fields["user"]
        _style(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("start") and cleaned.get("end") and cleaned["end"] < cleaned["start"]:
            self.add_error("end", "Data końcowa nie może być wcześniejsza niż początkowa.")
        return cleaned


class ReassignForm(forms.Form):
    SCOPES = [(SCOPE_PRIMARY, "jako opiekun"), (SCOPE_DEPUTY, "jako zastępca"), (SCOPE_BOTH, "obie role")]

    from_user = forms.ModelChoiceField(label="Z osoby", queryset=User.objects.all())
    to_user = forms.ModelChoiceField(label="Na osobę", queryset=User.objects.filter(is_active=True))
    scope = forms.ChoiceField(label="Klienci, przy których jest", choices=SCOPES, initial=SCOPE_BOTH)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("from_user") and cleaned.get("from_user") == cleaned.get("to_user"):
            self.add_error("to_user", "Wybierz inną osobę.")
        return cleaned
