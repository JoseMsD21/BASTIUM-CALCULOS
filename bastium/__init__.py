"""Bastium · suite de gestión jurídica local (gestor de casos, clientes, conocimiento,
documentos, verificador, vigilancia judicial y orquestador de IAs).

Reglas que ninguna parte de este paquete puede romper (las hacen cumplir las pruebas de
`tests/bastium/test_arquitectura.py`):

1. La IA propone; nunca calcula ni decide. Todo cálculo pasa por `bastium.motor`, que usa el
   motor determinista de `app.engine` con `decimal.Decimal`.
2. Cero `float` en dinero, tasas o plazos.
3. Los datos de los clientes viven en el equipo del despacho (carpeta de datos fuera del
   repositorio). Ningún dato personal sale a un servicio externo sin seudonimizar.
4. Cada módulo funciona solo o junto a los demás: se activa por licencia
   (`bastium.plataforma.licencias`).
"""

__version__ = "0.1.0"
