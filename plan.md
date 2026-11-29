# Plan działania: CRM dla biura rachunkowego

Dokument roboczy. Zakres i wymagania opisuje [spec.md](spec.md); zasady pracy z Claude — [CLAUDE.md](CLAUDE.md).
Status etapów aktualizujemy tutaj po każdej sesji.

## Zasady prowadzenia projektu

- **Mały krok → działająca wersja → test na żywo.** Każdy etap kończy się czymś, co można
  kliknąć w przeglądarce i sprawdzić na przykładowych danych.
- **Najpierw MVP w biurze, potem dodatki.** Wdrożenie (etap 5) jest przed umowami i rozliczeniami —
  zespół ma zacząć korzystać jak najwcześniej, a jego uwagi kształtują dalsze etapy.
- **Prawdziwe dane klientów trafiają do systemu dopiero w etapie 5**, na komputerze-serwerze.
  Do tego czasu pracujemy na danych zmyślonych.
- **Jedna sesja z Claude = jeden etap lub jego część.** Na początku sesji: „Pracujemy nad
  etapem N z plan.md”.

## Przegląd etapów

| Etap | Co powstaje | Status |
|---|---|---|
| 0 | Przygotowanie: decyzje, przykładowy Excel, repozytorium | ✔ |
| 1 | Fundament: logowanie, role, kartoteka klientów, import z Excela | ✔ |
| 2 | Terminy i obowiązki + pulpit „mój dzień” | ✔ |
| 3 | Dokumenty od klientów | ✔ |
| 4 | Zespół: zastępstwa, obciążenie, zadania ad hoc, pulpit właściciela | ✔ |
| 5 | **Wdrożenie w biurze** i pilotaż (1 pełny miesiąc) | ◐ (przygotowane; instalacja odłożona) |
| 6 | Umowy i pełnomocnictwa | ✔ |
| 7 | Rozliczanie usług biura | ✔ |
| 8 | Przegląd po 3 miesiącach, decyzja o dalszym rozwoju | ☐ |

---

## Etap 0 — Przygotowanie

Po stronie właściciela:

- [x] Przeczytać [spec.md](spec.md), potwierdzić założenia i odpowiedzieć na pytania otwarte
      (rozdział 9) — odpowiedzi z 2026-11-29; spec.md v0.2 zaakceptowany.
- [x] ~~Przygotować przykładowy arkusz Excel~~ — biuro nie ma ustalonego układu; CRM dostarczy
      własny szablon kolumn (etap 1).
- [x] Zweryfikować listę szablonów obowiązków (załącznik A w spec.md) — zaakceptowana 2026-11-29;
      zamknięcie miesiąca do 10. dnia następnego miesiąca.
- [x] Wskazać komputer-serwer. Miejsce na kopie zapasowe — **przeniesione: decyzja do etapu 5.**

Po stronie Claude:

- [x] Założyć repozytorium Git w folderze projektu i plik `.gitignore`.
- [x] Zaktualizować spec.md po odpowiedziach właściciela (v0.2).

Stan narzędzi na komputerze roboczym (sprawdzone 2026-11-29): Python 3.11.9 ✔, Git 2.54 ✔ —
nic nie trzeba doinstalowywać.

**Gotowe, gdy:** spec.md jest zaakceptowany, a pytania otwarte mają odpowiedzi.

## Etap 1 — Fundament i kartoteka klientów

- [x] Szkielet projektu Django, polska lokalizacja, układ strony z menu.
- [x] Logowanie, role Właściciel / Pracownik, zarządzanie użytkownikami.
- [x] Klient: dane, profil podatkowy, opiekun i zastępca, osoby kontaktowe, notatki.
- [x] Lista klientów z wyszukiwaniem i filtrami; karta klienta z zakładkami.
- [x] Walidacja NIP; ochrona przed duplikatami.
- [x] Import klientów z Excela (podgląd → błędy → zapis) i eksport listy do Excela.
- [x] Dziennik zmian.
- [x] Skrypt z danymi demonstracyjnymi (zmyśleni klienci i użytkownicy).

**Gotowe, gdy:** właściciel loguje się, importuje przykładowy Excel, przegląda i edytuje klientów;
pracownik nie wchodzi do ustawień.

Stan 2026-11-29: wszystkie pozycje zrobione, 62 testy automatyczne przechodzą, sprawdzone
w przeglądarce na danych demo. Sprawdzone i zaakceptowane przez właściciela 2026-11-29.

## Etap 2 — Terminy i obowiązki

