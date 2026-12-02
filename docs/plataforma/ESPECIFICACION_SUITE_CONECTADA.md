# Bastium · especificación de la suite conectada (revisión crítica de «Indicaciones para Bastium»)

Estado: 30/11/2026 (Sprint 133). Documento de referencia para auditoría: qué pedía el documento
«Indicaciones para Bastium» (generado con Gemini sobre el ZIP del 30/11/2026), qué se adoptó, qué se
corrigió y por qué, y qué faltaba. La implementación está en la rama `feat/plataforma-suite-gestor`.

## 1. Diagnóstico del documento recibido

| Aspecto | Evaluación |
|---|---|
| Método | El análisis corrió en Python 3.10 sin `pytest` ni `starlette`: no ejecutó una sola prueba del proyecto (que exige 3.13+). Sus afirmaciones sobre el código son de lectura, no verificadas. |
| Acierto principal | Identificó bien las brechas funcionales: formatos subidos sin código, anexos cronológicos, cálculo reactivo, cinco fuentes de vigilancia, conocimiento → redacción → contraparte → correo, trazabilidad y calidad. |
| Riesgo principal | Proponía dependencias o salidas que contradicen reglas del proyecto (PDF con ReportLab, QR «sin dependencias pesadas» sin decir cómo) y detalles que no resisten un caso real (umbrales, nombres de tabla, estados). |
| Faltantes | Concurrencia de eventos, idempotencia del cálculo, solo lectura verificable del buzón, ruido del HTML en la vigilancia web, privacidad del adjunto por SMTP, reglas para que la IA no baje el riesgo, aprendizaje desde la versión final firmada. |

## 2. Decisión por propuesta

| # | Propuesta del documento | Decisión | Fundamento |
|---|---|---|---|
| 1 | Migración 002 sin tocar la 001 | Adoptada | `plataforma/bd.py`; tablas con CHECK ampliado se reconstruyen con llaves foráneas en pausa y `foreign_key_check` vacío antes del COMMIT. |
| 2 | Tabla `trazabilidad_calidad` | Adoptada como `calidad_eventos` | Un solo registro para todos los módulos; `registrar_calidad` nunca guarda contenido de documentos (minimización, Ley 1581). |
| 3 | `RegistroPlantillas` con inspección de variables | Adoptada y endurecida | Inspección por árbol Jinja (no por expresiones regulares): variables de ciclo, asignaciones y métodos no se confunden con datos; con error de sintaxis se sigue revisando expresión por expresión. Versiones `<clave>-v<n>.docx` con huella; un cambio exige nueva aprobación. |
| 4 | `checklists.py` por regla legal | Adoptada | Nueve reglas (CGP 82/84/422, Ley 2213 arts. 5, 6 y 8, Decreto 2591, Ley 1755, Ley 1098 art. 24, radicado, liquidación, notificaciones). Bloqueante impide la versión final; el borrador forzado queda «bloqueado» con la lista. |
| 5 | Corregir `_fusionar_runs` | Adoptada | Solo se unen los runs que una etiqueta atraviesa; el resto conserva su formato (prueba con negrita, cursiva y subrayado). |
| 6 | PDF con LibreOffice **o ReportLab** | Solo LibreOffice | Un PDF re-maquetado por ReportLab no es el mismo documento que el .docx que se firma: dos fuentes de verdad. Sin LibreOffice el paquete lo informa. |
| 7 | QR en SVG con la huella | Rechazada | Sin biblioteca, un codificador QR propio es código criptográficamente irrelevante y propenso a errores; la huella legible en el MANIFIESTO cumple la misma función y se verifica con `sha256sum`. Sello de tiempo RFC 3161 queda como mejora si el despacho lo requiere. |
| 8 | Contexto enriquecido (anexos, términos, conocimiento, abonos, sello, alias) | Adoptada | `documentos/contexto.py` y `diccionario.py`, con guía .docx generada del catálogo. |
| 9 | Anexos con orden cronológico | Adoptada y endurecida | Idempotentes por huella; fecha sugerida marcada como tal; clase sugerida; un recibo propone el abono (no lo registra solo). |
| 10 | Cálculo automático al completar datos | Adoptada y endurecida | Idempotente por **huella de entrada** (datos + abonos + corte + módulo): ningún evento repetido crea filas. Regímenes que viven en el escritorio dejan la entrada preparada una sola vez; si faltan series oficiales para reajustes, se avisa: nunca se adivina un SMMLV. |
| 11 | Cinco fuentes de vigilancia | Adoptadas | Rama Judicial (instancia más reciente, orden por consecutivo, término del portal guardado como dato a contrastar), enlace web, buzón, carpeta, importación manual. |
| 12 | `ultimo_hash_html` | Corregida | El HTML cambia por contadores y publicidad: se compara la huella del **texto visible** y la lista de documentos; GET condicional primero (304 = cero descarga). En páginas de estados electrónicos un documento solo cuenta si menciona el radicado del caso (cuatro variantes de escritura). |
| 13 | Buzón de correo | Adoptada y especificada | IMAP TLS, `EXAMINE` (solo lectura) y `BODY.PEEK[]`: el correo no se marca ni se borra (probado). Estado por UID con UIDVALIDITY. Contraseña solo en variable de entorno. |
| 14 | Cortacircuitos | Adoptado | Tres fallos seguidos: pausa de 1, 2, 4… hasta 24 horas, aviso y evento de calidad; las demás fuentes siguen. |
| 15 | Preguntas jurídicas → NotebookLM | Adoptada | `flujo/preguntas.py`: batería por proceso, módulo de cálculo y tipo de escrito; exportación seudonimizada; importación por secciones `### [clave]` con cada cita contrastada; solo «respondida» o «verificada» llega al redactor. |
| 16 | Abogado del diablo | Adoptado y endurecido | Capa de reglas siempre (cero tokens) + IA de **otro proveedor**; un ataque que cita una frase inexistente se descarta; la IA nunca baja el riesgo calculado por las reglas. |
| 17 | Envío al correo del responsable | Adoptado y endurecido | Por defecto `.eml` local con `X-Unsent` (nada sale del equipo); SMTP solo si el despacho lo elige y con servidor propio, porque el .docx contiene datos personales. Destinatario: `usuarios.correo` del responsable, si no el del despacho. |
| 18 | Calificación ≤ 3 crea evento | Ajustada a ≤ 2 | En una escala de 1 a 5, el 3 es neutral: con ≤ 3 el tablero se llena de ruido y oculta los casos graves. Respuesta tardía configurable (48 h por defecto). |
| 19 | Cuatro indicadores de calidad | Adoptados | Salud documental, extracción, procesal (incluye días por etapa reconstruidos de la bitácora inmodificable) y clientes; Pareto acumulado; causa raíz y acción de mejora; informe .md y .csv. Promedios en Decimal. |
| 20 | Fuentes Ancizar Sans / Garamond locales | Adoptada | Ancizar Sans ya viaja con el escritorio (`app/assets/fonts`) y se sirve sin CDN; títulos en Garamond del sistema. |
| 21 | Cuatro pantallas nuevas | Adoptadas | `/plantillas`, anexos y línea de tiempo en el caso, `/documentos/{id}/blindaje`, `/calidad`; además usuarios en Ajustes y trazabilidad en la ficha del cliente. |
| 22 | `python -m bastium app <aplicativo>` | Adoptado | Abre un aplicativo con sus dependencias mínimas y respeta la licencia. |
| 23 | `plantillas importar <archivo> --clave --area` | Adaptado | `formatos <archivo|carpeta>` con metadatos en un `.json` al lado: una sola convención para la pantalla, la carpeta y la terminal. |

