"""
Motor Roblox Studio V8.6 — Shared "Mundos Vivos" Kit (`living_world_v86.py`).

Reusable across ALL `Kiro Blox` YouTube Shorts (9:16) and long-form episodes (16:9):
  1. `LivingTownKitV86` (4 complete StaticSetBatch-ready sets — ZERO void stages!):
       - `build_living_avenue_static`: 84u deep 3-layer town avenue (asphalt road, dashed centerline,
         crosswalks, raised sidewalks, 3D flowers/bushes, 6 colorful multi-story buildings with roofs,
         framed windows & awnings, 4 park benches, 10 oak/pine trees, traffic light, plaza fountain,
         2-story classical Town Hall with clock tower & bell, and green hill horizon).
       - `build_living_classroom_static`: Enclosed 3-wall + ceiling classroom with sunny daylight
         windows looking out at trees/sky, volumetric sunbeams, front/rear chalkboards, bookshelf,
         clock, door, teacher desk & 6 student desks (`3x2`).
       - `build_living_office_static`: Enclosed 3-wall Mayor's office / shop interior with parquet
         floor, paneled walls, panoramic back window overlooking town, desk, shelves & rug.
       - `build_living_hill_static`: Scenic hilltop monument terrace with cobblestone deck, grass
         hill, balustrade, fence, floodlight rigs & pine trees (10u+ vertical clearance for colossal reveals).
  2. `draw_living_town_dynamic` & `draw_living_sky_clouds_v86`:
       - Toggleable warm night lampposts, animated fountain spray, full moon & drifting 3D puffy clouds.
  3. `AutonomousTownLife` (`populate_living_zone_v86`, `draw_living_citizen_v86`,
     `draw_living_vehicle_v86`, `draw_living_dog_v86`):
       - 6-12 autonomous background R6 pedestrians (male V6 & female 2-part UGC hairs), bench sitters,
         shopkeepers, seated classroom students, blocky town vehicles, and animated blocky dog.
       - Supports normal AND `walk_backwards=True` / `drive_reverse=True` / `classroom_backwards=True`.
       - Built-in hero exclusion (`>= 3.45u`) and camera ray corridor guard (`z_cam >= 5.2u`) so
         background life NEVER triggers collisions or camera occlusions!
  4. 3D Perspective Diegetic Badges (`project_perspective_badges_v86`) & Gate 6 (`verify_no_counter_overlap`):
       - Scales floating counters/badges naturally by `1 / clip_w`, hides in close-ups, and enforces
         zero 2D overlaps and safe margins (`x in [50, 1030]`, `y in [110, 1510]`).

Standalone GPU Smoke Test:
  python -u demo_1min_v2/v6/living_world_v86.py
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
from roblox_face_engine import (
    FaceRigState,
    _label_components_fast,
    _normalize_mouth_layer,
    compute_gaze_uv,
    decompose_face_decal,
    natural_blink_curve,
)
from roblox_r6_engine import R6Pose, _solve_ground_fix, apply_r6_step_walk, ease_back_out, ease_cubic_out
from ugc_meshes_clothing_v6 import (
    _ensure_registered,
    load_obj_or_glb_mesh,
    mat_trs,
)

# ---------------------------------------------------------------------------
# CANONICAL ISOLATED ZONE ORIGINS (ZERO CROSS-ZONE VISIBILITY!)
# ---------------------------------------------------------------------------
AVENUE_ORIGIN: Tuple[float, float, float] = (0.0, 0.0, 0.0)
CLASSROOM_ORIGIN: Tuple[float, float, float] = (90.0, 0.0, 0.0)
OFFICE_ORIGIN: Tuple[float, float, float] = (-90.0, 0.0, 0.0)
HILL_ORIGIN: Tuple[float, float, float] = (0.0, 0.0, 110.0)


def _find_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    cands = ("arialbd.ttf", "segoeuib.ttf", "arial.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    for fn in cands:
        p = os.path.join(r"C:\Windows\Fonts", fn)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _upload_rgba(eng, rgba: np.ndarray, repeat: bool = False, mipmap: bool = True):
    if hasattr(eng, "_upload_tex"):
        return eng._upload_tex(rgba, repeat=repeat, mipmap=mipmap)
    h, w, _ = rgba.shape
    tex = eng.ctx.texture((w, h), 4, rgba.tobytes())
    tex.repeat_x = repeat
    tex.repeat_y = repeat
    if mipmap:
        tex.build_mipmaps()
    return tex


# ---------------------------------------------------------------------------
# 1. CRISP PROCEDURAL WORLD TEXTURES (TILED SURFACES + SIGNS + WINDOWS)
# ---------------------------------------------------------------------------
def _make_tiled_textures() -> Dict[str, Tuple[np.ndarray, bool]]:
    out: Dict[str, Tuple[np.ndarray, bool]] = {}
    rng = np.random.default_rng(8601)

    # 1. Asphalt road
    asp = np.full((512, 512, 3), [66, 70, 78], dtype=np.float32)
    asp += rng.normal(0.0, 6.5, (512, 512, 1))
    asp_rgba = np.concatenate([np.clip(asp, 0, 255).astype(np.uint8), np.full((512, 512, 1), 255, dtype=np.uint8)], axis=2)
    out["lw_asphalt"] = (asp_rgba, True)

    # 2. Clean stone sidewalk slabs
    sw = Image.new("RGBA", (512, 512), (212, 208, 200, 255))
    dsw = ImageDraw.Draw(sw)
    for r in range(4):
        for c in range(4):
            v = int(rng.integers(-8, 9))
            dsw.rectangle([c * 128 + 3, r * 128 + 3, (c + 1) * 128 - 3, (r + 1) * 128 - 3],
                          fill=(214 + v, 210 + v, 202 + v, 255), outline=(168, 164, 158, 255), width=3)
    out["lw_sidewalk"] = (np.array(sw, dtype=np.uint8), True)

    # 3. Warm Mexican plaza cobblestone
    cob = Image.new("RGBA", (512, 512), (200, 188, 170, 255))
    dc = ImageDraw.Draw(cob)
    for row in range(8):
        off = 32 if (row % 2 == 1) else 0
        for col in range(-1, 9):
            v = int(rng.integers(-14, 15))
            x0, y0 = col * 64 + off, row * 64
            dc.rounded_rectangle([x0 + 3, y0 + 3, x0 + 61, y0 + 61], radius=10,
                                 fill=(208 + v, 196 + v, 178 + v, 255), outline=(152, 142, 128, 255), width=3)
    out["lw_cobble"] = (np.array(cob, dtype=np.uint8), True)

    # 4. Lush Roblox vibrant grass with subtle blades
    gr = np.full((512, 512, 3), [92, 174, 78], dtype=np.float32)
    gr[..., 0] += rng.normal(0, 7.0, (512, 512))
    gr[..., 1] += rng.normal(0, 10.0, (512, 512))
    gr[..., 2] += rng.normal(0, 5.0, (512, 512))
    gr_im = Image.fromarray(np.clip(gr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    dg = ImageDraw.Draw(gr_im)
    for _ in range(280):
        gx, gy = int(rng.integers(0, 512)), int(rng.integers(0, 512))
        dg.line([(gx, gy), (gx + int(rng.integers(-3, 4)), gy - int(rng.integers(8, 18)))],
                fill=(74, 148, 60, 255), width=2)
    out["lw_grass"] = (np.array(gr_im, dtype=np.uint8), True)

    # 5. Warm classroom wood floor planks
    wf = Image.new("RGBA", (512, 512), (182, 134, 86, 255))
    dw = ImageDraw.Draw(wf)
    for row in range(8):
        y0 = row * 64
        v = int(rng.integers(-10, 11))
        dw.rectangle([0, y0, 512, y0 + 62], fill=(184 + v, 136 + v, 88 + v, 255))
        dw.line([(0, y0 + 63), (512, y0 + 63)], fill=(126, 88, 52, 255), width=2)
        joint = (row * 173 + 60) % 512
        dw.line([(joint, y0), (joint, y0 + 63)], fill=(130, 92, 56, 255), width=2)
    out["lw_wood_floor"] = (np.array(wf, dtype=np.uint8), True)

    # 6. Warm terracotta brick wall
    br = Image.new("RGBA", (512, 512), (186, 178, 166, 255))
    db = ImageDraw.Draw(br)
    for row in range(16):
        y0 = row * 32
        off = 48 if (row % 2 == 1) else 0
        for col in range(-1, 7):
            x0 = col * 96 + off
            v = int(rng.integers(-12, 13))
            db.rectangle([x0 + 3, y0 + 3, x0 + 93, y0 + 29], fill=(188 + v, 92 + v // 2, 68 + v // 2, 255))
    out["lw_brick"] = (np.array(br, dtype=np.uint8), True)

    # 7. Classical Town Hall Clock Face (non-repeating)
    ck = Image.new("RGBA", (512, 512), (248, 244, 232, 255))
    dck = ImageDraw.Draw(ck)
    dck.ellipse([18, 18, 494, 494], fill=(252, 249, 240, 255), outline=(44, 42, 48, 255), width=18)
    dck.ellipse([40, 40, 472, 472], outline=(196, 162, 74, 255), width=6)
    for k in range(12):
        ang = math.radians(k * 30.0 - 90.0)
        r0 = 175 if (k % 3 == 0) else 192
        r1 = 216
        w = 10 if (k % 3 == 0) else 5
        dck.line([(256 + math.cos(ang) * r0, 256 + math.sin(ang) * r0),
                  (256 + math.cos(ang) * r1, 256 + math.sin(ang) * r1)], fill=(30, 32, 38, 255), width=w)
    # Hands at 10:10 classic friendly angle
    dck.line([(256, 256), (170, 198)], fill=(26, 28, 34, 255), width=16)
    dck.line([(256, 256), (370, 174)], fill=(26, 28, 34, 255), width=11)
    dck.ellipse([240, 240, 272, 272], fill=(196, 152, 48, 255))
    out["lw_clock_face"] = (np.array(ck, dtype=np.uint8), False)

    # 8. Classroom chalkboard (standard & backwards lesson)
    for key, lines in (
        ("lw_chalkboard_std", ("2 + 2 = 4", "A  B  C  D", "HOY: HISTORIA")),
        ("lw_chalkboard_back", ("4 = 2 + 2", "D  C  B  A", "MIRAR ATRAS")),
    ):
        cb = Image.new("RGBA", (1024, 512), (38, 86, 62, 255))
        dcb = ImageDraw.Draw(cb)
        dcb.rectangle([10, 10, 1014, 502], outline=(168, 118, 68, 255), width=22)
        f1 = _find_font(84, bold=True)
        f2 = _find_font(62, bold=True)
        dcb.text((88, 72), lines[0], fill=(246, 246, 236, 255), font=f1)
        dcb.text((88, 200), lines[1], fill=(242, 240, 224, 255), font=f1)
        dcb.text((88, 342), lines[2], fill=(255, 228, 128, 255), font=f2)
        out[key] = (np.array(cb, dtype=np.uint8), False)

    # 9. Framed window glass (bright sky reflection) & tinted Mayor window
    win = Image.new("RGBA", (512, 512), (168, 220, 248, 255))
    dwin = ImageDraw.Draw(win)
    dwin.polygon([(0, 0), (340, 0), (140, 512), (0, 512)], fill=(208, 238, 255, 255))
    dwin.polygon([(380, 0), (470, 0), (260, 512), (190, 512)], fill=(230, 246, 255, 255))
    dwin.rectangle([0, 0, 511, 511], outline=(244, 242, 236, 255), width=32)
    dwin.line([(256, 0), (256, 512)], fill=(244, 242, 236, 255), width=22)
    dwin.line([(0, 256), (512, 256)], fill=(244, 242, 236, 255), width=22)
    out["lw_window_glass"] = (np.array(win, dtype=np.uint8), False)

    w_tint = Image.new("RGBA", (512, 512), (32, 40, 58, 255))
    dwt = ImageDraw.Draw(w_tint)
    dwt.polygon([(20, 0), (200, 0), (80, 512), (0, 512)], fill=(56, 72, 102, 255))
    dwt.rectangle([0, 0, 511, 511], outline=(218, 182, 86, 255), width=28)
    dwt.line([(256, 0), (256, 512)], fill=(218, 182, 86, 255), width=16)
    out["lw_window_tinted"] = (np.array(w_tint, dtype=np.uint8), False)

    # 10. Striped shop awning texture
    aw = Image.new("RGBA", (512, 512), (248, 244, 236, 255))
    daw = ImageDraw.Draw(aw)
    for k in range(0, 512, 64):
        daw.rectangle([k, 0, k + 32, 512], fill=(224, 74, 72, 255))
    out["lw_awning_red"] = (np.array(aw, dtype=np.uint8), True)

    aw2 = Image.new("RGBA", (512, 512), (248, 246, 240, 255))
    daw2 = ImageDraw.Draw(aw2)
    for k in range(0, 512, 64):
        daw2.rectangle([k, 0, k + 32, 512], fill=(54, 146, 214, 255))
    out["lw_awning_blue"] = (np.array(aw2, dtype=np.uint8), True)

    return out


def _upload_mesh_v86(eng, mname: str, arr: np.ndarray) -> None:
    if not hasattr(eng, "_v6_vbos"):
        eng._v6_vbos = {}
    if not hasattr(eng, "_mesh_cpu_verts"):
        eng._mesh_cpu_verts = {}
    arr_c = np.ascontiguousarray(arr, dtype=np.float32)
    vbo = eng.ctx.buffer(arr_c.tobytes())
    vao_main = eng.ctx.vertex_array(eng.prog_scene, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")])
    vao_sh = eng.ctx.vertex_array(eng.prog_shadow, [(vbo, "3f 20x", "in_pos")])
    eng._v6_vbos[mname] = vbo
    eng._mesh_cpu_verts[mname] = arr_c
    eng.meshes[mname] = (vao_main, vao_sh)


def register_living_world_textures_v86(eng, load_female_hairs: bool = True) -> None:
    """Register V8.6 Living World textures (and optionally 2-part female UGC hairs for background life)."""
    _ensure_registered(eng)
    if not hasattr(eng, "tex"):
        eng.tex = {}
    if not eng.tex.get("lw_asphalt"):
        for key, (arr, rep) in _make_tiled_textures().items():
            eng.tex[key] = _upload_rgba(eng, arr, repeat=rep, mipmap=True)

    if load_female_hairs:
        try:
            from build_female_hairs_ugc import generate_all_silky_hair_textures, generate_female_ugc_meshes
            hpaths = generate_female_ugc_meshes(force=False)
            for mname in (
                "cat_113320278187007_moe_princess_brown",
                "cat_75899827898381_baddie_wavy_brown",
                "cat_106930030080665_curly_doll_blonde",
                "cat_13251161977_braided_ponytail_brown",
                "cat_80925007114760_moe_princess_black",
                "cat_92665221022756_blowout_brown",
                "cat_100726750622646_swirly_dark_brown",
            ):
                for suf in ("_head", "_drape"):
                    k = f"{mname}{suf}"
                    if k in hpaths and k not in eng.meshes:
                        arr = load_obj_or_glb_mesh(hpaths[k])
                        _upload_mesh_v86(eng, k, arr)
            for hk, harr in generate_all_silky_hair_textures().items():
                if hk not in eng.tex:
                    eng.tex[hk] = _upload_rgba(eng, harr, repeat=True, mipmap=True)
        except Exception as exc:
            print(f"[LW_V86 WARN] female hair registration skipped: {exc}", flush=True)


# ---------------------------------------------------------------------------
# 2. ARCHITECTURAL HELPERS (REAL VOLUME, TREES, BENCHES, BUILDINGS, FOUNTAIN)
# ---------------------------------------------------------------------------
def _draw_roblox_tree(eng, x: float, z: float, style: str = "oak", scale: float = 1.0, y0: float = 0.0) -> None:
    s = float(scale)
    if style == "pine":
        eng.queue("cyl", mat_trs((x, y0 + 1.4 * s, z), scale=(0.42 * s, 2.8 * s, 0.42 * s)),
                  color=(0.38, 0.25, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for ty, tw in ((3.0, 2.7), (4.6, 2.1), (6.0, 1.4), (7.1, 0.7)):
            eng.queue("box", mat_trs((x, y0 + ty * s, z), (0.0, 22.0 * ty, 0.0), scale=(tw * s, 1.45 * s, tw * s)),
                      color=(0.16, 0.48, 0.24, 1.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    else:
        eng.queue("cyl", mat_trs((x, y0 + 1.9 * s, z), scale=(0.48 * s, 3.8 * s, 0.48 * s)),
                  color=(0.44, 0.29, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((x, y0 + 4.5 * s, z), scale=(3.4 * s, 2.4 * s, 3.4 * s)),
                  color=(0.24, 0.62, 0.26, 1.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", mat_trs((x + 0.55 * s, y0 + 5.7 * s, z - 0.35 * s), scale=(2.3 * s, 1.8 * s, 2.3 * s)),
                  color=(0.30, 0.70, 0.30, 1.0), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)


def _draw_park_bench(eng, x: float, z: float, yaw: float = 0.0, y0: float = 0.14) -> None:
    base = mat_trs((x, y0, z), (0.0, yaw, 0.0))
    wood = (0.62, 0.40, 0.22, 1.0)
    iron = (0.18, 0.20, 0.24, 1.0)
    # Seat & backrest
    eng.queue("box", base @ mat_trs((0.0, 0.92, 0.0), scale=(3.4, 0.16, 1.10)), color=wood, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", base @ mat_trs((0.0, 1.65, -0.48), (-10.0, 0.0, 0.0), scale=(3.4, 0.95, 0.14)), color=wood, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for sx in (-1.45, 1.45):
        eng.queue("box", base @ mat_trs((sx, 0.46, 0.0), scale=(0.14, 0.92, 1.04)), color=iron, mat_mode=MaterialMode.METAL)
        eng.queue("box", base @ mat_trs((sx, 1.25, 0.0), scale=(0.12, 0.12, 1.06)), color=iron, mat_mode=MaterialMode.METAL)


def _draw_lamppost_v86(eng, x: float, z: float, lit: bool = False, y0: float = 0.14) -> None:
    iron = (0.16, 0.18, 0.22, 1.0)
    eng.queue("cyl", mat_trs((x, y0 + 0.25, z), scale=(0.38, 0.50, 0.38)), color=iron, mat_mode=MaterialMode.METAL)
    eng.queue("cyl", mat_trs((x, y0 + 4.10, z), scale=(0.14, 7.60, 0.14)), color=iron, mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((x, y0 + 7.95, z), scale=(0.76, 0.16, 0.76)), color=iron, mat_mode=MaterialMode.METAL)
    gcol = (1.00, 0.92, 0.68, 1.0) if lit else (0.90, 0.94, 0.98, 1.0)
    eng.queue("box", mat_trs((x, y0 + 7.52, z), scale=(0.56, 0.72, 0.56)),
              color=gcol, emissive=1.35 if lit else 0.10, unlit=lit,
              mat_mode=MaterialMode.NEON if lit else MaterialMode.SMOOTH_PLASTIC)


def _draw_town_building(
    eng,
    x: float,
    z: float,
    yaw: float,
    width: float,
    depth: float,
    floors: int,
    wall_col: Tuple[float, float, float, float],
    roof_col: Tuple[float, float, float, float],
    awning_tex: Optional[str] = None,
    use_brick: bool = False,
) -> None:
    h = 5.4 * floors + 1.2
    m = mat_trs((x, 0.0, z), (0.0, yaw, 0.0))
    w_tex = eng.tex.get("lw_brick") if use_brick else None
    eng.queue("box", m @ mat_trs((0.0, h * 0.5, 0.0), scale=(width, h, depth)),
              color=(1.0, 1.0, 1.0, 1.0) if use_brick else wall_col,
              tex=w_tex, uv_scale=(2.0, float(floors)), spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Trim cornice & roof overhang
    eng.queue("box", m @ mat_trs((0.0, h + 0.32, 0.0), scale=(width + 0.9, 0.64, depth + 0.9)),
              color=roof_col, spec_str=0.18, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, h + 1.25, 0.0), scale=(width * 0.82, 1.25, depth * 0.82)),
              color=roof_col, spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Recessed wooden door + threshold step
    fz = depth * 0.5 + 0.08
    eng.queue("box", m @ mat_trs((0.0, 1.85, fz), scale=(2.3, 3.7, 0.18)),
              color=(0.42, 0.26, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 0.18, fz + 0.45), scale=(2.8, 0.36, 0.90)),
              color=(0.76, 0.74, 0.70, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Framed glass windows on every floor
    win_t = eng.tex.get("lw_window_glass")
    for fl in range(floors):
        wy = 2.6 + fl * 5.0
        xs = (-width * 0.30, width * 0.30) if fl == 0 else (-width * 0.30, 0.0, width * 0.30)
        for wx in xs:
            eng.queue("box", m @ mat_trs((wx, wy, fz), scale=(2.1, 2.2, 0.14)),
                      color=(1.0, 1.0, 1.0, 1.0), tex=win_t, spec_str=0.55, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            # Flower sill box
            eng.queue("box", m @ mat_trs((wx, wy - 1.22, fz + 0.22), scale=(2.25, 0.28, 0.42)),
                      color=(0.94, 0.92, 0.88, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Optional striped shop awning
    if awning_tex and awning_tex in eng.tex:
        eng.queue("box", m @ mat_trs((0.0, 4.35, fz + 1.15), (18.0, 0.0, 0.0), scale=(width * 0.86, 0.18, 2.5)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex[awning_tex], uv_scale=(2.0, 1.0),
                  mat_mode=MaterialMode.FABRIC)


def _draw_town_hall(eng, z_center: float = -48.5, tinted_balcony: bool = True) -> None:
    """Grand 2-story classical Town Hall with columns, balcony, clock tower & golden bell."""
    m = mat_trs((0.0, 0.0, z_center))
    stone = (0.94, 0.92, 0.88, 1.0)
    trim = (0.82, 0.78, 0.72, 1.0)
    roof = (0.28, 0.34, 0.46, 1.0)
    # Steps & main body
    eng.queue("box", m @ mat_trs((0.0, 0.45, 5.2), scale=(20.0, 0.90, 4.6)), color=trim, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 6.4, 0.0), scale=(24.0, 12.8, 11.0)), color=stone, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 13.1, 0.0), scale=(25.4, 0.9, 12.2)), color=roof, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 6 Classical portico columns
    for cx in (-8.2, -5.0, -2.0, 2.0, 5.0, 8.2):
        eng.queue("cyl", m @ mat_trs((cx, 6.2, 6.2), scale=(0.48, 11.2, 0.48)), color=stone, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", m @ mat_trs((cx, 11.9, 6.2), scale=(1.15, 0.55, 1.15)), color=trim, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Pediment canopy
    eng.queue("box", m @ mat_trs((0.0, 12.5, 6.2), scale=(19.0, 0.9, 2.8)), color=stone, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Grand front doors + 2nd floor Mayor office windows (tinted if story requires!)
    eng.queue("box", m @ mat_trs((0.0, 3.2, 5.6), scale=(3.6, 4.8, 0.25)), color=(0.34, 0.22, 0.14, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    w_key = "lw_window_tinted" if tinted_balcony else "lw_window_glass"
    for wx in (-7.2, -3.5, 0.0, 3.5, 7.2):
        eng.queue("box", m @ mat_trs((wx, 9.2, 5.62), scale=(2.4, 2.8, 0.16)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex.get(w_key), spec_str=0.80, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Clock Tower + Bell cupola
    eng.queue("box", m @ mat_trs((0.0, 17.6, 0.8), scale=(6.8, 8.6, 6.8)), color=stone, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 18.2, 4.26), scale=(4.6, 4.6, 0.16)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex.get("lw_clock_face"), spec_str=0.25, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 22.4, 0.8), scale=(7.6, 0.8, 7.6)), color=roof, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", m @ mat_trs((0.0, 24.4, 0.8), scale=(1.1, 1.8, 1.1)), color=(0.96, 0.78, 0.22, 1.0), spec_str=0.90, mat_mode=MaterialMode.METAL)
    eng.queue("box", m @ mat_trs((0.0, 26.2, 0.8), scale=(4.4, 1.4, 4.4)), color=roof, mat_mode=MaterialMode.SMOOTH_PLASTIC)


# ---------------------------------------------------------------------------
# 3. FOUR COMPLETE STATIC SET BUILDERS (ZERO VOID STAGES!)
# ---------------------------------------------------------------------------
def build_living_avenue_static(
    eng,
    night: bool = False,
    sign_tex_key: Optional[str] = None,
    town_hall_tinted: bool = True,
) -> dict:
    """Zone 1: 84u deep 3-layer living Roblox town avenue, sidewalks, park, fountain & Town Hall."""
    register_living_world_textures_v86(eng)
    # Wide grass ground base
    eng.queue("box", mat_trs((0.0, -0.50, -18.0), scale=(120.0, 1.0, 128.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(18.0, 18.0),
              spec_str=0.10, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Central 2-lane asphalt road (X in [-5.2..+5.2], Z in [-25..+28])
    eng.queue("box", mat_trs((0.0, 0.01, 1.5), scale=(10.4, 0.04, 54.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_asphalt"], uv_scale=(3.0, 14.0),
              spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Yellow dashed road centerline
    for dz in range(-22, 26, 4):
        eng.queue("box", mat_trs((0.0, 0.04, float(dz)), scale=(0.24, 0.02, 2.0)),
                  color=(0.98, 0.82, 0.22, 1.0), spec_str=0.12, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # White pedestrian crosswalk stripes at Z = +2.5 and Z = -17.5
    for cz in (2.5, -17.5):
        for sx in (-3.6, -2.16, -0.72, 0.72, 2.16, 3.6):
            eng.queue("box", mat_trs((sx, 0.04, cz), scale=(0.76, 0.02, 3.1)),
                      color=(0.96, 0.96, 0.98, 1.0), spec_str=0.12, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Raised stone sidewalks flanking both sides of the avenue
    for side in (-1, 1):
        eng.queue("box", mat_trs((side * 8.35, 0.07, 1.5), scale=(6.3, 0.14, 54.0)),
                  color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_sidewalk"], uv_scale=(2.0, 16.0),
                  spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        # Curb lip
        eng.queue("box", mat_trs((side * 5.28, 0.08, 1.5), scale=(0.22, 0.16, 54.0)),
                  color=(0.78, 0.76, 0.72, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Cobblestone Town Plaza courtyard at Z in [-44..-24]
    eng.queue("box", mat_trs((0.0, 0.03, -34.0), scale=(36.0, 0.08, 22.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_cobble"], uv_scale=(9.0, 6.0),
              spec_str=0.16, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 2-Tier Plaza Water Fountain at (0, 0, -31.5)
    eng.queue("cyl", mat_trs((0.0, 0.45, -31.5), scale=(3.6, 0.90, 3.6)), color=(0.86, 0.84, 0.80, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((0.0, 0.82, -31.5), scale=(3.1, 0.24, 3.1)), color=(0.30, 0.72, 0.96, 1.0), spec_str=0.85, mat_mode=MaterialMode.GLASS_JELLY)
    eng.queue("cyl", mat_trs((0.0, 1.65, -31.5), scale=(0.65, 2.2, 0.65)), color=(0.88, 0.86, 0.82, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("cyl", mat_trs((0.0, 2.65, -31.5), scale=(1.55, 0.35, 1.55)), color=(0.90, 0.88, 0.84, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # 6 Multi-story colorful buildings lining BOTH sides of the avenue
    _draw_town_building(eng, -16.8,  4.0,  90.0, 10.0, 8.6, 2, (0.96, 0.76, 0.56, 1.0), (0.76, 0.32, 0.26, 1.0), awning_tex="lw_awning_red")
    _draw_town_building(eng, -17.0, -9.5,  90.0, 10.6, 8.8, 2, (0.64, 0.82, 0.96, 1.0), (0.28, 0.42, 0.64, 1.0))
    _draw_town_building(eng, -17.0,-22.5,  90.0,  9.8, 8.4, 2, (0.98, 0.88, 0.54, 1.0), (0.68, 0.38, 0.22, 1.0), awning_tex="lw_awning_blue")
    _draw_town_building(eng,  16.8,  4.0, -90.0, 10.0, 8.6, 2, (0.70, 0.90, 0.78, 1.0), (0.24, 0.50, 0.44, 1.0), awning_tex="lw_awning_blue")
    _draw_town_building(eng,  17.0, -9.5, -90.0, 10.4, 8.8, 2, (0.96, 0.72, 0.74, 1.0), (0.58, 0.28, 0.38, 1.0))
    _draw_town_building(eng,  17.2,-22.5, -90.0, 10.2, 8.6, 2, (1.00, 1.00, 1.00, 1.0), (0.34, 0.28, 0.26, 1.0), use_brick=True)

    # Traffic light on right corner (+5.8, +0.2)
    eng.queue("cyl", mat_trs((5.8, 3.2, 0.2), scale=(0.18, 6.4, 0.18)), color=(0.24, 0.26, 0.30, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("box", mat_trs((5.8, 5.9, 0.2), scale=(0.95, 2.35, 0.85)), color=(0.18, 0.20, 0.24, 1.0), mat_mode=MaterialMode.METAL)
    for ly, lcol in ((6.55, (0.96, 0.20, 0.22, 1.0)), (5.90, (0.98, 0.82, 0.18, 1.0)), (5.25, (0.20, 0.90, 0.42, 1.0))):
        eng.queue("cyl", mat_trs((5.8, ly, 0.64), (90.0, 0.0, 0.0), scale=(0.24, 0.10, 0.24)),
                  color=lcol, emissive=0.95, mat_mode=MaterialMode.NEON)

    # Park benches, trash cans & stylized oak/pine trees along avenue & plaza
    for bx, bz, byaw in [(-10.2, 10.0, 90.0), (10.2, 10.0, -90.0), (-10.2, -14.5, 90.0), (10.2, -14.5, -90.0)]:
        _draw_park_bench(eng, bx, bz, yaw=byaw)
    for tx, tz in [(-10.4, -2.5), (10.4, -2.5)]:
        eng.queue("cyl", mat_trs((tx, 0.85, tz), scale=(0.48, 1.4, 0.48)), color=(0.20, 0.56, 0.36, 1.0), mat_mode=MaterialMode.METAL)
    for tx, tz, st, sc in [
        (-12.2, 13.5, "oak", 1.05), (12.2, 13.5, "pine", 1.05),
        (-12.4, -3.2, "pine", 0.95), (12.4, -3.2, "oak", 1.00),
        (-12.6,-16.5, "oak", 1.10), (12.6,-16.5, "pine", 1.05),
        (-15.8,-33.0, "pine", 1.25), (15.8,-33.0, "oak", 1.20),
        (-21.0,-44.0, "pine", 1.45), (21.0,-44.0, "pine", 1.45),
    ]:
        _draw_roblox_tree(eng, tx, tz, style=st, scale=sc)

    # 3D pastel flowers & bushes along park edges
    fl_cols = [(0.98, 0.44, 0.62, 1.0), (0.98, 0.88, 0.26, 1.0), (0.98, 0.98, 1.0, 1.0), (0.64, 0.72, 1.0, 1.0)]
    for i in range(28):
        side = -1 if (i % 2 == 0) else 1
        fx = side * (12.0 + (i % 5) * 1.4)
        fz = 16.0 - i * 1.9
        eng.queue("box", mat_trs((fx, 0.22, fz), scale=(0.26, 0.26, 0.26)),
                  color=fl_cols[i % len(fl_cols)], spec_str=0.15, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Town Rule Signpost on left corner (-5.9, +10.2) — cleanly clear of sidewalk market stalls!
    eng.queue("cyl", mat_trs((-5.9, 2.2, 10.2), scale=(0.14, 4.2, 0.14)), color=(0.30, 0.32, 0.36, 1.0), mat_mode=MaterialMode.METAL)
    stex = eng.tex.get(sign_tex_key) if sign_tex_key else None
    eng.queue("box", mat_trs((-5.9, 4.1, 10.2), (0.0, 22.0, 0.0), scale=(2.35, 1.75, 0.16)),
              color=(1.0, 1.0, 1.0, 1.0) if stex else (0.96, 0.24, 0.24, 1.0),
              tex=stex, spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # Classical Town Hall + rolling green horizon hill behind!
    _draw_town_hall(eng, z_center=-48.5, tinted_balcony=town_hall_tinted)
    eng.queue("sphere", mat_trs((0.0, -10.0, -68.0), scale=(44.0, 22.0, 20.0)),
              color=(0.34, 0.68, 0.32, 1.0), spec_str=0.08, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((-32.0, -12.0, -62.0), scale=(30.0, 19.0, 18.0)),
              color=(0.28, 0.60, 0.28, 1.0), spec_str=0.08, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("sphere", mat_trs((32.0, -12.0, -62.0), scale=(30.0, 19.0, 18.0)),
              color=(0.28, 0.60, 0.28, 1.0), spec_str=0.08, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    if night:
        return {
            "sun_dir": (-0.28, 0.56, -0.78),
            "sun_col": (0.44, 0.52, 0.78),
            "sky_amb": (0.30, 0.35, 0.50),
            "gnd_amb": (0.20, 0.22, 0.30),
            "fog_col": (0.11, 0.14, 0.24),
            "fog_density": 0.0036,
            "sky_key": "sky_coliseo",
            # Exactly 3 slots matching GPU u_pt_pos[3] so plaza front fill is ALWAYS active!
            "pt_lights": [
                (( 0.0, 5.4, -19.5), (1.08, 0.90, 0.68), 32.0),
                (( 6.0, 6.2,   3.0), (1.02, 0.86, 0.58), 26.0),
                ((-6.0, 6.2,  -9.0), (0.98, 0.82, 0.54), 26.0),
            ],
        }
    return {
        "sun_dir": (0.38, 0.82, 0.42),
        "sun_col": (1.14, 1.06, 0.94),
        "sky_amb": (0.48, 0.54, 0.66),
        "gnd_amb": (0.36, 0.34, 0.30),
        "fog_col": (0.86, 0.92, 0.99),
        "fog_density": 0.0014,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((0.0, 9.0, 4.0), (1.00, 0.96, 0.88), 26.0),
            ((0.0, 9.0,-24.0), (1.00, 0.95, 0.86), 28.0),
        ],
    }


def build_living_classroom_static(
    eng,
    origin: Tuple[float, float, float] = CLASSROOM_ORIGIN,
    backwards_mode: bool = False,
) -> dict:
    """Zone 2: Enclosed 3-wall + ceiling classroom with sunny outdoor tree view & 6 wooden desks."""
    register_living_world_textures_v86(eng)
    ox, oy, oz = origin
    # Floor & Ceiling
    eng.queue("box", mat_trs((ox, oy - 0.25, oz), scale=(22.0, 0.5, 22.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_wood_floor"], uv_scale=(4.0, 4.0),
              spec_str=0.22, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 10.6, oz), scale=(22.5, 0.5, 22.5)),
              color=(0.94, 0.93, 0.90, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Back wall (Z = -10.5), Right wall (X = +10.8), and windowed Left wall (X = -10.8)
    wall_c = (0.96, 0.94, 0.86, 1.0)
    wain_c = (0.68, 0.78, 0.72, 1.0)
    eng.queue("box", mat_trs((ox, oy + 5.2, oz - 10.5), scale=(22.0, 10.6, 0.5)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 1.4, oz - 10.18), scale=(21.8, 2.8, 0.14)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 10.8, oy + 5.2, oz), scale=(0.5, 10.6, 22.0)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 10.48, oy + 1.4, oz), scale=(0.14, 2.8, 21.8)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Left wall with 3 open daylight window frames + outdoor green trees outside!
    eng.queue("box", mat_trs((ox - 10.8, oy + 1.4, oz), scale=(0.5, 2.8, 22.0)), color=wain_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox - 10.8, oy + 9.0, oz), scale=(0.5, 3.0, 22.0)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    for pz in (-9.6, -3.2, 3.2, 9.6):
        eng.queue("box", mat_trs((ox - 10.8, oy + 5.2, oz + pz), scale=(0.55, 5.2, 1.6)), color=wall_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Outdoor sunlit trees visible through windows!
    eng.queue("box", mat_trs((ox - 20.0, oy - 0.5, oz), scale=(18.0, 0.8, 28.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(4.0, 6.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    _draw_roblox_tree(eng, ox - 16.0, oz - 5.5, style="oak", scale=1.15)
    _draw_roblox_tree(eng, ox - 16.5, oz + 2.5, style="pine", scale=1.15)

    # Chalkboard on back wall + clock + bookshelf + door on right wall
    cb_key = "lw_chalkboard_back" if backwards_mode else "lw_chalkboard_std"
    eng.queue("box", mat_trs((ox, oy + 5.1, oz - 10.1), scale=(9.6, 4.4, 0.18)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex[cb_key], spec_str=0.14, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 8.3, oz - 10.1), scale=(1.5, 1.5, 0.14)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_clock_face"], mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Classroom door & bookshelf on right wall
    eng.queue("box", mat_trs((ox + 10.45, oy + 2.5, oz - 6.8), scale=(0.18, 5.0, 2.6)),
              color=(0.48, 0.30, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 9.8, oy + 2.6, oz + 2.0), scale=(1.2, 5.2, 4.4)),
              color=(0.56, 0.36, 0.20, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    # 6 Student desks (3x2 wide-aisle grid: dx = -5.2, 0.0, +5.2 -> 2.4u clear aisles!) + clean backless stools
    desk_top = (0.76, 0.56, 0.34, 1.0)
    desk_leg = (0.28, 0.30, 0.34, 1.0)
    for dx in (-5.2, 0.0, 5.2):
        for dz in (-2.4, 2.8):
            eng.queue("box", mat_trs((ox + dx, oy + 2.15, oz + dz), scale=(2.6, 0.18, 1.5)), color=desk_top, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            for lx in (-1.12, 1.12):
                for lz in (-0.58, 0.58):
                    eng.queue("cyl", mat_trs((ox + dx + lx, oy + 1.08, oz + dz + lz), scale=(0.09, 2.15, 0.09)),
                              color=desk_leg, mat_mode=MaterialMode.METAL)
            # Clean backless school stool behind desk (+Z) so backwards-facing students NEVER clip a backrest!
            cz = dz + 1.22
            eng.queue("box", mat_trs((ox + dx, oy + 1.15, oz + cz), scale=(1.42, 0.14, 1.16)), color=desk_top, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            for slx in (-0.56, 0.56):
                for slz in (-0.44, 0.44):
                    eng.queue("cyl", mat_trs((ox + dx + slx, oy + 0.56, oz + cz + slz), scale=(0.07, 1.12, 0.07)),
                              color=desk_leg, mat_mode=MaterialMode.METAL)

    return {
        "sun_dir": (-0.65, 0.62, 0.44),
        "sun_col": (1.12, 1.04, 0.90),
        "sky_amb": (0.52, 0.56, 0.64),
        "gnd_amb": (0.42, 0.38, 0.34),
        "fog_col": (0.92, 0.94, 0.96),
        "fog_density": 0.0008,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((ox - 4.0, oy + 8.5, oz - 2.0), (1.00, 0.96, 0.86), 22.0),
            ((ox + 4.0, oy + 8.5, oz + 2.0), (1.00, 0.95, 0.88), 22.0),
        ],
    }


def build_living_office_static(
    eng,
    origin: Tuple[float, float, float] = OFFICE_ORIGIN,
) -> dict:
    """Zone 3: Enclosed 3-wall Mayor's luxury office / shop interior with panoramic window & desk."""
    register_living_world_textures_v86(eng)
    ox, oy, oz = origin
    eng.queue("box", mat_trs((ox, oy - 0.25, oz), scale=(20.0, 0.5, 20.0)),
              color=(0.92, 0.84, 0.74, 1.0), tex=eng.tex["lw_wood_floor"], uv_scale=(4.0, 4.0),
              spec_str=0.34, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Royal carpet
    eng.queue("box", mat_trs((ox, oy + 0.03, oz + 0.5), scale=(9.0, 0.05, 8.0)),
              color=(0.54, 0.16, 0.34, 1.0), mat_mode=MaterialMode.FABRIC)
    eng.queue("box", mat_trs((ox, oy + 10.2, oz), scale=(20.5, 0.5, 20.5)), color=(0.95, 0.92, 0.86, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 3 paneled walls + big panoramic tinted window on back wall
    wc = (0.34, 0.24, 0.36, 1.0)
    gc = (0.88, 0.72, 0.30, 1.0)
    eng.queue("box", mat_trs((ox - 9.8, oy + 5.0, oz), scale=(0.5, 10.2, 20.0)), color=wc, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox + 9.8, oy + 5.0, oz), scale=(0.5, 10.2, 20.0)), color=wc, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 5.0, oz - 9.6), scale=(20.0, 10.2, 0.5)), color=wc, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 5.4, oz - 9.25), scale=(9.8, 5.2, 0.16)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_window_tinted"], spec_str=0.80, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Gold wainscoting trim
    eng.queue("box", mat_trs((ox, oy + 2.2, oz - 9.28), scale=(19.4, 0.24, 0.18)), color=gc, mat_mode=MaterialMode.METAL)
    # Executive desk + golden nameplate
    eng.queue("box", mat_trs((ox, oy + 1.35, oz - 2.6), scale=(6.2, 2.7, 2.6)),
              color=(0.36, 0.20, 0.14, 1.0), spec_str=0.38, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 2.76, oz - 2.6), scale=(6.6, 0.22, 2.9)),
              color=(0.28, 0.14, 0.10, 1.0), spec_str=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 3.05, oz - 1.55), scale=(2.2, 0.42, 0.35)),
              color=gc, spec_str=0.90, mat_mode=MaterialMode.METAL)
    # Side bookshelf
    eng.queue("box", mat_trs((ox - 8.6, oy + 3.2, oz - 2.5), scale=(1.6, 6.4, 5.8)),
              color=(0.34, 0.20, 0.14, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)

    return {
        "sun_dir": (0.28, 0.78, 0.56),
        "sun_col": (1.06, 0.96, 0.84),
        "sky_amb": (0.44, 0.40, 0.48),
        "gnd_amb": (0.34, 0.28, 0.26),
        "fog_col": (0.32, 0.28, 0.36),
        "fog_density": 0.0010,
        "sky_key": "sky_guild",
        "pt_lights": [
            ((ox, oy + 7.5, oz - 1.5), (1.04, 0.90, 0.72), 24.0),
            ((ox + 4.5, oy + 6.5, oz + 3.5), (0.98, 0.88, 0.78), 20.0),
        ],
    }


def build_living_hill_static(
    eng,
    origin: Tuple[float, float, float] = HILL_ORIGIN,
    night: bool = True,
) -> dict:
    """Zone 4: Scenic North Hill Monument Terrace for colossal reveals (10u+ vertical clearance)."""
    register_living_world_textures_v86(eng)
    ox, oy, oz = origin
    # Lush grassy hillside + raised stone terrace
    eng.queue("box", mat_trs((ox, oy - 0.50, oz), scale=(84.0, 1.0, 84.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_grass"], uv_scale=(12.0, 12.0),
              spec_str=0.10, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 0.04, oz + 1.0), scale=(22.0, 0.10, 26.0)),
              color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["lw_cobble"], uv_scale=(6.0, 7.0),
              spec_str=0.18, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Stone pedestal at (ox, 0, oz - 7.5) for giant statue/curtain
    eng.queue("box", mat_trs((ox, oy + 0.65, oz - 7.5), scale=(7.6, 1.30, 6.2)),
              color=(0.76, 0.74, 0.70, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", mat_trs((ox, oy + 1.48, oz - 7.5), scale=(6.4, 0.36, 5.2)),
              color=(0.86, 0.84, 0.80, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Low stone balustrade + wooden fence flanks + pine trees framing the hill
    for side in (-1, 1):
        eng.queue("box", mat_trs((ox + side * 11.4, oy + 0.9, oz + 1.0), scale=(0.65, 1.8, 25.0)),
                  color=(0.82, 0.80, 0.76, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        for pz in (-11.0, -5.0, 1.0, 7.0):
            _draw_roblox_tree(eng, ox + side * 15.8, oz + pz, style="pine", scale=1.25)
    # Ground spotlights aiming up at the pedestal
    for sx in (-4.4, 4.4):
        eng.queue("box", mat_trs((ox + sx, oy + 0.35, oz - 2.2), (-32.0, -sx * 4.5, 0.0), scale=(0.85, 0.55, 0.95)),
                  color=(0.18, 0.20, 0.24, 1.0), mat_mode=MaterialMode.METAL)
        eng.queue("cyl", mat_trs((ox + sx, oy + 0.52, oz - 2.55), (58.0, -sx * 4.5, 0.0), scale=(0.34, 0.14, 0.34)),
                  color=(1.00, 0.96, 0.78, 1.0), emissive=1.45, mat_mode=MaterialMode.NEON)

    if night:
        return {
            "sun_dir": (-0.25, 0.55, -0.80),
            "sun_col": (0.40, 0.48, 0.74),
            "sky_amb": (0.22, 0.26, 0.42),
            "gnd_amb": (0.16, 0.18, 0.24),
            "fog_col": (0.11, 0.14, 0.24),
            "fog_density": 0.0034,
            "sky_key": "sky_coliseo",
            "pt_lights": [
                ((ox - 4.2, oy + 4.5, oz - 3.0), (1.08, 0.92, 0.64), 32.0),
                ((ox + 4.2, oy + 4.5, oz - 3.0), (1.08, 0.92, 0.64), 32.0),
                ((ox,       oy + 8.5, oz - 6.0), (1.00, 0.88, 0.68), 36.0),
                ((ox,       oy + 6.0, oz + 5.0), (0.86, 0.90, 1.00), 26.0),
            ],
        }
    return {
        "sun_dir": (0.36, 0.80, 0.46),
        "sun_col": (1.14, 1.06, 0.94),
        "sky_amb": (0.48, 0.54, 0.66),
        "gnd_amb": (0.38, 0.36, 0.32),
        "fog_col": (0.86, 0.92, 0.99),
        "fog_density": 0.0014,
        "sky_key": "sky_harbor",
        "pt_lights": [
            ((ox, oy + 8.5, oz - 4.0), (1.02, 0.96, 0.86), 32.0),
        ],
    }


# ---------------------------------------------------------------------------
# 4. DYNAMIC ENVIRONMENT (LAMPS, FOUNTAIN WATER, MOON & 3D PUFFY CLOUDS)
# ---------------------------------------------------------------------------
def draw_living_sky_clouds_v86(eng, t: float, origin: Tuple[float, float, float] = (0.0, 0.0, 0.0), night: bool = False) -> None:
    ox, oy, oz = origin
    ccol = (0.34, 0.38, 0.52, 0.88) if night else (0.98, 0.99, 1.00, 0.94)
    cloud_specs = [
        (-22.0, 26.0, -44.0, 1.2),
        ( 18.0, 29.0, -52.0, 1.35),
        ( -4.0, 31.0, -60.0, 1.15),
        ( 28.0, 24.0, -32.0, 0.95),
        (-28.0, 25.0, -24.0, 1.05),
    ]
    for idx, (cx, cy, cz, sc) in enumerate(cloud_specs):
        drift = ((cx + t * (0.45 + 0.08 * idx) + 36.0) % 72.0) - 36.0
        for dx, dy, dz, r in ((-1.8, 0.0, 0.0, 2.3), (0.0, 0.7, 0.3, 2.9), (1.9, -0.1, -0.2, 2.2), (0.3, 0.1, 1.2, 2.0)):
            eng.queue(
                "sphere",
                mat_trs((ox + drift + dx * sc, oy + cy + dy * sc, oz + cz + dz * sc), scale=(r * sc, r * 0.65 * sc, r * sc)),
                color=ccol, unlit=not night, cast_shadow=False, mat_mode=MaterialMode.SMOOTH_PLASTIC,
            )
    if night:
        # Crisp glowing full moon high behind the skyline
        eng.queue(
            "sphere",
            mat_trs((ox - 14.0, oy + 26.0, oz - 66.0), scale=(4.2, 4.2, 4.2)),
            color=(0.98, 0.96, 0.88, 1.0), emissive=1.4, unlit=True, cast_shadow=False, mat_mode=MaterialMode.NEON,
        )


def draw_living_town_dynamic(
    eng,
    t: float,
    zone: str,
    lit_lamps: bool = False,
    night: bool = False,
) -> None:
    if zone == "town_avenue":
        for lx, lz in [(-6.1, 11.0), (6.1, 11.0), (-6.1, -4.5), (6.1, -4.5), (-6.1, -19.5), (6.1, -19.5), (-11.0, -31.5), (11.0, -31.5)]:
            _draw_lamppost_v86(eng, lx, lz, lit=lit_lamps)
        # Animated fountain top water jet + sparkling droplets
        jet_h = 1.4 + 0.22 * math.sin(t * 5.2)
        eng.queue("cyl", mat_trs((0.0, 2.85 + jet_h * 0.5, -31.5), scale=(0.24, jet_h, 0.24)),
                  color=(0.56, 0.86, 1.0, 0.85), emissive=0.20, alpha=True, cast_shadow=False, mat_mode=MaterialMode.GLASS_JELLY)
        draw_living_sky_clouds_v86(eng, t, AVENUE_ORIGIN, night=night)
    elif zone == "hill_monument":
        ox, oy, oz = HILL_ORIGIN
        for lx, lz in [(-10.2, 9.0), (10.2, 9.0), (-10.2, -6.5), (10.2, -6.5)]:
            _draw_lamppost_v86(eng, ox + lx, oz + lz, lit=lit_lamps, y0=0.05)
        draw_living_sky_clouds_v86(eng, t, HILL_ORIGIN, night=night)


# ---------------------------------------------------------------------------
# 5. V8.6.1 MOON ANIMATOR R6 LOCOMOTION + UNIVERSAL MULTI-LAYER FACIAL DIRECTOR
# ---------------------------------------------------------------------------
def apply_r6_locomotion_v86(
    base_pose: Optional[R6Pose] = None,
    t: float = 0.0,
    speed_u_s: float = 2.6,
    dist_travelled: Optional[float] = None,
    reverse: bool = False,
    style: str = "walk",
    phase_offset: float = 0.0,
    scale: float = 1.0,
    arm_swing_l: float = 1.0,
    arm_swing_r: float = 1.0,
) -> R6Pose:
    """
    Continuous Moon Animator R6 locomotion solver (V8.6.1):
      - NEVER clamps phase to [0..1] (fixes frozen sliding legs on continuous/reverse walks!).
      - Distance-locked step cadence (`step_len = 1.48 * scale`) for zero foot-sliding.
      - 4-pose biomechanics (Contact -> Down/Cushion -> Passing -> Up/Push-off):
          * Shaped crisp stride wave (`0.86*sin + 0.14*sin(3*ph)`) + swing-leg lift bias.
          * Pelvic weight shift (`dx`), hip roll (`tr`), subtle toe turnout (`lly/rly`).
          * Double-frequency vertical bounce (`air_y`) + impact squash/stretch (`squash`).
          * Counter-rotating chest (`ty`) + 45ms lagged opposite arm swing (`ph_arm`).
          * Stabilized head overlap (`hy` counter-steer + lagged nod/tilt).
      - Distinct comedic backwards locomotion (`reverse=True`): cautious upright balance,
        outstretched balancing arms & periodic side-glances toward rearview mirrors!
    """
    if base_pose is None:
        p = R6Pose()
    else:
        p = R6Pose(**{k: getattr(base_pose, k) for k in R6Pose.__dataclass_fields__})

    step_len = max(0.85, 1.48 * max(0.5, scale))
    if dist_travelled is not None:
        raw_ph = (float(dist_travelled) / step_len) * math.pi + phase_offset
    else:
        raw_ph = (float(t) * max(1.6, abs(speed_u_s)) / step_len) * math.pi + phase_offset

    dir_s = -1.0 if reverse else 1.0
    ph = dir_s * raw_ph
    s1 = math.sin(ph)
    c1 = math.cos(ph)
    c2 = math.cos(2.0 * ph)
    stride = 0.86 * s1 + 0.14 * math.sin(3.0 * ph)

    leg_amp = {
        "walk": 38.0,
        "swagger": 42.0,
        "hurry": 43.0,
        "detective": 31.0,
        "celebrate_jog": 48.0,
    }.get(style, 38.0)

    # Crisp stance/swing leg articulation + subtle knee-lift bias on forward swing
    p.llx += stride * leg_amp - max(0.0, c1 * dir_s) * 6.5
    p.rlx += -stride * leg_amp - max(0.0, -c1 * dir_s) * 6.5
    p.llz = -3.2 - max(0.0, s1) * 2.4
    p.rlz =  3.2 + max(0.0, -s1) * 2.4
    p.lly = -4.0 + s1 * 3.0
    p.rly =  4.0 + s1 * 3.0

    # Pelvic weight shift, hip roll, vertical step bounce & contact squash/stretch
    p.dx += s1 * 0.075
    p.tr += -s1 * 4.5
    bounce_amp = 0.22 if style == "celebrate_jog" else (0.10 if style == "detective" else 0.135)
    p.air_y += (0.5 - 0.5 * c2) * bounce_amp
    p.squash += -0.028 * c2

    # 45ms lagged opposite arm swing + counter-rotating torso
    ph_arm = ph - dir_s * 0.32
    s_arm = math.sin(ph_arm)
    if not reverse:
        lean = 11.5 if style == "detective" else (7.5 if style == "celebrate_jog" else 5.8)
        p.tp += lean + (0.5 - 0.5 * c2) * 2.4
        p.ty += s1 * 10.5
        arm_amp = 42.0 if style == "celebrate_jog" else (37.0 if style == "swagger" else 34.0)
        p.lax += -10.0 - s_arm * arm_amp * arm_swing_l
        p.rax += -10.0 + s_arm * arm_amp * arm_swing_r
        p.laz = -12.5 - abs(s_arm) * 4.0
        p.raz =  12.5 + abs(s_arm) * 4.0
    else:
        # Cautious comedic backwards balance + checking side rearview mirrors!
        p.tp += -3.2 + math.sin(2.0 * raw_ph) * 2.2
        p.ty += s1 * 8.5
        p.lax += -24.0 - s_arm * 25.0 * arm_swing_l
        p.rax += -24.0 + s_arm * 25.0 * arm_swing_r
        p.laz = -16.0 - abs(s_arm) * 3.0
        p.raz =  16.0 + abs(s_arm) * 3.0
        p.hy += math.sin(raw_ph * 0.55) * 9.0

    # Stabilized expressive head overlap (~32ms lag; counter-steers chest twist!)
    ph_hd = ph - dir_s * 0.24
    p.hy += -s1 * 5.8
    p.hp += -math.cos(2.0 * ph_hd) * 2.2
    p.hr += math.sin(ph_hd) * 3.2
    p.h_oy += max(0.0, -c2) * 0.018
    return p


def _load_rgba_512_v86(png_path: str) -> np.ndarray:
    im = Image.open(png_path).convert("RGBA")
    if im.size != (512, 512):
        im = im.resize((512, 512), Image.Resampling.LANCZOS)
    return np.array(im, dtype=np.uint8)


def _register_norm_viseme_v86(rig, mkey: str, src_mouth_arr: np.ndarray, target_cy: int = 368, sc: float = 1.0) -> None:
    norm = _normalize_mouth_layer(src_mouth_arr, target_cy=target_cy)
    if abs(sc - 1.0) > 0.01:
        ys, xs = np.where(norm[:, :, 3] > 20)
        if len(xs) > 10:
            y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
            spr = Image.fromarray(norm[y0:y1, x0:x1], mode="RGBA")
            nw = max(14, int(round(spr.size[0] * sc)))
            nh = max(12, int(round(spr.size[1] * sc)))
            spr = spr.resize((nw, nh), Image.Resampling.LANCZOS)
            c = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
            left = max(4, min(508 - nw, 256 - nw // 2))
            top = max(210, min(508 - nh, target_cy - nh // 2))
            c.alpha_composite(spr, (left, top))
            norm = np.array(c, dtype=np.uint8)
    rig.mouths[mkey] = rig._upload(norm)
    rig.mouths_cpu[mkey] = norm


def register_v86_custom_decal(
    rig,
    reg_key: str,
    png_path: str,
    is_female: bool = False,
    keep_mustache_on_eyes: bool = False,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Register a studio-extracted 512x512 RGBA face decal into `eng.face_rig`:
      - Uses real illustrated female curved eyelashes (`v86_fem_blink_tex`) when `is_female=True`!
      - Keeps wide mustaches (`keep_mustache_on_eyes=True`) permanently intact on BOTH `eyes`
        and `blink` layers so direct-dialogue lip-sync NEVER deletes a character's mustache!
    """
    raw = _load_rgba_512_v86(png_path)
    eyes, brows, mouth, _sw, has_b, meta = decompose_face_decal(reg_key, raw)

    # Pick authentic character-gender blink layer
    if is_female and hasattr(rig, "v86_fem_blink_tex"):
        bl_arr = rig.v86_fem_blink_arr.copy()
        bl_tex = rig.v86_fem_blink_tex
    else:
        bl_arr = rig.layers["kiro_open_curious"]["cpu"][1].copy()
        bl_tex = rig.layers["kiro_open_curious"]["blink_tex"]

    if keep_mustache_on_eyes:
        # Move any wide dark mustache component (`w >= 170`, `y >= 260`) from mouth -> eyes & blink!
        lab, n = _label_components_fast(mouth[:, :, 3] > 20)
        moved = False
        new_mouth = np.zeros_like(mouth)
        for k in range(1, n + 1):
            m = (lab == k) & (mouth[:, :, 3] > 6)
            ys, xs = np.where(m)
            if len(xs) < 10:
                continue
            w_c = int(xs.max()) - int(xs.min())
            cy_c = float(ys.mean())
            if w_c >= 165 and cy_c >= 260.0:
                eyes[m] = mouth[m]
                bl_arr[m] = mouth[m]
                moved = True
            else:
                new_mouth[m] = mouth[m]
        if moved:
            mouth = new_mouth
            bl_tex = rig._upload(bl_arr)
            # Keep mouth anchor right under the mustache!
            meta["mouth_cy"] = 0.82

    m_tex = rig._upload(mouth)
    rig.mouths[reg_key] = m_tex
    rig.mouths_cpu[reg_key] = mouth
    rig.layers[reg_key] = {
        "eyes_tex": rig._upload(eyes),
        "blink_tex": bl_tex,
        "brows_tex": rig._upload(brows) if has_b else rig.empty_tex,
        "mouth_tex": m_tex,
        "has_sep_brows": has_b,
        "meta": meta,
        "cpu": (eyes, bl_arr, brows, mouth),
    }
    return eyes, brows, mouth


def register_v86_universal_faces(eng) -> None:
    """
    Register the full V8.6.1 studio 2D expression palette & real gender/archetype viseme mouths
    (100 % illustrated decals from `assets_roblox_catalog/faces/` & `faces_ugc_v5/`, ZERO PIL.ImageDraw!).
    """
    rig = eng.face_rig
    if getattr(rig, "_v86_universal_faces_ready", False):
        return

    faces_dir = os.path.join(_CATALOG_DIR, "faces")

    # 1. Real artist-illustrated female closed curved eyelashes from `mia_risa_dulce.png` (fallback: `nube_blink`)
    mia_risa_p = os.path.join(faces_dir, "mia_risa_dulce.png")
    if os.path.isfile(mia_risa_p):
        mia_raw = _load_rgba_512_v86(mia_risa_p)
        fem_bl_eyes, _fb, _fm, _fsw, _fhb, _fmeta = decompose_face_decal("mia_risa_dulce", mia_raw)
        rig.v86_fem_blink_arr = fem_bl_eyes
        rig.v86_fem_blink_tex = rig._upload(fem_bl_eyes)
    else:
        rig.v86_fem_blink_arr = rig.layers["nube_happy"]["cpu"][1].copy()
        rig.v86_fem_blink_tex = rig.layers["nube_happy"]["blink_tex"]

    # 2. Load Kiro's 9 @Baamcito studio decals + 8 Female Roblox Gacha/Anime studio decals
    kiro_baam_keys = (
        "kiro_baam_picara_dientes",
        "kiro_baam_aguantando_risa",
        "kiro_baam_congelado_espera",
        "kiro_baam_curioso_dientitos",
        "kiro_baam_karma_sobrado",
        "kiro_baam_panico_alma",
        "kiro_baam_cortocircuito_mareo",
        "kiro_baam_tieso_grunon",
        "kiro_baam_sonrojo_timido",
    )
    for k in kiro_baam_keys:
        p = os.path.join(faces_dir, f"{k}.png")
        if os.path.isfile(p) and k not in rig.layers:
            register_v86_custom_decal(rig, k, p, is_female=False)

    fem_keys = (
        "mia_base_blush",
        "mia_sonrisa_tierna",
        "mia_risa_dulce",
        "mia_shock_blanco",
        "mia_sonrojo_explosivo",
        "mia_picara_wink",
        "mama_alegre",
        "mama_troleando",
        "girl_classmate_cute",
    )
    fem_mouths: Dict[str, np.ndarray] = {}
    for k in fem_keys:
        p = os.path.join(faces_dir, f"{k}.png")
        if os.path.isfile(p):
            if k not in rig.layers:
                _e, _b, m_arr = register_v86_custom_decal(rig, k, p, is_female=True)
                fem_mouths[k] = m_arr
            else:
                fem_mouths[k] = rig.layers[k]["cpu"][3]

    # 3. Register normalized studio viseme mouths for ALL voice archetypes (`fem__*`, `male__*`, `mustache__*`)
    if "mia_base_blush" in fem_mouths:
        _register_norm_viseme_v86(rig, "fem__closed", fem_mouths["mia_base_blush"], target_cy=366, sc=0.92)
    elif "nube__closed" in rig.mouths:
        rig.mouths["fem__closed"] = rig.mouths["nube__closed"]
    if "mia_sonrisa_tierna" in fem_mouths:
        _register_norm_viseme_v86(rig, "fem__small", fem_mouths["mia_sonrisa_tierna"], target_cy=368, sc=0.86)
    elif "nube__small" in rig.mouths:
        rig.mouths["fem__small"] = rig.mouths["nube__small"]
    if "mia_risa_dulce" in fem_mouths:
        _register_norm_viseme_v86(rig, "fem__open", fem_mouths["mia_risa_dulce"], target_cy=370, sc=1.02)
    elif "nube__open" in rig.mouths:
        rig.mouths["fem__open"] = rig.mouths["nube__open"]
    if "mia_shock_blanco" in fem_mouths:
        _register_norm_viseme_v86(rig, "fem__round", fem_mouths["mia_shock_blanco"], target_cy=370, sc=1.08)
    elif "nube__round" in rig.mouths:
        rig.mouths["fem__round"] = rig.mouths["nube__round"]

    # Male secondary character visemes
    rig.mouths["male__closed"] = rig.mouths.get("beto__closed", rig.mouths["kiro__closed"])
    rig.mouths["male__small"] = rig.mouths.get("beto__small", rig.mouths["kiro__small"])
    rig.mouths["male__open"] = rig.mouths.get("beto__open", rig.mouths["kiro__open"])
    rig.mouths["male__round"] = rig.mouths.get("rocco__round", rig.mouths["kiro__round"])

    # Lower-placed compact visemes for mustachioed characters (sits cleanly BELOW mustache at cy=424!)
    if "rocco__small" in rig.mouths_cpu:
        _register_norm_viseme_v86(rig, "mustache__small", rig.mouths_cpu["rocco__small"], target_cy=424, sc=0.68)
    else:
        rig.mouths["mustache__small"] = rig.mouths["rocco__small"]
    if "rocco__open" in rig.mouths_cpu:
        _register_norm_viseme_v86(rig, "mustache__open", rig.mouths_cpu["rocco__open"], target_cy=428, sc=0.72)
    else:
        rig.mouths["mustache__open"] = rig.mouths["rocco__open"]
    if "rocco__round" in rig.mouths_cpu:
        _register_norm_viseme_v86(rig, "mustache__round", rig.mouths_cpu["rocco__round"], target_cy=426, sc=0.66)
    else:
        rig.mouths["mustache__round"] = rig.mouths["rocco__round"]

    rig._v86_universal_faces_ready = True


def _pick_viseme_from_word_v86(word: str, rms: float, t: float) -> str:
    """Pick crisp Spanish phonetic viseme (`closed`/`small`/`round`/`open`) from active aligned word + 30fps RMS."""
    if rms < 0.032:
        return "closed"
    w = (word or "").lower()
    has_round = any(ch in w for ch in ("o", "ó", "u", "ú"))
    has_open = any(ch in w for ch in ("a", "á", "e", "é"))
    if rms > 0.24:
        if has_round and not has_open:
            return "round"
        if has_round and (int(t * 14.0) % 3 == 0):
            return "round"
        return "open"
    if rms > 0.11:
        return "round" if (has_round and (int(t * 12.0) % 2 == 0)) else "small"
    return "small"


_CLOSED_EYE_EXPRS = (
    "aguanta_risa",
    "aguantando_risa",
    "happy_squint",
    "risa_dulce",
    "cortocircuito_mareo",
    "sigh_closed",
)
_NO_BLINK_EXPRS = (
    "susto",
    "shock",
    "panico",
    "pena",
    "jawdrop",
    "cortocircuito",
    "aguanta_risa",
    "aguantando_risa",
    "risa_dulce",
)


def eval_v86_character_face(
    expr: str,
    t: float,
    char_pos: Tuple[float, float, float],
    char_yaw: float,
    look_target: Tuple[float, float, float],
    seed: float = 0.0,
    voice_bank: str = "kiro",         # "kiro" | "fem" | "male" | "mustache"
    speaking: bool = False,           # True ONLY when direct_dialogue=True AND char==speaker!
    rms: float = 0.0,
    rms_prev: float = 0.0,
    active_word: str = "",
    mood: str = "neutral",            # "confident"|"detective"|"angry"|"shock"|"laugh"|"blush_shame"|"neutral"
    beat_dt: float = -1.0,            # Time since last expression swap/cut -> triggers face_pop + blink-on-cut!
    fx_kind: str = "none",            # "none"|"sweat"|"anger_vein"|"gloom"
    fx_dt: float = 0.0,
    blush_boost: float = 0.0,
    gloom_tint: float = 0.0,
    wink_r: bool = False,
    glance_mirrors: bool = False,
    shout_override: bool = False,
    laugh_tag: bool = False,
) -> FaceRigState:
    """
    Universal V8.6.1 30fps GPU Facial Acting Director:
      - Live 3D eye-gaze tracking + organic micro-saccades (disabled automatically on closed-eye decals).
      - Pixar blink-on-expression-swap + natural 16ms L/R asymmetric blinks (suppressed on wide shock faces).
      - Expressive independent Left/Right eyebrows (`brow_l`, `brow_r`) with syllable accent lift.
      - Multi-viseme 30fps lip-sync strictly gated to `speaking=True` (`direct_dialogue=True` ONLY!).
      - Animated GPU facial FX (`sweat`, `anger_vein`, `gloom`), elastic `face_pop` & shock `eye_tremble`.
    """
    st = FaceRigState(expr=expr)
    low_e = expr.lower()
    is_closed_eyes = any(tag in low_e for tag in _CLOSED_EYE_EXPRS)
    suppress_blink = any(tag in low_e for tag in _NO_BLINK_EXPRS)

    # 1. Live 3D eye gaze + micro-saccades (+ side rearview mirror checks when walking backwards!)
    if not is_closed_eyes:
        gx, gy = compute_gaze_uv(char_pos, char_yaw, look_target, t, seed=seed, strength=1.0)
        if glance_mirrors:
            gx = max(-0.028, min(0.028, gx + math.sin(t * 2.8 + seed) * 0.015))
        st.gaze_x, st.gaze_y = gx, gy

    # 2. Asymmetric organic blinks + Pixar blink-on-expression-swap (0.13s)
    force_bl = beat_dt if (0.0 <= beat_dt <= 0.13 and not suppress_blink) else -1.0
    if not suppress_blink:
        per = 3.1 + (seed % 0.9)
        st.blink_l = natural_blink_curve(t, period=per, phase=seed, force_blink_dt=force_bl)
        st.blink_r = natural_blink_curve(t - 0.016, period=per, phase=seed, force_blink_dt=force_bl)
    if wink_r:
        st.blink_r = 1.0
        st.blink_l = min(st.blink_l, 0.15)

    # 3. Elastic face pop on cuts & expression swaps (0.17s)
    if 0.0 <= beat_dt <= 0.17:
        st.face_pop = 1.0 - (beat_dt / 0.17)

    # 4. Expressive independent Left & Right Eyebrows + micro-motion + shock eye tremble
    br_wave = math.sin(t * 2.4 + seed) * 0.004
    if mood == "detective":
        # Classic skeptical asymmetric DreamWorks/Pixar brow!
        st.brow_l = (0.0, -0.012 + br_wave, 1.00,  8.0)
        st.brow_r = (0.0,  0.028 - br_wave, 1.05, -9.0)
    elif mood == "confident":
        st.brow_l = (0.0,  0.012 + br_wave, 1.02, -4.0)
        st.brow_r = (0.0,  0.018 + br_wave, 1.02,  5.0)
    elif mood == "angry":
        ap = abs(math.sin(t * 8.0 + seed)) * 0.006
        st.brow_l = (0.0, -0.020 - ap, 1.05,  13.0)
        st.brow_r = (0.0, -0.020 - ap, 1.05, -13.0)
    elif mood == "shock":
        st.brow_l = (0.0,  0.032, 1.04, -9.0)
        st.brow_r = (0.0,  0.032, 1.04,  9.0)
        st.eye_sx, st.eye_sy = 1.06, 1.08
        st.eye_tremble_x = math.sin(t * 54.0 + seed) * 0.0042
        st.eye_tremble_y = math.cos(t * 46.0 + seed) * 0.0032
    elif mood == "blush_shame":
        st.brow_l = (0.0,  0.014, 1.00, -10.0)
        st.brow_r = (0.0,  0.014, 1.00,  10.0)
        st.eye_tremble_x = math.sin(t * 44.0 + seed) * 0.0032
        st.eye_tremble_y = math.cos(t * 38.0 + seed) * 0.0024
    elif mood == "laugh":
        lb = abs(math.sin(t * 12.0 + seed)) * 0.012
        st.brow_l = (0.0,  0.018 + lb, 1.03, -5.0)
        st.brow_r = (0.0,  0.018 + lb, 1.03,  5.0)
        st.eye_tremble_y = math.sin(t * 24.0 + seed) * 0.0035
    else:
        st.brow_l = (0.0, br_wave, 1.0, 0.0)
        st.brow_r = (0.0, br_wave, 1.0, 0.0)

    # 5. Multi-viseme 30fps lip-sync ONLY on `direct_dialogue=True`!
    if speaking:
        speak_acc = max(0.0, rms - rms_prev)
        env = max(0.0, min(1.0, rms * 1.45))
        if laugh_tag:
            bounce = min(1.0, rms * 1.55)
            st.mouth_key = f"{voice_bank}__open"
            st.mouth_sx = 0.94 + bounce * 0.16
            st.mouth_sy = 0.80 + bounce * 0.34
            st.mouth_dy = -0.006 * bounce
            st.blink_l = max(st.blink_l, 0.88)
            st.blink_r = max(st.blink_r, 0.88)
        else:
            vis = _pick_viseme_from_word_v86(active_word, rms, t)
            if vis == "closed":
                # Preserve character's resting closed mouth cleanly (never swap mustache!)
                st.mouth_key = "" if voice_bank == "mustache" else f"{voice_bank}__closed"
                st.mouth_sx, st.mouth_sy = 1.0, 1.0
            elif vis == "small":
                st.mouth_key = f"{voice_bank}__small"
                st.mouth_sx = 0.94 + env * 0.12
                st.mouth_sy = 0.84 + env * 0.24
            elif vis == "round":
                st.mouth_key = f"{voice_bank}__round"
                st.mouth_sx = 0.90 + env * 0.12
                st.mouth_sy = 0.88 + env * 0.26
                st.mouth_dy = -0.005 * env
            else:  # "open"
                if shout_override and voice_bank == "fem":
                    st.mouth_key = "fem__shout"
                else:
                    st.mouth_key = f"{voice_bank}__open"
                st.mouth_sx = 0.96 + env * 0.14
                st.mouth_sy = 0.84 + env * 0.30
                st.mouth_dy = -0.006 * env
        # Expressive eyebrow accent lift & micro-pop on stressed syllables!
        if speak_acc > 0.025:
            lift = min(0.020, speak_acc * 0.085)
            st.brow_l = (st.brow_l[0], st.brow_l[1] + lift, st.brow_l[2], st.brow_l[3])
            st.brow_r = (st.brow_r[0], st.brow_r[1] + lift, st.brow_r[2], st.brow_r[3])
            st.face_pop = max(st.face_pop, min(0.45, speak_acc * 1.4))

    # 6. Animated GPU Facial FX (`sweat`, `anger_vein`, `gloom`)
    if fx_kind == "sweat" and fx_dt >= 0.0:
        ent = ease_back_out(min(1.0, fx_dt / 0.18), s=1.6)
        slide = -0.068 * ease_cubic_out(min(1.0, (fx_dt % 1.35) / 1.15))
        st.fx_kind = "sweat"
        st.fx_scale = max(0.30, ent)
        st.fx_dy = slide
        st.fx_alpha = min(1.0, fx_dt / 0.08)
    elif fx_kind == "anger_vein" and fx_dt >= 0.0:
        ent = ease_back_out(min(1.0, fx_dt / 0.14), s=1.8)
        st.fx_kind = "anger_vein"
        st.fx_scale = max(0.35, ent) * (1.0 + math.sin(t * 20.0) * 0.16)
        st.fx_alpha = min(1.0, fx_dt / 0.08)
    elif fx_kind == "gloom" and fx_dt >= 0.0:
        st.fx_kind = "gloom"
        st.fx_dy = -0.025 * math.sin(t * 3.0)
        st.fx_alpha = min(0.85, fx_dt / 0.25)

    st.blush_boost = float(blush_boost)
    st.gloom_tint = float(gloom_tint)
    return st


# ---------------------------------------------------------------------------
# 6. AUTONOMOUS TOWN LIFE (PEDESTRIANS, CLASSMATES, VEHICLES, DOG + SAFETY GUARD)
# ---------------------------------------------------------------------------
_BG_FEMALE_HAIRS = [
    ("cat_75899827898381_baddie_wavy_brown", "hair_baddie_highlights"),
    ("cat_106930030080665_curly_doll_blonde", "hair_doll_blonde"),
    ("cat_13251161977_braided_ponytail_brown", "hair_braid_cocoa"),
    ("cat_80925007114760_moe_princess_black", "hair_moe_black"),
    ("cat_92665221022756_blowout_brown", "hair_blowout_brown"),
]
_BG_FEMALE_FACES = ("mia_sonrisa_tierna", "girl_classmate_cute", "nube_happy", "mia_base_blush", "crowd_ugc_1", "crowd_ugc_3")
_BG_MALE_FACES = ("crowd_ugc_0", "beto_chill", "crowd_ugc_2", "crowd_ugc_4", "crowd_ugc_5", "kiro_open_curious")
_BG_SKINS = [
    (0.98, 0.85, 0.73),
    (0.92, 0.74, 0.58),
    (0.86, 0.67, 0.52),
    (0.99, 0.88, 0.78),
    (0.95, 0.80, 0.66),
]


def _draw_mini_rearview_glasses(eng, head_m: np.ndarray, gold: bool = False) -> None:
    """Compact 3D rearview mirror headband/glasses positioned above eyes (`y=0.32`)."""
    fcol = (0.96, 0.78, 0.22, 1.0) if gold else (0.18, 0.20, 0.26, 1.0)
    eng.queue("box", head_m @ mat_trs((0.0, 0.32, 0.56), scale=(1.12, 0.14, 0.14)), color=fcol, mat_mode=MaterialMode.METAL)
    for sx in (-1, 1):
        # Mirror stalk sticking out horizontally with angled reflective silver mirror!
        eng.queue("box", head_m @ mat_trs((sx * 0.76, 0.32, 0.50), scale=(0.46, 0.08, 0.08)), color=fcol, mat_mode=MaterialMode.METAL)
        eng.queue("box", head_m @ mat_trs((sx * 0.98, 0.36, 0.44), (0.0, sx * -26.0, 0.0), scale=(0.28, 0.36, 0.08)),
                  color=(0.82, 0.94, 1.00, 1.0), emissive=0.18, spec_str=0.95, mat_mode=MaterialMode.METAL)


def draw_living_citizen_v86(
    eng,
    idx: int,
    pos: Tuple[float, float, float],
    yaw: float,
    t: float,
    mode: str = "walk",
    walk_phase: float = 0.0,
    is_female: bool = False,
    rearview_glasses: bool = False,
    carry_bag: bool = False,
    hold_mirror: bool = False,
    scale: float = 0.95,
    walk_reverse: Optional[bool] = None,
    dist_travelled: Optional[float] = None,
    speed_u_s: float = 2.2,
) -> Dict[str, object]:
    """Full V8.6.1 ground-fixed R6 living background citizen with real Moon Animator stride & varied studio faces."""
    p = R6Pose()
    ph = idx * 1.37
    if mode == "walk":
        is_rev = (walk_phase < 0.0) if walk_reverse is None else bool(walk_reverse)
        p = apply_r6_locomotion_v86(
            p,
            t=t,
            speed_u_s=speed_u_s,
            dist_travelled=dist_travelled,
            reverse=is_rev,
            style="walk",
            phase_offset=ph,
            scale=scale,
            arm_swing_l=1.0,
            arm_swing_r=0.35 if carry_bag else 1.0,
        )
        if carry_bag:
            p.rax = -26.0 + math.sin(t * 4.5 + ph) * 8.0
    elif mode in ("sit_bench", "sit_desk"):
        p.llx, p.rlx = -88.0, -88.0
        p.tp = 5.0 if mode == "sit_desk" else 2.0
        p.lax, p.laz = -36.0, -10.0
        p.rax, p.raz = (-62.0 if hold_mirror else -38.0) + math.sin(t * 2.6 + ph) * 8.0, 10.0
        p.hy = math.sin(t * 1.4 + ph) * 9.0
    elif mode == "celebrate_spin":
        cy_j = (t * 1.6 + ph) % 1.0
        p.air_y = math.sin(cy_j * math.pi) * 0.72
        p.root_ry = cy_j * 360.0 if cy_j < 0.75 else 0.0
        p.tp = -4.0
        p.lax, p.laz = -138.0 + math.sin(t * 11.0 + ph) * 14.0, -24.0
        p.rax, p.raz = -138.0 - math.sin(t * 11.0 + ph) * 14.0, 24.0
        p.llx, p.rlx = -14.0, 14.0
    elif mode == "sweep":
        sw = math.sin(t * 3.8 + ph)
        p.tp = 10.0
        p.lax, p.laz = -48.0 + sw * 16.0, 10.0
        p.rax, p.raz = -48.0 - sw * 16.0, -10.0
    else:  # crowd_circle / stand alert
        b = math.sin(t * 2.5 + ph)
        p.tp = 3.0 + b * 1.5
        p.lax, p.laz = -16.0, -10.0
        p.rax, p.raz = (-68.0 if hold_mirror else -16.0), 10.0
        p.hy = math.sin(t * 1.7 + ph) * 9.0

    eff_yaw = yaw + p.root_ry
    ry_rad = math.radians(eff_yaw)
    sy, cy = math.sin(ry_rad), math.cos(ry_rad)
    wx = pos[0] + (p.dx * cy + p.dz * sy) * scale
    wz = pos[2] + (-p.dx * sy + p.dz * cy) * scale

    sq = max(-0.12, min(0.14, p.squash))
    sq_y = 1.0 + sq
    sq_xz = 1.0 / math.sqrt(sq_y)
    torso_l = mat_trs((0.0, 2.0, 0.0), (p.tp, p.ty, p.tr), (sq_xz, sq_y, sq_xz))
    l_leg_l = mat_trs((-0.50, 0.0, 0.0), (p.llx, p.lly, p.llz))
    r_leg_l = mat_trs((0.50, 0.0, 0.0), (p.rlx, p.rly, p.rlz))
    root_b = mat_trs((wx, pos[1], wz), (0.0, eff_yaw, 0.0), (scale, scale, scale))
    if mode == "sit_desk":
        gfix = -0.78 * scale
    elif mode == "sit_bench":
        gfix = -0.74 * scale
    else:
        gfix = _solve_ground_fix(root_b, torso_l, l_leg_l, r_leg_l, pos[1], p.air_y, 0.0, 0.0)
    root = mat_trs((wx, pos[1] + gfix + (0.0 if mode in ("sit_bench", "sit_desk") else p.air_y * scale), wz), (0.0, eff_yaw, 0.0), (scale, scale, scale))
    torso_p = root @ torso_l

    si = idx % 8
    cloth = getattr(eng, "cloth", {})
    t_tex = cloth.get(f"crowd_{si}_torso") or cloth.get(f"crowd_torso_{si}")
    a_tex = cloth.get(f"crowd_{si}_arm") or cloth.get(f"crowd_arm_{si}")
    l_tex = cloth.get(f"crowd_{si}_leg") or cloth.get("crowd_leg")

    # Torso, legs, arms
    eng.queue("r6_torso", torso_p @ mat_trs((0.0, 1.0, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=t_tex, spec_str=0.18, mat_mode=MaterialMode.FABRIC)
    for leg_l in (l_leg_l, r_leg_l):
        eng.queue("r6_limb", (torso_p @ leg_l) @ mat_trs((0.0, -1.0, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=l_tex, spec_str=0.16, mat_mode=MaterialMode.FABRIC)
    l_arm_m = torso_p @ mat_trs((-1.48, 1.50, 0.0), (p.lax, 0.0, p.laz))
    r_arm_m = torso_p @ mat_trs(( 1.48, 1.50, 0.0), (p.rax, 0.0, p.raz))
    eng.queue("r6_limb", l_arm_m @ mat_trs((0.0, -0.50, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=a_tex, spec_str=0.18, mat_mode=MaterialMode.FABRIC)
    eng.queue("r6_limb", r_arm_m @ mat_trs((0.0, -0.50, 0.0)), color=(1.0, 1.0, 1.0, 1.0), tex=a_tex, spec_str=0.18, mat_mode=MaterialMode.FABRIC)

    if carry_bag:
        bcol = [(0.92, 0.36, 0.44, 1.0), (0.28, 0.64, 0.90, 1.0), (0.94, 0.78, 0.28, 1.0)][idx % 3]
        eng.queue("box", r_arm_m @ mat_trs((0.15, -1.65, 0.10), scale=(0.45, 0.85, 0.72)), color=bcol, mat_mode=MaterialMode.FABRIC)
    if hold_mirror:
        eng.queue("cyl", r_arm_m @ mat_trs((0.0, -1.52, 0.25), scale=(0.06, 0.45, 0.06)), color=(0.36, 0.24, 0.16, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("cyl", r_arm_m @ mat_trs((0.0, -1.85, 0.25), (90.0, 0.0, 0.0), scale=(0.34, 0.08, 0.34)),
                  color=(0.82, 0.94, 1.0, 1.0), emissive=0.16, spec_str=0.95, mat_mode=MaterialMode.METAL)

    # Head & varied expressive face with live gaze & natural blinks
    sk = _BG_SKINS[idx % len(_BG_SKINS)]
    head_c = (sk[0], sk[1], sk[2], 1.0)
    eng.queue("cyl", torso_p @ mat_trs((0.0, 2.02, 0.0), scale=(0.46, 0.22, 0.46)), color=head_c, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    head_m = torso_p @ mat_trs((0.0, 2.58 + p.h_oy, p.h_oz), (p.hp, p.hy, p.hr))
    eng.queue("r6_head", head_m, color=head_c, spec_str=0.30, mat_mode=MaterialMode.SMOOTH_PLASTIC)

    if hasattr(eng, "face_rig_queue"):
        rig_layers = getattr(getattr(eng, "face_rig", None), "layers", {})
        cands = _BG_FEMALE_FACES if is_female else _BG_MALE_FACES
        avail = [c for c in cands if c in rig_layers]
        fk = avail[idx % len(avail)] if avail else ("crowd_ugc_0" if "crowd_ugc_0" in rig_layers else "kiro_open_curious")
        per = 3.2 + (idx % 4) * 0.4
        bl_l = natural_blink_curve(t, period=per, phase=ph)
        bl_r = natural_blink_curve(t - 0.016, period=per, phase=ph)
        gx = math.sin(t * 2.4 + ph) * (0.018 if rearview_glasses else 0.008)
        gy = math.cos(t * 1.5 + ph) * 0.005
        eng.face_rig_queue.append(
            (head_m @ mat_trs((0.0, -0.02, 0.0)), FaceRigState(expr=fk, blink_l=bl_l, blink_r=bl_r, gaze_x=gx, gaze_y=gy))
        )

    # Sculpted UGC hair (female 2-part OR male V6)
    if is_female:
        hm, htk = _BG_FEMALE_HAIRS[idx % len(_BG_FEMALE_HAIRS)]
        if f"{hm}_head" in eng.meshes and f"{hm}_drape" in eng.meshes:
            htex = eng.tex.get(htk)
            eng.queue(f"{hm}_head", head_m, color=(1.0, 1.0, 1.0, 1.0), tex=htex, spec_str=0.20, rim_str=0.26, double_sided=True, mat_mode=MaterialMode.SMOOTH_PLASTIC)
            drape_m = torso_p @ mat_trs((0.0, 2.58, 0.0), (p.hp * 0.12, p.hy * 0.35, p.hr * 0.15))
            eng.queue(f"{hm}_drape", drape_m, color=(1.0, 1.0, 1.0, 1.0), tex=htex, spec_str=0.20, rim_str=0.26, double_sided=True, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        else:
            eng.queue("v6_hair_nube", head_m, color=(0.30, 0.20, 0.14, 1.0), tex=eng.tex.get("hair"), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    else:
        m_hairs = ("v6_hair_beto", "v6_hair_dante", "v6_hair_rocco")
        hcols = [(0.24, 0.16, 0.10, 1.0), (0.14, 0.14, 0.18, 1.0), (0.48, 0.32, 0.18, 1.0)]
        eng.queue(m_hairs[idx % len(m_hairs)], head_m, color=hcols[idx % len(hcols)], tex=eng.tex.get("hair"), spec_str=0.30, mat_mode=MaterialMode.SMOOTH_PLASTIC)
        if idx % 3 == 0 and "v6_cap_beto" in eng.meshes:
            cap_cols = [(0.18, 0.46, 0.82, 1.0), (0.82, 0.24, 0.24, 1.0), (0.24, 0.64, 0.42, 1.0)]
            eng.queue("v6_cap_beto", head_m, color=cap_cols[idx % len(cap_cols)], mat_mode=MaterialMode.FABRIC)

    if rearview_glasses:
        _draw_mini_rearview_glasses(eng, head_m, gold=False)

    return {
        "id": f"bg_cit_{idx}",
        "char_id": f"bg_cit_{idx}",
        "kind": "citizen",
        "seated": mode in ("sit_desk", "sit_bench"),
        "pos": (wx, pos[1], wz),
    }


def draw_living_vehicle_v86(
    eng,
    pos: Tuple[float, float, float],
    yaw: float,
    t: float,
    body_col: Tuple[float, float, float, float] = (0.26, 0.64, 0.88, 1.0),
    drive_reverse: bool = False,
) -> None:
    """Stylized blocky Roblox Studio town car with spinning wheels, headlights & glowing reverse lights."""
    m = mat_trs((pos[0], pos[1], pos[2]), (0.0, yaw, 0.0))
    # Lower chassis & upper cabin
    eng.queue("box", m @ mat_trs((0.0, 1.15, 0.0), scale=(3.2, 1.35, 6.4)), color=body_col, spec_str=0.52, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 2.38, -0.35), scale=(2.85, 1.25, 3.2)), color=(0.95, 0.96, 0.98, 1.0), spec_str=0.45, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Front & rear tinted windshields
    eng.queue("box", m @ mat_trs((0.0, 2.36, 1.28), scale=(2.55, 0.92, 0.08)), color=(0.56, 0.78, 0.94, 1.0), spec_str=0.85, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", m @ mat_trs((0.0, 2.36, -1.98), scale=(2.55, 0.92, 0.08)), color=(0.56, 0.78, 0.94, 1.0), spec_str=0.85, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Bumpers
    eng.queue("box", m @ mat_trs((0.0, 0.62, 3.24), scale=(3.28, 0.36, 0.24)), color=(0.78, 0.80, 0.84, 1.0), mat_mode=MaterialMode.METAL)
    eng.queue("box", m @ mat_trs((0.0, 0.62, -3.24), scale=(3.28, 0.36, 0.24)), color=(0.78, 0.80, 0.84, 1.0), mat_mode=MaterialMode.METAL)
    # Headlights (+Z) & Taillights / Bright white Reverse Lights (-Z)
    for sx in (-1.05, 1.05):
        eng.queue("box", m @ mat_trs((sx, 1.18, 3.22), scale=(0.56, 0.34, 0.12)),
                  color=(1.0, 0.96, 0.74, 1.0), emissive=0.85, mat_mode=MaterialMode.NEON)
        tcol = (1.0, 1.0, 0.96, 1.0) if drive_reverse else (0.94, 0.18, 0.20, 1.0)
        eng.queue("box", m @ mat_trs((sx, 1.18, -3.22), scale=(0.58, 0.34, 0.12)),
                  color=tcol, emissive=1.15 if drive_reverse else 0.65, mat_mode=MaterialMode.NEON)
    # 4 Spinning wheels
    spin = (-t * 280.0) if drive_reverse else (t * 280.0)
    for sx in (-1.62, 1.62):
        for sz in (-1.95, 1.95):
            eng.queue("cyl", m @ mat_trs((sx, 0.62, sz), (spin, 0.0, 90.0), scale=(0.62, 0.38, 0.62)),
                      color=(0.14, 0.15, 0.18, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
            eng.queue("cyl", m @ mat_trs((sx + (0.04 if sx > 0 else -0.04), 0.62, sz), (spin, 0.0, 90.0), scale=(0.30, 0.40, 0.30)),
                      color=(0.82, 0.84, 0.88, 1.0), mat_mode=MaterialMode.METAL)


def draw_living_dog_v86(
    eng,
    pos: Tuple[float, float, float],
    yaw: float,
    t: float,
    coat_col: Tuple[float, float, float, float] = (0.84, 0.62, 0.34, 1.0),
    walk_backwards: bool = False,
) -> None:
    """Cute blocky Roblox puppy with 4 bouncy trotting legs, pitching body, floppy ears & wagging tail."""
    m = mat_trs((pos[0], pos[1], pos[2]), (0.0, yaw, 0.0))
    phase = (-t * 9.5) if walk_backwards else (t * 9.5)
    bob = abs(math.sin(phase)) * 0.11
    pitch = math.cos(phase) * 4.8
    body_m = m @ mat_trs((0.0, 0.92 + bob, 0.0), (pitch, 0.0, math.sin(phase) * 2.5))
    # Body + red collar + head + snout + nose + bouncy floppy ears
    eng.queue("box", body_m @ mat_trs((0.0, 0.0, 0.0), scale=(0.82, 0.72, 1.48)), color=coat_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", body_m @ mat_trs((0.0, 0.06, 0.68), scale=(0.88, 0.76, 0.18)), color=(0.90, 0.18, 0.22, 1.0), mat_mode=MaterialMode.FABRIC)
    head_m = body_m @ mat_trs((0.0, 0.42 + bob * 0.35, 0.98), (math.sin(t * 3.0) * 5.0 - pitch * 0.4, 0.0, 0.0))
    eng.queue("box", head_m @ mat_trs((0.0, 0.0, 0.0), scale=(0.78, 0.72, 0.78)), color=coat_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", head_m @ mat_trs((0.0, -0.10, 0.48), scale=(0.44, 0.34, 0.34)), color=(0.94, 0.84, 0.70, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    eng.queue("box", head_m @ mat_trs((0.0, 0.02, 0.66), scale=(0.18, 0.14, 0.10)), color=(0.12, 0.12, 0.14, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    ear_flop = 14.0 + abs(math.sin(phase)) * 12.0
    for sx in (-1, 1):
        eng.queue("box", head_m @ mat_trs((sx * 0.20, 0.14, 0.40), scale=(0.12, 0.14, 0.04)), color=(0.10, 0.10, 0.12, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
        eng.queue("box", head_m @ mat_trs((sx * 0.42, 0.10, -0.05), (0.0, 0.0, sx * ear_flop), scale=(0.18, 0.48, 0.32)), color=(0.56, 0.36, 0.20, 1.0), mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # Wagging tail
    wag = math.sin(t * 14.0) * 28.0
    eng.queue("box", body_m @ mat_trs((0.0, 0.28, -0.82), (35.0, wag, 0.0), scale=(0.18, 0.68, 0.18)), color=coat_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)
    # 4 trotting legs
    for li, (lx, lz) in enumerate(((-0.28, 0.50), (0.28, 0.50), (-0.28, -0.50), (0.28, -0.50))):
        ang = math.sin(phase + (0.0 if li in (0, 3) else math.pi)) * 28.0
        eng.queue("box", body_m @ mat_trs((lx, -0.52, lz), (ang, 0.0, 0.0), scale=(0.24, 0.74, 0.24)), color=coat_col, mat_mode=MaterialMode.SMOOTH_PLASTIC)


def _is_safe_bg_spot(
    pt_xz: Tuple[float, float],
    hero_positions: Sequence[Tuple[float, float, float]],
    cam_pos: Tuple[float, float, float],
    cam_tgt: Tuple[float, float, float],
    min_hero_dist: float = 3.45,
    min_cam_dist: float = 5.20,
) -> bool:
    """Automatic geometric safety guard keeping autonomous background actors strictly clear of heroes & camera ray."""
    x, z = pt_xz
    for hp in hero_positions:
        if math.hypot(x - hp[0], z - hp[2]) < min_hero_dist:
            return False
    # Distance to camera lens
    if math.hypot(x - cam_pos[0], z - cam_pos[2]) < min_cam_dist:
        return False
    # Narrow ray-corridor check between camera and target so background extras never photobomb right in front of lens!
    vx, vz = cam_tgt[0] - cam_pos[0], cam_tgt[2] - cam_pos[2]
    vlen = math.hypot(vx, vz)
    if vlen > 0.5:
        ux, uz = vx / vlen, vz / vlen
        proj = (x - cam_pos[0]) * ux + (z - cam_pos[2]) * uz
        if 0.0 < proj < vlen - 1.2:
            perp = abs((x - cam_pos[0]) * (-uz) + (z - cam_pos[2]) * ux)
            if perp < 2.10:
                return False
    return True


def _is_trajectory_safe_for_shot(
    pts_xz: Sequence[Tuple[float, float]],
    hero_swept_xz: Sequence[Tuple[float, float, float, float]],
    cam_corridors: Sequence[Tuple[Tuple[float, float, float], Tuple[float, float, float]]],
    min_hero_dist: float = 3.45,
    min_cam_dist: float = 5.20,
    extra_blocked_boxes: Sequence[Tuple[float, float, float, float]] = (),
) -> bool:
    """
    Shot-level invariant trajectory guard (V8.6.2):
      Evaluates EVERY sample along a background agent's `[shot_t0, shot_t1]` path against
      constant shot-level swept hero boxes and camera corridors.
      Guarantees ZERO mid-shot pop-in, pop-out, or teleportation!
    """
    for x, z in pts_xz:
        for h_x0, h_x1, h_z0, h_z1 in hero_swept_xz:
            cx = max(h_x0, min(h_x1, x))
            cz = max(h_z0, min(h_z1, z))
            if math.hypot(x - cx, z - cz) < min_hero_dist:
                return False
        for b_x0, b_x1, b_z0, b_z1 in extra_blocked_boxes:
            if b_x0 <= x <= b_x1 and b_z0 <= z <= b_z1:
                return False
        for cpos, ctgt in cam_corridors:
            if math.hypot(x - cpos[0], z - cpos[2]) < min_cam_dist:
                return False
            vx, vz = ctgt[0] - cpos[0], ctgt[2] - cpos[2]
            vlen = math.hypot(vx, vz)
            if vlen > 0.5:
                ux, uz = vx / vlen, vz / vlen
                proj = (x - cpos[0]) * ux + (z - cpos[2]) * uz
                if 0.0 < proj < vlen - 1.2:
                    perp = abs((x - cpos[0]) * (-uz) + (z - cpos[2]) * ux)
                    if perp < 2.25:
                        return False
    return True


def populate_living_zone_v86(
    eng,
    t: float,
    zone: str,
    hero_positions: Sequence[Tuple[float, float, float]],
    cam_pos: Tuple[float, float, float],
    cam_tgt: Tuple[float, float, float],
    walk_backwards: bool = False,
    classroom_backwards: bool = False,
    include_vehicle: bool = True,
    include_dog: bool = True,
    rearview_glasses: bool = False,
    shot_t0: Optional[float] = None,
    shot_t1: Optional[float] = None,
    hero_swept_xz: Optional[Sequence[Tuple[float, float, float, float]]] = None,
    cam_corridors: Optional[Sequence[Tuple[Tuple[float, float, float], Tuple[float, float, float]]]] = None,
    celebrate_spin: bool = False,
    extra_blocked_boxes: Sequence[Tuple[float, float, float, float]] = (),
) -> List[Dict[str, object]]:
    """
    Populate the active V8.6.2 zone with autonomous walking citizens, seated locals, vehicle & dog.
    When `shot_t0` and `shot_t1` are provided, uses shot-locked linear non-wrapping trajectories and
    shot-invariant eligibility so ZERO cars, dogs or pedestrians ever pop in/out or teleport mid-shot!
    """
    drawn: List[Dict[str, object]] = []
    use_shot_lock = (shot_t0 is not None and shot_t1 is not None)
    if use_shot_lock:
        dt_s = max(0.0, float(t) - float(shot_t0))
        dur_s = max(0.15, float(shot_t1) - float(shot_t0))
        s_seed = int(round(float(shot_t0) * 10.0))
        h_boxes = list(hero_swept_xz) if hero_swept_xz is not None else [
            (hp[0] - 0.5, hp[0] + 0.5, hp[2] - 0.5, hp[2] + 0.5) for hp in hero_positions
        ]
        c_corrs = list(cam_corridors) if cam_corridors is not None else [(cam_pos, cam_tgt)]
    else:
        dt_s, dur_s, s_seed = 0.0, 1.0, 0
        h_boxes, c_corrs = [], []

    if zone == "town_avenue":
        # 6 Sidewalk pedestrians on dedicated unobstructed outer sidewalk strips (clear of lampposts at x=±6.1 & benches at x=±10.2!)
        walkers = [
            (0, -7.8, -1, 2.20, -28.0,   2.0,  2.0, True,  True),
            (1,  7.8,  1, 2.10, -28.0,   2.0, 14.0, False, False),
            (2, -9.0,  1, 1.95, -24.0,   6.0, 22.0, False, True),
            (3,  9.0, -1, 2.15, -24.0,   6.0, 31.0, True,  False),
            (4, -7.6,  1, 1.90, -34.0, -12.0,  7.0, True,  True),
            (5,  7.6, -1, 2.00, -34.0, -12.0, 19.0, False, False),
        ]
        for wid, wx, vdir, spd, zmin, zmax, off, fem, bag in walkers:
            if use_shot_lock:
                span = max(4.0, zmax - zmin - spd * dur_s)
                z_start = zmin + (((s_seed * 3.7 + off) % span) if vdir > 0 else (span - ((s_seed * 3.7 + off) % span)))
                if vdir < 0:
                    z_start += spd * dur_s
                wz = z_start + vdir * spd * dt_s
                vel_dir = float(vdir)
                samples = [(wx, z_start + vdir * spd * (dur_s * f)) for f in (0.0, 0.25, 0.5, 0.75, 1.0)]
                ok_sp = _is_trajectory_safe_for_shot(samples, h_boxes, c_corrs, 3.45, 5.20, extra_blocked_boxes)
                dist_tr = abs(dt_s * spd) + off
            else:
                span = zmax - zmin
                u = ((t * spd + off) % (2.0 * span))
                if u <= span:
                    wz, vel_dir = zmin + u, 1.0
                else:
                    wz, vel_dir = zmax - (u - span), -1.0
                if vdir < 0:
                    wz, vel_dir = zmax - (wz - zmin), -vel_dir
                ok_sp = _is_safe_bg_spot((wx, wz), hero_positions, cam_pos, cam_tgt)
                dist_tr = t * spd + off

            if ok_sp:
                move_yaw = 0.0 if vel_dir > 0 else 180.0
                face_yaw = (move_yaw + 180.0) % 360.0 if walk_backwards else move_yaw
                drawn.append(
                    draw_living_citizen_v86(
                        eng, wid, (wx, 0.14, wz), face_yaw, t,
                        mode="celebrate_spin" if celebrate_spin else "walk",
                        is_female=fem, rearview_glasses=rearview_glasses, carry_bag=bag,
                        walk_reverse=walk_backwards, dist_travelled=dist_tr, speed_u_s=spd,
                    )
                )

        # 2 Park bench citizens sitting cleanly on front edge of park benches (x = ±9.65, zero bench clipping!)
        for bid, bx, bz, byaw, fem in [(6, -9.65, -14.5, 90.0, True), (7, 9.65, -14.5, -90.0, False)]:
            if use_shot_lock:
                ok_b = _is_trajectory_safe_for_shot([(bx, bz)], h_boxes, c_corrs, 3.1, 5.0, extra_blocked_boxes)
            else:
                ok_b = _is_safe_bg_spot((bx, bz), hero_positions, cam_pos, cam_tgt, min_hero_dist=3.0)
            if ok_b:
                drawn.append(
                    draw_living_citizen_v86(
                        eng, bid, (bx, 0.14, bz), byaw, t,
                        mode="celebrate_spin" if celebrate_spin else "sit_bench",
                        is_female=fem, rearview_glasses=rearview_glasses,
                    )
                )

        # Smooth non-wrapping background avenue car (z in [-9.5 .. -24.5], NEVER pops in at z>=0!)
        if include_vehicle:
            car_x = 2.65
            car_yaw = 0.0 if walk_backwards else 180.0
            if use_shot_lock:
                c_spd = 3.8
                cz0 = -9.5 - ((s_seed * 1.9) % 4.5)
                cz = cz0 - dt_s * c_spd
                car_samples = [(car_x, cz0 - dur_s * c_spd * f) for f in (0.0, 0.25, 0.5, 0.75, 1.0)]
                # Only spawn if full swept car path stays strictly clear of heroes, camera, and fountain (z=-31.5)
                ok_c = (
                    (cz0 - dur_s * c_spd) > -26.5
                    and _is_trajectory_safe_for_shot(car_samples, h_boxes, c_corrs, 5.5, 7.5, extra_blocked_boxes)
                )
            else:
                cz = -9.5 - ((t * 3.8) % 14.0)
                ok_c = _is_safe_bg_spot((car_x, cz), hero_positions, cam_pos, cam_tgt, min_hero_dist=5.4, min_cam_dist=6.5)
            if ok_c:
                draw_living_vehicle_v86(eng, (car_x, 0.04, cz), car_yaw, t, drive_reverse=walk_backwards)
                drawn.append({"id": "bg_car_0", "char_id": "bg_car_0", "kind": "vehicle", "pos": (car_x, 0.04, cz)})

        # Smooth non-popping blocky Roblox puppy trotting along left park grass
        if include_dog:
            if use_shot_lock:
                dx = -11.9
                dz0 = -5.5 - ((s_seed * 1.1) % 4.0)
                dz = dz0 - dt_s * 1.45
                dyaw = 0.0 if walk_backwards else 180.0
                d_samples = [(dx, dz0 - dur_s * 1.45 * f) for f in (0.0, 0.5, 1.0)]
                ok_d = _is_trajectory_safe_for_shot(d_samples, h_boxes, c_corrs, 3.2, 5.0, extra_blocked_boxes)
            else:
                dx = -11.8 + math.sin(t * 0.9) * 1.4
                dz = -6.0 + math.cos(t * 0.9) * 3.2
                dyaw = math.degrees(math.atan2(math.cos(t * 0.9) * 1.4, -math.sin(t * 0.9) * 3.2))
                if walk_backwards:
                    dyaw = (dyaw + 180.0) % 360.0
                ok_d = _is_safe_bg_spot((dx, dz), hero_positions, cam_pos, cam_tgt, min_hero_dist=3.0)
            if ok_d:
                draw_living_dog_v86(eng, (dx, 0.02, dz), dyaw, t, walk_backwards=walk_backwards)
                drawn.append({"id": "bg_dog_0", "char_id": "bg_dog_0", "kind": "dog", "pos": (dx, 0.02, dz)})

    elif zone == "classroom_interior":
        ox, oy, oz = CLASSROOM_ORIGIN
        # 6 classmates seated cleanly on backless stools at wide-aisle desks (`dx = -5.2, 0.0, +5.2`)
        slots = [
            (10, -5.2, -2.4, True),
            (11,  0.0, -2.4, False),
            (12,  5.2, -2.4, True),
            (13, -5.2,  2.8, False),
            (14,  0.0,  2.8, True),
            (15,  5.2,  2.8, True),
        ]
        for sid, dx, dz, fem in slots:
            sx, sz = ox + dx, oz + dz + 1.22
            if use_shot_lock:
                ok_s = _is_trajectory_safe_for_shot([(sx, sz)], h_boxes, c_corrs, 2.35, 3.2, extra_blocked_boxes)
            else:
                ok_s = _is_safe_bg_spot((sx, sz), hero_positions, cam_pos, cam_tgt, min_hero_dist=2.35, min_cam_dist=3.0)
            if ok_s:
                cyaw = 0.0 if classroom_backwards else 180.0
                drawn.append(
                    draw_living_citizen_v86(
                        eng, sid, (sx, oy, sz), cyaw, t,
                        mode="sit_desk", is_female=fem,
                        rearview_glasses=rearview_glasses, hold_mirror=classroom_backwards,
                        scale=0.92,
                    )
                )
    return drawn


def verify_shot_continuity_and_obstacles_v86(
    shot_id: str,
    samples: Sequence[Tuple[float, Sequence[Dict[str, object]], Sequence[Tuple[str, float, float, float, float]]]],
    char_radius: float = 0.65,
    max_speed_u_s: float = 16.0,
) -> List[str]:
    """
    Gate 7 (V8.6.2): Verify across multiple evenly-spaced timestamps within a shot that:
      1. ZERO background actors / vehicles pop in or vanish mid-shot (exact same ID set across all samples).
      2. ZERO modulo teleportation jumps occur (`dist <= max_speed_u_s * dt + 0.45`).
      3. ZERO standing/walking characters penetrate solid static obstacles `(lbl, x0, x1, z0, z1)`.
    """
    viols: List[str] = []
    if not samples:
        return viols
    base_ids = {str(a.get("id", a.get("char_id", ""))) for a in samples[0][1]}
    prev_t: Optional[float] = None
    prev_pos: Dict[str, Tuple[float, float]] = {}

    for tk, actors, obstacles in samples:
        cur_ids = {str(a.get("id", a.get("char_id", ""))) for a in actors}
        if cur_ids != base_ids:
            added = sorted(cur_ids - base_ids)
            removed = sorted(base_ids - cur_ids)
            viols.append(f"{shot_id}@{tk:.2f}s POP-IN/OUT added={added} removed={removed}")
            base_ids = cur_ids  # report once per transition
        cur_pos: Dict[str, Tuple[float, float]] = {}
        for a in actors:
            aid = str(a.get("id", a.get("char_id", "")))
            p = a["pos"]
            x, z = float(p[0]), float(p[2])
            cur_pos[aid] = (x, z)
            if prev_t is not None and aid in prev_pos:
                dt = max(0.03, tk - prev_t)
                step = math.hypot(x - prev_pos[aid][0], z - prev_pos[aid][1])
                if step > max_speed_u_s * dt + 0.45:
                    viols.append(f"{shot_id}@{tk:.2f}s TELEPORT {aid} step={step:.2f}u in {dt:.2f}s")
            # Obstacle overlap check for characters (skip vehicles/dogs which have dedicated lanes)
            if a.get("kind", "hero") in ("hero", "citizen") and not a.get("seated", False):
                for olbl, x0, x1, z0, z1 in obstacles:
                    cx = max(x0, min(x1, x))
                    cz = max(z0, min(z1, z))
                    if math.hypot(x - cx, z - cz) < char_radius:
                        viols.append(f"{shot_id}@{tk:.2f}s CLIP {aid}({x:.2f},{z:.2f}) vs {olbl}")
        prev_t = tk
        prev_pos = cur_pos
    return viols


# ---------------------------------------------------------------------------
# 6. 3D PERSPECTIVE DIEGETIC BADGES (`1/w`) & GATE 6 (`verify_no_counter_overlap`)
# ---------------------------------------------------------------------------
def project_perspective_badges_v86(
    eng,
    badge_items: Sequence[Tuple[Tuple[float, float, float], str, str]],
    view: np.ndarray,
    proj: np.ndarray,
    make_badge_fn: Callable[[str, str, float], Tuple[np.ndarray, int, int]],
    badge_cache: Dict[Tuple[str, str, int], Tuple[object, int, int]],
    overlays: list,
    ref_dist: float = 11.5,
    base_px: float = 54.0,
    close_up_hide: bool = False,
    dry_run: bool = False,
) -> List[Tuple[str, float, float, float, float]]:
    """
    Project floating diegetic badges scaled naturally in 3D perspective (`base_px * ref_dist / clip_w`),
    matching `@Gelo2MC` `fRNAyFWcg7A` clarity and eliminating overlapping giant background numbers!
    """
    if close_up_hide or not badge_items:
        return []

    placed: List[Tuple[str, float, float, float, float]] = []
    # Sort front-to-back by clip_w so foreground hero badges keep priority
    proj_list = []
    for pt, label, theme in badge_items:
        v = np.array([pt[0], pt[1], pt[2], 1.0], dtype=np.float32)
        clip = proj @ (view @ v)
        w = float(clip[3])
        if w <= 1.2 or w > 30.0:
            continue
        px = (float(clip[0]) / w * 0.5 + 0.5) * float(eng.W)
        py = (0.5 - float(clip[1]) / w * 0.5) * float(eng.H)
        proj_list.append((w, px, py, label, theme))
    proj_list.sort(key=lambda item: item[0])

    for w, px, py, label, theme in proj_list:
        lpx = int(round(max(24.0, min(64.0, base_px * (ref_dist / max(4.5, w))))))
        # Quantize font size in 4px buckets to keep texture cache tiny
        lpx_q = max(24, min(64, (lpx // 4) * 4))
        key = (label, theme, lpx_q)
        if key not in badge_cache:
            arr, bw, bh = make_badge_fn(label, theme, float(lpx_q))
            tex = None if dry_run else _upload_rgba(eng, arr, repeat=False, mipmap=False)
            badge_cache[key] = (tex, bw, bh)
        btex, bw, bh = badge_cache[key]
        cx = max(bw * 0.5 + 62.0, min(eng.W - bw * 0.5 - 62.0, px))
        cy = max(bh * 0.5 + 125.0, min(1450.0 - bh * 0.5, py))

        # Gently nudge vertically if a closer badge already occupies this 2D region
        for _ in range(4):
            x0, y0, x1, y1 = cx - bw * 0.5, cy - bh * 0.5, cx + bw * 0.5, cy + bh * 0.5
            hit = False
            for _, px0, py0, px1, py1 in placed:
                if not (x1 + 10.0 < px0 or x0 > px1 + 10.0 or y1 + 10.0 < py0 or y0 > py1 + 10.0):
                    cy = max(bh * 0.5 + 125.0, py0 - bh * 0.5 - 12.0)
                    hit = True
                    break
            if not hit:
                break

        x0, y0, x1, y1 = cx - bw * 0.5, cy - bh * 0.5, cx + bw * 0.5, cy + bh * 0.5
        placed.append((f"badge:{label}", x0, y0, x1, y1))
        if not dry_run and btex is not None:
            eng.overlay_px(overlays, (btex, bw, bh), x_px=cx, y_px=cy, scale=1.0, anchor="center")
    return placed


def verify_no_counter_overlap(
    boxes: Sequence[Tuple[str, float, float, float, float]],
    min_margin_px: float = 8.0,
    x_bounds: Tuple[float, float] = (50.0, 1030.0),
    y_bounds: Tuple[float, float] = (110.0, 1510.0),
) -> List[str]:
    """Gate 6: Verify zero 2D overlap among diegetic badges/counters and strict screen safe bounds."""
    viols: List[str] = []
    badge_boxes = [b for b in boxes if b[0].startswith("badge:") or b[0].startswith("cnt:")]
    for lbl, x0, y0, x1, y1 in badge_boxes:
        if x0 < x_bounds[0] or x1 > x_bounds[1] or y0 < y_bounds[0] or y1 > y_bounds[1]:
            viols.append(f"bounds {lbl}: [{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}]")
    for i in range(len(badge_boxes)):
        l1, ax0, ay0, ax1, ay1 = badge_boxes[i]
        for j in range(i + 1, len(badge_boxes)):
            l2, bx0, by0, bx1, by1 = badge_boxes[j]
            if not (ax1 + min_margin_px <= bx0 or ax0 >= bx1 + min_margin_px or ay1 + min_margin_px <= by0 or ay0 >= by1 + min_margin_px):
                viols.append(f"overlap {l1} vs {l2}")
    return viols


# ---------------------------------------------------------------------------
# 7. STANDALONE HEADLESS GPU SMOKE TEST
# ---------------------------------------------------------------------------
def run_smoke_test() -> dict:
    from render_demo_v6 import DemoV6Engine

    t0 = time.perf_counter()
    eng = DemoV6Engine(width=540, height=960, shadow_size=1024)
    results = {}
    try:
        register_living_world_textures_v86(eng, load_female_hairs=True)
        register_v86_universal_faces(eng)

        # Verify V8.6.1 continuous locomotion produces strong stride at large t (both forward & reverse!)
        p_fwd_peak = max(
            abs(p.llx - p.rlx)
            for p in (apply_r6_locomotion_v86(t=12.0 + k * 0.06, speed_u_s=2.8, reverse=False) for k in range(16))
        )
        p_rev_peak = max(
            abs(p.llx - p.rlx)
            for p in (apply_r6_locomotion_v86(t=45.0 + k * 0.06, speed_u_s=2.8, reverse=True) for k in range(16))
        )
        assert p_fwd_peak > 45.0 and p_rev_peak > 45.0, f"Walk cycle too small: fwd={p_fwd_peak:.1f}, rev={p_rev_peak:.1f}"
        assert "fem__open" in eng.face_rig.mouths and "mustache__open" in eng.face_rig.mouths, "Missing V8.6.1 universal visemes!"
        f_test = eval_v86_character_face(
            "kiro_open_curious", 2.4, (0.0, 0.0, 0.0), 0.0, (2.0, 3.0, 6.0),
            voice_bank="fem", speaking=True, rms=0.35, rms_prev=0.10, active_word="hola", mood="detective", beat_dt=0.05,
        )
        assert f_test.mouth_key in ("fem__open", "fem__round") and abs(f_test.gaze_x) > 1e-4 and f_test.brow_r[1] > 0.02
        results["v861_locomotion_peak_deg"] = {"fwd": round(p_fwd_peak, 1), "rev": round(p_rev_peak, 1)}
        tests = [
            ("town_avenue_day",   "town_avenue",        lambda: build_living_avenue_static(eng, night=False), (4.5, 4.6, 14.5), (0.0, 2.8, -8.0), 1, False),
            ("town_avenue_night", "town_avenue",        lambda: build_living_avenue_static(eng, night=True),  (4.5, 4.6, 14.5), (0.0, 2.8, -8.0), 0, True),
            ("classroom",         "classroom_interior", lambda: build_living_classroom_static(eng, backwards_mode=True), (95.5, 4.2, 8.8), (90.0, 2.6, -2.0), 1, False),
            ("office",            "office_shop_interior", lambda: build_living_office_static(eng),            (-85.0, 4.0, 7.5), (-90.0, 2.6, -2.5), 2, False),
            ("hill_night",        "hill_monument",      lambda: build_living_hill_static(eng, night=True),    (4.8, 4.4, 122.0), (0.0, 4.0, 102.5), 0, True),
        ]
        for name, zone, builder, cpos, ctgt, sky_m, is_night in tests:
            t_s = time.perf_counter()
            eng.draw_queue_opaque.clear()
            eng.draw_queue_alpha.clear()
            eng.face_rig_queue.clear()
            eng.particles.clear()
            env = eng.activate_static_set((f"smoke_{name}",), builder)
            for req_k in ("sun_dir", "sun_col", "sky_amb", "gnd_amb", "fog_col", "fog_density", "sky_key", "pt_lights"):
                assert req_k in env, f"Missing env key {req_k} in {name}"
            draw_living_town_dynamic(eng, 2.4, zone, lit_lamps=is_night, night=is_night)
            bg = populate_living_zone_v86(
                eng, 2.4, zone, hero_positions=[(0.0, 0.0, 2.0)], cam_pos=cpos, cam_tgt=ctgt,
                walk_backwards=True, classroom_backwards=True, rearview_glasses=True,
            )
            eng.render_frame_v6(
                cam_pos=cpos, cam_target=ctgt, fov=54.0, focus_dist=12.0, dof_str=0.22,
                env=env, pfx=PostFXParams(), overlays=[], cam_roll=0.0, t=2.4, sky_mode=sky_m,
            )
            rgb = np.frombuffer(eng.read_rgb_bytes(), dtype=np.uint8).reshape((eng.H, eng.W, 3))
            assert rgb.shape == (960, 540, 3) and float(rgb.mean()) > 10.0, f"Blank frame on {name}"
            assert eng.ctx.error == "GL_NO_ERROR", f"GL error on {name}: {eng.ctx.error}"
            results[name] = {
                "bg_actors": len(bg),
                "mean_luma": round(float(rgb.mean()), 1),
                "ms": round((time.perf_counter() - t_s) * 1000.0, 1),
            }
        # Verify Gate 6 & Gate 7 (zero pop-in / zero obstacle clipping) helpers
        ok_v = verify_no_counter_overlap([("badge:0", 200, 300, 280, 360), ("badge:1", 400, 300, 480, 360)])
        bad_v = verify_no_counter_overlap([("badge:0", 200, 300, 280, 360), ("badge:1", 250, 320, 330, 380)])
        assert len(ok_v) == 0 and len(bad_v) == 1, f"Gate 6 test failed: ok={ok_v} bad={bad_v}"

        # Shot-locked continuity verification across 7 timestamps in town_avenue!
        s_samples = []
        for f in (0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95):
            tk = 0.0 + 3.0 * f
            eng.draw_queue_opaque.clear()
            eng.draw_queue_alpha.clear()
            eng.face_rig_queue.clear()
            bg_s = populate_living_zone_v86(
                eng, tk, "town_avenue", hero_positions=[(0.0, 0.0, 2.0)],
                cam_pos=(4.5, 4.6, 14.5), cam_tgt=(0.0, 2.8, -8.0),
                walk_backwards=True, shot_t0=0.0, shot_t1=3.0,
                hero_swept_xz=[(-0.5, 0.5, 0.0, 3.6)],
                cam_corridors=[((4.5, 4.6, 14.5), (0.0, 2.8, -8.0))],
            )
            s_samples.append((tk, bg_s, []))
        g7_v = verify_shot_continuity_and_obstacles_v86("smoke_shot", s_samples)
        assert len(g7_v) == 0, f"Gate 7 shot-lock continuity failed: {g7_v}"
        g7_pop = verify_shot_continuity_and_obstacles_v86(
            "bad_pop", [(0.0, [{"id": "c1", "pos": (0, 0, 0)}], []), (0.2, [{"id": "c1", "pos": (0, 0, 0)}, {"id": "c2", "pos": (5, 0, 5)}], [])]
        )
        assert len(g7_pop) == 1, f"Gate 7 pop-in detector failed: {g7_pop}"
    finally:
        eng.release()
    results["total_s"] = round(time.perf_counter() - t0, 2)
    return results


if __name__ == "__main__":
    res = run_smoke_test()
    print(f"[LIVING_WORLD_V86 SMOKE TEST PASS] {res}", flush=True)
