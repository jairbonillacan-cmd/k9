"""
Authentic Tactile Roblox Game UI Generator (V8) for demo_1min_v2.

Renders genuine Roblox StarterGui / CoreGui / Backpack Hotbar / ProximityPrompt /
PvP Arena Topbar / Admin Patch Modal widgets at 4x supersampling (LANCZOS downsampled
to exact 1:1 1080p logical 4px-aligned RGBA pixel dimensions — ZERO stretching!).

Visual craft:
  - Authentic Roblox dark slate surfaces (#232527, #191B1D, #16181B), UICorner radii,
    crisp UIStroke borders, solid 3D bottom bevel lips, and subtle inner top bevel sheens.
  - Heavy geometric Windows fonts (seguibl.ttf, segoeuib.ttf, bahnschrift.ttf) with
    dynamic textbbox padding so text NEVER clips or overflows.
  - 100% custom 4x vector icons (ZERO emojis, ZERO corporate em-dashes, ZERO font tofu).

Exports:
  1. make_roblox_patch_nerf_modal(progress: float = 1.0)
  2. make_roblox_hotbar_inspect(kind: str)
  3. make_roblox_pvp_topbar(team_a, rank_a, team_b, rank_b, timer_str, urgent=False)
  4. make_roblox_zone_banner(place: str, subtitle: str)
  5. make_roblox_proximity_prompt(shot_kind: str, callout_text: str)
  6. make_roblox_subscribe_button(label: str = "SUSCRÍBETE")
  7. export_roblox_ui_qa_sheet(out_path: str)
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

__all__ = [
    "make_roblox_patch_nerf_modal",
    "make_roblox_hotbar_inspect",
    "make_roblox_pvp_topbar",
    "make_roblox_zone_banner",
    "make_roblox_proximity_prompt",
    "make_roblox_subscribe_button",
    "export_roblox_ui_qa_sheet",
]

# ===========================================================================
# 0. SUPERSAMPLING, FONTS & ROBLOX DESIGN TOKENS
# ===========================================================================
S = 4  # 4x supersampling -> LANCZOS downsample for razor-sharp 1:1 edges & icons

FONT_DIR = r"C:\Windows\Fonts"
FONT_BLACK = os.path.join(FONT_DIR, "seguibl.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "segoeuib.ttf")
FONT_GEO = os.path.join(FONT_DIR, "bahnschrift.ttf")
FONT_FALLBACK = os.path.join(FONT_DIR, "arialbd.ttf")

# CoreGui / StarterGui Slate Palette
ROBLOX_PANEL = (35, 37, 39, 240)       # #232527 @ 94%
ROBLOX_PANEL_92 = (35, 37, 39, 235)    # #232527 @ 92%
ROBLOX_DARK = (25, 27, 29, 235)        # #191B1D @ 92%
ROBLOX_DARK_SOLID = (25, 27, 29, 248)  # #191B1D @ 97%
ROBLOX_SLOT = (22, 24, 27, 252)        # #16181B inset slot
ROBLOX_LIP_DARK = (17, 18, 20, 250)    # #111214 3D bottom lip
ROBLOX_LIP_DEEP = (13, 14, 16, 252)    # #0D0E10 deeper lip
ROBLOX_STROKE = (57, 59, 61, 255)      # #393B3D UIStroke
ROBLOX_STROKE_LT = (74, 78, 84, 255)   # #4A4E54 lighter UIStroke

# Game Accent Palette (tactile, vivid, playable Roblox hues)
ROBLOX_BLUE = (0, 162, 255, 255)       # #00A2FF equipped / cyan accent
ROBLOX_CYAN = (0, 184, 245, 255)       # #00B8F5 swap / electric cyan
ROBLOX_CYAN_LIP = (0, 108, 158, 255)   # #006C9E
ROBLOX_CYAN_SHN = (118, 228, 255, 220)

ROBLOX_GREEN = (0, 176, 111, 255)      # #00B06F iconic Roblox action green
ROBLOX_GREEN_LIP = (0, 122, 77, 255)   # #007A4D
ROBLOX_GREEN_SHN = (46, 204, 113, 240) # #2ECC71

ROBLOX_RED = (230, 57, 70, 255)        # #E63946 Roblox crimson header / nerf
ROBLOX_RED_BRIGHT = (255, 71, 87, 255) # #FF4757 UIStroke / urgent
ROBLOX_RED_URGENT = (255, 59, 59, 255) # #FF3B3B urgent timer stroke
ROBLOX_RED_LIP = (154, 27, 38, 255)    # #9A1B26
ROBLOX_RED_SHN = (255, 128, 138, 220)

ROBLOX_GOLD = (255, 184, 0, 255)       # #FFB800 S-rank / Coliseo gold
ROBLOX_GOLD_LIP = (184, 118, 0, 255)   # #B87600
ROBLOX_GOLD_SHN = (255, 228, 112, 235)

ROBLOX_TEAL = (0, 168, 150, 255)       # #00A896 Cafetería safe zone teal
ROBLOX_TEAL_LIP = (0, 112, 100, 255)
ROBLOX_TEAL_SHN = (94, 232, 214, 225)

WHITE = (255, 255, 255, 255)
OFF_WHITE = (244, 246, 250, 255)
INK_DARK = (20, 22, 26, 255)
SHADOW_TXT = (8, 10, 14, 215)

_FONT_CACHE: Dict[Tuple[str, int, Optional[str]], ImageFont.FreeTypeFont] = {}
_MEASURE_DRAW = ImageDraw.Draw(Image.new("RGBA", (32, 32), (0, 0, 0, 0)))


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _round4(v: float) -> int:
    return max(4, int(math.ceil(v / 4.0) * 4))


def _font(path: str, logical_px: float, variation: Optional[str] = None) -> ImageFont.FreeTypeFont:
    px = max(8, int(round(logical_px * S)))
    key = (path, px, variation)
    f = _FONT_CACHE.get(key)
    if f is not None:
        return f
    chosen = path if os.path.exists(path) else (FONT_FALLBACK if os.path.exists(FONT_FALLBACK) else "")
    if chosen:
        f = ImageFont.truetype(chosen, px)
        if variation:
            try:
                f.set_variation_by_name(variation)
            except Exception:
                pass
    else:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _measure(text: str, font: ImageFont.FreeTypeFont) -> Tuple[float, float, float, float]:
    """Return logical (width, height, left_bearing, top_bearing) via textbbox."""
    l, t, r, b = _MEASURE_DRAW.textbbox((0, 0), text, font=font)
    return (r - l) / S, (b - t) / S, l / S, t / S


def _ref_vcenter(font: ImageFont.FreeTypeFont, ref: str = "H0") -> float:
    """Logical vertical midpoint of a reference glyph pair for consistent baseline alignment."""
    _, _, _, t = _measure(ref, font)
    l, t0, r, b0 = _MEASURE_DRAW.textbbox((0, 0), ref, font=font)
    return (t0 + b0) / (2.0 * S)


def _draw_text(
    im: Image.Image,
    x: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
    *,
    align: str = "left",
    shadow: Optional[Tuple[int, int, int, int]] = SHADOW_TXT,
    shadow_dy: float = 1.5,
    shadow_dx: float = 0.0,
    ref_baseline: Optional[str] = "H0",
) -> None:
    """
    Alpha-composited crisp text renderer centered vertically on `cy` (logical px).
    Uses exact ink bounds so text NEVER clips or drifts vertically inside pills/buttons.
    """
    l, t, r, b = _MEASURE_DRAW.textbbox((0, 0), text, font=font)
    w_s = r - l
    if ref_baseline is not None:
        _, rt, _, rb = _MEASURE_DRAW.textbbox((0, 0), ref_baseline, font=font)
        v_mid_s = 0.5 * (rt + rb)
    else:
        v_mid_s = 0.5 * (t + b)

    if align == "center":
        tx = x * S - l - 0.5 * w_s
    elif align == "right":
        tx = x * S - l - w_s
    else:
        tx = x * S - l
    ty = cy * S - v_mid_s

    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow is not None:
        d.text((tx + shadow_dx * S, ty + shadow_dy * S), text, font=font, fill=shadow)
    d.text((tx, ty), text, font=font, fill=fill)
    im.alpha_composite(layer)


def _finish(im: Image.Image, tot_w: int, tot_h: int) -> Tuple[np.ndarray, int, int]:
    """LANCZOS-downsample from 4x supersampled canvas to exact 1:1 logical (tot_w, tot_h)."""
    small = im.resize((tot_w, tot_h), Image.Resampling.LANCZOS)
    return np.array(small, dtype=np.uint8), tot_w, tot_h


# ===========================================================================
# 1. TACTILE ROBLOX SURFACE & BEVEL PRIMITIVES (4x ALPHA-COMPOSITED)
# ===========================================================================
def _rr(x0: float, y0: float, x1: float, y1: float) -> Tuple[int, int, int, int]:
    return (int(round(x0 * S)), int(round(y0 * S)), int(round(x1 * S)), int(round(y1 * S)))


def _add_drop_shadow(
    im: Image.Image,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    *,
    dy: float = 5.0,
    blur: float = 8.0,
    color: Tuple[int, int, int, int] = (0, 0, 0, 128),
) -> None:
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle(_rr(x0, y0 + dy, x1, y1 + dy), radius=int(round(radius * S)), fill=color)
    sh = sh.filter(ImageFilter.GaussianBlur(radius=blur * S))
    im.alpha_composite(sh)


def _add_top_sheen_clipped(
    im: Image.Image,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    sheen_color: Tuple[int, int, int, int],
    *,
    band_h: float = 2.2,
    inset: float = 1.5,
) -> None:
    """Render a crisp inner top bevel highlight strictly clipped inside the rounded face."""
    mask = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle(
        _rr(x0 + inset, y0 + inset, x1 - inset, y1 - inset),
        radius=max(1, int(round((radius - inset) * S))),
        fill=255,
    )
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    sd.rectangle(_rr(x0, y0 + inset, x1, y0 + inset + band_h), fill=sheen_color)
    clipped = Image.new("RGBA", im.size, (0, 0, 0, 0))
    clipped.paste(sheen, (0, 0), mask)
    im.alpha_composite(clipped)


def _draw_bevel_box(
    im: Image.Image,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    radius: float = 10.0,
    fill: Tuple[int, int, int, int] = ROBLOX_PANEL,
    lip_color: Optional[Tuple[int, int, int, int]] = ROBLOX_LIP_DARK,
    lip_h: float = 4.0,
    stroke_color: Optional[Tuple[int, int, int, int]] = ROBLOX_STROKE,
    stroke_w: float = 2.5,
    sheen_color: Optional[Tuple[int, int, int, int]] = (255, 255, 255, 34),
    sheen_h: float = 2.0,
    shadow: bool = True,
    shadow_blur: float = 8.0,
    shadow_alpha: int = 128,
    shadow_color: Optional[Tuple[int, int, int, int]] = None,
) -> None:
    """
    Draw an authentic chunky Roblox UI Frame / Button / Pill with:
      - Soft ambient drop shadow
      - Solid 3D extruded bottom bevel lip
      - Main rounded surface
      - Clipped inner top bevel sheen
      - Crisp UIStroke outline
    """
    if shadow:
        sc = shadow_color if shadow_color is not None else (0, 0, 0, shadow_alpha)
        _add_drop_shadow(im, x0, y0, x1, y1 + lip_h, radius, dy=3.5, blur=shadow_blur, color=sc)

    if lip_color is not None and lip_h > 0.0:
        lip_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lip_layer)
        ld.rounded_rectangle(
            _rr(x0, y0 + lip_h, x1, y1 + lip_h),
            radius=int(round(radius * S)),
            fill=lip_color,
        )
        im.alpha_composite(lip_layer)

    face_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(face_layer)
    fd.rounded_rectangle(_rr(x0, y0, x1, y1), radius=int(round(radius * S)), fill=fill)
    im.alpha_composite(face_layer)

    if sheen_color is not None and sheen_h > 0.0:
        inset = max(1.0, stroke_w * 0.65) if (stroke_color is not None and stroke_w > 0) else 0.8
        _add_top_sheen_clipped(im, x0, y0, x1, y1, radius, sheen_color, band_h=sheen_h, inset=inset)

    if stroke_color is not None and stroke_w > 0.0:
        st_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(st_layer)
        sd.rounded_rectangle(
            _rr(x0, y0, x1, y1),
            radius=int(round(radius * S)),
            outline=stroke_color,
            width=max(2, int(round(stroke_w * S))),
        )
        im.alpha_composite(st_layer)


# ===========================================================================
# 2. CUSTOM 4x VECTOR ICONS (ZERO EMOJIS, ZERO FONT TOFU!)
# ===========================================================================
def _pt(cx: float, cy: float, dx: float, dy: float) -> Tuple[float, float]:
    return ((cx + dx) * S, (cy + dy) * S)


def _icon_admin_wrench(im: Image.Image, cx: float, cy: float, size: float = 17.0) -> None:
    """Crisp white Roblox Admin Wrench vector icon (chunky angled spanner)."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 18.0
    ang = math.radians(-42.0)
    ca, sa = math.cos(ang), math.sin(ang)

    def rot(px: float, py: float, ox: float = 0.0, oy: float = 0.0) -> Tuple[float, float]:
        rx = px * ca - py * sa
        ry = px * sa + py * ca
        return ((cx + rx * u + ox) * S, (cy + ry * u + oy) * S)

    # Subtle dark crimson shadow then crisp pure white body
    for ox, oy, col in ((0.0, 1.2, (112, 16, 26, 210)), (0.0, 0.0, WHITE)):
        # Handle shaft (chunky rounded bar)
        shaft = [rot(-8.2, -2.0, ox, oy), rot(2.2, -2.0, ox, oy), rot(2.2, 2.0, ox, oy), rot(-8.2, 2.0, ox, oy)]
        d.polygon(shaft, fill=col)
        # Pommel cap at left end
        px0, py0 = rot(-8.0, 0.0, ox, oy)
        pr = 2.4 * u * S
        d.ellipse((px0 - pr, py0 - pr, px0 + pr, py0 + pr), fill=col)
        # Open wrench C-jaw head (polygon with crisp hex notch)
        jaw = [
            rot(1.0, -2.2, ox, oy),
            rot(3.5, -5.2, ox, oy),
            rot(8.5, -4.6, ox, oy),
            rot(8.5, -2.1, ox, oy),
            rot(4.8, -2.1, ox, oy),
            rot(4.0, 0.0, ox, oy),
            rot(4.8, 2.1, ox, oy),
            rot(8.5, 2.1, ox, oy),
            rot(8.5, 4.6, ox, oy),
            rot(3.5, 5.2, ox, oy),
            rot(1.0, 2.2, ox, oy),
        ]
        d.polygon(jaw, fill=col)
    # Tiny dark bolt dot in handle pommel
    hx, hy = rot(-7.6, 0.0)
    hr = 0.9 * u * S
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=ROBLOX_RED)
    im.alpha_composite(layer)


