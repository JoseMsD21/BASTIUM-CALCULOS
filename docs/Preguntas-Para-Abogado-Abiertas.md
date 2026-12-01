# Preguntas para el abogado — Abiertas — BASTIUM Cálculos

## Instrucciones de uso

**Para Mí como desarrollador JoseMsD (quien maneja este documento):**

1. Copia la sección que te interese y pégala en un Word, o envía el enlace directo a esta sección.
2. Envíalo al abogado o despacho correspondiente. Cada pregunta tiene un espacio en blanco
   ("**Respuesta del despacho:**") para que ellos escriban la respuesta directamente ahí.
3. Cuando llegue una respuesta que quede totalmente clara y sin conflicto con el código, muévela a
   [`Preguntas-Para-Abogado-Respondidas.md`](Preguntas-Para-Abogado-Respondidas.md) (dile a Claude Code
   "mueve la respuesta del Sprint N a Respondidas" y él se encarga de dejarlo consistente en ambos
   documentos y en `Pendientes.md`).
4. Este documento es un documento **vivo**: cada vez que un sprint nuevo tenga una decisión legal sin
   confirmar, una fuente que falte, o una respuesta que haya quedado en conflicto con lo ya construido, se
   le agrega una sección nueva siguiendo la plantilla del final.

**Para el abogado / despacho que responde:**

Este documento acompaña el desarrollo de BASTIUM, un software de liquidación de procesos judiciales
(cálculo de capital, intereses, indexación, prescripción, etc.) para uso interno de un despacho. Cada
sección de abajo es una pregunta que **sigue abierta** — o porque nunca se respondió, o porque la
respuesta que llegó no se pudo aplicar tal cual (falta un dato, o entra en conflicto con algo que el
software ya tenía construido) y necesita una aclaración adicional. No hace falta leer código ni tener
conocimientos técnicos.

Las preguntas ya resueltas (sin necesidad de volver a preguntarlas) están archivadas aparte, en
[`Preguntas-Para-Abogado-Respondidas.md`](Preguntas-Para-Abogado-Respondidas.md).

### Cómo guardar tu respuesta en GitHub (paso a paso)

Una vez hayas escrito tus respuestas directamente en este documento dentro de GitHub, sigue estos pasos
para guardarlas correctamente. Esto deja tu respuesta lista para que yo (JoseMsD) la revise y la apruebe
antes de que quede incorporada de forma definitiva — no se publica sola apenas la guardas.

1. **Abre el archivo en GitHub.** Entra al repositorio y ubica `docs/Preguntas-Para-Abogado-Abiertas.md`.
   Verás el documento en modo lectura, con las pestañas **Preview / Code / Blame** arriba del contenido.

   ![Vista del archivo en GitHub en modo lectura](resources/guia-commit-abogado/1-ver-archivo.png)

2. **Haz clic en el ícono del lápiz (✏️)**, ubicado en la esquina superior derecha del visor de archivo
   (junto a los íconos de copiar/descargar). Al pasar el mouse por encima aparece el mensaje
   "**Edit this file**". Haz clic ahí para entrar al modo de edición.

   ![Ícono de lápiz con el tooltip "Edit this file"](resources/guia-commit-abogado/2-boton-editar.png)

3. **Escribe tu respuesta** en el espacio en blanco que dice "**Respuesta del despacho:**", justo debajo de
   cada pregunta que estés contestando. No borres ni modifiques las preguntas, encabezados o enlaces del
   resto del documento — agrega tu texto únicamente en el espacio indicado. Puedes usar la pestaña
   **Preview** (arriba del editor) para revisar cómo se ve tu respuesta antes de continuar.

   ![Editor de texto de GitHub con el botón "Commit changes..."](resources/guia-commit-abogado/3-editor.png)

4. **Cuando termines, haz clic en el botón verde "Commit changes..."** (arriba a la derecha del editor).
   Se abrirá una ventana emergente para confirmar el guardado.

5. **En el campo "Commit message"**, borra el texto que sugiere GitHub y escribe algo que identifique
   claramente qué respondiste, por ejemplo:
   `Respuestas Sprint 82 y 90 - [tu nombre o el del despacho]`
   En "Extended description" puedes agregar, opcionalmente, una nota breve como "Se respondieron 2
   preguntas pendientes."

6. **Muy importante — selecciona la segunda opción**, "**Create a new branch for this commit and start a
   pull request**" (en vez de "Commit directly to the main branch", que viene marcada por defecto). Esto
   es lo que permite que yo vea tu respuesta como una propuesta de cambio y la apruebe antes de que se una
   al documento oficial. Puedes dejar el nombre de rama que GitHub sugiere automáticamente.

   ![Ventana "Commit changes" con la opción "Create a new branch for this commit and start a pull request" marcada](resources/guia-commit-abogado/4-commit-changes.png)

7. **Haz clic en "Propose changes"** para confirmar. GitHub te llevará automáticamente a la pantalla de
   creación del Pull Request — ahí haz clic en "**Create pull request**" para enviarlo.

8. **Listo.** Recibiré una notificación del Pull Request y podré revisar exactamente qué agregaste
   (resaltado en verde frente al texto original). Si la respuesta queda clara y sin conflicto con el
   código, la apruebo y la fusiono ("merge") al documento oficial. Si necesito una aclaración adicional, te
   la pido ahí mismo como comentario dentro del mismo Pull Request.

---

## Índice

