"""
Parametric GPU Roblox Character Face & Expression Rig Engine (V4).
Upgrades the 3D engine specifically for expressive, fluid, multi-layered character faces:
  1. White-matte boundary de-haloing (`clean_decal_alpha`): eliminates pale fringes on tan Roblox skin
     while preserving rosy cheek blush, white sclera, teeth & cyan tears.
  2. Connected-component 4-layer facial decomposition (`eyes_base`, `brows`, `blink_lids`, `mouth`, `fx`):
     - Zero destructive rectangular slicing (preserves Nube's blush/lashes & Kiro's eyebrows during blinks/speech!).
     - Character-matched closed eyelids for ALL characters (Kiro, Dante, Beto, Nube, Rocco, Crowd).
     - Derived zero-slop presets built from each character's own illustrated features:
       `dante_laugh`, `dante_scream_panic`, `beto_smirk`, `beto_surprised`, `rocco_sympathetic`,
       `kiro_disbelief`, `kiro_sigh_closed`, `kiro_smirk_open`.
  3. Dedicated ModernGL GLSL shader (`prog_face`) compositing 5 VRAM texture layers in ONE draw call:
     - Live 2D eye-gaze tracking & micro-saccades (attenuated above cheek blush).
     - Smooth 30fps cushioned eyelid blink & independent single-eye wink (`blink_l`, `blink_r`).
     - Independent Left/Right 2D eyebrow translation, tilt & speech-accent bounce.
     - Continuous 30fps audio-envelope mouth squash/stretch over crisp illustrated phoneme mouths
       + rhythmic `<laugh>` and drooping `<sigh>` acting (strictly OFF during Kiro VO narration!).
     - Animated facial FX (`fx_sweat` sliding down temple, `fx_anger_vein` pulsing, `fx_gloom_scroll`)
       + dynamic 3D head skin tint modulation (pale blue-gray shock / warm flush).
  4. Multi-beat per-character Expression Director across all 12 demo blocks (B001..B012).
"""
from collections import deque
from dataclasses import dataclass
import math
import os
import numpy as np
import moderngl
from PIL import Image, ImageDraw

from roblox_r6_engine import ease_back_out, ease_cubic_out, ease_quad_out


# ===========================================================================
# 1. GLSL 3.30 CORE MULTI-LAYER PARAMETRIC FACIAL RIG SHADER
# ===========================================================================
FACE_RIG_VS = """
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

FACE_RIG_FS = """
#version 330 core
in vec3 v_wpos;
in vec3 v_wnorm;
in vec2 v_uv;
in vec4 v_lpos;

uniform sampler2D u_tex_eyes;
uniform sampler2D u_tex_blink;
uniform sampler2D u_tex_brows;
uniform sampler2D u_tex_mouth;
uniform sampler2D u_tex_fx;
uniform sampler2D u_shadow;

// Parametric GPU facial rig uniforms (UV convention: u=0 left, u=1 right, v=0 top, v=1 bottom)
uniform vec2 u_face_pop;      // (sx, sy) elastic squash/stretch around (0.5, 0.48)
uniform vec2 u_gaze;          // (shift_x right+, lift_y up+)
uniform vec2 u_eye_scale;     // (sx, sy) around eye centers
uniform vec2 u_eye_tremble;   // high-freq shock/cry micro-offset
uniform vec2 u_blink;         // (blink_l, blink_r) in [0..1]
uniform float u_eye_cy;       // normalized vertical eye center (~0.43)
uniform float u_brow_cy;      // normalized vertical brow center (~0.27)
uniform float u_mouth_cy;     // normalized vertical mouth center (~0.70)
uniform int u_has_sep_brows;  // 1 if brows are on u_tex_brows, 0 if fused in u_tex_eyes
uniform vec4 u_brow_l;        // (shift_x, lift_y, scale, rot_rad)
uniform vec4 u_brow_r;        // (shift_x, lift_y, scale, rot_rad)
uniform vec4 u_mouth_tr;      // (shift_x, lift_y, sx, sy)
uniform float u_mouth_rot;    // mouth tilt radians
uniform vec4 u_fx_tr;         // (shift_x, lift_y, scale, alpha)
uniform vec2 u_fx_pivot;      // normalized pivot for FX layer
uniform float u_blush_boost;  // extra warm cheek glow [0..1]
uniform float u_gloom_tint;   // forehead indigo shadow [0..1]

// Exact 3D scene lighting uniforms matching prog_scene!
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

vec2 xform_uv(vec2 uv, vec2 pivot, vec2 shift, vec2 sc, float rot_rad) {
    // Moving a feature RIGHT (+shift.x) and UP (+shift.y, smaller v) shifts sampling by (-shift.x, +shift.y)
    vec2 d = uv - vec2(shift.x, -shift.y) - pivot;
    float c = cos(-rot_rad);
    float s = sin(-rot_rad);
    vec2 r = vec2(d.x * c - d.y * s, d.x * s + d.y * c);
    return pivot + r / max(sc, vec2(0.05));
}

vec4 sample_clamped(sampler2D tex, vec2 uv) {
    if (uv.x < 0.003 || uv.x > 0.997 || uv.y < 0.003 || uv.y > 0.997) {
        return vec4(0.0);
    }
    return texture(tex, uv);
}

