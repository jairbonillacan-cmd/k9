---
trigger: model_decision
description: "Regla oficial para idear, escribir guiones, diseñar escenas, actuar expresiones y renderizar YouTube Shorts verticales (9:16, 1080x1920) de Kiro Blox al estilo @Baamcito: duraciones óptimas (55s y 95-120s), las 5 categorías virales de historias, estructura oración por oración, encuadre 9:16, props literales, ambientación mexicana, subtítulos de 1 palabra y CTA de comentarios. Aplicar siempre que se planee, escriba o produzca un Short."
---

# Regla Oficial de YouTube Shorts (`9:16`) de `Kiro Blox` — Estilo `@Baamcito`

Esta regla define el estándar editorial, narrativo y técnico para **todos los YouTube Shorts verticales (`1080×1920`, `9:16`)** del canal `Kiro Blox`. Trabaja junto con `.agents/rules/catalogo-assets-roblox.md`, `.agents/rules/motor-roblox-studio.md` y `.agents/rules/audio-gemini-tts.md`.

---

## 1. Formato Real, Duraciones y Aislamiento de Entregables

- **Dos duraciones validadas (evitar chistes vacíos de 15 s):**
  1. **Short Rápido de 1 Escena (`50–60 s`, `~145–175 palabras`):** 1 locación principal (camión escolar, calle/ambulancia, fila, salón) + 3 escaladas rápidas + remate + pregunta de comentario.
  2. **Short Storytime Completo (`95–120 s`, `~270–350 palabras`):** Micro-episodio con 4–5 escenas escaladas por días o momentos + clímax + doble remate cómico + pregunta de comentario.
- **Roblox Studio como "teatro" universal:** ~85 % de los Shorts son historias cotidianas, escolares, familiares, de crush inocente o premisas *high-concept* en primera persona actuadas con avatares R6; solo ~15 % transcurren directamente dentro de partidas de Roblox.
- **Aislamiento estricto por Short:** cada Short nuevo vive en su propia carpeta:
  `shorts/shXX_<slug>/` (por ejemplo `shorts/sh01_maestra_proyector/`) con `script_shXX.json`, `audio/`, `qa/`, `render_shXX.py` y `shXX_<slug>.mp4`, importando el motor compartido desde `demo_1min_v2/` y el mezclador real desde `audio_library/studio_mixer.py`.

---

## 2. Las 5 Categorías Virales de Historias (Adaptadas al Elenco de `Kiro Blox`)

Todo guion de Short debe encajar en una de estas 5 fórmulas probadas:

| # | Categoría viral | Mecánica narrativa | Reparto sugerido (`Kiro Blox`) |
| :-: | :--- | :--- | :--- |
| 1 | **"Karens" / Adultos abusivos + Karma poético** | Kiro está herido o en desventaja → una adulta egoísta exige quitarle su lugar/objeto por una ridiculez → Kiro le sigue la corriente con malicia cómica → justicia poética exagerada. | **Kiro** (`Puck`), **Karen** (`Kore`), **Rocco** como paramédico/gerente/chofer (`Orus`). |
| 2 | **Crush escolar / Tradiciones curiosas / Romance inocente** | Regla curiosa (curita con nombre, botón, borrador) o proximidad incómoda (dormirse en su hombro 4 horas) → Kiro protege el secreto o se queda tieso → giro tierno/cómico al final. | **Kiro**, **Mía/Sora** (`Kore`) o **Nube** (`Leda`), **Beto** (`Fenrir`). |
| 3 | **El Bully ("el que me molesta") + Secreto o Empatía** | Humillación pública recurrente frente a todo el salón o la crush → ironía dramática conocida solo por la audiencia (su papá es chofer/alumno de Kiro, o Kiro lo cuida) → revelación o pacto empático que desarma al bully. | **Kiro**, **Dante** o **Vex** como bully (`Charon`/`Orus`), **Rocco** como papá/director, **Mía**. |
| 4 | **Caos escolar, familia mexicana y Roblox IRL** | Situación escolar silenciosa que escala al absurdo (ej. proyector conectado mientras la maestra juega un obby y muere 23 veces) → involucra a todo el salón/director → **giro familiar sorpresa** (era mamá jugando en la cuenta de la hermanita). | **Kiro**, **Maestra/Mamá** (`Kore`), **Hermanita** (`Leda`), **Rocco** como director, **Beto**. |
| 5 | **Superpoder con "maldición" o Parodia *High-Concept*** | Premisa fantástica en primera persona con desventaja cómica diaria (visión de rayos X que no se apaga, parar el tiempo, cada mentira se cumple, volar con 10 extintores y romper el cielo pintado estilo *El Show de Kiro*). | **Kiro**, **Beto**, **Nube**, **Dante**, **Rocco**. |

---

## 3. Estructura Exacta del Guion y Estilo de Escritura (`es-419` Mexicano)

1. **`0:00 – 0:03` — Gancho literal inmediato (cero saludos, cero relleno):**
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

