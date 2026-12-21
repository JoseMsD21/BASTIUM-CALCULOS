# Changelog

Todos los cambios notables de este proyecto se documentan en este archivo.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/), y este proyecto usa
[Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

### Cobro coactivo tributario con término de 5 años (Sprint 131, bloque N, parte 2; PR #172)

- En el área Tributario, el "Tipo de proceso" de la obligación ofrece "Cobro coactivo de impuestos": el programa
  muestra "Prescripción de 5 años (Estatuto Tributario, art. 817)" con su fecha de vencimiento, contada desde la fecha
  de origen y sin interrupciones (avisa que, si hubo mandamiento de pago, concordato o liquidación forzosa, el
  vencimiento real es posterior). Las alertas de vencimiento del Dashboard usan esa fecha.
- Ninguna cifra de liquidación cambia. Respaldo: respuesta del despacho del 27/11/2026 (Sprint 122 P3).

### Vistas con y sin indexación: Pensional y suma por orden expresa (Sprint 131, bloque M, parte 2; PR #171)

- La regla que decide si indexación e intereses moratorios se suman (`permitir_suma_indexacion_intereses`) incluye
  ahora el área Pensional: no se suman, igual que en Laboral y Comercial (art. 141 de la Ley 100 de 1993).
- Si la providencia ordena expresamente ambos conceptos, la suma se permite en cualquier área y la vista "Ver con/sin
  indexación" imprime "Suma de indexación e intereses moratorios por orden expresa de la providencia: <orden>" en
  lugar del aviso "no se suman". El campo en pantalla para escribir la orden llegará en otra parte del bloque M.
- Ninguna cifra cambia. Respaldo: respuesta del despacho del 27/11/2026 (Sprint 120 P8) y del 29/11/2026 (repregunta
  131 P2).

## [0.3.0] - 2026-12-20

**Resumen:** reúne lo integrado desde la 0.2.0 (2026-12-02), sin esperar el cierre del Sprint 131; el resto de ese
sprint sale en la 0.4.0. Lo principal:

- **Gestor de casos (modo demostración):** casos, clientes, documentos, borradores, vigilancia judicial, contraseñas,
  respaldos cifrados e interfaz web local. Todavía sin datos reales.
- **Sprint 131 integrado:** formato colombiano (A), redondeo por tramo (B), pagos anticipados (E) y suspensión de
  intereses tributarios (G) completos; partes de calendario y plazos (D), laboral (F), retroactivo pensional (H), fruto
  civil (J), vistas con y sin indexación (M) y módulos aprobados (N).
- **Reorganización del repositorio:** documentos por carpetas, `app/` ordenada por capas, migraciones junto a la
  base, formato de código uniforme y pruebas que vigilan el orden.
- **Documento explicado (PDF y Word)** y tipo de proceso en el formulario de la obligación (cambios pedidos el
  01/12/2026).

**Lo que cambia cifras respecto a la 0.2.0** (cada caso, con su ejemplo, está en su entrada más abajo):

- Tributario: con demanda contenciosa, el interés moratorio queda suspendido hasta la ejecutoria (art. 634 par. 2
  E.T.) y se quitó el "+ 11 días" (bloque G).
- Laboral: auxilio de transporte también con salario mensual de hasta 2 SMMLV (bloque F, PR #121); promedio de las
  horas extra en la base de cesantías, intereses, prima e indemnizaciones (bloque F, PR #108); incapacidades con el
  piso del salario mínimo (bloque N, PR #168); aportes con la tarifa del año de causación y valor de la hora con las
  horas de la Ley 2101 solo en los casos que cada entrada indica (PR #161 y #162).
- Pensional: intereses de mora del art. 141 con la tasa de usura vigente al pago, por defecto (bloque H; el motor aún
  no tiene pantalla).

El detalle sigue a continuación.

### Incapacidades con piso del salario mínimo, salario integral y prescripción tributaria (Sprint 131, bloque N, parte 1; PR #168)

- Laboral: el valor diario de cada tramo de una incapacidad (empleador, EPS o ARL) nunca baja del salario mínimo
  diario del año de la fecha final de la incapacidad (Ley 100 de 1993, art. 227). Cambia cifras solo con IBC inferior
  al mínimo: con IBC de 1.000.000 y SMMLV 2025 de 1.423.500, 2 días de incapacidad común a cargo del empleador pasan de
  $44.446,67 a $94.900,00.
- Motores nuevos, todavía sin pantalla: salario integral (piso de 13 SMMLV, CST art. 132) y prescripción de la acción
  de cobro tributaria (5 años, E.T. arts. 817 y 818, con reinicio por mandamiento de pago, concordato y liquidación
  forzosa, y suspensión en días; la facilidad de pago solo genera alerta).
- Respaldo: respuesta del despacho del 27/11/2026, Sprint 122 P3.

### Vistas con y sin indexación: aviso de que no se suman (Sprint 131, bloque M, parte 1; PR #167)

- En Laboral y Comercial, la vista "Ver con/sin indexación" muestra el aviso fijo "Indexación e intereses moratorios
  compensan el mismo fenómeno; no se suman salvo orden expresa de la providencia.", igual en las dos vistas. No
  aparece en Civil con el interés del 6 % ni en Comercial con pacto expreso de indexación, porque ahí el 6 % se
  calcula sobre el capital indexado. Respaldo: respuesta del despacho del 29/11/2026 (repregunta 131 P2) y Sprint 120
  P8.
- En Laboral, con indemnización moratoria del art. 65 CST e indexación marcadas, además de "Doble Actualización
  Prohibida" aparece "Indexación e intereses moratorios no se suman sobre el mismo capital", también en la sección
  "Advertencias" del PDF y del Word.
- Ninguna cifra cambia: solo se agregan avisos.

### Laboral: valor de la hora ordinaria con las horas mensuales de la Ley 2101 en horas extra (Sprint 131, bloque F, parte 9; PR #162)

- En "Agregar horas extra" el campo "Valor hora ordinaria" se puede dejar vacío: se calcula como salario del contrato
  ÷ horas mensuales de la Ley 2101 vigentes en la fecha de causación (235, 230, 220 o 210) y se guardan todos los
  decimales. Lo digitado prevalece. La línea "Hora sugerida" muestra el valor y el divisor. Respaldo: respuesta del
  despacho del 27/11/2026 (Sprint 122).
- Antes del 15/07/2023 no se sugiere valor y hay que digitarlo (divisor pendiente de confirmar con el despacho).
- **Cambia cifras** solo en horas extra nuevas guardadas con el valor vacío (antes no era posible); ninguna fila ni
  valor de referencia existente cambia. Salario $3.000.000: 10/08/2025 → $13.636,36 por hora; 15/07/2026 → $14.285,71.

### Laboral: cotizaciones de pensión y salud con la tarifa del año de causación (Sprint 131, bloque F, parte 8; PR #161)

- Con la casilla "Incluir cotizaciones de seguridad social no pagadas", pensión y salud se calculan por año
  calendario con la tarifa de cada año (pensión 13,5 % en 2003 hasta 16 % desde 2008; salud 12 % hasta 2006 y 12,5 %
  desde 2007), no con la del año de terminación. Los días anteriores a 2003 no suman y la liquidación muestra el aviso
  "Tarifa anterior a 2003 pendiente de carga". Respaldo: respuesta del despacho del 27/11/2026 (Sprint 119 P3).
- **Cambia cifras** solo en contratos que cruzan años con tarifas distintas (hasta 2007) o empiezan antes de 2003. Con
  salario de $3.000.000 del 01/12/2006 al 01/02/2007, la pensión pasa de $992.000,00 a $961.000,00 y la salud de
  $775.000,00 a $759.500,00. ARL, FSP y el IBC no cambian.

### Laboral: fuero sindical y estabilidad reforzada con su término en el tipo de proceso (Sprint 131, bloque F, parte 7; PR #160)

- En el formulario de obligaciones del área Laboral, "Tipo de proceso" ofrece tres opciones nuevas: "Fuero sindical:
  acción del trabajador", "Fuero sindical: acción del empleador" (Ley 2452 de 2025, art. 298) y "Estabilidad laboral
  reforzada (reintegro)" (art. 300). El formulario muestra el término, su norma y la fecha de vencimiento, y el
  Dashboard la usa en las alertas de plazos próximos a vencer.
- El régimen (nuevo CPT o el anterior) se elige por la fecha de radicación de la demanda; como la pantalla aún no la
  pide, se toma la fecha de hoy y el texto lo dice (supuesto por confirmar con el despacho). Ninguna cifra de
  liquidación cambia.

### Fruto civil: saldo neto y base de las costas como filas del resultado (Sprint 131, bloque J, parte 5; PR #159)

- El saldo neto de los frutos (frutos − expensas − mejoras) y la base de las costas, cuando no es el total de los
  frutos, salen como filas informativas al final de la tabla del fruto civil y en el PDF/Word, con importe 0,00: no se
  suman al capital. Los avisos se mantienen. Ninguna cifra cambia y con los valores por defecto no aparece ninguna fila
  nueva. Con esto el bloque J queda completo.

### Gestor de casos: contraseñas e inicio de sesión (2026-12-09)

- Sprint 131, bloque P (lo pidió el despacho el 27/11/2026): cada usuario del gestor entra con su contraseña desde
  la pantalla *Ingresar*, y la bitácora registra a su nombre lo que hace (ingresos, salidas e intentos fallidos
  incluidos).
- Se guarda solo una huella scrypt de la contraseña (mínimo 10 caracteres). Cinco intentos fallidos bloquean al
  usuario 15 minutos; la sesión vence tras 8 horas sin uso o al cerrar Bastium.
- El administrador activa el acceso poniendo su contraseña en *Ajustes → Acceso con contraseña* y entrega a los demás
  una contraseña temporal que deben cambiar al entrar. Con el acceso activo, solo un administrador gestiona usuarios.
- Orden nueva `python -m app.gestor clave-temporal [usuario]` para recuperar el acceso desde el equipo, y `estado`
  dice si el acceso está activo. Migración 004 de la base del gestor (columnas nuevas en `usuarios`).
- Mientras nadie tenga contraseña, el gestor funciona igual que antes. Sigue solo en modo demostración: faltan los
  permisos por rol y el cifrado en reposo.

### Fruto civil en la pantalla: expensas necesarias y mejoras útiles (Sprint 131, bloque J, parte 4; PR #148)

- El formulario del fruto civil captura las expensas necesarias (art. 965 C.C.) y, en buena fe, las mejoras útiles
  (art. 966 C.C.), una por línea, con el criterio de mejoras (valor de las obras por defecto o mayor valor venal); se
  validan al guardar y se guardan en tres columnas nuevas de `obligaciones` (migración automática).
- Si hay expensas o mejoras, la liquidación muestra un aviso (también en el PDF/Word) con sus totales y el saldo neto
  de los frutos, solo informativo: no se descuenta del total liquidado. Con los valores por defecto ninguna cifra
  cambia y no aparece ningún aviso nuevo.

### Indemnización de perjuicios: arquitectura decidida (Sprint 97, 2026-12-09)

- La indemnización de perjuicios extracontractual se construirá dentro del área Civil, como un tipo de obligación
  nuevo, y no como séptima área. Orden: daño emergente (X1), lucro cesante de la víctima (X2, X10), de familiares por
  muerte (X3 a X5) y del pensionado de fondo privado (X8). Pregunta nueva al despacho sobre qué variantes litiga.
  Todavía no cambia código ni cifras.

### Calendario de versiones (2026-12-09)

- La 0.3.0 ya no espera el cierre del Sprint 131: sale en diciembre de 2026 con el gestor de casos en modo
  demostración, la reorganización del repositorio y los bloques del Sprint 131 ya integrados. El cierre del Sprint 131
  pasa a la 0.4.0, lo pedido por el despacho para después pasa a la 0.5.0 y las fases de la plataforma que faltan
  empiezan en la 0.6.0 (`CONTRIBUTING.md`, sección "Versiones").

### Fruto civil en la pantalla: buena fe, equidad y base de costas (Sprint 131, bloque J, partes 2 y 3; PR #141 y #144)

- El formulario del fruto civil captura la posesión de mala fe (por defecto) o de buena fe con la fecha de
  contestación, el descuento de equidad del 15 %, la base de las costas y el avalúo del derecho disputado; se guardan
  en cinco columnas nuevas de `obligaciones` (migración automática) y la liquidación Civil/Familia los aplica.
- La liquidación avisa cuándo se usó la buena fe, el descuento de equidad o una base de costas distinta al total de
  los frutos, con el valor correspondiente (también en el PDF/Word). Con los valores por defecto ninguna cifra cambia
  y no aparece ningún aviso nuevo.

### Gestor de casos: respaldos cifrados (2026-12-09)

- Sprint 131, bloque P (lo pidió el despacho el 27/11/2026, Sprint 123 P8): copia diaria automática de la base, los
  documentos y la configuración del gestor, cifrada con AES-GCM de 256 bits, con su huella SHA-256 registrada.
- La llave se guarda con la cuenta de Windows del equipo y se entrega una sola vez como clave de recuperación para
  imprimir; con ella se restaura en otro equipo.
- Copia fuera del equipo en una segunda carpeta que elige el despacho (USB, disco externo o carpeta sincronizada).
- Prueba de restauración trimestral con constancia en `registros/pruebas_restauracion.md`, y orden `restaurar`
  que nunca escribe sobre los datos en uso. Todo desde *Ajustes → Respaldos cifrados* o el lanzador.
- Ajustes del gestor ya no menciona llaves de IA ni el buzón judicial, que no están en esta versión.

### Dependencia nueva: cifrado de los respaldos del gestor (2026-12-09)

- `cryptography` en `requirements-app.txt`, para que el gestor de casos cifre sus respaldos con AES-GCM (Sprint 131,
  bloque P: copia cifrada diaria, pedida por el despacho el 27/11/2026, P8). Trae `cffi` y `pycparser`; se instala
  ya compilada en Windows y Linux para Python 3.13 a 3.15. Todavía ningún módulo la usa: llega en el PR de los
  respaldos.

### Pregunta al despacho: datos reales en el gestor (2026-12-09)

- Preguntas Abiertas, Sprint 131, bloque P: cifrado de la base y los documentos (cifrado de disco del equipo o
  cifrado propio del gestor), qué equipos usarán el gestor y qué puede hacer cada rol.

### Documentación del gestor de casos (2026-12-09)

- Guía de usuario (sección 8), FUNCIONALIDADES y README: el gestor de casos y cómo abrir su demostración.
- Nueva [Guía de formatos del gestor](docs/usuario/GUIA_FORMATOS_GESTOR.md): cómo diseñar en Word los formatos del
  despacho (variables, listas, tablas y metadatos), adaptada de la guía que trajo la suite.
- Pendientes, Sprint 123: estado de la integración por fases y lo que falta (bloque P, IA externa, revisión del
  catálogo por el despacho, API).

### Gestor de casos: interfaz web local, solo en demostración (2026-12-08)

- Fase 5 de la suite del despacho (ADR-010): `app/gestor/web/`, la interfaz del gestor en el navegador (casos,
  clientes, documentos, blindaje, conocimiento, avisos, calidad y ajustes), y el lanzador `python -m app.gestor`.
  Solo escucha en 127.0.0.1, con llave de sesión por arranque, ficha CSRF y sin recursos de internet.
- Hasta el Sprint 131, bloque P, solo corre en modo demostración: `python -m app.gestor demo` crea una carpeta con
  datos ficticios y las demás órdenes se niegan fuera de ella.
- Montos en letras de la web con la pieza única de la aplicación (`app.core.letras`, estilo «escrito»).
- Corregido: el aviso «Liquidación actualizada» del cálculo automático se perdía porque usaba un nivel que la
  bandeja no acepta; ahora queda como informativo.
- Corregido: `importar-actuaciones` con un archivo que no existe explica el error en lugar de mostrar un rastro
  de Python.

### Dependencias nuevas: interfaz web local del gestor (2026-12-08)

- `starlette` (la aplicación web), `python-multipart` (formularios y carga de archivos) y `uvicorn` (el servidor,
  que solo escucha en 127.0.0.1) en `requirements-app.txt`, para la interfaz del gestor de casos (fase 5 de la
  suite, ADR-010). Las tres son Python puro; traen `anyio`, `h11` y `click`. El lanzador todavía no las exige al
  abrir: el gestor solo se abrirá en modo demostración.

### Gestor de casos: vigilancia judicial, calidad y armado del sistema (2026-12-08)

- Fase 4 de la suite del despacho en `app/gestor/` (ADR-010): vigilancia del expediente (consulta pública de la Rama
  Judicial por radicado, página pública del juzgado, carpeta sincronizada del expediente virtual e importación
  manual de actuaciones), con término provisional y aviso en la bandeja interna; control de calidad; y
  `sistema.py`, que arma todos los servicios del gestor.
- Solo sale del equipo la consulta pública que autorizó el despacho (P6): el radicado o la dirección pública del
  juzgado, con pausa y sin credenciales; las pruebas comprueban qué se envía. No se integran el buzón judicial por
  IMAP (el despacho pidió evitar el uso de las credenciales del correo) ni los avisos por correo o Telegram.

### Gestor de casos: flujo de borradores (2026-12-08)

- Fase 3b de la suite del despacho en `app/gestor/` (ADR-010): el flujo que lleva un caso hasta el borrador
  (diagnóstico de lo que falta, preguntas al abogado, cálculo automático, redacción, verificación y la revisión de la
  contraparte con su "blindaje"). Sin IA, la revisión de la contraparte se hace con reglas (prescripción, abonos,
  anexos faltantes).
- El borrador nunca sale del equipo: se prepara como correo `.eml` en la carpeta de datos (con el escrito adjunto, o
  solo con su ruta) y el abogado decide si lo envía. El envío por SMTP de la suite original espera el Sprint 131,
  bloque P; una prueba confirma que, aunque haya servidor y clave configurados, no se envía nada.

### Gestor de casos: documentos y verificador (2026-12-08)

- Tercera fase de la suite del despacho en `app/gestor/` (ADR-010): escritos `.docx` desde las plantillas del
  despacho (demandas y memoriales por área y proceso, con su diccionario de campos y lista de anexos), paquete del
  escrito con huellas (y PDF si el equipo tiene LibreOffice) y el verificador, que coteja datos, cifras, fechas,
  montos en letras y citas antes de entregar un borrador.
- Montos en letras con dos estilos en una sola función (`app.core.letras.monto_en_letras`): `"liquidacion"` (el de
  siempre, en el PDF y el Word de la liquidación, que no cambian) y `"escrito"` (el del despacho para sus escritos:
  "DOS MILLONES DE PESOS CON CINCUENTA CENTAVOS M/CTE"); se comprobaron 20.017 montos contra la suite.
- Todavía sin pantalla ni interfaz: no cambia nada de lo que el despacho usa hoy.

### Dependencia nueva: jinja2 (2026-12-08)

- `jinja2` (con `markupsafe`) en `requirements-app.txt`: lo necesitan las plantillas `.docx` de los escritos del
  gestor de casos, que el despacho escribió con jinja2 (fase 3 de la suite, ADR-010). Es una biblioteca pura de
  Python, sin código nativo. El lanzador todavía no la exige al abrir: el gestor aún no tiene pantalla.

### Gestor de casos: casos, clientes, conocimiento y extracción (2026-12-08)

- Segunda fase de la suite del despacho en `app/gestor/` (ADR-010): puente al motor de cálculo (`motor.py`), casos
  con su catálogo de 21 procesos, clientes, conocimiento (corpus local y citas) y extracción de datos del relato.
- La IA queda solo en modo local: aunque haya llaves configuradas en el equipo, no se crea ningún proveedor y cada
  tarea sigue sin IA (prueba en `tests/gestor/agentes/`).
- Una sola pieza por función: los plazos usan el calendario de `app/engine/temporal/` (se compararon unos 23.000
  plazos de 2024 a 2028 contra el de la suite). Los plazos de tutela quedan bloqueados hasta que el despacho
  responda cómo se cuentan (pregunta nueva del Sprint 132).
- Todavía sin pantalla ni interfaz: no cambia nada de lo que el despacho usa hoy.

### Gestor de casos: fundación (2026-12-08)

- Primera fase de la suite de gestión del despacho (PR #93), ahora en `app/gestor/` (ADR-010): núcleo (huella de
  verificación, reloj en hora de Colombia, texto, fechas en letras y errores) y plataforma (base SQLite propia con
  migraciones, bitácora encadenada e inmodificable, usuarios y roles, módulos por licencia, respaldos con
  manifiesto de huellas y eventos con bandeja de salida).
- Sin ninguna salida hacia afuera: una prueba de arquitectura impide que el gestor use red, correo o IA externa
  hasta el Sprint 131, bloque P. Los números en letras salen de `app.core.letras` (una sola pieza por función).
- Todavía no tiene pantalla ni interfaz: no cambia nada de lo que el despacho usa hoy.
### Cierre de la reorganización del repositorio (2026-12-08)

- Última pasada de rutas en la documentación vigente: el ADR-002 dice dónde viven hoy las migraciones
  (`database/migraciones/`), una ruta vieja de pruebas en Pendientes apunta a `tests/casos`, y una nota aclara que
  las fuentes oficiales se guardan en `docs/datos/`.
- El índice de `docs/` enlaza el mapa de "dónde va cada archivo" de `CONTRIBUTING.md`.

### Formato de código uniforme (2026-12-08)

- Todo el código Python queda con el formato de ruff (145 archivos reformateados, sin cambios de lógica: el árbol
  de sintaxis de cada archivo es el mismo, salvo espacios sobrantes al final de 3 comentarios).
- El CI ahora revisa el formato (`ruff format --check`): un archivo sin formatear hace fallar el PR.
- La versión de destino de ruff pasa de 3.15 a 3.13, la mínima que soporta BASTIUM: con 3.15, el formateador
  escribía `except A, B:` sin paréntesis, que solo entienden 3.14 y 3.15.

### Plantillas de GitHub al día (2026-12-08)

- Nueva plantilla de issue **"Tarjeta de sprint"**: hallazgos, qué se va a hacer, definición de hecho, dependencias
  (preguntas al despacho) y si cambia cifras; la tarjeta entra en Backlog.
- La plantilla de PR pide `Closes #N` o `Parte de #N`, pruebas en su carpeta espejo, `tests/proyecto/` en verde y la
  etiqueta `cambia-cifras` cuando cambian resultados; agrega el tipo `refactor`.
- `CODEOWNERS`, `CONTRIBUTING.md` y el comentario del CI describen la regla de `main` tal como está hoy.

### Migraciones junto a la base de datos (2026-12-08)

- Las 28 migraciones pasan de `scripts/` a `database/migraciones/` (mismos nombres) y sus pruebas a
  `tests/database/migraciones/`. La app las sigue aplicando sola al arrancar; se comprobó sobre una copia de una base
  de julio, que quedó al día, y una segunda pasada no cambia nada.
- `scripts/` queda solo con herramientas que se corren a mano o desde GitHub (tablero, recálculo histórico, medición
  de velocidad y el ejemplo de liquidación).

### Reglas por área en un archivo por área (2026-12-08)

- `app/services/area_strategy.py` (2.896 líneas) pasa a ser la carpeta `app/services/area_strategy/`: `comun.py`
  (constantes, auxiliares y la clase base) y un archivo por área (`civil_familia.py`, `comercial.py`, `laboral.py`,
  `sancionatorio.py`, `honorarios.py`, `tributario.py`), igual que sus pruebas. El código de cada clase es idéntico
  al anterior y los imports `from app.services.area_strategy import ...` siguen funcionando.

### `app/` ordenada (2026-12-08)

- Las fechas del motor quedan en una sola carpeta: `app/engine/time/` (calendario judicial, ley aplicable y
  notificación por mensaje de datos) se une a `app/engine/temporal/`.
- La clase de tasas pasa de `app/engine/financial/rate.py` a `app/engine/interest/rate.py`; `financial/` desaparece.
- Se quita código que nada usaba: `app/engine/payments/` (vacío), `app/engine/math/parsers.py` y las pantallas de
  marcador "Acerca de" y "Reportes", que nunca se implementaron ni estaban en el menú.
- Cada cálculo del motor que todavía no tiene pantalla queda anotado con su tarjeta en
  `tests/proyecto/test_codigo_alcanzable.py`.
- Mapa de lo que va en cada carpeta de `app/` en [CONTRIBUTING.md](CONTRIBUTING.md#dónde-va-cada-archivo).

### Raíz del repositorio ordenada (2026-12-08)

- Los íconos y los temas claro y oscuro pasan de `resources/` a `app/assets/iconos/` y `app/assets/temas/`: todo lo
  visual queda en `app/assets/`.
- El ejemplo de liquidación pasa de `exports/scripts/` a `scripts/generar_liquidacion_demo.py`; su PDF sale en
  `salidas/` (ignorada por git).
- Se quitan `resources/`, `exports/` y `logs/` (esta última estaba vacía: el registro de errores siempre se guardó en
  `%LOCALAPPDATA%\BASTIUM\bastium.log`, y así lo dicen ahora el ADR-005 y el plan de mantenimiento).
- La configuración de pytest pasa de `pytest.ini` a `pyproject.toml`, y `requirements.txt` incluye
  `requirements-app.txt` en vez de repetir su lista.
- Mapa de la raíz en [CONTRIBUTING.md](CONTRIBUTING.md#dónde-va-cada-archivo).

### Pruebas que vigilan el orden del repositorio (2026-12-08)

- Nuevas pruebas en `tests/proyecto/` que fallan si se rompe la estructura: carpetas de `tests/` sin su par en el
  código, archivos sueltos o `__init__.py` en `tests/`, archivos nuevos en la raíz o en `docs/` fuera de su lista,
  enlaces rotos en la documentación y módulos que ni la aplicación ni los scripts usan. Las reglas están en
  [CONTRIBUTING.md](CONTRIBUTING.md#dónde-va-cada-archivo).
- 18 módulos que hoy no se alcanzan desde la aplicación quedan anotados en `SIN_CONECTAR` para revisarlos en la
  reorganización de `app/`; la lista solo puede achicarse.

### Aportes a pensión y salud con la tarifa del período (Sprint 131, bloque F; PR #131)

- Nuevo cálculo de los aportes a pensión y salud con la tarifa del año en que se causó el aporte (no la del pago):
  pensión 13,5 % (2003) hasta 16 % (desde 2008); salud 12 % hasta 2006 y 12,5 % desde 2007. Empleador y trabajador
  por separado; antes de 2003 el período queda bloqueado con una alerta. Respuesta del despacho del 27/11/2026.
- El motor aún no está en ninguna pantalla; ninguna cifra cambia.

### Valor de la hora con las horas de la Ley 2101 (Sprint 131, bloque F; PR #126)

- Nuevo cálculo del valor de la hora ordinaria: salario mensual entre 235 (desde el 15/07/2023), 230 (desde el
  15/07/2024), 220 (desde el 15/07/2025) o 210 (desde el 15/07/2026) horas; antes, 240. Guarda los decimales hasta el
  final. Respuesta del despacho del 27/11/2026.
- El motor aún no está en ninguna pantalla (el valor de la hora se sigue digitando); ninguna cifra cambia.

### Auxilio de transporte con salario mensual (Sprint 131, bloque F; PR #121)

- El auxilio de transporte ahora también se suma en contratos laborales con **salario mensual** de hasta 2 SMMLV
  (antes solo con salario pactado por día): entra en cesantías, intereses a las cesantías y prima, no en vacaciones.
  **Cambia cifras:** contrato 2020 con salario $1.000.000 pasa de $2.620.000,00 a $2.838.050,48.
- En trabajo por días, el tope de 2 SMMLV se compara con el salario devengado en el mes (por defecto) y, si la
  lectura por tiempo completo daría otro resultado, aparece una alerta. Respuesta del despacho del 27/11/2026.

### Prescripción laboral de la Ley 2452 (Sprint 131, bloque F; PR #116)

- Nuevo cálculo de la prescripción de las acciones laborales con el nuevo Código Procesal del Trabajo: acción
  ordinaria y ejecutiva 3 años; fuero sindical 1 año (antes 2 meses); estabilidad reforzada 2 años (antes 3). El
  régimen se elige por la fecha de radicación de la demanda.
- Tiene en cuenta el reclamo escrito (una sola vez), el reconocimiento del deudor, los días de suspensión y la
  interrupción por la demanda, con alerta cuando la notificación al demandado llega después del año del art. 318.
- El motor aún no está en ninguna pantalla; ninguna cifra cambia.

### Pruebas reorganizadas y código sin uso eliminado (2026-12-08)

- `tests/` organizada como **espejo de `app/`** (`tests/engine/<submódulo>/`, `tests/services/`, `tests/views/`…),
  más `tests/casos/` (casos completos) y `tests/proyecto/` (arquitectura, documentación, instalador, versión). La
  convención está en [CONTRIBUTING.md](CONTRIBUTING.md#dónde-va-cada-prueba).
- Los tres archivos de prueba más grandes se partieron por área o tema: `tests/services/area_strategy/`,
  `tests/views/obligaciones/` y `tests/views/expediente_detalle/`.
- Conexiones SQLite: la suite ya no deja ninguna abierta (de ~660 avisos a 0 en la corrida con cobertura) y una
  conexión sin cerrar ahora hace fallar las pruebas (seguimiento de la tarjeta #68).
- Se quitó código que ya nada usaba: el de la versión de consola (`FamilyLawCalculator`, `TimelineEngine`,
  `AlimentosLiquidationService`, `ObligationStatus`, el PDF legado de alimentos y su gráfica, el extractor de texto
  `LegalTextExtractor` con su `DatoFaltanteError`) y utilidades que duplicaban lo que el motor ya hace (`Money`,
  `Percentage` y `Calculator` frente a `Decimal`, `Rate` y `Rounding`; `FinancialEntry`/`Ledger`; `MonthlyInterest` y
  `CompoundInterest`). La librería `rich`, que solo usaba el extractor, sale de las dependencias: el instalador descarga
  un paquete menos. Ninguna cifra cambia.

### Documentación reorganizada y tablero sin columna "Hecho" (2026-12-08)

- `docs/` organizada por carpetas según quién la usa: `producto/`, `usuario/`, `equipo/`, `arquitectura/`,
  `despacho/`, `plan/`, `identidad/`, `datos/` e `historico/`. El índice es [docs/README.md](docs/README.md). Los
  archivos se movieron conservando su historial; los enlaces y las rutas citadas en el código se actualizaron.
- `Pendientes.md` queda solo con los sprints activos; los 121 terminados pasan completos, con el mismo título, a
  [Sprints-Terminados.md](docs/plan/Sprints-Terminados.md).
- En el tablero, lo terminado se **archiva** (sigue en "Archived items") en vez de ir a una columna "Hecho".
- Se quitaron 15 fuentes que no se usaban (las 3 que usa la aplicación siguen en `app/assets/fonts/`).
- Python mínimo documentado: 3.13 (lo que prueba la integración continua y lo que instala el instalador).

### Pago anticipado en el formulario de la obligación (Sprint 131, bloque E; PR #112)

- En Civil/Familia y Comercial, el formulario de la obligación permite elegir qué hacer con un pago anticipado
  (*imputar a la cuota más próxima*, por defecto, o *saldo a favor en la fecha de vencimiento*) y marcar **mutuo con
  intereses pactados** (agrega la alerta de posible perjuicio al acreedor, Art. 1554 y 2229 C.C.). Respuesta del
  despacho del 27/11/2026, Sprint 118 P4.
- Columnas nuevas `obligaciones.pago_anticipado_modo` y `obligaciones.mutuo_con_intereses_pactados`, con migración
  automática al arrancar. Sin tocar los campos, ninguna cifra cambia.

### Suspensión de intereses tributarios por demanda (Sprint 131, bloque G; PR #109)

- **Cambia cifras (Tributario):** con demanda contenciosa, el interés moratorio corre hasta el mes 24 de la admisión
  inclusive y queda suspendido hasta la **ejecutoria** inclusive (art. 634 par. 2 E.T.); se quitó el "+ 11 días" de
  la notificación, que la norma no tiene. Campo nuevo **Fecha de ejecutoria** (constancia secretarial, opcional;
  columna `obligaciones.fecha_ejecutoria` con su migración); sin ella se estima con 10 días hábiles de apelación más
  uno ("ejecutoria estimada"), y sin sentencia queda "suspensión en curso". Ejemplo: notificación 10/03/2024 sin
  constancia → el interés vuelve el 27/03/2024 (antes el 21/03). Respuesta del despacho del 27/11/2026, Sprint 120 P1
  y 121 P4.

### Horas extra en la base de prestaciones (Sprint 131, bloque F, parte 2; PR #108)

- **Cambia cifras (Laboral):** el promedio mensual de las horas extra registradas entra en la base de cesantías,
  intereses a las cesantías, prima e indemnizaciones de los arts. 64 y 65 CST; no entra en vacaciones (art. 192
  num. 1 CST) y aparece la alerta "Vacaciones liquidadas sin horas extra (CST, art. 192, num. 1)". Sin indicador de
  habitualidad. Ejemplo: contrato 2020 con salario $3.000.000 y 10 h HED a $10.000: prestaciones de $7.860.000,00 a
  $7.882.083,35. Solo cambian los contratos con horas extra. Respuesta del despacho del 27/11/2026, Sprint 121 P1.

### Tablero del equipo (2026-12-08, PR #103)

- **Arreglo:** el flujo *Sincronizar tablero* usa un grupo de concurrencia por issue o PR (y uno para el espejo
  programado). Antes compartían un solo grupo y GitHub cancelaba los eventos que llegaban casi a la vez (el
  01/12/2026, 7 de 9 movimientos seguidos se perdieron y algunas tarjetas quedaron con dos etiquetas `estado:*`).

### Fruto civil (Sprint 131, bloque J; respuesta del despacho del 27/11/2026)

- El motor del fruto civil distingue al poseedor de buena fe (frutos desde la contestación de la demanda) y de mala fe
  (desde el inicio de la posesión, el valor por defecto y el comportamiento anterior), según los arts. 964 a 966 C.C.
- Nuevos: descuento de equidad del 15 % cuando no se prueban gastos ordinarios; expensas necesarias (siempre se
  abonan) y mejoras útiles (solo en buena fe, hechas antes de contestar) con el saldo neto de frutos; base de las
  costas separada del capital (`base_costas_frutos`: total de frutos, derecho disputado o ambos).
- Con los valores por defecto ninguna cifra cambia. Las opciones nuevas aún no están en la pantalla.

### Retroactivo pensional (Sprint 131, bloque H; respuesta del despacho del 27/11/2026)

- **Cambia cifras:** los intereses de mora del art. 141 de la Ley 100 se liquidan por defecto con la tasa de usura
  vigente al pago (la de la fecha de corte) sobre todos los días de mora (`modo_tasa_art141 = VIGENTE_AL_PAGO`). La
  tasa de cada período (`POR_PERIODO`) queda como alterno y su total viene siempre en el mismo resultado. Si la tasa
  del corte no está certificada, la mora queda pendiente de certificación.
- La mora de las mesadas atrasadas corre desde el vencimiento del plazo para reconocer la pensión (4 meses, Ley 797;
  2 meses, Ley 717) cuando se indica la fecha de la solicitud completa.
- Nuevo reajuste anual `IPC_CON_PISO_SMMLV` (art. 14 Ley 100) y número de mesadas (13 o 14) deducido del Acto
  Legislativo 01 de 2005 cuando no se indica.
- El motor aún no está en ninguna pantalla.

### Cambios pedidos por el despacho el 01/12/2026

- **Documento explicado (PDF y Word):** además del resumen y la cronología, trae los datos de la
  liquidación, el total adeudado en letras, dos gráficas ("Cómo se llega al total adeudado": capital +
  intereses + costas − abonos = total; y composición del saldo final), el detalle del cálculo de
  intereses por tramo (desde, hasta, días, capital, tasa e interés), una sección "Cómo se hizo el
  cálculo" y la tabla de convenciones. La tasa se imprime con seis decimales
  (antes un 6 % anual se veía "0,02 %" diario). Ninguna cifra cambia.
- **Tipo de proceso en vez de tipo de prescripción:** el formulario de la obligación pregunta el proceso
  o el título (proceso ejecutivo, título valor, cheque, contrato de seguro…) y muestra debajo el término
  que aplica el sistema, con su norma y la fecha de vencimiento.
- **Instalador para Windows:** `Instalar BASTIUM.bat` pide autorización, instala Python 3.13 si falta,
  descarga solo los componentes de la aplicación (`requirements-app.txt`) y crea el ícono que abre
  BASTIUM sin consola (`BASTIUM.pyw`, con registro de errores en `%LOCALAPPDATA%\BASTIUM`).
- Nueva función `monto_en_letras` (`app/core/letras.py`).

## [0.2.0] - 2026-12-02

**Resumen:** reúne todo lo construido desde la 0.1.0 (Sprints 29 a 131, este último en curso). Lo principal:

- **Cifras y cálculo:** formato colombiano en pantalla, PDF y Word (`$1.500.000,00`, `6,00 %`); intereses con un
  solo redondeo por tramo (causación exacta por período, por defecto); interés civil lineal 6 %/365; Suma Única con
  abonos tramo a tramo; abonos anticipados imputados a las cuotas por vencer.
- **Calendario y plazos:** vacancia judicial hasta el 10 de enero; perfiles de calendario (judicial ordinario, tutela,
  hábeas corpus, administrativo, penal, mercantil convencional); vencimientos con trazabilidad; ley aplicable según
  la fecha de inicio del término; notificación por mensaje de datos con acuse.
- **Áreas nuevas o ampliadas:** cuotas alimentarias con reajuste anual, horas extra (incluidas las festivas antes del
  01/07/2025 por recargo), fruto civil, contrato realidad, motores pensionales y actuariales (retroactivo, bono
  pensional, cotizaciones omisas, tasa de reemplazo), prescripción y caducidad en el flujo de liquidación.
- **Aplicación:** sistema de diseño, modo claro/oscuro, barra lateral de navegación, Dashboard, migración automática
  de la base al arrancar, identidad visual oficial (logos y membrete en PDF/Word), licencia Apache 2.0.
- **Equipo:** flujo de trabajo de 6 estados con tablero Kanban sincronizado, guía de etiquetas y preguntas al despacho
  con su registro de respuestas.

El detalle sprint por sprint sigue a continuación.

Sprints 31-37: primer sistema de diseño visual de la GUI y mejoras de UX construidas sobre él
(navegación, pantalla de inicio, formularios, listados, feedback no bloqueante, jerarquía de botones,
persistencia de ventana y accesibilidad de teclado). Sprints 39-40: dos bugs reales corregidos (etiquetas
huérfanas en formularios, interés causado ausente en la tabla del PDF). Sprint 38: licencia Apache 2.0
publicada. Sprints 41/42/44/45: cuotas alimentarias con reajuste anual en Familia, prescripción/caducidad
conectada al flujo real de liquidación, varios gaps de UX/alcance en Laboral, y transparencia de unidad en
Sancionatorio. Sprint 46: saldo a favor de un sobrepago visible en PDF/Word/pantalla. Sprint 49: bug de
timing de visibilidad en los botones de navegación corregido (y superado estructuralmente por el sidebar
del Sprint 50). Sprint 50: modo oscuro/claro, sidebar de navegación y gráfica del Dashboard. Sprint 51:
migración automática de esquema y datos al arrancar la app, sin pasos manuales para una `bastium.db`
existente ni para un clon nuevo del repositorio. Sprint 48:
deuda de `ruff` limpiada (447 → 0 errores) y lint agregado al pipeline de CI. Sprints 52-54 (auditoría
técnica transversal, 2026-08-10): bug real corregido en la siembra de `parametros_legales` cuando se pasa
una ruta de base de datos explícita (Sprint 52), patrón N+1 de consultas eliminado en el Dashboard
(Sprint 53), y documentación desactualizada corregida en `docs/usuario/GUIA_USUARIO.md` y 2 specs de motores
(Sprint 54). Sprint 55 (reportado por el usuario): 3 bugs de UI en el Dashboard (gráfica con colores del
tema anterior, etiquetas superpuestas al redimensionar, tabla "Expedientes por área" editable sin razón).
Sprints 56-60 (brainstorming completo con el usuario, 2026-08-11): diálogos redimensionables/maximizables
(Sprint 56); columnas de Área y Unidad por fila en Parámetros, no editables tras crearse, con migración de
las 683 filas existentes (Sprint 57); vigencia "inteligente" para parámetros anuales de gobierno, IPC con
su variación % cruda visible junto al índice calculado, y enlace a "Ver historial" (Sprint 58); tooltips ⓘ
de ayuda extendidos a los 4 formularios principales de captura (Sprint 59); Obligaciones y Abonos ganan
"Eliminar"/"Editar" completo, mismo patrón que ya tenía Eventos Laborales (Sprint 60). Ningún cambio de
saldo final ya calculado en ningún sprint — solo el desglose de interés por fila del Sprint 40 y el
desglose por cuota del Sprint 41 cambian de forma, no de total.
Sprint 66: el botón "Parametros" del sidebar se renombra a "Configuraciones" y se convierte en una
pantalla con submenú lateral (Parámetros/Apariencia, con espacio para futuras secciones); el interruptor
de modo oscuro/claro se muda de Parámetros a la nueva sección Apariencia. Esa pantalla gana después una
tercera sección, Restablecer, para borrar expedientes y parámetros legales propios con backup automático
y confirmación escrita. Sprint 76 (prueba práctica del usuario en Civil/Familia, 2026-08-14): 4 bugs reales
corregidos (concepto "PAYMENT" ilegible en la cronología, subestimación de "Intereses Generados" en
expedientes con 2+ obligaciones, tabla de cronología del PDF/Word desbordando los márgenes de la página, y
el combo "Reajuste anual" sin precargar al editar una obligación) más el paso "Generar cuotas" documentado
en la guía de usuario; queda 1 pregunta abierta sobre la fórmula de tasa diaria del Art. 1617 (ver
`Preguntas-Para-Abogado-Abiertas.md`, Sprint 76). Sprint 75 (brainstorming completo con el usuario,
2026-08-14): las cuotas recurrentes reales del Sprint 41 (antes exclusivas de Civil/Familia) se extienden a
Comercial, con o sin reajuste anual activo; nueva imputación en cascada (capital de la cuota más reciente
primero) para pagos que cubren varias cuotas a la vez, con un diálogo nuevo de selección por rango en el
Detalle del expediente. Explícitamente fuera de alcance: Laboral, Sancionatorio, Honorarios y Tributario —
esas áreas rechazan obligaciones recurrentes a propósito (una multa/sanción/impuesto es un hecho único por
diseño) o son estructuralmente incompatibles (Laboral liquida un solo contrato por expediente, no una
serie de cuotas) — queda pendiente confirmar con el despacho si tiene sentido legal extenderlas antes de
construirlo. Sprint 61 (bloqueado desde el Sprint 57, desbloqueado con el usuario el 2026-08-14): 12
claves más de prescripción/caducidad (más `CIVIL_ANNUAL_RATE`) dejan de estar "sin wiring" — un campo
nuevo y opcional "Tipo de acción/proceso" en el formulario de obligación (filtrado por área) alimenta la
misma alerta de vencimiento que ya existía en el Dashboard, generalizada de "solo prescripción ejecutiva"
a los 13 tipos; la tasa civil legal se resuelve automáticamente cuando la tasa pactada se deja en 0. Sprint
43 (indexación IPC, respuesta del despacho recibida 2026-08-13): habilitada con su propia regla de
exclusión/coexistencia por área en Tributario (ligada al Art. 867-1 E.T.), Comercial (XOR con la tasa
comercial, solo con pacto expreso), Honorarios (compatible con el interés civil, fórmula exacta del
despacho), Laboral (excluyente con la indemnización moratoria, con alerta) y Sancionatorio (condicional, ya
cubierto por la excepción del despacho con el motor actual) — antes solo existía para Civil/Familia. Sprint
47 (recálculo histórico, respuesta del despacho recibida 2026-08-13): script de identificación/marcado de
liquidaciones afectadas por el Sprint 30, generación de los 2 memoriales del protocolo (actualización/
corrección y error aritmético Art. 151 CPACA) y log de diferencias numérico; confirmado que el módulo de
densidad pensional (`calcular_densidad_semanas`) ya usaba días calendario reales desde el Sprint 17 y no
requería el ajuste de la Sentencia SL138-2024 que el despacho pidió verificar. Sprint 24 (validación de
datos): confirmado que ya estaba implementado desde una integración anterior (Sprints 34/56-60) — solo se
corrigió el estado en `Pendientes.md`, sin cambios de código. Sprint 72 (rediseño de "Agregar Obligación"):
layout de 2 columnas con `QScrollArea` para que el botón Guardar siempre sea visible en 1366×768 sin
importar el área elegida. Sprint 73 (obligaciones recurrentes con fechas personalizadas): nuevo tipo de
recurrencia por lista de fechas fijas anuales (ej. gastos de vestuario en junio/diciembre/cumpleaños),
alternativo a la cadencia mensual del Sprint 41. Sprint 18 (ultraactividad CPC→CGP, 2026-08-14): campo
opcional `fecha_providencia_costas` en Obligación — si la providencia que impone costas es anterior al 1°
de enero de 2016 (Art. 627 CGP), el sistema no aproxima con la tabla granular vigente (no existe fuente
confiable pre-CGP) y lanza un error explícito en vez de inventar una cifra; retrocompatible si el campo
queda vacío. Sprint 71 (checkbox de indexación IPC invisible, seguimiento del Sprint 67, 2026-08-14): el
`QGroupBox` marcable que contiene ese checkbox tampoco tenía estilo de indicador — reglas
`QGroupBox::indicator` agregadas a los 2 temas, mismo patrón que el `QCheckBox::indicator` del Sprint 67.
Sprint 62 (2026-08-14): 37 referencias rotas al archivo `Preguntas-Para-Abogado.md` (renombrado hace
tiempo) corregidas en comentarios/docstrings de 20 archivos `.py`. Sprint 13 (2026-08-14): la sección de
Parámetros en `docs/usuario/GUIA_USUARIO.md` gana un tono pedagógico dirigido a un perfil "Abogado Junior/Estudiante
de Consultorio Jurídico", con ejemplos de cómo traducir un hecho del caso a una fila de la tabla.
Sprint 77 (2026-08-20): las alertas no bloqueantes de liquidación (`LiquidationResult.
alertas`, Sprint 43) llegan ahora también a las exportaciones PDF/Word, no solo a pantalla — quedaba
pendiente desde el code review del propio Sprint 43. Sprint 80 (2026-08-20/23): serie mensual real de IPC
(2003-2026) cargada desde una fuente DANE certificada, con `CivilFamiliaStrategy` usando interpolación
mensual en vez de anual dentro de ese rango (desbloquea el Sprint 8), y estimación por media geométrica para
fechas posteriores al último mes certificado. Sprint 81 (2026-08-20): serie de tasas IBC/Usura
(Superfinanciera) extendida hacia atrás hasta 1971-10-29, con la columna "Bancario Corriente" mapeada por
continuidad conceptual con el Art. 884 C.Co. para el tramo pre-1997. Sprint 83 (2026-08-20): función aislada
`EffectiveRateConverter.annual_to_monthly` que documenta la convención "mensual con prorrateo de 30 días" que
usa la mayoría de plantillas del despacho (i1/i2/i7/i9/i13) — no conectada a ningún cálculo real, condicionada
a la respuesta del despacho sobre la pregunta ampliada del Sprint 76. Sprint 78 (2026-08-23): confirmado con
el despacho que el conteo de días de `calcular_densidad_semanas` (módulo pensional) debe ser inclusivo (+1),
igual que el resto de reglas del Sprint 3; corregido en `app/engine/labor/ibl.py`. Sprint 90 (2026-08-23): el
despacho rechazó el mecanismo de las plantillas P15/P16 (factor fijo 4.33) para el IBL del régimen ISS
pre-Ley 100 — confirmó que ya está cubierto por la función existente del Sprint 70/91, cerrado sin cambios de
código. Sprint 92 (2026-08-20): indemnización por despido injustificado (Art. 64 CST) en Laboral —
`DismissalIndemnityCalculator` (`app/engine/labor/dismissal_indemnity.py`) cubre contrato indefinido (30+20
días o 45+15 según la fecha de la Ley 50/1990) y término fijo/obra-labor, con el caso ≥10 SMMLV explícitamente
no soportado. Sprint 93 (2026-08-20/23): nueva categoría `SALARIOS_DEJADOS_DE_PERCIBIR` en Laboral reconstruye
salario y prestaciones año por año para períodos sin contrato vigente (reintegros, salarios caídos), con
reajuste IPC o SMMLV según una regla confirmada por el despacho (SMMLV solo si el salario base coincide
exactamente con el SMLMV del año de causación). Sprint 101 (2026-08-20): calculadora aislada de deflactación
IPC (`IPCIndexation.deflactar`, fórmula inversa de la indexación) — sin conectar a ningún flujo real, a la
espera del caso de uso concreto del despacho. Sprint 102 (2026-08-20): verificación confirmó que el motor de
Suma Única con abonos secuenciales NO reproduce el patrón esperado por las plantillas del despacho (diferencia
de $29.084,08 en el caso sintético probado) — bug de dominio documentado y diferido al Sprint 104 (parcial),
sin cambios en `app/` en este sprint. Sprint 103 (2026-08-20): corregido un test
(`test_pago_por_rango_dialog_con_remanente_no_confirma_ni_crea_abonos`) que colgaba la suite completa
indefinidamente por no mockear un `QMessageBox.warning` modal, mismo patrón ya usado en el resto del proyecto.
Sprint 108 (reportado por el despacho, cerrado 2026-08-26): 3 mismatches de identidad visual en las tablas de
cronología del PDF/Word — bordes en negro (antes borgoña), fila de TOTALES en borgoña (antes negro), y
encabezado con la fuente `AncizarSans-ExtraBold` en ambos formatos. Sprint 109 (2026-08-26): estándar de color
para futuras gráficas de línea/curva (ejes y texto negro puro, curva principal borgoña con degradado, curva
secundaria negra) documentado en `docs/arquitectura/DISENO_UI_UX.md` — ninguna gráfica de curva existe todavía en el
proyecto. Sprint 111 (auditoría 2026-08-25, cerrado 2026-08-26): 3 regresiones del criterio de validación del
Sprint 24 en formularios agregados después de su cierre — Tributario sin validar signo/rango de sus campos
numéricos, `fecha_fin_pactada` de un contrato a término fijo solo validada al liquidar (no al guardar), y
`DescuentoLaboralFormDialog` sin la advertencia de sobrepago que sí tiene `AbonoFormDialog`; más una
inconsistencia de título de diálogo homologada. Sprint 112 (auditoría 2026-08-25, cerrado 2026-08-26): 4
hallazgos de concurrencia/rendimiento — "Restablecer datos de fábrica" y "Generar cuotas" ahora corren en hilo
de fondo con `QProgressDialog` (antes congelaban la UI sin aviso), el preview de "Pago por rango" deja de
abrir una sesión SQL nueva por cada cuota al teclear, y 3 columnas nuevas de `audit_logs` (Sprint 47) ganan
índice para evitar un full table scan en cada corrida del script de recálculo histórico. Sprint 113
(auditoría 2026-08-25, cerrado 2026-08-26): riesgo conocido de `bastium.db` sin cifrado en reposo
documentado en `docs/SECURITY.md`; este mismo archivo de CHANGELOG puesto al día hasta el Sprint 112;
`pytest-cov` agregado y el pipeline de CI corre ahora en matriz Python 3.13/3.14 con `--cov-fail-under=90`.
Sprint 114 (auditoría 2026-08-25, cerrado 2026-08-26): 4 hallazgos de mantenibilidad — fixture de sesión
SQLite en memoria de `tests/views/` centralizada en `tests/views/conftest.py` (8 archivos dejan de
duplicarla), `LaboralStrategy.liquidar()` reducido de ~300 a ~107 líneas extrayendo cada categoría a un
método privado, `FormDialogBase` nueva para los 6 diálogos de formulario que repetían el mismo patrón
"guardar y cerrar", y la convención "validación de forma → vista; validación de dominio/cálculo → services"
documentada como ADR-006. Ningún cambio de comportamiento en ninguno de los dos sprints. Sprint 116
(2026-09-20): corregido un test roto que llevaba **~60 runs consecutivos de CI en
`main` fallando sin excepción desde el 2026-08-20** (un mes completo, nunca notado porque la suite
local en Linux, usada para validar cada cierre de sprint, no reproducía el fallo). Sprint 117
(2026-11-14, reportado por el usuario): `Iniciar BASTIUM.bat` fallaba con `No module named 'PySide6'` en un
`.venv` que existía pero estaba vacío; el lanzador ahora crea el entorno e instala las dependencias solo,
y al arreglarlo apareció un segundo bug oculto (migración del Sprint 96 nunca conectada al arranque).
Sprint 118 (2026-11-19): integración selectiva del paquete de cambios "BASTIUM VERSION NOVIEMBRE". Entran
solo las mejoras que no cambian ninguna cifra (precisión decimal en todos los hilos, `Decimal` en vez de
`float`, política de causación explícita con la legada como predeterminada); lo que cambiaría plazos o montos
(calendario propio, redondeo exacto por defecto, pagos anticipados, notificación) queda como 6 preguntas al
despacho. Tablero Kanban del equipo en GitHub Projects y plan en `docs/historico/PLAN_INTEGRACION_NOVIEMBRE.md`.
Sprint 119 (2026-11-19): respuestas del despacho del 16/11/2026 procesadas: 18 preguntas pasan a Respondidas, 4
repreguntas con su porqué, y 6 implementaciones integradas (Sprints 76, 79, 95, 96, 70/91 y 110). Suite: 1776
pruebas en verde. Sprint 120 (2026-11-22): 8 PRs más (#50-#57): Tributario proporcional y tope suspensivo, vista
"Ver con/sin indexación", tipo de proceso y título ejecutivo en el expediente, formato dd/mm/aaaa en toda la UI, y
los motores de cálculo actuarial, retroactivo pensional, contrato realidad y fruto civil (aún sin pantalla).
Suite: 1965 pruebas en verde. Sprint 121 (2026-11-22): horas extra en la pantalla Laboral (#59), fruto civil en
Civil/Familia (#60) y Suma Única con abonos tramo a tramo (#61). Suite: 2045 pruebas en verde. Sprint 122 (2026-11-23): identidad visual oficial del equipo (logos, ícono,
membrete en PDF/Word), guía de identidad, README reorganizado y revisión del parche de plataforma del 17-nov.

### Added
- **Perfil de calendario PENAL que exige elegir el perfil por despacho** (Sprint 131, bloque D, parte 5; respuesta del
  despacho del 27/11/2026, Sprint 118 P5/P6; PR #97): nuevo `PerfilCalendario.PENAL`. Como algunos despachos penales y
  de menores están exceptuados de la vacancia (Ley 31/1971 art. 1; Ley 270/1996), los cálculos de plazos con ese perfil
  no dan una fecha automática: lanzan `PerfilPorDespachoError` pidiendo elegir el perfil del despacho. Código nuevo,
  aún sin uso en los cálculos: ninguna cifra cambia.
- **Notificación por mensaje de datos con acuse** (Sprint 131, bloque D, parte 4; respuesta del despacho del
  27/11/2026, Sprint 118 P5; PR #96): nuevo `notificar_por_mensaje_de_datos(fecha_envio, fecha_acuse)` en
  `app/engine/time/notificacion.py`, que calcula cuándo se entiende notificado un mensaje de datos (envío + 2 días
  hábiles, art. 8 inc. 3 Ley 2213 de 2022) y cuándo empieza el término; sin acuse advierte que la notificación no está
  acreditada (C-420/2020). Código nuevo, aún sin uso en los cálculos: ninguna cifra cambia.
- **Ley procesal aplicable según la fecha de inicio del término** (Sprint 131, bloque D, parte 3; respuesta del
  despacho del 27/11/2026, Sprint 79 P3; PR #95): nuevo `ley_aplicable(fecha_inicio_termino)` en
  `app/engine/time/ley_aplicable.py`, que devuelve el Código Procesal del Trabajo anterior o el nuevo (Ley 2452 de
  2025) según la fecha en que empezó a correr el término (art. 624 CGP; art. 330 Ley 2452), con el parámetro
  `fecha_vigencia_cpt = 06/04/2026` y una alerta cuando el término empezó antes. Código nuevo, aún sin uso en los
  cálculos: ninguna cifra cambia.
- **Perfil mercantil convencional y cálculo de vencimiento con trazabilidad** (Sprint 131, bloque D, parte 2;
  respuesta del despacho del 27/11/2026, Sprint 79 P2 y P5; PR #94): nuevo `PerfilCalendario.MERCANTIL_CONVENCIONAL`
  (los días del término convencional son comunes y el cierre pasa al primer hábil; Ley 4/1913 art. 62, C.Co. art. 829)
  y `CalendarUtils.calcular_vencimiento(inicio, cantidad, unidad, perfil)` con `UnidadPlazo` (días hábiles, días
  calendario, meses, años), que devuelve la fecha y cada día saltado con su motivo. Código nuevo, aún sin uso en los
  cálculos: ninguna cifra cambia.
- Flujo *Sincronizar tablero* (2026-11-29): GitHub Actions mueve las tarjetas del tablero según issues y PR
  (asignar, PR abierto, bloqueos, integrar) y refleja la columna en etiquetas `estado:*`; reglas probadas en
  `tests/scripts/test_sincronizar_tablero.py`. Decisiones del responsable sobre un PR con etiquetas `aprobado` /
  `rechazado`.
- Estados vacíos con la mascota (Sprint 128): el Inicio y el listado de expedientes muestran la mascota y un mensaje
  claro cuando no hay datos, en vez de tablas en blanco.
- Identidad visual oficial (Sprint 122): logos del equipo en `app/assets/marca/` (horizontal, mascota, wordmark,
  monograma, ícono `.png`/`.ico`) con rutas en `app/assets/logos.py`; monograma "B." en el panel lateral; membrete
  con el logo y el lema "La ciencia de resolver lo complejo" en todas las hojas del PDF y del Word.
- Documentación del equipo (Sprint 122): `docs/identidad/` con el documento maestro *ESTILO Y LÓGICA DE BASTIUM*,
  su resumen operativo (`GUIA_DE_IDENTIDAD.md`) y 5 mockups de la plataforma; mapa de flujo del producto y visión
  de plataforma en `docs/producto/VISION_Y_ALCANCE.md`; `docs/producto/FUNCIONALIDADES.md` con el detalle por área.
- Horas extra en la liquidación Laboral (Sprint 95): grupo "Horas extra" en el Detalle del expediente con
  HED/HEN/HEFD/HEFN, factor por tramo de la Ley 2466 y rubro propio en resultados y PDF/Word.
- Fruto civil en Civil/Familia (Sprint 100): categoría "Fruto civil (beneficio dejado de percibir)", canon
  indexado por IPC mes a mes menos gastos de conservación, una fila por mes, sin intereses.
- Vista de sensibilidad "Ver con/sin indexación" en el resultado de la liquidación (Sprint 107): recalcula en
  memoria sin tocar la base de datos ni el historial de auditoría; aviso visible y exportación bloqueada.
- Tipo de proceso del catálogo del despacho en el expediente (Sprint 105): 6 ramas y 13 tipos, combo filtrado por
  área con la pregunta orientadora como ayuda; columna `expedientes.tipo_proceso` con migración automática.
- Datos del título ejecutivo en el expediente (Sprint 106): tipo, número, fechas de expedición, ejecutoria y
  exigibilidad, primera copia y término de prescripción, con fecha límite calculada; 7 columnas con migración.
- Tributario (Sprint 84): imputación proporcional de abonos (Art. 804 E.T.) y tope suspensivo del interés por
  demanda ante lo contencioso administrativo (admisión + 24 meses a notificación + 11 días), con 2 columnas nuevas.
- Motores de cálculo sin pantalla todavía: actuarial del Decreto 1296/2022 (Sprints 86/87), retroactivo pensional
  con mora Art. 141 (Sprint 85), contrato realidad privado y público (Sprint 94) y fruto civil (Sprint 100).
- Factores de horas extra por tramo de la Ley 2466/2025 (Sprint 95): HED 1,25, HEN 1,75 y HEFD/HEFN 2,05/2,55
  (desde 1-jul-2025), 2,15/2,65 (1-jul-2026) y 2,25/2,75 (1-jul-2027), en `app/engine/labor/horas_extra.py`.
  Todavía no está conectado al formulario Laboral.
- Vigencia pensional por fecha exacta (Sprint 70): Ley 33/1985 (13/02/1985), Ley 71/1988 (28/01/1989),
  Acuerdo 049/1990 (18/04/1990), Ley 100/1993 (01/04/1994) y Ley 797/2003 (29/01/2003), en
  `app/engine/labor/vigencia_pensional.py`. Invalidez grado 1 (Sprint 91): 45 % a 500 semanas + 1,5 % por
  cada 50 adicionales, tope 60 % a 1.000.
- Auxilio de transporte en trabajo doméstico por días (Sprint 96): auxilio mensual / 30 × días laborados del
  mes, hasta 2 SMMLV, incluido en la base de cesantías y prima. Nuevo parámetro legal `AUXILIO_TRANSPORTE`
  (2010-2026), sembrado automáticamente al arrancar; pendiente de verificación del despacho contra los decretos.
- Política de causación explícita en el motor (Sprint 118): `PoliticaCausacion` (`app/engine/liquidation/politica.py`)
  con `LEGADA_DIARIA_REDONDEADA` (predeterminada, comportamiento actual bit a bit) y `EXACTA_POR_PERIODO`
  (un solo redondeo por tramo, disponible pero sin activar hasta que el despacho responda). Nuevo
  `CONTEXTO_FORENSE` (precisión 50) en `config/decimal_config.py` para uso explícito.
- Pruebas de arquitectura y guardia (Sprint 118): prohibición de `float` en `app/engine` (AST), contexto decimal
  por hilo, y `tests/database/test_migraciones_registradas.py`, que falla si un `scripts/migrate_*.py` no se
  registra en `aplicar_migraciones_pendientes()` (la causa del bug del Sprint 117).
- Tablero Kanban del equipo en GitHub Projects y `docs/historico/PLAN_INTEGRACION_NOVIEMBRE.md` (Sprint 118): qué traía el
  paquete de noviembre, qué se integró y qué no, estimaciones, reglas Kanban y uso de la carpeta de Drive.
- Flujo de trabajo en equipo con revisión obligatoria: `main` queda protegida con un ruleset de GitHub
  (Pull Request con 1 aprobación del Code Owner, CI `test (3.13)`/`test (3.14)` en verde, sin force-push
  ni borrado). `CONTRIBUTING.md` gana la sección "Flujo de trabajo del equipo (paso a paso)", el
  `README.md` un resumen, y se agrega `.github/CODEOWNERS` para pedir al responsable como revisor de
  todo PR. Ningún cambio de comportamiento de la aplicación.
- Laboral: captura de salario pactado por día en el formulario, para trabajo doméstico por días/jornada
  parcial (Sprint 96): la casilla "Salario pactado por día" en `ObligacionFormDialog` (categoría Laboral)
  oculta "Valor" y muestra "Salario diario"/"Días laborados por semana" (1-7); el salario base mensual se
  resuelve automáticamente con `salario_diario_a_mensual`
  (`app/engine/labor/salario_domestico.py`, Sprint 96) tanto al guardar como en cada liquidación. El motor
  y el modelo de datos (`salario_diario`/`dias_laborados_semana` en `Obligacion`) ya existían desde la
  primera respuesta del despacho — esta es la conexión a la UI que faltaba.
- Laboral: indemnización por despido injustificado, Art. 64 CST (Sprint 92): `DismissalIndemnityCalculator`
  (`app/engine/labor/dismissal_indemnity.py`) calcula contrato indefinido con salario <10 SMMLV (30 días
  primer año + 20 días/año subsiguiente si el contrato inició después del 1° de enero de 1991 — Ley 50/1990
  — o 45+15 días si es anterior) y contrato a término fijo/obra-labor (tiempo restante del plazo pactado,
  piso de 15 días); wireado en `LaboralStrategy` como el evento `INDEMNIZACION_DESPIDO`, independiente de
  `SANCION_MORATORIA` (Art. 65 CST). El caso de contrato indefinido con salario ≥10 SMMLV queda
  explícitamente sin soportar (`RegimenNoSoportadoError`, alerta no bloqueante).
- Laboral: salarios y prestaciones dejadas de percibir, con reajuste anual (Sprint 93): nueva categoría
  `SALARIOS_DEJADOS_DE_PERCIBIR` (coexiste con `LIQUIDACION_CONTRATO_LABORAL` sin romper el invariante "1
  obligación = 1 contrato" del Sprint 3) reconstruye en `app/services/salarios_dejados_de_percibir.py` un
  bloque anual de salario reajustado (IPC o SMMLV, vía `reajustar_capital_anual`, Sprint 41/75) y las 4
  prestaciones (cesantías, intereses a las cesantías, primas, vacaciones) con los mismos divisores 360/720
  de `LaborScheduler`, para períodos sin contrato vigente (reintegros, salarios caídos). La elección del
  índice no es discrecional: `determinar_tipo_reajuste_salarios_dejados_de_percibir` exige SMMLV solo cuando
  el salario base coincide exactamente con el SMLMV del año de causación, IPC en cualquier otro caso —
  validado al guardar.
- Serie mensual real de IPC 2003-2026 (Sprint 80): `_IPC_MENSUAL` poblada con 279 pares año/mes desde una
  fuente DANE certificada (base diciembre-2018=100), desbloqueando el Sprint 8 — `CivilFamiliaStrategy.
  _evento_indexacion` usa `get_ipc_interpolado_mensual_for_date` (interpolación lineal por día) dentro del
  rango cubierto, con estimación por media geométrica para fechas posteriores al último mes certificado y
  fallback a interpolación anual documentado para fechas anteriores a 2003.
- Serie de tasas IBC/Usura extendida hasta 1971 (Sprint 81): ~90 tramos nuevos en `_TRAMOS_IBC_USURA` desde
  1971-10-29 (antes empezaba en 1997-07-01), con la columna "Bancario Corriente" de la fuente pre-1997
  mapeada como `ibc_anual` por continuidad conceptual con el Art. 884 C.Co.
- `EffectiveRateConverter.annual_to_monthly` (Sprint 83): fórmula `[(1+EA)^(1/12)-1]×12` que replica la
  convención "tasa mensual con prorrateo de 30 días" que usan la mayoría de las plantillas del despacho
  (i1/i2/i7/i9/i13) — documentada y probada, pero deliberadamente no conectada a ningún área todavía; cuál
  de las 3 convenciones de conversión de tasa aplica en cada caso sigue condicionado a la respuesta del
  despacho a la pregunta ampliada del Sprint 76.
- `IPCIndexation.deflactar()` (Sprint 101): calculadora aislada de deflactación de cantidad única (`VA = VH
  × IPC_Inicial/IPC_Final`, el inverso exacto de la indexación normal), sin el guard de "deflación = 0" de
  `calculate()` — no conectada a ningún flujo de captura o liquidación real todavía.
- Alertas de liquidación en las exportaciones PDF/Word (Sprint 77): `JudicialPDFGenerator.generate()` y
  `WordReportGenerator.generate()` aceptan un parámetro `alertas: list[str] | None` y agregan una sección
  "Advertencias" (⚠, mismo naranja que ya usa la pantalla de resultado) cuando `LiquidationResult.alertas`
  (Sprint 43) no está vacío — antes solo se veían en pantalla, nunca en el documento exportado.
- Wiring de 18 parámetros de prescripción/caducidad/tasa sin conectar (Sprint 61): columna nueva
  `tipo_accion_proceso` en `Obligacion` (opcional, nulo por defecto), con un combo en el formulario de
  obligación filtrado por área (`opciones_tipo_accion_proceso_por_area`, reutiliza el mapeo de área del
  Sprint 57) que unifica los 6 tipos de prescripción y las 7 claves de caducidad conocidas en un solo
  catálogo. La alerta de vencimiento del Dashboard, antes hardcodeada a la prescripción ejecutiva, ahora
  resuelve el plazo aplicable de cada obligación según ese campo (o ejecutiva por defecto si se deja en
  blanco, sin cambio de comportamiento). `CivilFamiliaStrategy` cae automáticamente a la tasa legal civil
  (`CIVIL_ANNUAL_RATE`) cuando la tasa pactada de una obligación se deja en `0`, sin campo nuevo en la UI.
- Cuotas recurrentes en Comercial y pago por rango con imputación en cascada (Sprint 75): `generar_cuotas_mensuales`
  ya no exige reajuste anual activo (SMMLV/IPC) — una obligación recurrente sin reajuste también genera
  cuotas mensuales reales, con capital constante. `ComercialStrategy` detecta cuotas-hija ya generadas
  igual que `CivilFamiliaStrategy`, evitando el doble conteo de capital. Nuevo botón "Pagar cuotas
  seleccionadas" en el Detalle del expediente (Civil/Familia y Comercial): selecciona un rango de cuotas
  consecutivas en la tabla, ingresa un monto total, y el pago se reparte automáticamente en cascada —
  capital de la cuota más reciente primero, luego capital e interés de las anteriores, dejando los
  intereses no cubiertos de la cuota más antigua "congelados" (no siguen generando interés nuevo sobre el
  capital ya pagado). El orden de imputación es ahora intercambiable en el motor de liquidación
  (`AllocationEngine`/`LiquidationCore`), activándose la estrategia capital-primero automáticamente para
  cualquier cuota-hija sin afectar el orden legal general (indexación→interés→capital) del resto de
  obligaciones. Fuera de alcance de este sprint: Laboral, Sancionatorio, Honorarios y Tributario.
- Ultraactividad CPC→CGP en costas judiciales (Sprint 18): campo opcional `fecha_providencia_costas` en
  Obligación; si la providencia es anterior al 1° de enero de 2016 (Art. 627 CGP), lanza
  `TarifaPreCGPNoDisponibleError` en vez de aplicar la tabla granular vigente (no existe tabla pre-CGP
  confiable) — sin campo de captura en la GUI todavía, ver `Pendientes.md`.
- Sección "Restablecer" en Configuraciones: borra todos los expedientes y los parámetros legales
  creados por el usuario (deja los de sistema intactos), con backup automático previo y confirmación
  escrita.
- Área(s) del derecho y unidad de medida por valor de parámetro legal (Sprint 57): nuevas columnas
  `areas_derecho`/`unidad` en `parametros_legales`, capturables al agregar un valor nuevo desde
  Parámetros y no editables después — migración aplica la clasificación a las 683 filas existentes.
- Presentación inteligente en Parámetros (Sprint 58): "Vigente hasta" calculado automáticamente para
  parámetros que el gobierno fija año a año (SMLMV, IPC, UVT) en vez de mostrarse vacío; variación % anual
  cruda del IPC visible junto al índice ya calculado, con la fórmula explicada; enlace para ver el
  historial completo de cualquier parámetro con más de un valor.
- Tooltips ⓘ de ayuda en los 4 formularios principales de captura — Obligación, Expediente, Abono y
  Parámetro (Sprint 59): antes solo 1 de ~15 campos de `ObligacionFormDialog` tenía el ícono visible.
- Editar y eliminar Obligaciones y Abonos (Sprint 60): mismo patrón ya usado en Eventos Laborales;
  eliminar una obligación con cuotas generadas por reajuste anual (Sprint 41) las elimina también.
- Diálogos redimensionables y maximizables (Sprint 56): los 7 `QDialog` del proyecto ganan botones de
  minimizar/maximizar, antes solo tenían cerrar.
- Modo oscuro/claro, sidebar de navegación y gráfica del Dashboard (Sprint 50): tema oscuro completo
  (`app/core/theme_colors_dark.py`, `resources/theme_dark.qss`) alternable en caliente desde Parámetros y
  persistido vía `QSettings`; `QToolBar` superior reemplazado por un sidebar lateral (mismos nombres de
  atributo, sin romper tests); gráfica de expedientes por área (`matplotlib`/`FigureCanvasQTAgg`) junto a
  la tabla existente en el Dashboard.
- Saldo a favor de un sobrepago visible en reportes (Sprint 46): el resumen ejecutivo, la tabla de
  detalle del PDF/Word y la pantalla de resultado muestran el saldo a favor calculado desde el Sprint 23,
  antes invisible para el usuario final.
- Familia: cuotas alimentarias con reajuste anual (Sprint 41): una obligación RECURRENTE de Civil/Familia
  puede marcarse con reajuste `SMMLV` o `IPC`; el sistema genera y persiste las cuotas mensuales reales
  (`app/services/reajuste_anual.py`), con capital constante dentro del año y reajustado cada 1° de enero,
  concepto dinámico por mes/año, y abonos capturables por cuota individual.
- Prescripción/caducidad conectada al flujo real de liquidación (Sprint 42): cualquier obligación cuyo
  plazo ya venció se marca (no se excluye) con advertencia visual en pantalla, PDF y Word.
- Laboral (Sprint 44): checkbox "salario = SMMLV" resuelve el valor automáticamente por año; edición de
  obligaciones y eventos laborales ya guardados sin borrar y recrear; nueva entidad `DescuentoLaboral`
  para descuentos del empleador; fecha de corte editable por liquidación puntual.
- Sancionatorio (Sprint 45): indicador dinámico que muestra si un valor se aplicará como SMLMV o UVT según
  la fecha de origen capturada.
- Notificación no bloqueante tipo toast (Sprint 36): `app/views/toast.py::mostrar_toast()` sustituye la
  única confirmación de éxito de bajo riesgo que usaba `QMessageBox` modal (exportación completa);
  `QMessageBox` se mantiene para errores y confirmaciones destructivas. Nueva clase QSS `secondary`
  junto a `primary`/`destructive` (Sprint 31), aplicada explícitamente a todos los botones de las 9
  vistas con botones.
- Persistencia de ventana y accesibilidad de teclado (Sprint 37): `MainWindow` recuerda
  tamaño/posición/maximizado entre sesiones vía `QSettings`; orden de tabulación explícito en
  `ObligacionFormDialog` y `ExpedienteFormDialog`; confirmado `Enter`=Guardar y `Esc`=Cancelar en los 5
  diálogos de formulario del proyecto.
- Licencia Apache License 2.0 (Sprint 38): archivo `LICENSE` en la raíz, badge de `README.md` y línea de
  `CONTRIBUTING.md` actualizados.
- Sistema de diseño visual centralizado (Sprint 31): paleta de marca burdeos/crema
  (`app/core/theme_colors.py`), stylesheet `resources/theme.qss` y `QPalette` aplicados una sola vez
  vía `app/core/apariencia.py::aplicar_tema()`, tipografía `AncizarSans` cargada como fuente por
  defecto, y un set de 9 íconos SVG hechos a mano (`resources/icons/`) reemplazando los emoji sueltos
  de navegación, cargados vía `app/views/icons.py`.
- Dashboard de inicio (Sprint 33): `DashboardView` (`app/views/dashboard.py`, antes vacío) con conteo
  de expedientes por área, alertas de plazos próximos a vencer y actividad reciente; registrado como
  pantalla inicial de la aplicación en vez del listado plano de expedientes.
- Navegación mejorada (Sprint 32): breadcrumb contextual, atajos de teclado
  (`Alt+Izquierda`/`Backspace`/`Ctrl+Home` para navegar, `Ctrl+S`/`Esc` en los 5 diálogos de
  formulario), y estado visual activo/inactivo del botón "Parámetros".
- Búsqueda, filtros y estados vacíos (Sprint 35): campo de búsqueda y filtro por área en
  `ExpedientesListView`, ordenamiento de columnas, y un estado vacío explícito con acción contextual
  cuando la tabla no tiene filas.
- UX de formularios (Sprint 34): `ObligacionFormDialog` reorganizado en secciones colapsables con
  tooltips legales y feedback de validación en tiempo real (reutilizando las reglas del Sprint 24);
  tooltips y validación en tiempo real del radicado en `ExpedienteFormDialog`.
- Migración automática de esquema y datos al arrancar la app (Sprint 51):
  `database/database.py::aplicar_migraciones_pendientes()`, llamada desde `main.py` en cada arranque,
  compone los 9 scripts de `scripts/migrate_*.py` acumulados sprint a sprint — agrega cualquier
  columna/índice que una `bastium.db` existente todavía no tenga y siembra `parametros_legales` si está
  vacía. Ya no hace falta ningún paso manual de migración, ni para una base existente de un sprint
  anterior ni para un clon nuevo del repositorio.
- Editar y eliminar valores de parámetro creados por un usuario (los del sistema quedan protegidos),
  desde el historial de cada clave en Configuraciones → Parámetros.
- Campo "Unidad" como desplegable (con opción "Otros...") al agregar un valor de parámetro.
- Tooltips ⓘ en todos los campos del formulario de parámetros y en las columnas de la tabla.
- Indexación IPC en Comercial, Laboral, Honorarios, Sancionatorio y Tributario (Sprint 43), cada una con su
  propia regla de exclusión/coexistencia en vez de un solo flag genérico: XOR real en Comercial (nuevo campo
  `pacto_expreso_indexacion`, capital indexado + interés civil 6% puro en vez de la tasa comercial); fórmula
  exacta del despacho en Honorarios (`Capital × IPC_Final/IPC_Inicial + Interés_Civil_6%(Capital_Actualizado)`);
  excluyente con la indemnización moratoria en Laboral, con alerta no bloqueante "Doble Actualización
  Prohibida" si coinciden; nuevo campo `protegida_inflacion_uvr` en Tributario (prohibición de doble cobro
  sobre el Art. 867-1 E.T.) y alerta "Techo de usura alcanzado" cuando el tope combinado recorta la
  indexación. Nuevo `LiquidationResult.alertas` (feedback no bloqueante, mostrado con el mismo `toast` del
  Sprint 36, y con un banner persistente en la pantalla de resultado) para las alertas que no bloquean la
  liquidación.
- Recálculo de liquidaciones históricas afectadas por las correcciones del Sprint 30 (Sprint 47):
  identificación/marcado vía `AuditLog` (flag "OBSOLETO - REQUIERE RECÁLCULO"), recálculo sin sobrescribir
  el registro original (liquidación nueva vinculada a la anterior), log de diferencias numérico
  ("Diferencia recuperada: +X días / +$Z pesos"), generación de los 2 tipos de memorial del protocolo del
  despacho (Actualización/Corrección y corrección de error aritmético Art. 151 CPACA), y priorización por
  cercanía de prescripción. Nunca recalcula un expediente en cosa juzgada.
- Familia: obligaciones recurrentes con fechas anuales fijas en vez de mensuales (Sprint 73) — para gastos
  que no se repiten mes a mes (ej. vestuario en junio/diciembre/cumpleaños), un nuevo tipo de recurrencia
  genera exactamente las ocurrencias configuradas por año, reutilizando el mismo mecanismo de cuotas
  hijas/abonos del Sprint 41.

### Fixed
- Pruebas (#68): cada test cierra su base SQLite en memoria al terminar; desaparecen los 2737 avisos
  `ResourceWarning: unclosed database` de la suite. Sin cambios en el código de la aplicación.
- Pantalla de Inicio (Sprint 125): la gráfica por área pasa a barras horizontales (los nombres ya no se montan en el
  eje), con eje entero y valores en cada barra; tablas compactas; la actividad reciente muestra el nombre legible del
  área y la fecha completa.
- Prueba `test_restablecer_view_muestra_dialogo_de_progreso_mientras_corre` (Sprint 121): caída nativa
  intermitente (access violation) por crear simulacros desde un hilo de fondo durante el garbage collection;
  ahora usa funciones simples.
- Liquidaciones con fecha de corte posterior al último mes de usura certificado (Sprint 110): Tributario (E.T. 635
  y Art. 867-1) ya no lanza excepción y Laboral (Art. 65 CST fase 2) ya no omite el rubro completo. Por
  instrucción del despacho ("nunca extrapolar"), el interés se calcula hasta el último día certificado y el
  resto queda "Pendiente de Certificación Oficial", con alerta en pantalla y PDF/Word.
- La política decimal (precisión 28, `ROUND_HALF_UP`) solo se aplicaba al hilo principal (Sprint 118): los hilos
  nuevos (`QThread`, pools) heredaban `decimal.DefaultContext` y redondeaban con `ROUND_HALF_EVEN` en cualquier
  operación sin redondeo explícito. Ahora también se fija la plantilla de hilos nuevos.
- `float` en rutas de dinero (Sprint 118): los totales del PDF se sumaban como `float` y el ledger de
  `TimelineEngine` guardaba `float`; ahora `Decimal`.
- Índice de `docs/plan/Pendientes.md` con 25 enlaces rotos o estados desactualizados (Sprint 118), regenerado desde los
  encabezados reales.
- 4 hallazgos de concurrencia y rendimiento (Sprint 112): "Restablecer datos de fábrica" (`app/views/
  restablecer.py`) congelaba la UI sin ningún indicio visual durante el backup y el borrado en cascada —
  ahora corre en `QThreadPool` con `QProgressDialog`, mismo patrón del Sprint 26. "Generar cuotas"
  (`ExpedienteDetallePage`) abría una sesión SQLAlchemy nueva por cada transición de año en una obligación
  recurrente larga — ahora corre bajo `cache_de_liquidacion()` con `precargar_parametro`, además de moverse
  a `TareaEnHilo`. El preview de "Pago por rango" (`pago_por_rango.py::_calcular_preview`) reconstruía el
  `rate_provider` y reliquidaba completo por cada tecla sin cache — corregido, con un test que confirma que
  el número de sesiones ya no crece con el tamaño del rango. Las columnas `audit_logs.fecha_ejecucion`/
  `obsoleto_requiere_recalculo`/`liquidacion_anterior_id` (Sprint 47) ganan índice
  (`scripts/migrate_add_indices_recalculo_historico.py`) para evitar un full table scan en cada corrida del
  script de recálculo histórico.
- 3 regresiones del criterio de validación del Sprint 24 en formularios agregados después de su cierre
  (Sprint 111): `_guardar_tributario` no validaba signo/rango de `valor`, `base_sancion` ni los 5 campos de
  renta líquida gravable (ahora exigen `>0`/`>=0` según el campo); `fecha_fin_pactada` de un contrato a
  término fijo/obra-labor (Sprint 92) solo se validaba al liquidar, nunca al guardar (ahora se compara
  contra `fecha_fin` al guardar); y `DescuentoLaboralFormDialog` no tenía la advertencia de "posible
  sobrepago" que ya tiene `AbonoFormDialog` pese a seguir el mismo patrón — agregada. También homologado el
  título `"Datos invalidos"` en `expedientes.py`, que decía `"Datos incompletos"`.
- 3 mismatches de identidad visual en las tablas de cronología del PDF y del Word (Sprint 108, reportado por
  el despacho): el borde/grid de las 5 tablas de `app/reports/pdf.py` estaba en borgoña (debía ser negro),
  la fila de TOTALES en negro (debía ser borgoña de marca) y el encabezado sin la fuente
  `AncizarSans-ExtraBold` (registrada ahora con `pdfmetrics.registerFont`). `app/reports/word.py` no tenía
  ningún color/relleno propio en sus tablas (ni fondo negro/texto crema en encabezados, ni borgoña en
  totales) — corregido con sombreado de celda vía XML (`_sombrear_celda`) y runs con color/negrita/fuente
  explícitos (`_escribir_celda`). De paso se corrigió un bug de `_escribir_celda` que dejaba el texto con
  estilo como el segundo run de la celda (invisible para cualquier lector que solo mirara `runs[0]`) por
  llamar `celda.text = ""` antes de `add_run()`.
- `Iniciar BASTIUM.bat` cerraba con `ModuleNotFoundError: No module named 'PySide6'` (Sprint 117,
  reportado por el usuario): solo validaba que existiera `.venv\Scripts\python.exe`, no que tuviera las
  dependencias instaladas, y un `.venv` vacío (solo `pip`) pasaba la validación. El lanzador ahora (1) crea
  el `.venv` si falta (`py -3`, con `python` como alternativa), (2) comprueba que se puedan importar las
  dependencias críticas (PySide6, sqlalchemy, docx, reportlab, rich, matplotlib, holidays) y, si no, corre
  `pip install -r requirements.txt`, y (3) muestra mensajes claros si la creación o la instalación fallan
  (incluida la sugerencia de usar Python 3.12/3.13 si PySide6 no tiene versión para la de la máquina).
  También se entrecomilló `cd /d "%~dp0"`: la ruta del proyecto tiene un espacio (`BASTIUM CALCULOS`).
- `aplicar_migraciones_pendientes()` nunca ejecutaba `scripts/migrate_salario_domestico_sprint96.py`
  (Sprint 117): el modelo `Obligacion` ya mapeaba `salario_diario`/`dias_laborados_semana` desde el
  Sprint 96, pero una `bastium.db` anterior fallaba al abrir con
  `sqlite3.OperationalError: no such column: obligaciones.salario_diario` (el Dashboard, que carga todas las
  obligaciones al iniciar, fue el primero en tocarla). Quedó oculto hasta ahora porque nadie había abierto
  la app con una BD vieja desde el Sprint 96. La migración se conecta al arranque y se agrega una prueba de
  regresión en `tests/database/test_migrations.py`.
- CI en `main` rota durante ~60 runs consecutivos (2026-08-20 a 2026-09-20) por un único test roto
  (Sprint 116): `test_ventana_restaura_tamano_guardado_entre_sesiones` asumía un ancho de ventana
  restaurado hardcodeado (780px) que el `minimumSizeHint()` actual de `MainWindow` (878px, creció con el
  contenido del sidebar/breadcrumb) ya no permite, y leía el tamaño de la segunda ventana antes de que
  Qt terminara de resolver su layout (`restoreGeometry()` corre en `__init__`, antes de `show()`).
  Corregido capturando el tamaño esperado después del `resize()` real (no una constante) y mostrando la
  segunda ventana antes de comparar tamaños — robusto ante futuros cambios de `minimumSizeHint()`.
- Test que colgaba la suite completa indefinidamente (Sprint 103):
  `test_pago_por_rango_dialog_con_remanente_no_confirma_ni_crea_abonos` llamaba a
  `PagoPorRangoDialog.confirmar()` sin mockear el `QMessageBox.warning` modal que se dispara con remanente
  sin cubrir — `pytest` sin filtros nunca terminaba. Corregido agregando el mismo `monkeypatch` que ya usa
  el resto del proyecto para ese patrón; sin cambios en `app/`.
- El conteo de días de `calcular_densidad_semanas` (densidad pensional, IBL) no era inclusivo (Sprint 78):
  usaba `(fin - inicio).days` en vez de `+1`, a diferencia de la regla general confirmada por el despacho
  desde el Sprint 3. Corregido en `app/engine/labor/ibl.py`; el caso de prueba judicial ya citado (348 días)
  sigue dando 50 semanas con el +1 (coincidencia de redondeo, no una excepción real).
- El checkbox "Aplica indexación IPC" seguía invisible en Civil/Familia tras el fix del Sprint 67 (Sprint
  71): el checkbox en sí ya estaba bien estilado, pero el `QGroupBox` marcable que lo contiene
  (`grupo_tasas_intereses`) usa un subcontrol distinto (`QGroupBox::indicator`), no cubierto por esas
  reglas — agregadas para los 3 `QGroupBox` marcables del proyecto, en ambos temas.
- El diálogo "Agregar obligación" era tan grande que el botón "Guardar" no aparecía a simple vista, y sus 3
  secciones quedaban apiladas en una sola columna sin importar el tamaño de la ventana (Sprint 72).
  Reorganizado en un `QGridLayout` de 2 columnas ("Tasas e intereses" a la derecha de "Datos básicos")
  envuelto en un `QScrollArea`, con tamaño inicial fijo (1300×650) que deja el botón "Guardar" siempre
  visible en una pantalla estándar (1366×768) en las 6 áreas del derecho.
- El combo "Reajuste anual" de una obligación Recurrente Civil/Familia no se precargaba al editar (Sprint
  76): siempre mostraba "Ninguno" sin importar el valor real guardado, y volver a dar clic en "Guardar" sin
  tocar ese campo revertía silenciosamente `tipo_reajuste_anual` a `NINGUNO` en la base de datos (el
  guardado original sí funcionaba bien — el problema era solo la precarga al editar). Corregido en
  `app/views/obligaciones.py::_precargar_desde_obligacion`, con 2 tests de regresión nuevos.
- La tabla de cronología del PDF y del Word se salía de los márgenes de la página (Sprint 76): con 10-11
  columnas y sin ancho fijo, reportlab (PDF, sin `colWidths`) y `Table Grid` en modo autofit-to-contents
  (Word) ensanchaban cada columna al ancho de su texto sin wrap, ignorando el margen impreso. Corregido con
  orientación horizontal, anchos de columna proporcionales explícitos en ambos formatos, y "Concepto" con
  word-wrap en el PDF.
- "Intereses Generados" en el resumen ejecutivo del PDF/Word/pantalla quedaba por debajo del interés real
  en cualquier expediente con 2 o más obligaciones (Sprint 76): la fila de cierre consolidada que fusiona
  varias obligaciones aisladas fijaba su interés en `$0.00` en vez de sumar el interés de cierre real de
  cada una. El "Saldo Final de Intereses" y el "Gran Total Adeudado" siempre fueron correctos — solo el
  subtotal informativo estaba mal. Corregido en `app/services/area_strategy.py::_fusionar_resultados`.
- La fila de un abono mostraba el texto literal "PAYMENT" como concepto en la cronología liquidada, en vez
  de un texto legible (Sprint 76) — el evento de pago nunca llevaba un `label` en su payload. Corregido en
  `app/services/motor_universal.py`: ahora muestra "Abono — {referencia}" (o solo "Abono" sin referencia).
- `aplicar_migraciones_pendientes()` fallaba con `sqlite3.OperationalError: no such column:
  parametros_legales.areas_derecho` en cualquier `bastium.db` real sembrada antes del Sprint 57: como
  `migrar_parametros_legales()` corría antes que `migrar_parametros_area_unidad()` (quien agrega esas
  columnas), y el modelo ORM ya las declaraba como mapeadas, la primera consulta a `ParametroLegal` las
  seleccionaba sin importar que la migración que las crea todavía no hubiera corrido. Corregido llamando
  `migrar_parametros_area_unidad()` también antes de `migrar_parametros_legales()` (además de la llamada ya
  existente después, necesaria para completar filas recién sembradas) — es idempotente, llamarla dos veces
  es gratis.
- Eliminar una Obligación no refrescaba las tablas de Abonos/Eventos Laborales en pantalla:
  `_eliminar_obligacion` ya borraba en cascada sus abonos/eventos/descuentos laborales en la base de
  datos, pero solo refrescaba `tabla_obligaciones` — las otras 3 tablas quedaban mostrando filas fantasma
  con botones Editar/Eliminar conectados a ids ya inexistentes; un clic ahí disparaba `session.delete(None)` y
  `sqlalchemy.orm.exc.UnmappedInstanceError`. Corregido refrescando las 4 tablas relacionadas tras eliminar,
  y agregando verificación defensiva (aviso amigable en vez de traceback) en los 5 métodos de
  editar/eliminar de `expediente_detalle.py`.
- Al editar un abono, la detección de sobrepago contaba doble su propio valor anterior (Sprint 60):
  sumaba el monto viejo y el nuevo del mismo abono, disparando una advertencia de sobrepago falsa en
  casos donde el total real seguía dentro del valor de la obligación.
- 3 bugs de UI en el Dashboard (Sprint 55): la gráfica de expedientes por área se quedaba con los colores
  del tema anterior al volver a la pantalla con el botón "Volver" (solo "Inicio" la refrescaba); las
  etiquetas de la gráfica se superponían al redimensionar la ventana (el layout no se recalculaba); y las
  3 tablas del Dashboard eran editables con doble clic sin persistir el cambio.
- `aplicar_migraciones_pendientes(db_path)` ignoraba `db_path` al sembrar `parametros_legales` (Sprint 52):
  el script de siembra usaba siempre el engine global en vez de la ruta recibida — inofensivo en producción
  (donde siempre apunta a la misma `bastium.db`), pero hacía que la suite de tests tocara la base real como
  efecto secundario, y era una trampa para cualquier uso futuro de `db_path` con una base distinta.
- Patrón N+1 de consultas en el Dashboard (Sprint 53): calcular las alertas de plazos próximos a vencer
  abría una sesión SQLAlchemy nueva por cada obligación no pagada (una por cada `fecha_origen` distinta);
  armar la actividad reciente consultaba una vez por expediente. Corregido con una precarga de parámetros
  en memoria (`app/services/parametro_service.py::precargar_parametro()`) y una consulta `IN` batched
  (`app/engine/audit/service.py::historial_de_expedientes()`).
- `sqlite3.OperationalError: no such column: obligaciones.costas_tipo_proceso` al abrir la app con una
  `bastium.db` creada antes de los Sprints 18-20 (Sprint 51) — causa raíz: 3 scripts de migración de
  esquema nunca se habían corrido, y además la tabla `parametros_legales` estaba completamente vacía
  (el motor de cálculo entero dependía de ella). Ambos huecos se cierran automáticamente ahora.
- Etiquetas huérfanas en `QFormLayout` (Sprint 39): campos condicionales de `ObligacionFormDialog`,
  `EventoLaboralFormDialog` y `ParametroFormDialog` dejaban su etiqueta de texto visible sin el campo
  editable al ocultarse (`widget.setVisible(False)` no sincroniza el `QLabel` que genera
  `addRow(str, widget)`). Corregido de forma centralizada con
  `app/views/form_utils.py::set_row_visible()`.
- La tabla de detalle del PDF/Word mostraba $0 de interés causado en todas las filas de las 6 áreas,
  aunque el saldo final de intereses ya era correcto (Sprint 40) — `LiquidationCore` nunca atribuía el
  interés causado por paso del tiempo a la fila de su evento. No afecta ningún saldo final ya calculado
  ni liquidaciones archivadas, solo el desglose de detalle por período.
- Los botones "Volver"/"Inicio" de `MainWindow` reaparecían visibles tras el primer render real de la
  ventana pese a estar en la pantalla inicial (Sprint 49) — `QToolBar` reseteaba su visibilidad en un
  evento de layout que el bucle de eventos real dispara después de `show()`. Corregido migrando esos
  botones a `QAction`; superado además por construcción al reemplazar el `QToolBar` por el sidebar del
  Sprint 50.

### Changed
- **Etiquetas del repositorio definidas y en español** (PR #101): nueva guía [`docs/equipo/ETIQUETAS.md`](docs/equipo/ETIQUETAS.md)
  con qué significa cada etiqueta, cuándo se pone, quién la pone y la quita y qué mueve sola en el tablero. Quedan 23
  etiquetas agrupadas por color y con descripción: `enhancement` → `mejora`, `documentation` → `documentacion`,
  `question` → `pregunta`, `duplicate` → `duplicado`, `wontfix` → `no-se-hara`, `good first issue` → `para-empezar`;
  se eliminan `sprint-118`, `invalid` y `help wanted`. La plantilla de solicitud de funcionalidad usa `mejora`. Los
  Sprints 88 (espera la tabla oficial de % de cotización, `dato-externo`) y 99 (vuelve a Backlog) ya no esperan al
  despacho.
- **Respuestas del despacho del 29/11/2026 incorporadas** (repreguntas 1 a 5 del Sprint 131; PR #104): costas
  primero por defecto (costas aprobadas → intereses → capital); indexación e intereses moratorios no se suman en
  laboral, pensional y comercial, pero el 6 % civil sí, sobre el capital indexado; el festivo de Chiquinquirá se
  mantiene (Ley 2578 de 2026, art. 6); auxilio de transporte con el Decreto 1573 de 2024 (2025) y el Decreto 1470 de
  2025 (2026); tasas efectivas anuales con días reales sobre 365. Solo queda abierta la repregunta 6
  (`modo_cierre_plazo`). Sin cambios de cifras todavía: cada bloque se programa con su tabla de antes y después.
- **Pagos anticipados imputados a las cuotas por vencer** (Sprint 131, bloque E; respuesta del despacho del
  27/11/2026, Sprint 118 P4; PR #100): un abono que llega cuando todavía no hay nada exigible ya no queda como saldo a
  favor sin usar: se imputa a la(s) cuota(s) siguientes por orden de vencimiento y reduce su capital (y sus intereses).
  Nuevo parámetro `pago_anticipado_modo` (`IMPUTAR` por defecto; `SALDO_A_FAVOR` se registra como saldo a favor y se
  aplica en la fecha de vencimiento) con la alerta "Pago anticipado imputado a la obligación más próxima", y
  `mutuo_con_intereses_pactados`, que agrega la alerta de posible perjuicio al acreedor (Art. 1554/2229). El sobrepago
  a mitad del proceso (cuando ya había deuda exigible) sigue como saldo a favor del deudor (Sprints 23/46). Cambia
  cifras solo en casos con abono anticipado: abono de 300 el 10/01/2026 y cuotas de 1.000 el 01/03 y el 01/04 → capital
  de la primera cuota 700,00 (antes 1.000,00) y capital al corte 1.700,00 (antes 2.000,00).
- **Horas extra festivas antes del 01/07/2025 por recargo** (Sprint 131, bloque F, parte 1; respuesta del despacho
  del 27/11/2026, Sprint 119 P1; PR #102): el factor de HEFD/HEFN sale siempre del recargo festivo vigente en la fecha
  (`HEFD = 1 + recargo + 0,25`; `HEFN = 1 + recargo + 0,75`). Antes del 01/07/2025 (recargo 75 %) da 2,00 y 2,50; los
  tramos de la Ley 2466 no cambian. El diálogo de horas extra ya no pide porcentaje y desaparece el error por falta de
  porcentaje; las filas guardadas con porcentaje digitado se liquidan con el factor del motor (la columna
  `porcentaje_manual` queda sin uso, sin migración). Cambia cifras solo en esas horas: HEFN, 2 h × $10.000 el
  30/06/2025 = $50.000,00.
- **Interés redondeado una vez por tramo** (Sprint 131, bloque B; respuesta del despacho del 27/11/2026, Sprint 118
  P3; PR #99): `PoliticaCausacion.EXACTA_POR_PERIODO` es el valor por defecto en `LiquidationCore` y
  `UniversalLiquidationService`; el interés de cada tramo se suma con la tasa completa y se redondea a centavos una
  sola vez (`ROUND_HALF_UP`). `LEGADA_DIARIA_REDONDEADA` queda solo para reproducir documentos viejos. Cambia cifras
  en centavos o pocos pesos: 10.000.000 al 6 % durante 366 días pasa de 601.645,44 a 601.643,84; Radicado 2224, Gran
  Total de 8.002.521,44 a 8.002.495,51.
- **Vacancia judicial hasta el 10 de enero y perfiles de calendario** (Sprint 131, bloque D, parte 1; respuesta del
  despacho del 27/11/2026, Sprint 118 P1 y P6; PR #92): la vacancia de fin de año va del 20/12 al 10/01 inclusive
  (Ley 31/1971 art. 1 lit. b); el 11 de enero es hábil salvo fin de semana o festivo. Nuevo `PerfilCalendario`
  (`JUDICIAL_ORDINARIO` por defecto, `TUTELA`, `HABEAS_CORPUS`, `ADMINISTRATIVO`) en `es_dia_habil`,
  `sumar_dias_habiles`, `dias_habiles_entre` y `vencimiento_calendario`. Cambia plazos (p. ej. 5 días hábiles desde
  el 05/01/2028 vencen el 17/01/2028, antes el 18/01), ningún monto.
- **Formato colombiano de cifras** (Sprint 131, bloque A; respuesta del despacho del 27/11/2026, PR #90): montos
  `$1.500.000,00` (punto de miles, coma decimal, siempre dos decimales), negativos `−$1.500.000,00` y porcentajes
  `6,00 %` con espacio duro, en pantalla, PDF, Word, memoriales, avisos y mensajes de error. Todo sale de
  `app/core/formato.py` (también `Money`, `Rate` y `Percentage` al convertirse en texto); nueva
  `formatear_tasa_tecnica` con diez decimales para el anexo de parámetros. Solo presentación: ninguna cifra cambia.
- Flujo de trabajo unificado (2026-11-29): 6 estados iguales en el tablero y en `Pendientes.md` (Backlog, Listo, En
  progreso, En revisión, Bloqueado, Hecho); los estados viejos (Parcial, Bug, Reabierto) pasan a etiquetas o a
  tarjetas propias. Nueva guía `docs/equipo/FLUJO_DE_TRABAJO.md` (asignación, notas de entrega, revisión, bloqueos y
  sincronización) y prueba `tests/docs/test_estados_pendientes.py` que exige los 6 estados.
- Documentación (2026-11-29): respuestas del despacho del 27/11/2026 transcritas a Preguntas Respondidas
  (Sprints 18, 79, 97/98, 118-124 y 129); 5 repreguntas en Abiertas (Sprint 131); plan de implementación por bloques
  en Pendientes (Sprint 131); decisiones de paleta, gráficas, huella de verificación y adopción de API y gestor
  reflejadas en la guía de identidad, la revisión de plataforma, visión y riesgos.
- Regla de `main` (2026-11-23): la rama del PR debe estar al día con `main` antes de integrar; los colaboradores
  del repositorio quedan con rol Write en el tablero Kanban. Documentado en `CONTRIBUTING.md`.
- Regla de `main` (2026-11-23): `test (3.15)` pasa a ser check obligatorio junto a 3.13 y 3.14. Roles, reglas y la
  excepción "opción B" documentados en `CONTRIBUTING.md` y `.github/CODEOWNERS`; riesgo R15.
- Motor sin base de datos (Sprint 130, fase 1 del parche de plataforma, ADR-008): importar el motor de
  liquidación ya no carga SQLAlchemy, `database`, `holidays` ni Qt. Ninguna cifra cambia.
- Separador de miles en pantalla (Sprint 129): los montos se ven como en el PDF (`$1,500,000.00`) y las tasas
  como porcentaje; formato único en `app/core/formato.py` para pantalla, PDF y Word (redondeo ROUND_HALF_UP).
- Tablas de pantalla (Sprint 127): montos, tasas y cantidades alineados a la derecha (Resultado, Detalle del
  expediente, Pago por rango); el historial del expediente muestra el nombre legible del área.
- Ícono de ventana (Sprint 122): el monograma oficial reemplaza el círculo borgoña provisional del Sprint 31
  (`resources/icon_app.svg`, eliminado).
- **Python 3.15 como versión principal** (Sprint 122): suite completa verificada en 3.15.2; la CI prueba 3.13,
  3.14 y 3.15; `ruff` con `target-version = "py315"`; `Iniciar BASTIUM.bat` crea el entorno con 3.15 si está
  instalado.
- README reorganizado (Sprint 122) siguiendo READMEs de proyectos similares: logo, enlaces clave, qué calcula por
  área, instalación para usuarios separada de la del equipo, tablero Kanban público y carpetas de Drive.
- **Suma Única con abonos tramo a tramo** (Sprint 104, respuesta del despacho, patrón X9): en cada abono se
  indexa el capital, se causa el interés del tramo a la tasa pura mensual 0,0048676 y el abono se imputa costas
  → intereses → indexación → capital (Art. 1653 C.C.). Cambia el saldo de esas liquidaciones; sin abonos o sin
  Suma Única no cambia nada.
- Formato de fecha único dd/mm/aaaa en toda la interfaz (Sprint 106), independiente de la configuración regional,
  con prueba de guardia; las fechas anuales fijas de una obligación recurrente pasan de texto libre a un selector
  de día y mes (el formato guardado no cambia).
- **Interés civil con fórmula lineal** (Sprint 76, respuesta del despacho): el 6 % del Art. 1617/2232 C.C. y
  las tasas pactadas sin capitalización (Civil/Familia, Honorarios, Comercial modo IPC + civil) se convierten a
  diaria con `tasa_anual / 365` en vez de la efectiva compuesta. Cambia el interés de esas liquidaciones (p. ej.
  $49.315,20 en vez de $47.896,20 por $10.000.000 a 30 días). Radicado 2224 reproduce el valor esperado
  ($8.002.521,44). Usura/IBC, Art. 884, mora laboral, DTF, Sancionatorio y E.T. 635 no cambian.
- **Costas procesales sin intereses** (Sprint 79, respuesta del despacho): las costas son un componente aparte de
  la deuda que nunca genera interés, en todas las áreas y algoritmos, y se pagan primero al imputar un abono.
  PDF, Word y pantalla las muestran como rubro propio. Baja el interés de toda liquidación con costas.
- Navegación de "Parametros" reorganizada en "Configuraciones" (Sprint 66): el botón del sidebar pasa a
  llamarse "Configuraciones" y abre una pantalla con submenú lateral (Parámetros/Apariencia, con espacio
  para futuras secciones); el interruptor de modo oscuro/claro, antes alojado en Parámetros, se mueve a la
  nueva sección Apariencia. Sin cambios de comportamiento en la tabla de parámetros legales ni en la
  lógica de tema — solo de ubicación.
- Deuda técnica de `ruff` eliminada por completo (Sprint 48): 447 errores preexistentes (mayoritariamente
  líneas demasiado largas) limpiados sin cambiar comportamiento; `ruff check .` agregado como paso
  obligatorio del pipeline de CI (`.github/workflows/ci.yml`), antes de la suite de tests.
- `docs/usuario/GUIA_USUARIO.md` y 2 `docs/arquitectura/specifications/*.md` actualizados (Sprint 54): describían la barra de
  navegación superior en vez del sidebar del Sprint 50, no mencionaban el modo oscuro ni la gráfica del
  Dashboard, afirmaban que prescripción/caducidad seguía sin conectarse (ya lo estaba desde el Sprint 42),
  y que la UVT seguía sin cargar (cargada desde los Sprints 5/14). `CONTRIBUTING.md` actualizado con los
  prefijos de commit realmente usados en el repo (`merge:`, `refactor:`, `perf:`, `style:`, `build:`).
- Housekeeping organizacional (Sprint 113): `docs/SECURITY.md` documenta el riesgo conocido de
  `bastium.db` sin cifrado en reposo; `requirements.txt` gana `pytest-cov`; `.github/workflows/ci.yml`
  corre la suite en matriz Python 3.13/3.14 con `--cov=app --cov=database --cov-fail-under=90`.
- Mantenibilidad interna, sin cambios de comportamiento (Sprint 114): la fixture de sesión SQLite en
  memoria duplicada en 8 archivos de `tests/views/` se centraliza en `tests/views/conftest.py`;
  `LaboralStrategy.liquidar()` (`app/services/area_strategy.py`) se reduce de ~300 a ~107 líneas
  extrayendo cada categoría (prestaciones sociales, seguridad social, mora Art. 65 CST, despido
  injustificado, descuentos del empleador) a un método privado; `FormDialogBase`
  (`app/views/form_utils.py`) centraliza el patrón "guardar y cerrar" que repetían 6 diálogos de
  formulario; ADR-006 documenta la convención "validación de forma → vista; validación de dominio/cálculo
  → services".
- El campo "Vigente hasta" ahora explica en la propia UI por qué está deshabilitado cuando el parámetro
  no usa fecha de fin, en vez de desaparecer sin explicación.

## [0.1.0] - 2026-08-04

Primera versión etiquetada del proyecto. BASTIUM ya calcula liquidaciones completas en las áreas
Civil/Familia, Comercial, Sancionatorio, Honorarios/Litigio, Laboral y Tributario, con exportación a
PDF/Word, historial de auditoría por expediente, y parámetros legales versionados editables desde la
interfaz. Este sprint (28) no agrega funcionalidad de cálculo — profesionaliza el repositorio de cara
a su publicación pública en GitHub.

### Added
- Integración continua (GitHub Actions) que corre la suite de `pytest` en cada push/PR a `main`.
- `__version__` (`app/_version.py`), primera versión etiquetada del proyecto.
- Variable de entorno `BASTIUM_DB_PATH` para configurar la ruta de `bastium.db` sin editar código
  fuente.
- `conftest.py` raíz en `tests/` con la fixture de sesión en memoria compartida, reemplazando su
  duplicación en 13+ archivos de test.
- `CONTRIBUTING.md`, `SECURITY.md` (con aviso legal), plantillas de Issues/PR
  (`.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`).
- Badges de CI, versión y licencia, y aviso legal corto, en `README.md`.

[Unreleased]: https://github.com/JoseMsD21/BASTIUM-CALCULOS/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/JoseMsD21/BASTIUM-CALCULOS/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/JoseMsD21/BASTIUM-CALCULOS/releases/tag/v0.2.0
[0.1.0]: https://github.com/JoseMsD21/BASTIUM-CALCULOS/releases/tag/v0.1.0
