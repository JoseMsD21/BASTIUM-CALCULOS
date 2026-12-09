"""Respaldos cifrados de la base y de los documentos (Sprint 131, bloque P; despacho, P8).

Lo que pidió el despacho el 27/11/2026: copia cifrada diaria de la base y los documentos, con
huella SHA-256 del respaldo y una copia fuera del equipo principal, y prueba de restauración
trimestral documentada.

- El contenido es un .zip con la base (copia en caliente con la API de respaldo de SQLite),
  las carpetas de casos, corpus y plantillas, y un MANIFIESTO.json con la huella de cada archivo.
- Ese .zip se cifra con AES-GCM (256 bits) por bloques, así no tiene que caber en memoria. GCM
  además detecta cualquier alteración: un respaldo cambiado o con otra llave no se descifra.
- El .zip sin cifrar solo existe un momento, en una carpeta temporal DENTRO de la carpeta de
  datos (nunca en la memoria USB ni en la carpeta sincronizada), y se borra al terminar.
- La llave sale de `llaves.py` (DPAPI + clave de recuperación impresa).
- Restaurar nunca escribe sobre los datos en uso: exige una carpeta nueva.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado, ReglaIncumplida
from app.gestor.nucleo.huella import huella_archivo
from app.gestor.nucleo.reloj import Reloj
from app.gestor.plataforma.bd import transaccion
from app.gestor.plataforma.contexto import Contexto
from app.gestor.plataforma.llaves import (
    LARGO_LLAVE,
    AlmacenLlave,
    a_clave_recuperacion,
    generar_llave,
)

MAGIA = b"BASTIUM-RESPALDO-1"
LARGO_NONCE = 12
LARGO_TAG = 16
BLOQUE = 1 << 20
PREFIJO = "bastium-respaldo-"
EXTENSION = ".cifrado"
CARPETAS_RESPALDADAS = ("casos", "corpus", "plantillas")
BD_EN_RESPALDO = "bastium_gestor.db"
REGISTRO_PRUEBAS = "pruebas_restauracion.md"


# ── Cifrado por bloques ──────────────────────────────────────────────────────────────────────
def _validar_llave(llave: bytes) -> None:
    if len(llave) != LARGO_LLAVE:
        raise DatoInvalido("La llave de respaldos debe tener 32 bytes.")


def cifrar_archivo(origen: Path, destino: Path, llave: bytes) -> None:
    _validar_llave(llave)
    nonce = os.urandom(LARGO_NONCE)
    cifrador = Cipher(algorithms.AES(llave), modes.GCM(nonce)).encryptor()
    cifrador.authenticate_additional_data(MAGIA)
    with origen.open("rb") as entrada, destino.open("wb") as salida:
        salida.write(MAGIA + nonce)
        while bloque := entrada.read(BLOQUE):
            salida.write(cifrador.update(bloque))
        salida.write(cifrador.finalize() + cifrador.tag)


def descifrar_archivo(origen: Path, destino: Path, llave: bytes) -> None:
    """Descifra y comprueba la etiqueta GCM. Si falla, borra lo escrito y avisa."""
    _validar_llave(llave)
    tamano = origen.stat().st_size
    cabecera = len(MAGIA) + LARGO_NONCE
    if tamano < cabecera + LARGO_TAG:
        raise DatoInvalido("El archivo no es un respaldo cifrado de Bastium.")
    with origen.open("rb") as entrada:
        if entrada.read(len(MAGIA)) != MAGIA:
            raise DatoInvalido("El archivo no es un respaldo cifrado de Bastium.")
        nonce = entrada.read(LARGO_NONCE)
        entrada.seek(tamano - LARGO_TAG)
        tag = entrada.read(LARGO_TAG)
        entrada.seek(cabecera)
        descifrador = Cipher(algorithms.AES(llave), modes.GCM(nonce, tag)).decryptor()
        descifrador.authenticate_additional_data(MAGIA)
        pendiente = tamano - cabecera - LARGO_TAG
        try:
            with destino.open("wb") as salida:
                while pendiente > 0:
                    bloque = entrada.read(min(BLOQUE, pendiente))
                    pendiente -= len(bloque)
                    salida.write(descifrador.update(bloque))
                salida.write(descifrador.finalize())
        except InvalidTag as error:
            destino.unlink(missing_ok=True)
            raise DatoInvalido(
                "No se pudo descifrar el respaldo: la llave no es la de este despacho o el "
                "archivo fue alterado."
            ) from error


# ── Contenido del respaldo ───────────────────────────────────────────────────────────────────
def _armar_zip(conexion: sqlite3.Connection, carpeta_datos: Path, zip_destino: Path) -> None:
    copia_bd = zip_destino.with_name(BD_EN_RESPALDO)
    with closing(sqlite3.connect(copia_bd)) as copia:
        conexion.backup(copia)
    manifiesto: dict[str, str] = {}
    with zipfile.ZipFile(zip_destino, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(copia_bd, BD_EN_RESPALDO)
        manifiesto[BD_EN_RESPALDO] = huella_archivo(copia_bd)
        configuracion = carpeta_datos / "bastium.toml"
        if configuracion.exists():
            zf.write(configuracion, "bastium.toml")
            manifiesto["bastium.toml"] = huella_archivo(configuracion)
        for sub in CARPETAS_RESPALDADAS:
            base = carpeta_datos / sub
            if not base.exists():
                continue
            for ruta in sorted(p for p in base.rglob("*") if p.is_file()):
                nombre = f"{sub}/{ruta.relative_to(base).as_posix()}"
                zf.write(ruta, nombre)
                manifiesto[nombre] = huella_archivo(ruta)
        zf.writestr("MANIFIESTO.json", json.dumps(manifiesto, indent=2, ensure_ascii=False))
    copia_bd.unlink()


def _errores_manifiesto(zf: zipfile.ZipFile) -> list[str]:
    import hashlib

    manifiesto = json.loads(zf.read("MANIFIESTO.json"))
    return [
        nombre
        for nombre, esperada in manifiesto.items()
        if hashlib.sha256(zf.read(nombre)).hexdigest() != esperada
    ]


def respaldar(
    conexion: sqlite3.Connection, carpeta_datos: Path, destino: Path, reloj: Reloj, llave: bytes
) -> Path:
    """Escribe `bastium-respaldo-AAAAMMDD-HHMMSS.cifrado` en `destino` y lo devuelve."""
    destino.mkdir(parents=True, exist_ok=True)
    sello = reloj.ahora().strftime("%Y%m%d-%H%M%S")
    archivo = destino / f"{PREFIJO}{sello}{EXTENSION}"
    with tempfile.TemporaryDirectory(dir=carpeta_datos, prefix=".respaldo-") as tmp:
        plano = Path(tmp) / "respaldo.zip"
        _armar_zip(conexion, carpeta_datos, plano)
        parcial = archivo.with_name(archivo.name + ".parcial")
        cifrar_archivo(plano, parcial, llave)
        parcial.replace(archivo)
    return archivo


def verificar_respaldo(archivo: Path, llave: bytes, carpeta_temporal: Path) -> list[str]:
    """Archivos cuya huella no coincide con el manifiesto (vacía = íntegro)."""
    with tempfile.TemporaryDirectory(dir=carpeta_temporal, prefix=".verificar-") as tmp:
        plano = Path(tmp) / "respaldo.zip"
        descifrar_archivo(archivo, plano, llave)
        with zipfile.ZipFile(plano) as zf:
            return _errores_manifiesto(zf)


def restaurar(archivo: Path, llave: bytes, carpeta_nueva: Path) -> dict[str, Any]:
    """Descifra, comprueba huellas y la integridad de la base, y extrae en una carpeta NUEVA."""
    if carpeta_nueva.exists() and any(carpeta_nueva.iterdir()):
        raise ReglaIncumplida(
            "Restaure en una carpeta nueva o vacía: nunca sobre los datos en uso."
        )
    carpeta_nueva.mkdir(parents=True, exist_ok=True)
    raiz = carpeta_nueva.resolve()
    plano = carpeta_nueva / ".respaldo.zip"
    try:
        descifrar_archivo(archivo, plano, llave)
        with zipfile.ZipFile(plano) as zf:
            errores = _errores_manifiesto(zf)
            if errores:
                raise DatoInvalido(f"Huellas que no coinciden: {', '.join(errores)}.")
            nombres = [n for n in zf.namelist() if n != "MANIFIESTO.json"]
            for nombre in nombres:
                if not (raiz / nombre).resolve().is_relative_to(raiz):
                    raise DatoInvalido(f"Ruta no permitida dentro del respaldo: {nombre}")
            zf.extractall(carpeta_nueva, members=nombres)
    finally:
        plano.unlink(missing_ok=True)
    bd = carpeta_nueva / BD_EN_RESPALDO
    try:
        with closing(sqlite3.connect(bd)) as conexion:
            integridad = conexion.execute("PRAGMA integrity_check").fetchone()[0]
            casos = conexion.execute("SELECT COUNT(*) FROM casos").fetchone()[0]
            clientes = conexion.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]
    except sqlite3.DatabaseError as error:
        raise DatoInvalido(f"La base restaurada no se pudo abrir: {error}") from error
    if integridad != "ok":
        raise DatoInvalido(f"La base restaurada no pasó la revisión de integridad: {integridad}")
    return {
        "carpeta": carpeta_nueva,
        "archivos": len(nombres),
        "casos": casos,
        "clientes": clientes,
    }


# ── Servicio: llave, copia diaria, segunda copia, prueba trimestral ─────────────────────────
class ServicioRespaldos:
    def __init__(self, ctx: Contexto, almacen: AlmacenLlave) -> None:
        self.ctx = ctx
        self.almacen = almacen
        self._ultimo_intento: datetime | None = None
        self._aviso_sin_llave: date | None = None

    # Configuración ([respaldos] en bastium.toml; todo opcional)
    @property
    def carpeta(self) -> Path:
        valor = self.ctx.config.valor("respaldos", "carpeta", "")
        return Path(valor) if valor else self.ctx.config.carpeta_respaldos

    @property
    def segunda_carpeta(self) -> Path | None:
        valor = self.ctx.config.valor("respaldos", "segunda_carpeta", "")
        return Path(valor) if valor else None

    @property
    def conservar(self) -> int:
        return max(1, int(self.ctx.config.valor("respaldos", "conservar", 30)))

    @property
    def horas_entre_respaldos(self) -> int:
        return max(1, int(self.ctx.config.valor("respaldos", "horas_entre_respaldos", 24)))

    @property
    def dias_entre_pruebas(self) -> int:
        return max(1, int(self.ctx.config.valor("respaldos", "dias_entre_pruebas", 90)))

    # Llave
    def configurado(self) -> bool:
        return self.almacen.leer() is not None

    def configurar(self) -> str:
        """Crea la llave y devuelve la clave de recuperación (se muestra UNA sola vez)."""
        if self.configurado():
            raise ReglaIncumplida(
                "Los respaldos ya tienen llave. La clave de recuperación se mostró al "
                "configurarlos."
            )
        llave = generar_llave()
        self.almacen.guardar(llave)
        self.ctx.auditar("RESPALDOS_CONFIGURADOS", "respaldos", None)
        return a_clave_recuperacion(llave)

    def _llave(self) -> bytes:
        llave = self.almacen.leer()
        if llave is None:
            raise ReglaIncumplida(
                "Configure primero los respaldos cifrados (Ajustes → Respaldos, o "
                "`python -m app.gestor respaldos-configurar`)."
            )
        return llave

    # Respaldo
    def respaldar_ahora(self) -> dict[str, Any]:
        llave = self._llave()
        config = self.ctx.config
        archivo = respaldar(self.ctx.conexion, config.carpeta, self.carpeta, self.ctx.reloj, llave)
        huella = huella_archivo(archivo)
        segunda, error = self._segunda_copia(archivo, huella)
        fila = {
            "despacho_id": self.ctx.despacho_id,
            "creado_en": self.ctx.ahora_iso(),
            "archivo": archivo.name,
            "huella": huella,
            "bytes": archivo.stat().st_size,
            "segunda_copia": str(segunda) if segunda else None,
            "error_segunda_copia": error,
        }
        with transaccion(self.ctx.conexion):
            cursor = self.ctx.conexion.execute(
                f"INSERT INTO respaldos ({', '.join(fila)}) VALUES ({', '.join('?' * len(fila))})",
                tuple(fila.values()),
            )
            self.ctx.auditar(
                "RESPALDO",
                "respaldo",
                cursor.lastrowid,
                {"archivo": archivo.name, "huella": huella},
            )
            if error:
                self.ctx.publicar(
                    "alerta",
                    {
                        "nivel": "advertencia",
                        "titulo": "Segunda copia del respaldo",
                        "cuerpo": error,
                    },
                )
        self._podar(self.carpeta)
        if self.segunda_carpeta and segunda:
            self._podar(self.segunda_carpeta)
        return {**fila, "ruta": archivo}

    def _segunda_copia(self, archivo: Path, huella: str) -> tuple[Path | None, str | None]:
        destino = self.segunda_carpeta
        if destino is None:
            return None, None
        try:
            destino.mkdir(parents=True, exist_ok=True)
            copia = destino / archivo.name
            parcial = copia.with_name(copia.name + ".parcial")
            shutil.copyfile(archivo, parcial)
            if huella_archivo(parcial) != huella:
                parcial.unlink(missing_ok=True)
                return None, f"La copia en {destino} no quedó igual al original; se descartó."
            parcial.replace(copia)
            return copia, None
        except OSError as exc:
            return None, f"No se pudo copiar el respaldo a {destino}: {exc.strerror or exc}."

    def _podar(self, carpeta: Path) -> None:
        """Deja los `conservar` respaldos más recientes de esa carpeta (solo los de Bastium)."""
        respaldos = sorted(carpeta.glob(f"{PREFIJO}*{EXTENSION}"))
        for viejo in respaldos[: -self.conservar]:
            viejo.unlink(missing_ok=True)

    def ultimo(self) -> dict[str, Any] | None:
        fila = self.ctx.conexion.execute(
            "SELECT * FROM respaldos WHERE despacho_id = ? ORDER BY id DESC LIMIT 1",
            (self.ctx.despacho_id,),
        ).fetchone()
        return dict(fila) if fila else None

    def toca_respaldo(self) -> bool:
        ultimo = self.ultimo()
        if ultimo is None:
            return True
        desde = self.ctx.reloj.ahora() - datetime.fromisoformat(ultimo["creado_en"])
        return desde >= timedelta(hours=self.horas_entre_respaldos)

    # Prueba de restauración
    def probar_restauracion(self, archivo: Path | None = None) -> dict[str, Any]:
        llave = self._llave()
        if archivo is None:
            ultimo = self.ultimo()
            if ultimo is None:
                raise NoEncontrado("Todavía no hay respaldos para probar.")
            archivo = self.carpeta / ultimo["archivo"]
        if not archivo.exists():
            raise NoEncontrado(f"No existe el respaldo {archivo}.")
        huella = huella_archivo(archivo)
        with tempfile.TemporaryDirectory(dir=self.ctx.config.carpeta, prefix=".prueba-") as tmp:
            try:
                r = restaurar(archivo, llave, Path(tmp) / "restaurado")
                resultado = "correcta"
                detalle = (
                    f"{r['archivos']} archivos con huella correcta; base íntegra con "
                    f"{r['casos']} casos y {r['clientes']} clientes."
                )
            except DatoInvalido as exc:
                resultado, detalle = "fallida", exc.mensaje
        fila = {
            "despacho_id": self.ctx.despacho_id,
            "probado_en": self.ctx.ahora_iso(),
            "archivo": archivo.name,
            "huella": huella,
            "resultado": resultado,
            "detalle": detalle,
        }
        with transaccion(self.ctx.conexion):
            cursor = self.ctx.conexion.execute(
                f"INSERT INTO pruebas_restauracion ({', '.join(fila)}) "
                f"VALUES ({', '.join('?' * len(fila))})",
                tuple(fila.values()),
            )
            self.ctx.auditar(
                "PRUEBA_RESTAURACION", "respaldo", cursor.lastrowid, {"resultado": resultado}
            )
            if resultado == "fallida":
                self.ctx.publicar(
                    "alerta",
                    {
                        "nivel": "urgente",
                        "titulo": "Prueba de restauración fallida",
                        "cuerpo": detalle,
                    },
                )
        self._documentar_prueba(fila)
        return fila

    def _documentar_prueba(self, fila: dict[str, Any]) -> None:
        """Constancia legible de cada prueba (P8: «prueba de restauración documentada»)."""
        registro = self.ctx.config.carpeta_registros / REGISTRO_PRUEBAS
        if not registro.exists():
            registro.write_text(
                "# Pruebas de restauración de los respaldos del gestor\n\n"
                "| Fecha | Respaldo | Huella SHA-256 | Resultado | Detalle |\n"
                "|---|---|---|---|---|\n",
                encoding="utf-8",
            )
        with registro.open("a", encoding="utf-8") as f:
            f.write(
                f"| {fila['probado_en']} | {fila['archivo']} | `{fila['huella']}` | "
                f"{fila['resultado']} | {fila['detalle']} |\n"
            )

    def ultima_prueba(self) -> dict[str, Any] | None:
        fila = self.ctx.conexion.execute(
            "SELECT * FROM pruebas_restauracion WHERE despacho_id = ? AND resultado = 'correcta'"
            " ORDER BY id DESC LIMIT 1",
            (self.ctx.despacho_id,),
        ).fetchone()
        return dict(fila) if fila else None

    def proxima_prueba(self) -> date:
        ultima = self.ultima_prueba()
        if ultima is None:
            return self.ctx.reloj.hoy()
        hecha = datetime.fromisoformat(ultima["probado_en"]).date()
        return hecha + timedelta(days=self.dias_entre_pruebas)

    def estado(self) -> dict[str, Any]:
        return {
            "configurado": self.configurado(),
            "carpeta": self.carpeta,
            "segunda_carpeta": self.segunda_carpeta,
            "ultimo": self.ultimo(),
            "ultima_prueba": self.ultima_prueba(),
            "proxima_prueba": self.proxima_prueba(),
            "prueba_vencida": self.proxima_prueba() <= self.ctx.reloj.hoy(),
        }

    def tarea_diaria(self) -> dict[str, Any] | None:
        """Lo que corre la vigilancia de fondo: el respaldo si toca y el aviso de la prueba
        trimestral si venció. Sin llave, avisa una vez al día que falta configurarlos."""
        if not self.toca_respaldo():
            return None
        ahora = self.ctx.reloj.ahora()
        if not self.configurado():
            if self._aviso_sin_llave == ahora.date():
                return None
            self._aviso_sin_llave = ahora.date()
            self.ctx.publicar(
                "alerta",
                {
                    "nivel": "advertencia",
                    "titulo": "Respaldos sin configurar",
                    "cuerpo": "Los respaldos cifrados diarios no están activos: configúrelos en "
                    "Ajustes → Respaldos.",
                },
            )
            return None
        # Si el respaldo falla (disco lleno, carpeta sin permiso), reintenta cada hora, no cada
        # minuto; el error queda en los registros de la vigilancia.
        if self._ultimo_intento and ahora - self._ultimo_intento < timedelta(hours=1):
            return None
        self._ultimo_intento = ahora
        hecho = self.respaldar_ahora()
        if self.proxima_prueba() <= self.ctx.reloj.hoy():
            self.ctx.publicar(
                "alerta",
                {
                    "nivel": "advertencia",
                    "titulo": "Prueba de restauración pendiente",
                    "cuerpo": "Toca la prueba trimestral de restauración: Ajustes → Respaldos → "
                    "Probar restauración.",
                },
            )
        return hecho
