"""Comandos de agenda: rutinas ensenadas, bots programados y enlace con ASAGI.

Lee los mismos archivos que usan el modo ensenar (data/rutinas.json), la agenda
de bots (data/bots_agenda.json) y el latido del celular (data/asagi_estado.json).
Sin red y sin Qt: lo decidible es puro y testeable; la shell solo lo pinta.
"""

import json
import os
import re
import time

NOMBRE = "agenda"

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ARIA_APP


def _leer_json(nombre):
    try:
        with open(os.path.join(_DIR, "data", nombre), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def hace_txt(segundos):
    """Segundos -> 'hace 5 min' / 'hace 3 h' / 'hace 2 d'. PURO."""
    s = max(0, int(segundos or 0))
    if s < 5:
        return "ahora mismo"
    if s < 60:
        return "hace %d s" % s
    if s < 3600:
        return "hace %d min" % (s // 60)
    if s < 86400:
        return "hace %d h" % (s // 3600)
    return "hace %d d" % (s // 86400)


def _resumen_bots(bots):
    """bots (lista de dicts) -> resumen_estado de bots_agenda si importa; si no, conteo simple."""
    bots = bots if isinstance(bots, list) else []
    try:
        import bots_agenda

        return bots_agenda.resumen_estado(bots)
    except Exception:
        act = [b for b in bots if isinstance(b, dict) and b.get("activo")]
        return {"activos": len(act), "proximo": None, "lista": []}


def linea_asagi(archivo=None, lan=None, ahora=None):
    """Linea corta para la tarjeta: 'ASAGI ● en linea · bateria 80%' o 'sin enlazar'. PURO."""
    ahora = time.time() if ahora is None else ahora
    archivo = archivo if isinstance(archivo, dict) else {}
    ts = archivo.get("ts") or 0
    if ts and ahora - ts < 12 * 60:
        txt = "ASAGI ● en linea"
        bat = archivo.get("bateria")
        if isinstance(bat, (int, float)):
            txt += " · bateria %d%%" % bat
        return txt
    if lan and lan.get("ultimo"):
        return "ASAGI ○ ultimo mensaje %s" % hace_txt(ahora - lan["ultimo"])
    if ts:
        return "ASAGI ○ latido %s" % hace_txt(ahora - ts)
    emp = (lan or {}).get("emparejado")
    if emp:
        return "ASAGI emparejado (%s) sin latido reciente" % str(emp.get("nombre") or "celular")
    return "ASAGI ○ sin enlazar"


def texto_asagi(archivo=None, lan=None, ahora=None):
    """Detalle del enlace para el chat. PURO dados los dicts."""
    ahora = time.time() if ahora is None else ahora
    archivo = archivo if isinstance(archivo, dict) else {}
    lan = lan if isinstance(lan, dict) else {}
    lin = ["Enlace con ASAGI:"]
    emp = lan.get("emparejado")
    if emp:
        lin.append("· emparejado con «%s» (%s)" % (
            str(emp.get("nombre") or "ASAGI"), hace_txt(ahora - (emp.get("cuando") or ahora))))
    else:
        lin.append("· sin emparejar en esta sesion (la clave guardada sigue en la PC)")
    lin.append("· servidor LAN: wifi %s · bluetooth %s" % (
        "si" if lan.get("wifi") else "no", "si" if lan.get("bluetooth") else "no"))
    if lan.get("ultimo"):
        lin.append("· ultimo mensaje LAN: %s" % hace_txt(ahora - lan["ultimo"]))
    ts = archivo.get("ts") or 0
    if ts:
        bat = archivo.get("bateria")
        lin.append("· ultimo latido del celular: %s%s%s · pendientes: %d" % (
            hace_txt(ahora - ts),
            " · bateria %d%%%s" % (bat, " (cargando)" if archivo.get("cargando") else "")
            if isinstance(bat, (int, float)) else "",
            "",
            len(archivo.get("pendientes") or []),
        ))
    else:
        lin.append("· aun no recibo latidos del celular en esta PC")
    lin.append("· estado rapido: %s" % linea_asagi(archivo, lan or None, ahora))
    return "\n".join(lin)


def texto_agenda(rutinas=None, bots=None):
    """Rutinas ensenadas + bots programados, para el chat. PURO dados los datos."""
    rutinas = rutinas if isinstance(rutinas, dict) else {}
    lin = []
    if rutinas:
        nombres = sorted(rutinas)
        detalle = ", ".join(
            "%s (%d pasos)" % (n, len((rutinas.get(n) or {}).get("pasos") or []))
            for n in nombres[:12]
        )
        lin.append("Rutinas que me ensenaste (%d): %s." % (len(nombres), detalle))
    else:
        lin.append("Rutinas ensenadas: ninguna todavia (di: ensename <nombre>).")
    rb = _resumen_bots(bots)
    if rb["activos"]:
        lin.append("Bots activos: %d. Proximo: %s." % (rb["activos"], rb["proximo"] or "sin hora"))
        if rb["lista"]:
            lin.append("· " + " · ".join(rb["lista"]))
    else:
        lin.append("Bots programados: ninguno activo. Crea uno: «cada dia a las 9 avisame revisar».")
    return "\n".join(lin)


def tarjeta_texto(rutinas=None, bots=None, archivo=None, lan=None, ahora=None):
    """Tres lineas cortas para la tarjeta AGENDA de la shell. PURO."""
    rutinas = rutinas if isinstance(rutinas, dict) else {}
    rb = _resumen_bots(bots)
    lin = [
        "rutinas ensenadas: %d" % len(rutinas),
        "bots: %d activo(s)" % rb["activos"] + (
            " · proximo: %s" % rb["proximo"] if rb["proximo"] else ""
        ),
        linea_asagi(archivo, lan, ahora),
    ]
    return "\n".join(lin)


def _lan_estado(responder):
    """Estado vivo del servidor LAN si el responder es un metodo del VA; si no, None."""
    try:
        srv = getattr(getattr(responder, "__self__", None), "_lan_srv", None)
        est = getattr(srv, "estado", None)
        return est if isinstance(est, dict) else None
    except Exception:
        return None


def resumen(responder=None, ahora=None):
    """Lee rutinas/bots/latido reales y arma tarjeta + textos. Para la shell y el chat."""
    rutinas = _leer_json("rutinas.json")
    bots = _leer_json("bots_agenda.json")
    archivo = _leer_json("asagi_estado.json")
    lan = _lan_estado(responder)
    return {
        "rutinas": rutinas if isinstance(rutinas, dict) else {},
        "bots_resumen": _resumen_bots(bots),
        "asagi_archivo": archivo if isinstance(archivo, dict) else {},
        "lan": lan,
        "tarjeta": tarjeta_texto(rutinas, bots, archivo, lan, ahora),
        "texto": texto_agenda(rutinas, bots),
        "texto_asagi": texto_asagi(archivo, lan, ahora),
    }


_RE_AGENDA = re.compile(
    r"^(?:mi agenda|agenda|que tengo programado|que rutinas y bots tengo)$", re.IGNORECASE
)
_RE_ASAGI = re.compile(
    r"^(?:estado|enlace|conexion|conexión)\s+(?:de\s+)?asagi$|^como esta asagi$", re.IGNORECASE
)


def manejar(shell, texto):
    t = texto.strip()
    es_agenda = bool(_RE_AGENDA.match(t))
    es_asagi = bool(_RE_ASAGI.match(t))
    if not es_agenda and not es_asagi:
        return False
    r = resumen(getattr(shell, "responder", None))
    respuesta = r["texto_asagi"] if es_asagi else r["texto"]
    shell.entrada.clear()
    shell._linea(texto, "user")
    shell._linea(respuesta, "aria")
    return True
