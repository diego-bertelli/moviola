# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
<#
.SYNOPSIS
  Quita Moviola de esta PC: la carpeta del programa, los accesos directos y lo que se registró en Windows.

.DESCRIPTION
  Solo borra una carpeta que tenga la marca .moviola-instalado (la deja el instalador). Tus videos y tus proyectos (.moviola) no se tocan:
  están en otras carpetas. Lo que el instalador bajó aparte (whisper, el modelo, DeepFilterNet, Real-ESRGAN, RIFE, YuNet, RVM, Demucs, SAM 2, los modelos de traducción, yt-dlp) se pregunta uno por uno, porque otros programas
  pueden usarlo; con -Silencioso se dejan.
#>
[CmdletBinding()]
param(
    [string]$Destino = (Join-Path $env:LOCALAPPDATA 'Programs\Moviola'),
    [switch]$Silencioso,
    [switch]$TodoLoBajado,
    [switch]$DesdeCopia,
    [string]$Idioma = '',
    [string]$Mensajes = ''
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$MARCA = '.moviola-instalado'

# El desinstalador vive dentro de la carpeta que va a borrar: se copia a TEMP y se sigue desde ahi.
if (-not $DesdeCopia) {
    $propia = [System.IO.Path]::GetFullPath($PSScriptRoot)
    $copia = Join-Path $env:TEMP ('moviola-desinstalar-' + [guid]::NewGuid().ToString('N') + '.ps1')
    Copy-Item -LiteralPath $PSCommandPath -Destination $copia -Force
    # si lo ejecutan desde la carpeta instalada, esa es la que hay que quitar
    if (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $propia) $MARCA)) { $Destino = Split-Path -Parent $propia }
    $argumentos = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $copia, '-DesdeCopia', '-Destino', $Destino, '-Mensajes', $propia)
    if ($Idioma) { $argumentos += @('-Idioma', $Idioma) }
    if ($Silencioso) { $argumentos += '-Silencioso' }
    if ($TodoLoBajado) { $argumentos += '-TodoLoBajado' }
    & powershell.exe @argumentos
    $codigo = $LASTEXITCODE
    Remove-Item -LiteralPath $copia -Force -ErrorAction SilentlyContinue
    exit $codigo
}

# El idioma de los mensajes: el de -Idioma o el que se eligió al instalar (ajustes.json); acá no se pregunta. idioma.ps1 y la
# carpeta idiomas están junto al desinstalador original (-Mensajes), no junto a esta copia.
$idiomaDe = if ($Mensajes) { Join-Path $Mensajes 'idioma.ps1' } else { Join-Path $PSScriptRoot 'idioma.ps1' }
if (Test-Path -LiteralPath $idiomaDe) {
    . $idiomaDe
    Cargar-Idioma (Elegir-Idioma $Idioma $true)
} else {
    function T([string]$texto) { return $texto }
    $RESPUESTAS_SI = @('s', 'si', 'sí', 'y', 'yes')
}

function Preguntar-SiNo([string]$texto, [bool]$defecto) {
    if ($Silencioso) { return $defecto }
    $sufijo = if ($defecto) { T '[S/n]' } else { T '[s/N]' }
    try { $r = Read-Host ('  ' + (T $texto) + ' ' + $sufijo) } catch { return $defecto }
    if ([string]::IsNullOrWhiteSpace($r)) { return $defecto }
    return ($r.Trim().ToLower() -in $RESPUESTAS_SI)
}

