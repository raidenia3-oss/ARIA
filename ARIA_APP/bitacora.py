# -*- coding: utf-8 -*-
"""ARIA - Bitácora del celular (ASAGI): guarda y lee el resumen diario que envía ASAGI."""
import json
import os
import time

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
ARCHIVO = os.path.join(_DIR, "bitacora_asagi.json")


def _cargar():
    try:
        with open(ARCHIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"entradas": [], "ts": 0}


def _guardar(datos):
    try:
        os.makedirs(_DIR, exist_ok=True)
        with open(ARCHIVO, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def guardar(resumen):
    """Guarda una entrada de bitácora del celular. Devuelve True si se guardó."""
    if not resumen or not str(resumen).strip():
        return False
    datos = _cargar()
    entrada = {"texto": str(resumen).strip(), "ts": int(time.time())}
    datos["entradas"] = [entrada] + (datos.get("entradas") or [])[:9]
    datos["ts"] = int(time.time())
    _guardar(datos)
    return True


def leer():
    """Devuelve la última entrada de bitácora o None."""
    datos = _cargar()
    entradas = datos.get("entradas") or []
    if not entradas:
        return None
    return entradas[0]


def hay_nueva(desde_ts=0):
    """Devuelve True si hay una entrada más reciente que desde_ts."""
    datos = _cargar()
    return bool(datos.get("ts", 0) > desde_ts)
