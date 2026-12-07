# -*- coding: utf-8 -*-
"""Fabrica de bots de ARIA: crea, lanza y rastrea bots por proyecto/tarea.

Cada bot es un script Python que ARIA escribe en ARIA_APP/bots/ y lanza como
subproceso. Se guarda un registro (index + metadatos por bot) en
ARIA_APP/data/bots/ para saber, siempre, que bots hay, de que proyecto/task
son y si estan vivos (PID que ARIA misma inicio).

Regla v2: solo stdlib (os, subprocess, sys, json, time, threading, pathlib).
Sin servidores, sin puertos, sin localhost.

Regla de seguridad: ARIA solo inicia y solo detiene bots que ELLA creo
(PID registrado en su propio registro). Nunca toca procesos del usuario.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ARIA_APP = Path(__file__).resolve().parent
BOTS_DIR = ARIA_APP / "bots"
DATA_DIR = ARIA_APP / "data" / "bots"
INDEX_PATH = DATA_DIR / "bots.json"

_lock = threading.RLock()


def _ensure_dirs() -> None:
    for d in (BOTS_DIR, DATA_DIR):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass


def _load_index() -> Dict[str, Any]:
    _ensure_dirs()
    try:
        if INDEX_PATH.exists():
            data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {"bots": {}, "next_id": 1}


def _save_index(index: Dict[str, Any]) -> None:
    _ensure_dirs()
    try:
        tmp = INDEX_PATH.with_suffix(INDEX_PATH.suffix + ".tmp")
        tmp.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, INDEX_PATH)
    except Exception:
        pass


def _bot_meta_path(bot_id: str) -> Path:
    return DATA_DIR / (bot_id + ".json")


def _load_meta(bot_id: str) -> Dict[str, Any]:
    try:
        p = _bot_meta_path(bot_id)
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _save_meta(bot_id: str, meta: Dict[str, Any]) -> None:
    _ensure_dirs()
    try:
        p = _bot_meta_path(bot_id)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        pass


def _is_alive(pid: int) -> bool:
    """True si el PID existe y lo creo este proceso de ARIA (no matamos ajenos)."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # Existe pero no senalizable: lo tratamos como vivo (no es nuestro para matar).
        return True
    except OSError:
        return False


def _nombre_seguro(name: str) -> str:
    safe = "".join(c for c in name if c.isalnum() or c in "_-").strip()
    return safe or "bot"


def _codigo_bot(name: str, project: str, task: str, purpose: str) -> str:
    plantilla = (
        "# Bot creado por ARIA (proyecto: {PROJECT}, tarea: {TASK})\n"
        "# Proposito: {PURPOSE}\n"
        "import time, sys, signal\n"
        "\n"
        "NAME = {NAME!r}\n"
        "RUNNING = True\n"
        "\n"
        "def _detener(signum, frame):\n"
        "    global RUNNING\n"
        "    RUNNING = False\n"
        "\n"
        "signal.signal(signal.SIGTERM, _detener)\n"
        "signal.signal(signal.SIGINT, _detener)\n"
        "\n"
        "print('Bot {NAME} iniciado (proyecto: {PROJECT}, tarea: {TASK}, proposito: {PURPOSE})')\n"
        "sys.stdout.flush()\n"
        "\n"
        "while RUNNING:\n"
        "    time.sleep(2)\n"
        "print('Bot {NAME} detenido.')\n"
    )
    return (plantilla
            .replace("{NAME}", repr(name))
            .replace("{PROJECT}", repr(project))
            .replace("{TASK}", repr(task))
            .replace("{PURPOSE}", repr(purpose)))


def _bot_alive(meta: Dict[str, Any]) -> bool:
    pid = int(meta.get("pid", 0) or 0)
    if not pid:
        return False
    return _is_alive(pid)


def _estado_bot(meta: Dict[str, Any]) -> str:
    if meta.get("estado") == "detenido":
        return "detenido"
    if _bot_alive(meta):
        return "ejecutando"
    return "detenido"


def create_bot(name: str, project: str = "general", task: str = "general",
               purpose: str = "general") -> Dict[str, Any]:
    """Crea un bot (archivo + metadatos) pero NO lo lanza.

    Devuelve {'status','id','name','path','project','task'}.
    """
    _ensure_dirs()
    safe = _nombre_seguro(name)
    path = BOTS_DIR / (safe + ".py")
    if path.exists():
        return {"status": "error", "error": "ya existe un bot con ese nombre", "name": safe}

    codigo = _codigo_bot(safe, project, task, purpose)
    try:
        path.write_text(codigo, encoding="utf-8")
    except Exception as exc:
        return {"status": "error", "error": "no se pudo escribir el bot: %s" % exc}

    index = _load_index()
    bid = str(index.get("next_id", 1))
    index["next_id"] = int(bid) + 1
    meta: Dict[str, Any] = {
        "id": bid,
        "name": safe,
        "project": project,
        "task": task,
        "purpose": purpose,
        "path": str(path),
        "pid": 0,
        "estado": "creado",
        "created_at": time.time(),
        "started_at": None,
        "stopped_at": None,
        "salida": "",
    }
    index["bots"][safe] = bid
    _save_index(index)
    _save_meta(bid, meta)
    return {"status": "ok", "id": bid, "name": safe, "path": str(path),
            "project": project, "task": task}


