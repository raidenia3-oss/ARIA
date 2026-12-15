# -*- coding: utf-8 -*-
"""Guard anti-slop (basado en el video "Al fin se resolucion el problema #1 de Claude (slop IA)").

Detecta y limpia las frases de relleno tipicas del "slop IA" (promesas de resumen,
conclusion, observacion o relleno sin sustento). Implementacion stdlib pura.
"""

import re

PATRONES = (
    "en resumen",
    "en conclusion",
    "en conclusión",
    "en esencia",
    "en definitiva",
    "como podemos ver",
    "como se ha mencionado",
    "se puede observar que",
    "es evidente que",
    "es importante destacar",
    "para ser claro",
    "en pocas palabras",
    "para resumir",
    "en general, esto significa",
)

_PATTERNS_COMPILED = tuple(re.compile(p, re.IGNORECASE) for p in PATRONES)


def es_slop(texto):
    """Devuelve True si el texto contiene alguna frase de slop conocida."""
    if not texto:
        return False
    return any(p.search(texto) for p in _PATTERNS_COMPILED)


def limpiar_slop(texto):
    """Elimina las frases de slop y normaliza espacios."""
    if not texto:
        return texto
    out = texto
    for p in _PATTERNS_COMPILED:
        out = p.sub("", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def listar_slop(texto):
    """Devuelve las frases de slop presentes en el texto."""
    if not texto:
        return []
    return [p.pattern for p in _PATTERNS_COMPILED if p.search(texto)]
