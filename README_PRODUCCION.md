# Guía de Producción — Canal `Kiro Blox` (Motor Roblox Studio V8 Optimizado)

Documentación operativa del motor 3D GPU local (**Python + ModernGL OpenGL 3.3 Core + FFmpeg `h264_amf`**) verificado en **AMD Radeon RX 9060 XT** para producir episodios de **1, 10, 15 y 30 minutos** con calidad visual Roblox Studio V8 (sombras suaves Poisson 12-tap IGN, rig facial multicapa GPU, partículas FBM, UI auténtica Roblox `StarterGui`/`CoreGui` y subtítulos 1 palabra estilo Baam).

---

## 1. Estructura de Carpetas del Proyecto

```text
Videos Roblox Baam/
├── AGENTS.md                           # Índice raíz siempre activo de las 6 reglas indispensables y política Git/local
├── .agents/
│   └── rules/                          # ★ TODAS LAS REGLAS MARCADAS COMO `trigger: always_on` (INDISPENSABLES)
│       ├── audio-gemini-tts.md         # Voces gemini-3.8-flash-tts 48 kHz, shorts_scroll_hook 0:00, Lyria/CC0 y EBU R128
│       ├── catalogo-assets-roblox.md   # Catálogo real Roblox, R6 100%, 11 peinados UGC 2-piezas y caras 2D de estudio
│       ├── guion-historias.md          # Fase 0 de historia: loglines, beat sheet, siembra/pago, story_lint.py y rúbrica 4.0/5
│       ├── motor-roblox-studio.md      # Motor visual V8, identidad Kiro, anti-colisión/anti-oclusión y flujo en 5 fases
│       ├── shorts-estilo3-fabula.md    # ★ Estilo 3 (105–155 s): 4 sub-variantes (3A/3B/3C/3D), Filtro Anti-Flop, elenco rotativo, 100 % Motor V8
│       └── shorts-kiro-baam.md         # Shorts 9:16 en 3 secciones (@Baamcito + @CusterkBloxy + @SoyGelo/Estilo 3), gancho 0:00, continuidad props y entrega local
├── README_PRODUCCION.md                # Esta guía operativa y benchmarks reales
├── assets_roblox_catalog/              # ★ CATÁLOGO REAL ROBLOX (manifiesto, builder UGC 2-piezas y decals faciales 512x512)
│   ├── manifest.json                   # Asset IDs reales verificados en rolimons.com y roblox.com/catalog
│   ├── build_female_hairs_ugc.py       # Generador determinista de mallas UGC 2-piezas (_head + _drape) + texturas 1024x1024
│   ├── fetch_11_female_hairs.py        # Descargador oficial de vistas previas 420x420 para los 11 peinados femeninos
│   └── faces/                          # Decals faciales 2D de estudio sin halos (cero PIL.ImageDraw)
├── audio_library/                      # ★ LIBRERÍA ATMOSFÉRICA ANTI-SLOP (48 kHz ESTÉREO, CERO CLICHÉS, CERO ATRIBUCIÓN)
│   ├── lyria_generator.py              # Generador original Vertex AI Lyria (`lyria-002` + `lyria-3-pro-preview`, cs-project-mooqtiqs)
│   ├── studio_mixer.py                 # Mezclador V10 (camas atmosféricas, shorts_scroll_hook automático 0:00, EQ vocal, EBU R128)
│   ├── build_shorts_scroll_hook.py     # Constructor CC0-1.0 del sonido gancho firma `shorts_scroll_hook.wav` (0.34 s)
│   ├── curate_download_library.py      # Curador reanudable, control de calidez espectral y auditor ffprobe/espectro
│   ├── manifest.json                   # Registro auditado de activos (16 BGM atmosféricos + 66+ SFX CC0 incl. Ep05/Shorts, 0 atribución)
│   ├── CREDITOS_DESCRIPCION_YOUTUBE.txt# Estado de licencias (100 % Original-Lyria-VertexAI + CC0-1.0, libre de Content ID)
│   ├── bgm/                            # 16 camas atmosféricas cálidas (6 originales Vertex AI Lyria + 10 CC0-1.0 menos mainstream)
│   │   ├── ambient_tension/            # lyria_dark_tension_pulse, cc0_dark_mystery_pulse, cc0_minimal_synth_doubts
│   │   ├── ambient_intrigue/           # lyria_indie_rhodes_intrigue, cc0_modern_puzzle_intrigue
│   │   ├── ambient_lofi_cozy/          # lyria_dusty_nocturnal_lofi, cc0_dusty_cup_of_tea_lofi, cc0_nocturnal_chillhop, cc0_chill_lofi_warm
│   │   ├── ambient_melancholy/         # lyria_intimate_reverb_piano, cc0_first_light_ambient_piano, cc0_intimate_piano_hope
│   │   ├── climax_hybrid/              # lyria_dark_cinematic_breakbeat, cc0_hybrid_electronic_breakbeat
│   │   └── outro_chill_groove/         # lyria_future_chill_outro, cc0_atmospheric_lofi_shinsei
│   └── sfx/                            # 53 efectos reales 100 % CC0-1.0 (incl. `shorts_scroll_hook.wav` obligatorio en Shorts 0:00)
│       ├── transitions_ui/             # 15 SFX (shorts_scroll_hook, whooshes, whip-pan, pops, clicks Roblox, alerta admin, shutter, riser)
│       ├── comedy_reactions/           # 14 SFX (record scratches, sub-boom, boing, slip, slide whistle, sad trombone, crickets, bonk)
│       ├── combat_anime/               # 13 SFX (espada, metal clash, carga eléctrica, rayo/trueno, sub-drop, golpes, anime_shine)
│       └── foley_crowd/                # 11 SFX (pasos piedra/madera, ropa/capa, agua lágrimas, murmullo, ovación estadio, confeti)
├── demo_1min_v2/                       # ★ MOTOR COMPARTIDO ESTÁNDAR V8 (REUTILIZAR EN TODOS LOS EPISODIOS)
│   ├── render_demo_v6.py               # Motor GPU optimizado (doble PBO asíncrono + batching estático + CLI)
│   ├── roblox_r6_engine.py             # Rig R6 Motor6D, solver analítico de pies y curvas Moon Animator
│   ├── roblox_face_engine.py           # Rig facial multicapa GPU 30 fps (mirada, parpadeo, cejas, lip-sync)
│   ├── particles_gpu.py                # Partículas procedurales FBM y cintas VFX 3D HDR en GPU
│   ├── faces_ugc_v5/                   # Decals faciales de alta precisión del elenco
│   ├── build_audio_v2.py               # Pipeline de referencia gemini-3.8-flash-tts + faster-whisper
│   ├── v6/
│   │   ├── shaders_post_v6.py          # PBR-Lite, cielo volumétrico SKY_FS_V7, SSAO, DoF, Impact Frames B/N
│   │   ├── ugc_meshes_clothing_v6.py   # 16 mallas .obj UGC suaves + 62 prendas HD 1024x1024 + crowd V7
│   │   ├── moon_poses_v6.py            # Coreografía Moon Animator, clearance clamp y arcos smear 3D
│   │   ├── sets_showcase_v6.py         # Escenarios 3D 3 capas con separación _static/_dynamic cacheada en GPU
│   │   ├── roblox_ui_v8.py             # UI auténtica Roblox 4x (Hotbar #00A2FF, PvP Topbar, Modales, CTA #00B06F)
│   │   ├── cinematography_subs_v6.py   # 39 planos, subtítulos Baam 1 palabra (Arial Black 4x) y miniatura
│   │   ├── audio_foley_v6.py           # Foley 48 kHz, cortes cómicos de música y mezcla EBU R128 (-14.5 LUFS)
│   │   ├── contracts_v6.py             # Contratos compartidos (MaterialMode, PostFXParams, ShotSpec, SFXEvent)
│   │   ├── meshes_obj/                 # 16 archivos .obj esculpidos cacheados
│   │   └── sfx_bank/                   # 14 efectos de sonido foley 48 kHz estéreo
│   ├── tools/
│   │   └── story_lint.py               # Linter narrativo Fase 0 (`short`, `short_estilo3`, `long`)
│   ├── qa_v8/                          # Capturas QA aprobadas de línea base V8 (NO modificar)
│   ├── qa_v8_fast/                     # Capturas QA + auditorías visuales 2048 vs 4096 y Antes vs Después
│   ├── demo_kiro_v8_roblox_ui_baam.mp4 # Entregable V8 línea base aprobada (intacto)
│   ├── demo_kiro_v8_fast.mp4           # Copia verificada renderizada con el motor V8 optimizado (intacto)
│   ├── demo_kiro_v9_real_audio.mp4     # Demo V8 con mezcla V9 audio real histórico (intacto)
│   └── demo_kiro_v10_ambient_audio.mp4 # ★ Demo V10 con camas atmosféricas originales Vertex AI Lyria + SFX CC0 (-14.5 LUFS)
├── episodios/                          # ★ NUEVOS EPISODIOS LARGOS (solo local vía .gitignore)
│   └── epXX_<slug>/                    # script_epXX.json, audio/, qa/, render_epXX.py, MP4 y miniatura
├── shorts/                             # ★ YOUTUBE SHORTS 9:16 Y CARPETAS DE ENTREGA (solo local vía .gitignore)
│   ├── shXX_<slug>/                    # Producción técnica del Short (script, audio, qa, render_shXX.py, MP4)
│   └── Short_XX_<Nombre>/              # Carpeta limpia de publicación (MP4 hardlink, portadas 9:16/16:9, título y descripción)
├── canal_youtube/                      # Branding local del canal (perfil, portada/banner y descripción — solo local vía .gitignore)
├── guiones_desarrollo/                 # ★ DESARROLLO NARRATIVO FASE 0 (versionado en Git)
│   ├── banco_premisas.md               # Premisas de Shorts (Estilos 1, 2, E1–E10 Estilo 3 y Tier-S S1–S8)
│   ├── estilo3_estudio_referencias.md  # Estudio de 7 Shorts virales (transcripciones + mecánica narrativa)
│   ├── mapa_viralidad_guiones.md       # Mapa empírico de viralidad (65+ Shorts comparados + 19 guiones verbatim)
│   └── ep2_propuestas_beat_sheet.md    # Propuestas de beat sheet para Episodio 2
├── historia_15min/                     # Entregable Episodio 1 (15 min) cerrado — NO modificar
├── piloto_1min/                        # Entregables piloto históricos cerrados — NO modificar
└── referencias/                        # Referencias visuales de dirección de arte (solo local vía .gitignore)
    └── estilo3_shorts/                 # 32 capturas de historia organizadas por Short + README índice
```

