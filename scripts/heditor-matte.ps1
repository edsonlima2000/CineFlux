param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$WorkDir,
    [string]$PythonPath,
    [string]$HeditorSource,
    [string]$HeditorHome
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (!$PythonPath) { $PythonPath = Join-Path $root '.venv/Scripts/python.exe' }
if (!$HeditorSource) { $HeditorSource = Join-Path $root 'vendor/heditor' }
if (!$HeditorHome) { $HeditorHome = Join-Path $root 'assets/heditor-data' }
$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($WorkDir)
$layers = Join-Path $HeditorSource 'skills/heditor/scripts/reelkit/layers.py'
$model = Join-Path $HeditorHome 'assets/models/selfie_multiclass_256x256.tflite'

foreach ($required in $PythonPath,$layers,$model) {
    if (!(Test-Path -LiteralPath $required -PathType Leaf)) {
        throw "Falta $required. Prepare o ambiente do Heditor no CineFlux antes de gerar o recorte."
    }
}

$assets = Join-Path $target 'composition/assets'
$camera = Join-Path $assets 'camera-hd.mp4'
$alpha = Join-Path $assets 'camera-alpha.webm'
if ((Test-Path -LiteralPath $camera) -or (Test-Path -LiteralPath $alpha)) {
    throw "O destino $target já contém mídia da etapa de recorte. Use uma nova pasta de trabalho."
}

function Get-VideoStream([string]$Path) {
    $raw = & ffprobe -v error -select_streams v:0 -count_frames -show_entries 'stream=width,height,r_frame_rate,nb_read_frames:stream_tags=alpha_mode' -of json $Path
    if ($LASTEXITCODE -ne 0) { throw "FFprobe falhou ao ler $Path." }
    $stream = ($raw | ConvertFrom-Json).streams | Select-Object -First 1
    if (!$stream -or !$stream.nb_read_frames) { throw "O arquivo $Path precisa conter vídeo com quadros legíveis." }
    return $stream
}

$inputStream = Get-VideoStream $sourcePath
New-Item -ItemType Directory -Path $assets,(Join-Path $target 'qa') -Force | Out-Null
Copy-Item -LiteralPath $sourcePath -Destination $camera
$previousHome = $env:HEDITOR_HOME
try {
    $env:HEDITOR_HOME = (Resolve-Path -LiteralPath $HeditorHome).Path
    & $PythonPath -B $layers matte $target | Tee-Object -FilePath (Join-Path $target 'qa/recorte.log') | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "O Heditor falhou ao gerar o recorte. Consulte a saída e os arquivos em $target." }
} finally {
    $env:HEDITOR_HOME = $previousHome
}

$outputStream = Get-VideoStream $alpha
foreach ($field in 'width','height','r_frame_rate','nb_read_frames') {
    if ($inputStream.$field -ne $outputStream.$field) { throw "O recorte diverge da entrada em $field." }
}
if ($outputStream.tags.alpha_mode -ne '1') { throw 'A saída do Heditor está sem indicação de transparência.' }
& ffmpeg -v error -xerror -c:v libvpx-vp9 -i $alpha -vf alphaextract -frames:v 1 -f null -
if ($LASTEXITCODE -ne 0) { throw 'O canal de transparência do recorte não pôde ser decodificado.' }
return $alpha
