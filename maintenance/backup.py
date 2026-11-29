"""Kopie zapasowe bazy SQLite: wykonanie, sprawdzenie, retencja, odtworzenie.

Kopia powstaje przez wbudowany mechanizm SQLite (backup API), więc jest spójna także wtedy,
gdy aplikacja w tym czasie działa i ktoś zapisuje dane.
"""

import datetime
import json
import logging
import shutil
import sqlite3
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.utils import timezone

logger = logging.getLogger("crm.backup")

PREFIX = "crm_"
SUFFIX = ".sqlite3"
KEEP_DAILY_DAYS = 30
KEEP_MONTHLY = 12
STATUS_FILE = "ostatnia_kopia.json"


class BackupError(Exception):
    pass


@dataclass
class BackupResult:
    created_at: str
    local_file: str
    external_file: str = ""
    external_error: str = ""
    code_bundle: str = ""
    attachments_copied: int = 0
    size_bytes: int = 0
    counts: dict = field(default_factory=dict)

    @property
    def ok_external(self) -> bool:
        return bool(self.external_file) and not self.external_error


def database_path() -> Path:
    return Path(settings.DATABASES["default"]["NAME"])


def integrity_ok(path: Path) -> bool:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()


def summarize(path: Path) -> dict:
    """Liczby rekordów w kopii — do szybkiego sprawdzenia, czy kopia „ma w sobie” dane."""
    tables = {"klienci": "clients_client", "terminy": "obligations_deadline", "karty miesiąca": "documents_monthlyrecord",
              "zadania": "tasks_task", "użytkownicy": "accounts_user", "wpisy dziennika": "audit_auditentry"}
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        result = {}
        for label, table in tables.items():
            try:
                result[label] = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]  # noqa: S608 — stałe nazwy
            except sqlite3.OperationalError:
                result[label] = None
        return result
    finally:
        conn.close()


def _copy_sqlite(source: Path, target: Path) -> None:
    src = sqlite3.connect(source)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def backup_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(p for p in directory.glob(f"{PREFIX}*{SUFFIX}") if _parse_stamp(p) is not None)


def _parse_stamp(path: Path):
    try:
        return datetime.datetime.strptime(path.stem.removeprefix(PREFIX), "%Y-%m-%d_%H%M%S")
    except ValueError:
        return None


def files_to_delete(files: list[Path], now: datetime.datetime) -> list[Path]:
    """Retencja: wszystkie kopie z ostatnich 30 dni + najstarsza kopia z każdego z 12 ostatnich miesięcy."""
    keep = set()
    monthly = {}
    for path in files:
        stamp = _parse_stamp(path)
        if now - stamp <= datetime.timedelta(days=KEEP_DAILY_DAYS):
            keep.add(path)
        month = (stamp.year, stamp.month)
        if month not in monthly or _parse_stamp(monthly[month]) > stamp:
            monthly[month] = path
    for month in sorted(monthly, reverse=True)[:KEEP_MONTHLY]:
        keep.add(monthly[month])
    return [p for p in files if p not in keep]


def apply_retention(directory: Path, now: datetime.datetime) -> int:
    removed = 0
    for path in files_to_delete(backup_files(directory), now):
        path.unlink(missing_ok=True)
        removed += 1
    return removed


