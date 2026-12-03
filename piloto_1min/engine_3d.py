"""
Real-time GPU 3D Roblox-R6 Storytime Engine (Python + ModernGL OpenGL 3.3 Core + FFmpeg h264_amf).
Follows video-render-gpu.md:
  - 100% GPU rendering & compositing (beveled 3D meshes, shadow map PCF, HDR bloom, depth-of-field bokeh,
    articulated R6 rigs, 2D face decals, dynamic props, HUD overlays, 1-word kinetic subtitles).
  - Direct raw RGB24 pipe from GPU framebuffer (with shader vertical UV flip) to FFmpeg h264_amf.
  - Declarative storyboard.json driven, parametrized width/height/fps/duration.
"""
import json
import math
import os
import subprocess
import sys
import time
import numpy as np
import moderngl
from PIL import Image

from anim_roblox import (
    VoiceLipSync,
    apply_speech_micro_accents,
    build_talking_pose,
)
from assets_2d import (
    generate_all_faces,
    generate_roblox_clothing,
    make_banner_tex,
    make_brick_tex,
    make_comic_pop_tex,
    make_counter_badge_tex,
    make_cta_badge_tex,
    make_day_badge_tex,
    make_eureka_bulb_tex,
    make_frost_vignette_tex,
    make_gloom_lines_tex,
    make_hair_tex,
    make_ice_tex,
    make_magic_circle_tex,
    make_ranking_board_tex,
    make_roblox_r_badge_tex,
    make_sky_tex,
    make_speedlines_tex,
    make_stained_glass_tex,
    make_stone_tile_tex,
    make_subtitle_tex,
    make_tally_board_tex,
    make_timer_badge_tex,
    make_vs_banner_tex,
    make_wood_tex,
    make_workclock_cup_tex,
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


# ---------------------------------------------------------------------------
# MATRIX MATH (row-major numpy; send .T to OpenGL uniforms!)
# ---------------------------------------------------------------------------
def mat_identity():
    return np.eye(4, dtype=np.float32)


def mat_translate(x, y, z):
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat_scale(sx, sy, sz):
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = sx, sy, sz
    return m


def mat_rot_x(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[1, 1], m[1, 2] = c, -s
    m[2, 1], m[2, 2] = s, c
    return m


def mat_rot_y(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 2] = c, s
    m[2, 0], m[2, 2] = -s, c
    return m


def mat_rot_z(deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 1] = c, -s
    m[1, 0], m[1, 1] = s, c
    return m


def mat_trs(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    m = mat_translate(*pos)
    if rot[1]:
        m = m @ mat_rot_y(rot[1])
    if rot[0]:
        m = m @ mat_rot_x(rot[0])
    if rot[2]:
        m = m @ mat_rot_z(rot[2])
    if scale != (1, 1, 1):
        m = m @ mat_scale(*scale)
    return m


def mat_persp(fov_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def mat_ortho(l, r, b, t, n, f):
    m = np.eye(4, dtype=np.float32)
    m[0, 0] = 2.0 / (r - l)
    m[1, 1] = 2.0 / (t - b)
    m[2, 2] = -2.0 / (f - n)
    m[0, 3] = -(r + l) / (r - l)
    m[1, 3] = -(t + b) / (t - b)
    m[2, 3] = -(f + n) / (f - n)
    return m


def mat_lookat(eye, target, up=(0, 1, 0)):
    eye = np.array(eye, dtype=np.float32)
    target = np.array(target, dtype=np.float32)
    up = np.array(up, dtype=np.float32)
    f = target - eye
    f = f / (np.linalg.norm(f) + 1e-8)
    s = np.cross(f, up)
    s = s / (np.linalg.norm(s) + 1e-8)
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


# ---------------------------------------------------------------------------
# PROCEDURAL BEVELED 3D MESHES (interleaved: pos3, norm3, uv2 = 8 floats/vert)
# ---------------------------------------------------------------------------
def build_beveled_box(bevel=0.07):
    """Watertight rounded/beveled 1x1x1 cube centered at origin with crisp edge highlights."""
    verts = []
    # Subdivide each of 6 faces into a 3x3 grid with corners pulled inward by bevel
    coords = [-0.5, -0.5 + bevel, 0.5 - bevel, 0.5]
    uvs = [0.0, bevel, 1.0 - bevel, 1.0]
    faces = [
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),   # +Z
        ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), # -Z
        ((1, 0, 0), (0, 0, -1), (0, 1, 0)),  # +X
        ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),  # -X
        ((0, 1, 0), (1, 0, 0), (0, 0, -1)),  # +Y
        ((0, -1, 0), (1, 0, 0), (0, 0, 1)),  # -Y
    ]
    inner = 0.5 - bevel

    def round_pt(px, py, pz):
        cx = max(-inner, min(inner, px))
        cy = max(-inner, min(inner, py))
        cz = max(-inner, min(inner, pz))
        dx, dy, dz = px - cx, py - cy, pz - cz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln > 1e-6:
            nx, ny, nz = dx / ln, dy / ln, dz / ln
            return (cx + nx * bevel, cy + ny * bevel, cz + nz * bevel), (nx, ny, nz)
        return (px, py, pz), None

    for nrm, u_ax, v_ax in faces:
        grid = []
        for j in range(4):
            row = []
            for i in range(4):
                su, sv = coords[i], coords[j]
                px = nrm[0] * 0.5 + u_ax[0] * su + v_ax[0] * sv
                py = nrm[1] * 0.5 + u_ax[1] * su + v_ax[1] * sv
                pz = nrm[2] * 0.5 + u_ax[2] * su + v_ax[2] * sv
                pos, rn = round_pt(px, py, pz)
                if rn is None:
                    rn = nrm
                # Flip v so PIL top-left UV aligns naturally
                row.append((pos, rn, (uvs[i], 1.0 - uvs[j])))
            grid.append(row)
        for j in range(3):
            for i in range(3):
                v00, v10 = grid[j][i], grid[j][i + 1]
                v11, v01 = grid[j + 1][i + 1], grid[j + 1][i]
                for tri in ((v00, v10, v11), (v00, v11, v01)):
                    for p, n, uv in tri:
                        verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]])
    return np.array(verts, dtype=np.float32)


def build_beveled_cylinder(segs=28, bevel=0.10):
    """Smooth Roblox-R6-head-style beveled cylinder: radius=0.5, height=1.0, Y-axis."""
    verts = []
    r_main = 0.5
    r_cap = 0.5 - bevel
    y_bot, y_b1, y_t1, y_top = -0.5, -0.5 + bevel, 0.5 - bevel, 0.5
    rings = [
        (y_bot, 0.0, (0, -1)),
        (y_bot, r_cap, (0, -1)),
        (y_b1, r_main, (1, -0.35)),
        (y_t1, r_main, (1, 0.35)),
        (y_top, r_cap, (0, 1)),
        (y_top, 0.0, (0, 1)),
    ]
    for ri in range(len(rings) - 1):
        y0, r0, n0 = rings[ri]
        y1, r1, n1 = rings[ri + 1]
        for s in range(segs):
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * (s + 1) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            def mk(y, r, nr_xy, c, sn, u, v):
                px, pz = r * c, r * sn
                nx, ny, nz = nr_xy[0] * c, nr_xy[1], nr_xy[0] * sn
                ln = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
                return (px, y, pz, nx / ln, ny / ln, nz / ln, u, v)

            v00 = mk(y0, r0, n0, c0, s0, s / segs, 1.0 - (y0 + 0.5))
            v10 = mk(y0, r0, n0, c1, s1, (s + 1) / segs, 1.0 - (y0 + 0.5))
            v11 = mk(y1, r1, n1, c1, s1, (s + 1) / segs, 1.0 - (y1 + 0.5))
            v01 = mk(y1, r1, n1, c0, s0, s / segs, 1.0 - (y1 + 0.5))
            for vtx in (v00, v11, v10, v00, v01, v11):
                verts.extend(vtx)
    return np.array(verts, dtype=np.float32)


def build_disk(segs=36):
    """Flat circular disk in XZ plane (radius=0.5, normal=+Y) with planar top UVs (for magic circle / ice)."""
    verts = []
    for s in range(segs):
        a0 = 2.0 * math.pi * s / segs
        a1 = 2.0 * math.pi * (s + 1) / segs
        c0, s0 = math.cos(a0) * 0.5, math.sin(a0) * 0.5
        c1, s1 = math.cos(a1) * 0.5, math.sin(a1) * 0.5
        verts.extend([
            0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.5, 0.5,
            c1, 0.0, s1, 0.0, 1.0, 0.0, 0.5 + c1, 0.5 + s1,
            c0, 0.0, s0, 0.0, 1.0, 0.0, 0.5 + c0, 0.5 + s0,
        ])
    return np.array(verts, dtype=np.float32)


def build_cone(segs=20):
    """Cone along +Y: base radius=0.5 at y=-0.5, tip at y=+0.5."""
    verts = []
    slope_y = 0.5 / math.sqrt(1.25)
    slope_r = 1.0 / math.sqrt(1.25)
    for s in range(segs):
        a0 = 2.0 * math.pi * s / segs
        a1 = 2.0 * math.pi * (s + 1) / segs
        am = 0.5 * (a0 + a1)
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        cm, sm = math.cos(am), math.sin(am)
        # Side triangle
        verts.extend([
            0.5 * c0, -0.5, 0.5 * s0, slope_r * c0, slope_y, slope_r * s0, s / segs, 1.0,
            0.0, 0.5, 0.0, slope_r * cm, slope_y, slope_r * sm, (s + 0.5) / segs, 0.0,
            0.5 * c1, -0.5, 0.5 * s1, slope_r * c1, slope_y, slope_r * s1, (s + 1) / segs, 1.0,
        ])
        # Base cap
        verts.extend([
            0.0, -0.5, 0.0, 0.0, -1.0, 0.0, 0.5, 0.5,
            0.5 * c0, -0.5, 0.5 * s0, 0.0, -1.0, 0.0, 0.5 + 0.5 * c0, 0.5 + 0.5 * s0,
            0.5 * c1, -0.5, 0.5 * s1, 0.0, -1.0, 0.0, 0.5 + 0.5 * c1, 0.5 + 0.5 * s1,
        ])
    return np.array(verts, dtype=np.float32)


def build_sphere(lat=12, lon=18):
    verts = []
    for i in range(lat):
        th0 = math.pi * i / lat
        th1 = math.pi * (i + 1) / lat
        for j in range(lon):
            ph0 = 2.0 * math.pi * j / lon
            ph1 = 2.0 * math.pi * (j + 1) / lon

            def pt(th, ph, u, v):
                x = math.sin(th) * math.cos(ph)
                y = math.cos(th)
                z = math.sin(th) * math.sin(ph)
                return (0.5 * x, 0.5 * y, 0.5 * z, x, y, z, u, v)

            v00 = pt(th0, ph0, j / lon, i / lat)
            v10 = pt(th0, ph1, (j + 1) / lon, i / lat)
            v11 = pt(th1, ph1, (j + 1) / lon, (i + 1) / lat)
            v01 = pt(th1, ph0, j / lon, (i + 1) / lat)
            for vtx in (v00, v10, v11, v00, v11, v01):
                verts.extend(vtx)
    return np.array(verts, dtype=np.float32)


def build_quad():
    """1x1 XY quad facing +Z; top-left=(-0.5,+0.5) uv=(0,0) matches PIL image top-left."""
    return np.array([
        -0.5, -0.5, 0.0,  0, 0, 1,  0.0, 1.0,
         0.5, -0.5, 0.0,  0, 0, 1,  1.0, 1.0,
         0.5,  0.5, 0.0,  0, 0, 1,  1.0, 0.0,
        -0.5, -0.5, 0.0,  0, 0, 1,  0.0, 1.0,
         0.5,  0.5, 0.0,  0, 0, 1,  1.0, 0.0,
        -0.5,  0.5, 0.0,  0, 0, 1,  0.0, 0.0,
    ], dtype=np.float32)


# ---------------------------------------------------------------------------
# GLSL SHADERS (OpenGL 3.3 Core)
# ---------------------------------------------------------------------------
SHADOW_VS = """
#version 330 core
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
uniform mat4 u_light_vp;
uniform mat4 u_model;
void main() {
    gl_Position = u_light_vp * u_model * vec4(in_pos, 1.0);
}
"""
SHADOW_FS = """
#version 330 core
void main() {}
"""

SCENE_VS = """
#version 330 core
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;

uniform mat4 u_vp;
uniform mat4 u_model;
uniform mat4 u_light_vp;

out vec3 v_wpos;
out vec3 v_wnorm;
out vec2 v_uv;
out vec4 v_lpos;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_wpos = wp.xyz;
    v_wnorm = normalize(mat3(transpose(inverse(u_model))) * in_norm);
    v_uv = in_uv;
    v_lpos = u_light_vp * wp;
    gl_Position = u_vp * wp;
}
"""

SCENE_FS = """
#version 330 core
in vec3 v_wpos;
in vec3 v_wnorm;
in vec2 v_uv;
in vec4 v_lpos;

uniform sampler2D u_tex;
uniform sampler2D u_shadow;
uniform int u_use_tex;
uniform vec2 u_uv_scale;
uniform vec4 u_color;
uniform float u_emissive;
uniform float u_spec_str;
uniform float u_spec_pow;
uniform int u_unlit;

uniform vec3 u_cam_pos;
uniform vec3 u_sun_dir;
uniform vec3 u_sun_col;
uniform vec3 u_sky_amb;
uniform vec3 u_gnd_amb;
uniform vec3 u_fog_col;
uniform float u_fog_density;
uniform vec3 u_pt_pos[3];
uniform vec3 u_pt_col[3];
uniform float u_pt_rad[3];

out vec4 f_col;

float calc_shadow(vec4 lp, vec3 N, vec3 L) {
    vec3 proj = lp.xyz / lp.w * 0.5 + 0.5;
    if (proj.z > 1.0 || proj.x < 0.0 || proj.x > 1.0 || proj.y < 0.0 || proj.y > 1.0)
        return 1.0;
    float bias = max(0.0028 * (1.0 - dot(N, L)), 0.0012);
    vec2 ts = 1.0 / vec2(textureSize(u_shadow, 0));
    float vis = 0.0;
    for (int x = -1; x <= 1; ++x) {
        for (int y = -1; y <= 1; ++y) {
            float d = texture(u_shadow, proj.xy + vec2(x, y) * ts).r;
            vis += (proj.z - bias <= d) ? 1.0 : 0.0;
        }
    }
    return vis / 9.0;
}

void main() {
    vec4 base = u_color;
    if (u_use_tex == 1) {
        vec4 tx = texture(u_tex, v_uv * u_uv_scale);
        base *= tx;
    }
    if (base.a < 0.03) discard;

    if (u_unlit == 1) {
        f_col = vec4(base.rgb * (1.0 + u_emissive), base.a);
        return;
    }

    vec3 N = normalize(v_wnorm);
    if (!gl_FrontFacing) N = -N;
    vec3 V = normalize(u_cam_pos - v_wpos);
    vec3 L = normalize(u_sun_dir);

    // Hemisphere ambient (clean Roblox/Blender soft bounce)
    float hemi = N.y * 0.5 + 0.5;
    vec3 amb = mix(u_gnd_amb, u_sky_amb, hemi);

    // Sun diffuse + PCF shadow
    float ndl = max(dot(N, L), 0.0);
    float sh = mix(0.26, 1.0, calc_shadow(v_lpos, N, L));
    vec3 diff = u_sun_col * ndl * sh;

    // Smooth glossy toy-plastic specular
    vec3 H = normalize(L + V);
    float spec = pow(max(dot(N, H), 0.0), u_spec_pow) * u_spec_str * sh;

    // Subtle crisp rim light
    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0) * 0.22;
    vec3 rim_col = mix(u_sky_amb, u_sun_col, 0.5) * rim;

    // 3 Local point lights (torches, fireplace, ice sword, golden aura)
    vec3 pts = vec3(0.0);
    for (int i = 0; i < 3; ++i) {
        if (u_pt_rad[i] > 0.01) {
            vec3 dvec = u_pt_pos[i] - v_wpos;
            float dist = length(dvec);
            float att = clamp(1.0 - dist / u_pt_rad[i], 0.0, 1.0);
            att = att * att;
            float pndl = max(dot(N, dvec / (dist + 1e-5)), 0.0);
            pts += u_pt_col[i] * (0.25 + 0.75 * pndl) * att;
        }
    }

    vec3 lit = base.rgb * (amb + diff + pts) + vec3(spec) * u_sun_col + rim_col;
    lit += base.rgb * u_emissive;

    // Atmospheric distance fog ONLY past 26 units so foreground/midground stay 100% punchy & saturated!
    float dist_cam = max(0.0, length(u_cam_pos - v_wpos) - 26.0);
    float fog_f = 1.0 - exp(-pow(dist_cam * u_fog_density, 2.0));
    lit = mix(lit, u_fog_col, clamp(fog_f, 0.0, 0.55));

    f_col = vec4(lit, base.a);
}
"""

FS_QUAD_VS = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

SKY_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_sky;
uniform float u_yaw;
uniform float u_pitch;
out vec4 f_col;
void main() {
    float u = fract(v_uv.x * 0.45 + u_yaw);
    float v = clamp(1.0 - (v_uv.y * 0.80 + 0.12 + u_pitch * 0.35), 0.01, 0.99);
    f_col = texture(u_sky, vec2(u, v));
}
"""

BRIGHT_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
out vec4 f_col;
void main() {
    vec3 c = texture(u_scene, v_uv).rgb;
    float lum = max(c.r, max(c.g, c.b));
    vec3 br = max(c - vec3(1.02), vec3(0.0)) * smoothstep(0.95, 1.6, lum);
    f_col = vec4(br, 1.0);
}
"""

