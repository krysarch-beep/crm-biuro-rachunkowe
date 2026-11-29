<#
Zatrzymanie / uruchomienie / sprawdzenie serwera CRM. Uruchom JAKO ADMINISTRATOR:

    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" stan
    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" stop
    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\serwer.ps1" start
#>
param([ValidateSet("start", "stop", "stan")][string]$Polecenie = "stan")

. (Join-Path $PSScriptRoot "wspolne.ps1")

switch ($Polecenie) {
    "start" { Start-ScheduledTask -TaskName $ZadanieSerwer; if (Test-Serwer) { Write-Ok "serwer działa" } else { Write-Uwaga "serwer nie odpowiada" } }
    "stop"  { Stop-ScheduledTask -TaskName $ZadanieSerwer; Write-Ok "serwer zatrzymany" }
    "stan"  {
        $zadanie = Get-ScheduledTask -TaskName $ZadanieSerwer -ErrorAction SilentlyContinue
        if (-not $zadanie) { Write-Uwaga "CRM nie jest zainstalowany (brak zadania '$ZadanieSerwer')."; return }
        Write-Host "Zadanie '$ZadanieSerwer': $($zadanie.State)"
        if (Test-Serwer) { Write-Ok "strona odpowiada: http://$($env:COMPUTERNAME):8000" } else { Write-Uwaga "strona nie odpowiada" }
        $ostatnia = Get-ChildItem (Join-Path $KatalogDanych "kopie") -Filter "crm_*.sqlite3" -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending | Select-Object -First 1
        if ($ostatnia) { Write-Host "Ostatnia kopia lokalna: $($ostatnia.Name)" } else { Write-Uwaga "brak kopii zapasowych" }
    }
}
