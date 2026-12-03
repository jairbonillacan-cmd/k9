"""
Step 2 & 3: Multi-voice Google Cloud Gemini-TTS (gemini-2.5-pro-tts, LINEAR16 lossless WAV),
natural silence trimming with room tone, word-level alignment via faster-whisper,
procedural stereo BGM + SFX, dynamic sidechain ducking, and EBU R128 loudness mastering.

Usage:
  python piloto_1min/build_audio.py                    # Synthesize missing lines + align + mix
  python piloto_1min/build_audio.py --force            # Re-synthesize ALL 23 lines + align + mix
  python piloto_1min/build_audio.py --synth-only --force
  python piloto_1min/build_audio.py --lines L05,L14    # Re-synthesize ONLY selected lines + align + mix
  python piloto_1min/build_audio.py --mix-only         # Rebuild master, alignment, BGM/SFX & mix from existing WAVs
"""
import argparse
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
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


def trim_and_tighten(sig, sr=SR, lead_pad=0.030, trail_pad=0.045, max_internal_sil=0.18):
    """Trim outer silence and tighten long internal pauses with smooth cosine crossfades."""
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

    # Compress internal silence runs > max_internal_sil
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
    # Soft fade edges so concatenations never click
    ef = min(int(0.009 * sr), len(res) // 4)
    if ef > 2:
        res[:ef] *= np.linspace(0.0, 1.0, ef, dtype=np.float32)
        res[-ef:] *= np.linspace(1.0, 0.0, ef, dtype=np.float32)

    # Normalize each line RMS gently for consistent multi-voice volume
    line_rms = np.sqrt(np.mean(res**2) + 1e-12)
    target_rms = 0.145
    res = res * (target_rms / line_rms)
    res = np.tanh(res * 1.12) / 1.12
    return res


def synth_all_lines_gemini(lines, force=False, only_ids=None):
    """Synthesize lines directly to lossless LINEAR16 48kHz WAV via Google Cloud Gemini-TTS."""
    client = tts.TextToSpeechClient(
        client_options=ClientOptions(quota_project_id=QUOTA_PROJECT)
    )

    for item in lines:
        lid = item["id"]
        if only_ids is not None and lid not in only_ids:
            continue
        wav_path = os.path.join(AUDIO_DIR, f"{lid}.wav")
        if os.path.exists(wav_path) and not force and only_ids is None:
            print(f"  [skip] {lid} already exists: {wav_path}")
            continue

        voice_name = item["voice"]
        prompt = item.get("prompt", "")
        rate = float(item.get("speaking_rate", 1.15))

        last_err = None
        for attempt in range(1, 6):
            try:
                resp = client.synthesize_speech(
                    input=tts.SynthesisInput(
                        text=item["text"],
                        prompt=prompt,
                    ),
                    voice=tts.VoiceSelectionParams(
                        language_code=GEMINI_TTS_LANG,
                        name=voice_name,
                        model_name=GEMINI_TTS_MODEL,
                    ),
                    audio_config=tts.AudioConfig(
                        audio_encoding=tts.AudioEncoding.LINEAR16,
                        sample_rate_hertz=SR,
                        speaking_rate=rate,
                    ),
                    timeout=45.0,
                )
                # Inspect returned LINEAR16 WAV buffer (lossless PCM, zero MP3 re-encode)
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

                trimmed = trim_and_tighten(raw, max_internal_sil=float(item.get("max_internal_sil", 0.18)))
                print(
                    f"  [ok] {lid} ({item['speaker']:4s} / {voice_name:6s} @ {rate:.2f}x): "
                    f"raw={len(raw)/SR:4.2f}s -> trimmed={len(trimmed)/SR:4.2f}s | {item['text']}",
                    flush=True,
                )
                last_err = None
                time.sleep(2.5)
                break
            except Exception as e:
                last_err = e
                is_429 = ("429" in str(e)) or ("RESOURCE_EXHAUSTED" in str(e))
                wait_s = 22.0 if is_429 else (3.0 * attempt)
                print(f"  [retry {attempt}/5] {lid} error: {str(e)[:180]} -> waiting {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)
        if last_err is not None:
            raise RuntimeError(f"Failed to synthesize {lid}: {last_err}") from last_err


def generate_room_tone(n_samples, sr=SR):
    """Very subtle warm natural room tone (-54 dBFS pink-ish noise) so pauses never hit digital zero."""
    rng = np.random.default_rng(42)
    white = rng.standard_normal(n_samples).astype(np.float32)
    sos = butter(2, [90, 2200], btype="bandpass", fs=sr, output="sos")
    pink = sosfiltfilt(sos, white).astype(np.float32)
    pink /= (np.std(pink) + 1e-8)
    return pink * 0.0016


def apply_editorial_tempo(sig, tempo, sr=SR):
    """Pitch-preserving lossless WSOLA time-stretch via FFmpeg atempo on 48kHz PCM."""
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


def build_voice_track(lines):
    """Concatenate tightened lines with agile editorial tempo, natural pauses and subtle room tone."""
    segments = []
    line_timings = []
    t_cur = 0.14  # 140ms breathing lead-in
    segments.append(np.zeros(int(t_cur * SR), dtype=np.float32))

    # Agile YouTube storytime editorial pacing (~62s total, slower on dramatic beats)
    tempo_by_id = {
        "L05": 1.15,
        "L14": 1.05,
        "L16": 1.20,
        "L17": 1.10,
        "L19": 1.16,
        "L21": 1.14,
        "L22": 1.14,
    }

    for item in lines:
        wav_path = os.path.join(AUDIO_DIR, f"{item['id']}.wav")
        raw = read_wav_mono(wav_path)
        tempo = float(item.get("editorial_tempo", tempo_by_id.get(item["id"], 1.24)))
        stretched = apply_editorial_tempo(raw, tempo, sr=SR)
        max_sil = min(float(item.get("max_internal_sil", 0.13)), 0.17)
        sig = trim_and_tighten(
            stretched,
            lead_pad=0.022,
            trail_pad=0.035,
            max_internal_sil=max_sil,
        )
        start_t = t_cur
        dur = len(sig) / SR
        end_t = start_t + dur
        line_timings.append({
            "id": item["id"],
            "speaker": item["speaker"],
            "text": item["text"],
            "highlights": [h.lower() for h in item.get("highlights", [])],
            "start": round(start_t, 4),
            "end": round(end_t, 4),
        })
        segments.append(sig)
        t_cur = end_t
        pause = float(item.get("pause_after", 0.12)) * 0.80
        segments.append(np.zeros(int(pause * SR), dtype=np.float32))
        t_cur += pause

    voice = np.concatenate(segments)
    # Gentle warm voice EQ: clean rumble below 80Hz
    sos_hp = butter(2, 80, btype="highpass", fs=SR, output="sos")
    voice = sosfiltfilt(sos_hp, voice).astype(np.float32)
    # Subtle room tone bed underneath
    voice = voice + generate_room_tone(len(voice))
    return voice, line_timings


def align_words_faster_whisper(voice_mono_48k, line_timings):
    """Run faster-whisper with word_timestamps=True directly on 16kHz float32 numpy audio."""
    from faster_whisper import WhisperModel
    audio_16k = resample_poly(voice_mono_48k, 1, 3).astype(np.float32)
    print("Loading faster-whisper (small, int8)...")
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _info = model.transcribe(
        audio_16k,
        language="es",
        word_timestamps=True,
        vad_filter=False,
        initial_prompt=(
            "Reté a la cazadora rango S, Sora, Kiro, Tomi, Invierno, insignia, "
            "trescientos, doscientos noventa y nueve, suscríbete."
        ),
    )
    words = []
    for seg in segments:
        if not seg.words:
            continue
        for w in seg.words:
            clean = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ0-9]", "", w.word.strip())
            if not clean:
                continue
            mid = 0.5 * (w.start + w.end)
            # Assign word to the line whose [start, end] contains mid (closest boundary otherwise)
            matched = None
            for lt in line_timings:
                if lt["start"] - 0.05 <= mid <= lt["end"] + 0.05:
                    matched = lt
                    break
            if matched is None:
                matched = min(
                    line_timings,
                    key=lambda lt: min(abs(mid - lt["start"]), abs(mid - lt["end"])),
                )

            # Correct known proper noun, ASR slip, and merged-word tokens
            low = clean.lower()
            w_s = float(w.start)
            w_e = float(w.end)
            if low in ("enciénduelos", "encienduelos", "enciéndolos") and matched["id"] == "L02":
                # Split merged "en cien duelos" evenly into 3 timed words
                span = max(0.06, w_e - w_s)
                parts = [("en", 0.0, 0.22), ("cien", 0.22, 0.56), ("duelos", 0.56, 1.0)]
                for tok, f0, f1 in parts:
                    words.append({
                        "word": tok,
                        "display": tok,
                        "start": round(w_s + span * f0, 3),
                        "end": round(w_s + span * f1, 3),
                        "line_id": matched["id"],
                        "speaker": matched["speaker"],
                        "highlight": tok in matched["highlights"],
                    })
                continue

            if low in ("quiro", "kiros", "hiro", "giro", "ciro", "chiro", "kyro", "kilo", "kairo", "piro"):
                clean = "Kiro"
                low = "kiro"
            elif low in ("zora", "soras", "zoras", "soria", "flora", "dora") and matched["id"] in ("L02",):
                clean = "Sora"
                low = "sora"
            elif low in ("tommy", "tomy", "toni", "tony", "tomís"):
                clean = "Tomi"
                low = "tomi"
            elif low in ("ese", "es", "s") and matched["id"] == "L01" and w_s < line_timings[0]["end"] * 0.65:
                clean = "S"
                low = "s"
            elif low == "invita" and matched["id"] == "L02":
                clean = "invicta"
                low = "invicta"
            elif low in ("congeló", "congelo") and matched["id"] == "L09":
                clean = "congela"
                low = "congela"
            elif low == "bajo" and matched["id"] == "L18":
                clean = "bajó"
                low = "bajó"
            elif low == "subida" and matched["id"] == "L21":
                clean = "subí"
                low = "subí"
            elif low == "al" and matched["id"] == "L21" and words and words[-1]["display"] == "subí":
                clean = "del"
                low = "del"
            elif low == "300":
                clean = "trescientos"
                low = "trescientos"
            elif low == "299":
                clean = "doscientos noventa y nueve"
                low = "doscientos"
            elif low == "100":
                clean = "cien"
                low = "cien"
            elif low == "101":
                clean = "ciento uno"
                low = "ciento"
            elif low == "500":
                clean = "quinientos"
                low = "quinientos"
            elif low == "1000":
                clean = "mil"
                low = "mil"
            elif low == "10":
                clean = "diez"
                low = "diez"
            elif low == "9":
                clean = "nueve"
                low = "nueve"
            elif low == "11":
                clean = "once"
                low = "once"
            elif low == "5":
                clean = "cinco"
                low = "cinco"
            elif low == "3":
                clean = "tres"
                low = "tres"
            elif low == "1":
                clean = "uno"
                low = "uno"

            is_hi = low in matched["highlights"]
            words.append({
                "word": clean,
                "display": clean.lower() if low != "s" else "S",
                "start": round(w_s, 3),
                "end": round(w_e, 3),
                "line_id": matched["id"],
                "speaker": matched["speaker"],
                "highlight": is_hi,
            })

    # Ensure no overlapping word windows
    for i in range(len(words) - 1):
        if words[i]["end"] > words[i + 1]["start"]:
            words[i]["end"] = words[i + 1]["start"]
    return words


# ---------------------------------------------------------------------------
# PROCEDURAL CINEMATIC STEREO BGM + ANIME/CARTOON SFX ENGINE (numpy + scipy)
# ---------------------------------------------------------------------------
def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_bgm(total_dur, line_map):
    """
    Rich multi-instrument stereo anime/Roblox YouTube storytime soundtrack with 4 distinct cues,
    catchy melodic hooks, Rhodes/marimba/strings/808 bass/snare-clap grooves, AND intentional
    dramatic/comedic music stops ('music cuts') synced to key lines for maximum viewer retention!
      Cue 1 (0 -> L07): Catchy modern storytime anime-pop groove (with cold cut on L05 & dry drop on L06)
      Cue 2 (L07 -> L13): Playful bouncy Roblox/Nintendo marimba comedy montage (breath cut on L10 Eureka!)
      Cue 3 (L13 -> L20): High-stakes shonen anime battle strings + taiko (DEAD SILENCE on L14 Invierno -> heroic swell on L19!)
      Cue 4 (L20 -> end): Celebratory fanfare -> HARD RECORD-SCRATCH STOP on L21 Rank 299 -> upbeat pop outro L22-L23!
    """
    n = int(total_dur * SR)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    t_L05_s, t_L05_e = line_map["L05"]["start"], line_map["L05"]["end"]
    t_L06_s = line_map["L06"]["start"]
    t_train = line_map["L07"]["start"]
    t_eureka = line_map["L10"]["start"]
    t_duel = line_map["L13"]["start"]
    t_freeze = line_map["L14"]["start"]
    t_shock = line_map["L17"]["start"]
    t_win = line_map["L19"]["start"] + 1.15
    t_outro = line_map["L20"]["start"]
    t_twist = line_map["L21"]["start"]
    t_tomi_out = line_map["L22"]["start"]

    def mix_stereo(t0, sig_m, amp, pan):
        i0 = max(0, int(t0 * SR))
        i1 = min(n, i0 + len(sig_m))
        if i1 <= i0:
            return
        seg = sig_m[: i1 - i0] * amp
        gL = math.cos((pan + 1.0) * math.pi / 4.0)
        gR = math.sin((pan + 1.0) * math.pi / 4.0)
        L[i0:i1] += seg * gL
        R[i0:i1] += seg * gR

    def add_rhodes(t0, dur, notes, amp=0.075, pan=0.0, bright=1750):
        ns = int(dur * SR)
        if ns < 8:
            return
        t = np.arange(ns, dtype=np.float32) / SR
        env = np.minimum(1.0, t / 0.014) * np.exp(-t * 1.45) * np.minimum(1.0, (dur - t) / 0.14)
        env = np.clip(env, 0.0, 1.0)
        sig = np.zeros_like(t)
        for m in notes:
            f = midi_to_hz(m)
            # Warm electric piano body + delicate bell tine attack
            sig += 0.65 * np.sin(2 * np.pi * f * t)
            sig += 0.22 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 5.0)
            sig += 0.12 * np.sin(2 * np.pi * 4.0 * f * t) * np.exp(-t * 14.0)
        sig /= max(len(notes), 1)
        trem = 1.0 + 0.08 * np.sin(2 * np.pi * 5.2 * t)
        sos = butter(2, bright, btype="lowpass", fs=SR, output="sos")
        sig = sosfiltfilt(sos, sig * trem).astype(np.float32) * env
        mix_stereo(t0, sig, amp, pan)

    def add_bass(t0, note, dur=0.40, amp=0.14):
        ns = int(dur * SR)
        if ns < 8:
            return
        t = np.arange(ns, dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.008) * np.exp(-t * 3.2) * np.minimum(1.0, (dur - t) / 0.04)
        sig = (0.78 * np.sin(2 * np.pi * f * t)
               + 0.22 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 6.0)
               + 0.08 * np.sin(2 * np.pi * 3.0 * f * t) * np.exp(-t * 12.0))
        sig = (sig * np.clip(env, 0.0, 1.0)).astype(np.float32)
        mix_stereo(t0, sig, amp, 0.0)

    def add_marimba(t0, note, dur=0.34, amp=0.10, pan=0.0):
        ns = int(dur * SR)
        if ns < 8:
            return
        t = np.arange(ns, dtype=np.float32) / SR
        f = midi_to_hz(note)
        env = np.minimum(1.0, t / 0.004) * np.exp(-t * 9.5)
        sig = (0.76 * np.sin(2 * np.pi * f * t)
               + 0.18 * np.sin(2 * np.pi * 4.0 * f * t) * np.exp(-t * 28.0)
               + 0.08 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 16.0))
        mix_stereo(t0, (sig * env).astype(np.float32), amp, pan)

    def add_lead(t0, note, dur=0.36, amp=0.075, pan=0.0):
        ns = int(dur * SR)
        if ns < 8:
            return
        t = np.arange(ns, dtype=np.float32) / SR
        f = midi_to_hz(note)
        vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.8 * t) * np.minimum(1.0, t / 0.15)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        env = np.minimum(1.0, t / 0.015) * np.exp(-t * 4.2) * np.minimum(1.0, (dur - t) / 0.06)
        sig = (0.62 * np.sin(ph) + 0.24 * np.sin(2 * ph) * np.exp(-t * 5.0) + 0.10 * np.sin(3 * ph) * np.exp(-t * 9.0))
        mix_stereo(t0, (sig * np.clip(env, 0.0, 1.0)).astype(np.float32), amp, pan)

    def add_strings(t0, dur, notes, amp=0.08, pan=0.0, bright=2400):
        ns = int(dur * SR)
        if ns < 12:
            return
        t = np.arange(ns, dtype=np.float32) / SR
        env = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (dur - t) / 0.08)
        sig = np.zeros_like(t)
        for m in notes:
            f = midi_to_hz(m)
            # Rich detuned anime string ensemble
            for det, w in ((0.996, 0.34), (1.0, 0.42), (1.004, 0.34)):
                sig += w * (0.60 * np.sin(2 * np.pi * f * det * t)
                            + 0.26 * np.sin(4 * np.pi * f * det * t)
                            + 0.12 * np.sin(6 * np.pi * f * det * t))
        sig /= max(len(notes), 1)
        sos = butter(2, bright, btype="lowpass", fs=SR, output="sos")
        sig = sosfiltfilt(sos, sig).astype(np.float32) * np.clip(env, 0.0, 1.0)
        mix_stereo(t0, sig, amp, pan)

    def add_kick(t0, amp=0.16):
        ns = int(0.18 * SR)
        t = np.arange(ns, dtype=np.float32) / SR
        f = 46.0 + 115.0 * np.exp(-t * 42.0)
        ph = 2 * np.pi * np.cumsum(f) / SR
        env = np.minimum(1.0, t / 0.0025) * np.exp(-t * 17.5)
        sig = (np.sin(ph) * env).astype(np.float32)
        mix_stereo(t0, sig, amp, 0.0)

    def add_snare_clap(t0, amp=0.075, pan=0.08):
        ns = int(0.14 * SR)
        t = np.arange(ns, dtype=np.float32) / SR
        rng = np.random.default_rng(int(t0 * 1000) + 31)
        nz = rng.standard_normal(ns).astype(np.float32)
        sos = butter(2, [1100, 6200], btype="bandpass", fs=SR, output="sos")
        crisp = sosfiltfilt(sos, nz).astype(np.float32) * np.exp(-t * 28.0)
        body = np.sin(2 * np.pi * 195.0 * t) * np.exp(-t * 36.0) * 0.45
        mix_stereo(t0, crisp + body, amp, pan)

    def add_hat(t0, amp=0.028, pan=0.25, open_hat=False):
        dur = 0.12 if open_hat else 0.042
        ns = int(dur * SR)
        t = np.arange(ns, dtype=np.float32) / SR
        rng = np.random.default_rng(int(t0 * 1000) + 7)
        nz = rng.standard_normal(ns).astype(np.float32)
        sos = butter(2, 7000, btype="highpass", fs=SR, output="sos")
        dec = 24.0 if open_hat else 82.0
        sig = sosfiltfilt(sos, nz).astype(np.float32) * np.exp(-t * dec)
        mix_stereo(t0, sig, amp, pan)

    # Musical progressions & memorable lead melodies per act!
    chords_hook = [[50, 57, 60, 65], [46, 53, 57, 62], [48, 55, 60, 64], [45, 52, 57, 61]]
    mel_hook = [74, 72, 69, 72, 74, 77, 76, 72, 74, 72, 69, 65, 69, 72, 76, 74]

    chords_train = [[53, 57, 60, 64], [48, 55, 60, 64], [50, 57, 60, 65], [46, 53, 57, 62]]
    mel_train = [77, 81, 79, 77, 72, 76, 79, 76, 74, 77, 81, 77, 74, 72, 74, 76]

    chords_duel = [[50, 57, 62, 65], [46, 53, 58, 62], [43, 50, 55, 58], [45, 52, 57, 61]]
    chords_win = [[53, 60, 65, 69], [55, 62, 67, 71], [57, 64, 69, 72], [60, 67, 72, 76]]
    mel_duel = [74, 74, 77, 76, 74, 72, 69, 72, 70, 74, 77, 79, 81, 79, 77, 76]

    chords_outro = [[53, 57, 60, 64], [55, 59, 62, 67], [57, 60, 64, 69], [48, 55, 60, 64]]
    mel_outro = [77, 81, 84, 81, 79, 83, 86, 83, 81, 84, 88, 84, 79, 76, 79, 84]

    beat = 0.44  # ~136 BPM energetic anime storytime groove
    t = 0.0
    step = 0
    while t < total_dur - 0.15:
        # Intentional dramatic & comedic MUSIC CUTS (huge YouTube retention tool!)
        if t_L05_s - 0.08 <= t <= t_L05_e + 0.05:
            # Cold eerie ice shimmer while Sora dismisses Kiro
            if step % 4 == 0:
                add_strings(t, beat * 3.8, [62, 69, 74], amp=0.055, pan=0.0, bright=1500)
            t += beat
            step += 1
            continue
        if t_freeze - 0.14 <= t <= t_freeze + 0.85:
            # TOTAL CHILLING SILENCE on Sora's "Invierno."!
            t += beat
            step += 1
            continue
        if t_shock - 0.08 <= t <= t_shock + 0.55:
            # Brief shock cut on Sora's "¿Qué?!"
            t += beat
            step += 1
            continue
        if t_twist + 0.05 <= t <= t_tomi_out - 0.08:
            # DEAD COMEDY SILENCE on Rank 299 reveal ("Subí del 300... al 299")!
            t += beat
            step += 1
            continue
        if t_eureka - 0.08 <= t <= t_eureka + 0.35:
            # Clean pocket for Eureka lightbulb ding!
            t += beat
            step += 1
            continue

        bar = step // 4
        sub = step % 4

        if t < t_train:
            chord = chords_hook[bar % 4]
            m_note = mel_hook[step % len(mel_hook)]
            # Comedic dry-pluck drop on L06 ("espada de madera")
            if t >= t_L06_s - 0.05:
                if sub in (0, 2):
                    add_marimba(t, chord[0] + 12, dur=0.22, amp=0.095, pan=-0.2)
                    add_bass(t, chord[0] - 12, dur=0.20, amp=0.11)
            else:
                if sub == 0:
                    add_rhodes(t, beat * 3.9, chord, amp=0.095, pan=-0.18, bright=1900)
                if sub in (0, 2):
                    add_bass(t, chord[0] - 12, dur=beat * 1.4, amp=0.15)
                    add_kick(t, amp=0.16)
                if sub == 2:
                    add_bass(t + beat * 0.5, chord[0] - 5, dur=beat * 0.6, amp=0.10)
                if sub in (1, 3):
                    add_snare_clap(t, amp=0.072, pan=0.12)
                add_hat(t + beat * 0.5, amp=0.030, pan=-0.25 if sub % 2 == 0 else 0.25, open_hat=(sub == 3))
                if sub in (0, 1, 2):
                    add_lead(t, m_note, dur=beat * 0.85, amp=0.068, pan=0.24 if sub % 2 == 0 else -0.22)
        elif t < t_duel:
            # Playful upbeat Roblox/Nintendo marimba comedy training groove!
            chord = chords_train[bar % 4]
            m_note = mel_train[step % len(mel_train)]
            if sub == 0:
                add_rhodes(t, beat * 3.6, chord, amp=0.075, pan=0.15, bright=1500)
            if sub in (0, 2):
                add_bass(t, chord[0] - 12, dur=beat * 0.8, amp=0.13)
                add_kick(t, amp=0.12)
            if sub in (1, 3):
                add_snare_clap(t, amp=0.058, pan=-0.14)
            add_marimba(t, m_note, dur=0.28, amp=0.105, pan=-0.30 if sub % 2 == 0 else 0.30)
            add_marimba(t + beat * 0.5, chord[(sub + 1) % len(chord)] + 12, dur=0.22, amp=0.065, pan=0.28 if sub % 2 == 0 else -0.28)
            add_hat(t + beat * 0.5, amp=0.022, pan=0.18)
        elif t < t_outro:
            # Shonen anime battle strings + driving percussion -> heroic major fanfare on "Gané."!
            is_win = (t >= t_win)
            chord = (chords_win if is_win else chords_duel)[bar % 4]
            m_note = mel_duel[step % len(mel_duel)] + (12 if is_win else 0)
            if sub == 0:
                add_strings(t, beat * 3.9, chord + ([chord[0] + 12] if is_win else []),
                            amp=0.115 if is_win else 0.095, pan=-0.12, bright=2800 if is_win else 2100)
            # Driving 8th-note staccato battle strings
            add_strings(t, beat * 0.42, [chord[0] + 12, chord[2] + 12], amp=0.068, pan=-0.32, bright=2300)
            add_strings(t + beat * 0.5, beat * 0.42, [chord[1] + 12, chord[3] + 12], amp=0.060, pan=0.32, bright=2300)
            add_bass(t, chord[0] - 12, dur=beat * 0.85, amp=0.16)
            add_kick(t, amp=0.17 if sub in (0, 2) else 0.11)
            if sub in (1, 3):
                add_snare_clap(t, amp=0.085, pan=0.06)
            add_hat(t + beat * 0.5, amp=0.032, pan=-0.22)
            add_lead(t, m_note, dur=beat * 0.78, amp=0.080 if is_win else 0.065, pan=0.16)
        else:
            # Celebratory L20 fanfare & upbeat happy pop outro L22-L23!
            chord = chords_outro[bar % 4]
            m_note = mel_outro[step % len(mel_outro)]
            if sub == 0:
                add_rhodes(t, beat * 3.8, chord, amp=0.095, pan=-0.15, bright=2100)
            if sub in (0, 2):
                add_bass(t, chord[0] - 12, dur=beat * 1.1, amp=0.14)
                add_kick(t, amp=0.14)
            if sub in (1, 3):
                add_snare_clap(t, amp=0.068, pan=0.14)
            add_marimba(t, m_note, dur=0.30, amp=0.095, pan=0.26 if sub % 2 == 0 else -0.26)
            add_lead(t + beat * 0.5, chord[2] + 12, dur=0.25, amp=0.055, pan=-0.24)
            add_hat(t + beat * 0.5, amp=0.026, pan=0.20)

        t += beat
        step += 1

    # Subtle stereo hall depth + clean vocal frequency pocket (1.4kHz-3.2kHz gently smoothed)
    d1, d2 = int(0.024 * SR), int(0.039 * SR)
    L_wet = L.copy()
    R_wet = R.copy()
    L_wet[d1:] += R[:-d1] * 0.20
    R_wet[d2:] += L[:-d2] * 0.20
    fi = int(0.28 * SR)
    fo = int(0.85 * SR)
    L_wet[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    R_wet[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    L_wet[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    R_wet[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)

    sos_lp = butter(2, 1850, btype="lowpass", fs=SR, output="sos")
    L_out = 0.58 * sosfiltfilt(sos_lp, L_wet) + 0.42 * L_wet
    R_out = 0.58 * sosfiltfilt(sos_lp, R_wet) + 0.42 * R_wet
    return np.stack([L_out.astype(np.float32), R_out.astype(np.float32)], axis=1)


def synth_sfx_track(total_dur, line_map, words):
    """
    35+ layered pro YouTube / Roblox / Anime storytime SFX synced to exact word timestamps:
      Vine Booms, DJ Record Scratches, Eureka Lightbulb Ding, Stadium Crowd Roar,
      Glacial Domain Freeze, Rising Heartbeat + Clock Ticks, Cartoon Slip/Splash/Crash,
      Anime Sword Slashes, Multi-Shard Crystal Explosion, Comic Bloops & UI Pops!
    """
    n = int(total_dur * SR)
    sfx = np.zeros((n, 2), dtype=np.float32)

    def mix_at(t0, sig_mono, amp=0.35, pan=0.0):
        i0 = int(t0 * SR)
        if i0 < 0 or i0 >= n:
            return
        i1 = min(n, i0 + len(sig_mono))
        seg = sig_mono[: i1 - i0] * amp
        gL = math.cos((pan + 1.0) * math.pi / 4.0)
        gR = math.sin((pan + 1.0) * math.pi / 4.0)
        sfx[i0:i1, 0] += seg * gL
        sfx[i0:i1, 1] += seg * gR

    def find_word_t(lid, display_tok, fallback):
        for w in words:
            if w["line_id"] == lid and w["display"] == display_tok:
                return w["start"]
        return fallback

    def mk_vine_boom(dur=0.85):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = 42.0 + 78.0 * np.exp(-t * 14.0)
        ph = 2 * np.pi * np.cumsum(f) / SR
        sub = np.sin(ph) * np.minimum(1.0, t / 0.004) * np.exp(-t * 3.8)
        punch = np.tanh(sub * 2.2) * 0.78
        rng = np.random.default_rng(808)
        thump_nz = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, 220, btype="lowpass", fs=SR, output="sos")
        low_hit = sosfiltfilt(sos, thump_nz).astype(np.float32) * np.exp(-t * 28.0) * 0.65
        return (punch + low_hit).astype(np.float32)

    def mk_record_scratch(dur=0.28):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        # Rapid pitch-whip vinyl zip down-up-down
        f = 520.0 + 1350.0 * np.sin(np.pi * (t / dur) * 2.4) ** 2 * np.exp(-t * 4.5)
        ph = 2 * np.pi * np.cumsum(f) / SR
        tone = np.tanh((np.sin(ph) + 0.55 * np.sin(2.0 * ph) + 0.35 * np.sin(3.0 * ph)) * 1.8)
        rng = np.random.default_rng(777)
        grit = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, [900, 4800], btype="bandpass", fs=SR, output="sos")
        grit = sosfiltfilt(sos, grit).astype(np.float32) * 0.35
        env = np.sin(np.pi * t / dur) ** 0.7
        return ((tone * 0.65 + grit) * env).astype(np.float32)

    def mk_eureka_ding(dur=0.90):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        # Sparkling glassy bell ding + ascending magical harp twinkle!
        ding = (
            0.55 * np.sin(2 * np.pi * 1568.0 * t)
            + 0.35 * np.sin(2 * np.pi * 3136.0 * t) * np.exp(-t * 4.0)
            + 0.22 * np.sin(2 * np.pi * 4698.6 * t) * np.exp(-t * 9.0)
        ) * np.minimum(1.0, t / 0.003) * np.exp(-t * 4.2)
        out = ding.astype(np.float32)
        for k, freq in enumerate((1046.5, 1318.5, 1568.0, 2093.0, 2637.0)):
            off = int(k * 0.045 * SR)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            out[off:] += (np.sin(2 * np.pi * freq * lt) * np.exp(-lt * 10.0) * 0.16).astype(np.float32)
        return out

    def mk_crowd_roar(dur=2.4):
        ns = int(dur * SR)
        t = np.arange(ns, dtype=np.float32) / SR
        rng = np.random.default_rng(909)
        nz = rng.standard_normal(ns).astype(np.float32)
        sos1 = butter(2, [340, 1450], btype="bandpass", fs=SR, output="sos")
        sos2 = butter(2, [1600, 4200], btype="bandpass", fs=SR, output="sos")
        roar = 0.70 * sosfiltfilt(sos1, nz) + 0.30 * sosfiltfilt(sos2, nz)
        roar /= (np.max(np.abs(roar)) + 1e-6)
        env = np.minimum(1.0, t / 0.22) * np.minimum(1.0, (dur - t) / 0.65)
        swell = 0.85 + 0.15 * np.sin(2 * np.pi * 3.2 * t)
        return (roar * env * swell).astype(np.float32)

    def mk_whoosh(dur=0.24, bright=2800):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(101)
        nz = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, [280, bright], btype="bandpass", fs=SR, output="sos")
        w = sosfiltfilt(sos, nz).astype(np.float32)
        env = np.sin(np.pi * t / dur) ** 1.4
        # Add subtle tonal air sweep
        f = 180.0 + 480.0 * np.sin(np.pi * t / dur)
        air = np.sin(2 * np.pi * np.cumsum(f) / SR) * env * 0.22
        return ((w / (np.max(np.abs(w)) + 1e-6)) * env * 0.85 + air).astype(np.float32)

    def mk_ui_pop(f0=540, f1=1280, dur=0.085):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = f0 + (f1 - f0) * (t / dur) ** 0.7
        ph = 2 * np.pi * np.cumsum(f) / SR
        return (np.sin(ph) * np.minimum(1.0, t / 0.004) * np.exp(-t * 32.0)).astype(np.float32)

    def mk_comic_bloop(dur=0.24):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = 680.0 * np.exp(-t * 5.2) + 180.0
        ph = 2 * np.pi * np.cumsum(f) / SR
        return (np.sin(ph) * np.sin(np.pi * t / dur) ** 0.8).astype(np.float32)

    def mk_heartbeat_tick(pitch_mul=1.0, dur=0.24):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        # Deep heartbeat thud + crisp metallic stopwatch tick!
        hb = np.sin(2 * np.pi * (58.0 * np.exp(-t * 14.0) + 38.0) * t) * np.exp(-t * 16.0) * 0.72
        tk = (np.sin(2 * np.pi * 1650.0 * pitch_mul * t) + 0.6 * np.sin(2 * np.pi * 3120.0 * pitch_mul * t)) * np.exp(-t * 55.0) * 0.55
        return (hb + tk).astype(np.float32)

    def mk_sword_slash(dur=0.38):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(202)
        nz = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, [900, 6200], btype="bandpass", fs=SR, output="sos")
        sw = sosfiltfilt(sos, nz).astype(np.float32)
        sw /= (np.max(np.abs(sw)) + 1e-6)
        clang = (
            np.sin(2 * np.pi * 1480 * t) * 0.42
            + np.sin(2 * np.pi * 2420 * t) * 0.34
            + np.sin(2 * np.pi * 4120 * t) * 0.24
        ) * np.exp(-t * 12.0)
        return (sw * np.exp(-t * 14.0) * 0.65 + clang * 0.70).astype(np.float32)

    def mk_ice_domain_freeze(dur=1.45):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(303)
        nz = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, [2600, 10500], btype="bandpass", fs=SR, output="sos")
        shimmer = sosfiltfilt(sos, nz).astype(np.float32)
        shimmer /= (np.max(np.abs(shimmer)) + 1e-6)
        # Crystalline glacier crackle bursts across 0.1..1.0s
        crackles = np.zeros_like(t)
        for _k in range(18):
            off = int(rng.uniform(0.05, 0.85) * SR)
            freq = rng.uniform(2800, 7400)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            crackles[off:] += np.sin(2 * np.pi * freq * lt) * np.exp(-lt * rng.uniform(24, 52)) * 0.16
        bells = (
            np.sin(2 * np.pi * 2093 * t)
            + 0.7 * np.sin(2 * np.pi * 2637 * t)
            + 0.5 * np.sin(2 * np.pi * 3136 * t)
            + 0.35 * np.sin(2 * np.pi * 4186 * t)
        ) * 0.20
        env = np.minimum(1.0, t / 0.03) * np.exp(-t * 2.1)
        sub_drop = np.sin(2 * np.pi * (96.0 * np.exp(-t * 2.8) + 32.0) * t) * np.exp(-t * 3.8) * 0.75
        return ((shimmer * 0.55 + bells) * env + crackles + sub_drop).astype(np.float32)

    def mk_soap_splash(dur=0.45):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        out = np.zeros_like(t)
        for k, (off_s, f0) in enumerate(((0.0, 420), (0.07, 560), (0.14, 720), (0.21, 640))):
            off = int(off_s * SR)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            f = f0 + 480.0 * (1.0 - np.exp(-lt * 22.0))
            out[off:] += (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-lt * 24.0) * 0.35).astype(np.float32)
        return out

    def mk_cartoon_slip_crash(dur=0.62):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        t_sl = t[: int(0.26 * SR)]
        f = 390.0 + 1120.0 * (t_sl / 0.26) ** 1.45
        slide = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t_sl / 0.26) * 0.58
        out = np.zeros_like(t)
        out[: len(slide)] += slide
        tb = t[int(0.25 * SR) :] - 0.25
        bonk = np.sin(2 * np.pi * (175 * np.exp(-tb * 14.0) + 52) * tb) * np.exp(-tb * 14.0) * 0.95
        # Funny spring wobble after impact
        boing = np.sin(2 * np.pi * (240.0 + 45.0 * np.sin(2 * np.pi * 16.0 * tb)) * tb) * np.exp(-tb * 9.0) * 0.30
        out[int(0.25 * SR) :] += bonk + boing
        return out.astype(np.float32)

    def mk_crystal_shatter_pro(dur=1.10):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        rng = np.random.default_rng(404)
        out = np.zeros_like(t)
        # Punchy crystal crack transient + 24 cascading bright glass shards!
        impact = np.sin(2 * np.pi * (140.0 * np.exp(-t * 20.0) + 46.0) * t) * np.exp(-t * 12.0) * 0.65
        out += impact
        for _k in range(24):
            off = int(rng.uniform(0.0, 0.28) * SR)
            freq = rng.uniform(2200, 8200)
            lt = np.arange(len(t) - off, dtype=np.float32) / SR
            out[off:] += np.sin(2 * np.pi * freq * lt) * np.exp(-lt * rng.uniform(9, 24)) * 0.13
        burst = rng.standard_normal(len(t)).astype(np.float32)
        sos = butter(2, [1800, 9500], btype="bandpass", fs=SR, output="sos")
        burst = sosfiltfilt(sos, burst).astype(np.float32) * np.exp(-t * 22.0) * 0.65
        return (out + burst).astype(np.float32)

    def mk_wood_hit(dur=0.15):
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        return (
            np.sin(2 * np.pi * 240 * t) * np.exp(-t * 28.0) * 0.85
            + np.sin(2 * np.pi * 620 * t) * np.exp(-t * 46.0) * 0.45
        ).astype(np.float32)

    # --- SYNCED SFX TIMELINE ACROSS ALL 23 BEATS! ---
    # Act 0: Hook (Crowd ambience + Sword Clash + VS Banner Pop + Cheeky Gané Sparkle)
    mix_at(0.05, mk_crowd_roar(3.2), amp=0.14, pan=0.0)
    mix_at(0.08, mk_sword_slash(), amp=0.34, pan=-0.2)
    mix_at(0.26, mk_ui_pop(480, 1180), amp=0.22, pan=0.0)
    mix_at(find_word_t("L01", "gané", line_map["L01"]["end"] - 0.35), mk_eureka_ding(0.45), amp=0.22, pan=0.15)
    mix_at(line_map["L02"]["start"] - 0.06, mk_whoosh(0.22), amp=0.28)

    # Act 1: Ranking Hall (Rank 300 Vine Boom + Challenge Whoosh/Pop + Sora Chill + Wooden Sword Boom!)
    mix_at(line_map["L03"]["start"] - 0.05, mk_whoosh(0.24), amp=0.28)
    mix_at(line_map["L03"]["start"] + 1.05, mk_vine_boom(0.65), amp=0.34, pan=0.0)
    mix_at(line_map["L04"]["start"] - 0.05, mk_whoosh(0.20, 3400), amp=0.26)
    mix_at(line_map["L04"]["start"] + 0.36, mk_ui_pop(620, 1450), amp=0.24, pan=-0.35)
    mix_at(line_map["L05"]["start"] - 0.05, mk_ice_domain_freeze(0.55), amp=0.20, pan=0.25)
    mix_at(line_map["L06"]["start"] + 0.95, mk_vine_boom(0.58), amp=0.32, pan=0.0)
    mix_at(line_map["L06"]["start"] + 0.95, mk_comic_bloop(), amp=0.22, pan=-0.2)

    # Act 2: Night Courtyard Training (Day stamps + Wood sword swings + Exhausted bloop + Tomi panic + 💡 EUREKA!)
    mix_at(line_map["L07"]["start"] - 0.06, mk_whoosh(0.26), amp=0.32)
    mix_at(line_map["L07"]["start"] + 0.02, mk_ui_pop(440, 960), amp=0.22, pan=-0.4)
    for off in [0.45, 1.35, 2.25, 3.15, 4.05, 5.00, 5.95]:
        t_hit = line_map["L07"]["start"] + off
        if t_hit < line_map["L09"]["start"] - 0.25:
            mix_at(t_hit, mk_wood_hit(), amp=0.28, pan=0.18)
            mix_at(t_hit + 0.03, mk_ui_pop(720, 1320, 0.06), amp=0.14, pan=0.32)
    mix_at(line_map["L08"]["start"] + 0.02, mk_ui_pop(440, 960), amp=0.20, pan=-0.4)
    mix_at(line_map["L08"]["start"] + 1.10, mk_comic_bloop(), amp=0.26, pan=0.15)
    mix_at(line_map["L09"]["start"] + 0.12, mk_ui_pop(680, 1520), amp=0.26, pan=-0.35)
    mix_at(line_map["L10"]["start"] + 0.05, mk_eureka_ding(0.85), amp=0.36, pan=0.12)

    # Act 3: Dining Hall Soap Comedy (Bubbles + Wet Socks Boom + Cartoon Slip Crash + 101 Victory Chime!)
    mix_at(line_map["L11"]["start"] - 0.05, mk_whoosh(0.24), amp=0.30)
    mix_at(line_map["L11"]["start"] + 0.02, mk_ui_pop(480, 1040), amp=0.22, pan=-0.4)
    mix_at(find_word_t("L11", "jabón", line_map["L11"]["start"] + 2.0), mk_soap_splash(), amp=0.30, pan=0.1)
    mix_at(find_word_t("L11", "mojados", line_map["L11"]["end"] - 0.55), mk_vine_boom(0.45), amp=0.26)
    mix_at(line_map["L12"]["start"] + 0.12, mk_cartoon_slip_crash(), amp=0.40, pan=-0.12)
    mix_at(line_map["L12"]["start"] + 1.60, mk_eureka_ding(0.65), amp=0.30, pan=0.15)

    # Act 4: Final Duel Climax (Stadium Swell + Invierno Glacier Freeze + Rising Heartbeat Ticks + Shock Scratch + Shatter + Crowd Roar!)
    mix_at(line_map["L13"]["start"] - 0.08, mk_whoosh(0.30), amp=0.34)
    mix_at(line_map["L13"]["start"] + 0.10, mk_crowd_roar(2.2), amp=0.13)
    mix_at(line_map["L14"]["start"] + 0.14, mk_ice_domain_freeze(1.45), amp=0.50)
    for tok, pmul in (("nueve", 0.92), ("diez", 1.12), ("once", 1.38)):
        tw = find_word_t("L16", tok, -1.0)
        if tw > 0:
            mix_at(tw - 0.03, mk_heartbeat_tick(pmul), amp=0.38)
    mix_at(line_map["L17"]["start"] - 0.04, mk_record_scratch(0.22), amp=0.32, pan=0.2)
    mix_at(line_map["L17"]["start"] + 0.05, mk_ui_pop(720, 1580), amp=0.26, pan=0.35)
    mix_at(find_word_t("L18", "lancé", line_map["L18"]["start"] + 1.45), mk_sword_slash(0.42), amp=0.42, pan=0.12)
    mix_at(line_map["L19"]["start"] + 1.25, mk_crystal_shatter_pro(1.10), amp=0.52)
    mix_at(line_map["L19"]["start"] + 1.55, mk_crowd_roar(2.2), amp=0.22)

    # Act 5: Rank 299 Twist (Record Scratch + MASSIVE Vine Boom + Anger Pop + 🔔 Subscribe Chime!)
    mix_at(line_map["L20"]["start"] - 0.06, mk_whoosh(0.24), amp=0.28)
    mix_at(line_map["L21"]["start"] - 0.02, mk_record_scratch(0.26), amp=0.34)
    mix_at(line_map["L21"]["start"] + 1.15, mk_vine_boom(0.88), amp=0.48)
    mix_at(line_map["L22"]["start"] + 0.04, mk_ui_pop(760, 1620), amp=0.28, pan=0.35)
    mix_at(line_map["L23"]["start"] + 0.08, mk_eureka_ding(0.60), amp=0.28)
    mix_at(line_map["L23"]["start"] + 0.14, mk_ui_pop(540, 1340), amp=0.24)

    return sfx


