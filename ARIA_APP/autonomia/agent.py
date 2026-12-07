# -*- coding: utf-8 -*-
"""Agente autonomo de la dark factory.

Decide qué trabajo hacer a partir de lo que el scout encuentra, y delega la
ejecucion a la skill correspondiente (callback provisto por el runtime).
"""


class DarkAgent:
    def __init__(self, run_skill_cb=None):
        """run_skill_cb(skill_id, params) -> resultado. Si es None, solo propone."""
        self._run = run_skill_cb
        self.historial = []

    def decidir(self, trabajos):
        """Elige el siguiente trabajo a ejecutar. Retorna uno o None."""
        if not trabajos:
            return None
        # Estrategia simple: prioridad mas alta, mas reciente no hecha.
        pendientes = [t for t in trabajos if t["id"] not in self.historial[-50:]]
        if not pendientes:
            return None
        return pendientes[0]

    def ejecutar(self, trabajo):
        """Ejecuta un trabajo. Retorna (ok, resultado)."""
        tid = trabajo["id"]
        self.historial.append(tid)
        if len(self.historial) > 200:
            self.historial = self.historial[-200:]

        if self._run is None:
            return True, "propuesto (sin ejecutar): %s" % trabajo["descripcion"]

        tipo = trabajo.get("tipo", "")
        skill_id = self._mapear_skill(tipo)
        params = {
            "descripcion": trabajo["descripcion"],
            "origen": trabajo.get("origen", ""),
            "ruta": trabajo.get("ruta", ""),
        }
        try:
            resultado = self._run(skill_id, params)
            return True, resultado
        except Exception as e:
            return False, str(e)

    def _mapear_skill(self, tipo):
        mapeo = {
            "pendiente": "proactive_nudge",
            "revision_cuarentena": "auditor",
            "revision_codigo": "auditor",
        }
        return mapeo.get(tipo, "proactive_nudge")
