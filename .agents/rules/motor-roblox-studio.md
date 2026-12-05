---
trigger: always_on
description: "Regla estándar permanente de producción visual y motor 3D GPU del canal Kiro Blox (estándar V8 optimizado): identidad del protagonista Kiro y elenco, mapa exacto de módulos reutilizables en demo_1min_v2/, prohibiciones contra slop/regresiones y flujo obligatorio en 5 fases para episodios nuevos de 1, 10, 15 o 30 minutos. Complementa a .agents/rules/audio-gemini-tts.md y a la regla global video-render-gpu.md."
---

# Regla del Motor Roblox Studio V8 y Producción del Canal `Kiro Blox`

Esta regla es el estándar permanente de producción visual y técnica para **todos los próximos episodios y videos del canal `Kiro Blox`** (formatos de **1, 10, 15 o 30 minutos**). Trabaja en conjunto con:
- **Audio y voces:** `.agents/rules/audio-gemini-tts.md` (`gemini-3.8-flash-tts`, Vertex AI `v1beta1`, `es-419` mexicano juvenil, 48 kHz PCM, voz fija por personaje y EBU R128).
- **Render GPU local:** regla global `video-render-gpu.md` (ModernGL OpenGL 3.3 Core + FFmpeg `h264_amf` / `hevc_amf`).
- **Catálogo real de Roblox, diseño R6 femenino/secundario y expresiones 2D:** `.agents/rules/catalogo-assets-roblox.md` (`https://rolimons.com/roblox-catalog` y `https://roblox.com/catalog`).
- **YouTube Shorts verticales (`9:16`, `1080×1920`):** `.agents/rules/shorts-kiro-baam.md` (3 secciones editoriales `@Baamcito` / `@CusterkBloxy` / `@SoyGelo`, props literales, zonas seguras y carpeta aislada `shorts/shXX_<slug>/`).

---

## 1. Identidad del Canal `Kiro Blox` y Dirección Visual

### Protagonista: **Kiro**
- **Rig base:** Roblox **R6** con mallas biseladas UV-clean (`r6_torso` `1.98×1.98×0.98`, `r6_limb` `0.96×1.98×0.96`, `r6_head` cilíndrico biselado) y jerarquía exacta `Motor6D` con contacto analítico de pies al suelo (`_solve_ground_fix`, cero flotado ni hundimiento).
- **Silueta icónica inmutable:**
  - **Classic Fedora carbón** elevada (`y = 0.365`, `pitch = -9.5°`, *clearance* total sobre cejas y ojos) + **cinta carmesí** (`fedora_band`).
  - **Red ROBLOX Scarf `R`** en 3D (`red_scarf` + insignia `R`), protegida por el *clearance clamp* de brazos (`_enforce_r6_clearance`, cero *clipping* de mangas con la bufanda).
  - **Traje grafito/negro tejido HD 1024×1024** (`MaterialMode.FABRIC` con *grazing rim light* `rim_str = 0.62` para separación limpia sobre fondos oscuros).
  - **Rig facial multicapa GPU (`faces_ugc_v5/`):** ojos, cejas independientes, párpados de parpadeo, boca animada y FX faciales (gota de sudor, vena de enojo, sombra *gloom*).

### Política de Elenco (Fuente Única para Shorts y Episodios)
- **Kiro es el ÚNICO personaje indispensable:** aparece en todo Short y episodio del canal con su identidad inmutable (arriba) y su voz `Puck`.
- **Todo el elenco secundario es OPCIONAL:** no es obligatorio usar a Beto, Mía, Dante, Rocco, Nube ni a ningún personaje recurrente. Úsalos **solo cuando la historia se beneficie** (rival reconocible, continuidad de saga, química ya establecida). Si el papel no encaja con un recurrente, **crea un personaje nuevo** (ej. una Karen, un chofer, un alcalde, un vecino, una abuelita) en lugar de forzar a un recurrente en un rol que no le corresponde.
- **Reglas para personajes nuevos (mismo estándar V8, cero rebaja de calidad):**
  1. Cuerpo 100 % `Blocky R6`, ropa/peinado/accesorios con `Asset ID`s reales del catálogo (`catalogo-assets-roblox.md`), textiles HD `1024×1024` y caras 2D de estudio (prohibido `PIL.ImageDraw`).
  2. Declararlo en el `cast` del `script_shXX.json` / `script_epXX.json` con: nombre, rol, look (Asset IDs), voz `gemini-3.8-flash-tts` (`voiceName`) y *prompt* base de estilo. La voz se mantiene fija durante todo el video.
  3. Su voz debe distinguirse claramente de las demás voces de la **misma escena**; se permite reutilizar un `voiceName` de un recurrente si ese recurrente no aparece en el video.
  4. Nombre propio corto y fácil de pronunciar en `es-419` (que `faster-whisper` lo reconozca); evitar nombres que se confundan con los recurrentes.
  5. Si un personaje nuevo vuelve a aparecer en otro video, se promueve a recurrente: se documenta su look y voz en esta tabla y en `audio-gemini-tts.md`.
