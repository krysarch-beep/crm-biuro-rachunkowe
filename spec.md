# Specyfikacja: lokalny CRM dla biura rachunkowego

Wersja 0.2 · 2026-11-29 · status: zaakceptowana przez właściciela biura

## 1. Cel i kontekst

Biuro rachunkowe w Polsce: 6 osób, ok. 50 klientów. Dziś terminy, dokumenty i podział
klientów są pilnowane w arkuszach Excel, kalendarzu/poczcie oraz „na papierze i w pamięci”.
Skutek: brak jednego miejsca, w którym widać, co jest zrobione, co zaległe i kto za co odpowiada.

CRM ma być jednym, wspólnym źródłem prawdy o tym:

1. jakie obowiązki i terminy ma każdy klient i czy zostały wykonane,
2. czy klient dostarczył dokumenty za dany miesiąc i czego brakuje,
3. kto jest opiekunem klienta, kto go zastępuje i jak obciążony jest zespół.

W drugiej kolejności: rejestr umów i pełnomocnictw oraz rozliczanie usług biura.

### Miary sukcesu

- Zespół przestaje prowadzić równoległe arkusze Excel do terminów i dokumentów.
- Każdy pracownik rano widzi na jednym ekranie: zaległe, na dziś, na najbliższe 7 dni.
- Właściciel w 1 minutę odpowiada na pytania: „co jest zaległe?”, „kto nie dostarczył
  dokumentów?”, „kto ma za dużo klientów?”.
- Nieobecność pracownika nie powoduje przeoczenia terminu (zastępstwa).

## 2. Użytkownicy i uprawnienia

| Rola | Kto | Uprawnienia |
|---|---|---|
| Właściciel | 1 osoba (bez zastępcy w tej roli) | Wszystko, w tym: wszyscy klienci, dodawanie klientów i przydział opiekuna/zastępcy, rozliczenia usług, użytkownicy, szablony obowiązków, ustawienia, import/eksport, dziennik zmian |
| Pracownik | 5 osób | Widzi **tylko swoich klientów** (jest ich opiekunem lub zastępcą) wraz z ich terminami, dokumentami, umowami i pełnomocnictwami; edytuje ich dane operacyjne. **Nie widzi** innych klientów, modułu rozliczeń usług ani ustawień |

- Każdy loguje się własnym kontem (login + hasło). Brak kont współdzielonych.
- **Widoczność klientów:** pracownik widzi klienta wyłącznie wtedy, gdy jest jego opiekunem
  głównym lub zastępcą. Pozostałych klientów nie ma na żadnej liście, w wyszukiwarce ani
  pod adresem wpisanym ręcznie. Właściciel widzi wszystkich.
- **Nowych klientów dodaje tylko właściciel** i tylko on przydziela/zmienia opiekuna i zastępcę.
  Pracownik edytuje pozostałe dane swoich klientów.
- Pracownik nie może trwale usuwać klientów ani terminów (tylko archiwizacja / „nie dotyczy”).

## 3. Zakres

### W zakresie (MVP — etapy 1–5)

- Kartoteka klientów (minimum potrzebne do terminów, dokumentów i podziału pracy).
- Terminy i obowiązki generowane z szablonów.
- Miesięczny status dokumentów od klientów.
- Podział pracy: opiekunowie, zastępstwa, obciążenie, zadania ad hoc.
- Pulpit „mój dzień” i pulpit właściciela.
- Import danych startowych z Excela, eksport list do Excela.
- Kopie zapasowe i dziennik zmian.

### W zakresie (po wdrożeniu — etapy 6–7)

- Rejestr umów i pełnomocnictw z alertami o wygasaniu.
- Rozliczanie usług biura (stały ryczałt miesięczny + kontrola płatności).

### Poza zakresem (świadomie)

- Wysyłka e-maili/SMS (do zespołu i do klientów) — powiadomienia tylko w aplikacji.
- Integracja z KSeF, bankiem, e-Urzędem Skarbowym, PUE ZUS. Biuro nie używa programu
  księgowego, więc nie planujemy importu/eksportu do takiego programu.
