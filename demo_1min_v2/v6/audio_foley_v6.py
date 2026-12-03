"""
Motor Roblox Studio V6 — Studio-Grade Foley, Anime SFX Bank, Dynamic Stereo BGM,
Editorial Comedy Music-Stop & EBU R128 Mastering (`demo_1min_v2/v6/audio_foley_v6.py`).

Produces ONLY owned V6 audio deliverables:
  1. `demo_1min_v2/v6/sfx_bank/*.wav` (14 studio-grade 48 kHz 16-bit stereo WAVs)
  2. `demo_1min_v2/v6/sfx_cue_sheet_v6.json` (word- & animation-locked SFXEvent cue sheet)
  3. `demo_1min_v2/v6/mix_final_v6.wav` (48 kHz stereo PCM16, -14.5 LUFS, TP <= -1.5 dBFS,
     exact duration matching READ-ONLY `demo_1min_v2/audio/voice_master.wav`)

READ-ONLY inputs (NEVER modified):
  - `demo_1min_v2/audio/voice_master.wav`
  - `demo_1min_v2/audio/alignment.json`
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
import wave
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import butter, lfilter, resample_poly, sosfilt, sosfiltfilt

# Support both package import (`demo_1min_v2.v6.audio_foley_v6`) and direct script run
V6_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO_ROOT = os.path.dirname(V6_DIR)
if V6_DIR not in sys.path:
    sys.path.insert(0, V6_DIR)

try:
    from demo_1min_v2.v6.contracts_v6 import BLOCK_TIMINGS, SFXEvent, TOTAL_DURATION
except ImportError:
    from contracts_v6 import BLOCK_TIMINGS, SFXEvent, TOTAL_DURATION

SR: int = 48000

VOICE_MASTER_PATH = os.path.join(DEMO_ROOT, "audio", "voice_master.wav")
ALIGNMENT_PATH = os.path.join(DEMO_ROOT, "audio", "alignment.json")

SFX_BANK_DIR = os.path.join(V6_DIR, "sfx_bank")
CUE_SHEET_PATH = os.path.join(V6_DIR, "sfx_cue_sheet_v6.json")
MIX_OUT_PATH = os.path.join(V6_DIR, "mix_final_v6.wav")

WINGET_FFMPEG = (
    r"C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe"
)
FFMPEG_BIN = WINGET_FFMPEG if os.path.exists(WINGET_FFMPEG) else (shutil.which("ffmpeg") or WINGET_FFMPEG)

# Exact Patch 2.0 Comedy Music-Stop timestamps (verified against alignment.json + B010/B011 waveform):
# - B010 starts 61.5716, ends 69.0975 (dur = 7.5259). At p=0.48 (65.1840s) the visual freeze/desat hits!
# - B011 "¿Cinco gramos?" (69.237..70.237) + <sigh> (70.237..70.48) play in 100% DEAD SILENT BGM!
# - At 70.5570s Kiro slams into "¡Con cinco gramos no puedo intercambiar ni un clip!" and cheeky outro hits!
MUSIC_STOP_DEFAULT_S: float = round(BLOCK_TIMINGS["B010"][0] + (BLOCK_TIMINGS["B010"][1] - BLOCK_TIMINGS["B010"][0]) * 0.48, 4)
MUSIC_RESUME_DEFAULT_S: float = 70.5570

REQUIRED_SFX_FILES: List[str] = [
    "cloth_rustle.wav",
    "step_marble.wav",
    "step_wood.wav",
    "wheel_tick_stop.wav",
    "tear_splash.wav",
    "solar_blade_cleave.wav",
    "crimson_crystal_hum.wav",
    "swap_lightning_subdrop.wav",
    "gomita_boing_expand.wav",
    "sky_launch_whistle.wav",
    "confetti_pop_cheer.wav",
    "vinyl_record_scratch.wav",
    "cut_soft_whoosh.wav",
    "ui_card_tick.wav",
]


# ===========================================================================
# 1. WAV I/O & STUDIO DSP PRIMITIVES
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


def _midi_to_hz(m: float) -> float:
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _sos_bp(sig: np.ndarray, lo: float, hi: float, order: int = 2, zero_phase: bool = False) -> np.ndarray:
    lo_c = max(15.0, min(SR * 0.46, lo))
    hi_c = max(lo_c + 20.0, min(SR * 0.48, hi))
    sos = butter(order, [lo_c, hi_c], btype="bandpass", fs=SR, output="sos")
    fn = sosfiltfilt if zero_phase and len(sig) > 32 else sosfilt
    return fn(sos, sig.astype(np.float64)).astype(np.float32)


def _sos_lp(sig: np.ndarray, fc: float, order: int = 2, zero_phase: bool = False) -> np.ndarray:
    fc_c = max(25.0, min(SR * 0.48, fc))
    sos = butter(order, fc_c, btype="lowpass", fs=SR, output="sos")
    fn = sosfiltfilt if zero_phase and len(sig) > 32 else sosfilt
    return fn(sos, sig.astype(np.float64)).astype(np.float32)


def _sos_hp(sig: np.ndarray, fc: float, order: int = 2, zero_phase: bool = False) -> np.ndarray:
    fc_c = max(15.0, min(SR * 0.46, fc))
    sos = butter(order, fc_c, btype="highpass", fs=SR, output="sos")
    fn = sosfiltfilt if zero_phase and len(sig) > 32 else sosfilt
    return fn(sos, sig.astype(np.float64)).astype(np.float32)


def _peaking_eq(sig: np.ndarray, f0: float, gain_db: float, q: float = 1.2, sr: int = SR) -> np.ndarray:
    """RBJ Audio EQ Cookbook peaking bell biquad filter (clean vocal pocket sculpting)."""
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


def _pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Paul Kellet 7-pole pink noise filter (warm 1/f spectral balance, zero metallic hiss)."""
    w = rng.standard_normal(n).astype(np.float64)
    # Spectral 1/sqrt(f) shaping in FFT domain (exact, vectorized, super fast!)
    spec = np.fft.rfft(w)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    scale = 1.0 / np.maximum(freqs, 25.0) ** 0.52
    scale[0] = 0.0
    pink = np.fft.irfft(spec * scale, n=n).astype(np.float32)
    pink /= (np.std(pink) + 1e-8)
    return pink


def _modal_resonator(
    exc: np.ndarray,
    modes: List[Tuple[float, float, float]],
    sr: int = SR,
) -> np.ndarray:
    """
    Excite a bank of physically modeled 2-pole resonant modes `(freq_hz, decay_tau_s, amp)`.
    Produces organic wood, marble, metal, brass, and glass resonances with zero synthetic beep feel.
    """
    exc64 = exc.astype(np.float64)
    out = np.zeros(len(exc), dtype=np.float64)
    for freq, tau, amp in modes:
        if freq <= 20.0 or freq >= sr * 0.47 or tau <= 0.0005:
            continue
        r = math.exp(-1.0 / (tau * sr))
        w = 2.0 * math.pi * freq / sr
        # Gain normalized by pole bandwidth so resonant peaks stay balanced across frequencies
        g = (1.0 - r) * math.sqrt(max(0.05, math.sin(w)))
        b = np.array([g, 0.0, -g * r], dtype=np.float64)
        a = np.array([1.0, -2.0 * r * math.cos(w), r * r], dtype=np.float64)
        out += amp * lfilter(b, a, exc64)
    return out.astype(np.float32)


def _waveguide_comb(exc: np.ndarray, freq_hz: float, decay_s: float, damp: float = 0.28) -> np.ndarray:
    """Damped digital waveguide resonator for shimmering metallic blade rings & strings."""
    delay = max(8, int(round(SR / max(40.0, freq_hz))))
    rt_cycles = max(1.0, decay_s * freq_hz)
    fb = min(0.996, 10.0 ** (-3.0 / rt_cycles))
    # Approximate one-pole loop damping via IIR comb with smoothed feedback tap:
    # y[n] - fb*(1-damp)*y[n-D] - fb*damp*y[n-D-1] = x[n]
    a = np.zeros(delay + 2, dtype=np.float64)
    a[0] = 1.0
    a[delay] = -fb * (1.0 - damp)
    a[delay + 1] = -fb * damp
    b = np.array([1.0], dtype=np.float64)
    return lfilter(b, a, exc.astype(np.float64)).astype(np.float32)


