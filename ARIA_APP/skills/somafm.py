# -*- coding: utf-8 -*-
"""Skill ARIA: SomaFM radio (30+ canales, streams MP3 publicos, sin key, 100% stdlib)."""
import json
import urllib.request
import os

SKILL_ENABLED = True

_API = "https://api.somafm.com/channels.json"
_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "somafm_cache.json")

_KEYS = ["pon radio", "soma fm", "soma", "radio ambiental", "radio para trabajar",
         "radio para concentrar", "emisora", "cambia de radio", "lista radios",
         "canales de radio", "quiero musica", "pon musica", "radio de fondo"]

_STREAM_BASE = "https://ice1.somafm.com/"


def _fetch_channels():
    try:
        req = urllib.request.Request(_API, headers={"User-Agent": "ARIA/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
        chans = data.get("channels", []) if isinstance(data, dict) else data
        os.makedirs(os.path.dirname(_CACHE), exist_ok=True)
        with open(_CACHE, "w", encoding="utf-8") as f:
            json.dump(chans, f, ensure_ascii=False)
        return chans
    except Exception:
        try:
            if os.path.isfile(_CACHE):
                with open(_CACHE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return []


def _buscar_canal(chans, nombre):
    n = (nombre or "").lower().strip()
    for c in chans:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id", "")).lower()
        ct = str(c.get("title", "")).lower()
        cd = str(c.get("description", "")).lower()
        if n == cid or n in ct or n in cd:
            return c
    return None


def match(msg):
    low = msg.lower().strip()
    return any(k in low for k in _KEYS)


def run(msg):
    low = msg.lower().strip()
    chans = _fetch_channels()
    if not chans:
        return "No pude traer la lista de SomaFM ahora. Intentalo de nuevo en un momento."

    # Listar canales disponibles
    if any(k in low for k in ["lista radios", "canales de radio", "que radios hay", "emisoras disponibles"]):
        lineas = ["SomaFM - canales disponibles:"]
        for c in chans[:20]:
            if isinstance(c, dict):
                lineas.append("- %s: %s" % (c.get("id", "?"), c.get("title", "")))
        if len(chans) > 20:
            lineas.append("... y %d mas. Di 'pon radio <nombre>' para escuchar." % (len(chans) - 20))
        else:
            lineas.append("Di 'pon radio <nombre>' para escuchar.")
        return "\n".join(lineas)

    # Buscar canal específico
    nombre = low
    for k in _KEYS:
        nombre = nombre.replace(k, "").strip()
    nombre = nombre.replace("de", "").replace("la", "").replace("una", "").strip()

    canal = _buscar_canal(chans, nombre) if nombre else None
    if not canal:
        sugeridos = []
        for c in chans[:8]:
            if isinstance(c, dict):
                sugeridos.append(c.get("id", ""))
        return "No encontré «%s». Canales: %s. Di 'lista radios' para ver todos." % (nombre or "", ", ".join(sugeridos))

    cid = canal.get("id", "")
    titulo = canal.get("title", "")
    desc = canal.get("description", "")
    url = _STREAM_BASE + cid
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:
        pass
    return "🎵 SomaFM: %s (%s). Abriendo %s en tu navegador.\n%s" % (titulo, cid, url, desc[:200])