- Wystawianie faktur — faktury za usługi biura powstają poza CRM; CRM tylko śledzi,
  co zafakturować i czy zapłacono.
- Kadry i płace klientów (biuro ich nie prowadzi) — brak szablonów typu PIT-11, PIT-4R, listy płac.
- Lejek sprzedażowy, rejestracja czasu pracy i rentowność klientów.
- Portal dla klientów, dostęp spoza sieci biura, aplikacja mobilna.
- Przechowywanie dokumentów księgowych klientów (faktur, wyciągów). CRM przechowuje
  wyłącznie statusy oraz skany umów/pełnomocnictw.

## 4. Moduły i wymagania funkcjonalne

### 4.1 Kartoteka klientów

Dane klienta:

- **Identyfikacja:** nazwa pełna i skrócona, NIP (walidacja sumy kontrolnej), REGON, KRS (opcjonalnie),
  adres, status (aktywny / zawieszony / zakończona współpraca), data rozpoczęcia współpracy.
- **Profil podatkowy** (steruje doborem obowiązków):
  - forma prawna: JDG / spółka z o.o. / inna spółka / fundacja / stowarzyszenie / inne,
  - ewidencja: KPiR / ryczałt ewidencjonowany / pełne księgi,
  - podatek dochodowy: PIT skala / PIT liniowy / ryczałt / CIT / CIT estoński / zwolniony,
  - zaliczki: miesięczne / kwartalne / uproszczone / brak,
  - VAT: czynny miesięczny (JPK_V7M) / czynny kwartalny (JPK_V7K) / zwolniony,
  - VAT-UE: tak / nie,
  - OSS: tak / nie; IOSS: tak / nie,
  - ZUS: termin płatności (15. lub 20. dnia miesiąca) / nie dotyczy,
  - rok obrotowy: kalendarzowy lub inny (miesiąc końca roku),
  - dla fundacji i stowarzyszeń: status OPP (tak / nie), działalność gospodarcza (tak / nie).
- **Obsługa:** opiekun główny, zastępca, kanał dostarczania dokumentów (e-mail/skany, KSeF, oba),
  umówiony dzień dostarczenia dokumentów (np. do 10. dnia miesiąca).
- **Osoby kontaktowe:** imię i nazwisko, rola, telefon, e-mail (wiele na klienta).
- **Notatki:** proste notatki z datą i autorem (ustalenia, nietypowe sytuacje).

Funkcje: lista z wyszukiwaniem (nazwa, NIP) i filtrami (opiekun, forma prawna, ewidencja, status) —
pracownik widzi na niej tylko swoich klientów (rozdz. 2);
karta klienta z zakładkami: Dane · Terminy · Dokumenty · Umowy i pełnomocnictwa · Rozliczenia
(tylko właściciel) · Notatki · Historia zmian.

### 4.2 Terminy i obowiązki

**Szablon obowiązku** (zarządza właściciel): nazwa, cykl (miesięczny / kwartalny / roczny),
reguła terminu (np. „25. dzień miesiąca po okresie”), czy przesuwać termin na najbliższy dzień
roboczy, warunki przypisania według profilu klienta.

**Obowiązek klienta:** przypisanie szablonu do klienta. System **proponuje** zestaw na podstawie
profilu podatkowego, a pracownik go zatwierdza i może ręcznie dodać/wyłączyć pozycje.

**Termin (zadanie):** konkretne wystąpienie obowiązku za okres, np. „JPK_V7M za 10/2026 — do
25.11.2026”. Pola: klient, okres, termin, osoba odpowiedzialna (domyślnie opiekun), status,
kto i kiedy wykonał, komentarz.

Statusy: `do zrobienia` → `w toku` → `zrobione`; dodatkowo `czeka na klienta` i `nie dotyczy`.

