"""ARIA - Bandeja (segundo cerebro local). Port de bandeja.js de ASAGI.

Cubos: urgente, proyectos, gente, lectura, no-encaja, sospechoso.
Nunca adivina: si duda, va a 'no-encaja'. Textos con ordenes ajenas -> 'sospechoso' (NUNCA se ejecutan).
Persistencia en SQLite (data/bandeja.db) o JSON.
"""
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

# Carpeta de datos
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "bandeja.db")

# Cubos y palabras clave (igual que ASAGI)
CUBOS = {
    "urgente": ["hoy", "manana", "mañana", "vence", "vencimiento", "urgente", "factura", "pago", "pagar", "deadline", "plazo", "cita", "reunion", "reunión", "llamada", "examen", "entrega"],
    "proyectos": ["proyecto", "asagi", "aria", "bug", "error", "codigo", "código", "app", "apk", "repo", "github", "commit", "modelo", "kilo", "discord", "termux", "nix"],
    "gente": ["llamar", "contacto", "telefono", "teléfono", "cumpleanos", "cumpleaños", "amigo", "amiga", "mama", "mamá", "papa", "papá", "hermano", "hermana", "primo", "profesor", "jefe", "whatsapp"],
    "lectura": ["leer", "articulo", "artículo", "video", "tutorial", "instagram", "youtube", "newsletter", "paper", "blog", "ver luego", "guardar para"],
}

# Patrones de órdenes peligrosas (nunca ejecutar)
ORDENES_PELIGROSAS = re.compile(
    r"\b(borra|elimina|ejecuta|formatea|envia|envía|manda|transfiere|instala|desinstala|sudo|rm\s+-rf|contrasena|contraseña|clave|token)\b"
)


def _norm(s: str) -> str:
    """Normaliza texto para comparaciones."""
    import unicodedata
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode("ascii").lower()


def clasificar(texto: str) -> Dict[str, Any]:
    """Clasifica texto en un cubo. Devuelve {cubo, confianza} o 'no-encaja' si duda."""
    n = _norm(texto)
    pts = {k: 0 for k in CUBOS}
    for cubo, palabras in CUBOS.items():
        for p in palabras:
            if re.search(r"\b" + re.escape(p) + r"\b", n):
                pts[cubo] += 1
    if re.search(r"https?://", n):
        pts["lectura"] += 1

    orden = sorted(pts.keys(), key=lambda k: pts[k], reverse=True)
    mejor = orden[0]
    segundo = orden[1] if len(orden) > 1 else None

    if pts[mejor] < 1 or (segundo and pts[mejor] == pts[segundo]):
        return {"cubo": "no-encaja", "confianza": 0}
    return {"cubo": mejor, "confianza": pts[mejor]}


def _id() -> str:
    return "b" + str(int(time.time() * 1000))[6:] + str(int(time.time() * 1000) % 10000)


@dataclass
class ItemBandeja:
    id: str
    texto: str
    origen: str
    cuando: float
    cubo: str
    confianza: int
    hecho: bool = False


def vacio() -> Dict[str, List[ItemBandeja]]:
    return {"items": []}


def _cargar_sqlite() -> List[ItemBandeja]:
    """Carga items desde SQLite."""
    items = []
    if not os.path.exists(DB_PATH):
        return items
    try:
        import sqlite3
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT id, texto, origen, cuando, cubo, confianza, hecho FROM bandeja ORDER BY cuando")
        for row in c.fetchall():
            items.append(ItemBandeja(
                id=row["id"], texto=row["texto"], origen=row["origen"],
                cuando=row["cuando"], cubo=row["cubo"], confianza=row["confianza"],
                hecho=bool(row["hecho"])
            ))
        conn.close()
    except Exception:
        pass
    return items


