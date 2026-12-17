# Bitácora

## 2026-10-23

- Se recuperó el contexto disponible de los chats sobre Panda VIP y ADB.
- Se vinculó la carpeta de trabajo AGX con el repositorio GranjitaAutomate.
- Se creó la estructura inicial de documentación y las instrucciones de mantenimiento.
- No se ejecutaron cambios sobre las placas Android.
- Se documentó una propuesta inicial de asistente de conexión con Python, PySide6, ADB y scrcpy opcional. Falta confirmar conexión física y versiones Android; la tecnología aún no fue aprobada por el usuario.
- Posteriormente el usuario aprobó la arquitectura y confirmó OTG mediante el proceso de Panda como conexión permanente deseada. Se actualizó la propuesta; queda pendiente verificar la integración técnica con Panda.
- Se construyó v1 con PySide6 y SQLite portable: detección y validación asíncronas, inventario, alias, historial, reintentos guiados, revisión periódica opcional, apertura de Panda y respaldo SQLite.
- Se confirmó comunicación real con 17 dispositivos Android 12 mediante el servidor ADB local, sin reiniciarlo. Se evita ejecutar un cliente ADB de otra versión.
- Los accesos observados son TCP/IP, por lo que la conexión física OTG no se da por validada. Se añadió la distinción a la interfaz.
- Se creó el acceso directo del escritorio y se verificó la interfaz con las 17 placas. Pasaron cinco pruebas de protocolo, autorización, tiempo límite, inventario, persistencia de alias y respaldo SQLite.
- Se diagnosticó la diferencia Panda 41 / aplicación 17: existen dos servidores ADB, con 17 y 16 dispositivos distintos respectivamente, en 5037 y 5038. Se validaron los 16 del segundo servidor. Falta soporte de inventario combinado y reconciliar los registros desconectados de Panda. Se guardó un diagnóstico reproducible sin identificadores privados.
- Se confirmó por los procesos padre que Panda (touping) inició ambos procesos adb a la misma hora. El motivo interno del reparto sigue sin confirmarse; gestión por grupos o carga es solamente una hipótesis.
- El usuario definió fase 2 (inventario detallado) y fase 3 (tareas e interpretación contextual mediante IA en cuentas controladas). Se registró la hoja de ruta y la propuesta de evaluar ADB/Automate antes de un agente Android propio. No se instalaron agentes ni se ejecutaron interacciones en cuentas.
- Se implementó v2: panel de servidores/puertos/PID, agregación de conexiones, búsqueda, fichas de inventario con 34 observaciones, evidencia y cambios, asociación física explícita y manejo de fallos parciales.
- Se migró SQLite con respaldo previo y conservación de alias/eventos. Se inventariaron 33 conexiones. En 14 se observó su y en 19 no, sin ejecutar su ni confirmar ausencia de root.
- Pasaron once pruebas automatizadas y se revisaron visualmente la ventana y la ficha de inventario.

## 2026-10-24

