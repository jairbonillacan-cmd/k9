"""
Motor Roblox Studio V6 — Unified Production GPU Renderer, 39-Shot Director,
QA Showcase Exporter & YouTube Thumbnail Composer.

Integrates ALL 6 Wave 1 V6 modules + V5 Cohesive Chibi Facial Rig & FBM Particle VFX:
  1. `v6/shaders_post_v6.py`        — PBR-Lite MaterialModes (0..4), Grazing Studio Rim,
                                      Half-Res Bilateral SSAO, DoF, Radial CA, Anime Speedlines,
                                      2-Frame B&W Sakuga Impact Frames + 3-Frame Hit-Stop,
                                      Critically Damped Spring Camera Shake.
  2. `v6/moon_poses_v6.py`          — Asymmetric Contrapposto Moon Animator choreography & 3D smear arcs.
  3. `v6/cinematography_subs_v6.py` — 39-shot fast-paced edit table (5 macro inserts),
                                      2-4 word active-highlight karaoke subtitles (VRAM-cached by
                                      `(chunk_id, active_idx)`), sleek callout pills & YouTube thumbnail.
  4. `v6/ugc_meshes_clothing_v6.py` — 16 sculpted smooth-normal `.obj` UGC hair/headgear/props
                                      + 62 1024x1024 HD woven Roblox clothing textures.
  5. `v6/sets_showcase_v6.py`       — 3-layer Coliseo Celestial, Guild Hall (with 1.60:1 board),
                                      panoramic Harbor Cafe, and 5 dedicated Macro Insert stages.
  6. `v6/mix_final_v6.wav`          — EBU R128 (-14.5 LUFS) 48 kHz studio Foley + music-stop comedy mix.

Usage:
  python -u demo_1min_v2/render_demo_v6.py qa
  python -u demo_1min_v2/render_demo_v6.py render
"""
from __future__ import annotations

import argparse
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

