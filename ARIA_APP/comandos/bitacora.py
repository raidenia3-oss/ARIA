"""Comandos para consultar la bitacora recibida de ASAGI."""

import re
import time

NOMBRE = "bitacora"
_PATRON = re.compile(
    r"^(?:qu[eé]\s+(?:hizo|hizo\s+el)\s+(?:el\s+)?(?:celular|asagi)|"
    r"bit[aá]cora\s+(?:del\s+)?(?:celular|asagi)|"
    r"resumen\s+(?:del\s+)?(?:celular|asagi))$",
    re.IGNORECASE,
)


def manejar(shell, texto):
    consulta = " ".join(texto.strip().lower().split())
    if not _PATRON.match(consulta):
        return False
    shell.entrada.clear()
    shell._linea(texto, "user")
    try:
        import bitacora

        entrada = bitacora.leer()
    except Exception:
        shell._linea("No pude leer la bitacora del celular.", "aria")
        return True
    if not entrada:
        shell._linea(
            "Aun no hay bitacora del celular. ASAGI la envia una vez al dia con los pendientes nuevos.",
            "aria",
        )
        return True
    edad = time.time() - (entrada.get("ts") or 0)
    cuando = (
        "hace %d h" % int(edad // 3600)
        if edad >= 3600 and edad < 86400
        else ("hace %d dias" % int(edad // 86400) if edad >= 86400 else "hace poco")
    )
    shell._linea(
        "ASAGI: %s (%s)." % (str(entrada.get("texto", ""))[:500], cuando), "aria"
    )
    return True
