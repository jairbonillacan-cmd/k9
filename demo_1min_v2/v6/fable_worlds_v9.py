"""
Motor Roblox Studio V9 — Shared "Mundos de Fábula" Kit (`fable_worlds_v9.py`).

Reusable across ALL `Kiro Blox` Estilo 3 Fables and Storytimes (9:16 vertical & 16:9 longform).
Built seamlessly on top of `living_world_v86.py` (preserving 100% of V8.6 locomotion, 30fps facial
rig, zero-pop-in shot-locked trajectories, and Gate 7 obstacle/continuity verification) while adding
9 distinct vertical-9:16-engineered StaticSetBatch environments so NO single street ever dominates
a Short (target <= 24% per set, 0% void stages, rule-transformed architecture, and colossal 35u scale):

  1. `build_fable_suburban_street_static`   (FABLE_SUBURBAN_ORIGIN)  — Narrow 9:16 residential street
     with 2-story porches, picket fences, mailboxes, convex corner mirrors, overhead rule arch & pickup.
  2. `build_fable_school_bus_road_static`   (FABLE_BUS_ORIGIN)       — Country road + sculpted reverse
     yellow school bus (`draw_fable_reverse_school_bus`) with kids kneeling at the rear window.
  3. `build_fable_front_classroom_static`   (FABLE_CLASSROOM_ORIGIN) — Enclosed 3x3 classroom designed
     to be framed FROM THE FRONT looking back across rows of seated classmates!
  4. `build_fable_dining_room_static`       (FABLE_DINING_ORIGIN)    — Cozy birthday dining room with
     backwards family portraits, bunting, tablecloth & 3-tier birthday cake with glowing candles.
  5. `build_fable_plaza_emporium_static`    (FABLE_PLAZA_ORIGIN)     — Tight 9:16 Town Hall plaza with
     counter-clockwise clock tower, Mayor's Helmet Emporium shelves & Northern Pine Mountain backdrop.
  6. `build_fable_bedroom_and_lawn_static`  (FABLE_BEDROOM_ORIGIN)   — Cozy 2nd-floor night bedroom
     with moonlit pine window + separate dawn front lawn with 2 sculpted 3.8u backwards giant footprints!
  7. `build_fable_bakery_corner_static`     (FABLE_BAKERY_ORIGIN)    — Golden-hour terracotta bakery
     corner ("PANADERÍA DON TOMÁS") with bread display, awning & cobblestone lane.
  8. `build_fable_forest_gate_static`       (FABLE_GATE_ORIGIN)      — Moonlit northern forest iron
     gate with mossy pillars, lantern posts, mist & towering dark pines.
  9. `build_fable_giant_clearing_static`    (FABLE_CLEARING_ORIGIN)  — Monumental moonlit pine clearing
     (45u+ vertical clearance) with stone-ringed giant campfire, timber bench & full moon sky.

Standalone GPU Smoke Test:
  python -u demo_1min_v2/v6/fable_worlds_v9.py
"""
from __future__ import annotations

import math
import os
import sys
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_DEMO_DIR = os.path.dirname(_THIS_DIR)
_WORKSPACE_DIR = os.path.dirname(_DEMO_DIR)
_PILOTO_DIR = os.path.join(_WORKSPACE_DIR, "piloto_1min")
_CATALOG_DIR = os.path.join(_WORKSPACE_DIR, "assets_roblox_catalog")

