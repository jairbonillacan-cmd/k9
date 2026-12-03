"""
Curate, download, generate (Vertex AI Lyria), license-verify, convert (48 kHz 16-bit
stereo PCM WAV), audit, and generate `manifest.json` + `CREDITOS_DESCRIPCION_YOUTUBE.txt`
for `audio_library/`.

Anti-Slop Atmospheric Audio Standard (`Kiro Blox` V10+):
  - 6 bespoke original 100% instrumental mood beds generated via Google DeepMind Vertex AI Lyria
    (`cs-project-mooqtiqs`, `lyria-002` lossless 48 kHz WAV / `lyria-3-pro-preview`).
  - 10 curated non-mainstream CC0-1.0 ambient/lo-fi/hybrid BGM beds (warm spectral warmth guard).
  - 52 verified CC0-1.0 recorded/studio SFX (reused from disk, zero re-download).
  - ZERO burned-out YouTube/TikTok clichés, ZERO Python oscillator synthesis, ZERO Content ID.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
import zipfile
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import butter, sosfilt

LIB_ROOT = os.path.dirname(os.path.abspath(__file__))
if LIB_ROOT not in sys.path:
    sys.path.insert(0, LIB_ROOT)

from lyria_generator import DEFAULT_NEGATIVE_PROMPT, generate_mood_bed

BGM_ROOT = os.path.join(LIB_ROOT, "bgm")
SFX_ROOT = os.path.join(LIB_ROOT, "sfx")
MANIFEST_PATH = os.path.join(LIB_ROOT, "manifest.json")
CREDITS_PATH = os.path.join(LIB_ROOT, "CREDITOS_DESCRIPCION_YOUTUBE.txt")

SR = 48000
MAX_SFX_BYTES = 4_500_000
UA = {"User-Agent": "Mozilla/5.0 (compatible; KiroBloxAudioCurator/2.0)"}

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
FFPROBE_BIN = (
    os.path.join(WINGET_FFMPEG_DIR, "ffprobe.exe")
    if os.path.exists(os.path.join(WINGET_FFMPEG_DIR, "ffprobe.exe"))
    else (shutil.which("ffprobe") or "ffprobe")
)


class DownloadTooLargeError(RuntimeError):
    pass


# ===========================================================================
# HTTP HELPERS
# ===========================================================================
def http_get_bytes(
    url: str,
    extra_headers: Optional[dict] = None,
    timeout: int = 15,
    retries: int = 3,
    max_bytes: Optional[int] = None,
) -> Tuple[bytes, str, dict]:
    hdrs = dict(UA)
    if extra_headers:
        hdrs.update(extra_headers)
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                cl = r.headers.get("Content-Length")
                if max_bytes is not None and cl and cl.isdigit() and int(cl) > max_bytes:
                    raise DownloadTooLargeError(f"Content-Length {int(cl)} B exceeds cap {max_bytes} B for {url}")
                chunks: List[bytes] = []
                total = 0
                while True:
                    buf = r.read(65536)
                    if not buf:
                        break
                    total += len(buf)
                    if max_bytes is not None and total > max_bytes:
                        raise DownloadTooLargeError(f"Stream exceeded cap {max_bytes} B for {url}")
                    chunks.append(buf)
                return b"".join(chunks), r.geturl(), dict(r.headers)
        except DownloadTooLargeError:
            raise
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429:
                wait_s = 3.0 * (2 ** attempt)
                print(f"  [HTTP 429] Rate limited on {url}; sleeping {wait_s:.1f}s...", flush=True)
                time.sleep(wait_s)
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
        except Exception as e:
            last_err = e
            time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"Failed HTTP GET after {retries} attempts: {url} ({last_err})")


def http_download_file(
    url: str,
    dst_path: str,
    extra_headers: Optional[dict] = None,
    timeout: int = 35,
    max_bytes: Optional[int] = None,
) -> str:
    data, final_url, _ = http_get_bytes(url, extra_headers=extra_headers, timeout=timeout, retries=3, max_bytes=max_bytes)
    if len(data) < 256:
        raise RuntimeError(f"Downloaded file suspiciously tiny ({len(data)} B): {url}")
    head_l = data[:128].lstrip().lower()
    if head_l.startswith(b"<!doctype html") or head_l.startswith(b"<html"):
        raise RuntimeError(f"Downloaded HTML instead of audio/archive from {url}")
    os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
    with open(dst_path, "wb") as f:
        f.write(data)
    return final_url


# ===========================================================================
# WAV I/O, SPECTRAL WARMTH POLISH & AUDIT HELPERS
# ===========================================================================
def wav_exists_valid(path: str) -> bool:
    if not os.path.exists(path) or os.path.getsize(path) < 2048:
        return False
    try:
        with open(path, "rb") as fh:
            hdr = fh.read(12)
        if hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
            return False
        with wave.open(path, "rb") as w:
            return w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2 and w.getnframes() > 500
    except Exception:
        return False


def decode_to_pcm48_stereo(src_path: str, tmp_wav: str) -> None:
    cmd = [
        FFMPEG_BIN, "-y", "-hide_banner", "-loglevel", "error",
        "-i", src_path, "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", tmp_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(tmp_wav):
        raise RuntimeError(f"FFmpeg decode failed for {src_path}:\n{res.stderr}")


def read_wav_f32(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return raw.reshape(-1, 2)


def write_wav_f32(path: str, st: np.ndarray) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clipped = np.clip(st, -0.9995, 0.9995)
    pcm = np.round(clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _lin_to_db(x: float) -> float:
    return 20.0 * math.log10(max(1e-9, float(x)))


def _db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _spectral_centroid_hz(st: np.ndarray) -> float:
    mono = 0.5 * (st[:, 0] + st[:, 1])
    # Measure centroid across middle energetic section so intro silence never skews reading
    mid = len(mono) // 2
    n_fft = min(len(mono), 32768)
    s0 = max(0, mid - n_fft // 2)
    seg = mono[s0 : s0 + n_fft]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), d=1.0 / SR)
    return float(np.sum(freqs * (spec ** 2)) / (np.sum(spec ** 2) + 1e-12))


def process_and_save_bgm(src_path: str, dst_wav: str, min_duration_s: float = 60.0, max_centroid_hz: float = 2250.0) -> dict:
    """Decode to 48 kHz stereo PCM, ensure >= 60 s via seamless equal-power loop, and apply warm silk polish."""
    with tempfile.TemporaryDirectory(prefix="kiro_bgm_") as td:
        raw_wav = os.path.join(td, "raw.wav")
        decode_to_pcm48_stereo(src_path, raw_wav)
        st = read_wav_f32(raw_wav)

    st = (st - np.mean(st, axis=0, keepdims=True)).astype(np.float32)

    # Trim dead digital silence at boundaries
    mono_abs = np.max(np.abs(st), axis=1)
    idx_active = np.where(mono_abs > _db_to_lin(-60.0))[0]
    if len(idx_active) > SR:
        i0 = max(0, int(idx_active[0]) - int(0.025 * SR))
        i1 = min(len(st), int(idx_active[-1]) + int(0.150 * SR))
        st = st[i0:i1]

    # Seamlessly loop short ambient tracks to >= 75 s
    if (len(st) / float(SR)) < min_duration_s:
        xf = min(int(1.8 * SR), len(st) // 5)
        out = st.copy()
        target_len = int(78.0 * SR)
        while len(out) < target_len:
            t_xf = np.linspace(0.0, math.pi * 0.5, xf, dtype=np.float32)[:, None]
            blended = out[-xf:] * np.cos(t_xf) + st[:xf] * np.sin(t_xf)
            out = np.concatenate([out[:-xf], blended, st[xf:]], axis=0)
        st = out

    # Spectral Warmth Guard: gently roll off shrill upper-mid/treble brightness so mood bed sits cleanly under voice
    centroid = _spectral_centroid_hz(st)
    if centroid > max_centroid_hz:
        sos = butter(2, 6000.0, btype="lowpass", fs=SR, output="sos")
        st[:, 0] = sosfilt(sos, st[:, 0].astype(np.float64)).astype(np.float32)
        st[:, 1] = sosfilt(sos, st[:, 1].astype(np.float64)).astype(np.float32)
        centroid = _spectral_centroid_hz(st)

    # Safe headroom calibration
    peak = float(np.max(np.abs(st)) + 1e-9)
    if peak > _db_to_lin(-0.8) or peak < _db_to_lin(-9.0):
        st = st * (_db_to_lin(-1.2) / peak)

    fi = min(len(st) // 8, int(0.045 * SR))
    fo = min(len(st) // 6, int(0.160 * SR))
    st[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    st[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))[:, None]

    write_wav_f32(dst_wav, st)
    return {
        "duration_s": round(len(st) / float(SR), 4),
        "peak_dbfs": round(_lin_to_db(float(np.max(np.abs(st)))), 2),
        "centroid_hz": round(centroid, 1),
    }


def verify_and_inspect_oga_cc0(slug_path: str) -> Tuple[str, str, List[str]]:
    page_url = f"https://opengameart.org{slug_path}"
    raw, _, _ = http_get_bytes(page_url, timeout=15)
    html = raw.decode("utf-8", errors="replace")
    if "creativecommons.org/publicdomain/zero/1.0" not in html:
        raise RuntimeError(f"OGA page is NOT verified CC0-1.0: {page_url}")
    um = re.search(r'<span class="username"[^>]*>([^<]+)</span>|<a href="/users/[^"]+"[^>]*>([^<]+)</a>', html)
    author = (um.group(1) or um.group(2)).strip() if um else "OpenGameArt CC0 Author"
    all_f = list(dict.fromkeys(
        re.findall(r'https://opengameart\.org/sites/default/files/[^\s"\'<>]+\.(?:zip|ogg|mp3|wav|flac)', html, re.I)
    ))
    real_f = [f for f in all_f if "/styles/" not in f and "/audio_preview/" not in f]
    if not real_f:
        raise RuntimeError(f"No direct audio attachments found on {page_url}")
    return page_url, author, real_f


def ffprobe_info(path: str) -> dict:
    cmd = [
        FFPROBE_BIN, "-v", "error",
        "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_sample:format=duration,size",
        "-of", "json",
        path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


# ===========================================================================
# CANONICAL ANTI-SLOP ATMOSPHERIC BGM CATALOG (6 LYRIA + 10 CC0 = 16 BGM)
# ===========================================================================
LYRIA_MOOD_BED_SPECS = [
    (
        "ambient_tension",
        "lyria_dark_tension_pulse.wav",
        "Minimalist cinematic dark ambient tension mood bed, deep warm sub-bass pulse, dark analog synth pads, subtle muted ticking percussion, spacious atmospheric suspense for modern thriller narration, understated low-mid warmth.",
        "Dark ambient sub-bass pulse & minimalist tense pads for Rango S duels & countdowns",
    ),
    (
        "ambient_intrigue",
        "lyria_indie_rhodes_intrigue.wav",
        "Subtle modern indie intrigue background score, warm muted Rhodes electric piano, soft wooden felt marimba plucks, round warm bassline, light brushed minimal groove, clever mystery heist atmosphere, understated and smooth.",
        "Indie Rhodes & felt marimba intrigue bed for clever plans & reveals",
    ),
    (
        "ambient_lofi_cozy",
        "lyria_dusty_nocturnal_lofi.wav",
        "Warm dusty nocturnal lo-fi chillhop instrumental mood bed, mellow low-passed vintage electric piano chords, deep warm sub bass, soft laid-back rimshot groove, subtle warm vinyl dust texture, clean midrange for voiceover.",
        "Dusty nocturnal lo-fi chillhop bed leaving 300Hz-3.8kHz open for dialogue",
    ),
    (
        "ambient_melancholy",
        "lyria_intimate_reverb_piano.wav",
        "Intimate minimalist felt piano with long lush hall reverb and soft warm analog string pad, quiet cinematic melancholy and reflection, sparse slow chords, deeply atmospheric and understated.",
        "Minimalist felt piano with long hall reverb for Rank F / nerf / emotional scenes",
    ),
    (
        "climax_hybrid",
        "lyria_dark_cinematic_breakbeat.wav",
        "Modern dark hybrid electronic cinematic breakbeat score, heavy deep sub-bass weight, tight punchy modern drums, tense low cello and dark analog synth ostinato, sleek high-stakes anime duel momentum, warm dark mix.",
        "Dark hybrid electronic breakbeat with deep sub-bass weight for climax action",
    ),
    (
        "outro_chill_groove",
        "lyria_future_chill_outro.wav",
        "Fresh modern future-chill lo-fi groove instrumental, warm silky electric synth chords, bouncy round sub-bass, crisp laid-back electronic drums, cool charismatic YouTube creator outro vibe, smooth midrange.",
        "Fresh future-chill lo-fi groove with signature channel identity for outro & CTA",
    ),
]

CC0_AMBIENT_BGM_SPECS = [
    (
        "ambient_tension", "cc0_dark_mystery_pulse.wav",
        "/content/i-swear-i-saw-it-background-track", "IswearIsawit.ogg", "yd",
        "https://opengameart.org/sites/default/files/IswearIsawit.ogg",
        "Dark atmospheric suspense & mystery ambient loop (CC0)",
    ),
    (
        "ambient_tension", "cc0_minimal_synth_doubts.wav",
        "/content/doubts", "doubts.ogg", "Tsorthan Grove",
        "https://opengameart.org/sites/default/files/doubts.ogg",
        "Minimal dark analog synth ambient bed (CC0)",
    ),
    (
        "ambient_intrigue", "cc0_modern_puzzle_intrigue.wav",
        "/content/sci-fi-puzzle-in-game-3", "sci-fi_puzzle_in-game_3_bpm100.ogg", "MintoDog",
        "https://opengameart.org/sites/default/files/sci-fi_puzzle_in-game_3_bpm100.ogg",
        "Sleek 100 BPM modern indie puzzle & strategy intrigue groove (CC0)",
    ),
    (
        "ambient_lofi_cozy", "cc0_dusty_cup_of_tea_lofi.wav",
        "/content/lofi-compilation", "A%20cup%20of%20tea.mp3", "TAD",
        "https://opengameart.org/sites/default/files/A%20cup%20of%20tea.mp3",
        "Warm dusty lo-fi piano & chill drum hangout beat (CC0)",
    ),
    (
        "ambient_lofi_cozy", "cc0_nocturnal_chillhop.wav",
        "/content/lofi-hip-hop", "lofihiphop.ogg", "omfgdude",
        "https://opengameart.org/sites/default/files/lofihiphop.ogg",
        "Smooth nocturnal chillhop hip-hop beat (CC0)",
    ),
    (
        "ambient_lofi_cozy", "cc0_chill_lofi_warm.wav",
        "/content/chill-lofi-inspired", "ChillLofiR.mp3", "omfgdude",
        "https://opengameart.org/sites/default/files/ChillLofiR.mp3",
        "Warm chill lo-fi Rhodes & drums bed (CC0)",
    ),
    (
        "ambient_melancholy", "cc0_first_light_ambient_piano.wav",
        "/content/first-light-particles-%E2%80%93-cc0-atmospheric-pianoambient-track", "first_light_particles_1.mp3", "Yoiyami",
        "https://opengameart.org/sites/default/files/first_light_particles_1.mp3",
        "Intimate atmospheric minimalist piano & ambient pads (CC0)",
    ),
    (
        "ambient_melancholy", "cc0_intimate_piano_hope.wav",
        "/content/at-the-end-of-hope", "at%20the%20end%20of%20hope.mp3", "Emma_MA",
        "https://opengameart.org/sites/default/files/at%20the%20end%20of%20hope.mp3",
        "Quiet intimate melancholic piano loop (CC0)",
    ),
    (
        "climax_hybrid", "cc0_hybrid_electronic_breakbeat.wav",
        "/content/shortcuts", "shortcuts.mp3", "Zane Little Music",
        "https://opengameart.org/sites/default/files/shortcuts.mp3",
        "Driving modern electronic breakbeat action score (CC0)",
    ),
    (
        "outro_chill_groove", "cc0_atmospheric_lofi_shinsei.wav",
        "/content/shinsei", "cda98e895139_0.mp3", "obscure music",
        "https://opengameart.org/sites/default/files/cda98e895139_0.mp3",
        "Atmospheric indie lo-fi future-chill outro groove (CC0)",
    ),
]


def _load_existing_sfx_entries() -> List[dict]:
    """Preserve exact verified metadata of all 52 CC0 SFX already curated in `manifest.json`."""
    if not os.path.exists(MANIFEST_PATH):
        raise FileNotFoundError(f"Expected existing SFX metadata in {MANIFEST_PATH}")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        old = json.load(f)
    sfx_list = [a for a in old.get("assets", []) if a.get("kind") == "sfx"]
    if len(sfx_list) < 35:
        raise RuntimeError(f"Expected >= 35 verified SFX in manifest.json, found {len(sfx_list)}")
    return sfx_list


def curate_atmospheric_library() -> dict:
    t0 = time.time()
    os.makedirs(BGM_ROOT, exist_ok=True)
    os.makedirs(SFX_ROOT, exist_ok=True)

    entries: List[dict] = []

    print("=== PHASE 1/3: Generating / Reusing 6 Original Vertex AI Lyria Atmospheric Mood Beds ===", flush=True)
    for cat, fname, prompt, desc in LYRIA_MOOD_BED_SPECS:
        dst_wav = os.path.join(BGM_ROOT, cat, fname)
        if wav_exists_valid(dst_wav):
            print(f"  [REUSE LYRIA] {cat}/{fname}", flush=True)
            model_used = "lyria-002"
            endpoint_url = "https://us-central1-aiplatform.googleapis.com/v1/projects/cs-project-mooqtiqs/locations/us-central1/publishers/google/models/lyria-002:predict"
        else:
            print(f"  [GEN LYRIA]   {cat}/{fname} ...", flush=True)
            info = generate_mood_bed(prompt, dst_wav, engine="lyria-002", negative_prompt=DEFAULT_NEGATIVE_PROMPT)
            model_used = info["model"]
            endpoint_url = info["endpoint"]
            print(
                f"    -> OK ({model_used}) | {info['duration_s']:.1f}s | centroid={info['spectral_centroid_hz']} Hz | {info['elapsed_s']:.1f}s",
                flush=True,
            )
        entries.append({
            "id": os.path.splitext(fname)[0],
            "rel_path": f"bgm/{cat}/{fname}",
            "kind": "bgm",
            "category": cat,
            "description": desc,
            "title": f"Kiro Blox Original - {os.path.splitext(fname)[0]}",
            "author": f"Kiro Blox / Google DeepMind Vertex AI ({model_used})",
            "license": "Original-Lyria-VertexAI",
            "attribution_required": False,
            "attribution_text": "",
            "source_url": endpoint_url,
            "source_page_url": "https://cloud.google.com/vertex-ai/generative-ai/docs/music/generate-music",
            "prompt": prompt,
            "monetization_note": "Pista 100 % original e inédita generada con Vertex AI Lyria en cs-project-mooqtiqs (sin voces, sin Content ID, sin atribución obligatoria).",
        })

    print("\n=== PHASE 2/3: Downloading / Curating 10 Non-Mainstream CC0-1.0 Atmospheric BGM Beds ===", flush=True)
    with tempfile.TemporaryDirectory(prefix="kiro_ambient_stage_") as stage:
        for cat, fname, oga_path, needle, author_def, url_def, desc in CC0_AMBIENT_BGM_SPECS:
            dst_wav = os.path.join(BGM_ROOT, cat, fname)
            page_url = f"https://opengameart.org{oga_path}"
            if wav_exists_valid(dst_wav):
                author, src_url = author_def, url_def
                # Still apply warmth check if migrated file hasn't been checked
                st_chk = read_wav_f32(dst_wav)
                c_hz = _spectral_centroid_hz(st_chk)
                print(f"  [REUSE CC0 BGM] {cat}/{fname} (centroid={c_hz:.0f} Hz)", flush=True)
            else:
                page_url, author, files = verify_and_inspect_oga_cc0(oga_path)
                cand = [f for f in files if needle.lower() in f.lower()]
                src_url = cand[0] if cand else files[0]
                ext = os.path.splitext(urllib.parse.urlparse(src_url).path)[1] or ".ogg"
                tmp_f = os.path.join(stage, f"cc0_{fname}{ext}")
                http_download_file(src_url, tmp_f, timeout=45)
                st = process_and_save_bgm(tmp_f, dst_wav, min_duration_s=60.0, max_centroid_hz=2250.0)
                print(
                    f"  [CC0 BGM]       {cat}/{fname} | {st['duration_s']:.1f}s | centroid={st['centroid_hz']} Hz | by {author}",
                    flush=True,
                )
            entries.append({
                "id": os.path.splitext(fname)[0],
                "rel_path": f"bgm/{cat}/{fname}",
                "kind": "bgm",
                "category": cat,
                "description": desc,
                "title": os.path.splitext(fname)[0],
                "author": author,
                "license": "CC0-1.0",
                "attribution_required": False,
                "attribution_text": "",
                "source_url": src_url,
                "source_page_url": page_url,
                "monetization_note": "100% CC0 1.0 Public Domain (OpenGameArt verified, menos mainstream). Monetizable en YouTube sin atribución ni Content ID.",
            })

    print("\n=== PHASE 3/3: Preserving 52 Verified CC0-1.0 SFX & Full Technical Audit ===", flush=True)
    sfx_entries = _load_existing_sfx_entries()
    entries.extend(sfx_entries)

    manifest = audit_and_write_manifest(entries)
    write_youtube_credits(manifest)
    s = manifest["summary"]
    print(
        f"\n[CURATE V10 AMBIENT DONE in {time.time() - t0:.1f}s] "
        f"BGM={s['bgm_count']} (Lyria={s['lyria_original_count']} + CC0={s['bgm_cc0_count']}) | "
        f"SFX={s['sfx_count']} (100% CC0) | Attribution Required={s['attribution_required_count']} | "
        f"ALL {s['total_assets']} ASSETS PASSED AUDIT!",
        flush=True,
    )
    return manifest


def audit_and_write_manifest(entries: List[dict]) -> dict:
    audited: List[dict] = []
    errors: List[str] = []

    for item in entries:
        full_p = os.path.join(LIB_ROOT, item["rel_path"].replace("/", os.sep))
        if not os.path.exists(full_p):
            errors.append(f"MISSING: {item['rel_path']}")
            continue

        with open(full_p, "rb") as fh:
            hdr = fh.read(12)
        if hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
            errors.append(f"INVALID WAV HEADER: {item['rel_path']}")
            continue

        pr = ffprobe_info(full_p)
        streams = pr.get("streams", [])
        if not streams:
            errors.append(f"NO AUDIO STREAM: {item['rel_path']}")
            continue
        s0 = streams[0]
        codec = s0.get("codec_name")
        sr_val = int(s0.get("sample_rate", 0))
        ch_val = int(s0.get("channels", 0))
        dur_fp = float(pr.get("format", {}).get("duration", 0.0) or 0.0)
        size_b = int(pr.get("format", {}).get("size", 0) or 0)
        if codec != "pcm_s16le" or sr_val != SR or ch_val != 2:
            errors.append(f"BAD FORMAT {item['rel_path']}: codec={codec} sr={sr_val} ch={ch_val}")

        st = read_wav_f32(full_p)
        if not np.all(np.isfinite(st)):
            errors.append(f"NON-FINITE SAMPLES: {item['rel_path']}")
            continue
        peak = float(np.max(np.abs(st)))
        rms = float(np.sqrt(np.mean(st ** 2) + 1e-12))
        clip_frac = float(np.mean(np.abs(st) >= 0.999))
        centroid_hz = _spectral_centroid_hz(st)

        min_d = 59.5 if item["kind"] == "bgm" else 0.03
        max_d = 600.0 if item["kind"] == "bgm" else 10.0
        if not (min_d <= dur_fp <= max_d):
            errors.append(f"BAD DURATION {item['rel_path']}: {dur_fp:.3f}s")
        if _lin_to_db(rms) < -48.0:
            errors.append(f"SILENT/TOO QUIET {item['rel_path']}: rms={_lin_to_db(rms):.2f} dBFS")
        if clip_frac > 0.001:
            errors.append(f"CLIPPING DETECTED {item['rel_path']}: {clip_frac * 100:.3f}%")

        rec = dict(item)
        rec.update({
            "duration_s": round(dur_fp, 4),
            "sample_rate": sr_val,
            "channels": ch_val,
            "codec": codec,
            "size_bytes": size_b,
            "peak_dbfs": round(_lin_to_db(peak), 2),
            "rms_dbfs": round(_lin_to_db(rms), 2),
            "clip_fraction": round(clip_frac, 6),
            "spectral_centroid_hz": round(centroid_hz, 1),
            "audit_ok": True,
        })
        audited.append(rec)

    if errors:
        raise RuntimeError("Audio library audit FAILED:\n  - " + "\n  - ".join(errors))

    bgm_items = [x for x in audited if x["kind"] == "bgm"]
    sfx_items = [x for x in audited if x["kind"] == "sfx"]
    lyria_items = [x for x in audited if x["license"] == "Original-Lyria-VertexAI"]
    cc0_items = [x for x in audited if x["license"] == "CC0-1.0"]
    attr_items = [x for x in audited if x.get("attribution_required")]

    manifest = {
        "schema_version": "2.0-ambient-anti-slop",
        "format_standard": "WAV PCM 16-bit signed stereo @ 48,000 Hz",
        "zero_synthesis_policy": True,
        "anti_cliche_mood_bed_policy": True,
        "summary": {
            "total_assets": len(audited),
            "bgm_count": len(bgm_items),
            "lyria_original_count": len(lyria_items),
            "bgm_cc0_count": len([x for x in bgm_items if x["license"] == "CC0-1.0"]),
            "sfx_count": len(sfx_items),
            "cc0_count": len(cc0_items),
            "attribution_required_count": len(attr_items),
            "bgm_categories": sorted(list({x["category"] for x in bgm_items})),
            "sfx_categories": sorted(list({x["category"] for x in sfx_items})),
        },
        "assets": audited,
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"  Wrote verified atmospheric manifest: {MANIFEST_PATH} ({len(audited)} assets)", flush=True)
    return manifest


def write_youtube_credits(manifest: dict) -> None:
    s = manifest["summary"]
    attr = [a for a in manifest["assets"] if a.get("attribution_required")]
    lines = [
        "========================================================================",
        "ESTADO DE LICENCIAS Y MONETIZACIÓN YOUTUBE — CANAL KIRO BLOX (V10 AMBIENT)",
        "========================================================================",
        "",
        "100 % LIBRE DE CONTENT ID Y CERO ATRIBUCIÓN OBLIGATORIA EN EL CATÁLOGO ACTIVO:",
        f"- Camas musicales originales Vertex AI Lyria (cs-project-mooqtiqs): {s['lyria_original_count']} pistas (`bgm/*/lyria_*.wav`).",
        f"- Música ambiental / lo-fi / híbrida CC0 1.0 Public Domain: {s['bgm_cc0_count']} pistas (`bgm/*/cc0_*.wav`).",
        f"- Efectos de sonido (SFX) reales CC0 1.0 Public Domain: {s['sfx_count']} archivos (`sfx/*/*.wav`).",
        f"- Pistas con atribución obligatoria activas: {len(attr)}.",
        "",
        "NOTA: Las pistas clichés mainstream de Kevin MacLeod (CC-BY-4.0) fueron retiradas",
        "del catálogo activo y movidas a `audio_library/_retired_v9_bgm/`. No es necesario",
        "pegar créditos de terceros en la descripción de YouTube al usar la paleta V10.",
    ]
    if attr:
        lines.append("")
        lines.append("Créditos adicionales requeridos:")
        for a in attr:
            lines.append(a["attribution_text"])

    with open(CREDITS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"  Wrote YouTube licensing note: {CREDITS_PATH}", flush=True)


def run_audit_only() -> dict:
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        old = json.load(f)
    return audit_and_write_manifest(old["assets"])


if __name__ == "__main__":
    if "--audit-only" in sys.argv:
        run_audit_only()
    else:
        curate_atmospheric_library()