Wymagania:

- Terminy na kolejny miesiąc generują się automatycznie (z wyprzedzeniem min. 2 miesięcy);
  generowanie jest idempotentne — nie tworzy duplikatów.
- Zmiana profilu klienta lub szablonu wpływa tylko na przyszłe, niewykonane terminy.
- Jeżeli termin wypada w sobotę, niedzielę lub święto ustawowe, przesuwa się na następny dzień
  roboczy (o ile szablon ma włączone przesuwanie). Kalendarz świąt polskich wbudowany, w tym
  święta ruchome oraz 24 grudnia (dzień wolny od 2025 r.); właściciel może dodać dzień wolny ręcznie.
- **Widok tabelaryczny** „klienci × obowiązki” za wybrany miesiąc — odpowiednik dzisiejszego
  arkusza Excel: kolorowe komórki ze statusem, zmiana statusu jednym kliknięciem.
- Widok listy z filtrami: pracownik, klient, typ obowiązku, status, zakres dat.
- Zaległy termin jest wyraźnie oznaczony i nie znika z pulpitu, dopóki nie zostanie zamknięty.

Startowy zestaw szablonów — patrz załącznik A.

Doprecyzowanie działania (etap 2):

- **Reguła terminu** = „N miesięcy po końcu okresu, dzień D” (D = 31 oznacza ostatni dzień miesiąca,
  np. 30 lutego → 28/29 lutego). Opcjonalny wyjątek dla ostatniego okresu roku (np. ryczałt za
  grudzień / IV kwartał — do końca lutego).
- Okresy: miesiąc, kwartał kalendarzowy, rok. Okres roczny kończy się w miesiącu końca roku
  obrotowego klienta (dla roku kalendarzowego — w grudniu).
- Zaliczki miesięczne i kwartalne to osobne szablony (z warunkiem „zaliczki: miesięczne/kwartalne”).
- Terminy generują się automatycznie raz dziennie (przy pierwszym otwarciu aplikacji) na bieżący
  i dwa kolejne miesiące; właściciel może też uruchomić generowanie przyciskiem.
- Wyłączenie obowiązku klienta nie usuwa terminów — przyszłe niezamknięte terminy dostają status
  `nie dotyczy`. Zmiana reguły w szablonie przelicza daty niezamkniętych terminów od dziś.
- Tabela „klienci × obowiązki” pokazuje terminy przypadające w wybranym miesiącu (wg daty terminu).

### 4.3 Dokumenty od klientów

Dla każdego aktywnego klienta i miesiąca istnieje **karta miesiąca**:

- status dokumentów: `brak` / `częściowe` / `komplet`,
- data wpływu (pierwszego i kompletu),
- lista kontrolna pozycji, których oczekujemy od klienta — konfigurowana per klient
  (np. wyciągi bankowe, faktury kosztowe spoza KSeF, raporty kasowe, umowy, potwierdzenia
  zapłaty ZUS/podatków); każda pozycja: dostarczono / brak / nie dotyczy,
- „Pobrano z KSeF” (tak/nie + data) — dla klientów korzystających z KSeF,
- rejestr monitów: kiedy i kto przypomniał klientowi, jakim kanałem (telefon / e-mail) — wpis
  ręczny, system niczego nie wysyła,
- status księgowania miesiąca: `nie rozpoczęto` / `w toku` / `zaksięgowano` / `zamknięto`.

Widoki:

- tabela „klienci × miesiące” (ostatnie 6–12 miesięcy) z kolorowym statusem,
- lista „po terminie dostarczenia” — klienci, którzy minęli umówiony dzień i nie mają kompletu,
- zbiorcza lista braków dla klienta (do skopiowania do e-maila pisanego ręcznie).

Doprecyzowanie działania (etap 3):

- Dokumenty za miesiąc M zbieramy w miesiącu M+1; umówiony dzień dostarczenia liczy się
  w miesiącu M+1 (np. „do 10.” → dokumenty za październik do 10 listopada). Bieżący okres
  zbierania = poprzedni miesiąc. Potwierdzone przez właściciela 2026-11-29.
