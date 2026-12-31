$cineFluxRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$cineFluxProjectModules = Join-Path $cineFluxRoot 'node_modules'

$bundledNode = Join-Path $cineFluxRoot 'runtime/node-v22.23.5-win-x64/node.exe'
if (Test-Path -LiteralPath $bundledNode -PathType Leaf) {
    $cineFluxNodeExe = (Resolve-Path -LiteralPath $bundledNode).Path
} elseif ($env:CINEFLUX_NODE) {
    if (!(Test-Path -LiteralPath $env:CINEFLUX_NODE -PathType Leaf)) {
        throw "CINEFLUX_NODE não aponta para um executável: $env:CINEFLUX_NODE."
    }
    $cineFluxNodeExe = (Resolve-Path -LiteralPath $env:CINEFLUX_NODE).Path
} else {
    throw "Node local do kit não encontrado: $bundledNode. Execute .\scripts\setup-cineflux.ps1; o ambiente não usará Node global."
}
$versionText = (& $cineFluxNodeExe --version 2>$null).Trim()
if ($LASTEXITCODE -ne 0 -or $versionText -ne 'v22.23.5') {
    throw "Node incompatível: $versionText ($cineFluxNodeExe). O kit fixa Node v22.23.5; reextraia o runtime local ou remova CINEFLUX_NODE."
}
$cineFluxNode = Split-Path -Parent $cineFluxNodeExe

if (Test-Path -LiteralPath (Join-Path $cineFluxProjectModules 'hyperframes/bin/hyperframes.mjs')) {
    $cineFluxNodeModules = $cineFluxProjectModules
} elseif ($env:CINEFLUX_NODE_MODULES -and (Test-Path -LiteralPath (Join-Path $env:CINEFLUX_NODE_MODULES 'hyperframes/bin/hyperframes.mjs'))) {
    $cineFluxNodeModules = (Resolve-Path -LiteralPath $env:CINEFLUX_NODE_MODULES).Path
} else {
    throw 'HyperFrames não foi encontrado na raiz nem no caminho explícito CINEFLUX_NODE_MODULES. Execute npm ci ou configure esse caminho.'
}
$cineFluxHyperFrames = Join-Path $cineFluxNodeModules '.bin/hyperframes.cmd'
if (!(Test-Path -LiteralPath $cineFluxHyperFrames -PathType Leaf)) {
    throw "Launcher do HyperFrames não encontrado: $cineFluxHyperFrames"
}

$pythonCandidates = @()
$cineFluxVenvPython = Join-Path $cineFluxRoot '.venv/Scripts/python.exe'
if ($env:CINEFLUX_PYTHON -and (Test-Path -LiteralPath $env:CINEFLUX_PYTHON -PathType Leaf)) {
    $pythonCandidates += (Resolve-Path -LiteralPath $env:CINEFLUX_PYTHON).Path
}
if (Test-Path -LiteralPath $cineFluxVenvPython -PathType Leaf) {
    $pythonCandidates += (Resolve-Path -LiteralPath $cineFluxVenvPython).Path
}
$systemPython = Get-Command python.exe -ErrorAction SilentlyContinue
if ($systemPython -and $systemPython.Source) { $pythonCandidates += $systemPython.Source }

$cineFluxPython = $null
foreach ($candidate in ($pythonCandidates | Select-Object -Unique)) {
    try {
        $versionText = (& $candidate -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>$null).Trim()
        if ($LASTEXITCODE -eq 0 -and $versionText -match '^3\.12\.\d+$') {
            $cineFluxPython = $candidate
            break
        }
    } catch { }
}
if (!$cineFluxPython) {
    throw 'CineFlux requer Python 3.12. Crie .venv com Python 3.12 ou informe CINEFLUX_PYTHON.'
}
$pythonBin = Split-Path -Parent $cineFluxPython

$env:CINEFLUX_NODE = $cineFluxNodeExe
$env:CINEFLUX_NODE_MODULES = $cineFluxNodeModules
$env:CINEFLUX_PYTHON = $cineFluxPython
$env:Path = "$cineFluxNode;$pythonBin;$(Join-Path $cineFluxNodeModules '.bin');$env:Path"
if (!$env:HYPERFRAMES_CACHE_DIR) {
    $env:HYPERFRAMES_CACHE_DIR = Join-Path $cineFluxRoot 'work/hyperframes-cache'
}
if (!$env:HYPERFRAMES_BROWSER_PATH) {
    $chromeCache = Join-Path $env:USERPROFILE '.cache/hyperframes/chrome/chrome-headless-shell'
    $cached = Get-ChildItem -LiteralPath $chromeCache -Directory -Filter 'win64-*' -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^win64-\d+\.\d+\.\d+\.\d+$' } |
        Sort-Object { [version]$_.Name.Substring(6) } -Descending |
        ForEach-Object { Join-Path $_.FullName 'chrome-headless-shell-win64/chrome-headless-shell.exe' }
    $installed = @($env:ProgramFiles, ${env:ProgramFiles(x86)}) | Where-Object { $_ } |
        ForEach-Object { Join-Path $_ 'Google/Chrome/Application/chrome.exe' }
    $chromePaths = @($cached) + @($installed)
    $chrome = $chromePaths | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
    if ($chrome) { $env:HYPERFRAMES_BROWSER_PATH = $chrome }
}
