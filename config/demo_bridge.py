"""Most między stroną demo (JavaScript w przeglądarce) a Django uruchomionym w Pyodide.

Strona demo przechwytuje każde żądanie ramki z aplikacją (Service Worker) i przekazuje je
tutaj; ta funkcja buduje środowisko WSGI, wywołuje Django i zwraca odpowiedź. Ciasteczka
(sesja, CSRF, komunikaty) trzymamy sami, bo przeglądarka nie zapisuje ciasteczek
z odpowiedzi tworzonych przez Service Worker.
"""

import io
import os
import shutil
import sys
from http.cookies import SimpleCookie
from urllib.parse import unquote_to_bytes

_app = None
_cookies: dict[str, str] = {}
SCRIPT_NAME = ""
HOST = "localhost"


def start(script_name: str, host: str, empty_db: str) -> None:
    """Przygotowuje bazę (pustą, po migracjach), uruchamia Django i wczytuje dane demo."""
    global _app, SCRIPT_NAME, HOST
    SCRIPT_NAME = script_name.rstrip("/")
    HOST = host
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_demo")
    data_dir = os.environ.get("CRM_DATA_DIR", "/data")
    os.makedirs(data_dir, exist_ok=True)
    shutil.copyfile(empty_db, os.path.join(data_dir, "crm.sqlite3"))

    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application

    _app = get_wsgi_application()
    call_command("migrate", verbosity=0)  # na wypadek nowszych migracji niż w gotowej bazie
    call_command("seed_demo", force=True, verbosity=0)


def demo_accounts() -> list[list[str]]:
    from clients.management.commands.seed_demo import DEMO_PASSWORD, DEMO_USERS
    from accounts.models import Role

    labels = dict(Role.choices)
    return [[username, f"{first} {last}", str(labels.get(role, role)), DEMO_PASSWORD]
            for username, first, last, role in DEMO_USERS]


def reset_cookies() -> None:
    """Wylogowanie „na skróty” (np. przy przełączaniu konta demo)."""
    _cookies.clear()


def _remember_cookie(header_value: str) -> None:
    jar = SimpleCookie()
    jar.load(header_value)
    for name, morsel in jar.items():
        expired = morsel["max-age"] == "0" or "1970" in morsel["expires"]
        if expired or morsel.value == "":
            _cookies.pop(name, None)
        else:
            _cookies[name] = morsel.value


def handle(method: str, url_path: str, query: str, headers, body) -> dict:
    """Obsługuje jedno żądanie. `headers` to lista par [nazwa, wartość], `body` to bajty."""
    path = url_path[len(SCRIPT_NAME):] if url_path.startswith(SCRIPT_NAME) else url_path
    body = body.to_bytes() if hasattr(body, "to_bytes") else bytes(body or b"")
    environ = {
        "REQUEST_METHOD": method.upper(),
        "SCRIPT_NAME": SCRIPT_NAME,
        "PATH_INFO": unquote_to_bytes(path or "/").decode("latin-1"),
        "QUERY_STRING": query.lstrip("?"),
        "SERVER_NAME": "demo",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": sys.stderr,
        "wsgi.multithread": False,
        "wsgi.multiprocess": False,
        "wsgi.run_once": False,
    }
    for name, value in headers:
        key = name.upper().replace("-", "_")
        # Origin/Referer pomijamy: w demo cała komunikacja jest lokalna, CSRF chroni token.
        if key in {"COOKIE", "HOST", "ORIGIN", "REFERER", "CONTENT_LENGTH"}:
            continue
        if key == "CONTENT_TYPE":
            environ["CONTENT_TYPE"] = value
        else:
            environ[f"HTTP_{key}"] = value
    environ["HTTP_HOST"] = HOST
    if _cookies:
        environ["HTTP_COOKIE"] = "; ".join(f"{k}={v}" for k, v in _cookies.items())

    result: dict = {}

    def start_response(status, response_headers, exc_info=None):
        result["status"] = int(status.split(" ", 1)[0])
        result["headers"] = response_headers

    chunks = _app(environ, start_response)
    try:
        data = b"".join(chunks)
    finally:
        if hasattr(chunks, "close"):
            chunks.close()

    out_headers = []
    for name, value in result["headers"]:
        if name.lower() == "set-cookie":
            _remember_cookie(value)
        elif name.lower() not in {"x-frame-options", "content-length"}:
            out_headers.append([name, value])
    return {"status": result["status"], "headers": out_headers, "body": data}
