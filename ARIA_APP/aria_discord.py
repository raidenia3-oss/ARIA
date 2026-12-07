# -*- coding: utf-8 -*-
"""Puente de control remoto por Discord para ARIA (proceso aparte, sin GUI).

Responde solo a mensajes que empiecen con "aria ", usa el mismo canal que
ASAGI y aplica el mismo anti-bucle (maximo 1 respuesta por minuto y 6 por
hora). Discord nunca ejecuta herramientas de ARIA.

Uso: define ARIA_DISCORD_TOKEN y ARIA_DISCORD_USERS (y opcional
ARIA_DISCORD_CHANNEL_ID), luego:
    python aria_discord.py
"""
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from remote_discord import iniciar  # noqa: E402
from discord_bridge import DiscordBridge  # noqa: E402


def _brain_responder():
    import aria_va_core
    brain = aria_va_core.LocalAIBrain()

    def responder(texto):
        try:
            return brain.chat(texto).get("response", "...")
        except Exception as exc:
            return "error: %s" % exc
    return responder, brain


def main():
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(AQUI, ".env"))
    except Exception:
        pass
    prefijo = os.environ.get("ARIA_DISCORD_PREFIX", "aria").strip()
    canal_id = os.environ.get("ARIA_DISCORD_CHANNEL_ID", "").strip() or None
    token = os.environ.get("ARIA_DISCORD_TOKEN", "").strip()
    ids = os.environ.get("ARIA_DISCORD_USERS", "").replace(" ", "")
    autorizados = [int(x) for x in ids.split(",") if x.isdigit()]

    responder, brain = _brain_responder()
    res, _ = iniciar(responder, token=token, autorizados=autorizados,
                     prefijo=prefijo, canal_id=canal_id)
    print("[ARIA-Discord]", res, flush=True)
    if not res.get("ok"):
        return

    # Puente de salida: vigía del enlace -> canal Discord (ASAGI -> ARIA por Discord)
    bridge = DiscordBridge(
        brain, token=token, canal_id=canal_id,
        autorizados=autorizados, prefijo=prefijo,
    )
    br = bridge.iniciar()
    print("[ARIA-Discord-Bridge]", br, flush=True)

    print("Control remoto activo. Ctrl+C para salir.", flush=True)
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
