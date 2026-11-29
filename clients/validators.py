"""Walidacja polskich identyfikatorów (NIP, REGON, KRS) i normalizacja zapisu."""

import re

from django.core.exceptions import ValidationError

NIP_WEIGHTS = (6, 5, 7, 2, 3, 4, 5, 6, 7)
REGON9_WEIGHTS = (8, 9, 2, 3, 4, 5, 6, 7)
REGON14_WEIGHTS = (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)


def normalize_digits(value) -> str:
    """Usuwa spacje, kreski i prefiks „PL” — zostawia same znaki do sprawdzenia."""
    if value is None:
        return ""
    text = str(value).strip().upper()
    if text.endswith(".0"):  # liczba odczytana z Excela jako 1234567890.0
        text = text[:-2]
    text = re.sub(r"[\s\-.]", "", text)
    if text.startswith("PL"):
        text = text[2:]
    return text


def is_valid_nip(value) -> bool:
    nip = normalize_digits(value)
    if not re.fullmatch(r"\d{10}", nip):
        return False
    checksum = sum(int(d) * w for d, w in zip(nip, NIP_WEIGHTS)) % 11
    return checksum != 10 and checksum == int(nip[9])


def _regon_ok(regon: str, weights) -> bool:
    checksum = sum(int(d) * w for d, w in zip(regon, weights)) % 11
    return (0 if checksum == 10 else checksum) == int(regon[-1])


def is_valid_regon(value) -> bool:
    regon = normalize_digits(value)
    if re.fullmatch(r"\d{9}", regon):
        return _regon_ok(regon, REGON9_WEIGHTS)
    if re.fullmatch(r"\d{14}", regon):
        return _regon_ok(regon[:9], REGON9_WEIGHTS) and _regon_ok(regon, REGON14_WEIGHTS)
    return False


def validate_nip(value):
    if not is_valid_nip(value):
        raise ValidationError("Niepoprawny NIP — sprawdź cyfry (10 cyfr, suma kontrolna się nie zgadza).", code="invalid_nip")


def validate_regon(value):
    if value and not is_valid_regon(value):
        raise ValidationError("Niepoprawny REGON — powinien mieć 9 lub 14 cyfr z poprawną sumą kontrolną.", code="invalid_regon")


def validate_krs(value):
    if value and not re.fullmatch(r"\d{10}", normalize_digits(value)):
        raise ValidationError("Numer KRS powinien mieć 10 cyfr (z zerami na początku).", code="invalid_krs")


def validate_postal_code(value):
    if value and not re.fullmatch(r"\d{2}-\d{3}", value.strip()):
        raise ValidationError("Kod pocztowy w formacie 00-000.", code="invalid_postal_code")
