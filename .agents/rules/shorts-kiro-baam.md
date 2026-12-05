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

### Sección 3 / Estilo 3 — Mundos con Regla Imposible + Fábula / Excepción Secreta Estilo `@SoyGelo` (Calidad V8 `Kiro Blox`)

> [!CAUTION]
> Igual que en la Sección 2, de `@SoyGelo` se adopta **exclusivamente la estructura narrativa y el formato de título**. Queda prohibido copiar sus historias, personajes, escenarios o estética: cada premisa debe ser **original** y producirse **100 % con el estándar visual y sonoro V8** de `Kiro Blox` (Kiro inmutable, elenco secundario rotativo `Blocky R6` con `Asset ID`s reales, caras 2D de estudio, triple compuerta anti-colisión/anti-oclusión/mirada a cámara, `shorts_scroll_hook` en `0.00 s`, `gemini-3.8-flash-tts` y `-14.5 ± 0.5 LUFS`). Para fábulas de 6 actos `"En este pueblo / En este mundo"` con sub-variantes **`3A/3B/3C/3D`**, **Filtro Anti-Flop** y **rotación 100 % del elenco secundario**, seguir la regla dedicada [`.agents/rules/shorts-estilo3-fabula.md`](shorts-estilo3-fabula.md). Short de referencia previo: `sh10_nadie_puede_saltar` ("AQUÍ NADIE PUEDE SALTAR!!!").

**Diferencia con la Sección 2:** en la Sección 2 Kiro gana con un **vacío legal** (lee la regla mejor que nadie); en la Sección 3 Kiro es **la única excepción secreta** a una ley de todo el mundo (pueblo, servidor, escuela) y el conflicto es **esconderla vs. usarla para salvar a todos**.

Los 6 pilares obligatorios de la **Sección 3**:
1. **Gancho `0:00–0:03` "En este [lugar] NADIE puede [acción básica de Roblox]":** la regla prohíbe una mecánica universal y reconocible del juego (saltar, correr, hablar en el chat, usar emotes, quitarse el accesorio). Oración 2 = consecuencia/castigo (*"el que salte, se va del pueblo"*), dicha por una autoridad (ej. **Rocco** como alcalde/admin/director, o un personaje nuevo).
2. **La excepción secreta de Kiro (`5 % – 25 %`):** Kiro revela solo a la audiencia que él sí puede hacerlo y lo esconde (salto secreto a escondidas, casi lo descubren, un aliado o la crush sospecha). Ironía dramática desde el primer cuarto del Short.
3. **HUD con UI real de Roblox que cuenta la regla:** el elemento de interfaz de la mecánica prohibida aparece en pantalla y cambia de estado con la historia (ej. botón de saltar con candado `SALTAR: BLOQUEADO → SOLO KIRO → DESBLOQUEADO`). Cumple el rol del contador vivo de la Sección 2.
4. **Abusador de la regla + crisis que la vuelve mortal (`25 % – 60 %`):** El villano (ej. **Dante** o un personaje nuevo) lucra con la prohibición (peaje, rampa, elevador, monopolio) y luego un desastre visual (tormenta, inundación, incendio, lava) hace que la regla atrape a todos y destruye el monopolio del villano.
5. **Clímax de revelación pública (`60 % – 80 %`):** la crush o un aliado le da el permiso emocional en 1–2 palabras (*"Kiro… salta."*) → Kiro usa su excepción a la vista de todos con *Impact Frame* B/N + `ComedyStop` → rescata al pueblo **incluyendo al villano**.
6. **Veredicto de la autoridad + remate kármico del villano (`80 % – 100 %`):** la autoridad cambia la regla para todos y el villano, al usar por primera vez la libertad que antes explotaba, sufre un remate absurdo (*"saltó tan alto… que nunca volvió a bajar"*) cerrado por la autoridad con una línea seca que explica la regla (*"Por eso estaba prohibido."*). Después, pregunta CTA *"¿Y tú qué harías si en tu pueblo nadie pudiera [acción]?"*.

