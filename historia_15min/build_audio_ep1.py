"""
EP1 (15-Minute Original Roblox Storytime) Audio Pipeline:
  1. Google Cloud Gemini-TTS (`gemini-2.5-pro-tts`, `es-419` Mexican Spanish, LINEAR16 48kHz lossless WAV)
     for 6 distinct characters (Kiro=Puck, Nube=Leda, Beto=Fenrir, Mia=Kore, Dante=Charon, Vex/Rocco=Orus),
     with rate-limit-safe pacing (no 429 storms!), resumable per-block caching & retry backoff.
  2. Pitch-preserving agile editorial pacing (`atempo`) tuned automatically to hit ~15:00 cleanly,
     natural silence tightening with cosine crossfades & subtle warm room tone (-54 dBFS).
  3. Word-level alignment via `faster-whisper` (small, int8) + automatic proper-noun & ASR slip repair.
  4. 6-Cue Dynamic Multi-Instrument Stereo Soundtrack (Hook, Guild, Comedy/Cafe, Lava Race,
     Starlit Pier Emotional Piano, Ice Vault Tension, Final Shonen Battle, Epic Victory & Happy Outro)
     with intentional dramatic/comedic music stops!
  5. 100+ Layered Pro SFX synced dynamically to every block's SFX cues & exact word timestamps.
  6. Smooth voice-envelope sidechain ducking + 2-pass EBU R128 mastering (-14.5 LUFS, TP <= -1.5 dBFS).

Usage:
  python -u historia_15min/build_audio_ep1.py --synth-only           # Synthesize missing WAVs
  python -u historia_15min/build_audio_ep1.py --lines B001,B005 --synth-only
  python -u historia_15min/build_audio_ep1.py --mix-only             # Align + BGM + SFX + EBU R128 master
"""
import argparse
import io
import json
import math
import os
import re
import shutil
import subprocess
import time
import wave
import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt
from google.api_core.client_options import ClientOptions
from google.cloud import texttospeech as tts