- [Sprint 131 — Repreguntas de las respuestas del 27/11/2026: cinco puntos que se contradicen](#sprint-131--repreguntas-de-las-respuestas-del-27112026-cinco-puntos-que-se-contradicen)
- [Plantilla para sprints futuros](#plantilla-para-sprints-futuros)

---

## Sprint 131 — Repreguntas de las respuestas del 27/11/2026: cinco puntos que se contradicen

**Contexto:** el 27/11/2026 el despacho respondió los Sprints 18, 79, 97/98, 118 a 124 y 129 (ver
`Preguntas-Para-Abogado-Respondidas.md`). Casi todo quedó claro y pasa a programarse (`Pendientes.md`, Sprint 131).
Estos cinco puntos **se contradicen dentro de la misma respuesta o con algo que el despacho ya confirmó antes**, y
cada uno cambia cifras o plazos. Hasta que se aclaren, el software mantiene el comportamiento actual.
La Pregunta 6 (agregada el 30/11/2026) no es una contradicción sino un parámetro que la respuesta dejó sin definir.

**Pregunta 1 — Costas primero: ¿activo por defecto o solo si una providencia lo ordena?** *Por qué:* la tabla del Sprint
79 dice "1° costas aprobadas → 2° intereses → 3° capital" para Civil, Comercial, Laboral, Pensional y Sancionatorio (y la
respuesta del 16/11 también puso las costas primero). Pero el mismo texto dice después que el indicador `costas_primero`
"se activa únicamente si una providencia lo ordena". Son dos valores por defecto distintos, y cambian el saldo de toda
liquidación con costas y abonos.

**Pregunta 2 — ¿La regla "indexación e intereses no se suman" aplica al interés civil del 6 %?** *Por qué:* los Sprints
79 y 120 (P8) dicen que intereses moratorios e indexación no se acumulan sobre el mismo capital (doctrina de la Sala
Laboral) y que deben mostrarse como dos vistas separadas. Pero el despacho confirmó antes que el **interés civil puro del
6 % sí es compatible con la indexación** (Suma Única, Sprint 104: interés sobre el capital indexado, patrón X9), y el
documento maestro dice lo mismo. ¿La incompatibilidad aplica solo a los intereses moratorios **comerciales/laborales**
(que ya incluyen la inflación) y no al 6 % civil?

**Pregunta 3 — Festivo de Chiquinquirá: ¿se aplica ya o esperamos la verificación en el Diario Oficial?** *Por qué:* la
P2 del Sprint 118 dice "sí, es festivo nacional (Ley 2578 de 2026, art. 6)" con sus fechas; pero más adelante la misma
respuesta pide no cargar ningún festivo nuevo "mientras la ley no esté verificada en el Diario Oficial". El software ya
lo aplica desde 2026 (la librería de festivos lo trae). ¿Se mantiene, o el despacho necesita que verifiquemos antes el
Diario Oficial?

**Pregunta 4 — Decretos del auxilio de transporte 2025 y 2026.** *Por qué:* los **valores coinciden** con los del
software ($200.000 en 2025 y $249.095 en 2026), pero la respuesta cita decretos distintos para el mismo año: para 2026,
"Decreto 1470 de 2025" en un lugar y "Decreto 0159 de 2026" en otro (y luego dice que el 0159 es el del salario mínimo);
para 2025, "Decreto 1573 de 2024" en un lugar y "Decreto 1470 de 2024" en otro. ¿Cuál es el decreto de cada año? (El
número se imprime como fuente en los documentos.)

**Pregunta 5 — Tasas efectivas anuales pactadas: ¿días reales sobre 365 o 30E/360?** *Por qué:* el Sprint 119 P5 fija
`forma_tasa = EFECTIVA_ANUAL` con `i = (1 + ea)^(días/360) − 1` y base **30E/360**. Hoy el software convierte las tasas
efectivas anuales con días reales sobre 365 (Sprints 1 y 76, confirmado antes). Cambiar a 360 sube el interés de **todas**
las liquidaciones comerciales con tasa pactada. ¿Se confirma 30E/360 para las tasas efectivas anuales, o 30/360 era solo
para el mes comercial del tramo a tramo (Sprint 121 P4)?

**Pregunta 6 — Cierre del plazo (`modo_cierre_plazo`): ¿cuándo termina el último día?** *Por qué:* la respuesta del
Sprint 118 P2 dice que el art. 59 de la Ley 4/1913 cierra los plazos a medianoche, pero que parte de la doctrina
sostiene que eso no rige el proceso civil, y lo deja como parámetro `modo_cierre_plazo`, sin decir qué opciones tiene
ni cuál va por defecto. Sin eso no se puede programar ni cablear el cómputo de plazos en las pantallas. ¿Qué opciones
se ofrecen (por ejemplo, "medianoche" y "hora de cierre del despacho") y cuál es la predeterminada por perfil de
calendario?

**Qué necesito exactamente:** (1) "por defecto" o "solo con providencia"; (2) sí/no, y a qué intereses aplica; (3)
"mantener" o "esperar verificación"; (4) el decreto de 2025 y el de 2026; (5) "365" o "360"; (6) las opciones de
cierre del plazo y la predeterminada.

**Respuesta del despacho:**


**Fecha:**

---

## Plantilla para sprints futuros

Copiar este bloque y completarlo cuando un sprint nuevo tenga una decisión legal sin confirmar, una fuente
que falte, o una respuesta que haya quedado en conflicto con el código ya construido:

```
## Sprint N — [Nombre del sprint]

**Contexto:** [Explicación en lenguaje llano de qué decisión se tomó o qué falta, y por qué importa.]

**Pregunta:** [Pregunta puntual, lo más cerrada posible — idealmente respondible con un sí/no o un dato
concreto.]

**Qué necesito exactamente:** [Formato exacto de la respuesta esperada: confirmación, corrección, tabla,
documento, ejemplo numérico, etc.]

**Respuesta del despacho:**


**Fecha:**
```
