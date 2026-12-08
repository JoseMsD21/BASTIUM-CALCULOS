"""Gestor de casos del despacho (ADR-009 y ADR-010): casos, clientes, conocimiento, documentos,
verificador y vigilancia, integrados por fases desde la suite que entregó el despacho.

Reglas que ninguna parte de este paquete puede romper (las hacen cumplir las pruebas de
`tests/gestor/test_arquitectura.py`):

1. La IA propone; nunca calcula ni decide. Todo cálculo pasa por el motor determinista de
   `app.engine`, con `decimal.Decimal`.
2. Cero `float` en dinero, tasas o plazos.
3. Los datos de los clientes viven en el equipo del despacho (carpeta de datos fuera del
   repositorio). Ningún dato sale hacia afuera (IA externa, correo, Telegram, buzón) hasta que
   estén el cifrado y los roles del Sprint 131, bloque P.
4. Una sola pieza por función: lo que ya existe en la aplicación (montos en letras, formato de
   cifras, calendario judicial) se usa desde `app.core` y `app.engine`, no se duplica aquí.
5. Cada módulo funciona solo o junto a los demás: se activa por licencia
   (`app.gestor.plataforma.licencias`).
"""

__version__ = "0.1.0"
