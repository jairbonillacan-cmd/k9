"""
Authentic Roblox R6 Moon Animator Talking & Lip-Sync Engine (V8).
Features:
  1. Real audio-driven Spanish syllable lip-sync computed from isolated `voice_master.wav`
     + word timestamps in `alignment.json` (zero random sine flickering; clean silence holds;
     snappy ~12-15 Hz Moon Animator stepped mouth transitions on pixel-locked official Roblox eyes!).
  2. Full 3-axis Roblox R6 joint rig (torso pitch/yaw/roll, head pitch/yaw/roll, arms X/Y/Z
     with properly outward-flared shoulders, grounded leg weight shifts).
  3. True Moon Animator keyframe interpolation (`ease_in_out`, `ease_out_cubic`, `ease_out_back`
     snappy overshoot + clean pose holds!) plus subtle audio-synced head-nod & gesture accents
     ONLY when the character is actively speaking!
"""
import math
import unicodedata
import wave
import numpy as np


# ---------------------------------------------------------------------------
# EASING CURVES (AUTHENTIC ROBLOX MOON ANIMATOR FEEL!)
# ---------------------------------------------------------------------------
def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def ease_cubic_in_out(t: float) -> float:
    t = _clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_cubic(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float, s: float = 1.45) -> float:
    """Snappy Roblox Moon Animator overshoot-and-settle curve!"""
    t = _clamp01(t)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def ease_in_out_quad(t: float) -> float:
    t = _clamp01(t)
    return 2 * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 2) / 2


EASERS = {
    "linear": _clamp01,
    "in_out": ease_cubic_in_out,
    "out_cubic": ease_out_cubic,
    "out_back": ease_out_back,
    "quad": ease_in_out_quad,
}


# ---------------------------------------------------------------------------
# FULL ROBLOX R6 POSE DICTIONARY + KEYFRAME EVALUATOR
# Coordinate conventions (character facing +Z, camera at +Z):
#   side = -1 arm (viewer's left / character right): laz < 0 flares OUTWARD, laz > 0 INWARD
#   side = +1 arm (viewer's right / character left, weapon hand): raz > 0 flares OUTWARD, raz < 0 INWARD
#   ax < 0 raises arm FORWARD (+Z); ax > 0 swings BACKWARD (-Z)
#   tp > 0 leans torso FORWARD; ty > 0 twists toward +X; tr > 0 leans torso toward -X
#   hp > 0 nods head DOWN; hy > 0 turns head toward +X; hr > 0 tilts head top toward -X
# ---------------------------------------------------------------------------
BASE_R6_POSE = {
    "yoff": 0.0, "xoff": 0.0, "zoff": 0.0,
    "rp": 0.0, "rr": 0.0,                    # Whole-body R6 pitch & cartoon sideways tilt (Baam signature!)
    "tp": 0.0, "ty": 0.0, "tr": 0.0,
    "hp": 0.0, "hy": 0.0, "hr": 0.0,
    "lax": 4.0, "lay": 0.0, "laz": -7.0,
    "rax": 4.0, "ray": 0.0, "raz": 7.0,
    "llx": 0.0, "llz": -2.0,
    "rlx": 0.0, "rlz": 2.0,
}


def make_pose(**overrides) -> dict:
    p = dict(BASE_R6_POSE)
    p.update(overrides)
    return p


def blend_poses(p0: dict, p1: dict, f: float) -> dict:
    out = {}
    for k in BASE_R6_POSE:
        v0 = p0.get(k, BASE_R6_POSE[k])
        v1 = p1.get(k, BASE_R6_POSE[k])
        out[k] = v0 + (v1 - v0) * f
    return out


def eval_keyframes(dt: float, keyframes) -> dict:
    """
    Evaluate a Moon Animator-style keyframe track:
      keyframes = [(time_sec, pose_dict, easing_name_to_this_keyframe), ...]
    Supports clean pose holds (identical consecutive keyframes) and snappy overshoot transitions!
    """
    if not keyframes:
        return dict(BASE_R6_POSE)
    if dt <= keyframes[0][0]:
        return make_pose(**keyframes[0][1])
    if dt >= keyframes[-1][0]:
        return make_pose(**keyframes[-1][1])
    for i in range(len(keyframes) - 1):
        t0, p0, _ = keyframes[i]
        t1, p1, ease_name = keyframes[i + 1]
        if t0 <= dt <= t1:
            span = max(1e-4, t1 - t0)
            u = (dt - t0) / span
            ef = EASERS.get(ease_name, ease_cubic_in_out)(u)
            return blend_poses(make_pose(**p0), make_pose(**p1), ef)
    return make_pose(**keyframes[-1][1])


