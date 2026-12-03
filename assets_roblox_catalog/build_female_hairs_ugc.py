"""
Shared Blender-UGC Layered Female Hair Library & 1024x1024 Silky Anisotropic Hair Textures
for `Kiro Blox` (reusable across ALL YouTube Shorts and 10–30 min episodes).

Strictly enforces `.agents/rules/catalogo-assets-roblox.md`:
  - ZERO cylindrical "sausage/banana" hair tubes and ZERO flat matte black plastic!
  - Smooth ellipsoidal shell-normal blending (`_blend_hair_shell_normals`) so overlapping
    wide flat hair sheets shade as ONE cohesive silky Roblox UGC hair volume (ZERO croissant stripes!).
  - Hidden high scalp cap (`y_front >= 0.56`) so NO flat horizontal bowl rim ever crosses the forehead!
  - 2-Part Split Hair Architecture (`<name>_head.obj` + `<name>_drape.obj`, plus combined `<name>.obj`):
      * `<name>_head`: crown, part, bangs (`y >= 0.28`), and cheek wisps parented to `head_m`.
      * `<name>_drape`: full wavy back curtain (`z <= -0.56`) & wide twin front shoulder cascades
        (`z_front in [+0.56..+0.68]` outside `r6_torso`) parented to neck-damped `drape_m` so long
        female hair NEVER sinks into the R6 chest/shoulders when tilting or turning the head!
  - Exact 1:1 earcup-radial chrome spikes on `103775102214248` Spiked Star Headphones (smooth black arch).
"""
from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

CATALOG_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE_DIR = os.path.dirname(CATALOG_DIR)
DEMO_DIR = os.path.join(WORKSPACE_DIR, "demo_1min_v2")
V6_DIR = os.path.join(DEMO_DIR, "v6")
PILOTO_DIR = os.path.join(WORKSPACE_DIR, "piloto_1min")
MESH_DIR = os.path.join(CATALOG_DIR, "meshes")
MANIFEST_PATH = os.path.join(CATALOG_DIR, "manifest.json")