- **Si se usa un recurrente, se respeta su identidad completa** (look, accesorio firma, voz y personalidad base). Se le puede cambiar el **rol situacional** (Rocco como alcalde, director, chofer o papá) pero no su apariencia ni su voz.

### Elenco Recurrente Opcional (Alineado con `.agents/rules/audio-gemini-tts.md`)
| Personaje | Rol visual / Accesorios clave | Voz fija (`es-419`) |
| :--- | :--- | :--- |
| **Kiro** *(indispensable)* | Protagonista / narrador. Traje grafito `FABRIC`, Fedora carbón + cinta roja, bufanda `R`. | `Puck` |
| **Beto** | Mejor amigo. Ropa `FABRIC` deportiva, gorra UGC (`v6_cap_beto`) + cabello esculpido (`v6_hair_beto`) sin *Z-fighting*, mochila. | `Fenrir` |
| **Nube** | Aliada energética. Sudadera `FABRIC` vibrante, gorro tejido (`v6_beanie_nube`) + cabello esculpido (`v6_hair_nube`). | `Leda` |
| **Dante** | Rival capitán Rango S. Armadura dorada `MaterialMode.METAL`, capa dinámica, cabello puntiagudo (`v6_hair_dante`) y Espada Solar (`v6_solar_guard` + `v6_solar_blade`). | `Charon` |
| **Maestro Rocco** | Presentador / veterano. Cabello estilizado (`v6_hair_rocco`), bigote esculpido (`v6_mustache_rocco`) y bastón/micrófono. | `Orus` |
| **Mía / Sora**, **Tomi**, **Vex** | Elenco extendido reutilizable según arco narrativo (manteniendo sus voces `Kore`, `Fenrir`, `Orus` documentadas en `audio-gemini-tts.md`). | `Kore` / `Fenrir` / `Orus` |
| **Público UGC** | Espectadores R6 variados (`draw_crowd_member_v7`) con 8 atuendos HD 1024×1024, 5 tonos de piel, mallas V6 sin *clipping* y 5 conductas de animación. | — |

### Dirección Visual: **100% Roblox Studio (Cero *Slop*)**
- **Prohibido el aspecto corporativo/SaaS:** Cero tarjetas `glassmorphism`, cero badges genéricos tipo dashboard (`ui_cards_v2.py` está **retirado**), cero emojis *tofu*, cero fondos vacíos y cero animación sinusoidal robótica de brazos.
- **Estética objetivo:** Iluminación *Roblox Future Lighting* (`ACES` + cielo volumétrico FBM GPU + sombras suaves Poisson 12-tap IGN + SSAO bilateral + DoF bokeh), UI táctil auténtica `StarterGui`/`CoreGui` (`roblox_ui_v8.py`) y subtítulos estilo Baam (`@Baamcito`).

---

## 2. Mapa Exacto de Módulos Reutilizables (Estándar V8 Optimizado)

Todo episodio nuevo **debe importar y reutilizar** esta arquitectura base ubicada en `demo_1min_v2/` (sin copiar ni duplicar el motor):