## 3. Lo que el documento no previó (incorporado)

1. **Entrega de eventos sin duplicados.** La interfaz y el vigilante usan conexiones distintas: cada
   evento se toma con un UPDATE atómico antes de procesarse; una toma abandonada se reintenta a los
   10 minutos.
2. **Cálculo antes de la siguiente pantalla.** Tras cada POST la interfaz entrega los eventos: el
   abogado ve la liquidación actualizada sin esperar al vigilante.
3. **Citas legibles.** El redactor cita `[F12]` para que Bastium compruebe la fuente; en el escrito
   queda «(Código Civil, art. 1617)».
4. **Aprendizaje desde la versión firmada.** La versión final se compara palabra por palabra con el
   borrador; las correcciones de cifras, fechas, citas, concordancia y nombres abren eventos de
   calidad por formato.
5. **Diagnóstico con un solo siguiente paso.** Prioridad: término en rojo → dato faltante → dato para
   liquidar → etapa sugerida por actuaciones confirmadas → formato faltante → requisito bloqueante →
   generar → revisar → vincular radicado.
6. **Extracción sin IA útil.** Reglas prudentes (una frase, una palabra clave, un solo valor) proponen
   montos, fechas y día de pago con su frase; los hechos salen en orden cronológico y sin los datos
   de contacto.
7. **Usuarios y responsables.** El documento suponía `usuarios.correo` pero no cómo se administra.

## 4. Orden de ejecución que se siguió

| Paso | Contenido | Pruebas |
|---|---|---|
| 1 | Migración 002 y tareas de IA nuevas | `test_casos_clientes` (migración idempotente) |
| 2 | Automatizador listo para formatos | `test_formatos` |
| 3 | Gestor de casos reactivo, anexos, abonos, diagnóstico, extracción sin IA | `test_gestor_reactivo`, `test_agentes_extraccion` |
| 4 | Vigilancia de cinco fuentes y cortacircuitos | `test_vigilancia_fuentes`, `test_vigilancia_sistema` |
| 5 | Preguntas → redacción → contraparte → evidencia → correo | `test_flujo_borrador` |
| 6 | Clientes, calidad, usuarios, CLI y pantallas | `test_calidad_usuarios`, `test_web_suite` |
| 7 | Verificación | `pytest tests/bastium` (152 en verde), `ruff check .`, arquitectura (cero float, capas, ≤ 99 columnas) |

## 5. Criterios de aceptación para el despacho

- Subir un formato con una variable mal escrita: el inspector la marca en rojo y no deja aprobarlo.
- Completar el último dato de un ejecutivo de alimentos: la liquidación aparece sola, una sola vez.
- Registrar un abono: el saldo baja sin volver a liquidar a mano.
- Pegar la tabla de la Consulta de Procesos: las actuaciones entran como propuestas, sin términos
  definitivos hasta confirmar la notificación.
- Producir un borrador sin poder ni título entre los anexos: la contraparte lo marca crítico y el
  correo al responsable dice cómo blindarlo.
- Un cliente califica 1/5: aparece en Calidad con su trazabilidad; cerrarlo exige causa raíz y acción.
