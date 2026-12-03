"""
EP1 15-Minute Cinematic Director & Bespoke 7-Character Roblox R6 Animator.
  - 7 individually rigged & accessorized Roblox R6 characters (Kiro, Nube, Beto, Mía, Dante, Vex, Rocco)
    plus 24 varied cheering Roblox UGC crowd spectators.
  - Strictly enforces NO lip-sync during Kiro voice-over narration (`direct_dialogue=False`);
    real audio-driven Spanish syllable lip-sync ONLY on direct spoken dialogue & Act 5 host outro (`B083`).
  - Dynamic 2-to-3 shot camera choreography per block (~220+ purposeful cuts across 15 minutes),
    tailored set staging for all 7 sets, animated Chekhov's Gun Gomita 150g, Swap lightning VFX,
    floating tacos, kinetic 1-word subtitles, and crisp 2x supersampled retention HUDs.
"""
import bisect
import json
import math
import os
import sys
import numpy as np

_WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PILOT_DIR = os.path.join(_WORKSPACE, "piloto_1min")
if _PILOT_DIR not in sys.path:
    sys.path.append(_PILOT_DIR)

from anim_roblox import BASE_R6_POSE, apply_speech_micro_accents, ease_cubic_in_out, ease_out_back, ease_out_cubic, make_pose
from scenes_ep1 import (
    _trs,
    build_coliseo,
    build_guild_hall,
    build_harbor_cafe,
    build_ice_vault,
    build_lava_bridge,
    build_night_market,
    build_starlit_pier,
)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _pop_sc(dt, dur=0.18):
    if dt < 0.0:
        return 0.0
    if dt < dur:
        return max(0.0, ease_out_back(dt / dur, 1.55))
    return 1.0


def _face_pop(dt, dur=0.18):
    if 0.0 <= dt <= dur:
        return dt / dur
    return 0.0


# ===========================================================================
# 1. FAST O(log N) LIP-SYNC & WORD LOOKUP FOR 15-MINUTE TIMELINES!
# ===========================================================================
class FastTimelineQuery:
    """Wraps VoiceLipSync with bisect indexing + merges full script_ep1.json director metadata onto aligned timings."""
    def __init__(self, voice_wav_path: str, align: dict):
        from anim_roblox import VoiceLipSync
        self.ls = VoiceLipSync(voice_wav_path, align)
        # Merge full visual/cinematic metadata (cast, pose, cam, kiro_face, kiro_face2, hud, fx, direct_dialogue)
        # from script_ep1.json so EVERY aligned block retains 100% of its director choreography!
        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "script_ep1.json")
        smap = {}
        if os.path.exists(script_path):
            for sb in json.load(open(script_path, encoding="utf-8-sig")):
                smap[sb["id"]] = sb
        merged_lines = []
        for lt in align["lines"]:
            m = dict(smap.get(lt["id"], {}))
            m.update(lt)  # Keep exact aligned start/end timestamps & duration!
            merged_lines.append(m)
        self.lines = merged_lines
        self.words = align["words"]
        self.line_starts = [lt["start"] for lt in self.lines]
        self.word_starts = [w["start"] for w in self.words]

    def active_block(self, t: float):
        idx = bisect.bisect_right(self.line_starts, t) - 1
        idx = max(0, min(len(self.lines) - 1, idx))
        return idx, self.lines[idx]

    def active_word(self, t: float):
        idx = bisect.bisect_right(self.word_starts, t + 0.025) - 1
        for k in (idx, idx - 1, idx + 1):
            if 0 <= k < len(self.words):
                w = self.words[k]
                if w["start"] - 0.02 <= t <= w["end"] + 0.075:
                    return k, w
        return -1, None

    def query_lipsync(self, t: float, speaker: str):
        """O(log N) audio-driven Spanish syllable lip-sync for `speaker`."""
        t_q = math.floor(t * 15.0) / 15.0
        idx, w = self.active_word(t)
        w_idx = idx if (w is not None and w.get("speaker") == speaker) else -1

        rms = self.ls._rms_at(t)
        rms_q = self.ls._rms_at(t_q)
        if w_idx < 0:
            # Soft fallback check inside same speaker's active line if rms is clearly active
            _, blk = self.active_block(t)
            if blk["speaker"] != speaker or rms < 0.14 or t > blk["end"]:
                return "closed", 0.0, 0.0, None
            vis = "open" if rms_q > 0.56 else ("small" if rms_q > 0.18 else "closed")
            return vis, min(1.0, rms), 0.0, None

        w_obj = self.words[w_idx]
        seq = self.ls.word_visemes[w_idx]
        w_dur = max(0.06, w_obj["end"] - w_obj["start"])
        u = max(0.0, min(0.999, (t_q - w_obj["start"]) / w_dur))
        vis = seq[min(len(seq) - 1, int(u * len(seq)))]
        if rms_q < 0.085:
            vis = "closed"
        elif rms_q < 0.21 and vis in ("open", "round"):
            vis = "small"

        dt_w = t - w_obj["start"]
        acc = 0.0
        if 0.0 <= dt_w <= 0.14:
            acc = math.sin((dt_w / 0.14) * math.pi) * (1.0 if w_obj.get("highlight") else 0.55)
        return vis, min(1.0, rms), acc, w_obj