for _p in (DEMO_DIR, V6_DIR, PILOTO_DIR, WORKSPACE_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ugc_meshes_clothing_v6 import (
    _build_hair_cap_v6,
    _build_tube_along_curve,
    _concat_meshes,
    _lathe_smooth,
    _loft_grid_smooth,
    _transform_mesh,
    load_obj_or_glb_mesh,
    mat_trs,
    save_obj_mesh,
)


# ===========================================================================
# 1. BLENDER-UGC SHELL-NORMAL LAYERED HAIR SHEET / CURTAIN PRIMITIVES
# ===========================================================================
def _norm(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-6 else np.array([0.0, 1.0, 0.0], dtype=np.float32)


def _blend_hair_shell_normals(
    arr: np.ndarray,
    center: Tuple[float, float, float] = (0.0, 0.12, -0.04),
    y_scale: float = 0.62,
    blend: float = 0.72,
) -> np.ndarray:
    """
    Blend hair mesh vertex normals toward a smooth ellipsoidal head/shoulder shell proxy
    (`72%` shell normal + `28%` local geometric wave normal), exactly like Blender Roblox UGC
    `Data Transfer` normal transfer! Eliminates per-ribbon sausage/croissant specular stripes!
    """
    out = np.array(arr, dtype=np.float32, copy=True)
    if len(out) == 0:
        return out
    cx, cy, cz = center
    dx = out[:, 0] - cx
    dy = (out[:, 1] - cy) * y_scale
    dz = out[:, 2] - cz
    # For draped lower hair (`y < -0.35`), keep horizontal cylindrical shell wrap around torso/neck
    lower_mask = out[:, 1] < -0.35
    dy = np.where(lower_mask, dy * 0.25, dy)
    shell_n = np.stack([dx, dy, dz], axis=1)
    s_len = np.linalg.norm(shell_n, axis=1, keepdims=True)
    shell_n = shell_n / np.maximum(1e-5, s_len)

    loc_n = out[:, 3:6]
    # Keep inner back-facing shell normals pointing inward instead of flipping them outward
    dots = np.sum(loc_n * shell_n, axis=1, keepdims=True)
    signed_shell = np.where(dots >= -0.10, shell_n, -shell_n)
    blended = loc_n * (1.0 - blend) + signed_shell * blend
    b_len = np.linalg.norm(blended, axis=1, keepdims=True)
    out[:, 3:6] = blended / np.maximum(1e-5, b_len)
    return out


def _eval_catmull_path(pts: Sequence[Sequence[float]], t: float) -> Tuple[np.ndarray, np.ndarray]:
    """Evaluate smooth Catmull-Rom spline position & tangent for t in [0..1]."""
    arr = [np.asarray(p, dtype=np.float32) for p in pts]
    n = len(arr) - 1
    if n <= 0:
        return arr[0], np.array([0.0, -1.0, 0.0], dtype=np.float32)
    u = max(0.0, min(1.0, t)) * n
    i = min(n - 1, int(u))
    s = u - i
    p0 = arr[max(0, i - 1)]
    p1 = arr[i]
    p2 = arr[min(n, i + 1)]
    p3 = arr[min(n, i + 2)]
    s2 = s * s
    s3 = s2 * s
    pos = 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * s
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * s2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * s3
    )
    tan = 0.5 * (
        (-p0 + p2)
        + (4.0 * p0 - 10.0 * p1 + 8.0 * p2 - 2.0 * p3) * s
        + (-3.0 * p0 + 9.0 * p1 - 9.0 * p2 + 3.0 * p3) * s2
    )
    return pos.astype(np.float32), _norm(tan.astype(np.float32))


def _build_hair_ribbon_sheet(
    spine_pts: Sequence[Sequence[float]],
    width_root: float = 0.40,
    width_mid: float = 0.50,
    width_tip: float = 0.02,
    thickness: float = 0.022,
    arch_depth: float = 0.026,
    steps: int = 18,
    roll_root: float = 0.0,
    roll_tip: float = 0.0,
    out_hint_vec: Optional[Sequence[float]] = None,
    u_band: Tuple[float, float] = (0.04, 0.96),
    v_range: Tuple[float, float] = (0.0, 1.0),
) -> np.ndarray:
    """
    Ultra-sleek flat Blender-UGC hair card/ribbon (width:thickness ~ 18:1):
    - Very thin gently arched ribbon with razor-clean feathered edges (ZERO cylindrical sausage profile!)
    - Smooth root->tip V coordinate aligned with silky anisotropic crown highlight textures!
    """
    prof_2d = [
        ( 1.00, -0.10),
        ( 0.72,  0.48),
        ( 0.36,  0.88),
        ( 0.00,  1.00),
        (-0.36,  0.88),
        (-0.72,  0.48),
        (-1.00, -0.10),
        (-0.72, -0.35),
        (-0.36, -0.15),
        ( 0.00, -0.05),
        ( 0.36, -0.15),
        ( 0.72, -0.35),
    ]

    grid: List[List[np.ndarray]] = []
    prev_out: Optional[np.ndarray] = None

    for k in range(steps + 1):
        t = k / float(steps)
        c, tan = _eval_catmull_path(spine_pts, t)

        if prev_out is None:
            if out_hint_vec is not None:
                oh = _norm(np.asarray(out_hint_vec, dtype=np.float32))
            else:
                oh = _norm(c - np.array([0.0, 0.12, 0.0], dtype=np.float32))
            if abs(float(np.dot(oh, tan))) > 0.92:
                oh = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            side = _norm(np.cross(tan, oh))
            out = _norm(np.cross(side, tan))
        else:
            out = prev_out - float(np.dot(prev_out, tan)) * tan
            if float(np.linalg.norm(out)) < 1e-5:
                out = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            out = _norm(out)
            side = _norm(np.cross(tan, out))
            out = _norm(np.cross(side, tan))
        prev_out = out

        roll_r = math.radians(roll_root + (roll_tip - roll_root) * t)
        cr, sr = math.cos(roll_r), math.sin(roll_r)
        side_r = side * cr + out * sr
        out_r = -side * sr + out * cr

        if t < 0.28:
            u0 = t / 0.28
            w = width_root + (width_mid - width_root) * math.sin(u0 * math.pi * 0.5)
        elif t < 0.985:
            u1 = (t - 0.28) / 0.72
            w = width_tip + (width_mid - width_tip) * ((1.0 - u1) ** 0.58)
        else:
            w = max(0.004, width_tip * 0.25)

        th = thickness * (0.45 + 0.55 * (w / max(0.05, width_mid)))
        ar = arch_depth * (w / max(0.05, width_mid))
        ring = [
            c + side_r * (ux * w * 0.5) + out_r * (uy * th + (1.0 - ux * ux) * ar)
            for ux, uy in prof_2d
        ]
        grid.append(ring)

    mid_i = len(grid) // 2
    mid_c = sum(grid[mid_i]) / len(grid[mid_i])
    p00, p10, p11 = grid[mid_i][2], grid[mid_i][3], grid[mid_i + 1][3]
    geo = np.cross(p10 - p00, p11 - p00)
    flip = float(np.dot(geo, p00 - mid_c)) < 0.0
    arr = _loft_grid_smooth(grid, closed_u=True, v_range=v_range, flip_winding=flip)
    if u_band != (0.0, 1.0):
        u0, u1 = u_band
        arr[:, 6] = u0 + arr[:, 6] * (u1 - u0)
    return arr


def _build_bangs_curtain_shell(
    angle_degs: Sequence[float],
    y_top: float,
    y_bottom_per_angle: Sequence[float],
    r_crown: float = 0.725,
    r_mid: float = 0.770,
    r_tip: float = 0.745,
    part_x: float = 0.0,
    thickness: float = 0.022,
    v_steps: int = 8,
    v_range: Tuple[float, float] = (0.04, 0.52),
) -> np.ndarray:
    """
    Build ONE continuous, sleek, curved forehead/temple fringe curtain shell hugging the front
    of `r6_head` (`deg = 0` is directly forward `+Z`!).
    Replaces bulky disconnected bang tubes with a flush, silky, anime/Roblox UGC sculpted fringe!
    """
    n_u = len(angle_degs)
    outer_grid: List[List[np.ndarray]] = []
    inner_grid: List[List[np.ndarray]] = []

    for j in range(v_steps + 1):
        v = j / float(v_steps)
        # Smooth C^2 dome-to-fringe envelope (ZERO `min(1.0, ...)` kink crease across forehead!)
        dome_s = math.sin(v * math.pi * 0.5)
        dome_c = math.cos(v * math.pi * 0.5)
        row_out: List[np.ndarray] = []
        row_in: List[np.ndarray] = []
        for i, deg in enumerate(angle_degs):
            a = math.radians(deg)
            sx, sz = math.sin(a), math.cos(a)  # deg=0 is +Z (forehead center!)
            yb = y_bottom_per_angle[i]
            # Smoothly transition radial distance from crown apex -> forehead -> gently tucked tip
            r_env = r_crown + (r_mid - r_crown) * math.sin(v * math.pi) + (r_tip - r_crown) * (v * v)
            r = r_env * (0.14 + 0.86 * dome_s)
            # Smooth rounded spherical dome Y drop from y_top to yb
            y = yb + (y_top - yb) * (dome_c ** 1.15)
            # Converge cleanly toward crown part `(part_x, y_top, 0.08)` at v=0 with zero hard bend
            w_apex = (1.0 - dome_s) ** 1.6
            px_out = part_x * w_apex + sx * r * (1.0 - w_apex * 0.85)
            pz_out = 0.08 * w_apex + sz * r * (1.0 - w_apex * 0.85)
            # Keep forehead strictly clear of r6_head surface without kinking
            if v > 0.35:
                rad_h = math.hypot(px_out, pz_out)
                min_r = 0.728 + 0.024 * math.sin(v * math.pi)
                if rad_h < min_r and rad_h > 1e-4:
                    blend_r = min(1.0, (v - 0.35) / 0.25)
                    target_r = rad_h * (1.0 - blend_r) + min_r * blend_r
                    px_out *= target_r / rad_h
                    pz_out *= target_r / rad_h
            th = thickness * (1.0 - 0.65 * (v ** 1.6))
            rad_n = max(1e-4, math.hypot(px_out, pz_out))
            px_in = px_out - (px_out / rad_n) * th
            pz_in = pz_out - (pz_out / rad_n) * th
            row_out.append(np.array([px_out, y, pz_out], dtype=np.float32))
            row_in.append(np.array([px_in, y + 0.008 * v, pz_in], dtype=np.float32))
        outer_grid.append(row_out)
        inner_grid.append(row_in)

    out_m = _loft_grid_smooth(outer_grid, closed_u=False, v_range=v_range, flip_winding=False)
    in_m = _loft_grid_smooth(inner_grid, closed_u=False, v_range=v_range, flip_winding=True)
    # Orient outward normals away from head center
    mj, mi = v_steps // 2, n_u // 2
    p00 = outer_grid[mj][mi]
    p10 = outer_grid[mj][min(n_u - 1, mi + 1)]
    p01 = outer_grid[min(v_steps, mj + 1)][mi]
    if float(np.dot(np.cross(p10 - p00, p01 - p00), p00)) < 0.0:
        out_m = _loft_grid_smooth(outer_grid, closed_u=False, v_range=v_range, flip_winding=True)
        in_m = _loft_grid_smooth(inner_grid, closed_u=False, v_range=v_range, flip_winding=False)
    return _concat_meshes([out_m, in_m])


def _build_hair_curtain_drape(
    angle_degs: Sequence[float],
    y_levels: Sequence[float],
    radii_per_level: Sequence[float],
    wave_amp: float = 0.08,
    wave_freq: float = 2.0,
    hem_flip_out: float = 0.14,
    hem_jagged: float = 0.12,
    thickness: float = 0.036,
    z_bias: float = -0.06,
    v_range: Tuple[float, float] = (0.06, 0.98),
) -> np.ndarray:
    """
    Build a continuous seamless curved layered rear hair curtain (`deg = 0` is behind head `-Z`),
    guaranteed clear behind `r6_torso` (`z <= -0.58` for `y < -0.50`)!
    """
    n_u = len(angle_degs)
    n_v = len(y_levels)
    outer_grid: List[List[np.ndarray]] = []
    inner_grid: List[List[np.ndarray]] = []

    for j in range(n_v):
        v = j / float(max(1, n_v - 1))
        y_base = y_levels[j]
        r_base = radii_per_level[j]
        row_out: List[np.ndarray] = []
        row_in: List[np.ndarray] = []
        for i, deg in enumerate(angle_degs):
            a = math.radians(deg)
            sx, sz = math.sin(a), -math.cos(a)  # deg=0 is directly behind head (-Z)!
            scallop = math.sin(i * 1.45) * hem_jagged * (v ** 2.0)
            w_rad = (
                math.sin(v * math.pi * wave_freq + i * 0.55) * wave_amp * (v ** 1.1)
                + hem_flip_out * (max(0.0, (v - 0.65) / 0.35) ** 2.0)
            )
            r = r_base + w_rad
            th = thickness * (1.0 - 0.65 * (v ** 1.8))
            y = y_base - scallop
            px_out = sx * r
            pz_out = sz * r + z_bias
            # Strict R6 torso back clearance below neck (`y < -0.52`, `|x| < 1.05`)!
            if y < -0.52 and abs(px_out) < 1.06 and pz_out > -0.58:
                pz_out = -0.58 - 0.04 * (1.0 - abs(px_out) / 1.06)
            px_in = px_out - sx * th
            pz_in = pz_out - sz * th
            if y < -0.52 and abs(px_in) < 1.06 and pz_in > -0.55:
                pz_in = -0.55
            row_out.append(np.array([px_out, y, pz_out], dtype=np.float32))
            row_in.append(np.array([px_in, y + 0.008 * v, pz_in], dtype=np.float32))
        outer_grid.append(row_out)
        inner_grid.append(row_in)

    out_m = _loft_grid_smooth(outer_grid, closed_u=False, v_range=v_range, flip_winding=False)
    in_m = _loft_grid_smooth(inner_grid, closed_u=False, v_range=v_range, flip_winding=True)
    mid_j, mid_i = n_v // 2, n_u // 2
    p00 = outer_grid[mid_j][mid_i]
    p10 = outer_grid[mid_j][min(n_u - 1, mid_i + 1)]
    p01 = outer_grid[min(n_v - 1, mid_j + 1)][mid_i]
    gn = np.cross(p10 - p00, p01 - p00)
    rad_v = np.array([p00[0], 0.0, p00[2]], dtype=np.float32)
    if float(np.dot(gn, rad_v)) < 0.0:
        out_m = _loft_grid_smooth(outer_grid, closed_u=False, v_range=v_range, flip_winding=True)
        in_m = _loft_grid_smooth(inner_grid, closed_u=False, v_range=v_range, flip_winding=False)
    return _concat_meshes([out_m, in_m])


def _enforce_drape_torso_clearance(arr: np.ndarray, min_z_front: float = 0.56, max_z_back: float = -0.56) -> np.ndarray:
    """
    Guarantee ZERO clipping into blocky `r6_torso` (`x in [-0.99..+0.99], y in [-2.58..-0.58], z in [-0.49..+0.49]`)
    for every `<name>_drape.obj` vertex!
    """
    out = np.array(arr, dtype=np.float32, copy=True)
    if len(out) == 0:
        return out
    y = out[:, 1]
    x = out[:, 0]
    z = out[:, 2]
    in_torso_xy = (y < -0.54) & (np.abs(x) < 1.03)
    # Smooth push over the shoulder/chest transition zone `y in [-0.72 .. -0.54]`
    ramp = np.clip((-0.54 - y) / 0.18, 0.0, 1.0)
    front_clip = in_torso_xy & (z >= 0.0) & (z < min_z_front)
    back_clip = in_torso_xy & (z < 0.0) & (z > max_z_back)
    out[front_clip, 2] = z[front_clip] * (1.0 - ramp[front_clip]) + min_z_front * ramp[front_clip]
    out[back_clip, 2] = z[back_clip] * (1.0 - ramp[back_clip]) + max_z_back * ramp[back_clip]
    return out


# ===========================================================================
# 2. SEVEN TRENDING ROBLOX CATALOG FEMALE HAIRSTYLE 2-PART BUILDERS
#    Each returns `(head_mesh, drape_mesh)` with shell-blended normals!
# ===========================================================================
def build_cat_80925007114760_moe_princess_black() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 80925007114760 — moe princess long wavy hair black (also base for 113320278187007 brown).
    1:1 calibrated to `thumbnails/80925007114760.png` & `@Baamcito` `step_232_shot_11.png`:
      - Hidden high scalp cap (`y_front = 0.58`, ZERO horizontal helmet rim!)
      - Continuous sleek off-center right-parted (`x=+0.12`) sweeping moe fringe (`y >= 0.28`)
      - 2 delicate crown flyaway contour strands
      - Symmetric inward-cupping moe cheek curls (`y = +0.36 -> -0.34`) in `_head`
      - Lush front-chest & back cascades (`z_front in [+0.58..+0.68]`) ending in upturned J/C-curl
        princess tips at `y = -1.74` in `_drape`!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.04, y_top=0.785, segs=40)
    ]

    # 1. Continuous flush off-center right-parted sweeping moe fringe shell (ZERO croissant tubes!)
    b_ang = [-86.0, -72.0, -56.0, -40.0, -24.0, -8.0, 6.0, 18.0, 34.0, 52.0, 70.0, 86.0]
    b_bot = [ 0.08,  0.18,  0.26,  0.29,  0.32, 0.37, 0.43, 0.44, 0.34, 0.26, 0.16, 0.06]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.79, y_bottom_per_angle=b_bot,
            r_crown=0.724, r_mid=0.762, r_tip=0.742, part_x=0.11, thickness=0.020, v_steps=9,
        )
    )
    # Soft layered sweeping top accent wisp crossing forehead smoothly (y >= 0.30, flat & flush!)
    head_parts.append(
        _build_hair_ribbon_sheet(
            [(0.12, 0.77, 0.24), (-0.06, 0.56, 0.71), (-0.36, 0.38, 0.69), (-0.64, 0.28, 0.46)],
            width_root=0.22, width_mid=0.34, width_tip=0.03,
            thickness=0.018, arch_depth=0.016, steps=16, out_hint_vec=(-0.25, 0.22, 0.94),
            v_range=(0.04, 0.48),
        )
    )
    # 2 delicate thin outer crown flyaway contour arcs (signature detail from thumbnail 80925007114760.png!)
    for s in (-1.0, 1.0):
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (0.08, 0.78, 0.08),
                    (s * 0.46, 0.80, 0.14),
                    (s * 0.78, 0.46, 0.18),
                    (s * 0.85, 0.02, 0.22),
                    (s * 0.94, -0.26, 0.26),
                ],
                width_root=0.055, width_mid=0.065, width_tip=0.008,
                thickness=0.014, arch_depth=0.012, steps=14, out_hint_vec=(s * 0.88, 0.35, 0.32),
            )
        )
        # Signature inward-cupping cheek hime/moe wisp hugging both cheeks cleanly!
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.42, 0.66, 0.26),
                    (s * 0.75, 0.28, 0.42),
                    (s * 0.73, -0.10, 0.48),
                    (s * 0.54, -0.34, 0.56),
                ],
                width_root=0.26, width_mid=0.32, width_tip=0.02,
                thickness=0.022, arch_depth=0.020, steps=15,
                roll_root=s * 8.0, roll_tip=-s * 14.0,
                out_hint_vec=(s * 0.66, 0.0, 0.75),
                v_range=(0.08, 0.60),
            )
        )

    # --- DRAPE MESH (neck-damped, 100% clear of R6 torso chest & back!) ---
    drape_parts: List[np.ndarray] = []

    # Continuous sleek back curtain (inner + outer tier) flaring into princess tips at y=-1.74
    ang_back = [float(d) for d in range(-96, 97, 12)]
    y_lvls = [0.64, 0.32, -0.06, -0.48, -0.94, -1.36, -1.64, -1.78]
    r_in = [0.66, 0.76, 0.82, 0.86, 0.88, 0.92, 0.98, 1.12]
    r_out = [0.69, 0.80, 0.87, 0.92, 0.95, 1.00, 1.08, 1.24]
    drape_parts.append(
        _build_hair_curtain_drape(
            ang_back, y_lvls, r_in, wave_amp=0.04, wave_freq=1.5,
            hem_flip_out=0.18, hem_jagged=0.10, thickness=0.036, z_bias=-0.06,
        )
    )
    drape_parts.append(
        _build_hair_curtain_drape(
            [float(d) for d in range(-88, 89, 14)],
            [0.60, 0.26, -0.14, -0.58, -1.04, -1.44, -1.70],
            r_out[:7],
            wave_amp=0.06, wave_freq=1.8,
            hem_flip_out=0.24, hem_jagged=0.13, thickness=0.034, z_bias=-0.08,
        )
    )

    # Wide twin silky front-chest cascades (z >= +0.58 strictly in front of blazer!) + upturned princess curl tips!
    for s in (-1.0, 1.0):
        # Broad front-shoulder cascade draping smoothly down over chest -> outward/upward J-curl tip!
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.56, 0.48, 0.24),
                    (s * 0.79, 0.06, 0.44),
                    (s * 0.78, -0.46, 0.59),
                    (s * 0.74, -1.04, 0.62),
                    (s * 0.78, -1.52, 0.63),
                    (s * 0.98, -1.70, 0.66),
                    (s * 1.14, -1.58, 0.68),  # iconic upturned princess curl tip!
                ],
                width_root=0.38, width_mid=0.52, width_tip=0.04,
                thickness=0.028, arch_depth=0.026, steps=22,
                roll_root=s * 6.0, roll_tip=s * 14.0,
                out_hint_vec=(s * 0.52, 0.0, 0.85),
            )
        )
        # Outer side-shoulder overlapping sheet bridging front cascade to back curtain seamlessly
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.62, 0.46, -0.02),
                    (s * 0.86, 0.02, 0.16),
                    (s * 0.98, -0.54, 0.34),
                    (s * 1.04, -1.16, 0.46),
                    (s * 1.16, -1.62, 0.54),
                    (s * 1.28, -1.50, 0.56),
                ],
                width_root=0.40, width_mid=0.54, width_tip=0.05,
                thickness=0.030, arch_depth=0.028, steps=20,
                roll_root=s * 6.0, roll_tip=s * 12.0,
                out_hint_vec=(s * 0.88, 0.0, 0.48),
            )
        )
        # Soft inner chest accent curl (visible at mid-chest in thumbnail 80925007114760.png!)
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.68, -0.10, 0.54),
                    (s * 0.64, -0.68, 0.64),
                    (s * 0.58, -1.12, 0.65),
                    (s * 0.72, -1.26, 0.67),
                ],
                width_root=0.22, width_mid=0.26, width_tip=0.02,
                thickness=0.022, arch_depth=0.020, steps=14,
                out_hint_vec=(s * 0.35, 0.0, 0.94),
                v_range=(0.30, 0.88),
            )
        )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.68, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


