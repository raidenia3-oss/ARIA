"""Comandos de VS Code: instalar extension ARIA Copilot y configurar el bridge stdio."""

import os
import re
import shutil
import subprocess

NOMBRE = "vscode"

_ARIA_APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_VSIX = os.path.join(_ARIA_APP, "vscode-extension", "aria-copilot-1.0.0.vsix")
_BRIDGE = os.path.join(_ARIA_APP, "aria_vscode_bridge.py")


def _code_exe():
    return shutil.which("code") or shutil.which("code.cmd")


def estado():
    code = _code_exe()
    if not code:
        return {"status": "sin_code", "texto": "VS Code (code) no esta en PATH."}
    try:
        out = subprocess.run(
            [code, "--list-extensions"], capture_output=True, text=True, timeout=30
        )
        instalada = "aria-copilot" in (out.stdout or "").lower()
    except Exception as e:
        return {"status": "error", "texto": "Error consultando extensiones: %s" % e}
    return {
        "status": "ok" if instalada else "sin_extension",
        "texto": "VS Code OK; extension ARIA Copilot %s."
        % ("instalada" if instalada else "NO instalada"),
        "code": code,
        "vsix": os.path.isfile(_VSIX),
        "bridge": os.path.isfile(_BRIDGE),
    }


def instalar():
    code = _code_exe()
    if not code:
        return {"status": "sin_code", "texto": "VS Code (code) no esta en PATH."}
    if not os.path.isfile(_VSIX):
        return {"status": "sin_vsix", "texto": "No se encontro el VSIX en %s." % _VSIX}
    try:
        r = subprocess.run(
            [code, "--install-extension", _VSIX],
            capture_output=True, text=True, timeout=120,
        )
        ok = r.returncode == 0
        return {
            "status": "ok" if ok else "error",
            "texto": ("Extension instalada OK." if ok else "Fallo al instalar: %s" % (r.stderr or r.stdout)),
        }
    except Exception as e:
        return {"status": "error", "texto": "Error: %s" % e}


def manejar(shell, texto):
    t = texto.strip().lower()
    if not re.match(r"^(?:vscode|vs code|visual studio code|instala vscode|estado vscode|configura vscode)", t):
        return False
    shell.entrada.clear()
    shell._linea(texto, "user")
    if "instala" in t or "configura" in t:
        r = instalar()
    elif "estado" in t:
        r = estado()
    else:
        r = estado()
        if r.get("status") != "ok":
            r2 = instalar()
            r = r2 if r2.get("status") == "ok" else r
    shell._linea(r.get("texto", "Sin resultado."), "aria")
    if r.get("status") == "ok":
        shell._linea(
            "Bridge stdio disponible en %s (usalo en VS Code para LLM local sin servidor)."
            % _BRIDGE,
            "aria",
        )
    return True
