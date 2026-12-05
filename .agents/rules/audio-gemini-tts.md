---
trigger: always_on
description: "Regla indispensable permanente (always_on) de audio y síntesis de voces para todos los videos, Shorts y episodios del canal Kiro Blox: Google Cloud gemini-3.8-flash-tts (Vertex AI v1beta1 en cs-project-mooqtiqs con ADC de gcloud, fallback automático a gemini-2.5-pro-tts), PCM sin compresión a 48 kHz, es-419 mexicano juvenil consistente, etiquetas expresivas (<laugh>, <sigh>, <short pause>), voz fija por personaje (solo Kiro/Puck indispensable), sonido gancho 0:00 (shorts_scroll_hook) y mezcla editorial EBU R128."
---

# Regla de Síntesis de Voces y Audio Editorial (`gemini-3.8-flash-tts`)

**Regla Indispensable Permanente (`always_on`) del proyecto `Kiro Blox`.** Aplica de forma obligatoria a **todos los próximos YouTube Shorts (`9:16`) y episodios largos (`16:9`)** de este workspace. **No regrabes ni sobrescribas** los audios ya finalizados de `piloto_1min/` ni de `historia_15min/` (Episodio 1) salvo que el usuario lo pida explícitamente.

---

## 1. Modelo Principal, Autenticación y Fallback Automático

- **Proyecto de facturación / créditos:** `cs-project-mooqtiqs` (usando credenciales ADC locales de `gcloud` con encabezado `x-goog-user-project: cs-project-mooqtiqs` / `quota_project_id="cs-project-mooqtiqs"`).
- **Modelo principal:** **`gemini-3.8-flash-tts`**
  - **Endpoint verificado en esta máquina (sin dependencias extra):** Vertex AI REST `v1beta1` en ubicación `global`:
    `https://aiplatform.googleapis.com/v1beta1/projects/cs-project-mooqtiqs/locations/global/publishers/google/models/gemini-3.8-flash-tts:generateContent`
    autenticado vía `google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])` (o usando el SDK `google-genai` con `vertexai=True`, `project="cs-project-mooqtiqs"`, `location="global"`, `http_options=types.HttpOptions(api_version="v1beta1")`).
  - *Nota técnica verificada:* El endpoint clásico `google.cloud.texttospeech_v1beta1` devuelve `400 The model 'gemini-3.8-flash-tts' is not supported`; por eso `gemini-3.8-flash-tts` debe llamarse siempre por **Vertex AI `v1beta1`** (`global`).
- **Prueba obligatoria de conectividad (1 línea, ~3 s):** Antes de sintetizar un episodio completo, sintetiza 1 sola línea de prueba (~3 s) contra `gemini-3.8-flash-tts` y verifica que el WAV generado sea válido y no presente errores de cuota/región.
- **Fallback automático:** Solo si el endpoint de `gemini-3.8-flash-tts` devuelve error de cuota, disponibilidad o región tras reintentos, recurre automáticamente a **`gemini-2.5-pro-tts`** vía `google.cloud.texttospeech.TextToSpeechClient(client_options=ClientOptions(quota_project_id="cs-project-mooqtiqs"))` (eliminando etiquetas inline `<...>` que `2.5` pudiera leer en voz alta si aplica).

### Estructura verificada de petición (`gemini-3.8-flash-tts` en Vertex AI `v1beta1`)
```python
payload = {
    "contents": [
        {
            "role": "user",
            "parts": [
                {
                    # Texto 100% literal (verbatim) + etiquetas inline en inglés entre <...>
                    "text": "¡No puede ser! <short pause> ¿En serio caíste en eso? <laugh>",
                    # Dirección actoral fija del personaje + intención emocional del bloque
                    "speechMetadata": {
                        "style": base_character_prompt + " " + block_mood_prompt,
                    },
                }
            ],
        }
    ],
    "generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {
            "languageCode": "es-419",
            "voiceConfig": {
                "prebuiltVoiceConfig": {
                    "voiceName": voice_name,  # Puck, Kore, Fenrir, Leda, Charon, Orus
                }
            },
        },
    },
}
```

---

## 2. Calidad, Formato y Consistencia de Acento (`es-419`)

