# Trazas por paso - 2026-12-05

## Alcance integrado

Auditoria para TikTok y X, sin cambiar probabilidades de interaccion ni agregar
esperas o gestos para aparentar uso humano. No se acredita trafico organico,
adiestramiento de algoritmos ni publicaciones reales.

El panel operativo es `C:/dev/Framwork/framework/ui`. TikTok se ejecuta desde
`scripts/operator_worker.py`, no desde el calentador antiguo de Documentos.
Se instrumentan ambos, conservando el historial SQLite existente. X conserva
su ejecutable, telemetria y logs independientes. El modulo compartido escribe
solo trazas; no puede lanzar acciones sociales.

## Consultar

Abrir `http://127.0.0.1:8765/#trazas`. Actualizacion cada cinco segundos mientras
la pestana esta visible. Filtros combinables: errores, TikTok/X, simulados/reales.
`GET /api/trazas?app=x&solo_errores=true&simulado=true` devuelve hasta 100
coincidencias recientes. La lectura esta limitada a siete archivos y 4 MiB;
el panel informa cuando ese limite aplica. No es un archivo historico completo.

Archivos privados: `Documents/logs/trazas_YYYY-MM-DD.jsonl`, fecha y timestamp
con zona America/Guatemala (UTC-06:00). Campos: timestamp, serial, app, accion,
resultado, detalle, tiempo_ms, evidencia, simulado, run_id y event_id. Un bloqueo
de archivo serializa escritores entre hilos y procesos. Cada linea es ASCII JSON.
No versionar trazas ni respaldos privados. El serial es un identificador privado.

`exito` significa que el paso observado retorno sin error; `evidencia=comando`
acredita entrada ejecutada, no su efecto. `sin_confirmar` no acredita publicacion.
Los errores guardan su tipo, nunca el mensaje crudo con posibles credenciales.
Un fallo de escritura de auditoria se propaga: no se repite una accion social
para intentar reconstruir evidencia perdida.

Vision pide es_feed, es_perfil_objetivo, hay_bloqueo y confianza. Solo acepta el
esquema exacto, booleanos reales y confianza finita entre 0 y 1. Feed normal sin
bloqueo, sin perfil y confianza al menos 0.85 permite continuar el guard existente.
No hay identidad objetivo configurada: false en es_perfil_objetivo no verifica
un perfil concreto. La confianza es declarada por el modelo, no precision medida.
Una respuesta de contexto valida se conserva textualmente con su SHA-256.
Una respuesta invalida deja solo hash y motivo de rechazo. No se guardan imagenes,
cabeceras, claves ni respuestas completas HTTP en estas trazas nuevas.

## Ensayo tematico

TikTok: Operador TikTok, desplegar Campana: ensayo tematico de solo lectura.
X: Operador X, modo Campana. Escribir Palabra clave de interes y pulsar el boton
Simular busqueda y consumo. Esto registra ocho pasos de ensayo para dos ciclos:
apertura, busqueda, pestana, primer resultado, espera y scroll. La espera de 15 s
se representa como simulacion, no se duerme ni se inventa tiempo transcurrido.
No usa ADB, Vision, red, likes, comentarios o retweets. No guarda la palabra
clave; conserva una huella parcial. El boton de ensayo es independiente del
lanzamiento existente. `POST /api/actions/consumo-qa` no acepta modo real.

La busqueda real por lupa/Videos/Ultimas y la verificacion de la primera
publicacion quedan pendientes de mapeo y validacion especifica por version de
app. No se presenta el ensayo como navegacion real terminada.

## Pruebas sin placas

Desde la carpeta de trabajo local:

```powershell
./.venv/Scripts/python.exe scripts/run_tests.py -p test_step_traces.py -v
./.venv/Scripts/python.exe panel-operador/verify_traces_ui.py
```

La prueba de navegador abre Edge headless contra un servidor temporal con
diez trazas (cinco exitos y cinco fallos), comprueba todos los filtros y los dos
ensayos tematicos. Bloquea destinos externos. Captura solo fixtures sinteticos.

Para generar diez trazas marcadas SIMULADO en el panel instalado:

```powershell
./.venv/Scripts/python.exe panel-operador/simular_trazas.py
```

Para escribir fuera de los logs operativos, agregar `--directorio <carpeta>`.
Cada ejecucion agrega diez eventos con un run_id nuevo. No borra historia.
`OPERATOR_TRACE_DIR` permite aislar trazas en tests y despliegues.

## Instalacion y limitaciones

Los archivos web actualizados conservan el historial de interacciones anterior.
No se reemplaza la base SQLite ni la telemetria TikTok/X. Copias previas de esta
instalacion: `C:/dev/Framwork/framework/runs/traces-install-before/`.
No restaurar todo ese directorio sobre trabajo posterior sin revisar diferencias.

El codigo de reproduccion esta en `panel-operador/`: operator_traces.py,
consumo_qa.py, operator_worker.py, calentador_legacy_traced.py, calentador_x.py,
simular_trazas.py y verify_traces_ui.py. La version legacy corresponde al
calentador de Documentos; no reemplaza el worker activo del panel.

No se ha ejecutado Vision real ni ninguna accion en las placas para esta entrega.
No hay confirmacion visual independiente de likes o comentarios publicados.
