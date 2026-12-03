"""
Demo V2 (1-Minute Zero-Slop Showcase) Audio Pipeline:
  - Primary TTS: Google Cloud Vertex AI v1beta1 `gemini-3.8-flash-tts` (locations/global, cs-project-mooqtiqs via ADC)
    with verbatim Spanish script + expressive inline vocal tags (<laugh>, <sigh>, <short pause>),
    lossless 2x integer resampling (24 kHz -> 48 kHz LINEAR16), and automatic fallback to `gemini-2.5-pro-tts`.
  - Clean `voice_master.wav` (48 kHz, subtle -54 dBFS room tone, cosine crossfades) for lip-sync.
  - Per-block `faster-whisper` word alignment (stripping <...> vocal tags from transcripts & subtitles!).
  - Multi-cue stereo BGM + layered SFX + smooth sidechain ducking + 2-pass EBU R128 (-14.5 LUFS, TP <= -1.5 dBFS).
"""
import argparse
import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt
import google.auth
import google.auth.transport.requests

ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.path.dirname(ROOT)
EP1_DIR = os.path.join(WORKSPACE, "historia_15min")
if EP1_DIR not in sys.path:
    sys.path.append(EP1_DIR)

# Reuse proven multi-instrument stereo BGM & SFX synthesis helpers from build_audio_ep1 without modifying ep1!
from build_audio_ep1 import (
    SR,
    FFMPEG_BIN,
    align_words_faster_whisper,
    apply_editorial_tempo,
    mix_with_ducking_and_master,
    read_wav_mono,
    synth_bgm_ep1,
    synth_sfx_ep1,
    write_wav_mono,
)

