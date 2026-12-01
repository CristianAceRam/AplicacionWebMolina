"""
Tests del formato del resumen diario (HTML + botones de WhatsApp) y de su división
en varios mensajes (app/tareas/recordatorio.py y app/notificaciones/telegram.py):
funciones puras.
"""
from datetime import date, time
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import pytest

from app.constants import NOMBRES_UBICACION
from app.notificaciones.telegram import (
    TELEGRAM_LIMITE_MENSAJE,
    TELEGRAM_LIMITE_TECLADO,
    escapar_html,
    longitud_boton,
    longitud_telegram,
)
from app.notificaciones.whatsapp import mensaje_recordatorio_whatsapp
from app.tareas.recordatorio import (
    BOTONES_POR_FILA,
    EntradaResumen,
    MensajeResumen,
    boton_whatsapp,
    cabecera_ciudad,
    cabecera_resumen,
    dividir_resumen,
    linea_cita_html,
)

_FECHA = date(2026, 12, 15)
_CABECERA = cabecera_resumen(_FECHA, 0)


class _Analizador(HTMLParser):
    """Recoge las etiquetas, los href y el texto visible de un fragmento HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.etiquetas, self.hrefs, self.textos = [], [], []

    def handle_starttag(self, tag, attrs):
        self.etiquetas.append(tag)
        self.hrefs.extend(v for k, v in attrs if k == "href")

    def handle_data(self, data):
        self.textos.append(data)


def _analizar(fragmento: str) -> _Analizador:
    a = _Analizador()
    a.feed(fragmento)
    a.close()
    return a


def _texto_wa(boton: dict) -> str:
    return parse_qs(urlsplit(boton["url"]).query)["text"][0]


def _entrada(ubicacion="alcala", hora=time(10, 0), nombre="Lucía Fernández Ruiz",
             instagram="lucia.fdez", telefono="612345678") -> EntradaResumen:
    """Entrada construida con las funciones reales (línea y botón)."""
    return EntradaResumen(
        ubicacion=ubicacion,
        hora=hora,
        linea=linea_cita_html(hora=hora, nombre_completo=nombre, instagram=instagram, telefono=telefono),
        boton=boton_whatsapp(fecha=_FECHA, hora=hora, nombre_completo=nombre,
                             ubicacion=ubicacion, telefono=telefono),
    )


def _dia(n: int, sin_wa: tuple = ()) -> list[EntradaResumen]:
    """n citas desde las 08:00 cada 30 min, alternando ciudad; las de `sin_wa`, con fijo."""
    return [
        _entrada(
            ubicacion="granada" if i % 3 == 1 else "alcala",
            hora=time(8 + i // 2, 30 * (i % 2)),
            nombre=f"Cliente{i} Apellido Segundo",
            instagram=f"cliente.{i}",
            telefono="958123456" if i in sin_wa else f"6{i:08d}",
        )
        for i in range(n)
    ]


# ── escapar_html y medidas ────────────────────────────────────────────────────

def test_escapar_html_caracteres_especiales():
    assert escapar_html('A&B <i> "x" \'y\'') == "A&amp;B &lt;i&gt; &quot;x&quot; &#x27;y&#x27;"


def test_escapar_html_acepta_no_texto():
    assert escapar_html(42) == "42"


def test_longitud_en_unidades_utf16():
    assert longitud_telegram("abc") == 3
    assert longitud_telegram("ñÁº") == 3          # BMP: 1 unidad cada uno
    assert longitud_telegram("😀") == 2            # fuera del BMP: par sustituto
    assert longitud_telegram("📍 a") == 4


def test_longitud_boton_en_bytes_utf8():
    assert longitud_boton({"text": "📲 10:00 Ana", "url": "https://wa.me/34612345678?text=x"}) == (
        len("📲 10:00 Ana".encode()) + len("https://wa.me/34612345678?text=x")
    )


# ── Cabeceras ─────────────────────────────────────────────────────────────────

def test_cabecera_resumen():
    assert cabecera_resumen(date(2026, 1, 5), 20) == "<b>Citas para mañana 05/01</b> (20)"


def test_cabecera_ciudad():
    assert cabecera_ciudad("alcala", 13) == "📍 <b>Alcalá la Real</b> (13)"
    assert cabecera_ciudad("granada", 7, continuacion=True) == "📍 <b>Granada</b> (7, cont.)"


# ── linea_cita_html ───────────────────────────────────────────────────────────

def test_linea_formato_completo():
    linea = linea_cita_html(hora=time(10, 0), nombre_completo="Lucía Fernández Ruiz",
                            instagram="lucia.fdez", telefono="612345678")
    assert linea == (
        '10:00 — Lucía Fernández Ruiz · <a href="https://instagram.com/lucia.fdez">@lucia.fdez</a>'
    )
    assert "wa.me" not in linea  # el enlace de WhatsApp va en el botón, no en el texto


def test_linea_sin_whatsapp_muestra_telefono_en_cursiva():
    linea = linea_cita_html(hora=time(11, 0), nombre_completo="Carmen Ruiz",
                            instagram="carmen", telefono="958123456")
    assert linea.endswith(" · <i>sin WhatsApp (958123456)</i>")


@pytest.mark.parametrize("telefono", [None, ""])
def test_linea_sin_telefono(telefono):
    linea = linea_cita_html(hora=time(11, 0), nombre_completo="Carmen Ruiz", instagram=None, telefono=telefono)
    assert linea == "11:00 — Carmen Ruiz · <i>sin WhatsApp</i>"


def test_linea_sin_instagram():
    linea = linea_cita_html(hora=time(10, 0), nombre_completo="Ana López", instagram=None, telefono="612345678")
    assert linea == "10:00 — Ana López"


def test_linea_muestra_nombre_completo_tal_cual():
    linea = linea_cita_html(hora=time(10, 0), nombre_completo="juan pérez", instagram=None, telefono="612345678")
    assert linea == "10:00 — juan pérez"


def test_linea_escapa_datos_dinamicos():
    """Un nombre, Instagram o teléfono con &, <, >, " o ' no rompe el HTML (aunque hoy los validadores no los permitan)."""
    nombre = 'A&B <b>"x"</b> O\'Neill'
    instagram = 'ig"><script>&'
    telefono = '<958> & "123"'
    linea = linea_cita_html(hora=time(10, 0), nombre_completo=nombre, instagram=instagram, telefono=telefono)
    a = _analizar(linea)

    assert a.etiquetas == ["a", "i"]  # solo las etiquetas propias: ninguna inyectada
    assert a.hrefs == [f"https://instagram.com/{instagram}"]
    assert "".join(a.textos) == f"10:00 — {nombre} · @{instagram} · sin WhatsApp ({telefono})"
    for crudo in ("<b>", "<script>", '"><', "<958>"):
        assert crudo not in linea


