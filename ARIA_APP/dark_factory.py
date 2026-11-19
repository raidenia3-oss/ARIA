# -*- coding: utf-8 -*-
"""Dark Factory - punto de entrada del daemon interno de ARIA.

Arranca el DarkRuntime dentro del proceso PyQt5. No escucha puertos, no usa
localhost, no es servidor. Se inicia desde ui_shell.py (toggle "autonomia")
o desde el comando de chat correspondiente.

ASAGI consume el estado via data/dark_factory_state.json (archivo local)
sincronizado con el enlace gist/ADB existente.
"""

from .runtime import DarkRuntime
from .capability import SharedCapability

_singleton = {"runtime": None, "capability": SharedCapability()}


def get_runtime(run_skill_cb=None, interval_ms=5000):
    if _singleton["runtime"] is None:
        _singleton["runtime"] = DarkRuntime(
            run_skill_cb=run_skill_cb,
            interval_ms=interval_ms,
        )
    return _singleton["runtime"]


def get_capability():
    return _singleton["capability"]


def iniciar(run_skill_cb=None):
    rt = get_runtime(run_skill_cb=run_skill_cb)
    rt.iniciar()
    return rt.esta_activo()


def detener():
    rt = _singleton["runtime"]
    if rt is not None:
        rt.detener()
    return False


def esta_activo():
    rt = _singleton["runtime"]
    return bool(rt is not None and rt.esta_activo())


def estado():
    rt = _singleton["runtime"]
    if rt is None:
        return {"activo": False, "trabajos": 0, "ultimo": None}
    return rt.estado()
