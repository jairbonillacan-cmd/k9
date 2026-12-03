"""
Dedicated Roblox R6 Animation Motor (Moon Animator / Blender R6 Rig V3).
Upgrades the 3D engine specifically for authentic Roblox R6 storytelling animations:
  1. Smooth uniform-radius filleted R6 meshes (`r6_torso` 1.98x1.98x0.98, `r6_limb` 0.96x1.98x0.96)
     with exact [0..1] clothing UV compatibility and crisp rounded shoulder/edge highlights.
  2. Exact Roblox Studio R6 `Motor6D` joint hierarchy:
       HumanoidRootPart -> RootJoint (Torso + squash/stretch)
         -> Neck (Head + 3D comic pop offset)
         -> Left/Right Shoulder at (±1.48, 1.50, 0) + arm center (0, -0.50, 0) + 3D shrug/reach offsets
         -> Left/Right Hip parented to Torso at (±0.50, 0, 0) with 3-axis turnout (zero waist shearing!)
         -> RightGrip / LeftGrip Motor6D at exact hand socket (0, -1.40, 0.24) + tossed prop arc!
  3. Vectorized analytical R6 foot-sole floor-contact solver (grounded feet/knees NEVER clip floor or float).
  4. Full Moon Animator easing curve suite (`expo_out`, `back_out`, `back_hard`, `elastic_out`, `bounce_out`,
     `quint_out`, `quart_out`, `cubic_out`, `sine_in_out`, `constant`) + multi-keyframe clip evaluator with
     per-joint overlapping action (torso leads -> head lags 30ms -> arms/grip lag 42ms).
  5. Velocity-driven secondary physics (capes billow on dives/dashes, fedora tips on jumps/shocks).
  6. Grounded R6 walk/step locomotion solver + discrete beat-synced direct-dialogue acting (zero sine loops!).
  7. 5 distinct R6 stadium spectator behaviours (clapping, fist pump, staggered jump, rail lean, neighbor chat).
"""
import math
from dataclasses import dataclass
import numpy as np

from engine_3d import mat_trs