# ── boton_whatsapp ────────────────────────────────────────────────────────────

def test_boton_etiqueta_y_mensaje():
    boton = boton_whatsapp(fecha=_FECHA, hora=time(10, 0), nombre_completo="Lucía Fernández Ruiz",
                           ubicacion="alcala", telefono="612345678")
    assert boton["text"] == "📲 10:00 Lucía"
    assert boton["url"].startswith("https://wa.me/34612345678?text=")
    assert _texto_wa(boton) == mensaje_recordatorio_whatsapp("Lucía Fernández Ruiz", _FECHA, time(10, 0), "alcala")


def test_boton_granada():
    boton = boton_whatsapp(fecha=_FECHA, hora=time(11, 30), nombre_completo="Juan Pérez",
                           ubicacion="granada", telefono="+34 712 345 678")
    assert boton["text"] == "📲 11:30 Juan"
    assert boton["url"].startswith("https://wa.me/34712345678?text=")
    assert "a las 11:30 en Granada." in _texto_wa(boton)


def test_boton_nombre_capitalizado_como_el_saludo():
    boton = boton_whatsapp(fecha=_FECHA, hora=time(9, 0), nombre_completo="josé-luis garcía",
                           ubicacion="alcala", telefono="612345678")
    assert boton["text"] == "📲 09:00 José-Luis"
    assert _texto_wa(boton).startswith("Hola José-Luis,")


@pytest.mark.parametrize("telefono", ["958123456", "000000000", "", None])
def test_sin_movil_no_hay_boton(telefono):
    assert boton_whatsapp(fecha=_FECHA, hora=time(9, 0), nombre_completo="Ana López",
                          ubicacion="alcala", telefono=telefono) is None


