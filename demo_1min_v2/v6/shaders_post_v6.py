"""
Motor Roblox Studio V6/V7 — PBR-Lite Scene Shaders (12-Tap Rotated Poisson Soft Shadows),
GPU Atmospheric Volumetric-Cloud Skybox (`SKY_FS_V7`), Depth-Aware Bilateral SSAO,
Cinematic Post-Process Stack, Manga-Ink Sobel Sakuga Impact Frames & Spring Shake.

Exports:
  - SCENE_VS_V6, SCENE_FS_V6
  - FS_QUAD_VS_V6, SKY_FS_V7, SSAO_FS_V6, SSAO_BLUR_FS_V6, POST_FS_V6
  - V6PostPipeline(ctx, width, height, sw, sh)
  - eval_post_fx_v6(bid, dt, dur, t) -> PostFXParams
  - eval_spring_shake_v6(bid, dt, dur, t) -> tuple[float, float, float]
"""
from __future__ import annotations

import math
from typing import Tuple

import moderngl
import numpy as np

try:
    from .contracts_v6 import BLOCK_TIMINGS, MaterialMode, PostFXParams
except ImportError:
    from contracts_v6 import BLOCK_TIMINGS, MaterialMode, PostFXParams


# ===========================================================================
# 1. TIMING CONSTANTS (30 FPS SAKUGA CADENCE)
# ===========================================================================
FPS_V6: float = 30.0
FRAME_DT_V6: float = 1.0 / FPS_V6

B002_CLEAVE_DT: float = 0.68
B007_SWAP_FRAC: float = 0.42
B008_SLAM_FRAC: float = 0.14
B010_DESPAIR_FRAC: float = 0.48


# ===========================================================================
# 2. GLSL 3.30 CORE SCENE SHADERS (PBR-LITE MATERIAL MODES + STUDIO RIM)
# ===========================================================================
SCENE_VS_V6 = """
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
    vec3 wn = mat3(transpose(inverse(u_model))) * in_norm;
    v_wnorm = (dot(wn, wn) > 1e-10) ? normalize(wn) : vec3(0.0, 1.0, 0.0);
    v_uv = in_uv;
    v_lpos = u_light_vp * wp;
    gl_Position = u_vp * wp;
}
"""