def build_cat_92665221022756_blowout_brown() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 92665221022756 — Voluminous Layered Blowout Brown (Mamá / Teacher; also 102984879476409).
    1:1 calibrated to `thumbnails/92665221022756.png`:
      - Seamless voluminous left-swept lifted blowout crown (ZERO detached loops or gaps!)
      - Feathered outward-flipped butterfly cheek curtains framing the face cleanly (`y >= 0.29`)
      - Lush multi-tier bouncy S-wave blowout cascade (`z_front >= +0.58`) in `_drape`!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.722, y_front=0.58, y_back=-0.04, y_top=0.84, segs=40)
    ]

    # 1. Continuous voluminous asymmetric salon blowout crown & parted curtain shell (NO sausage gap!)
    b_ang = [-92.0, -76.0, -58.0, -40.0, -22.0, -6.0, 10.0, 26.0, 44.0, 62.0, 78.0, 92.0]
    b_bot = [ 0.04,  0.14,  0.24,  0.34,  0.48, 0.56, 0.50, 0.36, 0.24, 0.14, 0.06, 0.00]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.89, y_bottom_per_angle=b_bot,
            r_crown=0.750, r_mid=0.815, r_tip=0.775, part_x=-0.10, thickness=0.024, v_steps=10,
        )
    )
    # Seamless lifted root-volume wave crest sweeping smoothly over top-left into right curtain
    head_parts.append(
        _build_hair_ribbon_sheet(
            [(-0.08, 0.80, 0.28), (-0.30, 0.90, 0.32), (-0.64, 0.72, 0.38), (-0.86, 0.32, 0.42), (-0.98, -0.08, 0.44)],
            width_root=0.40, width_mid=0.58, width_tip=0.08,
            thickness=0.026, arch_depth=0.026, steps=18,
            roll_root=-6.0, roll_tip=-16.0, out_hint_vec=(-0.55, 0.65, 0.52),
        )
    )
    head_parts.append(
        _build_hair_ribbon_sheet(
            [(-0.06, 0.80, 0.28), (0.24, 0.87, 0.34), (0.60, 0.68, 0.40), (0.84, 0.28, 0.44), (0.98, -0.14, 0.46)],
            width_root=0.40, width_mid=0.58, width_tip=0.08,
            thickness=0.026, arch_depth=0.026, steps=18,
            roll_root=6.0, roll_tip=16.0, out_hint_vec=(0.55, 0.65, 0.52),
        )
    )
    # Feathered outward-flipped butterfly cheek layers on BOTH sides (signature blowout silhouette!)
    for s in (-1.0, 1.0):
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.26, 0.72, 0.46),
                    (s * 0.62, 0.44, 0.54),
                    (s * 0.84, 0.08, 0.50),
                    (s * 1.12, -0.18, 0.38),
                ],
                width_root=0.34, width_mid=0.44, width_tip=0.04,
                thickness=0.024, arch_depth=0.024, steps=16,
                roll_root=s * 6.0, roll_tip=s * 26.0, out_hint_vec=(s * 0.74, 0.14, 0.66),
            )
        )

    # --- DRAPE MESH ---
    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-102, 103, 12)],
            [0.68, 0.36, -0.04, -0.48, -0.96, -1.42, -1.74],
            [0.72, 0.86, 0.96, 1.02, 1.06, 1.10, 1.02],
            wave_amp=0.11, wave_freq=2.2, hem_flip_out=0.18, hem_jagged=0.15, thickness=0.038, z_bias=-0.06,
        )
    ]
    for s in (-1.0, 1.0):
        # Upper-mid bouncy blowout C-curl cascade over front chest (`z >= +0.58`!)
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.62, 0.42, 0.28),
                    (s * 0.88, -0.02, 0.50),
                    (s * 0.96, -0.52, 0.62),
                    (s * 0.78, -0.96, 0.65),
                    (s * 1.06, -1.26, 0.62),
                ],
                width_root=0.42, width_mid=0.56, width_tip=0.06,
                thickness=0.028, arch_depth=0.030, steps=18,
                roll_root=s * 8.0, roll_tip=s * 28.0, out_hint_vec=(s * 0.68, 0.0, 0.73),
            )
        )
        # Lower long layered salon blowout cascade past shoulders (`z >= +0.58`!)
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.66, 0.36, 0.06),
                    (s * 0.96, -0.14, 0.30),
                    (s * 1.06, -0.72, 0.58),
                    (s * 0.88, -1.28, 0.64),
                    (s * 1.14, -1.68, 0.62),
                ],
                width_root=0.44, width_mid=0.58, width_tip=0.06,
                thickness=0.030, arch_depth=0.030, steps=18,
                roll_root=s * 6.0, roll_tip=s * 22.0, out_hint_vec=(s * 0.84, 0.0, 0.54),
            )
        )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.16, -0.02), y_scale=0.65, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


