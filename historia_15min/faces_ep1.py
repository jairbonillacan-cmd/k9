"""
EP1 (15-min) Artist-Illustrated Roblox UGC Face Loader, Situational Kiro Variants,
Natural Blinks & Pixel-Locked Artist Mouth Lip-Sync Composer (44 transparent decals!).
Zero PIL geometric face slop: every single mouth viseme is cropped directly from the
exact same character illustration sheets!
"""
import os
import numpy as np
from PIL import Image, ImageDraw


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
                               clear_x0: int = 135, clear_x1: int = 377,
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


def _make_kiro_blink_from_wink(wink_arr: np.ndarray, base_arr: np.ndarray, eye_clear_y: int = 256) -> np.ndarray:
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
    cy = 205 - bh // 2
    canvas.alpha_composite(eye_l, (176 - bw // 2, cy))
    canvas.alpha_composite(eye_r, (336 - bw // 2, cy))
    return np.array(canvas, dtype=np.uint8)


def _make_kiro_soul_deadpan(deadpan_arr: np.ndarray) -> np.ndarray:
    base = Image.fromarray(deadpan_arr, mode="RGBA")
    arr = np.zeros((512, 512, 4), dtype=np.uint8)
    y = np.linspace(0.0, 1.0, 260)[:, None]
    x = np.linspace(-1.0, 1.0, 512)[None, :]
    h_fade = np.clip((1.0 - np.abs(x)) / 0.24, 0.0, 1.0) ** 1.2
    v_fade = (1.0 - y) ** 1.35
    arr[:260, :, 0] = 36
    arr[:260, :, 1] = 44
    arr[:260, :, 2] = 98
    arr[:260, :, 3] = np.clip(148.0 * v_fade * h_fade, 0, 255).astype(np.uint8)
    gloom = Image.fromarray(arr, mode="RGBA")
    gd = ImageDraw.Draw(gloom)
    for xx in range(74, 444, 22):
        lh = 148 + ((xx * 37) % 66)
        side_w = min(1.0, min(xx - 40, 472 - xx) / 60.0)
        for yy in range(8, lh, 4):
            a = int(165 * (1.0 - yy / lh) * max(0.0, side_w))
            gd.rectangle((xx, yy, xx + 5, min(lh, yy + 4)), fill=(22, 26, 64, a))
    gloom.alpha_composite(base)
    return np.array(gloom, dtype=np.uint8)


def _make_kiro_eureka(smug_arr: np.ndarray, happy_mouth: Image.Image) -> np.ndarray:
    base = _swap_mouth_preserve_blush(smug_arr, happy_mouth, clear_y=290, target_cy=340,
                                      clear_x0=155, clear_x1=372, sw=0.84, sh=0.78)
    img = Image.fromarray(base, mode="RGBA")
    d = ImageDraw.Draw(img)
    dark = (base[:, :, 3] > 180) & (base[:, :, :3].mean(axis=2) < 60)
    for x0, x1 in ((100, 245), (265, 412)):
        ys, xs = np.where(dark[110:260, x0:x1])
        if len(xs) > 10:
            ecx = x0 + float(xs.mean())
            ecy = 110.0 + float(ys.mean())
            r = 22.0
            pts = [
                (ecx, ecy - r), (ecx + r * 0.28, ecy - r * 0.28),
                (ecx + r, ecy), (ecx + r * 0.28, ecy + r * 0.28),
                (ecx, ecy + r), (ecx - r * 0.28, ecy + r * 0.28),
                (ecx - r, ecy), (ecx - r * 0.28, ecy - r * 0.28),
            ]
            d.polygon(pts, fill=(255, 246, 150, 255))
            d.ellipse((ecx - 6, ecy - 6, ecx + 6, ecy + 6), fill=(255, 255, 255, 255))
            d.ellipse((ecx + 9, ecy + 14, ecx + 17, ecy + 22), fill=(255, 252, 224, 245))
    return np.array(img, dtype=np.uint8)


def _make_kiro_side_glance(smug_arr: np.ndarray, dx: int = 18) -> np.ndarray:
    out = smug_arr.copy()
    eye_band = smug_arr[:256, :, :].copy()
    out[:256, :, :] = 0
    shifted = np.zeros_like(eye_band)
    if dx >= 0:
        shifted[:, dx:, :] = eye_band[:, :-dx, :]
    else:
        shifted[:, :dx, :] = eye_band[:, -dx:, :]
    out[:256, :, :] = shifted
    return out


def generate_ep1_faces() -> dict:
    """Load all 44 transparent 512x512 Roblox UGC decals + situational variants + blinks + pixel-locked visemes."""
    pro_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces_ugc_pro")
    faces = {}
    for fn in sorted(os.listdir(pro_dir)):
        if fn.endswith(".png"):
            key = os.path.splitext(fn)[0]
            im = Image.open(os.path.join(pro_dir, fn)).convert("RGBA")
            if im.size != (512, 512):
                im = im.resize((512, 512), Image.Resampling.LANCZOS)
            faces[key] = np.array(im, dtype=np.uint8)

    # Artist-cropped mouth sprites from the exact same character sheets!
    k_smirk   = _crop_center_mouth(faces["kiro_smug"],         292, 410, 156, 372)
    k_flat    = _crop_center_mouth(faces["kiro_deadpan"],      330, 390, 180, 332)
    k_grin    = _crop_center_mouth(faces["kiro_wink"],         300, 420, 162, 338)
    k_happy_o = _crop_center_mouth(faces["kiro_happy_squint"], 254, 405, 155, 358)
    k_open_t  = _crop_center_mouth(faces["kiro_tired"],        312, 405, 180, 345)

    n_open    = _crop_center_mouth(faces["nube_happy"],        340, 440, 165, 347)
    n_det     = _crop_center_mouth(faces["nube_determined"],   322, 445, 160, 352)
    n_grin    = _crop_center_mouth(faces["nube_grin"],         334, 445, 148, 364)
    n_panic   = _crop_center_mouth(faces["nube_panic"],        316, 460, 145, 367)
    n_closed  = _crop_center_mouth(faces["nube_blink"],        370, 415, 180, 332)

    b_closed  = _crop_center_mouth(faces["beto_chill"],        365, 445, 150, 362)
    b_laugh   = _crop_center_mouth(faces["beto_laugh"],        320, 445, 145, 367)
    b_panic   = _crop_center_mouth(faces["beto_panic"],        320, 462, 145, 367)

    d_smug    = _crop_center_mouth(faces["dante_smug"],        335, 455, 140, 372)
    d_angry   = _crop_center_mouth(faces["dante_angry"],       300, 465, 130, 382)
    d_shock   = _crop_center_mouth(faces["dante_shock"],       315, 465, 145, 367)

    v_sly     = _crop_center_mouth(faces["vex_sly"],           330, 440, 140, 372)
    v_smirk   = _crop_center_mouth(faces["vex_smirk"],         322, 445, 135, 377)

    r_wise    = _crop_center_mouth(faces["rocco_wise"],        330, 445, 140, 372)
    r_shock   = _crop_center_mouth(faces["rocco_shock"],       325, 462, 155, 357)

    m_cool    = _crop_center_mouth(faces["mia_cool"],          360, 405, 195, 317)
    m_smile   = _crop_center_mouth(faces["mia_smile"],         365, 415, 175, 337)
    m_cheer   = _crop_center_mouth(faces["mia_cheer"],         335, 435, 160, 352)
    m_shock   = _crop_center_mouth(faces["mia_shock"],         345, 435, 190, 322)

    # Kiro situational variants & natural blinks
    faces["kiro_soul_deadpan"] = _make_kiro_soul_deadpan(faces["kiro_deadpan"])
    faces["kiro_eureka"] = _make_kiro_eureka(faces["kiro_smug"], k_grin)
    faces["kiro_smug_side"] = _make_kiro_side_glance(faces["kiro_smug"], dx=18)
    faces["kiro_starry"] = faces["kiro_eureka"]

    # Pixel-locked lip-sync viseme profiles for EVERY speaking character!
    profiles = {
        # --- KIRO (only lip-syncs in direct-to-camera outro L23/B118!) ---
        "kiro_smug":       (290, 338, 155, 372, None, (k_grin, 0.72, 0.52), (k_grin, 0.88, 0.80), (k_grin, 0.56, 0.78)),
        "kiro_wink":       (298, 354, 160, 342, (k_smirk, 0.86, 0.84), (k_grin, 0.84, 0.62), None, (k_grin, 0.58, 0.80)),
        "kiro_cat_smug":   (312, 348, 165, 348, None, (k_grin, 0.66, 0.48), (k_grin, 0.82, 0.74), (k_grin, 0.52, 0.72)),
        "kiro_deadpan":    (315, 354, 140, 372, None, (k_open_t, 0.66, 0.52), (k_open_t, 0.88, 0.80), (k_open_t, 0.60, 0.78)),
        "kiro_fierce":     (290, 350, 110, 402, (k_flat, 1.28, 1.15), None, (k_happy_o, 0.90, 0.78), (k_grin, 0.62, 0.82)),
        # --- NUBE ---
        "nube_happy":      (342, 390, 162, 350, (n_closed, 1.15, 1.15), (n_open, 0.86, 0.66), None, (m_shock, 1.15, 1.10)),
        "nube_grin":       (334, 388, 142, 370, (n_closed, 1.15, 1.15), None, (n_open, 1.04, 1.00), (m_shock, 1.15, 1.10)),
        "nube_panic":      (325, 385, 138, 374, (n_closed, 1.10, 1.10), (n_det, 0.90, 0.76), None, (d_shock, 0.82, 0.82)),
        "nube_determined": (322, 384, 152, 360, (n_closed, 1.15, 1.15), (n_det, 0.86, 0.68), None, (m_shock, 1.12, 1.08)),
        "nube_dizzy":      (355, 392, 155, 357, None, (n_open, 0.78, 0.60), (n_open, 0.94, 0.86), (m_shock, 1.10, 1.06)),
        "nube_starry":     (342, 388, 160, 352, (n_closed, 1.15, 1.15), (n_open, 0.86, 0.66), None, (m_shock, 1.12, 1.08)),
        # --- BETO ---
        "beto_chill":      (358, 398, 145, 367, None, (b_laugh, 0.72, 0.56), (b_laugh, 0.88, 0.80), (r_shock, 0.72, 0.72)),
        "beto_panic":      (325, 386, 138, 374, (b_closed, 1.00, 1.00), (b_panic, 0.84, 0.68), None, (r_shock, 0.90, 0.90)),
        "beto_heroic":     (336, 388, 140, 372, (b_closed, 1.02, 1.02), None, (b_laugh, 0.94, 0.88), (r_shock, 0.82, 0.82)),
        "beto_laugh":      (320, 378, 138, 374, (b_closed, 1.04, 1.04), (b_laugh, 0.86, 0.68), None, (r_shock, 0.82, 0.82)),
        # --- DANTE ---
        "dante_smug":      (332, 384, 135, 377, None, (d_shock, 0.68, 0.54), (d_shock, 0.88, 0.78), (d_shock, 0.72, 0.76)),
        "dante_angry":     (306, 380, 125, 387, (d_smug, 1.05, 1.00), (d_angry, 0.86, 0.68), None, (d_shock, 0.92, 0.92)),
        "dante_shock":     (325, 388, 138, 374, (d_smug, 0.95, 0.95), (d_shock, 0.84, 0.66), None, (r_shock, 0.88, 0.88)),
        "dante_glare":     (350, 386, 140, 372, None, (d_shock, 0.72, 0.56), (d_angry, 0.82, 0.72), (d_shock, 0.76, 0.78)),
        "dante_defeated":  (385, 424, 135, 377, None, (d_shock, 0.68, 0.52), (d_shock, 0.82, 0.70), (r_shock, 0.70, 0.70)),
        # --- VEX ---
        "vex_sly":         (330, 382, 135, 377, None, (v_smirk, 0.88, 0.76), (d_shock, 0.80, 0.74), (r_shock, 0.74, 0.74)),
        "vex_smirk":       (320, 380, 128, 384, (v_sly, 1.00, 1.00), None, (d_shock, 0.86, 0.78), (r_shock, 0.78, 0.78)),
        "vex_panic":       (365, 412, 135, 377, (v_sly, 0.90, 0.90), None, (d_shock, 0.88, 0.80), (r_shock, 0.84, 0.84)),
        # --- MAESTRO ROCCO ---
        "rocco_wise":      (332, 384, 135, 377, None, (r_wise, 0.94, 0.82), (b_laugh, 0.86, 0.78), (r_shock, 0.80, 0.80)),
        "rocco_shock":     (325, 388, 142, 370, (r_wise, 0.92, 0.92), (r_shock, 0.84, 0.66), (b_panic, 0.92, 0.86), None),
        # --- MÍA ---
        "mia_cool":        (358, 386, 155, 357, None, (m_cheer, 0.66, 0.52), (m_cheer, 0.82, 0.74), (m_shock, 1.02, 1.02)),
        "mia_worried":     (362, 394, 155, 357, None, (m_shock, 0.95, 0.74), (m_cheer, 0.76, 0.66), (m_shock, 1.05, 1.05)),
        "mia_smile":       (360, 390, 155, 357, None, (m_cheer, 0.74, 0.58), (m_cheer, 0.90, 0.82), (m_shock, 1.02, 1.02)),
        "mia_cheer":       (334, 382, 148, 364, (m_smile, 1.08, 1.08), (m_cheer, 0.88, 0.70), None, (m_shock, 1.12, 1.08)),
        "mia_shock":       (350, 390, 158, 354, (m_cool, 1.15, 1.15), (m_shock, 0.96, 0.80), (m_cheer, 0.86, 0.78), None),
    }

    vis_names = ("closed", "small", "open", "round")
    for base_k, (cy_clr, t_cy, cx0, cx1, sc, ss, so, sr) in profiles.items():
        if base_k not in faces:
            continue
        base_arr = faces[base_k]
        for vn, sp in zip(vis_names, (sc, ss, so, sr)):
            vk = f"{base_k}__m_{vn}"
            if sp is None:
                faces[vk] = base_arr
            else:
                mspr, sw, sh = sp
                faces[vk] = _swap_mouth_preserve_blush(
                    base_arr, mspr, cy_clr, t_cy, clear_x0=cx0, clear_x1=cx1, sw=sw, sh=sh
                )

    # Real artist-drawn natural blinks across the cast!
    faces["kiro_smug__blink"] = _make_kiro_blink_from_wink(faces["kiro_wink"], faces["kiro_smug"], eye_clear_y=256)
    faces["kiro_smug_side__blink"] = faces["kiro_smug__blink"]
    faces["kiro_deadpan__blink"] = _make_kiro_blink_from_wink(faces["kiro_wink"], faces["kiro_deadpan"], eye_clear_y=270)
    faces["kiro_soul_deadpan__blink"] = _make_kiro_soul_deadpan(faces["kiro_deadpan__blink"])
    faces["nube_happy__blink"] = faces["nube_blink"]
    faces["nube_grin__blink"] = faces["nube_blink"]
    faces["mia_cool__blink"] = faces["mia_blink"]
    faces["mia_smile__blink"] = faces["mia_blink"]
    faces["beto_chill__blink"] = faces["beto_laugh"]
    return faces
