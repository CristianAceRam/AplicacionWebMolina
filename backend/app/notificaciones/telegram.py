import html
import logging

import httpx

from app.config import settings
from app.constants import NOMBRES_UBICACION

logger = logging.getLogger(__name__)

# httpx registra a nivel INFO la URL de cada petición, y la de Telegram lleva el token
# ("https://api.telegram.org/bot<TOKEN>/sendMessage"). Con el logger de httpx (y el de
# httpcore, por si alguien activa DEBUG) en WARNING, el token nunca acaba en los logs,
# aunque la app o un script (logging.basicConfig(level=INFO)) registren INFO.
for _nombre in ("httpx", "httpcore"):
    logging.getLogger(_nombre).setLevel(logging.WARNING)

# En serverless el aviso se envía de forma síncrona dentro de la petición:
# un timeout corto acota lo que puede retrasar la respuesta si Telegram no contesta.
TELEGRAM_TIMEOUT_SEGUNDOS = 3.0

# Longitud máxima de un mensaje de Telegram, en unidades UTF-16.
TELEGRAM_LIMITE_MENSAJE = 4096

# Tamaño máximo de los botones de un mensaje (reply_markup), medido con longitud_boton().
# Telegram no lo documenta. Medido el 01/12/2026 con botones de URL de 334 caracteres y
# etiqueta de 22 bytes (356 por botón): acepta 25 (8900) y rechaza 26 (9256) con
# "reply markup is too long". Se deja margen: caben ~21 botones típicos por mensaje.
TELEGRAM_LIMITE_TECLADO = 8000


# ---------------------------------------------------------------------------
# Formato de los mensajes.
# - Avisos instantáneos (reserva, cancelación, reprogramación): texto plano, SIN
#   parse_mode (no hay que escapar '_' ni '.' del Instagram; Telegram convierte
#   la URL en enlace).
# - Resumen diario (app/tareas/recordatorio.py): parse_mode="HTML" y botones de URL
#   (reply_markup) para el recordatorio por WhatsApp. Todo dato dinámico del texto
#   pasa por escapar_html().
# ---------------------------------------------------------------------------

def nombre_ubicacion(ubicacion) -> str:
    """Nombre visible de la ciudad ('alcala' → 'Alcalá la Real'). Acepta el enum o el str."""
    clave = getattr(ubicacion, "value", ubicacion)
    return NOMBRES_UBICACION.get(clave, str(clave))


def url_instagram(usuario: str) -> str:
    """Enlace al perfil. El usuario ya está validado (solo [a-z0-9._])."""
    return f"https://instagram.com/{usuario}"


def lineas_ciudad_instagram(ubicacion, instagram: str | None) -> str:
    """Líneas 'Ciudad: …' e 'Instagram: …' (esta última solo si lo hay) para los avisos."""
    lineas = [f"Ciudad: {nombre_ubicacion(ubicacion)}"]
    if instagram:
        lineas.append(f"Instagram: {url_instagram(instagram)}")
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# HTML y botones (solo el resumen diario) y medidas para los límites de Telegram
# ---------------------------------------------------------------------------

def escapar_html(valor: object) -> str:
    """
    ÚNICO helper de escape para los mensajes con parse_mode="HTML": escapa &, <, >,
    " y ' (vale tanto para texto como para el valor de un href).
    """
    return html.escape(str(valor), quote=True)


def longitud_telegram(texto: str) -> int:
    """Longitud tal como la cuenta Telegram: unidades UTF-16 (un emoji puede valer 2)."""
    return len(texto.encode("utf-16-le")) // 2


def longitud_boton(boton: dict) -> int:
    """Tamaño de un botón de URL para TELEGRAM_LIMITE_TECLADO: bytes UTF-8 de su texto y su URL."""
    return len(boton["text"].encode()) + len(boton["url"].encode())


# ---------------------------------------------------------------------------
# Envío
# ---------------------------------------------------------------------------

def enviar_aviso_peluquero(
    mensaje: str, *, parse_mode: str | None = None, reply_markup: dict | None = None
) -> bool:
    """
    Envía un mensaje al peluquero por Telegram. Nunca lanza excepciones.

    Args:
        mensaje:      Texto del mensaje.
        parse_mode:   None (texto plano, lo que usan los avisos instantáneos) o "HTML"
                      (solo el resumen diario). Si es None, no se envía el campo.
        reply_markup: Botones bajo el mensaje ({"inline_keyboard": [[...], ...]}); solo
                      el resumen diario. Si es None, no se envía el campo.

    Returns:
        True si Telegram confirmó la entrega; False si no está configurado o falló.
    """
    token = settings.telegram_bot_token
    chat_id = settings.telegram_chat_id
    if not token or not chat_id:
        logger.warning(
            "Telegram no configurado (TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID ausentes) — aviso omitido."
        )
        return False
    payload = {
        "chat_id": chat_id,
        "text": mensaje,
        # Sin vista previa de los enlaces (Instagram, wa.me). `disable_web_page_preview` está deprecado.
        "link_preview_options": {"is_disabled": True},
    }
    if parse_mode is not None:
        payload["parse_mode"] = parse_mode
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    try:
        respuesta = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json=payload,
            timeout=TELEGRAM_TIMEOUT_SEGUNDOS,
        )
    except Exception as exc:
        # Solo el tipo: el texto de la excepción de httpx puede incluir la URL con el token.
        logger.warning(
            "Fallo al enviar aviso Telegram (%s) — la operación principal no se ve afectada.",
            type(exc).__name__,
        )
        return False
    if not respuesta.is_success:
        logger.warning("Telegram respondió %s — aviso no entregado.", respuesta.status_code)
        return False
    return True
