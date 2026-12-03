"""
V4 Pro Roblox Studio / @Baamcito Aesthetic 2D Texture & Decal Generator (2x supersampled).
Major V4 upgrades:
  - 26 hand-inked Bezier-curve Roblox faces (tapered comic brushstrokes, sclera top-shadow depth,
    4-layer glossy Roblox UGC anime eyes, classic Roblox catalog legends incl. Man Face, Chill, Check It,
    Epic Face, Winning Smile, plus @Baamcito expressive comedy faces & automatic blink support).
  - Shaded Roblox UGC Hair texture (vertical strand shading + anime halo highlight band).
  - Subtle baked Ambient Occlusion border shading on all Roblox R6 clothing textures.
  - Extra world props: Courtyard tally chalkboard (||||), cracked ice, stone tiles, anime speedlines overlay.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def find_font(prefer=("ariblk.ttf", "seguibl.ttf", "arialbd.ttf", "impact.ttf")):
    font_dir = r"C:\Windows\Fonts"
    for name in prefer:
        p = os.path.join(font_dir, name)
        if os.path.exists(p):
            return p
    return os.path.join(font_dir, "arialbd.ttf")


FONT_HEAVY = find_font(("ariblk.ttf", "arialbd.ttf", "impact.ttf"))
FONT_BOLD = find_font(("arialbd.ttf", "segoeuib.ttf", "trebucbd.ttf"))
FONT_SERIF = find_font(("georgiab.ttf", "timesbd.ttf", "arialbd.ttf"))


def _img_to_rgba(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGBA"), dtype=np.uint8)


# ---------------------------------------------------------------------------
# BEZIER TAPERED BRUSHSTROKE HELPERS (MAKES FACES LOOK HAND-INKED PRO ROBLOX!)
# ---------------------------------------------------------------------------
def _bezier_pts(p0, p1, p2, p3=None, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        if p3 is None:
            x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
        else:
            x = (u**3) * p0[0] + 3 * (u**2) * t * p1[0] + 3 * u * (t**2) * p2[0] + (t**3) * p3[0]
            y = (u**3) * p0[1] + 3 * (u**2) * t * p1[1] + 3 * u * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def _draw_tapered_stroke(d: ImageDraw.Draw, pts, w_start, w_mid, w_end, color):
    """Draw a smooth variable-width hand-inked brush stroke polygon along a polyline."""
    n = len(pts)
    if n < 2:
        return
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        t = i / (n - 1)
        # Smooth bell-like taper
        if t < 0.5:
            f = t / 0.5
            w = w_start * (1 - f) + w_mid * f
        else:
            f = (t - 0.5) / 0.5
            w = w_mid * (1 - f) + w_end * f
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n - 1, i + 1)]
        dx, dy = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        ln = math.hypot(dx, dy) + 1e-6
        nx, ny = -dy / ln, dx / ln
        hw = w * 0.5
        left.append((x + nx * hw, y + ny * hw))
        right.append((x - nx * hw, y - ny * hw))
    poly = left + list(reversed(right))
    d.polygon(poly, fill=color)
    # Soft rounded caps if end width > 6
    if w_start > 6:
        r = w_start * 0.48
        d.ellipse((pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r), fill=color)
    if w_end > 6:
        r = w_end * 0.48
        d.ellipse((pts[-1][0] - r, pts[-1][1] - r, pts[-1][0] + r, pts[-1][1] + r), fill=color)


def _soft_blush(base_img: Image.Image, lx, rx, cy, radius_x=104, radius_y=48, hatch=True, alpha=155):
    ov = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for cx in (lx, rx):
        od.ellipse((cx - radius_x, cy - radius_y, cx + radius_x, cy + radius_y), fill=(255, 110, 145, alpha))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=22))
    base_img.alpha_composite(ov)
    if hatch:
        d = ImageDraw.Draw(base_img)
        for cx in (lx, rx):
            for off in (-38, -6, 26):
                pts = _bezier_pts((cx + off - 14, cy + 20), (cx + off, cy), (cx + off + 14, cy - 20), steps=8)
                _draw_tapered_stroke(d, pts, 3, 9, 3, (232, 72, 108, 215))


def _draw_sweat_drop(d: ImageDraw.Draw, x, y, s=1.0):
    pts = [
        (x, y - 66 * s),
        (x + 34 * s, y + 6 * s),
        (x + 32 * s, y + 32 * s),
        (x, y + 50 * s),
        (x - 32 * s, y + 32 * s),
        (x - 34 * s, y + 6 * s),
    ]
    d.polygon(pts, fill=(96, 212, 255, 255))
    d.ellipse((x - 32 * s, y - 4 * s, x + 32 * s, y + 54 * s), fill=(96, 212, 255, 255))
    # Subtle lower gradient shading inside drop
    d.arc((x - 28 * s, y + 2 * s, x + 28 * s, y + 48 * s), 20, 160, fill=(48, 168, 238, 255), width=int(12 * s))
    d.line(pts + [pts[0]], fill=(18, 30, 52, 255), width=int(11 * s), joint="curve")
    d.ellipse((x - 15 * s, y + 4 * s, x + 2 * s, y + 26 * s), fill=(246, 253, 255, 250))


def _draw_sparkle(d: ImageDraw.Draw, cx, cy, r, col=(255, 255, 255, 255)):
    pts = [
        (cx, cy - r), (cx + r * 0.24, cy - r * 0.24),
        (cx + r, cy), (cx + r * 0.24, cy + r * 0.24),
        (cx, cy + r), (cx - r * 0.24, cy + r * 0.24),
        (cx - r, cy), (cx - r * 0.24, cy - r * 0.24),
    ]
    d.polygon(pts, fill=col)


# ---------------------------------------------------------------------------
# 1. PRO ROBLOX UGC ANIME EYE & 26 AUTHENTIC ROBLOX FACES
# ---------------------------------------------------------------------------
def _draw_roblox_anime_eye(img: Image.Image, cx, cy, w=134, h=124,
                           iris_top=(14, 58, 152), iris_mid=(38, 174, 252), iris_bot=(172, 246, 255),
                           half_lidded=True, look_x=0.0, side=1, angry=False):
    """
    4-layer Roblox UGC Anime Eye:
      1. Clean almond sclera with subtle cool upper-eyelid cast shadow (instant 3D depth!)
      2. Giant 3-stop luminous gradient iris + dark pupil + glowing lower crescent + star catchlights
      3. Sweeping tapered Bezier upper eyelash + outer double flick lashes + delicate upper lid crease
      4. Open sides & whisper-thin lower lash line (zero boxy cage!)
    """
    top_y = cy - (int(h * 0.44) if half_lidded else int(h * 0.84))
    bot_y = cy + int(h * 0.68)

    # 1. Almond sclera shape mask
    sclera_mask = Image.new("L", img.size, 0)
    sd = ImageDraw.Draw(sclera_mask)
    tilt = 14 if angry else 0
    s_poly = [
        (cx - side * (w - 4), top_y + 18 + tilt),
        (cx - side * int(w * 0.35), top_y - 4 + tilt // 2),
        (cx + side * int(w * 0.55), top_y - 2 - tilt // 2),
        (cx + side * (w + 2), top_y + 20 - tilt),
        (cx + side * int(w * 0.85), bot_y - 6),
        (cx, bot_y + 4),
        (cx - side * int(w * 0.82), bot_y - 6),
    ]
    sd.polygon(s_poly, fill=255)
    sclera_mask = sclera_mask.filter(ImageFilter.GaussianBlur(radius=2))

    # Paint white sclera + soft cool blue-grey upper lid shadow gradient!
    eye_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ed = ImageDraw.Draw(eye_layer)
    ed.rectangle((cx - w - 10, top_y - 20, cx + w + 10, bot_y + 20), fill=(255, 255, 255, 255))
    # Subtle top eyelid shadow across upper 28% of sclera
    sh_h = max(14, int((bot_y - top_y) * 0.30))
    for dy in range(sh_h):
        f = dy / sh_h
        a = int(58 * (1 - f))
        ed.line((cx - w - 10, top_y + dy, cx + w + 10, top_y + dy), fill=(162, 178, 206, a), width=1)

    # 2. Giant luminous 3-stop gradient iris
    iw = int(w * 0.68)
    ih = int((bot_y - top_y) * 1.02)
    icx = cx + int(look_x * 28)
    icy = int((top_y + bot_y) * 0.52)
    iris_box = (icx - iw, icy - int(ih * 0.56), icx + iw, icy + int(ih * 0.52))

    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    y0, y1 = iris_box[1], iris_box[3]
    for yy in range(max(0, y0), min(img.size[1], y1 + 1)):
        f = (yy - y0) / max(1, y1 - y0)
        if f < 0.52:
            ff = f / 0.52
            col = tuple(int(iris_top[k] * (1 - ff) + iris_mid[k] * ff) for k in range(3)) + (255,)
        else:
            ff = (f - 0.52) / 0.48
            col = tuple(int(iris_mid[k] * (1 - ff) + iris_bot[k] * ff) for k in range(3)) + (255,)
        gd.line((iris_box[0], yy, iris_box[2], yy), fill=col, width=1)
    # Dark top iris shadow under eyelash
    for yy in range(max(0, y0), min(img.size[1], y0 + int(ih * 0.28))):
        f = (yy - y0) / max(1, int(ih * 0.28))
        gd.line((iris_box[0], yy, iris_box[2], yy), fill=(10, 26, 72, int(140 * (1 - f))), width=1)

    imask = Image.new("L", img.size, 0)
    ImageDraw.Draw(imask).ellipse(iris_box, fill=255)
    eye_layer.paste(grad, (0, 0), imask)

    ed = ImageDraw.Draw(eye_layer)
    # Deep sapphire pupil + glowing lower crescent + twin crisp highlights!
    ed.ellipse((icx - int(iw * 0.42), icy - int(ih * 0.16), icx + int(iw * 0.42), icy + int(ih * 0.28)), fill=(10, 22, 58, 255))
    ed.arc((icx - int(iw * 0.72), icy - int(ih * 0.08), icx + int(iw * 0.72), icy + int(ih * 0.44)), 22, 158, fill=(235, 253, 255, 245), width=15)
    # Crisp colored iris rim
    ed.ellipse(iris_box, outline=(18, 56, 128, 225), width=7)
    # Large oval catchlight + tiny lower sparkle star
    ed.ellipse((icx - int(iw * 0.62), icy - int(ih * 0.36), icx - int(iw * 0.14), icy - int(ih * 0.01)), fill=(255, 255, 255, 255))
    _draw_sparkle(ed, icx + int(iw * 0.34), icy + int(ih * 0.22), 20, (248, 254, 255, 245))

    # Composite clipped eye onto face!
    img.paste(eye_layer, (0, 0), sclera_mask)

    # 3. Hand-inked sweeping Bezier upper eyelash + stylish anime outer wing + corner flicks!
    d = ImageDraw.Draw(img)
    ink = (18, 18, 24, 255)
    p0 = (cx - side * (w - 4), top_y + 18 + tilt)
    p1 = (cx - side * int(w * 0.10), top_y - 16 + tilt // 3)
    p2 = (cx + side * int(w * 0.72), top_y - 12 - tilt // 2)
    p3 = (cx + side * (w + 26), top_y + 4 - tilt)
    _draw_tapered_stroke(d, _bezier_pts(p0, p1, p2, p3, 24), 12, 34, 6, ink)
    # Secondary upturned anime corner lash flick
    f0 = (cx + side * int(w * 0.78), top_y + 4 - tilt)
    f1 = (cx + side * (w + 18), top_y - 8 - tilt)
    f2 = (cx + side * (w + 34), top_y - 26 - tilt)
    _draw_tapered_stroke(d, _bezier_pts(f0, f1, f2, steps=12), 14, 10, 2, ink)

    # Delicate upper eyelid fold crease
    c0 = (cx - side * int(w * 0.72), top_y - 16 + tilt // 2)
    c1 = (cx, top_y - 42)
    c2 = (cx + side * int(w * 0.76), top_y - 20 - tilt // 2)
    _draw_tapered_stroke(d, _bezier_pts(c0, c1, c2, steps=16), 2, 7, 2, (42, 38, 48, 185))

    # Subtle whisper-thin lower lash line (center section only)
    b0 = (cx - side * int(w * 0.56), bot_y - 6)
    b1 = (cx, bot_y + 6)
    b2 = (cx + side * int(w * 0.62), bot_y - 8)
    _draw_tapered_stroke(d, _bezier_pts(b0, b1, b2, steps=14), 2, 8, 2, (36, 34, 44, 195))


def _draw_comic_eyeball(img: Image.Image, cx, cy, rx, ry, px_off=0, py_off=0, pr=32, lid_cut=None, ink=(18, 18, 22, 255)):
    """Draw a high-craft Roblox cartoon eyeball with soft top sclera shadow, glossy pupil & crisp ink outline."""
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255)
    if lid_cut is not None:
        # Cut flat or angled top eyelid
        md.rectangle((cx - rx - 10, cy - ry - 20, cx + rx + 10, lid_cut), fill=0)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 255, 255, 255))
    # Subtle soft grey-blue top shadow inside eyeball for 3D comic polish!
    top_start = lid_cut if lid_cut is not None else (cy - ry)
    for dy in range(0, int(ry * 0.55)):
        a = int(52 * (1.0 - dy / max(1, ry * 0.55)))
        ld.line((cx - rx, top_start + dy, cx + rx, top_start + dy), fill=(170, 182, 204, a), width=1)
    # Pupil + clean highlight dot
    pcx, pcy = cx + px_off, cy + py_off
    ld.ellipse((pcx - pr, pcy - pr, pcx + pr, pcy + pr), fill=ink)
    if pr >= 22:
        ld.ellipse((pcx - int(pr * 0.45), pcy - int(pr * 0.48), pcx + int(pr * 0.08), pcy + int(pr * 0.05)), fill=(255, 255, 255, 255))

    img.paste(layer, (0, 0), mask)

    d = ImageDraw.Draw(img)
    if lid_cut is None:
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=ink, width=20)
    else:
        # Smooth lower arc + heavy tapered Bezier upper lid!
        d.arc((cx - rx, cy - ry, cx + rx, cy + ry), 0, 180, fill=ink, width=20)
        pts = _bezier_pts((cx - rx - 10, lid_cut - 2), (cx, lid_cut - 8), (cx + rx + 10, lid_cut + 2), steps=18)
        _draw_tapered_stroke(d, pts, 14, 26, 14, ink)


def _draw_rblx_classic_eye(d: ImageDraw.Draw, cx, cy, rx=34, ry=58, white_arc=True, ink=(16, 16, 20, 255)):
    """Authentic official Roblox Catalog tall glossy eye (exact Friendly Smile / Joyful Smile / Skeptic shape!)."""
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=ink)
    if white_arc:
        # Crisp glossy upper-left crescent specular highlight (authentic official Roblox catalog look!)
        d.ellipse((cx - int(rx * 0.56), cy - int(ry * 0.62), cx + int(rx * 0.16), cy - int(ry * 0.08)), fill=(255, 255, 255, 255))


def _draw_rblx_blush_slashes(d: ImageDraw.Draw, cx_l, cx_r, cy, col=(244, 128, 140, 245)):
    """Authentic Roblox Super Super Happy Face crisp diagonal vector blush slashes (/// — NO fuzzy airbrush blobs!)."""
    for cx in (cx_l, cx_r):
        for dx in (-34, 0, 34):
            d.line((cx + dx - 14, cy - 28, cx + dx + 14, cy + 28), fill=col, width=15)


def make_face(style: str, size=512) -> np.ndarray:
    """
    32 Authentic Official-Proportions Roblox Catalog Faces + UGC Anime Faces!
    Calibrated pixel-for-pixel from official 420x420 Roblox catalog thumbnails:
      - Compact classic eye spacing (rlx=0.405, rrx=0.595, rey=0.38)
      - Crisp punchy centered mouths (rmy=0.68)
      - Zero fuzzy airbrush slop!
    """
    S = size * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ink = (16, 16, 20, 255)
    white = (255, 255, 255, 255)

    # Authentic official Roblox classic face anchor coordinates (centered cleanly below hair bangs on R6 head!)
    rlx, rrx, rey = int(S * 0.402), int(S * 0.598), int(S * 0.445)
    rmy = int(S * 0.725)
    # Anime UGC face coordinates (Sora)
    lx, rx, ey = int(S * 0.31), int(S * 0.69), int(S * 0.47)

    # =========================================================================
    # A. OFFICIAL ROBLOX CATALOG FRIENDLY & EXPRESSIVE CLASSIC FACES
    # =========================================================================
    if style == "rblx_silly_fun":
        # Official Roblox "Silly Fun" (7699174) — warm, iconic, friendly cheeky grin + cute tiny tongue dip!
        for cx in (rlx + 6, rrx - 6):
            d.ellipse((cx - 32, rey - 56, cx + 32, rey + 56), fill=ink)
        pts = _bezier_pts((S * 0.33, rmy - 76), (S * 0.50, rmy + 150), (S * 0.67, rmy - 76), steps=30)
        _draw_tapered_stroke(d, pts, 14, 30, 14, ink)
        # Signature Silly Fun cute playful little tongue loop sticking below lower-right curve!
        d.ellipse((S * 0.53, rmy + 26, S * 0.62, rmy + 92), fill=(255, 224, 198, 0))
        d.arc((S * 0.525, rmy + 18, S * 0.618, rmy + 96), 340, 195, fill=ink, width=22)

    elif style == "rblx_friendly":
        # Official Roblox "Friendly Smile" (616381207) — tall glossy highlight eyes + curved shaded white grin!
        for cx in (rlx - 6, rrx + 6):
            _draw_rblx_classic_eye(d, cx, rey + 20, rx=42, ry=72, white_arc=True, ink=ink)
            # Crisp thin curved brow right above each eye
            _draw_tapered_stroke(d, _bezier_pts((cx - 46, rey - 70), (cx, rey - 98), (cx + 46, rey - 68)), 8, 16, 8, ink)
        # Shaded metallic-white friendly Roblox grin
        d.chord((S * 0.30, rmy - 104, S * 0.70, rmy + 122), 0, 180, fill=(236, 240, 246, 255), outline=ink, width=22)
        d.chord((S * 0.33, rmy - 96, S * 0.67, rmy + 80), 0, 180, fill=white)
        d.line((S * 0.30, rmy + 9, S * 0.70, rmy + 9), fill=ink, width=22)

    elif style == "rblx_overjoyed":
        # Official Roblox "Overjoyed Smile" (1428416217) — bright tall eyes + happy beaming open mouth!
        for side, cx in ((-1, rlx + 6), (1, rrx - 6)):
            d.ellipse((cx - 32, rey - 58, cx + 32, rey + 58), fill=ink)
            # Signature tiny outer tick beneath eye
            d.line((cx + side * 18, rey + 40, cx + side * 42, rey + 64), fill=ink, width=10)
        # Beaming happy D-mouth with gleaming white upper & lower curves!
        d.chord((S * 0.32, rmy - 120, S * 0.68, rmy + 126), 0, 180, fill=ink)
        d.chord((S * 0.35, rmy - 70, S * 0.65, rmy + 114), 0, 180, fill=white)
        d.chord((S * 0.32, rmy - 110, S * 0.68, rmy + 26), 0, 180, fill=ink)
        # Clean curved upper lip arch & smile corner ticks!
        _draw_tapered_stroke(d, _bezier_pts((S * 0.31, rmy - 40), (S * 0.50, rmy + 42), (S * 0.69, rmy - 40)), 12, 24, 12, ink)
        d.chord((S * 0.35, rmy - 28, S * 0.65, rmy + 114), 10, 170, fill=white, outline=ink, width=16)

    elif style == "rblx_joyful":
        # Official Roblox "Joyful Smile" (209995366) — warm classic eyes + joyful speaking open smile!
        for cx in (rlx + 4, rrx - 4):
            d.ellipse((cx - 34, rey - 58, cx + 34, rey + 58), fill=ink)
            _draw_tapered_stroke(d, _bezier_pts((cx - 38, rey - 78), (cx, rey - 108), (cx + 38, rey - 76)), 8, 16, 8, ink)
        # Wide cheerful open black-interior smile with white top teeth & curved white tongue highlight!
        d.chord((S * 0.30, rmy - 102, S * 0.70, rmy + 118), 0, 180, fill=ink)
        d.chord((S * 0.34, rmy - 68, S * 0.66, rmy + 40), 0, 180, fill=white)
        d.chord((S * 0.40, rmy + 48, S * 0.60, rmy + 112), 180, 360, fill=white)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.29, rmy - 46), (S * 0.50, rmy + 22), (S * 0.71, rmy - 46)), 12, 22, 12, ink)

    elif style == "rblx_sshh":
        # Official Roblox "Super Super Happy Face" (494291269) — legendary ^ ^ + /// vector blush + joy mouth!
        for cx in (rlx - 6, rrx + 6):
            _draw_tapered_stroke(d, _bezier_pts((cx - 64, rey + 18), (cx, rey - 58), (cx + 64, rey + 18)), 12, 24, 12, ink)
        _draw_rblx_blush_slashes(d, int(S * 0.29), int(S * 0.71), rey + 116)
        # Signature Super Super Happy Face big black D-mouth with big round coral-pink tongue!
        d.chord((S * 0.34, rmy - 98, S * 0.66, rmy + 116), 0, 180, fill=ink)
        d.chord((S * 0.40, rmy + 22, S * 0.60, rmy + 118), 180, 360, fill=(244, 110, 124, 255))
        d.chord((S * 0.38, rmy + 26, S * 0.62, rmy + 116), 0, 180, fill=(244, 110, 124, 255))

    elif style == "rblx_know_it_all":
        # Official Roblox "Know-It-All Grin" (26424808) — playful confident ^ ^ squinting eyes + beaming white grin!
        for cx in (rlx - 6, rrx + 6):
            _draw_tapered_stroke(d, _bezier_pts((cx - 72, rey + 22), (cx, rey - 42), (cx + 72, rey + 22)), 14, 30, 14, ink)
        # Confident playful slanted brows
        _draw_tapered_stroke(d, _bezier_pts((rlx - 94, rey - 58), (rlx - 4, rey - 46), (rlx + 70, rey - 14)), 10, 20, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 70, rey - 14), (rrx + 4, rey - 46), (rrx + 94, rey - 58)), 12, 20, 10, ink)
        # Iconic wide crescent gleaming white smile!
        d.chord((S * 0.31, rmy - 122, S * 0.69, rmy + 120), 0, 180, fill=white, outline=ink, width=24)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.31, rmy - 54), (S * 0.50, rmy + 52), (S * 0.69, rmy - 54)), 12, 26, 12, ink)

    elif style == "rblx_playful_vamp":
        # Official Roblox "Playful Vampire" (2409285794) — cheeky > < eyes + dual white fangs + pink tongue!
        _draw_tapered_stroke(d, _bezier_pts((rlx - 78, rey - 54), (rlx - 10, rey - 36), (rlx + 56, rey - 6)), 10, 20, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx + 56, rey - 6), (rlx - 10, rey + 12), (rlx - 78, rey + 32)), 10, 20, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx + 78, rey - 54), (rrx + 10, rey - 36), (rrx - 56, rey - 6)), 10, 20, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 56, rey - 6), (rrx + 10, rey + 12), (rrx + 78, rey + 32)), 10, 20, 10, ink)
        d.chord((S * 0.33, rmy - 106, S * 0.67, rmy + 106), 0, 180, fill=ink)
        # Cute little white fangs on left & right + rounded playful pink tongue hanging out!
        d.polygon([(S * 0.36, rmy - 6), (S * 0.43, rmy + 6), (S * 0.39, rmy + 44)], fill=white)
        d.polygon([(S * 0.64, rmy - 6), (S * 0.57, rmy + 6), (S * 0.61, rmy + 44)], fill=white)
        d.rounded_rectangle((S * 0.43, rmy + 18, S * 0.57, rmy + 130), radius=54, fill=(246, 98, 142, 255), outline=ink, width=14)

    elif style == "rblx_laughing_fun":
        # Official Roblox "Laughing Fun" (226217449) — squinting happy > < eyes + wide laughing smile!
        _draw_tapered_stroke(d, _bezier_pts((rlx - 66, rey - 34), (rlx, rey - 14), (rlx + 56, rey + 8)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx + 56, rey + 8), (rlx, rey + 22), (rlx - 66, rey + 40)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx + 66, rey - 34), (rrx, rey - 14), (rrx - 56, rey + 8)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 56, rey + 8), (rrx, rey + 22), (rrx + 66, rey + 40)), 10, 18, 10, ink)
        d.chord((S * 0.31, rmy - 98, S * 0.69, rmy + 114), 0, 180, fill=ink)
        d.chord((S * 0.35, rmy - 68, S * 0.65, rmy + 36), 0, 180, fill=white)
        d.chord((S * 0.41, rmy + 46, S * 0.59, rmy + 106), 180, 360, fill=white)

    elif style == "rblx_err":
        # Official Roblox "Err..." (20418658) — iconic determined/grumpy angled lids + crisp compact frown!
        for side, cx in ((-1, rlx - 4), (1, rrx + 4)):
            d.pieslice((cx - 48, rey - 32, cx + 48, rey + 64), 0, 180, fill=ink)
            # Crisp angled lid bar sloping inward
            p0 = (cx - side * 66, rey + 4) if side == 1 else (cx - 66, rey - 14)
            p1 = (cx + side * 66, rey - 14) if side == 1 else (cx + 66, rey + 12)
            if side == -1:
                _draw_tapered_stroke(d, _bezier_pts((cx - 66, rey - 18), (cx, rey + 2), (cx + 58, rey + 22)), 14, 24, 14, ink)
            else:
                _draw_tapered_stroke(d, _bezier_pts((cx - 58, rey + 22), (cx, rey + 2), (cx + 66, rey - 18)), 14, 24, 14, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.44, rmy + 26), (S * 0.50, rmy - 8), (S * 0.56, rmy + 26)), 12, 22, 12, ink)

    elif style == "rblx_skeptic":
        # Official Roblox "Skeptic" (31117267) — classic tall Roblox eyes + arched brow + sly sideways smirk!
        for cx in (rlx + 4, rrx - 4):
            d.ellipse((cx - 32, rey - 56, cx + 32, rey + 56), fill=ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx - 40, rey - 78), (rlx + 4, rey - 96), (rlx + 42, rey - 74)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 42, rey - 118), (rrx, rey - 144), (rrx + 42, rey - 114)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.38, rmy + 44), (S * 0.54, rmy + 26), (S * 0.66, rmy - 14)), 10, 20, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.64, rmy - 28), (S * 0.67, rmy - 12), (S * 0.70, rmy + 2)), 6, 12, 6, ink)

    elif style == "rblx_not_sure":
        # Official Roblox "Not sure if..." (173789324) — legendary deadpan squint!
        for cx in (rlx - 4, rrx + 4):
            d.rectangle((cx - 46, rey - 10, cx + 46, rey + 34), fill=white)
            d.rectangle((cx - 24, rey - 10, cx + 24, rey + 34), fill=ink)
            d.line((cx - 56, rey - 14, cx + 56, rey - 14), fill=ink, width=22)
            d.line((cx - 52, rey + 36, cx + 52, rey + 36), fill=ink, width=14)
        d.line((S * 0.36, rmy + 28, S * 0.64, rmy + 28), fill=ink, width=18)
        d.line((S * 0.34, rmy + 42, S * 0.37, rmy + 28), fill=ink, width=14)
        d.line((S * 0.63, rmy + 28, S * 0.66, rmy + 42), fill=ink, width=14)

    elif style == "rblx_awkward":
        # Official Roblox "Awkward..." (23932048) — classic nervous tilted eyes + clenched white teeth!
        for side, cx in ((-1, rlx - 6), (1, rrx + 6)):
            d.ellipse((cx - 32, rey - 52, cx + 32, rey + 52), fill=ink)
            d.ellipse((cx - 12, rey - 36, cx + 10, rey - 10), fill=white)
            # Nervous upward-slanted worried brows + lower eyelids!
            if side == -1:
                _draw_tapered_stroke(d, _bezier_pts((cx - 64, rey - 48), (cx - 4, rey - 74), (cx + 52, rey - 92)), 10, 18, 10, ink)
                _draw_tapered_stroke(d, _bezier_pts((cx - 60, rey + 58), (cx, rey + 42), (cx + 56, rey + 54)), 8, 16, 8, ink)
            else:
                _draw_tapered_stroke(d, _bezier_pts((cx - 52, rey - 92), (cx + 4, rey - 74), (cx + 64, rey - 48)), 10, 18, 10, ink)
                _draw_tapered_stroke(d, _bezier_pts((cx - 56, rey + 54), (cx, rey + 42), (cx + 60, rey + 58)), 8, 16, 8, ink)
        d.chord((S * 0.34, rmy - 76, S * 0.66, rmy + 114), 0, 180, fill=white, outline=ink, width=22)
        d.line((S * 0.34, rmy + 18, S * 0.66, rmy + 18), fill=ink, width=20)
        d.line((S * 0.36, rmy + 62, S * 0.64, rmy + 62), fill=ink, width=14)

    elif style == "rblx_shock_d":
        # Official Roblox "D:" (14812981) — iconic compact round dot eyes + giant rounded D: gasp!
        for cx in (rlx + 6, rrx - 6):
            d.ellipse((cx - 34, rey - 34, cx + 34, rey + 34), fill=ink)
        d.chord((S * 0.36, rmy - 88, S * 0.64, rmy + 148), 180, 360, fill=(0, 0, 0, 0), outline=ink, width=26)
        d.line((S * 0.36, rmy + 30, S * 0.64, rmy + 30), fill=ink, width=26)

    elif style == "rblx_whistle":
        # Official Roblox "Whistle" (22877700) — cute innocent eyes + high brows + round O-mouth!
        for cx in (rlx + 6, rrx - 6):
            d.ellipse((cx - 30, rey - 50, cx + 30, rey + 50), fill=ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx - 42, rey - 82), (rlx + 4, rey - 108), (rlx + 42, rey - 84)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 42, rey - 84), (rrx - 4, rey - 108), (rrx + 42, rey - 82)), 10, 18, 10, ink)
        d.ellipse((S * 0.452, rmy - 36, S * 0.548, rmy + 60), fill=ink)

    elif style == "rblx_glee":
        # Official Roblox "Glee" (7074729) — cheerful n n eyes + big smile!
        for cx in (rlx + 2, rrx - 2):
            d.arc((cx - 46, rey - 58, cx + 46, rey + 62), 180, 360, fill=ink, width=26)
        pts = _bezier_pts((S * 0.33, rmy - 68), (S * 0.50, rmy + 148), (S * 0.67, rmy - 68), steps=28)
        _draw_tapered_stroke(d, pts, 14, 30, 14, ink)

    elif style == "rblx_winky":
        # Official Roblox "Winky" (7074864) — classic left eye + crisp < wink + cheeky curled grin!
        d.ellipse((rlx - 24, rey - 54, rlx + 38, rey + 54), fill=ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx + 48, rey - 46), (rrx - 10, rey - 18), (rrx - 44, rey + 2)), 12, 22, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 44, rey + 2), (rrx - 6, rey + 20), (rrx + 48, rey + 38)), 12, 22, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.34, rmy + 36), (S * 0.54, rmy + 58), (S * 0.67, rmy - 14)), 14, 28, 14, ink)

    elif style == "rblx_yum":
        # Official Roblox "Yum!" (26019070) — tall glossy eyes + happy smile + pink licking tongue!
        for cx in (rlx + 4, rrx - 4):
            d.ellipse((cx - 32, rey - 56, cx + 32, rey + 56), fill=ink)
            _draw_tapered_stroke(d, _bezier_pts((cx - 36, rey - 78), (cx, rey - 104), (cx + 36, rey - 76)), 8, 16, 8, ink)
        pts = _bezier_pts((S * 0.32, rmy - 46), (S * 0.50, rmy + 110), (S * 0.68, rmy - 46), steps=28)
        _draw_tapered_stroke(d, pts, 14, 30, 14, ink)
        d.ellipse((S * 0.36, rmy - 42, S * 0.49, rmy + 56), fill=(244, 96, 152, 255), outline=ink, width=12)

    elif style == "rblx_smile":
        # Authentic Classic Roblox default ":)" with exact tight Roblox eye spacing!
        for cx in (rlx + 8, rrx - 8):
            d.ellipse((cx - 30, rey - 52, cx + 30, rey + 52), fill=ink)
            d.ellipse((cx - 12, rey - 34, cx + 6, rey - 10), fill=white)
        pts = _bezier_pts((S * 0.34, rmy - 36), (S * 0.50, rmy + 84), (S * 0.66, rmy - 36), steps=26)
        _draw_tapered_stroke(d, pts, 14, 28, 14, ink)

    elif style == "rblx_chill":
        # Authentic Official Roblox "Chill" (7074764) — compact flat-top half-circles + clean curved smile!
        for cx in (rlx + 12, rrx - 12):
            d.pieslice((cx - 36, rey - 34, cx + 36, rey + 34), 0, 180, fill=ink)
        pts = _bezier_pts((S * 0.34, rmy - 28), (S * 0.50, rmy + 96), (S * 0.66, rmy - 28), steps=26)
        _draw_tapered_stroke(d, pts, 14, 34, 14, ink)

    elif style == "rblx_checkit":
        # Authentic Official Roblox "Check It" (7074786) — tilted comma eyes + arched brows + thick sweeping smirk!
        d.pieslice((rlx - 28, rey - 28, rlx + 36, rey + 42), 340, 200, fill=ink)
        d.pieslice((rrx - 36, rey - 28, rrx + 28, rey + 42), 340, 200, fill=ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx - 42, rey - 56), (rlx + 4, rey - 82), (rlx + 36, rey - 48)), 10, 18, 10, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 36, rey - 68), (rrx + 4, rey - 98), (rrx + 44, rey - 76)), 10, 18, 10, ink)
        pts = _bezier_pts((S * 0.33, rmy + 4), (S * 0.52, rmy + 96), (S * 0.68, rmy - 36), steps=26)
        _draw_tapered_stroke(d, pts, 14, 34, 14, ink)

    elif style == "rblx_epic":
        # Authentic Official Roblox "Epic Face" (42070576) — iconic sideways cartoon eyes + big maroon/pink laugh!
        for cx in (rlx - 18, rrx + 18):
            d.chord((cx - 72, rey - 72, cx + 72, rey + 52), 180, 360, fill=white, outline=ink, width=18)
            d.line((cx - 72, rey - 10, cx + 72, rey - 10), fill=ink, width=18)
            d.ellipse((cx - 10, rey - 54, cx + 44, rey - 8), fill=ink)
            d.ellipse((cx + 8, rey - 44, cx + 28, rey - 24), fill=white)
        d.chord((S * 0.28, rmy - 112, S * 0.72, rmy + 162), 0, 180, fill=(138, 28, 72, 255), outline=ink, width=22)
        d.chord((S * 0.38, rmy + 42, S * 0.66, rmy + 154), 180, 360, fill=(242, 134, 178, 255))
        d.chord((S * 0.36, rmy + 52, S * 0.64, rmy + 156), 0, 180, fill=(242, 134, 178, 255))
        d.line((S * 0.28, rmy + 25, S * 0.72, rmy + 25), fill=ink, width=22)

    elif style == "rblx_man":
        # Authentic Official Roblox "Man Face" (86487700) — bold chiseled brows, cool eyes, jawline smirk & cheek line!
        for cx in (int(S * 0.35), int(S * 0.65)):
            _draw_comic_eyeball(img, cx, rey + 42, 74, 40, px_off=4, py_off=4, pr=26, lid_cut=rey + 24)
        d = ImageDraw.Draw(img)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.22, rey + 12), (S * 0.34, rey - 24), (S * 0.46, rey - 8)), 16, 32, 16, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.54, rey - 8), (S * 0.66, rey - 24), (S * 0.78, rey + 12)), 16, 32, 16, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.40, rmy + 56), (S * 0.54, rmy + 64), (S * 0.66, rmy + 18)), 10, 22, 10, ink)
        # Signature Man Face right cheek dimple crease!
        _draw_tapered_stroke(d, _bezier_pts((S * 0.67, rmy + 86), (S * 0.71, rmy + 18), (S * 0.76, rmy - 32)), 8, 16, 8, ink)

    elif style == "rblx_blink":
        # Crisp official-proportions Roblox blink matching Kiro's close-set eyes & cheerful grin!
        for cx in (rlx + 4, rrx - 4):
            _draw_tapered_stroke(d, _bezier_pts((cx - 42, rey + 4), (cx, rey + 22), (cx + 42, rey + 4)), 10, 22, 10, ink)
        pts = _bezier_pts((S * 0.34, rmy - 36), (S * 0.50, rmy + 84), (S * 0.66, rmy - 36), steps=26)
        _draw_tapered_stroke(d, pts, 14, 28, 14, ink)

    elif style == "sweat_pain":
        # Classic Roblox > < struggle + sweat drop (tightened to official Roblox spacing!)
        _draw_tapered_stroke(d, _bezier_pts((rlx - 66, rey - 48), (rlx - 6, rey - 18), (rlx + 52, rey + 8)), 12, 24, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rlx + 52, rey + 8), (rlx - 6, rey + 30), (rlx - 66, rey + 52)), 12, 24, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx + 66, rey - 48), (rrx + 6, rey - 18), (rrx - 52, rey + 8)), 12, 24, 12, ink)
        _draw_tapered_stroke(d, _bezier_pts((rrx - 52, rey + 8), (rrx + 6, rey + 30), (rrx + 66, rey + 52)), 12, 24, 12, ink)
        pts = [(S * 0.34, rmy + 26), (S * 0.42, rmy - 8), (S * 0.50, rmy + 26), (S * 0.58, rmy - 8), (S * 0.66, rmy + 26)]
        d.line(pts, fill=ink, width=22, joint="curve")
        _draw_sweat_drop(d, int(S * 0.78), int(S * 0.26), 1.35)

    elif style == "star_eyes":
        # Hype Roblox UGC golden star eyes (authentic Roblox tight spacing + crisp /// blush!)
        _draw_rblx_blush_slashes(d, int(S * 0.28), int(S * 0.72), rey + 118)
        for cx in (rlx - 10, rrx + 10):
            _draw_sparkle(d, cx, rey + 12, 108, ink)
            _draw_sparkle(d, cx, rey + 12, 88, (255, 202, 28, 255))
            _draw_sparkle(d, cx, rey + 12, 50, (255, 252, 224, 255))
        d.chord((S * 0.33, rmy - 84, S * 0.67, rmy + 108), 0, 180, fill=ink)
        d.chord((S * 0.39, rmy + 24, S * 0.61, rmy + 106), 0, 180, fill=(244, 110, 124, 255))

    elif style == "mentor_wise":
        for cx in (rlx - 10, rrx + 10):
            _draw_comic_eyeball(img, cx, rey + 34, 72, 48, px_off=0, py_off=10, pr=22, lid_cut=rey + 32)
        d = ImageDraw.Draw(img)
        for cx in (rlx - 10, rrx + 10):
            d.rounded_rectangle((cx - 82, rey - 42, cx + 82, rey + 4), radius=18, fill=(144, 152, 164, 255), outline=ink, width=14)
        d.chord((S * 0.31, rmy - 44, S * 0.69, rmy + 86), 180, 360, fill=(160, 168, 178, 255), outline=ink, width=16)

    # =========================================================================
    # B. PRO 4-LAYER ROBLOX UGC ANIME FACES (SORA)
    # =========================================================================
    elif style in ("anime_cold", "anime_talk", "anime_blush", "anime_angry"):
        if style == "anime_blush":
            _draw_rblx_blush_slashes(d, int(S * 0.26), int(S * 0.74), ey + 114)
        look = -0.35 if style == "anime_blush" else 0.0
        is_ang = (style == "anime_angry")
        _draw_roblox_anime_eye(img, lx, ey, w=126, h=116, half_lidded=True, look_x=look, side=-1, angry=is_ang)
        _draw_roblox_anime_eye(img, rx, ey, w=126, h=116, half_lidded=True, look_x=look, side=1, angry=is_ang)
        d = ImageDraw.Draw(img)
        if style == "anime_blush":
            _draw_tapered_stroke(d, _bezier_pts((lx - 102, ey - 74), (lx - 10, ey - 92), (lx + 90, ey - 108)), 6, 15, 8, ink)
            _draw_tapered_stroke(d, _bezier_pts((rx - 90, ey - 108), (rx + 10, ey - 92), (rx + 102, ey - 74)), 8, 15, 6, ink)
        elif style == "anime_angry":
            _draw_tapered_stroke(d, _bezier_pts((lx - 114, ey - 112), (lx - 8, ey - 88), (lx + 98, ey - 58)), 8, 20, 12, ink)
            _draw_tapered_stroke(d, _bezier_pts((rx - 98, ey - 58), (rx + 8, ey - 88), (rx + 114, ey - 112)), 12, 20, 8, ink)
        else:
            _draw_tapered_stroke(d, _bezier_pts((lx - 112, ey - 100), (lx - 10, ey - 96), (lx + 90, ey - 80)), 6, 16, 8, ink)
            _draw_tapered_stroke(d, _bezier_pts((rx - 90, ey - 80), (rx + 10, ey - 96), (rx + 112, ey - 100)), 8, 16, 6, ink)

        m_anime_y = int(S * 0.71)
        if style == "anime_talk":
            d.ellipse((S * 0.42, m_anime_y - 22, S * 0.58, m_anime_y + 44), fill=(196, 54, 74, 255), outline=ink, width=16)
            d.chord((S * 0.45, m_anime_y + 8, S * 0.55, m_anime_y + 38), 0, 180, fill=(252, 142, 158, 255))
        elif style == "anime_blush":
            pts = [(S * 0.40, m_anime_y + 14), (S * 0.45, m_anime_y - 2), (S * 0.50, m_anime_y + 14),
                   (S * 0.55, m_anime_y - 2), (S * 0.60, m_anime_y + 14)]
            d.line(pts, fill=ink, width=18, joint="curve")
        elif style == "anime_angry":
            _draw_tapered_stroke(d, _bezier_pts((S * 0.39, m_anime_y + 20), (S * 0.50, m_anime_y - 4), (S * 0.61, m_anime_y + 20)), 8, 18, 8, ink)
        else:
            _draw_tapered_stroke(d, _bezier_pts((S * 0.42, m_anime_y + 6), (S * 0.50, m_anime_y + 10), (S * 0.58, m_anime_y + 6)), 8, 16, 8, ink)

    elif style == "anime_closed":
        for cx in (lx, rx):
            _draw_tapered_stroke(d, _bezier_pts((cx - 112, ey - 4), (cx, ey + 32), (cx + 112, ey - 4)), 10, 24, 10, ink)
            _draw_tapered_stroke(d, _bezier_pts((cx - 84, ey - 68), (cx, ey - 74), (cx + 84, ey - 68)), 6, 14, 6, ink)
        _draw_tapered_stroke(d, _bezier_pts((S * 0.42, int(S * 0.71) + 6), (S * 0.50, int(S * 0.71) + 10), (S * 0.58, int(S * 0.71) + 6)), 8, 15, 8, ink)

    elif style == "anime_shock":
        for side, cx in ((-1, lx), (1, rx)):
            d.ellipse((cx - 116, ey - 112, cx + 116, ey + 112), fill=white)
            p0 = (cx - side * 116, ey - 10)
            p1 = (cx - side * 42, ey - 128)
            p2 = (cx + side * 62, ey - 128)
            p3 = (cx + side * 124, ey - 16)
            _draw_tapered_stroke(d, _bezier_pts(p0, p1, p2, p3, 24), 12, 32, 8, ink)
            _draw_tapered_stroke(d, _bezier_pts((cx - 66, ey + 100), (cx, ey + 112), (cx + 66, ey + 100)), 3, 9, 3, (36, 34, 44, 185))
            d.ellipse((cx - 52, ey - 50, cx + 52, ey + 54), fill=(72, 206, 255, 255), outline=(18, 66, 138, 255), width=10)
            d.ellipse((cx - 18, ey - 16, cx + 18, ey + 20), fill=(12, 24, 58, 255))
            d.ellipse((cx - 34, ey - 34, cx - 10, ey - 10), fill=white)
            _draw_sparkle(d, cx + 20, ey + 20, 15, (242, 253, 255, 245))
        _draw_tapered_stroke(d, _bezier_pts((lx - 96, ey - 138), (lx, ey - 178), (lx + 96, ey - 136)), 8, 16, 8, ink)
        _draw_tapered_stroke(d, _bezier_pts((rx - 96, ey - 136), (rx, ey - 178), (rx + 96, ey - 138)), 8, 16, 8, ink)
        m_anime_y = int(S * 0.71)
        d.ellipse((S * 0.40, m_anime_y - 24, S * 0.60, m_anime_y + 72), fill=(192, 42, 62, 255), outline=ink, width=18)
        d.chord((S * 0.44, m_anime_y + 20, S * 0.56, m_anime_y + 66), 0, 180, fill=(252, 134, 150, 255))
        _draw_sweat_drop(d, int(S * 0.86), int(S * 0.27), 1.35)

    else:
        for cx in (rlx + 8, rrx - 8):
            d.ellipse((cx - 30, rey - 52, cx + 30, rey + 52), fill=ink)
        pts = _bezier_pts((S * 0.34, rmy - 36), (S * 0.50, rmy + 84), (S * 0.66, rmy - 36), steps=26)
        _draw_tapered_stroke(d, pts, 14, 28, 14, ink)

    img = img.resize((size, size), Image.Resampling.LANCZOS)
    return _img_to_rgba(img)


