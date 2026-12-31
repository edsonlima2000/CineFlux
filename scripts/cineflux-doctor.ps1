param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$errors = [System.Collections.Generic.List[string]]::new()

function Find-Executable([string]$EnvironmentName, [string]$CommandName, [string]$Fallback) {
    $fromEnvironment = [Environment]::GetEnvironmentVariable($EnvironmentName)
    if ($fromEnvironment -and (Test-Path -LiteralPath $fromEnvironment -PathType Leaf)) { return (Resolve-Path -LiteralPath $fromEnvironment).Path }
    if ($Fallback -and (Test-Path -LiteralPath $Fallback -PathType Leaf)) { return (Resolve-Path -LiteralPath $Fallback).Path }
    $command = Get-Command $CommandName -ErrorAction SilentlyContinue
    if ($command -and $command.Source) { return $command.Source }
    return $null
}

$bundledNode = Join-Path $root 'runtime/node-v22.23.5-win-x64/node.exe'
$configuredNode = [Environment]::GetEnvironmentVariable('CINEFLUX_NODE')
$node = if (Test-Path -LiteralPath $bundledNode -PathType Leaf) {
    (Resolve-Path -LiteralPath $bundledNode).Path
} elseif ($configuredNode) {
    if (Test-Path -LiteralPath $configuredNode -PathType Leaf) { (Resolve-Path -LiteralPath $configuredNode).Path } else { $null }
} else { $null }
$python = Find-Executable 'CINEFLUX_PYTHON' 'python.exe' (Join-Path $root '.venv/Scripts/python.exe')
foreach ($tool in @(@{Name='Node.js'; Path=$node}, @{Name='Python'; Path=$python})) {
    if (!$tool.Path) {
        if ($tool.Name -eq 'Node.js') { $errors.Add("Node local do kit não encontrado ou CINEFLUX_NODE inválido; execute scripts/setup-cineflux.ps1. O doctor não recorre ao Node global.") }
        else { $errors.Add("$($tool.Name) não encontrado.") }
        continue
    }
}
if (!$python) { $python = Join-Path $root '.venv/Scripts/python.exe' }

if ($node -and (Test-Path -LiteralPath $node -PathType Leaf)) {
    $nodeVersion = (& $node --version 2>&1 | Out-String).Trim()
    if ($nodeVersion -ne 'v22.23.5') {
        $errors.Add("Node incompatível ($nodeVersion); o kit CineFlux fixa v22.23.5.")
    } else { Write-Host "Node: $nodeVersion ($node)" }
}
if ($python -and (Test-Path -LiteralPath $python -PathType Leaf)) {
    $pythonVersion = (& $python -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>&1 | Out-String).Trim()
    if ($pythonVersion -notmatch '^3\.12\.\d+$') { $errors.Add("Python incompatível ($pythonVersion); CineFlux requer 3.12.x.") }
    else { Write-Host "Python: $pythonVersion ($python)" }
}

foreach ($toolName in @('ffmpeg.exe', 'ffprobe.exe')) {
    $tool = Get-Command $toolName -ErrorAction SilentlyContinue
    if (!$tool) { $errors.Add("$toolName não encontrado no PATH.") }
    else {
        $firstLine = (& $tool.Source -version 2>&1 | Select-Object -First 1)
        Write-Host "$toolName`: $firstLine"
    }
}

$package = Get-Content -LiteralPath (Join-Path $root 'package.json') -Raw | ConvertFrom-Json
$requiredNodeFiles = @(
    'runtime/node-v22.23.5-win-x64.zip', 'runtime/node-v22.23.5-win-x64/node.exe',
    'runtime/node-v22.23.5-win-x64/node_modules/npm/bin/npm-cli.js',
    'node_modules/hyperframes/bin/hyperframes.mjs', 'node_modules/hyperframes/package.json',
    'node_modules/gsap/dist/gsap.min.js', 'node_modules/gsap/package.json', 'vendor/herk/cut-silences.mjs', 'vendor/herk/LICENSE',
    'vendor/heditor/skills/heditor/scripts/reelkit/depthkit.py', 'vendor/heditor/skills/heditor/scripts/reelkit/layers.py'
)
foreach ($relative in $requiredNodeFiles) {
    if (!(Test-Path -LiteralPath (Join-Path $root $relative) -PathType Leaf)) { $errors.Add("Arquivo CineFlux ausente: $relative") }
}
if (Test-Path -LiteralPath (Join-Path $root 'node_modules/hyperframes/package.json')) {
    $installedHyperFrames = (Get-Content -LiteralPath (Join-Path $root 'node_modules/hyperframes/package.json') -Raw | ConvertFrom-Json).version
    if ($installedHyperFrames -ne $package.dependencies.hyperframes) { $errors.Add("HyperFrames $installedHyperFrames diverge do pin $($package.dependencies.hyperframes).") }
    else { Write-Host "HyperFrames: $installedHyperFrames (compartilhado pelo CineFlux e pelo adaptador Herk)" }
}
if (Test-Path -LiteralPath (Join-Path $root 'node_modules/gsap/package.json')) {
    $installedGsap = (Get-Content -LiteralPath (Join-Path $root 'node_modules/gsap/package.json') -Raw | ConvertFrom-Json).version
    if ($installedGsap -ne $package.dependencies.gsap) { $errors.Add("GSAP $installedGsap diverge do pin $($package.dependencies.gsap).") }
    else { Write-Host "GSAP: $installedGsap (única cópia local)" }
}