| Módulo (ruta exacta) | Responsabilidad y capacidades clave |
| :--- | :--- |
| **`demo_1min_v2/render_demo_v6.py`** | **Motor GPU ModernGL V8 optimizado + Pipe FFmpeg `h264_amf`:** `DemoV6Engine` (pipeline 7 pasos HDR `1.25×` supersampling), caché GPU de geometría estática por material/textura (`StaticSetBatch` + 1 solo VAO de sombra unificado por set), pipeline asíncrono **doble PBO + hilo escritor con cola acotada + drenaje `stderr`** (`AsyncFFmpegPBOPipe`, orden estricto de cuadros y cero bloqueos en videos de 15–30 min), pre-calentamiento paralelo de subtítulos (`prewarm_render_overlays`), y flags CLI `--shadow-size {1024,2048,4096}` (default `2048`), `--skip-review-clips`, `--out`, `--qa-dir`, `--fps`. |
| **`demo_1min_v2/roblox_r6_engine.py`** | **Rig R6 Motor6D y curvas Moon Animator:** `R6Pose`, jerarquía `HumanoidRootPart -> Torso -> Neck/Shoulders/Hips/Grip`, solver analítico de suelo (`_solve_ground_fix`), curvas `ease_back_out`, `ease_expo_out`, `ease_quint_out`, `ease_elastic_out`, caminata R6 (`apply_r6_step_walk`). |
| **`demo_1min_v2/v6/ugc_meshes_clothing_v6.py`** | **Ropa HD 1024×1024 y accesorios UGC esculpidos:** 16 mallas `.obj` con normales suaves (`demo_1min_v2/v6/meshes_obj/`), cargador universal `.obj`/`.glb` (`load_obj_or_glb_mesh`), mallas R6 con tapas UV-clean (`build_r6_uv_clean_block_mesh`), 62 texturas textiles HD `1024×1024` (`generate_v6_hd_clothing`), `draw_v6_headgear`, `draw_v6_torso_accessories`, `draw_v6_prop`, `draw_crowd_member_v7`. |
| **`demo_1min_v2/roblox_face_engine.py`** + **`demo_1min_v2/faces_ugc_v5/`** | **Rig facial multicapa GPU (`RobloxFaceRig`, `FaceRigState`):** descomposicion sin halos en 5 capas VRAM (`eyes`, `blink`, `brows`, `mouth`, `fx`) en 1 draw call; mirada 2D, parpadeo asimétrico 30 fps, cejas independientes y *lip-sync* 30 fps real guiado por envolvente de `voice_master.wav`. |
| **`demo_1min_v2/particles_gpu.py`** | **VFX y partículas GPU (`GPUParticleSystem`):** shaders FBM procedurales en Pass 2 HDR (alimentan Bloom): brasas solares, llamas de brasero, destellos de gomita, lágrimas cascada, confeti metálico 3D, chispas, ondas expansivas y cintas 3D de relámpagos ramificados / cortes de espada. |
| **`demo_1min_v2/v6/shaders_post_v6.py`** | **Shaders PBR-Lite y post-procesado cinematográfico:** `SCENE_VS_V6`/`SCENE_FS_V6` (`MaterialMode` 0..4: `SMOOTH_PLASTIC`, `METAL`, `NEON`, `FABRIC`, `GLASS_JELLY` + sombras Poisson 12-tap IGN adaptativas `2048`/`4096`), cielo FBM volumétrico `SKY_FS_V7`, `V6PostPipeline` (SSAO espiral 16-tap bilateral half-res, DoF bokeh 12-tap, aberración cromática radial, ACES Roblox, *speedlines* 15 fps, *Impact Frames* B/N estilo manga Sobel + *hit-stop* y *spring camera shake*). |
| **`demo_1min_v2/v6/moon_poses_v6.py`** | **Actuación Moon Animator por *keyframes*:** *contrapposto* asimétrico, cadencia anticipación -> overshoot -> *living hold*, *clearance clamp* (`_enforce_r6_clearance`) contra recortes de bufanda/mangas, y arcos *smear* 3D (`emit_v6_smear_arcs`). |
| **`demo_1min_v2/v6/sets_showcase_v6.py`** | **Escenarios 3D 3 capas con caché GPU estática:** texturas 3× (`register_v6_world_textures`), sets `build_coliseo_v6`, `build_guild_hall_v6`, `build_harbor_cafe_v6` y 5 escenarios macro `build_macro_insert_stage_v6`, divididos en `_static` (cacheado 1 sola vez en VRAM vía `eng.activate_static_set`) y `_dynamic` (solo props/banderas/veleros/partículas animadas). |
| **`demo_1min_v2/v6/living_world_v86.py`** | **Kit V8.6 "Mundos Vivos" (Cero *void stages* + vida autónoma):** `LivingTownKitV86` (avenida 3 capas `84 u.` con asfalto, banquetas, árboles, farolas, bancas, fuente, 6 edificios y Ayuntamiento + interiores cerrados de 3 paredes con ventanas: aula con 6 pupitres y oficina/tienda + terraza norte colosal), `AutonomousTownLife` (`populate_living_zone_v86`: peatones R6 caminando/reversa con exclusión automática del corredor de cámara, vehículos y perro blocky) y `project_perspective_badges_v86` + Compuerta 6 `verify_no_counter_overlap`. |
| **`demo_1min_v2/v6/roblox_ui_v8.py`** | **UI auténtica Roblox `StarterGui`/`CoreGui` (4× supersampling):** paleta oscura `#232527`/`#191B1D`, hotbar equipada `#00A2FF` (`make_roblox_hotbar_inspect`), topbar PvP (`make_roblox_pvp_topbar`), modal de admin con barra de cooldown 24 pasos (`make_roblox_patch_nerf_modal`), `ProximityPrompt` `[E]`/`[Q]` (`make_roblox_proximity_prompt`), banner de zona (`make_roblox_zone_banner`) y botón 3D CTA verde `#00B06F` (`make_roblox_subscribe_button`). |
| **`demo_1min_v2/v6/cinematography_subs_v6.py`** | **Dirección de cámara, subtítulos exactos estilo Baam y miniatura:** tabla de planos rápidos (`ShotSpec`, `query_shot_v6`), subtítulos Baam (`build_baam_words_v8`, `query_baam_word_v8`, `render_baam_subtitle_rgba`: **1 palabra**, **minúsculas sin puntuación conservando tildes**, `Arial Black` 4×, contorno circular negro + extrusión 3D negra inferior-derecha, blanco `#FFFFFF` / rojo `#FF3B3B` en palabras clave, pop `65 ms`, **ocultos durante *Impact Frames***) y compositor de miniatura `compose_youtube_thumbnail_v6`. |
| **`audio_library/`** + **`studio_mixer.py`** + **`lyria_generator.py`** | **Librería atmosférica Anti-Slop (100 % monetizable, cero atribución, cero síntesis NumPy):** 16 camas instrumentales atmosféricas (`bgm/{ambient_tension,ambient_intrigue,ambient_lofi_cozy,ambient_melancholy,climax_hybrid,outro_chill_groove}/`: 6 pistas 100 % originales generadas con **Vertex AI Lyria** en `cs-project-mooqtiqs` + 10 pistas `CC0-1.0` menos mainstream) y 52 SFX reales `CC0-1.0` (`sfx/{transitions_ui,comedy_reactions,combat_anime,foley_crowd}/`) en WAV `48 kHz` 16-bit estéreo, auditados en `audio_library/manifest.json`. `studio_mixer.py` bloquea clichés quemados (`BANNED_CLICHE_BGM_IDS`), ofrece auto-abastecimiento (`audit_and_provision_script_audio`), *crossfades* musicales, cortes cómicos en seco (`0.0` + *record scratch* real), hueco dinámico de EQ vocal (`250 Hz – 3.8 kHz`), *sidechain ducking* y masterización lineal EBU R128 (`-14.5 LUFS`, `TP <= -1.5 dBFS`). |
| **`demo_1min_v2/v6/contracts_v6.py`** | **Contratos compartidos del motor:** tipos congelados (`MaterialMode`, `PostFXParams`, `ShotSpec`, `SFXEvent`) compatibles con `audio_library/studio_mixer.py` y el render GPU V8. *(Nota: `demo_1min_v2/v6/audio_foley_v6.py` y `mix_final_v6.wav` quedan congelados como referencia histórica V6/V8; para todo episodio nuevo usar `audio_library/studio_mixer.py`).* |