- [x] Kalendarz dni wolnych (polskie święta stałe i ruchome) + przesuwanie terminów.
- [x] Szablony obowiązków z warunkami przypisania; wgranie zestawu startowego.
- [x] Propozycja obowiązków dla klienta na podstawie profilu + ręczna korekta.
- [x] Generowanie terminów (bez duplikatów, z wyprzedzeniem) — automatycznie i na żądanie.
- [x] Widok tabelaryczny „klienci × obowiązki” za miesiąc, zmiana statusu jednym kliknięciem.
- [x] Widok listy z filtrami; pulpit „mój dzień”: zaległe / dziś / 7 dni.
- [x] Testy automatyczne logiki dat (koniec roku, święta, kwartały, rok przestępny).

**Gotowe, gdy:** dla zmyślonych klientów różnych typów (JDG KPiR, JDG ryczałt, sp. z o.o.,
fundacja) terminy na 3 miesiące zgadzają się z ręcznym wyliczeniem właściciela.

Stan 2026-11-29: wszystkie pozycje zrobione, 105 testów automatycznych przechodzi, sprawdzone
w przeglądarce na danych demo. Terminy zgodne z wyliczeniem właściciela — zaakceptowane 2026-11-29.

## Etap 3 — Dokumenty od klientów

- [x] Lista kontrolna oczekiwanych dokumentów per klient (z szablonami domyślnymi wg typu).
- [x] Karta miesiąca: status dokumentów, daty wpływu, KSeF, status księgowania.
- [x] Rejestr monitów (ręczne wpisy).
- [x] Tabela „klienci × miesiące”; lista „po terminie dostarczenia”.
- [x] Zbiorcza lista braków klienta do skopiowania.
- [x] Dokumenty na pulpicie „mój dzień”.

**Gotowe, gdy:** w 2 minuty da się ustalić, którzy klienci nie dostarczyli dokumentów za
bieżący miesiąc i czego konkretnie brakuje.

Stan 2026-11-29: wszystkie pozycje zrobione, 123 testy automatyczne przechodzą, sprawdzone
w przeglądarce na danych demo. Zaakceptowane przez właściciela 2026-11-29.

## Etap 4 — Zespół

- [x] Nieobecności i zastępstwa (terminy widoczne u zastępcy).
- [x] Zestawienie obciążenia pracowników.
- [x] Zadania ad hoc.
- [x] Masowe przepisanie klientów na innego opiekuna.
- [x] Pulpit właściciela.

**Gotowe, gdy:** spełnione są kryteria akceptacji MVP 1–6 ze spec.md (na danych zmyślonych).

Stan 2026-11-29: wszystkie pozycje zrobione, 145 testów automatycznych przechodzi (w tym kryteria
MVP 5 i 6), sprawdzone w przeglądarce. Zaakceptowane przez właściciela 2026-11-29.

## Etap 5 — Wdrożenie w biurze i pilotaż

Ustalenia (2026-11-29): serwerem jest komputer DESKTOP-5G8F3A6 (ten, na którym trwają prace),
kopie na dysk USB, komputer wyłączany po pracy → kopia codziennie o 15:00 i 10 min po starcie.

Po stronie Claude (gotowe, sprawdzone próbą na danych testowych):

- [x] Skrypt instalacyjny `scripts/instaluj.ps1` (Waitress + WhiteNoise, autostart w Harmonogramie zadań).
- [x] Reguła zapory tylko dla sieci prywatnej (w skrypcie) + kontrola profilu sieci.
- [x] Kopia zapasowa (lokalnie + USB, spójność, retencja 30 dni / 12 miesięcy, kopia programu)
      i odtwarzanie (`scripts/odtworz_kopie.ps1`, tryb próbny `-TylkoSprawdz`); stan kopii na pulpicie właściciela.
- [x] Instrukcja dla właściciela: [docs/instrukcja_wlasciciela.md](docs/instrukcja_wlasciciela.md).
- [x] Jednostronicowa ściąga: [docs/sciaga_dla_zespolu.md](docs/sciaga_dla_zespolu.md).

Po stronie właściciela:

Poniższe punkty czekają na instalację (patrz backlog):

- [ ] Konta pracowników, import prawdziwych klientów, zatwierdzenie obowiązków dla każdego klienta.
- [ ] Krótkie szkolenie zespołu (ok. 1 godz.) na podstawie ściągi.
- [ ] **Pilotaż: jeden pełny miesiąc równolegle z dotychczasowym Excelem.**
- [ ] Zebranie uwag zespołu → lista poprawek → poprawki.

**Gotowe, gdy:** spełnione są wszystkie kryteria akceptacji MVP, a zespół po pilotażu decyduje
się odstawić arkusze.

### Backlog etapu 5 (odłożone decyzją właściciela 2026-11-29)

