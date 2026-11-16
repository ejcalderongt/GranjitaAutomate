# Preparacion de operacion y tablero de referencia

Lectura de Panda y ADB el 2026-11-16 11:33:16 (Guatemala). Duracion: 1.344 s.

## Fase 0. Alcance y autorizacion

Autochequeo: 30 placas con aprobacion historica y serial fisico reconfirmado. El minimo de 25 se cumple. Falta una autorizacion explicita registrada para una sesion concreta.

| Placa | Mosaico actual | Elegible | Evidencia previa |
| --- | --- | --- | --- |
| p01 | 07 | Si | PASS |
| p02 | 06 | Si | PASS |
| p03 | 22 | Si | PASS |
| p04 | 02 | Si | PASS |
| p05 | 03 | Si | PASS |
| p06 | 04 | Si | PASS |
| p07 | 05 | Si | PASS |
| p08 | 09 | Si | PASS |
| p09 | 10 | Si | PASS |
| p10 | 11 | Si | PASS |
| p11 | 12 | Si | PASS |
| p12 | 13 | Si | PASS |
| p13 | 14 | Si | PASS |
| p14 | 15 | Si | PASS |
| p15 | 16 | Si | PASS |
| p16 | 23 | Si | PASS |
| p17 | 24 | Si | PASS |
| p18 | 25 | Si | PASS |
| p19 | 26 | Si | PASS |
| p20 | 27 | Si | PASS |
| p21 | 28 | Si | PASS |
| p22 | 29 | Si | PASS |
| p23 | 31 | Si | PASS |
| p24 | 32 | Si | PASS |
| p25 | 33 | No | NO_DISPONIBLE |
| p26 | - | No | NO_DISPONIBLE |
| p27 | 37 | Si | PASS |
| p28 | 38 | Si | PASS |
| p29 | 39 | Si | PASS |
| p30 | 41 | Si | PASS |
| p31 | 42 | No | NO_VERIFICABLE_PERSISTENTE |
| p32 | 48 | No | NO_VERIFICABLE |
| p33 | 49 | Si | PASS |
| p34 | 56 | Si | PASS |

## Fases 1 y 2. Tablero de referencia

| Indicador | D historico | Nueva sesion real |
| --- | ---: | --- |
| Placas aprobadas sobre inventario | 30/34 | Sin datos |
| Consultas Vision con uso confirmado | 121 | 0 |
| Coste Vision estimado | USD 0.73857570 | USD 0 |
| Swipes y likes | 0 swipes durante la evaluacion | 0 swipes y 0 likes |
| Freno, duracion, reconexiones y caidas de la sesion | - | Sin datos |

El 30/34 es el resultado de revision del inventario. Una tasa por sesion requiere contar cada placa evaluada una sola vez y separar causas de exclusiones de inventario y frenos de pantalla.

Para una prueba de QA, seleccionar al azar cinco placas elegibles, registrar la seleccion y ejecutar en secuencia. Medir aprobacion Vision, frenos por causa, tiempo, coste, reconexiones y caidas. Los resultados del tablero se interpretan como fiabilidad del flujo.

## Fases 3 y 4. Ajustes y escalado

Sin primera sesion, no existe una linea base comparable para ajustar ni escalar. Estado operativo del calentamiento: NO demostrado. No se aplicaron cambios de codigo o configuracion.

## Deuda tecnica

- GitHub devolvio HTTP 403 en la ultima comprobacion registrada.
- p26 (mosaico historico 36) sigue ausente. p25, p31 y p32 responden por identidad fisica y requieren aprobacion visual para entrar en el alcance.
- HTTPS desde Android sigue sin acreditar en la muestra anterior.

[Lectura en vivo](../runs/preparacion_operativa.json) | [Cierre de D](../runs/vision_contract_v1_20261111T003701080Z/D_cierre_report.md)
