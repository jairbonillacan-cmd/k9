"""
Roblox Showcase V6 3D World Sets, 3x-Supersampled World Textures & Macro Insert Stages.

Owned module: `demo_1min_v2/v6/sets_showcase_v6.py`
Exports:
  1. `register_v6_world_textures(eng)` -> registers crisp 3x-supersampled textures into `eng.tex`:
       - "v6_board_before", "v6_board_after" (exact 1.60:1 aspect ratio, zero stretched text)
       - "v6_stud_tile" (classic Roblox SmoothPlastic/Stud architectural trim)
       - "v6_godray" (feathered soft diagonal volumetric light shaft)
       - "v6_cafe_menu", "v6_stained_glass_v6" (harbor café chalkboard & warm cathedral stained glass)
       - plus high-craft supporting textures ("v6_roulette_wheel", "v6_marble_v6",
         "v6_wood_planks_v6", "v6_ocean_day", "v6_banner_v6")
  2. Three 3-layer Roblox Showcase sets (Foreground bokeh -> Midground stage -> Rich Background vista,
     strictly preserving the `+Z` front camera corridor and all character stage slots):
       - `build_coliseo_v6(eng, t, draw_crowd_fn=None, particles=None, emit_flames=True) -> dict`
       - `build_guild_hall_v6(eng, t, after_win=False, particles=None) -> dict`
       - `build_harbor_cafe_v6(eng, t, particles=None) -> dict`
  3. Dedicated close-up Macro Insert showcase stages around origin `(0, 2.0, 0)`:
       - `build_macro_insert_stage_v6(eng, kind: str, t: float, particles=None) -> dict`
         supporting: "insert_gomita_palm", "insert_rank_wheel", "insert_gomita_table",
                     "insert_crimson_crystal", "insert_swap_hands"
"""
from __future__ import annotations

import inspect
import math
import os
import sys
from typing import Dict, Optional, Tuple

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Robust import of MaterialMode whether invoked as package or script
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)
try:
    from contracts_v6 import MaterialMode
except ImportError:
    from demo_1min_v2.v6.contracts_v6 import MaterialMode


# ===========================================================================
# 0. FONT & ENGINE COMPATIBILITY HELPERS
# ===========================================================================
FONT_DIR = r"C:\Windows\Fonts"


def _find_font(candidates: Tuple[str, ...]) -> str:
    for name in candidates:
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            return p
    return os.path.join(FONT_DIR, "arialbd.ttf")


FONT_REG = _find_font(("segoeui.ttf", "arial.ttf"))
FONT_BOLD = _find_font(("segoeuib.ttf", "arialbd.ttf"))
FONT_DISP = _find_font(("bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf"))
FONT_MONO = _find_font(("consolab.ttf", "segoeuib.ttf"))

_QUEUE_HAS_MAT_MODE: Dict[type, bool] = {}


def _trs(pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)) -> np.ndarray:
    """Row-major 4x4 TRS matrix matching engine_3d.mat_trs (T @ Ry @ Rx @ Rz @ S)."""
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = float(pos[0]), float(pos[1]), float(pos[2])
    if rot[1]:
        r = math.radians(rot[1])
        c, s = math.cos(r), math.sin(r)
        ry = np.eye(4, dtype=np.float32)
        ry[0, 0], ry[0, 2], ry[2, 0], ry[2, 2] = c, s, -s, c
        m = m @ ry
    if rot[0]:
        r = math.radians(rot[0])
        c, s = math.cos(r), math.sin(r)
        rx = np.eye(4, dtype=np.float32)
        rx[1, 1], rx[1, 2], rx[2, 1], rx[2, 2] = c, -s, s, c
        m = m @ rx
    if rot[2]:
        r = math.radians(rot[2])
        c, s = math.cos(r), math.sin(r)
        rz = np.eye(4, dtype=np.float32)
        rz[0, 0], rz[0, 1], rz[1, 0], rz[1, 1] = c, -s, s, c
        m = m @ rz
    if scale != (1.0, 1.0, 1.0) and scale != (1, 1, 1):
        sc = np.eye(4, dtype=np.float32)
        sc[0, 0], sc[1, 1], sc[2, 2] = float(scale[0]), float(scale[1]), float(scale[2])
        m = m @ sc
    return m


def _supports_mat_mode(eng) -> bool:
    cls = type(eng)
    if cls not in _QUEUE_HAS_MAT_MODE:
        try:
            sig = inspect.signature(eng.queue)
            _QUEUE_HAS_MAT_MODE[cls] = "mat_mode" in sig.parameters
        except (TypeError, ValueError):
            _QUEUE_HAS_MAT_MODE[cls] = False
    return _QUEUE_HAS_MAT_MODE[cls]


def _q(
    eng,
    mesh: str,
    model: np.ndarray,
    color=(1.0, 1.0, 1.0, 1.0),
    tex=None,
    uv_scale=(1.0, 1.0),
    emissive: float = 0.0,
    spec_str: float = 0.24,
    spec_pow: float = 34.0,
    unlit: bool = False,
    cast_shadow: bool = True,
    alpha: bool = False,
    double_sided: bool = False,
    mat_mode: MaterialMode = MaterialMode.SMOOTH_PLASTIC,
) -> None:
    """Engine-agnostic draw helper forwarding `mat_mode` when the V6 engine supports it."""
    if isinstance(tex, str):
        tex = eng.tex.get(tex)
    if mesh not in eng.meshes:
        mesh = "box"
    kwargs = dict(
        color=color,
        tex=tex,
        uv_scale=uv_scale,
        emissive=emissive,
        spec_str=spec_str,
        spec_pow=spec_pow,
        unlit=unlit,
        cast_shadow=cast_shadow,
        alpha=alpha,
        double_sided=double_sided,
    )
    if _supports_mat_mode(eng):
        kwargs["mat_mode"] = int(mat_mode)
    eng.queue(mesh, model, **kwargs)


def _pick_mesh(eng, preferred: str, fallback: str = "box") -> str:
    return preferred if preferred in eng.meshes else fallback


def _upload(eng, rgba: np.ndarray, repeat: bool = False, mipmap: bool = True):
    if hasattr(eng, "_upload_tex"):
        return eng._upload_tex(rgba, repeat=repeat, mipmap=mipmap)
    h, w, _ = rgba.shape
    t = eng.ctx.texture((w, h), 4, rgba.tobytes())
    t.repeat_x = repeat
    t.repeat_y = repeat
    if mipmap:
        t.build_mipmaps()
        t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    else:
        t.filter = (moderngl.LINEAR, moderngl.LINEAR)
    return t


def _ensure_v6_textures(eng) -> None:
    if "v6_board_before" not in eng.tex:
        register_v6_world_textures(eng)


def _clone_env(env_tpl: dict) -> dict:
    """Return a fresh shallow copy of an env dict so caller mutations never pollute cached templates."""
    return {
        **env_tpl,
        "pt_lights": list(env_tpl.get("pt_lights", ())),
    }


def _activate_static_set(eng, cache_key: Tuple, static_fn) -> dict:
    """Activate GPU-batched static set geometry when supported by `eng`, else build directly."""
    if hasattr(eng, "activate_static_set"):
        return eng.activate_static_set(cache_key, static_fn)
    return _clone_env(static_fn())


# ===========================================================================
# 1. 3X-SUPERSAMPLED CRISP WORLD TEXTURE GENERATORS
# ===========================================================================
def _make_guild_board_v6_rgba(after_win: bool = False) -> np.ndarray:
    """
    3x-supersampled crisp Roblox dark-slate Guild Ranking Board (1600x1000, exact 1.60:1 ratio).
    Zero stretched V1 text, zero tofu emojis, crisp vector badges & dynamic hierarchy.
    """
    W, H = 1600, 1000
    S = 3
    SW, SH = W * S, H * S

    # Subtle vertical slate gradient (richer dark studio depth)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    top_rgb = np.array([22, 27, 40], dtype=np.float32)
    bot_rgb = np.array([12, 15, 24], dtype=np.float32)
    grad = (top_rgb * (1.0 - yy) + bot_rgb * yy).astype(np.uint8)
    # Use RGB base + RGBA draw mode so PIL genuinely alpha-blends translucent hairlines/fills!
    bg_arr = np.zeros((H, W, 3), dtype=np.uint8)
    bg_arr[:, :, :3] = grad[:, None, :]
    im = Image.fromarray(bg_arr, mode="RGB").resize((SW, SH), Image.Resampling.BILINEAR)

    d = ImageDraw.Draw(im, "RGBA")
    grid_col = (255, 255, 255, 14)
    step = 48 * S
    for gx in range(72 * S, SW - 72 * S, step):
        for gy in range(150 * S, SH - 72 * S, step):
            d.ellipse((gx - 2 * S, gy - 2 * S, gx + 2 * S, gy + 2 * S), fill=grid_col)

    # Outer brushed-gold inset hairline frame + dark inner bevel
    gold_line = (224, 178, 72, 230)
    gold_soft = (224, 178, 72, 75)
    hairline = (255, 255, 255, 34)
    d.rounded_rectangle(
        (26 * S, 26 * S, (W - 26) * S, (H - 26) * S),
        radius=22 * S,
        outline=gold_line,
        width=4 * S,
    )
    d.rounded_rectangle(
        (42 * S, 42 * S, (W - 42) * S, (H - 42) * S),
        radius=16 * S,
        outline=gold_soft,
        width=2 * S,
    )

    # Corner brass architectural rivets
    for rx, ry in ((56, 56), (W - 56, 56), (56, H - 56), (W - 56, H - 56)):
        d.ellipse(((rx - 8) * S, (ry - 8) * S, (rx + 8) * S, (ry + 8) * S), fill=(214, 168, 66, 220))
        d.ellipse(((rx - 4) * S, (ry - 4) * S, (rx + 2) * S, (ry + 2) * S), fill=(255, 242, 188, 200))

    # Fonts (3x supersampled)
    f_kicker = ImageFont.truetype(FONT_MONO, 22 * S)
    f_title = ImageFont.truetype(FONT_DISP, 56 * S)
    f_tag = ImageFont.truetype(FONT_BOLD, 24 * S)
    f_rank = ImageFont.truetype(FONT_DISP, 48 * S)
    f_name = ImageFont.truetype(FONT_BOLD, 42 * S)
    f_meta = ImageFont.truetype(FONT_REG, 28 * S)
    f_pts = ImageFont.truetype(FONT_MONO, 36 * S)
    f_sep = ImageFont.truetype(FONT_REG, 26 * S)

    # Header Emblem (vector golden crown/shield crest on left)
    ex, ey = 122 * S, 118 * S
    d.rounded_rectangle((ex - 36 * S, ey - 36 * S, ex + 36 * S, ey + 36 * S),
                        radius=14 * S, fill=(38, 32, 22, 255), outline=gold_line, width=3 * S)
    crown_pts = [
        (ex - 20 * S, ey + 14 * S),
        (ex - 22 * S, ey - 10 * S),
        (ex - 9 * S, ey + 1 * S),
        (ex, ey - 17 * S),
        (ex + 9 * S, ey + 1 * S),
        (ex + 22 * S, ey - 10 * S),
        (ex + 20 * S, ey + 14 * S),
    ]
    d.polygon(crown_pts, fill=(246, 198, 72, 255))
    d.rectangle((ex - 20 * S, ey + 17 * S, ex + 20 * S, ey + 23 * S), fill=(246, 198, 72, 255))

    # Header titles
    kicker = "COPA DE LOS 5 REINOS  ·  CLASIFICACIÓN OFICIAL" if after_win else "SALÓN DE GREMIOS  ·  TABLA OFICIAL"
    main_title = "Resultado Final · Temporada 1" if after_win else "Ranking de Gremios · 5 Reinos"
    d.text((184 * S, 86 * S), kicker, font=f_kicker, fill=(198, 174, 112, 240), anchor="lm")
    d.text((184 * S, 134 * S), main_title, font=f_title, fill=(246, 248, 252, 255), anchor="lm")

    def _draw_dynamic_pill(
        anchor_x: int,
        cy_px: int,
        text: str,
        font: ImageFont.FreeTypeFont,
        fill_col,
        outline_col=None,
        text_col=(246, 248, 252, 255),
        pad_x: int = 26,
        pad_y: int = 14,
        dot_col=None,
        align: str = "right",
        radius: int = 12,
        stroke_w: int = 2,
    ):
        """Measure exact `textbbox` and draw a guaranteed zero-overflow rounded pill badge."""
        tb = d.textbbox((0, 0), text, font=font)
        tw = tb[2] - tb[0]
        th = tb[3] - tb[1]
        dot_r = 6 * S
        dot_gap = 14 * S if dot_col is not None else 0
        dot_w = (dot_r * 2 + dot_gap) if dot_col is not None else 0
        pw = tw + dot_w + pad_x * 2 * S
        ph = max(48 * S, th + pad_y * 2 * S)
        if align == "right":
            x1_p = anchor_x
            x0_p = x1_p - pw
        elif align == "center":
            x0_p = anchor_x - pw // 2
            x1_p = x0_p + pw
        else:
            x0_p = anchor_x
            x1_p = x0_p + pw
        y0_p = cy_px - ph // 2
        y1_p = y0_p + ph
        d.rounded_rectangle(
            (x0_p, y0_p, x1_p, y1_p),
            radius=radius * S,
            fill=fill_col,
            outline=outline_col,
            width=stroke_w * S if outline_col is not None else 0,
        )
        tx_p = x0_p + pad_x * S
        if dot_col is not None:
            dcx = tx_p + dot_r
            d.ellipse((dcx - dot_r, cy_px - dot_r, dcx + dot_r, cy_px + dot_r), fill=dot_col)
            tx_p += dot_w
        d.text((tx_p, cy_px), text, font=font, fill=text_col, anchor="lm")

    # Right header status pill (dynamically sized from textbbox — ZERO border overflow!)
    pill_txt = "TEMPORADA 2 · PARCHE 2.0" if after_win else "TEMPORADA 1 · EN CURSO"
    pill_col = (212, 62, 74, 255) if after_win else (228, 178, 66, 255)
    _draw_dynamic_pill(
        anchor_x=(W - 84) * S,
        cy_px=117 * S,
        text=pill_txt,
        font=f_tag,
        fill_col=(26, 30, 44, 255),
        outline_col=(255, 255, 255, 48),
        text_col=(232, 237, 248, 255),
        pad_x=24,
        pad_y=14,
        dot_col=pill_col,
        align="right",
        radius=12,
        stroke_w=2,
    )

    # Crisp divider below header
    d.line([(84 * S, 184 * S), ((W - 84) * S, 184 * S)], fill=(224, 178, 72, 130), width=3 * S)

    if not after_win:
        # Column headers
        d.text((146 * S, 218 * S), "PUESTO", font=f_kicker, fill=(138, 148, 168, 255), anchor="mm")
        d.text((254 * S, 218 * S), "GREMIO", font=f_kicker, fill=(138, 148, 168, 255), anchor="lm")
        d.text((1060 * S, 218 * S), "CLASE", font=f_kicker, fill=(138, 148, 168, 255), anchor="mm")
        d.text((1494 * S, 218 * S), "PUNTOS", font=f_kicker, fill=(138, 148, 168, 255), anchor="rm")

        rows = [
            ("#1", "Legión Dorada", "Rango S", "99,990 pts", (246, 198, 68, 255), (42, 36, 24, 245), True),
            ("#2", "Escuadrón Escarcha", "Rango A", "84,200 pts", (102, 212, 248, 255), (24, 30, 46, 238), False),
            ("#3", "Sombras del Sur", "Rango A", "79,500 pts", (180, 142, 248, 255), (24, 30, 46, 238), False),
        ]
        y = 304
        for rk, name, cls_txt, pts, accent, bg_fill, is_top in rows:
            x0, x1 = 84 * S, (W - 84) * S
            y0, y1 = (y - 52) * S, (y + 52) * S
            d.rounded_rectangle((x0, y0, x1, y1), radius=16 * S, fill=bg_fill,
                                outline=accent if is_top else hairline, width=(3 if is_top else 2) * S)
            # Left vertical accent bar
            d.rounded_rectangle((x0 + 10 * S, y0 + 16 * S, x0 + 18 * S, y1 - 16 * S),
                                radius=4 * S, fill=accent)
            d.text((146 * S, y * S), rk, font=f_rank, fill=accent, anchor="mm")
            d.text((254 * S, y * S), name, font=f_name, fill=(248, 250, 254, 255), anchor="lm")
            # Class badge pill (dynamically sized!)
            _draw_dynamic_pill(
                anchor_x=1060 * S,
                cy_px=y * S,
                text=cls_txt,
                font=f_meta,
                fill_col=(18, 22, 34, 224),
                outline_col=(accent[0], accent[1], accent[2], 145),
                text_col=accent,
                pad_x=24,
                pad_y=10,
                align="center",
                radius=10,
                stroke_w=2,
            )
            d.text((1494 * S, y * S), pts, font=f_pts, fill=(242, 245, 252, 255) if not is_top else accent, anchor="rm")
            y += 126

        # Subtle ellipsis separator row
        sep_y = 668
        d.line([(120 * S, sep_y * S), (560 * S, sep_y * S)], fill=(255, 255, 255, 30), width=2 * S)
        d.line([(1040 * S, sep_y * S), (1480 * S, sep_y * S)], fill=(255, 255, 255, 30), width=2 * S)
        d.text((800 * S, sep_y * S), "· · ·   95 gremios clasificados   · · ·",
               font=f_sep, fill=(142, 152, 174, 235), anchor="mm")

        # Bottom highlighted row: #99 Los Sobras
        y99 = 790
        x0, x1 = 84 * S, (W - 84) * S
        y0, y1 = (y99 - 62) * S, (y99 + 62) * S
        crim = (238, 84, 94, 255)
        d.rounded_rectangle((x0, y0, x1, y1), radius=16 * S, fill=(52, 20, 28, 248),
                            outline=crim, width=3 * S)
        d.rounded_rectangle((x0 + 10 * S, y0 + 18 * S, x0 + 18 * S, y1 - 18 * S), radius=4 * S, fill=crim)
        d.text((152 * S, y99 * S), "#99", font=f_rank, fill=crim, anchor="mm")
        d.text((254 * S, (y99 - 14) * S), "Los Sobras", font=f_name, fill=(252, 248, 250, 255), anchor="lm")
        d.text((254 * S, (y99 + 28) * S), "Capitán: Kiro  ·  Último lugar", font=f_meta, fill=(208, 166, 172, 240), anchor="lm")
        _draw_dynamic_pill(
            anchor_x=1060 * S,
            cy_px=y99 * S,
            text="Rango F",
            font=f_tag,
            fill_col=(186, 36, 48, 255),
            text_col=(255, 255, 255, 255),
            pad_x=28,
            pad_y=12,
            align="center",
            radius=10,
        )
        d.text((1494 * S, y99 * S), "0 pts", font=f_pts, fill=crim, anchor="rm")
    else:
        # AFTER WIN: #1 Los Sobras (Campeón) + Parche 2.0: 5 g máx.
        x0, x1 = 84 * S, (W - 84) * S

        # Row 1: #1 Los Sobras (Campeón)
        y1c = 294
        em_col = (72, 228, 146, 255)
        d.rounded_rectangle((x0, (y1c - 64) * S, x1, (y1c + 64) * S), radius=18 * S,
                            fill=(18, 48, 36, 250), outline=em_col, width=4 * S)
        d.rounded_rectangle((x0 + 12 * S, (y1c - 44) * S, x0 + 22 * S, (y1c + 44) * S),
                            radius=4 * S, fill=em_col)
        d.text((150 * S, y1c * S), "#1", font=ImageFont.truetype(FONT_DISP, 56 * S), fill=(250, 212, 78, 255), anchor="mm")
        d.text((246 * S, (y1c - 14) * S), "Los Sobras (Campeón)", font=ImageFont.truetype(FONT_BOLD, 46 * S),
               fill=(250, 254, 252, 255), anchor="lm")
        d.text((246 * S, (y1c + 30) * S), "Ganadores de la Copa de los 5 Reinos", font=f_meta,
               fill=(164, 224, 192, 245), anchor="lm")
        _draw_dynamic_pill(
            anchor_x=1484 * S,
            cy_px=y1c * S,
            text="CAMPEÓN OFICIAL",
            font=f_tag,
            fill_col=(244, 196, 62, 255),
            text_col=(24, 18, 10, 255),
            pad_x=32,
            pad_y=14,
            align="right",
            radius=12,
        )

        # Row 2: #2 Legión Dorada
        y2c = 440
        d.rounded_rectangle((x0, (y2c - 48) * S, x1, (y2c + 48) * S), radius=14 * S,
                            fill=(24, 30, 44, 240), outline=hairline, width=2 * S)
        d.text((150 * S, y2c * S), "#2", font=f_rank, fill=(234, 188, 76, 255), anchor="mm")
        d.text((246 * S, y2c * S), "Legión Dorada", font=f_name, fill=(224, 228, 238, 255), anchor="lm")
        d.text((1484 * S, y2c * S), "Eliminado · Semifinal", font=f_meta, fill=(166, 174, 190, 240), anchor="rm")

        # Row 3: Intercambio de bolsillo
        y3c = 556
        d.rounded_rectangle((x0, (y3c - 44) * S, x1, (y3c + 44) * S), radius=14 * S,
                            fill=(22, 34, 48, 240), outline=(88, 206, 236, 140), width=2 * S)
        d.text((150 * S, y3c * S), "S+", font=f_rank, fill=(96, 224, 252, 255), anchor="mm")
        d.text((246 * S, y3c * S), "Intercambio de bolsillo", font=f_name, fill=(240, 246, 254, 255), anchor="lm")
        d.text((1484 * S, y3c * S), "Habilidad destacada", font=f_meta, fill=(124, 218, 244, 240), anchor="rm")

        # Prominent Server Patch 2.0 Balance Banner (drawn vector warning icon — zero tofu boxes!)
        yp = 760
        crim = (232, 68, 78, 255)
        d.rounded_rectangle((x0, (yp - 114) * S, x1, (yp + 114) * S), radius=18 * S,
                            fill=(48, 16, 24, 252), outline=crim, width=4 * S)
        d.rounded_rectangle((x0 + 12 * S, (yp - 92) * S, x0 + 24 * S, (yp + 92) * S), radius=4 * S, fill=crim)

        # Clean vector warning triangle badge on left
        wx, wy = 166 * S, yp * S
        tri = [(wx, wy - 44 * S), (wx + 46 * S, wy + 36 * S), (wx - 46 * S, wy + 36 * S)]
        d.polygon(tri, fill=crim)
        d.rounded_rectangle((wx - 5 * S, wy - 20 * S, wx + 5 * S, wy + 10 * S), radius=3 * S, fill=(255, 250, 250, 255))
        d.ellipse((wx - 6 * S, wy + 18 * S, wx + 6 * S, wy + 30 * S), fill=(255, 250, 250, 255))

        d.text((254 * S, (yp - 56) * S), "AVISO URGENTE DE LOS ADMINISTRADORES",
               font=f_kicker, fill=(246, 152, 158, 255), anchor="lm")
        d.text((254 * S, (yp + 2) * S), "Parche 2.0: 5 g máx.",
               font=ImageFont.truetype(FONT_DISP, 64 * S), fill=(255, 250, 250, 255), anchor="lm")
        d.text((254 * S, (yp + 64) * S), "Intercambio de bolsillo nerfeado de 500 g a 5 gramos máximos",
               font=f_meta, fill=(230, 188, 192, 245), anchor="lm")

    # Guarantee 100% opaque board RGBA (RGB canvas with RGBA draw blends every translucent stroke cleanly!)
    out = im.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
    return np.array(out, dtype=np.uint8)