def test_boton_nombre_especial_url_intacta():
    """Con '&', '<' o '"' en el nombre, la URL sigue siendo válida y el mensaje llega entero."""
    nombre = 'A&B<x>"y" Pérez'
    boton = boton_whatsapp(fecha=_FECHA, hora=time(10, 0), nombre_completo=nombre,
                           ubicacion="alcala", telefono="612345678")
    assert _texto_wa(boton) == mensaje_recordatorio_whatsapp(nombre, _FECHA, time(10, 0), "alcala")
    query = boton["url"].split("?text=", 1)[1]
    assert not any(c in query for c in '&<>"# ')


# ── dividir_resumen: un mensaje ───────────────────────────────────────────────

def test_sin_entradas():
    assert dividir_resumen("Cabecera", []) == [MensajeResumen("Cabecera", [])]


def test_agrupa_por_ciudad_y_hora_y_botones_por_hora():
    """Entradas desordenadas → texto por ciudad (Alcalá, Granada) y hora; botones por hora, 2 por fila."""
    g1 = _entrada("granada", time(9, 30), "Juan Pérez", "jc", "712345678")
    a1 = _entrada("alcala", time(9, 0), "Lucía Ruiz", "lucia", "612345678")
    a2 = _entrada("alcala", time(11, 0), "Carmen Ruiz", "carmen", "958123456")  # sin WhatsApp
    g2 = _entrada("granada", time(12, 0), "Pablo Herrera", None, "611111111")
    a3 = _entrada("alcala", time(10, 0), "Ana López", "ana", "622222222")

    [mensaje] = dividir_resumen(cabecera_resumen(_FECHA, 5), [g1, a1, a2, g2, a3])

    assert mensaje.texto.split("\n") == [
        "<b>Citas para mañana 15/12</b> (5)",
        "",
        "📍 <b>Alcalá la Real</b> (3)",
        a1.linea, a3.linea, a2.linea,
        "",
        "📍 <b>Granada</b> (2)",
        g1.linea, g2.linea,
    ]
    assert [[b["text"] for b in fila] for fila in mensaje.teclado] == [
        ["📲 09:00 Lucía", "📲 09:30 Juan"],
        ["📲 10:00 Ana", "📲 12:00 Pablo"],
    ]


def test_ciudad_sin_citas_no_aparece():
    [mensaje] = dividir_resumen(_CABECERA, [_entrada("granada", time(9, 0))])
    assert "Granada" in mensaje.texto
    assert NOMBRES_UBICACION["alcala"] not in mensaje.texto


def test_numero_impar_de_botones_ultima_fila_con_uno():
    [mensaje] = dividir_resumen(_CABECERA, _dia(5))
    assert [len(fila) for fila in mensaje.teclado] == [2, 2, 1]


def test_sin_ningun_movil_no_hay_teclado():
    [mensaje] = dividir_resumen(_CABECERA, _dia(3, sin_wa=(0, 1, 2)))
    assert mensaje.teclado == []
    assert mensaje.texto.count("sin WhatsApp") == 3


def test_un_mensaje_no_se_numera():
    [mensaje] = dividir_resumen(_CABECERA, _dia(4))
    assert mensaje.texto.startswith(_CABECERA)


# ── dividir_resumen: varios mensajes ──────────────────────────────────────────

