<#
Aktualizacja CRM do najnowszej sprawdzonej wersji. Uruchom JAKO ADMINISTRATOR:

    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\aktualizuj.ps1"

Kolejność: kopia zapasowa -> zatrzymanie serwera -> nowa wersja -> zmiany w bazie -> start serwera.
(Zasada: zmiany w bazie produkcyjnej tylko po wykonaniu kopii zapasowej.)
#>
param([string]$Zrodlo = "C:\crm kurs")

. (Join-Path $PSScriptRoot "wspolne.ps1")
Assert-Administrator

Write-Krok "1/5 Kopia zapasowa przed aktualizacją"
Invoke-Manage backup

Write-Krok "2/5 Zatrzymuję serwer"
Stop-ScheduledTask -TaskName $ZadanieSerwer -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
Write-Ok "zatrzymany"

try {
    Write-Krok "3/5 Pobieram nową wersję programu"
    $przed = git -C $KatalogAplikacji log -1 --format="%h"
    git -C $KatalogAplikacji pull --ff-only $Zrodlo main
    if ($LASTEXITCODE -ne 0) { throw "Nie udało się pobrać nowej wersji (git)." }
    Write-Ok "było: $przed, jest: $(git -C $KatalogAplikacji log -1 --format='%h %s')"

    Write-Krok "4/5 Biblioteki i zmiany w bazie"
    & $Python -m pip install --quiet --disable-pip-version-check -r (Join-Path $KatalogAplikacji "requirements.txt")
    Invoke-Manage migrate --noinput
    Invoke-Manage collectstatic --noinput --verbosity 0
} finally {
    Write-Krok "5/5 Uruchamiam serwer"
    Start-ScheduledTask -TaskName $ZadanieSerwer
    if (Test-Serwer) { Write-Ok "serwer działa" } else { Write-Uwaga "serwer nie odpowiada — sprawdź $KatalogDanych\logi\crm.log" }
}
