# -*- coding: utf-8 -*-
"""ARIA - Mascota de escritorio (avatar chibi) flotando sobre el escritorio.

- Sin bordes, fondo transparente, siempre encima, no aparece en la barra de tareas.
- Arrástrala a donde quieras (recuerda la posición). Te mira cuando pasas el mouse.
- Doble clic: abre/oculta la ventana grande de ARIA. Clic derecho: menú.
- Lo que ARIA dice (respuestas, avisos de bots) sale en un globo junto a ella unos segundos.
- Si está hablando, un clic la calla.
- Estados: IDLE, THINK, TALK, LISTEN, REACT, MIRANDO (ojos hacia ventana observada + ojito en globo).
- Temas: "cyberpunk" (ARIA original), "aria" (Gran Sabia), "asagi" (Ninja hacker).
Todo en el mismo proceso Qt: sin servidores, sin dependencias nuevas.
"""

import json
import os
import time

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QApplication, QMenu, QWidget

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_POS = os.path.join(_DIR, "data", "mascota.json")
LADO = 160
ORO = QColor(255, 218, 19)
TINTA = QColor(16, 6, 12, 236)
PAPEL = QColor(240, 240, 248)

_ESTADO_MAP = {
    "reposo": "idle",
    "analitica": "idle",
    "curiosa": "react",
    "picara": "react",
    "pensando": "think",
    "hablando": "talk",
    "escuchando": "listen",
    "mirando": "mirando",
}


def _cargar_pos():
    try:
        with open(_POS, encoding="utf-8") as f:
            d = json.load(f)
        return int(d["x"]), int(d["y"])
    except Exception:
        return None


def _guardar_pos(x, y):
    try:
        os.makedirs(os.path.dirname(_POS), exist_ok=True)
        with open(_POS, "w", encoding="utf-8") as f:
            json.dump({"x": x, "y": y}, f)
    except Exception:
        pass


def recortar(texto, n=180):
    """Texto del globo: una sola idea, sin markdown. PURO."""
    t = " ".join((texto or "").replace("**", "").replace("`", "").split())
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