$requiredAssets = @(
    'assets/asr/faster-whisper-small/config.json', 'assets/asr/faster-whisper-small/model.bin',
    'assets/asr/faster-whisper-small/tokenizer.json', 'assets/asr/faster-whisper-small/vocabulary.txt',
    'assets/tts/pt_BR-cadu-medium/pt_BR-cadu-medium.onnx',
    'assets/tts/pt_BR-cadu-medium/pt_BR-cadu-medium.onnx.json', 'assets/tts/pt_BR-cadu-medium/MODEL_CARD',
    'assets/heditor-data/assets/models/selfie_multiclass_256x256.tflite',
    'assets/heditor-data/assets/models/depth_anything_v2_small.onnx',
    'assets/heditor-data/assets/models/hand_landmarker.task'
)
foreach ($relative in $requiredAssets) {
    if (!(Test-Path -LiteralPath (Join-Path $root $relative) -PathType Leaf)) { $errors.Add("Asset/runtime local ausente: $relative") }
}

$browserCandidates = @()
if ($env:HYPERFRAMES_BROWSER_PATH) { $browserCandidates += $env:HYPERFRAMES_BROWSER_PATH }
if ($env:USERPROFILE) {
    $browserRoot = Join-Path $env:USERPROFILE '.cache/hyperframes/chrome/chrome-headless-shell'
    $browserCandidates += Get-ChildItem -LiteralPath $browserRoot -Directory -Filter 'win64-*' -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName 'chrome-headless-shell-win64/chrome-headless-shell.exe' }
}
foreach ($programFiles in @($env:ProgramFiles, ${env:ProgramFiles(x86)})) {
    if ($programFiles) { $browserCandidates += Join-Path $programFiles 'Google/Chrome/Application/chrome.exe' }
}
$browser = $browserCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
if ($browser) { Write-Host "Navegador local: $browser" }
else { $errors.Add('Navegador do HyperFrames ausente; execute scripts/setup-cineflux.ps1 sem -SkipBrowserDownload.') }

if ($python -and (Test-Path -LiteralPath $python -PathType Leaf)) {
    $probe = @'
import importlib.metadata as m, json
required = {"faster-whisper":"1.2.1", "av":"18.1.1", "mediapipe":"1.2.3", "onnxruntime":"1.32.0", "opencv-contrib-python":"5.1.0.95", "piper-tts":"1.9.2", "pathvalidate":"3.3.1"}
result = {}
for name, expected in required.items():
    try: actual = m.version(name)
    except m.PackageNotFoundError: actual = None
    result[name] = {"expected": expected, "actual": actual, "ok": actual == expected}
print(json.dumps(result))
'@
    $json = (& $python -c $probe 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { $errors.Add("Não foi possível ler versões Python: $json") }
    else {
        $versions = $json | ConvertFrom-Json
        foreach ($name in @('faster-whisper','av','mediapipe','onnxruntime','opencv-contrib-python','piper-tts','pathvalidate')) {
            $entry = $versions.$name
            if (!$entry.ok) { $errors.Add("Dependência Python ${name}: esperado $($entry.expected), instalado $($entry.actual).") }
            else { Write-Host "Python ${name}: $($entry.actual)" }
        }
    }
}

if ($errors.Count -gt 0) {
    Write-Host 'CineFlux: ambiente incompleto.' -ForegroundColor Red
    $errors | ForEach-Object { Write-Host "- $_" -ForegroundColor Red }
    exit 1
}
Write-Host 'CineFlux: componentes, pins e assets locais prontos.' -ForegroundColor Green
Write-Host 'Free247Editor desktop não é dependência de execução; a entrada e a organização de trabalhos são do CineFlux.'
Write-Host 'O setup não mantém uma segunda instalação Node/Python/HyperFrames do Herk.'
