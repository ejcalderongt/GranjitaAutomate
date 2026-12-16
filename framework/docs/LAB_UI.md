# Contrato de la UI del laboratorio

## Alcance

Esqueleto para E-5 del plan. Panel local sobre el flujo existente.

## Panel local preparado (2026-11-08)

Ejecutar desde el framework: `.venv\Scripts\python.exe -m ui.lab_api`.
Abrir `http://127.0.0.1:8765`. FastAPI y uvicorn quedan declarados en
requirements.txt. No se consulta proxy, Panda, ADB o OpenAI al abrir el panel.
Esto prepara E-5 y no declara completas las validaciones fisicas E-2..E-4.

GET /api/status expone estado, etapas, ultimo preflight filtrado y ultimo
check local. last_run permanece null: el panel no acredita corrida fisica.
GET /api/evidence lista hasta 100 informes farm_preflight_*.json permitidos.
GET /api/evidence/{id} sirve solo identificador, decision, synthetic y
veredictos/counters agregados. Descarta texto libre, secretos, rutas arbitrarias,
symlinks y archivos de mas de 1 MB. No es un visor general de runs/.
POST /api/actions/verify ejecuta el fixture sintetico con SQLite en memoria.
POST /api/actions/stop cancela cooperativamente y conserva el estado final.
Acciones reales, pausa y Vision devuelven 403. No hay boton que las active.
El servidor exige host loopback, origen coincidente y cabecera X-Lab-Action
para acciones. No debe publicarse mediante tuneles o reverse proxies.

El frontend refleja estados en tarjetas y permite seleccionar evidencia.
La UI se comprobo con TestClient y Chromium headless en loopback, con
almacenamiento temporal y fixture sintetico (no datos de dispositivos).l
Capturas reales del navegador, autorizadas para esta entrega:

![Vacio](ui_captures/empty.png)
![En curso](ui_captures/running.png)
![Completado](ui_captures/completed.png)
![Cancelado](ui_captures/cancelled.png)
![Movil](ui_captures/mobile.png)

E-1/E-2: iniciar y detener verificacion sintetica, estado visible.
E-3/E-4: evidencia filtrada y acciones autorizadas, sin ejecucion real.
E-5/E-6: instrucciones, capturas y pruebas del backend incluidas.
E-7/E-8: flujo CLI existente conservado, panel sobre el preflight existente.
La integracion de corridas reales, pausa y cierre global del laboratorio siguen
pendientes de sus autorizaciones y validaciones fisicas.

## Acciones disponibles

Iniciar, pausar, detener y consultar la etapa activa.

## Estado observable

Mostrar etapa, progreso y estado en curso, completado o abortado con una razon legible.

## Evidencia accesible

Por corrida, mostrar los logs, el JSON de resultados y los hashes de invariantes.

## Autorizaciones vigentes

Validar cada accion con el alcance y la autorizacion de la etapa.

## Criterios de aceptacion

E-1. **Interfaz operable.** Existe una UI que permite al operador iniciar, pausar, detener y observar el estado de las etapas del laboratorio.

E-2. **Estado observable.** La UI muestra, en tiempo real o por refresco, el estado de cada etapa: en curso, completada, abortada, con reasons humanos.

E-3. **Evidencia accesible.** La UI permite navegar a la evidencia de cada corrida: logs, JSON de resultados, hashes de invariantes.

E-4. **Acciones seguras.** La UI no permite ejecutar acciones que el agente no tenga autorizadas. Cada accion se valida contra las autorizaciones vigentes.

E-5. **Documentacion.** Existe un documento `docs/LAB_UI.md` que describe la UI, las acciones disponibles, las autorizaciones vigentes y como interpretar los estados.

E-6. **Suite en verde.** La suite cubre la UI y las acciones expuestas.

E-7. **Sin regresiones.** El flujo sin UI sigue intacto. La UI es un envoltorio del flujo, no una reimplementacion.

E-8. **Encaje con el objetivo final.** La UI sirve al objetivo declarado del laboratorio controlado con flujos validados sobre dispositivos fisicos, red residencial, integracion con modelo de vision y escalado por etapas.

## Arranque de Windows

La tarea GranjitaAutomateTiktok ejecuta scripts/start_granjita.ps1 al
iniciar sesion en la cuenta del operador. Arranca Panda si falta y su
ejecutable esta en la ruta de instalacion de Windows. El panel escucha
solo en http://127.0.0.1:8765. El acceso directo ejecuta el mismo script
con -OpenPanel y espera a que el panel responda antes de abrirlo.

El proceso del panel intenta recuperar en segundo plano los destinos ADB
TCP configurados. Hace hasta seis comprobaciones, separadas por diez
segundos si quedan rutas o servidores pendientes. Los resultados agregados
se guardan en runs/granjita_startup.log. Los equipos USB requieren que
Android y el servidor ADB los detecten. El arranque no inicia ciclos.

