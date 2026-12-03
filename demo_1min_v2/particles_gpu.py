"""
Next-Gen Procedural Noise-Shader GPU Particle & 3D Ribbon VFX Engine (ModernGL OpenGL 3.3 Core — V5).
Studio-grade Roblox Anime / Moon Animator VFX rendered 100% on GPU inside HDR Pass 2 before Bloom:
  - Procedural 2D Value-Noise & FBM (`fbm(vec2)`) inside GLSL fragment shaders (`u_time`).
  - Kind 0: Soft glowing micro-ember with hot thermal core.
  - Kind 1: Crisp 4-point anime diamond sparkle star.
  - Kind 2: Velocity-stretched glossy streak / spark / anime teardrop with specular core.
  - Kind 3: Analytical floor glow ring.
  - Kind 4: Tumbling 3D metallic foil confetti ribbons with real-time 3D normal sunlight glint!
  - Kind 5: Cel-dissolved scrolling-FBM anime fire tongues & rising dark-indigo soul/gloom wisps!
  - Kind 6: Razor-sharp double concentric anime shockwave rings with radial speed-tooth erosion!
  - Dual-mode 3D Ribbon Shader:
      * Razor high-voltage branching lightning bolts (crisp filament core + 6 forked sub-branches)
      * Asymmetric FBM-eroded crescent anime sword slash waves synced to real sword swings!
"""
import math
import numpy as np
import moderngl

# Per-vertex interleaved format (15 floats = 60 bytes):
#   in_center (3f): particle 3D world center
#   in_dir    (3f): velocity / orientation / seed vector
#   in_corner (2f): quad corner (-1..+1, -1..+1)
#   in_size   (2f): (half_width, half_height)
#   in_color  (4f): (r, g, b, alpha) — HDR > 1.0 feeds natural GPU bloom!
#   in_kind   (1f): 0..6 particle shader mode
PARTICLE_VS = """
#version 330 core
in vec3 in_center;
in vec3 in_dir;
in vec2 in_corner;
in vec2 in_size;
in vec4 in_color;
in float in_kind;

uniform mat4 u_vp;
uniform vec3 u_cam_right;
uniform vec3 u_cam_up;
uniform vec3 u_cam_pos;

out vec2 v_uv;
out vec4 v_col;
out float v_kind;
out float v_aux;

void main() {
    vec3 wpos;
    float aux = in_dir.z;

    if ((in_kind > 2.5 && in_kind < 3.5) || (in_kind > 5.5 && in_kind < 6.5)) {
        // Kind 3 & Kind 6: Flat XZ ground shockwave / splash ring
        wpos = in_center + vec3(in_corner.x * in_size.x, 0.0, in_corner.y * in_size.y);
    } else if (in_kind > 1.5 && in_kind < 2.5) {
        // Kind 2: Velocity-stretched glossy spark / streak / teardrop aligned to 3D velocity!
        vec3 vdir = length(in_dir) > 1e-4 ? normalize(in_dir) : u_cam_up;
        vec3 to_cam = normalize(u_cam_pos - in_center);
        vec3 side = cross(vdir, to_cam);
        float slen = length(side);
        side = slen > 1e-4 ? (side / slen) : u_cam_right;
        wpos = in_center + side * (in_corner.x * in_size.x) + vdir * (in_corner.y * in_size.y);
    } else if (in_kind > 3.5 && in_kind < 4.5) {
        // Kind 4: Tumbling 3D metallic foil confetti ribbon with real 3D normal specular glint!
        float ax = in_dir.x;
        float ay = in_dir.y;
        vec3 r_ax = normalize(vec3(cos(ay), sin(ax) * 0.65, sin(ay)));
        vec3 u_ax = normalize(vec3(-sin(ay) * sin(ax), cos(ax), cos(ay) * sin(ax)));
        vec3 nrm = normalize(cross(r_ax, u_ax));
        aux = pow(abs(dot(nrm, normalize(vec3(0.45, 0.74, 0.50)))), 7.0);
        wpos = in_center + r_ax * (in_corner.x * in_size.x) + u_ax * (in_corner.y * in_size.y);
    } else {
        // Kind 0 (ember), Kind 1 (4-pt star), Kind 5 (FBM flame/wisp): camera-facing billboard
        wpos = in_center + u_cam_right * (in_corner.x * in_size.x) + u_cam_up * (in_corner.y * in_size.y);
    }

    v_uv = in_corner;
    v_col = in_color;
    v_kind = in_kind;
    v_aux = aux;
    gl_Position = u_vp * vec4(wpos, 1.0);
}
"""