SCENE_FS_V6 = """
#version 330 core
in vec3 v_wpos;
in vec3 v_wnorm;
in vec2 v_uv;
in vec4 v_lpos;

// Existing engine_3d.py SCENE_FS uniforms (100% drop-in compatible)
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

// V6 PBR-Lite MaterialMode & Studio Grazing Rim uniforms
// 0=SMOOTH_PLASTIC, 1=METAL, 2=NEON, 3=FABRIC, 4=GLASS_JELLY
uniform int u_mat_mode;
uniform float u_rim_str;
uniform vec3 u_rim_col;

out vec4 f_col;

const vec2 POISSON_12[12] = vec2[](
    vec2(-0.326212, -0.405805),
    vec2(-0.840144, -0.073580),
    vec2(-0.695914,  0.457137),
    vec2(-0.203345,  0.620716),
    vec2( 0.962340, -0.194983),
    vec2( 0.473434, -0.480026),
    vec2( 0.519456,  0.767022),
    vec2( 0.185461, -0.893124),
    vec2( 0.507431,  0.064425),
    vec2( 0.896420,  0.412458),
    vec2(-0.321940, -0.932615),
    vec2(-0.791559, -0.597705)
);

float calc_shadow(vec4 lp, vec3 N, vec3 L) {
    vec3 proj = lp.xyz / lp.w * 0.5 + 0.5;
    if (proj.z > 1.0 || proj.x < 0.0 || proj.x > 1.0 || proj.y < 0.0 || proj.y > 1.0)
        return 1.0;

    // Resolution-aware smooth normal-slope bias & velvety penumbra width (2048 & 4096 ready)
    vec2 sm_size = vec2(textureSize(u_shadow, 0));
    vec2 ts = 1.0 / sm_size;
    float sm_scale = clamp(sm_size.x / 2048.0, 0.75, 2.5);

    float cos_theta = clamp(dot(N, L), 0.0, 1.0);
    float tan_slope = sqrt(max(0.0, 1.0 - cos_theta * cos_theta)) / max(cos_theta, 0.14);
    float base_bias = 0.00055 / sqrt(sm_scale);
    float slope_bias = clamp((0.0014 * tan_slope) / sm_scale, 0.0, 0.0032);
    float bias = base_bias + slope_bias;

    // Per-pixel Interleaved Gradient Noise rotation eliminates PCF banding & stair-stepping
    float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float ang = ign * 6.2831853;
    float ca = cos(ang);
    float sa = sin(ang);
    mat2 rot = mat2(ca, -sa, sa, ca);

    vec2 filter_rad = ts * (1.90 * sm_scale);
    float vis = 0.0;
    for (int i = 0; i < 12; ++i) {
        vec2 suv = clamp(proj.xy + (rot * POISSON_12[i]) * filter_rad, vec2(0.0005), vec2(0.9995));
        float d = texture(u_shadow, suv).r;
        vis += (proj.z - bias <= d) ? 1.0 : 0.0;
    }

    // Soft frustum border fade so shadow map boundaries never clip abruptly
    float edge_fade = smoothstep(0.0, 0.025, proj.x) * smoothstep(0.0, 0.025, 1.0 - proj.x)
                    * smoothstep(0.0, 0.025, proj.y) * smoothstep(0.0, 0.025, 1.0 - proj.y);
    return mix(1.0, vis / 12.0, edge_fade);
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
    vec3 H = normalize(L + V);
    vec3 R = reflect(-V, N);

    float ndl_raw = dot(N, L);
    float ndl = max(ndl_raw, 0.0);
    float ndv = max(dot(N, V), 0.0);
    float ndh = max(dot(N, H), 0.0);
    float f5 = pow(1.0 - ndv, 5.0);
    float f3 = pow(1.0 - ndv, 3.0);

    // Hemisphere studio ambient
    float hemi = N.y * 0.5 + 0.5;
    vec3 amb = mix(u_gnd_amb, u_sky_amb, hemi);

    // Soft PCF sun shadow (never crushed to pure black)
    float sh = mix(0.28, 1.0, calc_shadow(v_lpos, N, L));

    // Procedural studio sky/ground reflection lobe (zero cubemap overhead)
    float r_hemi = clamp(R.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 env_refl = mix(
        u_gnd_amb * 1.10,
        u_sky_amb * 1.38 + u_sun_col * 0.28 * pow(max(dot(R, L), 0.0), 8.0) * sh,
        r_hemi
    );

    // 3 Local point lights (diffuse + Blinn-Phong specular glint)
    vec3 pts = vec3(0.0);
    vec3 pt_spec = vec3(0.0);
    float sp_pow_pt = clamp(u_spec_pow, 14.0, 96.0);
    for (int i = 0; i < 3; ++i) {
        if (u_pt_rad[i] > 0.01) {
            vec3 dvec = u_pt_pos[i] - v_wpos;
            float dist = length(dvec);
            float att = clamp(1.0 - dist / u_pt_rad[i], 0.0, 1.0);
            att = att * att;
            vec3 pL = dvec / (dist + 1e-5);
            float pndl = max(dot(N, pL), 0.0);
            pts += u_pt_col[i] * (0.25 + 0.75 * pndl) * att;
            vec3 pH = normalize(pL + V);
            pt_spec += u_pt_col[i] * pow(max(dot(N, pH), 0.0), sp_pow_pt) * att;
        }
    }

    // Studio rim tint (gracefully falls back if caller leaves u_rim_col at 0)
    float rim_str = max(u_rim_str, 0.0);
    vec3 rim_tint = (dot(u_rim_col, u_rim_col) > 1e-4)
        ? u_rim_col
        : mix(u_sky_amb, u_sun_col, 0.5);
    float rim_dir = 0.55 + 0.45 * clamp(hemi + ndl * 0.35, 0.0, 1.0);

    vec3 lit = vec3(0.0);

    if (u_mat_mode == 1) {
        // --- METAL: High-contrast metallic Fresnel, dual-lobe crisp gold/blade highlights ---
        vec3 F0 = mix(vec3(0.76), base.rgb, 0.86);
        vec3 F_met = F0 + (vec3(1.0) - F0) * f5;

        float r_band = smoothstep(-0.18, 0.14, R.y) * 0.58 + smoothstep(0.32, 0.85, R.y) * 0.42;
        vec3 met_env = mix(u_gnd_amb * 0.52, u_sky_amb * 1.65 + u_sun_col * 0.42, r_band);
        met_env += u_sun_col * pow(max(dot(R, L), 0.0), 26.0) * 1.15 * sh;

        float sp_broad = pow(ndh, max(u_spec_pow * 0.55, 16.0)) * 0.52;
        float sp_sharp = pow(ndh, max(u_spec_pow * 2.20, 72.0)) * 1.65;
        vec3 spec_met = F_met * u_sun_col * (sp_broad + sp_sharp) * max(u_spec_str, 0.45) * sh;
        spec_met += F_met * pt_spec * max(u_spec_str, 0.45) * 1.15;

        vec3 met_rim = rim_tint * mix(base.rgb, vec3(1.0), 0.48)
                     * pow(1.0 - ndv, 2.6) * (rim_str * 1.15) * rim_dir;

        lit = base.rgb * (amb * 0.34 + u_sun_col * ndl * sh * 0.40 + pts * 0.45)
            + F_met * met_env * 0.86
            + spec_met
            + met_rim;
        lit += base.rgb * u_emissive;

    } else if (u_mat_mode == 2) {
        // --- NEON: Vibrant HDR emissive core (naturally feeds Pass 3 HDR Bloom) ---
        float core = pow(ndv, 1.35);
        vec3 hot_col = mix(base.rgb * 1.15, mix(base.rgb, vec3(1.0), 0.32) * 1.48, core);
        float em_boost = max(u_emissive, 0.85);
        vec3 neon_rim = rim_tint * base.rgb * pow(1.0 - ndv, 2.2) * (rim_str * 0.55);
        lit = hot_col * (0.68 + em_boost * 0.92) + base.rgb * (amb * 0.25 + pts * 0.30) + neon_rim;

    } else if (u_mat_mode == 3) {
        // --- FABRIC: Soft wrap diffuse + grazing sheen separating dark suits/fedoras cleanly ---
        float wrap_ndl = max((ndl_raw + 0.34) / 1.34, 0.0);
        float base_lum = dot(base.rgb, vec3(0.299, 0.587, 0.114));
        // Boost grazing rim on dark cloth (Kiro black suit/fedora) without washing out light cloth
        float dark_boost = mix(1.48, 0.82, clamp(base_lum * 2.2, 0.0, 1.0));

        float sheen = pow(1.0 - ndv, 2.2);
        vec3 velvet = mix(u_sky_amb, rim_tint, 0.68) * sheen
                    * (0.14 + 0.54 * rim_str) * dark_boost * (0.55 + 0.45 * hemi);
        vec3 edge_rim = rim_tint * pow(1.0 - ndv, 3.8) * (rim_str * 0.88) * dark_boost * rim_dir;
        vec3 spec_fab = u_sun_col * pow(ndh, 12.0) * (u_spec_str * 0.16) * sh
                      + pt_spec * (u_spec_str * 0.10);
        vec3 cloth_amb = amb * 1.10 + vec3(0.016, 0.018, 0.024);

        lit = base.rgb * (cloth_amb + u_sun_col * wrap_ndl * sh * 0.94 + pts)
            + spec_fab + velvet + edge_rim;
        lit += base.rgb * u_emissive;

    } else if (u_mat_mode == 4) {
        // --- GLASS_JELLY: Translucent glossy candy subsurface (150g Gomita, cafe cups, glass) ---
        vec3 H_back = normalize(L + N * 0.45);
        float sss_back = pow(clamp(dot(V, -H_back), 0.0, 1.0), 3.0);
        float inner_glow = 0.32 + 0.46 * pow(ndv, 1.2);
        vec3 sss = base.rgb * (
            u_sun_col * (0.42 + 0.98 * sss_back) * mix(0.45, 1.0, sh)
            + u_sky_amb * 0.36
        ) * inner_glow;

        float sp_eff = max(u_spec_str, 0.65);
        vec3 spec_gl = (pow(ndh, max(u_spec_pow * 2.2, 96.0)) * 1.65 + pow(ndh, 24.0) * 0.34)
                     * sp_eff * sh * u_sun_col
                     + pt_spec * sp_eff * 0.90;
        float F_glass = 0.06 + 0.94 * f5;
        vec3 refl_gl = mix(env_refl, rim_tint * 1.22, 0.45) * F_glass * (0.58 + 0.48 * rim_str);

        lit = base.rgb * (amb * 0.78 + u_sun_col * ndl * sh * 0.65 + pts * 0.85)
            + sss + spec_gl + refl_gl;
        lit += base.rgb * u_emissive;

    } else {
        // --- SMOOTH_PLASTIC (0): Authentic Roblox R6 satin plastic + crisp rim catchlight ---
        float diff_wrap = max((ndl_raw + 0.08) / 1.08, 0.0);
        float sp_pow = max(u_spec_pow, 22.0);
        vec3 spec_pl = (pow(ndh, sp_pow) * 1.05 + pow(ndh, sp_pow * 2.5) * 0.35)
                     * u_spec_str * sh * u_sun_col
                     + pt_spec * u_spec_str * 0.50;
        vec3 dielec_env = env_refl * (0.04 + 0.16 * f5) * clamp(u_spec_str, 0.10, 1.0);
        vec3 rim_pl = rim_tint * f3 * (rim_str * 0.55) * rim_dir;

        lit = base.rgb * (amb * 1.02 + u_sun_col * diff_wrap * sh + pts)
            + spec_pl + dielec_env + rim_pl;
        lit += base.rgb * u_emissive;
    }

    // Atmospheric distance fog ONLY past 26 units so foreground/midground stay punchy & saturated
    float dist_cam = max(0.0, length(u_cam_pos - v_wpos) - 26.0);
    float fog_f = 1.0 - exp(-pow(dist_cam * u_fog_density, 2.0));
    lit = mix(lit, u_fog_col, clamp(fog_f, 0.0, 0.55));

    f_col = vec4(max(lit, vec3(0.0)), base.a);
}
"""


# ===========================================================================
# 3. FULLSCREEN QUAD VS + HALF-RES 16-TAP SPIRAL SSAO + BILATERAL BLUR + POST
# ===========================================================================
FS_QUAD_VS_V6 = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