# ===========================================================================
# 2. EXPRESSIVE ROBLOX R6 MOON ANIMATOR POSE BUILDER (ALL POSES!)
# ===========================================================================
def eval_r6_pose(pose: str, t: float, dt: float = 0.0, speak_en: float = 0.0, speak_acc: float = 0.0) -> dict:
    """Rich alive Roblox R6 keyframe pose generator covering every narrative & comedic beat."""
    br = math.sin(t * 2.5) * 0.03
    sw = math.sin(t * 2.2)
    p = dict(BASE_R6_POSE)
    p["yoff"] = br

    if pose in ("idle", "idle_look", "pier_stand", "listen_warm", "walk_calm"):
        p.update(tp=2.0, hp=math.sin(t * 1.4) * 3.0, hy=math.sin(t * 0.9) * 8.0,
                 lax=5.0 + sw * 3.0, laz=-8.0, rax=5.0 - sw * 3.0, raz=8.0)
        if pose == "walk_calm":
            cy = math.sin(t * 6.5)
            p.update(yoff=abs(cy) * 0.10, llx=cy * 26.0, rlx=-cy * 26.0, lax=-cy * 22.0, rax=cy * 22.0)

    elif pose in ("combat", "combat_ready", "combat_clash", "alert_guard", "hero_standoff", "clench_stand"):
        b = math.sin(t * 6.0)
        p.update(yoff=abs(b) * 0.06, tp=12.0, ty=-14.0, hp=-6.0, hy=12.0,
                 lax=-44.0 + b * 6.0, laz=-22.0, rax=-58.0 - b * 8.0, raz=24.0,
                 llx=-18.0, rlx=16.0)
        if pose == "combat_clash":
            cl = math.sin(t * 12.0)
            p.update(tp=18.0, ty=cl * 14.0, rax=-115.0 + cl * 32.0, raz=26.0, lax=-52.0, laz=-28.0)

    elif pose in ("dante_boast", "hero_pose", "walk_smug", "proud_trio"):
        p.update(tp=-8.0, hp=-7.0, hy=math.sin(t * 1.6) * 7.0,
                 lax=-14.0, laz=-26.0, rax=-86.0 + math.sin(t * 3.2) * 8.0, raz=26.0,
                 llx=-6.0, rlx=8.0)
        if pose == "walk_smug":
            cy = math.sin(t * 5.8)
            p.update(yoff=abs(cy) * 0.11, llx=cy * 24.0, rlx=-cy * 24.0, rax=-72.0, raz=20.0)

    elif pose in ("dante_point", "point_dismiss", "charge_cmd", "step_up"):
        p.update(tp=8.0, ty=-12.0, hp=-4.0, hy=10.0,
                 lax=12.0, laz=-16.0, rax=-96.0 + math.sin(t * 7.0) * 6.0, raz=12.0,
                 llx=-10.0, rlx=12.0)

    elif pose in ("dante_rage", "rage_shout", "ult_charge", "dante_ult"):
        sh = math.sin(t * 28.0)
        p.update(yoff=0.08 + abs(sh) * 0.06, tp=-10.0, hp=-14.0, hr=sh * 5.0,
                 lax=-132.0 + sh * 8.0, laz=-34.0, rax=-142.0 - sh * 8.0, raz=34.0,
                 llx=-12.0, rlx=12.0)

    elif pose in ("ult_leap", "air_combo", "hero_escape"):
        hop = math.sin(min(1.0, (dt % 1.4) / 1.4) * math.pi)
        p.update(yoff=0.65 + hop * 1.35, rp=-16.0, tp=14.0,
                 lax=-128.0, laz=-28.0, rax=-152.0, raz=24.0,
                 llx=-34.0, rlx=28.0)

    elif pose in ("ult_slam", "hero_land"):
        slam = ease_out_cubic(min(1.0, dt / 0.45))
        p.update(yoff=lerp(1.4, 0.0, slam), tp=22.0 * slam,
                 lax=-45.0, laz=-26.0, rax=lerp(-160.0, -32.0, slam), raz=18.0,
                 llx=-22.0, rlx=22.0)

    elif pose in ("dante_rebound", "ring_out", "air_panic"):
        spin = t * 240.0
        p.update(yoff=1.4 + abs(math.sin(t * 6.5)) * 1.45,
                 rp=math.sin(t * 9.0) * 34.0, rr=math.cos(t * 8.5) * 44.0,
                 lax=-145.0 + math.sin(t * 24.0) * 28.0, laz=-42.0,
                 rax=-145.0 - math.sin(t * 24.0) * 28.0, raz=42.0,
                 llx=math.sin(t * 22.0) * 38.0, rlx=-math.sin(t * 22.0) * 38.0)

    elif pose in ("shock", "shock_recoil", "shock_stop", "watch_shock", "bruised_edge"):
        sh = math.sin(t * 32.0)
        p.update(yoff=0.05, tp=-12.0, hp=-8.0, hr=sh * 4.5,
                 lax=-78.0 + sh * 10.0, laz=-34.0, rax=-78.0 - sh * 10.0, raz=34.0,
                 llx=-14.0, rlx=14.0)

    elif pose in ("deadpan_stand", "soul_drop", "sit_think", "mia_sad"):
        slump = ease_out_cubic(min(1.0, dt / 0.35))
        p.update(yoff=-0.10 * slump, tp=12.0 * slump, hp=18.0 * slump,
                 lax=12.0, laz=-4.0, rax=12.0, raz=4.0)

    elif pose in ("awkward_shrug", "shrug", "read_card", "pocket_item", "coin_flip", "hat_adjust"):
        sh = math.sin(t * 4.2)
        p.update(tp=4.0, hr=6.0 * math.sin(t * 2.0),
                 lax=-56.0 + sh * 8.0, laz=-28.0, rax=-62.0 - sh * 8.0, raz=28.0)
        if pose == "hat_adjust":
            p.update(rax=-138.0, raz=8.0, hp=-5.0, hy=6.0)
        elif pose in ("coin_flip", "pocket_item"):
            p.update(rax=-88.0 + math.sin(t * 10.0) * 14.0, raz=14.0, hp=6.0)

    elif pose in ("eureka_hop", "swap_snap", "nube_excited", "nube_cast", "gravity_cast"):
        hop = abs(math.sin(t * 7.5)) * 0.38
        p.update(yoff=hop, tp=-6.0, hp=-8.0,
                 lax=-118.0 + math.sin(t * 10.0) * 16.0, laz=-30.0,
                 rax=-138.0 - math.sin(t * 10.0) * 16.0, raz=30.0,
                 llx=-10.0, rlx=10.0)

    elif pose in ("cheer", "victory_pose", "trio_victory", "trio_hype", "beto_celebrate", "mia_cheer", "laugh", "laugh_hold", "beto_laugh"):
        hop = abs(math.sin(t * 8.2)) * 0.42
        w = math.sin(t * 14.0)
        p.update(yoff=hop, tp=-6.0, hp=-8.0, hr=w * 5.0,
                 lax=-152.0 + w * 14.0, laz=-16.0, rax=-152.0 - w * 14.0, raz=16.0,
                 llx=-12.0 * w, rlx=12.0 * w)

    elif pose == "float_upside":
        # Iconic chaotic Nube floating UPSIDE-DOWN beneath the neon Tacos awning (feet near y=5.8, head around y=2.0!)
        bob = math.sin(t * 3.8) * 0.22
        p.update(yoff=6.15 + bob, rr=180.0 + math.sin(t * 2.6) * 7.0,
                 lax=-46.0 + math.sin(t * 6.0) * 14.0, laz=-28.0,
                 rax=-46.0 - math.sin(t * 6.0) * 14.0, raz=28.0,
                 llx=math.sin(t * 5.0) * 16.0, rlx=-math.sin(t * 5.0) * 16.0)

    elif pose == "nube_float":
        # Kiro standing grounded on the rainy alley looking UP in total disbelief at floating Nube!
        p.update(yoff=0.0, tp=-8.0, hp=-26.0, hr=math.sin(t * 3.0) * 4.0,
                 lax=-72.0, laz=-28.0, rax=-82.0, raz=28.0)

    elif pose in ("caged", "nube_caged", "nube_panic", "talk_panic", "vex_cough"):
        sh = math.sin(t * 18.0)
        p.update(yoff=0.05, tp=8.0, hp=6.0, hr=sh * 6.0,
                 lax=-84.0 + sh * 16.0, laz=-22.0, rax=-84.0 - sh * 16.0, raz=22.0)

    elif pose in ("shield_cast", "beto_sacrifice", "beto_show"):
        p.update(tp=12.0, hp=-4.0,
                 lax=-86.0, laz=-24.0, rax=-86.0, raz=24.0,
                 llx=-18.0, rlx=18.0)

    elif pose in ("run_sprint", "walk_rain", "nervous_step"):
        spd = 13.5 if pose == "run_sprint" else 6.8
        cy = math.sin(t * spd)
        amp = 42.0 if pose == "run_sprint" else 22.0
        p.update(yoff=abs(cy) * (0.24 if pose == "run_sprint" else 0.09),
                 tp=16.0 if pose == "run_sprint" else 6.0,
                 llx=cy * amp, rlx=-cy * amp, lax=-cy * amp, rax=cy * amp,
                 laz=-14.0, raz=14.0)

    elif pose in ("vex_cast", "vex_throw", "throw_bomb"):
        th = math.sin(t * 8.0)
        p.update(tp=10.0, ty=-18.0, lax=-42.0, laz=-22.0, rax=-118.0 + th * 28.0, raz=24.0)

    elif pose in ("announce", "explain", "talk_happy", "talk_chill", "beto_chill_talk",
                  "talk_worried", "mia_confess", "mia_plead", "mia_warm", "mia_join", "warm_nod", "kiro_outro", "nube_sneeze"):
        w = math.sin(t * 4.6)
        p.update(tp=4.0, hp=-2.0 + math.sin(t * 3.0) * 4.0, hr=math.sin(t * 2.1) * 4.0,
                 lax=-44.0 + w * 14.0, laz=-20.0, rax=-56.0 - w * 14.0, raz=22.0)
        if pose == "announce":
            p.update(rax=-112.0 + math.sin(t * 5.0) * 10.0, raz=22.0, tp=-4.0)
        elif pose == "kiro_outro":
            p.update(rax=-102.0 + math.sin(t * 9.5) * 14.0, raz=36.0, lax=-22.0, laz=-18.0, hr=4.0)
        elif pose == "nube_sneeze":
            sn = math.sin(t * 14.0)
            p.update(yoff=0.22 + abs(sn) * 0.25, tp=-14.0 + sn * 18.0, hp=-16.0 + sn * 24.0,
                     lax=-120.0, laz=-36.0, rax=-120.0, raz=36.0)
    elif pose == "bounce_land":
        hop = abs(math.sin(t * 9.0)) * 0.7
        p.update(yoff=hop, rp=10.0, lax=-72.0, laz=-30.0, rax=-72.0, raz=30.0)

    # Apply subtle audio-driven head-nod & gesture accents ONLY when directly speaking!
    if speak_en > 0.01 or speak_acc > 0.01:
        p = apply_speech_micro_accents(p, t, speak_en, speak_acc)
    return p


