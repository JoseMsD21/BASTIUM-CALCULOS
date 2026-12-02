"""Google Gemini (API REST `generateContent` de Google AI Studio)."""

from __future__ import annotations

import urllib.parse

from bastium.agentes.base import ErrorProveedor, Respuesta, Solicitud
from bastium.agentes.http import Transporte, pedir_json, transporte_urllib

URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class ProveedorGemini:
    nombre = "gemini"
    es_local = False

    def __init__(self, llave: str, transporte: Transporte = transporte_urllib) -> None:
        self._llave = llave
        self._transporte = transporte

    def generar(self, modelo: str, solicitud: Solicitud) -> Respuesta:
        configuracion: dict[str, object] = {
            "temperature": solicitud.temperatura,
            "maxOutputTokens": solicitud.max_tokens,
        }
        if solicitud.json:
            configuracion["responseMimeType"] = "application/json"
        cuerpo = {
            "systemInstruction": {"parts": [{"text": solicitud.sistema}]},
            "contents": [{"role": "user", "parts": [{"text": solicitud.usuario}]}],
            "generationConfig": configuracion,
        }
        url = f"{URL_BASE}/{urllib.parse.quote(modelo, safe='.-_')}:generateContent"
        datos = pedir_json(url, cuerpo, cabeceras={"x-goog-api-key": self._llave},
                           transporte=self._transporte)
        try:
            candidato = datos["candidates"][0]
            texto = "".join(p.get("text", "") for p in candidato["content"]["parts"])
        except (KeyError, IndexError, TypeError) as exc:
            motivo = datos.get("promptFeedback", {}).get("blockReason", "respuesta vacía")
            raise ErrorProveedor(f"Gemini no devolvió texto ({motivo}).") from exc
        uso = datos.get("usageMetadata", {})
        return Respuesta(texto=texto, proveedor=self.nombre, modelo=modelo,
                         tokens_entrada=int(uso.get("promptTokenCount", 0)),
                         tokens_salida=int(uso.get("candidatesTokenCount", 0)))
