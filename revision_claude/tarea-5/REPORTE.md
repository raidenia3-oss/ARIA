# Revision Claude — Tarea 5 (Mejoras ASAGI)

## Cambios realizados

### 1. `asagi/dispositivos.js` (NUEVO) — Mapa de dispositivos de confianza
- Clase `Dispositivos` con persistencia en `localStorage` (`asagi-dispositivos-v1`), 100% stdlib JS, sin servidores.
- API pura: `agregarDispositivo`, `quitarDispositivo`, `marcarUso`, `listarDispositivos`, `esDeConfianza`, `stats`.
- Comandos de chat (en `app.js`, bloque después de pendientes):
  - `confía en <nombre>` / `dispositivo de confianza <nombre>` / `mis audífonos se llaman <nombre>` → guarda dispositivo
  - `quitar dispositivo <nombre>` / `borra dispositivo <nombre>` → elimina
  - `dispositivos de confianza` / `mis dispositivos` / `lista dispositivos` → listado
  - `voz para <nombre>` / `usa dispositivo <nombre>` → marca como activo (último uso)
- Registrado en `asagi/index.html` y `asagi/sw.js` (APP_SHELL + CACHE_NAME bump implícito).

### 2. `asagi/app.js` — Notas libres y agenda desde el chat
- `ver notas` / `mis notas` / `notas libres` / `notas sin hora` → muestra pendientes sin `cuando` (notas libres).
- `ver agenda` / `mi agenda` / `agenda` / `pendientes con hora` → muestra pendientes con `cuando` (etiqueta de fecha/hora).
- Reusa `AsagiPendientes.ordenar` y `etiquetaCuando` ya existentes. `pendientes.js` ya diferenciaba con/sin hora; ahora hay comandos explícitos para filtrar.

### 3. `asagi/app.js` — Enlace sincroniza memoria selectiva (sync-memoria.js)
- `sync-memoria.js` ya existía y estaba registrado en `index.html` + `sw.js`, pero **no estaba integrado con el enlace** (`enlace.js`). Ahora sí.
- Al recibir mensajes de tipo `memoria-sync` (`procesar`): importa el bundle a la memoria local via `AsagiSync.importar({ leer, importarItems })` con dedup por hash. Avisa si hay nodos nuevos.
- Al sincronizar (`sincronizar`): exporta memoria local vía `AsagiSync.exportar` con política que excluye temas privados (`contraseña`, `banca`, `secreto`, `privado`) y la envía como mensaje `memoria-sync` al buzón cifrado.
- `window._asagiMem` (Memoria sobre `window.localStorage`, ya existente) se reusa; no se crea una nueva instancia.
- Cifrado: viaja dentro del cuerpo del mensaje cifrado del enlace (E2E ya existente). GitHub solo ve bytes.

## Qué NO se hizo (pendiente / bloqueado)
- No se agregó UI visual separada para "notas" vs "agenda" en la sección Pendientes; la lista existente ya las mezcla y los comandos de chat filtran. Suficiente por ahora.
- No se integró el lado Python (`ARIA_APP/sync_memoria.py`) para leer lo que ASAGI envía; eso es tarea separada (ARIA debe importar los nodos que llegan por el enlace tipo `memoria-sync`).

## Archivos modificados/creados
- Creado: `asagi/dispositivos.js`
- Modificado: `asagi/app.js` (bloques dispositivos + notas/agenda + sync-memoria en enlace)
- Modificado: `asagi/index.html` (registro `dispositivos.js`)
- Modificado: `asagi/sw.js` (registro `dispositivos.js`)
- Sin cambios: `asagi/sync-memoria.js` (ya existía), `asagi/memoria.js` (ya existía)

## Carpeta de revisión
Este reporte vive en `revision_claude/tarea-5/REPORTE.md`.
