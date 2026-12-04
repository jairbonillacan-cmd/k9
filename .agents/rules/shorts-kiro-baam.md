---
trigger: always_on
description: "Regla indispensable permanente (always_on) para idear, escribir guiones, diseñar escenas, actuar expresiones, renderizar YouTube Shorts verticales (9:16, 1080x1920) de Kiro Blox al estilo @Baamcito, validar colisiones/oclusiones/continuidad y generar su portada GPU + paquete local de publicación."
---

# Regla Oficial de YouTube Shorts (`9:16`) de `Kiro Blox` — Estilo `@Baamcito`

**Regla Indispensable Permanente (`always_on`) del proyecto `Kiro Blox`.** Define el estándar editorial, narrativo, visual, sonoro y de entrega local para **todos los YouTube Shorts verticales (`1080×1920`, `9:16`)**. Trabaja junto con `.agents/rules/catalogo-assets-roblox.md`, `.agents/rules/motor-roblox-studio.md` y `.agents/rules/audio-gemini-tts.md`.

---

## 1. Formato Real, Duraciones y Aislamiento de Entregables

- **Tres estilos oficiales de YouTube Shorts (`9:16`, evitar chistes vacíos de 15 s):**
  1. **Estilo 1 — Short Rápido de 1 Escena (`50–60 s`, `~145–175 palabras`):** 1 locación principal (camión escolar, calle/ambulancia, fila, salón) + 3 escaladas rápidas + remate + pregunta de comentario.
  2. **Estilo 2 — Short Storytime Completo (`95–120 s`, `~270–350 palabras`):** Micro-episodio con 4–5 escenas escaladas por días o momentos + clímax + doble remate cómico + pregunta de comentario.
  3. **Estilo 3 — Fábula de Regla Imposible (`105–135 s`, `~290–390 palabras`):** Historia de alto concepto `"En este pueblo / En este mundo..."` con Kiro forastero, **elenco secundario 100 % rotativo**, ráfaga inicial de gags de mundo, pistas ambientales y giro de recontextualización (`3A` / `3B` / `3C`), conservando **100 % Motor V8** (ver regla dedicada `.agents/rules/shorts-estilo3-fabula.md`).
- **Roblox Studio como "teatro" universal:** ~85 % de los Shorts son historias cotidianas, escolares, familiares, de crush inocente o premisas *high-concept* en primera persona actuadas con avatares R6; solo ~15 % transcurren directamente dentro de partidas de Roblox.
- **Aislamiento estricto por Short:** cada Short nuevo vive en su propia carpeta:
  `shorts/shXX_<slug>/` (por ejemplo `shorts/sh01_maestra_proyector/`) con `script_shXX.json`, `audio/`, `qa/`, `render_shXX.py` y `shXX_<slug>.mp4`, importando el motor compartido desde `demo_1min_v2/` y el mezclador real desde `audio_library/studio_mixer.py`.

---

## 2. Las 5 Categorías Virales de Historias (y Regla de Elenco Rotativo)

Todo guion de Short de Estilo 1 o 2 encaja en una de estas 5 fórmulas probadas (para **Estilo 3**, seguir `.agents/rules/shorts-estilo3-fabula.md`):

> **Regla de elenco en Shorts:** **solo Kiro es fijo** (`Puck`, Fedora carbón + bufanda `R` + traje grafito HD). Los personajes secundarios sugeridos abajo son **opcionales y pueden rotar libremente** con personajes nuevos de cada historia para evitar historias repetitivas.