def _load_official_roblox_face(png_path: str, size=512, zoom=1.18, y_shift=0.02) -> np.ndarray:
    """
    Load an official transparent Roblox catalog face decal PNG and frame it cleanly at 1:1 Roblox Studio
    R6 head scale (zoomed slightly to fill the curved face_wrap decal cleanly with crisp alpha!).
    """
    im = Image.open(png_path).convert("RGBA")
    # Clean near-zero alpha fringe noise without hurting smooth antialiasing
    arr = np.array(im, dtype=np.uint8)
    arr[arr[:, :, 3] < 8, 3] = 0
    im = Image.fromarray(arr, mode="RGBA")
    new_sz = int(round(size * zoom))
    im_scaled = im.resize((new_sz, new_sz), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - new_sz) // 2
    oy = (size - new_sz) // 2 + int(round(size * y_shift))
    canvas.paste(im_scaled, (ox, oy), im_scaled)
    return _img_to_rgba(canvas)


def _find_mouth_run(arr: np.ndarray, min_y=245):
    """Find the isolated lower vertical alpha run (mouth region) in a 512x512 face decal."""
    a = arr[:, :, 3] > 24
    row_has = a.any(axis=1)
    runs = []
    in_run = False
    s = 0
    for y in range(len(row_has)):
        if row_has[y] and not in_run:
            s = y
            in_run = True
        elif not row_has[y] and in_run:
            runs.append((s, y - 1))
            in_run = False
    if in_run:
        runs.append((s, len(row_has) - 1))
    mouth_runs = [r for r in runs if r[0] >= min_y]
    if not mouth_runs:
        return (340, 420, 256, 380)
    ry0, ry1 = mouth_runs[-1]
    xs = np.where(a[ry0:ry1 + 1, :].any(axis=0))[0]
    cx = int(round(0.5 * (int(xs[0]) + int(xs[-1])))) if len(xs) else 256
    cy = int(round(0.5 * (ry0 + ry1)))
    return (ry0, ry1, cx, cy)