def _make_stud_tile_v6_rgba(size: int = 512) -> np.ndarray:
    """
    Subtle Classic Roblox SmoothPlastic/Stud architectural trim texture (repeatable).
    Neutral alabaster-ivory base so vertex/uniform color tints it cleanly (gold, marble, slate).
    """
    S = 2
    SZ = size * S
    im = Image.new("RGBA", (SZ, SZ), (234, 232, 226, 255))
    d = ImageDraw.Draw(im)

    cells = 4
    step = SZ // cells
    r_stud = int(step * 0.28)
    for gy in range(cells):
        for gx in range(cells):
            cx = gx * step + step // 2
            cy = gy * step + step // 2
            # Subtle square bevel grid groove
            d.rectangle((gx * step, gy * step, (gx + 1) * step - 1, (gy + 1) * step - 1),
                        outline=(214, 210, 202, 255), width=2 * S)
            # Soft ambient occlusion ring under stud (offset down-right)
            d.ellipse((cx - r_stud + 3 * S, cy - r_stud + 4 * S,
                       cx + r_stud + 3 * S, cy + r_stud + 4 * S),
                      fill=(196, 192, 184, 210))
            # Stud body
            d.ellipse((cx - r_stud, cy - r_stud, cx + r_stud, cy + r_stud),
                      fill=(242, 240, 235, 255), outline=(206, 202, 194, 255), width=2 * S)
            # Top-left satin specular arc highlight
            d.arc((cx - r_stud + 4 * S, cy - r_stud + 4 * S,
                   cx + r_stud - 4 * S, cy + r_stud - 4 * S),
                  200, 325, fill=(255, 255, 253, 220), width=3 * S)
            # Subtle recessed inner stud ring (iconic modern Roblox showcase stud!)
            ri = int(r_stud * 0.62)
            d.ellipse((cx - ri, cy - ri, cx + ri, cy + ri),
                      outline=(222, 218, 210, 180), width=2 * S)

    im = im.filter(ImageFilter.GaussianBlur(radius=0.8))
    return np.array(im.resize((size, size), Image.Resampling.LANCZOS), dtype=np.uint8)


def _make_godray_v6_rgba(size: int = 512) -> np.ndarray:
    """
    Soft volumetric light-shaft texture with guaranteed 0-alpha feathered borders on all 4 sides
    so tilted 3D god-ray planes never show sharp rectangular edges.
    """
    yy = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]  # 0=top source, 1=bottom floor
    xx = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]

    # Longitudinal envelope: soft fade-in from window/sky top, gentle dissipation toward floor
    fade_top = np.clip(yy / 0.16, 0.0, 1.0) ** 1.4
    fade_bot = np.clip((1.0 - yy) / 0.72, 0.0, 1.0) ** 1.85
    long_env = fade_top * fade_bot

    # Transverse Gaussian beam envelope + subtle multi-shaft striations
    dx = (xx - 0.5) * 2.0  # -1 .. +1
    edge_mask = np.clip(1.0 - np.abs(dx), 0.0, 1.0) ** 1.8
    main_beam = np.exp(-((dx / 0.58) ** 2))
    sub_rays = (
        0.52
        + 0.24 * np.exp(-(((dx + 0.24 - yy * 0.06) / 0.16) ** 2))
        + 0.26 * np.exp(-(((dx - 0.04 + yy * 0.03) / 0.14) ** 2))
        + 0.22 * np.exp(-(((dx - 0.28 + yy * 0.05) / 0.17) ** 2))
    )
    alpha = np.clip(long_env * edge_mask * main_beam * sub_rays * 1.15, 0.0, 1.0)
    # Guarantee exact 0 alpha on border pixels
    alpha[:4, :] = 0.0
    alpha[-4:, :] = 0.0
    alpha[:, :4] = 0.0
    alpha[:, -4:] = 0.0

    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    rgba[..., 0] = 255
    rgba[..., 1] = 248
    rgba[..., 2] = 224
    rgba[..., 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return rgba


def _make_cafe_menu_v6_rgba() -> np.ndarray:
    """
    3x-supersampled crisp Harbor Café chalkboard menu (1024x640, exact 1.60:1 aspect ratio).
    """
    W, H = 1024, 640
    S = 3
    SW, SH = W * S, H * S
    im = Image.new("RGB", (SW, SH), (24, 32, 36))
    d = ImageDraw.Draw(im, "RGBA")
    rng = np.random.default_rng(505)
    for _ in range(75):
        rx = int(rng.integers(40 * S, SW - 40 * S))
        ry = int(rng.integers(40 * S, SH - 40 * S))
        rr = int(rng.integers(18 * S, 52 * S))
        d.ellipse((rx - rr, ry - rr, rx + rr, ry + rr), fill=(242, 246, 240, 6))

    # Inner chalk double-line frame
    chalk_w = (244, 240, 228, 248)
    chalk_dim = (190, 198, 196, 220)
    chalk_gold = (244, 198, 92, 255)
    chalk_teal = (128, 218, 212, 255)

    d.rounded_rectangle((24 * S, 24 * S, (W - 24) * S, (H - 24) * S),
                        radius=14 * S, outline=(244, 240, 228, 150), width=3 * S)
    d.rounded_rectangle((36 * S, 36 * S, (W - 36) * S, (H - 36) * S),
                        radius=10 * S, outline=(244, 198, 92, 110), width=2 * S)

    f_hdr = ImageFont.truetype(FONT_DISP, 46 * S)
    f_sub = ImageFont.truetype(FONT_MONO, 20 * S)
    f_cat = ImageFont.truetype(FONT_BOLD, 28 * S)
    f_item = ImageFont.truetype(FONT_REG, 28 * S)
    f_price = ImageFont.truetype(FONT_MONO, 28 * S)

    # Title + wave rule
    d.text((512 * S, 86 * S), "CAFETERÍA DEL PUERTO", font=f_hdr, fill=chalk_gold, anchor="mm")
    d.text((512 * S, 128 * S), "COCINA CALIENTE  ·  MUELLE SUR", font=f_sub, fill=chalk_teal, anchor="mm")
    d.line([(80 * S, 158 * S), ((W - 80) * S, 158 * S)], fill=(244, 240, 228, 110), width=2 * S)
    # Center vertical divider
    d.line([(512 * S, 186 * S), (512 * S, 514 * S)], fill=(244, 240, 228, 65), width=2 * S)

    # Left column: Especiales
    d.text((78 * S, 204 * S), "ESPECIALES", font=f_cat, fill=chalk_gold, anchor="lm")
    left_items = [
        ("Sopa de tomate", "12 G"),
        ("Tacos del puerto", "15 G"),
        ("Pan de miel", "8 G"),
        ("Empanada tibia", "10 G"),
    ]
    y = 266
    for nm, pr in left_items:
        d.text((78 * S, y * S), nm, font=f_item, fill=chalk_w, anchor="lm")
        d.text((470 * S, y * S), pr, font=f_price, fill=chalk_gold, anchor="rm")
        y += 64

    # Right column: Bebidas
    d.text((554 * S, 204 * S), "BEBIDAS", font=f_cat, fill=chalk_teal, anchor="lm")
    right_items = [
        ("Café americano", "6 G"),
        ("Chocolate caliente", "9 G"),
        ("Té de canela", "7 G"),
        ("Jugo de guayaba", "8 G"),
    ]
    y = 266
    for nm, pr in right_items:
        d.text((554 * S, y * S), nm, font=f_item, fill=chalk_w, anchor="lm")
        d.text((946 * S, y * S), pr, font=f_price, fill=chalk_teal, anchor="rm")
        y += 64

    # Bottom footer strip
    d.rounded_rectangle((132 * S, 534 * S, (W - 132) * S, 586 * S),
                        radius=10 * S, fill=(36, 48, 52, 240), outline=(244, 198, 92, 130), width=2 * S)
    d.text((512 * S, 560 * S), "Recién hecho cada mañana  ·  Bienvenidos aventureros",
           font=ImageFont.truetype(FONT_REG, 22 * S), fill=chalk_dim, anchor="mm")

    out = im.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
    return np.array(out, dtype=np.uint8)


def _make_stained_glass_v6_rgba() -> np.ndarray:
    """
    Luminous warm cathedral stained glass (512x1024, exact 1:2 tall arched window aspect ratio).
    Features golden sunlit sunburst rose top medallion, amber-gold & sapphire geometric leaded panes,
    and glowing backlit radial luminosity.
    """
    W, H = 512, 1024
    im = Image.new("RGBA", (W, H), (24, 22, 30, 255))
    d = ImageDraw.Draw(im)

    # Outer stone-lead arch background
    cx = W // 2
    arch_cy = 248
    arch_r = 228

    # Glowing luminous warm panes inside rectangular lower bay + arched upper bay
    pane_palette = [
        (248, 196, 78), (255, 224, 118), (236, 152, 54),
        (72, 142, 224), (214, 72, 68), (252, 212, 98),
    ]
    cols, rows = 4, 9
    pad = 24
    pw = (W - pad * 2) // cols
    ph = (H - pad * 2) // rows

    for r in range(rows):
        for c in range(cols):
            x0 = pad + c * pw
            y0 = pad + r * ph
            x1 = x0 + pw
            y1 = y0 + ph
            # Warm center panes, richer sapphire/ruby border panes
            if c in (1, 2):
                col = pane_palette[(r * 2 + c) % 3]
            else:
                col = pane_palette[3 + ((r + c) % 3)]
            # Brighten upper sun-facing panes subtly
            lift = 1.12 - 0.18 * (r / rows)
            rc = tuple(min(255, int(v * lift)) for v in col) + (255,)
            d.rectangle((x0 + 5, y0 + 5, x1 - 5, y1 - 5), fill=rc, outline=(28, 24, 32, 255), width=6)
            # Subtle inner diamond leaded mullions inside each pane
            mx, my = (x0 + x1) // 2, (y0 + y1) // 2
            d.polygon([(mx, y0 + 14), (x1 - 14, my), (mx, y1 - 14), (x0 + 14, my)],
                      outline=(34, 28, 38, 210), width=4)

    # Luminous upper rose sun medallion (cathedral centerpiece!)
    d.ellipse((cx - 148, arch_cy - 148, cx + 148, arch_cy + 148),
              fill=(255, 220, 108, 255), outline=(26, 22, 30, 255), width=12)
    for k in range(12):
        a0 = k * 30.0
        a1 = a0 + 30.0
        col = (255, 236, 146, 255) if k % 2 == 0 else (238, 134, 52, 255)
        d.pieslice((cx - 138, arch_cy - 138, cx + 138, arch_cy + 138),
                   a0, a1, fill=col, outline=(28, 24, 32, 255), width=5)
    d.ellipse((cx - 56, arch_cy - 56, cx + 56, arch_cy + 56),
              fill=(232, 62, 66, 255), outline=(255, 232, 132, 255), width=8)
    d.ellipse((cx - 22, arch_cy - 22, cx + 22, arch_cy + 22),
              fill=(255, 248, 206, 255))

    # Crisp Gothic lancet dark-lead arch mask around upper corners
    mask_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mask_ov)
    # Dark stone spandrel corners outside top semicircle arch
    yy, xx = np.mgrid[0:H, 0:W]
    outside_arch = (yy < arch_cy) & (((xx - cx) ** 2 + (yy - arch_cy) ** 2) > (arch_r ** 2))
    spandrel = np.zeros((H, W, 4), dtype=np.uint8)
    spandrel[outside_arch] = (54, 48, 44, 255)
    im.alpha_composite(Image.fromarray(spandrel, mode="RGBA"))

    # Strong leaded arch border + center iron mullion bar
    d = ImageDraw.Draw(im)
    d.arc((cx - arch_r, arch_cy - arch_r, cx + arch_r, arch_cy + arch_r),
          180, 360, fill=(30, 26, 34, 255), width=16)
    d.rectangle((0, 0, 28, H), fill=(46, 40, 38, 255))
    d.rectangle((W - 28, 0, W, H), fill=(46, 40, 38, 255))
    d.rectangle((0, H - 28, W, H), fill=(46, 40, 38, 255))
    d.line([(cx, arch_cy + 148), (cx, H - 24)], fill=(30, 26, 34, 255), width=12)
    d.line([(24, arch_cy + 148), (W - 24, arch_cy + 148)], fill=(30, 26, 34, 255), width=12)

    # Soft inner sunlit glow wash
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((cx - 190, 120, cx + 190, 620), fill=(255, 242, 186, 65))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=38)))
    return np.array(im, dtype=np.uint8)