PARTICLE_FS = """
#version 330 core
in vec2 v_uv;
in vec4 v_col;
in float v_kind;
in float v_aux;

uniform float u_time;

out vec4 f_col;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float amp = 0.55;
    for (int i = 0; i < 3; ++i) {
        v += amp * vnoise(p);
        p = p * 2.07 + vec2(13.1, 7.7);
        amp *= 0.48;
    }
    return v;
}

void main() {
    float r = length(v_uv);
    float a = 0.0;
    vec3 rgb = v_col.rgb;

    if (v_kind < 0.5) {
        // Kind 0: Crisp hot glowing micro-ember
        if (r > 1.0) discard;
        float falloff = pow(max(0.0, 1.0 - r), 2.8);
        float core = exp(-r * r * 14.0);
        rgb = mix(rgb, rgb * 1.45 + vec3(0.42), core * 0.78);
        a = falloff * v_col.a;

    } else if (v_kind < 1.5) {
        // Kind 1: Razor-crisp 4-point anime diamond sparkle star!
        if (r > 1.0) discard;
        vec2 p = abs(v_uv);
        float ray_h = exp(-p.y * 16.5) * exp(-p.x * 2.4);
        float ray_v = exp(-p.x * 16.5) * exp(-p.y * 2.4);
        float core = exp(-r * r * 14.0) * 1.05;
        float shape = clamp((ray_h + ray_v) * 1.32 + core, 0.0, 1.0) * (1.0 - smoothstep(0.76, 1.0, r));
        rgb = mix(rgb, vec3(1.55, 1.60, 1.65), core * 0.85);
        a = shape * v_col.a;

    } else if (v_kind < 2.5) {
        // Kind 2: Glossy velocity-stretched spark / anime teardrop with crisp specular glint!
        float rx = v_uv.x;
        float ry = v_uv.y;
        // Slight teardrop taper (wider near leading end, sharper tail)
        float w_taper = mix(1.55, 0.92, clamp(ry * 0.5 + 0.5, 0.0, 1.0));
        float d2 = (rx * w_taper) * (rx * w_taper) + ry * ry;
        if (d2 > 1.0) discard;
        float core = exp(-d2 * 6.8);
        float edge = smoothstep(1.0, 0.35, sqrt(d2));
        float spec = exp(-((rx - 0.16) * (rx - 0.16) * 18.0 + (ry - 0.22) * (ry - 0.22) * 10.0));
        rgb = mix(rgb, rgb * 1.30 + vec3(0.45), clamp(core * 0.55 + spec * 0.65, 0.0, 1.0));
        a = edge * v_col.a;

    } else if (v_kind < 3.5) {
        // Kind 3: Analytical soft ground ring
        if (r > 1.0) discard;
        float ring = exp(-pow((r - 0.82) * 16.0, 2.0));
        a = ring * (1.0 - smoothstep(0.92, 1.0, r)) * v_col.a;

    } else if (v_kind < 4.5) {
        // Kind 4: Metallic foil 3D confetti ribbon with live sunlight glint!
        float ax = smoothstep(1.0, 0.86, abs(v_uv.x));
        float ay = smoothstep(1.0, 0.84, abs(v_uv.y));
        rgb += vec3(0.62, 0.58, 0.48) * v_aux;
        a = ax * ay * v_col.a;

    } else if (v_kind < 5.5) {
        // Kind 5: Cel-dissolved scrolling-FBM anime fire tongue / rising soul wisp!
        float tx = v_uv.x * (1.18 + max(0.0, v_uv.y) * 0.72);
        float ty = (v_uv.y + 0.12) * 0.96;
        float base_f = 1.0 - length(vec2(tx, ty));
        float n = fbm(vec2(v_uv.x * 2.8 + v_aux * 3.7, v_uv.y * 2.6 - u_time * 4.8 + v_aux * 1.9));
        float flame = base_f + (n - 0.45) * 0.58;
        float outer = smoothstep(0.16, 0.34, flame);
        float inner = smoothstep(0.46, 0.66, flame);
        // Cel-shaded 3-stop hot core (or bright core accent on dark soul wisp)
        vec3 core_col = (v_col.r > 0.6) ? vec3(2.1, 1.92, 1.15) : (v_col.rgb * 1.45 + vec3(0.18, 0.22, 0.42));
        rgb = mix(v_col.rgb, core_col, inner * 0.85);
        a = outer * v_col.a;

    } else {
        // Kind 6: Razor-sharp double anime impact shockwave ring with radial FBM speed-teeth!
        if (r > 1.0) discard;
        float ang = atan(v_uv.y, v_uv.x);
        float teeth = fbm(vec2(ang * 5.2 + v_aux * 2.1, r * 4.5 - u_time * 6.5));
        float r_outer = exp(-pow((r - 0.86) * 26.0, 2.0));
        float r_inner = exp(-pow((r - 0.64) * 19.0, 2.0)) * 0.58;
        float r_erode = smoothstep(0.42, 0.78, teeth) * exp(-pow((r - 0.76) * 9.5, 2.0)) * 0.72;
        float shape = clamp(r_outer + r_inner + r_erode, 0.0, 1.0) * (1.0 - smoothstep(0.92, 1.0, r));
        rgb = mix(rgb, rgb * 1.45 + vec3(0.48), r_outer * 0.75);
        a = shape * v_col.a;
    }

    if (a < 0.008) discard;
    f_col = vec4(rgb, a);
}
"""

# Dual-Mode 3D Ribbon Trail Shader:
#   - v_uv.y in [-1..+1]: Razor-sharp high-voltage branching lightning bolt
#   - v_uv.y in [3.0..5.0]: Asymmetric scrolling-FBM cel-eroded crescent anime sword slash!
RIBBON_VS = """
#version 330 core
in vec3 in_pos;
in vec2 in_uv;
in vec4 in_col;

uniform mat4 u_vp;

out vec2 v_uv;
out vec4 v_col;

void main() {
    v_uv = in_uv;
    v_col = in_col;
    gl_Position = u_vp * vec4(in_pos, 1.0);
}
"""

