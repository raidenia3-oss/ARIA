"""Comandos USB: respaldo temporal en USB ARIA-USB."""

import os
import re
import shutil

NOMBRE = "usb"

_ARIA_APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DATA = os.path.join(_ARIA_APP, "data")


def _usb_root():
    import usb_brain
    return usb_brain.find_usb()


def estado():
    import usb_brain
    return usb_brain.status()


def respaldar():
    root = _usb_root()
    if not root:
        return {"status": "no_usb", "texto": "USB ARIA-USB no detectado."}
    dst = os.path.join(root, "backup_temp")
    os.makedirs(dst, exist_ok=True)
    try:
        criticos = []
        memdir = os.path.join(_DATA, "memory")
        if os.path.isdir(memdir):
            for f in os.listdir(memdir):
                if f.endswith(".db") or f.endswith(".json"):
                    criticos.append(os.path.join(memdir, f))
        for f in os.listdir(_DATA):
            pth = os.path.join(_DATA, f)
            if os.path.isfile(pth) and f.endswith((".json", ".db", ".cfg")):
                criticos.append(pth)
        n = 0
        for src in criticos:
            if os.path.isfile(src):
                shutil.copy2(src, dst)
                n += 1
        return {"status": "ok", "texto": "Respaldo temporal: %d archivos criticos copiados a %s." % (n, dst)}
    except Exception as e:
        return {"status": "error", "texto": "Error respaldando: %s" % e}


def manejar(shell, texto):
    t = texto.strip().lower()
    if not re.match(r"^(?:usb|respaldo usb|backup usb|estado usb)", t):
        return False
    shell.entrada.clear()
    shell._linea(texto, "user")
    if "respaldo" in t or "backup" in t:
        r = respaldar()
    else:
        r = estado()
        r = {"texto": str(r)}
    shell._linea(r.get("texto", str(r)), "aria")
    return True
