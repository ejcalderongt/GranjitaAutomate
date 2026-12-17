# Pendientes

- [ ] Confirmar inventario y conexiones actuales de las placas.
- [ ] Confirmar activación de Panda VIP.
- [ ] Incorporar documentación y herramientas previas que el usuario identifique.
- [x] Definir y documentar el primer trabajo técnico: asistente de conexión v1 con SQLite.
- [x] Validar arquitectura y conexión principal: OTG mediante el proceso de Panda.
- [x] Localizar ADB de Panda y comprobar acceso no disruptivo al servidor local existente.
- [ ] Probar con el usuario el flujo físico OTG y la recuperación guiada de una placa desconectada o sin autorización.
- [ ] Integrar visualización opcional con scrcpy si se necesita además de Panda.
- [x] Corregir detección para combinar servidores ADB 5037 y 5038, conservar origen y evitar falsos desconectados entre servidores.
- [ ] Reconciliar los 41 registros de Panda con los 33 dispositivos accesibles detectados en ambos servidores.
- [x] Fase 2: implementar inventario detallado con evidencias, identidad interna independiente de IP e historial de cambios; ver docs/version-2.md. La asociación física entre transportes es manual y explícita.
- [x] Mostrar estado de servidores ADB, puertos, PID disponible y conexiones por servidor.
- [x] Proponer nombres por serial físico, preservar alias y verificar correspondencias antes de asociar cambios de IP.
- [ ] Revisar manualmente las fichas con serial repetido y la conexión con identidad en conflicto detectadas en v2.1.
- [ ] Validar docs/modelo-gestion-social.md y elegir primera plataforma/capacidad para el adaptador; proponer primero grupos y trabajos simulados.
- [ ] Evaluar piloto de tareas mediante ADB/Automate frente a agente Android propio en una aplicación de prueba.
- [x] Implementar primer laboratorio Appium/UiAutomator2 y comprobar lote de tres placas en la app local de prueba.
- [x] Instalar Automate oficial remotamente en una placa piloto y crear flujo mínimo de apertura del laboratorio.
- [ ] Resolver con el usuario los permisos solicitados por Automate, ejecutar y verificar el flujo mínimo antes de ampliar sus tareas.
- [x] Consultar la API Android documentada de Panda y mostrar correspondencias de inventario desde la aplicación.
- [x] Crear perfil y receta JSON reproducibles con previsualización y ejecución tipada de laboratorio.
- [x] Completar auditoría final de propagación: cinco paquetes en las 33 conexiones accesibles; los permisos de Automate siguen separados de la instalación.
- [ ] Fase 3: definir proveedor de IA, manejo de credenciales, contexto permitido y ejecución supervisada.
- [x] Implementar conciliación al iniciar, apertura de Panda, reintentos acotados y activos primero con diagnóstico.
- [ ] Probar recuperación tras apagado completo de PC/rack; verificar si requiere botón físico y configuración OTG persistente.
- [ ] Identificar marca/modelo/controlador del rack, mapear ranuras a seriales y verificar telemetría de energía por canal.
- [ ] Obtener enlace/ASIN del chasis anunciado como «20-phone farm»; el usuario no encuentra marca/modelo físico. No asumir API eléctrica por apariencia.
- [x] Aclarar prueba de las 17:00 GT: el usuario confirmó que no regresaron 30 y 65; 51 sí recuperó imagen e Internet.
- [ ] Diagnosticar pantallas 30 y 65; registrar rack y verificar seriales para posiciones 10→65, 17→30 y 20→51. Correspondencias confirmadas por el usuario, aún no verificadas por serial.
- [ ] Obtener leyenda de indicadores del rack; posición 20/pantalla 51 reportada con Internet e indicador azul, por lo que azul no equivale a falla.
- [x] Implementar orden físico permanente por serial, asignación verificada y vista opcional de activos primero (v2.5).
- [ ] Completar mapa físico rack/posición/serial y elegir números Panda libres; aplicar desde el diálogo y comprobar persistencia tras reiniciar Panda.
- [x] Subfase 4.2: snapshots lógicos y archivos propios en SQLite, verificación/recuperación inicial de ausentes, historial y CLI; v2.6.
- [ ] Probar recuperación 4.2 tras apagado completo y arranque real del rack; confirmar cobertura de fichas que hoy tienen identidad ambigua o están desconectadas.
- [ ] Definir archivos/puntos de control útiles para las tareas; incorporar captura posterior a tareas y política de retención/backups externos. Actualmente se captura al crear base o por acción explícita.
- [ ] Evaluar adaptadores de exportación/importación de datos internos de apps específicas; no existe respaldo integral Android ni restauración de sesiones en 4.2.
- [x] Crear flujo básico lab_like reproducible en Granjita Lab, con selección, verificación y resultados SQLite.
- [ ] Validar un lote elegido por el usuario con el flujo solo Me gusta; no confundir estado ya marcado con una interacción nueva.
- [x] Guardar métricas estructuradas y destino por tarea lab_like, indicadores globales y auditoría exportable en JSON (v2.8).
- [x] Simplificar creador de tareas con selección por cantidad, indicadores de conectividad, likes por dispositivo, scroll y horario inicio/fin GT (v2.9).
- [ ] Validar una tarea con horario futuro elegido por el usuario, manteniendo PC y panel abiertos; las pruebas de límites ya están automatizadas.
- [x] Simplificar pantalla principal con pasos numerados, menú Avanzado, indicadores grandes y tooltips; nombres Snapshots y Automatización (v2.10).
- [x] Agregar trazas finas correlacionadas en SQLite, visor/exportación y feedback por ejecución (v2.11).
- [ ] Reunir muestras reales de duración/errores antes de ajustar tiempos o reintentos; medir costo de apertura Appium y clasificar incidentes a partir de trazas, sin contar errores anidados como placas fallidas.
- [x] Revisar trazas operativas y auditoría del lote; reforzar estabilidad/referencia del botón después del scroll sin repetir clics inciertos (v2.12).
- [ ] Comparar fallos del flujo estabilizado en nuevos lotes antes de afirmar reducción de errores; conservar pendientes los dos resultados históricos sin confirmar.
- [ ] Medir snapshots con concurrencia acotada de dos identidades; el inicio secuencial observado tomó unos 60 s.
- [ ] Distinguir listeners de forward/transporte de servidores host ADB antes de contar sus timeouts como incidentes operativos.
- [x] Agregar indicador visual de likes nuevos verificados e historial por dispositivo/destino, con filtros y exportación (v2.13).

