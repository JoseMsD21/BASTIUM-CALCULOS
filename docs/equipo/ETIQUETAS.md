# Etiquetas de BASTIUM

> Qué significa cada etiqueta de issues y PR, cuándo se pone, quién la pone y quién la quita. Complementa
> [FLUJO_DE_TRABAJO.md](FLUJO_DE_TRABAJO.md), que explica los estados, el tablero y la revisión.

## Reglas generales

1. **Las etiquetas dicen qué es y por qué espera; el estado dice en qué va.** El momento de una tarea lo da su
   columna del tablero (y la etiqueta `estado:*` que la refleja), nunca otra etiqueta.
2. **Todo issue lleva al menos una etiqueta de tipo** (`bug`, `mejora`, `documentacion`, `identidad` o `pregunta`).
3. **Un bloqueo siempre lleva su etiqueta y un comentario** que diga qué falta, por qué, de quién depende y hasta
   dónde se llegó. Sin comentario, nadie sabe cómo desbloquearlo.
4. **No inventes etiquetas nuevas.** Si falta una, propónla en un issue con `decision-equipo`.
5. Las etiquetas de **estado** se ponen solas; las demás las pone una persona (ver cada una).

## Resumen

| Grupo | Color | Etiquetas |
|---|---|---|
| [Tipo](#1-tipo-qué-es) | Azul | `bug`, `mejora`, `documentacion`, `identidad`, `pregunta` |
| [Impacto](#2-impacto) | Rojo | `cambia-cifras` |
| [Bloqueo](#3-bloqueo-de-quién-se-espera) | Morado | `bloqueado-abogado`, `decision-jose`, `decision-equipo`, `dato-externo` |
| [Revisión de PR](#4-revisión-de-pr) | Amarillo / verde / rojo | `cambios-solicitados`, `aprobado`, `rechazado` |
| [Estado](#5-estado-automáticas) | Gris | `estado:backlog`, `estado:listo`, `estado:en-progreso`, `estado:en-revision`, `estado:bloqueado` |
| [Origen](#6-origen) | Marrón | `zip-noviembre` |
| [Cierre y comunidad](#7-cierre-y-comunidad) | Gris claro / naranja / verde azulado | `reabierto`, `duplicado`, `no-se-hara`, `para-empezar` |

## 1. Tipo (qué es)

Toda tarea lleva una. Se pone **al crear el issue** (las plantillas ya ponen `bug` o `mejora`) y no se quita.

| Etiqueta | Significa | Cuándo ponerla | Ejemplo |
|---|---|---|---|
| `bug` | Algo no funciona o calcula mal, y está confirmado | Cuando se reproduce el error (pasos, datos, resultado esperado vs. obtenido). Va a Listo con prioridad | "El interés de mora sale en cero si el abono cae el mismo día" |
| `mejora` | Funcionalidad nueva o mejora de una existente | Cualquier trabajo de código que no corrige un error | "Perfil de calendario PENAL" |
| `documentacion` | Solo documentación | Cambios en guías, README, `Pendientes.md`, preguntas al despacho; sin código | "Actualizar la Guía con la vacancia al 10 de enero" |
| `identidad` | Marca | Logos, colores, tipografía, guía de estilo visual | "Nuevo logo para el PDF" |
| `pregunta` | Una consulta, no trabajo | Dudas para el despacho o el equipo que no implican código todavía. Si bloquea una tarea, esa tarea lleva además la etiqueta de bloqueo | "Repreguntas del 27/11/2026 (#87)" |

## 2. Impacto

| Etiqueta | Significa | Quién la pone y cuándo | Qué exige |
|---|---|---|---|
| `cambia-cifras` | El cambio altera resultados de liquidaciones (montos, intereses, fechas, plazos) | Quien crea el issue si ya lo sabe; si no, **quien abre el PR**. Se pone en el issue y en el PR | En el PR: tabla antes/después de casos de referencia, la norma y la **respuesta explícita del despacho** que lo respalda. Sin respaldo no se integra. No se quita: queda como registro |

## 3. Bloqueo (de quién se espera)

Una tarea bloqueada pasa sola a la columna **Bloqueado**. Se pone una sola etiqueta de bloqueo (la de quien debe
responder) y un comentario con: qué falta, por qué hace falta, de quién depende y hasta dónde se llegó (rama, si
existe). Puede ir en el issue o en su PR.

| Etiqueta | Se espera a | Quién la pone | Quién la quita y cuándo |
|---|---|---|---|
| `bloqueado-abogado` | El despacho (abogado) | Quien detecta que falta una respuesta jurídica; la pregunta va además en `docs/despacho/Preguntas-Para-Abogado-Abiertas.md` con su porqué | Quien registra la respuesta en `Preguntas-Para-Abogado-Respondidas.md`; la tarea vuelve a Listo |
| `decision-jose` | El responsable del proyecto (@JoseMsD21) | Quien necesita su decisión (alcance, prioridad, algo sensible). En un PR, la pone la revisión cuando le consulta | El responsable al decidir: en un PR decide con `aprobado` o `rechazado` |
| `decision-equipo` | El equipo | Quien necesita un acuerdo del equipo (convenciones, herramientas, organización) | Quien anota la decisión en el issue |
| `dato-externo` | Un dato o documento de fuera | Quien necesita una tabla oficial, un archivo, una tasa certificada, etc. | Quien aporta el dato; la tarea vuelve a Listo |

Al quitar la etiqueta de bloqueo de un **PR**, la tarjeta vuelve sola a En revisión. En un **issue**, muévela a Listo
poniendo `estado:listo`.

## 4. Revisión de PR

| Etiqueta | Significa | Quién la pone | Quién la quita |
|---|---|---|---|
| `cambios-solicitados` | La revisión pidió cambios. Siempre va con un comentario "**Revisión: cambios solicitados**" con la lista numerada (qué está mal, archivo:línea, por qué, cómo comprobar el arreglo) | Quien revisa el PR. La tarjeta vuelve sola a En progreso | El autor del PR cuando corrigió todo y la CI está en verde, con un comentario de qué corrigió punto por punto. La tarjeta vuelve sola a En revisión |
| `aprobado` | El responsable aprueba integrar un PR que le consultaron (`decision-jose`) | Solo @JoseMsD21; si la pone otra persona no cuenta y se retira | Se quita, junto con `decision-jose`, al integrar |
| `rechazado` | El responsable no aprueba el PR tal como está | Solo @JoseMsD21, con **un comentario de observaciones** en el PR | Se reemplaza por `cambios-solicitados` con un informe que ordena sus observaciones |

Un PR con `decision-jose` no se toca hasta que el responsable ponga `aprobado` o `rechazado`.

## 5. Estado (automáticas)

| Etiqueta | Columna del tablero |
|---|---|
| `estado:backlog` | Backlog |
| `estado:listo` | Listo |
| `estado:en-progreso` | En progreso |
| `estado:en-revision` | En revisión |
| `estado:bloqueado` | Bloqueado |

- **Se ponen solas**: reflejan en el issue la columna de su tarjeta (ver
  [Sincronización](FLUJO_DE_TRABAJO.md#sincronización)). Hecho no tiene etiqueta: el issue está cerrado.
- Un issue tiene **como máximo una**; al cambiar de columna se reemplaza sola.
- **Puedes ponerla a mano para mover la tarjeta** (por ejemplo, `estado:listo` al priorizar). No la quites a mano.
- Movimientos automáticos más comunes: asignar un issue → En progreso; abrir un PR con `Closes #N` → En revisión;
  etiqueta de bloqueo → Bloqueado; `cambios-solicitados` → En progreso; integrar el PR → la tarjeta se archiva.

## 6. Origen

| Etiqueta | Significa | Uso |
|---|---|---|
| `zip-noviembre` | La tarea viene del paquete de mejoras "BASTIUM VERSION NOVIEMBRE" (Sprint 118) | Solo para las tarjetas creadas a partir de ese paquete. No se crean etiquetas por sprint: el sprint va en el título y en `Pendientes.md` |

## 7. Cierre y comunidad

| Etiqueta | Significa | Cómo usarla |
|---|---|---|
| `reabierto` | Estaba terminado y volvió a abrirse | Al reabrir un issue cerrado; explica en un comentario qué falló. La tarjeta se desarchiva y vuelve sola a Listo |
| `duplicado` | Ya existe otro issue o PR igual | Enlaza el original en un comentario y cierra el duplicado |
| `no-se-hara` | Se decidió no hacerlo | Explica el motivo (y quién lo decidió) en un comentario al cerrar |
| `para-empezar` | Tarea sencilla y acotada | Para que un colaborador nuevo la tome; debe tener criterio de hecho claro y no depender de preguntas abiertas |

## Errores comunes

- **Bloquear sin comentario.** La etiqueta sola no dice qué falta: siempre el comentario de bloqueo.
- **Usar dos etiquetas de bloqueo a la vez.** Pon solo la de quien debe responder primero.
- **Quitar `estado:*` a mano.** Se vuelve a poner sola; para mover la tarjeta, pon la etiqueta de la columna destino.
- **Olvidar `cambia-cifras`.** Si el cambio mueve cualquier resultado de una liquidación, va siempre, aunque sean
  centavos.
- **`Closes #N` en un PR que termina solo una parte.** Cierra la tarjeta antes de tiempo; escribe "Parte de #N".
