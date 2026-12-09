"""Diccionario de variables que cualquier formato .docx del despacho puede usar.

Es la única convención entre quien diseña los formatos (en Word) y el sistema. El inspector
de plantillas valida contra este diccionario y la pantalla «Plantillas» lo muestra con
ejemplos para copiar. Los campos de cada tipo de proceso se agregan solos desde el catálogo:
`datos.<campo>` (texto tal cual), `m.<campo>` (montos) y `f.<campo>` (fechas).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.gestor.casos.catalogo import Catalogo
from app.gestor.documentos.ooxml import Documento, parrafo, tabla_estatica

_PERSONA = (
    ("nombre", "Nombre completo", "María Fernanda Gómez Ruiz"),
    ("documento", "Tipo y número de documento", "cédula de ciudadanía 52.123.456"),
    ("art", "Artículo concordado (la/el)", "la"),
    ("tratamiento", "Tratamiento (señora/señor/sociedad/persona)", "señora"),
    ("identificado", "Participio concordado", "identificada"),
    ("mayor", "«mayor de edad, » (vacío si es persona jurídica)", "mayor de edad, "),
    ("direccion", "Dirección de notificación", "Carrera 7 # 8-15, Neiva"),
    ("correo", "Correo electrónico", "maria@correo.co"),
    ("telefono", "Teléfono", "3001234567"),
)
_MONTO = (
    ("cifra", "$1.500.000,00"),
    ("letras", "UN MILLÓN QUINIENTOS MIL PESOS"),
    ("legal", "UN MILLÓN QUINIENTOS MIL PESOS M/CTE ($1.500.000,00)"),
)
_FECHA = (
    ("corta", "10/05/2024"),
    ("larga", "10 de mayo de 2024"),
    ("letras", "diez (10) de mayo de dos mil veinticuatro (2024)"),
)

ESTATICAS: dict[str, tuple[str, str]] = {
    "despacho.nombre": ("Nombre del despacho", "Bastium"),
    "despacho.ciudad": ("Ciudad del despacho", "Neiva"),
    "despacho.correo": ("Correo del despacho", "litigio@bastium.co"),
    "abogado.nombre": ("Apoderado", "Sebastián …"),
    "abogado.documento": ("Cédula del apoderado", "1.075.000.111"),
    "abogado.tarjeta": ("Tarjeta profesional", "123.456"),
    "abogado.correo": ("Correo inscrito en el Registro Nacional de Abogados", "…"),
    "abogado.identificado": ("identificado/identificada según el apoderado", "identificado"),
    "caso.codigo": ("Código interno del caso", "BAS-2026-0001"),
    "caso.radicado": ("Radicado de 23 dígitos (vacío si aún no hay)", "41001311000220250012300"),
    "caso.radicado_formateado": ("Radicado con guiones", "41001-31-10-002-2025-00123-00"),
    "caso.juzgado": ("Juzgado o autoridad", "Juzgado Segundo de Familia de Neiva"),
    "caso.ciudad_juzgado": ("Ciudad del juzgado", "Neiva"),
    "caso.titulo": ("Título corto del caso", "Alimentos para Sofía"),
    "caso.etapa": ("Etapa actual", "Preparación de la demanda"),
    "caso.rol_cliente": ("demandante o demandado", "demandante"),
    "proceso.nombre": ("Tipo de proceso", "Ejecutivo de alimentos"),
    "proceso.via": ("Vía procesal", "Proceso ejecutivo (CGP, arts. 422 y siguientes)"),
    "proceso.competencia": ("Competencia", "Juez de familia, única instancia (CGP, art. 21)"),
    "proceso.area": ("Código del área", "FAMILIA"),
    "proceso.area_nombre": ("Nombre del área", "Familia"),
    "alimentarios": ("Lista de niños, niñas o adolescentes (usar en {%p for a in …%})", "…"),
    "alimentarios_texto": ("Beneficiarios en prosa con edad", "la niña Sofía Pérez (11 años)"),
    "hechos": ("Lista de hechos (usar {%p for h in hechos %} y {{ loop.index }}. {{ h }})", "…"),
    "normas": ("Normas base del proceso (lista)", "Código Civil, art. 1617"),
    "anexos": ("Anexos en orden cronológico: a.numero, a.titulo, a.fecha, a.categoria", "…"),
    "abonos": ("Abonos registrados: ab.fecha, ab.monto.cifra/letras/legal, ab.referencia", "…"),
    "total_abonos": ("Suma de abonos (cifra/letras/legal)", "$100.000,00"),
    "terminos": ("Plazos abiertos: t.descripcion, t.vence, t.norma", "…"),
    "conocimiento": ("Respuestas verificadas: c.pregunta, c.respuesta, c.citas", "…"),
    "liquidacion": ("Liquidación (vacía si no hay; preguntar con {%p if liquidacion %})", "…"),
    "liquidacion.filas": (
        "Filas: fila.fecha, fila.concepto, fila.interes, fila.abono, "
        "fila.saldo (usar {%tr for fila in liquidacion.filas %})",
        "…",
    ),
    "liquidacion.capital": ("Capital (cifra/letras/legal)", "$1.800.000,00"),
    "liquidacion.intereses": ("Intereses (cifra/letras/legal)", "$31.845,21"),
    "liquidacion.abonos": ("Abonos imputados (cifra/letras/legal)", "$0,00"),
    "liquidacion.saldo": ("Saldo total (cifra/letras/legal)", "$1.831.845,21"),
    "liquidacion.corte": ("Fecha de corte", "30 de noviembre de 2026"),
    "liquidacion.primera": ("Primera partida", "5 de junio de 2026"),
    "liquidacion.ultima": ("Última partida", "5 de noviembre de 2026"),
    "liquidacion.tasa": ("Tasa anual", "6,00 %"),
    "liquidacion.norma": ("Norma de la tasa", "Código Civil, art. 1617"),
    "liquidacion.huella": ("Huella SHA-256 de la liquidación", "9f2c…"),
    "sello.huella_liquidacion": ("Huella de la liquidación (vacía si no hay)", "9f2c…"),
    "sello.version_motor": ("Versión del motor que calculó", "motor 3.2.0 · gestor 0.2.0"),
    "ia": ("Secciones redactadas por la IA: ia.fundamentos, ia.argumentos, ia.<nombre>", "…"),
    "fecha_documento": ("Fecha de hoy, larga", "30 de noviembre de 2026"),
    "ciudad": ("Ciudad del despacho", "Neiva"),
    "solicitud": ("Texto de la solicitud (memoriales)", "Se fije fecha para audiencia."),
    "mensaje_estado": ("Mensaje de estado para el cliente", "…"),
}
for _rol in ("demandante", "demandado", "cliente", "contraparte"):
    for _clave, _desc, _ej in _PERSONA:
        ESTATICAS[f"{_rol}.{_clave}"] = (f"{_rol.capitalize()}: {_desc.lower()}", _ej)
    ESTATICAS[_rol] = (f"{_rol.capitalize()} (persona)", "…")
for _raiz in ("despacho", "abogado", "caso", "proceso", "sello"):
    ESTATICAS.setdefault(_raiz, (_raiz.capitalize(), "…"))
for _total in (
    "liquidacion.capital",
    "liquidacion.intereses",
    "liquidacion.abonos",
    "liquidacion.saldo",
    "total_abonos",
):
    for _forma, _ej in _MONTO:
        ESTATICAS[f"{_total}.{_forma}"] = (f"{ESTATICAS[_total][0]} en {_forma}", _ej)
# Raíces que admiten cualquier atributo (listas, secciones de IA, diccionarios de campos).
RAICES_ABIERTAS = ("ia.", "datos.")


@dataclass(frozen=True)
class Variable:
    ruta: str
    descripcion: str
    ejemplo: str


def variables_validas(catalogo: Catalogo) -> dict[str, Variable]:
    """Todas las rutas admitidas, con descripción y ejemplo."""
    salida = {r: Variable(r, d, e) for r, (d, e) in ESTATICAS.items()}
    campos = {c.clave: c for p in catalogo.procesos.values() for c in p.campos}
    campos |= {c.clave: c for c in catalogo.campos_comunes}
    for clave, c in campos.items():
        salida[f"datos.{clave}"] = Variable(f"datos.{clave}", c.etiqueta, "…")
        if c.tipo == "monto":
            salida[f"m.{clave}"] = Variable(f"m.{clave}", c.etiqueta, "…")
            for forma, ej in _MONTO:
                salida[f"m.{clave}.{forma}"] = Variable(
                    f"m.{clave}.{forma}", f"{c.etiqueta} ({forma})", ej
                )
        if c.tipo == "fecha":
            salida[f"f.{clave}"] = Variable(f"f.{clave}", c.etiqueta, "…")
            for forma, ej in _FECHA:
                salida[f"f.{clave}.{forma}"] = Variable(
                    f"f.{clave}.{forma}", f"{c.etiqueta} ({forma})", ej
                )
    salida["datos"] = Variable("datos", "Datos del caso", "…")
    salida["m"] = Variable("m", "Montos del caso", "…")
    salida["f"] = Variable("f", "Fechas del caso", "…")
    return salida


def es_valida(ruta: str, validas: dict[str, Variable]) -> bool:
    return ruta in validas or ruta.startswith(RAICES_ABIERTAS)


def generar_guia(catalogo: Catalogo, destino: Path) -> Path:
    """Guía de variables en Word, para tenerla al lado mientras se diseña un formato."""
    validas = variables_validas(catalogo)
    d = Documento(pie="Bastium · diccionario de variables para formatos")
    d.agregar(
        parrafo("Diccionario de variables de Bastium", "Titulo"),
        parrafo(
            "Escriba la variable entre llaves dobles donde quiera el dato: "
            "{{ demandante.nombre }}. Para repetir párrafos use {%p for h in hechos %} … "
            "{%p endfor %} (cada etiqueta en su propio párrafo). Para repetir filas de una "
            "tabla, ponga {%tr for fila in liquidacion.filas %} en una fila, la fila modelo "
            "debajo y {%tr endfor %} en la siguiente. Para incluir algo solo si existe: "
            "{%p if liquidacion %} … {%p endif %}."
        ),
        parrafo(
            "Secciones redactadas por la IA: escriba {{ ia.fundamentos }} o "
            "{{ ia.<nombre> }}; Bastium las redacta con fuentes verificadas y el abogado las "
            "revisa. Todo lo demás lo llena Bastium sin IA."
        ),
        tabla_estatica(
            ["Variable", "Qué trae", "Ejemplo"],
            [
                [f"{{{{ {v.ruta} }}}}", v.descripcion, v.ejemplo]
                for v in sorted(validas.values(), key=lambda x: x.ruta)
            ],
            [3300, 3800, 2700],
        ),
    )
    return d.guardar(destino)
