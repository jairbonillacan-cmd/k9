"""
Demo V2 (Zero-Slop 1-Minute Showcase) GPU Engine, Director & QA Exporter.
Upgrades over V1:
  - Kiro's 9 brand-new expressive chibi-Roblox decals (opened eyes, waterfall crying, teary puppy eyes,
    jaw-drop shock, suspicious side-eye, starry hype, angry pout, devastated soul-pale) + iconic baseline.
  - Zero-slop 1:1 pixel-aspect-ratio editorial UI cards (`ui_cards_v2.py`, strict `unslop` tokens).
  - True GPU HDR billboard & 3D ribbon particle system (`particles_gpu.py`) — ZERO sphere/box VFX slop!
  - `gemini-3.8-flash-tts` voices with natural inline tags (<laugh>, <sigh>, <short pause>).
  - Strict lip-sync discipline: ZERO mouth movement during Kiro VO narration; real syllable lip-sync
    ONLY on direct spoken dialogue & host outro.

Usage:
  python -u demo_1min_v2/render_demo_v2.py qa
  python -u demo_1min_v2/render_demo_v2.py render
"""
import bisect
import json
import math
import os
import shutil
import subprocess
import sys
import time
import numpy as np
import moderngl

ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.path.dirname(ROOT)
EP1_DIR = os.path.join(WORKSPACE, "historia_15min")
PILOT_DIR = os.path.join(WORKSPACE, "piloto_1min")
for p in (ROOT, EP1_DIR, PILOT_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from PIL import Image
from engine_3d import mat_lookat, mat_ortho, mat_persp, mat_trs
from meshes_ugc import build_face_wrap
from render_ep1 import EP1RobloxEngine, FFMPEG_BIN
from director_ep1 import ease_out_cubic, lerp, lerp3, _face_pop, _clear_camera_ray
from scenes_ep1 import _trs, _draw_trophy, build_guild_hall, build_harbor_cafe
import faces_v2
from particles_gpu import GPUParticleSystem
from roblox_face_engine import (
    RobloxFaceRig,
    eval_demo_v4_face_state,
    export_face_rig_qa_sheet,
)
from roblox_r6_engine import (
    draw_crowd_member_v3,
    draw_r6_character,
    ease_quint_out,
    eval_demo_v3_pose,
    register_r6_meshes,
)
from ui_cards_v2 import (
    make_clean_cta_pill,
    make_clean_subtitle,
    make_inspect_card,
    make_location_title,
    make_matchup_pill,
    make_server_patch_toast,
)


# ===========================================================================
# 1. CLEAN COLISEO BUILDER (NO SOLID SPHERE BRAZIERS OR BRICK CONFETTI!)
# ===========================================================================
def build_coliseo_v2(eng, t, draw_crowd_fn=None, particles: GPUParticleSystem = None, emit_flames=True):
    """Sunset floating Coliseo Celestial using GPU soft flame particles on braziers (zero solid balls!)."""
    eng.queue("cyl", _trs((0, -0.50, 0), (0, 0, 0), (19.6, 1.25, 19.6)),
              color=(0.94, 0.88, 0.78, 1.0), tex=eng.tex["guild_marble"], uv_scale=(4.0, 4.0), spec_str=0.26)
    eng.queue("cyl", _trs((0, -0.05, 0), (0, 0, 0), (20.4, 0.38, 20.4)),
              color=(0.94, 0.74, 0.24, 1.0), spec_str=0.62, spec_pow=46.0)
    eng.queue("disk", _trs((0, 0.145, 0), (0, t * 7.5, 0), (12.8, 1.0, 12.8)),
              color=(1.0, 0.82, 0.34, 0.82), tex=eng.tex["magic"], emissive=0.68, cast_shadow=False, alpha=True)

    # Open segmented tiered bleachers around perimeter (front camera corridor 100% open)
    for tier, rad, y, h in [(0, 11.4, 0.65, 1.30), (1, 13.3, 1.95, 1.50), (2, 15.2, 3.45, 1.80)]:
        seg_n = 20
        for s in range(seg_n):
            deg = -180.0 + (s + 0.5) * (360.0 / seg_n)
            if 42.0 < deg < 138.0:
                continue
            ang = math.radians(deg)
            bx, bz = math.cos(ang) * rad, math.sin(ang) * rad
            arc_w = (2.0 * math.pi * rad / seg_n) * 1.08
            eng.queue("box", _trs((bx, y, bz), (0, -deg + 90.0, 0), (arc_w, h, 2.05)),
                      color=(0.86 - tier * 0.05, 0.78 - tier * 0.04, 0.68 - tier * 0.03, 1.0),
                      tex=eng.tex["stone_tile"], uv_scale=(1.6, 0.8), spec_str=0.14)

    # 12 marble pillars + bronze brazier bowls with TRUE GPU soft flame plumes!
    for k in range(12):
        ang = math.radians(k * 30.0 + 15.0)
        px, pz = math.cos(ang) * 14.8, math.sin(ang) * 14.8
        if -0.35 < math.sin(ang) and abs(px) < 4.5 and pz > 6.0:
            continue
        eng.queue("cyl", _trs((px, 4.6, pz), (0, 0, 0), (1.05, 8.6, 1.05)),
                  color=(0.95, 0.90, 0.80, 1.0), tex=eng.tex["guild_marble"], spec_str=0.22)
        eng.queue("box", _trs((px, 9.0, pz), (0, -math.degrees(ang), 0), (1.55, 0.65, 1.55)),
                  color=(0.96, 0.76, 0.24, 1.0), spec_str=0.65)
        if k % 2 == 0:
            # Sleek dark bronze brazier bowl + soft additive GPU fire plume!
            eng.queue("cyl", _trs((px, 9.48, pz), (0, 0, 0), (1.15, 0.36, 1.15)),
                      color=(0.24, 0.20, 0.18, 1.0), spec_str=0.65)
            if emit_flames and particles is not None:
                particles.emit_brazier_flame((px, 9.55, pz), t + k * 0.41)
        else:
            b_col = (0.86, 0.18, 0.22, 1.0) if k % 4 == 1 else (0.18, 0.56, 0.82, 1.0)
            sway = math.sin(t * 2.8 + k) * 4.5
            eng.queue("box", _trs((px * 0.93, 6.2, pz * 0.93), (sway, -math.degrees(ang) + 90, 0), (0.14, 3.8, 1.25)),
                      color=b_col, tex=eng.tex["banner"], spec_str=0.14)

    # Distant sunset clouds far below platform
    for ci, (cx, cy, cz, sx, sz) in enumerate([
        (-16, -2.8, -14, 9.5, 6.5), (15, -3.2, -16, 11.0, 7.2),
        (0, -4.0, -22, 14.0, 8.0), (-21, -2.0, 4, 8.5, 6.0), (22, -2.4, 3, 9.0, 6.2),
    ]):
        drift = math.sin(t * 0.35 + ci * 1.3) * 1.4
        eng.queue("sphere", _trs((cx + drift, cy, cz), (0, 0, 0), (sx, 2.8, sz)),
                  color=(1.0, 0.84, 0.70, 0.94), unlit=True, cast_shadow=False)

    if draw_crowd_fn is not None:
        draw_crowd_fn(t, hype=1.15)

    return {
        "sky_key": "sky_sunset",
        "sun_dir": (0.58, 0.46, 0.66),
        "sun_col": (1.26, 0.94, 0.66),
        "sky_amb": (0.50, 0.38, 0.44),
        "gnd_amb": (0.36, 0.24, 0.20),
        "fog_col": (0.94, 0.58, 0.38),
        "fog_density": 0.013,
        "pt_lights": [
            ((0.0, 4.8, 0.0), (1.0, 0.78, 0.38), 15.0),
            ((-7.5, 6.2, -7.5), (1.0, 0.52, 0.20), 14.0),
            ((7.5, 6.2, -7.5), (1.0, 0.52, 0.20), 14.0),
        ],
    }


# ===========================================================================
# 2. V2 TIMELINE QUERY (LOADS DEMO SCRIPT + REAL VOICE LIP-SYNC!)
# ===========================================================================
class DemoV2Timeline:
    def __init__(self, voice_wav_path: str, align: dict):
        from anim_roblox import VoiceLipSync
        self.ls = VoiceLipSync(voice_wav_path, align)
        script_p = os.path.join(ROOT, "script_demo_v2.json")
        smap = {sb["id"]: sb for sb in json.load(open(script_p, encoding="utf-8-sig"))}
        self.lines = []
        for lt in align["lines"]:
            m = dict(smap.get(lt["id"], {}))
            for k in ("start", "end", "text", "text_raw"):
                if k in lt:
                    m[k] = lt[k]
            self.lines.append(m)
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
        t_q = math.floor(t * 15.0) / 15.0
        idx, w = self.active_word(t)
        w_idx = idx if (w is not None and w.get("speaker") == speaker) else -1
        rms = self.ls._rms_at(t)
        rms_q = self.ls._rms_at(t_q)
        if w_idx < 0:
            _, blk = self.active_block(t)
            if blk["speaker"] != speaker or rms < 0.14 or t > blk["end"]:
                return "closed", 0.0, 0.0, None
            vis = "open" if rms_q > 0.54 else ("small" if rms_q > 0.18 else "closed")
            return vis, min(1.0, rms), 0.0, None

        w_obj = self.words[w_idx]
        seq = self.ls.word_visemes[w_idx]
        w_dur = max(0.06, w_obj["end"] - w_obj["start"])
        u = max(0.0, min(0.999, (t_q - w_obj["start"]) / w_dur))
        vis = seq[min(len(seq) - 1, int(u * len(seq)))]
        if rms_q < 0.085:
            vis = "closed"
        elif rms_q < 0.20 and vis in ("open", "round"):
            vis = "small"

        dt_w = t - w_obj["start"]
        acc = 0.0
        if 0.0 <= dt_w <= 0.14:
            acc = math.sin((dt_w / 0.14) * math.pi) * (1.0 if w_obj.get("highlight") else 0.55)
        return vis, min(1.0, rms), acc, w_obj

    def query_lipsync_v4(self, t: float, speaker: str):
        """
        Enhanced 30fps lip-sync query returning `(viseme, rms_smooth, speak_acc, vocal_tag, w_obj)`.
        Detects non-word `<laugh>` and `<sigh>` vocal spans directly from waveform gaps + `text_raw`!
        """
        vis, rms, acc, w_obj = self.query_lipsync(t, speaker)
        # Silky 30fps smoothed RMS envelope (25ms attack / 45ms release lookaround)
        rms_s = min(1.0, (
            0.22 * self.ls._rms_at(max(0.0, t - 0.030))
            + 0.34 * self.ls._rms_at(max(0.0, t - 0.012))
            + 0.30 * rms
            + 0.14 * self.ls._rms_at(t + 0.015)
        ))
        vocal_tag = ""
        _, blk = self.active_block(t)
        if blk["speaker"] == speaker and blk.get("direct_dialogue", False):
            raw_txt = blk.get("text_raw", "")
            dt_b = t - blk["start"]
            dur_b = max(0.25, blk["end"] - blk["start"])
            if w_obj is None and rms_s > 0.085 and t <= blk["end"]:
                if "<sigh>" in raw_txt and 0.26 * dur_b <= dt_b <= 0.62 * dur_b:
                    vocal_tag = "sigh"
                elif "<laugh>" in raw_txt:
                    vocal_tag = "laugh"
            elif "<laugh>" in raw_txt and blk["id"] == "B002" and dt_b < 0.85 and rms_s > 0.09:
                vocal_tag = "laugh"
        return vis, rms_s, acc, vocal_tag, w_obj


# ===========================================================================
# 3. V4 GPU ENGINE (GPU FACIAL RIG + PARTICLES + 1:1 PIXEL UI OVERLAYS!)
# ===========================================================================
class DemoV2Engine(EP1RobloxEngine):
    def __init__(self, width=1920, height=1080):
        super().__init__(width, height)
        register_r6_meshes(self)
        self.face_rig = RobloxFaceRig(self.ctx)
        self.face_rig.bind_face_mesh(build_face_wrap(radius=0.674, arc_deg=126.0, height=0.96, segs=24))
        self.face_rig_queue = []
        self.particles = GPUParticleSystem(self.ctx)
        self.ui_cache = {}
        self.sub_v2_cache = {}

    def _load_base_textures(self):
        super()._load_base_textures()
        # Swap in V2 expressive Kiro faces (9 brand-new chibi decals + 4 iconic baseline + cast!)
        self.faces = {
            k: self._upload_tex(v, repeat=False, mipmap=True)
            for k, v in faces_v2.generate_v2_faces().items()
        }

    def get_ui_card(self, key: str):
        """Return (gl_tex, px_w, px_h) cached in VRAM for exact 1:1 pixel-to-NDC display!"""
        if key not in self.ui_cache:
            if key.startswith("loc:"):
                place, sub = key[4:].split("|", 1)
                rgba, pw, ph = make_location_title(place, sub)
            elif key.startswith("matchup:"):
                t_str = key[8:]
                secs = int(t_str.split(":")[-1])
                rgba, pw, ph = make_matchup_pill("Los Sobras", "#99", "Legión Dorada", "#1", t_str, urgent=(secs <= 5))
            elif key == "card:ability":
                rgba, pw, ph = make_inspect_card("ability", "Intercambio de bolsillo", "Máx. 500 g  ·  10 m  ·  10 s", "F")
            elif key == "card:item":
                rgba, pw, ph = make_inspect_card("item", "Gomita rebotadora", "Peso: 150 g  ·  Rebote elástico")
            elif key == "toast:patch":
                rgba, pw, ph = make_server_patch_toast("Aviso del servidor  ·  Parche 2.0", "Intercambio de bolsillo — Reducida a 5 g máx.")
            elif key.startswith("cta:"):
                rgba, pw, ph = make_clean_cta_pill(key[4:])
            else:
                raise ValueError(f"Unknown UI card key: {key}")
            tex = self._upload_tex(rgba, repeat=False, mipmap=False)
            self.ui_cache[key] = (tex, pw, ph)
        return self.ui_cache[key]

    def get_sub_v2(self, word: str, highlight: bool):
        key = (word, highlight)
        if key not in self.sub_v2_cache:
            rgba, pw, ph = make_clean_subtitle(word, highlight)
            self.sub_v2_cache[key] = (self._upload_tex(rgba, repeat=False, mipmap=False), pw, ph)
        return self.sub_v2_cache[key]

    def overlay_px(self, overlays: list, tex_wh, x_px: float, y_px: float, alpha: float = 1.0, scale: float = 1.0, anchor: str = "center"):
        """
        Convert logical 1920x1080 pixel coordinates + exact texture pixel size to 1:1 unstretched NDC!
        y_px is measured from TOP of screen (0=top, 1080=bottom).
        """
        tex, pw, ph = tex_wh
        w = pw * scale
        h = ph * scale
        if anchor == "topleft":
            cx_px = x_px + w * 0.5
            cy_px = y_px + h * 0.5
        elif anchor == "topright":
            cx_px = x_px - w * 0.5
            cy_px = y_px + h * 0.5
        elif anchor == "topcenter":
            cx_px = x_px
            cy_px = y_px + h * 0.5
        else:
            cx_px, cy_px = x_px, y_px

        cx_ndc = (cx_px / (self.W * 0.5)) - 1.0
        cy_ndc = 1.0 - (cy_px / (self.H * 0.5))
        half_w = w / float(self.W)
        half_h = h / float(self.H)
        overlays.append((tex, cx_ndc, cy_ndc, half_w, half_h, alpha))

    def render_frame_v2(self, cam_pos, cam_target, fov=44.0, focus_dist=10.0, dof_str=0.65,
                        env=None, flash=0.0, overlays=None,
                        cam_roll=0.0, desat=0.0, vig_extra=0.0, frost_tint=0.0, t=0.0):
        """Full 6-pass GPU pipeline with GPUParticleSystem rendered inside HDR Pass 2 BEFORE Bloom!"""
        near, far = 0.25, 130.0
        up_vec = (math.sin(math.radians(cam_roll)), math.cos(math.radians(cam_roll)), 0.0) if abs(cam_roll) > 0.01 else (0.0, 1.0, 0.0)
        view = mat_lookat(cam_pos, cam_target, up=up_vec)
        vp = mat_persp(fov, self.W / self.H, near, far) @ view

        sun_dir = np.array(env["sun_dir"], dtype=np.float32)
        sun_dir /= (np.linalg.norm(sun_dir) + 1e-8)
        sun_col = env["sun_col"]
        sky_amb = env["sky_amb"]
        gnd_amb = env["gnd_amb"]
        fog_col = env["fog_col"]
        fog_den = env["fog_density"]
        sky_tex = self.tex[env["sky_key"]]
        point_lights = env.get("pt_lights", [])

        light_pos = sun_dir * 28.0
        light_vp = mat_ortho(-22, 22, -22, 22, 1.0, 68.0) @ mat_lookat(light_pos, (0, 2.0, -2.0))

        # --- PASS 1: SHADOW MAP ---
        self.fbo_shadow.use()
        self.ctx.viewport = (0, 0, 2048, 2048)
        self.ctx.clear(depth=1.0)
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.ctx.disable(moderngl.BLEND)
        self.prog_shadow["u_light_vp"].write(light_vp.T.tobytes())
        for item in self.draw_queue_opaque:
            mesh, model, _, _, _, _, _, _, _, cast_sh, _ = item
            if not cast_sh:
                continue
            self.prog_shadow["u_model"].write(model.T.tobytes())
            self.meshes[mesh][1].render()

        # --- PASS 2: HDR 3D SCENE ---
        self.fbo_scene.use()
        self.ctx.viewport = (0, 0, self.SW, self.SH)
        self.ctx.clear(fog_col[0], fog_col[1], fog_col[2], 1.0, depth=1.0)

        # 2a. Skybox
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        sky_tex.use(0)
        self.prog_sky["u_sky"].value = 0
        cdir = np.array(cam_target) - np.array(cam_pos)
        self.prog_sky["u_yaw"].value = math.atan2(cdir[0], cdir[2]) / (2 * math.pi)
        self.prog_sky["u_pitch"].value = cdir[1] / (np.linalg.norm(cdir) + 1e-6)
        self.vao_sky.render()

        # 2b. Opaque 3D geometry
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.fbo_scene.depth_mask = True
        self.shadow_tex.use(1)
        p = self.prog_scene
        p["u_vp"].write(vp.T.tobytes())
        p["u_light_vp"].write(light_vp.T.tobytes())
        p["u_tex"].value = 0
        p["u_shadow"].value = 1
        p["u_cam_pos"].value = tuple(float(v) for v in cam_pos)
        p["u_sun_dir"].value = tuple(float(v) for v in sun_dir)
        p["u_sun_col"].value = sun_col
        p["u_sky_amb"].value = sky_amb
        p["u_gnd_amb"].value = gnd_amb
        p["u_fog_col"].value = fog_col
        p["u_fog_density"].value = fog_den

        pt_pos = [(0.0, 0.0, 0.0)] * 3
        pt_col = [(0.0, 0.0, 0.0)] * 3
        pt_rad = [0.0, 0.0, 0.0]
        for i, pl in enumerate(point_lights[:3]):
            pt_pos[i], pt_col[i], pt_rad[i] = pl
        p["u_pt_pos"].value = pt_pos
        p["u_pt_col"].value = pt_col
        p["u_pt_rad"].value = pt_rad

        def _draw_list(items):
            for mesh, model, col, tx, uv_sc, em, s_str, s_pow, unlit, _, dbl in items:
                if dbl:
                    self.ctx.disable(moderngl.CULL_FACE)
                else:
                    self.ctx.enable(moderngl.CULL_FACE)
                p["u_model"].write(model.T.tobytes())
                p["u_color"].value = col
                p["u_uv_scale"].value = uv_sc
                p["u_emissive"].value = em
                p["u_spec_str"].value = s_str
                p["u_spec_pow"].value = s_pow
                p["u_unlit"].value = 1 if unlit else 0
                if tx is not None:
                    tx.use(0)
                    p["u_use_tex"].value = 1
                else:
                    self.tex["white"].use(0)
                    p["u_use_tex"].value = 0
                self.meshes[mesh][0].render()

        _draw_list(self.draw_queue_opaque)

        # 2b.5 GPU MULTI-LAYER PARAMETRIC FACIAL RIG PASS (DEPTH-TESTED AGAINST OPAQUE HEADS!)
        if self.face_rig_queue:
            self.fbo_scene.depth_mask = False
            self.face_rig.render_queue(
                self.face_rig_queue, vp, light_vp, self.shadow_tex,
                cam_pos, sun_dir, sun_col, sky_amb, gnd_amb, fog_col, fog_den,
                pt_pos, pt_col, pt_rad,
            )
            self.face_rig_queue.clear()

        # 2c. Alpha-blended 3D objects (sorted back-to-front, no depth write)
        if self.draw_queue_alpha:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.fbo_scene.depth_mask = False
            self.shadow_tex.use(1)
            cp = np.array(cam_pos, dtype=np.float32)
            self.draw_queue_alpha.sort(key=lambda it: float(np.sum((it[1][:3, 3] - cp) ** 2)), reverse=True)
            _draw_list(self.draw_queue_alpha)

        # 2d. TRUE GPU PROCEDURAL FBM BILLBOARD PARTICLES & DUAL-MODE 3D RIBBON VFX (inside HDR FBO -> Bloom!)
        self.fbo_scene.depth_mask = False
        self.particles.render(vp, view, cam_pos, t=t)
        self.fbo_scene.depth_mask = True

        self.draw_queue_opaque.clear()
        self.draw_queue_alpha.clear()

        # --- PASS 3: HDR BLOOM ---
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        bw, bh = self.bloom_a.size
        self.fbo_ba.use()
        self.ctx.viewport = (0, 0, bw, bh)
        self.scene_col.use(0)
        self.prog_bright["u_scene"].value = 0
        self.vao_bright.render()
        for _ in range(2):
            self.fbo_bb.use()
            self.bloom_a.use(0)
            self.prog_blur["u_img"].value = 0
            self.prog_blur["u_dir"].value = (1.0 / bw, 0.0)
            self.vao_blur.render()
            self.fbo_ba.use()
            self.bloom_b.use(0)
            self.prog_blur["u_img"].value = 0
            self.prog_blur["u_dir"].value = (0.0, 1.0 / bh)
            self.vao_blur.render()

        # --- PASS 4: DOF + BLOOM + FILMIC TONE MAP ---
        self.fbo_comp.use()
        self.ctx.viewport = (0, 0, self.W, self.H)
        self.scene_col.use(0)
        self.scene_depth.use(1)
        self.bloom_a.use(2)
        pp = self.prog_post
        pp["u_scene"].value = 0
        pp["u_depth"].value = 1
        pp["u_bloom"].value = 2
        pp["u_near"].value = near
        pp["u_far"].value = far
        pp["u_focus_dist"].value = focus_dist
        pp["u_focus_range"].value = 8.5
        pp["u_dof_str"].value = dof_str
        pp["u_texel"].value = (1.0 / self.SW, 1.0 / self.SH)
        pp["u_flash"].value = flash
        pp["u_desat"].value = desat
        pp["u_vig_extra"].value = vig_extra
        pp["u_frost_tint"].value = frost_tint
        self.vao_post.render()

        # --- PASS 5: CRISP 1:1 PIXEL-RATIO 2D EDITORIAL OVERLAYS ---
        if overlays:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            for tex_ov, cx_ndc, cy_ndc, half_w, half_h, alpha_ov in overlays:
                tex_ov.use(0)
                self.prog_overlay["u_tex"].value = 0
                self.prog_overlay["u_rect"].value = (cx_ndc, cy_ndc, half_w, half_h)
                self.prog_overlay["u_alpha"].value = alpha_ov
                self.vao_overlay.render()
            self.ctx.disable(moderngl.BLEND)

        # --- PASS 6: VERTICAL UV FLIP ---
        self.fbo_read.use()
        self.ctx.viewport = (0, 0, self.W, self.H)
        self.comp_tex.use(0)
        self.prog_flip["u_img"].value = 0
        self.vao_flip.render()


# ===========================================================================
# 4. HANDCRAFTED 1-MINUTE DEMO DIRECTOR (SHOWCASING EVERY UPGRADE!)
# ===========================================================================
def build_demo_v2_frame(eng: DemoV2Engine, t: float, tl: DemoV2Timeline):
    b_idx, blk = tl.active_block(t)
    bid = blk["id"]
    scene = blk["scene"]
    speaker = blk["speaker"]
    direct = bool(blk.get("direct_dialogue", False))
    dur = max(0.25, blk["end"] - blk["start"])
    dt = max(0.0, t - blk["start"])
    p = max(0.0, min(1.0, dt / dur))
    vfx_set = set(blk.get("vfx", []))
    ui_list = blk.get("ui", [])
    cast_spec = blk.get("cast", {})

    # 1. STAGE SLOTS PER SCENE (CLEANLY SPACED, ZERO ARM/TORSO COLLISIONS!)
    if scene == "coliseo":
        slots = {
            "kiro":  ((-2.3, 0.14, 0.9), 34.0),
            "dante": ((2.6, 0.14, 0.3), -38.0),
            "beto":  ((-5.8, 0.14, 0.9), 36.0),
            "nube":  ((-5.2, 0.14, -1.8), 30.0),
        }
        if bid == "B008":
            # Smooth XZ retreat while eval_demo_v3_pose drives exact slam + 4.6-stud 360° catapult tumble!
            u_fly = max(0.0, (p - 0.14) / 0.86)
            slots["dante"] = ((2.4 + u_fly * 2.1, 0.14, 0.3 - u_fly * 1.4), -38.0)
        elif bid == "B009":
            slots["kiro"]  = ((0.0, 0.14, 0.8), 6.0)
            slots["nube"]  = ((-3.1, 0.14, 0.2), 18.0)
            slots["beto"]  = ((3.1, 0.14, 0.2), -18.0)
            slots["dante"] = ((9.6, 3.2, -5.0), -120.0)
    elif scene == "guild_hall":
        slots = {
            "kiro":  ((-1.4, 0.04, 0.4), 12.0),
            "rocco": ((0.6, 0.04, -3.8), 0.0),
            "dante": ((3.2, 0.04, -0.6), -26.0),
            "beto":  ((2.8, 0.04, -0.2), -20.0),
            "nube":  ((-4.2, 0.04, -0.2), 22.0),
        }
        if bid in ("B011", "B012"):
            slots["kiro"] = ((0.0, 0.04, 1.2), 4.0)
            slots["nube"] = ((-3.9, 0.04, 0.4), 18.0)
            slots["beto"] = ((3.9, 0.04, 0.4), -18.0)
    else:  # harbor_cafe
        slots = {
            "kiro": ((-2.45, 0.04, 1.4), 24.0),
            "beto": ((2.45, 0.04, 1.4), -24.0),
            "nube": ((-5.15, 0.04, 0.4), 30.0),
        }

    # 2. HAND-CHOREOGRAPHED MOON ANIMATOR CAMERA PER BEAT (QUINT-OUT CUTS + BREATH + FOV PUNCH!)
    kp = slots["kiro"][0]
    dp = slots.get("dante", ((2.6, 0.14, 0.3), 0))[0]
    bp = slots.get("beto", ((2.2, 0.04, 1.4), 0))[0]
    np_ = slots.get("nube", ((-3.4, 0.04, 0.4), 0))[0]

    sub = 0 if p < 0.48 else 1
    sp_e = ease_quint_out(p / 0.48 if sub == 0 else (p - 0.48) / 0.52)

    cam_hint = blk.get("cam", "wide")
    fov, dof_str = 44.0, 0.65
    if cam_hint == "coliseo_hook":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((0.0, 5.2, 11.4), (0.0, 4.7, 9.6), sp_e), (0.1, 3.4, 0.2)
            focus_dist = 10.0
        else:
            cam_pos, cam_tgt = lerp3((-1.2, 4.2, 7.6), (-1.4, 4.05, 6.2), sp_e), (kp[0] - 0.35, 3.65, kp[2] - 0.35)
            focus_dist, fov, dof_str = 5.8, 39.0, 0.78
    elif cam_hint == "dante_close":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((1.4, 4.4, 7.8), (1.8, 4.2, 6.4), sp_e), (dp[0] - 0.25, 3.70, dp[2] + 0.25)
            focus_dist, fov, dof_str = 6.0, 40.0, 0.76
        else:
            cam_pos, cam_tgt = lerp3((-0.9, 4.2, 7.2), (-1.2, 4.1, 5.9), sp_e), (kp[0], 3.75, kp[2])
            focus_dist, fov, dof_str = 5.6, 39.0, 0.80
    elif cam_hint == "guild_kiro_cry":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((0.0, 5.1, 10.6), (-0.4, 4.6, 8.6), sp_e), (-0.2, 3.3, -0.6)
            focus_dist = 9.0
        else:
            # Tracks Kiro dropping smoothly onto his knees on the marble floor!
            kneel_drop = ease_quint_out(min(1.0, (p - 0.48) / 0.14))
            cam_pos = lerp3((-0.6, 4.1, 6.6), (-0.9, lerp(3.9, 3.15, kneel_drop), 5.5), sp_e)
            cam_tgt = (kp[0], lerp(3.65, 2.55, kneel_drop), kp[2])
            focus_dist, fov, dof_str = 5.2, 38.0, 0.80
    elif cam_hint == "cafe_establish":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((-0.2, 4.8, 10.2), (-0.4, 4.4, 8.6), sp_e), (-0.3, 3.3, 0.8)
            focus_dist = 8.4
        else:
            cam_pos, cam_tgt = lerp3((-1.0, 4.1, 7.2), (-1.3, 4.0, 6.0), sp_e), (kp[0], 3.75, kp[2])
            focus_dist, fov, dof_str = 5.5, 39.0, 0.78
    elif cam_hint == "beto_show_close":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((1.1, 4.4, 9.2), (1.3, 4.3, 8.0), sp_e), (bp[0] - 0.1, 3.95, bp[2])
            focus_dist, fov, dof_str = 6.6, 42.0, 0.72
        else:
            # Slightly wider framing so Kiro's full Eureka Jump (anticipation -> apex -> land) shines!
            cam_pos, cam_tgt = lerp3((-1.2, 4.2, 8.6), (-1.5, 4.3, 7.6), sp_e), (kp[0], 3.9, kp[2])
            focus_dist, fov, dof_str = 6.4, 41.0, 0.76
    elif cam_hint == "kiro_lockin":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((-1.2, 4.1, 9.0), (-1.4, 4.0, 7.6), sp_e), (kp[0], 3.45, kp[2])
            focus_dist, fov, dof_str = 6.6, 40.0, 0.74
        else:
            cam_pos, cam_tgt = lerp3((0.4, 5.2, 11.6), (0.2, 5.1, 10.2), sp_e), (0.4, 4.2, 0.3)
            focus_dist, fov = 10.2, 45.0
    elif cam_hint == "swap_action":
        # Wide-medium dynamic action angle + crisp Moon Animator FOV punch on the Swap Snap!
        t_snap = dur * 0.44
        punch = math.exp(-((dt - t_snap) / 0.18) ** 2)
        cam_pos, cam_tgt = lerp3((0.0, 4.5, 10.6), (0.0, 4.3, 9.0), ease_quint_out(p)), (0.2, 3.4, 0.5)
        focus_dist, fov = 9.0, 45.0 - punch * 3.4
    elif cam_hint == "dante_bounce":
        # Tracks Dante's slam onto the Gomita -> high 4.6-stud 360° catapult tumble!
        t_hit = dur * 0.14
        u_fly = max(0.0, (p - 0.14) / 0.86)
        arc_track = math.sin(min(1.0, u_fly) * math.pi)
        punch = math.exp(-((dt - t_hit) / 0.16) ** 2)
        cam_pos = lerp3((0.4, 4.8, 13.0), (0.9, 5.4 + arc_track * 0.9, 12.2), ease_quint_out(p))
        cam_tgt = (dp[0] * 0.45, 3.8 + arc_track * 2.4, dp[2])
        focus_dist, fov = 11.6, 46.5 - punch * 3.2
    elif cam_hint == "coliseo_victory":
        cam_pos, cam_tgt = lerp3((0.0, 4.7, 11.4), (0.0, 4.3, 9.4), ease_quint_out(p)), (0.0, 3.6, 0.4)
        focus_dist, fov = 9.5, 45.0
    elif cam_hint == "guild_nerf":
        if sub == 0:
            cam_pos, cam_tgt = lerp3((0.0, 4.9, 10.4), (-0.4, 4.5, 8.6), sp_e), (-0.3, 3.5, -0.4)
            focus_dist = 8.8
        else:
            cam_pos, cam_tgt = lerp3((-0.6, 4.1, 7.2), (-0.9, 4.0, 6.2), sp_e), (kp[0], 3.55, kp[2])
            focus_dist, fov, dof_str = 5.6, 40.0, 0.78
    elif cam_hint == "kiro_pout_close":
        cam_pos, cam_tgt = lerp3((0.2, 4.2, 7.6), (0.0, 4.1, 6.4), ease_quint_out(p)), (kp[0], 3.75, kp[2])
        focus_dist, fov, dof_str = 5.8, 40.0, 0.76
    else:  # outro_cta
        cam_pos, cam_tgt = lerp3((0.0, 4.3, 10.8), (0.0, 4.15, 9.2), ease_quint_out(p)), (0.0, 3.6, 0.9)
        focus_dist, fov, dof_str = 8.8, 44.0, 0.68

    # Subtle organic handheld camera breathing (±0.016 studs at ~1.3 Hz so holds feel cinematic!)
    cam_pos = (
        cam_pos[0] + math.sin(t * 1.25) * 0.016,
        cam_pos[1] + math.cos(t * 1.65) * 0.014,
        cam_pos[2],
    )

    active_chars = ["kiro"] + list(cast_spec.keys())
    focus_c = speaker if speaker in active_chars else "kiro"
    cam_pos = _clear_camera_ray(cam_pos, cam_tgt, active_chars, slots, focus_c)

    # 3. BUILD 3D SET (WITH 5-BEHAVIOUR VARIED R6 STADIUM CROWD!)
    def _draw_crowd(tm, hype=1.0):
        for i, c in enumerate(eng.crowd):
            draw_crowd_member_v3(eng, i, c, tm, hype=hype)

    if scene == "coliseo":
        env = build_coliseo_v2(eng, t, draw_crowd_fn=_draw_crowd, particles=eng.particles,
                               emit_flames=("brazier_flames" in vfx_set))
    elif scene == "guild_hall":
        env = build_guild_hall(eng, t, fx_set=set(), after_win=(bid in ("B010", "B011", "B012")))
        if bid in ("B010", "B011", "B012"):
            eng.draw_queue_opaque = eng.draw_queue_opaque[:-30]
    else:
        env = build_harbor_cafe(eng, t, fx_set=set())

    # 4. DRAW ALL CHARACTERS WITH TRUE ROBLOX R6 MOTOR6D RIG + GPU PARAMETRIC FACE RIG!
    sp_vis, sp_en, sp_acc, sp_vtag = None, 0.0, 0.0, ""
    if direct:
        sp_vis, sp_en, sp_acc, sp_vtag, _ = tl.query_lipsync_v4(t, speaker)

    # Smart per-character 3D gaze look-targets (eyes actively track opponents, props & camera lens!)
    dante_look = (dp[0], dp[1] + 4.4 + (1.6 if bid in ("B001", "B006", "B007", "B008") else 0.0), dp[2])
    beto_look = (bp[0], bp[1] + 4.2, bp[2])
    kiro_look = (kp[0], kp[1] + 4.3, kp[2])
    if bid in ("B001", "B002", "B006", "B007", "B008"):
        k_look_tgt = dante_look
    elif bid in ("B004", "B005"):
        k_look_tgt = beto_look
    elif bid in ("B009", "B011", "B012"):
        k_look_tgt = cam_pos
    else:
        k_look_tgt = cam_pos if p >= 0.48 else dante_look

    k_prop = "gomita_150g" if bid in ("B006", "B007") else None
    k_prop_hand = "left" if bid in ("B006", "B007") else "right"
    k_pos, k_yaw = slots["kiro"]
    k_is_sp = (direct and speaker == "kiro")
    k_pose, k_vy, k_vfwd = eval_demo_v3_pose(
        bid, "kiro", dt, dur, t, direct=direct, is_speaker=k_is_sp,
        speak_en=sp_en if k_is_sp else 0.0, speak_acc=sp_acc if k_is_sp else 0.0,
    )
    k_face_state = eval_demo_v4_face_state(
        bid, "kiro", dt, dur, t, k_pos, k_yaw, k_look_tgt,
        direct=direct, is_speaker=k_is_sp,
        viseme=sp_vis if k_is_sp else None,
        rms=sp_en if k_is_sp else 0.0,
        speak_acc=sp_acc if k_is_sp else 0.0,
        vocal_tag=sp_vtag if k_is_sp else "",
    )
    kiro_rig = draw_r6_character(
        eng, "kiro", k_pos, yaw=k_yaw, pose=k_pose, t=t,
        face=k_face_state.expr,
        prop=k_prop, prop_hand=k_prop_hand,
        vel_y=k_vy, vel_fwd=k_vfwd,
        face_state=k_face_state,
    )

    cast_rigs = {}
    for cname, spec in cast_spec.items():
        if cname not in slots:
            continue
        c_pos, c_yaw = slots[cname]
        c_prop = None
        if cname == "dante":
            c_prop = "solar_hilt_only" if (bid in ("B008", "B009") or (bid == "B007" and dt >= dur * 0.42)) else "solar_sword"
        elif cname == "beto" and bid in ("B004", "B005"):
            c_prop = "gomita_150g"
        elif cname == "rocco":
            c_prop = "mic_staff"

        is_sp = (direct and speaker == cname)
        c_pose, c_vy, c_vfwd = eval_demo_v3_pose(
            bid, cname, dt, dur, t, direct=direct, is_speaker=is_sp,
            speak_en=sp_en if is_sp else 0.0, speak_acc=sp_acc if is_sp else 0.0,
        )
        if cname == "dante":
            c_look = kiro_look if bid in ("B001", "B002", "B003", "B006", "B007") else cam_pos
        elif cname in ("beto", "nube") and bid in ("B001", "B006", "B007", "B008"):
            c_look = dante_look
        elif bid in ("B009", "B012"):
            c_look = cam_pos
        else:
            c_look = kiro_look

        c_face_state = eval_demo_v4_face_state(
            bid, cname, dt, dur, t, c_pos, c_yaw, c_look,
            direct=direct, is_speaker=is_sp,
            viseme=sp_vis if is_sp else None,
            rms=sp_en if is_sp else 0.0,
            speak_acc=sp_acc if is_sp else 0.0,
            vocal_tag=sp_vtag if is_sp else "",
        )
        cast_rigs[cname] = draw_r6_character(
            eng, cname, c_pos, yaw=c_yaw, pose=c_pose, t=t,
            face=c_face_state.expr,
            prop=c_prop, prop_hand="right",
            vel_y=c_vy, vel_fwd=c_vfwd,
            face_state=c_face_state,
        )

    k_face = k_face_state.expr

    # 5. EMIT V5 PROCEDURAL FBM GPU SHADER PARTICLES TRACKED DIRECTLY TO LIVE R6 MOTOR6D SOCKETS!
    dante_root = cast_rigs["dante"]["root"] if "dante" in cast_rigs else dp
    if "solar_embers" in vfx_set:
        eng.particles.emit_solar_embers(dante_root, t, count=58, radius=2.0, height=5.8)
    if "solar_slash" in vfx_set:
        eng.particles.emit_solar_slash_ribbon(
            dante_root, t, cam_pos, radius=3.3, dt=dt, dur=dur,
            mode=("cleave" if bid == "B002" else "charge"),
        )
    if "cry_tears" in vfx_set and k_face == "kiro_cry_waterfall":
        # Varied glossy tears from Kiro's actual animated head + marble floor water splash ripples!
        kh = kiro_rig["head"]
        eng.particles.emit_crying_tears((kh[0], kh[1] - 0.05, kh[2]), k_yaw, t, floor_y=0.05)
    if "gomita_glint" in vfx_set:
        g_pos = cast_rigs["beto"]["prop"] if "beto" in cast_rigs else (bp[0] - 0.6, bp[1] + 2.7, bp[2] + 0.8)
        eng.particles.emit_gomita_glint(g_pos, t)
    if "swap_lightning" in vfx_set:
        # Connects Kiro's snapped right hand directly to Dante's solar sword hilt!
        p_from = kiro_rig["r_hand"]
        p_to = cast_rigs["dante"]["r_hand"] if "dante" in cast_rigs else (dp[0] - 0.7, dp[1] + 3.0, dp[2] + 0.5)
        t_snap = dur * 0.40
        if dt >= t_snap:
            eng.particles.emit_swap_lightning(p_from, p_to, dt - t_snap, t, cam_pos)
        else:
            eng.particles.emit_gomita_glint(kiro_rig["l_hand"], t)
    if "jelly_shockwave" in vfx_set:
        # Giant expanding translucent emerald trampoline + GPU shockwave synchronized to Dante's slam at p=0.14!
        t_hit = dur * 0.14
        dt_hit = max(0.0, dt - t_hit)
        grow = ease_quint_out(min(1.0, dt / max(0.12, t_hit)))
        sq = 1.0 + math.sin(dt_hit * 24.0) * 0.24 * math.exp(-dt_hit * 1.4)
        rad_j = lerp(0.55, 1.95, grow)
        eng.queue("sphere", _trs((2.5, 0.52, 0.35), (0, 0, 0), (rad_j * sq, (rad_j * 0.58) / sq, rad_j * sq)),
                  color=(0.30, 0.96, 0.48, 0.64), emissive=0.95, spec_str=0.92, alpha=True, cast_shadow=False)
        if dt >= t_hit * 0.85:
            eng.particles.emit_jelly_shockwave((2.5, 0.16, 0.35), dt_hit, t)
    if "confetti_burst" in vfx_set:
        eng.particles.emit_confetti_ribbons((0.0, 0.4, 0.0), t, count=82)
    if "gloom_motes" in vfx_set and k_face == "kiro_soul_pale":
        eng.particles.emit_gloom_motes(kiro_rig["root"], t)
    if "outro_sparkles" in vfx_set:
        eng.particles.emit_outro_sparkles((0.0, 0.2, 0.6), t)

    # 6. SUBTLE POST-PROCESS MOOD (IMPACTS SYNCED TO SWAP SNAP & GOMITA SLAM!)
    flash = 0.0
    if bid == "B007":
        dt_s = dt - dur * 0.42
        if 0.0 <= dt_s < 0.24:
            flash = (1.0 - dt_s / 0.24) * 0.50
    elif bid == "B008":
        dt_h = dt - dur * 0.14
        if 0.0 <= dt_h < 0.20:
            flash = (1.0 - dt_h / 0.20) * 0.36
    desat = 0.48 if (bid == "B010" and p >= 0.48) else 0.0
    vig_extra = 0.36 if (bid == "B010" and p >= 0.48) else 0.0
    cam_roll = -2.2 * ease_out_cubic(min(1.0, (dt - dur * 0.48) / 0.25)) if (bid == "B010" and p >= 0.48) else 0.0

    # Micro camera shake ONLY on heavy physical impact (Swap zap / Gomita slam!)
    shake_dt = -1.0
    if bid == "B007":
        shake_dt = dt - dur * 0.42
    elif bid == "B008":
        shake_dt = dt - dur * 0.14
    if 0.0 <= shake_dt < 0.35:
        mag = 0.14 * (1.0 - shake_dt / 0.35)
        sx, sy = math.sin(t * 76.0) * mag, math.cos(t * 90.0) * mag * 0.75
        cam_pos = (cam_pos[0] + sx, cam_pos[1] + sy, cam_pos[2])
        cam_tgt = (cam_tgt[0] + sx * 0.4, cam_tgt[1] + sy * 0.4, cam_tgt[2])

    # 7. ZERO-SLOP 1:1 PIXEL EDITORIAL UI OVERLAYS (SMOOTH SLIDE + FADE, ZERO BOUNCE!)
    overlays = []
    ent = ease_out_cubic(min(1.0, dt / 0.26))
    slide_y = (1.0 - ent) * 14.0  # Clean 14px rise-in!

    for utag in ui_list:
        if utag.startswith("loc:"):
            # Floating borderless location title in top-left, fades out smoothly after 3.2s
            fade_out = min(1.0, max(0.0, (3.6 - dt) / 0.35)) if dt > 3.25 else 1.0
            a = ent * fade_out
            if a > 0.02:
                eng.overlay_px(overlays, eng.get_ui_card(utag), 44.0, 32.0 + slide_y, alpha=a, anchor="topleft")
        elif utag.startswith("matchup:"):
            # Compact top-center broadcast scoreboard pill (48px tall, zero overlap with top-left loc!)
            eng.overlay_px(overlays, eng.get_ui_card(utag), 960.0, 22.0 + slide_y * 0.6, alpha=ent, anchor="topcenter")
        elif utag in ("card:ability", "card:item"):
            # Clean Roblox inspect card docked top-right (24px margin, zero overlap with top-left location!)
            eng.overlay_px(overlays, eng.get_ui_card(utag), 1920.0 - 36.0, 26.0 + slide_y, alpha=ent, anchor="topright")
        elif utag == "toast:patch":
            # Sleek dark Roblox Server Patch Toast entering cleanly on the patch reveal beat!
            t_in = dt - (dur * 0.38 if bid == "B010" else 0.0)
            if t_in >= 0.0:
                e_t = ease_out_cubic(min(1.0, t_in / 0.26))
                eng.overlay_px(overlays, eng.get_ui_card(utag), 960.0, 24.0 + (1.0 - e_t) * 12.0, alpha=e_t, anchor="topcenter")
        elif utag.startswith("cta:"):
            eng.overlay_px(overlays, eng.get_ui_card(utag), 960.0, 770.0 + slide_y, alpha=ent, anchor="center")

    # 8. REFINED 1-WORD KINETIC SUBTITLE (1:1 UNSTRETCHED PIXELS!)
    _, aw = tl.active_word(t)
    if aw is not None:
        dt_w = max(0.0, t - aw["start"])
        w_ent = ease_out_cubic(min(1.0, dt_w / 0.07))
        sc = lerp(0.92, 1.0, w_ent)
        eng.overlay_px(overlays, eng.get_sub_v2(aw["display"], bool(aw.get("highlight"))),
                       960.0, 946.0, alpha=1.0, scale=sc, anchor="center")

    # 9. RENDER FRAME ON GPU
    eng.render_frame_v2(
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
        t=t,
    )


def render_qa_stills():
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    wav_p = os.path.join(ROOT, "audio", "voice_master.wav")
    tl = DemoV2Timeline(wav_p, align)
    lmap = {lt["id"]: lt for lt in align["lines"]}

    qa_dir = os.path.join(ROOT, "qa_v5")
    os.makedirs(qa_dir, exist_ok=True)
    eng = DemoV2Engine(1920, 1080)

    # 0. Export 4x4 Cohesive V5 Chibi-UGC Face Rig Sheet on warm Roblox skin!
    sheet_p = os.path.join(qa_dir, "qa_face_rig_sheet_v5.png")
    export_face_rig_qa_sheet(eng.face_rig, sheet_p)
    print(f"Saved V5 Face Rig QA sheet: {sheet_p}", flush=True)

    def at(bid, frac):
        b = lmap[bid]
        return b["start"] + (b["end"] - b["start"]) * frac

    def at_dt(bid, dt_s):
        return lmap[bid]["start"] + dt_s

    picks = [
        ("qa_01_b001_flames_chibi_cast.png",   at("B001", 0.22)),  # FBM brazier flames + cohesive chibi cast!
        ("qa_02_b001_chibi_shock_sweat.png",   at("B001", 0.62)),  # Kiro cute chibi shock + cohesive Beto/Nube panic!
        ("qa_03_b002_eroded_solar_slash.png",  at_dt("B002", 0.72)),  # Synced cel-eroded crescent Solar Slash + Dante fang!
        ("qa_04_b003_fedora_clear_laugh.png",  at("B003", 0.36)),  # Raised Fedora showing Kiro's teary eyes + Dante ^ ^ laugh!
        ("qa_05_b003_kneel_tear_ripples.png",  at("B003", 0.72)),  # Kneeling waterfall cry + marble floor water ripples!
        ("qa_06_b004_cafe_nube_catgrin.png",   at("B004", 0.65)),  # Cafe Kiro curious + Nube :3 cat grin!
        ("qa_07_b005_beto_chibi_gomita.png",   at("B005", 0.30)),  # Cohesive chibi Beto tossing Gomita!
        ("qa_08_b007_branching_lightning.png", at("B007", 0.48)),  # Razor 6-branch high-voltage Swap lightning!
        ("qa_09_b008_shockwave_spiral.png",    at("B008", 0.34)),  # One-shot emerald shockwave + wind streaks + Dante @ @ spiral!
        ("qa_10_b009_glinting_confetti.png",   at("B009", 0.55)),  # Sunset 3D metallic glinting confetti + happy squad!
        ("qa_11_b010_gloom_wisps_nerf.png",    at("B010", 0.72)),  # Soul-pale Kiro + rising indigo FBM gloom wisps + shocked cast!
        ("qa_12_b011_deadpan_to_pout.png",     at("B011", 0.16)),  # Kiro iconic @Baamcito (-_-) disbelief close-up!
    ]
    for fname, ts in picks:
        build_demo_v2_frame(eng, ts, tl)
        out_p = os.path.join(qa_dir, fname)
        eng.save_png(out_p)
        print(f"Saved V5 QA still: {fname} (t={ts:.2f}s)", flush=True)

    # Export horizontal 6-frame V5 Face & Particle highlight contact strip (2880x270)
    def save_strip(fname, timestamps):
        tw, th = 480, 270
        canvas = Image.new("RGB", (tw * len(timestamps), th))
        for i, ts in enumerate(timestamps):
            build_demo_v2_frame(eng, ts, tl)
            raw = eng.read_rgb_bytes()
            im = Image.frombytes("RGB", (eng.W, eng.H), raw).resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (i * tw, 0))
        out_p = os.path.join(qa_dir, fname)
        canvas.save(out_p)
        print(f"Saved V5 contact strip: {fname}", flush=True)

    save_strip("strip_v5_faces_particles.png", [
        at_dt("B002", 0.72),  # Synced eroded crescent Solar Slash
        at("B007", 0.48),     # Razor branching Swap lightning
        at("B008", 0.24),     # One-shot emerald shockwave + wind shear + spiral Dante
        at("B010", 0.72),     # Soul-pale + FBM gloom wisps + cohesive shocked cast
        at("B011", 0.16),     # Iconic @Baamcito (-_-) disbelief
        at("B011", 0.74),     # Cute chibi angry pout + pulsing crimson anger vein
    ])