# ===========================================================================
# 3. BESPOKE 7-CHARACTER ROBLOX R6 RENDERER WITH HANDCRAFTED 3D ACCESSORIES!
# ===========================================================================
def draw_ep1_character(eng, char_id, pos, yaw=0.0, pose="idle", t=0.0, dt=0.0,
                       face=None, viseme=None, speak_en=0.0, speak_acc=0.0,
                       face_pop=0.0, prop=None, aura=None, extra_scarf=False, scale=1.0):
    """Draw any of the 7 EP1 cast members with bespoke 3D UGC accessories, hair, weapons & lip-sync."""
    pd = eval_r6_pose(pose, t, dt, speak_en=speak_en, speak_acc=speak_acc)
    xoff, yoff, zoff = pd["xoff"], pd["yoff"], pd["zoff"]
    rp, rr = pd["rp"], pd["rr"]
    tp, ty, tr = pd["tp"], pd["ty"], pd["tr"]
    hp, hy, hr = pd["hp"], pd["hy"], pd["hr"]
    lax, lay, laz = pd["lax"], pd["lay"], pd["laz"]
    rax, ray, raz = pd["rax"], pd["ray"], pd["raz"]
    llx, llz, rlx, rlz = pd["llx"], pd["llz"], pd["rlx"], pd["rlz"]

    root = _trs((pos[0] + xoff, pos[1] + yoff, pos[2] + zoff), (rp, yaw, rr), (scale, scale, scale))
    torso_pivot = root @ _trs((0, 2.0, 0), (tp, ty, tr))

    # Character skin tone, outfits & default faces
    skins = {
        "kiro": (0.99, 0.85, 0.72, 1.0),
        "nube": (0.99, 0.86, 0.76, 1.0),
        "beto": (0.94, 0.78, 0.63, 1.0),
        "mia": (0.99, 0.90, 0.84, 1.0),
        "dante": (0.96, 0.83, 0.70, 1.0),
        "vex": (0.96, 0.84, 0.75, 1.0),
        "rocco": (0.94, 0.78, 0.65, 1.0),
    }
    defaults = {
        "kiro": "kiro_smug", "nube": "nube_happy", "beto": "beto_chill",
        "mia": "mia_cool", "dante": "dante_smug", "vex": "vex_sly", "rocco": "rocco_wise",
    }
    head_c = skins.get(char_id, (0.98, 0.85, 0.73, 1.0))
    torso_tex = eng.cloth[f"{char_id}_torso"]
    arm_tex = eng.cloth[f"{char_id}_arm"]
    leg_tex = eng.cloth[f"{char_id}_leg"]

    base_face_key = face or defaults[char_id]
    face_key = base_face_key if base_face_key in eng.faces else defaults[char_id]

    # Real audio-driven lip-sync (ONLY active when viseme is passed — i.e., direct_dialogue=True!)
    if viseme is not None:
        cand = f"{base_face_key}__m_{viseme}"
        if cand in eng.faces:
            face_key = cand

    # Natural eye blink every ~3.2s when not speaking loudly!
    if viseme in (None, "closed"):
        phase_off = sum(ord(c) for c in char_id) * 0.17
        if ((t + phase_off) % 3.2) < 0.085 and f"{base_face_key}__blink" in eng.faces:
            face_key = f"{base_face_key}__blink"

    # 1. TORSO
    eng.queue("box", torso_pivot @ _trs((0, 1.0, 0), (0, 0, 0), (1.98, 1.98, 0.98)),
              color=(1, 1, 1, 1), tex=torso_tex, spec_str=0.16)

    # Character-specific torso accessories!
    if char_id == "kiro":
        sc_m = torso_pivot @ _trs((0, 1.96, 0.02))
        eng.queue("red_scarf", sc_m, color=(0.78, 0.11, 0.15, 1.0), spec_str=0.18)
        eng.queue("quad", sc_m @ _trs((0.39, -0.96, 0.665), (0, 0, 0), (0.34, 0.34, 1.0)),
                  color=(1, 1, 1, 1), tex=eng.tex["r_badge"], cast_shadow=False, alpha=True)

    elif char_id == "beto":
        # Styled 3D Olive/Orange Mini Backpack!
        bp = torso_pivot @ _trs((0, 1.08, -0.74))
        eng.queue("box", bp @ _trs((0, 0, 0), (0, 0, 0), (1.38, 1.42, 0.56)), color=(0.24, 0.36, 0.22, 1.0), spec_str=0.18)
        eng.queue("box", bp @ _trs((0, 0.44, -0.05), (6, 0, 0), (1.42, 0.48, 0.62)), color=(0.94, 0.48, 0.12, 1.0), spec_str=0.26)
        eng.queue("box", bp @ _trs((0, -0.22, -0.28), (0, 0, 0), (0.94, 0.54, 0.16)), color=(0.34, 0.48, 0.30, 1.0))

    elif char_id == "mia":
        # Sleek Rank-S Frost Strategist Cape + Silver Pauldrons (plus Act 5 Los Sobras red scarf!)
        sway = 10.0 + math.sin(t * 3.4) * 4.5
        cm = torso_pivot @ _trs((0, 1.88, -0.52), (sway, 0, 0))
        eng.queue("box", cm @ _trs((0, -1.35, -0.06), (0, 0, 0), (2.14, 2.70, 0.10)), color=(0.10, 0.18, 0.42, 1.0), spec_str=0.22)
        eng.queue("box", cm @ _trs((0, -2.62, -0.04), (0, 0, 0), (2.16, 0.16, 0.13)), color=(0.44, 0.90, 1.0, 1.0), emissive=0.55)
        for sx in (-1.04, 1.04):
            eng.queue("box", torso_pivot @ _trs((sx, 1.96, 0.0), (0, 0, -sx * 10.0), (0.60, 0.22, 1.08)),
                      color=(0.86, 0.93, 0.99, 1.0), spec_str=0.72)
        if extra_scarf:
            eng.queue("red_scarf", torso_pivot @ _trs((0, 1.96, 0.02)), color=(0.80, 0.12, 0.16, 1.0), spec_str=0.20)

    elif char_id == "dante":
        # Heavy Welded 8kg Golden Pauldrons + Royal Crimson-Gold Solar Cape!
        sway = 12.0 + math.sin(t * 3.8) * 5.0
        cm = torso_pivot @ _trs((0, 1.92, -0.54), (sway, 0, 0))
        eng.queue("box", cm @ _trs((0, -1.42, -0.06), (0, 0, 0), (2.26, 2.86, 0.11)), color=(0.76, 0.12, 0.16, 1.0), spec_str=0.20)
        eng.queue("box", cm @ _trs((0, -2.78, -0.04), (0, 0, 0), (2.28, 0.22, 0.14)), color=(1.0, 0.80, 0.22, 1.0), emissive=0.45)
        for sx in (-1.16, 1.16):
            eng.queue("box", torso_pivot @ _trs((sx, 1.98, 0.0), (0, 0, -sx * 16.0), (0.82, 0.34, 1.24)),
                      color=(0.98, 0.78, 0.20, 1.0), spec_str=0.86, spec_pow=58.0)
            eng.queue("sphere", torso_pivot @ _trs((sx * 1.18, 2.04, 0.44), (0, 0, 0), (0.18, 0.22, 0.14)),
                      color=(1.0, 0.28, 0.22, 1.0), emissive=1.15)

    elif char_id == "vex":
        # Obsidian Shadow Assassin Collar & Flowing Dark-Violet Scarf!
        eng.queue("scarf", torso_pivot @ _trs((0, 1.98, 0.02)), color=(0.48, 0.18, 0.78, 1.0), spec_str=0.26)
        cm = torso_pivot @ _trs((0, 1.84, -0.50), (14.0 + math.sin(t * 4.8) * 6.0, 0, 0))
        eng.queue("box", cm @ _trs((0, -1.20, -0.05), (0, 0, 0), (1.96, 2.38, 0.08)), color=(0.14, 0.10, 0.22, 1.0))

    elif char_id == "rocco":
        # Grand Guild Master Burgundy-Gold Ceremonial Mantle!
        cm = torso_pivot @ _trs((0, 1.90, -0.52), (8.0 + math.sin(t * 2.5) * 3.0, 0, 0))
        eng.queue("box", cm @ _trs((0, -1.35, -0.06), (0, 0, 0), (2.22, 2.72, 0.10)), color=(0.46, 0.08, 0.14, 1.0))
        eng.queue("box", cm @ _trs((0, -2.62, -0.04), (0, 0, 0), (2.24, 0.20, 0.14)), color=(0.98, 0.80, 0.24, 1.0), spec_str=0.72)

    # 2. LEGS
    for side, lx, lz in ((-1, llx, llz), (1, rlx, rlz)):
        leg_m = root @ _trs((side * 0.50, 2.0, 0), (lx, 0, lz))
        eng.queue("box", leg_m @ _trs((0, -1.0, 0), (0, 0, 0), (0.98, 1.98, 0.98)),
                  color=(1, 1, 1, 1), tex=leg_tex, spec_str=0.16)

    # 3. ARMS + PROPS / WEAPONS!
    for side, ax, ay, az in ((-1, lax, lay, laz), (1, rax, ray, raz)):
        arm_m = torso_pivot @ _trs((side * 1.49, 1.82, 0), (ax, ay, az))
        eng.queue("box", arm_m @ _trs((0, -0.82, 0), (0, 0, 0), (0.96, 1.98, 0.96)),
                  color=(1, 1, 1, 1), tex=arm_tex, spec_str=0.16)
        if side == 1 and prop:
            hand_m = arm_m @ _trs((0, -1.72, 0.24), (82, 0, 0))
            if prop == "solar_sword":
                # Dante's Iconic Blazing ESPADA SOLAR with glowing crimson 180g Hilt Crystal!
                eng.queue("cyl", hand_m @ _trs((0, 0.0, 0), (0, 0, 0), (0.22, 1.0, 0.22)), color=(0.24, 0.14, 0.10, 1.0))
                eng.queue("sphere", hand_m @ _trs((0, -0.52, 0), (0, 0, 0), (0.30, 0.30, 0.30)), color=(1.0, 0.82, 0.22, 1.0), emissive=0.75)
                eng.queue("box", hand_m @ _trs((0, 0.48, 0), (0, 0, 0), (1.16, 0.22, 0.28)), color=(1.0, 0.82, 0.22, 1.0), emissive=0.45, spec_str=0.90)
                # THE 180g GLOWING RUBY HILT SWITCH CRYSTAL!
                eng.queue("sphere", hand_m @ _trs((0, 0.48, 0.16), (0, 0, 0), (0.24, 0.28, 0.16)),
                          color=(1.0, 0.22, 0.22, 1.0), emissive=1.85)
                eng.queue("blade", hand_m @ _trs((0, 0.56, 0), (0, 0, 0), (0.52, 3.65, 0.20)),
                          color=(1.0, 0.78, 0.22, 1.0), emissive=1.45, spec_str=0.95, spec_pow=64.0)
            elif prop == "solar_hilt_only":
                # Hilarious moment right after Kiro swaps the 180g switch crystal — blade vanished, glowing green Gomita stuck in hilt!
                eng.queue("cyl", hand_m @ _trs((0, 0.0, 0), (0, 0, 0), (0.22, 1.0, 0.22)), color=(0.24, 0.14, 0.10, 1.0))
                eng.queue("box", hand_m @ _trs((0, 0.48, 0), (0, 0, 0), (1.16, 0.22, 0.28)), color=(0.94, 0.74, 0.20, 1.0), spec_str=0.80)
                eng.queue("sphere", hand_m @ _trs((0, 0.62, 0.06), (0, 0, 0), (0.44, 0.44, 0.44)),
                          color=(0.38, 0.98, 0.46, 0.92), emissive=1.35, alpha=True)
            elif prop == "gomita_150g":
                # Beto's Chekhov's Gun: 150g compressed neon-green bouncy jelly sphere!
                pulse = 1.0 + math.sin(t * 10.0) * 0.07
                eng.queue("sphere", arm_m @ _trs((0, -1.78, 0.34), (0, 0, 0), (0.52 * pulse, 0.52 / pulse, 0.52 * pulse)),
                          color=(0.36, 0.98, 0.48, 0.88), emissive=1.25, spec_str=0.95, alpha=True)
            elif prop == "smoke_bomb":
                eng.queue("sphere", arm_m @ _trs((0, -1.76, 0.32), (0, 0, 0), (0.42, 0.42, 0.42)),
                          color=(0.62, 0.22, 0.96, 1.0), emissive=1.25)
            elif prop == "shadow_dagger":
                eng.queue("blade", hand_m @ _trs((0, 0.36, 0), (0, 0, 0), (0.30, 1.95, 0.12)),
                          color=(0.68, 0.28, 1.0, 1.0), emissive=1.35)
            elif prop == "crystal_crown":
                eng.queue("torus", arm_m @ _trs((0, -1.76, 0.40), (68, 0, 0), (1.8, 1.8, 1.8)),
                          color=(0.54, 0.96, 1.0, 1.0), emissive=1.55)
            elif prop == "mic_staff":
                eng.queue("cyl", hand_m @ _trs((0, 0.45, 0), (0, 0, 0), (0.14, 1.45, 0.14)), color=(0.96, 0.78, 0.24, 1.0), spec_str=0.80)
                eng.queue("sphere", hand_m @ _trs((0, 1.24, 0), (0, 0, 0), (0.38, 0.38, 0.38)), color=(0.24, 0.26, 0.34, 1.0), emissive=0.25)

    # 4. ROBLOX R6 HEAD + CURVED FACE DECAL WRAP WITH ELASTIC POP-BOUNCE!
    eng.queue("cyl", torso_pivot @ _trs((0, 2.02, 0), (0, 0, 0), (0.48, 0.24, 0.48)), color=head_c)
    f_sx, f_sy, f_ox, f_oy = 1.0, 1.0, 0.0, -0.01
    if face_pop > 0.001:
        b = math.sin(face_pop * math.pi) * 0.14
        f_sx = 1.0 + b
        f_sy = 1.0 - b * 0.65
    if any(k in base_face_key for k in ("shock", "panic", "dizzy")):
        f_ox += math.sin(t * 56.0) * 0.016
        f_oy += math.cos(t * 44.0) * 0.010

    head_m = torso_pivot @ _trs((0, 2.59, 0), (hp, hy, hr))
    eng.queue("r6_head", head_m, color=head_c, spec_str=0.34, spec_pow=46.0)
    eng.queue("face_wrap", head_m @ _trs((f_ox, f_oy, 0), (0, 0, 0), (f_sx, f_sy, 1.0)),
              color=(1, 1, 1, 1), tex=eng.faces[face_key], unlit=False, emissive=0.06,
              spec_str=0.04, cast_shadow=False, alpha=True)

    # 5. BESPOKE 3D HAIR & HEADGEAR FOR EVERY CHARACTER!
    if char_id == "kiro":
        fed_pop = 1.0 + (math.sin(face_pop * math.pi) * 0.05 if face_pop > 0.001 else 0.0)
        fed_m = head_m @ _trs((0, 0.30 + (fed_pop - 1.0) * 0.35, 0.01), (-5, 0, -4), (1.03 * fed_pop, 1.0, 1.03 * fed_pop))
        eng.queue("fedora", fed_m, color=(0.14, 0.15, 0.19, 1.0), spec_str=0.34, spec_pow=40.0, double_sided=True)
        eng.queue("fedora_band", fed_m, color=(0.82, 0.13, 0.17, 1.0), spec_str=0.30, spec_pow=36.0)

    elif char_id == "nube":
        # Vibrant teal-emerald anime UGC hair + cute Star Beanie!
        eng.queue("hair_girl", head_m, color=(0.16, 0.78, 0.80, 1.0), tex=eng.tex["hair"], spec_str=0.42, spec_pow=50.0)
        eng.queue("sphere", head_m @ _trs((0, 0.56, -0.02), (0, 0, 0), (1.42, 0.86, 1.42)),
                  color=(0.94, 0.36, 0.42, 1.0), spec_str=0.22)
        eng.queue("torus", head_m @ _trs((0, 0.38, 0.0), (90, 0, 0), (3.12, 3.12, 2.2)),
                  color=(0.98, 0.96, 0.90, 1.0), spec_str=0.22)
        # Cute glowing golden star pin on front of Nube's beanie!
        eng.queue("sphere", head_m @ _trs((0.28, 0.56, 0.64), (0, 0, 0), (0.24, 0.24, 0.12)),
                  color=(1.0, 0.88, 0.24, 1.0), emissive=0.95)

    elif char_id == "beto":
        # Clean classic chestnut Roblox UGC hair (zero eye clipping!) + Olive/Orange Beanie!
        eng.queue("hair_bacon", head_m @ _trs((0, 0.04, -0.05), (0, 0, 0), (1.03, 0.96, 1.03)),
                  color=(0.34, 0.20, 0.12, 1.0), tex=eng.tex["hair"], spec_str=0.30)
        eng.queue("sphere", head_m @ _trs((0, 0.56, -0.04), (0, 0, 0), (1.44, 0.86, 1.44)),
                  color=(0.28, 0.44, 0.24, 1.0), spec_str=0.20)
        eng.queue("torus", head_m @ _trs((0, 0.39, -0.02), (90, 0, 0), (3.16, 3.16, 2.3)),
                  color=(0.96, 0.50, 0.14, 1.0), spec_str=0.26)

    elif char_id == "mia":
        # Sleek midnight-indigo anime hair + swaying ponytail + Sapphire Frost Tiara!
        hc = (0.18, 0.24, 0.52, 1.0)
        eng.queue("hair_sora", head_m, color=hc, tex=eng.tex["hair"], spec_str=0.45, spec_pow=54.0)
        tiara_m = head_m @ _trs((0, 0.62, 0.38), (-14, 0, 0))
        eng.queue("cone", tiara_m @ _trs((0, 0.16, 0), (0, 0, 0), (0.18, 0.44, 0.12)),
                  color=(0.46, 0.92, 1.0, 1.0), emissive=1.15)
        for sx in (-1, 1):
            eng.queue("cone", tiara_m @ _trs((sx * 0.24, 0.08, -0.06), (0, 0, -sx * 24), (0.14, 0.32, 0.10)),
                      color=(0.76, 0.96, 1.0, 1.0), emissive=0.85)
        pony_m = head_m @ _trs((0, 0.42, -0.66), (math.cos(t * 3.1) * 4.0, math.sin(t * 4.2) * 9.0, 0))
        eng.queue("torus", pony_m @ _trs((0, 0, 0.04), (15, 0, 0), (0.98, 0.98, 0.98)),
                  color=(0.36, 0.88, 1.0, 1.0), emissive=0.75)
        eng.queue("hair_sora_pony", pony_m, color=hc, tex=eng.tex["hair"], spec_str=0.45)

    elif char_id == "dante":
        # Radiant Spiky Golden Hair + Ornate Golden Sun Crown!
        eng.queue("hair_spiky", head_m, color=(0.98, 0.78, 0.22, 1.0), tex=eng.tex["hair"], spec_str=0.52, spec_pow=52.0)
        cr_m = head_m @ _trs((0, 0.60, 0.04), (-6, 0, 0))
        eng.queue("torus", cr_m @ _trs((0, 0, 0), (90, 0, 0), (2.90, 2.90, 1.8)),
                  color=(1.0, 0.82, 0.20, 1.0), spec_str=0.90, emissive=0.35)
        for k in range(5):
            a = math.radians(-68 + k * 34)
            eng.queue("cone", cr_m @ _trs((math.sin(a) * 0.56, 0.22, math.cos(a) * 0.56), (0, 0, 0), (0.16, 0.46, 0.14)),
                      color=(1.0, 0.86, 0.26, 1.0), emissive=0.55)

    elif char_id == "vex":
        # Sharp Obsidian-Violet Spiky Hair + Assassin Hood Crown!
        eng.queue("hair_spiky", head_m, color=(0.24, 0.12, 0.42, 1.0), tex=eng.tex["hair"], spec_str=0.45)
        eng.queue("sphere", head_m @ _trs((0, 0.36, -0.20), (0, 0, 0), (1.46, 1.15, 1.24)),
                  color=(0.14, 0.10, 0.22, 1.0), spec_str=0.22)

    elif char_id == "rocco":
        # Distinguished Silver-White Hair (cleanly cleared above eyes!) + Sculpted Friendly White Mustache!
        eng.queue("hair_bacon", head_m @ _trs((0, 0.06, -0.08), (0, 0, 0), (1.04, 0.94, 1.04)),
                  color=(0.86, 0.88, 0.92, 1.0), tex=eng.tex["hair"], spec_str=0.32)
        for sx in (-1, 1):
            eng.queue("sphere", head_m @ _trs((sx * 0.15, -0.15, 0.66), (0, 0, -sx * 16), (0.30, 0.14, 0.14)),
                      color=(0.94, 0.95, 0.98, 1.0), spec_str=0.22)

    # 6. OPTIONAL AURAS (Gold Heroic, Cyan Anti-Gravity, Violet Shadow, Solar Ult!)
    if aura:
        a_col = {
            "gold": (1.0, 0.84, 0.24),
            "cyan": (0.36, 0.94, 1.0),
            "green": (0.38, 0.98, 0.48),
            "purple": (0.72, 0.28, 1.0),
        }.get(aura, (1.0, 0.84, 0.24))
        for k in range(5):
            ph = (t * 2.2 + k * 0.2) % 1.0
            ang = t * 3.4 + k * 1.26
            r = 1.25 + math.sin(ph * math.pi) * 0.45
            eng.queue("sphere", root @ _trs((math.cos(ang) * r, 0.5 + ph * 4.4, math.sin(ang) * r), (0, 0, 0), (0.16, 0.16, 0.16)),
                      color=(*a_col, 0.88), emissive=1.75, cast_shadow=False, alpha=True)


