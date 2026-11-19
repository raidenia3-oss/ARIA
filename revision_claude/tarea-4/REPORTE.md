# Revision Claude — Tarea 4 (wake-word + cierre de pendientes + auditoría)

## Wake-word local (stdlib / sin deps nuevas)

Ya existía en `ARIA_APP/aria_va_core.py:1655` (`is_wake`) y `:1669` (`strip_wake`), con palabras clave `["hey aria", "hola aria", "ok aria", "oye aria", "aria"]`. `"aria"` a secas solo cuenta si va al principio (patrón anclado al inicio con `\b`). Usa `speech_recognition` (ya instalado, no dep nueva) para entrada de micrófono continuo.

Test de lógica (patrón + strip): 8/8 casos OK. Incluye "aria pon radio groovesalad" -> wake=True, cmd="pon radio groovesalad", y "¿qué hace ARIA?" -> wake=False (no se despierta por mención pasiva).

Veredicto: wake-word local viable con deps existentes; no requiere deps nuevas. No se modificó nada.

## ERRORES_REPLICADOS.md

Estado: CERRADO (CIERRE 9-nov-2026, regla v2). Los dos ítems originales se cerraron como no aplicables:
1. `desktop_tray.py`/`pystray`: la bandeja usa `PyQt5.QSystemTrayIcon` (`bandeja_sistema.py`), no `pystray`.
2. `frontend/index.html`: HTML legado web, no afecta al desktop PyQt5.
El backend FastAPI es legado deprecated, no se arranca desde `aria_main.py` ni `desktop_ui.py`.

No se modificó nada.

## MEJORAS_REFERENCIAS.md

Estado: CERRADO (CIERRE 9-nov-2026, regla v2). Fases 1-6 marcadas completadas (2026-08-30/31). Bajo regla v2 no se activan nuevas fases. Ítems abiertos requieren dep nueva y quedan documentados (bloqueados):
- Descargar modelos Vosk/openWakeWord para STT/wake word offline — bloqueado (regla v2, dep nueva).
- Migrar frontend a React + Vite — bloqueado (regla v2, interfaz navegador/HTML servido).

No se modificó nada.

## Scripts muertos -> cuarentena

Ya estaban aislados en `ARIA_APP/cuarentena/` (9 archivos + LEEME.md): `_start_server.py`, `_start_server2.py`, `_uvicorn_aura.py`, `_start_webview.py`, `_test_webview.py`, `_test_import3.py`, `_start_aura.py`, `_aura_backend_only.py`, `_diag_paths.py`. No hay scripts `_*.py` sueltos en la raíz de `ARIA_APP` (solo `__init__.py`). Nada que mover.

No se modificó nada.

## Auditoría servidor/localhost (regla v2)

Se grepeó `ARIA_APP/*.py` por `http.server|uvicorn|socketserver|flask|FastAPI|127.0.0.1|localhost|0.0.0.0|::1|bind\(|listen\(|port=|:8000|:8002|:8080|:11434|:11500`.

Hallazgos por categoría:

A) `cuarentena/` — aislados, no se ejecutan. OK.

B) `backend/` — legado deprecated (FastAPI). No se arranca desde el desktop PyQt5 (`aria_main.py`/`desktop_ui.py`). Contiene `uvicorn.run`, `http://localhost:8000`, referencias a Ollama/Jan/Qdrant en localhost. OK bajo regla v2 (no es el camino activo).

C) `ai_providers.py` — URLs `http://localhost:11434` (Ollama) como cliente que verifica disponibilidad externa. No levanta servidor. OK.

D) `app_native.py` — `http://localhost:8000/health` como cliente que chequea el backend legacy. OK.

E) `aria_browser.py` — Chrome con `--remote-debugging-port` + `http://127.0.0.1:<PORT>/json/version`. Es cliente de Chrome (que el usuario abre), no servidor de ARIA. OK.

F) `lan.py` — `socket.bind`/`socket.listen` en TCP/UDP/RFCOMM de proceso único. Explícitamente aprobado por KILO_PROMPT.md:49 ("socket TCP/UDP/RFCOMM de proceso único"). OK.

G) `correo.py` — Device Code Flow, sin servidor local. OK.

Veredicto: no hay servidor/localhost que ARIA levante en el camino activo (PyQt5 standalone). Todo lo que apunta a localhost es cliente opcional a servicios externos o legado deprecated no usado.

## Cambios en esta tarea

Ningún archivo modificado. Todo ya estaba implementado/cerrado. Se dejan los archivos en su estado actual para que Claude revise.

## Carpeta de revisión

Este reporte vive en `revision_claude/tarea-4/REPORTE.md`.
