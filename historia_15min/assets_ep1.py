"""
EP1 (15-Minute Roblox Storytime) 2D Texture, Clothing, World Surface & High-Retention HUD Library.
All textures are 2x supersampled with baked Roblox R6 AO shading and bold legible typography.
"""
import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Reuse proven base generators from piloto_1min without mutating piloto_1min!
_WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PILOT_DIR = os.path.join(_WORKSPACE, "piloto_1min")
if _PILOT_DIR not in sys.path:
    sys.path.append(_PILOT_DIR)

from assets_2d import (
    FONT_BOLD,
    FONT_HEAVY,
    FONT_SERIF,
    _img_to_rgba,
    make_banner_tex,
    make_brick_tex,
    make_cta_badge_tex,
    make_day_badge_tex,
    make_eureka_bulb_tex,
    make_frost_vignette_tex,
    make_gloom_lines_tex,
    make_hair_tex,
    make_ice_tex,
    make_magic_circle_tex,
    make_roblox_r_badge_tex,
    make_speedlines_tex,
    make_stained_glass_tex,
    make_stone_tile_tex,
    make_subtitle_tex,
    make_timer_badge_tex,
    make_wood_tex,
    generate_roblox_clothing as _gen_pilot_clothing,
)


def _ao_frame(img: Image.Image, strength=34):
    """Subtle baked Ambient Occlusion border shading for crisp Roblox R6 plastic toy depth."""
    w, h = img.size
    arr = np.array(img, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    border = max(12.0, min(w, h) * 0.08)
    ao = np.clip(d / border, 0.0, 1.0)
    shade = 1.0 - (1.0 - ao) * (strength / 255.0)
    arr[..., :3] *= shade[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def _draw_star(d: ImageDraw.Draw, cx, cy, r_out, r_in, fill, outline=None, width=4):
    pts = []
    for i in range(10):
        a = math.radians(-90 + i * 36)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=fill)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


# ===========================================================================
# 1. BESPOKE 2X SUPERSAMPLED CLOTHING FOR ALL 7 EP1 CHARACTERS (+ 8 CROWD!)
# ===========================================================================
def generate_ep1_clothing() -> dict:
    pilot = _gen_pilot_clothing()
    out = {}
    # Keep 8 varied crowd outfits + Kiro's beloved signature streetwear look!
    for i in range(8):
        out[f"crowd_torso_{i}"] = pilot[f"crowd_torso_{i}"]
        out[f"crowd_arm_{i}"] = pilot[f"crowd_arm_{i}"]
    out["kiro_torso"] = pilot["kiro_duel_torso"]
    out["kiro_arm"] = pilot["kiro_duel_arm"]
    out["kiro_leg"] = pilot["kiro_duel_leg"]
    out["crowd_leg"] = pilot["tomi_leg"]

    # --- NUBE (Chaotic Anti-Gravity Girl: Teal & Coral Star Hoodie + Denim + Teal High-Tops!) ---
    im = Image.new("RGBA", (512, 512), (24, 152, 162, 255))
    d = ImageDraw.Draw(im)
    # Diagonal coral/white graphic stripe band across chest
    d.polygon([(0, 285), (512, 225), (512, 330), (0, 390)], fill=(246, 98, 108, 255))
    d.polygon([(0, 275), (512, 215), (512, 228), (0, 288)], fill=(248, 252, 255, 255))
    # Bright white hoodie collar & drawstrings
    d.rounded_rectangle((146, -12, 366, 78), radius=34, fill=(242, 248, 252, 255), outline=(14, 96, 106, 255), width=7)
    d.line([(212, 68), (206, 168)], fill=(255, 232, 102, 255), width=10)
    d.line([(300, 68), (306, 168)], fill=(255, 232, 102, 255), width=10)
    # Big cute white star emblem on chest
    _draw_star(d, 256, 244, 86, 38, fill=(255, 252, 236, 255), outline=(18, 86, 96, 255), width=8)
    _draw_star(d, 256, 244, 44, 20, fill=(255, 218, 66, 255))
    # Kangaroo hoodie pocket & bottom ribbed hem
    d.rounded_rectangle((112, 362, 400, 466), radius=24, fill=(18, 126, 138, 255), outline=(12, 84, 94, 255), width=6)
    d.rectangle((0, 472, 512, 512), fill=(242, 248, 252, 255))
    out["nube_torso"] = _img_to_rgba(_ao_frame(im, 32).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (24, 152, 162, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 170, 256, 228), fill=(246, 98, 108, 255))
    d.rectangle((0, 340, 256, 384), fill=(246, 250, 255, 255))
    d.rectangle((0, 384, 256, 512), fill=(252, 218, 192, 255))  # warm peach skin hands
    out["nube_arm"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (46, 62, 92, 255))  # dark teal-denim leggings
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 256, 150), fill=(58, 78, 118, 255))
    d.rectangle((0, 150, 256, 164), fill=(246, 98, 108, 255))
    d.rectangle((0, 372, 256, 512), fill=(26, 178, 188, 255))  # teal sneakers
    d.rectangle((0, 462, 256, 512), fill=(250, 252, 255, 255))
    d.rectangle((0, 396, 256, 424), fill=(246, 98, 108, 255))
    out["nube_leg"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    # --- BETO (Big-Hearted Chill Best Friend: Olive/Orange Varsity Jacket + 'B' Patch + Cargo Pants!) ---
    im = Image.new("RGBA", (512, 512), (62, 92, 56, 255))
    d = ImageDraw.Draw(im)
    # Crisp white inner tee + orange varsity collar stripes
    d.rectangle((210, 0, 302, 470), fill=(244, 240, 228, 255))
    for bx in (202, 310):
        d.rectangle((bx - 8, 0, bx + 8, 470), fill=(238, 124, 34, 255))
    for y in range(96, 440, 68):
        d.ellipse((244, y - 10, 268, y + 14), fill=(245, 198, 56, 255), outline=(42, 62, 38, 255), width=4)
    # Bold Varsity 'B' patch on chest
    d.rounded_rectangle((62, 110, 178, 232), radius=20, fill=(242, 122, 32, 255), outline=(252, 246, 230, 255), width=8)
    f_b = ImageFont.truetype(FONT_HEAVY, 96)
    d.text((120, 168), "B", font=f_b, fill=(255, 252, 242, 255), anchor="mm")
    # Lime-green jelly pin badge on opposite side!
    d.ellipse((346, 134, 426, 214), fill=(110, 236, 98, 255), outline=(26, 96, 38, 255), width=7)
    # Striped varsity waistband
    d.rectangle((0, 456, 512, 512), fill=(238, 124, 34, 255))
    d.rectangle((0, 476, 512, 492), fill=(252, 246, 230, 255))
    out["beto_torso"] = _img_to_rgba(_ao_frame(im, 34).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (236, 228, 208, 255))  # cream varsity sleeves
    d = ImageDraw.Draw(im)
    d.rectangle((0, 326, 256, 378), fill=(238, 124, 34, 255))
    d.rectangle((0, 346, 256, 360), fill=(62, 92, 56, 255))
    d.rectangle((0, 378, 256, 512), fill=(240, 198, 160, 255))  # warm tan skin hands
    out["beto_arm"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (76, 68, 56, 255))  # olive-khaki cargo pants
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((36, 146, 220, 258), radius=14, fill=(64, 56, 46, 255), outline=(44, 38, 30, 255), width=5)
    d.rectangle((0, 378, 256, 512), fill=(238, 118, 28, 255))  # chunky orange kicks
    d.rectangle((0, 462, 256, 512), fill=(250, 248, 240, 255))
    out["beto_leg"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    # --- MÍA (Rank-S Frost Strategist: Midnight Sapphire & Silver Tailored Coat + Cyan Crystal Crest!) ---
    im = Image.new("RGBA", (512, 512), (24, 38, 84, 255))
    d = ImageDraw.Draw(im)
    # Crisp snow-white V lapel collar + silver trim lines
    d.polygon([(128, 0), (384, 0), (256, 218)], fill=(236, 245, 255, 255))
    d.line([(128, 0), (256, 218), (384, 0)], fill=(142, 212, 255, 255), width=12)
    # Glowing diamond frost brooch at collar
    d.polygon([(256, 134), (294, 178), (256, 224), (218, 178)], fill=(86, 232, 255, 255), outline=(245, 252, 255, 255), width=7)
    # Elegant double-breasted silver buttons & waist sash
    for y in (260, 336):
        d.ellipse((166, y - 14, 194, y + 14), fill=(224, 236, 252, 255), outline=(14, 24, 56, 255), width=4)
        d.ellipse((318, y - 14, 346, y + 14), fill=(224, 236, 252, 255), outline=(14, 24, 56, 255), width=4)
    d.rectangle((0, 396, 512, 444), fill=(16, 26, 58, 255))
    d.rectangle((216, 388, 296, 452), fill=(214, 232, 252, 255), outline=(92, 218, 255, 255), width=6)
    d.rectangle((0, 482, 512, 512), fill=(112, 224, 255, 255))
    out["mia_torso"] = _img_to_rgba(_ao_frame(im, 34).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (26, 42, 92, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 322, 256, 376), fill=(236, 245, 255, 255))
    d.rectangle((0, 344, 256, 358), fill=(92, 218, 255, 255))
    d.rectangle((0, 376, 256, 512), fill=(252, 228, 214, 255))  # pale fair skin hands
    out["mia_arm"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (20, 30, 62, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 310, 256, 512), fill=(236, 245, 255, 255))  # tall frost-silver boots
    d.rectangle((0, 310, 256, 342), fill=(92, 218, 255, 255))
    d.rectangle((0, 472, 256, 512), fill=(26, 40, 78, 255))
    out["mia_leg"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    # --- DANTE (Rank-S Golden Legion Captain: Gleaming Welded Gold & Pearl-White Solar Armor!) ---
    im = Image.new("RGBA", (512, 512), (246, 242, 232, 255))
    d = ImageDraw.Draw(im)
    # Heavy welded golden breastplate!
    d.polygon([(34, 42), (478, 42), (440, 358), (256, 412), (72, 358)],
              fill=(238, 186, 46, 255), outline=(146, 98, 16, 255), width=10)
    # Bright specular gold highlight plate
    d.polygon([(82, 74), (430, 74), (398, 200), (114, 200)], fill=(255, 218, 86, 255))
    # Glowing crimson-gold Sun Crest in center
    d.ellipse((196, 128, 316, 248), fill=(214, 38, 38, 255), outline=(255, 234, 124, 255), width=10)
    _draw_star(d, 256, 188, 50, 22, fill=(255, 236, 118, 255))
    # Heavy riveted belt
    d.rectangle((0, 408, 512, 478), fill=(154, 28, 32, 255))
    d.rounded_rectangle((196, 398, 316, 486), radius=16, fill=(252, 202, 56, 255), outline=(128, 84, 12, 255), width=7)
    out["dante_torso"] = _img_to_rgba(_ao_frame(im, 34).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (242, 238, 228, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 256, 138), fill=(242, 192, 48, 255))
    d.rectangle((0, 254, 256, 392), fill=(238, 184, 42, 255), outline=(142, 92, 16, 255), width=6)  # heavy gold gauntlet!
    d.rectangle((0, 392, 256, 512), fill=(246, 212, 178, 255))
    out["dante_arm"] = _img_to_rgba(_ao_frame(im, 30).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (236, 232, 222, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 260, 256, 512), fill=(238, 186, 44, 255))  # welded heavy gold greaves (8kg!)
    d.rectangle((0, 260, 256, 288), fill=(198, 36, 38, 255))
    d.rectangle((0, 466, 256, 512), fill=(138, 92, 18, 255))
    out["dante_leg"] = _img_to_rgba(_ao_frame(im, 30).resize((128, 256), Image.Resampling.LANCZOS))

    # --- VEX (Shadow Assassin: Obsidian Leather + Neon-Violet Slash Accents!) ---
    im = Image.new("RGBA", (512, 512), (28, 24, 38, 255))
    d = ImageDraw.Draw(im)
    # Crossed dark assassin straps + glowing purple diagonal slash insignia
    d.polygon([(46, 0), (144, 0), (466, 430), (368, 430)], fill=(48, 36, 68, 255))
    d.polygon([(466, 0), (368, 0), (46, 430), (144, 430)], fill=(48, 36, 68, 255))
    d.line([(96, 84), (416, 336)], fill=(176, 74, 255, 255), width=14)
    d.line([(416, 84), (96, 336)], fill=(176, 74, 255, 255), width=14)
    d.polygon([(256, 152), (308, 210), (256, 268), (204, 210)], fill=(184, 82, 255, 255), outline=(242, 208, 255, 255), width=6)
    d.rectangle((0, 412, 512, 476), fill=(18, 14, 26, 255))
    d.rectangle((188, 420, 324, 468), fill=(162, 64, 248, 255))
    out["vex_torso"] = _img_to_rgba(_ao_frame(im, 34).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (30, 26, 42, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 286, 256, 378), fill=(158, 62, 244, 255))
    d.rectangle((0, 378, 256, 512), fill=(244, 214, 192, 255))
    out["vex_arm"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (24, 20, 34, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 336, 256, 366), fill=(166, 68, 250, 255))
    d.rectangle((0, 366, 256, 512), fill=(16, 14, 24, 255))
    out["vex_leg"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    # --- MAESTRO ROCCO (Guild Master: Deep Burgundy & Gold Ceremonial Jacket!) ---
    im = Image.new("RGBA", (512, 512), (112, 22, 34, 255))
    d = ImageDraw.Draw(im)
    d.polygon([(164, 0), (348, 0), (256, 194)], fill=(244, 236, 218, 255))
    # Gold braided ceremonial trim down front
    d.rectangle((236, 180, 276, 512), fill=(236, 188, 56, 255))
    for y in (224, 304, 384):
        d.line([(134, y), (378, y)], fill=(242, 198, 66, 255), width=14)
        d.ellipse((116, y - 16, 148, y + 16), fill=(255, 224, 96, 255))
        d.ellipse((364, y - 16, 396, y + 16), fill=(255, 224, 96, 255))
    d.rectangle((0, 444, 512, 488), fill=(52, 26, 22, 255))
    d.rounded_rectangle((208, 434, 304, 496), radius=12, fill=(246, 202, 62, 255))
    out["rocco_torso"] = _img_to_rgba(_ao_frame(im, 34).resize((256, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (112, 22, 34, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 326, 256, 378), fill=(240, 192, 56, 255))
    d.rectangle((0, 378, 256, 512), fill=(238, 198, 166, 255))
    out["rocco_arm"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    im = Image.new("RGBA", (256, 512), (42, 36, 40, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 366, 256, 512), fill=(58, 34, 22, 255))
    out["rocco_leg"] = _img_to_rgba(_ao_frame(im, 28).resize((128, 256), Image.Resampling.LANCZOS))

    return out


# ===========================================================================
# 2. 7 BESPOKE SKYBOXES + WORLD SURFACE TEXTURES + GUILD BOARDS + NEON SIGNS
# ===========================================================================
def make_sky_palette(mood: str) -> np.ndarray:
    """Rich 1024x512 procedural Roblox sky domes tailored to each of the 7 sets."""
    w, h = 1024, 512
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    palettes = {
        "sunset": ((32, 36, 92), (222, 102, 72), (255, 206, 114)),
        "guild": ((42, 126, 226), (118, 190, 252), (234, 244, 255)),
        "night_rain": ((10, 14, 34), (24, 26, 62), (44, 34, 86)),
        "harbor": ((36, 152, 232), (122, 214, 248), (242, 248, 234)),
        "lava": ((24, 8, 12), (108, 24, 14), (234, 96, 26)),
        "starlit": ((6, 10, 28), (16, 28, 66), (34, 58, 106)),
        "ice": ((14, 36, 78), (38, 118, 178), (156, 236, 255)),
    }
    c_top, c_mid, c_bot = [np.array(c, dtype=np.float32) for c in palettes[mood]]
    arr = np.zeros((h, w, 4), dtype=np.float32)
    t1 = np.clip(yy / 0.58, 0.0, 1.0)
    t2 = np.clip((yy - 0.58) / 0.42, 0.0, 1.0)
    rgb = np.where(yy < 0.58, c_top * (1 - t1) + c_mid * t1, c_mid * (1 - t2) + c_bot * t2)
    arr[..., :3] = rgb[:, None, :]
    arr[..., 3] = 255.0

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(abs(hash(mood)) % 100000)

    if mood == "sunset":
        # Glowing sunset sun disc + golden-peach puffy clouds
        d.ellipse((620, 220, 770, 370), fill=(255, 238, 174, 210))
        for _ in range(28):
            cx, cy = int(rng.integers(0, w)), int(rng.integers(120, 360))
            rx, ry = int(rng.integers(48, 130)), int(rng.integers(18, 40))
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 198, 146, 135))
    elif mood in ("guild", "harbor"):
        for _ in range(26):
            cx, cy = int(rng.integers(0, w)), int(rng.integers(60, 270))
            rx, ry = int(rng.integers(52, 132)), int(rng.integers(20, 42))
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 255, 255, 185))
    elif mood == "starlit":
        # Crisp starfield + glowing crescent moon!
        for _ in range(260):
            sx, sy = int(rng.integers(0, w)), int(rng.integers(6, 330))
            sr = int(rng.choice([1, 1, 2, 2, 3]))
            a = int(rng.integers(140, 255))
            d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(230, 242, 255, a))
        d.ellipse((690, 72, 782, 164), fill=(252, 246, 212, 255))
        d.ellipse((712, 64, 796, 152), fill=(12, 20, 48, 255))
    elif mood == "ice":
        # Flowing northern aurora cyan-emerald ribbons!
        for band in range(3):
            pts = []
            for x in range(0, w + 32, 32):
                y = 110 + band * 48 + math.sin(x * 0.012 + band * 1.4) * 34
                pts.append((x, y))
            d.line(pts, fill=(84, 255, 224, 120), width=26)
            d.line(pts, fill=(164, 255, 250, 140), width=10)
    elif mood == "lava":
        # Fiery drifting volcanic ash & glowing embers
        for _ in range(90):
            ex, ey = int(rng.integers(0, w)), int(rng.integers(140, 480))
            er = int(rng.integers(2, 6))
            d.ellipse((ex - er, ey - er, ex + er, ey + er), fill=(255, 186, 62, 210))
    elif mood == "night_rain":
        # Moody distant city neon haze glow at horizon
        for _ in range(18):
            bx = int(rng.integers(0, w))
            bw, bh = int(rng.integers(28, 70)), int(rng.integers(60, 170))
            d.rectangle((bx, 410 - bh, bx + bw, 460), fill=(18, 20, 46, 220))
            col = (84, 232, 255, 150) if rng.random() > 0.5 else (255, 92, 168, 150)
            for wy in range(420 - bh + 12, 440, 22):
                d.rectangle((bx + 8, wy, bx + bw - 8, wy + 8), fill=col)

    img = img.filter(ImageFilter.GaussianBlur(radius=1.5 if mood != "starlit" else 0.4))
    return _img_to_rgba(img)


def make_guild_marble_tex() -> np.ndarray:
    im = Image.new("RGBA", (512, 512), (236, 230, 214, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 512, 128):
        for x in range(0, 512, 128):
            c = (242, 236, 222, 255) if ((x // 128 + y // 128) % 2 == 0) else (222, 214, 196, 255)
            d.rectangle((x + 3, y + 3, x + 125, y + 125), fill=c, outline=(188, 164, 112, 255), width=3)
    # Subtle golden marble veins
    for k in range(12):
        pts = [(k * 45 % 512, 0), ((k * 45 + 90) % 512, 256), ((k * 45 + 40) % 512, 512)]
        d.line(pts, fill=(214, 184, 118, 95), width=4)
    return _img_to_rgba(im)


def make_lava_tex() -> np.ndarray:
    im = Image.new("RGBA", (512, 512), (244, 78, 16, 255))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(911)
    # Dark cooled basalt crust islands floating on bright molten magma!
    for _ in range(38):
        cx, cy = int(rng.integers(0, 512)), int(rng.integers(0, 512))
        rx, ry = int(rng.integers(24, 68)), int(rng.integers(18, 52))
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(52, 18, 14, 255), outline=(255, 196, 48, 255), width=6)
    for _ in range(28):
        cx, cy = int(rng.integers(0, 512)), int(rng.integers(0, 512))
        r = int(rng.integers(10, 26))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 234, 92, 235))
    im = im.filter(ImageFilter.GaussianBlur(radius=2.0))
    return _img_to_rgba(im)


def make_wet_asphalt_tex() -> np.ndarray:
    im = Image.new("RGBA", (512, 512), (32, 36, 48, 255))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(404)
    for _ in range(120):
        x, y = int(rng.integers(0, 512)), int(rng.integers(0, 512))
        w, h = int(rng.integers(12, 48)), int(rng.integers(6, 20))
        c = int(rng.integers(24, 52))
        d.rectangle((x, y, x + w, y + h), fill=(c, c + 4, c + 14, 180))
    # Subtle reflective neon puddle patches!
    for cx, cy, rx, ry, col in [
        (140, 180, 74, 42, (56, 178, 212, 95)),
        (360, 340, 82, 46, (218, 72, 134, 88)),
        (260, 110, 58, 32, (98, 232, 128, 76)),
    ]:
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)
    return _img_to_rgba(im.filter(ImageFilter.GaussianBlur(radius=2.2)))


def make_ocean_night_tex() -> np.ndarray:
    im = Image.new("RGBA", (512, 512), (12, 32, 68, 255))
    d = ImageDraw.Draw(im)
    for y in range(0, 512, 16):
        c = (18, 48, 94, 200) if (y // 16) % 2 == 0 else (28, 66, 122, 160)
        d.line([(0, y), (512, y + 6)], fill=c, width=6)
    rng = np.random.default_rng(314)
    for _ in range(70):
        x, y = int(rng.integers(0, 512)), int(rng.integers(0, 512))
        d.line([(x, y), (x + int(rng.integers(14, 44)), y)], fill=(192, 224, 255, 165), width=3)
    return _img_to_rgba(im)


def make_neon_sign_tex(title: str, sub: str, accent=(255, 86, 134)) -> np.ndarray:
    im = Image.new("RGBA", (768, 256), (18, 16, 32, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 12, 756, 244), radius=24, fill=(22, 18, 40, 255), outline=(*accent, 255), width=12)
    f1 = ImageFont.truetype(FONT_HEAVY, 78)
    f2 = ImageFont.truetype(FONT_BOLD, 38)
    d.text((384, 98), title, font=f1, fill=(255, 252, 240, 255), anchor="mm", stroke_width=5, stroke_fill=(*accent, 255))
    d.text((384, 186), sub, font=f2, fill=(116, 246, 255, 255), anchor="mm")
    return _img_to_rgba(im)


def make_ep1_guild_board_tex(after_win=False) -> np.ndarray:
    """Giant illuminated Guild Hall Ranking Board showing #1 Legión Dorada vs #99 Los Sobras (or Campeones!)."""
    im = Image.new("RGBA", (1024, 640), (18, 22, 38, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((14, 14, 1010, 626), radius=28, fill=(20, 26, 46, 255), outline=(244, 198, 66, 255), width=14)
    f_hdr = ImageFont.truetype(FONT_HEAVY, 54)
    f_row = ImageFont.truetype(FONT_HEAVY, 44)
    f_sub = ImageFont.truetype(FONT_BOLD, 34)
    title = "COPA DE LOS 5 REINOS · FINAL" if after_win else "RANKING DE GREMIOS · 5 REINOS"
    d.text((512, 74), title, font=f_hdr, fill=(255, 222, 92, 255), anchor="mm")
    d.line([(64, 120), (960, 120)], fill=(244, 198, 66, 210), width=5)

    if not after_win:
        rows = [
            ("#1", "LEGIÓN DORADA", "99,990 PTS", (255, 214, 64, 255)),
            ("#2", "ESCUADRÓN ESCARCHA", "84,200 PTS", (116, 226, 255, 255)),
            ("#3", "SOMBRAS DEL SUR", "79,500 PTS", (196, 124, 255, 255)),
            ("...", "95 GREMIOS MÁS", "---", (150, 160, 188, 255)),
            ("#99", "LOS SOBRAS (KIRO)", "0 PTS", (255, 92, 96, 255)),
        ]
    else:
        rows = [
            ("#1", "LOS SOBRAS (CAMPEÓN!)", "COPA 5 REINOS", (110, 255, 134, 255)),
            ("#2", "LEGIÓN DORADA", "ELIMINADO", (255, 206, 86, 255)),
            ("S+", "INTERCAMBIO DE BOLSILLO", "RANGO S+", (102, 236, 255, 255)),
            ("🚫", "ESTADO TEMPORADA 2:", "BANEADA (5g!)", (255, 76, 86, 255)),
        ]

    y = 178
    for rk, name, pts, col in rows:
        bg = (42, 26, 36, 255) if rk in ("#99", "🚫") else ((22, 54, 40, 255) if after_win and rk == "#1" else (28, 36, 62, 255))
        d.rounded_rectangle((56, y - 34, 968, y + 36), radius=16, fill=bg, outline=col, width=4)
        d.text((112, y), rk, font=f_row, fill=col, anchor="mm")
        d.text((200, y), name, font=f_sub, fill=(252, 252, 255, 255), anchor="lm")
        d.text((938, y), pts, font=f_sub, fill=col, anchor="rm")
        y += 92

    return _img_to_rgba(im)


def make_roulette_tex() -> np.ndarray:
    """Colorful 512x512 Roulette of Skills wheel texture (mostly S/A/B gold/cyan, tiny cursed red F wedge!)."""
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    wedges = [
        ("S", (255, 208, 48, 255)),
        ("A", (82, 206, 255, 255)),
        ("B", (110, 224, 118, 255)),
        ("A", (176, 108, 255, 255)),
        ("S", (255, 162, 46, 255)),
        ("B", (82, 206, 255, 255)),
        ("C", (246, 134, 92, 255)),
        ("F", (214, 42, 52, 255)),
    ]
    n = len(wedges)
    f = ImageFont.truetype(FONT_HEAVY, 56)
    for i, (lbl, col) in enumerate(wedges):
        a0 = i * (360.0 / n)
        a1 = (i + 1) * (360.0 / n)
        d.pieslice((16, 16, 496, 496), a0, a1, fill=col, outline=(24, 24, 34, 255), width=8)
        am = math.radians(0.5 * (a0 + a1))
        tx = 256 + math.cos(am) * 164
        ty = 256 + math.sin(am) * 164
        d.text((tx, ty), lbl, font=f, fill=(255, 255, 255, 255), anchor="mm", stroke_width=6, stroke_fill=(20, 20, 28, 255))
    d.ellipse((196, 196, 316, 316), fill=(32, 34, 48, 255), outline=(255, 218, 86, 255), width=10)
    return _img_to_rgba(im)


# ===========================================================================
# 3. BESPOKE EP1 HIGH-RETENTION HUD & COMIC POP-UP OVERLAYS (2X SUPERSAMPLED)
# ===========================================================================
def make_ep1_vs_banner_tex() -> np.ndarray:
    im = Image.new("RGBA", (1500, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Left crimson-teal card (#99 LOS SOBRAS)
    d.polygon([(30, 56), (685, 56), (635, 264), (10, 264)], fill=(22, 38, 66, 238), outline=(74, 236, 216, 255), width=10)
    # Right gold-crimson card (#1 LEGIÓN DORADA)
    d.polygon([(865, 56), (1490, 56), (1470, 264), (815, 264)], fill=(66, 24, 22, 238), outline=(255, 206, 56, 255), width=10)
    # Center VS starburst
    _draw_star(d, 750, 160, 118, 68, fill=(255, 208, 42, 255), outline=(24, 18, 26, 255), width=10)
    f_vs = ImageFont.truetype(FONT_HEAVY, 86)
    f_big = ImageFont.truetype(FONT_HEAVY, 52)
    f_sub = ImageFont.truetype(FONT_BOLD, 34)
    d.text((750, 158), "VS", font=f_vs, fill=(255, 255, 255, 255), anchor="mm", stroke_width=8, stroke_fill=(26, 16, 20, 255))
    d.text((336, 128), "LOS SOBRAS", font=f_big, fill=(104, 250, 232, 255), anchor="mm", stroke_width=6, stroke_fill=(12, 18, 32, 255))
    d.text((336, 202), "GREMIO #99 · RANGO F", font=f_sub, fill=(246, 250, 255, 255), anchor="mm")
    d.text((1162, 128), "LEGIÓN DORADA", font=f_big, fill=(255, 218, 72, 255), anchor="mm", stroke_width=6, stroke_fill=(28, 12, 12, 255))
    d.text((1162, 202), "GREMIO #1 · RANGO S", font=f_sub, fill=(255, 238, 202, 255), anchor="mm")
    return _img_to_rgba(im.resize((960, 205), Image.Resampling.LANCZOS))


def make_skill_card_tex() -> np.ndarray:
    """Clean Roblox RPG ability rule callout card: INTERCAMBIO DE BOLSILLO | <500g | 10m | 10s."""
    im = Image.new("RGBA", (920, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((16, 16, 904, 224), radius=34, fill=(18, 26, 48, 236), outline=(88, 232, 255, 255), width=10)
    d.rounded_rectangle((36, 36, 206, 204), radius=24, fill=(214, 44, 58, 255), outline=(255, 228, 102, 255), width=6)
    f_rk = ImageFont.truetype(FONT_HEAVY, 92)
    f_t = ImageFont.truetype(FONT_HEAVY, 44)
    f_s = ImageFont.truetype(FONT_BOLD, 34)
    d.text((121, 118), "F", font=f_rk, fill=(255, 255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(44, 12, 16, 255))
    d.text((548, 86), "INTERCAMBIO DE BOLSILLO", font=f_t, fill=(255, 236, 108, 255), anchor="mm")
    d.text((548, 158), "PESO < 500g  ·  ALCANCE 10m  ·  CD 10s", font=f_s, fill=(142, 244, 255, 255), anchor="mm")
    return _img_to_rgba(im.resize((610, 160), Image.Resampling.LANCZOS))


def make_location_bar_tex(title: str) -> np.ndarray:
    """Sleek animated Roblox storytime location lower-third pill."""
    im = Image.new("RGBA", (1120, 148), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((16, 16, 1104, 132), radius=28, fill=(14, 18, 34, 226), outline=(255, 208, 66, 255), width=8)
    d.rounded_rectangle((30, 34, 54, 114), radius=10, fill=(76, 238, 255, 255))
    f = ImageFont.truetype(FONT_HEAVY, 44)
    d.text((82, 74), title.upper(), font=f, fill=(255, 255, 255, 255), anchor="lm", stroke_width=4, stroke_fill=(12, 14, 26, 255))
    return _img_to_rgba(im.resize((740, 98), Image.Resampling.LANCZOS))


def make_pill_badge_tex(text: str, bg=(20, 28, 52), border=(255, 208, 66), fg=(255, 246, 198)) -> np.ndarray:
    im = Image.new("RGBA", (780, 168), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((16, 18, 764, 150), radius=34, fill=(*bg, 236), outline=(*border, 255), width=10)
    f = ImageFont.truetype(FONT_HEAVY, 50)
    d.text((390, 84), text, font=f, fill=(*fg, 255), anchor="mm", stroke_width=6, stroke_fill=(16, 16, 24, 255))
    return _img_to_rgba(im.resize((520, 112), Image.Resampling.LANCZOS))


def make_item_callout_tex(label: str) -> np.ndarray:
    """Glowing lime-green Chekhov's Gun item card (GOMITA 150g)."""
    im = Image.new("RGBA", (680, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((16, 16, 664, 204), radius=34, fill=(18, 42, 26, 238), outline=(116, 255, 118, 255), width=10)
    # Glowing bouncy jelly sphere icon on left
    d.ellipse((46, 48, 172, 174), fill=(102, 248, 112, 255), outline=(232, 255, 232, 255), width=7)
    d.ellipse((72, 68, 114, 102), fill=(242, 255, 244, 220))
    f1 = ImageFont.truetype(FONT_HEAVY, 46)
    f2 = ImageFont.truetype(FONT_BOLD, 34)
    d.text((414, 84), label, font=f1, fill=(255, 255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(14, 34, 18, 255))
    d.text((414, 148), "PESO EXACTO: 150g (<500g!)", font=f2, fill=(138, 255, 146, 255), anchor="mm")
    return _img_to_rgba(im.resize((460, 148), Image.Resampling.LANCZOS))


def make_ep1_pop_tex(kind: str) -> np.ndarray:
    """Punchy manga/Roblox comic pop-up stickers (swap, qm, anger, banned, win)."""
    im = Image.new("RGBA", (640, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if kind == "swap":
        _draw_star(d, 320, 160, 150, 98, fill=(64, 234, 255, 255), outline=(16, 24, 48, 255), width=12)
        f = ImageFont.truetype(FONT_HEAVY, 82)
        d.text((320, 160), "SWAP!", font=f, fill=(255, 246, 86, 255), anchor="mm", stroke_width=10, stroke_fill=(18, 22, 42, 255))
    elif kind == "qm":
        f = ImageFont.truetype(FONT_HEAVY, 210)
        d.text((320, 160), "?!", font=f, fill=(255, 224, 56, 255), anchor="mm", stroke_width=16, stroke_fill=(24, 16, 32, 255))
    elif kind == "anger":
        # Classic 4-corner anime anger vein symbol!
        cx, cy = 320, 160
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            pts = [(cx + sx * 92, cy + sy * 28), (cx + sx * 30, cy + sy * 30), (cx + sx * 28, cy + sy * 92)]
            d.line(pts, fill=(24, 10, 14, 255), width=34, joint="curve")
            d.line(pts, fill=(248, 42, 56, 255), width=18, joint="curve")
    elif kind == "banned":
        d.rounded_rectangle((22, 48, 618, 272), radius=28, fill=(196, 24, 38, 246), outline=(255, 224, 86, 255), width=12)
        f1 = ImageFont.truetype(FONT_HEAVY, 78)
        f2 = ImageFont.truetype(FONT_BOLD, 44)
        d.text((320, 124), "BANEADA!", font=f1, fill=(255, 255, 255, 255), anchor="mm", stroke_width=8, stroke_fill=(44, 8, 12, 255))
        d.text((320, 214), "NERF: MÁXIMO 5 GRAMOS", font=f2, fill=(255, 236, 118, 255), anchor="mm")
    elif kind == "win":
        d.rounded_rectangle((22, 48, 618, 272), radius=30, fill=(248, 192, 34, 248), outline=(255, 252, 230, 255), width=12)
        f1 = ImageFont.truetype(FONT_HEAVY, 68)
        f2 = ImageFont.truetype(FONT_BOLD, 40)
        d.text((320, 128), "¡CAMPEONES!", font=f1, fill=(255, 255, 255, 255), anchor="mm", stroke_width=9, stroke_fill=(68, 34, 8, 255))
        d.text((320, 214), "COPA DE LOS 5 REINOS", font=f2, fill=(58, 26, 8, 255), anchor="mm")
    else:
        f = ImageFont.truetype(FONT_HEAVY, 80)
        d.text((320, 160), kind.upper(), font=f, fill=(255, 255, 255, 255), anchor="mm", stroke_width=8, stroke_fill=(20, 20, 28, 255))
    return _img_to_rgba(im.resize((420, 210), Image.Resampling.LANCZOS))
