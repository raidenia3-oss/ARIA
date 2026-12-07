# -*- coding: utf-8 -*-
"""ARIA - Voz local offline con Piper (sin internet tras bajar la voz, sin servidores).

Piper sintetiza en proceso. La voz (modelo .onnx) se baja UNA vez (urllib, salida)
y luego funciona 100% offline. Reproduce con winsound en Windows.

Voces por personaje y rol:
  ARIA (Ciel/Gran Sabio/Rafael + Echidna + Iroha Kohinata):
    - es_ES-davefx-medium   -> Ciel/Gran Sabio (analitica, clara, control freak)
    - es_ES-patrona-medium  -> Echidna (curiosa, perspicaz, verdades incomodas)
    - es_ES-faby-medium     -> Iroha Kohinata (juguetona y picara)
  ASAGI (Lieselotte Sherlock + Asagi Aiba + Levi Kazama):
    - es_ES-davefx-medium   -> Lieselotte Sherlock (detective, deductiva, seria)
    - es_ES-patrona-medium  -> Asagi Aiba (leal, companera cercana)
    - es_ES-faby-medium     -> Levi Kazama (alegre, juguetona, vibrante)

Los modelos se bajan de Hugging Face (rhasspy/piper-voices) y se guardan en
ARIA_APP/data/voz/. Se puede forzar un modelo con ARIA_VOZ_MODELO o
ARIA_VOZ_MODELO_<PERSONAJE>_<ROL>.
"""
import os
import wave
import urllib.request

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "voz")
_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/es/es_ES/"
_voz = None
_voz_actual = None

# Modelos por personaje/rol. Clave: (personaje, rol) -> nombre de carpeta en HF.
_MODELOS_POR_PERSONAJE = {
    ("aria", "ciel"): "davefx/medium",
    ("aria", "gran_sabio"): "davefx/medium",
    ("aria", "raphael"): "davefx/medium",
    ("aria", "echidna"): "patrona/medium",
    ("aria", "iroha"): "faby/medium",
    ("aria", "default"): "davefx/medium",
    ("asagi", "lieselotte"): "davefx/medium",
    ("asagi", "asagi_aiba"): "patrona/medium",
    ("asagi", "levi_kazama"): "faby/medium",
    ("asagi", "default"): "davefx/medium",
}


def disponible():
    try:
        import piper  # noqa
        return True
    except Exception:
        return False


def _ruta(modelo, ext):
    return os.path.join(_DIR, modelo.replace("/", "_") + ext)


def _modelo_para(personaje, rol):
    """Devuelve (carpeta_hf, nombre_archivo_base) para el personaje/rol."""
    clave = (personaje.lower(), rol.lower())
    carpeta = _MODELOS_POR_PERSONAJE.get(clave, _MODELOS_POR_PERSONAJE[("aria", "default")])
    nombre = carpeta.split("/")[-1]  # 'medium' -> es_ES-<carpeta>-medium.onnx
    return carpeta, nombre


def _asegurar_modelo(personaje="aria", rol="default"):
    os.makedirs(_DIR, exist_ok=True)
    carpeta, nombre = _modelo_para(personaje, rol)
    # nombre completo del modelo en HF: es_ES-davefx/medium -> es_ES-davefx-medium.onnx
    modelo_nombre = "es_ES-%s" % carpeta.replace("/", "-")
    for ext in (".onnx", ".onnx.json"):
        destino = _ruta(modelo_nombre, ext)
        if os.path.isfile(destino) and os.path.getsize(destino) > 0:
            continue
    # Bajamos ambos si falta alguno
    for ext in (".onnx", ".onnx.json"):
        destino = _ruta(modelo_nombre, ext)
        if os.path.isfile(destino) and os.path.getsize(destino) > 0:
            continue
        url = _BASE + carpeta + "/" + modelo_nombre + ext
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ARIA-Voz/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(destino, "wb") as f:
                f.write(r.read())
        except Exception as exc:
            return "no pude bajar la voz %s (%s): %s" % (modelo_nombre, ext, exc)
    return None


def _cargar(personaje="aria", rol="default"):
    global _voz, _voz_actual
    carpeta, nombre = _modelo_para(personaje, rol)
    modelo_nombre = "es_ES-%s" % carpeta.replace("/", "-")
    clave = (personaje, rol)
    if _voz is not None and _voz_actual == clave:
        return _voz
    from piper import PiperVoice
    _voz = PiperVoice.load(_ruta(modelo_nombre, ".onnx"), _ruta(modelo_nombre, ".onnx.json"))
    _voz_actual = clave
    return _voz


def hablar(texto, personaje="aria", rol="default", reproducir=True):
    """Sintetiza `texto` con la voz del personaje/rol y reproduce en Windows.

    Devuelve {"ok": True, "wav": ruta} o {"error": ...}.
    """
    texto = (texto or "").strip()
    if not texto:
        return {"error": "nada que decir"}
    if not disponible():
        return {"error": "piper no instalado (pip install piper-tts)"}
    err = _asegurar_modelo(personaje, rol)
    if err:
        return {"error": err}
    try:
        voz = _cargar(personaje, rol)
        salida = os.path.join(_DIR, "aria_voz_piper_%s_%s.wav" % (personaje, rol))
        with wave.open(salida, "wb") as wf:
            voz.synthesize_wav(texto, wf)
    except Exception as exc:
        return {"error": "sintesis fallo: %s" % exc}
    if reproducir and os.name == "nt":
        try:
            import winsound
            winsound.PlaySound(salida, winsound.SND_FILENAME)
        except Exception:
            pass
    return {"ok": True, "wav": salida, "modelo": carpeta, "resumen": "Dicho en voz alta con Piper."}