BLUR_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_img;
uniform vec2 u_dir;
out vec4 f_col;
void main() {
    float w[5] = float[](0.227027, 0.1945946, 0.1216216, 0.054054, 0.016216);
    vec3 res = texture(u_img, v_uv).rgb * w[0];
    for (int i = 1; i < 5; ++i) {
        vec2 off = u_dir * float(i) * 1.8;
        res += texture(u_img, v_uv + off).rgb * w[i];
        res += texture(u_img, v_uv - off).rgb * w[i];
    }
    f_col = vec4(res, 1.0);
}
"""

POST_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
uniform sampler2D u_depth;
uniform sampler2D u_bloom;
uniform float u_near;
uniform float u_far;
uniform float u_focus_dist;
uniform float u_focus_range;
uniform float u_dof_str;
uniform vec2 u_texel;
uniform float u_flash;
uniform float u_desat;
uniform float u_vig_extra;
uniform float u_frost_tint;

out vec4 f_col;

float lin_depth(vec2 uv) {
    float d = texture(u_depth, uv).r;
    if (d >= 0.9999) return u_far;
    float z = d * 2.0 - 1.0;
    return (2.0 * u_near * u_far) / (u_far + u_near - z * (u_far - u_near));
}

void main() {
    float z0 = lin_depth(v_uv);
    float coc = clamp((abs(z0 - u_focus_dist) - 2.2) / u_focus_range, 0.0, 1.0) * u_dof_str;

    vec3 col = texture(u_scene, v_uv).rgb;
    if (coc > 0.02) {
        // 12-tap smooth bokeh disc kernel
        vec2 dirs[12] = vec2[](
            vec2( 1.00,  0.00), vec2( 0.50,  0.87), vec2(-0.50,  0.87),
            vec2(-1.00,  0.00), vec2(-0.50, -0.87), vec2( 0.50, -0.87),
            vec2( 0.45,  0.26), vec2(-0.26,  0.45), vec2(-0.45, -0.26),
            vec2( 0.26, -0.45), vec2( 0.00,  0.65), vec2( 0.00, -0.65)
        );
        float rad = coc * 8.2;
        vec3 acc = col;
        float wsum = 1.0;
        for (int i = 0; i < 12; ++i) {
            vec2 su = clamp(v_uv + dirs[i] * u_texel * rad, vec2(0.001), vec2(0.999));
            float zs = lin_depth(su);
            // Prevent sharp foreground from bleeding weakly into background blur
            float w = (zs + 1.0 >= z0 || z0 > u_focus_dist) ? 1.0 : 0.35;
            acc += texture(u_scene, su).rgb * w;
            wsum += w;
        }
        col = acc / wsum;
    }

    vec3 bl = texture(u_bloom, v_uv).rgb;
    col += bl * 0.72;
    col += vec3(u_flash);

    // Clean vibrant Roblox Future Lighting tone mapping (punchy contrast & crisp colors!)
    col = col * 1.08;
    col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
    col = clamp(col, 0.0, 1.0);

    // Punchy Roblox saturation & micro-contrast pop + dynamic mood grading (gloom desat, frost tint & dramatic vignette!)
    col = clamp((col - 0.5) * 1.06 + 0.5, 0.0, 1.0);
    float l = dot(col, vec3(0.299, 0.587, 0.114));
    float sat = mix(1.18, 0.28, clamp(u_desat, 0.0, 1.0));
    col = clamp(mix(vec3(l), col, sat), 0.0, 1.0);
    // Subtle cool-indigo tint on comic despair gloom or icy-cyan tint during 'Invierno.'
    col = mix(col, col * vec3(0.76, 0.80, 1.02), clamp(u_desat, 0.0, 1.0) * 0.45);
    col = mix(col, col * vec3(0.84, 0.98, 1.14), clamp(u_frost_tint, 0.0, 1.0));
    float vig_amt = 0.34 + u_vig_extra * 0.65;
    float vig = 1.0 - dot((v_uv - 0.5) * vec2(1.12, 0.92), (v_uv - 0.5) * vec2(1.12, 0.92)) * vig_amt;
    col *= clamp(vig, 0.42, 1.0);

    f_col = vec4(col, 1.0);
}
"""

OVERLAY_VS = """
#version 330 core
in vec2 in_pos;
uniform vec4 u_rect; // cx, cy, half_w, half_h in NDC (-1..1)
out vec2 v_uv;
void main() {
    vec2 p = u_rect.xy + in_pos * u_rect.zw;
    // PIL top=0 -> v=0 at top (in_pos.y = +1)
    v_uv = vec2(in_pos.x * 0.5 + 0.5, 0.5 - in_pos.y * 0.5);
    gl_Position = vec4(p, 0.0, 1.0);
}
"""

OVERLAY_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
uniform float u_alpha;
out vec4 f_col;
void main() {
    vec4 c = texture(u_tex, v_uv);
    f_col = vec4(c.rgb, c.a * u_alpha);
}
"""

FLIP_FS = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_img;
out vec4 f_col;
void main() {
    // Vertical UV flip so OpenGL fbo.read() delivers standard top-down RGB24 straight to FFmpeg
    f_col = texture(u_img, vec2(v_uv.x, 1.0 - v_uv.y));
}
"""


