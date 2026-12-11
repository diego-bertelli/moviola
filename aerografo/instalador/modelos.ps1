# Aerografo - modelos de IA opcionales. PowerShell 5, sin permisos de administrador.
# Pregunta modelo por modelo; solo baja lo que la persona acepta, de la direccion oficial fija de cada uno, y comprueba
# tamano y SHA-256 ANTES de dejarlo en su lugar. Si no coincide, lo borra y no instala nada.
param(
    [string]$Programas = (Join-Path $env:LOCALAPPDATA 'Programs'),
    [switch]$Todos,      # acepta todos sin preguntar (solo para uso manual)
    [switch]$Listar      # solo muestra el estado, no baja nada
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$MODELOS = @(
    @{ nombre = 'Quitar el fondo de personas (RobustVideoMatting, GPL-3.0)'; carpeta = 'RVM'; control = 'rvm_mobilenetv3_fp32.onnx'
       url = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
       sha = '88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828'; bytes = 14975696; zip = $false },
    @{ nombre = 'Quitar el fondo de cualquier cosa (U2-Net, Apache-2.0)'; carpeta = 'U2Net'; control = 'u2net.onnx'
       url = 'https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net.onnx'
       sha = '8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491'; bytes = 175997641; zip = $false },
    @{ nombre = 'Borrar objetos (LaMa, Apache-2.0; entrenado con Places365: uso no comercial)'; carpeta = 'LaMa'; control = 'lama_fp32.onnx'
       url = 'https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx'
       sha = '1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6'; bytes = 208044816; zip = $false },
    @{ nombre = 'Elegir objetos tocandolos (SAM 2.1 tiny, Apache-2.0)'; carpeta = 'SAM2\sam2.1-tiny-w8'; control = 'vision_encoder.onnx'
       partes = @(
         @{ url = 'https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/int8/w8/vision_encoder.onnx'; archivo = 'vision_encoder.onnx'; sha = '946b521f869e1db916d915a7dbb7dfd031149ab8b46ccf8b1898f5ee63744007'; bytes = 53065217 },
         @{ url = 'https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/int8/w8/mask_decoder.onnx'; archivo = 'mask_decoder.onnx'; sha = 'f52a359227f83e18046de798ca1b59d806d8c8c62e70c95966a1bf2e5e233bef'; bytes = 4775969 },
         @{ url = 'https://huggingface.co/auiphc/sam2.1-tiny-video-onnx/resolve/9c0fe421b91085029b6fa896471b93c7336c8758/constants.json'; archivo = 'constants.json'; sha = '172edc70e892aab0aef6caedf97b8e4091fbf6c5d26dac5fd9ea69d093d927d3'; bytes = 9922 }
       ) },
    @{ nombre = 'Mejorar la resolucion (Real-ESRGAN ncnn-vulkan, MIT)'; carpeta = 'Real-ESRGAN'; control = 'realesrgan-ncnn-vulkan.exe'
       url = 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip'
       sha = 'abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d'; bytes = 45474481; zip = $true }
)

function Bajar-Archivo($url, $esperado, $hashEsperado, $archivo) {
    Write-Host ('  Bajando {0:N1} MB de {1} ...' -f ($esperado / 1MB), ([Uri]$url).Host)
    (New-Object Net.WebClient).DownloadFile($url, $archivo)
    if ((Get-Item $archivo).Length -ne $esperado) { throw 'el tamano no es el esperado' }
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archivo).Hash.ToLower() -ne $hashEsperado) { throw 'no paso la verificacion SHA-256' }
}

function Bajar-Modelo($m) {
    $destino = Join-Path $Programas $m.carpeta
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('aerografo-modelo-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        # primero se baja y verifica TODO en la carpeta temporal; recien despues se deja en su lugar
        $partes = if ($m.partes) { $m.partes } else { @(@{ url = $m.url; archivo = $m.control; sha = $m.sha; bytes = $m.bytes }) }
        $n = 0
        foreach ($pt in $partes) {
            $n++
            Bajar-Archivo $pt.url $pt.bytes $pt.sha (Join-Path $tmp ('p' + $n + '.bin'))
        }
        New-Item -ItemType Directory -Path $destino -Force | Out-Null
        if ($m.zip) {
            $x = Join-Path $tmp 'x'
            Expand-Archive -LiteralPath (Join-Path $tmp 'p1.bin') -DestinationPath $x
            Copy-Item -Path (Join-Path $x '*') -Destination $destino -Recurse -Force
        } else {
            $n = 0
            foreach ($pt in $partes) { $n++; Move-Item -LiteralPath (Join-Path $tmp ('p' + $n + '.bin')) -Destination (Join-Path $destino $pt.archivo) -Force }
        }
        Write-Host '  Listo, verificado.' -ForegroundColor Green
    } catch {
        Write-Host ('  No se instalo: ' + $_.Exception.Message + '. No se dejo nada a medias.') -ForegroundColor Red
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

foreach ($m in $MODELOS) {
    $ya = Test-Path -LiteralPath (Join-Path (Join-Path $Programas $m.carpeta) $m.control)
    if ($ya) { Write-Host ('[ya esta] ' + $m.nombre); continue }
    Write-Host ('[falta]   ' + $m.nombre)
    if ($Listar) { continue }
    $mb = if ($m.partes) { $t = 0; foreach ($pt in $m.partes) { $t += $pt.bytes }; $t } else { $m.bytes }
    $resp = if ($Todos) { 's' } else { Read-Host ('  ¿Bajarlo ahora ({0:N0} MB)? (s/n)' -f ($mb / 1MB)) }
    if ($resp -match '^[sSyY]') { Bajar-Modelo $m }
}
