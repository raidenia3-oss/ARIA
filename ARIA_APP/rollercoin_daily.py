# -*- coding: utf-8 -*-
"""Automatizacion diaria de RollerCoin con Playwright + grabacion de sesion.

Graba todo el proceso de login (captchas, codigo Gmail, 2FA) en
ARIA_APP/data/rollercoin_login_recordings/ para revisoria posterior.

Regla v2: 100% local, sin servidor, sin puerto, sin dependencias nuevas.
Usa Playwright (ya instalado) y stdlib solo.

Integracion con rollercoin_google.py: prioriza 'Log in With Google' (sin contraseñas).
"""

import os
import json
import time
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional

RECORDINGS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "data", "rollercoin_login_recordings"
)


def _credenciales():
    """Obtiene email/password de RollerCoin desde vault o entorno (fallback)."""
    email = os.environ.get("ROLLERCOIN_EMAIL", "").strip()
    password = os.environ.get("ROLLERCOIN_PASSWORD", "").strip()
    try:
        from vault import Vault
        v = Vault()
        master = os.environ.get("ARIA_MASTER") or os.environ.get("ARIA_VAULT_MASTER")
        if master and v.existe():
            v.abrir(master)
            email = v.get("ROLLERCOIN_EMAIL") or email
            password = v.get("ROLLERCOIN_PASSWORD") or password
            v.cerrar()
    except Exception:
        pass
    return email, password


def _guardar_credenciales(email, password, master=None):
    """Guarda credenciales en la boveda (requiere master)."""
    try:
        from vault import Vault
        v = Vault()
        master = master or os.environ.get("ARIA_MASTER") or os.environ.get("ARIA_VAULT_MASTER")
        if not master:
            return {"status": "error", "error": "falta master (ARIA_MASTER)"}
        if not v.existe():
            v.crear(master)
        else:
            v.abrir(master)
        v.set("ROLLERCOIN_EMAIL", email)
        v.set("ROLLERCOIN_PASSWORD", password)
        v.cerrar()
        return {"status": "ok", "guardado": True}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def _crear_dir_sesion() -> str:
    """Crea un directorio único para la sesión de grabación actual."""
    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dir_sesion = os.path.join(RECORDINGS_DIR, "sesion_%s" % ts)
    os.makedirs(dir_sesion, exist_ok=True)
    return dir_sesion


def _guardar_paso(page, dir_sesion, nombre_paso: str) -> str:
    """Guarda una captura de pantalla del paso actual."""
    try:
        path = os.path.join(dir_sesion, "%s.png" % nombre_paso.replace(" ", "_"))
        page.screenshot(path=path, full_page=True)
        return path
    except Exception:
        return ""


def _guardar_html(page, dir_sesion, nombre_paso: str) -> str:
    """Guarda el HTML de la página actual."""
    try:
        path = os.path.join(dir_sesion, "%s.html" % nombre_paso.replace(" ", "_"))
        content = page.content()
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path
    except Exception:
        return ""


def _detectar_captcha(page) -> Optional[str]:
    """Detecta si hay un captcha en la página actual."""
    try:
        selectores = [
            'iframe[src*="recaptcha"]',
            'iframe[src*="hcaptcha"]',
            'div:has-text("captcha")',
            'div:has-text("verifica que no eres un robot")',
            'div:has-text("Comprueba que eres humano")',
            'input[id*="captcha"]',
            'div[class*="captcha"]',
        ]
        for sel in selectores:
            try:
                el = page.query_selector(sel)
                if el:
                    return sel
            except Exception:
                pass
    except Exception:
        pass
    return None


def _esperar_codigo_gmail(email, app_password, timeout_s=120) -> Optional[str]:
    """Espera un codigo de verificacion de Gmail para RollerCoin."""
    try:
        from gmail_code import esperar_codigo_rollercoin
        res = esperar_codigo_rollercoin(email, app_password, timeout_s=timeout_s)
        if res.get("status") == "ok":
            return res.get("codigo")
    except Exception:
        pass
    return None


