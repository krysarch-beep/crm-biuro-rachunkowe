# CRM biura — instrukcja dla właściciela

Wszystkie polecenia wpisuje się w **PowerShell uruchomionym jako administrator**:
menu Start → wpisz „PowerShell” → prawy przycisk → „Uruchom jako administrator”.
Każde polecenie wklejasz w całości i zatwierdzasz Enterem.

| Co | Gdzie |
|---|---|
| Program | `C:\crm-aplikacja` |
| Dane (baza, kopie lokalne, logi) | `C:\crm-dane` |
| Kopie na dysku USB | `E:\crm-kopie` (litera dysku może się różnić) |
| Adres dla zespołu | `http://NAZWA-KOMPUTERA:8000` (nazwa podana na końcu instalacji) |

---

## 1. Pierwsza instalacja (jednorazowo)

Przed instalacją:

1. Podłącz **dysk USB przeznaczony tylko na kopie** i sprawdź jego literę w Eksploratorze plików
   (np. `E:`). Nie używaj pendrive'a z instalatorem Windows.
2. Zalecane: włącz szyfrowanie BitLocker na dysku C: i BitLocker To Go na dysku USB
   (prawy przycisk na dysku → „Włącz funkcję BitLocker”). Klucz odzyskiwania zapisz na papierze
   i schowaj w bezpiecznym miejscu.
3. Komputer musi być podłączony do sieci biura. Najlepiej kablem.

Instalacja (zamień `E:` na literę swojego dysku USB):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm kurs\scripts\instaluj.ps1" -DyskKopii E:
```

Skrypt poprosi o:
- **login, e-mail (można pominąć Enterem) i hasło właściciela** — hasło wpisujesz dwa razy,
  nie widać go podczas pisania; minimum 10 znaków;
- zgodę na zmianę sieci na **prywatną**, jeśli Windows uznał sieć biura za publiczną
  (odpowiedz `tak` tylko wtedy, gdy to sieć biura, a nie np. hotspot w kawiarni).

Na końcu zobaczysz adres CRM dla wszystkich komputerów w biurze.

**Sprawdzenie:** na każdym z 6 stanowisk otwórz w Chrome lub Edge adres z końca instalacji —
ma pojawić się ekran logowania. Jeśli się nie pojawia: sprawdź, czy komputer jest w tej samej
sieci, i rozdział 8.

## 2. Konta pracowników

W CRM: **Ustawienia → Użytkownicy → Nowy użytkownik**. Hasło startowe przekaż osobiście;
pracownik zmienia je sam (menu z nazwiskiem w prawym górnym rogu → „Zmień hasło”).
Gdy ktoś odchodzi — **Dezaktywuj** (konto znika z logowania, historia zostaje), a jego klientów
przepisz: **Zespół → Przepisanie klientów**.

## 3. Import klientów

1. **Ustawienia → Import klientów z Excela → Pobierz szablon.**
2. Przepisz klientów do arkusza „Klienci” (opis kolumn — w arkuszu „Instrukcja”).
   Opiekuna i zastępcę wpisz **loginem** pracownika — konta muszą już istnieć.
3. Wczytaj plik. CRM pokaże podgląd i błędy — dopóki są błędy, nic nie zostanie zapisane.
4. Po imporcie u każdego klienta: zakładka **Terminy** → zatwierdź proponowane obowiązki,
   zakładka **Dokumenty** → „Dodaj domyślne pozycje” i popraw listę.

## 4. Kopia zapasowa

Robi się **sama**: codziennie o 15:00 oraz 10 minut po każdym włączeniu komputera.
Kopia trafia na dysk komputera (`C:\crm-dane\kopie`) i na dysk USB (`E:\crm-kopie`).
Na dysk USB trafiają też skany umów i pełnomocnictw (`E:\crm-kopie\zalaczniki`) oraz kopia programu.
Przechowywane są kopie z ostatnich 30 dni i po jednej z każdego z 12 ostatnich miesięcy.

**Stan kopii widać na Pulpicie właściciela** (Zespół → Pulpit właściciela). Żółty lub czerwony
komunikat oznacza problem — najczęściej odłączony dysk USB.

Kopia „teraz” (np. przed wyjazdem albo przed dużymi zmianami):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\kopia_teraz.ps1"
```

Zalecenie: miej **dwa dyski USB** i co tydzień zamieniaj je — jeden zawsze poza biurem
(na wypadek pożaru, kradzieży, zalania). Nazwa folderu na obu dyskach musi być ta sama i dysk
musi dostać tę samą literę (zwykle tak jest, gdy podłączasz go do tego samego gniazda).

## 5. Odtworzenie z kopii

**Raz w miesiącu — próba (niczego nie zmienia):**

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\odtworz_kopie.ps1" -TylkoSprawdz
```

Wybierz numer najnowszej kopii. Ma się pojawić „Kopia jest spójna” i liczby klientów,
terminów itd. zbliżone do tego, co jest w CRM.

**Prawdziwe odtworzenie** (np. po awarii lub po pomyłce, która skasowała dane):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\odtworz_kopie.ps1"
```

Wybierz kopię i wpisz `tak`. Uwaga: zmiany wprowadzone po godzinie wykonania tej kopii zostaną
cofnięte — uprzedź zespół. Bieżąca baza zostanie przedtem zachowana
(`C:\crm-dane\kopie\przed_odtworzeniem_...`).

**Awaria komputera-serwera:** na dysku USB jest też kopia samego programu (`crm-program.bundle`).
Na nowym komputerze zainstaluj Pythona 3.11 i Git, a potem odtwórz program poleceniem
(zamień `E:` na literę dysku USB):

```powershell
git clone "E:\crm-kopie\crm-program.bundle" "C:\crm kurs"
```

Następnie wykonaj instalację z rozdziału 1 i odtworzenie bazy z rozdziału 5, wskazując
najnowszą kopię z dysku USB.

## 6. Zatrzymanie, uruchomienie, sprawdzenie

CRM uruchamia się sam przy włączeniu komputera. Gdyby trzeba było go zatrzymać lub sprawdzić:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" stan
```

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" stop
```

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" start
```

## 7. Aktualizacja do nowej wersji

Gdy nowa wersja jest sprawdzona (po pracy z Claude w folderze `C:\crm kurs`):

```powershell
powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\aktualizuj.ps1"
```

Skrypt sam robi kopię zapasową przed zmianami. Najlepiej aktualizować po godzinach pracy.

## 8. Gdy coś nie działa

| Objaw | Co zrobić |
|---|---|
| Na tym komputerze CRM działa, na innych nie | Sieć musi być **prywatna**: Ustawienia → Sieć i Internet → (Wi-Fi/Ethernet) → Typ profilu sieci: Prywatna |
| Nikt nie może wejść, także na serwerze | `serwer.ps1 stan`, potem `serwer.ps1 start`; jeśli nie pomaga — uruchom komputer ponownie |
| Komunikat o kopii na Pulpicie właściciela | Podłącz dysk USB i uruchom `kopia_teraz.ps1` |
| Coś innego | Plik z opisem błędów: `C:\crm-dane\logi\crm.log` — pokaż go przy następnej sesji z Claude |

**Nigdy** nie przenoś ani nie kasuj ręcznie plików w `C:\crm-dane` — tam jest baza danych.