RIBBON_FS = """
#version 330 core
in vec2 v_uv;
in vec4 v_col;

uniform float u_time;

out vec4 f_col;

float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.5);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
        mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
        f.y
    );
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.55;
    for (int i = 0; i < 3; ++i) {
        v += a * vnoise(p);
        p = p * 2.1 + vec2(9.2, 4.3);
        a *= 0.48;
    }
    return v;
}

void main() {
    if (v_uv.y > 2.0) {
        // MODE B: ASYMMETRIC CEL-ERODED ANIME CRESCENT SWORD SLASH!
        // u_w in [0..1]: 0 = inner trailing fiery wake, 1 = razor white-gold outer cutting edge
        float u_w = clamp((v_uv.y - 3.0) * 0.5, 0.0, 1.0);
        float len_t = v_uv.x;
        float len_fade = smoothstep(0.0, 0.14, len_t) * (1.0 - smoothstep(0.84, 1.0, len_t));
        float n = fbm(vec2(len_t * 7.5 - u_time * 9.5, u_w * 3.8));
        // Sharp bright cutting rim at u_w ~ 0.85..0.97 + eroded fire streaks in wake
        float rim = smoothstep(0.68, 0.90, u_w) * (1.0 - smoothstep(0.94, 1.0, u_w));
        float wake = smoothstep(0.30, 0.62, u_w * 0.85 + n * 0.55 - 0.16) * (1.0 - smoothstep(0.92, 1.0, u_w));
        float shape = clamp(rim * 1.25 + wake * 0.82, 0.0, 1.0) * len_fade;
        vec3 outer_fire = vec3(1.85, 0.42, 0.10);
        vec3 mid_gold = v_col.rgb;
        vec3 hot_edge = vec3(2.35, 2.20, 1.45);
        vec3 rgb = mix(outer_fire, mid_gold, smoothstep(0.15, 0.68, u_w));
        rgb = mix(rgb, hot_edge, rim * 0.90);
        float a = shape * v_col.a;
        if (a < 0.01) discard;
        f_col = vec4(rgb, a);
    } else {
        // MODE A: RAZOR-SHARP HIGH-VOLTAGE BRANCHING LIGHTNING FILAMENT!
        float d = abs(v_uv.y);
        float core = exp(-d * d * 30.0);
        float corona = pow(max(0.0, 1.0 - d), 2.8) * 0.72;
        float len_fade = smoothstep(0.0, 0.05, v_uv.x) * (1.0 - smoothstep(0.92, 1.0, v_uv.x));
        vec3 rgb = mix(v_col.rgb, vec3(2.2, 2.45, 2.6), core * 0.92);
        float a = clamp(core + corona, 0.0, 1.0) * len_fade * v_col.a;
        if (a < 0.01) discard;
        f_col = vec4(rgb, a);
    }
}
"""