class Mascota(QWidget):
    def __init__(self, al_doble_clic=None, al_callar=None, al_cerrar=None, tema="aria"):
        super().__init__(
            None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.al_doble_clic, self.al_callar, self.al_cerrar = (
            al_doble_clic,
            al_callar,
            al_cerrar,
        )
        self._tema = tema
        self._globo = ""
        self._globo_hasta = 0.0
        self._estado = "idle"
        self._estado_hasta = 0.0
        self._t = 0.0
        self._arrastre = None
        self._movio = False

        # Chibi controller + sprite sheet
        self._ctrl = None
        self._sheet = None
        self._fx = None
        try:
            from chibi import (
                DEFAULT_STATES,
                ChibiController,
                ChibiState,
                EmocionFX,
                SpriteSheet,
            )

            self._ctrl = ChibiController()
            self._sheet = SpriteSheet(
                os.path.join(_DIR, "assets", "chibi", tema),
                LADO,
                LADO,
                tema_nombre=tema,
            )
            if self._ctrl is not None and getattr(self._sheet, "states", None):
                self._ctrl.cfg = self._sheet.states
            self._fx = EmocionFX()
            self._ChibiState = ChibiState
            # conectar señal repintar para actualizar widget
            self._ctrl.repintar.connect(self.update)
            self._tema = tema
        except Exception:
            self._ctrl = None
            self._sheet = None
            self._fx = None

        self._ajustar()
        p = _cargar_pos()
        if p:
            self.move(*p)
        else:
            g = QApplication.desktop().availableGeometry()
            self.move(g.right() - self.width() - 24, g.bottom() - self.height() - 24)
        self.setMouseTracking(True)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    # --- API
    def decir(self, texto, segundos=None):
        self._globo = recortar(texto)
        self._globo_hasta = time.time() + (
            segundos or max(4.0, min(12.0, len(self._globo) / 14.0))
        )
        self._ajustar()
        self.update()

    def set_estado(self, estado, durante_ms=None):
        if self._ctrl is None:
            return
        mapped = _ESTADO_MAP.get(estado, estado)
        try:
            st = self._ChibiState(mapped)
        except Exception:
            st = self._ChibiState.IDLE
        self._ctrl.set_estado(st)
        self._estado = mapped
        self._estado_hasta = time.time() + durante_ms / 1000.0 if durante_ms else 0.0
        self.update()

    # --- geometría: el globo crece hacia la izquierda, la cara queda fija abajo a la derecha
    def _medidas_globo(self):
        if not self._globo:
            return 0, 0
        fm = QFontMetrics(self._fuente())
        r = fm.boundingRect(0, 0, 230, 400, Qt.TextWordWrap, self._globo)
        return r.width() + 28, r.height() + 22

    def _fuente(self):
        f = QFont("JetBrains Mono")
        f.setPointSize(9)
        return f

    def _ajustar(self):
        gw, gh = self._medidas_globo()
        w, h = LADO + (gw + 8 if gw else 0), max(LADO, gh + 40) if gw else LADO
        if (w, h) != (self.width(), self.height()):
            der, abajo = self.x() + self.width(), self.y() + self.height()
            self.resize(w, h)
            if self.isVisible():
                self.move(der - w, abajo - h)

    def _tick(self):
        self._t += 0.033
        if self._globo and time.time() > self._globo_hasta:
            self._globo = ""
            self._ajustar()
        if self._estado_hasta and time.time() > self._estado_hasta:
            if self._ctrl is not None:
                self._ctrl.set_estado(self._ChibiState.IDLE)
            self._estado, self._estado_hasta = "idle", 0.0
        if self._ctrl is not None:
            try:
                self._ctrl.tick_idle()
            except Exception:
                pass
            self._ctrl.tick_anim()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        # colores por tema
        if self._tema == "asagi":
            TEMA_ORO = QColor(0xE2, 0xB0, 0x4A)  # oro asagi
            TEMA_TINTA = QColor(5, 11, 13, 240)  # noche
            TEMA_PAPEL = QColor(0xFF, 0xE8, 0xE8)  # piel clara
            TEMA_BORDE = QColor(0x3C, 0xC4, 0xC9, 180)  # asagi cian
        elif self._tema == "aria":
            TEMA_ORO = QColor(0xE6, 0xC3, 0x6A)  # oro aria
            TEMA_TINTA = QColor(7, 8, 15, 240)  # fondo aria
            TEMA_PAPEL = QColor(0xF0, 0xF0, 0xF2)  # porcelana
            TEMA_BORDE = QColor(0xA9, 0x9B, 0xFF, 180)  # lila
        else:  # cyberpunk
            TEMA_ORO = ORO
            TEMA_TINTA = TINTA
            TEMA_PAPEL = PAPEL
            TEMA_BORDE = QColor(56, 189, 248, 180)

        # área del chibi (abajo a la derecha)
        chibi_rect = QRectF(self.width() - LADO, self.height() - LADO, LADO, LADO)

        if self._ctrl is not None and self._sheet is not None:
            bob = (time.time() * 2) % 6.28
            bob = __import__("math").sin(bob) * (LADO * 0.01)
            dest = QRectF(chibi_rect.x(), chibi_rect.y() + bob, LADO, LADO)
            try:
                src = self._sheet.frame(self._ctrl.estado, self._ctrl.frame)
            except Exception:
                src = None
            if src is not None:
                p.drawPixmap(dest, self._sheet.pixmap, QRectF(src))
            if self._ctrl.estado != self._ChibiState.SLEEP:
                self._ojos_cursor(p, chibi_rect)
            if self._fx is not None:
                self._fx.dibujar(p, QRect(0, 0, self.width(), self.height()))
        else:
            # fallback: círculo temático
            p.setBrush(TEMA_ORO)
            p.setPen(Qt.NoPen)
            p.drawEllipse(chibi_rect.adjusted(40, 40, -40, -40))
            p.setPen(QPen(TEMA_ORO, 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(chibi_rect.adjusted(10, 10, -10, -10))

        # globo de texto
        if self._globo:
            gw, gh = self._medidas_globo()
            r = QRectF(0, max(0, self.height() - LADO / 2 - gh), gw, gh)
            path = QPainterPath()
            path.addRoundedRect(r, 12, 12)
            cola = QPainterPath()
            cola.moveTo(r.right() - 2, r.bottom() - 18)
            cola.lineTo(r.right() + 10, r.bottom() - 6)
            cola.lineTo(r.right() - 2, r.bottom() - 6)
            cola.closeSubpath()
            path = path.united(cola)
            p.setPen(QPen(TEMA_BORDE, 1))
            p.setBrush(TEMA_TINTA)
            p.drawPath(path)
            p.setPen(TEMA_PAPEL)
            p.setFont(self._fuente())
            p.drawText(r.adjusted(14, 11, -14, -11), Qt.TextWordWrap, self._globo)
        p.end()

    def _ojos_cursor(self, p, chibi_rect):
        s = LADO
        ex, ey = chibi_rect.x() + s / 2, chibi_rect.y() + s * 0.44
        c = self.mapFromGlobal(self.cursor().pos())
        dx = max(-1, min(1, (c.x() - ex) / (s * 0.5)))
        dy = max(-1, min(1, (c.y() - ey) / (s * 0.5)))
        p.setBrush(QColor(20, 30, 50))
        p.setPen(Qt.NoPen)
        for ox in (-s * 0.11, s * 0.11):
            p.drawEllipse(
                QPointF(ex + ox + dx * s * 0.015, ey + dy * s * 0.015),
                s * 0.02,
                s * 0.025,
            )

    # --- ratón
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._arrastre = e.globalPos() - self.frameGeometry().topLeft()
            self._movio = False

    def mouseMoveEvent(self, e):
        if self._arrastre is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._arrastre)
            self._movio = True

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._movio:
                _guardar_pos(self.x(), self.y())
            elif self.al_callar:
                self.al_callar()
            self._arrastre = None

    def mouseDoubleClickEvent(self, _e):
        if self.al_doble_clic:
            self.al_doble_clic()

    def contextMenuEvent(self, e):
        m = QMenu(self)
        m.setStyleSheet(
            "QMenu{background:#15070e;color:#f0f0f8;border:1px solid #ffda13;font:10pt 'JetBrains Mono';}"
            "QMenu::item:selected{background:rgba(255, 218, 19, 60);}"
        )
        a1 = m.addAction("Abrir ARIA")
        a2 = m.addAction("Callar")
        a3 = m.addAction("Ocultar mascota")
        r = m.exec_(e.globalPos())
        if r == a1 and self.al_doble_clic:
            self.al_doble_clic()
        elif r == a2 and self.al_callar:
            self.al_callar()
        elif r == a3:
            self.hide()
            if self.al_cerrar:
                self.al_cerrar()
