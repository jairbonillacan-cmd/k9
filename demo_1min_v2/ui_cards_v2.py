"""
Zero-Slop Editorial UI & Motion-Graphics Card Generator for demo_1min_v2.
Strict `unslop` craft principles:
  - 3x supersampling -> LANCZOS downsample to exact 1080p logical pixel dimensions.
  - Every function returns `(rgba_ndarray, pixel_w, pixel_h)` so OpenGL maps 1:1 pixels
    to NDC (`half_w = pixel_w / 1920.0`, `half_h = pixel_h / 1080.0`) with ZERO stretching!
  - Neutral graphite translucent surfaces (`rgba(14, 16, 22, 0.84)`) + 1px white hairlines (12% alpha)
    + soft neutral ambient shadows.
  - ZERO neon colored borders, ZERO Arial Black inside UI, ZERO ALL-CAPS tracked walls,
    ZERO exclamation marks in UI copy, ZERO cramped edges (all widths computed dynamically via textbbox!).
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIR = r"C:\Windows\Fonts"
FONT_REG  = os.path.join(FONT_DIR, "segoeui.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "segoeuib.ttf")
FONT_MONO = os.path.join(FONT_DIR, "consolab.ttf")
FONT_DISP = os.path.join(FONT_DIR, "bahnschrift.ttf")

# Neutral graphite palette tokens (quiet chrome, one restrained accent!)
BG_CARD     = (15, 17, 23, 220)
HAIRLINE    = (255, 255, 255, 34)
DIVIDER     = (255, 255, 255, 28)
TXT_PRIMARY = (244, 246, 250, 255)
TXT_SECOND  = (166, 174, 190, 255)
TXT_MUTED   = (118, 126, 142, 255)

ACCENT_AMBER   = (232, 178, 72, 255)
ACCENT_CRIMSON = (204, 62, 74, 255)
ACCENT_EMERALD = (46, 160, 106, 255)
ACCENT_CORAL   = (238, 102, 102, 255)

S = 3  # 3x supersampling factor for razor-crisp subpixel typography & hairline borders!


def _f(path: str, px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, int(round(px * S)))


def _measure(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont):
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    return (r - l) / S, (b - t) / S, l / S, t / S


def _round4(v: float) -> int:
    return int(math.ceil(v / 4.0) * 4)


def _new_card_canvas(card_w: int, card_h: int, radius: int = 14, shadow_pad: int = 24):
    """Create a 3x canvas with a clean dark graphite card, soft neutral shadow & 1px hairline."""
    tot_w = card_w + shadow_pad * 2
    tot_h = card_h + shadow_pad * 2
    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))

    # Soft neutral ambient drop shadow
    sh = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    x0, y0 = shadow_pad * S, (shadow_pad + 5) * S
    x1, y1 = (shadow_pad + card_w) * S, (shadow_pad + card_h + 5) * S
    sd.rounded_rectangle((x0, y0, x1, y1), radius=radius * S, fill=(0, 0, 0, 96))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=11 * S))
    im.alpha_composite(sh)

    # Matte graphite card surface + subtle 1px hairline border
    d = ImageDraw.Draw(im)
    cx0, cy0 = shadow_pad * S, shadow_pad * S
    cx1, cy1 = (shadow_pad + card_w) * S, (shadow_pad + card_h) * S
    d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=radius * S, fill=BG_CARD, outline=HAIRLINE, width=max(2, int(round(1.2 * S))))
    return im, d, shadow_pad, tot_w, tot_h


def _finish(im: Image.Image, tot_w: int, tot_h: int):
    small = im.resize((tot_w, tot_h), Image.Resampling.LANCZOS)
    return np.array(small, dtype=np.uint8), tot_w, tot_h


# ===========================================================================
# 1. FLOATING EDITORIAL LOCATION TITLE (NO BOX, NO YELLOW BORDER!)
# ===========================================================================
def make_location_title(place: str, subtitle: str):
    """Clean borderless editorial location graphic: 3px accent bar + crisp two-line typography."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_title = _f(FONT_BOLD, 25)
    f_sub = _f(FONT_REG, 16)
    tw, th, _, _ = _measure(tmp, place, f_title)
    sw, sh, _, _ = _measure(tmp, subtitle, f_sub)

    pad_x, pad_y = 24, 18
    bar_w, gap = 4, 14
    content_w = _round4(bar_w + gap + max(tw, sw) + 12)
    content_h = _round4(th + 6 + sh + 8)
    tot_w = content_w + pad_x * 2
    tot_h = content_h + pad_y * 2

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    # Invisible feathered soft text scrim (no visible box edges, pure legibility!)
    scrim = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    sd.rounded_rectangle(
        ((pad_x - 8) * S, (pad_y - 4) * S, (pad_x + content_w + 4) * S, (pad_y + content_h + 4) * S),
        radius=16 * S, fill=(10, 12, 18, 125),
    )
    scrim = scrim.filter(ImageFilter.GaussianBlur(radius=14 * S))
    im.alpha_composite(scrim)

    d = ImageDraw.Draw(im)
    # Crisp 3px vertical warm-amber bar
    bx0 = pad_x * S
    by0 = (pad_y + 3) * S
    by1 = (pad_y + content_h - 3) * S
    d.rounded_rectangle((bx0, by0, bx0 + bar_w * S, by1), radius=2 * S, fill=ACCENT_AMBER)

    tx = (pad_x + bar_w + gap) * S
    ty1 = pad_y * S
    ty2 = (pad_y + int(round(th)) + 8) * S
    # Subtle soft drop shadow behind text + crisp primary & secondary lines
    d.text((tx, ty1 + 2 * S), place, font=f_title, fill=(0, 0, 0, 140))
    d.text((tx, ty1), place, font=f_title, fill=TXT_PRIMARY)
    d.text((tx, ty2 + 2 * S), subtitle, font=f_sub, fill=(0, 0, 0, 130))
    d.text((tx, ty2), subtitle, font=f_sub, fill=(208, 214, 226, 245))
    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 2. COMPACT MATCHUP SCOREBOARD PILL (REPLACES UGLY NEON 'VS' BANNER!)
