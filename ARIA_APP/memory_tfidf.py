# -*- coding: utf-8 -*-
"""ARIA - Memoria semantica LIGERA, 100% stdlib (sqlite3 + math).

Recupera recuerdos por SIGNIFICADO aproximado con TF-IDF + similitud de coseno,
sin modelos ni descargas ni dependencias nuevas (respeta la regla v2). Es la
alternativa que SIEMPRE esta disponible: memory_semantic.py (embeddings reales)
es mejor en sinonimos pero necesita fastembed+sqlite_vec; cuando esos no estan,
ARIA usa esta. Misma API: disponible(), MemoriaSemantica(db_path), recordar(),
buscar().

TF-IDF capta solape de terminos (comparte palabras/raices) con pesos por rareza;
no entiende sinonimos puros, pero es muy superior a buscar por subcadena y corre
al instante sobre el historial de una persona.
"""
import os
import re
import math
import json
import sqlite3
import unicodedata

# Palabras vacias en espanol (no aportan significado). Lista corta a proposito.
_STOP = set((
    "de la que el en y a los las un una del al se su sus por con no lo le me mi "
    "es son fue ser soy eres para como mas pero si ya o e u ni te tu lo nos "
    "este esta esto esos esas ese esa the of to and in is it for on").split())


def disponible():
    return True   # solo stdlib: siempre


def _normalizar(texto):
    # minusculas + quita acentos (cafe == café) para que el solape no se rompa
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


# Sufijos espanoles ordenados de mas largo a mas corto. Un stemmer minimo
# (no Snowball completo) que une variantes: programar/programacion/programando
# -> "program"; perros/perro -> "perr". Suficiente para solape de terminos.
_SUFIJOS = (
    "aciones", "acion", "amiento", "imiento", "aremos", "eremos", "iremos",
    "abamos", "ariamos", "antes", "ancia", "adora", "ador", "iendo", "ando",
    "arlo", "arla", "aron", "ieron", "mente", "amos", "emos", "imos", "ados",
    "adas", "idos", "idas", "aba", "ada", "ido", "ida", "ar", "er", "ir",
    "as", "os", "es", "an", "en", "es", "a", "o", "s")


def _stem(w):
    for suf in _SUFIJOS:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)]
    return w


def tokenizar(texto):
    bruto = re.findall(r"[a-z0-9]+", _normalizar(texto))
    return [_stem(w) for w in bruto if len(w) >= 2 and w not in _STOP]


def _tf(tokens):
    tf = {}
    for w in tokens:
        tf[w] = tf.get(w, 0) + 1
    return tf


class MemoriaSemantica:
    """Compatibilidad con memory_semantic.MemoriaSemantica (misma firma/metodos)."""

    def __init__(self, db_path, embed_fn=None, dim=0):
        self.db_path = db_path
        self._db = None
        self._cache = None          # [(id, texto, meta, tf_dict, norma_tokens)]
        self._sucio = True

    def _conn(self):
        if self._db is None:
            os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
            self._db = sqlite3.connect(self.db_path, check_same_thread=False)
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS recuerdos ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT, meta TEXT, tf TEXT)")
            self._db.commit()
        return self._db

    def recordar(self, texto, meta=""):
        texto = (texto or "").strip()
        if not texto:
            return None
        try:
            tf = _tf(tokenizar(texto))
            if not tf:
                return None
            db = self._conn()
            cur = db.execute("INSERT INTO recuerdos(texto,meta,tf) VALUES(?,?,?)",
                             (texto, meta or "", json.dumps(tf)))
            db.commit()
            self._sucio = True
            return cur.lastrowid
        except Exception:
            return None

    def contar(self):
        try:
            return self._conn().execute("SELECT COUNT(*) FROM recuerdos").fetchone()[0]
        except Exception:
            return 0

    def _cargar(self):
        if self._cache is not None and not self._sucio:
            return self._cache
        filas = self._conn().execute("SELECT id,texto,meta,tf FROM recuerdos").fetchall()
        cache = []
        for rid, texto, meta, tfj in filas:
            try:
                tf = json.loads(tfj)
            except Exception:
                tf = _tf(tokenizar(texto))
            cache.append((rid, texto, meta or "", tf))
        self._cache = cache
        self._sucio = False
        return cache

    def buscar(self, consulta, k=3, min_sim=0.04):
        """Top-k recuerdos mas parecidos a 'consulta'. Devuelve [{texto,meta,dist}]."""
        qtf = _tf(tokenizar(consulta))
        if not qtf:
            return []
        docs = self._cargar()
        n = len(docs)
        if n == 0:
            return []
        # IDF suavizado sobre el corpus
        df = {}
        for _id, _t, _m, tf in docs:
            for w in tf:
                df[w] = df.get(w, 0) + 1
        def idf(w):
            return math.log((n + 1) / (df.get(w, 0) + 1)) + 1.0
        # vector de la consulta
        qv = {w: (1 + math.log(c)) * idf(w) for w, c in qtf.items()}
        qnorm = math.sqrt(sum(v * v for v in qv.values())) or 1.0
        res = []
        for rid, texto, meta, tf in docs:
            punto = 0.0
            dnorm2 = 0.0
            for w, c in tf.items():
                wv = (1 + math.log(c)) * idf(w)
                dnorm2 += wv * wv
                if w in qv:
                    punto += wv * qv[w]
            if punto <= 0:
                continue
            sim = punto / (qnorm * (math.sqrt(dnorm2) or 1.0))
            if sim >= min_sim:
                res.append((sim, texto, meta))
        res.sort(key=lambda x: x[0], reverse=True)
        return [{"texto": t, "meta": m, "dist": round(1.0 - s, 3), "sim": round(s, 3)}
                for s, t, m in res[:k]]