---

## 3. Prohibiciones y Buenas Prácticas Obligatorias

1. **Nunca rehacer el motor desde cero:** Cualquier episodio nuevo reutiliza `DemoV6Engine`, `draw_r6_character_v6`, `RobloxFaceRig`, `GPUParticleSystem`, `V6PostPipeline`, `roblox_ui_v8.py` y `cinematography_subs_v6.py` directamente desde `demo_1min_v2/`.
2. **Nunca basarse en `piloto_1min/` ni en `historia_15min/` para episodios nuevos:** Esas carpetas son entregables históricos cerrados (solo se importan primitivas geométricas base que `render_demo_v6.py` ya enlaza internamente; nunca escribir código nuevo sobre `piloto_1min/engine_3d.py` ni `demo_1min_v2/ui_cards_v2.py`).
3. **Nunca sobrescribir entregables previos:** Prohibido modificar, borrar o sobrescribir `piloto_1min/*`, `historia_15min/*`, `demo_1min_v2/demo_kiro_v2..v10*.mp4`, `demo_1min_v2/v6/mix_final_v6.wav`, `demo_1min_v2/v6/mix_final_v9_real_audio.wav` o `demo_1min_v2/qa_v8/*`.
4. **Prohibido audio sintético, clichés quemados o Content ID (Auto-Abastecimiento Anti-Slop obligatorio):** Todo episodio nuevo **debe** usar camas atmosféricas y SFX reales desde **`audio_library/`** vía **`audio_library/studio_mixer.py`** (cero osciladores `numpy`/`scipy`, cero clichés quemados de comedia infantil/ukelele corporativo/MIDI chillón, cero OST con copyright). Antes de mezclar, auditar el guion contra `audio_library/manifest.json`: si falta un ambiente o SFX, descargarlo de fuentes `CC0-1.0` verificadas y, si no existe con la calidad exacta, generar música/ambientes a medida con **Vertex AI Lyria** (`audio_library/lyria_generator.py` en `cs-project-mooqtiqs`) o SFX mediante *Text-to-SFX* real (`TangoFlux` / `Stable Audio Open`) o diseño sonoro multicapa sobre grabaciones foley reales, registrando cada activo nuevo en `audio_library/manifest.json`.
5. **Aislamiento estricto por episodio:** Cada episodio nuevo vive en su propia carpeta:
   `episodios/epXX_<slug>/` (por ejemplo `episodios/ep02_torneo_volcan/`) con su propio `script_epXX.json`, `audio/`, `qa/`, `render_epXX.py`, `epXX_<slug>.mp4` y `thumbnail_epXX.png`, importando el motor compartido desde `demo_1min_v2/` y el mezclador desde `audio_library/`.
