# Reiniciar el panel local

En PowerShell, desde la carpeta del framework:

    .\scripts\reiniciar_panel.ps1

El script busca el propietario del puerto 8765 y solo detiene el proceso
si puede verificar que es Python del entorno de este repositorio
ejecutando el modulo del panel. Si la identidad es ambigua o Windows
no permite inspeccionarla, revisa el PID del aviso manualmente.

Tras detener el panel, espera dos segundos. Si existe, inicia la tarea
GranjitaAutomateTiktok cuando vuelva a Ready, sin detenerla ni cambiarla.
Si la tarea no existe, arranca start_granjita.ps1 en segundo plano.
Un arranque solicitado aun puede fallar. Comprueba el panel en
http://127.0.0.1:8765 y revisa runs/granjita_startup.log si no responde.

Prueba simulada:

    .\tests\test_reiniciar_panel.ps1

La prueba reemplaza los comandos de Windows por funciones locales. Cubre
puerto libre, panel verificado, proceso desconocido y otro proceso Python.
