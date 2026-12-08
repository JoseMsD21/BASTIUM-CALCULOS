"""Controles del verificador y su informe.

Niveles: `bloqueante` (el escrito no debe salir así), `advertencia` (revisar antes de firmar)
e `informativa`. Estado final: BLOQUEADO, CON_OBSERVACIONES o VERIFICADO.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from app.core.letras import monto_en_letras
from app.gestor.agentes.enrutador import Enrutador, SinIA
from app.gestor.agentes.tareas import VERIFICAR_ARGUMENTOS
from app.gestor.conocimiento import citas
from app.gestor.conocimiento.corpus import Corpus
from app.gestor.conocimiento.servicio import bloque_fragmentos
from app.gestor.extraccion import pre_extractor
from app.gestor.nucleo.dinero import leer_monto
from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.nucleo.huella import json_canonico
from app.gestor.nucleo.texto import fechas_en, normalizar

_MONTO_LEGAL = re.compile(r"([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ ]+?)\s+M/CTE\s+\((\$[\d.]+,\d{2})\)")
_CIFRA = re.compile(r"(?<![\w.])[−-]?\$\s?\d{1,3}(?:\.\d{3})*(?:,\d{2})?")
_FORMULAS_GENERO = re.compile(
    r"\b(?:el/la|la/el|señor\(a\)|identificado\(a\)|"
    r"demandante\(s\)|o/a|\(a\))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Hallazgo:
    nivel: str
    control: str
    mensaje: str
    fragmento: str = ""


@dataclass
class Informe:
    hallazgos: list[Hallazgo] = field(default_factory=list)
    modelo_revisor: str | None = None

    @property
    def estado(self) -> str:
        niveles = {h.nivel for h in self.hallazgos}
        if "bloqueante" in niveles:
            return "bloqueado"
        if "advertencia" in niveles:
            return "con_observaciones"
        return "verificado"

    def agregar(self, nivel: str, control: str, mensaje: str, fragmento: str = "") -> None:
        self.hallazgos.append(Hallazgo(nivel, control, mensaje, fragmento[:160]))

    def como_dict(self) -> dict[str, Any]:
        return {
            "estado": self.estado,
            "modelo_revisor": self.modelo_revisor,
            "hallazgos": [asdict(h) for h in self.hallazgos],
        }


def _contexto_texto(texto: str, inicio: int, fin: int, margen: int = 50) -> str:
    return texto[max(0, inicio - margen) : fin + margen].replace("\n", " ")


def _montos_permitidos(contexto: dict[str, Any]) -> set[Decimal]:
    permitidos: set[Decimal] = set()
    for monto in contexto.get("m", {}).values():
        permitidos.add(monto.valor)
    liq = contexto.get("liquidacion")
    if liq:
        for clave in ("capital", "intereses", "abonos", "saldo"):
            permitidos.add(liq[clave].valor)
        for fila in liq["filas"]:
            for clave in ("interes", "abono", "saldo"):
                permitidos.add(leer_monto(fila[clave]))
    permitidos.update(contexto.get("montos_adicionales", set()))
    return permitidos


def verificar_texto(
    texto: str,
    contexto: dict[str, Any],
    corpus: Corpus | None = None,
    hoy: date | None = None,
    fechas_permitidas: set[date] | None = None,
) -> Informe:
    informe = Informe()
    # 1. Restos de plantilla.
    for marca in ("{{", "}}", "{%", "%}"):
        if marca in texto:
            i = texto.index(marca)
            informe.agregar(
                "bloqueante",
                "plantilla",
                "Quedó una variable sin reemplazar.",
                _contexto_texto(texto, i, i + 2),
            )
    # 2. Fórmulas de género sin resolver.
    for m in _FORMULAS_GENERO.finditer(texto):
        informe.agregar(
            "advertencia",
            "concordancia",
            "Fórmula de género sin resolver.",
            _contexto_texto(texto, m.start(), m.end()),
        )
    # 3. Montos en letras contra su cifra.
    for m in _MONTO_LEGAL.finditer(texto):
        try:
            esperado = monto_en_letras(leer_monto(m.group(2)), "escrito")
        except DatoInvalido:
            continue
        letras = esperado.split(" M/CTE")[0]
        if not normalizar(m.group(1)).endswith(normalizar(letras)):
            informe.agregar(
                "bloqueante",
                "letras",
                f"La cifra {m.group(2)} no coincide con su valor en letras "
                f"(debe decir «{letras}»).",
                m.group(0),
            )
    # 4. Cifras con respaldo en el caso o en la liquidación.
    permitidos = _montos_permitidos(contexto)
    for m in _CIFRA.finditer(texto):
        try:
            valor = leer_monto(m.group(0).replace("−", "-"))
        except DatoInvalido:
            continue
        if abs(valor) not in permitidos:
            informe.agregar(
                "advertencia",
                "cifras",
                f"La cifra {m.group(0)} no está en los datos ni en la liquidación del caso.",
                _contexto_texto(texto, m.start(), m.end()),
            )
    # 5. Documentos de identidad y radicado.
    documentos_validos = {
        (str(p.get("documento") or "").split() or [""])[-1].replace(".", "")
        for p in (
            contexto.get("demandante", {}),
            contexto.get("demandado", {}),
            *contexto.get("alimentarios", []),
        )
    }
    documentos_validos.add(str(contexto.get("abogado", {}).get("documento", "")).replace(".", ""))
    radicado = str(contexto.get("caso", {}).get("radicado", ""))
    for h in pre_extractor.extraer(texto):
        if h.tipo == "documento" and h.valor.split("-")[0] not in {
            d.split("-")[0] for d in documentos_validos
        }:
            informe.agregar(
                "advertencia",
                "documentos",
                f"El documento {h.texto} no corresponde a ninguna parte del caso.",
                _contexto_texto(texto, h.inicio, h.fin),
            )
        if h.tipo == "radicado" and radicado and h.valor != radicado.replace("-", ""):
            informe.agregar(
                "bloqueante",
                "radicado",
                f"El radicado {h.texto} no es el del caso ({radicado}).",
                h.texto,
            )
    # 6. Fechas imposibles o futuras sin justificación.
    permitidas = fechas_permitidas or set()
    for valor, original, inicio, fin in fechas_en(texto):
        if valor is None:
            informe.agregar(
                "bloqueante",
                "fechas",
                f"«{original}» no existe en el calendario.",
                _contexto_texto(texto, inicio, fin),
            )
        elif hoy and valor > hoy and valor not in permitidas:
            informe.agregar(
                "advertencia",
                "fechas",
                f"La fecha {original} es posterior a la del documento.",
                _contexto_texto(texto, inicio, fin),
            )
    # 7. Concordancia de género de cada persona.
    personas = [
        contexto.get("demandante", {}),
        contexto.get("demandado", {}),
        *contexto.get("alimentarios", []),
    ]
    for p in personas:
        nombre, genero = p.get("nombre"), p.get("genero")
        if not nombre:
            continue
        if genero == "X" and p.get("tratamiento") == "persona":
            informe.agregar(
                "informativa",
                "concordancia",
                f"Sin dato de género para {nombre}: se usó «la persona».",
            )
        for m in re.finditer(re.escape(nombre), texto):
            antes = normalizar(texto[max(0, m.start() - 12) : m.start()])
            despues = normalizar(texto[m.end() : m.end() + 60])
            contrario = {"F": ("señor ", "identificado "), "M": ("señora ", "identificada ")}
            if genero in contrario:
                trat, ident = contrario[genero]
                if antes.endswith(trat.strip()) or f" {ident.strip()} con" in f" {despues}":
                    informe.agregar(
                        "bloqueante",
                        "concordancia",
                        f"La concordancia de género no corresponde a {nombre}.",
                        _contexto_texto(texto, m.start(), m.end()),
                    )
    # 8. Citas normativas y jurisprudenciales.
    if corpus is not None:
        for cita in citas.encontrar(texto):
            estado, _ = corpus.estado_cita(cita)
            if estado == "ARTICULO_INEXISTENTE":
                informe.agregar(
                    "bloqueante",
                    "citas",
                    f"«{cita.texto}»: la norma está en el corpus pero ese artículo no "
                    "existe en ella.",
                    cita.texto,
                )
            elif estado == "NO_ENCONTRADA":
                informe.agregar(
                    "advertencia",
                    "citas",
                    f"«{cita.texto}»: no se pudo comprobar en el corpus (cárguela "
                    "desde la fuente oficial).",
                    cita.texto,
                )
            elif estado == "EN_CORPUS":
                informe.agregar(
                    "informativa",
                    "citas",
                    f"«{cita.texto}»: está en el corpus, pero la fuente no ha sido "
                    "marcada como verificada.",
                    cita.texto,
                )
    return informe


def revisar_argumentos(
    informe: Informe,
    texto: str,
    contexto: dict[str, Any],
    corpus: Corpus,
    enrutador: Enrutador | None,
    *,
    redactor: str | None = None,
    caso_id: int | None = None,
) -> None:
    """Revisión jurídica por un segundo modelo, distinto del redactor. Solo agrega hallazgos
    cuyo texto citado exista literalmente en el escrito (descarta observaciones inventadas)."""
    if enrutador is None:
        return
    fragmentos = []
    for cita in citas.encontrar(texto):
        _, fragmento = corpus.estado_cita(cita)
        if fragmento:
            fragmentos.append(fragmento)
    datos = {k: contexto[k] for k in ("caso", "proceso", "hechos") if k in contexto}
    if contexto.get("liquidacion"):
        datos["saldo_liquidado"] = contexto["liquidacion"]["saldo"].cifra
    entrada = (
        f"DATOS DEL CASO:\n{json_canonico(datos)}\n\nFRAGMENTOS DE LAS FUENTES CITADAS:\n"
        f"{bloque_fragmentos(fragmentos) or 'Ninguna cita del escrito está en el corpus.'}"
        f"\n\nESCRITO:\n{texto[:24000]}"
    )
    nombres = tuple(
        p.get("nombre", "")
        for p in (contexto.get("demandante", {}), contexto.get("demandado", {}))
    )
    try:
        resultado, r = enrutador.ejecutar_json(
            VERIFICAR_ARGUMENTOS,
            entrada,
            _validar_revision,
            caso_id=caso_id,
            nombres=nombres,
            verificador=True,
            excluir_proveedor=redactor,
        )
    except SinIA as exc:
        informe.agregar("informativa", "revision_juridica", exc.mensaje)
        return
    informe.modelo_revisor = f"{r.proveedor}:{r.modelo}"
    texto_n = normalizar(texto)
    for obs in resultado["observaciones"]:
        citado = str(obs.get("texto_documento", ""))
        if citado and normalizar(citado) not in texto_n:
            continue
        nivel = "advertencia" if obs.get("gravedad") in ("alta", "media") else "informativa"
        informe.agregar(
            nivel, f"revision_{obs.get('tipo', 'logica')}", str(obs.get("problema", "")), citado
        )


def _validar_revision(datos: Any) -> dict[str, Any]:
    if not isinstance(datos, dict) or not isinstance(datos.get("observaciones"), list):
        raise ValueError('Se esperaba {"observaciones": [...]}.')
    return datos
