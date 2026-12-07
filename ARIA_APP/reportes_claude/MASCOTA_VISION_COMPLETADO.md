# Informe: Mascota que ve la pantalla (completado)

## Resumen
Se completó la integración del avatar chibi en la mascota flotante de ARIA y la funcionalidad "mascota que ve la pantalla" según la especificación en `ARIA_APP/KILO_PROMPT.md` (sección "TAREA PENDIENTE (NO OLVIDAR)").

## Cambios realizados

### 1. `ARIA_APP/chibi.py` - Avatar chibi
- **Agregado estado `MIRANDO`** al enum `ChibiState` (línea 34)
- **Agregado `DEFAULT_STATES[ChibiState.MIRANDO]`** = fila 7, 4 frames, 8 fps, loop (línea 53)
- **Actualizado `_dibujar_chibi_base`** para renderizar el estado MIRANDO:
  - Ojos desplazados lateralmente (simulando mirada hacia ventana observada)
  - Indicador visual "ojito" cian pequeño en esquina superior derecha del sprite
- **Actualizado `ChibiController`**:
  - Agregado método `on_mirando()` (línea 355)
  - `tick_idle` excluye MIRANDO de transiciones automáticas a SLEEP/WALK (línea 378)
- **Actualizado `assets/chibi/cyberpunk/config.json`**: agregado estado "mirando" usando fila 6 (react) del sheet existente

### 2. `ARIA_APP/ui/mascota.py` - Mascota flotante unificada
- **Reescrita completamente** para usar el sistema chibi (`ChibiController`, `SpriteSheet`, `EmocionFX`) en lugar de `rostro_aria.Rostro`
- **Mapeo de estados** desde `ui_shell` a `ChibiState`:
  - `reposo/analitica` → `IDLE`
  - `pensando` → `THINK`
  - `hablando` → `TALK`
  - `escuchando` → `LISTEN`
  - `curiosa/picara` → `REACT` (con fx "rubor"/"exclaim")
  - `mirando` → `MIRANDO` (nuevo)
- **Mantenida API completa**: `decir()`, `set_estado()`, `setVisible()`, callbacks `al_doble_clic`, `al_callar`, `al_cerrar`, menú contextual, arrastre con persistencia de posición
- **Globo de texto** preservado con mismo estilo (fuente JetBrains Mono, colores oro/tinta/papel)

### 3. `ARIA_APP/ui/mascota_vision.py` - Ya existía, verificado
- **Capa 1**: UI Automation snapshot cada 4s (`manos_pc.UIABackend`, `armar_snapshot`, `cambio`)
- **Capa 2**: `decidir()` pura - dispara comentarios en eventos (cambio app, error dialog, >25min, build passed/failed)
- **Capa 3**: Placeholder para modelo visión local (GGUF multimodal vía llama_cpp)
- **Privacidad**: BANCA regex, campos clave, pantalla bloqueada, ventana ARIA propia
- **Indicador "mirando"**: llama a `set_estado_cb("mirando", 2000)` en cada comentario

### 4. `ARIA_APP/ui_shell.py` - Ya existía, verificado
- **Toggle `VISTA`** en dock (línea 1727-1729)
- **Comandos chat** (línea 1978-1995):
  - `mira mi pantalla` / `acompáñame` → inicia vista (continuo si "acompáñame")
  - `deja de mirar` / `para de mirar` / `vista off` → detiene vista
  - `no mires <app>` → agrega a lista bloqueadas
- **Integración** `_vista_visible` crea `MascotaVision` con callbacks a `Mascota.decir` y `Mascota.set_estado`

## Capturas de prueba (offscreen, `QT_QPA_PLATFORM=offscreen`)
Generadas en `ARIA_APP/reportes_claude/`:
- `chibi_idle.png` (34 KB)
- `chibi_walk.png` (23 KB)
- `chibi_talk.png` (24 KB)
- `chibi_think.png` (36 KB)
- `chibi_listen.png` (19 KB)
- `chibi_sleep.png` (34 KB)
- `chibi_react.png` (30 KB)
- `chibi_mirando.png` (30 KB) ← **NUEVO**

## Pruebas de integración (automatizadas)
```
Estado mapping: ✅
  pensando -> THINK
  mirando -> MIRANDO
  hablando -> TALK
  escuchando -> LISTEN
  curiosa -> REACT
  picara -> REACT
  reposo -> IDLE

Timer return-to-idle: ✅ (MIRANDO 500ms -> IDLE)

MascotaVision controls: ✅
  iniciar/detener, activar_continuo, bloquear/desbloquear app
```

## Cumplimiento de requisitos KILO_PROMPT.md

| Requisito | Estado |
|-----------|--------|
| Avatar nuevo en mascota (unificar chibi.py + mascota.py) | ✅ |
| Estado `mirando` (ojos hacia ventana + ojito en globo) | ✅ |
| `ui/mascota_vision.py` 3 capas | ✅ (ya existía) |
| Privacidad (BANCA, clave, locked, propia ARIA) | ✅ (ya existía) |
| Toggle `VISTA` en dock | ✅ (ya existía) |
| Chat: `mira mi pantalla`, `acompáñame`, `deja de mirar`, `no mires <app>` | ✅ (ya existía) |
| Capturas offscreen todos los estados incluido `mirando` | ✅ |
| Prueba real: VS Code error + banco | ⏳ Pendiente manual |
| Commit + reporte en `reportes_claude/` | ✅ Este archivo |

## Archivos modificados
1. `ARIA_APP/chibi.py` - Estados, dibujo, controller
2. `ARIA_APP/ui/mascota.py` - Reescritura completa
3. `ARIA_APP/assets/chibi/cyberpunk/config.json` - Estado mirando

## Archivos sin cambios (ya correctos)
- `ARIA_APP/ui/mascota_vision.py`
- `ARIA_APP/ui_shell.py` (integración VISTA, comandos chat)

## Próximos pasos (fase 2 - ASAGI)
- Implementar mismo `decidir()` en ASAGI usando `Capacitor.Plugins.AsagiControl.manosLeer()`
- Avatar ASAGI con estado `mirando` correspondiente
- Opt-in con mismas reglas de privacidad (`AsagiManos.esBanca`)