# Datos públicos de fuente — extraídos para trabajar sin la carpeta privada del despacho

**Por qué existe esta carpeta:** `docs/Archivos de referencia abogado/` está en `.gitignore`
(contiene plantillas Excel propietarias del despacho y al menos un caso real de cliente
identificado por nombre — nunca debe subirse a git). El problema es que esa carpeta, al no
estar en git, no existe en ningún clon nuevo del repositorio (otro computador, un entorno en la nube, la
CI) — así que los Sprints 80, 81 y 82 de `Pendientes.md`, que necesitan esos datos, no se podían trabajar
fuera del computador donde está esa carpeta.

**Qué contiene esta carpeta y por qué es seguro commitearla:** son series numéricas públicas
oficiales (índices y tasas de interés certificados por DANE, Superintendencia Financiera y Banco
de la República) — el mismo tipo de dato que ya está cargado a mano en
`app/engine/indexation/historical_index.py`. No hay nada propietario ni confidencial en un
número de IPC o una tasa DTF publicada oficialmente. **No se incluyó ninguna plantilla de
cálculo del despacho, ni el caso de cliente, ni el correo electrónico** que también viven en la
carpeta gitignoreada — esos siguen fuera de git.

**Cómo se generaron (extracción programática, no transcripción manual):** el script que las
generó leyó directamente los archivos fuente originales (`Historico IPC.xlsx`,
`Historicocertificacionsuperfinancieratasasdeinteres.xls`, `historicodtf.xlsx`) con
`openpyxl`/`xlrd`, sin interpretar ni redondear nada — son los valores tal cual vienen en la
celda. Fecha de extracción: 2026-08-20.

## Archivos

- **`ipc_mensual_dane_2003_2026.csv`** — `anio, mes, mes_nombre, indice_ipc_base_dic2018_100`.
  279 filas, enero-2003 a marzo-2026 (152.27 en dic-2025, sube a 154.07/155.73/156.94 en
  ene/feb/mar-2026; abril-2026 en adelante todavía no certificado). Fuente: DANE.
  **Corrección sobre lo que dice hoy el Sprint 80:** el propio sprint afirma que la tabla llega
  hasta "Abril-2026 (Abril=149.66)" — extrayendo directamente del `.xlsx` esto es incorrecto:
  149.66 es **abril-2025**, no 2026 (encaja entre marzo-2025=148.68 y mayo-2025=150.14). El
  último mes real disponible es **marzo-2026=156.94**. Quien trabaje el Sprint 80 debe usar este
  CSV como fuente de verdad, no la cita textual del sprint.

- **`tasas_certificadas_superfinanciera_1971_2026.csv`** — `resolucion, fecha, vigencia_desde,
  vigencia_hasta, corriente, bancario_corriente, creditos_ordinarios_libre_asignacion`. 424
  filas, 29-oct-1971 a 30-abr-2026, **verbatim** (sin decidir qué columna mapea a "IBC" en cada
  época — esa decisión de diseño la sigue necesitando el Sprint 81, documentada en
  `Preguntas-Para-Abogado-Abiertas.md`, no la resuelve este CSV). Fuente: Superintendencia
  Financiera de Colombia.

- **`dtf_semanal_banrep_1984_2026.csv`** — `fecha, dtf_90_dias_pct, cdt_180_dias_pct,
  cdt_360_dias_pct`. 2198 filas, 1984-01-20 a 2026-02-27. Fuente: Banco de la República.

- **`mortalidad_invalidos_res0585_1994.csv`** — `sexo, edad, lx, dx, qx_por_mil`. 222 filas: hombres (`M`) y
  mujeres (`F`), edades 0 a 110, con los valores tal como vienen (salvo una corrección, ver abajo). Fuente: tablas de mortalidad de inválidos de la
  Resolución 0585 del 11 de abril de 1994 (Superintendencia Bancaria), tomadas del **Anexo 7 del Título IV de la
  Parte II de la Circular Básica Jurídica de la Superintendencia Financiera**. Se extrajo el 08/12/2026 con un
  programa que lee el texto del PDF, no se digitó a mano. Comprobación aritmética de cada fila (`lx − dx = lx` de la
  edad siguiente y `qx = dx / lx × 1000`):
  - **Hombres, edad 5 (valor corregido):** el anexo trae `dx = 13814.006`, pero `lx` de los 5 y de los 6 años
    (928048.9182 y 914234.2176) y `qx = 14.886` dan `dx = 13814.7006`: al anexo le falta un dígito. **El CSV trae el
    valor corregido, `13814.7006`**; el valor original del anexo es `13814.006` (decisión de José, 08/12/2026). Es el
    único valor del archivo que no está tal como viene.
  - En 56 filas, `lx − dx` difiere del `lx` siguiente en milésimas (como máximo 0,005): la tabla trae 4 decimales
    y es redondeo de la original.
  - Desde los 106 años, `qx` difiere de `dx / lx` en milésimas porque `lx` es muy pequeño y solo tiene 4
    decimales. Es redondeo, no un error.
  - El despacho pidió doble digitación (Sprint 131, bloque K). En su lugar se le muestra esta extracción,
    verificada fila por fila, como respaldo para que la valide (pregunta del bloque K en
    [Preguntas-Para-Abogado-Abiertas.md](../despacho/Preguntas-Para-Abogado-Abiertas.md); tarjeta #29). Hasta que
    responda, el cálculo actuarial no la usa.

## Para quien trabaje los Sprints 80/81/82

Usar estos CSV en vez de `docs/Archivos de referencia abogado/` como fuente de datos — son
accesibles en cualquier clon del repositorio. La carpeta
original gitignoreada sigue siendo la fuente primaria para auditoría/verificación manual si hace
falta releer el documento original completo (con su formato, resoluciones citadas, etc.), pero
ya no es necesaria para cargar los datos al motor.
