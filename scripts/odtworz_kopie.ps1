<#
Odtworzenie bazy CRM z kopii zapasowej. Uruchom JAKO ADMINISTRATOR:

    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\odtworz_kopie.ps1"

Skrypt pokaże listę kopii (z dysku USB i z komputera), poprosi o wybór i potwierdzenie.
Bieżąca baza zostanie przed odtworzeniem zapisana w C:\crm-dane\kopie (przed_odtworzeniem_...).

Próba (bez zmiany bazy, np. do comiesięcznego sprawdzenia kopii):
    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\odtworz_kopie.ps1" -TylkoSprawdz
#>
param([switch]$TylkoSprawdz)

. (Join-Path $PSScriptRoot "wspolne.ps1")
Assert-Administrator

$foldery = @(Join-Path $KatalogDanych "kopie")
$konfig = Get-Content (Join-Path $KatalogAplikacji ".env") -ErrorAction SilentlyContinue | Where-Object { $_ -like "CRM_BACKUP_DIR=*" }
if ($konfig) {
    $usb = ($konfig -split "=", 2)[1].Trim()
    if ($usb) { $foldery = @($usb) + $foldery }
}
$kopie = foreach ($f in $foldery) {
    if (Test-Path $f) { Get-ChildItem -Path $f -Filter "crm_*.sqlite3" }
}
$kopie = @($kopie | Sort-Object Name -Descending | Select-Object -First 20)
if ($kopie.Count -eq 0) { throw "Nie znaleziono żadnych kopii w: $($foldery -join ', ')" }

Write-Krok "Dostępne kopie (najnowsze na górze)"
for ($i = 0; $i -lt $kopie.Count; $i++) {
    Write-Host ("  [{0}] {1}   ({2})" -f ($i + 1), $kopie[$i].Name, $kopie[$i].DirectoryName)
}
$nr = Read-Host "Numer kopii"
$wybrana = $kopie[[int]$nr - 1]
if (-not $wybrana) { throw "Nie ma kopii o numerze $nr." }

if ($TylkoSprawdz) {
    Invoke-Manage restore $wybrana.FullName --tylko-sprawdz
    Write-Ok "kopia jest czytelna — baza NIE została zmieniona"
    return
}

Write-Uwaga "Wszystkie zmiany wprowadzone po $($wybrana.LastWriteTime.ToString('dd.MM.yyyy HH:mm')) zostaną cofnięte."
$odp = Read-Host "Odtworzyć bazę z kopii $($wybrana.Name)? Wpisz: tak"
if ($odp -ne "tak") { Write-Host "Przerwano — nic nie zmieniono."; return }

Write-Krok "Zatrzymuję serwer"
Stop-ScheduledTask -TaskName $ZadanieSerwer -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
try {
    Write-Krok "Odtwarzam bazę"
    $skany = Join-Path $wybrana.DirectoryName "zalaczniki"
    if (Test-Path $skany) { Invoke-Manage restore $wybrana.FullName --tak --zalaczniki $skany }
    else { Invoke-Manage restore $wybrana.FullName --tak }
} finally {
    Write-Krok "Uruchamiam serwer"
    Start-ScheduledTask -TaskName $ZadanieSerwer
    if (Test-Serwer) { Write-Ok "serwer działa" } else { Write-Uwaga "serwer nie odpowiada — sprawdź $KatalogDanych\logi\crm.log" }
}
