# ==========================================
# INSTALADOR MASIVO DE POSTERN CON TIMEOUT
# ==========================================
$adb = 'C:\Program Files (x86)\panda_android\tools\adb.exe'
$puertos = @('5037', '5038')
$apk = 'C:\Users\labor\Downloads\Postern-3.1.2.apk'
$timeoutSegundos = 30

Write-Host "Iniciando instalacion de Postern con timeout de $timeoutSegundos segundos..." -ForegroundColor Cyan

if (-not (Test-Path $apk)) {
    Write-Host "ERROR: No se encuentra el APK en $apk" -ForegroundColor Red
    exit 1
}

$exitosas = @()
$fallidas = @()

foreach ($puerto in $puertos) {
    Write-Host "`nRevisando servidor ADB en puerto $puerto..." -ForegroundColor Yellow
    
    $dispositivos = & $adb -H 127.0.0.1 -P $puerto devices | Select-String -Pattern "device$"
    
    if (-not $dispositivos) {
        Write-Host "No hay dispositivos en el puerto $puerto." -ForegroundColor DarkGray
        continue
    }

    foreach ($linea in $dispositivos) {
        $serial = ($linea -split "`t")[0].Trim()
        Write-Host "  Procesando: $serial" -ForegroundColor White

        # Usamos un proceso asincrono con timeout para evitar bloqueos
        $job = Start-Job -ScriptBlock {
            param($adbPath, $p, $s, $apkPath)
            & $adbPath -H 127.0.0.1 -P $p -s $s install -r $apkPath 2>&1
        } -ArgumentList $adb, $puerto, $serial, $apk

        $completed = Wait-Job -Job $job -Timeout $timeoutSegundos

        if ($null -eq $completed) {
            # Se agoto el tiempo
            Stop-Job -Job $job
            Remove-Job -Job $job
            Write-Host "    [TIMEOUT] La placa no respondio en $timeoutSegundos segundos. Saltando..." -ForegroundColor Red
            $fallidas += $serial
        } else {
            # Termino a tiempo
            $resultado = Receive-Job -Job $job
            Remove-Job -Job $job
            
            if ($resultado -match "Success") {
                Write-Host "    [OK] Instalado correctamente." -ForegroundColor Green
                $exitosas += $serial
            } else {
                Write-Host "    [ERROR] Fallo: $resultado" -ForegroundColor Red
                $fallidas += $serial
            }
        }
    }
}

Write-Host "`n=== RESUMEN DE INSTALACION ===" -ForegroundColor Cyan
Write-Host "Exitosas: $($exitosas.Count)" -ForegroundColor Green
foreach ($e in $exitosas) { Write-Host "  - $e" -ForegroundColor Green }

Write-Host "Fallidas/Timeout: $($fallidas.Count)" -ForegroundColor Red
foreach ($f in $fallidas) { Write-Host "  - $f" -ForegroundColor Red }

Write-Host "`nProceso terminado." -ForegroundColor Cyan