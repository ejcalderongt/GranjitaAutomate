param()

$ErrorActionPreference = 'Stop'
$origin = Join-Path (Split-Path -Parent $PSScriptRoot) 'ui'
$target = 'C:\dev\Framwork\framework\ui'
$files = @(
    'lab_api.py',
    'lab_static\index.html',
    'lab_static\app.js'
)
foreach ($file in $files) {
    $sourceFile = Join-Path $origin $file
    $targetFile = Join-Path $target $file
    if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Split-Path -Parent $targetFile) -PathType Container)) {
        throw "No se pudo localizar el origen o destino de $file."
    }
}
$heaterTarget = 'C:\Users\labor\OneDrive\Documents\calentador.py'
$heaterSource = Join-Path $PSScriptRoot 'calentador.py'
$heaterOriginal = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'calentador-original.sha256') -Raw).Trim()
$heaterCurrent = (Get-FileHash -LiteralPath $heaterTarget).Hash
$heaterUpdated = (Get-FileHash -LiteralPath $heaterSource).Hash
if ($heaterCurrent -ne $heaterOriginal -and $heaterCurrent -ne $heaterUpdated) {
    throw 'calentador.py fue editado desde la revisión. Se conserva la versión actual.'
}
if ($heaterCurrent -ne $heaterUpdated) {
    Copy-Item -LiteralPath $heaterSource -Destination $heaterTarget
}
$telemetryTarget = Join-Path (Split-Path -Parent $heaterTarget) 'telemetria_local.py'
if (-not (Test-Path -LiteralPath $telemetryTarget)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'telemetria_local.py') -Destination $telemetryTarget
}
foreach ($file in $files) {
    Copy-Item -LiteralPath (Join-Path $origin $file) -Destination (Join-Path $target $file)
}
Write-Host 'Archivos actualizados. Reinicia el servidor del panel y recarga el navegador con Ctrl + F5.'
