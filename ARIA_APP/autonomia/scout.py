# -*- coding: utf-8 -*-
"""Scout de trabajo pendiente para la dark factory.

Escanea fuentes LOCALES solamente (archivos del proyecto, data/, cuarentena/).
Nunca abre puertos ni consulta localhost.
"""

import os
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # ARIA_APP/
DATA_DIR = os.path.join(ROOT, "data")
PENDIENTES = os.path.join(DATA_DIR, "pendientes")
CUARENTENA = os.path.join(ROOT, "cuarentena")
STATE_FILE = os.path.join(DATA_DIR, "dark_factory_state.json")


class DarkScout:
    """Encuentra trabajo que la dark factory podria resolver sola."""

    def __init__(self, extra_dirs=None):
        self.extra_dirs = extra_dirs or []

    def escanear(self):
        """Retorna lista de trabajos {id, tipo, descripcion, prioridad, origen}."""
        trabajos = []
        trabajos.extend(self._escaneo_pendientes())
        trabajos.extend(self._escaneo_cuarentena())
        trabajos.extend(self._escaneo_extra())
        trabajos.sort(key=lambda t: t["prioridad"], reverse=True)
        return trabajos

    def _escaneo_pendientes(self):
        trabajos = []
        if not os.path.isdir(PENDIENTES):
            return trabajos
        for nombre in sorted(os.listdir(PENDIENTES)):
            ruta = os.path.join(PENDIENTES, nombre)
            if not nombre.endswith(".json") or not os.path.isfile(ruta):
                continue
            try:
                with open(ruta, encoding="utf-8") as f:
                    datos = json.load(f)
                trabajos.append({
                    "id": "pend:%s" % nombre,
                    "tipo": datos.get("tipo", "pendiente"),
                    "descripcion": str(datos.get("texto") or datos.get("descripcion") or nombre)[:200],
                    "prioridad": int(datos.get("prioridad", 1)),
                    "origen": "data/pendientes",
                    "ruta": ruta,
                })
            except Exception:
                continue
        return trabajos

    def _escaneo_cuarentena(self):
        trabajos = []
        if not os.path.isdir(CUARENTENA):
            return trabajos
        for nombre in sorted(os.listdir(CUARENTENA)):
            if not nombre.endswith(".py"):
                continue
            trabajos.append({
                "id": "cuar:%s" % nombre,
                "tipo": "revision_cuarentena",
                "descripcion": "Script en cuarentena pendiente de revision: %s" % nombre,
                "prioridad": 0,
                "origen": "cuarentena",
                "ruta": os.path.join(CUARENTENA, nombre),
            })
        return trabajos

    def _escaneo_extra(self):
        trabajos = []
        for d in self.extra_dirs:
            if not os.path.isdir(d):
                continue
            for nombre in sorted(os.listdir(d))[:20]:
                ruta = os.path.join(d, nombre)
                if os.path.isfile(ruta) and nombre.endswith(".py"):
                    trabajos.append({
                        "id": "extra:%s" % nombre,
                        "tipo": "revision_codigo",
                        "descripcion": "Revisar archivo: %s" % nombre,
                        "prioridad": 0,
                        "origen": d,
                        "ruta": ruta,
                    })
        return trabajos

    def guardar_estado(self, estado):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(estado, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def cargar_estado(self):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"ultima_ejecucion": None, "trabajos_hechos": [], "bloqueadas": []}
