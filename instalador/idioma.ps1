# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Opus 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
#
# El idioma del instalador y del desinstalador (los dos lo cargan con  . idioma.ps1).
#
# Igual que la app (motor/idiomas.py y web/i18n.js): el texto en castellano rioplatense es la clave, y cada idioma es un archivo
# instalador/idiomas/<código>.json que dice cómo se dice cada frase. Una clave con {} es un molde: «Bajando {} ({})...» traduce
# «Bajando yt-dlp (23 MB)...»; en la traducción, {1}, {2}… eligen el dato (o {} en orden), y cada dato también se traduce si es
# una frase conocida. Para no tener que envolver cada mensaje, Write-Host y Read-Host se reemplazan acá por versiones que
# traducen lo que muestran: lo que no está en el diccionario (una ruta, un número) sale tal cual.
# La lista de frases es instalador/idiomas/textos.json; `python traducciones.py revisar` dice qué le falta a cada idioma.

# La consola de Windows no dibuja el chino, el japonés ni el cirílico con su fuente de siempre (salen como «?»): cada nombre lleva primero
# el de siempre en letras latinas, así se reconoce aunque lo de adentro del paréntesis no se vea.
$IDIOMAS = [ordered]@{
    'es-AR' = 'Español (Argentina)'
    'es'    = 'Español (neutro)'
    'en'    = 'English'
    'pt-BR' = 'Português (Brasil)'
    'fr'    = 'Français'
    'de'    = 'Deutsch'
    'it'    = 'Italiano'
    'zh-CN' = 'Chinese (中文)'
    'ja'    = 'Japanese (日本語)'
    'ru'    = 'Russian (Русский)'
}
$script:IdiomaActual = 'es-AR'
$script:TrExactos = New-Object 'System.Collections.Generic.Dictionary[string,string]' ([System.StringComparer]::Ordinal)
$script:TrMoldes = New-Object System.Collections.ArrayList

function Normalizar-Idioma([string]$codigo) {
    if ([string]::IsNullOrWhiteSpace($codigo)) { return $null }
    $c = ($codigo.Split('.')[0]).Replace('_', '-').Trim()
    foreach ($k in $IDIOMAS.Keys) { if ($k -ieq $c) { return $k } }
    $principal = $c.Split('-')[0].ToLower()
    if ($principal -eq 'es') { if (@('es-ar', 'es-uy', 'es-py') -contains $c.ToLower()) { return 'es-AR' } else { return 'es' } }
    if ($principal -eq 'pt') { return 'pt-BR' }
    if ($principal -eq 'zh') { return 'zh-CN' }
    if ($IDIOMAS.Contains($principal)) { return $principal }
    return $null
}

# El idioma que ya eligió la persona (en «Acerca de» o en una instalación anterior): ajustes.json de la carpeta de datos.
function Idioma-Guardado {
    try {
        $ruta = Join-Path (Join-Path $env:LOCALAPPDATA 'Moviola') 'ajustes.json'
        if (-not (Test-Path -LiteralPath $ruta)) { return $null }
        $m = [regex]::Match([System.IO.File]::ReadAllText($ruta, [System.Text.Encoding]::UTF8), '"idioma"\s*:\s*"([^"]*)"')
        if ($m.Success) { return (Normalizar-Idioma $m.Groups[1].Value) }
    } catch { }
    return $null
}

function Cargar-Idioma([string]$codigo) {
    $script:IdiomaActual = $codigo
    $script:TrExactos.Clear(); $script:TrMoldes.Clear()
    if ($codigo -eq 'es-AR') { return }
    $ruta = Join-Path (Join-Path $PSScriptRoot 'idiomas') ($codigo + '.json')
    if (-not (Test-Path -LiteralPath $ruta)) { return }
    try {
        Add-Type -AssemblyName System.Web.Extensions
        $js = New-Object System.Web.Script.Serialization.JavaScriptSerializer
        $js.MaxJsonLength = 16777216
        $datos = $js.DeserializeObject([System.IO.File]::ReadAllText($ruta, [System.Text.Encoding]::UTF8))
    } catch { return }
    $moldes = @()
    foreach ($par in $datos.GetEnumerator()) {
        $clave = [string]$par.Key; $valor = [string]$par.Value
        if (-not $valor -or $clave.StartsWith('_')) { continue }
        if ($clave.Contains('{}')) {
            $re = '^' + (($clave -split '\{\}' | ForEach-Object { [regex]::Escape($_) }) -join '([\s\S]+?)') + '$'
            $moldes += [pscustomobject]@{ re = (New-Object regex $re); valor = $valor; largo = $clave.Length }
        } else { $script:TrExactos[$clave] = $valor }
    }
    foreach ($m in ($moldes | Sort-Object largo -Descending)) { [void]$script:TrMoldes.Add($m) }
}