6. **Disciplina de *lip-sync* y *Impact Frames*:**
   - En narración voz en off (`direct_dialogue=False`), la boca de Kiro permanece **quieta** (cero *mouth-flap*); el *lip-sync* 30 fps se activa **únicamente** en diálogos directos (`direct_dialogue=True`) y cierres directos a cámara.
   - Durante los *Impact Frames* B/N (`impact_mode != 0`), **ocultar siempre** tanto los widgets `roblox_ui_v8.py` como los subtítulos Baam para impacto puro de anime.
7. **Escenarios nuevos siempre con batching estático:** Todo escenario nuevo escrito para un episodio debe separar su arquitectura fija (`_static`, registrada con `eng.activate_static_set(cache_key, static_fn)`) de sus elementos animados (`_dynamic`) para sostener `~75–80 fps` en episodios de 15–30 minutos.
8. **Assets reales del catálogo de Roblox obligatorios:** Todo peinado UGC, prenda R6, accesorio, prop de vestuario o cara 2D nueva debe basarse o importarse de ítems reales de `https://rolimons.com/roblox-catalog` y `https://roblox.com/catalog` siguiendo `.agents/rules/catalogo-assets-roblox.md` (100 % cuerpos `Blocky R6` también en mujeres, librería oficial de 11 peinados femeninos en tendencia con **láminas/capas fluidas Blender UGC + textura sedosa anisotrópica `1024×1024`**, prohibido cabellos de "tubos/salchichas" y color negro mate plano).
9. **Caras 2D nivel `@Baamcito` + `faces_ugc_v5` (PROHIBIDO `PIL.ImageDraw`):** Queda estrictamente prohibido dibujar caras, ojos, cejas, dientes, lágrimas o bocas con primitivas de `PIL.ImageDraw`. Usar siempre `demo_1min_v2/faces_ugc_v5/` y láminas `3×3` generadas por `image-generator` sobre `#F5CBA7` extraídas sin halos con `extract_cell_rgba` (`demo_1min_v2/extract_v5_faces.py`).
10. **Ropa HD nivel V8 obligatoria:** Kiro conserva siempre su traje grafito tejido HD `1024×1024`, Fedora carbón y bufanda roja `R` exactos de `demo_1min_v2/v6/ugc_meshes_clothing_v6.py` (`generate_v6_hd_clothing`). Todos los personajes secundarios deben usar plantillas reales o texturas `1024×1024` creadas con el mismo motor textil HD (costuras, cierres, pliegues, AO de borde y calzado detallado; prohibida la ropa plana).
11. **Props héroe esculpidos + animación propia + `Grip` real:** Prohibido usar esferas o cajas crudas para objetos destacados. Todo prop héroe debe tener el nivel artesanal de la Espada Solar / Gomita (`_loft_grid_smooth`, perfiles torneados suaves, materiales `METAL`/`GLASS_JELLY`/`NEON`), **animación propia por cuadro** (ej. patas articuladas, ondas 3D, apertura de tapa, vapor GPU, trazado de lápiz) y sujeción real a la matriz `Grip` de las manos (`l_hand_m`/`r_hand_m`), nunca flotando ni incrustado en el torso.
12. **Séxtuple compuerta automática obligatoria + Mundos Vivos V8.6 + pantalla limpia:**
    - **Prohibición de *void stages* y cuota de mundo vivo (`living_world_v86.py`):** queda prohibido renderizar viñetas sobre pisos vacíos sin paredes ni horizonte. Usar vecindarios de 3 capas (`>= 60 u.` de profundidad `Z`), interiores cerrados de 3 paredes con ventanas, vida autónoma en `>= 60 %` de planos exteriores (`AutonomousTownLife`), traslación/acción corporal (`Walk-and-Talk`, sentados, corriendo) en `>= 45 %` de planos y variedad de escalas (`Wide`, `Macro`, `Close-Up`, `Colosal`).
    - Ejecutar **las seis** verificaciones automáticas antes de cualquier QA o render MP4 final (en Shorts obligatorias las 6; en episodios largos las 3 geométricas + `verify_overlay_bounds`):
      1. **Anti-colisión entre personajes (`verify_no_collisions`):** distancias horizontales `>= 2.15 u.` cuando `|dy| < 6 u.` (salvo contacto deliberado declarado como abrazo o rescate).
      2. **Anti-oclusión de cámara por frustum (`verify_no_camera_occlusions`):** auditar `10%`, `50%` y `90%` de todos los planos `scene` garantizando `z_cam >= 1.85 u.` y cero geometría/personajes bloqueando lente o sujeto principal.
      3. **Sujeto mirando a cámara (`verify_hero_facing_camera`):** el sujeto principal de cada plano se orienta a cámara (`cos >= 0.45`), salvo planos de espalda deliberados.
      4. **Anti-frontal plano `0°` (`verify_not_flat_frontal`):** al menos **`75 %` de los planos** deben tener ángulo dinámico `3/4` (`|yaw_cam_vs_hero| >= 18°`) con poses asimétricas *Moon Animator* (prohibido repetir planos frontales `0°` frente a pizarrón y la pose default `\o/` simétrica).
      5. **Límites seguros de overlays y portadas (`verify_overlay_bounds`):** verificar que subtítulos agrupados, contadores diegéticos y textos queden dentro de `x ∈ [60, 1020]`, que en portadas `9:16` ningún texto invada la caja superior derecha del menú de Shorts `[x > 860, y < 260]` ni tape sombreros (`>= 24 px` libres), y **prohibir barras HUD superiores permanentes y `draw_nametag` sobre cabezas en Shorts**.
      6. **Anti-solape de contadores diegéticos en perspectiva 3D (`verify_no_counter_overlap`):** escalar cualquier número flotante proporcionalmente a la profundidad (`1 / w`), ocultarlo en primeros planos emocionales y validar `0` superposiciones 2D (`margen >= 8 px`) entre badges o sobre letreros.
    - Antes de lanzar el render MP4 final, comparar siempre las capturas QA visualmente contra `demo_1min_v2/qa_v8/` y los referentes del formato.

