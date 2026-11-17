# Restart only the verified listener of this framework.
function Restart-LabPanel {
    param([Parameter(Mandatory)][string]$Root)

    $ErrorActionPreference = 'Stop'
    $taskName = 'GranjitaAutomateTiktok'
    $launcher = Join-Path $Root 'scripts\start_granjita.ps1'
    $python = Join-Path $Root '.venv\Scripts\python.exe'
    $pythonPattern = '^\s*(?:"[^"]+"|\S+)\s+-m\s+(scripts\.start_granjita|ui\.lab_api)\s*$'

    # Check the configured start route before stopping anything.
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($task -and (@($task.Actions).Count -ne 1 -or
            $task.Actions[0].WorkingDirectory -ne $Root -or
            $task.Actions[0].Arguments -notmatch ('(?:^|\s)-File\s+"' + [regex]::Escape($launcher) + '"\s*$'))) {
        throw 'La tarea de Windows no apunta al lanzador de este repositorio. Revisala manualmente.'
    }

    if ($task -and $task.State -eq 'Disabled') {
        throw 'La tarea esta deshabilitada. Revisala antes de detener el panel.'
    }

    # Check every listener, including wildcard binds. Refuse an ambiguous port.
    $listeners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop |
        Where-Object LocalPort -eq 8765 | Select-Object -ExpandProperty OwningProcess -Unique)
    if ($listeners.Count -gt 1) {
        throw 'El puerto 8765 tiene varios propietarios. Revisalos manualmente.'
    }
    if ($listeners.Count -eq 1) {
        $owner = $listeners[0]
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
        $verified = $false
        if ($process.Name -eq 'python.exe' -and $process.CommandLine -match $pythonPattern) {
            if ($process.ExecutablePath -eq $python) {
                $verified = $true
            } elseif ($process.ParentProcessId) {
                # Windows venv may redirect to a base Python child.
                $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ParentProcessId)"
                $verified = $parent.ExecutablePath -eq $python -and
                    $parent.CommandLine -match $pythonPattern -and
                    $parent.CreationDate -le $process.CreationDate
            }
        }
        if (-not $verified) {
            throw "PID $owner en puerto 8765: no se pudo identificar como el panel de este repositorio. Revisa el proceso manualmente."
        }

        # Pin the process handle and check identity again before stopping it.
        $handle = Get-Process -Id $owner
        $null = $handle.Handle
        $again = Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
        if ($handle.HasExited -or $again.CreationDate -ne $process.CreationDate -or
                $again.CommandLine -ne $process.CommandLine) {
            throw 'El propietario del puerto cambio durante la comprobacion. Vuelve a intentar.'
        }
        $stillListening = @(Get-NetTCPConnection -State Listen -ErrorAction Stop |
            Where-Object LocalPort -eq 8765 | Select-Object -ExpandProperty OwningProcess -Unique)
        if ($stillListening.Count -ne 1 -or $stillListening[0] -ne $owner) {
            throw 'El puerto cambio de propietario durante la comprobacion. Vuelve a intentar.'
        }
        Stop-Process -InputObject $handle
        Start-Sleep -Seconds 2
    }

    # Start the existing task only when idle. Never stop or change the task.
    for ($i = 0; $i -lt 20; $i++) {
        $bound = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -eq 8765)
        if ($bound.Count) {
            throw 'El puerto 8765 volvio a ocuparse. Revisa su propietario antes de continuar.'
        }
        if (-not $task) {
            Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') -WindowStyle Hidden -WorkingDirectory $Root -ArgumentList @('-NoProfile', '-File', ('"{0}"' -f $launcher))
            return
        }
        $state = (Get-ScheduledTask -TaskName $taskName).State
        if ($state -eq 'Ready') {
            Start-ScheduledTask -TaskName $taskName
            return
        }
        if ($state -eq 'Disabled') {
            throw 'La tarea esta deshabilitada. Revisala manualmente.'
        }
        Start-Sleep -Seconds 1
    }
    throw 'La tarea sigue ocupada. Revisa su estado antes de iniciar otra instancia.'
}

if ($MyInvocation.InvocationName -ne '.') {
    Restart-LabPanel -Root (Split-Path -Parent $PSScriptRoot)
}