# ---------------------------------------------------------------------------
# REAL AUDIO + SPANISH PHONEME LIP-SYNC ENGINE (FROM voice_master.wav!)
# ---------------------------------------------------------------------------
def _strip_accents(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s.lower())
        if unicodedata.category(c) != "Mn"
    )


def _word_to_viseme_seq(word: str) -> list:
    """
    Convert a Spanish word into a clean sequence of Roblox viseme tokens:
      'open'  -> A (wide Roblox open mouth)
      'round' -> O, U (classic Roblox O mouth)
      'small' -> E, I, S, T, N, L, R, etc. (parted teeth/narrow Roblox mouth)
      'closed'-> M, B, P (brief bilabial lip press!)
    Spanish orthography is ~98% phonetic, so syllable-weighted mapping syncs tightly!
    """
    clean = "".join(c for c in _strip_accents(word) if c.isalpha())
    if not clean:
        return ["small"]
    seq = []
    i = 0
    n = len(clean)
    while i < n:
        ch = clean[i]
        if ch == "a":
            seq.extend(["open", "open"])
        elif ch in ("o", "u"):
            # Silent 'u' in 'que', 'qui', 'gue', 'gui' -> don't round mouth!
            prev_c = clean[i - 1] if i > 0 else ""
            next_c = clean[i + 1] if i + 1 < n else ""
            if ch == "u" and prev_c in ("q", "g") and next_c in ("e", "i"):
                pass
            else:
                seq.extend(["round", "round"])
        elif ch in ("e", "i", "y"):
            seq.extend(["small", "small"])
        elif ch in ("m", "b", "p"):
            seq.append("closed")
        elif ch in ("h",):
            pass  # Silent Spanish H!
        else:
            seq.append("small")
        i += 1
    return seq if seq else ["small"]