- **Salida sin compresión (cero doble compresión MP3):**
  - `gemini-3.8-flash-tts` entrega `audio/wav` PCM 16-bit mono sin compresión (verificado a `24,000 Hz`).
  - Al cargar o guardar cada bloque para el máster de video, remuestrea sin pérdida mediante sobremuestreo entero limpio (`scipy.signal.resample_poly(sig, 2, 1)`) a **`LINEAR16` / PCM 48,000 Hz** (si el fallback `gemini-2.5-pro-tts` está activo, solicita directamente `AudioEncoding.LINEAR16`, `sample_rate_hertz=48000`).
- **Idioma y consistencia regional:** `languageCode="es-419"` con instrucción fija obligatoria al inicio de cada `speechMetadata.style` para evitar deriva de acento en episodios largos de 15 a 30 minutos:
  > `"Español de México (acento mexicano juvenil natural y consistente en todo el episodio). ..."`

---

## 3. Actuación y Etiquetas Vocales Expresivas

- **Regla de texto verbatim:** Nunca escribas acotaciones narrativas tipo *"Kiro dice riendo:"* dentro del campo `text`, porque el modelo las leerá en voz alta. Toda dirección de estilo/tono/acento va en `speechMetadata.style` (`prompt` base constante del personaje + intención emocional concreta de ese bloque).
- **Etiquetas vocales inline de `gemini-3.8-flash-tts`:** Úsalas con intención editorial en momentos cómicos, tensos o emocionales (siempre en minúsculas, en inglés y entre corchetes angulares):
  - `<laugh>` — risas naturales o burlas sutiles
  - `<sigh>` — resignación, cansancio, vulnerabilidad o alivio
  - `<short pause>` — remate cómico, revelación o cambio de ritmo
  - *(Opcionales según guion: `<long pause>`, `<cough>`, `<breath>`)*

---

## 4. Voces Fijas por Personaje (Recurrentes y Nuevos)

**Solo Kiro (`Puck`) es indispensable en cada video.** El resto del elenco es opcional y puede sustituirse por personajes nuevos según la historia (política completa en `motor-roblox-studio.md` → *Política de Elenco*). Reglas de voz:
- Un personaje recurrente conserva **siempre** su `voiceName` y *prompt* base de la tabla.
- Un personaje nuevo declara en el `cast` del guion su `voiceName` (`Kore`, `Fenrir`, `Leda`, `Charon`, `Orus` u otra voz `gemini-3.8-flash-tts` disponible) + *prompt* base, fijos durante todo el video. Puede reutilizar la voz de un recurrente que **no** aparezca en ese video, pero nunca la de otro personaje de la misma escena (ni `Puck`, reservada a Kiro).
- Si el personaje nuevo se vuelve recurrente, se agrega a esta tabla.

Voces de los personajes recurrentes:

| Personaje | Voz (`voiceName`) | Dirección base constante (`es-419` mexicano juvenil) |
| :--- | :--- | :--- |
| **Kiro** (narrador / protagonista) | `Puck` | Youtuber juvenil mexicano carismático contando historias de Roblox con ritmo ágil, natural y pícaro (nada robótico). |
| **Mía / Sora** | `Kore` | Voz femenina joven mexicana limpia, inteligente y serena (fría/autoritaria o vulnerable según la escena). |
| **Beto / Tomi** | `Fenrir` | Voz masculina joven mexicana expresiva y de gran corazón; relajada en comedia, intensa/dramática en pánico o acción. |
| **Nube** | `Leda` | Voz femenina joven mexicana chispeante, acelerada, energética y divertida. |
| **Dante** | `Charon` | Voz masculina mexicana confiada, grave, presumida y arrogante de capitán Rango S. |
| **Vex / Maestro Rocco** | `Orus` | **Vex:** tono astuto, burlón y ligero de rival tramposo. **Rocco:** tono veterano, cálido, potente y carismático de presentador/maestro. |

---

## 5. Flujo Editorial Obligatorio (De Guion a Máster)

