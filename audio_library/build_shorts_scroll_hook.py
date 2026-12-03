"""
Build & register `audio_library/sfx/transitions_ui/shorts_scroll_hook.wav` —
the permanent Kiro Blox signature `0:00` YouTube Shorts scroll-stopper hook SFX.

100 % real CC0-1.0 foley/SFX multi-layer sound design (ZERO NumPy oscillator/noise synthesis):
  - Layer A (0.000 s): Crisp tactile transient + bright phone-speaker sparkle (> 4.1 kHz)
      * ui_button_tap.wav   (Kenney.nl, CC0-1.0)
      * ui_pop_bubble.wav   (wubitog, CC0-1.0)
      * anime_shine.wav     (Qvantor, CC0-1.0, 4th-order HPF @ 4100 Hz)
  - Layer B (0.018 s): Fast energetic camera zoom-in whip-whoosh with vocal-pocket EQ carve
      * whoosh_whip_pan.wav (artisticdude, CC0-1.0)
      * whoosh_fast_01.wav  (artisticdude, CC0-1.0, subtle stereo Haas width)
  - Layer C (0.004 s): Tight mono-centered sub-punch strictly < 140 Hz (zero vocal-band mud)
      * comedy_sub_boom.wav   (rhapsodize, CC0-1.0)
      * heavy_body_impact.wav (Kenney.nl, CC0-1.0)

Output: 0.3400 s (16,320 samples @ 48,000 Hz, 16-bit PCM stereo), normalized to -1.50 dBFS peak,
registered and audited in `audio_library/manifest.json` + `CREDITOS_DESCRIPCION_YOUTUBE.txt`.
"""
from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List

import numpy as np
from scipy.signal import butter, sosfilt

LIB_ROOT = os.path.dirname(os.path.abspath(__file__))
if LIB_ROOT not in sys.path:
    sys.path.insert(0, LIB_ROOT)

from curate_download_library import (
    MANIFEST_PATH,
    SR,
    audit_and_write_manifest,
    read_wav_f32,
    write_wav_f32,
    write_youtube_credits,
)
from studio_mixer import _db_to_lin, _peaking_eq, _pitch_shift_stereo

OUT_REL_PATH = "sfx/transitions_ui/shorts_scroll_hook.wav"
OUT_WAV_PATH = os.path.join(LIB_ROOT, OUT_REL_PATH.replace("/", os.sep))

TOTAL_DUR_S = 0.3400
TOTAL_SAMPLES = int(round(TOTAL_DUR_S * SR))  # 16,320 samples @ 48 kHz
TARGET_PEAK_DBFS = -1.50

SOURCE_IDS = [
    "ui_button_tap",
    "ui_pop_bubble",
    "anime_shine",
    "whoosh_whip_pan",
    "whoosh_fast_01",
    "comedy_sub_boom",
    "heavy_body_impact",
]


def _butter_stereo(st: np.ndarray, fc: float, btype: str, order: int = 2) -> np.ndarray:
    sos = butter(order, max(15.0, min(SR * 0.47, fc)), btype=btype, fs=SR, output="sos")
    out = np.empty_like(st, dtype=np.float32)
    for ch in range(2):
        out[:, ch] = sosfilt(sos, st[:, ch].astype(np.float64)).astype(np.float32)
    return out


def _peaking_stereo(st: np.ndarray, f0: float, gain_db: float, q: float = 1.0) -> np.ndarray:
    out = np.empty_like(st, dtype=np.float32)
    for ch in range(2):
        out[:, ch] = _peaking_eq(st[:, ch], f0=f0, gain_db=gain_db, q=q, sr=SR)
    return out


def _peak_normalize(st: np.ndarray, target_peak: float = 1.0) -> np.ndarray:
    pk = float(np.max(np.abs(st)))
    if pk < 1e-8:
        return st.astype(np.float32)
    return (st * (target_peak / pk)).astype(np.float32)


def _trim_to_attack(st: np.ndarray, thresh_rel: float = 0.04, ramp_ms: float = 1.0) -> np.ndarray:
    """Strip leading pre-attack silence and apply a 1 ms raised-cosine micro-fade-in (zero DC click)."""
    mag = np.max(np.abs(st), axis=1)
    pk = float(np.max(mag))
    if pk < 1e-8:
        return st.astype(np.float32)
    idx = np.flatnonzero(mag >= pk * thresh_rel)
    start = int(idx[0]) if len(idx) > 0 else 0
    # Keep up to 16 samples (~0.33 ms) of natural pre-transient onset if available
    start = max(0, start - 16)
    trimmed = st[start:].copy().astype(np.float32)
    n_ramp = min(len(trimmed), max(8, int(round(ramp_ms * 0.001 * SR))))
    if n_ramp > 0:
        t_env = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, n_ramp, dtype=np.float32))
        trimmed[:n_ramp] *= t_env[:, None]
    return trimmed