def _swept_bp_noise(
    n: int,
    f_curve: np.ndarray,
    bw_ratio: float,
    rng: np.random.Generator,
    pink: bool = True,
) -> np.ndarray:
    """
    Time-varying resonant bandpass noise sweep using overlap-add short frames (12ms hop).
    Yields silky cloth snaps, Doppler whooshes, and pneumatic air bursts with zero zipper artifacts!
    """
    src = _pink_noise(n, rng) if pink else rng.standard_normal(n).astype(np.float32)
    hop = 256
    win_len = 512
    hann = np.hanning(win_len).astype(np.float32)
    out = np.zeros(n, dtype=np.float32)
    wsum = np.zeros(n, dtype=np.float32)

    for start in range(0, n, hop):
        end = min(n, start + win_len)
        seg = np.zeros(win_len, dtype=np.float32)
        seg[: end - start] = src[start:end]
        fc = float(f_curve[min(n - 1, start + (end - start) // 2)])
        lo = max(30.0, fc * (1.0 - bw_ratio * 0.5))
        hi = min(SR * 0.47, fc * (1.0 + bw_ratio * 0.85))
        if hi <= lo + 25.0:
            hi = min(SR * 0.47, lo + 40.0)
        filt = _sos_bp(seg, lo, hi, order=2, zero_phase=False) * hann
        out[start:end] += filt[: end - start]
        wsum[start:end] += hann[: end - start]

    out /= np.maximum(wsum, 1e-4)
    return out


def _stereo_widen(
    mono: np.ndarray,
    delay_ms: float = 0.75,
    room_taps: Optional[List[Tuple[float, float, float]]] = None,
    width: float = 0.35,
) -> np.ndarray:
    """Convert mono foley into rich natural stereo via micro-Haas + studio early reflections."""
    n = len(mono)
    L = mono.copy().astype(np.float32)
    R = mono.copy().astype(np.float32)

    d = max(1, int(round(delay_ms * 0.001 * SR)))
    if d < n:
        # Subtle mid-side decorrelation keeping low frequencies phase-coherent (<220 Hz mono!)
        hi_band = _sos_hp(mono, 260.0, order=2)
        side = np.zeros(n, dtype=np.float32)
        side[d:] = hi_band[:-d]
        L += side * (width * 0.55)
        R -= side * (width * 0.55)

    if room_taps:
        for ms, gain, pan in room_taps:
            off = int(round(ms * 0.001 * SR))
            if 0 < off < n:
                ref = _sos_lp(mono[:-off], 4200.0, order=1) * gain
                gl = math.cos((pan + 1.0) * math.pi * 0.25)
                gr = math.sin((pan + 1.0) * math.pi * 0.25)
                L[off:] += ref * gl
                R[off:] += ref * gr

    return np.stack([L, R], axis=1).astype(np.float32)


def _finalize_sfx(st: np.ndarray, target_peak_db: float = -1.5, fade_in_ms: float = 2.0, fade_out_ms: float = 12.0) -> np.ndarray:
    """DC-block, warm-limit, micro-fade edges, and normalize cleanly to target peak."""
    if st.ndim == 1:
        st = np.stack([st, st], axis=1)
    out = st.astype(np.float32).copy()
    # Gentle DC removal
    out[:, 0] = _sos_hp(out[:, 0], 22.0, order=1)
    out[:, 1] = _sos_hp(out[:, 1], 22.0, order=1)
    # Soft analog warmth ceiling
    peak = float(np.max(np.abs(out)) + 1e-9)
    out /= peak
    out = np.tanh(out * 1.15) / math.tanh(1.15)
    target = _db_to_lin(target_peak_db)
    out *= target / (float(np.max(np.abs(out))) + 1e-9)
    n = len(out)
    fi = min(n // 4, max(4, int(round(fade_in_ms * 0.001 * SR))))
    fo = min(n // 3, max(8, int(round(fade_out_ms * 0.001 * SR))))
    out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    out[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))[:, None]
    return out.astype(np.float32)


# ===========================================================================
# 2. STUDIO-GRADE 14-FILE FOLEY & ANIME SFX BANK SYNTHESIS (48 kHz, 16-bit)
# ===========================================================================
def synth_cloth_rustle() -> np.ndarray:
    """Tactile jacket/fedora sleeve snap with dual woven friction formants + air flap."""
    dur = 0.25
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1001)
    rng_r = np.random.default_rng(1002)

    # Two overlapping fabric fold impulses (snappy acceleration -> settle)
    env_main = (
        np.exp(-((t - 0.055) / 0.036) ** 2) * 0.95
        + np.exp(-((t - 0.125) / 0.055) ** 2) * 0.58
    ) * np.minimum(1.0, t / 0.008) * np.minimum(1.0, (dur - t) / 0.045)

    # Micro-texture amplitude ripple (fabric weave folds rubbing)
    tex = 0.72 + 0.28 * np.sin(2.0 * np.pi * 62.0 * t + 0.5 * np.sin(2.0 * np.pi * 17.0 * t))

    f_hi = 1150.0 + 1350.0 * np.exp(-((t - 0.05) / 0.045) ** 2)
    f_lo = 310.0 + 340.0 * np.exp(-((t - 0.06) / 0.05) ** 2)

    L = (
        _swept_bp_noise(n, f_hi, 0.75, rng_l, pink=True) * 0.65
        + _swept_bp_noise(n, f_lo, 0.90, rng_l, pink=True) * 0.55
    ) * env_main * tex
    R = (
        _swept_bp_noise(n, f_hi * 1.03, 0.75, rng_r, pink=True) * 0.65
        + _swept_bp_noise(n, f_lo * 0.97, 0.90, rng_r, pink=True) * 0.55
    ) * env_main * tex

    # Subtle fabric air-snap thump
    thump = np.sin(2.0 * np.pi * np.cumsum(165.0 - 75.0 * (t / dur)) / SR) * np.exp(-((t - 0.048) / 0.022) ** 2) * 0.16
    st = np.stack([L * 0.78 + R * 0.22 + thump, R * 0.78 + L * 0.22 + thump], axis=1)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=3.0, fade_out_ms=25.0)


def synth_step_marble() -> np.ndarray:
    """Crisp heel-toe sneaker/boot step on polished Guild Hall / Coliseo marble."""
    dur = 0.24
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(1003)

    # Heel click at t=0.004s + softer sole tap at t=0.044s
    exc = np.zeros(n, dtype=np.float32)
    h0, h1 = int(0.004 * SR), int(0.014 * SR)
    s0, s1 = int(0.044 * SR), int(0.062 * SR)
    exc[h0:h1] = rng.standard_normal(h1 - h0).astype(np.float32) * np.exp(-np.linspace(0, 6.5, h1 - h0))
    exc[s0:s1] += 0.52 * rng.standard_normal(s1 - s0).astype(np.float32) * np.exp(-np.linspace(0, 5.0, s1 - s0))

    # Marble stone modal bank (dense bright stone ring + sub floor thump)
    marble_modes = [
        (295.0, 0.022, 0.55),
        (640.0, 0.018, 0.65),
        (1380.0, 0.014, 0.72),
        (2590.0, 0.011, 0.58),
        (4150.0, 0.008, 0.36),
    ]
    stone = _modal_resonator(exc, marble_modes)
    thump = (
        np.sin(2.0 * np.pi * (128.0 * np.exp(-t * 36.0) + 58.0) * t)
        * np.exp(-t * 34.0) * np.minimum(1.0, t / 0.003) * 0.42
    )
    scuff = _sos_bp(exc, 1600.0, 5400.0) * 0.35
    mono = stone + thump + scuff

    # Bright marble hall early reflections
    taps = [(11.5, 0.26, -0.45), (19.0, 0.20, 0.52), (31.0, 0.14, -0.35), (47.0, 0.09, 0.40)]
    st = _stereo_widen(mono, delay_ms=0.5, room_taps=taps, width=0.28)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=1.0, fade_out_ms=28.0)


def synth_step_wood() -> np.ndarray:
    """Warm hollow wood plank footstep for the Harbor Cafe floor."""
    dur = 0.24
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(1004)

    exc = np.zeros(n, dtype=np.float32)
    h0, h1 = int(0.004 * SR), int(0.016 * SR)
    s0, s1 = int(0.048 * SR), int(0.068 * SR)
    exc[h0:h1] = _sos_lp(rng.standard_normal(h1 - h0).astype(np.float32), 2800.0) * np.exp(-np.linspace(0, 5.2, h1 - h0))
    exc[s0:s1] += 0.58 * _sos_lp(rng.standard_normal(s1 - s0).astype(np.float32), 2200.0) * np.exp(-np.linspace(0, 4.5, s1 - s0))

    # Hollow wooden floorboard modal bank (warm lower cavity + spruce knock)
    wood_modes = [
        (112.0, 0.042, 0.85),
        (238.0, 0.032, 0.78),
        (485.0, 0.022, 0.55),
        (870.0, 0.015, 0.38),
        (1640.0, 0.010, 0.22),
    ]
    plank = _modal_resonator(exc, wood_modes)
    body = np.sin(2.0 * np.pi * (95.0 * np.exp(-t * 28.0) + 52.0) * t) * np.exp(-t * 26.0) * 0.45
    scuff = _sos_bp(exc, 900.0, 2900.0) * 0.28
    mono = plank + body + scuff

    taps = [(9.0, 0.22, -0.35), (17.5, 0.14, 0.38), (28.0, 0.08, -0.25)]
    st = _stereo_widen(mono, delay_ms=0.6, room_taps=taps, width=0.25)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=1.5, fade_out_ms=30.0)


def synth_wheel_tick_stop() -> np.ndarray:
    """Physical wooden/brass Guild Rank Wheel spinning and decelerating to a dead stop on Rank F."""
    dur = 1.65
    n = int(dur * SR)
    rng = np.random.default_rng(1005)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # Decelerating peg times (realistic friction curve ending dramatically at ~1.42s)
    peg_times = []
    pos = 0.02
    dt_step = 0.034
    while pos < 1.38:
        peg_times.append(pos)
        pos += dt_step
        dt_step *= 1.155
    # Final heavy landing peg on Rank F!
    peg_times.append(min(1.48, pos + 0.04))

    for idx, pt in enumerate(peg_times):
        is_final = (idx == len(peg_times) - 1)
        i0 = int(pt * SR)
        seg_n = min(n - i0, int(0.18 * SR))
        if seg_n < 120:
            continue
        exc = np.zeros(seg_n, dtype=np.float32)
        imp_len = int(0.0045 * SR)
        exc[:imp_len] = rng.standard_normal(imp_len).astype(np.float32) * np.exp(-np.linspace(0, 6.0, imp_len))

        # Slight pitch & velocity humanization per wooden/brass peg
        p_jitter = float(rng.uniform(0.95, 1.06)) if not is_final else 0.78
        vel = (0.58 + 0.35 * (idx / max(1, len(peg_times) - 1))) if not is_final else 1.25
        modes = [
            (410.0 * p_jitter, 0.018 if not is_final else 0.045, 0.65),
            (1160.0 * p_jitter, 0.014 if not is_final else 0.032, 0.85),
            (2420.0 * p_jitter, 0.010 if not is_final else 0.022, 0.62),
            (4650.0 * p_jitter, 0.006 if not is_final else 0.014, 0.32),
        ]
        click = _modal_resonator(exc, modes) * vel
        if is_final:
            # Weighty wooden flap settle + comical low "thud-clunk" on Rank F!
            tt = np.arange(seg_n, dtype=np.float32) / SR
            clunk = np.sin(2.0 * np.pi * (175.0 * np.exp(-tt * 28.0) + 74.0) * tt) * np.exp(-tt * 19.0) * 0.72
            click = click + clunk

        pan = math.sin(idx * 0.7) * 0.16 if not is_final else 0.0
        L[i0 : i0 + seg_n] += click * math.cos((pan + 1.0) * math.pi * 0.25)
        R[i0 : i0 + seg_n] += click * math.sin((pan + 1.0) * math.pi * 0.25)

    # Subtle spinning wooden bearing hum fading out smoothly as wheel slows down
    t_all = np.arange(n, dtype=np.float32) / SR
    spin_env = np.clip(1.0 - t_all / 1.44, 0.0, 1.0) ** 1.4
    bearing = _sos_bp(_pink_noise(n, rng), 180.0, 520.0) * spin_env * 0.09
    L += bearing
    R += bearing * 0.92
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.5, fade_in_ms=2.0, fade_out_ms=35.0)


def synth_tear_splash() -> np.ndarray:
    """Expressive anime waterfall-tears cascading onto polished marble (Minnaert bubble drops + wet splash)."""
    dur = 0.78
    n = int(dur * SR)
    rng = np.random.default_rng(1006)
    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # 16 staggered organic water drops with rising Minnaert bubble resonance + soft spray
    drop_times = np.sort(rng.uniform(0.01, 0.56, size=16))
    for k, dt0 in enumerate(drop_times):
        i0 = int(dt0 * SR)
        d_len = min(n - i0, int(rng.uniform(0.055, 0.12) * SR))
        if d_len < 200:
            continue
        td = np.arange(d_len, dtype=np.float32) / SR
        f0 = float(rng.uniform(460.0, 1180.0))
        f1 = f0 * float(rng.uniform(1.65, 2.35))
        # Physically inspired Minnaert upward pitch glide of collapsing air bubble in water!
        f_inst = f0 + (f1 - f0) * (1.0 - np.exp(-td * 48.0))
        bubble = np.sin(2.0 * np.pi * np.cumsum(f_inst) / SR) * np.minimum(1.0, td / 0.0025) * np.exp(-td * rng.uniform(32.0, 56.0))

        # Micro water spray burst on marble
        spray_n = _sos_bp(rng.standard_normal(d_len).astype(np.float32), 2100.0, 7400.0)
        spray = spray_n * np.exp(-td * 42.0) * 0.36
        # Soft puddle resonance
        puddle = _modal_resonator(spray * 0.6, [(520.0, 0.025, 0.35), (1040.0, 0.018, 0.25)])
        amp = float(rng.uniform(0.45, 0.95)) * (1.0 if k < 12 else 0.72)
        drop = (bubble * 0.78 + spray + puddle) * amp
        pan = float(rng.uniform(-0.46, 0.46))
        L[i0 : i0 + d_len] += drop * math.cos((pan + 1.0) * math.pi * 0.25)
        R[i0 : i0 + d_len] += drop * math.sin((pan + 1.0) * math.pi * 0.25)

    # Gentle waterfall pour bed underneath
    t_all = np.arange(n, dtype=np.float32) / SR
    pour_env = np.minimum(1.0, t_all / 0.08) * np.exp(-np.maximum(0.0, t_all - 0.14) * 3.8)
    pour_l = _sos_bp(_pink_noise(n, rng), 1100.0, 5200.0) * pour_env * 0.22
    pour_r = _sos_bp(_pink_noise(n, rng), 1200.0, 5400.0) * pour_env * 0.22
    st = np.stack([L + pour_l, R + pour_r], axis=1)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=5.0, fade_out_ms=45.0)


def synth_solar_blade_cleave() -> np.ndarray:
    """Heroic greatsword cleave: weighted Doppler air slash + waveguide steel ring + solar flare."""
    dur = 0.95
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1007)
    rng_r = np.random.default_rng(1008)

    # 1. Heavy Doppler blade air cleave (peak velocity at t=0.14s)
    f_air = 220.0 + 2350.0 * np.exp(-((t - 0.13) / 0.075) ** 2)
    env_air = np.minimum(1.0, t / 0.045) * np.exp(-np.maximum(0.0, t - 0.12) * 5.8)
    air_l = _swept_bp_noise(n, f_air, 0.85, rng_l, pink=True) * env_air
    air_r = _swept_bp_noise(n, f_air * 1.04, 0.85, rng_r, pink=True) * env_air
    # Dynamic L -> R spatial slash pan with coherent stereo core (no phasey noise!)
    air_core = 0.65 * air_l + 0.35 * air_r
    air_l_c = 0.72 * air_core + 0.28 * air_l
    air_r_c = 0.72 * air_core + 0.28 * air_r
    pan_sweep = np.clip(-0.52 + (t / 0.36) * 1.04, -0.52, 0.52)
    air_L = air_l_c * np.cos((pan_sweep + 1.0) * np.pi * 0.25)
    air_R = air_r_c * np.sin((pan_sweep + 1.0) * np.pi * 0.25)

    # 2. Digital waveguide + detuned inharmonic steel blade ring
    exc_ring = np.zeros(n, dtype=np.float32)
    i_apex = int(0.095 * SR)
    imp_n = int(0.032 * SR)
    exc_ring[i_apex : i_apex + imp_n] = _sos_bp(rng_l.standard_normal(imp_n).astype(np.float32), 800.0, 7200.0) * np.hanning(imp_n)

    wg_l = _waveguide_comb(exc_ring, 742.0, decay_s=0.68, damp=0.34) * 0.42
    wg_r = _waveguide_comb(exc_ring, 748.5, decay_s=0.68, damp=0.34) * 0.42

    steel_modes_l = [
        (1118.0, 0.34, 0.55),
        (1782.0, 0.28, 0.48),
        (2945.0, 0.22, 0.36),
        (4590.0, 0.14, 0.24),
    ]
    steel_modes_r = [
        (1124.0, 0.34, 0.55),
        (1791.0, 0.28, 0.48),
        (2932.0, 0.22, 0.36),
        (4618.0, 0.14, 0.24),
    ]
    ring_l = _modal_resonator(exc_ring, steel_modes_l) + wg_l
    ring_r = _modal_resonator(exc_ring, steel_modes_r) + wg_r

    # 3. Warm solar fire whoosh + low-end cleave weight (punchy 95 -> 44 Hz chest hit)
    t_hit = np.maximum(0.0, t - 0.10)
    mask_hit = (t >= 0.10).astype(np.float32)
    chest = (
        np.sin(2.0 * np.pi * np.cumsum(44.0 + 78.0 * np.exp(-t_hit * 24.0)) / SR)
        * np.minimum(1.0, t_hit / 0.005) * np.exp(-t_hit * 7.8) * mask_hit * 0.72
    )
    flare_env = np.minimum(1.0, t_hit / 0.03) * np.exp(-t_hit * 3.8) * mask_hit
    flare_l = _sos_bp(_pink_noise(n, rng_l), 320.0, 2600.0) * flare_env * 0.44
    flare_r = _sos_bp(_pink_noise(n, rng_r), 340.0, 2800.0) * flare_env * 0.44

    L = air_L * 0.85 + ring_l * 0.58 + flare_l + chest
    R = air_R * 0.85 + ring_r * 0.58 + flare_r + chest
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.2, fade_in_ms=4.0, fade_out_ms=65.0)


