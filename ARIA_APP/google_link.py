# -*- coding: utf-8 -*-
"""Vinculación de cuenta Google para ASAGI (por servicio).

Usa el Device Code Flow de OAuth 2.0 (RFC 8628) con urllib (stdlib).
No necesita servidor local, ni localhost, ni puertos abiertos.

Cada servicio de Google pide su propio scope (nada de "acceso total"):
- adsense: https://www.googleapis.com/auth/adsense.readonly
- drive:   https://www.googleapis.com/auth/drive.readonly
- gmail:   https://www.googleapis.com/auth/gmail.readonly
- youtube: https://www.googleapis.com/auth/youtube.readonly

Flujo:
  1. solicitar_codigo(servicio) -> device_code, user_code, verification_url
  2. El usuario abre verification_url en el navegador e ingresa user_code
  3. esperar_token() hace polling hasta que el usuario autorice
  4. Se guarda el access_token y se registra el permiso en permisos.py
"""

import json
import os
import time
import urllib.request
import urllib.parse
import urllib.error
from typing import Any, Dict, Optional

from permisos import conceder, tiene_permiso, listar as permisos_listar

_TOKEN_URL = "https://oauth2.googleapis.com/token"
_DEVICE_CODE_URL = "https://oauth2.googleapis.com/device/code"
_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_DIR, "data")
_CLIENT_ID_FILE = os.path.join(DATA_DIR, "google_client_id.json")
_TOKENS_FILE = os.path.join(DATA_DIR, "google_tokens.json")

# Scopes por servicio (solo lectura por defecto)
SCOPES_POR_SERVICIO: Dict[str, str] = {
    "adsense": "https://www.googleapis.com/auth/adsense.readonly",
    "drive": "https://www.googleapis.com/auth/drive.readonly",
    "gmail": "https://www.googleapis.com/auth/gmail.readonly",
    "youtube": "https://www.googleapis.com/auth/youtube.readonly",
}

# Scopes base siempre incluidos (perfil del usuario)
SCOPES_BASE = ["openid", "https://www.googleapis.com/auth/userinfo.email"]


def _cargar_client_id() -> Optional[str]:
    try:
        if os.path.isfile(_CLIENT_ID_FILE):
            with open(_CLIENT_ID_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("client_id", "")
    except Exception:
        pass
    return ""


def _guardar_client_id(client_id: str) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = _CLIENT_ID_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"client_id": client_id.strip()}, f, indent=2)
    os.replace(tmp, _CLIENT_ID_FILE)


