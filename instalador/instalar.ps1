# Moviola
# Copyright (C) 2026 Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5)
# SPDX-License-Identifier: GPL-3.0-or-later
# Este programa se distribuye SIN NINGUNA GARANTIA. Ver el archivo LICENSE.
<#
.SYNOPSIS
  Instala Moviola y, por consola, todo lo que necesita para funcionar.

.DESCRIPTION
  Sin permisos de administrador (salvo, si hace falta, para el componente WebView2 o el runtime de Visual C++, que piden el suyo).
  Instala, en este orden:
    1. Moviola (con su propio Python, sus bibliotecas y FFmpeg: viene dentro del paquete, no baja nada).
    2. whisper.cpp (whisper-cli), para transcribir subtitulos.        -> %LOCALAPPDATA%\Programs\whisper.cpp
    3. Un modelo de whisper (ggml-*.bin), a eleccion.                   -> %USERPROFILE%\whisper-modelos
    4. yt-dlp, para bajar videos o audio de YouTube (version fija; con -YtdlpUltima, la ultima).
                                                                        -> <carpeta de Moviola>\bin
    5. DeepFilterNet (deep-filter), para «Limpiar la voz (IA)».       -> %LOCALAPPDATA%\Programs\DeepFilterNet
    6. Real-ESRGAN y RIFE, para «Mejorar la resolución (IA)» y la cámara lenta con IA.
                                                                        -> %LOCALAPPDATA%\Programs\Real-ESRGAN y \RIFE
       Y los modelos de caras (YuNet), de quitar el fondo (RVM), de separar la voz de la música (Demucs) y de seguir objetos (SAM 2).
                                                                        -> %LOCALAPPDATA%\Programs\YuNet, \RVM y \Demucs, \SAM2
       Y los de traducir subtítulos entre español e inglés (Argos Translate).  -> %LOCALAPPDATA%\Programs\Argos
    7. WebView2 (la ventana de Moviola), si Windows no lo trae.
    8. Accesos directos, "Aplicaciones instaladas" de Windows y doble clic en los archivos .moviola.
  Lo que ya esta instalado en la PC no se vuelve a bajar. Todo lo que se baja se verifica con su suma SHA-256.

.EXAMPLE
  Instalar-Moviola.bat
  Instalar-Moviola.bat -Silencioso
  Instalar-Moviola.bat -Modelo small -SinYtdlp