class VoiceLipSync:
    """
    Precomputes exact 60Hz vocal RMS envelope, speech-onset accents, and Spanish phoneme visemes
    directly from `voice_master.wav` + `alignment.json` for zero-latency per-frame queries!
    """
    def __init__(self, voice_wav_path: str, align: dict):
        self.align = align
        self.words = align["words"]
        self.lines = align["lines"]
        self.env_fps = 60.0

        # 1. Load isolated 48kHz voice track and extract smooth 60Hz vocal RMS envelope
        with wave.open(voice_wav_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            nf = wf.getnframes()
            raw = np.frombuffer(wf.readframes(nf), dtype=np.int16).astype(np.float32) / 32768.0
            if ch > 1:
                raw = raw.reshape(-1, ch).mean(axis=1)

        dur = nf / float(sr)
        n_steps = int(math.ceil(dur * self.env_fps)) + 2
        win_half = int(sr * 0.016)  # 32ms crisp syllable window
        env = np.zeros(n_steps, dtype=np.float32)
        for k in range(n_steps):
            c = int((k / self.env_fps) * sr)
            a0 = max(0, c - win_half)
            a1 = min(len(raw), c + win_half)
            if a1 > a0:
                seg = raw[a0:a1]
                env[k] = float(np.sqrt(np.mean(seg * seg)))

        # Normalize using 95th percentile of active speech so Sora, Kiro, Tomi all drive cleanly
        active_vals = env[env > 0.015]
        ref_scale = float(np.percentile(active_vals, 92)) if len(active_vals) > 10 else 0.18
        self.env = np.clip(env / max(0.05, ref_scale), 0.0, 1.35)

        # Precompute word viseme sequences
        self.word_visemes = [_word_to_viseme_seq(w.get("word", "")) for w in self.words]

    def _rms_at(self, t: float) -> float:
        idx = int(round(t * self.env_fps))
        if idx < 0 or idx >= len(self.env):
            return 0.0
        return float(self.env[idx])

    def query(self, t: float, speaker: str):
        """
        Return (viseme, energy, accent, active_word) for `speaker` ("kiro", "sora", "tomi") at time t:
          - viseme: "closed" | "small" | "open" | "round" (snappy ~15Hz stepped Moon Animator cadence)
          - energy: smooth vocal intensity [0..1] (0 during silences or when someone else speaks)
          - accent: crisp beat pulse [0..1] peaking right on stressed/highlighted word onsets!
        """
        # Quantize mouth lookup slightly to 15 Hz (holds each mouth shape cleanly for >= 2 frames @ 30fps!)
        t_q = math.floor(t * 15.0) / 15.0

        # Find active word matching this speaker
        w_idx = -1
        for idx, w in enumerate(self.words):
            if w["start"] - 0.025 <= t <= w["end"] + 0.045:
                if w["speaker"] == speaker:
                    w_idx = idx
                break

        rms = self._rms_at(t)
        rms_q = self._rms_at(t_q)

        # Also check if inside speaker's active line even in brief trailing phoneme tail
        in_speaker_line = False
        for ln in self.lines:
            if ln["speaker"] == speaker and ln["start"] - 0.02 <= t <= ln["end"] + 0.04:
                in_speaker_line = True
                break

        if not in_speaker_line:
            return (None, 0.0, 0.0, None)

        energy = _clamp01((rms - 0.08) / 0.65)

        # Compute crisp onset accent pulse at word start (stronger on highlighted/emphatic words!)
        accent = 0.0
        active_w = None
        if w_idx >= 0:
            active_w = self.words[w_idx]
            dt_w = max(0.0, t - active_w["start"])
            # Snappy 45ms attack -> 190ms decay!
            if dt_w < 0.045:
                pulse = dt_w / 0.045
            elif dt_w < 0.24:
                pulse = 1.0 - (dt_w - 0.045) / 0.195
            else:
                pulse = 0.0
            weight = 1.0 if active_w.get("highlight", False) else 0.52
            accent = pulse * weight * min(1.0, 0.35 + energy)

        # Gate real silence (pauses between sentences/clauses settle cleanly back onto the character's iconic rest face!)
        if rms_q < 0.09 or w_idx < 0:
            return (None, energy, accent, active_w)

        w = self.words[w_idx]
        seq = self.word_visemes[w_idx]
        dur = max(0.06, w["end"] - w["start"])
        prog = _clamp01((t_q - w["start"]) / dur)
        pos = min(len(seq) - 1, int(prog * len(seq)))
        vis = seq[pos]

        # Modulate openness with actual waveform energy (soft syllable won't over-open; loud exclamation pops open!)
        if vis == "open" and rms_q < 0.24:
            vis = "small"
        elif vis == "small" and rms_q > 0.78 and w.get("highlight", False):
            vis = "open"
        return (vis, energy, accent, active_w)


# ---------------------------------------------------------------------------
# AUTHENTIC ROBLOX R6 SPEECH-ACTING CHOREOGRAPHY TRACKS (MOON ANIMATOR STYLE!)
# Every dialogue beat has purposeful asymmetric Roblox R6 poses, crisp holds,
# expressive head tilts, torso twists, and audio-synced stressed-word accents!
# ---------------------------------------------------------------------------
def apply_speech_micro_accents(pose: dict, t: float, energy: float, accent: float,
                               gesture_arm: str = "right", intensity: float = 1.0) -> dict:
    """
    Layer subtle, organic Roblox R6 acting accents ONLY when the character is actually speaking:
      - Gentle breathing when silent (zero frantic bouncing!)
      - Crisp subtle head nod & slight shoulder lift right on stressed syllables (`accent`)
      - Zero continuous sine-wave arm flailing!
    """
    p = dict(pose)
    # Natural calm breathing (tiny chest pitch + subtle arm settle)
    breath = math.sin(t * 2.4)
    p["tp"] += breath * 0.8
    p["hp"] += math.sin(t * 1.9 + 0.6) * 0.9

    if energy > 0.02 or accent > 0.01:
        # Subtle crisp emphasis nod on stressed words (NOT robotic metronome!)
        p["hp"] += accent * 4.8 * intensity
        p["tp"] += accent * 2.2 * intensity
        # Micro secondary motion on the active gesturing arm
        if gesture_arm == "right":
            p["rax"] -= accent * 7.5 * intensity
            p["raz"] += accent * 3.0 * intensity
        elif gesture_arm == "left":
            p["lax"] -= accent * 7.5 * intensity
            p["laz"] -= accent * 3.0 * intensity
        elif gesture_arm == "both":
            p["lax"] -= accent * 5.5 * intensity
            p["rax"] -= accent * 5.5 * intensity
            p["laz"] -= accent * 3.2 * intensity
            p["raz"] += accent * 3.2 * intensity
    return p


def build_talking_pose(act_name: str, dt: float, t: float, energy: float, accent: float) -> dict:
    """
    Baam-tier exaggerated Moon Animator R6 acting choreography!
    Uses whole-body lean/roll (`rp`, `rr`), dynamic comic pop-hops (`yoff`), bold head cocks (`±14°..±22°`),
    and clean outward shoulder sweeps (`laz < 0`, `raz > 0`) matching @Baamcito's real animated comedy rhythm!
    """
    # 1. KIRO SHOT 1b ("siendo el último de trescientos... y le gané") — bold sideways swagger smirk!
    if act_name == "kiro_hook_win":
        kfs = [
            (0.00, dict(rr=2, tp=6, ty=10, tr=-3, hp=-3, hy=-8, hr=-6, lax=18, laz=-16, rax=-56, raz=14, llx=-10, rlx=12), "in_out"),
            # "y le gané" — big confident sideways swagger tilt + raised sword + cocked head!
            (0.48, dict(yoff=0.14, rr=-11, tp=0, ty=-14, tr=-5, hp=-6, hy=10, hr=-18, lax=-42, lay=-12, laz=-34, rax=-82, ray=14, raz=26, llx=-8, rlx=10), "out_back"),
            (0.78, dict(yoff=0.02, rr=-9,  tp=1, ty=-12, tr=-4, hp=-5, hy=8,  hr=-16, lax=-36, lay=-10, laz=-30, rax=-78, ray=12, raz=24, llx=-8, rlx=10), "out_cubic"),
            (1.40, dict(yoff=0.00, rr=-8,  tp=1, ty=-12, tr=-4, hp=-4, hy=8,  hr=-15, lax=-34, lay=-10, laz=-28, rax=-74, ray=12, raz=22, llx=-8, rlx=10), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "left", 0.90)

    # 2. KIRO SHOT 3 ("Yo soy Kiro, puesto trescientos. El peor de toda la academia.")
    elif act_name == "kiro_intro_rank300":
        kfs = [
            (0.00, dict(rr=-4, tp=3, ty=10, hp=0, hy=-6, hr=8, lax=-38, lay=22, laz=-14, rax=8, raz=12), "in_out"),
            # "Yo soy Kiro" — charismatic proud lean + chest gesture + head tilt!
            (0.30, dict(yoff=0.12, rr=-7, tp=6, ty=14, tr=-4, hp=-4, hy=-8, hr=-12, lax=-54, lay=30, laz=-12, rax=12, raz=18), "out_back"),
            (0.88, dict(yoff=0.00, rr=-5, tp=4, ty=12, tr=-3, hp=-2, hy=-6, hr=-10, lax=-48, lay=26, laz=-14, rax=10, raz=16), "in_out"),
            # "puesto trescientos" — dramatic sideways lean gesturing back at the board behind him!
            (1.22, dict(rr=9, tp=2, ty=-18, tr=5, hp=4, hy=-22, hr=12, lax=10, laz=-14, rax=-62, ray=20, raz=40), "out_back"),
            (1.88, dict(rr=8, tp=2, ty=-16, tr=4, hp=4, hy=-18, hr=10, lax=10, laz=-14, rax=-56, ray=18, raz=36), "in_out"),
            # "El peor de toda la academia" — HUGE Baam comic sideways flop-shrug!
            (2.18, dict(yoff=-0.06, rr=12, tp=-5, ty=4, tr=4, hp=6, hy=4, hr=-18, lax=-38, lay=-14, laz=-44, rax=-38, ray=14, raz=44, llz=-6, rlz=6), "out_back"),
            (3.20, dict(yoff=-0.04, rr=10, tp=-4, ty=4, tr=3, hp=7, hy=4, hr=-16, lax=-32, lay=-12, laz=-40, rax=-32, ray=12, raz=40, llz=-6, rlz=6), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "both", 0.75)

    # 3. KIRO SHOT 4 ("Pero el último tiene una regla: puede retar a quien quiera.")
    elif act_name == "kiro_challenge_point":
        kfs = [
            (0.00, dict(rp=2, rr=4, tp=4, ty=-12, hp=0, hy=8, hr=6, lax=12, laz=-14, rax=-46, raz=20), "in_out"),
            (0.42, dict(yoff=0.18, rp=6, rr=-6, tp=8, ty=-16, tr=-4, hp=-5, hy=12, hr=-10, lax=18, laz=-20, rax=-74, raz=28, llx=-8, rlx=10), "out_back"),
            (1.00, dict(yoff=0.00, rp=4, rr=-4, tp=6, ty=-12, tr=-3, hp=-3, hy=10, hr=-8, lax=16, laz=-18, rax=-64, raz=24, llx=-8, rlx=10), "in_out"),
            # "puede retar a quien quiera" — EXPLOSIVE R6 challenge lunge & point straight at Sora!
            (1.32, dict(yoff=0.22, rp=10, rr=-9, tp=12, ty=16, tr=-5, hp=-6, hy=-10, hr=-12, lax=28, laz=-24, rax=-106, ray=6, raz=10, llx=-16, rlx=18), "out_back"),
            (1.62, dict(yoff=0.00, rp=8,  rr=-7, tp=10, ty=14, tr=-4, hp=-4, hy=-8,  hr=-10, lax=24, laz=-20, rax=-100, ray=6, raz=10, llx=-14, rlx=16), "out_cubic"),
            (2.50, dict(yoff=0.00, rp=7,  rr=-6, tp=9,  ty=14, tr=-4, hp=-4, hy=-8,  hr=-9,  lax=22, laz=-20, rax=-98,  ray=6, raz=10, llx=-14, rlx=16), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "right", 0.80)

    # 4. SORA SHOT 5 ("¿Tú? ... No duras ni cinco segundos.") — Regina-tier regal disdain!
    elif act_name == "sora_cold_dismiss":
        kfs = [
            (0.00, dict(rr=4, tp=-3, ty=-14, tr=4, hp=-8, hy=14, hr=14, lax=8, laz=-12, rax=-44, raz=14, llx=-4, rlx=6), "in_out"),
            (0.32, dict(rr=7, tp=-5, ty=-16, tr=5, hp=-9, hy=16, hr=18, lax=8, laz=-14, rax=-46, raz=16, llx=-4, rlx=6), "out_back"),
            (0.66, dict(rr=6, tp=-4, ty=-14, tr=4, hp=-8, hy=14, hr=16, lax=8, laz=-14, rax=-45, raz=16, llx=-4, rlx=6), "in_out"),
            # "No duras ni cinco segundos." — swagger sideways tilt + crisp dismissive sweep!
            (0.94, dict(rr=-9, tp=3, ty=14, tr=-5, hp=-4, hy=-8, hr=-12, lax=-68, lay=-20, laz=-42, rax=-38, raz=16, llx=-4, rlx=6), "out_back"),
            (1.48, dict(rr=-7, tp=2, ty=16, tr=-4, hp=-4, hy=-10, hr=-10, lax=-42, lay=-22, laz=-34, rax=-38, raz=16, llx=-4, rlx=6), "in_out"),
            (2.00, dict(rr=-4, tp=1, ty=10, tr=-2, hp=-3, hy=-6, hr=-6, lax=6, laz=-12, rax=-42, raz=14, llx=-4, rlx=6), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "left", 0.65)

    # 5. KIRO SHOT 6 ("Me dio tres días y una espada de madera.") — comical lean inspecting tiny sword!
    elif act_name == "kiro_inspect_wood_sword":
        kfs = [
            (0.00, dict(rr=-4, tp=3, ty=10, hp=6, hy=14, hr=-8, lax=10, laz=-14, rax=-72, ray=-10, raz=20), "in_out"),
            (0.52, dict(rr=-10, tp=2, ty=16, tr=-4, hp=8, hy=22, hr=-18, lax=-24, laz=-26, rax=-88, ray=-14, raz=26), "out_back"),
            (1.12, dict(yoff=0.06, rr=10, tp=-2, ty=-4, tr=4, hp=0, hy=-6, hr=16, lax=-24, lay=-10, laz=-32, rax=-68, ray=4, raz=22), "out_back"),
            (1.90, dict(yoff=0.00, rr=8, tp=-1, ty=-2, tr=3, hp=2, hy=-4, hr=14, lax=-20, lay=-8, laz=-28, rax=-64, ray=4, raz=20), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "left", 0.70)

    # 6. TOMI SHOT 9 ("¡Kiro, eso no sirve! Ella congela el piso antes del segundo diez.")
    elif act_name == "tomi_panic_warn":
        kfs = [
            # "¡Kiro, eso no sirve!" — jumps & leans WAY forward waving arms wide!
            (0.00, dict(yoff=0.22, rp=8, rr=-8, tp=10, ty=-12, hp=-5, hy=10, hr=-12, lax=-66, laz=-36, rax=-66, raz=36, llx=-8, rlx=10), "out_back"),
            (0.32, dict(yoff=0.00, rp=10, rr=9, tp=14, ty=10, tr=5, hp=-6, hy=-8, hr=14, lax=-88, laz=-48, rax=-88, raz=48, llx=-10, rlx=12), "out_back"),
            (0.86, dict(yoff=0.00, rp=8, rr=6, tp=10, ty=6, tr=3, hp=-4, hy=-4, hr=10, lax=-72, laz=-40, rax=-74, raz=40, llx=-8, rlx=10), "in_out"),
            # "Ella congela el piso" — leans way down gesturing dramatically at the floor!
            (1.24, dict(rp=14, rr=-9, tp=18, ty=-14, tr=-5, hp=22, hy=12, hr=-14, lax=-38, laz=-30, rax=-52, ray=14, raz=26, llx=-12, rlx=14), "out_back"),
            (1.86, dict(rp=12, rr=-7, tp=15, ty=-12, tr=-4, hp=18, hy=10, hr=-10, lax=-32, laz=-26, rax=-46, ray=12, raz=24, llx=-12, rlx=14), "in_out"),
            # "antes del segundo diez" — COMIC JUMP throwing both arms sky-wide in total panic!
            (2.18, dict(yoff=0.34, rp=-8, rr=10, tp=-8, ty=6, tr=4, hp=-8, hy=-6, hr=16, lax=-142, laz=-42, rax=-142, raz=42, llx=10, rlx=-10), "out_back"),
            (2.55, dict(yoff=0.04, rp=-5, rr=7,  tp=-5, ty=4, tr=3, hp=-6, hy=-4, hr=12, lax=-128, laz=-38, rax=-128, raz=38, llx=6, rlx=-6), "out_cubic"),
            (3.00, dict(yoff=0.00, rp=-4, rr=5,  tp=-4, ty=4, tr=2, hp=-4, hy=-4, hr=10, lax=-122, laz=-36, rax=-122, raz=36, llx=4, rlx=-4), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "both", 0.95)

    # 7. KIRO SHOT 10 ("Ahí lo entendí. Nadie le gana porque todos se resbalan en su hielo.")
    #    Pop-hop Eureka -> EXACT User Image 3 ("grupo") cheeky sideways lean `-w-`!!
    elif act_name == "kiro_eureka_explain":
        kfs = [
            (0.00, dict(rr=4, tp=-2, ty=8, hp=2, hy=6, hr=6, lax=8, laz=-14, rax=-46, raz=16), "in_out"),
            # "Ahí lo entendí." — SNAPPY BAAM POP-HOP LIGHTBULB!
            (0.28, dict(yoff=0.32, rp=-4, rr=-10, tp=-6, ty=-12, tr=-5, hp=-8, hy=8, hr=-16, lax=-126, lay=-12, laz=-30, rax=-48, raz=22, llx=8, rlx=-8), "out_back"),
            (0.65, dict(yoff=0.00, rp=-2, rr=-8,  tp=-4, ty=-10, tr=-4, hp=-6, hy=6, hr=-14, lax=-114, lay=-10, laz=-26, rax=-46, raz=20), "out_cubic"),
            (1.05, dict(yoff=0.00, rp=-2, rr=-7,  tp=-4, ty=-10, tr=-3, hp=-5, hy=6, hr=-12, lax=-108, lay=-10, laz=-24, rax=-46, raz=20), "in_out"),
            # "Nadie le gana porque todos se resbalan en su hielo" — EXACT User Image 3 sly sideways swagger lean!!
            (1.38, dict(yoff=0.10, rp=4, rr=15, tp=6, ty=16, tr=6, hp=-2, hy=-12, hr=18, lax=-64, lay=-20, laz=-46, rax=-62, ray=14, raz=30, llz=-6, rlz=6), "out_back"),
            (2.12, dict(yoff=0.00, rp=5, rr=-12, tp=6, ty=-10, tr=-5, hp=-3, hy=8, hr=-16, lax=-48, lay=-14, laz=-38, rax=-72, ray=16, raz=32, llz=-4, rlz=4), "out_back"),
            (3.10, dict(yoff=0.00, rp=4, rr=-10, tp=5, ty=-8,  tr=-4, hp=-2, hy=6, hr=-14, lax=-42, lay=-12, laz=-34, rax=-66, ray=14, raz=28, llz=-4, rlz=4), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "left", 0.90)

    # 8. SORA SHOT 17 ("¿Qué? ¿Cómo no te caes?!") — violent recoil stagger + frantic disbelief!
    elif act_name == "sora_shock_stammer":
        kfs = [
            (0.00, dict(yoff=0.22, rp=-12, rr=10, tp=-16, ty=-10, tr=5, hp=-10, hy=8, hr=14, lax=-84, laz=-38, rax=-56, raz=28, llx=14, rlx=-16), "out_back"),
            (0.38, dict(yoff=0.00, rp=-8,  rr=7,  tp=-12, ty=-6,  tr=3, hp=-6,  hy=4, hr=10, lax=-72, laz=-34, rax=-50, raz=24, llx=10, rlx=-12), "out_cubic"),
            # "¿Cómo no te caes?!" — lunges forward shaking head frantically!
            (0.66, dict(rp=8, rr=-9, tp=10, ty=14, tr=-5, hp=8, hy=-16, hr=-14, lax=-94, lay=10, laz=-24, rax=-46, raz=20, llx=-10, rlx=12), "out_back"),
            (0.95, dict(rp=9, rr=7,  tp=10, ty=10, tr=4,  hp=8, hy=14,  hr=12,  lax=-84, lay=8,  laz=-28, rax=-46, raz=20, llx=-10, rlx=12), "out_cubic"),
            (1.35, dict(rp=7, rr=-4, tp=8,  ty=8,  tr=-2, hp=6, hy=-6,  hr=-8,  lax=-78, lay=6,  laz=-26, rax=-48, raz=20, llx=-8,  rlx=10), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "left", 0.90)

    # 9. KIRO SHOT 20-21 ("¿Y qué puesto me dieron...?" -> "Subí del 300... al 299.")
    elif act_name == "kiro_rank299_twist":
        kfs = [
            # L20 — HYPED proud bouncy presenter!
            (0.00, dict(yoff=0.20, rr=-8, tp=-4, ty=-12, tr=-4, hp=-6, hy=8, hr=-14, lax=-66, laz=-40, rax=-72, raz=42), "out_back"),
            (0.45, dict(yoff=0.02, rr=9,  tp=-5, ty=10,  tr=4,  hp=-7, hy=-6, hr=15, lax=-88, laz=-46, rax=-92, raz=48), "out_back"),
            (1.15, dict(yoff=0.14, rr=-8, tp=-4, ty=-8,  tr=-3, hp=-5, hy=6,  hr=-13, lax=-68, laz=-40, rax=-74, raz=42), "out_back"),
            (1.92, dict(yoff=0.00, rr=-5, tp=-2, ty=-6,  tr=-2, hp=-4, hy=4,  hr=-8,  lax=-58, laz=-34, rax=-62, raz=36), "in_out"),
            # L21 (~2.15s) — INSTANT SOUL-LEAVING-BODY BAAM DEADPAN DROP!!
            (2.26, dict(yoff=-0.10, rp=6, rr=0, tp=8, ty=0, tr=0, hp=10, hy=0, hr=0, lax=8, laz=-10, rax=8, raz=10), "out_cubic"),
            (3.12, dict(yoff=-0.10, rp=6, rr=0, tp=9, ty=0, tr=0, hp=11, hy=0, hr=0, lax=8, laz=-10, rax=8, raz=10), "in_out"),
            # "al doscientos noventa y nueve" — hilarious tilted low Roblox deadpan shrug!
            (3.45, dict(yoff=-0.06, rp=2, rr=10, tp=4, ty=6, tr=4, hp=6, hy=-6, hr=-16, lax=-30, laz=-40, rax=-30, raz=40), "out_back"),
            (4.70, dict(yoff=-0.06, rp=2, rr=9,  tp=4, ty=6, tr=3, hp=7, hy=-6, hr=-14, lax=-26, laz=-36, rax=-26, raz=36), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "both", 0.65)

    # 10. TOMI SHOT 22 ("¡Oye! ¡Ahora el último soy yo!") — PEAK BAAM COMEDY OUTRAGE!
    elif act_name == "tomi_last_outrage":
        kfs = [
            # "¡Oye!" — lunges sharply sideways toward Kiro pointing accusingly!
            (0.00, dict(yoff=0.18, rp=10, rr=12, tp=12, ty=-18, tr=6, hp=-5, hy=-16, hr=12, lax=-106, lay=10, laz=-16, rax=16, raz=22, llx=-10, rlx=12), "out_back"),
            (0.36, dict(yoff=0.00, rp=8,  rr=10, tp=10, ty=-14, tr=5, hp=-4, hy=-12, hr=10, lax=-98,  lay=8,  laz=-18, rax=14, raz=20, llx=-10, rlx=12), "in_out"),
            # "¡Ahora el último soy yo!" — HUGE COMIC JUMP throwing both arms sky-wide in pure despair!
            (0.62, dict(yoff=0.38, rp=-10, rr=-12, tp=-12, ty=6, tr=-5, hp=-8, hy=6, hr=-16, lax=-138, laz=-48, rax=-138, raz=48, llx=12, rlx=-12), "out_back"),
            (1.00, dict(yoff=0.06, rp=-7,  rr=9,   tp=-8,  ty=-4, tr=4, hp=-5, hy=-4, hr=12,  lax=-120, laz=-46, rax=-120, raz=46, llx=6,  rlx=-6),  "out_back"),
            (1.45, dict(yoff=0.00, rp=-6,  rr=6,   tp=-6,  ty=0,  tr=2, hp=-4, hy=0,  hr=8,   lax=-112, laz=-42, rax=-112, raz=42, llx=4,  rlx=-4),  "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "both", 0.95)

    # 11. KIRO SHOT 23 OUTRO ("Suscríbete y comenta: ¿tú también la habrías retado?")
    #     Energetic charismatic Baam-style YouTuber host — wide open framing SUSCRÍBETE!
    elif act_name == "kiro_outro_cta":
        kfs = [
            # "Suscríbete" — upbeat pop-bounce + right arm sweeping boldly OUTWARD framing CTA!
            (0.00, dict(yoff=0.14, rr=-6, tp=3, ty=-10, tr=-3, hp=-3, hy=6, hr=-10, lax=8, laz=-18, rax=-46, ray=16, raz=36, llx=-4, rlx=6), "out_back"),
            (0.36, dict(yoff=0.00, rr=-9, tp=5, ty=-14, tr=-4, hp=-4, hy=8, hr=-14, lax=12, laz=-20, rax=-58, ray=20, raz=42, llx=-4, rlx=6), "out_back"),
            # "y comenta" — shifts swagger to opposite side, left arm sweeps warmly OUTWARD!
            (0.92, dict(yoff=0.12, rr=9,  tp=4, ty=14,  tr=4,  hp=-3, hy=-8, hr=13, lax=-54, lay=-18, laz=-42, rax=10, raz=20, llx=6, rlx=-4), "out_back"),
            (1.45, dict(yoff=0.00, rr=7,  tp=4, ty=12,  tr=3,  hp=-2, hy=-6, hr=11, lax=-48, lay=-16, laz=-38, rax=10, raz=20, llx=6, rlx=-4), "in_out"),
            # "¿tú también la habrías retado?" — charismatic lean-in + big playful 18° head tilt + open arms!
            (1.82, dict(yoff=0.12, rp=5, rr=-10, tp=8, ty=-8, tr=-4, hp=-4, hy=4, hr=-18, lax=-36, lay=-14, laz=-38, rax=-48, ray=16, raz=42, llx=-6, rlx=8), "out_back"),
            (2.42, dict(yoff=0.00, rp=4, rr=-8,  tp=6, ty=-6, tr=-3, hp=-3, hy=4, hr=-16, lax=-30, lay=-12, laz=-34, rax=-42, ray=14, raz=38, llx=-4, rlx=6), "in_out"),
            # Final charismatic wink hero hold!
            (2.85, dict(yoff=0.04, rp=2, rr=-9,  tp=3, ty=-8, tr=-4, hp=-3, hy=4, hr=-16, lax=10, laz=-20, rax=-70, ray=18, raz=38, llx=-4, rlx=6), "out_back"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, energy, accent, "right", 0.78)

    # 12. EXPRESSIVE LISTENER REACTIVE POSES (alive Roblox cartoon acting!)
    elif act_name == "listen_awkward":
        kfs = [
            (0.00, dict(rr=4, tp=-3, ty=8, hp=2, hy=10, hr=6, lax=8, laz=-14, rax=8, raz=14), "in_out"),
            (0.75, dict(yoff=0.12, rp=-6, rr=10, tp=-8, ty=14, tr=5, hp=4, hy=16, hr=16, lax=-24, laz=-28, rax=-24, raz=28), "out_back"),
            (1.20, dict(yoff=0.00, rp=-4, rr=8,  tp=-6, ty=12, tr=4, hp=4, hy=14, hr=14, lax=-18, laz=-24, rax=-18, raz=24), "out_cubic"),
            (2.00, dict(yoff=0.00, rp=-4, rr=8,  tp=-6, ty=12, tr=4, hp=4, hy=14, hr=14, lax=-16, laz=-22, rax=-16, raz=22), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, 0.0, 0.0)

    elif act_name == "listen_casual":
        kfs = [
            (0.00, dict(rr=-3, tp=0, ty=-10, hp=0, hy=-14, hr=-8, lax=6, laz=-14, rax=-38, raz=18), "in_out"),
            (1.10, dict(rr=-6, tp=2, ty=-14, tr=-3, hp=4, hy=-20, hr=-14, lax=8, laz=-16, rax=-44, raz=20), "out_cubic"),
            (2.60, dict(rr=-4, tp=1, ty=-12, tr=-2, hp=2, hy=-16, hr=-12, lax=6, laz=-14, rax=-40, raz=18), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, 0.0, 0.0)

    elif act_name == "sora_tsundere_pout":
        kfs = [
            (0.00, dict(rr=4, tp=-2, ty=12, tr=3, hp=2, hy=14, hr=10, lax=8, laz=-14, rax=-32, raz=16), "in_out"),
            (0.68, dict(rr=9, tp=-4, ty=22, tr=5, hp=5, hy=24, hr=16, lax=10, laz=-18, rax=-28, raz=20), "out_back"),
            (2.80, dict(rr=8, tp=-3, ty=20, tr=4, hp=4, hy=22, hr=14, lax=8, laz=-16, rax=-30, raz=18), "in_out"),
        ]
        return apply_speech_micro_accents(eval_keyframes(dt, kfs), t, 0.0, 0.0)

    p = make_pose(rr=-5, tp=3, ty=-6, hp=-2, hr=-8, lax=8, laz=-16, rax=-48, ray=12, raz=30)
    return apply_speech_micro_accents(p, t, energy, accent, "right", 0.80)
