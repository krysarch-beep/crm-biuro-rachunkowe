<#
Instalacja CRM na komputerze-serwerze biura. Uruchom JAKO ADMINISTRATOR:

    powershell -ExecutionPolicy Bypass -File "C:\crm kurs\scripts\instaluj.ps1" -DyskKopii E:

Co robi (bezpiecznie można uruchomić ponownie — niczego nie nadpisuje bez potrzeby):
 1. Kopiuje aktualną wersję programu z repozytorium do C:\crm-aplikacja.
 2. Tworzy środowisko Pythona i instaluje biblioteki (jednorazowo potrzebny internet).
 3. Tworzy konfigurację produkcyjną (C:\crm-aplikacja\.env) i folder danych C:\crm-dane.
 4. Tworzy bazę danych i — przy pierwszej instalacji — konto właściciela (hasło wpisujesz sam).
 5. Otwiera port w zaporze Windows TYLKO dla sieci prywatnej.
 6. Dodaje do Harmonogramu zadań: start serwera przy uruchomieniu komputera
    oraz kopię zapasową codziennie o 15:00 i 10 minut po każdym uruchomieniu komputera.
#>
param(
    [string]$DyskKopii = "",       # np. E:  — dysk USB na kopie zapasowe
    [int]$Port = 8000,
    [string]$GodzinaKopii = "15:00"
)

. (Join-Path $PSScriptRoot "wspolne.ps1")
Assert-Administrator
$Zrodlo = Split-Path $PSScriptRoot -Parent

Write-Krok "1/7 Sprawdzam narzędzia"
$wersja = & py -3.11 --version 2>$null
if (-not $wersja) { throw "Nie znaleziono Pythona 3.11 (polecenie 'py -3.11')." }
Write-Ok $wersja
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Nie znaleziono programu Git." }
Write-Ok (git --version)

Write-Krok "2/7 Kopiuję program do $KatalogAplikacji"
if (Test-Path (Join-Path $KatalogAplikacji ".git")) {
    git -C $KatalogAplikacji pull --ff-only $Zrodlo main
} else {
    git clone $Zrodlo $KatalogAplikacji
}
if ($LASTEXITCODE -ne 0) { throw "Nie udało się skopiować programu (git)." }
Write-Ok "wersja: $(git -C $KatalogAplikacji log -1 --format='%h %s')"

Write-Krok "3/7 Środowisko Pythona i biblioteki"
if (-not (Test-Path $Python)) { & py -3.11 -m venv (Join-Path $KatalogAplikacji ".venv") }
& $Python -m pip install --quiet --disable-pip-version-check -r (Join-Path $KatalogAplikacji "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Instalacja bibliotek nie powiodła się (czy jest internet?)." }
Write-Ok "biblioteki zainstalowane"

