"""
EP1 (15-Minute Original Roblox Storytime) GPU Renderer & QA Exporter.
Uses ModernGL OpenGL 3.3 Core headless GPU rendering + direct RGB24 pipe to FFmpeg h264_amf.

Usage:
  python historia_15min/render_ep1.py qa      # Export 20 QA stills across all 5 acts, 7 sets & 7 characters
  python historia_15min/render_ep1.py render  # Full 15-min GPU render -> historia_copa_5_reinos_15min.mp4
"""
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
PILOT_DIR = os.path.join(WORKSPACE, "piloto_1min")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
if PILOT_DIR not in sys.path:
    sys.path.append(PILOT_DIR)

from engine_3d import Roblox3DEngine, mat_lookat, mat_ortho, mat_persp, mat_trs
import faces_ep1
from assets_ep1 import (
    generate_ep1_clothing,
    make_banner_tex,
    make_brick_tex,
    make_cta_badge_tex,
    make_day_badge_tex,
    make_ep1_guild_board_tex,
    make_ep1_pop_tex,
    make_ep1_vs_banner_tex,
    make_eureka_bulb_tex,
    make_frost_vignette_tex,
    make_gloom_lines_tex,
    make_guild_marble_tex,
    make_hair_tex,
    make_ice_tex,
    make_item_callout_tex,
    make_lava_tex,
    make_location_bar_tex,
    make_magic_circle_tex,
    make_neon_sign_tex,
    make_ocean_night_tex,
    make_pill_badge_tex,
    make_roblox_r_badge_tex,
    make_roulette_tex,
    make_skill_card_tex,
    make_sky_palette,
    make_speedlines_tex,
    make_stained_glass_tex,
    make_stone_tile_tex,
    make_timer_badge_tex,
    make_wet_asphalt_tex,
    make_wood_tex,
)
from director_ep1 import FastTimelineQuery, build_ep1_frame

WINGET_FFMPEG = (
    r"C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe"
)
FFMPEG_BIN = shutil.which("ffmpeg") or WINGET_FFMPEG


