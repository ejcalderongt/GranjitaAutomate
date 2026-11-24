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