- Se implementó v2.1 con nombres automáticos basados en serial físico, columna separada de identidad, conservación de alias y asociación conservadora después de cambios de IP.
- Se agregó respaldo previo a migración SQLite v3, recuperación de seriales de capturas existentes y alertas por seriales repetidos o cambios de identidad en una IP.
- Pasaron 15 pruebas y se verificó la interfaz con datos reales. Se observaron un serial compartido entre dos fichas y una conexión con identidad en conflicto; no se fusionaron ni sobrescribieron automáticamente.
- Se incorporó a AGENTS.md la instrucción de hacer commit y push después de cada avance funcional verificado.
- Se documentó una propuesta de gestión social con cuentas separadas de placas, grupos, trabajos persistentes, estadísticas verificables, adaptadores API y ejecución Android de laboratorio. Se recomienda Appium/UiAutomator2 para el piloto y evaluar Automate para flujos sencillos. No se instalaron herramientas ni se ejecutaron acciones sociales.
- Se preparó el laboratorio Appium 3.8.0/UiAutomator2 8.7.0, SDK aislado con ADB de Panda y APK local sin INTERNET. Pasó una prueba real de like, comentario y scroll en una placa; el lote entre servidores sigue en estabilización. Se aprobaron 20 pruebas automatizadas. El usuario autorizó intentar instalar Automate remotamente desde Google Play.
- Se completó el lote real de tres placas con ambos servidores ADB, verificando like, comentario y scroll locales. Se estabilizó la APK y su actualización con instalación explícita preservando datos. Los procesos ADB de Panda mantuvieron sus PID.
- Se agregó el panel de laboratorio a v2.2 con selección por identidad, lotes secuenciales, pausa/cancelación, resultados e historial SQLite separado. Se revisó visualmente y se aprobaron nuevamente 20 pruebas.
- Se instaló remotamente Automate oficial en una placa piloto y se creó el flujo Granjita Lab - abrir laboratorio. La ejecución quedó pendiente de autorización para tres privilegios que solicita Automate; no se concedieron. Se conservó el flujo configurado.
- Se implementó propagación verificable de los cinco APK, conservando datos y sin conceder permisos. Se verificó una pasada completa de 30 fichas; la ampliación a tres transportes adicionales usa coincidencia actual de getprop y onlySerial de Panda sin alterar asociaciones históricas.
- Se comprobó la API Android oficial de Panda por WebSocket local: 33 registros en modo OTG con onlySerial. Se agregó adaptador de lectura y panel de comparación; no se enviaron cambios de nombres, grupos o ajustes por la API.
- Se agregaron perfiles y recetas JSON versionables, validación, ejecución local explícita y copia inmutable con hash por tarea. Se aprobaron 30 pruebas, incluyendo trabajadores de los diálogos de laboratorio y Panda API.
- Auditoría final: los cinco paquetes están instalados en las 33 conexiones accesibles, incluidas tres verificadas por coincidencia de Panda onlySerial y getprop. No se copiaron datos de cuentas ni se otorgaron permisos de Automate.
- Se completó una receta JSON real de laboratorio y se verificó su almacenamiento inmutable con hash. Se agregó carga de recetas en el panel. V2.3 incluye API Panda de lectura y guía de perfiles/recetas.
- Se aprobaron 33 pruebas con código de salida 0. Se ajustó la liberación de trabajadores Qt y la limpieza de las pruebas de interfaz para evitar un fallo al cerrar el proceso de pruebas.

## 2026-10-24 · Arranque y conciliación v2.4

Se agregó apertura de Panda cuando falta, reconexión acotada de transportes conocidos, comparación con API, activos primero y en verde, diagnóstico por fila y resumen separado de seriales/transportes. Se corrigió la duplicación de candidatos detectada durante la prueba real. Se inspeccionó USB de Windows sin identificar telemetría eléctrica por ranura. Ver docs/arranque-y-rack.md; no se realizó apagado físico y no se atribuyen fallos de energía sin medición. Validación: 37 pruebas con salida 0 y comprobación del panel.

## 2026-10-24 · Referencia visual del chasis

El usuario no observa marca/modelo. Se registró la variante visible «20-phone farm» y los límites de identificación; las publicaciones semejantes no prueban fabricante ni capacidades eléctricas. Pendiente enlace/ASIN o etiquetas/conexiones externas para identificar controlador. No se almacenaron capturas privadas del pedido ni se cambiaron configuraciones de las placas.

## 2026-10-24 · Prueba física de posiciones 10, 17 y 20

Se registraron correspondencias reportadas con pantallas 65, 30 y 51. La posición 20/pantalla 51 recuperó imagen e Internet según operador aunque sigue azul; no usar color como diagnóstico de conectividad. Recuperación requirió Habilitar/Escanear en Panda. Hay contradicción sobre las dos pantallas que no regresaron, pendiente aclaración. Falta identificador de rack y seriales; no se modificaron asociaciones del inventario ni se guardó la foto.


## 2026-10-24 · Aclaración de recuperación física

El usuario confirmó que las pantallas ausentes son 30 (posición 17) y 65 (posición 10). La 51 (posición 20) recuperó imagen e Internet según el reporte. Se resolvió la contradicción documental; sin nueva prueba remota ni diagnóstico eléctrico.

## 2026-10-24 · Orden físico v2.5

Se implementó mapa rack/posición/serial con número Panda único, vista fija predeterminada y activos primero opcional. Una fila por ficha evita duplicar sus transportes. La asignación verifica getprop y bloquea identidades ambiguas. La aplicación individual de nombre/número a Panda comprueba identidad, colisiones y lectura posterior, y conserva evidencia local. Migración SQLite v4 con respaldo. Sin asignaciones físicas inventadas ni renombres reales todavía: faltan rack y seriales verificados. Validación: 41 pruebas con salida 0 y panel revisado. Guía: docs/orden-fisico.md.

## 2026-10-24 · v2.6, subfase 4.2: snapshots

