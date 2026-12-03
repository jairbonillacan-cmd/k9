"""
Curate, download, license-verify, convert (48 kHz 16-bit stereo PCM WAV),
trim leading SFX silence, audit, and generate `manifest.json` +
`CREDITOS_DESCRIPCION_YOUTUBE.txt` for `audio_library/`.

Features:
  - Resumable: reuses valid existing 48 kHz WAV files in `audio_library/` without re-downloading.
  - Lazy pack downloads: fetches Kenney / OpenGameArt zips only if a target WAV is missing.
  - Size & duration safety: enforces `< 4.5 MB` streaming cap on SFX downloads and Freesound
    `duration:[0.05 TO 12]` filter (with `-lq.ogg` fallback if `-hq.ogg` exceeds cap).
  - 100% real recorded/studio audio, ZERO Python oscillator synthesis.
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

LIB_ROOT = os.path.dirname(os.path.abspath(__file__))
BGM_ROOT = os.path.join(LIB_ROOT, "bgm")
SFX_ROOT = os.path.join(LIB_ROOT, "sfx")
MANIFEST_PATH = os.path.join(LIB_ROOT, "manifest.json")
CREDITS_PATH = os.path.join(LIB_ROOT, "CREDITOS_DESCRIPCION_YOUTUBE.txt")

SR = 48000
MAX_SFX_BYTES = 4_500_000  # 4.5 MB cap so ambient field recordings never hang downloads
UA = {"User-Agent": "Mozilla/5.0 (compatible; KiroBloxAudioCurator/1.0)"}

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
# HTTP HELPERS (STREAMING SIZE CAP, SHORT TIMEOUTS & POLITE FREESOUND SPACING)
# ===========================================================================
def http_get_bytes(
    url: str,
    extra_headers: Optional[dict] = None,
    timeout: int = 12,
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
                    raise DownloadTooLargeError(
                        f"Content-Length {int(cl)} B exceeds cap {max_bytes} B for {url}"
                    )
                chunks: List[bytes] = []
                total = 0
                while True:
                    buf = r.read(65536)
                    if not buf:
                        break
                    total += len(buf)
                    if max_bytes is not None and total > max_bytes:
                        raise DownloadTooLargeError(
                            f"Stream exceeded cap {max_bytes} B for {url}"
                        )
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
    timeout: int = 20,
    max_bytes: Optional[int] = None,
) -> str:
    data, final_url, _ = http_get_bytes(
        url, extra_headers=extra_headers, timeout=timeout, retries=3, max_bytes=max_bytes
    )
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
# WAV I/O, CONVERSION, TRIMMING & REUSE CHECK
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
        "-i", src_path,
        "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
        tmp_wav,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(tmp_wav):
        raise RuntimeError(f"FFmpeg decode failed for {src_path}:\n{res.stderr}")


def read_wav_f32(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 2 and w.getsampwidth() == 2, (
            f"Unexpected WAV format in {path}: sr={w.getframerate()} ch={w.getnchannels()} sw={w.getsampwidth()}"
        )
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


def _remove_dc(st: np.ndarray) -> np.ndarray:
    return (st - np.mean(st, axis=0, keepdims=True)).astype(np.float32)


def _quick_stats(st: np.ndarray) -> dict:
    dur = len(st) / float(SR)
    pk = float(np.max(np.abs(st)))
    rms = float(np.sqrt(np.mean(st ** 2) + 1e-12))
    return {
        "duration_s": round(dur, 4),
        "peak_dbfs": round(_lin_to_db(pk), 2),
        "rms_dbfs": round(_lin_to_db(rms), 2),
    }


def process_and_save_bgm(src_path: str, dst_wav: str, min_duration_s: float = 60.0) -> dict:
    with tempfile.TemporaryDirectory(prefix="kiro_bgm_") as td:
        raw_wav = os.path.join(td, "raw.wav")
        decode_to_pcm48_stereo(src_path, raw_wav)
        st = _remove_dc(read_wav_f32(raw_wav))

    mono_abs = np.max(np.abs(st), axis=1)
    idx_active = np.where(mono_abs > _db_to_lin(-60.0))[0]
    if len(idx_active) > SR:
        i0 = max(0, int(idx_active[0]) - int(0.025 * SR))
        i1 = min(len(st), int(idx_active[-1]) + int(0.150 * SR))
        st = st[i0:i1]

    if (len(st) / float(SR)) < min_duration_s:
        xf = min(int(1.2 * SR), len(st) // 6)
        out = st.copy()
        target_len = int(92.0 * SR)
        while len(out) < target_len:
            t_xf = np.linspace(0.0, math.pi * 0.5, xf, dtype=np.float32)[:, None]
            blended = out[-xf:] * np.cos(t_xf) + st[:xf] * np.sin(t_xf)
            out = np.concatenate([out[:-xf], blended, st[xf:]], axis=0)
        st = out

    peak = float(np.max(np.abs(st)) + 1e-9)
    if peak > _db_to_lin(-0.8):
        st = st * (_db_to_lin(-1.0) / peak)
    elif peak < _db_to_lin(-10.0):
        st = st * (_db_to_lin(-1.5) / peak)

    fi = min(len(st) // 8, int(0.030 * SR))
    fo = min(len(st) // 6, int(0.120 * SR))
    st[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    st[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))[:, None]

    write_wav_f32(dst_wav, st)
    return _quick_stats(st)


def process_and_save_sfx(
    src_path: str,
    dst_wav: str,
    max_duration_s: float = 3.5,
    ambient_slice: bool = False,
    target_peak_db: float = -1.5,
) -> dict:
    with tempfile.TemporaryDirectory(prefix="kiro_sfx_") as td:
        raw_wav = os.path.join(td, "raw.wav")
        decode_to_pcm48_stereo(src_path, raw_wav)
        st = _remove_dc(read_wav_f32(raw_wav))

    if len(st) < 64:
        raise RuntimeError(f"SFX too short ({len(st)} samples): {src_path}")

    win = max(16, int(0.002 * SR))
    mono_abs = np.max(np.abs(st), axis=1)
    peak = float(np.max(mono_abs) + 1e-9)
    n_win = max(1, len(mono_abs) // win)
    env = mono_abs[: n_win * win].reshape(n_win, win).max(axis=1)

    if ambient_slice and (len(st) / float(SR)) > max_duration_s:
        seg_len = int(max_duration_s * SR)
        thr_start = max(_db_to_lin(-46.0), peak * 0.025)
        hits = np.where(env >= thr_start)[0]
        start_s = int(hits[0] * win) if len(hits) else 0
        if start_s + seg_len + int(0.5 * SR) < len(st):
            start_s += int(0.35 * SR)
        i0 = max(0, min(len(st) - seg_len, start_s))
        st = st[i0 : i0 + seg_len]
        fi = min(len(st) // 6, int(0.045 * SR))
        fo = min(len(st) // 4, int(0.280 * SR))
    else:
        thr_on = max(_db_to_lin(-46.0), peak * 0.018)
        hits_on = np.where(env >= thr_on)[0]
        i0 = max(0, (int(hits_on[0]) * win) - int(0.0025 * SR)) if len(hits_on) else 0

        thr_off = max(_db_to_lin(-58.0), peak * 0.003)
        hits_off = np.where(env >= thr_off)[0]
        i1 = min(len(st), (int(hits_off[-1]) + 1) * win + int(0.040 * SR)) if len(hits_off) else len(st)
        if i1 <= i0 + int(0.035 * SR):
            i1 = min(len(st), i0 + int(0.15 * SR))
        if i1 - i0 > int(max_duration_s * SR):
            i1 = i0 + int(max_duration_s * SR)
        st = st[i0:i1]
        fi = min(len(st) // 6, max(8, int(0.002 * SR)))
        fo = min(len(st) // 3, max(32, int(0.018 * SR)))

    pk2 = float(np.max(np.abs(st)) + 1e-9)
    if pk2 > _db_to_lin(-1.0) or pk2 < _db_to_lin(-12.0):
        st = st * (_db_to_lin(target_peak_db) / pk2)

    st[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    st[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))[:, None]

    write_wav_f32(dst_wav, st)
    return _quick_stats(st)


# ===========================================================================
# LAZY PACK & POLITE BOUNDED-SIZE FREESOUND DOWNLOADERS
# ===========================================================================
def download_kenney_pack(slug: str, extract_dir: str) -> Tuple[str, str, List[str]]:
    page_url = f"https://kenney.nl/assets/{slug}"
    hex_id = f"assets/{slug}".encode("utf-8").hex()
    api_url = f"https://kenney.nl/download-link/{hex_id}"
    raw, _, _ = http_get_bytes(
        api_url,
        extra_headers={"Referer": page_url, "X-Requested-With": "XMLHttpRequest"},
        timeout=15,
    )
    info = json.loads(raw.decode("utf-8"))
    zip_url = info.get("url")
    if not zip_url:
        raise RuntimeError(f"Kenney download-link returned no URL for {slug}: {info}")
    zip_path = os.path.join(extract_dir, f"kenney_{slug}.zip")
    http_download_file(zip_url, zip_path, extra_headers={"Referer": page_url}, timeout=45)
    out_sub = os.path.join(extract_dir, f"kenney_{slug}")
    os.makedirs(out_sub, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_sub)
    audio_files = []
    for root, _, files in os.walk(out_sub):
        for fn in sorted(files):
            if fn.lower().endswith((".ogg", ".wav", ".mp3", ".flac")):
                audio_files.append(os.path.join(root, fn))
    print(f"  [Kenney CC0] {slug}: {len(audio_files)} audio files extracted", flush=True)
    return page_url, zip_url, audio_files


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
        raise RuntimeError(f"No direct audio/zip attachments found on {page_url}")
    return page_url, author, real_f


def download_oga_zip(slug_path: str, extract_dir: str) -> Tuple[str, str, str, List[str]]:
    page_url, author, files = verify_and_inspect_oga_cc0(slug_path)
    zips = [f for f in files if f.lower().endswith(".zip")]
    if not zips:
        raise RuntimeError(f"No .zip file on OGA page {page_url}: {files}")
    zip_url = zips[0]
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", slug_path.strip("/"))
    zip_path = os.path.join(extract_dir, f"oga_{safe}.zip")
    http_download_file(zip_url, zip_path, timeout=45)
    out_sub = os.path.join(extract_dir, f"oga_{safe}")
    os.makedirs(out_sub, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_sub)
    audio_files = []
    for root, _, fns in os.walk(out_sub):
        for fn in sorted(fns):
            if fn.lower().endswith((".ogg", ".wav", ".mp3", ".flac")):
                audio_files.append(os.path.join(root, fn))
    print(f"  [OGA CC0] {slug_path} ({author}): {len(audio_files)} audio files extracted", flush=True)
    return page_url, zip_url, author, audio_files


def fetch_freesound_cc0_by_id(sound_id: str, tmp_dir: str) -> dict:
    """Verify CC0-1.0 on Freesound page and download bounded-size (< 4.5 MB) preview (-hq.ogg -> -lq.ogg)."""
    time.sleep(0.95)
    raw, final_url, _ = http_get_bytes(f"https://freesound.org/s/{sound_id}/", timeout=12, max_bytes=1_500_000)
    html = raw.decode("utf-8", errors="replace")
    if "creativecommons.org/publicdomain/zero/1.0" not in html:
        raise RuntimeError(f"Freesound ID {sound_id} ({final_url}) is NOT CC0-1.0!")
    tm = re.search(r"<title>([^<]+)</title>", html)
    title_raw = tm.group(1).strip() if tm else f"Freesound {sound_id}"
    am = re.search(r"/people/([^/]+)/sounds/", final_url)
    author = urllib.parse.unquote(am.group(1)) if am else "Freesound CC0 Author"
    pm = re.search(r'https://cdn\.freesound\.org/previews/(\d+)/(\d+)_(\d+)-(?:hq|lq)\.(?:ogg|mp3)', html)
    if not pm:
        raise RuntimeError(f"No preview CDN URL found on Freesound page {final_url}")
    fld, sid, uid = pm.group(1), pm.group(2), pm.group(3)

    # Try -hq.ogg first under 4.5 MB cap, then fallback to -lq.ogg (still clean 64-96 kbps OGG)
    attempts = [
        (f"https://cdn.freesound.org/previews/{fld}/{sid}_{uid}-hq.ogg", ".ogg"),
        (f"https://cdn.freesound.org/previews/{fld}/{sid}_{uid}-lq.ogg", ".ogg"),
        (f"https://cdn.freesound.org/previews/{fld}/{sid}_{uid}-hq.mp3", ".mp3"),
    ]
    last_e = None
    for url_try, ext in attempts:
        dst = os.path.join(tmp_dir, f"fs_{sound_id}{ext}")
        try:
            http_download_file(url_try, dst, timeout=12, max_bytes=MAX_SFX_BYTES)
            return {
                "local_path": dst,
                "source_url": url_try,
                "source_page_url": final_url,
                "author": author,
                "title": title_raw,
                "license": "CC0-1.0",
                "sound_id": sound_id,
            }
        except Exception as e:
            last_e = e
            continue
    raise RuntimeError(f"Freesound {sound_id} download failed/oversized: {last_e}")


def search_and_fetch_freesound_cc0(
    query: str,
    tmp_dir: str,
    exclude_ids: Optional[set] = None,
    min_dur_s: float = 0.05,
    max_dur_filter_s: int = 12,
) -> dict:
    """Serially search Freesound strict CC0 WITH duration filter so huge recordings are never fetched."""
    exclude_ids = exclude_ids or set()
    time.sleep(1.0)
    flt = f'license:"Creative Commons 0" duration:[0.05 TO {max_dur_filter_s}]'
    u = (
        f"https://freesound.org/search/?q={urllib.parse.quote(query)}"
        f"&f={urllib.parse.quote(flt)}&s=num_downloads+desc"
    )
    raw, _, _ = http_get_bytes(u, timeout=12, max_bytes=1_500_000)
    html = raw.decode("utf-8", errors="replace")
    players = list(dict.fromkeys(
        re.findall(r'https://cdn\.freesound\.org/previews/(\d+)/(\d+)_(\d+)-lq\.ogg', html)
    ))
    candidates = [p for p in players if p[1] not in exclude_ids]
    if not candidates:
        raise RuntimeError(f"No short Freesound CC0 candidates found for query '{query}'")

    for _, sid, _ in candidates[:5]:
        try:
            info = fetch_freesound_cc0_by_id(sid, tmp_dir)
            dur = ffprobe_duration(info["local_path"])
            if min_dur_s <= dur <= max(18.0, float(max_dur_filter_s) + 4.0):
                print(f"  [Freesound CC0] '{query}' -> ID {sid} by {info['author']} ({dur:.2f}s)", flush=True)
                return info
        except Exception as e:
            print(f"    [skip FS {sid}] {e}", flush=True)
    raise RuntimeError(f"Could not fetch valid bounded Freesound CC0 sound for '{query}'")


def pick_file(files: List[str], patterns: List[str], used: Optional[set] = None) -> str:
    used = used if used is not None else set()
    for pat in patterns:
        pat_l = pat.lower()
        for f in files:
            if pat_l in os.path.basename(f).lower() and f not in used:
                used.add(f)
                return f
    for pat in patterns:
        pat_l = pat.lower()
        for f in files:
            if pat_l in f.lower() and f not in used:
                used.add(f)
                return f
    for f in files:
        if f not in used:
            used.add(f)
            return f
    return files[0]


def ffprobe_info(path: str) -> dict:
    cmd = [
        FFPROBE_BIN, "-v", "error",
        "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_sample:format=duration,size",
        "-of", "json",
        path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def ffprobe_duration(path: str) -> float:
    info = ffprobe_info(path)
    return float(info.get("format", {}).get("duration", 0.0) or 0.0)


# ===========================================================================
# CURATION PIPELINE (RESUMABLE + 14 BGM + 52 SFX = 66 VERIFIED REAL ASSETS)
# ===========================================================================
# Verified metadata for already-fetched assets so reuse mode skips redundant HTTP requests cleanly!
VERIFIED_FREESOUND_META = {
    "610676": ("LiftPizzas", "https://freesound.org/people/LiftPizzas/sounds/610676/", "https://cdn.freesound.org/previews/610/610676_8236910-hq.ogg", "Scratch 4x.wav"),
    "867087": ("CHallSmith", "https://freesound.org/people/CHallSmith/sounds/867087/", "https://freesound.org/s/867087/", "Vinyl Scratch (CC0)"),
    "255111": ("rhapsodize", "https://freesound.org/people/rhapsodize/sounds/255111/", "https://freesound.org/s/255111/", "Cinematic Boom (CC0)"),
    "731261": ("sdroliasnick", "https://freesound.org/people/sdroliasnick/sounds/731261/", "https://freesound.org/s/731261/", "Cartoon Boing (CC0)"),
    "510496": ("Slanted", "https://freesound.org/people/Slanted/sounds/510496/", "https://freesound.org/s/510496/", "Spring Boing (CC0)"),
    "609936": ("WannyManny", "https://freesound.org/people/WannyManny/sounds/609936/", "https://freesound.org/s/609936/", "Cartoon Slip (CC0)"),
    "517634": ("SamuelGremaud", "https://freesound.org/people/SamuelGremaud/sounds/517634/", "https://cdn.freesound.org/previews/517/517634_8031303-hq.ogg", "Slide Whistle (CC0)"),
    "175409": ("kirbydx", "https://freesound.org/people/kirbydx/sounds/175409/", "https://cdn.freesound.org/previews/175/175409_1326576-hq.ogg", "Sad Trombone (CC0)"),
    "369873": ("SpliceSound", "https://freesound.org/people/SpliceSound/sounds/369873/", "https://cdn.freesound.org/previews/369/369873_1480854-hq.ogg", "Sad Trombone Alt (CC0)"),
    "26349":  ("Streety", "https://freesound.org/people/Streety/sounds/26349/", "https://cdn.freesound.org/previews/26/26349_56897-hq.ogg", "Party Popper (CC0)"),
}


def curate_all() -> dict:
    t0 = time.time()
    os.makedirs(BGM_ROOT, exist_ok=True)
    os.makedirs(SFX_ROOT, exist_ok=True)

    entries: List[dict] = []
    reused_count = 0

    with tempfile.TemporaryDirectory(prefix="kiro_audio_stage_") as stage:
        print("=== PHASE 1/4: Checking / Downloading 14 Real Instrumental BGM Tracks ===", flush=True)

        # A. 7 CC0-1.0 real instrumental BGM tracks from OpenGameArt
        oga_bgm_specs = [
            ("hook_tension", "cc0_battle_theme_tension.wav", "/content/battle-theme-a", "battleThemeA.mp3", "cynicmusic", "https://opengameart.org/sites/default/files/battleThemeA.mp3", "Staccato orchestral strings & agile percussion hook"),
            ("comedy_quirky", "cc0_acoustic_comedy.wav", "/content/comedy-funny-background-song", "acoustic_comedy.mp3", "Almitory", "https://opengameart.org/sites/default/files/acoustic_comedy.mp3", "Playful acoustic comedy storytime bed"),
            ("cafe_cozy", "cc0_chill_lofi_cafe.wav", "/content/chill-lofi-inspired", "ChillLofiR.mp3", "omfgdude", "https://opengameart.org/sites/default/files/ChillLofiR.mp3", "Warm chill lo-fi hangout beat"),
            ("cafe_cozy", "cc0_rpg_town_cozy.wav", "/content/town-theme-rpg", "TownTheme.mp3", "cynicmusic", "https://opengameart.org/sites/default/files/TownTheme.mp3", "Cozy RPG harbor town acoustic orchestra"),
            ("sad_fail", "cc0_somber_piano_snowfall.wav", "/content/snowfall", "07%20Snowfall_1.ogg", "Kistol", "https://opengameart.org/sites/default/files/07%20Snowfall_1.ogg", "Melancholic piano & strings fail/sadness bed"),
            ("epic_battle", "cc0_symphonic_boss_battle.wav", "/content/boss-battle-2-symphonic-metal", "boss_battle_%232_metal_preview.mp3", "nene", "https://opengameart.org/sites/default/files/boss_battle_%232_metal_preview.mp3", "Symphonic rock/metal anime boss battle"),
            ("victory_outro", "cc0_heroic_victory_theme.wav", "/content/the-field-of-dreams", "the_field_of_dreams.mp3", "pauliuw", "https://opengameart.org/sites/default/files/the_field_of_dreams.mp3", "Uplifting heroic victory & celebration theme"),
        ]
        for cat, fname, oga_path, needle, author_def, url_def, desc in oga_bgm_specs:
            dst_wav = os.path.join(BGM_ROOT, cat, fname)
            page_url = f"https://opengameart.org{oga_path}"
            if wav_exists_valid(dst_wav):
                reused_count += 1
                author, src_url = author_def, url_def
                print(f"  [REUSE BGM CC0] {cat}/{fname}", flush=True)
            else:
                page_url, author, files = verify_and_inspect_oga_cc0(oga_path)
                cand = [f for f in files if needle.lower() in f.lower()]
                src_url = cand[0] if cand else files[0]
                ext = os.path.splitext(urllib.parse.urlparse(src_url).path)[1] or ".mp3"
                tmp_f = os.path.join(stage, f"bgm_{fname}{ext}")
                http_download_file(src_url, tmp_f, timeout=45)
                st = process_and_save_bgm(tmp_f, dst_wav, min_duration_s=60.0)
                print(f"  [BGM CC0] {cat}/{fname} | {st['duration_s']:.1f}s | peak={st['peak_dbfs']} dBFS | by {author}", flush=True)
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
                "monetization_note": "100% CC0 1.0 Public Domain (OpenGameArt verified). Monetizable en YouTube sin atribución ni Content ID.",
            })

        # B. 7 CC-BY-4.0 iconic Roblox Storytime BGM tracks from Incompetech (Kevin MacLeod)
        km_bgm_specs = [
            ("hook_tension", "km_sneaky_snitch.wav", "Sneaky Snitch.mp3", "Sneaky Snitch", "Mischievous staccato oboe & strings storytime hook"),
            ("comedy_quirky", "km_monkeys_spinning_monkeys.wav", "Monkeys Spinning Monkeys.mp3", "Monkeys Spinning Monkeys", "Iconic playful pizzicato strings & flutes comedy"),
            ("comedy_quirky", "km_scheming_weasel_fast.wav", "Scheming Weasel faster.mp3", "Scheming Weasel (faster version)", "Fast mischievous woodwinds & glockenspiel plotting theme"),
            ("cafe_cozy", "km_jazz_brunch.wav", "Jazz Brunch.mp3", "Jazz Brunch", "Warm acoustic/electric jazz cafe groove"),
            ("sad_fail", "km_sad_trio.wav", "Sad Trio.mp3", "Sad Trio", "Comedic-tragic piano, cello & English horn fail theme"),
            ("epic_battle", "km_volatile_reaction.wav", "Volatile Reaction.mp3", "Volatile Reaction", "Full orchestral brass, strings & heavy percussion boss clash"),
            ("victory_outro", "km_carefree_outro.wav", "Carefree.mp3", "Carefree", "Bright energetic ukulele, marimba & glockenspiel YouTuber outro"),
        ]
        need_km = any(not wav_exists_valid(os.path.join(BGM_ROOT, c, f)) for c, f, _, _, _ in km_bgm_specs)
        km_catalog = {}
        if need_km:
            km_raw, _, _ = http_get_bytes("https://incompetech.com/music/royalty-free/pieces.json", timeout=20)
            km_catalog = {p["filename"]: p for p in json.loads(km_raw.decode("utf-8", errors="replace"))}

        for cat, fname, km_file, title_def, desc in km_bgm_specs:
            dst_wav = os.path.join(BGM_ROOT, cat, fname)
            title = km_catalog.get(km_file, {}).get("title", title_def)
            src_url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(km_file)
            if wav_exists_valid(dst_wav):
                reused_count += 1
                print(f"  [REUSE BGM KM] {cat}/{fname} ('{title}')", flush=True)
            else:
                tmp_f = os.path.join(stage, f"km_{fname}.mp3")
                http_download_file(src_url, tmp_f, timeout=45)
                st = process_and_save_bgm(tmp_f, dst_wav, min_duration_s=60.0)
                print(f"  [BGM KM CC-BY-4.0] {cat}/{fname} | {st['duration_s']:.1f}s | peak={st['peak_dbfs']} dBFS | '{title}'", flush=True)
            credit_line = (
                f'"{title}" Kevin MacLeod (incompetech.com)\n'
                f"Licensed under Creative Commons: By Attribution 4.0 License\n"
                f"http://creativecommons.org/licenses/by/4.0/"
            )
            entries.append({
                "id": os.path.splitext(fname)[0],
                "rel_path": f"bgm/{cat}/{fname}",
                "kind": "bgm",
                "category": cat,
                "description": desc,
                "title": title,
                "author": "Kevin MacLeod (incompetech.com)",
                "license": "CC-BY-4.0",
                "attribution_required": True,
                "attribution_text": credit_line,
                "source_url": src_url,
                "source_page_url": "https://incompetech.com/music/royalty-free/music.html",
                "monetization_note": "CC BY 4.0 oficial de Kevin MacLeod (Incompetech). 100% monetizable en YouTube pegando el crédito de CREDITOS_DESCRIPCION_YOUTUBE.txt en la descripción.",
            })

        print("\n=== PHASE 2/4 & 3/4: Lazy-Fetching Packs & Curating 52 Real CC0-1.0 SFX ===", flush=True)
        kenney_cache: Dict[str, Tuple[str, str, List[str]]] = {}
        oga_zip_cache: Dict[str, Tuple[str, str, str, List[str]]] = {}
        oga_single_cache: Dict[str, Tuple[str, str, str, str]] = {}
        used_files: set = set()
        used_fs_ids: set = set(VERIFIED_FREESOUND_META.keys())

        OGA_ZIP_SPECS = {
            "swishes": ("/content/swishes-sound-pack", "artisticdude", "https://opengameart.org/sites/default/files/swishes.zip"),
            "rpg": ("/content/rpg-sound-pack", "artisticdude", "https://opengameart.org/sites/default/files/rpg_sound_pack.zip"),
            "steps": ("/content/different-steps-on-wood-stone-leaves-gravel-and-mud", "TinyWorlds", "https://opengameart.org/sites/default/files/%5Bkdd%5DDifferentSteps_0.zip"),
            "pops": ("/content/3-pop-sounds", "wubitog", "https://opengameart.org/sites/default/files/3pops.zip"),
        }
        OGA_SINGLE_SPECS = {
            "wind1": ("/content/wind1", "wind1.wav", "Luke.RUSTLTD", "https://opengameart.org/sites/default/files/wind1.wav"),
            "charge": ("/content/electricity-game-sound-pack", "charge.wav", "faxcorp", "https://opengameart.org/sites/default/files/charge.wav"),
            "chargestart": ("/content/electricity-game-sound-pack", "chargestart.wav", "faxcorp", "https://opengameart.org/sites/default/files/chargestart.wav"),
            "electricspell": ("/content/spell-sounds", "electricspell.ogg", "HaelDB", "https://opengameart.org/sites/default/files/electricspell.ogg"),
            "healing": ("/content/spell-sounds", "healing.ogg", "HaelDB", "https://opengameart.org/sites/default/files/healing.ogg"),
            "teleport": ("/content/spell-sounds", "teleport.ogg", "HaelDB", "https://opengameart.org/sites/default/files/teleport.ogg"),
            "crowd_shouting": ("/content/crowd-shoutingspeaking-ambience", "crowd_shouting.ogg", "StarNinjas", "https://opengameart.org/sites/default/files/crowd_shouting.ogg"),
            "applause_hall": ("/content/applause-in-a-large-hall-or-church", "applause-clapping-church-crowd-immersive.wav", "eXpl0it3r", "https://opengameart.org/sites/default/files/applause-clapping-church-crowd-immersive.wav"),
        }

        def get_kenney(slug: str) -> Tuple[str, str, List[str]]:
            if slug not in kenney_cache:
                kenney_cache[slug] = download_kenney_pack(slug, stage)
            return kenney_cache[slug]

        def get_oga_zip(zkey: str) -> Tuple[str, str, str, List[str]]:
            if zkey not in oga_zip_cache:
                slug_path, _, _ = OGA_ZIP_SPECS[zkey]
                oga_zip_cache[zkey] = download_oga_zip(slug_path, stage)
            return oga_zip_cache[zkey]

        def get_oga_single(skey: str) -> Tuple[str, str, str, str]:
            if skey not in oga_single_cache:
                slug_path, needle, _, _ = OGA_SINGLE_SPECS[skey]
                page_url, author, files = verify_and_inspect_oga_cc0(slug_path)
                cand = [f for f in files if needle.lower() in f.lower()]
                src_url = cand[0] if cand else files[0]
                ext = os.path.splitext(urllib.parse.urlparse(src_url).path)[1] or ".wav"
                loc = os.path.join(stage, f"oga_single_{skey}{ext}")
                http_download_file(src_url, loc, timeout=30)
                oga_single_cache[skey] = (page_url, src_url, author, loc)
                print(f"  [OGA Single CC0] {skey} ({author})", flush=True)
            return oga_single_cache[skey]

        def record_entry(cat: str, fname: str, desc: str, author: str, source_url: str, source_page_url: str, title: str) -> None:
            entries.append({
                "id": os.path.splitext(fname)[0],
                "rel_path": f"sfx/{cat}/{fname}",
                "kind": "sfx",
                "category": cat,
                "description": desc,
                "title": title,
                "author": author,
                "license": "CC0-1.0",
                "attribution_required": False,
                "attribution_text": "",
                "source_url": source_url,
                "source_page_url": source_page_url,
                "monetization_note": "100% CC0 1.0 Public Domain. Monetizable en YouTube sin atribución ni Content ID.",
            })

        def add_from_kenney(cat: str, fname: str, pack_slug: str, pats: List[str], desc: str, max_dur: float = 2.0):
            nonlocal reused_count
            dst = os.path.join(SFX_ROOT, cat, fname)
            page_url = f"https://kenney.nl/assets/{pack_slug}"
            if wav_exists_valid(dst):
                reused_count += 1
                print(f"  [REUSE SFX] {cat}/{fname}", flush=True)
                record_entry(cat, fname, desc, "Kenney.nl", f"{page_url}#{pats[0]}", page_url, pats[0])
                return
            page_url, zip_url, files = get_kenney(pack_slug)
            chosen = pick_file(files, pats, used_files)
            inner = os.path.basename(chosen)
            st = process_and_save_sfx(chosen, dst, max_duration_s=max_dur)
            print(f"  [SFX CC0] {cat}/{fname:30s} | {st['duration_s']:5.2f}s | peak={st['peak_dbfs']:6.2f} | Kenney.nl ({inner})", flush=True)
            record_entry(cat, fname, desc, "Kenney.nl", f"{zip_url}#{inner}", page_url, inner)

        def add_from_oga_zip(cat: str, fname: str, zkey: str, pats: List[str], desc: str, max_dur: float = 2.5):
            nonlocal reused_count
            dst = os.path.join(SFX_ROOT, cat, fname)
            slug_path, author_def, url_def = OGA_ZIP_SPECS[zkey]
            page_url = f"https://opengameart.org{slug_path}"
            if wav_exists_valid(dst):
                reused_count += 1
                print(f"  [REUSE SFX] {cat}/{fname}", flush=True)
                record_entry(cat, fname, desc, author_def, f"{url_def}#{pats[0]}", page_url, pats[0])
                return
            page_url, zip_url, author, files = get_oga_zip(zkey)
            chosen = pick_file(files, pats, used_files)
            inner = os.path.basename(chosen)
            st = process_and_save_sfx(chosen, dst, max_duration_s=max_dur)
            print(f"  [SFX CC0] {cat}/{fname:30s} | {st['duration_s']:5.2f}s | peak={st['peak_dbfs']:6.2f} | {author} ({inner})", flush=True)
            record_entry(cat, fname, desc, author, f"{zip_url}#{inner}", page_url, inner)

        def add_from_oga_single(cat: str, fname: str, skey: str, desc: str, max_dur: float = 3.5, ambient: bool = False):
            nonlocal reused_count
            dst = os.path.join(SFX_ROOT, cat, fname)
            slug_path, needle, author_def, url_def = OGA_SINGLE_SPECS[skey]
            page_url = f"https://opengameart.org{slug_path}"
            if wav_exists_valid(dst):
                reused_count += 1
                print(f"  [REUSE SFX] {cat}/{fname}", flush=True)
                record_entry(cat, fname, desc, author_def, url_def, page_url, needle)
                return
            page_url, src_url, author, loc = get_oga_single(skey)
            st = process_and_save_sfx(loc, dst, max_duration_s=max_dur, ambient_slice=ambient)
            print(f"  [SFX CC0] {cat}/{fname:30s} | {st['duration_s']:5.2f}s | peak={st['peak_dbfs']:6.2f} | {author}", flush=True)
            record_entry(cat, fname, desc, author, src_url, page_url, os.path.basename(src_url))

        def add_from_fs_id(cat: str, fname: str, sound_id: str, desc: str, max_dur: float = 3.2, ambient: bool = False):
            nonlocal reused_count
            dst = os.path.join(SFX_ROOT, cat, fname)
            if wav_exists_valid(dst) and sound_id in VERIFIED_FREESOUND_META:
                reused_count += 1
                author, page_u, src_u, title = VERIFIED_FREESOUND_META[sound_id]
                print(f"  [REUSE SFX] {cat}/{fname} (FS {sound_id} by {author})", flush=True)
                record_entry(cat, fname, desc, author, src_u, page_u, title)
                return
            info = fetch_freesound_cc0_by_id(sound_id, stage)
            used_fs_ids.add(sound_id)
            st = process_and_save_sfx(info["local_path"], dst, max_duration_s=max_dur, ambient_slice=ambient)
            print(f"  [SFX CC0] {cat}/{fname:30s} | {st['duration_s']:5.2f}s | peak={st['peak_dbfs']:6.2f} | {info['author']}", flush=True)
            record_entry(cat, fname, desc, info["author"], info["source_url"], info["source_page_url"], info["title"])

        def add_from_fs_query_with_fallback(
            cat: str,
            fname: str,
            queries: List[str],
            desc: str,
            max_dur: float = 3.2,
            ambient: bool = False,
            max_dur_filter_s: int = 10,
            fallback_fn=None,
        ):
            nonlocal reused_count
            dst = os.path.join(SFX_ROOT, cat, fname)
            if wav_exists_valid(dst):
                reused_count += 1
                print(f"  [REUSE SFX] {cat}/{fname}", flush=True)
                record_entry(cat, fname, desc, "Freesound CC0 Author", "https://freesound.org/", "https://freesound.org/", fname)
                return
            for q in queries:
                try:
                    info = search_and_fetch_freesound_cc0(
                        q, stage, exclude_ids=used_fs_ids, max_dur_filter_s=max_dur_filter_s
                    )
                    used_fs_ids.add(info["sound_id"])
                    st = process_and_save_sfx(info["local_path"], dst, max_duration_s=max_dur, ambient_slice=ambient)
                    print(f"  [SFX CC0] {cat}/{fname:30s} | {st['duration_s']:5.2f}s | peak={st['peak_dbfs']:6.2f} | {info['author']}", flush=True)
                    record_entry(cat, fname, desc, info["author"], info["source_url"], info["source_page_url"], info["title"])
                    return
                except Exception as e:
                    print(f"  [FS fallback check] '{q}' failed ({e})", flush=True)
            if fallback_fn is not None:
                fallback_fn()
            else:
                raise RuntimeError(f"All queries failed for {cat}/{fname}: {queries}")

        # ---- 1. transitions_ui/ (14 real CC0 SFX incl. camera_shutter + suspense_riser) ----
        add_from_oga_zip("transitions_ui", "whoosh_fast_01.wav", "swishes", ["swish-1", "swish_1", "swish1"], "Fast transition air whoosh #1", max_dur=1.2)
        add_from_oga_zip("transitions_ui", "whoosh_fast_02.wav", "swishes", ["swish-2", "swish_2", "swish2"], "Fast transition air whoosh #2", max_dur=1.2)
        add_from_oga_zip("transitions_ui", "whoosh_heavy_01.wav", "swishes", ["swish-9", "swish-10", "swish-11", "swish-8"], "Heavy low transition whoosh", max_dur=1.6)
        add_from_oga_zip("transitions_ui", "whoosh_whip_pan.wav", "swishes", ["swish-4", "swish-5", "swish-3"], "Snappy whip-pan camera whoosh", max_dur=1.0)
        add_from_oga_zip("transitions_ui", "ui_pop_clean.wav", "pops", ["pop1", "pop_1", "pop"], "Clean pop for UI/subtitle entry", max_dur=0.8)
        add_from_oga_zip("transitions_ui", "ui_pop_bubble.wav", "pops", ["pop2", "pop_2", "pop"], "Bubbly pop for sticker/callout", max_dur=0.8)
        add_from_oga_zip("transitions_ui", "ui_pop_soft.wav", "pops", ["pop3", "pop_3", "pop"], "Soft UI bubble pop", max_dur=0.8)
        add_from_kenney("transitions_ui", "ui_roblox_click.wav", "interface-sounds", ["click_001", "click_002", "select_001"], "Crisp tactile Roblox UI button click", max_dur=0.6)
        add_from_kenney("transitions_ui", "ui_button_tap.wav", "ui-audio", ["click2", "click1", "switch"], "Secondary tactile UI tap", max_dur=0.6)
        add_from_kenney("transitions_ui", "ui_switch_tick.wav", "interface-sounds", ["tick_001", "switch_002", "pluck_001"], "Subtle card/hover UI tick", max_dur=0.6)
        add_from_kenney("transitions_ui", "ui_admin_alert.wav", "interface-sounds", ["error_006", "confirmation_002", "bong_001"], "Server admin patch alert notification chime", max_dur=1.4)
        add_from_kenney("transitions_ui", "ui_wheel_tick.wav", "casino-audio", ["chiplay1", "chipscollide1", "cardslide1"], "Physical roulette/rank wheel peg tick", max_dur=0.5)
        add_from_fs_query_with_fallback(
            "transitions_ui", "camera_shutter.wav",
            ["camera shutter click", "camera shutter"],
            "Crisp DSLR camera shutter snap for freeze-frame/zoom-in",
            max_dur=1.0, max_dur_filter_s=4,
            fallback_fn=lambda: add_from_kenney("transitions_ui", "camera_shutter.wav", "interface-sounds", ["switch_006", "click_004"], "Crisp shutter click (Kenney CC0)", max_dur=0.6),
        )
        add_from_fs_query_with_fallback(
            "transitions_ui", "suspense_riser.wav",
            ["cinematic riser", "whoosh riser", "tension riser"],
            "TikTok/anime suspense tension riser leading into impact",
            max_dur=2.8, max_dur_filter_s=8,
            fallback_fn=lambda: add_from_kenney("transitions_ui", "suspense_riser.wav", "sci-fi-sounds", ["forcefield_000", "thrusterfire_000"], "Sci-fi suspense riser (Kenney CC0)", max_dur=2.4),
        )

        # ---- 2. comedy_reactions/ (14 real CC0 SFX incl. cartoon_bonk) ----
        add_from_fs_id("comedy_reactions", "record_scratch_01.wav", "610676", "Real vinyl record scratch for comedy music stop", max_dur=1.4)
        add_from_fs_id("comedy_reactions", "record_scratch_02.wav", "867087", "Alternate vinyl turntable rip scratch", max_dur=1.4)
        add_from_fs_id("comedy_reactions", "comedy_sub_boom.wav", "255111", "Deep comedy sub-boom impact (CC0)", max_dur=2.4)
        add_from_kenney("comedy_reactions", "cinematic_impact_boom.wav", "sci-fi-sounds", ["explosioncrunch_000", "lowfrequency_explosion", "explosion"], "Heavy punchy low-end boom hit", max_dur=2.2)
        add_from_fs_id("comedy_reactions", "comedy_boing_elastic.wav", "731261", "Real elastic cartoon trampoline boing", max_dur=1.8)
        add_from_fs_id("comedy_reactions", "jelly_bounce_boing.wav", "510496", "Secondary rubber/jelly elastic bounce", max_dur=1.8)
        add_from_fs_id("comedy_reactions", "cartoon_slip_fall.wav", "609936", "Cartoon banana slip / comic launch", max_dur=2.0)
        add_from_fs_id("comedy_reactions", "sky_launch_whistle.wav", "517634", "Slide whistle sky-launch comedic flight", max_dur=2.4)
        add_from_fs_id("comedy_reactions", "sad_trombone_fail.wav", "175409", "Real brass sad trombone wah-wah fail", max_dur=3.6)
        add_from_fs_id("comedy_reactions", "comedy_fail_strings.wav", "369873", "Alternate sad trombone / fail reaction", max_dur=3.2)
        add_from_fs_query_with_fallback(
            "comedy_reactions", "comedy_crickets.wav",
            ["cricket chirp", "crickets"],
            "Awkward silence night crickets (short bounded CC0)",
            max_dur=3.2, ambient=True, max_dur_filter_s=10,
            fallback_fn=lambda: add_from_oga_single("comedy_reactions", "comedy_crickets.wav", "wind1", "Awkward silence night ambience", max_dur=3.2, ambient=True),
        )
        add_from_oga_single("comedy_reactions", "desolate_wind.wav", "wind1", "Desolate cold wind for Rank F/fail moments", max_dur=3.5, ambient=True)
        add_from_fs_query_with_fallback(
            "comedy_reactions", "eureka_ding.wav",
            ["bell ding", "service bell ding"],
            "Bright eureka idea bell ding",
            max_dur=2.0, max_dur_filter_s=6,
            fallback_fn=lambda: add_from_kenney("comedy_reactions", "eureka_ding.wav", "interface-sounds", ["confirmation_001", "bong_001"], "Bright eureka chime (Kenney CC0)", max_dur=1.5),
        )
        add_from_fs_query_with_fallback(
            "comedy_reactions", "cartoon_bonk.wav",
            ["cartoon bonk", "wood bonk", "coconut bonk"],
            "Classic TikTok/Roblox cartoon bonk comic hit",
            max_dur=1.0, max_dur_filter_s=4,
            fallback_fn=lambda: add_from_kenney("comedy_reactions", "cartoon_bonk.wav", "impact-sounds", ["impactwood_medium_000", "impactwood_heavy_000"], "Hollow cartoon wood bonk (Kenney CC0)", max_dur=0.8),
        )

        # ---- 3. combat_anime/ (13 real CC0 SFX incl. anime_shine) ----
        add_from_oga_zip("combat_anime", "sword_unsheathe.wav", "rpg", ["sword-unsheathe", "unsheathe"], "Metallic sword draw / unsheathe", max_dur=1.5)
        add_from_oga_zip("combat_anime", "sword_heavy_slash.wav", "rpg", ["swing.wav", "swing2", "swing"], "Heavy greatsword combat slash", max_dur=1.5)
        add_from_oga_zip("combat_anime", "sword_metal_clash.wav", "rpg", ["metal-small", "metal-ringing", "clash", "metal"], "Steel blade ring & metal clash", max_dur=1.8)
        add_from_oga_zip("combat_anime", "blade_cleave_whoosh.wav", "swishes", ["swish-12", "swish-13", "swish-7", "swish-6"], "Weighted air cleave blade whoosh", max_dur=1.5)
        add_from_oga_single("combat_anime", "energy_charge_up.wav", "charge", "Electric anime energy charge-up", max_dur=2.5)
        add_from_oga_single("combat_anime", "electric_arc_spark.wav", "chargestart", "High-voltage electric arc spark", max_dur=1.8)
        add_from_fs_query_with_fallback(
            "combat_anime", "thunder_lightning_strike.wav",
            ["lightning crack", "thunder clap"],
            "Real thunder & lightning strike crack",
            max_dur=2.8, max_dur_filter_s=10,
            fallback_fn=lambda: add_from_oga_single("combat_anime", "thunder_lightning_strike.wav", "electricspell", "Electric thunder burst (OGA CC0)", max_dur=2.4),
        )
        add_from_fs_query_with_fallback(
            "combat_anime", "ability_sub_drop.wav",
            ["bass drop", "sub drop"],
            "Deep cinematic sub-drop for signature ability",
            max_dur=2.2, max_dur_filter_s=8,
            fallback_fn=lambda: add_from_kenney("combat_anime", "ability_sub_drop.wav", "sci-fi-sounds", ["explosioncrunch_004", "lowfrequency_explosion_001"], "Deep ability sub-drop (Kenney CC0)", max_dur=2.2),
        )
        add_from_kenney("combat_anime", "heavy_body_impact.wav", "impact-sounds", ["impactpunch_heavy_000", "impactpunch_medium_000", "impactgeneric_light_000"], "Punchy physical anime body slam impact", max_dur=1.2)
        add_from_kenney("combat_anime", "anime_punch_slam.wav", "impact-sounds", ["impactpunch_heavy_001", "impactmining_000", "impactplate_heavy_000"], "Secondary heavy slam impact", max_dur=1.2)
        add_from_oga_single("combat_anime", "magic_explosion_burst.wav", "electricspell", "Magical anime burst & spell shockwave", max_dur=2.4)
        add_from_oga_single("combat_anime", "crystal_magic_hum.wav", "healing", "Shimmering crystalline magic resonance hum", max_dur=3.0)
        add_from_fs_query_with_fallback(
            "combat_anime", "anime_shine.wav",
            ["magic sparkle chime", "sparkle twinkle", "glint chime"],
            "Anime eye-glint / rare item shine sparkle",
            max_dur=2.2, max_dur_filter_s=6,
            fallback_fn=lambda: add_from_oga_single("combat_anime", "anime_shine.wav", "teleport", "Anime crystal shine shimmer (OGA CC0)", max_dur=2.0),
        )

        # ---- 4. foley_crowd/ (11 real CC0 SFX) ----
        add_from_oga_zip("foley_crowd", "step_stone_01.wav", "steps", ["stone01", "stone1", "stone"], "Real footstep on marble/stone #1", max_dur=0.6)
        add_from_oga_zip("foley_crowd", "step_stone_02.wav", "steps", ["stone02", "stone2", "stone"], "Real footstep on marble/stone #2", max_dur=0.6)
        add_from_oga_zip("foley_crowd", "step_wood_01.wav", "steps", ["wood01", "wood1", "wood"], "Real footstep on cafe wooden planks #1", max_dur=0.6)
        add_from_oga_zip("foley_crowd", "step_wood_02.wav", "steps", ["wood02", "wood2", "wood"], "Real footstep on cafe wooden planks #2", max_dur=0.6)
        add_from_kenney("foley_crowd", "cloth_rustle_01.wav", "rpg-audio", ["cloth1", "clothbelt"], "Quick jacket/sleeve cloth rustle #1", max_dur=0.8)
        add_from_kenney("foley_crowd", "cloth_rustle_02.wav", "rpg-audio", ["cloth2", "clothbelt2"], "Quick jacket/sleeve cloth rustle #2", max_dur=0.8)
        add_from_kenney("foley_crowd", "cape_swoosh_flap.wav", "rpg-audio", ["cloth3", "cloth4", "bookflip"], "Heroic cape / coat swoosh flap", max_dur=1.0)
        add_from_fs_query_with_fallback(
            "foley_crowd", "water_tear_splash.wav",
            ["water splash", "splash water"],
            "Real water splash for anime waterfall tears",
            max_dur=1.8, max_dur_filter_s=6,
            fallback_fn=lambda: add_from_oga_zip("foley_crowd", "water_tear_splash.wav", "rpg", ["slime", "bubble"], "Wet splash foley (OGA CC0)", max_dur=1.5),
        )
        add_from_oga_single("foley_crowd", "crowd_murmur_arena.wav", "crowd_shouting", "Arena / coliseo crowd murmur & excitement", max_dur=4.0, ambient=True)
        add_from_oga_single("foley_crowd", "crowd_stadium_cheer.wav", "applause_hall", "Immersive stadium crowd applause & ovation", max_dur=3.8, ambient=True)
        add_from_fs_id("foley_crowd", "confetti_party_pop.wav", "26349", "Real party popper / confetti cannon burst", max_dur=1.8)

    print("\n=== PHASE 4/4: Full Technical Audit (ffprobe + waveform/spectral) & Manifest ===", flush=True)
    manifest = audit_and_write_manifest(entries)
    write_youtube_credits(manifest)
    print(
        f"\n[CURATE DONE in {time.time() - t0:.1f}s] (reused={reused_count}) "
        f"BGM={manifest['summary']['bgm_count']} | SFX={manifest['summary']['sfx_count']} | "
        f"CC0={manifest['summary']['cc0_count']} | CC-BY-4.0={manifest['summary']['cc_by_count']} | "
        f"ALL AUDIT CHECKS PASSED!",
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
            errors.append(f"INVALID WAV HEADER: {item['rel_path']} ({hdr!r})")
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
        mono = 0.5 * (st[:, 0] + st[:, 1])
        n_fft = min(len(mono), 16384)
        spec = np.abs(np.fft.rfft(mono[:n_fft] * np.hanning(n_fft)))
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / SR)
        spec_e = float(np.sum(spec ** 2) + 1e-12)
        centroid_hz = float(np.sum(freqs * (spec ** 2)) / spec_e)

        min_d = 59.5 if item["kind"] == "bgm" else 0.03
        max_d = 600.0 if item["kind"] == "bgm" else 10.0
        if not (min_d <= dur_fp <= max_d):
            errors.append(f"BAD DURATION {item['rel_path']}: {dur_fp:.3f}s (expected {min_d}..{max_d})")
        if _lin_to_db(rms) < -48.0:
            errors.append(f"SILENT/TOO QUIET {item['rel_path']}: rms={_lin_to_db(rms):.2f} dBFS")
        if clip_frac > 0.001:
            errors.append(f"CLIPPING DETECTED {item['rel_path']}: {clip_frac * 100:.3f}% >= 0.999")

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
    cc0_items = [x for x in audited if x["license"] == "CC0-1.0"]
    ccby_items = [x for x in audited if x["license"] == "CC-BY-4.0"]

    manifest = {
        "schema_version": "1.0",
        "format_standard": "WAV PCM 16-bit signed stereo @ 48,000 Hz",
        "zero_synthesis_policy": True,
        "summary": {
            "total_assets": len(audited),
            "bgm_count": len(bgm_items),
            "sfx_count": len(sfx_items),
            "cc0_count": len(cc0_items),
            "cc_by_count": len(ccby_items),
            "bgm_categories": sorted(list({x["category"] for x in bgm_items})),
            "sfx_categories": sorted(list({x["category"] for x in sfx_items})),
        },
        "assets": audited,
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"  Wrote verified manifest: {MANIFEST_PATH} ({len(audited)} assets)", flush=True)
    return manifest


def write_youtube_credits(manifest: dict) -> None:
    ccby = [a for a in manifest["assets"] if a.get("attribution_required")]
    cc0 = [a for a in manifest["assets"] if not a.get("attribution_required")]
    titles_joined = ", ".join(f'"{a["title"]}"' for a in ccby)

    lines = [
        "========================================================================",
        "CRÉDITOS DE MÚSICA PARA DESCRIPCIÓN DE YOUTUBE — CANAL KIRO BLOX",
        "========================================================================",
        "",
        "NOTA DE MONETIZACIÓN SEGURA (100% LIBRE DE CONTENT ID):",
        f"- Pistas y efectos CC0 1.0 Public Domain ({len(cc0)} archivos: todas las",
        "  pistas `bgm/*/cc0_*.wav` y el 100% de `sfx/*/*.wav`): NO requieren",
        "  atribución obligatoria y son 100% monetizables sin reclamos.",
        f"- Pistas CC BY 4.0 de Kevin MacLeod ({len(ccby)} pistas `bgm/*/km_*.wav`):",
        "  100% monetizables en YouTube pegando el bloque de crédito oficial de",
        "  las canciones usadas en la descripción del video.",
        "",
        "------------------------------------------------------------------------",
        "1) BLOQUE COMPACTO (si usaste varias pistas de Kevin MacLeod en el video):",
        "------------------------------------------------------------------------",
        f"Music: {titles_joined} by Kevin MacLeod (incompetech.com)",
        "Licensed under Creative Commons: By Attribution 4.0 License",
        "http://creativecommons.org/licenses/by/4.0/",
        "",
        "------------------------------------------------------------------------",
        "2) BLOQUES INDIVIDUALES (copia solo las pistas usadas en tu episodio):",
        "------------------------------------------------------------------------",
    ]
    for a in ccby:
        lines.append(f"[{a['category']}] {a['id']} ({a['rel_path']}):")
        lines.append(a["attribution_text"])
        lines.append("")

    with open(CREDITS_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"  Wrote YouTube credits file: {CREDITS_PATH}", flush=True)


def run_audit_only() -> dict:
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        old = json.load(f)
    return audit_and_write_manifest(old["assets"])


if __name__ == "__main__":
    if "--audit-only" in sys.argv:
        run_audit_only()
    else:
        curate_all()