class EP1RobloxEngine(Roblox3DEngine):
    """Extended ModernGL GPU engine for the 15-minute multi-set 7-character episode."""

    def _load_base_textures(self):
        # 1. Load all 177 transparent artist-illustrated EP1 face decals (base + blinks + visemes!)
        self.faces = {
            k: self._upload_tex(v, repeat=False, mipmap=True)
            for k, v in faces_ep1.generate_ep1_faces().items()
        }
        # 2. Load bespoke 2x supersampled Roblox clothing for all 7 cast + 8 crowd!
        self.cloth = {
            k: self._upload_tex(v, repeat=False, mipmap=True)
            for k, v in generate_ep1_clothing().items()
        }
        # 3. World & Prop Textures for all 7 distinct 3D sets
        self.tex["hair"] = self._upload_tex(make_hair_tex(), repeat=True)
        self.tex["r_badge"] = self._upload_tex(make_roblox_r_badge_tex(), repeat=False)
        self.tex["brick"] = self._upload_tex(make_brick_tex(), repeat=True)
        self.tex["brick_dark"] = self._upload_tex(make_brick_tex(base=(110, 104, 118), mortar=(58, 52, 68)), repeat=True)
        self.tex["wood"] = self._upload_tex(make_wood_tex(), repeat=True)
        self.tex["stone_tile"] = self._upload_tex(make_stone_tile_tex(), repeat=True)
        self.tex["ice_crack"] = self._upload_tex(make_ice_tex(), repeat=True)
        self.tex["glass"] = self._upload_tex(make_stained_glass_tex(), repeat=False)
        self.tex["magic"] = self._upload_tex(make_magic_circle_tex(), repeat=False)
        self.tex["banner"] = self._upload_tex(make_banner_tex(), repeat=False)
        self.tex["guild_marble"] = self._upload_tex(make_guild_marble_tex(), repeat=True)
        self.tex["wet_asphalt"] = self._upload_tex(make_wet_asphalt_tex(), repeat=True)
        self.tex["lava"] = self._upload_tex(make_lava_tex(), repeat=True)
        self.tex["ocean_night"] = self._upload_tex(make_ocean_night_tex(), repeat=True)
        self.tex["roulette"] = self._upload_tex(make_roulette_tex(), repeat=False)
        self.tex["guild_board_99"] = self._upload_tex(make_ep1_guild_board_tex(False), repeat=False)
        self.tex["guild_board_win"] = self._upload_tex(make_ep1_guild_board_tex(True), repeat=False)
        self.tex["neon_tacos"] = self._upload_tex(make_neon_sign_tex("TACOS EL PRO", "ABIERTOS 24H · REINO SUR", (255, 86, 134)), repeat=False)
        self.tex["neon_gremios"] = self._upload_tex(make_neon_sign_tex("COPA 5 REINOS", "INSCRIPCIONES HOY!", (74, 232, 255)), repeat=False)

        # 4. All 7 bespoke atmospheric skyboxes!
        for sk in ("sunset", "guild", "night_rain", "harbor", "lava", "starlit", "ice"):
            self.tex[f"sky_{sk}"] = self._upload_tex(make_sky_palette(sk), repeat=True, mipmap=False)

        # 5. Core retention HUD & VFX overlays
        self.tex["speedlines"] = self._upload_tex(make_speedlines_tex(), repeat=False, mipmap=False)
        self.tex["frost_vig"] = self._upload_tex(make_frost_vignette_tex(), repeat=False, mipmap=False)
        self.tex["gloom_lines"] = self._upload_tex(make_gloom_lines_tex(), repeat=False, mipmap=False)
        self.tex["eureka_bulb"] = self._upload_tex(make_eureka_bulb_tex(), repeat=False, mipmap=False)
        self.tex["vs_banner"] = self._upload_tex(make_ep1_vs_banner_tex(), repeat=False, mipmap=False)
        self.tex["skill_500g"] = self._upload_tex(make_skill_card_tex(), repeat=False, mipmap=False)
        self.tex["cta"] = self._upload_tex(make_cta_badge_tex("SUSCRÍBETE"), repeat=False, mipmap=False)
        self.tex["white"] = self._upload_tex(np.full((2, 2, 4), 255, dtype=np.uint8), repeat=True, mipmap=False)
        self.ep1_hud_cache = {}

    def get_ep1_hud(self, kind: str, *args):
        key = (kind, *args)
        if key not in self.ep1_hud_cache:
            if kind == "loc":
                arr = make_location_bar_tex(args[0])
            elif kind == "item":
                arr = make_item_callout_tex(args[0])
            elif kind == "pop":
                arr = make_ep1_pop_tex(args[0])
            elif kind == "day":
                arr = make_day_badge_tex(args[0])
            elif kind == "timer":
                arr = make_timer_badge_tex(args[0], args[1])
            elif kind == "pill":
                txt, theme = args[0], args[1]
                pal = {
                    "gold": ((44, 30, 14), (255, 212, 62), (255, 246, 188)),
                    "red": ((58, 16, 24), (255, 84, 96), (255, 232, 232)),
                    "cyan": ((14, 34, 58), (74, 238, 255), (222, 252, 255)),
                }.get(theme, ((20, 28, 52), (255, 208, 66), (255, 255, 255)))
                arr = make_pill_badge_tex(txt, *pal)
            else:
                raise ValueError(f"Unknown EP1 HUD kind: {kind}")
            self.ep1_hud_cache[key] = self._upload_tex(arr, repeat=False, mipmap=False)
        return self.ep1_hud_cache[key]

    def draw_crowd_member(self, c: dict, bob: float, t: float):
        """Fast lightweight Roblox R6 stadium spectator with varied outfits, hats & UGC faces."""
        x, y, z = c["pos"]
        root = mat_trs((x, y + bob, z), (0, c["yaw"], 0), (0.94, 0.94, 0.94))
        torso_p = root @ mat_trs((0, 2.0, 0))
        si = c["shirt_idx"] % 8
        head_c = (*c["skin"], 1.0)
        self.queue("box", torso_p @ mat_trs((0, 1.0, 0), (0, 0, 0), (1.96, 1.96, 0.96)),
                   color=(1, 1, 1, 1), tex=self.cloth[f"crowd_torso_{si}"], spec_str=0.14)
        for sx in (-1, 1):
            self.queue("box", root @ mat_trs((sx * 0.50, 1.0, 0), (0, 0, 0), (0.96, 1.96, 0.96)),
                       color=(1, 1, 1, 1), tex=self.cloth["crowd_leg"], spec_str=0.14)
            wave = -135.0 + math.sin(t * 7.5 + c["phase"] + sx) * 24.0
            arm_m = torso_p @ mat_trs((sx * 1.48, 1.82, 0), (wave, 0, sx * 22.0))
            self.queue("box", arm_m @ mat_trs((0, -0.82, 0), (0, 0, 0), (0.94, 1.94, 0.94)),
                       color=(1, 1, 1, 1), tex=self.cloth[f"crowd_arm_{si}"], spec_str=0.14)
        head_m = torso_p @ mat_trs((0, 2.58, 0))
        self.queue("r6_head", head_m, color=head_c, spec_str=0.30)
        fk = c["face"] if c["face"] in self.faces else "crowd_ugc_0"
        self.queue("face_wrap", head_m, color=(1, 1, 1, 1), tex=self.faces[fk], emissive=0.05, cast_shadow=False, alpha=True)
        self.queue(c["hair_style"], head_m, color=(*c["hair"], 1.0), tex=self.tex["hair"], spec_str=0.30)
        if c["hat"] is not None:
            hm, hc = c["hat"]
            if hm == "rblx_cap":
                self.queue("rblx_cap", head_m @ mat_trs((0, 0.12, 0)), color=(*hc, 1.0), spec_str=0.25)
            elif hm == "fedora":
                self.queue("fedora", head_m @ mat_trs((0, 0.34, 0), (-5, 0, 4)), color=(*hc, 1.0), double_sided=True)

    def render_frame_env(self, cam_pos, cam_target, fov=44.0, focus_dist=10.0, dof_str=0.65,
                         env=None, flash=0.0, overlays=None,
                         cam_roll=0.0, desat=0.0, vig_extra=0.0, frost_tint=0.0):
        """Full 6-pass HDR GPU pipeline with custom per-set lighting & skybox environment!"""
        near, far = 0.25, 130.0
        up_vec = (math.sin(math.radians(cam_roll)), math.cos(math.radians(cam_roll)), 0.0) if abs(cam_roll) > 0.01 else (0.0, 1.0, 0.0)
        vp = mat_persp(fov, self.W / self.H, near, far) @ mat_lookat(cam_pos, cam_target, up=up_vec)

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

        # 2c. Alpha-blended 3D objects sorted back-to-front
        if self.draw_queue_alpha:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.fbo_scene.depth_mask = False
            cp = np.array(cam_pos, dtype=np.float32)
            self.draw_queue_alpha.sort(key=lambda it: float(np.sum((it[1][:3, 3] - cp) ** 2)), reverse=True)
            _draw_list(self.draw_queue_alpha)
            self.fbo_scene.depth_mask = True

        self.draw_queue_opaque.clear()
        self.draw_queue_alpha.clear()

        # --- PASS 3: BLOOM ---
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

        # --- PASS 5: 2D GPU OVERLAYS ---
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


