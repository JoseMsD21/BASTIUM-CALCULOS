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

1. **Abre el archivo en GitHub.** Entra al repositorio y ubica `docs/despacho/Preguntas-Para-Abogado-Abiertas.md`.
   Verás el documento en modo lectura, con las pestañas **Preview / Code / Blame** arriba del contenido.

   ![Vista del archivo en GitHub en modo lectura](capturas/guia-commit-abogado/1-ver-archivo.png)

2. **Haz clic en el ícono del lápiz (✏️)**, ubicado en la esquina superior derecha del visor de archivo
   (junto a los íconos de copiar/descargar). Al pasar el mouse por encima aparece el mensaje
   "**Edit this file**". Haz clic ahí para entrar al modo de edición.

   ![Ícono de lápiz con el tooltip "Edit this file"](capturas/guia-commit-abogado/2-boton-editar.png)

3. **Escribe tu respuesta** en el espacio en blanco que dice "**Respuesta del despacho:**", justo debajo de
   cada pregunta que estés contestando. No borres ni modifiques las preguntas, encabezados o enlaces del
   resto del documento — agrega tu texto únicamente en el espacio indicado. Puedes usar la pestaña
   **Preview** (arriba del editor) para revisar cómo se ve tu respuesta antes de continuar.

   ![Editor de texto de GitHub con el botón "Commit changes..."](capturas/guia-commit-abogado/3-editor.png)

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

   ![Ventana "Commit changes" con la opción "Create a new branch for this commit and start a pull request" marcada](capturas/guia-commit-abogado/4-commit-changes.png)

7. **Haz clic en "Propose changes"** para confirmar. GitHub te llevará automáticamente a la pantalla de
   creación del Pull Request — ahí haz clic en "**Create pull request**" para enviarlo.

8. **Listo.** Recibiré una notificación del Pull Request y podré revisar exactamente qué agregaste
   (resaltado en verde frente al texto original). Si la respuesta queda clara y sin conflicto con el
   código, la apruebo y la fusiono ("merge") al documento oficial. Si necesito una aclaración adicional, te
   la pido ahí mismo como comentario dentro del mismo Pull Request.

---

## Índice