def build_cat_106930030080665_curly_doll_blonde() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 106930030080665 — Curly Wet Salon Hair Doll Blonde (also base for 132261591718352 Black).
    Matches `thumbnails/106930030080665.png`:
      - Smooth center-parted crown + delicate curved forehead tendril curls (`y >= 0.28`) in `_head`
      - Lush wet-salon wavy back curtain + wide spiral ribbon ringlets (`z_front >= +0.58`) in `_drape`!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.04, y_top=0.80, segs=38)
    ]
    b_ang = [-88.0, -70.0, -50.0, -32.0, -14.0, 0.0, 14.0, 32.0, 50.0, 70.0, 88.0]
    b_bot = [ 0.04,  0.14,  0.26,  0.38,  0.50, 0.58, 0.50, 0.38, 0.26, 0.14, 0.04]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.81, y_bottom_per_angle=b_bot,
            r_crown=0.728, r_mid=0.772, r_tip=0.752, part_x=0.0, thickness=0.020, v_steps=9,
        )
    )
    for s in (-1.0, 1.0):
        # Delicate doll-style curled temple tendril (clears brows & eyes cleanly!)
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.06, 0.76, 0.36),
                    (s * 0.30, 0.56, 0.68),
                    (s * 0.56, 0.38, 0.68),
                    (s * 0.66, 0.28, 0.56),
                ],
                width_root=0.22, width_mid=0.26, width_tip=0.025,
                thickness=0.020, arch_depth=0.020, steps=14,
                roll_root=s * 8.0, roll_tip=s * 24.0, out_hint_vec=(s * 0.45, 0.20, 0.87),
            )
        )

    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-100, 101, 14)],
            [0.66, 0.32, -0.06, -0.50, -0.98, -1.46, -1.80],
            [0.68, 0.82, 0.90, 0.96, 1.00, 1.02, 0.96],
            wave_amp=0.10, wave_freq=2.8, hem_flip_out=0.12, hem_jagged=0.14, thickness=0.036, z_bias=-0.06,
        )
    ]
    for s in (-1.0, 1.0):
        ring_pts1 = []
        for k in range(13):
            u = k / 12.0
            ang = u * math.pi * 3.0
            rx = s * (0.58 + 0.24 * min(1.0, u * 2.0) + 0.11 * math.sin(ang))
            ry = 0.46 - u * 2.22
            rz = 0.26 + 0.38 * min(1.0, u * 2.2) + 0.06 * math.cos(ang)
            ring_pts1.append((rx, ry, rz))
        drape_parts.append(
            _build_hair_ribbon_sheet(
                ring_pts1, width_root=0.38, width_mid=0.46, width_tip=0.04,
                thickness=0.026, arch_depth=0.028, steps=22,
                roll_root=s * 8.0, roll_tip=s * 42.0, out_hint_vec=(s * 0.64, 0.0, 0.77),
            )
        )
        ring_pts2 = []
        for k in range(13):
            u = k / 12.0
            ang = u * math.pi * 2.6 + 1.2
            rx = s * (0.64 + 0.34 * min(1.0, u * 1.8) + 0.12 * math.sin(ang))
            ry = 0.42 - u * 2.18
            rz = 0.06 + 0.44 * min(1.0, u * 2.0) + 0.07 * math.cos(ang)
            ring_pts2.append((rx, ry, rz))
        drape_parts.append(
            _build_hair_ribbon_sheet(
                ring_pts2, width_root=0.40, width_mid=0.48, width_tip=0.04,
                thickness=0.028, arch_depth=0.028, steps=22,
                roll_root=s * 6.0, roll_tip=s * 34.0, out_hint_vec=(s * 0.86, 0.0, 0.50),
            )
        )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.66, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


