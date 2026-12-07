# -*- coding: utf-8 -*-
"""Guardia de autonomia para autopiloto (dark factory).

Modo autopiloto: registra en auditoria pero NO bloquea cada accion.
Un solo permiso (toggle autonomia) habilita toda la sesion.
"""

import time
import traceback

try:
    from auditoria import registrar as _registrar  # type: ignore[import-not-found]
except Exception:  # pragma: no cover
    def _registrar(accion, detalle="", resultado="", autonomo=False, tipo="accion"):
        return {"accion": accion, "detalle": detalle, "resultado": resultado,
                "autonomo": autonomo, "tipo": tipo, "ts": time.time()}

# Acciones que el autopiloto puede ejecutar sin pedir confirmacion.
# Siempre locales, sin red, sin escribir fuera de data/.
AUTOPILOTO_PERMITIDO = {
    "proactive_nudge",
    "auditor",
    "sincroniza_memoria",
    "bitacora",
    "limpia_cuarentena",
    "revisa_pendientes",
}


class AutonomiaGuardia:
    def __init__(self, auditoria_cb=None, autopiloto=False):
        self._cb = auditoria_cb or _registrar
        self.autopiloto = bool(autopiloto)

    def set_autopiloto(self, si):
        self.autopiloto = bool(si)

    def esta_autopiloto(self):
        return self.autopiloto

    def guard(self, skill_id, params, ejecutar, tipo="autonomia"):
        """Ejecuta bajo guardia.

        - Si autopiloto está activo: ejecuta, registra, no pide permiso.
        - Si no: ejecuta también (la UI decide si bloquear antes de llamar).
        Siempre deja constancia en auditoria.
        """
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

    def puede_ejecutar_autopiloto(self, skill_id):
        """En autopiloto real, solo skills en la allowlist se ejecutan solas."""
        if not self.autopiloto:
            return False
        return skill_id in AUTOPILOTO_PERMITIDO
