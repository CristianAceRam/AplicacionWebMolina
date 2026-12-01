FRANJA_MINUTOS = 30
DIAS_MAX_RESERVA = 30
DURACION_MAX_MINUTOS = 300
MAX_CITAS_ACTIVAS = 2

# Ciudades donde trabaja el peluquero (agenda única para las dos).
# Las claves son los valores de Cita.ubicacion (enum Ubicacion en models.py).
NOMBRES_UBICACION = {
    "alcala": "Alcalá la Real",
    "granada": "Granada",
}

# Dirección del local de Alcalá la Real (Granada no tiene local fijo).
# Hay una copia en frontend/src/constants/ubicaciones.js (DIRECCION_ALCALA);
# tests/test_coherencia_ubicaciones.py falla si las dos no coinciden, igual que
# si no coinciden los nombres de NOMBRES_UBICACION con los del frontend.
DIRECCION_ALCALA = "C/Camino Nuevo Nº 11"

# Longitud máxima de un usuario de Instagram (regla de Instagram).
INSTAGRAM_MAX_LONGITUD = 30