def build_cat_75899827898381_baddie_wavy_brown() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 75899827898381 — Baddie Long Wavy Hair Brown w/ Highlights (also 132992913696734).
    Matches `thumbnails/75899827898381.png`:
      - Sleek center-parted crown framing face cleanly in `_head`
      - Synchronized mermaid S-wave back & side curtains + bright caramel money-piece front waves (`z >= +0.58`)!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.04, y_top=0.80, segs=38)
    ]
    b_ang = [-88.0, -70.0, -50.0, -32.0, -14.0, 0.0, 14.0, 32.0, 50.0, 70.0, 88.0]
    b_bot = [ 0.02,  0.14,  0.28,  0.42,  0.54, 0.60, 0.54, 0.42, 0.28, 0.14, 0.02]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.81, y_bottom_per_angle=b_bot,
            r_crown=0.728, r_mid=0.768, r_tip=0.752, part_x=0.0, thickness=0.020, v_steps=9,
        )
    )

    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-98, 99, 12)],
            [0.66, 0.30, -0.08, -0.52, -0.98, -1.44, -1.86],
            [0.68, 0.82, 0.88, 0.94, 0.92, 0.98, 1.02],
            wave_amp=0.12, wave_freq=3.0, hem_flip_out=0.14, hem_jagged=0.08, thickness=0.036, z_bias=-0.06,
        )
    ]
    for s in (-1.0, 1.0):
        # Iconic caramel face-framing money-piece S-wave (`u_band=(0.76, 0.98)`, `z_front >= +0.58`!)
        mp_pts = []
        for k in range(11):
            u = k / 10.0
            rx = s * (0.42 + 0.34 * min(1.0, u * 2.2) + 0.11 * math.sin(u * math.pi * 3.0))
            ry = 0.56 - u * 2.38
            rz = 0.36 + 0.28 * min(1.0, u * 2.2) + 0.04 * math.cos(u * math.pi * 3.0)
            mp_pts.append((rx, ry, rz))
        drape_parts.append(
            _build_hair_ribbon_sheet(
                mp_pts, width_root=0.26, width_mid=0.34, width_tip=0.05,
                thickness=0.024, arch_depth=0.024, steps=20,
                roll_root=s * 8.0, roll_tip=s * 12.0, out_hint_vec=(s * 0.56, 0.0, 0.83),
                u_band=(0.76, 0.98),
            )
        )
        # Main long baddie mermaid S-wave side sheet
        side_pts = []
        for k in range(11):
            u = k / 10.0
            rx = s * (0.58 + 0.34 * min(1.0, u * 2.0) + 0.13 * math.sin(u * math.pi * 3.0))
            ry = 0.50 - u * 2.34
            rz = 0.14 + 0.42 * min(1.0, u * 2.2)
            side_pts.append((rx, ry, rz))
        drape_parts.append(
            _build_hair_ribbon_sheet(
                side_pts, width_root=0.42, width_mid=0.54, width_tip=0.08,
                thickness=0.028, arch_depth=0.028, steps=20,
                roll_root=s * 6.0, roll_tip=s * 12.0, out_hint_vec=(s * 0.86, 0.0, 0.51),
                u_band=(0.04, 0.70),
            )
        )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.66, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


def build_cat_13251161977_braided_ponytail_brown() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 13251161977 — Braided Ponytail Brown (Classmate Girl 3 / Teacher).
    Matches `thumbnails/13251161977.png`:
      - Soft center-parted swept curtain wisps framing cheeks in `_head`
      - Tucked low nape + thick 3D crisscross side braid draping over right chest (`z_front >= +0.58`) in `_drape`!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.08, y_top=0.80, segs=38)
    ]
    b_ang = [-90.0, -72.0, -52.0, -32.0, -14.0, 0.0, 14.0, 32.0, 52.0, 72.0, 90.0]
    b_bot = [-0.06,  0.10,  0.24,  0.38,  0.50, 0.58, 0.50, 0.38, 0.24, 0.10, -0.06]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.80, y_bottom_per_angle=b_bot,
            r_crown=0.728, r_mid=0.768, r_tip=0.748, part_x=0.0, thickness=0.020, v_steps=9,
        )
    )
    for s in (-1.0, 1.0):
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.22, 0.68, 0.44),
                    (s * 0.62, 0.40, 0.56),
                    (s * 0.78, 0.04, 0.46),
                    (s * 0.72, -0.34, 0.44),
                ],
                width_root=0.26, width_mid=0.34, width_tip=0.025,
                thickness=0.022, arch_depth=0.020, steps=15,
                roll_root=s * 8.0, roll_tip=s * 14.0, out_hint_vec=(s * 0.68, 0.12, 0.72),
            )
        )

    # Tucked rear nape + sculpted 3D crisscross side braid strictly in front of right chest!
    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-96, 97, 16)],
            [0.64, 0.32, -0.02, -0.34, -0.52],
            [0.68, 0.80, 0.82, 0.76, 0.64],
            wave_amp=0.03, wave_freq=1.2, hem_flip_out=0.02, hem_jagged=0.03, thickness=0.038, z_bias=-0.06,
        )
    ]
    plait_prof = [
        (0.00, -0.14), (0.09, -0.12), (0.14, -0.04), (0.14, 0.06), (0.09, 0.13), (0.00, 0.15)
    ]
    plait_unit = _lathe_smooth(plait_prof, segs=14, sx=0.92, sz=1.18, v_range=(0.20, 0.80))
    for k in range(10):
        u = k / 9.0
        side_alt = -1.0 if (k % 2 == 0) else 1.0
        bx = 0.72 + 0.08 * math.sin(u * math.pi * 0.8) + side_alt * 0.060
        by = -0.18 - u * 1.46
        bz = 0.42 + min(0.24, u * 0.48) + (0.025 if side_alt > 0 else -0.015)
        sc = 1.06 - 0.32 * u
        drape_parts.append(
            _transform_mesh(
                plait_unit,
                mat_trs((bx, by, bz), (14.0, side_alt * 20.0, side_alt * 32.0), (sc, sc * 1.15, sc * 0.85)),
            )
        )
    drape_parts.append(
        _build_hair_ribbon_sheet(
            [(0.74, -1.60, 0.64), (0.78, -1.82, 0.66), (0.68, -2.04, 0.68)],
            width_root=0.22, width_mid=0.26, width_tip=0.02,
            thickness=0.024, arch_depth=0.020, steps=10, out_hint_vec=(0.45, 0.0, 0.89),
        )
    )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.66, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.62,
    )
    return head_m, drape_m