# ===========================================================================
# 1. NATIVE SMOOTH-FILLETED ROBLOX R6 BLOCKY MESHES (UNIFORM BEVEL RADIUS!)
# ===========================================================================
def build_r6_block_mesh(wx: float, wy: float, wz: float, bevel: float = 0.085, segs: int = 4) -> np.ndarray:
    """
    Watertight smooth-filleted Roblox R6 rectangular part centered at origin.
    Exact size (wx, wy, wz) with uniform world-space corner/edge fillet `bevel`
    subdivided into `segs` equal-angle arc strips per bevel (smooth Phong catchlights)
    and exact 1:1 per-face UVs compatible with `engine_3d.build_beveled_box`.
    """
    hx, hy, hz = wx * 0.5, wy * 0.5, wz * 0.5
    b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
    ix, iy, iz = hx - b, hy - b, hz - b

    # Exact same 6-face basis as engine_3d.build_beveled_box (u_ax x v_ax == nrm -> CCW outward)
    faces = [
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),   # +Z (front)
        ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), # -Z (back)
        ((1, 0, 0), (0, 0, -1), (0, 1, 0)),  # +X (right)
        ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),  # -X (left)
        ((0, 1, 0), (1, 0, 0), (0, 0, -1)),  # +Y (top)
        ((0, -1, 0), (1, 0, 0), (0, 0, 1)),  # -Y (bottom)
    ]

    def axis_coords(half_ext: float):
        inner_e = half_ext - b
        # Equal-angle tangent spacing across [0 .. pi/4] so adjacent faces meet cleanly at 45 deg
        neg_pts = [-(inner_e + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(segs, -1, -1)]
        pos_pts = [(inner_e + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(0, segs + 1)]
        return neg_pts + pos_pts

    def round_pt(px: float, py: float, pz: float):
        cx = max(-ix, min(ix, px))
        cy = max(-iy, min(iy, py))
        cz = max(-iz, min(iz, pz))
        dx, dy, dz = px - cx, py - cy, pz - cz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln > 1e-6:
            nx, ny, nz = dx / ln, dy / ln, dz / ln
            return (cx + nx * b, cy + ny * b, cz + nz * b), (nx, ny, nz)
        return (px, py, pz), None

    verts = []
    for nrm, u_ax, v_ax in faces:
        hu = abs(u_ax[0]) * hx + abs(u_ax[1]) * hy + abs(u_ax[2]) * hz
        hv = abs(v_ax[0]) * hx + abs(v_ax[1]) * hy + abs(v_ax[2]) * hz
        hn = abs(nrm[0]) * hx + abs(nrm[1]) * hy + abs(nrm[2]) * hz
        u_coords = axis_coords(hu)
        v_coords = axis_coords(hv)
        nu, nv = len(u_coords), len(v_coords)

        grid = []
        for j in range(nv):
            sv = v_coords[j]
            v_uv = 1.0 - (sv + hv) / (2.0 * hv)
            row = []
            for i in range(nu):
                su = u_coords[i]
                u_uv = (su + hu) / (2.0 * hu)
                px = nrm[0] * hn + u_ax[0] * su + v_ax[0] * sv
                py = nrm[1] * hn + u_ax[1] * su + v_ax[1] * sv
                pz = nrm[2] * hn + u_ax[2] * su + v_ax[2] * sv
                pos, rn = round_pt(px, py, pz)
                if rn is None:
                    rn = nrm
                row.append((pos, rn, (u_uv, v_uv)))
            grid.append(row)

        for j in range(nv - 1):
            for i in range(nu - 1):
                v00, v10 = grid[j][i], grid[j][i + 1]
                v11, v01 = grid[j + 1][i + 1], grid[j + 1][i]
                for tri in ((v00, v10, v11), (v00, v11, v01)):
                    for p, n, uv in tri:
                        verts.extend((p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]))

    return np.array(verts, dtype=np.float32)


def register_r6_meshes(eng):
    """Upload smooth-filleted native Roblox R6 Torso & Limb meshes to ModernGL VRAM."""
    for name, dims in (
        ("r6_torso", (1.98, 1.98, 0.98, 0.088)),
        ("r6_limb",  (0.96, 1.98, 0.96, 0.082)),
    ):
        if name not in eng.meshes:
            arr = build_r6_block_mesh(dims[0], dims[1], dims[2], bevel=dims[3], segs=4)
            vbo = eng.ctx.buffer(arr.tobytes())
            vao_main = eng.ctx.vertex_array(eng.prog_scene, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")])
            vao_sh = eng.ctx.vertex_array(eng.prog_shadow, [(vbo, "3f 20x", "in_pos")])
            eng.meshes[name] = (vao_main, vao_sh)


# ===========================================================================
# 2. MOON ANIMATOR / ROBLOX Enum.EasingStyle CURVE SUITE
# ===========================================================================
def _clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def ease_linear(x: float) -> float:
    return _clamp01(x)


def ease_constant(x: float) -> float:
    return 0.0 if x < 1.0 else 1.0


def ease_sine_in_out(x: float) -> float:
    x = _clamp01(x)
    return 0.5 * (1.0 - math.cos(math.pi * x))


def ease_quad_in(x: float) -> float:
    x = _clamp01(x)
    return x * x


def ease_quad_out(x: float) -> float:
    x = _clamp01(x)
    return 1.0 - (1.0 - x) * (1.0 - x)


def ease_cubic_out(x: float) -> float:
    x = _clamp01(x)
    u = 1.0 - x
    return 1.0 - u * u * u


def ease_quart_out(x: float) -> float:
    x = _clamp01(x)
    u = 1.0 - x
    return 1.0 - u * u * u * u


def ease_quint_out(x: float) -> float:
    x = _clamp01(x)
    u = 1.0 - x
    return 1.0 - u * u * u * u * u


def ease_expo_out(x: float) -> float:
    x = _clamp01(x)
    return 1.0 if x >= 1.0 else 1.0 - math.pow(2.0, -10.0 * x)


def ease_back_out(x: float, s: float = 1.55) -> float:
    x = _clamp01(x)
    u = x - 1.0
    return 1.0 + (s + 1.0) * (u * u * u) + s * (u * u)


def ease_back_hard(x: float) -> float:
    return ease_back_out(x, s=2.15)


def ease_elastic_out(x: float) -> float:
    x = _clamp01(x)
    if x <= 0.0 or x >= 1.0:
        return x
    return math.pow(2.0, -9.0 * x) * math.sin((x * 10.0 - 0.75) * (2.0 * math.pi / 3.0)) + 1.0


def ease_bounce_out(x: float) -> float:
    x = _clamp01(x)
    n1, d1 = 7.5625, 2.75
    if x < 1.0 / d1:
        return n1 * x * x
    elif x < 2.0 / d1:
        x -= 1.5 / d1
        return n1 * x * x + 0.75
    elif x < 2.5 / d1:
        x -= 2.25 / d1
        return n1 * x * x + 0.9375
    else:
        x -= 2.625 / d1
        return n1 * x * x + 0.984375


# ===========================================================================
# 3. FULL 6-DOF ROBLOX R6 POSE & MOON ANIMATOR TRACK EVALUATOR
# ===========================================================================
@dataclass
class R6Pose:
    # Character-local root translation (dx=right, dz=forward along yaw) & airborne height
    dx: float = 0.0
    dz: float = 0.0
    air_y: float = 0.0
    root_rx: float = 0.0
    root_ry: float = 0.0
    root_rz: float = 0.0
    # Torso (RootJoint) + volume-preserving squash & stretch
    tp: float = 0.0
    ty: float = 0.0
    tr: float = 0.0
    squash: float = 0.0
    # Head (Neck Motor6D + 3D comic pop offset)
    hp: float = 0.0
    hy: float = 0.0
    hr: float = 0.0
    h_oy: float = 0.0
    h_oz: float = 0.0
    # Left Arm (Left Shoulder Motor6D + 3D shrug/reach offset)
    lax: float = 0.0
    lay: float = 0.0
    laz: float = -6.0
    la_oy: float = 0.0
    la_oz: float = 0.0
    # Right Arm (Right Shoulder Motor6D + 3D shrug/reach offset)
    rax: float = 0.0
    ray: float = 0.0
    raz: float = 6.0
    ra_oy: float = 0.0
    ra_oz: float = 0.0
    # Left & Right Legs (Left/Right Hip Motor6D parented to Torso, 3-axis turnout!)
    llx: float = 0.0
    lly: float = 0.0
    llz: float = -2.0
    rlx: float = 0.0
    rly: float = 0.0
    rlz: float = 2.0
    # Hand Prop Grip Motor6D + tossed prop air offset
    gx: float = 82.0
    gy: float = 0.0
    gz: float = 0.0
    prop_oy: float = 0.0


_POSE_FIELDS = tuple(R6Pose.__dataclass_fields__.keys())
_HEAD_FIELDS = ("hp", "hy", "hr", "h_oy", "h_oz")
_ARM_FIELDS = ("lax", "lay", "laz", "la_oy", "la_oz", "rax", "ray", "raz", "ra_oy", "ra_oz", "gx", "gy", "gz", "prop_oy")


def pose_copy(p: R6Pose, **overrides) -> R6Pose:
    d = {k: getattr(p, k) for k in _POSE_FIELDS}
    d.update(overrides)
    return R6Pose(**d)


def lerp_pose(a: R6Pose, b: R6Pose, u: float) -> R6Pose:
    """Linearly interpolate all R6 channels (supports u > 1.0 or u < 0.0 for Back/Elastic overshoots!)."""
    out = {}
    for k in _POSE_FIELDS:
        va = getattr(a, k)
        vb = getattr(b, k)
        out[k] = va + (vb - va) * u
    return R6Pose(**out)


def _eval_track_raw(keyframes, dt: float) -> R6Pose:
    """Evaluate raw Moon Animator keyframe track `[(t_sec, R6Pose, ease_fn), ...]` at `dt`."""
    if not keyframes:
        return R6Pose()
    if dt <= keyframes[0][0]:
        return keyframes[0][1]
    if dt >= keyframes[-1][0]:
        return keyframes[-1][1]
    for i in range(len(keyframes) - 1):
        t0, p0, _ = keyframes[i]
        t1, p1, ease_fn = keyframes[i + 1]
        if t0 <= dt <= t1:
            span = max(1e-5, t1 - t0)
            u = (dt - t0) / span
            e = ease_fn(u) if ease_fn is not None else ease_cubic_out(u)
            return lerp_pose(p0, p1, e)
    return keyframes[-1][1]


def eval_r6_clip(keyframes, dt: float, t_global: float = 0.0, seed: float = 0.0,
                 breathing: float = 1.0, overlap: bool = True) -> R6Pose:
    """
    Evaluate a Moon Animator keyframe sequence with:
      - Per-joint overlapping action (torso/root/legs lead at dt; head lags 30ms; arms/grip lag 42ms).
      - Subtle physiological breathing hold (zero continuous sine-wave flailing!).
    """
    p_base = _eval_track_raw(keyframes, dt)
    if overlap and len(keyframes) > 1 and dt > 0.005:
        p_head = _eval_track_raw(keyframes, max(0.0, dt - 0.030))
        p_arm = _eval_track_raw(keyframes, max(0.0, dt - 0.042))
        d = {k: getattr(p_base, k) for k in _POSE_FIELDS}
        for k in _HEAD_FIELDS:
            d[k] = getattr(p_head, k)
        for k in _ARM_FIELDS:
            d[k] = getattr(p_arm, k)
        p = R6Pose(**d)
    else:
        p = pose_copy(p_base)

    # Micro physiological breathing during holds (subtle 0.7 deg chest rise, zero metronome bounce!)
    if breathing > 0.0:
        br = math.sin(t_global * 2.15 + seed)
        br_sh = math.sin(t_global * 2.15 - 0.45 + seed)
        p.tp += br * 0.65 * breathing
        p.hp -= br * 0.45 * breathing
        p.la_oy += br_sh * 0.012 * breathing
        p.ra_oy += br_sh * 0.012 * breathing
    return p


def apply_r6_step_walk(p: R6Pose, u_walk: float, num_steps: int = 2, amp: float = 1.0,
                       arm_swing: float = 1.0) -> R6Pose:
    """
    Overlay authentic grounded R6 footsteps across normalized walk interval `u_walk in [0..1]`.
    Tapers smoothly to 0 at start and end so footsteps plant crisply with zero sliding.
    """
    if u_walk <= 0.0 or u_walk >= 1.0:
        return p
    env = math.sin(u_walk * math.pi)
    env = min(1.0, env * 1.45)
    phase = u_walk * num_steps * math.pi
    s = math.sin(phase)
    stride = s * amp * env
    p.llx += stride * 30.0
    p.rlx -= stride * 30.0
    p.ty += stride * 6.5
    p.tr += stride * 2.2
    if arm_swing > 0.0:
        p.lax -= stride * 22.0 * arm_swing
        p.rax += stride * 22.0 * arm_swing
    p.air_y += abs(s) * 0.11 * amp * env
    return p


def apply_r6_speech_acting(p: R6Pose, t: float, dt: float, speak_en: float, speak_acc: float,
                           seed: float = 0.0, scale: float = 1.0) -> R6Pose:
    """
    Discrete Moon Animator conversational gesture accents ONLY when `direct_dialogue=True`.
    Switches cleanly between 4 natural gesture holds every ~0.55s via ease_back_out (0.14s transition)
    instead of continuous sine-wave arm waving!
    """
    if (speak_en < 0.04 and speak_acc < 0.02) or scale <= 0.0:
        return p

    # 4 discrete natural Roblox conversational accents: (tp, hp, hr, lax, laz, rax, raz)
    gestures = (
        (2.0, -2.5,  3.5, -14.0, -10.0, -24.0,  14.0),  # Right open-palm point
        (1.0,  1.5, -3.5, -24.0, -14.0, -10.0,   8.0),  # Left conversational gesture
        (3.5, -3.5,  2.0, -18.0, -12.0, -28.0,  18.0),  # Emphasized two-hand present
        (0.5,  0.5, -2.0,  -6.0,  -4.0, -14.0,   8.0),  # Relaxed beat hold
    )
    beat_len = 0.56
    seg = int((dt + seed * 0.13) / beat_len)
    seg_t = ((dt + seed * 0.13) % beat_len)
    g_prev = gestures[(seg - 1) % len(gestures)]
    g_curr = gestures[seg % len(gestures)]
    u = ease_back_out(min(1.0, seg_t / 0.14), s=1.35)

    gate = min(1.0, max(0.0, (speak_en - 0.04) * 2.2)) * scale
    vals = [g_prev[i] + (g_curr[i] - g_prev[i]) * u for i in range(7)]

    p.tp += vals[0] * gate + speak_acc * 1.6 * scale
    p.hp += vals[1] * gate - speak_acc * 3.2 * scale
    p.hr += vals[2] * gate
    p.lax += vals[3] * gate
    p.laz += vals[4] * gate
    p.rax += vals[5] * gate - speak_acc * 6.5 * scale
    p.raz += vals[6] * gate
    return p


# ===========================================================================
# 4. VECTORIZED ANALYTICAL R6 FOOT-SOLE FLOOR-CONTACT SOLVER
# ===========================================================================
# 8 sample corners of a single R6 leg (local to leg_m: foot bottom at y=-1.99, upper hip/knee at y=-0.05)
_LEG_CORNERS = np.array([
    [-0.46,  0.46, -0.46,  0.46, -0.46,  0.46, -0.46,  0.46],
    [-1.99, -1.99, -1.99, -1.99, -0.05, -0.05, -0.05, -0.05],
    [-0.46, -0.46,  0.46,  0.46, -0.46, -0.46,  0.46,  0.46],
    [ 1.00,  1.00,  1.00,  1.00,  1.00,  1.00,  1.00,  1.00],
], dtype=np.float32)


def _solve_ground_fix(root_base: np.ndarray, torso_local: np.ndarray,
                      l_leg_local: np.ndarray, r_leg_local: np.ndarray,
                      floor_y: float, air_y: float, root_rx: float, root_rz: float) -> float:
    """
    Compute exact vertical root adjustment so lowest R6 foot/knee corner sits flush on `floor_y`
    when grounded, blending smoothly to 0 as `air_y` lifts above 0.35 studs or during mid-air tumbles.
    """
    if air_y >= 0.35 or abs(root_rx) > 35.0 or abs(root_rz) > 35.0:
        return 0.0
    ground_w = max(0.0, min(1.0, 1.0 - max(0.0, air_y) / 0.35))
    rt = root_base @ torso_local
    m_l = rt @ l_leg_local
    m_r = rt @ r_leg_local
    # Only need row 1 (world Y) of the 4x4 transform!
    min_y = float(min(np.min(m_l[1, :] @ _LEG_CORNERS), np.min(m_r[1, :] @ _LEG_CORNERS)))
    return (floor_y - min_y) * ground_w


# ===========================================================================
# 5. AUTHENTIC ROBLOX R6 MOTOR6D CHARACTER RENDERER + SECONDARY PHYSICS
# ===========================================================================
_SKINS = {
    "kiro": (0.99, 0.85, 0.72, 1.0),
    "nube": (0.99, 0.86, 0.76, 1.0),
    "beto": (0.94, 0.78, 0.63, 1.0),
    "mia": (0.99, 0.90, 0.84, 1.0),
    "dante": (0.96, 0.83, 0.70, 1.0),
    "vex": (0.96, 0.84, 0.75, 1.0),
    "rocco": (0.94, 0.78, 0.65, 1.0),
}
_DEFAULT_FACES = {
    "kiro": "kiro_smug", "nube": "nube_happy", "beto": "beto_chill",
    "mia": "mia_cool", "dante": "dante_smug", "vex": "vex_sly", "rocco": "rocco_wise",
}


def draw_r6_character(eng, char_id: str, pos, yaw: float, pose: R6Pose, t: float = 0.0,
                      face: str = None, viseme: str = None, face_pop: float = 0.0,
                      prop: str = None, prop_hand: str = "right",
                      vel_y: float = 0.0, vel_fwd: float = 0.0,
                      extra_scarf: bool = False, scale: float = 1.0,
                      face_state=None) -> dict:
    """
    Render a Roblox R6 character using true Motor6D hierarchy, smooth-filleted native R6 parts,
    analytical grounded foot-sole clamp, and velocity-driven cape/fedora physics.
    Returns exact world sockets: {'root', 'head', 'r_hand', 'l_hand', 'prop'}.
    """
    register_r6_meshes(eng)

    # Rotate character-local step offsets (dx=right, dz=forward) into world XZ via `yaw`
    ry_rad = math.radians(yaw)
    sy, cy = math.sin(ry_rad), math.cos(ry_rad)
    wx = pos[0] + (pose.dx * cy + pose.dz * sy) * scale
    wz = pos[2] + (-pose.dx * sy + pose.dz * cy) * scale

    sq = max(-0.15, min(0.18, pose.squash))
    sq_y = 1.0 + sq
    sq_xz = 1.0 / math.sqrt(sq_y)

    # Build local Motor6D matrices once so ground-clamp & final render share exact transforms
    torso_local = mat_trs((0.0, 2.0, 0.0), (pose.tp, pose.ty, pose.tr), (sq_xz, sq_y, sq_xz))
    l_leg_local = mat_trs((-0.50, 0.0, 0.0), (pose.llx, pose.lly, pose.llz))
    r_leg_local = mat_trs((0.50, 0.0, 0.0), (pose.rlx, pose.rly, pose.rlz))

    root_rot = (pose.root_rx, yaw + pose.root_ry, pose.root_rz)
    root_base = mat_trs((wx, pos[1], wz), root_rot, (scale, scale, scale))
    ground_fix = _solve_ground_fix(root_base, torso_local, l_leg_local, r_leg_local,
                                   pos[1], pose.air_y, pose.root_rx, pose.root_rz)

    root = mat_trs((wx, pos[1] + ground_fix + pose.air_y * scale, wz), root_rot, (scale, scale, scale))
    torso_pivot = root @ torso_local

    # Character textures, skin tone & lip-sync / blink face resolution
    head_c = _SKINS.get(char_id, (0.98, 0.85, 0.73, 1.0))
    torso_tex = eng.cloth[f"{char_id}_torso"]
    arm_tex = eng.cloth[f"{char_id}_arm"]
    leg_tex = eng.cloth[f"{char_id}_leg"]

    base_face_key = face or _DEFAULT_FACES[char_id]
    face_key = base_face_key if base_face_key in eng.faces else _DEFAULT_FACES[char_id]
    if viseme is not None:
        cand = f"{base_face_key}__m_{viseme}"
        if cand in eng.faces:
            face_key = cand
    if viseme in (None, "closed"):
        phase_off = sum(ord(c) for c in char_id) * 0.17
        if ((t + phase_off) % 3.2) < 0.085 and f"{base_face_key}__blink" in eng.faces:
            face_key = f"{base_face_key}__blink"

    # 1. NATIVE SMOOTH-FILLETED R6 TORSO (1.98 x 1.98 x 0.98)
    eng.queue("r6_torso", torso_pivot @ mat_trs((0.0, 1.0, 0.0)),
              color=(1, 1, 1, 1), tex=torso_tex, spec_str=0.22, spec_pow=38.0)

    # Dynamic cape physics driven by vertical & forward velocity!
    cape_dyn = max(4.0, min(58.0, 11.0 - vel_y * 7.5 + abs(vel_fwd) * 5.5 + math.sin(t * 3.6) * 3.0))

    # Character-specific torso accessories
    if char_id == "kiro":
        sc_m = torso_pivot @ mat_trs((0.0, 1.96, 0.02))
        eng.queue("red_scarf", sc_m, color=(0.78, 0.11, 0.15, 1.0), spec_str=0.18)
        eng.queue("quad", sc_m @ mat_trs((0.39, -0.96, 0.665), (0, 0, 0), (0.34, 0.34, 1.0)),
                  color=(1, 1, 1, 1), tex=eng.tex["r_badge"], cast_shadow=False, alpha=True)

    elif char_id == "beto":
        bp = torso_pivot @ mat_trs((0.0, 1.08, -0.74))
        eng.queue("box", bp @ mat_trs((0, 0, 0), (0, 0, 0), (1.38, 1.42, 0.56)), color=(0.24, 0.36, 0.22, 1.0), spec_str=0.18)
        eng.queue("box", bp @ mat_trs((0, 0.44, -0.05), (6, 0, 0), (1.42, 0.48, 0.62)), color=(0.94, 0.48, 0.12, 1.0), spec_str=0.26)
        eng.queue("box", bp @ mat_trs((0, -0.22, -0.28), (0, 0, 0), (0.94, 0.54, 0.16)), color=(0.34, 0.48, 0.30, 1.0))

    elif char_id == "mia":
        cm = torso_pivot @ mat_trs((0.0, 1.88, -0.52), (cape_dyn, 0, 0))
        eng.queue("box", cm @ mat_trs((0, -1.35, -0.06), (0, 0, 0), (2.14, 2.70, 0.10)), color=(0.10, 0.18, 0.42, 1.0), spec_str=0.22)
        eng.queue("box", cm @ mat_trs((0, -2.62, -0.04), (0, 0, 0), (2.16, 0.16, 0.13)), color=(0.44, 0.90, 1.0, 1.0), emissive=0.55)
        for sx in (-1.04, 1.04):
            eng.queue("box", torso_pivot @ mat_trs((sx, 1.96, 0.0), (0, 0, -sx * 10.0), (0.60, 0.22, 1.08)),
                      color=(0.86, 0.93, 0.99, 1.0), spec_str=0.72)
        if extra_scarf:
            eng.queue("red_scarf", torso_pivot @ mat_trs((0, 1.96, 0.02)), color=(0.80, 0.12, 0.16, 1.0), spec_str=0.20)

    elif char_id == "dante":
        cm = torso_pivot @ mat_trs((0.0, 1.92, -0.54), (cape_dyn + 2.0, 0, 0))
        eng.queue("box", cm @ mat_trs((0, -1.42, -0.06), (0, 0, 0), (2.26, 2.86, 0.11)), color=(0.76, 0.12, 0.16, 1.0), spec_str=0.20)
        eng.queue("box", cm @ mat_trs((0, -2.78, -0.04), (0, 0, 0), (2.28, 0.22, 0.14)), color=(1.0, 0.80, 0.22, 1.0), emissive=0.45)
        for sx in (-1.16, 1.16):
            eng.queue("box", torso_pivot @ mat_trs((sx, 1.98, 0.0), (0, 0, -sx * 16.0), (0.82, 0.34, 1.24)),
                      color=(0.98, 0.78, 0.20, 1.0), spec_str=0.86, spec_pow=58.0)
            eng.queue("sphere", torso_pivot @ mat_trs((sx * 1.18, 2.04, 0.44), (0, 0, 0), (0.18, 0.22, 0.14)),
                      color=(1.0, 0.28, 0.22, 1.0), emissive=1.15)

    elif char_id == "vex":
        eng.queue("scarf", torso_pivot @ mat_trs((0, 1.98, 0.02)), color=(0.48, 0.18, 0.78, 1.0), spec_str=0.26)
        cm = torso_pivot @ mat_trs((0, 1.84, -0.50), (cape_dyn + 3.0, 0, 0))
        eng.queue("box", cm @ mat_trs((0, -1.20, -0.05), (0, 0, 0), (1.96, 2.38, 0.08)), color=(0.14, 0.10, 0.22, 1.0))

    elif char_id == "rocco":
        cm = torso_pivot @ mat_trs((0, 1.90, -0.52), (max(6.0, cape_dyn * 0.7), 0, 0))
        eng.queue("box", cm @ mat_trs((0, -1.35, -0.06), (0, 0, 0), (2.22, 2.72, 0.10)), color=(0.46, 0.08, 0.14, 1.0))
        eng.queue("box", cm @ mat_trs((0, -2.62, -0.04), (0, 0, 0), (2.24, 0.20, 0.14)), color=(0.98, 0.80, 0.24, 1.0), spec_str=0.72)

    # 2. LEFT & RIGHT HIP MOTOR6D (PARENTED TO TORSO -> ZERO WAIST SHEARING!)
    for leg_local in (l_leg_local, r_leg_local):
        leg_m = torso_pivot @ leg_local
        eng.queue("r6_limb", leg_m @ mat_trs((0.0, -1.0, 0.0)),
                  color=(1, 1, 1, 1), tex=leg_tex, spec_str=0.20, spec_pow=36.0)

    # 3. LEFT & RIGHT SHOULDER MOTOR6D (EXACT ROBLOX STUDIO R6 PIVOT (±1.48, 1.50, 0)!)
    hand_worlds = {}
    prop_world = None
    arm_specs = (
        (-1, "left", pose.lax, pose.lay, pose.laz, pose.la_oy, pose.la_oz),
        (1, "right", pose.rax, pose.ray, pose.raz, pose.ra_oy, pose.ra_oz),
    )
    for side, hname, ax, ay, az, a_oy, a_oz in arm_specs:
        arm_m = torso_pivot @ mat_trs((side * 1.48, 1.50 + a_oy, a_oz), (ax, ay, az))
        eng.queue("r6_limb", arm_m @ mat_trs((0.0, -0.50, 0.0)),
                  color=(1, 1, 1, 1), tex=arm_tex, spec_str=0.22, spec_pow=38.0)

        hand_m = arm_m @ mat_trs((0.0, -1.40, 0.24), (pose.gx, pose.gy, pose.gz))
        hand_worlds[hname] = tuple(float(v) for v in hand_m[:3, 3])

        if prop and hname == prop_hand:
            if prop == "solar_sword":
                eng.queue("cyl", hand_m @ mat_trs((0, 0.0, 0), (0, 0, 0), (0.22, 1.0, 0.22)), color=(0.24, 0.14, 0.10, 1.0))
                eng.queue("sphere", hand_m @ mat_trs((0, -0.52, 0), (0, 0, 0), (0.30, 0.30, 0.30)), color=(1.0, 0.82, 0.22, 1.0), emissive=0.75)
                eng.queue("box", hand_m @ mat_trs((0, 0.48, 0), (0, 0, 0), (1.16, 0.22, 0.28)), color=(1.0, 0.82, 0.22, 1.0), emissive=0.45, spec_str=0.90)
                eng.queue("sphere", hand_m @ mat_trs((0, 0.48, 0.16), (0, 0, 0), (0.24, 0.28, 0.16)),
                          color=(1.0, 0.22, 0.22, 1.0), emissive=1.85)
                eng.queue("blade", hand_m @ mat_trs((0, 0.56, 0), (0, 0, 0), (0.52, 3.65, 0.20)),
                          color=(1.0, 0.78, 0.22, 1.0), emissive=1.45, spec_str=0.95, spec_pow=64.0)
                prop_world = hand_worlds[hname]
            elif prop == "solar_hilt_only":
                eng.queue("cyl", hand_m @ mat_trs((0, 0.0, 0), (0, 0, 0), (0.22, 1.0, 0.22)), color=(0.24, 0.14, 0.10, 1.0))
                eng.queue("box", hand_m @ mat_trs((0, 0.48, 0), (0, 0, 0), (1.16, 0.22, 0.28)), color=(0.94, 0.74, 0.20, 1.0), spec_str=0.80)
                eng.queue("sphere", hand_m @ mat_trs((0, 0.62, 0.06), (0, 0, 0), (0.44, 0.44, 0.44)),
                          color=(0.38, 0.98, 0.46, 0.92), emissive=1.35, alpha=True)
                prop_world = hand_worlds[hname]
            elif prop == "gomita_150g":
                # Support parabolic world-space upward toss (`prop_oy`) + jelly stretch!
                palm_m = arm_m @ mat_trs((0.0, -1.46, 0.34))
                px_w, py_w, pz_w = float(palm_m[0, 3]), float(palm_m[1, 3]) + pose.prop_oy * scale, float(palm_m[2, 3])
                toss_sq = 1.0 + math.sin(t * 10.0) * 0.07 + min(0.22, pose.prop_oy * 0.18)
                g_mat = mat_trs((px_w, py_w, pz_w), (0, 0, 0), (0.52 / math.sqrt(toss_sq), 0.52 * toss_sq, 0.52 / math.sqrt(toss_sq)))
                eng.queue("sphere", g_mat, color=(0.36, 0.98, 0.48, 0.88), emissive=1.25, spec_str=0.95, alpha=True)
                prop_world = (px_w, py_w, pz_w)
            elif prop == "smoke_bomb":
                bm = arm_m @ mat_trs((0.0, -1.44, 0.32), (0, 0, 0), (0.42, 0.42, 0.42))
                eng.queue("sphere", bm, color=(0.62, 0.22, 0.96, 1.0), emissive=1.25)
                prop_world = tuple(float(v) for v in bm[:3, 3])
            elif prop == "shadow_dagger":
                eng.queue("blade", hand_m @ mat_trs((0, 0.36, 0), (0, 0, 0), (0.30, 1.95, 0.12)),
                          color=(0.68, 0.28, 1.0, 1.0), emissive=1.35)
                prop_world = hand_worlds[hname]
            elif prop == "crystal_crown":
                cm = arm_m @ mat_trs((0.0, -1.44, 0.40), (68, 0, 0), (1.8, 1.8, 1.8))
                eng.queue("torus", cm, color=(0.54, 0.96, 1.0, 1.0), emissive=1.55)
                prop_world = tuple(float(v) for v in cm[:3, 3])
            elif prop == "mic_staff":
                eng.queue("cyl", hand_m @ mat_trs((0, 0.45, 0), (0, 0, 0), (0.14, 1.45, 0.14)), color=(0.96, 0.78, 0.24, 1.0), spec_str=0.80)
                eng.queue("sphere", hand_m @ mat_trs((0, 1.24, 0), (0, 0, 0), (0.38, 0.38, 0.38)), color=(0.24, 0.26, 0.34, 1.0), emissive=0.25)
                prop_world = hand_worlds[hname]

    # 4. NECK MOTOR6D + R6 HEAD + GPU MULTI-LAYER PARAMETRIC FACE RIG (OR LEGACY FALLBACK)
    if face_state is not None and hasattr(eng, "face_rig_queue"):
        st_tint = face_state.skin_tint
        head_c_mod = (
            min(1.0, head_c[0] * st_tint[0]),
            min(1.0, head_c[1] * st_tint[1]),
            min(1.0, head_c[2] * st_tint[2]),
            1.0,
        )
        eng.queue("cyl", torso_pivot @ mat_trs((0.0, 2.02, 0.0), (0, 0, 0), (0.48, 0.24, 0.48)), color=head_c_mod)
        head_m = torso_pivot @ mat_trs((0.0, 2.59 + pose.h_oy, pose.h_oz), (pose.hp, pose.hy, pose.hr))
        eng.queue("r6_head", head_m, color=head_c_mod, spec_str=0.34, spec_pow=46.0)
        # Cute low-set @Baamcito Roblox chibi face placement (clears hats & bangs cleanly!)
        eng.face_rig_queue.append((head_m @ mat_trs((0.0, -0.045, 0.0), (0.0, 0.0, 0.0), (1.02, 0.95, 1.0)), face_state))
    else:
        eng.queue("cyl", torso_pivot @ mat_trs((0.0, 2.02, 0.0), (0, 0, 0), (0.48, 0.24, 0.48)), color=head_c)
        f_sx, f_sy, f_ox, f_oy = 1.0, 1.0, 0.0, -0.01
        if face_pop > 0.001:
            b = math.sin(face_pop * math.pi) * 0.14
            f_sx = 1.0 + b
            f_sy = 1.0 - b * 0.65
        if any(k in base_face_key for k in ("shock", "panic", "dizzy")):
            f_ox += math.sin(t * 56.0) * 0.014
            f_oy += math.cos(t * 44.0) * 0.009

        head_m = torso_pivot @ mat_trs((0.0, 2.59 + pose.h_oy, pose.h_oz), (pose.hp, pose.hy, pose.hr))
        eng.queue("r6_head", head_m, color=head_c, spec_str=0.34, spec_pow=46.0)
        eng.queue("face_wrap", head_m @ mat_trs((f_ox, f_oy, 0.0), (0, 0, 0), (f_sx, f_sy, 1.0)),
                  color=(1, 1, 1, 1), tex=eng.faces[face_key], unlit=False, emissive=0.06,
                  spec_str=0.04, cast_shadow=False, alpha=True)

    # 5. BESPOKE 3D HAIR & HEADGEAR WITH VELOCITY-DRIVEN FEDORA INERTIA & CLEAR EYE-LINE!
    if char_id == "kiro":
        fed_pop = 1.0 + (math.sin(face_pop * math.pi) * 0.05 if face_pop > 0.001 else 0.0)
        fed_lift = max(0.0, min(0.16, -vel_y * 0.025)) + max(0.0, pose.h_oy * 0.65)
        # Raised & tilted slightly back (-9.5 deg) so Kiro's eyes & brows stay 100% visible even when nodding down!
        fed_pitch = -9.5 - max(-5.0, min(7.0, vel_y * 1.6))
        fed_m = head_m @ mat_trs((0.0, 0.365 + (fed_pop - 1.0) * 0.35 + fed_lift, -0.02),
                                 (fed_pitch, 0.0, -4.0), (1.03 * fed_pop, 1.0, 1.03 * fed_pop))
        eng.queue("fedora", fed_m, color=(0.14, 0.15, 0.19, 1.0), spec_str=0.34, spec_pow=40.0, double_sided=True)
        eng.queue("fedora_band", fed_m, color=(0.82, 0.13, 0.17, 1.0), spec_str=0.30, spec_pow=36.0)

    elif char_id == "nube":
        eng.queue("hair_girl", head_m, color=(0.16, 0.78, 0.80, 1.0), tex=eng.tex["hair"], spec_str=0.42, spec_pow=50.0)
        eng.queue("sphere", head_m @ mat_trs((0, 0.56, -0.02), (0, 0, 0), (1.42, 0.86, 1.42)),
                  color=(0.94, 0.36, 0.42, 1.0), spec_str=0.22)
        eng.queue("torus", head_m @ mat_trs((0, 0.38, 0.0), (90, 0, 0), (3.12, 3.12, 2.2)),
                  color=(0.98, 0.96, 0.90, 1.0), spec_str=0.22)
        eng.queue("sphere", head_m @ mat_trs((0.28, 0.56, 0.64), (0, 0, 0), (0.24, 0.24, 0.12)),
                  color=(1.0, 0.88, 0.24, 1.0), emissive=0.95)

    elif char_id == "beto":
        eng.queue("hair_bacon", head_m @ mat_trs((0, 0.04, -0.05), (0, 0, 0), (1.03, 0.96, 1.03)),
                  color=(0.34, 0.20, 0.12, 1.0), tex=eng.tex["hair"], spec_str=0.30)
        eng.queue("sphere", head_m @ mat_trs((0, 0.56, -0.04), (0, 0, 0), (1.44, 0.86, 1.44)),
                  color=(0.28, 0.44, 0.24, 1.0), spec_str=0.20)
        eng.queue("torus", head_m @ mat_trs((0, 0.39, -0.02), (90, 0, 0), (3.16, 3.16, 2.3)),
                  color=(0.96, 0.50, 0.14, 1.0), spec_str=0.26)

    elif char_id == "mia":
        hc = (0.18, 0.24, 0.52, 1.0)
        eng.queue("hair_sora", head_m, color=hc, tex=eng.tex["hair"], spec_str=0.45, spec_pow=54.0)
        tiara_m = head_m @ mat_trs((0, 0.62, 0.38), (-14, 0, 0))
        eng.queue("cone", tiara_m @ mat_trs((0, 0.16, 0), (0, 0, 0), (0.18, 0.44, 0.12)),
                  color=(0.46, 0.92, 1.0, 1.0), emissive=1.15)
        for sx in (-1, 1):
            eng.queue("cone", tiara_m @ mat_trs((sx * 0.24, 0.08, -0.06), (0, 0, -sx * 24), (0.14, 0.32, 0.10)),
                      color=(0.76, 0.96, 1.0, 1.0), emissive=0.85)
        pony_m = head_m @ mat_trs((0, 0.42, -0.66), (math.cos(t * 3.1) * 4.0 - vel_y * 2.5, math.sin(t * 4.2) * 8.0, 0))
        eng.queue("torus", pony_m @ mat_trs((0, 0, 0.04), (15, 0, 0), (0.98, 0.98, 0.98)),
                  color=(0.36, 0.88, 1.0, 1.0), emissive=0.75)
        eng.queue("hair_sora_pony", pony_m, color=hc, tex=eng.tex["hair"], spec_str=0.45)

    elif char_id == "dante":
        eng.queue("hair_spiky", head_m, color=(0.98, 0.78, 0.22, 1.0), tex=eng.tex["hair"], spec_str=0.52, spec_pow=52.0)
        cr_m = head_m @ mat_trs((0, 0.60, 0.04), (-6, 0, 0))
        eng.queue("torus", cr_m @ mat_trs((0, 0, 0), (90, 0, 0), (2.90, 2.90, 1.8)),
                  color=(1.0, 0.82, 0.20, 1.0), spec_str=0.90, emissive=0.35)
        for k in range(5):
            a = math.radians(-68 + k * 34)
            eng.queue("cone", cr_m @ mat_trs((math.sin(a) * 0.56, 0.22, math.cos(a) * 0.56), (0, 0, 0), (0.16, 0.46, 0.14)),
                      color=(1.0, 0.86, 0.26, 1.0), emissive=0.55)

    elif char_id == "vex":
        eng.queue("hair_spiky", head_m, color=(0.24, 0.12, 0.42, 1.0), tex=eng.tex["hair"], spec_str=0.45)
        eng.queue("sphere", head_m @ mat_trs((0, 0.36, -0.20), (0, 0, 0), (1.46, 1.15, 1.24)),
                  color=(0.14, 0.10, 0.22, 1.0), spec_str=0.22)

    elif char_id == "rocco":
        eng.queue("hair_bacon", head_m @ mat_trs((0, 0.06, -0.08), (0, 0, 0), (1.04, 0.94, 1.04)),
                  color=(0.86, 0.88, 0.92, 1.0), tex=eng.tex["hair"], spec_str=0.32)
        for sx in (-1, 1):
            eng.queue("sphere", head_m @ mat_trs((sx * 0.15, -0.15, 0.66), (0, 0, -sx * 16), (0.30, 0.14, 0.14)),
                      color=(0.94, 0.95, 0.98, 1.0), spec_str=0.22)

    return {
        "root": tuple(float(v) for v in root[:3, 3]),
        "head": tuple(float(v) for v in head_m[:3, 3]),
        "r_hand": hand_worlds["right"],
        "l_hand": hand_worlds["left"],
        "prop": prop_world or hand_worlds[prop_hand],
    }


# ===========================================================================
# 6. VARIED R6 STADIUM SPECTATOR ANIMATIONS (5 DISTINCT BEHAVIOURS!)
# ===========================================================================
def draw_crowd_member_v3(eng, idx: int, c: dict, t: float, hype: float = 1.0):
    """
    Lightweight R6 stadium spectator using native smooth-filleted R6 meshes + true shoulder pivots
    and 5 distinct crowd behaviours (eliminates uniform synchronized arm-flapping!).
    """
    register_r6_meshes(eng)
    x, y, z = c["pos"]
    ph = c["phase"]
    beh = idx % 5

    air_y = 0.0
    tp, ty, tr = 0.0, 0.0, 0.0
    hp, hy, hr = 0.0, 0.0, 0.0
    lax, laz = -10.0, -8.0
    rax, raz = -10.0, 8.0
    llx, rlx = 0.0, 0.0

    if beh == 0:
        # Rhythmic clapping in front of chest (snappy expo beat!)
        cy = ((t * (2.2 + 0.6 * hype) + ph) % 1.0)
        clap = ease_expo_out(min(1.0, cy / 0.25)) if cy < 0.5 else (1.0 - ease_quad_out((cy - 0.5) / 0.5))
        tp = 4.0
        lax, rax = -76.0, -76.0
        laz = 28.0 - clap * 18.0
        raz = -28.0 + clap * 18.0
        hp = -3.0 * clap
    elif beh == 1:
        # Single-arm fist pump on beat (left hand relaxed on hip)
        cy = ((t * (1.8 + 0.5 * hype) + ph) % 1.0)
        pump = ease_back_out(min(1.0, cy / 0.28), s=1.3) if cy < 0.55 else (1.0 - ease_quad_out((cy - 0.55) / 0.45))
        air_y = max(0.0, pump) * 0.14 * hype
        tp = -4.0 * pump
        lax, laz = 14.0, -14.0
        rax, raz = -70.0 - pump * 86.0, 18.0 + pump * 10.0
    elif beh == 2:
        # Staggered excited jump cheer with real rest pause between hops
        cy = ((t * (0.72 + 0.22 * hype) + ph * 0.37) % 1.0)
        if cy < 0.14:
            tp = 12.0 * (cy / 0.14)
            lax, rax = -28.0, -28.0
        elif cy < 0.48:
            u = (cy - 0.14) / 0.34
            arc = math.sin(u * math.pi)
            air_y = arc * 0.52 * hype
            tp = -8.0 * arc
            lax, laz = -148.0 * arc - 20.0, -28.0 * arc - 6.0
            rax, raz = -148.0 * arc - 20.0, 28.0 * arc + 6.0
            llx, rlx = -18.0 * arc, 14.0 * arc
        else:
            lax, laz, rax, raz = -18.0, -10.0, -18.0, 10.0
    elif beh == 3:
        # Leaning forward intently watching the arena duel
        tp = 14.0 + math.sin(t * 1.9 + ph) * 2.0
        hy = math.sin(t * 1.1 + ph) * 14.0
        hp = -10.0
        lax, laz = -52.0, -12.0
        rax, raz = -46.0, 12.0
    else:
        # Turning to neighbor reacting with one hand!
        side_dir = 1.0 if (idx % 2 == 0) else -1.0
        cy = ((t * 1.2 + ph) % 1.0)
        act = ease_back_out(min(1.0, cy / 0.25), s=1.2) if cy < 0.6 else (1.0 - ease_quad_out((cy - 0.6) / 0.4))
        ty = side_dir * 22.0
        hy = side_dir * (12.0 + act * 6.0)
        rax, raz = -24.0 - act * 54.0, 18.0 + act * 14.0
        lax, laz = -12.0, -10.0

    root = mat_trs((x, y + air_y, z), (0.0, c["yaw"], 0.0), (0.94, 0.94, 0.94))
    torso_p = root @ mat_trs((0.0, 2.0, 0.0), (tp, ty, tr))
    si = c["shirt_idx"] % 8
    head_c = (*c["skin"], 1.0)

    eng.queue("r6_torso", torso_p @ mat_trs((0.0, 1.0, 0.0)),
              color=(1, 1, 1, 1), tex=eng.cloth[f"crowd_torso_{si}"], spec_str=0.18)
    for sx, lx in ((-1, llx), (1, rlx)):
        leg_m = torso_p @ mat_trs((sx * 0.50, 0.0, 0.0), (lx, 0.0, 0.0))
        eng.queue("r6_limb", leg_m @ mat_trs((0.0, -1.0, 0.0)),
                  color=(1, 1, 1, 1), tex=eng.cloth["crowd_leg"], spec_str=0.16)
    for sx, ax, az in ((-1, lax, laz), (1, rax, raz)):
        arm_m = torso_p @ mat_trs((sx * 1.48, 1.50, 0.0), (ax, 0.0, az))
        eng.queue("r6_limb", arm_m @ mat_trs((0.0, -0.50, 0.0)),
                  color=(1, 1, 1, 1), tex=eng.cloth[f"crowd_arm_{si}"], spec_str=0.18)

    head_m = torso_p @ mat_trs((0.0, 2.58, 0.0), (hp, hy, hr))
    eng.queue("r6_head", head_m, color=head_c, spec_str=0.30)
    fk = c["face"] if c["face"] in eng.faces else "crowd_ugc_0"
    if hasattr(eng, "face_rig_queue"):
        from roblox_face_engine import FaceRigState, natural_blink_curve
        bl = natural_blink_curve(t, period=3.1 + (idx % 5) * 0.35, phase=ph)
        lift = 0.018 * min(1.0, hype - 0.8) if hype > 0.9 else 0.0
        c_st = FaceRigState(
            expr=fk,
            blink_l=bl,
            blink_r=bl,
            brow_l=(0.0, lift, 1.0, -3.0 if lift > 0 else 0.0),
            brow_r=(0.0, lift, 1.0,  3.0 if lift > 0 else 0.0),
            mouth_sy=1.0 + max(0.0, math.sin(t * 6.0 + ph)) * 0.14 * hype,
        )
        eng.face_rig_queue.append((head_m @ mat_trs((0.0, -0.01, 0.0)), c_st))
    else:
        eng.queue("face_wrap", head_m, color=(1, 1, 1, 1), tex=eng.faces[fk], emissive=0.05, cast_shadow=False, alpha=True)
    eng.queue(c["hair_style"], head_m, color=(*c["hair"], 1.0), tex=eng.tex["hair"], spec_str=0.30)
    if c["hat"] is not None:
        hm, hc = c["hat"]
        if hm == "rblx_cap":
            eng.queue("rblx_cap", head_m @ mat_trs((0, 0.12, 0)), color=(*hc, 1.0), spec_str=0.25)
        elif hm == "fedora":
            eng.queue("fedora", head_m @ mat_trs((0, 0.34, 0), (-5, 0, 4)), color=(*hc, 1.0), double_sided=True)


# ===========================================================================
# 7. BESPOKE MOON ANIMATOR CHOREOGRAPHY FOR ALL 12 DEMO BLOCKS (B001..B012)
# ===========================================================================
# Reusable signature base poses (authentic @Baamcito / Moon Animator R6 silhouettes)
P_BAAM_SWAGGER = R6Pose(
    tp=4.0, ty=18.0, tr=-6.0,
    hp=-3.0, hy=-15.0, hr=9.0,
    lax=18.0, lay=10.0, laz=-16.0,
    rax=-48.0, ray=-18.0, raz=16.0,
    llx=-10.0, lly=-10.0, llz=-5.0,
    rlx=12.0, rly=12.0, rlz=6.0,
)

P_SHOCK_RECOIL = R6Pose(
    dz=-0.52, tp=-12.0, ty=-6.0, tr=4.0,
    hp=-8.0, hy=6.0, hr=-5.0,
    lax=-84.0, lay=-12.0, laz=-34.0, la_oy=0.08,
    rax=-88.0, ray=12.0, raz=34.0, ra_oy=0.08,
    llx=-18.0, lly=-12.0, llz=-10.0,
    rlx=22.0, rly=12.0, rlz=10.0,
)

P_SIDEEYE_SUS = R6Pose(
    tp=3.0, ty=-14.0, tr=-8.0,
    hp=2.0, hy=16.0, hr=7.0,
    lax=-62.0, lay=34.0, laz=24.0,
    rax=-74.0, ray=-38.0, raz=-18.0,
    llx=-6.0, lly=-12.0, llz=-5.0,
    rlx=10.0, rly=10.0, rlz=6.0,
)

P_CURIOUS_LEAN = R6Pose(
    dz=0.22, tp=15.0, ty=8.0, tr=-3.0,
    hp=-9.0, hy=-6.0, hr=5.0,
    lax=-46.0, lay=12.0, laz=-16.0,
    rax=-58.0, ray=-14.0, raz=18.0,
    llx=-16.0, lly=-8.0, llz=-6.0,
    rlx=16.0, rly=10.0, rlz=6.0,
)

P_WIDE_COMBAT = R6Pose(
    tp=18.0, ty=26.0, tr=-4.0, squash=-0.04,
    hp=-14.0, hy=-22.0, hr=4.0,
    lax=-78.0, lay=16.0, laz=-18.0, la_oz=0.14,  # Left hand holding Gomita forward
    rax=-42.0, ray=-24.0, raz=28.0,              # Right hand coiled ready to snap!
    llx=-26.0, lly=-14.0, llz=-15.0,
    rlx=24.0, rly=16.0, rlz=15.0,
)

P_HERO_VICTORY = R6Pose(
    tp=-6.0, ty=16.0, tr=-5.0,
    hp=-6.0, hy=-14.0, hr=7.0,
    lax=18.0, lay=12.0, laz=-18.0,
    rax=-152.0, ray=-10.0, raz=26.0, ra_oy=0.06,
    llx=-12.0, lly=-12.0, llz=-8.0,
    rlx=14.0, rly=14.0, rlz=8.0,
)


def _eval_block_clip_core(bid: str, char_id: str, dt: float, dur: float, t: float,
                          direct: bool, is_speaker: bool) -> R6Pose:
    """Author-grade Moon Animator keyframe choreography for every character in B001..B012."""
    p = max(0.0, min(1.0, dt / max(0.25, dur)))
    t_mid = dur * 0.48
    seed = sum(ord(c) for c in char_id) * 0.37

    # -----------------------------------------------------------------------
    # B001: COLISEO HOOK (Kiro smug swagger -> 2-step recoil + comic head pop;
    #       Dante hovering charging Espada Solar; Beto/Nube bracing)
    # -----------------------------------------------------------------------
    if bid == "B001":
        if char_id == "kiro":
            kfs = [
                (0.00, pose_copy(P_BAAM_SWAGGER, dz=-0.18, squash=-0.05), ease_linear),
                (0.26, P_BAAM_SWAGGER, ease_back_out),
                (t_mid - 0.14, P_BAAM_SWAGGER, ease_sine_in_out),
                # Anticipation crouch right before jaw-drop!
                (t_mid, pose_copy(P_BAAM_SWAGGER, tp=14.0, squash=-0.10, lax=-26.0, rax=-26.0), ease_quad_in),
                # Comic 3-frame head pop + fast recoil!
                (t_mid + 0.16, pose_copy(P_SHOCK_RECOIL, dz=-0.45, h_oy=0.14, squash=0.08, lax=-102.0, rax=-106.0), ease_expo_out),
                (t_mid + 0.56, P_SHOCK_RECOIL, ease_back_out),
                (dur, pose_copy(P_SHOCK_RECOIL, tp=-8.0, lax=-78.0, rax=-82.0), ease_sine_in_out),
            ]
            pose = eval_r6_clip(kfs, dt, t, seed)
            if t_mid <= dt <= t_mid + 0.56:
                pose = apply_r6_step_walk(pose, (dt - t_mid) / 0.56, num_steps=2, amp=0.95, arm_swing=0.25)
            return pose

        elif char_id == "dante":
            hover = math.sin(t * 2.8) * 0.16
            kfs = [
                (0.00, R6Pose(air_y=1.18, tp=-8.0, ty=-18.0, hp=8.0, hy=16.0,
                              lax=-34.0, laz=-26.0, rax=-62.0, ray=-14.0, raz=28.0,
                              llx=16.0, llz=-8.0, rlx=26.0, rlz=8.0, gx=68.0, gz=-14.0), ease_linear),
                (0.45, R6Pose(air_y=1.35, tp=-10.0, ty=-24.0, hp=10.0, hy=20.0,
                              lax=-52.0, laz=-34.0, rax=-146.0, ray=-10.0, raz=24.0,
                              llx=18.0, llz=-10.0, rlx=30.0, rlz=10.0, gx=48.0, gz=-22.0), ease_back_out),
                (dur, R6Pose(air_y=1.42, tp=-12.0, ty=-20.0, hp=11.0, hy=18.0,
                             lax=-48.0, laz=-32.0, rax=-154.0, ray=-8.0, raz=20.0,
                             llx=20.0, llz=-10.0, rlx=32.0, rlz=10.0, gx=42.0, gz=-18.0), ease_sine_in_out),
            ]
            pose = eval_r6_clip(kfs, dt, t, seed, breathing=0.5)
            pose.air_y += hover
            return pose

        else:  # Beto & Nube bracing behind Kiro
            s = -1.0 if char_id == "beto" else 1.0
            kfs = [
                (0.00, R6Pose(tp=12.0, ty=s * 10.0, hp=-6.0, lax=-66.0, laz=-22.0, rax=-62.0, raz=22.0,
                              llx=-18.0, llz=-8.0, rlx=18.0, rlz=8.0), ease_linear),
                (0.35, R6Pose(dz=-0.25, tp=-8.0, ty=s * 14.0, hp=-8.0, hy=-s * 10.0,
                              lax=-92.0, laz=-28.0, rax=-86.0, raz=28.0,
                              llx=-22.0, llz=-10.0, rlx=20.0, rlz=10.0), ease_back_out),
                (dur, R6Pose(dz=-0.25, tp=-4.0, ty=s * 10.0, hp=-6.0, hy=-s * 8.0,
                             lax=-76.0, laz=-24.0, rax=-72.0, raz=24.0,
                             llx=-18.0, llz=-8.0, rlx=18.0, rlz=8.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B002: DANTE BOAST + 3-STAGE MOON ANIMATOR DIAGONAL SOLAR SLASH!
    # -----------------------------------------------------------------------
    elif bid == "B002":
        if char_id == "dante":
            kfs = [
                # Wind-up coil twisting right with sword pulled high
                (0.00, R6Pose(dz=-0.20, tp=10.0, ty=38.0, tr=-6.0, squash=-0.08,
                              hp=-6.0, hy=-34.0, lax=-56.0, laz=-24.0,
                              rax=-142.0, ray=-18.0, raz=34.0,
                              llx=-22.0, llz=-10.0, rlx=20.0, rlz=10.0, gx=42.0, gy=-18.0), ease_linear),
                (0.38, R6Pose(dz=-0.25, tp=14.0, ty=44.0, tr=-8.0, squash=-0.10,
                              hp=-8.0, hy=-38.0, lax=-62.0, laz=-28.0,
                              rax=-152.0, ray=-24.0, raz=38.0,
                              llx=-26.0, llz=-12.0, rlx=24.0, rlz=12.0, gx=36.0, gy=-22.0), ease_quad_in),
                # Explosive ExpoOut diagonal Solar Cleave synced with GPU Slash Ribbon!
                (0.68, R6Pose(dz=0.68, tp=16.0, ty=-36.0, tr=8.0, squash=0.09,
                              hp=-10.0, hy=32.0, lax=32.0, laz=-30.0,
                              rax=-42.0, ray=34.0, raz=-34.0, ra_oz=0.16,
                              llx=-28.0, lly=-14.0, llz=-12.0, rlx=26.0, rly=12.0, rlz=12.0,
                              gx=114.0, gy=24.0, gz=-28.0), ease_expo_out),
                # Settle into arrogant chest-out boast resting sword on shoulder!
                (1.55, R6Pose(dz=0.55, tp=-10.0, ty=-16.0, tr=4.0, squash=0.0,
                              hp=-8.0, hy=14.0, hr=-5.0,
                              lax=16.0, lay=10.0, laz=-18.0,
                              rax=-128.0, ray=-12.0, raz=22.0,
                              llx=-12.0, lly=-10.0, llz=-8.0, rlx=14.0, rly=12.0, rlz=8.0,
                              gx=56.0, gz=-16.0), ease_back_out),
                # Forward mock point on second clause ("¡Tu poder basura...!")
                (t_mid + 0.35, R6Pose(dz=0.62, tp=8.0, ty=-20.0, tr=-4.0,
                                      hp=-4.0, hy=18.0, hr=4.0,
                                      lax=-84.0, lay=10.0, laz=-14.0, la_oz=0.16,
                                      rax=-136.0, ray=-8.0, raz=24.0,
                                      llx=-16.0, llz=-10.0, rlx=16.0, rlz=10.0, gx=48.0), ease_back_out),
                (dur, R6Pose(dz=0.55, tp=-8.0, ty=-14.0, tr=3.0,
                             hp=-6.0, hy=12.0, lax=14.0, laz=-16.0,
                             rax=-126.0, ray=-10.0, raz=22.0,
                             llx=-12.0, llz=-8.0, rlx=12.0, rlz=8.0, gx=54.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        elif char_id == "kiro":
            kfs = [
                (0.00, P_SHOCK_RECOIL, ease_linear),
                (t_mid - 0.10, pose_copy(P_SHOCK_RECOIL, dz=-0.45, tp=-6.0, lax=-68.0, rax=-72.0), ease_sine_in_out),
                # Crisp shift into skeptical arms-crossed side-eye lean!
                (t_mid + 0.30, P_SIDEEYE_SUS, ease_back_out),
                (dur, pose_copy(P_SIDEEYE_SUS, tr=-10.0, hy=18.0, hr=9.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Beto nervous behind
            return eval_r6_clip([
                (0.00, R6Pose(tp=10.0, hp=-4.0, lax=-68.0, laz=-24.0, rax=-66.0, raz=24.0, llx=-14.0, rlx=14.0), ease_linear),
                (dur, R6Pose(tp=6.0, hp=-2.0, lax=-56.0, laz=-20.0, rax=-54.0, raz=20.0, llx=-10.0, rlx=10.0), ease_sine_in_out),
            ], dt, t, seed)

    # -----------------------------------------------------------------------
    # B003: GUILD HALL — ABILITY INSPECT -> DROP TO KNEES WATERFALL CRYING!
    # -----------------------------------------------------------------------
    elif bid == "B003":
        if char_id == "kiro":
            p_look_palm = R6Pose(
                tp=10.0, ty=10.0, hp=18.0, hy=-8.0, hr=4.0,
                lax=-14.0, laz=-10.0, rax=-74.0, ray=-20.0, raz=10.0,
                llx=-6.0, llz=-4.0, rlx=8.0, rlz=4.0,
            )
            p_sigh_slump = R6Pose(
                tp=20.0, ty=4.0, tr=-4.0, squash=-0.07,
                hp=24.0, hy=-4.0, hr=-6.0,
                lax=12.0, laz=-8.0, la_oy=-0.06,
                rax=12.0, raz=8.0, ra_oy=-0.06,
                llx=-12.0, llz=-6.0, rlx=12.0, rlz=6.0,
            )
            # Grounded R6 KNEELING cry pose (negative X folds shins BACKWARD behind Kiro!)
            p_kneel_a = R6Pose(
                tp=-8.0, ty=6.0, tr=-5.0, squash=-0.06,
                hp=-20.0, hy=-6.0, hr=-8.0,
                lax=-118.0, lay=22.0, laz=-24.0, la_oy=0.06,
                rax=-124.0, ray=-22.0, raz=24.0, ra_oy=0.06,
                llx=-78.0, lly=-8.0, llz=-10.0,
                rlx=-78.0, rly=8.0, rlz=10.0,
            )
            p_kneel_b = pose_copy(p_kneel_a, tp=6.0, tr=6.0, hp=-14.0, hr=8.0,
                                  lax=-134.0, rax=-106.0, squash=-0.09)
            kfs = [
                (0.00, pose_copy(p_look_palm, tp=2.0), ease_linear),
                (0.32, p_look_palm, ease_back_out),
                (t_mid - 0.65, p_look_palm, ease_sine_in_out),
                (t_mid - 0.15, p_sigh_slump, ease_quad_out),
                # Dramatic anime drop onto both knees!
                (t_mid + 0.24, p_kneel_a, ease_bounce_out),
                (t_mid + 1.05, p_kneel_b, ease_back_out),
                (t_mid + 1.95, p_kneel_a, ease_back_out),
                (t_mid + 2.85, p_kneel_b, ease_back_out),
                (dur, p_kneel_a, ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        elif char_id == "dante":
            # Pointing & knee-slapping laughter (snappy Moon Animator pulses!)
            p_pt = R6Pose(tp=16.0, ty=-18.0, hp=-12.0, hy=16.0, hr=-6.0,
                          lax=-86.0, lay=12.0, laz=-16.0, rax=-38.0, raz=26.0,
                          llx=-14.0, llz=-8.0, rlx=16.0, rlz=8.0, gx=78.0)
            p_slap = pose_copy(p_pt, tp=28.0, squash=-0.07, hp=-18.0, lax=-102.0, rax=-58.0)
            kfs = [
                (0.00, pose_copy(p_pt, tp=4.0), ease_linear),
                (0.35, p_pt, ease_back_out),
                (t_mid - 0.2, p_slap, ease_back_out),
                (t_mid + 0.5, p_pt, ease_back_out),
                (t_mid + 1.3, p_slap, ease_back_out),
                (t_mid + 2.1, p_pt, ease_back_out),
                (dur, p_slap, ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Rocco calm stately stance holding mic_staff
            return eval_r6_clip([
                (0.00, R6Pose(tp=2.0, hp=4.0, lax=-12.0, laz=-10.0, rax=-42.0, raz=14.0, gx=84.0), ease_linear),
                (t_mid, R6Pose(tp=4.0, ty=-8.0, hp=6.0, hy=-6.0, lax=-16.0, laz=-12.0, rax=-48.0, raz=16.0, gx=84.0), ease_sine_in_out),
                (dur, R6Pose(tp=2.0, ty=-6.0, hp=4.0, hy=-4.0, lax=-14.0, laz=-10.0, rax=-44.0, raz=14.0, gx=84.0), ease_sine_in_out),
            ], dt, t, seed)

    # -----------------------------------------------------------------------
    # B004: HARBOR CAFÉ — KIRO 2-STEP WALK-IN -> SIDE-EYE -> CURIOUS LEAN-IN!
    #       BETO REACHES BACK TO BACKPACK -> WHIPS OUT GLOWING 150g GOMITA!
    # -----------------------------------------------------------------------
    elif bid == "B004":
        if char_id == "kiro":
            kfs = [
                (0.00, pose_copy(P_SIDEEYE_SUS, dz=-0.92, ty=4.0, tr=0.0, lax=-12.0, rax=-12.0), ease_linear),
                (1.15, P_SIDEEYE_SUS, ease_quint_out),
                (t_mid - 0.12, P_SIDEEYE_SUS, ease_sine_in_out),
                # Uncross arms & lean forward with wide curious eyes!
                (t_mid + 0.34, P_CURIOUS_LEAN, ease_back_out),
                (dur, pose_copy(P_CURIOUS_LEAN, dz=0.30, tp=17.0, hr=7.0), ease_sine_in_out),
            ]
            pose = eval_r6_clip(kfs, dt, t, seed)
            if 0.0 < dt < 1.15:
                pose = apply_r6_step_walk(pose, dt / 1.15, num_steps=2, amp=0.90, arm_swing=0.65)
            return pose

        elif char_id == "beto":
            # Reaches back to backpack, then whips out the glowing 150g Gomita!
            p_reach = R6Pose(tp=8.0, ty=-24.0, hp=-4.0, hy=20.0,
                             lax=-24.0, laz=-14.0, rax=42.0, ray=-18.0, raz=22.0,
                             llx=-8.0, rlx=10.0)
            p_present = R6Pose(dz=0.22, tp=-6.0, ty=14.0, tr=-4.0,
                               hp=-4.0, hy=-12.0, hr=6.0,
                               lax=-28.0, laz=-18.0,
                               rax=-86.0, ray=-14.0, raz=20.0, ra_oz=0.18,
                               llx=-12.0, lly=-8.0, llz=-6.0, rlx=14.0, rly=10.0, rlz=6.0)
            kfs = [
                (0.00, R6Pose(tp=4.0, ty=-8.0, lax=-22.0, laz=-14.0, rax=-28.0, raz=16.0), ease_linear),
                (t_mid - 0.55, p_reach, ease_cubic_out),
                (t_mid + 0.18, p_present, ease_back_hard),
                (dur, pose_copy(p_present, rax=-82.0, hr=8.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Nube leaning cheerfully
            return eval_r6_clip([
                (0.00, R6Pose(tp=6.0, ty=10.0, hr=6.0, lax=-34.0, laz=-16.0, rax=-38.0, raz=16.0), ease_linear),
                (t_mid + 0.30, R6Pose(tp=12.0, ty=14.0, hr=-7.0, lax=-62.0, laz=-22.0, rax=-64.0, raz=22.0), ease_back_out),
                (dur, R6Pose(tp=8.0, ty=12.0, hr=-4.0, lax=-48.0, laz=-18.0, rax=-52.0, raz=18.0), ease_sine_in_out),
            ], dt, t, seed)

    # -----------------------------------------------------------------------
    # B005: BETO TOSSES & CATCHES 150g GOMITA -> KIRO STARRY EUREKA JUMP!
    # -----------------------------------------------------------------------
    elif bid == "B005":
        if char_id == "beto":
            # Physical Gomita palm toss & catch timed on subshot 0 ("...150g... ¡pum, trampolín!")
            p_hold = R6Pose(dz=0.18, tp=-4.0, ty=14.0, tr=-3.0,
                            hp=-4.0, hy=-12.0, hr=5.0,
                            lax=-32.0, laz=-18.0,
                            rax=-82.0, ray=-14.0, raz=20.0, ra_oz=0.16,
                            llx=-10.0, llz=-6.0, rlx=12.0, rlz=6.0, prop_oy=0.0)
            p_dip = pose_copy(p_hold, tp=8.0, squash=-0.06, rax=-58.0, prop_oy=0.0)
            p_toss_peak = pose_copy(p_hold, tp=-6.0, squash=0.05, hp=-12.0, rax=-86.0, prop_oy=0.58)
            p_catch = pose_copy(p_hold, tp=6.0, squash=-0.07, hp=-4.0, rax=-72.0, prop_oy=0.0)
            t_toss = dur * 0.24
            kfs = [
                (0.00, p_hold, ease_linear),
                (t_toss, p_dip, ease_quad_in),
                (t_toss + 0.30, p_toss_peak, ease_quad_out),
                (t_toss + 0.62, p_catch, ease_quad_in),
                (t_toss + 0.86, p_hold, ease_back_out),
                # Second joyful toss right on "¡pum, trampolín gigante!"
                (dur * 0.68, p_dip, ease_quad_in),
                (dur * 0.68 + 0.28, pose_copy(p_toss_peak, prop_oy=0.68), ease_quad_out),
                (dur * 0.68 + 0.58, p_catch, ease_quad_in),
                (dur, p_hold, ease_back_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        elif char_id == "kiro":
            # Textbook Moon Animator EUREKA JUMP on subshot 1 (p >= 0.48, kiro_starry_hype)!
            p_crouch = R6Pose(tp=18.0, ty=8.0, squash=-0.11, hp=-8.0,
                              lax=-34.0, laz=-18.0, rax=-28.0, raz=18.0,
                              llx=-24.0, llz=-10.0, rlx=22.0, rlz=10.0)
            p_apex = R6Pose(air_y=0.88, tp=-10.0, ty=14.0, tr=-6.0, squash=0.12,
                            hp=-10.0, hy=-12.0, hr=7.0,
                            lax=-128.0, laz=-30.0, rax=-164.0, ray=-10.0, raz=24.0, ra_oy=0.08,
                            llx=-44.0, lly=-10.0, llz=-12.0, rlx=28.0, rly=10.0, rlz=12.0)
            p_land_sq = R6Pose(air_y=0.0, tp=14.0, ty=12.0, squash=-0.11,
                               hp=-6.0, hy=-10.0,
                               lax=-82.0, laz=-24.0, rax=-138.0, raz=22.0,
                               llx=-22.0, llz=-10.0, rlx=20.0, rlz=10.0)
            p_settle = R6Pose(tp=-4.0, ty=14.0, tr=-4.0, squash=0.0,
                              hp=-6.0, hy=-12.0, hr=6.0,
                              lax=-68.0, laz=-22.0, rax=-148.0, raz=24.0,
                              llx=-10.0, lly=-8.0, llz=-6.0, rlx=12.0, rly=10.0, rlz=6.0)
            tj = t_mid + 0.08
            kfs = [
                (0.00, P_CURIOUS_LEAN, ease_linear),
                (tj - 0.16, P_CURIOUS_LEAN, ease_sine_in_out),
                (tj, p_crouch, ease_quad_in),
                (tj + 0.28, p_apex, ease_quad_out),
                (tj + 0.56, p_land_sq, ease_quad_in),
                (tj + 0.80, p_settle, ease_back_out),
                (dur, pose_copy(p_settle, rax=-142.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Nube excited bounce cheer
            tj = t_mid + 0.25
            kfs = [
                (0.00, R6Pose(tp=6.0, lax=-42.0, laz=-16.0, rax=-46.0, raz=16.0), ease_linear),
                (tj, R6Pose(tp=14.0, squash=-0.08, lax=-32.0, rax=-32.0), ease_quad_in),
                (tj + 0.26, R6Pose(air_y=0.55, tp=-8.0, squash=0.09, lax=-148.0, laz=-30.0, rax=-148.0, raz=30.0,
                                   llx=-26.0, rlx=22.0), ease_quad_out),
                (tj + 0.52, R6Pose(tp=8.0, squash=-0.08, lax=-122.0, laz=-26.0, rax=-122.0, raz=26.0), ease_quad_in),
                (dur, R6Pose(tp=-2.0, lax=-112.0, laz=-24.0, rax=-112.0, raz=24.0), ease_back_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B006: COLISEO LOCK-IN — KIRO WIDE R6 COMBAT STANCE & DANTE AERIAL LEAP!
    # -----------------------------------------------------------------------
    elif bid == "B006":
        if char_id == "kiro":
            kfs = [
                (0.00, pose_copy(P_WIDE_COMBAT, dz=-0.35, tp=6.0, squash=0.0), ease_linear),
                (0.28, pose_copy(P_WIDE_COMBAT, squash=-0.10, tp=24.0), ease_quad_in),
                (0.56, P_WIDE_COMBAT, ease_back_out),
                # Tightens right snap-arm anticipation right before B007!
                (dur, pose_copy(P_WIDE_COMBAT, dz=0.14, ty=32.0, rax=-62.0, ray=26.0, raz=-10.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        elif char_id == "dante":
            p_ready = R6Pose(tp=14.0, ty=-18.0, hp=-8.0, hy=14.0,
                             lax=-54.0, laz=-24.0, rax=-124.0, raz=26.0,
                             llx=-20.0, llz=-10.0, rlx=20.0, rlz=10.0, gx=58.0)
            p_crouch = R6Pose(tp=28.0, ty=-10.0, squash=-0.12, hp=-16.0,
                              lax=-38.0, laz=-28.0, rax=-78.0, raz=32.0,
                              llx=-34.0, llz=-14.0, rlx=30.0, rlz=14.0, gx=74.0)
            p_aerial = R6Pose(dz=0.65, air_y=2.45, tp=-16.0, ty=-14.0, squash=0.11,
                              hp=16.0, hy=12.0,
                              lax=-146.0, lay=18.0, laz=16.0,
                              rax=-162.0, ray=-18.0, raz=-10.0,
                              llx=22.0, llz=-10.0, rlx=-34.0, rlz=10.0, gx=36.0, gy=0.0)
            kfs = [
                (0.00, p_ready, ease_linear),
                (t_mid - 0.32, p_ready, ease_sine_in_out),
                (t_mid + 0.04, p_crouch, ease_quad_in),
                (t_mid + 0.65, p_aerial, ease_expo_out),
                (dur, pose_copy(p_aerial, dz=0.85, air_y=2.25, tp=-12.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed, breathing=0.4)

        else:  # Beto & Nube wide combat cheer stance
            s = -1.0 if char_id == "beto" else 1.0
            return eval_r6_clip([
                (0.00, R6Pose(tp=14.0, ty=s * 14.0, lax=-66.0, laz=-20.0, rax=-72.0, raz=20.0,
                              llx=-18.0, llz=-10.0, rlx=18.0, rlz=10.0), ease_linear),
                (dur, R6Pose(tp=18.0, ty=s * 18.0, lax=-78.0, laz=-24.0, rax=-84.0, raz=24.0,
                             llx=-22.0, llz=-12.0, rlx=22.0, rlz=12.0), ease_sine_in_out),
            ], dt, t, seed)

    # -----------------------------------------------------------------------
    # B007: THE POCKET SWAP SNAP ("¡A seis metros! ¡Intercambio de Bolsillo!")
    #       KIRO EXPLOSIVE STEP-LUNGE + FINGER SNAP! DANTE MID-AIR HIT-STOP!
    # -----------------------------------------------------------------------
    elif bid == "B007":
        t_snap = dur * 0.44
        if char_id == "kiro":
            p_coil = R6Pose(dz=0.14, tp=18.0, ty=36.0, squash=-0.09,
                            hp=-12.0, hy=-30.0,
                            lax=-72.0, lay=16.0, laz=-16.0,
                            rax=-76.0, ray=44.0, raz=-20.0,
                            llx=-26.0, llz=-12.0, rlx=24.0, rlz=12.0)
            p_snap = R6Pose(dz=0.98, tp=10.0, ty=-26.0, tr=-5.0, squash=0.09,
                            hp=-6.0, hy=24.0, hr=6.0,
                            lax=24.0, lay=-12.0, laz=-24.0,
                            rax=-96.0, ray=-10.0, raz=10.0, ra_oz=0.22,
                            llx=-30.0, lly=-12.0, llz=-12.0, rlx=28.0, rly=12.0, rlz=12.0)
            p_smug = pose_copy(p_snap, tp=4.0, squash=0.0, tr=-7.0, hr=10.0, rax=-92.0, ra_oz=0.16)
            kfs = [
                (0.00, P_WIDE_COMBAT, ease_linear),
                (t_snap - 0.14, p_coil, ease_quad_in),
                (t_snap + 0.14, p_snap, ease_expo_out),
                (t_snap + 0.48, p_smug, ease_back_hard),
                (dur, p_smug, ease_sine_in_out),
            ]
            pose = eval_r6_clip(kfs, dt, t, seed)
            if t_snap - 0.14 <= dt <= t_snap + 0.22:
                pose = apply_r6_step_walk(pose, (dt - (t_snap - 0.14)) / 0.36, num_steps=1, amp=1.1, arm_swing=0.0)
            return pose

        elif char_id == "dante":
            p_dive = R6Pose(dz=0.85, air_y=2.15, tp=18.0, ty=-10.0,
                            hp=12.0, lax=-138.0, laz=14.0, rax=-152.0, raz=-8.0,
                            llx=24.0, rlx=-28.0, gx=48.0)
            # Mid-air ElasticOut hit-stop jolt staring at the green Gomita in his hilt!
            p_hitstop = R6Pose(dz=0.72, air_y=1.45, tp=-22.0, ty=12.0, tr=10.0, squash=0.08,
                               hp=14.0, hy=-10.0, h_oy=0.12,
                               lax=-96.0, laz=-38.0, rax=-78.0, ray=14.0, raz=22.0,
                               llx=-28.0, llz=-16.0, rlx=34.0, rlz=16.0, gx=86.0)
            kfs = [
                (0.00, p_dive, ease_linear),
                (t_snap, pose_copy(p_dive, air_y=1.75, tp=24.0), ease_quad_in),
                (t_snap + 0.26, p_hitstop, ease_elastic_out),
                (dur, pose_copy(p_hitstop, air_y=1.15, tp=-12.0, h_oy=0.0), ease_quad_in),
            ]
            return eval_r6_clip(kfs, dt, t, seed, breathing=0.3)

        else:  # Beto & Nube hype arms up!
            s = -1.0 if char_id == "beto" else 1.0
            kfs = [
                (0.00, R6Pose(tp=12.0, lax=-72.0, laz=-20.0, rax=-76.0, raz=20.0), ease_linear),
                (t_snap + 0.18, R6Pose(air_y=0.45, tp=-8.0, squash=0.09,
                                       lax=-152.0, laz=-30.0, rax=-152.0, raz=30.0,
                                       llx=-22.0, rlx=18.0), ease_back_out),
                (dur, R6Pose(air_y=0.0, tp=-4.0, ty=s * 8.0, lax=-132.0, laz=-26.0, rax=-132.0, raz=26.0), ease_bounce_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B008: GIANT GOMITA CATAPULT — DANTE SLAM -> FULL 360° MOON ANIMATOR TUMBLE!
    # -----------------------------------------------------------------------
    elif bid == "B008":
        if char_id == "dante":
            t_hit = dur * 0.14
            if dt <= t_hit:
                u = dt / max(0.05, t_hit)
                kfs = [
                    (0.00, R6Pose(air_y=1.15, tp=22.0, lax=-98.0, laz=-32.0, rax=-82.0, raz=26.0,
                                  llx=-24.0, rlx=28.0), ease_linear),
                    (t_hit, R6Pose(air_y=0.25, tp=16.0, squash=-0.15, lax=-118.0, laz=-42.0, rax=-118.0, raz=42.0,
                                   llx=-36.0, rlx=36.0), ease_quad_in),
                ]
                return eval_r6_clip(kfs, dt, t, seed, breathing=0.0, overlap=False)
            else:
                u = (dt - t_hit) / max(0.1, dur - t_hit)
                # Comical mid-air 360° catapult tumble that launches skyward out of the Coliseo on "no puedo frenaaar!"
                arc = math.sin(min(1.0, u) * math.pi * 0.65)
                air_h = 0.25 + arc * 4.65 + (u * u) * 4.2
                spin_x = -u * 460.0
                spin_z = u * 290.0
                flail = math.sin(u * 22.0) * 28.0
                return R6Pose(
                    air_y=air_h,
                    root_rx=spin_x,
                    root_ry=-u * 85.0,
                    root_rz=spin_z,
                    tp=-16.0, squash=0.10 * (1.0 - u),
                    hp=-18.0,
                    lax=-145.0 + flail, laz=-42.0,
                    rax=-145.0 - flail, raz=42.0,
                    llx=-38.0 - flail, llz=-24.0,
                    rlx=38.0 + flail, rlz=24.0,
                    gx=95.0,
                )

        elif char_id == "kiro":
            # Watching Dante catapult overhead with triumphant fist-pump!
            kfs = [
                (0.00, pose_copy(P_WIDE_COMBAT, dz=0.65, tp=-4.0, hp=-14.0), ease_linear),
                (dur * 0.24, R6Pose(dz=0.55, tp=-10.0, ty=-12.0, tr=-5.0,
                                    hp=-24.0, hy=10.0, hr=5.0,
                                    lax=-122.0, laz=-26.0, rax=-154.0, raz=24.0,
                                    llx=-14.0, llz=-8.0, rlx=16.0, rlz=8.0), ease_back_out),
                (dur, R6Pose(dz=0.55, tp=-12.0, ty=-16.0, tr=-4.0,
                             hp=-28.0, hy=14.0, hr=6.0,
                             lax=-114.0, laz=-24.0, rax=-146.0, raz=22.0,
                             llx=-12.0, llz=-8.0, rlx=14.0, rlz=8.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Beto & Nube staggered victory jumps watching!
            off = 0.08 if char_id == "beto" else 0.34
            t0 = dur * off
            kfs = [
                (0.00, R6Pose(tp=12.0, squash=-0.08, hp=-14.0, lax=-42.0, rax=-42.0), ease_linear),
                (t0, R6Pose(tp=14.0, squash=-0.10, hp=-16.0, lax=-34.0, rax=-34.0), ease_quad_in),
                (t0 + 0.30, R6Pose(air_y=0.72, tp=-10.0, squash=0.10, hp=-22.0,
                                   lax=-156.0, laz=-30.0, rax=-156.0, raz=30.0,
                                   llx=-32.0, rlx=26.0), ease_quad_out),
                (t0 + 0.58, R6Pose(tp=10.0, squash=-0.09, hp=-16.0, lax=-128.0, laz=-24.0, rax=-128.0, raz=24.0), ease_quad_in),
                (dur, R6Pose(tp=-4.0, hp=-20.0, lax=-138.0, laz=-26.0, rax=-138.0, raz=26.0), ease_back_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B009: COLISEO VICTORY — KIRO 360° SPIN-STOP CHAMPION POSE + STAGGERED JUMPS!
    # -----------------------------------------------------------------------
    elif bid == "B009":
        if char_id == "kiro":
            kfs = [
                (0.00, pose_copy(P_HERO_VICTORY, root_ry=-360.0, air_y=0.35, squash=0.08, rax=-90.0), ease_linear),
                (0.42, pose_copy(P_HERO_VICTORY, root_ry=0.0, air_y=0.0, squash=-0.10, tp=8.0), ease_expo_out),
                (0.72, P_HERO_VICTORY, ease_back_hard),
                (dur * 0.60, pose_copy(P_HERO_VICTORY, ty=-14.0, hy=12.0, hr=-7.0,
                                       lax=-146.0, laz=-28.0, rax=-148.0, raz=28.0), ease_back_out),
                (dur, P_HERO_VICTORY, ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        elif char_id in ("nube", "beto"):
            # Distinct phase-staggered R6 victory jumps (NOT synchronized clones!)
            t_j1 = 0.25 if char_id == "nube" else 0.78
            t_j2 = 2.15 if char_id == "nube" else 2.68
            p_cr = R6Pose(tp=16.0, squash=-0.10, lax=-32.0, laz=-16.0, rax=-32.0, raz=16.0, llx=-20.0, rlx=18.0)
            p_up = R6Pose(air_y=0.78, tp=-10.0, squash=0.11,
                          lax=-158.0, laz=-32.0, rax=-158.0, raz=32.0, llx=-38.0, rlx=26.0)
            p_st = R6Pose(tp=-4.0, ty=(12.0 if char_id == "nube" else -12.0),
                          lax=-132.0, laz=-26.0, rax=-138.0, raz=26.0, llx=-10.0, rlx=12.0)
            kfs = [
                (0.00, p_st, ease_linear),
                (t_j1, p_cr, ease_quad_in),
                (t_j1 + 0.28, p_up, ease_quad_out),
                (t_j1 + 0.56, pose_copy(p_cr, squash=-0.09, lax=-110.0, rax=-110.0), ease_quad_in),
                (t_j1 + 0.80, p_st, ease_back_out),
                (t_j2, p_cr, ease_quad_in),
                (t_j2 + 0.28, p_up, ease_quad_out),
                (t_j2 + 0.56, pose_copy(p_cr, squash=-0.08, lax=-116.0, rax=-116.0), ease_quad_in),
                (dur, p_st, ease_back_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Dante tumbled defeated off in distance
            return R6Pose(root_rx=-86.0, root_rz=24.0, lax=-122.0, laz=-36.0, rax=-92.0, raz=38.0,
                          llx=-22.0, llz=-16.0, rlx=28.0, rlz=18.0)

    # -----------------------------------------------------------------------
    # B010: GUILD HALL TROPHY -> SERVER PATCH 2.0 COMEDY PLANK-FREEZE & TILT!
    # -----------------------------------------------------------------------
    elif bid == "B010":
        if char_id == "kiro":
            # Stiff wooden-plank R6 freeze + comic sideways/backward bounce-tilt on patch toast!
            p_plank_snap = R6Pose(tp=-2.0, ty=0.0, tr=0.0, squash=0.04,
                                  hp=0.0, hy=0.0, hr=0.0, h_oy=0.08,
                                  lax=0.0, lay=0.0, laz=-2.0,
                                  rax=0.0, ray=0.0, raz=2.0,
                                  llx=0.0, llz=-1.0, rlx=0.0, rlz=1.0)
            p_plank_tilt = R6Pose(tp=-11.0, ty=0.0, tr=-13.0, squash=0.0,
                                  hp=-4.0, hy=0.0, hr=-4.0, h_oy=0.0,
                                  lax=2.0, lay=0.0, laz=-3.0,
                                  rax=2.0, ray=0.0, raz=3.0,
                                  llx=0.0, llz=-1.0, rlx=0.0, rlz=1.0)
            kfs = [
                (0.00, P_HERO_VICTORY, ease_linear),
                (t_mid - 0.06, P_HERO_VICTORY, ease_sine_in_out),
                (t_mid + 0.08, p_plank_snap, ease_expo_out),
                (t_mid + 0.55, p_plank_tilt, ease_bounce_out),
                (dur, pose_copy(p_plank_tilt, tp=-12.5, tr=-14.5), ease_linear),
            ]
            # Zero breathing once soul has left Kiro's body!
            return eval_r6_clip(kfs, dt, t, seed, breathing=0.0 if dt >= t_mid else 1.0)

        elif char_id in ("beto", "nube"):
            # Hands flying to head in shock right when Patch 2.0 hits!
            p_happy = R6Pose(tp=-3.0, lax=-124.0, laz=-24.0, rax=-124.0, raz=24.0)
            p_hands_head = R6Pose(tp=-8.0, squash=0.06, hp=-6.0, h_oy=0.06,
                                  lax=-142.0, lay=22.0, laz=14.0,
                                  rax=-142.0, ray=-22.0, raz=-14.0,
                                  llx=-14.0, llz=-8.0, rlx=14.0, rlz=8.0)
            kfs = [
                (0.00, p_happy, ease_linear),
                (t_mid - 0.05, p_happy, ease_sine_in_out),
                (t_mid + 0.22, p_hands_head, ease_back_hard),
                (dur, pose_copy(p_hands_head, h_oy=0.0, squash=0.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Rocco announcing the patch awkwardly
            kfs = [
                (0.00, R6Pose(tp=-2.0, lax=-14.0, laz=-10.0, rax=-96.0, raz=18.0, gx=82.0), ease_linear),
                (t_mid + 0.20, R6Pose(tp=4.0, hp=6.0, lax=-48.0, laz=-22.0, rax=-114.0, raz=24.0, gx=80.0), ease_back_out),
                (dur, R6Pose(tp=2.0, hp=4.0, lax=-36.0, laz=-18.0, rax=-106.0, raz=20.0, gx=82.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B011: KIRO ANGRY POUT RANT ("¿Cinco gramos? <sigh> ¡Ni un clip!")
    #       BIG SHOULDER-RAISED SHRUG -> SIGH SLUMP -> STOMP FIST SHAKE!
    # -----------------------------------------------------------------------
    elif bid == "B011":
        if char_id == "kiro":
            p_shrug = R6Pose(tp=-4.0, ty=6.0, tr=-4.0, squash=0.04,
                             hp=-4.0, hy=-4.0, hr=7.0,
                             lax=-56.0, lay=-14.0, laz=-36.0, la_oy=0.16,
                             rax=-56.0, ray=14.0, raz=36.0, ra_oy=0.16,
                             llx=-8.0, llz=-6.0, rlx=10.0, rlz=6.0)
            p_sigh = R6Pose(tp=14.0, ty=0.0, tr=0.0, squash=-0.07,
                            hp=12.0, hr=-4.0,
                            lax=-12.0, laz=-12.0, la_oy=-0.05,
                            rax=-12.0, raz=12.0, ra_oy=-0.05,
                            llx=-10.0, llz=-6.0, rlx=10.0, rlz=6.0)
            p_stomp_shake = R6Pose(dz=0.34, tp=12.0, ty=-8.0, tr=4.0, squash=0.05,
                                   hp=-6.0, hy=6.0, hr=-5.0,
                                   lax=-92.0, lay=10.0, laz=-22.0, la_oz=0.16,
                                   rax=-96.0, ray=-10.0, raz=22.0, ra_oz=0.16,
                                   llx=-22.0, llz=-10.0, rlx=20.0, rlz=10.0)
            kfs = [
                (0.00, pose_copy(p_shrug, la_oy=0.0, ra_oy=0.0, lax=-24.0, rax=-24.0), ease_linear),
                (0.24, p_shrug, ease_back_hard),
                (dur * 0.34, p_shrug, ease_sine_in_out),
                (dur * 0.52, p_sigh, ease_quad_out),
                (dur * 0.68, p_stomp_shake, ease_expo_out),
                (dur * 0.84, pose_copy(p_stomp_shake, ty=10.0, tr=-5.0, lax=-104.0, rax=-82.0), ease_back_out),
                (dur, pose_copy(p_stomp_shake, tp=8.0, squash=0.0), ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

        else:  # Nube & Beto laughing holding stomachs behind Kiro
            s = -1.0 if char_id == "nube" else 1.0
            p_la = R6Pose(tp=16.0, ty=s * 12.0, hp=-8.0, hr=s * 6.0,
                          lax=-78.0, lay=28.0, laz=14.0, rax=-72.0, ray=-24.0, raz=-12.0)
            p_lb = pose_copy(p_la, tp=24.0, squash=-0.06, hp=-14.0, hr=-s * 6.0)
            kfs = [
                (0.00, p_la, ease_linear),
                (dur * 0.25, p_lb, ease_back_out),
                (dur * 0.52, p_la, ease_back_out),
                (dur * 0.78, p_lb, ease_back_out),
                (dur, p_la, ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)

    # -----------------------------------------------------------------------
    # B012: WARM YOUTUBER HOST OUTRO — STEP FORWARD + OPEN GESTURES + WINK SALUTE!
    # -----------------------------------------------------------------------
    else:
        if char_id == "kiro":
            p_host = R6Pose(dz=0.45, tp=3.0, ty=8.0, tr=-3.0,
                            hp=-2.0, hy=-6.0, hr=4.0,
                            lax=-36.0, laz=-18.0, rax=-48.0, raz=20.0,
                            llx=-8.0, llz=-5.0, rlx=10.0, rlz=5.0)
            # Signature @Baamcito friendly wink wave / salute on "¡Nos vemos!"
            p_wink_wave_a = R6Pose(dz=0.52, tp=-4.0, ty=16.0, tr=-6.0,
                                   hp=-3.0, hy=-14.0, hr=9.0,
                                   lax=18.0, lay=10.0, laz=-18.0,
                                   rax=-144.0, ray=-10.0, raz=36.0, ra_oy=0.06,
                                   llx=-10.0, lly=-10.0, llz=-6.0, rlx=12.0, rly=12.0, rlz=6.0)
            p_wink_wave_b = pose_copy(p_wink_wave_a, raz=18.0, hr=11.0)
            kfs = [
                (0.00, pose_copy(p_host, dz=-0.15), ease_linear),
                (0.68, p_host, ease_quint_out),
                (t_mid + 0.10, pose_copy(p_host, ty=-10.0, hy=8.0, hr=-5.0, lax=-48.0, rax=-58.0), ease_back_out),
                (dur * 0.72, p_wink_wave_a, ease_back_hard),
                (dur * 0.84, p_wink_wave_b, ease_sine_in_out),
                (dur * 0.94, p_wink_wave_a, ease_sine_in_out),
                (dur, p_wink_wave_a, ease_sine_in_out),
            ]
            pose = eval_r6_clip(kfs, dt, t, seed)
            if 0.0 < dt < 0.68:
                pose = apply_r6_step_walk(pose, dt / 0.68, num_steps=1, amp=0.80, arm_swing=0.45)
            return pose

        else:  # Nube & Beto waving warmly!
            s = -1.0 if char_id == "nube" else 1.0
            p_wa = R6Pose(tp=-3.0, ty=s * 14.0, hr=-s * 5.0,
                          lax=14.0 if s > 0 else -142.0, laz=-16.0 if s > 0 else -36.0,
                          rax=-142.0 if s > 0 else 14.0, raz=36.0 if s > 0 else 16.0)
            p_wb = pose_copy(p_wa, laz=-18.0 if s < 0 else -16.0, raz=18.0 if s > 0 else 16.0)
            kfs = [
                (0.00, pose_copy(p_wa, lax=-24.0, rax=-24.0), ease_linear),
                (0.40, p_wa, ease_back_out),
                (dur * 0.35, p_wb, ease_sine_in_out),
                (dur * 0.58, p_wa, ease_sine_in_out),
                (dur * 0.80, p_wb, ease_sine_in_out),
                (dur, p_wa, ease_sine_in_out),
            ]
            return eval_r6_clip(kfs, dt, t, seed)


def eval_demo_v3_pose(bid: str, char_id: str, dt: float, dur: float, t: float,
                      direct: bool = False, is_speaker: bool = False,
                      speak_en: float = 0.0, speak_acc: float = 0.0):
    """
    Evaluate character's R6Pose AND finite-difference velocities `(vel_y, vel_fwd)` for secondary
    cape & fedora physics. Applies discrete beat-synced speech acting ONLY when `is_speaker=True`.
    """
    pose = _eval_block_clip_core(bid, char_id, dt, dur, t, direct, is_speaker)
    dt_prev = max(0.0, dt - (1.0 / 30.0))
    if dt > 0.005:
        pose_prev = _eval_block_clip_core(bid, char_id, dt_prev, dur, t - (1.0 / 30.0), direct, is_speaker)
        vel_y = (pose.air_y - pose_prev.air_y) * 30.0
        vel_fwd = (pose.dz - pose_prev.dz) * 30.0
    else:
        vel_y, vel_fwd = 0.0, 0.0

    # Discrete Moon Animator conversational gesture accents ONLY during direct spoken dialogue!
    # (Skip on Dante mid-air tumble B008 & Kiro final wink wave to preserve exact choreographed poses)
    if direct and is_speaker and not (bid == "B008" and char_id == "dante"):
        act_scale = 0.45 if (bid == "B007" or (bid == "B012" and dt > dur * 0.70)) else 0.75
        seed = sum(ord(c) for c in char_id) * 0.41
        pose = apply_r6_speech_acting(pose, t, dt, speak_en, speak_acc, seed=seed, scale=act_scale)

    return pose, vel_y, vel_fwd