- Karty miesiąca zakładają się automatycznie dla aktywnych klientów za bieżący okres zbierania;
  starsze można założyć ręcznie z tabeli.
- Status dokumentów wynika z listy kontrolnej (wszystkie dostarczone = komplet, część = częściowe);
  pozycje „nie dotyczy” są pomijane. Klient bez listy kontrolnej — status ustawia się ręcznie.
- Klient bez umówionego dnia dostarczenia nie trafia na listę „po terminie”.
- Domyślna lista dokumentów (Ustawienia → Domyślna lista dokumentów) to propozycja startowa
  do weryfikacji przez właściciela.

### 4.4 Podział pracy w zespole

- Każdy klient ma opiekuna głównego i zastępcę.
- **Zastępstwo/nieobecność:** właściciel lub pracownik wpisuje okres nieobecności; terminy
  nieobecnego w tym okresie pokazują się na pulpicie zastępcy (z oznaczeniem „zastępstwo”).
  Zastępca ma stały dostęp do klientów, których jest zastępcą (rozdz. 2), więc nieobecność
  nie wymaga nadawania dodatkowych uprawnień.
- **Obciążenie:** zestawienie per pracownik — liczba klientów (z podziałem na KPiR / ryczałt /
  pełne księgi), liczba otwartych i zaległych terminów, terminy w najbliższych 7 dniach.
- **Zadania ad hoc:** dowolne zadanie z terminem, przypisane do osoby, opcjonalnie powiązane
  z klientem (np. „Odpowiedzieć na wezwanie US”, „Zmiana formy opodatkowania — złożyć do 20.02”).
  Zadanie przypisane osobie spoza opiekuna/zastępcy klienta jest dla niej widoczne, ale nie
  daje dostępu do karty klienta.
- Masowe przepisanie klientów na innego opiekuna (np. przy odejściu pracownika) — tylko właściciel.

Doprecyzowanie działania (etap 4):

- Termin lub zadanie nieobecnej osoby trafia do zastępcy klienta (a gdy nieobecny jest sam
  zastępca — do opiekuna), jeśli przypada w czasie nieobecności albo jest zaległy, a osoba jest
  nieobecna dziś. Zadania bez klienta nie są przekazywane (widzi je właściciel na swoim pulpicie).
- Pracownik wpisuje tylko własną nieobecność; właściciel — dowolną. Nieobecności się nie usuwa,
  tylko odwołuje.
- Zadań ad hoc się nie usuwa — niepotrzebne oznacza się jako „anulowane”.
- Obciążenie, pulpit właściciela i masowe przepisanie klientów — tylko właściciel.

### 4.5 Pulpit

**Mój dzień (każdy użytkownik):**

- zaległe · na dziś · najbliższe 7 dni (terminy + zadania ad hoc, własne i w zastępstwie),
- moi klienci bez kompletu dokumentów po umówionym dniu,
- szybka zmiana statusu bez opuszczania pulpitu.

**Pulpit właściciela (dodatkowo):**

- zaległe w całym biurze, pogrupowane według pracownika,
- obciążenie zespołu,
- wygasające umowy i pełnomocnictwa (30/60 dni) — od etapu 6,
- nieopłacone należności za usługi — od etapu 7.

### 4.6 Umowy i pełnomocnictwa (etap 6)

- **Umowy z klientami:** rodzaj, data zawarcia, okres obowiązywania (określony/nieokreślony),
  okres wypowiedzenia, aneksy, skan (PDF), uwagi.
- **Pełnomocnictwa i uprawnienia:** typ (UPL-1, PPS-1, PPO-1, ZUS PEL, uprawnienia w KSeF,
  certyfikat KSeF, podpis kwalifikowany klienta, inne), kto jest pełnomocnikiem (pracownik
  biura), data złożenia, data ważności (lub bezterminowo), status (aktywne / wygasłe /
  odwołane), skan.
