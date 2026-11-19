# -*- coding: utf-8 -*-
"""Guardia de autonomia: envuelve cada accion autonoma con auditoria y registro."""

import time
import traceback

try:
    from auditoria import registrar as _registrar
except Exception:  # pragma: no cover - fallback si se importa fuera de ARIA_APP
    def _registrar(accion, detalle="", resultado="", autonomo=False, tipo="accion"):
        return {"accion": accion, "detalle": detalle, "resultado": resultado,
                "autonomo": autonomo, "tipo": tipo, "ts": time.time()}


class AutonomiaGuardia:
    """Ejecuta una accion bajo la guardia de autonomia.

    guard(skill_id, params, ejecutar) -> (ok, resultado | error)
    Siempre registra en auditoria con autonomo=True.
    """

    def __init__(self, auditoria_cb=None):
        self._cb = auditoria_cb or _registrar

    def guard(self, skill_id, params, ejecutar, tipo="autonomia"):
        detalle = str(params)[:300] if params is not None else ""
        t0 = time.time()
        try:
            if not callable(ejecutar):
                raise TypeError("ejecutar no es callable")
            resultado = ejecutar()
            dt = round((time.time() - t0) * 1000)
            self._cb(
                accion="run:%s" % skill_id,
                detalle=detalle,
                resultado="ok (%d ms)" % dt,
                autonomo=True,
                tipo=tipo,
            )
            return True, resultado
        except Exception as e:
            dt = round((time.time() - t0) * 1000)
            self._cb(
                accion="run:%s" % skill_id,
                detalle=detalle,
                resultado="error (%d ms): %s" % (dt, str(e)[:200]),
                autonomo=True,
                tipo="error",
            )
            return False, traceback.format_exc()
