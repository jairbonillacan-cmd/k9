---
trigger: model_decision
description: "Regla estándar de audio y síntesis de voces para todos los próximos videos y episodios del proyecto: Google Cloud gemini-3.8-flash-tts (Vertex AI v1beta1 en cs-project-mooqtiqs con ADC de gcloud, fallback automático a gemini-2.5-pro-tts), PCM sin compresión a 48 kHz, es-419 mexicano juvenil consistente, etiquetas expresivas (<laugh>, <sigh>, <short pause>), reparto fijo y mezcla editorial EBU R128. Aplicar siempre al producir audio de nuevos episodios."
---

# Regla de Síntesis de Voces y Audio Editorial (`gemini-3.8-flash-tts`)

Aplica esta configuración estándar a **todos los próximos videos y episodios nuevos** de este workspace. **No regrabes ni sobrescribas** los audios ya finalizados de `piloto_1min/` ni de `historia_15min/` (Episodio 1) salvo que el usuario lo pida explícitamente.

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

## 4. Reparto Base Consistente del Proyecto

Mantén siempre la misma voz y *prompt* base para personajes recurrentes (y define un perfil fijo documentado si se agregan personajes nuevos):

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
2. **Armado de `voice_master.wav` limpio para *lip-sync*:**
   - Ensambla los bloques a `48 kHz` con pausas editoriales naturales, *crossfades* suaves y tono de sala cálido sutil (`~-54 dBFS`, nunca silencio digital cortado en seco).
   - Recuerda la regla de animación del canal: en narración voz en off (`direct_dialogue=False`), Kiro **no** mueve la boca; el *lip-sync* basado en `voice_master.wav` se activa **solo** en diálogos directos (`direct_dialogue=True`) y cierres directos a cámara.
3. **Alineación palabra por palabra (`faster-whisper`):**
   - Alinea bloque por bloque usando el texto exacto del guion como `initial_prompt` para evitar deriva temporal en videos de 15–30 minutos y corregir automáticamente nombres propios (`Kiro`, `Nube`, `Beto`, `Mía`, `Dante`, `Vex`, `Rocco`, etc.).
4. **Mezcla dinámica con librería real (`audio_library/` + `audio_library/studio_mixer.py`) y masterización EBU R128:**
   - **OBLIGATORIO usar audio real:** Todos los próximos episodios deben usar exclusivamente las pistas instrumentales reales de **`audio_library/bgm/`** (6 categorías: `hook_tension/`, `comedy_quirky/`, `cafe_cozy/`, `sad_fail/`, `epic_battle/`, `victory_outro/`) y los efectos reales `CC0-1.0` de **`audio_library/sfx/`** (`transitions_ui/`, `comedy_reactions/`, `combat_anime/`, `foley_crowd/`) a través de **`audio_library/studio_mixer.py`**.
   - **Prohibido estrictamente:** Nunca sintetizar BGM o SFX con osciladores/ruido en Python (`numpy`/`scipy`) ni usar OST de videojuegos/anime con copyright o pistas registradas en Content ID.
   - **Monetización segura y créditos:** Todas las pistas `cc0_*` y el 100 % de `sfx/*` son `CC0-1.0` (cero atribución). Las pistas `km_*` (`CC-BY-4.0`, Kevin MacLeod en Incompetech) requieren pegar el bloque generado automáticamente por `studio_mixer.py` (o desde `audio_library/CREDITOS_DESCRIPCION_YOUTUBE.txt`) en la descripción de YouTube; si se prefiere un video sin atribución, pasar `license_mode="cc0_only"`.
   - **Procesamiento de mezcla:** `studio_mixer.py` aplica *crossfades* musicales de potencia constante entre actos, cortes de música en seco (`0.0` exacto en el bus BGM + *record scratch* real en remates cómicos), hueco dinámico de EQ vocal en **`250 Hz – 3.8 kHz`**, *sidechain ducking* adelantado guiado por `voice_master.wav`, y masterización en doble pasada lineal EBU R128 a **`-14.5 LUFS`** (`True Peak <= -1.5 dBFS` en WAV, `<= -1.2 dBFS` en MP4 AAC) verificada con `ffmpeg -af ebur128=peak=true`.
