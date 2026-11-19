# Revision Claude — Avatar (ASAGI + ARIA)

## Estado: ambos avatares ya existen y funcionan. No se dibujó arte nuevo (pendiente aprobación de Daniel, per KILO_PROMPT.md:54).

### ASAGI — `asagi/avatar.js`
- `AsagiAvatar.crearAvatar(canvas, opts)` → `{ setEstado, estado, setExpresion, expresion, act, params, setMouthOpen, destruir, recolorear }`. API intacta ✓
- `ESTADOS = ['reposo', 'pensando', 'hablando']`. La app usa también `escuchando`, `feliz`, `presumida`, `guino`, `seria` (KILO_PROMPT.md:59) → **faltan 5 estados** por añadir si Daniel los quiere.
- `EXPRESIONES = ['neutra', 'sonrisa', 'seria', 'sorpresa', 'pensativa']`. `seria` ya está; faltan `feliz`, `presumida`, `guino`.
- Paleta: usa variable CSS `--cyan` (fallback `#38bdf8`), **no** la paleta especificada (`#050b0d`, `#3cc4c9`, `#e2b04a`, `#e8507a`, `#eaf4f2`). Pendiente confirmar con Daniel.
- `bocaApertura`, `parpadeo`, `orbita` puras y testeables ✓

### ARIA — `ARIA_APP/ui/rostro_aria.py`
- `Rostro.paint(p, rect, t, estado)` + `Rostro.mirar(nx, ny)`. API intacta ✓
- `ESTADOS = ("reposo","analitica","curiosa","picara","pensando","hablando","escuchando")` — coincide con KILO_PROMPT.md:66 ✓
- Paleta: oro `#e6c36a` ✓, lila `#a99bff` ✓, rosa `#f08cb4` ✓ (coincide con lo especificado). Fondo propio (`#07080f` aproximado).
- Render offscreen verificado para los 7 estados (PNG en `revision_claude/avatar/rostro_aria_<estado>.png`).

### ARIA — `ARIA_APP/chibi.py` (mascota flotante)
- `ChibiWidget` con `ChibiState` (IDLE, WALK, TALK, THINK, LISTEN, SLEEP, REACT) ✓
- Placeholder por código si no hay `sheet.png`+`config.json` ✓
- `EmocionFX` para reacciones (rubor, sudor, enojo, estrella, corazón, etc.) ✓

## Qué falta (pendiente de Daniel)
1. Confirmar/ajustar diseño visual de cada avatar (rasgos, peinado, ropa, expresiones, referencias) — KILO_PROMPT.md:54-55.
2. Si aprueba, añadir a ASAGI los estados faltantes (`escuchando`, `feliz`, `presumida`, `guino`, `seria`) y la paleta especificada.
3. Unificar mascota + avatar (`chibi.py` ya tiene `ChibiWidget` flotante; no crear otra ventana) — KILO_PROMPT.md:81.

## Carpeta de revisión
PNGs de `rostro_aria.py` por estado: `revision_claude/avatar/rostro_aria_{estado}.png`.
Este reporte: `revision_claude/avatar/REPORTE.md`.
