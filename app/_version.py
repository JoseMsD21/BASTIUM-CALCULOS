"""Version de la aplicacion BASTIUM (Sprint 28).

Unica fuente de verdad para el numero de version -- se importa desde main.py
y, a futuro, desde cualquier pantalla que necesite mostrarlo (ej. un dialogo
"Acerca de", fuera de alcance de este sprint). No se usa setuptools_scm ni
un sistema de versionado automatico basado en tags: el proyecto todavia no
tiene un pyproject.toml de paquete instalable (solo el de configuracion de
ruff), asi que la version se actualiza a mano en este archivo y se etiqueta
con un tag de git ("git tag vX.Y.Z") en el mismo commit que la cambia.

0.1.0 es la primera version etiquetada del proyecto (Sprint 28). 0.2.0 (2026-12-02) reune
los Sprints 29 a 131 parcial. 0.3.0 (2026-12-20) suma el gestor en demostracion y lo integrado
del 131. Cuando sube la version: ver CONTRIBUTING.md, "Versiones".
"""

__version__ = "0.3.0"