# ===========================================================================
# 4. PER-SCENE CHARACTER STAGING & DYNAMIC MULTI-SHOT CINEMATOGRAPHY (~220 CUTS!)
# ===========================================================================
def _scene_stage_layout(scene: str, bid: str, cast_keys):
    """Returns clean, collision-free (pos, yaw) world slots for Kiro + cast per scene!"""
    # Default spacious theatrical semicircle
    slots = {
        "kiro": ((-1.6, 0.04, 0.6), 24.0),
        "nube": ((-4.2, 0.04, -0.6), 34.0),
        "beto": ((-3.6, 0.04, 1.8), 28.0),
        "mia": ((1.8, 0.04, -1.0), -22.0),
        "dante": ((3.4, 0.04, 0.4), -32.0),
        "vex": ((4.6, 0.04, -1.6), -38.0),
        "rocco": ((0.2, 0.04, -3.4), 0.0),
    }
    if scene == "coliseo":
        slots.update({
            "kiro": ((-2.4, 0.14, 0.8), 46.0),
            "dante": ((2.8, 0.14, 0.4), -48.0),
            "nube": ((-4.8, 0.14, -1.2), 36.0),
            "beto": ((-4.6, 0.14, 2.2), 42.0),
            "mia": ((0.6, 0.14, -4.4), -8.0),
            "rocco": ((0.0, 0.14, -5.8), 0.0),
        })
        if bid in ("B075", "B076"):
            # Dante launched out over the ring rim, Trio cheering center-stage!
            slots["kiro"] = ((0.0, 0.14, 0.6), 8.0)
            slots["nube"] = ((-2.5, 0.14, -0.2), 20.0)
            slots["beto"] = ((2.5, 0.14, -0.2), -20.0)
            slots["mia"] = ((4.6, 0.14, -1.4), -32.0)
            slots["dante"] = ((8.8, 2.2, -3.5), -110.0)
    elif scene == "guild_hall":
        slots.update({
            "kiro": ((-1.8, 0.04, -0.8), 18.0),
            "rocco": ((0.4, 0.04, -4.2), 0.0),
            "dante": ((3.2, 0.04, -1.4), -26.0),
            "mia": ((4.8, 0.04, -2.6), -34.0),
            "vex": ((-4.6, 0.04, -2.4), 32.0),
            "nube": ((-3.8, 0.04, -1.6), 24.0),
            "beto": ((2.6, 0.04, -1.4), -22.0),
        })
        if bid == "B083":
            # Warm Direct-to-Camera Host Outro!
            slots["kiro"] = ((0.0, 0.04, 0.4), 4.0)
            slots["nube"] = ((-3.0, 0.04, -0.8), 22.0)
            slots["beto"] = ((3.1, 0.04, -0.8), -22.0)
            slots["mia"] = ((5.2, 0.04, -1.8), -32.0)
    elif scene == "night_market":
        slots.update({
            "kiro": ((0.2, 0.04, 1.4), 12.0),
            "nube": ((-3.8, 0.04, -1.6), 22.0),
            "beto": ((3.4, 0.04, 0.8), -24.0),
            "vex": ((4.2, 0.04, -2.6), -36.0),
        })
    elif scene == "harbor_cafe":
        slots.update({
            "kiro": ((-1.8, 0.04, 1.4), 24.0),
            "nube": ((-4.2, 0.04, 0.4), 32.0),
            "beto": ((2.4, 0.04, 1.4), -24.0),
            "dante": ((4.0, 0.04, -0.4), -34.0),
            "mia": ((1.4, 0.04, -0.8), -16.0),
        })
        if bid == "B083":
            # Warm Direct-to-Camera Host Outro — all 4 friends cleanly separated with zero arm-over-face overlap!
            slots["kiro"] = ((0.0, 0.04, 1.8), 4.0)
            slots["nube"] = ((-3.5, 0.04, 0.8), 18.0)
            slots["beto"] = ((3.4, 0.04, 0.6), -16.0)
            slots["mia"] = ((6.4, 0.04, 1.2), -26.0)
    elif scene == "lava_bridge":
        slots.update({
            "kiro": ((-1.0, 0.04, 3.4), 162.0 if bid in ("B039", "B040") else 18.0),
            "nube": ((-2.4, 0.04, 2.2), 22.0),
            "beto": ((1.8, 0.04, 3.0), -20.0),
            "vex": ((1.4, 0.04, -2.2), -14.0),
            "dante": ((2.2, 0.04, -8.2), -10.0),
            "rocco": ((0.0, 0.04, -11.0), 0.0),
        })
        if bid in ("B042", "B043", "B044"):
            slots["kiro"] = ((-0.6, 0.04, -8.8), 16.0)
            slots["nube"] = ((-2.6, 0.04, -9.4), 24.0)
            slots["beto"] = ((2.2, 0.04, -9.4), -22.0)
            slots["vex"] = ((2.8, 0.04, -1.5), -20.0)
    elif scene == "starlit_pier":
        # Intimate two-shot by the moonlit ocean pier railing!
        slots.update({
            "kiro": ((-1.55, 0.04, -2.2), 34.0),
            "mia": ((1.55, 0.04, -2.6), -36.0),
        })
    elif scene == "ice_vault":
        slots.update({
            "kiro": ((-1.4, 0.04, 1.4), 20.0),
            "nube": ((-4.8, 0.04, -3.2), 26.0),  # Right inside translucent Ice Cage!
            "beto": ((1.8, 0.04, 0.6), -18.0),
            "dante": ((2.8, 0.04, -3.2), -26.0),
            "vex": ((4.8, 0.04, -1.6), -38.0),
            "rocco": ((0.0, 0.04, -8.4), 0.0),
        })
        if bid == "B062":
            slots["nube"] = ((-2.4, 0.04, -1.0), 22.0)  # Freed from cage!
    return slots