try {
    $Destino = [System.IO.Path]::GetFullPath($Destino)
    Write-Host ''
    Write-Host '  MOVIOLA - desinstalador' -ForegroundColor Magenta
    $marca = Join-Path $Destino $MARCA
    if (-not (Test-Path -LiteralPath $marca)) {
        throw ('En ' + $Destino + ' no hay una instalación de Moviola hecha por este instalador (falta ' + $MARCA + '): no borro nada.')
    }
    $m = $null
    try { $m = Get-Content -LiteralPath $marca -Raw -Encoding UTF8 | ConvertFrom-Json } catch { }
    Write-Host ('  Se va a quitar Moviola de ' + $Destino) -ForegroundColor Gray
    Write-Host '  (tus videos y tus proyectos .moviola no se tocan)' -ForegroundColor Gray
    if (-not (Preguntar-SiNo 'Sigo?' $true)) { Write-Host '  No se quitó nada.'; exit 0 }

    $prefijoDestino = $Destino.TrimEnd('\') + '\'      # con la barra final: ...\Moviola2 no es ...\Moviola
    $corren = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($prefijoDestino, [StringComparison]::OrdinalIgnoreCase) })
    if ($corren.Count -gt 0) {
        Write-Host '  Moviola está abierto.' -ForegroundColor Yellow
        if (Preguntar-SiNo 'Lo cierro ahora (se pierde lo que no se haya guardado)?' $false) {
            $corren | ForEach-Object { try { $_.Kill() } catch { } }
            Start-Sleep -Seconds 2
        } else { throw 'Cerrá Moviola y volvé a ejecutar el desinstalador.' }
    }

    # accesos directos: solo los que abren ESTA instalación. Si hay otra Moviola (u otra copia de prueba), sus accesos
    # quedan (antes se borraban siempre, y desinstalar una copia dejaba sin accesos a la instalada).
    $sh = New-Object -ComObject WScript.Shell
    $prefijo = $Destino.TrimEnd('\') + '\'
    $esDeEsta = {
        param([string]$lnk)
        try {
            $a = $sh.CreateShortcut($lnk)
            return ($a.TargetPath.StartsWith($prefijo, [StringComparison]::OrdinalIgnoreCase) -or
                    $a.Arguments.TrimStart('"').StartsWith($prefijo, [StringComparison]::OrdinalIgnoreCase))
        } catch { return $false }
    }
    $inicio = Join-Path ([Environment]::GetFolderPath('Programs')) 'Moviola'
    if (Test-Path -LiteralPath $inicio) {
        $quitados = 0
        Get-ChildItem -LiteralPath $inicio -Filter '*.lnk' -File | Where-Object { & $esDeEsta $_.FullName } | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force; $quitados++ }
        if (-not (Get-ChildItem -LiteralPath $inicio -Force)) { Remove-Item -LiteralPath $inicio -Force }
        if ($quitados) { Write-Host '  [ok] Menú Inicio' -ForegroundColor Green }
    }
    $esc = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Moviola.lnk'
    if ((Test-Path -LiteralPath $esc) -and (& $esDeEsta $esc)) { Remove-Item -LiteralPath $esc -Force; Write-Host '  [ok] Escritorio' -ForegroundColor Green }

    # registro de Windows (solo lo que puso el instalador, y solo si apunta a ESTA carpeta)
    $k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Moviola'
    if (Test-Path -LiteralPath $k) {
        $loc = (Get-ItemProperty -LiteralPath $k -ErrorAction SilentlyContinue).InstallLocation
        if (-not $loc -or ([System.IO.Path]::GetFullPath($loc).TrimEnd('\') -eq $Destino.TrimEnd('\'))) {
            Remove-Item -LiteralPath $k -Recurse -Force
            Write-Host '  [ok] Quitado de «Aplicaciones instaladas»' -ForegroundColor Green
        }
    }
    $cmd = 'HKCU:\Software\Classes\Moviola.Proyecto\shell\open\command'
    if (Test-Path -LiteralPath $cmd) {
        $valor = (Get-ItemProperty -LiteralPath $cmd).'(default)'
        if ($valor -and $valor.IndexOf($Destino, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
            Remove-Item -LiteralPath 'HKCU:\Software\Classes\Moviola.Proyecto' -Recurse -Force
            if (Test-Path -LiteralPath 'HKCU:\Software\Classes\.moviola') { Remove-Item -LiteralPath 'HKCU:\Software\Classes\.moviola' -Recurse -Force }
            Write-Host '  [ok] Los .moviola ya no se abren con doble clic' -ForegroundColor Green
        }
    }

    # lo que el instalador bajó aparte
    $extras = @()
    if ($m) {
        if ($m.PSObject.Properties['whisper'] -and $m.whisper -and (Test-Path -LiteralPath (Join-Path $m.whisper 'whisper-cli.exe'))) { $extras += , @('whisper-cli (whisper.cpp)', $m.whisper, 'carpeta') }
        if ($m.PSObject.Properties['modelo'] -and $m.modelo -and (Test-Path -LiteralPath $m.modelo)) { $extras += , @(('el modelo de whisper ' + (Split-Path -Leaf $m.modelo)), $m.modelo, 'archivo') }
        if ($m.PSObject.Properties['deepfilter'] -and $m.deepfilter -and (Test-Path -LiteralPath (Join-Path $m.deepfilter 'deep-filter.exe'))) { $extras += , @('DeepFilterNet (limpiar la voz)', $m.deepfilter, 'carpeta') }
        if ($m.PSObject.Properties['realesrgan'] -and $m.realesrgan -and (Test-Path -LiteralPath (Join-Path $m.realesrgan 'realesrgan-ncnn-vulkan.exe'))) { $extras += , @('Real-ESRGAN (mejorar la resolución)', $m.realesrgan, 'carpeta') }
        if ($m.PSObject.Properties['rife'] -and $m.rife -and (Test-Path -LiteralPath (Join-Path $m.rife 'rife-ncnn-vulkan.exe'))) { $extras += , @('RIFE (cámara lenta con IA)', $m.rife, 'carpeta') }
        if ($m.PSObject.Properties['caras'] -and $m.caras -and (Test-Path -LiteralPath (Join-Path $m.caras 'face_detection_yunet_2023mar.onnx'))) { $extras += , @('YuNet (caras)', $m.caras, 'carpeta') }
        if ($m.PSObject.Properties['fondo'] -and $m.fondo -and (Test-Path -LiteralPath (Join-Path $m.fondo 'rvm_mobilenetv3_fp32.onnx'))) { $extras += , @('RobustVideoMatting (quitar el fondo)', $m.fondo, 'carpeta') }
        if ($m.PSObject.Properties['u2net'] -and $m.u2net -and (Test-Path -LiteralPath (Join-Path $m.u2net 'u2net.onnx'))) { $extras += , @('U2-Net (quitar el fondo de cualquier cosa)', $m.u2net, 'carpeta') }
        if ($m.PSObject.Properties['lama'] -and $m.lama -and (Test-Path -LiteralPath (Join-Path $m.lama 'lama_fp32.onnx'))) { $extras += , @('LaMa (borrar objetos de una foto)', $m.lama, 'carpeta') }
        if ($m.PSObject.Properties['demucs'] -and $m.demucs -and (Test-Path -LiteralPath (Join-Path $m.demucs 'htdemucs_fp16weights.onnx'))) { $extras += , @('Demucs (separar voz y música)', $m.demucs, 'carpeta') }
        if ($m.PSObject.Properties['objetos'] -and $m.objetos -and (Test-Path -LiteralPath (Join-Path $m.objetos 'vision_encoder.onnx'))) { $extras += , @('SAM 2 (seguir objetos)', $m.objetos, 'carpeta') }
        if ($m.PSObject.Properties['traducir'] -and $m.traducir -and (Test-Path -LiteralPath (Join-Path $m.traducir 'translate-es_en-1_9'))) { $extras += , @('los modelos para traducir subtítulos (Argos)', $m.traducir, 'carpeta') }
    }
    foreach ($e in $extras) {
        $quitar = $TodoLoBajado
        if (-not $quitar) { $quitar = Preguntar-SiNo ('También quito ' + $e[0] + ', que bajó el instalador? Otros programas pueden usarlo.') $false }
        if ($quitar) {
            Remove-Item -LiteralPath $e[1] -Recurse:($e[2] -eq 'carpeta') -Force
            Write-Host ('  [ok] Quitado ' + $e[0]) -ForegroundColor Green
        } else { Write-Host ('  [--] Se deja ' + $e[0] + ' en ' + $e[1]) -ForegroundColor Gray }
    }
    # yt-dlp: si el instalador lo bajó, vive en la carpeta de Moviola y se va con ella

    # ajustes, registro y caché (copias livianas para reproducir): viven en el perfil, no en la carpeta del programa
    $datos = Join-Path $env:LOCALAPPDATA 'Moviola'
    if ((Test-Path -LiteralPath $datos) -and ([System.IO.Path]::GetFullPath($datos).TrimEnd('\') -ne $Destino.TrimEnd('\'))) {
        $quitar = $TodoLoBajado
        if (-not $quitar) { $quitar = Preguntar-SiNo 'También borro tus ajustes y la caché de Moviola? (si vas a reinstalar, conviene dejarlos)' $false }
        if ($quitar) {
            # la copia de recuperación es trabajo sin guardar: no se va con «ajustes y caché». Solo se borra si se pide aparte
            # (con -TodoLoBajado nunca: ese modo no pregunta)
            $recup = @(Get-ChildItem -LiteralPath $datos -Filter 'recuperacion*.moviola' -File -ErrorAction SilentlyContinue)
            $borrarRecup = $false
            if ($recup.Count -gt 0 -and -not $TodoLoBajado) {
                $borrarRecup = Preguntar-SiNo 'Hay trabajo sin guardar de Moviola (copia de recuperación). ¿Lo borro también? Si decís que no, queda en esa carpeta.' $false
            }
            Get-ChildItem -LiteralPath $datos -Force | Where-Object { $borrarRecup -or -not ($_.Name -like 'recuperacion*.moviola') } |
                Remove-Item -Recurse -Force
            if (-not (Get-ChildItem -LiteralPath $datos -Force)) { Remove-Item -LiteralPath $datos -Force }
            Write-Host '  [ok] Ajustes y caché' -ForegroundColor Green
            if ($recup.Count -gt 0 -and -not $borrarRecup) {
                Write-Host ('  [--] Se deja el trabajo sin guardar (copia de recuperación) en ' + $datos) -ForegroundColor Gray
            }
        }
        else { Write-Host ('  [--] Se dejan los ajustes y la caché en ' + $datos) -ForegroundColor Gray }
    }

    # la carpeta del programa
    Set-Location -Path $env:TEMP
    Remove-Item -LiteralPath $Destino -Recurse -Force
    Write-Host '  [ok] Carpeta del programa' -ForegroundColor Green
    Write-Host ''
    Write-Host '  Moviola se quitó de esta PC.' -ForegroundColor Cyan
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('  No se pudo desinstalar: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
