# Revision Claude — Mascota que ve la pantalla

## Archivos creados/modificados

### Creado: `ARIA_APP/ui/mascota_vision.py`
Clase `MascotaVision` con 2 capas (capa 3 solo si Daniel la activa):

- **Capa 1 (siempre, sin modelo):** `UIABackend` (UI Automation, comtypes ya instalado) → `ventana_activa()` + `nodos()` → `armar_snapshot` → compara con `cambio()` de `manos_pc`. Ciclo cada 4 s vía `QTimer`. Solo observa, nunca toca.
- **Capa 2 (comentarios):** `decidir(previo, actual, ahora, historial)` **pura y testeable**. Dispara comentario solo en eventos:
  - cambio de app
  - diálogo de error/advertencia/fallo (palabras: error, no responde, advertencia, failed, exception, falla, falló, fallo, crash, no se pudo)
  - >25 min en la misma ventana (una vez por app, historial en memoria)
  - build/test terminó (passed/failed/error en terminales/VS Code)
  - Máx 1 comentario c/2 min, nunca repetir el mismo (historial de apps avisadas).
- **Privacidad (no negociable):**
  - No mira si `BANCA` (banca/pagos) en título/app
  - No mira campos clave (`clave: true` en el snapshot, `texto_snapshot` los ofusca como `••••`)
  - No mira si `ventana_activa()` es None (pantalla bloqueada)
  - No mira la propia ventana de ARIA/AURA
  - No guarda capturas ni textos de pantalla en disco ni en `recuerdos.py`
  - Lista de apps bloqueadas en `data/mascota_vision.json` (persistida)
- **Indicador visible:** `set_estado_cb("mirando", 2000)` en la mascota.
- **API:** `iniciar()`, `detener()`, `activar_continuo(bool)`, `bloquear_app(nombre)`, `desbloquear_app(nombre)`, `esta_activa()`. `decidir()` es estática/pura (testeable con snapshots falsos).
- `decidir` y helpers son importables y testeables sin Qt ni Windows (inyectar backend mock).

### Modificado: `ARIA_APP/ui_shell.py`
- `self.toggles` agrega `"vista"` (persistida en `_guardar_toggles`).
- `_toggle("vista")` activa/desactiva `MascotaVision`.
- `_pintar_toggles`: nombre "Vista" + ayuda.
- `_vista_visible(si)`: crea `MascotaVision` conectada a `Mascota.decir` / `Mascota.set_estado` (estado "mirando").
- Comandos de chat (`_cmd_vista`):
  - `mira mi pantalla` → activa vista una vez (comentario único si hay evento)
  - `acompáñame` → modo continuo
  - `deja de mirar` → detiene y apaga toggle
  - `no mires <app>` → agrega app a la lista bloqueada

### Sin cambios: `ARIA_APP/manos_pc.py` (ya existía con `UIABackend`, `armar_snapshot`, `cambio`, `texto_snapshot`, `BANCA`).

## Qué falta (pendiente de Daniel / revisión)
1. Probar `decidir()` con snapshots falsos (cambio de app, diálogo de error, banca → no comenta, clave → no mira, límite 2 min).
2. Prueba real en PC: abre VS Code con error y Bloc de notas; la mascota comenta el error y se calla en web de banco.
3. Capturas offscreen de la mascota en estado `mirando` (QT_QPA_PLATFORM=offscreen).
4. Capa 3 (captura + modelo de visión dentro del proceso): solo si Daniel la activa y con aprobación de dependencia nueva.

## Carpeta de revisión
Este reporte: `revision_claude/mascota-vision/REPORTE.md`.