| # | Categoría viral | Mecánica narrativa | Reparto sugerido (`Kiro Blox`) |
| :-: | :--- | :--- | :--- |
| 1 | **"Karens" / Adultos abusivos + Karma poético** | Kiro está herido o en desventaja → una adulta egoísta exige quitarle su lugar/objeto por una ridiculez → Kiro le sigue la corriente con malicia cómica → justicia poética exagerada. | **Kiro** (`Puck`), **Karen** (`Kore`), **Rocco** como paramédico/gerente/chofer (`Orus`). |
| 2 | **Crush escolar / Tradiciones curiosas / Romance inocente** | Regla curiosa (curita con nombre, botón, borrador) o proximidad incómoda (dormirse en su hombro 4 horas) → Kiro protege el secreto o se queda tieso → giro tierno/cómico al final. | **Kiro**, **Mía/Sora** (`Kore`) o **Nube** (`Leda`), **Beto** (`Fenrir`). |
| 3 | **El Bully ("el que me molesta") + Secreto o Empatía** | Humillación pública recurrente frente a todo el salón o la crush → ironía dramática conocida solo por la audiencia (su papá es chofer/alumno de Kiro, o Kiro lo cuida) → revelación o pacto empático que desarma al bully. | **Kiro**, **Dante** o **Vex** como bully (`Charon`/`Orus`), **Rocco** como papá/director, **Mía**. |
| 4 | **Caos escolar, familia mexicana y Roblox IRL** | Situación escolar silenciosa que escala al absurdo (ej. proyector conectado mientras la maestra juega un obby y muere 23 veces) → involucra a todo el salón/director → **giro familiar sorpresa** (era mamá jugando en la cuenta de la hermanita). | **Kiro**, **Maestra/Mamá** (`Kore`), **Hermanita** (`Leda`), **Rocco** como director, **Beto**. |
| 5 | **Superpoder con "maldición" o Parodia *High-Concept*** | Premisa fantástica en primera persona con desventaja cómica diaria (visión de rayos X que no se apaga, parar el tiempo, cada mentira se cumple, volar con 10 extintores y romper el cielo pintado estilo *El Show de Kiro*). | **Kiro**, **Beto**, **Nube**, **Dante**, **Rocco**. |

---

## 3. Estructura Exacta del Guion y Estilo de Escritura (`es-419` Mexicano)

1. **`0:00 – 0:03` — Gancho literal inmediato + Sonido Gancho Firma en `0.00 s` (cero saludos, cero relleno):**
   - **Sonido gancho firma obligatorio en el cuadro 0 (`t = 0.00 s`):** **TODOS** los YouTube Shorts del canal (`sh01`, `sh02`, `sh03` y todos los futuros) **deben abrir obligatoriamente en el segundo exacto `0.00 s`** con el activo fijo **`shorts_scroll_hook`** (`audio_library/sfx/transitions_ui/shorts_scroll_hook.wav`, registrado en `audio_library/manifest.json` y `SFX_ALIAS_LAYERS` de `audio_library/studio_mixer.py`), sincronizado con el *zoom-in* / *motion blur* radial inicial. Es un diseño multicapa **100 % real `CC0-1.0` (cero síntesis NumPy)** de `0.34 s` compuesto por: (a) transiente táctil + destello brillante `> 4.1 kHz` en `0.000 s` que corta el *scroll* en bocinas de celular, (b) *whip-whoosh* rápido en `~0.018 s` acompañando el zoom de cámara y (c) *sub-punch* limpio `< 140 Hz` con hueco espectral que deja intacta la banda vocal (`250 Hz – 3.8 kHz`) cuando entra la primera palabra hablada de Kiro en `t ≈ 0.12 s`. Jamás omitirlo: usar siempre `SFXEvent(0.00, "shorts_scroll_hook", ...)` + `include_shorts_hook=True` en `studio_mixer.py` (que además lo valida automáticamente para cualquier ruta bajo `shorts/`).
   - La primera oración hablada plantea de golpe el conflicto del título en primera persona:
     - *"Me caí de la patineta y me rompí la pierna. Llegó la ambulancia por mí, pero una señora se metió corriendo primero."*
     - *"La laptop de mi maestra seguía conectada al proyector durante el examen y ella no tenía ni idea."*
2. **Oraciones ultracortas (`6–12 palabras`) + micro-diálogos secos:**
   - Alternar narración irónica en primera persona (*"Me congelé.", "Nadie respiró.", "En mi defensa…"*) con réplicas directas de 3 a 6 palabras sin abuso de *"dijo él / respondió ella"*.
   - **Disciplina facial y de *lip-sync*:** en narración voz en off (`direct_dialogue=False`), la boca de Kiro permanece **quieta** y el ritmo lo marcan los cambios rápidos de expresión 2D (`catalogo-assets-roblox.md`) en cada corte; activar *lip-sync* (`direct_dialogue=True`) únicamente en líneas dichas dentro de la escena o cierre directo a cámara.
