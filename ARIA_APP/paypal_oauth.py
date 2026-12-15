# -*- coding: utf-8 -*-
"""OAuth 2.0 de PayPal para ASAGI.

Accede a la cuenta de PayPal del usuario para leer saldos, transacciones y
pagos (solo lectura por defecto). Toda acción de pago requiere OK explícito.

Usa el flujo Authorization Code de OAuth 2.0. Como ASAGI no abre servidores
locales, el usuario completa la autorización en el navegador y proporciona
el código de autorización.

Scopes de PayPal (por defecto solo lectura):
- https://api.paypal.com/v1/oauth2/token (client credentials, app-level)
- openid, profile, email (información del usuario)
"""

import json
import os
import time
import urllib.request
import urllib.parse
import urllib.error
import base64
from typing import Any, Dict, Optional

from permisos import conceder, tiene_permiso, listar as permisos_listar

_TOKEN_URL = "https://api.paypal.com/v1/oauth2/token"
_AUTH_URL = "https://www.paypal.com/signin/authorize"
_USERINFO_URL = "https://api.paypal.com/v1/identity/oauth2/userinfo"

_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_DIR, "data")
_CLIENT_ID_FILE = os.path.join(DATA_DIR, "paypal_client_id.json")
_CLIENT_SECRET_FILE = os.path.join(DATA_DIR, "paypal_client_secret.json")
_TOKENS_FILE = os.path.join(DATA_DIR, "paypal_tokens.json")

# Scopes de PayPal (solo lectura inicial)
SCOPES_PAYPAL = [
    "openid",
    "profile",
    "email",
    "https://uri.paypal.com/services/invoicing/read",
]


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


def configurar_client_id(client_id: str) -> Dict[str, Any]:
    """Guarda el client_id de PayPal OAuth."""
    if not client_id or not client_id.strip():
        return {"status": "error", "error": "client_id vacío"}
    _guardar_client_id(client_id)
    return {"status": "ok", "client_id": client_id.strip()[:12] + "..."}


def configurar_client_secret(client_secret: str) -> Dict[str, Any]:
    """Guarda el client_secret de PayPal OAuth."""
    if not client_secret or not client_secret.strip():
        return {"status": "error", "error": "client_secret vacío"}
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = _CLIENT_SECRET_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"client_secret": client_secret.strip()}, f, indent=2)
    os.replace(tmp, _CLIENT_SECRET_FILE)
    return {"status": "ok", "client_secret": client_secret.strip()[:8] + "..."}


def _cargar_client_secret() -> Optional[str]:
    try:
        if os.path.isfile(_CLIENT_SECRET_FILE):
            with open(_CLIENT_SECRET_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("client_secret", "")
    except Exception:
        pass
    return ""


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


def solicitar_autorizacion(client_id: Optional[str] = None) -> Dict[str, Any]:
    """Genera la URL de autorización de PayPal para que el usuario la abra."""
    if client_id is None:
        client_id = _cargar_client_id()
    if not client_id:
        return {
            "status": "error",
            "error": "falta client_id de PayPal. Guárdalo con 'cliente paypal: TU_ID'",
        }

    scope = " ".join(SCOPES_PAYPAL)
    params = {
        "client_id": client_id,
        "response_type": "code",
        "scope": scope,
        "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
    }
    url = _AUTH_URL + "?" + urllib.parse.urlencode(params)
    return {
        "status": "ok",
        "url": url,
        "instrucciones": (
            "Abre esta URL en tu navegador, autoriza el acceso a PayPal y "
            "copia el código que aparece: %s" % url
        ),
    }


def intercambiar_codigo(codigo: str, client_id: Optional[str] = None,
                        client_secret: Optional[str] = None) -> Dict[str, Any]:
    """Intercambia el código de autorización por un access_token de PayPal."""
    if client_id is None:
        client_id = _cargar_client_id()
    if client_secret is None:
        client_secret = _cargar_client_secret()
    if not client_id:
        return {"status": "error", "error": "falta client_id de PayPal"}
    if not client_secret:
        return {"status": "error", "error": "falta client_secret de PayPal"}

    auth_header = base64.b64encode(
        ("%s:%s" % (client_id, client_secret)).encode("utf-8")
    ).decode("utf-8")

    data = {
        "grant_type": "authorization_code",
        "code": codigo,
        "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
    }
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        _TOKEN_URL,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": "Basic %s" % auth_header,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            j = json.loads(r.read().decode("utf-8"))
        _guardar_tokens(j)
        conceder("paypal", "https://api.paypal.com/v1/oauth2/token", ok_por="usuario")
        return {
            "status": "ok",
            "access_token": j.get("access_token", ""),
            "refresh_token": j.get("refresh_token", ""),
            "expires_in": j.get("expires_in", 0),
            "token_type": j.get("token_type", ""),
            "texto": "Permiso de PayPal concedido. Ya puedo acceder a tu cuenta.",
        }
    except urllib.error.HTTPError as e:
        return {"status": "error", "error": "HTTP %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:300])}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def obtener_info_usuario(access_token: str) -> Dict[str, Any]:
    """Obtiene el perfil de usuario de PayPal."""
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
            "id": j.get("user_id", ""),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def estado_vinculacion() -> Dict[str, Any]:
    """Devuelve el estado de vinculación de PayPal."""
    tokens = _cargar_tokens()
    client_id = _cargar_client_id()
    perms = permisos_listar()
    return {
        "tiene_client_id": bool(client_id),
        "tiene_access_token": bool(tokens.get("access_token")),
        "client_id_configurado": client_id[:8] + "..." if client_id else "",
        "permisos_concedidos": perms.get("concedidos", {}),
        "conectado": tiene_permiso("paypal", "https://api.paypal.com/v1/oauth2/token"),
    }