- Alerty: pozycje wygasające w ciągu 60 i 30 dni — na pulpicie właściciela i opiekuna.
- Kontrola przy odejściu pracownika: lista pełnomocnictw, w których jest pełnomocnikiem.
- Widok braków: klienci bez aktywnej umowy lub bez UPL-1.

Doprecyzowanie działania (etap 6):

- Umów i pełnomocnictw się nie usuwa: umowę kończy data rozwiązania, pełnomocnictwo — data
  odwołania. Status „wygasłe” wynika z daty ważności.
- Skany tylko w PDF (sprawdzana zawartość pliku), do 15 MB; przechowywane poza programem,
  otwierane wyłącznie przez osoby z dostępem do klienta. Zastąpiony skan nie jest kasowany.
- Alerty 60/30 dni: na pulpicie właściciela (wszyscy klienci) i na „Moim dniu” opiekuna klienta.
- Kopia zapasowa na dysk USB obejmuje także skany.

### 4.7 Rozliczanie usług biura (etap 7, tylko właściciel)

- Stawka ryczałtu miesięcznego netto per klient, z historią zmian (obowiązuje od daty).
- Co miesiąc system tworzy **naliczenie** dla każdego aktywnego klienta; można dodać pozycję
  jednorazową (usługa dodatkowa).
- Status naliczenia: `do zafakturowania` → `zafakturowano` (numer faktury, data, termin
  płatności) → `zapłacono` (data); automatyczne oznaczenie `po terminie`.
- Zestawienia: do zafakturowania w tym miesiącu, zaległości płatnicze, przychód miesięczny,
  eksport do Excela.
- Faktury wystawiane są poza CRM (np. w KSeF).

Doprecyzowanie działania (etap 7):

- Wszystkie kwoty netto. Stawka obowiązuje od miesiąca, którego 1. dzień przypada w dacie „od”
  lub później (zmiana w trakcie miesiąca działa od następnego).
- Naliczenia ryczałtu za bieżący miesiąc tworzą się same przy otwarciu modułu; za inny miesiąc —
  przyciskiem. Bez duplikatów. Klienci bez stawki są wskazani ostrzeżeniem.
- Domyślny termin płatności: 14 dni od daty faktury (potwierdzone 2026-11-29; można wpisać inny).
- Dodatkowy status `anulowane` — zamiast usuwania błędnych naliczeń.
- Przychód miesięczny = suma nieanulowanych naliczeń za dany okres.

### 4.8 Import, eksport, administracja

- **Import klientów z Excela** (.xlsx, tylko właściciel) według szablonu kolumn dostarczonego
  przez CRM (do pobrania z ekranu importu, z opisem kolumn i przykładowym wierszem): podgląd,
  lista błędów (np. błędny NIP, duplikat), dopiero potem zapis. Obecne arkusze biura nie mają
  ustalonego układu — przy wdrożeniu (etap 5) dane przepisuje się do szablonu CRM.
- **Eksport do Excela** z każdej listy (klienci, terminy, dokumenty, rozliczenia) — tylko
  właściciel (zgodnie z rozdz. 2).
- **Użytkownicy** (tylko właściciel): dodawanie, dezaktywacja (bez usuwania — historia zostaje),
  reset hasła.
- **Dziennik zmian:** kto, kiedy, co zmienił (klient, termin, dokumenty, umowy, rozliczenia).

## 5. Wymagania niefunkcjonalne