- [x] Comparar activos Panda/ADB el 2026-10-26: coinciden 33 seriales físicos; ver docs/comparacion-panda-2026-10-26.md.
- [ ] Separar detectados de asociados/aptos en el indicador y revisar conflictos actuales de pantallas 06, 30, 46, 50, 51 y 65, conservando historial.

- [x] Resolver las siete conexiones en conflicto de 06, 30, 46, 50, 51 y 65 mediante serial actual verificado, respaldo y auditoría (2026-10-26).
- [x] v2.20: resolver fichas históricas duplicadas de 04, 11, 28 y 62; ahora 33 en línea y 33 aptos.

- [x] v2.14: agregar app origen y preparación verificable para Granjita Lab/TikTok con auditoría SQLite y receta reproducible.
- [ ] Completar bienvenida/sesión de TikTok en placa de prueba y elegir publicación identificable; mapear y validar estado de like antes de habilitar el adaptador externo. Pantalla 06 solo tiene apertura comprobada.

- [x] v2.15: revisar último envío y distinguir en UI apertura completada, likes pendientes de mapeo, historial y cancelación; sin relanzar tareas.

- [x] v2.16: limpieza de trazas con archivo previo y resumen explícito del cierre y aperturas del lote; historial preservado.
- [x] v2.17: comprobación independiente posterior al lote; verificar nuevamente primer plano sin relanzar la app.

- [x] v2.17: comprobación posterior automática y manual, en trabajador separado, con historial SQLite y CLI independiente; sin relanzar apps.

- [x] v2.18: revisar resultados actuales y simplificar indicador de Automatización a tres cifras, estado y verificación; detalle conservado.

- [x] v2.19: corregir detección de primer plano para ResumedActivity sin prefijo m; confirmar nuevamente las 15 apps procesadas.
- [ ] Resolver configuración inicial de TikTok en dispositivos de prueba con el usuario; apertura no confirma cuenta lista y no se han elegido datos de perfil automáticamente.