vec4 over_comp(vec4 dst, vec4 src) {
    float a = src.a + dst.a * (1.0 - src.a);
    if (a < 1e-4) return vec4(0.0);
    vec3 rgb = (src.rgb * src.a + dst.rgb * dst.a * (1.0 - src.a)) / a;
    return vec4(rgb, a);
}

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
    // 0. Global elastic face pop & micro-tremble
    vec2 uv = (v_uv - vec2(0.5, 0.48)) / max(u_face_pop, vec2(0.2)) + vec2(0.5, 0.48);
    uv -= vec2(u_eye_tremble.x, -u_eye_tremble.y);

    vec4 comp = vec4(0.0);

    // 1. Optional soft forehead gloom tint & warm cheek blush glow (subtle procedural underlayer)
    if (u_gloom_tint > 0.01) {
        float gf = (1.0 - smoothstep(0.08, 0.56, uv.y)) * smoothstep(0.04, 0.22, uv.x) * (1.0 - smoothstep(0.78, 0.96, uv.x));
        comp = over_comp(comp, vec4(0.18, 0.21, 0.42, gf * 0.44 * u_gloom_tint));
    }
    if (u_blush_boost > 0.01) {
        vec2 dl = (uv - vec2(0.22, 0.58)) / vec2(0.11, 0.055);
        vec2 dr = (uv - vec2(0.78, 0.58)) / vec2(0.11, 0.055);
        float bl = exp(-dot(dl, dl) * 1.4) + exp(-dot(dr, dr) * 1.4);
        comp = over_comp(comp, vec4(0.95, 0.45, 0.48, clamp(bl * 0.30 * u_blush_boost, 0.0, 0.45)));
    }

    // 2. EYES + CHEEKS + SMOOTH 30FPS ASYMMETRIC EYELID BLINK & GAZE
    float side_b = (uv.x < 0.5) ? u_blink.x : u_blink.y;
    vec2 eye_piv = vec2((uv.x < 0.5) ? 0.33 : 0.67, u_eye_cy);
    // Keep cheek blush anchored below v=0.52 while eyes/pupils track gaze & blink!
    float eye_zone = 1.0 - smoothstep(u_eye_cy + 0.08, u_eye_cy + 0.17, uv.y);
    vec2 gaze_eff = u_gaze * eye_zone;
    float brow_warp_y = 0.0;
    if (u_has_sep_brows == 0) {
        float upper_zone = 1.0 - smoothstep(0.22, 0.40, uv.y);
        brow_warp_y = ((uv.x < 0.5) ? u_brow_l.y : u_brow_r.y) * upper_zone;
    }
    float blink_sy = mix(1.0, max(0.20, 1.0 - side_b * 0.92), eye_zone);
    vec2 eye_sc = mix(vec2(1.0), u_eye_scale, eye_zone) * vec2(1.0, blink_sy);
    vec2 uv_eye = xform_uv(uv, eye_piv, gaze_eff + vec2(0.0, brow_warp_y), eye_sc, 0.0);
    vec4 col_open = sample_clamped(u_tex_eyes, uv_eye);

    vec4 col_eye = col_open;
    if (side_b > 0.30) {
        float b_mix = smoothstep(0.32, 0.72, side_b);
        vec2 uv_bl = xform_uv(uv, eye_piv, vec2(0.0, -0.008 * side_b + brow_warp_y), vec2(1.0, 0.92 + 0.08 * side_b), 0.0);
        vec4 col_cl = sample_clamped(u_tex_blink, uv_bl);
        // Crossfade open eyes -> closed eyelids seamlessly in eye zone while keeping lower cheeks intact!
        float m = b_mix * eye_zone;
        vec4 pre_open = vec4(col_open.rgb * col_open.a, col_open.a);
        vec4 pre_cl   = vec4(col_cl.rgb * col_cl.a, col_cl.a);
        vec4 pre_mix  = mix(pre_open, pre_cl, m);
        col_eye = (pre_mix.a > 1e-4) ? vec4(pre_mix.rgb / pre_mix.a, pre_mix.a) : vec4(0.0);
    }
    comp = over_comp(comp, col_eye);

    // 3. INDEPENDENT LEFT & RIGHT EYEBROWS (2D LIFT, TILT & SCALE!)
    if (u_has_sep_brows == 1) {
        bool is_left = (uv.x < 0.5);
        vec4 bp = is_left ? u_brow_l : u_brow_r;
        vec2 piv = vec2(is_left ? 0.32 : 0.68, u_brow_cy);
        vec2 uv_b = xform_uv(uv, piv, vec2(bp.x, bp.y), vec2(bp.z), bp.w);
        if ((is_left && uv_b.x <= 0.51) || (!is_left && uv_b.x >= 0.49)) {
            comp = over_comp(comp, sample_clamped(u_tex_brows, uv_b));
        }
    }

    // 4. CONTINUOUS 30FPS PARAMETRIC MOUTH LAYER
    vec2 uv_m = xform_uv(uv, vec2(0.50, u_mouth_cy), u_mouth_tr.xy, u_mouth_tr.zw, u_mouth_rot);
    comp = over_comp(comp, sample_clamped(u_tex_mouth, uv_m));

    // 5. ANIMATED FACIAL FX LAYER (SLIDING SWEAT DROP / PULSING ANGER VEIN / GLOOM SCROLL)
    if (u_fx_tr.w > 0.01) {
        vec2 uv_fx = xform_uv(uv, u_fx_pivot, u_fx_tr.xy, vec2(u_fx_tr.z), 0.0);
        vec4 cfx = sample_clamped(u_tex_fx, uv_fx);
        cfx.a *= u_fx_tr.w;
        comp = over_comp(comp, cfx);
    }

    if (comp.a < 0.03) discard;

    // 6. AUTHENTIC ROBLOX TOON DECAL LIGHTING FLOOR (WHITE SCLERA & TEETH STAY CRISP, ZERO MUDDY GRAY!)
    vec3 N = normalize(v_wnorm);
    if (!gl_FrontFacing) N = -N;
    vec3 V = normalize(u_cam_pos - v_wpos);
    vec3 L = normalize(u_sun_dir);

    float hemi = N.y * 0.5 + 0.5;
    vec3 amb = mix(u_gnd_amb, u_sky_amb, hemi);
    float ndl = max(dot(N, L), 0.0);
    float sh = mix(0.26, 1.0, calc_shadow(v_lpos, N, L));
    vec3 diff = u_sun_col * ndl * sh;
    vec3 H = normalize(L + V);
    float spec = pow(max(dot(N, H), 0.0), 32.0) * 0.04 * sh;
    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0) * 0.14;
    vec3 rim_col = mix(u_sky_amb, u_sun_col, 0.5) * rim;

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

    vec3 raw_light = amb + diff + pts;
    vec3 toon_light = min(max(raw_light, vec3(0.87, 0.84, 0.83)), vec3(1.14));
    vec3 lit = comp.rgb * toon_light + vec3(spec) * u_sun_col + rim_col * 0.45 + comp.rgb * 0.04;
    float dist_cam = max(0.0, length(u_cam_pos - v_wpos) - 26.0);
    float fog_f = 1.0 - exp(-pow(dist_cam * u_fog_density, 2.0));
    lit = mix(lit, u_fog_col, clamp(fog_f, 0.0, 0.55));
    f_col = vec4(lit, comp.a);
}
"""


# ===========================================================================
# 2. WHITE-MATTE DE-HALOING & CONNECTED-COMPONENT 4-LAYER DECOMPOSITION
# ===========================================================================
def clean_decal_alpha(arr: np.ndarray) -> np.ndarray:
    """
    Remove faint white background halos on outer anti-aliased border pixels (`8 < a < 245`
    adjacent to transparent background) while preserving soft rosy cheek blush & white sclera/teeth.
    """
    out = arr.astype(np.float32).copy()
    a = out[:, :, 3] / 255.0
    trans = a < 0.06

    # 2px dilation of transparent background to find ONLY outer stroke boundaries!
    near_trans = trans.copy()
    for _ in range(2):
        nt = near_trans.copy()
        nt[1:, :] |= near_trans[:-1, :]
        nt[:-1, :] |= near_trans[1:, :]
        nt[:, 1:] |= near_trans[:, :-1]
        nt[:, :-1] |= near_trans[:, 1:]
        near_trans = nt

    r, g, b = out[:, :, 0], out[:, :, 1], out[:, :, 2]
    is_pink_blush = (r - g > 26.0) & (r > 175.0) & (a < 0.88)
    border_semi = near_trans & (a > 0.04) & (a < 0.96) & (~is_pink_blush)

    if np.any(border_semi):
        w = 1.0 - a[border_semi]
        denom = np.maximum(a[border_semi], 0.22)
        for ch in range(3):
            c = out[:, :, ch][border_semi]
            # Un-premultiply white matte cleanly on outer AA fringes
            c_clean = np.clip((c - w * 248.0) / denom, 0.0, 255.0)
            out[:, :, ch][border_semi] = c_clean
        # Gently tighten ultra-faint halo alpha below 0.14 on outer edges
        a_b = a[border_semi]
        out[:, :, 3][border_semi] = np.clip(np.where(a_b < 0.15, a_b * 0.55, a_b) * 255.0, 0.0, 255.0)

    out[:, :, 3] = np.where(out[:, :, 3] < 6.0, 0.0, out[:, :, 3])
    return np.clip(out, 0, 255).astype(np.uint8)


def _label_components_fast(mask: np.ndarray):
    """Fast 8-connected component labeling at half-res (256x256 -> upsampled to 512x512)."""
    h, w = mask.shape
    small = mask[::2, ::2]
    sh, sw = small.shape
    lab = np.zeros((sh, sw), dtype=np.int32)
    cur = 0
    ys, xs = np.where(small)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0] != 0:
            continue
        cur += 1
        q = deque([(int(y0), int(x0))])
        lab[y0, x0] = cur
        while q:
            y, x = q.popleft()
            for dy in (-1, 0, 1):
                ny = y + dy
                if ny < 0 or ny >= sh:
                    continue
                for dx in (-1, 0, 1):
                    nx = x + dx
                    if 0 <= nx < sw and small[ny, nx] and lab[ny, nx] == 0:
                        lab[ny, nx] = cur
                        q.append((ny, nx))
    full_lab = np.repeat(np.repeat(lab, 2, axis=0), 2, axis=1)
    return full_lab, cur


def _strip_attached_cyan_sweat(arr: np.ndarray) -> np.ndarray:
    """
    On panic/shock faces where a cyan sweat drop touches the right temple/brow (`x > 362, y < 238`),
    strip the cyan fill & its thin outer border cleanly so our animated GPU `fx_sweat` replaces it!
    """
    out = arr.copy()
    r = out[:, :, 0].astype(np.int16)
    g = out[:, :, 1].astype(np.int16)
    b = out[:, :, 2].astype(np.int16)
    a = out[:, :, 3]
    yy, xx = np.mgrid[0:512, 0:512]
    # Pure cyan interior of the sweat drop in the upper-right temple
    cyan_core = (xx > 356) & (yy < 238) & (a > 24) & ((b - r) > 22) & (b > 135)
    if np.count_nonzero(cyan_core) < 40:
        return out
    # Dilate cyan core by 6px to include its outline + specular highlight, while protecting dark-brown brows/eyelashes!
    mask = cyan_core.copy()
    for _ in range(7):
        m2 = mask.copy()
        m2[1:, :] |= mask[:-1, :]
        m2[:-1, :] |= mask[1:, :]
        m2[:, 1:] |= mask[:, :-1]
        m2[:, :-1] |= mask[:, 1:]
        mask = m2
    # Protect warm dark brown brow/eye strokes (`r > b + 8` and dark) that touch the left edge of the drop
    warm_stroke = (r - b > 10) & (r < 125) & (xx < 395)
    erase = mask & (~warm_stroke)
    out[erase] = 0
    return out


def _build_closed_lid_layer(char_id: str, base_eyes: np.ndarray,
                            kiro_wink_arr: np.ndarray = None,
                            nube_blink_arr: np.ndarray = None,
                            beto_laugh_arr: np.ndarray = None) -> np.ndarray:
    """
    Construct authentic character-matched closed-eyelid blink texture (`eyes_only` WITHOUT eyebrows/mouth!)
    preserving rosy cheek blush so 30fps cushioned blinking looks natural on EVERY character!
    """
    if char_id == "nube" and nube_blink_arr is not None:
        return nube_blink_arr.copy()

    # Keep pink cheek blush components from base_eyes!
    out = np.zeros((512, 512, 4), dtype=np.uint8)
    lab, n = _label_components_fast(base_eyes[:, :, 3] > 20)
    for k in range(1, n + 1):
        m = (lab == k) & (base_eyes[:, :, 3] > 6)
        ys, xs = np.where(m)
        if len(xs) < 20:
            continue
        r, g, b = base_eyes[ys, xs, 0].mean(), base_eyes[ys, xs, 1].mean(), base_eyes[ys, xs, 2].mean()
        cy = float(ys.mean())
        # Keep rosy cheek blush ovals (`R - B > 45`, `cy > 235`) intact during blinks!
        if (r - b > 45.0) and (r > 180.0) and (cy > 230.0):
            out[m] = base_eyes[m]

    # For fused-brow characters like Rocco, preserve upper silver eyebrows (`y < 194`) on blink!
    if char_id == "rocco":
        brow_band = base_eyes[:194, :, :]
        bm = brow_band[:, :, 3] > 6
        out[:194, :, :][bm] = brow_band[bm]

    if char_id == "kiro" and kiro_wink_arr is not None:
        # Extract Kiro's exact artist-illustrated closed right eye arc from kiro_wink!
        sub = kiro_wink_arr[175:260, 276:412, :]
        ys, xs = np.where(sub[:, :, 3] > 28)
        if len(xs) > 10:
            y0, y1 = max(0, int(ys.min()) - 2), min(sub.shape[0], int(ys.max()) + 3)
            x0, x1 = max(0, int(xs.min()) - 2), min(sub.shape[1], int(xs.max()) + 3)
            eye_r = Image.fromarray(sub[y0:y1, x0:x1], mode="RGBA")
            bw, bh = int(round(eye_r.size[0] * 0.96)), int(round(eye_r.size[1] * 0.80))
            eye_r = eye_r.resize((bw, bh), Image.Resampling.LANCZOS)
            eye_l = eye_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            canvas = Image.fromarray(out, mode="RGBA")
            canvas.alpha_composite(eye_l, (158 - bw // 2, 224 - bh // 2))
            canvas.alpha_composite(eye_r, (354 - bw // 2, 224 - bh // 2))
            return np.array(canvas, dtype=np.uint8)

    if char_id == "beto" and beto_laugh_arr is not None:
        # Use Beto's artist-illustrated closed eye crescents from beto_laugh, inverted gently downward for calm blink
        sub = beto_laugh_arr[198:258, 66:206, :]
        ys, xs = np.where(sub[:, :, 3] > 28)
        if len(xs) > 10:
            y0, y1 = max(0, int(ys.min()) - 2), min(sub.shape[0], int(ys.max()) + 3)
            x0, x1 = max(0, int(xs.min()) - 2), min(sub.shape[1], int(xs.max()) + 3)
            lid_l = Image.fromarray(sub[y0:y1, x0:x1], mode="RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            lid_r = lid_l.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            canvas = Image.fromarray(out, mode="RGBA")
            lw, lh = lid_l.size
            canvas.alpha_composite(lid_l, (144 - lw // 2, 248 - lh // 2))
            canvas.alpha_composite(lid_r, (368 - lw // 2, 248 - lh // 2))
            return np.array(canvas, dtype=np.uint8)

    # Clean supersampled 2x tapered espresso-brown curved eyelid arcs for Dante, Rocco, Crowd!
    im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lid_col = (52, 28, 22, 255) if char_id != "rocco" else (58, 42, 40, 255)
    cre_col = (146, 94, 72, 195)
    cy = 505 if char_id == "dante" else (486 if char_id == "rocco" else 512)
    for side, cx in ((-1, 290), (1, 734)):
        pts_top = []
        pts_bot = []
        for s in range(21):
            u = (s / 20.0) * 2.0 - 1.0  # -1..+1
            px = cx + u * 136.0
            curve = (1.0 - u * u) * 28.0
            thick = 16.0 * (1.0 - 0.55 * u * u) + 5.0
            # Slight downward gentle blink arc
            py = cy + curve
            pts_top.append((px, py - thick * 0.55))
            pts_bot.append((px, py + thick * 0.45))
        d.polygon(pts_top + list(reversed(pts_bot)), fill=lid_col)
        # Subtle warm upper eyelid crease above the closed lash
        c_pts = [(cx + ((s / 12.0) * 2.0 - 1.0) * 86.0, cy - 38.0 - (1.0 - ((s / 12.0) * 2.0 - 1.0) ** 2) * 14.0)
                 for s in range(13)]
        d.line(c_pts, fill=cre_col, width=7, joint="curve")
    lid_512 = im.resize((512, 512), Image.Resampling.LANCZOS)
    canvas = Image.fromarray(out, mode="RGBA")
    canvas.alpha_composite(lid_512, (0, 0))
    return np.array(canvas, dtype=np.uint8)


def _build_happy_squint_lids(char_id: str) -> np.ndarray:
    """Clean upward-curved laughing crescent lids for Dante's mocking laugh (`dante_laugh`)."""
    im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lid_col = (48, 24, 20, 255)
    cy = 505
    for cx in (296, 728):
        pts_top, pts_bot = [], []
        for s in range(21):
            u = (s / 20.0) * 2.0 - 1.0
            px = cx + u * 132.0
            arch = (1.0 - u * u) * 58.0
            thick = 24.0 * (1.0 - 0.45 * u * u) + 7.0
            py = cy - arch
            pts_top.append((px, py - thick * 0.5))
            pts_bot.append((px, py + thick * 0.5))
        d.polygon(pts_top + list(reversed(pts_bot)), fill=lid_col)
    return np.array(im.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.uint8)