def synth_crimson_crystal_hum() -> np.ndarray:
    """Deep mysterious 180g Crimson Crystal macro reveal hum (warm sub-drone + quartz harmonic shimmer)."""
    dur = 2.65
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(1009)

    env = np.minimum(1.0, t / 0.34) * np.minimum(1.0, (dur - t) / 0.55)
    # Slow arcane breathing pulse
    pulse = 0.76 + 0.24 * np.sin(2.0 * np.pi * 1.15 * t - 0.5)

    # Warm sub harmonic drone (D2 73.42 Hz + A2 110.0 Hz + subtle fifth warmth)
    sub = (
        0.65 * np.sin(2.0 * np.pi * 73.42 * t)
        + 0.32 * np.sin(2.0 * np.pi * 110.0 * t + 0.4)
        + 0.18 * np.sin(2.0 * np.pi * 146.83 * t)
    )
    sub = np.tanh(sub * 1.35) * 0.55

    # Stereo crystalline glass-harp partials with gentle detuned beating
    shimmer_l = np.zeros(n, dtype=np.float32)
    shimmer_r = np.zeros(n, dtype=np.float32)
    partials = [
        (587.33, 0.24, 0.7),   # D5
        (880.00, 0.20, 1.3),   # A5
        (1174.66, 0.16, 1.9),  # D6
        (1760.00, 0.11, 2.4),  # A6
        (2637.02, 0.06, 3.1),  # E7
    ]
    for idx, (f, amp, rate) in enumerate(partials):
        lfo_l = 0.65 + 0.35 * np.sin(2.0 * np.pi * (0.45 + 0.18 * idx) * t + idx)
        lfo_r = 0.65 + 0.35 * np.cos(2.0 * np.pi * (0.48 + 0.16 * idx) * t + idx * 1.3)
        shimmer_l += amp * lfo_l * np.sin(2.0 * np.pi * (f - rate * 0.45) * t)
        shimmer_r += amp * lfo_r * np.sin(2.0 * np.pi * (f + rate * 0.45) * t)

    # Subtle crystalline breath air halo
    air_l = _sos_bp(_pink_noise(n, rng), 1800.0, 6200.0) * 0.08 * pulse
    air_r = _sos_bp(_pink_noise(n, rng), 1900.0, 6500.0) * 0.08 * pulse

    # Subtle macro focus ping right at crystal lock-in (t=0.45s)
    exc = np.zeros(n, dtype=np.float32)
    p0 = int(0.42 * SR)
    exc[p0 : p0 + 160] = rng.standard_normal(160).astype(np.float32) * np.hanning(160)
    ping_l = _modal_resonator(exc, [(1174.66, 0.55, 0.35), (2349.32, 0.40, 0.22)])
    ping_r = _modal_resonator(exc, [(1178.0, 0.55, 0.35), (2344.0, 0.40, 0.22)])

    L = (sub + shimmer_l * 0.52 + air_l) * env * pulse + ping_l * 0.45
    R = (sub + shimmer_r * 0.52 + air_r) * env * pulse + ping_r * 0.45
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-2.5, fade_in_ms=60.0, fade_out_ms=140.0)


def synth_swap_lightning_subdrop() -> np.ndarray:
    """Signature climax Swap impact: vacuum finger-snap + electric arc crackle + 45 Hz pitch-swept sub-drop."""
    dur = 1.18
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1010)
    rng_r = np.random.default_rng(1011)

    # 1. Razor-sharp finger-snap / dimensional crack transient at t=0.008s
    i_snap = int(0.008 * SR)
    exc_snap = np.zeros(n, dtype=np.float32)
    exc_snap[i_snap : i_snap + 180] = rng_l.standard_normal(180).astype(np.float32) * np.exp(-np.linspace(0, 6.5, 180))
    snap = _modal_resonator(exc_snap, [(1450.0, 0.012, 0.85), (2880.0, 0.010, 0.95), (5200.0, 0.007, 0.65)])

    # 2. Cinema 45 Hz pitch-swept sub-drop (122 Hz -> 45 Hz -> 34 Hz with warm harmonic punch!)
    t_sub = np.maximum(0.0, t - 0.008)
    m_sub = (t >= 0.008).astype(np.float32)
    f_sub = 34.0 + 11.0 * np.exp(-t_sub * 1.6) + 78.0 * np.exp(-t_sub * 18.0)
    ph_sub = 2.0 * np.pi * np.cumsum(f_sub) / SR
    env_sub = np.minimum(1.0, t_sub / 0.004) * np.exp(-t_sub * 2.55) * m_sub
    sub_clean = np.sin(ph_sub) + 0.22 * np.sin(2.0 * ph_sub) * np.exp(-t_sub * 6.0)
    sub_drop = np.tanh(sub_clean * 1.9) * env_sub * 0.95

    # 3. Stereo high-voltage swap lightning crackle (sparse micro-arcs across L/R!)
    arc_l = np.zeros(n, dtype=np.float32)
    arc_r = np.zeros(n, dtype=np.float32)
    for k in range(18):
        off = int((0.006 + k * 0.019 + rng_l.uniform(0, 0.009)) * SR)
        al = min(n - off, int(rng_l.uniform(0.012, 0.032) * SR))
        if al < 40:
            continue
        ta = np.arange(al, dtype=np.float32) / SR
        crackle = _sos_bp(rng_l.standard_normal(al).astype(np.float32), 2000.0, 10500.0) * np.exp(-ta * 85.0)
        z_freq = float(rng_l.uniform(1400.0, 3400.0))
        buzz = np.tanh(np.sin(2.0 * np.pi * z_freq * ta) * 2.4) * np.exp(-ta * 65.0) * 0.35
        decay_k = math.exp(-k * 0.16)
        pan = float(rng_l.uniform(-0.85, 0.85))
        seg = (crackle + buzz) * decay_k * 0.58
        arc_l[off : off + al] += seg * math.cos((pan + 1.0) * math.pi * 0.25)
        arc_r[off : off + al] += seg * math.sin((pan + 1.0) * math.pi * 0.25)

    # 4. Crystalline dimensional teleport shimmer (stereo opposing phase glides)
    f_tel_l = 820.0 + 1780.0 * np.exp(-t_sub * 14.0)
    f_tel_r = 740.0 + 1560.0 * np.exp(-t_sub * 13.0)
    tel_env = np.minimum(1.0, t_sub / 0.005) * np.exp(-t_sub * 8.5) * m_sub
    tel_l = np.sin(2.0 * np.pi * np.cumsum(f_tel_l) / SR) * tel_env * 0.28
    tel_r = np.sin(2.0 * np.pi * np.cumsum(f_tel_r) / SR) * tel_env * 0.28

    L = sub_drop + snap * 0.55 + arc_l * 0.72 + tel_l
    R = sub_drop + snap * 0.55 + arc_r * 0.72 + tel_r
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.0, fade_in_ms=1.0, fade_out_ms=80.0)


def synth_gomita_boing_expand() -> np.ndarray:
    """Juicy tactile gummy trampoline expansion: pneumatic inflate + deep elastic bass-boing + glossy squish."""
    dur = 0.92
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1012)
    rng_r = np.random.default_rng(1013)

    # 1. Rapid pneumatic expansion whoosh (0..0.14s)
    f_inf = 180.0 + 980.0 * np.clip(t / 0.13, 0.0, 1.0) ** 0.8
    env_inf = np.minimum(1.0, t / 0.015) * np.exp(-np.maximum(0.0, t - 0.09) * 16.0)
    inf_l = _swept_bp_noise(n, f_inf, 0.85, rng_l, pink=True) * env_inf * 0.45
    inf_r = _swept_bp_noise(n, f_inf * 1.04, 0.85, rng_r, pink=True) * env_inf * 0.45

    # 2. Fat elastic rubber-trampoline boing (warm damped pitch bounce, NOT thin sine!)
    t_b = np.maximum(0.0, t - 0.04)
    m_b = (t >= 0.04).astype(np.float32)
    f_base = 82.0 + 165.0 * (1.0 - np.exp(-t_b * 12.0)) + 58.0 * np.sin(2.0 * np.pi * 12.8 * t_b) * np.exp(-t_b * 3.4)
    ph = 2.0 * np.pi * np.cumsum(f_base) / SR
    boing_core = (
        0.72 * np.sin(ph)
        + 0.28 * np.sin(2.01 * ph) * np.exp(-t_b * 2.5)
        + 0.14 * np.sin(3.04 * ph) * np.exp(-t_b * 5.0)
    )
    boing_env = np.minimum(1.0, t_b / 0.008) * np.exp(-t_b * 3.5) * m_b
    boing = np.tanh(boing_core * 1.65) * boing_env * 0.88

    # 3. Impact slam thump + glossy jelly squish transient
    thump = np.sin(2.0 * np.pi * np.cumsum(42.0 + 82.0 * np.exp(-t_b * 28.0)) / SR) * np.exp(-t_b * 14.0) * m_b * 0.65
    exc_sq = np.zeros(n, dtype=np.float32)
    i_sq = int(0.04 * SR)
    exc_sq[i_sq : i_sq + 420] = rng_l.standard_normal(420).astype(np.float32) * np.hanning(420)
    squish = _modal_resonator(exc_sq, [(520.0, 0.032, 0.65), (960.0, 0.025, 0.55), (1780.0, 0.018, 0.35)])

    st_boing = _stereo_widen(boing + squish * 0.45, delay_ms=0.85, room_taps=[(14.0, 0.18, -0.35), (24.0, 0.14, 0.38)], width=0.36)
    L = st_boing[:, 0] + thump + inf_l
    R = st_boing[:, 1] + thump + inf_r
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.2, fade_in_ms=2.0, fade_out_ms=55.0)


def synth_sky_launch_whistle() -> np.ndarray:
    """Comedic anime Doppler sky-launch whistle with stereo flight arc + distant star twinkle."""
    dur = 1.85
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1014)
    rng_r = np.random.default_rng(1015)

    # 1. Catapult air thrust burst
    env_gust = np.minimum(1.0, t / 0.02) * np.exp(-t * 5.5)
    gust_l = _swept_bp_noise(n, 240.0 + 1300.0 * np.exp(-t * 6.0), 0.9, rng_l, pink=True) * env_gust * 0.55
    gust_r = _swept_bp_noise(n, 260.0 + 1350.0 * np.exp(-t * 6.0), 0.9, rng_r, pink=True) * env_gust * 0.55

    # 2. Breathy warm Doppler whistle arc (rises swiftly -> recedes far away!)
    u = np.clip(t / 1.48, 0.0, 1.0)
    f_wh = 1380.0 + 620.0 * np.exp(-((u - 0.12) / 0.12) ** 2) - 980.0 * (u ** 1.15)
    f_wh += 28.0 * np.sin(2.0 * np.pi * 7.5 * t) * (1.0 - 0.5 * u)
    ph = 2.0 * np.pi * np.cumsum(f_wh) / SR
    env_wh = np.minimum(1.0, t / 0.04) * np.clip(1.0 - (t / 1.52) ** 1.6, 0.0, 1.0)
    # Warm breathy flute-like timbre (fundamental + gentle breath noise tracking frequency)
    tone = (0.78 * np.sin(ph) + 0.15 * np.sin(2.0 * ph) * (1.0 - u) + 0.05 * np.sin(3.0 * ph) * (1.0 - u))
    breath = _swept_bp_noise(n, f_wh * 1.02, 0.35, rng_l, pink=False) * 0.24
    whistle = (tone * 0.72 + breath) * env_wh

    # Smooth spatial panning across the Coliseo sky (center -> far upper right!)
    pan = np.clip(-0.15 + u * 0.95, -0.4, 0.85)
    L = whistle * np.cos((pan + 1.0) * np.pi * 0.25) + gust_l
    R = whistle * np.sin((pan + 1.0) * np.pi * 0.25) + gust_r

    # 3. Classic anime distant sky star-twinkle *ting!* at t=1.46s on the right
    i_tw = int(1.44 * SR)
    tw_n = n - i_tw
    if tw_n > 200:
        tt = np.arange(tw_n, dtype=np.float32) / SR
        tw_env = np.minimum(1.0, tt / 0.004) * np.exp(-tt * 9.5)
        ting = (
            0.55 * np.sin(2.0 * np.pi * 2349.32 * tt)
            + 0.38 * np.sin(2.0 * np.pi * 3520.0 * tt) * np.exp(-tt * 4.0)
            + 0.20 * np.sin(2.0 * np.pi * 4698.6 * tt) * np.exp(-tt * 7.0)
        ) * tw_env * 0.38
        L[i_tw:] += ting * 0.45
        R[i_tw:] += ting * 0.90

    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.8, fade_in_ms=3.0, fade_out_ms=60.0)


