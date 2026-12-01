"""
Recordatorio de la cita por WhatsApp (semiautomático).

La app NO envía nada a los clientes: el resumen diario de Telegram lleva, en cada
cita, un enlace https://wa.me/<teléfono>?text=<mensaje>. El peluquero lo pulsa, se
abre WhatsApp con el mensaje ya escrito y él decide si lo envía.

Solo funciones puras (sin BD ni red). Nunca registrar en los logs el mensaje ni el
enlace: llevan el nombre y el teléfono del cliente.
"""
import re
import urllib.parse
from datetime import date, time

from app.constants import DIRECCION_ALCALA, NOMBRES_UBICACION
from app.models import Ubicacion

# Único sitio del texto del recordatorio (pendiente de que lo valide el peluquero).
# Huecos: {nombre}, {fecha} (DD/MM), {hora} (HH:MM) y {lugar} (ciudad y, en
# Alcalá, la dirección del local). Solo el recordatorio: nada de promociones.
PLANTILLA_RECORDATORIO_WHATSAPP = (
    "Hola {nombre}, te recuerdo tu cita de mañana {fecha} a las {hora} en {lugar}.\n"
    "Si no puedes venir, cancélala en rmolinastyle.com o avísame por aquí.\n"
    "RM Molina Style"
)

_NO_DIGITOS = re.compile(r"\D")


def telefono_whatsapp(telefono: str | None) -> str | None:
    """
    Teléfono en formato internacional sin '+' para wa.me (p. ej. '34612345678'),
    o None si no es un móvil español (fijos 8xx/9xx, longitud incorrecta, vacío...).

    Reglas: se quita todo lo que no sea dígito y el prefijo '00'; 9 dígitos que
    empiezan por 6 o 7 → '34' + número; 11 dígitos '34' + [67]... → tal cual.
    """
    if not telefono:
        return None
    digitos = _NO_DIGITOS.sub("", telefono)
    if digitos.startswith("00"):
        digitos = digitos[2:]
    if len(digitos) == 9 and digitos[0] in "67":
        return "34" + digitos
    if len(digitos) == 11 and digitos.startswith("34") and digitos[2] in "67":
        return digitos
    return None


def nombre_saludo(nombre_completo: str) -> str:
    """
    Primera palabra del nombre. Si está toda en minúsculas, con mayúscula inicial
    ('juan' → 'Juan', 'josé-luis' → 'José-Luis'); si no, tal cual ('McDonald').
    La usan el saludo del mensaje y la etiqueta del botón del resumen.
    """
    palabras = nombre_completo.split()
    if not palabras:
        return ""
    nombre = palabras[0]
    return nombre.title() if nombre.islower() else nombre


def _lugar(ubicacion: Ubicacion | str) -> str:
    """Ciudad (de NOMBRES_UBICACION) y, si es Alcalá, la dirección del local."""
    clave = getattr(ubicacion, "value", ubicacion)
    lugar = NOMBRES_UBICACION.get(clave, str(clave))
    if clave == Ubicacion.alcala.value:
        lugar += f" ({DIRECCION_ALCALA})"
    return lugar


def mensaje_recordatorio_whatsapp(
    nombre_completo: str, fecha: date, hora: time, ubicacion: Ubicacion | str
) -> str:
    """Texto del recordatorio de la cita para enviar por WhatsApp."""
    return PLANTILLA_RECORDATORIO_WHATSAPP.format(
        nombre=nombre_saludo(nombre_completo),
        fecha=fecha.strftime("%d/%m"),
        hora=hora.strftime("%H:%M"),
        lugar=_lugar(ubicacion),
    )


def enlace_whatsapp(telefono_internacional: str, mensaje: str) -> str:
    """
    Enlace wa.me con el mensaje ya escrito. quote(safe="") codifica en UTF-8 todo
    salvo los caracteres no reservados: espacios → %20 y saltos de línea → %0A
    (quote_plus pondría '+', que WhatsApp no siempre interpreta como espacio).
    """
    return f"https://wa.me/{telefono_internacional}?text={urllib.parse.quote(mensaje, safe='')}"