def _apply_decay_window(st: np.ndarray, hold_s: float, end_s: float) -> np.ndarray:
    """Keep full level through `hold_s`, then apply raised-cosine fade-out to exact 0.0 at `end_s`."""
    n_end = min(len(st), max(16, int(round(end_s * SR))))
    out = st[:n_end].copy().astype(np.float32)
    i_hold = min(n_end, max(0, int(round(hold_s * SR))))
    n_fade = n_end - i_hold
    if n_fade > 0:
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, n_fade, dtype=np.float32)))
        out[i_hold:] *= fade[:, None]
    return out


def _mix_into(bus: np.ndarray, layer: np.ndarray, start_s: float, gain_db: float = 0.0) -> None:
    i0 = int(round(start_s * SR))
    if i0 >= len(bus) or len(layer) == 0:
        return
    if i0 < 0:
        layer = layer[-i0:]
        i0 = 0
    n = min(len(bus) - i0, len(layer))
    if n <= 0:
        return
    bus[i0 : i0 + n] += layer[:n] * _db_to_lin(gain_db)


def _band_rms_db(st: np.ndarray, f_lo: float, f_hi: float) -> float:
    mono = 0.5 * (st[:, 0].astype(np.float64) + st[:, 1].astype(np.float64))
    spec = np.fft.rfft(mono)
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / SR)
    mask = (freqs >= f_lo) & (freqs <= f_hi)
    # Parseval band RMS relative to full-scale
    e_band = (2.0 * np.sum(np.abs(spec[mask]) ** 2)) / (len(mono) ** 2)
    return float(10.0 * math.log10(max(1e-12, e_band)))


