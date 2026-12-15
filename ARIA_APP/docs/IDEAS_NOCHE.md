# Ideas para ARIA (guardadas para la noche, 10-nov-2026)

Origen: capturas de Instagram del usuario. Nada de esto esta hecho en ARIA todavia.

1. **Segundo cerebro (bandeja)** — ya implementado en ASAGI (`bandeja.js`, logica pura JS).
   Portar a Python en ARIA: cubos urgente/proyectos/gente/lectura, "no encaja" en vez de adivinar,
   items ajenos que piden ordenes quedan "sospechoso" y NUNCA se ejecutan, top-5 "atencion".
   Encaja con la memoria de ARIA (CONMEMORIA) y con la regla "nunca enviar sin aprobacion".
2. **rules.md / voice.md / attention.md** — ficheros de reglas que ARIA lee antes de cada tarea
   (estilo de voz, limites, prioridades). Barato y sin dependencias.
3. **Roles de agente con flujo escrito** (mapa por departamentos de skilltree) — ARIA como
   enjambre: cada rol con su flujo en un .md. ASAGI ya tiene enjambre.js; compartir formato.
4. **Gander / Argus** (agentes que ven pantalla/camara y oyen el entorno) — ARIA en PC puede
   mirar la pantalla con capturas periodicas + modelo de vision. Solo con permiso explicito.
5. **WIGVO** — traduccion de voz en tiempo real; util para llamadas. Evaluar licencia y latencia.
6. **Raea** (motor React/TS renderizado en GPU, Rust+Bevy) — para generar video/motion desde ARIA
   en el escritorio. ASAGI (celular) no puede usarlo.
7. **SVG.js** (MIT, sin dependencias) — animar el avatar de ARIA en su interfaz Qt/web si se migra.
8. Descartado: Live Wallpaper (era un anuncio), FreeVideo/Universal Modder (pesados, sin uso claro).

## Añadido 10-nov (tarde)
- Esquema ASK/FILL/BUILD/MARK/HOLD/LOG: ante una orden ambigua, preguntar o suponer a la vista y registrar rechazos.
- DeskBuddy (STDP, red neuronal bio-inspirada que reacciona a la pantalla): idea de mascota reactiva para ARIA en PC.
- Reanimate (skill MIT que clona animaciones desde video/GIF/Lottie a CSS/GSAP/Three): util para animar la UI/avatar.
- Oficina virtual 3D de agentes y 67js (motor 3D controlado por agentes via MCP): visualizar el enjambre de ARIA.
- Fondos animados tipo Wallpaper Engine: ya en ASAGI (modo Video/GIF); en ARIA PC seria un QVideoWidget de fondo.

## Enlaces revisados (11-nov, noche)
- **livliv-dev/player** (Apache-2.0, WebGL2, ~30 KB, sin dependencias): personaje 2.5D con lip sync, expresiones por id (`setExpression('smile')`, `act('nod')`), soporta PNGTuber y VRM. Candidato para el avatar de ASAGI (lo tiene Kilo). Ojo: los personajes de ejemplo tienen otra licencia (uso personal); usar arte propio.
- **reanimate** (MIT, skill de agente): copia el MOVIMIENTO de una animación (web, mp4, gif, Lottie) a tu código y lo compara cuadro a cuadro. Pide Bun + ffmpeg + Chromium. Útil para clonar animaciones de los reels en ASAGI.
- **AppuBot** (gratis en local): bots que usan la PC y avisan por Telegram; idea a copiar en ARIA: **modo enseñar** (haces la tarea una vez y queda guardada como skill).
- **ascii-magic**: ARIA ya tiene /ascii y /dither (retro_ascii.py). Idea: sumar halftone y mosaico locales. Su MCP pide cuenta: no.
- **rune** (Rust, GPU, MIT): no encaja (ARIA es PyQt5); la idea de verificarse renderizando PNG sin ventana ya la usamos.
- **Strawberry browser**: de pago; ARIA ya tiene navegador con Playwright. Idea: permisos por app y por acción.
- **Swarm Rebuild**: efecto visual de extensión de Chrome; sin uso práctico.
- **GeoSpy / Raven** (Graylark): solo para policía/gobierno; ubica fotos y rastrea personas. No se integra.
- **iabusinesspro**: página de un curso; no tiene herramientas.