def _crop_mouth_sprite(arr: np.ndarray, min_y=245) -> Image.Image:
    """Extract a crisp transparent mouth sprite directly from an official Roblox catalog face decal."""
    ry0, ry1, _, _ = _find_mouth_run(arr, min_y=min_y)
    a = arr[:, :, 3] > 16
    xs = np.where(a[max(0, ry0 - 2):min(arr.shape[0], ry1 + 3), :].any(axis=0))[0]
    x0 = max(0, int(xs[0]) - 2) if len(xs) else 150
    x1 = min(arr.shape[1], int(xs[-1]) + 3) if len(xs) else 362
    y0 = max(0, ry0 - 2)
    y1 = min(arr.shape[0], ry1 + 3)
    return Image.fromarray(arr[y0:y1, x0:x1], mode="RGBA")


def _make_roblox_round_o_mouth(donor_whistle: Image.Image, dark_interior=False) -> Image.Image:
    """Create a crisp Roblox-style 'O' viseme matching Roblox stroke weight."""
    if not dark_interior:
        return donor_whistle.copy()
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((50, 38, 206, 216), fill=(150, 28, 42, 255), outline=(16, 16, 20, 255), width=22)
    d.chord((72, 136, 184, 204), 0, 180, fill=(238, 108, 126, 255))
    return im.crop((34, 22, 222, 232))