def make_backup(external_dir: str | None = None, now: datetime.datetime | None = None) -> BackupResult:
    """Robi kopię lokalną (zawsze) i kopię na dysk zewnętrzny (jeśli podany i dostępny)."""
    now = now or timezone.localtime().replace(tzinfo=None)
    source = database_path()
    if not source.exists():
        raise BackupError(f"Nie znaleziono bazy danych: {source}")
    local_dir = Path(settings.BACKUP_LOCAL_DIR)
    local_dir.mkdir(parents=True, exist_ok=True)
    name = f"{PREFIX}{now:%Y-%m-%d_%H%M%S}{SUFFIX}"
    local_file = local_dir / name
    _copy_sqlite(source, local_file)
    if not integrity_ok(local_file):
        local_file.unlink(missing_ok=True)
        raise BackupError("Kopia nie przeszła kontroli spójności — spróbuj ponownie.")
    result = BackupResult(created_at=now.isoformat(timespec="seconds"), local_file=str(local_file),
                          size_bytes=local_file.stat().st_size, counts=summarize(local_file))
    apply_retention(local_dir, now)

    external_dir = settings.BACKUP_EXTERNAL_DIR if external_dir is None else external_dir
    if external_dir:
        target_dir = Path(external_dir)
        try:
            if not Path(target_dir.anchor).exists():
                raise OSError(f"dysk {target_dir.anchor} jest niedostępny (czy dysk USB jest podłączony?)")
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(local_file, target_dir / name)
            if not integrity_ok(target_dir / name):
                raise OSError("kopia na dysku zewnętrznym jest uszkodzona")
            result.external_file = str(target_dir / name)
            apply_retention(target_dir, now)
            result.code_bundle = bundle_code(target_dir)
            result.attachments_copied = mirror_files(Path(settings.MEDIA_ROOT), target_dir / "zalaczniki")
        except OSError as exc:
            result.external_error = str(exc)
            logger.warning("Kopia na dysk zewnętrzny nie powiodła się: %s", exc)
    write_status(result)
    logger.info("Kopia zapasowa: %s (zewnętrzna: %s)", local_file, result.external_file or result.external_error)
    return result


def mirror_files(source: Path, target: Path) -> int:
    """Dokopiowuje nowe lub zmienione pliki (skany). Niczego nie usuwa w miejscu docelowym."""
    if not source.exists():
        return 0
    copied = 0
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        destination = target / path.relative_to(source)
        if destination.exists() and destination.stat().st_size == path.stat().st_size:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        copied += 1
    return copied


def bundle_code(target_dir: Path) -> str:
    r"""Kopia programu (repozytorium Git) jako jeden plik — do odtworzenia po awarii komputera.

    Odtworzenie:  git clone E:\crm-kopie\crm-program.bundle "C:\crm kurs"
    Błąd nie przerywa kopii bazy (zwraca pusty napis i zapisuje ostrzeżenie w logu).
    """
    target = Path(target_dir) / "crm-program.bundle"
    try:
        subprocess.run(["git", "-C", str(settings.BASE_DIR), "bundle", "create", str(target), "--all"],
                       check=True, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Kopia programu (git bundle) nie powiodła się: %s", exc)
        return ""
    return str(target)


def write_status(result: BackupResult) -> None:
    path = Path(settings.DATA_DIR) / STATUS_FILE
    path.write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8")


def read_status() -> dict | None:
    path = Path(settings.DATA_DIR) / STATUS_FILE
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["created_at"] = datetime.datetime.fromisoformat(data["created_at"])
        return data
    except (ValueError, KeyError):
        return None


def restore_backup(backup_file: Path, now: datetime.datetime | None = None) -> Path:
    """Odtwarza bazę z kopii. Najpierw zapisuje kopię bieżącej bazy. Serwer musi być zatrzymany."""
    now = now or timezone.localtime().replace(tzinfo=None)
    backup_file = Path(backup_file)
    if not backup_file.exists():
        raise BackupError(f"Nie ma pliku: {backup_file}")
    if not integrity_ok(backup_file):
        raise BackupError("Wskazana kopia jest uszkodzona — wybierz inną.")
    target = database_path()
    connections.close_all()
    safety = Path(settings.BACKUP_LOCAL_DIR) / f"przed_odtworzeniem_{now:%Y-%m-%d_%H%M%S}{SUFFIX}"
    safety.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        _copy_sqlite(target, safety)
    _copy_sqlite(backup_file, target)
    if not integrity_ok(target):
        raise BackupError("Po odtworzeniu baza nie przeszła kontroli spójności. Poprzednia baza: " + str(safety))
    return safety
