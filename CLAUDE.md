# CRM biura rachunkowego — instrukcje dla Claude

Lokalny CRM dla polskiego biura rachunkowego (6 osób, ok. 50 klientów). Aplikacja WWW działająca
na jednym komputerze z Windows w sieci biura.

- Wymagania: [spec.md](spec.md) — źródło prawdy o zakresie.
- Kolejność prac i status: [plan.md](plan.md).

## Z kim pracujesz

Właściciel biura **nie programuje**. Jest ekspertem od księgowości, nie od kodu.

- Pisz po polsku, prostym językiem. Terminy techniczne tłumacz jednym zdaniem przy pierwszym użyciu.
- Nie każ mu edytować kodu ani wybierać między rozwiązaniami technicznymi — decyzje techniczne
  podejmuj sam i krótko uzasadniaj. Pytaj o to, co wie tylko on: jak pracuje biuro, przepisy,
  nazewnictwo, priorytety.
- Polecenia do uruchomienia podawaj pojedynczo, gotowe do wklejenia w PowerShell, z informacją,
  czego się spodziewać.
- Po każdej zmianie powiedz, **jak to sprawdzić w przeglądarce** (adres, w co kliknąć, co ma być widać).
- W sprawach merytorycznych (terminy podatkowe, obowiązki) nie zgaduj: zaproponuj, oznacz jako
  „do weryfikacji” i poproś o potwierdzenie. Przepisy się zmieniają, a właściciel zna je lepiej.

## Sposób pracy

1. Pracuj etapami z plan.md. Nie zaczynaj kolejnego etapu bez potwierdzenia, że poprzedni działa.
2. Nie dodawaj funkcji spoza spec.md. Nowe pomysły zapisuj w plan.md (etap 8) i zapytaj.
3. Gdy ustalenia zmieniają zakres — najpierw zaktualizuj spec.md, potem kod.
4. Po zakończeniu pracy: uruchom testy, sprawdź zmianę w przeglądarce, odhacz pozycje w plan.md.
5. Commit po każdej działającej, sprawdzonej porcji pracy; komunikaty commitów po polsku.

## Technologia

- Python 3.11+, Django 5.2 LTS, SQLite (WAL).
- Interfejs: szablony Django + HTMX + Bootstrap 5. Bez Node, bez etapu budowania, bez SPA.
- Serwer: Waitress + WhiteNoise. Excel: openpyxl. Testy: pytest + pytest-django.
- Nie dodawaj nowych zależności bez wyraźnej potrzeby; każdą uzasadnij.

## Polecenia

Obowiązują od etapu 1 (po utworzeniu projektu). Aktualizuj tę sekcję, gdy coś się zmieni.

```powershell
py -3.11 -m venv .venv                                  # jednorazowo: utworzenie środowiska
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py runserver 8001     # wersja testowa (demo): http://localhost:8001
.\.venv\Scripts\python.exe manage.py migrate            # zastosowanie zmian w bazie
.\.venv\Scripts\python.exe manage.py seed_demo          # dane demonstracyjne (zmyślone)
.\.venv\Scripts\python.exe -m pytest                    # testy
```

Polecenia podajemy właścicielowi z pełną ścieżką `.\.venv\Scripts\python.exe` — nie wymaga to
aktywacji środowiska (którą PowerShell często blokuje).

- Konfiguracja komputera: plik `.env` (wzór: `.env.example`). Baza danych domyślnie w
  `%USERPROFILE%\crm-dane` (na komputerze deweloperskim: `crm-dane-dev`, ustawione w `.env`).
- Konta demo z `seed_demo`: loginy i hasło w `clients/management/commands/seed_demo.py`.
- Uprawnienia: `accounts/permissions.py` (`owner_required`) i `Client.objects.visible_to(user)` —
  każde zapytanie o klientów w widokach idzie przez `visible_to`.
- Dziennik zmian: `audit/services.py` (`snapshot` przed zmianą, `log_update` / `log_create` po).
- Terminy: `obligations/calendar.py` (święta, dni robocze — bez bazy) i `obligations/services.py`
  (dobór szablonów, wyliczanie dat, generowanie). Startowe szablony: migracja
  `obligations/migrations/0002_initial_templates.py`. Generowanie ręczne:
  `.\.venv\Scripts\python.exe manage.py generate_deadlines`.

### GitHub i wersja demo

- Repozytorium: `krysarch-beep/crm-biuro-rachunkowe` (publiczne — tym bardziej żadnych prawdziwych danych).
  Strona: https://krysarch-beep.github.io/crm-biuro-rachunkowe/ (GitHub Pages z folderu `docs/`).