#>
[CmdletBinding()]
param(
    [string]$Destino = (Join-Path $env:LOCALAPPDATA 'Programs\Moviola'),
    [ValidateSet('pregunta', 'turbo', 'turbo-q5', 'small', 'base', 'ninguno')][string]$Modelo = 'pregunta',
    [string]$Whisper = (Join-Path $env:LOCALAPPDATA 'Programs\whisper.cpp'),
    [string]$Modelos = (Join-Path $env:USERPROFILE 'whisper-modelos'),
    [switch]$SinWhisper,
    [switch]$SinYtdlp,
    [switch]$YtdlpUltima,
    [string]$DeepFilter = (Join-Path $env:LOCALAPPDATA 'Programs\DeepFilterNet'),
    [switch]$SinVoz,
    [string]$RealESRGAN = (Join-Path $env:LOCALAPPDATA 'Programs\Real-ESRGAN'),
    [string]$RIFE = (Join-Path $env:LOCALAPPDATA 'Programs\RIFE'),
    [switch]$SinIAImagen,
    [string]$Caras = (Join-Path $env:LOCALAPPDATA 'Programs\YuNet'),
    [switch]$SinCaras,
    [string]$Fondo = (Join-Path $env:LOCALAPPDATA 'Programs\RVM'),
    [switch]$SinFondo,
    [string]$QuitarFondo2 = (Join-Path $env:LOCALAPPDATA 'Programs\U2Net'),
    [switch]$SinU2Net,
    [string]$BorrarObjetos = (Join-Path $env:LOCALAPPDATA 'Programs\LaMa'),
    [switch]$SinLaMa,
    [string]$Demucs = (Join-Path $env:LOCALAPPDATA 'Programs\Demucs'),
    [switch]$SinDemucs,
    [string]$Traducir = (Join-Path $env:LOCALAPPDATA 'Programs\Argos'),
    [switch]$SinTraducir,
    [string]$Objetos = (Join-Path $env:LOCALAPPDATA 'Programs\SAM2\sam2.1-tiny-w8'),
    [switch]$SinObjetos,
    [switch]$SinWebView2,
    [switch]$SinAccesos,
    [switch]$SinEscritorio,
    [switch]$SinAsociar,
    [switch]$Silencioso,
    [switch]$Forzar,
    [switch]$SinSalida,
    [string]$Idioma = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
# Sin «edición rápida» en esta ventana: con ella, un clic adentro la pone en modo «Seleccionar» y Windows PAUSA el instalador hasta
# que se aprieta una tecla. Parece colgado (le pasó a Diego en una notebook, 2026-12-05). Solo cambia esta ventana, no la configuración.
try {
    Add-Type -Namespace Moviola -Name Consola -ErrorAction SilentlyContinue -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32.dll")] public static extern System.IntPtr GetStdHandle(int n);
[System.Runtime.InteropServices.DllImport("kernel32.dll")] public static extern bool GetConsoleMode(System.IntPtr h, out uint m);
[System.Runtime.InteropServices.DllImport("kernel32.dll")] public static extern bool SetConsoleMode(System.IntPtr h, uint m);
'@
    $entrada = [Moviola.Consola]::GetStdHandle(-10)
    $modo = [uint32]0
    if ([Moviola.Consola]::GetConsoleMode($entrada, [ref]$modo)) {
        [void][Moviola.Consola]::SetConsoleMode($entrada, (($modo -band (-bnot [uint32]0x40)) -bor [uint32]0x80))   # sin QUICK_EDIT, con EXTENDED_FLAGS
    }
} catch { }

# El idioma de los mensajes (ver idioma.ps1): Write-Host y Read-Host traducen lo que muestran.
. (Join-Path $PSScriptRoot 'idioma.ps1')

# ----------------------------------------------------------------------------------------------------------- lo que se baja

$MODELO_POR_DEFECTO = 'turbo-q5'
$CATALOGO = [ordered]@{
    'turbo'    = @{ archivo = 'ggml-large-v3-turbo.bin';     bytes = 1624555275; sha = '1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69'
                    texto = 'large-v3-turbo completo: la mejor calidad' }
    'turbo-q5' = @{ archivo = 'ggml-large-v3-turbo-q5_0.bin'; bytes = 574041195;  sha = '394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2'
                    texto = 'large-v3-turbo comprimido: casi igual de bueno, ocupa un tercio' }
    'small'    = @{ archivo = 'ggml-small.bin';              bytes = 487601967;  sha = '1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b'
                    texto = 'small: más rápido, sirve para voz clara' }
    'base'     = @{ archivo = 'ggml-base.bin';               bytes = 147951465;  sha = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'
                    texto = 'base: el más liviano, se equivoca más' }
}
# revisión fija del repositorio de los modelos (la del 29 de octubre de 2024); cada archivo, además, se comprueba por su SHA-256
$URL_MODELOS = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/'
# whisper.cpp: una version fija, la que se probo con Moviola (la ultima "etiquetada" no trae programas para Windows)
$WHISPER_ZIP = @{ url = 'https://github.com/ggml-org/whisper.cpp/releases/download/b5454/whisper-bin-x64.zip'
                  sha = '6ba69e3482d7826214f90a6a9c84ca07782aec1e1d0c6a7c30c994fd5d816ccb'; version = 'b5454' }
# yt-dlp: una version fija con su SHA-256 escrito aca (verificado contra el SHA2-256SUMS de esa version y contra GitHub). YouTube
# cambia seguido: si deja de bajar, se actualiza esta version, o se instala con -YtdlpUltima (la ultima, verificada solo con las
# sumas que publica el mismo sitio).
$YTDLP_FIJO = @{ url = 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.23/yt-dlp.exe'
                 sha = '622ed48023cac1daa52a3bf3a6ac38f03514de214b5f0fa069389fd0f6d17e5c'; version = '2026.11.23' }
$YTDLP_URL = 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe'
$YTDLP_SUMAS = 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS'
# Deno: el motor de JavaScript que yt-dlp necesita para YouTube. Version fija; el SHA-256 es el que GitHub publica de ese archivo.
# (La constante no se puede llamar $Deno: se confundiria con la variable de mas abajo.)
$DENO_ZIP = @{ url = 'https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-pc-windows-msvc.zip'
               sha = 'cba84b26e0df5ae7f74fc66b86a95b866872a86292ebd84fa1e959927edd93bf'; version = '2.9.8' }
# DeepFilterNet (limpiar la voz): una version fija, la que se probo con Moviola. (Ojo: PowerShell no distingue mayusculas, por eso
# esta constante no se puede llamar como el parametro $DeepFilter.)
$DF_EXE = @{ url = 'https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-pc-windows-msvc.exe'
             sha = '75e11fa16445f560cb6b021521ddb89e89270d13b83089705d98776f58fd7915'; version = '0.5.6'; bytes = 26912256 }
# IA para la imagen: versiones fijas, las que se probaron con Moviola. De cada .zip se saca solo lo que hace falta (del de RIFE, que trae
# muchos modelos, solo rife-v4.6). (Las constantes no se pueden llamar como los parametros $RealESRGAN y $RIFE.)
$ESRGAN_ZIP = @{ url = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip'
                 sha = 'abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d'; version = '0.2.5.0'; bytes = 45474481 }
$RIFE_ZIP = @{ url = 'https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-windows.zip'
               sha = 'd8e4d772d26cd8006ef0ad0bc82eb191b53c68677d1ae2f42506d74cbbbea606'; version = '20221029'; bytes = 431540241 }
# Caras (difuminar caras, seguir a la persona): el modelo YuNet de OpenCV Zoo (MIT), un archivo de 230 KB. (La constante no se puede
# llamar como el parametro $Caras.)
$YUNET = @{ url = 'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
            sha = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'; archivo = 'face_detection_yunet_2023mar.onnx'; bytes = 232589 }
# Quitar el fondo: RobustVideoMatting MobileNetV3 (Peter Lin y otros, GPL-3.0), 15 MB, de la version 1.0.0 publicada por sus autores.
$RVM = @{ url = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
          sha = '88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828'; archivo = 'rvm_mobilenetv3_fp32.onnx'; bytes = 14975696 }
# Aerografo, quitar el fondo de cualquier cosa: U2-Net (Xuebin Qin y otros, Apache-2.0) en ONNX, 176 MB, de la version 0.0.0 de rembg (MIT).
$U2NET = @{ url = 'https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx'
            sha = '8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491'; archivo = 'u2net.onnx'; bytes = 175997641 }
# Aerografo, borrar objetos de una foto: LaMa (Samsung AI Center, Apache-2.0) en ONNX por Carve, 208 MB. El codigo y los pesos son Apache-2.0,
# pero se entreno con Places365, cuyas condiciones de descarga son de investigacion y educacion: por eso se baja aparte y pregunta.
$LAMA = @{ url = 'https://huggingface.co/Carve/LaMa-ONNX/resolve/c3c0c9e468934d62e79c329e35d82dd09ff8c444/lama_fp32.onnx'
           sha = '1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6'; archivo = 'lama_fp32.onnx'; bytes = 208044816 }
# Separar voz y musica: HT-Demucs (Meta, MIT) pasado a ONNX por StemSplit (MIT), 166 MB, una revision fija. (La constante no se
# puede llamar como el parametro $Demucs.)
$SEPARADOR = @{ url = 'https://huggingface.co/StemSplitio/htdemucs-onnx/resolve/d54ed9eb60e258ea82131c6ee14578628816456a/htdemucs_fp16weights.onnx'
                sha = 'd05c269d0178d2a72ad484b10b11dd370193fc923201c3b27a99f848745db70a'; archivo = 'htdemucs_fp16weights.onnx'; bytes = 165612636 }
# Traducir subtitulos: modelos de Argos Translate (CTranslate2), uno por direccion. El de espanol a ingles deriva de OPUS-MT
# (CC-BY 4.0). De cada .argosmodel (un .zip) se saca solo lo que usa Moviola (no la carpeta stanza). (La constante no se puede
# llamar como el parametro $Traducir.)
$TRADUCTORES = @(
    @{ url = 'https://argos-net.com/v1/translate-es_en-1_9.argosmodel'; sha = 'c54df2b62fceaf54a3ce5d97db6bf56efd7940063329f6778f4212d2acb370d4'
       carpeta = 'translate-es_en-1_9'; quitar = 'translate-es_en-1_9/'; bytes = 285208831; texto = 'español a inglés' },
    @{ url = 'https://argos-net.com/v1/translate-en_es-1_0.argosmodel'; sha = 'd698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4'
       carpeta = 'translate-en_es-1_0'; quitar = 'en_es/'; bytes = 87503191; texto = 'inglés a español' }
)
 # Seguir objetos (difuminar un objeto, pegar un logo): SAM 2.1 Hiera-Tiny (Meta, Apache-2.0) pasado a ONNX y cuantizado a int8 por
# auiphc (Apache-2.0), 74 MB en 6 archivos, una revision fija. (La constante no se puede llamar como el parametro $Objetos.)
$SAM2_BASE = 'https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/'
$SAM2 = @(
    @{ ruta = 'int8/w8/vision_encoder.onnx'; archivo = 'vision_encoder.onnx'; sha = '946b521f869e1db916d915a7dbb7dfd031149ab8b46ccf8b1898f5ee63744007'; bytes = 53065217 },
    @{ ruta = 'int8/w8/mask_decoder.onnx'; archivo = 'mask_decoder.onnx'; sha = 'f52a359227f83e18046de798ca1b59d806d8c8c62e70c95966a1bf2e5e233bef'; bytes = 4775969 },
    @{ ruta = 'int8/w8/memory_attention.onnx'; archivo = 'memory_attention.onnx'; sha = '1480d10d79d3cf87c7b26572ad1f93adf4f728494e63967eebdfad8467228420'; bytes = 14659629 },
    @{ ruta = 'int8/w8/memory_encoder.onnx'; archivo = 'memory_encoder.onnx'; sha = '4a5356ffa889c0d90d57d008b3444f284ce266ec368a71eb7e9377b997c2360f'; bytes = 1506814 },
    @{ ruta = 'int8/w8/pointer_tpos.onnx'; archivo = 'pointer_tpos.onnx'; sha = 'c1534704701e19df26ea1a75c838ed1f4ed3fe6d05990cadcd9ca56c9bc5a958'; bytes = 18917 },
    @{ ruta = 'constants.json'; archivo = 'constants.json'; sha = '172edc70e892aab0aef6caedf97b8e4091fbf6c5d26dac5fd9ea69d093d927d3'; bytes = 9922 }
)
$WEBVIEW2_URL = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703'
$VCREDIST_URL = 'https://aka.ms/vs/17/release/vc_redist.x64.exe'

$MARCA = '.moviola-instalado'
$MotivoMarca = ''
$WhisperElegido = $PSBoundParameters.ContainsKey('Whisper')     # (dentro de una funcion, $PSBoundParameters seria el de la funcion)
$ModelosElegido = $PSBoundParameters.ContainsKey('Modelos')
$RAIZ = Split-Path -Parent $PSScriptRoot
$PAQUETE = Join-Path $RAIZ 'paquete'
$resumen = New-Object System.Collections.ArrayList
$avisos = New-Object System.Collections.ArrayList

# ----------------------------------------------------------------------------------------------------------- utilidades

function Titulo([string]$t) { Write-Host ''; Write-Host $t -ForegroundColor Cyan }
function Bien([string]$t) { Write-Host ('  [ok] ' + (T $t)) -ForegroundColor Green }
function Info([string]$t) { Write-Host ('       ' + $t) }
function Ojo([string]$t) { $t = T $t; Write-Host ('  [!]  ' + $t) -ForegroundColor Yellow; [void]$avisos.Add($t) }
function Resumir([string]$nombre, [string]$estado, [string]$detalle) { [void]$resumen.Add(@{ nombre = $nombre; estado = $estado; detalle = $detalle }) }

function Preguntar-SiNo([string]$texto, [bool]$defecto) {
    if ($Silencioso) { return $defecto }
    $sufijo = if ($defecto) { T '[S/n]' } else { T '[s/N]' }
    try { $r = Read-Host ('  ' + (T $texto) + ' ' + $sufijo) } catch { return $defecto }
    if ([string]::IsNullOrWhiteSpace($r)) { return $defecto }
    return ($r.Trim().ToLower() -in $RESPUESTAS_SI)
}

function Formato-Tamano([double]$bytes) {
    if ($bytes -ge 1GB) { return ('{0:N1} GB' -f ($bytes / 1GB)) }
    return ('{0:N0} MB' -f ($bytes / 1MB))
}

function Espacio-Libre([string]$carpeta) {
    try {
        $letra = [System.IO.Path]::GetPathRoot((Resolve-Path -LiteralPath $carpeta -ErrorAction Stop).Path).Substring(0, 1)
        return (Get-PSDrive -Name $letra -ErrorAction Stop).Free
    } catch { return [double]::MaxValue }
}

function Hay-Internet {
    if ($env:MOVIOLA_SIN_INTERNET -eq '1') { return $false }     # solo para probar el camino sin conexion
    try {
        $r = Invoke-WebRequest -Uri 'https://github.com' -Method Head -UseBasicParsing -TimeoutSec 15
        return $true
    } catch { return $false }
}

# Baja un archivo con curl.exe (viene con Windows 10/11; muestra el avance y retoma si se corta) o, si no esta, con BITS.
# Lo deja en $archivo solo si la suma SHA-256 coincide (cuando se conoce).
function Descargar([string]$url, [string]$archivo, [string]$sha = '') {
    $carpeta = Split-Path -Parent $archivo
    if (-not (Test-Path -LiteralPath $carpeta)) { New-Item -ItemType Directory -Path $carpeta -Force | Out-Null }
    $parte = $archivo + '.part'
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    for ($intento = 1; $intento -le 2; $intento++) {
        $codigo = 0
        if ($curl) {
            & $curl.Source -L --fail --retry 5 --retry-delay 3 --connect-timeout 20 -C - -o $parte $url
            $codigo = $LASTEXITCODE
        } else {
            try { Start-BitsTransfer -Source $url -Destination $parte -ErrorAction Stop } catch { $codigo = 1 }
        }
        if (-not (Test-Path -LiteralPath $parte)) { continue }
        if ($sha) {
            $h = (Get-FileHash -LiteralPath $parte -Algorithm SHA256).Hash
            if ($h -ne $sha.ToUpper()) {
                Info 'La suma de verificación no coincide: empiezo de nuevo.'
                Remove-Item -LiteralPath $parte -Force
                continue
            }
        } elseif ($codigo -ne 0) { continue }
        Move-Item -LiteralPath $parte -Destination $archivo -Force
        return $true
    }
    if (Test-Path -LiteralPath $parte) { Remove-Item -LiteralPath $parte -Force -ErrorAction SilentlyContinue }
    return $false
}

function Descomprimir([string]$zip, [string]$carpeta) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    if (Test-Path -LiteralPath $carpeta) { Remove-Item -LiteralPath $carpeta -Recurse -Force }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $carpeta)
}