SKY_FS_V7 = """
#version 330 core
in vec2 v_uv;

uniform float u_yaw;
uniform float u_pitch;
uniform float u_time;
// 0 = Coliseo golden-violet sunset
// 1 = Harbor crisp sunlit azure sky + warm horizon haze
// 2 = Guild warm sunlit skylight
uniform int u_sky_mode;

out vec4 f_col;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    // Quintic C2 Hermite curve prevents grid creases in clouds
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm_cumulus(vec2 p) {
    const mat2 ROT = mat2(0.80, -0.60, 0.60, 0.80);
    float val = 0.0;
    float amp = 0.52;
    float norm = 0.0;
    for (int i = 0; i < 5; ++i) {
        float n = vnoise(p);
        // Sculpted puffy cumulus ridge blend preserving [0..1] dynamic range
        float billow = 1.0 - abs(n * 2.0 - 1.0);
        val += amp * mix(n, billow, 0.38);
        norm += amp;
        p = ROT * p * 2.04 + vec2(11.7, -7.3);
        amp *= 0.50;
    }
    return val / norm;
}

float cloud_density(vec2 p, float coverage) {
    // Domain-warped macro cumulus banks + billowy cauliflower rim detail
    vec2 warp = vec2(fbm_cumulus(p * 0.65 + vec2(3.1, -1.7)), fbm_cumulus(p * 0.65 + vec2(-2.4, 5.2)));
    float macro_n = fbm_cumulus(p * 0.82 + (warp - 0.5) * 0.55);
    float puff_n = fbm_cumulus(p * 2.10 + vec2(4.9, -2.7));
    float shaped = macro_n * 0.74 + puff_n * 0.26;
    return smoothstep(coverage, coverage + 0.17, shaped);
}

void main() {
    // Reconstruct 3D view ray matching engine_3d camera yaw/pitch convention
    vec2 ndc = v_uv * 2.0 - 1.0;
    float yaw_rad = u_yaw * 6.2831853;
    float pitch_rad = asin(clamp(u_pitch, -0.92, 0.92));

    vec3 ray_c = normalize(vec3(ndc.x * 0.72, ndc.y * 0.41, 1.0));
    float cp = cos(pitch_rad);
    float sp = sin(pitch_rad);
    vec3 r1 = vec3(ray_c.x, ray_c.y * cp + ray_c.z * sp, -ray_c.y * sp + ray_c.z * cp);
    float cy = cos(yaw_rad);
    float sy = sin(yaw_rad);
    vec3 rd = normalize(vec3(r1.x * cy + r1.z * sy, r1.y, -r1.x * sy + r1.z * cy));

    // Per-mode Rayleigh/Mie atmospheric & sculptural volumetric cumulus cloud palettes
    vec3 zenith_col;
    vec3 mid_col;
    vec3 horizon_col;
    vec3 nadir_col;
    vec3 sun_dir;
    vec3 sun_glow_col;
    vec3 sun_disc_col;
    vec3 cloud_lit_col;
    vec3 cloud_shadow_col;
    float mie_str;
    float coverage;
    float cloud_scale;

    if (u_sky_mode == 1) {
        // 1: Harbor crisp sunlit azure sky + warm coastal horizon haze
        zenith_col       = vec3(0.06, 0.34, 0.88);
        mid_col          = vec3(0.20, 0.58, 0.96);
        horizon_col      = vec3(1.02, 0.91, 0.77);
        nadir_col        = vec3(0.48, 0.72, 0.88);
        sun_dir          = normalize(vec3(-0.36, 0.32, -0.87));
        sun_glow_col     = vec3(1.08, 0.94, 0.70);
        sun_disc_col     = vec3(1.42, 1.32, 1.08);
        cloud_lit_col    = vec3(1.26, 1.23, 1.15);
        cloud_shadow_col = vec3(0.46, 0.62, 0.84);
        mie_str          = 0.30;
        coverage         = 0.54;
        cloud_scale      = 1.15;
    } else if (u_sky_mode == 2) {
        // 2: Guild warm sunlit skylight
        zenith_col       = vec3(0.16, 0.42, 0.78);
        mid_col          = vec3(0.50, 0.69, 0.88);
        horizon_col      = vec3(1.14, 0.96, 0.72);
        nadir_col        = vec3(0.86, 0.75, 0.60);
        sun_dir          = normalize(vec3(0.32, 0.36, -0.87));
        sun_glow_col     = vec3(1.16, 0.94, 0.62);
        sun_disc_col     = vec3(1.40, 1.24, 0.96);
        cloud_lit_col    = vec3(1.24, 1.16, 0.98);
        cloud_shadow_col = vec3(0.50, 0.58, 0.74);
        mie_str          = 0.36;
        coverage         = 0.56;
        cloud_scale      = 1.05;
    } else {
        // 0 (default): Coliseo golden-violet sunset
        zenith_col       = vec3(0.14, 0.11, 0.38);
        mid_col          = vec3(0.72, 0.30, 0.44);
        horizon_col      = vec3(1.18, 0.62, 0.28);
        nadir_col        = vec3(0.76, 0.40, 0.32);
        sun_dir          = normalize(vec3(0.38, 0.22, -0.90));
        sun_glow_col     = vec3(1.24, 0.68, 0.28);
        sun_disc_col     = vec3(1.52, 1.16, 0.72);
        cloud_lit_col    = vec3(1.30, 0.90, 0.56);
        cloud_shadow_col = vec3(0.32, 0.21, 0.44);
        mie_str          = 0.46;
        coverage         = 0.52;
        cloud_scale      = 1.05;
    }

    // 1. Rich Rayleigh zenith-to-horizon atmospheric gradient calibrated for visible 45-deg frustum
    float h = clamp(rd.y, 0.0, 1.0);
    float mid_end = (u_sky_mode == 0) ? 0.18 : 0.12;
    float zen_end = (u_sky_mode == 0) ? 0.50 : 0.40;
    vec3 sky = mix(horizon_col, mid_col, smoothstep(0.0, mid_end, h));
    sky = mix(sky, zenith_col, pow(smoothstep(0.08, zen_end, h), 0.85));
    // Smooth warm atmospheric mist below horizon (prevents seams through floating Coliseo arches)
    float below = smoothstep(0.0, -0.32, rd.y);
    sky = mix(sky, nadir_col, below);

    // 2. Optical Mie forward-scattering horizon glow & feathered solar disc halo (zero hard flat circle)
    float mu = max(dot(rd, sun_dir), 0.0);
    float above_mask = smoothstep(-0.08, 0.04, rd.y);
    vec3 mie_broad = sun_glow_col * pow(mu, 6.0) * mie_str;
    vec3 mie_tight = sun_disc_col * pow(mu, 68.0) * 0.46;
    vec3 sun_disc = sun_disc_col * pow(mu, 520.0) * 1.45;
    float horiz_glow = exp(-abs(rd.y) * 12.5) * (0.20 + 0.80 * pow(mu, 2.5));
    sky += (mie_broad + mie_tight + sun_disc) * above_mask;
    sky += sun_glow_col * horiz_glow * 0.14;

    // 3. Multi-octave FBM volumetric-lit cumulus clouds on curved atmospheric dome
    float dome_y = max(rd.y, 0.0) + 0.18;
    vec2 drift = vec2(u_time * 0.0085, u_time * 0.0032);
    vec2 cloud_uv = (rd.xz / dome_y) * cloud_scale + drift;

    float d_main = cloud_density(cloud_uv, coverage);
    // 3-step volumetric light march toward sun_dir + upward vertical puff shading
    vec2 sun_step = normalize(sun_dir.xz + vec2(1e-4)) * 0.14;
    float d_sun1 = cloud_density(cloud_uv + sun_step * 0.55, coverage);
    float d_sun2 = cloud_density(cloud_uv + sun_step * 1.35, coverage);
    float d_sun3 = cloud_density(cloud_uv + sun_step * 2.45, coverage);
    // Vertical sample shifts slightly closer to zenith (cloud tops catch direct sun, undersides shadow!)
    float d_top  = cloud_density((rd.xz / (dome_y + 0.045)) * cloud_scale + drift + sun_step * 0.4, coverage);

    float optical_depth = d_sun1 * 0.75 + d_sun2 * 0.60 + d_sun3 * 0.40 + d_top * 0.55;
    float light_tr = exp(-optical_depth * 1.35);

    // Bright sunlit tops + painterly cool/violet undersides + crisp silver-lining rim near sun
    float rim_light = (1.0 - d_main * 0.72) * 0.28;
    float top_lit = clamp(light_tr * 0.82 + smoothstep(0.05, 0.30, rd.y) * 0.16 + rim_light, 0.0, 1.0);
    float silver = pow(mu, 11.0) * (1.0 - d_main * 0.60) * 0.52;
    vec3 c_col = mix(cloud_shadow_col, cloud_lit_col, smoothstep(0.14, 0.82, top_lit));
    c_col += sun_disc_col * silver;

    // Soft upper high-altitude cirrus streaks for layered anime sky depth
    vec2 cirrus_uv = (rd.xz / (max(rd.y, 0.0) + 0.34)) * (cloud_scale * 1.65) + drift * 1.4;
    float d_cirrus = smoothstep(0.58, 0.82, fbm_cumulus(cirrus_uv * vec2(0.9, 2.3))) * 0.30 * smoothstep(0.07, 0.28, rd.y);
    sky = mix(sky, mix(cloud_lit_col, horizon_col, 0.25), d_cirrus);

    // Atmospheric perspective melts distant horizon clouds smoothly into haze while keeping mid-sky clouds crisp
    float horiz_fade = smoothstep(0.002, 0.085, rd.y);
    vec3 c_persp = mix(horizon_col, c_col, smoothstep(0.005, 0.12, rd.y));
    sky = mix(sky, c_persp, clamp(d_main * horiz_fade * 0.96, 0.0, 0.96));

    // Soft glowing lower cloud-sea shelf below horizon for Coliseo floating arena depth
    if (rd.y < 0.05) {
        vec2 sea_uv = (rd.xz / (abs(rd.y) + 0.26)) * 0.85 + drift * 0.5;
        float sea_d = smoothstep(0.50, 0.72, fbm_cumulus(sea_uv)) * smoothstep(0.05, -0.14, rd.y);
        vec3 sea_col = mix(cloud_shadow_col * 1.08, mix(horizon_col, cloud_lit_col, 0.55), 0.52 + 0.38 * pow(mu, 2.5));
        sky = mix(sky, sea_col, sea_d * 0.58);
    }

    f_col = vec4(max(sky, vec3(0.0)), 1.0);
}
"""

