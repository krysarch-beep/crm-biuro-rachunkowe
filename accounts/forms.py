from django import forms
from django.contrib.auth.forms import BaseUserCreationForm, SetPasswordForm

from .models import User


class UserCreateForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "role"]
        labels = {"username": "Login"}
        help_texts = {"username": "Krótka nazwa do logowania, np. anowak (litery, cyfry, . - _)."}


class UserEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role"]

    def __init__(self, *args, editing_self=False, **kwargs):
        super().__init__(*args, **kwargs)
        if editing_self:
            # Właściciel nie odbiera sobie roli — inaczej nikt nie mógłby zarządzać systemem.
            self.fields["role"].disabled = True
            self.fields["role"].help_text = "Nie można zmienić własnej roli."


class PasswordResetByOwnerForm(SetPasswordForm):
    """Właściciel ustawia nowe hasło pracownikowi (np. gdy ten zapomniał)."""
