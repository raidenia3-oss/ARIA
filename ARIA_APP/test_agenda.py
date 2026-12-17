# -*- coding: utf-8 -*-
"""Agenda visible + skills por area (2026-12-12): comandos/agenda.py (rutinas, bots,
enlace ASAGI), comandos/sistema.py (estado de la PC) y tarjeta AGENDA de la shell.
Todo puro/sin red: datos falsos inyectados; el shell es un doble minimo."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import comandos.agenda as ag
import comandos.sistema as sis


class _Entrada:
    def __init__(self):
        self.limpio = False

    def clear(self):
        self.limpio = True


class _ShellFalso:
    def __init__(self, responder=None):
        self.entrada = _Entrada()
        self.responder = responder
        self.lineas = []

    def _linea(self, texto, quien="aria"):
        self.lineas.append((quien, texto))


def test_hace_txt():
    assert ag.hace_txt(2) == "ahora mismo"
    assert ag.hace_txt(30) == "hace 30 s"
    assert ag.hace_txt(300) == "hace 5 min"
    assert ag.hace_txt(7200) == "hace 2 h"
    assert ag.hace_txt(90000) == "hace 1 d"
    assert ag.hace_txt(-50) == "ahora mismo"


def test_asagi_textos():
    ahora = 1_700_000_000
    archivo = {"ts": ahora - 300, "bateria": 80, "cargando": True, "pendientes": [{"texto": "x"}]}
    lan = {"wifi": True, "bluetooth": False, "ultimo": ahora - 60,
           "emparejado": {"nombre": "Celular de Daniel", "cuando": ahora - 7200}}
    corta = ag.linea_asagi(archivo, lan, ahora)
    assert corta.startswith("ASAGI") and "en linea" in corta and "80%" in corta, corta
    txt = ag.texto_asagi(archivo, lan, ahora)
    assert "Celular de Daniel" in txt and "wifi si" in txt and "hace 1 min" in txt, txt
    assert "cargando" in txt and "pendientes: 1" in txt, txt
    txt2 = ag.texto_asagi({}, None, ahora)
    assert "sin emparejar" in txt2 and "sin enlazar" in ag.linea_asagi({}, None, ahora), txt2


def test_agenda_textos():
    rutinas = {"abrir trabajo": {"pasos": ["a", "b"]}, "cerrar": {"pasos": ["c"]}}
    import time
    bots = [{"id": 1, "activo": True, "sig": int(time.time()) + 3600,
             "cuando": {"tipo": "diario", "valor": "09:00"},
             "accion": {"tipo": "aviso", "valor": "revisar correo"}}]
    txt = ag.texto_agenda(rutinas, bots)
    assert "abrir trabajo (2 pasos)" in txt and "Bots activos: 1" in txt, txt
    tj = ag.tarjeta_texto(rutinas, bots, {}, None)
    lin = tj.splitlines()
    assert lin[0] == "rutinas ensenadas: 2" and "bots: 1 activo" in lin[1], tj
    assert "ninguna todavia" in ag.texto_agenda({}, []).lower() or "ninguna" in ag.texto_agenda({}, [])
    assert "ninguno activo" in ag.texto_agenda({}, []), ag.texto_agenda({}, [])


def test_plugin_agenda_chat():
    sh = _ShellFalso(responder=lambda t: "")
    assert ag.manejar(sh, "agenda") is True
    assert sh.entrada.limpio and sh.lineas[-1][0] == "aria", sh.lineas
    assert "Rutinas" in sh.lineas[-1][1], sh.lineas
    sh2 = _ShellFalso(responder=lambda t: "")
    assert ag.manejar(sh2, "estado asagi") is True
    assert "ASAGI" in sh2.lineas[-1][1], sh2.lineas
    assert ag.manejar(_ShellFalso(), "cuentame un chiste") is False


def test_plugin_sistema_y_loader():
    assert sis.texto_estado(10, 40, 33.9, 200).startswith("PC: CPU 10%"), sis.texto_estado(10, 40, 33.9, 200)
    assert "s/d" in sis.texto_estado(None, None, None, None)
    sh = _ShellFalso()
    assert sis.manejar(sh, "estado pc") is True
    assert sh.lineas[-1][1].startswith("PC:"), sh.lineas
    assert sis.manejar(_ShellFalso(), "pon la radio") is False
    import comandos
    disp = comandos.disponibles()
    assert "agenda" in disp and "sistema" in disp, disp


def test_resumen_real_no_revienta():
    r = ag.resumen(responder=None)
    for k in ("rutinas", "bots_resumen", "tarjeta", "texto", "texto_asagi"):
        assert k in r, r.keys()
    assert "rutinas ensenadas" in r["tarjeta"], r["tarjeta"]
    assert "ASAGI" in r["texto_asagi"], r["texto_asagi"]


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