ROOT = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(ROOT, "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)
SR = 48000

GEMINI_TTS_MODEL = "gemini-2.5-pro-tts"
GEMINI_TTS_LANG = "es-419"
QUOTA_PROJECT = "cs-project-mooqtiqs"

WINGET_FFMPEG = (
    r"C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe"
)
FFMPEG_BIN = shutil.which("ffmpeg") or WINGET_FFMPEG


def read_wav_mono(path):
    with wave.open(path, "rb") as w:
        sr_in = w.getframerate()
        nch = w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if nch > 1:
        raw = raw.reshape(-1, nch).mean(axis=1)
    if sr_in != SR:
        g = math.gcd(SR, sr_in)
        raw = resample_poly(raw, SR // g, sr_in // g).astype(np.float32)
    return raw


def write_wav_stereo(path, stereo_f32):
    clipped = np.clip(stereo_f32, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def write_wav_mono(path, mono_f32):
    clipped = np.clip(mono_f32, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def apply_editorial_tempo(sig, tempo, sr=SR):
    if abs(tempo - 1.0) < 0.005:
        return sig
    pcm_in = (np.clip(sig, -0.999, 0.999) * 32767.0).astype(np.int16).tobytes()
    proc = subprocess.run(
        [
            FFMPEG_BIN, "-v", "error",
            "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
            "-af", f"atempo={tempo:.4f}",
            "-f", "s16le", "-ar", str(sr), "-ac", "1", "pipe:1",
        ],
        input=pcm_in,
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def trim_and_tighten(sig, sr=SR, lead_pad=0.024, trail_pad=0.038, max_internal_sil=0.18):
    win = int(0.012 * sr)
    rms = np.sqrt(np.convolve(sig**2, np.ones(win) / win, mode="same") + 1e-12)
    thresh = max(0.010, float(np.percentile(rms, 95)) * 0.042)
    active = rms > thresh
    idx = np.where(active)[0]
    if len(idx) == 0:
        return sig
    start = max(0, idx[0] - int(lead_pad * sr))
    end = min(len(sig), idx[-1] + int(trail_pad * sr))
    sig = sig[start:end].copy()
    active = active[start:end]

    out_chunks = []
    i = 0
    n = len(sig)
    max_s = int(max_internal_sil * sr)
    fade = int(0.014 * sr)
    while i < n:
        if active[i]:
            j = i
            while j < n and active[j]:
                j += 1
            out_chunks.append(sig[i:j])
            i = j
        else:
            j = i
            while j < n and not active[j]:
                j += 1
            seg = sig[i:j]
            if len(seg) > max_s and i > 0 and j < n:
                keep_a = seg[: max_s // 2]
                keep_b = seg[-max_s // 2 :]
                fl = min(fade, len(keep_a), len(keep_b))
                if fl > 4:
                    t = np.linspace(0, np.pi, fl, dtype=np.float32)
                    w_out = 0.5 * (1.0 + np.cos(t))
                    w_in = 1.0 - w_out
                    mid = keep_a[-fl:] * w_out + keep_b[:fl] * w_in
                    seg = np.concatenate([keep_a[:-fl], mid, keep_b[fl:]])
                else:
                    seg = np.concatenate([keep_a, keep_b])
            out_chunks.append(seg)
            i = j

    res = np.concatenate(out_chunks)
    ef = min(int(0.009 * sr), len(res) // 4)
    if ef > 2:
        res[:ef] *= np.linspace(0.0, 1.0, ef, dtype=np.float32)
        res[-ef:] *= np.linspace(1.0, 0.0, ef, dtype=np.float32)

    line_rms = np.sqrt(np.mean(res**2) + 1e-12)
    res = res * (0.145 / line_rms)
    res = np.tanh(res * 1.12) / 1.12
    return res


def synth_all_blocks_gemini(blocks, force=False, only_ids=None):
    """Synthesize all episode blocks to lossless 48kHz LINEAR16 WAV with RPM-safe pacing."""
    client = tts.TextToSpeechClient(
        client_options=ClientOptions(quota_project_id=QUOTA_PROJECT)
    )
    t_last_call = 0.0
    min_interval = 4.35  # ~13.8 RPM stays smoothly under the 15 RPM quota!

    total_todo = sum(
        1 for b in blocks
        if (only_ids is None or b["id"] in only_ids)
        and (force or only_ids is not None or not os.path.exists(os.path.join(AUDIO_DIR, f"{b['id']}.wav")))
    )
    done_cnt = 0
    print(f"Gemini-TTS synthesis queue: {total_todo} blocks (min_interval={min_interval}s)", flush=True)

    for item in blocks:
        bid = item["id"]
        if only_ids is not None and bid not in only_ids:
            continue
        wav_path = os.path.join(AUDIO_DIR, f"{bid}.wav")
        if os.path.exists(wav_path) and not force and only_ids is None:
            continue

        # Respect RPM pacing cleanly
        dt_prev = time.time() - t_last_call
        if dt_prev < min_interval and t_last_call > 0:
            time.sleep(min_interval - dt_prev)

        last_err = None
        for attempt in range(1, 7):
            try:
                t_last_call = time.time()
                resp = client.synthesize_speech(
                    input=tts.SynthesisInput(
                        text=item["text"],
                        prompt=item["prompt"],
                    ),
                    voice=tts.VoiceSelectionParams(
                        language_code=GEMINI_TTS_LANG,
                        name=item["voice"],
                        model_name=GEMINI_TTS_MODEL,
                    ),
                    audio_config=tts.AudioConfig(
                        audio_encoding=tts.AudioEncoding.LINEAR16,
                        sample_rate_hertz=SR,
                        speaking_rate=1.12,
                    ),
                    timeout=55.0,
                )
                buf = io.BytesIO(resp.audio_content)
                with wave.open(buf, "rb") as w:
                    sr_in = w.getframerate()
                    nch = w.getnchannels()
                    raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                if nch > 1:
                    raw = raw.reshape(-1, nch).mean(axis=1)
                if sr_in != SR:
                    g = math.gcd(SR, sr_in)
                    raw = resample_poly(raw, SR // g, sr_in // g).astype(np.float32)
                write_wav_mono(wav_path, raw)
                done_cnt += 1
                print(
                    f"  [{done_cnt:2d}/{total_todo:2d}] {bid} ({item['speaker']:5s}/{item['voice']:6s}): "
                    f"{len(raw)/SR:5.2f}s | {item['text'][:62]}...",
                    flush=True,
                )
                last_err = None
                break
            except Exception as e:
                last_err = e
                is_429 = ("429" in str(e)) or ("RESOURCE_EXHAUSTED" in str(e))
                wait_s = 28.0 if is_429 else (4.0 * attempt)
                print(f"  [retry {attempt}/6] {bid}: {str(e)[:120]} -> sleep {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)
        if last_err is not None:
            raise RuntimeError(f"Failed synthesizing {bid}: {last_err}") from last_err


def generate_room_tone(n_samples, sr=SR):
    rng = np.random.default_rng(42)
    white = rng.standard_normal(n_samples).astype(np.float32)
    sos = butter(2, [90, 2200], btype="bandpass", fs=sr, output="sos")
    pink = sosfiltfilt(sos, white).astype(np.float32)
    pink /= (np.std(pink) + 1e-8)
    return pink * 0.0015


def build_voice_track(blocks, global_tempo_scale=1.0):
    """Assemble all 83 WAV blocks into 48kHz voice_master with agile ~15-min pacing & room tone."""
    segments = []
    line_timings = []
    t_cur = 0.16
    segments.append(np.zeros(int(t_cur * SR), dtype=np.float32))

    for item in blocks:
        wav_path = os.path.join(AUDIO_DIR, f"{item['id']}.wav")
        raw = read_wav_mono(wav_path)
        base_t = item.get("editorial_tempo")
        if base_t is None:
            base_t = 1.12 if item.get("direct_dialogue") else 1.17
        tempo = max(0.95, min(1.30, float(base_t) * global_tempo_scale))
        stretched = apply_editorial_tempo(raw, tempo, sr=SR)
        max_sil = 0.22 if item.get("bgm_cue") in ("pier_emotional", "cut_comedy") else 0.16
        sig = trim_and_tighten(stretched, lead_pad=0.022, trail_pad=0.036, max_internal_sil=max_sil)

        start_t = t_cur
        dur = len(sig) / SR
        end_t = start_t + dur
        line_timings.append({
            "id": item["id"],
            "act": item["act"],
            "scene": item["scene"],
            "speaker": item["speaker"],
            "direct_dialogue": bool(item.get("direct_dialogue", False)),
            "text": item["text"],
            "highlights": [h.lower() for h in item.get("highlights", [])],
            "bgm_cue": item["bgm_cue"],
            "sfx": item.get("sfx", []),
            "start": round(start_t, 4),
            "end": round(end_t, 4),
        })
        segments.append(sig)
        t_cur = end_t
        pause = float(item.get("pause_after", 0.15))
        segments.append(np.zeros(int(pause * SR), dtype=np.float32))
        t_cur += pause

    voice = np.concatenate(segments)
    sos_hp = butter(2, 80, btype="highpass", fs=SR, output="sos")
    voice = sosfiltfilt(sos_hp, voice).astype(np.float32)
    voice = voice + generate_room_tone(len(voice))
    return voice, line_timings


def align_words_faster_whisper(voice_mono_48k, line_timings):
    """Align every word across the 15-minute master track block-by-block for razor precision & zero drift!"""
    from faster_whisper import WhisperModel
    print("Loading faster-whisper (small, int8)...", flush=True)
    model = WhisperModel("small", device="cpu", compute_type="int8")

    # Proper noun repair dictionary
    proper_map = {
        "quiro": "Kiro", "kiros": "Kiro", "hiro": "Kiro", "giro": "Kiro", "ciro": "Kiro", "chiro": "Kiro", "kilo": "Kiro",
        "nuve": "Nube", "nubes": "nubes",
        "veto": "Beto", "betto": "Beto",
        "dantes": "Dante",
        "bex": "Vex", "vexs": "Vex", "becks": "Vex", "beks": "Vex", "veks": "Vex", "bexx": "Vex", "rex": "Vex",
        "roco": "Rocco", "roko": "Rocco", "rocko": "Rocco",
        "mia": "Mía",
    }
    num_map = {
        "500": "quinientos", "150": "ciento cincuenta", "420": "cuatrocientos veinte",
        "410": "cuatrocientos diez", "180": "ciento ochenta", "99": "noventa y nueve",
        "32": "treinta y dos", "15": "quince", "10": "diez", "8": "ocho", "5": "cinco",
        "3": "tres", "2": "dos", "1": "uno", "20": "veinte", "30": "treinta",
        "40": "cuarenta", "50": "cincuenta", "80": "ochenta", "90": "noventa", "100": "cien",
    }

    words = []
    # Transcribe each block window independently (using exact script text as initial_prompt!)
    # -> guarantees 100% accurate speaker assignment, zero time drift across 15 minutes, & ultra-clean proper nouns!
    for bi, lt in enumerate(line_timings):
        i0 = max(0, int((lt["start"] - 0.04) * SR))
        i1 = min(len(voice_mono_48k), int((lt["end"] + 0.05) * SR))
        seg_48k = voice_mono_48k[i0:i1]
        seg_16k = resample_poly(seg_48k, 1, 3).astype(np.float32)
        t_offset = i0 / float(SR)

        segs, _ = model.transcribe(
            seg_16k,
            language="es",
            word_timestamps=True,
            vad_filter=False,
            initial_prompt=lt["text"],
        )
        block_words = []
        for s in segs:
            if not s.words:
                continue
            for w in s.words:
                clean = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ0-9]", "", w.word.strip())
                if not clean:
                    continue
                low = clean.lower()
                if low in proper_map:
                    clean = proper_map[low]
                    low = clean.lower()
                elif low in num_map:
                    clean = num_map[low]
                    low = clean.split()[0]
                elif low in ("efe",) and "rango f" in lt["text"].lower():
                    clean = "F"
                    low = "f"
                elif low in ("ese",) and "rango s" in lt["text"].lower():
                    clean = "S"
                    low = "s"
                w_s = max(lt["start"], min(lt["end"] - 0.03, t_offset + float(w.start)))
                w_e = max(w_s + 0.03, min(lt["end"] + 0.02, t_offset + float(w.end)))
                disp = clean if low in ("s", "f", "a") and len(clean) == 1 else clean.lower()
                block_words.append({
                    "word": clean,
                    "display": disp,
                    "start": round(w_s, 3),
                    "end": round(w_e, 3),
                    "line_id": lt["id"],
                    "speaker": lt["speaker"],
                    "highlight": (low in lt["highlights"]),
                })
        words.extend(block_words)
        if (bi + 1) % 20 == 0 or bi == len(line_timings) - 1:
            print(f"  Aligned {bi + 1}/{len(line_timings)} blocks ({len(words)} words)...", flush=True)

    for i in range(len(words) - 1):
        if words[i]["end"] > words[i + 1]["start"]:
            words[i]["end"] = words[i + 1]["start"]
    return words


# ---------------------------------------------------------------------------
# 6-CUE MULTI-INSTRUMENT STEREO SOUNDTRACK FOR 15 MINUTES
# ---------------------------------------------------------------------------
def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_bgm_ep1(total_dur, line_timings):
    """
    Rich multi-instrument 15-minute stereo soundtrack with 7 distinct emotional modes
    and automatic dramatic/comedic music stops driven directly by each block's `bgm_cue`!
    """
    n = int(total_dur * SR)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    def cue_at(t):
        for lt in line_timings:
            if lt["start"] - 0.08 <= t <= lt["end"] + 0.14:
                return lt["bgm_cue"]
        return "guild"

    def mix_st(t0, sig, amp, pan):
        i0 = max(0, int(t0 * SR))
        i1 = min(n, i0 + len(sig))
        if i1 <= i0:
            return
        seg = sig[: i1 - i0] * amp
        L[i0:i1] += seg * math.cos((pan + 1.0) * math.pi / 4.0)
        R[i0:i1] += seg * math.sin((pan + 1.0) * math.pi / 4.0)

    def mk_rhodes(dur, notes, bright=1750):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        env = np.minimum(1.0, t / 0.015) * np.exp(-t * 1.35) * np.minimum(1.0, (dur - t) / 0.14)
        sig = np.zeros_like(t)
        for m in notes:
            f = midi_to_hz(m)
            sig += 0.65 * np.sin(2 * np.pi * f * t) + 0.22 * np.sin(4 * np.pi * f * t) * np.exp(-t * 5.0)
        sig /= max(len(notes), 1)
        sos = butter(2, bright, btype="lowpass", fs=SR, output="sos")
        return (sosfiltfilt(sos, sig) * np.clip(env, 0.0, 1.0)).astype(np.float32)

    def mk_piano_soft(dur, note):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.012) * np.exp(-t * 2.1) * np.minimum(1.0, (dur - t) / 0.12)
        sig = 0.72 * np.sin(2 * np.pi * f * t) + 0.20 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4.0) + 0.08 * np.sin(6 * np.pi * f * t) * np.exp(-t * 8.0)
        return (sig * np.clip(env, 0.0, 1.0)).astype(np.float32)

    def mk_bass(dur, note):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.008) * np.exp(-t * 3.0) * np.minimum(1.0, (dur - t) / 0.04)
        sig = 0.78 * np.sin(2 * np.pi * f * t) + 0.22 * np.sin(4 * np.pi * f * t) * np.exp(-t * 6.0)
        return (sig * np.clip(env, 0.0, 1.0)).astype(np.float32)

    def mk_marimba(dur, note):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.004) * np.exp(-t * 9.5)
        sig = 0.76 * np.sin(2 * np.pi * f * t) + 0.18 * np.sin(8 * np.pi * f * t) * np.exp(-t * 26.0)
        return (sig * env).astype(np.float32)

    def mk_strings(dur, notes, bright=2200):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        env = np.minimum(1.0, t / 0.045) * np.minimum(1.0, (dur - t) / 0.08)
        sig = np.zeros_like(t)
        for m in notes:
            f = midi_to_hz(m)
            for det, w in ((0.996, 0.34), (1.0, 0.42), (1.004, 0.34)):
                sig += w * (0.62 * np.sin(2 * np.pi * f * det * t) + 0.25 * np.sin(4 * np.pi * f * det * t))
        sig /= max(len(notes), 1)
        sos = butter(2, bright, btype="lowpass", fs=SR, output="sos")
        return (sosfiltfilt(sos, sig) * np.clip(env, 0.0, 1.0)).astype(np.float32)

    def mk_lead(dur, note):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.014) * np.exp(-t * 4.0) * np.minimum(1.0, (dur - t) / 0.06)
        sig = 0.65 * np.sin(2 * np.pi * f * t) + 0.24 * np.sin(4 * np.pi * f * t) * np.exp(-t * 5.0)
        return (sig * np.clip(env, 0.0, 1.0)).astype(np.float32)

    # Pre-synthesize crisp drum one-shots ONCE (makes 15-min generation lightning fast: ~2s total!)
    t_k = np.arange(int(0.18 * SR), dtype=np.float32) / SR
    KICK = (np.sin(2 * np.pi * np.cumsum(46.0 + 112.0 * np.exp(-t_k * 42.0)) / SR) * np.minimum(1.0, t_k / 0.0025) * np.exp(-t_k * 17.0)).astype(np.float32)
    t_s = np.arange(int(0.13 * SR), dtype=np.float32) / SR
    rng_d = np.random.default_rng(77)
    SNARE = (sosfiltfilt(butter(2, [1100, 6000], btype="bandpass", fs=SR, output="sos"), rng_d.standard_normal(len(t_s)).astype(np.float32)) * np.exp(-t_s * 28.0) + np.sin(2 * np.pi * 195 * t_s) * np.exp(-t_s * 36.0) * 0.45).astype(np.float32)
    t_h = np.arange(int(0.045 * SR), dtype=np.float32) / SR
    HAT = (sosfiltfilt(butter(2, 7200, btype="highpass", fs=SR, output="sos"), rng_d.standard_normal(len(t_h)).astype(np.float32)) * np.exp(-t_h * 82.0)).astype(np.float32)

    # Cache chord/note synths by key so 2,000 beats synthesize in < 3 seconds!
    cache = {}
    def cached(key, fn):
        if key not in cache:
            cache[key] = fn()
        return cache[key]

    progs = {
        "hook":           ([[50,57,60,65],[46,53,57,62],[48,55,60,64],[45,52,57,61]], [74,72,69,72,74,77,76,72,74,72,69,65,69,72,76,74]),
        "guild":          ([[53,57,60,64],[48,55,60,64],[50,57,60,65],[46,53,57,62]], [77,79,81,77,72,74,76,72,74,77,81,79,77,74,72,76]),
        "night_chill":    ([[50,53,57,60],[46,50,53,57],[48,52,55,58],[45,48,52,55]], [69,72,74,72,69,65,69,72,67,70,72,70,69,67,65,69]),
        "comedy_walk":    ([[53,57,60,64],[48,55,60,64],[50,57,60,65],[46,53,57,62]], [77,81,79,77,72,76,79,76,74,77,81,77,74,72,74,76]),
        "cafe_groovy":    ([[53,57,60,64],[55,59,62,65],[57,60,64,67],[50,53,57,60]], [77,76,74,72,79,77,76,74,81,79,77,76,74,72,74,77]),
        "lava_race":      ([[50,57,62,65],[46,53,58,62],[43,50,55,58],[45,52,57,61]], [74,74,77,76,74,72,69,72,70,74,77,79,81,79,77,76]),
        "pier_emotional": ([[53,60,65,69],[50,57,62,65],[46,53,58,62],[48,55,60,64]], [69,72,77,76,74,72,69,72,70,74,77,74,72,76,79,76]),
        "ice_tension":    ([[48,55,60,63],[44,51,56,60],[46,53,58,62],[43,50,55,59]], [72,75,79,75,72,70,68,70,70,74,77,74,72,71,72,75]),
        "battle_high":    ([[50,57,62,65],[46,53,58,62],[48,55,60,64],[45,52,57,61]], [74,77,81,79,77,74,72,74,76,79,81,84,81,79,77,76]),
        "final_battle":   ([[50,57,62,65],[46,53,58,62],[43,50,55,58],[45,52,57,61]], [74,76,77,81,79,77,76,74,70,74,77,79,81,82,81,79]),
        "final_tension":  ([[50,57,62,65],[46,53,58,62],[43,50,55,58],[45,52,57,61]], [62,65,69,65,62,65,69,65,67,70,74,70,69,73,76,73]),
        "final_heroic":   ([[53,60,65,69],[55,62,67,71],[57,64,69,72],[60,67,72,76]], [77,81,84,86,84,81,79,81,84,86,88,86,84,81,84,88]),
        "victory_mini":   ([[53,60,65,69],[55,62,67,71],[57,64,69,72],[60,67,72,76]], [77,81,84,81,79,83,86,83,81,84,88,84,86,84,81,84]),
        "victory_epic":   ([[53,60,65,69],[55,62,67,71],[57,64,69,72],[60,67,72,76]], [81,84,88,86,84,83,86,88,84,86,88,91,88,86,84,88]),
        "outro_happy":    ([[53,57,60,64],[55,59,62,67],[57,60,64,69],[48,55,60,64]], [77,81,84,81,79,83,86,83,81,84,88,84,79,76,79,84]),
    }

    beat = 0.44
    t = 0.0
    step = 0
    while t < total_dur - 0.15:
        cue = cue_at(t)
        bar = step // 4
        sub = step % 4

        if cue == "cut_comedy":
            # Dead silence for maximum comedy punchline / Vine boom!
            t += beat
            step += 1
            continue
        if cue == "cut_cold":
            if sub == 0:
                pad = cached(("cold",), lambda: mk_strings(beat * 3.8, [62, 69, 74], 1300))
                mix_st(t, pad, 0.055, 0.0)
            t += beat
            step += 1
            continue

        chords, mel = progs.get(cue, progs["guild"])
        chord = chords[bar % 4]
        mn = mel[step % len(mel)]

        if cue == "pier_emotional":
            # Gentle heartfelt starlit electric piano + warm soft bass (NO harsh drums!)
            if sub == 0:
                mix_st(t, cached(("rh_p", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.9, c, 1300)), 0.075, -0.15)
                mix_st(t, cached(("bs_p", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 2.5, n0)), 0.085, 0.0)
            if sub in (0, 2, 3):
                mix_st(t, cached(("pn", mn), lambda m=mn: mk_piano_soft(beat * 1.4, m)), 0.068, 0.22 if sub % 2 == 0 else -0.22)
        elif cue in ("comedy_walk", "cafe_groovy", "night_chill", "guild", "outro_happy"):
            if sub == 0:
                mix_st(t, cached(("rh", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.8, c, 1750)), 0.080, -0.16)
            if sub in (0, 2):
                mix_st(t, cached(("bs", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.1, n0)), 0.125, 0.0)
                mix_st(t, KICK, 0.11 if cue == "night_chill" else 0.135, 0.0)
            if sub in (1, 3) and cue != "night_chill":
                mix_st(t, SNARE, 0.058, 0.12)
            mix_st(t, cached(("mr", mn), lambda m=mn: mk_marimba(0.30, m)), 0.085, -0.26 if sub % 2 == 0 else 0.26)
            if sub in (0, 2):
                mix_st(t + beat * 0.5, cached(("mr2", chord[2] + 12), lambda m=chord[2] + 12: mk_marimba(0.22, m)), 0.052, 0.24)
            mix_st(t + beat * 0.5, HAT, 0.024, 0.20)
        elif cue in ("lava_race", "ice_tension", "battle_high", "final_battle", "final_tension"):
            # Driving high-stakes anime battle strings + bass + tight percussion!
            if sub == 0:
                mix_st(t, cached(("st", tuple(chord)), lambda c=chord: mk_strings(beat * 3.9, c, 2100)), 0.090, -0.12)
            mix_st(t, cached(("st8", (chord[0] + 12, chord[2] + 12)), lambda c=chord: mk_strings(beat * 0.42, [c[0] + 12, c[2] + 12], 2200)), 0.062, -0.32)
            mix_st(t + beat * 0.5, cached(("st8b", (chord[1] + 12, chord[3] + 12)), lambda c=chord: mk_strings(beat * 0.42, [c[1] + 12, c[3] + 12], 2200)), 0.054, 0.32)
            mix_st(t, cached(("bs_b", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 0.85, n0)), 0.145, 0.0)
            mix_st(t, KICK, 0.16 if sub in (0, 2) else 0.10, 0.0)
            if sub in (1, 3) and cue != "final_tension":
                mix_st(t, SNARE, 0.078, 0.08)
            mix_st(t + beat * 0.5, HAT, 0.028, -0.22)
            if cue != "final_tension":
                mix_st(t, cached(("ld", mn), lambda m=mn: mk_lead(beat * 0.78, m)), 0.068, 0.18)
        else:
            # hook, final_heroic, victory_mini, victory_epic — big heroic storytime pop/orchestral groove!
            if sub == 0:
                mix_st(t, cached(("st_h", tuple(chord)), lambda c=chord: mk_strings(beat * 3.9, c + [c[0] + 12], 2600)), 0.095, -0.15)
                mix_st(t, cached(("rh", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.8, c, 1950)), 0.075, 0.15)
            if sub in (0, 2):
                mix_st(t, cached(("bs", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.2, n0)), 0.15, 0.0)
                mix_st(t, KICK, 0.16, 0.0)
            if sub in (1, 3):
                mix_st(t, SNARE, 0.075, 0.10)
            mix_st(t, cached(("ld_h", mn), lambda m=mn: mk_lead(beat * 0.82, m)), 0.076, 0.22 if sub % 2 == 0 else -0.22)
            mix_st(t + beat * 0.5, HAT, 0.028, -0.20)

        t += beat
        step += 1

    d1, d2 = int(0.024 * SR), int(0.039 * SR)
    L_wet, R_wet = L.copy(), R.copy()
    L_wet[d1:] += R[:-d1] * 0.18
    R_wet[d2:] += L[:-d2] * 0.18
    fi, fo = int(0.30 * SR), int(1.0 * SR)
    L_wet[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R_wet[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L_wet[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R_wet[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    sos_lp = butter(2, 1850, btype="lowpass", fs=SR, output="sos")
    L_out = 0.56 * sosfiltfilt(sos_lp, L_wet) + 0.44 * L_wet
    R_out = 0.56 * sosfiltfilt(sos_lp, R_wet) + 0.44 * R_wet
    return np.stack([L_out.astype(np.float32), R_out.astype(np.float32)], axis=1)


# ---------------------------------------------------------------------------
# 100+ LAYERED PRO SFX ENGINE DRIVEN BY BLOCK CUES & WORD TIMESTAMPS
# ---------------------------------------------------------------------------
def synth_sfx_ep1(total_dur, line_timings):
    n = int(total_dur * SR)
    sfx = np.zeros((n, 2), dtype=np.float32)

    def mix_at(t0, sig, amp=0.35, pan=0.0):
        i0 = int(t0 * SR)
        if i0 < 0 or i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        seg = sig[: i1 - i0] * amp
        sfx[i0:i1, 0] += seg * math.cos((pan + 1.0) * math.pi / 4.0)
        sfx[i0:i1, 1] += seg * math.sin((pan + 1.0) * math.pi / 4.0)

    def mk_vine_boom():
        t = np.arange(int(0.85 * SR), dtype=np.float32) / SR
        sub = np.sin(2 * np.pi * np.cumsum(42.0 + 78.0 * np.exp(-t * 14.0)) / SR) * np.minimum(1.0, t / 0.004) * np.exp(-t * 3.8)
        nz = sosfiltfilt(butter(2, 220, btype="lowpass", fs=SR, output="sos"), np.random.default_rng(808).standard_normal(len(t)).astype(np.float32)) * np.exp(-t * 28.0) * 0.65
        return (np.tanh(sub * 2.2) * 0.78 + nz).astype(np.float32)

    def mk_record_scratch():
        t = np.arange(int(0.28 * SR), dtype=np.float32) / SR
        f = 520.0 + 1350.0 * np.sin(np.pi * (t / 0.28) * 2.4) ** 2 * np.exp(-t * 4.5)
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = np.tanh((np.sin(ph) + 0.55 * np.sin(2 * ph) + 0.35 * np.sin(3 * ph)) * 1.8)
        grit = sosfiltfilt(butter(2, [900, 4800], btype="bandpass", fs=SR, output="sos"), np.random.default_rng(777).standard_normal(len(t)).astype(np.float32)) * 0.35
        return ((tone * 0.65 + grit) * (np.sin(np.pi * t / 0.28) ** 0.7)).astype(np.float32)

    def mk_swap_zap():
        # Signature Kiro 'Intercambio de Bolsillo' crisp crystalline teleport snap-zap!
        t = np.arange(int(0.32 * SR), dtype=np.float32) / SR
        f = 420.0 + 2100.0 * np.exp(-t * 16.0) + 900.0 * np.sin(t * 95.0) * np.exp(-t * 18.0)
        zap = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1.0, t / 0.004) * np.exp(-t * 12.0)
        pop = np.sin(2 * np.pi * 1960 * t) * np.exp(-t * 28.0) * 0.45
        return (zap * 0.75 + pop).astype(np.float32)

    def mk_jelly_boing():
        # Signature Beto 'Muro de Gelatina' hilarious elastic bass-boing!
        t = np.arange(int(0.48 * SR), dtype=np.float32) / SR
        f = 135.0 + 190.0 * (1.0 - np.exp(-t * 10.0)) + 52.0 * np.sin(2 * np.pi * 15.0 * t) * np.exp(-t * 4.0)
        sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1.0, t / 0.006) * np.exp(-t * 5.2)
        return (np.tanh(sig * 1.6) * 0.85).astype(np.float32)

    def mk_gravity_whoosh():
        # Signature Nube 'Gravedad Inversa' sci-fi rising anti-gravity sweep!
        t = np.arange(int(0.65 * SR), dtype=np.float32) / SR
        f = 140.0 * (2.0 ** (t * 3.4))
        sw = np.sin(2 * np.pi * np.cumsum(np.clip(f, 80, 2600)) / SR) * np.sin(np.pi * t / 0.65) ** 0.9
        nz = sosfiltfilt(butter(2, [400, 3600], btype="bandpass", fs=SR, output="sos"), np.random.default_rng(505).standard_normal(len(t)).astype(np.float32))
        nz /= (np.max(np.abs(nz)) + 1e-6)
        return (sw * 0.55 + nz * np.sin(np.pi * t / 0.65) * 0.45).astype(np.float32)

    def mk_eureka_ding():
        t = np.arange(int(0.85 * SR), dtype=np.float32) / SR
        out = (0.55 * np.sin(2 * np.pi * 1568 * t) + 0.35 * np.sin(2 * np.pi * 3136 * t) * np.exp(-t * 4.0)) * np.minimum(1.0, t / 0.003) * np.exp(-t * 4.2)
        out = out.astype(np.float32)
        for k, freq in enumerate((1046.5, 1318.5, 1568.0, 2093.0, 2637.0)):
            off = int(k * 0.042 * SR)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            out[off:] += (np.sin(2 * np.pi * freq * lt) * np.exp(-lt * 10.0) * 0.16).astype(np.float32)
        return out

    def mk_crowd_roar():
        t = np.arange(int(2.4 * SR), dtype=np.float32) / SR
        nz = np.random.default_rng(909).standard_normal(len(t)).astype(np.float32)
        roar = 0.70 * sosfiltfilt(butter(2, [340, 1450], btype="bandpass", fs=SR, output="sos"), nz) + 0.30 * sosfiltfilt(butter(2, [1600, 4200], btype="bandpass", fs=SR, output="sos"), nz)
        roar /= (np.max(np.abs(roar)) + 1e-6)
        env = np.minimum(1.0, t / 0.22) * np.minimum(1.0, (2.4 - t) / 0.65)
        return (roar * env).astype(np.float32)

    def mk_whoosh():
        t = np.arange(int(0.24 * SR), dtype=np.float32) / SR
        nz = sosfiltfilt(butter(2, [280, 2800], btype="bandpass", fs=SR, output="sos"), np.random.default_rng(101).standard_normal(len(t)).astype(np.float32))
        nz /= (np.max(np.abs(nz)) + 1e-6)
        return (nz * (np.sin(np.pi * t / 0.24) ** 1.4)).astype(np.float32)

    def mk_ui_pop():
        t = np.arange(int(0.085 * SR), dtype=np.float32) / SR
        f = 540.0 + 740.0 * (t / 0.085) ** 0.7
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1.0, t / 0.004) * np.exp(-t * 32.0)).astype(np.float32)

    def mk_comic_bloop():
        t = np.arange(int(0.24 * SR), dtype=np.float32) / SR
        f = 680.0 * np.exp(-t * 5.2) + 180.0
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * (np.sin(np.pi * t / 0.24) ** 0.8)).astype(np.float32)

    def mk_sword_slash():
        t = np.arange(int(0.38 * SR), dtype=np.float32) / SR
        sw = sosfiltfilt(butter(2, [900, 6200], btype="bandpass", fs=SR, output="sos"), np.random.default_rng(202).standard_normal(len(t)).astype(np.float32))
        sw /= (np.max(np.abs(sw)) + 1e-6)
        cl = (np.sin(2 * np.pi * 1480 * t) * 0.42 + np.sin(2 * np.pi * 2420 * t) * 0.34) * np.exp(-t * 12.0)
        return (sw * np.exp(-t * 14.0) * 0.65 + cl * 0.70).astype(np.float32)

    def mk_ice_freeze():
        t = np.arange(int(1.25 * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(303)
        sh = sosfiltfilt(butter(2, [2600, 10000], btype="bandpass", fs=SR, output="sos"), rng.standard_normal(len(t)).astype(np.float32))
        sh /= (np.max(np.abs(sh)) + 1e-6)
        bells = (np.sin(2 * np.pi * 2093 * t) + 0.7 * np.sin(2 * np.pi * 2637 * t) + 0.5 * np.sin(2 * np.pi * 3136 * t)) * 0.22
        sub = np.sin(2 * np.pi * (95.0 * np.exp(-t * 2.8) + 32.0) * t) * np.exp(-t * 4.0) * 0.70
        return ((sh * 0.55 + bells) * np.minimum(1.0, t / 0.03) * np.exp(-t * 2.3) + sub).astype(np.float32)

    def mk_cartoon_slip():
        t = np.arange(int(0.56 * SR), dtype=np.float32) / SR
        t1 = t[: int(0.25 * SR)]
        slide = np.sin(2 * np.pi * np.cumsum(390.0 + 1100.0 * (t1 / 0.25) ** 1.4) / SR) * np.sin(np.pi * t1 / 0.25) * 0.58
        out = np.zeros_like(t)
        out[: len(slide)] += slide
        tb = t[int(0.24 * SR) :] - 0.24
        out[int(0.24 * SR) :] += np.sin(2 * np.pi * (175 * np.exp(-tb * 14.0) + 52) * tb) * np.exp(-tb * 14.0) * 0.90
        return out.astype(np.float32)

    def mk_explosion_boom():
        t = np.arange(int(0.95 * SR), dtype=np.float32) / SR
        nz = sosfiltfilt(butter(2, [45, 950], btype="bandpass", fs=SR, output="sos"), np.random.default_rng(606).standard_normal(len(t)).astype(np.float32))
        nz /= (np.max(np.abs(nz)) + 1e-6)
        sub = np.sin(2 * np.pi * (88.0 * np.exp(-t * 5.0) + 28.0) * t) * np.exp(-t * 3.8)
        return (nz * np.exp(-t * 4.5) * 0.75 + sub * 0.72).astype(np.float32)

    def mk_crystal_shatter():
        t = np.arange(int(1.05 * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(404)
        out = np.sin(2 * np.pi * (140.0 * np.exp(-t * 20.0) + 46.0) * t) * np.exp(-t * 12.0) * 0.65
        for _k in range(24):
            off = int(rng.uniform(0.0, 0.26) * SR)
            freq = rng.uniform(2200, 8200)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            out[off:] += np.sin(2 * np.pi * freq * lt) * np.exp(-lt * rng.uniform(9, 24)) * 0.13
        return out.astype(np.float32)

    def mk_fanfare_hit():
        t = np.arange(int(0.85 * SR), dtype=np.float32) / SR
        out = np.zeros_like(t)
        for m in (65, 69, 72, 77):
            f = midi_to_hz(m)
            out += (0.5 * np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t))
        out /= 4.0
        return (out * np.minimum(1.0, t / 0.025) * np.exp(-t * 2.8)).astype(np.float32)

    def mk_roulette_spin():
        t = np.arange(int(1.4 * SR), dtype=np.float32) / SR
        out = np.zeros_like(t)
        pos = 0.0
        dt_step = 0.045
        while pos < 1.25:
            off = int(pos * SR)
            lt = np.arange(min(int(0.03 * SR), len(t) - off), dtype=np.float32) / SR
            out[off : off + len(lt)] += np.sin(2 * np.pi * 1250 * lt) * np.exp(-lt * 85.0) * 0.5
            pos += dt_step
            dt_step *= 1.16
        return out.astype(np.float32)

    def mk_heartbeat():
        t = np.arange(int(0.28 * SR), dtype=np.float32) / SR
        hb = np.sin(2 * np.pi * (58 * np.exp(-t * 14) + 38) * t) * np.exp(-t * 15) * 0.72
        tk = np.sin(2 * np.pi * 1850 * t) * np.exp(-t * 55) * 0.45
        return (hb + tk).astype(np.float32)

    bank = {
        "vine_boom": (mk_vine_boom(), 0.44),
        "record_scratch": (mk_record_scratch(), 0.34),
        "swap_zap": (mk_swap_zap(), 0.42),
        "jelly_boing": (mk_jelly_boing(), 0.38),
        "boing_up": (mk_jelly_boing(), 0.32),
        "gravity_whoosh": (mk_gravity_whoosh(), 0.36),
        "eureka_ding": (mk_eureka_ding(), 0.34),
        "chime": (mk_eureka_ding(), 0.24),
        "crowd_roar": (mk_crowd_roar(), 0.17),
        "whoosh": (mk_whoosh(), 0.28),
        "rain_whoosh": (mk_whoosh(), 0.22),
        "ui_pop": (mk_ui_pop(), 0.24),
        "vs_pop": (mk_ui_pop(), 0.26),
        "stamp_pop": (mk_ui_pop(), 0.26),
        "comic_bloop": (mk_comic_bloop(), 0.26),
        "sword_slash": (mk_sword_slash(), 0.34),
        "ice_freeze": (mk_ice_freeze(), 0.44),
        "ice_chill": (mk_ice_freeze(), 0.20),
        "cartoon_slip": (mk_cartoon_slip(), 0.38),
        "explosion_boom": (mk_explosion_boom(), 0.42),
        "flame_burst": (mk_explosion_boom(), 0.32),
        "smoke_poof": (mk_whoosh(), 0.34),
        "crystal_shatter": (mk_crystal_shatter(), 0.50),
        "fanfare_hit": (mk_fanfare_hit(), 0.34),
        "roulette_spin": (mk_roulette_spin(), 0.32),
        "heartbeat_tick": (mk_heartbeat(), 0.36),
    }

    sfx_count = 0
    for lt in line_timings:
        cues = lt.get("sfx", [])
        dur = max(0.2, lt["end"] - lt["start"])
        for ci, cname in enumerate(cues):
            if cname not in bank:
                continue
            sig, amp = bank[cname]
            # Place first cue near line onset, subsequent cues spaced across the line's dramatic beats!
            frac = 0.04 if ci == 0 else min(0.84, 0.22 + (ci - 1) * 0.26)
            if cname in ("vine_boom", "record_scratch", "crystal_shatter") and len(cues) > 1 and ci == len(cues) - 1:
                frac = 0.72
            t_hit = lt["start"] + dur * frac
            pan = ((ci % 3) - 1) * 0.16
            mix_at(t_hit, sig, amp=amp, pan=pan)
            sfx_count += 1
        # Automatic subtle whoosh on scene transitions!
    for i in range(1, len(line_timings)):
        if line_timings[i]["scene"] != line_timings[i - 1]["scene"]:
            mix_at(line_timings[i]["start"] - 0.06, bank["whoosh"][0], amp=0.26)
            sfx_count += 1

    print(f"Mixed {sfx_count} layered SFX events across {total_dur:.1f}s!", flush=True)
    return sfx


def mix_with_ducking_and_master(voice_mono, bgm_stereo, sfx_stereo, out_wav):
    rect = np.abs(voice_mono)
    sos_env = butter(2, 4.5, btype="lowpass", fs=SR, output="sos")
    env = np.clip(sosfiltfilt(sos_env, rect), 0.0, 1.0)
    speech_amt = np.clip((env - 0.012) / 0.055, 0.0, 1.0)
    duck_gain = (0.46 - 0.26 * speech_amt).astype(np.float32)

    v_st = np.stack([voice_mono, voice_mono], axis=1) * 0.92
    bgm_ducked = bgm_stereo * duck_gain[:, None]
    mix = v_st + bgm_ducked + sfx_stereo * 0.86

    raw_mix_path = os.path.join(AUDIO_DIR, "mix_raw.wav")
    write_wav_stereo(raw_mix_path, np.tanh(mix * 1.05) / 1.05)

    p1 = subprocess.run(
        [FFMPEG_BIN, "-y", "-i", raw_mix_path, "-af", "loudnorm=I=-14.5:TP=-1.5:LRA=4:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if m:
        st = json.loads(m.group(0))
        af = (
            f"loudnorm=I=-14.5:TP=-1.5:LRA=4:linear=true"
            f":measured_I={st['input_i']}:measured_TP={st['input_tp']}"
            f":measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}"
            f":offset={st['target_offset']}"
        )
    else:
        af = "loudnorm=I=-14.5:TP=-1.5:LRA=4"

    subprocess.run(
        [FFMPEG_BIN, "-y", "-i", raw_mix_path, "-af", af, "-ar", str(SR), "-ac", "2", "-sample_fmt", "s16", out_wav],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lines", type=str, default="")
    parser.add_argument("--synth-only", action="store_true")
    parser.add_argument("--mix-only", action="store_true")
    parser.add_argument("--tempo-scale", type=float, default=1.0)
    args = parser.parse_args()

    blocks = json.load(open(os.path.join(ROOT, "script_ep1.json"), encoding="utf-8-sig"))

    if not args.mix_only:
        only_ids = {x.strip().upper() for x in args.lines.split(",") if x.strip()} if args.lines else None
        synth_all_blocks_gemini(blocks, force=args.force, only_ids=only_ids)

    if args.synth_only:
        missing = [b["id"] for b in blocks if not os.path.exists(os.path.join(AUDIO_DIR, f"{b['id']}.wav"))]
        if missing:
            print(f"[synth-only] Remaining unsynthesized blocks: {len(missing)} ({missing[:5]}...)")
        else:
            voice, lt = build_voice_track(blocks, global_tempo_scale=args.tempo_scale)
            print(f"\n[synth-only] ALL {len(blocks)} blocks ready! Voice master est: {len(voice)/SR:.2f}s ({len(voice)/SR/60.0:.2f} min)", flush=True)
        return

    print("Building 15-min voice_master.wav...", flush=True)
    voice, line_timings = build_voice_track(blocks, global_tempo_scale=args.tempo_scale)
    total_dur = len(voice) / SR
    # Auto-calibrate gently if total duration drifts outside [875s, 935s] (~14:35..15:35)
    if args.tempo_scale == 1.0 and (total_dur < 875.0 or total_dur > 935.0):
        target_s = 902.0
        auto_scale = max(0.88, min(1.14, total_dur / target_s))
        print(f"Auto-calibrating editorial tempo scale x{auto_scale:.3f} ({total_dur:.1f}s -> ~{target_s:.0f}s)...", flush=True)
        voice, line_timings = build_voice_track(blocks, global_tempo_scale=auto_scale)
        total_dur = len(voice) / SR

    voice_wav = os.path.join(AUDIO_DIR, "voice_master.wav")
    write_wav_mono(voice_wav, voice)
    print(f"Saved voice_master.wav: {total_dur:.2f}s ({total_dur/60.0:.2f} min)", flush=True)

    words = align_words_faster_whisper(voice, line_timings)
    print(f"Aligned {len(words)} words ({len(words)/(total_dur/60.0):.1f} WPM)", flush=True)

    print("Composing 6-cue multi-instrument stereo soundtrack...", flush=True)
    bgm = synth_bgm_ep1(total_dur, line_timings)
    print("Mixing 100+ synced pro SFX...", flush=True)
    sfx = synth_sfx_ep1(total_dur, line_timings)

    final_wav = os.path.join(AUDIO_DIR, "mix_final.wav")
    print("Mastering mix_final.wav (sidechain ducking + 2-pass EBU R128 -14.5 LUFS)...", flush=True)
    mix_with_ducking_and_master(voice, bgm, sfx, final_wav)

    align_out = {
        "duration": round(total_dur, 4),
        "sample_rate": SR,
        "lines": line_timings,
        "words": words,
    }
    with open(os.path.join(AUDIO_DIR, "alignment.json"), "w", encoding="utf-8") as f:
        json.dump(align_out, f, ensure_ascii=False, indent=2)
    print(f"DONE! {final_wav} ({total_dur:.2f}s / {total_dur/60.0:.2f} min) & alignment.json", flush=True)


if __name__ == "__main__":
    main()