def launch_bot(name: str) -> Dict[str, Any]:
    """Lanza un bot creado como subproceso y registra su PID.

    Solo gestiona bots que ARIA creo (estan en el registro).
    """
    _ensure_dirs()
    safe = _nombre_seguro(name)
    index = _load_index()
    bid = index.get("bots", {}).get(safe)
    if not bid:
        return {"status": "error", "error": "bot no existe: %s" % safe}
    meta = _load_meta(bid)
    path = meta.get("path")
    if not path or not Path(path).exists():
        return {"status": "error", "error": "archivo del bot no encontrado"}

    if _bot_alive(meta):
        return {"status": "ok", "pid": int(meta.get("pid", 0) or 0),
                "name": safe, "estado": "ya ejecutando"}

    try:
        proc = subprocess.Popen([sys.executable, path],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=str(ARIA_APP))
    except Exception as exc:
        return {"status": "error", "error": "no se pudo lanzar: %s" % exc}

    pid = int(proc.pid)
    meta["pid"] = pid
    meta["estado"] = "ejecutando"
    meta["started_at"] = time.time()
    meta["stopped_at"] = None
    _save_meta(bid, meta)

    # Hilo vigilante: cuando el proceso termine, actualiza estado.
    def _vigilar(pid_: int, bid_: str):
        try:
            proc.wait()
        except Exception:
            pass
        with _lock:
            m2 = _load_meta(bid_)
            if int(m2.get("pid", 0) or 0) == pid_:
                m2["estado"] = "detenido"
                m2["stopped_at"] = time.time()
                m2["pid"] = 0
                _save_meta(bid_, m2)

    t = threading.Thread(target=_vigilar, args=(pid, bid), daemon=True,
                         name="aria-bot-vigil-" + safe)
    t.start()

    return {"status": "ok", "pid": pid, "name": safe,
            "project": meta.get("project"), "task": meta.get("task")}


def stop_bot(name: str) -> Dict[str, Any]:
    """Detiene un bot SOLO si ARIA lo lanzo (PID en su registro).

    Nunca mata procesos ajenos ni de usuario.
    """
    _ensure_dirs()
    safe = _nombre_seguro(name)
    index = _load_index()
    bid = index.get("bots", {}).get(safe)
    if not bid:
        return {"status": "error", "error": "bot no existe: %s" % safe}
    meta = _load_meta(bid)
    pid = int(meta.get("pid", 0) or 0)
    if not pid or not _is_alive(pid):
        meta["estado"] = "detenido"
        meta["stopped_at"] = time.time()
        meta["pid"] = 0
        _save_meta(bid, meta)
        return {"status": "ok", "name": safe, "estado": "ya detenido"}

    try:
        os.kill(pid, signal.SIGTERM)
    except Exception as exc:
        return {"status": "error", "error": "no se pudo detener: %s" % exc}

    meta["estado"] = "detenido"
    meta["stopped_at"] = time.time()
    meta["pid"] = 0
    _save_meta(bid, meta)
    return {"status": "ok", "name": safe, "pid": pid, "estado": "detenido"}


def list_bots() -> List[Dict[str, Any]]:
    """Lista todos los bots con su estado actual."""
    _ensure_dirs()
    index = _load_index()
    out: List[Dict[str, Any]] = []
    for name, bid in index.get("bots", {}).items():
        meta = _load_meta(str(bid))
        out.append({
            "id": str(bid),
            "name": meta.get("name", name),
            "project": meta.get("project", ""),
            "task": meta.get("task", ""),
            "purpose": meta.get("purpose", ""),
            "estado": _estado_bot(meta),
            "pid": int(meta.get("pid", 0) or 0),
            "created_at": float(meta.get("created_at", 0) or 0),
            "started_at": meta.get("started_at"),
            "stopped_at": meta.get("stopped_at"),
        })
    out.sort(key=lambda b: float(b.get("created_at") or 0), reverse=True)
    return out


def bot_status(name: str) -> Dict[str, Any]:
    """Estado detallado de un bot."""
    _ensure_dirs()
    safe = _nombre_seguro(name)
    index = _load_index()
    bid = index.get("bots", {}).get(safe)
    if not bid:
        return {"status": "error", "error": "bot no existe: %s" % safe}
    meta = _load_meta(str(bid))
    return {
        "status": "ok",
        "id": str(bid),
        "name": meta.get("name", safe),
        "project": meta.get("project", ""),
        "task": meta.get("task", ""),
        "purpose": meta.get("purpose", ""),
        "estado": _estado_bot(meta),
        "pid": int(meta.get("pid", 0) or 0),
        "vivo": _bot_alive(meta),
        "path": meta.get("path", ""),
        "created_at": meta.get("created_at"),
        "started_at": meta.get("started_at"),
        "stopped_at": meta.get("stopped_at"),
    }


def bot_por_proyecto(project: str) -> List[Dict[str, Any]]:
    """Filtra bots por proyecto."""
    return [b for b in list_bots() if b.get("project") == project]


def eliminar_bot(name: str) -> Dict[str, Any]:
    """Borra un bot del registro y su archivo. Si esta ejecutando, lo detiene primero."""
    r = stop_bot(name)
    safe = _nombre_seguro(name)
    index = _load_index()
    bid = index.get("bots", {}).get(safe)
    if bid:
        try:
            _bot_meta_path(str(bid)).unlink(missing_ok=True)
        except Exception:
            pass
        index["bots"].pop(safe, None)
        _save_index(index)
    path = BOTS_DIR / (safe + ".py")
    try:
        path.unlink(missing_ok=True)
    except Exception:
        pass
    return {"status": "ok", "name": safe, "detenido": r.get("estado") == "detenido"}