def render_qa_stills():
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    wav_p = os.path.join(ROOT, "audio", "voice_master.wav")
    timeline = FastTimelineQuery(wav_p, align)
    lmap = {lt["id"]: lt for lt in align["lines"]}

    qa_dir = os.path.join(ROOT, "qa")
    os.makedirs(qa_dir, exist_ok=True)
    eng = EP1RobloxEngine(1920, 1080)

    def at(bid, frac=0.28):
        b = lmap[bid]
        return b["start"] + (b["end"] - b["start"]) * frac

    picks = [
        ("qa_01_act0_coliseo_hook.png", at("B001", 0.25)),
        ("qa_02_act0_dante_boast.png", at("B002", 0.50)),
        ("qa_03_act1_guild_roulette.png", at("B008", 0.30)),
        ("qa_04_act1_f_rank_gloom.png", at("B010", 0.55)),
        ("qa_05_act1_night_market_nube.png", at("B019", 0.25)),
        ("qa_06_act1_jelly_wall_beto.png", at("B021", 0.35)),
        ("qa_07_act2_harbor_cafe_trio.png", at("B027", 0.25)),
        ("qa_08_act2_soup_gag_dante.png", at("B028", 0.50)),
        ("qa_09_act2_gomita_150g.png", at("B031", 0.45)),
        ("qa_10_act2_lava_bridge_start.png", at("B035", 0.25)),
        ("qa_11_act2_lava_gap_swap.png", at("B041", 0.45)),
        ("qa_12_act3_starlit_pier_wide.png", at("B045", 0.30)),
        ("qa_13_act3_mia_confession.png", at("B048", 0.50)),
        ("qa_14_act3_ice_vault_cage.png", at("B053", 0.25)),
        ("qa_15_act3_beto_sacrifice.png", at("B056", 0.45)),
        ("qa_16_act3_crown_swap_shock.png", at("B060", 0.52)),
        ("qa_17_act4_coliseo_final_vs.png", at("B063", 0.25)),
        ("qa_18_act4_dante_gomita_bounce.png", at("B074", 0.45)),
        ("qa_19_act5_banned_5g_twist.png", at("B078", 0.55)),
        ("qa_20_act5_outro_cta_kiro.png", at("B083", 0.45)),
    ]

    for fname, ts in picks:
        build_ep1_frame(eng, ts, align, timeline)
        out_p = os.path.join(qa_dir, fname)
        eng.save_png(out_p)
        print(f"Saved QA still: {fname} (t={ts:.2f}s)", flush=True)


