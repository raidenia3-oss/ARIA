# -*- coding: utf-8 -*-
"""Mundo combinado (2026-12-12): PaginaMundo mezcla mapa_mundo + fondo vivo +
launcher/chat/SO + estado ARIA/ASAGI/bots dentro del escritorio de la shell."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mapa_mundo as mm
from ui.escritorio_ui import (
    ARIA_CASA,
    PaginaMundo,
    celdas_mundo,
    color_bioma,
    leyenda_mundo,
)


def test_color_bioma_estable():
    from ui.escritorio_ui import _PALETA_MUNDO

    c1 = color_bioma("Swamp")
    assert c1 == color_bioma("Swamp") and c1 in _PALETA_MUNDO, c1
    assert color_bioma("Unlimited Void") in _PALETA_MUNDO


def test_celdas_mundo_deterministas():
    c = celdas_mundo(0, 0, radio=2)
    assert len(c) == 25, len(c)
    assert (0, 0, mm.bioma_en(0, 0)) in c
    assert celdas_mundo(0, 0, radio=2) == c
    c2 = celdas_mundo(10, -3, radio=1)
    assert len(c2) == 9 and (10, -3, mm.bioma_en(10, -3)) in c2


def test_leyenda_mundo():
    ahora = 1_700_000_000
    txt = leyenda_mundo(
        {"ts": ahora - 60, "bateria": 55},
        {"activos": 2, "proximo": "avisar salir"},
        ahora,
    )
    assert txt.startswith("ARIA aqui (esta PC)"), txt
    assert "ASAGI" in txt and "55%" in txt and "bots: 2 activo(s)" in txt, txt
    assert "proximo: avisar salir" in txt, txt


def test_pagina_mundo_navega_y_refresca():
    from PyQt5.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    llamadas = []
    pag = PaginaMundo(
        decir=lambda t: None,
        responder=lambda t: "",
        al_chat=lambda: llamadas.append("chat"),
        al_apps=lambda: llamadas.append("apps"),
        al_fondo=lambda: llamadas.append("fondo"),
        al_so=lambda: llamadas.append("so"),
    )
    pag.show()
    for _ in range(10):
        app.processEvents()
    assert (pag.cx, pag.cy) == ARIA_CASA, (pag.cx, pag.cy)
    pag.mover(3, -2)
    assert (pag.cx, pag.cy) == (3, -2), (pag.cx, pag.cy)
    pag.ir_a(*ARIA_CASA)
    assert (pag.cx, pag.cy) == (0, 0)
    pag.refrescar()
    assert "ARIA aqui" in pag.pie.text(), pag.pie.text()
    pix = pag.canvas.grab()
    assert pix is not None and pix.width() > 0
    pag.al_apps()
    pag.al_chat()
    assert llamadas == ["apps", "chat"], llamadas
    pag.close()


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = 0
    for fn in fns:
        try:
            fn()
            print("  OK  %s" % fn.__name__)
            ok += 1
        except Exception:
            print("  FALLO %s" % fn.__name__)
            traceback.print_exc()
    print("\n%d/%d pruebas pasaron" % (ok, len(fns)))
    sys.exit(0 if ok == len(fns) else 1)
