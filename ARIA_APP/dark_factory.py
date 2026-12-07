# -*- coding: utf-8 -*-
"""Dark Factory - punto de entrada del daemon interno de ARIA.

Arranca el DarkRuntime dentro del proceso PyQt5. No escucha puertos, no usa
localhost, no es servidor. Se inicia desde ui_shell.py (toggle "autonomia")
o desde el comando de chat correspondiente.

ASAGI consume el estado via data/dark_factory_state.json (archivo local)
sincronizado con el enlace gist/ADB existente.
"""

from typing import Optional
from .autonomia.runtime import DarkRuntime
from .autonomia.capability import SharedCapability

_runtime: Optional[DarkRuntime] = None
_capability = SharedCapability()


def get_runtime(run_skill_cb=None, interval_ms=5000):
    global _runtime
    if _runtime is None:
        _runtime = DarkRuntime(
            run_skill_cb=run_skill_cb,
            interval_ms=interval_ms,
        )
    return _runtime


def get_capability():
    return _capability


def iniciar(run_skill_cb=None):
    rt = get_runtime(run_skill_cb=run_skill_cb)
    if run_skill_cb is not None and rt.agent is not None:
        rt.agent._run = run_skill_cb
    rt.iniciar()
    return rt.esta_activo()


def detener():
    rt = _runtime
    if rt is not None:
        rt.detener()
    return False


def esta_activo():
    return bool(_runtime is not None and _runtime.esta_activo())


def estado():
    if _runtime is None:
        return {"activo": False, "trabajos": 0, "ultimo": None}
    return _runtime.estado()
