"""Tests de la tarea de recordatorio diario (app/tareas/recordatorio.py)."""
import logging
from datetime import date, datetime, time, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.models import Cita, EstadoCita, Rol, Usuario, Ubicacion
from app.security import hash_password
from app.tareas.recordatorio import PAUSA_ENTRE_MENSAJES_SEGUNDOS, enviar_recordatorio

_MADRID = ZoneInfo("Europe/Madrid")


@pytest.fixture(autouse=True)
def sleep_simulado(monkeypatch):
    """Ningún test espera de verdad la pausa entre mensajes; se puede consultar la llamada."""
    falso = MagicMock()
    monkeypatch.setattr("app.tareas.recordatorio.sleep", falso)
    return falso


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _crear_cliente(db, suffix="", telefono="600000099", nombre=None, instagram=None):
    u = Usuario(
        email=f"rec{suffix}@test.com",
        password_hash=hash_password("x"),
        telefono=telefono,
        nombre_completo=nombre or f"Cliente Rec {suffix}",
        rol=Rol.cliente,
        instagram=instagram,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _crear_cita(db, cliente_id, servicio_id, fecha, hora, estado=EstadoCita.activa, ubicacion=Ubicacion.alcala):
    c = Cita(
        cliente_id=cliente_id,
        servicio_id=servicio_id,
        fecha=fecha,
        hora_inicio=hora,
        hora_fin=(datetime.combine(date.min, hora) + timedelta(minutes=30)).time(),
        estado=estado,
        ubicacion=ubicacion,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_con_citas_activas_mensaje_correcto(db_session, servicio_corte):
    """2 citas activas mañana → mensaje contiene hora y nombre en orden."""
    manana = date.today() + timedelta(days=1)
    c1 = _crear_cliente(db_session, "1")
    c2 = _crear_cliente(db_session, "2")
    _crear_cita(db_session, c1.id, servicio_corte.id, manana, time(10, 0))
    _crear_cita(db_session, c2.id, servicio_corte.id, manana, time(11, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    mock_fn.assert_called_once()
    mensaje = mock_fn.call_args[0][0]
    assert "10:00" in mensaje
    assert c1.nombre_completo in mensaje
    assert "11:00" in mensaje
    assert c2.nombre_completo in mensaje
    assert mensaje.index("10:00") < mensaje.index("11:00")


def test_sin_citas_mensaje_indicarlo(db_session):
    """Sin citas → mensaje contiene 'no tienes citas' y la fecha DD/MM."""
    manana = date.today() + timedelta(days=1)

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    mock_fn.assert_called_once()
    mensaje = mock_fn.call_args[0][0]
    assert "no tienes citas" in mensaje.lower()
    assert manana.strftime("%d/%m") in mensaje


def test_citas_canceladas_no_aparecen(db_session, servicio_corte):
    """Cita cancelada mañana → el nombre del cliente NO aparece en el mensaje."""
    manana = date.today() + timedelta(days=1)
    cliente = _crear_cliente(db_session, "canc")
    _crear_cita(
        db_session, cliente.id, servicio_corte.id, manana, time(10, 0),
        estado=EstadoCita.cancelada,
    )

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    mensaje = mock_fn.call_args[0][0]
    assert cliente.nombre_completo not in mensaje


def test_calculo_manana_en_madrid(db_session):
    """'Mañana' se calcula en Europe/Madrid: 22:00 del 30/06 → mensaje contiene '01/07'."""
    with patch("app.tareas.recordatorio.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2026, 6, 30, 22, 0, tzinfo=_MADRID)
        with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
            enviar_recordatorio(db=db_session)

    assert mock_fn.call_count == 1
    assert "01/07" in mock_fn.call_args[0][0]


def test_exactamente_un_mensaje(db_session, servicio_corte):
    """Con 3 citas activas, se envía exactamente 1 mensaje (no uno por cita)."""
    manana = date.today() + timedelta(days=1)
    for i in range(3):
        c = _crear_cliente(db_session, str(i))
        _crear_cita(db_session, c.id, servicio_corte.id, manana, time(9 + i, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    assert mock_fn.call_count == 1


def test_devuelve_resultado_del_envio(db_session):
    """Devuelve lo que indique el envío a Telegram (True/False)."""
    manana = date.today() + timedelta(days=1)
    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True):
        assert enviar_recordatorio(db=db_session, _manana=manana) is True
    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=False):
        assert enviar_recordatorio(db=db_session, _manana=manana) is False


def test_script_cli_importable():
    """El envoltorio CLI sigue exponiendo la tarea."""
    import scripts.recordatorio_diario as cli
    assert cli.enviar_recordatorio is enviar_recordatorio
    assert callable(cli.main)


# ---------------------------------------------------------------------------
# Fase E — ciudad e Instagram en el resumen
# ---------------------------------------------------------------------------

def _reply_markup(llamada) -> dict | None:
    return llamada.kwargs.get("reply_markup")


def _botones(llamada) -> list[dict]:
    rm = _reply_markup(llamada)
    return [b for fila in rm["inline_keyboard"] for b in fila] if rm else []


def test_resumen_agrupado_por_ciudad_con_instagram_y_botones(db_session, servicio_corte):
    manana = date.today() + timedelta(days=1)
    con_ig = _crear_cliente(db_session, "ig", instagram="cliente.ig")
    sin_ig = _crear_cliente(db_session, "noig", telefono="958123456")
    _crear_cita(db_session, con_ig.id, servicio_corte.id, manana, time(10, 0), ubicacion=Ubicacion.granada)
    _crear_cita(db_session, sin_ig.id, servicio_corte.id, manana, time(11, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    assert mock_fn.call_args[0][0].split("\n") == [
        f"<b>Citas para mañana {manana.strftime('%d/%m')}</b> (2)",
        "",
        "📍 <b>Alcalá la Real</b> (1)",
        f"11:00 — {sin_ig.nombre_completo} · <i>sin WhatsApp (958123456)</i>",
        "",
        "📍 <b>Granada</b> (1)",
        f'10:00 — {con_ig.nombre_completo} · <a href="https://instagram.com/cliente.ig">@cliente.ig</a>',
    ]
    [boton] = _botones(mock_fn.call_args)  # solo la cita con móvil
    assert boton["text"] == "📲 10:00 Cliente"
    assert boton["url"].startswith("https://wa.me/34600000099?text=Hola%20Cliente%2C%20")


# ---------------------------------------------------------------------------
# Fase F — HTML, botones, división en varios mensajes y pausa entre ellos
# ---------------------------------------------------------------------------

def _dia_lleno(db, servicio_id, manana, n=30):
    """n citas mañana (desde las 08:00, cada 30 min), alternando ciudad. 30 citas no caben en un mensaje."""
    for i in range(n):
        c = _crear_cliente(db, f"lleno{i}", telefono=f"6{i:08d}", instagram=f"cliente.lleno.{i}")
        hora = time(8 + i // 2, 30 * (i % 2))
        _crear_cita(db, c.id, servicio_id, manana, hora,
                    ubicacion=Ubicacion.alcala if i % 2 else Ubicacion.granada)


def test_mensaje_en_html_con_botones_de_dos_en_dos(db_session, servicio_corte):
    manana = date.today() + timedelta(days=1)
    for i in range(3):
        c = _crear_cliente(db_session, f"b{i}", telefono=f"61234567{i}")
        _crear_cita(db_session, c.id, servicio_corte.id, manana, time(10 + i, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True) as mock_fn:
        assert enviar_recordatorio(db=db_session, _manana=manana) is True

    assert mock_fn.call_args.kwargs["parse_mode"] == "HTML"
    filas = _reply_markup(mock_fn.call_args)["inline_keyboard"]
    assert [[b["text"] for b in fila] for fila in filas] == [
        ["📲 10:00 Cliente", "📲 11:00 Cliente"],
        ["📲 12:00 Cliente"],
    ]


def test_sin_citas_no_lleva_botones(db_session):
    manana = date.today() + timedelta(days=1)
    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True) as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)
    assert mock_fn.call_args.kwargs == {"parse_mode": "HTML", "reply_markup": None}


def test_sin_ningun_movil_no_lleva_botones(db_session, servicio_corte):
    manana = date.today() + timedelta(days=1)
    c = _crear_cliente(db_session, "fijo", telefono="958123456")
    _crear_cita(db_session, c.id, servicio_corte.id, manana, time(10, 0))
    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True) as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)
    assert _reply_markup(mock_fn.call_args) is None
    assert "sin WhatsApp (958123456)" in mock_fn.call_args[0][0]


def test_dia_lleno_varios_mensajes_en_orden_y_con_pausa(db_session, servicio_corte, sleep_simulado):
    from app.notificaciones.telegram import (
        TELEGRAM_LIMITE_MENSAJE, TELEGRAM_LIMITE_TECLADO, longitud_boton, longitud_telegram,
    )

    manana = date.today() + timedelta(days=1)
    _dia_lleno(db_session, servicio_corte.id, manana)

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True) as mock_fn:
        assert enviar_recordatorio(db=db_session, _manana=manana) is True

    n = mock_fn.call_count
    assert n >= 2
    llamadas = mock_fn.call_args_list
    mensajes = [c.args[0] for c in llamadas]
    assert all(c.kwargs["parse_mode"] == "HTML" for c in llamadas)
    assert all(longitud_telegram(m) <= TELEGRAM_LIMITE_MENSAJE for m in mensajes)
    assert all(sum(longitud_boton(b) for b in _botones(c)) <= TELEGRAM_LIMITE_TECLADO for c in llamadas)
    assert mensajes[0].startswith(f"(1/{n}) <b>Citas para mañana ")
    assert all(m.startswith(f"({i}/{n})\n📍 ") for i, m in enumerate(mensajes[1:], start=2))

    # Las 30 citas, una vez cada una; cada botón, en el mensaje de su cita.
    horas_texto, horas_botones = [], []
    for llamada in llamadas:
        del_mensaje = [linea[:5] for linea in llamada.args[0].split("\n") if linea[:2].isdigit()]
        botones = [b["text"].split()[1] for b in _botones(llamada)]
        assert botones == sorted(del_mensaje)  # botones = sus citas, por hora
        horas_texto += del_mensaje
        horas_botones += botones
    todas = [f"{8 + i // 2:02d}:{30 * (i % 2):02d}" for i in range(30)]
    assert sorted(horas_texto) == todas and len(horas_texto) == 30
    assert sorted(horas_botones) == todas

    # Pausa de 1 s ENTRE mensajes: N-1 veces.
    assert sleep_simulado.call_count == n - 1
    sleep_simulado.assert_called_with(PAUSA_ENTRE_MENSAJES_SEGUNDOS)
    assert PAUSA_ENTRE_MENSAJES_SEGUNDOS == 1


@pytest.mark.parametrize("con_citas", [False, True])
def test_un_solo_mensaje_sin_pausa(db_session, servicio_corte, sleep_simulado, con_citas):
    manana = date.today() + timedelta(days=1)
    if con_citas:
        _crear_cita(db_session, _crear_cliente(db_session, "u").id, servicio_corte.id, manana, time(10, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero", return_value=True) as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    assert mock_fn.call_count == 1
    sleep_simulado.assert_not_called()


def test_si_falla_un_mensaje_se_envian_los_demas(db_session, servicio_corte, sleep_simulado, caplog):
    manana = date.today() + timedelta(days=1)
    _dia_lleno(db_session, servicio_corte.id, manana)

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        mock_fn.side_effect = lambda *a, **k: mock_fn.call_count != 1  # falla solo el primero
        with caplog.at_level(logging.WARNING, logger="app.tareas.recordatorio"):
            resultado = enviar_recordatorio(db=db_session, _manana=manana)

    n = mock_fn.call_count
    assert n >= 2                              # se intentaron todos, no solo el primero
    assert resultado is False                  # no se entregaron todos
    assert sleep_simulado.call_count == n - 1  # la pausa se mantiene aunque falle uno
    assert f"mensaje 1/{n} no entregado" in caplog.text


def test_resumen_muestra_nombre_tal_cual_y_saluda_capitalizado(db_session, servicio_corte):
    manana = date.today() + timedelta(days=1)
    c = _crear_cliente(db_session, "min", nombre="juan pérez", telefono="612345678")
    _crear_cita(db_session, c.id, servicio_corte.id, manana, time(10, 0))

    with patch("app.tareas.recordatorio.enviar_aviso_peluquero") as mock_fn:
        enviar_recordatorio(db=db_session, _manana=manana)

    assert "10:00 — juan pérez" in mock_fn.call_args[0][0].split("\n")
    [boton] = _botones(mock_fn.call_args)
    assert boton["text"] == "📲 10:00 Juan"
    assert "?text=Hola%20Juan%2C%20" in boton["url"]


def test_sin_telegram_configurado_no_llama_a_httpx(db_session, servicio_corte):
    """conftest deja TELEGRAM_* a None: no se hace ninguna petición, aunque haya varios mensajes."""
    manana = date.today() + timedelta(days=1)
    _dia_lleno(db_session, servicio_corte.id, manana)

    with patch("app.notificaciones.telegram.httpx.post") as mock_post:
        assert enviar_recordatorio(db=db_session, _manana=manana) is False
    mock_post.assert_not_called()


def test_envio_real_lleva_html_y_botones(db_session, servicio_corte, monkeypatch):
    """Con Telegram configurado, cada petición lleva parse_mode=HTML, sus botones y sin vista previa."""
    from app.config import settings

    monkeypatch.setattr(settings, "telegram_bot_token", "tok")
    monkeypatch.setattr(settings, "telegram_chat_id", "999")
    manana = date.today() + timedelta(days=1)
    _dia_lleno(db_session, servicio_corte.id, manana)

    with patch("app.notificaciones.telegram.httpx.post", return_value=httpx.Response(200)) as mock_post:
        assert enviar_recordatorio(db=db_session, _manana=manana) is True

    assert mock_post.call_count >= 2
    for llamada in mock_post.call_args_list:
        payload = llamada.kwargs["json"]
        assert payload["parse_mode"] == "HTML"
        assert payload["link_preview_options"] == {"is_disabled": True}
        filas = payload["reply_markup"]["inline_keyboard"]
        assert filas and all(1 <= len(fila) <= 2 for fila in filas)
        assert all(b["url"].startswith("https://wa.me/34") for fila in filas for b in fila)


def test_logs_sin_datos_personales_ni_enlaces(db_session, servicio_corte, monkeypatch, caplog):
    from app.config import settings

    monkeypatch.setattr(settings, "telegram_bot_token", "tok-secreto")
    monkeypatch.setattr(settings, "telegram_chat_id", "999")
    manana = date.today() + timedelta(days=1)
    c = _crear_cliente(db_session, "log", nombre="Rigoberta Menchú", telefono="611223344",
                       instagram="rigo.menchu")
    _crear_cita(db_session, c.id, servicio_corte.id, manana, time(10, 0))

    # Fallo de Telegram (400) para que se registren también los avisos de error.
    with (
        patch("app.notificaciones.telegram.httpx.post", return_value=httpx.Response(400)),
        caplog.at_level(logging.DEBUG, logger="app"),  # todos los loggers de la app
    ):
        enviar_recordatorio(db=db_session, _manana=manana)

    assert caplog.records  # algo se registró
    for prohibido in ("Rigoberta", "Menchú", "611223344", "34611223344", "rigo.menchu",
                      "wa.me", "instagram.com", "tok-secreto", "Hola"):
        assert prohibido not in caplog.text
