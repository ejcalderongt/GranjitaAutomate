# Tests use local functions as mocks. No Windows process or task is changed.
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts\reiniciar_panel.ps1')
$root = 'C:\fixture'
$moduleCommand = '"C:\fixture\.venv\Scripts\python.exe" -m scripts.start_granjita'

function Get-ScheduledTask {
    [pscustomobject]@{ State = 'Ready'; Actions = @([pscustomobject]@{
        WorkingDirectory = $root
        Arguments = '-File "C:\fixture\scripts\start_granjita.ps1"'
    }) }
}
function Get-NetTCPConnection {
    if ($script:occupied) { [pscustomobject]@{LocalPort = 8765; OwningProcess = 123} }
}
function Get-CimInstance {
    [pscustomobject]@{
        Name = $script:processName
        ExecutablePath = 'C:\fixture\.venv\Scripts\python.exe'
        CommandLine = $script:command
        CreationDate = [datetime]'2026-01-01'
    }
}
function Get-Process { [pscustomobject]@{Handle = 1; HasExited = $false} }
function Stop-Process { $script:stops++; $script:occupied = $false }
function Start-ScheduledTask { $script:starts++ }
function Start-Sleep {}

foreach ($case in @(
        @{Name='libre'; Occupied=$false; Process=''; Command=''; Stops=0; Starts=1},
        @{Name='panel'; Occupied=$true; Process='python.exe'; Command=$moduleCommand; Stops=1; Starts=1},
        @{Name='desconocido'; Occupied=$true; Process='node.exe'; Command='node app.js'; Stops=0; Starts=0},
        @{Name='otro Python'; Occupied=$true; Process='python.exe'; Command='python other.py'; Stops=0; Starts=0}
    )) {
    $script:occupied = $case.Occupied
    $script:processName = $case.Process
    $script:command = $case.Command
    $script:stops = 0
    $script:starts = 0
    $warning = ''
    try { Restart-LabPanel -Root $root } catch { $warning = $_.Exception.Message }
    if ($script:stops -ne $case.Stops -or $script:starts -ne $case.Starts -or
            ($case.Starts -eq 0 -and $warning -notmatch 'PID 123.*manualmente') -or
            ($case.Starts -ne 0 -and $warning)) {
        throw "Fallo: $($case.Name) stops=$script:stops starts=$script:starts $warning"
    }
    Write-Output "OK: $($case.Name)"
}
