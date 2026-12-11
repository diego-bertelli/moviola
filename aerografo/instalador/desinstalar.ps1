# Aerografo - desinstalador. Borra el programa y los accesos; no toca tus fotos ni tus presets.
param([string]$Destino = '')
$ErrorActionPreference = 'Stop'
if (-not $Destino) {
    $aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
    $Destino = if (Test-Path (Join-Path $aqui '.aerografo-instalado')) { $aqui } else { Join-Path $env:LOCALAPPDATA 'Programs\Aerografo' }
}
if (-not (Test-Path (Join-Path $Destino '.aerografo-instalado'))) { Write-Host 'No encuentro una instalación de Aerografo.' -ForegroundColor Yellow; exit 0 }
Get-Process -Name pythonw, python -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Destino, [StringComparison]::OrdinalIgnoreCase) } | ForEach-Object {
    Write-Host 'Cerrá Aerografo antes de desinstalar.' -ForegroundColor Red; exit 1 }
foreach ($l in @((Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Aerografo.lnk'), (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Aerografo.lnk'))) {
    if (Test-Path $l) { Remove-Item -LiteralPath $l -Force }
}
# esta carpeta incluye este mismo script: se borra desde un proceso aparte que espera a que termine
$destinoSeguro = $Destino.Replace("'", "''")      # una ruta con apóstrofo (usuario D'Angelo) rompía el comando
# varios intentos: el antivirus o el Explorador pueden tener un archivo agarrado un momento y Remove-Item se corta a la mitad
$cmd = "Start-Sleep 2; foreach (`$i in 1..5) { Remove-Item -LiteralPath '$destinoSeguro' -Recurse -Force -ErrorAction SilentlyContinue; if (-not (Test-Path -LiteralPath '$destinoSeguro')) { break }; Start-Sleep 2 }"
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-Command', $cmd
Write-Host 'Aerografo se desinstaló. Tus fotos y tus presets no se tocaron.' -ForegroundColor Green