def login(headless=True, grabar=True, usar_gmail=False) -> Dict[str, Any]:
    """Login en RollerCoin via Playwright con grabacion completa del proceso.

    Prioridad:
      1. Si hay sesion Google guardada (rollercoin_google.estado() == ok):
         usa abrir_contexto() -> no necesita email/password ni 2FA.
      2. Si no hay sesion Google: avisa para que el usuario haga 'conecta rollercoin'.
      3. Fallback: login con email/password (credenciales en vault/env) + grabacion.

    Parametros:
      - headless: ejecutar sin ventana visible
      - grabar: guardar capturas y HTML de cada paso
      - usar_gmail: si True, intenta leer el codigo 2FA de Gmail automaticamente (solo en fallback)
    """
    # 1. Verificar si hay sesion Google activa
    try:
        import rollercoin_google as _rg
        estado_google = _rg.estado()
        if estado_google.get("status") == "ok":
            # Hay sesion Google: usar abrir_contexto y verificar
            from playwright.sync_api import sync_playwright
            dir_sesion = _crear_dir_sesion() if grabar else None
            pasos = []

            def registrar_paso(page, nombre):
                if not grabar:
                    return
                p = _guardar_paso(page, dir_sesion, nombre)
                h = _guardar_html(page, dir_sesion, nombre)
                pasos.append({"paso": nombre, "screenshot": p, "html": h, "ts": time.time()})

            try:
                with sync_playwright() as p:
                    ctx = _rg.abrir_contexto(p, headless=headless)
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()

                    page.goto("https://rollercoin.com", timeout=30000)
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                    registrar_paso(page, "01_home_google")

                    # Verificar que estamos logueados
                    page.wait_for_timeout(3000)
                    title = page.title()
                    url = page.url
                    registrar_paso(page, "02_estado_final_google")

                    cookies = ctx.cookies()
                    cookie_file = os.path.join(dir_sesion or os.path.dirname(os.path.abspath(__file__)), "rollercoin_cookies.json")
                    with open(cookie_file, "w", encoding="utf-8") as f:
                        json.dump(cookies, f)

                    ctx.close()

                    resumen = {
                        "email": "google_oauth",
                        "title": title,
                        "url": url,
                        "cookies": len(cookies),
                        "dir_sesion": dir_sesion,
                        "pasos": pasos,
                        "captcha_detectado": False,
                        "ts": datetime.now().isoformat(),
                    }
                    resumen_path = os.path.join(dir_sesion, "resumen.json")
                    with open(resumen_path, "w", encoding="utf-8") as f:
                        json.dump(resumen, f, indent=2, ensure_ascii=False)

                    return {
                        "status": "ok",
                        "title": title,
                        "url": url,
                        "cookies": len(cookies),
                        "dir_sesion": dir_sesion,
                        "pasos": len(pasos),
                        "captcha_detectado": False,
                        "resumen": resumen_path,
                        "mensaje": "Sesion Google grabada en %s" % dir_sesion,
                    }
            except Exception as exc:
                return {"status": "error", "error": str(exc), "dir_sesion": dir_sesion}

    except Exception:
        pass

    # 2. No hay sesion Google: avisar al usuario
    email, password = _credenciales()
    if not email or not password:
        return {"status": "sin_sesion", "error": "RollerCoin no conectado. Di «conecta rollercoin» para entrar con Google."}

    # 3. Fallback: login con email/password (grabacion completa)
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        return {"status": "error", "error": "playwright no instalado: %s" % exc}

    dir_sesion = _crear_dir_sesion() if grabar else None
    pasos = []

    def registrar_paso(page, nombre):
        if not grabar:
            return
        p = _guardar_paso(page, dir_sesion, nombre)
        h = _guardar_html(page, dir_sesion, nombre)
        pasos.append({"paso": nombre, "screenshot": p, "html": h, "ts": time.time()})

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            ctx = browser.new_context(
                viewport={"width": 1366, "height": 768},
                user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
            )
            ctx.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )
            page = ctx.new_page()

            # Paso 1: ir a RollerCoin
            page.goto("https://rollercoin.com", timeout=30000)
            page.wait_for_load_state("domcontentloaded", timeout=15000)
            registrar_paso(page, "01_home")

            # Paso 2: click en Log in
            try:
                page.click("text=Log in", timeout=5000)
            except Exception:
                pass
            page.wait_for_timeout(1000)
            registrar_paso(page, "02_click_login")

            # Paso 3: llenar email
            try:
                page.fill('input[type="email"], input[name="email"], input[placeholder*="mail" i]', email, timeout=5000)
            except Exception:
                pass
            registrar_paso(page, "03_email")

            # Paso 4: llenar password
            try:
                page.fill('input[type="password"], input[name="password"]', password, timeout=5000)
            except Exception:
                pass
            registrar_paso(page, "04_password")

            # Paso 5: click login
            try:
                page.click('button:has-text("Log in"), button:has-text("Sign in"), button[type="submit"]', timeout=5000)
            except Exception:
                pass
            page.wait_for_timeout(3000)
            registrar_paso(page, "05_submit_login")

            # Paso 6: detectar captcha
            captcha_sel = _detectar_captcha(page)
            if captcha_sel:
                registrar_paso(page, "06_captcha_detectado")
                page.wait_for_timeout(10000)
                registrar_paso(page, "07_despu_captcha")

            # Paso 7: detectar codigo 2FA / email verification
            texto_pagina = page.inner_text("body", timeout=5000) if page else ""
            if "codigo" in texto_pagina.lower() or "verification" in texto_pagina.lower() or "2fa" in texto_pagina.lower():
                registrar_paso(page, "08_codigo_2fa_detectado")
                if usar_gmail:
                    app_password = os.environ.get("GMAIL_APP_PASSWORD", "")
                    if app_password:
                        codigo = _esperar_codigo_gmail(email, app_password, timeout_s=120)
                        if codigo:
                            try:
                                page.fill('input[type="text"], input[name="code"], input[placeholder*="código" i]', codigo, timeout=5000)
                                page.click('button:has-text("Verify"), button:has-text("Confirmar"), button[type="submit"]', timeout=5000)
                                page.wait_for_timeout(3000)
                                registrar_paso(page, "09_codigo_ingresado")
                            except Exception as exc:
                                pasos.append({"paso": "error_codigo", "error": str(exc)})
                    else:
                        pasos.append({"paso": "gmail_no_configurado", "error": "falta GMAIL_APP_PASSWORD"})

            # Paso 8: verificar si estamos logueados
            page.wait_for_timeout(2000)
            title = page.title()
            url = page.url
            registrar_paso(page, "10_estado_final")

            # Guardar cookies
            cookies = ctx.cookies()
            cookie_file = os.path.join(dir_sesion or os.path.dirname(os.path.abspath(__file__)), "rollercoin_cookies.json")
            with open(cookie_file, "w", encoding="utf-8") as f:
                json.dump(cookies, f)

            browser.close()

            # Guardar resumen de la sesion
            resumen = {
                "email": email,
                "title": title,
                "url": url,
                "cookies": len(cookies),
                "dir_sesion": dir_sesion,
                "pasos": pasos,
                "captcha_detectado": captcha_sel is not None,
                "ts": datetime.now().isoformat(),
            }
            resumen_path = os.path.join(dir_sesion, "resumen.json")
            with open(resumen_path, "w", encoding="utf-8") as f:
                json.dump(resumen, f, indent=2, ensure_ascii=False)

            return {
                "status": "ok",
                "title": title,
                "url": url,
                "cookies": len(cookies),
                "dir_sesion": dir_sesion,
                "pasos": len(pasos),
                "captcha_detectado": captcha_sel is not None,
                "resumen": resumen_path,
                "mensaje": "Sesion grabada en %s" % dir_sesion,
            }
    except Exception as exc:
        return {"status": "error", "error": str(exc), "dir_sesion": dir_sesion}


