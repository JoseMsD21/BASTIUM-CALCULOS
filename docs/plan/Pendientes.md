# Pendientes de BASTIUM

Backlog técnico completo de todo lo que queda fuera del MVP de captura manual (área Civil/Familia,
cerrado el 2026-07-15). Cada sección de abajo es un **sprint autocontenido**: trae objetivo, dependencias,
qué documentos y código consultar, qué reutilizar, qué construir y cuándo darlo por terminado. La idea es
que cualquier persona del equipo pueda abrir este archivo, leer un solo sprint y ponerse a trabajar sin tener que
releer todo el proyecto desde cero.

**Cómo usar este archivo:** copia el nombre del sprint (ej. "Sprint 2 — Área Comercial") y pide "trabaja en
el Sprint 2 de Pendientes.md". Cada sprint dice explícitamente qué leer antes de tocar código.

**Regla obligatoria al cerrar cualquier sprint:** además de la "Definición de Hecho" propia de cada
sprint, hay que actualizar `README.md` y `docs/usuario/GUIA_USUARIO.md` para reflejar el nuevo estado —
sacar el módulo correspondiente de la lista "🚧 en desarrollo"/"🚧 no todavía" y describir cómo usarlo
igual que se documentó Civil/Familia. Estos dos documentos nunca deben quedar desactualizados respecto
al código real.

**Sprints terminados:** los 121 sprints ya integrados viven en [Sprints-Terminados.md](Sprints-Terminados.md), con su texto completo, el mismo título y el mismo número. Si un enlace o un comentario del código cita "Pendientes.md, Sprint N" y aquí no está, búscalo allá.

