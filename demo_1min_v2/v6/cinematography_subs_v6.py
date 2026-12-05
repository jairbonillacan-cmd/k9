"""
Motor Roblox Studio V6/V8 — Fast-Paced Cinematography, Baam (@Baamcito) 1-Word Sticker
Subtitles, Multi-Word Karaoke Subtitles, Macro Callout Pills & High-CTR YouTube Thumbnail.

Exports:
  - build_shot_table_v6(align: dict) -> list[ShotSpec]
  - query_shot_v6(shots: list[ShotSpec], t: float) -> tuple[ShotSpec, tuple, tuple, float, float, float, float]
  - normalize_baam_word(raw_word: str) -> str
  - build_baam_words_v8(align: dict) -> list[dict]
  - query_baam_word_v8(bwords: list[dict], t: float) -> tuple[Optional[dict], float]
  - render_baam_subtitle_rgba(word_str: str, is_red: bool = False) -> tuple[np.ndarray, int, int]
  - build_subtitle_chunks_v6(align: dict) -> list[SubtitleChunk]
  - query_subtitle_chunk_v6(chunks: list[SubtitleChunk], t: float) -> Optional[SubtitleChunk]
  - active_word_index(chunk: SubtitleChunk, t: float) -> int
  - render_subtitle_chunk_rgba(chunk: SubtitleChunk, t: float, active_idx: Optional[int] = None) -> tuple[np.ndarray, int, int]
  - make_macro_callout_pill(text: str) -> tuple[np.ndarray, int, int]
  - compose_youtube_thumbnail_v6(hero_rgb: Image.Image, out_path: str) -> Image.Image
"""
from __future__ import annotations

import math
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    from scipy.ndimage import distance_transform_edt as _edt
except Exception:
    _edt = None

try:
    from .contracts_v6 import BLOCK_TIMINGS, ShotSpec, SubtitleChunk, TOTAL_DURATION
except ImportError:
    from contracts_v6 import BLOCK_TIMINGS, ShotSpec, SubtitleChunk, TOTAL_DURATION