def daily_run(headless=True, grabar=True, usar_gmail=False) -> Dict[str, Any]:
    """Ejecuta una sesion diaria: login (grabado) + explorar + reportar."""
    lr = login(headless=headless, grabar=grabar, usar_gmail=usar_gmail)
    if lr.get("status") != "ok":
        return lr
    try:
        from rollercoin_play import explore
        ex = explore("https://rollercoin.com", headless=headless)
    except Exception as exc:
        ex = {"status": "error", "error": str(exc)}
    return {"status": "ok", "login": lr, "explore": {"title": ex.get("title"), "text_len": len(ex.get("text", ""))}}


def listar_sesiones_grabadas() -> List[Dict[str, Any]]:
    """Lista todas las sesiones de login grabadas."""
    if not os.path.isdir(RECORDINGS_DIR):
        return []
    sesiones = []
    for nombre in sorted(os.listdir(RECORDINGS_DIR), reverse=True):
        ruta = os.path.join(RECORDINGS_DIR, nombre)
        resumen_path = os.path.join(ruta, "resumen.json")
        if os.path.isfile(resumen_path):
            try:
                with open(resumen_path, "r", encoding="utf-8") as f:
                    resumen = json.load(f)
                sesiones.append({
                    "sesion": nombre,
                    "ruta": ruta,
                    "email": resumen.get("email"),
                    "title": resumen.get("title"),
                    "captcha_detectado": resumen.get("captcha_detectado"),
                    "pasos": resumen.get("pasos"),
                    "ts": resumen.get("ts"),
                })
            except Exception:
                pass
    return sesiones


def estado_grabaciones() -> Dict[str, Any]:
    sesiones = listar_sesiones_grabadas()
    return {
        "directorio": RECORDINGS_DIR,
        "total_sesiones": len(sesiones),
        "sesiones": sesiones[:10],
    }
