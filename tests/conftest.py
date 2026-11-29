import pytest

from accounts.models import Role, User
from clients.models import Client

PASSWORD = "Testowe-haslo-123"


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    """Szybkie (słabe) hashowanie haseł tylko w testach — przyspiesza je kilkadziesiąt razy."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def make_user(username, role=Role.EMPLOYEE, **extra):
    return User.objects.create_user(username=username, password=PASSWORD, role=role,
                                    first_name=username.capitalize(), **extra)


@pytest.fixture
def owner(db):
    return make_user("szefowa", Role.OWNER)


@pytest.fixture
def anna(db):
    return make_user("anna")


@pytest.fixture
def bartek(db):
    return make_user("bartek")


@pytest.fixture
def celina(db):
    return make_user("celina")


def make_client(primary_owner, deputy, nip="9990000014", **extra):
    data = dict(
        name="Firma Testowa", nip=nip, legal_form=Client.LegalForm.JDG, bookkeeping=Client.Bookkeeping.KPIR,
        income_tax=Client.IncomeTax.PIT_SCALE, advance_payments=Client.AdvancePayments.MONTHLY,
        vat=Client.Vat.MONTHLY, primary_owner=primary_owner, deputy=deputy,
    )
    data.update(extra)
    return Client.objects.create(**data)


@pytest.fixture
def client_of_anna(anna, bartek):
    """Klient: opiekun Anna, zastępca Bartek."""
    return make_client(anna, bartek, nip="9990000014", name="Piekarnia Anny")


@pytest.fixture
def client_of_celina(celina, bartek):
    """Klient: opiekun Celina, zastępca Bartek — Anna go nie widzi."""
    return make_client(celina, bartek, nip="9990000020", name="Sklep Celiny")


def login(django_client, user):
    django_client.force_login(user)
    return django_client


def client_post_data(c, **overrides):
    """Dane formularza klienta (POST) odpowiadające obiektowi `c`."""
    data = {
        "name": c.name, "short_name": c.short_name, "nip": c.nip, "regon": c.regon, "krs": c.krs,
        "street": c.street, "postal_code": c.postal_code, "city": c.city, "status": c.status,
        "cooperation_start": c.cooperation_start.strftime("%d.%m.%Y") if c.cooperation_start else "",
        "legal_form": c.legal_form, "bookkeeping": c.bookkeeping, "income_tax": c.income_tax,
        "advance_payments": c.advance_payments, "vat": c.vat,
        "zus_payment_day": c.zus_payment_day or "", "fiscal_year_end_month": c.fiscal_year_end_month,
        "primary_owner": c.primary_owner_id, "deputy": c.deputy_id,
        "documents_channel": c.documents_channel, "documents_due_day": c.documents_due_day or "",
    }
    for flag in ["vat_eu", "oss", "ioss", "is_opp", "ngo_business_activity"]:
        if getattr(c, flag):
            data[flag] = "on"
    data.update(overrides)
    return data
