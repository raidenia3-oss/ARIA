# -*- coding: utf-8 -*-
"""Horario RollerCoin: múltiples franjas diarias + mantener PC despierta.

Reglas de seguridad (regla v2 + regla de no matar procesos):
  - Nunca usa taskkill / Stop-Process ni mata procesos por nombre.
  - Solo usa SetThreadExecutionState (Windows API) para evitar suspensión durante sesiones.
  - Todo en proceso único, sin servidor, sin puerto, sin localhost.
  - Programa guardado en JSON local (data/rollercoin_schedule.json).
"""

import os
import json
import time
import threading
from datetime import datetime, time as dtime, timedelta
from typing import Any, Dict, List, Optional

from rollercoin_engine import (
    jugar, jugar_todos_juegos, listar_juegos, explorar,
    subir_nivel_sigilo, obtener_config_sigilo, estado_motor,
)

_SCHED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "rollercoin_schedule.json")

# Franjas por defecto: mañana, tarde, noche (hora 24h)
_DEFAULT_FRANJAS = [
    {"hora": 9,  "minuto": 0,  "duracion_min": 15, "accion": "play_all",   "stealth": 2},
    {"hora": 14, "minuto": 30, "duracion_min": 20, "accion": "play_all",   "stealth": 2},
    {"hora": 20, "minuto": 0,  "duracion_min": 25, "accion": "play_all",   "stealth": 3},
    {"hora": 23, "minuto": 30, "duracion_min": 10, "accion": "explore",    "stealth": 3},
]

_running = False
_thread: Optional[threading.Thread] = None
_awake_until = 0.0  # timestamp hasta el cual mantener PC despierta


# ---------------------------------------------------------------------------
# Mantener PC despierta (Windows SetThreadExecutionState)
# ---------------------------------------------------------------------------

def _mantener_despierto(segundos: int) -> None:
    """Pide a Windows que no suspenda el equipo durante `segundos`."""
    try:
        import ctypes
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
        ES_CONTINUOUS = 0x80000000
        ES_SYSTEM_REQUIRED = 0x00000001
        ES_DISPLAY_REQUIRED = 0x00000002
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
        # liberar después del tiempo indicado
        def _liberar():
            time.sleep(max(1, segundos))
            try:
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            except Exception:
                pass
        threading.Thread(target=_liberar, daemon=True).start()
    except Exception:
        pass


def _liberar_sueño() -> None:
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)  # ES_CONTINUOUS
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Carga / guarda horario
# ---------------------------------------------------------------------------

def _cargar() -> Dict[str, Any]:
    try:
        with open(_SCHED_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"franjas": list(_DEFAULT_FRANJAS), "activo": False,
                "nivel_sigilo_inicial": 2, "nivel_sigilo_actual": 2,
                "subir_sigilo_despues_de_sesiones": 5}


def _guardar(cfg: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(_SCHED_PATH), exist_ok=True)
    tmp = _SCHED_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, _SCHED_PATH)


# ---------------------------------------------------------------------------
# Planificador de franjas
# ---------------------------------------------------------------------------

def _segundos_hasta(hora: int, minuto: int) -> float:
    now = datetime.now()
    objetivo = datetime(now.year, now.month, now.day, hora, minuto)
    if objetivo <= now:
        objetivo += timedelta(days=1)
    return (objetivo - now).total_seconds()


def _ahora_dentro_de_franja(franja: Dict[str, Any]) -> bool:
    now = datetime.now()
    inicio = dtime(franja["hora"], franja.get("minuto", 0))
    dur = timedelta(minutes=franja.get("duracion_min", 15))
    fin = (datetime.combine(now.date(), inicio) + dur).time()
    actual = now.time()
    return inicio <= actual <= fin