def _clear_camera_ray(cam_pos, cam_tgt, active_chars, slots, focus_char):
    """Ensure NO non-focal character torso or head ever clips in front of the camera lens!"""
    cx, cy, cz = cam_pos
    tx, ty, tz = cam_tgt
    dx, dz = tx - cx, tz - cz
    seg_len2 = dx * dx + dz * dz + 1e-6
    for ch in active_chars:
        if ch == focus_char or ch not in slots:
            continue
        px, _, pz = slots[ch][0]
        # Project blocker onto 2D XZ camera ray segment [0..1]
        u = ((px - cx) * dx + (pz - cz) * dz) / seg_len2
        if -0.08 <= u <= 0.92:
            near_x = cx + dx * max(0.0, u)
            near_z = cz + dz * max(0.0, u)
            dist = math.hypot(px - near_x, pz - near_z)
            if dist < 2.25:
                # Push camera laterally away from the blocking character + slightly higher!
                side = 1.0 if (near_x - px) >= 0.0 else -1.0
                push = (2.45 - dist)
                cx += side * push
                cy = max(cy, 4.65)
                cz += 0.85
    return (cx, cy, cz)


def _choose_camera(scene: str, cam_hint: str, speaker: str, direct: bool, slots: dict,
                   active_chars: list, p: float, dt: float, dur: float, b_idx: int, fx_set: set):
    """
    Dynamic 2-to-3 shot cinematographer per block (~220 unique camera cuts across 15 minutes!):
      - Shot A (0.00..0.44): Establishing / Action frame tailored to cam_hint & scene
      - Shot B (0.44..0.78): Speaker / Reaction Push-in Close-Up (tighter DOF, clean head+torso framing!)
      - Shot C (0.78..1.00): Payoff / Counter-Reaction Angle (or gentle continuous dolly on emotional Starlit Pier!)
    """
    kp = slots["kiro"][0]
    sp_pos = slots.get(speaker, slots["kiro"])[0]

    # Emotional Starlit Pier gets slower, respectful 2-shot cinema framing (never frantic!)
    if scene == "starlit_pier":
        if speaker == "mia" and direct:
            cam_pos = lerp3((0.9, 4.1, 4.2), (1.3, 4.0, 2.9), ease_cubic_in_out(p))
            cam_tgt = (sp_pos[0], 3.75, sp_pos[2])
            return cam_pos, cam_tgt, 40.0, 6.2, 0.76
        cam_pos = lerp3((-0.4, 4.4, 6.4), (0.3, 4.2, 5.0), ease_cubic_in_out(p))
        cam_tgt = (0.0, 3.6, -2.4)
        return cam_pos, cam_tgt, 44.0, 8.2, 0.70

    # Direct-to-camera Act 5 Host Outro (B083) — frames Kiro + Nube + Beto + Mía cleanly!
    if cam_hint == "outro_cta":
        cam_pos = lerp3((0.9, 4.3, 12.2), (0.8, 4.15, 10.8), ease_out_cubic(p))
        cam_tgt = (0.9, 3.55, 0.8)
        return cam_pos, cam_tgt, 45.0, 10.2, 0.62

    # Sub-shot selector: 2 cuts on short (<5.5s) blocks, 3 dynamic cuts on longer blocks!
    if dur < 5.2:
        sub = 0 if p < 0.55 else 1
        sub_p = p / 0.55 if sub == 0 else (p - 0.55) / 0.45
    else:
        if p < 0.42:
            sub, sub_p = 0, p / 0.42
        elif p < 0.76:
            sub, sub_p = 1, (p - 0.42) / 0.34
        else:
            sub, sub_p = 2, (p - 0.76) / 0.24

    sub_e = ease_out_cubic(sub_p)

    # Identify focal character for close-ups from cam_hint or active speaker!
    focus_char = speaker
    for cname in ("dante", "nube", "beto", "mia", "vex", "rocco", "kiro"):
        if cam_hint.startswith(cname) and cname in active_chars:
            focus_char = cname
            break
    fp = slots.get(focus_char, kp)[0]
    # Lift camera target & pull back smoothly on aerial/floating action poses so heads never crop!
    is_aerial = any(w in cam_hint for w in ("nube_high", "flight", "bounce", "ringout", "air")) or ("speedlines" in fx_set and scene == "lava_bridge")
    f_y = 4.95 if is_aerial else 3.80
    dist_pad = 2.4 if is_aerial else 0.0

    # Shot A: Establishing / Scene Hero Angle
    if sub == 0:
        if any(w in cam_hint for w in ("close", "shock", "glare", "gloom", "eureka", "smirk", "snap", "ban", "cage")):
            side_x = -1.4 if fp[0] > 0 else 1.4
            c0 = (fp[0] + side_x, f_y + 0.55, fp[2] + 7.2)
            c1 = (fp[0] + side_x * 0.6, f_y + 0.35, fp[2] + 6.0)
            cp = _clear_camera_ray(lerp3(c0, c1, sub_e), (fp[0], f_y - 0.1, fp[2]), active_chars, slots, focus_char)
            return cp, (fp[0], f_y - 0.1, fp[2]), 40.0, 6.4, 0.74
        else:
            angle_bank = [
                ((0.0, 5.5, 11.8), (0.0, 5.0, 10.2), (0.0, 3.2, -1.0), 46.0),
                ((-4.2, 5.1, 10.8), (-2.6, 4.8, 9.4), (0.3, 3.2, -1.0), 45.0),
                ((4.2, 5.3, 10.8), (2.4, 4.9, 9.4), (-0.3, 3.2, -1.0), 45.0),
                ((0.0, 6.6, 12.6), (0.0, 5.5, 10.4), (0.0, 3.1, -1.8), 47.0),
            ]
            c0, c1, tgt, fv = angle_bank[b_idx % len(angle_bank)]
            if scene == "lava_bridge":
                c0 = (c0[0], 6.4, 13.0)
                c1 = (c1[0], 5.6, 10.8)
                tgt = (0.0, 2.8, -2.0)
            elif scene == "guild_hall" and cam_hint in ("board_99", "hall_trophy", "rocco_ban"):
                c0, c1, tgt = (0.0, 5.6, 10.4), (0.0, 5.3, 8.6), (0.0, 4.6, -7.0)
            return lerp3(c0, c1, sub_e), tgt, fv, 10.6, 0.54

    # Shot B: Dynamic Push-In on Active Speaker / Focal Character (clean chest-up framing, ZERO clipping!)
    elif sub == 1:
        sx = -1.3 if fp[0] > 0.2 else 1.3
        zoom_extra = -0.8 if "whip_zoom" in fx_set else 0.0
        c0 = (fp[0] + sx * 1.2, f_y + 0.50, fp[2] + 7.2 + dist_pad)
        c1 = (fp[0] + sx * 0.65, f_y + 0.30, fp[2] + 5.8 + zoom_extra + dist_pad)
        cp = _clear_camera_ray(lerp3(c0, c1, sub_e), (fp[0], f_y - 0.15, fp[2]), active_chars, slots, focus_char)
        return cp, (fp[0], f_y - 0.15, fp[2]), 39.0, 6.2 + dist_pad, 0.76

    # Shot C: Counter-Reaction / Hero Two-Shot Payoff Angle!
    else:
        if focus_char != "kiro":
            c0 = (kp[0] + 1.3, 4.3, kp[2] + 6.8)
            c1 = (kp[0] + 0.8, 4.15, kp[2] + 5.8)
            cp = _clear_camera_ray(lerp3(c0, c1, sub_e), (kp[0], 3.7, kp[2]), active_chars, slots, "kiro")
            return cp, (kp[0], 3.7, kp[2]), 39.0, 6.2, 0.76
        else:
            c0 = (kp[0] - 1.8, 4.0, kp[2] + 7.8)
            c1 = (kp[0] - 0.9, 4.2, kp[2] + 6.4)
            cp = _clear_camera_ray(lerp3(c0, c1, sub_e), (kp[0] + 0.6, 3.6, kp[2] - 0.6), active_chars, slots, "kiro")
            return cp, (kp[0] + 0.6, 3.6, kp[2] - 0.6), 42.0, 7.2, 0.68


