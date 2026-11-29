from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import owner_required
from audit.models import AuditEntry
from audit.services import log_create, log_update, snapshot

from .forms import ClientFilterForm, ClientForm, ContactPersonForm, NoteForm, client_form_class_for
from .models import Client, ContactPerson

# Zakładki karty klienta: (klucz, etykieta, od którego etapu, tylko właściciel)
TABS = [
    ("dane", "Dane", None, False),
    ("terminy", "Terminy", None, False),
    ("dokumenty", "Dokumenty", None, False),
    ("umowy", "Umowy i pełnomocnictwa", None, False),
    ("rozliczenia", "Rozliczenia", None, True),
    ("notatki", "Notatki", None, False),
    ("historia", "Historia zmian", None, False),
]


def get_visible_client(user, pk) -> Client:
    """Klient widoczny dla użytkownika; dla cudzego klienta — 404 (nie zdradzamy, że istnieje)."""
    return get_object_or_404(Client.objects.visible_to(user).select_related("primary_owner", "deputy"), pk=pk)


def filtered_clients(request):
    data = request.GET.copy()
    if "status" not in data:
        data["status"] = "current"
    form = ClientFilterForm(data)
    if not request.user.is_owner:
        del form.fields["owner"]
    queryset = Client.objects.visible_to(request.user).select_related("primary_owner", "deputy")
    return form, form.filter(queryset)


def client_list(request):
    form, clients = filtered_clients(request)
    context = {"form": form, "clients": clients}
    if request.headers.get("HX-Request"):
        return render(request, "clients/_client_table.html", context)
    return render(request, "clients/client_list.html", context)


@owner_required
def client_create(request):
    form = ClientForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            client = form.save()
            log_create(request.user, client, client=client)
        messages.success(request, f"Dodano klienta {client}.")
        return redirect(client)
    return render(request, "clients/client_form.html", {"form": form, "title": "Nowy klient"})


def client_edit(request, pk):
    client = get_visible_client(request.user, pk)
    form_class = client_form_class_for(request.user)
    before = snapshot(client)
    form = form_class(request.POST or None, instance=client)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
            log_update(request.user, client, before, client=client)
        messages.success(request, "Zapisano zmiany.")
        from obligations.services import review_obligations

        if client.obligations.exists() and review_obligations(client).has_differences:
            messages.warning(request, "Profil klienta nie zgadza się z jego obowiązkami — sprawdź zakładkę „Terminy”.")
        return redirect(client)
    return render(request, "clients/client_form.html", {"form": form, "client": client, "title": f"Edycja: {client}"})


def client_detail(request, pk, tab="dane"):
    client = get_visible_client(request.user, pk)
    tabs = [t for t in TABS if not t[3] or request.user.is_owner]
    current = next((t for t in tabs if t[0] == tab), None)
    if current is None:
        raise Http404
    context = {"client": client, "tabs": tabs, "tab": current}
    if tab == "dane":
        context["contacts"] = client.contacts.all()
    elif tab == "notatki":
        context["notes"] = client.notes.select_related("author")
        context["note_form"] = NoteForm()
    elif tab == "terminy":
        from obligations.views import client_deadlines_context

        context.update(client_deadlines_context(client))
    elif tab == "dokumenty":
        from documents.views import client_documents_context

        context.update(client_documents_context(client))
    elif tab == "umowy":
        from contracts.views import client_contracts_context

        context.update(client_contracts_context(client))
    elif tab == "rozliczenia":  # zakładka dostępna tylko właścicielowi (TABS: owner_only)
        from billing.views import client_billing_context

        context.update(client_billing_context(client))
    elif tab == "historia":
        context["entries"] = client.audit_entries.select_related("user")[:300]
    return render(request, "clients/client_detail.html", context)


@require_POST
def note_add(request, pk):
    client = get_visible_client(request.user, pk)
    form = NoteForm(request.POST)
    if form.is_valid():
        note = form.save(commit=False)
        note.client, note.author = client, request.user
        with transaction.atomic():
            note.save()
            log_create(request.user, note, client=client)
    else:
        messages.error(request, "Notatka nie może być pusta.")
    if request.headers.get("HX-Request"):
        return render(request, "clients/_notes.html", {
            "client": client, "notes": client.notes.select_related("author"), "note_form": NoteForm(),
        })
    return redirect("clients:detail_tab", pk=client.pk, tab="notatki")


def contact_form(request, pk, contact_pk=None):
    client = get_visible_client(request.user, pk)
    contact = get_object_or_404(ContactPerson, pk=contact_pk, client=client) if contact_pk else None
    before = snapshot(contact) if contact else None
    form = ContactPersonForm(request.POST or None, instance=contact)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.client = client
        with transaction.atomic():
            obj.save()
            if contact:
                log_update(request.user, obj, before, client=client)
            else:
                log_create(request.user, obj, client=client)
        messages.success(request, "Zapisano osobę kontaktową.")
        return redirect(client)
    title = f"Osoba kontaktowa: {contact}" if contact else "Nowa osoba kontaktowa"
    return render(request, "clients/contact_form.html", {"form": form, "client": client, "title": title})


@require_POST
def contact_archive(request, pk, contact_pk):
    """Oznacza osobę kontaktową jako nieaktualną (nic nie jest usuwane)."""
    client = get_visible_client(request.user, pk)
    contact = get_object_or_404(ContactPerson, pk=contact_pk, client=client)
    before = snapshot(contact)
    contact.is_active = False
    contact.save(update_fields=["is_active"])
    log_update(request.user, contact, before, client=client)
    messages.success(request, f"{contact} — oznaczono jako nieaktualną osobę kontaktową.")
    return redirect(client)