def render_full_episode(fps=30, out_name="historia_copa_5_reinos_15min.mp4"):
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    dur = float(align["duration"])
    total_frames = int(math.ceil(dur * fps))
    wav_voice = os.path.join(ROOT, "audio", "voice_master.wav")
    audio_mix = os.path.join(ROOT, "audio", "mix_final.wav")
    out_mp4 = os.path.join(ROOT, out_name)

    eng = EP1RobloxEngine(1920, 1080)
    timeline = FastTimelineQuery(wav_voice, align)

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
    print(f"Starting GPU 15-min render ({total_frames} frames @ {fps} fps, {dur:.2f}s / {dur/60.0:.2f} min) -> {out_mp4}", flush=True)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(total_frames):
            ts = f / fps
            build_ep1_frame(eng, ts, align, timeline)
            proc.stdin.write(eng.read_rgb_bytes())
            if (f + 1) % 900 == 0 or f + 1 == total_frames:
                el = time.time() - t0
                pct = 100.0 * (f + 1) / total_frames
                fps_cur = (f + 1) / max(0.01, el)
                eta = (total_frames - (f + 1)) / max(1.0, fps_cur)
                print(f"  Frame {f+1:5d}/{total_frames} ({pct:5.1f}%) | {fps_cur:5.1f} fps | ETA {eta:5.1f}s", flush=True)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed ({ret}):\n{err[-1800:]}")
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
        render_full_episode()
    else:
        raise ValueError(f"Unknown mode: {mode}")