---

## 2. Comandos Listos para Copiar (PowerShell)

Ejecutar desde la raíz del proyecto (`Videos Roblox Baam/`).

### A. Exportar capturas QA antes de renderizar (16 stills 1080p + tira + miniatura)
```powershell
# Exportar QA en carpeta dedicada sin tocar qa_v8/
python -u demo_1min_v2/render_demo_v6.py qa --qa-dir qa_v8_fast --shadow-size 2048

# Exportar QA en modo Ultra (sombras 4096)
python -u demo_1min_v2/render_demo_v6.py qa --qa-dir qa_v8_ultra --shadow-size 4096
```

### B. Render rápido de producción (recomendado para episodios de 10–30 min)
Usa `--shadow-size 2048` (default, visualmente indistinguible en 1080p: `PSNR 49.7–99.99 dB`) y `--skip-review-clips` para omitir la generación extra de clips `rev_*` cuando el episodio ya pasó QA:
```powershell
python -u demo_1min_v2/render_demo_v6.py render `
  --out demo_kiro_v8_fast.mp4 `
  --shadow-size 2048 `
  --skip-review-clips
```

### C. Render calidad Ultra (mapa de sombras `4096×4096`)
```powershell
python -u demo_1min_v2/render_demo_v6.py render `
  --out demo_kiro_v8_ultra.mp4 `
  --shadow-size 4096 `
  --skip-review-clips
```