def _icon_close_x(im: Image.Image, cx: float, cy: float, r: float = 4.6, width: float = 2.4) -> None:
    """Crisp vector X for classic Roblox tactile close square."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    w = max(2, int(round(width * S)))
    for dy, col in ((1.0, (96, 12, 20, 210)), (0.0, WHITE)):
        d.line([_pt(cx, cy + dy, -r, -r), _pt(cx, cy + dy, r, r)], fill=col, width=w)
        d.line([_pt(cx, cy + dy, r, -r), _pt(cx, cy + dy, -r, r)], fill=col, width=w)
        # Rounded endcaps
        cr = width * 0.48 * S
        for sx in (-r, r):
            for sy in (-r, r):
                px, py = _pt(cx, cy + dy, sx, sy)
                d.ellipse((px - cr, py - cr, px + cr, py + cr), fill=col)
    im.alpha_composite(layer)


def _icon_triangle_right(
    im: Image.Image,
    cx: float,
    cy: float,
    size: float = 10.0,
    fill: Tuple[int, int, int, int] = (255, 210, 72, 255),
) -> None:
    """Crisp right-pointing vector play/transition triangle."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hw = size * 0.45
    hh = size * 0.56
    sh = [_pt(cx, cy + 1.4, -hw, -hh), _pt(cx, cy + 1.4, hw + 1.0, 0.0), _pt(cx, cy + 1.4, -hw, hh)]
    d.polygon(sh, fill=(0, 0, 0, 175))
    tri = [_pt(cx, cy, -hw, -hh), _pt(cx, cy, hw + 1.0, 0.0), _pt(cx, cy, -hw, hh)]
    d.polygon(tri, fill=fill)
    im.alpha_composite(layer)


def _icon_double_swap_inline(
    im: Image.Image,
    cx: float,
    cy: float,
    w: float = 18.0,
    h: float = 13.0,
    fill: Tuple[int, int, int, int] = WHITE,
    shadow: Tuple[int, int, int, int] = (0, 72, 112, 215),
) -> None:
    """Crisp custom inline ⇄ opposing arrows (ZERO Unicode font tofu!)."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hw = w * 0.5
    ay = h * 0.27
    th = 1.35
    head_w = 4.6
    head_h = 3.5

    for dy, col in ((1.3, shadow), (0.0, fill)):
        # Upper arrow pointing RIGHT (→)
        yt = cy - ay + dy
        top_poly = [
            _pt(cx, yt, -hw, -th),
            _pt(cx, yt, hw - head_w, -th),
            _pt(cx, yt, hw - head_w, -head_h),
            _pt(cx, yt, hw, 0.0),
            _pt(cx, yt, hw - head_w, head_h),
            _pt(cx, yt, hw - head_w, th),
            _pt(cx, yt, -hw, th),
        ]
        d.polygon(top_poly, fill=col)

        # Lower arrow pointing LEFT (←)
        yb = cy + ay + dy
        bot_poly = [
            _pt(cx, yb, hw, -th),
            _pt(cx, yb, -hw + head_w, -th),
            _pt(cx, yb, -hw + head_w, -head_h),
            _pt(cx, yb, -hw, 0.0),
            _pt(cx, yb, -hw + head_w, head_h),
            _pt(cx, yb, -hw + head_w, th),
            _pt(cx, yb, hw, th),
        ]
        d.polygon(bot_poly, fill=col)
    im.alpha_composite(layer)


def _icon_swap_ability(
    im: Image.Image,
    cx: float,
    cy: float,
    size: float = 40.0,
    *,
    gold_lower: bool = True,
    with_spark: bool = True,
) -> None:
    """
    Rich custom shaded 2D Roblox game icon for 'Intercambio de Bolsillo':
    chunky dual opposing swap lightning arrows (cyan top, gold/cyan bottom) + center spark.
    """
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 40.0

    def p(dx: float, dy: float) -> Tuple[float, float]:
        return ((cx + dx * u) * S, (cy + dy * u) * S)

    # Subtle ambient cyan glow behind icon
    if with_spark:
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gr = 16.5 * u * S
        gd.ellipse((cx * S - gr, cy * S - gr, cx * S + gr, cy * S + gr), fill=(0, 178, 255, 48))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=4.5 * u * S)))

    # Top chunky right-sweeping arrow (vivid cyan with dark outline & bright specular edge)
    top_arrow = [
        p(-15.5, -2.5),
        p(-11.0, -10.5),
        p(4.0, -10.5),
        p(4.0, -15.5),
        p(16.0, -6.5),
        p(4.0, 2.2),
        p(4.0, -3.2),
        p(-7.2, -3.2),
        p(-10.0, 0.8),
    ]
    top_hi = [
        p(-10.2, -9.2),
        p(5.2, -9.2),
        p(5.2, -13.0),
        p(13.2, -6.8),
        p(5.2, -7.2),
        p(-9.5, -7.2),
    ]

    # Bottom chunky left-sweeping arrow (bright gold or cool cyan)
    bot_arrow = [
        p(15.5, 2.5),
        p(11.0, 10.5),
        p(-4.0, 10.5),
        p(-4.0, 15.5),
        p(-16.0, 6.5),
        p(-4.0, -2.2),
        p(-4.0, 3.2),
        p(7.2, 3.2),
        p(10.0, -0.8),
    ]
    bot_hi = [
        p(9.8, 5.2),
        p(-5.2, 5.2),
        p(-5.2, 0.8),
        p(-12.8, 6.2),
        p(-5.2, 7.2),
        p(9.0, 7.2),
    ]

    # Drop shadows first
    def shift_poly(poly: List[Tuple[float, float]], dy_px: float) -> List[Tuple[float, float]]:
        return [(x, y + dy_px * S) for (x, y) in poly]

    d.polygon(shift_poly(top_arrow, 2.0 * u), fill=(0, 0, 0, 165))
    d.polygon(shift_poly(bot_arrow, 2.0 * u), fill=(0, 0, 0, 165))

    # Top cyan arrow
    d.polygon(top_arrow, fill=(0, 206, 255, 255), outline=(0, 68, 108, 255), width=max(2, int(round(1.8 * u * S))))
    d.polygon(top_hi, fill=(178, 245, 255, 215))

    # Bottom arrow (gold for hotbar inspect, electric cyan for patch nerf modal)
    if gold_lower:
        bot_fill = (255, 204, 34, 255)
        bot_out = (128, 76, 0, 255)
        bot_shine = (255, 244, 178, 215)
    else:
        bot_fill = (0, 168, 232, 255)
        bot_out = (0, 58, 96, 255)
        bot_shine = (150, 235, 255, 200)

    d.polygon(bot_arrow, fill=bot_fill, outline=bot_out, width=max(2, int(round(1.8 * u * S))))
    d.polygon(bot_hi, fill=bot_shine)

    # Center electric lightning spark star
    if with_spark:
        spark = [
            p(0.0, -6.2),
            p(1.8, -1.8),
            p(6.2, 0.0),
            p(1.8, 1.8),
            p(0.0, 6.2),
            p(-1.8, 1.8),
            p(-6.2, 0.0),
            p(-1.8, -1.8),
        ]
        d.polygon(spark, fill=WHITE, outline=(0, 118, 176, 220), width=max(1, int(round(0.9 * u * S))))

    im.alpha_composite(layer)


def _icon_nerf_down_badge(im: Image.Image, cx: float, cy: float, size: float = 20.0) -> None:
    """Chunky red down-arrow nerf badge at bottom-right of patch tool slot."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    r = size * 0.5
    # Dark outer casing + bright crimson circle
    d.ellipse(_rr(cx - r - 1.4, cy - r - 1.4, cx + r + 1.4, cy + r + 1.4), fill=(18, 20, 24, 255))
    d.ellipse(_rr(cx - r, cy - r, cx + r, cy + r), fill=(255, 56, 74, 255))
    # Subtle top highlight arc
    d.arc(_rr(cx - r + 1.5, cy - r + 1.5, cx + r - 1.5, cy + r - 1.5), 210, 330, fill=(255, 175, 182, 210), width=max(2, int(round(1.4 * S))))
    # Chunky crisp white downward arrow
    u = size / 20.0
    arrow = [
        ((cx - 2.3 * u) * S, (cy - 5.2 * u) * S),
        ((cx + 2.3 * u) * S, (cy - 5.2 * u) * S),
        ((cx + 2.3 * u) * S, (cy + 0.3 * u) * S),
        ((cx + 5.6 * u) * S, (cy + 0.3 * u) * S),
        ((cx) * S, (cy + 6.0 * u) * S),
        ((cx - 5.6 * u) * S, (cy + 0.3 * u) * S),
        ((cx - 2.3 * u) * S, (cy + 0.3 * u) * S),
    ]
    d.polygon(arrow, fill=WHITE)
    im.alpha_composite(layer)


