"""Ustawienia Django dla CRM biura rachunkowego.

Konfiguracja zależna od komputera (sekrety, położenie danych, tryb deweloperski) pochodzi
ze zmiennych środowiskowych lub z pliku `.env` w folderze projektu (plik nie trafia do Git).
Wzór: `.env.example`.
"""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """Wczytuje proste wpisy KLUCZ=wartość z pliku .env (bez nadpisywania istniejących)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():  # -sig: plik z BOM (PowerShell)
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, "1" if default else "0").strip().lower() in {"1", "true", "tak", "yes"}


# --- Dane poza folderem projektu (baza, załączniki, kopie) ---------------------------------
DATA_DIR = Path(os.environ.get("CRM_DATA_DIR", Path.home() / "crm-dane")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
if DATA_DIR == BASE_DIR or BASE_DIR in DATA_DIR.parents:
    raise RuntimeError("CRM_DATA_DIR nie może leżeć w folderze projektu.")


def _secret_key() -> str:
    """SECRET_KEY ze zmiennej środowiskowej albo z pliku w folderze danych (tworzony raz)."""
    if key := os.environ.get("CRM_SECRET_KEY"):
        return key
    key_file = DATA_DIR / "secret_key.txt"
    if not key_file.exists():
        key_file.write_text(secrets.token_urlsafe(50), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


SECRET_KEY = _secret_key()
DEBUG = _env_bool("CRM_DEBUG")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("CRM_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]

# --- Aplikacje ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "accounts",
    "clients",
    "audit",
    "obligations",
    "documents",
    "tasks",
    "maintenance",
    "contracts",
    "billing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Każda strona wymaga zalogowania, chyba że widok jest jawnie oznaczony jako publiczny.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Baza danych: SQLite w trybie WAL -----------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "crm.sqlite3",
        "OPTIONS": {
            "init_command": (
                "PRAGMA journal_mode=WAL;"
                "PRAGMA synchronous=NORMAL;"
                "PRAGMA busy_timeout=5000;"
            ),
            "transaction_mode": "IMMEDIATE",
        },
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Użytkownicy i bezpieczeństwo ---------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Automatyczne wylogowanie po 60 minutach bezczynności (licznik odnawia każde kliknięcie).
SESSION_COOKIE_AGE = 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # HTMX odczytuje token z szablonu, nie z ciasteczka
X_FRAME_OPTIONS = "DENY"

# --- Język, czas, formaty -----------------------------------------------------------------
LANGUAGE_CODE = "pl"
LANGUAGES = [("pl", "Polski")]
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True
FORMAT_MODULE_PATH = ["config.formats"]

# --- Pliki statyczne (Bootstrap, HTMX — lokalnie, bez CDN) --------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = DATA_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Skany umów i pełnomocnictw — poza projektem, pobierane tylko przez widok sprawdzający uprawnienia
# (celowo bez MEDIA_URL: plików nie da się otworzyć bezpośrednim adresem).
MEDIA_ROOT = DATA_DIR / "zalaczniki"
MAX_SCAN_SIZE = 15 * 1024 * 1024

# Pliki tymczasowe importu (zawierają dane klientów, więc też poza projektem).
IMPORT_TMP_DIR = DATA_DIR / "import_tmp"

MESSAGE_TAGS = {40: "danger"}  # messages.ERROR → klasa Bootstrapa "alert-danger"

# --- Serwer produkcyjny, kopie zapasowe, logi ------------------------------------------------
CRM_PORT = int(os.environ.get("CRM_PORT", "8000"))
# Folder na dysku zewnętrznym (USB), na który trafia kopia; pusty = tylko kopia lokalna.
BACKUP_EXTERNAL_DIR = os.environ.get("CRM_BACKUP_DIR", "").strip()
BACKUP_LOCAL_DIR = DATA_DIR / "kopie"
LOG_DIR = DATA_DIR / "logi"
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "crm.log",
            "maxBytes": 2 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "formatter": "plain",
        },
        # stdout, nie stderr — PowerShell 5.1 potrafi uznać tekst na stderr za błąd skryptu.
        "console": {"class": "logging.StreamHandler", "formatter": "plain", "stream": "ext://sys.stdout"},
    },
    "root": {"handlers": ["file", "console"], "level": "WARNING"},
    "loggers": {
        "crm": {"level": "INFO"},
        "waitress": {"level": "INFO"},
    },
}
