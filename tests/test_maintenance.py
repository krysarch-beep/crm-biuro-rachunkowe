"""Kopie zapasowe i odtwarzanie — na plikach tymczasowych (nie dotyka prawdziwej bazy)."""

import datetime as dt
import sqlite3

import pytest
from django.urls import reverse

from maintenance import backup

from .conftest import login


@pytest.fixture
def fake_db(tmp_path, monkeypatch, settings):
    db = tmp_path / "dane" / "crm.sqlite3"
    db.parent.mkdir()
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE clients_client (id INTEGER PRIMARY KEY, name TEXT)")
    conn.executemany("INSERT INTO clients_client (name) VALUES (?)", [("A",), ("B",), ("C",)])
    conn.commit()
    conn.close()
    monkeypatch.setattr(backup, "database_path", lambda: db)
    settings.DATA_DIR = db.parent
    settings.BACKUP_LOCAL_DIR = db.parent / "kopie"
    settings.BACKUP_EXTERNAL_DIR = ""
    return db


def count_clients(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM clients_client").fetchone()[0]
    finally:
        conn.close()


def test_backup_local_and_external(fake_db, tmp_path):
    usb = tmp_path / "usb" / "crm-kopie"
    result = backup.make_backup(external_dir=str(usb), now=dt.datetime(2026, 11, 29, 15, 0, 0))
    assert result.local_file.endswith("crm_2026-11-29_150000.sqlite3")
    assert result.ok_external and (usb / "crm_2026-11-29_150000.sqlite3").exists()
    assert result.counts["klienci"] == 3
    assert backup.integrity_ok(usb / "crm_2026-11-29_150000.sqlite3")
    status = backup.read_status()
    assert status["created_at"] == dt.datetime(2026, 11, 29, 15, 0, 0) and status["external_file"]


def test_code_bundle_created_on_external_drive(fake_db, tmp_path):
    usb = tmp_path / "usb" / "crm-kopie"
    result = backup.make_backup(external_dir=str(usb))
    assert result.code_bundle.endswith("crm-program.bundle")
    assert (usb / "crm-program.bundle").stat().st_size > 0


def test_missing_usb_drive_keeps_local_copy(fake_db):
    result = backup.make_backup(external_dir="Q:\\nie-ma-takiego-dysku\\kopie")
    assert result.local_file and not result.ok_external
    assert "niedostępny" in result.external_error
    assert backup.read_status()["external_error"]


def test_backup_without_database_fails(fake_db, monkeypatch, tmp_path):
    monkeypatch.setattr(backup, "database_path", lambda: tmp_path / "brak.sqlite3")
    with pytest.raises(backup.BackupError):
        backup.make_backup()


def test_retention_policy(tmp_path):
    now = dt.datetime(2026, 11, 29, 15, 0)
    names = []
    day = dt.datetime(2025, 6, 1, 15, 0)
    while day <= now:
        names.append(tmp_path / f"crm_{day:%Y-%m-%d_%H%M%S}.sqlite3")
        day += dt.timedelta(days=1)
    delete = set(backup.files_to_delete(names, now))
    kept = [p for p in names if p not in delete]
    recent = [p for p in kept if backup._parse_stamp(p) >= now - dt.timedelta(days=30)]
    assert len(recent) == 31                                  # ostatnie 30 dni + dzisiejsza
    monthly_old = [p for p in kept if p not in recent]
    assert all(backup._parse_stamp(p).day == 1 for p in monthly_old)
    months_kept = {(backup._parse_stamp(p).year, backup._parse_stamp(p).month) for p in kept}
    assert len(months_kept) == 12                             # 12 miesięcy wstecz, starsze usunięte
    assert (2025, 6) not in months_kept


def test_retention_ignores_other_files(tmp_path):
    (tmp_path / "przed_odtworzeniem_2020-01-01_000000.sqlite3").write_text("x")
    (tmp_path / "notatka.txt").write_text("x")
    assert backup.backup_files(tmp_path) == []


def test_restore_brings_back_data_and_keeps_safety_copy(fake_db):
    result = backup.make_backup(now=dt.datetime(2026, 11, 29, 15, 0, 0))
    conn = sqlite3.connect(fake_db)
    conn.execute("DELETE FROM clients_client")
    conn.commit()
    conn.close()
    assert count_clients(fake_db) == 0
    safety = backup.restore_backup(result.local_file, now=dt.datetime(2026, 11, 29, 16, 0, 0))
    assert count_clients(fake_db) == 3
    assert count_clients(safety) == 0  # stan sprzed odtworzenia zachowany


def test_restore_rejects_damaged_file(fake_db, tmp_path):
    damaged = tmp_path / "crm_2026-11-29_150000.sqlite3"
    damaged.write_bytes(b"to nie jest baza danych" * 100)
    with pytest.raises(Exception):
        backup.restore_backup(damaged)
    assert count_clients(fake_db) == 3


def test_owner_dashboard_warns_without_backup(client, owner, fake_db):
    login(client, owner)
    page = client.get(reverse("tasks:owner_dashboard")).content.decode()
    assert "Nie ma jeszcze żadnej kopii zapasowej" in page
    backup.make_backup(external_dir="")
    page = client.get(reverse("tasks:owner_dashboard")).content.decode()
    assert "Kopia jest tylko na tym komputerze" in page
