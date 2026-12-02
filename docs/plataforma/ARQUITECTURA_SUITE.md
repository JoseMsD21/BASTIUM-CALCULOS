# Bastium · arquitectura de la suite de gestión (`bastium/`)

Estado: 30/11/2026 (Sprint 133). Paquete nuevo dentro de este repositorio, como decidió el despacho
(ADR-009): monolito modular, local, que usa el motor de cálculo existente sin modificarlo.
Guía para el abogado: [GUIA_RAPIDA.md](GUIA_RAPIDA.md) · formatos: [GUIA_FORMATOS.md](GUIA_FORMATOS.md) ·
especificación revisada: [ESPECIFICACION_SUITE_CONECTADA.md](ESPECIFICACION_SUITE_CONECTADA.md).

## 1. Qué resuelve

El ciclo completo de un caso, de punta a punta, con cálculo determinista y la IA solo donde ahorra
trabajo sin poner en riesgo una cifra, una fecha o una cita:

```
Relato en lenguaje natural ─► datos propuestos, cada uno con su frase literal (IA o reglas)
      │                         └─► preguntas de lo que falta, en orden
      ▼
Datos completos ──(evento)──► motor: plazos sustantivos + liquidación (Decimal, huella SHA-256)
      │                        idempotente por huella de entrada; abonos incluidos
      ▼
Anexos numerados por fecha · línea de tiempo · diagnóstico de etapa y siguiente paso
      │
      ▼
Preguntas jurídicas del caso ─► corpus local (FTS5, citas comprobadas) o NotebookLM (ida y vuelta)
      │
      ▼
Formato .docx del despacho ─► requisitos legales del tipo de escrito ─► secciones ia.* con citas
[F#] comprobadas ─► verificador (cifras, letras, fechas, radicado, documentos, género, citas)
      │
      ▼
Contraparte: reglas (prescripción, poder, título, notificación, abonos, inmediatez…) + IA de otro
proveedor ─► matriz de ataques y blindaje ─► paquete de evidencia (.zip con huellas)
      │
      ▼
Correo al abogado responsable (.eml local por defecto, o SMTP del despacho) ─► versión final firmada
─► medición de correcciones ─► control de calidad (Pareto, causa raíz, acción de mejora)

Vigilancia: Rama Judicial (instancia vigente) · enlace web (GET condicional) · buzón judicial IMAP
(solo lectura) · carpeta sincronizada · importación manual ─► actuación PROPUESTA ─► término
provisional ─► análisis ─► borrador ─► aviso. Término definitivo solo con confirmación humana.
```

## 2. Módulos (cada uno se licencia solo o en paquete y se abre solo)

| Clave | Aplicativo | Carpeta | Depende de |
|---|---|---|---|
| `calculos` | Motor de cálculos | `app/engine` (existente, sin cambios) + `bastium/motor.py` | — |
| `casos` | Gestor de casos | `bastium/casos`, `bastium/extraccion` | calculos |
| `clientes` | Gestor de clientes | `bastium/clientes` | casos |
| `conocimiento` | Gestor de conocimiento | `bastium/conocimiento` | — |
| `documentos` | Automatizador de documentos | `bastium/documentos`, `bastium/flujo` | casos |
| `verificador` | Verificador y contraparte | `bastium/verificador` | documentos |
| `vigilancia` | Buscador de actualizaciones | `bastium/vigilancia` | casos |
| `calidad` | Control de calidad | `bastium/calidad` | casos |
| `agentes` | Orquestador de IA | `bastium/agentes` | — |

La licencia es `[modulos] habilitados` en `bastium.toml`; `plataforma/licencias.py` valida las
dependencias al arrancar y la interfaz oculta lo no licenciado. `python -m bastium app <aplicativo>`
abre un solo aplicativo con lo mínimo que necesita (`licencias.con_dependencias`).

### Conexión entre aplicativos (eventos con bandeja de salida transaccional)