# ---------------------------------------------------------------------------
# MAIN GPU 3D ENGINE CLASS
# ---------------------------------------------------------------------------
class Roblox3DEngine:
    def __init__(self, width=1920, height=1080):
        self.W, self.H = width, height
        self.ctx = moderngl.create_standalone_context(require=330)
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

        # Compile shader programs
        self.prog_shadow = self.ctx.program(vertex_shader=SHADOW_VS, fragment_shader=SHADOW_FS)
        self.prog_scene = self.ctx.program(vertex_shader=SCENE_VS, fragment_shader=SCENE_FS)
        self.prog_sky = self.ctx.program(vertex_shader=FS_QUAD_VS, fragment_shader=SKY_FS)
        self.prog_bright = self.ctx.program(vertex_shader=FS_QUAD_VS, fragment_shader=BRIGHT_FS)
        self.prog_blur = self.ctx.program(vertex_shader=FS_QUAD_VS, fragment_shader=BLUR_FS)
        self.prog_post = self.ctx.program(vertex_shader=FS_QUAD_VS, fragment_shader=POST_FS)
        self.prog_overlay = self.ctx.program(vertex_shader=OVERLAY_VS, fragment_shader=OVERLAY_FS)
        self.prog_flip = self.ctx.program(vertex_shader=FS_QUAD_VS, fragment_shader=FLIP_FS)

        # Build reusable GPU meshes (crisper authentic Roblox R6 bevels + UGC hair/accessory library!)
        self.meshes = {}
        for name, arr in [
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
        ]:
            vbo = self.ctx.buffer(arr.tobytes())
            vao_main = self.ctx.vertex_array(self.prog_scene, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")])
            vao_sh = self.ctx.vertex_array(self.prog_shadow, [(vbo, "3f 20x", "in_pos")])
            self.meshes[name] = (vao_main, vao_sh)

        fs_vbo = self.ctx.buffer(np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], dtype=np.float32).tobytes())
        self.vao_sky = self.ctx.vertex_array(self.prog_sky, [(fs_vbo, "2f", "in_pos")])
        self.vao_bright = self.ctx.vertex_array(self.prog_bright, [(fs_vbo, "2f", "in_pos")])
        self.vao_blur = self.ctx.vertex_array(self.prog_blur, [(fs_vbo, "2f", "in_pos")])
        self.vao_post = self.ctx.vertex_array(self.prog_post, [(fs_vbo, "2f", "in_pos")])
        self.vao_overlay = self.ctx.vertex_array(self.prog_overlay, [(fs_vbo, "2f", "in_pos")])
        self.vao_flip = self.ctx.vertex_array(self.prog_flip, [(fs_vbo, "2f", "in_pos")])

        # Framebuffers
        # 1. Shadow Map (2048x2048)
        self.shadow_tex = self.ctx.depth_texture((2048, 2048))
        self.shadow_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.shadow_tex.repeat_x = False
        self.shadow_tex.repeat_y = False
        self.fbo_shadow = self.ctx.framebuffer(depth_attachment=self.shadow_tex)

        # 2. HDR Scene FBO (1.25x internal supersampling for anti-aliased crisp edges!)
        self.SW, self.SH = int(width * 1.25), int(height * 1.25)
        self.scene_col = self.ctx.texture((self.SW, self.SH), 4, dtype="f2")
        self.scene_col.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.scene_col.repeat_x = False
        self.scene_col.repeat_y = False
        self.scene_depth = self.ctx.depth_texture((self.SW, self.SH))
        self.scene_depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.fbo_scene = self.ctx.framebuffer(color_attachments=[self.scene_col], depth_attachment=self.scene_depth)

        # 3. Bloom ping-pong FBOs (quarter res)
        bw, bh = width // 4, height // 4
        self.bloom_a = self.ctx.texture((bw, bh), 4, dtype="f2")
        self.bloom_b = self.ctx.texture((bw, bh), 4, dtype="f2")
        for bt in (self.bloom_a, self.bloom_b):
            bt.filter = (moderngl.LINEAR, moderngl.LINEAR)
            bt.repeat_x = False
            bt.repeat_y = False
        self.fbo_ba = self.ctx.framebuffer(color_attachments=[self.bloom_a])
        self.fbo_bb = self.ctx.framebuffer(color_attachments=[self.bloom_b])

        # 4. Final composition FBO (1920x1080 RGBA8) + flipped RGB8 readout FBO
        self.comp_tex = self.ctx.texture((width, height), 4)
        self.comp_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.fbo_comp = self.ctx.framebuffer(color_attachments=[self.comp_tex])

        self.read_tex = self.ctx.texture((width, height), 3)
        self.fbo_read = self.ctx.framebuffer(color_attachments=[self.read_tex])

        # Upload static procedural textures to VRAM once
        self.tex = {}
        self._load_base_textures()
        self.sub_cache = {}
        self.hud_cache = {}

        # Pre-generate richly varied Roblox UGC stadium crowd (8 outfits, 5 skin tones, caps/fedoras/headphones/scarves!)
        rng = np.random.default_rng(2026)
        hair_cols = [
            (0.13, 0.11, 0.13), (0.38, 0.22, 0.12), (0.90, 0.74, 0.30),
            (0.64, 0.26, 0.14), (0.14, 0.24, 0.48), (0.86, 0.42, 0.54),
        ]
        skin_cols = [
            (0.99, 0.85, 0.73), (0.98, 0.90, 0.84), (0.92, 0.74, 0.58),
            (0.84, 0.64, 0.48), (0.97, 0.82, 0.68),
        ]
        hair_styles = ["hair_shaggy", "hair_bacon", "hair_girl", "hair_beautiful", "hair_spiky"]
        crowd_faces = ["crowd_ugc_0", "crowd_ugc_1", "crowd_ugc_2", "crowd_ugc_3", "crowd_ugc_4", "crowd_ugc_5", "crowd_ugc_6", "crowd_ugc_7"]
        hat_opts = [
            None, None, None,
            ("rblx_cap", (0.16, 0.17, 0.20)),
            ("rblx_cap", (0.76, 0.16, 0.18)),
            ("rblx_cap", (0.16, 0.44, 0.78)),
            ("fedora", (0.20, 0.22, 0.28)),
            ("headphones", (0.90, 0.22, 0.26)),
        ]
        scarf_opts = [None, None, None, (0.82, 0.18, 0.22), (0.22, 0.64, 0.88), (0.92, 0.74, 0.20)]
        self.crowd = []
        for row in range(2):
            rad = 11.4 + row * 1.9
            y = 1.15 + row * 1.35
            count = 14 + row * 4
            for k in range(count):
                ang = math.radians(-165 + k * (330.0 / count))
                deg_a = math.degrees(ang)
                if (-102 < deg_a < -78) or (38 < deg_a < 142):
                    continue
                x = math.cos(ang) * rad
                z = math.sin(ang) * rad
                yaw = math.degrees(math.atan2(-x, -z))
                hat_pick = hat_opts[int(rng.integers(0, len(hat_opts)))]
                self.crowd.append({
                    "pos": (x, y, z),
                    "yaw": yaw,
                    "shirt_idx": int(rng.integers(0, 8)),
                    "skin": skin_cols[int(rng.integers(0, len(skin_cols)))],
                    "hair": hair_cols[int(rng.integers(0, len(hair_cols)))],
                    "hair_style": hair_styles[int(rng.integers(0, len(hair_styles)))],
                    "hat": hat_pick,
                    "scarf": scarf_opts[int(rng.integers(0, len(scarf_opts)))],
                    "face": crowd_faces[int(rng.integers(0, len(crowd_faces)))],
                    "phase": float(rng.uniform(0, 6.28)),
                })

        # Deterministic crystal badge shatter shards
        rng2 = np.random.default_rng(77)
        self.shards = []
        for _ in range(18):
            vx = float(rng2.uniform(-5.5, 5.5))
            vy = float(rng2.uniform(1.5, 6.5))
            vz = float(rng2.uniform(-4.5, 5.5))
            rot_v = (float(rng2.uniform(-420, 420)), float(rng2.uniform(-420, 420)), float(rng2.uniform(-420, 420)))
            sc = float(rng2.uniform(0.14, 0.30))
            self.shards.append((vx, vy, vz, rot_v, sc))

        self.draw_queue_opaque = []
        self.draw_queue_alpha = []

    def _upload_tex(self, rgba: np.ndarray, repeat=True, mipmap=True):
        h, w, _ = rgba.shape
        t = self.ctx.texture((w, h), 4, rgba.tobytes())
        t.repeat_x = repeat
        t.repeat_y = repeat
        if mipmap:
            t.build_mipmaps()
            t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        else:
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
        return t

    def _load_base_textures(self):
        self.faces = {k: self._upload_tex(v, repeat=False, mipmap=True) for k, v in generate_all_faces().items()}
        self.cloth = {k: self._upload_tex(v, repeat=False, mipmap=True) for k, v in generate_roblox_clothing().items()}
        self.tex["hair"] = self._upload_tex(make_hair_tex(), repeat=True)
        self.tex["cup_L"] = self._upload_tex(make_workclock_cup_tex("L"), repeat=False)
        self.tex["cup_R"] = self._upload_tex(make_workclock_cup_tex("R"), repeat=False)
        self.tex["r_badge"] = self._upload_tex(make_roblox_r_badge_tex(), repeat=False)
        self.tex["tally"] = self._upload_tex(make_tally_board_tex(), repeat=False)
        self.tex["speedlines"] = self._upload_tex(make_speedlines_tex(), repeat=False, mipmap=False)
        self.tex["brick"] = self._upload_tex(make_brick_tex(), repeat=True)
        self.tex["brick_dark"] = self._upload_tex(make_brick_tex(base=(135, 130, 126), mortar=(82, 78, 76)), repeat=True)
        self.tex["wood"] = self._upload_tex(make_wood_tex(), repeat=True)
        self.tex["stone_tile"] = self._upload_tex(make_stone_tile_tex(), repeat=True)
        self.tex["ice_crack"] = self._upload_tex(make_ice_tex(), repeat=False)
        self.tex["glass"] = self._upload_tex(make_stained_glass_tex(), repeat=False)
        self.tex["magic"] = self._upload_tex(make_magic_circle_tex(), repeat=False)
        self.tex["banner"] = self._upload_tex(make_banner_tex(), repeat=False)
        self.tex["board_before"] = self._upload_tex(make_ranking_board_tex(False), repeat=False)
        self.tex["board_after"] = self._upload_tex(make_ranking_board_tex(True), repeat=False)
        self.tex["sky_day"] = self._upload_tex(make_sky_tex(False), repeat=True, mipmap=False)
        self.tex["sky_night"] = self._upload_tex(make_sky_tex(True), repeat=True, mipmap=False)
        self.tex["cta"] = self._upload_tex(make_cta_badge_tex("SUSCRÍBETE"), repeat=False, mipmap=False)
        # New high-retention visual hook overlays (2x supersampled RGBA on GPU!)
        self.tex["vs_banner"] = self._upload_tex(make_vs_banner_tex(), repeat=False, mipmap=False)
        self.tex["eureka_bulb"] = self._upload_tex(make_eureka_bulb_tex(), repeat=False, mipmap=False)
        self.tex["pop_qm"] = self._upload_tex(make_comic_pop_tex("shock_qm"), repeat=False, mipmap=False)
        self.tex["pop_anger"] = self._upload_tex(make_comic_pop_tex("anger"), repeat=False, mipmap=False)
        self.tex["pop_rank299"] = self._upload_tex(make_comic_pop_tex("rank299"), repeat=False, mipmap=False)
        self.tex["pop_101"] = self._upload_tex(make_comic_pop_tex("victory_101"), repeat=False, mipmap=False)
        self.tex["frost_vig"] = self._upload_tex(make_frost_vignette_tex(), repeat=False, mipmap=False)
        self.tex["gloom_lines"] = self._upload_tex(make_gloom_lines_tex(), repeat=False, mipmap=False)
        # 1x1 white fallback texture
        self.tex["white"] = self._upload_tex(np.full((2, 2, 4), 255, dtype=np.uint8), repeat=True, mipmap=False)

    def get_sub_tex(self, word, highlight):
        key = (word, highlight)
        if key not in self.sub_cache:
            self.sub_cache[key] = self._upload_tex(make_subtitle_tex(word, highlight), repeat=False, mipmap=False)
        return self.sub_cache[key]

    def get_hud_tex(self, kind, *args):
        key = (kind, *args)
        if key not in self.hud_cache:
            if kind == "day":
                arr = make_day_badge_tex(args[0])
            elif kind == "counter":
                arr = make_counter_badge_tex(args[0], args[1])
            elif kind == "timer":
                arr = make_timer_badge_tex(args[0], args[1])
            else:
                raise ValueError(kind)
            self.hud_cache[key] = self._upload_tex(arr, repeat=False, mipmap=False)
        return self.hud_cache[key]

    def queue(self, mesh, model, color=(1, 1, 1, 1), tex=None, uv_scale=(1, 1),
              emissive=0.0, spec_str=0.22, spec_pow=32.0, unlit=False,
              cast_shadow=True, alpha=False, double_sided=False):
        item = (mesh, model, color, tex, uv_scale, emissive, spec_str, spec_pow, unlit, cast_shadow, double_sided)
        if alpha or color[3] < 0.99:
            self.draw_queue_alpha.append(item)
        else:
            self.draw_queue_opaque.append(item)

    # -----------------------------------------------------------------------
    # ROBLOX R6 CHARACTER BUILDER & MOON ANIMATOR KEYFRAME ANIMATION
    # -----------------------------------------------------------------------
    def draw_r6_character(self, kind, pos, yaw=0.0, pose="idle", t=0.0, face=None,
                          weapon=None, wet_socks=False, aura=None, badge_intact=True,
                          scale=1.0, shirt_idx=0, hair_override=None, hair_style="hair_bacon",
                          scarf=None, hat=None, allow_blink=True,
                          pose_dict=None, viseme=None, speak_accent=0.0,
                          skin_override=None, face_pop=0.0):
        """Draw an authentic Roblox R6 rig with full 3-axis joints, Moon Animator keyframes, face pop-bounce & lip-sync."""
        xoff, yoff, zoff = 0.0, 0.0, 0.0
        rp, rr = 0.0, 0.0
        tp, ty, tr = 0.0, 0.0, 0.0
        hp, hy, hr = 0.0, 0.0, 0.0
        lax, lay, laz = 4.0, 0.0, -6.0
        rax, ray, raz = -4.0, 0.0, 6.0
        llx, llz, rlx, rlz = 0.0, -2.0, 0.0, 2.0

        if pose_dict is not None:
            xoff = pose_dict.get("xoff", 0.0)
            yoff = pose_dict.get("yoff", 0.0)
            zoff = pose_dict.get("zoff", 0.0)
            rp = pose_dict.get("rp", 0.0)
            rr = pose_dict.get("rr", 0.0)
            tp = pose_dict.get("tp", 0.0)
            ty = pose_dict.get("ty", 0.0)
            tr = pose_dict.get("tr", 0.0)
            hp = pose_dict.get("hp", 0.0)
            hy = pose_dict.get("hy", 0.0)
            hr = pose_dict.get("hr", 0.0)
            lax = pose_dict.get("lax", 4.0)
            lay = pose_dict.get("lay", 0.0)
            laz = pose_dict.get("laz", -6.0)
            rax = pose_dict.get("rax", -4.0)
            ray = pose_dict.get("ray", 0.0)
            raz = pose_dict.get("raz", 6.0)
            llx = pose_dict.get("llx", 0.0)
            llz = pose_dict.get("llz", -2.0)
            rlx = pose_dict.get("rlx", 0.0)
            rlz = pose_dict.get("rlz", 2.0)
        elif pose == "idle":
            yoff = math.sin(t * 2.6) * 0.025
            lax = 4.0 + math.sin(t * 2.1) * 3.5
            rax = 4.0 - math.sin(t * 2.1) * 3.5
            laz, raz = -7.0, 7.0
            hp = math.sin(t * 1.7) * 2.2
        elif pose == "combat":
            yoff = math.sin(t * 3.8) * 0.04
            tp = 6.0 + speak_accent * 2.2
            ty = -4.0
            rax = -58.0 + math.sin(t * 3.8) * 4.5 - speak_accent * 5.0
            raz = 10.0
            lax = 18.0
            laz = -14.0
            llx, rlx = -12.0, 14.0
            hp = -4.0 + speak_accent * 4.5
        elif pose == "talk":
            # Fallback clean asymmetric Roblox talk pose (if called without explicit pose_dict)
            tp = 3.0 + speak_accent * 2.0
            ty = -4.0
            lax, laz = 8.0, -14.0
            rax, ray, raz = -46.0 - speak_accent * 8.0, -10.0, 26.0
            hp = -2.0 + speak_accent * 4.5
            hr = -4.0
        elif pose == "point_challenge":
            yoff = math.sin(t * 3.5) * 0.03
            rax = -100.0 + math.sin(t * 5.0) * 3.0
            raz = 8.0
            lax, laz = 14.0, -16.0
            tp = 7.0
            hp = -3.0 + speak_accent * 4.0
        elif pose == "sword_train":
            cyc = (t * 1.45) % 1.0
            if cyc < 0.35:
                p = ease_in_out(cyc / 0.35)
                rax = lerp(-20.0, -152.0, p)
                tp = lerp(8.0, -6.0, p)
            elif cyc < 0.55:
                p = ease_out_cubic((cyc - 0.35) / 0.20)
                rax = lerp(-152.0, -18.0, p)
                tp = lerp(-6.0, 14.0, p)
            else:
                rax = -18.0 + math.sin(t * 12.0) * 3.0
                tp = 12.0
            lax = rax * 0.85
            laz, raz = -12.0, 12.0
            yoff = -abs(math.sin(cyc * math.pi)) * 0.08
            llx, rlx = -10.0, 10.0
        elif pose == "slip_fall":
            p = min(1.0, t / 0.55)
            ep = ease_out_cubic(p)
            tp = lerp(0.0, -78.0, ep)
            yoff = lerp(0.0, -1.25, ep) + math.sin(p * math.pi) * 0.45
            llx = lerp(0.0, -72.0, ep)
            rlx = lerp(0.0, -58.0, ep)
            lax = lerp(0.0, -135.0, ep)
            rax = lerp(0.0, -120.0, ep)
            laz, raz = -28.0 * ep, 28.0 * ep
            hp = lerp(0.0, 26.0, ep)
        elif pose == "ice_cast":
            p = min(1.0, t / 0.55)
            ep = ease_out_cubic(p)
            rax = lerp(-155.0, -35.0, ep)
            raz = 12.0
            lax = -34.0
            laz = -26.0
            tp = lerp(-10.0, 12.0, ep)
            hp = lerp(-6.0, 4.0, ep) + speak_accent * 3.0
            yoff = math.sin(p * math.pi) * 0.16
        elif pose == "climax_strike":
            p = min(1.0, t / 0.45)
            ep = ease_out_cubic(p)
            rax = lerp(-155.0, -42.0, ep)
            lax = lerp(-120.0, -25.0, ep)
            laz, raz = -16.0, 16.0
            tp = lerp(-8.0, 18.0, ep)
            llx, rlx = -22.0 * ep, 26.0 * ep
        elif pose == "shock_recoil":
            tp = -13.0 + math.sin(t * 11.0) * 1.5
            lax, rax = -68.0, -72.0
            laz, raz = -28.0, 28.0
            hp = -6.0
        elif pose == "look_down":
            hp = 26.0
            tp = 8.0
            rax, raz = -45.0, 10.0
            lax, laz = 12.0, -12.0
        elif pose == "cheer":
            yoff = abs(math.sin(t * 5.6)) * 0.20
            lax = -152.0 + math.sin(t * 8.5) * 10.0
            rax = -152.0 + math.cos(t * 8.5) * 10.0
            laz, raz = -18.0, 18.0
        elif pose == "deadpan_shrug":
            yoff = math.sin(t * 2.2) * 0.02
            lax, rax = -26.0, -26.0
            laz, raz = -32.0, 32.0
            hp = 4.0

        root = mat_trs((pos[0] + xoff, pos[1] + yoff, pos[2] + zoff), (rp, yaw, rr), (scale, scale, scale))
        torso_pivot = root @ mat_trs((0, 2.0, 0), (tp, ty, tr))

        # Select Roblox UV-mapped clothing textures + head skin tone
        leg_tex = None
        leg_col = (0.20, 0.20, 0.24, 1.0)
        if kind == "kiro_duel":
            head_c = (0.99, 0.84, 0.71, 1.0)
            torso_tex = self.cloth["kiro_duel_torso"]
            arm_tex = self.cloth["kiro_duel_arm"]
            leg_tex = self.cloth["kiro_duel_leg"]
            default_face = "kiro_smug"
        elif kind == "kiro_train":
            head_c = (0.99, 0.84, 0.71, 1.0)
            torso_tex = self.cloth["kiro_train_torso"]
            arm_tex = self.cloth["kiro_train_arm"]
            leg_tex = self.cloth["kiro_train_leg"]
            default_face = "kiro_smug"
        elif kind == "sora":
            head_c = (0.99, 0.91, 0.87, 1.0)
            torso_tex = self.cloth["sora_torso"]
            arm_tex = self.cloth["sora_arm"]
            leg_tex = self.cloth["sora_leg"]
            default_face = "sora_cold"
        elif kind == "tomi":
            head_c = (0.98, 0.85, 0.73, 1.0)
            torso_tex = self.cloth["tomi_torso"]
            arm_tex = self.cloth["tomi_arm"]
            leg_tex = self.cloth["tomi_leg"]
            default_face = "tomi_happy"
        elif kind == "mentor":
            head_c = (0.94, 0.80, 0.68, 1.0)
            torso_tex = self.cloth["mentor_torso"]
            arm_tex = self.cloth["mentor_arm"]
            leg_tex = self.cloth["tomi_leg"]
            default_face = "mentor_ugc"
        else:
            head_c = (*skin_override, 1.0) if skin_override is not None else (0.99, 0.84, 0.71, 1.0)
            torso_tex = self.cloth[f"crowd_torso_{shirt_idx % 8}"]
            arm_tex = self.cloth[f"crowd_arm_{shirt_idx % 8}"]
            leg_tex = self.cloth["tomi_leg"]
            default_face = "crowd_ugc_1"

        base_face_key = face or default_face
        face_key = base_face_key
        # Real audio-driven Roblox lip-sync (100% pixel-locked eyes & brows; ONLY mouth animates!)
        if viseme is not None:
            v_cand = f"{base_face_key}__m_{viseme}"
            if v_cand in self.faces:
                face_key = v_cand
        # Natural Roblox-animation automatic blink (~75ms every ~3.1s, preserving exact mouth!)
        if allow_blink and kind != "crowd" and viseme in (None, "closed"):
            blink_phase = (t + (1.4 if kind == "sora" else 0.3)) % 3.1
            if blink_phase < 0.08:
                if base_face_key in ("anime_cold", "anime_blush"):
                    face_key = "anime_closed"
                elif f"{base_face_key}__blink" in self.faces:
                    face_key = f"{base_face_key}__blink"

        # 1. TORSO (exact Roblox R6 2.0 x 2.0 x 1.0 proportions with UV Shirt texture!)
        self.queue("box", torso_pivot @ mat_trs((0, 1.0, 0), (0, 0, 0), (1.98, 1.98, 0.98)),
                   color=(1, 1, 1, 1), tex=torso_tex, spec_str=0.14)
        # Sora's Royal Rank-S Ice Mantle / Flowing Cape, Silver Shoulder Pauldrons & Glowing Crystal Medallion!
        if kind == "sora":
            # Flowing layered ice-hunter cape hanging cleanly behind torso with gentle anime cloth sway
            cape_sway = 10.0 + math.sin(t * 3.4) * 4.5
            cape_m = torso_pivot @ mat_trs((0, 1.88, -0.52), (cape_sway, 0, 0))
            self.queue("box", cape_m @ mat_trs((0, -1.35, -0.06), (0, 0, 0), (2.16, 2.72, 0.10)),
                       color=(0.12, 0.22, 0.48, 1.0), spec_str=0.22)
            # Crisp inner frost-white cape lining + glowing cyan bottom trim
            self.queue("box", cape_m @ mat_trs((0, -1.35, 0.01), (0, 0, 0), (1.96, 2.58, 0.05)),
                       color=(0.82, 0.94, 1.0, 1.0), spec_str=0.30)
            self.queue("box", cape_m @ mat_trs((0, -2.62, -0.04), (0, 0, 0), (2.18, 0.16, 0.13)),
                       color=(0.45, 0.92, 1.0, 1.0), emissive=0.55)
            # Sleek silver shoulder mantle + glowing frost gems on both shoulders!
            for sx in (-1.04, 1.04):
                self.queue("box", torso_pivot @ mat_trs((sx, 1.96, 0.0), (0, 0, -sx * 12.0), (0.64, 0.24, 1.12)),
                           color=(0.86, 0.93, 0.99, 1.0), spec_str=0.68, spec_pow=52.0)
                self.queue("sphere", torso_pivot @ mat_trs((sx * 1.12, 2.02, 0.42), (0, 0, 0), (0.14, 0.18, 0.12)),
                           color=(0.40, 0.92, 1.0, 1.0), emissive=1.15)
            if badge_intact:
                self.queue("cyl", torso_pivot @ mat_trs((0.55, 1.50, 0.53), (90, 0, 0), (0.38, 0.12, 0.38)),
                           color=(0.35, 0.90, 1.0, 1.0), emissive=1.15, spec_str=0.72)
                self.queue("torus", torso_pivot @ mat_trs((0.55, 1.50, 0.55), (0, 0, 0), (0.88, 0.88, 0.5)),
                           color=(0.88, 0.95, 1.0, 1.0), spec_str=0.75)

        # Tomi's Styled 3D Roblox Streetwear Mini Backpack!
        if kind == "tomi":
            bp_m = torso_pivot @ mat_trs((0, 1.08, -0.74))
            self.queue("box", bp_m, color=(0.16, 0.26, 0.44, 1.0), spec_str=0.18)
            self.queue("box", bp_m @ mat_trs((0, 0.0, 0.0), (0, 0, 0), (1.36, 1.38, 0.56)),
                       color=(0.16, 0.26, 0.44, 1.0), spec_str=0.18)
            self.queue("box", bp_m @ mat_trs((0, 0.42, -0.05), (6, 0, 0), (1.40, 0.48, 0.62)),
                       color=(0.94, 0.46, 0.10, 1.0), spec_str=0.24)
            self.queue("box", bp_m @ mat_trs((0, -0.24, -0.28), (0, 0, 0), (0.96, 0.58, 0.16)),
                       color=(0.24, 0.36, 0.58, 1.0), spec_str=0.22)
            self.queue("box", bp_m @ mat_trs((0, 0.18, -0.32), (0, 0, 0), (0.28, 0.14, 0.08)),
                       color=(0.96, 0.80, 0.24, 1.0), spec_str=0.65)

        # Mentor's Brass Janitor Keyring hanging at his hip!
        if kind == "mentor":
            km = torso_pivot @ mat_trs((-0.98, 0.44, 0.36), (0, 0, math.sin(t * 3.0) * 6.0))
            self.queue("torus", km @ mat_trs((0, 0, 0), (0, 90, 0), (0.55, 0.55, 0.55)),
                       color=(0.88, 0.78, 0.32, 1.0), spec_str=0.80)
            self.queue("box", km @ mat_trs((0, -0.18, 0.04), (0, 0, 14), (0.06, 0.26, 0.08)),
                       color=(0.82, 0.86, 0.90, 1.0), spec_str=0.85)

        # Kiro's Authentic Classic "Red ROBLOX Scarf" (144303198) with iconic hanging front tail & 'R' badge!
        if kind.startswith("kiro"):
            sc_m = torso_pivot @ mat_trs((0, 1.96, 0.02))
            self.queue("red_scarf", sc_m, color=(0.76, 0.11, 0.15, 1.0), spec_str=0.18, spec_pow=28.0)
            # Classic tilted silver-outlined 'R' badge on the hanging front scarf tail!
            self.queue("quad", sc_m @ mat_trs((0.39, -0.96, 0.665), (0, 0, 0), (0.34, 0.34, 1.0)),
                       color=(1, 1, 1, 1), tex=self.tex["r_badge"], cast_shadow=False, alpha=True)
        # Roblox UGC Neck Scarf accessory (crowd & character style variety!)
        if scarf is not None:
            self.queue("scarf", torso_pivot @ mat_trs((0, 1.98, 0.02)), color=(*scarf, 1.0), spec_str=0.18)

        # 2. LEGS (snug Roblox R6 1.0 x 2.0 x 1.0 legs with UV Pants & Boots!)
        for side, lx, lz in ((-1, llx, llz), (1, rlx, rlz)):
            leg_m = root @ mat_trs((side * 0.50, 2.0, 0), (lx, 0, lz))
            self.queue("box", leg_m @ mat_trs((0, -1.0, 0), (0, 0, 0), (0.98, 1.98, 0.98)),
                       color=(1, 1, 1, 1) if leg_tex else leg_col, tex=leg_tex, spec_str=0.14)
            if wet_socks:
                self.queue("box", leg_m @ mat_trs((0, -1.68, 0), (0, 0, 0), (1.02, 0.66, 1.02)),
                           color=(0.20, 0.54, 0.92, 1.0), spec_str=0.82, spec_pow=64.0, emissive=0.06)
        # Bouncing glossy water droplets splashing near wet socks!
        if wet_socks:
            for d_i in range(5):
                ph = (t * 2.4 + d_i * 0.43) % 1.0
                ang = d_i * 1.25 + 0.4
                dr = 0.72 + ph * 0.65
                dy = 0.12 + math.sin(ph * math.pi) * 0.55
                ds = 0.11 * math.sin(ph * math.pi)
                if ds > 0.02:
                    self.queue("sphere", root @ mat_trs((math.cos(ang) * dr, dy, math.sin(ang) * dr), (0, 0, 0), (ds, ds * 1.2, ds)),
                               color=(0.68, 0.92, 1.0, 0.9), emissive=0.45, spec_str=0.9, cast_shadow=False, alpha=True)

        # 3. ARMS (snug Roblox R6 1.0 x 2.0 x 1.0 arms with full 3-axis Moon Animator shoulder rotation!)
        for side, ax, ay, az in ((-1, lax, lay, laz), (1, rax, ray, raz)):
            arm_m = torso_pivot @ mat_trs((side * 1.49, 1.82, 0), (ax, ay, az))
            self.queue("box", arm_m @ mat_trs((0, -0.82, 0), (0, 0, 0), (0.96, 1.98, 0.96)),
                       color=(1, 1, 1, 1), tex=arm_tex, spec_str=0.15)
            # Diamond-beveled Roblox weapons in right hand (side == 1)
            if side == 1 and weapon:
                hand_m = arm_m @ mat_trs((0, -1.74, 0.24), (82, 0, 0))
                if weapon == "wood_sword":
                    self.queue("cyl", hand_m @ mat_trs((0, 0.0, 0), (0, 0, 0), (0.20, 0.90, 0.20)), color=(0.38, 0.22, 0.10, 1.0))
                    self.queue("sphere", hand_m @ mat_trs((0, -0.46, 0), (0, 0, 0), (0.26, 0.26, 0.26)), color=(0.56, 0.36, 0.16, 1.0))
                    self.queue("box", hand_m @ mat_trs((0, 0.44, 0), (0, 0, 0), (0.76, 0.17, 0.24)), color=(0.52, 0.32, 0.14, 1.0))
                    self.queue("blade", hand_m @ mat_trs((0, 0.51, 0), (0, 0, 0), (0.34, 2.75, 0.16)),
                               color=(0.84, 0.58, 0.26, 1.0), spec_str=0.35, spec_pow=40.0)
                elif weapon == "ice_sword":
                    # Upgraded Royal Rank-S Ice Blade: winged silver crossguard, glowing gem & orbiting frost motes!
                    self.queue("cyl", hand_m @ mat_trs((0, 0.0, 0), (0, 0, 0), (0.20, 0.94, 0.20)), color=(0.12, 0.18, 0.34, 1.0))
                    self.queue("sphere", hand_m @ mat_trs((0, -0.48, 0), (0, 0, 0), (0.28, 0.28, 0.28)), color=(0.40, 0.92, 1.0, 1.0), emissive=0.95)
                    self.queue("box", hand_m @ mat_trs((0, 0.45, 0), (0, 0, 0), (0.98, 0.18, 0.26)), color=(0.84, 0.95, 1.0, 1.0), emissive=0.45, spec_str=0.85)
                    for sx in (-1, 1):
                        self.queue("cone", hand_m @ mat_trs((sx * 0.56, 0.56, 0), (0, 0, -sx * 48), (0.22, 0.48, 0.18)),
                                   color=(0.68, 0.95, 1.0, 1.0), emissive=0.85)
                    self.queue("sphere", hand_m @ mat_trs((0, 0.46, 0.14), (0, 0, 0), (0.18, 0.22, 0.12)),
                               color=(0.42, 0.96, 1.0, 1.0), emissive=1.5)
                    self.queue("blade", hand_m @ mat_trs((0, 0.54, 0), (0, 0, 0), (0.44, 3.35, 0.19)),
                               color=(0.56, 0.94, 1.0, 1.0), emissive=1.42, spec_str=0.92, spec_pow=64.0)
                elif weapon == "broom":
                    bm = arm_m @ mat_trs((0, -1.65, 0.16), (8, 0, -6))
                    self.queue("cyl", bm @ mat_trs((0, 0.85, 0), (0, 0, 0), (0.13, 3.85, 0.13)), color=(0.56, 0.36, 0.18, 1.0))
                    self.queue("cyl", bm @ mat_trs((0, -0.66, 0), (0, 0, 0), (0.34, 0.16, 0.24)), color=(0.76, 0.20, 0.16, 1.0))
                    self.queue("cone", bm @ mat_trs((0, -1.10, 0), (0, 0, 0), (0.82, 0.94, 0.34)), color=(0.86, 0.74, 0.36, 1.0))

        # 4. TRUE ROBLOX R6 SPECIALMESH HEAD + ANIMATED CURVED FACE DECAL WRAP!
        # Subtle neck cylinder joining torso & head cleanly
        self.queue("cyl", torso_pivot @ mat_trs((0, 2.02, 0), (0, 0, 0), (0.48, 0.24, 0.48)), color=head_c)
        # Situational facial animation: elastic pop-bounce on emotion switch + shock/tired micro-jitter!
        f_sx, f_sy, f_ox, f_oy = 1.0, 1.0, 0.0, -0.01
        if face_pop > 0.001:
            # Crisp 0.18s cartoon squash-and-stretch overshoot bounce!
            b = math.sin(face_pop * math.pi) * 0.14
            f_sx = 1.0 + b
            f_sy = 1.0 - b * 0.65
        if base_face_key in ("kiro_manga_shock", "tomi_panic", "sora_shock"):
            f_ox += math.sin(t * 58.0) * 0.018
            f_oy += math.cos(t * 47.0) * 0.012
        elif base_face_key == "kiro_tired":
            f_oy += math.sin(t * 7.5) * 0.015
        elif base_face_key in ("kiro_eureka", "kiro_happy_squint", "kiro_wink"):
            pulse = 1.0 + math.sin(t * 10.0) * 0.025
            f_sx *= pulse
            f_sy *= pulse

        head_m = torso_pivot @ mat_trs((0, 2.59, 0), (hp, hy, hr))
        self.queue("r6_head", head_m, color=head_c, spec_str=0.34, spec_pow=46.0)
        # Curved cylindrical face decal hugs the head contour with dynamic squash/stretch micro-animation!
        self.queue("face_wrap", head_m @ mat_trs((f_ox, f_oy, 0), (0, 0, 0), (f_sx, f_sy, 1.0)),
                   color=(1, 1, 1, 1), tex=self.faces[face_key], unlit=False, emissive=0.06,
                   spec_str=0.04, cast_shadow=False, alpha=True)

        # 5. ROBLOX UGC HAIR & HEADGEAR ACCESSORIES!
        if kind.startswith("kiro"):
            # Kiro Clean Iconic Roblox Look: Chunky R6 Head + Low Snug Classic ROBLOX Fedora + Crimson Hatband!
            fed_pop = 1.0 + (math.sin(face_pop * math.pi) * 0.05 if face_pop > 0.001 else 0.0)
            fed_m = head_m @ mat_trs((0, 0.30 + (fed_pop - 1.0) * 0.35, 0.01), (-5, 0, -4), (1.03 * fed_pop, 1.0, 1.03 * fed_pop))
            self.queue("fedora", fed_m, color=(0.14, 0.15, 0.19, 1.0), spec_str=0.34, spec_pow=40.0, double_sided=True)
            self.queue("fedora_band", fed_m, color=(0.82, 0.13, 0.17, 1.0), spec_str=0.30, spec_pow=36.0)
        elif kind == "sora":
            # Layered silver-white UGC anime hair + sculpted glowing Ice-Crystal Hair Tiara + swaying ponytail!
            hc = (0.96, 0.98, 1.0, 1.0)
            self.queue("hair_sora", head_m, color=hc, tex=self.tex["hair"], spec_str=0.40, spec_pow=52.0)
            # 3-shard sculpted glowing Ice-Crystal Tiara resting cleanly above bangs!
            tiara_m = head_m @ mat_trs((0, 0.62, 0.38), (-14, 0, 0))
            self.queue("cone", tiara_m @ mat_trs((0, 0.16, 0), (0, 0, 0), (0.18, 0.44, 0.12)),
                       color=(0.52, 0.95, 1.0, 1.0), emissive=1.15, spec_str=0.92)
            for sx in (-1, 1):
                self.queue("cone", tiara_m @ mat_trs((sx * 0.24, 0.08, -0.06), (0, 0, -sx * 24), (0.15, 0.34, 0.11)),
                           color=(0.74, 0.97, 1.0, 1.0), emissive=0.90, spec_str=0.90)
            sway_y = math.sin(t * 4.2) * 9.0
            sway_x = math.cos(t * 3.1) * 4.0
            pony_m = head_m @ mat_trs((0, 0.42, -0.66), (sway_x, sway_y, 0))
            self.queue("torus", pony_m @ mat_trs((0, 0, 0.04), (15, 0, 0), (0.98, 0.98, 0.98)),
                       color=(0.28, 0.88, 1.0, 1.0), emissive=0.75)
            self.queue("cone", pony_m @ mat_trs((0.22, -0.28, -0.18), (0, 0, -12), (0.24, 0.30, 0.24)),
                       color=(1.0, 0.84, 0.24, 1.0), emissive=0.30, spec_str=0.78)
            self.queue("hair_sora_pony", pony_m, color=hc, tex=self.tex["hair"], spec_str=0.40, spec_pow=50.0)
        elif kind == "tomi":
            # Authentic Roblox Bacon/Pal Hair + Double-Reflective Traffic Cone + Glossy Cyan Aviator Goggles!
            self.queue("hair_bacon", head_m, color=(0.56, 0.28, 0.10, 1.0), tex=self.tex["hair"], spec_str=0.38, spec_pow=44.0)
            cone_m = head_m @ mat_trs((0, 0.62, -0.02), (-4, 0, 6))
            self.queue("box", cone_m @ mat_trs((0, 0.05, 0), (0, 0, 0), (1.16, 0.13, 1.16)), color=(0.94, 0.36, 0.05, 1.0))
            self.queue("cone", cone_m @ mat_trs((0, 0.68, 0), (0, 0, 0), (1.00, 1.22, 1.00)), color=(0.98, 0.44, 0.07, 1.0), spec_str=0.38)
            # Crisp double reflective stripes on traffic cone!
            self.queue("cyl", cone_m @ mat_trs((0, 0.42, 0), (0, 0, 0), (0.76, 0.16, 0.76)), color=(0.97, 0.98, 1.0, 1.0), emissive=0.16)
            self.queue("cyl", cone_m @ mat_trs((0, 0.78, 0), (0, 0, 0), (0.48, 0.15, 0.48)), color=(0.97, 0.98, 1.0, 1.0), emissive=0.16)
            gl_m = head_m @ mat_trs((0, 0.46, 0.65), (-26, 0, 0))
            for sx in (-0.25, 0.25):
                self.queue("torus", gl_m @ mat_trs((sx, 0, 0), (0, 0, 0), (0.90, 0.90, 0.90)), color=(0.18, 0.18, 0.24, 1.0), spec_str=0.65)
                self.queue("cyl", gl_m @ mat_trs((sx, 0, 0), (90, 0, 0), (0.37, 0.05, 0.37)),
                           color=(0.48, 0.90, 1.0, 0.78), emissive=0.22, spec_str=0.92, alpha=True, cast_shadow=False)
            self.queue("box", gl_m @ mat_trs((0, 0.02, 0), (0, 0, 0), (0.18, 0.06, 0.06)), color=(0.86, 0.72, 0.26, 1.0))
        elif kind == "mentor":
            # Authentic Classic ROBLOX Janitor Cap + grey hair + bushy sculpted white mustache!
            self.queue("cyl", head_m @ mat_trs((0, 0.14, -0.14), (0, 0, 0), (1.30, 0.68, 1.18)), color=(0.64, 0.66, 0.70, 1.0))
            # Bushy friendly master mustache!
            for sx in (-1, 1):
                self.queue("sphere", head_m @ mat_trs((sx * 0.14, -0.15, 0.66), (0, 0, -sx * 16), (0.28, 0.14, 0.14)),
                           color=(0.90, 0.91, 0.94, 1.0), spec_str=0.18)
            cap_m = head_m @ mat_trs((0, 0.10, 0.0))
            self.queue("rblx_cap", cap_m, color=(0.15, 0.18, 0.24, 1.0), spec_str=0.28)
            self.queue("quad", cap_m @ mat_trs((0, 0.46, 0.73), (-12, 0, 0), (0.34, 0.34, 1.0)),
                       color=(1, 1, 1, 1), tex=self.tex["r_badge"], cast_shadow=False, alpha=True)
        else:
            hc = hair_override or (0.18, 0.14, 0.14)
            self.queue(hair_style, head_m, color=(*hc, 1.0), tex=self.tex["hair"], spec_str=0.34)
            if hat is not None:
                hat_mesh, hat_col = hat
                if hat_mesh == "rblx_cap":
                    cm = head_m @ mat_trs((0, 0.12, 0.0))
                    self.queue("rblx_cap", cm, color=(*hat_col, 1.0), spec_str=0.26)
                    self.queue("quad", cm @ mat_trs((0, 0.46, 0.73), (-12, 0, 0), (0.34, 0.34, 1.0)),
                               color=(1, 1, 1, 1), tex=self.tex["r_badge"], cast_shadow=False, alpha=True)
                elif hat_mesh == "fedora":
                    self.queue("fedora", head_m @ mat_trs((0, 0.34, 0.0), (-5, 0, 4)), color=(*hat_col, 1.0), spec_str=0.30, double_sided=True)
                elif hat_mesh == "headphones":
                    self.queue("workclock", head_m @ mat_trs((0, 0.06, 0.0), (0, 0, 0), (1.02, 1.02, 1.02)),
                               color=(*hat_col, 1.0), spec_str=0.45)

        # 5b. SWORD SLASH ARC VFX & IMPACT SPARKS on training swings and climax strike!
        if pose == "sword_train":
            cyc = (t * 1.45) % 1.0
            if 0.37 < cyc < 0.62:
                al = math.sin(((cyc - 0.37) / 0.25) * math.pi) * 0.64
                self.queue("slash_arc", root @ mat_trs((0.55, 3.15, 0.55), (0, -90, -12), (0.95, 0.95, 1.0)),
                           color=(1.0, 0.90, 0.42, al), emissive=1.6, unlit=True, cast_shadow=False, alpha=True, double_sided=True)
                # Tiny golden hit sparks popping off the dummy!
                sp_t = (cyc - 0.37) / 0.25
                for si in range(6):
                    sa = si * 1.05 - 0.8
                    sr = 0.25 + sp_t * 1.45
                    self.queue("sphere", root @ mat_trs((0.55 + math.sin(sa) * sr, 3.1 + math.cos(sa) * sr, 2.55), (0, 0, 0), (0.13, 0.13, 0.13)),
                               color=(1.0, 0.92, 0.45, al), emissive=1.9, unlit=True, cast_shadow=False, alpha=True)
        elif pose == "climax_strike" and 0.18 < t < 0.78:
            al = math.sin(((t - 0.18) / 0.60) * math.pi) * 0.72
            self.queue("slash_arc", root @ mat_trs((0.55, 3.3, 0.65), (0, -90, -10), (1.05, 1.05, 1.0)),
                       color=(1.0, 0.88, 0.32, al), emissive=1.8, unlit=True, cast_shadow=False, alpha=True, double_sided=True)

        # 6. TRANSLUCENT ANIME AURA + RISING BOKEH SPARKLE ORBS
        if aura:
            ac = (1.0, 0.78, 0.16) if aura == "gold" else (0.30, 0.88, 1.0)
            self.queue("disk", root @ mat_trs((0, 0.08, 0), (0, t * 45, 0), (3.5, 1.0, 3.5)),
                       color=(*ac, 0.36), emissive=1.15, unlit=True, cast_shadow=False, alpha=True, double_sided=True)
            for k in range(6):
                ang = k * (2 * math.pi / 6) + t * 0.85
                rad = 1.18 + math.sin(t * 4.0 + k) * 0.15
                cy = ((t * 2.1 + k * 0.45) % 1.0)
                h = 1.65 + math.sin(k * 2.3) * 0.45
                y_c = 0.6 + cy * 3.5
                al = math.sin(cy * math.pi) * 0.50
                self.queue("cone", root @ mat_trs((math.cos(ang) * rad, y_c, math.sin(ang) * rad), (0, 0, 0), (0.48, h, 0.48)),
                           color=(*ac, al), emissive=1.35, unlit=True, cast_shadow=False, alpha=True)
            # Soft floating circular bokeh orbs rising around character (authentic 01_00m01s aura!)
            for k in range(8):
                ang = k * (2 * math.pi / 8) - t * 0.65
                rad = 1.35 + (k % 3) * 0.25
                cy = ((t * 1.4 + k * 0.31) % 1.0)
                y_c = 0.4 + cy * 4.6
                al = math.sin(cy * math.pi) * 0.55
                sz = 0.20 + (k % 2) * 0.10
                self.queue("sphere", root @ mat_trs((math.cos(ang) * rad, y_c, math.sin(ang) * rad), (0, 0, 0), (sz, sz, sz)),
                           color=(*ac, al), emissive=1.5, unlit=True, cast_shadow=False, alpha=True)

    # -----------------------------------------------------------------------
    # 4 MODULAR LOW-POLY 3D SETS
    # -----------------------------------------------------------------------
    def build_scene_arena(self, t, freeze=0.0, crowd_cheer=True):
        """Outdoor medieval academy dueling stadium (like 01, 03, 10)."""
        # Sandy arena ground
        self.queue("box", mat_trs((0, -0.5, 0), (0, 0, 0), (50, 1.0, 50)), color=(0.82, 0.73, 0.56, 1.0), spec_str=0.05)
        # Central raised dark stone dueling ring + glowing golden magic circle texture!
        self.queue("cyl", mat_trs((0, 0.12, 0), (0, 0, 0), (14.4, 0.28, 14.4)), color=(0.28, 0.27, 0.30, 1.0), spec_str=0.14)
        self.queue("disk", mat_trs((0, 0.28, 0), (0, 0, 0), (13.8, 1.0, 13.8)),
                   color=(1, 1, 1, 1), tex=self.tex["magic"], emissive=0.22, spec_str=0.20, cast_shadow=False)

        # Expanding glowing FROZEN CRACKED-ICE arena layer ("Invierno")!
        if freeze > 0.01:
            ice_r = 26.0 * ease_out_cubic(freeze)
            self.queue("disk", mat_trs((0, 0.32, 0), (0, 0, 0), (ice_r, 1.0, ice_r)),
                       color=(0.90, 0.98, 1.0, 0.84), tex=self.tex["ice_crack"], emissive=0.45,
                       spec_str=0.90, spec_pow=64.0, cast_shadow=False, alpha=True, double_sided=True)
            # Expanding glowing cyan frost shockwave ring + floating snow crystals on freeze!
            if freeze < 0.98:
                sw_r = 32.0 * ease_out_cubic(freeze)
                self.queue("torus", mat_trs((0, 0.65, 0), (90, 0, 0), (sw_r, sw_r, 3.0)),
                           color=(0.72, 0.96, 1.0, (1.0 - freeze) * 0.85), emissive=1.8, unlit=True, cast_shadow=False, alpha=True)
            for si in range(16):
                sa = si * 0.78 + t * 0.9
                sr = 2.0 + (si % 5) * 1.6
                sy = 0.6 + ((t * 1.6 + si * 0.37) % 1.0) * 5.2
                self.queue("sphere", mat_trs((math.cos(sa) * sr, sy, math.sin(sa) * sr), (0, 0, 0), (0.14, 0.14, 0.14)),
                           color=(0.86, 0.98, 1.0, 0.82), emissive=1.4, unlit=True, cast_shadow=False, alpha=True)
            # Crystalline ice spikes popping up around ring perimeter (keep front camera arc clear!)
            for k in range(14):
                ang = k * (2 * math.pi / 14) + 0.15
                if 50.0 < math.degrees(ang) < 130.0:
                    continue
                sh = (1.6 + (k % 3) * 0.7) * ease_out_cubic(max(0.0, (freeze - 0.15) / 0.85))
                if sh > 0.08:
                    self.queue("cone", mat_trs((math.cos(ang) * 7.6, sh * 0.45, math.sin(ang) * 7.6),
                                               (math.sin(k) * 14, k * 25, math.cos(k) * 14), (0.85, sh, 0.85)),
                               color=(0.66, 0.94, 1.0, 0.86), emissive=0.75, spec_str=0.9, cast_shadow=False, alpha=True)

        # Tiered curved stadium bleachers + crenellated sandstone wall ring (16 segments)
        segs = 16
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            deg = math.degrees(ang)
            cx, cz = math.cos(ang) * 15.2, math.sin(ang) * 15.2
            # Outer wall
            self.queue("box", mat_trs((cx, 4.2, cz), (0, -deg + 90, 0), (6.4, 8.4, 1.4)),
                       color=(0.94, 0.90, 0.82, 1.0), tex=self.tex["brick"], uv_scale=(2.0, 2.2), spec_str=0.06)
            # Crenellations on top
            for moff in (-2.0, 0.0, 2.0):
                tx = cx + math.cos(ang + math.pi / 2) * moff
                tz = cz + math.sin(ang + math.pi / 2) * moff
                self.queue("box", mat_trs((tx, 8.9, tz), (0, -deg + 90, 0), (1.1, 1.2, 1.5)),
                           color=(0.90, 0.86, 0.78, 1.0), tex=self.tex["brick"], uv_scale=(0.5, 0.5))
            # 2-tier stone/wood bleachers inside
            for tier in range(2):
                br = 11.2 + tier * 2.0
                self.queue("box", mat_trs((math.cos(ang) * br, 0.65 + tier * 1.35, math.sin(ang) * br),
                                          (0, -deg + 90, 0), (5.0, 1.25, 2.1)),
                           color=(0.76, 0.72, 0.65, 1.0), tex=self.tex["brick"], uv_scale=(1.5, 0.5))

        # Central Castle Gatehouse Tower + Academy Banner (at z = -14.2)
        self.queue("box", mat_trs((0, 6.0, -14.2), (0, 0, 0), (7.6, 12.0, 3.6)),
                   color=(0.95, 0.91, 0.83, 1.0), tex=self.tex["brick"], uv_scale=(2.4, 3.2))
        self.queue("quad", mat_trs((0, 8.2, -12.32), (0, 0, 0), (2.4, 3.6, 1.0)),
                   color=(1, 1, 1, 1), tex=self.tex["banner"], spec_str=0.1)
        # Tall conical castle spire behind gatehouse
        self.queue("cyl", mat_trs((-4.8, 9.0, -17.5), (0, 0, 0), (3.6, 18.0, 3.6)), color=(0.84, 0.80, 0.72, 1.0), tex=self.tex["brick"], uv_scale=(2, 4))
        self.queue("cone", mat_trs((-4.8, 20.5, -17.5), (0, 0, 0), (4.6, 6.0, 4.6)), color=(0.24, 0.28, 0.36, 1.0))

        # Background snow-capped stylized mountains (exact cone look from 01_00m01s!)
        for mx, mz, ms in ((-18, -32, 16), (-5, -38, 22), (14, -34, 18), (28, -26, 15), (-28, -20, 14)):
            self.queue("cone", mat_trs((mx, ms * 0.55, mz), (0, 0, 0), (ms * 1.15, ms * 1.2, ms * 1.15)), color=(0.48, 0.52, 0.62, 1.0), cast_shadow=False)
            self.queue("cone", mat_trs((mx, ms * 0.92, mz), (0, 0, 0), (ms * 0.45, ms * 0.48, ms * 0.45)), color=(0.96, 0.98, 1.0, 1.0), cast_shadow=False)

        # 4 Authentic 3-legged iron fire braziers with clustered fire spheres (exact 01_00m01s prop!)
        for tx, tz in ((-7.2, -4.5), (7.2, -4.5), (-7.2, 4.5), (7.2, 4.5)):
            for leg_i in range(3):
                la = leg_i * (2 * math.pi / 3)
                self.queue("cyl", mat_trs((tx + math.cos(la) * 0.25, 1.25, tz + math.sin(la) * 0.25),
                                          (math.sin(la) * 14, 0, -math.cos(la) * 14), (0.12, 2.6, 0.12)),
                           color=(0.14, 0.14, 0.16, 1.0))
            self.queue("cyl", mat_trs((tx, 2.55, tz), (0, 0, 0), (1.15, 0.26, 1.15)), color=(0.82, 0.26, 0.12, 1.0))
            fl_s = 0.56 + math.sin(t * 14.0 + tx) * 0.07
            self.queue("sphere", mat_trs((tx, 3.05, tz), (0, 0, 0), (fl_s, fl_s * 1.2, fl_s)),
                       color=(1.0, 0.86, 0.16, 1.0), emissive=1.45, cast_shadow=False)
            self.queue("sphere", mat_trs((tx + 0.18, 2.92, tz + 0.10), (0, 0, 0), (fl_s * 0.65, fl_s * 0.8, fl_s * 0.65)),
                       color=(1.0, 0.62, 0.10, 1.0), emissive=1.3, cast_shadow=False)

        # Fluffy 3D Roblox stylized clouds drifting gently in the sky + red pennant flags on spire!
        for cx, cy, cz, cs in ((-16 + math.sin(t * 0.08) * 2.0, 17.5, -24, 3.2),
                               (12 - math.sin(t * 0.06) * 2.0, 18.8, -26, 3.6),
                               (0 + math.cos(t * 0.05) * 2.0, 21.0, -32, 4.2)):
            for ox, oy, os in ((-0.7, 0.0, 0.72), (0.0, 0.35, 1.0), (0.75, 0.0, 0.76)):
                self.queue("sphere", mat_trs((cx + ox * cs, cy + oy * cs, cz), (0, 0, 0), (cs * os * 1.4, cs * os * 0.78, cs * os)),
                           color=(0.98, 0.99, 1.0, 1.0), unlit=True, cast_shadow=False)
        self.queue("cyl", mat_trs((-4.8, 24.4, -17.5), (0, 0, 0), (0.14, 2.6, 0.14)), color=(0.82, 0.68, 0.24, 1.0), cast_shadow=False)
        self.queue("cone", mat_trs((-3.6, 25.0, -17.5), (0, math.sin(t * 5.0) * 10, -90), (0.95, 2.2, 0.14)),
                   color=(0.88, 0.16, 0.20, 1.0), cast_shadow=False)

        # 24 Animated Cheering Crowd R6 Spectators with 8 Modern UGC Outfits, Varied Skins, Caps, Fedoras, Headphones & Scarves!
        for c in self.crowd:
            cp = "cheer" if crowd_cheer else "idle"
            self.draw_r6_character("crowd", c["pos"], yaw=c["yaw"], pose=cp, t=t + c["phase"],
                                   face=c["face"], scale=0.84, shirt_idx=c["shirt_idx"],
                                   hair_override=c["hair"], hair_style=c["hair_style"],
                                   hat=c["hat"], scarf=c["scarf"], skin_override=c["skin"])

    def build_scene_ranking_hall(self, t, after_duel=False):
        """Grand stone academy hall with stone tiles, wrought-iron chandelier, Ranking Board & stained glass."""
        self.queue("box", mat_trs((0, -0.5, 0), (0, 0, 0), (34, 1.0, 34)),
                   color=(0.86, 0.84, 0.80, 1.0), tex=self.tex["stone_tile"], uv_scale=(9, 9), spec_str=0.28, spec_pow=44.0)
        self.queue("box", mat_trs((0, 0.03, 2.0), (0, 0, 0), (4.8, 0.06, 26.0)), color=(0.76, 0.18, 0.24, 1.0), spec_str=0.06)
        self.queue("box", mat_trs((-2.2, 0.04, 2.0), (0, 0, 0), (0.24, 0.06, 26.0)), color=(0.94, 0.78, 0.22, 1.0))
        self.queue("box", mat_trs((2.2, 0.04, 2.0), (0, 0, 0), (0.24, 0.06, 26.0)), color=(0.94, 0.78, 0.22, 1.0))
        # Hanging iron chandelier with glowing candles (exact 05_05m15s hall detail!)
        self.queue("torus", mat_trs((0, 9.2, -2.5), (90, 0, 0), (9.0, 9.0, 3.0)), color=(0.16, 0.16, 0.18, 1.0))
        for k in range(6):
            a = k * (2 * math.pi / 6)
            cx, cz = math.cos(a) * 1.98, -2.5 + math.sin(a) * 1.98
            self.queue("sphere", mat_trs((cx, 9.55, cz), (0, 0, 0), (0.24, 0.34, 0.24)),
                       color=(1.0, 0.78, 0.22, 1.0), emissive=1.5, cast_shadow=False)

        # Back & side castle walls
        self.queue("box", mat_trs((0, 7.5, -8.5), (0, 0, 0), (32, 16, 1.5)),
                   color=(0.92, 0.88, 0.82, 1.0), tex=self.tex["brick"], uv_scale=(5.0, 3.0))
        for side in (-1, 1):
            self.queue("box", mat_trs((side * 12.5, 7.5, 2.0), (0, 0, 0), (1.5, 16, 28)),
                       color=(0.90, 0.86, 0.80, 1.0), tex=self.tex["brick"], uv_scale=(4.0, 3.0))
            # Tall gothic pillars + glowing stained glass windows
            for pz in (-4.5, 1.5, 7.5):
                self.queue("cyl", mat_trs((side * 8.5, 6.5, pz), (0, 0, 0), (1.5, 13.0, 1.5)), color=(0.82, 0.78, 0.72, 1.0))
                self.queue("quad", mat_trs((side * 11.6, 6.5, pz), (0, -side * 90, 0), (2.8, 6.4, 1.0)),
                           color=(1, 1, 1, 1), tex=self.tex["glass"], emissive=0.75, cast_shadow=False)

        # Giant 3D Ranking Board Wall mounted cleanly at z = -7.5
        self.queue("box", mat_trs((0, 6.2, -7.65), (0, 0, 0), (11.6, 8.8, 0.5)), color=(0.24, 0.22, 0.24, 1.0))
        board_tex = self.tex["board_after"] if after_duel else self.tex["board_before"]
        self.queue("quad", mat_trs((0, 6.2, -7.36), (0, 0, 0), (11.0, 8.25, 1.0)),
                   color=(1, 1, 1, 1), tex=board_tex, emissive=0.18, spec_str=0.25, cast_shadow=False)

        # Side academy banners
        for sx in (-7.4, 7.4):
            self.queue("quad", mat_trs((sx, 7.4, -7.6), (0, 0, 0), (2.2, 3.8, 1.0)),
                       color=(1, 1, 1, 1), tex=self.tex["banner"], cast_shadow=False)

    def build_scene_courtyard_night(self, t):
        """Moonlit academy training courtyard with tiled stone floor (like 06_09m25s_patio_dia1_golpes.png)."""
        self.queue("box", mat_trs((0, -0.5, 0), (0, 0, 0), (42, 1.0, 42)),
                   color=(0.62, 0.58, 0.54, 1.0), tex=self.tex["stone_tile"], uv_scale=(10, 10), spec_str=0.10)
        # Back & side courtyard castle walls + central stone arch & tower
        self.queue("box", mat_trs((0, 6.0, -10.0), (0, 0, 0), (42, 14.0, 1.6)),
                   color=(0.56, 0.54, 0.52, 1.0), tex=self.tex["brick"], uv_scale=(7.0, 3.0))
        for side in (-1, 1):
            self.queue("box", mat_trs((side * 16.0, 6.0, 2.0), (0, 0, 0), (1.6, 14.0, 28.0)),
                       color=(0.52, 0.50, 0.50, 1.0), tex=self.tex["brick"], uv_scale=(5.0, 3.0))
        self.queue("cyl", mat_trs((4.8, 8.0, -8.8), (0, 0, 0), (4.6, 16.0, 4.6)),
                   color=(0.64, 0.62, 0.60, 1.0), tex=self.tex["brick"], uv_scale=(2.2, 3.5))
        # Dark arched doorway
        self.queue("box", mat_trs((4.8, 2.2, -6.4), (0, 0, 0), (2.6, 4.4, 0.4)), color=(0.12, 0.12, 0.16, 1.0))

        # Green chalk tally board (|||| |||| ||||) on wooden legs (exact 06_09m25s courtyard prop!)
        self.queue("box", mat_trs((-7.4, 2.8, -5.2), (0, 24, 0), (3.6, 2.3, 0.22)), color=(0.42, 0.28, 0.16, 1.0))
        self.queue("quad", mat_trs((-7.35, 2.8, -5.06), (0, 24, 0), (3.4, 2.1, 1.0)),
                   color=(1, 1, 1, 1), tex=self.tex["tally"], cast_shadow=False)
        for lx in (-1.3, 1.3):
            self.queue("box", mat_trs((-7.4 + lx * 0.9, 1.0, -5.2 - lx * 0.4), (0, 24, 0), (0.22, 2.2, 0.22)), color=(0.42, 0.28, 0.16, 1.0))

        # Wooden training bench
        self.queue("box", mat_trs((-4.6, 1.0, -2.5), (0, 12, 0), (4.2, 0.28, 1.2)),
                   color=(0.76, 0.56, 0.38, 1.0), tex=self.tex["wood"], uv_scale=(2, 1))
        for lx in (-1.6, 1.6):
            self.queue("box", mat_trs((-4.6 + lx, 0.5, -2.5), (0, 12, 0), (0.28, 1.0, 1.0)), color=(0.45, 0.32, 0.20, 1.0))

        # Wooden Training Dummy with target rings (vibrates slightly when Kiro swings!)
        wobble = math.sin(t * 28.0) * 4.0 if ((t * 1.45) % 1.0 > 0.48 and (t * 1.45) % 1.0 < 0.66) else 0.0
        dm = mat_trs((3.45, 0.0, 0.65), (0, 0, wobble))
        self.queue("cyl", dm @ mat_trs((0, 1.5, 0), (0, 0, 0), (0.35, 3.0, 0.35)), color=(0.45, 0.30, 0.16, 1.0))
        self.queue("cyl", dm @ mat_trs((0, 2.8, 0), (0, 0, 0), (1.35, 2.1, 1.35)), color=(0.84, 0.68, 0.36, 1.0), tex=self.tex["wood"])
        self.queue("box", dm @ mat_trs((0, 3.0, 0), (0, 0, 0), (2.8, 0.32, 0.32)), color=(0.56, 0.38, 0.20, 1.0))
        self.queue("sphere", dm @ mat_trs((0, 4.25, 0), (0, 0, 0), (1.1, 1.1, 1.1)), color=(0.90, 0.86, 0.78, 1.0))

        # 2 Warm glowing courtyard lanterns
        for lx, lz in ((-6.8, -6.2), (0.8, -7.2)):
            self.queue("cyl", mat_trs((lx, 2.8, lz), (0, 0, 0), (0.22, 5.6, 0.22)), color=(0.16, 0.16, 0.20, 1.0))
            self.queue("box", mat_trs((lx, 5.8, lz), (0, 0, 0), (0.72, 0.96, 0.72)),
                       color=(1.0, 0.88, 0.40, 1.0), emissive=1.5, cast_shadow=False)

    def build_scene_dining_hall(self, t):
        """Castle dining hall with stone tile floor, soapy slab, 3D soap bubbles, stained glass & fireplace (like 08_15m22s)."""
        self.queue("box", mat_trs((0, -0.5, 0), (0, 0, 0), (34, 1.0, 34)),
                   color=(0.82, 0.78, 0.74, 1.0), tex=self.tex["stone_tile"], uv_scale=(9, 9), spec_str=0.16)
        # Back & side stone walls + glowing stained glass windows (fully enclosed hall!)
        self.queue("box", mat_trs((0, 7.0, -9.5), (0, 0, 0), (34, 15, 1.5)),
                   color=(0.84, 0.80, 0.74, 1.0), tex=self.tex["brick"], uv_scale=(5.0, 2.8))
        for side in (-1, 1):
            self.queue("box", mat_trs((side * 13.0, 7.0, 2.0), (0, 0, 0), (1.5, 15, 28)),
                       color=(0.80, 0.76, 0.70, 1.0), tex=self.tex["brick"], uv_scale=(4.0, 2.8))
        for wx in (-7.2, 0.0, 7.2):
            self.queue("quad", mat_trs((wx, 7.6, -8.65), (0, 0, 0), (2.6, 5.4, 1.0)),
                       color=(1, 1, 1, 1), tex=self.tex["glass"], emissive=0.72, cast_shadow=False)

        # Cozy glowing stone fireplace on right back wall
        self.queue("box", mat_trs((9.2, 3.2, -8.2), (0, 0, 0), (4.2, 6.4, 1.8)), color=(0.54, 0.52, 0.50, 1.0), tex=self.tex["brick"])
        self.queue("box", mat_trs((9.2, 1.5, -7.25), (0, 0, 0), (2.4, 2.4, 0.4)), color=(0.10, 0.06, 0.05, 1.0))
        fl = 1.0 + math.sin(t * 13.0) * 0.12
        self.queue("sphere", mat_trs((9.2, 1.1, -7.1), (0, 0, 0), (1.4 * fl, 1.1 * fl, 0.8)),
                   color=(1.0, 0.54, 0.12, 1.0), emissive=1.7, cast_shadow=False)

        # Long wooden dining tables & benches along left & right sides
        for sx in (-6.8, 6.8):
            self.queue("box", mat_trs((sx, 1.65, 0.5), (0, 0, 0), (2.4, 0.25, 12.0)),
                       color=(0.64, 0.44, 0.28, 1.0), tex=self.tex["wood"], uv_scale=(1, 4))
            self.queue("box", mat_trs((sx - (1.8 if sx > 0 else -1.8), 0.95, 0.5), (0, 0, 0), (0.85, 0.20, 12.0)),
                       color=(0.56, 0.38, 0.22, 1.0), tex=self.tex["wood"], uv_scale=(1, 4))

        # Glossy wet SOAPY FLOOR slab down the center!
        self.queue("box", mat_trs((0, 0.04, 0.8), (0, 0, 0), (6.2, 0.08, 14.0)),
                   color=(0.36, 0.44, 0.54, 1.0), spec_str=0.90, spec_pow=64.0)
        # 14 Cute 3D white half-sphere soap bubbles on the wet floor!
        bubble_coords = [
            (-2.1, -2.2, 0.45), (1.8, -1.5, 0.38), (-1.4, 0.4, 0.52), (2.2, 1.1, 0.42),
            (-2.3, 2.4, 0.48), (1.3, 3.0, 0.55), (-0.8, 3.8, 0.35), (0.9, -2.8, 0.46),
            (-1.9, 1.2, 0.32), (2.4, -0.3, 0.50), (0.2, 2.2, 0.38), (-0.4, -1.6, 0.40),
        ]
        for bx, bz, br in bubble_coords:
            self.queue("sphere", mat_trs((bx, 0.06, bz), (0, 0, 0), (br * 1.4, br * 0.72, br * 1.4)),
                       color=(0.94, 0.97, 1.0, 1.0), spec_str=0.65, cast_shadow=False)

        # Wooden bucket filled with white soap foam next to puddle
        self.queue("cyl", mat_trs((3.1, 0.72, -1.6), (0, 0, 0), (1.15, 1.35, 1.15)), color=(0.56, 0.38, 0.22, 1.0), tex=self.tex["wood"])
        for fx, fz in ((-0.2, -0.1), (0.22, 0.12), (0.0, -0.22), (0.05, 0.18)):
            self.queue("sphere", mat_trs((3.1 + fx, 1.38, -1.6 + fz), (0, 0, 0), (0.52, 0.45, 0.52)), color=(0.96, 0.98, 1.0, 1.0))

    # -----------------------------------------------------------------------
    # FULL FRAME GPU RENDER PASSES
    # -----------------------------------------------------------------------
    def render_frame(self, cam_pos, cam_target, fov=44.0, focus_dist=10.0, dof_str=0.65,
                     night=False, point_lights=None, flash=0.0, overlays=None,
                     cam_roll=0.0, desat=0.0, vig_extra=0.0, frost_tint=0.0):
        near, far = 0.25, 120.0
        up_vec = (math.sin(math.radians(cam_roll)), math.cos(math.radians(cam_roll)), 0.0) if abs(cam_roll) > 0.01 else (0.0, 1.0, 0.0)
        vp = mat_persp(fov, self.W / self.H, near, far) @ mat_lookat(cam_pos, cam_target, up=up_vec)

        if not night:
            sun_dir = np.array([0.48, 0.82, 0.55], dtype=np.float32)
            sun_dir /= np.linalg.norm(sun_dir)
            sun_col = (1.16, 1.08, 0.95)
            sky_amb = (0.34, 0.44, 0.62)
            gnd_amb = (0.24, 0.20, 0.16)
            fog_col = (0.64, 0.82, 0.98)
            fog_den = 0.011
            sky_tex = self.tex["sky_day"]
        else:
            sun_dir = np.array([-0.38, 0.78, 0.48], dtype=np.float32)
            sun_dir /= np.linalg.norm(sun_dir)
            sun_col = (0.36, 0.44, 0.68)
            sky_amb = (0.16, 0.20, 0.36)
            gnd_amb = (0.12, 0.11, 0.14)
            fog_col = (0.09, 0.12, 0.24)
            fog_den = 0.019
            sky_tex = self.tex["sky_night"]

        # Light view-projection for directional shadow map
        light_pos = sun_dir * 28.0
        light_vp = mat_ortho(-20, 20, -20, 20, 1.0, 65.0) @ mat_lookat(light_pos, (0, 2.0, 0))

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

        # 2a. Skybox backdrop
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        sky_tex.use(0)
        self.prog_sky["u_sky"].value = 0
        cdir = np.array(cam_target) - np.array(cam_pos)
        self.prog_sky["u_yaw"].value = math.atan2(cdir[0], cdir[2]) / (2 * math.pi)
        self.prog_sky["u_pitch"].value = cdir[1] / (np.linalg.norm(cdir) + 1e-6)
        self.vao_sky.render()

        # 2b. Opaque 3D objects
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

        pts = point_lights or []
        pt_pos = [(0.0, 0.0, 0.0)] * 3
        pt_col = [(0.0, 0.0, 0.0)] * 3
        pt_rad = [0.0, 0.0, 0.0]
        for i, pl in enumerate(pts[:3]):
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

        # 2c. Alpha-blended 3D objects (sorted back-to-front by distance from camera; NO depth writes!)
        if self.draw_queue_alpha:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.fbo_scene.depth_mask = False
            cp = np.array(cam_pos, dtype=np.float32)
            self.draw_queue_alpha.sort(
                key=lambda it: float(np.sum((it[1][:3, 3] - cp) ** 2)),
                reverse=True,
            )
            _draw_list(self.draw_queue_alpha)
            self.fbo_scene.depth_mask = True

        self.draw_queue_opaque.clear()
        self.draw_queue_alpha.clear()

        # --- PASS 3: BLOOM BRIGHT EXTRACT + SEPARABLE GAUSSIAN BLUR ---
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

        # --- PASS 4: DEPTH OF FIELD + BLOOM + FILMIC TONE MAP -> FINAL COMP FBO ---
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

        # --- PASS 5: 2D HUD & KINETIC SUBTITLE OVERLAYS (RAZOR SHARP!) ---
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

        # --- PASS 6: VERTICAL UV FLIP INTO READOUT FBO (ZERO CPU FLIP!) ---
        self.fbo_read.use()
        self.ctx.viewport = (0, 0, self.W, self.H)
        self.comp_tex.use(0)
        self.prog_flip["u_img"].value = 0
        self.vao_flip.render()

    def read_rgb_bytes(self):
        return self.fbo_read.read(components=3)

    def save_png(self, path):
        raw = self.read_rgb_bytes()
        img = Image.frombytes("RGB", (self.W, self.H), raw)
        img.save(path)


