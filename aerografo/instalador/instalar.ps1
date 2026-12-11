# Aerografo - instalador. PowerShell 5, sin permisos de administrador. Solo baja modelos de IA si la persona lo acepta.
param(
    [string]$Destino = (Join-Path $env:LOCALAPPDATA 'Programs\Aerografo'),
    [switch]$SinAccesos
)
$ErrorActionPreference = 'Stop'
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$paquete = Join-Path (Split-Path -Parent $aqui) 'paquete'
if (-not (Test-Path (Join-Path $paquete 'app.py'))) { Write-Host 'No encuentro la carpeta "paquete": descomprimí TODO el .zip antes de instalar.' -ForegroundColor Red; exit 1 }
$marca = Join-Path $Destino '.aerografo-instalado'
# ¿Qué hay en la carpeta? Con la marca es una instalación nuestra. Sin la marca puede ser el resto de una instalación o desinstalación
# que se cortó (la marca se borra o se escribe primero y el resto no siempre sigue): si TODO lo que hay adentro es de Aerografo
# (nombres que también trae este paquete), se la trata como una versión anterior. Si hay algo ajeno, no se toca.
$esNuestra = $false
if (Test-Path -LiteralPath $Destino) {
    if (Test-Path -LiteralPath $marca) { $esNuestra = $true }
    else {
        $propios = @(Get-ChildItem -LiteralPath $paquete -Force | ForEach-Object { $_.Name })
        $ajenos = @(Get-ChildItem -LiteralPath $Destino -Force | Where-Object { $propios -notcontains $_.Name })
        if ($ajenos.Count -eq 0) { $esNuestra = $true; Write-Host 'La carpeta tiene los restos de una instalación cortada: la limpio.' -ForegroundColor Yellow }
        else { Write-Host ("La carpeta $Destino ya existe y no es de Aerografo (tiene " + $ajenos[0].Name + '): no la toco.') -ForegroundColor Red; exit 1 }
    }
}
Get-Process -Name pythonw, python -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($Destino, [StringComparison]::OrdinalIgnoreCase) } | ForEach-Object {
    Write-Host 'Cerrá Aerografo antes de instalar.' -ForegroundColor Red; exit 1 }
Write-Host "Instalando Aerografo en $Destino ..."
# La versión anterior se aparta (renombrar es de golpe: o se puede o no) y recién con la nueva ya copiada se borra. Si algo falla,
# se vuelve a poner la anterior, que andaba.
$apartada = $null
if ($esNuestra) {
    $apartada = $Destino.TrimEnd('\') + '.anterior-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    try { Rename-Item -LiteralPath $Destino -NewName (Split-Path -Leaf $apartada) -ErrorAction Stop }
    catch { Write-Host ('No pude sacar la versión anterior de ' + $Destino + ': algo la está usando (' + $_.Exception.Message + '). Cerrá Aerografo y cualquier ventana abierta en esa carpeta, y volvé a ejecutar el instalador.') -ForegroundColor Red; exit 1 }
}
try {
    New-Item -ItemType Directory -Path $Destino -Force | Out-Null
    Set-Content -LiteralPath $marca -Value (Get-Date -Format s)          # marca provisoria: si esto se corta, la próxima vez se reconoce y se limpia
    Copy-Item -Path (Join-Path $paquete '*') -Destination $Destino -Recurse -Force -ErrorAction Stop
} catch {
    Write-Host ('No pude copiar los archivos (' + $_.Exception.Message + ').') -ForegroundColor Red
    if ($apartada) {
        Remove-Item -LiteralPath $Destino -Recurse -Force -ErrorAction SilentlyContinue
        if (-not (Test-Path -LiteralPath $Destino)) { Rename-Item -LiteralPath $apartada -NewName (Split-Path -Leaf $Destino); Write-Host 'La versión anterior quedó como estaba.' -ForegroundColor Yellow }
    }
    exit 1
}
Set-Content -LiteralPath $marca -Value (Get-Date -Format s)
if ($apartada) {
    Remove-Item -LiteralPath $apartada -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $apartada) { Write-Host ('No pude borrar del todo la versión anterior: quedó en ' + $apartada + ' y se puede borrar a mano.') -ForegroundColor Yellow }
    else { Write-Host 'Versión anterior borrada.' -ForegroundColor Green }
}
if (-not $SinAccesos) {
    $sh = New-Object -ComObject WScript.Shell
    $carpetaMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
    $lnk = $sh.CreateShortcut((Join-Path $carpetaMenu 'Aerografo.lnk'))
    $lnk.TargetPath = Join-Path $Destino 'Aerografo.bat'; $lnk.WorkingDirectory = $Destino; $lnk.WindowStyle = 7; $lnk.IconLocation = (Join-Path $Destino 'recursos\aerografo.ico')
    $lnk.Description = 'Aerografo: editor de fotos local'; $lnk.Save()
    $resp = if ($env:AEROGRAFO_SIN_PAUSA -eq '1') { 'n' } else { Read-Host '¿Crear también un acceso en el Escritorio? (s/n)' }
    if ($resp -match '^[sSyY]') {
        $l2 = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Aerografo.lnk'))
        $l2.TargetPath = Join-Path $Destino 'Aerografo.bat'; $l2.WorkingDirectory = $Destino; $l2.WindowStyle = 7; $l2.IconLocation = (Join-Path $Destino 'recursos\aerografo.ico'); $l2.Save()
    }
}
Write-Host ''
Write-Host 'Listo. Abrí Aerografo desde el menú Inicio.' -ForegroundColor Green
Write-Host 'Los modelos de IA (quitar fondo, borrar objetos, mejorar resolución) son opcionales.'
if ($env:AEROGRAFO_SIN_PAUSA -ne '1') {
    $r = Read-Host '¿Querés ver cuáles faltan y bajarlos ahora? Se verifican con SHA-256. (s/n)'
    if ($r -match '^[sSyY]') { & (Join-Path $Destino 'modelos.ps1') }
    else { Write-Host 'Cuando quieras: Bajar-modelos-IA.bat, en la carpeta de Aerografo.' }
}
