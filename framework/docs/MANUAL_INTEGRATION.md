# Integracion manual del laboratorio

## Entrada principal

Usar GranjitaAutomateTiktok en el Escritorio para abrir el panel local.
Panda Box QA abre Streamlit. AGX Auditoria abre la POC de escritorio.
GranjitaAutomate apunta al AGX historico en OneDrive. Conservar esos accesos
para sus funciones actuales.

## Consulta consolidada

Desde C:\dev\Framwork\framework:

    .\.venv\Scripts\python.exe -m scripts.auditoria_integrada

- Panda: lee /api/device-health en loopback. Rechaza una observacion vencida
  o con error. Usa el inventario que ya concilió Panda con la identidad fisica.
- Proxy: reutiliza la validacion de configuracion de ProxyManager. La salida
  muestra un estado y no incluye credenciales, direcciones ni contrasenas.
- Telemetria: lee el JSON local y agrega los estados. Los conteos son
  historicos y no sustituyen la observacion de Panda. Use --telemetry para
  indicar otra ruta.

## Verificaciones manuales

1. Abrir el panel y comprobar el mosaico y la ultima conexion.
2. Abrir AGX Auditoria y ejecutar su comprobacion de red por separado.
   Su prueba corresponde al navegador de auditoria. Para verificar una
   placa Android, abrir un comprobador HTTPS desde esa placa y comparar la
   salida observada con la esperada. El ping solo acredita alcance basico.
3. Comparar los indicadores con la fecha de cada lectura. Evitar usar un
   mosaico dinamico o una IP historica como identidad fisica.
4. Generar el resumen diario local con py telemetria_local.py desde la
   carpeta Documents si existen eventos registrados.

La arquitectura conserva tres fuentes: Panda para presencia, AGX para
configuracion y pruebas de red, y el JSON para historial. El reporte no
modifica proxy ni Android. Una prueba de navegador del host no acredita
el proxy de otra aplicacion en una placa. No hay acople al calentador.

## Estado global en la web

El panel local consulta GET /api/estado-global en Conexión de placas.
Muestra el inventario, la validación de la configuración del proxy y el
historial disponible. Los errores son estados históricos por placa. El JSON
contiene contadores diarios de scrolls y frenos. Para cargar cambios de
backend, reiniciar el servicio del panel y abrir GranjitaAutomateTiktok.