# ===========================================================================
def make_matchup_pill(team_a: str, rank_a: str, team_b: str, rank_b: str, timer_str: str, urgent: bool = False):
    """Quiet compact broadcast scoreboard pill (~48px tall) with tabular timer & hairline divider."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_team = _f(FONT_BOLD, 18)
    f_meta = _f(FONT_MONO, 14)
    f_vs   = _f(FONT_REG, 15)
    f_time = _f(FONT_MONO, 19)

    wa, _, _, _ = _measure(tmp, team_a, f_team)
    wra, _, _, _ = _measure(tmp, rank_a, f_meta)
    wvs, _, _, _ = _measure(tmp, "vs", f_vs)
    wb, _, _, _ = _measure(tmp, team_b, f_team)
    wrb, _, _, _ = _measure(tmp, rank_b, f_meta)
    wt, _, _, _ = _measure(tmp, timer_str, f_time)

    px = 20
    g_sm, g_md = 8, 16
    card_h = 48
    card_w = _round4(px + 8 + g_sm + wa + g_sm + wra + g_md + wvs + g_md + 8 + g_sm + wb + g_sm + wrb + g_md + 1 + g_md + wt + px)

    im, d, sp, tot_w, tot_h = _new_card_canvas(card_w, card_h, radius=12, shadow_pad=20)
    cy = (sp + card_h * 0.5) * S
    x = sp + px

    # Team A muted status dot + name + muted rank
    d.ellipse(((x) * S, cy - 4 * S, (x + 8) * S, cy + 4 * S), fill=(88, 198, 214, 255))
    x += 8 + g_sm
    d.text((x * S, cy), team_a, font=f_team, fill=TXT_PRIMARY, anchor="lm")
    x += wa + g_sm
    d.text((x * S, cy + 1 * S), rank_a, font=f_meta, fill=TXT_MUTED, anchor="lm")
    x += wra + g_md

    # Quiet 'vs'
    d.text((x * S, cy), "vs", font=f_vs, fill=TXT_MUTED, anchor="lm")
    x += wvs + g_md

    # Team B muted warm-gold dot + name + muted rank
    d.ellipse(((x) * S, cy - 4 * S, (x + 8) * S, cy + 4 * S), fill=ACCENT_AMBER)
    x += 8 + g_sm
    d.text((x * S, cy), team_b, font=f_team, fill=TXT_PRIMARY, anchor="lm")
    x += wb + g_sm
    d.text((x * S, cy + 1 * S), rank_b, font=f_meta, fill=TXT_MUTED, anchor="lm")
    x += wrb + g_md

    # 1px vertical hairline divider
    d.line([(x * S, (sp + 12) * S), (x * S, (sp + card_h - 12) * S)], fill=DIVIDER, width=max(2, int(round(1.2 * S))))
    x += 1 + g_md

    # Crisp tabular countdown clock
    t_col = ACCENT_CORAL if urgent else TXT_PRIMARY
    d.text((x * S, cy), timer_str, font=f_time, fill=t_col, anchor="lm")
    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 3. COMPACT ROBLOX INSPECT CARD (ABILITY / ITEM — DYNAMIC BBOX SIZING!)
# ===========================================================================
def make_inspect_card(kind: str, title: str, meta_text: str, badge_char: str = "F"):
    """
    Quiet dark graphite card (R=14px) with a single nested inner badge (R=8px) on the left
    and cleanly padded sentence-case typography on the right. Zero border overflow possible!
    """
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_title = _f(FONT_BOLD, 20)
    f_meta  = _f(FONT_REG, 15)
    f_badge = _f(FONT_BOLD, 22)

    tw, th, _, _ = _measure(tmp, title, f_title)
    mw, mh, _, _ = _measure(tmp, meta_text, f_meta)

    pad_l, pad_r, pad_y = 16, 24, 14
    tile_sz = 42
    gap = 16
    text_col_w = max(tw, mw)
    card_w = _round4(pad_l + tile_sz + gap + text_col_w + pad_r)
    card_h = _round4(max(tile_sz, th + 6 + mh) + pad_y * 2)

    im, d, sp, tot_w, tot_h = _new_card_canvas(card_w, card_h, radius=14, shadow_pad=22)

    # Left nested icon/rank tile (nested radius: 14 - 6 = 8px!)
    tx0 = (sp + pad_l) * S
    ty0 = (sp + (card_h - tile_sz) * 0.5) * S
    tx1 = tx0 + tile_sz * S
    ty1 = ty0 + tile_sz * S
    tcx, tcy = (tx0 + tx1) * 0.5, (ty0 + ty1) * 0.5

    if kind == "ability":
        d.rounded_rectangle((tx0, ty0, tx1, ty1), radius=8 * S, fill=ACCENT_CRIMSON)
        d.text((tcx, tcy), badge_char, font=f_badge, fill=TXT_PRIMARY, anchor="mm")
    else:
        # Clean minimal monochrome line-art bounce/orb icon inside muted emerald tile (zero cartoon blob!)
        d.rounded_rectangle((tx0, ty0, tx1, ty1), radius=8 * S, fill=ACCENT_EMERALD)
        r = 10 * S
        sw = max(3, int(round(2.0 * S)))
        d.ellipse((tcx - r, tcy - r - 2 * S, tcx + r, tcy + r - 2 * S), outline=TXT_PRIMARY, width=sw)
        # Subtle clean bounce arc underneath
        d.arc((tcx - 12 * S, tcy + 6 * S, tcx + 12 * S, tcy + 16 * S), 195, 345, fill=(220, 246, 234, 220), width=sw)

    # Right column cleanly aligned on vertical midline
    rx = (sp + pad_l + tile_sz + gap) * S
    top_block = (sp + (card_h - (th + 6 + mh)) * 0.5 - 2) * S
    d.text((rx, top_block), title, font=f_title, fill=TXT_PRIMARY)
    d.text((rx, top_block + (th + 7) * S), meta_text, font=f_meta, fill=TXT_SECOND)
    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 4. CLEAN SERVER PATCH TOAST (REPLACES MCDONALD'S RED/YELLOW 'BANEADA!' BOX)
# ===========================================================================
def make_server_patch_toast(header: str, body: str):
    """Sleek Roblox Admin / Patch notification toast with 3px crimson accent bar & crisp hierarchy."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_hdr  = _f(FONT_REG, 14)
    f_body = _f(FONT_BOLD, 19)

    hw, hh, _, _ = _measure(tmp, header, f_hdr)
    bw, bh, _, _ = _measure(tmp, body, f_body)

    pad_l, pad_r, pad_y = 20, 26, 14
    bar_w, gap = 4, 14
    card_w = _round4(pad_l + bar_w + gap + max(hw, bw) + pad_r)
    card_h = _round4(hh + 6 + bh + pad_y * 2)

    im, d, sp, tot_w, tot_h = _new_card_canvas(card_w, card_h, radius=12, shadow_pad=22)
    bx0 = (sp + pad_l) * S
    by0 = (sp + pad_y + 1) * S
    by1 = (sp + card_h - pad_y - 1) * S
    d.rounded_rectangle((bx0, by0, bx0 + bar_w * S, by1), radius=2 * S, fill=ACCENT_CRIMSON)

    rx = (sp + pad_l + bar_w + gap) * S
    ty = (sp + pad_y - 1) * S
    d.text((rx, ty), header, font=f_hdr, fill=TXT_SECOND)
    d.text((rx, ty + (hh + 6) * S), body, font=f_body, fill=TXT_PRIMARY)
    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 5. QUIET MODERN CTA PILL (OFF-WHITE PRIMARY BUTTON WITH LINE BELL ICON)
