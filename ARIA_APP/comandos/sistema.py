"""Comando de estado de la PC: CPU, RAM, disco libre y tiempo encendida.

Solo lectura local (psutil si esta; si no, stdlib). Sin red, sin procesos nuevos.
"""

import os
import re
import shutil
import time

NOMBRE = "sistema"

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def texto_estado(cpu=None, ram=None, disco_gb=None, uptime_min=None):
    """Arma la linea de estado. PURO: None se muestra como s/d."""
    def _pct(v):
        return "%d%%" % v if isinstance(v, (int, float)) else "s/d"

    partes = ["CPU %s" % _pct(cpu), "RAM %s" % _pct(ram)]
    partes.append(
        "disco libre %.1f GB" % disco_gb if isinstance(disco_gb, (int, float)) else "disco libre s/d"
    )
    if isinstance(uptime_min, (int, float)) and uptime_min >= 0:
        m = int(uptime_min)
        partes.append(
            "encendida hace %d h %d min" % (m // 60, m % 60) if m >= 60 else "encendida hace %d min" % m
        )
    return "PC: " + " · ".join(partes) + "."


def medidas():
    """(cpu%, ram%, disco_libre_gb, uptime_min) con lo que haya disponible."""
    cpu = ram = uptime = None
    try:
        import psutil

        cpu = psutil.cpu_percent(None)
        ram = psutil.virtual_memory().percent
        uptime = (time.time() - psutil.boot_time()) / 60.0
    except Exception:
        pass
    disco = None
    try:
        disco = shutil.disk_usage(_DIR).free / (1024 ** 3)
    except Exception:
        pass
    return cpu, ram, disco, uptime


_RE = re.compile(r"^(?:estado|resumen)\s+(?:del\s+)?pc$|^como esta la pc$", re.IGNORECASE)


def manejar(shell, texto):
    if not _RE.match(texto.strip()):
        return False
    shell.entrada.clear()
    shell._linea(texto, "user")
    shell._linea(texto_estado(*medidas()), "aria")
    return True