| Evento | Lo publica | Lo escucha | Efecto |
|---|---|---|---|
| `caso.datos`, `caso.parte`, `caso.abono` | `casos/servicio.py` | `casos/auto_calculo.py` | plazos y liquidación automáticos |
| `caso.liquidado` | `auto_calculo.py` | (bandeja) | aviso informativo con saldo y huella |
| `caso.anexo` | `casos/anexos.py` | (bandeja) | trazabilidad |
| `actuacion.nueva` | `casos/servicio.py` | (bandeja) | trazabilidad |
| `alerta` | varios | `sistema.py` → notificador | bandeja, correo, Telegram |

El evento se escribe en la MISMA transacción que el cambio; `Contexto.despachar` lo entrega después
(la interfaz lo hace al terminar cada POST y el vigilante cada minuto). Cada evento se TOMA con un
UPDATE atómico (`bandeja_salida.tomado_en`): dos conexiones nunca lo entregan dos veces.

## 3. Mapa de archivos

```
bastium/
├── __main__.py            iniciar | app <aplicativo> | demo | vigilar | respaldar | plantillas |
│                          formatos | guia-formatos | diagnostico | borrador |
│                          importar-actuaciones | calidad | estado
├── sistema.py             raíz de composición: arma los módulos licenciados y conecta eventos
├── motor.py               ÚNICA puerta al cálculo (LiquidationCore, EXACTA_POR_PERIODO, Rounding)
├── nucleo/                reglas puras, sin base de datos ni red
│   ├── dinero.py          Decimal estricto (rechaza float) y lectura desconfiada de cifras es-CO
│   ├── letras.py          cifras y fechas en letras («UN MILLÓN … PESOS M/CTE ($…)»)
│   ├── calendario.py      calendario judicial propio: Emiliani, Pascua, vacancias, perfiles
│   ├── huella.py          JSON canónico y SHA-256 («huella de verificación»)
│   ├── texto.py, reloj.py, errores.py (RFC 9457)
├── plataforma/
│   ├── bd.py              SQLite (WAL, FK), migraciones por user_version, bitácora inmodificable
│   ├── contexto.py        conexión + reloj + config + eventos (bandeja de salida transaccional)
│   ├── bitacora.py        cadena de huellas: detecta alteraciones
│   ├── config.py          bastium.toml en la carpeta de datos (fuera del repositorio)
│   ├── licencias.py       módulos, dependencias y aplicativo solo
│   ├── usuarios.py        usuarios del despacho y abogado responsable de cada caso
│   └── respaldo.py        respaldo en caliente con manifiesto de huellas
├── casos/
│   ├── catalogo.py        lector del catálogo de procesos (datos/catalogo_procesos.json)
│   ├── dominio.py         validación por tipo de campo, faltantes → preguntas, estados
│   ├── servicio.py        abrir, datos, partes, hechos, radicado o enlace, actuaciones (G3),
│   │                      términos, abonos, etapa sugerida, liquidar (huella de entrada)
│   ├── anexos.py          anexos con huella, texto, fecha y clase sugeridas; orden por fecha;
│   │                      línea de tiempo del expediente
│   └── auto_calculo.py    el motor se activa solo con los datos mínimos (idempotente)
├── extraccion/
│   ├── pre_extractor.py   fechas, montos, documentos, radicados, teléfonos (cero tokens)
│   ├── heuristica.py      sin IA: proceso probable, campos con frase de respaldo, hechos en
│   │                      orden cronológico (abreviaturas «C.C.», «Dr.» no cortan frases)
│   └── extractor.py       IA con evidencia literal obligatoria; lo determinista completa
├── clientes/servicio.py   ficha, contactos (calificación, horas de respuesta, falla),
│                          compromisos, semáforo semanal, mensaje de estado, trazabilidad
├── calidad/servicio.py    indicadores, días por etapa, Pareto, causa raíz, informe .md/.csv
├── agentes/
│   ├── base.py, http.py   tipos y cliente HTTP de biblioteca estándar (sin SDKs)
│   ├── proveedores/       gemini.py · anthropic.py · openai_compat.py (Qwen, OpenAI, Ollama)
│   ├── privacidad.py      seudonimización y restauración
│   ├── tareas.py          tareas con nivel mínimo; incluye organizar_y_redactar y
│   │                      ataque_contraparte
│   └── enrutador.py       caché, presupuesto diario, cadenas por nivel, verificador distinto
├── conocimiento/
│   ├── citas.py           lector de citas colombianas → claves (CC/ART-1617, SENT-T-406-1992)
│   ├── corpus.py          ingesta, fragmentación por artículo, FTS5/BM25, estado de una cita
│   ├── cuadernos.py       puente NotebookLM (paquete de fuentes, pregunta seudonimizada,
│   │                      comprobación de citas de la respuesta)
│   └── servicio.py        responder con citas comprobadas; analizar una actuación
├── documentos/
│   ├── ooxml.py           escritor .docx mínimo y reproducible
│   ├── plantillas_base.py plantillas base (se reemplazan por los formatos del despacho)
│   ├── registro.py        formatos del despacho: inspección Jinja (AST), versiones, aprobación
│   ├── diccionario.py     variables admitidas + guía .docx para quien diseña formatos
│   ├── checklists.py      requisitos legales previos por tipo de escrito
│   ├── render.py          Jinja2 + zipfile ({{ }}, {%p %}, {%tr %}); une solo los runs partidos
│   ├── contexto.py        concordancias de género, montos y fechas en tres formas, anexos,
│   │                      abonos, términos, conocimiento, secciones ia.*, sello
│   ├── paquete.py         evidencia: .docx, PDF (LibreOffice), verificación, blindaje,
│   │                      liquidación, tramos.csv y MANIFIESTO con huellas
│   └── servicio.py        generar → verificar → registrar; versión final y sus correcciones
├── flujo/
│   ├── diagnostico.py     etapa, faltantes, documentos de la etapa, siguiente paso
│   ├── preguntas.py       batería jurídica por proceso y escrito; corpus o NotebookLM
│   ├── orquestador.py     caso → cálculo → conocimiento → redacción → verificación →
│   │                      contraparte → evidencia → entrega
│   └── envio.py           .eml local, enlace o SMTP al abogado responsable
├── verificador/
│   ├── servicio.py        controles deterministas + revisión por segundo modelo
│   └── adversarial.py     ataques de la contraparte (reglas + IA de otro proveedor) y blindaje
├── vigilancia/
│   ├── rama_judicial.py   consulta pública: instancia vigente, orden por consecutivo, término
│   │                      informado por el portal como dato a contrastar (sin CAPTCHA)
│   ├── enlace_web.py      GET condicional (ETag/Last-Modified), texto visible, documentos
│   │                      nuevos; en estados electrónicos cuenta solo si aparece el radicado
│   ├── importador.py      JSON, CSV o tabla pegada de la Consulta de Procesos
│   ├── buzon.py           IMAP TLS en solo lectura (EXAMINE, BODY.PEEK), unión por radicado
│   ├── carpeta.py         instantáneas de la carpeta sincronizada del expediente
│   ├── clasificador.py    reglas por tipo de actuación y término literal
│   ├── notificador.py     bandeja, correo y Telegram (sin datos personales afuera)
│   └── servicio.py        5 fuentes, cortacircuitos con espera creciente, novedad → aviso
├── web/                   Starlette + Jinja2; CSP estricta; Ancizar Sans servida localmente
│   └── rutas_suite.py     plantillas, anexos, abonos, preguntas, borrador, blindaje, calidad
└── datos/catalogo_procesos.json   6 áreas, 23 procesos, términos por actuación
```