def _proxima_franja(franjas: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Devuelve la próxima franja que aún no empezó hoy (o mañana)."""
    ahora = datetime.now()
    candidatas = []
    for f in franjas:
        t_inicio = datetime(ahora.year, ahora.month, ahora.day, f["hora"], f.get("minuto", 0))
        if t_inicio <= ahora:
            t_inicio += timedelta(days=1)
        candidatas.append((t_inicio, f))
    if not candidatas:
        return None
    candidatas.sort(key=lambda x: x[0])
    return candidatas[0][1]


def _ejecutar_franja(franja: Dict[str, Any], nivel_sigilo: int) -> Dict[str, Any]:
    """Ejecuta una franja de juego y devuelve el resultado."""
    accion = franja.get("accion", "play_all")
    dur = franja.get("duracion_min", 15) * 60
    url = franja.get("url", "https://rollercoin.com/game/choose_game")
    headless = franja.get("headless", True)

    _mantener_despierto(dur + 60)  # PC despierta durante la sesión + margen

    if accion == "play_all":
        return jugar_todos_juegos(duration_per_game=dur, headless=headless,
                                  stealth_level=nivel_sigilo)
    if accion == "explore":
        return explorar(url=url, headless=headless, stealth_level=nivel_sigilo)
    if accion == "list_games":
        return listar_juegos(headless=headless, stealth_level=nivel_sigilo)
    return jugar(action=accion, url=url, headless=headless, duration=dur,
                 stealth_level=nivel_sigilo)


# ---------------------------------------------------------------------------
# Bucle del programador
# ---------------------------------------------------------------------------

def _bucle() -> None:
    global _running, _awake_until
    cfg = _cargar()
    franjas = cfg.get("franjas", _DEFAULT_FRANJAS)
    nivel = int(cfg.get("nivel_sigilo_actual", cfg.get("nivel_sigilo_inicial", 2)))
    umbral_subida = int(cfg.get("subir_sigilo_despues_de_sesiones", 5))
    sesiones_hechas = 0

    while _running:
        ahora = datetime.now()

        # ¿estamos dentro de alguna franja ahora?
        ejecutada = False
        for f in franjas:
            if _ahora_dentro_de_franja(f):
                res = _ejecutar_franja(f, nivel)
                sesiones_hechas += 1
                # subir sigilo progresivamente (más invisible)
                if sesiones_hechas % umbral_subida == 0:
                    nivel = subir_nivel_sigilo(nivel)
                    cfg["nivel_sigilo_actual"] = nivel
                    _guardar(cfg)
                # marcar ejecutada para no repetir dentro de la misma franja
                ejecutada = True
                # esperar a que termine la franja
                time.sleep(min(60, dur := f.get("duracion_min", 15) * 60))
                break

        if ejecutada:
            continue

        # dormir hasta la próxima franja (chunks de 30s para poder detener)
        prox = _proxima_franja(franjas)
        if prox:
            espera = _segundos_hasta(prox["hora"], prox.get("minuto", 0))
            fin = time.time() + min(espera, 3600)  # máximo 1 hora por ciclo
            while _running and time.time() < fin:
                time.sleep(min(30, fin - time.time()))
        else:
            time.sleep(300)


def iniciar(franjas: Optional[List[Dict[str, Any]]] = None,
            activo: bool = True,
            nivel_sigilo_inicial: int = 2,
            subir_sigilo_despues_de_sesiones: int = 5) -> Dict[str, Any]:
    """Arranca el programador en segundo plano (hilo daemon)."""
    global _running, _thread
    if _running:
        return {"status": "ya_corriendo"}

    cfg = _cargar()
    if franjas is not None:
        cfg["franjas"] = franjas
    cfg["activo"] = bool(activo)
    cfg["nivel_sigilo_inicial"] = int(nivel_sigilo_inicial)
    cfg["nivel_sigilo_actual"] = int(nivel_sigilo_inicial)
    cfg["subir_sigilo_despues_de_sesiones"] = int(subir_sigilo_despues_de_sesiones)
    _guardar(cfg)

    _running = True
    _thread = threading.Thread(target=_bucle, name="rollercoin-schedule", daemon=True)
    _thread.start()
    return {"status": "ok", "franjas": len(cfg["franjas"]),
            "nivel_sigilo": cfg["nivel_sigilo_actual"]}


def detener() -> Dict[str, Any]:
    global _running
    _running = False
    _liberar_sueño()
    return {"status": "detenido"}


def estado() -> Dict[str, Any]:
    cfg = _cargar()
    return {
        "corriendo": _running,
        "activo": cfg.get("activo", False),
        "franjas": cfg.get("franjas", _DEFAULT_FRANJAS),
        "nivel_sigilo_actual": cfg.get("nivel_sigilo_actual", cfg.get("nivel_sigilo_inicial", 2)),
        "proxima_franja": _proxima_franja(cfg.get("franjas", _DEFAULT_FRANJAS)),
        "motor": estado_motor(),
    }


def configurar_franjas(franjas: List[Dict[str, Any]]) -> Dict[str, Any]:
    cfg = _cargar()
    cfg["franjas"] = franjas
    _guardar(cfg)
    return {"status": "ok", "franjas": len(franjas)}


def configurar_sigilo(nivel: int) -> Dict[str, Any]:
    cfg = _cargar()
    nivel = max(1, min(5, int(nivel)))
    cfg["nivel_sigilo_actual"] = nivel
    cfg["nivel_sigilo_inicial"] = nivel
    _guardar(cfg)
    return {"status": "ok", "nivel_sigilo": nivel, "config": obtener_config_sigilo(nivel)}


def reporte_estudio() -> Dict[str, Any]:
    return estado_motor()