def _make_roulette_wheel_v6_rgba(size: int = 1024) -> np.ndarray:
    """
    3x-supersampled ultra-crisp 3D Rank Wheel texture (1024x1024).
    The crimson `F` wedge is centered EXACTLY at 270 deg (12 o'clock / top of quad when rot_z=0)
    so it reads effortlessly both in Guild Hall and in `insert_rank_wheel` macro close-ups!
    """
    S = 2
    SZ = size * S
    im = Image.new("RGBA", (SZ, SZ), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cy = SZ // 2
    R = int(SZ * 0.468)

    # 8 wedges: index 0 centered at 270 deg (12 o'clock) -> spans 247.5 .. 292.5 deg!
    wedges = [
        ("F", (196, 30, 44, 255), (255, 212, 102, 255)),  # Top 12 o'clock: unmistakable crimson F!
        ("S", (236, 178, 38, 255), (42, 26, 8, 255)),
        ("A", (46, 152, 232, 255), (255, 255, 255, 255)),
        ("B", (52, 178, 108, 255), (255, 255, 255, 255)),
        ("S", (244, 146, 36, 255), (42, 24, 8, 255)),
        ("A", (134, 84, 224, 255), (255, 255, 255, 255)),
        ("B", (48, 176, 198, 255), (255, 255, 255, 255)),
        ("C", (222, 114, 72, 255), (255, 255, 255, 255)),
    ]
    n = len(wedges)
    step = 360.0 / n
    start_base = 270.0 - step * 0.5  # 247.5 deg so wedge 0 ("F") sits centered at 270 deg!

    # Outer dark slate rim ring
    d.ellipse((cx - R - 18 * S, cy - R - 18 * S, cx + R + 18 * S, cy + R + 18 * S),
              fill=(24, 26, 36, 255), outline=(238, 194, 72, 255), width=12 * S)

    f_big = ImageFont.truetype(FONT_DISP, 112 * S)
    f_f = ImageFont.truetype(FONT_DISP, 134 * S)
    f_sub = ImageFont.truetype(FONT_BOLD, 28 * S)

    for i, (lbl, col, txt_col) in enumerate(wedges):
        a0 = start_base + i * step
        a1 = a0 + step
        d.pieslice((cx - R, cy - R, cx + R, cy + R), a0, a1,
                   fill=col, outline=(22, 24, 34, 255), width=8 * S)
        # Inner lighter satin radial highlight arc
        r_hi = int(R * 0.90)
        d.arc((cx - r_hi, cy - r_hi, cx + r_hi, cy + r_hi), a0 + 3, a1 - 3,
              fill=(255, 255, 255, 85 if lbl != "F" else 185), width=8 * S)

        am = math.radians(0.5 * (a0 + a1))
        dist = R * (0.64 if lbl != "F" else 0.63)
        tx = cx + math.cos(am) * dist
        ty = cy + math.sin(am) * dist

        if lbl == "F":
            # Crisp gold highlight border + unmistakable bold white-gold "F" + "RANGO" caption
            d.pieslice((cx - R + 8 * S, cy - R + 8 * S, cx + R - 8 * S, cy + R - 8 * S),
                       a0 + 1.5, a1 - 1.5, outline=(255, 224, 106, 255), width=7 * S)
            d.text((tx, ty - 16 * S), "F", font=f_f, fill=(255, 252, 245, 255), anchor="mm",
                   stroke_width=8 * S, stroke_fill=(44, 10, 14, 255))
            d.text((tx, ty + 68 * S), "RANGO F", font=f_sub, fill=(255, 226, 128, 255), anchor="mm")
        else:
            d.text((tx, ty), lbl, font=f_big, fill=txt_col, anchor="mm",
                   stroke_width=6 * S, stroke_fill=(18, 20, 28, 220))

    # Central brushed-gold hub medallion
    rh = int(R * 0.27)
    d.ellipse((cx - rh, cy - rh, cx + rh, cy + rh),
              fill=(26, 30, 42, 255), outline=(244, 198, 72, 255), width=12 * S)
    d.ellipse((cx - int(rh * 0.62), cy - int(rh * 0.62), cx + int(rh * 0.62), cy + int(rh * 0.62)),
              fill=(238, 192, 68, 255), outline=(255, 242, 186, 255), width=4 * S)
    return np.array(im.resize((size, size), Image.Resampling.LANCZOS), dtype=np.uint8)


def _make_marble_v6_rgba(size: int = 512) -> np.ndarray:
    """Refined warm architectural cream-ivory marble tile with subtle gold veins (repeatable)."""
    im = Image.new("RGBA", (size, size), (238, 233, 222, 255))
    d = ImageDraw.Draw(im)
    tile = size // 4
    for r in range(4):
        for c in range(4):
            alt = ((r + c) % 2 == 0)
            base = (242, 237, 226, 255) if alt else (231, 225, 212, 255)
            d.rectangle((c * tile + 2, r * tile + 2, (c + 1) * tile - 2, (r + 1) * tile - 2),
                        fill=base, outline=(204, 186, 144, 255), width=2)
    rng = np.random.default_rng(707)
    for _ in range(20):
        x0 = int(rng.integers(0, size))
        y0 = int(rng.integers(0, size))
        pts = [(x0, y0)]
        for _s in range(4):
            x0 += int(rng.integers(18, 56))
            y0 += int(rng.integers(-22, 34))
            pts.append((x0, y0))
        d.line(pts, fill=(214, 194, 152, 72), width=3)
    im = im.filter(ImageFilter.GaussianBlur(radius=0.8))
    return np.array(im, dtype=np.uint8)


def _make_wood_planks_v6_rgba(size: int = 512) -> np.ndarray:
    """Warm sunlit honey-walnut harbor café hardwood planks (repeatable)."""
    im = Image.new("RGBA", (size, size), (168, 118, 72, 255))
    d = ImageDraw.Draw(im)
    rows = 8
    rh = size // rows
    rng = np.random.default_rng(818)
    for r in range(rows):
        y0 = r * rh
        y1 = y0 + rh
        tone = int(rng.integers(-14, 16))
        col = (max(0, min(255, 174 + tone)), max(0, min(255, 122 + int(tone * 0.75))),
               max(0, min(255, 74 + int(tone * 0.5))), 255)
        d.rectangle((0, y0, size, y1), fill=col)
        # Subtle wood grain fibers
        for g in range(6):
            gy = y0 + int((g + 0.5) * rh / 6)
            gc = (col[0] - 12, col[1] - 10, col[2] - 8, 95)
            d.line([(0, gy), (size, gy + int(rng.integers(-2, 3)))], fill=gc, width=2)
        # Staggered vertical plank joint
        jx = int(((r * 193) + 84) % size)
        d.line([(jx, y0), (jx, y1)], fill=(96, 62, 36, 220), width=3)
        # Horizontal plank bevel seam
        d.line([(0, y0), (size, y0)], fill=(98, 64, 38, 225), width=3)
        d.line([(0, y0 + 3), (size, y0 + 3)], fill=(212, 162, 108, 120), width=2)
    return np.array(im, dtype=np.uint8)


def _make_ocean_day_v6_rgba(size: int = 512) -> np.ndarray:
    """Sunlit turquoise-azure coastal harbor water with shimmering wave crests (repeatable)."""
    im = Image.new("RGBA", (size, size), (26, 134, 186, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, size, 16):
        c = (32, 150, 204, 210) if (y // 16) % 2 == 0 else (22, 122, 174, 200)
        d.rectangle((0, y, size, y + 10), fill=c)
    rng = np.random.default_rng(612)
    for _ in range(95):
        x = int(rng.integers(0, size))
        y = int(rng.integers(0, size))
        w = int(rng.integers(18, 64))
        d.line([(x, y), (x + w, y)], fill=(192, 240, 255, 160), width=3)
    for _ in range(36):
        x = int(rng.integers(0, size))
        y = int(rng.integers(0, size))
        w = int(rng.integers(12, 36))
        d.line([(x, y), (x + w, y)], fill=(255, 248, 216, 195), width=2)
    im = im.filter(ImageFilter.GaussianBlur(radius=1.0))
    return np.array(im, dtype=np.uint8)


def _make_banner_v6_rgba(w: int = 256, h: int = 512) -> np.ndarray:
    """Refined ceremonial Coliseo/Guild pennant texture with gold trim & solar sword emblem."""
    im = Image.new("RGBA", (w, h), (176, 30, 42, 255))
    d = ImageDraw.Draw(im)
    gold = (244, 198, 68, 255)
    # Double gold border
    d.rectangle((14, 14, w - 14, h - 14), outline=gold, width=10)
    d.rectangle((28, 28, w - 28, h - 28), outline=(255, 232, 138, 160), width=3)
    # Heraldic medallion
    cx, cy = w // 2, int(h * 0.40)
    d.ellipse((cx - 64, cy - 64, cx + 64, cy + 64), fill=(116, 18, 34, 255), outline=gold, width=8)
    # 8-point stylized sunburst + minimalist sword
    for k in range(8):
        ang = math.radians(k * 45.0)
        d.line([(cx, cy), (cx + math.cos(ang) * 46, cy + math.sin(ang) * 46)], fill=gold, width=4)
    d.polygon([(cx, cy - 48), (cx + 12, cy + 18), (cx - 12, cy + 18)], fill=(252, 250, 244, 255))
    d.rectangle((cx - 28, cy + 14, cx + 28, cy + 23), fill=gold)
    d.rectangle((cx - 7, cy + 23, cx + 7, cy + 44), fill=gold)
    # Lower gold chevron stripes
    d.line([(40, int(h * 0.74)), (cx, int(h * 0.82)), (w - 40, int(h * 0.74))], fill=gold, width=9)
    d.line([(40, int(h * 0.80)), (cx, int(h * 0.88)), (w - 40, int(h * 0.80))], fill=gold, width=5)
    return np.array(im, dtype=np.uint8)


def register_v6_world_textures(eng) -> Dict[str, object]:
    """Generate and upload all crisp V6 world textures into `eng.tex`."""
    textures = {
        "v6_board_before": (_make_guild_board_v6_rgba(False), False, True),
        "v6_board_after": (_make_guild_board_v6_rgba(True), False, True),
        "v6_stud_tile": (_make_stud_tile_v6_rgba(512), True, True),
        "v6_godray": (_make_godray_v6_rgba(512), False, False),
        "v6_cafe_menu": (_make_cafe_menu_v6_rgba(), False, True),
        "v6_stained_glass_v6": (_make_stained_glass_v6_rgba(), False, True),
        "v6_roulette_wheel": (_make_roulette_wheel_v6_rgba(1024), False, True),
        "v6_marble_v6": (_make_marble_v6_rgba(512), True, True),
        "v6_wood_planks_v6": (_make_wood_planks_v6_rgba(512), True, True),
        "v6_ocean_day": (_make_ocean_day_v6_rgba(512), True, True),
        "v6_banner_v6": (_make_banner_v6_rgba(256, 512), False, True),
    }
    uploaded = {}
    for key, (rgba, repeat, mipmap) in textures.items():
        tex = _upload(eng, rgba, repeat=repeat, mipmap=mipmap)
        eng.tex[key] = tex
        uploaded[key] = tex
    return uploaded


# ===========================================================================
# 2. SHARED ARCHITECTURAL & SCENIC HELPERS
# ===========================================================================
def _draw_godray_plane(
    eng,
    pos: Tuple[float, float, float],
    rot: Tuple[float, float, float],
    size: Tuple[float, float],
    color=(1.0, 0.84, 0.48, 0.22),
    emissive: float = 0.42,
) -> None:
    """Soft diagonal volumetric god-ray plane using `v6_godray` feathered alpha texture."""
    _q(
        eng,
        "quad",
        _trs(pos, rot, (size[0], size[1], 1.0)),
        color=color,
        tex="v6_godray",
        emissive=emissive,
        unlit=True,
        cast_shadow=False,
        alpha=True,
        double_sided=True,
        mat_mode=MaterialMode.NEON,
    )


def _draw_velvet_stanchion_span(
    eng,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    draw_start_post: bool = True,
    draw_end_post: bool = True,
) -> None:
    """Polished brass stanchions linked by a graceful sagging catenary red velvet rope."""
    def _post(px: float, py: float, pz: float):
        # Weighted brass disk base + tapered collar
        _q(eng, "cyl", _trs((px, py + 0.06, pz), (0, 0, 0), (0.58, 0.12, 0.58)),
           color=(0.94, 0.76, 0.28, 1.0), spec_str=0.88, spec_pow=64.0, mat_mode=MaterialMode.METAL)
        _q(eng, "cyl", _trs((px, py + 0.16, pz), (0, 0, 0), (0.32, 0.12, 0.32)),
           color=(0.86, 0.68, 0.22, 1.0), spec_str=0.85, spec_pow=58.0, mat_mode=MaterialMode.METAL)
        # Sleek brass shaft
        _q(eng, "cyl", _trs((px, py + 0.92, pz), (0, 0, 0), (0.11, 1.56, 0.11)),
           color=(0.96, 0.80, 0.30, 1.0), spec_str=0.92, spec_pow=64.0, mat_mode=MaterialMode.METAL)
        # Crown ring + spherical brass finial
        _q(eng, "torus", _trs((px, py + 1.66, pz), (90, 0, 0), (0.42, 0.42, 0.42)),
           color=(0.98, 0.84, 0.34, 1.0), spec_str=0.92, mat_mode=MaterialMode.METAL)
        _q(eng, "sphere", _trs((px, py + 1.80, pz), (0, 0, 0), (0.24, 0.24, 0.24)),
           color=(1.0, 0.84, 0.32, 1.0), spec_str=0.95, spec_pow=64.0, mat_mode=MaterialMode.METAL)

    if draw_start_post:
        _post(*p0)
    if draw_end_post:
        _post(*p1)

    # Catenary red velvet rope dipping between p0 and p1 at hook height y + 1.62
    a = np.array([p0[0], p0[1] + 1.62, p0[2]], dtype=np.float32)
    b = np.array([p1[0], p1[1] + 1.62, p1[2]], dtype=np.float32)
    segs = 8
    sag = 0.36
    pts = []
    for i in range(segs + 1):
        u = i / float(segs)
        pt = a * (1.0 - u) + b * u
        pt[1] -= sag * math.sin(u * math.pi)
        pts.append(pt)
    for i in range(segs):
        q0, q1 = pts[i], pts[i + 1]
        mid = (q0 + q1) * 0.5
        dv = q1 - q0
        ln = float(np.linalg.norm(dv)) + 1e-6
        yaw = math.degrees(math.atan2(float(dv[0]), float(dv[2])))
        horiz = math.hypot(float(dv[0]), float(dv[2]))
        pitch = -math.degrees(math.atan2(float(dv[1]), max(1e-5, horiz)))
        _q(
            eng,
            "cyl",
            _trs((mid[0], mid[1], mid[2]), (pitch + 90.0, yaw, 0.0), (0.11, ln * 1.12, 0.11)),
            color=(0.74, 0.09, 0.14, 1.0),
            spec_str=0.14,
            spec_pow=18.0,
            mat_mode=MaterialMode.FABRIC,
        )


def _draw_trophy_v6(eng, pos: Tuple[float, float, float], scale: float = 1.0, t: float = 0.0) -> None:
    """Gleaming golden Copa de los 5 Reinos trophy on stepped marble & gold champion pedestal."""
    x, y, z = pos
    # Stepped marble-and-gold champion plinth
    _q(eng, "box", _trs((x, y + 0.16 * scale, z), (0, 0, 0), (2.25 * scale, 0.32 * scale, 2.25 * scale)),
       color=(0.94, 0.78, 0.28, 1.0), tex="v6_stud_tile", uv_scale=(2.0, 0.5),
       spec_str=0.82, spec_pow=54.0, mat_mode=MaterialMode.METAL)
    _q(eng, "box", _trs((x, y + 0.94 * scale, z), (0, 0, 0), (1.76 * scale, 1.28 * scale, 1.76 * scale)),
       color=(0.96, 0.93, 0.87, 1.0), tex="v6_marble_v6", uv_scale=(1.2, 1.0), spec_str=0.34)
    _q(eng, "box", _trs((x, y + 1.66 * scale, z), (0, 0, 0), (2.02 * scale, 0.18 * scale, 2.02 * scale)),
       color=(0.96, 0.78, 0.26, 1.0), spec_str=0.88, spec_pow=62.0, mat_mode=MaterialMode.METAL)
    # Velvet cushion pad under cup
    _q(eng, "box", _trs((x, y + 1.80 * scale, z), (0, 0, 0), (1.32 * scale, 0.14 * scale, 1.32 * scale)),
       color=(0.72, 0.10, 0.16, 1.0), spec_str=0.12, mat_mode=MaterialMode.FABRIC)

    # Gently hovering rotating golden chalice
    bob = math.sin(t * 2.5) * 0.07 * scale
    ty = y + 2.52 * scale + bob
    rot_y = (t * 26.0) % 360.0
    _q(eng, "cyl", _trs((x, ty - 0.54 * scale, z), (0, rot_y, 0), (0.82 * scale, 0.20 * scale, 0.82 * scale)),
       color=(1.0, 0.82, 0.24, 1.0), spec_str=0.94, spec_pow=64.0, emissive=0.22, mat_mode=MaterialMode.METAL)
    _q(eng, "cyl", _trs((x, ty - 0.22 * scale, z), (0, rot_y, 0), (0.28 * scale, 0.52 * scale, 0.28 * scale)),
       color=(1.0, 0.82, 0.24, 1.0), spec_str=0.94, spec_pow=64.0, emissive=0.22, mat_mode=MaterialMode.METAL)
    _q(eng, "cyl", _trs((x, ty + 0.34 * scale, z), (0, rot_y, 0), (1.06 * scale, 0.94 * scale, 1.06 * scale)),
       color=(1.0, 0.86, 0.28, 1.0), spec_str=0.96, spec_pow=64.0, emissive=0.34, mat_mode=MaterialMode.METAL)
    _q(eng, "torus", _trs((x, ty + 0.82 * scale, z), (90, rot_y, 0), (2.42 * scale, 2.42 * scale, 1.8 * scale)),
       color=(1.0, 0.88, 0.34, 1.0), spec_str=0.96, spec_pow=64.0, emissive=0.38, mat_mode=MaterialMode.METAL)
    for sx in (-0.64, 0.64):
        ang_r = math.radians(rot_y)
        hx = x + math.cos(ang_r) * sx * scale
        hz = z - math.sin(ang_r) * sx * scale
        _q(eng, "torus", _trs((hx, ty + 0.36 * scale, hz), (0, rot_y, 0), (1.22 * scale, 1.42 * scale, 0.95 * scale)),
           color=(1.0, 0.86, 0.28, 1.0), spec_str=0.94, emissive=0.26, mat_mode=MaterialMode.METAL)

    # 5 glowing kingdom gems orbiting above the chalice rim
    gem_cols = [
        (1.0, 0.84, 0.24), (0.34, 0.92, 1.0), (0.78, 0.38, 1.0),
        (1.0, 0.34, 0.26), (0.36, 0.98, 0.54),
    ]
    for i, gc in enumerate(gem_cols):
        ang = math.radians(rot_y + i * 72.0)
        gx = x + math.cos(ang) * 0.72 * scale
        gz = z + math.sin(ang) * 0.72 * scale
        gy = ty + 0.98 * scale + math.sin(t * 3.2 + i * 1.2) * 0.06 * scale
        _q(eng, "sphere", _trs((gx, gy, gz), (0, 0, 0), (0.18 * scale, 0.24 * scale, 0.18 * scale)),
           color=(*gc, 1.0), emissive=1.45, cast_shadow=False, mat_mode=MaterialMode.NEON)


def _draw_rank_wheel_assembly_v6(
    eng,
    root_pos: Tuple[float, float, float],
    yaw: float = 20.0,
    scale: float = 1.0,
    wheel_spin: float = 0.0,
    with_pedestal: bool = True,
) -> None:
    """
    Ornate 3D Guild Rank Wheel with metallic gold bezel, 16 brass rim pegs,
    crisp `v6_roulette_wheel` face (`F` centered at top when wheel_spin=0), and crimson pointer flapper.
    """
    rx, ry, rz = root_pos
    base_m = _trs((rx, ry, rz), (0.0, yaw, 0.0))

    if with_pedestal:
        # Stepped dark-slate & gold pedestal
        _q(eng, "box", base_m @ _trs((0, 0.18 * scale, 0), (0, 0, 0), (3.1 * scale, 0.36 * scale, 2.0 * scale)),
           color=(0.92, 0.74, 0.26, 1.0), tex="v6_stud_tile", uv_scale=(2.2, 0.5),
           spec_str=0.80, mat_mode=MaterialMode.METAL)
        _q(eng, "box", base_m @ _trs((0, 1.10 * scale, 0), (0, 0, 0), (2.45 * scale, 1.56 * scale, 1.55 * scale)),
           color=(0.16, 0.19, 0.28, 1.0), spec_str=0.36)
        # Twin angled brass A-frame axle stanchions
        for sx in (-1.05, 1.05):
            _q(eng, "box", base_m @ _trs((sx * scale, 2.85 * scale, -0.26 * scale), (0, 0, -sx * 12.0),
                                         (0.24 * scale, 2.85 * scale, 0.28 * scale)),
               color=(0.94, 0.76, 0.26, 1.0), spec_str=0.86, mat_mode=MaterialMode.METAL)

    wheel_y = (4.45 * scale) if with_pedestal else 0.0
    wheel_m = base_m @ _trs((0.0, wheel_y, 0.0))

    # Thick warm brushed-gold metallic drum backing + outer decorative torus ring
    _q(eng, "cyl", wheel_m @ _trs((0, 0, -0.18 * scale), (90, 0, 0), (4.86 * scale, 0.42 * scale, 4.86 * scale)),
       color=(0.84, 0.64, 0.20, 1.0), spec_str=0.90, spec_pow=60.0, mat_mode=MaterialMode.METAL)
    _q(eng, "torus", wheel_m @ _trs((0, 0, 0.04 * scale), (0, 0, 0), (10.9 * scale, 10.9 * scale, 4.2 * scale)),
       color=(0.88, 0.68, 0.22, 1.0), spec_str=0.94, spec_pow=64.0, mat_mode=MaterialMode.METAL)

    # Crisp 1024x1024 Rank Wheel front face (F wedge centered at 12 o'clock when wheel_spin=0!)
    _q(eng, "quad", wheel_m @ _trs((0, 0, 0.11 * scale), (0, 0, wheel_spin), (4.54 * scale, 4.54 * scale, 1.0)),
       color=(1.0, 1.0, 1.0, 1.0), tex="v6_roulette_wheel", emissive=0.16,
       spec_str=0.28, cast_shadow=False, alpha=True, double_sided=True)

    # 16 physical brass rim pegs rotating with the wheel!
    for k in range(16):
        ang = math.radians(k * 22.5 + wheel_spin)
        px = math.cos(ang) * 2.18 * scale
        py = math.sin(ang) * 2.18 * scale
        _q(eng, "cyl", wheel_m @ _trs((px, py, 0.18 * scale), (90, 0, 0), (0.09 * scale, 0.24 * scale, 0.09 * scale)),
           color=(0.94, 0.76, 0.26, 1.0), spec_str=0.95, spec_pow=64.0, mat_mode=MaterialMode.METAL)

    # Central protruding brass hub cap
    _q(eng, "cyl", wheel_m @ _trs((0, 0, 0.18 * scale), (90, 0, 0), (0.58 * scale, 0.22 * scale, 0.58 * scale)),
       color=(0.90, 0.70, 0.22, 1.0), spec_str=0.94, mat_mode=MaterialMode.METAL)

    # Top mounted brass bracket + crimson metallic pointer dart at 12 o'clock
    tick_wobble = math.sin(math.radians(wheel_spin * 16.0)) * 7.5
    _q(eng, "box", wheel_m @ _trs((0, 2.74 * scale, 0.08 * scale), (0, 0, 0), (0.76 * scale, 0.32 * scale, 0.44 * scale)),
       color=(0.86, 0.66, 0.20, 1.0), spec_str=0.90, mat_mode=MaterialMode.METAL)
    _q(eng, "cone", wheel_m @ _trs((0, 2.40 * scale, 0.24 * scale), (180, 0, tick_wobble), (0.58 * scale, 0.92 * scale, 0.38 * scale)),
       color=(0.94, 0.14, 0.20, 1.0), emissive=0.38, spec_str=0.82, mat_mode=MaterialMode.METAL)


def _draw_octa_crystal(
    eng,
    root_m: np.ndarray,
    scale: float = 1.0,
    color=(0.96, 0.08, 0.14, 1.0),
    emissive: float = 1.25,
) -> None:
    """
    Faceted 180g Crimson Crystal renderer: uses `v6_crimson_crystal` if registered in `eng.meshes`,
    or builds a jewel-cut twin-pyramid octahedral crystal with glowing ruby core fallback!
    """
    if "v6_crimson_crystal" in eng.meshes:
        _q(eng, "v6_crimson_crystal", root_m @ _trs((0, 0, 0), (0, 0, 0), (scale, scale, scale)),
           color=color, emissive=emissive, spec_str=0.98, spec_pow=64.0, mat_mode=MaterialMode.NEON)
    else:
        # Jewel-cut octahedral crystal made of twin opposing faceted cones + inner bright core
        _q(eng, "cone", root_m @ _trs((0, 0.24 * scale, 0), (0, 22, 0), (0.48 * scale, 0.50 * scale, 0.42 * scale)),
           color=color, emissive=emissive, spec_str=0.98, spec_pow=64.0, mat_mode=MaterialMode.NEON)
        _q(eng, "cone", root_m @ _trs((0, -0.24 * scale, 0), (180, 22, 0), (0.48 * scale, 0.50 * scale, 0.42 * scale)),
           color=(color[0] * 0.78, color[1] * 0.62, color[2] * 0.80, color[3]),
           emissive=emissive * 0.85, spec_str=0.98, spec_pow=64.0, mat_mode=MaterialMode.NEON)
        _q(eng, "sphere", root_m @ _trs((0, 0.02 * scale, 0), (0, 0, 0), (0.20 * scale, 0.26 * scale, 0.20 * scale)),
           color=(1.0, 0.48, 0.46, 1.0), emissive=emissive * 1.18, cast_shadow=False, mat_mode=MaterialMode.NEON)


def _draw_gomita_hero(eng, pos: Tuple[float, float, float], scale: float, t: float, jiggle_speed: float = 7.5) -> None:
    """Translucent glossy jewel-emerald 150g Gomita using `v6_gomita_outer`/`v6_gomita_core` or smooth fallback."""
    sq = 1.0 + math.sin(t * jiggle_speed) * 0.065
    sx = scale / math.sqrt(sq)
    sy = scale * sq * 0.88
    sz = scale / math.sqrt(sq)
    has_v6_core = "v6_gomita_core" in eng.meshes
    outer_m = _pick_mesh(eng, "v6_gomita_outer", "sphere")
    core_m = "v6_gomita_core" if has_v6_core else "sphere"

    # Inner glowing emerald-lime crystal star nucleus (1:1 scale for sculpted v6_gomita_core; 0.54x for sphere!)
    c_mult = 1.0 if has_v6_core else 0.54
    _q(eng, core_m, _trs(pos, (0, t * 24.0, 0), (sx * c_mult, sy * c_mult, sz * c_mult)),
       color=(0.48, 1.0, 0.56, 0.96), emissive=1.18, cast_shadow=False, mat_mode=MaterialMode.NEON)
    # Outer glossy subsurface jewel-emerald candy dome (rich saturated green so it never washes out!)
    _q(eng, outer_m, _trs(pos, (0, t * 14.0, 0), (sx, sy, sz)),
       color=(0.10, 0.84, 0.34, 0.78), emissive=0.34, spec_str=0.98, spec_pow=64.0,
       alpha=True, cast_shadow=False, mat_mode=MaterialMode.GLASS_JELLY)


def _draw_cafe_mug_prop(eng, pos: Tuple[float, float, float], yaw: float = 0.0, scale: float = 1.0, col=(0.96, 0.94, 0.90, 1.0)) -> None:
    """Cozy café ceramic mug using `v6_cafe_mug` (+ optional UV-banded texture) or sculpted primitive fallback."""
    m = _trs(pos, (0.0, yaw, 0.0))
    if "v6_cafe_mug" in eng.meshes:
        mug_tex = eng.tex.get("v6_cafe_mug")
        _q(eng, "v6_cafe_mug", m @ _trs((0, 0, 0), (0, 0, 0), (scale, scale, scale)),
           color=(1.0, 1.0, 1.0, 1.0) if mug_tex is not None else col,
           tex=mug_tex, spec_str=0.68, spec_pow=52.0)
    else:
        _q(eng, "cyl", m @ _trs((0, 0.22 * scale, 0), (0, 0, 0), (0.36 * scale, 0.44 * scale, 0.36 * scale)),
           color=col, spec_str=0.65, spec_pow=50.0)
        _q(eng, "cyl", m @ _trs((0, 0.41 * scale, 0), (0, 0, 0), (0.30 * scale, 0.05 * scale, 0.30 * scale)),
           color=(0.24, 0.13, 0.08, 1.0), spec_str=0.80)
        _q(eng, "torus", m @ _trs((0.20 * scale, 0.22 * scale, 0), (0, 0, 0), (0.52 * scale, 0.62 * scale, 0.48 * scale)),
           color=col, spec_str=0.65)


# ===========================================================================
# 3. SET 1: COLISEO CELESTIAL V6 (3-LAYER ROBLOX SHOWCASE — STATIC/DYNAMIC SPLIT)
# ===========================================================================
_COLISEO_PILLAR_ANGLES = [
    (k, -165.0 + k * 30.0)
    for k in range(12)
    if not (40.0 < (-165.0 + k * 30.0) < 140.0)
]


def _build_coliseo_static(eng) -> dict:
    """Emit all time-independent Coliseo Celestial static architecture for one-time GPU VBO batching."""
    # --- LAYER 2: MIDGROUND ARENA PLATFORM (surface y = +0.14) ---
    # Deep sculpted floating island underside cone + stone sub-tier
    _q(eng, "cyl", _trs((0, -1.65, 0), (0, 0, 0), (17.2, 1.40, 17.2)),
       color=(0.74, 0.66, 0.58, 1.0), tex="stone_tile", uv_scale=(4.0, 1.2), spec_str=0.16)
    _q(eng, "cone", _trs((0, -4.60, 0), (180, 0, 0), (15.0, 4.8, 15.0)),
       color=(0.58, 0.50, 0.46, 1.0), tex="stone_tile", uv_scale=(3.5, 2.0), spec_str=0.12)

    # Main beveled marble arena floor (y_top = -0.49 + 0.63 = +0.14 exact!)
    _q(eng, "cyl", _trs((0, -0.49, 0), (0, 0, 0), (19.6, 1.26, 19.6)),
       color=(0.98, 0.94, 0.87, 1.0), tex="v6_marble_v6", uv_scale=(5.0, 5.0),
       spec_str=0.34, spec_pow=44.0)

    # Roblox Stud architectural border collar around outer arena edge (r = 10.2)
    _q(eng, "cyl", _trs((0, -0.10, 0), (0, 0, 0), (20.6, 0.44, 20.6)),
       color=(0.94, 0.76, 0.26, 1.0), tex="v6_stud_tile", uv_scale=(14.0, 0.8),
       spec_str=0.78, spec_pow=54.0, mat_mode=MaterialMode.METAL)

    # Seamless continuous stone-and-stud base curb seated FLUSH into the curved bleacher foot
    seg_curb = 20
    rad_curb = 10.38
    for s in range(seg_curb):
        deg = -180.0 + (s + 0.5) * (360.0 / seg_curb)
        if 42.0 < deg < 138.0:
            continue  # Front +Z camera corridor 100% open & sleek
        ang = math.radians(deg)
        cx, cz = math.cos(ang) * rad_curb, math.sin(ang) * rad_curb
        arc_w = (2.0 * math.pi * rad_curb / seg_curb) * 1.12
        _q(eng, "box", _trs((cx, 0.04, cz), (0, -deg + 90.0, 0), (arc_w, 0.42, 0.92)),
           color=(0.90, 0.83, 0.73, 1.0), tex="v6_stud_tile", uv_scale=(2.4, 0.5), spec_str=0.28)

    # Recessed dark travertine inlay channel + concentric inlaid gold rings + 8 cardinal radial lines
    _q(eng, "cyl", _trs((0, 0.138, 0), (0, 0, 0), (13.6, 0.028, 13.6)),
       color=(0.24, 0.19, 0.16, 1.0), spec_str=0.42, cast_shadow=False)
    for r_tor, em_tor in ((6.62, 0.30), (4.20, 0.22)):
        sc_t = r_tor / 0.22
        _q(eng, "torus", _trs((0, 0.156, 0), (90, 0, 0), (sc_t, sc_t, 2.2)),
           color=(0.90, 0.70, 0.22, 1.0), emissive=em_tor, spec_str=0.92, spec_pow=64.0,
           cast_shadow=False, mat_mode=MaterialMode.METAL)
    for k in range(8):
        ang = k * 45.0
        ra = math.radians(ang)
        _q(eng, "box", _trs((math.cos(ra) * 8.15, 0.148, math.sin(ra) * 8.15), (0, -ang, 0), (3.1, 0.03, 0.22)),
           color=(0.96, 0.78, 0.26, 1.0), spec_str=0.85, cast_shadow=False, mat_mode=MaterialMode.METAL)

    # Segmented 3-tier stone bleachers (matched to `eng.crowd` heights y=1.15 & y=2.50; front +Z 100% OPEN!)
    for tier, rad, y, h in [(0, 11.4, 0.60, 1.20), (1, 13.3, 1.85, 1.40), (2, 15.2, 3.35, 1.80)]:
        seg_n = 20
        for s in range(seg_n):
            deg = -180.0 + (s + 0.5) * (360.0 / seg_n)
            if 42.0 < deg < 138.0:
                continue  # Front camera corridor 100% unobstructed
            ang = math.radians(deg)
            bx, bz = math.cos(ang) * rad, math.sin(ang) * rad
            arc_w = (2.0 * math.pi * rad / seg_n) * 1.09
            _q(eng, "box", _trs((bx, y, bz), (0, -deg + 90.0, 0), (arc_w, h, 2.08)),
               color=(0.90 - tier * 0.05, 0.82 - tier * 0.04, 0.72 - tier * 0.03, 1.0),
               tex="stone_tile", uv_scale=(1.8, 0.8), spec_str=0.18)
            in_r = rad - 0.96
            _q(eng, "box", _trs((math.cos(ang) * in_r, y + h * 0.46, math.sin(ang) * in_r),
                                (0, -deg + 90.0, 0), (arc_w, 0.14, 0.18)),
               color=(0.94, 0.76, 0.28, 1.0), spec_str=0.72, mat_mode=MaterialMode.METAL)

    # Perimeter pillars, static brazier bowls, and static banner hanger bars
    pillar_angles = _COLISEO_PILLAR_ANGLES
    for k, deg in pillar_angles:
        ang = math.radians(deg)
        px, pz = math.cos(ang) * 15.0, math.sin(ang) * 15.0
        _q(eng, "box", _trs((px, 0.55, pz), (0, -deg, 0), (1.68, 1.10, 1.68)),
           color=(0.88, 0.82, 0.74, 1.0), tex="v6_stud_tile", uv_scale=(1.5, 1.0), spec_str=0.26)
        _q(eng, "cyl", _trs((px, 4.90, pz), (0, 0, 0), (1.08, 7.80, 1.08)),
           color=(0.97, 0.92, 0.84, 1.0), tex="v6_marble_v6", uv_scale=(1.0, 3.0), spec_str=0.28)
        _q(eng, "box", _trs((px, 8.98, pz), (0, -deg, 0), (1.66, 0.56, 1.66)),
           color=(0.96, 0.78, 0.26, 1.0), spec_str=0.84, spec_pow=54.0, mat_mode=MaterialMode.METAL)

        if k % 2 == 0:
            _q(eng, "cyl", _trs((px, 9.48, pz), (0, 0, 0), (1.22, 0.38, 1.22)),
               color=(0.24, 0.20, 0.18, 1.0), spec_str=0.78, mat_mode=MaterialMode.METAL)
            _q(eng, "torus", _trs((px, 9.66, pz), (90, 0, 0), (2.72, 2.72, 1.8)),
               color=(0.96, 0.76, 0.24, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
        else:
            in_x, in_z = px * 0.915, pz * 0.915
            rot_y = -deg + 90.0
            _q(eng, "cyl", _trs((in_x, 8.20, in_z), (0, rot_y, 90), (0.14, 1.65, 0.14)),
               color=(0.96, 0.78, 0.26, 1.0), spec_str=0.85, mat_mode=MaterialMode.METAL)

    # Connecting perimeter Roman/Celestial Archways & Upper Aqueduct Entablature
    for i in range(len(pillar_angles)):
        _, d0 = pillar_angles[i]
        _, d1 = pillar_angles[(i + 1) % len(pillar_angles)]
        diff = (d1 - d0) % 360.0
        if diff > 35.0:
            continue
        mid_deg = d0 + diff * 0.5
        a_mid = math.radians(mid_deg)
        rad_a = 15.0
        mx, mz = math.cos(a_mid) * rad_a, math.sin(a_mid) * rad_a
        span_w = 2.0 * rad_a * math.sin(math.radians(diff * 0.5))

        _q(eng, "box", _trs((mx, 9.52, mz), (0, -mid_deg + 90.0, 0), (span_w + 0.8, 0.78, 1.24)),
           color=(0.94, 0.88, 0.78, 1.0), tex="v6_stud_tile", uv_scale=(4.0, 0.6), spec_str=0.28)
        _q(eng, "box", _trs((mx, 10.02, mz), (0, -mid_deg + 90.0, 0), (span_w + 1.0, 0.24, 1.46)),
           color=(0.96, 0.78, 0.26, 1.0), spec_str=0.82, mat_mode=MaterialMode.METAL)

        bay_m = _trs((mx, 0.0, mz), (0, -mid_deg + 90.0, 0))
        arch_rx = span_w * 0.48
        arch_ry = 2.45
        for av in range(9):
            va = math.radians(10.0 + av * 20.0)
            loc_x = math.cos(va) * arch_rx
            loc_y = 6.72 + math.sin(va) * arch_ry
            tang_ang = math.degrees(math.atan2(math.cos(va) * arch_ry, -math.sin(va) * arch_rx))
            is_key = (av == 4)
            v_col = (0.94, 0.76, 0.26, 1.0) if is_key else (0.93, 0.87, 0.77, 1.0)
            v_mode = MaterialMode.METAL if is_key else MaterialMode.SMOOTH_PLASTIC
            _q(eng, "box", bay_m @ _trs((loc_x, loc_y, 0.0), (0, 0, tang_ang),
                                        (1.25 if not is_key else 1.05, 0.64 if not is_key else 0.84, 0.96)),
               color=v_col, tex=None if is_key else "v6_marble_v6", uv_scale=(1.0, 0.5),
               spec_str=0.80 if is_key else 0.26, mat_mode=v_mode)

        if mz < -4.0:
            bay_m = _trs((mx, 10.14, mz), (0, -mid_deg + 90.0, 0))
            for sub_x in (-span_w * 0.30, 0.0, span_w * 0.30):
                _q(eng, "cyl", bay_m @ _trs((sub_x, 1.45, 0.0), (0, 0, 0), (0.48, 2.90, 0.48)),
                   color=(0.95, 0.89, 0.80, 1.0), tex="v6_marble_v6", spec_str=0.24)
            _q(eng, "box", bay_m @ _trs((0.0, 3.05, 0.0), (0, 0, 0), (span_w + 0.6, 0.54, 1.05)),
               color=(0.93, 0.86, 0.76, 1.0), tex="v6_stud_tile", uv_scale=(4.0, 0.5), spec_str=0.26)
            _q(eng, "box", bay_m @ _trs((0.0, 3.42, 0.0), (0, 0, 0), (span_w + 0.8, 0.20, 1.24)),
               color=(0.96, 0.78, 0.28, 1.0), spec_str=0.80, mat_mode=MaterialMode.METAL)

    # --- LAYER 3: RICH BACKGROUND VISTA (DISTANT CELESTIAL SKY CITADELS) ---
    for ix, iy, iz, ih in [(-24.0, 2.5, -34.0, 10.5), (26.0, 3.2, -36.0, 12.0), (-9.0, 4.0, -44.0, 9.0)]:
        _q(eng, "cone", _trs((ix, iy - 2.6, iz), (180, 0, 0), (5.5, 4.8, 5.5)),
           color=(0.74, 0.54, 0.50, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cyl", _trs((ix, iy + ih * 0.45, iz), (0, 0, 0), (1.35, ih, 1.35)),
           color=(0.92, 0.74, 0.60, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cone", _trs((ix, iy + ih + 0.8, iz), (0, 0, 0), (1.8, 2.2, 1.8)),
           color=(1.0, 0.80, 0.42, 1.0), emissive=0.45, unlit=True, cast_shadow=False)

    # --- LAYER 1: FOREGROUND BOKEH FRAMING PEDESTALS & BOWLS ---
    for sx in (-9.8, 9.8):
        _q(eng, "box", _trs((sx, 1.20, 7.6), (0, 0, 0), (1.15, 2.40, 1.15)),
           color=(0.90, 0.84, 0.74, 1.0), tex="v6_marble_v6", spec_str=0.25)
        _q(eng, "cyl", _trs((sx, 2.62, 7.6), (0, 0, 0), (0.95, 0.36, 0.95)),
           color=(0.24, 0.20, 0.18, 1.0), spec_str=0.75, mat_mode=MaterialMode.METAL)

    return {
        "sky_key": "sky_sunset",
        "sun_dir": (0.58, 0.46, 0.66),
        "sun_col": (1.28, 0.94, 0.64),
        "sky_amb": (0.52, 0.39, 0.46),
        "gnd_amb": (0.38, 0.25, 0.21),
        "fog_col": (0.94, 0.58, 0.38),
        "fog_density": 0.012,
        "pt_lights": [
            ((0.0, 4.8, 0.2), (1.0, 0.80, 0.42), 16.0),
            ((-7.6, 6.2, -7.2), (1.0, 0.54, 0.22), 14.5),
            ((7.6, 6.2, -7.2), (1.0, 0.54, 0.22), 14.5),
        ],
    }


def _build_coliseo_dynamic(
    eng,
    t: float,
    draw_crowd_fn=None,
    particles=None,
    emit_flames: bool = True,
) -> None:
    """Emit only time-dependent Coliseo elements (rune disk, fluttering banners, god-rays, flames, crowd)."""
    # Rotating glowing golden solar rune disk
    _q(eng, "disk", _trs((0, 0.156, 0), (0, t * 7.5, 0), (12.8, 1.0, 12.8)),
       color=(1.0, 0.82, 0.30, 0.86), tex="magic", emissive=0.72,
       cast_shadow=False, alpha=True, mat_mode=MaterialMode.NEON)

    # Brazier flame particles & 3-segment fluttering tournament banners
    for k, deg in _COLISEO_PILLAR_ANGLES:
        ang = math.radians(deg)
        px, pz = math.cos(ang) * 15.0, math.sin(ang) * 15.0
        if k % 2 == 0:
            if emit_flames and particles is not None:
                particles.emit_brazier_flame((px, 9.62, pz), t + k * 0.41)
        else:
            b_col = (0.94, 0.24, 0.28, 1.0) if k % 4 == 1 else (0.24, 0.62, 0.90, 1.0)
            in_x, in_z = px * 0.915, pz * 0.915
            rot_y = -deg + 90.0
            for seg in range(3):
                sway = math.sin(t * 3.1 + k * 0.9 - seg * 0.85) * (3.2 + seg * 3.0)
                seg_y = 7.45 - seg * 1.22
                rad_off = math.sin(math.radians(sway)) * 0.18 * (seg + 1)
                bx_s = in_x - math.cos(ang) * rad_off
                bz_s = in_z - math.sin(ang) * rad_off
                _q(eng, "box", _trs((bx_s, seg_y, bz_s), (sway, rot_y, 0.0), (1.32, 1.26, 0.09)),
                   color=b_col, tex="v6_banner_v6", uv_scale=(1.0, 0.36),
                   spec_str=0.14, mat_mode=MaterialMode.FABRIC)

    # Shimmering volumetric golden sunset god-ray planes
    for gx, gy, gz, gw, gh, yaw_g, roll_g, al_g in [
        (-5.8, 6.8, -9.8, 5.4, 13.8, 16.0, -28.0, 0.28),
        (0.4, 7.2, -10.8, 6.2, 14.5, 4.0, -30.0, 0.26),
        (6.4, 6.6, -9.2, 5.2, 13.2, -14.0, -26.0, 0.29),
        (10.0, 6.2, -5.6, 4.6, 12.2, -34.0, -24.0, 0.22),
    ]:
        shimmer = 0.90 + 0.10 * math.sin(t * 1.1 + gx * 0.4)
        _draw_godray_plane(
            eng,
            (gx, gy, gz),
            (0.0, yaw_g, roll_g),
            (gw, gh),
            color=(1.0, 0.84, 0.46, al_g * shimmer),
            emissive=0.52,
        )

    # Foreground bokeh brazier flames
    if emit_flames and particles is not None:
        for sx in (-9.8, 9.8):
            particles.emit_brazier_flame((sx, 2.75, 7.6), t + sx * 0.31)

    # Crowd hook (preserves exact stadium spectator choreography!)
    if draw_crowd_fn is not None:
        draw_crowd_fn(t, hype=1.18)


def build_coliseo_v6(
    eng,
    t: float,
    draw_crowd_fn=None,
    particles=None,
    emit_flames: bool = True,
) -> dict:
    """
    3-Layer Roblox Showcase Coliseo Celestial (GPU-batched static geometry + dynamic props/crowd):
      - Midground: beveled veined-marble arena (top y=0.14), recessed golden solar rune ring,
        Roblox stud border trim, 3-tier segmented bleachers, perimeter aqueduct arches & pillars,
        multi-segment fluttering crimson/azure banners, bronze braziers + GPU fire plumes.
      - Atmospheric depth: diagonal sunset volumetric god-ray planes (`v6_godray`, alpha=True),
        distant floating sunset citadel spires.
      - Foreground bokeh framing: far off-axis marble torch finials at x=±9.8, z=+7.6
        (front +Z camera corridor |x|<8.4, z>4.5 stays 100% unobstructed!).
    """
    _ensure_v6_textures(eng)
    env = _activate_static_set(eng, ("coliseo",), lambda: _build_coliseo_static(eng))
    _build_coliseo_dynamic(eng, t, draw_crowd_fn=draw_crowd_fn, particles=particles, emit_flames=emit_flames)
    return env


# ===========================================================================
# 4. SET 2: SALÓN DE GREMIOS V6 (3-LAYER ROBLOX SHOWCASE — STATIC/DYNAMIC SPLIT)
# ===========================================================================
def _build_guild_hall_static(eng, after_win: bool = False) -> dict:
    """Emit all time-independent Salón de Gremios architecture for one-time GPU VBO batching."""
    # --- FLOOR & ROYAL CARPET AISLE ---
    _q(eng, "box", _trs((0, -0.5, 0), (0, 0, 0), (34.0, 1.0, 32.0)),
       color=(0.99, 0.97, 0.93, 1.0), tex="v6_marble_v6", uv_scale=(7.0, 7.0),
       spec_str=0.38, spec_pow=48.0)
    _q(eng, "box", _trs((0, 0.024, 0.5), (0, 0, 0), (4.6, 0.05, 22.4)),
       color=(0.74, 0.11, 0.17, 1.0), spec_str=0.10, mat_mode=MaterialMode.FABRIC)
    for sx in (-2.44, 2.44):
        _q(eng, "box", _trs((sx, 0.032, 0.5), (0, 0, 0), (0.30, 0.06, 22.4)),
           color=(0.96, 0.78, 0.26, 1.0), tex="v6_stud_tile", uv_scale=(0.5, 18.0),
           spec_str=0.78, spec_pow=52.0, mat_mode=MaterialMode.METAL)

    # --- BACK WALL + SIDE WALLS + GOLD BASEBOARDS & WAINSCOTING ---
    _q(eng, "box", _trs((0, 6.2, -11.4), (0, 0, 0), (30.0, 12.6, 1.0)),
       color=(0.93, 0.89, 0.82, 1.0), tex="v6_marble_v6", uv_scale=(6.0, 2.8), spec_str=0.20)
    _q(eng, "box", _trs((0, 1.15, -10.82), (0, 0, 0), (28.0, 2.30, 0.24)),
       color=(0.34, 0.24, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(7.0, 1.0), spec_str=0.26)
    _q(eng, "box", _trs((0, 0.14, -10.66), (0, 0, 0), (28.0, 0.28, 0.18)),
       color=(0.95, 0.77, 0.26, 1.0), spec_str=0.86, spec_pow=56.0, mat_mode=MaterialMode.METAL)
    _q(eng, "box", _trs((0, 2.34, -10.66), (0, 0, 0), (28.0, 0.20, 0.24)),
       color=(0.96, 0.78, 0.28, 1.0), tex="v6_stud_tile", uv_scale=(20.0, 0.3),
       spec_str=0.84, mat_mode=MaterialMode.METAL)
    _q(eng, "box", _trs((0, 10.65, -10.72), (0, 0, 0), (28.6, 0.56, 0.60)),
       color=(0.95, 0.77, 0.26, 1.0), tex="v6_stud_tile", uv_scale=(18.0, 0.6),
       spec_str=0.80, mat_mode=MaterialMode.METAL)

    for sx in (-13.6, 13.6):
        s_in = 1.0 if sx < 0 else -1.0
        _q(eng, "box", _trs((sx, 6.2, -1.0), (0, 0, 0), (1.0, 12.6, 24.0)),
           color=(0.91, 0.87, 0.80, 1.0), tex="v6_marble_v6", uv_scale=(5.0, 2.6), spec_str=0.18)
        _q(eng, "box", _trs((sx + s_in * 0.58, 1.15, -1.0), (0, 0, 0), (0.24, 2.30, 23.0)),
           color=(0.34, 0.24, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 1.0), spec_str=0.26)
        _q(eng, "box", _trs((sx + s_in * 0.72, 0.14, -1.0), (0, 0, 0), (0.16, 0.28, 23.0)),
           color=(0.95, 0.77, 0.26, 1.0), spec_str=0.86, mat_mode=MaterialMode.METAL)
        _q(eng, "box", _trs((sx + s_in * 0.72, 2.34, -1.0), (0, 0, 0), (0.20, 0.20, 23.0)),
           color=(0.96, 0.78, 0.28, 1.0), spec_str=0.84, mat_mode=MaterialMode.METAL)

        for wz in (-6.2, -0.4):
            w_rot = (0.0, 90.0 if sx < 0 else -90.0, 0.0)
            wx = sx + s_in * 0.62
            _q(eng, "box", _trs((wx, 6.45, wz), w_rot, (3.4, 6.8, 0.18)),
               color=(0.24, 0.20, 0.22, 1.0), spec_str=0.32)
            _q(eng, "quad", _trs((wx + s_in * 0.12, 6.45, wz), w_rot, (3.1, 6.2, 1.0)),
               color=(1.0, 0.98, 0.92, 1.0), tex="v6_stained_glass_v6",
               emissive=0.58, cast_shadow=False, mat_mode=MaterialMode.GLASS_JELLY)

    # --- TALL ARCHED BACK STAINED-GLASS WINDOWS + VOLUMETRIC SUN SHAFTS ---
    for sx in (-8.9, 8.9):
        _q(eng, "box", _trs((sx, 6.35, -10.82), (0, 0, 0), (4.10, 7.60, 0.34)),
           color=(0.86, 0.80, 0.70, 1.0), tex="v6_marble_v6", spec_str=0.26)
        for dx_p in (-1.92, 1.92):
            _q(eng, "box", _trs((sx + dx_p, 6.35, -10.62), (0, 0, 0), (0.28, 7.50, 0.36)),
               color=(0.95, 0.77, 0.28, 1.0), spec_str=0.82, mat_mode=MaterialMode.METAL)
        _q(eng, "quad", _trs((sx, 6.35, -10.60), (0, 0, 0), (3.55, 7.10, 1.0)),
           color=(1.0, 0.98, 0.92, 1.0), tex="v6_stained_glass_v6",
           emissive=0.62, cast_shadow=False, mat_mode=MaterialMode.GLASS_JELLY)
        _q(eng, "box", _trs((sx, 2.58, -10.56), (0, 0, 0), (4.35, 0.24, 0.56)),
           color=(0.95, 0.77, 0.26, 1.0), spec_str=0.82, mat_mode=MaterialMode.METAL)

    for gx, gy, gz, yaw_g, roll_g, al_g in [
        (-7.4, 5.2, -8.2, 18.0, -24.0, 0.22),
        (7.4, 5.2, -8.2, -18.0, 24.0, 0.22),
        (-9.8, 5.0, -4.4, 62.0, -26.0, 0.16),
        (9.8, 5.0, -4.4, -62.0, 26.0, 0.16),
    ]:
        _draw_godray_plane(
            eng,
            (gx, gy, gz),
            (0.0, yaw_g, roll_g),
            (4.2, 10.5),
            color=(1.0, 0.90, 0.62, al_g),
            emissive=0.38,
        )

    # --- SIDE COLONNADE PILLARS, BANNERS & OVERHEAD CHANDELIERS ---
    for sx in (-11.8, 11.8):
        for pz in (-8.2, -3.0, 2.2, 7.2):
            _q(eng, "box", _trs((sx, 0.45, pz), (0, 0, 0), (1.85, 0.90, 1.85)),
               color=(0.92, 0.88, 0.80, 1.0), tex="v6_stud_tile", uv_scale=(1.5, 0.8), spec_str=0.28)
            _q(eng, "cyl", _trs((sx, 5.60, pz), (0, 0, 0), (1.32, 9.60, 1.32)),
               color=(0.97, 0.94, 0.88, 1.0), tex="v6_marble_v6", uv_scale=(1.2, 3.5), spec_str=0.30)
            _q(eng, "box", _trs((sx, 10.55, pz), (0, 0, 0), (1.88, 0.56, 1.88)),
               color=(0.96, 0.78, 0.26, 1.0), spec_str=0.84, mat_mode=MaterialMode.METAL)
            if pz in (-8.2, -3.0, 2.2):
                _q(eng, "box", _trs((sx * 0.89, 7.15, pz), (0, 90 if sx < 0 else -90, 0), (1.32, 3.65, 0.10)),
                   color=(0.94, 0.24, 0.28, 1.0), tex="v6_banner_v6", spec_str=0.14, mat_mode=MaterialMode.FABRIC)

    for bz in (-7.2, -1.8, 3.6):
        _q(eng, "box", _trs((0, 11.1, bz), (0, 0, 0), (26.5, 0.68, 0.72)),
           color=(0.42, 0.30, 0.22, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 0.5), spec_str=0.24)
    for cz in (-5.0, 0.8):
        _q(eng, "cyl", _trs((0, 10.2, cz), (0, 0, 0), (0.14, 1.8, 0.14)),
           color=(0.94, 0.76, 0.26, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
        _q(eng, "torus", _trs((0, 9.35, cz), (90, 0, 0), (11.8, 11.8, 3.2)),
           color=(0.96, 0.78, 0.26, 1.0), spec_str=0.92, mat_mode=MaterialMode.METAL)
        for ci in range(8):
            ang = math.radians(ci * 45.0)
            lx, lz = math.cos(ang) * 2.60, cz + math.sin(ang) * 2.60
            _q(eng, "sphere", _trs((lx, 9.60, lz), (0, 0, 0), (0.28, 0.34, 0.28)),
               color=(1.0, 0.94, 0.74, 1.0), emissive=1.70, cast_shadow=False, mat_mode=MaterialMode.NEON)

    # --- CRISP 3X-SUPERSAMPLED GUILD RANKING BOARD ---
    board_key = "v6_board_after" if after_win else "v6_board_before"
    by_c = 6.92
    _q(eng, "box", _trs((0, by_c, -10.66), (0, 0, 0), (10.72, 6.96, 0.38)),
       color=(0.14, 0.16, 0.22, 1.0), spec_str=0.45)
    for fy in (by_c + 3.38, by_c - 3.38):
        _q(eng, "box", _trs((0, fy, -10.42), (0, 0, 0), (10.88, 0.30, 0.34)),
           color=(0.88, 0.68, 0.22, 1.0), tex="v6_stud_tile", uv_scale=(9.0, 0.4),
           spec_str=0.88, spec_pow=60.0, mat_mode=MaterialMode.METAL)
    for fx in (-5.30, 5.30):
        _q(eng, "box", _trs((fx, by_c, -10.42), (0, 0, 0), (0.30, 6.96, 0.34)),
           color=(0.88, 0.68, 0.22, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
    _q(eng, "quad", _trs((0, by_c, -10.32), (0, 0, 0), (10.0, 6.25, 1.0)),
       color=(1.0, 1.0, 1.0, 1.0), tex=board_key, emissive=0.22,
       spec_str=0.18, cast_shadow=False)
    _q(eng, "cyl", _trs((0, by_c + 3.62, -9.85), (0, 0, 90), (0.16, 4.6, 0.16)),
       color=(0.90, 0.72, 0.24, 1.0), spec_str=0.90, mat_mode=MaterialMode.METAL)
    _q(eng, "box", _trs((0, by_c + 3.52, -9.85), (0, 0, 0), (4.2, 0.08, 0.14)),
       color=(1.0, 0.94, 0.74, 1.0), emissive=1.45, cast_shadow=False, mat_mode=MaterialMode.NEON)

    # --- RED VELVET ROPES ON BRASS STANCHIONS ---
    for sx in (-5.85, 5.85):
        _draw_velvet_stanchion_span(eng, (sx, 0.0, -5.0), (sx, 0.0, -2.2), True, True)
        _draw_velvet_stanchion_span(eng, (sx, 0.0, -2.2), (sx, 0.0, 0.8), False, True)
        _draw_velvet_stanchion_span(eng, (sx, 0.0, 0.8), (sx, 0.0, 3.8), False, True)
    _draw_velvet_stanchion_span(eng, (-6.2, 0.0, 5.4), (-8.6, 0.0, 6.8), True, True)
    _draw_velvet_stanchion_span(eng, (6.2, 0.0, 5.4), (8.6, 0.0, 6.8), True, True)

    if not after_win:
        # Balanced pre-victory ornate marble & brass display plinth awaiting the champion's trophy
        px, pz = 7.7, -5.8
        _q(eng, "box", _trs((px, 0.16, pz), (0, 0, 0), (2.2, 0.32, 2.2)),
           color=(0.88, 0.68, 0.22, 1.0), tex="v6_stud_tile", uv_scale=(2.0, 0.5),
           spec_str=0.80, mat_mode=MaterialMode.METAL)
        _q(eng, "box", _trs((px, 0.94, pz), (0, 0, 0), (1.72, 1.28, 1.72)),
           color=(0.96, 0.93, 0.87, 1.0), tex="v6_marble_v6", spec_str=0.34)
        _q(eng, "box", _trs((px, 1.66, pz), (0, 0, 0), (1.96, 0.18, 1.96)),
           color=(0.88, 0.68, 0.22, 1.0), spec_str=0.86, mat_mode=MaterialMode.METAL)
        _q(eng, "box", _trs((px, 1.80, pz), (0, 0, 0), (1.28, 0.14, 1.28)),
           color=(0.74, 0.10, 0.16, 1.0), spec_str=0.12, mat_mode=MaterialMode.FABRIC)

    return {
        "sky_key": "sky_guild",
        "sun_dir": (0.42, 0.78, 0.46),
        "sun_col": (1.18, 1.08, 0.94),
        "sky_amb": (0.48, 0.50, 0.60),
        "gnd_amb": (0.34, 0.28, 0.24),
        "fog_col": (0.86, 0.86, 0.90),
        "fog_density": 0.008,
        "pt_lights": [
            ((0.0, 7.6, -6.2), (1.0, 0.91, 0.68), 18.0),
            ((6.7, 4.4, -5.0), (1.0, 0.84, 0.36), 13.0),
            ((-7.0, 5.2, -5.0), (0.98, 0.76, 0.52), 13.0),
        ],
    }


def _build_guild_hall_dynamic(eng, t: float, after_win: bool = False) -> None:
    """Emit only animated Salón de Gremios props (spinning Rank Wheel + hovering Trophy)."""
    wheel_spin = 0.0 if after_win else ((t * 42.0) % 360.0)
    _draw_rank_wheel_assembly_v6(eng, (-7.2, 0.0, -6.5), yaw=22.0, scale=0.98, wheel_spin=wheel_spin, with_pedestal=True)
    if after_win:
        _draw_trophy_v6(eng, (7.7, 0.0, -5.8), scale=1.22, t=t)


def build_guild_hall_v6(
    eng,
    t: float,
    after_win: bool = False,
    particles=None,
) -> dict:
    """
    3-Layer Roblox Showcase Salón de Gremios (GPU-batched static geometry + animated wheel/trophy):
      - Marble cathedral floor with royal crimson carpet & gold inlay rails.
      - Rich wainscoting walls, brushed gold baseboards & dado chair-rails, crown stud frieze,
        overhead timber/marble ceiling beams & glowing brass chandeliers.
      - Tall arched luminous stained-glass windows (`v6_stained_glass_v6`) casting warm diagonal
        volumetric sun shafts (`v6_godray`, alpha=True).
      - Red velvet ropes on polished brass stanchions safely outside all character slots.
      - Spinning 3D Rank Wheel with super-crisp `F` wedge (`v6_roulette_wheel`).
      - Gleaming golden Trophy (`after_win=True` placed cleanly at `(7.7, 0.0, -5.8)` with zero clipping).
      - Crisp 3x-supersampled `v6_board_before` / `v6_board_after` at exact 1.60:1 aspect ratio.
    """
    _ensure_v6_textures(eng)
    aw = bool(after_win)
    env = _activate_static_set(eng, ("guild_hall", aw), lambda: _build_guild_hall_static(eng, after_win=aw))
    _build_guild_hall_dynamic(eng, t, after_win=aw)
    return env


# ===========================================================================
# 5. SET 3: CAFETERÍA DEL PUERTO V6 (STATIC/DYNAMIC SPLIT FOR GPU BATCHING)
# ===========================================================================
def _build_harbor_cafe_static(eng) -> dict:
    """Emit all time-independent Cafetería del Puerto architecture for one-time GPU VBO batching."""
    # --- FLOOR & CENTER WOVEN NAUTICAL RUG ---
    _q(eng, "box", _trs((0, -0.5, 0), (0, 0, 0), (28.0, 1.0, 22.0)),
       color=(0.94, 0.80, 0.62, 1.0), tex="v6_wood_planks_v6", uv_scale=(5.5, 5.0),
       spec_str=0.28, spec_pow=36.0)
    _q(eng, "box", _trs((0.0, 0.015, 0.6), (0, 0, 0), (9.6, 0.03, 5.4)),
       color=(0.22, 0.36, 0.48, 1.0), spec_str=0.08, mat_mode=MaterialMode.FABRIC)
    _q(eng, "box", _trs((0.0, 0.018, 0.6), (0, 0, 0), (8.9, 0.03, 4.7)),
       color=(0.86, 0.78, 0.62, 1.0), spec_str=0.08, mat_mode=MaterialMode.FABRIC)

    # --- BACK WALL ARCHITECTURE (z = -7.8): PANORAMIC HARBOR WINDOWS + COUNTER NOOKS ---
    _q(eng, "box", _trs((0, 0.90, -7.8), (0, 0, 0), (26.0, 1.80, 0.72)),
       color=(0.48, 0.32, 0.20, 1.0), tex="v6_wood_planks_v6", uv_scale=(7.0, 1.0), spec_str=0.24)
    _q(eng, "box", _trs((0, 1.86, -7.66), (0, 0, 0), (26.0, 0.18, 0.96)),
       color=(0.62, 0.40, 0.24, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 0.4), spec_str=0.34)
    _q(eng, "box", _trs((0, 7.75, -7.8), (0, 0, 0), (26.0, 2.15, 0.76)),
       color=(0.56, 0.38, 0.24, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 0.8), spec_str=0.22)
    _q(eng, "box", _trs((0, 6.66, -7.68), (0, 0, 0), (26.0, 0.22, 0.92)),
       color=(0.38, 0.24, 0.15, 1.0), spec_str=0.30)

    for sx in (-9.1, 9.1):
        _q(eng, "box", _trs((sx, 4.30, -7.82), (0, 0, 0), (7.4, 4.90, 0.74)),
           color=(0.76, 0.56, 0.42, 1.0), tex="brick", uv_scale=(2.6, 2.0), spec_str=0.14)

    for sx in (-12.6, 12.6):
        s_in = 1.0 if sx < 0 else -1.0
        _q(eng, "box", _trs((sx, 4.4, -0.5), (0, 0, 0), (0.8, 9.2, 18.0)),
           color=(0.74, 0.54, 0.40, 1.0), tex="brick", uv_scale=(5.0, 2.5), spec_str=0.14)
        _q(eng, "box", _trs((sx + s_in * 0.46, 0.95, -0.5), (0, 0, 0), (0.22, 1.90, 17.5)),
           color=(0.46, 0.30, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(5.0, 1.0))

    for mx in (-5.4, -1.8, 1.8, 5.4):
        _q(eng, "box", _trs((mx, 4.26, -7.70), (0, 0, 0), (0.32, 4.78, 0.84)),
           color=(0.38, 0.24, 0.14, 1.0), tex="v6_wood_planks_v6", spec_str=0.28)
    _q(eng, "box", _trs((0.0, 5.48, -7.68), (0, 0, 0), (10.9, 0.18, 0.34)),
       color=(0.42, 0.26, 0.16, 1.0), spec_str=0.28)
    _q(eng, "quad", _trs((0.0, 4.26, -7.78), (0, 0, 0), (10.6, 4.55, 1.0)),
       color=(0.86, 0.96, 1.0, 0.10), spec_str=0.95, spec_pow=64.0,
       cast_shadow=False, alpha=True, mat_mode=MaterialMode.GLASS_JELLY)

    for gx, gy, gz, roll_g in [(-2.6, 3.8, -5.2, -24.0), (1.8, 3.8, -5.0, -24.0)]:
        _draw_godray_plane(eng, (gx, gy, gz), (0.0, 12.0, roll_g), (3.4, 7.8),
                           color=(1.0, 0.92, 0.72, 0.15), emissive=0.30)

    # --- LEFT & RIGHT BACK CAFÉ COUNTERS, MENU BOARDS & PASTRY SHELVES ---
    _q(eng, "box", _trs((8.5, 1.05, -5.6), (0, 0, 0), (5.8, 2.10, 1.75)),
       color=(0.46, 0.30, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(2.5, 1.0), spec_str=0.24)
    _q(eng, "box", _trs((8.5, 2.18, -5.55), (0, 0, 0), (6.0, 0.18, 1.98)),
       color=(0.95, 0.92, 0.86, 1.0), tex="v6_marble_v6", uv_scale=(2.0, 0.8), spec_str=0.45)
    _q(eng, "box", _trs((6.9, 2.78, -5.55), (0, 0, 0), (2.0, 1.02, 1.24)),
       color=(0.84, 0.95, 0.98, 0.28), spec_str=0.92, alpha=True, cast_shadow=False,
       mat_mode=MaterialMode.GLASS_JELLY)
    for pi, (px_o, pc) in enumerate([(-0.56, (0.94, 0.68, 0.30)), (0.0, (0.86, 0.52, 0.26)), (0.56, (0.96, 0.78, 0.38))]):
        _q(eng, "cyl", _trs((6.9 + px_o, 2.34, -5.55), (0, 0, 0), (0.48, 0.08, 0.48)),
           color=(0.96, 0.95, 0.92, 1.0), spec_str=0.50)
        _q(eng, "sphere", _trs((6.9 + px_o, 2.52, -5.55), (0, 0, 0), (0.38, 0.28, 0.36)),
           color=(*pc, 1.0), spec_str=0.28)
    _q(eng, "box", _trs((9.4, 2.86, -5.65), (0, 0, 0), (1.28, 1.18, 0.96)),
       color=(0.88, 0.68, 0.26, 1.0), spec_str=0.88, spec_pow=60.0, mat_mode=MaterialMode.METAL)
    _q(eng, "box", _trs((9.4, 3.06, -5.12), (0, 0, 0), (0.94, 0.34, 0.16)),
       color=(0.22, 0.24, 0.28, 1.0), spec_str=0.65, mat_mode=MaterialMode.METAL)
    _draw_cafe_mug_prop(eng, (9.4, 2.27, -5.18), yaw=20.0, scale=0.72)

    _q(eng, "box", _trs((8.2, 4.78, -7.36), (0, 0, 0), (3.92, 2.54, 0.18)),
       color=(0.38, 0.24, 0.14, 1.0), tex="v6_wood_planks_v6", spec_str=0.26)
    _q(eng, "quad", _trs((8.2, 4.78, -7.24), (0, 0, 0), (3.68, 2.30, 1.0)),
       color=(1.0, 1.0, 1.0, 1.0), tex="v6_cafe_menu", emissive=0.14, cast_shadow=False)

    _q(eng, "box", _trs((-8.6, 1.05, -5.8), (0, 0, 0), (5.6, 2.10, 1.65)),
       color=(0.46, 0.30, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(2.5, 1.0), spec_str=0.24)
    _q(eng, "box", _trs((-8.6, 2.18, -5.75), (0, 0, 0), (5.8, 0.18, 1.88)),
       color=(0.95, 0.92, 0.86, 1.0), tex="v6_marble_v6", uv_scale=(2.0, 0.8), spec_str=0.45)
    for sy in (3.25, 4.35):
        _q(eng, "box", _trs((-7.4, sy, -7.12), (0, 0, 0), (3.4, 0.14, 0.68)),
           color=(0.56, 0.36, 0.20, 1.0), tex="v6_wood_planks_v6", spec_str=0.28)
    for jx, jy, jcol in [
        (-8.4, 3.60, (0.86, 0.34, 0.26)), (-7.7, 3.58, (0.94, 0.78, 0.34)),
        (-6.9, 3.56, (0.28, 0.64, 0.68)), (-8.2, 4.70, (0.92, 0.90, 0.86)),
    ]:
        _q(eng, "cyl", _trs((jx, jy, -7.12), (0, 0, 0), (0.38, 0.54, 0.38)),
           color=(*jcol, 1.0), spec_str=0.58)
        _q(eng, "cyl", _trs((jx, jy + 0.30, -7.12), (0, 0, 0), (0.42, 0.10, 0.42)),
           color=(0.62, 0.42, 0.24, 1.0))
    for plx, ply, plz in [(-6.4, 4.44, -7.10), (-4.7, 1.98, -7.52), (4.7, 1.98, -7.52)]:
        _q(eng, "cyl", _trs((plx, ply + 0.22, plz), (0, 0, 0), (0.42, 0.44, 0.42)),
           color=(0.76, 0.42, 0.26, 1.0), spec_str=0.22)
        for lx_o, ly_o, lz_o, l_sc in [(0, 0.58, 0, 0.56), (-0.18, 0.48, 0.14, 0.38), (0.18, 0.50, -0.10, 0.38)]:
            _q(eng, "sphere", _trs((plx + lx_o, ply + ly_o, plz + lz_o), (0, 0, 0), (l_sc, l_sc * 0.85, l_sc)),
               color=(0.24, 0.62, 0.30, 1.0), spec_str=0.18)
    _q(eng, "box", _trs((-10.4, 4.80, -6.95), (0, 22, 0), (3.44, 2.22, 0.16)),
       color=(0.38, 0.24, 0.14, 1.0), tex="v6_wood_planks_v6", spec_str=0.26)
    _q(eng, "quad", _trs((-10.35, 4.80, -6.83), (0, 22, 0), (3.20, 2.00, 1.0)),
       color=(1.0, 1.0, 1.0, 1.0), tex="v6_cafe_menu", emissive=0.14, cast_shadow=False)

    # --- MIDGROUND CAFÉ BISTRO TABLES ---
    for tx, tz in [(-3.6, -3.5), (3.8, -3.5)]:
        _q(eng, "cyl", _trs((tx, 1.56, tz), (0, 0, 0), (2.55, 0.16, 2.55)),
           color=(0.76, 0.50, 0.28, 1.0), tex="v6_wood_planks_v6", spec_str=0.32)
        _q(eng, "cyl", _trs((tx, 0.78, tz), (0, 0, 0), (0.28, 1.52, 0.28)),
           color=(0.22, 0.24, 0.28, 1.0), spec_str=0.65, mat_mode=MaterialMode.METAL)
        _q(eng, "cyl", _trs((tx, 0.08, tz), (0, 0, 0), (1.15, 0.14, 1.15)),
           color=(0.22, 0.24, 0.28, 1.0), spec_str=0.65, mat_mode=MaterialMode.METAL)
        for sx in (-1.65, 1.65):
            _q(eng, "cyl", _trs((tx + sx, 0.86, tz), (0, 0, 0), (0.86, 0.18, 0.86)),
               color=(0.78, 0.22, 0.24, 1.0), spec_str=0.16, mat_mode=MaterialMode.FABRIC)
            _q(eng, "cyl", _trs((tx + sx, 0.43, tz), (0, 0, 0), (0.18, 0.86, 0.18)),
               color=(0.24, 0.26, 0.30, 1.0), mat_mode=MaterialMode.METAL)

    _q(eng, "cyl", _trs((-3.2, 1.82, -3.5), (0, 0, 0), (0.72, 0.34, 0.72)),
       color=(0.97, 0.96, 0.94, 1.0), spec_str=0.60)
    _q(eng, "cyl", _trs((-3.2, 1.98, -3.5), (0, 0, 0), (0.60, 0.06, 0.60)),
       color=(0.94, 0.34, 0.14, 1.0), emissive=0.22)
    _draw_cafe_mug_prop(eng, (-4.1, 1.64, -3.2), yaw=35.0, scale=0.82)

    _q(eng, "cyl", _trs((3.5, 1.68, -3.4), (0, 0, 0), (0.90, 0.10, 0.90)),
       color=(0.98, 0.96, 0.92, 1.0), spec_str=0.55)
    for ti in range(3):
        _q(eng, "box", _trs((3.30 + ti * 0.20, 1.86, -3.4), (0, 14, 18), (0.15, 0.32, 0.54)),
           color=(0.96, 0.76, 0.28, 1.0))
    _draw_cafe_mug_prop(eng, (4.35, 1.64, -3.7), yaw=-40.0, scale=0.82, col=(0.30, 0.64, 0.72, 1.0))

    # --- OVERHEAD TIMBER CEILING DECK & RAFTERS ---
    _q(eng, "box", _trs((0, 8.15, 0.2), (0, 0, 0), (26.5, 0.36, 17.5)),
       color=(0.44, 0.28, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 4.0), spec_str=0.16)
    for rz in (-5.6, -1.6, 2.4):
        _q(eng, "box", _trs((0, 7.65, rz), (0, 0, 0), (25.5, 0.42, 0.46)),
           color=(0.34, 0.20, 0.12, 1.0), tex="v6_wood_planks_v6", uv_scale=(5.0, 0.4))

    # --- LAYER 3: HARBOR PIER RAILING, SUNLIT OCEAN & DISTANT LIGHTHOUSE ---
    _q(eng, "box", _trs((0, 0.95, -10.0), (0, 0, 0), (34.0, 0.52, 4.2)),
       color=(0.56, 0.40, 0.26, 1.0), tex="v6_wood_planks_v6", uv_scale=(7.0, 1.5), spec_str=0.18)
    _q(eng, "box", _trs((0, 2.74, -11.4), (0, 0, 0), (30.0, 0.18, 0.22)),
       color=(0.54, 0.36, 0.22, 1.0), tex="v6_wood_planks_v6", uv_scale=(8.0, 0.2))
    _q(eng, "box", _trs((0, 2.16, -11.4), (0, 0, 0), (30.0, 0.12, 0.16)),
       color=(0.48, 0.32, 0.20, 1.0), tex="v6_wood_planks_v6", uv_scale=(8.0, 0.2))
    for px in (-9.0, -5.4, -1.8, 1.8, 5.4, 9.0):
        _q(eng, "box", _trs((px, 1.98, -11.4), (0, 0, 0), (0.28, 1.75, 0.28)),
           color=(0.44, 0.28, 0.18, 1.0), tex="v6_wood_planks_v6")
        _q(eng, "box", _trs((px, 2.90, -11.4), (0, 0, 0), (0.34, 0.10, 0.34)),
           color=(0.88, 0.72, 0.30, 1.0), spec_str=0.80, mat_mode=MaterialMode.METAL)

    _q(eng, "box", _trs((0, 0.55, -48.0), (0, 0, 0), (136.0, 0.40, 74.0)),
       color=(0.24, 0.74, 0.94, 1.0), tex="v6_ocean_day", uv_scale=(14.0, 10.0),
       spec_str=0.88, spec_pow=58.0, unlit=True, cast_shadow=False)

    _q(eng, "cone", _trs((20.0, 1.6, -50.0), (0, 0, 0), (18.0, 5.2, 10.0)),
       color=(0.46, 0.64, 0.72, 1.0), unlit=True, cast_shadow=False)
    _q(eng, "cyl", _trs((17.0, 4.8, -48.0), (0, 0, 0), (1.1, 4.2, 1.1)),
       color=(0.96, 0.94, 0.90, 1.0), unlit=True, cast_shadow=False)
    _q(eng, "cone", _trs((17.0, 7.2, -48.0), (0, 0, 0), (1.4, 1.1, 1.4)),
       color=(0.88, 0.28, 0.26, 1.0), unlit=True, cast_shadow=False)

    # --- LAYER 1: OFF-AXIS FOREGROUND BOKEH WOODEN TABLE EDGES ---
    _q(eng, "cyl", _trs((5.0, 1.72, 5.2), (0, 0, 0), (3.10, 0.16, 3.10)),
       color=(0.68, 0.44, 0.24, 1.0), tex="v6_wood_planks_v6", spec_str=0.34)
    _q(eng, "cyl", _trs((5.0, 0.86, 5.2), (0, 0, 0), (0.34, 1.72, 0.34)),
       color=(0.22, 0.24, 0.28, 1.0), mat_mode=MaterialMode.METAL)
    _draw_cafe_mug_prop(eng, (4.15, 1.80, 4.75), yaw=-30.0, scale=0.92, col=(0.96, 0.94, 0.90, 1.0))
    _q(eng, "cyl", _trs((4.65, 1.84, 5.55), (0, 0, 0), (0.92, 0.09, 0.92)),
       color=(0.98, 0.96, 0.92, 1.0), spec_str=0.55)
    _q(eng, "sphere", _trs((4.65, 1.98, 5.55), (0, 0, 0), (0.46, 0.32, 0.44)),
       color=(0.94, 0.68, 0.30, 1.0), spec_str=0.26)
    _q(eng, "cyl", _trs((3.82, 2.02, 5.38), (0, 0, 0), (0.30, 0.44, 0.30)),
       color=(1.0, 0.86, 0.48, 0.82), emissive=1.55, alpha=True, cast_shadow=False,
       mat_mode=MaterialMode.NEON)

    _q(eng, "cyl", _trs((-5.4, 1.72, 5.2), (0, 0, 0), (3.00, 0.16, 3.00)),
       color=(0.68, 0.44, 0.24, 1.0), tex="v6_wood_planks_v6", spec_str=0.34)
    _q(eng, "cyl", _trs((-5.4, 0.86, 5.2), (0, 0, 0), (0.34, 1.72, 0.34)),
       color=(0.22, 0.24, 0.28, 1.0), mat_mode=MaterialMode.METAL)
    _draw_cafe_mug_prop(eng, (-4.45, 1.80, 4.90), yaw=28.0, scale=0.92, col=(0.86, 0.30, 0.26, 1.0))
    _q(eng, "cyl", _trs((-4.95, 1.84, 5.55), (0, 0, 0), (0.86, 0.09, 0.86)),
       color=(0.98, 0.96, 0.92, 1.0), spec_str=0.55)

    return {
        "sky_key": "sky_harbor",
        "sun_dir": (0.48, 0.68, 0.54),
        "sun_col": (1.22, 1.10, 0.90),
        "sky_amb": (0.50, 0.56, 0.64),
        "gnd_amb": (0.40, 0.32, 0.24),
        "fog_col": (0.84, 0.92, 0.96),
        "fog_density": 0.007,
        "pt_lights": [
            ((0.0, 5.4, -1.6), (1.0, 0.86, 0.56), 14.5),
            ((-5.4, 5.4, -3.6), (1.0, 0.82, 0.52), 12.5),
            ((5.4, 5.4, -3.6), (1.0, 0.82, 0.52), 12.5),
        ],
    }


def _build_harbor_cafe_dynamic(eng, t: float) -> None:
    """Emit only animated Cafetería del Puerto elements (swaying Edison lamps, wave glints, bobbing sailboats)."""
    pendants = [
        (-5.8, 5.90, -4.4),
        (-2.2, 5.75, -3.2),
        (1.6, 5.75, -3.2),
        (5.4, 5.90, -4.2),
        (0.0, 6.25, -0.6),
    ]
    for lx, ly, lz in pendants:
        sway = math.sin(t * 1.4 + lx * 0.7) * 1.6
        _q(eng, "cyl", _trs((lx, ly + 1.05, lz), (0, 0, sway), (0.045, 1.85, 0.045)),
           color=(0.14, 0.14, 0.16, 1.0), mat_mode=MaterialMode.METAL)
        _q(eng, "cone", _trs((lx, ly + 0.18, lz), (0, 0, sway), (0.94, 0.48, 0.94)),
           color=(0.86, 0.66, 0.24, 1.0), spec_str=0.88, spec_pow=58.0, mat_mode=MaterialMode.METAL)
        _q(eng, "sphere", _trs((lx, ly - 0.14, lz), (0, 0, 0), (0.34, 0.44, 0.34)),
           color=(1.0, 0.88, 0.56, 1.0), emissive=1.85, cast_shadow=False, mat_mode=MaterialMode.NEON)

    for wi in range(10):
        wz = -15.0 - wi * 4.2
        wx = math.sin(t * 0.9 + wi * 1.3) * 1.4 + (wi % 3 - 1) * 3.8
        wl = 4.2 + (wi % 4) * 1.8
        pulse = 0.72 + 0.28 * math.sin(t * 2.6 + wi * 1.7)
        _q(eng, "box", _trs((wx, 0.80, wz), (0, 0, 0), (wl, 0.05, 0.38)),
           color=(0.94, 0.98, 1.0, 0.62 * pulse), emissive=0.55, unlit=True,
           cast_shadow=False, alpha=True)

    boats = [
        (-4.2, -21.0, 1.05, (0.98, 0.40, 0.34), 14.0, 0.0),
        (3.4, -29.5, 0.85, (0.98, 0.96, 0.90), -18.0, 1.8),
        (-1.0, -40.0, 0.68, (0.96, 0.74, 0.28), 8.0, 3.4),
    ]
    for bx, bz, bsc, sail_col, byaw, bph in boats:
        bob = math.sin(t * 1.7 + bph) * 0.14 * bsc
        rock = math.sin(t * 1.7 + bph) * 3.2
        drift = math.sin(t * 0.20 + bph) * 1.1
        bm = _trs((bx + drift, 1.05 + bob, bz), (0.0, byaw, rock))
        _q(eng, "box", bm @ _trs((0, 0, 0), (0, 0, 0), (3.8 * bsc, 0.75 * bsc, 1.45 * bsc)),
           color=(0.97, 0.96, 0.93, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "box", bm @ _trs((0, -0.26 * bsc, 0), (0, 0, 0), (3.4 * bsc, 0.26 * bsc, 1.48 * bsc)),
           color=(0.18, 0.36, 0.56, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cyl", bm @ _trs((0, 2.2 * bsc, 0), (0, 0, 0), (0.12 * bsc, 4.2 * bsc, 0.12 * bsc)),
           color=(0.46, 0.30, 0.18, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cone", bm @ _trs((-0.35 * bsc, 2.35 * bsc, 0), (0, 0, 6), (2.2 * bsc, 3.6 * bsc, 0.20 * bsc)),
           color=(*sail_col, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cone", bm @ _trs((0.95 * bsc, 1.85 * bsc, 0), (0, 0, -14), (1.3 * bsc, 2.5 * bsc, 0.16 * bsc)),
           color=(0.98, 0.97, 0.94, 1.0), unlit=True, cast_shadow=False)


def build_harbor_cafe_v6(
    eng,
    t: float,
    particles=None,
) -> dict:
    """
    3-Layer Roblox Showcase Cafetería del Puerto (GPU-batched static geometry + dynamic lamps/boats/waves).
    """
    _ensure_v6_textures(eng)
    env = _activate_static_set(eng, ("harbor_cafe",), lambda: _build_harbor_cafe_static(eng))
    _build_harbor_cafe_dynamic(eng, t)
    return env


# ===========================================================================
# 6. DEDICATED MACRO INSERT STAGES (5 HERO CLOSE-UPS AROUND ORIGIN (0, 2.0, 0))
# ===========================================================================
def _draw_macro_r6_arm(
    eng,
    cloth_key: str,
    pos: Tuple[float, float, float],
    rot: Tuple[float, float, float],
    scale: Tuple[float, float, float],
    mat_mode: MaterialMode,
    fallback_col: Tuple[float, float, float, float],
) -> None:
    """
    Draw an authentic smooth-filleted `r6_limb` textured with `eng.cloth[cloth_key]`
    (compatible with V7 UV-clean skin end-caps!). Local -Y is the hand/palm end, +Y is shoulder.
    """
    cloth_dict = getattr(eng, "cloth", None)
    tex = cloth_dict.get(cloth_key) if isinstance(cloth_dict, dict) else None
    mesh_name = _pick_mesh(eng, "r6_limb", "box")
    if mesh_name == "r6_limb":
        m = _trs(pos, rot, scale)
        _q(
            eng,
            "r6_limb",
            m,
            color=(1.0, 1.0, 1.0, 1.0) if tex is not None else fallback_col,
            tex=tex,
            spec_str=0.86 if mat_mode == MaterialMode.METAL else 0.24,
            spec_pow=58.0 if mat_mode == MaterialMode.METAL else 34.0,
            mat_mode=mat_mode,
        )
    else:
        m = _trs(pos, rot, (scale[0] * 0.96, scale[1] * 1.98, scale[2] * 0.96))
        _q(
            eng,
            "box",
            m,
            color=(1.0, 1.0, 1.0, 1.0) if tex is not None else fallback_col,
            tex=tex,
            spec_str=0.86 if mat_mode == MaterialMode.METAL else 0.24,
            mat_mode=mat_mode,
        )


_MACRO_COLISEO_PILLARS = [(-6.9, -8.8, 16.0), (-2.3, -9.8, 5.0), (2.3, -9.8, -5.0), (6.9, -8.8, -16.0)]


def _draw_macro_coliseo_backdrop_static(eng, dark_mood: bool = False) -> None:
    """Static architectural backdrop for Coliseo macro insert shots (cacheable in GPU VBOs)."""
    mul = 0.56 if dark_mood else 0.96
    m_col = (0.95 * mul, 0.89 * mul, 0.80 * mul, 1.0)
    s_col = (0.86 * mul, 0.78 * mul, 0.68 * mul, 1.0)
    g_col = (0.92 * mul, 0.72 * mul, 0.24 * mul, 1.0)

    _q(eng, "box", _trs((0.0, -0.45, -10.8), (0, 0, 0), (26.0, 2.4, 2.2)),
       color=s_col, tex="stone_tile", uv_scale=(7.0, 1.0), spec_str=0.16)
    _q(eng, "box", _trs((0.0, 0.78, -9.8), (0, 0, 0), (26.0, 0.22, 0.36)),
       color=g_col, spec_str=0.72, mat_mode=MaterialMode.METAL)

    p_coords = _MACRO_COLISEO_PILLARS
    for idx, (px, pz, pyaw) in enumerate(p_coords):
        _q(eng, "box", _trs((px, 0.80, pz), (0, pyaw, 0), (1.42, 0.85, 1.42)),
           color=s_col, tex="v6_stud_tile", uv_scale=(1.4, 0.8), spec_str=0.22)
        _q(eng, "cyl", _trs((px, 3.85, pz), (0, 0, 0), (0.98, 5.80, 0.98)),
           color=m_col, tex="v6_marble_v6", uv_scale=(1.0, 2.6), spec_str=0.24)
        _q(eng, "box", _trs((px, 6.90, pz), (0, pyaw, 0), (1.48, 0.48, 1.48)),
           color=g_col, spec_str=0.82, mat_mode=MaterialMode.METAL)
        _q(eng, "cyl", _trs((px, 6.25, pz + 0.62), (0, pyaw, 90), (0.12, 1.38, 0.12)),
           color=g_col, spec_str=0.84, mat_mode=MaterialMode.METAL)

    for i in range(len(p_coords) - 1):
        x0, z0, _ = p_coords[i]
        x1, z1, _ = p_coords[i + 1]
        mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        span_w = math.hypot(x1 - x0, z1 - z0)
        bay_yaw = -math.degrees(math.atan2(z1 - z0, x1 - x0))
        bay_m = _trs((mx, 0.0, mz), (0.0, bay_yaw, 0.0))

        _q(eng, "box", bay_m @ _trs((0.0, 7.36, 0.0), (0, 0, 0), (span_w + 0.6, 0.68, 1.05)),
           color=m_col, tex="v6_stud_tile", uv_scale=(3.2, 0.5), spec_str=0.24)
        _q(eng, "box", bay_m @ _trs((0.0, 7.80, 0.0), (0, 0, 0), (span_w + 0.8, 0.22, 1.24)),
           color=g_col, spec_str=0.80, mat_mode=MaterialMode.METAL)

        arch_rx = span_w * 0.48
        arch_ry = 1.92
        for av in range(9):
            va = math.radians(10.0 + av * 20.0)
            lx = math.cos(va) * arch_rx
            ly = 5.10 + math.sin(va) * arch_ry
            tang = math.degrees(math.atan2(math.cos(va) * arch_ry, -math.sin(va) * arch_rx))
            is_key = (av == 4)
            _q(eng, "box", bay_m @ _trs((lx, ly, 0.0), (0, 0, tang),
                                        (1.02 if not is_key else 0.86, 0.54 if not is_key else 0.70, 0.82)),
               color=g_col if is_key else m_col, tex=None if is_key else "v6_marble_v6",
               spec_str=0.80 if is_key else 0.22,
               mat_mode=MaterialMode.METAL if is_key else MaterialMode.SMOOTH_PLASTIC)

        for sx_a in (-span_w * 0.28, 0.0, span_w * 0.28):
            _q(eng, "cyl", bay_m @ _trs((sx_a, 8.95, 0.0), (0, 0, 0), (0.38, 2.1, 0.38)),
               color=m_col, tex="v6_marble_v6", spec_str=0.20)

    _draw_godray_plane(
        eng,
        (-2.2, 4.0, -6.6),
        (0.0, 12.0, -26.0),
        (4.2, 9.8),
        color=(1.0, 0.76, 0.38, 0.20 if dark_mood else 0.24),
        emissive=0.45,
    )
    _draw_godray_plane(
        eng,
        (2.8, 4.2, -6.8),
        (0.0, -14.0, -28.0),
        (4.4, 10.2),
        color=(1.0, 0.74, 0.34, 0.22 if dark_mood else 0.26),
        emissive=0.48,
    )


def _draw_macro_coliseo_backdrop_dynamic(eng, t: float, dark_mood: bool = False) -> None:
    """Only the 4 swaying cloth banners of the macro Coliseo backdrop."""
    mul = 0.56 if dark_mood else 0.96
    for idx, (px, pz, pyaw) in enumerate(_MACRO_COLISEO_PILLARS):
        b_col = (0.90 * mul, 0.20 * mul, 0.24 * mul, 1.0) if idx % 2 == 0 else (0.20 * mul, 0.56 * mul, 0.86 * mul, 1.0)
        sway = math.sin(t * 2.8 + idx * 1.1) * 4.0
        _q(eng, "box", _trs((px, 4.75, pz + 0.62), (sway, pyaw, 0.0), (1.14, 2.95, 0.08)),
           color=b_col, tex="v6_banner_v6", spec_str=0.14, mat_mode=MaterialMode.FABRIC)


def _draw_macro_coliseo_backdrop(eng, t: float, dark_mood: bool = False) -> None:
    """Combined static + dynamic macro Coliseo backdrop helper."""
    _draw_macro_coliseo_backdrop_static(eng, dark_mood=dark_mood)
    _draw_macro_coliseo_backdrop_dynamic(eng, t, dark_mood=dark_mood)


def _build_macro_insert_static(eng, kind: str) -> dict:
    """Emit all time-independent static geometry for a dedicated Macro Insert stage."""
    if kind == "insert_gomita_palm":
        _draw_macro_r6_arm(
            eng,
            "kiro_arm",
            pos=(-0.74, 1.12, 0.02),
            rot=(6.0, 12.0, 102.0),
            scale=(0.76, 1.00, 0.76),
            mat_mode=MaterialMode.FABRIC,
            fallback_col=(0.13, 0.14, 0.19, 1.0),
        )
        _draw_macro_coliseo_backdrop_static(eng, dark_mood=False)
        return {
            "sky_key": "sky_sunset",
            "sun_dir": (0.62, 0.52, 0.58),
            "sun_col": (1.22, 0.90, 0.62),
            "sky_amb": (0.48, 0.36, 0.42),
            "gnd_amb": (0.32, 0.22, 0.18),
            "fog_col": (0.94, 0.58, 0.38),
            "fog_density": 0.014,
            "pt_lights": [
                ((0.02, 2.22, 0.72), (0.24, 0.94, 0.46), 6.2),
                ((-1.8, 3.2, 1.4), (1.0, 0.84, 0.52), 10.0),
                ((2.2, 2.8, -1.8), (1.0, 0.62, 0.28), 11.0),
            ],
        }

    if kind == "insert_rank_wheel":
        _q(eng, "box", _trs((0.0, 2.8, -8.2), (0, 0, 0), (20.0, 11.5, 0.8)),
           color=(0.91, 0.87, 0.80, 1.0), tex="v6_marble_v6", uv_scale=(4.5, 2.5), spec_str=0.20)
        _q(eng, "box", _trs((0.0, 0.4, -7.7), (0, 0, 0), (20.0, 2.2, 0.24)),
           color=(0.34, 0.24, 0.18, 1.0), tex="v6_wood_planks_v6", uv_scale=(6.0, 1.0), spec_str=0.24)
        _q(eng, "box", _trs((0.0, 1.54, -7.56), (0, 0, 0), (20.0, 0.18, 0.24)),
           color=(0.94, 0.76, 0.26, 1.0), spec_str=0.84, mat_mode=MaterialMode.METAL)
        for wx in (-4.4, 4.4):
            _q(eng, "box", _trs((wx, 4.2, -7.64), (0, 0, 0), (3.20, 6.10, 0.24)),
               color=(0.86, 0.78, 0.66, 1.0), tex="v6_marble_v6", spec_str=0.24)
            _q(eng, "quad", _trs((wx, 4.2, -7.46), (0, 0, 0), (2.80, 5.60, 1.0)),
               color=(1.0, 0.98, 0.92, 1.0), tex="v6_stained_glass_v6",
               emissive=0.60, cast_shadow=False, mat_mode=MaterialMode.GLASS_JELLY)
        for cx in (-7.2, 7.2):
            _q(eng, "cyl", _trs((cx, 3.6, -6.8), (0, 0, 0), (1.15, 8.6, 1.15)),
               color=(0.96, 0.92, 0.86, 1.0), tex="v6_marble_v6", spec_str=0.26)
            _q(eng, "box", _trs((cx * 0.86, 4.6, -6.2), (0, 20 if cx < 0 else -20, 0), (1.15, 3.2, 0.08)),
               color=(0.92, 0.22, 0.26, 1.0), tex="v6_banner_v6", spec_str=0.14, mat_mode=MaterialMode.FABRIC)
        _draw_godray_plane(eng, (-2.6, 2.8, -5.0), (0, 14, -22), (3.8, 8.8),
                           color=(1.0, 0.90, 0.60, 0.22), emissive=0.38)
        _draw_godray_plane(eng, (2.6, 2.8, -5.0), (0, -14, 22), (3.8, 8.8),
                           color=(1.0, 0.90, 0.60, 0.20), emissive=0.38)
        return {
            "sky_key": "sky_guild",
            "sun_dir": (0.38, 0.78, 0.50),
            "sun_col": (1.12, 1.02, 0.88),
            "sky_amb": (0.44, 0.46, 0.56),
            "gnd_amb": (0.28, 0.24, 0.20),
            "fog_col": (0.86, 0.86, 0.92),
            "fog_density": 0.012,
            "pt_lights": [
                ((0.0, 3.25, 1.25), (1.0, 0.90, 0.68), 8.5),
                ((0.0, 2.65, 0.65), (1.0, 0.30, 0.32), 5.0),
                ((-2.4, 2.2, -1.6), (1.0, 0.82, 0.44), 10.0),
            ],
        }

    if kind == "insert_gomita_table":
        _q(eng, "box", _trs((0.0, 1.46, -0.25), (0, 0, 0), (7.6, 0.24, 4.4)),
           color=(0.76, 0.50, 0.28, 1.0), tex="v6_wood_planks_v6", uv_scale=(2.6, 1.6),
           spec_str=0.36, spec_pow=40.0)
        for bz in (-2.46, 1.96):
            _q(eng, "box", _trs((0.0, 1.50, bz), (0, 0, 0), (7.72, 0.16, 0.08)),
               color=(0.84, 0.66, 0.22, 1.0), spec_str=0.84, mat_mode=MaterialMode.METAL)
        for bx in (-3.82, 3.82):
            _q(eng, "box", _trs((bx, 1.50, -0.25), (0, 0, 0), (0.08, 0.16, 4.50)),
               color=(0.84, 0.66, 0.22, 1.0), spec_str=0.84, mat_mode=MaterialMode.METAL)
        _q(eng, "cyl", _trs((0.0, 1.63, 0.0), (0, 0, 0), (1.28, 0.09, 1.28)),
           color=(0.98, 0.97, 0.95, 1.0), spec_str=0.68, spec_pow=52.0)
        _q(eng, "torus", _trs((0.0, 1.66, 0.0), (90, 0, 0), (2.75, 2.75, 0.85)),
           color=(0.86, 0.70, 0.28, 1.0), spec_str=0.78, mat_mode=MaterialMode.METAL)

        _draw_cafe_mug_prop(eng, (-1.42, 1.59, -0.52), yaw=32.0, scale=1.12, col=(0.96, 0.94, 0.90, 1.0))
        rule_m = _pick_mesh(eng, "v6_rulebook", "box")
        if rule_m == "v6_rulebook":
            rb_tex = eng.tex.get("v6_rulebook")
            _q(eng, rule_m, _trs((1.48, 1.67, -0.56), (0, -24, 0), (1.05, 1.05, 1.05)),
               color=(1.0, 1.0, 1.0, 1.0) if rb_tex is not None else (0.22, 0.32, 0.54, 1.0),
               tex=rb_tex, spec_str=0.30, mat_mode=MaterialMode.FABRIC)
        else:
            _q(eng, "box", _trs((1.48, 1.68, -0.56), (0, -24, 0), (0.96, 0.17, 1.22)),
               color=(0.22, 0.32, 0.52, 1.0), spec_str=0.26)
            _q(eng, "box", _trs((1.48, 1.78, -0.56), (0, -24, 0), (0.78, 0.03, 0.94)),
               color=(0.88, 0.70, 0.24, 1.0), spec_str=0.82, mat_mode=MaterialMode.METAL)

        _q(eng, "box", _trs((0.0, 0.70, -6.2), (0, 0, 0), (18.0, 1.60, 0.55)),
           color=(0.48, 0.32, 0.20, 1.0), tex="v6_wood_planks_v6", uv_scale=(5.0, 0.8))
        _q(eng, "box", _trs((0.0, 1.54, -6.1), (0, 0, 0), (18.0, 0.16, 0.72)),
           color=(0.62, 0.40, 0.24, 1.0), tex="v6_wood_planks_v6")
        _q(eng, "box", _trs((0.0, 5.25, -6.2), (0, 0, 0), (18.0, 1.40, 0.60)),
           color=(0.54, 0.36, 0.22, 1.0), tex="v6_wood_planks_v6", uv_scale=(5.0, 0.6))
        for mx in (-3.6, 0.0, 3.6):
            _q(eng, "box", _trs((mx, 3.35, -6.15), (0, 0, 0), (0.34, 3.8, 0.44)),
               color=(0.38, 0.24, 0.14, 1.0), tex="v6_wood_planks_v6")
        for lx in (-2.0, 2.0):
            _q(eng, "cyl", _trs((lx, 4.70, -5.2), (0, 0, 0), (0.04, 1.4, 0.04)),
               color=(0.14, 0.14, 0.16, 1.0), mat_mode=MaterialMode.METAL)
            _q(eng, "cone", _trs((lx, 4.02, -5.2), (0, 0, 0), (0.82, 0.40, 0.82)),
               color=(0.86, 0.66, 0.24, 1.0), spec_str=0.88, mat_mode=MaterialMode.METAL)
            _q(eng, "sphere", _trs((lx, 3.78, -5.2), (0, 0, 0), (0.24, 0.30, 0.24)),
               color=(1.0, 0.88, 0.56, 1.0), emissive=1.60, cast_shadow=False, mat_mode=MaterialMode.NEON)

        _q(eng, "box", _trs((0.0, 2.15, -8.8), (0, 0, 0), (22.0, 0.16, 0.20)),
           color=(0.52, 0.34, 0.20, 1.0), tex="v6_wood_planks_v6")
        for px_r in (-5.4, -1.8, 1.8, 5.4):
            _q(eng, "box", _trs((px_r, 1.50, -8.8), (0, 0, 0), (0.24, 1.45, 0.24)),
               color=(0.44, 0.28, 0.18, 1.0), tex="v6_wood_planks_v6")
        _q(eng, "box", _trs((0.0, 0.55, -34.0), (0, 0, 0), (96.0, 0.40, 52.0)),
           color=(0.24, 0.74, 0.94, 1.0), tex="v6_ocean_day", uv_scale=(10.0, 8.0),
           unlit=True, cast_shadow=False)

        return {
            "sky_key": "sky_harbor",
            "sun_dir": (0.50, 0.68, 0.54),
            "sun_col": (1.18, 1.04, 0.86),
            "sky_amb": (0.46, 0.52, 0.60),
            "gnd_amb": (0.36, 0.28, 0.20),
            "fog_col": (0.84, 0.92, 0.96),
            "fog_density": 0.008,
            "pt_lights": [
                ((0.0, 2.25, 0.72), (0.24, 0.94, 0.46), 6.2),
                ((-2.0, 3.4, 1.2), (1.0, 0.86, 0.58), 10.0),
                ((2.2, 3.2, -1.8), (1.0, 0.82, 0.48), 10.0),
            ],
        }

    if kind == "insert_crimson_crystal":
        _draw_macro_coliseo_backdrop_static(eng, dark_mood=True)
        return {
            "sky_key": "sky_sunset",
            "sun_dir": (0.64, 0.48, 0.60),
            "sun_col": (1.16, 0.84, 0.54),
            "sky_amb": (0.30, 0.22, 0.28),
            "gnd_amb": (0.20, 0.14, 0.12),
            "fog_col": (0.54, 0.28, 0.24),
            "fog_density": 0.018,
            "pt_lights": [
                ((0.0, 2.02, 1.05), (1.0, 0.14, 0.18), 6.2),
                ((1.8, 3.2, 1.4), (1.0, 0.78, 0.36), 9.5),
                ((-2.2, 2.4, -1.5), (1.0, 0.44, 0.20), 10.5),
            ],
        }

    # Default / "insert_swap_hands": static arms + hilt guard + Coliseo dark backdrop
    _draw_macro_r6_arm(
        eng,
        "kiro_arm",
        pos=(-1.64, 1.12, 0.02),
        rot=(6.0, 12.0, 102.0),
        scale=(0.72, 0.98, 0.72),
        mat_mode=MaterialMode.FABRIC,
        fallback_col=(0.13, 0.14, 0.19, 1.0),
    )
    _draw_macro_r6_arm(
        eng,
        "dante_arm",
        pos=(1.76, 1.12, -0.24),
        rot=(4.0, -10.0, -104.0),
        scale=(0.74, 0.98, 0.74),
        mat_mode=MaterialMode.METAL,
        fallback_col=(0.86, 0.66, 0.18, 1.0),
    )
    hilt_m = _trs((0.96, 1.98, 0.16), (4.0, 14.0, -16.0))
    if "v6_solar_guard" in eng.meshes:
        s_h = 1.32
        g_tex = eng.tex.get("v6_solar_guard")
        _q(eng, "v6_solar_guard", hilt_m @ _trs((0, -0.50 * s_h, 0), (0, 0, 0), (s_h, s_h, s_h)),
           color=(1.0, 1.0, 1.0, 1.0) if g_tex is not None else (0.86, 0.66, 0.18, 1.0),
           tex=g_tex, spec_str=0.94, spec_pow=62.0, mat_mode=MaterialMode.METAL)
    else:
        _q(eng, "cyl", hilt_m @ _trs((0, -0.36, 0), (0, 0, 0), (0.22, 0.80, 0.22)),
           color=(0.20, 0.12, 0.09, 1.0), mat_mode=MaterialMode.FABRIC)
        _q(eng, "box", hilt_m @ _trs((0, 0.06, 0), (0, 0, 0), (1.16, 0.24, 0.28)),
           color=(0.88, 0.68, 0.20, 1.0), spec_str=0.92, mat_mode=MaterialMode.METAL)
    _draw_macro_coliseo_backdrop_static(eng, dark_mood=True)

    return {
        "sky_key": "sky_sunset",
        "sun_dir": (0.45, 0.55, 0.70),
        "sun_col": (1.08, 0.90, 0.74),
        "sky_amb": (0.28, 0.34, 0.46),
        "gnd_amb": (0.18, 0.20, 0.26),
        "fog_col": (0.24, 0.24, 0.36),
        "fog_density": 0.018,
        "pt_lights": [
            ((0.0, 2.18, 1.15), (0.30, 0.90, 1.0), 6.5),
            ((-1.15, 2.25, 0.85), (1.0, 0.18, 0.22), 5.2),
            ((1.15, 2.25, 0.85), (0.20, 0.92, 0.42), 4.6),
        ],
    }


def _build_macro_insert_dynamic(eng, kind: str, t: float, particles=None) -> None:
    """Emit only animated hero props, particles & swaying banners for a Macro Insert stage."""
    if kind == "insert_gomita_palm":
        bob = math.sin(t * 4.2) * 0.028
        g_pos = (0.02, 2.02 + bob, 0.02)
        _draw_gomita_hero(eng, g_pos, scale=0.72, t=t, jiggle_speed=7.2)
        if particles is not None and hasattr(particles, "emit_gomita_glint"):
            particles.emit_gomita_glint(g_pos, t)
        _draw_macro_coliseo_backdrop_dynamic(eng, t, dark_mood=False)
        return

    if kind == "insert_rank_wheel":
        tremor = math.sin(t * 16.0) * math.exp(-((t % 2.8) * 3.4)) * 6.5
        _draw_rank_wheel_assembly_v6(
            eng,
            (0.0, 1.48, -0.16),
            yaw=-5.0,
            scale=0.66,
            wheel_spin=tremor,
            with_pedestal=False,
        )
        return

    if kind == "insert_gomita_table":
        _draw_gomita_hero(eng, (0.0, 1.98, 0.0), scale=0.78, t=t, jiggle_speed=8.6)
        if particles is not None and hasattr(particles, "emit_gomita_glint"):
            particles.emit_gomita_glint((0.0, 2.02, 0.0), t)
        bob_b = math.sin(t * 1.7) * 0.12
        rock_b = math.sin(t * 1.7) * 3.0
        bm = _trs((-1.9 + math.sin(t * 0.2) * 0.8, 1.05 + bob_b, -18.5), (0.0, 16.0, rock_b))
        _q(eng, "box", bm @ _trs((0, 0, 0), (0, 0, 0), (3.4, 0.68, 1.3)),
           color=(0.97, 0.96, 0.93, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cyl", bm @ _trs((0, 1.95, 0), (0, 0, 0), (0.11, 3.8, 0.11)),
           color=(0.46, 0.30, 0.18, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cone", bm @ _trs((-0.30, 2.10, 0), (0, 0, 6), (2.0, 3.2, 0.18)),
           color=(0.98, 0.38, 0.32, 1.0), unlit=True, cast_shadow=False)
        _q(eng, "cone", bm @ _trs((0.85, 1.68, 0), (0, 0, -14), (1.2, 2.2, 0.14)),
           color=(0.98, 0.97, 0.94, 1.0), unlit=True, cast_shadow=False)
        return

    if kind == "insert_crimson_crystal":
        tilt_pulse = math.sin(t * 2.2) * 1.6
        sword_m = _trs((0.0, 2.00, 0.0), (4.0 + tilt_pulse * 0.35, -14.0, 30.0 + tilt_pulse))
        pulse = 0.78 + math.sin(t * 5.8) * 0.14

        if "v6_solar_guard" in eng.meshes:
            s_sw = 2.05
            guard_m = sword_m @ _trs((0.0, -0.50 * s_sw, 0.0))
            g_tex = eng.tex.get("v6_solar_guard")
            _q(eng, "v6_solar_guard", guard_m @ _trs((0, 0, 0), (0, 0, 0), (s_sw, s_sw, s_sw)),
               color=(1.0, 1.0, 1.0, 1.0) if g_tex is not None else (0.86, 0.64, 0.18, 1.0),
               tex=g_tex, spec_str=0.96, spec_pow=64.0, emissive=0.12,
               mat_mode=MaterialMode.METAL)
            if "v6_solar_blade" in eng.meshes:
                _q(eng, "v6_solar_blade", guard_m @ _trs((0, 0.76 * s_sw, 0), (0, 0, 0), (s_sw, s_sw, s_sw)),
                   color=(0.98, 0.78, 0.24, 1.0), emissive=0.52, spec_str=0.98, spec_pow=64.0,
                   mat_mode=MaterialMode.METAL)
            else:
                _q(eng, "blade", guard_m @ _trs((0, 0.70 * s_sw, 0), (0, 0, 0), (0.94, 4.60, 0.32)),
                   color=(0.98, 0.78, 0.24, 1.0), emissive=0.52, spec_str=0.98, spec_pow=64.0,
                   mat_mode=MaterialMode.METAL)
            _draw_octa_crystal(eng, sword_m, scale=s_sw * 1.06, color=(0.88, 0.03, 0.08, 1.0), emissive=pulse)
        else:
            _q(eng, "cyl", sword_m @ _trs((0, -0.82, 0), (0, 0, 0), (0.34, 1.48, 0.34)),
               color=(0.18, 0.10, 0.08, 1.0), spec_str=0.28, mat_mode=MaterialMode.FABRIC)
            for ri in range(5):
                ry = -0.34 - ri * 0.24
                _q(eng, "torus", sword_m @ _trs((0, ry, 0), (90, 0, 0), (0.86, 0.86, 0.95)),
                   color=(0.82, 0.60, 0.16, 1.0), spec_str=0.90, mat_mode=MaterialMode.METAL)
            _q(eng, "sphere", sword_m @ _trs((0, -1.62, 0), (0, 0, 0), (0.48, 0.50, 0.48)),
               color=(0.86, 0.64, 0.18, 1.0), spec_str=0.96, spec_pow=64.0, emissive=0.12,
               mat_mode=MaterialMode.METAL)
            _q(eng, "box", sword_m @ _trs((0, 0.0, 0), (0, 0, 0), (1.12, 0.66, 0.42)),
               color=(0.84, 0.62, 0.16, 1.0), spec_str=0.96, spec_pow=64.0, emissive=0.10,
               mat_mode=MaterialMode.METAL)
            for sx in (-1.0, 1.0):
                _q(eng, "box", sword_m @ _trs((sx * 0.88, 0.06, 0), (0, 0, sx * 14.0), (1.02, 0.32, 0.32)),
                   color=(0.88, 0.66, 0.18, 1.0), spec_str=0.95, spec_pow=64.0, emissive=0.12,
                   mat_mode=MaterialMode.METAL)
                _q(eng, "cone", sword_m @ _trs((sx * 1.44, 0.20, 0), (0, 0, -sx * 76.0), (0.32, 0.52, 0.28)),
                   color=(0.92, 0.70, 0.22, 1.0), spec_str=0.96, emissive=0.16, mat_mode=MaterialMode.METAL)
                _q(eng, "box", sword_m @ _trs((sx * 0.72, -0.18, 0.02), (0, 0, sx * 18.0), (0.66, 0.13, 0.22)),
                   color=(0.74, 0.52, 0.14, 1.0), spec_str=0.92, mat_mode=MaterialMode.METAL)
            _q(eng, "blade", sword_m @ _trs((0, 0.30, 0), (0, 0, 0), (0.94, 4.60, 0.32)),
               color=(0.96, 0.74, 0.20, 1.0), emissive=0.48, spec_str=0.98, spec_pow=64.0,
               mat_mode=MaterialMode.METAL)
            _q(eng, "box", sword_m @ _trs((0, 1.38, 0), (0, 0, 0), (0.18, 2.20, 0.22)),
               color=(1.0, 0.90, 0.52, 1.0), emissive=1.05, cast_shadow=False,
               mat_mode=MaterialMode.NEON)
            gem_m = sword_m @ _trs((0.0, 0.02, 0.22))
            _q(eng, "torus", gem_m @ _trs((0, 0, -0.05), (0, 0, 0), (1.36, 1.66, 1.05)),
               color=(0.76, 0.54, 0.14, 1.0), spec_str=0.98, spec_pow=64.0, mat_mode=MaterialMode.METAL)
            for px_c, py_c in ((-0.21, 0.23), (0.21, 0.23), (-0.21, -0.23), (0.21, -0.23)):
                _q(eng, "sphere", gem_m @ _trs((px_c, py_c, 0.06), (0, 0, 0), (0.10, 0.10, 0.14)),
                   color=(0.92, 0.72, 0.22, 1.0), spec_str=0.96, mat_mode=MaterialMode.METAL)
            _draw_octa_crystal(eng, gem_m, scale=0.88, color=(0.88, 0.03, 0.08, 1.0), emissive=pulse)

        if particles is not None and hasattr(particles, "emit_solar_embers"):
            particles.emit_solar_embers((0.0, 1.2, -0.8), t, count=26, radius=1.8, height=2.6, intensity=0.82)
        _draw_macro_coliseo_backdrop_dynamic(eng, t, dark_mood=True)
        return

    # Default / "insert_swap_hands"
    left_gem_pos = (-0.98, 2.08, 0.06)
    _draw_octa_crystal(
        eng,
        _trs(left_gem_pos, (8.0, t * 42.0, -14.0)),
        scale=0.72 if "v6_crimson_crystal" not in eng.meshes else 1.52,
        color=(0.90, 0.04, 0.10, 1.0),
        emissive=0.88,
    )
    right_gomita_pos = (0.96, 2.04, 0.20) if "v6_solar_guard" in eng.meshes else (0.92, 2.24, 0.20)
    _draw_gomita_hero(eng, right_gomita_pos, scale=0.62, t=t, jiggle_speed=14.0)

    if particles is not None and hasattr(particles, "emit_swap_lightning"):
        particles.emit_swap_lightning(left_gem_pos, right_gomita_pos, (t % 0.65) + 0.04, t, (0.0, 2.16, 4.18))
    else:
        for bi in range(6):
            u0 = bi / 6.0
            u1 = (bi + 1) / 6.0
            x0 = left_gem_pos[0] + u0 * (right_gomita_pos[0] - left_gem_pos[0])
            x1 = left_gem_pos[0] + u1 * (right_gomita_pos[0] - left_gem_pos[0])
            y0 = 2.06 + math.sin(t * 28.0 + bi * 2.1) * 0.10 * math.sin(u0 * math.pi)
            y1 = 2.06 + math.sin(t * 28.0 + (bi + 1) * 2.1) * 0.10 * math.sin(u1 * math.pi)
            xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            ang_z = math.degrees(math.atan2(y1 - y0, x1 - x0))
            ln = math.hypot(x1 - x0, y1 - y0)
            _q(eng, "box", _trs((xm, ym, 0.12), (0, 0, ang_z), (ln * 1.06, 0.028, 0.028)),
               color=(0.62, 0.96, 1.0, 0.90), emissive=1.85, alpha=True, cast_shadow=False,
               mat_mode=MaterialMode.NEON)

    _draw_macro_coliseo_backdrop_dynamic(eng, t, dark_mood=True)


def build_macro_insert_stage_v6(
    eng,
    kind: str,
    t: float,
    particles=None,
) -> dict:
    """
    Dedicated cinematic Macro Insert showcase stages centered cleanly around `(0.0, 2.0, 0.0)`
    (GPU-batched static backdrop/props + dynamic hero animations & particles).
    Supports all 5 V6/V7 insert kinds:
      - "insert_gomita_palm"
      - "insert_rank_wheel"
      - "insert_gomita_table"
      - "insert_crimson_crystal"
      - "insert_swap_hands"
    """
    _ensure_v6_textures(eng)
    norm_kind = kind if kind in (
        "insert_gomita_palm",
        "insert_rank_wheel",
        "insert_gomita_table",
        "insert_crimson_crystal",
    ) else "insert_swap_hands"
    env = _activate_static_set(eng, ("macro", norm_kind), lambda: _build_macro_insert_static(eng, norm_kind))
    _build_macro_insert_dynamic(eng, norm_kind, t, particles=particles)
    return env