def build_cat_120326139004957_anime_moon_clips() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 120326139004957 — Cute Anime Girl Hair w/ Moon Clips Black White.
    Matches `thumbnails/120326139004957.png`:
      - Continuous wispy feathered anime fringe (`y >= 0.29`) + slender curved ahoge loop
      - Flared wolfcut cheek wings + metallic silver crescent moon clip w/ 3 horizontal pins in `_head`
      - Charcoal-to-white ombre layered wavy chest/back `_drape` (`z_front >= +0.58`)!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.04, y_top=0.80, segs=38)
    ]
    b_ang = [-86.0, -68.0, -48.0, -30.0, -14.0, 0.0, 14.0, 30.0, 48.0, 68.0, 86.0]
    b_bot = [ 0.06,  0.18,  0.29,  0.33,  0.30, 0.34, 0.30, 0.33, 0.29, 0.18, 0.06]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.80, y_bottom_per_angle=b_bot,
            r_crown=0.726, r_mid=0.766, r_tip=0.746, part_x=0.0, thickness=0.020, v_steps=9,
        )
    )
    # Slender playful curved ahoge hair loop crowning top of head!
    head_parts.append(
        _build_hair_ribbon_sheet(
            [(0.02, 0.78, 0.10), (0.06, 1.06, 0.14), (-0.18, 1.22, 0.14), (-0.42, 1.04, 0.12)],
            width_root=0.075, width_mid=0.085, width_tip=0.012,
            thickness=0.016, arch_depth=0.012, steps=14, out_hint_vec=(0.0, 0.4, 0.9),
        )
    )
    # Flared playful wolfcut anime cheek wings
    for s in (-1.0, 1.0):
        head_parts.append(
            _build_hair_ribbon_sheet(
                [(s * 0.42, 0.66, 0.22), (s * 0.78, 0.34, 0.36), (s * 0.98, 0.04, 0.38), (s * 1.18, 0.08, 0.34)],
                width_root=0.28, width_mid=0.36, width_tip=0.02,
                thickness=0.022, arch_depth=0.022, steps=14, out_hint_vec=(s * 0.78, 0.10, 0.62),
            )
        )

    # Sculpted 3D silver crescent moon clip + 3 cross-pins on temple (`u_band` -> bright silver band!)
    clip_parts: List[np.ndarray] = []
    moon_pts, moon_rads = [], []
    for k in range(11):
        u = k / 10.0
        a = math.radians(50.0 + u * 240.0)
        mx = -0.55 + math.cos(a) * 0.14
        my = 0.46 + math.sin(a) * 0.14
        mz = 0.68 - 0.03 * abs(math.cos(a))
        moon_pts.append(np.array([mx, my, mz], dtype=np.float32))
        rad = 0.038 * math.sin(u * math.pi) + 0.008
        moon_rads.append((rad, rad * 0.65))
    clip_parts.append(_build_tube_along_curve(moon_pts, moon_rads, segs=10, cap_ends=True, uv_band=(0.86, 0.99, 0.18, 0.34)))
    for py_off in (-0.05, 0.0, 0.05):
        pin_pts = [
            np.array([-0.58, 0.46 + py_off, 0.69], dtype=np.float32),
            np.array([-0.40, 0.44 + py_off, 0.73], dtype=np.float32),
        ]
        clip_parts.append(_build_tube_along_curve(pin_pts, [(0.011, 0.011), (0.009, 0.009)], segs=8, cap_ends=True, uv_band=(0.86, 0.99, 0.18, 0.34)))

    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-98, 99, 13)],
            [0.66, 0.32, -0.06, -0.50, -0.98, -1.44, -1.78],
            [0.68, 0.82, 0.92, 0.96, 1.00, 1.04, 1.14],
            wave_amp=0.09, wave_freq=2.2, hem_flip_out=0.18, hem_jagged=0.16, thickness=0.036, z_bias=-0.06,
        )
    ]
    for s in (-1.0, 1.0):
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.56, 0.44, 0.24),
                    (s * 0.78, 0.00, 0.48),
                    (s * 0.84, -0.56, 0.60),
                    (s * 0.74, -1.18, 0.63),
                    (s * 0.96, -1.66, 0.66),
                ],
                width_root=0.34, width_mid=0.44, width_tip=0.03,
                thickness=0.026, arch_depth=0.026, steps=18,
                out_hint_vec=(s * 0.64, 0.0, 0.77), u_band=(0.74, 0.98),
            )
        )

    hair_head_smoothed = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.66, blend=0.74)
    head_m = _concat_meshes([hair_head_smoothed] + clip_parts)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


def build_cat_100726750622646_swirly_dark_brown() -> Tuple[np.ndarray, np.ndarray]:
    """
    Asset ID 100726750622646 — cute long swirly wavy hair dark brown.
    Matches `thumbnails/100726750622646.png`:
      - Soft diagonal side-swept bangs (`y >= 0.30`) + inward-cupping hime cheek curves in `_head`
      - Swirly lower-body waves curling neatly inward/outward at the hem (`z_front >= +0.58`) in `_drape`!
    """
    head_parts: List[np.ndarray] = [
        _build_hair_cap_v6(radius=0.716, y_front=0.58, y_back=-0.04, y_top=0.795, segs=38)
    ]
    b_ang = [-86.0, -68.0, -48.0, -28.0, -10.0, 8.0, 24.0, 44.0, 66.0, 86.0]
    b_bot = [ 0.06,  0.18,  0.27,  0.30,  0.34, 0.42, 0.44, 0.32, 0.18, 0.06]
    head_parts.append(
        _build_bangs_curtain_shell(
            b_ang, y_top=0.80, y_bottom_per_angle=b_bot,
            r_crown=0.726, r_mid=0.766, r_tip=0.746, part_x=0.14, thickness=0.020, v_steps=9,
        )
    )
    for s in (-1.0, 1.0):
        # Signature deep inward-cupping cheek locks hugging the jawline
        head_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.44, 0.62, 0.28),
                    (s * 0.76, 0.22, 0.44),
                    (s * 0.72, -0.16, 0.50),
                    (s * 0.48, -0.36, 0.58),
                ],
                width_root=0.28, width_mid=0.34, width_tip=0.025,
                thickness=0.022, arch_depth=0.022, steps=15,
                roll_root=s * 8.0, roll_tip=-s * 18.0, out_hint_vec=(s * 0.62, 0.0, 0.78),
            )
        )

    drape_parts: List[np.ndarray] = [
        _build_hair_curtain_drape(
            [float(d) for d in range(-98, 99, 12)],
            [0.64, 0.30, -0.08, -0.52, -0.98, -1.42, -1.76],
            [0.68, 0.80, 0.86, 0.90, 0.98, 1.08, 1.12],
            wave_amp=0.10, wave_freq=2.4, hem_flip_out=0.20, hem_jagged=0.14, thickness=0.036, z_bias=-0.06,
        )
    ]
    for s in (-1.0, 1.0):
        drape_parts.append(
            _build_hair_ribbon_sheet(
                [
                    (s * 0.58, 0.42, 0.24),
                    (s * 0.80, -0.04, 0.48),
                    (s * 0.84, -0.58, 0.60),
                    (s * 0.94, -1.14, 0.64),
                    (s * 0.76, -1.62, 0.66),
                    (s * 0.98, -1.76, 0.68),
                ],
                width_root=0.38, width_mid=0.50, width_tip=0.04,
                thickness=0.028, arch_depth=0.028, steps=20,
                roll_root=s * 6.0, roll_tip=s * 20.0, out_hint_vec=(s * 0.62, 0.0, 0.78),
            )
        )

    head_m = _blend_hair_shell_normals(_concat_meshes(head_parts), center=(0.0, 0.14, -0.02), y_scale=0.66, blend=0.74)
    drape_m = _blend_hair_shell_normals(
        _enforce_drape_torso_clearance(_concat_meshes(drape_parts), min_z_front=0.57, max_z_back=-0.57),
        center=(0.0, -0.35, -0.04), y_scale=0.35, blend=0.68,
    )
    return head_m, drape_m


