# -*- coding: utf-8 -*-
"""ARIA Mascota Enhanced — Dynamic Island Windows + Personalidades ASAGI/ARIA.

Novedades:
- Dynamic Island estilo Windows: barra superior interactiva con estado, micrófono, cámara, notificaciones
- Personalidades: ASAGI (ninja hacker protector) / ARIA (sabia evolutiva cercana) / CYBERPUNK
- Transiciones suaves entre estados, micro-animaciones
- Integración con voice/wake word: indicador visual de escucha
- Notificaciones apiladas, historial reciente
- Atajos globales: Win+Shift+A (mostrar/ocultar), Win+Shift+M (micrófono)
- Modo compacto/expandido
"""
import json
import os
import time
import math
from typing import Dict, Any, List, Optional

from PyQt5.QtCore import (QPoint, QPointF, QRect, QRectF, Qt, QTimer,
                          QPropertyAnimation, QEasingCurve, pyqtProperty, QSize)
from PyQt5.QtGui import (QColor, QFont, QFontMetrics, QPainter, QPainterPath,
                         QPen, QPixmap, QBrush, QLinearGradient)
from PyQt5.QtWidgets import (QApplication, QMenu, QWidget, QGraphicsOpacityEffect)

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_POS_FILE = os.path.join(_DIR, "data", "mascota.json")
HISTORIAL_FILE = os.path.join(_DIR, "data", "mascota_historial.json")

LADO = 180
ISLA_ALTO = 44
ISLA_MARGEN = 12

# Paleta fija del proyecto
COLORES = {
    "fondo": QColor(0x08, 0x04, 0x08),
    "oro": QColor(0xFF, 0xDA, 0x13),
    "carmesí": QColor(0xDC, 0x14, 0x3C),
    "crema": QColor(0xF0, 0xF0, 0xF8),
    "tinta": QColor(0x10, 0x06, 0x0C),
}

PERSONALIDADES = {
    "asagi": {
        "nombre": "ASAGI",
        "descripcion": "Ninja hacker protector — competente, juguetona, reservada, técnica",
        "colores": {
            "primario": QColor(0x1A, 0x0A, 0x1A),      # negro profundo
            "acento": QColor(0xFF, 0x33, 0x88),        # rosa magenta
            "secundario": QColor(0x00, 0xE5, 0xFF),    # cian eléctrico
            "ojos_izq": QColor(0xFF, 0x00, 0x44),      # rojo heterocromía
            "ojos_der": QColor(0xFF, 0xD7, 0x00),      # dorado
            "globo_fondo": QColor(0x0A, 0x00, 0x0A, 230),
            "globo_texto": QColor(0xFF, 0xE8, 0xF0),
            "globo_borde": QColor(0xFF, 0x33, 0x88, 180),
        },
        "rasgos": ["protectora", "analítica", "sarcástica_leve", "leal"],
        "frases_idle": ["Sistema estable.", "Monitoreando...", "Todo bajo control."],
    },
    "aria": {
        "nombre": "ARIA",
        "descripcion": "Sabia evolutiva cercana — analítica, curiosa, directa, adorable",
        "colores": {
            "primario": QColor(0x0A, 0x08, 0x10),      # azul noche
            "acento": QColor(0xA9, 0x9B, 0xFF),        # lila suave
            "secundario": QColor(0xE6, 0xC3, 0x6A),    # oro cálido
            "ojos_izq": QColor(0xE6, 0xC3, 0x6A),      # dorado
            "ojos_der": QColor(0x10, 0x08, 0x18),      # negro hexagonal
            "globo_fondo": QColor(0x08, 0x06, 0x10, 230),
            "globo_texto": QColor(0xF0, 0xF0, 0xF8),
            "globo_borde": QColor(0xA9, 0x9B, 0xFF, 180),
        },
        "rasgos": ["analítica", "curiosa", "cercana", "evolutiva"],
        "frases_idle": ["Pensando...", "Aprendiendo.", "Lista."],
    },
    "cyberpunk": {
        "nombre": "CYBERPUNK",
        "descripcion": "Modo original ARIA — neón, técnico, futurista",
        "colores": {
            "primario": QColor(0x08, 0x04, 0x08),
            "acento": QColor(0x38, 0xBD, 0xF8),        # cian neón
            "secundario": QColor(0xFF, 0xDA, 0x13),    # oro
            "ojos_izq": QColor(0x38, 0xBD, 0xF8),
            "ojos_der": QColor(0xFF, 0xDA, 0x13),
            "globo_fondo": QColor(0x10, 0x06, 0x0C, 230),
            "globo_texto": QColor(0xF0, 0xF0, 0xF8),
            "globo_borde": QColor(0x38, 0xBD, 0xF8, 180),
        },
        "rasgos": ["técnico", "futurista", "directo"],
        "frases_idle": ["Sistema online.", "Esperando input.", "Neural link activo."],
    },
}

