"""Comandos de radio delegados al skill desktop existente."""

import re

import radio as _radio

NOMBRE = "radio"


def manejar(shell, texto):
    accion = (
        ("listar", None)
        if re.match(
            r"^(?:lista radios|canales de radio|que radios hay|emisoras disponibles)$",
            texto.strip(),
            re.IGNORECASE,
        )
        else _radio.parsear(texto)
    )
    if not accion and re.match(
        r"^(?:pon(?:me)?|dale|abre|quiero(?: escuchar)?|escuchemos)\s+(?:la\s+)?radio(?:\s+.+)?$",
        texto.strip(),
        re.IGNORECASE,
    ):
        accion = ("poner", None)
    if not accion:
        return False
    tipo, canal = accion
    shell.entrada.clear()
    shell._linea(texto, "user")
    if tipo == "apagar":
        respuesta = "No hay una radio iniciada por ARIA."
    elif tipo == "estado":
        respuesta = "La radio esta disponible como catalogo local; la reproduccion requiere una ruta de red autorizada."
    elif tipo == "siguiente":
        respuesta = "La reproduccion de streams esta desactivada hasta conectarla al PermissionEngine."
    elif tipo == "listar":
        respuesta = "Canales SomaFM: %s." % ", ".join(
            c["titulo"] for c in _radio.listar_canales()
        )
    elif tipo == "poner" and canal:
        respuesta = (
            "SomaFM: %s (%s). %s. No inicio el stream porque ARIA desktop aun no tiene PermissionEngine para esa salida de red."
            % (canal["titulo"], canal["id"], canal["nota"])
        )
    else:
        canales = ", ".join(c["titulo"] for c in _radio.listar_canales())
        respuesta = (
            "Canales locales: %s. La reproduccion externa esta desactivada hasta autorizarla."
            % canales
        )
    shell._linea(respuesta, "aria")
    return True
