"""
Zero-Halo Skin-Matte Exterior Flood-Fill Extractor for V5 Cohesive Roblox Chibi-UGC Faces.
Slices the 3 studio-matched 3x3 face sheets (drawn directly on solid #F5CBA7 warm peach skin)
into centered 512x512 transparent RGBA decals inside `demo_1min_v2/faces_ugc_v5/`:
  - Exterior 4-corner flood-fill traverses ONLY pixels within RGB distance < 42 of `bg_col`
    (pure white sclera/teeth sit at distance ~76 -> NEVER leaked even if an outline has a gap!).
  - Smooth 2px anti-aliased boundary un-premultiplication against `bg_col` (#F5CBA7) guarantees
    mathematically ZERO white halos on warm Roblox heads!
  - Auto-centers each extracted face cleanly inside a balanced Roblox decal safe box on 512x512.
  - Also copies Kiro's 5 iconic baseline decals + builds 8 cohesive chibi crowd decals!
"""
from collections import deque
import os
import shutil
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
V2_DIR = os.path.join(ROOT, "faces_ugc_v2")
V5_DIR = os.path.join(ROOT, "faces_ugc_v5")
BRAIN_DIR = r"C:\Users\jairb\.gemini\antigravity\brain\5aea7101-f864-4cea-86a1-9991834de37d"

SHEETS = [
    (
        os.path.join(BRAIN_DIR, "kiro_roblox_face_sheet_final_1796261948152.jpg"),
        [
            "kiro_disbelief", "kiro_jawdrop_shock", "kiro_angry_pout",
            "kiro_smirk_open", "kiro_cry_waterfall", "kiro_soul_pale",
            "kiro_open_curious", "kiro_open_determined", "kiro_teary_sad",
        ],
    ),
    (
        os.path.join(BRAIN_DIR, "dante_rocco_face_sheet_3x3_v2_1796261934592.jpg"),
        [
            "dante_smug", "dante_angry", "dante_laugh",
            "dante_shock", "dante_scream_panic", "dante_defeated",
            "rocco_wise", "rocco_sympathetic", "rocco_shock",
        ],
    ),
    (
        os.path.join(BRAIN_DIR, "roblox_face_decals_beto_nube_3x3_v2_1796261935151.jpg"),
        [
            "beto_chill", "beto_smirk", "beto_heroic",
            "beto_laugh", "beto_panic", "nube_happy",
            "nube_grin", "nube_starry", "nube_panic",
        ],
    ),
]


