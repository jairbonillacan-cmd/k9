"""
Moon Animator Pro R6 Choreography & 3D Smear Arcs for Motor Roblox Studio V6/V7 (`demo_1min_v2/v6/`).

Drop-in upgrade over `roblox_r6_engine.eval_demo_v3_pose`:
  1. Asymmetric Contrapposto across ALL 12 blocks (B001..B012) and ALL 5 characters
     (kiro, dante, beto, nube, rocco): hip weight shift (`dx`), counter-rotated torso (`ty`, `tr`),
     expressive head tilt (`hr` ±4..9°), and distinct left vs right arm roles (zero symmetrical twins!).
  2. Authentic Moon Animator Keyframe Cadence:
       Anticipation (0.08s, quad_in) -> Fast Overshoot (0.14s, back_out/back_hard/expo_out) ->
       Crisp Living Hold (subtle 0.008 chest breathing only — zero robotic sin(t) arm waving!).
  3. Direct-dialogue discrete speech beats driven by `speak_acc` & `speak_en` on each character's
     active free outer gesturing arm (never breaking props or creating continuous sinusoidal flapping).
  4. V7 Zero-Slop Hard Clearance Clamp (`_enforce_r6_clearance`):
       - Universal inward-adduction guard on all forward/raised arms (`ax < -28°`).
       - Strict Kiro `red_scarf` + face-wrap clearance (`laz <= -12°`, `raz >= +12°`, outward yaw,
         forward shoulder clearance `a_oz >= 0.08`, face-height splay `±22°`) — 0 scarf clips & 0 eye occlusions!
       - Neighbor inner-arm splay caps (`nube` `raz <= 20°`, `beto` `laz >= -20°`) + outer-arm staging — 0 sleeve stabs!
  5. Exact Physics & VFX Sync Beats:
       - B002: Dante diagonal Solar Cleave at dt = 0.68s (expo_out swing + torso follow-through)
       - B003: Kiro kneeling waterfall cry at p >= 0.48 with positive llx=+78, rlx=+78 (feet behind knees!)
       - B005: Beto parabolic 150g Gomita palm toss (`prop_oy`); Kiro joyful Eureka hop (squash/stretch)
       - B006: Dante leaping overhead charge; Kiro locked-in low combat stance holding 150g Gomita
       - B007: Kiro razor-sharp right-hand finger snap at dt = dur * 0.42 (p = 0.42) synced to Swap Zap
       - B008: Dante slam at dt = dur * 0.14 (p = 0.14) -> strictly monotonically rising 360° skyward tumble
       - B010: Team celebration p < 0.48 -> simultaneous comedic freeze/recoil drop at p >= 0.48
       - B011-B012: Kiro 3-beat close-up acting (shrug -> sigh -> angry point) -> asymmetric host outro salute
  6. `emit_v6_smear_arcs(eng, bid, dt, dur, rigs, t)`: translucent 3D Moon Animator smear wedges/arcs
     anchored to live `rigs` sockets on peak velocity frames (B002 cleave, B006 leap, B007 snap, B008 slam).
"""
import math
import os
import sys
from typing import Dict, List, Optional, Tuple