def render_full_demo(fps=30, out_name="demo_kiro_v5_caras_particulas.mp4"):
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    dur = float(align["duration"])
    total_frames = int(math.ceil(dur * fps))
    wav_voice = os.path.join(ROOT, "audio", "voice_master.wav")
    audio_mix = os.path.join(ROOT, "audio", "mix_final.wav")
    out_mp4 = os.path.join(ROOT, out_name)

    eng = DemoV2Engine(1920, 1080)
    tl = DemoV2Timeline(wav_voice, align)

    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(fps),
        "-i", "-",
        "-i", audio_mix,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "19",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart",
        "-shortest",
        out_mp4,
    ]
    print(f"Starting GPU Demo V5 (Cohesive Chibi Faces + FBM Particle VFX) render ({total_frames} frames @ {fps} fps, {dur:.2f}s) -> {out_mp4}", flush=True)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(total_frames):
            ts = f / fps
            build_demo_v2_frame(eng, ts, tl)
            proc.stdin.write(eng.read_rgb_bytes())
            if (f + 1) % 300 == 0 or f + 1 == total_frames:
                el = time.time() - t0
                print(f"  Frame {f+1:4d}/{total_frames} ({(f+1)/el:5.1f} fps GPU+encode)", flush=True)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed ({ret}):\n{err[-1500:]}")
    finally:
        if proc.poll() is None:
            proc.kill()
    el = time.time() - t0
    print(f"DONE in {el:.1f}s ({total_frames/el:.1f} fps GPU+encode)! Output: {out_mp4}", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "qa"
    if mode == "qa":
        render_qa_stills()
    elif mode == "render":
        render_full_demo()
    else:
        raise ValueError(f"Unknown mode: {mode}")
