# -*- coding: utf-8 -*-
"""ARIA/ASAGI - Sync de memoria SELECTIVA (puente celu<->PC sin romper Regla v2).

ARIA (PC) no tiene API (Regla v2: sin HTTP/servidores). Para que ARIA y Asagi (celu)
compartan memoria SIN un servidor en vivo, sincronizan por un ARCHIVO neutral (JSON)
colocado en una carpeta compartida (un repo git, una carpeta en la nube, o /sdcard).
Cada lado EXPORTA lo que decide compartir e IMPORTA lo del otro. Local-first, offline.

SELECTIVO: no se comparte todo. Una politica decide que sale:
  - temas_compartir  -> si se da, SOLO esos temas salen (lista blanca).
  - temas_privados   -> nunca salen (lista negra).
  - fuentes privadas (ej. 'daniel') se pueden excluir.
Nada marcado privado cruza el puente.

Formato neutral (para que el lado JS de Asagi lea/escriba lo mismo):
  {"version":1,"origen":"aria-pc","ts":..., "nodos":[{texto,tema,fuente,ts,hash}],
   "lecciones":[{leccion,tema,resultado,ts,hash}]}

La LOGICA (politica, construir/fusionar bundle, hash, dedup) es PURA y testeable.
La parte impura (leer el grafo/experiencia, escribir/leer el archivo) esta aislada.
"""
import os
import json
import time
import hashlib

_DIR = os.path.dirname(os.path.abspath(__file__))
# por defecto, el bundle vive en data/sync/ ; apunta esto a tu repo/carpeta compartida.
_SYNC_DIR = os.path.join(_DIR, "data", "sync")
VERSION = 1


# ======================================================================= LOGICA PURA

def _hash(texto):
    """Hash estable y corto del contenido (id neutral entre Python y JS). Puro."""
    return hashlib.sha1((texto or "").strip().lower().encode("utf-8")).hexdigest()[:16]


def politica(temas_compartir=None, temas_privados=None, fuentes_privadas=None):
    """Arma la politica de que se comparte. temas_compartir=None => todos salvo privados."""
    return {
        "temas_compartir": set(temas_compartir) if temas_compartir else None,
        "temas_privados": set(temas_privados or []),
        "fuentes_privadas": set(f.lower() for f in (fuentes_privadas or [])),
    }


def es_compartible(item, pol):
    """Decide si un item (nodo o leccion) puede cruzar el puente. PURO."""
    tema = (item.get("tema") or "").strip()
    fuente = (item.get("fuente") or "").strip().lower()
    if pol.get("fuentes_privadas") and fuente in pol["fuentes_privadas"]:
        return False
    if tema in pol.get("temas_privados", set()):
        return False
    compartir = pol.get("temas_compartir")
    if compartir is not None:                 # lista blanca activa
        return tema in compartir
    return True                               # sin lista blanca: todo lo no-privado


def construir_bundle(nodos, lecciones, pol, origen="aria-pc"):
    """Filtra por politica y arma el bundle neutral con hashes. PURO."""
    n_out, l_out = [], []
    for n in nodos or []:
        if not (n.get("texto") or "").strip():
            continue
        if es_compartible(n, pol):
            n_out.append({"texto": n["texto"], "tema": n.get("tema", ""),
                          "fuente": n.get("fuente", ""), "ts": n.get("ts"),
                          "hash": _hash(n["texto"])})
    for l in lecciones or []:
        if not (l.get("leccion") or "").strip():
            continue
        if es_compartible(l, pol):
            l_out.append({"leccion": l["leccion"], "tema": l.get("tema", ""),
                          "resultado": l.get("resultado", ""), "ts": l.get("ts"),
                          "hash": _hash(l["leccion"])})
    return {"version": VERSION, "origen": origen, "ts": time.time(),
            "nodos": n_out, "lecciones": l_out}


def fusionar(bundle, hashes_nodos, hashes_lecciones):
    """Dado un bundle entrante y los hashes que YA tienes, devuelve SOLO lo nuevo a
    insertar (dedup por hash). No borra nada. PURO."""
    if not bundle or bundle.get("version") != VERSION:
        return {"nodos": [], "lecciones": [], "error": "version incompatible"}
    nuevos_n = [n for n in bundle.get("nodos", []) if n.get("hash") not in hashes_nodos]
    nuevos_l = [l for l in bundle.get("lecciones", []) if l.get("hash") not in hashes_lecciones]
    return {"nodos": nuevos_n, "lecciones": nuevos_l,
            "origen": bundle.get("origen"), "error": None}


# ====================================================================== PARTE IMPURA

def _leer_nodos(grafo):
    try:
        db = grafo._conn()
        return [{"texto": t, "tema": tm, "fuente": fu, "ts": ts}
                for (t, tm, fu, ts) in
                db.execute("SELECT texto,tema,fuente,ts FROM nodos").fetchall()]
    except Exception:
        return []


def _leer_lecciones(exp):
    try:
        return exp.leer(n=100000)
    except Exception:
        return []


def exportar(destino=None, pol=None, origen="aria-pc", grafo=None, exp=None):
    """Lee la memoria real, filtra por politica y escribe el bundle en 'destino'
    (archivo JSON en la carpeta compartida). Devuelve resumen."""
    pol = pol or politica()
    if grafo is None:
        try:
            import conocimiento; grafo = conocimiento.grafo()
        except Exception:
            grafo = None
    if exp is None:
        try:
            import experiencia as exp
        except Exception:
            exp = None
    nodos = _leer_nodos(grafo) if grafo else []
    lecciones = _leer_lecciones(exp) if exp else []
    bundle = construir_bundle(nodos, lecciones, pol, origen=origen)
    ruta = destino or os.path.join(_SYNC_DIR, "%s.json" % origen)
    try:
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(bundle, f, ensure_ascii=False, indent=2)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "ruta": ruta, "nodos": len(bundle["nodos"]),
            "lecciones": len(bundle["lecciones"])}


def importar(ruta, grafo=None, exp=None):
    """Lee un bundle del otro lado y fusiona SOLO lo nuevo en la memoria local.
    No borra ni pisa nada. Devuelve cuantos entraron."""
    try:
        bundle = json.load(open(ruta, encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": "no pude leer bundle: %s" % e}
    if grafo is None:
        try:
            import conocimiento; grafo = conocimiento.grafo()
        except Exception:
            grafo = None
    if exp is None:
        try:
            import experiencia as exp
        except Exception:
            exp = None
    # hashes que ya tengo
    h_nod = set(_hash(n["texto"]) for n in _leer_nodos(grafo)) if grafo else set()
    h_lec = set(_hash(l.get("leccion", "")) for l in _leer_lecciones(exp)) if exp else set()
    nuevo = fusionar(bundle, h_nod, h_lec)
    if nuevo.get("error"):
        return {"ok": False, "error": nuevo["error"]}
    n_ins = l_ins = 0
    if grafo:
        for n in nuevo["nodos"]:
            try:
                grafo.aprender(n["texto"], tema=n.get("tema", ""),
                               fuente="sync:%s" % (nuevo.get("origen") or "?"))
                n_ins += 1
            except Exception:
                pass
    if exp:
        for l in nuevo["lecciones"]:
            try:
                exp.registrar(l["leccion"], contexto="sync:%s" % (nuevo.get("origen") or "?"),
                              resultado=l.get("resultado", "nota"), tema=l.get("tema", ""))
                l_ins += 1
            except Exception:
                pass
    return {"ok": True, "nodos_nuevos": n_ins, "lecciones_nuevas": l_ins,
            "origen": nuevo.get("origen")}
