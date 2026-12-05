---
trigger: always_on
description: "Regla indispensable permanente (always_on) de YouTube Shorts verticales (9:16, 1080x1920) de Kiro Blox en 3 secciones oficiales: Sección 1 (Historias cotidianas estilo @Baamcito), Sección 2 (Premisas adictivas high-concept y vacíos legales estilo @CusterkBloxy) y Sección 3 (Mundos con regla imposible + excepción secreta estilo @SoyGelo), todas con calidad visual/sonora superior V8, gancho shorts_scroll_hook 0:00, validación anti-colisión/anti-oclusión y paquete local de entrega."
---

# Regla Oficial de YouTube Shorts (`9:16`) de `Kiro Blox` — 3 Secciones Editoriales (`@Baamcito` + `@CusterkBloxy` + `@SoyGelo` V8)

**Regla Indispensable Permanente (`always_on`) del proyecto `Kiro Blox`.** Define el estándar editorial, narrativo, visual, sonoro y de entrega local para **todos los YouTube Shorts verticales (`1080×1920`, `9:16`)**, divididos oficialmente en **3 Secciones Editoriales** producidas siempre con nuestra máxima calidad técnica V8. Trabaja junto con `.agents/rules/catalogo-assets-roblox.md`, `.agents/rules/motor-roblox-studio.md`, `.agents/rules/audio-gemini-tts.md`, `.agents/rules/guion-historias.md` y `.agents/rules/shorts-estilo3-fabula.md`.

---

## 1. Formato Real, Duraciones y Aislamiento de Entregables

- **Tres estilos y duraciones oficiales de YouTube Shorts (`9:16`, evitar chistes vacíos de 15 s):**
  1. **Estilo 1 — Short Rápido de 1 Escena (`50–60 s`, `~145–175 palabras`):** 1 locación principal (camión escolar, calle/ambulancia, fila, salón) + 3 escaladas rápidas + remate + pregunta de comentario.
  2. **Estilo 2 — Short Storytime / High-Concept Completo (`95–145 s`, `~270–430 palabras`):** Micro-episodio con escalada en 3–5 golpes por horas/días o contador en pantalla + clímax + doble remate cómico (o embudo opcional a video largo) + pregunta de comentario.
  3. **Estilo 3 — Fábula de Regla Imposible (`105–155 s`, `~290–430 palabras`):** Historia de alto concepto `"En este pueblo / En este mundo..."` con Kiro forastero, **elenco secundario 100 % rotativo**, ráfaga inicial de 4–5 gags de mundo, pistas ambientales, Filtro Anti-Flop y giro de recontextualización (`3A` / `3B` / `3C` / `3D`), conservando **100 % Motor V8** (ver regla dedicada `.agents/rules/shorts-estilo3-fabula.md`).
- **Roblox Studio como "teatro" universal:** ~85 % de los Shorts son historias cotidianas, escolares, familiares, de crush inocente o premisas *high-concept* en primera persona actuadas con avatares R6; solo ~15 % transcurren directamente dentro de partidas de Roblox.
- **Aislamiento estricto por Short:** cada Short nuevo vive en su propia carpeta:
  `shorts/shXX_<slug>/` (por ejemplo `shorts/sh01_fingi_no_hablar_espanol/`, `shorts/sh03_no_pises_mi_sombra/`) con `script_shXX.json`, `audio/`, `qa/`, `render_shXX.py` y `shXX_<slug>.mp4`, importando el motor compartido desde `demo_1min_v2/` y el mezclador real desde `audio_library/studio_mixer.py`.

---

## 2. Las 3 Secciones Editoriales Oficiales de Shorts (`Kiro Blox`) y Regla de Elenco Rotativo

Todo Short nuevo del canal pertenece explícitamente a la **Sección 1**, **Sección 2** o **Sección 3 / Estilo 3** (declarado en `script_shXX.json`; para fábulas de **Estilo 3**, seguir además la regla dedicada `.agents/rules/shorts-estilo3-fabula.md`):