# ---------------------------------------------------------------------------
# STORYBOARD DIRECTOR (MAPS EXACT AUDIO TIMELINE TO 3D SHOTS, POSES & HUDS!)
# ---------------------------------------------------------------------------
def build_director_frame(eng: Roblox3DEngine, t: float, align: dict):
    """Evaluate exact 3D scene, camera, Moon Animator R6 talking poses, real audio lip-sync, VFX & HUDs at time t."""
    lmap = {lt["id"]: lt for lt in align["lines"]}
    words = align["words"]

    # Lazily load real voice_master.wav lip-sync analyzer once per engine session
    if not hasattr(eng, "lipsync") or eng.lipsync is None:
        wav_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio", "voice_master.wav")
        eng.lipsync = VoiceLipSync(wav_p, align)

    # Real audio-driven Spanish syllable lip-sync + speech onset accents per speaker!
    k_vis, k_en, k_acc, _ = eng.lipsync.query(t, "kiro")
    s_vis, s_en, s_acc, _ = eng.lipsync.query(t, "sora")
    t_vis, t_en, t_acc, _ = eng.lipsync.query(t, "tomi")

    # Active spoken word for kinetic 1-word centered subtitle
    active_word = None
    for w in words:
        if w["start"] - 0.02 <= t <= w["end"] + 0.08:
            active_word = w
            break

    # Exact beat timestamps from alignment.json
    t_L01, t_L02 = lmap["L01"]["start"], lmap["L02"]["start"]
    t_L03, t_L04 = lmap["L03"]["start"], lmap["L04"]["start"]
    t_L05, t_L06 = lmap["L05"]["start"], lmap["L06"]["start"]
    t_L07, t_L08 = lmap["L07"]["start"], lmap["L08"]["start"]
    t_L09, t_L10 = lmap["L09"]["start"], lmap["L10"]["start"]
    t_L11, t_L12 = lmap["L11"]["start"], lmap["L12"]["start"]
    t_L13, t_L14 = lmap["L13"]["start"], lmap["L14"]["start"]
    t_L15, t_L16 = lmap["L15"]["start"], lmap["L16"]["start"]
    t_L17, t_L18 = lmap["L17"]["start"], lmap["L18"]["start"]
    t_L19, t_L20 = lmap["L19"]["start"], lmap["L20"]["start"]
    t_L21, t_L22, t_L23 = lmap["L21"]["start"], lmap["L22"]["start"], lmap["L23"]["start"]

    overlays = []
    flash = 0.0
    desat = 0.0
    vig_extra = 0.0
    frost_tint = 0.0
    cam_roll = 0.0
    night = False
    pt_lights = []
    cam_pos = (0, 5, 14)
    cam_tgt = (0, 3, 0)
    fov = 44.0
    focus_dist = 12.0
    dof_str = 0.65

    def _face_pop(dt_since: float, dur: float = 0.18) -> float:
        return (1.0 - dt_since / dur) if (0.0 <= dt_since <= dur) else 0.0

    def _pop_sc(dt_in: float, dur: float = 0.18) -> float:
        if dt_in < 0.0:
            return 0.0
        if dt_in >= dur:
            return 1.0
        u = dt_in / dur
        if u < 0.65:
            return lerp(0.25, 1.16, ease_out_cubic(u / 0.65))
        return lerp(1.16, 1.0, (u - 0.65) / 0.35)

    # =========================================================================
    # ACT 0: HOOK (0.0 -> L03) — HIGH-RETENTION VS BANNER + FAST ARENA CUTS!
    # =========================================================================
    if t < t_L03:
        eng.build_scene_arena(t, freeze=0.0, crowd_cheer=True)
        pt_lights = [((-2.5, 3.5, 0.5), (1.0, 0.75, 0.25), 9.0),
                     ((2.5, 3.5, 0.5), (0.35, 0.85, 1.0), 9.0)]
        # Shot 1a: Wide epic arena standoff — PURE silent physical acting + '#300 KIRO VS #1 SORA' Hook Banner!
        t_hook_cut = t_L01 + 2.35
        if t < t_hook_cut:
            p = ease_out_cubic(t / t_hook_cut)
            cam_pos = lerp3((0.0, 5.2, 13.8), (-0.3, 4.7, 11.6), p)
            cam_tgt = (0.0, 3.2, 0.0)
            focus_dist = lerp(13.8, 11.6, p)
            eng.draw_r6_character("kiro_duel", (-2.6, 0.28, 0.2), yaw=52, pose="combat", t=t,
                                  face="kiro_smug", weapon="wood_sword", aura="gold")
            eng.draw_r6_character("sora", (2.6, 0.28, -0.2), yaw=-52, pose="combat", t=t,
                                  face="sora_cold", weapon="ice_sword", aura="ice")
            vs_sc = _pop_sc(t - 0.25, 0.22)
            if vs_sc > 0.01:
                overlays.append((eng.tex["vs_banner"], 0.0, 0.80, 0.44 * vs_sc, 0.115 * vs_sc, min(1.0, (t - 0.25) * 6.0)))
        # Shot 1b: Tight expressive 3/4 shot on Kiro (VOICE-OVER -> NO mouth-flap! Snaps smug -> cheeky `-w-` on "y le gané"!)
        elif t < t_L02:
            dt = t - t_hook_cut
            p = ease_out_cubic(dt / max(0.1, t_L02 - t_hook_cut))
            # Punchy whip-in zoom when he snaps to cheeky cat smirk!
            z_push = 0.75 * ease_out_cubic(max(0.0, (dt - 0.85) / 0.28))
            cam_pos = lerp3((1.6, 4.6, 7.6), (0.8, 4.5, 6.2 - z_push), p)
            cam_tgt = (-2.2, 4.0, 0.2)
            focus_dist = 7.2
            dof_str = 0.80
            cam_roll = -2.2 * ease_out_cubic(max(0.0, (dt - 0.85) / 0.22))
            kp = build_talking_pose("kiro_hook_win", dt, t, 0.0, 0.0)
            k_f = "kiro_cat_smug" if dt >= 0.85 else "kiro_smug"
            eng.draw_r6_character("kiro_duel", (-2.4, 0.28, 0.2), yaw=38, pose_dict=kp, t=t,
                                  face=k_f, face_pop=_face_pop(dt - 0.85), weapon="wood_sword", aura="gold")
            eng.draw_r6_character("sora", (2.6, 0.28, -0.4), yaw=-68, pose="combat", t=t,
                                  face="sora_cold", weapon="ice_sword", aura="ice")
            overlays.append((eng.tex["vs_banner"], 0.0, 0.82, 0.36, 0.095, 0.92))
        # Shot 2a: Heroic low-angle push-in on upgraded Rank-S Sora (cape, tiara, silver pauldrons!)
        elif t < t_L02 + 1.8:
            dt = t - t_L02
            p = ease_out_cubic(dt / 1.8)
            cam_pos = lerp3((2.4, 3.6, 7.4), (2.2, 3.9, 5.9), p)
            cam_tgt = (2.2, 4.0, -0.2)
            focus_dist = lerp(7.4, 5.9, p)
            dof_str = 0.84
            frost_tint = 0.12 * p
            eng.draw_r6_character("kiro_duel", (-3.2, 0.28, 0.2), yaw=58, pose="combat", t=t, face="kiro_awkward", weapon="wood_sword")
            eng.draw_r6_character("sora", (2.2, 0.28, -0.2), yaw=-12, pose="idle", t=t,
                                  face="sora_smirk" if dt >= 0.85 else "sora_cold",
                                  face_pop=_face_pop(dt - 0.85), weapon="ice_sword", aura="ice")
        # Shot 2b: Clash shot with HUD Timer 0:04 -> 0:10 ("Nadie aguanta diez segundos")
        else:
            p = ease_out_cubic((t - (t_L02 + 1.8)) / max(0.1, t_L03 - (t_L02 + 1.8)))
            cam_pos = lerp3((-0.4, 4.6, 11.4), (0.2, 4.4, 10.0), p)
            cam_tgt = (0.0, 3.3, 0.0)
            focus_dist = 10.4
            cam_roll = 1.8 * p
            eng.draw_r6_character("kiro_duel", (-2.2, 0.28, 0.0), yaw=54, pose="combat", t=t,
                                  face="kiro_fierce", weapon="wood_sword", aura="gold")
            eng.draw_r6_character("sora", (2.2, 0.28, 0.0), yaw=-54, pose="combat", t=t,
                                  face="sora_angry", weapon="ice_sword", aura="ice")
            sec = min(10, 4 + int(p * 7))
            tm_tex = eng.get_hud_tex("timer", f"0:{sec:02d}", sec >= 10)
            overlays.append((tm_tex, 0.0, 0.82, 0.145, 0.105, 1.0))

    # =========================================================================
    # ACT 1: RANKING HALL & CHALLENGE (L03 -> L07)
    # =========================================================================
    elif t < t_L07:
        eng.build_scene_ranking_hall(t, after_duel=False)
        pt_lights = [((0.0, 7.2, -4.5), (1.0, 0.86, 0.52), 16.0),
                     ((-6.0, 6.0, 1.0), (0.95, 0.72, 0.42), 14.0)]
        # Shot 3: Ranking board 300 KIRO — VOICE-OVER silent comic acting: proud smug -> GLOOM soul_deadpan -> awkward slump!
        if t < t_L04:
            dt = t - t_L03
            p = ease_out_cubic(dt / max(0.1, t_L04 - t_L03))
            gloom_on = (dt >= 1.05)
            g_fade = ease_out_cubic(min(1.0, (dt - 1.05) / 0.22)) if gloom_on else 0.0
            cam_pos = lerp3((-2.4, 4.4, 6.2), (-1.6, 4.4, 4.4), p)
            cam_tgt = (-0.8, 4.2, -6.5)
            focus_dist = lerp(9.5, 7.6, p)
            desat = 0.42 * g_fade
            vig_extra = 0.34 * g_fade
            kp = build_talking_pose("kiro_intro_rank300", dt, t, 0.0, 0.0)
            k_f = "kiro_smug" if dt < 1.05 else ("kiro_soul_deadpan" if dt < 2.15 else "kiro_awkward")
            f_pop = max(_face_pop(dt - 1.05), _face_pop(dt - 2.15))
            eng.draw_r6_character("kiro_train", (-2.6, 0.05, -2.5), yaw=22, pose_dict=kp, t=t,
                                  face=k_f, face_pop=f_pop)
            eng.draw_r6_character("tomi", (-5.4, 0.05, -2.8), yaw=32, pose="idle", t=t, face="tomi_happy")
            eng.draw_r6_character("sora", (3.8, 0.05, -1.8), yaw=-32, pose="idle", t=t, face="sora_cold", weapon="ice_sword")
            if g_fade > 0.02:
                overlays.append((eng.tex["gloom_lines"], 0.0, 0.0, 1.0, 1.0, 0.72 * g_fade))
        # Shot 4: Framing 1 · SORA · S & Kiro lunging into bold challenge point (VOICE-OVER silent acting + Tomi '? !' pop!)
        elif t < t_L05:
            dt = t - t_L04
            p = ease_out_cubic(dt / max(0.1, t_L05 - t_L04))
            cam_pos = lerp3((-0.4, 4.8, 5.6), (-1.0, 4.6, 4.2), p)
            cam_tgt = lerp3((-0.4, 5.4, -5.5), (-1.4, 4.4, -3.5), p)
            focus_dist = 7.4
            cam_roll = -2.0 * ease_out_cubic(min(1.0, dt / 0.35))
            kp = build_talking_pose("kiro_challenge_point", dt, t, 0.0, 0.0)
            eng.draw_r6_character("kiro_train", (-2.5, 0.05, -2.5), yaw=44, pose_dict=kp, t=t,
                                  face="kiro_fierce", face_pop=_face_pop(dt))
            eng.draw_r6_character("sora", (3.2, 0.05, -2.2), yaw=-48, pose="idle", t=t, face="sora_cold", weapon="ice_sword")
            eng.draw_r6_character("tomi", (-5.2, 0.05, -3.2), yaw=34, pose="shock_recoil", t=t, face="tomi_panic")
            qm_sc = _pop_sc(dt - 0.35, 0.18)
            if qm_sc > 0.01:
                overlays.append((eng.tex["pop_qm"], -0.68, 0.42, 0.11 * qm_sc, 0.14 * qm_sc, 1.0))
        # Shot 5: DIRECT DIALOGUE close-up on Sora speaking coldly ("¿Tú? No duras ni cinco segundos.") — REAL LIP-SYNC!
        elif t < t_L06:
            dt = t - t_L05
            p = ease_out_cubic(dt / max(0.1, t_L06 - t_L05))
            cam_pos = lerp3((0.2, 4.6, 3.6), (0.8, 4.5, 2.7), p)
            cam_tgt = (2.8, 4.2, -2.2)
            focus_dist = 5.6
            dof_str = 0.84
            frost_tint = 0.10
            kp = build_talking_pose("listen_awkward", dt, t, 0.0, 0.0)
            sp = build_talking_pose("sora_cold_dismiss", dt, t, s_en, s_acc)
            eng.draw_r6_character("kiro_train", (-2.8, 0.05, -2.5), yaw=58, pose_dict=kp, t=t,
                                  face="kiro_manga_shock" if dt >= 0.72 else "kiro_awkward",
                                  face_pop=_face_pop(dt - 0.72))
            eng.draw_r6_character("sora", (2.8, 0.05, -2.2), yaw=-32, pose_dict=sp, t=t,
                                  face="sora_smirk" if dt >= 0.85 else "sora_cold",
                                  face_pop=_face_pop(dt - 0.85), weapon="ice_sword", aura="ice", viseme=s_vis)
        # Shot 6: Kiro inspecting tiny wooden sword (VOICE-OVER silent comedy: whip-zoom + soul_deadpan gloom!)
        else:
            dt = t - t_L06
            p = ease_out_cubic(dt / max(0.1, t_L07 - t_L06))
            snap = ease_out_cubic(max(0.0, (dt - 0.95) / 0.20))
            cam_pos = lerp3((-0.2, 4.5, 4.3), (-0.9, 4.4, 3.1 - snap * 0.45), p)
            cam_tgt = (-2.4, 4.0, -2.5)
            focus_dist = 6.0
            dof_str = 0.82
            desat = 0.36 * snap
            vig_extra = 0.28 * snap
            kp = build_talking_pose("kiro_inspect_wood_sword", dt, t, 0.0, 0.0)
            eng.draw_r6_character("kiro_train", (-2.4, 0.05, -2.5), yaw=32, pose_dict=kp, t=t,
                                  face="kiro_soul_deadpan" if dt >= 0.95 else "kiro_awkward",
                                  face_pop=_face_pop(dt - 0.95), weapon="wood_sword")
            eng.draw_r6_character("tomi", (-5.0, 0.05, -3.4), yaw=38, pose="idle", t=t, face="tomi_worried")
            if snap > 0.02:
                overlays.append((eng.tex["gloom_lines"], 0.0, 0.0, 1.0, 1.0, 0.55 * snap))

    # =========================================================================
    # ACT 2: NIGHT TRAINING COURTYARD (L07 -> L11) — HUD DÍA 1/2 + EUREKA BULB!
    # =========================================================================
    elif t < t_L11:
        night = True
        eng.build_scene_courtyard_night(t)
        pt_lights = [((-6.8, 5.5, -5.8), (1.0, 0.76, 0.34), 17.0),
                     ((0.8, 5.5, -6.8), (1.0, 0.76, 0.34), 17.0)]
        # Shot 7: Mentor (upgraded mustache/overalls!) teaching + Kiro swinging (fierce -> deadpan boredom on "el golpe más aburrido"!)
        if t < t_L08:
            dt = t - t_L07
            p = ease_out_cubic(dt / max(0.1, t_L08 - t_L07))
            cam_pos = lerp3((-2.4, 4.6, 10.6), (-0.8, 4.4, 9.0), p)
            cam_tgt = (-0.2, 3.3, 0.0)
            focus_dist = 9.6
            k_f = "kiro_deadpan" if (1.65 <= dt <= 3.35) else "kiro_fierce"
            f_pop = max(_face_pop(dt - 1.65), _face_pop(dt - 3.35))
            eng.draw_r6_character("kiro_train", (-0.6, 0.0, 0.2), yaw=48, pose="sword_train", t=t,
                                  face=k_f, face_pop=f_pop, weapon="wood_sword")
            eng.draw_r6_character("mentor", (-4.4, 0.0, -1.0), yaw=14, pose="idle", t=t,
                                  face="mentor_ugc", weapon="broom")
            hits = max(1, int(p * 120))
            d_sc = _pop_sc(dt, 0.20)
            overlays.append((eng.get_hud_tex("day", "DÍA 1"), -0.78, 0.78, 0.165 * d_sc, 0.145 * d_sc, 1.0))
            overlays.append((eng.get_hud_tex("counter", "GOLPES", str(hits)), 0.79, 0.78, 0.155, 0.145, 1.0))
        # Shot 8: Medium close-up exhausted Kiro (micro-bob panting exhaustion acting!)
        elif t < t_L09:
            dt = t - t_L08
            p = ease_out_cubic(dt / max(0.1, t_L09 - t_L08))
            cam_pos = lerp3((2.2, 4.5, 7.6), (1.4, 4.3, 6.2), p)
            cam_tgt = (-0.6, 3.8, 0.2)
            focus_dist = 7.0
            dof_str = 0.78
            eng.draw_r6_character("kiro_train", (-0.5, 0.0, 0.2), yaw=36, pose="sword_train", t=t,
                                  face="kiro_tired", weapon="wood_sword")
            eng.draw_r6_character("tomi", (-3.8, 0.0, 0.8), yaw=52, pose="idle", t=t, face="tomi_worried")
            hits = 120 + int(p * 380)
            d_sc = _pop_sc(dt, 0.20)
            overlays.append((eng.get_hud_tex("day", "DÍA 2"), -0.78, 0.78, 0.165 * d_sc, 0.145 * d_sc, 1.0))
            overlays.append((eng.get_hud_tex("counter", "GOLPES", str(hits)), 0.79, 0.78, 0.155, 0.145, 1.0))
        # Shot 9: DIRECT DIALOGUE — Tomi shouting warning ("¡Kiro, eso no sirve!...") — REAL LIP-SYNC + comic '?!' burst!
        elif t < t_L10:
            dt = t - t_L09
            p = ease_out_cubic(dt / max(0.1, t_L10 - t_L09))
            cam_pos = lerp3((-1.2, 4.4, 7.2), (-1.8, 4.3, 5.9), p)
            cam_tgt = (-3.2, 4.0, 0.9)
            focus_dist = 5.8
            dof_str = 0.82
            kp = build_talking_pose("listen_casual", dt, t, 0.0, 0.0)
            tp_d = build_talking_pose("tomi_panic_warn", dt, t, t_en, t_acc)
            t_f = "tomi_worried" if (1.20 <= dt <= 2.05) else "tomi_panic"
            eng.draw_r6_character("kiro_train", (0.2, 0.0, 0.2), yaw=-48, pose_dict=kp, t=t,
                                  face="kiro_smug_side" if dt >= 2.00 else "kiro_deadpan",
                                  face_pop=_face_pop(dt - 2.00), weapon="wood_sword")
            eng.draw_r6_character("tomi", (-3.2, 0.0, 1.0), yaw=32, pose_dict=tp_d, t=t,
                                  face=t_f, viseme=t_vis)
            qm_sc = _pop_sc(dt - 0.12, 0.18)
            if qm_sc > 0.01 and dt < 1.35:
                overlays.append((eng.tex["pop_qm"], -0.45, 0.56, 0.115 * qm_sc, 0.145 * qm_sc, 1.0))
        # Shot 10: VOICE-OVER EUREKA! NO mouth-flap! Glowing golden LIGHTBULB pops above Kiro + star eyes -> sly `-w-`!
        else:
            dt = t - t_L10
            p = ease_out_cubic(dt / max(0.1, t_L11 - t_L10))
            cam_pos = lerp3((-1.6, 4.4, 6.8), (-1.2, 4.4, 5.4), p)
            cam_tgt = (-0.2, 4.1, 0.2)
            focus_dist = 5.6
            dof_str = 0.82
            kp = build_talking_pose("kiro_eureka_explain", dt, t, 0.0, 0.0)
            k_f = "kiro_eureka" if dt < 1.15 else "kiro_cat_smug"
            f_pop = max(_face_pop(dt), _face_pop(dt - 1.15))
            eng.draw_r6_character("kiro_train", (-0.2, 0.0, 0.2), yaw=-26, pose_dict=kp, t=t,
                                  face=k_f, face_pop=f_pop, weapon="wood_sword")
            eng.draw_r6_character("tomi", (-3.8, 0.0, 0.8), yaw=52, pose="idle", t=t, face="tomi_panic")
            # Glowing golden cartoon lightbulb popping cleanly above Kiro's Fedora on "Ahí lo entendí!"
            if dt < 1.45:
                b_sc = _pop_sc(dt - 0.06, 0.20)
                b_fade = min(1.0, max(0.0, (1.45 - dt) / 0.25))
                if b_sc > 0.01:
                    by = 0.73 + math.sin(dt * 10.0) * 0.02
                    overlays.append((eng.tex["eureka_bulb"], 0.28, by, 0.105 * b_sc, 0.188 * b_sc, b_fade))

    # =========================================================================
    # ACT 3: SOAPY DINING HALL COMEDY (L11 -> L13) — WET SOCKS + SLIP + 101 OK!
    # =========================================================================
    elif t < t_L13:
        eng.build_scene_dining_hall(t)
        pt_lights = [((8.2, 2.4, -6.5), (1.0, 0.56, 0.18), 16.0),
                     ((0.0, 6.0, 1.0), (0.92, 0.86, 0.78), 16.0)]
        # Shot 11a: Dining hall wide ("Día tres... jabón...") — pure physical acting!
        if t < t_L11 + 2.2:
            dt = t - t_L11
            p = ease_out_cubic(dt / 2.2)
            cam_pos = lerp3((-3.6, 4.2, 8.6), (-1.8, 3.8, 7.2), p)
            cam_tgt = (-0.3, 2.9, 0.4)
            focus_dist = 7.4
            eng.draw_r6_character("kiro_train", (0.2, 0.08, 0.6), yaw=12, pose="combat", t=t,
                                  face="kiro_fierce", weapon="wood_sword", wet_socks=True)
            eng.draw_r6_character("tomi", (-3.4, 0.04, -0.5), yaw=42, pose="idle", t=t, face="tomi_happy")
            d_sc = _pop_sc(dt, 0.20)
            overlays.append((eng.get_hud_tex("day", "DÍA 3"), -0.78, 0.78, 0.165 * d_sc, 0.145 * d_sc, 1.0))
        # Shot 11b: Low-angle punchy close-up on Kiro's wet blue socks splashing on soapy slab!
        elif t < t_L12:
            p = ease_out_cubic((t - (t_L11 + 2.2)) / max(0.1, t_L12 - (t_L11 + 2.2)))
            cam_pos = lerp3((-2.4, 1.5, 4.4), (-1.5, 1.25, 3.3), p)
            cam_tgt = (0.0, 0.85, 0.6)
            focus_dist = 3.4
            dof_str = 0.76
            cam_roll = -2.5 * p
            eng.draw_r6_character("kiro_train", (0.0, 0.08, 0.6), yaw=18, pose="idle", t=t,
                                  face="kiro_cat_smug", weapon="wood_sword", wet_socks=True)
            overlays.append((eng.get_hud_tex("day", "DÍA 3"), -0.78, 0.78, 0.165, 0.145, 1.0))
        # Shot 12a: Comic SLIP & FALL ("Me caí cien veces...") — jittering manga shock + Tomi cheering!
        elif t < t_L12 + 1.55:
            dt = t - t_L12
            cam_pos = (-2.1, 4.1, 8.6)
            cam_tgt = (-0.6, 2.4, 0.1)
            focus_dist = 8.2
            cam_roll = 3.2 * ease_out_cubic(min(1.0, dt / 0.30))
            eng.draw_r6_character("kiro_train", (0.35, 0.08, 0.65), yaw=12, pose="slip_fall", t=dt,
                                  face="kiro_manga_shock", face_pop=_face_pop(dt), weapon="wood_sword", wet_socks=True)
            eng.draw_r6_character("tomi", (-3.1, 0.04, -1.2), yaw=34, pose="cheer", t=t, face="tomi_cheer")
            overlays.append((eng.get_hud_tex("day", "DÍA 3"), -0.78, 0.78, 0.165, 0.145, 1.0))
            overlays.append((eng.get_hud_tex("counter", "CAÍDAS", "100"), 0.79, 0.78, 0.155, 0.145, 1.0))
        # Shot 12b: Standing proud & steady with joyful `^ ^` + '101 OK!' victory stamp!
        else:
            dt = t - (t_L12 + 1.55)
            p = ease_out_cubic(dt / max(0.1, t_L13 - (t_L12 + 1.55)))
            cam_pos = lerp3((-2.1, 4.3, 7.3), (-1.4, 4.3, 6.0), p)
            cam_tgt = (0.0, 3.85, 0.6)
            focus_dist = 6.4
            eng.draw_r6_character("kiro_train", (0.0, 0.08, 0.6), yaw=-16, pose="idle", t=t,
                                  face="kiro_happy_squint", face_pop=_face_pop(dt), weapon="wood_sword", wet_socks=True, aura="gold")
            overlays.append((eng.get_hud_tex("day", "DÍA 3"), -0.78, 0.78, 0.165, 0.145, 1.0))
            overlays.append((eng.get_hud_tex("counter", "INTENTO", "101"), 0.79, 0.78, 0.155, 0.145, 1.0))
            v_sc = _pop_sc(dt - 0.15, 0.20)
            if v_sc > 0.01:
                overlays.append((eng.tex["pop_101"], 0.50, 0.34, 0.15 * v_sc, 0.16 * v_sc, 1.0))

    # =========================================================================
    # ACT 4: FINAL DUEL CLIMAX IN ARENA (L13 -> L20) — INVIERNO FROST + SHATTER!
    # =========================================================================
    elif t < t_L20:
        freeze = 0.0
        if t >= t_L14 + 0.15:
            freeze = min(1.0, (t - (t_L14 + 0.15)) / 0.85)
        t_shatter = t_L19 + 1.25
        badge_intact = (t < t_shatter)
        eng.build_scene_arena(t, freeze=freeze, crowd_cheer=(t < t_L15 or t >= t_shatter))
        pt_lights = [((-2.0, 3.4, 0.0), (1.0, 0.78, 0.28), 10.0),
                     ((2.0, 3.4, 0.0), (0.38, 0.90, 1.0), 12.0)]

        # Crystalline ice frost screen-edge border + cold color grade active throughout frozen domain (dissolves on shatter!)
        if freeze > 0.05:
            frost_fade = freeze * (1.0 if badge_intact else max(0.0, 1.0 - (t - t_shatter) / 0.45))
            if frost_fade > 0.02:
                frost_tint = 0.22 * frost_fade
                overlays.append((eng.tex["frost_vig"], 0.0, 0.0, 1.0, 1.0, 0.85 * frost_fade))

        # White flash + dramatic anime speedlines on "Invierno." freeze & crystal badge shatter!
        if abs(t - (t_L14 + 0.25)) < 0.24:
            f_a = 1.0 - abs(t - (t_L14 + 0.25)) / 0.24
            flash = 0.56 * f_a
            overlays.append((eng.tex["speedlines"], 0.0, 0.0, 1.0, 1.0, 0.62 * f_a))
        if abs(t - t_shatter) < 0.30:
            f_a = 1.0 - abs(t - t_shatter) / 0.30
            flash = 0.72 * f_a
            overlays.append((eng.tex["speedlines"], 0.0, 0.0, 1.0, 1.0, 0.72 * f_a))

        # Shot 13: Dramatic wide stadium showdown ("Llegó el duelo...")
        if t < t_L14:
            p = ease_out_cubic((t - t_L13) / max(0.1, t_L14 - t_L13))
            cam_pos = lerp3((0.0, 6.2, 14.5), (0.0, 4.7, 11.2), p)
            cam_tgt = (0.0, 3.2, 0.0)
            focus_dist = lerp(14.0, 11.2, p)
            eng.draw_r6_character("kiro_duel", (-2.6, 0.28, 0.0), yaw=56, pose="combat", t=t,
                                  face="kiro_fierce", weapon="wood_sword", wet_socks=True)
            eng.draw_r6_character("sora", (2.6, 0.28, 0.0), yaw=-56, pose="combat", t=t,
                                  face="sora_cold", weapon="ice_sword", aura="ice")
            overlays.append((eng.get_hud_tex("timer", "0:03", False), 0.0, 0.82, 0.145, 0.105, 1.0))

        # Shot 14: DIRECT DIALOGUE — Tight dramatic shot on Sora casting "Invierno." (Dutch tilt + lip-sync!)
        elif t < t_L15:
            dt = t - t_L14
            cam_pos = lerp3((1.6, 4.1, 7.2), (1.9, 4.1, 5.9), ease_out_cubic(min(1.0, dt / 0.6)))
            cam_tgt = (2.4, 3.9, 0.0)
            focus_dist = 6.2
            dof_str = 0.82
            cam_roll = -3.4 * ease_out_cubic(min(1.0, dt / 0.45))
            eng.draw_r6_character("kiro_duel", (-2.8, 0.28, 0.0), yaw=56, pose="combat", t=t,
                                  face="kiro_fierce", weapon="wood_sword", wet_socks=True)
            eng.draw_r6_character("sora", (2.4, 0.28, 0.0), yaw=-20, pose="ice_cast", t=dt,
                                  face="sora_angry", weapon="ice_sword", aura="ice",
                                  viseme=s_vis, speak_accent=s_acc)
            overlays.append((eng.get_hud_tex("timer", "0:08", False), 0.0, 0.82, 0.145, 0.105, 1.0))

        # Shot 15: Wide frozen arena sweep ("La arena entera se volvió hielo...")
        elif t < t_L16:
            p = ease_out_cubic((t - t_L15) / max(0.1, t_L16 - t_L15))
            cam_pos = lerp3((-4.4, 5.4, 12.2), (-1.2, 4.5, 10.6), p)
            cam_tgt = (0.0, 3.0, 0.0)
            focus_dist = 11.0
            eng.draw_r6_character("kiro_duel", (-2.6, 0.28, 0.0), yaw=54, pose="combat", t=t,
                                  face="kiro_smug", weapon="wood_sword", wet_socks=True, aura="gold")
            eng.draw_r6_character("sora", (2.6, 0.28, 0.0), yaw=-54, pose="combat", t=t,
                                  face="sora_smirk", weapon="ice_sword", aura="ice")
            overlays.append((eng.get_hud_tex("timer", "0:08", False), 0.0, 0.82, 0.145, 0.105, 1.0))

        # Shot 16: Countdown 0:09 -> 0:10 -> 0:11 (Iconic calm `kiro_smug` -> pop-bounce cheeky `-w-` on "once / Yo seguía de pie"!)
        elif t < t_L17:
            dt = t - t_L16
            dur_16 = max(0.1, t_L17 - t_L16)
            p = dt / dur_16
            t_smirk_snap = dur_16 * 0.60
            cam_pos = lerp3((-0.4, 4.55, 9.2), (-0.8, 4.55, 7.6), ease_out_cubic(p))
            cam_tgt = (-2.1, 4.25, 0.0)
            focus_dist = 8.2
            dof_str = 0.80
            eng.draw_r6_character("kiro_duel", (-2.2, 0.28, 0.0), yaw=38, pose="combat", t=t,
                                  face="kiro_cat_smug" if dt >= t_smirk_snap else "kiro_smug",
                                  face_pop=_face_pop(dt - t_smirk_snap),
                                  weapon="wood_sword", wet_socks=True, aura="gold")
            eng.draw_r6_character("sora", (2.6, 0.28, 0.0), yaw=-58, pose="combat", t=t,
                                  face="sora_shock", weapon="ice_sword", aura="ice")
            sec = 9 if p < 0.30 else (10 if p < 0.60 else 11)
            tm_sc = 1.0 + 0.10 * _face_pop((dt % (dur_16 * 0.30)), 0.16)
            overlays.append((eng.get_hud_tex("timer", f"0:{sec:02d}", sec >= 10), 0.0, 0.82, 0.145 * tm_sc, 0.105 * tm_sc, 1.0))

        # Shot 17: DIRECT DIALOGUE — Reverse close-up on Sora in total SHOCK ("¿Qué? ¿Cómo no te caes?!") + '?!' burst!
        elif t < t_L18:
            dt = t - t_L17
            p = ease_out_cubic(dt / max(0.1, t_L18 - t_L17))
            cam_pos = lerp3((0.8, 4.4, 6.4), (1.3, 4.4, 5.0), p)
            cam_tgt = (2.4, 4.2, 0.0)
            focus_dist = 5.4
            dof_str = 0.84
            cam_roll = 3.8 * ease_out_cubic(min(1.0, dt / 0.25))
            sp = build_talking_pose("sora_shock_stammer", dt, t, s_en, s_acc)
            eng.draw_r6_character("kiro_duel", (-2.6, 0.28, 0.0), yaw=56, pose="combat", t=t,
                                  face="kiro_cat_smug", weapon="wood_sword", wet_socks=True, aura="gold")
            eng.draw_r6_character("sora", (2.4, 0.28, 0.0), yaw=-28, pose_dict=sp, t=t,
                                  face="sora_shock", face_pop=_face_pop(dt), weapon="ice_sword", aura="ice", viseme=s_vis)
            overlays.append((eng.get_hud_tex("timer", "0:11", True), 0.0, 0.82, 0.145, 0.105, 1.0))
            qm_sc = _pop_sc(dt, 0.16)
            if qm_sc > 0.01:
                overlays.append((eng.tex["pop_qm"], 0.56, 0.44, 0.14 * qm_sc, 0.18 * qm_sc, 1.0))

        # Shot 18a: Tight low shot on Kiro's wet blue socks planted on ice ("Bajó la vista a mis pies...")
        elif t < t_L18 + 1.38:
            p = ease_out_cubic((t - t_L18) / 1.38)
            cam_pos = lerp3((0.2, 1.6, 5.2), (-0.4, 1.4, 4.3), p)
            cam_tgt = (-1.8, 0.95, 0.0)
            focus_dist = 4.5
            dof_str = 0.78
            eng.draw_r6_character("kiro_duel", (-1.8, 0.28, 0.0), yaw=52, pose="combat", t=t,
                                  face="kiro_cat_smug", weapon="wood_sword", wet_socks=True, aura="gold")
            eng.draw_r6_character("sora", (2.4, 0.28, 0.0), yaw=-56, pose="look_down", t=t,
                                  face="sora_shock", weapon="ice_sword")
            overlays.append((eng.get_hud_tex("timer", "0:12", True), 0.0, 0.82, 0.145, 0.105, 1.0))

        # Shot 18b + 19: CLIMAX STRIKE + CRYSTAL BADGE SHATTERING INTO 18 GLOWING SHARDS!
        else:
            dt_strike = max(0.0, t - (t_L18 + 1.38))
            cam_pos = lerp3((-0.2, 4.7, 10.6), (0.2, 4.6, 9.2), ease_out_cubic(min(1.0, dt_strike / 2.2)))
            cam_tgt = (0.1, 3.4, 0.0)
            focus_dist = 9.6
            kx = lerp(-2.2, -1.15, ease_out_cubic(min(1.0, dt_strike / 0.55)))
            k_win_f = "kiro_fierce" if badge_intact else ("kiro_happy_squint" if t >= t_shatter + 0.55 else "kiro_smug")
            k_pop = max(_face_pop(t - t_shatter), _face_pop(t - (t_shatter + 0.55)))
            eng.draw_r6_character("kiro_duel", (kx, 0.28, 0.0), yaw=54, pose="climax_strike", t=dt_strike,
                                  face=k_win_f, face_pop=k_pop, weapon="wood_sword",
                                  wet_socks=True, aura="gold")
            eng.draw_r6_character("sora", (1.95, 0.28, 0.0), yaw=-54,
                                  pose="shock_recoil" if not badge_intact else "look_down", t=t,
                                  face="sora_shock" if badge_intact else "sora_pout",
                                  weapon="ice_sword", badge_intact=badge_intact)
            if not badge_intact:
                dt_sh = t - t_shatter
                for vx, vy, vz, rv, sc in eng.shards:
                    sx = 1.45 + vx * dt_sh
                    sy = max(0.42, 3.6 + vy * dt_sh - 5.2 * dt_sh * dt_sh)
                    sz = 0.45 + vz * dt_sh
                    rot = (rv[0] * dt_sh, rv[1] * dt_sh, rv[2] * dt_sh)
                    eng.queue("box", mat_trs((sx, sy, sz), rot, (sc, sc * 1.4, sc * 0.5)),
                              color=(0.45, 0.94, 1.0, 0.92), emissive=1.65, cast_shadow=False, alpha=True)
            overlays.append((eng.get_hud_tex("timer", "0:13", True), 0.0, 0.82, 0.145, 0.105, 1.0))

    # =========================================================================
    # ACT 5: COMEDIC RANK 299 TWIST & DIRECT-TO-CAMERA CTA OUTRO (L20 -> END)
    # =========================================================================
    else:
        eng.build_scene_ranking_hall(t, after_duel=True)
        pt_lights = [((0.0, 7.2, -4.5), (1.0, 0.88, 0.56), 16.0)]
        # Shot 20 + 21: VOICE-OVER silent comedy — ecstatic `^ ^` -> INSTANT RECORD-SCRATCH SOUL-DROP GLOOM + '#299 (SOLO +1)'!
        if t < t_L22:
            dt = t - t_L20
            p = ease_out_cubic(dt / max(0.1, t_L22 - t_L20))
            t_punch = t_L21 + 1.15  # right on "al doscientos noventa y nueve"!
            g_drop = ease_out_cubic(max(0.0, (t - t_punch) / 0.22)) if t >= t_punch else 0.0
            # Dramatic punch-in zoom + subtle Dutch tilt + heavy anime desaturation on Rank 299 reveal!
            cam_pos = lerp3((0.0, 5.2, 6.2), (-0.75, 4.65, 3.9 - g_drop * 0.85), p)
            cam_tgt = lerp3((0.0, 5.0, -7.4), (-1.2 * g_drop, 4.25, -6.2), p)
            focus_dist = 8.0 - g_drop * 1.6
            desat = 0.58 * g_drop
            vig_extra = 0.54 * g_drop
            cam_roll = -2.8 * g_drop
            kp = build_talking_pose("kiro_rank299_twist", dt, t, 0.0, 0.0)
            k_f = "kiro_soul_deadpan" if t >= t_L21 else "kiro_happy_squint"
            f_pop = max(_face_pop(t - t_L21), _face_pop(t - t_punch))
            eng.draw_r6_character("kiro_duel", (-2.6, 0.05, -2.6), yaw=20, pose_dict=kp, t=t,
                                  face=k_f, face_pop=f_pop)
            eng.draw_r6_character("tomi", (2.8, 0.05, -2.6), yaw=-24, pose="shock_recoil" if t >= t_L21 else "cheer",
                                  t=t, face="tomi_panic" if t >= t_L21 else "tomi_cheer",
                                  face_pop=_face_pop(t - t_L21))
            if g_drop > 0.02:
                overlays.append((eng.tex["gloom_lines"], 0.0, 0.0, 1.0, 1.0, 0.88 * g_drop))
                st_sc = _pop_sc(t - t_punch, 0.18)
                if st_sc > 0.01:
                    overlays.append((eng.tex["pop_rank299"], 0.62, 0.56, 0.16 * st_sc, 0.17 * st_sc, 1.0))
        # Shot 22: DIRECT DIALOGUE — Quick comic cut to Tomi yelling ("¡Oye! ¡Ahora el último soy yo!") + red ANGER mark!
        elif t < t_L23:
            dt = t - t_L22
            p = ease_out_cubic(dt / max(0.1, t_L23 - t_L22))
            cam_pos = lerp3((1.6, 4.4, 3.8), (2.1, 4.4, 2.7), p)
            cam_tgt = (2.8, 4.1, -2.6)
            focus_dist = 5.5
            dof_str = 0.80
            cam_roll = 3.2 * ease_out_cubic(min(1.0, dt / 0.22))
            tp_d = build_talking_pose("tomi_last_outrage", dt, t, t_en, t_acc)
            eng.draw_r6_character("kiro_duel", (-2.6, 0.05, -2.6), yaw=42, pose="idle", t=t, face="kiro_cat_smug")
            eng.draw_r6_character("tomi", (2.8, 0.05, -2.6), yaw=-10, pose_dict=tp_d, t=t,
                                  face="tomi_panic", face_pop=_face_pop(dt), viseme=t_vis)
            an_sc = _pop_sc(dt - 0.06, 0.18) * (1.0 + math.sin(t * 22.0) * 0.06)
            if an_sc > 0.01:
                overlays.append((eng.tex["pop_anger"], 0.44, 0.54, 0.105 * an_sc, 0.135 * an_sc, 1.0))
        # Shot 23: DIRECT-TO-CAMERA HOST OUTRO — Kiro speaks directly to audience (REAL LIP-SYNC!) + wink + 🔔 SUSCRÍBETE!
        else:
            dt = t - t_L23
            p = ease_out_cubic(dt / max(0.1, align["duration"] - t_L23))
            cam_pos = lerp3((-0.4, 4.6, 5.8), (-0.4, 4.5, 4.7), p)
            cam_tgt = (-0.3, 3.9, -2.6)
            focus_dist = 7.4
            dof_str = 0.78
            kp = build_talking_pose("kiro_outro_cta", dt, t, k_en, k_acc)
            sp = build_talking_pose("sora_tsundere_pout", dt, t, 0.0, 0.0)
            eng.draw_r6_character("kiro_duel", (-0.4, 0.05, -2.4), yaw=6, pose_dict=kp, t=t,
                                  face="kiro_wink" if dt >= 1.55 else "kiro_smug",
                                  face_pop=_face_pop(dt - 1.55), aura="gold", viseme=k_vis)
            eng.draw_r6_character("sora", (2.9, 0.05, -3.2), yaw=-32, pose_dict=sp, t=t,
                                  face="sora_pout", weapon="ice_sword")
            eng.draw_r6_character("tomi", (-3.7, 0.05, -3.2), yaw=28, pose="cheer", t=t, face="tomi_cheer")
            sc_cta = _pop_sc(dt, 0.22) * (1.0 + math.sin(t * 9.0) * 0.04)
            overlays.append((eng.tex["cta"], 0.0, -0.44, 0.215 * sc_cta, 0.098 * sc_cta, min(1.0, p * 4.5)))

    # =========================================================================
    # KINETIC 1-WORD CENTERED SUBTITLE OVERLAY (SYNCED TO faster-whisper!)
    # =========================================================================
    if active_word is not None:
        dt_w = max(0.0, t - active_word["start"])
        # Snappy pop-in elastic bounce (extra punch on highlighted keywords!)
        hi_boost = 1.09 if active_word["highlight"] else 1.0
        if dt_w < 0.055:
            sc = lerp(0.78, 1.10 * hi_boost, dt_w / 0.055)
        elif dt_w < 0.11:
            sc = lerp(1.10 * hi_boost, hi_boost, (dt_w - 0.055) / 0.055)
        else:
            sc = hi_boost
        sub_tex = eng.get_sub_tex(active_word["display"], active_word["highlight"])
        overlays.append((sub_tex, 0.0, -0.74, 0.44 * sc, 0.195 * sc, 1.0))

    # Subtle punchy camera shake on dramatic impacts (slip bonk, Invierno slam, crystal shatter, Rank 299 boom!)
    shake_mag = 0.0
    for t_imp, dur_imp, mag_imp in [
        (t_L12 + 0.35, 0.26, 0.16),
        (t_L14 + 0.22, 0.34, 0.22),
        (t_L19 + 1.25, 0.36, 0.26),
        (t_L21 + 1.15, 0.22, 0.14),
    ]:
        if 0.0 <= t - t_imp <= dur_imp:
            decay = 1.0 - (t - t_imp) / dur_imp
            shake_mag = max(shake_mag, mag_imp * decay)
    if shake_mag > 0.001:
        sx = math.sin(t * 78.0) * shake_mag
        sy = math.cos(t * 94.0) * shake_mag * 0.8
        cam_pos = (cam_pos[0] + sx, cam_pos[1] + sy, cam_pos[2])
        cam_tgt = (cam_tgt[0] + sx * 0.5, cam_tgt[1] + sy * 0.5, cam_tgt[2])

    eng.render_frame(
        cam_pos=cam_pos,
        cam_target=cam_tgt,
        fov=fov,
        focus_dist=focus_dist,
        dof_str=dof_str,
        night=night,
        point_lights=pt_lights,
        flash=flash,
        overlays=overlays,
        cam_roll=cam_roll,
        desat=desat,
        vig_extra=vig_extra,
        frost_tint=frost_tint,
    )