def _icon_gomita_jelly(im: Image.Image, cx: float, cy: float, size: float = 42.0) -> None:
    """Glossy bright-green bouncy jelly drop icon ('Gomita Rebotadora') with white shine & bounce arcs."""
    u = size / 42.0

    # Soft emerald inner aura
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gr = 16.0 * u * S
    gd.ellipse((cx * S - gr, (cy - 1.5 * u) * S - gr, cx * S + gr, (cy - 1.5 * u) * S + gr), fill=(36, 232, 126, 56))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=4.5 * u * S)))

    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Bounce motion arcs underneath
    sw = max(2, int(round(2.1 * u * S)))
    d.arc(_rr(cx - 12.5 * u, cy + 8.5 * u, cx + 12.5 * u, cy + 17.5 * u), 15, 165, fill=(138, 255, 192, 230), width=sw)
    d.arc(_rr(cx - 8.0 * u, cy + 12.2 * u, cx + 8.0 * u, cy + 18.8 * u), 20, 160, fill=(224, 255, 238, 195), width=max(2, int(round(1.6 * u * S))))

    # Plump squishy green jelly drop (slightly wider at bottom, rounded gummy dome at top)
    bx0, by0 = cx - 13.5 * u, cy - 13.8 * u
    bx1, by1 = cx + 13.5 * u, cy + 11.2 * u
    # Dark shadow underneath body
    d.ellipse(_rr(bx0 + 1.0 * u, by0 + 2.2 * u, bx1 - 1.0 * u, by1 + 2.2 * u), fill=(0, 0, 0, 145))
    # Deep emerald base body
    d.ellipse(_rr(bx0, by0, bx1, by1), fill=(18, 172, 86, 255))
    # Upper luminous lime-emerald core (gives juicy translucent gummy depth)
    d.ellipse(_rr(bx0 + 1.6 * u, by0 + 1.2 * u, bx1 - 1.6 * u, by1 - 3.6 * u), fill=(48, 236, 128, 255))
    # Soft warm lime inner glow near bottom bounce rim (subsurface translucency!)
    d.ellipse(_rr(cx - 7.5 * u, cy + 1.5 * u, cx + 7.5 * u, cy + 9.2 * u), fill=(116, 252, 166, 150))
    # Crisp dark forest outline
    d.ellipse(_rr(bx0, by0, bx1, by1), outline=(10, 86, 44, 255), width=max(2, int(round(2.0 * u * S))))

    # Glossy white jelly shine highlight (curved thick arc + sparkling dot)
    d.arc(
        _rr(bx0 + 3.4 * u, by0 + 3.0 * u, bx1 - 3.4 * u, by1 - 3.8 * u),
        200,
        262,
        fill=(255, 255, 255, 242),
        width=max(2, int(round(3.1 * u * S))),
    )
    gx, gy = (cx - 6.8 * u) * S, (cy - 7.2 * u) * S
    d.ellipse((gx - 2.3 * u * S, gy - 1.7 * u * S, gx + 2.3 * u * S, gy + 1.7 * u * S), fill=(255, 255, 255, 248))
    gx2, gy2 = (cx + 5.8 * u) * S, (cy - 6.2 * u) * S
    d.ellipse((gx2 - 1.4 * u * S, gy2 - 1.4 * u * S, gx2 + 1.4 * u * S, gy2 + 1.4 * u * S), fill=(235, 255, 244, 220))

    im.alpha_composite(layer)


def _icon_mini_weight(im: Image.Image, cx: float, cy: float, size: float, color: Tuple[int, int, int, int]) -> None:
    """Mini vector kettlebell / weight icon for Roblox stat chips."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 13.0
    # Top handle ring
    d.arc(_rr(cx - 2.8 * u, cy - 6.0 * u, cx + 2.8 * u, cy - 0.6 * u), 180, 360, fill=color, width=max(2, int(round(1.6 * u * S))))
    # Trapezoid solid weight block
    body = [
        _pt(cx, cy, -3.5 * u, -2.0 * u),
        _pt(cx, cy, 3.5 * u, -2.0 * u),
        _pt(cx, cy, 5.2 * u, 5.2 * u),
        _pt(cx, cy, -5.2 * u, 5.2 * u),
    ]
    d.polygon(body, fill=color)
    im.alpha_composite(layer)


def _icon_mini_range(im: Image.Image, cx: float, cy: float, size: float, color: Tuple[int, int, int, int]) -> None:
    """Mini vector horizontal range arrow icon (<-->) for Roblox stat chips."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 13.0
    w = max(2, int(round(1.8 * u * S)))
    d.line([_pt(cx, cy, -4.4 * u, 0), _pt(cx, cy, 4.4 * u, 0)], fill=color, width=w)
    # Left arrowhead
    d.polygon([_pt(cx, cy, -6.2 * u, 0), _pt(cx, cy, -2.4 * u, -3.2 * u), _pt(cx, cy, -2.4 * u, 3.2 * u)], fill=color)
    # Right arrowhead
    d.polygon([_pt(cx, cy, 6.2 * u, 0), _pt(cx, cy, 2.4 * u, -3.2 * u), _pt(cx, cy, 2.4 * u, 3.2 * u)], fill=color)
    im.alpha_composite(layer)


def _icon_mini_clock(im: Image.Image, cx: float, cy: float, size: float, color: Tuple[int, int, int, int]) -> None:
    """Mini vector cooldown clock icon for Roblox stat chips."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 13.0
    r = 5.2 * u
    w = max(2, int(round(1.6 * u * S)))
    d.ellipse(_rr(cx - r, cy - r, cx + r, cy + r), outline=color, width=w)
    d.line([_pt(cx, cy, 0, -3.0 * u), _pt(cx, cy, 0, 0.3 * u), _pt(cx, cy, 2.7 * u, 1.4 * u)], fill=color, width=w)
    im.alpha_composite(layer)


def _icon_mini_bounce(im: Image.Image, cx: float, cy: float, size: float, color: Tuple[int, int, int, int]) -> None:
    """Mini vector bounce spring/jump icon for Gomita stat chip."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 13.0
    w = max(2, int(round(1.7 * u * S)))
    # Upward chevron / bounce trajectory + ball
    d.arc(_rr(cx - 5.5 * u, cy - 2.0 * u, cx + 5.5 * u, cy + 7.5 * u), 200, 340, fill=color, width=w)
    d.polygon([_pt(cx, cy, 0, -6.0 * u), _pt(cx, cy, 4.0 * u, -1.6 * u), _pt(cx, cy, 1.5 * u, -1.6 * u), _pt(cx, cy, 1.5 * u, 1.6 * u), _pt(cx, cy, -1.5 * u, 1.6 * u), _pt(cx, cy, -1.5 * u, -1.6 * u), _pt(cx, cy, -4.0 * u, -1.6 * u)], fill=color)
    im.alpha_composite(layer)


def _icon_zone_crown(im: Image.Image, cx: float, cy: float, size: float = 24.0) -> None:
    """Royal 3-peak Roblox Coliseo crown vector icon."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 24.0

    def poly(dy: float) -> List[Tuple[float, float]]:
        return [
            _pt(cx, cy + dy, -9.2 * u, 6.2 * u),
            _pt(cx, cy + dy, -10.2 * u, -4.4 * u),
            _pt(cx, cy + dy, -4.2 * u, 0.2 * u),
            _pt(cx, cy + dy, 0.0, -7.8 * u),
            _pt(cx, cy + dy, 4.2 * u, 0.2 * u),
            _pt(cx, cy + dy, 10.2 * u, -4.4 * u),
            _pt(cx, cy + dy, 9.2 * u, 6.2 * u),
        ]

    d.polygon(poly(1.5), fill=(138, 82, 0, 210))
    d.polygon(poly(0.0), fill=WHITE)
    # Crown base band
    d.rounded_rectangle(_rr(cx - 9.2 * u, cy + 4.4 * u, cx + 9.2 * u, cy + 7.6 * u), radius=int(round(1.5 * u * S)), fill=(255, 240, 178, 255))
    # Tiny ruby gem center
    gem = [_pt(cx, cy, 0, -0.8 * u), _pt(cx, cy, 2.0 * u, 1.4 * u), _pt(cx, cy, 0, 3.4 * u), _pt(cx, cy, -2.0 * u, 1.4 * u)]
    d.polygon(gem, fill=ROBLOX_RED)
    im.alpha_composite(layer)


def _icon_zone_shield(im: Image.Image, cx: float, cy: float, size: float = 24.0) -> None:
    """Heraldic crimson & gold Roblox Guild Hall shield vector icon."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 24.0

    def shield(scale: float, dy: float = 0.0) -> List[Tuple[float, float]]:
        s = u * scale
        return [
            _pt(cx, cy + dy, 0.0, -9.6 * s),
            _pt(cx, cy + dy, 8.6 * s, -6.2 * s),
            _pt(cx, cy + dy, 7.8 * s, 2.2 * s),
            _pt(cx, cy + dy, 0.0, 9.8 * s),
            _pt(cx, cy + dy, -7.8 * s, 2.2 * s),
            _pt(cx, cy + dy, -8.6 * s, -6.2 * s),
        ]

    d.polygon(shield(1.0, 1.5), fill=(96, 14, 24, 210))
    d.polygon(shield(1.0, 0.0), fill=(255, 210, 64, 255))
    d.polygon(shield(0.76, 0.0), fill=(186, 30, 46, 255))
    # Gold 4-point guild star center
    star = [
        _pt(cx, cy, 0, -4.2 * u),
        _pt(cx, cy, 1.5 * u, -1.4 * u),
        _pt(cx, cy, 4.2 * u, 0),
        _pt(cx, cy, 1.5 * u, 1.4 * u),
        _pt(cx, cy, 0, 4.2 * u),
        _pt(cx, cy, -1.5 * u, 1.4 * u),
        _pt(cx, cy, -4.2 * u, 0),
        _pt(cx, cy, -1.5 * u, -1.4 * u),
    ]
    d.polygon(star, fill=WHITE)
    im.alpha_composite(layer)


def _icon_zone_cup(im: Image.Image, cx: float, cy: float, size: float = 24.0) -> None:
    """Warm steaming coffee cup vector icon for Cafetería del puerto."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 24.0
    sw = max(2, int(round(2.1 * u * S)))

    # Shadow
    d.rounded_rectangle(_rr(cx - 8.2 * u, cy - 1.2 * u, cx + 4.8 * u, cy + 8.8 * u), radius=int(round(3.5 * u * S)), fill=(0, 82, 74, 200))
    # Handle
    d.arc(_rr(cx + 2.2 * u, cy - 1.0 * u, cx + 9.2 * u, cy + 5.6 * u), -90, 90, fill=WHITE, width=sw)
    # Cup body
    d.rounded_rectangle(_rr(cx - 8.2 * u, cy - 2.4 * u, cx + 4.8 * u, cy + 7.4 * u), radius=int(round(3.2 * u * S)), fill=WHITE)
    # Flat top rim cut
    d.rectangle(_rr(cx - 8.2 * u, cy - 2.4 * u, cx + 4.8 * u, cy + 1.0 * u), fill=WHITE)
    # Saucer bar
    d.rounded_rectangle(_rr(cx - 9.4 * u, cy + 7.8 * u, cx + 6.4 * u, cy + 9.8 * u), radius=int(round(1.0 * u * S)), fill=(210, 255, 248, 240))
    # Two rising steam curves
    sw_st = max(2, int(round(1.6 * u * S)))
    d.line([_pt(cx, cy, -4.0 * u, -4.4 * u), _pt(cx, cy, -5.0 * u, -6.8 * u), _pt(cx, cy, -3.5 * u, -9.2 * u)], fill=(224, 255, 250, 235), width=sw_st, joint="curve")
    d.line([_pt(cx, cy, 0.5 * u, -4.4 * u), _pt(cx, cy, -0.5 * u, -6.8 * u), _pt(cx, cy, 1.0 * u, -9.2 * u)], fill=(224, 255, 250, 235), width=sw_st, joint="curve")
    im.alpha_composite(layer)


def _icon_zone_pin(im: Image.Image, cx: float, cy: float, size: float = 24.0) -> None:
    """Fallback Roblox map-pin / compass vector icon."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 24.0
    d.ellipse(_rr(cx - 6.8 * u, cy - 8.5 * u, cx + 6.8 * u, cy + 5.1 * u), fill=WHITE)
    d.polygon([_pt(cx, cy, -5.8 * u, 1.2 * u), _pt(cx, cy, 5.8 * u, 1.2 * u), _pt(cx, cy, 0.0, 9.6 * u)], fill=WHITE)
    d.ellipse(_rr(cx - 2.8 * u, cy - 4.5 * u, cx + 2.8 * u, cy + 1.1 * u), fill=ROBLOX_BLUE)
    im.alpha_composite(layer)


