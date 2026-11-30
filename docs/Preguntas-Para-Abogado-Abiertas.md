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

**Qué necesito exactamente:** (1) "por defecto" o "solo con providencia"; (2) sí/no, y a qué intereses aplica; (3)
"mantener" o "esperar verificación"; (4) el decreto de 2025 y el de 2026; (5) "365" o "360".

**Respuesta del despacho:**
Gracias, pensé que había eliminado las anteriores respuestas y dejado sólo las actualizadas. A continuación hago claridad de las correcciones:
Pregunta 1. Costas primero por defecto, costas_primero = VERDADERO en las áreas Civil, Comercial, Laboral, Pensional y Sancionatorio. El orden de imputación es:

Costas aprobadas.
Intereses.
Capital.

Una providencia puede llegar a establecer otro orden. En ese caso el abogado cambiaría el parámetro y el documento imprime la providencia que lo ordena.

Se eliminaría entonces la frase "el indicador se activa únicamente si una providencia lo ordena", puede revisarse la mejor opción para tener todas las opciones contempladas a la vista.

Regla del motor:
Solo entran al saldo las costas que estén aprobadas con el auto de liquidación. Las costas no aprobadas no se imputan y deben generar alerta.
Los abonos siguen el orden de imputación vigente en su fecha.

Ejemplo: Capital $1.000.000; intereses $200.000; costas aprobadas $100.000; abono de $150.000 en la fecha de la liquidación.

Costas primero: $100.000 a costas y $50.000 a intereses. Quedan intereses por $150.000 y capital por $1.000.000. Saldo: $1.150.000.

Se puede poner una alerta visible que diga: "Imputación: costas aprobadas, intereses, capital (criterio del despacho). Otra providencia puede ordenar un orden distinto".

Pregunta 2. Hay dos reglas distintas que se programan por separado.

A. Intereses moratorios laborales, pensionales y comerciales. Son incompatibles con la indexación sobre el mismo capital, en virtud del art. 65 del Código Sustantivo del Trabajo (laboral), art. 141 de la Ley 100 de 1993 (pensional) y art. 884 del Código de Comercio (comercial). Parámetro: permitir_suma_indexacion_intereses = FALSO. Solo se muestran como vistas separadas, sin suma.

B. Interés civil legal del 6%. Es compatible con la indexación. Se calcula sobre el capital ya indexado, igual que en Suma Única (Sprint 104). Parámetro: permitir_suma_indexacion_intereses = VERDADERO para el módulo civil de 6%.

Corrección. En la versión anterior el Sprint 120 decía que indexación e intereses eran incompatibles en todas las áreas. Eso queda corregido por esta decisión en virtud del art. 1 de la Ley 45 de 1923 y el art. 1617 del Código Civil. Mejor verificar el texto vigente antes de imprimir la fuente.

Alguna jurisprudencia reciente emitida por la Sala de Casación Civil de la Corte Suprema de Justicia señala que cobrar el interés legal civil del 6% anual junto con la indexación es compatible y no constituye doble reparación. Por lo tanto, no debe cambiar el parámetro del módulo civil a FALSO.

Alerta visible en documentos laborales o pensionales: "Indexación e intereses moratorios no se suman sobre el mismo capital".

Pregunta 3. Festivo de Chiquinquirá debe mantenerse en el motor. El art. 6 de la Ley 2578 del 1 de junio de 2026 confirma que el 9 de julio de cada año es festivo con descanso remunerado.

Pregunta 4. Decretos del auxilio de transporte 2025 y 2026: Cada año tiene una sola fuente, que debe estar en los documentos.

Año	Valor mensual	Decreto fuente
2025	$200.000	Decreto 1573 de 2024
2026	$249.095	Decreto 1470 de 2025

Se descarta:

"Decreto 1470 de 2024": no es fuente del auxilio de ningún año.
"Decreto 0159 de 2026": es el decreto transitorio del salario mínimo, no el del auxilio.

