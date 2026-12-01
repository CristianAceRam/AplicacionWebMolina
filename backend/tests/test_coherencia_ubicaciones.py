"""
Coherencia de las constantes de ciudad entre backend y frontend.

DIRECCION_ALCALA y los nombres de las ciudades están duplicados a propósito (sin
endpoint público que los sirva):
  - backend:  app/constants.py              → DIRECCION_ALCALA, NOMBRES_UBICACION
  - frontend: src/constants/ubicaciones.js  → DIRECCION_ALCALA, UBICACIONES
Este test falla si dejan de coincidir. Si el fichero del frontend no existe, falla
(no se salta): el test se ejecuta desde el repo completo.
"""
import re
from pathlib import Path

from app.constants import DIRECCION_ALCALA, NOMBRES_UBICACION

_RAIZ_REPO = Path(__file__).resolve().parents[2]
_UBICACIONES_JS = _RAIZ_REPO / "frontend" / "src" / "constants" / "ubicaciones.js"

_RE_DIRECCION = re.compile(r"""export\s+const\s+DIRECCION_ALCALA\s*=\s*(['"])(.*?)\1""")
_RE_UBICACION = re.compile(r"""\{\s*id:\s*(['"])(\w+)\1\s*,\s*nombre:\s*(['"])(.*?)\3\s*\}""")


def _leer_js() -> str:
    assert _UBICACIONES_JS.is_file(), f"No existe el fichero del frontend: {_UBICACIONES_JS}"
    return _UBICACIONES_JS.read_text(encoding="utf-8")


def test_direccion_alcala_coincide():
    m = _RE_DIRECCION.search(_leer_js())
    assert m, f"No se encontró 'export const DIRECCION_ALCALA = ...' en {_UBICACIONES_JS}"
    frontend = m.group(2)
    assert frontend == DIRECCION_ALCALA, (
        f"DIRECCION_ALCALA difiere: frontend={frontend!r} · backend={DIRECCION_ALCALA!r}"
    )


def test_nombres_de_ciudad_coinciden():
    frontend = {m.group(2): m.group(4) for m in _RE_UBICACION.finditer(_leer_js())}
    assert frontend, f"No se encontraron entradas {{ id, nombre }} de UBICACIONES en {_UBICACIONES_JS}"

    diferencias = []
    for clave in sorted(set(frontend) | set(NOMBRES_UBICACION)):
        f, b = frontend.get(clave), NOMBRES_UBICACION.get(clave)
        if f != b:
            diferencias.append(f"'{clave}': frontend={f!r} · backend={b!r}")
    assert not diferencias, "Nombres de ciudad distintos: " + "; ".join(diferencias)
