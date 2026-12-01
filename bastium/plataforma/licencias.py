"""Módulos de la suite y su activación por licencia.

Cada módulo se vende o alquila solo o en paquete. Las dependencias entre módulos son
explícitas: activar «documentos» sin «casos» es un error de configuración que se avisa al
arrancar, no un fallo a mitad de un escrito.
"""

from __future__ import annotations

from dataclasses import dataclass

from bastium.nucleo.errores import ModuloNoLicenciado


@dataclass(frozen=True)
class Modulo:
    clave: str
    nombre: str
    descripcion: str
    requiere: tuple[str, ...] = ()


MODULOS: dict[str, Modulo] = {
    m.clave: m
    for m in (
        Modulo("calculos", "Motor de cálculos",
               "Liquidaciones y plazos deterministas con huella de verificación."),
        Modulo("casos", "Gestor de casos",
               "Expedientes, relato a datos, faltantes, términos y etapas.", ("calculos",)),
        Modulo("clientes", "Gestor de clientes",
               "Contactos, compromisos y seguimiento semanal.", ("casos",)),
        Modulo("conocimiento", "Gestor de conocimiento",
               "Corpus jurídico local con citas y puente a NotebookLM."),
        Modulo("documentos", "Automatizador de documentos",
               "Escritos .docx por área y proceso desde plantillas.", ("casos",)),
        Modulo("verificador", "Verificador",
               "Cotejo de datos, cifras, fechas, concordancia y citas.", ("documentos",)),
        Modulo("vigilancia", "Vigilancia judicial",
               "Rama Judicial, enlace web, buzón judicial, carpeta e importación manual.",
               ("casos",)),
        Modulo("calidad", "Control de calidad",
               "Indicadores, Pareto de fallas, causa raíz y trazabilidad por cliente.",
               ("casos",)),
        Modulo("agentes", "Orquestador de IA",
               "Gemini, Claude, Qwen u Ollama según la complejidad, con presupuesto."),
    )
}


def validar(habilitados: frozenset[str]) -> list[str]:
    """Errores de configuración (módulo desconocido o dependencia faltante)."""
    errores = [f"Módulo desconocido: {m}" for m in sorted(habilitados - MODULOS.keys())]
    for clave in sorted(habilitados & MODULOS.keys()):
        for dep in MODULOS[clave].requiere:
            if dep not in habilitados:
                errores.append(f"«{MODULOS[clave].nombre}» requiere «{MODULOS[dep].nombre}».")
    return errores


def exigir(habilitados: frozenset[str], clave: str) -> None:
    if clave not in habilitados:
        nombre = MODULOS[clave].nombre if clave in MODULOS else clave
        raise ModuloNoLicenciado(f"El módulo «{nombre}» no está incluido en esta licencia.")
