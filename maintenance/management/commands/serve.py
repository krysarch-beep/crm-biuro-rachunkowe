"""Serwer produkcyjny (Waitress). Uruchamiany przez Harmonogram zadań Windows przy starcie komputera.

Uruchomienie ręczne:  python manage.py serve
"""

import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from waitress import serve

from config.wsgi import application


class Command(BaseCommand):
    help = "Uruchamia serwer produkcyjny CRM (Waitress) dostępny w sieci biura."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=None, help="Port (domyślnie z konfiguracji, zwykle 8000).")
        parser.add_argument("--host", default="0.0.0.0", help="Adres nasłuchu (domyślnie wszystkie karty sieciowe).")

    def handle(self, *args, port=None, host="0.0.0.0", **options):
        port = port or settings.CRM_PORT
        if settings.DEBUG:
            self.stdout.write(self.style.WARNING("Uwaga: tryb deweloperski (CRM_DEBUG=1) — na serwerze biura ustaw 0."))
        logging.getLogger("crm").info("Start serwera CRM na porcie %s", port)
        self.stdout.write(f"Serwer CRM działa na porcie {port}. Zatrzymanie: Ctrl+C.")
        serve(application, host=host, port=port, threads=8, ident="CRM")
