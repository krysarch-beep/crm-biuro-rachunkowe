"""Ustawienia wersji demonstracyjnej, która działa w całości w przeglądarce (Pyodide).

Używane wyłącznie przez stronę demo na GitHub Pages (docs/demo). Dane demo są zmyślone,
tworzone przy każdym otwarciu strony i istnieją tylko w pamięci przeglądarki odwiedzającego.
Nie używać na serwerze biura.
"""

import os

os.environ.setdefault("CRM_DATA_DIR", "/data")
os.environ.setdefault("CRM_SECRET_KEY", "demo-w-przegladarce-niesekretny-klucz")
# Pyodide ma stale działającą pętlę zdarzeń, a kod i tak wykonuje się w jednym wątku.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

from .settings import *  # noqa: E402,F401,F403
from .settings import DATABASES, MIDDLEWARE  # noqa: E402

DEBUG = os.environ.get("CRM_DEBUG") == "1"
ALLOWED_HOSTS = ["*"]

# Pliki statyczne leżą obok strony demo (docs/demo/static), adres ustawia strona startowa.
STATIC_URL = os.environ.get("CRM_DEMO_STATIC_URL", "/static/")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Aplikacja jest wyświetlana w ramce strony demo; WhiteNoise niepotrzebny (brak serwera).
MIDDLEWARE = [m for m in MIDDLEWARE if m not in {
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
}]

# Baza w pamięci przeglądarki: tryb WAL nie jest tam dostępny.
DATABASES["default"]["OPTIONS"] = {"init_command": "PRAGMA journal_mode=MEMORY;", "transaction_mode": "IMMEDIATE"}

# Szybkie hasła — konta demo są publiczne, a przeglądarka liczy wolniej niż serwer.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}