Se agregaron manifiestos, archivos BLOB con hashes y eventos de recuperación a granjita.sqlite3 (migración v5 con respaldo). Tras la conciliación inicial se crea base si no existe o se verifican/recuperan solo archivos propios ausentes. Archivos diferentes e inventario se comparan sin revertir datos recientes o ajustes. Panel y CLI incluidos; no se reanudan tareas inciertas ni se respaldan sesiones/datos internos de apps ajenas. 50 pruebas pasan con salida 0. Captura actualizada completa en 28/28 fichas elegibles; errores del intento con transportes obsoletos quedaron registrados. Recuperación real de un JSON propio verificada byte por byte. Integridad SQLite correcta. Sin prueba de corte completo del rack. Guía detallada: docs/subfase-4-2-snapshots.md; índice: docs/versiones.md.

## 2026-10-24 · v2.7: primer flujo básico de likes

Se agregó lab_like con receta local reproducible y acceso directo dentro del panel de laboratorio. Lee el estado, solo pulsa si falta y confirma SI; no comenta ni desplaza. Guarda acción y receta/perfil en SQLite, evidencia local y resultados inciertos sin reintento. 53 pruebas pasan. Ver docs/flujo-likes.md.

## 2026-10-24 · v2.8: métricas auditables de likes

Se agregaron contexto inmutable y eventos de ejecución a automation.sqlite3, contadores globales por tarea, detalle de destino y exportación JSON con receta/perfil y evidencia referenciada por SHA-256. Se separan aplicados de ya marcados y resultados sin confirmar; no se infieren resultados históricos desde texto. Respaldo previo a agregar las tablas. 56 pruebas pasan. Ver docs/metricas-likes.md.

Piloto auditado 72a2a356-18f4-4896-9ecd-ab0229a92568 completado: 1 procesado, 0 aplicados nuevos, 1 ya marcado, 0 sin confirmar. El piloto anterior permanece histórico sin medición estructurada. Se verificó SHA-256 de evidencia y exportación local JSON.

## 2026-10-24 · v2.9: creador de tareas, horario y scroll

Se simplificó el panel en Tarea, Resultados y auditoría y Herramientas. Encabezado con en línea/aptos/seleccionados, selección por cantidad, refresco real antes de ejecutar, receta de máximo de tarjetas por dispositivo y scroll tras cada like. Desde–Hasta representa fecha/hora GT, según aclaración del usuario. Ventana y parámetros persistidos con selección real en SQLite; sin reanudación tras cierre. Métricas por tarjeta con destino exacto. 63 pruebas pasan y piloto real de tres tarjetas completado: dos likes nuevos, una ya marcada, tres scrolls. No se ejecutó lote de diez ni horario futuro real. Guía: docs/creador-tareas.md.

## 2026-10-24 · v2.10: pantalla principal guiada

Se organizaron tres pasos visibles: conectar/comprobar, revisar/elegir y preparar/ejecutar. Snapshots y Automatización reemplazan los rótulos técnicos. Se movieron nombres, inventario, mapa físico, ADB/API, preferencias y respaldo a Avanzado. Cuatro indicadores de cantidad grandes, tooltips y tabla simplificada con columnas técnicas opcionales. Sin alterar lógica de tareas ni asociaciones. Revisión visual con estilo real y 63 pruebas existentes correctas. Guía: docs/ui-principal.md.

## 2026-10-24 · v2.11: trazas finas y feedback

Se instrumentaron Panda, ADB, inventario, snapshots, identidad y Appium con tiempos, contexto por dispositivo/tarea y correlación entre hilos. Base SQLite independiente con retención acotada, visor Avanzado → Conexión y diagnóstico → Logs y trazas, exportación y feedback observado/esperado. Sin cuerpos, salidas ni mensajes brutos en la traza. Se corrigió separación de eventos de tests para no confundirlos con fallas reales, preservando copia anterior. Validación: 68 pruebas, búsqueda real con 222 eventos correlacionados, piloto local completado con 37 eventos vinculados a tarea y exportación, nota técnica persistida e integridad SQLite correcta. Primer dato: apertura de sesión 5.3 s sobre tarea de 8.2 s, una sola muestra. Guía: docs/logs-y-feedback.md.

## 2026-10-24 · v2.12: revisión de resultados y estabilidad del flujo

Se cruzaron trazas reales con el lote histórico de 28 placas: 26 tareas completas y 2 para revisar; 81 tarjetas verificadas (76 likes nuevos, 5 ya marcados), 2 sin confirmar y 1 sin iniciar. No se reejecutaron las tareas inciertas. Se reforzó la estabilidad del botón y su referencia después del scroll, con verificación solo de lectura ante una vista recreada. Nuevos tiempos separados para instalación y creación Appium. 71 pruebas y piloto real de tres tarjetas ya marcadas correctos; no se atribuye mejora de velocidad ni resolución definitiva de los fallos. Snapshots iniciales medidos en 59.8 s; paralelismo acotado queda propuesto. Informe y reproducción: docs/revision-logs-2026-10-24.md y scripts/review_results.py.