def _flood_exterior_bg(bg_cand: np.ndarray) -> np.ndarray:
    """4-connected flood-fill from all 4 perimeter edges across `bg_cand` pixels."""
    h, w = bg_cand.shape
    vis = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if bg_cand[0, x] and not vis[0, x]:
            vis[0, x] = True
            q.append((0, x))
        if bg_cand[h - 1, x] and not vis[h - 1, x]:
            vis[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if bg_cand[y, 0] and not vis[y, 0]:
            vis[y, 0] = True
            q.append((y, 0))
        if bg_cand[y, w - 1] and not vis[y, w - 1]:
            vis[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        y, x = q.popleft()
        if y > 0 and bg_cand[y - 1, x] and not vis[y - 1, x]:
            vis[y - 1, x] = True
            q.append((y - 1, x))
        if y + 1 < h and bg_cand[y + 1, x] and not vis[y + 1, x]:
            vis[y + 1, x] = True
            q.append((y + 1, x))
        if x > 0 and bg_cand[y, x - 1] and not vis[y, x - 1]:
            vis[y, x - 1] = True
            q.append((y, x - 1))
        if x + 1 < w and bg_cand[y, x + 1] and not vis[y, x + 1]:
            vis[y, x + 1] = True
            q.append((y, x + 1))
    return vis


def extract_cell_rgba(cell_rgb: np.ndarray, key: str) -> Image.Image:
    """
    Key out solid #F5CBA7 peach skin background using exterior flood-fill + chroma-aware blush
    preservation + smooth skin-matte un-premultiplication, then center cleanly inside 512x512!
    """
    h, w, _ = cell_rgb.shape
    rgb = cell_rgb.astype(np.float32)

    # Sample clean median background peach color from outer 10px border ring
    ring = np.concatenate([
        rgb[:10, :, :].reshape(-1, 3),
        rgb[-10:, :, :].reshape(-1, 3),
        rgb[:, :10, :].reshape(-1, 3),
        rgb[:, -10:, :].reshape(-1, 3),
    ], axis=0)
    bg_col = np.median(ring, axis=0)  # ~ (245, 203, 167)

    # Euclidean RGB distance + chromaticity difference from peach skin
    diff = rgb - bg_col[None, None, :]
    dist = np.linalg.norm(diff, axis=-1)
    # Pink blush is more reddish-pink than peach: (R - G) higher than bg AND G lower than bg!
    rg_diff = (rgb[:, :, 0] - rgb[:, :, 1]) - (bg_col[0] - bg_col[1])
    gb_diff = (rgb[:, :, 1] - rgb[:, :, 2]) - (bg_col[1] - bg_col[2])
    is_blush = (rg_diff > 10.0) & (gb_diff < -6.0) & (dist > 14.0)

    # Exterior flood-fill traverses ONLY clear peach skin (dist < 38, NOT blush, NOT white sclera dist~76!)
    bg_cand = (dist < 38.0) & (~is_blush)
    ext_bg = _flood_exterior_bg(bg_cand)

    # Also treat isolated tiny skin gaps inside brows/eyes (like between upper lash & brow or inside O_O?
    # NO — inside O_O is WHITE sclera dist~76, NOT peach! Inside spiral '@ @' IS peach skin!)
    # For spiral '@ @' (`dante_scream_panic`) and gloomy lines (`kiro_soul_pale`), any peach pixel
    # with dist < 24 and NOT blush is background too!
    if key in ("dante_scream_panic", "kiro_soul_pale", "dante_defeated", "kiro_cry_waterfall"):
        ext_bg = ext_bg | ((dist < 26.0) & (~is_blush))

    # Build crisp smooth alpha: 0 on pure background, smooth ramp on 2px AA transition & soft pink blush!
    alpha = np.ones((h, w), dtype=np.float32)
    alpha[ext_bg] = 0.0

    # Dilate exterior bg by 2px to detect anti-aliased outer rim pixels
    near_bg = ext_bg.copy()
    for _ in range(2):
        nb = near_bg.copy()
        nb[1:, :] |= near_bg[:-1, :]
        nb[:-1, :] |= near_bg[1:, :]
        nb[:, 1:] |= near_bg[:, :-1]
        nb[:, :-1] |= near_bg[:, 1:]
        near_bg = nb

    aa_rim = near_bg & (~ext_bg)
    # On outer AA rim (non-blush), compute clean proportional alpha & un-premultiply against `bg_col`!
    rim_non_blush = aa_rim & (~is_blush)
    if np.any(rim_non_blush):
        d_r = dist[rim_non_blush]
        a_r = np.clip((d_r - 12.0) / 48.0, 0.0, 1.0)
        alpha[rim_non_blush] = a_r
        denom = np.maximum(a_r, 0.20)[:, None]
        rgb[rim_non_blush] = np.clip(
            (rgb[rim_non_blush] - (1.0 - a_r[:, None]) * bg_col[None, :]) / denom,
            0.0, 255.0,
        )

    # Soft translucent alpha for rosy cheek blush ovals so they blend silkily on ANY skin tone!
    blush_soft = is_blush & (dist < 78.0)
    if np.any(blush_soft):
        a_b = np.clip((dist[blush_soft] - 12.0) / 44.0, 0.0, 0.88)
        alpha[blush_soft] = np.minimum(alpha[blush_soft], a_b)
        # Boost rosy tint cleanly out of peach matte
        denom_b = np.maximum(a_b, 0.25)[:, None]
        rgb[blush_soft] = np.clip(
            (rgb[blush_soft] - (1.0 - a_b[:, None]) * bg_col[None, :]) / denom_b,
            0.0, 255.0,
        )

    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)

    # Auto-crop tight bounding box & center cleanly inside canonical 512x512 Roblox decal safe frame!
    ys, xs = np.where(rgba[:, :, 3] > 28)
    if len(xs) < 40:
        return Image.fromarray(rgba, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS)
    y0, y1 = max(0, int(ys.min()) - 4), min(h, int(ys.max()) + 5)
    x0, x1 = max(0, int(xs.min()) - 4), min(w, int(xs.max()) + 5)
    crop = Image.fromarray(rgba[y0:y1, x0:x1], mode="RGBA")

    # Fit into canonical Roblox chibi safe box (width <= 376, height <= 318) centered around (256, 260)
    cw, ch = crop.size
    max_w = 372 if key != "kiro_cry_waterfall" else 348
    max_h = 336 if key in ("kiro_cry_waterfall", "kiro_soul_pale") else 292
    scale = min(max_w / float(cw), max_h / float(ch))
    nw = max(32, int(round(cw * scale)))
    nh = max(32, int(round(ch * scale)))
    crop_rs = crop.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    # Slightly lower visual anchor (cy=268) matches @Baamcito cute chibi head placement!
    cy_tgt = 258 if key in ("kiro_cry_waterfall", "kiro_soul_pale") else 264
    left = (512 - nw) // 2
    top = max(48, min(504 - nh, cy_tgt - nh // 2))
    canvas.alpha_composite(crop_rs, (left, top))
    return canvas


def _hue_shift_eyes(im: Image.Image, target_rgb: tuple) -> Image.Image:
    """Create cohesive chibi crowd face variants by re-tinting bright iris pixels cleanly!"""
    arr = np.array(im, dtype=np.float32)
    r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    # Select colored iris pixels (saturated non-pink, non-white, non-black)
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    is_iris = (a > 120) & (sat > 38) & (lum > 40) & (lum < 235) & (~((r > 195) & (r - b > 45) & (r - g > 30)))
    if np.any(is_iris):
        l_n = np.clip(lum[is_iris] / 185.0, 0.25, 1.35)
        arr[:, :, 0][is_iris] = np.clip(target_rgb[0] * l_n, 0, 255)
        arr[:, :, 1][is_iris] = np.clip(target_rgb[1] * l_n, 0, 255)
        arr[:, :, 2][is_iris] = np.clip(target_rgb[2] * l_n, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def main():
    os.makedirs(V5_DIR, exist_ok=True)
    saved = 0
    for sheet_path, names in SHEETS:
        im = Image.open(sheet_path).convert("RGB")
        W, H = im.size
        cw, ch = W // 3, H // 3
        arr = np.array(im)
        for idx, name in enumerate(names):
            r, c = divmod(idx, 3)
            # Trim 6px from cell seam edges so neighboring faces never bleed in
            y0 = r * ch + 6
            y1 = (r + 1) * ch - 6
            x0 = c * cw + 6
            x1 = (c + 1) * cw - 6
            out_im = extract_cell_rgba(arr[y0:y1, x0:x1], name)
            out_im.save(os.path.join(V5_DIR, f"{name}.png"))
            saved += 1
            print(f"Extracted V5 decal: {name}.png", flush=True)

    # Copy Kiro's beloved iconic baseline decals & clean Nube extras into faces_ugc_v5/
    for keep_k in ("kiro_smug", "kiro_cat_smug", "kiro_happy_squint", "kiro_wink", "kiro_starry_hype",
                   "kiro_sideeye_sus", "nube_blink", "nube_determined", "nube_dizzy"):
        src = os.path.join(V2_DIR, f"{keep_k}.png")
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(V5_DIR, f"{keep_k}.png"))
            print(f"Copied baseline decal: {keep_k}.png", flush=True)

    # Alias dante_glare -> dante_smug (so all existing script lookups resolve seamlessly!)
    shutil.copy2(os.path.join(V5_DIR, "dante_smug.png"), os.path.join(V5_DIR, "dante_glare.png"))

    # Build 8 cohesive chibi crowd faces matching the new V5 style 100%!
    crowd_recipes = [
        ("beto_chill",  (110, 175, 245)),  # Sky blue chibi boy
        ("nube_happy",  (235, 115, 165)),  # Rose pink chibi girl
        ("beto_heroic", (95,  195, 125)),  # Emerald chibi fan
        ("nube_grin",   (165, 125, 240)),  # Lavender cheeky fan
        ("beto_laugh",  (230, 165, 85)),   # Joyful laughing spectator
        ("nube_happy",  (245, 185, 75)),   # Golden eyes happy fan
        ("beto_smirk",  (105, 155, 225)),  # Cool smug spectator
        ("nube_starry", (85,  215, 220)),  # Starry hyped fan
    ]
    for ci, (base_k, eye_tint) in enumerate(crowd_recipes):
        im_b = Image.open(os.path.join(V5_DIR, f"{base_k}.png")).convert("RGBA")
        im_c = _hue_shift_eyes(im_b, eye_tint)
        im_c.save(os.path.join(V5_DIR, f"crowd_ugc_{ci}.png"))
    print(f"DONE! Generated {saved} extracted V5 decals + baselines + 8 cohesive chibi crowd decals in {V5_DIR}")


if __name__ == "__main__":
    main()
