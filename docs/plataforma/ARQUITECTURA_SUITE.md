# Bastium · arquitectura de la suite de gestión (`bastium/`)

Estado: 30/11/2026 (Sprint 132). Paquete nuevo dentro de este repositorio, como decidió el despacho
(ADR-009): monolito modular, local, que usa el motor de cálculo existente sin modificarlo.
Guía para el abogado: [GUIA_RAPIDA.md](GUIA_RAPIDA.md).

## 1. Qué resuelve

El ciclo completo de un caso, de punta a punta, con cálculo determinista y la IA solo donde ahorra
trabajo sin poner en riesgo una cifra o una cita:

```
Relato desordenado ─► propuesta de datos con evidencia literal ─► preguntas de lo que falta
      │                                                                    │
      ▼                                                                    ▼
Caso completo ─► motor (Decimal, huella SHA-256) ─► plazos y liquidación exactos
      │
      ▼
Paquete exacto para el gestor de conocimiento (hechos, fechas, obligaciones, términos)
      │
      ▼
Documento .docx desde la plantilla del proceso ─► verificador (cifras, letras, fechas,
documentos, concordancia de género, citas contra el corpus) ─► segundo modelo revisa argumentos
      │
      ▼
Vigilancia (Rama Judicial + carpeta del expediente) ─► actuación propuesta ─► término provisional
─► análisis ─► borrador verificado ─► aviso inmediato al abogado responsable
      │
      ▼
Clientes: contacto semanal con mensaje de estado armado con datos exactos del caso
```

## 2. Módulos (cada uno se licencia solo o en paquete)

| Clave | Aplicativo | Carpeta | Depende de |
|---|---|---|---|
| `calculos` | Motor de cálculos | `app/engine` (existente) + `bastium/motor.py` | — |
| `casos` | Gestor de casos | `bastium/casos`, `bastium/extraccion` | calculos |
| `clientes` | Gestor de clientes | `bastium/clientes` | casos |
| `conocimiento` | Gestor de conocimiento | `bastium/conocimiento` | — |
| `documentos` | Automatizador de documentos | `bastium/documentos` | casos |
| `verificador` | Verificador de escritos | `bastium/verificador` | documentos |
| `vigilancia` | Vigilancia judicial | `bastium/vigilancia` | casos |
| `agentes` | Orquestador de IA | `bastium/agentes` | — |

La licencia es la lista `[modulos] habilitados` de `bastium.toml`; `plataforma/licencias.py` valida
las dependencias al arrancar y la interfaz oculta lo no licenciado.

## 3. Mapa de archivos

```
bastium/
├── __main__.py            lanzador: iniciar | demo | vigilar | respaldar | plantillas | estado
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
│   ├── licencias.py       módulos y dependencias
│   └── respaldo.py        respaldo en caliente con manifiesto de huellas
├── casos/
│   ├── catalogo.py        lector del catálogo de procesos (datos/catalogo_procesos.json)
│   ├── dominio.py         validación por tipo de campo, faltantes → preguntas, estados
│   └── servicio.py        abrir, datos, partes, hechos, radicado, actuaciones (G3), términos,
│                          plazos sustantivos, liquidar, paquete para conocimiento
├── extraccion/
│   ├── pre_extractor.py   fechas, montos, documentos, radicados, teléfonos (cero tokens)
│   └── extractor.py       IA con evidencia literal obligatoria; descarta lo no respaldado
├── clientes/servicio.py   ficha, contactos, compromisos, semáforo semanal, mensaje de estado
├── agentes/
│   ├── base.py, http.py   tipos y cliente HTTP de biblioteca estándar (sin SDKs)
│   ├── proveedores/       gemini.py · anthropic.py · openai_compat.py (Qwen, OpenAI, Ollama)
│   ├── privacidad.py      seudonimización y restauración
│   ├── tareas.py          tareas con nivel mínimo (bajo, medio, alto) e instrucciones
│   └── enrutador.py       caché, presupuesto diario, cadenas por nivel, verificador distinto
├── conocimiento/
│   ├── citas.py           lector de citas colombianas → claves (CC/ART-1617, SENT-T-406-1992)
│   ├── corpus.py          ingesta, fragmentación por artículo, FTS5/BM25, estado de una cita
│   ├── cuadernos.py       puente NotebookLM (paquete de fuentes, pregunta seudonimizada,
│   │                      comprobación de citas de la respuesta)
│   └── servicio.py        responder con citas comprobadas; analizar una actuación
├── documentos/
│   ├── ooxml.py           escritor .docx mínimo y reproducible
│   ├── plantillas_base.py plantillas: alimentos, ejecutivo, liquidación, poder, tutela…
│   ├── render.py          Jinja2 + zipfile ({{ }}, {%p %}, {%tr %}), variables estrictas
│   ├── contexto.py        concordancias de género, montos y fechas en tres formas
│   └── servicio.py        generar → verificar → registrar con huella
├── verificador/servicio.py  controles deterministas + revisión por segundo modelo
├── vigilancia/
│   ├── rama_judicial.py   cliente de la consulta pública (con pausa, sin CAPTCHA ni credenciales)
│   ├── carpeta.py         instantáneas de la carpeta sincronizada del expediente
│   ├── clasificador.py    reglas por tipo de actuación y término literal
│   ├── notificador.py     bandeja, correo y Telegram (sin datos personales afuera)
│   └── servicio.py        el flujo novedad → aviso
├── web/                   Starlette + Jinja2; un solo script propio (cifras); CSP estricta
└── datos/catalogo_procesos.json   6 áreas, 23 procesos, términos por actuación
```