def render_qa_stills(root_dir):
    align = json.load(open(os.path.join(root_dir, "audio", "alignment.json"), encoding="utf-8"))
    lmap = {lt["id"]: lt for lt in align["lines"]}
    qa_dir = os.path.join(root_dir, "qa")
    os.makedirs(qa_dir, exist_ok=True)

    eng = Roblox3DEngine(1920, 1080)
    qa_times = [
        ("qa_01_arena_hook.png", 1.2),
        ("qa_02_ranking_hall.png", lmap["L04"]["start"] + 0.8),
        ("qa_03_patio_dia1_hud.png", lmap["L07"]["start"] + 2.68),
        ("qa_04_comedor_slip.png", lmap["L12"]["start"] + 0.55),
        ("qa_05_climax_ice_shatter.png", lmap["L19"]["start"] + 1.45),
        ("qa_06_outro_rank299.png", lmap["L23"]["start"] + 1.0),
        ("qa_07_sora_shock.png", lmap["L17"]["start"] + 0.55),
        ("qa_08_invierno_frost.png", lmap["L14"]["start"] + 0.35),
        ("qa_09_kiro_star_eyes.png", lmap["L12"]["start"] + 1.85),
        ("qa_10_kiro_closeup_v5.png", lmap["L16"]["start"] + 0.90),
        ("qa_11_kiro_mischief_v5.png", lmap["L10"]["start"] + 0.55),
        ("qa_12_rank299_gloom.png", lmap["L21"]["start"] + 1.55),
        ("qa_13_tomi_outrage.png", lmap["L22"]["start"] + 0.55),
    ]
    for fname, ts in qa_times:
        build_director_frame(eng, ts, align)
        out_p = os.path.join(qa_dir, fname)
        eng.save_png(out_p)
        print(f"Saved QA still: {out_p} (t={ts:.2f}s)")


