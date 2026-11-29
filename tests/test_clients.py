from django.core.management import call_command
from django.urls import reverse

from audit.models import AuditEntry
from clients.models import Client, ContactPerson

from .conftest import client_post_data, login, make_client


def test_owner_creates_client_with_normalized_nip_and_audit(client, owner, anna, bartek):
    login(client, owner)
    proto = Client(name="Nowa Firma", nip="PL 999-000-00-14", legal_form="jdg", bookkeeping="kpir",
                   income_tax="pit_scale", advance_payments="monthly", vat="monthly",
                   primary_owner=anna, deputy=bartek)
    response = client.post(reverse("clients:create"), client_post_data(proto))
    assert response.status_code == 302
    created = Client.objects.get()
    assert created.nip == "9990000014"
    entry = AuditEntry.objects.get(client=created)
    assert entry.action == AuditEntry.Action.CREATE
    assert entry.user == owner
    assert entry.changes["NIP"] == ["—", "9990000014"]


def test_duplicate_nip_is_rejected(client, owner, client_of_anna, anna, bartek):
    login(client, owner)
    proto = Client(name="Duplikat", nip=client_of_anna.nip, legal_form="jdg", bookkeeping="kpir",
                   income_tax="pit_scale", advance_payments="monthly", vat="monthly",
                   primary_owner=anna, deputy=bartek)
    response = client.post(reverse("clients:create"), client_post_data(proto))
    assert response.status_code == 200
    assert "już jest w systemie" in str(response.context["form"].errors["nip"])
    assert Client.objects.count() == 1


def test_invalid_nip_and_same_owner_and_deputy_are_rejected(client, owner, anna):
    login(client, owner)
    proto = Client(name="Zła", nip="1234567890", legal_form="jdg", bookkeeping="kpir", income_tax="pit_scale",
                   advance_payments="monthly", vat="monthly", primary_owner=anna, deputy=anna)
    form = client.post(reverse("clients:create"), client_post_data(proto)).context["form"]
    assert "nip" in form.errors
    assert "deputy" in form.errors


def test_edit_records_only_changed_fields(client, anna, client_of_anna):
    login(client, anna)
    data = client_post_data(client_of_anna, city="Nowe Miasto", vat_eu="on")
    assert client.post(reverse("clients:edit", args=[client_of_anna.pk]), data).status_code == 302
    entry = AuditEntry.objects.get(client=client_of_anna, action=AuditEntry.Action.UPDATE)
    assert entry.changes == {"Miejscowość": ["—", "Nowe Miasto"], "VAT-UE": ["nie", "tak"]}
    assert entry.user == anna


def test_saving_without_changes_creates_no_entry(client, anna, client_of_anna):
    login(client, anna)
    client.post(reverse("clients:edit", args=[client_of_anna.pk]), client_post_data(client_of_anna))
    assert not AuditEntry.objects.filter(action=AuditEntry.Action.UPDATE).exists()


def test_filters_and_search(client, owner, anna, bartek):
    a = make_client(anna, bartek, nip="9990000014", name="Łąka Kwiatowa", bookkeeping="kpir")
    b = make_client(anna, bartek, nip="9990000020", name="Sad Owocowy", bookkeeping="full", legal_form="llc")
    ended = make_client(anna, bartek, nip="9990000037", name="Stara Firma", status="ended")
    login(client, owner)
    url = reverse("clients:list")
    assert set(client.get(url).context["clients"]) == {a, b}  # domyślnie bez zakończonych
    assert set(client.get(url, {"status": ""}).context["clients"]) == {a, b, ended}
    assert list(client.get(url, {"q": "łąka"}).context["clients"]) == [a]  # polskie litery, inna wielkość
    assert list(client.get(url, {"q": "000020"}).context["clients"]) == [b]  # fragment NIP
    assert list(client.get(url, {"bookkeeping": "full"}).context["clients"]) == [b]
    assert list(client.get(url, {"legal_form": "llc"}).context["clients"]) == [b]


def test_htmx_request_returns_only_table(client, owner, client_of_anna):
    login(client, owner)
    response = client.get(reverse("clients:list"), HTTP_HX_REQUEST="true")
    assert "<nav" not in response.content.decode()
    assert client_of_anna.name in response.content.decode()


def test_notes_and_contacts_are_logged(client, anna, client_of_anna):
    login(client, anna)
    client.post(reverse("clients:note_add", args=[client_of_anna.pk]), {"text": "Klient prosi o telefon."})
    note = client_of_anna.notes.get()
    assert note.author == anna
    client.post(reverse("clients:contact_create", args=[client_of_anna.pk]),
                {"full_name": "Jan Kontaktowy", "phone": "500 000 000", "is_active": "on"})
    contact = client_of_anna.contacts.get()
    client.post(reverse("clients:contact_archive", args=[client_of_anna.pk, contact.pk]))
    contact.refresh_from_db()
    assert not contact.is_active  # nieaktualna, ale nie usunięta
    assert ContactPerson.objects.count() == 1
    actions = list(AuditEntry.objects.filter(client=client_of_anna).values_list("object_type", "action"))
    assert ("notatka", "create") in actions
    assert ("osoba kontaktowa", "create") in actions
    assert ("osoba kontaktowa", "update") in actions


def test_history_tab_shows_entries(client, anna, client_of_anna):
    login(client, anna)
    client.post(reverse("clients:edit", args=[client_of_anna.pk]), client_post_data(client_of_anna, city="Kraków"))
    response = client.get(reverse("clients:detail_tab", args=[client_of_anna.pk, "historia"]))
    assert "Kraków" in response.content.decode()


def test_all_tabs_render(client, owner, client_of_anna):
    login(client, owner)
    for tab in ["terminy", "dokumenty", "umowy", "rozliczenia", "notatki", "historia"]:
        assert client.get(reverse("clients:detail_tab", args=[client_of_anna.pk, tab])).status_code == 200
    assert client.get(reverse("clients:detail", args=[client_of_anna.pk])).status_code == 200
    assert client.get(reverse("clients:detail_tab", args=[client_of_anna.pk, "nieznana"])).status_code == 404


def test_user_management_by_owner(client, owner):
    login(client, owner)
    response = client.post(reverse("accounts:user_create"), {
        "username": "nowa", "first_name": "Nowa", "last_name": "Osoba", "email": "", "role": "employee",
        "password1": "Bardzo-dlugie-haslo-1", "password2": "Bardzo-dlugie-haslo-1",
    })
    assert response.status_code == 302
    from accounts.models import User
    new = User.objects.get(username="nowa")
    client.post(reverse("accounts:user_toggle_active", args=[new.pk]))
    new.refresh_from_db()
    assert not new.is_active
    # Właściciel nie może dezaktywować samego siebie.
    client.post(reverse("accounts:user_toggle_active", args=[owner.pk]))
    owner.refresh_from_db()
    assert owner.is_active
    assert AuditEntry.objects.filter(object_type="użytkownik").count() == 2


def test_short_password_rejected(client, owner):
    login(client, owner)
    response = client.post(reverse("accounts:user_create"), {
        "username": "krotkie", "role": "employee", "password1": "abc12", "password2": "abc12",
    })
    assert response.status_code == 200
    assert "password2" in response.context["form"].errors


def test_seed_demo_is_idempotent(db):
    call_command("seed_demo", force=True)  # testy działają z DEBUG=False
    call_command("seed_demo", force=True)
    assert Client.objects.count() == 12
    for c in Client.objects.all():
        c.full_clean()  # wszystkie dane demo przechodzą walidację (np. NIP)
