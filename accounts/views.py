from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from audit.models import AuditEntry
from audit.services import log_create, log_event, log_update, snapshot

from .forms import PasswordResetByOwnerForm, UserCreateForm, UserEditForm
from .models import User
from .permissions import owner_required


@owner_required
def user_list(request):
    users = User.objects.all()
    return render(request, "accounts/user_list.html", {"users": users})


@owner_required
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        log_create(request.user, user)
        messages.success(request, f"Dodano użytkownika {user}.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": "Nowy użytkownik"})


@owner_required
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = UserEditForm(request.POST or None, instance=user, editing_self=user == request.user)
    if request.method == "POST" and form.is_valid():
        before = snapshot(user)
        form.save()
        log_update(request.user, user, before)
        messages.success(request, f"Zapisano zmiany: {user}.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Edycja: {user}", "edited_user": user})


@owner_required
@require_POST
def user_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, "Nie można dezaktywować własnego konta.")
        return redirect("accounts:user_list")
    before = snapshot(user)
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    log_update(request.user, user, before)
    state = "aktywowano" if user.is_active else "dezaktywowano"
    messages.success(request, f"Konto {user}: {state}.")
    return redirect("accounts:user_list")


@owner_required
def user_set_password(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = PasswordResetByOwnerForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_event(request.user, user, AuditEntry.Action.OTHER, "Właściciel ustawił nowe hasło")
        messages.success(request, f"Ustawiono nowe hasło dla {user}. Przekaż je osobiście.")
        return redirect("accounts:user_list")
    return render(request, "accounts/user_form.html", {"form": form, "title": f"Nowe hasło: {user}"})