---

## 4. Flujo Estándar Obligatorio por Episodio Nuevo (1, 10, 15 o 30 Min)

Ejecutar estas **5 fases en orden** para cada episodio en `episodios/epXX_<slug>/`:

1. **Fase 1 — Guion y JSON declarativo de escenas/diálogos (`script_epXX.json`):**
   - Escribir el guion completo con ritmo ágil estilo YouTube storytime en español de México (`es-419`), etiquetas vocales expresivas (`<laugh>`, `<sigh>`, `<short pause>`) únicamente en el texto de TTS, lista de `highlights` (palabras en rojo `#FF3B3B`, ~25%), marca `direct_dialogue` (`true`/`false`), bloque de escena, elenco (`cast`), `ui` (widgets Roblox V8) y `vfx`.
   - Si el episodio introduce personajes, estilos, peinados, ropa, accesorios o caras nuevas, **buscar primero** sus ítems y `Asset ID`s reales en `https://rolimons.com/roblox-catalog` y `https://roblox.com/catalog` conforme a `.agents/rules/catalogo-assets-roblox.md` (sin adivinar IDs de memoria) y registrarlos antes de modelar o renderizar.
2. **Fase 2 — Síntesis de voces, alineación y mezcla EBU R128:**
   - Sintetizar voces bloque por bloque (`audio/B001.wav`, …) con **`gemini-3.8-flash-tts`** siguiendo `.agents/rules/audio-gemini-tts.md` (prueba previa de 1 línea, 48 kHz PCM, reanudable).
   - Ensamblar `audio/voice_master.wav` limpio (con tono de sala sutil `-54 dBFS` y *crossfades*) y alinear palabra por palabra con **`faster-whisper`** -> `audio/alignment.json` (limpiando etiquetas `<...>` de las transcripciones).
   - Auditar los ambientes y SFX pedidos por el guion contra `audio_library/manifest.json` (auto-abasteciendo faltantes en `CC0-1.0` o vía **Vertex AI Lyria** / *Text-to-SFX* real sin síntesis NumPy) y mezclar con **`audio_library/studio_mixer.py`** (camas atmosféricas cálidas, hueco EQ `250 Hz – 3.8 kHz`, *sidechain ducking*, cortes cómicos en seco + *record scratch* real) -> `audio/mix_final.wav` masterizado a **`-14.5 LUFS`** (`True Peak <= -1.5 dBFS`).