## 2026-10-24 · v2.13: likes logrados e historial visual

Se agregó contador grande en verde en Automatización y tarjeta en la ventana principal. Total deduplicado de nuevos verificados, con actualización por tarjeta y consulta principal de solo lectura. Nueva pestaña Historial de likes con fecha, dispositivo, destino, resultado, tarea y evidencia; filtros y exportación JSON. Destinos ausentes permanecen No disponible. Sin interacciones reales nuevas ni reinterpretación de históricos. 72 pruebas y revisión visual correctas. Guía: docs/indicador-likes.md.


## 2026-10-24 · Verificación de respaldo y sincronización

Por solicitud del usuario se comprobó dev2026 contra origin con fetch: cero commits pendientes en ambos sentidos antes de este registro. La entrega funcional v2.13 está respaldada en 4b62efa; su guía, pruebas y límites constan en docs/indicador-likes.md y el registro de versiones. Se corrigió la continuidad de la tabla de versiones para mantener su lectura ordenada. Las bases SQLite, trazas, evidencias y respaldos privados de data/ permanecen locales y excluidos de Git; la sincronización del repositorio no constituye un respaldo externo de esos datos. No se ejecutaron nuevas tareas ni fue necesario repetir pruebas funcionales para este cierre documental.


## 2026-10-26 · Comparación actual con Panda

Consulta de lectura: Panda y ADB coinciden en 33 identidades físicas; 34 conexiones por duplicado del número 46 entre servidores. La base del panel conserva 27 validadas y siete conexiones en conflicto correspondientes a seis equipos. Logs del día: 68 timeouts de reconexión y uno de Panda, sin equivaler a equipos únicos averiados. Informe: docs/comparacion-panda-2026-10-26.md. No se reasignaron identidades.


## 2026-10-26 · Reasociación de conexiones en conflicto

Se respaldó SQLite y reasociaron siete conexiones a seis fichas existentes, verificando serial/fabricante/modelo con Android y Panda. Resultado: 33 equipos en línea, conjunto idéntico a Panda, cero conflictos de conexión y 29 aptos. Persisten duplicados históricos de 04, 11, 28 y 62, sin fusionar. Historial preservado, auditoría privada y 77 pruebas correctas. Procedimiento: docs/reasignacion-identidades-2026-10-26.md.


## 2026-10-26 · v2.14: perfil de app origen y apertura

Selector Granjita Lab/TikTok, preparación inmediata con validación de identidad, instalación existente y primer plano, sin relanzar si ya está abierta. Perfil y resultado persistidos en SQLite; preparación separada de métricas y piloto de likes. TikTok abierto en Panda 06 y segunda comprobación sin relanzar; captura del usuario muestra bienvenida, sin publicación para validar likes. Adaptador TikTok pendiente y bloqueado explícitamente; el like mapeado sigue siendo del laboratorio. 87 pruebas y revisión visual correctas. Guía: docs/app-origen.md.


## 2026-10-26 · v2.15: diagnóstico y resultados del lote

El último envío 19:24 GT fue app_prepare para un dispositivo: TikTok abierto correctamente en 4.1 s, mapeo de likes pendiente; no hubo una ejecución de likes fallida. El último lote múltiple de laboratorio es histórico del 24: una completa, una detenida por cancelación y 26 canceladas. Se agregó resumen del lote completo, app/acción y presentación App abierta · Likes pendientes de mapeo, separando métricas históricas y cancelaciones. Estados originales intactos, sin reejecución. 91 pruebas y revisión visual correctas. Informe: docs/revision-batch-2026-10-26.md.


## 2026-10-26 · v2.16: limpiar trazas y cierre visible

Botón Limpiar logs en Automatización y visor, respaldo SQLite verificado y corte que conserva eventos nuevos, sin borrar auditoría de tareas. Resumen visible en todas las pestañas: cierre explícito, abiertas, sin confirmar, sin ejecutar y pendientes. Último lote: 13/29 abiertas, dos para revisar y 14 canceladas. Limpieza real 19:35 GT: 35 393 eventos archivados, cero posteriores al corte, 110 tareas preservadas. 98 pruebas correctas y revisión visual. Guía docs/limpieza-logs-y-resumen.md.


## 2026-10-26 · v2.17: comprobación posterior independiente

Otro trabajador relee identidad y primer plano tras el lote de apertura; indicador Verificando ejecución…, columna con fecha/hora, conteos y cierre de comprobación. Botón Verificar último lote y CLI reproducible sin relanzar apps. Historial aditivo app_verifications con respaldo previo, estados originales intactos. Comprobación real en proceso Python separado del lote de 29: 13 en primer plano, una fuera, una no identificable y 14 canceladas omitidas. 101 pruebas y revisión visual correctas. Guía docs/verificacion-posterior-apps.md.


