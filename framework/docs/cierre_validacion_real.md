# Cierre de validación previa a E
13 de noviembre de 2026 · Guatemala

## P. Push · bloqueado
El remoto apunta a GranjitaAutomate y dev2026-work permanece en 69f3505. El local estaba en a736bc6, siete commits por delante. El comando git push --dry-run origin dev2026-work terminó en 128. GitHub devolvió HTTP 403 y denegó escritura a la cuenta autenticada. El comando separado de inspección del alcance de la credencial fue rechazado por la revisión automática de ejecución. Por ello quedan sin verificar el alcance del PAT, su vigencia y las reglas de rama. No se capturaron cabeceras ni se cambiaron credenciales. Acción del titular: verificar que el PAT vigente incluye este repositorio y Contents: Read and write, y que su cuenta puede escribir en dev2026-work. Repetir dry-run y verificar paridad del remoto tras publicar.
Evidencia: runs/cierre_validacion_P.json.

## A. HTTPS desde Android · no acreditado
Las cinco placas respondieron al ping hacia ipv4.icanhazip.com. En las cinco faltaba curl. No se obtuvo ningún código HTTP y cambiar el destino no suplía la ausencia de cliente de prueba. Falta una sonda HTTPS desde Android. No hay evidencia de filtrado del destino.
| Placa | Método | Resultado | Duración de ping |
| --- | --- | --- | --- |
| p04 | ping | correcto | 0.109 s |
| p05 | ping | correcto | 0.219 s |
| p06 | ping | correcto | 0.094 s |
| p07 | ping | correcto | 0.110 s |
| p02 | ping | correcto | 0.157 s |

Evidencia: runs/cierre_validacion_A.json.

## B. Arranque del servicio · medido
Start-ScheduledTask arrancó el panel desde un estado sin escucha. La primera respuesta del API llegó en 4,30 s con 34 fichas. El inventario en vivo llegó en 7,85 s con 34 fichas, 32 conectadas, dos ausentes y cero reconectando. No se observó una recuperación adicional en la medición. Se midió el servicio del panel.
Evidencia: runs/cierre_validacion_B.json y runs/granjita_startup.log.

## C. Pérdida y recuperación · simulación aprobada
El monitor pasó de CONECTADA (0/5) a RECONECTANDO (1/5) y regresó a CONECTADA (0/5). Se observó una sola solicitud simulada. Quedó pendiente comprobar una desconexión física y la actualización visual en el navegador.
Evidencia: runs/cierre_validacion_C.json.

Prueba en vivo, 13 de noviembre de 2026 a las 19:05 (Guatemala). Experimento GT, mosaico 04, siguió asociada por Panda y ADB con modo avión activo (1) y Wi-Fi desactivado según Android (0). El ping desde la placa a ipv4.icanhazip.com respondió en 0,094 s de tiempo total de comando. No se observó pérdida ni transición de recuperación. Queda pendiente una prueba que interrumpa efectivamente la ruta que usa la placa. HTTPS sigue sin acreditar.
Evidencia: runs/cierre_validacion_C_modo_avion.json.

## D. Recursos · medición del proceso
Durante 300,52 s, el proceso que aloja el panel y el monitor registró 0,00 % de CPU media y pico en las muestras, y 75,58 MiB de memoria residente máxima. La muestra cumple los límites de 5 % y 200 MB para ese proceso. La medición excluye procesos hijos, Panda y el navegador. La apertura de la pestaña no se pudo comprobar porque la revisión automática rechazó el comando.
Evidencia: runs/cierre_validacion_D.json.

## E. Cuatro placas excluidas · diagnóstico parcial
| Placa | Hallazgo | Acción |
| --- | --- | --- |
| p25 | Volvió a aparecer en Panda y coincide con ADB. TikTok estaba en primer plano. La causa de la ausencia anterior queda abierta. | Revalidar pantalla para tanda 2. |
| p26 | Ausente de Panda y de las identidades verificadas por ADB. | Revisar alimentación y enlace físico antes de reasociar en tanda 2. |
| p31 | Ausente en la lectura actual. La captura anterior es negra y la respuesta de Vision la contradice. La causa física de la imagen negra queda abierta. | Revisar conexión, pantalla y captura de Panda en tanda 2. |
| p32 | Identidad verificada y TikTok en primer plano en esta lectura. La captura anterior mostraba selección de perfil de Facebook. | Verificar el feed en una nueva revisión de solo lectura en tanda 2. |
Evidencia: runs/cierre_validacion_EF.json y registros p31_i1 y p32_i1 del run D_resume_39ac8424c69644e6ba932a50e036d316.

## F. Reconfirmación · aprobada
Se verificaron 30 de 30 identidades aprobadas mediante Panda y ADB. El alcance se conserva en 30 placas.

p01, p02, p03, p04, p05, p06, p07, p08, p09, p10 · VERIFICADAS

p11, p12, p13, p14, p15, p16, p17, p18, p19, p20 · VERIFICADAS

p21, p22, p23, p24, p27, p28, p29, p30, p33, p34 · VERIFICADAS

Evidencia: runs/cierre_validacion_EF.json.

## G. Decisión
Listo para autorizar E: NO. Falta publicar los commits y confirmar el remoto, acreditar HTTPS desde Android y completar las comprobaciones físicas y de recursos pendientes. Sin cambios de código. Cero swipes y cero consultas a Vision.