# ===========================================================================
# 5. MAIN EP1 DIRECTOR FRAME EVALUATOR!
# ===========================================================================
def build_ep1_frame(eng, t: float, align: dict, timeline: FastTimelineQuery):
    """Compose the exact 3D set, 7-character rigs, VFX props, retention HUDs & 1-word subtitles at time t."""
    b_idx, blk = timeline.active_block(t)
    bid = blk["id"]
    scene = blk["scene"]
    speaker = blk["speaker"]
    direct = bool(blk.get("direct_dialogue", False))
    cam_hint = blk.get("cam", "med")
    kiro_pose = blk.get("pose", "idle")
    kiro_face = blk.get("kiro_face", "kiro_smug")
    kiro_face2 = blk.get("kiro_face2")
    cast_spec = blk.get("cast", {})
    hud_list = blk.get("hud", [])
    fx_set = set(blk.get("fx", []))

    dur = max(0.25, blk["end"] - blk["start"])
    dt = max(0.0, t - blk["start"])
    p = max(0.0, min(1.0, dt / dur))

    # 1. BUILD ACTIVE 3D SET & LIGHTING MOOD!
    def _draw_crowd(tm, hype=1.0):
        for ci, c in enumerate(eng.crowd):
            bob = abs(math.sin(tm * (4.5 + hype * 2.5) + c["phase"])) * (0.28 * hype)
            eng.draw_crowd_member(c, bob, tm)

    if scene == "coliseo":
        env = build_coliseo(eng, t, fx_set, draw_crowd_fn=_draw_crowd, victory=(bid in ("B075", "B076")))
    elif scene == "guild_hall":
        env = build_guild_hall(eng, t, fx_set, after_win=(int(bid[1:]) >= 77))
    elif scene == "night_market":
        env = build_night_market(eng, t, fx_set)
    elif scene == "harbor_cafe":
        env = build_harbor_cafe(eng, t, fx_set)
    elif scene == "lava_bridge":
        env = build_lava_bridge(eng, t, fx_set, collapsed=(bid in ("B039", "B040", "B041")))
    elif scene == "starlit_pier":
        env = build_starlit_pier(eng, t, fx_set)
    elif scene == "ice_vault":
        env = build_ice_vault(eng, t, fx_set, crown_present=(int(bid[1:]) < 60))
    else:
        env = build_coliseo(eng, t, fx_set)

    # 2. COMPUTE CHARACTER SLOTS & STRICT LIP-SYNC!
    slots = _scene_stage_layout(scene, bid, list(cast_spec.keys()))

    # STRICT LIP-SYNC RULE: ONLY `speaker` gets real lip-sync, and ONLY when `direct_dialogue == True`!
    sp_vis, sp_en, sp_acc = None, 0.0, 0.0
    if direct:
        sp_vis, sp_en, sp_acc, _ = timeline.query_lipsync(t, speaker)

    # Kiro situational face swap halfway through block (with elastic pop bounce!)
    active_kf = kiro_face
    k_fpop = _face_pop(dt)
    if kiro_face2 and p >= 0.50:
        active_kf = kiro_face2
        k_fpop = max(k_fpop, _face_pop(dt - dur * 0.50))

    # Kiro dynamic prop & aura per story beat!
    kiro_prop = None
    kiro_aura = "gold" if "gold_aura" in fx_set else None
    if bid in ("B029", "B030", "B071", "B072", "B073"):
        kiro_prop = "gomita_150g"
    elif bid in ("B060", "B061", "B062"):
        kiro_prop = "crystal_crown"

    k_pos, k_yaw = slots["kiro"]
    draw_ep1_character(
        eng, "kiro", k_pos, yaw=k_yaw, pose=kiro_pose, t=t, dt=dt,
        face=active_kf,
        viseme=sp_vis if (direct and speaker == "kiro") else None,
        speak_en=sp_en if (direct and speaker == "kiro") else 0.0,
        speak_acc=sp_acc if (direct and speaker == "kiro") else 0.0,
        face_pop=k_fpop, prop=kiro_prop, aura=kiro_aura,
    )

    # Draw every cast member present in this block!
    for cname, spec in cast_spec.items():
        if cname not in slots:
            continue
        c_pose, c_face = spec[0], spec[1]
        c_pos, c_yaw = slots[cname]
        c_prop = None
        c_aura = None
        if cname == "dante":
            c_prop = "solar_hilt_only" if bid in ("B074", "B075") else "solar_sword"
            if bid in ("B001", "B003", "B069", "B072", "B073"):
                c_aura = "gold"
        elif cname == "vex":
            c_prop = "smoke_bomb" if c_pose in ("throw_bomb", "vex_throw") else "shadow_dagger"
            c_aura = "purple" if bid in ("B039", "B053") else None
        elif cname == "rocco":
            c_prop = "mic_staff"
        elif cname == "beto" and bid in ("B029", "B030"):
            c_prop = "gomita_150g"
        elif cname == "nube" and c_pose in ("float_upside", "gravity_cast"):
            c_aura = "cyan"

        is_sp = (direct and speaker == cname)
        draw_ep1_character(
            eng, cname, c_pos, yaw=c_yaw, pose=c_pose, t=t, dt=dt,
            face=c_face,
            viseme=sp_vis if is_sp else None,
            speak_en=sp_en if is_sp else 0.0,
            speak_acc=sp_acc if is_sp else 0.0,
            face_pop=_face_pop(dt) if is_sp else 0.0,
            prop=c_prop, aura=c_aura,
            extra_scarf=(cname == "mia" and int(bid[1:]) >= 80),
        )

    # 3. BESPOKE 3D STORYTELLING VFX PROPS (SWAP ARCS, GOMITA BOUNCE, SMOKE, TACO RAIN!)
    if "pop:swap" in hud_list or "swap_zap" in blk.get("sfx", []):
        # Electric glowing cyan SWAP teleport ring & lightning spheres between Kiro and target!
        tgt_pos = slots.get("dante", slots.get("vex", ((2.5, 0.2, 0.0), 0)))[0]
        ring_p = (t * 2.4) % 1.0
        for rp_pos in (k_pos, tgt_pos):
            eng.queue("torus", _trs((rp_pos[0], 0.4 + ring_p * 3.8, rp_pos[2]), (90, t * 180, 0), (6.5, 6.5, 2.2)),
                      color=(0.38, 0.96, 1.0, 0.92), emissive=1.95, cast_shadow=False, alpha=True)
        for k in range(6):
            u = k / 5.0
            ax = lerp(k_pos[0], tgt_pos[0], u)
            ay = 2.6 + math.sin(u * math.pi) * 1.4 + math.sin(t * 48.0 + k * 2.1) * 0.25
            az = lerp(k_pos[2], tgt_pos[2], u)
            eng.queue("sphere", _trs((ax, ay, az), (0, 0, 0), (0.28, 0.28, 0.28)),
                      color=(0.68, 0.98, 1.0, 0.92), emissive=2.10, cast_shadow=False, alpha=True)

    # Act 4 Payoff: Giant Bouncing Neon-Green Gomita under Dante's boot (B074–B075)!
    if bid in ("B074", "B075"):
        sq = 1.0 + math.sin(t * 22.0) * 0.24
        eng.queue("sphere", _trs((2.4, 0.65, 0.4), (0, 0, 0), (1.35 * sq, 1.15 / sq, 1.35 * sq)),
                  color=(0.36, 0.98, 0.46, 0.86), emissive=1.45, spec_str=0.95, alpha=True)

    # Act 5 Gag (B082): Floating Golden Tacos & Bright Green Limones floating up to the ceiling when Nube sneezes!
    if bid == "B082":
        for ti in range(14):
            tx = -4.0 + (ti % 4) * 2.5 + math.sin(t * 3.0 + ti) * 0.45
            ty = 1.6 + ((t * 2.2 + ti * 0.65) % 6.2)
            tz = -2.2 + (ti // 4) * 1.4
            if ti % 2 == 0:
                eng.queue("sphere", _trs((tx, ty, tz), (t * 90 + ti * 22, t * 70, 0), (0.36, 0.28, 0.28)),
                          color=(0.36, 0.90, 0.22, 1.0), emissive=0.22, spec_str=0.65)  # limones!
            else:
                eng.queue("box", _trs((tx, ty, tz), (t * 85 + ti * 25, t * 65 + ti * 31, 18), (0.28, 0.46, 0.74)),
                          color=(0.98, 0.78, 0.24, 1.0), emissive=0.25)  # tacos!

    # 4. DYNAMIC MULTI-SHOT CAMERA & POST-PROCESSING MOOD FX!
    active_chars = ["kiro"] + list(cast_spec.keys())
    cam_pos, cam_tgt, fov, focus_dist, dof_str = _choose_camera(
        scene, cam_hint, speaker, direct, slots, active_chars, p, dt, dur, b_idx, fx_set
    )

    flash = 0.0
    if "flash_hit" in fx_set and dt < 0.26:
        flash = (1.0 - dt / 0.26) * 0.65
    elif "flash_mini" in fx_set and dt < 0.18:
        flash = (1.0 - dt / 0.18) * 0.35
    elif "flash_end" in fx_set and p > 0.78:
        flash = ((p - 0.78) / 0.22) * 0.52

    desat = 0.56 if ("desat" in fx_set or "gloom" in fx_set) else 0.0
    vig_extra = 0.48 if ("vignette" in fx_set or "gloom" in fx_set) else 0.0
    frost_tint = 0.45 if "frost" in fx_set else 0.0
    cam_roll = 0.0
    if "dutch_pos" in fx_set:
        cam_roll = 3.2 * ease_out_cubic(min(1.0, dt / 0.25))
    elif "dutch_neg" in fx_set:
        cam_roll = -3.2 * ease_out_cubic(min(1.0, dt / 0.25))

    if "shake" in fx_set and dt < 0.45:
        mag = 0.20 * (1.0 - dt / 0.45)
        sx, sy = math.sin(t * 78.0) * mag, math.cos(t * 92.0) * mag * 0.8
        cam_pos = (cam_pos[0] + sx, cam_pos[1] + sy, cam_pos[2])
        cam_tgt = (cam_tgt[0] + sx * 0.5, cam_tgt[1] + sy * 0.5, cam_tgt[2])

    # 5. HIGH-RETENTION 2D GPU OVERLAYS (HUDs, COMIC POP-UPS, MOOD FRAMES & 1-WORD SUBTITLES!)
    overlays = []
    if "speedlines" in fx_set:
        overlays.append((eng.tex["speedlines"], 0.0, 0.0, 1.0, 1.0, 0.42))
    if "frost" in fx_set:
        overlays.append((eng.tex["frost_vig"], 0.0, 0.0, 1.0, 1.0, 0.65))
    if "gloom" in fx_set:
        overlays.append((eng.tex["gloom_lines"], 0.0, 0.0, 1.0, 1.0, 0.82))

    # Render block HUD badges cleanly (non-overlapping top/side corners!)
    has_loc = any(h.startswith("loc:") for h in hud_list)
    sc_in = _pop_sc(dt, 0.22)
    for htag in hud_list:
        if htag == "vs_banner":
            # If a location lower-third is also in this block, stagger VS banner cleanly after location bar!
            if has_loc and dt < 3.4:
                continue
            sc_vs = _pop_sc(dt - (3.4 if has_loc else 0.0), 0.22)
            overlays.append((eng.tex["vs_banner"], 0.0, 0.76, 0.46 * sc_vs, 0.175 * sc_vs, 1.0))
        elif htag == "skill_500g":
            overlays.append((eng.tex["skill_500g"], -0.58, 0.77, 0.30 * sc_in, 0.138 * sc_in, 1.0))
        elif htag == "guild_99":
            overlays.append((eng.get_ep1_hud("pill", "GREMIO #99 · LOS SOBRAS", "red"), -0.62, 0.79, 0.26 * sc_in, 0.095 * sc_in, 1.0))
        elif htag == "rewind":
            overlays.append((eng.get_ep1_hud("pill", "⏪ 5 DÍAS ANTES", "cyan"), 0.0, 0.79, 0.26 * sc_in, 0.098 * sc_in, 1.0))
        elif htag == "eureka_bulb":
            pu = 1.0 + math.sin(t * 14.0) * 0.06
            overlays.append((eng.tex["eureka_bulb"], 0.58, 0.58, 0.115 * sc_in * pu, 0.195 * sc_in * pu, 1.0))
        elif htag == "cta_sub":
            pu = 1.0 + math.sin(t * 9.0) * 0.04
            overlays.append((eng.tex["cta"], 0.0, -0.42, 0.22 * sc_in * pu, 0.10 * sc_in * pu, 1.0))
        elif htag.startswith("loc:"):
            loc_title = htag[4:]
            # Location bar enters cleanly during first 3.4s of scene arrival (zero overlap with VS banners!)
            t_hold = 3.0 if ("vs_banner" in hud_list) else 3.9
            fade = min(1.0, max(0.0, (t_hold + 0.45 - dt) / 0.45)) if dt > t_hold else 1.0
            if fade > 0.02:
                overlays.append((eng.get_ep1_hud("loc", loc_title), -0.54, 0.80, 0.36 * sc_in, 0.088 * sc_in, fade))
        elif htag.startswith("round:"):
            overlays.append((eng.get_ep1_hud("pill", htag[6:], "gold"), 0.64, 0.80, 0.24 * sc_in, 0.092 * sc_in, 1.0))
        elif htag.startswith("day:"):
            overlays.append((eng.get_ep1_hud("day", htag[4:]), 0.68, 0.80, 0.17 * sc_in, 0.092 * sc_in, 1.0))
        elif htag.startswith("item:"):
            overlays.append((eng.get_ep1_hud("item", htag[5:]), 0.62, 0.76, 0.24 * sc_in, 0.135 * sc_in, 1.0))
        elif htag.startswith("rank_badge:"):
            overlays.append((eng.get_ep1_hud("pill", htag[11:], "gold"), 0.64, 0.78, 0.22 * sc_in, 0.092 * sc_in, 1.0))
        elif htag.startswith("timer:"):
            parts = htag.split(":")
            t_txt = f"{parts[1]}:{parts[2]}"
            urg = (len(parts) > 3 and parts[3] == "1")
            has_vs = "vs_banner" in hud_list
            tx_pos = (0.76, 0.82) if has_vs else (0.0, 0.82)
            overlays.append((eng.get_ep1_hud("timer", t_txt, urg), tx_pos[0], tx_pos[1], 0.135 * sc_in, 0.095 * sc_in, 1.0))
        elif htag.startswith("pop:"):
            pk = htag[4:]
            pu = 1.0 + math.sin(t * 16.0) * 0.05
            if pk in ("banned", "win"):
                pos_xy = (0.0, 0.78)
                sz = (0.24 * sc_in * pu, 0.15 * sc_in * pu)
            else:
                pos_xy = (0.64, 0.68)
                sz = (0.19 * sc_in * pu, 0.16 * sc_in * pu)
            overlays.append((eng.get_ep1_hud("pop", pk), pos_xy[0], pos_xy[1], sz[0], sz[1], 1.0))

    # 6. KINETIC 1-WORD CENTERED SUBTITLE (SYNCED VIA FASTER-WHISPER!)
    _, aw = timeline.active_word(t)
    if aw is not None:
        dt_w = max(0.0, t - aw["start"])
        hi_boost = 1.09 if aw.get("highlight") else 1.0
        if dt_w < 0.055:
            sc = lerp(0.78, 1.10 * hi_boost, dt_w / 0.055)
        elif dt_w < 0.11:
            sc = lerp(1.10 * hi_boost, hi_boost, (dt_w - 0.055) / 0.055)
        else:
            sc = hi_boost
        sub_tex = eng.get_sub_tex(aw["display"], bool(aw.get("highlight")))
        overlays.append((sub_tex, 0.0, -0.75, 0.43 * sc, 0.19 * sc, 1.0))

    # 7. EXECUTE GPU RENDER PASSES!
    eng.render_frame_env(
        cam_pos=cam_pos,
        cam_target=cam_tgt,
        fov=fov,
        focus_dist=focus_dist,
        dof_str=dof_str,
        env=env,
        flash=flash,
        overlays=overlays,
        cam_roll=cam_roll,
        desat=desat,
        vig_extra=vig_extra,
        frost_tint=frost_tint,
    )