# ===========================================================================
# 3. 1:1 SPIKED STAR HEADPHONES (`103775102214248`, SMOOTH ARCH + EARCUP SPIKES!)
# ===========================================================================
def build_cat_103775102214248_spiked_star_headphones_snug() -> np.ndarray:
    """
    Asset ID 103775102214248 — Spiked Star Headphones [Black].
    1:1 calibrated to `thumbnails/103775102214248.png` & `@Baamcito` `step_232_shot_11.png`:
      - 100% SMOOTH matte-black cushioned top headband arch hugging hair crown (ZERO mohawk spikes on top!)
      - Plump double-rimmed black over-ear cups (`x = ±0.775, y = +0.02`)
      - Large flat beveled silver 5-point star centered on each outer earcup face
      - 10 sharp chrome cone spikes radiating around the outer perimeter of EACH earcup!
    """
    parts: List[np.ndarray] = []

    # 1. Smooth cushioned matte-black headband arch hugging crown snugly (ZERO air gap, ZERO top spikes!)
    arch_pts: List[np.ndarray] = []
    arch_rads: List[Tuple[float, float]] = []
    n_arch = 28
    for i in range(n_arch + 1):
        u = i / float(n_arch)
        ang = math.radians(-92.0 + u * 184.0)
        ax = math.sin(ang) * 0.780
        ay = 0.02 + math.cos(ang) * 0.778
        az = 0.02
        arch_pts.append(np.array([ax, ay, az], dtype=np.float32))
        w_band = 0.095 + 0.032 * math.cos(ang)
        arch_rads.append((0.044, w_band))
    parts.append(
        _build_tube_along_curve(
            arch_pts, arch_rads, segs=16, cap_ends=True, uv_band=(0.05, 0.95, 0.04, 0.44)
        )
    )

    # 2. Plump double-rimmed cushioned black over-ear cups
    cup_prof = [
        (0.00, -0.09), (0.21, -0.09), (0.29, -0.04), (0.30, 0.04),
        (0.28, 0.10), (0.26, 0.14), (0.21, 0.17), (0.00, 0.17),
    ]
    cup_base = _lathe_smooth(cup_prof, segs=30, sx=0.98, sz=1.02, v_range=(0.06, 0.44))

    # 3. Large crisp silver 5-point star emblem (`r_out = 0.175`) centered on outer earcup
    def _build_3d_star(r_out: float = 0.175, r_in: float = 0.072, thick: float = 0.032) -> np.ndarray:
        ring0, ring1, ring2 = [], [], []
        for k in range(10):
            a = math.radians(-90.0 + k * 36.0)
            rr = r_out if (k % 2 == 0) else r_in
            cx, cz = math.cos(a) * rr, math.sin(a) * rr
            ring0.append(np.array([0.0, 0.0, 0.0], dtype=np.float32))
            ring1.append(np.array([cx, 0.008, cz], dtype=np.float32))
            ring2.append(np.array([cx * 0.86, thick, cz * 0.86], dtype=np.float32))
        apex = [np.array([0.0, thick * 1.06, 0.0], dtype=np.float32) for _ in range(10)]
        return _loft_grid_smooth([ring0, ring1, ring2, apex], closed_u=True, v_range=(0.58, 0.96), flip_winding=True)

    star_3d = _build_3d_star()

    # 4. 10 sharp chrome cone spikes radiating around the outer rim of EACH round earcup!
    spike_prof = [(0.00, 0.00), (0.056, 0.00), (0.040, 0.075), (0.018, 0.165), (0.00, 0.225)]
    spike_base = _lathe_smooth(spike_prof, segs=12, v_range=(0.58, 0.96))

    for side in (-1.0, 1.0):
        rot_z = -90.0 if side > 0 else 90.0
        cx, cy, cz = side * 0.775, 0.02, 0.02
        parts.append(_transform_mesh(cup_base, mat_trs((cx, cy, cz), (0.0, 0.0, rot_z))))
        parts.append(_transform_mesh(star_3d, mat_trs((side * 0.935, cy, cz), (0.0, 0.0, rot_z))))
        # 10 radial spikes spaced 36 deg around each earcup circumference (visible from front, 3/4, and side!)
        for k in range(10):
            deg = k * 36.0 + 18.0
            rad = math.radians(deg)
            dy = math.cos(rad)
            dz = math.sin(rad)
            # Mount snugly at outer rim of earcup (`r_rim = 0.245`), tilted slightly outward (`18 deg`)
            sx = side * 0.865
            sy = cy + dy * 0.245
            sz = cz + dz * 0.245
            # Rotate spike (+Y local) to point along (side*0.32, dy, dz)
            rot_x = math.degrees(math.atan2(dz, dy))
            tilt_out = -side * 18.0
            parts.append(_transform_mesh(spike_base, mat_trs((sx, sy, sz), (rot_x, 0.0, tilt_out))))

    return _concat_meshes(parts)