def build_shorts_scroll_hook() -> dict:
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    by_id: Dict[str, dict] = {a["id"]: a for a in manifest.get("assets", [])}

    srcs: Dict[str, np.ndarray] = {}
    for sid in SOURCE_IDS:
        if sid not in by_id:
            raise FileNotFoundError(f"Required CC0 source '{sid}' not found in {MANIFEST_PATH}")
        if by_id[sid].get("license") != "CC0-1.0":
            raise ValueError(f"Source '{sid}' is not CC0-1.0: {by_id[sid].get('license')}")
        p = os.path.join(LIB_ROOT, by_id[sid]["rel_path"].replace("/", os.sep))
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing CC0 source WAV on disk: {p}")
        srcs[sid] = read_wav_f32(p)

    # ------------------------------------------------------------------
    # Layer A (0.000 s): Crisp Tactile Transient + Bright Phone Sparkle
    # ------------------------------------------------------------------
    layer_a = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)

    tap = _trim_to_attack(srcs["ui_button_tap"], thresh_rel=0.08, ramp_ms=0.6)
    tap = _butter_stereo(tap, fc=320.0, btype="highpass", order=2)
    tap = _peak_normalize(tap, 1.0)
    _mix_into(layer_a, tap, start_s=0.000, gain_db=0.5)

    pop = _trim_to_attack(srcs["ui_pop_bubble"], thresh_rel=0.08, ramp_ms=0.8)
    pop = _pitch_shift_stereo(pop, 1.15)
    pop = _butter_stereo(pop, fc=380.0, btype="highpass", order=2)
    pop = _apply_decay_window(pop, hold_s=0.032, end_s=0.088)
    pop = _peak_normalize(pop, 1.0)
    _mix_into(layer_a, pop, start_s=0.001, gain_db=-1.2)

    # anime_shine peaks around ~279 ms; lock onto the bright shimmer onset (thresh_rel=0.20)
    shine = _trim_to_attack(srcs["anime_shine"], thresh_rel=0.20, ramp_ms=1.5)
    shine = _apply_decay_window(shine, hold_s=0.075, end_s=0.220)
    shine = _butter_stereo(shine, fc=4100.0, btype="highpass", order=4)
    shine = _peak_normalize(shine, 1.0)
    _mix_into(layer_a, shine, start_s=0.002, gain_db=-2.2)

    # ------------------------------------------------------------------
    # Layer B (0.018 s): Energetic Whip-Whoosh + Vocal-Pocket EQ Carve
    # ------------------------------------------------------------------
    layer_b = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)

    whip = _trim_to_attack(srcs["whoosh_whip_pan"], thresh_rel=0.04, ramp_ms=1.2)
    whip = _pitch_shift_stereo(whip, 1.06)
    whip = _peak_normalize(whip, 1.0)
    _mix_into(layer_b, whip, start_s=0.018, gain_db=-1.2)

    fast = _trim_to_attack(srcs["whoosh_fast_01"], thresh_rel=0.04, ramp_ms=1.2)
    fast = _peak_normalize(fast, 1.0)
    # 2.2 ms stereo Haas offset on right channel for wide zoom sensation
    haas = int(round(0.0022 * SR))
    fast_wide = np.zeros((len(fast) + haas, 2), dtype=np.float32)
    fast_wide[: len(fast), 0] = fast[:, 0]
    fast_wide[haas : haas + len(fast), 1] = fast[:, 1]
    _mix_into(layer_b, fast_wide, start_s=0.022, gain_db=-3.5)

    # Carve vocal band (250 Hz - 3.8 kHz) and finish cleanly by 0.170 s
    layer_b = _peaking_stereo(layer_b, f0=650.0, gain_db=-4.5, q=0.90)
    layer_b = _peaking_stereo(layer_b, f0=1650.0, gain_db=-6.5, q=0.85)
    layer_b = _apply_decay_window(layer_b, hold_s=0.105, end_s=0.170)
    if len(layer_b) < TOTAL_SAMPLES:
        layer_b = np.pad(layer_b, ((0, TOTAL_SAMPLES - len(layer_b)), (0, 0)))

    # ------------------------------------------------------------------
    # Layer C (0.004 s): Tight Clean Mono Sub-Punch (< 140 Hz)
    # ------------------------------------------------------------------
    layer_c = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)

    # comedy_sub_boom swells to its hit at ~290 ms; lock right onto the sub impact onset
    sub_boom = _trim_to_attack(srcs["comedy_sub_boom"], thresh_rel=0.25, ramp_ms=1.2)
    sub_boom = _peak_normalize(sub_boom, 1.0)
    body_hit = _trim_to_attack(srcs["heavy_body_impact"], thresh_rel=0.10, ramp_ms=1.0)
    body_hit = _peak_normalize(body_hit, 1.0)

    _mix_into(layer_c, sub_boom, start_s=0.004, gain_db=0.0)
    _mix_into(layer_c, body_hit, start_s=0.004, gain_db=-1.5)

    # Mono-center sub-punch for maximum low-end coherence & zero phase cancel
    c_mono = 0.5 * (layer_c[:, 0] + layer_c[:, 1])
    layer_c = np.stack([c_mono, c_mono], axis=1)
    # Tight 0.250 s envelope before low-pass, then 32 Hz HP + 130 Hz 4th-order LP
    layer_c = _apply_decay_window(layer_c, hold_s=0.085, end_s=0.250)
    if len(layer_c) < TOTAL_SAMPLES:
        layer_c = np.pad(layer_c, ((0, TOTAL_SAMPLES - len(layer_c)), (0, 0)))
    layer_c = _butter_stereo(layer_c, fc=32.0, btype="highpass", order=2)
    layer_c = _butter_stereo(layer_c, fc=130.0, btype="lowpass", order=4)
    # Post-filter smooth tail to exact 0.0 by 0.290 s
    layer_c = _apply_decay_window(layer_c, hold_s=0.095, end_s=0.290)
    if len(layer_c) < TOTAL_SAMPLES:
        layer_c = np.pad(layer_c, ((0, TOTAL_SAMPLES - len(layer_c)), (0, 0)))
    layer_c = _peak_normalize(layer_c, _db_to_lin(-1.0))

    # ------------------------------------------------------------------
    # Final Stereo Sum + 15 ms Tail Fade + -1.50 dBFS Peak Normalization
    # ------------------------------------------------------------------
    mix = (layer_a + layer_b + layer_c).astype(np.float32)
    n_tail = int(round(0.015 * SR))
    tail_env = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, n_tail, dtype=np.float32)))
    mix[-n_tail:] *= tail_env[:, None]

    # Re-apply micro 0.6 ms start ramp on final sum to ensure sample 0 == 0.0
    n_head = int(round(0.0006 * SR))
    head_env = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, n_head, dtype=np.float32))
    mix[:n_head] *= head_env[:, None]

    mix = _peak_normalize(mix, _db_to_lin(TARGET_PEAK_DBFS))
    write_wav_f32(OUT_WAV_PATH, mix)

    # Diagnostics
    mag = np.max(np.abs(mix), axis=1)
    peak_idx = int(np.argmax(mag))
    peak_ms = 1000.0 * peak_idx / float(SR)
    peak_db = 20.0 * math.log10(max(1e-12, float(mag[peak_idx])))
    rms_db = 10.0 * math.log10(max(1e-12, float(np.mean(mix ** 2))))
    clip_frac = float(np.mean(np.abs(mix) >= 0.999))

    band_sub = _band_rms_db(mix, 32.0, 140.0)
    band_vox = _band_rms_db(mix, 250.0, 3800.0)
    band_hi = _band_rms_db(mix, 4000.0, 12000.0)

    # Tail check in 0.120..0.340 s (after Kiro's first spoken word starts)
    i_120 = int(round(0.120 * SR))
    vox_after_120 = _band_rms_db(mix[i_120:], 250.0, 3800.0)

    print(
        f"[BUILD] Wrote {OUT_WAV_PATH}\n"
        f"  Duration : {len(mix) / SR:.4f}s ({len(mix)} samples @ {SR} Hz stereo)\n"
        f"  Peak     : {peak_db:.2f} dBFS @ {peak_ms:.2f} ms (sample {peak_idx}) | RMS: {rms_db:.2f} dBFS | clip={clip_frac:.6f}\n"
        f"  Bands    : sub(32-140Hz)={band_sub:.2f} dB | mid(250-3800Hz)={band_vox:.2f} dB | sparkle(4-12kHz)={band_hi:.2f} dB\n"
        f"  Vocal-pocket clarity after 0.120s (250-3800Hz): {vox_after_120:.2f} dB",
        flush=True,
    )

    # ------------------------------------------------------------------
    # Register in audio_library/manifest.json & audit full library
    # ------------------------------------------------------------------
    src_pages = "; ".join(dict.fromkeys(by_id[s]["source_page_url"] for s in SOURCE_IDS))
    src_urls = "; ".join(f"{s}:{by_id[s]['rel_path']}" for s in SOURCE_IDS)
    src_authors = ", ".join(dict.fromkeys(by_id[s]["author"] for s in SOURCE_IDS))

    hook_entry = {
        "id": "shorts_scroll_hook",
        "rel_path": OUT_REL_PATH,
        "kind": "sfx",
        "category": "transitions_ui",
        "description": (
            "Kiro Blox signature 0:00 YouTube Shorts scroll-stopper hook (~0.34s): "
            "crisp tactile pop+sparkle (>4.1 kHz) at 0.000s, fast whip-whoosh at 0.018s with vocal-pocket carve, "
            "and tight mono sub-punch (<130 Hz) leaving 250 Hz-3.8 kHz open for speech at 0.12s."
        ),
        "title": "Kiro Blox Signature Shorts Scroll-Stopper Hook (Multi-Layer CC0-1.0 Foley Composite)",
        "author": f"Kiro Blox Sound Design from CC0-1.0 sources ({src_authors})",
        "license": "CC0-1.0",
        "attribution_required": False,
        "attribution_text": "",
        "source_url": src_urls,
        "source_page_url": src_pages,
        "monetization_note": (
            "100% CC0 1.0 Public Domain composite built strictly from verified CC0-1.0 recordings in audio_library/sfx/ "
            "(zero synthetic oscillators). Monetizable en YouTube sin atribución ni Content ID."
        ),
    }

    assets: List[dict] = [a for a in manifest.get("assets", []) if a.get("id") != "shorts_scroll_hook"]
    # Insert right at the end of transitions_ui entries for clean organization
    insert_idx = len(assets)
    for idx, a in enumerate(assets):
        if a.get("kind") == "sfx" and a.get("category") == "transitions_ui":
            insert_idx = idx + 1
    assets.insert(insert_idx, hook_entry)

    new_manifest = audit_and_write_manifest(assets)
    write_youtube_credits(new_manifest)

    s = new_manifest["summary"]
    print(
        f"[MANIFEST] Audited OK: total={s['total_assets']} | bgm={s['bgm_count']} | "
        f"sfx={s['sfx_count']} | cc0={s['cc0_count']} | attr_req={s['attribution_required_count']}",
        flush=True,
    )
    return new_manifest


if __name__ == "__main__":
    build_shorts_scroll_hook()