def mix_with_ducking_and_master(voice_mono, bgm_stereo, sfx_stereo, out_wav):
    """Apply smooth sidechain ducking on BGM driven by voice envelope, mix, and normalize to -14.5 LUFS."""
    rect = np.abs(voice_mono)
    sos_env = butter(2, 4.5, btype="lowpass", fs=SR, output="sos")
    env = np.clip(sosfiltfilt(sos_env, rect), 0.0, 1.0)
    speech_amt = np.clip((env - 0.012) / 0.055, 0.0, 1.0)
    # Richer BGM bed: 0.48 in breathing pauses, smoothly ducked to 0.21 under dialogue so voices stay crystal-clear!
    duck_gain = (0.48 - 0.27 * speech_amt).astype(np.float32)

    v_st = np.stack([voice_mono, voice_mono], axis=1) * 0.92
    bgm_ducked = bgm_stereo * duck_gain[:, None]
    mix = v_st + bgm_ducked + sfx_stereo * 0.88

    raw_mix_path = os.path.join(AUDIO_DIR, "mix_raw.wav")
    write_wav_stereo(raw_mix_path, np.tanh(mix * 1.05) / 1.05)

    # Two-pass EBU R128 loudness normalization via FFmpeg (-14.5 LUFS, TP <= -1.5 dBFS, LRA ~4)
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
    parser.add_argument("--force", action="store_true", help="Re-synthesize all WAV lines via Gemini-TTS")
    parser.add_argument("--lines", type=str, default="", help="Comma-separated line IDs to re-synthesize (e.g. L05,L14)")
    parser.add_argument("--synth-only", action="store_true", help="Synthesize lines and exit without mixing")
    parser.add_argument("--mix-only", action="store_true", help="Skip synthesis and rebuild master, alignment & mix")
    args = parser.parse_args()

    lines = json.load(open(os.path.join(ROOT, "script_lines.json"), encoding="utf-8-sig"))

    # Remove stale edge-tts .mp3 files from AUDIO_DIR (already backed up in audio_backup_edge_tts/)
    if args.force:
        for fn in os.listdir(AUDIO_DIR):
            if fn.endswith(".mp3"):
                os.remove(os.path.join(AUDIO_DIR, fn))

    if not args.mix_only:
        only_ids = {x.strip().upper() for x in args.lines.split(",") if x.strip()} if args.lines else None
        target_count = len(only_ids) if only_ids else len(lines)
        print(f"Synthesizing {target_count} voice lines via Google Cloud Gemini-TTS ({GEMINI_TTS_MODEL}, {GEMINI_TTS_LANG}, LINEAR16)...")
        synth_all_lines_gemini(lines, force=args.force, only_ids=only_ids)

    if args.synth_only:
        # Preview total trimmed duration without running whisper yet
        _, lt = build_voice_track(lines)
        tot = lt[-1]["end"] + float(lines[-1].get("pause_after", 0.45))
        print(f"\n[synth-only] Estimated voice_master duration: {tot:.2f}s")
        return

    print("Assembling voice master with natural pause tightening & room tone...")
    voice, line_timings = build_voice_track(lines)
    total_dur = len(voice) / SR
    voice_wav = os.path.join(AUDIO_DIR, "voice_master.wav")
    write_wav_mono(voice_wav, voice)
    print(f"Voice master duration: {total_dur:.2f}s")

    print("Running faster-whisper word-level alignment...")
    words = align_words_faster_whisper(voice, line_timings)
    print(f"Aligned {len(words)} words ({len(words)/(total_dur/60.0):.1f} WPM)")

    line_map = {lt["id"]: lt for lt in line_timings}
    print("Synthesizing stereo BGM & synced SFX...")
    bgm = synth_bgm(total_dur, line_map)
    sfx = synth_sfx_track(total_dur, line_map, words)

    final_wav = os.path.join(AUDIO_DIR, "mix_final.wav")
    print("Mixing with sidechain ducking & EBU R128 mastering (-14.5 LUFS)...")
    mix_with_ducking_and_master(voice, bgm, sfx, final_wav)

    align_out = {
        "duration": round(total_dur, 4),
        "sample_rate": SR,
        "lines": line_timings,
        "words": words,
    }
    with open(os.path.join(AUDIO_DIR, "alignment.json"), "w", encoding="utf-8") as f:
        json.dump(align_out, f, ensure_ascii=False, indent=2)

    print("\n=== LINE TIMINGS ===")
    for lt in line_timings:
        print(f"{lt['id']} [{lt['start']:5.2f} - {lt['end']:5.2f}] ({lt['end']-lt['start']:4.2f}s) ({lt['speaker']:4s}): {lt['text']}")
    print(f"\nDONE! Saved {final_wav} & alignment.json")


if __name__ == "__main__":
    main()