## 2026-10-26 · v2.18: indicador compacto y revisión del último lote

Último lote registrado: 29 tareas de apertura, 13 completas, dos para revisar y 14 canceladas antes de iniciar. Verificación posterior: 13 en primer plano, una fuera, una no identificable y 14 omitidas. Se aclara límite de trazas tras limpieza y se conservan resultados. Indicador reducido a estado/app, tres cifras grandes y estado/hora de comprobación; detalle en tabla y tooltip, cierre inferior compacto. 103 pruebas y revisión visual correctas; sin ejecutar tareas ni alterar auditoría. Guía docs/resumen-compacto-automatizacion.md.


## 2026-10-26 · v2.19: falso negativo de apertura TikTok

Diagnóstico de pantalla 24: Android declara ResumedActivity sin prefijo m, omitido por nuestro lector. Se admitió esa variante con lectura conservadora de paquetes actuales; históricos ignorados. Pantalla 56 está abierta en configuración inicial según captura; su tarea anterior se canceló. Segunda lectura 19:51 GT: 15 abiertas y 14 canceladas omitidas, sin relanzar ni completar onboarding. Se conservan estados históricos. 105 pruebas correctas. Guía docs/tiktok-deteccion-inicial.md.


## 2026-10-26 · Prueba real desde Automatización 2.19

Se ejecutaron mediante UI las 14 fichas canceladas del lote anterior. Nuevo lote dbe48acd-aaab-4836-bf41-1b45691b4ffd, 20:03 GT: 14 completas, 13 apps lanzadas y una ya abierta; verificación posterior 14 en primer plano y cero errores ligados. Indicador verde 14/14, cero para revisar y sin ejecutar. Se usó el panel real como ventana independiente por limitaciones del controlador con diálogos dependientes. Sin likes ni cambios de cuenta. Reproducción y límites: docs/prueba-apertura-ui-2026-10-26.md.


## 2026-10-26 · Repetición UI sobre todos los aptos

Desde Tarea → Todos → Abrir y comprobar TikTok se procesaron los 29 aptos. Lote 2d6ef9db-2f7d-4e7a-9304-edbf0faa22f4, 20:08 GT: 29 completas, segunda verificación 29 en primer plano y cero errores. Todas ya estaban abiertas: esta repetición no prueba arranque en frío. Lectura de 04, 11, 28 y 62: conectadas, TikTok instalado, launcher en primer plano; excluidas por serial histórico repetido y sin intento de apertura. Sin cambios de cuentas ni identidades. Informe docs/prueba-todos-aptos-2026-10-26.md.


## 2026-10-26 · v2.20: cuatro fichas integradas y lote 33/33

Se consolidaron explícitamente 04, 11, 28 y 62 con serial/metadatos actuales únicos y Panda, bajo UUID canónico más antiguo y referencias históricas. Esquema SQLite 6 con respaldo; no se eliminaron fichas, identidades, snapshots, observaciones ni checkpoints. Resultado 33 en línea/aptos, cero duplicados activos e integridad ok. Prueba real UI: lote de85e30c-c095-4978-85aa-ceb360a0d57f, 20:22 GT, 33 completas/verificadas y cero errores; los cuatro se lanzaron y los otros 29 ya estaban abiertos. 112 pruebas, vista previa posterior sin cambios. Se corrigieron rótulos de versión principal. Guía docs/consolidacion-identidades.md.


## 2026-10-27 · v2.21: apps, cuentas y declaración del usuario

Panel Apps y cuentas, inventario técnico de cuatro apps, asignación separada de observación y lectura conservadora de TikTok. Esquema SQLite 7 con respaldo e historial. Auditoría inicial histórica: 33 equipos, 132 observaciones técnicas y 33 de pantalla; no se atribuyeron cuentas desde feeds. Hoy se importaron 25 declaraciones del usuario, vinculadas inequívocamente por API Panda/serial: 19 con cuenta, 6 sin cuenta y 8 pendientes. Se conserva fuente manual, sin inventar identificadores ni confirmar sesiones. Importador transaccional con respaldo previo; 131 pruebas. Guía docs/inventario-apps-y-cuentas.md.


## 2026-10-28 · Memoria inicial del workspace

Se creó docs/contexto-inicial.md con versión/arquitectura, fuentes de datos, hechos históricos fechados, identidad, pruebas, aprendizajes, límites y prioridades. AGENTS.md exige leerla y mantenerla; README y contexto original enlazan la síntesis. Se distingue el ciclo TikTok solicitado de lo realmente implementado y ejecutado, sin asumir aceptación de propuestas. Actualización documental, sin nuevas pruebas Android ni cambios funcionales. Se verificaron enlaces locales y diff.