Pregunta 5. Tasa efectiva anual: Para tasas efectivas anuales (EFECTIVA_ANUAL), se usan días reales sobre 365. Es lo que el software ya se supone que hace y se confirmó en los Sprints 1 y 76.

Entonces para un período de d días reales:

i_período = (1 + ea)^(d / 365) − 1

Se redondea solo al final del tramo, con ROUND_HALF_UP.

Dónde sí se usa 30/360:
En el mes comercial de tramo (Sprint 121, P4), solo cuando el contrato o la providencia lo pacte.
En SIMPLE_MENSUAL, donde la tasa es mensual y no se capitaliza.

La versión anterior decía (1 + ea)^(días/360) con base 30E/360 para todas las tasas efectivas. Error mío, debe cambiarse porque la base sube el interés de todas las liquidaciones comerciales con tasa pactada, así que queda descartado.

Regla del motor: Parámetro base_dias_ea = REALES_365 por defecto. Solo el contrato o la providencia puede cambiarlo, y el documento debe imprimir la base usada.

Ejemplo de control: Capital $1.000.000 al 6% efectivo anual durante 365 días reales: interés $60.000,00 exactos. Con 30E/360 la misma tasa daría una cifra distinta; por eso el documento imprime la base.

Correcciones a la versión del 30 de noviembre:
Lugar	Antes	Ahora

Transversal T3	Convención 30E/360 para la tasa mensual	Días reales sobre 365 para tasas efectivas anuales; 30E/360 solo en mes comercial pactado

Sprint 119, P5	(1 + ea)^(días/360) − 1	(1 + ea)^(d/365) − 1

Sprint 120, Q8	Indexación e intereses incompatibles en todas las áreas	Incompatibles en laboral, pensional y comercial; compatible con el 6 % civil

Sprint 79, P1	Frase sobre activación solo por providencia	Eliminada; vale Pregunta 1 de este documento

Sprint 118, P2	Festivo no cargado hasta verificación	Festivo cargado con regla de fecha más temprana hasta verificación

Sprint 121, Q4	Mes comercial 30E/360 como regla general	Solo cuando el contrato o la providencia lo pacte
___________________________

Trabajo que sigue:
Lo siguiente debe programarse después de cerrar el Sprint 131.

Pantalla de carga: Debe aparecer la ventana con el logo actualizado del oso, nombre de la aplicación y un texto breve en español, por ejemplo "Preparando su cuaderno de cálculo". No se muestra la consola. Implementación: QSplashScreen en PySide6. El ejecutable se empaqueta sin consola (PyInstaller --noconsole). Los registros técnicos van a un archivo de log, nunca a la pantalla.

Separadores de miles en cifras: Todo campo monetario da formato 1.500.000,00 al escribir o al salir del campo. Internamente guarda un Decimal. Si se pega un texto, se normaliza igual. Regla de ambigüedad: un punto seguido de exactamente tres dígitos se interpreta como miles.

Cifra en letras: Función determinista monto_en_letras(Decimal) que produce, por ejemplo: "Un millón quinientos mil pesos con 00/100 M/CTE ($1.500.000,00)". Aparece en la pantalla de confirmación y en el documento mismo. Se prueba con una tabla fija de casos, incluidos los ceros intermedios y los centavos.

Con la estructura compartida la semana pasada, debemos avanzar en la programación de archivos del gestor de conocimiento, el gestor de clientes, el buscador de actualizaciones juridicas en las plataformas de la rama judicial o en los links de procesos, el automatizador de documentos y el sistema verificador de información conectandose con los datos del expediente que reposan en el gestor de casos y con los analisis juridicos y respuestas del gestor de conocimientos. Son sistemas grandes. Se pueden entregar por fases, cada una con su propio prompt y su propio conjunto de pruebas. No se incluyen en este documento porque requieren definir primero la estructura de carpetas del repositorio.

**Fecha:**29/11/2026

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