def _make_roblox_deadpan_small_mouth() -> Image.Image:
    """Clean symmetric narrow parted Roblox mouth for deadpan/tired speech (never tilted)."""
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((44, 96, 212, 160), radius=24, fill=(142, 32, 44, 255), outline=(16, 16, 20, 255), width=18)
    d.line((62, 114, 194, 114), fill=(252, 252, 255, 245), width=12)
    return im.crop((28, 80, 228, 176))


def _make_anime_mouth_sprite(kind: str) -> Image.Image:
    """Crisp 2x supersampled anime Roblox mouth sprites matching Sora's exact ink stroke weight."""
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (18, 18, 24, 255)
    if kind == "small":
        # Narrow cool speaking parted mouth
        d.rounded_rectangle((66, 102, 190, 146), radius=22, fill=(182, 48, 68, 255), outline=ink, width=14)
        d.line((82, 114, 174, 114), fill=(255, 255, 255, 235), width=10)
    elif kind == "open":
        # Sharp anime shout / intense speak mouth
        d.ellipse((58, 72, 198, 186), fill=(182, 40, 62, 255), outline=ink, width=16)
        d.chord((74, 128, 182, 178), 0, 180, fill=(248, 136, 152, 255))
        d.line((82, 86, 174, 86), fill=(255, 255, 255, 245), width=12)
    elif kind == "round":
        # Sleek anime 'O' mouth ("Invierno", "¿Cómo?", "¿Tú?")
        d.ellipse((86, 82, 170, 174), fill=(182, 44, 66, 255), outline=ink, width=15)
        d.chord((98, 132, 158, 166), 0, 180, fill=(248, 138, 154, 255))
    else:
        # Closed sharp line
        _draw_tapered_stroke(d, _bezier_pts((74, 126), (128, 132), (182, 126)), 7, 15, 7, ink)
    return im.crop((40, 56, 216, 202)).resize((112, 92), Image.Resampling.LANCZOS)