import moderngl
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.path.dirname(ROOT)
EP1_DIR = os.path.join(WORKSPACE, "historia_15min")
PILOT_DIR = os.path.join(WORKSPACE, "piloto_1min")
for _p in (ROOT, EP1_DIR, PILOT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from assets_ep1 import (
    make_banner_tex,
    make_brick_tex,
    make_guild_marble_tex,
    make_hair_tex,
    make_ice_tex,
    make_lava_tex,
    make_magic_circle_tex,
    make_ocean_night_tex,
    make_roblox_r_badge_tex,
    make_roulette_tex,
    make_sky_palette,
    make_stained_glass_tex,
    make_stone_tile_tex,
    make_wet_asphalt_tex,
    make_wood_tex,
)
from director_ep1 import ease_out_cubic, lerp
from engine_3d import (
    build_beveled_box,
    build_beveled_cylinder,
    build_cone,
    build_disk,
    build_quad,
    build_sphere,
    mat_lookat,
    mat_ortho,
    mat_persp,
    mat_trs,
)
from meshes_ugc import (
    build_bowtie_ugc,
    build_classic_fedora,
    build_diamond_blade,
    build_face_wrap,
    build_fedora_band,
    build_hair_bacon_ugc,
    build_hair_beautiful_roblox,
    build_hair_long_girl_ugc,
    build_hair_shaggy_roblox,
    build_hair_sora_ponytail,
    build_hair_sora_ugc,
    build_hair_spiky_ugc,
    build_red_roblox_scarf,
    build_roblox_cap,
    build_roblox_head,
    build_scarf_ugc,
    build_slash_arc,
    build_top_hat_ugc,
    build_torus,
    build_workclock_headphones,
)
from particles_gpu import GPUParticleSystem
from render_demo_v2 import DemoV2Timeline
from render_ep1 import EP1RobloxEngine
from roblox_face_engine import (
    FaceRigState,
    RobloxFaceRig,
    eval_demo_v4_face_state,
    export_face_rig_qa_sheet,
)
from roblox_r6_engine import (
    R6Pose,
    _DEFAULT_FACES,
    _SKINS,
    _solve_ground_fix,
    ease_back_out,
    ease_quint_out,
    register_r6_meshes,
)

# All Visual V6/V7/V8 Modules + Frozen Contracts (ZERO corporate ui_cards_v2!)
from v6.cinematography_subs_v6 import (
    build_baam_words_v8,
    build_shot_table_v6,
    compose_youtube_thumbnail_v6,
    query_baam_word_v8,
    query_shot_v6,
    render_baam_subtitle_rgba,
)
from v6.contracts_v6 import (
    BLOCK_TIMINGS,
    MaterialMode,
    PostFXParams,
    ShotSpec,
    TOTAL_DURATION,
)
from v6.moon_poses_v6 import emit_v6_smear_arcs, eval_demo_v6_pose
from v6.roblox_ui_v8 import (
    export_roblox_ui_qa_sheet,
    make_roblox_hotbar_inspect,
    make_roblox_patch_nerf_modal,
    make_roblox_proximity_prompt,
    make_roblox_pvp_topbar,
    make_roblox_subscribe_button,
    make_roblox_zone_banner,
)
from v6.sets_showcase_v6 import (
    build_coliseo_v6,
    build_guild_hall_v6,
    build_harbor_cafe_v6,
    build_macro_insert_stage_v6,
    register_v6_world_textures,
)
from v6.shaders_post_v6 import (
    FS_QUAD_VS_V6,
    SCENE_FS_V6,
    SCENE_VS_V6,
    SKY_FS_V7,
    V6PostPipeline,
    eval_post_fx_v6,
    eval_spring_shake_v6,
)
from v6.ugc_meshes_clothing_v6 import (
    draw_crowd_member_v7,
    draw_v6_headgear,
    draw_v6_prop,
    draw_v6_torso_accessories,
    generate_v6_hd_clothing,
    register_v6_ugc_meshes,
)


WINGET_FFMPEG_DIR = (
    r"C:\Users\jairb\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-9.0.2-essentials_build\bin"
)
_WINGET_FFMPEG = os.path.join(WINGET_FFMPEG_DIR, "ffmpeg.exe")
_WINGET_FFPROBE = os.path.join(WINGET_FFMPEG_DIR, "ffprobe.exe")
FFMPEG_V6 = _WINGET_FFMPEG if os.path.exists(_WINGET_FFMPEG) else (shutil.which("ffmpeg") or _WINGET_FFMPEG)
FFPROBE_V6 = _WINGET_FFPROBE if os.path.exists(_WINGET_FFPROBE) else (shutil.which("ffprobe") or _WINGET_FFPROBE)


_IDENT4_BYTES: bytes = np.eye(4, dtype=np.float32).T.tobytes()


@dataclass
class StaticOpaqueGroup:
    """Single pre-merged world-space static VBO/VAO sharing identical material & texture state."""
    vbo: moderngl.Buffer
    vao_main: moderngl.VertexArray
    col: Tuple[float, float, float, float]
    tx: Optional[moderngl.Texture]
    em: float
    s_str: float
    s_pow: float
    unlit: bool
    dbl: bool
    mat_mode: int
    rim_str: Optional[float]
    rim_col: Optional[Tuple[float, float, float]]


@dataclass
class StaticSetBatch:
    """Cached GPU representation of a static 3D set: 1 unified shadow VAO + material-grouped opaque VAOs."""
    vbo_shadow: Optional[moderngl.Buffer]
    vao_shadow: Optional[moderngl.VertexArray]
    opaque_groups: List[StaticOpaqueGroup]
    alpha_items: List[tuple]
    env_template: dict
    source_draw_count: int = 0

    def release(self):
        for obj in (self.vao_shadow, self.vbo_shadow):
            if obj is not None:
                try:
                    obj.release()
                except Exception:
                    pass
        for grp in self.opaque_groups:
            for obj in (grp.vao_main, grp.vbo):
                try:
                    obj.release()
                except Exception:
                    pass
        self.opaque_groups.clear()
        self.alpha_items.clear()


class AsyncFFmpegPBOPipe:
    """
    Asynchronous Double-PBO GPU -> CPU readback + bounded-queue background FFmpeg stdin writer.
    - All OpenGL calls (`fbo_read.read_into`, `pbo.read_into`, `pbo.release`) run strictly on the main thread.
    - Frame N+1 renders on GPU while Frame N transfers via PBO and Frame N-1 encodes in FFmpeg `h264_amf`.
    - Guarantees strict frame ordering (`0 .. total_frames-1`), zero drops/duplicates, zero `stderr` pipe
      deadlocks on 15-30 minute episodes, and clean buffer teardown.
    """

    def __init__(self, eng: "DemoV6Engine", cmd: List[str], pool_size: int = 6):
        self.eng = eng
        self.frame_nbytes = eng.W * eng.H * 3
        self.pbos = [
            eng.ctx.buffer(reserve=self.frame_nbytes, dynamic=True)
            for _ in range(2)
        ]
        self.free_q: queue.Queue = queue.Queue(maxsize=pool_size)
        for _ in range(pool_size):
            self.free_q.put(bytearray(self.frame_nbytes))
        self.write_q: queue.Queue = queue.Queue(maxsize=pool_size)

        self.abort_event = threading.Event()
        self.writer_error: Optional[BaseException] = None
        self.frames_submitted: int = 0
        self.frames_written: int = 0
        self._has_pending: bool = False
        self._pending_slot: int = 0
        self._pending_frame_idx: int = -1
        self._stderr_tail: deque = deque(maxlen=160)
        self._closed: bool = False

        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        self._stderr_thread = threading.Thread(
            target=self._drain_stderr, name="ffmpeg-stderr-drain", daemon=True
        )
        self._writer_thread = threading.Thread(
            target=self._writer_loop, name="ffmpeg-stdin-writer", daemon=False
        )
        self._stderr_thread.start()
        self._writer_thread.start()

    def _drain_stderr(self):
        stream = self.proc.stderr
        if stream is None:
            return
        try:
            for raw_line in iter(stream.readline, b""):
                if not raw_line:
                    break
                self._stderr_tail.append(raw_line.decode("utf-8", errors="replace"))
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    def _writer_loop(self):
        stdin = self.proc.stdin
        expected_idx = 0
        try:
            if stdin is None:
                raise RuntimeError("FFmpeg stdin pipe is None")
            while True:
                item = self.write_q.get()
                if item is None:
                    break
                frame_idx, buf = item
                if frame_idx != expected_idx:
                    raise AssertionError(
                        f"AsyncFFmpegPBOPipe frame order mismatch: expected {expected_idx}, got {frame_idx}"
                    )
                mv = memoryview(buf)
                written = 0
                total = len(mv)
                while written < total:
                    n = stdin.write(mv[written:])
                    if not n:
                        raise BrokenPipeError("FFmpeg stdin returned 0 bytes written")
                    written += n
                expected_idx += 1
                self.frames_written = expected_idx
                self.free_q.put(buf)
            stdin.flush()
            stdin.close()
        except BaseException as exc:
            self.writer_error = exc
            self.abort_event.set()
            try:
                if stdin is not None and not stdin.closed:
                    stdin.close()
            except Exception:
                pass

    def _acquire_buf(self) -> bytearray:
        while True:
            if self.abort_event.is_set():
                raise RuntimeError(f"FFmpeg writer aborted early: {self.writer_error}") from self.writer_error
            try:
                return self.free_q.get(timeout=0.1)
            except queue.Empty:
                if self.proc.poll() is not None:
                    err_txt = "".join(self._stderr_tail)[-1800:]
                    raise RuntimeError(f"FFmpeg exited prematurely ({self.proc.returncode}):\n{err_txt}")

    def _enqueue_frame(self, frame_idx: int, buf: bytearray) -> None:
        while True:
            if self.abort_event.is_set():
                raise RuntimeError(f"FFmpeg writer aborted early: {self.writer_error}") from self.writer_error
            try:
                self.write_q.put((frame_idx, buf), timeout=0.1)
                return
            except queue.Full:
                if self.proc.poll() is not None:
                    err_txt = "".join(self._stderr_tail)[-1800:]
                    raise RuntimeError(f"FFmpeg exited prematurely ({self.proc.returncode}):\n{err_txt}")

    def submit_current_fbo(self, frame_idx: int) -> None:
        """
        Main-thread only: kick off async GPU -> PBO DMA for `frame_idx`, then harvest
        the previously queued frame (`frame_idx - 1`) from the opposite PBO into the writer queue.
        """
        cur_slot = frame_idx & 1
        # Schedule async GPU -> PBO transfer for the frame just rendered into `fbo_read`
        self.eng.fbo_read.read_into(self.pbos[cur_slot], components=3, alignment=1)
        self.frames_submitted += 1

        if self._has_pending:
            prev_slot = self._pending_slot
            prev_idx = self._pending_frame_idx
            buf = self._acquire_buf()
            self.pbos[prev_slot].read_into(buf)
            self._enqueue_frame(prev_idx, buf)

        self._has_pending = True
        self._pending_slot = cur_slot
        self._pending_frame_idx = frame_idx

    def finish(self, expected_total_frames: int) -> None:
        """Flush final pending PBO frame, close FFmpeg cleanly, verify frame count & exit status."""
        if self._closed:
            return
        self._closed = True
        try:
            if self._has_pending:
                buf = self._acquire_buf()
                self.pbos[self._pending_slot].read_into(buf)
                self._enqueue_frame(self._pending_frame_idx, buf)
                self._has_pending = False

            self.write_q.put(None)
            self._writer_thread.join()
            ret = self.proc.wait()
            self._stderr_thread.join(timeout=5.0)

            if self.writer_error is not None:
                err_txt = "".join(self._stderr_tail)[-1800:]
                raise RuntimeError(
                    f"AsyncFFmpegPBOPipe writer failed: {self.writer_error}\n{err_txt}"
                ) from self.writer_error
            if ret != 0:
                err_txt = "".join(self._stderr_tail)[-1800:]
                raise RuntimeError(f"FFmpeg V8 encode failed ({ret}):\n{err_txt}")
            if self.frames_written != expected_total_frames:
                raise RuntimeError(
                    f"AsyncFFmpegPBOPipe frame count mismatch: wrote {self.frames_written} != expected {expected_total_frames}"
                )
        finally:
            self._release_pbos()

    def abort(self) -> None:
        """Emergency cleanup if an exception occurs before `finish()`."""
        if self._closed:
            return
        self._closed = True
        self.abort_event.set()
        try:
            self.write_q.put_nowait(None)
        except queue.Full:
            pass
        if self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass
        try:
            self._writer_thread.join(timeout=3.0)
        except Exception:
            pass
        try:
            self._stderr_thread.join(timeout=2.0)
        except Exception:
            pass
        self._release_pbos()

    def _release_pbos(self) -> None:
        for pbo in self.pbos:
            try:
                pbo.release()
            except Exception:
                pass
        self.pbos.clear()


# ===========================================================================
# 1. DEMO V6 GPU ENGINE (PBR-LITE SCENE SHADER + SSAO/IMPACT POST + V6 UGC)
# ===========================================================================
class DemoV6Engine(EP1RobloxEngine):
    """
    Motor Roblox Studio V8 Optimized OpenGL 3.3 Core GPU Engine:
      - Replaces V5 `prog_scene` with `SCENE_VS_V6`/`SCENE_FS_V6` and rebinds ALL meshes
        (base primitives, R6 filleted blocks, and 16 sculpted V6 `.obj` meshes) to V6 shaders.
      - Per-draw-call `u_mat_mode`, `u_rim_str`, `u_rim_col` support via `queue(...)`.
      - Static set GPU VBO/VAO batching (`activate_static_set`) collapsing ~250 static set
        draws into 1 unified shadow VAO + ~15-22 material-grouped opaque VAOs.
      - Configurable camera-focused shadow map (`shadow_size`: 2048 default / 4096 ultra).
      - 62 1024x1024 HD woven Roblox clothing textures (`generate_v6_hd_clothing`).
      - 11 3x-supersampled V6 world textures (`register_v6_world_textures`).
      - Preserves V5 `RobloxFaceRig` (`faces_ugc_v5/`) & `GPUParticleSystem` (`particles_gpu.py`).
      - Runs `V6PostPipeline` (half-res bilateral SSAO + 12-tap DoF + radial CA + HDR Bloom +
        Roblox ACES + 15fps anime speedlines + 2-mode B&W sakuga impact frames).
    """

    def __init__(self, width: int = 1920, height: int = 1080, shadow_size: int = 2048):
        super().__init__(width, height)

        # Release legacy V1 prog_scene and recompile with V6 PBR-Lite MaterialMode shader
        old_prog = self.prog_scene
        old_meshes = self.meshes
        self.prog_scene = self.ctx.program(vertex_shader=SCENE_VS_V6, fragment_shader=SCENE_FS_V6)
        self.meshes = {}
        self._base_vbos: Dict[str, moderngl.Buffer] = {}
        self._mesh_cpu_verts: Dict[str, np.ndarray] = {}

        # Rebuild all 26 base meshes bound strictly to V6 `self.prog_scene` & `self.prog_shadow`
        for name, arr in (
            ("box", build_beveled_box(0.036)),
            ("cyl", build_beveled_cylinder(28, 0.07)),
            ("disk", build_disk(44)),
            ("cone", build_cone(22)),
            ("sphere", build_sphere(12, 18)),
            ("quad", build_quad()),
            ("r6_head", build_roblox_head(32)),
            ("face_wrap", build_face_wrap(radius=0.674, arc_deg=126.0, height=0.96, segs=24)),
            ("top_hat", build_top_hat_ugc(32)),
            ("bowtie", build_bowtie_ugc()),
            ("workclock", build_workclock_headphones(26)),
            ("red_scarf", build_red_roblox_scarf(26)),
            ("hair_beautiful", build_hair_beautiful_roblox()),
            ("hair_shaggy", build_hair_shaggy_roblox()),
            ("rblx_cap", build_roblox_cap(26)),
            ("fedora", build_classic_fedora(44)),
            ("fedora_band", build_fedora_band(44)),
            ("hair_sora", build_hair_sora_ugc()),
            ("hair_sora_pony", build_hair_sora_ponytail()),
            ("hair_bacon", build_hair_bacon_ugc()),
            ("hair_girl", build_hair_long_girl_ugc()),
            ("hair_spiky", build_hair_spiky_ugc()),
            ("scarf", build_scarf_ugc()),
            ("slash_arc", build_slash_arc()),
            ("torus", build_torus(0.22, 0.036, 22, 10)),
            ("blade", build_diamond_blade()),
        ):
            arr_f32 = np.ascontiguousarray(arr, dtype=np.float32).reshape(-1, 8)
            vbo = self.ctx.buffer(arr_f32.tobytes())
            vao_main = self.ctx.vertex_array(
                self.prog_scene, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")]
            )
            vao_sh = self.ctx.vertex_array(self.prog_shadow, [(vbo, "3f 20x", "in_pos")])
            self._base_vbos[name] = vbo
            self._mesh_cpu_verts[name] = arr_f32
            self.meshes[name] = (vao_main, vao_sh)

        # Clean up legacy V1 VAOs & shader program
        for vao_m, vao_s in old_meshes.values():
            for v in (vao_m, vao_s):
                try:
                    v.release()
                except Exception:
                    pass
        try:
            old_prog.release()
        except Exception:
            pass

        # V7 Upgrade 1: Replace legacy 2D skybox shader with true GPU FBM volumetric `SKY_FS_V7`!
        for old_obj in (self.vao_sky, self.prog_sky):
            try:
                old_obj.release()
            except Exception:
                pass
        self.prog_sky = self.ctx.program(vertex_shader=FS_QUAD_VS_V6, fragment_shader=SKY_FS_V7)
        self._sky_vbo = self.ctx.buffer(
            np.array([-1.0, -1.0, 1.0, -1.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, 1.0], dtype=np.float32).tobytes()
        )
        self.vao_sky = self.ctx.vertex_array(self.prog_sky, [(self._sky_vbo, "2f", "in_pos")])

        # Configurable camera-focused shadow map (2048 default / 4096 ultra) for 12-tap IGN Poisson shadows!
        for old_sh in (self.fbo_shadow, self.shadow_tex):
            try:
                old_sh.release()
            except Exception:
                pass
        self.shadow_size = int(shadow_size)
        self.shadow_tex = self.ctx.depth_texture((self.shadow_size, self.shadow_size))
        self.shadow_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.shadow_tex.repeat_x = False
        self.shadow_tex.repeat_y = False
        self.fbo_shadow = self.ctx.framebuffer(depth_attachment=self.shadow_tex)

        # V7 Upgrade 3: Soft radial grounded foot contact shadow texture (`v6_contact_shadow`)
        yy, xx = np.mgrid[0:128, 0:128].astype(np.float32)
        rr = np.sqrt(((xx - 63.5) / 62.0) ** 2 + ((yy - 63.5) / 62.0) ** 2)
        fall = np.clip(1.0 - rr * rr, 0.0, 1.0) ** 2.15
        cs_rgba = np.zeros((128, 128, 4), dtype=np.uint8)
        cs_rgba[:, :, 0] = 14
        cs_rgba[:, :, 1] = 16
        cs_rgba[:, :, 2] = 28
        cs_rgba[:, :, 3] = np.clip(fall * 188.0, 0.0, 255.0).astype(np.uint8)
        self.tex["v6_contact_shadow"] = self._upload_tex(cs_rgba, repeat=False, mipmap=True)

        # Register smooth-filleted R6 torso/limb, then V6/V7 sculpted `.obj` meshes (which overwrite
        # `r6_torso`/`r6_limb` with UV-clean end-caps!) + V7 world textures
        register_r6_meshes(self)
        register_v6_ugc_meshes(self, force_rebuild=False)
        register_v6_world_textures(self)

        # Capture CPU vertex arrays for V6/R6 meshes once so static set batching can bake any mesh!
        for mname, vbo in getattr(self, "_v6_vbos", {}).items():
            self._mesh_cpu_verts[mname] = np.frombuffer(vbo.read(), dtype=np.float32).reshape(-1, 8).copy()

        # Static set GPU batch cache (populated lazily once per set key & released cleanly on teardown)
        self.static_set_cache: Dict[Tuple, StaticSetBatch] = {}
        self.active_static_batches: List[StaticSetBatch] = []

        # V6 Post-Process Pipeline (half-res 16-tap spiral SSAO + bilateral blur + DoF + CA + Impact)
        self.v6_post = V6PostPipeline(self.ctx, self.W, self.H, self.SW, self.SH)

        # V5 Cohesive Chibi-UGC Multi-Layer GPU Facial Rig (`faces_ugc_v5/`) & FBM Particle System
        self.face_rig = RobloxFaceRig(self.ctx)
        self.face_rig.bind_face_mesh(build_face_wrap(radius=0.674, arc_deg=126.0, height=0.96, segs=24))
        self.face_rig_queue: List[Tuple[np.ndarray, FaceRigState]] = []
        self.particles = GPUParticleSystem(self.ctx)

        # VRAM overlay caches (authentic V8 Roblox UI widgets, Patch 2.0 24-step cooldown modal,
        # ProximityPrompts, and exact Baam 1-word sticker subtitles cached by `(word_str, is_red)`)
        self.ui_cache: Dict[str, Tuple[moderngl.Texture, int, int]] = {}
        self.patch_modal_cache: Dict[int, Tuple[moderngl.Texture, int, int]] = {}
        self.prompt_cache: Dict[Tuple[str, str], Tuple[moderngl.Texture, int, int]] = {}
        self.baam_sub_cache: Dict[Tuple[str, bool], Tuple[moderngl.Texture, int, int]] = {}

    def _load_base_textures(self):
        # 1. V6 1024x1024 HD woven Roblox clothing (all 7 cast + all 8 crowd outfits!)
        self.cloth = {
            k: self._upload_tex(v, repeat=False, mipmap=True)
            for k, v in generate_v6_hd_clothing().items()
        }

        # 2. Core shared textures & atmospheric skyboxes
        self.tex["white"] = self._upload_tex(np.full((2, 2, 4), 255, dtype=np.uint8), repeat=True, mipmap=False)
        self.tex["hair"] = self._upload_tex(make_hair_tex(), repeat=True)
        self.tex["r_badge"] = self._upload_tex(make_roblox_r_badge_tex(), repeat=False)
        self.tex["brick"] = self._upload_tex(make_brick_tex(), repeat=True)
        self.tex["brick_dark"] = self._upload_tex(
            make_brick_tex(base=(110, 104, 118), mortar=(58, 52, 68)), repeat=True
        )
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
        for sk in ("sunset", "guild", "night_rain", "harbor", "lava", "starlit", "ice"):
            self.tex[f"sky_{sk}"] = self._upload_tex(make_sky_palette(sk), repeat=True, mipmap=False)

        # 3. Lightweight face key registry matching `faces_ugc_v5/` (real face rendering uses `self.face_rig`)
        v5_dir = os.path.join(ROOT, "faces_ugc_v5")
        self.faces = {}
        if os.path.isdir(v5_dir):
            for fn in sorted(os.listdir(v5_dir)):
                if fn.endswith(".png"):
                    self.faces[os.path.splitext(fn)[0]] = self.tex["white"]
        self.ep1_hud_cache = {}

    def queue(
        self,
        mesh: str,
        model: np.ndarray,
        color=(1.0, 1.0, 1.0, 1.0),
        tex=None,
        uv_scale=(1.0, 1.0),
        emissive: float = 0.0,
        spec_str: float = 0.22,
        spec_pow: float = 32.0,
        unlit: bool = False,
        cast_shadow: bool = True,
        alpha: bool = False,
        double_sided: bool = False,
        mat_mode: int = MaterialMode.SMOOTH_PLASTIC,
        rim_str: Optional[float] = None,
        rim_col: Optional[Tuple[float, float, float]] = None,
    ):
        item = (
            mesh,
            model,
            color,
            tex,
            uv_scale,
            float(emissive),
            float(spec_str),
            float(spec_pow),
            bool(unlit),
            bool(cast_shadow),
            bool(double_sided),
            int(mat_mode),
            rim_str,
            rim_col,
        )
        if alpha or color[3] < 0.99:
            self.draw_queue_alpha.append(item)
        else:
            self.draw_queue_opaque.append(item)

    def get_ui_card(self, key: str) -> Tuple[moderngl.Texture, int, int]:
        """Return VRAM-cached authentic 4x-supersampled V8 Roblox UI widget `(gl_tex, px_w, px_h)`."""
        if key not in self.ui_cache:
            if key.startswith("loc:"):
                place, sub = key[4:].split("|", 1)
                rgba, pw, ph = make_roblox_zone_banner(place, sub)
            elif key.startswith("matchup:"):
                t_str = key[8:]
                secs = int(t_str.split(":")[-1])
                rgba, pw, ph = make_roblox_pvp_topbar(
                    "LOS SOBRAS", "F", "LEGIÓN DORADA", "S", t_str, urgent=(secs <= 5)
                )
            elif key == "card:ability":
                rgba, pw, ph = make_roblox_hotbar_inspect("ability")
            elif key == "card:item":
                rgba, pw, ph = make_roblox_hotbar_inspect("item")
            elif key.startswith("cta:"):
                rgba, pw, ph = make_roblox_subscribe_button("SUSCRÍBETE")
            else:
                raise ValueError(f"Unknown V8 Roblox UI key: {key}")
            tex = self._upload_tex(rgba, repeat=False, mipmap=False)
            self.ui_cache[key] = (tex, pw, ph)
        return self.ui_cache[key]

    def get_patch_modal(self, progress: float) -> Tuple[moderngl.Texture, int, int]:
        """Return VRAM-cached Roblox Admin Patch 2.0 Nerf Modal quantized to 24 smooth countdown steps."""
        step = int(round(max(0.0, min(1.0, float(progress))) * 24.0))
        cached = self.patch_modal_cache.get(step)
        if cached is None:
            rgba, pw, ph = make_roblox_patch_nerf_modal(progress=step / 24.0)
            cached = (self._upload_tex(rgba, repeat=False, mipmap=False), pw, ph)
            self.patch_modal_cache[step] = cached
        return cached

    def get_proximity_prompt(self, shot_kind: str, callout_text: str) -> Tuple[moderngl.Texture, int, int]:
        """Return VRAM-cached Roblox `[E]`/`[Q]` ProximityPrompt widget for a macro insert shot."""
        key = (str(shot_kind), str(callout_text))
        cached = self.prompt_cache.get(key)
        if cached is None:
            rgba, pw, ph = make_roblox_proximity_prompt(shot_kind, callout_text)
            cached = (self._upload_tex(rgba, repeat=False, mipmap=False), pw, ph)
            self.prompt_cache[key] = cached
        return cached

    def get_baam_sub(self, word_str: str, is_red: bool) -> Tuple[moderngl.Texture, int, int]:
        """Return VRAM-cached exact Baam (`@Baamcito`) 1-word sticker subtitle keyed by `(word_str, is_red)`."""
        key = (str(word_str), bool(is_red))
        cached = self.baam_sub_cache.get(key)
        if cached is None:
            rgba, pw, ph = render_baam_subtitle_rgba(word_str, is_red=bool(is_red))
            cached = (self._upload_tex(rgba, repeat=False, mipmap=False), pw, ph)
            self.baam_sub_cache[key] = cached
        return cached

    def overlay_px(
        self,
        overlays: list,
        tex_wh: Tuple[moderngl.Texture, int, int],
        x_px: float,
        y_px: float,
        alpha: float = 1.0,
        scale: float = 1.0,
        anchor: str = "center",
    ):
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
        overlays.append((tex, cx_ndc, cy_ndc, half_w, half_h, float(alpha)))

    def _bake_static_mesh_world(
        self,
        mesh_name: str,
        model: np.ndarray,
        uv_scale: Tuple[float, float],
    ) -> np.ndarray:
        """Transform a mesh's local (N, 8) vertices into world-space + pre-scaled UVs once for GPU batching."""
        verts = self._mesh_cpu_verts[mesh_name]
        M3 = np.asarray(model[:3, :3], dtype=np.float32)
        t3 = np.asarray(model[:3, 3], dtype=np.float32)

        wpos = verts[:, 0:3] @ M3.T + t3
        try:
            inv_t = np.linalg.inv(M3).T.astype(np.float32)
        except np.linalg.LinAlgError:
            inv_t = np.eye(3, dtype=np.float32)
        wn = verts[:, 3:6] @ inv_t.T
        nlen = np.linalg.norm(wn, axis=1, keepdims=True)
        valid_n = nlen > 1e-5
        safe_len = np.where(valid_n, nlen, 1.0)
        wn = np.where(valid_n, wn / safe_len, np.array([0.0, 1.0, 0.0], dtype=np.float32))

        su, sv = float(uv_scale[0]), float(uv_scale[1])
        wuv = np.empty_like(verts[:, 6:8])
        wuv[:, 0] = verts[:, 6] * su
        wuv[:, 1] = verts[:, 7] * sv

        baked = np.concatenate((wpos, wn, wuv), axis=1).astype(np.float32, copy=False)
        if float(np.linalg.det(M3)) < 0.0 and (len(baked) % 3 == 0):
            baked = baked.reshape(-1, 3, 8)[:, [0, 2, 1], :].reshape(-1, 8).copy()
        return baked

    def _build_static_set_batch(self, static_builder_fn: Callable[[], dict]) -> StaticSetBatch:
        """Capture a set's static draw calls once and compile them into unified shadow + material-grouped VAOs."""
        prev_opaque = self.draw_queue_opaque
        prev_alpha = self.draw_queue_alpha
        cap_opaque: List[tuple] = []
        cap_alpha: List[tuple] = []
        self.draw_queue_opaque = cap_opaque
        self.draw_queue_alpha = cap_alpha
        try:
            env_tpl = static_builder_fn()
        finally:
            self.draw_queue_opaque = prev_opaque
            self.draw_queue_alpha = prev_alpha

        shadow_pos_chunks: List[np.ndarray] = []
        grouped_chunks: "OrderedDict[Tuple, Tuple[tuple, List[np.ndarray]]]" = OrderedDict()

        for (
            mesh,
            model,
            col,
            tx,
            uv_sc,
            em,
            s_str,
            s_pow,
            unlit,
            cast_sh,
            dbl,
            mat_mode,
            r_str,
            r_col,
        ) in cap_opaque:
            if mesh not in self._mesh_cpu_verts:
                # Graceful fallback if any custom runtime mesh wasn't in CPU cache yet
                vbo_src = self._v6_vbos.get(mesh) or self._base_vbos.get(mesh)
                if vbo_src is None:
                    raise KeyError(f"Static batching missing CPU vertex data for mesh '{mesh}'")
                self._mesh_cpu_verts[mesh] = np.frombuffer(vbo_src.read(), dtype=np.float32).reshape(-1, 8).copy()

            baked = self._bake_static_mesh_world(mesh, model, uv_sc)
            if cast_sh:
                shadow_pos_chunks.append(np.ascontiguousarray(baked[:, 0:3], dtype=np.float32))

            col_f = (float(col[0]), float(col[1]), float(col[2]), float(col[3]))
            r_col_f = None if r_col is None else (float(r_col[0]), float(r_col[1]), float(r_col[2]))
            state_key = (
                id(tx) if tx is not None else 0,
                tuple(round(c, 5) for c in col_f),
                round(float(em), 5),
                round(float(s_str), 5),
                round(float(s_pow), 5),
                bool(unlit),
                bool(dbl),
                int(mat_mode),
                None if r_str is None else round(float(r_str), 5),
                None if r_col_f is None else tuple(round(c, 5) for c in r_col_f),
            )
            entry = grouped_chunks.get(state_key)
            if entry is None:
                meta = (col_f, tx, float(em), float(s_str), float(s_pow), bool(unlit), bool(dbl), int(mat_mode), r_str, r_col_f)
                grouped_chunks[state_key] = (meta, [baked])
            else:
                entry[1].append(baked)

        vbo_shadow = None
        vao_shadow = None
        if shadow_pos_chunks:
            sh_arr = np.ascontiguousarray(np.concatenate(shadow_pos_chunks, axis=0), dtype=np.float32)
            vbo_shadow = self.ctx.buffer(sh_arr.tobytes())
            vao_shadow = self.ctx.vertex_array(self.prog_shadow, [(vbo_shadow, "3f", "in_pos")])

        opaque_groups: List[StaticOpaqueGroup] = []
        for meta, chunks in grouped_chunks.values():
            col_f, tx, em, s_str, s_pow, unlit, dbl, mat_mode, r_str, r_col_f = meta
            merged = np.ascontiguousarray(np.concatenate(chunks, axis=0), dtype=np.float32)
            vbo = self.ctx.buffer(merged.tobytes())
            vao_main = self.ctx.vertex_array(
                self.prog_scene, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")]
            )
            opaque_groups.append(
                StaticOpaqueGroup(
                    vbo=vbo,
                    vao_main=vao_main,
                    col=col_f,
                    tx=tx,
                    em=em,
                    s_str=s_str,
                    s_pow=s_pow,
                    unlit=unlit,
                    dbl=dbl,
                    mat_mode=mat_mode,
                    rim_str=r_str,
                    rim_col=r_col_f,
                )
            )

        env_saved = {**env_tpl, "pt_lights": list(env_tpl.get("pt_lights", ()))}
        return StaticSetBatch(
            vbo_shadow=vbo_shadow,
            vao_shadow=vao_shadow,
            opaque_groups=opaque_groups,
            alpha_items=cap_alpha,
            env_template=env_saved,
            source_draw_count=len(cap_opaque),
        )

    def activate_static_set(self, cache_key: Tuple, static_builder_fn: Callable[[], dict]) -> dict:
        """
        Return fresh env dict for `cache_key` and schedule its GPU-cached static VBO batch for this frame.
        Compiles the static set once per unique `cache_key` (scene / state / macro stage).
        """
        batch = self.static_set_cache.get(cache_key)
        if batch is None:
            batch = self._build_static_set_batch(static_builder_fn)
            self.static_set_cache[cache_key] = batch
        self.active_static_batches.append(batch)
        if batch.alpha_items:
            self.draw_queue_alpha.extend(batch.alpha_items)
        return {
            **batch.env_template,
            "pt_lights": list(batch.env_template.get("pt_lights", ())),
        }

    def render_frame_v6(
        self,
        cam_pos,
        cam_target,
        fov: float = 42.0,
        focus_dist: float = 9.0,
        focus_range: float = 8.5,
        dof_str: float = 0.68,
        env: Optional[dict] = None,
        pfx: Optional[PostFXParams] = None,
        overlays: Optional[list] = None,
        cam_roll: float = 0.0,
        frost_tint: float = 0.0,
        t: float = 0.0,
        t_sim: Optional[float] = None,
        sky_mode: Optional[int] = None,
        is_macro: bool = False,
    ):
        """Full V8 7-pass GPU pipeline: Batched Shadow -> HDR Scene (SKY_FS_V7 + Static Batches + Dynamic PBR-Lite + V5 Faces + FBM Particles) -> Bloom -> SSAO+DoF+CA+Sobel Impact -> 2D Overlays -> Flip."""
        if pfx is None:
            pfx = PostFXParams()
        if t_sim is None:
            t_sim = t

        near, far = 0.25, 130.0
        up_vec = (
            (math.sin(math.radians(cam_roll)), math.cos(math.radians(cam_roll)), 0.0)
            if abs(cam_roll) > 0.01
            else (0.0, 1.0, 0.0)
        )
        view = mat_lookat(cam_pos, cam_target, up=up_vec)
        vp = mat_persp(fov, self.W / self.H, near, far) @ view

        sun_dir = np.array(env["sun_dir"], dtype=np.float32)
        sun_dir /= np.linalg.norm(sun_dir) + 1e-8
        sun_col = env["sun_col"]
        sky_amb = env["sky_amb"]
        gnd_amb = env["gnd_amb"]
        fog_col = env["fog_col"]
        fog_den = env["fog_density"]
        point_lights = env.get("pt_lights", [])

        # Resolve SKY_FS_V7 atmospheric mode: 0=Coliseo sunset, 1=Harbor sunlit azure, 2=Guild skylight
        if sky_mode is None:
            sk_k = str(env.get("sky_key", "sky_sunset"))
            if "harbor" in sk_k:
                sky_mode = 1
            elif "guild" in sk_k:
                sky_mode = 2
            else:
                sky_mode = 0

        # Camera-focused tight shadow frustum centered on active stage/macro target
        if is_macro:
            sh_center = np.array([float(cam_target[0]), float(cam_target[1]), float(cam_target[2])], dtype=np.float32)
            light_pos = sh_center + sun_dir * 18.0
            light_vp = mat_ortho(-6.0, 6.0, -6.0, 6.0, 1.0, 42.0) @ mat_lookat(light_pos, sh_center)
        else:
            sh_center = np.array([float(cam_target[0]), 0.5, float(cam_target[2])], dtype=np.float32)
            light_pos = sh_center + sun_dir * 28.0
            light_vp = mat_ortho(-14.5, 14.5, -14.5, 14.5, 1.0, 62.0) @ mat_lookat(light_pos, sh_center)

        # --- PASS 1: CAMERA-FOCUSED SHADOW MAP (STATIC SET = 1 UNIFIED DRAW CALL!) ---
        self.fbo_shadow.use()
        self.ctx.viewport = (0, 0, self.shadow_size, self.shadow_size)
        self.ctx.clear(depth=1.0)
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.ctx.disable(moderngl.BLEND)
        u_sh_model = self.prog_shadow["u_model"]
        self.prog_shadow["u_light_vp"].write(light_vp.T.tobytes())
        if self.active_static_batches:
            u_sh_model.write(_IDENT4_BYTES)
            for batch in self.active_static_batches:
                if batch.vao_shadow is not None:
                    batch.vao_shadow.render()
        meshes = self.meshes
        for item in self.draw_queue_opaque:
            if not item[9]:  # cast_shadow
                continue
            u_sh_model.write(item[1].T.tobytes())
            meshes[item[0]][1].render()

        # --- PASS 2: HDR 3D SCENE (1.25x SUPERSAMPLED) ---
        self.fbo_scene.use()
        self.ctx.viewport = (0, 0, self.SW, self.SH)
        self.ctx.clear(fog_col[0], fog_col[1], fog_col[2], 1.0, depth=1.0)

        # 2a. GPU Atmospheric Volumetric FBM Cloud Skybox (`SKY_FS_V7`)
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        cdir = np.array(cam_target) - np.array(cam_pos)
        self.prog_sky["u_yaw"].value = math.atan2(cdir[0], cdir[2]) / (2.0 * math.pi)
        self.prog_sky["u_pitch"].value = cdir[1] / (np.linalg.norm(cdir) + 1e-6)
        self.prog_sky["u_time"].value = float(t_sim)
        self.prog_sky["u_sky_mode"].value = int(sky_mode)
        self.vao_sky.render()

        # 2b. Opaque 3D geometry with V6 PBR-Lite MaterialModes + Studio Rim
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

        def_rim_str = float(pfx.rim_strength)
        def_rim_col = (float(pfx.rim_col[0]), float(pfx.rim_col[1]), float(pfx.rim_col[2]))
        white_tex = self.tex["white"]

        # Cache uniform handles locally for tight inner loops
        u_model = p["u_model"]
        u_color = p["u_color"]
        u_uv_scale = p["u_uv_scale"]
        u_emissive = p["u_emissive"]
        u_spec_str = p["u_spec_str"]
        u_spec_pow = p["u_spec_pow"]
        u_unlit = p["u_unlit"]
        u_mat_mode = p["u_mat_mode"]
        u_rim_str = p["u_rim_str"]
        u_rim_col = p["u_rim_col"]
        u_use_tex = p["u_use_tex"]

        # 2b-i. GPU-cached static set batches (single Identity u_model + pre-merged material/texture VAOs)
        if self.active_static_batches:
            u_model.write(_IDENT4_BYTES)
            u_uv_scale.value = (1.0, 1.0)
            cur_dbl: Optional[bool] = False  # CULL_FACE currently enabled
            cur_tex_id: Optional[int] = None
            cur_unlit: Optional[int] = None
            cur_mat_mode: Optional[int] = None
            cur_rim_str: Optional[float] = None
            cur_rim_col: Optional[Tuple[float, float, float]] = None
            for batch in self.active_static_batches:
                for grp in batch.opaque_groups:
                    if grp.dbl != cur_dbl:
                        if grp.dbl:
                            self.ctx.disable(moderngl.CULL_FACE)
                        else:
                            self.ctx.enable(moderngl.CULL_FACE)
                        cur_dbl = grp.dbl
                    u_color.value = grp.col
                    u_emissive.value = grp.em
                    u_spec_str.value = grp.s_str
                    u_spec_pow.value = grp.s_pow
                    unlit_i = 1 if grp.unlit else 0
                    if unlit_i != cur_unlit:
                        u_unlit.value = unlit_i
                        cur_unlit = unlit_i
                    if grp.mat_mode != cur_mat_mode:
                        u_mat_mode.value = grp.mat_mode
                        cur_mat_mode = grp.mat_mode
                    r_str_v = def_rim_str if grp.rim_str is None else float(grp.rim_str)
                    if r_str_v != cur_rim_str:
                        u_rim_str.value = r_str_v
                        cur_rim_str = r_str_v
                    rc = def_rim_col if grp.rim_col is None else grp.rim_col
                    if rc != cur_rim_col:
                        u_rim_col.value = rc
                        cur_rim_col = rc
                    tx = grp.tx
                    tx_id = id(tx) if tx is not None else 0
                    if tx_id != cur_tex_id:
                        if tx is not None:
                            tx.use(0)
                            u_use_tex.value = 1
                        else:
                            white_tex.use(0)
                            u_use_tex.value = 0
                        cur_tex_id = tx_id
                    grp.vao_main.render()

        def _draw_list(items):
            cur_dbl_d: Optional[bool] = None
            cur_tex_d: Optional[int] = None
            cur_unlit_d: Optional[int] = None
            cur_mat_d: Optional[int] = None
            cur_uv_d: Optional[Tuple[float, float]] = None
            cur_rstr_d: Optional[float] = None
            cur_rcol_d: Optional[Tuple[float, float, float]] = None
            for (
                mesh,
                model,
                col,
                tx,
                uv_sc,
                em,
                s_str,
                s_pow,
                unlit,
                _,
                dbl,
                mat_mode,
                item_rim_str,
                item_rim_col,
            ) in items:
                if dbl != cur_dbl_d:
                    if dbl:
                        self.ctx.disable(moderngl.CULL_FACE)
                    else:
                        self.ctx.enable(moderngl.CULL_FACE)
                    cur_dbl_d = dbl
                u_model.write(model.T.tobytes())
                u_color.value = col
                if uv_sc != cur_uv_d:
                    u_uv_scale.value = uv_sc
                    cur_uv_d = uv_sc
                u_emissive.value = em
                u_spec_str.value = s_str
                u_spec_pow.value = s_pow
                unlit_i = 1 if unlit else 0
                if unlit_i != cur_unlit_d:
                    u_unlit.value = unlit_i
                    cur_unlit_d = unlit_i
                if mat_mode != cur_mat_d:
                    u_mat_mode.value = mat_mode
                    cur_mat_d = mat_mode
                r_str_v = def_rim_str if item_rim_str is None else float(item_rim_str)
                if r_str_v != cur_rstr_d:
                    u_rim_str.value = r_str_v
                    cur_rstr_d = r_str_v
                rc_raw = def_rim_col if item_rim_col is None else item_rim_col
                rc = (float(rc_raw[0]), float(rc_raw[1]), float(rc_raw[2]))
                if rc != cur_rcol_d:
                    u_rim_col.value = rc
                    cur_rcol_d = rc
                tx_id = id(tx) if tx is not None else 0
                if tx_id != cur_tex_d:
                    if tx is not None:
                        tx.use(0)
                        u_use_tex.value = 1
                    else:
                        white_tex.use(0)
                        u_use_tex.value = 0
                    cur_tex_d = tx_id
                meshes[mesh][0].render()

        _draw_list(self.draw_queue_opaque)

        # 2b.5 V5 GPU MULTI-LAYER PARAMETRIC FACIAL RIG PASS (DEPTH-TESTED AGAINST OPAQUE HEADS!)
        if self.face_rig_queue:
            self.fbo_scene.depth_mask = False
            self.face_rig.render_queue(
                self.face_rig_queue,
                vp,
                light_vp,
                self.shadow_tex,
                cam_pos,
                sun_dir,
                sun_col,
                sky_amb,
                gnd_amb,
                fog_col,
                fog_den,
                pt_pos,
                pt_col,
                pt_rad,
            )
            self.face_rig_queue.clear()

        # 2c. Alpha-blended 3D objects sorted back-to-front (Gomita jelly shell, god-rays, 3D smears)
        if self.draw_queue_alpha:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.fbo_scene.depth_mask = False
            self.shadow_tex.use(1)
            cp = np.array(cam_pos, dtype=np.float32)
            self.draw_queue_alpha.sort(
                key=lambda it: float(np.sum((it[1][:3, 3] - cp) ** 2)), reverse=True
            )
            _draw_list(self.draw_queue_alpha)

        # 2d. V5 GPU PROCEDURAL FBM BILLBOARD PARTICLES & DUAL-MODE RIBBON VFX (HDR -> BLOOM!)
        self.fbo_scene.depth_mask = False
        self.particles.render(vp, view, cam_pos, t=t_sim)
        self.fbo_scene.depth_mask = True

        self.active_static_batches.clear()
        self.draw_queue_opaque.clear()
        self.draw_queue_alpha.clear()

        # --- PASS 3: QUARTER-RES HDR BLOOM ---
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

        # --- PASS 4: V6 SSAO + BILATERAL BLUR + DOF + RADIAL CA + BLOOM + ACES + SPEEDLINES + IMPACT ---
        self.v6_post.run_post(
            scene_col=self.scene_col,
            scene_depth=self.scene_depth,
            bloom_tex=self.bloom_a,
            fbo_comp=self.fbo_comp,
            near=near,
            far=far,
            focus_dist=focus_dist,
            focus_range=focus_range,
            dof_str=dof_str,
            pfx=pfx,
            t=t,
            fov=fov,
            frost_tint=frost_tint,
        )

        # --- PASS 5: CRISP 1:1 PIXEL-RATIO 2D OVERLAYS (UI CARDS / CALLOUT PILLS / V6 SUBS) ---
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

        # --- PASS 6: VERTICAL UV FLIP FOR TOP-DOWN RGB24 READBACK ---
        self.fbo_read.use()
        self.ctx.viewport = (0, 0, self.W, self.H)
        self.comp_tex.use(0)
        self.prog_flip["u_img"].value = 0
        self.vao_flip.render()

    def release(self):
        for batch in self.static_set_cache.values():
            try:
                batch.release()
            except Exception:
                pass
        self.static_set_cache.clear()
        self.active_static_batches.clear()
        try:
            self.v6_post.release()
        except Exception:
            pass
        try:
            self.ctx.release()
        except Exception:
            pass


# ===========================================================================
# 2. V6 R6 CHARACTER RENDERER (PBR MATERIAL MODES + SCULPTED UGC + V5 FACES)
# ===========================================================================
def draw_r6_character_v6(
    eng: DemoV6Engine,
    char_id: str,
    pos: Tuple[float, float, float],
    yaw: float,
    pose: R6Pose,
    t: float = 0.0,
    face: Optional[str] = None,
    face_pop: float = 0.0,
    prop: Optional[str] = None,
    prop_hand: str = "right",
    vel_y: float = 0.0,
    vel_fwd: float = 0.0,
    extra_scarf: bool = False,
    scale: float = 1.0,
    face_state: Optional[FaceRigState] = None,
) -> Dict[str, Tuple[float, float, float]]:
    """
    Render a V6 Roblox R6 hero character with:
      - Exact Motor6D joint hierarchy + vectorized foot-sole floor-contact solver (`_solve_ground_fix`)
      - 1024x1024 HD woven clothing textures with per-character PBR MaterialModes:
          * `MaterialMode.FABRIC` on Kiro's dark graphite suit, Beto/Nube/Rocco outfits (clean rim separation!)
          * `MaterialMode.METAL` on Dante's brushed golden armor
      - V6 sculpted `.obj` headgear (`draw_v6_headgear` — preserves Kiro's raised Fedora `y=0.365, pitch=-9.5`!)
      - V6 sculpted torso accessories (`draw_v6_torso_accessories` — Beto's backpack, Kiro's scarf, Dante's cape/pauldrons)
      - V6 sculpted props (`draw_v6_prop` — Solar Sword w/ removable 180g Crimson Crystal, 150g translucent Gomita w/ inner core)
      - V5 `RobloxFaceRig` multi-layer chibi face pass (zero occlusion, crisp toon lighting floor)
    """
    ry_rad = math.radians(yaw)
    sy, cy = math.sin(ry_rad), math.cos(ry_rad)
    wx = pos[0] + (pose.dx * cy + pose.dz * sy) * scale
    wz = pos[2] + (-pose.dx * sy + pose.dz * cy) * scale

    sq = max(-0.15, min(0.18, pose.squash))
    sq_y = 1.0 + sq
    sq_xz = 1.0 / math.sqrt(sq_y)

    torso_local = mat_trs((0.0, 2.0, 0.0), (pose.tp, pose.ty, pose.tr), (sq_xz, sq_y, sq_xz))
    l_leg_local = mat_trs((-0.50, 0.0, 0.0), (pose.llx, pose.lly, pose.llz))
    r_leg_local = mat_trs((0.50, 0.0, 0.0), (pose.rlx, pose.rly, pose.rlz))

    root_rot = (pose.root_rx, yaw + pose.root_ry, pose.root_rz)
    root_base = mat_trs((wx, pos[1], wz), root_rot, (scale, scale, scale))
    ground_fix = _solve_ground_fix(
        root_base, torso_local, l_leg_local, r_leg_local,
        pos[1], pose.air_y, pose.root_rx, pose.root_rz,
    )

    root = mat_trs((wx, pos[1] + ground_fix + pose.air_y * scale, wz), root_rot, (scale, scale, scale))
    torso_pivot = root @ torso_local

    head_c = _SKINS.get(char_id, (0.98, 0.85, 0.73, 1.0))
    torso_tex = eng.cloth[f"{char_id}_torso"]
    arm_tex = eng.cloth[f"{char_id}_arm"]
    leg_tex = eng.cloth[f"{char_id}_leg"]

    # MaterialMode selection: Dante wears metallic gold plate armor; Kiro & squad wear woven fabric!
    if char_id == "dante":
        body_mat = MaterialMode.METAL
        body_spec, body_pow = 0.84, 56.0
        leg_mat, leg_spec, leg_pow = MaterialMode.METAL, 0.78, 52.0
        body_rim = None
    elif char_id == "kiro":
        body_mat = MaterialMode.FABRIC
        body_spec, body_pow = 0.24, 34.0
        leg_mat, leg_spec, leg_pow = MaterialMode.FABRIC, 0.22, 32.0
        # Slight extra grazing sheen/rim separation on Kiro's iconic black blazer & slacks
        body_rim = 0.62
    else:
        body_mat = MaterialMode.FABRIC
        body_spec, body_pow = 0.22, 32.0
        leg_mat, leg_spec, leg_pow = MaterialMode.FABRIC, 0.20, 30.0
        body_rim = None

    # 1. NATIVE SMOOTH-FILLETED R6 TORSO + V6 SCULPTED TORSO ACCESSORIES
    eng.queue(
        "r6_torso",
        torso_pivot @ mat_trs((0.0, 1.0, 0.0)),
        color=(1.0, 1.0, 1.0, 1.0),
        tex=torso_tex,
        spec_str=body_spec,
        spec_pow=body_pow,
        mat_mode=body_mat,
        rim_str=body_rim,
    )
    cape_dyn = max(4.0, min(58.0, 11.0 - vel_y * 7.5 + abs(vel_fwd) * 5.5 + math.sin(t * 3.6) * 3.0))
    draw_v6_torso_accessories(eng, char_id, torso_pivot, cape_dyn, t, extra_scarf=extra_scarf)

    # 2. LEFT & RIGHT HIP MOTOR6D (PARENTED TO TORSO -> ZERO WAIST SHEARING!) + GROUNDED FOOT CONTACT SHADOWS
    cs_tex = eng.tex.get("v6_contact_shadow")
    floor_y = float(pos[1])
    air_fade = max(0.0, 1.0 - max(0.0, pose.air_y) / 2.2)
    allow_cs = (cs_tex is not None) and (air_fade > 0.03) and (abs(pose.root_rx) < 50.0) and (abs(pose.root_rz) < 50.0)
    for leg_local, leg_pitch in ((l_leg_local, pose.llx), (r_leg_local, pose.rlx)):
        leg_m = torso_pivot @ leg_local
        eng.queue(
            "r6_limb",
            leg_m @ mat_trs((0.0, -1.0, 0.0)),
            color=(1.0, 1.0, 1.0, 1.0),
            tex=leg_tex,
            spec_str=leg_spec,
            spec_pow=leg_pow,
            mat_mode=leg_mat,
            rim_str=body_rim,
        )
        if allow_cs:
            # Grounded foot-sole (or kneeling shin when leg_pitch > 45 deg) soft radial floor contact shadow!
            local_pt = np.array([0.0, -0.75 if leg_pitch > 45.0 else -1.99, 0.0, 1.0], dtype=np.float32)
            w_pt = leg_m @ local_pt
            h_foot = max(0.0, float(w_pt[1]) - floor_y)
            foot_fade = max(0.0, 1.0 - h_foot / 1.35)
            sh_a = 0.56 * air_fade * (0.30 + 0.70 * foot_fade)
            if sh_a > 0.025:
                rx = (1.28 + h_foot * 0.22) * scale
                rz = (1.42 + h_foot * 0.22) * scale
                eng.queue(
                    "disk",
                    mat_trs((float(w_pt[0]), floor_y + 0.014, float(w_pt[2])), (0.0, yaw, 0.0), (rx, 1.0, rz)),
                    color=(1.0, 1.0, 1.0, sh_a),
                    tex=cs_tex,
                    unlit=True,
                    cast_shadow=False,
                    alpha=True,
                )

    # 3. LEFT & RIGHT SHOULDER MOTOR6D + V6 SCULPTED HERO PROPS
    hand_worlds: Dict[str, Tuple[float, float, float]] = {}
    prop_world: Optional[Tuple[float, float, float]] = None
    arm_specs = (
        (-1, "left", pose.lax, pose.lay, pose.laz, pose.la_oy, pose.la_oz),
        (1, "right", pose.rax, pose.ray, pose.raz, pose.ra_oy, pose.ra_oz),
    )
    for side, hname, ax, ay, az, a_oy, a_oz in arm_specs:
        arm_m = torso_pivot @ mat_trs((side * 1.48, 1.50 + a_oy, a_oz), (ax, ay, az))
        eng.queue(
            "r6_limb",
            arm_m @ mat_trs((0.0, -0.50, 0.0)),
            color=(1.0, 1.0, 1.0, 1.0),
            tex=arm_tex,
            spec_str=body_spec,
            spec_pow=body_pow,
            mat_mode=body_mat,
            rim_str=body_rim,
        )
        hand_m = arm_m @ mat_trs((0.0, -1.40, 0.24), (pose.gx, pose.gy, pose.gz))
        hand_worlds[hname] = (float(hand_m[0, 3]), float(hand_m[1, 3]), float(hand_m[2, 3]))

        if prop and hname == prop_hand:
            prop_world = draw_v6_prop(eng, prop, hand_m, arm_m, pose, scale, t)

    # 4. NECK MOTOR6D + R6 HEAD + V5 GPU MULTI-LAYER PARAMETRIC FACE RIG
    if face_state is not None:
        st_tint = face_state.skin_tint
        head_c_mod = (
            min(1.0, head_c[0] * st_tint[0]),
            min(1.0, head_c[1] * st_tint[1]),
            min(1.0, head_c[2] * st_tint[2]),
            1.0,
        )
        eff_pop = face_state.face_pop if face_state.face_pop > 0.0 else face_pop
    else:
        head_c_mod = head_c
        eff_pop = face_pop
        face_state = FaceRigState(expr=face or _DEFAULT_FACES.get(char_id, "kiro_smug"))

    eng.queue(
        "cyl",
        torso_pivot @ mat_trs((0.0, 2.02, 0.0), (0.0, 0.0, 0.0), (0.48, 0.24, 0.48)),
        color=head_c_mod,
        spec_str=0.28,
        mat_mode=MaterialMode.SMOOTH_PLASTIC,
    )
    head_m = torso_pivot @ mat_trs((0.0, 2.59 + pose.h_oy, pose.h_oz), (pose.hp, pose.hy, pose.hr))
    eng.queue(
        "r6_head",
        head_m,
        color=head_c_mod,
        spec_str=0.34,
        spec_pow=46.0,
        mat_mode=MaterialMode.SMOOTH_PLASTIC,
    )
    # Exact V5 low-set chibi face wrap placement (100% clear of raised Fedora & sculpted bangs!)
    eng.face_rig_queue.append(
        (head_m @ mat_trs((0.0, -0.045, 0.0), (0.0, 0.0, 0.0), (1.02, 0.95, 1.0)), face_state)
    )

    # 5. V6 SCULPTED 3D HAIR & HEADGEAR (Kiro raised Fedora `y=0.365, pitch=-9.5` + Dante/Nube/Beto/Rocco OBJs!)
    draw_v6_headgear(
        eng,
        char_id,
        head_m,
        t,
        vel_y=vel_y,
        face_pop=eff_pop,
        pose_h_oy=pose.h_oy,
    )

    return {
        "root": (float(root[0, 3]), float(root[1, 3]), float(root[2, 3])),
        "head": (float(head_m[0, 3]), float(head_m[1, 3]), float(head_m[2, 3])),
        "r_hand": hand_worlds["right"],
        "l_hand": hand_worlds["left"],
        "prop": prop_world or hand_worlds[prop_hand],
    }


# ===========================================================================
# 3. V8 FRAME DIRECTOR (39 SHOTS + 5 MACROS + ROBLOX UI + BAAM 1-WORD SUBS)
# ===========================================================================
def build_demo_v6_frame(
    eng: DemoV6Engine,
    t: float,
    tl: DemoV2Timeline,
    shots: List[ShotSpec],
    bwords: List[Dict],
):
    _, blk = tl.active_block(t)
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

    # 1. EVALUATE V6/V7 POST-FX (SOBEL IMPACT FRAMES, HIT-STOP, CA, SPEEDLINES, DESAT) & SPRING SHAKE
    pfx = eval_post_fx_v6(bid, dt, dur, t)
    sh_dx, sh_dy, sh_roll = eval_spring_shake_v6(bid, dt, dur, t)

    if pfx.hit_stop_t is not None:
        t_sim = float(pfx.hit_stop_t)
        dt_sim = max(0.0, t_sim - blk["start"])
        p_sim = max(0.0, min(1.0, dt_sim / dur))
    else:
        t_sim, dt_sim, p_sim = t, dt, p

    # 2. QUERY 39-SHOT CINEMATOGRAPHY TABLE (CONTIGUOUS 0.00..80.6226s + 5 MACRO INSERTS!)
    shot, cam_pos, cam_tgt, fov, focus_dist, dof_str, cam_roll = query_shot_v6(shots, t)

    # Clear foreground arms on S32_B010_2 & shift slightly left so BOTH Rocco AND the full red "Parche 2.0: 5 g máx." banner read 100% cleanly!
    if shot.shot_id == "S32_B010_2":
        u_sh = max(0.0, min(1.0, (t - shot.t_start) / max(1e-4, shot.t_end - shot.t_start)))
        e_sh = ease_quint_out(u_sh)
        cam_pos = (
            lerp(-0.95, -1.15, e_sh) + math.sin(t * 1.27 + 0.40) * 0.012,
            lerp(5.55, 5.78, e_sh) + math.cos(t * 1.63 + 1.10) * 0.010,
            lerp(-0.10, -0.60, e_sh),
        )
        cam_tgt = (0.05, 5.82, -6.80)
        fov = 50.0
        focus_dist = 7.4
        dof_str = 0.25

    # Apply additive critically damped spring camera shake on scene impact beats
    if shot.kind == "scene" and (abs(sh_dx) > 1e-5 or abs(sh_dy) > 1e-5 or abs(sh_roll) > 1e-5):
        cam_pos = (cam_pos[0] + sh_dx, cam_pos[1] + sh_dy, cam_pos[2])
        cam_tgt = (cam_tgt[0] + sh_dx * 0.40, cam_tgt[1] + sh_dy * 0.40, cam_tgt[2])
        cam_roll += sh_roll

    overlays = []
    focus_range = 8.5
    is_impact = (int(pfx.impact_mode) != 0)
    is_macro = (shot.kind != "scene")

    # Resolve V7 GPU Atmospheric Skybox mode (`SKY_FS_V7`: 0=coliseo sunset, 1=harbor azure, 2=guild skylight)
    if is_macro:
        if shot.kind == "insert_gomita_table":
            sky_mode = 1
        elif shot.kind == "insert_rank_wheel":
            sky_mode = 2
        else:
            sky_mode = 0
    else:
        sky_mode = 1 if scene == "harbor_cafe" else (2 if scene == "guild_hall" else 0)

    # -----------------------------------------------------------------------
    # BRANCH A: DEDICATED MACRO VISUAL STORYTELLING INSERT STAGE (5 KINDS)
    # -----------------------------------------------------------------------
    if is_macro:
        env = build_macro_insert_stage_v6(eng, shot.kind, t_sim, particles=eng.particles)
        focus_range = 4.2
        if shot.callout_tag and not is_impact:
            dt_shot = max(0.0, t - shot.t_start)
            pop_p = ease_back_out(min(1.0, dt_shot / 0.20), s=1.45)
            a_p = min(1.0, dt_shot / 0.10)
            sc_p = lerp(0.84, 1.0, pop_p)
            # Authentic Roblox `[E]`/`[Q]` ProximityPrompt docked cleanly top-left `(32, 22)`!
            eng.overlay_px(
                overlays,
                eng.get_proximity_prompt(shot.kind, shot.callout_tag),
                32.0,
                22.0,
                alpha=a_p,
                scale=sc_p,
                anchor="topleft",
            )

    # -----------------------------------------------------------------------
    # BRANCH B: FULL 3-LAYER V6/V7 SHOWCASE STAGE + ASYMMETRIC CAST + V5 VFX
    # -----------------------------------------------------------------------
    else:
        # Stage slots (exact alignment with cinematography_subs_v6 & sets_showcase_v6!)
        if scene == "coliseo":
            slots = {
                "kiro":  ((-2.3, 0.14, 0.9), 34.0),
                "dante": ((2.6, 0.14, 0.3), -38.0),
                "beto":  ((-5.8, 0.14, 0.9), 36.0),
                "nube":  ((-5.2, 0.14, -1.8), 30.0),
            }
            if bid == "B008":
                u_fly = max(0.0, (p_sim - 0.14) / 0.86)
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
                # V7 widened trio spacing so Nube & Beto sleeves NEVER touch Kiro!
                slots["kiro"] = ((0.0, 0.04, 1.2), 4.0)
                slots["nube"] = ((-4.55, 0.04, 0.4), 18.0)
                slots["beto"] = ((4.55, 0.04, 0.4), -18.0)
        else:  # harbor_cafe
            slots = {
                "kiro": ((-2.45, 0.04, 1.4), 24.0),
                "beto": ((2.45, 0.04, 1.4), -24.0),
                "nube": ((-5.15, 0.04, 0.4), 30.0),
            }

        def _draw_crowd(tm, hype=1.0):
            for i, c in enumerate(eng.crowd):
                draw_crowd_member_v7(eng, i, c, tm, hype=hype)

        if scene == "coliseo":
            env = build_coliseo_v6(
                eng,
                t_sim,
                draw_crowd_fn=_draw_crowd,
                particles=eng.particles,
                emit_flames=("brazier_flames" in vfx_set),
            )
        elif scene == "guild_hall":
            env = build_guild_hall_v6(
                eng,
                t_sim,
                after_win=(bid in ("B010", "B011", "B012")),
                particles=eng.particles,
            )
        else:
            env = build_harbor_cafe_v6(eng, t_sim, particles=eng.particles)

        # Strict VO lip-sync discipline: mouth STILL during direct_dialogue=False; 30fps ONLY when direct_dialogue=True!
        sp_vis, sp_en, sp_acc, sp_vtag = None, 0.0, 0.0, ""
        if direct:
            sp_vis, sp_en, sp_acc, sp_vtag, _ = tl.query_lipsync_v4(t_sim, speaker)

        kp = slots["kiro"][0]
        dp = slots.get("dante", ((2.6, 0.14, 0.3), 0))[0]
        bp = slots.get("beto", ((2.45, 0.04, 1.4), 0))[0]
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
            k_look_tgt = cam_pos if p_sim >= 0.48 else dante_look

        # Kiro prop continuity: holds 150g Gomita before swap -> 180g Crimson Crystal right after swap zap!
        if bid == "B006":
            k_prop, k_prop_hand = "gomita_150g", "left"
        elif bid == "B007":
            k_prop = "crimson_crystal_180g" if (dt_sim >= dur * 0.42) else "gomita_150g"
            k_prop_hand = "left"
        else:
            k_prop, k_prop_hand = None, "right"

        k_pos, k_yaw = slots["kiro"]
        k_is_sp = direct and speaker == "kiro"
        k_pose, k_vy, k_vfwd = eval_demo_v6_pose(
            bid,
            "kiro",
            dt_sim,
            dur,
            t_sim,
            direct=direct,
            is_speaker=k_is_sp,
            speak_en=sp_en if k_is_sp else 0.0,
            speak_acc=sp_acc if k_is_sp else 0.0,
        )
        k_face_state = eval_demo_v4_face_state(
            bid,
            "kiro",
            dt_sim,
            dur,
            t_sim,
            k_pos,
            k_yaw,
            k_look_tgt,
            direct=direct,
            is_speaker=k_is_sp,
            viseme=sp_vis if k_is_sp else None,
            rms=sp_en if k_is_sp else 0.0,
            speak_acc=sp_acc if k_is_sp else 0.0,
            vocal_tag=sp_vtag if k_is_sp else "",
        )
        # V7 Emotional Angry Lip-Sync Fix: during B011 angry rant (p_sim >= 0.50), keep gritted angry mouth
        # (or wavy mouth on rounded vowels) and animate via vertical stretch so Kiro NEVER flashes a `:D` smile!
        if bid == "B011" and p_sim >= 0.50:
            if k_is_sp and sp_vis == "round" and sp_en > 0.16:
                k_face_state.mouth_key = "kiro__wavy"
            else:
                k_face_state.mouth_key = "kiro_angry_pout"
            k_face_state.mouth_sy = 0.86 + (sp_en if k_is_sp else 0.0) * 0.46
            k_face_state.mouth_sx = 1.0 + (sp_acc if k_is_sp else 0.0) * 0.08
        kiro_rig = draw_r6_character_v6(
            eng,
            "kiro",
            k_pos,
            yaw=k_yaw,
            pose=k_pose,
            t=t_sim,
            face=k_face_state.expr,
            prop=k_prop,
            prop_hand=k_prop_hand,
            vel_y=k_vy,
            vel_fwd=k_vfwd,
            face_state=k_face_state,
        )

        cast_rigs: Dict[str, Dict[str, Tuple[float, float, float]]] = {}
        for cname in cast_spec.keys():
            if cname not in slots:
                continue
            c_pos, c_yaw = slots[cname]
            c_prop = None
            if cname == "dante":
                c_prop = (
                    "solar_hilt_only"
                    if (bid in ("B008", "B009") or (bid == "B007" and dt_sim >= dur * 0.42))
                    else "solar_sword"
                )
            elif cname == "beto" and bid in ("B004", "B005"):
                c_prop = "gomita_150g"
            elif cname == "rocco":
                c_prop = "mic_staff"

            is_sp = direct and speaker == cname
            c_pose, c_vy, c_vfwd = eval_demo_v6_pose(
                bid,
                cname,
                dt_sim,
                dur,
                t_sim,
                direct=direct,
                is_speaker=is_sp,
                speak_en=sp_en if is_sp else 0.0,
                speak_acc=sp_acc if is_sp else 0.0,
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
                bid,
                cname,
                dt_sim,
                dur,
                t_sim,
                c_pos,
                c_yaw,
                c_look,
                direct=direct,
                is_speaker=is_sp,
                viseme=sp_vis if is_sp else None,
                rms=sp_en if is_sp else 0.0,
                speak_acc=sp_acc if is_sp else 0.0,
                vocal_tag=sp_vtag if is_sp else "",
            )
            cast_rigs[cname] = draw_r6_character_v6(
                eng,
                cname,
                c_pos,
                yaw=c_yaw,
                pose=c_pose,
                t=t_sim,
                face=c_face_state.expr,
                prop=c_prop,
                prop_hand="right",
                vel_y=c_vy,
                vel_fwd=c_vfwd,
                face_state=c_face_state,
            )

        all_rigs = {"kiro": kiro_rig, **cast_rigs}
        k_face = k_face_state.expr

        # 3D Moon Animator translucent smear arcs anchored to live R6 Motor6D sockets
        emit_v6_smear_arcs(eng, bid, dt_sim, dur, all_rigs, t_sim)

        # V5 Procedural FBM GPU Shader Particles tracked directly to live R6 sockets
        dante_root = cast_rigs["dante"]["root"] if "dante" in cast_rigs else dp
        if "solar_embers" in vfx_set:
            eng.particles.emit_solar_embers(dante_root, t_sim, count=58, radius=2.0, height=5.8)
        if "solar_slash" in vfx_set:
            eng.particles.emit_solar_slash_ribbon(
                dante_root,
                t_sim,
                cam_pos,
                radius=3.3,
                dt=dt_sim,
                dur=dur,
                mode=("cleave" if bid == "B002" else "charge"),
            )
        if "cry_tears" in vfx_set and k_face == "kiro_cry_waterfall":
            kh = kiro_rig["head"]
            eng.particles.emit_crying_tears((kh[0], kh[1] - 0.05, kh[2]), k_yaw, t_sim, floor_y=0.05)
        if "gomita_glint" in vfx_set:
            g_pos = (
                cast_rigs["beto"]["prop"]
                if "beto" in cast_rigs
                else (bp[0] - 0.6, bp[1] + 2.7, bp[2] + 0.8)
            )
            eng.particles.emit_gomita_glint(g_pos, t_sim)
        if "swap_lightning" in vfx_set:
            p_from = kiro_rig["r_hand"]
            p_to = (
                cast_rigs["dante"]["r_hand"]
                if "dante" in cast_rigs
                else (dp[0] - 0.7, dp[1] + 3.0, dp[2] + 0.5)
            )
            t_snap = dur * 0.40
            if dt_sim >= t_snap:
                eng.particles.emit_swap_lightning(p_from, p_to, dt_sim - t_snap, t_sim, cam_pos)
            else:
                eng.particles.emit_gomita_glint(kiro_rig["l_hand"], t_sim)
        if "jelly_shockwave" in vfx_set:
            # Giant sculpted translucent GLASS_JELLY trampoline Gomita + NEON core + GPU shockwave!
            t_hit = dur * 0.14
            dt_hit = max(0.0, dt_sim - t_hit)
            grow = ease_quint_out(min(1.0, dt_sim / max(0.12, t_hit)))
            sq = 1.0 + math.sin(dt_hit * 24.0) * 0.24 * math.exp(-dt_hit * 1.4)
            rad_j = lerp(0.55, 1.98, grow)
            jm = mat_trs(
                (2.5, 0.56, 0.35),
                (0.0, t_sim * 18.0, 0.0),
                (rad_j * sq, (rad_j * 0.60) / sq, rad_j * sq),
            )
            eng.queue(
                "v6_gomita_core",
                jm,
                color=(0.78, 1.0, 0.52, 1.0),
                emissive=1.55,
                spec_str=0.92,
                cast_shadow=False,
                mat_mode=MaterialMode.NEON,
            )
            eng.queue(
                "v6_gomita_outer",
                jm,
                color=(0.28, 0.96, 0.46, 0.70),
                emissive=0.58,
                spec_str=0.96,
                spec_pow=76.0,
                alpha=True,
                cast_shadow=False,
                mat_mode=MaterialMode.GLASS_JELLY,
            )
            if dt_sim >= t_hit * 0.85:
                eng.particles.emit_jelly_shockwave((2.5, 0.16, 0.35), dt_hit, t_sim)
        if "confetti_burst" in vfx_set:
            eng.particles.emit_confetti_ribbons((0.0, 0.4, 0.0), t_sim, count=82)
        if "gloom_motes" in vfx_set and k_face == "kiro_soul_pale":
            eng.particles.emit_gloom_motes(kiro_rig["root"], t_sim)
        if "outro_sparkles" in vfx_set:
            eng.particles.emit_outro_sparkles((0.0, 0.2, 0.6), t_sim)

        # Authentic V8 Roblox Game UI (`v6/roblox_ui_v8.py` — ZERO corporate SaaS cards; hidden during B&W Impact Frames!)
        if not is_impact:
            ent = ease_out_cubic(min(1.0, dt / 0.24))
            pop_ent = ease_back_out(min(1.0, dt / 0.22), s=1.42)
            slide_y = (1.0 - ent) * 10.0
            for utag in ui_list:
                if utag.startswith("loc:"):
                    # Roblox Zone Discovery Banner top-left `(28, 18)` with snappy pop-in & smooth fade-out after 3.2s
                    fade_out = min(1.0, max(0.0, (3.6 - dt) / 0.35)) if dt > 3.25 else 1.0
                    a = min(1.0, dt / 0.11) * fade_out
                    if a > 0.02:
                        eng.overlay_px(
                            overlays,
                            eng.get_ui_card(utag),
                            28.0,
                            18.0 + slide_y * 0.5,
                            alpha=a,
                            scale=lerp(0.88, 1.0, pop_ent),
                            anchor="topleft",
                        )
                elif utag.startswith("matchup:"):
                    # Authentic Roblox PvP Arena Topbar top-center `(960, 16)`
                    eng.overlay_px(
                        overlays,
                        eng.get_ui_card(utag),
                        960.0,
                        16.0 + slide_y * 0.5,
                        alpha=ent,
                        anchor="topcenter",
                    )
                elif utag in ("card:ability", "card:item"):
                    # Roblox Equipped Backpack Hotbar Tool Slot + Tooltip top-right `(1920-28, 18)` + smooth 3.4s auto-fade!
                    fade_out = min(1.0, max(0.0, (3.6 - dt) / 0.35)) if dt > 3.25 else 1.0
                    a = min(1.0, dt / 0.10) * fade_out
                    if a > 0.02:
                        eng.overlay_px(
                            overlays,
                            eng.get_ui_card(utag),
                            1920.0 - 28.0,
                            18.0,
                            alpha=a,
                            scale=lerp(0.85, 1.0, pop_ent),
                            anchor="topright",
                        )
                elif utag == "toast:patch":
                    # Authentic Roblox Admin Patch 2.0 Nerf Modal (`500g ▶ 5g MÁX.`) + animated 24-step cooldown bar!
                    b10_s, b10_e = BLOCK_TIMINGS["B010"]
                    _, b11_e = BLOCK_TIMINGS["B011"]
                    t_toast_start = b10_s + (b10_e - b10_s) * 0.38
                    t_in = t - t_toast_start
                    if t_in >= 0.0:
                        u_cd = max(0.0, min(1.0, t_in / max(0.25, b11_e - t_toast_start)))
                        cd_prog = 1.0 - 0.90 * u_cd
                        pop_m = ease_back_out(min(1.0, t_in / 0.22), s=1.45)
                        a_m = min(1.0, t_in / 0.10)
                        eng.overlay_px(
                            overlays,
                            eng.get_patch_modal(cd_prog),
                            1920.0 - 28.0,
                            18.0,
                            alpha=a_m,
                            scale=lerp(0.84, 1.0, pop_m),
                            anchor="topright",
                        )
                elif utag.startswith("cta:"):
                    # Iconic 3D Roblox Green `SUSCRÍBETE` button top-right `(1920-32, 22)` at `dt>=3.0s` + tactile click bounce @ `dt≈3.8s`!
                    t_cta = dt - 3.0
                    if t_cta >= 0.0:
                        pop_c = ease_back_out(min(1.0, t_cta / 0.24), s=1.45)
                        a_c = min(1.0, t_cta / 0.12)
                        sc_c = lerp(0.84, 1.0, pop_c)
                        if 3.70 <= dt <= 3.92:
                            sc_c *= 1.0 - 0.10 * math.sin(((dt - 3.70) / 0.22) * math.pi)
                        elif 3.92 < dt <= 4.08:
                            sc_c *= 1.0 + 0.05 * math.sin(((dt - 3.92) / 0.16) * math.pi)
                        eng.overlay_px(
                            overlays,
                            eng.get_ui_card(utag),
                            1920.0 - 32.0,
                            22.0,
                            alpha=a_c,
                            scale=sc_c,
                            anchor="topright",
                        )

    # 3. EXACT BAAM (`@Baamcito`) 1-WORD STICKER SUBTITLES (VRAM-CACHED BY `(word, is_red)`, HIDDEN ON IMPACT FRAMES!)
    if not is_impact:
        bw, dt_w = query_baam_word_v8(bwords, t)
        if bw is not None:
            u_pop = min(1.0, max(0.0, dt_w) / 0.065)
            # Snappy 65ms pop: 0.82 -> ~1.05 -> 1.00
            sc_sub = lerp(0.82, 1.0, ease_back_out(u_pop, s=2.65))
            eng.overlay_px(
                overlays,
                eng.get_baam_sub(bw["word"], bw["is_red"]),
                960.0,
                906.0,
                alpha=1.0,
                scale=sc_sub,
                anchor="center",
            )

    # 4. EXECUTE FULL V7/V8 GPU PIPELINE (SKY_FS_V7 + 4096 POISSON SHADOWS + SSAO + SOBEL IMPACT)
    eng.render_frame_v6(
        cam_pos=cam_pos,
        cam_target=cam_tgt,
        fov=fov,
        focus_dist=focus_dist,
        focus_range=focus_range,
        dof_str=dof_str,
        env=env,
        pfx=pfx,
        overlays=overlays,
        cam_roll=cam_roll,
        t=t,
        t_sim=t_sim,
        sky_mode=sky_mode,
        is_macro=is_macro,
    )


# ===========================================================================
# 4. HERO YOUTUBE THUMBNAIL 3D COMPOSITION (`thumbnail_v6.png`)
# ===========================================================================
def render_v6_thumbnail(eng: DemoV6Engine, out_path: str) -> Image.Image:
    """
    Render a dedicated 1920x1080 hero standoff in the sunset Coliseo Celestial:
      - Left: Kiro smirking confidently in his rim-lit black FABRIC suit + raised Fedora,
        holding up the glowing 150g translucent emerald Gomita (`GLASS_JELLY` + `NEON` core).
      - Right: Dante towering in brushed golden METAL armor + sculpted spiky hair & crown,
        brandishing his Solar Sword with gleaming 180g Crimson Crystal in the winged guard.
      - Both faces sit cleanly in the central safe band (y = 290..620) — 100% uncovered by
        `compose_youtube_thumbnail_v6` top `RANGO F VS RANGO S` lockup and bottom-left `150 g` badge!
    """
    t_hero = 2.45

    def _draw_crowd(tm, hype=1.25):
        for i, c in enumerate(eng.crowd):
            draw_crowd_member_v7(eng, i, c, tm, hype=hype)

    env = build_coliseo_v6(eng, t_hero, draw_crowd_fn=_draw_crowd, particles=eng.particles, emit_flames=True)
    # Enhance golden rim & crisp emerald/solar hero key lights for high-CTR thumbnail pop
    env["pt_lights"] = [
        ((-1.05, 3.25, 2.35), (0.16, 0.72, 0.34), 7.5),   # Controlled emerald rim from Kiro's 150g Gomita
        ((2.45, 4.55, 2.35), (1.02, 0.74, 0.30), 11.5),   # Warm solar glow from Dante's blade
        ((0.0, 6.40, -3.50), (1.05, 0.72, 0.36), 16.0),   # Sunset rim wash
    ]

    # Balanced hero framing: both Fedora & Crown stay cleanly BELOW "RANGO F VS RANGO S" top lockup!
    cam_pos = (0.0, 4.02, 8.55)
    cam_tgt = (0.0, 4.12, 0.65)

    # Kiro hero contrapposto pose: confident smirk, outward-cleared right arm showcasing 150g emerald Gomita (zero scarf clip!)
    k_pos = (-1.82, 0.14, 1.05)
    k_yaw = 20.0
    k_pose = R6Pose(
        tp=3.0, ty=16.0, tr=-5.0,
        hp=-2.0, hy=-14.0, hr=5.0,
        lax=16.0, lay=8.0, laz=-14.0,
        rax=-54.0, ray=4.0, raz=16.0, ra_oy=0.04, ra_oz=0.14,
        llx=-8.0, lly=-10.0, llz=-4.0,
        rlx=12.0, rly=12.0, rlz=6.0,
        gx=10.0, gy=0.0, gz=0.0,
        prop_oy=0.44,
    )
    k_face = FaceRigState(
        expr="kiro_cat_smug",
        gaze_x=0.008,
        gaze_y=0.004,
        brow_l=(0.0, 0.012, 1.0, -5.0),
        brow_r=(0.0, 0.022, 1.0, 6.0),
    )
    kiro_rig = draw_r6_character_v6(
        eng,
        "kiro",
        k_pos,
        yaw=k_yaw,
        pose=k_pose,
        t=t_hero,
        face=k_face.expr,
        prop="gomita_150g",
        prop_hand="right",
        face_state=k_face,
    )

    # Dante rival pose: imposing hover, Solar Sword held upright-outward so face, winged guard, 180g crystal & blade all shine!
    d_pos = (1.72, 0.14, 0.85)
    d_yaw = -20.0
    d_pose = R6Pose(
        air_y=0.16,
        tp=-3.0, ty=-16.0, tr=4.0,
        hp=2.0, hy=14.0, hr=-5.0,
        lax=-28.0, lay=12.0, laz=-22.0,
        rax=-58.0, ray=10.0, raz=34.0, ra_oy=0.04,
        llx=-14.0, lly=-12.0, llz=-6.0,
        rlx=16.0, rly=12.0, rlz=8.0,
        gx=82.0, gy=-12.0, gz=-22.0,
    )
    d_face = FaceRigState(
        expr="dante_angry",
        gaze_x=-0.010,
        gaze_y=-0.004,
        brow_l=(0.0, -0.014, 1.0, 12.0),
        brow_r=(0.0, -0.014, 1.0, -12.0),
    )
    dante_rig = draw_r6_character_v6(
        eng,
        "dante",
        d_pos,
        yaw=d_yaw,
        pose=d_pose,
        t=t_hero,
        face=d_face.expr,
        prop="solar_sword",
        prop_hand="right",
        face_state=d_face,
    )

    # Subtle energetic FBM sparkles on Gomita + golden solar embers on Dante (zero face obstruction!)
    eng.particles.emit_gomita_glint(kiro_rig["prop"], t_hero)
    eng.particles.emit_solar_embers(dante_rig["root"], t_hero, count=48, radius=1.9, height=5.4)

    pfx_hero = PostFXParams(
        ssao_strength=0.62,
        ssao_radius=0.55,
        rim_strength=0.58,
        rim_col=(1.08, 0.88, 0.66),
    )

    eng.render_frame_v6(
        cam_pos=cam_pos,
        cam_target=cam_tgt,
        fov=41.5,
        focus_dist=7.4,
        focus_range=7.5,
        dof_str=0.72,
        env=env,
        pfx=pfx_hero,
        overlays=[],
        cam_roll=-0.8,
        t=t_hero,
        t_sim=t_hero,
        sky_mode=0,
        is_macro=False,
    )

    raw_rgb = eng.read_rgb_bytes()
    hero_img = Image.frombytes("RGB", (eng.W, eng.H), raw_rgb)
    return compose_youtube_thumbnail_v6(hero_img, out_path)


# ===========================================================================
# 5. V8 QA-FIRST EXPORTER (UI SHEET + 16 STILLS + SHOWCASE STRIP + THUMBNAIL -> qa_v8/)
# ===========================================================================
def _resolve_root_path(path_or_name: str) -> str:
    return path_or_name if os.path.isabs(path_or_name) else os.path.join(ROOT, path_or_name)


def prewarm_render_overlays(
    eng: DemoV6Engine,
    tl: DemoV2Timeline,
    shots: List[ShotSpec],
    bwords: List[Dict],
) -> float:
    """
    Parallel CPU rasterization + main-thread VRAM upload of all unique Baam 1-word subtitles,
    Roblox UI widgets, macro ProximityPrompts, and 25 Patch 2.0 modal steps so the GPU+PBO+FFmpeg
    render loop runs with zero mid-stream PIL/SciPy pipeline bubbles!
    """
    t0 = time.perf_counter()

    # 1. Collect all unique Baam subtitle keys not yet in VRAM cache
    uniq_baam = sorted(
        {(str(bw["word"]), bool(bw["is_red"])) for bw in bwords if (str(bw["word"]), bool(bw["is_red"])) not in eng.baam_sub_cache}
    )
    if uniq_baam:
        # Prime font cache synchronously on the first word before fanning out EDT + LANCZOS across threads
        first_w, first_r = uniq_baam[0]
        rgba0, pw0, ph0 = render_baam_subtitle_rgba(first_w, is_red=first_r)
        eng.baam_sub_cache[(first_w, first_r)] = (eng._upload_tex(rgba0, repeat=False, mipmap=False), pw0, ph0)

        rest = uniq_baam[1:]
        if rest:
            workers = min(8, os.cpu_count() or 4)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                rendered = list(pool.map(lambda item: render_baam_subtitle_rgba(item[0], is_red=item[1]), rest))
            for key, (rgba, pw, ph) in zip(rest, rendered):
                eng.baam_sub_cache[key] = (eng._upload_tex(rgba, repeat=False, mipmap=False), pw, ph)

    # 2. Warm Roblox UI cards, macro ProximityPrompts & Patch 2.0 25-step modal synchronously (fast & thread-safe)
    has_patch = False
    for blk in getattr(tl, "blocks", []):
        for utag in blk.get("ui", []):
            if utag == "toast:patch":
                has_patch = True
            elif utag.startswith(("loc:", "matchup:", "card:", "cta:")):
                eng.get_ui_card(utag)
    for sh in shots:
        if sh.kind != "scene" and sh.callout_tag:
            eng.get_proximity_prompt(sh.kind, sh.callout_tag)
    if has_patch:
        for step in range(25):
            eng.get_patch_modal(step / 24.0)

    return time.perf_counter() - t0


def render_qa_v6(shadow_size: int = 2048, qa_dir_name: str = "qa_v8"):
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    wav_p = os.path.join(ROOT, "audio", "voice_master.wav")
    tl = DemoV2Timeline(wav_p, align)
    shots = build_shot_table_v6(align)
    bwords = build_baam_words_v8(align)
    lmap = {lt["id"]: lt for lt in align["lines"]}

    qa_dir = _resolve_root_path(qa_dir_name)
    os.makedirs(qa_dir, exist_ok=True)

    # Export full 1920x1080 V8 Roblox UI Showcase Sheet
    ui_sheet_p = os.path.join(qa_dir, "qa_roblox_ui_sheet_v8.png")
    export_roblox_ui_qa_sheet(ui_sheet_p)
    print(f"  [QA-V8] Saved Roblox UI QA sheet: {ui_sheet_p}", flush=True)

    eng = DemoV6Engine(1920, 1080, shadow_size=shadow_size)
    try:
        def at(bid: str, frac: float) -> float:
            b = lmap[bid]
            return b["start"] + (b["end"] - b["start"]) * frac

        def at_dt(bid: str, dt_s: float) -> float:
            return lmap[bid]["start"] + dt_s

        # 16 Key 1920x1080 V8 QA Stills covering ALL 6 authentic Roblox UI widgets in-scene,
        # BOTH white & red Baam 1-word sticker subtitles, pure-cinema Sobel Impact Frame,
        # and ALL 7 V7 Zero-Slop fixes intact!
        picks = [
            ("qa_01.png", 1.990),               # B001 Coliseo Zone Banner + PvP Topbar + RED Baam "coliseo"
            ("qa_02.png", 6.444),               # B001 Kiro shock + PvP Topbar + WHITE Baam word
            ("qa_03.png", 8.150),               # Macro #1 insert_gomita_palm + [E] ProximityPrompt 150g + Baam sub
            ("qa_04.png", at_dt("B002", 0.71)), # B002 Dante Solar Cleave + PvP Topbar + WHITE Baam word
            ("qa_05.png", 20.279),              # B003 Guild Hall Zone Banner + [1] Roblox Hotbar Inspect (ability) + RED Baam "cinco"
            ("qa_06.png", 22.669),              # Macro #2 insert_rank_wheel + [E] ProximityPrompt <500g + RED Baam "bolsillo"
            ("qa_07.png", 34.850),              # B005 Harbor Cafe Beto demo + [2] Roblox Hotbar Inspect (item) + Baam word
            ("qa_08.png", 29.030),              # B004 Harbor Cafe Zone Banner + RED Baam "beto" (zero scarf clip / zero Z-fight)
            ("qa_09.png", 36.711),              # Macro #3 insert_gomita_table + [E] ProximityPrompt 150g + RED Baam "ciento"
            ("qa_10.png", 47.550),              # Macro #4 insert_crimson_crystal + [E] ProximityPrompt 180g + Baam word
            ("qa_11.png", 1483 / 30.0),         # B007 Sobel Manga-Ink Impact Frame 1 (ZERO HUD / ZERO subtitles!)
            ("qa_12.png", 77.712),              # B012 Outro 3D Green SUSCRÍBETE Button top-right + RED Baam "suscríbete"
            ("qa_13.png", 50.373),              # Macro #5 insert_swap_hands + [Q] ProximityPrompt 180g<->150g + RED Baam "bolsillo"
            ("qa_14.png", 51.895),              # B008 Gomita Catapult + Urgent Red PvP Topbar 0:02 + RED Baam "verde"
            ("qa_15.png", 66.062),              # B010 Guild Hall Admin Patch 2.0 Modal (500g -> 5g MÁX.) + RED Baam "parche"
            ("qa_16.png", 72.827),              # B011 Kiro Angry Pout + Admin Patch 2.0 Modal (countdown) + RED Baam "clip"
        ]

        print(f"Exporting {len(picks)} V8 1920x1080 QA stills (shadow={shadow_size}) into {qa_dir}...", flush=True)
        t0 = time.time()
        for fname, ts in picks:
            build_demo_v6_frame(eng, ts, tl, shots, bwords)
            out_p = os.path.join(qa_dir, fname)
            eng.save_png(out_p)
            sh_cur = query_shot_v6(shots, ts)[0]
            bw_cur, _ = query_baam_word_v8(bwords, ts)
            w_desc = f"{bw_cur['word']}({'RED' if bw_cur['is_red'] else 'WHT'})" if bw_cur else "NONE"
            print(f"  [QA-V8] {fname:14s} t={ts:6.3f}s  shot={sh_cur.shot_id} ({sh_cur.kind})  sub={w_desc}", flush=True)

        # Horizontal 6-frame V8 Roblox UI + Baam Subtitles Showcase Strip (2880x270)
        strip_ts = [
            1.990,        # Coliseo PvP Topbar + Zone Banner + RED "coliseo"
            20.279,       # Guild Hall [1] Hotbar Inspect + Zone Banner + RED "cinco"
            1483 / 30.0,  # Pure-Cinema Sobel Manga-Ink Impact Frame 1
            50.373,       # Macro Swap Hands [Q] ProximityPrompt + RED "bolsillo"
            72.827,       # B011 Admin Patch 2.0 Nerf Modal + Angry Pout + RED "clip"
            77.712,       # B012 3D Green SUSCRÍBETE Button + RED "suscríbete"
        ]
        tw, th = 480, 270
        strip = Image.new("RGB", (tw * len(strip_ts), th))
        for i, ts in enumerate(strip_ts):
            build_demo_v6_frame(eng, ts, tl, shots, bwords)
            im = Image.frombytes("RGB", (eng.W, eng.H), eng.read_rgb_bytes()).resize(
                (tw, th), Image.Resampling.LANCZOS
            )
            strip.paste(im, (i * tw, 0))
        strip_p = os.path.join(qa_dir, "strip_v8_roblox_baam.png")
        strip.save(strip_p)
        print(f"  [QA-V8] Saved 6-frame showcase strip: {strip_p}", flush=True)

        # Dedicated 1920x1080 V8 Baam/Roblox Sticker Hero YouTube Thumbnail
        thumb_p = os.path.join(qa_dir, "thumbnail_v8.png")
        render_v6_thumbnail(eng, thumb_p)
        print(f"  [QA-V8] Saved YouTube hero thumbnail: {thumb_p}", flush=True)
        print(
            f"V8 QA export complete in {time.time() - t0:.1f}s "
            f"(shadow={shadow_size}, static_sets={len(eng.static_set_cache)}, "
            f"baam sub cache={len(eng.baam_sub_cache)}, patch modal cache={len(eng.patch_modal_cache)})",
            flush=True,
        )
    finally:
        eng.release()


# ===========================================================================
# 6. FULL 1920x1080 30 FPS GPU RENDER (ASYNC DOUBLE-PBO + STATIC BATCHING) + REVIEW CLIPS
# ===========================================================================
def export_motion_review_clips(src_mp4: str, qa_dir: str):
    """Export two 960x540 V8 motion review clips (`0..42s` and `42..end`) for rapid visual inspection."""
    os.makedirs(qa_dir, exist_ok=True)
    clips = [
        ("rev_v8_part1.mp4", ["-ss", "0", "-t", "42"]),
        ("rev_v8_part2.mp4", ["-ss", "42"]),
    ]
    for name, span_args in clips:
        out_p = os.path.join(qa_dir, name)
        cmd = [
            FFMPEG_V6, "-y",
            *span_args,
            "-i", src_mp4,
            "-vf", "scale=960:540:flags=lanczos",
            "-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "22", "-qp_p", "24",
            "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-movflags", "+faststart",
            out_p,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg review clip {name} failed:\n{res.stderr[-1200:]}")
        print(f"  [REV-V8] Exported motion review clip: {out_p}", flush=True)


def render_full_v6(
    fps: int = 30,
    out_name: str = "demo_kiro_v8_roblox_ui_baam.mp4",
    shadow_size: int = 2048,
    skip_review_clips: bool = False,
    qa_dir_name: str = "qa_v8",
    audio_mix_name: str = "v6/mix_final_v6.wav",
):
    align = json.load(open(os.path.join(ROOT, "audio", "alignment.json"), encoding="utf-8"))
    dur = float(align.get("duration", TOTAL_DURATION))
    total_frames = int(math.ceil(dur * fps))
    wav_voice = os.path.join(ROOT, "audio", "voice_master.wav")
    audio_mix_v6 = _resolve_root_path(audio_mix_name)
    if not os.path.exists(audio_mix_v6):
        raise FileNotFoundError(f"Missing studio audio mix: {audio_mix_v6}")
    out_mp4 = _resolve_root_path(out_name)
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)

    eng = DemoV6Engine(1920, 1080, shadow_size=shadow_size)
    tl = DemoV2Timeline(wav_voice, align)
    shots = build_shot_table_v6(align)
    bwords = build_baam_words_v8(align)

    cmd = [
        FFMPEG_V6, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(fps),
        "-i", "-",
        "-i", audio_mix_v6,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "19",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest",
        out_mp4,
    ]
    print(
        f"Starting Motor Roblox Studio V8 Optimized GPU render "
        f"({total_frames} frames @ {fps} fps, {dur:.2f}s, shadow={shadow_size}, double-PBO+static-batch) -> {out_mp4}",
        flush=True,
    )
    t0 = time.time()
    prewarm_s = prewarm_render_overlays(eng, tl, shots, bwords)
    t_loop0 = time.time()
    pipe = AsyncFFmpegPBOPipe(eng, cmd, pool_size=6)
    try:
        for f in range(total_frames):
            ts = f / float(fps)
            build_demo_v6_frame(eng, ts, tl, shots, bwords)
            pipe.submit_current_fbo(f)
            if (f + 1) % 300 == 0 or (f + 1) == total_frames:
                el = time.time() - t0
                el_loop = time.time() - t_loop0
                print(
                    f"  Frame {f + 1:4d}/{total_frames} "
                    f"({(f + 1) / max(0.01, el):5.1f} fps total | {(f + 1) / max(0.01, el_loop):5.1f} fps stream)",
                    flush=True,
                )
        pipe.finish(expected_total_frames=total_frames)
        static_stats = ", ".join(
            f"{k[0]}:{len(b.opaque_groups)}grp/{b.source_draw_count}src"
            for k, b in eng.static_set_cache.items()
        )
    except BaseException:
        pipe.abort()
        raise
    finally:
        eng.release()

    el = time.time() - t0
    el_loop = time.time() - t_loop0
    print(
        f"DONE in {el:.2f}s ({total_frames / max(0.01, el):.1f} fps total incl. {prewarm_s:.2f}s overlay prewarm | "
        f"{el_loop:.2f}s / {total_frames / max(0.01, el_loop):.1f} fps pure GPU+PBO+encode, "
        f"frames_written={pipe.frames_written}/{total_frames}, shadow={shadow_size}, "
        f"static=[{static_stats}], "
        f"baam sub cache={len(eng.baam_sub_cache)}, patch modal cache={len(eng.patch_modal_cache)})! Output: {out_mp4}",
        flush=True,
    )
    if not skip_review_clips:
        export_motion_review_clips(out_mp4, _resolve_root_path(qa_dir_name))


def _parse_cli_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Motor Roblox Studio V8 Optimized GPU Renderer (Double-PBO + Static Batching + h264_amf)."
    )
    parser.add_argument(
        "mode",
        nargs="?",
        default="qa",
        choices=("qa", "render"),
        help="Execution mode: 'qa' exports 16 1080p QA stills + strip + thumbnail; 'render' encodes full MP4.",
    )
    parser.add_argument(
        "--shadow-size",
        type=int,
        default=2048,
        choices=(1024, 2048, 4096),
        help="Shadow map depth texture resolution (default: 2048; use 4096 for Ultra mode).",
    )
    parser.add_argument(
        "--skip-review-clips",
        action="store_true",
        help="Skip exporting 540p rev_v8_part*.mp4 motion review clips after full render (recommended for 15-30 min episodes).",
    )
    parser.add_argument(
        "--out",
        type=str,
        default="demo_kiro_v8_roblox_ui_baam.mp4",
        help="Output MP4 filename (relative to demo_1min_v2/) or absolute path for 'render' mode.",
    )
    parser.add_argument(
        "--qa-dir",
        type=str,
        default="qa_v8",
        help="Output directory (relative to demo_1min_v2/) or absolute path for QA stills / review clips.",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=30,
        help="Target video framerate (default: 30).",
    )
    parser.add_argument(
        "--audio-mix",
        type=str,
        default="v6/mix_final_v6.wav",
        help="Audio mix WAV path (relative to demo_1min_v2/ or absolute; e.g. v6/mix_final_v9_real_audio.wav).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli_args()
    if args.mode == "qa":
        render_qa_v6(shadow_size=args.shadow_size, qa_dir_name=args.qa_dir)
    elif args.mode == "render":
        render_full_v6(
            fps=args.fps,
            out_name=args.out,
            shadow_size=args.shadow_size,
            skip_review_clips=args.skip_review_clips,
            qa_dir_name=args.qa_dir,
            audio_mix_name=args.audio_mix,
        )
    else:
        raise ValueError(f"Unknown mode: {args.mode} (expected 'qa' or 'render')")