## Monitor de placas

La tarea GranjitaAutomateTiktok activa el monitor. El arranque manual
con ui.lab_api conserva el modo sintetico. El monitor consulta Panda y ADB
al arrancar y cada 60 segundos, o antes cuando vence un reintento. La interfaz
consulta el resultado cada 3 segundos sin repetir el escaneo de hardware.

Los tres estados son independientes. Una placa asociada puede responder por
ADB y fallar la prueba de internet. Una placa conocida ausente se conserva
en el inventario local. Si no puede verificarse el inventario, la vista marca
los estados como desconocidos hasta el siguiente escaneo.

Se prueban hasta cuatro placas en paralelo. La prueba desde Android usa HTTPS
a ipv4.icanhazip.com (curl con 5 s de limite), o ping si no existe curl. Dos
fallos consecutivos con identidad ADB verificada marcan Sin internet. El ping
confirma conectividad basica; HTTPS lento se marca a partir de 2,5 segundos
de comprobacion total. Una prueba fallida no acredita una caida universal.

AGX_RECONNECT_ATTEMPTS acepta 3 a 5, con 5 por defecto. Las esperas posteriores
a cada intento son 10, 30, 60, 120 y 300 segundos. La ultima espera permite
confirmar el resultado sin enviar otra reconexion. Un fallo persistente requiere
un reintento manual o una recuperacion observada. Solo se envia adb connect a
un destino TCP previamente configurado y con un servidor ADB inequivoco.
Para una placa con ADB operativo y sin internet se repite la comprobacion
de red; no se modifica el Wi-Fi, el proxy ni otros ajustes del telefono.

El monitor usa el mismo bloqueo de granja que D0+/D/E. Si una corrida tiene
el bloqueo, el monitor espera su siguiente turno. No abre aplicaciones en
los telefonos, no envia gestos ni consulta Vision. El historial privado guarda
hasta 20 intentos por placa con fecha, motivo, duracion y verificacion posterior.

Ver detalle incluye recuperacion guiada USB/OTG. Si la direccion anterior
corresponde a otro equipo, el monitor evita volver a solicitar esa conexion.
Cuando ADB confirma la placa por USB, el operador habilita el puerto en Panda
solo para esa placa y escanea su IP actual. Reintentar ahora verifica la
asociacion posterior por identidad fisica, aunque cambie el mosaico.

## Navegacion del portal

Resumen separa el inventario en vivo de la ultima corrida registrada.
Dispositivos conserva filtros, detalle y recuperacion. Red y proxies
muestra el alcance de las comprobaciones. Configuracion indica donde
se gestionan los ajustes y el limite de recuperacion. Auditoria reune
telemetria, comprobacion sintetica de politica y evidencia existente.
## Operator usability and navigation guard (2026-12-02)

The persistent telemetry section remains visible while changing tabs. Today
and seven-day shortcuts filter counters and audit events in Guatemala time.
The event table is capped at 500 rows; counters use the full selected range.
Maintenance and synthetic evidence live under Tools (not an access control).
Cancelled describes the last stored run, not current device availability.
No stop reason or actor is inferred from an old state-only report.

The owned scripts/operator_worker.py replaces the external worker entry point.
It retains the existing worker CLI but checks the selected For You / Para ti
accessibility tab before each action and after each action and scroll. Missing
or unreadable hierarchy stops that plate, without automatic back/retry. Fixed
coordinates require 1080x2280. UI variants without a selected tab need calibration
before use; no live device validation was performed for this delivery.

Private data/operator_audit.sqlite stores run, plate, observed handle if exposed,
action and outcome; comment text is recorded before typing. Input completion is
not proof of a published comment or like. Old aggregate logs cannot reconstruct
a target. No full hierarchy or screenshot is stored by the new worker. Historical cleanup uses scripts/cleanup_vision_assets.py: it removes only
images under runs/ or screenshots/ with received-response evidence and an
exact SHA-256 match, retaining metadata and a private deletion manifest.
It does not claim remote API data deletion. On 2026-12-02 it removed 93
verified images (126709785 bytes).

The proxy table currently marks per-device proxy identity as unverified: the
available monitor only provides connectivity and an operator-declared VPN flag.
The host proxy configuration is not evidence of Android's active proxy. A future
read-only Super Proxy observer should publish sanitized identity and timestamp.

Future explicit target mode: allow a bounded per-creator session with separate
configuration, budget and audit. It remains disabled; current mode stops when
the For You feed cannot be proven.

## Publication and comment ledger - 2026-12-02
The Interacciones tab now exposes the local attempt ledger. See
[INTERACTION_LEDGER.md](INTERACTION_LEDGER.md) for filters, states, storage,
legacy limitations and reproducible synthetic UI verification.



