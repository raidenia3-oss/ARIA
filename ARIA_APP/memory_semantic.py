# -*- coding: utf-8 -*-
"""ARIA - Memoria semantica local (sqlite-vec + embeddings ligeros). Sin servidores.

Guarda recuerdos y los recupera por SIGNIFICADO, no solo por palabra.
Embeddings: fastembed (ONNX, local, multilingue) — baja el modelo una vez (~220MB).
Vector search: sqlite-vec si esta disponible; si no, fallback a coseno puro en
Python sobre los vectores almacenados en SQLite (sin dependencia C extra).
Encaja con el enfoque SQLite de ARIA; todo en proceso, sin puertos.
"""
import os
import sqlite3
import math

_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_DIM = 384

_HAS_SQLITE_VEC = False
try:
    import sqlite_vec  # noqa
    _HAS_SQLITE_VEC = True
except Exception:
    pass

_HAS_FASTEMBED = False
try:
    import fastembed  # noqa
    _HAS_FASTEMBED = True
except Exception:
    pass


def disponible():
    return _HAS_FASTEMBED


class _Embebedor:
    _inst = None

    @classmethod
    def get(cls):
        if cls._inst is None:
            from fastembed import TextEmbedding
            cls._inst = TextEmbedding(model_name=_MODEL)
        return cls._inst

    @classmethod
    def vec(cls, texto):
        return list(cls.get().embed([texto]))[0].tolist()


def _coseno(a, b):
    """Similitud de coseno entre dos vectores (1 = igual, 0 = ortogonal, -1 = opuesto)."""
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class MemoriaSemantica:
    def __init__(self, db_path, embed_fn=None, dim=_DIM):
        self.db_path = db_path
        self.dim = dim
        self.embed_fn = embed_fn or _Embebedor.vec
        self._db = None
        self._usar_vec = _HAS_SQLITE_VEC

    def _conn(self):
        if self._db is None:
            os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
            self._db = sqlite3.connect(self.db_path, check_same_thread=False)
            if self._usar_vec:
                import sqlite_vec
                self._db.enable_load_extension(True)
                sqlite_vec.load(self._db)
                self._db.enable_load_extension(False)
                self._db.execute(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS recuerdos "
                    "USING vec0(id INTEGER PRIMARY KEY, texto TEXT, meta TEXT, v FLOAT[%d])" % self.dim)
            else:
                self._db.execute(
                    "CREATE TABLE IF NOT EXISTS recuerdos "
                    "(id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT, meta TEXT, v TEXT)")
        return self._db

    def _ser(self, v):
        if self._usar_vec:
            import sqlite_vec
            return sqlite_vec.serialize_float32(v)
        return ",".join(repr(x) for x in v)

    def _deser(self, s):
        return [float(x) for x in s.split(",")]

    def recordar(self, texto, meta=""):
        texto = (texto or "").strip()
        if not texto:
            return None
        try:
            v = self.embed_fn(texto)
            db = self._conn()
            cur = db.execute("INSERT INTO recuerdos(texto,meta,v) VALUES(?,?,?)",
                             (texto, meta, self._ser(v)))
            db.commit()
            return cur.lastrowid
        except Exception:
            return None

    def buscar(self, consulta, k=3, max_dist=None):
        try:
            qv = self.embed_fn(consulta)
            db = self._conn()
            if self._usar_vec:
                filas = db.execute(
                    "SELECT texto, meta, distance FROM recuerdos "
                    "WHERE v MATCH ? ORDER BY distance LIMIT ?",
                    (self._ser(qv), k)).fetchall()
                out = []
                for texto, meta, dist in filas:
                    if max_dist is None or dist <= max_dist:
                        out.append({"texto": texto, "meta": meta, "dist": round(float(dist), 3)})
                return out
            else:
                # Fallback: coseno puro en Python sobre todos los vectores
                filas = db.execute("SELECT texto, meta, v FROM recuerdos").fetchall()
                scored = []
                for texto, meta, vs in filas:
                    try:
                        v = self._deser(vs)
                    except Exception:
                        continue
                    sim = _coseno(qv, v)
                    # Convertir similitud a "distancia" (1 - similitud) para interfaz uniforme
                    dist = 1.0 - sim
                    if max_dist is None or dist <= max_dist:
                        scored.append({"texto": texto, "meta": meta, "dist": round(dist, 3), "_sim": sim})
                scored.sort(key=lambda x: x["dist"])
                return [{"texto": x["texto"], "meta": x["meta"], "dist": x["dist"]} for x in scored[:k]]
        except Exception:
            return []

    def contar(self):
        """Devuelve el numero de recuerdos almacenados."""
        try:
            db = self._conn()
            return db.execute("SELECT COUNT(*) FROM recuerdos").fetchone()[0]
        except Exception:
            return 0
