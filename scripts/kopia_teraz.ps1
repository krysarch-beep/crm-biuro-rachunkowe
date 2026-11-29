<#
Kopia zapasowa „na żądanie” (np. przed wyjęciem dysku USB na noc lub przed większymi zmianami).

    powershell -ExecutionPolicy Bypass -File "C:\crm-aplikacja\scripts\kopia_teraz.ps1"
#>
. (Join-Path $PSScriptRoot "wspolne.ps1")
Invoke-Manage backup
