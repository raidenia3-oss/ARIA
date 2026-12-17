# -*- coding: utf-8 -*-
"""Extensiones 2026-12-12: actualizaciones (revisar/estado), autodiagnostico por areas
y cableado del chat («actualízate» / «estado de actualización»). Sin red: get falso."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import aria_actualizador as au


def _get_falso(manifest):
    def get(url, timeout=15):
        if url.endswith("manifest.json"):
            return json.dumps(manifest).encode("utf-8")
        return b""
    return get


def test_revisar_detecta_sin_escribir():
    d = tempfile.mkdtemp()
    def w(nombre, contenido):
        with open(os.path.join(d, nombre), "wb") as f:
            f.write(contenido.encode())
    w("igual.txt", "A")
    w("viejo.txt", "VIEJO")
    w("tuyo.txt", "MIO")
    man = {"archivos": {
        "igual.txt": {"sha256": au.sha(b"A"), "previos": []},
        "nuevo.txt": {"sha256": au.sha(b"N"), "previos": []},
        "viejo.txt": {"sha256": au.sha(b"NUEVO"), "previos": []},
        "tuyo.txt": {"sha256": au.sha(b"REMOTO"), "previos": []},
    }}
    ruta_e = os.path.join(d, "estado.json")
    with open(ruta_e, "w", encoding="utf-8") as f:
        json.dump({"instalados": {
            "viejo.txt": au.sha(b"VIEJO"),
            "tuyo.txt": au.sha(b"OTRO"),
        }, "ultima": 0, "log": []}, f)
    r = au.revisar(base=d, get=_get_falso(man), raw="x/", estado_ruta=ruta_e)
    assert r["instalados"] == ["nuevo.txt"], r
    assert r["actualizados"] == ["viejo.txt"], r
    assert r["conflictos"] == ["tuyo.txt"], r
    assert not r["errores"], r
    # dry-run: nada se escribo
    assert open(os.path.join(d, "viejo.txt"), encoding="utf-8").read() == "VIEJO"
    assert not os.path.exists(os.path.join(d, "nuevo.txt"))
    txt_dry = au.resumen(r, dry=True)
    assert "por instalar" in txt_dry and "por actualizar" in txt_dry, txt_dry
    assert "instalé" in au.resumen(r), au.resumen(r)


def test_revisar_sin_manifiesto():
    def get(url, timeout=15):
        raise OSError("sin red")
    r = au.revisar(base=tempfile.mkdtemp(), get=get, raw="x/", estado_ruta=os.path.join(tempfile.mkdtemp(), "e.json"))
    assert r["errores"] and "sin manifiesto" in r["errores"][0]
    assert "No pude buscar" in au.resumen(r, dry=True)


def test_estado_texto_puro():
    e = {"ultima": 1000, "conflictos": ["a.py", "b.py"],
         "log": [{"t": 1, "i": ["x"], "a": [], "c": []}]}
    txt = au.estado_texto(e, ahora=1000 + 7200)
    assert "hace 2.0 h" in txt, txt
    assert "2 archivo(s)" in txt, txt
    assert "1 instalado(s), 0 actualizado(s)" in txt, txt
    assert "Aún no revisé" in au.estado_texto({"ultima": 0, "conflictos": [], "log": []}, ahora=5000)


def test_autodiagnostico_areas_nuevas():
    import autodiagnostico as ad
    nombres = [n for n, _ in ad._CHEQUEOS]
    assert "actualizaciones" in nombres and "enlace_asagi" in nombres
    nuevos = [(n, f) for n, f in ad._CHEQUEOS if n in ("actualizaciones", "enlace_asagi")]
    rep = ad._evaluar(nuevos)
    assert all(r["detalle"] for r in rep), rep
    act = [r for r in rep if r["nombre"] == "actualizaciones"][0]
    assert act["ok"], rep


def test_chat_actualizaciones_cableado():
    import aria_va_core as vc
    brain = object.__new__(vc.LocalAIBrain)
    orig_et, orig_rv, orig_ac = au.estado_texto, au.revisar, au.actualizar
    llamadas = []
    try:
        au.estado_texto = lambda e=None, ahora=None: "ESTADO-FAKE"
        assert brain._fast_reply("cuál es el estado de actualización") == "ESTADO-FAKE"
        au.estado_texto = orig_et
        au.revisar = lambda **k: {"instalados": [], "actualizados": [], "conflictos": [], "errores": [], "reiniciar": False}
        r = brain._fast_reply("actualízate")
        assert "al día" in r, r
        au.revisar = lambda **k: {"instalados": ["nuevo.py"], "actualizados": ["viejo.py"], "conflictos": [], "errores": [], "reiniciar": True}
        au.actualizar = lambda *a, **k: llamadas.append(True)
        r2 = brain._fast_reply("actualízate")
        assert "1 nuevo(s) y 1 actualizado(s)" in r2, r2
    finally:
        au.estado_texto, au.revisar, au.actualizar = orig_et, orig_rv, orig_ac
    import time as _t
    _t.sleep(0.5)
    assert llamadas, "actualizar debió lanzarse en segundo plano"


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