3. **Fase 3 — Capturas QA visuales ANTES del render largo (`qa/`):**
   - Exportar 12–20 capturas 1080p cubriendo todos los escenarios nuevos, personajes, primeros planos faciales, widgets `roblox_ui_v8.py`, *Impact Frames* B/N y subtítulos Baam blancos/rojos.
   - Inspeccionar visualmente las capturas PNG (confirmar cero *clipping*, cero *Z-fighting*, texto legible y caras sin recortes de gorra/fedora) antes de lanzar el render completo.
4. **Fase 4 — Render GPU optimizado (`h264_amf` + doble PBO + batching estático):**
   - Renderizar a `1920×1080 @ 30 fps` (`yuv420p`, `High`, `CQP 18/19`, `+faststart`, `AAC 256 kbps 48 kHz`) usando **`AsyncFFmpegPBOPipe`** y sets cacheados en VRAM.
   - Usar **`--shadow-size 2048 --skip-review-clips`** por defecto para episodios largos de 10–30 minutos (calidad visual prácticamente idéntica a `4096` en 1080p, `PSNR 49.7–99.99 dB`), o **`--shadow-size 4096`** cuando se requiera modo Ultra explícito.
5. **Fase 5 — Verificación obligatoria y miniatura hero:**
   - Validar el MP4 final con `ffprobe` (resolución `1920×1080`, `30/1` fps exactos, conteo exacto de cuadros, duración y streams H.264/AAC) y con `ffmpeg -af ebur128=peak=true` (`-14.5 ± 0.5 LUFS`, `TP <= -1.5 dBFS`; si el AAC sube el pico, aplicar un limitador suave en el remux sin re-renderizar video).
   - Revisar visualmente clips/cuadros de muestra clave (inicio, clímax/Impact Frames y cierre CTA) y generar la miniatura `1920×1080` estilo Baam/Roblox (`compose_youtube_thumbnail_v6`).