# ===========================================================================
# 0. TYPOGRAPHY & DESIGN TOKENS
# ===========================================================================
FONT_DIR = r"C:\Windows\Fonts"
FONT_REG = os.path.join(FONT_DIR, "segoeui.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "segoeuib.ttf")
FONT_MONO = os.path.join(FONT_DIR, "consolab.ttf")
FONT_DISP = os.path.join(FONT_DIR, "bahnschrift.ttf")
FONT_BAAM = os.path.join(FONT_DIR, "ariblk.ttf")
FONT_FALLBACK = os.path.join(FONT_DIR, "arialbd.ttf")

# Baam (@Baamcito) + Estilo 3 vibrant sticker palette
BAAM_WHITE = (255, 255, 255)
BAAM_RED = (255, 59, 59)       # #FF3B3B punch red
BAAM_GOLD = (255, 209, 102)    # #FFD166 emotional 3C revelation gold
BAAM_YELLOW = (255, 230, 0)    # #FFE600 chunky thumbnail yellow
BAAM_EMERALD = (0, 214, 108)   # Roblox vibrant emerald pop

# Restrained dark-graphite palette (aligned with ui_cards_v2.py)
BG_CARD = (15, 17, 23, 220)
HAIRLINE = (255, 255, 255, 38)
TXT_WHITE = (246, 248, 252, 255)
TXT_MUTED = (138, 146, 164, 255)
SUB_AMBER = (255, 214, 92, 255)
SUB_HIGHLIGHT = (255, 196, 78, 255)
SUB_STROKE = (12, 14, 22, 248)

DOT_AMBER = (240, 184, 72, 255)
DOT_EMERALD = (48, 196, 124, 255)
METRIC_AMBER = (248, 220, 152, 255)
METRIC_EMERALD = (164, 240, 198, 255)

SUPERSAMPLE = 3  # 3x supersampling for legacy V6/V7 strips
BAAM_SUPERSAMPLE = 4  # 4x supersampling for razor-round Baam sticker subtitles!

_FONT_CACHE: Dict[Tuple[str, int, Optional[str]], ImageFont.FreeTypeFont] = {}


def _load_font(path: str, px: int, variation: Optional[str] = None) -> ImageFont.FreeTypeFont:
    key = (path, px, variation)
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        return cached
    chosen = path if os.path.exists(path) else (FONT_FALLBACK if os.path.exists(FONT_FALLBACK) else "")
    if chosen:
        f = ImageFont.truetype(chosen, max(6, int(px)))
        if variation:
            try:
                f.set_variation_by_name(variation)
            except Exception:
                pass
    else:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _f3(path: str, logical_px: float, variation: Optional[str] = None) -> ImageFont.FreeTypeFont:
    return _load_font(path, int(round(logical_px * SUPERSAMPLE)), variation=variation)


def _round4(v: float) -> int:
    return max(4, int(math.ceil(v / 4.0) * 4))


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def _lerp3(a: Tuple[float, float, float], b: Tuple[float, float, float], u: float) -> Tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def _dist3(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _eval_ease(name: str, u: float) -> float:
    u = _clamp(u, 0.0, 1.0)
    if name == "linear":
        return u
    if name == "cubic_out":
        return 1.0 - (1.0 - u) ** 3
    if name == "expo_out":
        return 1.0 if u >= 1.0 else 1.0 - (2.0 ** (-9.0 * u))
    if name == "sine_in_out":
        return 0.5 * (1.0 - math.cos(math.pi * u))
    if name == "back_out":
        # Subtle restrained camera settle overshoot (~4%)
        c1 = 1.15
        c3 = c1 + 1.0
        return 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)
    # Default: quint_out
    return 1.0 - (1.0 - u) ** 5


# ===========================================================================
# 1. FAST-PACED 39-SHOT CINEMATOGRAPHY TABLE & CAMERA QUERY
# ===========================================================================
def _block_active_spans(align: dict) -> Tuple[Dict[str, Tuple[float, float]], float]:
    """
    Compute contiguous active [start, end] spans per block matching DemoV2Timeline.active_block(t),
    covering [0.0, total_duration] with zero gaps or overlaps.
    """
    total_dur = float(align.get("duration", TOTAL_DURATION)) if isinstance(align, dict) else TOTAL_DURATION
    lines = align.get("lines", []) if isinstance(align, dict) else []

    ordered: List[Tuple[str, float]] = []
    if lines:
        for ln in lines:
            ordered.append((str(ln["id"]), float(ln["start"])))
    else:
        for bid, (st, _) in BLOCK_TIMINGS.items():
            ordered.append((bid, float(st)))

    spans: Dict[str, Tuple[float, float]] = {}
    for idx, (bid, st) in enumerate(ordered):
        s_start = 0.0 if idx == 0 else st
        s_end = ordered[idx + 1][1] if (idx + 1 < len(ordered)) else total_dur
        spans[bid] = (s_start, max(s_start + 0.1, s_end))
    return spans, total_dur


def _find_word_ts(
    align: dict,
    block_id: str,
    word_lower: str,
    fallback: float,
    use_end: bool = False,
    after: float = -1.0,
) -> float:
    """Locate an exact word start/end timestamp inside a block from alignment.json."""
    if not isinstance(align, dict):
        return fallback
    for w in align.get("words", []):
        if w.get("line_id") != block_id:
            continue
        ts = float(w["end"] if use_end else w["start"])
        if ts < after:
            continue
        raw = str(w.get("word", w.get("display", ""))).strip().lower()
        if raw == word_lower:
            return ts
    return fallback


def build_shot_table_v6(align: dict) -> List[ShotSpec]:
    """
    Build a declarative fast-paced YouTube storytime edit table (39 distinct shots across
    0.00..80.6226s, ~2.07s avg shot length) with strict 180-degree continuity, safe-zone
    character head framing, and 5 Macro Visual Storytelling Insert Shots around origin (0, 2.0, 0).
    """
    spans, total_dur = _block_active_spans(align)

    def span(bid: str) -> Tuple[float, float]:
        return spans[bid]

    def cut(t_val: float, lo: float, hi: float, margin: float = 0.35) -> float:
        return round(_clamp(t_val, lo + margin, hi - margin), 4)

    shots: List[ShotSpec] = []

    def add_block_shots(bid: str, specs: Sequence[Tuple[float, str, dict]]) -> None:
        """
        Append contiguous shots inside `bid` active span.
        Each item in `specs` is `(t_end_or_sentinel, kind, kwargs)` where the last item's
        `t_end` is snapped strictly to `span(bid)[1]` so zero gaps/overlaps ever occur.
        """
        b0, b1 = span(bid)
        cur = b0
        for i, (t_next, kind, kw) in enumerate(specs):
            end_t = b1 if i == len(specs) - 1 else cut(t_next, cur, b1, margin=0.25)
            idx_num = len(shots) + 1
            shots.append(
                ShotSpec(
                    shot_id=f"S{idx_num:02d}_{bid}_{i + 1}",
                    block_id=bid,
                    t_start=cur,
                    t_end=end_t,
                    kind=kind,
                    cam_pos_start=kw["p0"],
                    cam_pos_end=kw["p1"],
                    cam_tgt_start=kw["t0"],
                    cam_tgt_end=kw["t1"],
                    fov=float(kw.get("fov", 42.0)),
                    dof_str=float(kw.get("dof", 0.68)),
                    focus_dist=float(kw.get("focus", 7.5)),
                    cam_roll=float(kw.get("roll", 0.0)),
                    ease=str(kw.get("ease", "quint_out")),
                    callout_tag=kw.get("callout"),
                )
            )
            cur = end_t

    # -----------------------------------------------------------------------
    # B001 (Coliseo hook): Establish -> Low-Angle Dante -> Kiro Shock -> INSERT #1 Gomita Palm
    # Stage slots: Kiro (-2.3, 0.14, 0.9), Dante (2.6, 0.14, 0.3, floating), Beto (-5.8), Nube (-5.2)
    # -----------------------------------------------------------------------
    t_b001_dante = _find_word_ts(align, "B001", "dante", 2.86) - 0.06
    t_b001_kiro = _find_word_ts(align, "B001", "yo", 5.78) - 0.10
    t_b001_ins = _find_word_ts(align, "B001", "una", 7.78, after=7.0) - 0.38  # ~7.40s ("y una gomita en el bolsillo")
    add_block_shots(
        "B001",
        [
            (
                t_b001_dante,
                "scene",
                dict(
                    p0=(0.0, 5.75, 12.6), p1=(0.0, 4.85, 10.6),
                    t0=(0.1, 3.60, 0.2), t1=(0.1, 3.55, 0.2),
                    fov=45.0, dof=0.58, focus=11.0, ease="quint_out",
                ),
            ),
            (
                t_b001_kiro,
                "scene",
                dict(
                    # Low-angle OTS duel keeping Kiro left & floating Dante high right
                    p0=(-1.6, 3.05, 8.3), p1=(-0.75, 3.30, 7.1),
                    t0=(1.85, 4.85, 0.3), t1=(2.35, 5.05, 0.3),
                    fov=41.0, dof=0.72, focus=7.6, roll=1.6, ease="quint_out",
                ),
            ),
            (
                t_b001_ins,
                "scene",
                dict(
                    # Punch-in close-up on Kiro ("y yo solo traía un poder Rango F")
                    p0=(-1.05, 4.15, 7.2), p1=(-1.38, 4.08, 6.25),
                    t0=(-2.30, 4.06, 0.9), t1=(-2.30, 4.06, 0.9),
                    fov=38.0, dof=0.80, focus=5.8, ease="expo_out",
                ),
            ),
            (
                span("B001")[1],
                "insert_gomita_palm",
                dict(
                    # MACRO INSERT #1: 150g Gomita in Kiro's real textured R6 hand around (0, 2.0, 0)
                    # Tight elevated push-in lifts hand cleanly above y=956 subtitle & clears top-left pill!
                    p0=(0.28, 2.18, 3.55), p1=(-0.08, 2.04, 2.92),
                    t0=(-0.06, 1.92, 0.02), t1=(-0.02, 1.94, 0.02),
                    fov=34.5, dof=0.88, focus=3.22, ease="quint_out",
                    callout="Gomita · 150 g",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B002 (Dante Solar Cleave & Boast): Low Cleave -> Gold Armor CU -> Reverse OTS -> Kiro Reaction
    # -----------------------------------------------------------------------
    t_b002_armor = _find_word_ts(align, "B002", "mi", 12.147) - 0.12
    t_b002_ots = _find_word_ts(align, "B002", "soldada", 14.067) + 0.18
    t_b002_react = _find_word_ts(align, "B002", "basura", 16.807) - 0.22
    add_block_shots(
        "B002",
        [
            (
                t_b002_armor,
                "scene",
                dict(
                    # Low-angle wide-medium capturing Dante's dt=0.68s Solar Cleave!
                    p0=(0.95, 3.20, 8.3), p1=(1.55, 3.55, 6.95),
                    t0=(2.35, 3.95, 0.3), t1=(2.55, 4.10, 0.3),
                    fov=42.0, dof=0.72, focus=7.4, roll=-1.8, ease="expo_out",
                ),
            ),
            (
                t_b002_ots,
                "scene",
                dict(
                    # Heroic boast close-up on Dante's gleaming gold armor ("ocho kilos")
                    p0=(1.55, 4.15, 6.85), p1=(1.88, 4.05, 5.90),
                    t0=(2.60, 4.05, 0.3), t1=(2.60, 3.98, 0.3),
                    fov=37.0, dof=0.82, focus=6.0, ease="quint_out",
                ),
            ),
            (
                t_b002_react,
                "scene",
                dict(
                    # Reverse OTS from Dante's +Z side onto Kiro (180° preserved: Kiro left, Dante right!)
                    p0=(3.85, 4.35, 6.85), p1=(3.45, 4.20, 6.25),
                    t0=(-1.10, 3.88, 0.7), t1=(-1.60, 3.98, 0.8),
                    fov=41.0, dof=0.76, focus=6.8, ease="quint_out",
                ),
            ),
            (
                span("B002")[1],
                "scene",
                dict(
                    # Kiro deadpan/suspicious side-eye + squad panic
                    p0=(-1.55, 4.15, 7.65), p1=(-1.95, 4.06, 6.45),
                    t0=(-2.65, 3.98, 0.85), t1=(-2.35, 4.05, 0.9),
                    fov=39.0, dof=0.78, focus=6.0, ease="cubic_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B003 (Guild Hall Flashback): Wide -> INSERT #2 Rank Wheel -> Dante Laugh -> High-Angle Kneeling Cry
    # Stage slots: Kiro (-1.4, 0.04, 0.4), Rocco (0.6, 0.04, -3.8), Dante (3.2, 0.04, -0.6)
    # -----------------------------------------------------------------------
    t_b003_wheel_s = _find_word_ts(align, "B003", "me", 21.019) - 0.02
    t_b003_wheel_e = _find_word_ts(align, "B003", "menos", 23.839) + 0.04  # ~23.88s (matches ~21.0..23.8s!)
    t_b003_cry = _find_word_ts(align, "B003", "medio", 25.179) + 0.25
    add_block_shots(
        "B003",
        [
            (
                t_b003_wheel_s,
                "scene",
                dict(
                    # Guild Hall establishing wide (stained glass, ranking board, Rocco, Dante, Kiro)
                    p0=(0.0, 5.05, 11.1), p1=(-0.30, 4.65, 9.7),
                    t0=(-0.20, 3.45, -0.6), t1=(-0.20, 3.45, -0.6),
                    fov=44.0, dof=0.60, focus=9.8, ease="quint_out",
                ),
            ),
            (
                t_b003_wheel_e,
                "insert_rank_wheel",
                dict(
                    # MACRO INSERT #2: Tight elevated close-up centered on upper "F · RANGO F" wedge & crimson pointer
                    # (FOV=35°, raised cam_tgt y=2.48->2.52 drops lower "A"/"B" letters 100% clear of y=956 subtitles!)
                    p0=(-0.18, 2.58, 4.02), p1=(0.08, 2.52, 3.54),
                    t0=(0.0, 2.48, -0.10), t1=(0.0, 2.52, -0.10),
                    fov=35.0, dof=0.86, focus=3.88, ease="quint_out",
                    callout="Rango F · Máx. 500 g",
                ),
            ),
            (
                t_b003_cry,
                "scene",
                dict(
                    # Laughing Dante pointing & mocking Kiro
                    p0=(1.45, 4.35, 6.85), p1=(1.85, 4.22, 6.05),
                    t0=(2.90, 4.02, -0.6), t1=(3.15, 4.08, -0.6),
                    fov=39.0, dof=0.78, focus=6.6, ease="quint_out",
                ),
            ),
            (
                span("B003")[1],
                "scene",
                dict(
                    # High-angle tragic-comedy shot looking down at kneeling crying Kiro + tear puddle!
                    p0=(-0.35, 5.25, 5.85), p1=(-0.82, 4.82, 4.95),
                    t0=(-1.40, 2.95, 0.4), t1=(-1.40, 2.82, 0.4),
                    fov=38.0, dof=0.82, focus=5.4, roll=-2.0, ease="cubic_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B004 (Harbor Cafe): Warm Establish -> Kiro Side-Eye CU -> Beto Backpack Reveal
    # Stage slots: Kiro (-2.45, 0.04, 1.4), Beto (2.45, 0.04, 1.4), Nube (-5.15, 0.04, 0.4)
    # -----------------------------------------------------------------------
    t_b004_sus = _find_word_ts(align, "B004", "al", 30.31) - 0.10
    t_b004_bag = _find_word_ts(align, "B004", "sacó", 31.91) - 0.12
    add_block_shots(
        "B004",
        [
            (
                t_b004_sus,
                "scene",
                dict(
                    # Harbor Cafe warm establishing showing panoramic ocean vista & squad
                    p0=(-0.30, 4.65, 10.6), p1=(-0.20, 4.35, 9.2),
                    t0=(-0.40, 3.55, 1.0), t1=(-0.35, 3.55, 1.0),
                    fov=43.0, dof=0.62, focus=8.8, ease="quint_out",
                ),
            ),
            (
                t_b004_bag,
                "scene",
                dict(
                    # Tight suspicious side-eye close-up on Kiro
                    p0=(-1.35, 4.18, 6.85), p1=(-1.65, 4.10, 6.05),
                    t0=(-2.45, 4.05, 1.4), t1=(-2.45, 4.05, 1.4),
                    fov=37.0, dof=0.82, focus=5.0, ease="expo_out",
                ),
            ),
            (
                span("B004")[1],
                "scene",
                dict(
                    # Medium push-in on Beto revealing glowing Gomita from his backpack
                    p0=(1.00, 4.25, 7.65), p1=(1.45, 4.10, 6.55),
                    t0=(2.35, 3.82, 1.4), t1=(2.42, 3.92, 1.4),
                    fov=39.0, dof=0.78, focus=5.6, ease="quint_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B005 (Beto Gomita Demo): Beto OTS -> INSERT #3 Gomita Table -> Kiro Eureka Hop -> Hyped Cafe Pop
    # -----------------------------------------------------------------------
    t_b005_ins_s = _find_word_ts(align, "B005", "gelatina", 35.551)  # ~35.55s ("pesa nomás ciento cincuenta gramos")
    t_b005_ins_e = _find_word_ts(align, "B005", "parece", 37.711) + 0.28  # ~37.99s
    t_b005_pop = _find_word_ts(align, "B005", "pum", 39.691) - 0.08
    add_block_shots(
        "B005",
        [
            (
                t_b005_ins_s,
                "scene",
                dict(
                    # Medium OTS on Beto demonstrating his compressed jelly wall
                    p0=(0.60, 4.30, 8.2), p1=(1.10, 4.18, 7.2),
                    t0=(2.25, 3.95, 1.4), t1=(2.40, 3.95, 1.4),
                    fov=40.0, dof=0.74, focus=6.2, ease="quint_out",
                ),
            ),
            (
                t_b005_ins_e,
                "insert_gomita_table",
                dict(
                    # MACRO INSERT #3: Glowing 150g Gomita sitting on wooden harbor cafe table
                    p0=(-0.34, 2.52, 3.82), p1=(0.20, 2.30, 3.18),
                    t0=(0.0, 2.04, 0.0), t1=(0.0, 2.00, 0.0),
                    fov=36.0, dof=0.88, focus=3.48, ease="quint_out",
                    callout="Muro comprimido · 150 g",
                ),
            ),
            (
                t_b005_pop,
                "scene",
                dict(
                    # Kiro starry-eyed Eureka hop (generous headroom for jump apex!)
                    p0=(-1.10, 4.10, 8.55), p1=(-1.45, 4.35, 7.65),
                    t0=(-2.45, 4.12, 1.4), t1=(-2.45, 4.28, 1.4),
                    fov=41.0, dof=0.74, focus=6.5, ease="quint_out",
                ),
            ),
            (
                span("B005")[1],
                "scene",
                dict(
                    # Wide cafe trio hype pop on "¡pum, trampolín gigante!"
                    p0=(-0.20, 4.45, 9.8), p1=(0.10, 4.20, 8.6),
                    t0=(-0.20, 3.70, 1.3), t1=(-0.20, 3.72, 1.3),
                    fov=43.0, dof=0.66, focus=8.0, ease="expo_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B006 (Coliseo Lock-In): Low-Angle Kiro -> OTS Dante Leap -> INSERT #4a/b Crimson Crystal
    # -----------------------------------------------------------------------
    t_b006_dante = _find_word_ts(align, "B006", "no", 42.592) - 0.02
    t_b006_crys_s = _find_word_ts(align, "B006", "solo", 44.552) - 0.12  # ~44.43s
    t_b006_crys_mid = _find_word_ts(align, "B006", "que", 47.052, after=46.5) - 0.15  # ~46.90s
    add_block_shots(
        "B006",
        [
            (
                t_b006_dante,
                "scene",
                dict(
                    # Low-angle heroic lock-in back on Kiro in the Coliseo
                    p0=(-1.10, 2.85, 7.45), p1=(-1.40, 3.18, 6.25),
                    t0=(-2.30, 3.98, 0.9), t1=(-2.30, 4.08, 0.9),
                    fov=40.0, dof=0.76, focus=5.8, roll=-1.5, ease="expo_out",
                ),
            ),
            (
                t_b006_crys_s,
                "scene",
                dict(
                    # Wide OTS tension framing Dante coiling/leaping in gold armor
                    p0=(-2.75, 3.90, 9.25), p1=(-1.75, 4.20, 8.20),
                    t0=(1.30, 4.20, 0.4), t1=(1.80, 4.55, 0.4),
                    fov=43.0, dof=0.68, focus=8.6, ease="quint_out",
                ),
            ),
            (
                t_b006_crys_mid,
                "insert_crimson_crystal",
                dict(
                    # MACRO INSERT #4a: Sweep across Dante's Solar Sword hilt & crossguard
                    p0=(-0.82, 2.38, 3.92), p1=(-0.22, 2.16, 3.42),
                    t0=(0.0, 2.02, 0.0), t1=(0.0, 2.00, 0.0),
                    fov=37.0, dof=0.86, focus=3.68, roll=-2.0, ease="quint_out",
                    callout="Cristal solar · 180 g",
                ),
            ),
            (
                span("B006")[1],
                "insert_crimson_crystal",
                dict(
                    # MACRO INSERT #4b: Extreme snap zoom straight onto pulsing 180g crimson gem
                    p0=(0.24, 2.10, 3.12), p1=(0.04, 2.04, 2.62),
                    t0=(0.0, 2.00, 0.0), t1=(0.0, 2.00, 0.0),
                    fov=33.0, dof=0.92, focus=2.86, roll=2.5, ease="expo_out",
                    callout="Cristal solar · 180 g",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B007 (The Swap Snap): Dutch Action Lightning Snap -> INSERT #5 Swap Hands
    # -----------------------------------------------------------------------
    t_b007_ins = _find_word_ts(align, "B007", "intercambio", 49.603) - 0.05  # ~49.55s (right after zap at 49.40s!)
    add_block_shots(
        "B007",
        [
            (
                t_b007_ins,
                "scene",
                dict(
                    # Dynamic Dutch-angle duel capturing Kiro's snap + branching swap lightning!
                    p0=(0.0, 4.15, 10.6), p1=(0.0, 3.95, 8.9),
                    t0=(0.20, 3.75, 0.5), t1=(0.20, 3.75, 0.5),
                    fov=44.0, dof=0.66, focus=9.2, roll=-3.2, ease="expo_out",
                ),
            ),
            (
                span("B007")[1],
                "insert_swap_hands",
                dict(
                    # MACRO INSERT #5: Tight push-in on Kiro's real R6 sleeve/180g Crystal <-> Dante's real R6 arm/Solar Hilt + 150g Gomita
                    # Lifted framing keeps both sleeves & hilt cleanly above y=956 subtitles and clears top-left pill!
                    p0=(0.0, 2.08, 4.22), p1=(0.0, 2.00, 3.62),
                    t0=(0.0, 1.92, 0.06), t1=(0.0, 1.94, 0.06),
                    fov=36.0, dof=0.86, focus=3.86, roll=1.8, ease="expo_out",
                    callout="180 g ⇄ 150 g",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B008 (Giant Gomita Catapult): Slam Impact -> Upward Sky-Launch -> Squad Cheer Watch
    # -----------------------------------------------------------------------
    t_b008_launch = _find_word_ts(align, "B008", "mi", 52.405) - 0.05
    t_b008_squad = _find_word_ts(align, "B008", "creciendo", 54.365)
    add_block_shots(
        "B008",
        [
            (
                t_b008_launch,
                "scene",
                dict(
                    # Dutch-angle impact shot on Dante slamming onto giant emerald Gomita (p=0.14)
                    p0=(0.30, 4.10, 11.4), p1=(0.80, 3.70, 9.8),
                    t0=(2.25, 3.60, 0.35), t1=(2.50, 3.40, 0.35),
                    fov=45.0, dof=0.68, focus=10.2, roll=3.5, ease="expo_out",
                ),
            ),
            (
                t_b008_squad,
                "scene",
                dict(
                    # Wide upward catapult track following Dante spinning skyward!
                    p0=(0.20, 4.20, 13.0), p1=(0.85, 5.20, 12.2),
                    t0=(1.40, 4.80, 0.1), t1=(2.45, 6.85, -0.35),
                    fov=47.0, dof=0.58, focus=12.4, roll=-2.5, ease="quint_out",
                ),
            ),
            (
                span("B008")[1],
                "scene",
                dict(
                    # Low-angle Kiro & squad fist-pumping + tilting up as Dante vanishes skyward
                    p0=(-1.20, 2.75, 9.6), p1=(-0.40, 3.45, 11.2),
                    t0=(-2.40, 4.25, 0.4), t1=(1.15, 6.55, -0.4),
                    fov=45.0, dof=0.64, focus=9.8, ease="cubic_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B009 (Coliseo Victory): Nube & Kiro Confetti CU -> Low-Angle Heroic Trio Champion Push
    # Stage slots: Kiro (0.0, 0.14, 0.8), Nube (-3.1, 0.14, 0.2), Beto (3.1, 0.14, 0.2)
    # -----------------------------------------------------------------------
    t_b009_trio = _find_word_ts(align, "B009", "somos", 59.694) - 0.65  # ~59.04s right on Nube laugh!
    add_block_shots(
        "B009",
        [
            (
                t_b009_trio,
                "scene",
                dict(
                    # Joyful close-medium on Nube celebrating beside Kiro in sunset confetti
                    p0=(-2.05, 4.20, 7.65), p1=(-1.55, 4.10, 6.85),
                    t0=(-2.55, 3.98, 0.3), t1=(-2.15, 4.02, 0.4),
                    fov=40.0, dof=0.74, focus=6.8, ease="quint_out",
                ),
            ),
            (
                span("B009")[1],
                "scene",
                dict(
                    # Low-angle heroic victory push-in framing all three champions!
                    p0=(0.0, 3.45, 11.2), p1=(0.0, 3.95, 9.2),
                    t0=(0.0, 3.88, 0.5), t1=(0.0, 3.98, 0.6),
                    fov=44.0, dof=0.64, focus=9.4, ease="quint_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B010 (Guild Hall Trophy -> Patch 2.0 Nerf): Trophy Wide -> Rocco/Board -> Dutch Shock -> Soul-Pale CU
    # Stage slots: Kiro (-1.4, 0.04, 0.4), Rocco (0.6, 0.04, -3.8), Beto (2.8, 0.04, -0.2), Nube (-4.2)
    # -----------------------------------------------------------------------
    t_b010_rocco = _find_word_ts(align, "B010", "pero", 63.632) + 0.08
    t_b010_nerf = _find_word_ts(align, "B010", "metieron", 65.532) - 0.12  # ~65.41s right after p=0.48!
    t_b010_pale = _find_word_ts(align, "B010", "habilidad", 67.532) - 0.18
    add_block_shots(
        "B010",
        [
            (
                t_b010_rocco,
                "scene",
                dict(
                    # Celebratory Guild Hall wide showing gleaming golden Trophy & team
                    p0=(0.0, 4.75, 10.6), p1=(-0.30, 4.45, 9.2),
                    t0=(-0.30, 3.60, -0.4), t1=(-0.30, 3.60, -0.4),
                    fov=44.0, dof=0.62, focus=9.2, ease="quint_out",
                ),
            ),
            (
                t_b010_nerf,
                "scene",
                dict(
                    # Clear corridor between Kiro (-1.4) & Beto (+2.8) straight to Rocco & Parche 2.0 board
                    p0=(0.85, 4.60, 4.85), p1=(0.70, 4.45, 3.65),
                    t0=(0.60, 3.98, -3.7), t1=(0.60, 4.02, -3.8),
                    fov=40.0, dof=0.72, focus=8.0, ease="quint_out",
                ),
            ),
            (
                t_b010_pale,
                "scene",
                dict(
                    # Dutch-angle shock snap as Kiro & team plank-freeze on Patch 2.0!
                    p0=(-0.40, 4.25, 8.65), p1=(-0.90, 4.08, 7.25),
                    t0=(-1.20, 3.75, 0.3), t1=(-1.40, 3.88, 0.4),
                    fov=40.0, dof=0.76, focus=7.2, roll=-4.2, ease="expo_out",
                ),
            ),
            (
                span("B010")[1],
                "scene",
                dict(
                    # Slow tragic close-up zoom onto soul-pale Kiro ("a cinco gramos")
                    p0=(-0.85, 4.10, 6.65), p1=(-1.15, 4.06, 5.75),
                    t0=(-1.40, 4.02, 0.4), t1=(-1.40, 4.06, 0.4),
                    fov=37.0, dof=0.84, focus=5.6, roll=-5.0, ease="cubic_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B011 (Deadpan Comedy Punchline): Flat Deadpan CU -> Angry Pout Medium Wide
    # Stage slots: Kiro (0.0, 0.04, 1.2), Nube (-3.9, 0.04, 0.4), Beto (3.9, 0.04, 0.4)
    # -----------------------------------------------------------------------
    t_b011_pout = _find_word_ts(align, "B011", "con", 70.557) - 0.04
    add_block_shots(
        "B011",
        [
            (
                t_b011_pout,
                "scene",
                dict(
                    # Straight-on flat sitcom deadpan punch-in on "¿Cinco gramos? <sigh>"
                    p0=(0.0, 4.10, 6.95), p1=(0.0, 4.10, 6.25),
                    t0=(0.0, 4.08, 1.2), t1=(0.0, 4.08, 1.2),
                    fov=36.0, dof=0.84, focus=5.3, roll=0.0, ease="linear",
                ),
            ),
            (
                span("B011")[1],
                "scene",
                dict(
                    # Fiery angry pout finger-point with laughing Beto & Nube flanking
                    p0=(0.35, 4.15, 8.85), p1=(-0.15, 4.05, 7.65),
                    t0=(0.0, 3.88, 1.0), t1=(0.0, 3.88, 1.0),
                    fov=41.0, dof=0.72, focus=7.1, roll=1.8, ease="back_out",
                ),
            ),
        ],
    )

    # -----------------------------------------------------------------------
    # B012 (Charismatic YouTuber Outro): Host CU -> Trio CTA Pull-Back -> Final Wink Punch-In
    # -----------------------------------------------------------------------
    t_b012_trio = _find_word_ts(align, "B012", "truco", 76.152) - 0.10
    t_b012_wink = _find_word_ts(align, "B012", "nos", 79.192) - 0.34
    add_block_shots(
        "B012",
        [
            (
                t_b012_trio,
                "scene",
                dict(
                    # Warm host close-medium looking straight into lens
                    p0=(-0.35, 4.15, 7.45), p1=(0.0, 4.10, 6.75),
                    t0=(0.0, 4.02, 1.2), t1=(0.0, 4.02, 1.2),
                    fov=39.0, dof=0.78, focus=5.8, ease="quint_out",
                ),
            ),
            (
                t_b012_wink,
                "scene",
                dict(
                    # Warm trio pull-back revealing cheering Nube & Beto + space for Subscribe pill
                    p0=(0.0, 4.25, 9.65), p1=(0.0, 4.15, 10.65),
                    t0=(0.0, 3.72, 0.9), t1=(0.0, 3.72, 0.9),
                    fov=44.0, dof=0.66, focus=9.0, ease="cubic_out",
                ),
            ),
            (
                total_dur,
                "scene",
                dict(
                    # Final charismatic wink salute ("¡Nos vemos!")
                    p0=(0.15, 4.10, 7.45), p1=(0.0, 4.12, 6.55),
                    t0=(0.0, 4.04, 1.2), t1=(0.0, 4.04, 1.2),
                    fov=38.0, dof=0.80, focus=5.7, ease="quint_out",
                ),
            ),
        ],
    )

    # Guarantee exact boundary lock [0.0, total_dur]
    if shots:
        shots[0].t_start = 0.0
        shots[-1].t_end = total_dur
        for i in range(len(shots) - 1):
            shots[i + 1].t_start = shots[i].t_end
    return shots


def _find_shot(shots: Sequence[ShotSpec], t: float) -> ShotSpec:
    """O(log N) binary search over contiguous sorted shots."""
    lo, hi = 0, len(shots) - 1
    if t <= shots[0].t_start:
        return shots[0]
    if t >= shots[hi].t_end:
        return shots[hi]
    while lo <= hi:
        mid = (lo + hi) // 2
        s = shots[mid]
        if t < s.t_start:
            hi = mid - 1
        elif t >= s.t_end:
            lo = mid + 1
        else:
            return s
    return shots[min(max(lo, 0), len(shots) - 1)]


def query_shot_v6(
    shots: List[ShotSpec], t: float
) -> Tuple[ShotSpec, Tuple[float, float, float], Tuple[float, float, float], float, float, float, float]:
    """
    Evaluate live camera state at timestamp `t` with smooth easing, live dolly focus rack,
    impact FOV punch (B007 swap snap & B008 slam), and organic handheld breathing (±0.014).

    Returns: `(shot, cam_pos, cam_tgt, fov, focus_dist, dof_str, cam_roll)`
    """
    if not shots:
        raise ValueError("shots table must be non-empty")

    shot = _find_shot(shots, t)
    dur = max(1e-4, shot.t_end - shot.t_start)
    u = _clamp((t - shot.t_start) / dur, 0.0, 1.0)
    e = _eval_ease(shot.ease, u)

    cam_pos = _lerp3(shot.cam_pos_start, shot.cam_pos_end, e)
    cam_tgt = _lerp3(shot.cam_tgt_start, shot.cam_tgt_end, e)

    # Organic handheld breathing (±0.014 studs on scene shots, gentler ±0.007 on tight macro stages)
    amp = 0.007 if shot.kind != "scene" else 0.014
    cam_pos = (
        float(cam_pos[0] + math.sin(t * 1.27 + 0.40) * amp),
        float(cam_pos[1] + math.cos(t * 1.63 + 1.10) * (amp * 0.88)),
        float(cam_pos[2] + math.sin(t * 0.91 + 2.00) * (amp * 0.35)),
    )
    cam_tgt = (float(cam_tgt[0]), float(cam_tgt[1]), float(cam_tgt[2]))

    # Live dolly focus tracking around shot midpoint so subjects stay crisp during push-ins
    d_mid = 0.5 * (
        _dist3(shot.cam_pos_start, shot.cam_tgt_start)
        + _dist3(shot.cam_pos_end, shot.cam_tgt_end)
    )
    d_now = _dist3(cam_pos, cam_tgt)
    focus_dist = float(max(0.8, shot.focus_dist + (d_now - d_mid)))

    # Crisp Moon Animator FOV punch synced to Swap Zap (B007 p=0.42) & Gomita Slam (B008 p=0.14)
    fov = float(shot.fov)
    if shot.block_id == "B007" and shot.kind == "scene":
        b0, b1 = BLOCK_TIMINGS["B007"]
        t_evt = b0 + (b1 - b0) * 0.42
        fov -= 2.6 * math.exp(-((t - t_evt) / 0.14) ** 2)
    elif shot.block_id == "B008" and shot.kind == "scene":
        b0, b1 = BLOCK_TIMINGS["B008"]
        t_evt = b0 + (b1 - b0) * 0.14
        fov -= 2.4 * math.exp(-((t - t_evt) / 0.15) ** 2)

    dof_str = float(shot.dof_str)
    cam_roll = float(shot.cam_roll)
    return shot, cam_pos, cam_tgt, fov, focus_dist, dof_str, cam_roll


# ===========================================================================
# 2. NATURAL SPANISH PHRASE SUBTITLES & 3x KARAOKE STRIP RENDERER
# ===========================================================================
# Function words that MUST NEVER appear alone as a 1-word subtitle chunk
SPANISH_NO_ORPHAN = frozenset(
    {
        # Prepositions
        "a", "ante", "bajo", "con", "contra", "de", "del", "desde", "en", "entre",
        "hacia", "hasta", "para", "por", "según", "sin", "sobre", "tras",
        # Articles & contracted articles
        "el", "la", "los", "las", "un", "una", "unos", "unas", "al", "lo",
        # Pronouns, clitics, possessives, demonstratives
        "me", "te", "se", "le", "les", "nos", "os", "yo", "tú", "él", "ella",
        "mi", "mis", "tu", "tus", "su", "sus", "este", "esta", "esto", "ese", "esa",
        # Conjunctions, relatives, short particles
        "y", "e", "o", "u", "ni", "que", "qué", "si", "sí", "no", "pero", "mas", "es", "ya",
    }
)

# Words that should also avoid dangling at the END of a chunk before a noun/verb
_CLITIC_END = frozenset(
    {"me", "te", "se", "le", "les", "lo", "los", "la", "las", "nos", "mi", "mis", "tu", "tus", "su", "sus"}
)
_DANGLING_END = frozenset(
    {
        "a", "al", "con", "de", "del", "el", "en", "la", "las", "le", "les", "lo", "los",
        "me", "mi", "mis", "ni", "no", "nos", "para", "pero", "por", "que", "qué", "se",
        "si", "su", "sus", "te", "tu", "tus", "un", "una", "unos", "unas", "y", "e", "o",
        "esta", "este", "es",
    }
)

_PUNCT_STRIP_RE = re.compile(r"^[\s¡¿\"'«»(\[]+|[\s!?,.;:…\"'«»)\]]+$")
_HARD_END_PUNCT = (".", "!", "?", "…", ":")
_SOFT_END_PUNCT = (",",)


def _norm_word(text: str) -> str:
    return _PUNCT_STRIP_RE.sub("", text).lower()


def _attach_line_tokens(align: dict) -> List[Dict]:
    """
    Enrich `align["words"]` with natural casing & punctuation metadata from `align["lines"]`
    (gracefully falling back to raw `w["word"]` if a block has no line text or mismatched count).
    """
    lines_by_id = {str(ln["id"]): str(ln.get("text", "")) for ln in align.get("lines", [])}
    words_by_line: Dict[str, List[Dict]] = {}
    line_order: List[str] = []
    for w in align.get("words", []):
        lid = str(w.get("line_id", "B001"))
        if lid not in words_by_line:
            words_by_line[lid] = []
            line_order.append(lid)
        words_by_line[lid].append(w)

    enriched: List[Dict] = []
    for lid in line_order:
        ws = words_by_line[lid]
        raw_text = lines_by_id.get(lid, "").strip()
        toks = [t for t in re.split(r"\s+", raw_text) if re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]", t)]
        has_exact = len(toks) == len(ws)
        for i, w in enumerate(ws):
            src_tok = toks[i] if has_exact else str(w.get("word", w.get("display", ""))).strip()
            lead_mark = ""
            if src_tok.startswith("¡¿") or src_tok.startswith("¿¡"):
                lead_mark = src_tok[:2]
            elif src_tok.startswith(("¡", "¿")):
                lead_mark = src_tok[0]

            trail_punct = ""
            m_tr = re.search(r"([!?,.;:…]+)$", src_tok)
            if m_tr:
                trail_punct = m_tr.group(1)

            core = _PUNCT_STRIP_RE.sub("", src_tok) or str(w.get("word", w.get("display", ""))).strip()
            enriched.append(
                {
                    "line_id": lid,
                    "core": core,
                    "norm": core.lower(),
                    "lead_mark": lead_mark,
                    "trail_punct": trail_punct,
                    "hard_after": any(ch in _HARD_END_PUNCT for ch in trail_punct),
                    "soft_after": any(ch in _SOFT_END_PUNCT for ch in trail_punct),
                    "start": float(w["start"]),
                    "end": float(w["end"]),
                    "highlight": bool(w.get("highlight", False)),
                }
            )
    return enriched


# Tight Spanish bigrams that read much better when kept inside the same phrase chunk
_KEEP_TOGETHER_NEXT = {
    "rango": frozenset({"f", "s", "a", "b", "c", "d", "e"}),
    "intercambio": frozenset({"de"}),
    "cristal": frozenset({"rojo", "solar"}),
    "truco": frozenset({"roto"}),
    "armadura": frozenset({"de"}),
    "muro": frozenset({"de"}),
    "ciento": frozenset({"cincuenta", "ochenta"}),
    "ocho": frozenset({"kilos"}),
    "cinco": frozenset({"días", "gramos"}),
    "quinientos": frozenset({"gramos"}),
    "cincuenta": frozenset({"gramos"}),
    "ochenta": frozenset({"gramos"}),
}


def _segment_clause_dp(clause: List[Dict], max_chars: int = 24) -> List[List[Dict]]:
    """
    Minimum-penalty DP segmentation of a Spanish clause into natural 2-4 word phrases
    (target <= 24 chars, avoiding orphan 1-word function words and dangling trailing prepositions).
    """
    n = len(clause)
    if n <= 1:
        return [clause] if n == 1 else []

    INF = 1e9
    dp = [INF] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] >= INF * 0.5:
            continue
        # Strictly 1..4 words per phrase (2-4 strongly preferred)
        for k in range(1, min(4, n - i) + 1):
            j = i + k
            seg = clause[i:j]
            char_len = sum(len(x["core"]) for x in seg) + (k - 1)
            # Hard length cap (allow > 29 only for single giant word)
            if k > 1 and char_len > 29:
                continue

            cost = 0.0
            if k == 1:
                if seg[0]["norm"] in SPANISH_NO_ORPHAN:
                    cost += 5000.0
                else:
                    # Prefer grouping single content words into 2-4 word phrases unless very long
                    cost += 58.0 if len(seg[0]["core"]) < 12 else 18.0
            elif k in (2, 3):
                cost += 0.0
            else:  # k == 4
                cost += 1.5

            # Character budget shaping (ideal 10..24 chars)
            if char_len > max_chars:
                cost += 18.0 * (char_len - max_chars)
            elif char_len < 8 and k > 1:
                cost += (8 - char_len) * 2.5

            # Avoid dangling preposition/article/clitic at the end of a non-final chunk
            if j < n:
                if seg[-1]["norm"] in _CLITIC_END:
                    cost += 64.0
                elif seg[-1]["norm"] in _DANGLING_END:
                    cost += 44.0

            # Avoid splitting tight Spanish noun-adjective / number-unit / proper-name pairs
            if j < n:
                nxt_norm = clause[j]["norm"]
                last_norm = seg[-1]["norm"]
                if nxt_norm in _KEEP_TOGETHER_NEXT.get(last_norm, ()):
                    cost += 44.0
                # Avoid starting a chunk with a bare single-letter rank ("F", "S")
                if len(clause[j]["core"]) == 1 and clause[j]["core"].isalpha() and nxt_norm not in ("y", "a", "o", "e"):
                    cost += 50.0

            # Reward breaking cleanly at comma or audible micro-pause (0.08..0.18s)
            if j < n:
                if seg[-1]["soft_after"]:
                    cost -= 24.0
                gap = clause[j]["start"] - seg[-1]["end"]
                if gap > 0.075:
                    cost -= min(22.0, gap * 140.0)

            # Slight preference for fewer total chunks when equally clean
            cost += 10.0

            cand = dp[i] + cost
            if cand < dp[j]:
                dp[j] = cand
                prev[j] = i

    groups: List[List[Dict]] = []
    cur = n
    while cur > 0:
        p = prev[cur]
        if p < 0:
            p = max(0, cur - 1)
        groups.append(clause[p:cur])
        cur = p
    groups.reverse()
    return groups


def _format_chunk_word_texts(group: List[Dict]) -> List[Dict]:
    """Format readable Spanish display text for each word inside a finalized SubtitleChunk."""
    out: List[Dict] = []
    m = len(group)
    for idx, tok in enumerate(group):
        txt = tok["core"]
        # Preserve Spanish opening mark (¡ / ¿) cleanly at phrase/word start
        if tok["lead_mark"]:
            txt = tok["lead_mark"] + txt
        # Preserve expressive closing marks (!, ?, …) and internal commas (omit trailing . : , at end)
        tp = tok["trail_punct"]
        if tp:
            if idx < m - 1:
                keep = "".join(ch for ch in tp if ch in (",", "!", "?", "…", ":"))
                txt += keep
            else:
                keep = "".join(ch for ch in tp if ch in ("!", "?", "…"))
                txt += keep
        # Close standalone punchy exclamation like "¡pum," -> "¡pum!"
        if m == 1 and txt.startswith("¡") and not txt.endswith("!"):
            txt += "!"
        out.append(
            {
                "text": txt,
                "start": tok["start"],
                "end": tok["end"],
                "highlight": tok["highlight"],
            }
        )
    return out


def build_subtitle_chunks_v6(align: dict) -> List[SubtitleChunk]:
    """
    Group `align["words"]` into natural 2-4 word Spanish reading phrases (~<=24 chars),
    breaking at block boundaries, pauses > 0.18s, and punctuation, while strictly guaranteeing
    ZERO orphan 1-word Spanish prepositions/articles/pronouns/conjunctions.
    """
    enriched = _attach_line_tokens(align)
    if not enriched:
        return []

    # Group tokens by block first
    blocks: List[Tuple[str, List[Dict]]] = []
    for tok in enriched:
        if not blocks or blocks[-1][0] != tok["line_id"]:
            blocks.append((tok["line_id"], [tok]))
        else:
            blocks[-1][1].append(tok)

    chunks: List[SubtitleChunk] = []
    chunk_id = 0

    for bid, btoks in blocks:
        # Step 1: Split block into clauses at pauses > 0.18s or strong punctuation
        clauses: List[List[Dict]] = []
        cur_clause: List[Dict] = []
        for idx, tok in enumerate(btoks):
            if cur_clause:
                gap = tok["start"] - cur_clause[-1]["end"]
                if gap > 0.18 or cur_clause[-1]["hard_after"]:
                    clauses.append(cur_clause)
                    cur_clause = []
            cur_clause.append(tok)
        if cur_clause:
            clauses.append(cur_clause)

        # Step 2: Segment each clause via minimum-penalty DP
        raw_groups: List[List[Dict]] = []
        for cl in clauses:
            raw_groups.extend(_segment_clause_dp(cl, max_chars=24))

        # Step 3: Post-pass anti-orphan guard (merges any 1-word function-word group within the block!)
        merged: List[List[Dict]] = []
        i = 0
        while i < len(raw_groups):
            g = raw_groups[i]
            if len(g) == 1 and g[0]["norm"] in SPANISH_NO_ORPHAN:
                # Prefer merging forward (prepositions/articles belong to the following noun)
                if i + 1 < len(raw_groups):
                    raw_groups[i + 1] = g + raw_groups[i + 1]
                    i += 1
                    continue
                elif merged:
                    merged[-1] = merged[-1] + g
                    i += 1
                    continue
            merged.append(g)
            i += 1

        # Step 4: Finalize SubtitleChunk dataclasses
        for grp in merged:
            words_fmt = _format_chunk_word_texts(grp)
            chunks.append(
                SubtitleChunk(
                    chunk_id=chunk_id,
                    block_id=bid,
                    start=float(words_fmt[0]["start"]),
                    end=float(words_fmt[-1]["end"]),
                    words=words_fmt,
                )
            )
            chunk_id += 1

    return chunks


def query_subtitle_chunk_v6(chunks: List[SubtitleChunk], t: float) -> Optional[SubtitleChunk]:
    """
    Return the active `SubtitleChunk` at timestamp `t`, or `None` during silent pauses.
    Uses binary search with clean non-overlapping tail hold (up to +0.08s or next chunk start).
    """
    if not chunks:
        return None
    n = len(chunks)
    lo, hi = 0, n - 1
    cand_idx = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if chunks[mid].start <= t + 0.02:
            cand_idx = mid
            lo = mid + 1
        else:
            hi = mid - 1

    for idx in (cand_idx, cand_idx - 1, cand_idx + 1):
        if 0 <= idx < n:
            ch = chunks[idx]
            eff_start = ch.start - 0.02
            eff_end = ch.end + 0.08
            if idx + 1 < n:
                eff_end = min(eff_end, chunks[idx + 1].start - 0.005)
            if eff_start <= t <= eff_end:
                return ch
    return None


def active_word_index(chunk: SubtitleChunk, t: float) -> int:
    """
    Deterministic cache-key helper returning the 0-based active word index inside `chunk` at time `t`
    (or `-1` if outside the chunk's active span). Between words inside the same chunk, holds the
    just-spoken word until the next word starts so the amber highlight never flickers off.
    """
    words = chunk.words
    if not words:
        return -1
    if t < words[0]["start"] - 0.05 or t > words[-1]["end"] + 0.12:
        return -1

    active = 0
    for i, w in enumerate(words):
        if t >= float(w["start"]):
            active = i
        else:
            break
    return active


def _word_pop_scale(dt_w: float, is_highlight: bool) -> float:
    """
    Subtle 80ms pop curve for the active karaoke word:
    starts visibly emphasized (~1.06x) even on frame 0 (ideal when cached by `(chunk_id, active_idx)`),
    peaks crisply around ~40ms (~1.095x), and settles smoothly to 1.055x after 80ms.
    """
    base = 1.068 if is_highlight else 1.055
    if dt_w <= 0.0:
        return base + 0.012
    if dt_w < 0.080:
        u = dt_w / 0.080
        bump = math.sin(u * math.pi) * (0.036 if is_highlight else 0.030)
        return base + bump
    return base


def render_subtitle_chunk_rgba(
    chunk: SubtitleChunk,
    t: float,
    active_idx: Optional[int] = None,
) -> Tuple[np.ndarray, int, int]:
    """
    Render a 3x-supersampled crisp RGBA multi-word karaoke subtitle strip (`segoeuib.ttf`,
    ~40px logical glyph height, dark outline + soft drop shadow, ZERO heavy box!).
      - Inactive words: warm white (246, 248, 252)
      - Active word: warm amber-gold (255, 214, 92) or bright gold-coral (255, 196, 78) if highlight=True
      - Pixel-locked slot centers & constant strip dimensions across words of the same chunk!
    Returns `(rgba_uint8, width_px, height_px)` mapped 1:1 to logical 1920x1080 pixels.
    """
    words = chunk.words
    if not words:
        return np.zeros((4, 4, 4), dtype=np.uint8), 4, 4

    act_i = active_word_index(chunk, t) if active_idx is None else int(active_idx)
    S = SUPERSAMPLE
    base_px = 42.0  # ~40px logical glyph height in Segoe UI Bold
    f_base = _f3(FONT_BOLD, base_px)

    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    ascent_s, descent_s = f_base.getmetrics()
    ascent = ascent_s / S
    descent = descent_s / S

    # Measure fixed per-word slot advances so the phrase NEVER jitters horizontally as words highlight!
    space_adv = max(13.5, probe.textlength(" ", font=f_base) / S + 2.5)
    base_widths: List[float] = []
    slot_widths: List[float] = []
    for w in words:
        bw = probe.textlength(str(w["text"]), font=f_base) / S
        base_widths.append(bw)
        # Reserve tiny 6% room so popping word keeps clean stroke separation from neighbors
        slot_widths.append(bw * 1.04 + 2.0)

    total_text_w = sum(slot_widths) + space_adv * max(0, len(words) - 1)
    pad_x = 24.0
    pad_top = 18.0
    pad_bot = 20.0
    tot_w = _round4(total_text_w + pad_x * 2.0)
    tot_h = _round4(ascent + descent + pad_top + pad_bot)

    # Center the text run horizontally inside tot_w, fixed typographic baseline Y
    x_cursor = (tot_w - total_text_w) * 0.5
    baseline_y = pad_top + ascent + 1.0

    # Precompute word center X positions
    word_specs = []
    for i, w in enumerate(words):
        sw = slot_widths[i]
        cx = x_cursor + sw * 0.5
        x_cursor += sw + space_adv
        is_act = (i == act_i)
        is_hl = bool(w.get("highlight", False))
        if is_act:
            dt_w = max(0.0, t - float(w["start"]))
            pop = _word_pop_scale(dt_w, is_hl)
            font_i = _f3(FONT_BOLD, base_px * pop)
            fill_i = SUB_HIGHLIGHT if is_hl else SUB_AMBER
            lift_y = (pop - 1.0) * 18.0  # subtle 1.0-1.8px baseline pop lift
        else:
            font_i = f_base
            fill_i = TXT_WHITE
            lift_y = 0.0
        word_specs.append((str(w["text"]), cx, baseline_y - lift_y, font_i, fill_i, is_act))

    # Pass 1: Soft dark drop shadow layer (no heavy rectangle box!)
    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sh = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sh_sw = max(4, int(round(4.6 * S)))
    for txt, cx, by, fnt, _, _ in word_specs:
        sd.text(
            (cx * S, (by + 3.6) * S),
            txt,
            font=fnt,
            fill=(0, 0, 0, 182),
            anchor="ms",
            stroke_width=sh_sw,
            stroke_fill=(0, 0, 0, 182),
        )
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=4.8 * S)))

    # Pass 2: Crisp dark outline + warm-white / amber-gold foreground glyph layer
    d = ImageDraw.Draw(im)
    fg_sw = max(3, int(round(3.8 * S)))
    for txt, cx, by, fnt, fill_col, _ in word_specs:
        d.text(
            (cx * S, by * S),
            txt,
            font=fnt,
            fill=fill_col,
            anchor="ms",
            stroke_width=fg_sw,
            stroke_fill=SUB_STROKE,
        )

    small = im.resize((tot_w, tot_h), Image.Resampling.LANCZOS)
    return np.array(small, dtype=np.uint8), tot_w, tot_h


# ===========================================================================
# 3. SLEEK UNSLOP MACRO CALLOUT PILL (3x SUPERSAMPLED, ZERO TOFU GLYPHS!)
# ===========================================================================
def _draw_vector_swap_arrows(
    d: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float, color: Tuple[int, int, int, int], stroke: int
) -> None:
    """Draw a crisp geometric double swap arrow (`⇄`) at 3x supersampling (avoids font tofu boxes)."""
    x0 = cx - w * 0.44
    x1 = cx + w * 0.44
    y_top = cy - h * 0.22
    y_bot = cy + h * 0.22
    ah = h * 0.22
    # Top arrow pointing right (->)
    d.line([(x0, y_top), (x1, y_top)], fill=color, width=stroke)
    d.line([(x1 - ah, y_top - ah), (x1, y_top), (x1 - ah, y_top + ah)], fill=color, width=stroke, joint="curve")
    # Bottom arrow pointing left (<-)
    d.line([(x1, y_bot), (x0, y_bot)], fill=color, width=stroke)
    d.line([(x0 + ah, y_bot - ah), (x0, y_bot), (x0 + ah, y_bot + ah)], fill=color, width=stroke, joint="curve")


def make_macro_callout_pill(text: str) -> Tuple[np.ndarray, int, int]:
    """
    Sleek `unslop` dark-graphite 1:1 callout pill for Macro Insert Shots:
      - Matte graphite fill `rgba(15, 17, 23, 220)` + 1px white hairline + soft ambient shadow
      - Subtle emerald (Gomita/150 g) or warm amber (Rank F/Crystal/Swap) status dot
      - Crisp vector swap arrows when `⇄` appears (never renders missing-glyph tofu boxes!)
    Returns `(rgba_uint8, width_px, height_px)`.
    """
    label = text.strip() or "150 g"
    S = SUPERSAMPLE
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))

    f_main = _f3(FONT_BOLD, 18.0)
    f_metric = _f3(FONT_MONO, 17.5)
    f_sep = _f3(FONT_BOLD, 17.0)

    low = label.lower()
    is_emerald = ("gomita" in low or "muro" in low) and ("⇄" not in label)
    dot_col = DOT_EMERALD if is_emerald else DOT_AMBER
    metric_col = METRIC_EMERALD if is_emerald else METRIC_AMBER

    # Build clean renderable runs: ("text", str, font, color) or ("swap", width_logical)
    runs: List[Tuple] = []
    if "·" in label:
        left_p, right_p = [p.strip() for p in label.split("·", 1)]
        runs.append(("text", left_p, f_main, TXT_WHITE))
        runs.append(("text", "  ·  ", f_sep, (136, 144, 162, 220)))
        runs.append(("text", right_p, f_metric, metric_col))
    elif "⇄" in label:
        left_p, right_p = [p.strip() for p in label.split("⇄", 1)]
        runs.append(("text", left_p, f_metric, METRIC_AMBER))
        runs.append(("gap", 9.0))
        runs.append(("swap", 20.0))
        runs.append(("gap", 9.0))
        runs.append(("text", right_p, f_metric, METRIC_EMERALD))
    else:
        runs.append(("text", label, f_main, TXT_WHITE))

    content_w = 0.0
    measured_runs = []
    for r in runs:
        if r[0] == "text":
            _, s_txt, fnt, col = r
            w_log = probe.textlength(s_txt, font=fnt) / S
            measured_runs.append(("text", s_txt, fnt, col, w_log))
            content_w += w_log
        elif r[0] == "swap":
            w_log = float(r[1])
            measured_runs.append(("swap", w_log))
            content_w += w_log
        else:
            w_log = float(r[1])
            measured_runs.append(("gap", w_log))
            content_w += w_log

    pad_l = 18.0
    pad_r = 20.0
    dot_d = 9.0
    dot_gap = 11.0
    card_h = 44
    card_w = _round4(pad_l + dot_d + dot_gap + content_w + pad_r)
    sp = 18
    tot_w = card_w + sp * 2
    tot_h = card_h + sp * 2
    rad = card_h // 2

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))

    # Soft neutral drop shadow
    sh = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(
        (sp * S, (sp + 4) * S, (sp + card_w) * S, (sp + card_h + 4) * S),
        radius=rad * S,
        fill=(0, 0, 0, 96),
    )
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=9 * S)))

    # Matte dark-graphite pill + crisp 1px white hairline
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (sp * S, sp * S, (sp + card_w) * S, (sp + card_h) * S),
        radius=rad * S,
        fill=BG_CARD,
        outline=HAIRLINE,
        width=max(2, int(round(1.1 * S))),
    )

    cy = (sp + card_h * 0.5) * S
    x = sp + pad_l

    # Status indicator dot (clean matte circle + subtle highlight core)
    r_dot = (dot_d * 0.5) * S
    dcx = (x + dot_d * 0.5) * S
    d.ellipse((dcx - r_dot, cy - r_dot, dcx + r_dot, cy + r_dot), fill=dot_col)
    x += dot_d + dot_gap

    # Draw measured typography / vector swap icon centered on vertical midline
    for r in measured_runs:
        if r[0] == "text":
            _, s_txt, fnt, col, w_log = r
            y_off = 1.6 * S if fnt is f_metric else -0.5 * S
            d.text((x * S, cy + y_off), s_txt, font=fnt, fill=col, anchor="lm")
            x += w_log
        elif r[0] == "swap":
            w_log = r[1]
            _draw_vector_swap_arrows(
                d,
                cx=(x + w_log * 0.5) * S,
                cy=cy,
                w=w_log * S,
                h=14.0 * S,
                color=(216, 222, 236, 240),
                stroke=max(2, int(round(1.7 * S))),
            )
            x += w_log
        else:
            x += r[1]

    small = im.resize((tot_w, tot_h), Image.Resampling.LANCZOS)
    return np.array(small, dtype=np.uint8), tot_w, tot_h


# ===========================================================================
# 4. V8 BAAM (@BAAMCITO) 1-WORD STICKER SUBTITLES (4x ARIAL BLACK + 3D BLOCK!)
# ===========================================================================
_BAAM_STRIP_RE = re.compile(r"[^\w]", flags=re.UNICODE)

# Key storytime punch words highlighted in Baam red (#FF3B3B) alongside align highlight=True (~25% total)
BAAM_RED_PUNCH_WORDS = frozenset(
    {
        "quince", "gigante", "f", "gomita", "ocho", "kilos", "basura",
        "quinientos", "lloro", "ciento", "cincuenta", "pum", "trampolín",
        "cristal", "rojo", "ochenta", "intercambio", "verde", "campeones",
        "parche", "nerfearon", "cinco", "clip", "roto", "suscríbete",
        # Extra high-energy Baam story beats so punch-red ratio lands ~24-26%
        "dante", "espada", "armadura", "bolsillo", "gelatina", "fuerte", "metros",
    }
)


# Unstressed short connectors that should never flash alone on screen (grouped forward with next content word)
BAAM_PROCLITIC_CONNECTORS = frozenset(
    {
        "en", "de", "del", "a", "al", "con", "sin", "por", "para",
        "la", "el", "los", "las", "lo", "un", "una", "unos", "unas",
        "y", "e", "o", "u", "que", "me", "te", "se", "le", "les", "nos",
        "mi", "tu", "su", "mis", "tus", "sus", "no", "ni", "si", "es",
    }
)
BAAM_CHAIN_DEMONSTRATIVES = frozenset({"este", "esta", "estos", "estas", "ese", "esa", "todo", "toda"})


def normalize_baam_word(raw_word: str) -> str:
    """
    Normalize a single subtitle token to exact Baam (`@Baamcito`) format:
    100% lowercase, ALL punctuation stripped (`¡!¿?.,;:…\"«»()—-`), preserving ONLY
    letters, digits & Spanish accents (`ahí`, `más`, `día`, `enojó`, `trampolín`, `suscríbete`).
    """
    if not raw_word:
        return ""
    cleaned = _BAAM_STRIP_RE.sub("", str(raw_word).strip().lower()).replace("_", "")
    return cleaned


def normalize_baam_phrase(raw_text: str) -> str:
    """Normalize a 1–3 word Baam/Gelo micro-phrase, preserving spaces and accents."""
    if not raw_text:
        return ""
    parts = [normalize_baam_word(tok) for tok in str(raw_text).strip().split()]
    return " ".join(p for p in parts if p)


def build_baam_words_v8(
    align: dict,
    group_connectors: bool = True,
    max_group_words: int = 3,
    max_group_chars: int = 16,
) -> List[Dict]:
    """
    Convert `align["words"]` into clean Baam/Gelo V8.5 subtitle events:
      `{"idx": int, "block_id": str, "word": str, "start": float, "end": float, "is_red": bool, "is_gold": bool}`
    When `group_connectors=True` (default V8.5), unstressed proclitic connectors (`en`, `de`, `la`, `y`,
    `que`, `no`, etc.) are automatically merged forward into crisp 2–3 word semantic micro-phrases
    (e.g. `"en este mundo"`, `"de no reírse"`) so frame `0:00` NEVER opens on `"en"` alone.
    Pass `group_connectors=False` to preserve legacy strict 1-word behavior.
    """
    raw_words = align.get("words", []) if isinstance(align, dict) else []
    tokens: List[Dict] = []

    for w in raw_words:
        norm = normalize_baam_word(str(w.get("word", w.get("display", ""))))
        if not norm:
            continue
        start_s = float(w["start"])
        end_s = max(start_s + 0.02, float(w["end"]))
        is_gold = bool(w.get("gold", False) or w.get("is_gold", False))
        is_red = (not is_gold) and (bool(w.get("highlight", False) or w.get("is_red", False)) or (norm in BAAM_RED_PUNCH_WORDS))
        tokens.append(
            {
                "block_id": str(w.get("line_id", "B001")),
                "word": norm,
                "start": start_s,
                "end": end_s,
                "is_red": is_red,
                "is_gold": is_gold,
            }
        )

    bwords: List[Dict] = []
    if not group_connectors:
        for tok in tokens:
            bwords.append({"idx": len(bwords), **tok})
    else:
        i = 0
        n = len(tokens)
        while i < n:
            cur = tokens[i]
            grp = [cur]
            cur_text = cur["word"]
            # Merge forward while trailing word is a connector (or short demonstrative after a connector)
            while (
                i + len(grp) < n
                and len(grp) < max_group_words
            ):
                last_tok = grp[-1]
                nxt = tokens[i + len(grp)]
                if nxt["block_id"] != last_tok["block_id"]:
                    break
                if (nxt["start"] - last_tok["end"]) >= 0.22:
                    break
                should_chain = (last_tok["word"] in BAAM_PROCLITIC_CONNECTORS) or (
                    len(grp) >= 2
                    and grp[0]["word"] in BAAM_PROCLITIC_CONNECTORS
                    and last_tok["word"] in BAAM_CHAIN_DEMONSTRATIVES
                )
                if not should_chain:
                    break
                cand_text = cur_text + " " + nxt["word"]
                if len(cand_text) > max_group_chars:
                    break
                grp.append(nxt)
                cur_text = cand_text
            bwords.append(
                {
                    "idx": len(bwords),
                    "block_id": grp[0]["block_id"],
                    "word": cur_text,
                    "start": grp[0]["start"],
                    "end": grp[-1]["end"],
                    "is_red": any(t["is_red"] for t in grp) and not any(t["is_gold"] for t in grp),
                    "is_gold": any(t["is_gold"] for t in grp),
                }
            )
            i += len(grp)

    # Bridge tiny inter-word gaps (< 0.095s) within the same block; never overlap next phrase
    for i in range(len(bwords) - 1):
        cur = bwords[i]
        nxt = bwords[i + 1]
        if cur["end"] > nxt["start"]:
            cur["end"] = nxt["start"]
        elif cur["block_id"] == nxt["block_id"]:
            gap = nxt["start"] - cur["end"]
            if 0.0 < gap < 0.095:
                cur["end"] = nxt["start"]

    return bwords


def query_baam_word_v8(bwords: List[Dict], t: float) -> Tuple[Optional[Dict], float]:
    """
    O(log N) binary search returning `(word_dict_or_None, dt_since_word_start)` at time `t`.
    Clears cleanly to `(None, 0.0)` during real pauses (`>= 0.10s`) or outside vocal range.
    """
    if not bwords:
        return None, 0.0
    n = len(bwords)
    if t < bwords[0]["start"] or t > bwords[-1]["end"]:
        return None, 0.0

    # Find rightmost word with start <= t
    lo, hi = 0, n - 1
    best = -1
    while lo <= hi:
        mid = (lo + hi) // 2
        if bwords[mid]["start"] <= t:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1

    if best < 0:
        return None, 0.0

    w = bwords[best]
    # Exact boundary rule: prefer next word at exact start, allow inclusive end on last word or before a pause
    if t < w["end"] or (best == n - 1 and t <= w["end"]) or (best + 1 < n and t <= w["end"] and t < bwords[best + 1]["start"]):
        return w, float(max(0.0, t - w["start"]))
    return None, 0.0


def _render_baam_sticker_rgba(
    text: str,
    font_path: str,
    logical_px: float,
    fill_rgb: Tuple[int, int, int],
    stroke_radius: float = 9.5,
    extrude_x: float = 5.5,
    extrude_y: float = 6.5,
    scale: int = BAAM_SUPERSAMPLE,
    fixed_metrics: bool = True,
    variation: Optional[str] = None,
) -> Tuple[np.ndarray, int, int]:
    """
    High-craft 4x-supersampled Baam comic-sticker text renderer:
      - Smooth 100% circular pitch-black `(0, 0, 0, 255)` outer stroke (exact Euclidean EDT
        with 24-angle multi-ring PIL fallback — ZERO jagged miter spikes!)
      - Continuous solid pitch-black `(0, 0, 0, 255)` bottom-right 3D block extrusion stepped
        diagonally `(0,0) -> (+extrude_x, +extrude_y)` merged seamlessly with the outline
      - Crisp solid foreground fill (no blurry grey shadow, no outer halo fringing on LANCZOS downsample)
    Returns `(rgba_uint8, width_px, height_px)` with exact 4px-aligned logical dimensions.
    """
    txt = text.strip()
    if not txt:
        return np.zeros((4, 4, 4), dtype=np.uint8), 4, 4

    S = int(scale)
    fnt = _load_font(font_path, int(round(logical_px * S)), variation=variation)
    probe = ImageDraw.Draw(Image.new("L", (16, 16), 0))

    # Measure exact glyph advance & visual ink bounds on baseline ("ms")
    l_bb, t_bb, r_bb, b_bb = probe.textbbox((0, 0), txt, font=fnt, anchor="ms")
    ink_w_log = max(1.0, (r_bb - l_bb) / S)
    adv_w_log = max(ink_w_log, probe.textlength(txt, font=fnt) / S)

    ascent_s, descent_s = fnt.getmetrics()
    top_ext_log = max(ascent_s / S, -t_bb / S) if fixed_metrics else max(1.0, -t_bb / S)
    bot_ext_log = max(descent_s / S, b_bb / S) if fixed_metrics else max(1.0, b_bb / S)

    # Generous symmetric horizontal padding so white/red letters stay dead-centered on anchor="center"
    pad_lr = math.ceil(stroke_radius + max(abs(extrude_x), 0.0) + 7.0)
    pad_top = math.ceil(stroke_radius + 7.0)
    pad_bot = math.ceil(stroke_radius + max(abs(extrude_y), 0.0) + 7.0)

    tot_w = _round4(adv_w_log + pad_lr * 2.0)
    tot_h = _round4(top_ext_log + bot_ext_log + pad_top + pad_bot)
    W4, H4 = tot_w * S, tot_h * S

    # Place glyph horizontally centered on its visual ink center, baseline locked vertically
    ink_mid_offset = 0.5 * (l_bb + r_bb)
    gx = (W4 * 0.5) - ink_mid_offset
    gy = (pad_top + top_ext_log) * S

    # 1. Crisp antialiased foreground glyph alpha mask at 4x scale
    glyph_im = Image.new("L", (W4, H4), 0)
    gd = ImageDraw.Draw(glyph_im)
    gd.text((gx, gy), txt, font=fnt, fill=255, anchor="ms")
    g_arr = np.asarray(glyph_im, dtype=np.float32) * (1.0 / 255.0)

    # 2. Smooth 100% circular rounded pitch-black outer stroke
    r4 = float(stroke_radius * S)
    if _edt is not None:
        dist = _edt(g_arr < 0.5)
        # Smooth subpixel anti-aliased circular outer edge (zero miter spikes, zero pinholes!)
        outline = np.clip((r4 + 0.65 - dist) / 1.3, 0.0, 1.0).astype(np.float32)
    else:
        # Pure-PIL 24-angle multi-ring circular fallback if scipy is unavailable
        st_im = Image.new("L", (W4, H4), 0)
        sd = ImageDraw.Draw(st_im)
        for frac in (0.35, 0.70, 1.0):
            rr = r4 * frac
            for k in range(24):
                ang = (2.0 * math.pi * k) / 24.0
                sd.text((gx + math.cos(ang) * rr, gy + math.sin(ang) * rr), txt, font=fnt, fill=255, anchor="ms")
        outline = np.asarray(st_im, dtype=np.float32) * (1.0 / 255.0)

    # 3. Continuous solid pitch-black 3D bottom-right block extrusion stepped (0,0) -> (+ext_x, +ext_y)
    sticker = outline.copy()
    ex4 = float(extrude_x * S)
    ey4 = float(extrude_y * S)
    steps = max(1, int(math.ceil(math.hypot(ex4, ey4) / 2.0)))
    for k in range(1, steps + 1):
        u = k / float(steps)
        dx = int(round(ex4 * u))
        dy = int(round(ey4 * u))
        if dx == 0 and dy == 0:
            continue
        x_src_s = max(0, -dx)
        x_src_e = min(W4, W4 - dx)
        y_src_s = max(0, -dy)
        y_src_e = min(H4, H4 - dy)
        x_dst_s = max(0, dx)
        x_dst_e = min(W4, W4 + dx)
        y_dst_s = max(0, dy)
        y_dst_e = min(H4, H4 + dy)
        if x_dst_e > x_dst_s and y_dst_e > y_dst_s:
            np.maximum(
                sticker[y_dst_s:y_dst_e, x_dst_s:x_dst_e],
                outline[y_src_s:y_src_e, x_src_s:x_src_e],
                out=sticker[y_dst_s:y_dst_e, x_dst_s:x_dst_e],
            )

    # 4. Composite crisp foreground fill over pitch-black sticker base (zero dark/grey edge fringing!)
    alpha = np.maximum(sticker, g_arr)
    rgba4 = np.zeros((H4, W4, 4), dtype=np.uint8)
    rgba4[..., 0] = np.clip(g_arr * float(fill_rgb[0]) + 0.5, 0.0, 255.0).astype(np.uint8)
    rgba4[..., 1] = np.clip(g_arr * float(fill_rgb[1]) + 0.5, 0.0, 255.0).astype(np.uint8)
    rgba4[..., 2] = np.clip(g_arr * float(fill_rgb[2]) + 0.5, 0.0, 255.0).astype(np.uint8)
    rgba4[..., 3] = np.clip(alpha * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)

    small = Image.fromarray(rgba4, mode="RGBA").resize((tot_w, tot_h), Image.Resampling.LANCZOS)
    return np.array(small, dtype=np.uint8), tot_w, tot_h


def render_baam_subtitle_rgba(
    word_str: str,
    is_red: bool = False,
    is_gold: bool = False,
    max_width_px: int = 920,
) -> Tuple[np.ndarray, int, int]:
    """
    Render a pixel-accurate Baam/Gelo V8.5 comic-sticker subtitle (1–3 grouped words):
      - `4x` supersampled `Arial Black` (`ariblk.ttf`, `68px` logical height auto-fit <= `max_width_px`), LANCZOS downsampled 1:1
      - 100% lowercase, zero punctuation, Spanish accents & spaces preserved (`en este mundo`, `de no reírse`)
      - Smooth circular pitch-black `(0, 0, 0, 255)` outer stroke (`9.5px` logical radius)
      - Continuous solid pitch-black bottom-right 3D block extrusion (`+5.5px, +6.5px`)
      - Pure white `(255, 255, 255)`, punch red `(255, 59, 59)` (`#FF3B3B`), or 3C emotional gold `(255, 209, 102)` (`#FFD166`)
      - Rock-solid fixed height & baseline so consecutive captions never jitter and never clip `1080×1920`!
    Returns `(rgba_uint8, width_px, height_px)`.
    """
    txt = normalize_baam_phrase(word_str)
    if not txt:
        return np.zeros((4, 4, 4), dtype=np.uint8), 4, 4
    fill_rgb = BAAM_GOLD if is_gold else (BAAM_RED if is_red else BAAM_WHITE)
    logical_px = 68.0
    arr, tot_w, tot_h = _render_baam_sticker_rgba(
        text=txt,
        font_path=FONT_BAAM,
        logical_px=logical_px,
        fill_rgb=fill_rgb,
        stroke_radius=9.5,
        extrude_x=5.5,
        extrude_y=6.5,
        scale=BAAM_SUPERSAMPLE,
        fixed_metrics=True,
    )
    if max_width_px > 0 and tot_w > max_width_px:
        scale_down = max(46.0 / 68.0, (max_width_px - 8.0) / float(tot_w))
        logical_px = max(46.0, round(68.0 * scale_down, 1))
        arr, tot_w, tot_h = _render_baam_sticker_rgba(
            text=txt,
            font_path=FONT_BAAM,
            logical_px=logical_px,
            fill_rgb=fill_rgb,
            stroke_radius=round(9.5 * scale_down, 2),
            extrude_x=round(5.5 * scale_down, 2),
            extrude_y=round(6.5 * scale_down, 2),
            scale=BAAM_SUPERSAMPLE,
            fixed_metrics=True,
        )
    return arr, tot_w, tot_h


# ===========================================================================
# 5. HIGH-CTR BAAM / ROBLOX STICKER YOUTUBE THUMBNAIL COMPOSER (FACE-SAFE!)
# ===========================================================================
def _apply_cinematic_grade(hero_rgb: Image.Image) -> Image.Image:
    """Apply subtle filmic contrast, warm-key/cool-shadow split tone, vibrance & micro-sharpness."""
    im = hero_rgb.convert("RGB")
    if im.size != (1920, 1080):
        im = im.resize((1920, 1080), Image.Resampling.LANCZOS)

    # Gentle vibrance & crisp silhouette detail
    im = ImageEnhance.Color(im).enhance(1.14)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.8, percent=52, threshold=4))

    arr = np.asarray(im, dtype=np.float32) / 255.0

    # Mild filmic S-curve contrast without crushing Kiro's black suit
    arr = np.clip(arr + 0.055 * np.sin(2.0 * math.pi * (arr - 0.5)), 0.0, 1.0)

    # Subtle warm sunset key lift + cool indigo shadow depth
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    hi_w = np.clip((luma - 0.45) / 0.55, 0.0, 1.0)[..., None]
    lo_w = np.clip((0.40 - luma) / 0.40, 0.0, 1.0)[..., None]
    arr = arr + hi_w * np.array([0.032, 0.014, -0.016], dtype=np.float32)
    arr = arr + lo_w * np.array([-0.012, -0.004, 0.022], dtype=np.float32)

    # Soft cinematic edge vignette (keeps center character faces bright!)
    yy = np.linspace(-1.0, 1.0, 1080, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, 1920, dtype=np.float32)[None, :]
    r2 = (xx * 0.90) ** 2 + (yy * 1.05) ** 2
    vig = 1.0 - 0.26 * np.clip((r2 - 0.44) / 1.15, 0.0, 1.0)
    arr = np.clip(arr * vig[..., None], 0.0, 1.0)

    return Image.fromarray((arr * 255.0 + 0.5).astype(np.uint8), mode="RGB").convert("RGBA")


def _make_roblox_sticker_ribbon(
    text: str,
    bg_rgb: Tuple[int, int, int],
    lip_rgb: Tuple[int, int, int],
    fg_rgb: Tuple[int, int, int] = (255, 255, 255),
    logical_px: float = 28.0,
    pad_x: int = 20,
    pad_y: int = 10,
    stroke_px: float = 5.5,
) -> Image.Image:
    """
    Chunky 3x-supersampled Roblox/Baam comic-sticker ribbon badge with thick pitch-black outline,
    3D tactile bottom bevel lip, inner top highlight sheen, and crisp stroked bold text.
    """
    S = 3
    fnt = _load_font(FONT_BAAM, int(round(logical_px * S)))
    probe = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    l_bb, t_bb, r_bb, b_bb = probe.textbbox((0, 0), text, font=fnt)
    tw = (r_bb - l_bb) / S
    th = (b_bb - t_bb) / S

    card_w = _round4(tw + pad_x * 2)
    card_h = _round4(th + pad_y * 2 + 4)
    lip_h = 6
    ext_x, ext_y = 5, 6
    margin = int(math.ceil(stroke_px + 8))
    tot_w = _round4(card_w + margin * 2 + ext_x)
    tot_h = _round4(card_h + lip_h + margin * 2 + ext_y)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    x0, y0 = margin, margin
    x1, y1 = margin + card_w, margin + card_h
    rad = 14
    st = int(round(stroke_px))

    # Solid pitch-black 3D bottom-right comic block shadow behind sticker ribbon
    for step in range(ext_y, 0, -1):
        sx = int(round(ext_x * (step / float(ext_y))))
        d.rounded_rectangle(
            ((x0 - st + sx) * S, (y0 - st + step) * S, (x1 + st + sx) * S, (y1 + lip_h + st + step) * S),
            radius=(rad + st) * S,
            fill=(0, 0, 0, 255),
        )
    # Chunky pitch-black outer sticker border
    d.rounded_rectangle(
        ((x0 - st) * S, (y0 - st) * S, (x1 + st) * S, (y1 + lip_h + st) * S),
        radius=(rad + st) * S,
        fill=(0, 0, 0, 255),
    )
    # 3D bottom bevel lip
    d.rounded_rectangle(
        (x0 * S, (y0 + lip_h) * S, x1 * S, (y1 + lip_h) * S),
        radius=rad * S,
        fill=(*lip_rgb, 255),
    )
    # Bright Roblox top face
    d.rounded_rectangle(
        (x0 * S, y0 * S, x1 * S, y1 * S),
        radius=rad * S,
        fill=(*bg_rgb, 255),
    )
    # Subtle crisp inner top highlight strip
    d.rounded_rectangle(
        ((x0 + 8) * S, (y0 + 3) * S, (x1 - 8) * S, (y0 + 8) * S),
        radius=3 * S,
        fill=(255, 255, 255, 92),
    )

    # Crisp chunky black-stroked white text inside ribbon
    cx = (x0 + card_w * 0.5) * S
    cy = (y0 + card_h * 0.5 - 1.0) * S
    d.text(
        (cx, cy + 2 * S),
        text,
        font=fnt,
        fill=(0, 0, 0, 255),
        anchor="mm",
        stroke_width=int(round(3.6 * S)),
        stroke_fill=(0, 0, 0, 255),
    )
    d.text(
        (cx, cy),
        text,
        font=fnt,
        fill=(*fg_rgb, 255),
        anchor="mm",
        stroke_width=int(round(3.2 * S)),
        stroke_fill=(0, 0, 0, 255),
    )
    return im.resize((tot_w, tot_h), Image.Resampling.LANCZOS)


def compose_youtube_thumbnail_v6(hero_rgb: Image.Image, out_path: str) -> Image.Image:
    """
    Compose a high-CTR 1920x1080 Baam / Roblox YouTube thumbnail (ZERO corporate dark SaaS pills!):
      - Subtle cinematic contrast, vibrance & split-tone grade (middle face zone 100% untouched!)
      - Top-center chunky Baam-sticker title: `RANGO F` (crisp white) + `vs` (Baam red sticker) +
        `RANGO S` (bright `#FFE600` yellow), all with smooth circular pitch-black sticker outlines
        & solid 3D bottom-right block extrusions, cleanly inside `y = 12..148` (clearing Fedora & Crown!)
      - Bottom-left chunky Baam/Roblox sticker badge: giant tilted `#FFE600` yellow `150g` sticker
        paired with a tactile 3D-beveled Roblox emerald `#00D66C` ribbon `TRUCO RANGO F`
        (100% clear of Kiro's & Dante's faces AND YouTube's bottom-right duration stamp!)
    Saves to `out_path` and returns the final RGB `PIL.Image.Image`.
    """
    base = _apply_cinematic_grade(hero_rgb)
    W, H = 1920, 1080

    # Light subtle top edge contrast wash ONLY (keeps characters & faces 100% bright!)
    scrim = np.zeros((H, W, 4), dtype=np.uint8)
    top_rows = np.linspace(1.0, 0.0, 168, dtype=np.float32) ** 1.85
    scrim[:168, :, 0] = 8
    scrim[:168, :, 1] = 10
    scrim[:168, :, 2] = 16
    scrim[:168, :, 3] = (top_rows * 128.0).astype(np.uint8)[:, None]
    base.alpha_composite(Image.fromarray(scrim, mode="RGBA"))

    # -----------------------------------------------------------------------
    # A. TOP-CENTER CHUNKY BAAM STICKER TITLE: "RANGO F  vs  RANGO S" (y = 12..148!)
    # -----------------------------------------------------------------------
    rf_arr, rf_w, rf_h = _render_baam_sticker_rgba(
        "RANGO F",
        font_path=FONT_BAAM,
        logical_px=70.0,
        fill_rgb=BAAM_WHITE,
        stroke_radius=9.0,
        extrude_x=5.0,
        extrude_y=6.5,
        scale=3,
        fixed_metrics=False,
    )
    vs_arr, vs_w, vs_h = _render_baam_sticker_rgba(
        "vs",
        font_path=FONT_BAAM,
        logical_px=52.0,
        fill_rgb=BAAM_RED,
        stroke_radius=8.5,
        extrude_x=4.5,
        extrude_y=6.0,
        scale=3,
        fixed_metrics=False,
    )
    rs_arr, rs_w, rs_h = _render_baam_sticker_rgba(
        "RANGO S",
        font_path=FONT_BAAM,
        logical_px=70.0,
        fill_rgb=BAAM_YELLOW,
        stroke_radius=9.0,
        extrude_x=5.0,
        extrude_y=6.5,
        scale=3,
        fixed_metrics=False,
    )

    rf_im = Image.fromarray(rf_arr, mode="RGBA")
    vs_im = Image.fromarray(vs_arr, mode="RGBA").rotate(6.0, resample=Image.Resampling.BICUBIC, expand=True)
    rs_im = Image.fromarray(rs_arr, mode="RGBA")

    # Overlap transparent outer padding slightly so spacing between RANGO F · vs · RANGO S feels tight & punchy
    gap_tight = -8
    tot_title_w = rf_im.width + gap_tight + vs_im.width + gap_tight + rs_im.width
    tx = (W - tot_title_w) // 2
    title_cy = 74  # Leaves generous air above Kiro's Fedora & Dante's crown!

    base.alpha_composite(rf_im, dest=(tx, title_cy - rf_im.height // 2))
    tx_vs = tx + rf_im.width + gap_tight
    base.alpha_composite(vs_im, dest=(tx_vs, title_cy - vs_im.height // 2 + 4))
    tx_rs = tx_vs + vs_im.width + gap_tight
    base.alpha_composite(rs_im, dest=(tx_rs, title_cy - rs_im.height // 2))

    # -----------------------------------------------------------------------
    # B. BOTTOM-LEFT CHUNKY BAAM / ROBLOX STICKER BADGE: "150g" + "TRUCO RANGO F"
    #    (NO dark SaaS pill! Bright #FFE600 sticker pop + Roblox #00D66C 3D ribbon!)
    # -----------------------------------------------------------------------
    g_arr, g_w, g_h = _render_baam_sticker_rgba(
        "150g",
        font_path=FONT_BAAM,
        logical_px=92.0,
        fill_rgb=BAAM_YELLOW,
        stroke_radius=11.0,
        extrude_x=6.5,
        extrude_y=8.0,
        scale=3,
        fixed_metrics=False,
    )
    g_im = Image.fromarray(g_arr, mode="RGBA")
    ribbon_im = _make_roblox_sticker_ribbon(
        "TRUCO RANGO F",
        bg_rgb=BAAM_EMERALD,
        lip_rgb=(0, 138, 68),
        fg_rgb=(255, 255, 255),
        logical_px=26.0,
        pad_x=20,
        pad_y=9,
        stroke_px=6.0,
    )

    # Compose giant "150g" snugly perched on top of the emerald Roblox ribbon, tilted slightly
    comp_w = max(g_im.width, ribbon_im.width) + 24
    comp_h = g_im.height + ribbon_im.height - 26 + 24
    badge_comp = Image.new("RGBA", (comp_w, comp_h), (0, 0, 0, 0))
    # Place emerald ribbon first at bottom, then giant yellow "150g" slightly overlapping its top edge!
    badge_comp.alpha_composite(ribbon_im, dest=((comp_w - ribbon_im.width) // 2, g_im.height - 26))
    badge_comp.alpha_composite(g_im, dest=((comp_w - g_im.width) // 2, 4))
    badge_tilted = badge_comp.rotate(3.5, resample=Image.Resampling.BICUBIC, expand=True)

    # Anchor cleanly bottom-left (32px margin, 100% clear of Kiro's face/hands & YouTube bottom-right timer!)
    bx_dst = 32
    by_dst = H - badge_tilted.height - 24
    base.alpha_composite(badge_tilted, dest=(bx_dst, by_dst))

    final_rgb = base.convert("RGB")
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if out_path.lower().endswith((".jpg", ".jpeg")):
        final_rgb.save(out_path, quality=95, subsampling=0)
    else:
        final_rgb.save(out_path)
    return final_rgb
