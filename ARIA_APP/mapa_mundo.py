# -*- coding: utf-8 -*-
"""ARIA - Mapa mundo procedimental: semilla de 8 caracteres, chunks, bordes sin costura.
Los nombres de región son las 19 expansiones de dominio de Jujutsu Awakening (Minecraft),
ordenadas por surehit effect de menor a mayor. PURO: stdlib, sin red, sin servidores.
"""
import hashlib
import json
import os
import zipfile

_BIOMES = [
    "Chamber of Resonance",
    "Chimera Shadow Garden: Void",
    "Feeding Grounds",
    "Swamp",
    "Ethereal Unbound Sky",
    "Unforgiving Tempest",
    "Coffin of the Iron Mountain",
    "Idle Death Gamble",
    "Deadly Sentencing",
    "Malevolent Shrine",
    "Malevolent Shrine/Kitchen",
    "Self-Embodiment of Perfection",
    "Self-Embodiment of Perfection: Open Barrier",
    "Self-Embodiment of Perfection: Closed Barrier",
    "Inverse Crossing",
    "Unlimited Void 0.2s",
    "Unlimited Void",
]

_SEED_DEFAULT = "aura2026"
_VERSION = 1
_CARPETA_BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mundo")

_LAYERS = ("terreno", "naturaleza", "estructuras", "entidades")


def _h(text, semilla):
    return int(hashlib.sha256((semilla + "|" + text).encode("utf-8")).hexdigest(), 16)


def bioma_en(x, y, semilla=_SEED_DEFAULT):
    """Devuelve el nombre del bioma en (x, y). Determinista: mismo (x,y,semilla) = mismo bioma."""
    return _BIOMES[_h("bioma:%d:%d" % (x, y), semilla) % len(_BIOMES)]


def _valor_capa(capa, x, y, semilla, mod=1000):
    """Valor entero determinista de una capa en (x, y)."""
    return _h("%s:%d:%d" % (capa, x, y), semilla) % mod


def chunk(cx, cy, semilla=_SEED_DEFAULT, tam=16):
    """Datos deterministas del chunk (cx, cy). Bordes sin costura: cada celda es independiente.
    Cada celda trae bioma + 4 capas (terreno, naturaleza, estructuras, entidades) con valores 0-999."""
    celdas = []
    for dy in range(tam):
        for dx in range(tam):
            x = cx * tam + dx
            y = cy * tam + dy
            b = bioma_en(x, y, semilla)
            celda = {"x": x, "y": y, "bioma": b}
            for capa in _LAYERS:
                celda[capa] = _valor_capa(capa, x, y, semilla)
            celdas.append(celda)
    return {"cx": cx, "cy": cy, "tam": tam, "semilla": semilla, "version": _VERSION,
            "bioma_principal": bioma_en(cx * tam, cy * tam, semilla), "celdas": celdas}


def region(x, y, radio, semilla=_SEED_DEFAULT):
    """Biomas únicos en un radio alrededor de (x, y)."""
    vistos = {}
    for dy in range(-radio, radio + 1):
        for dx in range(-radio, radio + 1):
            if dx * dx + dy * dy > radio * radio:
                continue
            b = bioma_en(x + dx, y + dy, semilla)
            vistos[b] = vistos.get(b, 0) + 1
    return sorted(vistos.items(), key=lambda kv: -kv[1])


def manifest(semilla=_SEED_DEFAULT, base=_CARPETA_BASE):
    """Manifiesto del mundo: version, semilla, biomas, capas."""
    return {"version": _VERSION, "semilla": semilla, "biomas": list(_BIOMES),
            "capas": list(_LAYERS), "tam_chunk": 16}


def _ruta_world(semilla, base=_CARPETA_BASE):
    return os.path.join(base, "worlds", semilla)


def _ruta_chunk(semilla, cx, cy, base=_CARPETA_BASE):
    return os.path.join(base, "worlds", semilla, "chunks", "%d_%d.json" % (cx, cy))


def guardar_mundo(semilla=_SEED_DEFAULT, base=_CARPETA_BASE, cx_min=-1, cx_max=1, cy_min=-1, cy_max=1, tam=16):
    """Guarda world.json + chunks individuales bajo data/mundo/worlds/<seed>/.
    Devuelve la ruta del directorio del mundo."""
    wdir = _ruta_world(semilla, base)
    cdir = os.path.join(wdir, "chunks")
    os.makedirs(cdir, exist_ok=True)
    meta = {"version": _VERSION, "semilla": semilla, "tam_chunk": tam,
            "cx_min": cx_min, "cx_max": cx_max,
            "cy_min": cy_min, "cy_max": cy_max,
            "biomas": list(_BIOMES), "capas": list(_LAYERS)}
    with open(os.path.join(wdir, "world.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(wdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest(semilla, base), f, ensure_ascii=False, indent=2)
    for cy in range(cy_min, cy_max + 1):
        for cx in range(cx_min, cx_max + 1):
            c = chunk(cx, cy, semilla, tam)
            with open(_ruta_chunk(semilla, cx, cy, base), "w", encoding="utf-8") as f:
                json.dump(c, f, ensure_ascii=False, indent=2)
    return wdir


def cargar_mundo(semilla=_SEED_DEFAULT, base=_CARPETA_BASE):
    """Carga world.json del mundo si existe. Devuelve dict o None."""
    ruta = os.path.join(_ruta_world(semilla, base), "world.json")
    if not os.path.exists(ruta):
        return None
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def cargar_chunk(semilla, cx, cy, base=_CARPETA_BASE):
    """Carga un chunk guardado desde disco. Devuelve dict o None."""
    ruta = _ruta_chunk(semilla, cx, cy, base)
    if not os.path.exists(ruta):
        return None
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def exportar_auraworld(semilla=_SEED_DEFAULT, base=_CARPETA_BASE, ruta_destino=None):
    """Empaqueta el mundo en un archivo .auraworld (zip) para USB/SD.
    Devuelve la ruta del archivo .auraworld generado."""
    wdir = _ruta_world(semilla, base)
    if not os.path.exists(os.path.join(wdir, "world.json")):
        raise FileNotFoundError("Mundo '%s' no encontrado en %s" % (semilla, wdir))
    if ruta_destino is None:
        ruta_destino = os.path.join(base, "%s.auraworld" % semilla)
    with zipfile.ZipFile(ruta_destino, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _dirs, archivos in os.walk(wdir):
            for arc in archivos:
                abs_path = os.path.join(raiz, arc)
                rel_path = os.path.relpath(abs_path, wdir)
                z.write(abs_path, rel_path)
    return ruta_destino


def importar_auraworld(ruta_zip, ruta_destino=None, base=_CARPETA_BASE):
    """Importa un .auraworld (zip) en data/mundo/worlds/. Devuelve la semilla importada."""
    if ruta_destino is None:
        ruta_destino = base
    with zipfile.ZipFile(ruta_zip, "r") as z:
        z.extractall(ruta_destino)
    meta_path = os.path.join(ruta_destino, "world.json")
    if os.path.exists(meta_path):
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        return meta.get("semilla")
    return None