**Títulos de la Sección 3:** principal **corto, gritado y casi todo en `MAYÚSCULAS`** con signos múltiples + 2 emojis (`AQUÍ NADIE PUEDE SALTAR!!! 😱🚫`), con A/B en primera persona que delata la excepción (`En Este Pueblo De Roblox NADIE PUEDE SALTAR... Menos Yo 😳`) o el giro emocional (`Mi Botón De SALTAR Era Un Secreto... Hasta Que El Río Se Desbordó 😭🌊`). En la portada: la regla como titular (`NADIE PUEDE SALTAR!!!`) + cinta con la excepción (`...MENOS YO`) y Kiro usando su excepción mientras los demás no pueden.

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
- **Formato de video:** `1080×1920` vertical (`9:16`), **`30 fps` exactos**, `h264_amf` (`CQP 18`, `yuv420p`, `High`, `+faststart`, `AAC 256 kbps 48 kHz`), masterizado con `audio_library/studio_mixer.py` a **`-14.5 ± 0.5 LUFS`** (`True Peak <= -1.5 dBFS` en WAV y en MP4).
- **Cámara vertical dinámica `3/4` (PROHIBIDOS los frontales planos a `0°`):** abrir `0:00` y los golpes cómicos con *zoom* / **motion blur radial**; usar ángulos dinámicos `3/4` (`20°–35°`), *over-the-shoulder*, picados suaves y contrapicados con cortes cada `2–4 s` y poses asimétricas *Moon Animator* (`moon_poses_v6.py`).
- **Iluminación cálida V8 (*Roblox Future Lighting*):** prohibidas las paredes grises planas de consultorio; iluminar interiores con ventanas laterales cálidas, rayos de sol (`v6_godray`), separación por *rim light* y *bokeh* suave igual que `demo_1min_v2`.
- **Estándar visual estricto (`catalogo-assets-roblox.md` + `motor-roblox-studio.md`):**
  - **Caras 2D:** prohibido `PIL.ImageDraw`; usar únicamente `faces_ugc_v5/` y láminas `3×3` de estudio (`image-generator` sobre `#F5CBA7` extraídas sin halos).
  - **Cabello y Ropa:** usar los 11 peinados femeninos icónicos en tendencia con **láminas fluidas Blender UGC de 2 piezas (`_head` + `_drape`) + textura sedosa anisotrópica `1024×1024`** (cero "tubos/salchichas"); Kiro usa siempre su traje HD, Fedora y bufanda `R` exactos de `ugc_meshes_clothing_v6.py`, y el elenco secundario usa el mismo motor textil HD `1024×1024`.
  - **Consistencia 100 % por personaje y continuidad lógica de props:** prohibido cambiar el peinado o perder el accesorio firma de un personaje entre planos de un mismo Short (ej. Mía conserva su mismo peinado UGC 2-piezas y audífonos `103775102214248` en todas sus apariciones). Prohibido mostrar un prop en su estado "después" antes de que ocurra la acción física en pantalla (ej. el tupper entra liso sin nota, manos reales lo abren y pegan la notita antes del plano de lectura).
  - **Triple compuerta automática obligatoria antes de QA/render (`verify_no_collisions` + `verify_no_camera_occlusions` + `verify_hero_facing_camera`):** validar distancia horizontal entre personajes `>= 2.15 u.` cuando su diferencia de altura es `< 6 u.` (cero *clipping* de Fedora, sillas o pupitres; salvo contacto deliberado), auditar por frustum inicio (`5 %`), mitad (`50 %`) y fin (`95 %`) de todos los planos `scene` garantizando `z_cam >= 1.85 u.` y cero geometría o personajes tapando la cámara o al sujeto principal, y confirmar que el sujeto principal de cada plano mira a cámara (`cos >= 0.45`) salvo planos de espalda deliberados.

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
   - Validar el MP4 con `ffprobe` (`1080×1920`, `30/1` fps, conteo exacto de cuadros, H.264/AAC) y `ffmpeg -af ebur128=peak=true` (`-14.5 ± 0.5 LUFS`, `TP <= -1.5 dBFS`; si el AAC sube el pico, aplicar un limitador suave en el remux).
   - Generar en local (excluido de Git vía `.gitignore`) una carpeta limpia de entrega **`shorts/Short_XX_<Nombre>/`** sin scripts `.py` ni temporales que incluya:
     1. **`Short_XX_<Nombre>.mp4`**: *hardlink* NTFS al MP4 final (`0 MB` extra en disco).
     2. **Portada vertical oficial `9:16` (`1080×1920`, sombras `4096`, `PNG` + `JPG < 2 MB`)** y respaldo horizontal `16:9` (`1920×1080`, `JPG < 2 MB`): cero *speedlines* cruzando caras (solo perímetro exterior), titular 3D sticker despejado `>= 24 px` arriba de sombreros/cabellos (verificado con `project_world_to_px`), poses de brazos que no apunten directo al lente y zona inferior `y >= 1520 px` libre para la UI de YouTube Shorts.
     3. **`TITULO_Y_DESCRIPCION_SHORT_XX.md`** y **`TITULO_Y_DESCRIPCION_COPIAR_PEGAR.txt`**: título principal de alto CTR + opciones A/B, descripción lista para pegar, comentario fijado y etiquetas de YouTube Studio.
