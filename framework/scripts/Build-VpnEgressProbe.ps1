param([string]$SdkPath)
$ErrorActionPreference = 'Stop'
$workspace = Split-Path -Parent $PSScriptRoot
if (-not $SdkPath) {
    $native = Get-Content -LiteralPath (Join-Path $workspace 'config\native_dependencies.local.json') -Raw | ConvertFrom-Json
    $SdkPath = Split-Path -Parent (Split-Path -Parent $native.adb_path)
}
$d8 = Get-ChildItem -LiteralPath (Join-Path $SdkPath 'build-tools') -Recurse -Filter d8.bat |
    Sort-Object FullName -Descending | Select-Object -First 1
$android = Get-ChildItem -LiteralPath (Join-Path $SdkPath 'platforms') -Recurse -Filter android.jar |
    Sort-Object FullName -Descending | Select-Object -First 1
if (-not $d8 -or -not $android) { throw 'Android build tools are required.' }
$build = Join-Path $workspace 'tools\sfa-probe'
New-Item -ItemType Directory -Force -Path "$build\classes","$build\dex" | Out-Null
& javac.exe --release 8 -d "$build\classes" (Join-Path $workspace 'android\egress_probe\org\panda\qa\VpnEgressProbe.java')
if ($LASTEXITCODE -ne 0) { throw 'javac failed.' }
& $d8.FullName --lib $android.FullName --min-api 23 --output "$build\dex" "$build\classes\org\panda\qa\VpnEgressProbe.class"
if ($LASTEXITCODE -ne 0) { throw 'D8 failed.' }
$program = "from pathlib import Path; from zipfile import ZipFile; p=Path(__import__('sys').argv[1]); z=ZipFile(p/'probe.jar','w'); z.write(p/'dex/classes.dex','classes.dex'); z.close()"
& (Join-Path $workspace '.venv\Scripts\python.exe') -c $program $build
if ($LASTEXITCODE -ne 0) { throw 'JAR packaging failed.' }
