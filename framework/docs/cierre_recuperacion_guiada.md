# Cierre de recuperación guiada de la placa 36
16 de noviembre de 2026 · Guatemala

## P. Publicación en GitHub
Se ejecutaron git remote -v, git status --short --branch y git push --dry-run origin dev2026-work. El remoto apunta a GranjitaAutomate, dev2026-work local estaba nueve commits por delante, y git ls-remote confirmó la punta remota 69f3505. El ensayo terminó con código 128. GitHub devolvió HTTP 403, «Permission to ejcalderongt/GranjitaAutomate.git denied to ejcalderongt». No se obtuvieron cabeceras HTTP ni se verificaron el alcance, la vigencia del PAT o los permisos de la rama. La inspección de la credencial había sido rechazada por la revisión automática en la validación anterior, sin cambios de credenciales. El administrador debe confirmar que el PAT vigente incluye el repositorio con Contents: Read and write y que su cuenta puede publicar en dev2026-work.
Autochequeo: denegación confirmada, permiso exacto indeterminado. Evidencia previa: ../runs/cierre_validacion_P.json.

## A. Placa 36 (p26)
La lectura inicial confirmó ausencia en Panda y ADB, cinco intentos previos registrados y una IP histórica que responde con otra identidad. El operador conectó la placa directamente por USB. La primera lectura no enumeró ningún transporte USB ni encontró la identidad esperada. La segunda, a las 11:30:31 (Guatemala), confirmó el mismo resultado en 1,422 s. La recuperación quedó detenida antes de Habilitar. Faltan enumeración USB, habilitación en Panda, cambio a OTG, escaneo de la IP actual y confirmación posterior por identidad física.
Autochequeo: pendiente de enumeración USB. Probar con el equipo encendido y desbloqueado, un cable de datos y otro puerto del servidor. Si aparece un aviso de depuración USB, confirmar que corresponde al servidor del laboratorio.
Evidencia: [inventario y segunda lectura](../runs/cierre_recuperacion_guiada.json) y [escaneo anterior](../runs/diagnostico_36_escaneo.json).

## B. Dirección ocupada
Una prueba controlada del monitor con inventario simulado pasó de DIRECCION_OCUPADA a CONECTAR_USB al retirar del inventario la otra identidad. La etiqueta se recalculó sin acción manual. Eso permite confirmar la lógica del panel. La liberación de la IP en la red física quedó pendiente.
Autochequeo: aprobado en simulación, pendiente en vivo. [Timeline](../runs/cierre_recuperacion_B.json).

## C. Alcance
De las dos ausentes anteriores, p26 sigue ausente y su dirección anterior corresponde a otro equipo. p31, mosaico 42, volvió a aparecer y se verificó su identidad por Panda y ADB. No presentó conflicto de dirección en esta lectura. La validación de su pantalla pertenece a otra prueba.
Autochequeo: conflicto observado solo en p26. [Inventario](../runs/cierre_recuperacion_guiada.json).

## D. Validaciones heredadas
| Prueba | Evidencia y estado |
| --- | --- |
| D1 HTTPS | Las cinco placas respondieron al ping. Ninguna tenía curl. HTTPS sin acreditar. [Registro](../runs/cierre_validacion_A.json) |
| D2 Reinicio | El servicio del panel respondió en 4,30 s y mostró inventario en vivo en 7,85 s, con 32 conectadas y dos ausentes. El tiempo tras reiniciar Windows por completo sigue pendiente. [Registro](../runs/cierre_validacion_B.json) |
| D3 Desconexión | La simulación confirmó las transiciones. En vivo, el modo avión de la placa 04 mantuvo ADB y ping. Falta observar una pérdida real y su recuperación sin recargar la UI. [Simulación](../runs/cierre_validacion_C.json) · [Prueba en vivo](../runs/cierre_validacion_C_modo_avion.json) |
| D4 CPU | Medición previa de 300,52 s del proceso del panel y monitor, con 0,00 % medio y pico observado y 75,58 MiB de memoria máxima. Quedaron fuera Panda, procesos hijos y navegador. Falta validar con la pestaña abierta. [Muestras](../runs/cierre_validacion_D.json) |
Autochequeo: evidencia previa reutilizada, criterios físicos y HTTPS aún pendientes.

## E. Decisión
Listo para autorizar E: NO. Pendientes la recuperación USB/OTG de la 36, la sincronización remota, HTTPS desde Android y las comprobaciones físicas y de recursos descritas arriba. Cero swipes y cero consultas a Vision.
