import pytest

from clients.validators import is_valid_nip, is_valid_regon, normalize_digits


@pytest.mark.parametrize("nip", ["9990000014", "999-000-00-14", "PL 999 000 00 14", "pl9990000014", " 9990000014 "])
def test_valid_nip_in_various_notations(nip):
    assert is_valid_nip(nip)


@pytest.mark.parametrize("nip", ["9990000015", "999000001", "99900000144", "abcdefghij", "", None])
def test_invalid_nip(nip):
    assert not is_valid_nip(nip)


def test_nip_with_checksum_10_is_invalid():
    # 999000005 daje sumę kontrolną 10 — taki NIP nie istnieje niezależnie od ostatniej cyfry.
    assert not any(is_valid_nip(f"999000005{d}") for d in range(10))


def test_nip_read_from_excel_as_float():
    assert normalize_digits(9990000014.0) == "9990000014"


def test_regon_9_and_14_digits():
    # 9 cyfr: wagi 8,9,2,3,4,5,6,7 → dla 12345678 suma 192, 192 % 11 = 5
    assert is_valid_regon("123456785")
    assert not is_valid_regon("123456789")
    # 14 cyfr: 9 pierwszych to poprawny REGON, ostatnia — kontrolna dla całości
    base = "1234567851234"
    weights = (2, 4, 8, 5, 0, 9, 7, 3, 6, 1, 2, 4, 8)
    check = sum(int(d) * w for d, w in zip(base, weights)) % 11 % 10
    assert is_valid_regon(base + str(check))
    assert not is_valid_regon(base + str((check + 1) % 10))