function Extraer-Partes([string]$zip, [string]$carpeta, [string]$quitar, [string[]]$quedarse) {
    # Saca del .zip solo las entradas que empiezan con alguno de $quedarse (despues de sacarles el prefijo $quitar)
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $z = [System.IO.Compression.ZipFile]::OpenRead($zip)
    $n = 0
    $raiz = [System.IO.Path]::GetFullPath($carpeta).TrimEnd('\') + '\'
    try {
        foreach ($e in $z.Entries) {
            if (-not $e.Name) { continue }
            $rel = $e.FullName
            if ($quitar -and $rel.StartsWith($quitar)) { $rel = $rel.Substring($quitar.Length) }
            if (-not ($quedarse | Where-Object { $rel -eq $_ -or $rel.StartsWith($_ + '/') })) { continue }
            $destino = [System.IO.Path]::GetFullPath((Join-Path $carpeta ($rel -replace '/', '\')))
            # una entrada con «..» no puede escribir fuera de la carpeta, aunque el .zip venga de una fuente confiable
            if (-not $destino.StartsWith($raiz, [StringComparison]::OrdinalIgnoreCase)) { throw ('El archivo ' + $zip + ' tiene una entrada que sale de su carpeta: ' + $e.FullName) }
            New-Item -ItemType Directory -Path (Split-Path -Parent $destino) -Force | Out-Null
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $destino, $true)
            $n++
        }
    } finally { $z.Dispose() }
    return $n
}

function Nuevo-Acceso([string]$ruta, [string]$objetivo, [string]$argumentos, [string]$carpeta, [string]$icono, [string]$descripcion) {
    $sh = New-Object -ComObject WScript.Shell
    $a = $sh.CreateShortcut($ruta)
    $a.TargetPath = $objetivo
    $a.Arguments = $argumentos
    $a.WorkingDirectory = $carpeta
    if ($icono -and (Test-Path -LiteralPath $icono)) { $a.IconLocation = $icono }
    $a.Description = $descripcion
    $a.Save()
}

function Avisar-Al-Explorador {
    try {
        Add-Type -Namespace Moviola -Name Shell -MemberDefinition '[System.Runtime.InteropServices.DllImport("shell32.dll")] public static extern void SHChangeNotify(int e, uint f, IntPtr a, IntPtr b);' -ErrorAction SilentlyContinue
        [Moviola.Shell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
    } catch { }
}

# ----------------------------------------------------------------------------------------------------------- lo que ya hay

function Buscar-Whisper {
    if (-not $Forzar) {
        if ($WhisperElegido) {
            $c = Join-Path $Whisper 'whisper-cli.exe'
            if (Test-Path -LiteralPath $c) { return $c }
            return $null
        }
        $g = Get-Command whisper-cli -ErrorAction SilentlyContinue
        if ($g) { return $g.Source }
        foreach ($c in @((Join-Path $env:LOCALAPPDATA 'Programs\whisper.cpp\whisper-cli.exe'), (Join-Path $env:USERPROFILE 'whisper.cpp\build\bin\whisper-cli.exe'))) {
            if (Test-Path -LiteralPath $c) { return $c }
        }
    }
    return $null
}

function Buscar-Modelo {
    if ($Forzar) { return $null }
    $carpetas = @()
    if ($ModelosElegido) { $carpetas = @($Modelos) }
    else {
        if ($env:WHISPER_MODEL -and (Test-Path -LiteralPath $env:WHISPER_MODEL)) { return $env:WHISPER_MODEL }
        $carpetas = @((Join-Path $env:USERPROFILE 'whisper-modelos'), (Join-Path $env:USERPROFILE 'whisper.cpp\models'))
    }
    foreach ($c in $carpetas) {
        if (Test-Path -LiteralPath $c) {
            $f = Get-ChildItem -LiteralPath $c -Filter 'ggml-*.bin' -File -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 1
            if ($f) { return $f.FullName }
        }
    }
    return $null
}

function Buscar-Ytdlp {
    if (-not $Forzar) {
        $g = Get-Command yt-dlp -ErrorAction SilentlyContinue
        if ($g) { return $g.Source }
        $propio = Join-Path $Destino 'bin\yt-dlp.exe'
        if (Test-Path -LiteralPath $propio) { return $propio }
        $base = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
        if (Test-Path -LiteralPath $base) {
            foreach ($d in (Get-ChildItem -LiteralPath $base -Directory -Filter 'yt-dlp.yt-dlp*' -ErrorAction SilentlyContinue)) {
                $c = Join-Path $d.FullName 'yt-dlp.exe'
                if (Test-Path -LiteralPath $c) { return $c }
            }
        }
    }
    return $null
}

# Solo mira donde Moviola despues lo busca (motor\descargas.py): el PATH, su carpeta de programas y su propia carpeta bin.
function Buscar-Deno {
    if (-not $Forzar) {
        $g = Get-Command deno -ErrorAction SilentlyContinue
        if ($g) { return $g.Source }
        foreach ($c in @((Join-Path $Destino 'bin\deno.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\deno\deno.exe'))) {
            if (Test-Path -LiteralPath $c) { return $c }
        }
    }
    return $null
}

function Buscar-DeepFilter {
    if (-not $Forzar) {
        $g = Get-Command deep-filter -ErrorAction SilentlyContinue
        if ($g) { return $g.Source }
        $c = Join-Path $DeepFilter 'deep-filter.exe'
        if (Test-Path -LiteralPath $c) { return $c }
    }
    return $null
}

function Buscar-IAImagen([string]$carpeta, [string]$exe) {
    if (-not $Forzar) {
        $g = Get-Command ($exe -replace '\.exe$', '') -ErrorAction SilentlyContinue
        if ($g) { return $g.Source }
        $c = Join-Path $carpeta $exe
        if (Test-Path -LiteralPath $c) { return $c }
    }
    return $null
}

function Hay-WebView2 {
    $guid = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($k in @("HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$guid", "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid", "HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$guid")) {
        try {
            $v = (Get-ItemProperty -LiteralPath $k -Name pv -ErrorAction Stop).pv
            if ($v -and $v -ne '0.0.0.0') { return $true }
        } catch { }
    }
    return $false
}

# Los instaladores de Microsoft (WebView2, Visual C++) se ejecutan solo si traen una firma digital valida de Microsoft.
function Firma-De-Microsoft([string]$archivo) {
    try {
        $f = Get-AuthenticodeSignature -LiteralPath $archivo
        return ($f.Status -eq 'Valid' -and $f.SignerCertificate -and $f.SignerCertificate.Subject -match 'O=Microsoft Corporation')
    } catch { return $false }
}

function Probar-Programa([string]$exe, [string[]]$argumentos) {
    try {
        $texto = ($argumentos | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '     # Start-Process no entrecomilla solo
        $p = Start-Process -FilePath $exe -ArgumentList $texto -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $env:TEMP 'moviola-prueba.out') -RedirectStandardError (Join-Path $env:TEMP 'moviola-prueba.err')
        # Con tope: la primera vez el antivirus revisa cada biblioteca recién copiada y puede tardar; si pasa de 5 minutos no se
        # espera más (antes se esperaba para siempre y el instalador parecía colgado).
        $null = $p.Handle          # sin esto, PowerShell 5.1 no guarda el código de salida ($p.ExitCode queda vacío)
        if (-not $p.WaitForExit(300000)) {
            try { $p.Kill() } catch { }
            Ojo ('La prueba de ' + (Split-Path -Leaf $exe) + ' tardó más de 5 minutos (¿el antivirus revisando los archivos nuevos?): sigo igual.')
            return 0
        }
        return $p.ExitCode
    } catch { return -1 }
}

# ----------------------------------------------------------------------------------------------------------- manifiesto

function Leer-Manifiesto([string]$carpeta) {
    $f = Join-Path $carpeta $MARCA
    if (Test-Path -LiteralPath $f) {
        try { return (Get-Content -LiteralPath $f -Raw -Encoding UTF8 | ConvertFrom-Json) }
        catch { $script:MotivoMarca = 'la marca ' + $MARCA + ' está pero no se pudo leer: ' + $_.Exception.Message }
    } else { $script:MotivoMarca = 'no tiene la marca ' + $MARCA }
    return $null
}

# Una carpeta con Moviola adentro pero sin la marca: queda así si una instalación anterior se cortó antes del final
# (la marca se escribía recién al terminar). Devuelve la versión que tiene, o $null si no parece Moviola.
function Parece-Moviola([string]$carpeta) {
    $app = Join-Path $carpeta 'app.py'
    if (-not (Test-Path -LiteralPath $app -PathType Leaf)) { return $null }
    if (-not (Test-Path -LiteralPath (Join-Path $carpeta 'web\index.html') -PathType Leaf)) { return $null }
    if (-not (Test-Path -LiteralPath (Join-Path $carpeta 'motor') -PathType Container)) { return $null }
    $texto = ''
    try { $texto = Get-Content -LiteralPath $app -Raw -Encoding UTF8 } catch { return $null }
    if ($texto -notmatch 'Moviola') { return $null }
    # Desde la 1.3.0 la versión está en api\base.py; antes, en app.py.
    $base = Join-Path $carpeta 'api\base.py'
    if (Test-Path -LiteralPath $base -PathType Leaf) {
        try { $texto = (Get-Content -LiteralPath $base -Raw -Encoding UTF8) + "`n" + $texto } catch { }
    }
    if ($texto -match "(?m)^VERSION\s*=\s*'([0-9][0-9.]*)'") { return $Matches[1] }
    return $null
}

# Sin la marca, Moviola guarda sus ajustes y la copia de recuperación al lado del programa (ver _carpeta_de_datos en app.py).
# Antes de borrar la versión anterior se pasan a %LOCALAPPDATA%\Moviola, que es donde los busca una instalación con la marca.
# Si allá ya hay uno más nuevo, se deja ese; el de la carpeta vieja queda al lado como «.anterior». La caché no se lleva (se rehace sola).
function Rescatar-Datos([string]$carpeta) {
    $perfil = Join-Path $env:LOCALAPPDATA 'Moviola'
    # la copia de recuperación: recuperacion.moviola (hasta la 1.2.3) o una por cada ventana abierta (recuperacion-<proceso>.moviola)
    $nombres = @('ajustes.json') + @(Get-ChildItem -LiteralPath $carpeta -Filter 'recuperacion*.moviola' -File -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
    foreach ($nombre in $nombres) {
        $origen = Join-Path $carpeta $nombre
        if (-not (Test-Path -LiteralPath $origen -PathType Leaf)) { continue }
        try {
            New-Item -ItemType Directory -Path $perfil -Force | Out-Null
            $destinoDato = Join-Path $perfil $nombre
            if ((Test-Path -LiteralPath $destinoDato) -and ((Get-Item -LiteralPath $destinoDato).LastWriteTime -ge (Get-Item -LiteralPath $origen).LastWriteTime)) {
                Copy-Item -LiteralPath $origen -Destination ($destinoDato + '.anterior') -Force -ErrorAction Stop
            } else {
                Copy-Item -LiteralPath $origen -Destination $destinoDato -Force -ErrorAction Stop
                Bien ('Guardé ' + $nombre + ' de la versión anterior en ' + $perfil + '.')
            }
        } catch { throw ('No pude guardar ' + $nombre + ' antes de borrar la versión anterior (' + $_.Exception.Message + '): no borro nada.') }
    }
}

# ============================================================================================================ programa
# ----------------------------------------------------------------------------------------------------------- 0. el punto de partida

$registro = Join-Path $env:TEMP 'moviola-instalacion.log'
try { Start-Transcript -Path $registro -Force | Out-Null } catch { }

try {
    # El idioma: el de -Idioma, si no se pregunta (Enter = el que ya estaba elegido, o español de la Argentina)
    $idiomaPedido = $Idioma
    $Idioma = Elegir-Idioma $idiomaPedido ([bool]$Silencioso)
    $guardarIdioma = (-not $Silencioso) -or [bool](Normalizar-Idioma $idiomaPedido)
    Cargar-Idioma $Idioma

    Write-Host ''
    Write-Host '  MOVIOLA - instalador' -ForegroundColor Magenta
    Write-Host '  Editor de video y audio, local. Software libre (GNU GPL v3 o posterior), sin ninguna garantía.'
    Write-Host '  Autores: Diego Bertelli y Claude (Anthropic, Claude Sonnet 5.5).'

    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Moviola necesita Windows de 64 bits.' }
    if ($PSVersionTable.PSVersion.Major -lt 5) { throw 'Hace falta Windows PowerShell 5 o más nuevo (viene con Windows 10 y 11).' }
    if (-not (Test-Path -LiteralPath (Join-Path $PAQUETE 'app.py')) -or -not (Test-Path -LiteralPath (Join-Path $PAQUETE 'python\pythonw.exe'))) {
        throw ('No encuentro el programa para instalar en ' + $PAQUETE + '. Descomprimí todo el instalador (no ejecutes Instalar-Moviola.bat desde adentro del .zip).')
    }
    $version = '?'
    $m = Select-String -LiteralPath (Join-Path $PAQUETE 'api\base.py'), (Join-Path $PAQUETE 'app.py') -Pattern "^VERSION\s*=\s*'([^']+)'" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m) { $version = $m.Matches[0].Groups[1].Value }
    $Destino = [System.IO.Path]::GetFullPath($Destino)
    Write-Host ('  Versión ' + $version + '  ->  ' + $Destino) -ForegroundColor Gray

    $internet = $null     # se averigua la primera vez que hace falta
    function Conexion { if ($null -eq $script:internet) { $script:internet = (Hay-Internet) }; return $script:internet }

    # ------------------------------------------------------------------------------------------------------- 1. Moviola
    Titulo '[1/8] Moviola'
    $anterior = Leer-Manifiesto $Destino
    $apartada = ''
    if (-not $anterior -and (Test-Path -LiteralPath $Destino)) {
        $vieja = Parece-Moviola $Destino
        if ($vieja) {
            # Sin la marca, «parece Moviola» no alcanza para borrar una carpeta entera: podría ser el código fuente (con .git y
            # las pruebas) o una copia portátil con proyectos guardados adentro. Eso no se toca nunca.
            $ajeno = @('.git', 'pruebas', 'docs') | Where-Object { Test-Path -LiteralPath (Join-Path $Destino $_) }
            $ajeno += @(Get-ChildItem -LiteralPath $Destino -Filter '*.moviola' -File -ErrorAction SilentlyContinue |
                        Where-Object { $_.Name -notlike 'recuperacion*.moviola' } | ForEach-Object { $_.Name })
            if ($ajeno.Count -gt 0) {
                throw ('La carpeta ' + $Destino + ' tiene Moviola pero también otras cosas (' + (($ajeno | Select-Object -First 4) -join ', ') +
                       '): no la borro. Elegí otra con  -Destino "C:\otra\carpeta".')
            }
            if (-not $Silencioso) {
                Ojo ('En ' + $Destino + ' hay una instalación de Moviola ' + $vieja + ' que no llegó al final. Para completarla tengo que borrar esa carpeta entera.')
                $r = ''
                try { $r = Read-Host ('  Para confirmar, escribí el nombre de la carpeta (' + (Split-Path -Leaf $Destino) + ')') } catch { }
                if ($r.Trim() -ne (Split-Path -Leaf $Destino)) { throw 'No confirmaste: no toqué nada.' }
            }
            Info ('Encontré Moviola ' + $vieja + ' de una instalación que no llegó al final: la completo.')
            $anterior = [pscustomobject]@{ version = $vieja }
        }
    }
    if (Test-Path -LiteralPath $Destino) {
        $hay = @(Get-ChildItem -LiteralPath $Destino -Force -ErrorAction SilentlyContinue)
        if ($hay.Count -gt 0 -and -not $anterior) {
            throw ('La carpeta ' + $Destino + ' ya existe, tiene archivos y no la creó este instalador: no la toco. Elegí otra con  -Destino "C:\otra\carpeta".' +
                   ' (Detalle: ' + $script:MotivoMarca + '; no tiene app.py, web y motor de Moviola.)')
        }
    }
    if ($anterior) {
        $prefijoDestino = $Destino.TrimEnd('\') + '\'      # con la barra final: ...\Moviola2 no es ...\Moviola
        $corren = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($prefijoDestino, [StringComparison]::OrdinalIgnoreCase) })
        if ($corren.Count -gt 0) {
            Ojo 'Moviola está abierto. Hay que cerrarlo para actualizarlo.'
            if (Preguntar-SiNo 'Lo cierro ahora (se pierde lo que no se haya guardado)?' $false) {
                $corren | ForEach-Object { try { $_.Kill() } catch { } }
                Start-Sleep -Seconds 2
            } else { throw 'Cerrá Moviola y volvé a ejecutar el instalador.' }
        }
        Info ('Ya hay una versión instalada (' + $anterior.version + '): la borro entera y pongo la nueva. Tus ajustes se conservan (en %LOCALAPPDATA%\Moviola).')
        Rescatar-Datos $Destino
        # Primero se aparta (un renombre: o sale entero o no cambia nada) y recién con la nueva copiada se borra.
        # Así, si algo la tiene tomada, la instalación vieja queda como estaba en vez de a medio borrar.
        $apartada = $Destino.TrimEnd('\') + '.anterior-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
        try { Rename-Item -LiteralPath $Destino -NewName (Split-Path -Leaf $apartada) -ErrorAction Stop }
        catch { throw ('No pude sacar la versión anterior de ' + $Destino + ': algo la está usando (' + $_.Exception.Message + '). Cerrá Moviola y cualquier ventana abierta en esa carpeta, y volvé a ejecutar el instalador.') }
    }
    New-Item -ItemType Directory -Path $Destino -Force | Out-Null
    if ((Espacio-Libre $Destino) -lt 1.2GB) { throw 'No hay lugar en el disco (Moviola ocupa unos 600 MB).' }
    Info 'Copiando los archivos...'
    & robocopy.exe $PAQUETE $Destino /E /NFL /NDL /NJH /NJS /NP /R:2 /W:2 | Out-Null
    if ($LASTEXITCODE -ge 8) {
        $codigoCopia = $LASTEXITCODE
        if ($apartada -and (Test-Path -LiteralPath $apartada)) {      # se vuelve a poner la anterior, que andaba
            Remove-Item -LiteralPath $Destino -Recurse -Force -ErrorAction SilentlyContinue
            Rename-Item -LiteralPath $apartada -NewName (Split-Path -Leaf $Destino) -ErrorAction SilentlyContinue
        }
        throw ('No pude copiar los archivos (robocopy devolvió ' + $codigoCopia + '). La versión anterior quedó como estaba.')
    }
    $global:LASTEXITCODE = 0
    # Si el .zip se bajo de internet (OneDrive, GitHub, un correo), Windows marca cada archivo como «venido de internet» y .NET
    # se niega a cargar Python.Runtime.dll: la ventana propia no abre y Moviola cae al navegador (visto en una notebook, 2026-12-05).
    Get-ChildItem -LiteralPath $Destino -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue
    if ($apartada) {
        Remove-Item -LiteralPath $apartada -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $apartada) { Ojo ('No pude borrar del todo la versión anterior: quedó en ' + $apartada + ' y se puede borrar a mano.') }
        else { Bien ('Versión anterior (' + $anterior.version + ') borrada.') }
    }
    # Marca provisoria: si la instalación se corta de acá al final, la próxima vez se reconoce la carpeta y se actualiza.
    # (Se conservan los datos de la anterior para que el desinstalador sepa qué bajó.)
    $provisoria = [ordered]@{ version = $version; fecha = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'); destino = $Destino; incompleta = $true }
    foreach ($campo in @('whisper', 'modelo', 'ytdlp', 'deepfilter', 'realesrgan', 'rife', 'caras', 'u2net', 'lama', 'accesos')) {
        if ($anterior -and $anterior.PSObject.Properties[$campo]) { $provisoria[$campo] = $anterior.$campo }
    }
    [System.IO.File]::WriteAllText((Join-Path $Destino $MARCA), ($provisoria | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false)))
    Info 'Probando que Moviola arranque (la primera vez el antivirus revisa los archivos nuevos: puede tardar un par de minutos)...'
    $py = Join-Path $Destino 'python\python.exe'
    $c = Probar-Programa $py @('-I', '-c', 'import av, webview, PIL, numpy')
    if ($c -ne 0) { throw 'El Python de Moviola no arranca en esta PC (falta algo de Windows).' }
    Bien ('Moviola ' + $version + ' copiado y probado (Python, PyAV, pywebview, Pillow, NumPy).')
    $c = Probar-Programa $py @('-I', '-c', 'import onnxruntime')
    if ($c -ne 0) { Ojo 'ONNX Runtime no arranca en esta PC: «Difuminar caras» y «Seguir a la persona» no van a andar.' }
    Resumir 'Moviola' 'ok' ($version + ' en ' + $Destino)

    # FFmpeg: viene en el paquete; si el paquete se armó sin él, se busca en la PC
    Titulo '[2/8] FFmpeg'
    $ffmpegPropio = Join-Path $Destino 'bin\ffmpeg.exe'
    if ((Test-Path -LiteralPath $ffmpegPropio) -and (Test-Path -LiteralPath (Join-Path $Destino 'bin\ffprobe.exe'))) {
        $v = ''
        try { $v = ((& $ffmpegPropio -version 2>&1 | Select-Object -First 1) -replace '^ffmpeg version\s+(\S+).*$', '$1') } catch { }
        Bien ('FFmpeg viene incluido (' + $v + ').')
        Resumir 'FFmpeg' 'ok' ('incluido: ' + $v)
    } else {
        $g = Get-Command ffmpeg -ErrorAction SilentlyContinue
        $gp = Get-Command ffprobe -ErrorAction SilentlyContinue
        if ($g -and $gp) {
            Bien ('FFmpeg ya está en la PC: ' + $g.Source)
            Resumir 'FFmpeg' 'ok' ('de la PC: ' + $g.Source)
        } else {
            Ojo 'Este paquete no trae FFmpeg y la PC tampoco lo tiene. Intento instalarlo con winget (Gyan.FFmpeg).'
            $w = Get-Command winget -ErrorAction SilentlyContinue
            $logrado = $false
            if ($w -and (Conexion)) {
                & $w.Source install --id Gyan.FFmpeg -e --silent --accept-package-agreements --accept-source-agreements
                $base = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
                $ff = Get-ChildItem -LiteralPath $base -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Where-Object { $_.FullName -like '*Gyan.FFmpeg*' } | Select-Object -First 1
                if ($ff) {
                    New-Item -ItemType Directory -Path (Join-Path $Destino 'bin') -Force | Out-Null
                    Copy-Item -LiteralPath $ff.FullName -Destination (Join-Path $Destino 'bin\ffmpeg.exe') -Force
                    Copy-Item -LiteralPath (Join-Path $ff.DirectoryName 'ffprobe.exe') -Destination (Join-Path $Destino 'bin\ffprobe.exe') -Force
                    $logrado = $true
                }
            }
            if ($logrado) { Bien 'FFmpeg instalado y copiado a la carpeta de Moviola.'; Resumir 'FFmpeg' 'ok' 'instalado con winget' }
            else { Ojo 'No pude instalar FFmpeg. Sin él Moviola no puede exportar: instalalo con  winget install Gyan.FFmpeg  y volvé a abrir Moviola.'; Resumir 'FFmpeg' 'falta' 'winget install Gyan.FFmpeg' }
        }
    }

    # ------------------------------------------------------------------------------------------------------- 3. whisper
    Titulo '[3/8] Transcripción (whisper.cpp y un modelo)'
    $whisperExe = $null
    $whisperNuevo = $false
    $whisperCarpetaPropia = $false
    $modeloRuta = $null
    $modeloNuevo = $false
    if ($SinWhisper) {
        Info 'Se omite (-SinWhisper). Los subtítulos se pueden escribir a mano.'
        Resumir 'Transcribir (whisper)' 'omitido' 'con -SinWhisper'
    } else {
        $whisperExe = Buscar-Whisper
        if ($whisperExe) {
            Bien ('whisper-cli ya está: ' + $whisperExe)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar whisper.cpp. Volvé a ejecutar el instalador con internet.'
        } else {
            Info ('Bajando whisper.cpp ' + $WHISPER_ZIP.version + ' (8,5 MB)...')
            $zip = Join-Path $env:TEMP 'moviola-whisper-bin-x64.zip'
            if (Descargar $WHISPER_ZIP.url $zip $WHISPER_ZIP.sha) {
                $tmp = Join-Path $env:TEMP 'moviola-whisper-extraido'
                Descomprimir $zip $tmp
                $origen = Join-Path $tmp 'Release'
                if (-not (Test-Path -LiteralPath (Join-Path $origen 'whisper-cli.exe'))) { $origen = $tmp }
                # solo se anota como «mía» (para poder quitarla al desinstalar) una carpeta que no existía o estaba vacía
                $whisperCarpetaPropia = (-not (Test-Path -LiteralPath $Whisper)) -or (@(Get-ChildItem -LiteralPath $Whisper -Force -ErrorAction SilentlyContinue).Count -eq 0)
                New-Item -ItemType Directory -Path $Whisper -Force | Out-Null
                Copy-Item -Path (Join-Path $origen '*') -Destination $Whisper -Recurse -Force
                Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
                Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
                $whisperExe = Join-Path $Whisper 'whisper-cli.exe'
                $whisperNuevo = $true
                Bien ('whisper-cli instalado en ' + $Whisper)
            } else { Ojo 'No pude bajar whisper.cpp (la verificación falló o se cortó la conexión).' }
        }
        if ($whisperExe) {
            $c = Probar-Programa $whisperExe @('--help')
            if ($c -eq -1073741515) {
                Ojo 'whisper-cli no arranca: falta el runtime de Visual C++ de Windows.'
                if ((Conexion) -and (Preguntar-SiNo 'Lo instalo ahora? (Windows va a pedir permiso de administrador)' $true)) {
                    $vc = Join-Path $env:TEMP 'vc_redist.x64.exe'
                    if ((Descargar $VCREDIST_URL $vc) -and -not (Firma-De-Microsoft $vc)) {
                        Ojo 'El instalador de Visual C++ que bajé no tiene una firma válida de Microsoft: no lo ejecuto.'
                        Remove-Item -LiteralPath $vc -Force -ErrorAction SilentlyContinue
                    } elseif ((Test-Path -LiteralPath $vc) -and (Firma-De-Microsoft $vc)) {
                        Start-Process -FilePath $vc -ArgumentList '/install', '/quiet', '/norestart' -Wait | Out-Null
                        $c = Probar-Programa $whisperExe @('--help')
                    }
                }
            }
            if ($c -ne 0) { Ojo ('whisper-cli no responde bien en esta PC (código ' + $c + ').') }
            else { Bien 'whisper-cli responde.' }
        }

        # el modelo
        $modeloRuta = Buscar-Modelo
        if ($modeloRuta) {
            Bien ('Ya hay un modelo de whisper: ' + (Split-Path -Leaf $modeloRuta))
        } else {
            $eleccion = $Modelo
            if ($eleccion -eq 'pregunta') {
                if ($Silencioso) { $eleccion = $MODELO_POR_DEFECTO }
                else {
                    Write-Host ''
                    Write-Host '  Hace falta un modelo de whisper para transcribir. ¿Cuál instalo?'
                    $claves = @($CATALOGO.Keys)
                    for ($i = 0; $i -lt $claves.Count; $i++) {
                        $k = $claves[$i]
                        $marca = if ($k -eq $MODELO_POR_DEFECTO) { '  (recomendado)' } else { '' }
                        Write-Host ('    [{0}] {1}, {2}{3}' -f ($i + 1), (T $CATALOGO[$k].texto), (Formato-Tamano $CATALOGO[$k].bytes), (T $marca))
                    }
                    Write-Host '    [5] ninguno: escribo los subtítulos a mano'
                    $r = ''
                    try { $r = Read-Host ('  Número [Enter = ' + ([array]::IndexOf($claves, $MODELO_POR_DEFECTO) + 1) + ']') } catch { }
                    $n = 0
                    if ([string]::IsNullOrWhiteSpace($r)) { $eleccion = $MODELO_POR_DEFECTO }
                    elseif ([int]::TryParse($r.Trim(), [ref]$n) -and $n -ge 1 -and $n -le $claves.Count) { $eleccion = $claves[$n - 1] }
                    else { $eleccion = 'ninguno' }
                }
            }
            if ($eleccion -eq 'ninguno') {
                Info 'Sin modelo: se puede instalar más tarde volviendo a ejecutar el instalador.'
            } elseif (-not (Conexion)) {
                Ojo 'No hay conexión: no puedo bajar el modelo. Volvé a ejecutar el instalador con internet.'
            } else {
                $mo = $CATALOGO[$eleccion]
                $destinoModelo = Join-Path $Modelos $mo.archivo
                New-Item -ItemType Directory -Path $Modelos -Force | Out-Null
                if ((Espacio-Libre $Modelos) -lt ($mo.bytes * 1.1)) {
                    Ojo ('No hay lugar para el modelo (' + (Formato-Tamano $mo.bytes) + ') en ' + $Modelos + '.')
                } else {
                    Info ('Bajando ' + $mo.archivo + ' (' + (Formato-Tamano $mo.bytes) + '). Si se corta, volvé a ejecutar el instalador: sigue donde quedó.')
                    if (Descargar ($URL_MODELOS + $mo.archivo) $destinoModelo $mo.sha) {
                        $modeloRuta = $destinoModelo
                        $modeloNuevo = $true
                        Bien ('Modelo instalado y verificado: ' + $destinoModelo)
                    } else { Ojo 'No pude bajar el modelo.' }
                }
            }
        }
        if ($whisperExe -and $modeloRuta) { Resumir 'Transcribir (whisper)' 'ok' ((Split-Path -Leaf $modeloRuta)) }
        elseif ($whisperExe) { Resumir 'Transcribir (whisper)' 'falta' 'falta el modelo' }
        else { Resumir 'Transcribir (whisper)' 'falta' 'falta whisper-cli' }
    }

    # ------------------------------------------------------------------------------------------------------- 4. yt-dlp
    Titulo '[4/8] YouTube (yt-dlp)'
    $ytdlp = $null
    $ytdlpNuevo = $false
    if ($SinYtdlp) {
        Info 'Se omite (-SinYtdlp).'
        Resumir 'Bajar de YouTube (yt-dlp)' 'omitido' 'con -SinYtdlp'
    } else {
        $ytdlp = Buscar-Ytdlp
        if ($ytdlp) {
            Bien ('yt-dlp ya está: ' + $ytdlp)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar yt-dlp.'
        } else {
            $esperada = ''
            $origen = $YTDLP_FIJO.url
            if ($YtdlpUltima) {
                Info 'Bajando yt-dlp (la última versión, 23 MB; -YtdlpUltima)...'
                $origen = $YTDLP_URL
                $sumas = Join-Path $env:TEMP 'moviola-yt-sumas.txt'
                if (Descargar $YTDLP_SUMAS $sumas) {
                    foreach ($l in (Get-Content -LiteralPath $sumas)) { if ($l -match '^([0-9a-fA-F]{64})\s+\*?yt-dlp\.exe\s*$') { $esperada = $Matches[1] } }
                    Remove-Item -LiteralPath $sumas -Force -ErrorAction SilentlyContinue
                }
            } else {
                Info ('Bajando yt-dlp ' + $YTDLP_FIJO.version + ' (23 MB)...')
                $esperada = $YTDLP_FIJO.sha
            }
            if (-not $esperada) { Ojo 'No pude leer la suma de verificación de yt-dlp: no lo instalo.' }
            else {
                $nuevo = Join-Path $Destino 'bin\yt-dlp.exe'
                if (Descargar $origen $nuevo $esperada) {
                    $ytdlp = $nuevo
                    $ytdlpNuevo = $true
                    Bien ('yt-dlp instalado y verificado: ' + $nuevo)
                } else { Ojo 'No pude bajar yt-dlp.' }
            }
        }
        if ($ytdlp) {
            $c = Probar-Programa $ytdlp @('--version')
            if ($c -ne 0) { Ojo ('yt-dlp no responde bien (código ' + $c + ').') }
            else { $vy = (Get-Content -LiteralPath (Join-Path $env:TEMP 'moviola-prueba.out') -ErrorAction SilentlyContinue | Select-Object -First 1); Bien ('yt-dlp responde (versión ' + $vy + ').') }
            Resumir 'Bajar de YouTube (yt-dlp)' 'ok' $ytdlp
        } else { Resumir 'Bajar de YouTube (yt-dlp)' 'falta' 'no se pudo instalar' }

        # Sin un motor de JavaScript, yt-dlp ya no puede bajar de YouTube
        $denoExe = Buscar-Deno
        if ($denoExe) {
            Bien ('Deno ya está: ' + $denoExe)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar Deno.'
        } else {
            Info ('Bajando Deno versión ' + $DENO_ZIP.version + ' (41 MB)...')
            $zip = Join-Path $env:TEMP 'moviola-deno.zip'
            if (Descargar $DENO_ZIP.url $zip $DENO_ZIP.sha) {
                $binDir = Join-Path $Destino 'bin'
                if ((Extraer-Partes $zip $binDir '' @('deno.exe')) -ge 1) {
                    $denoExe = Join-Path $binDir 'deno.exe'
                    Bien ('Deno instalado y verificado: ' + $denoExe)
                }
                Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
            }
            if (-not $denoExe) { Ojo 'No pude bajar Deno (la verificación falló o se cortó la conexión).' }
        }
        if ($denoExe) { Resumir 'Deno (YouTube)' 'ok' $denoExe }
        else { Resumir 'Deno (YouTube)' 'falta' 'no se pudo instalar' }
    }

    # ------------------------------------------------------------------------------------------------------- 5. DeepFilterNet
    Titulo '[5/8] Limpiar la voz (DeepFilterNet)'
    $df = $null
    $dfNuevo = $false
    $dfCarpetaPropia = $false
    if ($SinVoz) {
        Info 'Se omite (-SinVoz). El efecto «Limpiar la voz (IA)» va a avisar que falta.'
        Resumir 'Limpiar la voz (DeepFilterNet)' 'omitido' 'con -SinVoz'
    } else {
        $df = Buscar-DeepFilter
        if ($df) {
            Bien ('DeepFilterNet ya está: ' + $df)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar DeepFilterNet.'
        } else {
            Info ('Bajando DeepFilterNet ' + $DF_EXE.version + ' (' + (Formato-Tamano $DF_EXE.bytes) + ')...')
            $dfCarpetaPropia = (-not (Test-Path -LiteralPath $DeepFilter)) -or (@(Get-ChildItem -LiteralPath $DeepFilter -Force -ErrorAction SilentlyContinue).Count -eq 0)
            $nuevo = Join-Path $DeepFilter 'deep-filter.exe'
            if (Descargar $DF_EXE.url $nuevo $DF_EXE.sha) {
                $df = $nuevo
                $dfNuevo = $true
                Bien ('DeepFilterNet instalado y verificado: ' + $nuevo)
            } else { Ojo 'No pude bajar DeepFilterNet (la verificación falló o se cortó la conexión).' }
        }
        if ($df) {
            $c = Probar-Programa $df @('--version')
            if ($c -ne 0) { Ojo ('DeepFilterNet no responde bien (código ' + $c + ').') }
            else { Bien 'DeepFilterNet responde.' }
            Resumir 'Limpiar la voz (DeepFilterNet)' 'ok' $df
        } else { Resumir 'Limpiar la voz (DeepFilterNet)' 'falta' 'no se pudo instalar' }
    }

    # ------------------------------------------------------------------------------------------------------- 6. IA para la imagen
    Titulo '[6/8] IA para la imagen, el sonido y los subtítulos (Real-ESRGAN, RIFE, caras, fondo, voz y traducción)'
    $iaNuevos = @{}
    if ($SinIAImagen) {
        Info 'Se omite (-SinIAImagen). «Mejorar la resolución (IA)» y la cámara lenta con IA van a avisar que falta.'
        Resumir 'IA para la imagen (Real-ESRGAN y RIFE)' 'omitido' 'con -SinIAImagen'
    } else {
        $partes = @(
            @{ clave = 'realesrgan'; nombre = 'Real-ESRGAN'; carpeta = $RealESRGAN; exe = 'realesrgan-ncnn-vulkan.exe'; zip = $ESRGAN_ZIP; quitar = ''
               quedarse = @('realesrgan-ncnn-vulkan.exe', 'vcomp140.dll', 'models', 'README_windows.md') },
            @{ clave = 'rife'; nombre = 'RIFE'; carpeta = $RIFE; exe = 'rife-ncnn-vulkan.exe'; zip = $RIFE_ZIP; quitar = 'rife-ncnn-vulkan-20221029-windows/'
               quedarse = @('rife-ncnn-vulkan.exe', 'vcomp140.dll', 'LICENSE', 'README.md', 'rife-v4.6') }
        )
        foreach ($pa in $partes) { $ya = Buscar-IAImagen $pa.carpeta $pa.exe; if ($ya) { Bien ($pa.nombre + ' ya está: ' + $ya) } }
        $faltan = @($partes | Where-Object { -not (Buscar-IAImagen $_.carpeta $_.exe) })
        if ($faltan.Count -and -not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar la IA para la imagen.'
        } elseif ($faltan.Count) {
            $total = ($faltan | ForEach-Object { $_.zip.bytes } | Measure-Object -Sum).Sum
            Info 'Agrandan la imagen y arman la cámara lenta con la placa de video (cualquier placa, con Vulkan).'
            if (Preguntar-SiNo ('Los bajo? Son ' + (Formato-Tamano $total) + ' de descarga y quedan unos 70 MB instalados.') $true) {
                foreach ($pa in $faltan) {
                    Info ('Bajando ' + $pa.nombre + ' versión ' + $pa.zip.version + ' (' + (Formato-Tamano $pa.zip.bytes) + ')...')
                    $propia = (-not (Test-Path -LiteralPath $pa.carpeta)) -or (@(Get-ChildItem -LiteralPath $pa.carpeta -Force -ErrorAction SilentlyContinue).Count -eq 0)
                    $zip = Join-Path $env:TEMP ('moviola-' + $pa.clave + '.zip')
                    if (Descargar $pa.zip.url $zip $pa.zip.sha) {
                        try {
                            [void](Extraer-Partes $zip $pa.carpeta $pa.quitar $pa.quedarse)
                            Bien ($pa.nombre + ' instalado y verificado: ' + $pa.carpeta)
                            if ($propia) { $iaNuevos[$pa.clave] = $pa.carpeta }
                        } catch { Ojo ('No pude descomprimir ' + $pa.nombre + ': ' + $_.Exception.Message) }
                        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
                    } else { Ojo ('No pude bajar ' + $pa.nombre + ' (la verificación falló o se cortó la conexión).') }
                }
            } else { Info 'No se baja. Se puede volver a ejecutar el instalador más adelante.' }
        }
        $listos = @($partes | Where-Object { Buscar-IAImagen $_.carpeta $_.exe })
        if ($listos.Count -eq $partes.Count) { Resumir 'IA para la imagen (Real-ESRGAN y RIFE)' 'ok' ($RealESRGAN + ' y ' + $RIFE) }
        else { Resumir 'IA para la imagen (Real-ESRGAN y RIFE)' 'falta' 'no quedó instalada' }
    }
    # Modelos sueltos (un archivo cada uno, que corre con el ONNX Runtime que ya trae Moviola). Los chicos se bajan sin preguntar;
    # el de separar la voz (166 MB) pregunta. Cada uno se puede omitir con su -Sin...
    $sueltos = @(
        @{ clave = 'caras'; omitir = $SinCaras; opcion = '-SinCaras'; carpeta = $Caras; m = $YUNET; preguntar = $false
           nombre = 'Caras (YuNet)'; de = 'el modelo para detectar caras'; para = '«Difuminar caras» y «Seguir a la persona»' },
        @{ clave = 'fondo'; omitir = $SinFondo; opcion = '-SinFondo'; carpeta = $Fondo; m = $RVM; preguntar = $false
           nombre = 'Quitar el fondo (RobustVideoMatting)'; de = 'el modelo para quitar el fondo'; para = '«Quitar el fondo (IA)»' },
        @{ clave = 'u2net'; omitir = $SinU2Net; opcion = '-SinU2Net'; carpeta = $QuitarFondo2; m = $U2NET; preguntar = $true
           nombre = 'Quitar el fondo de cualquier cosa (U2-Net)'; de = 'el modelo para quitar el fondo de cualquier cosa'; para = '«Quitar el fondo» de las fotos en Aerografo' },
        @{ clave = 'lama'; omitir = $SinLaMa; opcion = '-SinLaMa'; carpeta = $BorrarObjetos; m = $LAMA; preguntar = $true
           nombre = 'Borrar objetos de una foto (LaMa)'; de = 'el modelo para borrar objetos de una foto'; para = '«Borrar objetos» en Aerografo' },
        @{ clave = 'demucs'; omitir = $SinDemucs; opcion = '-SinDemucs'; carpeta = $Demucs; m = $SEPARADOR; preguntar = $true
           nombre = 'Separar voz y música (Demucs)'; de = 'el modelo para separar la voz de la música'; para = '«Separar voz y música (IA)»' }
    )
    $sueltosNuevos = @{}
    foreach ($su in $sueltos) {
        if ($su.omitir) {
            Info ($su.nombre + ': se omite (' + $su.opcion + '). ' + $su.para + ' va a avisar que falta.')
            Resumir $su.nombre 'omitido' ('con ' + $su.opcion)
            continue
        }
        $ar = Join-Path $su.carpeta $su.m.archivo
        if ((-not $Forzar) -and (Test-Path -LiteralPath $ar) -and ((Get-FileHash -LiteralPath $ar -Algorithm SHA256).Hash -eq $su.m.sha.ToUpper())) {
            Bien ('Ya está ' + $su.de + ': ' + $ar)
        } elseif (-not (Conexion)) {
            Ojo ('No hay conexión: no puedo bajar ' + $su.de + '.')
        } elseif ($su.preguntar -and -not (Preguntar-SiNo ('Para ' + $su.para + ' hace falta ' + $su.de + '. Lo bajo? Son ' + (Formato-Tamano $su.m.bytes) + '.') $true)) {
            Info 'No se baja. Se puede volver a ejecutar el instalador más adelante.'
        } else {
            Info ('Bajando ' + $su.de + ' (' + (Formato-Tamano $su.m.bytes) + ')...')
            $propia = (-not (Test-Path -LiteralPath $su.carpeta)) -or (@(Get-ChildItem -LiteralPath $su.carpeta -Force -ErrorAction SilentlyContinue).Count -eq 0)
            if (Descargar $su.m.url $ar $su.m.sha) {
                Bien ($su.nombre + ': instalado y verificado: ' + $ar)
                if ($propia) { $sueltosNuevos[$su.clave] = $su.carpeta }
            } else { Ojo ('No pude bajar ' + $su.de + ' (la verificación falló o se cortó la conexión).') }
        }
        if (Test-Path -LiteralPath $ar) { Resumir $su.nombre 'ok' $ar } else { Resumir $su.nombre 'falta' 'no se pudo instalar' }
    }

    # Traducir subtítulos: dos modelos (español a inglés y al revés). Son grandes: pregunta.
    $traducirNuevo = $false
    if ($SinTraducir) {
        Info 'Traducir subtítulos: se omite (-SinTraducir). La traducción de los subtítulos va a avisar que falta.'
        Resumir 'Traducir subtítulos (Argos Translate)' 'omitido' 'con -SinTraducir'
    } else {
        $faltanT = @($TRADUCTORES | Where-Object { $Forzar -or -not (Test-Path -LiteralPath (Join-Path (Join-Path (Join-Path $Traducir $_.carpeta) 'model') 'model.bin')) })
        if (-not $faltanT.Count) {
            Bien ('Ya están los modelos para traducir subtítulos: ' + $Traducir)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar los modelos para traducir.'
        } else {
            $totalT = ($faltanT | ForEach-Object { $_.bytes } | Measure-Object -Sum).Sum
            if (Preguntar-SiNo ('Para traducir los subtítulos entre español e inglés hacen falta dos modelos. Los bajo? Son ' + (Formato-Tamano $totalT) + '.') $true) {
                $propiaT = (-not (Test-Path -LiteralPath $Traducir)) -or (@(Get-ChildItem -LiteralPath $Traducir -Force -ErrorAction SilentlyContinue).Count -eq 0)
                foreach ($t in $faltanT) {
                    Info ('Bajando el modelo de ' + $t.texto + ' (' + (Formato-Tamano $t.bytes) + ')...')
                    $zip = Join-Path $env:TEMP ('moviola-' + $t.carpeta + '.zip')
                    if (Descargar $t.url $zip $t.sha) {
                        try {
                            [void](Extraer-Partes $zip (Join-Path $Traducir $t.carpeta) $t.quitar @('metadata.json', 'README.md', 'model', 'sentencepiece.model', 'bpe.model'))
                            Bien ('Modelo de ' + $t.texto + ' instalado y verificado.')
                            if ($propiaT) { $traducirNuevo = $true }
                        } catch { Ojo ('No pude descomprimir el modelo de ' + $t.texto + ': ' + $_.Exception.Message) }
                        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
                    } else { Ojo ('No pude bajar el modelo de ' + $t.texto + ' (la verificación falló o se cortó la conexión).') }
                }
            } else { Info 'No se baja. Se puede volver a ejecutar el instalador más adelante.' }
        }
        $listosT = @($TRADUCTORES | Where-Object { Test-Path -LiteralPath (Join-Path (Join-Path (Join-Path $Traducir $_.carpeta) 'model') 'model.bin') })
        if ($listosT.Count -eq $TRADUCTORES.Count) { Resumir 'Traducir subtítulos (Argos Translate)' 'ok' $Traducir }
        else { Resumir 'Traducir subtítulos (Argos Translate)' 'falta' 'no quedaron instalados' }
    }

    # Seguir objetos: SAM 2 (seis archivos, 74 MB). Pregunta.
    $objetosNuevo = $false
    $okObj = { param($a) (Test-Path -LiteralPath (Join-Path $Objetos $a.archivo)) -and ((Get-FileHash -LiteralPath (Join-Path $Objetos $a.archivo) -Algorithm SHA256).Hash -eq $a.sha.ToUpper()) }
    if ($SinObjetos) {
        Info 'Seguir objetos: se omite (-SinObjetos). «Difuminar un objeto» y pegar un logo a un objeto van a avisar que falta.'
        Resumir 'Seguir objetos (SAM 2)' 'omitido' 'con -SinObjetos'
    } else {
        $faltanO = @($SAM2 | Where-Object { $Forzar -or -not (& $okObj $_) })
        if (-not $faltanO.Count) {
            Bien ('Ya está el modelo para seguir objetos: ' + $Objetos)
        } elseif (-not (Conexion)) {
            Ojo 'No hay conexión: no puedo bajar el modelo para seguir objetos.'
        } else {
            $totalO = ($faltanO | ForEach-Object { $_.bytes } | Measure-Object -Sum).Sum
            if (Preguntar-SiNo ('Para «Difuminar un objeto» y pegar un logo a un objeto hace falta el modelo SAM 2. Lo bajo? Son ' + (Formato-Tamano $totalO) + '.') $true) {
                $propiaO = (-not (Test-Path -LiteralPath $Objetos)) -or (@(Get-ChildItem -LiteralPath $Objetos -Force -ErrorAction SilentlyContinue).Count -eq 0)
                [void](New-Item -ItemType Directory -Force -Path $Objetos)
                Info ('Bajando el modelo para seguir objetos (' + (Formato-Tamano $totalO) + ')...')
                $bien = $true
                foreach ($a in $faltanO) {
                    if (-not (Descargar ($SAM2_BASE + $a.ruta) (Join-Path $Objetos $a.archivo) $a.sha)) { $bien = $false; break }
                }
                if ($bien) { Bien ('Seguir objetos (SAM 2): instalado y verificado: ' + $Objetos); if ($propiaO) { $objetosNuevo = $true } }
                else { Ojo 'No pude bajar el modelo para seguir objetos (la verificación falló o se cortó la conexión).' }
            } else { Info 'No se baja. Se puede volver a ejecutar el instalador más adelante.' }
        }
        if (@($SAM2 | Where-Object { & $okObj $_ }).Count -eq $SAM2.Count) { Resumir 'Seguir objetos (SAM 2)' 'ok' $Objetos }
        else { Resumir 'Seguir objetos (SAM 2)' 'falta' 'no quedó instalado' }
    }

    # ------------------------------------------------------------------------------------------------------- 7. WebView2
    Titulo '[7/8] La ventana (WebView2)'
    if ($SinWebView2) {
        Info 'Se omite (-SinWebView2).'
        Resumir 'Ventana (WebView2)' 'omitido' 'con -SinWebView2'
    } elseif (Hay-WebView2) {
        Bien 'WebView2 ya está (Windows 11 lo trae).'
        Resumir 'Ventana (WebView2)' 'ok' 'ya instalado'
    } else {
        Ojo 'Falta WebView2. Sin él Moviola se abre igual, pero en el navegador.'
        $listo = $false
        if ((Conexion) -and (Preguntar-SiNo 'Lo instalo ahora? (Windows puede pedir permiso de administrador)' $true)) {
            $wv = Join-Path $env:TEMP 'MicrosoftEdgeWebview2Setup.exe'
            if ((Descargar $WEBVIEW2_URL $wv) -and -not (Firma-De-Microsoft $wv)) {
                Ojo 'El instalador de WebView2 que bajé no tiene una firma válida de Microsoft: no lo ejecuto.'
                Remove-Item -LiteralPath $wv -Force -ErrorAction SilentlyContinue
            } elseif ((Test-Path -LiteralPath $wv) -and (Firma-De-Microsoft $wv)) {
                try { Start-Process -FilePath $wv -ArgumentList '/silent', '/install' -Wait | Out-Null } catch { Info 'Se canceló la instalación de WebView2.' }
                $listo = Hay-WebView2
            }
        }
        if ($listo) { Bien 'WebView2 instalado.'; Resumir 'Ventana (WebView2)' 'ok' 'instalado' }
        else { Ojo 'WebView2 no quedó instalado: Moviola va a abrirse en el navegador (funciona igual).'; Resumir 'Ventana (WebView2)' 'navegador' 'se abre en el navegador' }
    }

    # ------------------------------------------------------------------------------------------------------- 7. accesos y registro
    Titulo '[8/8] Accesos directos y Windows'
    $manifiesto = [ordered]@{
        version = $version; fecha = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'); destino = $Destino
        whisper = $(if ($whisperNuevo -and $whisperCarpetaPropia) { $Whisper } elseif ($anterior -and $anterior.PSObject.Properties['whisper']) { $anterior.whisper } else { '' })
        modelo = $(if ($modeloNuevo) { $modeloRuta } elseif ($anterior -and $anterior.PSObject.Properties['modelo']) { $anterior.modelo } else { '' })
        ytdlp = $(if ($ytdlpNuevo) { $ytdlp } elseif ($anterior -and $anterior.PSObject.Properties['ytdlp']) { $anterior.ytdlp } else { '' })
        deepfilter = $(if ($dfNuevo -and $dfCarpetaPropia) { $DeepFilter } elseif ($anterior -and $anterior.PSObject.Properties['deepfilter']) { $anterior.deepfilter } else { '' })
        realesrgan = $(if ($iaNuevos.ContainsKey('realesrgan')) { $iaNuevos.realesrgan } elseif ($anterior -and $anterior.PSObject.Properties['realesrgan']) { $anterior.realesrgan } else { '' })
        rife = $(if ($iaNuevos.ContainsKey('rife')) { $iaNuevos.rife } elseif ($anterior -and $anterior.PSObject.Properties['rife']) { $anterior.rife } else { '' })
        caras = $(if ($sueltosNuevos.ContainsKey('caras')) { $sueltosNuevos.caras } elseif ($anterior -and $anterior.PSObject.Properties['caras']) { $anterior.caras } else { '' })
        fondo = $(if ($sueltosNuevos.ContainsKey('fondo')) { $sueltosNuevos.fondo } elseif ($anterior -and $anterior.PSObject.Properties['fondo']) { $anterior.fondo } else { '' })
        traducir = $(if ($traducirNuevo) { $Traducir } elseif ($anterior -and $anterior.PSObject.Properties['traducir']) { $anterior.traducir } else { '' })
        u2net = $(if ($sueltosNuevos.ContainsKey('u2net')) { $sueltosNuevos.u2net } elseif ($anterior -and $anterior.PSObject.Properties['u2net']) { $anterior.u2net } else { '' })
        lama = $(if ($sueltosNuevos.ContainsKey('lama')) { $sueltosNuevos.lama } elseif ($anterior -and $anterior.PSObject.Properties['lama']) { $anterior.lama } else { '' })
        demucs = $(if ($sueltosNuevos.ContainsKey('demucs')) { $sueltosNuevos.demucs } elseif ($anterior -and $anterior.PSObject.Properties['demucs']) { $anterior.demucs } else { '' })
        objetos = $(if ($objetosNuevo) { $Objetos } elseif ($anterior -and $anterior.PSObject.Properties['objetos']) { $anterior.objetos } else { '' })
        accesos = (-not $SinAccesos)
    }
    if ($SinAccesos) {
        Info 'Se omiten los accesos directos y el registro en Windows (-SinAccesos).'
    } else {
        $pythonw = Join-Path $Destino 'python\pythonw.exe'
        $icono = Join-Path $Destino 'moviola.ico'
        $inicio = Join-Path ([Environment]::GetFolderPath('Programs')) 'Moviola'
        New-Item -ItemType Directory -Path $inicio -Force | Out-Null
        Nuevo-Acceso (Join-Path $inicio 'Moviola.lnk') $pythonw ('"' + (Join-Path $Destino 'app.py') + '"') $Destino $icono 'Editor de video y audio, local'
        Nuevo-Acceso (Join-Path $inicio 'Moviola (en el navegador).lnk') $pythonw ('"' + (Join-Path $Destino 'app.py') + '" --navegador') $Destino $icono 'Moviola en el navegador, si la ventana no abre'
        # El modo Fotos (aerografo\) vive dentro de Moviola: ya no tiene acceso propio. Un acceso «Aerografo» de una versión anterior se saca.
        Remove-Item -LiteralPath (Join-Path $inicio 'Aerografo.lnk') -Force -ErrorAction SilentlyContinue
        Nuevo-Acceso (Join-Path $inicio 'Desinstalar Moviola.lnk') (Join-Path $Destino 'Desinstalar-Moviola.bat') '' $Destino $icono 'Quita Moviola de esta PC'
        Bien ('Menú Inicio: ' + $inicio)
        if (-not $SinEscritorio -and (Preguntar-SiNo 'Pongo un acceso directo en el Escritorio?' $true)) {
            Nuevo-Acceso (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Moviola.lnk') $pythonw ('"' + (Join-Path $Destino 'app.py') + '"') $Destino $icono 'Editor de video y audio, local'
            Bien 'Escritorio: Moviola.lnk'
        }
        # "Aplicaciones instaladas" de Windows. En PCs de trabajo una política puede bloquear el registro:
        # eso no impide usar Moviola, así que avisa y sigue (antes cortaba acá y quedaba sin la marca).
        try {
        $tam =[int]((Get-ChildItem -LiteralPath $Destino -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1KB)
        $k = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Moviola'
        New-Item -Path $k -Force | Out-Null
        $uni = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $Destino 'instalador\desinstalar.ps1') + '"'
        $valores = @{
            DisplayName = 'Moviola'; DisplayVersion = $version; Publisher = 'Diego Bertelli'; InstallLocation = $Destino
            DisplayIcon = $icono; UninstallString = $uni; URLInfoAbout = ''; Comments = 'Editor de video y audio, local (GNU GPL v3 o posterior)'
        }
        foreach ($n in $valores.Keys) { New-ItemProperty -Path $k -Name $n -Value $valores[$n] -PropertyType String -Force | Out-Null }
        New-ItemProperty -Path $k -Name EstimatedSize -Value $tam -PropertyType DWord -Force | Out-Null
        New-ItemProperty -Path $k -Name NoModify -Value 1 -PropertyType DWord -Force | Out-Null
        New-ItemProperty -Path $k -Name NoRepair -Value 1 -PropertyType DWord -Force | Out-Null
        Bien 'Registrado en «Aplicaciones instaladas» de Windows (para desinstalarlo desde ahí).'
        } catch {
            Ojo ('No pude registrar Moviola en «Aplicaciones instaladas» (' + $_.Exception.Message + '). Se desinstala con Desinstalar-Moviola.bat, en su carpeta.')
        }
        # doble clic en un .moviola
        if (-not $SinAsociar) {
            try {
            $cl ='HKCU:\Software\Classes'
            New-Item -Path "$cl\.moviola" -Force | Out-Null
            Set-ItemProperty -Path "$cl\.moviola" -Name '(default)' -Value 'Moviola.Proyecto'
            New-Item -Path "$cl\Moviola.Proyecto" -Force | Out-Null
            Set-ItemProperty -Path "$cl\Moviola.Proyecto" -Name '(default)' -Value 'Proyecto de Moviola'
            New-Item -Path "$cl\Moviola.Proyecto\DefaultIcon" -Force | Out-Null
            Set-ItemProperty -Path "$cl\Moviola.Proyecto\DefaultIcon" -Name '(default)' -Value $icono
            New-Item -Path "$cl\Moviola.Proyecto\shell\open\command" -Force | Out-Null
            Set-ItemProperty -Path "$cl\Moviola.Proyecto\shell\open\command" -Name '(default)' -Value ('"' + $pythonw + '" "' + (Join-Path $Destino 'app.py') + '" "%1"')
            Avisar-Al-Explorador
            Bien 'Los archivos .moviola se abren con doble clic.'
            } catch {
                Ojo ('No pude asociar los archivos .moviola (' + $_.Exception.Message + '): se abren desde Moviola con el botón «Abrir…».')
            }
        }
    }
    New-Item -ItemType Directory -Path (Join-Path $Destino 'instalador') -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'desinstalar.ps1') -Destination (Join-Path $Destino 'instalador\desinstalar.ps1') -Force
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'idioma.ps1') -Destination (Join-Path $Destino 'instalador\idioma.ps1') -Force
    if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'idiomas')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'idiomas') -Destination (Join-Path $Destino 'instalador') -Recurse -Force
    }
    [System.IO.File]::WriteAllText((Join-Path $Destino 'Desinstalar-Moviola.bat'),
        "@echo off`r`nchcp 65001 >nul`r`ntitle Desinstalar Moviola`r`nsetlocal`r`nset `"PSModulePath=`"`r`npowershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0instalador\desinstalar.ps1`" %*`r`nif not `"%MOVIOLA_SIN_PAUSA%`"==`"1`" pause`r`n",
        (New-Object System.Text.UTF8Encoding($false)))
    [System.IO.File]::WriteAllText((Join-Path $Destino $MARCA), ($manifiesto | ConvertTo-Json), (New-Object System.Text.UTF8Encoding($false)))

    # El idioma elegido queda para Moviola (el mismo "idioma" de ajustes.json que cambia «Acerca de»). Lo escribe el Python de
    # Moviola, que sabe leer y guardar el JSON sin romper los demás ajustes.
    $python = Join-Path $Destino 'python\python.exe'
    if ($guardarIdioma) {
        $env:MOVIOLA_IDIOMA_ELEGIDO = $Idioma
        $codigoIdioma = @'
import json, os
d = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'Moviola')
r = os.path.join(d, 'ajustes.json')
a = {}
if os.path.exists(r):
    with open(r, encoding='utf-8-sig') as f:
        a = json.load(f)                # si está roto, no se toca (sale con error y el instalador avisa)
    if not isinstance(a, dict):
        raise SystemExit(1)