def synth_confetti_pop_cheer() -> np.ndarray:
    """Twin stereo confetti cannons + fluttering paper shower + warm Coliseo stadium crowd cheer."""
    dur = 2.60
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1016)
    rng_r = np.random.default_rng(1017)

    L = np.zeros(n, dtype=np.float32)
    R = np.zeros(n, dtype=np.float32)

    # 1. Twin stereo confetti tube pops (t=0.006s left, t=0.068s right — soft-limited so cheer stays lush!)
    for t_pop, pan, amp in [(0.006, -0.45, 0.68), (0.068, 0.48, 0.62)]:
        i0 = int(t_pop * SR)
        pn = min(n - i0, int(0.18 * SR))
        tp = np.arange(pn, dtype=np.float32) / SR
        tube = np.sin(2.0 * np.pi * np.cumsum(48.0 + 135.0 * np.exp(-tp * 38.0)) / SR) * np.minimum(1.0, tp / 0.002) * np.exp(-tp * 24.0)
        burst = _sos_bp(rng_l.standard_normal(pn).astype(np.float32), 1100.0, 6800.0) * np.exp(-tp * 34.0) * 0.68
        pop = np.tanh((tube * 0.85 + burst) * 1.35) * amp
        L[i0 : i0 + pn] += pop * math.cos((pan + 1.0) * math.pi * 0.25)
        R[i0 : i0 + pn] += pop * math.sin((pan + 1.0) * math.pi * 0.25)

    # 2. Delicate fluttering paper confetti rain (correlated core + stereo sparkle)
    t_cf = np.maximum(0.0, t - 0.04)
    cf_env = np.minimum(1.0, t_cf / 0.14) * np.exp(-t_cf * 1.45) * (t >= 0.04)
    flut_l = 0.70 + 0.30 * np.sin(2.0 * np.pi * 11.0 * t + 0.5)
    flut_r = 0.70 + 0.30 * np.cos(2.0 * np.pi * 13.5 * t)
    cf_a = _sos_bp(rng_l.standard_normal(n).astype(np.float32), 3400.0, 10200.0)
    cf_b = _sos_bp(rng_r.standard_normal(n).astype(np.float32), 3600.0, 10600.0)
    L += (0.72 * cf_a + 0.28 * cf_b) * cf_env * flut_l * 0.22
    R += (0.72 * cf_b + 0.28 * cf_a) * cf_env * flut_r * 0.22

    # 3. Warm multi-formant Coliseo crowd cheer (shaped vocal formants with warm mono anchor!)
    ch_env = np.minimum(1.0, t / 0.20) * np.minimum(1.0, (dur - t) / 0.72)
    swell = 0.84 + 0.16 * np.sin(2.0 * np.pi * 1.4 * t)
    nz_c = _pink_noise(n, rng_l)
    nz_s = _pink_noise(n, rng_r)
    nz_l = 0.74 * nz_c + 0.26 * nz_s
    nz_r = 0.74 * nz_c - 0.26 * nz_s
    crowd_l = (
        0.58 * _sos_bp(nz_l, 320.0, 820.0)
        + 0.36 * _sos_bp(nz_l, 900.0, 1950.0)
        + 0.16 * _sos_bp(nz_l, 2200.0, 3900.0)
    )
    crowd_r = (
        0.58 * _sos_bp(nz_r, 340.0, 850.0)
        + 0.36 * _sos_bp(nz_r, 940.0, 2050.0)
        + 0.16 * _sos_bp(nz_r, 2300.0, 4000.0)
    )
    crowd_l /= (np.max(np.abs(crowd_l)) + 1e-6)
    crowd_r /= (np.max(np.abs(crowd_r)) + 1e-6)
    L += crowd_l * ch_env * swell * 0.62
    R += crowd_r * ch_env * swell * 0.62

    # 4. Warm celebratory brassy sparkle shimmer chord (Fmaj9 soft swell)
    spark_env = np.minimum(1.0, t / 0.04) * np.exp(-t * 2.2)
    spark = np.zeros(n, dtype=np.float32)
    for m in (65, 69, 72, 76, 79):
        f = _midi_to_hz(m)
        spark += np.sin(2.0 * np.pi * f * t) * 0.18 + np.sin(4.0 * np.pi * f * t) * 0.05 * np.exp(-t * 5.0)
    L += spark * spark_env * 0.36
    R += spark * spark_env * 0.36

    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-1.5, fade_in_ms=2.0, fade_out_ms=160.0)


def synth_vinyl_record_scratch() -> np.ndarray:
    """Authentic turntable needle rip & vinyl brake (resampling a warm chord groove along a real DJ speed curve)."""
    dur = 0.36
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(1018)

    # Generate rich source vinyl groove (0.7s celebratory chord matching B009/B010 victory harmony!)
    n_src = int(0.75 * SR)
    ts = np.arange(n_src, dtype=np.float32) / SR
    groove = np.zeros(n_src, dtype=np.float32)
    for m in (53, 60, 65, 69, 72, 76):  # Warm Fmaj7 horn/organ groove
        f = _midi_to_hz(m)
        groove += 0.28 * np.sin(2.0 * np.pi * f * ts) + 0.18 * np.sin(4.0 * np.pi * f * ts) + 0.10 * np.sin(6.0 * np.pi * f * ts)
    groove = np.tanh(groove * 1.45)
    groove += _sos_bp(rng.standard_normal(n_src).astype(np.float32), 1600.0, 5200.0) * 0.16

    # Realistic turntable rip velocity curve: forward -> violent rip backward -> whip forward -> dead stop!
    u = t / dur
    vel = (
        1.1 * np.exp(-((u - 0.04) / 0.07) ** 2)
        - 3.4 * np.exp(-((u - 0.24) / 0.13) ** 2)
        + 2.8 * np.exp(-((u - 0.52) / 0.13) ** 2)
        - 2.1 * np.exp(-((u - 0.74) / 0.11) ** 2)
    )
    pos = np.cumsum(vel) / SR
    # Shift into valid middle range of source groove
    pos_idx = np.clip((pos - np.min(pos) + 0.05) * SR, 0.0, n_src - 2.0)
    scratched = np.interp(pos_idx, np.arange(n_src, dtype=np.float32), groove).astype(np.float32)

    # Vinyl band-limiting + needle friction grit proportional to stylus speed
    scratched = _sos_bp(scratched, 260.0, 6200.0)
    fric = _sos_bp(rng.standard_normal(n).astype(np.float32), 1800.0, 6800.0) * np.clip(np.abs(vel) / 3.0, 0.0, 1.0) * 0.34
    env = np.minimum(1.0, t / 0.008) * np.clip(1.0 - ((t - 0.26) / 0.095), 0.0, 1.0)

    # Final stylus lift / muted platter stop thump at t=0.29s
    t_st = np.maximum(0.0, t - 0.285)
    thump = np.sin(2.0 * np.pi * 118.0 * t_st) * np.exp(-t_st * 48.0) * (t >= 0.285) * 0.45

    mono = (np.tanh((scratched * 1.15 + fric) * 1.35) * env) + thump
    st = _stereo_widen(mono, delay_ms=0.45, width=0.26)
    return _finalize_sfx(st, target_peak_db=-1.2, fade_in_ms=2.0, fade_out_ms=20.0)


def synth_cut_soft_whoosh() -> np.ndarray:
    """Silky modern editorial transition air-whoosh (warm pink air, smooth bell glide, zero harshness)."""
    dur = 0.29
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng_l = np.random.default_rng(1019)
    rng_r = np.random.default_rng(1020)

    bell = (np.sin(np.pi * t / dur) ** 1.75).astype(np.float32)
    f_mid = 260.0 + 980.0 * (np.sin(np.pi * t / dur) ** 1.3)
    f_air = 820.0 + 1650.0 * (np.sin(np.pi * t / dur) ** 1.5)

    # Correlated warm center + subtle stereo air width (headphone-safe, zero phasey hollowness!)
    w_a = _swept_bp_noise(n, f_mid, 0.95, rng_l, pink=True) * 0.72 + _swept_bp_noise(n, f_air, 0.70, rng_l, pink=True) * 0.35
    w_b = _swept_bp_noise(n, f_mid * 1.03, 0.95, rng_r, pink=True) * 0.72 + _swept_bp_noise(n, f_air * 0.97, 0.70, rng_r, pink=True) * 0.35
    w_l = 0.78 * w_a + 0.22 * w_b
    w_r = 0.78 * w_a + 0.22 * (-w_b)

    # Gentle warm sub-air puff
    sub_air = np.sin(2.0 * np.pi * np.cumsum(92.0 + 48.0 * np.sin(np.pi * t / dur)) / SR) * bell * 0.22

    pan = -0.26 + 0.52 * (t / dur)
    L = (w_l * bell + sub_air) * np.cos((pan + 1.0) * np.pi * 0.25)
    R = (w_r * bell + sub_air) * np.sin((pan + 1.0) * np.pi * 0.25)
    st = np.stack([L, R], axis=1)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=10.0, fade_out_ms=25.0)


def synth_ui_card_tick() -> np.ndarray:
    """Refined modern UI tactile glass/wood micro-tick (Apple/Switch polish — zero 8-bit beep!)."""
    dur = 0.17
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(1021)

    # Crisp 2ms tactile click excitation
    exc = np.zeros(n, dtype=np.float32)
    imp = int(0.0022 * SR)
    exc[:imp] = _sos_lp(rng.standard_normal(imp).astype(np.float32), 4500.0) * np.hanning(imp)

    # Harmonic marimba-glass modal resonance (A5 880 Hz + A6 1760 Hz + warm E7 shimmer)
    modes = [
        (880.0, 0.036, 0.85),
        (1760.0, 0.024, 0.48),
        (2637.0, 0.015, 0.22),
    ]
    res = _modal_resonator(exc, modes)
    # Soft tactile wood-body knock
    knock = np.sin(2.0 * np.pi * (380.0 * np.exp(-t * 95.0) + 210.0) * t) * np.exp(-t * 85.0) * 0.35

    st = _stereo_widen(res + knock, delay_ms=0.55, room_taps=[(8.5, 0.16, -0.45), (14.0, 0.12, 0.45)], width=0.35)
    return _finalize_sfx(st, target_peak_db=-2.0, fade_in_ms=0.8, fade_out_ms=18.0)


SFX_GENERATORS = {
    "cloth_rustle.wav": synth_cloth_rustle,
    "step_marble.wav": synth_step_marble,
    "step_wood.wav": synth_step_wood,
    "wheel_tick_stop.wav": synth_wheel_tick_stop,
    "tear_splash.wav": synth_tear_splash,
    "solar_blade_cleave.wav": synth_solar_blade_cleave,
    "crimson_crystal_hum.wav": synth_crimson_crystal_hum,
    "swap_lightning_subdrop.wav": synth_swap_lightning_subdrop,
    "gomita_boing_expand.wav": synth_gomita_boing_expand,
    "sky_launch_whistle.wav": synth_sky_launch_whistle,
    "confetti_pop_cheer.wav": synth_confetti_pop_cheer,
    "vinyl_record_scratch.wav": synth_vinyl_record_scratch,
    "cut_soft_whoosh.wav": synth_cut_soft_whoosh,
    "ui_card_tick.wav": synth_ui_card_tick,
}


