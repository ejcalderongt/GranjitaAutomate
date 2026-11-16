# Conectividad OTG+ADB en la granja de placas: estado, límites y por qué la eSIM no aplica hoy
Evaluación de estabilidad, panel de estado y reconexión automática del laboratorio

13 de noviembre de 2026

## 1. Resumen ejecutivo
La operación actual usa la salida del host por OTG+ADB, sin SIM física instalada según la configuración informada. Android reportó módem y telefonía en las 32 placas verificadas. Las dos variantes detectadas carecen de soporte eSIM nativo. Dos placas quedaron sin verificar. Para usar eSIM nativa haría falta hardware compatible con eUICC.

La prioridad es acreditar HTTPS desde Android, validar la recuperación tras un reinicio y una pérdida de internet controlada, y completar el respaldo en GitHub. El panel y la reconexión automática ya están instalados. La fase E sigue pendiente.

<!-- pagebreak -->

## 2. Qué es la conectividad OTG+ADB
Según la configuración del laboratorio, Android usa la salida del host por OTG+ADB. ADB es el canal de administración de Android y su disponibilidad por sí sola no acredita acceso a internet. La salida depende del enlace OTG, el host, su red, el proxy o DNS configurados y la capacidad de la aplicación para conectarse. La identidad de red visible depende del host o proxy.

```text
[Host/Proxy] --> [ADB/OTG] --> [Placa Android] --> [App]
```

## 3. Qué hemos logrado
- La lectura del panel mostró 32 placas conectadas por ADB y 2 ausentes en recuperación. La vista tiene filtros y se actualiza cada 3 s.
- El panel muestra por separado conexión ADB, internet y asociación con Panda.
- El monitor corre al arrancar y cada 60 s. Aplica hasta cinco intentos con esperas de 10, 30, 60, 120 y 300 s. La última espera confirma el fallo persistente. El límite, de 3 a 5, se ajusta con AGX_RECONNECT_ATTEMPTS. Hay reintento manual.
- La sonda desde Android usa HTTPS a ipv4.icanhazip.com con límite de 5 s. Si falta curl, usa ping de 3 s. Comprueba hasta cuatro placas en paralelo y marca HTTPS lento desde 2,5 s de comprobación total.
- El bloqueo compartido con D0+/D/E aplaza el monitor durante una corrida. El panel conserva hasta 20 intentos por placa y señala fallos persistentes.
- Pasaron 571 pruebas y 38 subpruebas. Commit local del monitor a736bc6.

## 4. Límites y pendientes
- 32 placas respondieron al ping. La salida HTTPS desde Android quedó sin acreditar y es necesaria para validar el acceso de TikTok.
- Falta medir el tiempo de recuperación tras un reinicio completo con esta versión, probar una pérdida controlada de internet con ADB activo y observar en el panel el regreso de una placa físicamente desconectada.
- Falta medir la CPU con el panel y el monitor activos en reposo.
- GitHub rechazó el push con HTTP 403. La trazabilidad remota sigue pendiente y E continúa bloqueada.
- El panel indica síntomas observados. El informe no acredita la causa raíz de las dos ausencias y dos placas no verificables de la tanda de evaluación.

<!-- pagebreak -->

## 5. Por qué la eSIM no aplica hoy
La lectura por ADB fue de solo lectura y se cruzó con la identidad física registrada en Panda. Android reportó versión de módem y funciones de telefonía en las 32 placas que respondieron. Ninguna anunció soporte eUICC, el componente que almacena los perfiles eSIM. Samsung no incluye estas variantes en su lista de compatibilidad.

| Variante detectada | Placas | Resultado |
| --- | --- | --- |
| Galaxy S10 (SM-G973F) | 18 | Módem reportado. Sin eSIM nativa. |
| Galaxy S10+ (SM-G9750) | 14 | Módem reportado. Sin eSIM nativa. |
| Placas sin respuesta | 2 | Compatibilidad pendiente de verificar. |

La lectura de Android no acredita que el módem pueda registrarse en una red móvil. La disponibilidad de bandeja, lector y antena, y la conexión de datos con una SIM física siguen sin probarse.

Los perfiles de operador gestionan la suscripción celular. Los fallos de ADB, OTG, Wi-Fi, proxy, DNS y host se diagnostican en sus respectivas capas. Un cambio a eSIM añadiría gestión de perfiles y operador. En un despliegue IoT compatible con SGP.32, también puede intervenir el eIM, encargado de gestionar perfiles a distancia.

## 6. Cuándo tendría sentido cambiar de hardware
- Si las placas deben operar fuera de la red del host y no pueden usar OTG+ADB.
- Si se necesita salida independiente por dispositivo para tolerar una caída del host.
- Si hay cambios recurrentes de operador por cobertura, región o coste.

En esos casos, un piloto de 1 o 2 dispositivos con módem y eSIM permitiría medir disponibilidad y tiempo de recuperación con el mismo método del laboratorio.