_V6_DIR = os.path.dirname(os.path.abspath(__file__))
_DEMO_DIR = os.path.dirname(_V6_DIR)
_WORKSPACE_DIR = os.path.dirname(_DEMO_DIR)
_PILOT_DIR = os.path.join(_WORKSPACE_DIR, "piloto_1min")
for _p in (_DEMO_DIR, _PILOT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from engine_3d import mat_trs
from roblox_r6_engine import (
    R6Pose,
    _POSE_FIELDS,
    _HEAD_FIELDS,
    _ARM_FIELDS,
    apply_r6_step_walk,
    ease_back_hard,
    ease_back_out,
    ease_bounce_out,
    ease_cubic_out,
    ease_elastic_out,
    ease_expo_out,
    ease_linear,
    ease_quad_in,
    ease_quad_out,
    ease_quint_out,
    ease_sine_in_out,
    lerp_pose,
    pose_copy,
)


# ===========================================================================
# 1. MOON ANIMATOR V6/V7 TRACK EVALUATOR & HARD R6 CLEARANCE CLAMP
# ===========================================================================
def _sanitize_pose(p: R6Pose) -> R6Pose:
    """Guarantee every R6Pose channel is finite (zero NaN/Inf safety guard)."""
    for k in _POSE_FIELDS:
        v = getattr(p, k)
        if not math.isfinite(v):
            setattr(p, k, 0.0)
    return p


def _enforce_r6_clearance(char_id: str, pose: R6Pose) -> R6Pose:
    """
    Universal V7 hard post-clamp preventing self-clipping, Kiro red-scarf slicing,
    face/eye occlusion, and neighbor sleeve stabs across ALL 12 blocks & 5 characters:
      1. Any arm pitched forward/up (`ax < -28°`) clamps inward adduction (`laz <= -9°`, `raz >= +9°`)
         and bounds severe inward yaw so sleeves never slice into the torso.
      2. Kiro (bulky 3D `red_scarf` collar + hanging `R` tail + chibi face wrap):
         - `ax < -28°`: `laz <= -12°`, `raz >= +12°`, outward-only yaw (`lay <= 0°`, `ray >= 0°`).
         - `ax < -50°`: forward shoulder clearance `la_oz / ra_oz >= 0.10`, `laz <= -14°`, `raz >= +14°`.
         - `ax < -85°` (near face height): splay `laz <= -22°`, `raz >= +22°`, outward yaw (`lay <= -4°`,
           `ray >= +4°`), and `a_oz >= 0.14` so sleeves NEVER intersect the red scarf OR occlude either eye!
      3. Neighbor inner-arm caps:
         - `nube` (always standing left of Kiro): cap inner right-arm splay `raz <= 20°` (and inward-safe `ray <= 8°`).
         - `beto` (standing right of Kiro in Guild Hall / Cafe / Victory): cap inner left-arm splay `laz >= -20°`
           (and `lay >= -8°`) so sleeves NEVER stab into Kiro's arms!
    """
    # 1. Universal forward/raised arm adduction & inward-yaw guard
    if pose.lax < -28.0:
        if pose.laz > -9.0:
            pose.laz = -9.0
        if char_id != "kiro" and pose.lay > 14.0:
            pose.lay = 14.0
    if pose.rax < -28.0:
        if pose.raz < 9.0:
            pose.raz = 9.0
        if char_id != "kiro" and pose.ray < -14.0:
            pose.ray = -14.0

    # 2. Kiro bulky 3D red_scarf & face-wrap clearance
    if char_id == "kiro":
        # Left arm (-X shoulder)
        if pose.lax < -28.0:
            if pose.laz > -12.0:
                pose.laz = -12.0
            if pose.lay > 0.0:
                pose.lay = 0.0
        if pose.lax < -50.0:
            if pose.la_oz < 0.10:
                pose.la_oz = 0.10
            if pose.laz > -14.0:
                pose.laz = -14.0
        if pose.lax < -85.0:
            if pose.laz > -22.0:
                pose.laz = -22.0
            if pose.lay > -4.0:
                pose.lay = -4.0
            if pose.la_oz < 0.14:
                pose.la_oz = 0.14
            if pose.lax > -120.0 and pose.la_oy > -0.02:
                pose.la_oy = -0.02

        # Right arm (+X shoulder)
        if pose.rax < -28.0:
            if pose.raz < 12.0:
                pose.raz = 12.0
            if pose.ray < 0.0:
                pose.ray = 0.0
        if pose.rax < -50.0:
            if pose.ra_oz < 0.10:
                pose.ra_oz = 0.10
            if pose.raz < 14.0:
                pose.raz = 14.0
        if pose.rax < -85.0:
            if pose.raz < 22.0:
                pose.raz = 22.0
            if pose.ray < 4.0:
                pose.ray = 4.0
            if pose.ra_oz < 0.14:
                pose.ra_oz = 0.14
            if pose.rax > -120.0 and pose.ra_oy > -0.02:
                pose.ra_oy = -0.02

    # 3. Neighbor sleeve stab caps (nube stands left of Kiro; beto stands right of Kiro)
    elif char_id == "nube":
        if pose.raz > 20.0:
            pose.raz = 20.0
        if pose.rax < -28.0 and pose.ray > 8.0:
            pose.ray = 8.0
    elif char_id == "beto":
        if pose.laz < -20.0:
            pose.laz = -20.0
        if pose.lax < -28.0 and pose.lay < -8.0:
            pose.lay = -8.0

    return _sanitize_pose(pose)


def _eval_track_v6(keyframes: List[Tuple[float, R6Pose, object]], dt: float) -> R6Pose:
    """Evaluate sorted Moon Animator keyframe track `[(t_sec, R6Pose, ease_fn), ...]` at `dt`."""
    if not keyframes:
        return R6Pose()
    if dt <= keyframes[0][0]:
        return pose_copy(keyframes[0][1])
    if dt >= keyframes[-1][0]:
        return pose_copy(keyframes[-1][1])
    for i in range(len(keyframes) - 1):
        t0, p0, _ = keyframes[i]
        t1, p1, ease_fn = keyframes[i + 1]
        if t0 <= dt <= t1:
            span = t1 - t0
            if span <= 1e-6:
                return pose_copy(p1)
            u = (dt - t0) / span
            e = ease_fn(u) if ease_fn is not None else ease_cubic_out(u)
            return lerp_pose(p0, p1, e)
    return pose_copy(keyframes[-1][1])


def eval_moon_clip(
    keyframes: List[Tuple[float, R6Pose, object]],
    dt: float,
    t_global: float = 0.0,
    seed: float = 0.0,
    breathing: float = 1.0,
    overlap: bool = True,
    head_lag: float = 0.028,
    arm_lag: float = 0.040,
) -> R6Pose:
    """
    Evaluate a Moon Animator Pro keyframe clip:
      - Torso/root/legs lead at `dt`; head follows (`head_lag`); arms/grip follow (`arm_lag`).
      - Living chest breathing during holds: subtle 0.008 volume/shoulder rise ONLY
        (ZERO continuous sinusoidal arm waving!).
    """
    p_base = _eval_track_v6(keyframes, dt)
    if overlap and len(keyframes) > 1 and dt > 0.004:
        p_head = _eval_track_v6(keyframes, max(0.0, dt - head_lag))
        p_arm = _eval_track_v6(keyframes, max(0.0, dt - arm_lag))
        d = {k: getattr(p_base, k) for k in _POSE_FIELDS}
        for k in _HEAD_FIELDS:
            d[k] = getattr(p_head, k)
        for k in _ARM_FIELDS:
            d[k] = getattr(p_arm, k)
        p = R6Pose(**d)
    else:
        p = pose_copy(p_base)

    # Subtle physiological chest breathing during holds (0.008 chest/shoulder rise, zero arm sine!)
    if breathing > 0.0:
        br = math.sin(t_global * 2.05 + seed)
        br_sh = math.sin(t_global * 2.05 - 0.42 + seed)
        p.squash += br * 0.008 * breathing
        p.tp += br * 0.45 * breathing
        p.hp -= br * 0.30 * breathing
        p.la_oy += br_sh * 0.008 * breathing
        p.ra_oy += br_sh * 0.008 * breathing

    return _sanitize_pose(p)


def add_moon_beat(
    kfs: List[Tuple[float, R6Pose, object]],
    t_hit: float,
    p_hold_from: R6Pose,
    p_target: R6Pose,
    antic_pose: Optional[R6Pose] = None,
    antic_s: float = 0.08,
    move_s: float = 0.14,
    ease_move=ease_back_out,
) -> None:
    """
    Append an authentic Moon Animator beat:
      Hold `p_hold_from` -> Anticipation (`antic_s`, quad_in) ->
      Fast Overshoot (`move_s`, back_out/expo_out) hitting `p_target` at `t_hit`.
    Automatically clamps timestamps to stay strictly monotonic after the last keyframe.
    """
    last_t = kfs[-1][0] if kfs else -1.0
    t_start = max(last_t + 1e-4, t_hit - move_s - antic_s)
    t_antic = max(t_start + 1e-4, t_hit - move_s)
    t_end = max(t_antic + 1e-4, t_hit)

    if antic_pose is None:
        antic_pose = pose_copy(
            p_hold_from,
            squash=max(-0.12, p_hold_from.squash - 0.045),
            tp=p_hold_from.tp + (4.5 if p_target.tp <= p_hold_from.tp else -3.5),
            ty=p_hold_from.ty - math.copysign(4.0, p_target.ty - p_hold_from.ty) if abs(p_target.ty - p_hold_from.ty) > 3.0 else p_hold_from.ty,
        )

    if t_start > last_t + 0.015:
        kfs.append((t_start, p_hold_from, ease_sine_in_out))
    kfs.append((t_antic, antic_pose, ease_quad_in))
    kfs.append((t_end, p_target, ease_move))


# ===========================================================================
# 2. SIGNATURE ASYMMETRIC CONTRAPPOSTO BASE POSES (100% SCARF & EYE CLEAR!)
# ===========================================================================
# Kiro: Near/left arm (-X) coolly on hip leaving chest & both eyes 100% open to camera;
# right arm (+X) splayed outward (`raz >= 22°`, outward `ray`, clear `ra_oz`) tapping outer fedora brim!
KIRO_BRIM_SWAGGER = R6Pose(
    dx=-0.11, tp=3.0, ty=16.0, tr=-5.5,
    hp=-3.0, hy=-14.0, hr=8.0,
    lax=22.0, lay=0.0, laz=-16.0,                           # Left hand stylishly on hip (clears eyes!)
    rax=-148.0, ray=10.0, raz=24.0, ra_oy=0.04, ra_oz=0.16, # Right hand touching outer fedora brim edge!
    llx=-10.0, lly=-10.0, llz=-5.0,
    rlx=12.0, rly=12.0, rlz=6.0,
)

KIRO_HIP_SWAGGER = R6Pose(
    dx=-0.12, tp=4.0, ty=18.0, tr=-6.0,
    hp=-3.0, hy=-15.0, hr=8.5,
    lax=22.0, lay=0.0, laz=-16.0,                           # Left hand rested on hip
    rax=-56.0, ray=8.0, raz=16.0, ra_oz=0.12,               # Right arm casual outward open gesture
    llx=-10.0, lly=-10.0, llz=-5.0,
    rlx=12.0, rly=12.0, rlz=6.0,
)

KIRO_SHOCK_RECOIL = R6Pose(
    dx=0.08, dz=-0.34, tp=-11.0, ty=-8.0, tr=5.0,
    hp=-8.0, hy=7.0, hr=-6.5,
    lax=-52.0, lay=-6.0, laz=-18.0, la_oz=0.12,             # Left arm lower defensive guard (asymmetric!)
    rax=-98.0, ray=8.0, raz=24.0, ra_oy=-0.02, ra_oz=0.16,  # Right arm flung outward-high (scarf/eye clear!)
    llx=-18.0, lly=-12.0, llz=-10.0,
    rlx=22.0, rly=12.0, rlz=10.0,
)

KIRO_SIDEEYE_SUS = R6Pose(
    dx=-0.12, tp=3.0, ty=-16.0, tr=-7.5,
    hp=2.0, hy=17.0, hr=8.0,
    lax=22.0, lay=0.0, laz=-16.0,                           # Left hand sassy on hip
    rax=-74.0, ray=10.0, raz=18.0, ra_oz=0.14,              # Right hand raised skeptically outward (0 scarf clip!)
    llx=-6.0, lly=-12.0, llz=-5.0,
    rlx=10.0, rly=10.0, rlz=6.0,
)

KIRO_CURIOUS_LEAN = R6Pose(
    dx=0.04, dz=0.10, tp=15.0, ty=11.0, tr=-4.5,
    hp=-9.0, hy=-9.0, hr=6.5,
    lax=18.0, lay=0.0, laz=-16.0,                           # Left arm counter-balanced back on hip
    rax=-66.0, ray=8.0, raz=16.0, ra_oz=0.14,               # Right arm leaning/reaching curiously toward prop
    llx=-16.0, lly=-8.0, llz=-6.0,
    rlx=16.0, rly=10.0, rlz=6.0,
)

KIRO_WIDE_COMBAT = R6Pose(
    dx=-0.12, tp=18.0, ty=26.0, tr=-5.0, squash=-0.05,
    hp=-14.0, hy=-22.0, hr=5.5,
    lax=-82.0, lay=-4.0, laz=-18.0, la_oz=0.18,             # Left hand extended holding glowing 150g Gomita
    rax=-36.0, ray=18.0, raz=24.0, ra_oz=0.08,              # Right arm coiled outward-back ready to snap
    llx=-26.0, lly=-14.0, llz=-15.0,
    rlx=24.0, rly=16.0, rlz=15.0,
)

KIRO_HERO_VICTORY = R6Pose(
    dx=-0.10, dz=0.26, tp=-6.5, ty=16.0, tr=-6.0,
    hp=-6.0, hy=-14.0, hr=8.0,
    lax=22.0, lay=0.0, laz=-18.0,                           # Left hand proudly planted on hip
    rax=-154.0, ray=8.0, raz=24.0, ra_oy=0.05, ra_oz=0.14,  # Right fist punching skyward outward
    llx=-12.0, lly=-12.0, llz=-8.0,
    rlx=14.0, rly=14.0, rlz=8.0,
)

# Beto: Chill contrapposto — left hand hooked cleanly on backpack strap (laz in [-16..-10]), right free!
BETO_STRAP_IDLE = R6Pose(
    dx=0.14, tp=3.0, ty=-12.0, tr=4.5,
    hp=-2.0, hy=10.0, hr=-6.0,
    lax=-52.0, lay=12.0, laz=-11.0, la_oy=0.02, la_oz=0.06, # Left thumb hooked on backpack strap (no torso/Kiro clip!)
    rax=-20.0, ray=4.0, raz=14.0,                           # Right arm relaxed / ready to gesture
    llx=-8.0, lly=-8.0, llz=-5.0,
    rlx=10.0, rly=10.0, rlz=5.0,
)

# Nube: Energetic asymmetric contrapposto — OUTER left arm (-X) expressive, INNER right arm (+X) tucked!
NUBE_CHEER_LEAN = R6Pose(
    dx=-0.26, dz=-0.18, tp=6.0, ty=12.0, tr=-5.5,
    hp=-4.0, hy=-10.0, hr=7.0,
    lax=-74.0, lay=-10.0, laz=-22.0, la_oz=0.08,            # Outer left arm cheerful gesture away from Kiro
    rax=18.0, ray=0.0, raz=12.0,                            # Inner right hand playfully on hip (0 Kiro stab!)
    llx=-10.0, lly=-10.0, llz=-5.0,
    rlx=12.0, rly=10.0, rlz=6.0,
)

# Dante: Regal arrogant one-hand Solar Sword stance (sword on right, left regal hip/gesture!)
DANTE_REGAL_SWORD = R6Pose(
    dx=0.16, tp=-9.0, ty=-20.0, tr=4.5,
    hp=-7.0, hy=17.0, hr=-6.0,
    lax=22.0, lay=0.0, laz=-16.0,                           # Left hand regally on hip
    rax=-132.0, ray=4.0, raz=22.0, ra_oz=0.08,              # Right hand hoisting Solar Sword over shoulder
    llx=-12.0, lly=-10.0, llz=-8.0,
    rlx=14.0, rly=12.0, rlz=8.0,
    gx=54.0, gz=-16.0,
)

# Rocco: Dignified guildmaster contrapposto (right holds mic_staff, left behind back!)
ROCCO_STATELY = R6Pose(
    dx=0.08, tp=2.0, ty=-10.0, tr=3.5,
    hp=3.0, hy=8.0, hr=5.5,
    lax=24.0, lay=-6.0, laz=-10.0,                          # Left arm neatly tucked behind back
    rax=-46.0, ray=4.0, raz=14.0, ra_oz=0.06,               # Right arm steadily holding mic_staff
    llx=-6.0, lly=-6.0, llz=-4.0,
    rlx=8.0, rly=8.0, rlz=4.0,
    gx=84.0,
)


def _fallback_idle(char_id: str) -> R6Pose:
    """Guaranteed asymmetric contrapposto idle for any character outside a block's main cast."""
    if char_id == "kiro":
        return pose_copy(KIRO_HIP_SWAGGER)
    if char_id == "dante":
        return pose_copy(DANTE_REGAL_SWORD)
    if char_id == "beto":
        return pose_copy(BETO_STRAP_IDLE)
    if char_id == "nube":
        return pose_copy(NUBE_CHEER_LEAN)
    if char_id == "rocco":
        return pose_copy(ROCCO_STATELY)
    return pose_copy(KIRO_HIP_SWAGGER)


# ===========================================================================
# 3. DISCRETE SPEAK_ACC SPEECH BEATS (ZERO CONTINUOUS ROBOTIC FLAPPING!)
# ===========================================================================
def apply_v6_speech_beats(
    p: R6Pose,
    char_id: str,
    dt: float,
    speak_en: float,
    speak_acc: float,
    seed: float = 0.0,
    scale: float = 1.0,
) -> R6Pose:
    """
    Moon Animator Pro direct-dialogue gesture accents driven by `speak_acc` & `speak_en`.
    - Never uses continuous sin(t) arm oscillation!
    - Uses discrete held phrase accents (0.06s antic -> 0.14s back_out hold) gated on `speak_en`,
      combined with crisp `speak_acc` syllable impulse punches on the character's FREE OUTER arm
      (preserving props & neighbor spacing: Dante accents left arm while holding sword in right;
       Beto gently lifts right Gomita palm; Nube accents OUTER left arm away from Kiro;
       Kiro & Rocco accent right arm while left stays contrapposto!).
    """
    if scale <= 0.0 or (speak_en < 0.05 and speak_acc < 0.02):
        return p

    en_gate = min(1.0, max(0.0, (speak_en - 0.05) * 2.4)) * scale
    acc_punch = min(1.0, max(0.0, speak_acc)) * scale

    # Discrete phrase-beat holds (1.05s hold windows, snappy 0.14s back_out step transitions!)
    beats = (
        ( 1.8, -3.0, -2.0,  2.5, -14.0,  7.0,  2.0),  # Crisp open emphasis
        ( 0.8,  2.5,  1.2, -2.2,  -6.0,  3.5, -2.0),  # Confident conversational beat
        ( 2.4, -2.0, -2.8,  1.8, -19.0,  9.5,  3.0),  # Strong point accent
        ( 0.4,  1.5,  0.5, -1.5,  -4.0,  2.0,  0.0),  # Crisp living hold
    )
    beat_len = 1.05
    shifted = max(0.0, dt + seed * 0.09)
    seg = int(shifted / beat_len)
    seg_t = shifted - seg * beat_len
    b_prev = beats[(seg - 1) % len(beats)]
    b_curr = beats[seg % len(beats)]
    if seg_t < 0.06:
        u = -0.08 * (seg_t / 0.06)
    else:
        u = ease_back_out(min(1.0, (seg_t - 0.06) / 0.14), s=1.35)
    vals = [b_prev[i] + (b_curr[i] - b_prev[i]) * u for i in range(7)]

    p.tp += vals[0] * en_gate * 0.55 + acc_punch * 2.2
    p.ty += vals[1] * en_gate * 0.45
    p.hp += vals[2] * en_gate * 0.55 - acc_punch * 3.8
    p.hr += vals[3] * en_gate * 0.50 + (acc_punch * 1.8 if (seg % 2 == 0) else -acc_punch * 1.8)

    if char_id == "dante":
        # Dante holds heavy Solar Sword in right hand -> punctuate dramatically with LEFT hand!
        p.lax += vals[4] * en_gate * 0.60 - acc_punch * 9.5
        p.laz -= vals[5] * en_gate * 0.45 + acc_punch * 3.5
        p.rax += vals[6] * en_gate * 0.25
    elif char_id == "nube":
        # Nube stands left of Kiro -> punctuate energetically with OUTER LEFT arm away from Kiro!
        p.lax += vals[4] * en_gate * 0.65 - acc_punch * 9.5
        p.laz -= vals[5] * en_gate * 0.50 + acc_punch * 3.5
        p.rax += vals[6] * en_gate * 0.20
    elif char_id == "beto":
        # Beto holds/tosses 150g Gomita in right hand -> crisp subtle wrist/arm lift + strap shoulder!
        p.rax += vals[4] * en_gate * 0.35 - acc_punch * 6.5
        p.raz += vals[5] * en_gate * 0.30
        p.la_oy += acc_punch * 0.025
    else:
        # Kiro & Rocco -> crisp asymmetric right-arm punctuation while left keeps contrapposto role!
        p.rax += vals[4] * en_gate * 0.60 - acc_punch * 9.5
        p.raz += vals[5] * en_gate * 0.50 + acc_punch * 3.5
        p.lax += vals[6] * en_gate * 0.20

    return _sanitize_pose(p)


# ===========================================================================
# 4. ALL 12 BLOCKS x 5 CHARACTERS — MOON ANIMATOR PRO CHOREOGRAPHY
# ===========================================================================
def _eval_v6_clip_core(
    bid: str,
    char_id: str,
    dt: float,
    dur: float,
    t: float,
    direct: bool,
    is_speaker: bool,
) -> R6Pose:
    dur = max(0.25, float(dur))
    dt = max(0.0, min(dur, float(dt)))
    t_mid = dur * 0.48
    seed = sum(ord(c) for c in char_id) * 0.37

    # -----------------------------------------------------------------------
    # B001: COLISEO HOOK (Kiro outer-brim swagger -> hip swagger -> 2-step recoil;
    #       Dante hovering one-hand Solar Sword stance; Beto strap brace; Nube alert stance)
    # -----------------------------------------------------------------------
    if bid == "B001":
        if char_id == "kiro":
            p_entry = pose_copy(KIRO_BRIM_SWAGGER, dz=-0.16, squash=-0.06, tp=8.0)
            p_crouch = pose_copy(KIRO_HIP_SWAGGER, tp=15.0, squash=-0.11, lax=10.0, rax=-28.0)
            p_pop = pose_copy(
                KIRO_SHOCK_RECOIL,
                dz=-0.36, h_oy=0.14, squash=0.09,
                lax=-60.0, lay=-6.0, laz=-18.0, la_oz=0.12,
                rax=-108.0, ray=8.0, raz=24.0, ra_oy=-0.02, ra_oz=0.16,
            )
            p_settle = pose_copy(
                KIRO_SHOCK_RECOIL,
                tp=-8.0, lax=-48.0, lay=-4.0, laz=-16.0, la_oz=0.10,
                rax=-92.0, ray=8.0, raz=22.0, ra_oy=-0.02, ra_oz=0.14, hr=-7.0,
            )
            kfs = [(0.00, p_entry, ease_linear)]
            add_moon_beat(kfs, 0.24, p_entry, KIRO_BRIM_SWAGGER, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, min(t_mid - 0.50, 2.65), KIRO_BRIM_SWAGGER, KIRO_HIP_SWAGGER, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.14, KIRO_HIP_SWAGGER, p_pop, antic_pose=p_crouch, antic_s=0.08, move_s=0.14, ease_move=ease_expo_out)
            kfs.append((t_mid + 0.56, KIRO_SHOCK_RECOIL, ease_back_out))
            kfs.append((dur, p_settle, ease_sine_in_out))
            pose = eval_moon_clip(kfs, dt, t, seed)
            if t_mid <= dt <= t_mid + 0.56:
                pose = apply_r6_step_walk(pose, (dt - t_mid) / 0.56, num_steps=2, amp=0.88, arm_swing=0.20)
            return pose

        elif char_id == "dante":
            hover = math.sin(t * 2.5) * 0.14
            p_h0 = R6Pose(
                dx=0.16, air_y=1.18, tp=-8.0, ty=-18.0, tr=4.0,
                hp=7.0, hy=16.0, hr=-5.5,
                lax=-18.0, lay=4.0, laz=-20.0,
                rax=-78.0, ray=4.0, raz=26.0, ra_oz=0.08,
                llx=16.0, llz=-8.0, rlx=28.0, rlz=8.0,
                gx=64.0, gz=-14.0,
            )
            p_h1 = R6Pose(
                dx=0.18, air_y=1.38, tp=-11.0, ty=-24.0, tr=5.0,
                hp=10.0, hy=20.0, hr=-6.5,
                lax=18.0, lay=0.0, laz=-18.0,
                rax=-150.0, ray=4.0, raz=24.0, ra_oz=0.08,
                llx=18.0, llz=-10.0, rlx=32.0, rlz=10.0,
                gx=46.0, gz=-20.0,
            )
            p_h2 = pose_copy(p_h1, air_y=1.46, tp=-13.0, ty=-20.0, lax=-32.0, laz=-22.0, rax=-158.0, gx=42.0)
            kfs = [(0.00, p_h0, ease_linear)]
            add_moon_beat(kfs, 0.44, p_h0, p_h1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.22, p_h1, p_h2, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_h2, ease_sine_in_out))
            pose = eval_moon_clip(kfs, dt, t, seed, breathing=0.45)
            pose.air_y += hover
            return pose

        elif char_id == "beto":
            # In Coliseo, Beto is at (-5.8, 0.14, 0.9) behind-left of Kiro (-2.3) -> keep right arm compact!
            p_b0 = pose_copy(
                BETO_STRAP_IDLE,
                dx=-0.34, dz=-0.16, tp=10.0, ty=12.0, tr=-5.0, hp=-6.0, hy=-10.0, hr=6.0,
                lax=-54.0, lay=10.0, laz=-12.0,
                rax=-22.0, ray=2.0, raz=14.0,
            )
            p_b1 = pose_copy(p_b0, dz=-0.34, tp=-7.0, ty=14.0, lax=-102.0, lay=-4.0, laz=-18.0, rax=-56.0, raz=14.0, h_oy=0.06)
            p_b2 = pose_copy(p_b1, tp=-4.0, h_oy=0.0, lax=-88.0, rax=-42.0)
            kfs = [(0.00, p_b0, ease_linear)]
            add_moon_beat(kfs, 0.38, p_b0, p_b1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.18, p_b1, p_b2, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_b2, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.20, dz=-0.10, tp=12.0, ty=-12.0, tr=5.0, hp=-6.0, hy=10.0, hr=-6.5, lax=-82.0, laz=-22.0, rax=18.0, raz=12.0)
            p_n1 = pose_copy(p_n0, dz=-0.30, tp=-9.0, ty=-14.0, lax=-106.0, laz=-26.0, rax=-34.0, raz=14.0, h_oy=0.07)
            p_n2 = pose_copy(p_n1, tp=-5.0, h_oy=0.0, lax=-88.0, rax=16.0, raz=12.0)
            kfs = [(0.00, p_n0, ease_linear)]
            add_moon_beat(kfs, 0.42, p_n0, p_n1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.22, p_n1, p_n2, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_n2, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B002: DANTE BOAST + EXPLOSIVE DIAGONAL SOLAR CLEAVE AT dt = 0.68s!
    # -----------------------------------------------------------------------
    elif bid == "B002":
        if char_id == "dante":
            p_wind0 = R6Pose(
                dx=0.20, dz=-0.20, tp=10.0, ty=38.0, tr=-6.0, squash=-0.08,
                hp=-6.0, hy=-34.0, hr=5.0,
                lax=-52.0, lay=8.0, laz=-18.0,
                rax=-146.0, ray=12.0, raz=30.0, ra_oz=0.08,
                llx=-22.0, llz=-10.0, rlx=20.0, rlz=10.0,
                gx=42.0, gy=-18.0,
            )
            p_wind_peak = R6Pose(
                dx=0.18, dz=-0.26, tp=15.0, ty=46.0, tr=-8.0, squash=-0.11,
                hp=-8.0, hy=-40.0, hr=6.0,
                lax=-60.0, lay=8.0, laz=-20.0,
                rax=-156.0, ray=14.0, raz=34.0, ra_oz=0.08,
                llx=-26.0, llz=-12.0, rlx=24.0, rlz=12.0,
                gx=34.0, gy=-22.0,
            )
            # EXACT SYNC: Diagonal Solar Cleave hits at dt = 0.68s (expo_out + torso follow-through!)
            p_cleave = R6Pose(
                dx=0.28, dz=0.38, tp=17.0, ty=-38.0, tr=9.0, squash=0.10,
                hp=-10.0, hy=34.0, hr=-7.0,
                lax=34.0, lay=-8.0, laz=-22.0,
                rax=-38.0, ray=30.0, raz=12.0, ra_oz=0.18,
                llx=-28.0, lly=-14.0, llz=-12.0, rlx=26.0, rly=12.0, rlz=12.0,
                gx=116.0, gy=26.0, gz=-28.0,
            )
            p_follow = pose_copy(p_cleave, dz=0.40, ty=-42.0, tr=10.0, squash=-0.03, rax=-28.0, gx=122.0)
            p_boast = pose_copy(DANTE_REGAL_SWORD, dx=0.24, dz=0.28)
            p_chest_brag = pose_copy(
                p_boast, tp=-12.0, ty=-24.0, tr=5.5, hr=-7.5,
                lax=-74.0, lay=12.0, laz=-12.0, la_oz=0.10,
                rax=-136.0, ray=6.0, raz=24.0, gx=52.0,
            )
            p_mock_pt = R6Pose(
                dx=0.28, dz=0.34, tp=8.0, ty=-22.0, tr=-5.0,
                hp=-5.0, hy=20.0, hr=6.0,
                lax=-88.0, lay=6.0, laz=-14.0, la_oz=0.16,
                rax=-142.0, ray=6.0, raz=26.0, ra_oz=0.08,
                llx=-16.0, lly=-10.0, llz=-10.0, rlx=16.0, rly=10.0, rlz=10.0,
                gx=48.0, gz=-16.0,
            )
            kfs = [
                (0.00, p_wind0, ease_linear),
                (0.46, p_wind_peak, ease_quad_in),
                (0.68, p_cleave, ease_expo_out),
                (0.88, p_follow, ease_quad_out),
            ]
            add_moon_beat(kfs, 1.48, p_follow, p_boast, antic_s=0.08, move_s=0.16, ease_move=ease_back_out)
            add_moon_beat(kfs, 3.25, p_boast, p_chest_brag, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, 6.72, p_chest_brag, p_mock_pt, antic_s=0.08, move_s=0.14, ease_move=ease_back_hard)
            add_moon_beat(kfs, max(8.6, dur - 0.8), p_mock_pt, p_boast, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_boast, ease_sine_in_out))
            use_ov = not (0.58 <= dt <= 0.84)
            return eval_moon_clip(kfs, dt, t, seed, overlap=use_ov)

        elif char_id == "kiro":
            p_start = pose_copy(KIRO_SHOCK_RECOIL, dx=0.10, dz=-0.26)
            p_flinch = pose_copy(
                KIRO_SHOCK_RECOIL,
                dx=0.06, dz=-0.34, tp=-14.0, squash=0.06,
                lax=-52.0, lay=-6.0, laz=-18.0, la_oz=0.12,
                rax=-104.0, ray=8.0, raz=24.0, ra_oy=-0.02, ra_oz=0.16, h_oy=0.08,
            )
            p_guard = pose_copy(
                KIRO_SHOCK_RECOIL,
                dx=0.04, dz=-0.24, tp=-6.0,
                lax=-42.0, lay=-4.0, laz=-16.0, la_oz=0.10,
                rax=-88.0, ray=8.0, raz=22.0, ra_oy=-0.02, ra_oz=0.14, h_oy=0.0,
            )
            p_sus_end = pose_copy(KIRO_SIDEEYE_SUS, tr=-8.5, hy=18.0, hr=9.0)
            kfs = [(0.00, p_start, ease_linear)]
            add_moon_beat(kfs, 0.76, p_start, p_flinch, antic_s=0.06, move_s=0.10, ease_move=ease_expo_out)
            add_moon_beat(kfs, 1.45, p_flinch, p_guard, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.16, p_guard, KIRO_SIDEEYE_SUS, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_sus_end, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "beto":
            # Positioned behind-left of Kiro in Coliseo -> shift subtly left/back & keep inner right arm compact!
            p_b0 = pose_copy(
                BETO_STRAP_IDLE,
                dx=-0.42, dz=-0.38, tp=8.0, ty=10.0, tr=-5.0, hr=6.0,
                lax=-62.0, lay=10.0, laz=-12.0,
                rax=-22.0, ray=2.0, raz=12.0,
            )
            p_b_flinch = pose_copy(p_b0, dz=-0.52, tp=-8.0, lax=-106.0, lay=-4.0, laz=-18.0, rax=-44.0, raz=14.0, h_oy=0.06)
            p_b_uneasy = pose_copy(p_b0, dz=-0.38, tp=6.0, lax=-54.0, rax=-18.0, raz=12.0, h_oy=0.0)
            kfs = [(0.00, p_b0, ease_linear)]
            add_moon_beat(kfs, 0.78, p_b0, p_b_flinch, antic_s=0.06, move_s=0.10, ease_move=ease_expo_out)
            add_moon_beat(kfs, 1.65, p_b_flinch, p_b_uneasy, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_b_uneasy, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.24, tp=10.0, ty=-12.0, tr=5.0, hr=-6.5, lax=-82.0, laz=-22.0, rax=18.0, raz=12.0)
            p_n_glare = pose_copy(NUBE_CHEER_LEAN, dx=-0.26, tp=6.0, ty=-14.0, tr=6.0, hr=-7.5, lax=-56.0, laz=-20.0, rax=20.0, raz=12.0)
            kfs = [(0.00, p_n0, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.14, p_n0, p_n_glare, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_n_glare, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B003: GUILD HALL — ABILITY INSPECT -> DROP TO KNEES (llx=+78, rlx=+78)!
    # -----------------------------------------------------------------------
    elif bid == "B003":
        if char_id == "kiro":
            p_palm = R6Pose(
                dx=-0.16, tp=9.0, ty=12.0, tr=-5.0,
                hp=16.0, hy=-9.0, hr=7.0,
                lax=18.0, lay=0.0, laz=-14.0,                       # Left hand slumped on hip
                rax=-76.0, ray=6.0, raz=16.0, ra_oz=0.14,           # Right hand staring glumly at Rank F palm
                llx=-6.0, lly=-8.0, llz=-4.0,
                rlx=8.0, rly=8.0, rlz=4.0,
            )
            p_sigh = R6Pose(
                dx=-0.14, tp=18.0, ty=6.0, tr=-5.0, squash=-0.08,
                hp=22.0, hy=-5.0, hr=-6.5,
                lax=20.0, lay=0.0, laz=-12.0, la_oy=-0.05,
                rax=-26.0, ray=4.0, raz=14.0, ra_oy=-0.05, ra_oz=0.06,
                llx=12.0, llz=-6.0, rlx=14.0, rlz=6.0,
            )
            # CRITICAL PHYSICS SIGN: POSITIVE llx=+78, rlx=+78 bends legs BACKWARD behind knees on floor!
            # Both arms splayed outward cleanly so chibi crying face & waterfall tears are 100% framed (0 scarf clip!).
            p_kneel_a = R6Pose(
                dx=-0.18, tp=-6.0, ty=8.0, tr=-5.5, squash=-0.06,
                hp=-18.0, hy=-6.0, hr=-8.0,
                lax=-132.0, lay=-8.0, laz=-24.0, la_oy=0.04, la_oz=0.16,
                rax=-88.0, ray=8.0, raz=22.0, ra_oy=0.02, ra_oz=0.16,
                llx=78.0, lly=-8.0, llz=-10.0,
                rlx=78.0, rly=8.0, rlz=10.0,
            )
            p_kneel_b = pose_copy(
                p_kneel_a,
                dx=-0.08, tp=5.0, tr=6.0, hp=-12.0, hr=7.5, squash=-0.09,
                lax=-118.0, lay=-8.0, laz=-24.0,
                rax=-68.0, ray=8.0, raz=18.0,
            )
            kfs = [(0.00, pose_copy(p_palm, tp=2.0), ease_linear)]
            add_moon_beat(kfs, 0.28, pose_copy(p_palm, tp=2.0), p_palm, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid - 0.34, p_palm, p_sigh, antic_s=0.08, move_s=0.18, ease_move=ease_quad_out)
            # Crisp anime kneel-drop hitting +78 deg right at t_mid (p=0.48)!
            kfs.append((t_mid - 0.14, pose_copy(p_sigh, squash=-0.11, llx=26.0, rlx=26.0), ease_quad_in))
            kfs.append((t_mid + 0.04, p_kneel_a, ease_bounce_out))
            add_moon_beat(kfs, t_mid + 1.15, p_kneel_a, p_kneel_b, antic_pose=pose_copy(p_kneel_a, squash=-0.10), antic_s=0.08, move_s=0.16, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 2.35, p_kneel_b, p_kneel_a, antic_pose=pose_copy(p_kneel_b, squash=-0.10), antic_s=0.08, move_s=0.16, ease_move=ease_back_out)
            add_moon_beat(kfs, min(dur - 0.25, t_mid + 3.45), p_kneel_a, p_kneel_b, antic_pose=pose_copy(p_kneel_a, squash=-0.10), antic_s=0.08, move_s=0.16, ease_move=ease_back_out)
            kfs.append((dur, p_kneel_b, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "dante":
            # Positioned right of Kiro -> shift slightly outward-right (+dx) so pointing gesture never touches Kiro!
            p_pt = R6Pose(
                dx=0.46, dz=-0.26, tp=14.0, ty=-18.0, tr=5.0,
                hp=-11.0, hy=16.0, hr=-6.5,
                lax=-82.0, lay=8.0, laz=-14.0, la_oz=0.08,
                rax=-34.0, ray=4.0, raz=22.0,
                llx=-14.0, lly=-10.0, llz=-8.0,
                rlx=16.0, rly=10.0, rlz=8.0, gx=78.0,
            )
            p_slap = pose_copy(p_pt, tp=24.0, squash=-0.08, hp=-16.0, hr=-8.0, lax=-94.0, rax=-54.0)
            kfs = [(0.00, pose_copy(p_pt, tp=4.0), ease_linear)]
            add_moon_beat(kfs, 0.34, pose_copy(p_pt, tp=4.0), p_pt, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid - 0.15, p_pt, p_slap, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.90, p_slap, p_pt, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 1.95, p_pt, p_slap, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, min(dur - 0.20, t_mid + 3.05), p_slap, p_pt, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_pt, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "rocco":
            p_r1 = pose_copy(ROCCO_STATELY)
            p_r2 = pose_copy(ROCCO_STATELY, dx=-0.08, tp=4.0, ty=-14.0, tr=4.5, hp=5.0, hy=10.0, hr=6.5, lax=-68.0, lay=10.0, laz=-14.0, rax=-42.0)
            kfs = [(0.00, p_r1, ease_linear)]
            add_moon_beat(kfs, t_mid - 0.40, p_r1, p_r2, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur - 0.80, p_r2, p_r1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_r1, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B004: HARBOR CAFÉ — KIRO 2-STEP WALK-IN -> SIDE-EYE (0 SCARF CLIP!) -> CURIOUS LEAN;
    #       BETO BACKPACK REACH -> WHIPS OUT GLOWING 150g GOMITA!
    # -----------------------------------------------------------------------
    elif bid == "B004":
        if char_id == "kiro":
            p_walk0 = pose_copy(
                KIRO_SIDEEYE_SUS,
                dz=-0.92, dx=-0.24, ty=6.0, tr=-3.0, hr=5.0,
                lax=14.0, lay=0.0, laz=-14.0, la_oz=0.0,
                rax=-58.0, ray=8.0, raz=16.0, ra_oz=0.12,
            )
            p_walk1 = pose_copy(KIRO_SIDEEYE_SUS, dz=0.0)
            p_cur_end = pose_copy(KIRO_CURIOUS_LEAN, dz=0.28, tp=17.0, hr=7.5)
            kfs = [
                (0.00, p_walk0, ease_linear),
                (1.12, p_walk1, ease_quint_out),
            ]
            add_moon_beat(kfs, max(t_mid + 0.35, 3.85), p_walk1, KIRO_CURIOUS_LEAN, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_cur_end, ease_sine_in_out))
            pose = eval_moon_clip(kfs, dt, t, seed)
            if 0.0 < dt < 1.12:
                pose = apply_r6_step_walk(pose, dt / 1.12, num_steps=2, amp=0.84, arm_swing=0.45)
            return pose

        elif char_id == "beto":
            p_idle = pose_copy(BETO_STRAP_IDLE, dx=0.46, dz=-0.10)
            p_reach = R6Pose(
                dx=0.36, dz=-0.06, tp=8.0, ty=-26.0, tr=5.0,
                hp=-4.0, hy=22.0, hr=-6.0,
                lax=-50.0, lay=12.0, laz=-11.0, la_oz=0.06,
                rax=48.0, ray=-12.0, raz=22.0,
                llx=-8.0, lly=-8.0, llz=-5.0, rlx=10.0, rly=10.0, rlz=5.0,
            )
            p_present = R6Pose(
                dx=0.34, dz=0.00, tp=-5.5, ty=16.0, tr=-5.0,
                hp=-4.0, hy=-13.0, hr=7.0,
                lax=-52.0, lay=12.0, laz=-11.0, la_oy=0.02, la_oz=0.06,
                rax=-88.0, ray=-8.0, raz=18.0, ra_oz=0.18,
                llx=-12.0, lly=-8.0, llz=-6.0, rlx=14.0, rly=10.0, rlz=6.0,
            )
            kfs = [(0.00, p_idle, ease_linear)]
            add_moon_beat(kfs, max(1.6, t_mid - 0.50), p_idle, p_reach, antic_s=0.08, move_s=0.16, ease_move=ease_cubic_out)
            add_moon_beat(kfs, max(2.8, t_mid + 0.35), p_reach, p_present, antic_s=0.08, move_s=0.14, ease_move=ease_back_hard)
            kfs.append((dur, pose_copy(p_present, rax=-84.0, hr=8.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            # Positioned left of Kiro at (-5.15 vs -2.45) -> outer left arm gestures, inner right tucked!
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.34, dz=-0.28)
            p_n1 = pose_copy(p_n0, tp=12.0, ty=14.0, tr=-6.0, hr=8.0, lax=-92.0, lay=-10.0, laz=-24.0, rax=20.0, raz=12.0)
            kfs = [(0.00, p_n0, ease_linear)]
            add_moon_beat(kfs, max(2.9, t_mid + 0.45), p_n0, p_n1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, pose_copy(p_n1, tp=9.0, lax=-82.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B005: BETO PARABOLIC 150g GOMITA TOSS (`prop_oy`); KIRO EUREKA HOP!
    # -----------------------------------------------------------------------
    elif bid == "B005":
        if char_id == "beto":
            p_hold = R6Pose(
                dx=0.34, dz=0.00, tp=-4.0, ty=15.0, tr=-4.5,
                hp=-4.0, hy=-12.0, hr=6.5,
                lax=-52.0, lay=12.0, laz=-11.0, la_oy=0.02, la_oz=0.06, # Left thumb on backpack strap
                rax=-86.0, ray=-8.0, raz=18.0, ra_oz=0.16,              # Right palm cradling 150g Gomita
                llx=-10.0, lly=-8.0, llz=-6.0, rlx=12.0, rly=10.0, rlz=6.0,
                prop_oy=0.0,
            )
            p_dip = pose_copy(p_hold, tp=8.0, squash=-0.07, rax=-70.0, prop_oy=0.0)
            p_peak1 = pose_copy(p_hold, tp=-7.0, squash=0.06, hp=-12.0, hr=8.0, rax=-96.0, prop_oy=0.62)
            p_catch = pose_copy(p_hold, tp=6.0, squash=-0.08, hp=-3.0, rax=-76.0, prop_oy=0.0)
            p_peak2 = pose_copy(p_peak1, prop_oy=0.72, rax=-100.0)

            t_toss1 = dur * 0.30
            t_toss2 = dur * 0.74
            kfs = [
                (0.00, p_hold, ease_linear),
                (t_toss1 - 0.10, p_hold, ease_sine_in_out),
                (t_toss1, p_dip, ease_quad_in),
                (t_toss1 + 0.28, p_peak1, ease_quad_out),
                (t_toss1 + 0.56, p_catch, ease_quad_in),
                (t_toss1 + 0.74, p_hold, ease_back_out),
                (t_toss2 - 0.10, p_hold, ease_sine_in_out),
                (t_toss2, p_dip, ease_quad_in),
                (t_toss2 + 0.28, p_peak2, ease_quad_out),
                (t_toss2 + 0.56, p_catch, ease_quad_in),
                (min(dur - 0.05, t_toss2 + 0.74), p_hold, ease_back_out),
                (dur, p_hold, ease_sine_in_out),
            ]
            pose = eval_moon_clip(kfs, dt, t, seed, overlap=False)
            pose.prop_oy = max(0.0, pose.prop_oy)
            return pose

        elif char_id == "kiro":
            p_crouch = R6Pose(
                dx=-0.08, tp=20.0, ty=10.0, tr=-4.0, squash=-0.12,
                hp=-8.0, hy=-8.0, hr=5.0,
                lax=16.0, lay=0.0, laz=-16.0,
                rax=-44.0, ray=6.0, raz=16.0, ra_oz=0.10,
                llx=-24.0, lly=-8.0, llz=-10.0, rlx=22.0, rly=8.0, rlz=10.0,
            )
            p_apex = R6Pose(
                dx=-0.10, air_y=0.92, tp=-10.0, ty=16.0, tr=-6.5, squash=0.13,
                hp=-11.0, hy=-13.0, hr=8.5,
                lax=-74.0, lay=-6.0, laz=-22.0, la_oz=0.14,
                rax=-164.0, ray=8.0, raz=24.0, ra_oy=0.06, ra_oz=0.14,
                llx=-44.0, lly=-10.0, llz=-12.0, rlx=28.0, rly=10.0, rlz=12.0,
            )
            p_land = R6Pose(
                dx=-0.10, air_y=0.0, tp=15.0, ty=14.0, tr=-4.5, squash=-0.11,
                hp=-6.0, hy=-11.0, hr=6.5,
                lax=14.0, lay=0.0, laz=-18.0,
                rax=-138.0, ray=8.0, raz=24.0, ra_oz=0.14,
                llx=-22.0, lly=-10.0, llz=-10.0, rlx=20.0, rly=10.0, rlz=10.0,
            )
            p_settle = R6Pose(
                dx=-0.10, tp=-5.0, ty=16.0, tr=-5.5, squash=0.0,
                hp=-6.0, hy=-13.0, hr=7.5,
                lax=22.0, lay=0.0, laz=-18.0,
                rax=-150.0, ray=8.0, raz=24.0, ra_oy=0.05, ra_oz=0.14,
                llx=-10.0, lly=-8.0, llz=-6.0, rlx=12.0, rly=10.0, rlz=6.0,
            )
            tj = t_mid + 0.08
            kfs = [
                (0.00, KIRO_CURIOUS_LEAN, ease_linear),
                (tj - 0.08, KIRO_CURIOUS_LEAN, ease_sine_in_out),
                (tj, p_crouch, ease_quad_in),
                (tj + 0.26, p_apex, ease_quad_out),
                (tj + 0.52, p_land, ease_quad_in),
                (tj + 0.68, p_settle, ease_back_out),
                (dur, pose_copy(p_settle, rax=-144.0), ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            # Staggered cheer hop using OUTER left arm away from Kiro!
            tj = t_mid + 0.26
            p_n_base = pose_copy(NUBE_CHEER_LEAN, dx=-0.34, dz=-0.28)
            p_n_cr = pose_copy(p_n_base, tp=15.0, squash=-0.09, lax=-42.0, laz=-18.0, rax=14.0, raz=12.0, llx=-18.0, rlx=16.0)
            p_n_up = pose_copy(p_n_base, air_y=0.58, tp=-9.0, tr=-6.5, squash=0.10, hr=8.5, lax=-160.0, laz=-26.0, rax=-52.0, raz=14.0, llx=-28.0, rlx=22.0)
            p_n_ld = pose_copy(p_n_base, air_y=0.0, tp=9.0, squash=-0.08, lax=-132.0, laz=-24.0, rax=18.0, raz=12.0)
            p_n_end = pose_copy(p_n_base, tp=-3.0, lax=-138.0, laz=-24.0, rax=20.0, raz=12.0)
            kfs = [
                (0.00, p_n_base, ease_linear),
                (tj - 0.08, p_n_base, ease_sine_in_out),
                (tj, p_n_cr, ease_quad_in),
                (tj + 0.24, p_n_up, ease_quad_out),
                (tj + 0.48, p_n_ld, ease_quad_in),
                (tj + 0.64, p_n_end, ease_back_out),
                (dur, p_n_end, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B006: COLISEO LOCK-IN — DANTE LEAPING OVERHEAD CHARGE; KIRO LOW COMBAT STANCE!
    # -----------------------------------------------------------------------
    elif bid == "B006":
        if char_id == "kiro":
            p_drop_in = pose_copy(KIRO_WIDE_COMBAT, dz=-0.26, tp=6.0, squash=0.0)
            p_antic = pose_copy(KIRO_WIDE_COMBAT, tp=24.0, squash=-0.10)
            p_lock = pose_copy(
                KIRO_WIDE_COMBAT,
                dz=0.14, ty=32.0, tr=-6.0, hr=7.0,
                lax=-84.0, lay=-4.0, laz=-20.0, la_oz=0.20,
                rax=-56.0, ray=22.0, raz=20.0, ra_oz=0.12,
            )
            kfs = [(0.00, p_drop_in, ease_linear)]
            add_moon_beat(kfs, 0.34, p_drop_in, KIRO_WIDE_COMBAT, antic_pose=p_antic, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, t_mid + 0.10, KIRO_WIDE_COMBAT, p_lock, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_lock, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "dante":
            p_ready = R6Pose(
                dx=0.18, tp=14.0, ty=-20.0, tr=4.5,
                hp=-8.0, hy=16.0, hr=-6.0,
                lax=-54.0, lay=8.0, laz=-20.0,
                rax=-128.0, ray=6.0, raz=26.0, ra_oz=0.08,
                llx=-20.0, lly=-10.0, llz=-10.0, rlx=20.0, rly=10.0, rlz=10.0,
                gx=56.0,
            )
            p_crouch = R6Pose(
                dx=0.16, tp=28.0, ty=-12.0, tr=3.0, squash=-0.13,
                hp=-16.0, hy=10.0, hr=-4.5,
                lax=-36.0, lay=4.0, laz=-22.0,
                rax=-82.0, ray=6.0, raz=28.0, ra_oz=0.08,
                llx=-34.0, llz=-14.0, rlx=30.0, rlz=14.0,
                gx=72.0,
            )
            p_aerial = R6Pose(
                dx=0.18, dz=0.58, air_y=2.50, tp=-16.0, ty=-18.0, tr=6.0, squash=0.12,
                hp=16.0, hy=14.0, hr=-6.5,
                lax=-92.0, lay=10.0, laz=-28.0,
                rax=-168.0, ray=6.0, raz=16.0, ra_oy=0.08, ra_oz=0.08,
                llx=24.0, llz=-10.0, rlx=-34.0, rlz=10.0,
                gx=32.0, gy=0.0,
            )
            p_aerial_end = pose_copy(p_aerial, dz=0.72, air_y=2.25, tp=-10.0, squash=0.04)
            kfs = [
                (0.00, p_ready, ease_linear),
                (t_mid - 0.16, p_ready, ease_sine_in_out),
                (t_mid + 0.04, p_crouch, ease_quad_in),
                (t_mid + 0.62, p_aerial, ease_expo_out),
                (dur, p_aerial_end, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed, breathing=0.35)

        elif char_id == "beto":
            p_b0 = pose_copy(BETO_STRAP_IDLE, dx=-0.34, dz=-0.24, tp=14.0, ty=14.0, tr=-5.0, hr=6.5, lax=-54.0, laz=-12.0, rax=-24.0, raz=14.0, llx=-18.0, rlx=18.0)
            p_b1 = pose_copy(p_b0, tp=18.0, ty=18.0, lax=-62.0, rax=-18.0, raz=16.0, llx=-22.0, rlx=22.0)
            kfs = [(0.00, p_b0, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.25, p_b0, p_b1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_b1, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.22, tp=14.0, ty=-14.0, tr=5.0, hr=-7.0, lax=-90.0, laz=-22.0, rax=16.0, raz=12.0, llx=-18.0, rlx=18.0)
            p_n1 = pose_copy(p_n0, tp=18.0, ty=-18.0, lax=-104.0, laz=-24.0, rax=20.0, raz=12.0, llx=-22.0, rlx=22.0)
            kfs = [(0.00, p_n0, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.25, p_n0, p_n1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_n1, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B007: POCKET SWAP SNAP — EXACT SHARP RIGHT FINGER SNAP AT dt = dur * 0.42!
    # -----------------------------------------------------------------------
    elif bid == "B007":
        t_snap = dur * 0.42
        if char_id == "kiro":
            p_coil = R6Pose(
                dx=-0.10, dz=0.12, tp=20.0, ty=36.0, tr=-6.0, squash=-0.10,
                hp=-12.0, hy=-30.0, hr=5.5,
                lax=-68.0, lay=-4.0, laz=-18.0, la_oz=0.16,
                rax=-78.0, ray=44.0, raz=22.0, ra_oz=0.14,  # Coiled outward-right, zero scarf clip!
                llx=-26.0, lly=-12.0, llz=-12.0, rlx=24.0, rly=12.0, rlz=12.0,
            )
            # Razor-sharp right finger snap extension EXACTLY at dt = dur * 0.42!
            p_snap = R6Pose(
                dx=0.04, dz=0.86, tp=8.0, ty=-26.0, tr=-6.0, squash=0.10,
                hp=-6.0, hy=24.0, hr=7.0,
                lax=28.0, lay=-8.0, laz=-22.0,
                rax=-98.0, ray=4.0, raz=22.0, ra_oz=0.24,   # Splayed >=22° outward, clear of scarf & eyes!
                llx=-30.0, lly=-12.0, llz=-12.0, rlx=28.0, rly=12.0, rlz=12.0,
            )
            p_smug = pose_copy(
                p_snap,
                tp=3.0, squash=0.0, tr=-7.5, hr=9.0,
                lax=22.0, rax=-92.0, ray=6.0, raz=22.0, ra_oz=0.20,
            )
            kfs = [
                (0.00, KIRO_WIDE_COMBAT, ease_linear),
                (max(0.08, t_snap - 0.16), pose_copy(KIRO_WIDE_COMBAT, dz=0.06, ty=30.0), ease_sine_in_out),
                (max(0.16, t_snap - 0.08), p_coil, ease_quad_in),
                (t_snap, p_snap, ease_expo_out),
                (min(dur - 0.05, t_snap + 0.34), p_smug, ease_back_hard),
                (dur, p_smug, ease_sine_in_out),
            ]
            pose = eval_moon_clip(kfs, dt, t, seed, overlap=False)
            if t_snap - 0.14 <= dt <= t_snap + 0.18:
                pose = apply_r6_step_walk(pose, (dt - (t_snap - 0.14)) / 0.32, num_steps=1, amp=1.02, arm_swing=0.0)
            return pose

        elif char_id == "dante":
            p_dive = R6Pose(
                dx=0.38, dz=0.46, air_y=2.22, tp=18.0, ty=-12.0, tr=5.0,
                hp=12.0, hy=10.0, hr=-5.5,
                lax=-88.0, lay=10.0, laz=-24.0,
                rax=-158.0, ray=6.0, raz=14.0, ra_oz=0.08,
                llx=24.0, rlx=-28.0, gx=46.0,
            )
            p_hitstop = R6Pose(
                dx=0.34, dz=0.36, air_y=1.48, tp=-24.0, ty=14.0, tr=10.0, squash=0.09,
                hp=14.0, hy=-12.0, hr=-8.0, h_oy=0.13,
                lax=-134.0, lay=-8.0, laz=-28.0,
                rax=-74.0, ray=12.0, raz=22.0, ra_oz=0.08,
                llx=-28.0, llz=-16.0, rlx=34.0, rlz=16.0, gx=86.0,
            )
            kfs = [
                (0.00, p_dive, ease_linear),
                (t_snap, pose_copy(p_dive, air_y=1.76, tp=24.0), ease_quad_in),
                (min(dur - 0.12, t_snap + 0.24), p_hitstop, ease_elastic_out),
                (dur, pose_copy(p_hitstop, air_y=1.15, tp=-12.0, h_oy=0.0), ease_quad_in),
            ]
            return eval_moon_clip(kfs, dt, t, seed, breathing=0.25, overlap=False)

        elif char_id == "beto":
            p_b0 = pose_copy(BETO_STRAP_IDLE, dx=-0.34, dz=-0.24, tp=12.0, ty=14.0, tr=-5.0, hr=6.0, lax=-54.0, laz=-12.0, rax=-24.0, raz=14.0)
            p_b_hype = pose_copy(p_b0, air_y=0.40, tp=-8.0, squash=0.09, lax=-148.0, laz=-18.0, rax=-46.0, raz=14.0, llx=-20.0, rlx=16.0)
            p_b_end = pose_copy(p_b0, air_y=0.0, tp=-4.0, lax=-132.0, laz=-18.0, rax=-30.0, raz=14.0)
            kfs = [(0.00, p_b0, ease_linear)]
            add_moon_beat(kfs, t_snap + 0.20, p_b0, p_b_hype, antic_s=0.06, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_b_end, ease_bounce_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.24, tp=12.0, ty=-14.0, tr=5.0, hr=-6.5, lax=-82.0, laz=-22.0, rax=18.0, raz=12.0)
            p_n_hype = pose_copy(p_n0, air_y=0.48, tp=-9.0, squash=0.10, lax=-158.0, laz=-26.0, rax=-56.0, raz=14.0, llx=-22.0, rlx=18.0)
            p_n_end = pose_copy(p_n0, air_y=0.0, tp=-4.0, lax=-138.0, laz=-24.0, rax=16.0, raz=12.0)
            kfs = [(0.00, p_n0, ease_linear)]
            add_moon_beat(kfs, t_snap + 0.24, p_n0, p_n_hype, antic_s=0.06, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_n_end, ease_bounce_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B008: GIANT GOMITA CATAPULT — SLAM AT p=0.14 -> MONOTONICALLY RISING 360° TUMBLE!
    # -----------------------------------------------------------------------
    elif bid == "B008":
        t_hit = dur * 0.14
        if char_id == "dante":
            if dt <= t_hit:
                kfs = [
                    (0.00, R6Pose(
                        dx=0.74, dz=-0.26, air_y=1.15, tp=22.0, ty=8.0, tr=5.0, hr=-6.0,
                        lax=-128.0, laz=-22.0, rax=-84.0, raz=24.0,
                        llx=-24.0, rlx=28.0, gx=86.0,
                    ), ease_linear),
                    (t_hit, R6Pose(
                        dx=0.72, dz=-0.28, air_y=0.25, tp=16.0, ty=0.0, tr=6.0, squash=-0.16, hr=-7.0,
                        lax=-138.0, laz=-26.0, rax=-102.0, raz=34.0,
                        llx=-36.0, rlx=36.0, gx=92.0,
                    ), ease_quad_in),
                ]
                return eval_moon_clip(kfs, dt, t, seed, breathing=0.0, overlap=False)
            else:
                u = max(0.0, (dt - t_hit) / max(0.10, dur - t_hit))
                # STRICTLY MONOTONICALLY INCREASING skyward catapult launch:
                # d(air_h)/du = 4.8 * 3.4 * exp(-3.4 * u) + 5.6 + 4.8 * u > 5.6 > 0 FOR ALL u >= 0!
                air_h = 0.25 + 4.8 * (1.0 - math.exp(-3.4 * u)) + 5.6 * u + 2.4 * (u * u)
                spin_x = -u * 540.0
                spin_z = u * 310.0
                flail = math.sin(u * 18.0)
                return _sanitize_pose(R6Pose(
                    air_y=air_h,
                    root_rx=spin_x,
                    root_ry=-u * 95.0,
                    root_rz=spin_z,
                    tp=-16.0, squash=0.11 * max(0.0, 1.0 - u),
                    hp=-18.0, hr=7.0,
                    lax=-158.0 + flail * 16.0, laz=-42.0,
                    rax=-102.0 - flail * 12.0, raz=34.0,
                    llx=-40.0 - flail * 22.0, llz=-24.0,
                    rlx=36.0 + flail * 22.0, rlz=24.0,
                    gx=95.0,
                ))

        elif char_id == "kiro":
            # Heroic planted watch stance (ty=-10 follows smoothly from B007 snap & keeps generous distance from Dante!)
            p_k0 = pose_copy(
                KIRO_WIDE_COMBAT,
                dx=-0.28, dz=0.16, tp=-2.0, ty=-10.0, hp=-14.0, hy=10.0,
                lax=22.0, lay=0.0, laz=-16.0, la_oz=0.0,
                rax=-90.0, ray=6.0, raz=22.0, ra_oz=0.16,
            )
            p_k_cheer = R6Pose(
                dx=-0.20, dz=0.16, tp=-12.0, ty=-14.0, tr=-5.5,
                hp=-26.0, hy=12.0, hr=7.0,
                lax=22.0, lay=0.0, laz=-16.0,
                rax=-154.0, ray=8.0, raz=24.0, ra_oy=0.05, ra_oz=0.14,
                llx=-14.0, lly=-10.0, llz=-8.0, rlx=16.0, rly=10.0, rlz=8.0,
            )
            p_k_end = pose_copy(p_k_cheer, hp=-31.0, ty=-18.0, rax=-148.0)
            kfs = [(0.00, p_k0, ease_linear)]
            add_moon_beat(kfs, t_hit + 0.24, p_k0, p_k_cheer, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_k_end, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "beto":
            t0 = dur * 0.18
            p_b0 = pose_copy(BETO_STRAP_IDLE, dx=-0.56, dz=-0.48, tp=12.0, ty=12.0, tr=-4.5, hp=-14.0, hr=6.0, lax=-56.0, laz=-12.0, rax=-24.0, raz=14.0)
            p_b_cr = pose_copy(p_b0, tp=16.0, squash=-0.10, lax=-44.0)
            p_b_up = pose_copy(p_b0, air_y=0.70, tp=-10.0, squash=0.10, hp=-24.0, lax=-154.0, laz=-18.0, rax=-56.0, raz=16.0, llx=-30.0, rlx=24.0)
            p_b_ld = pose_copy(p_b0, air_y=0.0, tp=10.0, squash=-0.09, hp=-18.0, lax=-132.0, laz=-18.0, rax=-36.0, raz=14.0)
            p_b_end = pose_copy(p_b0, tp=-4.0, hp=-22.0, lax=-140.0, laz=-18.0, rax=-30.0, raz=14.0)
            kfs = [
                (0.00, p_b0, ease_linear),
                (t0, p_b_cr, ease_quad_in),
                (t0 + 0.28, p_b_up, ease_quad_out),
                (t0 + 0.54, p_b_ld, ease_quad_in),
                (t0 + 0.72, p_b_end, ease_back_out),
                (dur, p_b_end, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            t0 = dur * 0.42
            p_n0 = pose_copy(NUBE_CHEER_LEAN, dx=-0.24, tp=10.0, ty=-14.0, tr=5.0, hp=-14.0, hr=-7.0, lax=-78.0, laz=-22.0, rax=20.0, raz=12.0)
            p_n_cr = pose_copy(p_n0, tp=16.0, squash=-0.10, lax=-44.0, rax=14.0)
            p_n_up = pose_copy(p_n0, air_y=0.74, tp=-10.0, squash=0.11, hp=-24.0, lax=-160.0, laz=-26.0, rax=-56.0, raz=14.0, llx=-32.0, rlx=26.0)
            p_n_ld = pose_copy(p_n0, air_y=0.0, tp=9.0, squash=-0.09, hp=-18.0, lax=-134.0, laz=-24.0, rax=16.0, raz=12.0)
            p_n_end = pose_copy(p_n0, tp=-4.0, hp=-22.0, lax=-144.0, laz=-24.0, rax=20.0, raz=12.0)
            kfs = [
                (0.00, p_n0, ease_linear),
                (t0 - 0.08, p_n0, ease_sine_in_out),
                (t0, p_n_cr, ease_quad_in),
                (t0 + 0.28, p_n_up, ease_quad_out),
                (t0 + 0.54, p_n_ld, ease_quad_in),
                (t0 + 0.72, p_n_end, ease_back_out),
                (dur, p_n_end, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B009: COLISEO VICTORY — KIRO 360° SPIN-STOP CHAMPION POSE + TRIANGLE STAGING!
    # -----------------------------------------------------------------------
    elif bid == "B009":
        if char_id == "kiro":
            p_spin0 = pose_copy(KIRO_HERO_VICTORY, root_ry=-360.0, dz=0.52, air_y=0.38, squash=0.09, rax=-92.0, ray=8.0, raz=22.0, ra_oz=0.16)
            p_land = pose_copy(KIRO_HERO_VICTORY, root_ry=0.0, dz=0.52, air_y=0.0, squash=-0.10, tp=8.0)
            p_champ = pose_copy(KIRO_HERO_VICTORY, dz=0.52)
            p_brim_champ = R6Pose(
                dx=0.06, dz=0.54, tp=-5.0, ty=-14.0, tr=5.5,
                hp=-4.0, hy=12.0, hr=-7.5,
                lax=-66.0, lay=-8.0, laz=-20.0, la_oz=0.14,         # Left welcoming gesture outward
                rax=-148.0, ray=10.0, raz=24.0, ra_oy=0.04, ra_oz=0.16, # Right hand tipping outer fedora brim!
                llx=-10.0, lly=-10.0, llz=-6.0, rlx=12.0, rly=12.0, rlz=6.0,
            )
            kfs = [
                (0.00, p_spin0, ease_linear),
                (0.40, p_land, ease_expo_out),
                (0.64, p_champ, ease_back_hard),
            ]
            add_moon_beat(kfs, dur * 0.64, p_champ, p_brim_champ, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_brim_champ, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            # Tight formation (-3.1 vs 0.0) -> step subtly left-back & celebrate with OUTER left arm!
            p_st = R6Pose(
                dx=-0.84, dz=-0.66, tp=-4.0, ty=14.0, tr=-5.5,
                hp=-4.0, hy=-11.0, hr=7.0,
                lax=-142.0, lay=-8.0, laz=-24.0, la_oz=0.08,        # Outer left arm celebrating high!
                rax=18.0, ray=0.0, raz=12.0,                        # Inner right hand tucked on hip (0 Kiro stab!)
                llx=-10.0, lly=-8.0, llz=-6.0, rlx=12.0, rly=10.0, rlz=6.0,
            )
            p_cr = pose_copy(p_st, tp=16.0, squash=-0.10, lax=-46.0, rax=12.0, llx=-20.0, rlx=18.0)
            p_up = pose_copy(p_st, air_y=0.78, tp=-10.0, squash=0.11, lax=-164.0, laz=-26.0, rax=16.0, raz=12.0, llx=-38.0, rlx=26.0)
            p_ld = pose_copy(p_cr, squash=-0.09, lax=-116.0, rax=16.0)
            t_j1, t_j2 = 0.24, 3.05
            kfs = [
                (0.00, p_st, ease_linear),
                (t_j1, p_cr, ease_quad_in),
                (t_j1 + 0.26, p_up, ease_quad_out),
                (t_j1 + 0.52, p_ld, ease_quad_in),
                (t_j1 + 0.70, p_st, ease_back_out),
                (t_j2 - 0.10, p_st, ease_sine_in_out),
                (t_j2, p_cr, ease_quad_in),
                (t_j2 + 0.26, p_up, ease_quad_out),
                (t_j2 + 0.52, p_ld, ease_quad_in),
                (min(dur - 0.05, t_j2 + 0.70), p_st, ease_back_out),
                (dur, p_st, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "beto":
            # Tight formation (+3.1 vs 0.0) -> step subtly right-back, inner left hand on hip, pump OUTER right arm!
            p_st = pose_copy(
                BETO_STRAP_IDLE,
                dx=0.60, dz=-0.46, tp=-4.0, ty=-14.0, tr=5.0, hr=-6.5,
                lax=18.0, lay=0.0, laz=-10.0, la_oz=0.0,            # Inner left hand tucked cleanly on hip (0 Kiro stab!)
                rax=-148.0, ray=6.0, raz=24.0, ra_oz=0.08,          # Outer right fist pumping skyward!
            )
            p_cr = pose_copy(p_st, tp=16.0, squash=-0.10, rax=-42.0, llx=-20.0, rlx=18.0)
            p_up = pose_copy(p_st, air_y=0.72, tp=-10.0, squash=0.11, lax=16.0, laz=-10.0, rax=-164.0, raz=26.0, llx=-34.0, rlx=24.0)
            p_ld = pose_copy(p_cr, squash=-0.09, rax=-116.0)
            t_j1, t_j2 = 0.82, 2.55
            kfs = [
                (0.00, p_st, ease_linear),
                (t_j1 - 0.08, p_st, ease_sine_in_out),
                (t_j1, p_cr, ease_quad_in),
                (t_j1 + 0.26, p_up, ease_quad_out),
                (t_j1 + 0.52, p_ld, ease_quad_in),
                (t_j1 + 0.70, p_st, ease_back_out),
                (t_j2 - 0.08, p_st, ease_sine_in_out),
                (t_j2, p_cr, ease_quad_in),
                (t_j2 + 0.26, p_up, ease_quad_out),
                (t_j2 + 0.52, p_ld, ease_quad_in),
                (min(dur - 0.05, t_j2 + 0.70), p_st, ease_back_out),
                (dur, p_st, ease_sine_in_out),
            ]
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "dante":
            return _sanitize_pose(R6Pose(
                root_rx=-86.0, root_rz=24.0,
                lax=-134.0, laz=-36.0, rax=-82.0, raz=36.0,
                llx=-22.0, llz=-16.0, rlx=28.0, rlz=18.0, gx=88.0,
            ))

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B010: GUILD HALL — TEAM CELEBRATION p < 0.48 -> INSTANT COMEDIC PATCH 2.0 DROP p >= 0.48!
    # -----------------------------------------------------------------------
    elif bid == "B010":
        if char_id == "kiro":
            p_cel = pose_copy(KIRO_HERO_VICTORY, dx=-0.06, dz=0.22, rax=-150.0, ray=8.0, raz=24.0, ra_oz=0.14)
            p_jolt = R6Pose(
                dx=0.06, dz=-0.08, tp=-4.0, ty=-4.0, tr=-5.0, squash=0.06,
                hp=-2.0, hy=4.0, hr=-6.0, h_oy=0.10,
                lax=16.0, lay=0.0, laz=-10.0,
                rax=-34.0, ray=4.0, raz=14.0, ra_oz=0.08,
                llx=-4.0, llz=-2.0, rlx=4.0, rlz=2.0,
            )
            p_tilt = R6Pose(
                dx=0.10, dz=-0.10, tp=-11.5, ty=-4.0, tr=-13.5, squash=0.0,
                hp=-4.0, hy=4.0, hr=-8.0, h_oy=0.0,
                lax=18.0, lay=0.0, laz=-8.0,
                rax=-22.0, ray=4.0, raz=12.0,
                llx=-2.0, llz=-2.0, rlx=2.0, rlz=2.0,
            )
            kfs = [
                (0.00, p_cel, ease_linear),
                (t_mid - 0.08, p_cel, ease_sine_in_out),
                (t_mid, pose_copy(p_cel, squash=0.05, h_oy=0.06), ease_quad_in),
                (t_mid + 0.12, p_jolt, ease_expo_out),
                (t_mid + 0.56, p_tilt, ease_bounce_out),
                (dur, pose_copy(p_tilt, tp=-13.0, tr=-15.0), ease_linear),
            ]
            return eval_moon_clip(kfs, dt, t, seed, breathing=0.0 if dt >= t_mid else 1.0, overlap=(dt < t_mid))

        elif char_id == "beto":
            p_happy = pose_copy(
                BETO_STRAP_IDLE,
                dx=0.48, dz=-0.34, tp=-4.0, ty=-12.0, tr=5.0, hr=-6.5,
                lax=18.0, lay=0.0, laz=-10.0, la_oz=0.0,            # Inner left hand on hip (0 Kiro stab!)
                rax=-148.0, ray=6.0, raz=24.0, ra_oz=0.08,
            )
            p_shock = R6Pose(
                dx=0.52, dz=-0.46, tp=-10.0, ty=-10.0, tr=6.0, squash=0.06,
                hp=-6.0, hy=8.0, hr=-7.0, h_oy=0.08,
                lax=18.0, lay=0.0, laz=-10.0,                       # Inner left hand tucked back on hip!
                rax=-146.0, ray=6.0, raz=20.0, ra_oz=0.10,          # Outer right hand flying up in panic!
                llx=-14.0, llz=-8.0, rlx=14.0, rlz=8.0,
            )
            kfs = [(0.00, p_happy, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.14, p_happy, p_shock, antic_s=0.06, move_s=0.14, ease_move=ease_back_hard)
            kfs.append((dur, pose_copy(p_shock, h_oy=0.0, squash=0.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            # Tight spacing left of Kiro (-4.2 vs -1.4 = 2.8 studs!) -> shift left-back & keep inner right on hip!
            p_happy = pose_copy(
                NUBE_CHEER_LEAN,
                dx=-0.64, dz=-0.48, tp=-4.0, ty=-12.0, tr=5.0, hr=-7.0,
                lax=-148.0, lay=-8.0, laz=-24.0, la_oz=0.08,
                rax=18.0, ray=0.0, raz=10.0,
            )
            p_shock = R6Pose(
                dx=-0.66, dz=-0.62, tp=-10.0, ty=-10.0, tr=-6.0, squash=0.06,
                hp=-6.0, hy=10.0, hr=7.5, h_oy=0.08,
                lax=-144.0, lay=-6.0, laz=-20.0, la_oz=0.10,        # Outer left hand flying up in shock!
                rax=18.0, ray=0.0, raz=10.0,                        # Inner right hand tucked back (0 Kiro stab!)
                llx=-14.0, llz=-8.0, rlx=14.0, rlz=8.0,
            )
            kfs = [(0.00, p_happy, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.14, p_happy, p_shock, antic_s=0.06, move_s=0.14, ease_move=ease_back_hard)
            kfs.append((dur, pose_copy(p_shock, h_oy=0.0, squash=0.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "rocco":
            p_r0 = pose_copy(ROCCO_STATELY, tp=-2.0, rax=-102.0, raz=18.0, gx=82.0)
            p_r1 = pose_copy(ROCCO_STATELY, dx=-0.08, tp=5.0, ty=-14.0, tr=4.5, hp=6.0, hy=10.0, hr=7.0, lax=-58.0, lay=10.0, laz=-18.0, rax=-110.0, raz=22.0, gx=80.0)
            kfs = [(0.00, p_r0, ease_linear)]
            add_moon_beat(kfs, t_mid + 0.18, p_r0, p_r1, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, pose_copy(p_r1, tp=3.0, lax=-46.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B011: KIRO 3-BEAT CLOSE-UP ACTING:
    #       1) Deadpan Shrug -> 2) Sigh Slump -> 3) Fiery Angry Pout Finger-Point!
    # -----------------------------------------------------------------------
    elif bid == "B011":
        if char_id == "kiro":
            p_shrug = R6Pose(
                dx=-0.08, dz=0.22, tp=-4.0, ty=10.0, tr=-5.0, squash=0.04,
                hp=-4.0, hy=-7.0, hr=8.0,
                lax=-44.0, lay=-4.0, laz=-18.0, la_oy=0.08, la_oz=0.14,
                rax=-76.0, ray=6.0, raz=20.0, ra_oy=0.11, ra_oz=0.16,
                llx=-8.0, lly=-8.0, llz=-6.0, rlx=10.0, rly=8.0, rlz=6.0,
            )
            p_sigh = R6Pose(
                dx=-0.04, dz=0.22, tp=16.0, ty=4.0, tr=-4.5, squash=-0.08,
                hp=14.0, hy=-4.0, hr=-6.0,
                lax=16.0, lay=0.0, laz=-12.0, la_oy=-0.05,
                rax=-26.0, ray=4.0, raz=14.0, ra_oy=-0.05, ra_oz=0.06,
                llx=-10.0, llz=-6.0, rlx=10.0, rlz=6.0,
            )
            p_point_a = R6Pose(
                dx=0.04, dz=0.40, tp=12.0, ty=-14.0, tr=5.5, squash=0.06,
                hp=-6.0, hy=12.0, hr=-7.5,
                lax=22.0, lay=0.0, laz=-18.0,                       # Left hand indignant on hip!
                rax=-104.0, ray=4.0, raz=22.0, ra_oz=0.24,          # Fiery angry right finger-point (0 scarf clip!)
                llx=-22.0, lly=-10.0, llz=-10.0, rlx=20.0, rly=10.0, rlz=10.0,
            )
            p_point_b = pose_copy(
                p_point_a,
                dz=0.46, tp=15.0, ty=-18.0, tr=6.5, hr=-8.5,
                rax=-114.0, ray=6.0, raz=22.0, ra_oz=0.26,
            )
            p_entry = pose_copy(p_shrug, la_oy=0.0, ra_oy=0.0, lax=-18.0, rax=-42.0)
            kfs = [(0.00, p_entry, ease_linear)]
            add_moon_beat(kfs, 0.22, p_entry, p_shrug, antic_s=0.08, move_s=0.14, ease_move=ease_back_hard)
            add_moon_beat(kfs, dur * 0.34, p_shrug, p_sigh, antic_s=0.06, move_s=0.18, ease_move=ease_quad_out)
            add_moon_beat(kfs, dur * 0.45, p_sigh, p_point_a, antic_pose=pose_copy(p_sigh, squash=-0.10, ty=16.0), antic_s=0.08, move_s=0.14, ease_move=ease_expo_out)
            add_moon_beat(kfs, dur * 0.82, p_point_a, p_point_b, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, pose_copy(p_point_b, squash=0.0), ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "nube":
            # Positioned screen-left of Kiro -> laugh with OUTER left arm, keep INNER right tucked on hip!
            p_la = R6Pose(
                dx=-0.48, dz=-0.38, tp=14.0, ty=-12.0, tr=5.0, hp=-8.0, hy=10.0, hr=-7.0,
                lax=-84.0, lay=-8.0, laz=-22.0, la_oz=0.08,         # Outer left arm giggling outward!
                rax=18.0, ray=0.0, raz=10.0,                        # Inner right hand tucked (0 Kiro sleeve stab!)
                llx=-8.0, rlx=10.0,
            )
            p_lb = pose_copy(p_la, tp=20.0, squash=-0.06, hp=-14.0, hr=-8.5, lax=-106.0, laz=-24.0)
            kfs = [(0.00, p_la, ease_linear)]
            add_moon_beat(kfs, dur * 0.28, p_la, p_lb, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.56, p_lb, p_la, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.82, p_la, p_lb, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_la, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "beto":
            # Positioned screen-right of Kiro -> laugh with OUTER right arm, keep INNER left tucked on hip!
            p_la = pose_copy(
                BETO_STRAP_IDLE,
                dx=0.48, dz=-0.38, tp=14.0, ty=12.0, tr=-5.0, hp=-8.0, hy=-10.0, hr=6.5,
                lax=18.0, lay=0.0, laz=-10.0, la_oz=0.0,            # Inner left hand tucked on hip (0 Kiro stab!)
                rax=-86.0, ray=6.0, raz=22.0, ra_oz=0.08,           # Outer right arm belly-laugh wave!
            )
            p_lb = pose_copy(p_la, tp=22.0, squash=-0.06, hp=-14.0, hr=8.0, rax=-116.0, raz=24.0)
            kfs = [(0.00, p_la, ease_linear)]
            add_moon_beat(kfs, dur * 0.30, p_la, p_lb, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.58, p_lb, p_la, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.84, p_la, p_lb, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur, p_la, ease_sine_in_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)

    # -----------------------------------------------------------------------
    # B012: WARM ASYMMETRIC YOUTUBER HOST OUTRO SALUTE!
    # -----------------------------------------------------------------------
    else:
        if char_id == "kiro":
            p_host_a = R6Pose(
                dx=-0.08, dz=0.45, tp=3.0, ty=12.0, tr=-4.5,
                hp=-2.0, hy=-9.0, hr=6.5,
                lax=20.0, lay=0.0, laz=-16.0,
                rax=-56.0, ray=8.0, raz=18.0, ra_oz=0.12,
                llx=-8.0, lly=-8.0, llz=-5.0, rlx=10.0, rly=10.0, rlz=5.0,
            )
            # Beat 2 ("cuéntame qué otro truco roto..."): Left warm open gesture, right outer-brim tap!
            p_host_b = R6Pose(
                dx=0.06, dz=0.48, tp=2.0, ty=-12.0, tr=4.5,
                hp=-2.0, hy=10.0, hr=-6.5,
                lax=-66.0, lay=-8.0, laz=-20.0, la_oz=0.14,
                rax=-148.0, ray=10.0, raz=24.0, ra_oy=0.04, ra_oz=0.16,
                llx=-8.0, lly=-8.0, llz=-5.0, rlx=10.0, rly=10.0, rlz=5.0,
            )
            p_host_c = pose_copy(p_host_a, dz=0.50, ty=15.0, tr=-5.0, hr=7.0, rax=-76.0, ray=8.0, raz=20.0, ra_oz=0.14)
            # Beat 4 ("¡Nos vemos!"): Warm Asymmetric YouTuber Host Outro Wink Salute!
            p_salute_a = R6Pose(
                dx=-0.10, dz=0.54, tp=-5.0, ty=16.0, tr=-6.0,
                hp=-3.0, hy=-14.0, hr=9.0,
                lax=22.0, lay=0.0, laz=-18.0,
                rax=-148.0, ray=10.0, raz=32.0, ra_oy=0.05, ra_oz=0.16,
                llx=-10.0, lly=-10.0, llz=-6.0, rlx=12.0, rly=12.0, rlz=6.0,
            )
            p_salute_b = pose_copy(p_salute_a, raz=22.0, hr=8.0)

            kfs = [
                (0.00, pose_copy(p_host_a, dz=-0.10), ease_linear),
                (0.64, p_host_a, ease_quint_out),
            ]
            add_moon_beat(kfs, dur * 0.34, p_host_a, p_host_b, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.62, p_host_b, p_host_c, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            add_moon_beat(kfs, dur * 0.84, p_host_c, p_salute_a, antic_s=0.08, move_s=0.14, ease_move=ease_back_hard)
            kfs.append((dur * 0.92, p_salute_b, ease_sine_in_out))
            kfs.append((dur, p_salute_a, ease_back_out))
            pose = eval_moon_clip(kfs, dt, t, seed)
            if 0.0 < dt < 0.64:
                pose = apply_r6_step_walk(pose, dt / 0.64, num_steps=1, amp=0.76, arm_swing=0.35)
            return pose

        elif char_id == "nube":
            # Warm outro wave with OUTER left arm; inner right hand rests neatly on hip!
            p_wa = R6Pose(
                dx=-0.38, dz=-0.28, tp=-3.5, ty=-12.0, tr=5.0, hp=-2.0, hy=10.0, hr=-7.0,
                lax=-144.0, lay=-6.0, laz=-32.0, la_oy=0.04, la_oz=0.08,
                rax=18.0, ray=0.0, raz=12.0,
                llx=-8.0, lly=-8.0, llz=-5.0, rlx=10.0, rly=8.0, rlz=5.0,
            )
            p_wb = pose_copy(p_wa, laz=-20.0, hr=-5.5)
            kfs = [(0.00, pose_copy(p_wa, lax=-32.0, laz=-16.0), ease_linear)]
            add_moon_beat(kfs, 0.36, pose_copy(p_wa, lax=-32.0, laz=-16.0), p_wa, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur * 0.42, p_wb, ease_sine_in_out))
            kfs.append((dur * 0.64, p_wa, ease_sine_in_out))
            kfs.append((dur * 0.84, p_wb, ease_sine_in_out))
            kfs.append((dur, p_wa, ease_back_out))
            return eval_moon_clip(kfs, dt, t, seed)

        elif char_id == "beto":
            # Warm outro wave with OUTER right arm; inner left hand tucked cleanly on hip!
            p_wa = pose_copy(
                BETO_STRAP_IDLE,
                dx=0.46, dz=-0.36, tp=-3.5, ty=12.0, tr=-5.0, hp=-2.0, hy=-10.0, hr=6.5,
                lax=18.0, lay=0.0, laz=-10.0, la_oz=0.0,
                rax=-144.0, ray=6.0, raz=32.0, ra_oy=0.04, ra_oz=0.08,
            )
            p_wb = pose_copy(p_wa, raz=20.0, hr=5.0)
            kfs = [(0.00, pose_copy(p_wa, rax=-32.0, raz=16.0), ease_linear)]
            add_moon_beat(kfs, 0.40, pose_copy(p_wa, rax=-32.0, raz=16.0), p_wa, antic_s=0.08, move_s=0.14, ease_move=ease_back_out)
            kfs.append((dur * 0.46, p_wb, ease_sine_in_out))
            kfs.append((dur * 0.68, p_wa, ease_sine_in_out))
            kfs.append((dur * 0.86, p_wb, ease_sine_in_out))
            kfs.append((dur, p_wa, ease_back_out))
            return eval_moon_clip(kfs, dt, t, seed)

        else:
            return eval_moon_clip([(0.0, _fallback_idle(char_id), ease_linear), (dur, _fallback_idle(char_id), ease_linear)], dt, t, seed)


def eval_demo_v6_pose(
    bid: str,
    char_id: str,
    dt: float,
    dur: float,
    t: float,
    direct: bool = False,
    is_speaker: bool = False,
    speak_en: float = 0.0,
    speak_acc: float = 0.0,
) -> Tuple[R6Pose, float, float]:
    """
    Moon Animator Pro V6/V7 drop-in upgrade over `eval_demo_v3_pose`.
    Evaluates `(pose: R6Pose, vel_y: float, vel_fwd: float)` for all 12 blocks (`B001`..`B012`)
    and all 5 characters (`kiro`, `dante`, `beto`, `nube`, `rocco`), enforcing `_enforce_r6_clearance`.
    """
    dur_safe = max(0.25, float(dur))
    dt_safe = max(0.0, min(dur_safe, float(dt)))
    t_safe = float(t) if math.isfinite(t) else 0.0

    pose = _eval_v6_clip_core(bid, char_id, dt_safe, dur_safe, t_safe, direct, is_speaker)

    step = 1.0 / 30.0
    if dt_safe > 0.004:
        dt_prev = max(0.0, dt_safe - step)
        pose_prev = _eval_v6_clip_core(bid, char_id, dt_prev, dur_safe, t_safe - step, direct, is_speaker)
        inv_dt = 1.0 / max(1e-4, dt_safe - dt_prev)
        vel_y = (pose.air_y - pose_prev.air_y) * inv_dt
        vel_fwd = (pose.dz - pose_prev.dz) * inv_dt
    else:
        vel_y, vel_fwd = 0.0, 0.0

    if direct and is_speaker and not (bid == "B008" and char_id == "dante"):
        if bid == "B002" and char_id == "dante" and 0.40 <= dt_safe <= 0.95:
            act_scale = 0.0
        elif bid == "B007":
            act_scale = 0.35 if abs(dt_safe - dur_safe * 0.42) > 0.14 else 0.0
        elif bid == "B012" and dt_safe >= dur_safe * 0.80:
            act_scale = 0.25
        elif bid == "B005" and char_id == "beto":
            act_scale = 0.50
        else:
            act_scale = 0.78
        if act_scale > 0.0:
            seed = sum(ord(c) for c in char_id) * 0.41
            pose = apply_v6_speech_beats(
                pose, char_id, dt_safe, speak_en, speak_acc, seed=seed, scale=act_scale
            )

    # Hard V7 clearance clamp (scarf, face/eyes, neighbor inner-arm caps) AFTER speech beats!
    pose = _enforce_r6_clearance(char_id, pose)

    if not math.isfinite(vel_y):
        vel_y = 0.0
    if not math.isfinite(vel_fwd):
        vel_fwd = 0.0
    return pose, vel_y, vel_fwd


# ===========================================================================
# 5. TRANSLUCENT 3D MOON ANIMATOR SMEAR ARCS & VELOCITY WEDGES
# ===========================================================================
def _pick_smear_mesh(eng, preferred: str = "slash_arc") -> str:
    """Resolve smear mesh safely against `eng.meshes` (fallback to `disk` if needed)."""
    meshes = getattr(eng, "meshes", None)
    if meshes is None or preferred in meshes:
        return preferred
    if "disk" in meshes:
        return "disk"
    return next(iter(meshes.keys()), preferred)


def _queue_smear(eng, mesh: str, model, color, emissive: float = 1.65) -> None:
    """Queue a sleek unlit translucent double-sided smear strip with zero shadow casting."""
    if color[3] <= 0.015:
        return
    eng.queue(
        mesh,
        model,
        color=color,
        emissive=emissive,
        unlit=True,
        cast_shadow=False,
        alpha=True,
        double_sided=True,
    )


def emit_v6_smear_arcs(
    eng,
    bid: str,
    dt: float,
    dur: float,
    rigs: Dict[str, Dict[str, Tuple[float, float, float]]],
    t: float,
) -> None:
    """
    Queue sleek translucent 3D Moon Animator smear wedges/arcs (`slash_arc` & `disk`)
    anchored directly to live `rigs` Motor6D sockets during peak velocity frames:
      - B002: Dante diagonal Solar Cleave (`0.62 .. 0.82s`)
      - B006: Dante leaping overhead Solar Charge (`dur*0.48 + 0.04 .. dur*0.48 + 0.62s`)
      - B007: Kiro high-speed right-arm finger snap whip (`dur*0.38 .. dur*0.48`)
      - B008: Dante Gomita slam & emerald catapult launch (`dur*0.10 .. dur*0.20`)
      - B009: Kiro 360° champion spin-stop subtle speed arc (`0.04 .. 0.34s`)
    """
    if eng is None or not rigs or dur <= 0.0:
        return

    arc_mesh = _pick_smear_mesh(eng, "slash_arc")
    disk_mesh = _pick_smear_mesh(eng, "disk")

    # 1. B002: DANTE DIAGONAL SOLAR CLEAVE (dt = 0.62 .. 0.82s)
    if bid == "B002" and 0.62 <= dt <= 0.82:
        d_rig = rigs.get("dante")
        if not d_rig:
            return
        root = d_rig.get("root", (2.6, 0.14, 0.3))
        r_hand = d_rig.get("r_hand", (root[0], root[1] + 2.8, root[2]))
        u = max(0.0, min(1.0, (dt - 0.62) / 0.20))
        env = math.sin(u * math.pi) ** 0.72

        cx = root[0] * 0.68 + r_hand[0] * 0.32 - 0.25
        cy = root[1] + 2.75
        cz = root[2] * 0.68 + r_hand[2] * 0.32 + 0.20
        yaw_sweep = -142.0 + ease_expo_out(u) * 72.0

        layers = (
            (0.0,   (1.12, 1.04, 1.0), (1.00, 0.96, 0.78, 0.80 * env), 2.15),
            (-14.0, (1.26, 1.14, 1.0), (1.00, 0.72, 0.18, 0.56 * env), 1.60),
            (-28.0, (1.38, 1.22, 1.0), (1.00, 0.34, 0.10, 0.34 * env), 1.15),
        )
        for lag_deg, sc, col, em in layers:
            m = mat_trs((cx, cy, cz), (16.0, yaw_sweep + lag_deg, -30.0), sc)
            _queue_smear(eng, arc_mesh, m, col, emissive=em)

        if 0.65 <= dt <= 0.77:
            pu = (dt - 0.65) / 0.12
            p_env = math.sin(pu * math.pi)
            r_sz = 0.65 + pu * 1.35
            m_ring = mat_trs(r_hand, (72.0, -38.0, -24.0), (r_sz, 1.0, r_sz))
            _queue_smear(eng, disk_mesh, m_ring, (1.0, 0.92, 0.58, 0.44 * p_env), emissive=1.95)

    # 2. B006: DANTE LEAPING OVERHEAD CHARGE SMEAR
    elif bid == "B006":
        t_leap0 = dur * 0.48 + 0.04
        t_leap1 = dur * 0.48 + 0.62
        if t_leap0 <= dt <= t_leap1:
            d_rig = rigs.get("dante")
            if not d_rig:
                return
            root = d_rig.get("root", (2.6, 0.14, 0.3))
            r_hand = d_rig.get("r_hand", (root[0], root[1] + 3.6, root[2]))
            u = max(0.0, min(1.0, (dt - t_leap0) / max(1e-4, t_leap1 - t_leap0)))
            env = math.sin(u * math.pi) ** 0.75

            cx = root[0] * 0.45 + r_hand[0] * 0.55
            cy = root[1] + 2.85
            cz = root[2] * 0.45 + r_hand[2] * 0.55
            pitch_sweep = -55.0 + ease_expo_out(u) * 95.0

            m_core = mat_trs((cx, cy, cz), (pitch_sweep, -38.0, 74.0), (0.86, 0.92, 1.0))
            m_trail = mat_trs((cx, cy - 0.18, cz), (pitch_sweep - 18.0, -38.0, 74.0), (0.98, 1.02, 1.0))
            _queue_smear(eng, arc_mesh, m_core, (1.00, 0.96, 0.80, 0.72 * env), emissive=2.0)
            _queue_smear(eng, arc_mesh, m_trail, (1.00, 0.68, 0.16, 0.46 * env), emissive=1.45)

            if u < 0.42:
                gu = u / 0.42
                g_env = (1.0 - gu) ** 1.3
                rad = 1.4 + ease_quad_out(gu) * 3.0
                m_gnd = mat_trs((root[0], 0.20, root[2]), (0.0, t * 45.0, 0.0), (rad, 1.0, rad))
                _queue_smear(eng, disk_mesh, m_gnd, (1.00, 0.76, 0.26, 0.42 * g_env), emissive=1.35)

    # 3. B007: KIRO HIGH-SPEED SNAP ARM WHIP (dur * 0.38 .. dur * 0.48)
    elif bid == "B007":
        t0, t1 = dur * 0.38, dur * 0.48
        if t0 <= dt <= t1:
            k_rig = rigs.get("kiro")
            if not k_rig:
                return
            root = k_rig.get("root", (-2.3, 0.14, 0.9))
            r_hand = k_rig.get("r_hand", (root[0] + 0.8, root[1] + 2.8, root[2] + 0.8))
            u = max(0.0, min(1.0, (dt - t0) / max(1e-4, t1 - t0)))
            env = math.sin(u * math.pi) ** 0.65

            cx = root[0] * 0.55 + r_hand[0] * 0.45
            cy = r_hand[1] - 0.06
            cz = root[2] * 0.55 + r_hand[2] * 0.45
            yaw_whip = 14.0 + ease_expo_out(u) * 64.0

            m_core = mat_trs((cx, cy, cz), (8.0, yaw_whip, -12.0), (0.48, 0.42, 1.0))
            m_outer = mat_trs((cx, cy, cz), (8.0, yaw_whip - 16.0, -12.0), (0.58, 0.50, 1.0))
            _queue_smear(eng, arc_mesh, m_core, (0.90, 0.98, 1.00, 0.86 * env), emissive=2.25)
            _queue_smear(eng, arc_mesh, m_outer, (0.36, 0.90, 1.00, 0.58 * env), emissive=1.75)

            t_snap = dur * 0.41
            if dt >= t_snap:
                su = min(1.0, (dt - t_snap) / max(1e-4, t1 - t_snap))
                s_env = (1.0 - su) ** 0.85
                rad = 0.55 + ease_expo_out(su) * 1.45
                m_snap_ring = mat_trs(r_hand, (90.0, 34.0, 0.0), (rad, 1.0, rad))
                _queue_smear(eng, disk_mesh, m_snap_ring, (0.68, 0.96, 1.00, 0.72 * s_env), emissive=2.35)

    # 4. B008: DANTE GOMITA SLAM & LAUNCH BURST (dur * 0.10 .. dur * 0.20)
    elif bid == "B008":
        t0, t1 = dur * 0.10, dur * 0.20
        if t0 <= dt <= t1:
            d_rig = rigs.get("dante")
            if not d_rig:
                return
            root = d_rig.get("root", (2.5, 0.14, 0.3))
            t_hit = dur * 0.14

            if dt < t_hit + 0.04:
                du = max(0.0, min(1.0, (dt - t0) / max(1e-4, (t_hit + 0.04) - t0)))
                d_env = math.sin(du * math.pi) ** 0.7
                m_down = mat_trs((root[0], root[1] + 2.0, root[2]), (0.0, -38.0, 88.0), (0.78, 0.86, 1.0))
                _queue_smear(eng, arc_mesh, m_down, (1.00, 0.84, 0.36, 0.62 * d_env), emissive=1.75)

            if dt >= t_hit - 0.02:
                lu = max(0.0, min(1.0, (dt - (t_hit - 0.02)) / max(1e-4, t1 - (t_hit - 0.02))))
                l_env = (1.0 - lu) ** 0.75
                rad_in = 1.2 + ease_expo_out(lu) * 3.4
                rad_out = 1.8 + ease_quad_out(lu) * 4.6
                m_d1 = mat_trs((root[0], 0.22, root[2]), (0.0, t * 80.0, 0.0), (rad_in, 1.0, rad_in))
                m_d2 = mat_trs((root[0], 0.26, root[2]), (0.0, -t * 60.0, 0.0), (rad_out, 1.0, rad_out))
                _queue_smear(eng, disk_mesh, m_d1, (0.78, 1.00, 0.82, 0.74 * l_env), emissive=2.15)
                _queue_smear(eng, disk_mesh, m_d2, (0.28, 0.96, 0.48, 0.48 * l_env), emissive=1.55)

                for side_sgn, yaw_off in ((-1.0, -18.0), (1.0, 162.0)):
                    m_up = mat_trs(
                        (root[0] + side_sgn * 0.45, root[1] + 1.5, root[2]),
                        (-12.0, yaw_off, side_sgn * 76.0),
                        (0.72, 0.88, 1.0),
                    )
                    _queue_smear(eng, arc_mesh, m_up, (0.52, 1.00, 0.66, 0.58 * l_env), emissive=1.80)

    # 5. B009: SUBTLE KIRO 360° CHAMPION SPIN SMEAR (0.04 .. 0.34s)
    elif bid == "B009" and 0.04 <= dt <= 0.34:
        k_rig = rigs.get("kiro")
        if not k_rig:
            return
        root = k_rig.get("root", (0.0, 0.14, 0.8))
        u = max(0.0, min(1.0, (dt - 0.04) / 0.30))
        env = math.sin(u * math.pi)
        m_spin = mat_trs((root[0], root[1] + 2.4, root[2]), (82.0, -u * 320.0, 0.0), (0.62, 0.62, 1.0))
        _queue_smear(eng, arc_mesh, m_spin, (1.00, 0.92, 0.62, 0.40 * env), emissive=1.45)
