"""
Motor Roblox Studio — Real-Audio & Atmospheric Mood-Bed Studio Mixer (`audio_library/studio_mixer.py`).

Kiro Blox V10+ Atmospheric Anti-Slop Standard:
  - Uses ONLY immersive, non-mainstream atmospheric mood beds (`ambient_tension`, `ambient_intrigue`,
    `ambient_lofi_cozy`, `ambient_melancholy`, `climax_hybrid`, `outro_chill_groove`) generated with
    Vertex AI Lyria (`lyria-002` / `lyria-3-pro-preview`) or verified CC0-1.0 indie/ambient recordings.
  - Explicitly rejects burned-out YouTube/TikTok cliché tracks (Kevin MacLeod circus/ukulele clichés,
    shrill MIDI brass).
  - Supports pre-mix auto-provisioning (`audit_and_provision_script_audio`): checks script cues
    against `manifest.json` and auto-generates missing ambient moods via Vertex AI Lyria (ZERO NumPy synthesis).
  - Applies equal-power musical crossfades, razor-sharp editorial comedy hard-cuts (exact 0.0 BGM silence
    + real vinyl record scratch), dynamic vocal-pocket EQ (250 Hz - 3.8 kHz), look-ahead sidechain ducking,
    and 2-pass linear EBU R128 mastering (-14.5 LUFS, True Peak <= -1.5 dBFS).
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.signal import butter, lfilter, resample_poly, sosfilt

LIB_ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE_ROOT = os.path.dirname(LIB_ROOT)
MANIFEST_PATH = os.path.join(LIB_ROOT, "manifest.json")

DEMO_V2_ROOT = os.path.join(WORKSPACE_ROOT, "demo_1min_v2")
DEMO_V6_DIR = os.path.join(DEMO_V2_ROOT, "v6")
for _p in (LIB_ROOT, WORKSPACE_ROOT, DEMO_V2_ROOT, DEMO_V6_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from demo_1min_v2.v6.contracts_v6 import BLOCK_TIMINGS, SFXEvent, TOTAL_DURATION
except ImportError:
    from contracts_v6 import BLOCK_TIMINGS, SFXEvent, TOTAL_DURATION  # type: ignore

SR: int = 48000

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

# Retired/banned YouTube/TikTok mainstream cliché tracks (NEVER allow in Kiro Blox episodes!)
BANNED_CLICHE_BGM_IDS = {
    "km_monkeys_spinning_monkeys",
    "km_sneaky_snitch",
    "km_scheming_weasel_fast",
    "km_carefree_outro",
    "km_jazz_brunch",
    "km_sad_trio",
    "km_volatile_reaction",
}

# Backward-compatible mapping from legacy category names -> V10 atmospheric mood-bed categories
LEGACY_BGM_CATEGORY_ALIAS: Dict[str, str] = {
    "hook_tension": "ambient_tension",
    "comedy_quirky": "ambient_intrigue",
    "cafe_cozy": "ambient_lofi_cozy",
    "sad_fail": "ambient_melancholy",
    "epic_battle": "climax_hybrid",
    "victory_outro": "outro_chill_groove",
}


# ===========================================================================
# DATA STRUCTURES
# ===========================================================================
@dataclass
class BGMSegment:
    t_start: float
    t_end: float
    track_or_category: str         # e.g. "lyria_dark_tension_pulse" or "ambient_tension"
    gain_db: float = 0.0
    offset_s: float = 0.0
    fade_in_s: float = 0.65
    fade_out_s: float = 0.65
    label: str = ""


@dataclass
class ComedyStop:
    t_stop: float
    t_resume: float
    stop_ramp_ms: float = 16.0
    resume_ramp_ms: float = 8.0


# ===========================================================================
# AUDIO I/O & STUDIO DSP PRIMITIVES (MIXING ONLY — ZERO SYNTHESIS)
# ===========================================================================
def read_wav_mono(path: str) -> np.ndarray:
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


def read_wav_stereo(path: str) -> np.ndarray:
    with wave.open(path, "rb") as w:
        sr_in = w.getframerate()
        nch = w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if nch == 1:
        st = np.stack([raw, raw], axis=1)
    else:
        st = raw.reshape(-1, nch)[:, :2]
    if sr_in != SR:
        g = math.gcd(SR, sr_in)
        L = resample_poly(st[:, 0], SR // g, sr_in // g).astype(np.float32)
        R = resample_poly(st[:, 1], SR // g, sr_in // g).astype(np.float32)
        st = np.stack([L, R], axis=1)
    return st.astype(np.float32)


def write_wav_stereo(path: str, stereo_f32: np.ndarray) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clipped = np.clip(stereo_f32, -0.9999, 0.9999)
    pcm = np.round(clipped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def _sos_lp(sig: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    sos = butter(order, max(25.0, min(SR * 0.48, fc)), btype="lowpass", fs=SR, output="sos")
    return sosfilt(sos, sig.astype(np.float64)).astype(np.float32)


def _sos_hp(sig: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    sos = butter(order, max(15.0, min(SR * 0.46, fc)), btype="highpass", fs=SR, output="sos")
    return sosfilt(sos, sig.astype(np.float64)).astype(np.float32)


def _peaking_eq(sig: np.ndarray, f0: float, gain_db: float, q: float = 1.0, sr: int = SR) -> np.ndarray:
    """RBJ peaking bell biquad filter for clean vocal-pocket sculpting (250 Hz - 3.8 kHz)."""
    a_amp = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    alpha = math.sin(w0) / (2.0 * max(0.1, q))
    cos_w0 = math.cos(w0)
    b0 = 1.0 + alpha * a_amp
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a_amp
    a0 = 1.0 + alpha / a_amp
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a_amp
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return lfilter(b, a, sig.astype(np.float64)).astype(np.float32)


def _pitch_shift_stereo(st: np.ndarray, pitch: float) -> np.ndarray:
    if abs(pitch - 1.0) < 0.004:
        return st
    n_in = len(st)
    n_out = max(16, int(round(n_in / pitch)))
    x_out = np.linspace(0.0, n_in - 1.0, n_out, dtype=np.float32)
    x_in = np.arange(n_in, dtype=np.float32)
    L = np.interp(x_out, x_in, st[:, 0]).astype(np.float32)
    R = np.interp(x_out, x_in, st[:, 1]).astype(np.float32)
    return np.stack([L, R], axis=1)


def _loop_stereo_to_length(st: np.ndarray, needed_samples: int, offset_s: float = 0.0, crossfade_s: float = 1.8) -> np.ndarray:
    n_src = len(st)
    if n_src == 0 or needed_samples <= 0:
        return np.zeros((max(0, needed_samples), 2), dtype=np.float32)
    off = int(round(max(0.0, offset_s) * SR)) % n_src
    if off + needed_samples <= n_src:
        return st[off : off + needed_samples].copy()

    xf = min(int(round(crossfade_s * SR)), n_src // 6)
    out = st[off:].copy()
    while len(out) < needed_samples:
        if xf > 32 and len(out) >= xf and len(st) > xf:
            t_xf = np.linspace(0.0, math.pi * 0.5, xf, dtype=np.float32)[:, None]
            blended = out[-xf:] * np.cos(t_xf) + st[:xf] * np.sin(t_xf)
            out = np.concatenate([out[:-xf], blended, st[xf:]], axis=0)
        else:
            out = np.concatenate([out, st], axis=0)
    return out[:needed_samples].astype(np.float32)


# ===========================================================================
# REAL AUDIO CATALOG, ANTI-CLICHÉ GUARD & AUTO-PROVISIONING
# ===========================================================================
DEFAULT_SHORTS_HOOK_GAIN_DB: float = 3.2

SFX_ALIAS_LAYERS: Dict[str, List[Tuple[str, float, float, float]]] = {
    "shorts_scroll_hook": [("shorts_scroll_hook", 0.0, 0.0, 1.0)],
    "scroll_stopper_hook": [("shorts_scroll_hook", 0.0, 0.0, 1.0)],
    "ui_card_tick": [("ui_roblox_click", 0.0, 0.0, 1.0)],
    "cut_soft_whoosh": [("whoosh_fast_01", 0.0, 0.0, 1.0)],
    "cloth_rustle": [("cloth_rustle_01", 0.0, 0.0, 1.0)],
    "step_marble": [("step_stone_01", 0.0, 0.0, 1.0)],
    "step_wood": [("step_wood_01", 0.0, 0.0, 1.0)],
    "tear_splash": [("water_tear_splash", 0.0, 0.0, 1.0)],
    "crimson_crystal_hum": [("crystal_magic_hum", 0.0, 0.0, 1.0)],
    "sky_launch_whistle": [("sky_launch_whistle", 0.0, 0.0, 1.0)],
    "vinyl_record_scratch": [("record_scratch_01", 0.0, 0.0, 1.0)],
    "solar_blade_cleave": [
        ("blade_cleave_whoosh", 0.0, 0.0, 1.0),
        ("sword_heavy_slash", 0.04, -1.5, 0.96),
        ("sword_metal_clash", 0.09, -5.0, 1.06),
    ],
    "swap_lightning_subdrop": [
        ("electric_arc_spark", 0.0, -3.5, 1.08),
        ("thunder_lightning_strike", 0.01, -1.0, 1.02),
        ("ability_sub_drop", 0.0, 0.5, 1.0),
    ],
    "gomita_boing_expand": [
        ("heavy_body_impact", 0.0, -2.5, 0.92),
        ("comedy_boing_elastic", 0.015, 0.0, 1.0),
    ],
    "confetti_pop_cheer": [
        ("confetti_party_pop", 0.0, 0.0, 1.0),
        ("crowd_stadium_cheer", 0.04, -2.5, 1.0),
    ],
    "record_scratch": [("record_scratch_01", 0.0, 0.0, 1.0)],
    "sub_boom": [("comedy_sub_boom", 0.0, 0.0, 1.0)],
    "vine_boom": [("comedy_sub_boom", 0.0, 0.0, 1.0)],
    "sad_trombone": [("sad_trombone_fail", 0.0, 0.0, 1.0)],
    "crickets": [("comedy_crickets", 0.0, 0.0, 1.0)],
    "eureka_ding": [("eureka_ding", 0.0, 0.0, 1.0)],
    "whip_pan": [("whoosh_whip_pan", 0.0, 0.0, 1.0)],
    "whoosh": [("whoosh_fast_02", 0.0, 0.0, 1.0)],
    "ui_pop": [("ui_pop_clean", 0.0, 0.0, 1.0)],
    "roblox_click": [("ui_roblox_click", 0.0, 0.0, 1.0)],
    "admin_alert": [("ui_admin_alert", 0.0, 0.0, 1.0)],
    "sword_unsheathe": [("sword_unsheathe", 0.0, 0.0, 1.0)],
    "sword_slash": [("sword_heavy_slash", 0.0, 0.0, 1.0)],
    "energy_charge": [("energy_charge_up", 0.0, 0.0, 1.0)],
    "thunder_strike": [("thunder_lightning_strike", 0.0, 0.0, 1.0)],
    "body_impact": [("heavy_body_impact", 0.0, 0.0, 1.0)],
    "magic_blast": [("magic_explosion_burst", 0.0, 0.0, 1.0)],
    "crowd_murmur": [("crowd_murmur_arena", 0.0, 0.0, 1.0)],
    "crowd_cheer": [("crowd_stadium_cheer", 0.0, 0.0, 1.0)],
    "confetti_pop": [("confetti_party_pop", 0.0, 0.0, 1.0)],
    "camera_shutter": [("camera_shutter", 0.0, 0.0, 1.0)],
    "suspense_riser": [("suspense_riser", 0.0, 0.0, 1.0)],
    "cartoon_bonk": [("cartoon_bonk", 0.0, 0.0, 1.0)],
    "anime_shine": [("anime_shine", 0.0, 0.0, 1.0)],
}


class AudioLibraryCatalog:
    """Loads `audio_library/manifest.json`, enforces anti-cliché policy, caches 48 kHz WAVs."""

    def __init__(self, manifest_path: str = MANIFEST_PATH, license_mode: str = "all"):
        if license_mode not in ("all", "cc0_only", "lyria_first"):
            raise ValueError(f"Unsupported license_mode={license_mode!r}")
        self.license_mode = license_mode
        self.manifest_path = manifest_path
        with open(manifest_path, "r", encoding="utf-8") as f:
            self.manifest = json.load(f)

        self.by_id: Dict[str, dict] = {}
        self.bgm_by_cat: Dict[str, List[dict]] = {}
        self.sfx_by_cat: Dict[str, List[dict]] = {}
        self._wav_cache: Dict[str, np.ndarray] = {}
        self.used_assets: Dict[str, dict] = {}

        for a in self.manifest.get("assets", []):
            if a["id"] in BANNED_CLICHE_BGM_IDS:
                continue
            self.by_id[a["id"]] = a
            if a["kind"] == "bgm":
                self.bgm_by_cat.setdefault(a["category"], []).append(a)
            elif a["kind"] == "sfx":
                self.sfx_by_cat.setdefault(a["category"], []).append(a)

    def _allowed(self, asset: dict) -> bool:
        if self.license_mode == "cc0_only":
            return asset.get("license") in ("CC0-1.0", "Original-Lyria-VertexAI")
        return True

    def resolve_bgm(self, track_or_category: str) -> dict:
        key = os.path.splitext(os.path.basename(track_or_category))[0]
        if key in BANNED_CLICHE_BGM_IDS:
            raise ValueError(
                f"Cliché mainstream track '{key}' is retired by Kiro Blox Anti-Slop policy! "
                "Use an atmospheric mood bed (ambient_tension, ambient_intrigue, ambient_lofi_cozy, "
                "ambient_melancholy, climax_hybrid, outro_chill_groove)."
            )
        if key in self.by_id and self.by_id[key]["kind"] == "bgm":
            asset = self.by_id[key]
            if self._allowed(asset):
                return asset
            key = asset["category"]

        cat = LEGACY_BGM_CATEGORY_ALIAS.get(key, key)
        if cat in self.bgm_by_cat:
            cands = [a for a in self.bgm_by_cat[cat] if self._allowed(a)]
            if not cands:
                raise KeyError(f"No BGM track available in category '{cat}' for mode '{self.license_mode}'")
            # Prefer original bespoke Kiro Blox Lyria mood beds by default!
            lyria = [a for a in cands if a["id"].startswith("lyria_")]
            return lyria[0] if lyria else cands[0]

        raise KeyError(f"Unknown BGM track/category: '{track_or_category}'")

    def load_wav(self, asset_id: str) -> np.ndarray:
        asset = self.by_id[asset_id]
        self.used_assets[asset_id] = asset
        if asset_id not in self._wav_cache:
            full_p = os.path.join(LIB_ROOT, asset["rel_path"].replace("/", os.sep))
            self._wav_cache[asset_id] = read_wav_stereo(full_p)
        return self._wav_cache[asset_id]

    def resolve_sfx_layers(self, sfx_name: str) -> List[Tuple[str, float, float, float]]:
        key = os.path.splitext(os.path.basename(sfx_name))[0]
        if key == "wheel_tick_stop":
            layers: List[Tuple[str, float, float, float]] = []
            pos = 0.0
            dt = 0.042
            idx = 0
            while pos < 1.36:
                pitch_j = 0.96 + 0.08 * ((idx % 3) / 2.0)
                rel_db = -3.5 + 2.5 * (pos / 1.36)
                layers.append(("ui_wheel_tick", round(pos, 4), round(rel_db, 2), round(pitch_j, 3)))
                pos += dt
                dt *= 1.17
                idx += 1
            layers.append(("ui_button_tap", round(min(1.48, pos + 0.03), 4), 1.0, 0.78))
            return layers
        if key in self.by_id and self.by_id[key]["kind"] == "sfx":
            return [(key, 0.0, 0.0, 1.0)]
        if key in SFX_ALIAS_LAYERS:
            return SFX_ALIAS_LAYERS[key]
        raise KeyError(f"Unknown SFX cue '{sfx_name}' (not in manifest.json or SFX_ALIAS_LAYERS)")

    def format_used_youtube_credits(self) -> str:
        ccby_used = [a for a in self.used_assets.values() if a.get("attribution_required")]
        lyria_used = [a for a in self.used_assets.values() if a.get("license") == "Original-Lyria-VertexAI"]
        cc0_used = [a for a in self.used_assets.values() if a.get("license") == "CC0-1.0"]
        lines = [
            "========================================================================",
            "ESTADO DE LICENCIAS Y CRÉDITOS YOUTUBE (PISTAS USADAS EN ESTA MEZCLA)",
            "========================================================================",
            "",
        ]
        if not ccby_used:
            lines.append("100 % MONETIZABLE SIN ATRIBUCIÓN OBLIGATORIA NI CONTENT ID:")
            lines.append(f"- Camas musicales originales Kiro Blox (Vertex AI Lyria): {len(lyria_used)} pistas.")
            for a in lyria_used:
                lines.append(f"    * [{a['category']}] {a['id']} ({a['rel_path']})")
            lines.append(f"- Pistas y efectos CC0 1.0 Public Domain usados: {len(cc0_used)} archivos.")
        else:
            titles = ", ".join(f'"{a["title"]}"' for a in ccby_used)
            lines.extend([
                f"Music: {titles}",
                "Licensed under Creative Commons: By Attribution 4.0 License",
                "http://creativecommons.org/licenses/by/4.0/",
            ])
        return "\n".join(lines).rstrip() + "\n"


def audit_and_provision_script_audio(
    required_bgm: Sequence[str],
    required_sfx: Sequence[str],
    custom_lyria_prompts: Optional[Dict[str, Tuple[str, str]]] = None,
) -> dict:
    """
    Pre-mix anti-slop gate: checks every BGM mood and SFX requested by an episode script
    against `audio_library/manifest.json`.
    - For any missing BGM mood with a prompt in `custom_lyria_prompts={id: (category, prompt)}`,
      generates it permanently via Vertex AI Lyria (`lyria_generator.py`) and updates `manifest.json`.
    - Reports any missing SFX that must be fetched from CC0 or generated via Text-to-SFX before mixing.
    """
    cat = AudioLibraryCatalog(MANIFEST_PATH)
    missing_bgm: List[str] = []
    missing_sfx: List[str] = []
    provisioned: List[str] = []

    for b in required_bgm:
        try:
            cat.resolve_bgm(b)
        except KeyError:
            if custom_lyria_prompts and b in custom_lyria_prompts:
                from lyria_generator import generate_mood_bed
                from curate_download_library import audit_and_write_manifest

                category, prompt = custom_lyria_prompts[b]
                fname = f"{b}.wav" if not b.endswith(".wav") else b
                dst = os.path.join(LIB_ROOT, "bgm", category, fname)
                info = generate_mood_bed(prompt, dst, engine="lyria-002")
                with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                    man = json.load(f)
                man["assets"].append({
                    "id": os.path.splitext(fname)[0],
                    "rel_path": f"bgm/{category}/{fname}",
                    "kind": "bgm",
                    "category": category,
                    "description": f"Auto-provisioned Lyria mood bed: {prompt[:90]}",
                    "title": f"Kiro Blox Original - {os.path.splitext(fname)[0]}",
                    "author": f"Kiro Blox / Google DeepMind Vertex AI ({info['model']})",
                    "license": "Original-Lyria-VertexAI",
                    "attribution_required": False,
                    "attribution_text": "",
                    "source_url": info["endpoint"],
                    "source_page_url": "https://cloud.google.com/vertex-ai/generative-ai/docs/music/generate-music",
                    "prompt": prompt,
                    "monetization_note": "Pista original generada con Vertex AI Lyria en cs-project-mooqtiqs.",
                })
                audit_and_write_manifest(man["assets"])
                provisioned.append(f"bgm/{category}/{fname}")
            else:
                missing_bgm.append(b)

    for s in required_sfx:
        try:
            cat.resolve_sfx_layers(s)
        except KeyError:
            missing_sfx.append(s)

    return {"missing_bgm": missing_bgm, "missing_sfx": missing_sfx, "provisioned": provisioned}


# ===========================================================================
# BGM TIMELINE, SFX BUS, DYNAMIC VOCAL-POCKET EQ, SIDECHAIN & EBU R128
# ===========================================================================
def render_bgm_timeline(
    n_samples: int,
    catalog: AudioLibraryCatalog,
    segments: Sequence[BGMSegment],
    comedy_stops: Sequence[ComedyStop] = (),
    base_rms_dbfs: float = -17.6,
) -> Tuple[np.ndarray, List[dict]]:
    bus = np.zeros((n_samples, 2), dtype=np.float32)
    used_meta: List[dict] = []

    for seg in segments:
        asset = catalog.resolve_bgm(seg.track_or_category)
        raw = catalog.load_wav(asset["id"])

        i0 = max(0, int(round(seg.t_start * SR)))
        i1 = min(n_samples, int(round(seg.t_end * SR)))
        seg_n = i1 - i0
        if seg_n <= 0:
            continue

        clip = _loop_stereo_to_length(raw, seg_n, offset_s=seg.offset_s, crossfade_s=1.8)
        rms = float(np.sqrt(np.mean(clip ** 2) + 1e-12))
        norm_gain = (_db_to_lin(base_rms_dbfs) / rms) * _db_to_lin(seg.gain_db)
        clip = (clip * norm_gain).astype(np.float32)

        fi = min(seg_n // 3, int(round(max(0.0, seg.fade_in_s) * SR)))
        fo = min(seg_n // 3, int(round(max(0.0, seg.fade_out_s) * SR)))
        if fi > 4:
            clip[:fi] *= np.sin(np.linspace(0.0, math.pi * 0.5, fi, dtype=np.float32))[:, None]
        if fo > 4:
            clip[-fo:] *= np.cos(np.linspace(0.0, math.pi * 0.5, fo, dtype=np.float32))[:, None]

        bus[i0:i1] += clip
        used_meta.append({
            "t_start": round(seg.t_start, 4),
            "t_end": round(seg.t_end, 4),
            "asset_id": asset["id"],
            "rel_path": asset["rel_path"],
            "license": asset["license"],
            "title": asset["title"],
            "author": asset["author"],
            "offset_s": seg.offset_s,
            "gain_db": seg.gain_db,
            "label": seg.label,
        })

    # Tight mono sub-bass anchor (<130 Hz) for cinema weight without stereo phase mud
    sub_mono = _sos_lp(0.5 * (bus[:, 0] + bus[:, 1]), 130.0, order=2)
    bus[:, 0] = _sos_hp(bus[:, 0], 130.0, order=2) + sub_mono
    bus[:, 1] = _sos_hp(bus[:, 1], 130.0, order=2) + sub_mono

    g_fi = min(n_samples // 10, int(0.18 * SR))
    g_fo = min(n_samples // 8, int(0.45 * SR))
    if g_fi > 4:
        bus[:g_fi] *= np.linspace(0.0, 1.0, g_fi, dtype=np.float32)[:, None]
    if g_fo > 4:
        bus[-g_fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, g_fo, dtype=np.float32))))[:, None]

    bus = _apply_comedy_stop_mask(bus, comedy_stops)
    return bus.astype(np.float32), used_meta


def _apply_comedy_stop_mask(bus: np.ndarray, comedy_stops: Sequence[ComedyStop]) -> np.ndarray:
    if not comedy_stops:
        return bus
    n_samples = len(bus)
    mask = np.ones(n_samples, dtype=np.float32)
    for cs in comedy_stops:
        i_stop0 = max(0, int(round(cs.t_stop * SR)))
        i_stop1 = min(n_samples, i_stop0 + max(8, int(round(cs.stop_ramp_ms * 0.001 * SR))))
        i_res1 = min(n_samples, int(round(cs.t_resume * SR)))
        i_res0 = max(i_stop1, i_res1 - max(8, int(round(cs.resume_ramp_ms * 0.001 * SR))))
        if i_stop1 > i_stop0:
            mask[i_stop0:i_stop1] = np.minimum(
                mask[i_stop0:i_stop1],
                np.linspace(1.0, 0.0, i_stop1 - i_stop0, dtype=np.float32) ** 1.5,
            )
        if i_res0 > i_stop1:
            mask[i_stop1:i_res0] = 0.0
        if i_res1 > i_res0:
            mask[i_res0:i_res1] = np.minimum(
                mask[i_res0:i_res1],
                np.linspace(0.0, 1.0, i_res1 - i_res0, dtype=np.float32),
            )
    return (bus * mask[:, None]).astype(np.float32)


def render_sfx_bus_real(
    n_samples: int,
    catalog: AudioLibraryCatalog,
    events: Sequence[SFXEvent],
) -> Tuple[np.ndarray, List[dict]]:
    bus = np.zeros((n_samples, 2), dtype=np.float32)
    resolved_log: List[dict] = []

    for ev in events:
        layers = catalog.resolve_sfx_layers(ev.sfx_name)
        layer_files: List[str] = []
        for asset_id, off_s, rel_db, rel_pitch in layers:
            st = catalog.load_wav(asset_id)
            layer_files.append(catalog.by_id[asset_id]["rel_path"])
            st_p = _pitch_shift_stereo(st, float(ev.pitch) * float(rel_pitch))
            gain = _db_to_lin(float(ev.gain_db) + float(rel_db))

            pan = max(-1.0, min(1.0, float(ev.pan)))
            gl = math.cos((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
            gr = math.sin((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
            L_sig = (st_p[:, 0] * 0.85 + st_p[:, 1] * 0.15) * gl * gain
            R_sig = (st_p[:, 1] * 0.85 + st_p[:, 0] * 0.15) * gr * gain

            i0 = int(round((float(ev.time_s) + float(off_s)) * SR))
            if i0 < 0:
                L_sig = L_sig[-i0:]
                R_sig = R_sig[-i0:]
                i0 = 0
            if i0 >= n_samples or len(L_sig) == 0:
                continue
            i1 = min(n_samples, i0 + len(L_sig))
            seg_n = i1 - i0
            bus[i0:i1, 0] += L_sig[:seg_n]
            bus[i0:i1, 1] += R_sig[:seg_n]

        rec = asdict(ev)
        rec["real_wav_layers"] = layer_files
        resolved_log.append(rec)

    return bus, resolved_log


def _compute_sidechain_envelope(
    voice_mono: np.ndarray,
    lookahead_ms: float = 18.0,
    atk_ms: float = 22.0,
    rel_ms: float = 185.0,
) -> np.ndarray:
    n = len(voice_mono)
    hop = 240
    n_frames = (n + hop - 1) // hop
    pad = n_frames * hop - n
    v_pad = np.pad(voice_mono, (0, pad))
    la_samples = int(round(lookahead_ms * 0.001 * SR))
    v_la = np.roll(v_pad, -la_samples)
    v_la[-la_samples:] = 0.0
    rms_frames = np.sqrt(np.mean(v_la.reshape(n_frames, hop) ** 2, axis=1) + 1e-12)

    dt_f = hop / float(SR)
    c_atk = math.exp(-dt_f / max(0.004, atk_ms * 0.001))
    c_rel = math.exp(-dt_f / max(0.015, rel_ms * 0.001))

    env_f = np.zeros(n_frames, dtype=np.float32)
    cur = 0.0
    for i in range(n_frames):
        x = float(rms_frames[i])
        cur = (c_atk * cur + (1.0 - c_atk) * x) if x > cur else (c_rel * cur + (1.0 - c_rel) * x)
        env_f[i] = cur

    x_f = np.arange(n_frames, dtype=np.float32) * hop
    x_s = np.arange(n, dtype=np.float32)
    return np.interp(x_s, x_f, env_f).astype(np.float32)


def _apply_dynamic_vocal_pocket_eq(bgm: np.ndarray, speech_amt: np.ndarray) -> np.ndarray:
    """
    Carve a crystal-clear studio vocal pocket across 250 Hz - 3.8 kHz on the atmospheric mood bed
    dynamically whenever speech is active so dialogue sits cleanly up front.
    """
    pocket = np.empty_like(bgm)
    for ch in range(2):
        s = bgm[:, ch]
        s = _peaking_eq(s, f0=360.0, gain_db=-2.6, q=1.0)
        s = _peaking_eq(s, f0=1550.0, gain_db=-4.8, q=0.80)
        s = _peaking_eq(s, f0=3100.0, gain_db=-3.8, q=1.05)
        pocket[:, ch] = s

    w = (0.25 + 0.75 * speech_amt).astype(np.float32)[:, None]
    return ((1.0 - w) * bgm + w * pocket).astype(np.float32)


def _impact_duck_mask(n_samples: int, events: Sequence[SFXEvent]) -> np.ndarray:
    mask = np.ones(n_samples, dtype=np.float32)
    heavy = {
        "shorts_scroll_hook", "scroll_stopper_hook",
        "solar_blade_cleave", "swap_lightning_subdrop", "gomita_boing_expand",
        "comedy_sub_boom", "cinematic_impact_boom", "thunder_lightning_strike",
        "ability_sub_drop", "magic_explosion_burst", "heavy_body_impact",
    }
    for ev in events:
        if ev.sfx_name not in heavy or ev.gain_db < -4.5:
            continue
        i0 = max(0, int(round((ev.time_s - 0.012) * SR)))
        i_dip = min(n_samples, i0 + int(round(0.024 * SR)))
        i_end = min(n_samples, i_dip + int(round(0.24 * SR)))
        if ev.sfx_name in ("shorts_scroll_hook", "scroll_stopper_hook"):
            depth = 0.52
        elif "subdrop" in ev.sfx_name or "boom" in ev.sfx_name:
            depth = 0.54
        else:
            depth = 0.66
        if i_dip > i0:
            mask[i0:i_dip] = np.minimum(mask[i0:i_dip], np.linspace(1.0, depth, i_dip - i0, dtype=np.float32))
        if i_end > i_dip:
            mask[i_dip:i_end] = np.minimum(mask[i_dip:i_end], np.linspace(depth, 1.0, i_end - i_dip, dtype=np.float32))
    return mask


def ensure_shorts_scroll_hook(
    events: Sequence[SFXEvent],
    gain_db: float = DEFAULT_SHORTS_HOOK_GAIN_DB,
) -> List[SFXEvent]:
    """
    Guarantee every YouTube Short opens at exact t = 0.00 s with `shorts_scroll_hook`.
    Suppresses redundant opening plain whooshes in 0.00..0.22 s so they never double-flam
    against the hook's built-in whip-whoosh layer.
    """
    opening_whoosh_names = {
        "whoosh_whip_pan", "whoosh_fast_01", "whoosh_fast_02",
        "cut_soft_whoosh", "whip_pan", "whoosh",
    }
    filtered: List[SFXEvent] = []
    has_hook = False
    for ev in events:
        if ev.sfx_name in opening_whoosh_names and 0.0 <= float(ev.time_s) <= 0.22:
            continue
        if ev.sfx_name in ("shorts_scroll_hook", "scroll_stopper_hook") and float(ev.time_s) <= 0.05:
            if not has_hook:
                filtered.append(
                    SFXEvent(
                        time_s=0.0,
                        sfx_name="shorts_scroll_hook",
                        gain_db=max(float(ev.gain_db), -2.0),
                        pan=float(ev.pan),
                        pitch=float(ev.pitch),
                    )
                )
                has_hook = True
            continue
        filtered.append(ev)

    if not has_hook:
        filtered.insert(0, SFXEvent(0.0, "shorts_scroll_hook", float(gain_db), 0.0, 1.0))

    filtered.sort(key=lambda e: float(e.time_s))
    return filtered


def measure_ebur128(audio_path: str) -> dict:
    p = subprocess.run(
        [FFMPEG_BIN, "-hide_banner", "-nostats", "-i", audio_path, "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = p.stderr
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS", txt)
    m_lra = re.search(r"Loudness range:\s*\n\s*LRA:\s*([-\d.]+)\s*LU", txt)
    m_pk = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.]+)\s*dBFS", txt)
    return {
        "I": float(m_i.group(1)) if m_i else None,
        "LRA": float(m_lra.group(1)) if m_lra else None,
        "Peak": float(m_pk.group(1)) if m_pk else None,
        "raw_summary": "\n".join(txt.strip().splitlines()[-14:]),
    }


def mix_and_master_real(
    voice_mono: np.ndarray,
    bgm_stereo: np.ndarray,
    sfx_stereo: np.ndarray,
    events: Sequence[SFXEvent],
    out_wav: str,
    comedy_stops: Sequence[ComedyStop] = (),
    voice_gain: float = 0.82,
    bgm_pause_gain: float = 0.42,
    bgm_speech_gain: float = 0.16,
    sfx_gain: float = 0.56,
    target_lufs: float = -14.5,
    target_tp: float = -1.5,
) -> dict:
    n_samples = len(voice_mono)
    assert len(bgm_stereo) == n_samples and len(sfx_stereo) == n_samples

    env = _compute_sidechain_envelope(voice_mono, lookahead_ms=18.0, atk_ms=22.0, rel_ms=185.0)
    speech_amt = np.clip((env - 0.012) / 0.058, 0.0, 1.0)
    bgm_pocketed = _apply_dynamic_vocal_pocket_eq(bgm_stereo, speech_amt)

    duck_gain = (bgm_pause_gain - (bgm_pause_gain - bgm_speech_gain) * speech_amt).astype(np.float32)
    duck_gain *= _impact_duck_mask(n_samples, events)
    bgm_ducked = bgm_pocketed * duck_gain[:, None]
    bgm_ducked = _apply_comedy_stop_mask(bgm_ducked, comedy_stops)

    bgm_stop_max = 0.0
    for cs in comedy_stops:
        s0 = int(round((cs.t_stop + cs.stop_ramp_ms * 0.001 + 0.015) * SR))
        s1 = int(round((cs.t_resume - cs.resume_ramp_ms * 0.001 - 0.015) * SR))
        if s1 > s0:
            leak = float(np.max(np.abs(bgm_ducked[s0:s1])))
            bgm_stop_max = max(bgm_stop_max, leak)
            assert leak == 0.0, f"BGM leaked inside comedy dead-stop [{cs.t_stop}..{cs.t_resume}]: max={leak}"

    v_st = np.stack([voice_mono, voice_mono], axis=1) * voice_gain
    mix = (v_st + bgm_ducked + sfx_stereo * sfx_gain).astype(np.float32)

    mag = np.abs(mix)
    over = mag > 0.78
    if np.any(over):
        mix = np.where(over, np.sign(mix) * (0.78 + 0.15 * np.tanh((mag - 0.78) / 0.15)), mix).astype(np.float32)

    with tempfile.TemporaryDirectory(prefix="kiro_ambient_master_") as tmpdir:
        raw_path = os.path.join(tmpdir, "mix_raw.wav")
        tmp_norm = os.path.join(tmpdir, "mix_norm.wav")
        write_wav_stereo(raw_path, mix)

        p1 = subprocess.run(
            [
                FFMPEG_BIN, "-y", "-i", raw_path,
                "-af", f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=7:print_format=json",
                "-f", "null", "-",
            ],
            capture_output=True, text=True, check=True,
        )
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
        if not m:
            raise RuntimeError(f"Failed parsing FFmpeg loudnorm Pass 1 JSON:\n{p1.stderr[-600:]}")
        st = json.loads(m.group(0))

        af = (
            f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=7:linear=true"
            f":measured_I={st['input_i']}:measured_TP={st['input_tp']}"
            f":measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}"
            f":offset={st['target_offset']}"
        )
        subprocess.run(
            [FFMPEG_BIN, "-y", "-i", raw_path, "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", tmp_norm],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        mastered = read_wav_stereo(tmp_norm)
        if len(mastered) > n_samples:
            mastered = mastered[:n_samples]
        elif len(mastered) < n_samples:
            mastered = np.pad(mastered, ((0, n_samples - len(mastered)), (0, 0)))
        write_wav_stereo(out_wav, mastered)

    stats = measure_ebur128(out_wav)
    if stats["Peak"] is not None and stats["Peak"] > target_tp:
        trim_db = (target_tp - 0.1) - stats["Peak"]
        write_wav_stereo(out_wav, read_wav_stereo(out_wav) * _db_to_lin(trim_db))
        stats = measure_ebur128(out_wav)

    stats["samples"] = n_samples
    stats["duration_s"] = round(n_samples / float(SR), 4)
    stats["bgm_stop_max_abs"] = bgm_stop_max
    return stats


def mix_episode_real_audio(
    voice_master_wav: str,
    alignment_json: str,
    out_wav: str,
    bgm_segments: Sequence[BGMSegment],
    sfx_events: Sequence[SFXEvent],
    comedy_stops: Sequence[ComedyStop] = (),
    license_mode: str = "all",
    out_cue_sheet_json: Optional[str] = None,
    out_credits_txt: Optional[str] = None,
    include_shorts_hook: Optional[bool] = None,
    shorts_hook_gain_db: float = DEFAULT_SHORTS_HOOK_GAIN_DB,
) -> dict:
    voice_mono = read_wav_mono(voice_master_wav)
    n_samples = len(voice_mono)
    catalog = AudioLibraryCatalog(MANIFEST_PATH, license_mode=license_mode)

    if include_shorts_hook is None:
        norm_paths = [
            os.path.abspath(p).replace("\\", "/").lower()
            for p in (out_wav, voice_master_wav, alignment_json, out_cue_sheet_json or "")
            if p
        ]
        use_shorts_hook = any("/shorts/" in p for p in norm_paths)
    else:
        use_shorts_hook = bool(include_shorts_hook)

    final_sfx_events: List[SFXEvent] = (
        ensure_shorts_scroll_hook(sfx_events, gain_db=shorts_hook_gain_db)
        if use_shorts_hook
        else list(sfx_events)
    )

    bgm_bus, bgm_meta = render_bgm_timeline(n_samples, catalog, bgm_segments, comedy_stops=comedy_stops)
    sfx_bus, sfx_meta = render_sfx_bus_real(n_samples, catalog, final_sfx_events)
    stats = mix_and_master_real(
        voice_mono=voice_mono,
        bgm_stereo=bgm_bus,
        sfx_stereo=sfx_bus,
        events=final_sfx_events,
        out_wav=out_wav,
        comedy_stops=comedy_stops,
    )

    credits_txt = catalog.format_used_youtube_credits()
    if out_credits_txt:
        os.makedirs(os.path.dirname(os.path.abspath(out_credits_txt)), exist_ok=True)
        with open(out_credits_txt, "w", encoding="utf-8") as f:
            f.write(credits_txt)

    if out_cue_sheet_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_cue_sheet_json)), exist_ok=True)
        payload = {
            "mixer": "audio_library/studio_mixer.py (V10 Ambient Mood-Bed)",
            "license_mode": license_mode,
            "shorts_scroll_hook_enforced": bool(use_shorts_hook),
            "sample_rate": SR,
            "duration_s": stats["duration_s"],
            "samples": stats["samples"],
            "ebur128": {"I": stats["I"], "LRA": stats["LRA"], "Peak": stats["Peak"]},
            "comedy_stops": [asdict(c) for c in comedy_stops],
            "bgm_stop_max_abs": stats["bgm_stop_max_abs"],
            "bgm_segments": bgm_meta,
            "sfx_events": sfx_meta,
        }
        with open(out_cue_sheet_json, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    return {
        "stats": stats,
        "bgm_meta": bgm_meta,
        "sfx_count": len(sfx_meta),
        "credits": credits_txt,
        "shorts_scroll_hook_enforced": bool(use_shorts_hook),
    }


# ===========================================================================
# DEMO V10 ATMOSPHERIC MOOD-BED MIX BUILDER (ALL 6 NEW CATEGORIES)
# ===========================================================================
def _find_word_start(words: List[dict], line_id: str, needle: str, fallback: float) -> float:
    n_low = needle.lower()
    for w in words:
        if w.get("line_id") == line_id and w.get("display", "").lower() == n_low:
            return float(w["start"])
    return fallback


def build_demo_v10_ambient_audio(prefer_cc0_only: bool = False) -> dict:
    """
    Generate `demo_1min_v2/v6/mix_final_v10_ambient.wav` showcasing ALL 6 new atmospheric mood-bed
    categories (Vertex AI Lyria originals by default, or non-mainstream CC0 indie beds with --cc0-bgm)
    over READ-ONLY `demo_1min_v2/audio/voice_master.wav` & `alignment.json`.
    Leaves `mix_final_v6.wav`, `mix_final_v9_real_audio.wav`, and V2..V9 MP4s completely untouched!
    """
    t0 = time.time()
    voice_path = os.path.join(DEMO_V2_ROOT, "audio", "voice_master.wav")
    align_path = os.path.join(DEMO_V2_ROOT, "audio", "alignment.json")
    out_wav = os.path.join(DEMO_V6_DIR, "mix_final_v10_ambient.wav")
    out_sheet = os.path.join(DEMO_V6_DIR, "sfx_cue_sheet_v10_ambient.json")
    out_credits = os.path.join(DEMO_V6_DIR, "credits_v10_youtube.txt")

    with open(align_path, "r", encoding="utf-8") as f:
        align = json.load(f)
    lines = {lt["id"]: lt for lt in align.get("lines", [])}
    words = align.get("words", [])
    dur_s = float(align.get("duration", TOTAL_DURATION))

    def blk(bid: str) -> Tuple[float, float, float]:
        if bid in lines:
            s, e = float(lines[bid]["start"]), float(lines[bid]["end"])
        else:
            s, e = BLOCK_TIMINGS[bid]
        return s, e, e - s

    b1_s, _, _ = blk("B001")
    b2_s, _, _ = blk("B002")
    b3_s, _, b3_d = blk("B003")
    b4_s, _, _ = blk("B004")
    b5_s, _, _ = blk("B005")
    b6_s, _, _ = blk("B006")
    b7_s, _, b7_d = blk("B007")
    b8_s, _, b8_d = blk("B008")
    b9_s, _, _ = blk("B009")
    b10_s, b10_e, _ = blk("B010")
    b11_s, _, _ = blk("B011")
    b12_s, _, _ = blk("B012")

    t_stop = round(b10_s + (b10_e - b10_s) * 0.48, 4)
    t_resume = round(_find_word_start(words, "B011", "con", 70.5570), 4)

    # All 6 atmospheric mood-bed acts (zero Kevin MacLeod / zero circus / zero shrill MIDI!)
    bgm_segments = [
        BGMSegment(
            t_start=0.0, t_end=b3_s + 0.30,
            track_or_category="cc0_dark_mystery_pulse" if prefer_cc0_only else "lyria_dark_tension_pulse",
            gain_db=0.4, offset_s=2.0, fade_in_s=0.22, fade_out_s=0.70,
            label="Act 1: Coliseo Celestial Dark Tension Pulse (B001-B002)",
        ),
        BGMSegment(
            t_start=b3_s - 0.35, t_end=b4_s + 0.30,
            track_or_category="cc0_first_light_ambient_piano" if prefer_cc0_only else "lyria_intimate_reverb_piano",
            gain_db=0.2, offset_s=1.0, fade_in_s=0.70, fade_out_s=0.70,
            label="Act 2: Guild Hall Rank F Intimate Reverb Piano (B003)",
        ),
        BGMSegment(
            t_start=b4_s - 0.35, t_end=b5_s + 0.35,
            track_or_category="cc0_dusty_cup_of_tea_lofi" if prefer_cc0_only else "lyria_dusty_nocturnal_lofi",
            gain_db=-0.2, offset_s=3.5, fade_in_s=0.65, fade_out_s=0.70,
            label="Act 3a: Harbor Cafe Dusty Nocturnal Lo-Fi (B004)",
        ),
        BGMSegment(
            t_start=b5_s - 0.35, t_end=b6_s + 0.30,
            track_or_category="cc0_modern_puzzle_intrigue" if prefer_cc0_only else "lyria_indie_rhodes_intrigue",
            gain_db=0.0, offset_s=2.5, fade_in_s=0.70, fade_out_s=0.65,
            label="Act 3b: Beto's 150g Gomita Indie Rhodes Intrigue (B005)",
        ),
        BGMSegment(
            t_start=b6_s - 0.30, t_end=b9_s + 0.30,
            track_or_category="cc0_hybrid_electronic_breakbeat" if prefer_cc0_only else "lyria_dark_cinematic_breakbeat",
            gain_db=0.9, offset_s=4.0, fade_in_s=0.55, fade_out_s=0.65,
            label="Act 4: Coliseo Climax Dark Hybrid Breakbeat (B006-B008)",
        ),
        BGMSegment(
            t_start=b9_s - 0.30, t_end=t_stop + 0.04,
            track_or_category="cc0_atmospheric_lofi_shinsei" if prefer_cc0_only else "lyria_future_chill_outro",
            gain_db=0.6, offset_s=2.0, fade_in_s=0.55, fade_out_s=0.02,
            label="Act 5: Coliseo Victory Future-Chill -> Patch 2.0 Hard Cut (B009-B010a)",
        ),
        # 65.1840s .. 70.5570s = 100.000% DEAD SILENT COMEDY STOP!
        BGMSegment(
            t_start=t_resume - 0.008, t_end=dur_s,
            track_or_category="cc0_atmospheric_lofi_shinsei" if prefer_cc0_only else "lyria_future_chill_outro",
            gain_db=0.8, offset_s=18.5, fade_in_s=0.012, fade_out_s=0.45,
            label="Act 6: Future-Chill Groove Slam-In & Creator CTA (B011b-B012)",
        ),
    ]

    comedy_stops = [ComedyStop(t_stop=t_stop, t_resume=t_resume, stop_ramp_ms=16.0, resume_ramp_ms=8.0)]

    t_b1_dante = _find_word_start(words, "B001", "dante", 2.86)
    t_b1_espada = _find_word_start(words, "B001", "espada", 4.30)
    t_b1_rango = _find_word_start(words, "B001", "rango", 6.84)
    t_b1_gomita = _find_word_start(words, "B001", "gomita", 7.90)

    t_b2_cleave = round(b2_s + 0.68, 4)
    t_b2_armadura = _find_word_start(words, "B002", "armadura", 12.247)
    t_b2_basura = _find_word_start(words, "B002", "tu", 15.747)

    t_b3_wheel = _find_word_start(words, "B003", "me", 21.019)
    t_b3_kneel = round(b3_s + b3_d * 0.48, 4)
    t_b3_tears = _find_word_start(words, "B003", "casi", 26.659)

    t_b4_saco = _find_word_start(words, "B004", "sacó", 31.91)
    t_b4_brillante = _find_word_start(words, "B004", "brillante", 32.43)

    t_b5_comprimo = _find_word_start(words, "B005", "comprimo", 34.751)
    t_b5_muro = _find_word_start(words, "B005", "muro", 35.251)
    t_b5_pum = _find_word_start(words, "B005", "pum", 39.691)
    t_b5_trampolin = _find_word_start(words, "B005", "trampolín", 40.211)

    t_b6_solo = _find_word_start(words, "B006", "solo", 44.552)
    t_b6_cristal = _find_word_start(words, "B006", "cristal", 45.112)

    t_b7_zap = round(b7_s + b7_d * 0.42, 4)
    t_b7_intercambio = _find_word_start(words, "B007", "intercambio", 49.603)

    t_b8_slam = round(b8_s + b8_d * 0.14, 4)
    t_b8_frenar = _find_word_start(words, "B008", "puedo", 55.605)

    t_b9_campeones = _find_word_start(words, "B009", "somos", 59.694)
    t_b10_parche = _find_word_start(words, "B010", "parche", 65.852)
    t_b11_clip = _find_word_start(words, "B011", "clip", 72.717)
    t_b12_sub = _find_word_start(words, "B012", "suscríbete", 77.492)
    t_b12_nos = _find_word_start(words, "B012", "nos", 79.192)

    events = [
        # --- B001: Coliseo Celestial Hook ---
        SFXEvent(b1_s,               "crowd_murmur_arena",     -15.0,  0.00, 1.00),
        SFXEvent(b1_s,               "ui_pop_clean",           -10.0, -0.25, 1.00),
        SFXEvent(b1_s + 0.10,        "cloth_rustle_01",        -11.0, -0.22, 1.02),
        SFXEvent(t_b1_dante,         "whoosh_whip_pan",         -8.5,  0.24, 0.96),
        SFXEvent(t_b1_espada,        "sword_unsheathe",         -8.0,  0.30, 1.02),
        SFXEvent(t_b1_rango,         "ui_roblox_click",         -9.5, -0.20, 0.96),
        SFXEvent(t_b1_gomita - 0.05, "ui_pop_bubble",           -8.5, -0.26, 1.08),

        # --- B002: Dante Boast & Diagonal Solar Cleave ---
        SFXEvent(b2_s + 0.02,        "step_stone_01",          -10.5,  0.34, 0.94),
        SFXEvent(t_b2_cleave,        "solar_blade_cleave",      -2.6,  0.18, 1.00),
        SFXEvent(t_b2_armadura,      "cape_swoosh_flap",       -10.0,  0.30, 0.92),
        SFXEvent(t_b2_basura,        "whoosh_fast_02",         -10.5, -0.22, 1.04),

        # --- B003: Guild Hall Flashback & Rank F ---
        SFXEvent(b3_s - 0.08,        "whoosh_heavy_01",         -7.0,  0.00, 0.98),
        SFXEvent(b3_s + 0.06,        "ui_pop_clean",           -10.0, -0.28, 1.00),
        SFXEvent(b3_s + 0.72,        "step_stone_02",          -10.5, -0.20, 1.00),
        SFXEvent(t_b3_wheel,         "wheel_tick_stop",         -3.2,  0.00, 1.00),
        SFXEvent(t_b3_wheel + 1.50,  "comedy_sub_boom",        -10.0,  0.00, 0.92),
        SFXEvent(t_b3_wheel + 1.52,  "ui_roblox_click",         -9.5,  0.30, 0.90),
        SFXEvent(t_b3_kneel,         "heavy_body_impact",       -9.5, -0.16, 0.88),
        SFXEvent(t_b3_kneel + 0.04,  "cloth_rustle_02",         -9.5, -0.16, 0.95),
        SFXEvent(t_b3_tears - 0.04,  "water_tear_splash",       -5.5, -0.10, 1.00),

        # --- B004: Harbor Cafe ---
        SFXEvent(b4_s - 0.08,        "whoosh_fast_01",          -7.5,  0.00, 1.05),
        SFXEvent(b4_s + 0.07,        "ui_pop_soft",            -10.0, -0.28, 1.04),
        SFXEvent(b4_s + 0.75,        "step_wood_01",            -9.5, -0.24, 1.00),
        SFXEvent(b4_s + 1.40,        "step_wood_02",           -10.5,  0.22, 0.97),
        SFXEvent(t_b4_saco,          "cloth_rustle_01",         -8.5,  0.28, 1.06),
        SFXEvent(t_b4_brillante,     "eureka_ding",             -7.5,  0.22, 1.05),

        # --- B005: Beto Explains 150g Gomita ---
        SFXEvent(t_b5_comprimo,      "cloth_rustle_02",        -10.0,  0.24, 1.04),
        SFXEvent(t_b5_muro + 0.12,   "ui_roblox_click",         -9.0,  0.22, 1.08),
        SFXEvent(37.65,              "step_wood_01",           -10.2, -0.22, 1.05),
        SFXEvent(t_b5_pum - 0.02,    "gomita_boing_expand",     -4.0,  0.16, 1.06),
        SFXEvent(t_b5_trampolin,     "cape_swoosh_flap",       -10.0, -0.25, 1.10),

        # --- B006: Coliseo Climax & 180g Crimson Crystal ---
        SFXEvent(b6_s - 0.08,        "whoosh_heavy_01",         -6.0,  0.00, 0.94),
        SFXEvent(b6_s + 0.25,        "step_stone_01",           -8.5, -0.26, 0.90),
        SFXEvent(b6_s + 0.30,        "cape_swoosh_flap",        -9.0, -0.22, 0.96),
        SFXEvent(t_b6_solo,          "crystal_magic_hum",       -7.5,  0.18, 1.00),
        SFXEvent(t_b6_cristal,       "anime_shine",             -6.5,  0.22, 1.04),

        # --- B007: Kiro Swap Snap Impact Frame! ---
        SFXEvent(b7_s - 0.12,        "suspense_riser",          -8.0,  0.00, 1.05),
        SFXEvent(b7_s + 0.04,        "energy_charge_up",       -10.5, -0.18, 1.15),
        SFXEvent(t_b7_zap,           "swap_lightning_subdrop",  -1.4,  0.00, 1.00),
        SFXEvent(t_b7_intercambio,   "camera_shutter",          -8.0,  0.00, 1.02),

        # --- B008: Dante Gomita Slam + Sky Launch! ---
        SFXEvent(t_b8_slam,          "gomita_boing_expand",     -1.8,  0.14, 0.94),
        SFXEvent(t_b8_slam + 0.04,   "sky_launch_whistle",      -4.5,  0.12, 1.00),
        SFXEvent(t_b8_frenar - 0.15, "cartoon_slip_fall",       -8.5,  0.38, 1.08),

        # --- B009: Victory Confetti & Real Crowd Cheer ---
        SFXEvent(b9_s + 0.04,        "confetti_pop_cheer",      -3.8,  0.00, 1.00),
        SFXEvent(b9_s + 0.62,        "cloth_rustle_01",        -10.5, -0.26, 1.12),
        SFXEvent(t_b9_campeones,     "confetti_party_pop",      -6.5,  0.20, 1.06),

        # --- B010: Guild Hall Trophy -> PATCH 2.0 COMEDY HARD MUSIC-STOP! ---
        SFXEvent(b10_s - 0.08,       "whoosh_fast_02",          -7.5,  0.00, 1.00),
        SFXEvent(b10_s + 0.08,       "step_stone_02",          -10.0,  0.00, 1.02),
        SFXEvent(t_stop,             "record_scratch_01",       -4.0,  0.00, 1.00),
        SFXEvent(t_stop + 0.06,      "comedy_sub_boom",         -6.2,  0.00, 1.00),
        SFXEvent(t_b10_parche,       "ui_admin_alert",          -5.5,  0.00, 1.00),

        # --- B011: Deadpan Silence -> Future-Chill Slam-In! ---
        SFXEvent(b11_s + 0.04,       "cloth_rustle_02",        -11.0,  0.00, 0.94),
        SFXEvent(t_resume,           "whoosh_whip_pan",         -9.0,  0.08, 1.12),
        SFXEvent(t_b11_clip,         "cartoon_bonk",            -7.5,  0.16, 1.08),

        # --- B012: Host Outro & CTA ---
        SFXEvent(b12_s + 0.04,       "whoosh_fast_01",         -10.0,  0.00, 1.08),
        SFXEvent(t_b12_sub,          "eureka_ding",             -7.2,  0.00, 1.12),
        SFXEvent(t_b12_sub + 0.03,   "ui_roblox_click",         -7.5,  0.00, 1.10),
        SFXEvent(t_b12_nos,          "cloth_rustle_01",        -10.5,  0.06, 1.08),
    ]
    events.sort(key=lambda e: e.time_s)

    res = mix_episode_real_audio(
        voice_master_wav=voice_path,
        alignment_json=align_path,
        out_wav=out_wav,
        bgm_segments=bgm_segments,
        sfx_events=events,
        comedy_stops=comedy_stops,
        license_mode="all",
        out_cue_sheet_json=out_sheet,
        out_credits_txt=out_credits,
    )
    st = res["stats"]
    print(
        f"[Studio Mixer V10 Ambient] DONE in {time.time() - t0:.2f}s! Output: {out_wav}\n"
        f"  Palette: {'CC0 Indie/Ambient' if prefer_cc0_only else 'Original Vertex AI Lyria Mood Beds'} | "
        f"BGM acts: {len(res['bgm_meta'])} | SFX cues: {res['sfx_count']}\n"
        f"  Duration: {st['duration_s']:.4f}s ({st['samples']} samples @ {SR} Hz stereo)\n"
        f"  EBU R128: I={st['I']} LUFS | LRA={st['LRA']} LU | True Peak={st['Peak']} dBFS\n"
        f"  Comedy Music-Stop ({t_stop:.4f}s -> {t_resume:.4f}s) BGM floor check: max_abs={st['bgm_stop_max_abs']:.6f}\n"
        f"  Cue sheet: {out_sheet}\n"
        f"  License note: {out_credits}",
        flush=True,
    )
    return res


def _parse_cli(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Kiro Blox Studio Mixer V10 (Atmospheric Mood-Beds + Real SFX + EBU R128).")
    p.add_argument("--demo-v10", action="store_true", help="Build demo_1min_v2/v6/mix_final_v10_ambient.wav.")
    p.add_argument("--cc0-bgm", action="store_true", help="Use curated CC0 ambient tracks instead of Lyria originals.")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    if args.demo_v10:
        build_demo_v10_ambient_audio(prefer_cc0_only=args.cc0_bgm)
    else:
        print("Usage: python -u audio_library/studio_mixer.py --demo-v10 [--cc0-bgm]")
