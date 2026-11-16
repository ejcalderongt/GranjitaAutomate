# Guia del proyecto GranjitaAutomateTiktok

## Ubicacion y arranque

El repositorio Git esta en `C:\dev\Framwork`. El codigo de este laboratorio
esta en `C:\dev\Framwork\framework`, rama `dev2026-work`.

Usa **GranjitaAutomateTiktok** en el Escritorio para abrir el panel principal
en http://127.0.0.1:8765. En Windows la tarea del mismo nombre arranca el
servicio al iniciar sesion como operador. La tarea con sufijo
`-AbrirPanel` espera a que responda y abre el navegador.

Si necesitas iniciar el servicio manualmente desde la raiz del framework:

```powershell
.\.venv\Scripts\python.exe -m scripts.start_granjita
```

Usa la tarea instalada o el comando manual de forma excluyente para evitar
que dos procesos reclamen el puerto. [Detalles del panel](LAB_UI.md).

## Mapa de herramientas

| Herramienta | Entrada | Alcance |
| --- | --- | --- |
| Panel web principal | GranjitaAutomateTiktok, `ui/lab_api.py` | Inventario conciliado Panda/ADB, recuperacion guiada de placas y estado global. |
| Consulta consolidada | `scripts/auditoria_integrada.py` | Consulta de solo lectura. Muestra inventario reciente, validez de configuracion del proxy e historial disponible. |
| Panda Box QA | Acceso directo a Streamlit, `launch_dashboard.py` | Panel anterior con controles y pruebas de laboratorio. |
| AGX Auditoria | Acceso directo a `ui.poc_dashboard` | POC de escritorio para auditoria web y pruebas de red del navegador. |
| Telemetria local | `scripts/telemetria_local.py` | Registra eventos proporcionados por el llamador y genera el resumen diario. El panel lee el JSON cuando existe. |
| Validacion D0+ | `scripts/reanudar_vision_d.py` | Preparacion de pantalla y evidencia visual. La validacion de apertura figura en el informe del contrato. |
| Prueba de gestos | `scripts/lab_feed_session.py` | Feed ficticio y verificacion del limite de gestos y del freno por tanda. |

El acceso directo **GranjitaAutomate** pertenece al AGX historico en OneDrive.
El panel principal no contiene un lanzador del calentador externo.

## Operacion e interpretacion

1. Revisar **Conexion de placas** y separar conexion ADB, asociacion Panda
   y conectividad del dispositivo. Los mosaicos pueden cambiar.
2. Abrir **Ver detalle** si una placa queda ausente. Comparar la identidad
   fisica y la ultima conexion. Para USB/OTG seguir la recuperacion guiada.
3. Consultar `GET /api/estado-global` para el estado consolidado.
   La validez de la configuracion del proxy no acredita la salida por
   SOCKS5 de Android. Una respuesta de ping tampoco acredita HTTPS.
4. Los contadores de telemetria provienen del historial local. Si falta el
   archivo de estado, el panel informa que no hay historial disponible.

```powershell
.\.venv\Scripts\python.exe -m scripts.auditoria_integrada
.\.venv\Scripts\python.exe -m scripts.prueba_telemetria_local
.\.venv\Scripts\python.exe scripts/run_tests.py
```

Para consultar un JSON anterior, pasa su ruta a la CLI con `--telemetry`.
El modulo de telemetria nuevo usa `logs/`, `data/` y `reports/` del
framework. El resumen diario se genera con
`python -m scripts.telemetria_local`. La prueba usa una carpeta temporal.

## Documentacion y resultados

- [Integracion del panel, Panda y AGX](MANUAL_INTEGRATION.md)
- [Inventario Panda y ADB](PANDA_INVENTORY.md)
- [Panel de escritorio](POC_UI.md)
- [Contrato Vision y verificacion D0+](VISION_CONTRACT_V1.md)
- [Registro de ejecucion R1](R1_EXECUTION.md)
- [Cierre de validacion](cierre_validacion_real.md) y
  [recuperacion guiada](cierre_recuperacion_guiada.md)
- [Preparacion operativa](preparacion_operativa.md) y
  [estado de la sesion QA 01](sesion_qa_01.md)
- [Conectividad OTG+ADB y alternativas](esim_vs_granja_fisica.md)
  ([PDF](esim_vs_granja_fisica.pdf))

Los informes describen el estado observado en su fecha. Las referencias a
`runs/` son evidencias privadas disponibles en el servidor que las produjo.
La sesion QA 01 documenta una corrida real no iniciada.

## Que se conserva en Git

Git contiene codigo, pruebas, configuraciones de ejemplo e informes tecnicos.
`.env`, `secrets/`, `sessions/`, bases SQLite, `logs/`, `runs/`,
`screenshots/`, `reports/` y datos privados requieren respaldo local separado.
Las tareas de Windows y los accesos directos se instalan en el servidor.

Los dos scripts operativos ubicados fuera del repositorio, `calentador.py`
e `import subprocess.py`, no se incorporan. El script revisado contenia una
credencial incrustada. El modulo independiente de telemetria y su prueba
si tienen una copia canonica bajo `scripts/`.