def _icon_subscribe_bell(
    im: Image.Image,
    cx: float,
    cy: float,
    size: float = 22.0,
    shadow_col: Tuple[int, int, int, int] = (0, 96, 60, 225),
) -> None:
    """Chunky solid white Roblox-tactile notification bell with ringing arcs."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    u = size / 22.0

    for dy, col in ((1.6, shadow_col), (0.0, WHITE)):
        # Top knob
        d.ellipse(_rr(cx - 2.0 * u, cy - 10.2 * u + dy, cx + 2.0 * u, cy - 6.4 * u + dy), fill=col)
        # Dome
        d.pieslice(_rr(cx - 6.8 * u, cy - 8.2 * u + dy, cx + 6.8 * u, cy + 5.4 * u + dy), 180, 360, fill=col)
        # Flared skirt body
        skirt = [
            _pt(cx, cy + dy, -6.8 * u, -1.6 * u),
            _pt(cx, cy + dy, 6.8 * u, -1.6 * u),
            _pt(cx, cy + dy, 9.2 * u, 5.6 * u),
            _pt(cx, cy + dy, -9.2 * u, 5.6 * u),
        ]
        d.polygon(skirt, fill=col)
        # Rounded base lip
        d.rounded_rectangle(_rr(cx - 9.4 * u, cy + 4.0 * u + dy, cx + 9.4 * u, cy + 6.8 * u + dy), radius=int(round(1.4 * u * S)), fill=col)
        # Clapper dot
        d.ellipse(_rr(cx - 2.6 * u, cy + 6.6 * u + dy, cx + 2.6 * u, cy + 10.4 * u + dy), fill=col)
        # Bold ringing motion arcs at upper sides
        rw = max(2, int(round(2.3 * u * S)))
        d.arc(_rr(cx - 12.2 * u, cy - 9.2 * u + dy, cx - 4.6 * u, cy - 0.6 * u + dy), 160, 242, fill=col, width=rw)
        d.arc(_rr(cx + 4.6 * u, cy - 9.2 * u + dy, cx + 12.2 * u, cy - 0.6 * u + dy), -62, 20, fill=col, width=rw)

    im.alpha_composite(layer)


# ===========================================================================
# WIDGET 1: ROBLOX ADMIN PATCH NERF MODAL (replaces toast:patch in B010/B011)
# ===========================================================================
def make_roblox_patch_nerf_modal(progress: float = 1.0) -> Tuple[np.ndarray, int, int]:
    """
    Authentic Roblox Admin/Server Patch Update Popup Frame:
      - #232527 (94% alpha), UICorner=12px, 2.5px #FF4757 UIStroke, 5px #121316 3D bottom lip
      - Bold crimson #E63946 Header Bar (32px tall) with white wrench icon,
        'PARCHE 2.0 · ADMIN', and tactile Roblox [X] close square
      - Body (14px padding): 52x52 [1] tool slot with cyan swap arrows & red nerf down badge;
        right column: 'Intercambio de Bolsillo' + visual stat nerf pills:
        struck [ 500g ] ▶ 3D-beveled crimson [ 5g MÁX. ] + compact [-99% NERF] badge
      - Bottom edge: 4px bright red/coral notification cooldown bar scaled by clamp(progress, 0, 1)
    """
    p = _clamp(float(progress), 0.0, 1.0)

    f_hdr = _font(FONT_BLACK, 13.5)
    f_title = _font(FONT_BLACK, 17.5)
    f_old = _font(FONT_BOLD, 13.5)
    f_new = _font(FONT_BLACK, 13.5)
    f_nerf = _font(FONT_GEO, 12.0, variation="Bold")
    f_key = _font(FONT_BLACK, 11.5)

    hdr_text = "PARCHE 2.0 · ADMIN"
    title_text = "Intercambio de Bolsillo"
    old_text = "500g"
    new_text = "5g MÁX."
    nerf_text = "-99% NERF"

    w_hdr, _, _, _ = _measure(hdr_text, f_hdr)
    w_title, _, _, _ = _measure(title_text, f_title)
    w_old, _, _, _ = _measure(old_text, f_old)
    w_new, _, _, _ = _measure(new_text, f_new)
    w_nerf, _, _, _ = _measure(nerf_text, f_nerf)

    # Dynamic layout measurements (ZERO clipping guaranteed!)
    hdr_h = 32
    pad = 14
    slot_sz = 52
    col_gap = 14
    pill_h = 26
    bar_h = 4
    lip_h = 5
    radius = 12
    sp = 22  # generous shadow pad so ambient blur never touches canvas edges

    old_pill_w = math.ceil(w_old + 18)
    arrow_w = 14
    new_pill_w = math.ceil(w_new + 20)
    nerf_pill_w = math.ceil(w_nerf + 16)
    pills_gap = 8
    pills_row_w = old_pill_w + pills_gap + arrow_w + pills_gap + new_pill_w + pills_gap + nerf_pill_w

    right_col_w = max(math.ceil(w_title) + 4, pills_row_w)
    body_need_w = pad + slot_sz + col_gap + right_col_w + pad
    hdr_need_w = 12 + 18 + 8 + math.ceil(w_hdr) + 18 + 22 + 10

    modal_w = _round4(max(body_need_w, hdr_need_w))
    modal_h = _round4(hdr_h + pad + slot_sz + pad + bar_h + 4)

    tot_w = _round4(modal_w + sp * 2)
    tot_h = _round4(modal_h + lip_h + sp * 2)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    x0, y0 = float(sp), float(sp)
    x1, y1 = x0 + modal_w, y0 + modal_h

    # 1. Soft drop shadow + 5px solid 3D bottom lip (#121316)
    _add_drop_shadow(im, x0, y0, x1, y1 + lip_h, radius, dy=4.5, blur=9.5, color=(0, 0, 0, 145))
    lip_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(lip_layer).rounded_rectangle(
        _rr(x0, y0 + lip_h, x1, y1 + lip_h),
        radius=int(round(radius * S)),
        fill=(18, 19, 22, 250),
    )
    im.alpha_composite(lip_layer)

    # 2. Clipped modal interior (frame fill + crimson header bar + bottom cooldown bar)
    interior = Image.new("RGBA", im.size, (0, 0, 0, 0))
    idraw = ImageDraw.Draw(interior)
    # Main #232527 (94% alpha) surface
    idraw.rectangle(_rr(x0, y0, x1, y1), fill=ROBLOX_PANEL)
    # Bold crimson Roblox Header Bar (#E63946, 32px tall)
    idraw.rectangle(_rr(x0, y0, x1, y0 + hdr_h), fill=ROBLOX_RED)
    # Crisp inner top bevel sheen (inset cleanly inside the 2.5px UIStroke) + darker bottom rim
    idraw.rectangle(_rr(x0, y0 + 2.4, x1, y0 + 4.4), fill=(255, 138, 148, 195))
    idraw.rectangle(_rr(x0, y0 + hdr_h - 2.0, x1, y0 + hdr_h), fill=(154, 24, 36, 255))
    # Subtle top interior shadow below header
    idraw.rectangle(_rr(x0, y0 + hdr_h, x1, y0 + hdr_h + 2.0), fill=(12, 13, 16, 120))

    # Bottom 4.5px cooldown progress trough + filled bright red/coral progress bar (100% clear of 2.5px stroke!)
    bar_y1 = y1 - 2.5
    bar_y0 = bar_y1 - 4.5
    bar_x0 = x0 + 2.5
    bar_x1 = x1 - 2.5
    idraw.rectangle(_rr(x0, bar_y0 - 1.5, x1, y1), fill=(14, 15, 18, 255))
    if p > 0.002:
        fill_x1 = bar_x0 + ((bar_x1 - bar_x0) * p)
        idraw.rectangle(_rr(bar_x0, bar_y0, fill_x1, bar_y1), fill=(255, 74, 86, 255))
        # Bright warm coral highlight on upper half + glowing leading tip
        idraw.rectangle(_rr(bar_x0, bar_y0, fill_x1, bar_y0 + 1.8), fill=(255, 154, 124, 255))
        if p < 0.995:
            idraw.rectangle(_rr(max(bar_x0, fill_x1 - 4.5), bar_y0, fill_x1, bar_y1), fill=(255, 232, 186, 255))

    # Clip interior strictly to UICorner=12px rounded mask
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(_rr(x0, y0, x1, y1), radius=int(round(radius * S)), fill=255)
    clipped = Image.new("RGBA", im.size, (0, 0, 0, 0))
    clipped.paste(interior, (0, 0), mask)
    im.alpha_composite(clipped)

    # 3. Header bar contents: white wrench icon + PARCHE 2.0 · ADMIN + tactile [X] close square
    hdr_cy = y0 + hdr_h * 0.5
    _icon_admin_wrench(im, x0 + 20.0, hdr_cy, size=16.5)
    _draw_text(
        im,
        x0 + 35.0,
        hdr_cy,
        hdr_text,
        f_hdr,
        WHITE,
        shadow=(112, 14, 24, 225),
        shadow_dy=1.4,
        ref_baseline="A0",
    )

    # Classic tactile Roblox [X] close button at top-right
    cb_sz = 20.0
    cb_x1 = x1 - 7.5
    cb_x0 = cb_x1 - cb_sz
    cb_y0 = y0 + (hdr_h - cb_sz - 2.0) * 0.5
    _draw_bevel_box(
        im,
        cb_x0,
        cb_y0,
        cb_x1,
        cb_y0 + cb_sz - 1.5,
        radius=5.0,
        fill=(186, 30, 44, 255),
        lip_color=(116, 14, 24, 255),
        lip_h=2.0,
        stroke_color=(255, 136, 146, 175),
        stroke_w=1.2,
        sheen_color=(255, 180, 186, 90),
        sheen_h=1.4,
        shadow=False,
    )
    _icon_close_x(im, 0.5 * (cb_x0 + cb_x1), cb_y0 + (cb_sz - 1.5) * 0.5, r=4.1, width=2.2)

    # 4. Crisp 2.5px #FF4757 UIStroke wrapping the outer modal frame
    st = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(st).rounded_rectangle(
        _rr(x0, y0, x1, y1),
        radius=int(round(radius * S)),
        outline=ROBLOX_RED_BRIGHT,
        width=max(2, int(round(2.5 * S))),
    )
    im.alpha_composite(st)

    # 5. Body Left: 52x52 Roblox [1] Tool Icon Slot (#16181B inset + cyan swap icon + red nerf badge)
    sx0 = x0 + pad
    sy0 = y0 + hdr_h + pad
    sx1 = sx0 + slot_sz
    sy1 = sy0 + slot_sz
    _draw_bevel_box(
        im,
        sx0,
        sy0,
        sx1,
        sy1,
        radius=8.0,
        fill=ROBLOX_SLOT,
        lip_color=None,
        lip_h=0.0,
        stroke_color=(62, 66, 74, 255),
        stroke_w=2.0,
        sheen_color=(0, 0, 0, 80),  # recessed top shadow for authentic inset slot!
        sheen_h=2.4,
        shadow=False,
    )
    # Keybind '1' in top-left corner of slot
    _draw_text(im, sx0 + 6.0, sy0 + 8.5, "1", f_key, (226, 232, 242, 240), shadow=(0, 0, 0, 210), shadow_dy=1.0)
    # Cyan swap arrows vector icon inside slot (cleanly clear of keybind '1' & bottom-right nerf badge)
    _icon_swap_ability(im, sx0 + slot_sz * 0.5 + 0.5, sy0 + slot_sz * 0.5 + 0.5, size=28.5, gold_lower=False, with_spark=False)
    # Red down-arrow nerf badge at bottom-right corner of slot
    _icon_nerf_down_badge(im, sx1 - 3.5, sy1 - 3.5, size=19.0)

    # 6. Body Right Column: Title + Visual Roblox Stat Nerf Pills
    rx = sx1 + col_gap
    title_cy = sy0 + 11.5
    _draw_text(im, rx, title_cy, title_text, f_title, WHITE, shadow=SHADOW_TXT, shadow_dy=1.6, ref_baseline="H0")

    pill_y0 = sy0 + 25.0
    pill_y1 = pill_y0 + pill_h - 3.0
    pill_cy = 0.5 * (pill_y0 + pill_y1)
    cx_cursor = rx

    # (a) Greyed [ 500g ] pill with crisp red diagonal strike-through
    _draw_bevel_box(
        im,
        cx_cursor,
        pill_y0,
        cx_cursor + old_pill_w,
        pill_y1,
        radius=6.0,
        fill=(48, 52, 58, 255),
        lip_color=(24, 26, 30, 255),
        lip_h=3.0,
        stroke_color=(82, 86, 96, 255),
        stroke_w=1.5,
        sheen_color=(255, 255, 255, 24),
        sheen_h=1.4,
        shadow=False,
    )
    _draw_text(
        im,
        cx_cursor + old_pill_w * 0.5,
        pill_cy,
        old_text,
        f_old,
        (194, 200, 212, 245),
        align="center",
        shadow=(0, 0, 0, 150),
        shadow_dy=1.0,
    )
    # Crisp red diagonal strike-through (readable '500g' underneath!)
    sl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sl)
    p_st0 = ((cx_cursor + 5.0) * S, (pill_y1 - 3.5) * S)
    p_st1 = ((cx_cursor + old_pill_w - 5.0) * S, (pill_y0 + 3.5) * S)
    sd.line([p_st0, p_st1], fill=(24, 10, 12, 185), width=max(3, int(round(3.4 * S))))
    sd.line([p_st0, p_st1], fill=(255, 58, 74, 255), width=max(2, int(round(2.1 * S))))
    im.alpha_composite(sl)
    cx_cursor += old_pill_w + pills_gap

    # (b) Bright triangle arrow ▶
    _icon_triangle_right(im, cx_cursor + arrow_w * 0.5, pill_cy + 1.0, size=10.5, fill=(255, 206, 68, 255))
    cx_cursor += arrow_w + pills_gap

    # (c) Bright 3D-beveled Roblox crimson pill [ 5g MÁX. ]
    _draw_bevel_box(
        im,
        cx_cursor,
        pill_y0,
        cx_cursor + new_pill_w,
        pill_y1,
        radius=6.0,
        fill=ROBLOX_RED,
        lip_color=ROBLOX_RED_LIP,
        lip_h=3.0,
        stroke_color=(255, 114, 126, 210),
        stroke_w=1.3,
        sheen_color=ROBLOX_RED_SHN,
        sheen_h=1.8,
        shadow=False,
    )
    _draw_text(
        im,
        cx_cursor + new_pill_w * 0.5,
        pill_cy,
        new_text,
        f_new,
        WHITE,
        align="center",
        shadow=(112, 14, 24, 225),
        shadow_dy=1.3,
        ref_baseline="A0",
    )
    cx_cursor += new_pill_w + pills_gap

    # (d) Compact [-99% NERF] badge
    _draw_bevel_box(
        im,
        cx_cursor,
        pill_y0,
        cx_cursor + nerf_pill_w,
        pill_y1,
        radius=6.0,
        fill=(56, 18, 24, 255),
        lip_color=(30, 8, 12, 255),
        lip_h=3.0,
        stroke_color=ROBLOX_RED_BRIGHT,
        stroke_w=1.8,
        sheen_color=(255, 120, 130, 50),
        sheen_h=1.4,
        shadow=False,
    )
    _draw_text(
        im,
        cx_cursor + nerf_pill_w * 0.5,
        pill_cy,
        nerf_text,
        f_nerf,
        (255, 214, 96, 255),
        align="center",
        shadow=(0, 0, 0, 200),
        shadow_dy=1.0,
        ref_baseline="A0",
    )

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# WIDGET 2: ROBLOX EQUIPPED HOTBAR TOOL SLOT + ITEM TOOLTIP (B003 & B005)
# ===========================================================================
def make_roblox_hotbar_inspect(kind: str) -> Tuple[np.ndarray, int, int]:
    """
    Iconic Roblox Equipped Backpack Hotbar Tool Slot (72x72px) + 8px gap +
    Attached Roblox Game Item Tooltip with 3D-beveled rank/type badge and
    dark-inset stat chips with mini vector icons.
    """
    is_ability = str(kind).strip().lower() != "item"

    f_key = _font(FONT_BLACK, 14.5)
    f_badge = _font(FONT_BLACK, 11.5)
    f_title = _font(FONT_BLACK, 17.0)
    f_stat = _font(FONT_BOLD, 12.5)

    if is_ability:
        key_str = "1"
        badge_text = "RANGO F"
        badge_fill = ROBLOX_RED
        badge_lip = ROBLOX_RED_LIP
        badge_shn = ROBLOX_RED_SHN
        title_text = "Intercambio de Bolsillo"
        chips = [
            ("weight", (255, 196, 54, 255), "Máx. 500g"),
            ("range", (0, 198, 255, 255), "10m"),
            ("clock", (255, 122, 142, 255), "10s CD"),
        ]
    else:
        key_str = "2"
        badge_text = "TRAMPA"
        badge_fill = ROBLOX_GREEN
        badge_lip = ROBLOX_GREEN_LIP
        badge_shn = ROBLOX_GREEN_SHN
        title_text = "Gomita Rebotadora"
        chips = [
            ("weight", (56, 224, 134, 255), "Peso: 150g"),
            ("bounce", (255, 214, 72, 255), "Rebote x10"),
        ]

    # Measure row 1 & row 2 dynamically
    w_badge, _, _, _ = _measure(badge_text, f_badge)
    w_title, _, _, _ = _measure(title_text, f_title)
    badge_w = math.ceil(w_badge + 14)
    row1_w = badge_w + 8 + math.ceil(w_title)

    chip_icon_sz = 12.5
    chip_pad_x = 8
    chip_icon_gap = 5
    chip_gap = 7
    chip_widths: List[int] = []
    for _, _, txt in chips:
        cw, _, _, _ = _measure(txt, f_stat)
        chip_widths.append(math.ceil(chip_pad_x + chip_icon_sz + chip_icon_gap + cw + chip_pad_x))
    row2_w = sum(chip_widths) + chip_gap * (len(chip_widths) - 1)

    slot_sz = 72
    gap_slot_tip = 8
    tip_pad_x = 13
    tip_w = _round4(tip_pad_x * 2 + max(row1_w, row2_w) + 2)
    tip_h = slot_sz  # exact 72px height alignment with the 72x72 hotbar slot!
    lip_h = 4
    sp = 20

    tot_w = _round4(sp * 2 + slot_sz + gap_slot_tip + tip_w)
    tot_h = _round4(sp * 2 + slot_sz + lip_h)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))

    # 1. Left: Iconic 72x72 Roblox Equipped Backpack Hotbar Tool Slot
    sx0, sy0 = float(sp), float(sp)
    sx1, sy1 = sx0 + slot_sz, sy0 + slot_sz
    # Soft Roblox cyan equipped outer halo
    _add_drop_shadow(im, sx0, sy0, sx1, sy1 + lip_h, 10.0, dy=2.5, blur=8.0, color=(0, 146, 255, 76))
    _draw_bevel_box(
        im,
        sx0,
        sy0,
        sx1,
        sy1,
        radius=10.0,
        fill=(25, 27, 29, 230),  # rgba(25,27,29,0.90) authentic Roblox backpack slot
        lip_color=(0, 96, 168, 245),  # tactile blue-tinted 3D equipped slot bottom lip
        lip_h=lip_h,
        stroke_color=ROBLOX_BLUE,
        stroke_w=3.0,
        sheen_color=(122, 214, 255, 92),
        sheen_h=2.4,
        shadow=True,
        shadow_blur=7.5,
        shadow_alpha=122,
    )
    # Bold white keybind numeral in top-left corner (generous breathing room from 3px blue border)
    _draw_text(im, sx0 + 9.5, sy0 + 12.5, key_str, f_key, WHITE, shadow=(0, 0, 0, 230), shadow_dy=1.3, ref_baseline="0")

    # Rich custom shaded 2D Roblox game icon inside slot
    icx = sx0 + slot_sz * 0.5 + 2.0
    icy = sy0 + slot_sz * 0.5 + 3.0
    if is_ability:
        _icon_swap_ability(im, icx, icy, size=42.0, gold_lower=True, with_spark=True)
    else:
        _icon_gomita_jelly(im, icx, icy, size=42.0)

    # 2. Right (8px gap): Attached Roblox Game Item Tooltip
    tx0 = sx1 + gap_slot_tip
    ty0 = sy0
    tx1 = tx0 + tip_w
    ty1 = ty0 + tip_h
    _draw_bevel_box(
        im,
        tx0,
        ty0,
        tx1,
        ty1,
        radius=10.0,
        fill=ROBLOX_PANEL,
        lip_color=ROBLOX_LIP_DARK,
        lip_h=lip_h,
        stroke_color=ROBLOX_STROKE,
        stroke_w=2.5,
        sheen_color=(255, 255, 255, 36),
        sheen_h=2.0,
        shadow=True,
        shadow_blur=8.0,
        shadow_alpha=128,
    )

    # Row 1: 3D-beveled badge + bold white item/ability title
    r1_y0 = ty0 + 10.0
    badge_face_h = 20.0
    _draw_bevel_box(
        im,
        tx0 + tip_pad_x,
        r1_y0,
        tx0 + tip_pad_x + badge_w,
        r1_y0 + badge_face_h,
        radius=5.5,
        fill=badge_fill,
        lip_color=badge_lip,
        lip_h=2.5,
        stroke_color=None,
        stroke_w=0.0,
        sheen_color=badge_shn,
        sheen_h=1.6,
        shadow=False,
    )
    _draw_text(
        im,
        tx0 + tip_pad_x + badge_w * 0.5,
        r1_y0 + badge_face_h * 0.5,
        badge_text,
        f_badge,
        WHITE,
        align="center",
        shadow=(0, 0, 0, 175),
        shadow_dy=1.1,
        ref_baseline="A0",
    )
    _draw_text(
        im,
        tx0 + tip_pad_x + badge_w + 8.5,
        r1_y0 + badge_face_h * 0.5 + 0.5,
        title_text,
        f_title,
        WHITE,
        shadow=SHADOW_TXT,
        shadow_dy=1.5,
        ref_baseline="H0",
    )

    # Row 2: Dark-inset Roblox stat chips with crisp mini vector icons
    chip_y0 = ty0 + 39.0
    chip_h = 23.0
    chip_cy = chip_y0 + chip_h * 0.5
    cx_cur = tx0 + tip_pad_x
    for (icon_kind, icon_col, txt), cw in zip(chips, chip_widths):
        _draw_bevel_box(
            im,
            cx_cur,
            chip_y0,
            cx_cur + cw,
            chip_y0 + chip_h,
            radius=6.0,
            fill=ROBLOX_SLOT,
            lip_color=None,
            lip_h=0.0,
            stroke_color=(64, 68, 76, 255),
            stroke_w=1.5,
            sheen_color=(0, 0, 0, 68),
            sheen_h=1.8,
            shadow=False,
        )
        micx = cx_cur + chip_pad_x + chip_icon_sz * 0.5
        if icon_kind == "weight":
            _icon_mini_weight(im, micx, chip_cy, chip_icon_sz, icon_col)
        elif icon_kind == "range":
            _icon_mini_range(im, micx, chip_cy, chip_icon_sz, icon_col)
        elif icon_kind == "clock":
            _icon_mini_clock(im, micx, chip_cy, chip_icon_sz, icon_col)
        else:
            _icon_mini_bounce(im, micx, chip_cy, chip_icon_sz, icon_col)

        _draw_text(
            im,
            cx_cur + chip_pad_x + chip_icon_sz + chip_icon_gap,
            chip_cy,
            txt,
            f_stat,
            WHITE,
            shadow=(0, 0, 0, 175),
            shadow_dy=1.0,
            ref_baseline="H0",
        )
        cx_cur += cw + chip_gap

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# WIDGET 3: ROBLOX PVP ARENA TOPBAR HUD (replaces matchup:...)
# ===========================================================================
def make_roblox_pvp_topbar(
    team_a: str,
    rank_a: str,
    team_b: str,
    rank_b: str,
    timer_str: str,
    urgent: bool = False,
) -> Tuple[np.ndarray, int, int]:
    """
    Authentic Roblox PvP Arena Topbar HUD (~54px visual height, symmetric wings so
    the center countdown clock tile anchors dead-center at x=960!):
      - Left Team Plate: #00A2FF cyan accent strip + 3D red [rank_a] badge + TEAM A
      - Center #191B1D Clock Tile: 2.5px #FFFFFF/#4A4E54 UIStroke (turns bright #FF3B3B if urgent)
      - Right Team Plate: TEAM B + 3D gold [rank_b] badge + #FFB800 gold accent strip
    """
    ta = str(team_a).strip().upper()
    tb = str(team_b).strip().upper()
    ra = str(rank_a).strip().upper()
    rb = str(rank_b).strip().upper()
    ts = str(timer_str).strip()

    f_team = _font(FONT_BLACK, 14.5)
    f_rank = _font(FONT_BLACK, 13.5)
    f_time = _font(FONT_BLACK, 23.5)

    wa, _, _, _ = _measure(ta, f_team)
    wb, _, _, _ = _measure(tb, f_team)
    wra, _, _, _ = _measure(ra, f_rank)
    wrb, _, _, _ = _measure(rb, f_rank)
    wt, _, _, _ = _measure(ts, f_time)

    # Dimensions (~54px visual height, compact total width so crowns/hats stay 100% clear)
    clock_h = 48.0
    wing_h = 40.0
    lip_h = 4.0
    overlap = 8.0
    strip_w = 5.5
    badge_h = 24.0
    badge_a_w = max(25.0, math.ceil(wra + 12.0))
    badge_b_w = max(25.0, math.ceil(wrb + 12.0))

    clock_w = max(84.0, math.ceil(wt + 26.0))
    left_inner = strip_w + 10.0 + badge_a_w + 9.0 + math.ceil(wa) + 14.0 + overlap
    right_inner = overlap + 14.0 + math.ceil(wb) + 9.0 + badge_b_w + 10.0 + strip_w
    wing_w = math.ceil(max(left_inner, right_inner))

    hud_w = wing_w * 2 + clock_w - overlap * 2
    sp_x = 20.0
    sp_y = 16.0

    tot_w = _round4(hud_w + sp_x * 2)
    tot_h = _round4(clock_h + lip_h + sp_y * 2)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))

    cx = tot_w * 0.5
    clock_x0 = cx - clock_w * 0.5
    clock_x1 = cx + clock_w * 0.5
    clock_y0 = sp_y
    clock_y1 = clock_y0 + clock_h

    wing_y0 = clock_y0 + (clock_h - wing_h) * 0.5
    wing_y1 = wing_y0 + wing_h
    wing_cy = 0.5 * (wing_y0 + wing_y1)

    lx0 = clock_x0 + overlap - wing_w
    lx1 = clock_x0 + overlap
    rx0 = clock_x1 - overlap
    rx1 = clock_x1 - overlap + wing_w

    # 1. Left Team Plate (Team A — cyan team accent strip + red [F] rank tile)
    _draw_bevel_box(
        im,
        lx0,
        wing_y0,
        lx1,
        wing_y1,
        radius=10.0,
        fill=ROBLOX_PANEL,
        lip_color=ROBLOX_LIP_DARK,
        lip_h=lip_h,
        stroke_color=ROBLOX_STROKE,
        stroke_w=2.2,
        sheen_color=(255, 255, 255, 32),
        sheen_h=1.8,
        shadow=True,
        shadow_blur=7.5,
        shadow_alpha=120,
    )
    # Clipped #00A2FF cyan left accent strip
    l_mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(l_mask).rounded_rectangle(_rr(lx0 + 1.5, wing_y0 + 1.5, lx1 - 1.5, wing_y1 - 1.5), radius=int(round(8.5 * S)), fill=255)
    l_strip = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(l_strip)
    ld.rectangle(_rr(lx0, wing_y0, lx0 + strip_w + 1.5, wing_y1), fill=ROBLOX_BLUE)
    ld.rectangle(_rr(lx0 + strip_w + 1.5, wing_y0, lx0 + strip_w + 12.0, wing_y1), fill=(0, 162, 255, 26))
    l_clip = Image.new("RGBA", im.size, (0, 0, 0, 0))
    l_clip.paste(l_strip, (0, 0), l_mask)
    im.alpha_composite(l_clip)

    # Red 3D rank badge tile + Team A name (aligned near clock edge for clean rhythm)
    ba_x0 = lx0 + strip_w + 10.0
    ba_y0 = wing_cy - badge_h * 0.5 - 1.0
    _draw_bevel_box(
        im,
        ba_x0,
        ba_y0,
        ba_x0 + badge_a_w,
        ba_y0 + badge_h - 2.0,
        radius=6.0,
        fill=ROBLOX_RED,
        lip_color=ROBLOX_RED_LIP,
        lip_h=2.5,
        stroke_color=None,
        stroke_w=0.0,
        sheen_color=ROBLOX_RED_SHN,
        sheen_h=1.6,
        shadow=False,
    )
    _draw_text(
        im,
        ba_x0 + badge_a_w * 0.5,
        ba_y0 + (badge_h - 2.0) * 0.5,
        ra,
        f_rank,
        WHITE,
        align="center",
        shadow=(100, 12, 20, 210),
        shadow_dy=1.1,
        ref_baseline="A0",
    )
    _draw_text(
        im,
        0.5 * ((ba_x0 + badge_a_w) + clock_x0),
        wing_cy,
        ta,
        f_team,
        WHITE,
        align="center",
        shadow=SHADOW_TXT,
        shadow_dy=1.4,
        ref_baseline="A0",
    )

    # 2. Right Team Plate (Team B — gold team accent strip + gold [S] rank tile)
    _draw_bevel_box(
        im,
        rx0,
        wing_y0,
        rx1,
        wing_y1,
        radius=10.0,
        fill=ROBLOX_PANEL,
        lip_color=ROBLOX_LIP_DARK,
        lip_h=lip_h,
        stroke_color=ROBLOX_STROKE,
        stroke_w=2.2,
        sheen_color=(255, 255, 255, 32),
        sheen_h=1.8,
        shadow=True,
        shadow_blur=7.5,
        shadow_alpha=120,
    )
    # Clipped #FFB800 gold right accent strip
    r_mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(r_mask).rounded_rectangle(_rr(rx0 + 1.5, wing_y0 + 1.5, rx1 - 1.5, wing_y1 - 1.5), radius=int(round(8.5 * S)), fill=255)
    r_strip = Image.new("RGBA", im.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(r_strip)
    rd.rectangle(_rr(rx1 - strip_w - 1.5, wing_y0, rx1, wing_y1), fill=ROBLOX_GOLD)
    rd.rectangle(_rr(rx1 - strip_w - 12.0, wing_y0, rx1 - strip_w - 1.5, wing_y1), fill=(255, 184, 0, 28))
    r_clip = Image.new("RGBA", im.size, (0, 0, 0, 0))
    r_clip.paste(r_strip, (0, 0), r_mask)
    im.alpha_composite(r_clip)

    # Team B name (centered cleanly between clock and gold badge) + Gold 3D rank badge tile
    bb_x1 = rx1 - strip_w - 10.0
    bb_x0 = bb_x1 - badge_b_w
    bb_y0 = wing_cy - badge_h * 0.5 - 1.0
    _draw_text(
        im,
        0.5 * (clock_x1 + bb_x0),
        wing_cy,
        tb,
        f_team,
        WHITE,
        align="center",
        shadow=SHADOW_TXT,
        shadow_dy=1.4,
        ref_baseline="A0",
    )
    _draw_bevel_box(
        im,
        bb_x0,
        bb_y0,
        bb_x1,
        bb_y0 + badge_h - 2.0,
        radius=6.0,
        fill=ROBLOX_GOLD,
        lip_color=ROBLOX_GOLD_LIP,
        lip_h=2.5,
        stroke_color=None,
        stroke_w=0.0,
        sheen_color=ROBLOX_GOLD_SHN,
        sheen_h=1.8,
        shadow=False,
    )
    _draw_text(
        im,
        0.5 * (bb_x0 + bb_x1),
        bb_y0 + (badge_h - 2.0) * 0.5,
        rb,
        f_rank,
        (32, 20, 4, 255),
        align="center",
        shadow=(255, 236, 150, 140),
        shadow_dy=0.9,
        ref_baseline="A0",
    )

    # 3. Center #191B1D Roblox Clock Tile (overlapping wing edges for interlocking HUD feel)
    if urgent:
        _add_drop_shadow(im, clock_x0, clock_y0, clock_x1, clock_y1 + lip_h, 11.0, dy=0.0, blur=8.5, color=(255, 45, 55, 130))
        clk_fill = (34, 16, 19, 250)
        clk_lip = (138, 18, 26, 252)
        clk_stroke = ROBLOX_RED_URGENT
        clk_sheen = (255, 124, 132, 84)
        txt_col = (255, 86, 94, 255)
    else:
        clk_fill = ROBLOX_DARK_SOLID
        clk_lip = ROBLOX_LIP_DEEP
        clk_stroke = (232, 236, 242, 255)
        clk_sheen = (255, 255, 255, 52)
        txt_col = WHITE

    # Subtle outer steel ring for normal mode (#4A4E54 behind crisp bright white stroke)
    if not urgent:
        ring = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(ring).rounded_rectangle(
            _rr(clock_x0 - 1.5, clock_y0 - 1.5, clock_x1 + 1.5, clock_y1 + lip_h + 1.5),
            radius=int(round(12.0 * S)),
            outline=ROBLOX_STROKE_LT,
            width=max(2, int(round(2.0 * S))),
        )
        im.alpha_composite(ring)

    _draw_bevel_box(
        im,
        clock_x0,
        clock_y0,
        clock_x1,
        clock_y1,
        radius=11.0,
        fill=clk_fill,
        lip_color=clk_lip,
        lip_h=lip_h,
        stroke_color=clk_stroke,
        stroke_w=2.6,
        sheen_color=clk_sheen,
        sheen_h=2.0,
        shadow=True,
        shadow_blur=6.5,
        shadow_alpha=145,
    )
    _draw_text(
        im,
        cx,
        0.5 * (clock_y0 + clock_y1),
        ts,
        f_time,
        txt_col,
        align="center",
        shadow=(0, 0, 0, 230),
        shadow_dy=1.6,
        ref_baseline="00",
    )

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# WIDGET 4: ROBLOX TOPBAR ZONE DISCOVERY BANNER (replaces loc:...)
# ===========================================================================
def make_roblox_zone_banner(place: str, subtitle: str) -> Tuple[np.ndarray, int, int]:
    """
    Authentic Roblox Topbar Zone Discovery Pill:
      - #232527 (92% alpha), UICorner=10px, 2.5px #393B3D UIStroke, 4px dark 3D bottom lip
      - Left 40x40 colored 3D Roblox icon tile (gold crown for Coliseo, crimson/gold shield
        for Salón, warm teal cup for Cafetería)
      - Right stack: bold white `place` + colored compact Roblox zone tag
        (ZONA PVP · GRAN FINAL, HACE 5 DÍAS, ZONA SEGURA)
    """
    pl = str(place).strip()
    sub = str(subtitle).strip()
    pl_l = pl.lower()
    sub_l = sub.lower()

    if "coliseo" in pl_l or "arena" in pl_l or "final" in sub_l:
        archetype = "coliseo"
        tile_fill, tile_lip, tile_shn = ROBLOX_GOLD, ROBLOX_GOLD_LIP, ROBLOX_GOLD_SHN
        tag_fill = (58, 22, 26, 255)
        tag_stroke = ROBLOX_RED_BRIGHT
        tag_dot = (255, 88, 96, 255)
        tag_txt_col = (255, 220, 112, 255)
        if "zona" in sub_l:
            zone_tag = sub.upper()
        elif sub_l == "gran final" or not sub:
            zone_tag = "ZONA PVP · GRAN FINAL"
        else:
            zone_tag = f"ZONA PVP · {sub.upper()}"
    elif "salón" in pl_l or "salon" in pl_l or "gremio" in pl_l or "día" in sub_l or "dia" in sub_l:
        archetype = "salon"
        tile_fill, tile_lip, tile_shn = ROBLOX_RED, ROBLOX_RED_LIP, ROBLOX_RED_SHN
        tag_fill = (52, 36, 14, 255)
        tag_stroke = ROBLOX_GOLD
        tag_dot = ROBLOX_GOLD
        tag_txt_col = (255, 222, 110, 255)
        if "cinco" in sub_l and ("día" in sub_l or "dia" in sub_l):
            zone_tag = "HACE 5 DÍAS"
        elif "hace" in sub_l:
            zone_tag = sub.upper()
        else:
            zone_tag = sub.upper() if sub else "HACE 5 DÍAS"
    elif "cafeter" in pl_l or "puerto" in pl_l or "preparac" in sub_l or "segura" in sub_l:
        archetype = "cafe"
        tile_fill, tile_lip, tile_shn = ROBLOX_TEAL, ROBLOX_TEAL_LIP, ROBLOX_TEAL_SHN
        tag_fill = (14, 48, 38, 255)
        tag_stroke = (0, 200, 142, 255)
        tag_dot = (64, 242, 178, 255)
        tag_txt_col = (148, 255, 218, 255)
        if "preparac" in sub_l or not sub:
            zone_tag = "ZONA SEGURA"
        else:
            zone_tag = sub.upper()
    else:
        archetype = "default"
        tile_fill, tile_lip, tile_shn = ROBLOX_BLUE, ROBLOX_CYAN_LIP, ROBLOX_CYAN_SHN
        tag_fill = (16, 36, 56, 255)
        tag_stroke = ROBLOX_BLUE
        tag_dot = ROBLOX_CYAN
        tag_txt_col = (168, 232, 255, 255)
        zone_tag = sub.upper() if sub else "ZONA ACTIVA"

    f_place = _font(FONT_BLACK, 17.0)
    f_tag = _font(FONT_GEO, 11.5, variation="Bold")

    wp, _, _, _ = _measure(pl, f_place)
    wt, _, _, _ = _measure(zone_tag, f_tag)

    tile_sz = 40.0
    pad_l, pad_r, pad_y = 11.0, 16.0, 10.0
    gap = 12.0
    tag_h = 19.0
    tag_w = math.ceil(14.0 + wt + 10.0)
    right_w = max(math.ceil(wp) + 2, tag_w)

    card_w = _round4(pad_l + tile_sz + gap + right_w + pad_r)
    card_h = _round4(pad_y * 2 + max(tile_sz, 42.0))
    lip_h = 4.0
    sp = 20.0

    tot_w = _round4(card_w + sp * 2)
    tot_h = _round4(card_h + lip_h + sp * 2)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    x0, y0 = sp, sp
    x1, y1 = x0 + card_w, y0 + card_h

    # Outer Roblox zone pill frame
    _draw_bevel_box(
        im,
        x0,
        y0,
        x1,
        y1,
        radius=10.0,
        fill=ROBLOX_PANEL_92,
        lip_color=ROBLOX_LIP_DARK,
        lip_h=lip_h,
        stroke_color=ROBLOX_STROKE,
        stroke_w=2.5,
        sheen_color=(255, 255, 255, 34),
        sheen_h=2.0,
        shadow=True,
        shadow_blur=8.0,
        shadow_alpha=128,
    )

    # Left 40x40 colored 3D Roblox icon tile
    tx0 = x0 + pad_l
    ty0 = y0 + (card_h - tile_sz - 2.0) * 0.5
    tile_face_h = tile_sz - 2.5
    _draw_bevel_box(
        im,
        tx0,
        ty0,
        tx0 + tile_sz,
        ty0 + tile_face_h,
        radius=8.0,
        fill=tile_fill,
        lip_color=tile_lip,
        lip_h=3.0,
        stroke_color=None,
        stroke_w=0.0,
        sheen_color=tile_shn,
        sheen_h=2.0,
        shadow=False,
    )
    icx = tx0 + tile_sz * 0.5
    icy = ty0 + tile_face_h * 0.5
    if archetype == "coliseo":
        _icon_zone_crown(im, icx, icy, size=23.0)
    elif archetype == "salon":
        _icon_zone_shield(im, icx, icy, size=23.0)
    elif archetype == "cafe":
        _icon_zone_cup(im, icx, icy, size=23.0)
    else:
        _icon_zone_pin(im, icx, icy, size=22.0)

    # Right stack: bold white place + compact colored Roblox zone tag pill (clear descender spacing!)
    rx = tx0 + tile_sz + gap
    _draw_text(im, rx, y0 + 18.5, pl, f_place, WHITE, shadow=SHADOW_TXT, shadow_dy=1.5, ref_baseline="H0")

    tag_y0 = y0 + 35.5
    _draw_bevel_box(
        im,
        rx,
        tag_y0,
        rx + tag_w,
        tag_y0 + tag_h,
        radius=5.0,
        fill=tag_fill,
        lip_color=None,
        lip_h=0.0,
        stroke_color=tag_stroke,
        stroke_w=1.5,
        sheen_color=None,
        sheen_h=0.0,
        shadow=False,
    )
    # Crisp colored indicator dot inside zone tag
    dot_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dcx, dcy = rx + 8.0, tag_y0 + tag_h * 0.5
    ImageDraw.Draw(dot_layer).ellipse(_rr(dcx - 2.6, dcy - 2.6, dcx + 2.6, dcy + 2.6), fill=tag_dot)
    im.alpha_composite(dot_layer)

    _draw_text(
        im,
        rx + 14.5,
        dcy,
        zone_tag,
        f_tag,
        tag_txt_col,
        shadow=(0, 0, 0, 180),
        shadow_dy=0.9,
        ref_baseline="A0",
    )

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# WIDGET 5: ROBLOX PROXIMITY PROMPT (all 5 macro insert kinds!)
# ===========================================================================
def make_roblox_proximity_prompt(shot_kind: str, callout_text: str) -> Tuple[np.ndarray, int, int]:
    """
    Authentic Roblox ProximityPrompt Frame for all 5 macro insert shots:
      - "insert_gomita_palm"     -> [E] Gomita           [ 150g ] (emerald)
      - "insert_rank_wheel"      -> [E] Rango F          [ < 500g ] (red)
      - "insert_gomita_table"    -> [E] Muro Comprimido  [ 150g ] (emerald)
      - "insert_crimson_crystal" -> [E] Cristal Solar    [ 180g ] (ruby-gold)
      - "insert_swap_hands"      -> [Q] Intercambio      [ 180g ⇄ 150g ] (electric cyan, vector arrows!)
    """
    sk = str(shot_kind).strip().lower()
    raw = str(callout_text or "").strip()

    key_char = "E"
    is_swap_pill = False
    pill_stroke: Optional[Tuple[int, int, int, int]] = None
    pill_stroke_w = 0.0
    pill_txt_col = WHITE

    if sk == "insert_gomita_palm":
        item_name = "Gomita"
        pill_text = "150g"
        pill_fill, pill_lip, pill_shn = ROBLOX_GREEN, ROBLOX_GREEN_LIP, ROBLOX_GREEN_SHN
    elif sk == "insert_rank_wheel":
        item_name = "Rango F"
        pill_text = "< 500g"
        pill_fill, pill_lip, pill_shn = ROBLOX_RED, ROBLOX_RED_LIP, ROBLOX_RED_SHN
    elif sk == "insert_gomita_table":
        item_name = "Muro Comprimido"
        pill_text = "150g"
        pill_fill, pill_lip, pill_shn = ROBLOX_GREEN, ROBLOX_GREEN_LIP, ROBLOX_GREEN_SHN
    elif sk == "insert_crimson_crystal":
        item_name = "Cristal Solar"
        pill_text = "180g"
        pill_fill = (198, 28, 48, 255)      # rich ruby
        pill_lip = (122, 16, 28, 255)
        pill_shn = (255, 178, 128, 190)
        pill_stroke = ROBLOX_GOLD           # gleaming gold rim -> ruby-gold!
        pill_stroke_w = 2.0
        pill_txt_col = (255, 244, 196, 255)
    elif sk == "insert_swap_hands":
        key_char = "Q"
        item_name = "Intercambio"
        is_swap_pill = True
        pill_text = "180g|150g"
        pill_fill = (0, 168, 232, 255)      # electric cyan
        pill_lip = ROBLOX_CYAN_LIP
        pill_shn = ROBLOX_CYAN_SHN
        pill_stroke = (146, 236, 255, 195)
        pill_stroke_w = 1.4
    else:
        # Clean fallback parsing for arbitrary custom macro callouts
        if "·" in raw:
            lhs, rhs = [p.strip() for p in raw.split("·", 1)]
            item_name = lhs or "Objeto"
            pill_text = rhs.replace(" g", "g") or "150g"
        else:
            item_name = raw or "Inspeccionar"
            pill_text = "ACTIVO"
        pill_fill, pill_lip, pill_shn = ROBLOX_BLUE, ROBLOX_CYAN_LIP, ROBLOX_CYAN_SHN

    f_key = _font(FONT_BLACK, 19.0)
    f_name = _font(FONT_BLACK, 16.5)
    f_pill = _font(FONT_BLACK, 14.0)

    wn, _, _, _ = _measure(item_name, f_name)

    if is_swap_pill:
        left_val, right_val = pill_text.split("|", 1)
        wl, _, _, _ = _measure(left_val, f_pill)
        wr, _, _, _ = _measure(right_val, f_pill)
        swap_icon_w = 19.0
        swap_gap = 6.0
        pill_w = math.ceil(12.0 + wl + swap_gap + swap_icon_w + swap_gap + wr + 12.0)
    else:
        wp, _, _, _ = _measure(pill_text, f_pill)
        pill_w = math.ceil(wp + 22.0)

    key_sz = 38.0
    pad_l, pad_r, pad_y = 10.0, 13.0, 9.0
    gap_kn = 12.0
    gap_np = 11.0
    pill_h = 28.0
    lip_h = 4.0
    sp = 20.0

    frame_w = _round4(pad_l + key_sz + gap_kn + math.ceil(wn) + gap_np + pill_w + pad_r)
    frame_h = _round4(key_sz + pad_y * 2)

    tot_w = _round4(frame_w + sp * 2)
    tot_h = _round4(frame_h + lip_h + sp * 2)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    x0, y0 = sp, sp
    x1, y1 = x0 + frame_w, y0 + frame_h
    cy = 0.5 * (y0 + y1)

    # 1. Outer #191B1D (92% alpha) Roblox ProximityPrompt frame
    _draw_bevel_box(
        im,
        x0,
        y0,
        x1,
        y1,
        radius=10.0,
        fill=ROBLOX_DARK,
        lip_color=ROBLOX_LIP_DEEP,
        lip_h=lip_h,
        stroke_color=ROBLOX_STROKE,
        stroke_w=2.5,
        sheen_color=(255, 255, 255, 32),
        sheen_h=1.8,
        shadow=True,
        shadow_blur=8.0,
        shadow_alpha=132,
    )

    # 2. Left 38x38 Tactile 3D Keycap Box ([E] or [Q])
    kx0 = x0 + pad_l
    ky0 = y0 + pad_y
    key_lip = 4.0
    key_face_h = key_sz - key_lip
    # Subtle recessed key socket outline behind keycap
    sock = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sock).rounded_rectangle(
        _rr(kx0 - 1.5, ky0 - 1.5, kx0 + key_sz + 1.5, ky0 + key_sz + 1.5),
        radius=int(round(8.5 * S)),
        fill=(10, 11, 13, 220),
    )
    im.alpha_composite(sock)

    _draw_bevel_box(
        im,
        kx0,
        ky0,
        kx0 + key_sz,
        ky0 + key_face_h,
        radius=7.5,
        fill=(244, 247, 252, 255),      # crisp tactile light-slate/white keycap top
        lip_color=(134, 144, 160, 255), # high-contrast darker 4px 3D keycap base
        lip_h=key_lip,
        stroke_color=(212, 218, 228, 255),
        stroke_w=1.2,
        sheen_color=WHITE,
        sheen_h=2.0,
        shadow=False,
    )
    _draw_text(
        im,
        kx0 + key_sz * 0.5,
        ky0 + key_face_h * 0.5,
        key_char,
        f_key,
        INK_DARK,
        align="center",
        shadow=(255, 255, 255, 190),
        shadow_dy=1.0,
        ref_baseline="E",
    )

    # 3. Bold white item name
    nx = kx0 + key_sz + gap_kn
    _draw_text(im, nx, cy, item_name, f_name, WHITE, shadow=SHADOW_TXT, shadow_dy=1.4, ref_baseline="H0")

    # 4. Right 3D-beveled colored Roblox weight pill
    px0 = nx + math.ceil(wn) + gap_np
    p_lip = 3.0
    p_face_h = pill_h - p_lip
    py0 = cy - pill_h * 0.5
    p_cy = py0 + p_face_h * 0.5

    _draw_bevel_box(
        im,
        px0,
        py0,
        px0 + pill_w,
        py0 + p_face_h,
        radius=7.0,
        fill=pill_fill,
        lip_color=pill_lip,
        lip_h=p_lip,
        stroke_color=pill_stroke,
        stroke_w=pill_stroke_w,
        sheen_color=pill_shn,
        sheen_h=1.8,
        shadow=False,
    )

    if is_swap_pill:
        left_val, right_val = pill_text.split("|", 1)
        wl, _, _, _ = _measure(left_val, f_pill)
        x_l = px0 + 12.0
        _draw_text(im, x_l, p_cy, left_val, f_pill, WHITE, shadow=(0, 72, 112, 215), shadow_dy=1.2, ref_baseline="0")
        icx = x_l + wl + 6.0 + 9.5
        _icon_double_swap_inline(im, icx, p_cy, w=17.5, h=12.5, fill=WHITE, shadow=(0, 72, 112, 215))
        x_r = icx + 9.5 + 6.0
        _draw_text(im, x_r, p_cy, right_val, f_pill, WHITE, shadow=(0, 72, 112, 215), shadow_dy=1.2, ref_baseline="0")
    else:
        _draw_text(
            im,
            px0 + pill_w * 0.5,
            p_cy,
            pill_text,
            f_pill,
            pill_txt_col,
            align="center",
            shadow=(0, 0, 0, 175),
            shadow_dy=1.2,
            ref_baseline="0",
        )

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# WIDGET 6: ICONIC ROBLOX 3D BEVELED GREEN SUBSCRIBE BUTTON (B012)
# ===========================================================================
def make_roblox_subscribe_button(label: str = "SUSCRÍBETE") -> Tuple[np.ndarray, int, int]:
    """
    Iconic Roblox 3D Beveled Green Action Button:
      - #00B06F bright Roblox green fill
      - #007A4D 5px solid 3D bottom bevel lip
      - 2px #2ECC71 inner top bevel sheen, UICorner=10px
      - Crisp white vector bell icon + bold white label with subtle crisp drop shadow
    """
    txt = str(label).strip().upper() or "SUSCRÍBETE"
    f_lbl = _font(FONT_BLACK, 20.5)
    wl, _, _, _ = _measure(txt, f_lbl)

    pad_x = 22.0
    icon_w = 22.0
    gap = 11.0
    face_h = 46.0
    lip_h = 5.0
    sp = 20.0

    btn_w = _round4(pad_x + icon_w + gap + math.ceil(wl) + pad_x)
    tot_w = _round4(btn_w + sp * 2)
    tot_h = _round4(face_h + lip_h + sp * 2)

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    x0, y0 = sp, sp
    x1, y1 = x0 + btn_w, y0 + face_h

    # Subtle green-tinted ambient drop shadow + crisp dark edge contour so button pops on ANY sky
    _add_drop_shadow(im, x0, y0, x1, y1 + lip_h, 10.0, dy=4.5, blur=9.0, color=(0, 28, 16, 138))

    # Crisp dark green casing around full 3D button silhouette
    casing = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(casing).rounded_rectangle(
        _rr(x0 - 1.4, y0 - 1.4, x1 + 1.4, y1 + lip_h + 1.4),
        radius=int(round(11.2 * S)),
        fill=(0, 74, 46, 245),
    )
    im.alpha_composite(casing)

    # Solid 5px #007A4D 3D bottom bevel lip + #00B06F face + 2px #2ECC71 inner top sheen
    _draw_bevel_box(
        im,
        x0,
        y0,
        x1,
        y1,
        radius=10.0,
        fill=ROBLOX_GREEN,
        lip_color=ROBLOX_GREEN_LIP,
        lip_h=lip_h,
        stroke_color=None,
        stroke_w=0.0,
        sheen_color=ROBLOX_GREEN_SHN,
        sheen_h=2.5,
        shadow=False,
    )

    # Crisp lower inner shade edge right above the 3D lip
    shade_mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(shade_mask).rounded_rectangle(_rr(x0, y0, x1, y1), radius=int(round(10.0 * S)), fill=255)
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(shade).rectangle(_rr(x0, y1 - 2.2, x1, y1), fill=(0, 146, 90, 200))
    sh_clip = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh_clip.paste(shade, (0, 0), shade_mask)
    im.alpha_composite(sh_clip)

    cy = 0.5 * (y0 + y1)
    icx = x0 + pad_x + icon_w * 0.5
    _icon_subscribe_bell(im, icx, cy, size=21.5, shadow_col=(0, 94, 58, 225))
    _draw_text(
        im,
        x0 + pad_x + icon_w + gap,
        cy,
        txt,
        f_lbl,
        WHITE,
        shadow=(0, 90, 56, 230),
        shadow_dy=1.8,
        ref_baseline="A0",
    )

    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 7. 1920x1080 WARM BLURRED ROBLOX-SKY QA INSPECTION SHOWCASE SHEET
# ===========================================================================
def _make_roblox_sky_backdrop(w: int = 1920, h: int = 1080) -> Image.Image:
    """Create a warm golden-hour Roblox Coliseo sky + soft clouds + arena silhouette backdrop."""
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # Rich Roblox sunset-azure gradient (bright azure zenith -> warm peach-gold horizon -> muted stone arena below)
    top_rgb = np.array([72.0, 146.0, 218.0], dtype=np.float32)
    mid_rgb = np.array([248.0, 184.0, 118.0], dtype=np.float32)
    low_rgb = np.array([116.0, 92.0, 88.0], dtype=np.float32)

    u1 = np.clip(yy / 0.62, 0.0, 1.0)[:, :, None]
    u2 = np.clip((yy - 0.62) / 0.38, 0.0, 1.0)[:, :, None]
    sky = top_rgb * (1.0 - u1) + mid_rgb * u1
    bg = sky * (1.0 - u2) + low_rgb * u2

    # Warm sun glow on upper-right horizon
    sun_d2 = ((xx - 0.72) * 1.6) ** 2 + (yy - 0.44) ** 2
    sun = np.exp(-sun_d2 * 9.0)[:, :, None]
    bg = np.clip(bg + sun * np.array([86.0, 58.0, 24.0], dtype=np.float32), 0.0, 255.0)

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = bg.astype(np.uint8)
    rgba[:, :, 3] = 255
    im = Image.fromarray(rgba, mode="RGBA")

    # Soft fluffy Roblox cloud puffs + distant warm Coliseo silhouettes before blur
    deco = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    clouds = [
        (260, 190, 220, 65), (410, 175, 170, 55), (1420, 210, 260, 72),
        (1620, 235, 190, 58), (890, 310, 280, 74), (1120, 330, 200, 54),
        (220, 480, 250, 68), (1560, 520, 240, 62),
    ]
    for cx, cy, rx, ry in clouds:
        dd.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 240, 216, 120))
    # Distant blurred arena colonnade arches along lower third
    dd.rectangle((0, 740, w, h), fill=(76, 60, 58, 170))
    for ax in range(40, w, 175):
        dd.rounded_rectangle((ax, 660, ax + 115, 790), radius=52, fill=(138, 102, 82, 125))
    im.alpha_composite(deco.filter(ImageFilter.GaussianBlur(radius=26)))
    return im


def export_roblox_ui_qa_sheet(out_path: str) -> Image.Image:
    """
    Render ALL 6 Roblox UI widgets (including 3 cooldown progress states on the Admin
    Patch Modal, normal + urgent PvP topbars, all 3 Zone Banners, both Hotbar Inspects,
    all 5 ProximityPrompts, and the 3D Green Subscribe Button) onto a warm blurred
    Roblox-sky 1920x1080 showcase sheet and save to `out_path`.
    """
    sheet = _make_roblox_sky_backdrop(1920, 1080)
    f_sec = ImageFont.truetype(FONT_BLACK if os.path.exists(FONT_BLACK) else FONT_FALLBACK, 18)
    f_hdr = ImageFont.truetype(FONT_BLACK if os.path.exists(FONT_BLACK) else FONT_FALLBACK, 24)

    def paste_widget(widget_tuple: Tuple[np.ndarray, int, int], x: int, y: int) -> Tuple[int, int]:
        arr, pw, ph = widget_tuple
        w_im = Image.fromarray(arr, mode="RGBA")
        sheet.alpha_composite(w_im, (x, y))
        return pw, ph

    def draw_label(x: int, y: int, text: str, font: ImageFont.FreeTypeFont = f_sec) -> None:
        layer = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 195))
        d.text((x, y), text, font=font, fill=(255, 250, 236, 245))
        sheet.alpha_composite(layer)

    # Title strip top-left
    draw_label(48, 22, "ROBLOX UI V8 · AUTHENTIC STARTERGUI / COREGUI QA SHOWCASE (1:1 1080p)", f_hdr)

    # 1. PvP Arena Topbar HUDs (Top Row — Normal & Urgent side-by-side)
    draw_label(48, 72, "1. PVP ARENA TOPBAR HUD (NORMAL & URGENT)")
    pvp_norm = make_roblox_pvp_topbar("LOS SOBRAS", "F", "LEGIÓN DORADA", "S", "0:15", urgent=False)
    pvp_urg = make_roblox_pvp_topbar("LOS SOBRAS", "F", "LEGIÓN DORADA", "S", "0:05", urgent=True)
    pw_n, _ = paste_widget(pvp_norm, 32, 94)
    paste_widget(pvp_urg, 32 + pw_n + 24, 94)

    # 2. Left Column: All 3 Zone Discovery Banners + Both Equipped Hotbar Inspects + Subscribe Button
    draw_label(48, 210, "2. ZONE DISCOVERY BANNERS (ALL 3 LOCATIONS)")
    y_cur = 232
    for pl, sub in (
        ("Coliseo Celestial", "Gran final"),
        ("Salón de gremios", "Cinco días antes"),
        ("Cafetería del puerto", "Preparación"),
    ):
        _, ph = paste_widget(make_roblox_zone_banner(pl, sub), 32, y_cur)
        y_cur += ph - 16

    draw_label(48, 560, "3. EQUIPPED BACKPACK HOTBAR SLOT + TOOLTIP INSPECT")
    y_hb = 582
    for kind in ("ability", "item"):
        _, ph = paste_widget(make_roblox_hotbar_inspect(kind), 32, y_hb)
        y_hb += ph - 8

    draw_label(48, 868, "4. ICONIC 3D ROBLOX GREEN ACTION CTA BUTTON")
    paste_widget(make_roblox_subscribe_button("SUSCRÍBETE"), 32, 894)

    # 3. Right Column: Admin Patch Nerf Modals (progress=1.0, 0.5, 0.15) + All 5 ProximityPrompts
    col_r_x = 1020
    draw_label(col_r_x + 16, 210, "5. ADMIN PATCH NERF MODAL (COOLDOWN 100% / 50% / 15%)")
    y_pm = 230
    for prog in (1.0, 0.5, 0.15):
        _, ph = paste_widget(make_roblox_patch_nerf_modal(progress=prog), col_r_x, y_pm)
        y_pm += ph - 22

    draw_label(col_r_x + 16, 704, "6. ROBLOX PROXIMITY PROMPTS (ALL 5 MACRO INSERTS)")
    y_pp = 724
    prompts = [
        ("insert_gomita_palm", "Gomita · 150 g"),
        ("insert_rank_wheel", "Rango F · Máx. 500 g"),
        ("insert_gomita_table", "Muro comprimido · 150 g"),
        ("insert_crimson_crystal", "Cristal solar · 180 g"),
        ("insert_swap_hands", "180 g ⇄ 150 g"),
    ]
    # Lay out cleanly in 2 compact rows/columns on bottom right so all 5 have zero overlap!
    col_r2_x = 1445
    y_pp_left = y_pp
    y_pp_right = y_pp
    for idx, (sk, ctxt) in enumerate(prompts):
        w_t = make_roblox_proximity_prompt(sk, ctxt)
        if idx < 3:
            _, ph = paste_widget(w_t, col_r_x, y_pp_left)
            y_pp_left += ph - 12
        else:
            _, ph = paste_widget(w_t, col_r2_x, y_pp_right)
            y_pp_right += ph - 12

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.convert("RGB").save(out_path, "PNG", optimize=True)
    return sheet