# ===========================================================================
def make_clean_cta_pill(label: str = "Suscríbete"):
    """Refined dark-theme primary pill (`unslop` rule: crisp off-white fill, dark ink, 1.5px line icon)."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_lbl = _f(FONT_BOLD, 20)
    lw, lh, _, _ = _measure(tmp, label, f_lbl)

    pad_x, icon_w, gap = 24, 20, 10
    card_w = _round4(pad_x + icon_w + gap + lw + pad_x)
    card_h = 46
    sp = 20
    tot_w, tot_h = card_w + sp * 2, card_h + sp * 2

    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sh = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.rounded_rectangle((sp * S, (sp + 5) * S, (sp + card_w) * S, (sp + card_h + 5) * S),
                         radius=(card_h // 2) * S, fill=(0, 0, 0, 92))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=10 * S)))

    d = ImageDraw.Draw(im)
    d.rounded_rectangle((sp * S, sp * S, (sp + card_w) * S, (sp + card_h) * S),
                        radius=(card_h // 2) * S, fill=(244, 246, 250, 248))

    # Minimal 1.8px stroke bell icon in dark graphite
    ink = (18, 20, 28, 255)
    sw = max(3, int(round(2.0 * S)))
    icx = (sp + pad_x + icon_w * 0.5) * S
    icy = (sp + card_h * 0.5) * S
    d.arc((icx - 7 * S, icy - 8 * S, icx + 7 * S, icy + 6 * S), 180, 360, fill=ink, width=sw)
    d.line([(icx - 7 * S, icy - 1 * S), (icx - 8 * S, icy + 5 * S), (icx + 8 * S, icy + 5 * S), (icx + 7 * S, icy - 1 * S)],
           fill=ink, width=sw, joint="curve")
    d.arc((icx - 3 * S, icy + 4 * S, icx + 3 * S, icy + 9 * S), 0, 180, fill=ink, width=sw)

    tx = (sp + pad_x + icon_w + gap) * S
    d.text((tx, icy - 1 * S), label, font=f_lbl, fill=ink, anchor="lm")
    return _finish(im, tot_w, tot_h)


# ===========================================================================
# 6. REFINED 1-WORD KINETIC SUBTITLE (1:1 ASPECT RATIO, CLEAN STROKE!)
# ===========================================================================
def make_clean_subtitle(word: str, highlight: bool = False):
    """Crisp readable Roblox storytime subtitle rendered 1:1 with subtle soft shadow (never bloated/stretched)."""
    txt = word.strip()
    if not txt:
        return np.zeros((4, 4, 4), dtype=np.uint8), 4, 4
    tmp = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    f_sub = _f(FONT_BOLD, 62 if highlight else 56)
    tw, th, _, _ = _measure(tmp, txt, f_sub)

    pad_x, pad_y = 32, 24
    tot_w = _round4(tw + pad_x * 2)
    tot_h = _round4(th + pad_y * 2)
    im = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))

    # Soft dark drop shadow behind word
    sh = Image.new("RGBA", (tot_w * S, tot_h * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    cx, cy = (tot_w * 0.5) * S, (tot_h * 0.5) * S
    sd.text((cx, cy + 5 * S), txt, font=f_sub, fill=(0, 0, 0, 185), anchor="mm",
            stroke_width=int(round(6.5 * S)), stroke_fill=(0, 0, 0, 185))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=6 * S)))

    d = ImageDraw.Draw(im)
    fill_col = (255, 214, 88, 255) if highlight else (255, 255, 255, 255)
    d.text((cx, cy), txt, font=f_sub, fill=fill_col, anchor="mm",
           stroke_width=int(round(5.5 * S)), stroke_fill=(14, 16, 24, 255))
    return _finish(im, tot_w, tot_h)
