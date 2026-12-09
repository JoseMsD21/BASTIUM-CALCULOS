"""Contraseñas (huella scrypt) e ingreso de usuarios: bloqueo, temporales y bitácora."""

import pytest

from app.gestor.nucleo.errores import DatoInvalido, ReglaIncumplida
from app.gestor.plataforma import contrasenas
from app.gestor.plataforma.bitacora import verificar_cadena
from app.gestor.plataforma.usuarios import ServicioUsuarios

CLAVE = "caballo-correcto-bateria"


def _bitacora(ctx, accion):
    return [
        dict(f)
        for f in ctx.conexion.execute(
            "SELECT usuario_id, entidad_id FROM bitacora WHERE accion = ? ORDER BY id", (accion,)
        )
    ]


def test_huella_no_guarda_la_clave_y_cada_una_es_distinta():
    h1, h2 = contrasenas.huella(CLAVE), contrasenas.huella(CLAVE)
    assert CLAVE not in h1 and h1 != h2 and h1.startswith("scrypt$16384$8$1$")
    assert contrasenas.comprobar(CLAVE, h1) and contrasenas.comprobar(CLAVE, h2)
    assert not contrasenas.comprobar("otra-clave-larga", h1)
    for dañada in (None, "", "md5$x", "scrypt$1$2$3", "scrypt$a$b$c$d$e"):
        assert not contrasenas.comprobar(CLAVE, dañada)


@pytest.mark.parametrize(
    ("clave", "motivo"),
    [("corta", "al menos 10"), ("a" * 201, "no puede pasar"), ("abababababab", "repite")],
)
def test_reglas_minimas(clave, motivo):
    with pytest.raises(DatoInvalido, match=motivo):
        contrasenas.validar(clave)
    with pytest.raises(DatoInvalido, match="nombre"):
        contrasenas.validar("Laura Gomez Ruiz", "laura gomez ruiz")


def test_temporal_legible():
    clave = contrasenas.temporal()
    assert len(clave) == 14 and clave.count("-") == 2
    assert not set(clave) & set("0O1lI")


def test_sin_contrasenas_todo_sigue_como_antes(ctx):
    usuarios = ServicioUsuarios(ctx)
    assert not usuarios.acceso_activo()
    assert usuarios.pueden_ingresar() == []
    assert "clave_hash" not in usuarios.obtener(1) and not usuarios.obtener(1)["tiene_clave"]
    with pytest.raises(ReglaIncumplida, match="Primero el administrador"):
        usuarios.asignar_temporal(1)


def test_activar_acceso_temporal_y_cambio_propio(ctx):
    usuarios = ServicioUsuarios(ctx)
    laura = usuarios.crear("Laura Abogada", "abogado", "laura@despacho.co")
    usuarios.establecer_clave(1, CLAVE)
    assert usuarios.acceso_activo()
    assert [u["id"] for u in usuarios.pueden_ingresar()] == [1]

    temporal = usuarios.asignar_temporal(laura)
    assert usuarios.obtener(laura)["clave_temporal"] == 1
    assert usuarios.autenticar(laura, temporal)["clave_temporal"] == 1

    # Cada uno cambia solo su contraseña y debe dar la actual.
    with pytest.raises(ReglaIncumplida, match="propia"):
        usuarios.establecer_clave(laura, "otra-clave-segura")
    ctx.usuario_id = laura
    with pytest.raises(DatoInvalido, match="actual no es correcta"):
        usuarios.establecer_clave(laura, "otra-clave-segura", "equivocada")
    with pytest.raises(DatoInvalido, match="distinta"):
        usuarios.establecer_clave(laura, temporal, temporal)
    usuarios.establecer_clave(laura, "otra-clave-segura", temporal)
    assert usuarios.obtener(laura)["clave_temporal"] == 0
    assert usuarios.autenticar(laura, "otra-clave-segura")["nombre"] == "Laura Abogada"

    # Con el acceso activo, un abogado no gestiona usuarios.
    with pytest.raises(ReglaIncumplida, match="Solo un administrador"):
        usuarios.crear("Intruso")
    with pytest.raises(ReglaIncumplida, match="Solo un administrador"):
        usuarios.asignar_temporal(1)
    with pytest.raises(ReglaIncumplida, match="Solo un administrador"):
        usuarios.actualizar(laura, rol="administrador")

    acciones = [a for (a,) in ctx.conexion.execute("SELECT accion FROM bitacora ORDER BY id")]
    assert {"CLAVE_CREADA", "CLAVE_TEMPORAL", "CLAVE_CAMBIADA", "INGRESO"} <= set(acciones)
    assert _bitacora(ctx, "CLAVE_CAMBIADA") == [{"usuario_id": laura, "entidad_id": str(laura)}]
    assert verificar_cadena(ctx.conexion) is None


def test_errores_de_ingreso_no_revelan_la_causa_y_bloquean(ctx):
    usuarios = ServicioUsuarios(ctx)
    sin_clave = usuarios.crear("Sin Clave", "auxiliar")
    usuarios.establecer_clave(1, CLAVE)
    for usuario_id, clave in ((999, CLAVE), (sin_clave, CLAVE), (1, "equivocada-1")):
        with pytest.raises(DatoInvalido, match="Usuario o contraseña incorrectos"):
            usuarios.autenticar(usuario_id, clave)
    for _ in range(3):
        with pytest.raises(DatoInvalido):
            usuarios.autenticar(1, "equivocada-2")
    with pytest.raises(DatoInvalido):  # quinto fallo: bloquea
        usuarios.autenticar(1, "equivocada-3")
    with pytest.raises(ReglaIncumplida, match="09:15"):
        usuarios.autenticar(1, CLAVE)  # bloqueado aun con la clave correcta
    assert _bitacora(ctx, "INGRESO_BLOQUEADO") == [{"usuario_id": None, "entidad_id": "1"}]
    assert len(_bitacora(ctx, "INGRESO_FALLIDO")) == 4

    ctx.reloj.avanzar(minutes=16)
    assert usuarios.autenticar(1, CLAVE)["id"] == 1
    assert usuarios.obtener(1)["intentos_fallidos"] == 0
    assert usuarios.obtener(1)["ultimo_ingreso"].startswith("2026-11-30T09:16:00")


def test_temporal_quita_el_bloqueo_y_no_sirve_a_inactivos(ctx):
    usuarios = ServicioUsuarios(ctx)
    ana = usuarios.crear("Ana", "abogado")
    usuarios.establecer_clave(1, CLAVE)
    temporal = usuarios.asignar_temporal(ana)
    for _ in range(5):
        with pytest.raises(DatoInvalido):
            usuarios.autenticar(ana, "equivocada")
    with pytest.raises(ReglaIncumplida):
        usuarios.autenticar(ana, temporal)
    nueva = usuarios.asignar_temporal(ana)
    assert usuarios.autenticar(ana, nueva)["id"] == ana
    usuarios.actualizar(ana, activo=False)
    with pytest.raises(DatoInvalido, match="incorrectos"):
        usuarios.autenticar(ana, nueva)
    with pytest.raises(DatoInvalido, match="inactivo"):
        usuarios.asignar_temporal(ana)
    with pytest.raises(DatoInvalido, match="no puede cambiar de rol"):
        usuarios.actualizar(1, rol="abogado")