def generate_sfx_bank(out_dir: str = SFX_BANK_DIR) -> Dict[str, str]:
    """Generate all 14 studio-grade 48 kHz 16-bit stereo WAVs into `demo_1min_v2/v6/sfx_bank/`."""
    os.makedirs(out_dir, exist_ok=True)
    paths: Dict[str, str] = {}
    for fname in REQUIRED_SFX_FILES:
        sig = SFX_GENERATORS[fname]()
        out_p = os.path.join(out_dir, fname)
        write_wav_stereo(out_p, sig)
        paths[fname] = out_p
    return paths


# ===========================================================================
# 3. WORD- & ANIMATION-SYNCED CUE SHEET (`sfx_cue_sheet_v6.json`)
# ===========================================================================
def _find_word_start(words: List[dict], line_id: str, needle: str, fallback: float) -> float:
    n_low = needle.lower()
    for w in words:
        if w.get("line_id") == line_id and w.get("display", "").lower() == n_low:
            return float(w["start"])
    return fallback


def compute_music_stop_window(align: dict) -> Tuple[float, float]:
    """
    Derive exact Patch 2.0 comedy music-stop & outro slam-in timestamps from `alignment.json`
    so audio locks 100% with visual B010 freeze/desat (`p=0.48`) and B011 deadpan `<sigh>`!
    """
    lines_by_id = {lt["id"]: lt for lt in align.get("lines", [])}
    words = align.get("words", [])

    b10 = lines_by_id.get("B010")
    if b10:
        b10_s, b10_e = float(b10["start"]), float(b10["end"])
    else:
        b10_s, b10_e = BLOCK_TIMINGS["B010"]
    # Exact B010 p=0.48 nerf freeze/desat beat (~65.1840s, right between "pero"/"administradores" & "parche"!)
    t_stop = round(b10_s + (b10_e - b10_s) * 0.48, 4)

    # Resume cheeky upbeat outro right when Kiro starts "¡Con cinco gramos no puedo intercambiar ni un clip!"
    t_resume = round(_find_word_start(words, "B011", "con", MUSIC_RESUME_DEFAULT_S), 4)
    return t_stop, t_resume


def build_sfx_cue_sheet(align: dict) -> Tuple[List[SFXEvent], List[dict], dict]:
    """
    Build frame-accurate SFXEvent list locked to `alignment.json` word timestamps,
    macro insert shots, and Moon Animator V6 impact frames!
    """
    lines_by_id = {lt["id"]: lt for lt in align.get("lines", [])}
    words = align.get("words", [])

    def blk(bid: str) -> Tuple[float, float, float]:
        if bid in lines_by_id:
            s, e = float(lines_by_id[bid]["start"]), float(lines_by_id[bid]["end"])
        else:
            s, e = BLOCK_TIMINGS[bid]
        return s, e, e - s

    t_stop, t_resume = compute_music_stop_window(align)

    b1_s, _, _ = blk("B001")
    b2_s, _, _ = blk("B002")
    b3_s, _, b3_d = blk("B003")
    b4_s, _, _ = blk("B004")
    b5_s, _, _ = blk("B005")
    b6_s, _, _ = blk("B006")
    b7_s, _, b7_d = blk("B007")
    b8_s, _, b8_d = blk("B008")
    b9_s, _, _ = blk("B009")
    b10_s, _, _ = blk("B010")
    b11_s, _, _ = blk("B011")
    b12_s, _, _ = blk("B012")

    # Exact word-anchored lookup timestamps
    t_b1_dante = _find_word_start(words, "B001", "dante", 2.86)
    t_b1_espada = _find_word_start(words, "B001", "espada", 4.30)
    t_b1_rango = _find_word_start(words, "B001", "rango", 6.84)
    t_b1_gomita = _find_word_start(words, "B001", "gomita", 7.90)

    t_b2_cleave = round(b2_s + 0.68, 4)  # Exact required B002 start+0.68s!
    t_b2_armadura = _find_word_start(words, "B002", "armadura", 12.247)
    t_b2_basura = _find_word_start(words, "B002", "tu", 15.747)

    t_b3_wheel = _find_word_start(words, "B003", "me", 21.019)  # insert_rank_wheel start!
    t_b3_kneel = round(b3_s + b3_d * 0.48, 4)                  # Kiro drops to knees on marble!
    t_b3_tears = _find_word_start(words, "B003", "casi", 26.659)

    t_b4_saco = _find_word_start(words, "B004", "sacó", 31.91)
    t_b4_brillante = _find_word_start(words, "B004", "brillante", 32.43)

    t_b5_comprimo = _find_word_start(words, "B005", "comprimo", 34.751)
    t_b5_muro = _find_word_start(words, "B005", "muro", 35.251)
    t_b5_pum = _find_word_start(words, "B005", "pum", 39.691)
    t_b5_trampolin = _find_word_start(words, "B005", "trampolín", 40.211)

    t_b6_solo = _find_word_start(words, "B006", "solo", 44.552)      # insert_crimson_crystal reveal!
    t_b6_cristal = _find_word_start(words, "B006", "cristal", 45.112)

    t_b7_zap = round(b7_s + b7_d * 0.42, 4)                          # Exact required B007 start + dur*0.42!
    t_b7_intercambio = _find_word_start(words, "B007", "intercambio", 49.603)

    t_b8_slam = round(b8_s + b8_d * 0.14, 4)                         # Exact required B008 start + dur*0.14!
    t_b8_frenar = _find_word_start(words, "B008", "puedo", 55.605)

    t_b9_campeones = _find_word_start(words, "B009", "somos", 59.694)

    t_b10_parche = _find_word_start(words, "B010", "parche", 65.852)

    t_b11_clip = _find_word_start(words, "B011", "clip", 72.717)

    t_b12_sub = _find_word_start(words, "B012", "suscríbete", 77.492)
    t_b12_nos = _find_word_start(words, "B012", "nos", 79.192)

    # Tuple format: (time_s, sfx_name, gain_db, pan, pitch, block_id, note)
    raw_cues = [
        # --- B001: Coliseo Celestial Hook ---
        (b1_s,              "ui_card_tick",           -11.0, -0.25, 1.00, "B001", "Location title & matchup pill enter"),
        (b1_s + 0.10,       "cloth_rustle",           -11.5, -0.22, 1.02, "B001", "Kiro standoff jacket breeze snap"),
        (t_b1_dante,        "cut_soft_whoosh",        -11.5,  0.24, 0.94, "B001", "Camera reveal on floating Dante"),
        (t_b1_espada,       "crimson_crystal_hum",    -17.0,  0.32, 1.08, "B001", "Subtle solar blade ambient shimmer"),
        (t_b1_rango,        "ui_card_tick",           -11.0, -0.20, 0.92, "B001", "Macro insert gomita palm / Rango F callout"),
        (t_b1_gomita - 0.06,"cloth_rustle",            -9.5, -0.28, 1.12, "B001", "Kiro pocket cloth snap revealing 150g Gomita"),

        # --- B002: Dante Boast & Diagonal Solar Cleave ---
        (b2_s + 0.02,       "step_marble",            -10.5,  0.34, 0.94, "B002", "Dante marble stance shift"),
        (t_b2_cleave,       "solar_blade_cleave",      -3.0,  0.18, 1.00, "B002", "Dante diagonal Solar Cleave (start+0.68s)"),
        (t_b2_armadura,     "cloth_rustle",           -11.0,  0.30, 0.88, "B002", "Dante cape flick boasting 8kg gold armor"),
        (t_b2_basura,       "cut_soft_whoosh",        -12.0, -0.22, 1.04, "B002", "Reaction cut to Kiro side-eye"),

        # --- B003: Scene Change -> Guild Hall Flashback ---
        (b3_s - 0.08,       "cut_soft_whoosh",         -7.5,  0.00, 0.96, "B003", "Scene transition: coliseo -> guild_hall"),
        (b3_s + 0.06,       "ui_card_tick",           -10.5, -0.28, 1.00, "B003", "Location title: Salón de gremios"),
        (b3_s + 0.72,       "step_marble",            -10.5, -0.20, 1.02, "B003", "Kiro stepping onto Guild Hall marble"),
        (t_b3_wheel,        "wheel_tick_stop",         -2.5,  0.00, 1.00, "B003", "Rank Wheel spin & stop on Rank F"),
        (t_b3_wheel + 1.52, "ui_card_tick",            -9.5,  0.30, 0.86, "B003", "Ability inspect card: Rango F · Máx. 500 g"),
        (t_b3_kneel,        "step_marble",             -8.2, -0.16, 0.82, "B003", "Kiro knees dropping onto marble floor"),
        (t_b3_kneel + 0.03, "cloth_rustle",            -9.5, -0.16, 0.94, "B003", "Jacket slump during soul-drop kneel"),
        (t_b3_tears - 0.04, "tear_splash",             -4.5, -0.10, 1.00, "B003", "Anime waterfall tears splashing on marble"),

        # --- B004: Scene Change -> Harbor Cafe ---
        (b4_s - 0.08,       "cut_soft_whoosh",         -7.5,  0.00, 1.05, "B004", "Scene transition: guild_hall -> harbor_cafe"),
        (b4_s + 0.07,       "ui_card_tick",           -10.5, -0.28, 1.06, "B004", "Location title: Cafetería del puerto"),
        (b4_s + 0.75,       "step_wood",               -9.8, -0.24, 1.00, "B004", "Footstep on Harbor Cafe wooden planks"),
        (b4_s + 1.40,       "step_wood",              -10.8,  0.22, 0.96, "B004", "Second wood plank step approaching Beto"),
        (t_b4_saco,         "cloth_rustle",            -8.2,  0.28, 1.08, "B004", "Beto pulling glowing Gomita from backpack"),
        (t_b4_brillante,    "ui_card_tick",            -9.8,  0.25, 1.20, "B004", "Subtle Gomita glint chime"),

        # --- B005: Beto Explains 150g Gomita ---
        (t_b5_comprimo,     "cloth_rustle",           -10.2,  0.24, 1.04, "B005", "Beto hand toss gesture"),
        (t_b5_muro + 0.12,  "ui_card_tick",            -9.2,  0.22, 1.08, "B005", "Macro insert gomita table / 150 g card"),
        (37.65,             "step_wood",              -10.2, -0.22, 1.06, "B005", "Kiro excited stance shift on cafe wood"),
        (t_b5_pum - 0.02,   "gomita_boing_expand",     -3.5,  0.16, 1.08, "B005", "Gomita elastic trampoline preview boing!"),
        (t_b5_trampolin,    "cloth_rustle",            -9.8, -0.25, 1.12, "B005", "Kiro Eureka hop jacket snap"),

        # --- B006: Scene Change -> Coliseo Climax & Macro Crystal Reveal ---
        (b6_s - 0.08,       "cut_soft_whoosh",         -6.5,  0.00, 0.92, "B006", "Scene transition: harbor_cafe -> coliseo"),
        (b6_s + 0.25,       "step_marble",             -8.5, -0.26, 0.90, "B006", "Kiro locking low combat stance on marble"),
        (b6_s + 0.30,       "cloth_rustle",            -9.0, -0.22, 0.96, "B006", "Suit coat flare on combat crouch"),
        (t_b6_solo,         "crimson_crystal_hum",     -8.5,  0.18, 1.00, "B006", "Macro crimson crystal reveal hum (180g)"),
        (t_b6_cristal,      "ui_card_tick",            -9.5,  0.22, 1.16, "B006", "Macro callout: Cristal solar · 180 g"),

        # --- B007: Kiro Swap Snap Impact Frame! ---
        (b7_s + 0.04,       "cloth_rustle",            -8.5, -0.24, 1.08, "B007", "Kiro arm-whip anticipation snap"),
        (t_b7_zap,          "swap_lightning_subdrop",  -0.6,  0.00, 1.00, "B007", "SWAP ZAP 2-frame B&W impact (start+dur*0.42)"),
        (t_b7_intercambio,  "ui_card_tick",            -9.2,  0.00, 1.18, "B007", "Macro swap hands callout: 180 g <-> 150 g"),

        # --- B008: Dante Gomita Slam + Sky Launch! ---
        (t_b8_slam,         "gomita_boing_expand",     -0.8,  0.14, 0.92, "B008", "Giant Gomita slam impact (start+dur*0.14)"),
        (t_b8_slam + 0.02,  "sky_launch_whistle",      -4.2,  0.12, 1.00, "B008", "Dante catapulted skyward (start+dur*0.14)"),
        (t_b8_frenar - 0.15,"sky_launch_whistle",      -8.8,  0.42, 1.14, "B008", "Distant receding sky tail on 'no puedo frenaaar!'"),

        # --- B009: Victory Confetti & Crowd Cheer ---
        (b9_s + 0.04,       "confetti_pop_cheer",      -4.0,  0.00, 1.00, "B009", "Victory confetti cannon burst + Coliseo cheer"),
        (b9_s + 0.62,       "cloth_rustle",           -10.2, -0.26, 1.12, "B009", "Nube ecstatic jump cheer"),
        (t_b9_campeones,    "confetti_pop_cheer",      -8.5,  0.18, 1.06, "B009", "Secondary victory cheer on '¡Somos campeones!'"),

        # --- B010: Scene Change -> Guild Hall Trophy -> PATCH 2.0 COMEDY MUSIC-STOP! ---
        (b10_s - 0.08,      "cut_soft_whoosh",         -7.5,  0.00, 1.00, "B010", "Scene transition: coliseo -> guild_hall"),
        (b10_s + 0.08,      "step_marble",            -10.2,  0.00, 1.02, "B010", "Squad celebratory step in Guild Hall"),
        (t_stop,            "vinyl_record_scratch",    -6.5,  0.00, 1.00, "B010", "PATCH 2.0 NERF: vinyl scratch + 100% BGM DEAD STOP!"),
        (t_stop + 0.05,     "cloth_rustle",            -9.2, -0.10, 0.88, "B010", "Instant comedic shock freeze/recoil"),
        (t_b10_parche,      "ui_card_tick",            -6.8,  0.00, 0.80, "B010", "Server Patch 2.0 toast pop inside dead silence"),

        # --- B011: Deadpan Silence -> Cheeky Outro Slam-In! ---
        (b11_s + 0.04,      "cloth_rustle",           -11.2,  0.00, 0.92, "B011", "Kiro deadpan shrug during BGM dead silence"),
        (t_resume,          "cloth_rustle",            -9.5,  0.10, 1.10, "B011", "BGM SLAMS BACK IN on '¡Con cinco gramos...!'"),
        (t_b11_clip,        "ui_card_tick",            -9.5,  0.16, 1.24, "B011", "Cheeky punctuation ping on '¡ni un clip!'"),

        # --- B012: Host Outro & CTA ---
        (b12_s + 0.04,      "cut_soft_whoosh",        -10.8,  0.00, 1.08, "B012", "Punch-in to YouTuber host outro"),
        (t_b12_sub,         "ui_card_tick",            -7.6,  0.00, 1.15, "B012", "Subscribe CTA pill entry"),
        (t_b12_nos,         "cloth_rustle",           -10.2,  0.06, 1.10, "B012", "Warm outro salute wave"),
    ]

    raw_cues.sort(key=lambda r: r[0])

    events: List[SFXEvent] = []
    json_events: List[dict] = []
    for t_s, name, gain_db, pan, pitch, bid, note in raw_cues:
        ev = SFXEvent(
            time_s=round(float(t_s), 4),
            sfx_name=name,
            gain_db=round(float(gain_db), 2),
            pan=round(float(pan), 3),
            pitch=round(float(pitch), 3),
        )
        events.append(ev)
        entry = asdict(ev)
        entry["wav_file"] = f"{name}.wav"
        entry["block_id"] = bid
        entry["note"] = note
        json_events.append(entry)

    meta = {
        "version": "v6",
        "sample_rate": SR,
        "duration": round(float(align.get("duration", TOTAL_DURATION)), 4),
        "music_stop_s": t_stop,
        "music_resume_s": t_resume,
        "dead_silence_duration_s": round(t_resume - t_stop, 4),
        "bank_files": REQUIRED_SFX_FILES,
        "event_count": len(events),
    }
    return events, json_events, meta


