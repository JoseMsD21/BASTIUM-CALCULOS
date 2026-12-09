"""Respaldos cifrados: cifrado, restauración, segunda copia y prueba trimestral (despacho, P8)."""

import json
import zipfile
from pathlib import Path

import pytest

from app.gestor.nucleo.errores import DatoInvalido, NoEncontrado, ReglaIncumplida
from app.gestor.plataforma import respaldo as modulo
from app.gestor.plataforma.llaves import AlmacenEnMemoria, desde_clave_recuperacion, generar_llave
from app.gestor.plataforma.respaldo import (
    MAGIA,
    ServicioRespaldos,
    cifrar_archivo,
    descifrar_archivo,
    respaldar,
    restaurar,
    verificar_respaldo,
)

DEMANDA = "Señor Juez de Familia de Neiva"


def _alertas(ctx) -> list[dict]:
    filas = ctx.conexion.execute(
        "SELECT datos_json FROM bandeja_salida WHERE tipo = 'alerta' ORDER BY id"
    )
    return [json.loads(f[0]) for f in filas]


@pytest.fixture
def con_documento(ctx):
    carpeta = ctx.config.carpeta
    (carpeta / "casos" / "1").mkdir(parents=True, exist_ok=True)
    (carpeta / "casos" / "1" / "demanda.txt").write_text(DEMANDA, encoding="utf-8")
    return ctx


@pytest.fixture
def servicio(con_documento):
    return ServicioRespaldos(con_documento, AlmacenEnMemoria())


# ── Cifrado ─────────────────────────────────────────────────────────────────────────────────
def test_cifrar_y_descifrar_por_bloques(tmp_path, monkeypatch):
    monkeypatch.setattr(modulo, "BLOQUE", 7)  # obliga a varios bloques
    origen = tmp_path / "plano.bin"
    origen.write_bytes(bytes(range(256)) * 3)
    llave = generar_llave()
    cifrar_archivo(origen, tmp_path / "c", llave)
    cifrado = (tmp_path / "c").read_bytes()
    assert cifrado.startswith(MAGIA) and bytes(range(256)) not in cifrado
    descifrar_archivo(tmp_path / "c", tmp_path / "d", llave)
    assert (tmp_path / "d").read_bytes() == origen.read_bytes()


def test_otra_llave_o_un_byte_alterado_no_descifran_y_no_dejan_nada(tmp_path):
    origen = tmp_path / "plano.bin"
    origen.write_bytes(b"datos del cliente" * 100)
    llave = generar_llave()
    cifrar_archivo(origen, tmp_path / "c", llave)
    with pytest.raises(DatoInvalido, match="no es la de este despacho o el archivo fue alterado"):
        descifrar_archivo(tmp_path / "c", tmp_path / "d", generar_llave())
    assert not (tmp_path / "d").exists()
    datos = bytearray((tmp_path / "c").read_bytes())
    datos[len(MAGIA) + 20] ^= 0x01
    (tmp_path / "alterado").write_bytes(bytes(datos))
    with pytest.raises(DatoInvalido):
        descifrar_archivo(tmp_path / "alterado", tmp_path / "d", llave)
    assert not (tmp_path / "d").exists()


@pytest.mark.parametrize("contenido", [b"PK\x03\x04 un zip cualquiera" * 3, b"corto"])
def test_un_archivo_que_no_es_respaldo_se_rechaza(tmp_path, contenido):
    (tmp_path / "x").write_bytes(contenido)
    with pytest.raises(DatoInvalido, match="no es un respaldo cifrado"):
        descifrar_archivo(tmp_path / "x", tmp_path / "d", generar_llave())


def test_llave_de_largo_equivocado(tmp_path):
    (tmp_path / "x").write_bytes(b"x")
    with pytest.raises(DatoInvalido):
        cifrar_archivo(tmp_path / "x", tmp_path / "y", b"corta")


# ── Respaldo y restauración ──────────────────────────────────────────────────────────────────
def test_respaldo_cifrado_sin_rastros_en_claro(con_documento, tmp_path):
    ctx = con_documento
    llave = generar_llave()
    archivo = respaldar(ctx.conexion, ctx.config.carpeta, tmp_path / "usb", ctx.reloj, llave)
    assert archivo.name == "bastium-respaldo-20261130-090000.cifrado"
    contenido = archivo.read_bytes()
    assert not contenido.startswith(b"PK") and DEMANDA.encode() not in contenido
    assert list((tmp_path / "usb").iterdir()) == [archivo]  # ni .zip ni .parcial
    assert not list(ctx.config.carpeta.glob(".respaldo-*"))  # el temporal se borró
    assert verificar_respaldo(archivo, llave, tmp_path) == []