### D. Render completo con clips de revisión automática `rev_v8_part*.mp4`
```powershell
python -u demo_1min_v2/render_demo_v6.py render --out demo_kiro_v8_check.mp4 --qa-dir qa_v8_check
```

### E. Verificación obligatoria de entregable (`ffprobe` + sonoridad EBU R128)
```powershell
$ffdir = "C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-essentials_build\bin"

# 1. Validar resolución, 30 fps exactos, perfil High y streams H.264/AAC
& "$ffdir\ffprobe.exe" -v error `
  -show_entries stream=index,codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,avg_frame_rate,nb_frames,sample_rate,channels:format=duration,size `
  -of default=noprint_wrappers=1 demo_1min_v2/demo_kiro_v8_fast.mp4

# 2. Validar sonoridad EBU R128 (-14.5 ± 0.5 LUFS, True Peak <= -1.5 dBFS)
& "$ffdir\ffmpeg.exe" -nostats -i demo_1min_v2/demo_kiro_v8_fast.mp4 -af ebur128=peak=true -f null -
```

### F. Auditoría de librería atmosférica V10, mezcla `studio_mixer.py` y mux sin re-renderizar video
```powershell
# 1. Auditar integridad 48 kHz PCM, picos, centroides y manifiesto de los 68 activos
python -u audio_library/curate_download_library.py --audit-only

# 2. Generar mezcla maestra V10 atmosférica (-14.5 LUFS, True Peak <= -1.5 dBFS, 0 atribución requerida)
python -u audio_library/studio_mixer.py --demo-v10
# (Opcional: usar las camas CC0 indie/ambient en lugar de Lyria -> añadir --cc0-bgm)

# 3. Unir nueva mezcla V10 sobre video ya renderizado sin perder calidad de video (-c:v copy)
$ffdir = "C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-essentials_build\bin"
& "$ffdir\ffmpeg.exe" -y -i demo_1min_v2/demo_kiro_v8_fast.mp4 -i demo_1min_v2/v6/mix_final_v10_ambient.wav `
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest `
  demo_1min_v2/demo_kiro_v10_ambient_audio.mp4

# 4. O renderizar desde GPU pasando directamente el mix atmosférico con --audio-mix
python -u demo_1min_v2/render_demo_v6.py render `
  --out demo_kiro_v10_ambient_audio.mp4 `
  --audio-mix v6/mix_final_v10_ambient.wav `
  --shadow-size 2048 --skip-review-clips