## 4. Garantías y dónde se prueban (`tests/bastium/`, 152 pruebas)

| Garantía | Código | Prueba |
|---|---|---|
| Cero float fuera de la temperatura de la IA | todo `bastium/` | `test_arquitectura` |
| El cálculo solo entra por `motor.py`; capas respetadas; líneas ≤ 99 | — | `test_arquitectura` |
| Calendario judicial, letras, lectura de cifras ambiguas | `nucleo/` | `test_nucleo` |
| Dato sin frase literal se descarta; sin IA, reglas prudentes completan | `extraccion/` | `test_agentes_extraccion` |
| Nombres y documentos no salen a la nube; presupuesto; verificador distinto | `agentes/` | `test_agentes_extraccion` |
| Con los datos completos el motor liquida solo, una vez; abonos recalculan | `casos/auto_calculo.py` | `test_gestor_reactivo` |
| Régimen sin series oficiales: aviso, nunca una cifra adivinada | `casos/auto_calculo.py` | `test_gestor_reactivo` |
| Anexos idempotentes por huella y numerados por fecha | `casos/anexos.py` | `test_gestor_reactivo` |
| Formato del despacho: variables desconocidas, errores, versiones, aprobación | `documentos/registro.py` | `test_formatos`, `test_web_suite` |
| Requisitos legales bloquean salvo borrador forzado | `documentos/checklists.py` | `test_formatos` |
| Runs partidos se unen sin perder negrita, cursiva ni subrayado | `documentos/render.py` | `test_formatos` |
| Ninguna fuente de vigilancia crea términos definitivos | `vigilancia/*` | `test_vigilancia_fuentes`, `test_vigilancia_sistema` |
| Enlace web: 304 sin descarga; estados ajenos al radicado se ignoran | `vigilancia/enlace_web.py` | `test_vigilancia_fuentes` |
| Buzón en solo lectura (EXAMINE + BODY.PEEK), sin duplicar por UID | `vigilancia/buzon.py` | `test_vigilancia_fuentes` |
| Fuente caída: pausa con espera creciente y evento de calidad | `vigilancia/servicio.py` | `test_vigilancia_sistema` |
| Sin datos esenciales no se redacta; sección con cita inventada se descarta | `flujo/orquestador.py` | `test_flujo_borrador` |
| Redactor y atacante son proveedores distintos; ataque a frase inexistente se descarta | `verificador/adversarial.py` | `test_flujo_borrador` |
| Entrega al responsable (.eml sin red o SMTP) queda registrada | `flujo/envio.py` | `test_flujo_borrador` |
| Calidad: promedios en Decimal, Pareto acumulado, días por etapa desde la bitácora | `calidad/servicio.py` | `test_calidad_usuarios` |
| Bitácora inmodificable y encadenada | `plataforma/bd.py`, `bitacora.py` | `test_casos_clientes` |
| Interfaz: solo 127.0.0.1, cookie, CSRF, CSP, sin estilos en línea | `web/` | `test_web`, `test_web_suite` |