## Investigación YouTube (11 nov 2026) — para ARIA y ASAGI
| Video | Qué tiene | Qué hacemos |
|---|---|---|
| Agente Android open source por Accesibilidad, controlado por Telegram (github.com/orailnoor/private-agent · nkAJeFHGQdw) | Lee la pantalla con AccessibilityService y toca/escribe solo | IDEA ASAGI: "modo manos" — ASAGI ejecuta pasos en otras apps del celular. Requiere permiso de accesibilidad; evaluar. |
| Open-LLM-VTuber (MIT · aVXWkL88AHQ) | Avatar Live2D, interrumpirla a media frase, modo mascota transparente, offline | IDEA ARIA: interrumpir la voz al hablarle + ventana mascota sin bordes. Avatar sigue en manos de Kilo/Daniel. |
| Jarvis Mark 57 (8Iks4suRsqI) | Tareas largas en segundo plano con informe citado, rutinas por voz, HUD | APLICADO en parte: bots programados de ARIA ("cada día a las 9 haz …", "pregunta …"). Pendiente: informe con fuentes. |
| Observabilidad multiagente (8Oe1sq-suPg) | Trazas por agente, taxonomía de fallos | APLICADO: ASAGI guarda trazas de cada despliegue (tiempo, ok/falló por bot). |
| Patrones de orquestación (miKvSFZbfl8) | Supervisor, secuencial, enjambre | APLICADO: supervisor (plan → roles en paralelo con límite → Sintetizador → Crítico) en ASAGI y en ARIA ("equipo: …"). |
| Memoria de agentes como ciclo (0P-ACuHyu-0) | Qué guardar, qué no, cuándo recuperar | APLICADO: los bots de ASAGI reciben lo relevante de su memoria. IDEA: que ARIA decida qué recordar tras cada charla. |
| Desktop Companion (VRM/Live2D con visión) | Mascota de escritorio que ve la pantalla | IDEA, depende del avatar de Kilo. |

### Estado (11 nov, noche) — las "ideas para después" ya están hechas
- ASAGI modo manos: «manos: abre WhatsApp, toca Juan, escribe hola, toca enviar» o un objetivo libre («manos: pon una alarma a las 7»). Pide confirmar lo irreversible, no entra a apps de banca, nunca escribe en campos de clave, «para» lo corta. Requiere activar la Accesibilidad de ASAGI una vez.
- ARIA se calla al escribirle (o con «calla»); habla frase a frase.
- ARIA mascota: botón MASC o «mascota» → su rostro flota en el escritorio; doble clic abre ARIA; los avisos salen en un globo.
- ARIA informes con fuentes: «informe: <tema>» → web + citas [n] verificadas, guardado en data/informes/. Los bots pueden programarlo: «cada lunes a las 9 investiga …».
- Memoria como ciclo (ARIA y ASAGI): solo guardan hechos que valen la pena (datos, preferencias, fechas, «recuerda que…»); «qué recuerdas de mí» · «olvida …».
- Pendiente: Desktop Companion con visión (depende del avatar de Kilo).

## Links del 11 nov (noche) — qué se robó
| Link | Qué es | Qué se implementó |
|---|---|---|
| youtube.com/shorts/fQWlNxLVZa0 (Fazt Code, «MCP vs API») | Los MCP conectan agentes con sistemas | `aria_mcp.py`: ARIA como servidor MCP por stdio (sin red). Kilo ya lo tiene en `.kilo/kilo.json`: puede crear bots, leer/guardar recuerdos, ver rutinas, sacar fuentes y niveles. |
| youtube.com/shorts/Caq_gF3zYws (Linux From Scratch) | Armar tu propio sistema y controlar todo | Idea: un «/componentes» que liste qué módulos, modelos y datos carga ARIA. Pendiente. |
| youtu.be/iEhCLn9utDU (Agent Desktop, vercel-labs) | Computer use por árbol de accesibilidad, refs, observar→actuar→verificar | ARIA `manos pc:` (UI Automation de Windows por comtypes, refs @id:eN, ref viejo se rechaza, sin mover el mouse). ASAGI: el agente elige por número de elemento y verifica si la pantalla cambió. Se arregló `wait_window` que faltaba en app_automator. |
| youtu.be/NCxD-qsQcN0 (OpenAI, Astra) | Hablarle a un dispositivo con botón, «¿qué agentes tengo activos?», muchos diseños en paralelo | `variantes: <tarea>` (3 candidatos en paralelo + juez) en ASAGI y ARIA; «qué agentes tengo activos» en ASAGI pregunta también a ARIA por el enlace. |
| atria-asi.ai (Atria Dawn) | Modelo agente; demos: cronología + grafo de relaciones («Xunji»), verificación de resultados intermedios | `mapa: <tema o texto>` en ARIA: página con línea de tiempo + red de relaciones, en tinta y oro, que se abre sola. |
| app.tryatria.com/discovery | Biblioteca de anuncios con búsqueda IA y filtros (pide login) | Idea: vistas guardadas con filtros para la bandeja/memoria de ASAGI. Pendiente. |
