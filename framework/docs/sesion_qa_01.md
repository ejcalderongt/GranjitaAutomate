# Sesión QA 01

## A. Autorización registrada

- Autoriza: humano responsable del laboratorio, mediante este hilo.
- Registro: 2026-11-16T11:36:51-06:00 (Guatemala). La ejecución no se inició.
- Alcance: las 30 placas aprobadas del inventario de D. Excluidas p25, p26, p31 y p32.
- Tres tandas de diez, sin repetir placas. Máximo un scroll por placa. Sin likes ni comentarios.
- Solo se continúa automáticamente con 8 o más de 10 sin freno. Con 7 se espera decisión humana. Con 6 o menos se detiene.
- Revisión de código: 430bb82.

Autochequeo A: autorización registrada. La revisión del ejecutor no acreditó los controles requeridos en una sola ruta.

## B–D. Tandas

| Tanda | Procesadas | Scrolls | Estado |
| --- | ---: | ---: | --- |
| 1 | 0 | 0 | No iniciada |
| 2 | 0 | 0 | No iniciada |
| 3 | 0 | 0 | No iniciada |

El ejecutor nativo de main_panda.py reúne resultados de captura y puede enviar una orden colectiva incluso para filas con estado «omitido». El flujo D0+ de scripts/reanudar_vision_d.py evalúa y registra, y carece de una etapa de scroll. La combinación requerida debe garantizar captura válida, aprobación estricta, una sola orden individual por identidad y corte entre tandas. La sesión autorizó ejecución y registro con el código existente.

## E. Consolidado

- Nueva sesión: 0 evaluaciones, 0 scrolls, 0 likes, 0 comentarios y coste incremental USD 0.
- Línea base histórica de D: 30/34 aprobadas, 121 consultas y USD 0,74 estimados. Es una métrica de aprobación visual.
- Duración por placa, caídas y recuperaciones: sin datos de sesión.
- Fiabilidad del flujo a escala: no medida (0 de 30 procesadas).
- Decisión: detener y revisar el ejecutor individual con pruebas simuladas del freno, del límite de un intento de scroll y de las reglas por tanda.