SSAO_FS_V6 = """
#version 330 core
in vec2 v_uv;

uniform sampler2D u_depth;
uniform float u_near;
uniform float u_far;
uniform float u_radius;
uniform float u_aspect;
uniform float u_tan_half_fov;
uniform vec2 u_texel;       // Full-res depth texel size (1/sw, 1/sh)
uniform vec2 u_ssao_texel;  // Half-res SSAO texel size (1/ao_w, 1/ao_h)

out vec4 f_col;

float lin_depth(vec2 uv) {
    float d = texture(u_depth, uv).r;
    if (d >= 0.9999) return u_far;
    float z = d * 2.0 - 1.0;
    return (2.0 * u_near * u_far) / (u_far + u_near - z * (u_far - u_near));
}

vec3 view_pos(vec2 uv, float z_lin) {
    vec2 ndc = uv * 2.0 - 1.0;
    return vec3(
        ndc.x * z_lin * u_tan_half_fov * u_aspect,
        ndc.y * z_lin * u_tan_half_fov,
        -z_lin
    );
}

void main() {
    float d0 = texture(u_depth, v_uv).r;
    if (d0 >= 0.9995) {
        f_col = vec4(1.0);
        return;
    }

    float z0 = lin_depth(v_uv);
    float dist_fade = 1.0 - smoothstep(32.0, 58.0, z0);
    if (dist_fade <= 0.001) {
        f_col = vec4(1.0);
        return;
    }

    vec3 P_c = view_pos(v_uv, z0);

    // Discontinuity-aware 4-neighbor view-space normal reconstruction (zero silhouette halos)
    vec2 uv_l = clamp(v_uv - vec2(u_texel.x, 0.0), vec2(0.001), vec2(0.999));
    vec2 uv_r = clamp(v_uv + vec2(u_texel.x, 0.0), vec2(0.001), vec2(0.999));
    vec2 uv_d = clamp(v_uv - vec2(0.0, u_texel.y), vec2(0.001), vec2(0.999));
    vec2 uv_u = clamp(v_uv + vec2(0.0, u_texel.y), vec2(0.001), vec2(0.999));

    vec3 P_l = view_pos(uv_l, lin_depth(uv_l));
    vec3 P_r = view_pos(uv_r, lin_depth(uv_r));
    vec3 P_d = view_pos(uv_d, lin_depth(uv_d));
    vec3 P_u = view_pos(uv_u, lin_depth(uv_u));

    vec3 dPdx = (abs(P_r.z - P_c.z) < abs(P_c.z - P_l.z)) ? (P_r - P_c) : (P_c - P_l);
    vec3 dPdy = (abs(P_u.z - P_c.z) < abs(P_c.z - P_d.z)) ? (P_u - P_c) : (P_c - P_d);
    vec3 cr = cross(dPdx, dPdy);
    float cr2 = dot(cr, cr);
    vec3 N = (cr2 > 1e-10) ? (cr * inversesqrt(cr2)) : vec3(0.0, 0.0, 1.0);
    if (N.z < 0.0) N = -N;

    // Interleaved Gradient Noise per-pixel spiral rotation (smoothly resolved by bilateral blur)
    float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    float base_ang = ign * 6.2831853;

    // Project world-space radius (studs) to screen UV radius with safe clamp
    float rad_w = max(u_radius, 0.10);
    float uv_rad_y = (rad_w / max(z0 * u_tan_half_fov, 0.15)) * 0.5;
    float clamped_y = clamp(uv_rad_y, 2.0 * u_ssao_texel.y, 0.085);
    vec2 uv_rad = vec2(clamped_y / max(u_aspect, 0.5), clamped_y);

    // 16-tap golden-angle spiral hemisphere occlusion estimator
    float occ = 0.0;
    float bias = 0.15 + 0.011 * z0;
    float rad2_inv = 1.0 / max(rad_w * rad_w * 0.65, 0.04);

    for (int i = 0; i < 16; ++i) {
        float frac = (float(i) + 0.5) / 16.0;
        float r_s = pow(frac, 0.85);
        float theta = base_ang + float(i) * 2.39996323;
        vec2 suv = clamp(v_uv + vec2(cos(theta), sin(theta)) * uv_rad * r_s, vec2(0.002), vec2(0.998));

        float zs = lin_depth(suv);
        if (zs >= u_far * 0.98) continue;

        vec3 P_s = view_pos(suv, zs);
        vec3 v = P_s - P_c;
        float dist2 = dot(v, v);
        float dist = sqrt(dist2 + 1e-6);

        float elev = dot(N, v) / dist;
        // Depth-range gate prevents foreground characters from casting dark halos onto far walls
        float range_w = smoothstep(rad_w * 2.2, rad_w * 0.35, dist);
        float falloff = 1.0 / (1.0 + dist2 * rad2_inv);
        occ += max(0.0, elev - bias) * range_w * falloff;
    }

    float ao = 1.0 - clamp((occ / 16.0) * 2.35 * dist_fade, 0.0, 0.86);
    f_col = vec4(vec3(ao), 1.0);
}
"""

SSAO_BLUR_FS_V6 = """
#version 330 core
in vec2 v_uv;

uniform sampler2D u_ssao;
uniform sampler2D u_depth;
uniform float u_near;
uniform float u_far;
uniform vec2 u_dir;

out vec4 f_col;

float lin_depth(vec2 uv) {
    float d = texture(u_depth, uv).r;
    if (d >= 0.9999) return u_far;
    float z = d * 2.0 - 1.0;
    return (2.0 * u_near * u_far) / (u_far + u_near - z * (u_far - u_near));
}

void main() {
    float zc = lin_depth(v_uv);
    float depth_tol = max(zc * 0.045, 0.09);
    float ao_sum = 0.0;
    float w_sum = 0.0;

    for (int i = -4; i <= 4; ++i) {
        vec2 suv = clamp(v_uv + u_dir * float(i), vec2(0.001), vec2(0.999));
        float zs = lin_depth(suv);
        float w_spatial = exp(-float(i * i) / 7.5);
        float dz = abs(zs - zc) / depth_tol;
        float w_depth = exp(-dz * dz);
        float w = w_spatial * w_depth;
        ao_sum += texture(u_ssao, suv).r * w;
        w_sum += w;
    }

    float ao = ao_sum / max(w_sum, 1e-4);
    f_col = vec4(vec3(ao), 1.0);
}
"""