def test_restaurar_en_carpeta_nueva_con_la_base_y_los_documentos(con_documento, tmp_path):
    ctx = con_documento
    llave = generar_llave()
    archivo = respaldar(ctx.conexion, ctx.config.carpeta, tmp_path / "r", ctx.reloj, llave)
    r = restaurar(archivo, llave, tmp_path / "restaurado")
    assert (tmp_path / "restaurado" / "casos" / "1" / "demanda.txt").read_text(
        encoding="utf-8"
    ) == DEMANDA
    assert (tmp_path / "restaurado" / "bastium.toml").exists()
    assert r["archivos"] >= 3 and r["casos"] == 0 and r["clientes"] == 0
    assert not (tmp_path / "restaurado" / ".respaldo.zip").exists()
    with pytest.raises(ReglaIncumplida, match="carpeta nueva"):
        restaurar(archivo, llave, tmp_path / "restaurado")


def _respaldo_a_mano(tmp_path: Path, llave: bytes, archivos: dict[str, bytes], manifiesto: dict):
    plano = tmp_path / "a_mano.zip"
    with zipfile.ZipFile(plano, "w") as zf:
        for nombre, datos in archivos.items():
            zf.writestr(nombre, datos)
        zf.writestr("MANIFIESTO.json", json.dumps(manifiesto))
    cifrar_archivo(plano, tmp_path / "a_mano.cifrado", llave)
    return tmp_path / "a_mano.cifrado"


def test_restaurar_rechaza_huellas_alteradas_y_rutas_fuera_de_la_carpeta(tmp_path):
    import hashlib

    llave = generar_llave()
    alterado = _respaldo_a_mano(
        tmp_path, llave, {"casos/x.txt": b"otro"}, {"casos/x.txt": "0" * 64}
    )
    with pytest.raises(DatoInvalido, match="Huellas que no coinciden: casos/x.txt"):
        restaurar(alterado, llave, tmp_path / "uno")
    huella = hashlib.sha256(b"malo").hexdigest()
    escapando = _respaldo_a_mano(
        tmp_path, llave, {"../fuera.txt": b"malo"}, {"../fuera.txt": huella}
    )
    with pytest.raises(DatoInvalido, match="Ruta no permitida"):
        restaurar(escapando, llave, tmp_path / "dos")
    assert not (tmp_path / "fuera.txt").exists()


def test_restaurar_rechaza_una_base_danada(tmp_path):
    import hashlib

    llave = generar_llave()
    basura = b"esto no es una base sqlite" * 50
    archivo = _respaldo_a_mano(
        tmp_path,
        llave,
        {"bastium_gestor.db": basura},
        {"bastium_gestor.db": hashlib.sha256(basura).hexdigest()},
    )
    with pytest.raises(DatoInvalido, match="La base restaurada no se pudo abrir"):
        restaurar(archivo, llave, tmp_path / "tres")


# ── Servicio ─────────────────────────────────────────────────────────────────────────────────
def test_configurar_una_sola_vez_y_la_clave_abre_los_respaldos(servicio, tmp_path):
    assert not servicio.configurado()
    with pytest.raises(ReglaIncumplida, match="Configure primero"):
        servicio.respaldar_ahora()
    clave = servicio.configurar()
    assert servicio.configurado()
    with pytest.raises(ReglaIncumplida, match="ya tienen llave"):
        servicio.configurar()
    hecho = servicio.respaldar_ahora()
    # Con solo la clave impresa se restaura en «otro equipo».
    r = restaurar(hecho["ruta"], desde_clave_recuperacion(clave), tmp_path / "otro_equipo")
    assert r["archivos"] >= 3
    acciones = [
        f[0] for f in servicio.ctx.conexion.execute("SELECT accion FROM bitacora ORDER BY id")
    ]
    assert "RESPALDOS_CONFIGURADOS" in acciones and "RESPALDO" in acciones


def test_segunda_copia_identica_y_registro(servicio, tmp_path):
    servicio.ctx.config.datos["respaldos"] = {"segunda_carpeta": str(tmp_path / "usb")}
    servicio.configurar()
    hecho = servicio.respaldar_ahora()
    copia = tmp_path / "usb" / hecho["archivo"]
    assert copia.read_bytes() == hecho["ruta"].read_bytes()
    assert hecho["segunda_copia"] == str(copia) and hecho["error_segunda_copia"] is None
    assert servicio.ultimo()["huella"] == hecho["huella"]
    assert not list((tmp_path / "usb").glob("*.parcial"))


def test_segunda_copia_imposible_avisa_sin_perder_el_respaldo(servicio, tmp_path):
    ocupado = tmp_path / "no_es_carpeta"
    ocupado.write_text("soy un archivo", encoding="utf-8")
    servicio.ctx.config.datos["respaldos"] = {"segunda_carpeta": str(ocupado)}
    servicio.configurar()
    hecho = servicio.respaldar_ahora()
    assert hecho["ruta"].exists() and hecho["segunda_copia"] is None
    assert "No se pudo copiar el respaldo" in hecho["error_segunda_copia"]
    assert _alertas(servicio.ctx)[-1]["titulo"] == "Segunda copia del respaldo"