- [Sprint 131 — Repregunta pendiente: cierre del plazo (`modo_cierre_plazo`)](#sprint-131--repregunta-pendiente-cierre-del-plazo-modo_cierre_plazo)
- [Sprint 131, bloque F — Horas extra en la base: período del promedio](#sprint-131-bloque-f--horas-extra-en-la-base-período-del-promedio)
- [Sprint 131, bloque G — Ejecutoria estimada: ¿con qué calendario?](#sprint-131-bloque-g--ejecutoria-estimada-con-qué-calendario)
- [Sprint 131, bloque H — Retroactivo pensional: dos supuestos por confirmar](#sprint-131-bloque-h--retroactivo-pensional-dos-supuestos-por-confirmar)
- [Sprint 131, bloque J — Fruto civil: cuatro supuestos por confirmar](#sprint-131-bloque-j--fruto-civil-cuatro-supuestos-por-confirmar)
- [Sprint 131, bloque F — Prescripción laboral de la Ley 2452: dos supuestos por confirmar](#sprint-131-bloque-f--prescripción-laboral-de-la-ley-2452-dos-supuestos-por-confirmar)
- [Sprint 131, bloque F — Prescripción laboral en pantalla: ¿la fecha de hoy como radicación?](#sprint-131-bloque-f--prescripción-laboral-en-pantalla-la-fecha-de-hoy-como-radicación)
- [Sprint 131, bloque F — Valor de la hora antes de la Ley 2101: ¿240 horas?](#sprint-131-bloque-f--valor-de-la-hora-antes-de-la-ley-2101-240-horas)
- [Sprint 131, bloque F — Aportes por período: proporción empleador / trabajador](#sprint-131-bloque-f--aportes-por-período-proporción-empleador--trabajador)
- [Sprint 131, bloque F — Cotizaciones de la liquidación laboral: IBC por año y días anteriores a 2003](#sprint-131-bloque-f--cotizaciones-de-la-liquidación-laboral-ibc-por-año-y-días-anteriores-a-2003)
- [Sprint 88 — Indemnización sustitutiva: qué porcentaje de cotización se usa en cada período](#sprint-88--indemnización-sustitutiva-qué-porcentaje-de-cotización-se-usa-en-cada-período)
- [Sprint 131, bloque K — Tabla de mortalidad de inválidos: validar la extracción](#sprint-131-bloque-k--tabla-de-mortalidad-de-inválidos-validar-la-extracción)
- [Sprint 132 — Plazos de tutela en el gestor de casos: ¿días corridos o hábiles sin vacancia?](#sprint-132--plazos-de-tutela-en-el-gestor-de-casos-días-corridos-o-hábiles-sin-vacancia)
- [Sprint 131, bloque P — Datos reales en el gestor: cifrado del equipo y permisos por rol](#sprint-131-bloque-p--datos-reales-en-el-gestor-cifrado-del-equipo-y-permisos-por-rol)
- [Sprint 97 — Indemnización de perjuicios: ¿qué variantes litiga el despacho?](#sprint-97--indemnización-de-perjuicios-qué-variantes-litiga-el-despacho)
- [Sprint 131, bloque N — Prescripción tributaria: reinicio del término (art. 818 E.T.)](#sprint-131-bloque-n--prescripción-tributaria-reinicio-del-término-art-818-et)
- [Plantilla para sprints futuros](#plantilla-para-sprints-futuros)

---

## Sprint 131 — Repregunta pendiente: cierre del plazo (`modo_cierre_plazo`)

**Contexto:** el 27/11/2026 el despacho respondió los Sprints 18, 79, 97/98, 118 a 124 y 129, y se le repreguntaron
seis puntos (tarjeta #87). El 29/11/2026 respondió las Preguntas 1 a 5 (ver `Preguntas-Para-Abogado-Respondidas.md`,
Sprint 131). Queda solo esta, que no es una contradicción sino un parámetro que la respuesta dejó sin definir.

**Pregunta 6 — Cierre del plazo (`modo_cierre_plazo`): ¿cuándo termina el último día?** *Por qué:* la respuesta del
Sprint 118 P2 dice que el art. 59 de la Ley 4/1913 cierra los plazos a medianoche, pero que parte de la doctrina
sostiene que eso no rige el proceso civil, y lo deja como parámetro `modo_cierre_plazo`, sin decir qué opciones tiene
ni cuál va por defecto. Sin eso no se puede programar ni cablear el cómputo de plazos en las pantallas. ¿Qué opciones
se ofrecen (por ejemplo, "medianoche" y "hora de cierre del despacho") y cuál es la predeterminada por perfil de
calendario?

**Qué necesito exactamente:** las opciones de cierre del plazo y la predeterminada por perfil de calendario.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Horas extra en la base: período del promedio

**Contexto:** con la respuesta del 27/11/2026 (Sprint 121 P1) el promedio mensual de las horas extra entra en la base
de cesantías, prima e indemnizaciones, y no en vacaciones (PR #108, tarjeta #80). La respuesta dice que "el promedio se
toma del período de cada prestación".

**Pregunta 1 — ¿Sobre qué período se promedian las horas extra?** *Por qué:* como en la liquidación final todas las
prestaciones se liquidan al terminar el contrato, hoy el software promedia las horas extra de **todo el contrato** y usa
esa misma base para cesantías, prima e indemnizaciones. Si cada prestación debe usar su propio período (por ejemplo, el
semestre para la prima y el último año o el tiempo servido en el año para las cesantías), las cifras cambian cuando las
horas extra se concentran en una parte del contrato.

Ejemplo: contrato del 01/01/2020 al 31/12/2020 con salario de $3.000.000 y 10 horas extra diurnas de $12.500 cada una
($125.000), todas en el primer semestre:

| Criterio | Promedio en la prima de junio | Promedio en la prima de diciembre | Promedio en cesantías |
|---|---|---|---|
| Todo el contrato (lo que hace hoy el sistema) | $10.416,67 | $10.416,67 | $10.416,67 |
| Período de cada prestación | $20.833,33 (semestre) | $0,00 (semestre) | $10.416,67 (año) |

En un contrato de varios años, el promedio de las cesantías también cambiaría según se tome del último año o de todo
el contrato.

**Qué necesito exactamente:** "todo el contrato" o el período de cada prestación (cuál para la prima, cuál para las
cesantías y sus intereses y cuál para las indemnizaciones de los arts. 64 y 65 CST).

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque G — Ejecutoria estimada: ¿con qué calendario?

**Contexto:** con la respuesta del 27/11/2026 (Sprint 120 P1) la suspensión de intereses tributarios llega hasta la
ejecutoria; sin constancia secretarial se estima con 10 días hábiles de apelación desde la notificación más un día
hábil (PR #109, tarjeta #81).

**Pregunta 1 — ¿La ejecutoria estimada descuenta la vacancia judicial y la Semana Santa?** *Por qué:* hoy se cuenta
con el calendario administrativo (descuenta fines de semana y festivos, pero **no** la vacancia del 20 de diciembre al
10 de enero ni la Semana Santa). Si en la jurisdicción contencioso administrativa esos días no corren para el término
de apelación, una sentencia notificada a mediados de diciembre o antes de Semana Santa tendría una ejecutoria estimada
más tardía y más días sin interés.

**Qué necesito exactamente:** "calendario administrativo" (como hoy) o "calendario judicial" (con vacancia y Semana
Santa) para estimar la ejecutoria.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque H — Retroactivo pensional: dos supuestos por confirmar

**Contexto:** con la respuesta del 27/11/2026 (Sprint 118 P2 y Sprint 120 P2) el retroactivo pensional liquida la
mora del art. 141 con la tasa vigente al pago y la hace correr desde el vencimiento del plazo para reconocer la
pensión (4 meses, Ley 797; 2 meses, Ley 717). Al programarlo (PR #110, tarjeta #82) quedaron dos puntos que la
respuesta no cubre; el motor usa un supuesto en cada uno, que conviene confirmar antes de llevarlo a pantalla.

**Pregunta 1 — ¿Qué día empieza la mora de las mesadas atrasadas?** *Por qué:* hoy los intereses corren desde el día
**siguiente** al vencimiento del plazo (solicitud completa el 15/03/2026 → plazo vence el 15/07/2026 → mora desde el
16/07/2026). Si el día del vencimiento ya cuenta, cada mesada atrasada suma un día más de intereses.

**Pregunta 2 — Pensión causada antes del 25/07/2005 por encima de 3 SMMLV: ¿13 o 14 mesadas?** *Por qué:* si no se
indica el número de mesadas, el motor aplica el Acto Legislativo 01 de 2005: 14 si la pensión se causó antes del
31/07/2011 y no supera 3 SMMLV; 13 en los demás casos. Pero el inciso 8 del Acto limita a 13 solo las pensiones
causadas "a partir de la vigencia" del acto (25/07/2005); una pensión causada antes, aunque supere 3 SMMLV, podría
conservar la mesada 14. Hoy el motor le da 13.

**Qué necesito exactamente:** (1) "día siguiente al vencimiento" o "el mismo día del vencimiento"; (2) 13 o 14
mesadas para una pensión causada antes del 25/07/2005 que supere 3 SMMLV, con la norma o sentencia que lo respalde.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque J — Fruto civil: cuatro supuestos por confirmar

**Contexto:** con la respuesta del 27/11/2026 (Sprint 120 P5 y Sprint 121 P2) el fruto civil distingue al poseedor de
buena y de mala fe (arts. 964 a 966 C.C.), abona expensas necesarias y mejoras útiles, aplica el descuento de equidad
del 15 % y separa la base de las costas. Al programarlo (PR #111, tarjeta #83) quedaron cuatro puntos que la respuesta
no precisa; el motor usa un supuesto en cada uno, que conviene confirmar antes de llevarlo a pantalla.

**Pregunta 1 — ¿El día de la contestación de la demanda ya genera frutos para el poseedor de buena fe?** *Por qué:*
hoy el motor cuenta frutos desde el mismo día de la contestación (contestación el 15/03/2019 → marzo con 17 de 31
días). Si se cuentan desde el día siguiente, cada caso de buena fe pierde un día de frutos.

**Pregunta 2 — ¿Las expensas necesarias se indexan?** *Por qué:* la respuesta dice que las obras materiales se pagan
"por lo que valgan al restituir" y que los impuestos prediales, valorizaciones y expensas de propiedad horizontal se
reembolsan "indexados". El motor no indexa ninguna expensa: toma el monto que digita el usuario, que debe ponerlo ya
al valor que corresponda. Si el despacho prefiere que el sistema indexe esos reembolsos por IPC desde su fecha, el
saldo a favor del poseedor sube.

**Pregunta 3 — Mejoras útiles: ¿qué criterio va por defecto?** *Por qué:* la respuesta dice que el dueño elige entre
el valor de las obras al restituir y el mayor valor venal del bien, pero no cuál se muestra si no se indica. El motor
usa por defecto el valor de las obras (`VALOR_OBRAS`).

**Pregunta 4 — Descuento de equidad del 15 %: ¿sobre el total o mes a mes?** *Por qué:* el motor descuenta el 15 % del
canon de cada mes y redondea por mes; aplicarlo una sola vez sobre el total bruto puede dar unos centavos de
diferencia.

**Qué necesito exactamente:** (1) "desde el día de la contestación" o "desde el día siguiente"; (2) si las expensas
necesarias (o solo prediales, valorizaciones y propiedad horizontal) se indexan, y desde qué fecha; (3) el criterio de
mejoras por defecto; (4) "mes a mes" o "sobre el total".

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Prescripción laboral de la Ley 2452: dos supuestos por confirmar

**Contexto:** con la respuesta del 27/11/2026 (Sprint 122 P3: arts. 274, 298, 300 y 317 a 323 de la Ley 2452 de 2025;
Sprint 79 P3: art. 330 y STL9085-2026) se programó el cálculo de la prescripción laboral (PR #116, tarjeta #80). La
respuesta no precisa cómo operan dos figuras; el motor usa un supuesto en cada una, que conviene confirmar antes de
llevarlo a pantalla.

**Pregunta 1 — Reclamo escrito (art. 319): ¿reinicia un plazo completo?** *Por qué:* hoy el reclamo escrito del
trabajador, recibido antes de que venza el término, hace correr de nuevo el plazo completo desde su recepción
(3 años en la acción ordinaria; una sola vez). Ejemplo: exigibilidad 05/02/2024 y reclamo del 03/03/2025 → vence el
03/03/2028. Si el "lapso igual" se entendiera de otra forma, cambia la fecha de prescripción.

**Pregunta 2 — Suspensión (arts. 321 y 322): ¿se suman los días al vencimiento?** *Por qué:* hoy los días en que el
término estuvo suspendido (incapacidad o imposibilidad absoluta de actuar) se suman al vencimiento y, si la fecha cae
en día inhábil, corre al siguiente hábil (30 días sobre un vencimiento del 05/02/2027 → lunes 08/03/2027). Si la
suspensión tiene otro efecto (por ejemplo, que el término no empiece a correr hasta que cese la causa), la fecha
cambia.

**Qué necesito exactamente:** (1) si el reclamo escrito reinicia el plazo completo desde su recepción o de otra
forma; (2) si la suspensión se modela como días que se suman al vencimiento, con la norma o sentencia que lo respalde.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Prescripción laboral en pantalla: ¿la fecha de hoy como radicación?

**Contexto:** desde el PR #160 (tarjeta #80), el "Tipo de proceso" del área Laboral ofrece el fuero sindical (acción
del trabajador o del empleador, art. 298 de la Ley 2452 de 2025) y la estabilidad laboral reforzada (reintegro,
art. 300), con su fecha de vencimiento en el formulario y en las alertas del Dashboard. Según la respuesta del
27/11/2026 (Sprint 79 P3: art. 330 y STL9085-2026), el régimen se elige por la fecha de radicación de la demanda, pero
la pantalla todavía no pide esa fecha.

**Pregunta — ¿Es correcto usar la fecha de hoy como radicación estimada?** *Por qué:* mientras no se registre la
radicación real, el programa supone que la demanda se radicaría hoy, y como hoy ya rige el nuevo CPT (desde el
06/04/2026), siempre aplica el plazo nuevo: fuero sindical 1 año (antes 2 meses) y estabilidad reforzada 2 años (antes
3). Ejemplo: fuero sindical con exigibilidad 10/01/2026 → con radicación de hoy (09/12/2026) vence el martes 12/01/2027
(el 10/01 es domingo de vacancia y el 11/01 festivo); si la demanda se
hubiera radicado el 01/02/2026 (CPT anterior), habría vencido el 10/03/2026. Si la demanda ya se radicó antes del
06/04/2026, la alerta mostraría una fecha posterior a la real.

**Qué necesito exactamente:** si la fecha de hoy sirve como radicación estimada mientras no se registre la real, o si
el programa debe pedir la fecha de radicación (o advertir de otra forma) antes de mostrar el vencimiento.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Valor de la hora antes de la Ley 2101: ¿240 horas?

**Contexto:** con la respuesta del 27/11/2026 (Sprint 122) el valor de la hora ordinaria se calcula dividiendo el
salario mensual entre las horas de la Ley 2101 de 2021: 235 desde el 15/07/2023, 230 desde el 15/07/2024, 220 desde el
15/07/2025 y 210 desde el 15/07/2026 (PR #126, tarjeta #80). La respuesta no dice qué divisor usar para hechos
anteriores al 15/07/2023. Desde el PR #162 el diálogo de horas extra calcula la hora si se deja el campo vacío, pero
solo desde el 15/07/2023: para fechas anteriores pide digitarla hasta que el despacho responda.

**Pregunta 1 — ¿Antes del 15/07/2023 se divide entre 240?** *Por qué:* hoy el motor usa 240 horas (jornada de 48 horas
semanales previa a la reducción gradual). Ejemplo: salario de $1.160.000 (SMMLV 2023) con hecho del 10/07/2023 →
$4.833,33 por hora (÷ 240). Si el despacho usa otro divisor para esos años, cambia el valor de la hora y, con él, las
horas extra y los recargos de hechos anteriores a julio de 2023.

**Qué necesito exactamente:** "240" o el divisor que corresponda antes del 15/07/2023, con su norma.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Aportes por período: proporción empleador / trabajador

**Contexto:** con la respuesta del 27/11/2026 (Sprint 119 P3) los aportes a pensión y salud se calculan con la tarifa
del período de causación (PR #131, tarjeta #80). La respuesta dice que empleador y trabajador se calculan por separado
"con la proporción de la ley vigente en el período", pero no da las cifras. El motor usa:
- Pensión: 75 % de la tarifa a cargo del empleador y 25 % del trabajador (Ley 100, art. 20, modificado por la Ley 797).
- Salud: 4 % del IBC a cargo del trabajador y el resto del empleador (8 % hasta 2006 y 8,5 % desde 2007, Ley 1122,
  art. 10).

Ejemplo: IBC $1.000.000, mes completo de 2007 → pensión $155.000,00 (empleador $116.250,00; trabajador $38.750,00) y
salud $125.000,00 (empleador $85.000,00; trabajador $40.000,00).

**Pregunta 1 — ¿Es correcta esa proporción para todos los años desde 2003?** *Por qué:* si en algún período la
proporción fue otra, cambia lo que se le cobra a cada parte aunque el total sea el mismo.

**Pregunta 2 — ¿Se aplica la exoneración de aportes a salud del empleador (art. 114-1 E.T., Ley 1607 de 2012) desde
2014?** *Por qué:* para trabajadores que devengan menos de 10 SMMLV, los empleadores contribuyentes del impuesto de
renta quedaron exonerados de su 8,5 % de salud; hoy el motor no la tiene en cuenta y cobra al empleador el 8,5 %
siempre. Si aplica, habría que preguntar en cada caso si el empleador era sujeto de la exoneración.

**Qué necesito exactamente:** "sí" o la proporción correcta por período, con su norma; y si la exoneración del
art. 114-1 E.T. debe considerarse (y cuándo).

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque F — Cotizaciones de la liquidación laboral: IBC por año y días anteriores a 2003

**Contexto:** desde el PR #161 (tarjeta #80), las cotizaciones a pensión y salud de la liquidación de un contrato
laboral (casilla "Incluir cotizaciones de seguridad social no pagadas") se reparten por año calendario y cada tramo usa
la tarifa de su año (respuesta del 27/11/2026, Sprint 119 P3). Ejemplo: salario de $3.000.000 del 01/12/2006 al
01/02/2007 → pensión $961.000,00 (15,5 % × 31/30 en cada año) en lugar de $992.000,00 (16 % × 62/30). Quedaron dos
supuestos propios:

**Pregunta 1 — ¿El IBC de cada año se topa con el SMMLV de ese año?** *Por qué:* hoy el IBC (salario con piso de 1
SMMLV y tope de 25 SMMLV) se calcula una sola vez con el SMMLV del año de terminación y se usa en todos los tramos. Si
el piso y el tope deben ser los del año de cada tramo, cambian las cotizaciones de salarios cercanos al mínimo o
mayores de 25 SMMLV en contratos que cruzan años.

**Pregunta 2 — Días trabajados antes de 2003: ¿se dejan sin cotización con alerta?** *Por qué:* no hay tabla de
tarifas verificada antes de 2003 (la respuesta del Sprint 119 P3 dice "bloqueado con alerta"), así que esos días no
suman y la liquidación muestra "Tarifa anterior a 2003 pendiente de carga". Ejemplo: del 01/11/2002 al 01/02/2003 con
$3.000.000 → pensión $418.500,00 (solo los 31 días de 2003, 13,5 %). Antes se cobraban los 92 días al 16 % ($992.000,00
en pensión). Si el despacho prefiere una tarifa para esos años, hay que darla con su norma.

**Qué necesito exactamente:** (1) "SMMLV del año de terminación" o "SMMLV de cada año"; (2) "sin cotización con
alerta" o las tarifas de pensión y salud anteriores a 2003, con su norma.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 88 — Indemnización sustitutiva: qué porcentaje de cotización se usa en cada período

**Contexto:** la indemnización sustitutiva se calcula como `I = SBC × SC × PPC` (Decreto 1730 de 2001, art. 3). El PPC
es el promedio de los porcentajes de cotización de cada período, ponderado por las semanas cotizadas. La plantilla
`P6.INDEMNIZACION-SUSTITUTIVA-DE-PENSION` trae una tabla de porcentajes por año. Al compararla con la norma y con
fallos recientes, aparecen **dos criterios distintos para 1967–1985**. La plantilla sigue uno de ellos (tarjeta #22).

| Período | Plantilla P6 | Criterio de Colpensiones (Juzgado 8.º Laboral de Medellín, sentencia 31 de 2021) |
|---|---|---|
| Dic/1966 – Dic/1971 | 4,5 % | 4,5 % |
| Ene/1972 – Ene/1977 | 6,75 % | 4,5 % |
| Feb/1977 – Feb/1982 | 9 % | 4,5 % |
| Mar/1982 – Sep/1985 | 11,25 % | 4,5 % (hasta el 31/10/1985) |
| Oct/1985 – Dic/1992 | 6,5 % | 6,5 % (01/11/1985 – 30/09/1992) |
| 1993 | 8 % (desde el 01/01/1993) | 8 % (01/10/1992 – 31/03/1994) |
| 1994 en adelante | 11,5 %, 12,5 %, 13,5 %… hasta 16 % en 2008 | Igual (Ley 100, art. 20; Ley 797, art. 7) |

- **De dónde salen los valores de la plantilla para 1967–1985:** el art. 33 del Decreto 3041 de 1966 fijó una
  cotización global del 6 % (empleador 3 %, afiliado 1,5 % y Estado 1,5 %), que subía al 9 % después de cinco años,
  al 12 % después de diez y al 15 % después de quince. La plantilla toma el 75 % de cada escalón, es decir, sin la
  parte del Estado: 4,5 %, 6,75 %, 9 % y 11,25 %.
- **Criterio de Colpensiones:** como el Estado nunca pagó su parte, la cotización real se quedó en 4,5 % hasta
  1985. El Acuerdo 029 de 1985 (Decreto 2879 de 1985) la subió a 6,5 %, y el Acuerdo 056 de 1992 (Decreto 1476 de
  1992) al 8 % desde el 01/01/1993.
- **Fallo que usa la escala del art. 33 por favorabilidad:** Juzgado 1.º Laboral del Circuito de Cartagena,
  sentencia 295 del 18/10/2023 (radicado 13001410500320230022900). Su liquidación usa los mismos porcentajes que la
  plantilla, y razona que la falta de pago del Estado no puede perjudicar al afiliado (art. 53 C.P.).
- **Diferencias menores de fechas:** el cambio a 6,5 % es en octubre de 1985 en la plantilla y en noviembre en
  Colpensiones; el cambio a 8 % es en enero de 1993 en la plantilla y en el decreto, y en octubre de 1992 en
  Colpensiones.
- **Desde 1994** hay además un fallo (Medellín, 2021) que menciona que del 13,5 % solo el 10,5 % era para vejez. La
  plantilla y el Tribunal de Medellín (2023) usan el porcentaje total.

**Pregunta 1 — 1967 a 1985: ¿escala del art. 33 sin la parte del Estado (como la plantilla) o 4,5 % fijo (como
Colpensiones)?** *Por qué:* la diferencia es grande en quien cotizó en los años 70 y 80. Con la escala, el PPC sube y
la indemnización también.

**Pregunta 2 — Fechas de cambio:** ¿6,5 % desde octubre o desde noviembre de 1985? ¿8 % desde octubre de 1992 o desde
enero de 1993?

**Pregunta 3 — Desde 1994:** ¿porcentaje total de cotización a pensión, o solo la parte destinada a vejez?

**Qué necesito exactamente:** (1) "escala del art. 33" o "4,5 % fijo", y si la escala se usa como valor por defecto
con la otra opción como alterno; (2) las dos fechas de cambio; (3) "total" o "solo vejez".

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque K — Tabla de mortalidad de inválidos: validar la extracción

**Contexto:** el despacho pidió transcribir con **doble digitación** la tabla de mortalidad de inválidos de la
Resolución 0585 de 1994 (Sprint 131, bloque K; tarjeta #29). En lugar de digitarla, se extrajo con un programa desde
el **Anexo 7 del Título IV de la Parte II de la Circular Básica Jurídica de la Superintendencia Financiera**, que
reproduce la resolución. Está en
[docs/datos/mortalidad_invalidos_res0585_1994.csv](../datos/mortalidad_invalidos_res0585_1994.csv): hombres y
mujeres, edades 0 a 110, con `lx`, `dx` y `qx` por mil (222 filas).

**Cómo se verificó:** cada fila cumple las dos reglas de la tabla: `lx − dx` es igual al `lx` de la edad siguiente,
y `qx = dx / lx × 1000`. Como la tabla trae 4 decimales, en 56 filas la primera regla difiere en milésimas (como
máximo 0,005), lo que es redondeo de la tabla original.
- Todas cuadran salvo una: **hombres, edad 5**. El anexo trae `dx = 13814.006`, pero las dos reglas dan
  `13814.7006` (`928048.9182 − 914234.2176`, y `13814.7006 / 928048.9182 × 1000 = 14.886`, el `qx` del anexo). Al
  anexo le falta un dígito; **el archivo trae el valor corregido**.
- Desde los 106 años, `qx` y `dx / lx` difieren en milésimas. Es redondeo, porque `lx` es muy pequeño.

**Pregunta 1 — ¿Esta extracción, verificada fila por fila, reemplaza la doble digitación?** *Por qué:* la doble
digitación busca evitar errores de transcripción; aquí no hubo transcripción a mano y las dos reglas comprueban cada
fila. Si el despacho prefiere, puede cotejar algunas edades contra su copia de la resolución.

**Pregunta 2 — ¿Están de acuerdo con la corrección de hombres, edad 5 (`13814.7006` en vez de `13814.006`)?**
*Por qué:* es el único valor que no está tal como viene en el anexo.

**Qué necesito exactamente:** (1) "sí, la extracción basta" o "no, hay que digitarla" (y, si quieren cotejar, qué
edades revisaron); (2) "de acuerdo con la corrección" o el valor que traiga su copia de la resolución.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 132 — Plazos de tutela en el gestor de casos: ¿días corridos o hábiles sin vacancia?

**Contexto:** la respuesta del 27/11/2026 (Sprint 118, P6) dice que en tutela y hábeas corpus "todos los días y horas
son hábiles" para **interponer**, y que para **impugnación y fallo** se usan días hábiles sin vacancia, "verificando
caso a caso". El calculador de BASTIUM cuenta hoy los plazos de tutela en días corridos. El gestor de casos que
entregó el despacho (Sprint 132) los cuenta en días hábiles sin vacancia. Con un calendario único hay que elegir
una regla, y la diferencia cambia la fecha de vencimiento:

| Ejemplo | Días corridos | Días hábiles sin vacancia |
|---|---|---|
| 3 días para impugnar, notificado el viernes 4/12/2026 | lunes 7/12/2026 | jueves 10/12/2026 (el martes 8 es festivo) |
| 10 días para fallar, desde el lunes 21/12/2026 | jueves 31/12/2026 | miércoles 6/01/2027 (el 25/12 y el 1/01 son festivos) |

Mientras tanto, el gestor **no calcula** plazos de tutela: los muestra bloqueados con un aviso para contarlos a mano.

**Pregunta 1 — Para impugnar el fallo (3 días) y para fallar (10 días), ¿se cuentan días hábiles sin vacancia (sin
sábados, domingos ni festivos, pero sí durante la vacancia judicial) o días corridos?** *Por qué:* define la fecha que
el gestor le muestra al abogado como vencimiento.

**Pregunta 2 — ¿Hay otros términos de tutela (cumplimiento del fallo, incidente de desacato) que deban contarse
distinto?** *Por qué:* el gestor los sugerirá cuando se registre la actuación.

**Qué necesito exactamente:** (1) "hábiles sin vacancia" o "corridos" para impugnación y fallo; (2) la regla de cada
término adicional, o "igual que los anteriores".

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque P — Datos reales en el gestor: cifrado del equipo y permisos por rol

**Contexto:** el gestor de casos ya está en BASTIUM, pero hoy solo abre una copia de demostración con datos
ficticios. Para usarlo con casos reales falta lo que el despacho pidió el 27/11/2026 (Sprint 123): cifrado en reposo
de la base y de las copias (P4), acceso por rol con un responsable por caso y los demás por asignación (P7), y copias
cifradas diarias con una copia fuera del equipo (P8). Las copias cifradas ya están decididas: el gestor las cifra
con una llave guardada en el equipo y entrega una **clave de recuperación** para imprimir y guardar, y deja cada
copia también en una segunda carpeta que elija el despacho (memoria USB, disco externo o carpeta sincronizada). Quedan
dos decisiones del despacho.

**Pregunta 1 — Cifrado de la base y de los documentos: ¿camino A o B?** *Por qué:* define en qué equipos se podrá
usar el gestor con datos reales.

Todos los sistemas traen cifrado de disco gratis, pero no en todos los equipos se puede activar:

| Equipo | Cifrado de disco incluido | ¿Siempre disponible? |
|---|---|---|
| Windows 10/11 Pro | BitLocker | Sí |
| Windows 10/11 Home ("básico") | "Cifrado de dispositivo" (es BitLocker por dentro) | Solo si el equipo tiene el chip de seguridad TPM y se entra con cuenta Microsoft. Muchos portátiles recientes sí lo tienen; los equipos viejos o de escritorio, a menudo no |
| Mac | FileVault | Sí, y en los Mac nuevos suele venir activado |
| Linux | LUKS | Sí, pero se elige al instalar; activarlo después es difícil |

- **A. Cifrado de disco, en cualquier sistema (recomendado por el equipo).** El gestor revisa BitLocker o el cifrado
  de dispositivo, FileVault o LUKS, según el equipo. Si no hay cifrado, no abre datos reales y explica cómo
  activarlo. Para un Windows Home sin TPM queda pasar a Windows Pro (pago único, alrededor de US$99) o usar VeraCrypt
  (gratis). Es lo más seguro de construir y cubre documentos y anexos sin riesgo de perder datos.
- **B. El gestor cifra por su cuenta.** Funciona igual en Windows Home, Mac y Linux, sin depender del equipo, pero es
  bastante más trabajo: la búsqueda de clientes y la revisión de conflicto de interés necesitan índices especiales,
  hay que cifrar cada documento y cada anexo, y un error puede dejar datos ilegibles.

El equipo recomienda A ahora; si un despacho llega con un equipo donde A no es posible, se suma B después.

**Pregunta 2 — ¿Qué equipos usarán el gestor?** *Por qué:* con esto sabemos si el camino A sirve desde el primer día.
Basta, por cada equipo: sistema (Windows, Mac o Linux) y edición (por ejemplo, Windows 11 Home o Pro). En Windows se
ve en *Configuración → Sistema → Información*.

**Pregunta 3 — ¿Qué puede hacer cada rol?** *Por qué:* el 27/11/2026 el despacho definió los roles (administrador,
abogado responsable, auxiliar y consulta) y que los demás acceden a un caso por asignación, pero no qué puede hacer
cada uno. Propuesta del equipo:

| Rol | Qué casos ve | Qué puede hacer |
|---|---|---|
| Administrador | Todos | Todo, más crear usuarios, cambiar la configuración y manejar las copias |
| Abogado | Los suyos (responsable) y los asignados | Editar el caso, aprobar formatos y entregar borradores |
| Auxiliar | Solo los asignados | Editar datos y subir anexos; no aprueba formatos ni entrega borradores |
| Consulta | Solo los asignados | Solo leer |

**Qué necesito exactamente:** (1) "A" o "B"; (2) la lista de equipos con su sistema y edición; (3) "de acuerdo con la
tabla" o la tabla corregida.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 97 — Indemnización de perjuicios: ¿qué variantes litiga el despacho?

**Contexto:** el despacho envió 8 plantillas de indemnización de perjuicios extracontractual (X1 a X6, X8 y X10). Se
decidió construirlas dentro del área Civil, como un tipo de obligación nuevo, y en este orden: (1) daño emergente
(X1); (2) lucro cesante de la víctima (X2 víctima incapacitada y X10 beneficio dejado de percibir); (3) lucro cesante
de familiares por muerte (X3 cónyuge e hijos, X4 padres, X5 padres de hijo menor fallecido); (4) perjuicios al
pensionado de fondo privado (X8). El fruto civil (X6) ya está hecho. Cada variante tiene reglas propias de reparto
entre beneficiarios, así que conviene empezar por las que el despacho usa más.

**Pregunta 1 — ¿Cuáles de estas variantes litiga el despacho, y con qué frecuencia?** *Por qué:* el orden de arriba
va de la más simple a la más compleja; si alguna es muy frecuente (o nunca se usa), cambia el orden o se descarta.

**Pregunta 2 — ¿Hay algún tipo de perjuicio que litiguen y no esté en las plantillas?** *Por qué:* por ejemplo,
perjuicios morales o daño a la vida de relación tasados en SMMLV; hoy solo existen como un capital digitado a mano.

**Qué necesito exactamente:** (1) para cada variante (X1, X2, X3, X4, X5, X8, X10): "frecuente", "a veces" o "nunca";
(2) los tipos de perjuicio que falten, con un caso de ejemplo si lo tienen.

**Respuesta del despacho:**


**Fecha:**

---

## Sprint 131, bloque N — Prescripción tributaria: reinicio del término (art. 818 E.T.)

**Contexto:** con la respuesta del 27/11/2026 (Sprint 122 P3: "5 años, con fecha de inicio y causales de interrupción
como campos", E.T. art. 817) se programó el cálculo de la prescripción de la acción de cobro (PR #168, tarjeta #85).
Para el reinicio después de una interrupción se siguió el texto del inciso 2 del art. 818: el término corre de nuevo
desde el día siguiente a la notificación del mandamiento de pago, desde la terminación del concordato o desde la
terminación de la liquidación forzosa administrativa. Dos puntos no los resuelve el artículo.

**Pregunta 1 — ¿Desde cuándo se reinicia el término con una facilidad de pago?** *Por qué:* el art. 818 la incluye
entre las causales de interrupción, pero no dice desde cuándo vuelve a correr el término (¿desde que se otorga, desde
que se incumple o desde que se declara sin efecto?). Mientras no haya respuesta, el cálculo no la aplica y muestra una
alerta "pendiente de confirmar". Ejemplo: fecha de inicio 01/01/2020 y facilidad de pago otorgada el 01/06/2022 → hoy
vence el 01/01/2025; si reiniciara desde el otorgamiento, vencería el 01/06/2027.

**Pregunta 2 — ¿El concordato y la liquidación forzosa se cuentan siempre desde su terminación?** *Por qué:* el
cálculo toma la fecha de inicio (admisión del concordato o toma de posesión) solo para saber si la causal llegó antes
del vencimiento, y reinicia los 5 años desde la terminación; mientras no termine, el término queda interrumpido y no
hay fecha de vencimiento. Si en algún caso (p. ej., la reorganización de la Ley 1116 de 2006) el despacho cuenta desde
otra fecha, cambia el vencimiento.

**Qué necesito exactamente:** (1) el hecho desde el que se reinicia con la facilidad de pago, con su norma o
jurisprudencia; (2) "sí, siempre desde la terminación" o la regla que corresponda en cada caso.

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