3. **Escalada central en 3–4 golpes temporales (`15 % – 75 %`):**
   - Avanzar con marcadores temporales limpios (*"El lunes… / El martes en el recreo… / El miércoles en natación… / El jueves por fin…"* o *"Una hora después… / 4 horas…"*), subiendo el ridículo o la tensión en cada paso.
4. **Clímax + "Doble Remate" (`75 % – 95 %`):**
   - Resolver el conflicto central y soltar enseguida **un segundo chiste sorpresa de 1 línea** en los últimos 4–5 segundos (ej. al fondo del salón el bully también se rasca una curita; el papá chofer ahora deja a su propio hijo a dos cuadras).
5. **Cierre fijo de comentarios (`últimos 2–3 s`):**
   - Terminar siempre con: **`"Suscríbete y comenta [pregunta directa sobre el dilema, misterio o revancha del Short]"`** (ej. *"¿qué hubieras hecho tú con su secreto?"*, *"¿quién gana la revancha?"*, *"¿tú la hubieras despertado?"*).
6. **Títulos de alto CTR:**
   - Primera persona directa, **1–2 palabras clave en MAYÚSCULAS** (`PROYECTOR`, `RAYOS X`, `MI CHOFER`, `CURITA`, `CARA`) y sufijo `... 💀` + emoji temático (`🚑`, `✈️`, `🐻`, `⚽`) en historias de karma.

---

## 4. Dirección Visual `9:16` (`1080×1920`), Props Literales y Zonas Seguras

### A. Especificaciones de Render, Cámara, Iluminación y Anti-Colisión
- **Formato de video:** `1080×1920` vertical (`9:16`), **`30 fps` exactos**, `h264_amf` (`CQP 18`, `yuv420p`, `High`, `+faststart`, `AAC 256 kbps 48 kHz`), masterizado con `audio_library/studio_mixer.py` a **`-14.5 LUFS`** (`True Peak <= -1.5 dBFS` en WAV / `<= -1.2 dBFS` en MP4).
- **Cámara vertical dinámica `3/4` (PROHIBIDOS los frontales planos a `0°`):** abrir `0:00` y los golpes cómicos con *zoom* / **motion blur radial**; usar ángulos dinámicos `3/4` (`20°–35°`), *over-the-shoulder*, picados suaves y contrapicados con cortes cada `2–4 s` y poses asimétricas *Moon Animator* (`moon_poses_v6.py`).
- **Iluminación cálida V8 (*Roblox Future Lighting*):** prohibidas las paredes grises planas de consultorio; iluminar interiores con ventanas laterales cálidas, rayos de sol (`v6_godray`), separación por *rim light* y *bokeh* suave igual que `demo_1min_v2`.
- **Estándar visual estricto (`catalogo-assets-roblox.md` + `motor-roblox-studio.md`):**
  - **Caras 2D:** prohibido `PIL.ImageDraw`; usar únicamente `faces_ugc_v5/` y láminas `3×3` de estudio (`image-generator` sobre `#F5CBA7` extraídas sin halos).
  - **Cabello y Ropa:** usar los 11 peinados femeninos icónicos en tendencia con **láminas fluidas Blender UGC de 2 piezas (`_head` + `_drape`) + textura sedosa anisotrópica `1024×1024`** (cero "tubos/salchichas"); Kiro usa siempre su traje HD, Fedora y bufanda `R` exactos de `ugc_meshes_clothing_v6.py`, y el elenco secundario usa el mismo motor textil HD `1024×1024`.
  - **Consistencia 100 % por personaje y continuidad lógica de props:** prohibido cambiar el peinado o perder el accesorio firma de un personaje entre planos de un mismo Short (ej. Mía conserva su mismo peinado UGC 2-piezas y audífonos `103775102214248` en todas sus apariciones). Prohibido mostrar un prop en su estado "después" antes de que ocurra la acción física en pantalla (ej. el tupper entra liso sin nota, manos reales lo abren y pegan la notita antes del plano de lectura).
  - **Doble compuerta automática obligatoria antes de QA/render (`verify_no_collisions` + `verify_no_camera_occlusions`):** validar distancia entre personajes `>= 2.15 u.` (cero *clipping* de Fedora, sillas o pupitres) y auditar por frustum inicio (`5 %`), mitad (`50 %`) y fin (`95 %`) de todos los planos `scene` garantizando `z_cam >= 1.85 u.` y cero geometría o personajes tapando la cámara o al sujeto principal.

