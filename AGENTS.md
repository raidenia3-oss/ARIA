# REGLA FIJA DE ARIA (versiÛn 2, reemplaza a la anterior)
ARIA es una aplicaciÛn de escritorio (PyQt5) en UN solo proceso. ARIA NO se construye sobre servidores ni servicios: todo lo que necesita para arrancar y pensar vive dentro de su propio proceso o en archivos locales.
ARIA SÕ puede usar internet (como una persona con un navegador): buscar, descargar, consultar p·ginas o APIs p˙blicas. Eso es una CAPACIDAD (skill), no una dependencia.

## REGLA DE EJECUCI”N ó No trabarse ni demorarse (2026-12-12, pedido de Daniel)
1. Todo comando va con timeout explÌcito (bash: 30ñ120 s; nunca esperar sin lÌmite). Si vence, cortar, anotar el error exacto y seguir por otra vÌa.
2. Proceso que tarda >3 min: pasarlo a background con PID registrado o abandonarlo y reportarlo; nunca bloquear la tarea esper·ndolo en silencio.
3. Si una herramienta falla 2 veces seguidas con el mismo error (p. ej. MCP caÌdo, CDP sin conexiÛn): no reintentar lo mismo; cambiar de vÌa (yt-dlp, webfetch, lectura directa) y decirlo en 1 lÌnea.
4. Trabajar en pasos cortos verificables: editar ? compilar/probar ? reciÈn seguir. Nada de tandas largas sin comprobar.
5. Prohibido dejar una tarea "casi lista" sin decir el bloqueo exacto: al terminar, lo hecho va verificado y lo pendiente va con causa concreta y siguiente paso.
6. Ante duda de ruta/herramienta: m·ximo 2 comprobaciones r·pidas (Test-Path, versiÛn). Si no aparece, parar de buscar y entregar lo verificable.

NO (prohibido):
1. Abrir puertos o servidores: ARIA nunca "escucha" (bind/listen, http.server, socketserver, Flask, FastAPI, uvicorn, aiohttp.web, Axum, Tauri/Electron con servidor, servidor WebSocket).
2. Hablar con servicios de la propia PC para funcionar: nada de localhost / 127.0.0.1 / ::1 / 0.0.0.0 ni puertos 8000, 8002, 8080, 11434, 11500. Incluye Ollama, llama-server, LM Studio y cualquier endpoint "OpenAI-compatible" local.
3. Necesitar internet para arrancar o para lo b·sico: sin red, ARIA debe arrancar, mostrar su interfaz, usar su memoria, sus skills locales y su LLM local.
4. Interfaz en navegador o HTML servido. Procesos de fondo que abran puertos "para probar".
5. Dependencias nuevas sin aprobaciÛn: no instales paquetes por tu cuenta; repÛrtalo como "DEPENDENCIA PROPUESTA: <nombre> | motivo | alternativa stdlib".

SÕ (permitido y deseado):
- Salir a internet desde skills de red (buscar en la web, descargar un archivo, whois, consultar una API p˙blica) usando solo la biblioteca est·ndar (urllib.request / http.client / ssl). Cada salida pasa por el PermissionEngine, queda en el log (dominio, motivo, resultado) y falla cerrado si no hay permiso.
- Ejecutar herramientas del sistema como subprocesos o pipes (nmap, whois, tor, tcpdump...), con permiso.
- LLM dentro del mismo proceso, o proceso hijo por stdin/stdout; datos en SQLite o archivos; llamadas directas entre mÛdulos y seÒales de Qt.

SKILLS QUE ARIA CREE: solo biblioteca est·ndar. No instalan paquetes, no abren puertos, no hablan con localhost.
EJEMPLOS. BIEN: urllib.request.urlopen("https://ejemplo.com") dentro de una skill web_fetch. MAL: uvicorn.run(...), socket.listen(), http.server, urlopen("http://127.0.0.1:11434").
LEGADO (no extender, no arrancar, no borrar sin orden): backend/ (FastAPI), v5/, v6/axum-poc, packages/backend, aura-v5-tauri-webgpu.
VERIFICACI”N: la guardia falla si ARIA escucha en un puerto o se conecta a loopback. NO falla por conexiones salientes a internet hechas desde skills de red.

# AURA OS v2.0 ‚Äî Instrucciones de Desarrollo

