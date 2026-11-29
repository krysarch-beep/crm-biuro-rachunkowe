# CRM biura rachunkowego

Lokalny CRM dla małego polskiego biura rachunkowego (6 osób, ok. 50 klientów). Aplikacja WWW
działa na jednym komputerze z Windows w sieci biura. Nie korzysta z internetu, chmury ani
zewnętrznych usług.

**Strona projektu:** https://krysarch-beep.github.io/crm-biuro-rachunkowe/

**Wersja demo w przeglądarce (logowanie, zmyślone dane):** https://krysarch-beep.github.io/crm-biuro-rachunkowe/demo/

## Co potrafi (wersja 1.0)

- **Kartoteka klientów:** profil podatkowy, osoby kontaktowe, notatki, import i eksport Excel.
- **Terminy i obowiązki:** terminy wyliczane z szablonów, z przesunięciem na dzień roboczy
  (święta, w tym ruchome). Widoki: „Mój dzień”, tabela terminów, lista.
- **Dokumenty od klientów:** karta miesiąca, lista kontrolna, monity i lista zaległych.
- **Zespół:** nieobecności i automatyczne zastępstwa, obciążenie pracą, przepinanie klientów,
  pulpit właściciela.
- **Umowy i pełnomocnictwa:** skany PDF, wygasające i brakujące pełnomocnictwa.
- **Rozliczanie usług biura** (tylko właściciel): stawki ryczałtu, naliczenia miesięczne,
  faktury wystawiane poza CRM, zaległości płatnicze, zestawienia.
- **Bezpieczeństwo:** pracownik widzi tylko swoich klientów. Uprawnienia są sprawdzane po
  stronie serwera, a każda zmiana trafia do dziennika zmian. Dane się archiwizuje, nie usuwa.
- **Kopie zapasowe:** codzienna kopia bazy z kontrolą spójności, rotacja, odtwarzanie.

## Technologia

Python 3.11, Django 5.2 LTS, SQLite (WAL), szablony Django + HTMX + Bootstrap 5 (pliki lokalne,
bez CDN), Waitress + WhiteNoise, openpyxl, pytest.

## Uruchomienie wersji testowej (dane zmyślone)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 8001
```

Potem otwórz http://localhost:8001. Konta demonstracyjne są opisane w
`clients/management/commands/seed_demo.py`.

Testy: `.\.venv\Scripts\python.exe -m pytest`

Wersja demo na GitHub Pages (`docs/demo`) uruchamia Django w przeglądarce (Pyodide). Po zmianach w kodzie
przebuduj ją: `.\.venv\Scripts\python.exe scripts\zbuduj_demo.py`

## Dokumentacja

- [spec.md](spec.md): wymagania
- [plan.md](plan.md): etapy i status
- [docs/instrukcja_wlasciciela.md](docs/instrukcja_wlasciciela.md): instalacja, kopie, aktualizacje
- [docs/sciaga_dla_zespolu.md](docs/sciaga_dla_zespolu.md): ściąga dla pracowników

W repozytorium nie ma żadnych prawdziwych danych klientów. Dane demonstracyjne i testowe są
zmyślone.
