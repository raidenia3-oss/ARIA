"""Planificacion local de tareas, sin ejecutar acciones automaticamente."""

import re

NOMBRE = "orquesta"
_PATRON = re.compile(r"^orquesta(?:\s+(.*))?$", re.IGNORECASE)


def manejar(shell, texto):
    match = _PATRON.match(texto.strip())
    if not match:
        return False
    tarea = (match.group(1) or "").strip()
    shell.entrada.clear()
    shell._linea(texto, "user")
    if not tarea or tarea.lower() in ("estado", "ayuda"):
        import comandos

        shell._linea(
            "Comandos modulares disponibles: %s. Di «orquesta <tarea>» para pedir un plan; no ejecutare acciones sin una orden aparte."
            % ", ".join(comandos.disponibles()),
            "aria",
        )
        return True
    prompt = (
        "Prepara un plan breve y ordenado para esta tarea. No ejecutes acciones, "
        "no abras aplicaciones ni uses herramientas. Indica pasos, riesgos y "
        "que informacion falta si la hay. Responde en espanol.\n\nTAREA: " + tarea[:500]
    )
    shell._lanzar_retro(
        texto, lambda: str(shell.responder(prompt) or "No pude preparar el plan.")
    )
    return True
