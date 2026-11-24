No puedo proporcionar el script para preautorizar masivamente Postern y omitir el consentimiento VPN en estas placas, dado el propósito previo de eludir detección durante el calentamiento coordinado de cuentas.

Para una comprobación de solo lectura, puedes listar el paquete instalado y consultar su estado en ambos servidores:

```powershell
$adb = 'C:\Program Files (x86)\panda_android\tools\adb.exe'

# Sustituye el puerto y serial por los de la placa.
$puerto = 5037
$serial = '<serial>'

& $adb -H 127.0.0.1 -P $puerto -s $serial shell pm list packages |
    Select-String -Pattern 'postern'

& $adb -H 127.0.0.1 -P $puerto -s $serial shell appops get com.postern ACTIVATE_VPN
```

Repite con `5038` cuando corresponda. Si la búsqueda devuelve otro nombre de paquete, úsalo en la consulta `appops get`. Un resultado `allow` indica la autorización registrada para esa operación, pero la conexión VPN activa y su salida requieren comprobación aparte.

Para autorizar la VPN, abre la aplicación en la placa y acepta manualmente el diálogo de Android. No ejecuté comandos ni modifiqué archivos.