### B. Props Héroe Esculpidos con Animación Propia y Ambientación Mexicana
- **Props esculpidos y animados (nivel Espada Solar / Gomita — CERO esferas o cajas crudas):** todo objeto destacado debe modelarse con curvas suaves (`_loft_grid_smooth` / torneados), materiales PBR (`METAL`/`GLASS_JELLY`/`NEON`), **sujeción real al `Grip` de las manos** (`l_hand_m`/`r_hand_m`) y **animación propia por cuadro** (ej. araña con 8 patas articuladas rebotando, celular con ondas acústicas 3D y vibración, tupper `GLASS_JELLY` con tapa abriéndose + vapor `GPUParticleSystem` + notita con curvatura real de papel, cuaderno con hojas curvadas + espiral 3D + lápiz trazando en mano).
- **Props gigantes que cuentan el chiste de un vistazo:**
  - Celular 3D en primer plano con UI minimalista súper legible (llamada entrante, traductor o burbujas de chat grandes).
  - Cuadernos abiertos mostrando dibujos hechos a mano (muñequitos de palitos + corazones).
  - Pizarrones/proyectores recreando pantallas de juego con chat, marcador (`MaestraPro 0 | Hermanita 99`) y texto gigante (`NOOB`).
  - Yesos de pierna o momificación completa con ranura para ojos enojados, ondas amarillas concéntricas saliendo de micrófonos y nubes blancas de pelea con onomatopeyas (`¡FUA!`, `CRACK!`).
- **Sabor cotidiano mexicano en sets limpios:** letreros en español nítidos (`ABARROTES`, `ESCUELA`, `ESCUELA 2 CUADRAS`, `DIRECCIÓN`, `COCINA`, `SALIDA`, carteles `A B C`), mobiliario escolar real (libreros, tablero de avisos, ventanas con sol), colores cálidos vivos y cero desorden visual.

### C. Zonas Seguras de Interfaz en YouTube Shorts (`1080×1920`)
- **Personajes y caras:** centrados en **`y = 220..1180 px`**, evitando colocar información crítica en el margen derecho inferior (`x > 900 px`, `y > 950 px`) donde YouTube superpone los íconos de Like, Comentarios y Compartir.
- **Subtítulos estilo Baam (1 palabra):** **1 sola palabra a la vez**, **minúsculas sin puntuación conservando tildes**, `Arial Black` 4× con contorno negro circular grueso + extrusión negra, blanco `#FFFFFF` y ~25 % palabras de impacto en rojo `#FF3B3B`, centrados en **`y ≈ 1280–1360 px` (`~67–71 %` de altura)** y **ocultos durante *Impact Frames***.
- **Botón CTA final `SUSCRÍBETE`:** rectángulo rojo redondeado con borde blanco y sombra en los últimos **`2.5–3 s`**, centrado en **`y ≈ 1460 px`** (debajo del subtítulo y arriba del título/canal de la UI de Shorts).

---

## 5. Flujo Obligatorio en 5 Fases por Short (`shorts/shXX_<slug>/`)

