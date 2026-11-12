# -*- coding: utf-8 -*-
"""Lectura de codigos de verificacion de Gmail via IMAP (stdlib imaplib).

Se conecta a imap.gmail.com:993 con SSL, busca emails de RollerCoin
con codigos de verificacion y los devuelve para usarlos en el login.

No necesita servidor local ni dependencias externas.
"""

import imaplib
import email
import re
import os
import json
from typing import Any, Dict, List, Optional

_IMAP_HOST = "imap.gmail.com"
_IMAP_PORT = 993
_STATE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "gmail_state.json"
)

# Patrones para detectar codigos de verificacion en emails de RollerCoin
_CODIGO_PATTERNS = [
    r"codigo\s*(?:de\s*verificaci[oó]n)?\s*[:=]?\s*(\d{4,8})",
    r"verification\s*code\s*[:=]?\s*(\d{4,8})",
    r"código\s*[:=]?\s*(\d{4,8})",
    r"tu código\s*[:=]?\s*(\d{4,8})",
    r"(\d{6})",  # codigo de 6 digitos generico
]


def _cargar_estado() -> Dict[str, Any]:
    try:
        if os.path.isfile(_STATE_FILE):
            with open(_STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {"ultimo_uid": 0, "ultimo_email_ts": 0}


def _guardar_estado(estado: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(_STATE_FILE), exist_ok=True)
    tmp = _STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(estado, f, indent=2, ensure_ascii=False)
    os.replace(tmp, _STATE_FILE)


def conectar(email: str, app_password: str) -> imaplib.IMAP4_SSL:
    """Conecta a Gmail IMAP con SSL y devuelve el objeto IMAP4_SSL autenticado."""
    mail = imaplib.IMAP4_SSL(_IMAP_HOST, _IMAP_PORT)
    mail.login(email, app_password)
    mail.select("inbox")
    return mail


def buscar_codigos_rollercoin(
    email: str, app_password: str, desde_ts: float = 0, limite: int = 10
) -> Dict[str, Any]:
    """Busca emails de RollerCoin con codigos de verificacion desde un timestamp."""
    try:
        mail = conectar(email, app_password)
    except Exception as exc:
        return {"status": "error", "error": "no se pudo conectar a Gmail IMAP: %s" % exc}

    try:
        # Buscar emails no leidos de rollercoin o con palabras clave
        criterios = [
            '(FROM "rollercoin.com")',
            '(SUBJECT "verification")',
            '(SUBJECT "codigo")',
            '(SUBJECT "código")',
            '(SUBJECT "RollerCoin")',
        ]
        criterio = " OR ".join(criterios)
        typ, data = mail.search(None, criterio)
        if typ != "OK":
            mail.logout()
            return {"status": "error", "error": "error al buscar emails"}

        uids = data[0].split() if data[0] else []
        # Ordenar por UID descendente (mas recientes primero)
        uids = sorted(uids, key=lambda x: int(x), reverse=True)[:limite]

        codigos = []
        estado = _cargar_estado()
        ultimo_uid = estado.get("ultimo_uid", 0)

        for uid in uids:
            uid_int = int(uid)
            if uid_int <= ultimo_uid:
                continue
            typ, msg_data = mail.fetch(uid, "(RFC822)")
            if typ != "OK":
                continue
            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)

            # Obtener fecha del email
            fecha_str = msg.get("Date", "")
            try:
                parsed_date = email.utils.parsedate_to_datetime(fecha_str)
                email_ts = parsed_date.timestamp()
            except Exception:
                email_ts = 0

            if desde_ts and email_ts < desde_ts:
                continue

            # Extraer cuerpo del email
            cuerpo = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        payload = part.get_payload(decode=True)
                        if payload:
                            cuerpo += payload.decode("utf-8", "replace") + "\n"
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    cuerpo = payload.decode("utf-8", "replace")

            asunto = msg.get("Subject", "")
            remitente = msg.get("From", "")

            # Buscar codigos en el cuerpo y asunto
            texto_buscar = (asunto + " " + cuerpo)
            codigo_encontrado = None
            for patron in _CODIGO_PATTERNS:
                m = re.search(patron, texto_buscar, re.IGNOREDOTALL | re.IGNORECASE)
                if m:
                    codigo_encontrado = m.group(1)
                    break

            codigos.append({
                "uid": uid_int,
                "asunto": asunto,
                "remitente": remitente,
                "fecha": fecha_str,
                "ts": email_ts,
                "codigo": codigo_encontrado,
                "cuerpo_preview": cuerpo[:200],
            })

            if uid_int > ultimo_uid:
                ultimo_uid = uid_int

        # Guardar estado
        estado["ultimo_uid"] = ultimo_uid
        if codigos:
            estado["ultimo_email_ts"] = max(c.get("ts", 0) for c in codigos)
        _guardar_estado(estado)

        mail.logout()

        return {
            "status": "ok",
            "codigos_encontrados": len(codigos),
            "codigos": codigos,
            "ultimo_uid": ultimo_uid,
        }
    except Exception as exc:
        try:
            mail.logout()
        except Exception:
            pass
        return {"status": "error", "error": str(exc)}


def esperar_codigo_rollercoin(
    email: str, app_password: str, timeout_s: int = 120, intervalo_s: int = 10
) -> Dict[str, Any]:
    """Espera a que llegue un email de RollerCoin con codigo de verificacion."""
    import time

    inicio = time.time()
    desde_ts = time.time() - 300  # solo emails de los ultimos 5 min

    while time.time() - inicio < timeout_s:
        res = buscar_codigos_rollercoin(email, app_password, desde_ts=desde_ts)
        if res.get("status") == "ok" and res.get("codigos"):
            for c in res["codigos"]:
                if c.get("codigo"):
                    return {
                        "status": "ok",
                        "codigo": c["codigo"],
                        "asunto": c["asunto"],
                        "uid": c["uid"],
                    }
        time.sleep(intervalo_s)

    return {"status": "error", "error": "no se recibio codigo de verificacion en %d s" % timeout_s}


def estado_gmail() -> Dict[str, Any]:
    estado = _cargar_estado()
    return {
        "ultimo_uid_procesado": estado.get("ultimo_uid", 0),
        "ultimo_email_ts": estado.get("ultimo_email_ts", 0),
        "imap_host": _IMAP_HOST,
        "imap_port": _IMAP_PORT,
    }
