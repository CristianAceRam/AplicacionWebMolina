"""
Recordatorio diario de citas al peluquero por Telegram.

Se ejecuta una vez al día (Vercel Cron → GET /cron/recordatorio, o por CLI con
scripts/recordatorio_diario.py). "Mañana" se calcula SIEMPRE en Europe/Madrid:
no depende de la hora UTC a la que corra el cron.

Formato (Fase F), con parse_mode="HTML":

    Citas para mañana 02/12 (20)            ← en negrita

    📍 Alcalá la Real (13)
    09:00 — Lucía Fernández Ruiz · @lucia
    11:00 — Carmen Ruiz · @carmen · sin WhatsApp (958123456)
    📍 Granada (7)
    09:30 — Juan Carlos Pérez · @jc_perez
    [📲 09:00 Lucía] [📲 09:30 Juan]        ← botones wa.me, 2 por fila, por hora

Cada botón abre WhatsApp con el recordatorio ya escrito para ese cliente (la app no
envía nada a los clientes). Si no cabe en un mensaje, se divide en varios. Nunca se
registran en los logs el texto, los nombres, los teléfonos ni los enlaces.
"""
import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from time import sleep
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, joinedload

from app.constants import NOMBRES_UBICACION
from app.database import SessionLocal
from app.models import Cita, EstadoCita
from app.notificaciones.telegram import (
    TELEGRAM_LIMITE_MENSAJE,
    TELEGRAM_LIMITE_TECLADO,
    enviar_aviso_peluquero,
    escapar_html,
    longitud_boton,
    longitud_telegram,
    nombre_ubicacion,
    url_instagram,
)
from app.notificaciones.whatsapp import (
    enlace_whatsapp,
    mensaje_recordatorio_whatsapp,
    nombre_saludo,
    telefono_whatsapp,
)

logger = logging.getLogger(__name__)

_MADRID = ZoneInfo("Europe/Madrid")

# Telegram admite ~1 mensaje por segundo en un mismo chat: pausa ENTRE mensajes
# consecutivos del resumen (ni antes del primero ni después del último).
PAUSA_ENTRE_MENSAJES_SEGUNDOS = 1

# Botones por fila: 2, para que el teclado no alargue el mensaje en el móvil.
BOTONES_POR_FILA = 2


# ---------------------------------------------------------------------------
# Piezas del resumen (funciones puras)
# ---------------------------------------------------------------------------

def _clave_ubicacion(ubicacion) -> str:
    return getattr(ubicacion, "value", ubicacion)


def cabecera_resumen(fecha: date, total: int) -> str:
    """'<b>Citas para mañana DD/MM</b> (N)'."""
    return f"<b>Citas para mañana {fecha.strftime('%d/%m')}</b> ({total})"


def cabecera_ciudad(ubicacion, total: int, continuacion: bool = False) -> str:
    """'📍 <b>Ciudad</b> (N)', o '(N, cont.)' si la ciudad viene de un mensaje anterior."""
    sufijo = f"{total}, cont." if continuacion else f"{total}"
    return f"📍 <b>{escapar_html(nombre_ubicacion(ubicacion))}</b> ({sufijo})"


def linea_cita_html(
    *, hora: time, nombre_completo: str, instagram: str | None, telefono: str | None
) -> str:
    """
    Línea de una cita (la ciudad va en la cabecera de su grupo):
    'HH:MM — Nombre · @instagram', y ' · <i>sin WhatsApp (tel)</i>' si el teléfono no
    es un móvil válido para WhatsApp. Todo dato dinámico pasa por escapar_html().
    """
    partes = [f"{escapar_html(hora.strftime('%H:%M'))} — {escapar_html(nombre_completo)}"]
    if instagram:
        partes.append(
            f'<a href="{escapar_html(url_instagram(instagram))}">@{escapar_html(instagram)}</a>'
        )
    if telefono_whatsapp(telefono) is None:
        detalle = f"sin WhatsApp ({escapar_html(telefono)})" if telefono else "sin WhatsApp"
        partes.append(f"<i>{detalle}</i>")
    return " · ".join(partes)


