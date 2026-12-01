"""Tests del recordatorio por WhatsApp (app/notificaciones/whatsapp.py): funciones puras."""
from datetime import date, time
from urllib.parse import parse_qs, urlsplit

import pytest

from app.constants import DIRECCION_ALCALA
from app.models import Ubicacion
from app.notificaciones.whatsapp import (
    enlace_whatsapp,
    mensaje_recordatorio_whatsapp,
    telefono_whatsapp,
)

_FECHA = date(2026, 12, 15)
_HORA = time(10, 30)


# ── telefono_whatsapp ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("entrada, esperado", [
    # Móviles 6/7 de 9 dígitos (formato guardado por _validar_telefono)
    ("612345678", "34612345678"),
    ("712345678", "34712345678"),
    # Con prefijo internacional, espacios o guiones (cuentas antiguas / admins del seed)
    ("+34 612 345 678", "34612345678"),
    ("+34612345678", "34612345678"),
    ("0034612345678", "34612345678"),
    ("0034 712-345-678", "34712345678"),
    ("612-345-678", "34612345678"),
    ("(612) 34.56.78", "34612345678"),
    ("34612345678", "34612345678"),
    # Fijos 8xx / 9xx → sin WhatsApp
    ("958123456", None),
    ("812345678", None),
    ("34958123456", None),
    ("+34 858 12 34 56", None),
    # Longitud incorrecta / otros países
    ("61234567", None),
    ("6123456789", None),
    ("346123456789", None),
    ("447700900123", None),
    ("+44 7700 900123", None),
    # Valores de relleno, vacíos o nulos
    ("000000000", None),
    ("", None),
    ("   ", None),
    ("sin teléfono", None),
    (None, None),
])
def test_telefono_whatsapp(entrada, esperado):
    assert telefono_whatsapp(entrada) == esperado


# ── mensaje_recordatorio_whatsapp ─────────────────────────────────────────────

def test_mensaje_alcala_con_direccion():
    assert mensaje_recordatorio_whatsapp("Lucía Fernández Ruiz", _FECHA, _HORA, Ubicacion.alcala) == (
        "Hola Lucía, te recuerdo tu cita de mañana 15/12 a las 10:30 en Alcalá la Real "
        f"({DIRECCION_ALCALA}).\n"
        "Si no puedes venir, cancélala en rmolinastyle.com o avísame por aquí.\n"
        "RM Molina Style"
    )


def test_mensaje_granada_sin_direccion():
    mensaje = mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, Ubicacion.granada)
    assert mensaje == (
        "Hola Juan, te recuerdo tu cita de mañana 15/12 a las 10:30 en Granada.\n"
        "Si no puedes venir, cancélala en rmolinastyle.com o avísame por aquí.\n"
        "RM Molina Style"
    )
    assert DIRECCION_ALCALA not in mensaje


def test_mensaje_acepta_ubicacion_como_texto():
    assert (
        mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, "granada")
        == mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, Ubicacion.granada)
    )
    assert DIRECCION_ALCALA in mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, "alcala")


@pytest.mark.parametrize("nombre_completo, saludo", [
    ("José Luis García", "Hola José,"),          # nombre compuesto: solo la primera palabra
    ("José-Luis García", "Hola José-Luis,"),
    ("juan pérez", "Hola Juan,"),                 # todo en minúsculas → .title()
    ("josé-luis garcía", "Hola José-Luis,"),
    ("McDonald Ruiz", "Hola McDonald,"),          # mayúsculas internas: tal cual
    ("ANA López", "Hola ANA,"),                   # no está en minúsculas: tal cual
    ("o'neill Ruiz", "Hola O'Neill,"),
])
def test_mensaje_nombre_primera_palabra(nombre_completo, saludo):
    assert mensaje_recordatorio_whatsapp(nombre_completo, _FECHA, _HORA, "granada").startswith(saludo + " ")


def test_mensaje_fecha_y_hora_con_ceros():
    mensaje = mensaje_recordatorio_whatsapp("Juan Pérez", date(2026, 1, 5), time(9, 5), "granada")
    assert "de mañana 05/01 a las 09:05 en Granada." in mensaje


def test_mensaje_ciudad_sale_de_nombres_ubicacion(monkeypatch):
    """La ciudad no está escrita a mano: si cambia NOMBRES_UBICACION, cambia el mensaje."""
    from app.notificaciones import whatsapp

    monkeypatch.setitem(whatsapp.NOMBRES_UBICACION, "granada", "Ciudad X")
    monkeypatch.setitem(whatsapp.NOMBRES_UBICACION, "alcala", "Ciudad Y")
    assert "en Ciudad X." in mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, "granada")
    assert f"en Ciudad Y ({DIRECCION_ALCALA})." in mensaje_recordatorio_whatsapp(
        "Juan Pérez", _FECHA, _HORA, "alcala"
    )


def test_mensaje_sin_promociones_ni_datos_extra():
    """Solo el recordatorio: tres líneas y la firma."""
    lineas = mensaje_recordatorio_whatsapp("Juan Pérez", _FECHA, _HORA, "alcala").split("\n")
    assert len(lineas) == 3
    assert lineas[-1] == "RM Molina Style"


# ── enlace_whatsapp ───────────────────────────────────────────────────────────

def _texto_decodificado(enlace: str) -> str:
    return parse_qs(urlsplit(enlace).query, strict_parsing=True)["text"][0]


@pytest.mark.parametrize("ubicacion", ["alcala", "granada"])
def test_enlace_decodifica_al_mensaje_original(ubicacion):
    mensaje = mensaje_recordatorio_whatsapp("Lucía Fernández Ruiz", _FECHA, _HORA, ubicacion)
    enlace = enlace_whatsapp("34612345678", mensaje)

    assert enlace.startswith("https://wa.me/34612345678?text=")
    assert _texto_decodificado(enlace) == mensaje


def test_enlace_codificacion():
    mensaje = mensaje_recordatorio_whatsapp("Lucía Fernández Ruiz", _FECHA, _HORA, "alcala")
    query = enlace_whatsapp("34612345678", mensaje).split("?text=", 1)[1]

    assert "%0A" in query           # saltos de línea
    assert "%20" in query           # espacios (no '+', como haría quote_plus)
    assert "+" not in query
    assert " " not in query and "\n" not in query
    assert "N%C2%BA" in query       # "Nº" en UTF-8
    assert "%C3%AD" in query        # "í" en UTF-8
    assert "%2F" in query           # "/" de la fecha y de la dirección, codificada


def test_enlace_caracteres_especiales_ida_y_vuelta():
    mensaje = "Hola & adiós ?=#% +\n¿Qué tal? Nº 1 — «ok»"
    assert _texto_decodificado(enlace_whatsapp("34712345678", mensaje)) == mensaje