| Obszar | Wymaganie |
|---|---|
| Środowisko | Aplikacja WWW na jednym komputerze z Windows w biurze; pozostali łączą się przeglądarką w sieci lokalnej (`http://nazwa-komputera:8000`). Brak dostępu z internetu |
| Lokalność | Działa bez internetu. Żadnych usług chmurowych, CDN, telemetrii; wszystkie biblioteki i czcionki w projekcie |
| Język | Interfejs w całości po polsku; daty `DD.MM.RRRR`, kwoty `1 234,56 zł`, strefa `Europe/Warsaw` |
| Użyteczność | Obsługa myszką i klawiaturą w Chrome/Edge na monitorach biurowych; najczęstsze czynności (zmiana statusu) — 1 kliknięcie |
| Wydajność | Każdy ekran < 1 s przy 100 klientach i 5 latach historii |
| Dostępność | Komputer-serwer włączony w godzinach pracy; aplikacja startuje sama po uruchomieniu Windows |
| Kopie zapasowe | Automatyczna kopia bazy i załączników raz dziennie na inny nośnik (drugi komputer / dysk zewnętrzny / NAS), retencja 30 dni + kopie miesięczne przez 12 miesięcy; udokumentowana i przetestowana procedura odtworzenia |
| Bezpieczeństwo | Konta imienne, hasła hashowane, wymuszona minimalna długość hasła, automatyczne wylogowanie po bezczynności, zapora Windows — dostęp tylko z sieci prywatnej, zalecany BitLocker na dysku serwera |
| RODO | CRM zawiera dane osobowe (przedsiębiorcy, osoby kontaktowe). Wymagane: kontrola dostępu, dziennik zmian, szyfrowane kopie poza biurem, możliwość eksportu i usunięcia/anonimizacji danych klienta po zakończeniu współpracy i upływie okresu przechowywania |
| Utrzymanie | Właściciel nie programuje — instalacja, aktualizacja, kopia i odtworzenie sprowadzone do pojedynczych skryptów z instrukcją po polsku |

## 6. Architektura i technologia

| Warstwa | Wybór | Uzasadnienie |
|---|---|---|
| Język | Python 3.11+ | Już zainstalowany na komputerze; czytelny |
| Framework | Django 5.2 LTS | Logowanie, uprawnienia, baza, migracje, formularze i panel administracyjny „w pudełku”; długie wsparcie |
| Baza danych | SQLite (tryb WAL) | Jeden plik, zero administracji, w zupełności wystarcza dla 6 osób; kopia = kopia pliku |
| Interfejs | Szablony Django + HTMX + Bootstrap 5 (pliki lokalnie) | Bez osobnej aplikacji frontendowej i bez etapu budowania |
| Serwer | Waitress + WhiteNoise | Działa natywnie na Windows, jeden proces |
| Excel | openpyxl | Import i eksport .xlsx |
| Autostart | Harmonogram zadań Windows | Start aplikacji i nocna kopia bez dodatkowego oprogramowania |
| Testy | pytest + pytest-django | Szczególnie logika terminów i uprawnień |

Dane (baza, załączniki, kopie) leżą **poza** folderem z kodem i poza repozytorium Git.

## 7. Model danych (zarys)

```
Użytkownik ──< Nieobecność
    │
    ├──< Klient (opiekun, zastępca)
    │       ├──< OsobaKontaktowa
    │       ├──< Notatka
    │       ├──< ObowiązekKlienta >── SzablonObowiązku
    │       │         └──< Termin (okres, data, status, odpowiedzialny)
    │       ├──< KartaMiesiąca (okres, status dokumentów, status księgowania)
    │       │         ├──< PozycjaDokumentów (z listy kontrolnej klienta)
    │       │         └──< Monit
    │       ├──< Umowa ──< Aneks
    │       ├──< Pełnomocnictwo (pełnomocnik: Użytkownik)
    │       ├──< StawkaRyczałtu (od daty)
    │       └──< Naliczenie (okres, kwota, faktura, płatność)
    │
    └──< Zadanie ad hoc (opcjonalnie powiązane z Klientem)

DzieńWolny (święta + ręczne) · WpisDziennika (kto, kiedy, co)
```

## 8. Kryteria akceptacji MVP