## ‚õî REGLA CR√çTICA ‚Äî Nunca terminar procesos del usuario

**Incidente del 2026-10-19**: ARIA ejecut√≥ `taskkill /F /IM chrome.exe` para
intentar leer la base de cookies del navegador y **cerr√≥ las ~28 ventanas de
Chrome que el usuario ten√≠a abiertas**. Tambi√©n cerr√≥ procesos de Edge. Eso no
se repite ni por error ni por "optimizaci√≥n".

Regla inviolable, para cualquier agente, script o skill de este repo:

1. **Nunca** uses `taskkill /IM`, `Stop-Process -Name`, `killall`, `pkill -f <lenguaje>`
   ni `wmic process ... delete`. Matar por nombre de imagen mata procesos que
   nadie eligi√≥, incluyendo ventanas abiertas del usuario.
2. **Nunca** cierres navegadores, exploradores de archivos, editores, terminales
   ni aplicaciones del usuario (Chrome, Edge, Firefox, explorer.exe, Code,
   Notepad, cmd, WhatsApp, Discord, Spotify, Steam, ‚Ä¶).
3. Solo se terminan procesos **con PID expl√≠cito** y **verificando que ARIA los
   cre√≥** (descendiente del proceso de ARIA o registrado por ella).
4. Para inspeccionar sin tocar nada: `Get-Process`, `Get-CimInstance
   Win32_Process`, o la skill `process_list`.
5. Para cerrar: skill `process_terminate` con PID, o
   `ARIA_APP/backend/process_guard.py::safe_terminate()`.
6. Si una tarea parece requerir cerrar el navegador del usuario, **est√° mal
   planteada**: usa una v√≠a no destructiva (perfil separado de Chrome con
   `--user-data-dir`, `yt-dlp --cookies-from-browser` sin matar nada, descarga
   directa, etc.).

El guard vive en `ARIA_APP/backend/process_guard.py` y est√° verificado por el
gate `tests/gates/test_process_guard.py` (falla si alguien reintroduce un kill
por nombre). El filtro de shell `ARIA_APP/backend/safety_filter.py` bloquea los
comandos de kill masivo antes de ejecutarlos.

## Build (Windows ‚Äî PowerShell)
```powershell
cd C:\Users\User\Downloads\AURA
# ARIA OS v4.0 ‚Äî Desktop Standalone (sin HTTP, sin servidores)
.venv\Scripts\python.exe -m PyInstaller --onefile --windowed --name "AURA OS" ^
  --add-data "AURA_APP\frontend;frontend" ^
  --add-data "ai_providers.py;." ^
  --hidden-import ai_providers ^
  --hidden-import backend.skills --hidden-import backend.skills.registry ^
  --hidden-import backend.skills.system ^
  --hidden-import backend.skills.system.status --hidden-import backend.skills.system.time ^
  --hidden-import backend.skills.system.ping --hidden-import backend.skills.system.scan ^
  --hidden-import backend.skills.system.whois --hidden-import backend.skills.system.open ^
  --hidden-import backend.skills.system.volume --hidden-import backend.skills.system.lock ^
  --hidden-import backend.skills.system.apps --hidden-import backend.skills.system.screenshot ^
  --hidden-import backend.skills.system.memory ^
  --hidden-import backend.skills.web --hidden-import backend.skills.web.search ^
  --hidden-import backend.skills.web.weather ^
  --hidden-import backend.skills.files --hidden-import backend.skills.files.list ^
  --hidden-import backend.skills.files.read --hidden-import backend.skills.files.write ^
  --hidden-import backend.memory --hidden-import backend.memory.working ^
  --hidden-import backend.memory.short_term --hidden-import backend.memory.long_term ^
  --hidden-import backend.proactive.engine --hidden-import backend.evolution.engine ^
  --hidden-import backend.learning.compound --hidden-import backend.api.compat ^
  --hidden-import AURA_APP.desktop_ui ^
  --hidden-import AURA_APP.aria_logic_engine ^
  --hidden-import desktop_tray ^
  --hidden-import auto_start ^
  --hidden-import PyQt5 --hidden-import PyQt5.QtWidgets ^
  --hidden-import PyQt5.QtCore ^
  --hidden-import PyQt5.QtGui ^
  --collect-all fastapi --collect-all uvicorn --collect-all pywebview ^
  --noconfirm AURA_APP\aria_main.py
```

