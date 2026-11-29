# Wspólne ustawienia i funkcje skryptów CRM. Nie uruchamiaj tego pliku bezpośrednio.

$ErrorActionPreference = "Stop"

# Domyślne położenie aplikacji i danych na komputerze-serwerze.
$KatalogAplikacji = "C:\crm-aplikacja"
$KatalogDanych    = "C:\crm-dane"
$Python           = Join-Path $KatalogAplikacji ".venv\Scripts\python.exe"
$Manage           = Join-Path $KatalogAplikacji "manage.py"
$ZadanieSerwer    = "CRM - serwer"
$ZadanieKopia     = "CRM - kopia zapasowa"

function Write-Krok([string]$Tekst) {
    Write-Host ""
    Write-Host "==> $Tekst" -ForegroundColor Cyan
}

function Write-Ok([string]$Tekst) { Write-Host "    OK: $Tekst" -ForegroundColor Green }
function Write-Uwaga([string]$Tekst) { Write-Host "    UWAGA: $Tekst" -ForegroundColor Yellow }

function Assert-Administrator {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($id)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "Uruchom PowerShell jako administrator (prawy przycisk na PowerShell -> 'Uruchom jako administrator')."
    }
}

function Invoke-Manage {
    # Uruchamia polecenie Django w katalogu aplikacji; przerywa skrypt przy błędzie.
    # Celowo bez bloku param(): argumenty typu "-v" trafiają do Django, a nie do PowerShella.
    $argumenty = $args
    Push-Location $KatalogAplikacji
    try {
        & $Python $Manage @argumenty
        if ($LASTEXITCODE -ne 0) { throw "Polecenie 'manage.py $($argumenty -join ' ')' zakończyło się błędem." }
    } finally {
        Pop-Location
    }
}

function Test-Serwer([int]$Port = 8000) {
    # Sprawdza (do 30 sekund), czy odpowiada SERWER BIURA — rozpoznaje go po nagłówku "Server: CRM",
    # żeby nie pomylić go z wersją testową lub inną aplikacją na tym samym porcie.
    for ($i = 0; $i -lt 15; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:$Port/logowanie/" -UseBasicParsing -TimeoutSec 3
            if ($r.StatusCode -eq 200 -and $r.Headers["Server"] -eq "CRM") { return $true }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $false
}

function Assert-PortWolny([int]$Port = 8000) {
    # Port może zajmować tylko serwer biura (zadanie Harmonogramu). Inny program = błąd instalacji.
    $zajety = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    foreach ($polaczenie in $zajety) {
        $proces = Get-CimInstance Win32_Process -Filter "ProcessId=$($polaczenie.OwningProcess)"
        if ($proces.CommandLine -notlike "*manage.py*serve*" -or $proces.CommandLine -like "*runserver*") {
            throw "Port $Port zajmuje inny program: $($proces.CommandLine). Zamknij go i uruchom skrypt ponownie."
        }
    }
}