- Demo w przeglądarce: `docs/demo` (Pyodide + `config/settings_demo.py` + `config/demo_bridge.py`).
  Po zmianach w kodzie aplikacji przebuduj: `.\.venv\Scripts\python.exe scripts\zbuduj_demo.py`
  i sprawdź lokalnie (`.claude/launch.json` → „demo-pages”, http://localhost:8002/demo/).

### Produkcja (od etapu 5)

Ten sam komputer jest serwerem biura, ale produkcja jest **oddzielona** od pracy deweloperskiej:

- **Port 8000 należy do produkcji.** Wersję testową uruchamiaj wyłącznie na porcie 8001
  (`.claude/launch.json`), inaczej zablokuje serwer biura i zmyli sprawdzanie instalacji.

- Folder roboczy (tu pracujemy): `C:\crm kurs`, baza demo `%USERPROFILE%\crm-dane-dev`.
- Produkcja: program `C:\crm-aplikacja` (klon Git tego repozytorium, gałąź `main`),
  dane `C:\crm-dane` (prawdziwa baza — **nie czytać i nie zmieniać bez wyraźnej prośby właściciela**).
- Na produkcję trafia tylko to, co jest zacommitowane w `main` — aktualizuje ją właściciel
  skryptem `scripts\aktualizuj.ps1` (sam robi kopię przed migracją). Nie commituj do `main`
  rzeczy niesprawdzonych.
- Serwer: `manage.py serve` (Waitress) w zadaniu Harmonogramu „CRM - serwer”; kopia:
  `manage.py backup` w zadaniu „CRM - kopia zapasowa”. Logi: `C:\crm-dane\logi\crm.log`.
- Instrukcja dla właściciela: `docs\instrukcja_wlasciciela.md` — aktualizuj przy zmianach skryptów.
- Skrypty `.ps1` zapisuj w UTF-8 **z BOM** (PowerShell 5.1 inaczej psuje polskie znaki).

## Struktura projektu (docelowa)

```
config/        ustawienia Django
accounts/      użytkownicy, role, nieobecności
clients/       kartoteka klientów, osoby kontaktowe, notatki, import/eksport
obligations/   szablony obowiązków, terminy, kalendarz dni wolnych
documents/     karty miesiąca, listy kontrolne, monity
tasks/         zadania ad hoc, pulpity
contracts/     umowy i pełnomocnictwa        (etap 6)
billing/       rozliczanie usług biura       (etap 7)
audit/         dziennik zmian
templates/  static/  scripts/  docs/
```

## Konwencje

- **Kod po angielsku, interfejs po polsku.** Nazwy modeli, pól, funkcji i plików — angielskie.
  Wszystko, co widzi użytkownik (etykiety, komunikaty, `verbose_name`) — polskie. Instrukcje
  w `docs/` — po polsku.
- Słownik pojęć (trzymaj się go konsekwentnie):

  | Po polsku (UI) | W kodzie |
  |---|---|
  | Klient | `Client` |
  | Opiekun / zastępca | `primary_owner` / `deputy` |
  | Szablon obowiązku | `ObligationTemplate` |
  | Obowiązek klienta | `ClientObligation` |
  | Termin | `Deadline` |
  | Karta miesiąca | `MonthlyRecord` |
  | Monit | `Reminder` |
  | Zadanie | `Task` |
  | Nieobecność | `Absence` |
  | Umowa / pełnomocnictwo | `Contract` / `PowerOfAttorney` |
  | Naliczenie | `Charge` |

- Daty w UI: `DD.MM.RRRR`; kwoty: `1 234,56 zł`; strefa czasowa `Europe/Warsaw`.
- Kwoty zawsze jako `Decimal`, nigdy `float`.
- Okres rozliczeniowy przechowuj jako rok + miesiąc (lub kwartał), nie jako tekst.
- Logika biznesowa (wyliczanie terminów, dobór obowiązków) w osobnych modułach `services.py`,
  nie w widokach ani szablonach — żeby dało się ją testować.
- Każda zmiana modelu = migracja w tym samym commicie.

## Zasady nienaruszalne

1. **Żadnych prawdziwych danych klientów w repozytorium, testach, przykładach ani w rozmowie.**
   Dane testowe są zawsze zmyślone (NIP-y z poprawną sumą kontrolną, ale fikcyjne).
2. **Baza, załączniki i kopie zapasowe leżą poza folderem projektu** i są w `.gitignore`.
   Nie czytaj i nie modyfikuj produkcyjnej bazy bez wyraźnej prośby właściciela.
3. **Aplikacja jest w pełni lokalna:** żadnych CDN, zewnętrznych API, czcionek z sieci,
   telemetrii, wysyłki e-maili. Biblioteki front-endowe trzymaj w `static/`.
4. **Uprawnienia sprawdzaj po stronie serwera** w każdym widoku. Ukrycie linku w menu to nie
   zabezpieczenie. Moduł rozliczeń i ustawienia — tylko rola Właściciel; pracownik widzi tylko
   klientów, których jest opiekunem lub zastępcą (filtruj każde zapytanie o klienta i jego dane);
   pokryj to testami.
5. **Niczego nie usuwaj trwale** z danych biznesowych — archiwizuj lub dezaktywuj. Każda zmiana
   danych klienta, terminu, dokumentów, umowy i naliczenia trafia do dziennika zmian.
6. **Logika terminów musi mieć testy:** przesunięcia na dni robocze, święta ruchome, przełom
   roku, kwartały, rok przestępny, generowanie bez duplikatów.
7. **Migracje na produkcji tylko po wykonaniu kopii zapasowej.**
8. Sekrety (np. `SECRET_KEY`) w pliku `.env` poza repozytorium.

## Czego nie robić

- Nie przebudowuj działających części „przy okazji”.
- Nie wprowadzaj Dockera, Reacta, PostgreSQL ani innych „poważniejszych” technologii — prostota
  utrzymania przez osobę nietechniczną jest ważniejsza.
- Nie traktuj załącznika A ze spec.md jako zweryfikowanej wiedzy podatkowej — to konfiguracja
  startowa zatwierdzana przez właściciela.
