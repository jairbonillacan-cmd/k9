"""
Shared V6 interface contracts for Motor Roblox Studio V6 (`demo_1min_v2/v6/`).
Frozen before Wave 1 so all 6 specialist workers build against identical types & timings.
"""
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Dict, List, Optional, Tuple


class MaterialMode(IntEnum):
    SMOOTH_PLASTIC = 0  # Authentic Roblox R6 satin plastic + rim catchlight
    METAL = 1           # High-contrast metallic Fresnel & sharp specular (armor, blade, trophy)
    NEON = 2            # HDR emissive core (crystals, runes, lamps)
    FABRIC = 3          # Soft wrap diffuse + grazing sheen (Kiro black suit, fedora, hoodies, capes)
    GLASS_JELLY = 4     # Translucent glossy subsurface (150g Gomita, cafe windows, cups)


@dataclass
class PostFXParams:
    ssao_strength: float = 0.65
    ssao_radius: float = 0.55
    rim_strength: float = 0.42
    rim_col: Tuple[float, float, float] = (0.86, 0.91, 1.04)
    impact_mode: int = 0          # 0=normal, 1=high-contrast B&W anime flash, 2=inverted B&W impact frame
    chrom_ab: float = 0.0         # Radial chromatic aberration UV offset (e.g. 0.0045 on zap/slam)
    speedlines_str: float = 0.0   # Procedural edge anime speedlines intensity [0..1]
    hit_stop_t: Optional[float] = None  # When set, freezes simulation time t_sim for 2-3 frames
    flash: float = 0.0
    desat: float = 0.0
    vig_extra: float = 0.0


@dataclass
class ShotSpec:
    shot_id: str
    block_id: str                 # "B001" .. "B012"
    t_start: float
    t_end: float
    kind: str                     # "scene" | "insert_gomita_palm" | "insert_rank_wheel" | "insert_gomita_table" | "insert_crimson_crystal" | "insert_swap_hands"
    cam_pos_start: Tuple[float, float, float]
    cam_pos_end: Tuple[float, float, float]
    cam_tgt_start: Tuple[float, float, float]
    cam_tgt_end: Tuple[float, float, float]
    fov: float = 42.0
    dof_str: float = 0.68
    focus_dist: float = 7.0
    cam_roll: float = 0.0
    ease: str = "quint_out"
    callout_tag: Optional[str] = None


@dataclass
class SubtitleChunk:
    chunk_id: int
    block_id: str
    start: float
    end: float
    words: List[Dict] = field(default_factory=list)  # [{"text": str, "start": float, "end": float, "highlight": bool}]


@dataclass
class SFXEvent:
    time_s: float
    sfx_name: str
    gain_db: float = 0.0
    pan: float = 0.0              # -1.0 left .. +1.0 right
    pitch: float = 1.0


TOTAL_DURATION: float = 80.6226

# Exact verified timestamps from demo_1min_v2/audio/alignment.json (gemini-3.8-flash-tts, 48 kHz)
BLOCK_TIMINGS: Dict[str, Tuple[float, float]] = {
    "B001": (0.1600, 8.8873),
    "B002": (9.0273, 19.2992),
    "B003": (19.4592, 27.5702),
    "B004": (27.7102, 33.8313),
    "B005": (33.9513, 41.1021),
    "B006": (41.2521, 48.3834),
    "B007": (48.5034, 50.6448),
    "B008": (50.7448, 56.3536),
    "B009": (56.4736, 61.3916),
    "B010": (61.5716, 69.0975),
    "B011": (69.2375, 73.1619),
    "B012": (73.3119, 79.8926),
}
