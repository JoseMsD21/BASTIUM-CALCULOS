"""Reglas puras del caso: validación de datos por tipo de campo y detección de faltantes.

`faltantes()` es determinista (cero tokens): compara lo que el catálogo exige para el tipo de
proceso con lo que el caso ya tiene y devuelve las preguntas, en orden, que el sistema le hace
al abogado o al cliente para completar el expediente.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from app.gestor.casos.catalogo import Campo, Proceso
from app.gestor.nucleo.dinero import leer_monto
from app.gestor.nucleo.errores import DatoInvalido
from app.gestor.nucleo.fechas import mes_por_nombre
from app.gestor.nucleo.texto import FECHA_ISO, FECHA_NUMERICA, FECHA_TEXTO


class EstadoCaso(StrEnum):
    ABIERTO = "abierto"
    SUSPENDIDO = "suspendido"
    TERMINADO = "terminado"
    ARCHIVADO = "archivado"


TRANSICIONES: dict[EstadoCaso, frozenset[EstadoCaso]] = {
    EstadoCaso.ABIERTO: frozenset({EstadoCaso.SUSPENDIDO, EstadoCaso.TERMINADO}),
    EstadoCaso.SUSPENDIDO: frozenset({EstadoCaso.ABIERTO, EstadoCaso.TERMINADO}),
    EstadoCaso.TERMINADO: frozenset({EstadoCaso.ARCHIVADO, EstadoCaso.ABIERTO}),
    EstadoCaso.ARCHIVADO: frozenset(),
}

ROLES_CON_IDENTIFICACION = ("demandante", "demandado")
ROLES_MENORES = ("alimentario", "nna")


def puede_cambiar(actual: EstadoCaso, nuevo: EstadoCaso) -> bool:
    return nuevo in TRANSICIONES[actual]


def leer_fecha(texto: str) -> date:
    """Acepta `2026-11-30`, `30/11/2026` y `30 de noviembre de 2026`."""
    t = texto.strip()
    try:
        if m := FECHA_ISO.fullmatch(t):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := FECHA_NUMERICA.fullmatch(t):
            return date(int(m[3]), int(m[2]), int(m[1]))
        if m := FECHA_TEXTO.fullmatch(t):
            return date(int(m[3]), mes_por_nombre(m[2]), int(m[1]))
    except ValueError as exc:
        raise DatoInvalido(f"«{texto}» no es una fecha que exista en el calendario.") from exc
    raise DatoInvalido(f"«{texto}» no es una fecha. Use 30/11/2026 o 30 de noviembre de 2026.")


def normalizar_valor(campo: Campo, valor: object) -> str:
    """Valida y devuelve el valor en su forma interna canónica (texto)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise DatoInvalido(f"«{campo.etiqueta}» está vacío.")
    texto = str(valor).strip()
    if campo.tipo == "fecha":
        return (valor if isinstance(valor, date) else leer_fecha(texto)).isoformat()
    if campo.tipo in ("monto", "porcentaje"):
        numero = leer_monto(texto.replace("%", ""))
        if numero < 0:
            raise DatoInvalido(f"«{campo.etiqueta}» no puede ser negativo.")
        return format(numero, "f")
    if campo.tipo == "entero":
        if not texto.isdigit():
            raise DatoInvalido(f"«{campo.etiqueta}» debe ser un número entero.")
        if campo.clave == "dia_pago" and not 1 <= int(texto) <= 31:
            raise DatoInvalido("El día de pago debe estar entre 1 y 31.")
        return str(int(texto))
    if campo.tipo == "booleano":
        afirmativos = {"si", "sí", "true", "1", "verdadero", "x"}
        negativos = {"no", "false", "0", "falso"}
        if texto.lower() in afirmativos:
            return "si"
        if texto.lower() in negativos:
            return "no"
        raise DatoInvalido(f"«{campo.etiqueta}»: responda sí o no.")
    if campo.tipo == "opcion":
        for opcion in campo.opciones:
            if opcion.lower() == texto.lower():
                return opcion
        raise DatoInvalido(
            f"«{campo.etiqueta}»: elija una de estas opciones: {', '.join(campo.opciones)}."
        )
    return texto