a['idioma'] = os.environ['MOVIOLA_IDIOMA_ELEGIDO']
os.makedirs(d, exist_ok=True)
with open(r + '.tmp', 'w', encoding='utf-8') as f:
    json.dump(a, f, ensure_ascii=False, indent=1)
os.replace(r + '.tmp', r)
'@
        $guardado = $false
        try { & $python -I -c $codigoIdioma 2>&1 | Out-Null; $guardado = ($LASTEXITCODE -eq 0) } catch { }
        if (-not $guardado) { Ojo 'No pude guardar el idioma elegido: Moviola va a usar el del sistema (se cambia en «Acerca de»).' }
        Remove-Item Env:\MOVIOLA_IDIOMA_ELEGIDO -ErrorAction SilentlyContinue
    }

    # ------------------------------------------------------------------------------------------------------- el final
    Titulo 'Qué quedó instalado'
    Write-Host ''
    foreach ($r in $resumen) {
        $simbolo = switch ($r.estado) { 'ok' { '[ok]' } 'omitido' { '[--]' } 'navegador' { '[ok]' } default { '[!!]' } }
        $color = switch ($r.estado) { 'ok' { 'Green' } 'omitido' { 'Gray' } 'navegador' { 'Yellow' } default { 'Yellow' } }
        Write-Host ('  {0} {1,-28} {2}' -f $simbolo, (T $r.nombre), (T $r.detalle)) -ForegroundColor $color
    }
    if ($avisos.Count -gt 0) {
        Write-Host ''
        Write-Host '  Cosas para revisar:' -ForegroundColor Yellow
        foreach ($a in $avisos) { Write-Host ('   - ' + $a) -ForegroundColor Yellow }
    }
    Write-Host ''
    if ($SinAccesos) { Write-Host '  Moviola se abre con ' -NoNewline }
    else { Write-Host '  Moviola se abre desde el menú Inicio (Moviola) o con ' -NoNewline }
    Write-Host (Join-Path $Destino 'Moviola.bat') -ForegroundColor White
    Write-Host ('  Registro de esta instalación: ' + $registro) -ForegroundColor Gray
    if (-not $Silencioso -and -not $SinSalida -and (Preguntar-SiNo 'Abro Moviola ahora?' $true)) {
        Start-Process -FilePath (Join-Path $Destino 'python\pythonw.exe') -ArgumentList ('"' + (Join-Path $Destino 'app.py') + '"') -WorkingDirectory $Destino
    }
    try { Stop-Transcript | Out-Null } catch { }
    exit 0
}
catch {
    Write-Host ''
    Write-Host ('  No se pudo instalar: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host ('  Registro: ' + $registro) -ForegroundColor Gray
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}