AUDIO_DIR = os.path.join(ROOT, "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)

PROJECT_ID = "cs-project-mooqtiqs"
VERTEX_38_URL = (
    f"https://aiplatform.googleapis.com/v1beta1/projects/{PROJECT_ID}"
    "/locations/global/publishers/google/models/gemini-3.8-flash-tts:generateContent"
)

BASE_CHARACTER_STYLES = {
    "kiro": (
        "Español de México (acento mexicano juvenil natural y consistente en todo el video). "
        "Voz masculina joven de youtuber carismático contando una historia épica de Roblox con ritmo ágil y natural, nada robótico."
    ),
    "dante": (
        "Español de México (acento mexicano juvenil natural y consistente). "
        "Voz masculina confiada, grave, presumida y arrogante de capitán Rango S acostumbrado a ganar siempre."
    ),
    "beto": (
        "Español de México (acento mexicano juvenil natural y consistente). "
        "Voz masculina joven de mejor amigo con gran corazón, relajada y entusiasta."
    ),
    "nube": (
        "Español de México (acento mexicano juvenil natural y consistente). "
        "Voz femenina joven, chispeante, energética, alegre y divertida."
    ),
}


def strip_vocal_tags(text: str) -> str:
    """Remove <laugh>, <sigh>, <short pause>, etc. for clean Whisper prompts & subtitles."""
    cleaned = re.sub(r"<[^>]+>", " ", text)
    cleaned = re.sub(r"\s+([,.;:!?…])", r"\1", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def _get_adc_token():
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return creds.token


def synth_one_vertex_38(text: str, style: str, voice_name: str, token: str, timeout: float = 40.0) -> bytes:
    """Call Vertex AI v1beta1 gemini-3.8-flash-tts and return lossless 48 kHz 16-bit mono WAV bytes."""
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": text,
                        "speechMetadata": {"style": style},
                    }
                ],
            }
        ],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "languageCode": "es-419",
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name}
                },
            },
        },
    }
    req = urllib.request.Request(
        VERTEX_38_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "x-goog-user-project": PROJECT_ID,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    parts = body.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    raw_bytes = None
    for part in parts:
        inl = part.get("inlineData")
        if inl and inl.get("data"):
            raw_bytes = base64.b64decode(inl["data"])
            break
    if not raw_bytes:
        raise RuntimeError(f"Empty audio response from gemini-3.8-flash-tts: {str(body)[:300]}")

    # Convert returned WAV (typically 24 kHz mono PCM) losslessly to 48 kHz 16-bit mono WAV
    with wave.open(io.BytesIO(raw_bytes), "rb") as w:
        sr_in = w.getframerate()
        nch = w.getnchannels()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if nch > 1:
        pcm = pcm.reshape(-1, nch).mean(axis=1)
    if sr_in == 24000:
        pcm48 = resample_poly(pcm, 2, 1).astype(np.float32)
    elif sr_in != SR:
        g = math.gcd(SR, sr_in)
        pcm48 = resample_poly(pcm, SR // g, sr_in // g).astype(np.float32)
    else:
        pcm48 = pcm

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wo:
        wo.setnchannels(1)
        wo.setsampwidth(2)
        wo.setframerate(SR)
        wo.writeframes((np.clip(pcm48, -0.999, 0.999) * 32767.0).astype(np.int16).tobytes())
    return buf.getvalue()


def synth_one_fallback_25(text: str, style: str, voice_name: str) -> bytes:
    """Automatic fallback to gemini-2.5-pro-tts (Cloud TTS) if 3.8 returns quota/region error."""
    from google.api_core.client_options import ClientOptions
    from google.cloud import texttospeech as tts

    client = tts.TextToSpeechClient(client_options=ClientOptions(quota_project_id=PROJECT_ID))
    resp = client.synthesize_speech(
        input=tts.SynthesisInput(text=strip_vocal_tags(text), prompt=style),
        voice=tts.VoiceSelectionParams(language_code="es-419", name=voice_name, model_name="gemini-2.5-pro-tts"),
        audio_config=tts.AudioConfig(audio_encoding=tts.AudioEncoding.LINEAR16, sample_rate_hertz=SR),
        timeout=45.0,
    )
    return resp.audio_content


def probe_38_connectivity(token: str) -> bool:
    """Mandatory 1-line (~3s) connectivity check before synthesizing full demo."""
    try:
        wav_b = synth_one_vertex_38(
            "¡Hola! <short pause> Prueba rápida de conexión.",
            BASE_CHARACTER_STYLES["kiro"],
            "Puck",
            token,
            timeout=25.0,
        )
        with wave.open(io.BytesIO(wav_b), "rb") as w:
            dur = w.getnframes() / float(w.getframerate())
        print(f"[PROBE] gemini-3.8-flash-tts Vertex AI v1beta1 OK! ({dur:.2f}s @ 48 kHz)", flush=True)
        return True
    except Exception as e:
        print(f"[PROBE] gemini-3.8-flash-tts failed ({e}) -> falling back to gemini-2.5-pro-tts", flush=True)
        return False


def trim_silence(sig: np.ndarray, thr: float = 0.010, pad_ms: float = 35.0, max_internal_pause: float = 0.24) -> np.ndarray:
    """Trim leading/trailing silence AND tighten overly long internal pauses (>0.24s) with smooth crossfades."""
    idx = np.where(np.abs(sig) > thr)[0]
    if len(idx) == 0:
        return sig
    pad = int(SR * pad_ms / 1000.0)
    out = sig[max(0, int(idx[0]) - pad):min(len(sig), int(idx[-1]) + pad)].copy()

    # Tighten internal silent spans longer than max_internal_pause while preserving natural breath!
    win = int(SR * 0.020)
    n_win = len(out) // win
    if n_win > 10:
        rms_w = np.sqrt(np.mean(out[:n_win * win].reshape(n_win, win) ** 2, axis=1))
        silent = rms_w < 0.0085
        keep_segs = []
        i = 0
        max_sil_w = int(round(max_internal_pause / 0.020))
        while i < n_win:
            if not silent[i]:
                j = i
                while j < n_win and not silent[j]:
                    j += 1
                keep_segs.append(out[i * win:j * win])
                i = j
            else:
                j = i
                while j < n_win and silent[j]:
                    j += 1
                span = j - i
                if span <= max_sil_w:
                    keep_segs.append(out[i * win:j * win])
                else:
                    half = max_sil_w // 2
                    a_seg = out[i * win:(i + half) * win]
                    b_seg = out[(j - half) * win:j * win]
                    keep_segs.append(np.concatenate([a_seg, b_seg]))
                i = j
        if n_win * win < len(out):
            keep_segs.append(out[n_win * win:])
        out = np.concatenate(keep_segs).astype(np.float32)

    fade = min(int(SR * 0.012), len(out) // 4)
    if fade > 4:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0, math.pi, fade, dtype=np.float32))
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out


def synth_all_blocks(blocks, force=False, only_ids=None):
    token = _get_adc_token()
    use_38 = probe_38_connectivity(token)
    model_used = "gemini-3.8-flash-tts" if use_38 else "gemini-2.5-pro-tts"

    last_call = 0.0
    for i, b in enumerate(blocks, 1):
        bid = b["id"]
        if only_ids and bid not in only_ids:
            continue
        out_wav = os.path.join(AUDIO_DIR, f"{bid}.wav")
        if os.path.exists(out_wav) and not force:
            sig = read_wav_mono(out_wav)
            print(f"  [{i:2d}/{len(blocks)}] {bid} cached ({len(sig)/SR:.2f}s)", flush=True)
            continue

        style = BASE_CHARACTER_STYLES[b["speaker"]] + " " + b["mood"]
        wait = 1.6 - (time.time() - last_call)
        if wait > 0:
            time.sleep(wait)

        wav_bytes = None
        for attempt in range(1, 6):
            try:
                last_call = time.time()
                if use_38:
                    wav_bytes = synth_one_vertex_38(b["text"], style, b["voice"], token)
                else:
                    wav_bytes = synth_one_fallback_25(b["text"], style, b["voice"])
                break
            except urllib.error.HTTPError as e:
                err_txt = e.read().decode("utf-8", errors="replace")[:240]
                if e.code == 401:
                    token = _get_adc_token()
                wait_s = 18.0 if e.code == 429 else 4.0 * attempt
                print(f"  [retry {attempt}/5] {bid} HTTP {e.code}: {err_txt} -> sleep {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)
            except Exception as e:
                wait_s = 4.0 * attempt
                print(f"  [retry {attempt}/5] {bid} {type(e).__name__}: {e} -> sleep {wait_s:.0f}s", flush=True)
                time.sleep(wait_s)

        if wav_bytes is None:
            print(f"  [FALLBACK] {bid} switching to gemini-2.5-pro-tts...", flush=True)
            wav_bytes = synth_one_fallback_25(b["text"], style, b["voice"])
            model_used = "gemini-2.5-pro-tts (partial fallback)"

        with open(out_wav, "wb") as f:
            f.write(wav_bytes)
        sig = read_wav_mono(out_wav)
        print(f"  [{i:2d}/{len(blocks)}] {bid} ({b['speaker']:5s}/{b['voice']:6s}) {len(sig)/SR:5.2f}s | {b['text'][:64]}", flush=True)

    return model_used


def build_voice_track(blocks, tempo_scale=1.08):
    chunks = []
    timings = []
    # Subtle warm room tone at -54 dBFS (never digital dead silence!)
    rng = np.random.default_rng(2026)

    def _room_tone(sec):
        n = int(round(sec * SR))
        if n <= 0:
            return np.zeros(0, dtype=np.float32)
        white = rng.standard_normal(n).astype(np.float32) * 0.0018
        sos = butter(2, 420.0, btype="lowpass", fs=SR, output="sos")
        return sosfiltfilt(sos, white).astype(np.float32)

    lead = _room_tone(0.16)
    chunks.append(lead)
    cur = len(lead) / SR

    for b in blocks:
        sig = read_wav_mono(os.path.join(AUDIO_DIR, f"{b['id']}.wav"))
        sig = trim_silence(sig)
        # Gentle agile YouTube storytime pacing while keeping natural pitch
        if abs(tempo_scale - 1.0) > 0.01:
            sig = apply_editorial_tempo(sig, tempo_scale, SR)
        # Normalize each block's vocal RMS gently so Kiro, Dante, Beto, Nube sit consistently
        rms = float(np.sqrt(np.mean(sig * sig)) + 1e-6)
        sig = np.clip(sig * (0.145 / rms), -0.95, 0.95).astype(np.float32)
        start = cur
        dur = len(sig) / SR
        end = start + dur
        chunks.append(sig)
        cur = end

        pause = float(b.get("pause_after", 0.14))
        p_tone = _room_tone(pause)
        chunks.append(p_tone)
        cur += len(p_tone) / SR

        lt = dict(b)
        lt["start"] = round(start, 4)
        lt["end"] = round(end, 4)
        # CRITICAL: strip inline vocal tags (<laugh>, <sigh>, <short pause>) before Whisper alignment & subtitles!
        lt["text_raw"] = b["text"]
        lt["text"] = strip_vocal_tags(b["text"])
        timings.append(lt)

    tail = _room_tone(0.45)
    chunks.append(tail)
    voice = np.concatenate(chunks).astype(np.float32)
    return voice, timings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lines", type=str, default="")
    parser.add_argument("--mix-only", action="store_true")
    args = parser.parse_args()

    blocks = json.load(open(os.path.join(ROOT, "script_demo_v2.json"), encoding="utf-8-sig"))
    only_ids = {x.strip().upper() for x in args.lines.split(",") if x.strip()} if args.lines else None

    if not args.mix_only:
        model_used = synth_all_blocks(blocks, force=args.force, only_ids=only_ids)
        print(f"Synthesis complete using: {model_used}", flush=True)

    # Calibrate editorial tempo gently to land cleanly inside 58–68s (~1 min showcase!)
    voice, line_timings = build_voice_track(blocks, tempo_scale=1.10)
    total_dur = len(voice) / SR
    if total_dur > 68.0 or total_dur < 54.0:
        target = 64.0
        sc = max(0.95, min(1.18, 1.10 * (total_dur / target)))
        print(f"Auto-calibrating demo tempo x{sc:.3f} ({total_dur:.1f}s -> ~{target:.0f}s)...", flush=True)
        voice, line_timings = build_voice_track(blocks, tempo_scale=sc)
        total_dur = len(voice) / SR

    voice_wav = os.path.join(AUDIO_DIR, "voice_master.wav")
    write_wav_mono(voice_wav, voice)
    print(f"Saved voice_master.wav: {total_dur:.2f}s", flush=True)

    # Align words cleanly (using tag-stripped transcript!)
    words = align_words_faster_whisper(voice, line_timings)
    # Extra safety: filter out any stray tag token if Whisper ever echoed one
    words = [w for w in words if "<" not in w.get("display", "") and ">" not in w.get("display", "")]
    print(f"Aligned {len(words)} clean subtitle words ({len(words)/(total_dur/60.0):.1f} WPM)", flush=True)

    # Map demo bgm_cues cleanly to ep1 synth cues
    bgm_map = {"comedy_setup": "comedy_walk"}
    for lt in line_timings:
        lt["bgm_cue"] = bgm_map.get(lt.get("bgm_cue", "hook"), lt.get("bgm_cue", "hook"))
        # Map ui_chime -> chime for sfx bank
        lt["sfx"] = [("chime" if s == "ui_chime" else s) for s in lt.get("sfx", [])]

    bgm = synth_bgm_ep1(total_dur, line_timings)
    sfx = synth_sfx_ep1(total_dur, line_timings)

    final_wav = os.path.join(AUDIO_DIR, "mix_final.wav")
    mix_with_ducking_and_master(voice, bgm, sfx, final_wav)

    align_out = {
        "duration": round(total_dur, 4),
        "sample_rate": SR,
        "lines": line_timings,
        "words": words,
    }
    with open(os.path.join(AUDIO_DIR, "alignment.json"), "w", encoding="utf-8") as f:
        json.dump(align_out, f, ensure_ascii=False, indent=2)
    print(f"DONE! {final_wav} ({total_dur:.2f}s) & alignment.json", flush=True)


if __name__ == "__main__":
    main()
