"""
V2 Pro Roblox Face Loader & Pixel-Locked Lip-Sync Composer for demo_1min_v2.
Includes Kiro's 4 iconic baseline decals + 9 brand-new expressive chibi decals
(opened eyes, waterfall crying, teary puppy eyes, jaw-drop shock, suspicious side-eye,
starry hype, angry pout, soul-pale shock) plus Dante, Beto, Nube, Rocco & crowd decals.
"""
import os
import numpy as np
from PIL import Image


def _crop_center_mouth(arr: np.ndarray, y_min: int, y_max: int = 475, x_min: int = 128, x_max: int = 384) -> Image.Image:
    sub = arr[y_min:y_max, x_min:x_max, :]
    mask = sub[:, :, 3] > 28
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return Image.new("RGBA", (64, 48), (0, 0, 0, 0))
    ry0 = max(0, int(ys.min()) - 2)
    ry1 = min(sub.shape[0], int(ys.max()) + 3)
    rx0 = max(0, int(xs.min()) - 2)
    rx1 = min(sub.shape[1], int(xs.max()) + 3)
    return Image.fromarray(sub[ry0:ry1, rx0:rx1], mode="RGBA")


def _swap_mouth_preserve_blush(base_arr: np.ndarray, mouth_spr: Image.Image,
                               clear_y: int, target_cy: int,
                               clear_x0: int = 148, clear_x1: int = 364,
                               sw: float = 1.0, sh: float = 1.0) -> np.ndarray:
    out = base_arr.copy()
    out[clear_y:, clear_x0:clear_x1, :] = 0
    canvas = Image.fromarray(out, mode="RGBA")
    tw = max(20, int(round(mouth_spr.size[0] * sw)))
    th = max(12, int(round(mouth_spr.size[1] * sh)))
    ms = mouth_spr.resize((tw, th), Image.Resampling.LANCZOS)
    left = max(16, min(496 - tw, 256 - tw // 2))
    top = max(clear_y + 2, min(504 - th, target_cy - th // 2))
    canvas.alpha_composite(ms, (left, top))
    return np.array(canvas, dtype=np.uint8)


def _make_blink_from_wink(wink_arr: np.ndarray, base_arr: np.ndarray, eye_clear_y: int = 266) -> np.ndarray:
    sub = wink_arr[155:272, 276:420, :]
    m = sub[:, :, 3] > 35
    ys, xs = np.where(m)
    if len(ys) == 0:
        return base_arr.copy()
    ey0, ey1 = max(0, int(ys.min()) - 2), min(sub.shape[0], int(ys.max()) + 3)
    ex0, ex1 = max(0, int(xs.min()) - 2), min(sub.shape[1], int(xs.max()) + 3)
    eye_r = Image.fromarray(sub[ey0:ey1, ex0:ex1], mode="RGBA")
    bw = max(24, int(round(eye_r.size[0] * 0.88)))
    bh = max(14, int(round(eye_r.size[1] * 0.62)))
    eye_r = eye_r.resize((bw, bh), Image.Resampling.LANCZOS)
    eye_l = eye_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    out = base_arr.copy()
    out[:eye_clear_y, :, :] = 0
    canvas = Image.fromarray(out, mode="RGBA")
    cy = 212 - bh // 2
    canvas.alpha_composite(eye_l, (176 - bw // 2, cy))
    canvas.alpha_composite(eye_r, (336 - bw // 2, cy))
    return np.array(canvas, dtype=np.uint8)


def generate_v2_faces() -> dict:
    """Load all transparent V2 decals + build natural blinks & pixel-locked visemes for direct speech."""
    pro_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces_ugc_v2")
    faces = {}
    for fn in sorted(os.listdir(pro_dir)):
        if fn.endswith(".png"):
            key = os.path.splitext(fn)[0]
            im = Image.open(os.path.join(pro_dir, fn)).convert("RGBA")
            if im.size != (512, 512):
                im = im.resize((512, 512), Image.Resampling.LANCZOS)
            faces[key] = np.array(im, dtype=np.uint8)

    # Artist-cropped Kiro mouth sprites directly from Kiro's V2 + baseline sheets!
    k_closed = _crop_center_mouth(faces["kiro_sideeye_sus"], 300, 420, 175, 338)
    k_smirk  = _crop_center_mouth(faces["kiro_smug"], 292, 410, 156, 372)
    k_small  = _crop_center_mouth(faces["kiro_open_curious"], 318, 430, 185, 326)
    k_open   = _crop_center_mouth(faces["kiro_starry_hype"], 300, 455, 160, 352)
    k_grin   = _crop_center_mouth(faces["kiro_open_determined"], 295, 430, 160, 352)

    # Natural blink variants for Kiro's calm/opened expressions (do NOT blink crying/shock/happy_squint!)
    for bk in ("kiro_smug", "kiro_open_curious", "kiro_open_determined", "kiro_sideeye_sus", "kiro_angry_pout"):
        if bk in faces and "kiro_wink" in faces:
            faces[f"{bk}__blink"] = _make_blink_from_wink(faces["kiro_wink"], faces[bk])

    # Pixel-locked lip-sync visemes for Kiro's direct-dialogue expressions!
    kiro_talk_cfgs = {
        "kiro_open_determined": (298, 344, k_grin,   k_open,  k_small),
        "kiro_angry_pout":      (300, 348, k_closed, k_open,  k_small),
        "kiro_wink":            (296, 344, k_smirk,  k_open,  k_small),
        "kiro_smug":            (292, 342, k_smirk,  k_open,  k_small),
        "kiro_cat_smug":        (292, 342, k_smirk,  k_open,  k_small),
    }
    for key, (cy_clr, ty, m_cl, m_op, m_rd) in kiro_talk_cfgs.items():
        if key not in faces:
            continue
        base = faces[key]
        faces[f"{key}__m_closed"] = base.copy()
        faces[f"{key}__m_small"]  = _swap_mouth_preserve_blush(base, m_cl, cy_clr, ty, sw=0.92, sh=0.92)
        faces[f"{key}__m_open"]   = _swap_mouth_preserve_blush(base, m_op, cy_clr, ty + 6, sw=0.96, sh=0.95)
        faces[f"{key}__m_round"]  = _swap_mouth_preserve_blush(base, m_rd, cy_clr, ty + 4, sw=1.18, sh=1.15)

    # Cast lip-sync visemes (Dante, Beto, Nube, Rocco)
    def _build_cast_visemes(prefix, keys, open_src, closed_src, clear_y=292, target_cy=350):
        if open_src not in faces or closed_src not in faces:
            return
        m_op = _crop_center_mouth(faces[open_src], clear_y - 10, 460, 150, 362)
        m_cl = _crop_center_mouth(faces[closed_src], clear_y - 10, 460, 150, 362)
        for k in keys:
            if k not in faces:
                continue
            b = faces[k]
            faces[f"{k}__m_closed"] = b.copy()
            faces[f"{k}__m_small"]  = _swap_mouth_preserve_blush(b, m_cl, clear_y, target_cy, sw=0.95, sh=0.95)
            faces[f"{k}__m_open"]   = _swap_mouth_preserve_blush(b, m_op, clear_y, target_cy + 4, sw=0.96, sh=0.96)
            faces[f"{k}__m_round"]  = _swap_mouth_preserve_blush(b, m_op, clear_y, target_cy + 6, sw=0.66, sh=0.92)

    _build_cast_visemes("dante", ["dante_smug", "dante_angry", "dante_shock", "dante_defeated"], "dante_angry", "dante_smug", 300, 358)
    _build_cast_visemes("beto",  ["beto_chill", "beto_heroic", "beto_panic", "beto_laugh"], "beto_laugh", "beto_chill", 292, 352)
    _build_cast_visemes("nube",  ["nube_happy", "nube_starry", "nube_panic", "nube_determined"], "nube_happy", "nube_determined", 286, 344)
    _build_cast_visemes("rocco", ["rocco_wise", "rocco_shock"], "rocco_shock", "rocco_wise", 306, 364)

    return faces
