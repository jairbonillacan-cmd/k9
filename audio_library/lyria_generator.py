"""
Google DeepMind Lyria Music Generator for Vertex AI (`cs-project-mooqtiqs`) — `audio_library/lyria_generator.py`.

Generates 100% original, vocal-free, atmospheric instrumental mood beds and stingers
for the `Kiro Blox` channel (48,000 Hz 16-bit stereo PCM WAV, zero Content ID, zero attribution):
  - Primary pure-instrumental engine: `lyria-002` (`us-central1` `:predict`) with explicit
    `negative_prompt` guaranteeing zero vocals/harshness and lossless native 48 kHz WAV output
    (`sample_count=2` stitched with equal-power 2.8 s ambient crossfade -> ~62.8 s bed).
  - Secondary long-form engine: `lyria-3-pro-preview` / `lyria-3-clip-preview` (`global`
    `v1beta1:generateContent` with `responseModalities: ["TEXT", "AUDIO"]`) converted via FFmpeg.
"""
from __future__ import annotations

import base64
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from typing import Optional, Tuple

import google.auth
import google.auth.transport.requests
import numpy as np
from scipy.signal import butter, sosfilt

PROJECT_ID = "cs-project-mooqtiqs"
SR = 48000

DEFAULT_NEGATIVE_PROMPT = (
    "vocals, singing, voice, humming, choir, spoken words, lyrics, "
    "harsh treble, shrill synth, piercing brass fanfare, ukulele, circus comedy, 8-bit chiptune"
)

WINGET_FFMPEG_DIR = (
    r"C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-9.0.2-essentials_build\bin"
)
FFMPEG_BIN = (
    os.path.join(WINGET_FFMPEG_DIR, "ffmpeg.exe")
    if os.path.exists(os.path.join(WINGET_FFMPEG_DIR, "ffmpeg.exe"))
    else (shutil.which("ffmpeg") or "ffmpeg")
)


def _get_vertex_headers() -> dict:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": PROJECT_ID,
        "Content-Type": "application/json",
    }


def _post_json(url: str, body: dict, timeout: int = 90, retries: int = 3) -> dict:
    data = json.dumps(body).encode("utf-8")
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=_get_vertex_headers(), method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")[:400]
            last_err = RuntimeError(f"HTTP {e.code} on {url}: {err_body}")
            if e.code in (429, 500, 502, 503, 504):
                wait_s = 4.0 * (2 ** attempt)
                print(f"  [Lyria HTTP {e.code}] Backing off {wait_s:.1f}s...", flush=True)
                time.sleep(wait_s)
                continue
            raise last_err
        except Exception as e:
            last_err = e
            time.sleep(3.0 * (attempt + 1))
    raise RuntimeError(f"Vertex AI Lyria request failed after {retries} tries: {last_err}")


def _decode_bytes_to_f32_48k_stereo(raw_bytes: bytes, ext: str = ".wav") -> np.ndarray:
    with tempfile.TemporaryDirectory(prefix="lyria_dec_") as td:
        src = os.path.join(td, f"in{ext}")
        dst = os.path.join(td, "out48.wav")
        with open(src, "wb") as f:
            f.write(raw_bytes)
        subprocess.run(
            [FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error", "-i", src,
             "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", dst],
            check=True,
        )
        with wave.open(dst, "rb") as w:
            arr = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        return arr.reshape(-1, 2)