> [!IMPORTANT]
> **Elenco:** solo **Kiro** es indispensable. Los nombres de Beto, Mía, Dante, Rocco, Nube o Vex en esta regla son **ejemplos de reparto, no obligaciones**: si el papel no encaja con un recurrente, crea un personaje nuevo con el mismo estándar V8 y declara su look y voz en el `cast` (ver *Política de Elenco* en `motor-roblox-studio.md`).

### Sección 1 — Historias Cotidianas y Escolares Estilo `@Baamcito`
Storytimes cercanos en primera persona sobre la escuela, familia mexicana, crushes inocentes, bullies y "Karens" con karma poético. Cubre 5 categorías probadas:

| # | Categoría viral (Sección 1) | Mecánica narrativa | Reparto sugerido (opcional salvo Kiro) |
| :-: | :--- | :--- | :--- |
| 1 | **"Karens" / Adultos abusivos + Karma poético** | Kiro está herido o en desventaja → una adulta egoísta exige quitarle su lugar/objeto por una ridiculez → Kiro le sigue la corriente con malicia cómica → justicia poética exagerada. | **Kiro** (`Puck`), **Karen** (`Kore`), **Rocco** como paramédico/gerente/chofer (`Orus`). |
| 2 | **Crush escolar / Tradiciones curiosas / Romance inocente** | Regla curiosa (curita con nombre, botón, borrador) o proximidad incómoda (dormirse en su hombro 4 horas) → Kiro protege el secreto o se queda tieso → giro tierno/cómico al final. | **Kiro**, **Mía/Sora** (`Kore`) o **Nube** (`Leda`), **Beto** (`Fenrir`). |
| 3 | **El Bully ("el que me molesta") + Secreto o Empatía** | Humillación pública recurrente frente a todo el salón o la crush → ironía dramática conocida solo por la audiencia (su papá es chofer/alumno de Kiro, o Kiro lo cuida) → revelación o pacto empático que desarma al bully. | **Kiro**, **Dante** o **Vex** como bully (`Charon`/`Orus`), **Rocco** como papá/director, **Mía**. |
| 4 | **Caos escolar, familia mexicana y Roblox IRL** | Situación escolar silenciosa que escala al absurdo (ej. proyector conectado mientras la maestra juega un obby y muere 23 veces) → involucra a todo el salón/director → **giro familiar sorpresa** (era mamá jugando en la cuenta de la hermanita). | **Kiro**, **Maestra/Mamá** (`Kore`), **Hermanita** (`Leda`), **Rocco** como director, **Beto**. |
| 5 | **Superpoder con "maldición" o Parodia *High-Concept* cotidiana** | Premisa fantástica ligera con desventaja cómica diaria (visión de rayos X que no se apaga, parar el tiempo, cada mentira se cumple). | **Kiro**, **Beto**, **Nube**, **Dante**, **Rocco**. |

---

### Sección 2 — Premisas Adictivas *High-Concept* y Vacíos Legales Estilo `@CusterkBloxy` (Calidad V8 `Kiro Blox`)

> [!CAUTION]
> **PROHIBICIÓN ESTRICTA DE REBAJAR LA CALIDAD VISUAL:** Queda **100 % prohibido** imitar la estética visual, las caras simples, la iluminación plana o la animación básica de `@CusterkBloxy`. De `@CusterkBloxy` se adopta **exclusivamente su ingeniería narrativa de retención viral**. Toda historia de **Sección 2** debe producirse **100 % con nuestro estándar visual y sonoro superior V8**: Kiro inmutable (Fedora carbón + cinta carmesí + bufanda `R` + traje grafito HD), elenco (opcional salvo Kiro) 100 % `Blocky R6` con `Asset ID`s reales del catálogo de Roblox, caras 2D de estudio (**cero `PIL.ImageDraw`**), peinados femeninos UGC en 2 piezas (`_head` + `_drape`), props héroe esculpidos y animados en `Grip`, triple compuerta `verify_no_collisions` + `verify_no_camera_occlusions` + `verify_hero_facing_camera`, sonido gancho `shorts_scroll_hook` en `0.00 s`, voces expresivas `gemini-3.8-flash-tts` y alta densidad de SFX reales `CC0-1.0` a `-14.5 LUFS`.

