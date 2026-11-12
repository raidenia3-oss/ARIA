# -*- coding: utf-8 -*-
"""Programador de automatización diaria de RollerCoin.

Versión unificada: delega en rollercoin_schedule (horario multiranura + PC
despierta + sigilo progresivo). Mantiene compatibilidad con la skill
rollercoin_sched existente.
"""
import os
import time
import threading

from rollercoin_schedule import (
    iniciar as _iniciar_schedule, detener as _detener_schedule,
    estado as _estado_schedule, configurar_franjas as _configurar_franjas,
    configurar_sigilo as _configurar_sigilo,
)
from rollercoin_engine import estado_motor as _estado_motor

_target_hour = 15
_running = False
_thread = None


def _loop():
    global _running
    while _running:
        # delegar al programador unificado (despierta en cada franja)
        st = _estado_schedule()
        if not st["corriendo"]:
            break
        time.sleep(60)


def iniciar(hora=15):
    """Inicia el horario unificado. `hora` se conserva por compatibilidad."""
    global _running, _thread, _target_hour
    if _running:
        return {"status": "ya_corriendo"}
    _target_hour = int(hora)
    # asegurar una franja en la hora indicada si no hay ninguna
    cfg = __import__("rollercoin_schedule", fromlist=["_cargar"])._cargar()
    franjas = cfg.get("franjas", [])
    if not any(f["hora"] == _target_hour for f in franjas):
        franjas.append({"hora": _target_hour, "minuto": 0,
                        "duracion_min": 20, "accion": "play_all",
                        "stealth": 2, "headless": True})
        cfg["franjas"] = franjas
        __import__("rollercoin_schedule", fromlist=["_guardar"])._guardar(cfg)
    res = _iniciar_schedule(activo=True, nivel_sigilo_inicial=2,
                            subir_sigilo_despues_de_sesiones=5)
    _running = True
    _thread = threading.Thread(target=_loop, name="rollercoin-sched", daemon=True)
    _thread.start()
    return {"status": "ok", "hora": _target_hour, "franjas": res.get("franjas"),
            "nivel_sigilo": res.get("nivel_sigilo")}


def detener():
    global _running
    _running = False
    return _detener_schedule()


def estado():
    return _estado_schedule()


def ejecutar_ahora(accion="play_all", duracion_min=15, stealth_level=2, headless=True):
    """Ejecuta una sesión de RollerCoin inmediatamente."""
    from rollercoin_engine import jugar_todos_juegos, jugar, explorar, listar_juegos
    dur = duracion_min * 60
    if accion == "play_all":
        return jugar_todos_juegos(duration_per_game=dur, headless=headless,
                                  stealth_level=stealth_level)
    if accion == "explore":
        return explorar(headless=headless, stealth_level=stealth_level)
    if accion == "list_games":
        return listar_juegos(headless=headless, stealth_level=stealth_level)
    return jugar(action=accion, duration=dur, headless=headless,
                 stealth_level=stealth_level)


def reporte_estudio():
    return _estado_motor()