1. **Síntesis cacheada y reanudable por bloque:**
   - Guarda cada bloque individualmente (`audio/B001.wav`, `B002.wav`, …) para reanudar sin perder progreso ni regrabar bloques ya válidos (soportar `--lines Bxxx --force` para retomas puntuales).
   - Controla el ritmo de llamadas y aplica *retry* con backoff exponencial ante `429` (cuota) o `504`/`500` (timeouts transitorios), con `timeout` explícito por petición (`30–55 s`).
   - Audita una muestra representativa de bloques de todas las voces antes de pasar a mezcla/render para detectar palabras omitidas o errores de pronunciación.
2. **Armado de `voice_master.wav` limpio para *lip-sync* y ritmo V8.5 en Shorts:**
   - Ensambla los bloques a `48 kHz` con *crossfades* suaves y tono de sala cálido sutil (`~-54 dBFS`, nunca silencio digital cortado en seco).
   - **Ritmo obligatorio en YouTube Shorts (`185–225 WPM`, `< 6 %` silencio `>0.15 s`):** usar dirección vocal ágil sin pausas melodramáticas, aplicar `trim_silence(..., thr=0.012, pad_ms=14.0, max_internal_pause=0.09)` + `apply_editorial_tempo` (`1.12×–1.20×`), **prohibir `<short pause>` en `B001` (`0:00–0:03`)** y reducir las pausas entre bloques a **`0.02–0.06 s`** (reservando `0.22–0.30 s` únicamente para 1–2 golpes de *ComedyStop* o congelamiento dramático).
   - Recuerda la regla de animación del canal: en narración voz en off (`direct_dialogue=False`), Kiro **no** mueve la boca; el *lip-sync* basado en `voice_master.wav` se activa **solo** en diálogos directos (`direct_dialogue=True`) y cierres directos a cámara.
3. **Alineación palabra por palabra (`faster-whisper`):**
   - Alinea bloque por bloque usando el texto exacto del guion como `initial_prompt` para evitar deriva temporal en videos de 15–30 minutos y corregir automáticamente nombres propios (`Kiro`, `Nube`, `Beto`, `Mía`, `Dante`, `Vex`, `Rocco`, etc.).