## 2026-11-02 — respaldo del framework QA (America/Guatemala)

Se incorpora en `framework/` el código desarrollado en la carpeta local Framwork,
sin modificar la aplicación histórica ni datos privados. Suite de referencia:
319 pruebas aprobadas. Ver [detalle y límites](framework-qa-2026-11-02.md).

## 2026-11-02 — región europea del proxy verificada

Se corrigió país Aleatorio por España en el generador SOCKS5 y se aplicó
la conexión generada al entorno privado. Preflight real: HTTPS 200, ES/EU,
status passed y cierre confirmado; sin TikTok ni OpenAI. El filtro EU sigue
activo. Detalle: [configuración residencial](../framework/docs/PROXY_CHEAP_RESIDENTIAL.md).

## 2026-11-02 — QA físico Panda asíncrono

Se agrega main_panda.py con API WebSocket documentada, vínculo onlySerial,
capturas frescas, visión opt-in y transacciones por lote. Suite: 329 pruebas
aprobadas. Preflight real: seis placas de ejemplo vinculadas; sin capturas,
gestos ni OpenAI. Ver [guía Panda QA](../framework/docs/PANDA_QA.md).

## 2026-11-02 — inventario físico vinculado

Se confirmaron 34 entradas Panda y 34 seriales físicos Android sobre dos servidores
ADB; todos vinculados por identidad exacta al histórico AGX. Sin conflictos,
capturas, gestos ni OpenAI. Respaldo previo SQLite y conservación de 10.831
registros históricos, 38 identidades históricas y cero interacciones comprobados.
La ficha 01 no aparece en vivo; no se inventó su identidad. Suite: 332 pruebas
aprobadas. Ver [inventario](../framework/docs/PANDA_INVENTORY.md).

## 2026-11-02 — QA masivo desde inventario privado

Se incorpora main_panda_masivo.py con lectura del CSV real, exclusion de 01 y
seriales vacios, revalidacion fisica, Vision con concurrencia maxima de cinco
y limite configurable de inicios por minuto. SQLite privada conserva serial y
alias con vista logs_panda_farm. Preflight real: 34 placas admitidas sin acciones
fisicas ni Vision. Suite: 338 pruebas aprobadas. Ver framework/docs/PANDA_MASIVO.md.

## 2026-12-02 - Operator proxy launcher

Corrected Super Proxy package in the active worker and added safe ADB failure
reasons. Isolated device launch accepted with code 0. No warming or Vision run.
Details: framework/docs/OPERATOR_PROXY_FIX_2026-12-02.md.

## 2026-12-02 - Publication and comment ledger

Added an indexed private interaction ledger and a searchable local panel with
paging, context coverage, repeated-comment indicators and attempt details.
Legacy comment text remains readable without invented post identification.
Physical read-only metadata sample did not expose author/description/link;
real post identification remains unverified. No warming or Vision executed.
See framework/docs/INTERACTION_LEDGER.md.


## 2026-12-05 - Step traces installed

Installed step-level JSONL audit for TikTok worker, legacy heater and X.
Local Trazas tab exposes bounded recent events and app/error/simulation filters.
Synthetic browser check passed with ten events (five successes, five failures).
Local suite: 356 passed. Operational framework suite: 592 passed.
No live device action or Vision request executed. Thematic consumption is an
explicit simulation; real search mappings and independent publication proof
remain unverified. See framework/docs/TRAZAS_OPERADOR.md.
Deployment files remain local: existing unrelated pending changes are preserved;
no mixed commit or remote synchronization was performed.


## 2026-12-05 - Auditoria con capturas

Panel local actualizado con formularios ADB equivalentes, visor de evidencias, filtros por red y accion, exportacion CSV y ayuda. Verificacion en Edge con cinco intentos simulados y 595 pruebas aprobadas. Sin acciones reales. Ver framework/docs/AUDITORIA_CAPTURAS.md.


## 2026-12-05 - Rediseno integral del panel

Se instalo navegacion adaptable, controles consistentes y estilos compartidos en las diez vistas. Auditoria real quedo en Herramientas con filtros por origen, descripcion, visor y descarga de PNG y exportacion CSV. Edge verifico diez vistas y tres intentos sinteticos. 595 pruebas aprobadas. Evidencia local: framework/runs/rediseno-panel-validacion.json.


## 2026-12-05 - Centro de operacion

