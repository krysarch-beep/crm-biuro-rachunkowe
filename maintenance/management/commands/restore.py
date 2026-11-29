"""Odtworzenie bazy z kopii zapasowej. SERWER MUSI BYĆ ZATRZYMANY (zrób to skryptem odtworz_kopie.ps1).

Sprawdzenie kopii bez odtwarzania:  python manage.py restore ŚCIEŻKA --tylko-sprawdz
Odtworzenie:                        python manage.py restore ŚCIEŻKA
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from django.conf import settings

from maintenance.backup import BackupError, integrity_ok, mirror_files, restore_backup, summarize


class Command(BaseCommand):
    help = "Odtwarza bazę danych z pliku kopii zapasowej (najpierw zapisuje kopię bieżącej bazy)."

    def add_arguments(self, parser):
        parser.add_argument("plik", help="Ścieżka do pliku kopii (crm_RRRR-MM-DD_GGMMSS.sqlite3).")
        parser.add_argument("--tylko-sprawdz", action="store_true", help="Tylko sprawdź kopię i pokaż jej zawartość.")
        parser.add_argument("--tak", action="store_true", help="Nie pytaj o potwierdzenie.")
        parser.add_argument("--zalaczniki", default="", help="Folder ze skanami z kopii (np. E:\crm-kopie\zalaczniki) — dokopiuj brakujące.")

    def handle(self, *args, plik, tylko_sprawdz=False, tak=False, zalaczniki="", **options):
        path = Path(plik)
        if not path.exists():
            raise CommandError(f"Nie ma pliku: {path}")
        if not integrity_ok(path):
            raise CommandError("Kopia jest uszkodzona.")
        counts = ", ".join(f"{k}: {v}" for k, v in summarize(path).items() if v is not None)
        self.stdout.write(f"Kopia jest spójna. Zawartość: {counts}")
        if tylko_sprawdz:
            return
        if not tak:
            answer = input("Zastąpić bieżącą bazę tą kopią? Bieżąca baza zostanie zachowana w folderze kopii. [tak/nie] ")
            if answer.strip().lower() != "tak":
                self.stdout.write("Przerwano — nic nie zmieniono.")
                return
        try:
            safety = restore_backup(path)
        except BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Odtworzono bazę z kopii. Poprzednia baza zapisana jako: {safety}"))
        if zalaczniki:
            copied = mirror_files(Path(zalaczniki), Path(settings.MEDIA_ROOT))
            self.stdout.write(self.style.SUCCESS(f"Dokopiowano skany: {copied}."))