function Rellenar([string]$valor, $datos) {
    $i = 0
    $sb = New-Object System.Text.StringBuilder
    $pos = 0
    foreach ($m in [regex]::Matches($valor, '\{(\d*)\}')) {
        [void]$sb.Append($valor.Substring($pos, $m.Index - $pos))
        if ($m.Groups[1].Value) { $k = [int]$m.Groups[1].Value - 1 } else { $k = $i; $i++ }
        if ($k -lt $datos.Count) {
            $d = [string]$datos[$k]
            $t = Buscar-Traduccion $d
            if ($null -ne $t) { $d = $t }
            [void]$sb.Append($d)
        }
        $pos = $m.Index + $m.Length
    }
    [void]$sb.Append($valor.Substring($pos))
    return $sb.ToString()
}

# La traducción de un texto (sin los espacios de los bordes), o $null si no hay.
function Buscar-Traduccion([string]$limpio) {
    if (-not $limpio -or ($script:TrExactos.Count -eq 0 -and $script:TrMoldes.Count -eq 0)) { return $null }
    $t = $null
    if ($script:TrExactos.TryGetValue($limpio, [ref]$t)) { return $t }
    foreach ($m in $script:TrMoldes) {
        $r = $m.re.Match($limpio)
        if ($r.Success) {
            $datos = @(); for ($g = 1; $g -lt $r.Groups.Count; $g++) { $datos += $r.Groups[$g].Value }
            return (Rellenar $m.valor $datos)
        }
    }
    return $null
}

# T 'texto': la traducción, respetando los espacios de los bordes (sangrías de la consola); si no hay, el texto tal cual.
function T([string]$texto) {
    if (-not $texto) { return $texto }
    $m = [regex]::Match($texto, '^(\s*)([\s\S]*?)(\s*)$')
    $t = Buscar-Traduccion $m.Groups[2].Value
    if ($null -eq $t) { return $texto }
    return $m.Groups[1].Value + $t + $m.Groups[3].Value
}

function Write-Host {
    param([Parameter(Position = 0)][object]$Object = '', [switch]$NoNewline, [System.ConsoleColor]$ForegroundColor, [System.ConsoleColor]$BackgroundColor)
    $PSBoundParameters['Object'] = (T ([string]$Object))
    Microsoft.PowerShell.Utility\Write-Host @PSBoundParameters
}

function Read-Host {
    param([Parameter(Position = 0)][object]$Prompt)
    if ($PSBoundParameters.ContainsKey('Prompt')) { $PSBoundParameters['Prompt'] = (T ([string]$Prompt)) }
    Microsoft.PowerShell.Utility\Read-Host @PSBoundParameters
}

# Las respuestas que valen como «sí» en cualquiera de los idiomas.
$RESPUESTAS_SI = @('s', 'si', 'sí', 'y', 'yes', 'j', 'ja', 'o', 'oui', 'sim', 'sì', 'д', 'да', '是', 'はい', 'ok')

# Pregunta el idioma (español de la Argentina si se aprieta Enter, o el que ya estaba elegido).
function Elegir-Idioma([string]$pedido, [bool]$silencioso) {
    $c = Normalizar-Idioma $pedido
    if ($c) { return $c }
    $defecto = Idioma-Guardado
    if (-not $defecto) { $defecto = 'es-AR' }
    if ($silencioso) { return $defecto }
    $claves = @($IDIOMAS.Keys)
    Microsoft.PowerShell.Utility\Write-Host ''
    Microsoft.PowerShell.Utility\Write-Host '  Idioma / Language' -ForegroundColor Magenta
    for ($i = 0; $i -lt $claves.Count; $i++) {
        Microsoft.PowerShell.Utility\Write-Host ('    [{0,2}] {1}' -f ($i + 1), $IDIOMAS[$claves[$i]])
    }
    $n = [array]::IndexOf($claves, $defecto) + 1
    $r = ''
    try { $r = Microsoft.PowerShell.Utility\Read-Host ('  Número / Number [Enter = ' + $n + ']') } catch { }
    $k = 0
    if ([int]::TryParse(([string]$r).Trim(), [ref]$k) -and $k -ge 1 -and $k -le $claves.Count) { return $claves[$k - 1] }
    return $defecto
}