- [x] Validar desde la UI la apertura de TikTok en los 14 pendientes: 14/14 confirmados, lote terminado y verificación posterior correcta (20:03 GT).
- [x] v2.20: reemplazar rótulos fijos v2.13 de la ventana principal por la versión del paquete.

- [x] Repetir desde la UI sobre todos los 29 aptos: 29/29 en primer plano, lote correcto (20:08 GT); todas las apps ya estaban abiertas.
- [x] v2.20: completar apertura de 04, 11, 28 y 62 tras consolidar sus fichas; cuatro lanzamientos y verificación en primer plano correctos.
- [ ] Si se requiere evaluar arranque desde cerrado, preparar una prueba explícita fuera de TikTok; la repetición de todos los aptos verificó continuidad, no arranque en frío.

- [x] v2.20: consolidar 04, 11, 28 y 62 sin pérdida de historia; 33/33 aptos y verificados desde la UI, cuatro lanzamientos confirmados.


- [x] v2.21: inventario de apps/cuentas y declaraciones manuales persistentes; 25 fichas TikTok indexadas (19 con cuenta, 6 sin cuenta), sin alterar sesiones.
- [ ] Completar declaración de los 8 equipos restantes e identificar cuentas propias mediante perfil visible; validar piloto real del adaptador positivo de TikTok.
- [ ] Revisar ocho pantallas históricamente no comprobadas y crear adaptadores de cuenta para otras apps; no inferir sesión desde feed.
- [ ] Definir respaldo externo privado de SQLite; Git no incluye datos de cuentas.


- [x] 2026-10-28: crear memoria inicial docs/contexto-inicial.md y enlazar su lectura/mantenimiento desde AGENTS.md y README; conserva síntesis fechada sin necesitar todo el chat.
- [ ] Mantener la memoria inicial al cerrar avances materiales; priorizar su sección de pendientes para resolver entradas históricas ya superadas, sin borrar la cronología.

## Framework QA — 2026-11-02

- [x] Incorporar código, documentación y pruebas del framework en `framework/`.
- [ ] Validar feed real tras resolver el filtro GeoIP y completar login manual.
- [ ] Definir respaldo privado de SQLite y sesiones excluidas de Git.
- [ ] Trabajar desde `framework/` del repositorio o revisar explícitamente futuras copias.

## QA Panda — 2026-11-02

- [x] Implementar adaptador y flujo finito QA con visión opt-in; 329 tests.
- [x] Verificar inventario real y seis vínculos de ejemplo, sin acciones físicas.
- [ ] Validar captura fresca y aceptación de un swipe con operador presente.
- [ ] Definir retención y respaldo privado de screenshots y telemetria_panda.db.

## Inventario vinculado — 2026-11-02

- [x] Confirmar 34 identidades físicas y vincular sus números Panda e histórico AGX.
- [x] Preservar datos y generar respaldo previo e inventario CSV privado.
- [ ] Recuperar conexión de la ficha visual 01 y verificar identidad antes de vincular.

## QA masivo CSV — 2026-11-02

- [x] Cargar y revalidar las 34 placas desde CSV con concurrencia y gate RPM.
- [x] Ampliar SQLite privada con serial y alias, preservando filas anteriores.
- [ ] Validar un lote fisico autorizado con las placas listas y revisar cada resultado.

## 2026-12-02 - Operator proxy
- [x] Correct installed Super Proxy package and safe ADB errors.
- [ ] End-to-end warming remains unverified; no live run executed for this fix.

## 2026-12-02 - Interaction ledger
- [x] Search, filters, attempt text, legacy compatibility and publication coverage.
- [ ] Validate real post field mappings and independent publication confirmation.



## 2026-12-05 - Step trace audit
- [x] Install Trazas tab, structured Vision context and simulated thematic QA.
- [x] Validate synthetic browser filters and both isolated test suites.
- [ ] Validate real search selectors and independent publication evidence.
- [ ] Isolate pending repository changes before remote synchronization.
See framework/docs/TRAZAS_OPERADOR.md.


## 2026-12-05 - Evidencia de interacciones

- [x] Verificar visor y reporte en Edge con cinco intentos sinteticos.
- [ ] Verificar por separado la lectura de metadatos y la publicacion real en una prueba autorizada.


## 2026-12-05 - Rediseno y auditoria