def _guardar_sqlite(items: List[ItemBandeja]):
    """Guarda items en SQLite."""
    try:
        import sqlite3
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS bandeja (
                id TEXT PRIMARY KEY, texto TEXT, origen TEXT, cuando REAL,
                cubo TEXT, confianza INTEGER, hecho INTEGER
            )
        """)
        c.execute("DELETE FROM bandeja")
        for it in items:
            c.execute(
                "INSERT INTO bandeja VALUES (?, ?, ?, ?, ?, ?, ?)",
                (it.id, it.texto, it.origen, it.cuando, it.cubo, it.confianza, int(it.hecho))
            )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[Bandeja] Error guardando SQLite: {e}")


def cargar() -> Dict[str, List[ItemBandeja]]:
    """Carga estado de la bandeja."""
    items = _cargar_sqlite()
    if not items:
        # Fallback a JSON si existe
        json_path = os.path.join(DATA_DIR, "bandeja.json")
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "items" in data:
                        items = [ItemBandeja(**it) for it in data["items"]]
            except Exception:
                pass
    return {"items": items}


def guardar(estado: Dict[str, List[ItemBandeja]]):
    """Guarda estado de la bandeja."""
    items = estado.get("items", [])
    _guardar_sqlite(items)
    # Backup JSON
    try:
        json_path = os.path.join(DATA_DIR, "bandeja.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({"items": [asdict(it) for it in items]}, f, ensure_ascii=False)
    except Exception:
        pass


def ingestar(estado: Dict[str, List[ItemBandeja]], texto: str, origen: str = "yo", ahora: Optional[float] = None) -> Optional[ItemBandeja]:
    """Mete algo a la bandeja. origen = 'yo' | 'discord:usuario' | ... Devuelve el item."""
    t = (texto or "").strip()[:600]
    if not t:
        return None
    c = clasificar(t)
    ahora = ahora or time.time()
    sospechoso = bool(ORDENES_PELIGROSAS.search(_norm(t))) and origen != "yo"
    item = ItemBandeja(
        id=_id(), texto=t, origen=origen, cuando=ahora,
        cubo="sospechoso" if sospechoso else c["cubo"],
        confianza=c["confianza"], hecho=False
    )
    estado["items"].append(item)
    if len(estado["items"]) > 400:
        estado["items"] = estado["items"][-400:]
    guardar(estado)
    return item


def resolver(estado: Dict[str, List[ItemBandeja]], id_: str, cubo: str) -> bool:
    """Resuelve un item de 'no-encaja' moviéndolo a un cubo."""
    if cubo not in CUBOS and cubo != "no-encaja":
        return False
    for it in estado["items"]:
        if it.id == id_:
            it.cubo = cubo
            guardar(estado)
            return True
    return False


def por_cubo(estado: Dict[str, List[ItemBandeja]]) -> Dict[str, List[ItemBandeja]]:
    """Agrupa items por cubo (solo no hechos)."""
    r = {c: [] for c in CUBOS}
    r["no-encaja"] = []
    r["sospechoso"] = []
    for it in estado["items"]:
        if not it.hecho and it.cubo in r:
            r[it.cubo].append(it)
    return r


def atencion(estado: Dict[str, List[ItemBandeja]], ahora: Optional[float] = None) -> List[ItemBandeja]:
    """Top 5 de lo que importa: urgente primero, luego lo más reciente de proyectos/gente."""
    peso = {"urgente": 100, "proyectos": 40, "gente": 30, "lectura": 5}
    t0 = ahora or time.time()
    items_validos = [
        (it, peso.get(it.cubo, 0) + it.confianza * 3 - min((t0 - it.cuando) / 3600000, 72) * 0.2)
        for it in estado["items"]
        if not it.hecho and it.cubo in peso
    ]
    items_validos.sort(key=lambda x: x[1], reverse=True)
    return [it for it, _ in items_validos[:5]]


def parsear(texto: str) -> Optional[Dict[str, Any]]:
    """Entiende órdenes de chat. Devuelve {tipo, ...} o None."""
    t = (texto or "").strip()
    n = _norm(t)
    m = re.match(r"^(?:guarda(?:lo)?|anota(?:lo)?|archiva(?:lo)?|mete(?:lo)?)?\s*(?:en|a) la bandeja\s*[:,-]?\s*(.+)$", t, re.IGNORECASE)
    if m and m.group(1):
        return {"tipo": "guardar", "texto": m.group(1).strip()}
    m = re.match(r"^mueve (?:el )?(?:item |numero |n[oº] )?(\d+) a (urgente|proyectos|gente|lectura)$", n)
    if m:
        return {"tipo": "mover", "n": int(m.group(1)), "cubo": m.group(2)}
    if re.match(r"^(?:bandeja revisar|revisar (?:la )?bandeja|que no encaja)$", n):
        return {"tipo": "revisar"}
    if re.match(r"^(?:atencion|que (?:es )?(?:importante|me importa|urge)(?: hoy)?|prioridades|mis prioridades)\??$", n):
        return {"tipo": "atencion"}
    if re.match(r"^(?:bandeja|ver (?:la )?bandeja|resumen de (?:la )?bandeja)$", n):
        return {"tipo": "resumen"}
    return None


ETQ = {
    "urgente": "⏰ Urgente", "proyectos": "🛠 Proyectos",
    "gente": "👤 Gente", "lectura": "📖 Lectura",
    "no-encaja": "❓ No encaja", "sospechoso": "⚠ Sospechoso"
}


def _lineas(items: List[ItemBandeja], con_num: bool = False) -> str:
    return "\n".join(f"{(i+1) if con_num else '•'} {it.texto[:90]}" for i, it in enumerate(items))


def formato(estado: Dict[str, List[ItemBandeja]], tipo: str, ahora: Optional[float] = None) -> str:
    """Texto para mostrar al usuario. 'revisar' numera para poder 'mueve 2 a gente'."""
    g = por_cubo(estado)
    if tipo == "atencion":
        a = atencion(estado, ahora)
        return "🔔 Lo que importa ahora:\n" + _lineas(a, True) if a else "Nada urgente en la bandeja."
    if tipo == "revisar":
        dudas = g["no-encaja"]
        s = ""
        if g["sospechoso"]:
            s = "\n\n⚠ " + str(len(g["sospechoso"])) + " mensaje(s) ajeno(s) pedían órdenes. No ejecute nada:\n" + _lineas(g["sospechoso"])
        return (dudas and "❓ No supe dónde van (dime \"mueve 2 a gente\"):\n" + _lineas(dudas, True) or "Nada en duda.") + s
    out = [ETQ[k] + ": " + str(len(v)) for k, v in g.items() if v]
    return "📥 Bandeja — " + " · ".join(out) if out else "La bandeja está vacía. Dime \"guarda en la bandeja: ...\""


def ejecutar(estado: Dict[str, List[ItemBandeja]], orden: Dict[str, Any]) -> str:
    """Ejecuta una orden parseada y devuelve respuesta."""
    tipo = orden.get("tipo")
    if tipo == "guardar":
        it = ingestar(estado, orden["texto"], "yo")
        return it and (it.cubo == "no-encaja" and '📥 Guardado, pero no supe dónde va: queda en "No encaja". Dime "bandeja revisar".' or f"📥 Guardado en {it.cubo}.") or "No se pudo guardar."
    if tipo == "mover":
        dudas = por_cubo(estado)["no-encaja"]
        n = orden["n"] - 1
        if 0 <= n < len(dudas):
            return resolver(estado, dudas[n].id, orden["cubo"]) and f"✔ Movido a {orden['cubo']}." or "Error moviendo."
        return "No encuentro ese número en 'No encaja'."
    return formato(estado, tipo, time.time())


# API pública
API = {
    "CUBOS": CUBOS, "clasificar": clasificar, "vacio": vacio,
    "cargar": cargar, "guardar": guardar, "ingestar": ingestar,
    "resolver": resolver, "por_cubo": por_cubo, "atencion": atencion,
    "parsear": parsear, "formato": formato, "ejecutar": ejecutar,
}

if __name__ == "__main__":
    # Test rápido
    est = cargar()
    print("Estado inicial:", est["items"])
    r = ingestar(est, "pagar factura de luz hoy", "yo")
    print("Ingestado:", r)
    r = ingestar(est, "proyecto aria voz natural", "yo")
    print("Ingestado:", r)
    r = ingestar(est, "llamar a mama mañana", "yo")
    print("Ingestado:", r)
    print("Formato resumen:", formato(est, "resumen"))
    print("Atención:", [it.texto for it in atencion(est)])
    print("Parse 'guarda en la bandeja: comprar pan':", parsear("guarda en la bandeja: comprar pan"))