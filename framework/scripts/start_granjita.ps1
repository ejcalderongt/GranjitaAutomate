param([switch]$OpenPanel)
$ErrorActionPreference = 'Stop'
$name = 'GranjitaAutomateTiktok'
$root = Split-Path -Parent $PSScriptRoot
$url = 'http://127.0.0.1:8765'
if ($OpenPanel) {
    if ((Get-ScheduledTask -TaskName $name).State -ne 'Running') {
        Start-ScheduledTask -TaskName $name
    }
    for ($i = 0; $i -lt 30; $i++) {
        try {
            Invoke-WebRequest -Uri "$url/api/status" -UseBasicParsing -TimeoutSec 2 | Out-Null
        } catch {
            Start-Sleep -Seconds 1
            continue
        }
        Start-Process $url
        return
    }
    throw 'El panel local no respondio.'
}

# Run Panda only when its control endpoint and GUI process are absent.
if (-not (Get-NetTCPConnection -LocalPort 22222 -State Listen -ErrorAction SilentlyContinue) -and
    -not (Get-Process touping -ErrorAction SilentlyContinue)) {
    $panda = Join-Path ${env:ProgramFiles(x86)} 'panda_android\touping.exe'
    if (Test-Path -LiteralPath $panda -PathType Leaf) {
        Start-Process -FilePath $panda -WorkingDirectory (Split-Path -Parent $panda) -WindowStyle Hidden
    }
}

Set-Location -LiteralPath $root
& (Join-Path $root '.venv\Scripts\python.exe') -m scripts.start_granjita
exit $LASTEXITCODE
