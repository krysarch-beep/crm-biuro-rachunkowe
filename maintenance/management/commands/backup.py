"""Kopia zapasowa bazy (lokalnie + na dysk zewnętrzny z konfiguracji CRM_BACKUP_DIR).

Uruchomienie:  python manage.py backup
"""

from django.core.management.base import BaseCommand, CommandError

from maintenance.backup import BackupError, make_backup


class Command(BaseCommand):
    help = "Wykonuje kopię zapasową bazy danych i sprawdza jej spójność."

    def add_arguments(self, parser):
        parser.add_argument("--dysk", default=None, help="Folder docelowy na dysku zewnętrznym (nadpisuje konfigurację).")

    def handle(self, *args, dysk=None, **options):
        try:
            result = make_backup(external_dir=dysk)
        except BackupError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Kopia lokalna: {result.local_file}"))
        counts = ", ".join(f"{k}: {v}" for k, v in result.counts.items() if v is not None)
        self.stdout.write(f"Zawartość: {counts}")
        if result.external_file:
            self.stdout.write(self.style.SUCCESS(f"Kopia na dysku zewnętrznym: {result.external_file}"))
            self.stdout.write(f"Skany dokopiowane na dysk zewnętrzny: {result.attachments_copied}")
            if result.code_bundle:
                self.stdout.write(self.style.SUCCESS(f"Kopia programu: {result.code_bundle}"))
        elif result.external_error:
            self.stdout.write(self.style.ERROR(f"Kopia na dysku zewnętrznym NIE powiodła się: {result.external_error}"))
        else:
            self.stdout.write(self.style.WARNING("Nie skonfigurowano dysku zewnętrznego (CRM_BACKUP_DIR) — jest tylko kopia lokalna."))
