"""Buduje pliki wersji demo dla GitHub Pages (docs/demo).

Uruchomienie (z folderu projektu):
    .\\.venv\\Scripts\\python.exe scripts\\zbuduj_demo.py

Tworzy:
- docs/demo/crm.zip   — kod aplikacji i szablony oraz pustą bazę po migracjach,
- docs/demo/static/   — kopia plików statycznych (Bootstrap, HTMX, CSS).
Dane demo (zmyślone) powstają dopiero w przeglądarce, przy każdym otwarciu strony.
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo"
APP_DIRS = ["accounts", "audit", "billing", "clients", "config", "contracts", "documents",
            "maintenance", "obligations", "tasks", "templates"]
SKIP_PARTS = {"__pycache__", "tests"}


def build_empty_db(tmp: Path) -> Path:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CRM_")}
    env.update(CRM_DATA_DIR=str(tmp), CRM_SECRET_KEY="build", DJANGO_SETTINGS_MODULE="config.settings")
    subprocess.run([sys.executable, "manage.py", "migrate", "-v", "0"], cwd=ROOT, env=env, check=True)
    db = tmp / "crm.sqlite3"
    con = sqlite3.connect(db)
    con.execute("PRAGMA journal_mode=DELETE")  # baza w przeglądarce nie obsługuje WAL
    con.execute("VACUUM")
    con.close()
    return db


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp_name:
        db = build_empty_db(Path(tmp_name))
        with zipfile.ZipFile(OUT / "crm.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(ROOT / "manage.py", "manage.py")
            for top in APP_DIRS:
                for path in sorted((ROOT / top).rglob("*")):
                    rel = path.relative_to(ROOT)
                    if path.is_file() and not SKIP_PARTS & set(rel.parts) and path.suffix != ".pyc":
                        zf.write(path, rel.as_posix())
            zf.write(db, "_demo/empty.sqlite3")

    static_out = OUT / "static"
    if static_out.exists():
        shutil.rmtree(static_out)
    shutil.copytree(ROOT / "static", static_out)
    size = (OUT / "crm.zip").stat().st_size // 1024
    print(f"Gotowe: docs/demo/crm.zip ({size} KB) i docs/demo/static/")


if __name__ == "__main__":
    main()
