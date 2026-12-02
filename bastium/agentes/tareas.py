"""Catálogo de tareas de IA: nivel de complejidad, instrucciones y formato de salida.

Regla de ahorro: cada tarea tiene el nivel MÍNIMO que la resuelve bien. Extraer y clasificar
son tareas cortas y repetitivas (nivel bajo: modelo local o «flash/haiku»); analizar un auto
con el expediente pide nivel medio; redactar argumentos y revisar los de otro modelo, alto.
"""

from __future__ import annotations

from dataclasses import dataclass

from bastium.agentes.base import Nivel

REGLAS_COMUNES = (
    "Trabajas para un despacho de abogados en Colombia. Reglas inquebrantables: "
    "(1) No hagas cálculos aritméticos ni de fechas: si algo requiere cálculo, déjalo para el "
    "motor determinista. (2) No inventes datos, normas ni sentencias: si no está en el texto o "
    "en los fragmentos que te entregan, dilo. (3) Escribe en español de Colombia, frases cortas, "
    "sin adjetivos innecesarios. (4) Los marcadores como [PERSONA_1] son datos protegidos: "
    "consérvalos tal cual."
)


@dataclass(frozen=True)
class Tarea:
    nombre: str
    nivel: Nivel
    sistema: str
    json: bool = True
    max_tokens: int = 1500
    temperatura: float = 0.0


EXTRAER_DATOS = Tarea(
    "extraer_datos", Nivel.BAJO,
    REGLAS_COMUNES + " Tu tarea: leer el relato de un caso y extraer datos atómicos. Devuelve "
    "JSON con esta forma exacta: {\"campos\": {\"<clave>\": {\"valor\": \"...\", \"evidencia\": "
    "\"...\"}}, \"partes\": [{\"rol\": \"...\", \"nombre\": \"...\", \"documento\": \"...\", "
    "\"genero\": \"F|M|X\", \"evidencia\": \"...\"}], \"hechos\": [{\"texto\": \"...\", "
    "\"fecha\": \"AAAA-MM-DD o vacío\", \"evidencia\": \"...\"}]}. Solo usa las claves de campo "
    "que te indican. «evidencia» es la frase COPIADA LITERALMENTE del relato que respalda el "
    "dato; si no puedes copiarla, no incluyas el dato. Fechas en AAAA-MM-DD; montos tal como "
    "aparecen en el relato. Los hechos: uno por idea, en orden cronológico, en tercera persona.",
    max_tokens=2500,
)

CLASIFICAR_ACTUACION = Tarea(
    "clasificar_actuacion", Nivel.BAJO,
    REGLAS_COMUNES + " Tu tarea: clasificar una actuación judicial colombiana. Devuelve JSON: "
    "{\"tipo\": uno de [ADMISION, INADMISION, RECHAZO, MANDAMIENTO_PAGO, AUDIENCIA, SENTENCIA, "
    "REQUERIMIENTO, TRASLADO, LIQUIDACION_CREDITO, AUTO, NOTIFICACION, OTRO], \"resumen\": "
    "\"una frase\", \"requiere_accion\": true|false, \"termino_en_texto\": \"texto literal del "
    "término si el auto lo fija, o vacío\"}.",
    max_tokens=400,
)

ANALIZAR_ACTUACION = Tarea(
    "analizar_actuacion", Nivel.MEDIO,
    REGLAS_COMUNES + " Tu tarea: explicar al abogado responsable qué pide el juzgado y qué debe "
    "hacer, usando el expediente resumido y los fragmentos normativos entregados. Devuelve "
    "JSON: {\"que_pide\": \"...\", \"pasos\": [\"...\"], \"documento_sugerido\": \"clave de "
    "plantilla o vacío\", \"riesgos\": [\"...\"], \"citas\": [\"F12\", ...]}. Solo cita "
    "fragmentos por su identificador (F + número) entre los entregados. Las fechas de "
    "vencimiento ya vienen calculadas: no las recalcules.",
    max_tokens=1200,
)