```

### G. Prueba de humo de mallas UGC y ropa HD 1024×1024
```powershell
python -u demo_1min_v2/v6/ugc_meshes_clothing_v6.py
```

---

## 3. Benchmarks Reales en GPU Local (AMD Radeon RX 9060 XT)

Medidos sobre la secuencia completa V8 (`80.62 s`, `2,419` cuadros generados a `1920×1080 @ 30 fps`, `h264_amf` CQP 18/19 + `AAC 256 kbps 48 kHz`):

| Configuración | Tiempo real (`80.62 s` / `2,419 f`) | FPS reales (Total incl. pre-warm) | FPS sostenidos (GPU+PBO+encode) | Aceleración vs V8 | Proyección **15 min** (`27,000 f`) | Proyección **30 min** (`54,000 f`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Antes — V8 Línea Base** (`4096`, sin batching, `read_rgb_bytes` síncrono) | `44.50 s` | `54.3 fps` | `54.3 fps` | `1.00×` | `8 min 17 s` (`497 s`) | `16 min 34 s` (`994 s`) |
| **Después — V8 Optimizado Default** (`--shadow-size 2048 --skip-review-clips`, doble PBO + batching estático + pre-warm paralelo) | **`32.53 s`** *(30.70 s stream + 1.83 s pre-warm)* | **`74.4 fps`** | **`78.8 fps`** *(pico `87.7 fps`)* | **`1.37×`** total / **`1.45×`** stream | **`5 min 53 s`** sostenido (`6 min 03 s` conservador) | **`11 min 43 s`** sostenido (`12 min 06 s` conservador) |
| **Después — V8 Optimizado Ultra** (`--shadow-size 4096 --skip-review-clips`, doble PBO + batching estático + pre-warm paralelo) | **`32.36 s`** *(30.62 s stream + 1.74 s pre-warm)* | **`74.8 fps`** | **`79.0 fps`** *(pico `87.4 fps`)* | **`1.38×`** total / **`1.45×`** stream | **`5 min 52 s`** sostenido (`6 min 01 s` conservador) | **`11 min 41 s`** sostenido (`12 min 02 s` conservador) |

> **Nota sobre proyecciones de 15 y 30 minutos:** La columna "sostenido" suma al tiempo puro de stream (`27,000 / 78.8` y `54,000 / 78.8`) el costo estimado del pre-warm paralelo multi-hilo de subtítulos Baam (`~10 s` para ~1,000 palabras únicas en 15 min y `~18 s` para ~1,800 palabras únicas en 30 min). En ambos casos, un episodio de **30 minutos en 1080p** se renderiza en menos de **12 minutos** (más de **2.5× más rápido que tiempo real**).

### Resumen de Optimizaciones Verificadas (Cero Pérdida Visual)
1. **Batching GPU de geometría estática (`sets_showcase_v6.py` + `DemoV6Engine.activate_static_set`):**
   - Cada escenario compila su arquitectura fija **una sola vez** al cargarse en **1 único VAO de sombra unificado** (Pass 1) + grupos opacos fusionados por material/textura en VRAM (Coliseo: `264 → 30` grupos; Salón de Gremios: `224 → 41` / `220 → 37`; Cafetería: `111 → 50`; insertos macro: `61 → 11`, `60 → 10`, `63 → 13`).
   - Fidelidad pura del batching (`4096` sin batching vs `4096` con batching): **`PSNR 75.83–100.05 dB`** (`MAE ≤ 0.00008 / 255`).
2. **Pipeline asíncrono doble PBO + hilo escritor + drenaje `stderr` (`AsyncFFmpegPBOPipe`):**
   - Superpone render GPU del frame `N+1`, lectura DMA GPU→PBO del frame `N` y codificación `h264_amf` del frame `N-1` con pool acotado de 6 buffers reciclables (`bytearray` cero allocaciones por frame).
   - Validación cuadro a cuadro entre `demo_kiro_v8_roblox_ui_baam.mp4` y `demo_kiro_v8_fast.mp4` (`n = 0, 60, 608, 1482, 1483, 1484, 1485, 1982, 2331, 2417`): **0 cuadros perdidos, 0 duplicados, 0 desfase** (*Impact Frames* B/N clavados exactamente en `n = 1483` y `1484`).
3. **Comparativa visual `2048` vs `4096` en 1080p:**
   - `SCENE_FS_V6` escala automáticamente la penumbra Poisson 12-tap IGN según `textureSize(u_shadow, 0)`. En la lámina comparativa `demo_1min_v2/qa_v8_fast/shadow_compare_2048_vs_4096.png` con zoom `2.5×`, la diferencia en 1080p es prácticamente imperceptible (`PSNR 49.69–99.99 dB`, `MAE ≤ 0.103 / 255`), reduciendo 4× la VRAM del mapa de sombras (`16 MB` vs `64 MB`) y manteniendo `--shadow-size 4096` disponible en cualquier momento.

---

## 4. Cómo Iniciar un Episodio Nuevo (`episodios/epXX_<slug>/`)

0. **Fase 0 — Historia (`.agents/rules/guion-historias.md`):** escribe `story_dev.md` (logline, beat sheet, siembra → pago, arco de Kiro, rúbrica ≥ 4.0) partiendo de `guiones_desarrollo/` y valida el guion con `python3 demo_1min_v2/tools/story_lint.py episodios/epXX_<slug>/script_epXX.json --format long --target-seconds 900` (debe dar `PASS`).
1. Crea la carpeta `episodios/epXX_<slug>/` con `script_epXX.json`, `build_audio_epXX.py` (siguiendo `.agents/rules/audio-gemini-tts.md`: audita primero el guion contra `audio_library/manifest.json` para auto-abastecer faltantes vía `CC0-1.0` o **Vertex AI Lyria** / *Text-to-SFX* real y mezcla con `audio_library/studio_mixer.py`) y `render_epXX.py` (importando `DemoV6Engine`, `AsyncFFmpegPBOPipe`, `draw_r6_character_v6`, `roblox_ui_v8` y `cinematography_subs_v6` desde `demo_1min_v2/`).
2. Genera y audita `audio/voice_master.wav`, `audio/alignment.json` y `audio/mix_final.wav` (`-14.5 LUFS`, `True Peak <= -1.5 dBFS`, 100 % camas atmosféricas + SFX reales sin clichés ni atribución obligatoria).
3. Ejecuta `python -u episodios/epXX_<slug>/render_epXX.py qa` y valida visualmente todas las capturas en `episodios/epXX_<slug>/qa/`.
4. Ejecuta `python -u episodios/epXX_<slug>/render_epXX.py render --shadow-size 2048 --skip-review-clips`.
5. Verifica el MP4 con `ffprobe` + `ebur128`, revisa muestras clave y genera la miniatura `1920×1080` con `compose_youtube_thumbnail_v6`.