Los 7 pilares obligatorios de ingeniería narrativa de **Sección 2** (extraídos de los Shorts de `22M–35.8M` de vistas):
1. **Gancho `0:00–0:02` de Regla del Mundo + Amenaza Personal Inmediata:** Cero saludos ni introducción. La oración 1 plantea una regla física o paradoja instantáneamente visualizable (*"En mi escuela, si alguien pisa tu sombra, tienes que obedecerlo todo el día"* / *"En este pueblo cada escalón que subes cuesta un peso"*); la oración 2 fija la amenaza urgente o límite personal, abriendo siempre en `0.00 s` con `shorts_scroll_hook` + zoom/motion-blur radial.
2. **Contador / Marcador Numérico Vivo en Pantalla:** Incluir un marcador 3D en el escenario y/o contador visual que cambia con cada golpe narrativo (`ALUMNOS LIBRES: 30 → 29 → 2 → 1 → 30`, reloj `09:00 → 12:00 → 18:00`, saldo `$1 → $10,000`) para generar urgencia visual imposible de ignorar al hacer *scroll*.
3. **Antagonista Monopolista / Abusador de la Regla:** Un villano arrogante (**Dante**, **Vex**, un adulto con poder o un antagonista nuevo creado para la historia) explota una herramienta o monopolio injusto (reflector gigante `SOL-3000`, elevador único, pintura total) para someter a todos.
4. **Escalada en 3 Intentos Fallidos con Reloj / Días (`15 % – 55 %`):** Tres soluciones de sentido común en golpes rápidos de `6–8 s` que fracasan cómicamente mientras se cierra el reloj y caen los aliados (recurrentes como **Beto**/**Mía** o personajes nuevos), elevando la presión hasta dejar a Kiro solo (`LIBRES: 1`).
5. **Giro de Ingenio "Vacío Legal 200 IQ" (`55 % – 78 %`):** En el punto más desesperado, Kiro aprovecha la letra exacta o la física real de la regla sin romper ninguna norma (ej. a las `12:00 PM` del mediodía la sombra cabe bajo sus propios tenis + usar una charola metálica espejo para rebotar el reflector y estirar la sombra del villano hasta su zapato).
6. **Contraataque + Reversión Kármica + Doble Remate / Embudo Opcional (`78 % – 97 %`):** El villano queda atrapado dentro de su propia regla (con *Impact Frame* B/N de 2 cuadros y *ComedyStop* exacto `0.0`), seguido por un segundo giro cómico en los últimos 4–5 s (ej. el Director Rocco prende faroles LED 24 horas justo antes del atardecer) y el cierre CTA de comentarios (o embudo explícito a un episodio largo cuando la historia forme parte de una saga).
7. **Fórmula Dual de Títulos CTR (A/B):** Combinar un titular principal en primera persona con 1–2 palabras clave en `MAYÚSCULAS` + `💀` + emoji temático (`En Mi Escuela Si Pisan Tu SOMBRA Te Controlan... Y Trajeron Un REFLECTOR 💀🔦`) con una variante A/B imperativa corta estilo `@CusterkBloxy` (`NO DEJES QUE PISEN TU SOMBRA 😭🔦`).

---

### Sección 3 / Estilo 3 — Fábula de Regla Imposible Estilo `@SoyGelo` (Calidad V8 `Kiro Blox`)

> [!CAUTION]
> Igual que en la Sección 2, de `@SoyGelo` se adopta **exclusivamente la arquitectura narrativa, ritmo rápido y limpieza visual**. Queda prohibido copiar sus historias o rebajar la calidad visual: cada premisa es **original** y se produce **100 % con el Motor V8.5** de `Kiro Blox`.

**Fuente única obligatoria de Sección 3 / Estilo 3:** seguir estrictamente [`.agents/rules/shorts-estilo3-fabula.md`](shorts-estilo3-fabula.md):
- **6 actos (`105–155 s`, `185–235 ppm` sin silencios muertos)** con regla imposible en `0:00` + **ráfaga de 4–5 gags visuales de mundo en `0:03–0:18`** + Kiro forastero + pistas ambientales sembradas + doble giro de recontextualización en **4 sub-variantes (`3A`, `3B`, `3C`, `3D`)** + **Filtro Anti-Flop**.
- **Elenco secundario 100 % rotativo:** **solo Kiro es fijo** (`Puck`); **prohibido** reciclar a Dante, Rocco, Mía, Beto o Nube en Estilo 3.
- **Pantalla limpia sin barra HUD fija ni nametags:** prohibidas las barras superiores fijas tipo dashboard y los `draw_nametag` sobre cabezas; usar únicamente **contadores diegéticos flotantes o letreros 3D en el mundo** (`0`, `800 m`, `HUMANOS RESTANTES: 1`) cuando la regla sea numérica.
- **Títulos y portadas anti-spoiler:** titular corto en `MAYÚSCULAS` + 2 emojis que muestre la regla o el peligro **sin revelar el giro final** ni en el texto ni en los props de portada.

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
5. **Cierres Anti-Caída (PROHIBIDOS los bloques de despedida de `4–5 s`):**
   - **En `3A / 3B / 3D` y Estilos 1–2 cómicos:** usar un **CTA-juego ultracorto (`≤ 1.8 s`, máx. `8–10` palabras, cero `<short pause>`)** pegado directamente a la imagen del remate (*"Dale like y suscríbete, pero con el pie"*, *"Dale like si tú también lo reportabas"*).
   - **En `3C` (emotivo / contador / romántico):** **CERO CTA verbal (`0.0 s`) y CERO botón rojo `SUSCRÍBETE`**; cortar `0.35–0.45 s` después de la última frase emotiva para disparar *rewatches*, likes y comentarios.
   - Complementar siempre en YouTube Studio con un **comentario fijado de encuesta rápida en 1 toque** (`¿Team A o Team B?`).
6. **Títulos de alto CTR y Cadencia Anti-Ahogo:**
   - Primera persona directa o regla en `MAYÚSCULAS` + 1–2 emojis **SIN spoilear el giro final** en el título ni en la portada.
   - Publicar **máximo 1 Short cada `18–24 h`** (ventana sugerida `16:00–19:00` CDMX) para no canibalizar el *seed pool* en canales jóvenes.

---

## 4. Dirección Visual `9:16` (`1080×1920`), Props Literales y Zonas Seguras

### A. Especificaciones de Render, Cámara, Iluminación y Anti-Colisión
- **Formato de video:** `1080×1920` vertical (`9:16`), **`30 fps` exactos**, `h264_amf` (`CQP 18`, `yuv420p`, `High`, `+faststart`, `AAC 256 kbps 48 kHz`), masterizado con `audio_library/studio_mixer.py` a **`-14.5 ± 0.5 LUFS`** (`True Peak <= -1.5 dBFS` en WAV y en MP4).
- **Cámara vertical dinámica `3/4` (PROHIBIDOS los frontales planos a `0°`):** abrir `0:00` y los golpes cómicos con *zoom* / **motion blur radial**; usar ángulos dinámicos `3/4` (`20°–35°`), *over-the-shoulder*, picados suaves y contrapicados con cortes cada `2–4 s` y poses asimétricas *Moon Animator* (`moon_poses_v6.py`).
- **Iluminación cálida V8 (*Roblox Future Lighting*):** prohibidas las paredes grises planas de consultorio; iluminar interiores con ventanas laterales cálidas, rayos de sol (`v6_godray`), separación por *rim light* y *bokeh* suave igual que `demo_1min_v2`.
- **Estándar visual estricto (`catalogo-assets-roblox.md` + `motor-roblox-studio.md`):**
  - **Caras 2D:** prohibido `PIL.ImageDraw`; usar únicamente `faces_ugc_v5/` y láminas `3×3` de estudio (`image-generator` sobre `#F5CBA7` extraídas sin halos).
  - **Cabello y Ropa:** usar los 11 peinados femeninos icónicos en tendencia con **láminas fluidas Blender UGC de 2 piezas (`_head` + `_drape`) + textura sedosa anisotrópica `1024×1024`** (cero "tubos/salchichas"); Kiro usa siempre su traje HD, Fedora y bufanda `R` exactos de `ugc_meshes_clothing_v6.py`, y el elenco secundario usa el mismo motor textil HD `1024×1024`.
  - **Consistencia 100 % por personaje y continuidad lógica de props:** prohibido cambiar el peinado o perder el accesorio firma de un personaje entre planos de un mismo Short (ej. Mía conserva su mismo peinado UGC 2-piezas y audífonos `103775102214248` en todas sus apariciones). Prohibido mostrar un prop en su estado "después" antes de que ocurra la acción física en pantalla (ej. el tupper entra liso sin nota, manos reales lo abren y pegan la notita antes del plano de lectura).
  - **Séxtuple compuerta automática + Estándar V8.6 "Mundos Vivos" (`living_world_v86.py`):** prohibido renderizar viñetas sobre pisos vacíos sin paredes (*0 % void stages*); construir con vecindarios de 3 capas (`>= 60 u.` profundidad `Z`), interiores cerrados de 3 paredes con ventanas, vida autónoma en `>= 60 %` de exteriores (`AutonomousTownLife`: peatones, vehículos, mascotas con despeje automático), bloqueo `Walk-and-Talk` / acción física en `>= 45 %` de planos y variedad de escalas (`Wide`, `Macro`, `Close-Up`, `Colosal`). Ejecutar obligatoriamente antes de QA/render las 6 compuertas (`verify_no_collisions` `>= 2.15 u.`, `verify_no_camera_occlusions` `z_cam >= 1.85 u.`, `verify_hero_facing_camera` `cos >= 0.45`, `verify_not_flat_frontal` `|yaw| >= 18°` en `>= 75 %`, `verify_overlay_bounds` `x ∈ [60, 1020]` + portada despejada `[x > 860, y < 260]` y `>= 24 px` sobre sombreros, y **`verify_no_counter_overlap`** con contadores escalados en perspectiva `1/w`).
  - **Cero HUD superior fijo y cero nametags flotantes (`draw_nametag`):** prohibido tapar la pantalla con barras dashboard permanentes o nombres MMO sobre cabezas; usar pantalla limpia y únicamente **contadores o letreros diegéticos en perspectiva 3D (`1/w`)** (`0`, `800 m`, `HUMANOS RESTANTES: 1`) cuando la regla sea numérica, ocultos en primeros planos emocionales.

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
- **Subtítulos V8.5 agrupados (`1–3` palabras, `≤ 16` caracteres):** usar `build_baam_words_v8(align, group_connectors=True)` + `render_baam_subtitle_rgba(..., max_width_px=920)` en **minúsculas sin puntuación conservando tildes**, agrupando conectores átonos (`en`, `de`, `la`, `el`, `y`, `que`, `no`…) con la palabra siguiente para **cero** frames con `"en"` suelto en `0:00`; `Arial Black` 4× con contorno negro circular grueso + extrusión negra, blanco `#FFFFFF`, rojo impacto `#FF3B3B` y dorado revelación `#FFD166` (en `3C`), centrados en **`y ≈ 1280–1360 px`** y **ocultos durante *Impact Frames***.
- **Botón CTA final `SUSCRÍBETE` (solo cuando hay CTA verbal `≤ 1.8 s`):** rectángulo rojo compacto en **`y ≈ 1460 px`** únicamente durante los últimos **`1.5–1.8 s`** en `3A/3B/3D` y Estilos 1–2; **omitir por completo en `3C` emotivo/poético**.

---

## 5. Flujo Obligatorio en 5 Fases por Short (`shorts/shXX_<slug>/`)

0. **Fase 0 — Desarrollo de historia (`.agents/rules/guion-historias.md`):** elegir premisa de `guiones_desarrollo/banco_premisas.md`, escribir `story_dev.md` (gancho de 3 s sin lore, beat sheet de Short, siembra → pago, doble remate, rúbrica ≥ 4.0) y pasar `python3 demo_1min_v2/tools/story_lint.py shorts/shXX_<slug>/script_shXX.json --format short --target-seconds 55` (o `--format short_estilo3 --target-seconds 115` en Estilo 3) con `PASS` antes de sintetizar voces.
1. **Fase 1 — Guion declarativo (`script_shXX.json`):** historia, etiquetas TTS (`<laugh>`, `<sigh>`, `<short pause>`), palabras `highlights` en rojo, `direct_dialogue`, catálogo de `Asset ID`s usados (`catalogo-assets-roblox.md`), expresión 2D por corte y lista de props.
2. **Fase 2 — Audio real, sonido gancho `0:00` obligatorio, auto-abastecimiento Anti-Slop y alineación:** voces `gemini-3.8-flash-tts` (`es-419` mexicano, 48 kHz PCM) → `voice_master.wav` → `faster-whisper` (`alignment.json`) → auditar el guion contra `audio_library/manifest.json` (auto-abasteciendo cualquier ambiente o SFX faltante en `CC0-1.0` o vía **Vertex AI Lyria** `audio_library/lyria_generator.py` / *Text-to-SFX* real, cero clichés quemados y cero síntesis NumPy) → **abrir obligatoriamente en `t = 0.00 s` con `shorts_scroll_hook`** (declarado en `script_shXX.json` y aplicado con `include_shorts_hook=True` / auto-validación `shorts/` en `audio_library/studio_mixer.py`, verificado en `sfx_cue_sheet.json`) → mezcla final a **`-14.5 LUFS`**, **`True Peak <= -1.5 dBFS`**, cero atribución obligatoria.
3. **Fase 3 — Capturas QA `1080×1920` (`qa/`) y validación comparativa rigurosa:** exportar 14–18 fotogramas clave (gancho `0:00`, todas las expresiones de Kiro, mujeres y secundarios, props esculpidos/animados legibles, subtítulos blanco/rojo y cierre `SUSCRÍBETE`), verificar `0 colisiones` y **compararlas visualmente** contra `demo_1min_v2/qa_v8/` y capturas reales de `@Baamcito`. Corregir cualquier rostro, cabello, prenda, prop o *clipping* antes de lanzar el render completo.
4. **Fase 4 — Render GPU `1080×1920 @ 30 fps`:** usar `DemoV6Engine` / `AsyncFFmpegPBOPipe` con batching estático de sets y `--shadow-size 2048`.
5. **Fase 5 — Verificación obligatoria, Portada GPU Ultra y Carpeta Limpia Local (`shorts/Short_XX_<Nombre>/`):**
   - Validar el MP4 con `ffprobe` (`1080×1920`, `30/1` fps, conteo exacto de cuadros, H.264/AAC) y `ffmpeg -af ebur128=peak=true` (`-14.5 ± 0.5 LUFS`, `TP <= -1.5 dBFS`; si el AAC sube el pico, aplicar un limitador suave en el remux).
   - Generar en local (excluido de Git vía `.gitignore`) una carpeta limpia de entrega **`shorts/Short_XX_<Nombre>/`** sin scripts `.py` ni temporales que incluya:
     1. **`Short_XX_<Nombre>.mp4`**: *hardlink* NTFS al MP4 final (`0 MB` extra en disco).
     2. **Portada vertical oficial `9:16` (`1080×1920`, sombras `4096`, `PNG` + `JPG < 2 MB`)** y respaldo horizontal `16:9` (`1920×1080`, `JPG < 2 MB`): cero *speedlines* cruzando caras (solo perímetro exterior), titular 3D sticker despejado `>= 24 px` arriba de sombreros/cabellos (verificado con `project_world_to_px`), poses de brazos que no apunten directo al lente y zona inferior `y >= 1520 px` libre para la UI de YouTube Shorts.
     3. **`TITULO_Y_DESCRIPCION_SHORT_XX.md`** y **`TITULO_Y_DESCRIPCION_COPIAR_PEGAR.txt`**: título principal de alto CTR + opciones A/B, descripción lista para pegar, comentario fijado y etiquetas de YouTube Studio.