def _make_fx_anger_vein() -> np.ndarray:
    """Crisp 2x supersampled anime/Roblox crimson temple anger vein (💢) at (390, 134)."""
    im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = 780, 268
    fill_c = (232, 48, 56, 255)
    out_c = (68, 20, 24, 255)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        # 4 sharp inward-curving corner brackets forming the classic comic anger pop!
        p0 = (cx + sx * 12, cy + sy * 58)
        p1 = (cx + sx * 22, cy + sy * 22)
        p2 = (cx + sx * 58, cy + sy * 12)
        pts = []
        for k in range(13):
            t = k / 12.0
            u = 1.0 - t
            x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        d.line(pts, fill=out_c, width=22, joint="curve")
        d.line(pts, fill=fill_c, width=11, joint="curve")
    return np.array(im.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.uint8)


def _make_fx_gloom_scroll() -> np.ndarray:
    """Vertical anime gloom lines across the forehead (`y = 32..248`) for scrolling soul-pale animation."""
    arr = np.zeros((512, 512, 4), dtype=np.uint8)
    im = Image.fromarray(arr, mode="RGBA")
    d = ImageDraw.Draw(im)
    for idx, xx in enumerate(range(84, 434, 20)):
        h = 148 + ((idx * 43) % 68)
        side_w = min(1.0, min(xx - 52, 460 - xx) / 52.0)
        for yy in range(28, 28 + h, 4):
            u = (yy - 28) / float(h)
            a = int(175 * (1.0 - u) * max(0.0, side_w))
            d.rectangle((xx, yy, xx + 4, min(28 + h, yy + 4)), fill=(28, 32, 74, a))
    return np.array(im, dtype=np.uint8)


