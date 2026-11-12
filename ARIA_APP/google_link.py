# -*- coding: utf-8 -*-
"""Vinculacion de cuenta Google para ARIA.

Usa el Device Code Flow de OAuth 2.0 (RFC 8628) con urllib (stdlib).
No necesita servidor local, ni localhost, ni puertos abiertos.

Flujo:
  1. solicitar_codigo() -> device_code, user_code, verification_url, expires_in
  2. El usuario abre verification_url en el navegador e ingresa user_code
  3. esperar_token() hace polling hasta que el usuario autorice
  4. Se obtienen access_token y refresh_token, guardados en la boveda (vault)
"""

import json
import os
import time
import urllib.request
import urllib.parse
from typing import Any, Dict, Optional

_TOKEN_URL = "https://oauth2.googleapis.com/token"
_DEVICE_CODE_URL = "https://oauth2.googleapis.com/device/code"
_CLIENT_ID_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "google_client_id.json"
)
_TOKENS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "google_tokens.json"
)

_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
]


def _cargar_client_id() -> Optional[str]:
    """Lee el client_id de Google desde data/google_client_id.json."""
    try:
        if os.path.isfile(_CLIENT_ID_FILE):
            with open(_CLIENT_ID_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("client_id", "")
    except Exception:
        pass
    return ""


def _guardar_tokens(tokens: Dict[str, Any]) -> None:
    """Guarda los tokens de Google en data/google_tokens.json (solo referencia, no secretos en claro idealmente)."""
    os.makedirs(os.path.dirname(_TOKENS_FILE), exist_ok=True)
    tmp = _TOKENS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(tokens, f, indent=2, ensure_ascii=False)
    os.replace(tmp, _TOKENS_FILE)


def _cargar_tokens() -> Dict[str, Any]:
    try:
        if os.path.isfile(_TOKENS_FILE):
            with open(_TOKENS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def solicitar_codigo(client_id: Optional[str] = None) -> Dict[str, Any]:
    """Pide un device_code a Google. Devuelve user_code, verification_url, expires_in, interval."""
    if client_id is None:
        client_id = _cargar_client_id()
    if not client_id:
        return {
            "status": "error",
            "error": "falta client_id. Guarda tu Google OAuth client_id en ARIA_APP/data/google_client_id.json",
        }

    data = {
        "client_id": client_id,
        "scope": " ".join(_SCOPES),
    }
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
            "device_code": j.get("device_code", ""),
            "user_code": j.get("user_code", ""),
            "verification_url": j.get("verification_url", ""),
            "expires_in": j.get("expires_in", 900),
            "interval": j.get("interval", 5),
            "instrucciones": (
                "Abre %s en tu navegador e ingresa el codigo: %s"
                % (j.get("verification_url", ""), j.get("user_code", ""))
            ),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def esperar_token(device_code: str, client_id: Optional[str] = None, max_espera: int = 900) -> Dict[str, Any]:
    """Hace polling a Google hasta que el usuario autorice o se agote el tiempo."""
    if client_id is None:
        client_id = _cargar_client_id()
    if not client_id:
        return {"status": "error", "error": "falta client_id"}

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
            return {
                "status": "ok",
                "access_token": j.get("access_token", ""),
                "refresh_token": j.get("refresh_token", ""),
                "expires_in": j.get("expires_in", 0),
                "token_type": j.get("token_type", ""),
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
    url = "https://www.googleapis.com/oauth2/v2/userinfo"
    req = urllib.request.Request(
        url, headers={"Authorization": "Bearer %s" % access_token}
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
    """Devuelve el estado actual de la vinculacion Google."""
    tokens = _cargar_tokens()
    client_id = _cargar_client_id()
    return {
        "tiene_client_id": bool(client_id),
        "tiene_access_token": bool(tokens.get("access_token")),
        "tiene_refresh_token": bool(tokens.get("refresh_token")),
        "client_id_configurado": client_id[:12] + "..." if client_id else "",
    }


def configurar_client_id(client_id: str) -> Dict[str, Any]:
    """Guarda el client_id de Google OAuth en data/google_client_id.json."""
    os.makedirs(os.path.dirname(_CLIENT_ID_FILE), exist_ok=True)
    tmp = _CLIENT_ID_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"client_id": client_id.strip()}, f, indent=2)
    os.replace(tmp, _CLIENT_ID_FILE)
    return {"status": "ok", "client_id": client_id.strip()[:12] + "..."}
