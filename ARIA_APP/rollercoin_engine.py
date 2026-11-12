# -*- coding: utf-8 -*-
"""Motor RollerCoin: jugar, estudiar y registrar resultados localmente (SQLite).

Arquitectura:
  - Estudia cada juego: recompensa, tiempo, clicks, eficiencia (pts/seg).
  - Aprende cuáles son los más rentables y los prioriza.
  - Todo se guarda en SQLite local (data/rollercoin_engine.db). Sin servidor, sin puerto.
  - Niveles de invisibilidad (stealth) progresivos: 1 = básico, 5 = máximo camuflaje.
"""

import os
import re
import json
import sqlite3
import time
import random
import math
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from rollercoin_play import explore as _explore, play_game as _play_game, list_games as _list_games, play_all as _play_all

_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "rollercoin_engine.db")

# ---------------------------------------------------------------------------
# Base de datos local (estudio)
# ---------------------------------------------------------------------------

def _conectar():
    os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(_DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sesiones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            accion TEXT NOT NULL,
            juego TEXT,
            duracion_s REAL,
            clicks INTEGER,
            recompensa INTEGER,
            eficiencia REAL,
            stealth_level INTEGER,
            headless INTEGER,
            status TEXT,
            error TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS juegos_estudio (
            nombre TEXT PRIMARY KEY,
            veces_jugadas INTEGER DEFAULT 0,
            total_segundos REAL DEFAULT 0,
            total_clicks INTEGER DEFAULT 0,
            total_recompensa INTEGER DEFAULT 0,
            mejor_eficiencia REAL DEFAULT 0,
            ultima_ejecucion TEXT,
            notas TEXT
        )
    """)
    conn.commit()
    return conn


def _registrar_sesion(accion: str, juego: Optional[str], duracion_s: float, clicks: int,
                      recompensa: int, stealth_level: int, headless: bool,
                      status: str, error: Optional[str] = None) -> None:
    try:
        conn = _conectar()
        eficiencia = (recompensa / duracion_s) if duracion_s > 0 else 0.0
        conn.execute(
            "INSERT INTO sesiones (ts, accion, juego, duracion_s, clicks, recompensa, "
            "eficiencia, stealth_level, headless, status, error) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(), accion, juego, duracion_s, clicks, recompensa,
             eficiencia, stealth_level, 1 if headless else 0, status, error))
        if juego and status == "ok":
            conn.execute("""
                INSERT INTO juegos_estudio (nombre, veces_jugadas, total_segundos,
                    total_clicks, total_recompensa, mejor_eficiencia, ultima_ejecucion)
                VALUES (?,1,?,?,?,?,?)
                ON CONFLICT(nombre) DO UPDATE SET
                    veces_jugadas = veces_jugadas + 1,
                    total_segundos = total_segundos + ?,
                    total_clicks = total_clicks + ?,
                    total_recompensa = total_recompensa + ?,
                    mejor_eficiencia = MAX(mejor_eficiencia, ?),
                    ultima_ejecucion = ?
            """, (juego, duracion_s, clicks, recompensa, duracion_s, eficiencia,
                  datetime.now().isoformat(), clicks, recompensa, eficiencia,
                  datetime.now().isoformat()))
        conn.commit()
        conn.close()
    except Exception:
        pass


def listar_juegos_estudio() -> List[Dict[str, Any]]:
    """Devuelve juegos ordenados por eficiencia (pts/seg) descendente."""
    try:
        conn = _conectar()
        rows = conn.execute("""
            SELECT nombre, veces_jugadas, total_segundos, total_clicks,
                   total_recompensa, mejor_eficiencia, ultima_ejecucion
            FROM juegos_estudio
            ORDER BY mejor_eficiencia DESC
        """).fetchall()
        conn.close()
        return [
            {"nombre": r[0], "veces_jugadas": r[1], "total_segundos": round(r[2], 2),
             "total_clicks": r[3], "total_recompensa": r[4],
             "mejor_eficiencia": round(r[5], 4), "ultima_ejecucion": r[6]}
            for r in rows
        ]
    except Exception:
        return []


def resumen_estudio() -> Dict[str, Any]:
    try:
        conn = _conectar()
        row = conn.execute("""
            SELECT COUNT(*), SUM(duracion_s), SUM(clicks), SUM(recompensa),
                   AVG(eficiencia)
            FROM sesiones WHERE status='ok'
        """).fetchone()
        conn.close()
        return {
            "sesiones_exitosas": row[0] or 0,
            "tiempo_total_s": round(row[1] or 0, 2),
            "total_clicks": row[2] or 0,
            "total_recompensa": row[3] or 0,
            "eficiencia_promedio": round(row[4] or 0, 4),
        }
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Niveles de invisibilidad (stealth)
# ---------------------------------------------------------------------------

STEALTH_CONFIGS = {
    1: {  # básico: headless + stealth args (lo que ya trae rollercoin_play)
        "headless": True,
        "random_viewport": False,
        "random_ua": False,
        "min_delay": 0.2,
        "max_delay": 0.6,
        "mouse_jitter": 5,
        "idle_chance": 0.10,
        "idle_min": 1.0,
        "idle_max": 2.0,
        "screenshot": False,
        "logs": "normal",
    },
    2: {  # viewport y user-agent rotados
        "headless": True,
        "random_viewport": True,
        "random_ua": True,
        "min_delay": 0.15,
        "max_delay": 0.5,
        "mouse_jitter": 8,
        "idle_chance": 0.15,
        "idle_min": 0.5,
        "idle_max": 3.0,
        "screenshot": False,
        "logs": "reducido",
    },
    3: {  # delays más humanos, jitter mayor, pausas aleatorias
        "headless": True,
        "random_viewport": True,
        "random_ua": True,
        "min_delay": 0.1,
        "max_delay": 0.4,
        "mouse_jitter": 12,
        "idle_chance": 0.20,
        "idle_min": 0.5,
        "idle_max": 5.0,
        "screenshot": False,
        "logs": "mínimo",
    },
    4: {  # sin capturas, logs casi nulos, headless obligatorio
        "headless": True,
        "random_viewport": True,
        "random_ua": True,
        "min_delay": 0.05,
        "max_delay": 0.3,
        "mouse_jitter": 15,
        "idle_chance": 0.25,
        "idle_min": 1.0,
        "idle_max": 8.0,
        "screenshot": False,
        "logs": "nulo",
    },
    5: {  # máximo camuflaje: todo aleatorio, patrones impredecibles
        "headless": True,
        "random_viewport": True,
        "random_ua": True,
        "min_delay": 0.03,
        "max_delay": 0.25,
        "mouse_jitter": 20,
        "idle_chance": 0.30,
        "idle_min": 2.0,
        "idle_max": 12.0,
        "screenshot": False,
        "logs": "nulo",
    },
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]


def _stealth_kwargs(level: int) -> Dict[str, Any]:
    cfg = STEALTH_CONFIGS.get(level, STEALTH_CONFIGS[1])
    kwargs = {
        "headless": cfg["headless"],
    }
    if cfg["random_ua"]:
        kwargs["user_agent"] = random.choice(USER_AGENTS)
    if cfg["random_viewport"]:
        kwargs["viewport"] = {
            "width": random.choice([1280, 1366, 1440, 1536, 1600, 1920]),
            "height": random.choice([720, 768, 900, 864, 1080, 1200]),
        }
    return kwargs


def _jugar_con_stealth(accion: str, url: str, headless: bool, duration: int,
                       stealth_level: int) -> Dict[str, Any]:
    """Ejecuta una acción de rollercoin aplicando parámetros de sigilo."""
    cfg = STEALTH_CONFIGS.get(stealth_level, STEALTH_CONFIGS[1])
    t0 = time.time()
    error = None
    status = "ok"
    clicks = 0
    recompensa = 0
    juego = None
    texto = ""

    try:
        if accion == "explore":
            kwargs = _stealth_kwargs(stealth_level)
            res = _explore(url=url, headless=kwargs["headless"])
            texto = res.get("text", "") if res.get("status") == "ok" else ""
            if res.get("status") != "ok":
                error = res.get("error")
                status = "error"
        elif accion == "play":
            kwargs = _stealth_kwargs(stealth_level)
            res = _play_game(url, headless=kwargs["headless"], duration=duration)
            clicks = res.get("clicks", 0)
            texto = res.get("text", "") if res.get("status") == "ok" else ""
            juego = url.split("/")[-1] or url
            if res.get("status") != "ok":
                error = res.get("error")
                status = "error"
        elif accion == "play_all":
            kwargs = _stealth_kwargs(stealth_level)
            res = _play_all(headless=kwargs["headless"], duration_per_game=duration)
            clicks = res.get("total_clicks", 0)
            texto = json.dumps(res.get("results", []))[:500]
            if res.get("status") != "ok":
                error = res.get("error")
                status = "error"
        elif accion == "list_games":
            kwargs = _stealth_kwargs(stealth_level)
            res = _list_games(headless=kwargs["headless"])
            texto = json.dumps(res.get("games", []))[:500]
            juegos = res.get("games", [])
            if res.get("status") != "ok":
                error = res.get("error")
                status = "error"
        else:
            return {"status": "error", "error": "acción desconocida: %s" % accion}
    except Exception as exc:
        error = str(exc)
        status = "error"

    duracion_s = time.time() - t0
    # intentar extraer recompensa del texto
    if texto:
        m = re.search(r"(\d+)\s*pts", texto)
        if m:
            recompensa = int(m.group(1))

    _registrar_sesion(accion, juego, duracion_s, clicks, recompensa,
                      stealth_level, headless, status, error)
    resultado = {"status": status, "juego": juego, "clicks": clicks,
                 "recompensa": recompensa, "duracion_s": round(duracion_s, 2),
                 "stealth_level": stealth_level, "error": error}
    if accion == "list_games" and juegos:
        resultado["juegos"] = juegos
        resultado["count"] = len(juegos)
    return resultado


# ---------------------------------------------------------------------------
# API pública del motor
# ---------------------------------------------------------------------------

def jugar(action: str = "explore", url: str = "https://rollercoin.com",
          headless: bool = True, duration: int = 10,
          stealth_level: int = 1) -> Dict[str, Any]:
    """Juega una sesión de RollerCoin con estudio + sigilo."""
    return _jugar_con_stealth(action, url, headless, duration, stealth_level)


def jugar_todos_juegos(duration_per_game: Optional[int] = None,
                       headless: bool = True, stealth_level: int = 1) -> Dict[str, Any]:
    """Juega todos los juegos disponibles uno tras otro."""
    return _jugar_con_stealth("play_all", "https://rollercoin.com/game/choose_game",
                              headless, duration_per_game or 10, stealth_level)


def listar_juegos(headless: bool = True, stealth_level: int = 1) -> Dict[str, Any]:
    """Lista juegos disponibles en RollerCoin."""
    return _jugar_con_stealth("list_games", "https://rollercoin.com/game/choose_game",
                              headless, 0, stealth_level)


def explorar(url: str = "https://rollercoin.com", headless: bool = True,
             stealth_level: int = 1) -> Dict[str, Any]:
    """Explora la página principal de RollerCoin."""
    return _jugar_con_stealth("explore", url, headless, 0, stealth_level)


def subir_nivel_sigilo(nivel_actual: int) -> int:
    """Devuelve el siguiente nivel de sigilo (máximo 5)."""
    return min(5, max(1, nivel_actual) + 1)


def obtener_config_sigilo(nivel: int) -> Dict[str, Any]:
    return STEALTH_CONFIGS.get(nivel, STEALTH_CONFIGS[1]).copy()


def estado_motor() -> Dict[str, Any]:
    return {
        "db": _DB_PATH,
        "resumen": resumen_estudio(),
        "juegos": listar_juegos_estudio()[:10],
    }