def _cargar_tokens() -> Dict[str, Any]:
    try:
        if os.path.isfile(_TOKENS_FILE):
            with open(_TOKENS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _guardar_tokens(tokens: Dict[str, Any]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = _TOKENS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2, ensure_ascii=False)
    os.replace(tmp, _TOKENS_FILE)


def configurar_client_id(client_id: str) -> Dict[str, Any]:
    """Guarda el client_id de Google OAuth."""
    if not client_id or not client_id.strip():
        return {"status": "error", "error": "client_id vacío"}
    _guardar_client_id(client_id)
    return {"status": "ok", "client_id": client_id.strip()[:12] + "..."}


def solicitar_codigo(servicio: str = "adsense", client_id: Optional[str] = None) -> Dict[str, Any]:
    """Pide un device_code a Google para un servicio específico.

    Args:
        servicio: Uno de adsense, drive, gmail, youtube.
        client_id: ID de cliente OAuth de Google.
    """
    if client_id is None:
        client_id = _cargar_client_id()
    if not client_id:
        return {
            "status": "error",
            "error": "falta client_id. Guárdalo con 'cliente google: TU_ID'",
        }
    if servicio not in SCOPES_POR_SERVICIO:
        return {
            "status": "error",
            "error": "servicio desconocido: %s. Use: %s" % (
                servicio, ", ".join(SCOPES_POR_SERVICIO.keys())),
        }

    if tiene_permiso("google", SCOPES_POR_SERVICIO[servicio]):
        return {
            "status": "ya_concedido",
            "servicio": servicio,
            "texto": "Ya tiene permiso concedido para %s." % servicio,
        }

    scope = " ".join(SCOPES_BASE + [SCOPES_POR_SERVICIO[servicio]])
    data = {"client_id": client_id, "scope": scope}
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        _DEVICE_CODE_URL,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.loads(r.read().decode("utf-8"))
        return {
            "status": "ok",
            "servicio": servicio,
            "device_code": j.get("device_code", ""),
            "user_code": j.get("user_code", ""),
            "verification_url": j.get("verification_url", ""),
            "expires_in": j.get("expires_in", 900),
            "interval": j.get("interval", 5),
            "scope": scope,
            "instrucciones": (
                "Abre %s en tu navegador e ingresa el código: %s"
                % (j.get("verification_url", ""), j.get("user_code", ""))
            ),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def esperar_token(device_code: str, servicio: str, client_id: Optional[str] = None,
                  max_espera: int = 900) -> Dict[str, Any]:
    """Hace polling a Google hasta que el usuario autorice o se agote el tiempo."""
    if client_id is None:
        client_id = _cargar_client_id()
    if not client_id:
        return {"status": "error", "error": "falta client_id"}

    if servicio not in SCOPES_POR_SERVICIO:
        return {"status": "error", "error": "servicio desconocido: %s" % servicio}

    scope = " ".join(SCOPES_BASE + [SCOPES_POR_SERVICIO[servicio]])
    inicio = time.time()
    intervalo = 5
    while time.time() - inicio < max_espera:
        data = {
            "client_id": client_id,
            "device_code": device_code,
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        }
        body = urllib.parse.urlencode(data).encode("utf-8")
        req = urllib.request.Request(
            _TOKEN_URL,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.loads(r.read().decode("utf-8"))
            _guardar_tokens(j)
            conceder("google", SCOPES_POR_SERVICIO[servicio], ok_por="usuario")
            return {
                "status": "ok",
                "servicio": servicio,
                "access_token": j.get("access_token", ""),
                "refresh_token": j.get("refresh_token", ""),
                "expires_in": j.get("expires_in", 0),
                "token_type": j.get("token_type", ""),
                "scope": scope,
                "texto": "Permiso concedido para %s. Ya puedo acceder." % servicio,
            }
        except urllib.error.HTTPError as e:
            if e.code == 400:
                err = json.loads(e.read().decode("utf-8", "replace"))
                error = err.get("error", "")
                if error == "authorization_pending":
                    time.sleep(intervalo)
                    continue
                if error == "slow_down":
                    intervalo = min(intervalo + 5, 30)
                    time.sleep(intervalo)
                    continue
                if error in ("access_denied", "expired_token"):
                    return {"status": "error", "error": error}
                return {"status": "error", "error": error}
            return {"status": "error", "error": "HTTP %d" % e.code}
        except Exception as exc:
            return {"status": "error", "error": str(exc)}
    return {"status": "error", "error": "tiempo de espera agotado"}


def obtener_info_usuario(access_token: str) -> Dict[str, Any]:
    """Obtiene el perfil de usuario de Google (email, nombre, foto)."""
    req = urllib.request.Request(
        _USERINFO_URL, headers={"Authorization": "Bearer %s" % access_token}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.loads(r.read().decode("utf-8"))
        return {
            "status": "ok",
            "email": j.get("email", ""),
            "nombre": j.get("name", ""),
            "foto": j.get("picture", ""),
            "id": j.get("id", ""),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def estado_vinculacion() -> Dict[str, Any]:
    """Devuelve el estado de vinculación Google por servicio."""
    tokens = _cargar_tokens()
    client_id = _cargar_client_id()
    perms = permisos_listar()
    return {
        "tiene_client_id": bool(client_id),
        "tiene_access_token": bool(tokens.get("access_token")),
        "tiene_refresh_token": bool(tokens.get("refresh_token")),
        "client_id_configurado": client_id[:12] + "..." if client_id else "",
        "permisos_concedidos": perms.get("concedidos", {}),
        "servicios_pendientes": [
            s for s in SCOPES_POR_SERVICIO
            if not tiene_permiso("google", SCOPES_POR_SERVICIO[s])
        ],
    }


def conectar_servicio(servicio: str) -> Dict[str, Any]:
    """Punto de entrada para conectar un servicio Google: solicita código y espera token."""
    res = solicitar_codigo(servicio)
    if res.get("status") == "ya_concedido":
        return res
    if res.get("status") != "ok":
        return res
    # Devolver instrucciones para que el usuario autorice y luego llame a esperar_token
    return {
        "status": "esperando_autorizacion",
        "servicio": servicio,
        "device_code": res["device_code"],
        "user_code": res["user_code"],
        "verification_url": res["verification_url"],
        "expires_in": res["expires_in"],
        "instrucciones": res["instrucciones"],
        "siguiente_paso": "esperar_token",
    }