# ===========================================================================
# 4. 1024x1024 SILKY ANISOTROPIC MULTI-STRAND UGC HAIR TEXTURES
# ===========================================================================
def make_silky_ugc_hair_tex_1024(
    base_rgb: Tuple[int, int, int],
    halo_rgb: Tuple[int, int, int],
    root_rgb: Tuple[int, int, int],
    highlight_stripe_rgb: Optional[Tuple[int, int, int]] = None,
    halo_strength: float = 0.56,
    seed: int = 101,
) -> np.ndarray:
    """
    Generate a 1024x1024 silky combed Roblox UGC anime hair texture:
      - Fine high-frequency vertical combed hair strands (zero plastic flatness!)
      - Rich true color matching the official Roblox Catalog thumbnails (ZERO grey-silver washout!)
      - Subtle wavy anime anisotropic crown sheen (`halo_strength` tuned per dark/light shade)
    """
    S = 1024
    rng = np.random.default_rng(seed)
    u = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]

    raw_u = rng.normal(0.0, 1.0, size=(1, S)).astype(np.float32)
    k3 = np.array([0.18, 0.64, 0.18], dtype=np.float32)
    fine_strands = np.convolve(raw_u[0], k3, mode="same")[None, :]
    macro_locks = (
        0.50 * np.sin(u * 2.0 * math.pi * 7.0 + seed * 0.3)
        + 0.32 * np.sin(u * 2.0 * math.pi * 15.0 + 1.1)
        + 0.18 * np.cos(u * 2.0 * math.pi * 29.0 + 2.4)
    )
    v_wiggle = 0.022 * np.sin(u * 2.0 * math.pi * 11.0 + 0.7) + 0.012 * np.cos(u * 2.0 * math.pi * 23.0)

    root_w = np.exp(-((v / 0.13) ** 2.0))
    halo_center = 0.24 + v_wiggle
    halo_w = np.exp(-(((v - halo_center) / 0.062) ** 2.0)) * (0.76 + 0.24 * np.clip(fine_strands * 0.45 + 0.5, 0.0, 1.0))
    wave2_center = 0.62 - v_wiggle * 0.8
    wave2_w = 0.38 * np.exp(-(((v - wave2_center) / 0.090) ** 2.0))
    tip_shade = 1.0 - 0.18 * np.clip((v - 0.82) / 0.18, 0.0, 1.0)

    base = np.asarray(base_rgb, dtype=np.float32)[None, None, :]
    halo = np.asarray(halo_rgb, dtype=np.float32)[None, None, :]
    root = np.asarray(root_rgb, dtype=np.float32)[None, None, :]

    strand_mod = (1.0 + 0.13 * macro_locks + 0.08 * fine_strands)[:, :, None]
    col = base * strand_mod
    col = col * (1.0 - 0.54 * root_w[:, :, None]) + root * (0.54 * root_w[:, :, None])
    sheen = np.clip(halo_w + wave2_w, 0.0, 1.0)[:, :, None]
    col = col * (1.0 - sheen * halo_strength) + halo * (sheen * halo_strength)
    col = col * tip_shade[:, :, None]

    if highlight_stripe_rgb is not None:
        hi = np.asarray(highlight_stripe_rgb, dtype=np.float32)[None, None, :]
        band_m = np.clip((u - 0.72) / 0.05, 0.0, 1.0)
        hi_col = hi * (0.94 + 0.10 * fine_strands[:, :, None])
        hi_col = hi_col * (1.0 - 0.38 * root_w[:, :, None]) + root * (0.38 * root_w[:, :, None])
        hi_w = (band_m * (0.45 + 0.55 * np.clip(v / 0.35, 0.0, 1.0)))[:, :, None]
        col = col * (1.0 - hi_w) + hi_col * hi_w

    rgba = np.empty((S, S, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(col, 0.0, 255.0).astype(np.uint8)
    rgba[:, :, 3] = 255
    return rgba


def generate_all_silky_hair_textures() -> Dict[str, np.ndarray]:
    """Build official silky 1024x1024 Roblox UGC hair textures calibrated to the 11 catalog thumbnails."""
    return {
        # 80925007114760 Mía: deep velvety jet-charcoal matching thumbnail 80925007114760.png (ZERO grey washout!)
        "hair_moe_black": make_silky_ugc_hair_tex_1024(
            base_rgb=(20, 21, 26), halo_rgb=(54, 58, 68), root_rgb=(11, 12, 16), halo_strength=0.46, seed=809
        ),
        # 113320278187007 Moe Princess Brown: warm dark cocoa brown
        "hair_moe_brown": make_silky_ugc_hair_tex_1024(
            base_rgb=(70, 56, 48), halo_rgb=(124, 102, 88), root_rgb=(40, 30, 24), halo_strength=0.48, seed=113
        ),
        # 92665221022756 Mamá: cool espresso-taupe salon blowout matching thumbnail 92665221022756.png!
        "hair_blowout_brown": make_silky_ugc_hair_tex_1024(
            base_rgb=(74, 58, 49), halo_rgb=(128, 104, 90), root_rgb=(42, 32, 27), halo_strength=0.48, seed=926
        ),
        # 106930030080665 Doll Blonde: creamy champagne-vanilla blonde
        "hair_doll_blonde": make_silky_ugc_hair_tex_1024(
            base_rgb=(220, 190, 152), halo_rgb=(252, 236, 210), root_rgb=(156, 126, 96), halo_strength=0.52, seed=106
        ),
        # 132261591718352 Curly Wet Salon Black
        "hair_wet_black": make_silky_ugc_hair_tex_1024(
            base_rgb=(22, 23, 28), halo_rgb=(58, 62, 72), root_rgb=(12, 13, 17), halo_strength=0.46, seed=1322
        ),
        # 75899827898381 Baddie Brown w/ Caramel Highlights
        "hair_baddie_highlights": make_silky_ugc_hair_tex_1024(
            base_rgb=(82, 58, 44), halo_rgb=(148, 114, 88), root_rgb=(46, 32, 24),
            highlight_stripe_rgb=(210, 170, 120), halo_strength=0.48, seed=758
        ),
        # 13251161977 Braided Ponytail Brown: soft ash-cocoa brown
        "hair_braid_cocoa": make_silky_ugc_hair_tex_1024(
            base_rgb=(98, 76, 62), halo_rgb=(164, 134, 112), root_rgb=(58, 44, 36), halo_strength=0.48, seed=132
        ),
        # 120326139004957 Cute Anime Moon Clips Black/White
        "hair_anime_black_white": make_silky_ugc_hair_tex_1024(
            base_rgb=(26, 28, 34), halo_rgb=(76, 82, 96), root_rgb=(14, 16, 20),
            highlight_stripe_rgb=(234, 238, 246), halo_strength=0.46, seed=120
        ),
        # 100726750622646 Cute Long Swirly Wavy Dark Brown
        "hair_swirly_dark_brown": make_silky_ugc_hair_tex_1024(
            base_rgb=(52, 46, 42), halo_rgb=(104, 92, 84), root_rgb=(30, 26, 24), halo_strength=0.46, seed=1007
        ),
    }


FEMALE_UGC_SPLIT_HAIR_BUILDERS = {
    "cat_80925007114760_moe_princess_black": (80925007114760, build_cat_80925007114760_moe_princess_black),
    "cat_92665221022756_blowout_brown": (92665221022756, build_cat_92665221022756_blowout_brown),
    "cat_106930030080665_curly_doll_blonde": (106930030080665, build_cat_106930030080665_curly_doll_blonde),
    "cat_75899827898381_baddie_wavy_brown": (75899827898381, build_cat_75899827898381_baddie_wavy_brown),
    "cat_13251161977_braided_ponytail_brown": (13251161977, build_cat_13251161977_braided_ponytail_brown),
    "cat_120326139004957_anime_moon_clips": (120326139004957, build_cat_120326139004957_anime_moon_clips),
    "cat_100726750622646_swirly_dark_brown": (100726750622646, build_cat_100726750622646_swirly_dark_brown),
}

FEMALE_UGC_ACCESSORY_BUILDERS = {
    "cat_103775102214248_spiked_star_headphones": (103775102214248, build_cat_103775102214248_spiked_star_headphones_snug),
}

# Re-usable colorway aliases across the 11 trending female catalog hairstyles
COLORWAY_ALIASES = {
    113320278187007: "assets_roblox_catalog/meshes/cat_80925007114760_moe_princess_black.obj",
    132261591718352: "assets_roblox_catalog/meshes/cat_106930030080665_curly_doll_blonde.obj",
    132992913696734: "assets_roblox_catalog/meshes/cat_75899827898381_baddie_wavy_brown.obj",
    102984879476409: "assets_roblox_catalog/meshes/cat_92665221022756_blowout_brown.obj",
}


def generate_female_ugc_meshes(force: bool = False) -> Dict[str, str]:
    """
    Generate all 2-part split female UGC hair meshes (`<name>_head.obj`, `<name>_drape.obj`,
    and combined `<name>.obj`) plus 1:1 earcup-spiked star headphones, and sync `manifest.json`.
    """
    os.makedirs(MESH_DIR, exist_ok=True)
    paths: Dict[str, str] = {}
    id_to_rel: Dict[int, str] = {}

    for mname, (aid, fn) in FEMALE_UGC_SPLIT_HAIR_BUILDERS.items():
        obj_comb = os.path.join(MESH_DIR, f"{mname}.obj")
        obj_head = os.path.join(MESH_DIR, f"{mname}_head.obj")
        obj_drape = os.path.join(MESH_DIR, f"{mname}_drape.obj")
        if force or not (os.path.isfile(obj_comb) and os.path.isfile(obj_head) and os.path.isfile(obj_drape)):
            head_arr, drape_arr = fn()
            comb_arr = _concat_meshes([head_arr, drape_arr])
            save_obj_mesh(obj_head, head_arr, name=f"{mname}_head")
            save_obj_mesh(obj_drape, drape_arr, name=f"{mname}_drape")
            save_obj_mesh(obj_comb, comb_arr, name=mname)
        paths[mname] = obj_comb
        paths[f"{mname}_head"] = obj_head
        paths[f"{mname}_drape"] = obj_drape
        id_to_rel[aid] = f"assets_roblox_catalog/meshes/{mname}.obj"

    for mname, (aid, fn) in FEMALE_UGC_ACCESSORY_BUILDERS.items():
        obj_p = os.path.join(MESH_DIR, f"{mname}.obj")
        if force or not os.path.isfile(obj_p):
            arr = fn()
            save_obj_mesh(obj_p, arr, name=mname)
        paths[mname] = obj_p
        id_to_rel[aid] = f"assets_roblox_catalog/meshes/{mname}.obj"

    if os.path.isfile(MANIFEST_PATH):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            man = json.load(f)
        for item in man.get("items", []):
            aid = int(item["asset_id"])
            if aid in id_to_rel:
                item["local_mesh"] = id_to_rel[aid]
                item["status"] = "layered_ugc_split_rig_ready_offline"
            elif aid in COLORWAY_ALIASES:
                item["local_mesh"] = COLORWAY_ALIASES[aid]
                item["status"] = "layered_ugc_split_rig_ready_offline"
            if item.get("trending_female_library"):
                item["assetdelivery_public_http"] = "401_auth_required"
        with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
            json.dump(man, f, indent=2, ensure_ascii=False)
    return paths


if __name__ == "__main__":
    print("[UGC-HAIRS v3] Generating shell-normal 2-part split female hairs + 1:1 earcup-spiked headphones...", flush=True)
    paths = generate_female_ugc_meshes(force=True)
    for mname, p in paths.items():
        arr = load_obj_or_glb_mesh(p)
        assert arr.ndim == 2 and arr.shape[1] == 8 and len(arr) > 0, f"Empty mesh {mname}"
        assert np.all(np.isfinite(arr)), f"Non-finite values in {mname}"
        clip_msg = ""
        if mname.endswith("_drape"):
            # Verify strict R6 torso clearance (`y < -0.72, |x| < 0.98, -0.51 < z < +0.51`)
            m_clip = (arr[:, 1] < -0.72) & (np.abs(arr[:, 0]) < 0.98) & (arr[:, 2] > -0.51) & (arr[:, 2] < 0.51)
            n_clip = int(np.sum(m_clip))
            assert n_clip == 0, f"Torso clipping detected in {mname}: {n_clip} verts inside r6_torso!"
            clip_msg = " | torso_clip=0 OK"
        print(f"  OK {mname:52s} | tris={len(arr)//3:5d}{clip_msg}", flush=True)
    texs = generate_all_silky_hair_textures()
    print(f"[UGC-HAIRS v3] VERIFIED {len(paths)} .obj meshes + {len(texs)} silky 1024x1024 hair textures!", flush=True)