## Step traces - 2026-12-05
The Trazas tab provides live bounded JSONL audit with app/error/source filters.
The thematic keyword controls run explicitly simulated read-only QA only.
See [TRAZAS_OPERADOR.md](TRAZAS_OPERADOR.md) for evidence semantics, structured
Vision validation, private storage and synthetic test instructions.


## Auditoria con capturas

La pestana Auditoria filtra intentos de TikTok y X, abre sus capturas locales y exporta el CSV del dia. Ver [Auditoria con capturas](AUDITORIA_CAPTURAS.md).

## Rediseno del panel web

La navegacion lateral agrupa las vistas del laboratorio, operacion y
seguimiento. En pantallas pequenas se abre con Menu. Telemetria tiene su
propia vista. Trazas muestra contadores para el conjunto filtrado y se
presenta como fichas en movil. Herramientas incluye Auditoria real para el
historial y exportacion. Ayuda esta disponible en la barra superior.

## Centro de operacion

Resumen presenta primero el inventario reciente y la proporcion conectada.
Trabajo de hoy separa TikTok y X: intentos por accion, placas con actividad,
fallos y scrolls registrados. Los estados de tanda vienen del servidor
activo. La barra TikTok aparece cuando existe un total acreditado de placas.

La grafica agrega intentos desde el libro de interacciones, con periodos de
7 y 14 dias en Guatemala y tabla diaria accesible. Un intento no acredita
publicacion. La simulacion queda fuera de los totales. Los scrolls se cuentan
desde el archivo de trazas del dia si se puede leer completo. El bloque
desplegable inferior muestra la corrida historica por separado.

## Diagnostico y observacion de red

Desde cada operador, Diagnostico de red lleva a Red y proxies. Comprobar
conexion consulta el ultimo inventario del monitor. El panel distingue
HTTPS, solo ping, sin internet, sin ADB y sin comprobar. Tras 150 segundos
sin una lectura valida, los contadores quedan sin determinar. La validacion
de configuracion del servidor y la salida por proxy de Android son datos
distintos. Para revisar el proxy, confirma los parametros con tu proveedor
en la configuracion privada existente y verifica la salida en el dispositivo.

Iniciar observacion consulta el monitor cada 10 segundos durante un maximo
de 15 minutos. Cada lectura nueva se cuenta una vez. Solo se registra una
perdida o recuperacion al observar una transicion entre una prueba positiva
y un fallo explicito en la misma placa. Mantener abierta la pestana. El
historial de esa observacion queda visible al detenerla, hasta recargar o
iniciar otra. La observacion usa el monitor existente y no abre apps,
envia comandos ADB, cambia proxies ni verifica reproducciones de video.

La prueba reproducible usa fixtures y reloj simulado:

```powershell
./.venv/Scripts/python.exe scripts/run_tests.py -p test_network_observation.py -q
./.venv/Scripts/python.exe scripts/verify_audit_ui.py
```

## Limites de ejecucion y placas desconectadas

El panel TikTok conserva `scripts/operator_worker.py` y envia `--serial`
o `--limite`, seguidos de `--videos`. X conserva `calentador_x.py`.
Los tres ejecutables usan el control compartido `verificar_limites_diarios`.
Por defecto el tope es de 20 intentos de like y 5 de comentario por dispositivo
y red, por dia de Guatemala. `OPERATOR_DAILY_LIKES` y
`OPERATOR_DAILY_COMMENTS` se configuran en el entorno del proceso.

Se omite la placa al llegar a cualquiera de los topes. La telemetria sirve
de referencia y el registro de intentos se revisa bajo bloqueo SQLite antes
de cada nueva entrada. Se cuentan intentos iniciados aunque fallen o queden
sin confirmar. Las simulaciones no consumen cupo. Un problema de lectura
detiene la placa afectada. El operador ve `LIMITE_DIARIO` en consola o en
la telemetria de X, segun corresponda.

El inventario reciente permite rechazar una prueba dirigida si confirma
que la placa esta desconectada. Al arrancar, cada ejecutable vuelve a enumerar
`adb devices` y solo usa dispositivos disponibles. El monitor conserva la
indicacion de desconexion en Dispositivos.

La auditoria y evidencia siguen en `logs/interacciones_auditoria.jsonl` y
en el historial de `GET /api/interacciones`. No hay un archivo alterno con
filas duplicadas. Para verificar el ejecutable y los argumentos desde la
raiz operativa, ejecutar:

```powershell
./.venv/Scripts/python.exe scripts/run_tests.py -p test_operator_limits.py -q
```

La prueba captura el comando del backend sin iniciar procesos ni tocar
dispositivos. Los limites y las omisiones se prueban con datos temporales.

## Account phone observations (2026-12-16)

The saved device panel includes Leer telefono de la cuenta. Open TikTok
or X first. This explicit action navigates read-only settings and returns to
reconfirm the same own profile. Password/code prompts stay pending. Saved fleet
reports show phone evidence and dates per account; PDF and Excel use the same
snapshot. Generating or refreshing reports does not contact devices.