1. Zaimportowano 50 klientów z Excela; każdy ma opiekuna, zastępcę i profil podatkowy.
2. Dla każdego klienta system zaproponował obowiązki; po zatwierdzeniu wygenerowały się terminy
   na bieżący i dwa kolejne miesiące, z poprawnym przesunięciem na dni robocze.
3. Pracownik po zalogowaniu widzi swoje zaległe / dzisiejsze / nadchodzące terminy i zmienia
   status jednym kliknięciem.
4. Tabela dokumentów pokazuje status każdego klienta za bieżący miesiąc; lista „po terminie
   dostarczenia” jest zgodna ze stanem faktycznym.
5. Wpisanie nieobecności powoduje pojawienie się terminów na pulpicie zastępcy.
6. Pracownik nie ma dostępu do rozliczeń ani ustawień ani do klientów, których nie jest
   opiekunem lub zastępcą (także po wpisaniu adresu ręcznie).
7. Aplikacja działa z 6 komputerów jednocześnie, startuje sama po restarcie serwera.
8. Nocna kopia wykonuje się automatycznie; odtworzenie z kopii przećwiczono z powodzeniem.

## 9. Ustalenia z właścicielem i pytania otwarte

Ustalenia z 2026-11-29:

| Temat | Ustalenie |
|---|---|
| Kadry i płace | Biuro ich nie prowadzi — brak obowiązków pracowniczych w szablonach. ✔ |
| Komputer-serwer | Ma stałą nazwę w sieci i jest włączony w godzinach pracy. ✔ |
| Faktury za usługi biura | Wystawiane poza CRM. ✔ |
| Widoczność klientów | **Zmiana względem wersji 0.1:** pracownik widzi tylko klientów, których jest opiekunem lub zastępcą (rozdz. 2). |
| Dodawanie klientów, przydział opiekuna | Tylko właściciel. |
| Rola „Właściciel” | Tylko właściciel — nikt inny nie dostaje tej roli. |
| Układ arkusza do importu | Biuro nie ma ustalonego układu — CRM dostarcza własny szablon kolumn (rozdz. 4.8). |
| Nietypowi klienci | Występują: CIT estoński, rok obrotowy inny niż kalendarzowy, VAT-UE, OSS/IOSS — profil podatkowy i załącznik A uzupełnione. |
| Fundacje / stowarzyszenia | Są wśród nich organizacje ze statusem OPP. Żadna nie prowadzi działalności gospodarczej (ustalenie z 2026-11-29). |
| Program księgowy | Biuro nie używa programu księgowego, pracuje w Excelu — brak integracji w planach. |
| Załącznik A | Lista szablonów zaakceptowana przez właściciela 2026-11-29 (łącznie z pozycjami dodanymi po ustaleniach). |
| Zamknięcie miesiąca w księgach | Do 10. dnia miesiąca następującego po okresie (2026-11-29). |
| Przegląd formy opodatkowania | Termin startowy: 15 grudnia — do potwierdzenia; edytowalny w ustawieniach. |

Pytania otwarte:

1. Gdzie ma trafiać kopia zapasowa (drugi komputer, dysk zewnętrzny, NAS)? — decyzja do etapu 5.

## Załącznik A — startowe szablony obowiązków

> **Uwaga:** poniższa lista jest punktem wyjścia do konfiguracji, a nie poradą podatkową.
> Terminy i zakres obowiązków zmieniają się wraz z przepisami — **właściciel biura weryfikuje
> i zatwierdza każdy szablon przed uruchomieniem produkcyjnym** oraz po każdej zmianie prawa.
> Szablony są edytowalne w ustawieniach.