def boton_whatsapp(
    *, fecha: date, hora: time, nombre_completo: str, ubicacion, telefono: str | None
) -> dict | None:
    """
    Botón de URL '📲 HH:MM Nombre' que abre WhatsApp con el recordatorio ya escrito,
    o None si el teléfono no es un móvil válido. Es texto plano en JSON (no HTML):
    ni la etiqueta ni la URL se escapan.
    """
    tel_wa = telefono_whatsapp(telefono)
    if tel_wa is None:
        return None
    mensaje = mensaje_recordatorio_whatsapp(nombre_completo, fecha, hora, ubicacion)
    return {
        "text": f"📲 {hora.strftime('%H:%M')} {nombre_saludo(nombre_completo)}",
        "url": enlace_whatsapp(tel_wa, mensaje),
    }


@dataclass(frozen=True)
class EntradaResumen:
    """Una cita del resumen: su ciudad y hora (para ordenar), su línea y su botón."""
    ubicacion: str
    hora: time
    linea: str
    boton: dict | None = None


@dataclass
class MensajeResumen:
    """Un mensaje de Telegram del resumen: texto HTML y filas de botones (puede no haber)."""
    texto: str
    teclado: list[list[dict]] = field(default_factory=list)


def _orden_ciudad(clave: str) -> int:
    """Orden de NOMBRES_UBICACION (Alcalá, Granada); una ciudad desconocida, al final."""
    orden = list(NOMBRES_UBICACION)
    return orden.index(clave) if clave in orden else len(orden)


def _empaquetar(cabecera: str, entradas: list[EntradaResumen], limite_texto: int, limite_teclado: int):
    """Reparte las entradas (ya ordenadas) en mensajes: [(líneas, entradas), ...]."""
    totales = Counter(e.ubicacion for e in entradas)
    empezadas: set[str] = set()
    mensajes: list[tuple[list[str], list[EntradaResumen]]] = []
    lineas: list[str] = [cabecera]
    incluidas: list[EntradaResumen] = []
    ciudad_actual: str | None = None

    def nuevas_lineas(entrada: EntradaResumen, al_inicio: bool) -> list[str]:
        extra = []
        if entrada.ubicacion != ciudad_actual:
            if not al_inicio:
                extra.append("")  # línea en blanco antes de cada ciudad
            extra.append(cabecera_ciudad(
                entrada.ubicacion, totales[entrada.ubicacion], continuacion=entrada.ubicacion in empezadas
            ))
        return extra + [entrada.linea]

    def cabe(lineas_: list[str], incluidas_: list[EntradaResumen]) -> bool:
        teclado = sum(longitud_boton(e.boton) for e in incluidas_ if e.boton)
        return longitud_telegram("\n".join(lineas_)) <= limite_texto and teclado <= limite_teclado

    for entrada in entradas:
        candidatas = lineas + nuevas_lineas(entrada, al_inicio=not lineas)
        if not cabe(candidatas, incluidas + [entrada]):
            if not incluidas:
                raise ValueError("Una cita no cabe en un mensaje de Telegram")
            mensajes.append((lineas, incluidas))
            lineas, incluidas, ciudad_actual = [], [], None
            candidatas = nuevas_lineas(entrada, al_inicio=True)
            if not cabe(candidatas, [entrada]):
                raise ValueError("Una cita no cabe en un mensaje de Telegram")
        lineas, ciudad_actual = candidatas, entrada.ubicacion
        incluidas.append(entrada)
        empezadas.add(entrada.ubicacion)
    mensajes.append((lineas, incluidas))
    return mensajes


def _teclado(incluidas: list[EntradaResumen]) -> list[list[dict]]:
    """Botones de las citas del mensaje, por hora, en filas de BOTONES_POR_FILA."""
    botones = [e.boton for e in sorted(incluidas, key=lambda e: e.hora) if e.boton]
    return [botones[i:i + BOTONES_POR_FILA] for i in range(0, len(botones), BOTONES_POR_FILA)]