### Ejecuci√≥n v4.0 (Standalone Desktop)
```powershell
# Sin servidor HTTP ‚Äî desktop nativo con IPC interna
.venv\Scripts\python.exe AURA_APP\aria_main.py
```

## Start / Stop / Status
```powershell
.\aura-os\scripts\start-aura-app.ps1 -Exe      # Lanza dist\AURA OS.exe
.\aura-os\scripts\start-aura-app.ps1            # Lanza con python (dev)
.\aura-os\scripts\start-aura-app.ps1 -Stop
.\aura-os\scripts\start-aura-app.ps1 -Status
```

## Validaci√≥n r√°pida
```powershell
curl.exe -s http://localhost:8000/health
curl.exe -s http://localhost:8000/api/system/status
curl.exe -s http://localhost:8000/chat/tools | ConvertFrom-Json | Measure-Object
```

## ARIA OS v5.0 (Electron + React + Three.js) ‚Äî en `v5/`
```powershell
cd C:\Users\User\Downloads\AURA\v5
npm install            # deps (React 19, Three, Electron 31, framer-motion, zustand)
npm run dev            # Vite + Electron (auto-start del backend FastAPI v4 en :8000)
npm run typecheck      # tsc --noEmit
npm run build          # dist/ (renderer) + dist-electron/ (main + preload)
npm run build:exe      # electron-builder --win ‚Üí release/ (NSIS + portable)
```
- Backend: `ARIA_APP/backend/app.py` v√≠a `uvicorn app:app --port 8000` (spawn del main process).
- IPC: `chat:send`, `skills:load`, `system:status`, `settings:get|set` (userData/settings.json), `window:*`.
- HUD: header glass + orb 3D (7 capas/12 part√≠culas/anillos/bursts) + chat markdown + skills sidebar + centro de control.
- Detalles y limitaciones: `v5/README.md`.

## Estructura clave
- `AURA_APP/frontend/index.html` ‚Äî HUD glassmorphic (25 skills, 10 tools)
- `AURA_APP/backend/` ‚Äî FastAPI backend, skills registry (imports est√°ticos)
- `AURA_APP/frontend/index.html` ‚Äî HUD glassmorphic
- `dist/AURA OS.exe` ‚Äî ejecutable standalone (337MB)



## PENDIENTE QUE NO SE OLVIDA (11-nov-2026)
Cuando Daniel apruebe el avatar nuevo de ARIA, la siguiente tarea es la **mascota que ve la pantalla**. Instrucciones completas en `ARIA_APP/KILO_PROMPT.md`, secciÛn "TAREA PENDIENTE (NO OLVIDAR): mascota que ve la pantalla". No cierres la tarea del avatar sin hacerla. Mientras falte `ARIA_APP/ui/mascota_vision.py`, el comando `componentes` de ARIA la muestra como pendiente.

## Regla de ejecucion - No trabarse ni demorarse (aplica a todos los agentes)
1. Todo comando con timeout explicito (30-120s). Si vence, cortar, anotar error exacto y seguir por otra via.
2. Proceso >3 min: background con PID o abandonar y reportar; nunca bloquear en silencio.
3. Si una herramienta falla 2 veces con mismo error: cambiar de via y decirlo en 1 linea.
4. Trabajar en pasos cortos verificables: editar -> compilar/probar -> seguir.
5. No dejar tarea casi lista sin decir el bloqueo exacto.
6. Ante duda de ruta/herramienta: maximo 2 comprobaciones rapidas. Si no aparece, parar de buscar y entregar lo verificable.

## Regla de entrega - GitHub y APK release (2026-12-14, pedido de Daniel)
En cualquier sesion, todo lo que se haga o modifique debe subirse a GitHub y verificarse que este todo en el APK para instalar en el dispositivo, que es release.
- Al terminar cualquier tarea: commit + push a la rama correspondiente (outer: feat/aria-unified; asagi: main).
- Verificar que los archivos nuevos/modificados esten incluidos en el build del exe/APK (PyInstaller o Android release).
- No dejar cambios sin commitear ni sin subir; si hay bloqueo, reportar causa concreta y siguiente paso.