| Obowiązek | Cykl | Termin | Dotyczy (warunek z profilu) |
|---|---|---|---|
| JPK_V7M + zapłata VAT | miesięczny | 25. dnia następnego miesiąca | VAT czynny miesięczny |
| JPK_V7K — część ewidencyjna | miesięczny | 25. dnia następnego miesiąca | VAT czynny kwartalny |
| JPK_V7K — deklaracja + zapłata VAT | kwartalny | 25. dnia po kwartale | VAT czynny kwartalny |
| VAT-UE | miesięczny | 25. dnia następnego miesiąca | VAT-UE = tak |
| Zaliczka PIT | miesięczny / kwartalny | 20. dnia po okresie | PIT skala / liniowy, wg trybu zaliczek |
| Ryczałt od przychodów ewidencjonowanych | miesięczny / kwartalny | 20. dnia po okresie (ostatni okres roku: do końca lutego) | ryczałt |
| Zaliczka CIT | miesięczny / kwartalny | 20. dnia po okresie | CIT, wg trybu zaliczek |
| ZUS — deklaracja i składki | miesięczny | 15. dnia następnego miesiąca | płatnicy z osobowością prawną (sp. z o.o., fundacje, stowarzyszenia) |
| ZUS — deklaracja i składki | miesięczny | 20. dnia następnego miesiąca | pozostali płatnicy (JDG) |
| Zamknięcie miesiąca w księgach | miesięczny | 10. dnia następnego miesiąca (termin wewnętrzny biura) | wszyscy |
| PIT-36 / PIT-36L | roczny | 30 kwietnia | JDG — skala / liniowy |
| PIT-28 | roczny | 30 kwietnia | JDG — ryczałt |
| Roczne rozliczenie składki zdrowotnej | roczny | wraz z deklaracją ZUS za kwiecień | JDG |
| CIT-8 | roczny | koniec 3. miesiąca po roku podatkowym | podatnicy CIT (spółki, fundacje, stowarzyszenia) |
| Sprawozdanie finansowe — sporządzenie | roczny | 3 miesiące od dnia bilansowego | pełne księgi |
| Sprawozdanie finansowe — zatwierdzenie | roczny | 6 miesięcy od dnia bilansowego | pełne księgi |
| Sprawozdanie finansowe — złożenie do KRS / Szefa KAS | roczny | 15 dni od zatwierdzenia | pełne księgi |
| Zamknięcie roku w KPiR / spis z natury | roczny | 31 grudnia / termin wewnętrzny | KPiR |
| Sprawozdania organizacji (np. z działalności fundacji, OPP) | roczny | do ustalenia per typ organizacji | fundacje / stowarzyszenia |
| Przegląd formy opodatkowania i limitów (VAT, ryczałt, pełne księgi) | roczny | 15 grudnia (termin wewnętrzny biura — do potwierdzenia) | JDG |

Pozycje dodane po ustaleniach z 2026-11-29 — **propozycje do weryfikacji przez właściciela**
(nie są potwierdzoną wiedzą podatkową):

| Obowiązek | Cykl | Termin (propozycja — do weryfikacji) | Dotyczy (warunek z profilu) |
|---|---|---|---|
| VAT OSS (VIU-DO) — deklaracja + zapłata | kwartalny | koniec miesiąca po kwartale | OSS = tak |
| VAT IOSS (VIOSS-DO) — deklaracja + zapłata | miesięczny | koniec następnego miesiąca | IOSS = tak |
| CIT-8E (estoński CIT) | roczny | koniec 3. miesiąca po roku podatkowym | CIT estoński |
| Estoński CIT — podatek od podzielonego zysku / ukrytych zysków | zdarzeniowy | 20. dnia miesiąca po zdarzeniu — raczej jako zadanie ad hoc niż termin cykliczny | CIT estoński |
| Sprawozdanie merytoryczne i finansowe OPP — publikacja | roczny | 15 lipca (dla roku kalendarzowego) | status OPP = tak |

Przy rocznych terminach CIT i sprawozdań liczonych „od końca roku podatkowego / dnia
bilansowego” system bierze miesiąc końca roku obrotowego z profilu klienta.

Do ustalenia przy konfiguracji: obowiązki związane z plikami JPK dla ksiąg (JPK_KR_PD, JPK_PKPIR,
JPK_EWP) — które grupy klientów biura już obejmują i od kiedy.