def dividir_resumen(
    cabecera: str,
    entradas: list[EntradaResumen],
    *,
    limite_texto: int = TELEGRAM_LIMITE_MENSAJE,
    limite_teclado: int = TELEGRAM_LIMITE_TECLADO,
) -> list[MensajeResumen]:
    """
    Compone el resumen: citas agrupadas por ciudad (orden de NOMBRES_UBICACION) y, en
    cada ciudad, por hora. Cada mensaje lleva los botones de SUS citas, por hora.

    Límites por mensaje: texto ≤ limite_texto (unidades UTF-16 sobre el HTML crudo:
    conservador) y botones ≤ limite_teclado (longitud_boton). Solo se corta entre citas.
    Si hay más de un mensaje: "(1/N) <cabecera>…" y "(i/N)" en una línea propia en los
    siguientes; una ciudad que sigue de un mensaje anterior repite su cabecera "(N, cont.)".

    Raises:
        ValueError: si una cita no cabe ni sola en un mensaje.
    """
    ordenadas = sorted(entradas, key=lambda e: (_orden_ciudad(e.ubicacion), e.hora))
    if not ordenadas:
        return [MensajeResumen(cabecera)]

    paquetes = _empaquetar(cabecera, ordenadas, limite_texto, limite_teclado)
    if len(paquetes) > 1:
        # Se reserva el prefijo "(i/N) " (o "(i/N)\n"). Cada mensaje lleva al menos una
        # cita, así que N <= len(entradas) y "(n/n) " es una cota segura.
        n = len(ordenadas)
        reserva = longitud_telegram(f"({n}/{n}) ")
        paquetes = _empaquetar(cabecera, ordenadas, limite_texto - reserva, limite_teclado)

    total = len(paquetes)
    mensajes = []
    for i, (lineas, incluidas) in enumerate(paquetes, start=1):
        texto = "\n".join(lineas)
        if total > 1:
            texto = f"({i}/{total}) {texto}" if i == 1 else f"({i}/{total})\n{texto}"
        mensajes.append(MensajeResumen(texto, _teclado(incluidas)))
    return mensajes


# ---------------------------------------------------------------------------
# Tarea
# ---------------------------------------------------------------------------

def enviar_recordatorio(db: Session | None = None, _manana: date | None = None) -> bool:
    """
    Construye y envía al peluquero el resumen de citas del día siguiente.
    Se envía SIEMPRE, haya o no citas.

    Args:
        db:      Sesión SQLAlchemy externa (endpoint / tests). Si None, crea la propia.
        _manana: Fecha "mañana" explícita (para tests). Si None, calcula en Europe/Madrid.

    Returns:
        True si Telegram confirmó la entrega de TODOS los mensajes del resumen.
    """
    manana = _manana if _manana is not None else datetime.now(_MADRID).date() + timedelta(days=1)

    _own_session = db is None
    if _own_session:
        db = SessionLocal()
    try:
        citas = (
            db.query(Cita)
            .filter(Cita.estado == EstadoCita.activa, Cita.fecha == manana)
            .options(joinedload(Cita.cliente))
            .order_by(Cita.hora_inicio)
            .all()
        )

        if not citas:
            mensajes = [MensajeResumen(f"Mañana {manana.strftime('%d/%m')} no tienes citas.")]
        else:
            entradas = [
                EntradaResumen(
                    ubicacion=_clave_ubicacion(cita.ubicacion),
                    hora=cita.hora_inicio,
                    linea=linea_cita_html(
                        hora=cita.hora_inicio,
                        nombre_completo=cita.cliente.nombre_completo,
                        instagram=cita.cliente.instagram,
                        telefono=cita.cliente.telefono,
                    ),
                    boton=boton_whatsapp(
                        fecha=cita.fecha,
                        hora=cita.hora_inicio,
                        nombre_completo=cita.cliente.nombre_completo,
                        ubicacion=cita.ubicacion,
                        telefono=cita.cliente.telefono,
                    ),
                )
                for cita in citas
            ]
            mensajes = dividir_resumen(cabecera_resumen(manana, len(citas)), entradas)

        total = len(mensajes)
        entregados = 0
        for i, mensaje in enumerate(mensajes, start=1):
            if i > 1:
                sleep(PAUSA_ENTRE_MENSAJES_SEGUNDOS)
            reply_markup = {"inline_keyboard": mensaje.teclado} if mensaje.teclado else None
            if enviar_aviso_peluquero(mensaje.texto, parse_mode="HTML", reply_markup=reply_markup):
                entregados += 1
            else:
                # Sin datos personales ni URLs: solo la fecha y el número de mensaje.
                logger.warning("Resumen %s: mensaje %d/%d no entregado", manana.isoformat(), i, total)

        # Sin datos personales en el log: solo fecha y recuentos.
        logger.info(
            "Recordatorio %s: %d citas, %d mensajes, %d entregados",
            manana.isoformat(), len(citas), total, entregados,
        )
        return entregados == total
    finally:
        if _own_session:
            db.close()