POST_FS_V6 = """
#version 330 core
in vec2 v_uv;

uniform sampler2D u_scene;
uniform sampler2D u_depth;
uniform sampler2D u_bloom;
uniform sampler2D u_ssao;

uniform float u_near;
uniform float u_far;
uniform float u_focus_dist;
uniform float u_focus_range;
uniform float u_dof_str;
uniform vec2 u_texel;

uniform float u_ssao_str;
uniform float u_chrom_ab;
uniform float u_speedlines_str;
uniform int u_impact_mode;
uniform float u_time;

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

float anime_speedlines(vec2 uv, float t) {
    // Aspect-corrected radial rays concentrated cleanly along outer frame border
    vec2 p = (uv - vec2(0.5)) * vec2(1.7778, 1.0);
    float r = length(p);
    float ang = atan(p.y, p.x);

    // 15fps sakuga snap cadence so action lines pop crisply instead of swimming
    float t_step = floor(t * 15.0) * 1.37;

    float a1 = ang * 44.0 + t_step;
    float a2 = ang * 89.0 - t_step * 1.73;
    float a3 = ang * 23.0 + t_step * 0.61;

    float n1 = fract(sin(floor(a1) * 127.1 + t_step * 31.7) * 43758.5453);
    float n2 = fract(sin(floor(a2) * 269.5 - t_step * 19.3) * 19283.7462);

    float f1 = 1.0 - abs(fract(a1) * 2.0 - 1.0);
    float f2 = 1.0 - abs(fract(a2) * 2.0 - 1.0);

    float inner1 = 0.36 + n1 * 0.34;
    float inner2 = 0.46 + n2 * 0.30;

    float tip1 = smoothstep(inner1, inner1 + 0.24, r);
    float tip2 = smoothstep(inner2, inner2 + 0.20, r);

    float line1 = smoothstep(1.0 - 0.32 * tip1, 1.0 - 0.08 * tip1, f1) * step(0.42, n1);
    float line2 = smoothstep(1.0 - 0.26 * tip2, 1.0 - 0.06 * tip2, f2) * step(0.35, n2);
    float coarse = smoothstep(0.58, 0.92, sin(a3) * 0.5 + 0.5) * smoothstep(0.55, 0.95, r) * 0.35;

    return clamp(max(line1, line2 * 0.85) + coarse, 0.0, 1.0) * smoothstep(0.32, 0.58, r);
}

void main() {
    float z0 = lin_depth(v_uv);
    float coc = clamp((abs(z0 - u_focus_dist) - 2.2) / max(u_focus_range, 0.25), 0.0, 1.0) * u_dof_str;

    // 1. Base HDR color + 12-tap smooth bokeh disc Depth of Field
    vec3 c0 = texture(u_scene, v_uv).rgb;
    vec3 col = c0;
    if (coc > 0.02) {
        vec2 dirs[12] = vec2[](
            vec2( 1.00,  0.00), vec2( 0.50,  0.87), vec2(-0.50,  0.87),
            vec2(-1.00,  0.00), vec2(-0.50, -0.87), vec2( 0.50, -0.87),
            vec2( 0.45,  0.26), vec2(-0.26,  0.45), vec2(-0.45, -0.26),
            vec2( 0.26, -0.45), vec2( 0.00,  0.65), vec2( 0.00, -0.65)
        );
        float rad = coc * 8.2;
        vec3 acc = c0;
        float wsum = 1.0;
        for (int i = 0; i < 12; ++i) {
            vec2 su = clamp(v_uv + dirs[i] * u_texel * rad, vec2(0.001), vec2(0.999));
            float zs = lin_depth(su);
            float w = (zs + 1.0 >= z0 || z0 > u_focus_dist) ? 1.0 : 0.35;
            acc += texture(u_scene, su).rgb * w;
            wsum += w;
        }
        col = acc / wsum;
    }

    // 2. Radial Chromatic Aberration (stronger toward edges, center stays razor-sharp)
    if (u_chrom_ab > 1e-5) {
        vec2 from_c = v_uv - vec2(0.5);
        float r_ca = length(from_c);
        vec2 ca_off = from_c * (u_chrom_ab * 2.2) * (0.40 + 1.40 * r_ca);
        vec3 c_r = texture(u_scene, clamp(v_uv + ca_off, vec2(0.001), vec2(0.999))).rgb;
        vec3 c_b = texture(u_scene, clamp(v_uv - ca_off, vec2(0.001), vec2(0.999))).rgb;
        col.r += (c_r.r - c0.r);
        col.b += (c_b.b - c0.b);
        col = max(col, vec3(0.0));
    }

    // 3. Luminance-Protected Contact SSAO (protects bright sclera & lit skin highlights!)
    float ao_raw = texture(u_ssao, v_uv).r;
    if (u_ssao_str > 1e-4 && u_impact_mode == 0) {
        float col_lum = dot(col, vec3(0.299, 0.587, 0.114));
        // High-luminance surfaces (sclera, teeth, bright toon skin highlights, neon) attenuate SSAO
        float lum_protect = 1.0 - smoothstep(0.62, 1.28, col_lum) * 0.78;
        float occ = (1.0 - clamp(ao_raw, 0.0, 1.0)) * clamp(u_ssao_str, 0.0, 1.25) * lum_protect;
        float ao_factor = clamp(1.0 - occ, 0.32, 1.0);
        // Subtle cool-neutral crease tint so contact shadows never look muddy
        col *= mix(vec3(0.92, 0.94, 1.02), vec3(1.0), ao_factor) * ao_factor;
    }

    // 4. HDR Bloom + Impact Flash
    vec3 bl = texture(u_bloom, v_uv).rgb;
    col += bl * 0.72;
    col += vec3(u_flash);

    // 5. Roblox Future ACES Filmic Tone Mapping
    col = col * 1.08;
    col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
    col = clamp(col, 0.0, 1.0);

    // 6. Punchy Roblox saturation, mood desat, frost tint & dramatic vignette
    col = clamp((col - 0.5) * 1.06 + 0.5, 0.0, 1.0);
    float l = dot(col, vec3(0.299, 0.587, 0.114));
    float sat = mix(1.18, 0.28, clamp(u_desat, 0.0, 1.0));
    col = clamp(mix(vec3(l), col, sat), 0.0, 1.0);
    col = mix(col, col * vec3(0.76, 0.80, 1.02), clamp(u_desat, 0.0, 1.0) * 0.45);
    col = mix(col, col * vec3(0.84, 0.98, 1.14), clamp(u_frost_tint, 0.0, 1.0));
    float vig_amt = 0.34 + u_vig_extra * 0.65;
    float vig = 1.0 - dot((v_uv - 0.5) * vec2(1.12, 0.92), (v_uv - 0.5) * vec2(1.12, 0.92)) * vig_amt;
    col *= clamp(vig, 0.42, 1.0);

    // 7. Procedural Radial Edge Anime Speedlines
    float sl = (u_speedlines_str > 1e-4 || u_impact_mode != 0)
        ? anime_speedlines(v_uv, u_time)
        : 0.0;

    if (u_impact_mode == 1 || u_impact_mode == 2) {
        // --- V7 MANGA-INK EDGE SAKUGA IMPACT FRAMES (Modes 1 & 2) ---
        // 3x3 Sobel on BOTH linearized u_depth AND un-bloomed Reinhard-compressed u_scene
        // (luminance + chroma) preserves razor-sharp facial lineart, eyes, hair, fedora,
        // scarf, armor emblems & Solar Sword without blowing out bright skin or crushing chests!
        vec2 step_uv = u_texel * 1.45;
        float is_sky = step(u_far * 0.85, z0);

        float gx_z = 0.0;
        float gy_z = 0.0;
        float gx_l = 0.0;
        float gy_l = 0.0;
        vec3 gx_c = vec3(0.0);
        vec3 gy_c = vec3(0.0);
        float l_center = 0.0;

        for (int ky = -1; ky <= 1; ++ky) {
            for (int kx = -1; kx <= 1; ++kx) {
                vec2 suv = clamp(v_uv + vec2(float(kx), float(ky)) * step_uv, vec2(0.001), vec2(0.999));
                // Relative normalized depth clamped to [0..2.5] so silhouettes stay bold & clean
                float z_rel = clamp(lin_depth(suv) / max(z0, 0.35), 0.0, 2.5);
                // Reinhard tone compression on raw u_scene preserves edges even in HDR brights!
                vec3 sc_raw = max(texture(u_scene, suv).rgb, vec3(0.0));
                vec3 sc_tm = sc_raw / (sc_raw + vec3(0.55));
                float sc_l = dot(sc_tm, vec3(0.299, 0.587, 0.114));
                if (kx == 0 && ky == 0) {
                    l_center = sc_l;
                }

                float wx = float(kx) * (ky == 0 ? 2.0 : 1.0);
                float wy = float(ky) * (kx == 0 ? 2.0 : 1.0);
                gx_z += z_rel * wx;
                gy_z += z_rel * wy;
                gx_l += sc_l * wx;
                gy_l += sc_l * wy;
                gx_c += sc_tm * wx;
                gy_c += sc_tm * wy;
            }
        }

        // Depth silhouette + interior geometry creases
        float edge_depth = length(vec2(gx_z, gy_z));
        float ink_depth = smoothstep(0.085, 0.24, edge_depth) * (1.0 - is_sky * 0.22);

        // Luminance + chromatic feature edges (eyes, brows, mouth, hair spikes, star emblem, sword)
        float edge_lum = length(vec2(gx_l, gy_l));
        float edge_col = sqrt(dot(gx_c, gx_c) + dot(gy_c, gy_c)) * 0.62;
        float ink_scene = smoothstep(0.11, 0.28, max(edge_lum * 1.18, edge_col)) * (1.0 - is_sky);

        float line_ink = clamp(max(ink_depth * 1.05, ink_scene), 0.0, 1.0);

        // Balanced 3-zone manga shading: crisp white highlights, directional cel-halftone mid-shadows,
        // and compact core blacks ONLY in true darkest crevices (zero solid-black chest blobs!)
        float deep_solid = (1.0 - smoothstep(0.13, 0.21, l_center)) * (1.0 - is_sky);

        // Resolution-independent 45-degree manga cel-halftone hatching (zero 1080p moire!)
        vec2 px = v_uv * vec2(1152.0, 648.0);
        float diag1 = sin((px.x * 0.72 + px.y * 0.72) * 1.08);
        float diag2 = sin((px.x * 0.72 - px.y * 0.72) * 1.08);
        float mid_shade = (1.0 - smoothstep(0.17, 0.54, l_center)) * (1.0 - is_sky);
        float hatch_primary = smoothstep(0.88 - mid_shade * 0.70, 0.96 - mid_shade * 0.62, diag1);
        float hatch_cross = smoothstep(
            0.92 - max(mid_shade - 0.46, 0.0) * 0.84,
            0.98 - max(mid_shade - 0.46, 0.0) * 0.76,
            diag2
        ) * smoothstep(0.44, 0.72, mid_shade);
        float halftone = clamp(
            max(hatch_primary, hatch_cross * 0.85) * smoothstep(0.08, 0.24, mid_shade),
            0.0, 1.0
        );

        float speed_ink = sl * max(u_speedlines_str, 0.72);

        if (u_impact_mode == 1) {
            // --- IMPACT FRAME 1: Crisp White Paper / Black Manga-Ink Lineart + Cel-Halftone ---
            float ink_m1 = clamp(
                max(max(line_ink, deep_solid * 0.94), max(halftone * 0.84, speed_ink)),
                0.0, 1.0
            );
            col = mix(vec3(0.99, 0.99, 1.0), vec3(0.02, 0.02, 0.03), ink_m1);
        } else {
            // --- IMPACT FRAME 2: True Inverted Black Void / White Manga-Ink Lineart + Cel-Halftone ---
            // Keep bloom core tight so energy crackles white without turning foreground hands into blobs
            float bloom_core = smoothstep(0.88, 1.50, dot(bl, vec3(0.333))) * 0.72;
            float white_ink = clamp(
                max(max(line_ink, deep_solid * 0.90), max(max(halftone * 0.84, speed_ink * 1.04), bloom_core)),
                0.0, 1.0
            );
            col = mix(vec3(0.02, 0.02, 0.03), vec3(0.99, 0.99, 1.0), white_ink);
        }

    } else if (u_speedlines_str > 1e-4) {
        // Normal color mode: crisp white radial action streaks around outer border
        col = mix(col, vec3(0.98, 0.99, 1.0), sl * clamp(u_speedlines_str, 0.0, 1.0) * 0.82);
    }

    f_col = vec4(col, 1.0);
}
"""


