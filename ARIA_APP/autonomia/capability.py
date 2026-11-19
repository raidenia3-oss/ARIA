# -*- coding: utf-8 -*-
"""Capacidad compartida ARIA <-> ASAGI para la dark factory.

Persiste estado en data/dark_factory_state.json (archivo local, regla v2).
ASAGI lee este archivo (file:// o via el enlace gist/ADB existente), nunca
se conecta a localhost de ARIA. Ambas partes usan la misma habilidad.
"""

import os
import json
import time

ROOT = os.path.dirname(os.path.abspath(__file__))  # ARIA_APP/autonomia -> subir a ARIA_APP
ROOT = os.path.dirname(ROOT)
DATA_DIR = os.path.join(ROOT, "data")
STATE_FILE = os.path.join(DATA_DIR, "dark_factory_state.json")
BLOQUEADAS_FILE = os.path.join(DATA_DIR, "mascota_vision.json")


class SharedCapability:
    """Habilidad que ARIA (desktop) y ASAGI (web) comparten.

    Metodos:
      - estado(): lee el estado actual de la dark factory.
      - activar_autonomia(si): enciende/apaga el modo autonomo amplio.
      - bloquear_app(nombre): agrega app a la lista de no-mirar (mascota vision).
      - desbloquear_app(nombre): quita app de la lista.
      - trabajos_pendientes(): lista trabajos que el scout encontro.
    """

    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)

    def _leer_json(self, ruta, default):
        try:
            with open(ruta, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    def _escribir_json(self, ruta, datos):
        try:
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ---- estado dark factory ----
    def estado(self):
        estado = self._leer_json(STATE_FILE, {
            "ultima_ejecucion": None,
            "trabajos_hechos": [],
            "bloqueadas": [],
            "autonomia": False,
        })
        estado["autonomia"] = bool(estado.get("autonomia"))
        return estado

    def guardar_estado(self, estado):
        estado["ultima_ejecucion"] = time.time()
        self._escribir_json(STATE_FILE, estado)

    def activar_autonomia(self, si):
        estado = self.estado()
        estado["autonomia"] = bool(si)
        self.guardar_estado(estado)
        return estado["autonomia"]

    # ---- apps bloqueadas (compartido con mascota vision) ----
    def bloqueadas(self):
        datos = self._leer_json(BLOQUEADAS_FILE, {"bloqueadas": []})
        return list(datos.get("bloqueadas", []))

    def bloquear_app(self, nombre):
        datos = self._leer_json(BLOQUEADAS_FILE, {"bloqueadas": []})
        lista = set(datos.get("bloqueadas", []))
        lista.add(nombre)
        datos["bloqueadas"] = sorted(lista)
        self._escribir_json(BLOQUEADAS_FILE, datos)
        return datos["bloqueadas"]

    def desbloquear_app(self, nombre):
        datos = self._leer_json(BLOQUEADAS_FILE, {"bloqueadas": []})
        lista = set(datos.get("bloqueadas", []))
        lista.discard(nombre)
        datos["bloqueadas"] = sorted(lista)
        self._escribir_json(BLOQUEADAS_FILE, datos)
        return datos["bloqueadas"]

    # ---- trabajos pendientes (para que ASAGI los vea) ----
    def trabajos_pendientes(self):
        from .scout import DarkScout
        scout = DarkScout()
        return scout.escanear()