@dataclass(frozen=True)
class Pregunta:
    clave: str
    etiqueta: str
    texto: str
    tipo: str
    origen: str  # "campo" | "parte"
    opciones: tuple[str, ...] = ()
    rol: str | None = None


@dataclass
class ParteResumen:
    rol: str
    nombre: str
    documento_numero: str | None = None
    fecha_nacimiento: str | None = None
    direccion: str | None = None


@dataclass
class EstadoCompletitud:
    preguntas: list[Pregunta] = field(default_factory=list)
    total_requeridos: int = 0

    @property
    def completo(self) -> bool:
        return not self.preguntas

    @property
    def porcentaje(self) -> int:
        if not self.total_requeridos:
            return 100
        hechos = self.total_requeridos - len(self.preguntas)
        return max(0, min(100, round(100 * hechos / self.total_requeridos)))


def faltantes(
    proceso: Proceso,
    datos: dict[str, str],
    partes: list[ParteResumen],
    campos_comunes: tuple[Campo, ...] = (),
) -> EstadoCompletitud:
    """Preguntas pendientes, primero las partes y luego los campos, en el orden del catálogo."""
    estado = EstadoCompletitud()
    for rol in proceso.partes:
        del_rol = [p for p in partes if p.rol == rol.rol]
        estado.total_requeridos += 1
        if not del_rol:
            estado.preguntas.append(
                Pregunta(
                    clave=f"parte:{rol.rol}",
                    etiqueta=rol.etiqueta,
                    origen="parte",
                    rol=rol.rol,
                    tipo="persona",
                    texto=f"¿Quién es {rol.etiqueta.lower()}? Nombre completo y documento.",
                )
            )
            continue
        for parte in del_rol:
            if rol.rol in ROLES_CON_IDENTIFICACION:
                estado.total_requeridos += 1
                if not parte.documento_numero:
                    estado.preguntas.append(
                        Pregunta(
                            clave=f"parte:{rol.rol}:documento",
                            etiqueta=f"Documento de {parte.nombre}",
                            origen="parte",
                            rol=rol.rol,
                            tipo="texto",
                            texto=f"¿Cuál es el número de documento de {parte.nombre}?",
                        )
                    )
            if rol.rol == "demandado":
                estado.total_requeridos += 1
                if not parte.direccion:
                    estado.preguntas.append(
                        Pregunta(
                            clave=f"parte:{rol.rol}:direccion",
                            etiqueta=f"Dirección de notificación de {parte.nombre}",
                            origen="parte",
                            rol=rol.rol,
                            tipo="texto",
                            texto=f"¿Dónde se puede notificar a {parte.nombre}? "
                            "(dirección física y correo electrónico, si se conoce)",
                        )
                    )
            if rol.rol in ROLES_MENORES:
                estado.total_requeridos += 1
                if not parte.fecha_nacimiento:
                    estado.preguntas.append(
                        Pregunta(
                            clave=f"parte:{rol.rol}:nacimiento",
                            etiqueta=f"Nacimiento de {parte.nombre}",
                            origen="parte",
                            rol=rol.rol,
                            tipo="fecha",
                            texto=f"¿Cuál es la fecha de nacimiento de {parte.nombre}? "
                            "(define hasta cuándo se deben alimentos)",
                        )
                    )
    for campo in (*campos_comunes, *proceso.campos):
        if not campo.requerido:
            continue
        estado.total_requeridos += 1
        if not datos.get(campo.clave):
            estado.preguntas.append(
                Pregunta(
                    clave=campo.clave,
                    etiqueta=campo.etiqueta,
                    texto=campo.pregunta,
                    tipo=campo.tipo,
                    origen="campo",
                    opciones=campo.opciones,
                )
            )
    return estado