def _compose_mouth_variant(base_arr: np.ndarray, mouth_sprite: Image.Image,
                           scale_w=1.0, scale_h=1.0, dy_off=0, min_y=245) -> np.ndarray:
    """
    Replace ONLY the mouth region of a 512x512 Roblox face decal while keeping 100% of eyes,
    eyebrows, highlights and cheek blush PIXEL-IDENTICAL (ZERO eye jumping during lip-sync!).
    """
    ry0, ry1, mcx, mcy = _find_mouth_run(base_arr, min_y=min_y)
    out = base_arr.copy()
    # Keep eyes & blush untouched; clear ONLY from just above the original mouth down
    clear_y = max(min_y - 6, ry0 - 4)
    out[clear_y:, :, :] = 0
    canvas = Image.fromarray(out, mode="RGBA")

    tw = max(24, int(round(mouth_sprite.size[0] * scale_w)))
    th = max(16, int(round(mouth_sprite.size[1] * scale_h)))
    ms = mouth_sprite.resize((tw, th), Image.Resampling.LANCZOS)

    # Center horizontally softly toward 256 so asymmetric smiles don't drift off-center
    cx = int(round(0.65 * 256 + 0.35 * mcx))
    cy = int(round(mcy + dy_off))
    # Clamp vertically so mouth never clips eyes above or bottom edge below
    top = max(clear_y + 2, min(504 - th, cy - th // 2))
    left = max(16, min(496 - tw, cx - tw // 2))
    canvas.alpha_composite(ms, (left, top))
    return _img_to_rgba(canvas)


def _make_pixel_locked_blink(base_arr: np.ndarray, min_y=245, brow_keep_y=0) -> np.ndarray:
    """
    Create a true natural Roblox blink variant for any official face:
    keeps the EXACT original mouth, cheek blush (and optionally high brows above brow_keep_y) untouched,
    and replaces ONLY the eyes with clean closed Roblox curved blink lines at the exact center of each eye!
    """
    ry0, _, _, _ = _find_mouth_run(base_arr, min_y=min_y)
    eye_bottom = max(100, ry0 - 12)
    a_eyes = base_arr[brow_keep_y:eye_bottom, :, 3] > 28
    ys, xs = np.where(a_eyes)
    if len(ys) == 0:
        return base_arr.copy()
    ys = ys + brow_keep_y
    # Find left-eye and right-eye centers separately
    l_mask = xs < 256
    r_mask = xs >= 256
    if not l_mask.any() or not r_mask.any():
        return base_arr.copy()
    lx, ly = float(np.median(xs[l_mask])), float(np.median(ys[l_mask]))
    rx, ry = float(np.median(xs[r_mask])), float(np.median(ys[r_mask]))
    ey_mid = 0.5 * (ly + ry)
    out = base_arr.copy()
    ey0 = max(brow_keep_y, int(ys.min()) - 4)
    ey1 = min(eye_bottom, int(ys.max()) + 4)
    out[ey0:ey1, :, :] = 0
    im = Image.fromarray(out, mode="RGBA")
    d = ImageDraw.Draw(im)
    ink = (18, 18, 22, 255)
    for cx in (lx, rx):
        pts = _bezier_pts((cx - 32, ey_mid + 6), (cx, ey_mid - 14), (cx + 32, ey_mid + 6), steps=18)
        _draw_tapered_stroke(d, pts, 6, 14, 6, ink)
    return _img_to_rgba(im)


def _build_lipsync_face_variants(faces: dict):
    """
    Generate pixel-locked official Roblox mouth viseme sets (`__m_closed`, `__m_small`, `__m_open`, `__m_round`)
    and mouth-locked blink (`__blink`) for every speaking face in the pilot!
    Uses REAL official Roblox catalog mouths extracted straight from faces_roblox/*.png!
    """
    # Extract genuine official Roblox mouth sprites from our official catalog decals
    m_smile = _crop_mouth_sprite(faces["rblx_smile"])
    m_friendly = _crop_mouth_sprite(faces["rblx_friendly"])
    m_joyful_open = _crop_mouth_sprite(faces["rblx_joyful"])
    m_grr_teeth = _crop_mouth_sprite(faces["rblx_grr"])
    m_shock_open = _crop_mouth_sprite(faces["rblx_shocked"])
    m_concerned = _crop_mouth_sprite(faces["rblx_concerned"])
    m_whistle = _crop_mouth_sprite(faces["rblx_whistle"])
    m_round_dark = _make_roblox_round_o_mouth(m_whistle, dark_interior=True)
    m_deadpan_small = _make_roblox_deadpan_small_mouth()
    m_deadpan = _crop_mouth_sprite(faces["rblx_not_sure"])

    # Clean anime Roblox mouths for Sora
    an_closed = _make_anime_mouth_sprite("closed")
    an_small = _make_anime_mouth_sprite("small")
    an_open = _make_anime_mouth_sprite("open")
    an_round = _make_anime_mouth_sprite("round")

    # Map each speaking face to its authentic mood profile:
    #   (closed_spec, small_spec, open_spec, round_spec, min_y)
    # where spec = None (keep original untouched face!) or (sprite, sw, sh, dy)
    profiles = {
        # Kiro's ICONIC SIGNATURE FACE: Official Roblox "Shiny Teeth" (20722130) — cocked brow + gleaming ✦ smile!
        "rblx_shiny_teeth": (
            (m_smile, 0.78, 0.74, -4),
            None,  # original untouched iconic Shiny Teeth ✦ sparkle grin!
            (m_joyful_open, 0.86, 0.84, -4),
            (m_round_dark, 0.56, 0.56, -4),
            245,
        ),
        # Official Roblox "Good Intentioned" (7317793) — warm tilted brows + cheeky tongue grin!
        "rblx_good_intentioned": (
            None,
            (m_friendly, 0.80, 0.76, -4),
            (m_joyful_open, 0.84, 0.80, -4),
            (m_round_dark, 0.54, 0.54, -4),
            250,
        ),
        # Official Roblox "Prankster" (20052135) — iconic LimitedU mischievous scheming grin!
        "rblx_prankster": (
            (m_smile, 0.78, 0.74, 0),
            (m_friendly, 0.80, 0.76, -2),
            None,  # original Prankster wide grin!
            (m_round_dark, 0.56, 0.56, -2),
            250,
        ),
        "rblx_goof": (
            None,
            (m_friendly, 0.80, 0.76, -4),
            (m_joyful_open, 0.84, 0.80, -4),
            (m_round_dark, 0.54, 0.54, -4),
            250,
        ),
        "rblx_mischievous": (
            None,
            (m_friendly, 0.80, 0.76, -4),
            (m_joyful_open, 0.84, 0.80, -4),
            (m_round_dark, 0.54, 0.54, -4),
            250,
        ),
        # Happy / Friendly / Charismatic Roblox faces (Kiro & Tomi)
        "rblx_friendly": (
            (m_smile, 0.78, 0.74, -8),
            None,  # original Friendly Smile crisp teeth grin!
            (m_joyful_open, 0.86, 0.84, -8),
            (m_round_dark, 0.56, 0.56, -8),
            260,
        ),
        "rblx_silly_fun": (
            None,
            (m_friendly, 0.82, 0.80, -4),
            (m_joyful_open, 0.86, 0.82, -4),
            (m_round_dark, 0.56, 0.56, -4),
            260,
        ),
        "rblx_sshh": (
            (m_smile, 0.72, 0.68, 4),
            (m_friendly, 0.74, 0.72, 2),
            None,  # original Super Super Happy Face open mouth!
            (m_round_dark, 0.52, 0.52, 2),
            290,  # preserve SSHF cheek blush (225..280)!
        ),
        "rblx_know_it_all": (
            None,
            (m_friendly, 0.82, 0.78, 2),
            (m_joyful_open, 0.84, 0.80, 2),
            (m_round_dark, 0.54, 0.54, 2),
            255,
        ),
        "rblx_smug": (
            None,
            (m_friendly, 0.80, 0.76, -2),
            (m_joyful_open, 0.82, 0.78, -2),
            (m_round_dark, 0.54, 0.54, -2),
            260,
        ),
        "rblx_awkward": (
            None,
            (m_grr_teeth, 0.82, 0.64, 4),
            (m_shock_open, 0.76, 0.68, 4),
            (m_round_dark, 0.50, 0.50, 4),
            260,
        ),
        # Intense / Challenging / Angry Roblox faces (Kiro challenge & combat)
        "rblx_grr": (
            (m_concerned, 0.76, 0.74, 8),
            None,  # original Grr! clenched teeth!
            (m_shock_open, 0.96, 0.88, 6),
            (m_round_dark, 0.58, 0.58, 6),
            245,
        ),
        "rblx_angry": (
            None,
            (m_grr_teeth, 0.88, 0.72, -2),
            (m_shock_open, 0.94, 0.86, -4),
            (m_round_dark, 0.56, 0.56, -4),
            260,
        ),
        # Panicked / Shouting / Worried Roblox faces (Tomi warnings & outrage)
        "rblx_shocked": (
            (m_concerned, 0.82, 0.80, 6),
            (m_shock_open, 0.78, 0.58, 6),
            None,  # original Shocked open shout mouth!
            (m_round_dark, 0.64, 0.66, 2),
            260,
        ),
        "rblx_concerned": (
            None,
            (m_shock_open, 0.72, 0.52, -4),
            (m_shock_open, 0.92, 0.84, -4),
            (m_round_dark, 0.58, 0.60, -4),
            260,
        ),
        # Deadpan / Dry Comedy / Exhausted Roblox faces (Kiro rank 300 & rank 299)
        "rblx_not_sure": (
            None,  # original flat deadpan line!
            (m_deadpan_small, 0.56, 0.44, 0),
            (m_shock_open, 0.64, 0.54, 0),
            (m_round_dark, 0.46, 0.46, 0),
            260,
        ),
        "rblx_stare": (
            None,
            (m_deadpan_small, 0.54, 0.42, 0),
            (m_shock_open, 0.62, 0.52, 0),
            (m_round_dark, 0.46, 0.46, 0),
            260,
        ),
        "rblx_tired": (
            None,
            (m_deadpan_small, 0.60, 0.48, 0),
            (m_shock_open, 0.72, 0.62, 0),
            (m_round_dark, 0.48, 0.48, 0),
            260,
        ),
        # Sora Anime Roblox UGC faces (100% locked anime eyes & brows!)
        "anime_cold": (
            None,
            (an_small, 0.92, 0.86, 4),
            (an_open, 0.94, 0.88, 6),
            (an_round, 0.86, 0.86, 6),
            320,
        ),
        "anime_angry": (
            None,
            (an_small, 0.96, 0.90, 4),
            (an_open, 1.04, 1.00, 6),
            (an_round, 0.92, 0.92, 6),
            320,
        ),
        "anime_shock": (
            (an_closed, 0.92, 0.92, -4),
            (an_small, 0.96, 0.92, -2),
            None,  # original anime_shock wide open mouth!
            (an_round, 1.00, 1.00, -2),
            320,
        ),
    }

    viseme_names = ("closed", "small", "open", "round")
    for base_key, (sp_c, sp_s, sp_o, sp_r, min_y) in profiles.items():
        if base_key not in faces:
            continue
        base_arr = faces[base_key]
        for vname, spec in zip(viseme_names, (sp_c, sp_s, sp_o, sp_r)):
            vkey = f"{base_key}__m_{vname}"
            if spec is None:
                faces[vkey] = base_arr
            else:
                spr, sw, sh, dy = spec
                faces[vkey] = _compose_mouth_variant(base_arr, spr, sw, sh, dy, min_y=min_y)
        # Also create pixel-locked blink preserving exact mouth (and high brows on Shiny Teeth / Good Intentioned!)
        if not base_key.startswith("anime_") and base_key not in ("rblx_sshh", "rblx_know_it_all", "rblx_prankster"):
            b_keep = 136 if base_key == "rblx_shiny_teeth" else (90 if base_key in ("rblx_good_intentioned", "rblx_mischievous") else 0)
            faces[f"{base_key}__blink"] = _make_pixel_locked_blink(base_arr, min_y=min_y, brow_keep_y=b_keep)


def generate_all_faces():
    # 1. Start with procedural anime/special fallback faces (Sora UGC anime + blink + star_eyes)
    proc_names = [
        "rblx_blink", "sweat_pain", "star_eyes", "mentor_wise",
        "anime_cold", "anime_talk", "anime_closed", "anime_shock", "anime_blush", "anime_angry",
    ]
    faces = {name: make_face(name, 512) for name in proc_names}

    # 2. Load ALL REAL OFFICIAL ROBLOX CATALOG FACE DECALS directly from piloto_1min/faces_roblox/*.png!
    official_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces_roblox")
    if os.path.isdir(official_dir):
        for fn in sorted(os.listdir(official_dir)):
            if fn.endswith(".png"):
                key = os.path.splitext(fn)[0]
                # Slightly tighter zoom for extra-wide faces (Man Face / SSHF / Tsundere / Prankster) so zero edge clipping!
                z = 1.06 if key in ("rblx_man", "rblx_sshh", "rblx_tsundere", "rblx_know_it_all", "rblx_prankster") else 1.22
                faces[key] = _load_official_roblox_face(os.path.join(official_dir, fn), size=512, zoom=z, y_shift=0.02)

    # 3. Generate pixel-locked lip-sync mouth visemes & natural blinks using REAL Roblox catalog mouths!
    _build_lipsync_face_variants(faces)

    # 4. Merge V10 Unified Modern Roblox UGC Expressive Face System (calibrated directly to @Baamcito!)
    from faces_baam_ugc import generate_baam_ugc_faces
    faces.update(generate_baam_ugc_faces())
    return faces


def make_workclock_cup_tex(letter="L", size=256) -> np.ndarray:
    """Crisp official Workclock Headphones (172309919) circular white earcup decal with sleek black L / R!"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((10, 10, size - 10, size - 10), fill=(246, 248, 252, 255), outline=(206, 210, 218, 255), width=8)
    f = ImageFont.truetype(FONT_BOLD, int(size * 0.52))
    bb = d.textbbox((0, 0), letter, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text(((size - tw) // 2 - bb[0], (size - th) // 2 - bb[1]), letter, fill=(24, 26, 32, 255), font=f)
    return _img_to_rgba(img)


def make_roblox_r_badge_tex(size=256) -> np.ndarray:
    """Authentic classic tilted silver-outlined crimson Roblox 'R' logo patch (for Red ROBLOX Scarf & R Caps!)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_HEAVY, int(size * 0.68))
    txt = "R"
    bb = d.textbbox((0, 0), txt, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx, ty = (size - tw) // 2 - bb[0], (size - th) // 2 - bb[1]
    # Crisp white/silver classic outline + bold crimson fill
    d.text((tx, ty), txt, fill=(220, 32, 42, 255), font=f, stroke_width=14, stroke_fill=(242, 245, 250, 255))
    img = img.rotate(-12, resample=Image.Resampling.BICUBIC)
    return _img_to_rgba(img)


# ---------------------------------------------------------------------------
# 2. SHADED ROBLOX UGC HAIR TEXTURE + AO-SHADED R6 CLOTHING TEXTURES
# ---------------------------------------------------------------------------
def make_hair_tex(size=256) -> np.ndarray:
    """
    Roblox UGC Anime Hair strand shading texture (multiplied by character hair tint color!):
    Vertical hair streaks + darker root -> glossy anime halo band at v=0.36 -> subtle soft tips!
    """
    arr = np.zeros((size, size, 4), dtype=np.float32)
    u = np.linspace(0, 1, size)[None, :]
    v = np.linspace(0, 1, size)[:, None]  # 0=root, 1=tip
    # Vertical shading gradient + crisp anime specular halo band around v=0.35
    base_v = 0.78 + 0.22 * np.sin(v * math.pi * 0.85)
    halo = 0.24 * np.exp(-((v - 0.34) / 0.09) ** 2)
    # Fine vertical hair-fiber streaks along u
    streaks = 0.06 * np.sin(u * 2 * math.pi * 7.0) + 0.04 * np.cos(u * 2 * math.pi * 13.0 + 0.8)
    val = np.clip(base_v + halo + streaks, 0.55, 1.0)
    arr[:, :, 0] = val * 255
    arr[:, :, 1] = val * 255
    arr[:, :, 2] = val * 255
    arr[:, :, 3] = 255
    return arr.astype(np.uint8)


def _apply_edge_ao(img: Image.Image, strength=0.14) -> Image.Image:
    """Bake subtle Roblox/Blender-style Ambient Occlusion darkening near limb seam borders."""
    arr = np.array(img.convert("RGBA"), dtype=np.float32)
    h, w, _ = arr.shape
    x = np.linspace(-1, 1, w)[None, :]
    y = np.linspace(-1, 1, h)[:, None]
    edge = np.maximum(np.abs(x) ** 6, np.abs(y) ** 6)
    ao = 1.0 - strength * edge
    arr[:, :, :3] = np.clip(arr[:, :, :3] * ao[:, :, None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def _clean_cloth(size, base_col, shade_strength=18):
    """Smooth, authentic Roblox Classic Shirt/Pants cloth shading (soft top-to-bottom fabric gradient + subtle side folds, ZERO jail-stripes!)."""
    arr = np.zeros((size, size, 4), dtype=np.float32)
    y = np.linspace(0, 1, size)[:, None]
    x = np.linspace(-1, 1, size)[None, :]
    # Subtle Roblox shirt torso shading: slightly brighter chest center, gentle lower waist crease
    grad = 1.0 + 0.05 * (1.0 - y) - 0.07 * (x * x)
    # Whisper-soft fabric wrinkle highlight near lower hem
    fold = 0.025 * np.sin(x * math.pi * 3.0) * np.exp(-((y - 0.76) / 0.14) ** 2)
    mul = grad + fold
    for ch in range(3):
        arr[:, :, ch] = np.clip(base_col[ch] * mul, 0, 255)
    arr[:, :, 3] = 255
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def generate_roblox_clothing():
    """Authentic Classic Roblox R6 Shirts & Pants (calibrated from ROBLOX Jacket 607785314, Black Jeans 144076760 & Guitar Tee 144076436!)."""
    S = 512
    out = {}

    def finish(im):
        return _img_to_rgba(_apply_edge_ao(im, 0.12))

    rblx_skin = (252, 214, 180, 255)

    # --- KIRO DUEL: Authentic Classic "ROBLOX Jacket" (607785314) + "Black Jeans" (144076760) + Classic Red/White Sneakers! ---
    j_blk = (30, 34, 42)
    j_trim = (52, 58, 70, 255)
    tee_w = (244, 246, 250, 255)
    red_acc = (214, 38, 46, 255)
    img = _clean_cloth(S, j_blk)
    d = ImageDraw.Draw(img)
    # Crisp open jacket front showing clean white inner tee + minimalist chest emblem + silver zipper tracks!
    d.rectangle((S * 0.30, 0, S * 0.70, S * 0.90), fill=tee_w)
    d.arc((S * 0.36, -S * 0.10, S * 0.64, S * 0.14), 0, 180, fill=(204, 210, 220, 255), width=8)
    # Subtle classic red-and-charcoal tilted square emblem on inner tee (classic Roblox streetwear vibe!)
    d.polygon([(S * 0.50, S * 0.32), (S * 0.57, S * 0.42), (S * 0.50, S * 0.52), (S * 0.43, S * 0.42)], fill=red_acc)
    d.polygon([(S * 0.50, S * 0.38), (S * 0.53, S * 0.42), (S * 0.50, S * 0.46), (S * 0.47, S * 0.42)], fill=tee_w)
    # Clean jacket lapels, zipper trim, pockets & ribbed waist hem
    d.rectangle((S * 0.28, 0, S * 0.32, S * 0.90), fill=(186, 192, 204, 255))
    d.rectangle((S * 0.68, 0, S * 0.72, S * 0.90), fill=(186, 192, 204, 255))
    d.line((S * 0.10, S * 0.76, S * 0.24, S * 0.66), fill=j_trim, width=8)
    d.line((S * 0.90, S * 0.76, S * 0.76, S * 0.66), fill=j_trim, width=8)
    d.rectangle((0, S * 0.88, S, S), fill=(22, 25, 32, 255))
    out["kiro_duel_torso"] = finish(img)

    img = _clean_cloth(S, j_blk)
    d = ImageDraw.Draw(img)
    # Clean sleeve ribbing + subtle crimson accent cuff line + warm classic Roblox hand!
    d.rectangle((0, S * 0.66, S, S * 0.70), fill=red_acc)
    d.rectangle((0, S * 0.70, S, S * 0.76), fill=(22, 25, 32, 255))
    d.rectangle((0, S * 0.76, S, S), fill=rblx_skin)
    out["kiro_duel_arm"] = finish(img)

    # Classic "Black Jeans" (144076760) + Crisp White & Red Roblox Sneakers!
    img = _clean_cloth(S, (38, 42, 52))
    d = ImageDraw.Draw(img)
    d.line((S * 0.50, 0, S * 0.50, S * 0.74), fill=(24, 28, 36, 255), width=6)
    d.arc((S * 0.04, S * 0.04, S * 0.36, S * 0.28), 0, 95, fill=(64, 70, 84, 255), width=5)
    d.arc((S * 0.64, S * 0.04, S * 0.96, S * 0.28), 85, 180, fill=(64, 70, 84, 255), width=5)
    # Classic Roblox sneakers (crisp red upper + white laces/tongue + crisp white sole!)
    d.rectangle((0, S * 0.74, S, S * 0.90), fill=(196, 36, 44, 255))
    d.rectangle((S * 0.34, S * 0.76, S * 0.66, S * 0.88), fill=tee_w)
    for ly in (0.78, 0.82, 0.86):
        d.line((S * 0.36, S * ly, S * 0.64, S * ly), fill=(190, 194, 204, 255), width=4)
    d.rectangle((0, S * 0.90, S, S), fill=tee_w)
    out["kiro_duel_leg"] = finish(img)

    # --- KIRO TRAIN: Authentic Classic Roblox Light-Grey Pullover Hoodie + Blue Denim Jeans! ---
    hd_col = (206, 212, 222)
    img = _clean_cloth(S, hd_col)
    d = ImageDraw.Draw(img)
    # Classic Roblox hoodie neckline, white drawstrings & front kangaroo pocket!
    d.arc((S * 0.30, -S * 0.14, S * 0.70, S * 0.18), 0, 180, fill=(142, 150, 164, 255), width=12)
    d.line((S * 0.42, S * 0.14, S * 0.41, S * 0.44), fill=(248, 250, 254, 255), width=10)
    d.line((S * 0.58, S * 0.14, S * 0.59, S * 0.44), fill=(248, 250, 254, 255), width=10)
    d.rounded_rectangle((S * 0.20, S * 0.58, S * 0.80, S * 0.88), radius=18, fill=(192, 198, 210, 255), outline=(146, 154, 168, 255), width=6)
    d.rectangle((0, S * 0.88, S, S), fill=(168, 174, 186, 255))
    out["kiro_train_torso"] = finish(img)

    img = _clean_cloth(S, hd_col)
    d = ImageDraw.Draw(img)
    d.rectangle((0, S * 0.70, S, S * 0.76), fill=(168, 174, 186, 255))
    d.rectangle((0, S * 0.76, S, S), fill=rblx_skin)
    out["kiro_train_arm"] = finish(img)

    img = _clean_cloth(S, (52, 74, 114))
    d = ImageDraw.Draw(img)
    d.line((S * 0.50, 0, S * 0.50, S * 0.74), fill=(36, 52, 84, 255), width=6)
    d.rectangle((0, S * 0.74, S, S * 0.90), fill=(44, 48, 56, 255))
    d.rectangle((0, S * 0.90, S, S), fill=tee_w)
    out["kiro_train_leg"] = finish(img)

    # --- SORA: Royal Rank-S Ice Hunter Uniform (layered navy coat, silver filigree, diamond frost crest & fur-trim winter boots!) ---
    img = _clean_cloth(S, (22, 36, 76))
    d = ImageDraw.Draw(img)
    silver, ice, gold_s = (228, 240, 252, 255), (108, 228, 255, 255), (242, 214, 128, 255)
    # High crisp collared V-neck with inner pearl turtleneck & glowing frost gem
    d.polygon([(S * 0.26, 0), (S * 0.74, 0), (S * 0.50, S * 0.24)], fill=(238, 246, 255, 255))
    d.polygon([(S * 0.30, 0), (S * 0.70, 0), (S * 0.50, S * 0.21)], fill=(14, 24, 52, 255), outline=silver, width=7)
    d.polygon([(S * 0.50, S * 0.08), (S * 0.54, S * 0.14), (S * 0.50, S * 0.20), (S * 0.46, S * 0.14)], fill=ice)
    # Sleek double-breasted diagonal silver-and-ice ceremonial sash + metallic buttons
    d.line((S * 0.08, 0, S * 0.92, S * 0.84), fill=silver, width=44)
    d.line((S * 0.08, 0, S * 0.92, S * 0.84), fill=ice, width=12)
    for by in (0.30, 0.44, 0.58):
        d.ellipse((S * 0.22 - 9, S * by - 9, S * 0.22 + 9, S * by + 9), fill=silver, outline=(62, 86, 130, 255), width=3)
        d.ellipse((S * 0.78 - 9, S * by - 9, S * 0.78 + 9, S * by + 9), fill=silver, outline=(62, 86, 130, 255), width=3)
    # Ornate dark-navy waist belt with glowing ice-crystal clasp + lower coat pleat lines
    d.rectangle((0, S * 0.72, S, S * 0.82), fill=(12, 20, 44, 255))
    d.rectangle((0, S * 0.72, S, S * 0.74), fill=silver)
    d.rectangle((0, S * 0.80, S, S * 0.82), fill=silver)
    d.rounded_rectangle((S * 0.42, S * 0.70, S * 0.58, S * 0.84), radius=8, fill=silver, outline=(48, 72, 114, 255), width=4)
    d.polygon([(S * 0.50, S * 0.73), (S * 0.54, S * 0.77), (S * 0.50, S * 0.81), (S * 0.46, S * 0.77)], fill=ice)
    d.rectangle((0, S * 0.90, S, S * 0.95), fill=silver)
    d.rectangle((0, S * 0.95, S, S), fill=ice)
    out["sora_torso"] = finish(img)

    img = _clean_cloth(S, (22, 36, 76))
    d = ImageDraw.Draw(img)
    # Royal shoulder trim, silver-and-ice winter cuffs & sleek half-gloves!
    d.rectangle((0, 0, S, S * 0.08), fill=silver)
    d.rectangle((0, S * 0.60, S, S * 0.64), fill=ice)
    d.rectangle((0, S * 0.64, S, S * 0.75), fill=silver)
    d.rectangle((0, S * 0.75, S, S), fill=(252, 232, 222, 255))
    # Elegant dark fingerless combat wristwrap
    d.rectangle((0, S * 0.75, S, S * 0.82), fill=(26, 40, 78, 255))
    out["sora_arm"] = finish(img)

    img = _clean_cloth(S, (18, 30, 64))
    d = ImageDraw.Draw(img)
    # Academy pleated skirt stripes + high frost-trimmed winter hunter boots!
    d.rectangle((0, S * 0.14, S, S * 0.20), fill=silver)
    d.rectangle((0, S * 0.24, S, S * 0.28), fill=ice)
    d.rectangle((0, S * 0.54, S, S * 0.62), fill=(232, 242, 252, 255))  # Frost fur boot cuff
    d.rectangle((0, S * 0.62, S, S * 0.66), fill=ice)
    d.rectangle((0, S * 0.66, S, S), fill=(16, 22, 38, 255))
    d.rectangle((0, S * 0.92, S, S), fill=silver)
    out["sora_leg"] = finish(img)

    # --- TOMI: Styled Roblox Varsity/Street Jacket over Striped Hoodie + Backpack Straps + Orange High-Tops! ---
    denim = (44, 88, 146)
    img = _clean_cloth(S, denim)
    d = ImageDraw.Draw(img)
    # Striped inner hoodie tee
    d.rectangle((S * 0.28, 0, S * 0.72, S * 0.90), fill=(242, 245, 250, 255))
    for sy in range(18, int(S * 0.88), 34):
        d.rectangle((S * 0.28, sy, S * 0.72, sy + 13), fill=(144, 166, 194, 255))
    # Crisp jacket lapels, silver zipper teeth & gold-orange varsity stripes!
    d.rectangle((S * 0.25, 0, S * 0.30, S * 0.90), fill=(246, 152, 36, 255))
    d.rectangle((S * 0.70, 0, S * 0.75, S * 0.90), fill=(246, 152, 36, 255))
    # Backpack straps cleanly over shoulders
    d.rectangle((S * 0.08, 0, S * 0.18, S * 0.86), fill=(36, 44, 58, 255))
    d.rectangle((S * 0.82, 0, S * 0.92, S * 0.86), fill=(36, 44, 58, 255))
    d.rectangle((S * 0.10, S * 0.44, S * 0.16, S * 0.50), fill=(230, 186, 62, 255))
    d.rectangle((S * 0.84, S * 0.44, S * 0.90, S * 0.50), fill=(230, 186, 62, 255))
    # Fun embroidered star patch on right chest pocket + ribbed waist hem
    d.rounded_rectangle((S * 0.73, S * 0.24, S * 0.94, S * 0.42), radius=8, fill=(32, 66, 114, 255), outline=(246, 186, 66, 255), width=5)
    d.rectangle((0, S * 0.88, S, S), fill=(28, 52, 86, 255))
    out["tomi_torso"] = finish(img)

    img = _clean_cloth(S, denim)
    d = ImageDraw.Draw(img)
    # Varsity double cuff stripes matching Tomi's signature traffic cone!
    d.rectangle((0, S * 0.62, S, S * 0.67), fill=(246, 152, 36, 255))
    d.rectangle((0, S * 0.67, S, S * 0.74), fill=(242, 245, 250, 255))
    d.rectangle((0, S * 0.74, S, S), fill=(250, 216, 184, 255))
    out["tomi_arm"] = finish(img)

    img = _clean_cloth(S, (48, 54, 66))
    d = ImageDraw.Draw(img)
    # Cargo pocket stitch + orange-and-white high-top sneakers!
    d.rounded_rectangle((S * 0.12, S * 0.34, S * 0.88, S * 0.56), radius=10, outline=(74, 82, 98, 255), width=6)
    d.rectangle((0, S * 0.72, S, S * 0.90), fill=(236, 108, 26, 255))
    d.rectangle((S * 0.34, S * 0.74, S * 0.66, S * 0.88), fill=tee_w)
    d.rectangle((0, S * 0.90, S, S), fill=tee_w)
    out["tomi_leg"] = finish(img)

    # --- MENTOR: Hidden-Master Academy Janitor (utility overalls, rolled plaid collar, belt & brass keyring!) ---
    img = _clean_cloth(S, (40, 82, 64))
    d = ImageDraw.Draw(img)
    # Warm cream collared shirt under dark-green utility vest/overalls
    d.polygon([(S * 0.28, 0), (S * 0.72, 0), (S * 0.50, S * 0.28)], fill=(238, 232, 216, 255))
    d.line((S * 0.28, 0, S * 0.50, S * 0.28), fill=(160, 146, 122, 255), width=6)
    d.line((S * 0.72, 0, S * 0.50, S * 0.28), fill=(160, 146, 122, 255), width=6)
    # Overall straps + brass buttons + chest utility pocket
    d.rectangle((S * 0.22, 0, S * 0.32, S * 0.36), fill=(30, 58, 46, 255))
    d.rectangle((S * 0.68, 0, S * 0.78, S * 0.36), fill=(30, 58, 46, 255))
    d.ellipse((S * 0.24, S * 0.30, S * 0.30, S * 0.36), fill=(224, 188, 66, 255))
    d.ellipse((S * 0.70, S * 0.30, S * 0.76, S * 0.36), fill=(224, 188, 66, 255))
    d.rounded_rectangle((S * 0.34, S * 0.38, S * 0.66, S * 0.58), radius=10, fill=(32, 66, 52, 255), outline=(74, 118, 96, 255), width=5)
    # Leather utility belt + brass buckle
    d.rectangle((0, S * 0.74, S, S * 0.84), fill=(76, 52, 30, 255))
    d.rounded_rectangle((S * 0.43, S * 0.72, S * 0.57, S * 0.86), radius=6, fill=(224, 184, 58, 255), outline=(120, 92, 24, 255), width=4)
    out["mentor_torso"] = finish(img)

    img = _clean_cloth(S, (218, 212, 196))
    d = ImageDraw.Draw(img)
    # Rolled-up shirt sleeves showing tanned forearms!
    d.rectangle((0, S * 0.42, S, S * 0.50), fill=(182, 174, 158, 255))
    d.rectangle((0, S * 0.50, S, S), fill=(238, 200, 170, 255))
    out["mentor_arm"] = finish(img)

    # --- 8 VARIED MODERN ROBLOX UGC STREETWEAR / ACADEMY OUTFITS FOR CROWD ---
    crowd_palettes = [
        ((198, 42, 48), (242, 244, 248)),   # 0: Classic Red Hoodie
        ((38, 126, 78), (242, 244, 248)),   # 1: Emerald Academy Hoodie
        ((232, 168, 34), (40, 44, 54)),     # 2: Gold Varsity Bomber
        ((38, 108, 186), (242, 244, 248)),  # 3: Royal Blue Jacket
        ((40, 44, 54), (220, 44, 52)),      # 4: Midnight ROBLOX Jacket
        ((134, 86, 178), (246, 240, 252)),  # 5: Lavender UGC Cardigan
        ((28, 146, 156), (242, 248, 250)),  # 6: Teal Street Track Jacket
        ((158, 34, 58), (236, 198, 86)),    # 7: Crimson Academy Blazer
    ]
    for idx, (main_c, trim_c) in enumerate(crowd_palettes):
        img = _clean_cloth(S, main_c)
        d = ImageDraw.Draw(img)
        if idx in (0, 1, 5):
            # Clean Roblox Pullover Hoodie / Cardigan
            d.arc((S * 0.30, -S * 0.12, S * 0.70, S * 0.16), 0, 180, fill=(*trim_c, 225), width=10)
            d.line((S * 0.42, S * 0.14, S * 0.42, S * 0.40), fill=(*trim_c, 255), width=8)
            d.line((S * 0.58, S * 0.14, S * 0.58, S * 0.40), fill=(*trim_c, 255), width=8)
            d.rounded_rectangle((S * 0.22, S * 0.60, S * 0.78, S * 0.88), radius=16, outline=(*trim_c, 170), width=6)
        elif idx == 7:
            # Academy Blazer with gold lapel + tie
            d.polygon([(S * 0.32, 0), (S * 0.68, 0), (S * 0.50, S * 0.38)], fill=(246, 248, 252, 255))
            d.polygon([(S * 0.46, S * 0.06), (S * 0.54, S * 0.06), (S * 0.50, S * 0.36)], fill=(*trim_c, 255))
            d.rectangle((0, S * 0.86, S, S), fill=(*trim_c, 255))
        else:
            # Clean Roblox Open Jacket / Track Top over Tee
            d.rectangle((S * 0.32, 0, S * 0.68, S * 0.90), fill=(*trim_c, 255))
            d.rectangle((0, S * 0.88, S, S), fill=(30, 34, 42, 255))
        out[f"crowd_torso_{idx}"] = finish(img)

        aimg = _clean_cloth(S, main_c)
        ad = ImageDraw.Draw(aimg)
        ad.rectangle((0, S * 0.66, S, S * 0.74), fill=(*trim_c, 255))
        ad.rectangle((0, S * 0.74, S, S), fill=rblx_skin)
        out[f"crowd_arm_{idx}"] = finish(aimg)

    return out


# ---------------------------------------------------------------------------
# 3. PROCEDURAL 3D ROBLOX ENVIRONMENT TEXTURES & PROPS
# ---------------------------------------------------------------------------
def make_brick_tex(size=512, base=(208, 190, 156), mortar=(112, 102, 82)) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (*mortar, 255))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(7)
    rows, cols = 8, 4
    rh, cw = size // rows, size // cols
    pad = 4
    for r in range(rows):
        off = (cw // 2) if (r % 2 == 1) else 0
        for c in range(-1, cols + 1):
            x0, y0 = c * cw + off + pad, r * rh + pad
            x1, y1 = (c + 1) * cw + off - pad, (r + 1) * rh - pad
            dv = int(rng.integers(-16, 17))
            col = tuple(int(np.clip(ch + dv, 0, 255)) for ch in base) + (255,)
            d.rounded_rectangle((x0, y0, x1, y1), radius=3, fill=col)
            hi = tuple(int(np.clip(ch + dv + 22, 0, 255)) for ch in base) + (255,)
            sh = tuple(int(np.clip(ch + dv - 22, 0, 255)) for ch in base) + (255,)
            d.line((x0 + 3, y0 + 2, x1 - 3, y0 + 2), fill=hi, width=3)
            d.line((x0 + 3, y1 - 2, x1 - 3, y1 - 2), fill=sh, width=3)
    return _img_to_rgba(img)


def make_wood_tex(size=512, base=(136, 90, 52)) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (74, 46, 26, 255))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(19)
    planks = 8
    ph = size // planks
    for p in range(planks):
        dv = int(rng.integers(-14, 15))
        col = tuple(int(np.clip(ch + dv, 0, 255)) for ch in base) + (255,)
        d.rectangle((0, p * ph + 3, size, (p + 1) * ph - 3), fill=col)
        for _ in range(12):
            y = int(rng.integers(p * ph + 6, (p + 1) * ph - 6))
            gc = tuple(int(np.clip(ch + dv - 18, 0, 255)) for ch in base) + (170,)
            d.line((0, y, size, y), fill=gc, width=2)
    return _img_to_rgba(img)


def make_stone_tile_tex(size=512, base=(186, 178, 166)) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (122, 116, 108, 255))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(51)
    n = 4
    s = size // n
    for r in range(n):
        for c in range(n):
            dv = int(rng.integers(-11, 12))
            col = tuple(int(np.clip(ch + dv, 0, 255)) for ch in base) + (255,)
            d.rectangle((c * s + 4, r * s + 4, (c + 1) * s - 4, (r + 1) * s - 4), fill=col)
    return _img_to_rgba(img)


def make_tally_board_tex(width=512, height=320) -> np.ndarray:
    """Green courtyard chalkboard covered in white chalk tally marks (exact 06_09m25s prop!)."""
    img = Image.new("RGBA", (width, height), (34, 62, 50, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((10, 10, width - 10, height - 10), outline=(108, 74, 42, 255), width=18)
    chalk = (236, 240, 232, 235)
    for row in range(3):
        for grp in range(6):
            gx = 46 + grp * 72
            gy = 48 + row * 78
            for k in range(4):
                d.line((gx + k * 12, gy, gx + k * 12, gy + 44), fill=chalk, width=5)
            d.line((gx - 6, gy + 38, gx + 42, gy + 6), fill=chalk, width=5)
    return _img_to_rgba(img)


def make_ice_tex(size=1024) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (164, 230, 255, 210))
    d = ImageDraw.Draw(img)
    cx = cy = size // 2
    for r, col in ((480, (136, 218, 255, 200)), (360, (176, 236, 255, 190)), (210, (218, 248, 255, 200))):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
    rng = np.random.default_rng(404)
    for k in range(22):
        ang = k * (2 * math.pi / 22) + rng.uniform(-0.08, 0.08)
        pts = [(cx, cy)]
        for step in range(1, 6):
            rad = step * 95 + rng.uniform(-18, 18)
            a2 = ang + rng.uniform(-0.10, 0.10)
            pts.append((cx + math.cos(a2) * rad, cy + math.sin(a2) * rad))
        d.line(pts, fill=(244, 253, 255, 240), width=6)
    d.ellipse((24, 24, size - 24, size - 24), outline=(232, 248, 255, 245), width=18)
    return _img_to_rgba(img)


def make_stained_glass_tex(size=512) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (30, 30, 38, 255))
    d = ImageDraw.Draw(img)
    palette = [(240, 54, 50), (254, 216, 40), (44, 206, 94), (50, 152, 254), (196, 70, 250)]
    rng = np.random.default_rng(33)
    cols, rows = 4, 8
    cw, rh = size // cols, size // rows
    for r in range(rows):
        for c in range(cols):
            col = palette[(r * 3 + c + int(rng.integers(0, 2))) % len(palette)] + (255,)
            d.rectangle((c * cw + 6, r * rh + 6, (c + 1) * cw - 6, (r + 1) * rh - 6), fill=col)
    d.ellipse((size * 0.2, size * 0.35, size * 0.8, size * 0.65), fill=(248, 52, 58, 255), outline=(255, 224, 60, 255), width=14)
    return _img_to_rgba(img)


def make_magic_circle_tex(size=1024) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (54, 52, 56, 255))
    d = ImageDraw.Draw(img)
    cx = cy = size // 2
    d.ellipse((14, 14, size - 14, size - 14), fill=(70, 68, 72, 255), outline=(40, 38, 42, 255), width=14)
    gold = (255, 226, 38, 255)
    d.ellipse((44, 44, size - 44, size - 44), outline=gold, width=18)
    d.ellipse((134, 134, size - 134, size - 134), outline=gold, width=14)
    r_mid = size * 0.415
    for k in range(24):
        ang = k * (2 * math.pi / 24)
        rx = cx + math.cos(ang) * r_mid
        ry = cy + math.sin(ang) * r_mid
        d.line((rx - 14, ry - 14, rx + 14, ry + 14), fill=gold, width=9)
        d.line((rx + 12, ry - 14, rx - 12, ry + 14), fill=gold, width=7)
        if k % 2 == 0:
            d.ellipse((rx - 9, ry - 9, rx + 9, ry + 9), fill=gold)
    d.ellipse((240, 240, size - 240, size - 240), outline=(90, 88, 94, 255), width=6)
    return _img_to_rgba(img)


def make_banner_tex(size=512) -> np.ndarray:
    img = Image.new("RGBA", (size, size), (186, 32, 44, 255))
    d = ImageDraw.Draw(img)
    gold = (248, 202, 54, 255)
    d.rectangle((22, 22, size - 22, size - 22), outline=gold, width=16)
    d.ellipse((size * 0.25, size * 0.22, size * 0.75, size * 0.62), fill=(118, 22, 50, 255), outline=gold, width=14)
    cx = size // 2
    d.polygon([(cx, size * 0.26), (cx + 16, size * 0.48), (cx - 16, size * 0.48)], fill=(246, 250, 255, 255))
    d.rectangle((cx - 42, size * 0.47, cx + 42, size * 0.51), fill=gold)
    d.rectangle((cx - 10, size * 0.51, cx + 10, size * 0.58), fill=gold)
    return _img_to_rgba(img)


def make_ranking_board_tex(after_duel=False, width=1024, height=768) -> np.ndarray:
    img = Image.new("RGBA", (width, height), (70, 68, 72, 255))
    d = ImageDraw.Draw(img)
    for y in range(0, height, 64):
        d.line((0, y, width, y), fill=(52, 50, 54, 255), width=4)
    f_big = ImageFont.truetype(FONT_SERIF, 76)
    f_med = ImageFont.truetype(FONT_SERIF, 42)
    f_sm = ImageFont.truetype(FONT_BOLD, 34)

    cx = width // 2
    d.ellipse((cx - 44, 16, cx + 44, 104), fill=(184, 32, 42, 255), outline=(248, 208, 56, 255), width=8)
    d.rectangle((cx - 6, 30, cx + 6, 86), fill=(252, 252, 255, 255))
    d.rectangle((cx - 22, 66, cx + 22, 74), fill=(248, 208, 56, 255))

    top_label = "1 · KAEL · A" if after_duel else "1 · SORA · S"
    d.rounded_rectangle((130, 118, width - 130, 252), radius=12, fill=(255, 208, 40, 255), outline=(194, 134, 18, 255), width=10)
    d.rounded_rectangle((146, 132, width - 146, 238), radius=8, outline=(255, 244, 156, 255), width=4)
    d.text((cx, 185), top_label, font=f_big, fill=(102, 64, 12, 255), anchor="mm")

    row1 = [("2 · SORA · S" if after_duel else "2 · KAEL"), "3 · SELENE", "4 · DORIAN"]
    for idx, txt in enumerate(row1):
        x0 = 42 + idx * 320
        d.rounded_rectangle((x0, 276, x0 + 298, 354), radius=8, fill=(214, 178, 72, 255), outline=(142, 110, 38, 255), width=6)
        d.text((x0 + 149, 315), txt, font=f_med, fill=(58, 42, 16, 255), anchor="mm")

    d.rectangle((42, 392, width - 42, 410), fill=(222, 180, 58, 255))

    bottom_entries = [
        ("298 · ELSA", (48, 56, 48, 255), (228, 234, 224, 255)),
        ("299 · KIRO" if after_duel else "299 · TOMI",
         (30, 118, 62, 255) if after_duel else (48, 56, 48, 255),
         (255, 236, 70, 255) if after_duel else (228, 234, 224, 255)),
        ("300 · TOMI" if after_duel else "300 · KIRO",
         (100, 44, 42, 255) if after_duel else (32, 106, 62, 255),
         (255, 212, 200, 255) if after_duel else (255, 236, 70, 255)),
    ]
    for idx, (txt, bg, fg) in enumerate(bottom_entries):
        y0 = 438 + idx * 102
        d.rounded_rectangle((220, y0, width - 220, y0 + 84), radius=10, fill=bg, outline=(218, 180, 62, 255), width=6)
        d.text((cx, y0 + 42), txt, font=f_med, fill=fg, anchor="mm")

    ax = width - 145
    ay = 480 if after_duel else 680
    arrow_col = (255, 238, 76, 255) if after_duel else (246, 246, 252, 255)
    d.polygon([(ax, ay - 38), (ax + 34, ay + 6), (ax + 14, ay + 6), (ax + 14, ay + 42),
               (ax - 14, ay + 42), (ax - 14, ay + 6), (ax - 34, ay + 6)], fill=arrow_col)
    if after_duel:
        d.text((ax, ay + 72), "+1", font=f_sm, fill=(255, 238, 76, 255), anchor="mm")

    return _img_to_rgba(img)


def make_sky_tex(night=False, width=1024, height=512) -> np.ndarray:
    px = np.zeros((height, width, 4), dtype=np.uint8)
    y = np.linspace(0, 1, height)[:, None]
    if not night:
        top = np.array([34, 132, 244], dtype=np.float32)
        bot = np.array([150, 214, 255], dtype=np.float32)
    else:
        top = np.array([10, 16, 44], dtype=np.float32)
        bot = np.array([34, 44, 86], dtype=np.float32)
    grad = top * (1 - y) + bot * y
    px[:, :, :3] = grad[:, None, :].astype(np.uint8)
    px[:, :, 3] = 255
    img = Image.fromarray(px, mode="RGBA")
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(88 if not night else 99)
    if not night:
        for _ in range(24):
            cx = int(rng.integers(40, width - 40))
            cy = int(rng.integers(60, int(height * 0.62)))
            rw = int(rng.integers(64, 142))
            rh = int(rng.integers(24, 50))
            d.ellipse((cx - rw, cy - rh, cx + rw, cy + rh), fill=(255, 255, 255, 232))
            d.ellipse((cx - rw * 0.6, cy - rh * 1.45, cx + rw * 0.5, cy + rh * 0.4), fill=(255, 255, 255, 240))
        img = img.filter(ImageFilter.GaussianBlur(radius=4))
    else:
        for _ in range(150):
            sx = int(rng.integers(0, width))
            sy = int(rng.integers(0, int(height * 0.72)))
            r = int(rng.integers(1, 3))
            d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(240, 246, 255, 240))
        d.ellipse((width * 0.72, 55, width * 0.72 + 80, 135), fill=(254, 250, 224, 255))
    return _img_to_rgba(img)


def make_speedlines_tex(width=960, height=540) -> np.ndarray:
    """Dramatic radial anime action speedlines overlay for climax hits & 'Invierno' freeze!"""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = width * 0.5, height * 0.5
    rng = np.random.default_rng(909)
    for k in range(56):
        ang = k * (2 * math.pi / 56) + rng.uniform(-0.03, 0.03)
        r_in = rng.uniform(height * 0.42, height * 0.60)
        r_out = width * 0.85
        da = rng.uniform(0.012, 0.026)
        p1 = (cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in)
        p2 = (cx + math.cos(ang - da) * r_out, cy + math.sin(ang - da) * r_out)
        p3 = (cx + math.cos(ang + da) * r_out, cy + math.sin(ang + da) * r_out)
        a = int(rng.integers(120, 215))
        d.polygon([p1, p2, p3], fill=(255, 255, 255, a))
    return _img_to_rgba(img)


# ---------------------------------------------------------------------------
# 4. 2x SUPERSAMPLED HUD & KINETIC SUBTITLE OVERLAY TEXTURES
# ---------------------------------------------------------------------------
def make_subtitle_tex(word: str, highlight: bool = False, width=900, height=220) -> np.ndarray:
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_HEAVY, 96 * S)
    cx, cy = (width * S) // 2, (height * S) // 2
    fill = (255, 44, 42, 255) if highlight else (255, 255, 255, 255)
    d.text((cx + 4 * S, cy + 7 * S), word, font=font, fill=(0, 0, 0, 180),
           stroke_width=14 * S, stroke_fill=(0, 0, 0, 180), anchor="mm")
    d.text((cx, cy), word, font=font, fill=fill,
           stroke_width=12 * S, stroke_fill=(10, 10, 14, 255), anchor="mm")
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_day_badge_tex(label: str, width=320, height=160) -> np.ndarray:
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 24 * S
    d.rounded_rectangle((pad, pad, width * S - pad, height * S - pad),
                        radius=18 * S, fill=(226, 234, 242, 250),
                        outline=(228, 34, 34, 255), width=10 * S)
    font = ImageFont.truetype(FONT_HEAVY, 54 * S)
    d.text(((width * S) // 2, (height * S) // 2), label, font=font, fill=(220, 26, 30, 255), anchor="mm")
    img = img.rotate(8.5, resample=Image.Resampling.BICUBIC, expand=False)
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_counter_badge_tex(title: str, value: str, width=300, height=160) -> np.ndarray:
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 14 * S
    d.rounded_rectangle((pad, pad, width * S - pad, height * S - pad),
                        radius=16 * S, fill=(22, 26, 24, 238),
                        outline=(236, 226, 178, 255), width=5 * S)
    f_lbl = ImageFont.truetype(FONT_BOLD, 24 * S)
    f_val = ImageFont.truetype(FONT_HEAVY, 58 * S)
    d.text(((width * S) // 2, int(height * S * 0.30)), title, font=f_lbl, fill=(238, 234, 212, 255), anchor="mm")
    d.text(((width * S) // 2, int(height * S * 0.67)), value, font=f_val, fill=(255, 255, 255, 255), anchor="mm")
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_timer_badge_tex(text: str, danger: bool = False, width=300, height=120) -> np.ndarray:
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 14 * S
    border = (255, 50, 50, 255) if danger else (122, 218, 255, 255)
    bg = (72, 14, 18, 242) if danger else (22, 32, 48, 238)
    d.rounded_rectangle((pad, pad, width * S - pad, height * S - pad),
                        radius=18 * S, fill=bg, outline=border, width=6 * S)
    font = ImageFont.truetype(FONT_HEAVY, 58 * S)
    d.text(((width * S) // 2, (height * S) // 2), text, font=font,
           fill=(255, 255, 255, 255), anchor="mm")
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_cta_badge_tex(text="SUSCRÍBETE", width=440, height=120) -> np.ndarray:
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 14 * S
    # Crisp shadow + vibrant YouTube red pill + white outline + crisp golden notification bell!
    d.rounded_rectangle((pad + 4 * S, pad + 6 * S, width * S - pad + 4 * S, height * S - pad + 6 * S),
                        radius=26 * S, fill=(10, 10, 16, 150))
    d.rounded_rectangle((pad, pad, width * S - pad, height * S - pad),
                        radius=26 * S, fill=(232, 24, 34, 252),
                        outline=(255, 255, 255, 255), width=6 * S)
    # Subtle glossy top highlight strip
    d.rounded_rectangle((pad + 10 * S, pad + 6 * S, width * S - pad - 10 * S, pad + 26 * S),
                        radius=14 * S, fill=(255, 110, 118, 90))
    # Crisp vector bell on left
    bx, by = int(68 * S), int((height * S) * 0.50)
    d.pieslice((bx - 22 * S, by - 24 * S, bx + 22 * S, by + 20 * S), 180, 360, fill=(255, 224, 68, 255), outline=(36, 20, 10, 255), width=4 * S)
    d.rectangle((bx - 24 * S, by - 2 * S, bx + 24 * S, by + 16 * S), fill=(255, 224, 68, 255), outline=(36, 20, 10, 255), width=4 * S)
    d.rounded_rectangle((bx - 30 * S, by + 12 * S, bx + 30 * S, by + 22 * S), radius=5 * S, fill=(255, 224, 68, 255), outline=(36, 20, 10, 255), width=4 * S)
    d.ellipse((bx - 8 * S, by + 20 * S, bx + 8 * S, by + 32 * S), fill=(255, 204, 44, 255), outline=(36, 20, 10, 255), width=3 * S)
    font = ImageFont.truetype(FONT_HEAVY, 42 * S)
    d.text((int(width * S * 0.56), (height * S) // 2), text, font=font, fill=(255, 255, 255, 255), anchor="mm")
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_vs_banner_tex(width=920, height=130) -> np.ndarray:
    """High-retention Hook Matchup Pill: '#300 KIRO   VS   #1 SORA · S'."""
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    W, H = width * S, height * S
    cy = H // 2
    # Left card: #300 KIRO (crimson/dark)
    d.rounded_rectangle((18 * S, 18 * S, int(W * 0.44), H - 18 * S), radius=20 * S,
                        fill=(26, 28, 38, 238), outline=(255, 206, 56, 255), width=6 * S)
    # Right card: #1 SORA · S (icy blue/navy)
    d.rounded_rectangle((int(W * 0.56), 18 * S, W - 18 * S, H - 18 * S), radius=20 * S,
                        fill=(18, 42, 82, 238), outline=(96, 226, 255, 255), width=6 * S)
    # Center glowing VS burst circle
    d.ellipse((W // 2 - 54 * S, cy - 54 * S, W // 2 + 54 * S, cy + 54 * S),
              fill=(236, 36, 44, 255), outline=(255, 232, 86, 255), width=7 * S)
    f_name = ImageFont.truetype(FONT_HEAVY, 36 * S)
    f_sub = ImageFont.truetype(FONT_BOLD, 22 * S)
    f_vs = ImageFont.truetype(FONT_HEAVY, 44 * S)
    d.text((int(W * 0.23), cy - 14 * S), "KIRO", font=f_name, fill=(255, 255, 255, 255), anchor="mm")
    d.text((int(W * 0.23), cy + 24 * S), "PUESTO #300", font=f_sub, fill=(255, 214, 72, 255), anchor="mm")
    d.text((int(W * 0.77), cy - 14 * S), "SORA", font=f_name, fill=(255, 255, 255, 255), anchor="mm")
    d.text((int(W * 0.77), cy + 24 * S), "RANGO S · #1", font=f_sub, fill=(112, 234, 255, 255), anchor="mm")
    d.text((W // 2, cy + 2 * S), "VS", font=f_vs, fill=(255, 246, 178, 255), anchor="mm")
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_eureka_bulb_tex(size=240) -> np.ndarray:
    """Crisp cartoon glowing golden Eureka lightbulb with comic rays (for L10 'Ahí lo entendí!')."""
    S = 2
    img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = size * S // 2, int(size * S * 0.46)
    # Soft outer golden glow
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((cx - 88 * S, cy - 88 * S, cx + 88 * S, cy + 88 * S), fill=(255, 226, 64, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=18 * S))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    # Crisp comic rays around bulb
    for k in range(8):
        ang = math.radians(-160 + k * 28.5)
        if 55 < math.degrees(ang) < 125:
            continue
        x0, y0 = cx + math.cos(ang) * 66 * S, cy + math.sin(ang) * 66 * S
        x1, y1 = cx + math.cos(ang) * 96 * S, cy + math.sin(ang) * 96 * S
        d.line((x0, y0, x1, y1), fill=(255, 238, 92, 255), width=9 * S)
    # Bulb glass + filament + screw base
    ink = (28, 24, 20, 255)
    d.ellipse((cx - 50 * S, cy - 52 * S, cx + 50 * S, cy + 44 * S), fill=(255, 234, 72, 255), outline=ink, width=8 * S)
    d.polygon([(cx - 32 * S, cy + 28 * S), (cx + 32 * S, cy + 28 * S),
               (cx + 22 * S, cy + 62 * S), (cx - 22 * S, cy + 62 * S)], fill=(255, 220, 56, 255))
    d.line((cx - 32 * S, cy + 28 * S, cx - 22 * S, cy + 62 * S), fill=ink, width=8 * S)
    d.line((cx + 32 * S, cy + 28 * S, cx + 22 * S, cy + 62 * S), fill=ink, width=8 * S)
    # White glossy glass specular + warm inner filament
    d.ellipse((cx - 32 * S, cy - 36 * S, cx - 8 * S, cy - 6 * S), fill=(255, 255, 236, 245))
    d.line((cx - 12 * S, cy + 42 * S, cx - 10 * S, cy + 2 * S, cx, cy + 12 * S, cx + 10 * S, cy + 2 * S, cx + 12 * S, cy + 42 * S),
           fill=(228, 124, 18, 255), width=5 * S)
    # Silver metallic socket
    d.rounded_rectangle((cx - 24 * S, cy + 56 * S, cx + 24 * S, cy + 88 * S), radius=8 * S,
                        fill=(178, 188, 202, 255), outline=ink, width=7 * S)
    d.line((cx - 20 * S, cy + 70 * S, cx + 20 * S, cy + 70 * S), fill=ink, width=5 * S)
    d.ellipse((cx - 12 * S, cy + 82 * S, cx + 12 * S, cy + 98 * S), fill=(96, 104, 118, 255), outline=ink, width=5 * S)
    return _img_to_rgba(img.resize((size, size), Image.Resampling.LANCZOS))


def make_comic_pop_tex(kind: str, width=260, height=200) -> np.ndarray:
    """Crisp anime/Roblox storytime reaction popups: 'shock_qm' (?!), 'anger' (anger vein), 'rank299' (+1 / #299)."""
    S = 2
    img = Image.new("RGBA", (width * S, height * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = width * S // 2, height * S // 2
    if kind == "shock_qm":
        # Classic manga spiky exclamation '?!'
        f = ImageFont.truetype(FONT_HEAVY, 126 * S)
        d.text((cx + 5 * S, cy + 6 * S), "?!", font=f, fill=(14, 14, 20, 210), stroke_width=14 * S, stroke_fill=(14, 14, 20, 210), anchor="mm")
        d.text((cx, cy), "?!", font=f, fill=(255, 224, 54, 255), stroke_width=12 * S, stroke_fill=(212, 28, 36, 255), anchor="mm")
    elif kind == "anger":
        # Classic red anime anger cross-vein mark
        r_col = (242, 34, 44, 255)
        w_out = (255, 255, 255, 255)
        for sx in (-1, 1):
            for sy in (-1, 1):
                pts = _bezier_pts((cx + sx * 12 * S, cy + sy * 62 * S),
                                  (cx + sx * 16 * S, cy + sy * 16 * S),
                                  (cx + sx * 62 * S, cy + sy * 12 * S), steps=14)
                _draw_tapered_stroke(d, pts, 14 * S, 24 * S, 14 * S, w_out)
                _draw_tapered_stroke(d, pts, 8 * S, 15 * S, 8 * S, r_col)
    elif kind == "rank299":
        # Comic stamp '+1 PUESTO' / '#299'
        d.rounded_rectangle((16 * S, 24 * S, width * S - 16 * S, height * S - 24 * S), radius=22 * S,
                            fill=(32, 28, 44, 240), outline=(255, 226, 72, 255), width=7 * S)
        f1 = ImageFont.truetype(FONT_HEAVY, 64 * S)
        f2 = ImageFont.truetype(FONT_BOLD, 28 * S)
        d.text((cx, cy - 18 * S), "#299", font=f1, fill=(255, 234, 86, 255), anchor="mm")
        d.text((cx, cy + 40 * S), "(SOLO +1)", font=f2, fill=(220, 226, 242, 255), anchor="mm")
        img = img.rotate(-6.5, resample=Image.Resampling.BICUBIC, expand=False)
    elif kind == "victory_101":
        d.rounded_rectangle((16 * S, 26 * S, width * S - 16 * S, height * S - 26 * S), radius=22 * S,
                            fill=(22, 134, 66, 244), outline=(255, 238, 102, 255), width=7 * S)
        f1 = ImageFont.truetype(FONT_HEAVY, 56 * S)
        d.text((cx, cy), "101 OK!", font=f1, fill=(255, 255, 255, 255), anchor="mm")
        img = img.rotate(5.0, resample=Image.Resampling.BICUBIC, expand=False)
    return _img_to_rgba(img.resize((width, height), Image.Resampling.LANCZOS))


def make_frost_vignette_tex(width=960, height=540) -> np.ndarray:
    """Translucent icy frost crystalline frame border for Sora's 'Invierno.' domain!"""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (x / (width - 1)) * 2.0 - 1.0
    ny = (y / (height - 1)) * 2.0 - 1.0
    edge = np.maximum(np.abs(nx), np.abs(ny))
    rad = np.sqrt(nx * nx * 0.72 + ny * ny * 0.95)
    # Crystalline noise modulation along border
    ang = np.arctan2(ny, nx)
    cryst = 0.08 * np.sin(ang * 14.0) + 0.05 * np.cos(ang * 29.0)
    a = np.clip((np.maximum(edge, rad * 0.85) + cryst - 0.68) / 0.34, 0.0, 1.0) ** 1.6
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = np.clip(170 + a * 78, 0, 255).astype(np.uint8)
    arr[:, :, 1] = np.clip(234 + a * 20, 0, 255).astype(np.uint8)
    arr[:, :, 2] = 255
    arr[:, :, 3] = np.clip(a * 175, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGBA")
    # Add sharp white-cyan corner ice crystal needles
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(717)
    for cx0, cy0, dx, dy in ((0, 0, 1, 1), (width, 0, -1, 1), (0, height, 1, -1), (width, height, -1, -1)):
        for _ in range(9):
            ln = rng.uniform(45, 130)
            a_deg = rng.uniform(8, 82)
            px = cx0 + dx * math.cos(math.radians(a_deg)) * ln
            py = cy0 + dy * math.sin(math.radians(a_deg)) * ln
            d.polygon([(cx0, cy0), (px, py), (cx0 + dx * 18, cy0 + dy * 8)], fill=(230, 250, 255, 145))
    return _img_to_rgba(img)


def make_gloom_lines_tex(width=960, height=540) -> np.ndarray:
    """Classic anime vertical purple-blue gloom despair bars descending from top edge (for Rank 300 / 299!)."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Soft dark-indigo top forehead gloom gradient
    for yy in range(int(height * 0.45)):
        a = int(125 * (1.0 - yy / (height * 0.45)) ** 1.5)
        d.line((0, yy, width, yy), fill=(26, 22, 56, a), width=1)
    # Crisp vertical anime gloom streaks near top corners & sides (keep center face/subtitles readable!)
    rng = np.random.default_rng(300)
    for x in list(range(24, int(width * 0.36), 26)) + list(range(int(width * 0.64), width - 20, 26)):
        h_line = int(rng.uniform(height * 0.22, height * 0.56))
        w_line = int(rng.integers(5, 11))
        for yy in range(0, h_line, 4):
            a = int(185 * (1.0 - yy / h_line) ** 1.3)
            d.rectangle((x, yy, x + w_line, min(h_line, yy + 4)), fill=(32, 28, 72, a))
    return _img_to_rgba(img)