0. **Fase 0 — Desarrollo de historia (`.agents/rules/guion-historias.md`):** elegir premisa de `guiones_desarrollo/banco_premisas.md`, escribir `story_dev.md` (gancho de 3 s sin lore, beat sheet de Short, siembra → pago, doble remate, rúbrica ≥ 4.0) y pasar `python3 demo_1min_v2/tools/story_lint.py shorts/shXX_<slug>/script_shXX.json --format short --target-seconds 55` (o `--format short_estilo3 --target-seconds 115` en Estilo 3) con `PASS` antes de sintetizar voces.
1. **Fase 1 — Guion declarativo (`script_shXX.json`):** historia, etiquetas TTS (`<laugh>`, `<sigh>`, `<short pause>`), palabras `highlights` en rojo, `direct_dialogue`, catálogo de `Asset ID`s usados (`catalogo-assets-roblox.md`), expresión 2D por corte y lista de props.
2. **Fase 2 — Audio real, sonido gancho `0:00` obligatorio, auto-abastecimiento Anti-Slop y alineación:** voces `gemini-3.8-flash-tts` (`es-419` mexicano, 48 kHz PCM) → `voice_master.wav` → `faster-whisper` (`alignment.json`) → auditar el guion contra `audio_library/manifest.json` (auto-abasteciendo cualquier ambiente o SFX faltante en `CC0-1.0` o vía **Vertex AI Lyria** `audio_library/lyria_generator.py` / *Text-to-SFX* real, cero clichés quemados y cero síntesis NumPy) → **abrir obligatoriamente en `t = 0.00 s` con `shorts_scroll_hook`** (declarado en `script_shXX.json` y aplicado con `include_shorts_hook=True` / auto-validación `shorts/` en `audio_library/studio_mixer.py`, verificado en `sfx_cue_sheet.json`) → mezcla final a **`-14.5 LUFS`**, **`True Peak <= -1.5 dBFS`**, cero atribución obligatoria.
3. **Fase 3 — Capturas QA `1080×1920` (`qa/`) y validación comparativa rigurosa:** exportar 14–18 fotogramas clave (gancho `0:00`, todas las expresiones de Kiro, mujeres y secundarios, props esculpidos/animados legibles, subtítulos blanco/rojo y cierre `SUSCRÍBETE`), verificar `0 colisiones` y **compararlas visualmente** contra `demo_1min_v2/qa_v8/` y capturas reales de `@Baamcito`. Corregir cualquier rostro, cabello, prenda, prop o *clipping* antes de lanzar el render completo.
4. **Fase 4 — Render GPU `1080×1920 @ 30 fps`:** usar `DemoV6Engine` / `AsyncFFmpegPBOPipe` con batching estático de sets y `--shadow-size 2048`.
5. **Fase 5 — Verificación obligatoria, Portada GPU Ultra y Carpeta Limpia Local (`shorts/Short_XX_<Nombre>/`):**
   - Validar el MP4 con `ffprobe` (`1080×1920`, `30/1` fps, conteo exacto de cuadros, H.264/AAC) y `ffmpeg -af ebur128=peak=true` (`~-14.5 LUFS`, `TP <= -1.2 dBFS`).
   - Generar en local (excluido de Git vía `.gitignore`) una carpeta limpia de entrega **`shorts/Short_XX_<Nombre>/`** sin scripts `.py` ni temporales que incluya:
     1. **`Short_XX_<Nombre>.mp4`**: *hardlink* NTFS al MP4 final (`0 MB` extra en disco).
     2. **Portada vertical oficial `9:16` (`1080×1920`, sombras `4096`, `PNG` + `JPG < 2 MB`)** y respaldo horizontal `16:9` (`1920×1080`, `JPG < 2 MB`): cero *speedlines* cruzando caras (solo perímetro exterior), titular 3D sticker despejado `>= 24 px` arriba de sombreros/cabellos (verificado con `project_world_to_px`), poses de brazos que no apunten directo al lente y zona inferior `y >= 1520 px` libre para la UI de YouTube Shorts.
     3. **`TITULO_Y_DESCRIPCION_SHORT_XX.md`** y **`TITULO_Y_DESCRIPCION_COPIAR_PEGAR.txt`**: título principal de alto CTR + opciones A/B, descripción lista para pegar, comentario fijado y etiquetas de YouTube Studio.