def save_sfx_cue_sheet(json_events: List[dict], meta: dict, out_path: str = CUE_SHEET_PATH) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    payload = dict(meta)
    payload["events"] = json_events
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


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


def render_sfx_bus(n_samples: int, events: List[SFXEvent], bank_dir: str = SFX_BANK_DIR) -> np.ndarray:
    """Mix all SFXEvent cues from the generated 48 kHz WAV bank into a stereo SFX bus."""
    bank_cache: Dict[str, np.ndarray] = {}
    bus = np.zeros((n_samples, 2), dtype=np.float32)

    for ev in events:
        fname = ev.sfx_name if ev.sfx_name.endswith(".wav") else f"{ev.sfx_name}.wav"
        if fname not in bank_cache:
            bank_cache[fname] = read_wav_stereo(os.path.join(bank_dir, fname))
        st = _pitch_shift_stereo(bank_cache[fname], ev.pitch)
        gain = _db_to_lin(ev.gain_db)

        # Constant-power stereo balance/panning preserving natural stereo width
        pan = max(-1.0, min(1.0, ev.pan))
        gl = math.cos((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        gr = math.sin((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0)
        # Keep stereo crosstalk natural when panning
        L_sig = (st[:, 0] * 0.85 + st[:, 1] * 0.15) * gl * gain
        R_sig = (st[:, 1] * 0.85 + st[:, 0] * 0.15) * gr * gain

        i0 = int(round(ev.time_s * SR))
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

    return bus


# ===========================================================================
# 4. V6 STEREO MULTI-SECTION BGM + EDITORIAL COMEDY MUSIC-STOP
# ===========================================================================
def synth_bgm_v6(
    n_samples: int,
    align: dict,
    music_stop_s: float,
    music_resume_s: float,
) -> np.ndarray:
    """
    Rich multi-section stereo soundtrack tailored specifically to Demo V6:
      - 0.00..19.35s (B001-B002): Heroic Coliseo Hook (D minor energetic storytime groove)
      - 19.35..27.62s (B003):     Playful Guild Hall Comedy Bounce (F major marimba/pizz)
      - 27.62..41.18s (B004-B005):Cozy Harbor Cafe Groovy (warm Rhodes + walking bass + rim)
      - 41.18..56.40s (B006-B008):Shonen Climax Battle (driving 16th string ostinato + bass)
      - 56.40..65.184s (B009-B010a): Victory Triumph Anthem (uplifting major strings + bells)
      - 65.184..70.557s (B010b-B011a): **100% DEAD SILENT EDITORIAL COMEDY MUSIC-STOP**
      - 70.557..80.623s (B011b-B012): Cheeky Upbeat Outro Groove (re-anchored beat 1 right on '¡Con!'!)
    """
    total_dur = n_samples / float(SR)
    L = np.zeros(n_samples, dtype=np.float32)
    R = np.zeros(n_samples, dtype=np.float32)

    def mix_st(t0: float, sig_l: np.ndarray, sig_r: Optional[np.ndarray], amp: float, pan: float = 0.0) -> None:
        i0 = int(round(t0 * SR))
        if i0 < 0 or i0 >= n_samples:
            return
        i1 = min(n_samples, i0 + len(sig_l))
        seg_n = i1 - i0
        if seg_n <= 0:
            return
        gl = math.cos((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0) * amp
        gr = math.sin((pan + 1.0) * math.pi * 0.25) * math.sqrt(2.0) * amp
        if sig_r is None:
            L[i0:i1] += sig_l[:seg_n] * gl
            R[i0:i1] += sig_l[:seg_n] * gr
        else:
            L[i0:i1] += sig_l[:seg_n] * gl
            R[i0:i1] += sig_r[:seg_n] * gr

    # --- Upgraded Warm Multi-Instrument Voice Synthesizers (cached for ~1.5s total build!) ---
    def mk_rhodes(dur: float, notes: List[int], bright: float = 2000.0) -> Tuple[np.ndarray, np.ndarray]:
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        env = np.minimum(1.0, t / 0.012) * np.exp(-t * 1.15) * np.minimum(1.0, np.maximum(0.0, dur - t) / 0.14)
        sig_l = np.zeros_like(t)
        sig_r = np.zeros_like(t)
        for idx, m in enumerate(notes):
            f = _midi_to_hz(m)
            # Subtle stereo tine shimmer & warm detune
            base = (
                0.68 * np.sin(2.0 * np.pi * f * t)
                + 0.20 * np.sin(4.0 * np.pi * f * t) * np.exp(-t * 4.5)
                + 0.08 * np.sin(6.0 * np.pi * f * t) * np.exp(-t * 12.0)
            )
            trem = 1.0 + 0.08 * np.sin(2.0 * np.pi * 4.2 * t + idx * 0.9)
            pan_n = -0.35 + 0.70 * (idx / max(1, len(notes) - 1))
            sig_l += base * trem * math.cos((pan_n + 1.0) * math.pi * 0.25)
            sig_r += base * trem * math.sin((pan_n + 1.0) * math.pi * 0.25)
        scale = 1.0 / max(len(notes), 1)
        out_l = _sos_lp(sig_l * scale, bright, order=2) * env
        out_r = _sos_lp(sig_r * scale, bright, order=2) * env
        return out_l.astype(np.float32), out_r.astype(np.float32)

    def mk_strings(dur: float, notes: List[int], bright: float = 2400.0, atk: float = 0.042) -> Tuple[np.ndarray, np.ndarray]:
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        env = np.minimum(1.0, t / atk) * np.minimum(1.0, np.maximum(0.0, dur - t) / 0.09)
        sig_l = np.zeros_like(t)
        sig_r = np.zeros_like(t)
        for m in notes:
            f = _midi_to_hz(m)
            for det_l, det_r, w in ((0.9958, 1.0042, 0.34), (1.0, 1.0012, 0.42), (1.0038, 0.9964, 0.34)):
                sig_l += w * (0.58 * np.sin(2.0 * np.pi * f * det_l * t) + 0.26 * np.sin(4.0 * np.pi * f * det_l * t) + 0.12 * np.sin(6.0 * np.pi * f * det_l * t))
                sig_r += w * (0.58 * np.sin(2.0 * np.pi * f * det_r * t) + 0.26 * np.sin(4.0 * np.pi * f * det_r * t) + 0.12 * np.sin(6.0 * np.pi * f * det_r * t))
        scale = 1.0 / max(len(notes), 1)
        out_l = _sos_lp(sig_l * scale, bright, order=2) * env
        out_r = _sos_lp(sig_r * scale, bright, order=2) * env
        return out_l.astype(np.float32), out_r.astype(np.float32)

    def mk_bass(dur: float, note: int, punchy: bool = False) -> np.ndarray:
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = _midi_to_hz(note)
        env = np.minimum(1.0, t / 0.006) * np.exp(-t * (3.6 if punchy else 2.6)) * np.minimum(1.0, np.maximum(0.0, dur - t) / 0.035)
        sig = (
            0.76 * np.sin(2.0 * np.pi * f * t)
            + 0.24 * np.sin(4.0 * np.pi * f * t) * np.exp(-t * 5.2)
            + 0.09 * np.sin(6.0 * np.pi * f * t) * np.exp(-t * 14.0)
        )
        return (np.tanh(sig * 1.25) * env).astype(np.float32)

    def mk_marimba(dur: float, note: int) -> np.ndarray:
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = _midi_to_hz(note)
        env = np.minimum(1.0, t / 0.003) * np.exp(-t * 8.8)
        mallet = 0.22 * np.sin(8.0 * np.pi * f * t) * np.exp(-t * 38.0)
        body = 0.78 * np.sin(2.0 * np.pi * f * t) + 0.10 * np.sin(4.0 * np.pi * f * t) * np.exp(-t * 18.0)
        return ((body + mallet) * env).astype(np.float32)

    def mk_lead(dur: float, note: int) -> np.ndarray:
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f = _midi_to_hz(note)
        vib = 1.0 + 0.004 * np.sin(2.0 * np.pi * 5.4 * t) * np.minimum(1.0, t / 0.12)
        ph = 2.0 * np.pi * np.cumsum(f * vib) / SR
        env = np.minimum(1.0, t / 0.014) * np.exp(-t * 3.4) * np.minimum(1.0, np.maximum(0.0, dur - t) / 0.05)
        sig = 0.64 * np.sin(ph) + 0.24 * np.sin(2.0 * ph) * np.exp(-t * 4.2) + 0.08 * np.sin(3.0 * ph) * np.exp(-t * 9.0)
        return (_sos_lp(sig, 3200.0) * env).astype(np.float32)

    # Studio drum one-shots (pre-rendered once)
    rng_d = np.random.default_rng(2026)
    tk = np.arange(int(0.20 * SR), dtype=np.float32) / SR
    KICK = (
        np.tanh(np.sin(2.0 * np.pi * np.cumsum(46.0 + 98.0 * np.exp(-tk * 42.0)) / SR) * 1.35)
        * np.minimum(1.0, tk / 0.002) * np.exp(-tk * 15.5)
        + _sos_bp(rng_d.standard_normal(len(tk)).astype(np.float32), 1800.0, 3800.0) * np.exp(-tk * 160.0) * 0.22
    ).astype(np.float32)

    ts = np.arange(int(0.15 * SR), dtype=np.float32) / SR
    SNARE = (
        _sos_bp(rng_d.standard_normal(len(ts)).astype(np.float32), 1300.0, 6200.0) * np.exp(-ts * 25.0) * 0.72
        + np.sin(2.0 * np.pi * np.cumsum(155.0 + 62.0 * np.exp(-ts * 45.0)) / SR) * np.exp(-ts * 32.0) * 0.52
    ).astype(np.float32)

    tr = np.arange(int(0.065 * SR), dtype=np.float32) / SR
    exc_rim = np.zeros(len(tr), dtype=np.float32)
    exc_rim[:120] = rng_d.standard_normal(120).astype(np.float32) * np.exp(-np.linspace(0, 6.0, 120))
    RIM = _modal_resonator(exc_rim, [(460.0, 0.012, 0.75), (1520.0, 0.009, 0.90), (3100.0, 0.006, 0.45)])

    th = np.arange(int(0.055 * SR), dtype=np.float32) / SR
    cym = sum(np.sin(2.0 * np.pi * f * th) for f in (3112.0, 4187.0, 5431.0, 6829.0, 8423.0)) * 0.14
    HAT = (
        _sos_hp(rng_d.standard_normal(len(th)).astype(np.float32) * 0.65 + cym, 7200.0)
        * np.exp(-th * 78.0)
    ).astype(np.float32)

    cache: Dict[tuple, object] = {}

    def cached(key, fn):
        if key not in cache:
            cache[key] = fn()
        return cache[key]

    progs = {
        "heroic_hook": (
            [[50, 57, 60, 65], [46, 53, 57, 62], [48, 55, 60, 64], [45, 52, 57, 61]],
            [74, 72, 69, 72, 74, 77, 76, 72, 74, 72, 69, 65, 69, 72, 76, 74],
        ),
        "comedy_guild": (
            [[53, 57, 60, 64], [48, 55, 60, 64], [50, 57, 60, 65], [46, 53, 57, 62]],
            [77, 81, 79, 77, 72, 76, 79, 76, 74, 77, 81, 77, 74, 72, 74, 76],
        ),
        "harbor_cafe": (
            [[53, 57, 60, 64], [55, 59, 62, 65], [57, 60, 64, 67], [50, 53, 57, 60]],
            [77, 76, 74, 72, 79, 77, 76, 74, 81, 79, 77, 76, 74, 72, 74, 77],
        ),
        "climax_battle": (
            [[50, 57, 62, 65], [46, 53, 58, 62], [43, 50, 55, 58], [45, 52, 57, 61]],
            [74, 76, 77, 81, 79, 77, 76, 74, 70, 74, 77, 79, 81, 82, 81, 79],
        ),
        "victory_triumph": (
            [[53, 60, 65, 69], [55, 62, 67, 71], [57, 64, 69, 72], [60, 67, 72, 76]],
            [81, 84, 88, 86, 84, 83, 86, 88, 84, 86, 88, 91, 88, 86, 84, 88],
        ),
        "cheeky_outro": (
            [[53, 57, 60, 64], [55, 59, 62, 67], [57, 60, 64, 69], [48, 55, 60, 64]],
            [77, 81, 84, 81, 79, 83, 86, 83, 81, 84, 88, 84, 79, 76, 79, 84],
        ),
    }

    b3_s = BLOCK_TIMINGS["B003"][0]
    b4_s = BLOCK_TIMINGS["B004"][0]
    b6_s = BLOCK_TIMINGS["B006"][0]
    b9_s = BLOCK_TIMINGS["B009"][0]

    def section_at(t: float) -> str:
        if t < b3_s - 0.10:
            return "heroic_hook"
        if t < b4_s - 0.08:
            return "comedy_guild"
        if t < b6_s - 0.08:
            return "harbor_cafe"
        if t < b9_s - 0.08:
            return "climax_battle"
        if t < music_stop_s:
            return "victory_triumph"
        if t < music_resume_s:
            return "DEAD_SILENT"
        return "cheeky_outro"

    def render_groove_segment(t_start: float, t_end: float, beat: float = 0.4412, force_mode: Optional[str] = None) -> None:
        t = t_start
        step = 0
        while t < t_end - 0.02:
            mode = force_mode or section_at(t)
            if mode == "DEAD_SILENT":
                t += beat
                step += 1
                continue

            bar = step // 4
            sub = step % 4
            chords, mel = progs[mode]
            chord = chords[bar % 4]
            mn = mel[step % len(mel)]

            if mode == "heroic_hook":
                if sub == 0:
                    sl, sr_ = cached(("st_h", tuple(chord)), lambda c=chord: mk_strings(beat * 3.9, c + [c[0] + 12], 2500.0))
                    mix_st(t, sl, sr_, 0.095, -0.06)
                    rl, rr = cached(("rh_h", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.8, c, 2000.0))
                    mix_st(t, rl, rr, 0.075, 0.06)
                if sub in (0, 2):
                    mix_st(t, cached(("bs", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.15, n0, True)), None, 0.145, 0.0)
                    mix_st(t, KICK, None, 0.155, 0.0)
                if sub in (1, 3):
                    mix_st(t, SNARE, None, 0.070, 0.08)
                mix_st(t, cached(("ld", mn), lambda m=mn: mk_lead(beat * 0.78, m)), None, 0.066, 0.18 if sub % 2 == 0 else -0.18)
                mix_st(t + beat * 0.5, HAT, None, 0.026, -0.20)

            elif mode == "comedy_guild":
                if sub == 0:
                    rl, rr = cached(("rh_g", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.6, c, 1750.0))
                    mix_st(t, rl, rr, 0.072, -0.05)
                if sub in (0, 2):
                    mix_st(t, cached(("bs_g", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 0.85, n0, False)), None, 0.125, 0.0)
                    mix_st(t, KICK, None, 0.115, 0.0)
                if sub in (1, 3):
                    mix_st(t, RIM, None, 0.062, 0.14)
                mix_st(t, cached(("mr", mn), lambda m=mn: mk_marimba(0.28, m)), None, 0.092, -0.24 if sub % 2 == 0 else 0.24)
                if sub in (0, 2):
                    mix_st(t + beat * 0.5, cached(("mr2", chord[2] + 12), lambda m=chord[2] + 12: mk_marimba(0.20, m)), None, 0.052, 0.22)
                mix_st(t + beat * 0.5, HAT, None, 0.020, 0.18)

            elif mode == "harbor_cafe":
                if sub == 0:
                    rl, rr = cached(("rh_c", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.9, c, 1900.0))
                    mix_st(t, rl, rr, 0.095, 0.0)
                if sub in (0, 2):
                    mix_st(t, cached(("bs_c", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.25, n0, False)), None, 0.130, 0.0)
                    mix_st(t, KICK, None, 0.115, 0.0)
                if sub == 3:
                    # Walking bass pickup into next chord!
                    mix_st(t + beat * 0.5, cached(("bs_w", chord[0] - 10), lambda n0=chord[0] - 10: mk_bass(beat * 0.48, n0, False)), None, 0.090, 0.0)
                if sub in (1, 3):
                    mix_st(t, RIM, None, 0.066, 0.16)
                mix_st(t, cached(("mr", mn), lambda m=mn: mk_marimba(0.32, m)), None, 0.078, -0.26 if sub % 2 == 0 else 0.26)
                mix_st(t + beat * 0.5, HAT, None, 0.024, 0.22)

            elif mode == "climax_battle":
                if sub == 0:
                    sl, sr_ = cached(("st_b", tuple(chord)), lambda c=chord: mk_strings(beat * 3.9, c, 2250.0, 0.028))
                    mix_st(t, sl, sr_, 0.098, 0.0)
                # Driving anime 8th/16th ostinato staccato strings!
                o1l, o1r = cached(("st8a", (chord[0] + 12, chord[2] + 12)), lambda c=chord: mk_strings(beat * 0.36, [c[0] + 12, c[2] + 12], 2400.0, 0.015))
                o2l, o2r = cached(("st8b", (chord[1] + 12, chord[3] + 12)), lambda c=chord: mk_strings(beat * 0.36, [c[1] + 12, c[3] + 12], 2400.0, 0.015))
                mix_st(t, o1l, o1r, 0.068, -0.28)
                mix_st(t + beat * 0.5, o2l, o2r, 0.058, 0.28)
                mix_st(t, cached(("bs_b", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 0.72, n0, True)), None, 0.155, 0.0)
                mix_st(t, KICK, None, 0.165 if sub in (0, 2) else 0.105, 0.0)
                if sub in (1, 3):
                    mix_st(t, SNARE, None, 0.084, 0.06)
                mix_st(t + beat * 0.5, HAT, None, 0.030, -0.22)
                mix_st(t, cached(("ld", mn), lambda m=mn: mk_lead(beat * 0.72, m)), None, 0.068, 0.18)

            elif mode == "victory_triumph":
                if sub == 0:
                    sl, sr_ = cached(("st_v", tuple(chord)), lambda c=chord: mk_strings(beat * 3.9, c + [c[0] + 12], 2700.0))
                    mix_st(t, sl, sr_, 0.105, -0.05)
                    rl, rr = cached(("rh_v", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.8, c, 2150.0))
                    mix_st(t, rl, rr, 0.080, 0.05)
                if sub in (0, 2):
                    mix_st(t, cached(("bs_v", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.15, n0, True)), None, 0.150, 0.0)
                    mix_st(t, KICK, None, 0.155, 0.0)
                if sub in (1, 3):
                    mix_st(t, SNARE, None, 0.076, 0.08)
                mix_st(t, cached(("ld", mn), lambda m=mn: mk_lead(beat * 0.80, m)), None, 0.080, 0.22 if sub % 2 == 0 else -0.22)
                mix_st(t + beat * 0.5, cached(("mr_v", chord[3] + 12), lambda m=chord[3] + 12: mk_marimba(0.24, m)), None, 0.048, -0.25)
                mix_st(t + beat * 0.5, HAT, None, 0.028, 0.20)

            else:  # cheeky_outro (re-anchored beat 1 right at music_resume_s!)
                if t > total_dur - 0.95:
                    break
                if sub == 0:
                    rl, rr = cached(("rh_o", tuple(chord)), lambda c=chord: mk_rhodes(beat * 3.8, c, 2100.0))
                    mix_st(t, rl, rr, 0.105, 0.0)
                if sub in (0, 2):
                    mix_st(t, cached(("bs_o", chord[0] - 12), lambda n0=chord[0] - 12: mk_bass(beat * 1.05, n0, True)), None, 0.155, 0.0)
                    mix_st(t, KICK, None, 0.160, 0.0)
                if sub in (1, 3):
                    mix_st(t, SNARE, None, 0.076, 0.10)
                mix_st(t, cached(("mr", mn), lambda m=mn: mk_marimba(0.30, m)), None, 0.102, -0.26 if sub % 2 == 0 else 0.26)
                if sub in (0, 2):
                    mix_st(t + beat * 0.5, cached(("mr2", chord[2] + 12), lambda m=chord[2] + 12: mk_marimba(0.22, m)), None, 0.062, 0.24)
                mix_st(t + beat * 0.5, HAT, None, 0.028, -0.18)

            t += beat
            step += 1

    # Part A: 0.00s -> music_stop_s (seamless multi-section score through victory celebration!)
    render_groove_segment(0.0, music_stop_s + 0.04, beat=0.4412, force_mode=None)

    # Part B: Re-anchor beat 1 EXACTLY at music_resume_s (70.557s, right on "¡Con cinco gramos...!")
    # so the cheeky upbeat outro slams in ON THE DOWNBEAT with zero awkward off-beat lag!
    render_groove_segment(music_resume_s, total_dur - 0.10, beat=0.432, force_mode="cheeky_outro")

    # Warm resolved musical tonic button right after "¡Nos vemos!" (79.70s -> silky fade to 80.62s)
    t_btn = total_dur - 0.94
    rl_e, rr_e = mk_rhodes(0.92, [53, 57, 60, 64, 69], 2250.0)
    mix_st(t_btn, rl_e, rr_e, 0.135, 0.0)
    mix_st(t_btn, mk_bass(0.85, 41, False), None, 0.165, 0.0)
    mix_st(t_btn, KICK, None, 0.145, 0.0)
    mix_st(t_btn, mk_marimba(0.55, 77), None, 0.110, 0.16)
    mix_st(t_btn + 0.06, mk_marimba(0.50, 81), None, 0.085, -0.18)

    # Stereo studio glue / subtle cross-delay early reflections
    d1, d2 = int(0.023 * SR), int(0.037 * SR)
    L_wet, R_wet = L.copy(), R.copy()
    L_wet[d1:] += R[:-d1] * 0.18
    R_wet[d2:] += L[:-d2] * 0.18

    # Subtle 2.5 kHz vocal pocket EQ + gentle warmth polish on BGM so dialogue shines!
    L_eq = _peaking_eq(L_wet, f0=2500.0, gain_db=-3.8, q=1.15)
    R_eq = _peaking_eq(R_wet, f0=2500.0, gain_db=-3.8, q=1.15)
    L_eq = _peaking_eq(L_eq, f0=1200.0, gain_db=-1.4, q=1.0)
    R_eq = _peaking_eq(R_eq, f0=1200.0, gain_db=-1.4, q=1.0)
    # Keep sub-bass (<140 Hz) tight & mono-centered
    sub_mono = _sos_lp(0.5 * (L_eq + R_eq), 140.0, order=2)
    L_eq = _sos_hp(L_eq, 140.0, order=2) + sub_mono
    R_eq = _sos_hp(R_eq, 140.0, order=2) + sub_mono

    # Calibrate active BGM bus RMS cleanly to -16.5 dBFS BEFORE ducking (gives rich -23 dB pauses / -30 dB under voice!)
    active_mask = np.ones(n_samples, dtype=bool)
    active_mask[int(music_stop_s * SR) : int(music_resume_s * SR)] = False
    active_rms = float(np.sqrt(0.5 * np.mean(L_eq[active_mask] ** 2 + R_eq[active_mask] ** 2) + 1e-12))
    bgm_scale = _db_to_lin(-16.5) / active_rms
    L_eq = np.tanh(L_eq * bgm_scale * 1.05) / 1.05
    R_eq = np.tanh(R_eq * bgm_scale * 1.05) / 1.05

    # Clean intro & outro fades
    fi = int(0.18 * SR)
    fo = int(0.32 * SR)
    L_eq[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    R_eq[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    L_eq[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))
    R_eq[-fo:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo, dtype=np.float32))))

    # APPLY HARD EDITORIAL COMEDY MUSIC-STOP MASK *AFTER* REVERB/EQ SO BGM IS 100% DEAD SILENT!
    mask = np.ones(n_samples, dtype=np.float32)
    i_stop0 = int(round(music_stop_s * SR))
    i_stop1 = min(n_samples, i_stop0 + int(round(0.018 * SR)))  # Razor-tight 18ms tape-brake cut!
    i_res0 = max(i_stop1, int(round((music_resume_s - 0.008) * SR)))
    i_res1 = min(n_samples, int(round(music_resume_s * SR)))    # Crisp 8ms slam-in right onto downbeat!

    if i_stop1 > i_stop0:
        mask[i_stop0:i_stop1] = np.linspace(1.0, 0.0, i_stop1 - i_stop0, dtype=np.float32) ** 1.5
    mask[i_stop1:i_res0] = 0.0
    if i_res1 > i_res0:
        mask[i_res0:i_res1] = np.linspace(0.0, 1.0, i_res1 - i_res0, dtype=np.float32)

    L_eq *= mask
    R_eq *= mask
    return np.stack([L_eq, R_eq], axis=1).astype(np.float32)


# ===========================================================================
# 5. SMOOTH SIDECHAIN DUCKING & 2-PASS EBU R128 MASTERING (-14.5 LUFS)
# ===========================================================================
def _compute_sidechain_envelope(voice_mono: np.ndarray, lookahead_ms: float = 18.0, atk_ms: float = 22.0, rel_ms: float = 165.0) -> np.ndarray:
    """Smooth asymmetric look-ahead speech envelope follower (zero pumping, musical breathing)."""
    n = len(voice_mono)
    hop = 240  # 5 ms hop at 48 kHz -> ultra-fast + ultra-smooth
    n_frames = (n + hop - 1) // hop
    pad = n_frames * hop - n
    v_pad = np.pad(voice_mono, (0, pad))
    # Look ahead by shifting frame energy earlier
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
        if x > cur:
            cur = c_atk * cur + (1.0 - c_atk) * x
        else:
            cur = c_rel * cur + (1.0 - c_rel) * x
        env_f[i] = cur

    x_f = np.arange(n_frames, dtype=np.float32) * hop
    x_s = np.arange(n, dtype=np.float32)
    return np.interp(x_s, x_f, env_f).astype(np.float32)


def _impact_duck_mask(n_samples: int, events: List[SFXEvent]) -> np.ndarray:
    """Brief cinematic -4 dB BGM breath dip right on signature heavy SFX impacts."""
    mask = np.ones(n_samples, dtype=np.float32)
    heavy_names = {"solar_blade_cleave", "swap_lightning_subdrop", "gomita_boing_expand"}
    for ev in events:
        if ev.sfx_name not in heavy_names or ev.gain_db < -3.0:
            continue
        i0 = max(0, int(round((ev.time_s - 0.012) * SR)))
        i_dip = min(n_samples, i0 + int(round(0.024 * SR)))
        i_end = min(n_samples, i_dip + int(round(0.24 * SR)))
        depth = 0.56 if ev.sfx_name == "swap_lightning_subdrop" else 0.68
        if i_dip > i0:
            ramp_dn = np.linspace(1.0, depth, i_dip - i0, dtype=np.float32)
            mask[i0:i_dip] = np.minimum(mask[i0:i_dip], ramp_dn)
        if i_end > i_dip:
            ramp_up = np.linspace(depth, 1.0, i_end - i_dip, dtype=np.float32)
            mask[i_dip:i_end] = np.minimum(mask[i_dip:i_end], ramp_up)
    return mask


def _measure_ebur128(wav_path: str) -> dict:
    p = subprocess.run(
        [FFMPEG_BIN, "-hide_banner", "-nostats", "-i", wav_path, "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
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


def mix_and_master_v6(
    voice_mono: np.ndarray,
    bgm_stereo: np.ndarray,
    sfx_stereo: np.ndarray,
    events: List[SFXEvent],
    out_wav: str = MIX_OUT_PATH,
    music_stop_s: float = MUSIC_STOP_DEFAULT_S,
    music_resume_s: float = MUSIC_RESUME_DEFAULT_S,
) -> dict:
    """
    Combine untouched `voice_mono` + sidechain-ducked stereo BGM + stereo SFX bus,
    then run 2-pass EBU R128 mastering (`loudnorm` -> -14.5 LUFS, TP <= -1.5 dBFS)
    preserving EXACT sample count & duration matching `voice_master.wav`!
    """
    n_samples = len(voice_mono)
    assert len(bgm_stereo) == n_samples and len(sfx_stereo) == n_samples

    # 1. Smooth look-ahead sidechain ducking driven by voice envelope
    env = _compute_sidechain_envelope(voice_mono, lookahead_ms=18.0, atk_ms=22.0, rel_ms=165.0)
    speech_amt = np.clip((env - 0.012) / 0.058, 0.0, 1.0)
    # BGM breathes warmly in pauses (~-23 dBFS) and ducks smoothly under speech (~-30 dBFS, ~12 dB below voice!)
    duck_gain = (0.48 - 0.27 * speech_amt).astype(np.float32) * _impact_duck_mask(n_samples, events)

    # Ensure comedy music-stop window stays 100.000% dead silent on BGM!
    bgm_ducked = bgm_stereo * duck_gain[:, None]

    # Verify silence invariant on BGM bus during dead-stop window
    s_chk0 = int(round((music_stop_s + 0.03) * SR))
    s_chk1 = int(round((music_resume_s - 0.02) * SR))
    bgm_stop_max = float(np.max(np.abs(bgm_ducked[s_chk0:s_chk1])))
    assert bgm_stop_max == 0.0, f"BGM leaked during comedy dead-stop: max={bgm_stop_max}"

    # 2. Balanced studio headroom stem sum (leaves clean headroom for linear EBU R128 mastering!)
    v_st = np.stack([voice_mono, voice_mono], axis=1) * 0.78
    mix = v_st + bgm_ducked * 0.82 + sfx_stereo * 0.54

    # Ultra-transparent safety soft-knee above 0.84 so linear loudnorm hits TP <= -1.5 dBFS effortlessly
    mag = np.abs(mix)
    over = mag > 0.84
    if np.any(over):
        mix = np.where(over, np.sign(mix) * (0.84 + 0.14 * np.tanh((mag - 0.84) / 0.14)), mix).astype(np.float32)

    with tempfile.TemporaryDirectory(prefix="v6_audio_master_") as tmpdir:
        raw_path = os.path.join(tmpdir, "mix_raw.wav")
        tmp_norm = os.path.join(tmpdir, "mix_norm.wav")
        write_wav_stereo(raw_path, mix)

        # Pass 1: Measure EBU R128 parameters
        p1 = subprocess.run(
            [
                FFMPEG_BIN, "-y", "-i", raw_path,
                "-af", "loudnorm=I=-14.5:TP=-1.5:LRA=7:print_format=json",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
        if not m:
            raise RuntimeError(f"Failed parsing FFmpeg loudnorm Pass 1 JSON:\n{p1.stderr[-600:]}")
        st = json.loads(m.group(0))
        af = (
            f"loudnorm=I=-14.5:TP=-1.5:LRA=7:linear=true"
            f":measured_I={st['input_i']}:measured_TP={st['input_tp']}"
            f":measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}"
            f":offset={st['target_offset']}"
        )

        # Pass 2: Transparent linear EBU R128 master to 48 kHz stereo PCM16
        subprocess.run(
            [
                FFMPEG_BIN, "-y", "-i", raw_path,
                "-af", af,
                "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
                tmp_norm,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Enforce exact sample count matching `voice_master.wav` (loudnorm resampling can drift +/- a few samples)
        mastered = read_wav_stereo(tmp_norm)
        if len(mastered) > n_samples:
            mastered = mastered[:n_samples]
        elif len(mastered) < n_samples:
            mastered = np.pad(mastered, ((0, n_samples - len(mastered)), (0, 0)))
        write_wav_stereo(out_wav, mastered)

    stats = _measure_ebur128(out_wav)
    stats["samples"] = n_samples
    stats["duration_s"] = round(n_samples / float(SR), 4)
    stats["bgm_stop_max_abs"] = bgm_stop_max
    return stats


# ===========================================================================
# 6. FULL PIPELINE ENTRYPOINT
# ===========================================================================
def build_all_v6_audio() -> dict:
    t0 = time.time()
    print("[V6 Audio] 1/4 Loading READ-ONLY voice_master.wav & alignment.json...", flush=True)
    voice_mono = read_wav_mono(VOICE_MASTER_PATH)
    n_samples = len(voice_mono)
    dur_s = n_samples / float(SR)
    with open(ALIGNMENT_PATH, "r", encoding="utf-8") as f:
        align = json.load(f)
    print(f"  voice_master.wav: {n_samples} samples ({dur_s:.4f}s @ {SR} Hz mono)", flush=True)

    print(f"[V6 Audio] 2/4 Synthesizing 14 studio-grade 48 kHz SFX WAVs -> {SFX_BANK_DIR}", flush=True)
    bank_paths = generate_sfx_bank(SFX_BANK_DIR)
    print(f"  Generated {len(bank_paths)} stereo 48 kHz 16-bit WAVs in sfx_bank/", flush=True)

    print(f"[V6 Audio] 3/4 Building word-locked cue sheet -> {CUE_SHEET_PATH}", flush=True)
    events, json_events, meta = build_sfx_cue_sheet(align)
    save_sfx_cue_sheet(json_events, meta, CUE_SHEET_PATH)
    t_stop = meta["music_stop_s"]
    t_resume = meta["music_resume_s"]
    print(
        f"  Saved {len(events)} SFX events | Comedy Music-Stop: {t_stop:.4f}s -> {t_resume:.4f}s "
        f"({meta['dead_silence_duration_s']:.3f}s DEAD SILENT BGM)",
        flush=True,
    )

    print("[V6 Audio] 4/4 Synthesizing multi-section stereo BGM + mixing + 2-pass EBU R128 mastering...", flush=True)
    sfx_bus = render_sfx_bus(n_samples, events, SFX_BANK_DIR)
    bgm_bus = synth_bgm_v6(n_samples, align, music_stop_s=t_stop, music_resume_s=t_resume)
    stats = mix_and_master_v6(
        voice_mono=voice_mono,
        bgm_stereo=bgm_bus,
        sfx_stereo=sfx_bus,
        events=events,
        out_wav=MIX_OUT_PATH,
        music_stop_s=t_stop,
        music_resume_s=t_resume,
    )

    elapsed = time.time() - t0
    print(
        f"[V6 Audio] DONE in {elapsed:.2f}s! Output: {MIX_OUT_PATH}\n"
        f"  Duration: {stats['duration_s']:.4f}s ({stats['samples']} samples @ {SR} Hz stereo)\n"
        f"  EBU R128: I={stats['I']} LUFS | LRA={stats['LRA']} LU | True Peak={stats['Peak']} dBFS\n"
        f"  Comedy Music-Stop BGM floor check: max_abs={stats['bgm_stop_max_abs']:.6f}",
        flush=True,
    )
    return {"meta": meta, "stats": stats, "bank_paths": bank_paths}


if __name__ == "__main__":
    build_all_v6_audio()
