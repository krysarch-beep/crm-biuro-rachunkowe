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
    # Sprawdza, czy strona logowania odpowiada (do 30 sekund).
    for ($i = 0; $i -lt 15; $i++) {
        try {
            $r = Invoke-WebRequest -Uri "http://localhost:$Port/logowanie/" -UseBasicParsing -TimeoutSec 3
            if ($r.StatusCode -eq 200) { return $true }
        } catch { Start-Sleep -Seconds 2 }
    }
    return $false
}