- [ ] **Instalacja na serwerze** (odłożona 2026-11-29): uruchomienie jako administrator
      `scripts\instaluj.ps1` z zapisem przebiegu do `C:\crm kurs\instalacja.log` (polecenie —
      rozdział 1 instrukcji właściciela); sprawdzenie dostępu z 6 stanowisk i autostartu.
      Bez niej nie ruszą konta pracowników, import klientów, szkolenie ani pilotaż.

Do zrobienia przed końcem pilotażu — bez tego nie jest spełnione kryterium MVP nr 8:

- [ ] Dysk USB przeznaczony tylko na kopie (obecny dysk E: to pendrive instalacyjny Windows)
      i podpięcie go do kopii (prosty skrypt ustawiający dysk — przygotuje Claude, bez edycji plików).
- [ ] **Próbne odtworzenie** kopii na serwerze (`odtworz_kopie.ps1 -TylkoSprawdz`).

Do tego czasu kopie robią się automatycznie **tylko na dysk C:** tego komputera — chronią przed
pomyłką w danych, ale nie przed awarią lub kradzieżą komputera. Pulpit właściciela pokazuje
żółte ostrzeżenie, dopóki dysk USB nie jest podpięty.

## Etap 6 — Umowy i pełnomocnictwa

- [x] Rejestr umów z aneksami i skanami.
- [x] Rejestr pełnomocnictw i uprawnień (UPL-1, PPS-1, ZUS PEL, KSeF, podpisy).
- [x] Alerty 60/30 dni na pulpitach; widok braków.
- [x] Lista pełnomocnictw pracownika (na wypadek odejścia).

Stan 2026-11-29: wszystkie pozycje zrobione (zrobione na danych demo — instalacja w biurze odłożona),
169 testów automatycznych przechodzi, sprawdzone w przeglądarce. Zaakceptowane przez właściciela 2026-11-29.

## Etap 7 — Rozliczanie usług biura

- [x] Stawki ryczałtu z historią; comiesięczne naliczenia; pozycje jednorazowe.
- [x] Statusy: do zafakturowania → zafakturowano → zapłacono / po terminie.
- [x] Zestawienia i eksport; należności na pulpicie właściciela.
- [x] Test uprawnień: pracownik nie widzi niczego z tego modułu.

Stan 2026-11-29: wszystkie pozycje zrobione (na danych demo), 181 testów automatycznych przechodzi
(w tym brak dostępu pracownika do modułu), sprawdzone w przeglądarce. Zaakceptowane przez właściciela 2026-11-29.

## Wersja 1.0 na GitHub (2026-11-29, na prośbę właściciela)

- [x] Publiczne repozytorium `krysarch-beep/crm-biuro-rachunkowe`, wydanie v1.0, strona GitHub Pages (`docs/`).
- [x] Wersja demo w przeglądarce (`docs/demo`): Django uruchamiane w Pyodide, zmyślone dane z `seed_demo`,
  szybkie logowanie kontami demo. To tylko pokaz, nie wersja biurowa. Pobiera Pythona i Django z internetu
  (CDN jsDelivr, PyPI), więc zasada „pełnej lokalności” jej nie dotyczy. Dane istnieją wyłącznie
  w przeglądarce odwiedzającego. Po zmianach w kodzie trzeba ją przebudować: `scripts\zbuduj_demo.py`.

## Etap 8 — Przegląd i dalszy rozwój

Po 3 miesiącach pracy: co działa, co przeszkadza, co dodać. Kandydaci (dziś poza zakresem):

- poranne e-maile z zadaniami dla zespołu, monity e-mail do klientów,
- integracja z KSeF (automatyczne oznaczanie pobrania faktur),
- rejestracja czasu pracy i rentowność klientów,
- lejek pozyskiwania klientów i lista kontrolna wdrożenia nowego klienta,
- dostęp zdalny (VPN).

---

## Ryzyka

| Ryzyko | Jak ograniczamy |
|---|---|
| Zespół nie przyjmie narzędzia i wróci do Excela | Widok tabelaryczny podobny do arkusza; wczesne wdrożenie; pilotaż z zebraniem uwag |
| Błędny termin w szablonie → przeoczony obowiązek | Właściciel zatwierdza każdy szablon; testy logiki dat; miesiąc pracy równoległej |
| Utrata danych (awaria dysku, błąd) | Codzienna kopia na inny nośnik, przetestowane odtworzenie, dziennik zmian |
| Wyciek danych osobowych | Konta imienne, brak dostępu z internetu, szyfrowanie dysku i kopii, dane poza repozytorium |
| Zależność od jednej osoby i jednego komputera | Instrukcje po polsku, skrypty instalacji i odtworzenia, kod w Git |
| Zmiany przepisów | Szablony edytowalne w ustawieniach, przegląd raz w roku (grudzień) |
| Rozrost zakresu w trakcie | Lista „poza zakresem” w spec.md; nowe pomysły trafiają do etapu 8 |