Write-Krok "4/7 Konfiguracja i folder danych"
New-Item -ItemType Directory -Force -Path $KatalogDanych | Out-Null
$PlikEnv = Join-Path $KatalogAplikacji ".env"
if (-not (Test-Path $PlikEnv)) {
    $adresy = @("localhost", "127.0.0.1", $env:COMPUTERNAME)
    $adresy += Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254*" } |
        Select-Object -ExpandProperty IPAddress
    $folderKopii = ""
    if ($DyskKopii) { $folderKopii = (Join-Path ($DyskKopii.TrimEnd('\') + '\') "crm-kopie") }
    @(
        "# Konfiguracja produkcyjna CRM (utworzona przez instaluj.ps1 $(Get-Date -Format 'dd.MM.yyyy HH:mm'))",
        "CRM_DEBUG=0",
        "CRM_DATA_DIR=$KatalogDanych",
        "CRM_ALLOWED_HOSTS=$($adresy -join ',')",
        "CRM_PORT=$Port",
        "CRM_BACKUP_DIR=$folderKopii"
    ) | Set-Content -Path $PlikEnv -Encoding UTF8
    Write-Ok "utworzono $PlikEnv"
} else {
    Write-Ok "konfiguracja już istnieje — bez zmian ($PlikEnv)"
}

Write-Krok "5/7 Baza danych"
Invoke-Manage migrate --noinput
Invoke-Manage collectstatic --noinput --verbosity 0
# -v 0 i ostatnia linia: Django 5.2 dopisuje komunikat o automatycznych importach w shell.
$wlasciciele = & $Python $Manage shell -v 0 -c "from accounts.models import User; print(User.objects.filter(role='owner', is_active=True).count())" |
    Select-Object -Last 1
if ([int]$wlasciciele -eq 0) {
    Write-Host ""
    Write-Host "    Tworzymy konto WŁAŚCICIELA. Podaj login (np. nazwisko), e-mail można pominąć (Enter)," -ForegroundColor Yellow
    Write-Host "    hasło (min. 10 znaków) wpisz dwa razy — nie będzie widoczne podczas pisania." -ForegroundColor Yellow
    Push-Location $KatalogAplikacji
    & $Python $Manage createsuperuser
    Pop-Location
} else {
    Write-Ok "konto właściciela już istnieje"
}

Write-Krok "6/7 Zapora Windows i sieć"
$regula = "CRM biura (port $Port)"
if (-not (Get-NetFirewallRule -DisplayName $regula -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName $regula -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -Profile Private | Out-Null
}
Write-Ok "port $Port otwarty tylko w sieci prywatnej"
$publiczne = Get-NetConnectionProfile | Where-Object NetworkCategory -eq "Public"
foreach ($siec in $publiczne) {
    Write-Uwaga "Sieć '$($siec.Name)' ma profil PUBLICZNY — inne komputery w biurze nie połączą się z CRM."
    $odp = Read-Host "    Czy to sieć biura i zmienić ją na PRYWATNĄ? [tak/nie]"
    if ($odp -eq "tak") {
        Set-NetConnectionProfile -InterfaceIndex $siec.InterfaceIndex -NetworkCategory Private
        Write-Ok "sieć '$($siec.Name)' ustawiona jako prywatna"
    }
}

Write-Krok "7/7 Harmonogram zadań (autostart i kopie)"
$uzytkownik = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$ustawienia = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
$akcjaSerwer = New-ScheduledTaskAction -Execute $Python -Argument "`"$Manage`" serve" -WorkingDirectory $KatalogAplikacji
Register-ScheduledTask -TaskName $ZadanieSerwer -Action $akcjaSerwer -Principal $uzytkownik -Settings $ustawienia `
    -Trigger (New-ScheduledTaskTrigger -AtStartup) -Description "Serwer CRM biura (Waitress)" -Force | Out-Null

$startKopii = New-ScheduledTaskTrigger -AtStartup
$startKopii.Delay = "PT10M"
$akcjaKopia = New-ScheduledTaskAction -Execute $Python -Argument "`"$Manage`" backup" -WorkingDirectory $KatalogAplikacji
$ustawieniaKopii = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $ZadanieKopia -Action $akcjaKopia -Principal $uzytkownik -Settings $ustawieniaKopii `
    -Trigger @((New-ScheduledTaskTrigger -Daily -At $GodzinaKopii), $startKopii) `
    -Description "Kopia zapasowa bazy CRM" -Force | Out-Null
Write-Ok "zadania: '$ZadanieSerwer' (przy starcie komputera), '$ZadanieKopia' (codziennie $GodzinaKopii i po starcie)"

Stop-ScheduledTask -TaskName $ZadanieSerwer -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
Assert-PortWolny $Port
Start-ScheduledTask -TaskName $ZadanieSerwer
if (Test-Serwer $Port) {
    Write-Ok "serwer działa"
} else {
    Write-Uwaga "serwer nie odpowiada — sprawdź log: $KatalogDanych\logi\crm.log"
}

Write-Krok "Pierwsza kopia zapasowa"
Invoke-Manage backup

Write-Host ""
Write-Host "Gotowe. Adres CRM dla wszystkich komputerów w biurze:  http://$($env:COMPUTERNAME):$Port" -ForegroundColor Green
Write-Host "Na tym komputerze:                                     http://localhost:$Port" -ForegroundColor Green