def render_full_video(root_dir, fps=30, out_name="piloto_academia_rango_s.mp4"):
    align = json.load(open(os.path.join(root_dir, "audio", "alignment.json"), encoding="utf-8"))
    dur = float(align["duration"])
    total_frames = int(math.ceil(dur * fps))
    audio_wav = os.path.join(root_dir, "audio", "mix_final.wav")
    out_mp4 = os.path.join(root_dir, out_name)

    eng = Roblox3DEngine(1920, 1080)
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(fps),
        "-i", "-",
        "-i", audio_wav,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "19",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "256k",
        "-movflags", "+faststart",
        "-shortest",
        out_mp4,
    ]
    print(f"Starting GPU render ({total_frames} frames @ {fps} fps, {dur:.2f}s) -> {out_mp4}")
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(total_frames):
            ts = f / fps
            build_director_frame(eng, ts, align)
            proc.stdin.write(eng.read_rgb_bytes())
            if (f + 1) % 300 == 0 or f + 1 == total_frames:
                el = time.time() - t0
                print(f"  Frame {f+1:4d}/{total_frames} ({(f+1)/el:.1f} fps GPU+encode)")
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg failed ({ret}):\n{err[-1500:]}")
    finally:
        if proc.poll() is None:
            proc.kill()
    el = time.time() - t0
    print(f"DONE in {el:.2f}s ({total_frames/el:.1f} fps)! Output: {out_mp4}")


if __name__ == "__main__":
    root = os.path.dirname(os.path.abspath(__file__))
    mode = sys.argv[1] if len(sys.argv) > 1 else "qa"
    if mode == "qa":
        render_qa_stills(root)
    elif mode == "render":
        render_full_video(root)
    else:
        raise ValueError(f"Unknown mode: {mode}")
