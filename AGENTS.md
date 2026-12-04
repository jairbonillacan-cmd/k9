# Reglas Indispensables del Proyecto — Canal `Kiro Blox`

Este repositorio aloja el motor GPU Roblox Studio V8, el mezclador de audio real Anti-Slop y las **6 reglas indispensables permanentes (`trigger: always_on`)** para producir todos los YouTube Shorts (`9:16`) y episodios largos (`16:9`) de **`Kiro Blox`**.

---

## 1. Las 6 Reglas Indispensables (`always_on` en `.agents/rules/`)

Todo agente o colaborador que trabaje en este workspace **debe cumplir obligatoriamente** las seis reglas activas en `.agents/rules/`:

1. **`.agents/rules/motor-roblox-studio.md`** — Motor GPU 3D V8 compartido (`demo_1min_v2/`), identidad inmutable de Kiro (Fedora carbón + cinta carmesí + bufanda `R` + traje grafito HD), props esculpidos animados en `Grip`, doble compuerta `verify_no_collisions` + `verify_no_camera_occlusions`, prohibición de modificar entregables históricos (`piloto_1min/`, `historia_15min/`, `demo_1min_v2/*.mp4`) y flujo en 5 fases.
2. **`.agents/rules/catalogo-assets-roblox.md`** — Búsqueda activa obligatoria en `https://rolimons.com/roblox-catalog` y `https://roblox.com/catalog` (cero `Asset ID`s inventados), anatomía **100 % `Blocky R6`** (también en mujeres), librería oficial de 11 peinados femeninos UGC en 2 piezas (`_head` + `_drape` con mezcla de normales de cascarón + textura sedosa `1024×1024`), ropa textil HD `1024×1024` y caras 2D de estudio (`demo_1min_v2/faces_ugc_v5/` + `assets_roblox_catalog/faces/`, **ESTRÍCTAMENTE PROHIBIDO `PIL.ImageDraw`**).
3. **`.agents/rules/shorts-kiro-baam.md`** — YouTube Shorts verticales `1080×1920 @ 30 fps` estilo `@Baamcito` (Estilos 1 y 2 + enlace a Estilo 3, solo Kiro fijo con elenco secundario rotativo): **sonido gancho firma `shorts_scroll_hook` obligatorio en `0.00 s`**, consistencia 100 % de personaje, continuidad lógica cuadro a cuadro de props, zonas seguras `9:16`, subtítulos de 1 palabra, portada GPU Ultra (`4096` sombras, cero *speedlines* en caras) y paquete limpio local `shorts/Short_XX_<Nombre>/`.
4. **`.agents/rules/audio-gemini-tts.md`** — Voces `gemini-3.8-flash-tts` (`es-419` mexicano juvenil, `48 kHz` PCM vía Vertex AI `v1beta1` en `cs-project-mooqtiqs`), alineación `faster-whisper`, librería atmosférica Anti-Slop (`audio_library/studio_mixer.py` + `Vertex AI Lyria` + `CC0-1.0`, **cero síntesis NumPy**, cero clichés quemados, cero atribución obligatoria) y masterización EBU R128 (`-14.5 LUFS`, `True Peak <= -1.5 dBFS`).
5. **`.agents/rules/guion-historias.md`** — Fase 0 obligatoria de desarrollo de historia antes de cualquier guion JSON (`story_dev.md` con loglines del banco `guiones_desarrollo/banco_premisas.md`, beat sheet con tiempos, tabla siembra → pago sin spoilers, arco y costo de Kiro, antagonistas con motivo), métricas duras validadas por `python3 demo_1min_v2/tools/story_lint.py` (voz en off ≤ 45 % largos / ≤ 55 % Shorts / ≤ 92 % Estilo 3, oraciones ≤ 18 palabras, números al HUD, cero anticipaciones) y rúbrica editorial mínima `4.0/5` antes de sintetizar voces.
6. **`.agents/rules/shorts-estilo3-fabula.md`** — **Estilo 3 ("Fábula de Regla Imposible — En este pueblo / En este mundo")**, `105–135 s` (`290–390` palabras, 6 actos): sub-variantes `3A` (monstruo incomprendido), `3B` (estafa de autoridad) y `3C` (terror emotivo con cierre poético), **rotación obligatoria de elenco secundario manteniendo solo a Kiro fijo**, **100 % calidad Motor V8** (cero rebajar animación) y validación `--format short_estilo3`.

---

## 2. Política Git vs Local (`.gitignore`)

- **En GitHub (versionado):** reglas indispensables (`.agents/rules/`, `AGENTS.md`, `README_PRODUCCION.md`), desarrollo narrativo (`guiones_desarrollo/`), motor compartido (`demo_1min_v2/` incl. `tools/story_lint.py`), mezclador/gancho de audio (`audio_library/` sin BGMs `.wav` pesados) y código/manifiesto/caras base del catálogo (`assets_roblox_catalog/`).
- **Exclusivamente en local (excluido por `.gitignore`, nunca subir):** videos renderizados (`.mp4`), portadas/miniaturas (`portada_*`, `thumbnail_*`), carpetas de producción y entrega de Shorts/episodios (`shorts/`, `episodios/`), branding del canal (`canal_youtube/`), capturas `qa/` y cachés reconstruibles (`assets_roblox_catalog/meshes/`, `assets_roblox_catalog/thumbnails/`).