### A. Especificaciones de Render y Cámara
- **Formato de video:** `1080×1920` vertical (`9:16`), **`30 fps` exactos**, `h264_amf` (`CQP 18`, `yuv420p`, `High`, `+faststart`, `AAC 256 kbps 48 kHz`), masterizado con `audio_library/studio_mixer.py` a **`-14.5 LUFS`** (`True Peak <= -1.5 dBFS` en WAV / `<= -1.2 dBFS` en MP4).
- **Cámara vertical dinámica:** abrir `0:00` y los golpes cómicos con *zoom* / **motion blur radial**; priorizar **planos medios-cortos y primeros planos** (pecho a cabeza) con cortes plano/contraplano cada `2–4 s` para que las expresiones 2D llenen la pantalla.

### B. Props Literales y Ambientación Mexicana
- **Props gigantes que cuentan el chiste de un vistazo:**
  - Celular 3D en primer plano con UI minimalista súper legible (llamada entrante o burbujas de chat grandes).
  - Cuadernos abiertos en el piso mostrando dibujos infantiles hechos a mano (muñequitos de palitos + corazones).
  - Pizarrones/proyectores recreando pantallas de juego con chat, marcador (`MaestraPro 0 | Hermanita 99`) y texto gigante (`NOOB`).
  - Yesos de pierna o momificación completa con ranura para ojos enojados, ondas amarillas concéntricas saliendo de micrófonos y nubes blancas de pelea con onomatopeyas (`¡FUA!`, `CRACK!`).
- **Sabor cotidiano mexicano en sets limpios:** letreros en español nítidos (`ABARROTES`, `ESCUELA`, `ESCUELA 2 CUADRAS`, `DIRECCIÓN`, `COCINA`, `SALIDA`, carteles `A B C`), colores vivos y cero desorden visual.

### C. Zonas Seguras de Interfaz en YouTube Shorts (`1080×1920`)
- **Personajes y caras:** centrados en **`y = 220..1180 px`**, evitando colocar información crítica en el margen derecho inferior (`x > 900 px`, `y > 950 px`) donde YouTube superpone los íconos de Like, Comentarios y Compartir.
- **Subtítulos estilo Baam (1 palabra):** **1 sola palabra a la vez**, **minúsculas sin puntuación conservando tildes**, `Arial Black` 4× con contorno negro circular grueso + extrusión negra, blanco `#FFFFFF` y ~25 % palabras de impacto en rojo `#FF3B3B`, centrados en **`y ≈ 1280–1360 px` (`~67–71 %` de altura)** y **ocultos durante *Impact Frames***.
- **Botón CTA final `SUSCRÍBETE`:** rectángulo rojo redondeado con borde blanco y sombra en los últimos **`2.5–3 s`**, centrado en **`y ≈ 1460 px`** (debajo del subtítulo y arriba del título/canal de la UI de Shorts).

---

## 5. Flujo Obligatorio en 5 Fases por Short (`shorts/shXX_<slug>/`)

1. **Fase 1 — Guion declarativo (`script_shXX.json`):** historia, etiquetas TTS (`<laugh>`, `<sigh>`, `<short pause>`), palabras `highlights` en rojo, `direct_dialogue`, catálogo de `Asset ID`s usados (`catalogo-assets-roblox.md`), expresión 2D por corte y lista de props.
2. **Fase 2 — Audio real, auto-abastecimiento Anti-Slop y alineación:** voces `gemini-3.8-flash-tts` (`es-419` mexicano, 48 kHz PCM) → `voice_master.wav` → `faster-whisper` (`alignment.json`) → auditar el guion contra `audio_library/manifest.json` (auto-abasteciendo cualquier ambiente o SFX faltante en `CC0-1.0` o vía **Vertex AI Lyria** `audio_library/lyria_generator.py` / *Text-to-SFX* real, cero clichés quemados y cero síntesis NumPy) → mezcla con `audio_library/studio_mixer.py` (`-14.5 LUFS`, `True Peak <= -1.5 dBFS`, cero atribución obligatoria).
3. **Fase 3 — Capturas QA `1080×1920` (`qa/`):** exportar 10–14 fotogramas clave (gancho `0:00`, todas las expresiones de Kiro, mujeres y secundarios, props legibles, subtítulos blanco/rojo y cierre `SUSCRÍBETE`) e inspeccionarlos visualmente antes del render final.
4. **Fase 4 — Render GPU `1080×1920 @ 30 fps`:** usar `DemoV6Engine` / `AsyncFFmpegPBOPipe` con batching estático de sets y `--shadow-size 2048`.
5. **Fase 5 — Verificación obligatoria:** validar el MP4 con `ffprobe` (`1080×1920`, `30/1` fps, conteo de cuadros, H.264/AAC) y `ffmpeg -af ebur128=peak=true` (`~-14.5 LUFS`, `TP <= -1.2 dBFS`).