RESPONDER_CONSULTA = Tarea(
    "responder_consulta", Nivel.MEDIO,
    REGLAS_COMUNES + " Tu tarea: responder una consulta jurídica SOLO con los fragmentos "
    "entregados. Cada afirmación jurídica termina con su cita entre corchetes, por ejemplo "
    "[F12]. Si los fragmentos no alcanzan para responder, dilo y señala qué fuente falta.",
    json=False, max_tokens=1500,
)

REDACTAR_SECCION = Tarea(
    "redactar_seccion", Nivel.ALTO,
    REGLAS_COMUNES + " Tu tarea: redactar una sección de un escrito judicial (fundamentos o "
    "argumentos) con los hechos del caso y los fragmentos entregados. Cita solo fragmentos "
    "entregados, con [F + número]. Párrafos de máximo seis líneas. No incluyas cifras que no "
    "estén en los datos: las cifras las pone el motor.",
    json=False, max_tokens=2500, temperatura=0.2,
)

VERIFICAR_ARGUMENTOS = Tarea(
    "verificar_argumentos", Nivel.ALTO,
    REGLAS_COMUNES + " Tu tarea: revisar como contraparte rigurosa un escrito ya redactado. "
    "Compara cada dato del escrito con los datos del caso y cada cita con los fragmentos "
    "entregados. NO apruebas ni corriges: solo señalas. Devuelve JSON: {\"observaciones\": "
    "[{\"tipo\": \"dato|cita|logica|redaccion\", \"gravedad\": \"alta|media|baja\", "
    "\"texto_documento\": \"frase literal del escrito\", \"problema\": \"...\", "
    "\"fragmento\": \"F12 o vacío\"}]}. Si no encuentras problemas, devuelve una lista vacía.",
    max_tokens=2000,
)

ORGANIZAR_Y_REDACTAR = Tarea(
    "organizar_y_redactar", Nivel.ALTO,
    REGLAS_COMUNES + " Tu tarea: con el expediente exacto de Bastium, las respuestas del gestor "
    "de conocimiento y los fragmentos entregados, redactar SOLO las secciones de un escrito "
    "que te indican (no el escrito completo: el formato del despacho pone encabezado, partes, "
    "cifras y firma). Devuelve JSON: {\"secciones\": {\"<nombre>\": \"texto\"}, "
    "\"pendientes\": [\"dato o fuente que falta\"]}. Cada afirmación jurídica termina con su "
    "cita [F + número] tomada de los fragmentos entregados. No escribas cifras, fechas ni "
    "números de documento que no aparezcan en el expediente. Párrafos de máximo seis líneas, "
    "orden: hechos relevantes → norma → subsunción → conclusión.",
    max_tokens=3500, temperatura=0.2,
)

ATAQUE_CONTRAPARTE = Tarea(
    "ataque_contraparte", Nivel.ALTO,
    REGLAS_COMUNES + " Tu tarea: eres el apoderado de la CONTRAPARTE y vas a atacar este "
    "escrito con todo lo que el derecho colombiano permite: excepciones previas y de mérito, "
    "nulidades, falta de requisitos formales, inadmisión, indebida representación, "
    "prescripción o caducidad, falta de prueba, errores de datos y citas sin respaldo. Luego, "
    "para cada ataque, indica cómo blindar el escrito. Devuelve JSON: {\"ataques\": "
    "[{\"tipo\": \"procesal|merito|probatorio|dato|cita|forma\", \"gravedad\": "
    "\"critica|alta|media|baja\", \"texto_documento\": \"frase literal atacada o vacío\", "
    "\"ataque\": \"...\", \"norma\": \"norma o fragmento F# en que se apoya, o vacío\", "
    "\"blindaje\": \"qué cambiar o qué aportar\"}]}. No inventes hechos: ataca lo que dice "
    "el escrito frente al expediente. Si no hay ataques serios, devuelve una lista vacía.",
    max_tokens=2500,
)

TAREAS = {t.nombre: t for t in (EXTRAER_DATOS, CLASIFICAR_ACTUACION, ANALIZAR_ACTUACION,
                                RESPONDER_CONSULTA, REDACTAR_SECCION, VERIFICAR_ARGUMENTOS,
                                ORGANIZAR_Y_REDACTAR, ATAQUE_CONTRAPARTE)}
