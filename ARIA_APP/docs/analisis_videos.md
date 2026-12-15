# AnÃ¡lisis de los 13 videos (YouTube)

Fuentes: tÃ­tulos, autores, capÃ­tulos y descripciones (12 de 13; falta la de
"KWCZJ2vMcjo" por no tener descripciÃ³n pÃºblica). RecopilaciÃ³n vÃ­a pÃ¡gina de watch
(`shortDescription` + captionTracks en el HTML), proxy de renderizado y bÃºsqueda.
Los transcripts sÃ­ estÃ¡n disponibles: se obtuvieron con la herramienta externa
`youtube_transcripts_tool.py` (cliente ANDROID de InnerTube, luego `baseUrl` con
`fmt=json3`) y se guardaron en `docs/videos_transcripts/` (13 de 13, con
segmentos con start/duration/text). Las descripciones siguen siendo 12 de 13.

## Resumen por video

1. **Cheip OS: Mainline Linux for 1 GB Phones (The Trade-Off)** â€” OS en Rust sobre
   mainline Linux (base postmarketOS/Nura), home con widgets/dock, "Detox" de una app,
   tres estantes de software (nativos Rust, Alpine, Waydroid), trade-offs por puerto y RAM
   (Waydroid pesa ~3-4 GB), actualizaciones OTA firmadas desde GitHub Actions.
2. **CachyOS + ML4W LightCrimson: Â¿La mejor configuraciÃ³n de Hyprland?** â€” Quickshell,
   temas completos (LightCrimson, BA Inspired, HyperBA), Matugen, Live Wallpapers,
   HyprMod, consumo de RAM medido, atajos que fallan.
3. **Qwen ... a fondo en local: lo he medido todo en el servidor titÃ¡n** â€” LecciÃ³n de
   velocidad: disco rÃ¡pido (NVMe) vs disco giratorio; modelos locales (Qwen4, MoE, MTP,
   effort levels); router con fallback; contexto 128K/262K.
4. **ProbÃ© MUSE, la nueva IA de Meta que trabaja por ti** â€” Agente personal que conecta
   apps, divide tareas en pasos, trabaja en background y pide OK antes de acciones
   sensibles (enviar correo, comprar).
5. **IA en tu PENDRIVE: sin internet, sin rastros y 100% gratis** â€” IAs offline y
   portÃ¡tiles (pendrive/microSD), sin escritura en el sistema, modelos descargables.
6. **Entrenar a mi propia IA fue un HORROR...** â€” Datos reales (correcciones), LoRA/adapters
   en vez de re-entrenar, tres capas (voz en pesos, hechos en capa recuperable,
   alto riesgo con OK del usuario).
7. **Esto hay detrÃ¡s de las Oficinas AgÃ©nticas - Ep 1** â€” Oficinas con IA: pasos
   autÃ³nomos, aprobaciÃ³n granular, skills que cambian.
8. **Claude Code ahora tiene su propio TELÃ‰FONO (Phone Connector)** â€” Android emulado o
   telÃ©fono real por USB/Wi-Fi; Claude lee pantallas (ADB), pide OK antes de publicar.
9. **Al fin se resolviÃ³ el problema #1 de Claude (slop IA)** â€” El slop es el promedio
   sin referencias ni criterio de estilo; repos Impeccable (le enseÃ±a diseÃ±o con
   referencias), Taste Skill (parte del negocio), Hallmark (50 estilos + agente que
   revisa).
10. **This 22 MB AI Can See Everything! (Mirage)** â€” VLM de ~22 MB (51.3M params,
    2-bit) que hace descripciÃ³n, detecciÃ³n, OCR y segmentaciÃ³n en una pasada; ~74-107 ms
    en NPU; pero falla en escenas reales y OCR de 1 carÃ¡cter.
11. **Claude dejÃ³ mi mÃ³vil como NUEVO y sin ANUNCIOS** â€” Cleanup de mÃ³vil: bloatware,
    telemetrÃ­a, modo escritorio roto corregido con IA.
12. **10 Cool GitHub Repos You'll Actually Use** â€” LLMLingua (comprimir prompts),
    Repomix (empaquetar cÃ³digo), MarkItDown (docs a markdown), Browser Use, llama.cpp,
    REA (reverse engineer).
13. **10 EXCLUSIVE Android APPS You'll Only Find on GITHUB (Vol. 3)** â€” Apps open
    source para Android (CallVault, Hush, Tessera, TextGrab, PairFree...).

## Mejoras priorizadas para ARIA / ASAGI (mapeo con las reglas de ARIA)

P0 (implementadas en esta entrega):
- **Anti-slop en escritura** -> nuevo mÃ³dulo `slop_guard.py` (ARIA_APP y asagi/aria):
  detecta y elimina frases de relleno tipicas del slop IA (en resumen, en conclusion,
  como podemos ver, es evidente que...). Basado en el video 9.
- Tareas en background con aprobacion por paso -> la arquitectura existente de permisos
  (permisos.py / _perm_requerido) ya exige OK por accion sensible; extender a tareas
  divididas (no implementado en esta entrega).

P1 (stdlib, sin UI): compactar_prompts (LLMLingua-like), empaquetar_codigo
(Repomix-like), docs_a_markdown (MarkItDown-like).
P2 (UI Hyprland/Cheip): quick settings/OSD, modo juego (apagar animaciones/blur),
temas con dotswitch.
P3: Phone Connector (adb/emulador, requiere decision de permisos del usuario).
P4: capas de correccion continua (correcciones del usuario -> reutilizar en tareas
  similares).
P5: Mirage (VLM local estructurado) â€” requiere modelo descargado, sin dependencias
  nuevas; documentado como referencia.

Archivo de datos: `videos_info_2026-12-12.json` (titulos, autores, capitulos,
Archivo de datos: `videos_info_2026-12-12.json` (titulos, autores, capitulos,
descripciones y transcripts (`docs/videos_transcripts/`, 13 de 13).
