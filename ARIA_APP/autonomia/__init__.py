# -*- coding: utf-8 -*-
"""ARIA Dark Factory - paquete de autonomia amplia (nivel 4).

Regla v2: sin puertos, sin localhost, sin servidor HTTP, sin dependencias nuevas.
Todo corre dentro del mismo proceso PyQt5 (QTimer + senales Qt).
La comunicacion con ASAGI es via archivo compartido (data/dark_factory_state.json)
y se sincroniza con el enlace existente (gist/ADB), nunca via red local.
"""
from .guardia import AutonomiaGuardia
from .runtime import DarkRuntime
from .scout import DarkScout
from .agent import DarkAgent
from .capability import SharedCapability

__all__ = [
    "AutonomiaGuardia",
    "DarkRuntime",
    "DarkScout",
    "DarkAgent",
    "SharedCapability",
]
