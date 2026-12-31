param([switch]$SkipBrowserDownload)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$venvPython = Join-Path $root '.venv/Scripts/python.exe'
$lock = Join-Path $root 'scripts/locks/windows-runtime-python.txt'
$nodeArchive = Join-Path $root 'runtime/node-v22.23.5-win-x64.zip'
$runtimeRoot = Join-Path $root 'runtime'
$nodeRuntime = Join-Path $runtimeRoot 'node-v22.23.5-win-x64'
$nodeExe = Join-Path $nodeRuntime 'node.exe'
$npmCli = Join-Path $nodeRuntime 'node_modules/npm/bin/npm-cli.js'
$expectedArchiveSha256 = '4a191082e9706866830379d577d2cc8a50c776fcd9436a8d061b063ed0d9a0e3'
$expectedNodeSha256 = '247e9693d316da9857e44990e5e11709f596f18112251b8026ec6eed80bdf38a'

function Get-CommandVersion([string]$Exe, [string[]]$Arguments) {
    $text = (& $Exe @Arguments 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Falha ao consultar $Exe $($Arguments -join ' '): $text" }
    return $text
}

$archiveHash = if (Test-Path -LiteralPath $nodeArchive -PathType Leaf) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $nodeArchive).Hash.ToLowerInvariant()
} else { $null }
if (!$archiveHash) {
    throw "Runtime Node local ausente: $nodeArchive. Restaure esse arquivo do ZIP CineFlux; não é necessário alterar o Node global."
}
if ($archiveHash -ne $expectedArchiveSha256) {
    throw "SHA-256 do runtime Node CineFlux divergiu do pin. Arquivo: $nodeArchive; esperado: $expectedArchiveSha256; obtido: $archiveHash."
}
if (!(Test-Path -LiteralPath $nodeRuntime -PathType Container)) {
    Write-Host 'Extraindo runtime Node/npm do kit para runtime/; esta etapa pode levar alguns minutos.'
    New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null
    Expand-Archive -LiteralPath $nodeArchive -DestinationPath $runtimeRoot
}
$npmPackage = Join-Path $nodeRuntime 'node_modules/npm/package.json'
if (!(Test-Path -LiteralPath $nodeExe -PathType Leaf) -or !(Test-Path -LiteralPath $npmCli -PathType Leaf) -or !(Test-Path -LiteralPath $npmPackage -PathType Leaf)) {
    throw "Runtime Node/npm extraído está incompleto (exige node.exe, npm-cli.js e npm/package.json) e foi preservado sem sobrescrita: $nodeRuntime. Confira o ZIP e extraia-o em uma pasta CineFlux nova."
}
$nodeBinaryHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $nodeExe).Hash.ToLowerInvariant()
if ($nodeBinaryHash -ne $expectedNodeSha256) {
    throw "SHA-256 do node.exe local divergiu do pin. Arquivo: $nodeExe; esperado: $expectedNodeSha256; obtido: $nodeBinaryHash. O arquivo foi preservado."
}
$nodeVersion = Get-CommandVersion $nodeExe @('--version')
if ($nodeVersion -ne 'v22.23.5') { throw "Node do kit incompatível: $nodeVersion; CineFlux fixa v22.23.5." }
$env:CINEFLUX_NODE = $nodeExe
$env:Path = "$(Split-Path -Parent $nodeExe);$env:Path"

foreach ($tool in 'ffmpeg.exe','ffprobe.exe') {
    if (!(Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "$tool não está no PATH. Instale uma compilação FFmpeg compatível antes de continuar."
    }
}

if (!(Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    $pythonExe = $null
    $pythonCandidates = @()
    if ($env:CINEFLUX_PYTHON) {
        $pythonCandidates += $env:CINEFLUX_PYTHON
    } else {
        $pythonCandidates += Get-Command python.exe -All -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -Unique
    }
    foreach ($candidate in $pythonCandidates) {
        if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
        try {
            $candidateVersion = Get-CommandVersion $candidate @('-c','import sys; print(sys.version_info[0], sys.version_info[1], sys.version_info[2])')
        } catch {
            # Ignora aliases da Microsoft Store e segue para o próximo Python encontrado.
            continue
        }
        if ($candidateVersion -match '^3 12 \d+$') {
            $pythonExe = $candidate
            break
        }
    }
    if (!$pythonExe) {
        $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
        if (!$pyLauncher) { throw 'Python 3.12 não encontrado. Instale Python 3.12 x64 ou defina CINEFLUX_PYTHON.' }
        & $pyLauncher.Source -3.12 -m venv $root/.venv
    } else {
        & $pythonExe -m venv $root/.venv
    }
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente .venv com Python 3.12.' }
}

$pythonVersion = Get-CommandVersion $venvPython @('-c','import sys; print(sys.version_info[0], sys.version_info[1], sys.version_info[2])')
if ($pythonVersion -notmatch '^3 12 \d+$') { throw ".venv usa Python $pythonVersion; recrie-a com Python 3.12." }
if (!(Test-Path -LiteralPath $lock -PathType Leaf)) { throw "Lock Python não encontrado: $lock" }

Push-Location $root
try {
    # Node e npm vêm do arquivo local do kit; nenhuma instalação global é alterada.
    Write-Host 'Instalando os pacotes Node fixados pelo package-lock.json dentro do CineFlux.'
    & $nodeExe $npmCli ci
    if ($LASTEXITCODE -ne 0) { throw 'npm ci falhou; consulte a saída acima e tente novamente após corrigir a causa.' }
    Write-Host 'Instalando os pacotes Python fixados dentro do .venv do CineFlux.'
    & $venvPython -m pip install --disable-pip-version-check -r $lock
    if ($LASTEXITCODE -ne 0) { throw 'A instalação Python falhou; consulte a saída acima e tente novamente após corrigir a causa.' }
    if (!$SkipBrowserDownload) {
        $hyperframes = Join-Path $root 'node_modules/.bin/hyperframes.cmd'
        if (!(Test-Path -LiteralPath $hyperframes -PathType Leaf)) { throw 'Launcher HyperFrames não encontrado após npm ci.' }
        & $hyperframes browser ensure
        if ($LASTEXITCODE -ne 0) { throw 'HyperFrames não conseguiu preparar o navegador. Consulte a saída e tente novamente após corrigir a causa.' }
    }
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path (Join-Path $root 'inbox'), (Join-Path $root 'outbox') | Out-Null
$previousCineFluxPython = $env:CINEFLUX_PYTHON
try {
    # O caminho base recebido para criar o venv não deve fazer o doctor ignorar
    # os pins recém-instalados no ambiente CineFlux.
    $env:CINEFLUX_PYTHON = $venvPython
    & (Join-Path $PSScriptRoot 'cineflux-doctor.ps1')
    if ($LASTEXITCODE -ne 0) { throw 'O doctor CineFlux reprovou o ambiente preparado; corrija os itens listados acima.' }
} finally {
    $env:CINEFLUX_PYTHON = $previousCineFluxPython
}

Write-Host "Ambiente CineFlux preparado. Node do kit $nodeVersion ($nodeExe); Python $($pythonVersion.Replace(' ', '.'))."
Write-Host 'Abra uma nova sessão PowerShell e execute: . .\scripts\cineflux-env.ps1'
