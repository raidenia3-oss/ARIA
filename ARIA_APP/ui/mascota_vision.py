# -*- coding: utf-8 -*-
"""ARIA - Mascota que ve la pantalla (capa 1 y 2; capa 3 solo si Daniel la activa).

Capa 1 (siempre, sin modelo): UI Automation -> snapshot de la ventana activa cada ~4 s,
compara con cambio() de manos_pc. Solo observa, nunca toca.
Capa 2 (comentarios): decidir() pura dispara un comentario solo en eventos (cambio de app,
diálogo de error, >25 min en la misma ventana, build/test terminó). Máx 1 comentario c/2 min,
nunca repetir el mismo.
Privacidad: no mira banca/pagos (BANCA), campos clave, pantalla bloqueada ni la propia ARIA.
No guarda capturas ni textos de pantalla en disco ni recuerdos salvo "recuerda esto".
Indicador visible: estado "mirando". Apps bloqueadas en data/mascota_vision.json.
"""
import json
import os
import re
import time

from manos_pc import UIABackend, armar_snapshot, cambio, texto_snapshot, BANCA

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
_BLOQUEADAS = os.path.join(_DATA, "mascota_vision.json")

_INTERVALO_S = 4.0
_MIN_ENTRE_COMENTARIOS_S = 120.0
_MISMA_VENTANA_S = 25 * 60.0

_PALABRAS_ERROR = ("error", "no responde", "advertencia", "failed", "exception",
                   "falla", "falló", "fallo", "crash", "no se pudo")
_PALABRAS_BUILD = ("build", "passed", "failed", "error", "éxito", "exitoso",
                   "pruebas", "tests", "compil")


def _cargar_bloqueadas():
    try:
        with open(_BLOQUEADAS, encoding="utf-8") as f:
            d = json.load(f)
        return set(d.get("bloqueadas", []))
    except Exception:
        return set()


def _guardar_bloqueadas(bloqueadas):
    try:
        os.makedirs(_DATA, exist_ok=True)
        with open(_BLOQUEADAS, "w", encoding="utf-8") as f:
            json.dump({"bloqueadas": sorted(bloqueadas)}, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _texto_plano(snap):
    return texto_snapshot(snap or {}, maximo=60)


def _es_banca(ventana):
    if not ventana:
        return False
    hay = (ventana.get("titulo") or "") + " " + str(ventana.get("app") or "")
    return bool(BANCA.search(hay))


def _es_aria(ventana):
    if not ventana:
        return False
    hay = ((ventana.get("titulo") or "") + " " + str(ventana.get("app") or "")).lower()
    return ("aria" in hay) or ("aura" in hay)


def decidir(previo, actual, ahora, historial):
    """Pura. Devuelve None o {"texto": str, "segundos": float}.

    dispara solo en eventos:
      - cambio de app
      - diálogo de error / advertencia / fallo
      - >25 min en la misma ventana
      - build/test terminó (passed/failed/error en terminales/VS Code)
    """
    if not actual:
        return None
    app = actual.get("app", "") or ""
    win = actual.get("ventana", "") or ""
    texto = _texto_plano(actual).lower()

    # cambió de app
    if previo and previo.get("app") != app:
        return {"texto": "Pasaste a «%s»." % (app or win or "otra app"), "segundos": 5.0}

    # diálogo de error / advertencia
    for palabra in _PALABRAS_ERROR:
        if palabra in texto:
            return {"texto": "Veo un «%s» en «%s»." % (palabra, win or app), "segundos": 6.0}

    # >25 min en la misma ventana (sin historial previo de aviso para esta app)
    clave_app = app or win
    if clave_app and clave_app not in historial:
        if previo and previo.get("app") == app and previo.get("ventana") == win:
            t_previo = previo.get("ts", 0)
            if ahora - t_previo > _MISMA_VENTANA_S:
                historial.add(clave_app)
                return {"texto": "Llevas >25 min en «%s». ¿Necesitas algo?" % (win or app), "segundos": 6.0}

    # build/test terminó
    for palabra in _PALABRAS_BUILD:
        if palabra in texto:
            if palabra in ("passed", "éxito", "exitoso"):
                return {"texto": "Parece que pasó bien en «%s»." % (win or app), "segundos": 5.0}
            if palabra in ("failed", "error", "falla", "falló", "fallo", "crash"):
                return {"texto": "Veo un fallo en «%s». ¿Te ayudo?" % (win or app), "segundos": 6.0}
            break

    return None


class MascotaVision:
    """Orquesta la mirada de la mascota sobre la pantalla. No es QWidget."""

    def __init__(self, backend=None, decir_cb=None, set_estado_cb=None, data_dir=_DATA):
        self.backend = backend or UIABackend()
        self.decir_cb = decir_cb
        self.set_estado_cb = set_estado_cb
        self.data_dir = data_dir
        self._bloqueadas_path = os.path.join(data_dir, "mascota_vision.json")
        self.bloqueadas = _cargar_bloqueadas()
        self.activo = False
        self.continuo = False
        self.ultima_snap = None
        self.ultimo_comentario = 0.0
        self.historial = set()  # apps ya avisadas de ">25 min"
        self._timer = None

    # ---------- control ----------
    def iniciar(self):
        self.activo = True
        if self._timer is None:
            from PyQt5.QtCore import QTimer
            self._timer = QTimer()
            self._timer.setInterval(int(_INTERVALO_S * 1000))
            self._timer.timeout.connect(self._ciclo)
        self._timer.start()

    def detener(self):
        self.activo = False
        self.continuo = False
        if self._timer is not None:
            self._timer.stop()

    def activar_continuo(self, si):
        self.continuo = bool(si)

    def bloquear_app(self, nombre):
        n = (nombre or "").strip().lower()
        if n:
            self.bloqueadas.add(n)
            _guardar_bloqueadas(self.bloqueadas)

    def desbloquear_app(self, nombre):
        n = (nombre or "").strip().lower()
        if n in self.bloqueadas:
            self.bloqueadas.discard(n)
            _guardar_bloqueadas(self.bloqueadas)

    def esta_activa(self):
        return self.activo

    # ---------- ciclo de mirada ----------
    def _ciclo(self):
        if not self.activo:
            return
        # modo único: ya comentó, se apaga solo
        if not self.continuo and self.ultimo_comentario and time.time() - self.ultimo_comentario > 30:
            self.detener()
            return
        try:
            self._mirar_una_vez()
        except Exception:
            pass

    def _mirar_una_vez(self):
        ventana = self.backend.ventana_activa()
        if not ventana:
            return
        # privacidad
        if _es_banca(ventana):
            return
        if _es_aria(ventana):
            return
        app = str(ventana.get("app") or "").lower()
        if app in self.bloqueadas:
            return

        nodos = self.backend.nodos(ventana)
        snap, _mapa = armar_snapshot(ventana, nodos)

        ahora = time.time()
        if self.ultima_snap is not None and cambio(self.ultima_snap, snap):
            evento = decidir(self.ultima_snap, snap, ahora, self.historial)
            if evento and ahora - self.ultimo_comentario > _MIN_ENTRE_COMENTARIOS_S:
                self.ultimo_comentario = ahora
                if self.decir_cb:
                    try:
                        self.decir_cb(evento["texto"], evento.get("segundos", 6.0))
                    except Exception:
                        pass
                if self.set_estado_cb:
                    try:
                        self.set_estado_cb("mirando", 2000)
                    except Exception:
                        pass
        self.ultima_snap = snap
