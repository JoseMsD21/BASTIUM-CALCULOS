"""Anthropic Claude (API de Mensajes)."""

from __future__ import annotations

from bastium.agentes.base import ErrorProveedor, Respuesta, Solicitud
from bastium.agentes.http import Transporte, pedir_json, transporte_urllib

URL = "https://api.anthropic.com/v1/messages"
VERSION_API = "2023-06-01"


class ProveedorAnthropic:
    nombre = "anthropic"
    es_local = False

    def __init__(self, llave: str, transporte: Transporte = transporte_urllib) -> None:
        self._llave = llave
        self._transporte = transporte

    def generar(self, modelo: str, solicitud: Solicitud) -> Respuesta:
        usuario = solicitud.usuario
        if solicitud.json:
            usuario += "\n\nResponde únicamente con un objeto JSON válido, sin texto adicional."
        cuerpo = {
            "model": modelo,
            "max_tokens": solicitud.max_tokens,
            "temperature": solicitud.temperatura,
            "system": solicitud.sistema,
            "messages": [{"role": "user", "content": usuario}],
        }
        datos = pedir_json(URL, cuerpo, cabeceras={"x-api-key": self._llave,
                                                   "anthropic-version": VERSION_API},
                           transporte=self._transporte)
        try:
            texto = "".join(b["text"] for b in datos["content"] if b.get("type") == "text")
        except (KeyError, TypeError) as exc:
            raise ErrorProveedor("Claude no devolvió texto.") from exc
        uso = datos.get("usage", {})
        return Respuesta(texto=texto, proveedor=self.nombre, modelo=modelo,
                         tokens_entrada=int(uso.get("input_tokens", 0)),
                         tokens_salida=int(uso.get("output_tokens", 0)))
