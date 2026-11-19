# -*- coding: utf-8 -*-
"""Dark Runtime: camino autonomo de act()/tick() dentro del proceso PyQt5.

No abre puertos, no usa localhost, no es servidor. Se impulsa con QTimer
y se integra en la UI de ARIA. Cada accion pasa por AutonomiaGuardia.
"""

import time

try:
    from PyQt5.QtCore import QTimer, QObject, pyqtSignal
    _QT = True
except Exception:  # pragma: no cover
    _QT = False

from .guardia import AutonomiaGuardia
from .scout import DarkScout
from .agent import DarkAgent


class DarkRuntime(QObject if _QT else object):
    """Motor de autonomia amplia.

    Senal `tick_hecho(dict)` se emite cada ciclo para que la UI lo muestre.
    """

    if _QT:
        tick_hecho = pyqtSignal(dict)

    def __init__(self, run_skill_cb=None, guardia=None, scout=None,
                 agent=None, interval_ms=5000):
        super().__init__() if _QT else None
        self.guardia = guardia or AutonomiaGuardia()
        self.scout = scout or DarkScout()
        self.agent = agent or DarkAgent(run_skill_cb=run_skill_cb)
        self.interval_ms = interval_ms
        self._activo = False
        self._timer = None
        self._ultimo_estado = {"activo": False, "trabajos": 0, "ultimo": None}

    # ---- control ----
    def iniciar(self):
        if self._activo:
            return
        self._activo = True
        if _QT:
            self._timer = QTimer(self)
            self._timer.setInterval(self.interval_ms)
            self._timer.timeout.connect(self.tick)
            self._timer.start()
        self._ultimo_estado["activo"] = True
        self._emit()

    def detener(self):
        self._activo = False
        if _QT and self._timer is not None:
            self._timer.stop()
            self._timer = None
        self._ultimo_estado["activo"] = False
        self._emit()

    def esta_activo(self):
        return self._activo

    # ---- camino autonomo (act/tick) ----
    def tick(self):
        """Un ciclo autonomo: scout -> agent -> guardia -> ejecutar."""
        if not self._activo:
            return
        try:
            trabajos = self.scout.escanear()
            elegido = self.agent.decidir(trabajos)
            resultado = {"ts": time.time(), "trabajos_encontrados": len(trabajos),
                         "ejecutado": None, "ok": None, "detalle": None}
            if elegido is not None:
                def _ejecutar():
                    return self.agent.ejecutar(elegido)[1]
                ok, res = self.guardia.guard(
                    skill_id=elegido.get("tipo", "desconocido"),
                    params=elegido,
                    ejecutar=_ejecutar,
                )
                resultado["ejecutado"] = elegido["id"]
                resultado["ok"] = ok
                resultado["detalle"] = res if isinstance(res, str) else str(res)
            else:
                resultado["ejecutado"] = None
                resultado["ok"] = True
                resultado["detalle"] = "sin trabajo pendiente"
            self._ultimo_estado = {
                "activo": True,
                "trabajos": len(trabajos),
                "ultimo": resultado,
            }
            self._emit()
        except Exception as e:
            self._ultimo_estado = {
                "activo": True,
                "error": str(e)[:200],
            }
            self._emit()

    def act(self, skill_id, params, ejecutar):
        """Ejecucion directa bajo guardia (llamada desde UI/comando)."""
        ok, res = self.guardia.guard(skill_id=skill_id, params=params,
                                     ejecutar=ejecutar)
        self._ultimo_estado = {
            "activo": self._activo,
            "trabajos": 0,
            "ultimo": {"ts": time.time(), "ejecutado": skill_id, "ok": ok,
                       "detalle": res if isinstance(res, str) else str(res)},
        }
        self._emit()
        return ok, res

    # ---- util ----
    def _emit(self):
        if _QT:
            try:
                self.tick_hecho.emit(dict(self._ultimo_estado))
            except Exception:
                pass

    def estado(self):
        return dict(self._ultimo_estado)