# ===========================================================================
# 4. V6 GPU POST-PROCESS PIPELINE (HALF-RES SSAO + BILATERAL BLUR + POST)
# ===========================================================================
class V6PostPipeline:
    """
    ModernGL OpenGL 3.3 Core V6 post-processing stack:
      1. Half-res 16-tap golden-angle spiral hemisphere SSAO from `scene_depth`
      2. Separable 9-tap depth-aware bilateral blur (H + V) into half-res FBOs
      3. Full-res composite: 12-tap DoF bokeh + radial Chromatic Aberration +
         luminance-protected SSAO + HDR Bloom + Roblox ACES + Anime Speedlines +
         2-mode B&W Sakuga Impact Frames.
    """

    def __init__(
        self,
        ctx: moderngl.Context,
        width: int,
        height: int,
        sw: int,
        sh: int,
    ) -> None:
        self.ctx = ctx
        self.width = int(width)
        self.height = int(height)
        self.sw = int(sw)
        self.sh = int(sh)
        self.ao_w = max(1, self.width // 2)
        self.ao_h = max(1, self.height // 2)
        self._released = False

        # Compile V6 post-process shader programs
        self.prog_ssao = ctx.program(vertex_shader=FS_QUAD_VS_V6, fragment_shader=SSAO_FS_V6)
        self.prog_ssao_blur = ctx.program(vertex_shader=FS_QUAD_VS_V6, fragment_shader=SSAO_BLUR_FS_V6)
        self.prog_post = ctx.program(vertex_shader=FS_QUAD_VS_V6, fragment_shader=POST_FS_V6)

        # Shared fullscreen triangle-pair VBO & VAOs
        quad_pts = np.array(
            [-1.0, -1.0, 1.0, -1.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, 1.0],
            dtype=np.float32,
        )
        self._fs_vbo = ctx.buffer(quad_pts.tobytes())
        self.vao_ssao = ctx.vertex_array(self.prog_ssao, [(self._fs_vbo, "2f", "in_pos")])
        self.vao_ssao_blur = ctx.vertex_array(self.prog_ssao_blur, [(self._fs_vbo, "2f", "in_pos")])
        self.vao_post = ctx.vertex_array(self.prog_post, [(self._fs_vbo, "2f", "in_pos")])

        # Half-res RGBA16F ping-pong SSAO FBOs (100% framebuffer-complete on AMD/NVIDIA/Intel)
        self.ssao_a = ctx.texture((self.ao_w, self.ao_h), 4, dtype="f2")
        self.ssao_b = ctx.texture((self.ao_w, self.ao_h), 4, dtype="f2")
        for tex in (self.ssao_a, self.ssao_b):
            tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            tex.repeat_x = False
            tex.repeat_y = False
        self.fbo_ssao_a = ctx.framebuffer(color_attachments=[self.ssao_a])
        self.fbo_ssao_b = ctx.framebuffer(color_attachments=[self.ssao_b])

    def run_post(
        self,
        scene_col: moderngl.Texture,
        scene_depth: moderngl.Texture,
        bloom_tex: moderngl.Texture,
        fbo_comp: moderngl.Framebuffer,
        near: float,
        far: float,
        focus_dist: float,
        focus_range: float,
        dof_str: float,
        pfx: PostFXParams,
        t: float = 0.0,
        fov: float = 42.0,
        frost_tint: float = 0.0,
    ) -> None:
        """Execute SSAO -> Bilateral Blur -> Final V6 Post-Process into `fbo_comp`."""
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)

        ssao_str = float(pfx.ssao_strength)
        impact_mode = int(pfx.impact_mode)

        # --- SUBPASS A: HALF-RES 16-TAP SPIRAL SSAO + DEPTH-AWARE BILATERAL BLUR ---
        if ssao_str > 1e-4 and impact_mode == 0:
            aspect = float(self.width) / max(1.0, float(self.height))
            tan_half_fov = math.tan(math.radians(float(fov)) * 0.5)

            # A1. Raw 16-tap spiral SSAO -> fbo_ssao_a
            self.fbo_ssao_a.use()
            self.ctx.viewport = (0, 0, self.ao_w, self.ao_h)
            scene_depth.use(0)
            ps = self.prog_ssao
            ps["u_depth"].value = 0
            ps["u_near"].value = float(near)
            ps["u_far"].value = float(far)
            ps["u_radius"].value = float(pfx.ssao_radius)
            ps["u_aspect"].value = aspect
            ps["u_tan_half_fov"].value = tan_half_fov
            ps["u_texel"].value = (1.0 / float(self.sw), 1.0 / float(self.sh))
            ps["u_ssao_texel"].value = (1.0 / float(self.ao_w), 1.0 / float(self.ao_h))
            self.vao_ssao.render()

            # A2. Horizontal depth-aware bilateral blur: ssao_a -> fbo_ssao_b
            self.fbo_ssao_b.use()
            self.ssao_a.use(0)
            scene_depth.use(1)
            pb = self.prog_ssao_blur
            pb["u_ssao"].value = 0
            pb["u_depth"].value = 1
            pb["u_near"].value = float(near)
            pb["u_far"].value = float(far)
            pb["u_dir"].value = (1.0 / float(self.ao_w), 0.0)
            self.vao_ssao_blur.render()

            # A3. Vertical depth-aware bilateral blur: ssao_b -> fbo_ssao_a
            self.fbo_ssao_a.use()
            self.ssao_b.use(0)
            scene_depth.use(1)
            pb["u_ssao"].value = 0
            pb["u_depth"].value = 1
            pb["u_dir"].value = (0.0, 1.0 / float(self.ao_h))
            self.vao_ssao_blur.render()
        else:
            # Neutral unoccluded white when SSAO is disabled or during B&W impact frames
            self.fbo_ssao_a.use()
            self.ctx.viewport = (0, 0, self.ao_w, self.ao_h)
            self.fbo_ssao_a.clear(1.0, 1.0, 1.0, 1.0)

        # --- SUBPASS B: FULL-RES DOF + CA + SSAO + BLOOM + ACES + SPEEDLINES + IMPACT ---
        fbo_comp.use()
        self.ctx.viewport = (0, 0, self.width, self.height)
        scene_col.use(0)
        scene_depth.use(1)
        bloom_tex.use(2)
        self.ssao_a.use(3)

        pp = self.prog_post
        pp["u_scene"].value = 0
        pp["u_depth"].value = 1
        pp["u_bloom"].value = 2
        pp["u_ssao"].value = 3
        pp["u_near"].value = float(near)
        pp["u_far"].value = float(far)
        pp["u_focus_dist"].value = float(focus_dist)
        pp["u_focus_range"].value = float(focus_range)
        pp["u_dof_str"].value = float(dof_str)
        pp["u_texel"].value = (1.0 / float(self.sw), 1.0 / float(self.sh))

        pp["u_ssao_str"].value = ssao_str
        pp["u_chrom_ab"].value = float(pfx.chrom_ab)
        pp["u_speedlines_str"].value = float(pfx.speedlines_str)
        pp["u_impact_mode"].value = impact_mode
        pp["u_time"].value = float(t)

        pp["u_flash"].value = float(pfx.flash)
        pp["u_desat"].value = float(pfx.desat)
        pp["u_vig_extra"].value = float(pfx.vig_extra)
        pp["u_frost_tint"].value = float(frost_tint)
        self.vao_post.render()

    def release(self) -> None:
        """Release all GPU FBOs, textures, VAOs, VBOs, and shader programs owned by this pipeline."""
        if self._released:
            return
        self._released = True
        for obj in (
            self.vao_ssao,
            self.vao_ssao_blur,
            self.vao_post,
            self._fs_vbo,
            self.prog_ssao,
            self.prog_ssao_blur,
            self.prog_post,
            self.fbo_ssao_a,
            self.fbo_ssao_b,
            self.ssao_a,
            self.ssao_b,
        ):
            try:
                obj.release()
            except Exception:
                pass


# ===========================================================================
# 5. V6 POST-FX DIRECTOR & CRITICALLY DAMPED SPRING CAMERA SHAKE
# ===========================================================================
def _scene_rim_profile(bid: str) -> Tuple[float, float, float, Tuple[float, float, float]]:
    """Return `(ssao_strength, ssao_radius, rim_strength, rim_col)` tuned to each V6 scene."""
    if bid in ("B001", "B002", "B006", "B007", "B008", "B009"):
        # Coliseo Celestial Sunset: warm golden-peach key rim separating Kiro's black suit cleanly
        return (0.62, 0.55, 0.48, (1.06, 0.86, 0.66))
    if bid in ("B004", "B005"):
        # Harbor Cafe Daylight: airy warm coastal daylight rim & lighter contact AO
        return (0.56, 0.50, 0.38, (0.98, 0.96, 0.88))
    if bid in ("B003", "B010", "B011", "B012"):
        # Guild Hall Marble Interior: crisp cool-silver studio key rim & grounded corner AO
        return (0.68, 0.58, 0.46, (0.84, 0.91, 1.08))
    return (0.65, 0.55, 0.42, (0.86, 0.91, 1.04))


def eval_post_fx_v6(bid: str, dt: float, dur: float, t: float) -> PostFXParams:
    """
    Evaluate frame-accurate V6 PostFXParams for block `bid` at local offset `dt` (block duration `dur`)
    and global timeline timestamp `t`:
      - B007 Swap Zap (`t_evt = dur * 0.42`) & B008 Gomita Slam (`t_evt = dur * 0.14`):
          * 1 frame [0 .. 1/30s): `impact_mode=1` (crisp white-bg / black-ink anime flash)
          * 1 frame [1/30 .. 2/30s): `impact_mode=2` (inverted black-bg / white-ink impact frame)
          * 3 frames [0 .. 3/30s): `hit_stop_t` locks simulation time at exact impact moment
          * Peak `chrom_ab=0.0045`, `speedlines_str=0.68` with crisp exponential decay tail
      - B002 Solar Cleave (`dt ≈ 0.68s`): subtle chromatic punch + brief kinetic speedlines
      - B010 Patch 2.0 Nerf (`dt >= dur * 0.48`): comic despair desaturation + heavy vignette
    """
    dur_safe = max(float(dur), 1e-4)
    dt_f = float(dt)
    t_f = float(t)

    ssao_str, ssao_rad, rim_str, rim_col = _scene_rim_profile(bid)
    pfx = PostFXParams(
        ssao_strength=ssao_str,
        ssao_radius=ssao_rad,
        rim_strength=rim_str,
        rim_col=rim_col,
    )

    # --- 1. SAKUGA IMPACT BEATS: B007 Swap Zap & B008 Gomita Slam ---
    if bid in ("B007", "B008"):
        t_evt = dur_safe * (B007_SWAP_FRAC if bid == "B007" else B008_SLAM_FRAC)
        rel = dt_f - t_evt
        if rel >= 0.0:
            # Exact 2-frame B&W Anime Impact Frames (at 30 fps)
            if rel < FRAME_DT_V6:
                pfx.impact_mode = 1
            elif rel < 2.0 * FRAME_DT_V6:
                pfx.impact_mode = 2
            else:
                pfx.impact_mode = 0

            # Exact 3-frame hit-stop simulation freeze right at the impact instant
            if rel < 3.0 * FRAME_DT_V6:
                t_evt_world = (t_f - dt_f) + t_evt + 0.002
                pfx.hit_stop_t = round(t_evt_world, 6)
                pfx.chrom_ab = 0.0045
                pfx.speedlines_str = 0.68
                pfx.rim_strength = 0.72
                pfx.rim_col = (0.76, 1.06, 1.18) if bid == "B007" else (0.64, 1.12, 0.78)
                # Hold flash at 0 during the two pure B&W frames, punch flash on frame 3 color burst
                if rel >= 2.0 * FRAME_DT_V6:
                    pfx.flash = 0.48 if bid == "B007" else 0.38
            else:
                tail = rel - 3.0 * FRAME_DT_V6
                if tail < 0.55:
                    pfx.chrom_ab = 0.0045 * math.exp(-tail * 9.5)
                    sl_main = 0.68 * math.exp(-tail * 6.5)
                    # B008 catapult launch carries subtle lingering speedlines as Dante flies skyward
                    sl_launch = (0.24 * math.exp(-tail * 2.6)) if bid == "B008" else 0.0
                    pfx.speedlines_str = max(sl_main, sl_launch)
                    flash_peak = 0.44 if bid == "B007" else 0.34
                    flash_dur = 0.20 if bid == "B007" else 0.18
                    if tail < flash_dur:
                        pfx.flash = flash_peak * (1.0 - tail / flash_dur)
                    # Smoothly blend energetic impact rim back to Coliseo sunset rim
                    blend = math.exp(-tail * 8.0)
                    imp_rim = (0.76, 1.06, 1.18) if bid == "B007" else (0.64, 1.12, 0.78)
                    pfx.rim_strength = rim_str + (0.72 - rim_str) * blend
                    pfx.rim_col = (
                        rim_col[0] + (imp_rim[0] - rim_col[0]) * blend,
                        rim_col[1] + (imp_rim[1] - rim_col[1]) * blend,
                        rim_col[2] + (imp_rim[2] - rim_col[2]) * blend,
                    )
                elif bid == "B008" and tail < 1.15:
                    pfx.speedlines_str = 0.24 * math.exp(-tail * 2.6)

    # --- 2. B002 SUBTLE SOLAR CLEAVE CHROMATIC PUNCH (dt ≈ 0.68s) ---
    elif bid == "B002":
        rel_c = dt_f - B002_CLEAVE_DT
        if -0.03 <= rel_c < 0.36:
            if rel_c < 0.0:
                env = (rel_c + 0.03) / 0.03
            else:
                env = math.exp(-rel_c * 9.0)
            pfx.chrom_ab = 0.0024 * env
            pfx.speedlines_str = 0.26 * env
            pfx.flash = 0.15 * env

    # --- 3. B010 COMIC DESPAIR DESAT & DRAMATIC VIGNETTE (dt >= dur * 0.48) ---
    elif bid == "B010":
        t_nerf = dur_safe * B010_DESPAIR_FRAC
        if dt_f >= t_nerf:
            u = min(1.0, (dt_f - t_nerf) / 0.18)
            ease = 1.0 - (1.0 - u) ** 3
            # Immediate punch at the exact nerf beat, deepening smoothly over 0.18s
            amt = 0.62 + 0.38 * ease
            pfx.desat = 0.54 * amt
            pfx.vig_extra = 0.44 * amt
            pfx.rim_col = (0.62, 0.70, 1.02)
            pfx.rim_strength = 0.50

    # --- 4. B011 BRIEF DEADPAN RESIDUAL BEFORE KIRO'S ANGRY POUT ERUPTION ---
    elif bid == "B011":
        if dt_f < dur_safe * 0.44:
            fade = 1.0 - max(0.0, (dt_f - dur_safe * 0.30) / max(0.05, dur_safe * 0.14))
            pfx.desat = 0.22 * fade
            pfx.vig_extra = 0.16 * fade

    return pfx


def _crit_damped_spring_shake(
    rel: float,
    amp_xy: float,
    amp_roll: float,
    omega: float,
    seed: float,
) -> Tuple[float, float, float]:
    """
    Critically damped spring impulse response `(dx, dy, roll_deg)` for `rel >= 0`.
    Uses envelope `(1 + omega*rel) * exp(-omega*rel)` paired with orthogonal spring axes
    for an immediate physical impact jolt that settles cleanly to zero with zero buzzing.
    """
    if rel < 0.0 or rel > 0.75:
        return (0.0, 0.0, 0.0)
    env = (1.0 + omega * rel) * math.exp(-omega * rel)
    kick = math.exp(-omega * 0.85 * rel)
    dx = amp_xy * env * math.sin(omega * 2.15 * rel + seed)
    dy = -amp_xy * 0.88 * kick * math.cos(omega * 2.55 * rel + seed * 0.7)
    roll = amp_roll * env * math.sin(omega * 1.85 * rel + seed * 1.3 + 0.6)
    return (float(dx), float(dy), float(roll))


def eval_spring_shake_v6(bid: str, dt: float, dur: float, t: float) -> Tuple[float, float, float]:
    """
    Evaluate additive critically damped spring camera shake `(dx, dy, roll_deg)`:
      - B007 Swap Zap (`t_evt = dur * 0.42`): sharp electric snap recoil
      - B008 Gomita Slam (`t_evt = dur * 0.14`): heavy vertical ground-slam jolt
      - B002 Solar Cleave (`dt ≈ 0.68s`): subtle blade-cleave recoil
    """
    dur_safe = max(float(dur), 1e-4)
    dt_f = float(dt)
    _ = t  # Kept in signature for interface uniformity

    if bid == "B007":
        return _crit_damped_spring_shake(
            dt_f - dur_safe * B007_SWAP_FRAC,
            amp_xy=0.18,
            amp_roll=2.4,
            omega=15.5,
            seed=0.55,
        )
    if bid == "B008":
        return _crit_damped_spring_shake(
            dt_f - dur_safe * B008_SLAM_FRAC,
            amp_xy=0.22,
            amp_roll=3.0,
            omega=14.0,
            seed=1.15,
        )
    if bid == "B002":
        return _crit_damped_spring_shake(
            dt_f - B002_CLEAVE_DT,
            amp_xy=0.075,
            amp_roll=1.05,
            omega=18.0,
            seed=0.80,
        )
    return (0.0, 0.0, 0.0)


__all__ = [
    "FPS_V6",
    "FRAME_DT_V6",
    "B002_CLEAVE_DT",
    "B007_SWAP_FRAC",
    "B008_SLAM_FRAC",
    "B010_DESPAIR_FRAC",
    "SCENE_VS_V6",
    "SCENE_FS_V6",
    "FS_QUAD_VS_V6",
    "SKY_FS_V7",
    "SSAO_FS_V6",
    "SSAO_BLUR_FS_V6",
    "POST_FS_V6",
    "V6PostPipeline",
    "eval_post_fx_v6",
    "eval_spring_shake_v6",
]