## 5. Orquestación de IA: qué modelo hace qué

| Tarea | Nivel | Primer intento sugerido | Por qué |
|---|---|---|---|
| Faltantes, plazos, cifras, letras, concordancias, mensaje al cliente | Determinista | — | cero tokens, cero riesgo |
| Extraer datos del relato | Bajo | Ollama local o Gemini Flash-Lite | texto corto, salida con esquema y evidencia |
| Clasificar una actuación que no encaja en reglas | Bajo | Ollama / Flash-Lite / Haiku | una etiqueta |
| Analizar qué pide el juzgado | Medio | Gemini Flash / Qwen Plus / Sonnet | expediente resumido + fragmentos |
| Responder consultas al corpus | Medio o alto | según complejidad de la pregunta | citas obligatorias [F#] |
| Redactar una sección argumentativa | Alto | Gemini Pro / Opus / Qwen Max | razonamiento jurídico |
| Revisar argumentos del escrito | Alto (verificador) | proveedor distinto del redactor | no calificarse a sí mismo |
| Redactar secciones `ia.*` con el conocimiento del caso | Alto | Gemini Pro / Opus / Qwen Max | citas [F#] comprobadas antes de entrar al escrito |
| Atacar el escrito como la contraparte | Alto (verificador) | proveedor distinto del redactor | ataques con texto literal; nunca baja el riesgo de las reglas |

Las cadenas se editan en `bastium.toml`. Nombres de modelo: verifíquelos en la consola de cada
proveedor (cambian con frecuencia). Sin ninguna llave, todo funciona en modo determinista.

## 6. Decisiones frente a la propuesta de 8 repositorios (revisión crítica)

| Propuesta recibida | Decisión | Motivo |
|---|---|---|
| 8 repositorios y microservicios con gRPC, NATS/Redis y CRDT | Un paquete con 8 módulos licenciables | ADR-009; un despacho pequeño no opera 8 servicios; mismo aislamiento por capas con pruebas |
| SQLCipher, LanceDB, sqlite-vec | SQLite estándar + FTS5; cifrado de disco del equipo | sin dependencias nativas; FTS5 basta para citas exactas (ADR-013 del parche anterior); vectores cuando la medición lo pida |
| LLMLingua-2 con torch y transformers | Descartado | cientos de MB, y el código recibido tenía un error de índices; el ahorro real viene de caché, reglas y nivel mínimo |
| PydanticAI/LangGraph y `claude-3-5-sonnet` fijo | Enrutador propio sin SDK | independencia de proveedor; el código recibido leía `resp.content.text` (fallo) y aprobaba si el texto contenía «APROBADO» |
| Reflexion que REDACTA la demanda con IA | Plantilla determinista + IA solo para secciones y revisión | la demanda debe salir igual con los mismos datos |
| Scraping con Playwright y OCR del CAPTCHA | Descartado | resolver un CAPTCHA elude un control de acceso del portal; se usa la consulta pública con pausa y la carpeta sincronizada |
| Typst con `sys.inputs.tramos.map` | Descartado | `sys.inputs` solo recibe texto: la tabla no se habría generado |
| Payload con `150000000.00` y `0.28` (float) | Cifras como texto decimal | regla cero float |
| Hash de ejemplo `e3b0c442…` | — | es el SHA-256 del texto vacío: el ejemplo no sellaba nada |
| WhatsApp Meta Cloud por defecto | Mensaje listo para copiar; Telegram/correo opcionales | WhatsApp Business exige cuenta verificada, costo y consentimiento del canal |
| `datetime.utcnow`, consulta LanceDB con f-string (inyección) | No usados | obsoleto e inseguro |

## 7. Dependencias (requirements-gestor.txt)

starlette, jinja2, python-multipart, uvicorn, python-docx. Opcional: pypdf (texto de PDF en anexos,
corpus y estados electrónicos) y LibreOffice instalado en el equipo (PDF del paquete de evidencia).
Todo lo demás es biblioteca estándar (sqlite3, urllib, smtplib, imaplib, email, zipfile, difflib,
html.parser). Agregar un paquete exige una razón escrita aquí.

## 8. Límites conocidos y tareas

| # | Límite | Tarea | Responsable |
|---|---|---|---|
| L1 | El contrato del portal de la Rama Judicial no es público | Capturar respuestas reales con un radicado propio y fijarlas en `tests/bastium/datos/` (D1-2); leer sus términos de uso (S123-2) | Desarrollador 1 + abogado |
| L2 | Las plantillas base no están aprobadas por el despacho | Revisar texto, normas y estilo de cada una en Word; marcar `revisada_por_despacho` | Abogado |
| L3 | El catálogo de procesos no está revisado (`revisado_por_despacho: false`) | Confirmar competencias, normas y términos de los 23 procesos | Abogado |
| L4 | El gestor solo liquida interés civil y alimentos | Llevar usura, laboral, pensional y tributario por `motor.py` tras unificar parámetros (D2-1, D2-2) | Desarrollador 2 |
| L5 | Usuarios y responsables sin autenticación propia | Hecho: usuarios, roles y responsable por caso. Pendiente: inicio de sesión por usuario si el despacho usa un equipo compartido (D1-7) | Desarrollador 1 |
| L10 | Formatos oficiales del despacho aún no subidos | Diseñarlos con GUIA_FORMATOS.md, subirlos y aprobarlos | Abogado |
| L11 | Estados electrónicos escaneados (imagen) | Sin texto no se puede buscar el radicado: se avisa como documento nuevo para revisión humana; OCR local (Tesseract) solo si el volumen lo justifica | — |
| L12 | Contrato del buzón y del enlace web varía por juzgado | Probar con el buzón real del despacho y 3 micrositios de juzgados de Neiva | Desarrollador 1 |
| L6 | NotebookLM sin API para cuentas personales | Puente manual implementado; adaptador para NotebookLM Enterprise solo si se contrata | — |
| L7 | Cifrado en reposo | ADR de cifrado (D1-5): hoy, cifrado de disco del sistema operativo | Desarrollador 1 |
| L8 | No probado en Windows real | Probar `Bastium.bat`, la ventana de carga y rutas con tildes (D1-3) | Desarrollador 1 |
| L9 | Festivo de Chiquinquirá sin verificar | Al verificar la Ley 2578 de 2026, cambiar `verificado=True` en `nucleo/calendario.py` | Abogado |