## 7. Riesgos de OTG+ADB y controles
| Riesgo | Control |
| --- | --- |
| Confundir caída de ADB con falta de internet | Verificar identidad por ADB y mostrar ambos estados por separado. |
| Falso positivo de falta de internet | Exigir dos fallos consecutivos y distinguir HTTPS de ping. |
| Reintentos sin límite | Aplicar hasta cinco intentos, esperas crecientes, fallo persistente y reintento manual. |
| Saturación de ADB o interferencia con corridas | Usar cuatro sondas en paralelo y el bloqueo compartido. |
| Mostrar datos antiguos como vigentes | Marcar estado desconocido si falla el inventario y avisar si el panel no responde. |
| HTTPS sin acreditar | Probar desde Android con curl y usar un destino alternativo si el primero está filtrado. |

<!-- pagebreak -->

## 8. Alternativas de conectividad
| Alternativa | Qué aporta y cómo validarla |
| --- | --- |
| Mantener OTG+ADB y la salida del host | Es la opción de menor cambio. Acreditar HTTPS desde cinco placas y medir recuperación tras reiniciar Windows y Panda. |
| Añadir respaldo de internet al host | Un segundo enlace fijo o un router 4G/5G puede recuperar la salida compartida si cae el proveedor principal. Probar la conmutación y confirmar HTTPS desde Android. El host y OTG siguen siendo puntos comunes. |
| Probar una SIM física en una placa existente | Puede dar una salida independiente si la placa conserva lector, bandeja y antena funcionales. Revisar esos componentes, comprobar compatibilidad con el operador y validar registro y HTTPS con una SIM de prueba. ADB se conserva para administración. |
| Migrar a hardware con eSIM nativa | Considerarlo si se necesita conectividad celular independiente y gestión remota de perfiles. Confirmar el modelo exacto y el operador antes de pilotar uno o dos equipos. |

<!-- pagebreak -->

## 9. Recomendación final
1. Mantener la salida actual por el host. Si se necesita respaldo para toda la granja, probar primero un segundo enlace de internet para el host.
2. Acreditar HTTPS en una muestra de cinco placas. Medir el reinicio completo, probar pérdida de internet y desconexión física controladas, y medir CPU en reposo.
3. Resolver el HTTP 403 revisando el alcance y vigencia del token, y los permisos de repositorio y rama.
4. Reconfirmar la identidad física de las 30 placas aprobadas.
5. Mantener E pendiente hasta completar los requisitos y registrar una autorización explícita con límite de un swipe por placa.
6. Si se necesita conexión móvil independiente por placa, probar primero una SIM física en una unidad con los componentes necesarios. Reevaluar eSIM si hay una razón medible para migrar de hardware.

## Conclusión
Las placas actuales dependen de OTG+ADB para su conectividad. El siguiente paso es acreditar HTTPS desde Android, validar la recuperación automática y completar la trazabilidad remota antes de autorizar la corrida real.

## Fuentes
- Samsung Latinoamérica, eSIM de Galaxy y operadores de red compatibles.
- Inventario Panda y lectura ADB del laboratorio. Verificación de 32 identidades, variantes y funciones de telefonía.
- GSMA, SGP.32 v1.2. Referencia técnica de aprovisionamiento eSIM para hardware IoT compatible.
- TikTok Newsroom, How TikTok counters deceptive behaviour. Contexto de políticas de plataforma.
- Informe operativo del laboratorio. Panel, reconexión, pruebas y criterios de aceptación.

<!-- pagebreak -->

## 10. Trabajo realizado con el proxy y OpenAI

### Proxy: por dónde sale una petición
El proxy es un intermediario de red. En una prueba HTTPS por SOCKS5, el cliente abre una conexión con el proxy y le pide alcanzar el sitio de prueba. El sitio ve la IP pública de salida del proxy. HTTPS protege el intercambio entre el cliente y el destino.

Ejemplo: el diagnóstico solicita una página que devuelve la IP pública. Si llega una respuesta HTTPS 200 a través del proxy, queda acreditada esa ruta para ese cliente y esa petición. Por separado, la revisión de 32 placas desde Android confirmó respuestas por ping. Sigue pendiente acreditar HTTPS desde las placas y verificar qué ruta usa cada aplicación.

### OpenAI: cómo una captura se convierte en evidencia
Panda captura la pantalla de una placa y el orquestador envía la imagen a Vision con un formato de respuesta definido. Se piden campos separados para captcha, bloqueo y sesión cerrada, junto con la confianza que estima el modelo. El sistema contrasta la respuesta con la evidencia disponible antes de aprobar o frenar. Una respuesta incompleta deja la placa pendiente.

Ejemplo: en p31, Vision describió un feed, pero la captura era completamente negra. La comprobación de pantalla rechazó esa placa y el registro conservó la imagen, la respuesta y el motivo para revisión. El proxy interviene en la ruta de red del cliente que lo tiene configurado. La consulta a OpenAI es una petición independiente del orquestador.

### Qué objetivos quedaron acreditados
La tanda de revisión terminó con 30 de 34 placas aprobadas. El registro acumuló 121 consultas con uso confirmado y un coste estimado de USD 0,74. La revisión se hizo sin swipes. La primera corrida de desplazamiento, fase E, sigue pendiente.