class GPUParticleSystem:
    """High-speed ModernGL V5 Procedural Noise-Shader Particle & 3D Ribbon VFX System."""

    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.prog_part = ctx.program(vertex_shader=PARTICLE_VS, fragment_shader=PARTICLE_FS)
        self.prog_rib = ctx.program(vertex_shader=RIBBON_VS, fragment_shader=RIBBON_FS)

        self.vbo_part = ctx.buffer(reserve=384 * 1024)
        self.vao_part = ctx.vertex_array(
            self.prog_part,
            [(self.vbo_part, "3f 3f 2f 2f 4f 1f", "in_center", "in_dir", "in_corner", "in_size", "in_color", "in_kind")],
        )
        self.vbo_rib = ctx.buffer(reserve=192 * 1024)
        self.vao_rib = ctx.vertex_array(
            self.prog_rib,
            [(self.vbo_rib, "3f 2f 4f", "in_pos", "in_uv", "in_col")],
        )

        self.add_verts = []
        self.alpha_verts = []
        self.rib_verts = []

    def clear(self):
        self.add_verts.clear()
        self.alpha_verts.clear()
        self.rib_verts.clear()

    def _push_quad(self, target_list, center, vdir, sw, sh, color, kind):
        cx, cy, cz = center
        vx, vy, vz = vdir
        r, g, b, a = color
        for u, v in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
            target_list.extend([cx, cy, cz, vx, vy, vz, u, v, sw, sh, r, g, b, a, kind])

    def add_particle(self, center, size, color, kind=0, vdir=(0, 1, 0), additive=True):
        sw, sh = (size, size) if isinstance(size, (int, float)) else size
        dst = self.add_verts if additive else self.alpha_verts
        self._push_quad(dst, center, vdir, float(sw), float(sh), color, float(kind))

    def add_ribbon(self, pts, width, color, cam_pos, taper_mode="both", slash_mode=False):
        """Extrude a 3D polyline into a camera-facing ribbon (lightning mode or FBM crescent slash mode!)."""
        n = len(pts)
        if n < 2:
            return
        cp = np.array(cam_pos, dtype=np.float32)
        p_arr = [np.array(p, dtype=np.float32) for p in pts]
        r, g, b, a = color
        lefts, rights, us = [], [], []
        for i in range(n):
            u = i / float(n - 1)
            tang = p_arr[min(n - 1, i + 1)] - p_arr[max(0, i - 1)]
            to_c = cp - p_arr[i]
            side = np.cross(tang, to_c)
            sl = float(np.linalg.norm(side))
            side = (side / sl) if sl > 1e-5 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
            if taper_mode == "tip":
                w_cur = width * (1.0 - 0.85 * u)
            elif taper_mode == "crescent":
                w_cur = width * (math.sin(u * math.pi) ** 0.75)
            else:
                w_cur = width * (0.45 + 0.55 * math.sin(u * math.pi))
            lefts.append(p_arr[i] - side * w_cur)
            rights.append(p_arr[i] + side * w_cur)
            us.append(u)

        v_lo, v_hi = (3.0, 5.0) if slash_mode else (-1.0, 1.0)
        for i in range(n - 1):
            l0, r0, u0 = lefts[i], rights[i], us[i]
            l1, r1, u1 = lefts[i + 1], rights[i + 1], us[i + 1]
            for pos, uv in (
                (l0, (u0, v_lo)), (r0, (u0, v_hi)), (r1, (u1, v_hi)),
                (l0, (u0, v_lo)), (r1, (u1, v_hi)), (l1, (u1, v_lo)),
            ):
                self.rib_verts.extend([float(pos[0]), float(pos[1]), float(pos[2]), uv[0], uv[1], r, g, b, a])

    # -----------------------------------------------------------------------
    # V5 HIGH-CRAFT PROCEDURAL ROBLOX ANIME VFX EMITTERS
    # -----------------------------------------------------------------------
    def emit_solar_embers(self, origin, t, count=58, radius=1.9, height=5.8, intensity=1.0):
        """Sharp rising golden ember sparks, cel-dissolved mini solar flame wisps & 4-pt diamond sparkles!"""
        ox, oy, oz = origin
        for i in range(count):
            seed = i * 1.6180339
            life = (t * (0.48 + (i % 5) * 0.11) + seed) % 1.0
            fade = math.sin(life * math.pi) ** 0.65
            ang = seed * 6.283 + life * 2.6 + math.sin(t * 1.6 + seed) * 0.35
            rad = (0.40 + ((i * 0.37) % 1.0) * radius) * (0.78 + 0.42 * life)
            px = ox + math.cos(ang) * rad
            pz = oz + math.sin(ang) * rad
            py = oy + 0.25 + life * height
            if i % 7 == 0:
                # Crisp 4-point diamond anime sparkle
                sz = (0.14 + (i % 3) * 0.05) * (1.1 - 0.5 * life)
                self.add_particle((px, py, pz), sz, (1.85, 1.38, 0.48, 0.92 * fade * intensity), kind=1, additive=True)
            elif i % 5 == 0:
                # Flickering cel-dissolved FBM mini solar flame wisp!
                sz = (0.24 + (i % 3) * 0.08) * (1.1 - 0.45 * life)
                self.add_particle((px, py, pz), (sz * 0.72, sz * 1.25),
                                  (1.75, 0.78 - 0.32 * life, 0.16, 0.76 * fade * intensity),
                                  kind=5, vdir=(0.0, 1.0, seed), additive=True)
            else:
                # Sharp velocity-stretched rising golden ember spark
                vx = -math.sin(ang) * 1.1
                vy = 2.6 + (i % 4) * 0.5
                vz = math.cos(ang) * 1.1
                self.add_particle((px, py, pz), (0.032, 0.16 * (1.1 - 0.5 * life)),
                                  (1.95, 1.05 - 0.45 * life, 0.22, 0.88 * fade * intensity),
                                  kind=2, vdir=(vx, vy, vz), additive=True)

    def emit_brazier_flame(self, origin, t):
        """Crisp cel-dissolved scrolling-FBM anime fire tongues + rising ember sparks (zero blurry blobs!)."""
        ox, oy, oz = origin
        for k in range(5):
            seed = k * 1.37 + ox * 0.19
            life = (t * (1.45 + (k % 3) * 0.30) + k * 0.21) % 1.0
            fade = math.sin(life * math.pi) ** 0.6
            swirl = math.sin(t * 6.5 + seed * 3.1) * 0.16 * life
            px = ox + swirl + math.cos(seed * 5.0) * 0.16 * (1.0 - life)
            pz = oz + math.cos(t * 5.8 + seed * 2.4) * 0.16 * life
            py = oy + 0.18 + life * 1.35
            sw = (0.48 - 0.24 * life)
            sh = (0.78 - 0.22 * life)
            self.add_particle((px, py, pz), (sw, sh),
                              (1.85, 0.88 - 0.48 * life, 0.14, 0.86 * fade),
                              kind=5, vdir=(0.0, 1.0, seed), additive=True)
        # 3 crisp rising fire sparks peeling off each brazier
        for s in range(3):
            sl = (t * 1.85 + s * 0.33 + ox * 0.11) % 1.0
            sx = ox + math.sin(t * 4.0 + s * 2.7 + ox) * 0.35
            sz = oz + math.cos(t * 3.5 + s * 1.9 + oz) * 0.35
            sy = oy + 0.5 + sl * 2.2
            self.add_particle((sx, sy, sz), (0.032, 0.14),
                              (2.0, 1.25, 0.32, (1.0 - sl) * 0.9),
                              kind=2, vdir=(0.0, 2.0, 0.0), additive=True)

    def emit_solar_slash_ribbon(self, origin, t, cam_pos, radius=3.3, dt=0.0, dur=1.0, mode="cleave"):
        """
        Asymmetric FBM-eroded crescent anime Solar Sword slash synced to Dante's actual sword swing!
        Eliminates endless circular hula-hoops: erupts on the real cleave/leap beats with fiery trailing sparks.
        """
        ox, oy, oz = origin
        active = False
        u_sw = 0.0
        tilt = 1.0
        alpha_m = 1.0

        if mode == "cleave":
            # Syncs to Dante's B002 diagonal cleave (0.42s..1.45s) + secondary dramatic flourish (4.8s..5.75s)
            if 0.38 <= dt <= 1.55:
                u_sw = (dt - 0.38) / 1.17
                alpha_m = math.sin(min(1.0, u_sw) * math.pi) ** 0.55
                tilt = 1.15
                active = True
            elif 4.85 <= dt <= 5.85:
                u_sw = (dt - 4.85) / 1.00
                alpha_m = (math.sin(min(1.0, u_sw) * math.pi) ** 0.6) * 0.80
                tilt = -0.85
                active = True
        else:
            # B006 aerial leap charge arc rising cleanly with Dante's jump (p in 0.45..1.0)
            t_leap = dur * 0.46
            if dt >= t_leap:
                u_sw = min(1.0, (dt - t_leap) / max(0.6, dur - t_leap))
                alpha_m = math.sin(u_sw * math.pi) ** 0.55 * 0.92
                tilt = 0.95
                active = True

        if not active or alpha_m < 0.03:
            return

        # Fast exponential sweep arc across ~150 degrees
        sw_e = 1.0 - (1.0 - u_sw) ** 3
        a_end = math.radians(-110.0 + sw_e * 215.0)
        a_start = a_end - math.radians(125.0 * (0.45 + 0.55 * math.sin(u_sw * math.pi)))
        pts = []
        for k in range(22):
            u = k / 21.0
            a = a_start + (a_end - a_start) * u
            pts.append((
                ox + math.cos(a) * radius,
                oy + 2.45 + (0.95 - u * 1.65) * tilt + math.sin(u * math.pi) * 0.55,
                oz + math.sin(a) * radius * 0.88,
            ))
        # Wide asymmetric cel-eroded crescent fire-blade wave!
        self.add_ribbon(pts, width=0.68, color=(1.85, 1.18, 0.26, 0.94 * alpha_m),
                        cam_pos=cam_pos, taper_mode="crescent", slash_mode=True)

        # Sharp fiery trailing velocity sparks peeling off the blade edge!
        for i in range(18):
            idx = min(len(pts) - 1, int(((i * 0.37 + u_sw * 0.6) % 1.0) * (len(pts) - 1)))
            sp_p = pts[idx]
            sl = (u_sw * 1.8 + i * 0.17) % 1.0
            ang = a_end + (i - 9) * 0.16
            vx = math.cos(ang) * (2.6 + (i % 4) * 0.7)
            vy = 0.6 + (i % 5) * 0.45
            vz = math.sin(ang) * (2.6 + (i % 4) * 0.7)
            px = sp_p[0] + vx * sl * 0.55
            py = sp_p[1] + vy * sl * 0.55 - 1.6 * sl * sl
            pz = sp_p[2] + vz * sl * 0.55
            self.add_particle((px, py, pz), (0.042, 0.24),
                              (2.1, 1.45, 0.35, (1.0 - sl) * 0.95 * alpha_m),
                              kind=2, vdir=(vx, vy - 3.2 * sl, vz), additive=True)

    def emit_swap_lightning(self, p_from, p_to, dt_zap, t, cam_pos):
        """
        Razor-sharp branching high-voltage Swap lightning (2 thin crisp bolts + 6 forked sub-branches)
        + crisp kind=6 electric shockwave rings at BOTH hands + fast directional sparks!
        """
        if dt_zap < 0.0:
            return
        # Punchy anime zap envelope (strongest over 0.0..0.70s, crisp lingering crackle tail)
        zap_fade = max(0.22, 1.0 - (dt_zap / 0.85) ** 1.3)
        a = np.array(p_from, dtype=np.float32)
        b = np.array(p_to, dtype=np.float32)
        frame_seed = int(t * 24.0)
        rng = np.random.default_rng(frame_seed + 4242)

        # 2 crisp intertwined main bolts (thin razor core + electric azure halo — zero cotton-ball blur!)
        main_pts = []
        for b_idx, (w, jitter, col) in enumerate([
            (0.052, 0.36, (1.45, 2.25, 2.60, 0.98 * zap_fade)),
            (0.115, 0.52, (0.18, 1.20, 2.15, 0.72 * zap_fade)),
        ]):
            pts = []
            segs = 16
            for s in range(segs + 1):
                u = s / float(segs)
                base = a * (1.0 - u) + b * u
                env = math.sin(u * math.pi)
                j = rng.uniform(-1.0, 1.0, size=3).astype(np.float32) * jitter * env
                pts.append(base + j)
            if b_idx == 0:
                main_pts = pts
            self.add_ribbon(pts, width=w, color=col, cam_pos=cam_pos, taper_mode="both", slash_mode=False)

        # 6 forked secondary lightning branches shooting off midpoints to sharp tips!
        for br in range(6):
            idx = 3 + (br * 2) % max(1, len(main_pts) - 5)
            root_p = main_pts[idx]
            dir_v = rng.uniform(-1.0, 1.0, size=3).astype(np.float32)
            dir_v /= (float(np.linalg.norm(dir_v)) + 1e-5)
            br_len = float(rng.uniform(0.55, 1.15))
            bpts = [root_p]
            cur = root_p.copy()
            for seg in range(1, 5):
                step = dir_v * (br_len / 4.0) + rng.uniform(-0.18, 0.18, size=3).astype(np.float32)
                cur = cur + step
                bpts.append(cur.copy())
            self.add_ribbon(bpts, width=0.042, color=(0.55, 1.85, 2.45, 0.88 * zap_fade),
                            cam_pos=cam_pos, taper_mode="tip", slash_mode=False)

        # Fast one-shot radial burst of crisp 4-pt cyan sparkles & thin electric sparks from BOTH hands!
        bt = min(1.15, dt_zap)
        drag_d = (1.0 - math.exp(-4.6 * bt)) / 4.6
        b_fade = max(0.0, 1.0 - bt / 0.95)
        if b_fade > 0.02:
            for oi, origin in enumerate((a, b)):
                # Sharp anime flash star right at each hand/hilt on the first 0.25s!
                if dt_zap < 0.28:
                    hf = 1.0 - dt_zap / 0.28
                    self.add_particle(tuple(origin), 0.72 * hf + 0.12, (1.4, 2.2, 2.6, 0.96 * hf), kind=1, additive=True)
                for i in range(18):
                    th = i * 2.39996 + oi * 1.7 + frame_seed * 0.03
                    el = ((i % 7) - 3.0) * 0.34
                    spd = 4.5 + (i % 5) * 1.45
                    vx = math.cos(th) * math.cos(el) * spd
                    vy = math.sin(el) * spd + 1.1
                    vz = math.sin(th) * math.cos(el) * spd
                    pos = (float(origin[0] + vx * drag_d), max(0.18, float(origin[1] + vy * drag_d - 1.1 * bt * bt)), float(origin[2] + vz * drag_d))
                    if i % 3 == 0:
                        self.add_particle(pos, 0.22 * b_fade + 0.04, (0.85, 2.05, 2.4, 0.95 * b_fade), kind=1, additive=True)
                    else:
                        self.add_particle(pos, (0.032, 0.28 * b_fade + 0.05), (0.35, 1.65, 2.35, 0.92 * b_fade), kind=2, vdir=(vx, vy, vz), additive=True)

        # Razor-sharp kind=6 eroded electric floor rings under BOTH Kiro & Dante!
        if dt_zap < 0.85:
            rf = max(0.0, 1.0 - dt_zap / 0.85) ** 0.75
            ring_r = 0.65 + (1.0 - (1.0 - min(1.0, dt_zap / 0.85)) ** 3) * 4.4
            for ox, oz in ((float(a[0]), float(a[2])), (float(b[0]), float(b[2]))):
                self.add_particle((ox, 0.21, oz), (ring_r, ring_r),
                                  (0.35, 1.75, 2.35, 0.92 * rf), kind=6, vdir=(0, 1, ox), additive=True)

    def emit_jelly_shockwave(self, origin, dt_hit, t):
        """
        ONE-SHOT physics-synced emerald Gomita trampoline impact (NO repeating loop!):
          1. Razor-sharp double concentric emerald-lime anime shockwave ring (`kind=6`).
          2. 28 glossy bouncing emerald jelly droplets with randomized trajectories & floor bounce.
          3. 18 vertical white-emerald wind-shear speed streaks shooting skyward with Dante's launch!
        """
        if dt_hit < 0.0:
            return
        ox, oy, oz = origin

        # 1. Twin staggered ONE-SHOT eroded anime ground shockwaves!
        for off, dur_r, max_r, col in [
            (0.00, 0.85, 8.2, (0.30, 2.15, 0.78, 0.96)),
            (0.14, 0.95, 6.4, (1.45, 2.20, 0.55, 0.84)),
        ]:
            rt = dt_hit - off
            if 0.0 <= rt <= dur_r:
                u = rt / dur_r
                e = 1.0 - (1.0 - u) ** 3.5  # Snappy Expo/Quart burst!
                rf = (1.0 - u) ** 0.8
                rad = 0.85 + e * max_r
                self.add_particle((ox, oy + 0.10, oz), (rad, rad),
                                  (col[0], col[1], col[2], col[3] * rf),
                                  kind=6, vdir=(0.0, 1.0, off * 9.0), additive=True)

        # 2. 28 glossy bouncing translucent emerald jelly droplets (randomized azimuths + floor bounce!)
        if dt_hit < 1.85:
            df = max(0.0, 1.0 - max(0.0, dt_hit - 0.95) / 0.90)
            for i in range(28):
                seed = i * 2.71828 + 0.41
                ang = (seed * 3.17) % 6.28318
                spd = 2.4 + ((i * 37) % 10) * 0.52
                vy0 = 4.2 + ((i * 23) % 8) * 0.65
                t_d = dt_hit
                px = ox + math.cos(ang) * spd * (1.0 - math.exp(-1.5 * t_d)) / 1.5
                pz = oz + math.sin(ang) * spd * (1.0 - math.exp(-1.5 * t_d)) / 1.5
                py_raw = 0.55 + vy0 * t_d - 4.6 * t_d * t_d
                # Authentic elastic floor bounce for jelly droplets!
                if py_raw < 0.14:
                    py = 0.14 + abs(py_raw - 0.14) * 0.55
                    vy_c = abs(vy0 - 9.2 * t_d) * 0.55
                else:
                    py = py_raw
                    vy_c = vy0 - 9.2 * t_d
                vx_c = math.cos(ang) * spd * math.exp(-1.5 * t_d)
                vz_c = math.sin(ang) * spd * math.exp(-1.5 * t_d)
                if i % 4 == 0:
                    self.add_particle((px, oy + py, pz), 0.24 * df, (0.95, 2.2, 0.95, 0.95 * df), kind=1, additive=True)
                else:
                    self.add_particle((px, oy + py, pz), (0.062, 0.22),
                                      (0.32, 1.75, 0.62, 0.90 * df),
                                      kind=2, vdir=(vx_c, vy_c, vz_c), additive=True)

        # 3. 18 upward anime wind-shear speed streaks along Dante's catapult launch path!
        if dt_hit < 1.05:
            wf = math.sin(min(1.0, dt_hit / 1.05) * math.pi) ** 0.6
            for k in range(18):
                ang = k * 2.39996
                rad = 0.55 + (k % 5) * 0.34
                u_s = (dt_hit * (1.9 + (k % 3) * 0.4) + k * 0.11) % 1.0
                sx = ox + math.cos(ang) * rad + u_s * 0.85
                sz = oz + math.sin(ang) * rad - u_s * 0.55
                sy = oy + 0.4 + u_s * 6.8
                self.add_particle((sx, sy, sz), (0.036, 0.62),
                                  (1.25, 2.25, 1.45, 0.82 * wf * (1.0 - u_s)),
                                  kind=2, vdir=(0.25, 1.0, -0.18), additive=True)

    def emit_crying_tears(self, head_pos, yaw_deg, t, floor_y=0.05):
        """Stylized varied anime tear splash droplets with specular core + marble floor water ripples!"""
        hx, hy, hz = head_pos
        ry = math.radians(yaw_deg)
        fwd = np.array([math.sin(ry), 0.0, math.cos(ry)], dtype=np.float32)
        right = np.array([math.cos(ry), 0.0, -math.sin(ry)], dtype=np.float32)

        for side in (-1.0, 1.0):
            eye_src = np.array([hx, hy, hz], dtype=np.float32) + fwd * 0.66 + right * (side * 0.30)
            for k in range(9):
                # Varied pseudo-random seeds break up robotic dotted lines!
                sp_var = 1.65 + ((k * 17) % 7) * 0.16
                life = (t * sp_var + k * 0.137 + (0.07 if side > 0 else 0.0)) % 1.0
                lat = 0.95 + ((k * 13) % 6) * 0.18
                up = 0.95 + ((k * 11) % 5) * 0.22
                v0 = right * (side * lat) + fwd * (0.45 + (k % 3) * 0.14) + np.array([0.0, up, 0.0], dtype=np.float32)
                p = eye_src + v0 * life + np.array([0.0, -5.2 * life * life, 0.0], dtype=np.float32)
                vel = v0 + np.array([0.0, -10.4 * life, 0.0], dtype=np.float32)
                if p[1] < floor_y + 0.06:
                    continue
                fade = math.sin(life * math.pi) ** 0.45
                sz_w = 0.052 + (k % 3) * 0.016
                sz_h = 0.14 + (k % 3) * 0.035
                self.add_particle((float(p[0]), float(p[1]), float(p[2])), (sz_w, sz_h),
                                  (0.42, 0.88, 1.0, 0.94 * fade),
                                  kind=2, vdir=tuple(vel), additive=False)

        # 6 crisp cyan water splash ripples on the Guild Hall marble floor where tears land!
        for r_i in range(6):
            side = -1.0 if (r_i % 2 == 0) else 1.0
            rl = (t * 1.7 + r_i * 0.23) % 1.0
            rx = hx + right[0] * (side * (0.85 + (r_i % 3) * 0.35)) + fwd[0] * (0.55 + (r_i % 2) * 0.3)
            rz = hz + right[2] * (side * (0.85 + (r_i % 3) * 0.35)) + fwd[2] * (0.55 + (r_i % 2) * 0.3)
            rad = 0.12 + rl * 0.52
            self.add_particle((float(rx), floor_y + 0.04, float(rz)), (rad, rad),
                              (0.55, 0.92, 1.0, (1.0 - rl) * 0.65),
                              kind=6, vdir=(0.0, 1.0, float(r_i)), additive=True)

    def emit_gomita_glint(self, pos, t):
        """Crisp emerald diamond sparkles & rising soft magic motes around Beto's 150g Gomita!"""
        ox, oy, oz = pos
        for i in range(16):
            life = (t * 0.88 + i * 0.21) % 1.0
            fade = math.sin(life * math.pi)
            ang = i * 2.4 + t * 1.4
            rad = 0.30 + life * 0.58
            px = ox + math.cos(ang) * rad
            py = oy + life * 1.15
            pz = oz + math.sin(ang) * rad
            k = 1 if (i % 2 == 0) else 0
            sz = 0.17 if k == 1 else 0.065
            self.add_particle((px, py, pz), sz * fade, (0.45, 1.85, 0.76, 0.90 * fade), kind=k, additive=True)

    def emit_confetti_ribbons(self, origin, t, count=84):
        """3D tumbling metallic foil confetti ribbons that catch real sunset specular glints!"""
        ox, oy, oz = origin
        cols = [
            (1.0, 0.84, 0.26), (0.34, 0.88, 0.98), (0.98, 0.42, 0.56),
            (0.46, 0.96, 0.62), (0.98, 0.96, 0.92),
        ]
        for i in range(count):
            seed = i * 1.73205
            life = (t * (0.20 + (i % 5) * 0.04) + seed) % 1.0
            px = ox + math.sin(seed * 9.1) * 7.8 + math.sin(t * 2.2 + seed) * 0.95
            pz = oz + math.cos(seed * 7.3) * 6.2 + math.cos(t * 1.7 + seed) * 0.75
            py = oy + 8.6 - life * 8.4
            fade = min(1.0, life * 6.0) * min(1.0, (1.0 - life) * 5.0)
            c = cols[i % len(cols)]
            spin = (t * (4.5 + (i % 4)) + seed, t * (3.2 + (i % 3)) + seed * 2.0, 0.0)
            self.add_particle((px, py, pz), (0.145, 0.078), (c[0], c[1], c[2], 0.98 * fade), kind=4, vdir=spin, additive=False)

    def emit_gloom_motes(self, origin, t):
        """Dark-indigo rising FBM soul wisps + ghostly pale soul-drain sparks for Kiro's 5g nerf devastation!"""
        ox, oy, oz = origin
        # 12 dark-indigo FBM gloom wisps rising gently behind/around Kiro!
        for i in range(12):
            seed = i * 1.91
            life = (t * (0.38 + (i % 3) * 0.08) + i * 0.17) % 1.0
            fade = math.sin(life * math.pi) ** 0.7
            px = ox + math.sin(seed * 3.1) * 1.65 + math.sin(t * 1.8 + seed) * 0.25
            py = oy + 0.9 + life * 4.4
            pz = oz - 0.85 - abs(math.cos(seed * 2.7)) * 0.65
            sz = 0.42 + (i % 3) * 0.14
            self.add_particle((px, py, pz), (sz * 0.75, sz * 1.35),
                              (0.24, 0.22, 0.48, 0.56 * fade),
                              kind=5, vdir=(0.0, 1.0, seed), additive=False)
        # 8 pale cyan-white "soul leaving body" floating sparks drifting upward above Kiro's hat!
        for s in range(8):
            sl = (t * 0.52 + s * 0.19) % 1.0
            sf = math.sin(sl * math.pi)
            px = ox + math.sin(t * 2.2 + s * 2.3) * 0.55
            py = oy + 4.3 + sl * 2.4
            pz = oz + math.cos(t * 1.9 + s * 1.7) * 0.45
            self.add_particle((px, py, pz), 0.16 * sf, (0.78, 0.90, 1.45, 0.78 * sf), kind=0, additive=True)

    def emit_outro_sparkles(self, origin, t):
        """Gentle warm golden 4-point diamond sparkles drifting softly during Kiro's outro!"""
        ox, oy, oz = origin
        for i in range(26):
            life = (t * 0.45 + i * 0.27) % 1.0
            fade = math.sin(life * math.pi)
            px = ox + math.sin(i * 4.3) * 5.2
            py = oy + 0.6 + life * 4.8
            pz = oz + math.cos(i * 3.1) * 2.4
            k = 1 if (i % 2 == 0) else 0
            self.add_particle((px, py, pz), 0.20 * fade if k == 1 else 0.08 * fade, (1.55, 1.30, 0.68, 0.76 * fade), kind=k, additive=True)

    # -----------------------------------------------------------------------
    # GPU RENDER PASS (CALLED INSIDE PASS 2 HDR SCENE FBO BEFORE BLOOM!)
    # -----------------------------------------------------------------------
    def render(self, vp: np.ndarray, view: np.ndarray, cam_pos, t: float = 0.0):
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.ctx.disable(moderngl.CULL_FACE)
        cam_right = (float(view[0, 0]), float(view[0, 1]), float(view[0, 2]))
        cam_up = (float(view[1, 0]), float(view[1, 1]), float(view[1, 2]))
        vp_bytes = vp.T.tobytes()

        # 1. Alpha-blended physical particles (glossy tears, metallic confetti, dark gloom wisps)
        if self.alpha_verts:
            arr = np.array(self.alpha_verts, dtype=np.float32)
            if arr.nbytes > self.vbo_part.size:
                self.vbo_part.orphan(arr.nbytes)
            self.vbo_part.write(arr.tobytes())
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.prog_part["u_vp"].write(vp_bytes)
            self.prog_part["u_cam_right"].value = cam_right
            self.prog_part["u_cam_up"].value = cam_up
            self.prog_part["u_cam_pos"].value = tuple(float(v) for v in cam_pos)
            self.prog_part["u_time"].value = float(t)
            self.vao_part.render(moderngl.TRIANGLES, vertices=len(self.alpha_verts) // 15)

        # 2. Additive HDR glowing particles (FBM flames, razor shockwave rings, 4-pt stars, sparks)
        if self.add_verts:
            arr = np.array(self.add_verts, dtype=np.float32)
            if arr.nbytes > self.vbo_part.size:
                self.vbo_part.orphan(arr.nbytes)
            self.vbo_part.write(arr.tobytes())
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE)
            self.prog_part["u_vp"].write(vp_bytes)
            self.prog_part["u_cam_right"].value = cam_right
            self.prog_part["u_cam_up"].value = cam_up
            self.prog_part["u_cam_pos"].value = tuple(float(v) for v in cam_pos)
            self.prog_part["u_time"].value = float(t)
            self.vao_part.render(moderngl.TRIANGLES, vertices=len(self.add_verts) // 15)

        # 3. Additive HDR 3D ribbons (razor branching lightning + FBM eroded crescent sword slashes!)
        if self.rib_verts:
            arr = np.array(self.rib_verts, dtype=np.float32)
            if arr.nbytes > self.vbo_rib.size:
                self.vbo_rib.orphan(arr.nbytes)
            self.vbo_rib.write(arr.tobytes())
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE)
            self.prog_rib["u_vp"].write(vp_bytes)
            self.prog_rib["u_time"].value = float(t)
            self.vao_rib.render(moderngl.TRIANGLES, vertices=len(self.rib_verts) // 9)

        self.clear()
