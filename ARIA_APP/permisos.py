# -*- coding: utf-8 -*-
"""Motor de permisos de ASAGI.

Registra los permisos concedidos por servicio (Google AdSense, Drive, Gmail,
YouTube, PayPal). Toda accion que publique, envíe, pague o borre requiere OK
previo del usuario. Falla cerrado: si no hay permiso registrado, se deniega.
"""

import json
import os
import time
from typing import Any, Dict, List, Optional

_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_DIR, "data")
PERMISOS_FILE = os.path.join(DATA_DIR, "permisos.json")
LOG_FILE = os.path.join(DATA_DIR, "permisos.log")

# Servicios y sus scopes por defecto (solo lectura inicial)
SERVICIOS: Dict[str, Dict[str, Any]] = {
    "google": {
        "nombre": "Google",
        "scopes": {
            "adsense": "https://www.googleapis.com/auth/adsense.readonly",
            "drive": "https://www.googleapis.com/auth/drive.readonly",
            "gmail": "https://www.googleapis.com/auth/gmail.readonly",
            "youtube": "https://www.googleapis.com/auth/youtube.readonly",
        },
    },
    "paypal": {
        "nombre": "PayPal",
        "scopes": {
            "paypal": "https://api.paypal.com/v1/oauth2/token",
        },
    },
}

# Acciones sensibles que requieren OK explícito
ACCIONES_SENSIBLES = {
    "publicar", "enviar", "pagar", "borrar", "eliminar", "retirar",
    "gmail.send", "gmail.modify", "drive.file", "drive",
    "paypal.payment", "paypal.transfer",
}


def _cargar() -> Dict[str, Any]:
    try:
        if os.path.isfile(PERMISOS_FILE):
            with open(PERMISOS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {"concedidos": {}, "denegados": {}, "historial": []}


def _guardar(datos: Dict[str, Any]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = PERMISOS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    os.replace(tmp, PERMISOS_FILE)


def _log(servicio: str, accion: str, resultado: str, detalle: str = "") -> None:
    """Escribe una entrada al log de permisos (dominio, motivo, resultado)."""
    entrada = {
        "ts": int(time.time()),
        "servicio": servicio,
        "accion": accion,
        "resultado": resultado,
        "detalle": detalle,
    }
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entrada, ensure_ascii=False) + "\n")
    except Exception:
        pass
    datos = _cargar()
    datos.setdefault("historial", []).append(entrada)
    # Mantener solo las últimas 500 entradas
    if len(datos["historial"]) > 500:
        datos["historial"] = datos["historial"][-500:]
    _guardar(datos)


def conceder(servicio: str, scope: str, ok_por: str = "usuario") -> Dict[str, Any]:
    """Registra que se concedió un permiso para un servicio/scope."""
    datos = _cargar()
    datos.setdefault("concedidos", {})
    key = "%s:%s" % (servicio, scope)
    datos["concedidos"][key] = {
        "servicio": servicio,
        "scope": scope,
        "ok_por": ok_por,
        "ts": int(time.time()),
    }
    _guardar(datos)
    _log(servicio, "conceder", "ok", scope)
    return {"status": "ok", "servicio": servicio, "scope": scope, "concedido": True}


def revocar(servicio: str, scope: str) -> Dict[str, Any]:
    """Revoca un permiso previamente concedido."""
    datos = _cargar()
    datos.setdefault("concedidos", {})
    key = "%s:%s" % (servicio, scope)
    if key in datos["concedidos"]:
        del datos["concedidos"][key]
        _guardar(datos)
        _log(servicio, "revocar", "ok", scope)
        return {"status": "ok", "servicio": servicio, "scope": scope, "revocado": True}
    return {"status": "error", "error": "permiso no encontrado: %s" % key}


def tiene_permiso(servicio: str, scope: str) -> bool:
    """Devuelve True si el permiso para servicio:scope está concedido."""
    datos = _cargar()
    key = "%s:%s" % (servicio, scope)
    return key in datos.get("concedidos", {})


def requiere_ok(accion: str) -> bool:
    """Devuelve True si la acción requiere OK explícito del usuario."""
    a = (accion or "").lower()
    for sensible in ACCIONES_SENSIBLES:
        if sensible in a:
            return True
    return False


def check(servicio: str, scope: str, accion: str = "") -> Dict[str, Any]:
    """Verifica si se puede ejecutar una acción. Falla cerrado si no hay permiso."""
    if not tiene_permiso(servicio, scope):
        _log(servicio, "check", "denegado", scope + " | accion=" + accion)
        return {
            "status": "denegado",
            "servicio": servicio,
            "scope": scope,
            "accion": accion,
            "texto": "Permiso no concedido para %s:%s. Di 'conecta %s' para pedirlo." % (servicio, scope, servicio),
        }
    if accion and requiere_ok(accion):
        _log(servicio, "check_ok_sensible", "ok", scope + " | accion=" + accion)
        return {
            "status": "ok",
            "servicio": servicio,
            "scope": scope,
            "accion": accion,
            "requiere_ok": True,
            "texto": "Tiene permiso para %s:%s. La acción '%s' requiere confirmación previa." % (servicio, scope, accion),
        }
    _log(servicio, "check", "ok", scope + " | accion=" + accion)
    return {"status": "ok", "servicio": servicio, "scope": scope, "accion": accion}


def listar() -> Dict[str, Any]:
    """Lista todos los permisos concedidos y denegados."""
    datos = _cargar()
    return {
        "status": "ok",
        "concedidos": datos.get("concedidos", {}),
        "denegados": datos.get("denegados", {}),
        "total_concedidos": len(datos.get("concedidos", {})),
    }


def historial(n: int = 50) -> Dict[str, Any]:
    """Devuelve las últimas n entradas del log de permisos."""
    datos = _cargar()
    hist = datos.get("historial", [])
    return {"status": "ok", "historial": hist[-n:], "total": len(hist)}


def estado_servicio(servicio: str) -> Dict[str, Any]:
    """Estado de permisos para un servicio específico."""
    datos = _cargar()
    concedidos = datos.get("concedidos", {})
    svc_scopes = {}
    for key, val in concedidos.items():
        if val.get("servicio") == servicio:
            svc_scopes[val.get("scope", "")] = val
    servicios_cfg = SERVICIOS.get(servicio, {})
    scopes_cfg = servicios_cfg.get("scopes", {})
    return {
        "status": "ok",
        "servicio": servicio,
        "nombre": servicios_cfg.get("nombre", servicio),
        "scopes_disponibles": scopes_cfg,
        "scopes_concedidos": svc_scopes,
        "conectado": len(svc_scopes) > 0,
    }


def necesita_permiso(servicio: str) -> bool:
    """Devuelve True si el servicio no tiene ningún permiso concedido."""
    estado = estado_servicio(servicio)
    return not estado.get("conectado", False)


def servicios_pendientes() -> List[str]:
    """Devuelve la lista de servicios que aún no tienen ningún permiso."""
    pendientes = []
    for servicio in SERVICIOS:
        if necesita_permiso(servicio):
            pendientes.append(servicio)
    return pendientes