for _p in (_THIS_DIR, _DEMO_DIR, _PILOTO_DIR, _CATALOG_DIR, _WORKSPACE_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from contracts_v6 import MaterialMode, PostFXParams
from living_world_v86 import (
    _draw_lamppost_v86,
    _draw_roblox_tree,
    _find_font,
    _upload_rgba,
    draw_living_sky_clouds_v86,
    register_living_world_textures_v86,
)
from sets_showcase_v6 import register_v6_world_textures
from ugc_meshes_clothing_v6 import _ensure_registered, mat_trs

# ---------------------------------------------------------------------------
# CANONICAL ISOLATED V9 ZONE ORIGINS (>= 120u APART — ZERO CROSS-ZONE LEAK!)
# ---------------------------------------------------------------------------
FABLE_SUBURBAN_ORIGIN: Tuple[float, float, float] = (0.0, 0.0, 0.0)
FABLE_BUS_ORIGIN: Tuple[float, float, float] = (130.0, 0.0, 0.0)
FABLE_CLASSROOM_ORIGIN: Tuple[float, float, float] = (260.0, 0.0, 0.0)
FABLE_DINING_ORIGIN: Tuple[float, float, float] = (390.0, 0.0, 0.0)
FABLE_PLAZA_ORIGIN: Tuple[float, float, float] = (-130.0, 0.0, 0.0)
FABLE_BEDROOM_ORIGIN: Tuple[float, float, float] = (-260.0, 0.0, 0.0)
FABLE_LAWN_OFFSET_Z: float = 36.0
FABLE_BAKERY_ORIGIN: Tuple[float, float, float] = (-390.0, 0.0, 0.0)
FABLE_GATE_ORIGIN: Tuple[float, float, float] = (0.0, 0.0, -150.0)
FABLE_CLEARING_ORIGIN: Tuple[float, float, float] = (0.0, 0.0, -300.0)


# ---------------------------------------------------------------------------
# 1. V9 PROCEDURAL FABLE WORLD TEXTURES (WALLPAPER, SIGNS, PORTRAITS, CLOCK)
# ---------------------------------------------------------------------------
def _make_v9_textures() -> Dict[str, Tuple[np.ndarray, bool]]:
    out: Dict[str, Tuple[np.ndarray, bool]] = {}
    rng = np.random.default_rng(9001)

    # 1. Warm striped home wallpaper (dining room)
    wp = Image.new("RGBA", (512, 512), (244, 232, 206, 255))
    dwp = ImageDraw.Draw(wp)
    for x in range(0, 512, 64):
        dwp.rectangle([x, 0, x + 28, 512], fill=(236, 220, 188, 255))
        dwp.line([(x + 30, 0), (x + 30, 512)], fill=(218, 198, 166, 255), width=2)
    out["fw_wallpaper_warm"] = (np.array(wp, dtype=np.uint8), True)

    # 2. Cozy dark wood cabin/bedroom planks
    wd = Image.new("RGBA", (512, 512), (144, 102, 66, 255))
    dwd = ImageDraw.Draw(wd)
    for row in range(8):
        y0 = row * 64
        v = int(rng.integers(-8, 9))
        dwd.rectangle([0, y0, 512, y0 + 62], fill=(144 + v, 102 + v, 66 + v, 255))
        dwd.line([(0, y0 + 63), (512, y0 + 63)], fill=(96, 66, 40, 255), width=3)
    out["fw_bedroom_wood"] = (np.array(wd, dtype=np.uint8), True)

    # 3. Checkered tablecloth (dining room)
    chk = Image.new("RGBA", (512, 512), (250, 246, 240, 255))
    dchk = ImageDraw.Draw(chk)
    for r in range(8):
        for c in range(8):
            if (r + c) % 2 == 0:
                dchk.rectangle([c * 64, r * 64, (c + 1) * 64, (r + 1) * 64], fill=(214, 58, 56, 255))
    out["fw_tablecloth"] = (np.array(chk, dtype=np.uint8), True)

    # 4. Backwards Family Portrait (hilarious subtle gag: framed portrait of blocky backs of heads!)
    prt = Image.new("RGBA", (512, 512), (222, 232, 244, 255))
    dp = ImageDraw.Draw(prt)
    dp.rectangle([0, 0, 511, 511], outline=(146, 98, 44, 255), width=34)
    dp.rectangle([28, 28, 483, 483], outline=(218, 178, 76, 255), width=8)
    # Two adult silhouettes + kid silhouette seen FROM BEHIND (hair covering back of blocky heads)
    for cx, cy, sc, hcol, scol in (
        (165, 315, 1.0, (78, 52, 34, 255), (56, 96, 152, 255)),
        (345, 320, 0.96, (112, 68, 38, 255), (186, 82, 118, 255)),
        (256, 365, 0.70, (54, 38, 26, 255), (68, 158, 96, 255)),
    ):
        bw, bh = int(108 * sc), int(145 * sc)
        dp.rounded_rectangle([cx - bw // 2, cy, cx + bw // 2, cy + bh], radius=10, fill=scol)
        hw = int(76 * sc)
        dp.rounded_rectangle([cx - hw // 2, cy - hw - 6, cx + hw // 2, cy - 4], radius=14, fill=hcol)
    out["fw_backwards_portrait"] = (np.array(prt, dtype=np.uint8), False)

    # 5. Overhead Arch Rule Sign: "PROHIBIDO CAMINAR DE FRENTE"
    rs = Image.new("RGBA", (1024, 320), (248, 244, 236, 255))
    drs = ImageDraw.Draw(rs)
    drs.rectangle([10, 10, 1014, 310], fill=(248, 244, 236, 255), outline=(196, 34, 36, 255), width=20)
    f_big = _find_font(78, bold=True)
    f_sub = _find_font(54, bold=True)
    drs.text((70, 48), "PROHIBIDO CAMINAR DE FRENTE", fill=(190, 26, 30, 255), font=f_sub)
    drs.text((155, 146), "CAMINE DE ESPALDAS", fill=(28, 32, 42, 255), font=f_big)
    out["fw_sign_arch_rule"] = (np.array(rs, dtype=np.uint8), False)

    # 6. Shop Sign: "CASCOS DON AURELIO  $999"
    sh = Image.new("RGBA", (1024, 256), (34, 42, 74, 255))
    dsh = ImageDraw.Draw(sh)
    dsh.rectangle([8, 8, 1016, 248], outline=(232, 188, 62, 255), width=16)
    dsh.text((66, 44), "CASCOS DON AURELIO", fill=(252, 214, 86, 255), font=_find_font(74, bold=True))
    dsh.text((210, 144), "RETROVISORES  $999", fill=(248, 248, 252, 255), font=_find_font(56, bold=True))
    out["fw_sign_mayor_shop"] = (np.array(sh, dtype=np.uint8), False)

    # 7. Bakery Sign: "PANADERIA DON TOMAS"
    bk = Image.new("RGBA", (1024, 256), (138, 54, 34, 255))
    dbk = ImageDraw.Draw(bk)
    dbk.rectangle([8, 8, 1016, 248], outline=(248, 224, 168, 255), width=16)
    dbk.text((78, 48), "PANADERIA DON TOMAS", fill=(255, 242, 206, 255), font=_find_font(72, bold=True))
    dbk.text((262, 148), "PAN CALIENTITO", fill=(252, 198, 102, 255), font=_find_font(52, bold=True))
    out["fw_sign_bakery"] = (np.array(bk, dtype=np.uint8), False)

    # 8. Forest Gate Sign: "BOSQUE NORTE - NO PASAR"
    fg = Image.new("RGBA", (1024, 384), (82, 54, 32, 255))
    dfg = ImageDraw.Draw(fg)
    dfg.rectangle([10, 10, 1014, 374], outline=(48, 30, 18, 255), width=22)
    dfg.text((135, 64), "BOSQUE DEL NORTE", fill=(244, 228, 188, 255), font=_find_font(76, bold=True))
    dfg.text((185, 204), "PROHIBIDO PASAR", fill=(238, 72, 58, 255), font=_find_font(72, bold=True))
    out["fw_sign_forest_gate"] = (np.array(fg, dtype=np.uint8), False)

    # 9. Birthday Banner: "FELIZ CUMPLE!"
    bn = Image.new("RGBA", (1024, 220), (252, 244, 210, 255))
    dbn = ImageDraw.Draw(bn)
    dbn.rectangle([8, 8, 1016, 212], outline=(234, 72, 92, 255), width=14)
    dbn.text((155, 58), "¡FELIZ CUMPLE!", fill=(224, 58, 86, 255), font=_find_font(94, bold=True))
    out["fw_banner_birthday"] = (np.array(bn, dtype=np.uint8), False)

    # 10. School Bus Back Banner: "ESCOLAR - REVERSA"
    bb = Image.new("RGBA", (512, 160), (248, 192, 28, 255))
    dbb = ImageDraw.Draw(bb)
    dbb.rectangle([6, 6, 506, 154], outline=(24, 24, 28, 255), width=10)
    dbb.text((70, 42), "ESCOLAR", fill=(20, 20, 24, 255), font=_find_font(84, bold=True))
    out["fw_bus_banner"] = (np.array(bb, dtype=np.uint8), False)

    # 11. Reverse Clock Face (dial without hands so hands animate counter-clockwise!)
    ck = Image.new("RGBA", (512, 512), (248, 244, 232, 255))
    dck = ImageDraw.Draw(ck)
    dck.ellipse([18, 18, 494, 494], fill=(252, 249, 240, 255), outline=(42, 40, 48, 255), width=18)
    dck.ellipse([40, 40, 472, 472], outline=(196, 160, 68, 255), width=6)
    for k in range(12):
        ang = math.radians(k * 30.0 - 90.0)
        r0 = 172 if (k % 3 == 0) else 192
        r1 = 216
        dck.line(
            [(256 + math.cos(ang) * r0, 256 + math.sin(ang) * r0),
             (256 + math.cos(ang) * r1, 256 + math.sin(ang) * r1)],
            fill=(28, 30, 36, 255),
            width=11 if (k % 3 == 0) else 5,
        )
    out["fw_clock_dial_blank"] = (np.array(ck, dtype=np.uint8), False)

    # 12. Dark muddy dirt texture for giant footprints & forest trail
    drt = np.full((512, 512, 3), [88, 62, 42], dtype=np.float32)
    drt += rng.normal(0.0, 9.0, (512, 512, 1))
    drt_rgba = np.concatenate([np.clip(drt, 0, 255).astype(np.uint8), np.full((512, 512, 1), 255, dtype=np.uint8)], axis=2)
    out["fw_mud_dirt"] = (drt_rgba, True)

    # 13. Neutral light horizontal clapboard siding (modulates cleanly with color= on suburban houses!)
    sid = Image.new("RGBA", (512, 512), (242, 242, 240, 255))
    dsid = ImageDraw.Draw(sid)
    for row in range(16):
        y0 = row * 32
        v = int(rng.integers(-6, 7))
        dsid.rectangle([0, y0, 512, y0 + 27], fill=(244 + v, 244 + v, 242 + v, 255))
        # Subtle highlight bevel at top of plank + cast lap shadow along bottom edge
        dsid.line([(0, y0 + 1), (512, y0 + 1)], fill=(255, 255, 255, 255), width=2)
        dsid.rectangle([0, y0 + 28, 512, y0 + 31], fill=(196 + v, 198 + v, 202 + v, 255))
        # Faint vertical plank joint
        jx = int(((row * 167) + 73) % 512)
        dsid.line([(jx, y0), (jx, y0 + 28)], fill=(214, 214, 216, 255), width=2)
    out["fw_clapboard_siding"] = (np.array(sid, dtype=np.uint8), True)

    # 14. Neutral light staggered architectural roof shingles (modulates with roof_col!)
    shg = Image.new("RGBA", (512, 512), (232, 232, 234, 255))
    dshg = ImageDraw.Draw(shg)
    for row in range(12):
        y0 = row * 43
        off = 32 if (row % 2 == 1) else 0
        for col in range(-1, 9):
            x0 = col * 64 + off
            v = int(rng.integers(-14, 15))
            c = max(185, min(252, 232 + v))
            dshg.rectangle([x0 + 2, y0 + 2, x0 + 62, y0 + 38], fill=(c, c, c, 255))
            dshg.line([(x0 + 2, y0 + 4), (x0 + 62, y0 + 4)], fill=(min(255, c + 16), min(255, c + 16), min(255, c + 16), 255), width=2)
        dshg.rectangle([0, y0 + 39, 512, y0 + 42], fill=(158, 160, 168, 255))
    out["fw_roof_shingles"] = (np.array(shg, dtype=np.uint8), True)

    # 15. Clean Roblox Showcase ashlar stone masonry (Town Hall, pillars, boulders)
    st = Image.new("RGBA", (512, 512), (206, 204, 198, 255))
    dst = ImageDraw.Draw(st)
    for row in range(8):
        y0 = row * 64
        off = 64 if (row % 2 == 1) else 0
        for col in range(-1, 5):
            x0 = col * 128 + off
            v = int(rng.integers(-10, 11))
            c = max(210, min(250, 236 + v))
            dst.rectangle([x0 + 3, y0 + 3, x0 + 125, y0 + 60], fill=(c, c - 1, c - 3, 255))
            dst.line([(x0 + 4, y0 + 5), (x0 + 124, y0 + 5)], fill=(252, 252, 250, 255), width=2)
    out["fw_stone_ashlar"] = (np.array(st, dtype=np.uint8), True)

    # 16. Layered Roblox Showcase leaf/foliage cluster texture (modulates cleanly with green tint!)
    fol = Image.new("RGBA", (512, 512), (214, 224, 212, 255))
    dfol = ImageDraw.Draw(fol)
    for _ in range(260):
        fx = int(rng.integers(0, 512))
        fy = int(rng.integers(0, 512))
        fr = int(rng.integers(14, 38))
        v = int(rng.integers(-32, 28))
        c = max(168, min(254, 224 + v))
        for ox_w in (-512, 0, 512):
            for oy_w in (-512, 0, 512):
                if -fr <= fx + ox_w <= 512 + fr and -fr <= fy + oy_w <= 512 + fr:
                    dfol.ellipse([fx + ox_w - fr, fy + oy_w - fr, fx + ox_w + fr, fy + oy_w + fr], fill=(c - 8, c, c - 10, 255))
    out["fw_foliage_stud"] = (np.array(fol, dtype=np.uint8), True)

    # 17. Vertical organic bark grain (tree trunks, rustic forest timber)
    brk = Image.new("RGBA", (512, 512), (226, 218, 208, 255))
    dbrk = ImageDraw.Draw(brk)
    for x in range(0, 512, 16):
        v = int(rng.integers(-18, 16))
        c = max(170, min(248, 222 + v))
        dbrk.rectangle([x, 0, x + 13, 512], fill=(c, c - 4, c - 8, 255))
        dbrk.line([(x + 14, 0), (x + 14, 512)], fill=(154, 146, 138, 255), width=2)
    out["fw_bark_grain"] = (np.array(brk, dtype=np.uint8), True)

    return out


def register_fable_world_textures_v9(eng, load_female_hairs: bool = True) -> None:
    """Register all V6 Showcase + V8.6 + V9 Fable World procedural textures."""
    _ensure_registered(eng)
    register_living_world_textures_v86(eng, load_female_hairs=load_female_hairs)
    if not eng.tex.get("v6_godray"):
        register_v6_world_textures(eng)
    if not eng.tex.get("fw_clapboard_siding"):
        for key, (arr, rep) in _make_v9_textures().items():
            eng.tex[key] = _upload_rgba(eng, arr, repeat=rep, mipmap=True)


def _draw_v9_godray(
    eng,
    pos: Tuple[float, float, float],
    rot: Tuple[float, float, float],
    size: Tuple[float, float],
    color: Tuple[float, float, float, float] = (1.0, 0.90, 0.62, 0.16),
    emissive: float = 0.42,
) -> None:
    """Feathered volumetric light shaft using V6 `v6_godray` alpha texture."""
    gt = eng.tex.get("v6_godray")
    if gt is None or "quad" not in eng.meshes:
        return
    eng.queue(
        "quad",
        mat_trs(pos, rot, (float(size[0]), float(size[1]), 1.0)),
        color=color,
        tex=gt,
        emissive=emissive,
        unlit=True,
        cast_shadow=False,
        alpha=True,
        double_sided=True,
        mat_mode=MaterialMode.NEON,
    )


def _draw_fable_tree_v9(eng, x: float, z: float, style: str = "oak", scale: float = 1.0, y0: float = 0.0) -> None:
    """V9.2 Roblox Showcase tree with bark-grain trunk + lush leaf-cluster textured canopy."""
    s = float(scale)
    t_bark = eng.tex.get("fw_bark_grain")
    t_fol = eng.tex.get("fw_foliage_stud")
    if style == "pine":
        eng.queue("cyl", mat_trs((x, y0 + 1.5 * s, z), scale=(0.46 * s, 3.0 * s, 0.46 * s)),
                  color=(0.44, 0.30, 0.20, 1.0), tex=t_bark, uv_scale=(1.5, 2.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for idx, (ty, tw, shade) in enumerate(((3.0, 2.85, 0.92), (4.55, 2.25, 1.00), (5.95, 1.55, 1.08), (7.10, 0.85, 1.15))):
            eng.queue("box", mat_trs((x, y0 + ty * s, z), (0.0, 24.0 * idx + 12.0, 0.0), scale=(tw * s, 1.50 * s, tw * s)),
                      color=(0.17 * shade, 0.49 * shade, 0.25 * shade, 1.0), tex=t_fol, uv_scale=(1.6, 1.2),
                      spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    else:
        eng.queue("cyl", mat_trs((x, y0 + 1.9 * s, z), scale=(0.52 * s, 3.8 * s, 0.52 * s)),
                  color=(0.48, 0.32, 0.20, 1.0), tex=t_bark, uv_scale=(1.5, 2.2), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((x, y0 + 4.45 * s, z), scale=(3.55 * s, 2.45 * s, 3.55 * s)),
                  color=(0.26, 0.64, 0.28, 1.0), tex=t_fol, uv_scale=(2.0, 1.6), spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((x + 0.58 * s, y0 + 5.75 * s, z - 0.38 * s), (0.0, 18.0, 0.0), scale=(2.35 * s, 1.85 * s, 2.35 * s)),
                  color=(0.33, 0.72, 0.33, 1.0), tex=t_fol, uv_scale=(1.6, 1.4), spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((x - 0.85 * s, y0 + 5.20 * s, z + 0.55 * s), (0.0, -22.0, 0.0), scale=(1.75 * s, 1.45 * s, 1.75 * s)),
                  color=(0.24, 0.58, 0.26, 1.0), tex=t_fol, uv_scale=(1.3, 1.2), spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)


# ---------------------------------------------------------------------------
# 2. ARCHITECTURAL BUILDING BLOCKS ENGINEERED FOR VERTICAL 9:16 FRAMING
# ---------------------------------------------------------------------------
def _draw_suburban_house_v9(
    eng,
    x: float,
    z: float,
    yaw: float,
    wall_col: Tuple[float, float, float, float],
    roof_col: Tuple[float, float, float, float],
    trim_col: Tuple[float, float, float, float] = (0.96, 0.95, 0.92, 1.0),
    shutters_closed: bool = False,
    warm_windows: bool = False,
    with_porch: bool = True,
    dynamic_shutters: bool = False,
) -> None:
    """Charming 2-story Roblox Showcase suburban house with clapboard siding, roof shingles, porch & shutters."""
    m = mat_trs((x, 0.0, z), (0.0, yaw, 0.0))
    W, H, D = 9.2, 9.6, 7.6
    t_sid = eng.tex.get("fw_clapboard_siding")
    t_shg = eng.tex.get("fw_roof_shingles")
    t_wd = eng.tex.get("v6_wood_planks_v6") or eng.tex.get("lw_wood_floor")
    # Main clapboard body + stone foundation plinth
    eng.queue("box", m @ mat_trs((0.0, 0.42, 0.0), scale=(W + 0.20, 0.84, D + 0.20)),
              color=(0.76, 0.75, 0.72, 1.0), tex=eng.tex.get("fw_stone_ashlar"), uv_scale=(3.2, 0.5), spec_str=0.18, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, H * 0.5, 0.0), scale=(W, H, D)),
              color=wall_col, tex=t_sid, uv_scale=(2.4, 2.4), spec_str=0.18, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Corner white trim boards + horizontal cornice band
    for sx in (-W * 0.49, W * 0.49):
        eng.queue("box", m @ mat_trs((sx, H * 0.5, D * 0.5 + 0.02), scale=(0.38, H, 0.18)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, H - 0.14, 0.0), scale=(W + 0.42, 0.28, D + 0.42)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Pitched 3-tier shingled roof
    for k, (rw, rh, ry) in enumerate(((W + 1.0, 0.85, H + 0.42), (W * 0.80, 1.10, H + 1.38), (W * 0.52, 1.00, H + 2.38))):
        eng.queue("box", m @ mat_trs((0.0, ry, 0.0), scale=(rw, rh, D + 0.9 - k * 1.4)),
                  color=roof_col, tex=t_shg, uv_scale=(2.8 - k * 0.5, 1.8), spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Brick chimney with stone cap
    eng.queue("box", m @ mat_trs((W * 0.28, H + 2.5, -1.0), scale=(1.1, 2.8, 1.1)),
              color=(0.94, 0.84, 0.78, 1.0), tex=eng.tex.get("lw_brick"), uv_scale=(0.8, 1.4), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((W * 0.28, H + 3.96, -1.0), scale=(1.28, 0.22, 1.28)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    fz = D * 0.5 + 0.08
    # Front wooden door + frame + brass knob
    eng.queue("box", m @ mat_trs((0.0, 2.15, fz - 0.01), scale=(2.25, 3.75, 0.16)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 2.15, fz + 0.04), scale=(1.95, 3.5, 0.16)),
              color=(0.56, 0.34, 0.20, 1.0), tex=t_wd, uv_scale=(1.0, 1.8), spec_str=0.28, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", m @ mat_trs((0.68, 2.0, fz + 0.16), scale=(0.20, 0.20, 0.20)), color=(0.96, 0.80, 0.28, 1.0), spec_str=0.92, mat_mode=MaterialMode.METAL)

    if with_porch:
        # Raised wooden porch deck, 2 steps, 4 railing posts & shingled porch overhang roof
        eng.queue("box", m @ mat_trs((0.0, 0.32, fz + 1.35), scale=(W * 0.82, 0.64, 2.6)),
                  color=(0.84, 0.68, 0.52, 1.0), tex=t_wd, uv_scale=(2.4, 1.2), spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", m @ mat_trs((0.0, 0.16, fz + 2.95), scale=(2.8, 0.32, 0.85)),
                  color=(0.88, 0.72, 0.56, 1.0), tex=t_wd, uv_scale=(1.4, 0.6), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", m @ mat_trs((0.0, 4.35, fz + 1.35), (10.0, 0.0, 0.0), scale=(W * 0.88, 0.22, 3.0)),
                  color=roof_col, tex=t_shg, uv_scale=(2.6, 1.2), spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for px in (-W * 0.36, -1.65, 1.65, W * 0.36):
            eng.queue("box", m @ mat_trs((px, 2.45, fz + 2.45), scale=(0.24, 3.8, 0.24)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for rx in (-W * 0.27, W * 0.27):
            eng.queue("box", m @ mat_trs((rx, 1.35, fz + 2.45), scale=(1.9, 0.14, 0.14)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Windows (1st & 2nd floor) + optional closed shutters or warm night glow
    win_t = eng.tex.get("lw_window_glass")
    for fl, wy in ((0, 2.45), (1, 6.85)):
        xs = (-2.85, 2.85) if fl == 0 else (-2.85, 0.0, 2.85)
        for wx in xs:
            # Crisp sill + trim frame
            eng.queue("box", m @ mat_trs((wx, wy - 1.08, fz + 0.10), scale=(2.18, 0.18, 0.26)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            if warm_windows and not shutters_closed:
                eng.queue("box", m @ mat_trs((wx, wy, fz), scale=(1.85, 2.05, 0.14)),
                          color=(1.00, 0.86, 0.52, 1.0), emissive=0.75, unlit=True, mat_mode=MaterialMode.NEON)
                eng.queue("box", m @ mat_trs((wx, wy, fz + 0.05), scale=(1.95, 0.12, 0.12)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
                eng.queue("box", m @ mat_trs((wx, wy, fz + 0.05), scale=(0.12, 2.15, 0.12)), color=trim_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            else:
                eng.queue("box", m @ mat_trs((wx, wy, fz), scale=(1.85, 2.05, 0.14)),
                          color=(1.0, 1.0, 1.0, 1.0), tex=win_t, spec_str=0.58, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            if not dynamic_shutters:
                if shutters_closed:
                    eng.queue("box", m @ mat_trs((wx, wy, fz + 0.14), scale=(1.96, 2.14, 0.14)),
                              color=(0.48, 0.30, 0.18, 1.0), tex=t_wd, uv_scale=(1.0, 1.2), mat_mode=MaterialMode.SMOOTH_PLASTIC)
                else:
                    for sx in (-1.12, 1.12):
                        eng.queue("box", m @ mat_trs((wx + sx, wy, fz + 0.08), scale=(0.38, 2.05, 0.10)),
                                  color=roof_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)


SUBURBAN_HOUSES_V9 = [
    (-13.2,  14.0,  90.0, (0.72, 0.86, 0.98, 1.0), (0.28, 0.42, 0.62, 1.0)),
    (-13.2,   0.0,  90.0, (0.98, 0.86, 0.64, 1.0), (0.72, 0.34, 0.24, 1.0)),
    (-13.2, -14.5,  90.0, (0.74, 0.90, 0.78, 1.0), (0.24, 0.50, 0.42, 1.0)),
    ( 13.2,  14.0, -90.0, (0.98, 0.78, 0.74, 1.0), (0.58, 0.28, 0.36, 1.0)),
    ( 13.2,   0.0, -90.0, (0.96, 0.92, 0.76, 1.0), (0.34, 0.52, 0.32, 1.0)),  # Uncle's house!
    ( 13.2, -14.5, -90.0, (0.82, 0.78, 0.96, 1.0), (0.38, 0.32, 0.58, 1.0)),
]


def draw_fable_suburban_shutters_dynamic(
    eng,
    close_u: float,
    origin: Tuple[float, float, float] = FABLE_SUBURBAN_ORIGIN,
) -> None:
    """Animate wooden bi-fold shutters swinging smoothly from OPEN (0.0) to SLAMMED SHUT (1.0) on all 6 houses!"""
    ox, oy, oz = origin
    cu = max(0.0, min(1.0, float(close_u)))
    # Hinge angle: 0° = folded wide open against siding, 174° = slammed closed flush over glass!
    ang = 174.0 * cu
    t_wd = eng.tex.get("v6_wood_planks_v6") or eng.tex.get("lw_wood_floor")
    fz = 7.6 * 0.5 + 0.14
    for hx, hz, hyaw, _wc, rc in SUBURBAN_HOUSES_V9:
        m = mat_trs((ox + hx, oy, oz + hz), (0.0, hyaw, 0.0))
        scol = (0.46, 0.28, 0.16, 1.0) if cu > 0.35 else rc
        for fl, wy in ((0, 2.45), (1, 6.85)):
            xs = (-2.85, 2.85) if fl == 0 else (-2.85, 0.0, 2.85)
            for wx in xs:
                for side in (-1.0, 1.0):
                    # Hinge sits at window outer jamb (`wx + side * 0.96`)
                    hm = m @ mat_trs((wx + side * 0.96, wy, fz), (0.0, -side * ang, 0.0))
                    eng.queue("box", hm @ mat_trs((side * 0.48, 0.0, 0.0), scale=(0.94, 2.08, 0.12)),
                              color=scol, tex=t_wd, uv_scale=(0.7, 1.2), spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)


def _draw_picket_fence_segment(eng, x0: float, z0: float, x1: float, z1: float, y0: float = 0.0) -> None:
    dx, dz = x1 - x0, z1 - z0
    dist = math.hypot(dx, dz)
    if dist < 0.2:
        return
    yaw = math.degrees(math.atan2(dx, dz))
    mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
    m = mat_trs((mx, y0, mz), (0.0, yaw, 0.0))
    fc = (0.96, 0.96, 0.94, 1.0)
    eng.queue("box", m @ mat_trs((0.0, 0.42, 0.0), scale=(0.10, 0.12, dist)), color=fc, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 1.06, 0.0), scale=(0.10, 0.12, dist)), color=fc, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    n_p = max(2, int(round(dist / 0.62)))
    for i in range(n_p + 1):
        pz = -0.5 * dist + dist * (i / float(n_p))
        eng.queue("box", m @ mat_trs((0.0, 0.72, pz), scale=(0.14, 1.44, 0.24)), color=fc, mat_mode=MaterialMode.SMOOTH_PLASTIC)


def _draw_mailbox_v9(eng, x: float, z: float, yaw: float = 0.0, flag_up: bool = True) -> None:
    m = mat_trs((x, 0.14, z), (0.0, yaw, 0.0))
    eng.queue("box", m @ mat_trs((0.0, 1.05, 0.0), scale=(0.18, 2.1, 0.18)), color=(0.48, 0.32, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 2.22, 0.0), scale=(0.56, 0.56, 0.92)), color=(0.22, 0.42, 0.76, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("cyl", m @ mat_trs((0.0, 2.50, 0.0), (90.0, 0.0, 0.0), scale=(0.56, 0.92, 0.56)), color=(0.22, 0.42, 0.76, 1.0), mat_mode=MaterialMode.METAL)
    if flag_up:
        eng.queue("box", m @ mat_trs((0.32, 2.52, 0.12), scale=(0.06, 0.48, 0.14)), color=(0.94, 0.20, 0.22, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)


def _draw_convex_street_mirror(eng, x: float, z: float, yaw: float = 0.0) -> None:
    """Rule-transformed street prop: orange-rimmed convex corner mirror for backwards walkers."""
    m = mat_trs((x, 0.14, z), (0.0, yaw, 0.0))
    eng.queue("cyl", m @ mat_trs((0.0, 2.3, 0.0), scale=(0.14, 4.6, 0.14)), color=(0.28, 0.30, 0.34, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("cyl", m @ mat_trs((0.0, 4.4, 0.16), (90.0, 0.0, 0.0), scale=(1.55, 0.16, 1.55)), color=(0.96, 0.42, 0.12, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", m @ mat_trs((0.0, 4.4, 0.24), scale=(1.32, 1.32, 0.28)), color=(0.80, 0.92, 0.98, 1.0), spec_str=1.0, mat_mode=MaterialMode.METAL)


def _draw_yellow_pickup_truck(eng, x: float, z: float, yaw: float = 0.0) -> None:
    """Moving pickup truck with 'MUDANZA' cardboard boxes in bed (Kiro's summer arrival)."""
    m = mat_trs((x, 0.02, z), (0.0, yaw, 0.0))
    yel = (0.98, 0.78, 0.18, 1.0)
    dark = (0.14, 0.16, 0.20, 1.0)
    # Bed + Cab + Hood
    eng.queue("box", m @ mat_trs((0.0, 1.25, -1.15), scale=(2.85, 1.25, 3.2)), color=yel, spec_str=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 1.95, 1.15), scale=(2.75, 2.45, 2.1)), color=yel, spec_str=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 1.32, 2.65), scale=(2.68, 1.20, 1.4)), color=yel, spec_str=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Windshield & side windows
    eng.queue("box", m @ mat_trs((0.0, 2.38, 2.22), scale=(2.32, 1.02, 0.14)), color=(0.74, 0.90, 0.98, 1.0), spec_str=0.88, mat_mode=MaterialMode.GLASS_JELLY)
    eng.queue("box", m @ mat_trs((0.0, 2.38, 0.08), scale=(2.32, 0.96, 0.14)), color=(0.74, 0.90, 0.98, 1.0), spec_str=0.88, mat_mode=MaterialMode.GLASS_JELLY)
    # Chrome bumpers & headlights
    eng.queue("box", m @ mat_trs((0.0, 0.75, 3.40), scale=(2.90, 0.34, 0.22)), color=(0.82, 0.84, 0.88, 1.0), mat_mode=MaterialMode.METAL)
    for hx in (-0.95, 0.95):
        eng.queue("box", m @ mat_trs((hx, 1.38, 3.38), scale=(0.45, 0.32, 0.12)), color=(1.0, 0.96, 0.76, 1.0), emissive=0.55, mat_mode=MaterialMode.NEON)
    # Wheels
    for wx in (-1.45, 1.45):
        for wz in (-1.75, 2.15):
            eng.queue("cyl", m @ mat_trs((wx, 0.56, wz), (0.0, 0.0, 90.0), scale=(1.12, 0.38, 1.12)), color=dark, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("cyl", m @ mat_trs((wx + (0.06 if wx > 0 else -0.06), 0.56, wz), (0.0, 0.0, 90.0), scale=(0.56, 0.36, 0.56)), color=(0.82, 0.84, 0.88, 1.0), mat_mode=MaterialMode.METAL)
    # Cardboard moving boxes stacked in the pickup bed!
    card = (0.78, 0.60, 0.38, 1.0)
    eng.queue("box", m @ mat_trs((-0.52, 2.18, -1.25), (0.0, 8.0, 0.0), scale=(1.15, 1.05, 1.15)), color=card, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.58, 2.12, -1.45), (0.0, -12.0, 0.0), scale=(1.02, 0.95, 1.02)), color=(0.74, 0.56, 0.34, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((-0.10, 3.05, -1.35), (0.0, 18.0, 0.0), scale=(0.92, 0.78, 0.92)), color=(0.82, 0.64, 0.42, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)


# ---------------------------------------------------------------------------
# 3. NINE COMPLETE V9 VERTICAL 9:16 STATIC SET BUILDERS
# ---------------------------------------------------------------------------
def build_fable_suburban_street_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_SUBURBAN_ORIGIN,
    night: bool = False,
    shutters_closed: bool = False,
    with_pickup: bool = True,
    dynamic_shutters: bool = False,
) -> dict:
    """SET 1: Narrow vertical 9:16 residential street transformed by the backwards-walking rule."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    # Wide grass ground base
    eng.queue("box", mat_trs((ox, oy - 0.50, oz - 14.0), scale=(110.0, 1.0, 120.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(18.0, 18.0), spec_str=0.10, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Compact 7.4u asphalt road (X in [-3.7..+3.7], Z in [-38..+28])
    eng.queue("box", mat_trs((ox, oy + 0.01, oz - 4.0), scale=(7.4, 0.04, 68.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_asphalt"], uv_scale=(2.2, 16.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Dashed centerline & crosswalk
    for dz in range(-34, 26, 4):
        eng.queue("box", mat_trs((ox, oy + 0.04, oz + float(dz)), scale=(0.20, 0.02, 1.9)),
                  color=(0.98, 0.84, 0.24, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for sx in (-2.7, -1.62, -0.54, 0.54, 1.62, 2.7):
        eng.queue("box", mat_trs((ox + sx, oy + 0.04, oz + 2.5), scale=(0.64, 0.02, 2.8)),
                  color=(0.96, 0.96, 0.98, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Raised narrow sidewalks (X in [±3.7..±6.8]) + yellow backwards arrows painted on concrete!
    for side in (-1, 1):
        eng.queue("box", mat_trs((ox + side * 5.25, oy + 0.07, oz - 4.0), scale=(3.1, 0.14, 68.0)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_sidewalk"], uv_scale=(1.2, 20.0), spec_str=0.15, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for az in (-14.0, -4.0, 6.0, 15.0):
            # Backwards arrow pointing +Z (south)
            eng.queue("box", mat_trs((ox + side * 5.25, oy + 0.15, oz + az), scale=(0.26, 0.02, 1.35)),
                      color=(0.98, 0.82, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("box", mat_trs((ox + side * 5.25 - 0.30, oy + 0.15, oz + az + 0.52), (0.0, 42.0, 0.0), scale=(0.22, 0.02, 0.78)),
                      color=(0.98, 0.82, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("box", mat_trs((ox + side * 5.25 + 0.30, oy + 0.15, oz + az + 0.52), (0.0, -42.0, 0.0), scale=(0.22, 0.02, 0.78)),
                      color=(0.98, 0.82, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # 6 Close-hugging 2-story suburban houses (X = ±13.2 -> porches reach X = ±8.2 framing 9:16 richly!)
    for hx, hz, hyaw, wc, rc in SUBURBAN_HOUSES_V9:
        _draw_suburban_house_v9(
            eng, ox + hx, oz + hz, hyaw, wc, rc,
            shutters_closed=shutters_closed, warm_windows=night, dynamic_shutters=dynamic_shutters,
        )

    # White picket fences, mailboxes & curbside green trash can (for mom-hides-kid gag!)
    for fz0, fz1 in ((6.2, 12.0), (-7.8, -2.0), (-21.0, -16.2)):
        _draw_picket_fence_segment(eng, ox - 7.1, oz + fz0, ox - 7.1, oz + fz1)
        _draw_picket_fence_segment(eng, ox + 7.1, oz + fz0, ox + 7.1, oz + fz1)
    for mx, mz, myaw in ((-6.6, 5.2, 90.0), (6.6, 5.2, -90.0), (-6.6, -8.8, 90.0), (6.6, -8.8, -90.0)):
        _draw_mailbox_v9(eng, ox + mx, oz + mz, yaw=myaw)
    # Green trash bin on left sidewalk (-6.3, 1.2)
    eng.queue("cyl", mat_trs((ox - 6.3, oy + 0.96, oz + 1.2), scale=(1.15, 1.65, 1.15)), color=(0.18, 0.52, 0.34, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("cyl", mat_trs((ox - 6.3, oy + 1.82, oz + 1.2), scale=(1.22, 0.14, 1.22)), color=(0.14, 0.42, 0.28, 1.0), mat_mode=MaterialMode.METAL)

    # Rule-transformed street arch ("PROHIBIDO CAMINAR DE FRENTE") + Convex Corner Mirrors!
    arch_z = oz - 11.2
    for ax in (-5.6, 5.6):
        eng.queue("box", mat_trs((ox + ax, oy + 4.4, arch_z), scale=(0.45, 8.8, 0.45)), color=(0.42, 0.28, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 8.6, arch_z), scale=(11.8, 0.48, 0.55)), color=(0.42, 0.28, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 8.6, arch_z + 0.30), scale=(9.6, 2.5, 0.16)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_sign_arch_rule"], spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    _draw_convex_street_mirror(eng, ox - 4.6, oz + 7.2, yaw=32.0)
    _draw_convex_street_mirror(eng, ox + 4.6, oz - 5.8, yaw=-32.0)

    # Lampposts & close framing oak/pine trees
    for lx, lz in ((-4.3, 11.0), (4.3, -2.5), (-4.3, -16.5), (4.3, -26.0)):
        _draw_lamppost_v86(eng, ox + lx, oz + lz, lit=night)
    for tx, tz, st, sc in (
        (-8.6, 8.8, "oak", 1.05), (8.6, 8.8, "oak", 1.00),
        (-8.6, -5.8, "pine", 1.10), (8.6, -5.8, "oak", 1.05),
        (-9.4, -22.5, "pine", 1.30), (9.4, -22.5, "pine", 1.30),
        (-16.0, -35.0, "pine", 1.65), (16.0, -35.0, "pine", 1.65),
        (0.0, -44.0, "pine", 1.85), (-8.5, -42.0, "pine", 1.75), (8.5, -42.0, "pine", 1.75),
    ):
        _draw_fable_tree_v9(eng, ox + tx, oz + tz, style=st, scale=sc)

    # Horizon Northern Pine Mountain looming at the end of the avenue!
    t_fol = eng.tex.get("fw_foliage_stud")
    eng.queue("sphere", mat_trs((ox, oy - 6.0, oz - 58.0), scale=(52.0, 34.0, 24.0)), color=(0.24, 0.50, 0.28, 1.0), tex=t_fol, uv_scale=(6.0, 4.0), spec_str=0.06, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((ox - 24.0, oy - 8.0, oz - 52.0), scale=(32.0, 26.0, 20.0)), color=(0.20, 0.44, 0.24, 1.0), tex=t_fol, uv_scale=(4.0, 3.0), spec_str=0.06, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((ox + 24.0, oy - 8.0, oz - 52.0), scale=(32.0, 26.0, 20.0)), color=(0.20, 0.44, 0.24, 1.0), tex=t_fol, uv_scale=(4.0, 3.0), spec_str=0.06, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Subtle volumetric sunlight shafts (day) or warm streetlamp cones (night)
    if not night:
        _draw_v9_godray(eng, (ox + 1.5, oy + 9.2, oz - 4.0), (0.0, 12.0, -24.0), (6.5, 16.0), color=(1.0, 0.94, 0.76, 0.13), emissive=0.35)
        _draw_v9_godray(eng, (ox - 2.0, oy + 9.5, oz - 16.5), (0.0, -10.0, -22.0), (7.5, 17.0), color=(1.0, 0.94, 0.78, 0.12), emissive=0.32)
    else:
        for lx, lz in ((-4.3, 11.0), (4.3, -2.5)):
            _draw_v9_godray(eng, (ox + lx, oy + 4.4, oz + lz), (0.0, 18.0, 0.0), (4.2, 7.6), color=(1.0, 0.86, 0.50, 0.15), emissive=0.44)

    if with_pickup:
        _draw_yellow_pickup_truck(eng, ox + 1.85, oz + 9.8, yaw=180.0)

    if night:
        return {
            "sun_dir": (-0.28, 0.54, -0.78),
            "sun_col": (0.42, 0.52, 0.80),
            "sky_amb": (0.26, 0.32, 0.48),
            "gnd_amb": (0.18, 0.20, 0.28),
            "fog_col": (0.10, 0.14, 0.24),
            "fog_density": 0.0040,
            "sky_key": "sky_coliseo",
            "pt_lights": [
                ((ox + 5.2, oy + 4.4, oz + 0.5), (1.12, 0.90, 0.56), 28.0),
                ((ox - 4.3, oy + 7.2, oz + 11.0), (1.02, 0.84, 0.52), 26.0),
                ((ox + 4.3, oy + 7.2, oz - 2.5), (1.02, 0.84, 0.52), 26.0),
            ],
        }
    return {
        "sun_dir": (0.36, 0.82, 0.44),
        "sun_col": (1.14, 1.06, 0.94),
        "sky_amb": (0.48, 0.55, 0.68),
        "gnd_amb": (0.36, 0.34, 0.30),
        "fog_col": (0.86, 0.92, 0.99),
        "fog_density": 0.0014,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((ox, oy + 9.5, oz + 4.0), (1.00, 0.96, 0.88), 28.0),
            ((ox, oy + 9.5, oz - 12.0), (1.00, 0.95, 0.86), 28.0),
        ],
    }


def build_fable_school_bus_road_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_BUS_ORIGIN,
) -> dict:
    """SET 2: Scenic country school road with white guardrails & pines for the reverse school bus."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    eng.queue("box", mat_trs((ox, oy - 0.50, oz), scale=(96.0, 1.0, 110.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(16.0, 18.0), spec_str=0.10, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 0.01, oz), scale=(9.6, 0.04, 100.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_asphalt"], uv_scale=(2.8, 22.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for dz in range(-44, 46, 5):
        eng.queue("box", mat_trs((ox, oy + 0.04, oz + float(dz)), scale=(0.24, 0.02, 2.4)),
                  color=(0.98, 0.84, 0.22, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # White guardrails flanking the road closely for crisp 9:16 depth lines
    for side in (-1, 1):
        eng.queue("box", mat_trs((ox + side * 5.4, oy + 1.05, oz), scale=(0.16, 0.34, 92.0)),
                  color=(0.94, 0.95, 0.96, 1.0), mat_mode=MaterialMode.METAL)
        for pz in range(-40, 42, 6):
            eng.queue("box", mat_trs((ox + side * 5.4, oy + 0.58, oz + float(pz)), scale=(0.22, 1.16, 0.22)),
                      color=(0.46, 0.48, 0.52, 1.0), mat_mode=MaterialMode.METAL)
    # Lush staggered pine & oak corridor + distant sunny houses + green hills
    t_fol = eng.tex.get("fw_foliage_stud")
    for dz in range(-38, 34, 8):
        _draw_fable_tree_v9(eng, ox - 8.6, oz + float(dz), style="pine" if (dz % 16 == 0) else "oak", scale=1.15)
        _draw_fable_tree_v9(eng, ox + 8.6, oz + float(dz) + 3.5, style="oak" if (dz % 16 == 0) else "pine", scale=1.15)
    eng.queue("sphere", mat_trs((ox - 16.0, oy - 8.0, oz - 48.0), scale=(38.0, 26.0, 22.0)), color=(0.30, 0.64, 0.30, 1.0), tex=t_fol, uv_scale=(5.0, 3.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((ox + 18.0, oy - 9.0, oz - 46.0), scale=(36.0, 24.0, 22.0)), color=(0.26, 0.58, 0.28, 1.0), tex=t_fol, uv_scale=(5.0, 3.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    _draw_v9_godray(eng, (ox + 2.5, oy + 9.2, oz - 6.0), (0.0, 14.0, -24.0), (7.5, 16.5), color=(1.0, 0.94, 0.76, 0.14), emissive=0.35)

    return {
        "sun_dir": (0.42, 0.80, 0.42),
        "sun_col": (1.16, 1.08, 0.94),
        "sky_amb": (0.48, 0.56, 0.70),
        "gnd_amb": (0.36, 0.34, 0.30),
        "fog_col": (0.86, 0.93, 0.99),
        "fog_density": 0.0012,
        "sky_key": "sky_harbor",
        "pt_lights": [((ox, oy + 10.0, oz + 4.0), (1.0, 0.96, 0.88), 30.0)],
    }


def draw_fable_reverse_school_bus(eng, x: float, z: float, t: float, yaw: float = 0.0) -> None:
    """Animated yellow Roblox school bus driving in reverse with 3 kids peeking out the rear window!"""
    bob = abs(math.sin(t * 9.5)) * 0.05
    m = mat_trs((x, bob, z), (0.0, yaw, 0.0))
    yel = (0.98, 0.76, 0.14, 1.0)
    blk = (0.14, 0.16, 0.20, 1.0)

    # Lower body, rear bumper, black safety stripe, roof & front engine hood (-Z is front, +Z is REAR!)
    eng.queue("box", m @ mat_trs((0.0, 1.48, 0.0), scale=(3.75, 1.65, 9.6)), color=yel, spec_str=0.42, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 1.82, 0.0), scale=(3.82, 0.22, 9.66)), color=blk, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 4.18, 0.0), scale=(3.78, 0.42, 9.5)), color=yel, spec_str=0.40, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 1.42, -5.6), scale=(3.40, 1.45, 2.0)), color=yel, spec_str=0.42, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Corner window pillars (leaving WIDE open rear window at +Z and side windows so kids inside are 100% visible!)
    for px in (-1.72, 1.72):
        for pz in (-4.6, -1.6, 1.6, 4.6):
            eng.queue("box", m @ mat_trs((px, 3.12, pz), scale=(0.24, 1.72, 0.24)), color=yel, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Interior floor & dark bench seats visible through windows
    eng.queue("box", m @ mat_trs((0.0, 1.35, 0.0), scale=(3.3, 0.15, 8.8)), color=(0.30, 0.30, 0.34, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for sz in (-2.4, 0.4, 3.1):
        eng.queue("box", m @ mat_trs((0.0, 2.05, sz), scale=(3.1, 0.95, 0.42)), color=(0.24, 0.38, 0.56, 1.0), mat_mode=MaterialMode.FABRIC)
    # "ESCOLAR" banner across top rear (+Z) + glowing white reverse lights & red brake lights!
    eng.queue("box", m @ mat_trs((0.0, 4.18, 4.78), scale=(2.5, 0.56, 0.10)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex.get("fw_bus_banner"), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 0.85, 4.86), scale=(3.82, 0.34, 0.20)), color=blk, mat_mode=MaterialMode.METAL)
    for lx in (-1.35, 1.35):
        eng.queue("box", m @ mat_trs((lx, 1.50, 4.82), scale=(0.44, 0.34, 0.10)),
                  color=(1.0, 0.98, 0.92, 1.0), emissive=1.15, unlit=True, mat_mode=MaterialMode.NEON)
        eng.queue("box", m @ mat_trs((lx, 2.00, 4.82), scale=(0.44, 0.30, 0.10)),
                  color=(0.98, 0.18, 0.18, 1.0), emissive=0.85, unlit=True, mat_mode=MaterialMode.NEON)
    # 4 Spinning wheels with metallic hub spokes
    wheel_spin = -t * 280.0
    for wx in (-1.92, 1.92):
        for wz in (-3.6, 3.0):
            wm = m @ mat_trs((wx, 0.66, wz), (wheel_spin, 0.0, 0.0))
            eng.queue("cyl", wm @ mat_trs((0.0, 0.0, 0.0), (0.0, 0.0, 90.0), scale=(1.32, 0.42, 1.32)), color=blk, spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("cyl", wm @ mat_trs(((0.06 if wx > 0 else -0.06), 0.0, 0.0), (0.0, 0.0, 90.0), scale=(0.66, 0.40, 0.66)), color=(0.86, 0.88, 0.92, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
            eng.queue("box", wm @ mat_trs(((0.24 if wx > 0 else -0.24), 0.0, 0.0), scale=(0.08, 0.52, 0.10)), color=(0.32, 0.34, 0.38, 1.0), mat_mode=MaterialMode.METAL)

    # 3 Animated Blocky R6 kids with HD clothing, real UGC sculpted hairs & waving R6 arms!
    from roblox_face_engine import FaceRigState
    kids = [
        # (kx, cloth_key, skin_col, hair_kind, ph, fexpr, wave_side)
        (-1.08, "crowd_0", (0.97, 0.83, 0.70, 1.0), "beto",   0.0, "sh22_kiro_confiado",     -1),
        ( 0.00, "crowd_2", (0.96, 0.81, 0.68, 1.0), "female", 1.4, "sh22_vale_alegre",        1),
        ( 1.08, "crowd_1", (0.94, 0.78, 0.64, 1.0), "cap",    2.8, "sh22_kiro_aguanta_risa",  1),
    ]
    has_rv = "sh22_rearview_visor" in eng.meshes
    has_fem_h = "cat_113320278187007_moe_princess_brown_head" in eng.meshes
    for kx, ckey, skin_c, hkind, ph, fexpr, wside in kids:
        kb = math.sin(t * 7.2 + ph) * 0.07
        sc = 0.60
        km = m @ mat_trs((kx, 2.04 + kb, 3.68), (0.0, math.sin(t * 2.8 + ph) * 8.0, 0.0), scale=(sc, sc, sc))
        t_tex = eng.cloth.get(f"{ckey}_torso")
        a_tex = eng.cloth.get(f"{ckey}_arm")
        # R6 Torso
        eng.queue("r6_torso", km @ mat_trs((0.0, 0.75, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=t_tex, spec_str=0.22, mat_mode=MaterialMode.FABRIC, rim_str=0.48)
        # Resting + waving R6 arms
        wv = math.sin(t * 10.5 + ph) * 24.0
        for sd in (-1, 1):
            if sd == wside:
                am = km @ mat_trs((sd * 1.45, 1.30, 0.16), (-126.0, 0.0, sd * (22.0 + wv)))
            else:
                am = km @ mat_trs((sd * 1.45, 1.30, 0.12), (-32.0, 0.0, sd * 10.0))
            eng.queue("r6_limb", am @ mat_trs((0.0, -0.50, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=a_tex, spec_str=0.22, mat_mode=MaterialMode.FABRIC)
        # R6 Head + Studio 2D Face Rig
        hm = km @ mat_trs((0.0, 2.34, 0.04), (math.sin(t * 3.2 + ph) * 4.0, math.sin(t * 3.5 + ph) * 14.0, math.sin(t * 2.6 + ph) * 5.0))
        eng.queue("r6_head", hm, color=skin_c, spec_str=0.32, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        if hasattr(eng, "face_rig") and eng.face_rig is not None:
            eng.face_rig_queue.append((hm @ mat_trs((0.0, -0.045, 0.0), scale=(1.02, 0.95, 1.0)), FaceRigState(expr=fexpr)))
        # Real sculpted UGC hair!
        if hkind == "female" and has_fem_h:
            ht = eng.tex.get("hair_moe_brown") or eng.tex.get("hair")
            eng.queue("cat_113320278187007_moe_princess_brown_head", hm, color=(1.0, 1.0, 1.0, 1.0), tex=ht, spec_str=0.22, rim_str=0.26, double_sided=True, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        elif hkind == "beto" and "v6_hair_beto" in eng.meshes:
            eng.queue("v6_hair_beto", hm, color=(0.34, 0.22, 0.14, 1.0), tex=eng.tex.get("hair"), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        else:
            if "v6_hair_rocco" in eng.meshes:
                eng.queue("v6_hair_rocco", hm, color=(0.20, 0.16, 0.14, 1.0), tex=eng.tex.get("hair"), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            if "roblox_cap" in eng.meshes:
                eng.queue("roblox_cap", hm @ mat_trs((0.0, 0.08, 0.0), (0.0, 180.0, 0.0)), color=(0.18, 0.52, 0.88, 1.0), spec_str=0.28, mat_mode=MaterialMode.FABRIC)
        if has_rv and hkind != "female":
            eng.queue("sh22_rearview_visor", hm, color=(0.28, 0.72, 0.98, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)


def build_fable_front_classroom_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_CLASSROOM_ORIGIN,
    backwards_mode: bool = True,
) -> dict:
    """SET 3: Enclosed 3x3 classroom built to be framed FROM THE FRONT looking back across rows of kids!"""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    # Floor & beamed ceiling
    eng.queue("box", mat_trs((ox, oy - 0.25, oz), scale=(20.0, 0.5, 22.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_wood_floor"], uv_scale=(4.0, 4.5), spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 9.8, oz), scale=(20.5, 0.5, 22.5)), color=(0.95, 0.94, 0.90, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for bz in (-6.0, 0.0, 6.0):
        eng.queue("box", mat_trs((ox, oy + 9.42, oz + bz), scale=(19.8, 0.34, 0.42)), color=(0.56, 0.38, 0.22, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    wall_c = (0.96, 0.94, 0.86, 1.0)
    wain_c = (0.64, 0.78, 0.72, 1.0)
    # Front wall (Z = -10.4) with backwards chalkboard + Back wall (Z = +10.4) with lockers/bulletin board so front-to-back camera sees a rich wall!
    for wz in (-10.4, 10.4):
        eng.queue("box", mat_trs((ox, oy + 4.9, oz + wz), scale=(20.0, 10.0, 0.5)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((ox, oy + 1.35, oz + wz + (0.28 if wz < 0 else -0.28)), scale=(19.8, 2.7, 0.14)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Right wall (X = +9.8) with door & bookshelf
    eng.queue("box", mat_trs((ox + 9.8, oy + 4.9, oz), scale=(0.5, 10.0, 21.5)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 9.52, oy + 1.35, oz), scale=(0.14, 2.7, 21.0)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 9.48, oy + 2.5, oz - 6.8), scale=(0.18, 5.0, 2.4)), color=(0.48, 0.30, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 8.85, oy + 2.6, oz + 2.5), scale=(1.2, 5.2, 4.6)), color=(0.56, 0.36, 0.20, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Left wall (X = -9.8) with 3 big daylight windows + outdoor courtyard trees!
    eng.queue("box", mat_trs((ox - 9.8, oy + 1.35, oz), scale=(0.5, 2.7, 21.5)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox - 9.8, oy + 8.6, oz), scale=(0.5, 2.8, 21.5)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for pz in (-9.6, -3.2, 3.2, 9.6):
        eng.queue("box", mat_trs((ox - 9.8, oy + 4.9, oz + pz), scale=(0.55, 4.9, 1.4)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox - 19.0, oy - 0.5, oz), scale=(18.0, 0.8, 28.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(4.0, 6.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    _draw_fable_tree_v9(eng, ox - 15.2, oz - 4.5, style="oak", scale=1.15)
    _draw_fable_tree_v9(eng, ox - 15.5, oz + 4.5, style="pine", scale=1.15)
    # 3 Warm diagonal sunlight volumetric godrays streaming from the left windows across the desks!
    for gz_ray in (-5.6, 0.4, 5.8):
        _draw_v9_godray(eng, (ox - 4.2, oy + 4.8, oz + gz_ray), (0.0, 12.0, 34.0), (4.6, 10.5), color=(1.0, 0.94, 0.74, 0.16), emissive=0.40)

    # Front chalkboard (Z = -10.0) & Back wall lockers + bulletin board + clock (Z = +10.0)
    cb_key = "lw_chalkboard_back" if backwards_mode else "lw_chalkboard_std"
    eng.queue("box", mat_trs((ox, oy + 4.9, oz - 10.0), scale=(9.6, 4.2, 0.18)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex[cb_key], spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Back wall colorful lockers & bulletin board (visible behind students when shooting from the front!)
    for i, lx in enumerate((-6.8, -4.6, -2.4, 2.4, 4.6, 6.8)):
        lcol = (0.34, 0.58, 0.82, 1.0) if (i % 2 == 0) else (0.28, 0.50, 0.74, 1.0)
        eng.queue("box", mat_trs((ox + lx, oy + 2.6, oz + 9.55), scale=(1.95, 5.1, 1.1)), color=lcol, mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((ox, oy + 5.6, oz + 10.02), scale=(6.4, 3.2, 0.18)), color=(0.74, 0.54, 0.34, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 5.6, oz + 9.90), scale=(5.8, 2.6, 0.14)), color=(0.24, 0.54, 0.42, 1.0), mat_mode=MaterialMode.FABRIC)
    eng.queue("box", mat_trs((ox, oy + 8.3, oz + 10.02), scale=(1.55, 1.55, 0.14)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_clock_face"], mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # 3x3 = 9 Student desks + clean backless stools (clear aisles at dx = -4.6, 0.0, +4.6; dz = -3.4, +0.6, +4.6)
    desk_top = (0.92, 0.78, 0.62, 1.0)
    desk_leg = (0.28, 0.30, 0.34, 1.0)
    t_wd = eng.tex.get("v6_wood_planks_v6") or eng.tex.get("lw_wood_floor")
    for dx in (-4.6, 0.0, 4.6):
        for dz in (-3.4, 0.6, 4.6):
            eng.queue("box", mat_trs((ox + dx, oy + 2.15, oz + dz), scale=(2.5, 0.18, 1.45)), color=desk_top, tex=t_wd, uv_scale=(1.2, 0.8), spec_str=0.26, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            for lx in (-1.06, 1.06):
                for lz in (-0.56, 0.56):
                    eng.queue("cyl", mat_trs((ox + dx + lx, oy + 1.08, oz + dz + lz), scale=(0.09, 2.15, 0.09)), color=desk_leg, mat_mode=MaterialMode.METAL)
            cz = dz + 1.18
            eng.queue("box", mat_trs((ox + dx, oy + 1.15, oz + cz), scale=(1.38, 0.14, 1.12)), color=desk_top, tex=t_wd, uv_scale=(0.8, 0.6), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            for slx in (-0.54, 0.54):
                for slz in (-0.42, 0.42):
                    eng.queue("cyl", mat_trs((ox + dx + slx, oy + 0.56, oz + cz + slz), scale=(0.07, 1.12, 0.07)), color=desk_leg, mat_mode=MaterialMode.METAL)

    return {
        "sun_dir": (-0.62, 0.64, 0.45),
        "sun_col": (1.14, 1.05, 0.92),
        "sky_amb": (0.52, 0.56, 0.64),
        "gnd_amb": (0.42, 0.38, 0.34),
        "fog_col": (0.92, 0.94, 0.96),
        "fog_density": 0.0007,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((ox - 3.5, oy + 8.4, oz - 2.0), (1.00, 0.96, 0.88), 24.0),
            ((ox + 3.5, oy + 8.4, oz + 3.0), (1.00, 0.95, 0.88), 24.0),
        ],
    }


def build_fable_dining_room_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_DINING_ORIGIN,
) -> dict:
    """SET 4: Cozy warm birthday dining room with backwards family portraits & 3-tier birthday cake."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    eng.queue("box", mat_trs((ox, oy - 0.25, oz), scale=(16.5, 0.5, 16.5)),
              color=(0.94, 0.86, 0.76, 1.0), tex=eng.tex["lw_wood_floor"], uv_scale=(3.5, 3.5), spec_str=0.28, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 9.2, oz), scale=(17.0, 0.5, 17.0)), color=(0.96, 0.94, 0.90, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 3 Cozy warm wallpaper walls + wood wainscot
    for pos, sc in (
        ((ox, oy + 4.6, oz - 7.8), (16.5, 9.4, 0.45)),
        ((ox - 8.0, oy + 4.6, oz), (0.45, 9.4, 16.5)),
        ((ox + 8.0, oy + 4.6, oz), (0.45, 9.4, 16.5)),
    ):
        eng.queue("box", mat_trs(pos, scale=sc), color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_wallpaper_warm"], uv_scale=(3.0, 2.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 1.25, oz - 7.52), scale=(16.0, 2.5, 0.14)), color=(0.54, 0.36, 0.22, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Backwards family portraits + "¡FELIZ CUMPLE!" banner + curtained window
    for px in (-3.2, 3.2):
        eng.queue("box", mat_trs((ox + px, oy + 5.2, oz - 7.48), scale=(2.2, 2.2, 0.14)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_backwards_portrait"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 7.5, oz - 7.45), scale=(7.6, 1.6, 0.14)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_banner_birthday"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Left window with red curtains
    eng.queue("box", mat_trs((ox - 7.72, oy + 5.0, oz - 1.0), scale=(0.14, 3.6, 3.6)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_window_glass"], spec_str=0.55, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for cz in (-3.0, 1.0):
        eng.queue("box", mat_trs((ox - 7.58, oy + 5.0, oz + cz), scale=(0.24, 4.1, 0.72)), color=(0.82, 0.24, 0.28, 1.0), mat_mode=MaterialMode.FABRIC)
    # Hanging warm pendant chandelier
    eng.queue("cyl", mat_trs((ox, oy + 8.1, oz - 0.8), scale=(0.10, 2.1, 0.10)), color=(0.28, 0.24, 0.20, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("cone", mat_trs((ox, oy + 7.0, oz - 0.8), scale=(1.8, 0.95, 1.8)), color=(0.98, 0.86, 0.56, 1.0), emissive=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Dining table with checkered cloth + 3-tier birthday cake with 5 glowing candles!
    eng.queue("box", mat_trs((ox, oy + 2.22, oz - 0.8), scale=(5.8, 0.26, 3.4)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_tablecloth"], uv_scale=(2.0, 1.2), mat_mode=MaterialMode.FABRIC)
    eng.queue("box", mat_trs((ox, oy + 1.80, oz - 0.8), scale=(5.86, 0.62, 3.46)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_tablecloth"], uv_scale=(2.0, 0.5), mat_mode=MaterialMode.FABRIC)
    for lx in (-2.5, 2.5):
        for lz in (-2.1, 0.5):
            eng.queue("box", mat_trs((ox + lx, oy + 1.05, oz + lz), scale=(0.26, 2.1, 0.26)), color=(0.48, 0.30, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 3-Tier Frosted Birthday Cake at (ox, 2.36, oz - 0.8) + festive berries & warm window sunbeam!
    eng.queue("cyl", mat_trs((ox, oy + 2.66, oz - 0.8), scale=(1.95, 0.62, 1.95)), color=(0.98, 0.88, 0.92, 1.0), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((ox, oy + 3.16, oz - 0.8), scale=(1.42, 0.50, 1.42)), color=(0.98, 0.62, 0.72, 1.0), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((ox, oy + 3.56, oz - 0.8), scale=(0.90, 0.36, 0.90)), color=(1.00, 0.96, 0.86, 1.0), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for k in range(8):
        ang = 2.0 * math.pi * k / 8.0
        eng.queue("sphere", mat_trs((ox + math.cos(ang) * 0.84, oy + 3.00, oz - 0.8 + math.sin(ang) * 0.84), scale=(0.18, 0.18, 0.18)),
                  color=(0.94, 0.18, 0.28, 1.0), spec_str=0.55, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for k in range(5):
        ang = 2.0 * math.pi * k / 5.0
        cx, cz = ox + math.cos(ang) * 0.32, oz - 0.8 + math.sin(ang) * 0.32
        eng.queue("cyl", mat_trs((cx, oy + 3.92, cz), scale=(0.08, 0.40, 0.08)), color=(0.30, 0.72, 0.98, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("sphere", mat_trs((cx, oy + 4.24, cz), scale=(0.16, 0.28, 0.16)),
                  color=(1.00, 0.86, 0.24, 1.0), emissive=1.55, unlit=True, mat_mode=MaterialMode.NEON)
    _draw_v9_godray(eng, (ox - 4.2, oy + 4.6, oz - 1.2), (0.0, 10.0, 32.0), (4.2, 9.2), color=(1.0, 0.92, 0.72, 0.14), emissive=0.38)

    return {
        "sun_dir": (-0.45, 0.72, 0.52),
        "sun_col": (1.06, 0.96, 0.82),
        "sky_amb": (0.48, 0.44, 0.42),
        "gnd_amb": (0.38, 0.32, 0.28),
        "fog_col": (0.44, 0.36, 0.30),
        "fog_density": 0.0008,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((ox, oy + 6.4, oz - 0.8), (1.12, 0.92, 0.66), 24.0),
            ((ox, oy + 4.4, oz + 2.8), (0.98, 0.90, 0.78), 20.0),
        ],
    }


def build_fable_plaza_emporium_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_PLAZA_ORIGIN,
    dawn: bool = False,
) -> dict:
    """SET 5: Tight vertical 9:16 Town Plaza with Reverse Clock Tower, Mayor's Helmet Shop & Pine Mountain."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    # Wide grass + tight cobblestone civic square
    eng.queue("box", mat_trs((ox, oy - 0.50, oz - 16.0), scale=(110.0, 1.0, 120.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(18.0, 18.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 0.03, oz - 6.0), scale=(26.0, 0.08, 40.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_cobble"], uv_scale=(7.0, 11.0), spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Classical Town Hall + Reverse Clock Tower anchored close at Z = -24.0 (fills 9:16 top-to-bottom!)
    hm = mat_trs((ox, oy, oz - 24.0))
    t_st = eng.tex.get("fw_stone_ashlar")
    t_shg = eng.tex.get("fw_roof_shingles")
    stone, trim, roof = (0.96, 0.94, 0.90, 1.0), (0.84, 0.80, 0.74, 1.0), (0.28, 0.36, 0.50, 1.0)
    eng.queue("box", hm @ mat_trs((0.0, 0.45, 4.6), scale=(18.0, 0.90, 4.0)), color=trim, tex=t_st, uv_scale=(4.0, 0.5), spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 5.8, 0.0), scale=(21.0, 11.6, 9.5)), color=stone, tex=t_st, uv_scale=(4.8, 2.8), spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 11.9, 0.0), scale=(22.4, 0.9, 10.6)), color=roof, tex=t_shg, uv_scale=(5.0, 1.0), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for cx in (-7.2, -3.8, -1.5, 1.5, 3.8, 7.2):
        eng.queue("cyl", hm @ mat_trs((cx, 5.6, 5.4), scale=(0.46, 10.2, 0.46)), color=stone, tex=t_st, uv_scale=(1.0, 3.0), spec_str=0.24, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 11.2, 5.4), scale=(16.8, 0.85, 2.4)), color=stone, tex=t_st, uv_scale=(4.2, 0.4), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 2.8, 4.82), scale=(3.4, 4.6, 0.24)), color=(0.48, 0.32, 0.20, 1.0), tex=eng.tex.get("v6_wood_planks_v6"), uv_scale=(1.4, 1.8), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Clock Tower with BLANK dial (animated reverse hands drawn in draw_fable_plaza_dynamic!)
    eng.queue("box", hm @ mat_trs((0.0, 16.0, 0.6), scale=(6.2, 7.8, 6.2)), color=stone, tex=t_st, uv_scale=(1.8, 2.2), spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 16.4, 3.74), scale=(4.4, 4.4, 0.14)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_clock_dial_blank"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", hm @ mat_trs((0.0, 20.3, 0.6), scale=(7.0, 0.8, 7.0)), color=roof, tex=t_shg, uv_scale=(2.2, 0.8), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", hm @ mat_trs((0.0, 22.0, 0.6), scale=(1.0, 1.6, 1.0)), color=(0.96, 0.78, 0.22, 1.0), spec_str=0.90, mat_mode=MaterialMode.METAL)
    eng.queue("box", hm @ mat_trs((0.0, 23.6, 0.6), scale=(4.0, 1.2, 4.0)), color=roof, tex=t_shg, uv_scale=(1.4, 0.8), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Left-side shop: "CASCOS DON AURELIO" Emporium with helmet display shelf & awnings!
    sm = mat_trs((ox - 11.8, oy, oz - 2.5), (0.0, 90.0, 0.0))
    eng.queue("box", sm @ mat_trs((0.0, 4.8, 0.0), scale=(11.0, 9.6, 7.6)), color=(0.28, 0.36, 0.58, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", sm @ mat_trs((0.0, 9.8, 0.0), scale=(11.8, 0.7, 8.4)), color=(0.86, 0.68, 0.22, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("box", sm @ mat_trs((0.0, 6.9, 3.92), scale=(9.6, 2.2, 0.18)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_sign_mayor_shop"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", sm @ mat_trs((0.0, 4.5, 4.85), (18.0, 0.0, 0.0), scale=(10.0, 0.18, 2.4)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_awning_blue"], uv_scale=(2.2, 1.0), mat_mode=MaterialMode.FABRIC)
    # Outdoor helmet showcase counter with gleaming display helmets!
    eng.queue("box", sm @ mat_trs((0.0, 1.15, 4.65), scale=(7.6, 2.3, 1.5)), color=(0.56, 0.38, 0.22, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for hx in (-2.6, -1.3, 0.0, 1.3, 2.6):
        eng.queue("sphere", sm @ mat_trs((hx, 2.75, 4.65), scale=(0.82, 0.78, 0.82)), color=(0.94, 0.76, 0.22, 1.0) if hx == 0.0 else (0.28, 0.68, 0.96, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
        eng.queue("box", sm @ mat_trs((hx, 2.75, 4.65), scale=(1.35, 0.10, 0.10)), color=(0.88, 0.90, 0.94, 1.0), mat_mode=MaterialMode.METAL)

    # Right-side colorful town building + off-center fountain (leaves center open!)
    _draw_suburban_house_v9(eng, ox + 13.8, oz - 2.0, -90.0, (0.98, 0.84, 0.64, 1.0), (0.74, 0.34, 0.24, 1.0), with_porch=False)
    eng.queue("cyl", mat_trs((ox + 7.2, oy + 0.45, oz - 11.2), scale=(2.8, 0.85, 2.8)), color=(0.86, 0.84, 0.80, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((ox + 7.2, oy + 0.82, oz - 11.2), scale=(2.3, 0.22, 2.3)), color=(0.30, 0.74, 0.96, 1.0), spec_str=0.85, mat_mode=MaterialMode.GLASS_JELLY)

    # Framing lampposts, festive bunting overhead & Northern Pine Mountain behind Town Hall!
    for lx, lz in ((-8.6, 4.0), (8.6, 4.0), (-8.6, -13.5), (8.6, -13.5)):
        _draw_lamppost_v86(eng, ox + lx, oz + lz, lit=False)
    for tx, tz, sc in ((-14.0, -18.0, 1.3), (14.0, -18.0, 1.3), (-16.5, -34.0, 1.8), (16.5, -34.0, 1.8), (-6.0, -37.0, 1.7), (6.0, -37.0, 1.7)):
        _draw_fable_tree_v9(eng, ox + tx, oz + tz, style="pine", scale=sc)
    eng.queue("sphere", mat_trs((ox, oy - 5.0, oz - 48.0), scale=(56.0, 34.0, 24.0)), color=(0.24, 0.54, 0.28, 1.0), tex=eng.tex.get("fw_foliage_stud"), uv_scale=(6.0, 4.0), spec_str=0.06, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    if dawn:
        _draw_v9_godray(eng, (ox - 6.5, oy + 18.0, oz - 28.0), (0.0, 10.0, -28.0), (11.0, 28.0), color=(1.0, 0.84, 0.52, 0.20), emissive=0.52)
        _draw_v9_godray(eng, (ox + 7.5, oy + 16.5, oz - 26.0), (0.0, -8.0, -24.0), (10.0, 26.0), color=(1.0, 0.86, 0.56, 0.18), emissive=0.48)

    if dawn:
        return {
            "sun_dir": (0.58, 0.44, 0.68),
            "sun_col": (1.22, 0.98, 0.74),
            "sky_amb": (0.54, 0.50, 0.58),
            "gnd_amb": (0.40, 0.34, 0.30),
            "fog_col": (0.96, 0.84, 0.74),
            "fog_density": 0.0014,
            "sky_key": "sky_sunset",
            "pt_lights": [
                ((ox, oy + 10.0, oz - 4.0), (1.06, 0.92, 0.74), 32.0),
                ((ox, oy + 18.0, oz - 26.0), (1.04, 0.94, 0.78), 42.0),
            ],
        }
    return {
        "sun_dir": (0.36, 0.80, 0.48),
        "sun_col": (1.14, 1.06, 0.94),
        "sky_amb": (0.48, 0.54, 0.66),
        "gnd_amb": (0.36, 0.34, 0.30),
        "fog_col": (0.86, 0.92, 0.99),
        "fog_density": 0.0014,
        "sky_key": "sky_harbor",
        "pt_lights": [((ox, oy + 10.0, oz - 4.0), (1.0, 0.96, 0.88), 30.0)],
    }


def draw_fable_plaza_dynamic(eng, t: float, origin: Tuple[float, float, float] = FABLE_PLAZA_ORIGIN, reverse_clock: bool = True) -> None:
    """Animate the Town Hall clock hands turning COUNTER-CLOCKWISE (or normal after liberation!)."""
    ox, oy, oz = origin
    cx, cy, cz = ox, oy + 16.4, oz - 20.16
    sgn = 1.0 if reverse_clock else -1.0  # +Z rotation looks counter-clockwise from +Z!
    ang_m = sgn * t * 38.0
    ang_h = sgn * t * 6.0 + 45.0
    eng.queue("box", mat_trs((cx, cy, cz), (0.0, 0.0, ang_m)) @ mat_trs((0.0, 0.68, 0.0), scale=(0.14, 1.48, 0.08)),
              color=(0.10, 0.12, 0.16, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((cx, cy, cz + 0.04), (0.0, 0.0, ang_h)) @ mat_trs((0.0, 0.46, 0.0), scale=(0.20, 1.02, 0.08)),
              color=(0.10, 0.12, 0.16, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("sphere", mat_trs((cx, cy, cz + 0.06), scale=(0.30, 0.30, 0.14)), color=(0.92, 0.72, 0.22, 1.0), mat_mode=MaterialMode.METAL)


def build_fable_bedroom_and_lawn_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_BEDROOM_ORIGIN,
    lawn_mode: bool = False,
) -> dict:
    """SET 6: Cozy 2nd-floor night bedroom with moonlit pine window + dawn front lawn with 2 giant 3.8u backwards footprints!"""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    # --- SUB-SET 6A: Kiro's 2nd-floor night bedroom (center = ox, oy, oz) ---
    eng.queue("box", mat_trs((ox, oy - 0.25, oz), scale=(14.0, 0.5, 14.0)),
              color=(0.88, 0.78, 0.68, 1.0), tex=eng.tex["lw_wood_floor"], uv_scale=(3.0, 3.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 8.6, oz), scale=(14.4, 0.5, 14.4)), color=(0.56, 0.40, 0.26, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Left & Right bedroom walls
    for sx in (-6.8, 6.8):
        eng.queue("box", mat_trs((ox + sx, oy + 4.3, oz), scale=(0.45, 8.8, 14.0)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_bedroom_wood"], uv_scale=(2.5, 2.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Back wall (Z = oz - 6.6) with HUGE open window opening (X in [-3.1..+3.1], Y in [2.6..6.8])!
    eng.queue("box", mat_trs((ox, oy + 1.3, oz - 6.6), scale=(14.0, 2.6, 0.45)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_bedroom_wood"], uv_scale=(2.5, 0.7), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 7.7, oz - 6.6), scale=(14.0, 2.0, 0.45)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_bedroom_wood"], uv_scale=(2.5, 0.6), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for wx in (-5.0, 5.0):
        eng.queue("box", mat_trs((ox + wx, oy + 4.7, oz - 6.6), scale=(3.8, 4.3, 0.45)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_bedroom_wood"], uv_scale=(0.8, 1.2), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Window muntin frame + sill
    eng.queue("box", mat_trs((ox, oy + 2.62, oz - 6.32), scale=(6.6, 0.24, 0.56)), color=(0.94, 0.92, 0.88, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 4.7, oz - 6.55), scale=(0.14, 4.2, 0.16)), color=(0.94, 0.92, 0.88, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 4.7, oz - 6.55), scale=(6.2, 0.14, 0.16)), color=(0.94, 0.92, 0.88, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Bed with red-navy quilt, pillow & bedside warm glowing lamp
    eng.queue("box", mat_trs((ox - 4.1, oy + 0.85, oz - 0.8), scale=(3.4, 1.2, 5.2)), color=(0.48, 0.30, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox - 4.1, oy + 1.55, oz - 0.4), scale=(3.2, 0.42, 4.2)), color=(0.76, 0.22, 0.24, 1.0), mat_mode=MaterialMode.FABRIC)
    eng.queue("box", mat_trs((ox - 4.1, oy + 1.72, oz - 2.6), scale=(2.4, 0.38, 1.1)), color=(0.96, 0.96, 0.98, 1.0), mat_mode=MaterialMode.FABRIC)
    # Nightstand + glowing lamp (right side)
    eng.queue("box", mat_trs((ox + 4.2, oy + 1.15, oz - 4.4), scale=(1.8, 2.3, 1.8)), color=(0.46, 0.28, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((ox + 4.2, oy + 2.65, oz - 4.4), scale=(0.24, 0.72, 0.24)), color=(0.82, 0.66, 0.26, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("cone", mat_trs((ox + 4.2, oy + 3.25, oz - 4.4), scale=(1.1, 0.85, 1.1)),
              color=(1.00, 0.90, 0.62, 1.0), emissive=1.15, unlit=True, mat_mode=MaterialMode.NEON)
    # Moving cardboard box on floor
    eng.queue("box", mat_trs((ox + 4.4, oy + 0.78, oz + 0.8), (0.0, -18.0, 0.0), scale=(1.55, 1.55, 1.55)), color=(0.76, 0.58, 0.38, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Moonlit pine trees & giant full moon OUTSIDE the bedroom window + cool silver moonbeam godray!
    for tx, tz, sc in ((-7.0, -21.0, 1.9), (7.5, -21.0, 1.8), (-1.5, -25.0, 2.0), (4.0, -24.0, 1.7)):
        _draw_fable_tree_v9(eng, ox + tx, oz + tz, style="pine", scale=sc, y0=-6.5)
    eng.queue("sphere", mat_trs((ox - 3.6, oy + 11.8, oz - 34.0), scale=(6.6, 6.6, 6.6)),
              color=(0.98, 0.96, 0.86, 1.0), emissive=1.45, unlit=True, mat_mode=MaterialMode.NEON)
    if not lawn_mode:
        _draw_v9_godray(eng, (ox - 0.8, oy + 4.4, oz - 4.4), (-22.0, 10.0, 24.0), (5.2, 9.6), color=(0.74, 0.86, 1.00, 0.18), emissive=0.46)

    # --- SUB-SET 6B: Dawn Front Yard with 2 COLOSSAL BACKWARDS FOOTPRINTS (z + 36.0) ---
    lz = oz + FABLE_LAWN_OFFSET_Z
    eng.queue("box", mat_trs((ox, oy - 0.50, lz), scale=(44.0, 1.0, 44.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(9.0, 9.0), spec_str=0.08, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Porch edge on south (+Z) & White picket fence + pines on north (-Z = forest direction!)
    t_wd = eng.tex.get("v6_wood_planks_v6") or eng.tex.get("lw_wood_floor")
    eng.queue("box", mat_trs((ox, oy + 0.55, lz + 9.2), scale=(14.0, 1.1, 3.6)), color=(0.84, 0.68, 0.52, 1.0), tex=t_wd, uv_scale=(3.5, 1.2), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 0.25, lz + 6.8), scale=(4.2, 0.50, 1.4)), color=(0.88, 0.72, 0.56, 1.0), tex=t_wd, uv_scale=(1.4, 0.6), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    _draw_picket_fence_segment(eng, ox - 12.0, lz - 6.8, ox + 12.0, lz - 6.8)
    for tx, tz, sc in ((-7.8, -11.5, 1.35), (-1.5, -13.0, 1.55), (5.8, -12.0, 1.45), (10.2, -10.5, 1.30)):
        _draw_fable_tree_v9(eng, ox + tx, lz + tz, style="pine", scale=sc)
    if lawn_mode:
        _draw_v9_godray(eng, (ox + 1.5, oy + 5.8, lz - 2.5), (0.0, 18.0, -28.0), (6.4, 13.0), color=(1.0, 0.90, 0.68, 0.14), emissive=0.38)
    # TWO MASSIVE SUNKEN MUDDY FOOTPRINTS (3.8u long each) WITH 5 BIG TOES POINTING NORTH (-Z toward forest!)
    mud = (0.34, 0.22, 0.14, 1.0)
    rim = (0.46, 0.32, 0.20, 1.0)
    for fx, fz, fyaw in ((ox - 1.95, lz + 0.4, -7.0), (ox + 1.95, lz - 1.5, 8.0)):
        fm = mat_trs((fx, oy + 0.05, fz), (0.0, fyaw, 0.0))
        # Muddy displaced outer earth rim + recessed dark sole (heel at +Z, forefoot at -Z)
        eng.queue("cyl", fm @ mat_trs((0.0, 0.02, 0.65), scale=(1.55, 0.14, 1.75)), color=rim, tex=eng.tex["fw_mud_dirt"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("cyl", fm @ mat_trs((0.0, 0.04, 0.65), scale=(1.22, 0.12, 1.42)), color=mud, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("cyl", fm @ mat_trs((0.0, 0.02, -0.58), scale=(2.02, 0.14, 1.92)), color=rim, tex=eng.tex["fw_mud_dirt"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("cyl", fm @ mat_trs((0.0, 0.04, -0.58), scale=(1.68, 0.12, 1.56)), color=mud, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        # 5 Deep toe impressions clearly pointing NORTH (-Z toward fence & forest!)
        toes = [(-0.68, -1.78, 0.56), (-0.28, -1.96, 0.42), (0.08, -1.94, 0.38), (0.42, -1.84, 0.34), (0.72, -1.68, 0.30)]
        for tx_o, tz_o, tr in toes:
            eng.queue("cyl", fm @ mat_trs((tx_o, 0.04, tz_o), scale=(tr * 1.22, 0.14, tr * 1.32)), color=rim, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("cyl", fm @ mat_trs((tx_o, 0.06, tz_o), scale=(tr, 0.12, tr * 1.12)), color=mud, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    if lawn_mode:
        return {
            "sun_dir": (0.48, 0.68, 0.55),
            "sun_col": (1.16, 1.06, 0.90),
            "sky_amb": (0.50, 0.56, 0.66),
            "gnd_amb": (0.36, 0.34, 0.30),
            "fog_col": (0.88, 0.93, 0.98),
            "fog_density": 0.0014,
            "sky_key": "sky_harbor",
            "pt_lights": [((ox, oy + 8.0, lz + 1.0), (1.02, 0.96, 0.86), 24.0)],
        }
    return {
        "sun_dir": (-0.25, 0.45, -0.86),
        "sun_col": (0.42, 0.54, 0.82),
        "sky_amb": (0.24, 0.28, 0.44),
        "gnd_amb": (0.18, 0.18, 0.24),
        "fog_col": (0.08, 0.11, 0.22),
        "fog_density": 0.0038,
        "sky_key": "sky_coliseo",
        "pt_lights": [
            ((ox + 4.2, oy + 3.4, oz - 4.4), (1.16, 0.86, 0.48), 22.0),
            ((ox, oy + 5.2, oz + 2.2), (0.68, 0.76, 0.96), 18.0),
        ],
    }


def build_fable_bakery_corner_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_BAKERY_ORIGIN,
) -> dict:
    """SET 7: Warm golden-hour neighborhood bakery corner ('PANADERÍA DON TOMÁS')."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    eng.queue("box", mat_trs((ox, oy - 0.50, oz), scale=(96.0, 1.0, 96.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(16.0, 16.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Cobblestone bakery plaza & corner street
    eng.queue("box", mat_trs((ox, oy + 0.03, oz), scale=(26.0, 0.08, 44.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_cobble"], uv_scale=(7.0, 11.0), spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Terracotta Brick Bakery Building right behind Don Tomás (Z = -9.5)
    bm = mat_trs((ox, oy, oz - 9.5))
    eng.queue("box", bm @ mat_trs((0.0, 5.2, 0.0), scale=(15.0, 10.4, 8.6)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_brick"], uv_scale=(3.0, 2.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", bm @ mat_trs((0.0, 10.7, 0.0), scale=(15.8, 0.8, 9.4)), color=(0.38, 0.24, 0.20, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", bm @ mat_trs((0.0, 6.8, 4.42), scale=(10.4, 2.3, 0.18)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_sign_bakery"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", bm @ mat_trs((0.0, 4.55, 5.45), (18.0, 0.0, 0.0), scale=(12.0, 0.18, 2.6)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_awning_red"], uv_scale=(2.6, 1.0), mat_mode=MaterialMode.FABRIC)
    # Warm glowing display window + wooden door + outdoor bread rack!
    eng.queue("box", bm @ mat_trs((-3.2, 2.55, 4.38), scale=(4.6, 2.8, 0.18)),
              color=(1.00, 0.88, 0.58, 1.0), emissive=0.55, unlit=True, mat_mode=MaterialMode.NEON)
    eng.queue("box", bm @ mat_trs((3.6, 2.1, 4.38), scale=(2.2, 4.0, 0.18)), color=(0.44, 0.24, 0.14, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Outdoor bread rack with sculpted golden conchas & warm golden-hour godrays!
    t_wd = eng.tex.get("v6_wood_planks_v6") or eng.tex.get("lw_wood_floor")
    eng.queue("box", bm @ mat_trs((-3.2, 1.15, 5.25), scale=(4.2, 2.2, 1.3)), color=(0.82, 0.62, 0.44, 1.0), tex=t_wd, uv_scale=(1.6, 1.2), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for bx in (-4.4, -3.5, -2.6, -1.8):
        eng.queue("sphere", bm @ mat_trs((bx, 2.48, 5.25), scale=(0.66, 0.42, 0.66)), color=(0.94, 0.68, 0.32, 1.0), spec_str=0.28, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Flanking neighborhood house + streetlamp + warm autumn trees + amber sunset shafts!
    _draw_suburban_house_v9(eng, ox - 12.6, oz + 2.5, 90.0, (0.98, 0.88, 0.66, 1.0), (0.68, 0.32, 0.22, 1.0), with_porch=False)
    _draw_suburban_house_v9(eng, ox + 12.6, oz + 2.5, -90.0, (0.78, 0.88, 0.82, 1.0), (0.28, 0.46, 0.38, 1.0), with_porch=False)
    _draw_lamppost_v86(eng, ox + 6.4, oz - 2.0, lit=True)
    _draw_fable_tree_v9(eng, ox - 7.6, oz - 3.5, style="oak", scale=1.10)
    _draw_fable_tree_v9(eng, ox + 7.8, oz + 7.0, style="pine", scale=1.15)
    _draw_v9_godray(eng, (ox - 2.5, oy + 7.5, oz - 1.5), (0.0, 18.0, 32.0), (7.5, 16.0), color=(1.0, 0.76, 0.42, 0.18), emissive=0.48)
    _draw_v9_godray(eng, (ox + 3.2, oy + 6.8, oz + 2.2), (0.0, 14.0, 30.0), (6.5, 14.5), color=(1.0, 0.78, 0.46, 0.14), emissive=0.42)

    return {
        "sun_dir": (-0.68, 0.34, 0.64),
        "sun_col": (1.24, 0.86, 0.54),
        "sky_amb": (0.50, 0.42, 0.48),
        "gnd_amb": (0.38, 0.30, 0.26),
        "fog_col": (0.94, 0.72, 0.56),
        "fog_density": 0.0018,
        "sky_key": "sky_sunset",
        "pt_lights": [
            ((ox - 3.2, oy + 3.4, oz - 4.0), (1.14, 0.88, 0.52), 24.0),
            ((ox + 6.4, oy + 7.2, oz - 2.0), (1.06, 0.84, 0.50), 22.0),
        ],
    }


def build_fable_forest_gate_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_GATE_ORIGIN,
) -> dict:
    """SET 8: Moonlit northern forest border with wrought-iron barred gate, stone pillars & mist."""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    eng.queue("box", mat_trs((ox, oy - 0.50, oz), scale=(110.0, 1.0, 110.0)),
              color=(0.72, 0.80, 0.72, 1.0), tex=eng.tex["lw_grass"], uv_scale=(18.0, 18.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Dirt forest path running straight through the gate into the dark pines (-Z)
    eng.queue("box", mat_trs((ox, oy + 0.02, oz - 6.0), scale=(6.2, 0.06, 60.0)),
              color=(0.86, 0.82, 0.78, 1.0), tex=eng.tex["fw_mud_dirt"], uv_scale=(2.0, 14.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Heavy mossy stone pillars + wrought-iron barred fence & closed double gate at Z = oz - 2.0
    gz = oz - 2.0
    t_st = eng.tex.get("fw_stone_ashlar")
    stone_d = (0.58, 0.60, 0.62, 1.0)
    iron = (0.14, 0.16, 0.20, 1.0)
    for px in (-4.2, 4.2, -11.5, 11.5):
        eng.queue("box", mat_trs((ox + px, oy + 3.2, gz), scale=(1.5, 6.4, 1.5)), color=stone_d, tex=t_st, uv_scale=(1.0, 2.4), spec_str=0.20, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((ox + px, oy + 6.6, gz), scale=(1.85, 0.48, 1.85)), color=(0.66, 0.68, 0.70, 1.0), tex=t_st, uv_scale=(1.0, 0.4), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Tall iron gate bars + crossbars + weathered wooden warning sign
    for gx in np.linspace(-10.8, 10.8, 25):
        if abs(gx - 4.2) < 0.7 or abs(gx + 4.2) < 0.7:
            continue
        eng.queue("cyl", mat_trs((ox + float(gx), oy + 2.9, gz), scale=(0.14, 5.8, 0.14)), color=iron, mat_mode=MaterialMode.METAL)
        eng.queue("cone", mat_trs((ox + float(gx), oy + 6.05, gz), scale=(0.24, 0.55, 0.24)), color=iron, mat_mode=MaterialMode.METAL)
    for hy in (1.2, 4.8):
        eng.queue("box", mat_trs((ox, oy + hy, gz), scale=(22.4, 0.22, 0.22)), color=iron, mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((ox, oy + 7.8, gz), scale=(9.6, 0.36, 0.36)), color=iron, mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((ox, oy + 7.8, gz + 0.22), scale=(5.8, 2.1, 0.16)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["fw_sign_forest_gate"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Warm lantern globes atop gate pillars
    for px in (-4.2, 4.2):
        eng.queue("box", mat_trs((ox + px, oy + 7.35, gz), scale=(0.68, 0.88, 0.68)),
                  color=(1.00, 0.86, 0.48, 1.0), emissive=1.45, unlit=True, mat_mode=MaterialMode.NEON)
    # Dense towering dark pine wall behind the gate & moon overhead
    for tx, tz, sc in (
        (-7.2, -9.0, 1.85), (7.2, -9.0, 1.90), (-12.5, -15.0, 2.1), (12.5, -15.0, 2.0),
        (-5.5, -18.0, 2.2), (5.5, -18.0, 2.15), (-9.2, -26.0, 2.3), (9.2, -26.0, 2.3),
        (-2.8, -32.0, 2.4), (3.6, -30.0, 2.2), (-9.5, 6.0, 1.55), (9.5, 6.0, 1.55),
    ):
        _draw_fable_tree_v9(eng, ox + tx, oz + tz, style="pine", scale=sc)
    eng.queue("sphere", mat_trs((ox - 6.0, oy + 26.0, oz - 56.0), scale=(10.5, 10.5, 10.5)),
              color=(0.98, 0.96, 0.86, 1.0), emissive=1.50, unlit=True, mat_mode=MaterialMode.NEON)
    # Silvery volumetric moonlight shafts filtering across the forest border!
    _draw_v9_godray(eng, (ox - 1.5, oy + 9.5, oz - 6.5), (0.0, 12.0, 24.0), (7.0, 18.0), color=(0.72, 0.84, 1.00, 0.16), emissive=0.44)
    _draw_v9_godray(eng, (ox + 2.8, oy + 8.8, oz - 14.0), (0.0, -10.0, 22.0), (8.0, 18.0), color=(0.70, 0.82, 1.00, 0.14), emissive=0.40)

    return {
        "sun_dir": (-0.24, 0.50, -0.82),
        "sun_col": (0.44, 0.56, 0.84),
        "sky_amb": (0.22, 0.28, 0.46),
        "gnd_amb": (0.16, 0.18, 0.26),
        "fog_col": (0.10, 0.16, 0.28),
        "fog_density": 0.0055,
        "sky_key": "sky_coliseo",
        "pt_lights": [
            ((ox - 4.2, oy + 7.2, gz + 1.0), (1.14, 0.88, 0.48), 28.0),
            ((ox + 4.2, oy + 7.2, gz + 1.0), (1.14, 0.88, 0.48), 28.0),
            ((ox, oy + 4.5, oz - 10.0), (0.64, 0.80, 1.08), 26.0),
        ],
    }


def build_fable_giant_clearing_static(
    eng,
    origin: Tuple[float, float, float] = FABLE_CLEARING_ORIGIN,
) -> dict:
    """SET 9: Monumental moonlit forest clearing (45u+ vertical clearance) + Giant Campfire Sanctuary!"""
    register_fable_world_textures_v9(eng)
    ox, oy, oz = origin

    # Vast moonlit mossy clearing ground
    eng.queue("box", mat_trs((ox, oy - 0.50, oz - 12.0), scale=(150.0, 1.0, 150.0)),
              color=(0.74, 0.86, 0.72, 1.0), tex=eng.tex["lw_grass"], uv_scale=(24.0, 24.0), spec_str=0.08, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Dirt clearing ring + mossy boulders
    eng.queue("cyl", mat_trs((ox, oy + 0.03, oz - 10.0), scale=(26.0, 0.08, 26.0)),
              color=(0.76, 0.74, 0.68, 1.0), tex=eng.tex["fw_mud_dirt"], uv_scale=(5.0, 5.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Perimeter ring of towering 16-24u forest pines leaving huge open sky for the 35u Giant!
    ring_pts = [
        (-22.0, -8.0, 2.2), (22.0, -8.0, 2.2), (-25.0, -22.0, 2.5), (25.0, -22.0, 2.5),
        (-19.0, -36.0, 2.8), (19.0, -36.0, 2.8), (-9.0, -44.0, 2.6), (9.0, -44.0, 2.6),
        (0.0, -48.0, 2.5), (-18.0, 8.0, 1.9), (18.0, 8.0, 1.9),
    ]
    t_st = eng.tex.get("fw_stone_ashlar")
    t_brk = eng.tex.get("fw_bark_grain")
    for tx, tz, sc in ring_pts:
        _draw_fable_tree_v9(eng, ox + tx, oz + tz, style="pine", scale=sc)
    for rx, rz, rs in ((-13.5, -14.0, 3.2), (16.5, -9.0, 2.8), (-11.0, -26.0, 3.8)):
        eng.queue("sphere", mat_trs((ox + rx, oy + rs * 0.35, oz + rz), scale=(rs * 1.4, rs * 0.85, rs * 1.2)),
                  color=(0.50, 0.54, 0.52, 1.0), tex=t_st, uv_scale=(2.0, 1.4), spec_str=0.18, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # GIANT COZY STONE-RINGED CAMPFIRE SANCTUARY at (ox + 9.2, 0, oz - 16.5) where Don Tomás bakes giant bread!
    fx, fz = ox + 9.2, oz - 16.5
    for k in range(10):
        a = 2.0 * math.pi * k / 10.0
        eng.queue("sphere", mat_trs((fx + math.cos(a) * 1.85, oy + 0.42, fz + math.sin(a) * 1.85), scale=(1.15, 0.85, 1.15)),
                  color=(0.56, 0.56, 0.58, 1.0), tex=t_st, uv_scale=(1.2, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Crossed campfire logs & glowing ember core
    eng.queue("cyl", mat_trs((fx, oy + 0.45, fz), (0.0, 28.0, 82.0), scale=(0.48, 3.2, 0.48)), color=(0.44, 0.28, 0.18, 1.0), tex=t_brk, uv_scale=(1.0, 2.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((fx, oy + 0.52, fz), (0.0, -34.0, 82.0), scale=(0.48, 3.2, 0.48)), color=(0.42, 0.26, 0.16, 1.0), tex=t_brk, uv_scale=(1.0, 2.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((fx, oy + 0.65, fz), scale=(1.55, 0.95, 1.55)),
              color=(1.00, 0.52, 0.14, 1.0), emissive=1.55, unlit=True, mat_mode=MaterialMode.NEON)
    # Giant timber log bench & rustic baking table with GIANT golden loaves beside campfire!
    eng.queue("cyl", mat_trs((fx + 3.6, oy + 0.72, fz - 1.2), (90.0, 14.0, 0.0), scale=(1.45, 5.4, 1.45)),
              color=(0.52, 0.34, 0.20, 1.0), tex=t_brk, uv_scale=(1.5, 2.5), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((fx - 1.2, oy + 1.15, fz - 4.0), scale=(4.4, 2.3, 2.2)),
              color=(0.74, 0.54, 0.38, 1.0), tex=eng.tex.get("v6_wood_planks_v6"), uv_scale=(2.0, 1.2), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Giant golden sweet breads (conchas!) resting on the rustic table
    for bx, bs in ((-2.4, 1.45), (-0.8, 1.65), (0.8, 1.35)):
        eng.queue("sphere", mat_trs((fx + bx, oy + 2.55, fz - 4.0), scale=(bs, bs * 0.62, bs)),
                  color=(0.94, 0.68, 0.32, 1.0), spec_str=0.26, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Luminous Giant Full Moon + towering cathedral moonbeams descending onto the 35u Giant!
    eng.queue("sphere", mat_trs((ox - 10.0, oy + 42.0, oz - 68.0), scale=(14.0, 14.0, 14.0)),
              color=(0.99, 0.97, 0.88, 1.0), emissive=1.50, unlit=True, mat_mode=MaterialMode.NEON)
    _draw_v9_godray(eng, (ox - 4.5, oy + 22.0, oz - 18.0), (0.0, 16.0, 22.0), (12.0, 38.0), color=(0.74, 0.86, 1.00, 0.16), emissive=0.45)
    _draw_v9_godray(eng, (ox + 5.5, oy + 20.0, oz - 22.0), (0.0, -14.0, 20.0), (11.0, 36.0), color=(0.72, 0.84, 1.00, 0.13), emissive=0.40)

    return {
        "sun_dir": (-0.28, 0.56, -0.78),
        "sun_col": (0.48, 0.58, 0.86),
        "sky_amb": (0.26, 0.32, 0.50),
        "gnd_amb": (0.18, 0.20, 0.28),
        "fog_col": (0.09, 0.14, 0.26),
        "fog_density": 0.0028,
        "sky_key": "sky_coliseo",
        # 3 GPU point lights (u_pt_pos[3]): warm campfire + giant face moon rim + hero ground fill!
        "pt_lights": [
            ((fx, oy + 3.4, fz), (1.32, 0.82, 0.38), 36.0),
            ((ox, oy + 26.0, oz - 6.0), (0.94, 0.94, 1.08), 44.0),
            ((ox - 2.0, oy + 4.8, oz - 2.0), (1.02, 0.86, 0.64), 30.0),
        ],
    }


def draw_fable_campfire_flames(eng, t: float, origin: Tuple[float, float, float] = FABLE_CLEARING_ORIGIN) -> None:
    """Animated stylized dancing flames over the giant forest campfire."""
    ox, oy, oz = origin
    fx, fz = ox + 9.2, oz - 16.5
    for k, (dx, dz, h0, col) in enumerate((
        (0.0, 0.0, 2.1, (1.00, 0.66, 0.16, 1.0)),
        (-0.48, 0.32, 1.45, (1.00, 0.42, 0.12, 1.0)),
        (0.46, -0.28, 1.55, (1.00, 0.84, 0.26, 1.0)),
    )):
        fl = 1.0 + 0.22 * math.sin(t * 11.5 + k * 2.1)
        sway = math.sin(t * 7.5 + k * 1.7) * 0.14
        eng.queue("cone", mat_trs((fx + dx + sway, oy + 0.85 + 0.42 * h0 * fl, fz + dz), scale=(0.86, h0 * fl, 0.86)),
                  color=col, emissive=1.65, unlit=True, mat_mode=MaterialMode.NEON)


# ---------------------------------------------------------------------------
# 4. STANDALONE GPU HEADLESS SMOKE TEST
# ---------------------------------------------------------------------------
def _run_smoke_test() -> None:
    t0 = time.perf_counter()
    from render_demo_v6 import DemoV6Engine

    eng = DemoV6Engine(540, 960, shadow_size=1024)
    results = {}
    try:
        register_fable_world_textures_v9(eng, load_female_hairs=False)
        tests = [
            ("suburban_day",    lambda: build_fable_suburban_street_static(eng, night=False), (4.2, 4.4, 15.0),  (0.0, 3.0, -8.0),   2, False),
            ("suburban_night",  lambda: build_fable_suburban_street_static(eng, night=True),  (4.2, 4.4, 15.0),  (0.0, 3.0, -8.0),   0, True),
            ("school_bus",      lambda: build_fable_school_bus_road_static(eng),              (132.5, 4.0, 12.0),(130.0, 2.8, 0.0), 2, False),
            ("classroom_front", lambda: build_fable_front_classroom_static(eng),              (256.0, 4.4, -7.8),(260.5, 2.6, 2.5), 2, False),
            ("dining_room",     lambda: build_fable_dining_room_static(eng),                  (393.5, 4.0, 5.2), (390.0, 2.8, -1.5),2, False),
            ("plaza_day",       lambda: build_fable_plaza_emporium_static(eng, dawn=False),   (-125.0, 4.6, 8.5),(-130.0, 4.2, -16.0),2, False),
            ("bedroom_night",   lambda: build_fable_bedroom_and_lawn_static(eng, lawn_mode=False), (-256.8, 4.0, 4.2), (-260.0, 3.8, -6.5), 0, True),
            ("lawn_footprints", lambda: build_fable_bedroom_and_lawn_static(eng, lawn_mode=True),  (-257.5, 9.8, 44.5),(-260.0, 0.2, 35.2), 2, False),
            ("bakery_sunset",   lambda: build_fable_bakery_corner_static(eng),                (-385.5, 4.0, 6.5),(-390.0, 3.0, -5.5), 1, False),
            ("forest_gate",     lambda: build_fable_forest_gate_static(eng),                  (3.6, 4.2, -141.5),(0.0, 3.6, -154.0), 0, True),
            ("giant_clearing",  lambda: build_fable_giant_clearing_static(eng),               (-4.5, 5.2, -292.0),(0.0, 8.0, -314.0), 0, True),
        ]
        for name, builder, cpos, ctgt, sky_m, is_night in tests:
            ts = time.perf_counter()
            eng.draw_queue_opaque.clear()
            eng.draw_queue_alpha.clear()
            eng.face_rig_queue.clear()
            eng.particles.clear()
            env = eng.activate_static_set((f"fw_smoke_{name}",), builder)
            if name == "school_bus":
                draw_fable_reverse_school_bus(eng, 130.0, 0.0, 1.5)
            elif name == "plaza_day":
                draw_fable_plaza_dynamic(eng, 1.5, reverse_clock=True)
            elif name == "giant_clearing":
                draw_fable_campfire_flames(eng, 1.5)
            eng.render_frame_v6(
                cam_pos=cpos, cam_target=ctgt, fov=54.0, focus_dist=12.0, dof_str=0.14,
                env=env, pfx=PostFXParams(), overlays=[], cam_roll=0.0, t=1.5, sky_mode=sky_m,
            )
            rgb = np.frombuffer(eng.read_rgb_bytes(), dtype=np.uint8).reshape((eng.H, eng.W, 3))
            assert rgb.shape == (960, 540, 3) and float(rgb.mean()) > 8.0, f"Blank frame on {name}"
            assert eng.ctx.error == "GL_NO_ERROR", f"OpenGL error on {name}: {eng.ctx.error}"
            results[name] = {"luma": round(float(rgb.mean()), 1), "ms": round((time.perf_counter() - ts) * 1000.0, 1)}
    finally:
        eng.release()
    print(f"[FABLE_WORLDS_V9 SMOKE TEST PASS] 11 static sets verified ({time.perf_counter()-t0:.2f}s) -> {results}", flush=True)


if __name__ == "__main__":
    _run_smoke_test()
