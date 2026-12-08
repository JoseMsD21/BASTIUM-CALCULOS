"""Seudonimización antes de enviar texto a un modelo en la nube (Ley 1581 de 2012).

Reemplaza nombres conocidos de las partes, números de documento, teléfonos, correos y
radicados por marcadores estables (`[PERSONA_1]`, `[DOCUMENTO_1]`…). La respuesta del modelo
se restaura con el mismo mapa. Los modelos locales (Ollama) reciben el texto original.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_PATRONES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CORREO", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    (
        "RADICADO",
        re.compile(
            r"\b\d{5}[-\s.]?\d{2}[-\s.]?\d{2}[-\s.]?\d{3}[-\s.]?\d{4}[-\s.]?"
            r"\d{5}[-\s.]?\d{2}\b"
        ),
    ),
    ("TELEFONO", re.compile(r"(?<!\d)(?:\+?57\s?)?3\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)")),
)
# Documento solo con contexto («C.C.», «cédula», «NIT»…): una cifra sola puede ser un monto.
_DOCUMENTO = re.compile(
    r"(?P<pre>(?:C\.?\s?C\.?|c[ée]dula(?:\s+de\s+ciudadan[íi]a)?|NIT|T\.?\s?I\.?|"
    r"documento|pasaporte|identificad[oa]\s+con)[^0-9$]{0,25}?)"
    r"(?P<num>\d{1,3}(?:\.\d{3}){1,3}(?:-\d)?|\d{5,12}(?:-\d)?)",
    re.IGNORECASE,
)


@dataclass
class Seudonimizador:
    nombres: list[str] = field(default_factory=list)
    documentos: list[str] = field(default_factory=list)
    _mapa: dict[str, str] = field(default_factory=dict)
    _contadores: dict[str, int] = field(default_factory=dict)

    def _marcador(self, tipo: str, original: str) -> str:
        for marcador, valor in self._mapa.items():
            if valor == original:
                return marcador
        self._contadores[tipo] = self._contadores.get(tipo, 0) + 1
        marcador = f"[{tipo}_{self._contadores[tipo]}]"
        self._mapa[marcador] = original
        return marcador

    def ocultar(self, texto: str) -> str:
        resultado = texto
        # Nombres completos primero (más largos primero), luego cada palabra del nombre de
        # más de 3 letras para cubrir menciones parciales («la señora Gómez»).
        for nombre in sorted(
            {n.strip() for n in self.nombres if n.strip()}, key=len, reverse=True
        ):
            patron = re.compile(re.escape(nombre), re.IGNORECASE)
            resultado = patron.sub(lambda m: self._marcador("PERSONA", m.group(0)), resultado)
        for nombre in self.nombres:
            for palabra in nombre.split():
                if len(palabra) > 3 and palabra[0].isupper():
                    patron = re.compile(rf"\b{re.escape(palabra)}\b")
                    resultado = patron.sub(
                        lambda m: self._marcador("PERSONA", m.group(0)), resultado
                    )
        for documento in sorted({d for d in self.documentos if d}, key=len, reverse=True):
            resultado = resultado.replace(documento, self._marcador("DOCUMENTO", documento))
        resultado = _DOCUMENTO.sub(
            lambda m: m.group("pre") + self._marcador("DOCUMENTO", m.group("num")), resultado
        )
        for tipo, patron in _PATRONES:
            resultado = patron.sub(lambda m, t=tipo: self._marcador(t, m.group(0)), resultado)
        return resultado

    def restaurar(self, texto: str) -> str:
        for marcador in sorted(self._mapa, key=len, reverse=True):
            texto = texto.replace(marcador, self._mapa[marcador])
        return texto

    @property
    def mapa(self) -> dict[str, str]:
        return dict(self._mapa)