ESTADOS = ["idle", "think", "talk", "listen", "react", "sleep", "mirando"]

_ESTADO_MAP = {
    "reposo": "idle", "analitica": "idle", "curiosa": "react", "picara": "react",
    "pensando": "think", "hablando": "talk", "escuchando": "listen",
    "mirando": "mirando", "durmiendo": "sleep",
}


def _cargar_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _guardar_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _cargar_pos():
    return _cargar_json(_POS_FILE, None)


def _guardar_pos(x, y):
    _guardar_json(_POS_FILE, {"x": int(x), "y": int(y)})


def _cargar_historial():
    return _cargar_json(HISTORIAL_FILE, [])


def _guardar_historial(msg: str, tipo: str = "info"):
    hist = _cargar_historial()
    hist.append({"ts": time.time(), "msg": msg, "tipo": tipo})
    _guardar_json(HISTORIAL_FILE, hist[-100:])


def recortar(texto, n=200):
    t = " ".join((texto or "").replace("**", "").replace("`", "").split())
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


class MascotaEnhanced(QWidget):
    def __init__(self, al_doble_clic=None, al_callar=None, al_cerrar=None,
                 al_mic_toggle=None, al_cam_toggle=None, tema="aria"):
        super().__init__(
            None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_NoSystemBackground)

        self.al_doble_clic = al_doble_clic
        self.al_callar = al_callar
        self.al_cerrar = al_cerrar
        self.al_mic_toggle = al_mic_toggle
        self.al_cam_toggle = al_cam_toggle

        self._tema_nombre = tema
        self._pers = PERSONALIDADES.get(tema, PERSONALIDADES["aria"])
        self._col = self._pers["colores"]

        # Estado
        self._estado = "idle"
        self._estado_hasta = 0.0
        self._t = 0.0
        self._arrastre = None
        self._movio = False

        # Globo
        self._globo = ""
        self._globo_hasta = 0.0
        self._globo_anim = 0.0  # 0->1 aparición

        # Dynamic Island
        self._isla_expandida = False
        self._isla_anim = 0.0  # 0 compacto, 1 expandido
        self._mic_activo = False
        self._cam_activa = False
        self._notificaciones: List[Dict] = []
        self._notif_anim = 0.0

        # Chibi
        self._ctrl = None
        self._sheet = None
        self._ChibiState = None
        self._fx = None
        self._cargar_chibi()

        # Animaciones
        self._anim_entrada = QPropertyAnimation(self, b"windowOpacity")
        self._anim_entrada.setDuration(300)
        self._anim_entrada.setEasingCurve(QEasingCurve.OutCubic)

        self._anim_isla = QPropertyAnimation(self, b"isla_progreso")
        self._anim_isla.setDuration(250)
        self._anim_isla.setEasingCurve(QEasingCurve.OutCubic)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)  # ~60fps suave

        self._init_geom()
        self._restaurar_pos()
        self.setMouseTracking(True)
        self.show()

    # --- Propiedades animadas ---
    def _get_isla_progreso(self): return self._isla_anim
    def _set_isla_progreso(self, v):
        self._isla_anim = max(0.0, min(1.0, v))
        self.update()
    isla_progreso = pyqtProperty(float, _get_isla_progreso, _set_isla_progreso)

    def _cargar_chibi(self):
        try:
            from chibi import (DEFAULT_STATES, ChibiController, ChibiState,
                              EmocionFX, SpriteSheet)
            self._ctrl = ChibiController()
            self._sheet = SpriteSheet(
                os.path.join(_DIR, "assets", "chibi", self._tema_nombre),
                LADO, LADO, tema_nombre=self._tema_nombre
            )
            self._fx = EmocionFX()
            self._ChibiState = ChibiState
        except Exception:
            self._ctrl = None

    def _init_geom(self):
        # Tamaño base: chibi + isla
        self.resize(LADO + 20, LADO + ISLA_ALTO + 20)
        self._compact_h = LADO + ISLA_ALTO + 20
        self._expand_h = self._compact_h + 220  # espacio para notificaciones/historial

    def _restaurar_pos(self):
        p = _cargar_pos()
        if p:
            self.move(p["x"], p["y"])
        else:
            g = QApplication.desktop().availableGeometry()
            self.move(g.right() - self.width() - 24, g.bottom() - self.height() - 24)

    # --- API Pública ---
    def decir(self, texto, segundos=None, tipo="info"):
        """Muestra globo + añade a historial/notificaciones."""
        self._globo = recortar(texto)
        self._globo_hasta = time.time() + (segundos or max(3.0, min(15.0, len(self._globo) / 12.0)))
        self._globo_anim = 0.0
        _guardar_historial(texto, tipo)
        self._notificaciones.append({"texto": texto, "tipo": tipo, "ts": time.time(), "anim": 0.0})
        if len(self._notificaciones) > 5:
            self._notificaciones.pop(0)
        self._expandir_isla()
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
        # Isla refleja estado
        if mapped == "listen":
            self._mic_activo = True
        elif mapped == "talk":
            self._mic_activo = False
        self.update()

    def set_mic(self, activo: bool):
        self._mic_activo = activo
        self._expandir_isla()
        self.update()

    def set_cam(self, activa: bool):
        self._cam_activa = activa
        self.update()

    def toggle_mic(self):
        if self.al_mic_toggle:
            self.al_mic_toggle()
        self._mic_activo = not self._mic_activo
        self._expandir_isla()
        self.update()

    def toggle_cam(self):
        if self.al_cam_toggle:
            self.al_cam_toggle()
        self._cam_activa = not self._cam_activa
        self.update()

    def _expandir_isla(self):
        if not self._isla_expandida:
            self._isla_expandida = True
            self._anim_isla.setStartValue(0.0)
            self._anim_isla.setEndValue(1.0)
            self._anim_isla.start()

    def _contraer_isla(self):
        if self._isla_expandida and not self._globo and not self._notificaciones:
            self._isla_expandida = False
            self._anim_isla.setStartValue(1.0)
            self._anim_isla.setEndValue(0.0)
            self._anim_isla.start()

    # --- Loop ---
    def _tick(self):
        self._t += 0.016
        ahora = time.time()

        # Globo
        if self._globo and ahora > self._globo_hasta:
            self._globo = ""
            self._globo_anim = 0.0
            self._contraer_isla()
        elif self._globo:
            self._globo_anim = min(1.0, self._globo_anim + 0.08)

        # Estado temporal
        if self._estado_hasta and ahora > self._estado_hasta:
            if self._ctrl is not None:
                self._ctrl.set_estado(self._ChibiState.IDLE)
            self._estado, self._estado_hasta = "idle", 0.0
            self._mic_activo = False

        # Notificaciones
        for n in self._notificaciones:
            n["anim"] = min(1.0, n.get("anim", 0.0) + 0.05)
        self._notificaciones = [n for n in self._notificaciones if ahora - n["ts"] < 10]

        # Chibi
        if self._ctrl is not None:
            self._ctrl.tick_anim()

        self.update()

    # --- Pintado ---
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)

        w, h = self.width(), self.height()
        chibi_rect = QRectF(w - LADO - 10, h - LADO - 10, LADO, LADO)

        # 1. Dynamic Island (arriba, centrada)
        self._pintar_isla(p, w, h)

        # 2. Chibi
        if self._ctrl is not None and self._sheet is not None:
            bob = math.sin(self._t * 2) * (LADO * 0.012)
            dest = QRectF(chibi_rect.x(), chibi_rect.y() + bob, LADO, LADO)
            src = self._sheet.frame(self._ctrl.estado, self._ctrl.frame)
            p.drawPixmap(dest, self._sheet.pixmap, QRectF(src))
            if self._ctrl.estado != self._ChibiState.SLEEP:
                self._pintar_ojos_personalidad(p, chibi_rect)
            if self._fx is not None:
                self._fx.dibujar(p, QRect(0, 0, w, h))
        else:
            self._pintar_fallback_chibi(p, chibi_rect)

        # 3. Globo de texto (sale de la boca del chibi hacia la izquierda)
        if self._globo:
            self._pintar_globo(p, chibi_rect)

        # 4. Notificaciones (debajo de la isla, apiladas)
        self._pintar_notificaciones(p, w, h)

        p.end()

    def _pintar_isla(self, p: QPainter, w: int, h: int):
        """Barra Dynamic Island estilo Windows en la parte superior."""
        isla_y = 10 + (1 - self._isla_anim) * 0  # siempre visible
        isla_w = min(w - 24, 420 + 180 * self._isla_anim)
        isla_x = (w - isla_w) / 2
        isla_h = ISLA_ALTO + 120 * self._isla_anim

        # Fondo isla con gradiente
        path = QPainterPath()
        path.addRoundedRect(QRectF(isla_x, isla_y, isla_w, isla_h), 18, 18)

        grad = QLinearGradient(isla_x, isla_y, isla_x, isla_y + isla_h)
        grad.setColorAt(0, QColor(self._col["primario"]))
        grad.setColorAt(1, QColor(self._col["primario"].red(), self._col["primario"].green(),
                                   self._col["primario"].blue(), 200))
        p.setBrush(grad)
        p.setPen(QPen(self._col["acento"], 1.5))
        p.drawPath(path)

        # Contenido isla
        fm = QFont("JetBrains Mono")
        fm.setPointSize(9)

        # Lado izq: nombre + estado
        p.setFont(fm)
        p.setPen(self._col["acento"])
        p.drawText(QRectF(isla_x + 16, isla_y + 8, 180, 20), Qt.AlignLeft,
                   f"{self._pers['nombre']}  ●  {self._estado.upper()}")

        # Centro: micrófono / cámara
        cx = isla_x + isla_w / 2
        cy = isla_y + ISLA_ALTO / 2
        if self._mic_activo:
            p.setBrush(self._col["carmesí"])
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx - 30, cy), 8, 8)
            p.setPen(self._col["crema"])
            p.drawText(QRectF(cx - 60, isla_y + 2, 55, 20), Qt.AlignRight, "MIC")
        if self._cam_activa:
            p.setBrush(self._col["acento"])
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx + 30, cy), 8, 8)
            p.setPen(self._col["crema"])
            p.drawText(QRectF(cx + 35, isla_y + 2, 55, 20), Qt.AlignLeft, "CAM")

        # Lado der: hora (12h)
        from datetime import datetime
        hora = datetime.now().strftime("%I:%M %p").lstrip("0")
        p.setPen(self._col["secundario"])
        p.drawText(QRectF(isla_x + isla_w - 80, isla_y + 8, 70, 20), Qt.AlignRight, hora)

        # Expandido: historial reciente
        if self._isla_anim > 0.3:
            self._pintar_historial_isla(p, isla_x, isla_y + ISLA_ALTO + 4, isla_w - 16, isla_h - ISLA_ALTO - 12)

    def _pintar_historial_isla(self, p: QPainter, x: float, y: float, w: float, h: float):
        hist = _cargar_historial()[-6:]
        fm = QFont("JetBrains Mono")
        fm.setPointSize(8)
        p.setFont(fm)
        yy = y
        for item in reversed(hist):
            if yy > y + h - 18:
                break
            color = self._col["acento"] if item.get("tipo") == "info" else self._col["carmesí"]
            p.setPen(color)
            p.drawText(QRectF(x + 4, yy, w - 8, 18), Qt.AlignLeft,
                       f"[{time.strftime('%H:%M', time.localtime(item['ts']))}] {recortar(item['msg'], 60)}")
            yy += 18

    def _pintar_fallback_chibi(self, p: QPainter, rect: QRectF):
        p.setBrush(self._col["acento"])
        p.setPen(Qt.NoPen)
        p.drawEllipse(rect.adjusted(40, 40, -40, -40))
        p.setPen(QPen(self._col["acento"], 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(rect.adjusted(10, 10, -10, -10))

    def _pintar_ojos_personalidad(self, p: QPainter, chibi_rect: QRectF):
        """Ojos con heterocromía según personalidad + seguimiento cursor."""
        s = LADO
        ex, ey = chibi_rect.x() + s / 2, chibi_rect.y() + s * 0.42
        c = self.mapFromGlobal(self.cursor().pos())
        dx = max(-1, min(1, (c.x() - ex) / (s * 0.5)))
        dy = max(-1, min(1, (c.y() - ey) / (s * 0.5)))

        ojo_r = s * 0.022
        for i, ox in enumerate((-s * 0.12, s * 0.12)):
            color = self._col["ojos_izq"] if i == 0 else self._col["ojos_der"]
            p.setBrush(color)
            p.setPen(Qt.NoPen)
            p.drawEllipse(
                QPointF(ex + ox + dx * s * 0.018, ey + dy * s * 0.018),
                ojo_r, ojo_r * 1.3
            )
            # Brillo
            p.setBrush(QColor(255, 255, 255, 80))
            p.drawEllipse(
                QPointF(ex + ox + dx * s * 0.018 - ojo_r * 0.3,
                       ey + dy * s * 0.018 - ojo_r * 0.3),
                ojo_r * 0.35, ojo_r * 0.35
            )

    def _pintar_globo(self, p: QPainter, chibi_rect: QRectF):
        fm = QFont("JetBrains Mono")
        fm.setPointSize(9)
        p.setFont(fm)
        r = fm.boundingRect(0, 0, 260, 400, Qt.TextWordWrap, self._globo)
        gw, gh = r.width() + 28, r.height() + 22

        # Posición: sale de la boca del chibi hacia la izquierda
        boca_x = chibi_rect.x() + LADO * 0.5
        boca_y = chibi_rect.y() + LADO * 0.72
        gx = boca_x - gw - 8
        gy = boca_y - gh / 2

        # Clamp a pantalla
        gx = max(8, min(gx, self.width() - gw - 8))
        gy = max(8, min(gy, self.height() - gh - 8))

        path = QPainterPath()
        rpath = QRectF(gx, gy, gw, gh)
        path.addRoundedRect(rpath, 14, 14)
        # Cola hacia el chibi
        cola = QPainterPath()
        cola.moveTo(gx + gw - 4, gy + gh * 0.55)
        cola.lineTo(boca_x - 2, boca_y)
        cola.lineTo(gx + gw - 4, gy + gh * 0.45)
        cola.closeSubpath()
        path = path.united(cola)

        # Animación entrada
        if self._globo_anim < 1.0:
            p.setOpacity(self._globo_anim)

        p.setPen(QPen(self._col["globo_borde"], 1))
        p.setBrush(self._col["globo_fondo"])
        p.drawPath(path)
        p.setPen(self._col["globo_texto"])
        p.drawText(rpath.adjusted(14, 11, -14, -11), Qt.TextWordWrap, self._globo)

    def _pintar_notificaciones(self, p: QPainter, w: int, h: int):
        if not self._notificaciones:
            return
        fm = QFont("JetBrains Mono")
        fm.setPointSize(8)
        p.setFont(fm)
        y_base = 10 + ISLA_ALTO + 120 * self._isla_anim + 8
        for n in self._notificaciones:
            alpha = n.get("anim", 1.0)
            p.setOpacity(alpha)
            color = self._col["acento"] if n.get("tipo") == "info" else self._col["carmesí"]
            p.setPen(color)
            p.drawText(QRectF(16, y_base, w - 32, 20), Qt.AlignLeft,
                       recortar(n["texto"], 70))
            y_base += 20
        p.setOpacity(1.0)

    # --- Ratón / Teclado ---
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
        m.setStyleSheet(f"""
            QMenu{{background:{self._col['primario'].name()};color:{self._col['globo_texto'].name()};
                   border:1px solid {self._col['acento'].name()};font:10pt 'JetBrains Mono';}}
            QMenu::item:selected{{background:{self._col['acento'].name()}80;}}
        """)
        a1 = m.addAction("Abrir ARIA")
        a2 = m.addAction("Micrófono " + ("ON" if self._mic_activo else "OFF"))
        a3 = m.addAction("Cámara " + ("ON" if self._cam_activa else "OFF"))
        a4 = m.addAction("Cambiar personalidad")
        a5 = m.addAction("Ocultar")
        r = m.exec_(e.globalPos())
        if r == a1 and self.al_doble_clic:
            self.al_doble_clic()
        elif r == a2:
            self.toggle_mic()
        elif r == a3:
            self.toggle_cam()
        elif r == a4:
            self._cambiar_personalidad()
        elif r == a5:
            self.hide()
            if self.al_cerrar:
                self.al_cerrar()

    def _cambiar_personalidad(self):
        temas = list(PERSONALIDADES.keys())
        idx = (temas.index(self._tema_nombre) + 1) % len(temas)
        self._tema_nombre = temas[idx]
        self._pers = PERSONALIDADES[self._tema_nombre]
        self._col = self._pers["colores"]
        self._cargar_chibi()
        self.decir(f"Personalidad: {self._pers['nombre']} — {self._pers['descripcion']}", 5)

    def keyPressEvent(self, e):
        # Win+Shift+M = mic, Win+Shift+C = cam (aprox con Meta+Shift)
        if e.modifiers() == (Qt.MetaModifier | Qt.ShiftModifier):
            if e.key() == Qt.Key_M:
                self.toggle_mic()
            elif e.key() == Qt.Key_C:
                self.toggle_cam()
            elif e.key() == Qt.Key_A:
                if self.al_doble_clic:
                    self.al_doble_clic()


def crear_mascota(**kwargs) -> MascotaEnhanced:
    """Factory para ui_shell.py"""
    return MascotaEnhanced(**kwargs)


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    m = MascotaEnhanced(tema="asagi")
    m.decir("ASAGI lista. Sistema protegido.", 4)
    m.set_estado("listen")
    sys.exit(app.exec_())