def _comprobar(mensajes, cabecera, entradas, limite_texto, limite_teclado):
    """Invariantes de la división."""
    total = len(mensajes)
    por_linea = {e.linea: e for e in entradas}
    orden_ciudad = {clave: i for i, clave in enumerate(NOMBRES_UBICACION)}
    esperado = sorted(entradas, key=lambda e: (orden_ciudad[e.ubicacion], e.hora))
    vistas, ciudades_vistas = [], set()

    for i, m in enumerate(mensajes, start=1):
        assert longitud_telegram(m.texto) <= limite_texto
        assert sum(longitud_boton(b) for fila in m.teclado for b in fila) <= limite_teclado
        assert all(1 <= len(fila) <= BOTONES_POR_FILA for fila in m.teclado)

        lineas = m.texto.split("\n")
        if total > 1:
            assert lineas[0].startswith(f"({i}/{total}) {cabecera}" if i == 1 else f"({i}/{total})")
            if i > 1:
                assert lineas[0] == f"({i}/{total})"
                assert cabecera not in m.texto
        else:
            assert lineas[0] == cabecera

        ciudad, del_mensaje = None, []
        for linea in lineas:
            if linea.startswith("📍"):
                ciudad = next(c for c in NOMBRES_UBICACION if NOMBRES_UBICACION[c] in linea)
                # Si la ciudad ya salió en un mensaje anterior, su cabecera lleva "cont."
                assert ("cont.)" in linea) == (ciudad in ciudades_vistas)
            elif linea in por_linea:
                entrada = por_linea[linea]
                assert entrada.ubicacion == ciudad  # cada cita bajo la cabecera de su ciudad
                del_mensaje.append(entrada)
        ciudades_vistas |= {e.ubicacion for e in del_mensaje}
        vistas += del_mensaje

        # Botones del mensaje = los de SUS citas, por hora.
        botones = [b for fila in m.teclado for b in fila]
        assert botones == [e.boton for e in sorted(del_mensaje, key=lambda e: e.hora) if e.boton]

    assert vistas == esperado  # todas las citas, una vez cada una, en orden


def test_division_por_texto():
    entradas = _dia(12)
    mensajes = dividir_resumen(_CABECERA, entradas, limite_texto=400, limite_teclado=10**6)
    assert len(mensajes) > 2
    _comprobar(mensajes, _CABECERA, entradas, 400, 10**6)


def test_division_por_botones():
    entradas = _dia(12)
    limite_teclado = 3 * max(longitud_boton(e.boton) for e in entradas)  # 3 botones por mensaje
    mensajes = dividir_resumen(_CABECERA, entradas, limite_texto=10**6, limite_teclado=limite_teclado)
    assert len(mensajes) == 4
    _comprobar(mensajes, _CABECERA, entradas, 10**6, limite_teclado)


def test_justo_en_el_limite_un_mensaje_y_uno_menos_dos():
    entradas = _dia(4)
    [unico] = dividir_resumen(_CABECERA, entradas, limite_teclado=10**6)
    limite = longitud_telegram(unico.texto)
    assert len(dividir_resumen(_CABECERA, entradas, limite_texto=limite)) == 1
    mensajes = dividir_resumen(_CABECERA, entradas, limite_texto=limite - 1)
    assert len(mensajes) == 2
    _comprobar(mensajes, _CABECERA, entradas, limite - 1, TELEGRAM_LIMITE_TECLADO)


def test_dia_muy_lleno_con_limites_reales():
    """30 citas (28 con WhatsApp): no caben los botones en un mensaje → varios, todos dentro de los límites."""
    entradas = _dia(30, sin_wa=(4, 13))
    cabecera = cabecera_resumen(_FECHA, 30)
    mensajes = dividir_resumen(cabecera, entradas)
    assert len(mensajes) >= 2
    _comprobar(mensajes, cabecera, entradas, TELEGRAM_LIMITE_MENSAJE, TELEGRAM_LIMITE_TECLADO)


def test_dia_normal_de_20_citas_cabe_en_un_mensaje():
    [mensaje] = dividir_resumen(cabecera_resumen(_FECHA, 20), _dia(20, sin_wa=(4, 13)))
    assert sum(len(fila) for fila in mensaje.teclado) == 18


def test_cita_que_no_cabe_sola():
    with pytest.raises(ValueError):
        dividir_resumen("C", [_entrada()], limite_texto=20)
    with pytest.raises(ValueError):
        dividir_resumen("C", [_entrada()], limite_teclado=10)


def test_peor_caso_real_cabe_holgadamente():
    """Nombre de 100 caracteres con tildes e Instagram de 30: línea y botón muy por debajo de los límites."""
    nombre = ("Áéíóúñ" * 20)[:49] + " " + ("Áéíóúñ" * 20)[:50]
    assert len(nombre) == 100
    e = _entrada("alcala", time(23, 30), nombre, "a" * 30, "612345678")
    assert longitud_telegram(e.linea) < TELEGRAM_LIMITE_MENSAJE // 10
    assert longitud_boton(e.boton) < TELEGRAM_LIMITE_TECLADO // 4
