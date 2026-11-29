"""Uprawnienia: tylko właściciel w ustawieniach; pracownik widzi tylko swoich klientów."""

import pytest
from django.urls import reverse

from clients.models import Client

from .conftest import client_post_data, login

OWNER_ONLY_URLS = [
    ("accounts:user_list", []),
    ("accounts:user_create", []),
    ("audit_log", []),
    ("clients:create", []),
    ("clients:import", []),
    ("clients:import_template", []),
    ("clients:export", []),
]


def test_anonymous_is_redirected_to_login(client, db):
    response = client.get(reverse("clients:list"))
    assert response.status_code == 302
    assert reverse("login") in response["Location"]


@pytest.mark.parametrize("name,args", OWNER_ONLY_URLS)
def test_employee_cannot_open_owner_pages(client, anna, name, args):
    login(client, anna)
    assert client.get(reverse(name, args=args)).status_code == 403


@pytest.mark.parametrize("name,args", OWNER_ONLY_URLS)
def test_owner_can_open_owner_pages(client, owner, name, args):
    login(client, owner)
    assert client.get(reverse(name, args=args)).status_code == 200


def test_employee_cannot_post_to_owner_actions(client, anna, bartek):
    login(client, anna)
    assert client.post(reverse("accounts:user_toggle_active", args=[bartek.pk])).status_code == 403
    assert client.post(reverse("clients:import_confirm")).status_code == 403
    bartek.refresh_from_db()
    assert bartek.is_active


def test_employee_sees_only_own_clients_on_list(client, anna, client_of_anna, client_of_celina):
    login(client, anna)
    response = client.get(reverse("clients:list"))
    assert list(response.context["clients"]) == [client_of_anna]
    assert "Sklep Celiny" not in response.content.decode()


def test_deputy_sees_client(client, bartek, client_of_anna, client_of_celina):
    login(client, bartek)
    response = client.get(reverse("clients:list"))
    assert set(response.context["clients"]) == {client_of_anna, client_of_celina}


def test_search_does_not_reveal_other_clients(client, anna, client_of_celina):
    login(client, anna)
    response = client.get(reverse("clients:list"), {"q": client_of_celina.nip, "status": ""})
    assert list(response.context["clients"]) == []


@pytest.mark.parametrize("name", ["clients:detail", "clients:edit", "clients:contact_create"])
def test_employee_gets_404_for_other_client_by_url(client, anna, client_of_celina, name):
    login(client, anna)
    assert client.get(reverse(name, args=[client_of_celina.pk])).status_code == 404


def test_employee_cannot_open_other_client_tabs_or_add_notes(client, anna, client_of_celina):
    login(client, anna)
    for tab in ["notatki", "historia"]:
        assert client.get(reverse("clients:detail_tab", args=[client_of_celina.pk, tab])).status_code == 404
    response = client.post(reverse("clients:note_add", args=[client_of_celina.pk]), {"text": "x"})
    assert response.status_code == 404
    assert client_of_celina.notes.count() == 0


def test_billing_tab_only_for_owner(client, anna, owner, client_of_anna):
    url = reverse("clients:detail_tab", args=[client_of_anna.pk, "rozliczenia"])
    login(client, anna)
    assert client.get(url).status_code == 404
    login(client, owner)
    assert client.get(url).status_code == 200


def test_owner_sees_all_clients(client, owner, client_of_anna, client_of_celina):
    login(client, owner)
    response = client.get(reverse("clients:list"))
    assert set(response.context["clients"]) == {client_of_anna, client_of_celina}


def test_employee_cannot_change_assignment_even_by_forged_post(client, anna, celina, client_of_anna):
    login(client, anna)
    url = reverse("clients:edit", args=[client_of_anna.pk])
    form = client.get(url).context["form"]
    assert "primary_owner" not in form.fields and "deputy" not in form.fields
    data = client_post_data(client_of_anna, name="Nowa nazwa", primary_owner=celina.pk, deputy=celina.pk)
    response = client.post(url, data)
    assert response.status_code == 302, response.context["form"].errors
    client_of_anna.refresh_from_db()
    assert client_of_anna.name == "Nowa nazwa"
    assert client_of_anna.primary_owner == anna


def test_inactive_user_cannot_log_in(client, anna):
    anna.is_active = False
    anna.save()
    response = client.post(reverse("login"), {"username": "anna", "password": "Testowe-haslo-123"})
    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated


def test_inactive_owner_has_no_owner_rights(owner):
    owner.is_active = False
    assert not owner.is_owner
    assert Client.objects.visible_to(owner).count() == 0
