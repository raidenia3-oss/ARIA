"""Carga plugins de comandos desde este paquete sin registro en ui_shell."""

from __future__ import annotations

import importlib
import pkgutil
import threading

_LOCK = threading.Lock()
_PLUGINS = None


def _cargar():
    global _PLUGINS
    if _PLUGINS is not None:
        return _PLUGINS
    with _LOCK:
        if _PLUGINS is None:
            plugins = []
            for item in sorted(pkgutil.iter_modules(__path__), key=lambda x: x.name):
                if item.name.startswith("_"):
                    continue
                try:
                    plugins.append(importlib.import_module(".%s" % item.name, __name__))
                except Exception:
                    continue
            _PLUGINS = tuple(plugins)
    return _PLUGINS


def disponibles():
    return tuple(
        getattr(plugin, "NOMBRE", plugin.__name__.rsplit(".", 1)[-1])
        for plugin in _cargar()
    )


def manejar(shell, texto):
    for plugin in _cargar():
        handler = getattr(plugin, "manejar", None)
        if not callable(handler):
            continue
        try:
            if handler(shell, texto):
                return True
        except Exception as exc:
            try:
                shell._linea(
                    "No pude ejecutar ese comando: %s" % str(exc)[:160], "aria"
                )
            except Exception:
                pass
            return True
    return False