def _write_wav_f32(path: str, st: np.ndarray) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clipped = np.clip(st, -0.9995, 0.9995)
    pcm = np.round(clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _apply_warm_mood_bed_polish(st: np.ndarray, max_centroid_hz: float = 2250.0) -> Tuple[np.ndarray, float]:
    """Ensure mood bed sits warmly beneath speech with zero DC offset, zero clipping, and no shrill treble."""
    out = (st - np.mean(st, axis=0, keepdims=True)).astype(np.float32)
    mono = 0.5 * (out[:, 0] + out[:, 1])
    n_fft = min(len(mono), 16384)
    spec = np.abs(np.fft.rfft(mono[:n_fft] * np.hanning(n_fft)))
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / SR)
    centroid = float(np.sum(freqs * (spec ** 2)) / (np.sum(spec ** 2) + 1e-12))

    if centroid > max_centroid_hz:
        sos = butter(2, 6200.0, btype="lowpass", fs=SR, output="sos")
        out[:, 0] = sosfilt(sos, out[:, 0].astype(np.float64)).astype(np.float32)
        out[:, 1] = sosfilt(sos, out[:, 1].astype(np.float64)).astype(np.float32)
        mono2 = 0.5 * (out[:, 0] + out[:, 1])
        spec2 = np.abs(np.fft.rfft(mono2[:n_fft] * np.hanning(n_fft)))
        centroid = float(np.sum(freqs * (spec2 ** 2)) / (np.sum(spec2 ** 2) + 1e-12))

    peak = float(np.max(np.abs(out)) + 1e-9)
    target_pk = 10.0 ** (-1.2 / 20.0)
    if peak > 10.0 ** (-0.8 / 20.0) or peak < 10.0 ** (-8.0 / 20.0):
        out = out * (target_pk / peak)

    fi = min(len(out) // 10, int(0.060 * SR))
    fo = min(len(out) // 8, int(0.200 * SR))
    out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    out[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))[:, None]
    return out.astype(np.float32), round(centroid, 1)


def _equal_power_concat(clips: list[np.ndarray], crossfade_s: float = 2.8) -> np.ndarray:
    out = clips[0].copy()
    xf = int(round(crossfade_s * SR))
    for nxt in clips[1:]:
        n_xf = min(xf, len(out) // 4, len(nxt) // 4)
        if n_xf > 64:
            t_xf = np.linspace(0.0, math.pi * 0.5, n_xf, dtype=np.float32)[:, None]
            blend = out[-n_xf:] * np.cos(t_xf) + nxt[:n_xf] * np.sin(t_xf)
            out = np.concatenate([out[:-n_xf], blend, nxt[n_xf:]], axis=0)
        else:
            out = np.concatenate([out, nxt], axis=0)
    return out.astype(np.float32)


def generate_lyria_002_wav(
    prompt: str,
    dst_wav: str,
    negative_prompt: str = DEFAULT_NEGATIVE_PROMPT,
    sample_count: int = 2,
) -> dict:
    """
    Generate a 100% original instrumental WAV via Vertex AI `lyria-002` (`us-central1`).
    Note: `seed` is intentionally omitted when `sample_count > 1` (API constraint).
    With `sample_count=2`, returns 2x32.8 s lossless WAV clips stitched smoothly into ~62.8 s.
    """
    url = (
        f"https://us-central1-aiplatform.googleapis.com/v1/projects/{PROJECT_ID}"
        f"/locations/us-central1/publishers/google/models/lyria-002:predict"
    )
    body = {
        "instances": [{
            "prompt": prompt,
            "negative_prompt": negative_prompt,
        }],
        "parameters": {"sample_count": max(1, min(4, int(sample_count)))},
    }
    t0 = time.time()
    resp = _post_json(url, body, timeout=110)
    preds = resp.get("predictions", [])
    if not preds:
        raise RuntimeError(f"lyria-002 returned empty predictions: {resp}")

    clips = []
    for p in preds:
        b64 = p.get("bytesBase64Encoded") or p.get("audioContent")
        if not b64:
            continue
        raw = base64.b64decode(b64)
        clips.append(_decode_bytes_to_f32_48k_stereo(raw, ext=".wav"))
    if not clips:
        raise RuntimeError(f"No audio bytes found in lyria-002 predictions: {list(preds[0].keys())}")

    st = _equal_power_concat(clips, crossfade_s=2.8) if len(clips) > 1 else clips[0]
    # Ensure >= 61 s for long-form BGM bed standard
    while len(st) < int(61.5 * SR):
        st = _equal_power_concat([st, clips[0]], crossfade_s=2.8)

    st, centroid = _apply_warm_mood_bed_polish(st)
    _write_wav_f32(dst_wav, st)
    dur_s = round(len(st) / float(SR), 4)
    return {
        "model": "lyria-002",
        "location": "us-central1",
        "endpoint": url,
        "duration_s": dur_s,
        "spectral_centroid_hz": centroid,
        "elapsed_s": round(time.time() - t0, 2),
        "prompt": prompt,
    }


def generate_lyria_3_wav(
    prompt: str,
    dst_wav: str,
    model: str = "lyria-3-pro-preview",
) -> dict:
    """
    Generate an original instrumental track via Vertex AI `lyria-3-pro-preview` or `lyria-3-clip-preview`
    (`v1beta1`, `locations/global`, `responseModalities: ["TEXT", "AUDIO"]`).
    """
    url = (
        f"https://aiplatform.googleapis.com/v1beta1/projects/{PROJECT_ID}"
        f"/locations/global/publishers/google/models/{model}:generateContent"
    )
    full_prompt = (
        "Strictly 100% instrumental background music score ONLY. "
        "NO vocals, NO singing, NO humming, NO spoken words, NO lyrics. "
        + prompt
    )
    body = {
        "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "AUDIO"]},
    }
    t0 = time.time()
    resp = _post_json(url, body, timeout=140)
    parts = resp.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    audio_b64 = None
    mime = "audio/mpeg"
    for p in parts:
        inl = p.get("inlineData")
        if inl and inl.get("data"):
            audio_b64 = inl["data"]
            mime = inl.get("mimeType", "audio/mpeg")
            break
    if not audio_b64:
        raise RuntimeError(f"{model} returned no inlineData audio part: {resp}")

    ext = ".mp3" if "mpeg" in mime or "mp3" in mime else ".wav"
    st = _decode_bytes_to_f32_48k_stereo(base64.b64decode(audio_b64), ext=ext)
    while len(st) < int(61.5 * SR):
        st = _equal_power_concat([st, st], crossfade_s=2.4)
    st, centroid = _apply_warm_mood_bed_polish(st)
    _write_wav_f32(dst_wav, st)
    return {
        "model": model,
        "location": "global",
        "endpoint": url,
        "duration_s": round(len(st) / float(SR), 4),
        "spectral_centroid_hz": centroid,
        "elapsed_s": round(time.time() - t0, 2),
        "prompt": full_prompt,
    }


def generate_mood_bed(
    prompt: str,
    dst_wav: str,
    engine: str = "lyria-002",
    negative_prompt: str = DEFAULT_NEGATIVE_PROMPT,
) -> dict:
    """Generate a bespoke atmospheric instrumental bed with automatic fallback between Lyria 2 & Lyria 3."""
    if engine == "lyria-002":
        try:
            return generate_lyria_002_wav(prompt, dst_wav, negative_prompt=negative_prompt, sample_count=2)
        except Exception as e:
            print(f"  [Lyria fallback] lyria-002 failed ({e}); falling back to lyria-3-pro-preview...", flush=True)
            return generate_lyria_3_wav(prompt, dst_wav, model="lyria-3-pro-preview")
    else:
        try:
            return generate_lyria_3_wav(prompt, dst_wav, model=engine)
        except Exception as e:
            print(f"  [Lyria fallback] {engine} failed ({e}); falling back to lyria-002...", flush=True)
            return generate_lyria_002_wav(prompt, dst_wav, negative_prompt=negative_prompt, sample_count=2)
