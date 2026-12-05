# Auditoria de interacciones con capturas

Abre Herramientas > Auditoria real. Filtra por origen, red, accion o fecha.
Ver prueba abre la evidencia previa o posterior y permite descargar el PNG.
Ver detalle muestra el contexto observado y si Vision participo en la lectura.
Exportar a CSV descarga los intentos de origen real del dia de Guatemala. Al
elegir Simulaciones, el CSV trae solo ese origen. El reporte incluye enlaces
locales y nombres de archivo. Los enlaces requieren el panel local. Para
compartir evidencia fuera del panel, adjunta los PNG descargados tras revisarlos.
El endpoint acepta fecha `dia` y filtro `simulado`.

La captura previa permite revisar que publicacion estaba visible. El modelo
devuelve autor y una descripcion del texto visible, incluidos subtitulos.
Una imagen no contiene audio. El campo de contenido objetivo queda en null
porque la auditoria no recibe un objetivo de referencia. El JSONL conserva
los campos normalizados en `vision`. La publicidad historica sigue visible.
Esa lectura se anota como contexto observado. El estado
`input_finished_unconfirmed` registra una orden de entrada completada. Para
afirmar que hubo una publicacion o reaccion hace falta evidencia independiente.
Los registros anteriores sin captura siguen disponibles.

TikTok usa `scripts/operator_worker.py` desde el panel. Los dos ejecutables de
Documentos usan la misma auditoria. Las capturas previas se envian a Vision
cuando hay una clave configurada. El fallo de esa consulta deja el contexto
disponible sin guardar la respuesta HTTP. El modelo puede configurarse con
`AUDIT_VISION_MODEL`. El flujo de simulacion no consulta Vision.

El historial consultable usa `data/operator_audit.sqlite`. El JSONL de auditoria
se escribe en `Documents/logs/interacciones_auditoria.jsonl` y los PNG en
`Documents/logs/capturas/AAAA-MM-DD/`. Los nombres usan una referencia derivada
de la placa. El panel sirve solo capturas de intentos registrados por su ID. Las
capturas y el journal contienen datos privados y quedan fuera del repositorio.

Desde `C:/dev/Framwork/framework`:

```powershell
./.venv/Scripts/python.exe scripts/run_tests.py -p 'test_interaction*.py' -q
./.venv/Scripts/python.exe scripts/verify_audit_ui.py
```

El verificador crea tres intentos en el JSONL temporal con PNG sinteticos,
comprueba los filtros, ambas fases del visor, la descarga de los PNG y el CSV,
y verifica el formulario X sin lanzar una tanda. Recorre las diez vistas del
panel y deja capturas sinteticas en `runs/`.