- [x] Verificar las diez vistas y el reporte en navegador.
- [ ] Validar la lectura de Vision y la evidencia de publicacion con una prueba real autorizada.


## 2026-12-05 - Centro de operacion

- [x] Verificar agregacion, exclusiones y grafica por red en Edge.
- [ ] Restablecer permiso de escritura del remoto para publicar los commits locales si el push sigue rechazado.


## 2026-12-05 - Observacion de red

- [x] Validar diagnostico de solo lectura y sesion de observacion con reloj simulado.
- [ ] Acreditar la salida via proxy con una prueba independiente autorizada.


## 2026-12-05 - Control de cupos

- [x] Verificar corte por cupos, concurrencia y ADB con datos temporales.
- [ ] Verificar en vivo solo si se autoriza una prueba controlada.

## 2026-12-14 - SFA proxy pilot
Resolved 2026-12-14: operator authorized the VPN permission and rollout to 32 awake targets. SFA always-on, foreground service, core listener and direct HTTPS with ES GeoIP were verified for all 32. Next: select three targets when instructed; investigate intermittent provider rejections. See framework/docs/SFA_ROLLOUT.md.


- Remote backup for the 2026-12-14 SFA rollout remains pending: origin rejected push to dev2026-work with HTTP 403. The source and documentation commit is preserved locally; restore repository write access before retrying.

## 2026-12-14 - Device metadata
- [x] Persist device account observations, provenance, history and technical facts; add manual-reader panel.
- [ ] Validate actual TikTok/X own profiles when visible; registration email remains unknown.
- [ ] Back up private metadata SQLite and device salt through the private backup process.
- [ ] Restore origin write access for remote backup; prior pushes returned HTTP 403.

- [x] Make saved metadata discoverable from the connection table and display technical facts expanded (2026-12-14).

- [x] Allow metadata reads over current physically verified ADB routes without requiring Panda association; validated on the previously blocked plate (2026-12-14).

## 2026-12-16 - Screen text
- [x] Local OCR, private text history, explicit own-profile navigation and real X validation from the panel.
- [ ] Validate TikTok navigation and profile capture on a selected live device.
- [ ] Refine OCR candidates into additional independently verified fields; registration email remains unknown.
- [ ] Restore GitHub write permission; source commits are retained locally.

## 2026-12-16 - Fleet account inventory
- [x] Read all 35 available devices, reconcile SQLite observations, and generate a private inventory CSV.
- [ ] Review terms on 11 TikTok devices and permission prompts on 2; resume only the pending readings after operator decisions.
- [ ] Restore X sessions on 4 devices; inspect foreground/profile blockers listed in the private CSV.
- [ ] Confirm whether the X profile shared by two plates is intentional.
- [ ] Read the absent device when available and privately back up SQLite and the CSV.
- [ ] Restore GitHub write permission; local source commits remain preserved.

## 2026-12-16 - Current VPN policy (supersedes full-fleet activation)
- [x] Keep clients on all 35 available devices and remove SFA configuration from 34 except the preserved pilot.
- [ ] Wait for the operator to select the other two devices before applying any credentials. Never bulk-import profiles to the fleet.
- [ ] Check the one absent device when accessible; keep it client-only unless explicitly selected.
- [x] Restore pilot traffic with operator authorization and verify ES egress (2026-12-17).
- [ ] Compare longer data samples to settled provider usage before budgeting a multi-device deployment.
- [ ] Privately back up new evidence and restore GitHub write access for source backup.

- [ ] Pilot account-settings phone extraction on one selected device; validate TikTok and X routes, masked/full visibility and attribution before fleet rollout. See framework/docs/DEVICE_REPORT.md.

- [x] Implement and validate account phone reader with full X / masked TikTok pilots and UI/PDF/Excel integration (654 tests).
- [ ] Run the explicit fleet phone census separately; resolve permission/auth prompts on affected devices and recheck the preserved VPN pilot without changing its configuration.

- [x] Execute phone census on 35 available plates; validate 93 saved attempts and export full fleet plus effectiveness (657 tests).
- [ ] Resolve remaining terms, permission, login and attribution blockers before another explicit phone census; one disconnected plate remains unread. Review two shared complete-number groups in the private report.

- [x] Simplify contact reports, hide technical values, apply green/red observed/missing states and verify repeatable PDF/Excel exports from the app (658 tests).
