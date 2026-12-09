"""Contexto de los documentos: datos del caso ya formateados, concordancias y cifras en letras.

Las concordancias de género salen de los datos de cada persona (F, M, X o persona jurídica),
nunca de una IA: «la señora … identificada», «el señor … identificado», «la sociedad …
identificada con NIT». Cada monto se entrega en número, en letras y en forma legal; cada
fecha, corta, larga y en letras.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from jinja2 import StrictUndefined

from app.core.letras import monto_en_letras
from app.gestor.casos.catalogo import Catalogo, Proceso
from app.gestor.nucleo.dinero import a_decimal, formatear_moneda, formatear_porcentaje
from app.gestor.nucleo.fechas import fecha_en_letras, fecha_larga


@dataclass(frozen=True)
class Monto:
    valor: Decimal

    @property
    def cifra(self) -> str:
        return formatear_moneda(self.valor)

    @property
    def letras(self) -> str:
        return monto_en_letras(self.valor, "escrito").split(" M/CTE")[0]

    @property
    def legal(self) -> str:
        return monto_en_letras(self.valor, "escrito")

    def __str__(self) -> str:
        return self.cifra


@dataclass(frozen=True)
class Fecha:
    valor: date

    @property
    def corta(self) -> str:
        return self.valor.strftime("%d/%m/%Y")

    @property
    def larga(self) -> str:
        return fecha_larga(self.valor)

    @property
    def letras(self) -> str:
        return fecha_en_letras(self.valor)

    def __str__(self) -> str:
        return self.larga


class Campos(dict[str, Any]):
    """Diccionario que, ante un dato faltante, falla con la etiqueta del campo."""

    def __init__(self, valores: dict[str, Any], etiquetas: dict[str, str]) -> None:
        super().__init__(valores)
        self._etiquetas = etiquetas

    def __getattr__(self, clave: str) -> Any:
        if clave.startswith("_"):
            raise AttributeError(clave)
        if clave in self:
            return self[clave]
        etiqueta = self._etiquetas.get(clave, clave)
        return StrictUndefined(hint=f"falta el dato «{etiqueta}» del caso")


def formatear_documento(tipo: str | None, numero: str | None) -> str:
    if not numero:
        return "documento por informar"
    digitos = numero.replace(".", "").replace(" ", "")
    base, _, dv = digitos.partition("-")
    if base.isdigit():
        base = f"{int(base):,}".replace(",", ".")
    nombre = {
        "CC": "cédula de ciudadanía",
        "CE": "cédula de extranjería",
        "TI": "tarjeta de identidad",
        "RC": "registro civil",
        "PA": "pasaporte",
        "NIT": "NIT",
        "PPT": "permiso por protección temporal",
    }.get(tipo or "CC", tipo)
    return f"{nombre} {base}" + (f"-{dv}" if dv else "")


def persona(datos: dict[str, Any] | None) -> dict[str, Any]:
    if not datos:
        return {
            "nombre": "",
            "documento": "documento por informar",
            "art": "",
            "tratamiento": "",
            "identificado": "identificado",
            "mayor": "",
            "direccion": None,
            "correo": None,
            "telefono": None,
            "genero": "X",
        }
    juridica = datos.get("tipo_persona") == "juridica"
    genero = datos.get("genero") or "X"
    if juridica:
        art, trat, ident, mayor = "la", "sociedad", "identificada", ""
    elif genero == "F":
        art, trat, ident, mayor = "la", "señora", "identificada", "mayor de edad, "
    elif genero == "M":
        art, trat, ident, mayor = "el", "señor", "identificado", "mayor de edad, "
    else:  # sin dato de género: «la persona … identificada» concuerda con «persona»
        art, trat, ident, mayor = "la", "persona", "identificada", "mayor de edad, "
    return {
        "nombre": datos.get("nombre", ""),
        "documento": formatear_documento(
            datos.get("documento_tipo"), datos.get("documento_numero")
        ),
        "art": art,
        "tratamiento": trat,
        "identificado": ident,
        "mayor": mayor,
        "direccion": datos.get("direccion"),
        "correo": datos.get("correo"),
        "telefono": datos.get("telefono"),
        "genero": genero,
        "fecha_nacimiento": datos.get("fecha_nacimiento"),
    }


def edad(nacimiento: date, a_la_fecha: date) -> int:
    return (
        a_la_fecha.year
        - nacimiento.year
        - ((a_la_fecha.month, a_la_fecha.day) < (nacimiento.month, nacimiento.day))
    )


def lista_natural(nombres: list[str]) -> str:
    if len(nombres) <= 1:
        return "".join(nombres)
    return ", ".join(nombres[:-1]) + " y " + nombres[-1]


def _liquidacion(liq: dict[str, Any] | None) -> dict[str, Any] | None:
    if not liq:
        return None
    r = liq["resultado"]
    filas = [
        {
            "fecha": date.fromisoformat(f["fecha"]).strftime("%d/%m/%Y"),
            "concepto": f["concepto"],
            "interes": formatear_moneda(a_decimal(f["interes_periodo"])),
            "abono": formatear_moneda(a_decimal(f["abono"])),
            "saldo": formatear_moneda(a_decimal(f["saldo_total"])),
        }
        for f in r["filas"]
    ]
    capitales = [f for f in r["filas"] if f["concepto"].startswith(("Cuota", "Capital"))]
    primera = capitales[0]["fecha"] if capitales else r["filas"][0]["fecha"]
    ultima = capitales[-1]["fecha"] if capitales else r["filas"][-1]["fecha"]
    return {
        "filas": filas,
        "capital": Monto(a_decimal(r["total_capital"])),
        "intereses": Monto(a_decimal(r["total_intereses"])),
        "abonos": Monto(a_decimal(r["total_abonos"])),
        "saldo": Monto(a_decimal(r["saldo_total"])),
        "corte": fecha_larga(date.fromisoformat(r["fecha_corte"])),
        "primera": fecha_larga(date.fromisoformat(primera)),
        "ultima": fecha_larga(date.fromisoformat(ultima)),
        "tasa": formatear_porcentaje(a_decimal(r["parametros"]["tasa_anual"])),
        "norma": r["parametros"]["norma"],
        "huella": liq["huella"],
    }


def construir_contexto(
    caso: dict[str, Any],
    catalogo: Catalogo,
    despacho: dict[str, Any],
    liquidacion: dict[str, Any] | None,
    hoy: date,
    extras: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """`caso` es el diccionario de `ServicioCasos.obtener`."""
    proceso: Proceso = caso["proceso"]
    datos_crudos: dict[str, str] = caso["caso"]["datos"]
    campos = (*catalogo.campos_comunes, *proceso.campos)
    etiquetas = {c.clave: c.etiqueta for c in campos}
    datos = {c.clave: datos_crudos.get(c.clave, "") for c in campos}
    montos = {
        c.clave: Monto(a_decimal(datos_crudos[c.clave]))
        for c in campos
        if c.tipo == "monto" and datos_crudos.get(c.clave)
    }
    fechas = {
        c.clave: Fecha(date.fromisoformat(datos_crudos[c.clave]))
        for c in campos
        if c.tipo == "fecha" and datos_crudos.get(c.clave)
    }
    partes = caso["partes"]
    por_rol = {p["rol"]: p for p in partes}
    menores = [p for p in partes if p["rol"] in ("alimentario", "nna")]
    alimentarios = []
    for p in menores:
        info = persona(p)
        if p.get("fecha_nacimiento"):
            nacimiento = date.fromisoformat(p["fecha_nacimiento"])
            info["nacimiento"] = fecha_larga(nacimiento)
            info["edad"] = edad(nacimiento, hoy)
        alimentarios.append(info)
    textos_menores = []
    for a in alimentarios:
        sufijo = f" ({a['edad']} años)" if "edad" in a else ""
        prefijo = {"F": "la niña ", "M": "el niño "}.get(a["genero"], "")
        if "edad" in a and a["edad"] >= 12:
            prefijo = {"F": "la adolescente ", "M": "el adolescente "}.get(a["genero"], "")
        textos_menores.append(f"{prefijo}{a['nombre']}{sufijo}")
    abogado = {
        "nombre": despacho.get("abogado") or "",
        "documento": despacho.get("abogado_documento") or "",
        "tarjeta": despacho.get("tarjeta_profesional") or "",
        "correo": despacho.get("correo") or "",
        "identificado": {"F": "identificada", "M": "identificado"}.get(
            despacho.get("abogado_genero", "M"), "identificado"
        ),
    }
    contexto = {
        "despacho": {
            "nombre": despacho.get("nombre", "Bastium"),
            "correo": despacho.get("correo", ""),
            "ciudad": despacho.get("ciudad", ""),
        },
        "abogado": abogado,
        "caso": {
            "codigo": caso["caso"]["codigo"],
            "radicado": caso["caso"].get("radicado") or "",
            "juzgado": caso["caso"].get("despacho_judicial") or datos.get("juzgado", ""),
            "ciudad_juzgado": datos.get("ciudad_juzgado") or despacho.get("ciudad", ""),
            "titulo": caso["caso"]["titulo"],
            "radicado_formateado": _radicado_formateado(caso["caso"].get("radicado") or ""),
            "etapa": _nombre_etapa(proceso, caso["caso"].get("etapa", "")),
            "rol_cliente": caso["caso"].get("rol_cliente", "demandante"),
        },
        "proceso": {
            "nombre": proceso.nombre,
            "via": proceso.via,
            "competencia": proceso.competencia,
            "area": proceso.area,
            "area_nombre": catalogo.areas.get(proceso.area, proceso.area),
        },
        "demandante": persona(por_rol.get("demandante")),
        "demandado": persona(por_rol.get("demandado")),
        "alimentarios": alimentarios,
        "alimentarios_texto": lista_natural(textos_menores) or "el beneficiario",
        "datos": Campos(datos, etiquetas),
        "m": Campos(montos, etiquetas),
        "f": Campos(fechas, etiquetas),
        "hechos": [h["texto"] for h in caso["hechos"]],
        "normas": list(proceso.normas_base),
        "liquidacion": _liquidacion(liquidacion),
        "fecha_documento": fecha_larga(hoy),
        "ciudad": despacho.get("ciudad", ""),
        "solicitud": "",
        "mensaje_estado": "",
        "anexos": _anexos(caso.get("anexos", [])),
        "abonos": [
            {
                "fecha": fecha_larga(date.fromisoformat(a["fecha"])),
                "monto": Monto(a_decimal(a["monto"])),
                "referencia": a["referencia"],
            }
            for a in caso.get("abonos", [])
        ],
        "total_abonos": Monto(
            sum((a_decimal(a["monto"]) for a in caso.get("abonos", [])), Decimal("0"))
        ),
        "terminos": [
            {
                "descripcion": t["descripcion"],
                "norma": t["norma"],
                "vence": fecha_larga(date.fromisoformat(t["vencimiento"])),
            }
            for t in caso.get("terminos", [])
            if t.get("estado") == "abierto"
        ],
        "conocimiento": [],
        "ia": Campos({}, {}),
        "sello": {
            "huella_liquidacion": liquidacion["huella"] if liquidacion else "",
            "version_motor": liquidacion.get("motor_version", "") if liquidacion else "",
        },
    }
    cliente_es_demandante = contexto["caso"]["rol_cliente"] == "demandante"
    contexto["cliente"] = contexto["demandante" if cliente_es_demandante else "demandado"]
    contexto["contraparte"] = contexto["demandado" if cliente_es_demandante else "demandante"]
    contexto.update(extras or {})
    return contexto


def _radicado_formateado(radicado: str) -> str:
    if len(radicado) != 23 or not radicado.isdigit():
        return radicado
    cortes = (5, 7, 9, 12, 16, 21)
    partes, inicio = [], 0
    for fin in (*cortes, 23):
        partes.append(radicado[inicio:fin])
        inicio = fin
    return "-".join(partes)


def _nombre_etapa(proceso: Proceso, clave: str) -> str:
    return next((e.nombre for e in proceso.etapas if e.clave == clave), clave)


def _anexos(anexos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "numero": a["orden"],
            "titulo": a["titulo"],
            "categoria": a["categoria"],
            "fecha": fecha_larga(date.fromisoformat(a["fecha_documento"]))
            if a.get("fecha_documento")
            else "sin fecha",
            "descripcion": a.get("descripcion", ""),
        }
        for a in sorted(anexos, key=lambda x: x["orden"])
    ]


def secciones_ia(textos: dict[str, str]) -> Campos:
    """Secciones redactadas por IA para `{{ ia.<nombre> }}` (falla si falta alguna)."""
    return Campos(dict(textos), {k: f"sección «{k}» redactada por la IA" for k in textos})