def test_segunda_copia_que_no_queda_igual_se_descarta(servicio, tmp_path, monkeypatch):
    servicio.ctx.config.datos["respaldos"] = {"segunda_carpeta": str(tmp_path / "usb")}
    servicio.configurar()
    original = modulo.huella_archivo
    monkeypatch.setattr(
        modulo, "huella_archivo", lambda r: "x" if r.name.endswith(".parcial") else original(r)
    )
    hecho = servicio.respaldar_ahora()
    assert hecho["segunda_copia"] is None and "no quedó igual" in hecho["error_segunda_copia"]
    assert not any((tmp_path / "usb").iterdir())


def test_conserva_solo_los_mas_recientes(servicio, tmp_path):
    servicio.ctx.config.datos["respaldos"] = {
        "segunda_carpeta": str(tmp_path / "usb"),
        "conservar": 2,
    }
    servicio.configurar()
    ajeno = servicio.carpeta / "notas del abogado.txt"
    ajeno.write_text("no tocar", encoding="utf-8")
    for _ in range(4):
        servicio.respaldar_ahora()
        servicio.ctx.reloj.avanzar(days=1)
    for carpeta in (servicio.carpeta, tmp_path / "usb"):
        nombres = sorted(p.name for p in carpeta.glob("*.cifrado"))
        assert nombres == [
            "bastium-respaldo-20261202-090000.cifrado",
            "bastium-respaldo-20261203-090000.cifrado",
        ]
    assert ajeno.exists()


def test_carpeta_de_respaldos_configurable(servicio, tmp_path):
    servicio.ctx.config.datos["respaldos"] = {"carpeta": str(tmp_path / "otra")}
    servicio.configurar()
    assert servicio.respaldar_ahora()["ruta"].parent == tmp_path / "otra"


def test_prueba_de_restauracion_documentada(servicio):
    servicio.configurar()
    with pytest.raises(NoEncontrado, match="no hay respaldos"):
        servicio.probar_restauracion()
    assert servicio.proxima_prueba() == servicio.ctx.reloj.hoy()
    servicio.respaldar_ahora()
    prueba = servicio.probar_restauracion()
    assert prueba["resultado"] == "correcta" and "base íntegra" in prueba["detalle"]
    registro = servicio.ctx.config.carpeta_registros / "pruebas_restauracion.md"
    texto = registro.read_text(encoding="utf-8")
    assert "| Fecha | Respaldo |" in texto and prueba["huella"] in texto
    assert str(servicio.proxima_prueba()) == "2027-02-28"  # 90 días
    assert not list(servicio.ctx.config.carpeta.glob(".prueba-*"))
    estado = servicio.estado()
    assert estado["configurado"] and not estado["prueba_vencida"]
    assert estado["ultima_prueba"]["huella"] == prueba["huella"]


def test_prueba_fallida_avisa_urgente(servicio):
    servicio.configurar()
    hecho = servicio.respaldar_ahora()
    datos = bytearray(hecho["ruta"].read_bytes())
    datos[len(MAGIA) + 30] ^= 0x01
    hecho["ruta"].write_bytes(bytes(datos))
    prueba = servicio.probar_restauracion()
    assert prueba["resultado"] == "fallida" and "alterado" in prueba["detalle"]
    alerta = _alertas(servicio.ctx)[-1]
    assert alerta["nivel"] == "urgente" and alerta["titulo"] == "Prueba de restauración fallida"
    assert servicio.ultima_prueba() is None  # solo cuenta la última correcta


def test_probar_un_respaldo_que_no_existe(servicio, tmp_path):
    servicio.configurar()
    with pytest.raises(NoEncontrado, match="No existe el respaldo"):
        servicio.probar_restauracion(tmp_path / "no.cifrado")


def test_tarea_diaria(servicio):
    ctx = servicio.ctx
    # Sin llave: un aviso por día, no uno por minuto.
    assert servicio.tarea_diaria() is None
    assert servicio.tarea_diaria() is None
    assert [a["titulo"] for a in _alertas(ctx)] == ["Respaldos sin configurar"]
    servicio.configurar()
    hecho = servicio.tarea_diaria()
    assert hecho is not None and servicio.toca_respaldo() is False
    # La prueba trimestral nunca se ha hecho: avisa junto con el respaldo.
    assert _alertas(ctx)[-1]["titulo"] == "Prueba de restauración pendiente"
    assert servicio.tarea_diaria() is None  # ya hay respaldo de hoy
    ctx.reloj.avanzar(hours=25)
    assert servicio.toca_respaldo() and servicio.tarea_diaria() is not None


def test_tarea_diaria_reintenta_cada_hora_si_falla(servicio, monkeypatch):
    servicio.configurar()
    llamadas = []

    def falla():
        llamadas.append(1)
        raise OSError("disco lleno")

    monkeypatch.setattr(servicio, "respaldar_ahora", falla)
    with pytest.raises(OSError):
        servicio.tarea_diaria()
    assert servicio.tarea_diaria() is None  # dentro de la hora: no reintenta
    servicio.ctx.reloj.avanzar(minutes=61)
    with pytest.raises(OSError):
        servicio.tarea_diaria()
    assert len(llamadas) == 2
