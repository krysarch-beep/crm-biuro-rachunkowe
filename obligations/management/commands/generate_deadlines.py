"""Generuje brakujące terminy (bieżący i 2 kolejne miesiące). Bezpieczne do wielokrotnego uruchomienia.

Uruchomienie:  python manage.py generate_deadlines
"""

from django.core.management.base import BaseCommand

from obligations.services import generate_deadlines


class Command(BaseCommand):
    help = "Tworzy brakujące terminy na bieżący i dwa kolejne miesiące (bez duplikatów)."

    def handle(self, *args, **options):
        created = generate_deadlines()
        self.stdout.write(self.style.SUCCESS(f"Utworzono nowych terminów: {created}."))