Resumen activo con inventario reciente, trabajo diario TikTok/X y grafica de 7 o 14 dias. Las simulaciones se excluyen y la corrida historica aparece plegada. Verificacion en Edge y 596 pruebas aprobadas.


## 2026-12-05 - Observacion de red

Panel local con diagnostico de solo lectura y observacion de conectividad durante 15 minutos. Prueba con perdida y recuperacion simuladas en Edge, 599 pruebas aprobadas. Los calentadores se conservaron intactos. Evidencia local: framework/runs/network-observation-validation.json.


## 2026-12-05 - Limites de ejecucion

El worker web y los dos calentadores usan el control compartido de cupos. Se verificaron los argumentos del panel, la exclusion por ADB y la auditoria existente. 605 pruebas aprobadas y corte previo a apertura probado en los tres ejecutables con inventario simulado.

## 2026-12-14 - SFA pilot configuration
Installed official SFA 1.14.9 on the authorized target and imported private AGX-ES profile. One standalone Android core HTTPS exit was independently located in Madrid, ES. A later attempt failed; VPN permission remains pending. Details: framework/docs/SFA_PROXY_PILOT.md. No secrets or private evidence included.


## 2026-12-14 - Authorized SFA rollout
Completed installation and always-on activation on 32 awake, identity-verified targets after explicit VPN permission approval. Final state and direct HTTPS/GeoIP checks passed for all 32; two asleep devices were untouched. Native probes and two tunnel reconnects recovered initial failures. Added reproducible verification source and private evidence exclusions. See framework/docs/SFA_ROLLOUT.md.

## 2026-12-14 - Persistent device metadata
The active Devices view now reads stored Google/social account metadata and technical facts from a separate private SQLite database. Explicit collection saved 33 Google accounts across 32 devices. Manual refresh was verified in the live UI; 613 hermetic tests passed. TikTok/X own-profile adapters are implemented with fixture coverage; actual social handles and linked registration emails remain unverified. See framework/docs/DEVICE_METADATA.md. Device metadata is not queried on each UI refresh.

## 2026-12-14 - Metadata discoverability fix
The saved fingerprint was present for 32 devices; the panel was below the full connection table and technical facts were collapsed. Added a visible entry button above the table, made Ver detalle scroll to the selected saved metadata, and expanded technical facts by default. Live browser verification on one device confirmed the selected record, 11 fact fields, and panel at viewport top. JavaScript syntax and diff checks passed. No new device queries were introduced.

## 2026-12-14 - Metadata read without Panda association
Fixed an unnecessary Panda-association requirement: a plate can be absent in Panda while its physical ADB identity is verified. The monitor now retains current verified metadata routes in memory; the metadata API accepts these routes with fresh monitor state and still checks the expected physical identity before and after reading. Historical IPs and client-supplied routes are not accepted. The UI distinguishes availability, missing saved data and per-part results. Live manual reading of the previously blocked plate persisted one Google account and 11 technical fields. Social profile reads remain pending. 613 hermetic tests passed, including verified-route fallback, stale-route rejection and preservation on failure. GitHub backup remains blocked by HTTP 403.

## 2026-12-16 - Local screen-to-text and own-profile reader
Added explicit local Windows OCR to the device metadata panel, API and CLI. Images stay in memory; private SQLite schema v2 stores text, app/source, date and unverified candidates, with history and a backup before migration. Ir a mi perfil y leer provides bounded navigation in the foreground social app. Real X validation on the selected plate confirmed the own-profile handle and saved 392 OCR characters through the live UI. Feed mentions stayed unverified. Fixed Android builds that acknowledge /dev/tty without returning XML, UTF-8 decoding, Spanish X drawer wording and stale route availability during startup. Full suite: 623 hermetic tests passed; JavaScript syntax passed. TikTok navigation still needs live validation. See framework/docs/DEVICE_METADATA.md. No private data or images are included in Git; remote backup remains subject to the existing HTTP 403 permission blocker.

## 2026-12-16 - Fleet account inventory
Completed explicit inventory on 35 identity-verified available devices, excluding one absent device. Google accounts and facts were saved for all 35 (36 account-device records); OCR text exists for 33. Confirmed X profiles on 26 devices and TikTok profiles on 16; one X profile is shared by two devices. Pending X: 9 (4 login, 2 foreground, 3 profile). Pending TikTok: 19 (11 terms, 2 permissions, 3 foreground, 3 profile). No credentials, terms, permissions or aliases were changed. Added a bounded two-worker inventory program, installed-app launch validation, OCR fallback for animated TikTok feeds, new-layout own-profile markers, and X header attribution excluding repost mentions. SQLite integrity and run/account/OCR reconciliation passed; 631 hermetic tests passed. UI verified confirmed and pending cases. Private CSV and validation reports are in framework/runs/; see framework/docs/DEVICE_METADATA.md. Remote backup still requires repository write access.