## 4. Garantías y dónde se prueban (`tests/bastium/`, 107 pruebas)

| Garantía | Código | Prueba |
|---|---|---|
| Cero float fuera de la temperatura de la IA | todo `bastium/` | `test_arquitectura` |
| El cálculo solo entra por `motor.py` | — | `test_arquitectura` |
| Valor de oro 601.643,84 (10 M al 6 % por 366 días) | `motor.py` | verificado en ejecución |
| Vacancia 20-dic a 10-ene, Semana Santa, Emiliani, Chiquinquirá con fecha más temprana | `nucleo/calendario.py` | `test_nucleo` |
| Cifras en letras con apócope y «de» tras millón | `nucleo/letras.py` | `test_nucleo` (14 casos) |
| Lectura de cifras ambiguas se rechaza | `nucleo/dinero.py` | `test_nucleo` |
| Dato extraído por IA sin frase literal se descarta | `extraccion/extractor.py` | `test_agentes_extraccion` |
| Nombres y documentos no salen a la nube | `agentes/privacidad.py` | `test_agentes_extraccion` |
| Presupuesto agotado: solo modelos locales | `agentes/enrutador.py` | `test_agentes_extraccion` |
| El verificador no es el mismo proveedor que redactó | `agentes/enrutador.py` | `test_agentes_extraccion` |
| Actuación del portal = propuesta; término definitivo solo con confirmación humana | `casos/servicio.py` | `test_casos_clientes`, `test_vigilancia_sistema` |
| Sin novedades en el portal, una sola consulta y cero tokens | `vigilancia/servicio.py` | `test_vigilancia_sistema` |
| Documento sin huecos, concordancia correcta, cifras = liquidación | `documentos/*` | `test_documentos_conocimiento` |
| Errores sembrados (letras, radicado, fecha imposible, género, artículo inexistente) se detectan | `verificador/servicio.py` | `test_documentos_conocimiento` |
| Bitácora inmodificable y encadenada | `plataforma/bd.py`, `bitacora.py` | `test_casos_clientes` |
| Interfaz: solo 127.0.0.1, cookie de sesión, CSRF, CSP | `web/seguridad.py` | `test_web` |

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

starlette, jinja2, python-multipart, uvicorn, python-docx. Opcional: pypdf. Todo lo demás es biblioteca
estándar (sqlite3, urllib, smtplib, zipfile, tkinter). Agregar un paquete exige una razón escrita aquí.

## 8. Límites conocidos y tareas

| # | Límite | Tarea | Responsable |
|---|---|---|---|
| L1 | El contrato del portal de la Rama Judicial no es público | Capturar respuestas reales con un radicado propio y fijarlas en `tests/bastium/datos/` (D1-2); leer sus términos de uso (S123-2) | Desarrollador 1 + abogado |
| L2 | Las plantillas base no están aprobadas por el despacho | Revisar texto, normas y estilo de cada una en Word; marcar `revisada_por_despacho` | Abogado |
| L3 | El catálogo de procesos no está revisado (`revisado_por_despacho: false`) | Confirmar competencias, normas y términos de los 23 procesos | Abogado |
| L4 | El gestor solo liquida interés civil y alimentos | Llevar usura, laboral, pensional y tributario por `motor.py` tras unificar parámetros (D2-1, D2-2) | Desarrollador 2 |
| L5 | Sin roles ni varios usuarios | Autenticación y roles (D1-7); el esquema ya tiene `usuarios.rol` | Desarrollador 1 |
| L6 | NotebookLM sin API para cuentas personales | Puente manual implementado; adaptador para NotebookLM Enterprise solo si se contrata | — |
| L7 | Cifrado en reposo | ADR de cifrado (D1-5): hoy, cifrado de disco del sistema operativo | Desarrollador 1 |
| L8 | No probado en Windows real | Probar `Bastium.bat`, la ventana de carga y rutas con tildes (D1-3) | Desarrollador 1 |
| L9 | Festivo de Chiquinquirá sin verificar | Al verificar la Ley 2578 de 2026, cambiar `verificado=True` en `nucleo/calendario.py` | Abogado |