4. **Mezcla con camas atmosféricas Anti-Slop (`audio_library/` + `studio_mixer.py` + `lyria_generator.py`) y masterización EBU R128:**
   - **Criterio musical permanente del canal `Kiro Blox` (camas atmosféricas, cero clichés):** Toda música de fondo debe funcionar como **cama atmosférica cinematográfica (*mood bed*)** cálida y menos mainstream que acompañe por debajo de la narración sin robar protagonismo, organizada en las 6 categorías activas de **`audio_library/bgm/`**:
     - `ambient_tension/` (*dark ambient pulse*, sub-bajo cálido, pads minimalistas),
     - `ambient_intrigue/` (intriga *indie*, Rhodes/marimba suave con textura moderna),
     - `ambient_lofi_cozy/` (*dusty lo-fi* / *chillhop* nocturno dejando limpio `300 Hz – 3.8 kHz`),
     - `ambient_melancholy/` (piano íntimo minimalista con *reverb* largo y pads suaves),
     - `climax_hybrid/` (electrónica oscura / *breakbeat* cinemático con peso en sub-graves),
     - `outro_chill_groove/` (*future-chill* / *lo-fi groove* fresco con identidad propia del canal).
   - **Prohibición estricta Anti-Slop:** Queda **100 % prohibido**:
     1. Generar música, pitidos o efectos caseros con osciladores/ruido en Python (`numpy`/`scipy`).
     2. Usar pistas clichés quemadas de comedia infantil, ukelele corporativo o sintetizadores MIDI chillones (p. ej. *Monkeys Spinning Monkeys*, *Sneaky Snitch*, *Scheming Weasel*, *Carefree*, *Jazz Brunch*, bloqueadas explícitamente en `BANNED_CLICHE_BGM_IDS`).
     3. Usar OST con copyright o pistas registradas en Content ID.
   - **Regla obligatoria de Auto-Abastecimiento Anti-Slop antes de mezclar cualquier episodio nuevo:**
     1. **Revisión previa del guion contra `audio_library/manifest.json`:** Antes de mezclar, verificar si cada ambiente musical y cada efecto de sonido pedido por el guion existe en `audio_library/` (usando `audit_and_provision_script_audio()`). Si falta alguno, **buscarlo y descargarlo rápidamente** desde fuentes **`CC0-1.0` / Dominio Público** verificadas (con tope `< 4.5 MB` en SFX y filtro de duración en Freesound), normalizarlo a WAV `48 kHz` 16-bit estéreo y registrarlo permanentemente en `audio_library/` + `manifest.json`.
     2. **Fallback obligatorio de generación IA de alta fidelidad (Cero Slop) si no se encuentra un `CC0` con la calidad exacta:**
        - **Para Música / Ambientes / Stingers:** Generarlo a medida **100 % instrumental (sin voces)** con **Vertex AI Lyria** en **`cs-project-mooqtiqs`** vía `audio_library/lyria_generator.py` (`lyria-002` en `us-central1` `:predict` con `negative_prompt` y WAV 48 kHz sin pérdida, o `lyria-3-pro-preview` / `lyria-3-clip-preview` en `global` `v1beta1:generateContent` con `responseModalities: ["TEXT", "AUDIO"]`), convertir a WAV `48 kHz` estéreo y registrarlo en `manifest.json`.
        - **Para Efectos de Sonido (SFX):** Generarlo con un modelo *Text-to-SFX* real de alta fidelidad (`TangoFlux` / `Stable Audio Open` en GPU local o Cloud Run GPU en `cs-project-mooqtiqs`) o mediante *sound design* multicapa combinando grabaciones foley reales de `audio_library/sfx/` (nunca ondas puras).
   - **Sonido Gancho Firma Obligatorio en `0:00` para TODOS los YouTube Shorts (`shorts_scroll_hook`):**
     - Todo YouTube Short vertical (`9:16`, bajo `shorts/shXX_<slug>/`) **debe abrir siempre en el segundo exacto `0.00 s`** con el activo oficial fijo **`shorts_scroll_hook`** (`audio_library/sfx/transitions_ui/shorts_scroll_hook.wav`, WAV `48 kHz` 16-bit estéreo `100 % CC0-1.0`, cero síntesis NumPy), registrado en `audio_library/manifest.json` y en `SFX_ALIAS_LAYERS` de `audio_library/studio_mixer.py`.
     - **Separación espectral en 3 bandas (`0.34 s`):** (a) transiente táctil + destello brillante `> 4.1 kHz` en `0.000 s` para cortar el *scroll* en bocinas de celular, (b) *whip-whoosh* rápido en `~0.018 s` con recorte de medios acompañando el *zoom-in* inicial y (c) *sub-punch* mono limpio estrictamente `< 140 Hz`, manteniendo libre la banda vocal **`250 Hz – 3.8 kHz`** cuando entra la primera palabra hablada de Kiro en `t ≈ 0.12 s`.
     - **Automatización obligatoria en el mezclador:** `mix_episode_real_audio(..., include_shorts_hook=True)` (además auto-activado cuando detecta rutas bajo `/shorts/`) ejecuta `ensure_shorts_scroll_hook()`, inyecta `SFXEvent(0.00, "shorts_scroll_hook", ...)` con *ducking* inicial de BGM y bloquea *whooshes* de apertura duplicados en `0.00–0.22 s`, manteniendo **`-14.5 LUFS`** y **`True Peak <= -1.5 dBFS`**.
   - **Monetización 100 % limpia y procesamiento de mezcla:** El catálogo activo (`Original-Lyria-VertexAI` + `CC0-1.0`) requiere **cero atribución obligatoria** y es **100 % libre de Content ID**. `studio_mixer.py` aplica *crossfades* musicales de potencia constante, cortes cómicos en seco (`0.0` exacto en el bus BGM + *record scratch* real), hueco dinámico de EQ vocal en **`250 Hz – 3.8 kHz`**, *sidechain ducking* adelantado y masterización doble pasada lineal EBU R128 a **`-14.5 LUFS`** (`True Peak <= -1.5 dBFS` tanto en el WAV como en el MP4 AAC final; tolerancia de sonoridad `-14.5 ± 0.5 LUFS`) verificada con `ffmpeg -af ebur128=peak=true`.