## 2026-12-16 - VPN scope correction: client-only fleet
The operator explicitly corrected the deployment: keep the SFA client installed everywhere, but configure credentials on only three explicitly selected devices. Only the preserved pilot is selected; do not select or configure the other two, and do not restore the old fleet-wide credential rollout. Executed identity-guarded removal of SFA data/profiles, always-on selection and our imported credential copies on the other 34 available devices. Three missing clients were installed from the verified official APK. Independent checks: 35 clients installed, one active service/always-on selection (pilot), 34 DNS successes outside the pilot, 35 identities rechecked and 34 catalog flags cleared. Pilot profile hash/settings/service matched before and after. One absent device remains pending. Other proxy app data was preserved. 638 hermetic tests passed. See framework/docs/SFA_ROLLOUT.md and framework/docs/NETWORK_DIAGNOSIS_2026_12_16.md.

Before this correction, diagnosis found 19 active SFA tunnels unable to pass provider HTTPS and 16 devices using the local WAN. The provider reported 5 GB allocated/5 GB used, auto-extension off; saved credentials matched the API. No traffic purchase or provider changes were made. Pilot configuration is retained, but provider egress remains blocked by exhausted traffic.

## 2026-12-16 - Saved fleet report and phone acquisition analysis
Added whole-roster SQLite-only visual report with shared-account evidence, configuration comparisons, dated observations and PDF/Excel exports. Export runtime paths remain private. 644 hermetic tests passed; independent workbook inspection confirmed five sheets, 36 inventory rows and 42 profile hyperlinks. Rendered export pages inspected. Phone acquisition is analyzed in framework/docs/DEVICE_REPORT.md: hierarchy then local OCR, account attribution, explicit masked/full/blocked states, no masked-digit reconstruction. Phone extraction is not implemented or physically validated yet.

## 2026-12-16 - Account phone reader and report integration
Implemented reader v2 and private SQLite schema v3 with migration backup, dated per-account phone history, complete/masked/blocked states and source. The UI now selects TikTok/X and explicitly reads account settings; reports remain SQL-only and include phone evidence in UI, PDF and Excel. Only complete international numbers create shared-phone findings. Fixed duplicate icon/caption targets and Android bidi formatting. Physical validation: complete X phone on one connected pilot, masked TikTok phone on another; same own profile rechecked after navigation. X also passed a UI-button end-to-end read. Both download buttons passed; independent workbook and rendered PDF checks passed, workbook style checker found zero violations. 654 hermetic tests passed. No credentials, account settings, VPN configurations or permissions changed. This is a validated reader and pilot data, not a completed fleet phone census. See framework/docs/DEVICE_REPORT.md.

## 2026-12-16 - Fleet phone census completed
Read both apps on 35 of 36 roster devices: 70 device/app results, 93 saved reader attempts, 24 complete X phones (68.6%) and 12 source-masked TikTok phones (34.3%). Two complete-number groups span distinct accounts. All attempts reconciled to SQLite, integrity passed, 79 historical account keys and existing fact keys preserved, private baseline/final backups made. Fixed zero-size hidden X Posts boundaries, recovering eight additional phones; 657 tests passed. PDF/Excel/CSV and effectiveness evidence remain private under framework/runs/phone-census-final-report/. Excel/PDF checks and live UI passed. Pending prompts and one absent device remain unmodified; no account, VPN or permission settings changed. See framework/docs/DEVICE_REPORT.md.

## 2026-12-16 - Simplified contact reports and repeatable UI exports
Hidden SHA/build strings and technical similarity groups from UI/PDF/Excel while retaining SQLite/API facts. Observed email, TikTok/X accounts and phones are green; missing phone values have an explicit red legend. Partial values stay labelled partial. Excel adds dedicated phone columns, wrapped contacts and a short Dispositivos sheet. PDF census report reduced from 14 to five pages. Live app generated PDF and two Excel downloads; repeated workbooks had identical data and no new device reads were created. Independent color/hash/style/content checks passed; 658 hermetic tests passed. Revised private exports: framework/runs/phone-census-simple-report/. No device settings or stored observations changed.

## 2026-12-17 - Pilot egress restored and data budget sampled
Verified the previous upstream was exhausted, applied a separate residential SOCKS5 package to the single selected pilot and checked Android DNS, HTTPS and ES egress. No other devices were updated. The read-only usage sample covers TikTok feed gestures, X feed gestures and X detail views. Provider billing data was delayed. See framework/docs/SFA_ROLLOUT.md for sample sizes and limitations.