def _normalize_mouth_layer(mouth_arr: np.ndarray, target_cy: int = 358) -> np.ndarray:
    """Center a mouth sprite cleanly around canonical anchor `(256, target_cy)` so 30fps lip-sync never jumps!"""
    ys, xs = np.where(mouth_arr[:, :, 3] > 28)
    if len(xs) < 12:
        return np.zeros((512, 512, 4), dtype=np.uint8)
    y0, y1 = max(0, int(ys.min()) - 2), min(512, int(ys.max()) + 3)
    x0, x1 = max(0, int(xs.min()) - 2), min(512, int(xs.max()) + 3)
    spr = Image.fromarray(mouth_arr[y0:y1, x0:x1], mode="RGBA")
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sw, sh = spr.size
    left = max(8, min(504 - sw, 256 - sw // 2))
    top = max(210, min(504 - sh, target_cy - sh // 2))
    out.alpha_composite(spr, (left, top))
    return np.array(out, dtype=np.uint8)


def decompose_face_decal(key: str, raw_arr: np.ndarray):
    """
    Decompose a single 512x512 decal into clean `(eyes_base, brows, mouth, sweat_opt, has_sep_brows, meta)`
    using exact 8-connected alpha components (zero rectangular clipping of blush, lashes or tears!).
    """
    arr = clean_decal_alpha(raw_arr)
    sweat_arr = None

    # 1. Strip any cyan temple sweat drop so the GPU FX layer animates it cleanly!
    if any(tag in key for tag in ("shock", "panic")):
        if key == "kiro_jawdrop_shock":
            # Pure isolated sweat drop — extract before removing!
            lab0, n0 = _label_components_fast(arr[:, :, 3] > 20)
            for k in range(1, n0 + 1):
                m = (lab0 == k) & (arr[:, :, 3] > 6)
                ys, xs = np.where(m)
                if len(xs) < 30:
                    continue
                cx, cy = float(xs.mean()), float(ys.mean())
                r_m, b_m = arr[ys, xs, 0].mean(), arr[ys, xs, 2].mean()
                if cx > 340 and cy < 220 and (b_m - r_m > 25):
                    sweat_arr = np.zeros((512, 512, 4), dtype=np.uint8)
                    sweat_arr[m] = arr[m]
                    arr[m] = 0
        else:
            arr = _strip_attached_cyan_sweat(arr)

    eyes = np.zeros((512, 512, 4), dtype=np.uint8)
    brows = np.zeros((512, 512, 4), dtype=np.uint8)
    mouth = np.zeros((512, 512, 4), dtype=np.uint8)

    lab, n = _label_components_fast(arr[:, :, 3] > 20)
    brow_count = 0
    no_brow_sep = key in ("kiro_soul_pale", "kiro_happy_squint", "kiro_smug")

    eye_ys = []
    brow_ys = []
    mouth_ys = []

    for k in range(1, n + 1):
        m = (lab == k) & (arr[:, :, 3] > 6)
        ys, xs = np.where(m)
        if len(xs) < 8:
            continue
        ymin, ymax = int(ys.min()), int(ys.max())
        xmin, xmax = int(xs.min()), int(xs.max())
        cx, cy = float(xs.mean()), float(ys.mean())
        h_c = ymax - ymin
        r_m = float(arr[ys, xs, 0].mean())
        b_m = float(arr[ys, xs, 2].mean())

        is_pink_blush = (r_m - b_m > 58.0) and (r_m > 195.0) and (cx < 168.0 or cx > 344.0)
        is_cyan_tear = (b_m - r_m > 20.0) and (cx < 180.0 or cx > 332.0)

        # Mouth + lower-lip chin shadow + smile dimples (strictly avoids blush & side tears!)
        is_mouth = (
            (not is_pink_blush)
            and (not is_cyan_tear)
            and (150.0 <= cx <= 362.0)
            and (ymin >= 242)
            and (cy >= 294.0)
            and not (key == "dante_defeated" and cx > 400.0)
        )
        # Cleanly detached eyebrows above eyes
        is_brow = (
            (not no_brow_sep)
            and (not is_mouth)
            and (not is_pink_blush)
            and (not is_cyan_tear)
            and (h_c <= 84)
            and (
                (ymax <= 212 and cy <= 196.0)
                or (key == "dante_smug" and ymin <= 168 and ymax <= 238 and cy <= 198.0)
            )
        )

        if is_mouth:
            mouth[m] = arr[m]
            mouth_ys.append(cy)
        elif is_brow:
            brows[m] = arr[m]
            brow_ys.append(cy)
            brow_count += 1
        else:
            eyes[m] = arr[m]
            if not is_pink_blush and 130.0 <= cy <= 320.0:
                eye_ys.append(cy)

    has_sep_brows = (brow_count >= 2)
    if not has_sep_brows and brow_count > 0:
        # If only 1 brow was detached (e.g. rocco_wise where right brow touches lash), merge back so both move consistently!
        m_b = brows[:, :, 3] > 0
        eyes[m_b] = brows[m_b]
        brows[:] = 0

    meta = {
        "eye_cy": (float(np.mean(eye_ys)) / 512.0) if eye_ys else 0.44,
        "brow_cy": (float(np.mean(brow_ys)) / 512.0) if brow_ys else 0.27,
        "mouth_cy": (float(np.mean(mouth_ys)) / 512.0) if mouth_ys else 0.70,
    }
    return eyes, brows, mouth, sweat_arr, has_sep_brows, meta


# ===========================================================================
# 3. PARAMETRIC FACE RIG STATE & MODERNGL MULTI-LAYER RENDERER
# ===========================================================================
@dataclass
class FaceRigState:
    expr: str = "kiro_smug"
    mouth_key: str = ""            # Empty => use expr's native mouth; else override (visemes/emotion!)
    blink_l: float = 0.0           # 0=open .. 1=closed
    blink_r: float = 0.0
    gaze_x: float = 0.0            # +right, -left in UV space (~±0.025)
    gaze_y: float = 0.0            # +up, -down in UV space (~±0.020)
    eye_sx: float = 1.0
    eye_sy: float = 1.0
    eye_tremble_x: float = 0.0
    eye_tremble_y: float = 0.0
    # Left & Right Brow transforms: (shift_x, lift_y, scale, rot_deg)
    brow_l: tuple = (0.0, 0.0, 1.0, 0.0)
    brow_r: tuple = (0.0, 0.0, 1.0, 0.0)
    # Continuous 30fps Mouth transform: (shift_x, lift_y, sx, sy, rot_deg)
    mouth_dx: float = 0.0
    mouth_dy: float = 0.0
    mouth_sx: float = 1.0
    mouth_sy: float = 1.0
    mouth_rot: float = 0.0
    # Animated Facial FX overlay: 'none' | 'sweat' | 'anger_vein' | 'gloom'
    fx_kind: str = "none"
    fx_dx: float = 0.0
    fx_dy: float = 0.0
    fx_scale: float = 1.0
    fx_alpha: float = 0.0
    # Global elastic pop, cheek blush boost, forehead gloom, and 3D head skin tint!
    face_pop: float = 0.0
    blush_boost: float = 0.0
    gloom_tint: float = 0.0
    skin_tint: tuple = (1.0, 1.0, 1.0)


class RobloxFaceRig:
    """
    GPU-accelerated 5-layer Roblox Facial Rig manager.
    Loads, cleans, and decomposes every character decal ONCE into VRAM textures,
    and renders all queued character faces in a single GLSL `prog_face` pass per frame!
    """

    def __init__(self, ctx: moderngl.Context, face_wrap_vbo_mesh_ref=None):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=FACE_RIG_VS, fragment_shader=FACE_RIG_FS)
        self.vao_face = None
        self.layers = {}          # expr_key -> dict(eyes_tex, blink_tex, brows_tex, mouth_tex, has_sep_brows, meta)
        self.mouths = {}          # mouth_key -> gl_tex
        self.mouths_cpu = {}      # mouth_key -> 512x512 RGBA for QA sheet
        self.fx_tex = {}          # 'none' | 'sweat' | 'anger_vein' | 'gloom' -> gl_tex
        self._load_all_layers()

    def bind_face_mesh(self, face_wrap_arr: np.ndarray):
        vbo = self.ctx.buffer(face_wrap_arr.tobytes())
        self.vao_face = self.ctx.vertex_array(
            self.prog, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")]
        )

    def _upload(self, rgba: np.ndarray, mipmap: bool = True):
        h, w, _ = rgba.shape
        t = self.ctx.texture((w, h), 4, rgba.tobytes())
        t.repeat_x = False
        t.repeat_y = False
        if mipmap:
            t.build_mipmaps()
            t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        else:
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
        return t

    def _load_all_layers(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        v5_dir = os.path.join(base_dir, "faces_ugc_v5")
        v2_dir = os.path.join(base_dir, "faces_ugc_v2")
        pro_dir = v5_dir if os.path.isdir(v5_dir) else v2_dir
        empty_arr = np.zeros((512, 512, 4), dtype=np.uint8)
        self.empty_tex = self._upload(empty_arr, mipmap=False)

        raw = {}
        for fn in sorted(os.listdir(pro_dir)):
            if fn.endswith(".png"):
                key = os.path.splitext(fn)[0]
                im = Image.open(os.path.join(pro_dir, fn)).convert("RGBA")
                if im.size != (512, 512):
                    im = im.resize((512, 512), Image.Resampling.LANCZOS)
                raw[key] = np.array(im, dtype=np.uint8)

        decomposed = {}
        sweat_arr = None
        for key, arr in raw.items():
            eyes, brows, mouth, sw, has_b, meta = decompose_face_decal(key, arr)
            decomposed[key] = (eyes, brows, mouth, has_b, meta)
            if sw is not None:
                sweat_arr = sw

        # If V5 decals intentionally have no baked sweat drop, extract crisp cyan sweat drop from V2 sheet!
        if sweat_arr is None:
            v2_sw_p = os.path.join(v2_dir, "kiro_jawdrop_shock.png")
            if os.path.exists(v2_sw_p):
                im_sw = Image.open(v2_sw_p).convert("RGBA").resize((512, 512), Image.Resampling.LANCZOS)
                _, _, _, sw2, _, _ = decompose_face_decal("kiro_jawdrop_shock", np.array(im_sw, dtype=np.uint8))
                if sw2 is not None:
                    sweat_arr = sw2

        # Character-level reference closed eyelids (preserving blush, zero eyebrow erasure!)
        kiro_wink_eyes = decomposed["kiro_wink"][0] if "kiro_wink" in decomposed else None
        nube_blink_eyes = decomposed["nube_blink"][0] if "nube_blink" in decomposed else None
        beto_laugh_eyes = decomposed["beto_laugh"][0] if "beto_laugh" in decomposed else None

        char_blinks = {}
        for cid, sample_k in (
            ("kiro", "kiro_open_curious"),
            ("nube", "nube_happy"),
            ("beto", "beto_chill"),
            ("dante", "dante_smug"),
            ("rocco", "rocco_wise"),
            ("crowd", "crowd_ugc_0"),
        ):
            base_e = decomposed[sample_k][0] if sample_k in decomposed else empty_arr
            bl_arr = _build_closed_lid_layer(
                cid, base_e,
                kiro_wink_arr=kiro_wink_eyes,
                nube_blink_arr=nube_blink_eyes,
                beto_laugh_arr=beto_laugh_eyes,
            )
            char_blinks[cid] = (bl_arr, self._upload(bl_arr))

        # Upload all base decomposed expressions
        for key, (eyes, brows, mouth, has_b, meta) in decomposed.items():
            cid = key.split("_")[0]
            bl_arr, bl_tex = char_blinks.get(cid, char_blinks["crowd"])
            # For Kiro faces without blush (sideeye_sus, jawdrop_shock), keep blush-free clean blink!
            if cid == "kiro" and key in ("kiro_sideeye_sus", "kiro_jawdrop_shock"):
                bl_clean = bl_arr.copy()
                bl_clean[260:, :, :] = 0
                bl_tex = self._upload(bl_clean)
            m_tex = self._upload(mouth)
            self.mouths[key] = m_tex
            self.mouths_cpu[key] = mouth
            self.layers[key] = {
                "eyes_tex": self._upload(eyes),
                "blink_tex": bl_tex,
                "brows_tex": self._upload(brows) if has_b else self.empty_tex,
                "mouth_tex": m_tex,
                "has_sep_brows": has_b,
                "meta": meta,
                "cpu": (eyes, bl_arr, brows, mouth),
            }

        # Register normalized viseme mouths per character so lip-sync swaps stay 100% pixel-anchored!
        def _reg_norm_mouth(mname: str, src_key: str, cy: int = 360, sx: float = 1.0, sy: float = 1.0):
            if src_key not in decomposed:
                return
            m_arr = _normalize_mouth_layer(decomposed[src_key][2], target_cy=cy)
            if abs(sx - 1.0) > 0.01 or abs(sy - 1.0) > 0.01:
                ys, xs = np.where(m_arr[:, :, 3] > 20)
                if len(xs) > 10:
                    y0, y1 = int(ys.min()), int(ys.max()) + 1
                    x0, x1 = int(xs.min()), int(xs.max()) + 1
                    spr = Image.fromarray(m_arr[y0:y1, x0:x1], mode="RGBA")
                    nw = max(16, int(round(spr.size[0] * sx)))
                    nh = max(12, int(round(spr.size[1] * sy)))
                    spr = spr.resize((nw, nh), Image.Resampling.LANCZOS)
                    c = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
                    c.alpha_composite(spr, (256 - nw // 2, cy - nh // 2))
                    m_arr = np.array(c, dtype=np.uint8)
            self.mouths[mname] = self._upload(m_arr)
            self.mouths_cpu[mname] = m_arr

        # Kiro normalized visemes (proportional compact chibi mouths — never shrinking angry mouths to dots!)
        _reg_norm_mouth("kiro__closed", "kiro_disbelief", 358, 1.00, 1.00)
        _reg_norm_mouth("kiro__smirk",  "kiro_smug",      352, 0.90, 0.90)
        _reg_norm_mouth("kiro__small",  "kiro_starry_hype", 358, 0.72, 0.62)
        _reg_norm_mouth("kiro__open",   "kiro_starry_hype", 360, 0.92, 0.88)
        _reg_norm_mouth("kiro__round",  "kiro_jawdrop_shock", 362, 1.08, 1.02)
        _reg_norm_mouth("kiro__grin",   "kiro_open_determined", 356, 0.98, 0.98)
        _reg_norm_mouth("kiro__wavy",   "kiro_teary_sad", 362, 1.02, 1.02)

        # Dante normalized visemes (compact V5 chibi-anime mouths!)
        _reg_norm_mouth("dante__closed", "dante_smug",  362, 1.00, 1.00)
        _reg_norm_mouth("dante__small",  "dante_laugh", 364, 0.80, 0.66)
        _reg_norm_mouth("dante__open",   "dante_laugh", 366, 1.04, 1.00)
        _reg_norm_mouth("dante__round",  "dante_shock", 368, 1.12, 1.06)
        _reg_norm_mouth("dante__scream", "dante_angry", 366, 1.14, 1.16)

        # Beto normalized visemes
        _reg_norm_mouth("beto__closed", "beto_chill",  364, 1.00, 1.00)
        _reg_norm_mouth("beto__small",  "beto_laugh",  366, 0.76, 0.64)
        _reg_norm_mouth("beto__open",   "beto_laugh",  368, 0.98, 0.96)
        _reg_norm_mouth("beto__round",  "beto_laugh",  368, 0.72, 0.92)
        _reg_norm_mouth("beto__grin",   "beto_heroic", 364, 1.00, 1.00)

        # Nube normalized visemes
        _reg_norm_mouth("nube__closed", "nube_grin",  364, 1.00, 1.00)
        _reg_norm_mouth("nube__small",  "nube_happy", 366, 0.84, 0.72)
        _reg_norm_mouth("nube__open",   "nube_happy", 368, 1.08, 1.05)
        _reg_norm_mouth("nube__round",  "nube_happy", 368, 0.78, 0.96)
        _reg_norm_mouth("nube__grin",   "nube_grin",  364, 1.02, 1.02)

        # Rocco normalized visemes
        _reg_norm_mouth("rocco__closed", "rocco_wise",  368, 1.00, 1.00)
        _reg_norm_mouth("rocco__small",  "rocco_shock", 368, 0.92, 0.85)
        _reg_norm_mouth("rocco__open",   "rocco_shock", 370, 1.14, 1.12)
        _reg_norm_mouth("rocco__round",  "rocco_shock", 370, 1.02, 1.04)

        # --- DERIVED PRESETS ONLY IF NOT ALREADY NATIVE V5 ARTIST PNGs! ---
        def _add_preset(new_key: str, eyes_src: str, brows_src: str, mouth_key: str,
                        custom_eyes_arr: np.ndarray = None, blink_cid: str = None):
            if new_key in self.layers:
                return
            e_ent = self.layers[eyes_src]
            b_ent = self.layers[brows_src]
            e_tex = self._upload(custom_eyes_arr) if custom_eyes_arr is not None else e_ent["eyes_tex"]
            e_cpu = custom_eyes_arr if custom_eyes_arr is not None else e_ent["cpu"][0]
            bl_tex = char_blinks[blink_cid][1] if blink_cid in char_blinks else e_ent["blink_tex"]
            bl_cpu = char_blinks[blink_cid][0] if blink_cid in char_blinks else e_ent["cpu"][1]
            self.layers[new_key] = {
                "eyes_tex": e_tex,
                "blink_tex": bl_tex,
                "brows_tex": b_ent["brows_tex"],
                "mouth_tex": self.mouths[mouth_key],
                "has_sep_brows": b_ent["has_sep_brows"],
                "meta": dict(e_ent["meta"]),
                "cpu": (e_cpu, bl_cpu, b_ent["cpu"][2], self.mouths_cpu.get(mouth_key, empty_arr)),
            }

        # Fallback derived presets (skipped automatically whenever native V5 PNG exists!)
        dante_laugh_lids = _build_happy_squint_lids("dante")
        _add_preset("dante_laugh", "dante_smug", "dante_smug", "dante__open",
                    custom_eyes_arr=dante_laugh_lids, blink_cid="dante")
        _add_preset("dante_scream_panic", "dante_shock", "dante_shock", "dante__scream", blink_cid="dante")
        _add_preset("beto_smirk", "beto_chill", "beto_chill", "beto__grin", blink_cid="beto")
        _add_preset("beto_surprised", "beto_chill", "beto_chill", "beto__round", blink_cid="beto")
        _add_preset("rocco_sympathetic", "rocco_wise", "rocco_wise", "rocco__closed", blink_cid="rocco")
        _add_preset("kiro_disbelief", "kiro_jawdrop_shock", "kiro_jawdrop_shock", "kiro__small", blink_cid="kiro")
        _add_preset("kiro_sigh_closed", "kiro_teary_sad", "kiro_teary_sad", "kiro__wavy",
                    custom_eyes_arr=char_blinks["kiro"][0], blink_cid="kiro")
        _add_preset("kiro_smirk_open", "kiro_open_determined", "kiro_open_determined", "kiro__smirk", blink_cid="kiro")

        # Animated Facial FX Textures
        self.fx_tex["none"] = self.empty_tex
        self.fx_tex["sweat"] = self._upload(sweat_arr if sweat_arr is not None else empty_arr)
        self.fx_tex["anger_vein"] = self._upload(_make_fx_anger_vein())
        self.fx_tex["gloom"] = self._upload(_make_fx_gloom_scroll())
        self.fx_cpu = {
            "sweat": sweat_arr if sweat_arr is not None else empty_arr,
            "anger_vein": _make_fx_anger_vein(),
            "gloom": _make_fx_gloom_scroll(),
        }

    def render_queue(self, queue: list, vp: np.ndarray, light_vp: np.ndarray, shadow_tex,
                     cam_pos, sun_dir, sun_col, sky_amb, gnd_amb, fog_col, fog_den, pt_pos, pt_col, pt_rad):
        """Render all queued character faces with the GPU 5-layer `prog_face` shader in one clean pass."""
        if not queue or self.vao_face is None:
            return
        p = self.prog
        p["u_vp"].write(vp.T.tobytes())
        p["u_light_vp"].write(light_vp.T.tobytes())
        p["u_cam_pos"].value = tuple(float(v) for v in cam_pos)
        p["u_sun_dir"].value = tuple(float(v) for v in sun_dir)
        p["u_sun_col"].value = sun_col
        p["u_sky_amb"].value = sky_amb
        p["u_gnd_amb"].value = gnd_amb
        p["u_fog_col"].value = fog_col
        p["u_fog_density"].value = fog_den
        p["u_pt_pos"].value = pt_pos
        p["u_pt_col"].value = pt_col
        p["u_pt_rad"].value = pt_rad

        shadow_tex.use(5)
        p["u_shadow"].value = 5
        p["u_tex_eyes"].value = 0
        p["u_tex_blink"].value = 1
        p["u_tex_brows"].value = 2
        p["u_tex_mouth"].value = 3
        p["u_tex_fx"].value = 4

        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)

        for model, st in queue:
            ent = self.layers.get(st.expr, self.layers["kiro_smug"])
            m_tex = self.mouths.get(st.mouth_key, ent["mouth_tex"]) if st.mouth_key else ent["mouth_tex"]
            fx_t = self.fx_tex.get(st.fx_kind, self.empty_tex)

            ent["eyes_tex"].use(0)
            ent["blink_tex"].use(1)
            ent["brows_tex"].use(2)
            m_tex.use(3)
            fx_t.use(4)

            p["u_model"].write(model.T.tobytes())
            pop_b = math.sin(st.face_pop * math.pi) * 0.14 if st.face_pop > 0.001 else 0.0
            p["u_face_pop"].value = (1.0 + pop_b, 1.0 - pop_b * 0.62)
            p["u_gaze"].value = (float(st.gaze_x), float(st.gaze_y))
            p["u_eye_scale"].value = (float(st.eye_sx), float(st.eye_sy))
            p["u_eye_tremble"].value = (float(st.eye_tremble_x), float(st.eye_tremble_y))
            p["u_blink"].value = (float(st.blink_l), float(st.blink_r))

            meta = ent["meta"]
            p["u_eye_cy"].value = float(meta["eye_cy"])
            p["u_brow_cy"].value = float(meta["brow_cy"])
            p["u_mouth_cy"].value = float(meta["mouth_cy"])
            p["u_has_sep_brows"].value = 1 if ent["has_sep_brows"] else 0

            bl = st.brow_l
            br = st.brow_r
            p["u_brow_l"].value = (float(bl[0]), float(bl[1]), float(bl[2]), math.radians(float(bl[3])))
            p["u_brow_r"].value = (float(br[0]), float(br[1]), float(br[2]), math.radians(float(br[3])))
            p["u_mouth_tr"].value = (float(st.mouth_dx), float(st.mouth_dy), float(st.mouth_sx), float(st.mouth_sy))
            p["u_mouth_rot"].value = math.radians(float(st.mouth_rot))

            fx_piv = (0.76, 0.27) if st.fx_kind in ("sweat", "anger_vein") else (0.50, 0.28)
            p["u_fx_pivot"].value = fx_piv
            p["u_fx_tr"].value = (float(st.fx_dx), float(st.fx_dy), float(st.fx_scale), float(st.fx_alpha))
            p["u_blush_boost"].value = float(st.blush_boost)
            p["u_gloom_tint"].value = float(st.gloom_tint)

            self.vao_face.render()

        # Reset texture unit 0 active state cleanly for Pass 2c / 2d
        self.empty_tex.use(0)


# ===========================================================================
# 4. GAZE TRACKING, NATURAL BLINK CURVE & MULTI-BEAT EXPRESSION DIRECTOR
# ===========================================================================
def compute_gaze_uv(char_pos, char_yaw: float, target_pos, t: float, seed: float = 0.0, strength: float = 1.0):
    """Project a 3D world look-target into subtle horizontal/vertical eye gaze UV offsets + micro-saccades."""
    dx = target_pos[0] - char_pos[0]
    dy = target_pos[1] - (char_pos[1] + 4.4)
    dz = target_pos[2] - char_pos[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-5

    ry = math.radians(char_yaw)
    fwd_x, fwd_z = math.sin(ry), math.cos(ry)
    right_x, right_z = math.cos(ry), -math.sin(ry)

    # Local right & up dot products
    local_r = (dx * right_x + dz * right_z) / dist
    local_f = (dx * fwd_x + dz * fwd_z) / dist
    local_u = dy / dist

    gx = max(-0.024, min(0.024, local_r * 0.032)) * (1.0 if local_f > -0.4 else 0.35)
    gy = max(-0.018, min(0.020, local_u * 0.030))
    # Subtle organic micro-saccade every ~1.9s so eyes never look wax-frozen!
    sac_i = int((t + seed * 0.7) / 1.9)
    sac_x = math.sin(sac_i * 12.9898 + seed) * 0.005
    sac_y = math.cos(sac_i * 78.233 + seed) * 0.003
    return (gx + sac_x) * strength, (gy + sac_y) * strength


def natural_blink_curve(t: float, period: float = 3.3, phase: float = 0.0, force_blink_dt: float = -1.0) -> float:
    """
    Smooth 5-frame (~0.16s) cushioned eyelid blink curve (fast close 0.055s, brief hold, smooth open 0.105s).
    Also triggers an automatic fast Pixar/Moon Animator 'blink-on-turn' when `0 <= force_blink_dt <= 0.14`!
    """
    b = 0.0
    cy = (t + phase) % period
    if cy < 0.16:
        if cy < 0.055:
            b = ease_quad_out(cy / 0.055)
        elif cy < 0.080:
            b = 1.0
        else:
            b = 1.0 - ease_cubic_out((cy - 0.080) / 0.080)
    if 0.0 <= force_blink_dt <= 0.14:
        fb = math.sin((force_blink_dt / 0.14) * math.pi)
        b = max(b, fb)
    return max(0.0, min(1.0, b))


def _apply_30fps_lipsync(st: FaceRigState, char_id: str, viseme: str, rms: float,
                         speak_acc: float, vocal_tag: str, t: float):
    """
    Apply silky 30fps parametric mouth animation + speech-accent brow bounce + `<laugh>` / `<sigh>` acting!
    ONLY called when `direct_dialogue == True` and `char_id == speaker` (ZERO mouth animation during Kiro VO!).
    """
    if vocal_tag == "laugh":
        # Rhythmic laugh bounce synced directly to Gemini-TTS `<laugh>` audio peaks!
        bounce = min(1.0, rms * 1.45)
        st.mouth_key = f"{char_id}__open"
        st.mouth_sx = 0.94 + bounce * 0.18
        st.mouth_sy = 0.72 + bounce * 0.42
        st.mouth_dy = -0.006 * bounce
        if char_id == "dante":
            st.expr = "dante_laugh"
        elif char_id == "nube":
            st.blink_l = max(st.blink_l, 0.88)
            st.blink_r = max(st.blink_r, 0.88)
            st.mouth_key = "nube__grin"
        elif char_id == "kiro":
            st.blink_l = max(st.blink_l, 0.90)
            st.blink_r = max(st.blink_r, 0.90)
        st.brow_l = (st.brow_l[0], st.brow_l[1] + 0.015 * bounce, st.brow_l[2], st.brow_l[3])
        st.brow_r = (st.brow_r[0], st.brow_r[1] + 0.015 * bounce, st.brow_r[2], st.brow_r[3])
        return

    if vocal_tag == "sigh":
        st.blink_l = max(st.blink_l, 0.95)
        st.blink_r = max(st.blink_r, 0.95)
        st.brow_l = (st.brow_l[0], st.brow_l[1] - 0.018, st.brow_l[2], -11.0)
        st.brow_r = (st.brow_r[0], st.brow_r[1] - 0.018, st.brow_r[2],  11.0)
        st.mouth_key = f"{char_id}__small"
        st.mouth_sx = 0.88
        st.mouth_sy = 0.78 + rms * 0.35
        return

    if viseme is None:
        return

    # Map viseme to clean normalized character mouth + continuous 30fps RMS squash/stretch!
    env = max(0.0, min(1.0, rms * 1.35))
    if viseme == "closed":
        st.mouth_sx = 1.0
        st.mouth_sy = 1.0
    elif st.expr in ("kiro_angry_pout", "dante_angry") and viseme in ("small", "open"):
        # Preserve expressive pout/fang shout mouth shape while articulating smoothly at 30fps!
        if viseme == "open" and st.expr == "kiro_angry_pout":
            st.mouth_key = "kiro__open"
            st.mouth_sx = 0.96 + env * 0.14
            st.mouth_sy = 0.82 + env * 0.34
        else:
            st.mouth_sx = 0.94 + env * 0.14
            st.mouth_sy = 0.80 + env * 0.36
    elif viseme == "small":
        st.mouth_key = f"{char_id}__small"
        st.mouth_sx = 0.94 + env * 0.14
        st.mouth_sy = 0.82 + env * 0.28
    elif viseme == "round":
        st.mouth_key = f"{char_id}__round"
        st.mouth_sx = 0.88 + env * 0.12
        st.mouth_sy = 0.90 + env * 0.30
        st.mouth_dy = -0.005 * env
    else:  # "open"
        st.mouth_key = f"{char_id}__scream" if (char_id == "dante" and st.expr == "dante_scream_panic") else f"{char_id}__open"
        st.mouth_sx = 0.96 + env * 0.16
        st.mouth_sy = 0.80 + env * 0.40
        st.mouth_dy = -0.007 * env

    # Subtle natural eyebrow emphasis on stressed syllables (`speak_acc`)!
    if speak_acc > 0.02:
        lift = 0.016 * speak_acc
        st.brow_l = (st.brow_l[0], st.brow_l[1] + lift, st.brow_l[2], st.brow_l[3])
        st.brow_r = (st.brow_r[0], st.brow_r[1] + lift, st.brow_r[2], st.brow_r[3])


def _pop_at(dt: float, t_trig: float, span: float = 0.16) -> float:
    d = dt - t_trig
    if 0.0 <= d <= span:
        return 1.0 - (d / span)
    return 0.0


def _sweat_anim(st: FaceRigState, dt: float, t_trig: float):
    d = dt - t_trig
    if d < 0.0:
        return
    ent = ease_back_out(min(1.0, d / 0.18), s=1.6)
    slide = -0.068 * ease_cubic_out(min(1.0, d / 1.15))
    st.fx_kind = "sweat"
    st.fx_scale = max(0.25, ent)
    st.fx_dy = slide
    st.fx_alpha = min(1.0, d / 0.08)


def _anger_vein_anim(st: FaceRigState, dt: float, t_trig: float, t: float):
    d = dt - t_trig
    if d < 0.0:
        return
    ent = ease_back_out(min(1.0, d / 0.14), s=1.8)
    pulse = 1.0 + math.sin(t * 20.0) * 0.16
    st.fx_kind = "anger_vein"
    st.fx_scale = max(0.3, ent) * pulse
    st.fx_alpha = min(1.0, d / 0.08)


def eval_demo_v4_face_state(bid: str, char_id: str, dt: float, dur: float, t: float,
                            char_pos, char_yaw: float, look_target,
                            direct: bool = False, is_speaker: bool = False,
                            viseme: str = None, rms: float = 0.0,
                            speak_acc: float = 0.0, vocal_tag: str = "") -> FaceRigState:
    """
    Multi-beat parametric facial acting director for ALL cast members across B001..B012.
    Coordinates emotion transitions, asymmetric eyebrows, 3D gaze tracking, staggered blinks,
    animated sweat/anger/gloom FX, skin tint, and 30fps direct-dialogue lip-sync!
    """
    p = max(0.0, min(1.0, dt / max(0.25, dur)))
    t_mid = dur * 0.48
    seed = sum(ord(c) for c in char_id) * 0.43

    st = FaceRigState()
    gaze_str = 1.0
    allow_blink = True
    turn_blink_dt = -1.0

    # -----------------------------------------------------------------------
    # MULTI-BEAT ACTING SCRIPT FOR EVERY CHARACTER IN B001..B012
    # -----------------------------------------------------------------------
    if bid == "B001":
        if char_id == "kiro":
            if p < 0.44:
                st.expr = "kiro_smug"
                st.face_pop = _pop_at(dt, 0.0)
            elif p < 0.49:
                # 4-frame eye-widen anticipation right before jaw-drop!
                st.expr = "kiro_open_curious"
                st.eye_sx, st.eye_sy = 1.08, 1.12
                st.brow_l = (0.0, 0.032, 1.0, -6.0)
                st.brow_r = (0.0, 0.032, 1.0,  6.0)
                st.face_pop = _pop_at(dt, dur * 0.44, 0.12)
                allow_blink = False
            else:
                st.expr = "kiro_jawdrop_shock"
                st.eye_sx, st.eye_sy = 1.06, 1.08
                st.brow_l = (0.0, 0.038, 1.0, -9.0)
                st.brow_r = (0.0, 0.038, 1.0,  9.0)
                st.eye_tremble_x = math.sin(t * 52.0) * 0.004
                st.eye_tremble_y = math.cos(t * 44.0) * 0.003
                st.face_pop = _pop_at(dt, dur * 0.49, 0.18)
                _sweat_anim(st, dt, dur * 0.50)
                allow_blink = False
        elif char_id == "dante":
            if p < 0.28:
                st.expr = "dante_glare"
                st.brow_l = (0.0, -0.015, 1.0, 10.0)
                st.brow_r = (0.0, -0.015, 1.0, -10.0)
            else:
                st.expr = "dante_angry"
                st.brow_l = (0.0, -0.022, 1.0, 14.0)
                st.brow_r = (0.0, -0.022, 1.0, -14.0)
                st.face_pop = _pop_at(dt, dur * 0.28)
        elif char_id == "beto":
            if p < 0.26:
                st.expr = "beto_surprised"
                st.brow_l = (0.0, 0.030, 1.0, -8.0)
                st.brow_r = (0.0, 0.030, 1.0,  8.0)
            else:
                st.expr = "beto_panic"
                turn_blink_dt = dt - dur * 0.24
                st.brow_l = (0.0, 0.025, 1.0, -10.0)
                st.brow_r = (0.0, 0.025, 1.0,  10.0)
                _sweat_anim(st, dt, dur * 0.28)
                allow_blink = False
        else:  # nube
            if p < 0.28:
                st.expr = "nube_happy"
                st.brow_l = (0.0, -0.018, 1.0, 12.0)
                st.brow_r = (0.0, -0.018, 1.0, -12.0)
                st.mouth_key = "nube__closed"
            else:
                st.expr = "nube_panic"
                turn_blink_dt = dt - dur * 0.26
                _sweat_anim(st, dt, dur * 0.30)
                allow_blink = False

    elif bid == "B002":
        if char_id == "dante":
            if dt < 0.95 and (vocal_tag == "laugh" or dt < 0.45):
                st.expr = "dante_laugh"
                st.brow_l = (0.0, 0.020, 1.0, -6.0)
                st.brow_r = (0.0, 0.032, 1.0, 6.0)
                allow_blink = False
            elif dt < 1.55:
                # Fierce effort glare right on the 0.68s ExpoOut diagonal Solar Cleave!
                st.expr = "dante_angry"
                st.brow_l = (0.0, -0.024, 1.0, 14.0)
                st.brow_r = (0.0, -0.024, 1.0, -14.0)
                st.face_pop = _pop_at(dt, 0.55)
                _anger_vein_anim(st, dt, 0.58, t)
                allow_blink = False
            else:
                # Arrogant sneer with asymmetric DreamWorks brow raise!
                st.expr = "dante_smug"
                st.brow_l = (0.0, -0.010, 1.0, 8.0)
                st.brow_r = (0.0, 0.030, 1.0, -6.0)
                st.face_pop = _pop_at(dt, 1.55)
        elif char_id == "kiro":
            if p < 0.46:
                st.expr = "kiro_jawdrop_shock"
                _sweat_anim(st, dt, 0.0)
                allow_blink = False
            else:
                st.expr = "kiro_sideeye_sus"
                turn_blink_dt = dt - dur * 0.46
                # Asymmetric skeptical brow: left flat low, right raised!
                st.brow_l = (0.0, -0.010, 1.0,  5.0)
                st.brow_r = (0.0,  0.026, 1.0, -8.0)
                st.gaze_x = 0.018
                gaze_str = 0.4
                st.face_pop = _pop_at(dt, dur * 0.48)
        else:  # beto
            st.expr = "beto_panic"
            _sweat_anim(st, dt, 0.1)

    elif bid == "B003":
        if char_id == "kiro":
            if p < 0.24:
                st.expr = "kiro_open_curious"
                st.gaze_y = -0.020
                gaze_str = 0.2
            elif p < 0.48:
                st.expr = "kiro_teary_sad"
                st.brow_l = (0.0, 0.018, 1.0, -14.0)
                st.brow_r = (0.0, 0.018, 1.0,  14.0)
                st.mouth_dy = math.sin(t * 28.0) * 0.004
                st.blush_boost = 0.35
                st.face_pop = _pop_at(dt, dur * 0.24)
            else:
                st.expr = "kiro_cry_waterfall"
                st.brow_l = (0.0, 0.022, 1.0, -16.0)
                st.brow_r = (0.0, 0.022, 1.0,  16.0)
                st.eye_tremble_x = math.sin(t * 42.0) * 0.005
                st.mouth_sy = 0.92 + abs(math.sin(t * 14.0)) * 0.22
                st.blush_boost = 0.55
                st.skin_tint = (1.02, 0.97, 0.96)
                st.face_pop = _pop_at(dt, t_mid)
                allow_blink = False
        elif char_id == "dante":
            if p < 0.32:
                st.expr = "dante_smug"
                st.brow_r = (0.0, 0.028, 1.0, -6.0)
            else:
                # Dante genuinely laughing as he slaps his knee!
                st.expr = "dante_laugh"
                laugh_p = abs(math.sin(t * 9.5))
                st.mouth_sy = 0.82 + laugh_p * 0.30
                st.brow_l = (0.0, 0.014 + laugh_p * 0.016, 1.0, -5.0)
                st.brow_r = (0.0, 0.024 + laugh_p * 0.016, 1.0,  5.0)
                st.face_pop = _pop_at(dt, dur * 0.32)
                allow_blink = False
        else:  # rocco
            if p < 0.48:
                st.expr = "rocco_wise"
            else:
                st.expr = "rocco_sympathetic"
                st.brow_l = (0.0, 0.014, 1.0, -10.0)
                st.brow_r = (0.0, 0.014, 1.0,  10.0)
                st.face_pop = _pop_at(dt, t_mid)

    elif bid == "B004":
        if char_id == "kiro":
            if p < 0.48:
                st.expr = "kiro_sideeye_sus"
                st.brow_l = (0.0, -0.010, 1.0,  4.0)
                st.brow_r = (0.0,  0.022, 1.0, -7.0)
                st.gaze_x = 0.016
                gaze_str = 0.5
            else:
                st.expr = "kiro_open_curious"
                turn_blink_dt = dt - t_mid
                st.brow_l = (0.0, 0.032, 1.0, -5.0)
                st.brow_r = (0.0, 0.032, 1.0,  5.0)
                st.eye_sx, st.eye_sy = 1.04, 1.06
                st.face_pop = _pop_at(dt, t_mid)
        elif char_id == "beto":
            if p < 0.46:
                st.expr = "beto_chill"
            else:
                st.expr = "beto_smirk"
                st.brow_l = (0.0, -0.008, 1.0,  6.0)
                st.brow_r = (0.0,  0.028, 1.0, -7.0)
                st.face_pop = _pop_at(dt, dur * 0.46)
        else:  # nube
            st.expr = "nube_happy" if p < 0.48 else "nube_grin"
            if p >= 0.48:
                st.face_pop = _pop_at(dt, t_mid)

    elif bid == "B005":
        if char_id == "beto":
            if p < 0.24:
                st.expr = "beto_smirk"
                st.brow_r = (0.0, 0.022, 1.0, -5.0)
            elif p < 0.68:
                st.expr = "beto_heroic"
                st.face_pop = _pop_at(dt, dur * 0.24)
            else:
                st.expr = "beto_laugh"
                st.face_pop = _pop_at(dt, dur * 0.68)
                allow_blink = False
        elif char_id == "kiro":
            if p < 0.48:
                st.expr = "kiro_open_curious"
                st.brow_l = (0.0, 0.024, 1.0, -4.0)
                st.brow_r = (0.0, 0.024, 1.0,  4.0)
            else:
                st.expr = "kiro_starry_hype"
                star_p = 1.0 + math.sin(t * 14.0) * 0.06
                st.eye_sx, st.eye_sy = star_p, star_p
                st.brow_l = (0.0, 0.034, 1.0, -7.0)
                st.brow_r = (0.0, 0.034, 1.0,  7.0)
                st.blush_boost = 0.35
                st.face_pop = _pop_at(dt, t_mid)
                allow_blink = False
        else:  # nube
            st.expr = "nube_happy" if p < 0.48 else "nube_starry"
            if p >= 0.48:
                st.face_pop = _pop_at(dt, t_mid)
                allow_blink = False

    elif bid == "B006":
        if char_id == "kiro":
            if p < 0.72:
                st.expr = "kiro_open_determined"
                st.brow_l = (0.0, -0.018, 1.0, 10.0)
                st.brow_r = (0.0, -0.018, 1.0, -10.0)
            else:
                st.expr = "kiro_smirk_open"
                st.brow_l = (0.0, -0.012, 1.0,  8.0)
                st.brow_r = (0.0,  0.024, 1.0, -8.0)
                st.face_pop = _pop_at(dt, dur * 0.72)
        elif char_id == "dante":
            if p < 0.46:
                st.expr = "dante_glare"
            else:
                st.expr = "dante_angry"
                st.brow_l = (0.0, -0.024, 1.0, 14.0)
                st.brow_r = (0.0, -0.024, 1.0, -14.0)
                st.face_pop = _pop_at(dt, dur * 0.46)
                allow_blink = False
        elif char_id == "beto":
            st.expr = "beto_heroic"
        else:
            st.expr = "nube_happy"
            st.brow_l = (0.0, -0.018, 1.0, 12.0)
            st.brow_r = (0.0, -0.018, 1.0, -12.0)
            st.mouth_key = "nube__closed"

    elif bid == "B007":
        t_snap = dur * 0.42
        if char_id == "kiro":
            if dt < dur * 0.56:
                st.expr = "kiro_open_determined"
                st.brow_l = (0.0, -0.020, 1.0, 12.0)
                st.brow_r = (0.0, -0.020, 1.0, -12.0)
                allow_blink = False
            else:
                st.expr = "kiro_cat_smug"
                st.brow_l = (0.0, -0.006, 1.0,  5.0)
                st.brow_r = (0.0,  0.028, 1.0, -9.0)
                st.face_pop = _pop_at(dt, dur * 0.56)
        elif char_id == "dante":
            # FIXED: Fierce angry dive UNTIL exact lightning zap at p=0.42 -> instant wide-eyed shock!
            if dt < t_snap:
                st.expr = "dante_angry"
                st.brow_l = (0.0, -0.022, 1.0, 14.0)
                st.brow_r = (0.0, -0.022, 1.0, -14.0)
                allow_blink = False
            else:
                st.expr = "dante_shock"
                st.eye_sx, st.eye_sy = 1.08, 1.10
                st.brow_l = (0.0, 0.036, 1.0, -10.0)
                st.brow_r = (0.0, 0.036, 1.0,  10.0)
                st.eye_tremble_x = math.sin(t * 58.0) * 0.005
                st.face_pop = _pop_at(dt, t_snap, 0.20)
                _sweat_anim(st, dt, t_snap)
                allow_blink = False
        elif char_id == "beto":
            st.expr = "beto_heroic" if dt < t_snap else "beto_laugh"
            if dt >= t_snap:
                st.face_pop = _pop_at(dt, t_snap)
        else:
            if dt < t_snap:
                st.expr = "nube_happy"
                st.brow_l = (0.0, -0.018, 1.0, 12.0)
                st.brow_r = (0.0, -0.018, 1.0, -12.0)
                st.mouth_key = "nube__closed"
            else:
                st.expr = "nube_starry"
                st.face_pop = _pop_at(dt, t_snap)

    elif bid == "B008":
        if char_id == "dante":
            if p < 0.28:
                st.expr = "dante_shock"
                _sweat_anim(st, dt, 0.0)
            else:
                st.expr = "dante_scream_panic"
                st.eye_sx, st.eye_sy = 1.10, 1.12
                st.brow_l = (0.0, 0.042, 1.0, -12.0)
                st.brow_r = (0.0, 0.042, 1.0,  12.0)
                st.eye_tremble_x = math.sin(t * 62.0) * 0.007
                st.eye_tremble_y = math.cos(t * 54.0) * 0.005
                _sweat_anim(st, dt, dur * 0.28)
            allow_blink = False
        elif char_id == "kiro":
            st.expr = "kiro_cat_smug" if p < 0.30 else "kiro_happy_squint"
            if p >= 0.30:
                st.face_pop = _pop_at(dt, dur * 0.30)
                allow_blink = False
        elif char_id == "beto":
            st.expr = "beto_laugh"
            allow_blink = False
        else:
            st.expr = "nube_starry"
            allow_blink = False

    elif bid == "B009":
        if char_id == "nube":
            st.expr = "nube_starry" if p < 0.45 else "nube_happy"
            if p >= 0.45:
                st.face_pop = _pop_at(dt, dur * 0.45)
        elif char_id == "kiro":
            st.expr = "kiro_starry_hype" if p < 0.48 else "kiro_happy_squint"
            if p < 0.48:
                sp = 1.0 + math.sin(t * 14.0) * 0.06
                st.eye_sx, st.eye_sy = sp, sp
            else:
                st.face_pop = _pop_at(dt, t_mid)
            allow_blink = False
        elif char_id == "beto":
            st.expr = "beto_laugh"
            allow_blink = False
        else:
            st.expr = "dante_defeated"
            allow_blink = False

    elif bid == "B010":
        # FIXED MAJOR ACTING BUG: EVERYONE CELEBRATES SMILING IN SUB 0 -> SIMULTANEOUS SHOCK AT p=0.48!
        if p < 0.48:
            if char_id == "kiro":
                st.expr = "kiro_happy_squint"
                allow_blink = False
            elif char_id == "nube":
                st.expr = "nube_happy"
            elif char_id == "beto":
                st.expr = "beto_laugh"
                allow_blink = False
            else:
                st.expr = "rocco_wise"
        else:
            if char_id == "kiro":
                st.expr = "kiro_soul_pale"
                st.gloom_tint = min(1.0, (dt - t_mid) / 0.25)
                st.skin_tint = (0.91, 0.93, 1.03)
                st.eye_tremble_x = math.sin(t * 50.0) * 0.004
                st.mouth_dy = math.sin(t * 32.0) * 0.004
                st.fx_kind = "gloom"
                st.fx_dy = -((dt - t_mid) * 0.05 % 0.08)
                st.fx_alpha = min(0.85, (dt - t_mid) / 0.22)
                st.face_pop = _pop_at(dt, t_mid, 0.20)
                allow_blink = False
            elif char_id == "nube":
                st.expr = "nube_panic"
                st.face_pop = _pop_at(dt, t_mid, 0.18)
                _sweat_anim(st, dt, t_mid + 0.04)
                allow_blink = False
            elif char_id == "beto":
                st.expr = "beto_panic"
                st.face_pop = _pop_at(dt, t_mid, 0.18)
                _sweat_anim(st, dt, t_mid + 0.06)
                allow_blink = False
            else:
                st.expr = "rocco_shock"
                st.face_pop = _pop_at(dt, t_mid, 0.18)
                allow_blink = False

    elif bid == "B011":
        if char_id == "kiro":
            # 3-BEAT CLOSE-UP ACTING SHOWCASE: Iconic @Baamcito (-_-) Disbelief -> Closed-Eye <sigh> -> Fiery Angry Pout + Anger Vein!
            if p < 0.34:
                st.expr = "kiro_disbelief"
                st.brow_l = (0.0, -0.006, 1.0,  4.0)
                st.brow_r = (0.0,  0.024, 1.0, -6.0)
                st.face_pop = _pop_at(dt, 0.0)
            elif p < 0.52:
                st.expr = "kiro_sigh_closed"
                st.brow_l = (0.0, -0.018, 1.0, -12.0)
                st.brow_r = (0.0, -0.018, 1.0,  12.0)
                st.face_pop = _pop_at(dt, dur * 0.34)
                allow_blink = False
            else:
                st.expr = "kiro_angry_pout"
                st.brow_l = (0.0, -0.022, 1.0, 14.0)
                st.brow_r = (0.0, -0.022, 1.0, -14.0)
                st.blush_boost = 0.45
                st.skin_tint = (1.03, 0.96, 0.95)
                st.face_pop = _pop_at(dt, dur * 0.52, 0.18)
                _anger_vein_anim(st, dt, dur * 0.54, t)
        elif char_id == "nube":
            st.expr = "nube_grin"
        else:
            st.expr = "beto_laugh"
            allow_blink = False

    else:  # B012: WARM YOUTUBER HOST OUTRO
        if char_id == "kiro":
            if p < 0.68:
                st.expr = "kiro_open_determined"
                st.brow_l = (0.0, 0.014, 1.0, -4.0)
                st.brow_r = (0.0, 0.014, 1.0,  4.0)
            else:
                # Iconic @Baamcito wink salute! Smooth right-eyelid wink + cheeky left brow pop!
                st.expr = "kiro_wink"
                st.brow_l = (0.0, 0.026, 1.0, -6.0)
                st.brow_r = (0.0, -0.008, 1.0,  5.0)
                st.face_pop = _pop_at(dt, dur * 0.68, 0.18)
                allow_blink = False
        elif char_id == "nube":
            st.expr = "nube_happy"
        else:
            st.expr = "beto_chill" if p < 0.55 else "beto_laugh"
            if p >= 0.55:
                allow_blink = False

    # Apply live 3D eye-gaze tracking + micro-saccades
    if look_target is not None and gaze_str > 0.01:
        gx, gy = compute_gaze_uv(char_pos, char_yaw, look_target, t, seed=seed, strength=gaze_str)
        st.gaze_x += gx
        st.gaze_y += gy

    # Apply natural staggered 30fps eyelid blinks across ALL characters!
    if allow_blink:
        period = 2.9 + (seed % 1.3)
        bl = natural_blink_curve(t, period=period, phase=seed, force_blink_dt=turn_blink_dt)
        st.blink_l = max(st.blink_l, bl)
        st.blink_r = max(st.blink_r, bl)

    # Apply silky 30fps direct-dialogue lip-sync ONLY when speaking on-camera (`direct=True, is_speaker=True`)!
    if direct and is_speaker:
        _apply_30fps_lipsync(st, char_id, viseme, rms, speak_acc, vocal_tag, t)

    return st


# ===========================================================================
# 5. QA SHEET GENERATOR FOR VISUAL VERIFICATION OF DE-HALOED LAYERED RIG
# ===========================================================================
def export_face_rig_qa_sheet(face_rig: RobloxFaceRig, out_path: str):
    """
    Render a 4x4 inspection grid on warm Roblox head skin verifying zero white halos,
    intact blush/brows during blinks & mouth swaps, and all new cast presets + FX!
    """
    picks = [
        ("Kiro: disbelief (-_-)",        "kiro_disbelief",     None, False, None),
        ("Kiro: jawdrop + sweat FX",     "kiro_jawdrop_shock", None, False, "sweat"),
        ("Kiro: angry_pout + anger FX",  "kiro_angry_pout",    None, False, "anger_vein"),
        ("Kiro: smirk_open (:3)",        "kiro_smirk_open",    None, False, None),
        ("Kiro: open_curious + blink",   "kiro_open_curious",  None, True,  None),
        ("Kiro: cry_waterfall",          "kiro_cry_waterfall", None, False, None),
        ("Kiro: soul_pale + gloom FX",   "kiro_soul_pale",     None, False, "gloom"),
        ("Dante: smug (V5 Chibi)",       "dante_smug",         None, False, None),
        ("Dante: angry fang (V5)",       "dante_angry",        None, False, None),
        ("Dante: laugh ^ ^ (V5)",        "dante_laugh",        None, False, None),
        ("Dante: spiral panic + sweat",  "dante_scream_panic", None, False, "sweat"),
        ("Rocco: wise (V5 no wrinkles)", "rocco_wise",         None, False, None),
        ("Rocco: sympathetic + blink",   "rocco_sympathetic",  None, True,  None),
        ("Beto: smirk (V5 Chibi)",       "beto_smirk",         None, False, None),
        ("Nube: happy + blink (V5)",     "nube_happy",         None, True,  None),
        ("Nube: cat grin :3 (V5)",       "nube_grin",          None, False, None),
    ]
    cell = 256
    cols, rows = 4, 4
    sheet = Image.new("RGB", (cols * cell, rows * cell), (32, 34, 40))
    draw = ImageDraw.Draw(sheet)

    skin_map = {
        "kiro": (252, 217, 184),
        "dante": (245, 212, 179),
        "beto": (240, 199, 161),
        "nube": (252, 219, 194),
        "rocco": (240, 199, 166),
    }

    for idx, (label, expr_k, m_override, do_blink, fx_k) in enumerate(picks):
        r, c = divmod(idx, cols)
        cid = expr_k.split("_")[0]
        skin = skin_map.get(cid, (245, 212, 179))
        tile = Image.new("RGBA", (512, 512), (*skin, 255))
        ent = face_rig.layers[expr_k]
        eyes_cpu, blink_cpu, brows_cpu, mouth_cpu = ent["cpu"]

        tile.alpha_composite(Image.fromarray(blink_cpu if do_blink else eyes_cpu, mode="RGBA"))
        if ent["has_sep_brows"]:
            tile.alpha_composite(Image.fromarray(brows_cpu, mode="RGBA"))
        if m_override and m_override in face_rig.mouths_cpu:
            tile.alpha_composite(Image.fromarray(face_rig.mouths_cpu[m_override], mode="RGBA"))
        else:
            tile.alpha_composite(Image.fromarray(mouth_cpu, mode="RGBA"))
        if fx_k and fx_k in face_rig.fx_cpu:
            tile.alpha_composite(Image.fromarray(face_rig.fx_cpu[fx_k], mode="RGBA"))

        tile_sm = tile.convert("RGB").resize((cell, cell), Image.Resampling.LANCZOS)
        sheet.paste(tile_sm, (c * cell, r * cell))
        draw.rectangle((c * cell, r * cell, c * cell + cell - 1, r * cell + cell - 1), outline=(52, 56, 66), width=2)
        draw.rectangle((c * cell + 4, r * cell + 4, c * cell + cell - 4, r * cell + 24), fill=(18, 20, 26))
        draw.text((c * cell + 10, r * cell + 8), label, fill=(242, 244, 248))

    sheet.save(out_path)