**Estados de sprint (actualizado 2026-12-08):** cada título de sprint —en este índice y en su propio encabezado
`## Sprint N`— termina con exactamente uno de estos 5 estados, **los mismos nombres que las columnas del
[tablero Kanban](https://github.com/users/JoseMsD21/projects/1)**. El estado del sprint y el de su tarjeta siempre
coinciden; quien cambia uno cambia el otro en el mismo paso. Detalle completo del flujo (etiquetas, asignación,
revisión, bloqueos) en [`FLUJO_DE_TRABAJO.md`](../equipo/FLUJO_DE_TRABAJO.md).

- 📥 **Backlog** — hay que hacerlo, pero todavía no es su turno.
- 📋 **Listo** — priorizado y claro: se puede empezar ya.
- 🟡 **En progreso** — alguien lo tomó y tiene rama abierta.
- 🔍 **En revisión** — tiene PR abierto, esperando CI y revisión.
- 🔵 **Bloqueado** — espera algo externo (respuesta del despacho, decisión del responsable o del equipo, un dato);
  el propio sprint dice qué falta y de quién depende.

Cuando un sprint termina (✅ Hecho, integrado a `main`) se **mueve completo** a [Sprints-Terminados.md](Sprints-Terminados.md), con el mismo título, y su tarjeta se archiva en el tablero. Desde ahí sigue enlazado: el título conserva su ancla y su número de tarjeta o PR.

Lo que antes eran estados aparte ahora son **etiquetas** de la tarjeta: `bug` (bug confirmado sin corregir),
`reabierto` (algo cerrado que volvió a abrirse) y `cambia-cifras` (la tarea cambia resultados de liquidaciones).

---

## Índice de sprints

- [Sprint 82 — Cargar la serie histórica semanal de DTF (Banco de la República) como parámetro legal reutilizable 📥 Backlog](#sprint-82--cargar-la-serie-histórica-semanal-de-dtf-banco-de-la-república-como-parámetro-legal-reutilizable--backlog) — fórmula de interés DTF implementada y probada, aislada; falta confirmar en qué área de BASTIUM vive
- [Sprint 88 — Indemnización sustitutiva de pensión 🔵 Bloqueado — falta un dato externo (tabla oficial de cotización)](#sprint-88--indemnización-sustitutiva-de-pensión--bloqueado--falta-un-dato-externo-tabla-oficial-de-cotización)
- [Sprint 89 — Monto mensual de pensión en Régimen de Ahorro Individual (RAIS) 📥 Backlog](#sprint-89--monto-mensual-de-pensión-en-régimen-de-ahorro-individual-rais--backlog)
- [Sprint 97 — Nuevo dominio: Responsabilidad Civil Extracontractual / Indemnización de Perjuicios (decisión de alcance y arquitectura) 🔍 En revisión](#sprint-97--nuevo-dominio-responsabilidad-civil-extracontractual--indemnización-de-perjuicios-decisión-de-alcance-y-arquitectura--en-revisión)
- [Sprint 98 — Motor actuarial de lucro cesante (fórmula Baremo judicial + tablas de mortalidad Resolución 1555/2010) 🔵 Bloqueado — faltan datos](#sprint-98--motor-actuarial-de-lucro-cesante-fórmula-baremo-judicial--tablas-de-mortalidad-resolución-15552010--bloqueado--faltan-datos)
- [Sprint 99 — Daño emergente consolidado: ledger mensual de gastos indexados por concepto 📥 Backlog](#sprint-99--daño-emergente-consolidado-ledger-mensual-de-gastos-indexados-por-concepto--backlog)
- [Sprint 123 — Integración por fases del parche de plataforma (API forense y gestor de casos) 📥 Backlog](#sprint-123--integración-por-fases-del-parche-de-plataforma-api-forense-y-gestor-de-casos--backlog)
- [Sprint 131 — Respuestas del despacho del 27/11/2026: plan de implementación 🔍 En revisión](#sprint-131--respuestas-del-despacho-del-27112026-plan-de-implementación--en-revisión)

Terminados: [índice de Sprints-Terminados.md](Sprints-Terminados.md#índice-de-sprints-terminados).

---

## Sprint 82 — Cargar la serie histórica semanal de DTF (Banco de la República) como parámetro legal reutilizable 📥 Backlog

**Actualización 2026-11-19 (Sprint 119):** El despacho confirma un módulo independiente "Condenas Estado CPACA" (7ª área o submódulo aislado), pero pide priorizar familia, civil y laboral.

**Prioridad sugerida:** Baja — DTF no se usa hoy en ningún cálculo de BASTIUM; el único caso de uso identificado (`i10`, condenas administrativas) no tiene un área clara dentro de las 6 áreas actuales. Se propone cargar el dato de todas formas (bajo costo, fuente ya lista) pero sin construir el calculador hasta resolver la pregunta de área.
**Depende de:** Nada para la carga de datos; el uso real depende de la respuesta a la pregunta nueva de este sprint.

**Contexto:** **`docs/datos/dtf_semanal_banrep_1984_2026.csv`** (extraído programáticamente el 2026-08-20 desde el archivo original gitignoreado — ver README de esa carpeta) trae la serie semanal real "Tasa de Depósitos a Término Fijo (DTF) a 90 días" desde 1984-01-20 hasta 2026-02-27, 2198 filas (`fecha, dtf_90_dias_pct, cdt_180_dias_pct, cdt_360_dias_pct`; ej. fila `1984-01-20, 36.45`), con fuente "Banco de la República con información de la Superintendencia Financiera de Colombia". Grep confirma que "DTF" no aparece en ningún archivo bajo `app/` salvo un comentario de lista en `app/engine/interest/rate.py:15` — es decir, no hay ningún motor de DTF hoy, ni placeholder. El calculador `i10.INTERESES-TASADOS-A-LA-DTF-CONDENAS-ADMINISTRATIVAS.md` usa esta serie para liquidar intereses de mora en condenas contra el Estado bajo el Art. 195 núm. 4 de la Ley 1437 de 2011 (CPACA) — un escenario de "litigio contra una entidad pública" que no encaja claramente en ninguna de las 6 áreas de BASTIUM (`CIVIL_FAMILIA, COMERCIAL, LABORAL, SANCIONATORIO, HONORARIOS, TRIBUTARIO`).

**Código existente a reutilizar:**
- `app/engine/interest/provider.py` (`MemoryRateProvider`/`RatePeriod`) — mismo patrón que ya usa `historical_index.py` para tramos con vigencia; DTF es semanal, no mensual, así que la resolución por fecha necesitaría redondear al viernes/semana vigente, no reutilizar tal cual `get_ibc_usura_for_date`.

**Código nuevo a crear:**
- `app/engine/indexation/historical_index.py` (o módulo nuevo `historical_dtf.py`): serie DTF semanal 1984-2026 + función `get_dtf_for_date(fecha) -> Decimal`.
- Ningún calculador nuevo todavía — depende de la pregunta nueva de este sprint.

**Alcance explícitamente excluido:** implementar el calculador de intereses DTF para condenas administrativas — eso requiere primero saber si el despacho litiga contra entidades públicas y en qué área de BASTIUM debería vivir ese flujo.

**Definición de Hecho:**
- Serie DTF cargada y consultable por fecha, con tests contra al menos 5 valores puntuales del archivo fuente.
- Suite completa en verde.

**Cierre (2026-08-20):** Completado (solo carga de datos, tal como definía el alcance — el calculador de intereses DTF sigue explícitamente fuera de alcance). Trabajado en local el 2026-08-19 con acceso directo al archivo original; reconciliado hoy contra el `main` actual. `app/engine/indexation/historical_dtf.py` (módulo nuevo) trae la serie semanal 1984-2026 y `get_dtf_for_date(fecha)`, con `_DTF_FECHAS` ordenada explícitamente. Suite completa: 1483 passed. La pregunta de qué área de BASTIUM debería alojar el calculador de condenas administrativas (`i10`) sigue abierta en `Preguntas-Para-Abogado-Abiertas.md`.

**Cierre parcial (2026-08-23):** el despacho respondió (22/08/2026, ver
`Preguntas-Para-Abogado-Respondidas.md`, Sprint 82) con la fórmula completa del interés de mora (régimen
dual DTF/1,5x IBC, Art. 195 núm. 4 Ley 1437/2011), pero sin contestar la pregunta original sobre si maneja
este tipo de casos y en qué área deberían vivir. Implementada y probada como función aislada
(`calcular_interes_dtf_condena_administrativa`, `app/engine/interest/condena_administrativa_dtf.py`, 6
tests nuevos), sin conectar a ninguna `AreaStrategy` — esa decisión de arquitectura sigue pendiente. El
"consejo" de congelar el conteo tras 3 meses de inactividad no se implementó (sugerencia de interfaz, no
regla obligatoria; requiere un dato que el modelo no captura). Suite completa en verde (1536 passed).
Pregunta de seguimiento acotada (solo la asignación de área) en `Preguntas-Para-Abogado-Abiertas.md`,
"Sprint 82 (seguimiento)".

---

## Sprint 88 — Indemnización sustitutiva de pensión 🔵 Bloqueado — falta un dato externo (tabla oficial de cotización)

**Actualización 2026-12-01:** no espera respuesta del despacho: falta comparar la tabla de % de cotización
1966-2024 con la fuente oficial (etiqueta `dato-externo`, tarjeta #22).

**Prioridad sugerida:** Media — feature nueva, autocontenida, y con la fórmula y todos los datos necesarios ya disponibles en la plantilla (no requiere
factores actuariales indeterminados como Sprint 86/87).
**Depende de:** Nada.

**Contexto:** `P6.INDEMNIZACION-SUSTITUTIVA-DE-PENSION.md` implementa el **Art. 3 del Decreto 1730 de 2001** (que reglamentó el **Art. 37 de la Ley 100 de
1993**): `I = SBC x SC x PPC`, donde SBC = salario base de cotización semanal promediado e indexado por IPC, SC = suma de semanas cotizadas, y PPC =
promedio ponderado de los porcentajes de cotización histórica del afiliado (P6.md línea 465, fórmula completa transcrita literalmente). La plantilla trae
una **tabla histórica de % de cotización a pensión por año, desde diciembre de 1966 hasta 2024** (P6.md líneas 466-495), citando **Art. 33 Decreto 3041 de
1966, Art. 2 Decreto 2879 de 1985, Art. 1 Decreto 1476 de 1992, Art. 3 Decreto 1730 de 2001**, y dos sentencias de referencia (**SL-16178 del 24-01-2002**:
aportes de 1985 al 6,5%; **SL-24369 del 25-05-2005**: aportes de 1995 al 12,5%). Esta tabla es un insumo puro de datos (no de fórmula) reutilizable también
por Sprint 87 (cotizaciones omisas) si en algún punto se necesita el % de cotización histórico ahí también.

**Decisión de diseño a tomar con el usuario antes de codificar:** confirmar la tabla de % de cotización 1966-2024 contra la fuente oficial (Decreto por
Decreto) antes de codificarla como cifra legal, siguiendo el mismo rigor que el Sprint 14 (tabla UVT) — la plantilla es de un tercero comercial, no fuente
primaria.

**Código nuevo a crear:** `app/engine/labor/indemnizacion_sustitutiva.py`: `calcular_indemnizacion_sustitutiva(historial_ibc, historial_pct_cotizacion) ->
Decimal`.

**Definición de Hecho:**
- Test contra un caso con historial de cotización sintético cubriendo al menos 2 tramos de % distintos.
- Tabla de % de cotización por año confirmada contra fuente oficial (no solo la plantilla comercial).
- Suite completa en verde.

---

## Sprint 89 — Monto mensual de pensión en Régimen de Ahorro Individual (RAIS) 📥 Backlog

**Actualización 2026-11-19 (Sprint 119):** Renta Vitalicia (depende de tablas de mortalidad) y Retiro Programado + test de Saldo de Pensión Mínima. La mesada de Retiro Programado no tiene fórmula universal (depende de la nota técnica de cada AFP). Ver Respondidas, Sprint 89.

**Prioridad sugerida:** Media — el propio Sprint 17 excluyó explícitamente RAIS de su alcance ("Régimen de Ahorro Individual con Solidaridad (RAIS) — el PDF
solo describe Prima Media"), así que esto cierra un hueco ya documentado, no una feature imprevista.
**Depende de:** Nada.

**Contexto:** `P11.MONTO-MENSUAL-DE-PENSION-REGIMEN-AHORRO-INDIVIDUAL.md` calcula una anualidad financiera clásica:
`MMP = VP x i x (1+i)^n / ((1+i)^n - 1)`, donde VP = valor ahorrado en la cuenta individual, i = interés técnico (**4% EA, fijado por Resolución 0610 de
1994 de la Superfinanciera**, actualizada por Resolución 1555 de 2010), n = años de disfrute proyectados según **tabla de mortalidad de rentistas**
(hombres/mujeres, edad 15-110, P11.md líneas 328-429, tabla completa transcrita). Soporte jurídico: **Ley 100 Arts. 80 y 81** (P11.md línea 35). La propia
plantilla se autocalifica como "SIMPLE SIMULACIÓN APROXIMADA... que puede presentar variaciones con la liquidación hecha por el Fondo de Pensiones y no está
ajustada a la compleja fórmula descrita en la **Resolución 3023 de 2017** del Ministerio de Hacienda" (P11.md línea 4) — es decir, incluso la fuente
comercial admite que es una aproximación, no la fórmula regulatoria completa.

**Decisión de diseño a tomar con el usuario antes de codificar:** ¿el despacho necesita la fórmula completa de la Resolución 3023/2017 (más precisa, más
compleja), o basta la anualidad simplificada de esta plantilla para los casos que maneja? Si se acepta la simplificada, debe quedar documentado como
limitación conocida en el código, igual que la propia plantilla lo advierte.

**Código nuevo a crear:** `app/engine/labor/rais.py`: `calcular_monto_mensual_pension_rais(valor_ahorro, interes_tecnico, edad, sexo) -> Decimal`
(tabla de mortalidad de rentistas como constante del módulo).

**Definición de Hecho:**
- Test con al menos 2 combinaciones edad/sexo usando la tabla de mortalidad.
- Suite completa en verde.

**Decisión del usuario (2026-08-25):** quiere la fórmula oficial completa de la Resolución 3023 de 2017 (no
la anualidad simplificada que la propia plantilla admite como aproximada). Pendiente: investigar y
transcribir el texto exacto de esa resolución (es una norma pública, no depende del despacho) antes de
poder codificarla.

**Bloqueo no previsto (2026-09-20):** se investigó la Resolución 3023 de 2017 (vía
búsqueda web pública; el acceso directo a `funcionpublica.gov.co`, `alcaldiabogota.gov.co` y `vlex.com.co`
está bloqueado por el proxy de red del sandbox — bloqueo de infraestructura, reportado aparte en el correo
resumen de esta sesión, no como bloqueo de este sprint). Varias fuentes independientes (extracto de una
"memoria justificativa" oficial de una resolución posterior que la cita, y una ficha de Redjurista que
transcribe su encabezado oficial) coinciden en que la norma que modifica/desarrolla junto con la
Resolución 3099 de 2015 del Ministerio de Hacienda **no regula una "mesada mensual de pensión RAIS" genérica
en la modalidad de Renta Vitalicia** (que es lo que pide `P11.MONTO-MENSUAL-DE-PENSION-REGIMEN-AHORRO-INDIVIDUAL.md`
y la Definición de Hecho original de este sprint: `MMP = VP × i × (1+i)^n / ((1+i)^n - 1)` con interés técnico
y tabla de mortalidad). Regula, en cambio, dos cosas distintas: (a) el **Saldo de Pensión Mínima (SPM)** —
una comprobación de si el afiliado tiene capital suficiente para acceder a la Garantía de Pensión Mínima del
Art. 35 Ley 100/1993, con variables propias (factor de gastos 5%, factor de seguridad μ=0,6%, Δ=incremento
esperado del SMLMV, número de beneficiarios) — y (b) los **parámetros técnicos del Retiro Programado**, una
modalidad de pago administrada por el propio fondo con recálculo periódico del saldo restante, estructuralmente
distinta de la Renta Vitalicia (un producto de seguro con tasa técnica fija y tabla de mortalidad, pagado por
una aseguradora). No se pudo confirmar con certeza absoluta el número/año exacto de la resolución modificatoria
por el bloqueo de acceso directo a las fuentes oficiales, pero la coincidencia entre múltiples fuentes
independientes sobre el contenido (SPM + Retiro Programado, no Renta Vitalicia) es sólida.

**Por qué esto bloquea codificar:** implementar "la fórmula de la Resolución 3023/2017" tal como la pidió el
usuario, sin aclarar cuál modalidad necesita realmente el despacho, arriesgaría construir un cálculo
jurídicamente distinto al que el título del sprint promete ("Monto mensual de pensión... RAIS") — SPM es una
prueba de elegibilidad, no una mesada; Retiro Programado es una modalidad de pago distinta a la Renta Vitalicia
que ya modelaba (de forma admitidamente aproximada) la plantilla P11 original. No es una corrección mecánica:
es una decisión de alcance que solo el usuario/despacho puede tomar con el dato real de qué modalidad(es)
usa el despacho en sus casos RAIS.

**Pregunta para el usuario/despacho:** ver `Preguntas-Para-Abogado-Abiertas.md`, "Sprint 89 (seguimiento)".

---

## Sprint 97 — Nuevo dominio: Responsabilidad Civil Extracontractual / Indemnización de Perjuicios (decisión de alcance y arquitectura) 🔍 En revisión

**Tarjeta:** #28 (📋 Listo: esqueleto del tipo de obligación en Civil).

**Decisión del responsable (2026-12-09):** se resuelve la pregunta de arquitectura que el despacho no contestó.

- **Dentro del área Civil, no como séptima área.** La indemnización de perjuicios extracontractual entra como un tipo
  de obligación nuevo de Civil/Familia ("Indemnización de perjuicios"), con su propio motor de cálculo en vez del
  capital plano que tienen hoy `DANO_EMERGENTE` y `LUCRO_CESANTE_CONSOLIDADO`. Es coherente con la decisión del
  despacho de dejar el fruto civil en Civil (16/11/2026) y no toca el registro de áreas ni las demás estrategias.
- **Se construyen todas las variantes, en orden de complejidad y prioridad:**
  1. Daño emergente (X1, Sprint 99, #30): gastos indexados por concepto; no usa tablas de mortalidad.
  2. Lucro cesante de la víctima (X2 víctima incapacitada y X10 beneficio dejado de percibir).
  3. Lucro cesante de familiares por muerte (X3 cónyuge e hijos, X4 padres, X5 padres de hijo menor fallecido).
  4. Perjuicios al pensionado de fondo privado (X8).
  El fruto civil (X6) ya está hecho (Sprint 131, bloque J).
- **Tasa:** la tasa pura actuarial mensual 0,0048676 para descontar a valor presente en la liquidación de perjuicios
  (respuesta del despacho al Sprint 76; `Preguntas-Para-Abogado-Respondidas.md`).
- **Dependencias de las variantes 2 a 4:** la tabla de mortalidad de inválidos ya está en
  `docs/datos/mortalidad_invalidos_res0585_1994.csv`, pendiente de que el despacho valide la extracción (Sprint 131,
  bloque K, #29). La **tabla completa de rentistas (válidos) de la Resolución 1555 de 2010 no está en el repositorio**:
  `app/engine/labor/tablas_actuariales.py` solo trae los factores FAC1/FAC2 de 55 a 90 años. Es un dato externo.
- **Al despacho:** se le pregunta qué variantes litiga de verdad, para ajustar la prioridad (Preguntas Abiertas,
  Sprint 97). Mientras responde, se sigue el orden de arriba.
- **Siguiente paso (#28):** el esqueleto del tipo de obligación en Civil (modelo de datos, estrategia, formulario)
  sin fórmulas de negocio, como dice la Definición de Hecho de abajo. Después, el Sprint 99 (#30) con el daño emergente.


**Actualización 2026-11-29:** el despacho respondió el 27/11/2026 (Preguntas Respondidas). Plan de implementación: Sprint 131, bloque K (mortalidad de inválidos).

**Actualización 2026-11-19 (Sprint 119):** El fruto civil va en el área Civil (no como submodo de Familia) y se calcula sobre el rendimiento real del activo indexado por IPC (Art. 964 C.C.). Siguen faltando las tablas de mortalidad de inválidos (solicitadas como datos pendientes).

**Prioridad sugerida:** Alta como decisión (bloquea Sprint 98-Sprint 100), Media como implementación — el despacho envió 8 plantillas completas (X1-X6, X8, X10) de un dominio jurídico que hoy no existe en BASTIUM ni siquiera como esqueleto activo.

**Depende de:** Nada. Bloquea Sprint 98, Sprint 99 y Sprint 100.

**Contexto:** BASTIUM hoy no tiene ningún soporte real para indemnización de perjuicios extracontractuales. Lo que existe (`DANO_EMERGENTE`, `LUCRO_CESANTE_CONSOLIDADO`, `DANOS_MORALES` en `app/core/constants.py` y `app/engine/liquidation/engine.py`) son solo etiquetas de un capital plano dentro de Civil/Familia — sin fórmula actuarial, sin tabla de mortalidad, sin distinción de beneficiario. `CivilIndemnityScheduler` (`app/engine/temporal/schedulers/civil.py`) es código muerto: su docstring habla de "sentencias de Responsabilidad Civil Extracontractual" pero ninguna `AreaStrategy` lo usa, solo aparece en `tests/engine/temporal/test_civil.py` y `tests/casos/test_universal.py`.

Las 8 plantillas de Ediciones Sistematizadas Equidad que cubren este dominio (`X1.DAÑO-EMERGENTE.md`, `X2.LUCRO-CESANTE-VICTIMA-INCAPACITADO.md`, `X3.LUCRO-CESANTE-CONYUGE-E-HIJO.md`, `X4.LUCRO-CESANTE-PADRES.md`, `X5.LUCRO-CESANTE-PADRES-HIJO-MENOR-FALLECIDO.md`, `X6.LIQUIDACION-BENEFICIO-DEJADO-DE-PERCIBIR-COMO-FRUTO-CIVIL.md`, `X8.INDEMNIZACION-PERJUCIOS-OCASIONADOS-AL-PENSIONADO-FONDO-PRIVADO.md`, `X10.LUCRO-CESANTE-X BENEFICIO DEJADO DE PERCIBIR.md`) comparten un núcleo matemático (hoja `CalculosIndemnizacion` en X2-X5/X8/X10, hoja `PH` en X1/X6) que BASTIUM no tiene: una fórmula financiera de anualidad (`S = Ra × [(1+i)ⁿ-1]/i` para el periodo consolidado, `S = Ra × [(1+i)ⁿ-1]/[i(1+i)ⁿ]` para el periodo futuro, donde `i` es la tasa judicial mensual equivalente al 6% EA — 0,4867% nominal mensual, Art. 2232 C.C.), combinada con tablas de mortalidad de rentistas (Resolución 1555 de 2010 Superfinanciera, hoja `TablasMortalidad`, tabla separada por sexo, edad → años de expectativa de vida) para proyectar el periodo futuro.

**Código a reutilizar (ya existe, verificado):**
- `app/engine/indexation/smmlv.py` — tabla histórica SMMLV, la usan X2-X5 para la "Renta Actualizada" cuando el ingreso es el mínimo.
- `app/services/parametro_service.py` clave `CIVIL_ANNUAL_RATE` — el 6% EA del Art. 2232 C.C. ya es un parámetro versionado.
- `app/engine/indexation/ipc.py` (`IPCIndexation`) — el paso de indexación previo (`Ra = Índice_Final/Índice_Inicial × R`) es el mismo cálculo del Sprint 8/20.

**Código que NO existe y habría que construir desde cero:**
- Conversión de tasa EA a **mensual** (hoy solo existe `annual_to_daily` en `app/engine/interest/rate_conversion.py`).
- Fórmula financiera de anualidad (valor futuro y valor presente de renta), inexistente en cualquier forma en el motor.
- Tabla de mortalidad de rentistas (Resolución 1555/2010) por sexo/edad → años de expectativa de vida.
- Reglas de reparto por tipo de beneficiario: X3 usa 50%/cónyuge + 50%/hijo(s) (o 100% si solo se reclama para una parte) con 25% de descuento por "sostenimiento de la víctima"; X4/X5 usan 50%/padre + 50%/madre, cada uno con su propia expectativa de vida (tablas de mortalidad distintas por sexo); X5 además usa "años que le hacían falta a la víctima para 25" en vez de expectativa de vida de la víctima (hijo menor fallecido, no tenía ingreso propio, se usa SMMLV en vez de indexación IPC de un salario real).

**Decisión de diseño a tomar con el usuario antes de codificar (obligatorio, es una posible área nueva):**
1. ¿Esto se modela como una **7ª área de derecho** (`AreaDerecho.RESPONSABILIDAD_CIVIL` o similar) o como un **submodo dentro de CIVIL_FAMILIA** (reutilizando `DANO_EMERGENTE`/`LUCRO_CESANTE_CONSOLIDADO` pero dándoles un motor de cálculo propio en vez de tratarlos como capital plano)? Impacta el modelo de datos (`Obligacion`), la UI (`app/views/obligaciones.py`), y `AreaStrategy`/`AreaRegistry`.
2. ¿El despacho realmente litiga estos 6 tipos de indemnización (víctima incapacitado, cónyuge e hijo, padres, padres de hijo menor fallecido, pensionado de fondo privado, beneficio dejado de percibir), o solo un subconjunto? Construir las 6 variantes de reparto de beneficiario de una sola vez es un esfuerzo grande — conviene priorizar por uso real.
3. ¿Confirma el despacho que la tasa judicial a usar sigue siendo el mismo parámetro `CIVIL_ANNUAL_RATE` (6% EA, Art. 2232 C.C.) ya usado en Civil/Familia, o hay una tasa distinta para este dominio?
4. La tabla de mortalidad capturada en las plantillas (edades 15 en adelante, ver `X2.LUCRO-CESANTE-VICTIMA-INCAPACITADO.md` hoja `TablasMortalidad`) necesita transcribirse completa (no se leyó hasta el límite superior de edad) — ver pregunta nueva más abajo.

**Alcance explícitamente excluido de este sprint:** ninguna línea de código de cálculo — este sprint es solo la conversación de diseño (`superpowers:brainstorming`) y, si se aprueba, el esqueleto de arquitectura (modelo de datos, wiring de área/estrategia) sin las fórmulas de negocio, que quedan para Sprint 98/99/Sprint 100.

**Definición de Hecho:**
- Decisión documentada en `Preguntas-Para-Abogado-Respondidas.md` sobre área nueva vs. submodo de Civil/Familia, alcance real (qué variantes construir), y confirmación de tasa/tabla de mortalidad.
- Si se aprueba, esqueleto de `AreaStrategy`/modelo de datos creado y testeado, sin fórmulas de negocio todavía.
- Suite completa en verde.

**Sigue bloqueado, avance parcial (2026-08-23):** el despacho respondió (22/08/2026, ver
`Preguntas-Para-Abogado-Respondidas.md`, "Sprint 97"), pero **no contestó la pregunta de arquitectura**
(séptima área de derecho vs. submodo de Civil/Familia, ni cuáles de las 6 variantes de reparto de
beneficiario usa realmente el despacho) — en su lugar, adelantó las fórmulas matemáticas que el propio sprint
había marcado explícitamente fuera de alcance ("ninguna línea de código de cálculo... queda para Sprint
98/99/100"). Dado que las dos fórmulas de anualidad (Consolidado/Futuro) y la regla de interpolación de
edades sí quedaron completa y precisamente especificadas, se implementaron como funciones aisladas (mismo
patrón que Sprints 70/82/91/94): `app/engine/civil/lucro_cesante_actuarial.py`
(`calcular_lucro_cesante_consolidado`, `calcular_lucro_cesante_futuro`,
`interpolar_expectativa_vida_rentista`), con 15 tests
(`tests/engine/civil/test_lucro_cesante_actuarial.py`). Deliberadamente **sin** wiring a ningún
`AreaStrategy`/modelo de datos (la decisión de arquitectura sigue sin resolver) y **sin** la tabla de
mortalidad hardcodeada (la que trajo la respuesta viene truncada — ver Sprint 98). La pregunta de
arquitectura se reformula como seguimiento en `Preguntas-Para-Abogado-Abiertas.md`, "Sprint 97
(seguimiento)". Suite completa en verde (1589 tests) y `ruff check .` limpio antes de mergear.

**Decisión del usuario (2026-08-25):** confirma que este sprint bloquea a los Sprints 99 y 100 (ambos
"Depende de: Sprint 97"), así que ninguno de los dos se puede programar hasta que el despacho conteste la
decisión de arquitectura. Se agregó un punto (d) a la pregunta de seguimiento sobre la doctrina de "fruto
civil" del Sprint 100, para no tener que volver a preguntar por separado.

---

## Sprint 98 — Motor actuarial de lucro cesante (fórmula Baremo judicial + tablas de mortalidad Resolución 1555/2010) 🔵 Bloqueado — faltan datos

**Actualización 2026-12-09:** arquitectura decidida en el Sprint 97 (dentro de Civil). Además de la validación de la
tabla de inválidos (#29), falta la tabla completa de rentistas (válidos) de la Resolución 1555 de 2010, que no está
en el repositorio.

**Actualización 2026-11-29:** el despacho respondió el 27/11/2026 (Preguntas Respondidas). Plan de implementación: Sprint 131, bloque K (mortalidad de inválidos).

**Actualización 2026-11-19 (Sprint 119):** Faltan las tablas completas de mortalidad de inválidos (hombres y mujeres) de la Superfinanciera; solicitadas al despacho.

**Prioridad sugerida:** Alta una vez resuelto Sprint 97 — es el núcleo matemático compartido por 6 de las 8 plantillas del dominio.

**Depende de:** Sprint 97 (decisión de arquitectura).

**Contexto:** X2 (`X2.LUCRO-CESANTE-VICTIMA-INCAPACITADO.md`, hoja `CalculosIndemnizacion`), X3 (`X3.LUCRO-CESANTE-CONYUGE-E-HIJO.md`), X4 (`X4.LUCRO-CESANTE-PADRES.md`), X5 (`X5.LUCRO-CESANTE-PADRES-HIJO-MENOR-FALLECIDO.md`), X8 (`X8.INDEMNIZACION-PERJUCIOS-OCASIONADOS-AL-PENSIONADO-FONDO-PRIVADO.md`) y X10 (`X10.LUCRO-CESANTE-X BENEFICIO DEJADO DE PERCIBIR.md`) comparten literalmente la misma metodología documentada en su hoja `CalculosIndemnizacion` (texto idéntico en las 6 plantillas, filas ~36-38 de X2/X8):

1. Indexar la renta histórica: `Ra = (IPC_Final / IPC_Inicial) × R`, más 25% de prestaciones sociales (cuando aplica ingreso laboral).
2. Periodo consolidado (debido): `S = Ra × [(1+i)ⁿ - 1] / i`, con `i` = interés judicial mensual (6% EA convertido a nominal mensual, 0,4867%, `TNA = [(1+TEA)^(1/12) - 1] × 12`) y `n` = meses desde el hecho dañoso hasta la fecha de tasación.
3. Periodo futuro (anticipado): `S = Ra × [(1+i)ⁿ - 1] / [i(1+i)ⁿ]`, con `n` = meses desde la tasación hasta el fin de la expectativa de vida de la víctima, tomada de la tabla de mortalidad de rentistas (Resolución 1555 de 2010 Superfinanciera, hoja `TablasMortalidad`: columnas Edad/Años esperados, separadas por sexo — vista hasta edad 38 en la lectura, la tabla completa no se transcribió).
4. Total = Indemnización consolidada + Indemnización futura.

Verificado con grep: **ninguna de estas piezas existe hoy** en `app/`. No hay conversión EA→mensual (solo EA→diaria en `app/engine/interest/rate_conversion.py`), no hay fórmula de anualidad/valor presente de renta en ningún módulo, y no hay tabla de mortalidad en ningún archivo de `app/` o `database/`.

Diferencias entre las 6 variantes (todas reutilizan el mismo núcleo de arriba, cambia solo el reparto):
- **X2** (víctima incapacitada): un solo beneficiario, aplica `% pérdida de capacidad laboral` sobre la renta actualizada.
- **X3** (cónyuge e hijos): si se reclama para ambos, reparto 50%/50%; si solo una parte, 100%; a la renta actualizada se le resta 25% por "sostenimiento de la víctima" antes de repartir.
- **X4** (padres, víctima adulta fallecida): reparto 50% padre/50% madre, cada uno con su propia expectativa de vida (tabla de mortalidad por sexo).
- **X5** (padres, hijo menor fallecido): en vez de expectativa de vida de la víctima, usa "años que le hacían falta a la víctima para cumplir 25" para fijar la fecha de liquidación; como el menor no tenía ingreso propio, usa la tabla SMMLV en vez de un salario indexado por IPC.
- **X8** (pensionado, fondo privado): la "renta" no es un salario sino la diferencia entre la mesada calculada para RPM y para RAI ("Diferencia entre mesadas... constituye la Renta sobre la cual se reclama la indemnización"), citando la Sentencia SL373-2021 CSJ Sala Laboral.
- **X10** (beneficio dejado de percibir): mismo núcleo, sin verificar en detalle el reparto específico — pendiente de lectura completa antes de codificar.

**Decisión de diseño a tomar con el usuario antes de codificar:** confirmar (a) que el despacho usa exactamente esta fórmula financiera y no otra variante jurisprudencial del lucro cesante; (b) qué variantes de beneficiario priorizar (¿construir las 6 de una vez o empezar por X2, la más simple, y extender?); (c) la tabla de mortalidad completa (ver pregunta nueva); (d) si el 25% de prestaciones sociales y el 25% de sostenimiento de la víctima son porcentajes fijos legales o parametrizables caso a caso.

**Definición de Hecho:**
- Módulo de conversión EA→mensual, con test que reproduce `0,4867%` a partir de `6%` EA.
- Módulo de anualidad (consolidada y futura) con test contra al menos un ejemplo numérico manual verificado independientemente (ninguna plantilla trae el ejemplo resuelto — todas las hojas leídas tenían las celdas de resultado en cero/vacías, así que el ejemplo de verificación no puede salir de las plantillas mismas).
- Tabla de mortalidad cargada y con lookup por sexo/edad, con test de al menos 3 edades contra la fuente oficial (Resolución 1555/2010 Superfinanciera).
- Al menos la variante X2 (víctima incapacitado) implementada y testeada end-to-end.
- Suite completa en verde.

**Sigue bloqueado (2026-08-23):** el despacho respondió (22/08/2026, ver
`Preguntas-Para-Abogado-Respondidas.md`, "Sprint 98") con el mismo contenido que ya llegó bajo la pregunta
del Sprint 97 (misma ronda de respuestas) — las dos fórmulas de anualidad, ya implementadas de forma aislada
en el Sprint 97 (`app/engine/civil/lucro_cesante_actuarial.py`). La tabla de mortalidad completa que pedía
específicamente este sprint **sigue sin llegar completa**: la parte con datos reales (hombres_validos/
mujeres_validas completas, hombres_invalidos truncada, mujeres_invalidas ausente) llegó bajo la respuesta del
Sprint 97, no bajo esta. No se implementó código adicional (el núcleo matemático ya está cubierto por el
Sprint 97; falta la tabla completa y la decisión de arquitectura, de la que este sprint depende). No se
duplica la pregunta de seguimiento — ya quedó registrada como "Sprint 97 (seguimiento)" en
`Preguntas-Para-Abogado-Abiertas.md`, que cubre exactamente lo que falta aquí también (tabla de mortalidad
completa). Suite completa en verde (sin tocar código de producción).

---

## Sprint 99 — Daño emergente consolidado: ledger mensual de gastos indexados por concepto 📥 Backlog

**Actualización 2026-12-09:** el Sprint 97 ya decidió la arquitectura (dentro de Civil). El daño emergente es la
primera variante que se construye, después del esqueleto del #28. No usa tablas de mortalidad.

**Actualización 2026-12-01:** no espera respuesta del despacho: la pantalla de ledger ya la decidió el
responsable (2026-08-25); solo depende de la arquitectura del Sprint 98 (#29). Vuelve a Backlog (tarjeta #30).

**Prioridad sugerida:** Media — más simple que Sprint 98 (no usa fórmula de anualidad ni mortalidad), pero depende de la misma decisión de arquitectura.

**Depende de:** Sprint 97.

**Contexto:** `X1.DAÑO-EMERGENTE.md`, hoja `PH` (la hoja `IPC` es solo la tabla de índices, no la lógica). Estructura real (filas 21-24 en adelante): una tabla mensual con columnas `DESDE | HASTA | IPC Inicial | IPC Final | CONCEPTOS DE GASTOS | CAPITAL MENSUAL | INDEXACIÓN | CAPITAL INDEXADO` — cada mes es una línea independiente con su propio gasto y su propia indexación individual (`IPC_mes` hasta la fecha de corte), no un solo capital consolidado como hoy trata `DANO_EMERGENTE` en el motor genérico. La plantilla trae filas prellenadas para ~22 años de meses, todas vacías (sin datos reales, es la plantilla en blanco — no hay ejemplo numérico que verificar).

Esto es estructuralmente distinto de la etiqueta `DANO_EMERGENTE` actual (`app/core/constants.py`), que trata todo como un único evento de capital en una fecha. Aquí cada "concepto de gasto" (ej. gastos médicos de enero, de febrero, etc.) es una entrada independiente con su propia fecha de causación y su propia indexación IPC desde esa fecha — en la práctica, esto **podría** lograrse hoy creando N obligaciones `PUNTUAL` (una por mes/gasto) con `aplica_indexacion_ipc=True`, sin necesidad de motor nuevo — solo falta confirmar si eso reproduce el resultado exacto de la plantilla, y si hace falta una UI dedicada (ledger mensual) en vez de obligar al abogado a crear N obligaciones sueltas.

**Decisión de diseño a tomar con el usuario antes de codificar:** (a) ¿la reconstrucción vía N obligaciones `PUNTUAL` independientes (ya soportado por el motor genérico) es aceptable, o el despacho necesita una UI de ledger mensual de un solo formulario, como en la plantilla? (b) ¿hace falta capturar el "concepto de gasto" como texto libre por línea (ej. "medicamentos", "transporte") para el reporte final, o basta con el monto?

**Definición de Hecho:**
- Confirmado y testeado que N obligaciones `DANO_EMERGENTE` PUNTUAL con indexación IPC, una por mes de gasto, producen el mismo total que sumar manualmente la fórmula de la plantilla (`VA = VH × IPC_Final/IPC_Inicial` por línea).
- Si el despacho pide UI de ledger dedicada: formulario nuevo que genera esas N obligaciones desde una sola pantalla.
- Suite completa en verde.

**Decisión del usuario (2026-08-25):** quiere la pantalla de "ledger" dedicada (opción (b) de la decisión
de diseño), no obligaciones sueltas creadas una por una. Sigue condicionado a que se resuelva primero la
arquitectura del Sprint 97 (¿área nueva o submodo de Civil/Familia?), de la que este sprint depende.

---

## Sprint 123 — Integración por fases del parche de plataforma (API forense y gestor de casos) 📥 Backlog

**Actualización 2026-11-29:** el despacho respondió el 27/11/2026 (Preguntas Respondidas). Plan de implementación: Sprint 131, bloque P.

**Actualización 2026-12-09 — gestor de casos integrado, solo en demostración.** El equipo decidió el gestor
**dentro del repositorio**, en `app/gestor/` (ADR-010). La suite que entregó el despacho (PR #93) entró por fases:
núcleo y plataforma (#130); motor, casos, clientes, conocimiento y extracción (#132); documentos y verificador
(#133, #134); flujo de borradores (#136); vigilancia, calidad y armado del sistema (#137); interfaz web y lanzador
(#138, #139). Usa el calendario y los montos en letras de la aplicación (una sola pieza por función). Hoy solo abre
una carpeta de demostración con datos ficticios (`python -m app.gestor demo`) y no envía nada hacia afuera salvo la
consulta pública por radicado que autorizó el despacho (Sprint 123, P6).

Falta, en este orden:
1. **Bloque P del Sprint 131:** cifrado en reposo de la base del gestor y usuarios con contraseña y roles (esperan
   la respuesta del despacho: Preguntas Abiertas, Sprint 131, bloque P). Con esto se quita la restricción de
   demostración. ✅ Respaldos cifrados diarios con segunda copia y prueba de restauración trimestral (2026-12-09).
   ✅ Contraseñas e inicio de sesión por usuario, con bloqueo por intentos y bitácora a nombre de cada uno
   (2026-12-09). Faltan los permisos por rol y el cifrado en reposo, que esperan al despacho; luego el cierre:
   quitar la restricción de demostración cuando estén los respaldos configurados, los usuarios con contraseña y el
   equipo cifrado (si falta uno, el lanzador dice cuál).
2. **IA externa** (Gemini, Claude, compatibles con OpenAI), con seudonimización y presupuesto: solo después del
   punto 1. Tampoco entran antes el buzón judicial por IMAP ni los avisos por correo o Telegram.
3. **Despacho:** revisar el catálogo de 23 procesos (todos con `revisado_por_despacho: false`) y las plantillas
   base; probar la consulta de la Rama Judicial con un radicado propio (D1-2); responder el plazo de tutela
   (Preguntas Abiertas, Sprint 132), que el gestor no calcula mientras tanto.
4. **API `bastium_api/`** (fase 2 de la tabla, decisión #7): sigue pendiente, aparte del gestor.

**Tarjeta:** #64. **Bloqueado por:** decisiones del equipo (#7 capa API, gestor dentro del repo o externo, sello con firma real) y
respuestas del despacho (Sprint 118 preguntas 1, 3 y 6; Sprint 123 de Preguntas Abiertas si se adopta el gestor).

El parche del 17/11 trae un gestor de casos web local (`bastium/`, ~5.800 líneas, 208 pruebas) y una API FastAPI
con sello SHA-256 (`bastium_api/`). **No se puede aplicar tal cual:** está hecho sobre un `main` viejo y borraría
los Sprints 79, 95, 100 y 104, y su calendario propio cambia plazos (vacancia al 10 de enero, sin Chiquinquirá).
Detalle completo, pruebas y riesgos en [REVISION_PLATAFORMA_2026-11-17.md](../historico/REVISION_PLATAFORMA_2026-11-17.md).

| Fase | Qué | Depende de | Esfuerzo |
|---|---|---|---|
| 0 | `.gitignore`, `calculator.py`, `radicado.py` | — | ✅ Hecho en el Sprint 122 |
| 1 | Cortar la dependencia del motor con SQLAlchemy/`holidays` (Sprint 104) sin cambiar cifras | — | ✅ Hecho en el Sprint 130 |
| 2 | API `bastium_api/` con el redondeo del escritorio por defecto | Decisión #7 + fase 1 | 2-3 días |
| 3 | Gestor usando `CalendarUtils` | Decisión del equipo + fase 2 | ✅ En `app/gestor/` (PR #130 a #139), solo demostración hasta el bloque P |
| 4 | Calendario propio en vez de `holidays` | Despacho (Sprint 118: 1, 2, 6) | 2 días |
| 5 | Redondeo exacto por período por defecto | Despacho (Sprint 118: 3) | 2-3 días |

**Decisiones abiertas** (paleta, API/gestor, sello, publicación del PDF maestro): Preguntas Abiertas, Sprint 124.

**Siguiente paso:** el bloque P del Sprint 131 para el gestor; la API (fase 2) espera la decisión #7.

---

## Sprint 131 — Respuestas del despacho del 27/11/2026: plan de implementación 🔍 En revisión

**Origen:** el 27/11/2026 el despacho respondió las preguntas abiertas de los Sprints 18, 79, 97/98, 118, 119, 120,
121, 122, 123, 124 y 129 (texto completo en `Preguntas-Para-Abogado-Respondidas.md`). Cinco puntos se contradicen y se
repreguntaron (Preguntas Abiertas, Sprint 131; tarjeta #87); mientras tanto, esos cinco mantienen el comportamiento actual.

**Actualización 2026-12-02:** el despacho respondió las repreguntas 1 a 5 el 29/11/2026 (Preguntas Respondidas,
Sprint 131): costas primero por defecto (C), el 6 % civil sí se suma a la indexación pero los moratorios laborales,
pensionales y comerciales no (M), Chiquinquirá se mantiene (D), decretos del auxilio de transporte (F) y días reales
sobre 365 para tasas efectivas anuales (O). Solo queda abierta la P6 (`modo_cierre_plazo`, bloque D). El despacho
pidió además, para después del Sprint 131: pantalla de carga sin consola, separadores de miles al escribir, cifra en
letras y la plataforma por fases (detalle en la misma respuesta).

**Regla para todo este plan** (pedida por el despacho): ninguna tabla legal se carga sin prueba que compare cada celda
con la fuente oficial; los cambios que mueven cifras regeneran los valores de oro y dejan el diff documentado; cada
alternativa queda como parámetro con valor por defecto visible en el documento.

| # | Bloque | Qué cambia | ¿Mueve cifras? | Depende de | Tarjeta |
|---|---|---|---|---|---|
| A | **Formato colombiano** (129) — ✅ Hecho (PR #90) | `$1.500.000,00`, `−$1.500.000,00`, `6,00 %` con espacio duro, en pantalla, PDF y Word (`app/core/formato.py`); tasas técnicas largas con 10 decimales solo en el anexo de parámetros | No (solo presentación) | — | #79 |
| B | **Redondeo una vez por tramo** (118 P3) — ✅ Hecho (PR #99) | `EXACTA_POR_PERIODO` pasa a ser el valor por defecto; `LEGADA_DIARIA_REDONDEADA` solo para reproducir documentos viejos, marcada en el dictamen | **Sí, todas** (centavos) | — | #9 |
| C | **Imputación de abonos** (79, 118) | Civil/Comercial/Laboral/Pensional/Sancionatorio: costas → intereses → capital con su indexación (la indexación deja de ir antes que los intereses); Tributario proporcional (art. 804 E.T.) al período indicado o al más antiguo; se elimina "sanciones → intereses → impuesto"; perfiles `orden_imputacion` CIVIL/TRIBUTARIO | **Sí** (toda liquidación con abonos e indexación) | — (respondida el 29/11/2026: costas primero **por defecto**) | #15 |
| D | **Calendario y plazos** (79, 118, 123) — 🟡 partes 1 a 5 hechas (PR #92, #94, #95, #96 y #97); lo que falta, 🔵 bloqueado a la espera del despacho (repregunta 131 P6, PR #98) | Vacancia hasta el **10** de enero; `PerfilCalendario` (JUDICIAL_ORDINARIO, TUTELA, HABEAS_CORPUS, ADMINISTRATIVO, PENAL, MERCANTIL_CONVENCIONAL) por actuación; plazos en días calendario que vencen en inhábil pasan al hábil; notificación Ley 2213 art. 8 con acuse (C-420/2020); `ley_aplicable(fecha_inicio_termino)`; `fecha_vigencia_cpt = 06/04/2026`; `borde_suspension`; `modo_cierre_plazo`; `calcular_vencimiento` con trazabilidad | **Sí** (plazos) | Repregunta 131 P6 (`modo_cierre_plazo`); la P3 se respondió el 29/11/2026: Chiquinquirá se mantiene | #8, #12 |
| E | **Pagos anticipados** (118 P4) — ✅ motor (PR #100) y captura en pantalla (PR #112) | `pago_anticipado_modo = IMPUTAR` por defecto (a la cuota más próxima); alerta de posible perjuicio en mutuo con intereses pactados | **Sí** (casos con pagos anticipados) | — | #11 |
| F | **Laboral** (118, 119, 121, 122) — 🟡 partes 1 a 9 hechas (PR #102, #108, #116, #121, #126, #131, #160, #161 y #162) | Factores festivos 2,00/2,50 antes del 1-jul-2025 y fórmula por recargo (quitar entrada manual); horas extra en la base de cesantías, prima e indemnizaciones (no en vacaciones), sin indicador de habitualidad; auxilio doméstico: `tope_auxilio_base` (DEVENGADO_MES por defecto), aplica también a salario mensual, no entra en vacaciones; horas mensuales 235/230/220/210 (Ley 2101); jornada nocturna desde 7 p. m. (25/12/2025); aportes pensión/salud por período (2003–2008+); prescripción laboral de la Ley 2452 (3 años; fuero sindical 1 año; estabilidad reforzada 2 años) | **Sí** (Laboral) | — (respondida el 29/11/2026: Decreto 1573 de 2024 para 2025 y Decreto 1470 de 2025 para 2026) | #80 |
| G | **Tributario: suspensión del art. 634 par. 2** (120 P1, 121 P4) — ✅ Hecho (PR #109) | Intereses hasta el mes 24 inclusive, suspendidos hasta la ejecutoria inclusive; demanda sin sentencia = "suspensión en curso"; ejecutoria estimada según CPACA/CGP (tabla de la respuesta); sin "11 días" | **Sí** (Tributario) | — | #81 |
| H | **Retroactivo pensional** (118, 120 P2) — 🟡 motor hecho (PR #110); falta en pantalla, 🔵 bloqueado a la espera del despacho (Preguntas Abiertas, Sprint 131, bloque H) | `modo_tasa_art141` (VIGENTE_AL_PAGO por defecto, POR_PERIODO alterno visible); mora desde 4 meses (Ley 797) o 2 meses (Ley 717); reajuste por IPC con piso del SMMLV; 13/14 mesadas (A.L. 01/2005) | **Sí** (Pensional) | — | #82 |
| I | **Agencias en derecho** (18) | Override manual con alerta no bloqueante; rango [mín, máx] (nunca un punto) sin porcentaje del juez; numeral 11 del PCSJA25-12355 con tope de 6 SMMLV; ejecutivos según sentido de la sentencia; disparadores por oposición; transcribir el art. 5 del PSAA16-10554 a `tarifas.csv` con prueba por fila (hasta entonces esas filas bloquean); `fecha_corte_tarifa` | **Sí** (sugerencias de agencias) | Transcripción por una persona | #49 |
| J | **Fruto civil** (120 P5, 121 P2) — 🟡 motor hecho (PR #111); falta en la estrategia Civil y en pantalla | `modo_buena_fe_frutos` (buena fe desde la contestación; mala fe desde el inicio de la posesión); gastos ordinarios, expensas y mejoras según arts. 964-966; costas sobre el total de frutos con `base_costas_frutos` alterno | **Sí** (Civil) | — | #83 |
| K | **Cálculo actuarial y mortalidad de inválidos** (97/98, 120 P3) | Transcribir con doble digitación la tabla de inválidos de la Resolución 0585 de 1994 (hombres y mujeres) y la fórmula literal del Decreto 1296 de 2022; PR entra desde la resolución; prueba contra un ejemplo oficial de Colpensiones/UGPP; bloqueo con alerta mientras falten las tablas; la tabla FAC1/SMN anterior no se acepta | **Sí** (cuando se habilite) | Tabla extraída en `docs/datos/mortalidad_invalidos_res0585_1994.csv` (PR #119); falta que el despacho valide la extracción en lugar de la doble digitación | #29 |
| L | **Identidad en documentos** (122, 124) | Gráficas del juzgado: tinta #18181B sobre hueso #FAF9F6, sin trazo a mano, tabla de datos al pie, sin ejes truncados; semáforo de estado del cálculo (Verificado / Revise advertencias / Dato faltante); borgoña #AE1C21 en documentos; ladrillo #C82E2E solo en acentos grandes de la interfaz; "huella de verificación" (no "sello") | No | — | #65 |
| M | **Vistas con/sin indexación** (120 P8) — 🟡 parte 1 hecha (PR #167): regla y avisos en Laboral, Comercial y Civil; falta Pensional y la suma por orden expresa | Dos vistas no sumables con banner; `permitir_suma_indexacion_intereses` | Depende | — (respondida el 29/11/2026: no se suman en laboral, pensional y comercial; el 6 % civil sí, sobre el capital indexado) | #84 |
| N | **Módulos Z.AI aprobados** (122 P3) — 🟡 partes 1 y 2 hechas (PR #168 y #172): piso de incapacidades en Laboral, motores de salario integral y prescripción tributaria, y cobro coactivo (5 años) como tipo de proceso en Tributario; falta la pantalla del salario integral y la captura de interrupciones | Salario integral (piso 13 SMMLV), prescripción tributaria (art. 817 E.T., 5 años con interrupciones), incapacidad con piso del salario mínimo diario (Ley 100 art. 227), cesantías e intereses (Ley 50/1990, Ley 52/1975). Retención en la fuente: fuera de alcance | **Sí** (nuevos cálculos) | — | #85 |
| O | **Tasas pactadas** (119 P5) | `forma_tasa = EFECTIVA_ANUAL / NOMINAL_PERIODO / SIMPLE_MENSUAL` respetando lo pactado | **Sí** (Comercial) | — (respondida el 29/11/2026: días reales sobre 365, `base_dias_ea = REALES_365`) | #86 |
| P | **Plataforma** (123, 124) | Se adoptan la API FastAPI (`/v1/...`, el motor sigue como biblioteca) y el gestor de casos **dentro del repositorio** (monolito modular, SQLite → PostgreSQL si hay concurrencia; cifrado en reposo, roles, bitácora inmodificable, respaldos diarios cifrados con prueba de restauración trimestral; conflicto de interés con advertencia sin bloquear; vigilancia de la Rama sin extracción masiva con credenciales) | No (capa nueva) | Fases 2-5 del Sprint 123 | #64, #7 |
| Q | **Otros criterios confirmados** | Título ejecutivo como lista de verificación (fecha_exigibilidad, fecha_ejecutoria si es sentencia, valor_liquido obligatorios); catálogo de procesos como tabla de datos; Suma Única ignora la tasa pactada con nota; mes comercial 30E/360 en el tramo a tramo con sensibilidad en 365; contrato realidad con `tope_decreto_0320` reajustable (53 %/38 %, nivel territorial); Ley 797 desde el 29/01/2003 e invalidez por la Ley 860/2003 desde el 26/12/2003; PDF maestro publicado solo en canales propios | Varios | — | — |

**Orden sugerido:** A (no mueve cifras, rápido) → B y C juntos (regeneran los mismos valores de oro) → D y E → F, G, H,
J, N por área → I y K cuando estén las transcripciones → L y M → P (plataforma).

**Bloque A — ✅ Hecho (2026-11-30, PR #90, tarjeta #79):**
- `app/core/formato.py`: `formatear_moneda` → `$1.500.000,00` (siempre dos decimales; negativos `−$1.500.000,00` con
  el signo menos U+2212) y `formatear_porcentaje` → `6,00 %` (espacio duro U+00A0 antes del signo). Redondeo
  `ROUND_HALF_UP` explícito, como desde el Sprint 129. Nueva `formatear_tasa_tecnica` (diez decimales,
  `0,4867550565 %`) para el anexo de parámetros.
- Se reemplazaron los formateos sueltos (`f"${x:,.2f}"`, `{x}%`) por esas funciones en: tabla y totales del PDF,
  memoriales (diferencia del recálculo), recálculo histórico, etiquetas de eventos (base laboral, fruto civil,
  incapacidades, horas extra), avisos de sobrepago (abonos y descuentos), pago por rango, mensajes de error de costas
  y de tope de honorarios, aviso de Suma Única y `Money`/`Rate`/`Percentage.__str__`.
- Solo presentación: ninguna cifra cambia. Pruebas: `tests/core/test_formato.py` ampliada y aserciones de texto
  ajustadas al nuevo formato; suite completa en verde (2117) y `ruff` limpio.
- **Queda pendiente (menor):** cablear `formatear_tasa_tecnica` cuando el anexo de parámetros muestre tasas técnicas;
  tres textos aún con el formato anterior: la fuente de tasa del ajuste de usura (`area_strategy/`, "Tope de usura
  vigente: …%", hoy no se muestra en pantalla ni en los documentos), ~~la etiqueta de las gráficas (`charts.py`,
  `(40%)` sin espacio duro)~~ (módulo eliminado el 08/12/2026: las gráficas nuevas usan `formatear_porcentaje`) y el signo del recálculo histórico (`recalculo_historico.py`, guion `-` en vez de `−`).

**Bloque B — ✅ Hecho (2026-11-30, PR #99, tarjeta #9):**
- `PoliticaCausacion.EXACTA_POR_PERIODO` pasa a ser el valor por defecto en `LiquidationCore`
  (`app/engine/liquidation/engine.py`) y en `UniversalLiquidationService` (`app/services/motor_universal.py`): el
  interés de cada tramo entre eventos suma `capital × tasa diaria` con la tasa completa (sin cuantizar a 12 decimales)
  y se redondea **una sola vez por tramo**, a centavos con `ROUND_HALF_UP`. `LEGADA_DIARIA_REDONDEADA` (redondeo de
  cada día) queda solo para reproducir documentos viejos y no se ofrece en ninguna pantalla. Fuente: respuesta del
  despacho del 27/11/2026, Sprint 118 P3 ("no existe norma que ordene redondear por día").
- Cifras (`cambia-cifras`): todas las liquidaciones con interés pueden variar centavos (hasta unos pesos en capitales
  grandes). Valores de referencia, cada uno fijado por su prueba:

  | Caso | Prueba | Antes | Después |
  |---|---|---|---|
  | 10.000.000 al 6 % durante 366 días | `tests/engine/liquidation/test_politica_causacion.py` (cálculo manual) | 601.645,44 | 601.643,84 |
  | Civil 1.000.000, 6 % lineal, 548 días (interés) | `test_civil_familia_suma_unica_activa_interes_es_mayor_que_legado` | 90.080,24 | 90.082,19 |
  | Civil, mismo caso con indexación (saldo final) | `tests/views/test_liquidaciones.py` | 1.157.592,66 | 1.157.595,10 |
  | Comercial 1.000.000, 6 % EA, 19 días (interés) | `test_sin_mora_usa_solo_tasa_remuneratoria` | 3.033,35 | 3.033,42 |
  | Crédito indexado 50 millones 2010–2025 (interés, opción A) | `test_pdf_pagina_69_ejemplo_credito_indexado_50_millones_2010_a_2025` | 91.641.699,21 | 91.641.717,47 |
  | Mismo caso, vista legada (interés) | ídem | 45.032.887,22 | 45.032.876,71 |
  | Tope de usura plena 100 millones (interés) | `test_impuesto_con_mora_mayor_a_3_anios_indexa_y_topa_al_interes_de_usura_plena` | 140.031.700,20 | 140.031.700,13 |
  | Dos obligaciones de daño emergente (interés) | `test_civil_familia_suma_unica_mezclada_liquida_cada_obligacion_con_su_criterio` | 140.699,00 | 140.702,42 |
  | **Radicado 2224** — intereses | `test_sprint76_radicado_2224_reproduce_el_gran_total_con_la_opcion_a` | 422.866,16 | 422.840,23 |
  | **Radicado 2224** — Gran Total | ídem | 8.002.521,44 | 8.002.495,51 (−25,93) |

  El Excel del despacho para el Radicado 2224 da $7.999.230,14; la diferencia restante viene de que el Excel aproxima
  el interés mes a mes con un 0,50 % fijo y redondea el reajuste del SMMLV (ver Sprint 76).
- Pruebas: `tests/engine/liquidation/test_politica_causacion.py` (el valor por defecto es la política exacta en el núcleo y
  en el motor universal) y valores de oro actualizados en `tests/services`, `tests/family` (hoy `tests/casos`) y `tests/views`, cada uno
  con el valor anterior en comentario; suite completa en verde (2145), CI en verde en 3.13, 3.14 y 3.15 y `ruff`
  limpio. Reproducido en la revisión: 10.000.000 al 6 % durante 366 días con el motor por defecto da 601.643,84
  (`10.000.000 × 0,06 × 366 / 365`).
- **Queda pendiente (menor):** la marca en el dictamen cuando se use la política legada, que pidió el despacho; hoy la
  política legada no está disponible en ninguna pantalla, así que ningún documento la usa.

**Bloque D, parte 1 — ✅ Hecho (2026-11-30, PR #92, tarjeta #8 sigue abierta):**
- Vacancia judicial de fin de año: del 20 de diciembre al **10 de enero** inclusive (antes hasta el 11). El 11 de
  enero es hábil salvo fin de semana o festivo. Fuente: Ley 31 de 1971 art. 1 lit. b; respuesta del despacho del
  27/11/2026 (Sprint 118 P1), que corrige la del Sprint 6.
- Nuevo `PerfilCalendario` en `app/engine/temporal/calendar.py` con sus reglas como datos (`REGLAS_POR_PERFIL`):
  `JUDICIAL_ORDINARIO` (por defecto: excluye fines de semana, festivos, vacancia y Semana Santa), `TUTELA` y
  `HABEAS_CORPUS` (todos los días son hábiles, Decreto 2591/1991 art. 1) y `ADMINISTRATIVO` (sin vacancia judicial
  ni Semana Santa). Se pasa opcionalmente a `es_dia_habil`, `sumar_dias_habiles`, `dias_habiles_entre` y
  `vencimiento_calendario`; sin indicarlo, el comportamiento es el ordinario. Respuesta del 27/11/2026, Sprint 118 P6.
- Cifras (`cambia-cifras`, solo plazos, ningún monto): 5 días hábiles desde el 05/01/2028 vencen el 17/01/2028 (antes
  18/01); un mes desde el 03/12/2027 vence el 11/01/2028 (antes 12/01); el 11/01/2024 pasa a ser hábil. Solo cambian
  los años en que el 11 de enero cae entre semana y no es festivo.
- Pruebas: `tests/engine/temporal/test_calendar.py` ampliada (vacancia y perfiles); suite completa en verde (2124) y `ruff`
  limpio.
- Lo que faltaba de esta parte se completó en la parte 2 (abajo).

**Bloque D, parte 2 — ✅ Hecho (2026-11-30, PR #94, tarjeta #8 sigue abierta):**
- Nuevo perfil `PerfilCalendario.MERCANTIL_CONVENCIONAL`: el término convencional cuenta todos los días (días comunes)
  y, si el último cae en fin de semana o festivo, pasa al primer día hábil; no aplica vacancia judicial ni Semana
  Santa. La regla vive como dato en `REGLAS_POR_PERFIL` (nuevo campo `cuenta_dias_comunes`). Fuente: Ley 4/1913
  art. 62; C.Co. art. 829; respuesta del despacho del 27/11/2026, Sprint 79 P2 y P5.
- Nuevo `CalendarUtils.calcular_vencimiento(inicio, cantidad, unidad, perfil)` con `UnidadPlazo` (`DIAS_HABILES`,
  `DIAS_CALENDARIO`, `MESES`, `ANIOS`). Devuelve un `Vencimiento` con la fecha y la trazabilidad: cada día saltado
  (`DiaSaltado`) con su motivo (fin de semana, festivo, vacancia judicial, Semana Santa). Días calendario, meses y
  años se cuentan por calendario (tope de fin de mes) y, si el último día es inhábil, pasan al primer hábil del perfil.
- Ninguna cifra cambia: la función es nueva y todavía no la usan los cálculos ni las pantallas. Ejemplos
  reproducidos en la revisión: 5 días hábiles desde el 05/01/2028 vencen el 17/01/2028 (saltos: 06-07/01 vacancia,
  08-09/01 fin de semana, 10/01 festivo, 15-16/01 fin de semana); 5 días convencionales mercantiles desde el
  02/03/2026 vencen el 09/03/2026 (el 07/03 es sábado).
- Pruebas: `tests/engine/temporal/test_calendar.py` (6 nuevas: perfil mercantil, trazabilidad, meses en vacancia, años y
  días calendario, cantidad no positiva); CI en verde en 3.13, 3.14 y 3.15 y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 3 (abajo).

**Bloque D, parte 3 — ✅ Hecho (2026-11-30, PR #95, tarjeta #8 sigue abierta):**
- Nuevo `app/engine/temporal/ley_aplicable.py` con `ley_aplicable(fecha_inicio_termino, fecha_vigencia_cpt)`: fija la
  ley procesal laboral de un término en la fecha en que empezó a correr (`LeyProcesalLaboral.CPT_ANTERIOR` o
  `NUEVO_CPT`). Parámetro `FECHA_VIGENCIA_CPT = 06/04/2026` (anuncio de la Rama Judicial; otras fuentes citan el 2 de
  abril, a cotejar con el Diario Oficial). Si el término empezó antes, devuelve la alerta "Término iniciado antes de la
  vigencia del nuevo Código Procesal del Trabajo: se aplica la ley vigente al iniciar el término". Fuente: art. 624
  CGP (art. 40 Ley 153 de 1887) y art. 330 de la Ley 2452 de 2025; respuesta del despacho del 27/11/2026, Sprint 79
  P3.
- Ninguna cifra cambia: la función es nueva y todavía no la usan los cálculos ni las pantallas. Ejemplo reproducido
  en la revisión: el 05/04/2026 da `CPT_ANTERIOR` con la alerta; el 06/04/2026 da `NUEVO_CPT` sin alerta.
- Pruebas: `tests/engine/temporal/test_ley_aplicable.py` (4 nuevas); suite completa en verde (2134), CI en verde en 3.13,
  3.14 y 3.15 y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 4 (abajo).

**Bloque D, parte 4 — ✅ Hecho (2026-11-30, PR #96, tarjetas #8 y #12 siguen abiertas):**
- Nuevo `app/engine/temporal/notificacion.py` con `notificar_por_mensaje_de_datos(fecha_envio, fecha_acuse, perfil)`:
  fecha en que se entiende notificado un mensaje de datos y fecha en que empieza el término (art. 8 inc. 3 de la Ley
  2213 de 2022; C-420 de 2020; respuesta del despacho del 27/11/2026, Sprint 118 P5). El día del envío no cuenta;
  `notificada = envío + 2 días hábiles` (si el envío es inhábil, desde el siguiente hábil). Sin acuse,
  `inicio_termino = notificada + 1 día hábil` con las alertas "Sin constancia de acuse o acceso…" y "Notificación no
  acreditada (C-420/2020)"; con acuse, el primer hábil después de `max(notificada, fecha_acuse)`, sin alertas. Un
  acuse anterior al envío se rechaza. Usa `CalendarUtils.sumar_dias_habiles`, así que respeta festivos, vacancia y el
  perfil de calendario.
- Ninguna cifra cambia: la función es nueva y todavía no la usan los cálculos ni las pantallas. Ejemplo reproducido
  en la revisión: envío el 02/03/2026 sin acuse → notificada el 04/03 y el término empieza el 05/03, con las dos
  alertas; con acuse el 09/03/2026 → el término empieza el 10/03, sin alertas.
- Pruebas: `tests/engine/temporal/test_notificacion_mensaje_datos.py` (7 nuevas); suite completa en verde (2141), CI en
  verde en 3.13, 3.14 y 3.15 y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 5 (abajo).

**Bloque D, parte 5 — ✅ Hecho (2026-11-30, PR #97, tarjeta #8 sigue abierta):**
- Nuevo `PerfilCalendario.PENAL` en la lista cerrada de perfiles. El despacho pidió no calcular automáticamente los
  plazos penales (algunos despachos penales y de menores están exceptuados de la vacancia) y elegir el perfil por
  despacho; por eso `es_dia_habil`, `sumar_dias_habiles`, `dias_habiles_entre`, `vencimiento_calendario` y
  `calcular_vencimiento` lanzan `PerfilPorDespachoError` (subclase de `ValueError`) con el perfil `PENAL`, en lugar de
  dar una fecha que podría estar mal. La regla vive como dato (`requiere_perfil_por_despacho` en `ReglasPerfil`), sin
  ramas especiales por perfil. Fuente: respuesta del despacho del 27/11/2026, Sprint 118 P5/P6 (fila PENAL); Ley
  31/1971 art. 1; Ley 270/1996.
- `modo_cierre_plazo` no se implementó: la respuesta solo dice que es un parámetro (art. 59 Ley 4/1913 frente a la
  doctrina del proceso civil) sin definir sus valores ni el valor por defecto.
- Ninguna cifra cambia: el perfil es nuevo y no lo usa ningún cálculo ni pantalla; los demás perfiles se comportan
  igual. Ejemplo reproducido en la revisión: `sumar_dias_habiles(02/03/2026, 5, PENAL)` lanza el error que pide elegir
  el perfil por despacho; con el perfil ordinario sigue dando el 09/03/2026.
- Pruebas: `tests/engine/temporal/test_calendar.py` (3 nuevas); suite completa en verde (2144), CI en verde en 3.13, 3.14 y
  3.15 y `ruff` limpio.
- **Falta del bloque D:** `modo_cierre_plazo` (hay que definir sus valores y el valor por defecto);
  `borde_suspension` (va con el bloque G, #81); cablear la notificación por mensaje de datos a las pantallas (#12);
  usar `calcular_vencimiento` y `ley_aplicable` en los cálculos y pantallas que hoy usan `sumar_dias_habiles` o
  `vencimiento_calendario`; y reemplazar la librería `holidays` (la repregunta 131 P3 se respondió el 29/11/2026:
  Chiquinquirá se mantiene).
- **🔵 Bloqueado (tarjeta #8, `bloqueado-abogado`, 2026-11-30):** lo que queda del bloque D no se puede programar sin
  respuesta del despacho: (1) `modo_cierre_plazo` — la respuesta lo nombra como parámetro pero no define sus valores
  ni el valor por defecto (repregunta 131 P6); (2) reemplazar `holidays` ya no espera nada (P3 respondida el 29/11/2026); (3) cablear
  `calcular_vencimiento` en prescripción y notificaciones cambia plazos ya mostrados y depende de (1);
  (4) `borde_suspension` va con #81. Rama de partida: `main` (sin código a medias).

**Bloque F, parte 1 — ✅ Hecho (2026-12-02, PR #102, tarjeta #80 sigue abierta):**
- Horas extra festivas por recargo: `factor_hora_extra` calcula `HEFD = 1 + recargo festivo + 0,25` y
  `HEFN = 1 + recargo festivo + 0,75` con `porcentaje_recargo_dominical_festivo(fecha)`. Antes del 01/07/2025
  (recargo 75 %) da 2,00 y 2,50; los tramos de la Ley 2466 (2,05/2,55; 2,15/2,65; 2,25/2,75) no cambian. Fuente:
  respuesta del despacho del 27/11/2026, Sprint 119 P1, que además pidió eliminar la entrada manual.
- Se quitaron el campo "Porcentaje de la hora extra" del diálogo de horas extra, `requiere_porcentaje_manual` y
  `HoraExtraFestivaSinFactorConfirmadoError`. La columna `porcentaje_manual` de `horas_extra_laborales` queda sin uso
  (sin migración); las filas guardadas con porcentaje se liquidan con el factor del motor.
- Cifras (`cambia-cifras`), solo horas extra festivas anteriores al 01/07/2025: HEFD, 1 h × $6.250 el 01/01/2025 pasa
  de error a $12.500,00; HEFN, 2 h × $10.000 el 30/06/2025 = $50.000,00 sin porcentaje digitado. Ningún valor de
  referencia existente cambió. Reproducido en la revisión: los dos valores, y una fila vieja con porcentaje 999 se
  liquida con 2,50.
- Pruebas: `tests/engine/labor/test_horas_extra.py`, `tests/services/test_laboral_horas_extra.py` y
  `tests/views/test_horas_extra_laborales.py` ajustadas; suite completa en verde (2135), CI en verde en 3.13, 3.14 y
  3.15 y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 2 (abajo).

**Bloque F, parte 2 — ✅ Hecho (2026-12-08, PR #108, tarjeta #80 sigue abierta):**
- Horas extra en la base de las prestaciones: su **promedio mensual** (total de horas extra del contrato ÷ meses
  comerciales, días de prestaciones ÷ 30) se suma al salario en la base de cesantías, intereses a las cesantías,
  prima de servicios (junio y diciembre) e indemnizaciones de los arts. 64 y 65 CST. **No** entra en vacaciones
  (art. 192 num. 1 CST): cuando hay horas extra, la liquidación muestra la alerta "Vacaciones liquidadas sin horas
  extra (CST, art. 192, num. 1)". Sin indicador de habitualidad: si hay horas extra registradas, entran. Las
  etiquetas de cesantías y prima muestran la base ("salario + promedio de horas extra"); el rubro de horas extra
  sigue apareciendo aparte en su fecha de causación. Cambios en `app/services/area_strategy/` y
  `app/engine/temporal/schedulers/labor.py`. Fuente: respuesta del despacho del 27/11/2026, Sprint 121 P1.
- Cifras (`cambia-cifras`), solo contratos laborales con horas extra (contrato 01/01–31/12/2020, salario
  $3.000.000): sin horas extra, prestaciones $7.860.000,00; con HED 10 h × $10.000 (promedio $10.416,67),
  $7.882.083,35; con HED 10 h + HEN 4 h (promedio $16.250,00), $7.894.450,00; con HEFD 2 h (promedio $3.333,33),
  $7.867.066,67; moratoria a 30 días con HED 10 h, $3.010.416,67 (antes $3.000.000,00). Ningún valor de referencia
  existente cambió. Reproducido en la revisión: con HED 10 h, cesantías $3.010.416,67 + intereses $361.250,00 +
  prima $3.010.416,68 (dos semestres de $1.505.208,34) + vacaciones $1.500.000,00 = $7.882.083,35.
- Pruebas: `tests/services/test_laboral_horas_extra.py`, `tests/services/area_strategy/` y
  `tests/views/expediente_detalle/`; suite completa en verde (2226, con `main` al día) y `ruff` limpio.
- **Supuesto por confirmar** (Preguntas Abiertas, Sprint 131, bloque F): la respuesta dice que "el promedio se toma
  del período de cada prestación"; como en el finiquito todo se liquida al terminar el contrato, se usa el período
  completo del contrato para todas (la prima usa la misma base, como ya hacía con el auxilio de transporte).
- Lo que faltaba del bloque F sigue en la parte 3 (abajo).

**Bloque F, parte 3 — ✅ Hecho (2026-12-08, PR #116, tarjeta #80 sigue abierta):**
- Prescripción de las acciones laborales con la Ley 2452 de 2025 (nuevo CPT), solo motor:
  `app/engine/labor/prescripcion_laboral.py`, `calcular_prescripcion_laboral`. Plazos: acción ordinaria y ejecutiva
  3 años (arts. 317 y 274); fuero sindical 1 año (antes 2 meses; art. 298); estabilidad reforzada, solo reintegro,
  2 años (antes 3; art. 300). El régimen se elige por la fecha de radicación de la demanda con `ley_aplicable`
  (art. 330, STL9085-2026). Reclamo escrito (una sola vez, art. 319), reconocimiento del deudor (reinicia el conteo,
  art. 320), días de suspensión (arts. 321 y 322) e interrupción por la demanda (art. 318: el año se cuenta desde la
  notificación al demandante; si llega tarde, interrumpe desde la notificación al demandado y queda una alerta).
  El vencimiento usa el cómputo calendario existente y corre al siguiente día hábil, también después de sumar la
  suspensión. Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3 (arts. 274, 298, 300 y 317 a 323) y
  Sprint 79 P3 (art. 330 y STL9085-2026). Motor sin base de datos (ADR-008): los plazos son constantes de la norma.
- No está conectado a ninguna pantalla: ningún documento emitido cambia y ninguna cifra de referencia se mueve.
  Reproducido en la revisión: exigibilidad 05/02/2024 y radicación 01/06/2026 → vence el 05/02/2027; con reclamo
  escrito del 03/03/2025 → 03/03/2028; con 30 días de suspensión → lunes 08/03/2027 (el 07/03 es domingo).
- Pruebas: `tests/engine/labor/test_prescripcion_laboral.py` (15); suite completa en verde (2244) y `ruff` limpio.
- **Supuestos por confirmar** (Preguntas Abiertas, Sprint 131, bloque F, prescripción laboral): el reclamo escrito
  reinicia un plazo completo desde su recepción, y la suspensión se modela como días que se suman al vencimiento.
- Lo que faltaba del bloque F sigue en la parte 4 (abajo).

**Bloque F, parte 4 — ✅ Hecho (2026-12-08, PR #121, tarjeta #80 sigue abierta):**
- Auxilio de transporte también con **salario mensual** (antes solo con salario pactado por día), si el salario no
  supera 2 SMMLV: mes completo, auxilio mensual del año de terminación. Entra en cesantías, intereses a las cesantías y
  prima; no en vacaciones. Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P2 (b) y (c) (Ley 15/1959;
  art. 192 CST).
- Parámetro `TopeAuxilioBase` (`app/engine/labor/salario_domestico.py`): `DEVENGADO_MES` por defecto (tope de
  2 SMMLV contra el salario devengado en el mes) y `TIEMPO_COMPLETO` (salario diario × 30), con
  `auxilio_transporte_con_alerta`. Si las dos lecturas dan distinto, alerta visible "Auxilio calculado con base
  devengada en el mes. Existe una lectura alternativa por tiempo completo." (o la inversa). Fuente: Sprint 122 P2 (a).
  Aún no tiene columna ni pantalla: `LaboralStrategy` lee `tope_auxilio_base` con `DEVENGADO_MES` por defecto.
- Cifras (`cambia-cifras`), solo contratos laborales con salario mensual ≤ 2 SMMLV (contrato 01/01–31/12/2020,
  auxilio 2020 $102.854, suma 102.854 × 2,12 = $218.050,48): salario $1.000.000, de $2.620.000,00 a $2.838.050,48;
  salario = SMMLV 2020, de $2.299.843,86 a $2.517.894,34; salario $3.000.000 (> 2 SMMLV), sin cambio
  ($7.860.000,00). Doméstico por días 2026 (diario $150.000, 3 días/semana): devengado $1.928.571,43 → auxilio
  $106.755,00 y alerta; con tiempo completo ($4.500.000 > $3.501.810) no hay auxilio. Reproducido en la revisión:
  1.000.000 × 2,62 + 102.854 × 2,12 = $2.838.050,48 y 249.095 × 3 / 7 = $106.755,00.
- Pruebas: `tests/engine/labor/test_salario_domestico.py`, `tests/services/area_strategy/test_laboral.py` y
  `tests/views/expediente_detalle/`; suite completa en verde (2254) y `ruff` limpio.
- La serie anual del auxilio 2010–2024 (punto d) no se toca: sigue pendiente de cargar y probar contra cada decreto.
- Lo que faltaba del bloque F sigue en la parte 5 (abajo).

**Bloque F, parte 5 — ✅ Hecho (2026-12-08, PR #126, tarjeta #80 sigue abierta):**
- Horas mensuales de la **Ley 2101 de 2021** para el valor de la hora ordinaria (`app/engine/labor/horas_extra.py`):
  `horas_mensuales_ley_2101(fecha)` devuelve 235 desde el 15/07/2023, 230 desde el 15/07/2024, 220 desde el
  15/07/2025 y 210 desde el 15/07/2026; `valor_hora_ordinaria(salario_mensual, fecha)` divide sin redondear (el
  despacho pide mostrar la cifra redondeada y guardar los decimales hasta el final del tramo). Fuente: respuesta del
  despacho del 27/11/2026, Sprint 122.
- Cifras: SMMLV 2026 $1.750.905 → $7.958,66 por hora hasta el 14/07/2026 (÷ 220) y $8.337,64 desde el 15/07/2026
  (÷ 210), igual al ejemplo del despacho ($7.959 y $8.338). Reproducido en la revisión. Ningún valor existente cambia:
  el motor aún no está en pantalla y el valor de la hora se sigue digitando en el formulario de horas extra.
- **Supuesto por confirmar** (Preguntas Abiertas, Sprint 131, bloque F, divisor antes de la Ley 2101): antes del
  15/07/2023 se usa 240 horas; la respuesta no lo dice expresamente.
- La jornada nocturna desde las 7 p. m. (25/12/2025) ya estaba en `hora_inicio_jornada_nocturna` (Sprint 95).
- Pruebas: `tests/engine/labor/test_horas_extra.py` (11 nuevas); suite completa en verde (2264) y `ruff` limpio.
- Lo que faltaba del bloque F sigue en la parte 6 (abajo).

**Bloque F, parte 6 — ✅ Hecho (2026-12-08, PR #131, tarjeta #80 sigue abierta):**
- Aportes a pensión y salud con la tarifa del **período de causación**, no de la fecha de pago, solo motor:
  `app/engine/labor/aportes_por_periodo.py` (`tarifa_pension_total`, `tarifa_salud_total`,
  `calcular_aportes_periodo`). Pensión total 13,5 % (2003), 14,5 % (2004), 15 % (2005), 15,5 % (2006 y 2007) y 16 %
  desde 2008; salud 12 % hasta 2006 y 12,5 % desde 2007 (Ley 1122 de 2007, art. 10). IBC × tarifa × días / 30;
  empleador y trabajador por separado, redondeo `ROUND_HALF_UP` una vez por componente y la parte del empleador como
  total menos la del trabajador. Antes de 2003 el período queda bloqueado con la alerta "Tarifa anterior a 2003
  pendiente de carga". El Fondo de Solidaridad Pensional queda fuera (módulo aparte, apagado por defecto). Fuente:
  respuesta del despacho del 27/11/2026, Sprint 119 P3. Motor sin base de datos (ADR-008).
- No está conectado a ninguna pantalla (`SIN_CONECTAR` con #80): ninguna cifra existente cambia. Valores de
  referencia: IBC $1.000.000, mes completo 2005 → pensión $150.000,00 (empleador $112.500,00; trabajador
  $37.500,00) y salud $120.000,00 ($80.000,00 y $40.000,00); 2007 → salud $125.000,00 ($85.000,00 y $40.000,00);
  IBC $1.750.905, 15 días de 2026 → pensión $140.072,40 y salud $109.431,56. Reproducido en la revisión:
  1.750.905 × 0,16 × 15/30 = 140.072,40 y 1.750.905 × 0,125 × 15/30 = 109.431,5625 → 109.431,56.
- Pruebas: `tests/engine/labor/test_aportes_por_periodo.py` (14); suite completa en verde (2307) y `ruff` limpio.
- **Supuesto por confirmar** (Preguntas Abiertas, Sprint 131, bloque F, aportes por período): la respuesta dice "la
  proporción de la ley vigente" sin cifras; se usa pensión 75 % empleador / 25 % trabajador (Ley 100, art. 20, mod.
  Ley 797) y salud 4 % del IBC a cargo del trabajador y el resto del empleador (8 % hasta 2006, 8,5 % desde 2007).
- Lo que faltaba del bloque F sigue en la parte 7 (abajo).

**Bloque F, parte 7 — ✅ Hecho (2026-12-09, PR #160, tarjeta #80 sigue abierta):**
- La prescripción laboral de la Ley 2452 (`calcular_prescripcion_laboral`, parte 3) llega a la pantalla. En el
  formulario de obligaciones del área Laboral, el combo "Tipo de proceso" suma tres opciones: "Fuero sindical: acción
  del trabajador", "Fuero sindical: acción del empleador" (art. 298) y "Estabilidad laboral reforzada (reintegro)"
  (art. 300). Al elegirlas, el formulario muestra el término, su norma y la fecha de vencimiento, y el Dashboard usa
  esa fecha en sus alertas (`_fecha_limite_obligacion`). El valor se guarda en `tipo_accion_proceso` (sin columnas
  nuevas ni migraciones); la correspondencia valor → acción está en `ACCIONES_LABORALES_POR_VALOR`. La acción
  ordinaria y la ejecutiva siguen como "proceso ejecutivo", sin cambios.
- `prescripcion_laboral` y `ley_aplicable` salen de `SIN_CONECTAR` (ya se alcanzan desde la aplicación).
- Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3 (arts. 298 y 300) y Sprint 79 P3 (art. 330,
  STL9085-2026): el régimen se elige por la fecha de radicación de la demanda (vigencia del nuevo CPT: 06/04/2026).
- Cifras: ninguna cifra de liquidación cambia; solo aparecen fechas de vencimiento para las opciones nuevas.
  Reproducido en la revisión: fuero sindical del trabajador con exigibilidad 04/05/2026 y radicación 01/06/2026 → 1 año,
  vence el 04/05/2027; exigibilidad 10/01/2026 y radicación 01/02/2026 (CPT anterior) → 2 meses, vence el 10/03/2026;
  estabilidad reforzada con exigibilidad 04/05/2026 y radicación 01/06/2026 → 2 años, vence el 04/05/2028.
- Pruebas: `tests/services/test_areas_parametro.py` (2 nuevas) y `tests/views/test_dashboard.py` (1 nueva); suite
  completa en verde (2550) y `ruff` limpio.
- **Supuesto por confirmar** (Preguntas Abiertas, Sprint 131, bloque F, prescripción laboral en pantalla): como la
  pantalla aún no pide la fecha de radicación, se usa la fecha de hoy como radicación estimada para elegir el régimen,
  y el texto en pantalla lo dice.
- Lo que faltaba del bloque F sigue en la parte 8 (abajo).

**Bloque F, parte 8 — ✅ Hecho (2026-12-09, PR #161, tarjeta #80 sigue abierta):**
- Las cotizaciones a pensión y salud de la liquidación laboral (casilla "Incluir cotizaciones de seguridad social no
  pagadas") usan la tarifa del año de causación: `SeguridadSocialCalculator.calcular` recibe `fecha_inicio`, reparte
  los días trabajados (calendario, `[inicio, fin)`) por año (`_dias_por_anio`) y aplica `tarifa_pension_total` y
  `tarifa_salud_total` de `aportes_por_periodo.py`, con un redondeo por tramo. Sin `fecha_inicio` se usa el año de la
  fecha de referencia, como antes. Los días anteriores a 2003 no suman y el resultado trae la alerta "Tarifa anterior
  a 2003 pendiente de carga", que la liquidación muestra (`LaboralStrategy`). ARL, Fondo de Solidaridad y el IBC (piso
  de 1 SMMLV y tope de 25, del año de terminación) no cambian.
- Pensión y salud de este cálculo dejan de leer los parámetros `SS_PENSION_PCT` y `SS_SALUD_PCT` (la tarifa sale de la
  tabla por año de la norma); esos parámetros siguen en la pantalla de parámetros y solo los usa `contrato_realidad`
  (#25, sin conectar). ARL y FSP siguen con sus parámetros.
- `aportes_por_periodo` sale de `SIN_CONECTAR` (ya se alcanza desde la aplicación).
- Fuente: respuesta del despacho del 27/11/2026, Sprint 119 P3 (tarifa del período de causación; antes de 2003,
  bloqueado con alerta).
- Cifras (`cambia-cifras`): cambian solo los contratos con seguridad social que cruzan años con tarifas distintas
  (hasta 2007) o empiezan antes de 2003; desde 2008 no cambian (salvo centavos por el redondeo por tramo si cruzan año).
  Con IBC $3.000.000: 01/12/2006 a 01/02/2007, pensión $992.000,00 → $961.000,00 y salud $775.000,00 → $759.500,00;
  01/11/2002 a 01/02/2003, pensión $992.000,00 → $418.500,00 con alerta. Reproducido en la revisión:
  3.000.000 × 0,155 × 31/30 = 480.500,00 por año → 961.000,00; 3.000.000 × 0,12 × 31/30 = 372.000,00 más
  3.000.000 × 0,125 × 31/30 = 387.500,00 → 759.500,00; 3.000.000 × 0,135 × 31/30 = 418.500,00. Ningún valor de
  referencia existente cambió.
- Pruebas: `tests/engine/labor/test_seguridad_social.py` (4 nuevas) y `tests/services/area_strategy/test_laboral.py`
  (1 nueva); suite completa en verde (2555), CI en verde en 3.13, 3.14 y 3.15 y `ruff` limpio.
- **Supuestos por confirmar** (Preguntas Abiertas, Sprint 131, bloque F, cotizaciones de la liquidación laboral): el
  IBC de todos los tramos usa el SMMLV del año de terminación (no el de cada año), y los días de 2002 y anteriores
  quedan sin cotización con alerta en vez de usar una tarifa supuesta.
- Lo que faltaba del bloque F sigue en la parte 9 (abajo).

**Bloque F, parte 9 — ✅ Hecho (2026-12-10, PR #162, tarjeta #80 sigue abierta):**
- El diálogo "Agregar horas extra" (`app/views/horas_extra_laborales.py`) calcula el valor de la hora ordinaria si el
  campo se deja vacío: salario del contrato (`obligacion.valor`, sin horas extra) ÷ `horas_mensuales_ley_2101` de la
  fecha de causación, con `valor_hora_ordinaria` del motor (parte 5), guardando todos los decimales. Lo digitado
  prevalece. Nueva línea "Hora sugerida" con el valor redondeado y el divisor.
- Antes del 15/07/2023, con el campo vacío, `guardar()` lanza `ValueError` y pide digitar el valor; la etiqueta lo
  avisa sin citar la Ley 2101. Así el supuesto de 240 horas (parte 5) no llega a las cifras mientras el despacho no
  responda (Preguntas Abiertas, Sprint 131, bloque F, divisor antes de la Ley 2101). Salario 0 con el campo vacío →
  `ValueError`.
- Fuente: respuesta del despacho del 27/11/2026, Sprint 122.
- Cifras (`cambia-cifras`): solo horas extra nuevas guardadas con el valor vacío (antes no era posible). Salario
  $3.000.000: causación 10/08/2025 → $13.636,36 (÷ 220); 15/07/2026 → $14.285,71 (÷ 210). Reproducido en la revisión.
  Ninguna fila ni valor de referencia existente cambia.
- Pruebas: `tests/views/test_horas_extra_laborales.py` (8 nuevas); suite completa en verde (2563), CI en verde en
  3.13, 3.14 y 3.15 y `ruff` limpio.
- **Falta del bloque F:** reclamo escrito, reconocimiento, suspensión y radicación real de la demanda en la pantalla
  de la prescripción laboral; pantalla del parámetro `tope_auxilio_base`.

**Bloque E, parte del motor — ✅ Hecho (2026-12-02, PR #100, tarjeta #11 sigue abierta):**
- Un abono que llega cuando no hay nada exigible queda pendiente y se imputa a la(s) cuota(s) siguientes por orden de
  vencimiento, reduciendo su capital y sus intereses (`LiquidationCore`, `UniversalLiquidationService`). Si nunca hay
  una cuota posterior, sigue como saldo a favor del deudor. Fuente: respuesta del despacho del 27/11/2026, Sprint 118
  P4 (Art. 1552 C.C.).
- Parámetro `pago_anticipado_modo` (`PagoAnticipadoModo.IMPUTAR` por defecto; `SALDO_A_FAVOR` se registra como saldo a
  favor y se aplica en la fecha de vencimiento: mismo capital neto, distinta alerta). Alerta "Pago anticipado imputado
  a la obligación más próxima". Con `mutuo_con_intereses_pactados=True` se agrega la alerta de posible perjuicio al
  acreedor (Art. 1554/2229) y el usuario decide.
- El sobrepago a mitad del proceso (abono que cubre de más una deuda ya exigible) **no cambia**: el excedente sigue
  como saldo a favor del deudor y no reduce cuotas futuras (Sprints 23/46). Se aclaró en la revisión del PR.
- Cifras (`cambia-cifras`), solo casos con abono anticipado: abono de 300 el 10/01/2026 y cuotas de 1.000 el 01/03 y
  el 01/04 → capital de la primera cuota 1.000,00 → 700,00 y capital al corte 2.000,00 → 1.700,00 (saldo a favor
  300,00 → 0,00). Reproducido en la revisión contra `main`. Ningún valor de referencia existente cambió (Radicado 2224
  incluido).
- Pruebas: `tests/engine/liquidation/test_pago_anticipado.py` (11 pruebas, incluida la del sobrepago a mitad del proceso);
  suite completa en verde (2146), CI en verde en 3.13, 3.14 y 3.15 y `ruff` limpio.

**Bloque E, captura en pantalla — ✅ Hecho (2026-12-08, PR #112, cierra la tarjeta #11):**
- Formulario de la obligación (Civil/Familia y Comercial), sección "Tasas e intereses": lista **"Pago anticipado"**
  (*Imputar a la cuota más próxima*, por defecto, o *Saldo a favor, aplicado en la fecha de vencimiento*) y casilla
  **"Mutuo con intereses pactados"**. En las demás áreas no se muestran. Se guardan y se recargan al editar.
- Base de datos: columnas `obligaciones.pago_anticipado_modo` (`IMPUTAR` por defecto) y
  `obligaciones.mutuo_con_intereses_pactados` (falso por defecto), con la migración idempotente
  `database/migraciones/migrate_pago_anticipado_obligaciones.py` al arrancar. Las obligaciones existentes quedan con los valores
  por defecto: **ninguna cifra cambia** si el usuario no toca los campos.
- `_liquidar_por_obligacion` pasa ambos valores al motor de cada obligación; las alertas ya salen en el resultado.
- Pruebas: `tests/services/test_pago_anticipado_obligacion.py`, `tests/database/migraciones/test_migrate_pago_anticipado_obligaciones.py`
  y casos nuevos en `tests/views/obligaciones/`.

**Bloque H, parte del motor — ✅ Hecho (2026-12-03, PR #110, tarjeta #82 sigue abierta):**
- `app/engine/labor/retroactivo_pensional.py`. **Tasa del art. 141** (`modo_tasa_art141`): `VIGENTE_AL_PAGO` por
  defecto (una sola tasa de usura, la vigente en la fecha de corte/pago, sobre todos los días de mora) y
  `POR_PERIODO` (la tasa certificada de cada día) como alterno. Si la tasa del corte aún no está certificada no se
  extrapola: toda la mora queda "Pendiente de Certificación Oficial" (Sprint 110). El resultado trae siempre el total
  alterno (`modo_tasa_alterno`, `total_intereses_alterno`, `total_alterno`), calculado en la misma corrida con el otro
  modo; con criterio de buena fe (solo IPC) quedan en `None`. Fuente: respuesta del despacho del 27/11/2026 (Sprint 118
  P2 y Sprint 120 P2): tasa "vigente en el momento en que se efectúe el pago", interruptor `POR_PERIODO` y total
  alterno siempre visible.
- **Inicio de la mora:** con `fecha_solicitud_completa`, las mesadas atrasadas corren desde el vencimiento del plazo
  para reconocer (`plazo_reconocimiento_meses`: 4 por la Ley 797 art. 9 par. 1, por defecto; 2 por la Ley 717/2001),
  y las posteriores desde el día siguiente a su exigibilidad (`fecha_vencimiento_plazo` en el resultado). Sin esa
  fecha se mantiene el comportamiento anterior.
- **Reajuste anual:** nuevo modo `IPC_CON_PISO_SMMLV` (IPC del año anterior con piso del SMMLV del año; art. 14 Ley
  100). Se conservan `SALARIO_MINIMO` y `PORCENTAJE`.
- **Mesadas adicionales:** con `mesadas_por_anio=None` se deducen del Acto Legislativo 01 de 2005
  (`mesadas_por_anio_aplicables`): 14 si la pensión se causó antes del 31/07/2011 y no supera 3 SMMLV; 13 en los
  demás casos. Pasar 12, 13 o 14 sigue funcionando.
- Cifras (`cambia-cifras`), solo cuando hay más de un tramo de usura entre la exigibilidad y el corte: 1.000.000
  exigible el 30/04/2026 con corte 30/06/2026 (61 días) pasa de 41.888,89 (por período) a 42.299,02 (28,79 % EA del
  30/06, 0,000693426569 diario), con el alterno 41.888,89 en el mismo resultado; mora con corte 25/08/2026 (tasa no
  certificada) pasa de 21.496,22 a 0,00 con 56 días pendientes de certificación. Con solicitud completa el
  15/03/2026, causación 01/05/2026 y corte 31/07/2026, el plazo vence el 15/07/2026 y las mesadas de mayo y junio
  causan 11.094,83 cada una (16 días). Reproducido en la revisión: 1.000.000 × 0,000693426569 × 61 = 42.299,02 y
  × 16 = 11.094,83. El motor no está conectado a ninguna pantalla, así que ningún documento ya emitido cambia.
- Pruebas: `tests/engine/labor/test_retroactivo_pensional.py` (las que fijaban la tasa por período ahora la piden
  explícita); suite completa en verde (2212), CI en verde en 3.13, 3.14 y 3.15 y `ruff` limpio.
- **Supuestos por confirmar** (Preguntas Abiertas, Sprint 131, bloque H): la mora de las mesadas atrasadas empieza el
  día siguiente al vencimiento del plazo; y una pensión causada antes del 25/07/2005 por encima de 3 SMMLV queda con
  13 mesadas cuando no se indica el número.
- **Falta del bloque H:** cablear el retroactivo pensional a una pantalla, con el interruptor `modo_tasa_art141` y el
  total alterno visible en el documento.
  🔵 Bloqueado (2026-12-12): la pantalla espera la respuesta del despacho a los dos supuestos del bloque H (día de
  inicio de la mora y 13 o 14 mesadas antes del 25/07/2005); Preguntas Abiertas, Sprint 131, bloque H.

**Bloque G — ✅ Hecho (2026-12-08, PR #109, tarjeta #81):**
- `app/engine/tax/tope_suspensivo.py`: la suspensión del interés moratorio tributario por demanda contenciosa sigue el
  art. 634 par. 2 E.T. (mod. Ley 1819/2016, art. 278) y ya no usa el "+ 11 días" de la notificación (la norma no lo
  tiene; Oficios DIAN 10073 y 14743 de 2025). El interés corre hasta el mes 24 desde la admisión de la demanda,
  **inclusive**; queda suspendido desde el día siguiente hasta la **ejecutoria**, inclusive, y se reanuda el día
  siguiente. Fuente: respuesta del despacho del 27/11/2026, Sprint 120 P1 y Sprint 121 P4.
- La ejecutoria sale de la constancia secretarial (campo nuevo `fecha_ejecutoria`, opcional; columna
  `obligaciones.fecha_ejecutoria` con migración idempotente `database/migraciones/migrate_ejecutoria_tributario_sprint131.py`).
  Sin constancia pero con sentencia notificada se **estima** (`estimar_fecha_ejecutoria`): 10 días hábiles de
  apelación desde la notificación más un día hábil, con el perfil de calendario `ADMINISTRATIVO`, y el formulario y la
  alerta dicen "ejecutoria estimada". Demanda sin sentencia: se liquida hasta el mes 24 y queda "suspensión en curso".
  Notificación y ejecutoria son opcionales en el formulario; se rechazan la ejecutoria o la notificación sin admisión y
  la ejecutoria anterior a la notificación.
- Alerta nueva: "Intereses suspendidos por el art. 634, par. 2 del E.T. desde (fecha) hasta (fecha)", con el borde de
  suspensión usado. `BordeSuspension.EXCLUSIVO_FIN` (el día de la ejecutoria ya causa interés) existe en el motor
  (`calcular_fecha_reanudacion_interes`), pero no hay interruptor en pantalla: siempre se usa
  `INCLUSIVO_INICIO_Y_FIN`.
- Cifras (`cambia-cifras`, solo Tributario con demanda y sentencia notificada; admisión 05/03/2022, mes 24 el
  05/03/2024): notificación 10/03/2024 sin constancia: antes sin interés del 06/03 al 20/03 (notificación + 11 días),
  ahora del 06/03 al 26/03 (ejecutoria estimada 26/03, corre desde el 27/03); con constancia de ejecutoria del
  20/03/2024, sin interés del 06/03 al 20/03 (corre desde el 21/03); demanda sin sentencia, igual que antes con la
  alerta "suspensión en curso". Reproducido en la revisión: 10 hábiles desde el domingo 10/03/2024 vencen el 22/03 y
  el día hábil siguiente es el 26/03 (el 25/03/2024 es festivo); el ejemplo del despacho (ejecutoria 05/08/2026)
  reanuda el 06/08/2026.
- Pruebas: `tests/engine/tax/test_tope_suspensivo.py`, `tests/services/area_strategy/`,
  `tests/views/obligaciones/` y `tests/database/test_migrations.py`; suite completa en verde (2237, con `main`
  al día) y `ruff` limpio.
- **Supuesto por confirmar** (Preguntas Abiertas, Sprint 131, bloque G): la ejecutoria estimada se cuenta con el
  perfil `ADMINISTRATIVO`, que no descuenta la vacancia judicial ni la Semana Santa; si en lo contencioso
  administrativo los términos sí se suspenden en esos días, una sentencia notificada a mediados de diciembre o antes
  de Semana Santa tendría una ejecutoria estimada más tardía.

**Bloque J, parte del motor — ✅ Hecho (2026-12-06, PR #111, tarjeta #83 sigue abierta):**
- `app/engine/civil/fruto_civil.py` (convenciones 6 a 10 del módulo), todos los parámetros nuevos con valor por
  defecto que conserva el comportamiento anterior. **Buena o mala fe** (`modo_buena_fe_frutos`): `MALA_FE` por
  defecto (frutos desde el inicio de la posesión, `fecha_inicial`); `BUENA_FE` desde la contestación de la demanda
  (`fecha_buena_fe_hasta`, obligatoria en ese modo; el día de la contestación es el primero con frutos). En buena fe
  los gastos ordinarios puntuales anteriores a la contestación no se descuentan y se informan en `gastos_no_abonados`.
- **Descuento de equidad** (`descuento_equidad_sin_gastos`): 15 % del valor bruto de cada mes cuando no se prueban
  gastos ordinarios; no se combina con gastos probados (error si se pasan ambos).
- **Expensas necesarias** (art. 965, `ExpensaNecesaria`): siempre se abonan, por el monto que fija el usuario, sin
  indexar. **Mejoras útiles** (art. 966, `MejoraUtil`): solo en buena fe y solo las hechas antes de contestar;
  `criterio_mejoras` = `VALOR_OBRAS` (por defecto) o `MAYOR_VALOR_VENAL`. El resultado trae `saldo_neto_frutos`
  (frutos − expensas − mejoras; positivo = el poseedor debe al dueño).
- **Base de costas** (`base_costas_frutos`): `TOTAL_FRUTOS` (por defecto), `DERECHO_DISPUTADO` o
  `DERECHO_DISPUTADO_MAS_FRUTOS` (con `avaluo_derecho`, art. 26 CGP); el resultado trae `base_costas`, separada del
  capital de frutos. Fuente: respuesta del despacho del 27/11/2026, Sprint 120 P5 y Sprint 121 P2.
- Cifras: con los valores por defecto ninguna cifra existente cambia (valor de oro del caso base 2.731.013,92). Casos
  nuevos (canon 1.000.000 con referencia 31/01/2019, privación 01/02/2019 a 30/04/2019): buena fe con contestación el
  15/03/2019 da 1.569.056,63 (marzo 17/31 = 553.947,29 + abril 1.015.109,34; en mala fe, 3.031.013,92 desde
  febrero); descuento de equidad: gastos 454.652,09 y fruto 2.576.361,83. Reproducidos en la revisión los tres
  valores; con contestación posterior al fin de la privación el fruto es 0,00 sin meses.
- Pruebas: `tests/engine/civil/test_fruto_civil.py` (ampliada); suite completa en verde (2224), CI en verde en 3.13,
  3.14 y 3.15 y `ruff` limpio.
- **Supuestos por confirmar** (Preguntas Abiertas, Sprint 131, bloque J): el día de la contestación es el primero con
  frutos; las expensas necesarias no se indexan; el criterio de mejoras por defecto es el valor de las obras; el 15 %
  se aplica mes a mes sobre el canon del período.
- Lo que faltaba de esta parte sigue en las partes 2 y 3 (abajo).

**Bloque J, parte 2 — ✅ Hecho (2026-12-09, PR #141, tarjeta #83 sigue abierta):**
- Formulario y estrategia Civil/Familia: la obligación "Fruto civil" captura la posesión de mala fe (por defecto) o
  de buena fe con la fecha de contestación, la casilla del descuento de equidad del 15 %, la base de las costas y el
  avalúo del derecho disputado (visibles solo cuando hacen falta); se guardan y se recargan al editar.
  `CivilFamiliaStrategy` pasa esos valores al motor y las costas se calculan sobre `base_costas` del resultado.
- Cinco columnas nuevas en `obligaciones` (`modo_buena_fe_frutos`, `fecha_contestacion_frutos`,
  `descuento_equidad_frutos`, `base_costas_frutos`, `avaluo_derecho_frutos`) con la migración idempotente
  `database/migraciones/migrate_fruto_civil_obligaciones.py`.
- Validaciones: la equidad no se combina con un gasto de conservación; las bases con derecho disputado exigen el
  avalúo; en buena fe se exige la fecha de contestación.
- Cifras: con los valores por defecto ninguna cambia (2.731.013,92). Casos nuevos: buena fe con contestación el
  15/03/2019 → 1.569.056,63; equidad → 2.576.361,83; costas del 10 % con derecho disputado de 50.000.000 →
  5.000.000 (solo derecho) o 5.273.101,39 (más frutos).
- Observación (comportamiento anterior a este cambio): el monto de las costas por porcentaje manual queda sin
  redondear a centavos (p. ej. 273.101,392); conviene redondearlo con `ROUND_HALF_UP` en una tarea aparte.

**Bloque J, parte 3 — ✅ Hecho (2026-12-09, PR #144, tarjeta #83 sigue abierta):**
- El resultado explica cómo se liquidó el fruto civil con avisos informativos (no bloqueantes, en el mismo canal de
  las demás alertas, que también llega al PDF/Word): poseedor de buena fe (desde qué fecha se cuentan los frutos),
  descuento de equidad aplicado (valor reconocido) y base de las costas distinta al total de frutos (cuál y su
  valor). Con los valores por defecto no aparece ningún aviso nuevo.
- `CivilFamiliaStrategy._calcular_fruto_civil` reúne la llamada al motor, que usan los eventos y los avisos.
- Cifras: ninguna cambia (2.731.013,92; 1.569.056,63; 2.576.361,83). Pruebas en
  `tests/services/test_civil_fruto_civil.py`; suite completa en verde (2485) y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 4 (abajo).

**Bloque J, parte 4 — ✅ Hecho (2026-12-09, PR #148, tarjeta #83 sigue abierta):**
- Formulario y estrategia Civil/Familia: la obligación "Fruto civil" captura las **expensas necesarias** (art. 965,
  `dd/mm/aaaa; monto; concepto`) y, solo en buena fe, las **mejoras útiles** (art. 966, `dd/mm/aaaa; valor de las
  obras; mayor valor venal (opcional); concepto`), una por línea, con el **criterio de mejoras** (`VALOR_OBRAS` por
  defecto o `MAYOR_VALOR_VENAL`). Se validan al guardar (`parsear_expensas` y `parsear_mejoras` en
  `app/engine/civil/fruto_civil.py`); en mala fe las mejoras se ocultan y se guardan vacías.
- Tres columnas nuevas en `obligaciones` (`expensas_frutos`, `mejoras_frutos`, `criterio_mejoras_frutos`) con la
  migración idempotente `database/migraciones/migrate_fruto_civil_expensas.py`.
- Aviso informativo con el total de expensas, el de mejoras y el **saldo neto de los frutos** (no se descuenta del
  total liquidado); también llega al PDF/Word. Con los valores por defecto no aparece ningún aviso nuevo.
- Cifras: ninguna existente cambia. Caso nuevo (buena fe con contestación el 15/03/2019, expensa de 100.000 y mejora
  de 400.000): frutos 1.569.056,63 y saldo neto 1.069.056,63, reproducido en la revisión. Suite completa en verde
  (2529) y `ruff` limpio.
- Lo que faltaba de esta parte sigue en la parte 5 (abajo).

**Bloque J, parte 5 — ✅ Hecho (2026-12-09, PR #159, tarjeta #83 sigue abierta):**
- El **saldo neto de los frutos** (frutos − expensas − mejoras) y la **base de las costas** salen además como filas
  del resultado (tabla, PDF y Word), con importe 0,00 y la cifra en la descripción: tipo
  `FRUTO_CIVIL_INFORMATIVO`, el mismo mecanismo de las filas informativas de suspensiones e incapacidades, así que
  **no se suman** al capital. La fila del saldo neto aparece solo si hay expensas o mejoras; la de la base, solo si
  es distinta del total de los frutos. Los avisos se mantienen. Fuente: respuesta del despacho del 27/11/2026
  (Sprint 120 P5 y Sprint 121 P2).
- Cifras: ninguna existente cambia (2.731.013,92; 1.569.056,63; 2.576.361,83). Filas nuevas: buena fe con
  contestación el 15/03/2019, expensa de 100.000 y mejora de 400.000 → saldo neto 1.069.056,63; costas del 10 % con
  derecho disputado de 50.000.000 más frutos → base 52.731.013,92. Reproducidas en la revisión
  (1.569.056,63 − 100.000 − 400.000 y 50.000.000 + 2.731.013,92).
- Pruebas: `tests/services/test_civil_fruto_civil.py` (3 nuevas); suite completa en verde (2547), CI en verde en
  3.13, 3.14 y 3.15 y `ruff` limpio.
- Con esta parte el bloque J queda completo en motor, formulario, avisos y filas. Siguen abiertos los **supuestos por
  confirmar** del bloque J en Preguntas Abiertas (Sprint 131, bloque J); la tarjeta #83 queda abierta hasta decidir
  si se cierra con ellos pendientes.

**Bloque M, parte 1 — ✅ Hecho (2026-12-13, PR #167, tarjeta #84 sigue abierta):**
- Nueva regla `permitir_suma_indexacion_intereses(area, interes_civil_sobre_indexado)` en
  `app/engine/liquidation/politica.py`: **falsa** en Laboral (art. 65 CST) y en Comercial (art. 884 C.Co.), salvo el
  modo comercial con pacto expreso de indexación (6 % civil sobre el capital indexado); **verdadera** en las demás
  áreas (Civil con el 6 %, art. 1617 C.C.; Suma Única, Sprint 104). Fuente: respuesta del despacho del 29/11/2026
  (repregunta 131 P2) y Sprint 120 P8.
- La vista "Ver con/sin indexación" (`app/services/vista_sensibilidad_indexacion.py`) agrega el aviso fijo
  "Indexación e intereses moratorios compensan el mismo fenómeno; no se suman salvo orden expresa de la providencia."
  cuando la regla no permite la suma. Se decide con las obligaciones guardadas (no con las de la vista), así que el
  aviso sale igual con el interruptor encendido y apagado (corregido en la revisión).
- En Laboral, con mora del art. 65 CST e indexación marcada sobre el mismo contrato, además de "Doble Actualización
  Prohibida" aparece la alerta "Indexación e intereses moratorios no se suman sobre el mismo capital", que también se
  imprime en la sección "Advertencias" del PDF y del Word (la pidió el despacho para los documentos laborales).
- Cifras: ninguna fila ni valor de referencia cambia; solo se agregan avisos.
- Pruebas: `tests/engine/liquidation/test_permitir_suma_indexacion.py`, casos nuevos en
  `tests/services/test_vista_sensibilidad_indexacion.py` (Civil, Laboral y Comercial con y sin pacto) y
  `tests/services/area_strategy/test_laboral.py`; suite completa en verde (2570), CI en verde en 3.13, 3.14 y 3.15 y
  `ruff` limpio.
- **Falta del bloque M:** el área Pensional (el retroactivo aún no tiene pantalla, bloque H) y, cuando la providencia
  ordene sumar, activar la suma e imprimir la orden que la justifica. *(Motor y servicio hechos en la parte 2.)*

**Bloque M, parte 2 — ✅ Hecho (2026-12-20, PR #171, tarjeta #84 sigue abierta):**
- `permitir_suma_indexacion_intereses` (`app/engine/liquidation/politica.py`) es **falsa** también en **Pensional**
  (art. 141 de la Ley 100 de 1993), igual que en Laboral y Comercial.
- Nuevo parámetro opcional `orden_expresa`: si la providencia ordena expresamente ambos conceptos, la regla permite la
  suma en cualquier área. `aviso_suma_ordenada` arma el aviso "Suma de indexación e intereses moratorios por orden
  expresa de la providencia: <orden>", y `liquidar_vista_sensibilidad` lo imprime **en lugar** del aviso "no se suman".
  Sin orden (o con un texto en blanco) todo sigue igual. Fuente: respuesta del despacho del 27/11/2026 (Sprint 120 P8)
  y del 29/11/2026 (repregunta 131 P2).
- Cifras: ninguna cambia; solo avisos. Hoy no se ve en pantalla: la aplicación aún no tiene el área Pensional ni un
  campo para escribir la orden.
- Pruebas: casos nuevos en `tests/engine/liquidation/test_permitir_suma_indexacion.py` (Pensional, orden expresa en
  las tres áreas, orden vacía o en blanco, texto del aviso) y `tests/services/test_vista_sensibilidad_indexacion.py`
  (aviso en Pensional y orden expresa sin el aviso "no se suman"); suite completa en verde (2601), CI en verde en
  3.13, 3.14 y 3.15 y `ruff` limpio.
- **Falta del bloque M:** el campo en pantalla (y su persistencia) para escribir la orden expresa, y que Pensional use
  la regla cuando su cálculo tenga estrategia y pantalla propias (bloque H).

**Bloque N, parte 1 — ✅ Hecho (2026-12-14, PR #168, tarjeta #85 sigue abierta):**
- **Incapacidades con piso** (`app/engine/labor/incapacidad.py`): `IncapacidadCalculator.calcular` recibe el SMMLV y el
  valor diario de cada tramo (empleador, EPS o ARL) nunca baja del salario mínimo diario (Ley 100 de 1993, art. 227).
  La estrategia Laboral pasa el SMMLV del año de la fecha final de la incapacidad.
- **Salario integral** (`app/engine/labor/salario_integral.py`): piso de 13 SMMLV (10 SMMLV más 30 % de factor
  prestacional, CST art. 132); devuelve el piso, si se cumple, el faltante y una alerta.
- **Prescripción tributaria** (`app/engine/tax/prescripcion_tributaria.py`): 5 años desde la fecha de inicio (E.T. art.
  817). Reinicio según el inciso 2 del art. 818: desde el día siguiente a la notificación del mandamiento de pago, o
  desde la terminación del concordato o de la liquidación forzosa (que traen también su fecha de inicio; sin
  terminación, el término sigue interrumpido y no hay vencimiento). Una causal que empieza después del vencimiento
  vigente no revive la acción y se avisa. La facilidad de pago solo genera alerta (el art. 818 no dice desde cuándo
  reinicia). La suspensión del inciso 3 se recibe en días y corre el vencimiento.
- Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3. Las cesantías y sus intereses ya los liquidaba el
  motor laboral; la retención en la fuente queda fuera de alcance.
- Cifras (`cambia-cifras`): solo incapacidades con IBC inferior al salario mínimo. Ejemplo con el SMMLV 2025 de
  1.423.500: IBC 1.000.000, 2 días de incapacidad común a cargo del empleador pasa de $44.446,67
  (1.000.000 / 30 × 0,6667 × 2) a $94.900,00 (1.423.500 / 30 × 2). Reproducido en la revisión. Con IBC igual o mayor
  al mínimo nada cambia.
- Pruebas: `tests/engine/labor/test_incapacidad.py`, `tests/engine/labor/test_salario_integral.py`,
  `tests/engine/tax/test_prescripcion_tributaria.py` y `tests/services/area_strategy/test_laboral.py`; suite completa
  en verde (2595), CI en verde en 3.13, 3.14 y 3.15 y `ruff` limpio. Los dos motores nuevos quedan en `SIN_CONECTAR`
  con la tarjeta #85.
- **Falta del bloque N:** la pantalla del salario integral y de la prescripción tributaria, la suspensión del inciso 3
  por tramos con fechas, y las dos preguntas abiertas al despacho (Preguntas Abiertas, Sprint 131, bloque N).

**Bloque N, parte 2 — ✅ Hecho (2026-12-21, PR #172, tarjeta #85 sigue abierta):**
- **Cobro coactivo en la pantalla:** en el área Tributario, el combo "Tipo de proceso" de la obligación ofrece
  "Cobro coactivo de impuestos" (valor `TRIBUTARIO_COBRO_COACTIVO`). El "Término que aplica el sistema" muestra
  "Prescripción de 5 años (Estatuto Tributario, art. 817). Vence el …" y avisa que se cuenta desde la fecha de origen
  sin interrupciones (si hubo mandamiento de pago, concordato o liquidación forzosa, el vencimiento real es posterior).
  Las alertas de vencimiento del Dashboard usan esa misma fecha (`_fecha_limite_obligacion`).
- El motor `app.engine.tax.prescripcion_tributaria` sale de `SIN_CONECTAR`; el del salario integral sigue ahí (#85).
- Fuente: respuesta del despacho del 27/11/2026, Sprint 122 P3 (5 años con fecha de inicio, E.T. art. 817). La
  facilidad de pago sigue sin aplicarse como regla (pregunta abierta del bloque N).
- Cifras: no cambia ningún resultado de liquidación; solo el texto del término y las alertas de las obligaciones con
  este tipo de proceso. Ejemplo reproducido en la revisión: origen 01/03/2022 → vence el 01/03/2027; origen
  29/02/2024 → 28/02/2029.
- Pruebas: `tests/services/test_areas_parametro.py` (la opción solo aparece en Tributario; texto y fecha, con año
  bisiesto) y `tests/views/test_dashboard.py` (alerta de una obligación en cobro coactivo); suite completa en verde
  (2604) y `ruff` limpio.
- **Falta del bloque N:** la pantalla del salario integral, la captura de las interrupciones y de la suspensión del
  inciso 3 por tramos con fechas, y las dos preguntas abiertas al despacho (Preguntas Abiertas, Sprint 131, bloque N).

**Ya cumplido sin cambios:** P4 del Sprint 119 (suspender la indexación del art. 867-1 sin usura certificada) ya era el
comportamiento del Sprint 110; la serie del auxilio de transporte 2010-2026 coincide con la cargada (queda la prueba por
decreto).

---

## Notas de entorno (sin sprint asignado)

- ~~Validar/enable Windows "Long Paths" en la máquina de desarrollo~~ — **resuelto** (2026-07-15): se
  habilitó `LongPathsEnabled=1` en el registro de Windows para poder instalar PySide6 dentro de la ruta
  profunda de OneDrive, con confirmación previa del usuario.
- Confirmar si conviene excluir `.venv/` de la sincronización de OneDrive (hoy está en `.gitignore` pero
  OneDrive igual intenta sincronizar carpetas no versionadas dentro de la carpeta del proyecto).
- `requirements.txt` no fija versiones exactas (`sqlalchemy`, `PySide6`, etc. sin `==x.y.z`) — hoy
  `pip-audit -r requirements.txt` no reporta vulnerabilidades conocidas y la suite pasa completa, pero un
  build de CI futuro podría romperse sin aviso si una dependencia publica una versión nueva incompatible
  entre una corrida y otra (nadie decidiría deliberadamente el bump). No es un bug hoy — es una decisión de
  reproducibilidad sin tomar todavía; considerar `pip freeze`/`constraints.txt` si esto llega a morder en
  la práctica.
- El `.venv` local de esta máquina tiene instalados `fastapi`, `uvicorn`, `pandas`, `numpy`, `pymupdf`,
  `pypdf`, `alembic`, `pydantic` y otros paquetes que **ya no están** en `requirements.txt` desde que el
  Sprint 27 los identificó como no usados y los quitó — son residuo de antes de esa limpieza, nunca se
  desinstalaron del entorno local. No afecta a CI (que instala `requirements.txt` desde cero), pero vale
  la pena recrear el `.venv` local en algún momento para que coincida exactamente con lo declarado.
- El `.venv` local también tiene `markitdown[all]` y `pywin32` instalados desde 2026-08-19 (usados para
  convertir a Markdown las plantillas de referencia del despacho, ver Sprints 80-102) — tampoco están en
  `requirements.txt` porque no son dependencias de la app, solo herramienta puntual de conversión.
- **CI real de GitHub Actions vs. `pytest` local (encontrado 2026-09-20, Sprint 116):** todas las sesiones
  de trabajo validan el cierre de un sprint corriendo `pytest` localmente en
  Linux (`QT_QPA_PLATFORM=offscreen`), pero ninguna sesión anterior había revisado el resultado real del
  workflow `CI` en GitHub Actions (`windows-latest`) después del push a `main` — el correo de notificación
  de GitHub llega, pero nadie lo abría. Consecuencia real: **~60 runs consecutivos de CI en `main`
  fallaron sin excepción entre el 2026-08-20 y el 2026-09-20** (un mes completo) por un solo test roto
  (`test_ventana_restaura_tamano_guardado_entre_sesiones`, corregido en el Sprint 116), sin que ninguna
  sesión se diera cuenta porque el fallo no aparecía en la suite local ejecutada antes de cada merge (la
  causa real no era una diferencia de plataforma Windows/Linux, sino que el test leía un tamaño de ventana
  antes de que Qt terminara de aplicar el layout — ver Sprint 116 para el detalle). **Recomendación para
  sesiones futuras:** después de mergear y pushear a `main`, revisar el correo de GitHub Actions (o
  `mcp__github__actions_list`/`get_job_logs`) para confirmar que el run de CI del propio merge también
  pasa, no solo la suite local — el estándar de calidad "suite completa en verde" que exige cada cierre de
  sprint debe incluir esta verificación, no solo la corrida local.
