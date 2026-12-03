"""
Procedural Roblox UGC 3D Mesh Library (interleaved float32: pos3, norm3, uv2).
Generates authentic Roblox R6 geometry:
  - True Roblox R6 Head (SpecialMesh dome-beveled cylinder) + curved cylindrical face decal wrap
  - Curved Bezier-ribbon layered anime UGC hairs (Sora anime hair + dynamic ponytail, Bacon/Pal hair, Long girl hair, Spiky hair)
  - Classic flared Roblox Top Hat, sculpted puffed 3D Bow Tie, round glasses, traffic cone hat, diamond-bevel sword blade
"""
import math
import numpy as np


def _normalize(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-8 else np.array([0.0, 1.0, 0.0], dtype=np.float32)


def _eval_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3


def _eval_bezier_tangent(p0, p1, p2, p3, t):
    u = 1.0 - t
    return 3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)


def build_hair_strand(p0, p1, p2, p3, width=0.22, thickness=0.11, steps=8, roll_deg=0.0):
    """Build a single glossy curved anime hair lock tapering smoothly to a crisp point."""
    p0 = np.array(p0, dtype=np.float32)
    p1 = np.array(p1, dtype=np.float32)
    p2 = np.array(p2, dtype=np.float32)
    p3 = np.array(p3, dtype=np.float32)

    # 6-point rounded diamond cross-section (flat ribbon with subtle central anime ridge!)
    prof_ang = [0.0, 0.95, 2.19, math.pi, 4.09, 5.33]
    roll_r = math.radians(roll_deg)

    rings = []
    for s in range(steps + 1):
        t = s / steps
        c = _eval_bezier(p0, p1, p2, p3, t)
        tan = _normalize(_eval_bezier_tangent(p0, p1, p2, p3, max(0.01, min(0.99, t))))
        # Outward radial reference away from head center (0, 0.1, 0)
        out_hint = _normalize(c - np.array([0.0, 0.15, 0.0], dtype=np.float32))
        if abs(np.dot(out_hint, tan)) > 0.92:
            out_hint = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        side = _normalize(np.cross(tan, out_hint))
        out = _normalize(np.cross(side, tan))
        # Optional twist/roll around strand axis
        cs, sn = math.cos(roll_r), math.sin(roll_r)
        side_r = side * cs + out * sn
        out_r = -side * sn + out * cs

        # Smooth anime lock width profile: slightly narrow at root, full at 25%, crisp sharp tip at 100%
        if t < 0.25:
            scale = 0.65 + 0.35 * (t / 0.25)
        else:
            scale = max(0.015, (1.0 - (t - 0.25) / 0.75) ** 0.85)
        w = width * scale
        th = thickness * scale

        ring = []
        for k, a in enumerate(prof_ang):
            ca, sa = math.cos(a), math.sin(a)
            pos = c + side_r * (ca * w) + out_r * (sa * th)
            nrm = _normalize(side_r * (ca / (w + 1e-4)) + out_r * (sa / (th + 1e-4)))
            ring.append((pos, nrm, (k / len(prof_ang), t)))
        rings.append(ring)

    verts = []
    n_p = len(prof_ang)
    for s in range(steps):
        r0, r1 = rings[s], rings[s + 1]
        for k in range(n_p):
            kn = (k + 1) % n_p
            v00, v10 = r0[k], r0[kn]
            v11, v01 = r1[kn], r1[k]
            for vtx in (v00, v10, v11, v00, v11, v01):
                p, n, uv = vtx
                verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]])
    return np.array(verts, dtype=np.float32)


def _concat(parts):
    return np.concatenate(parts, axis=0).astype(np.float32)


def _lathe(profile_ry, segs=32):
    """Revolve a list of (radius, y) points around +Y axis with smooth normals."""
    verts = []
    n_r = len(profile_ry)
    # Estimate smooth 2D outward normals along profile
    p_norms = []
    for i in range(n_r):
        i0 = max(0, i - 1)
        i1 = min(n_r - 1, i + 1)
        dr = profile_ry[i1][0] - profile_ry[i0][0]
        dy = profile_ry[i1][1] - profile_ry[i0][1]
        # Outward normal for ascending y is (+dy, -dr)
        ln = math.hypot(dy, dr) + 1e-8
        nr, ny = dy / ln, -dr / ln
        if i == 0 and profile_ry[i][0] < 1e-4:
            nr, ny = 0.0, -1.0
        elif i == n_r - 1 and profile_ry[i][0] < 1e-4:
            nr, ny = 0.0, 1.0
        p_norms.append((nr, ny))

    for ri in range(n_r - 1):
        r0, y0 = profile_ry[ri]
        r1, y1 = profile_ry[ri + 1]
        n0, n1 = p_norms[ri], p_norms[ri + 1]
        v0 = 1.0 - ri / max(1, n_r - 1)
        v1 = 1.0 - (ri + 1) / max(1, n_r - 1)
        for s in range(segs):
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * (s + 1) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)

            def mk(r, y, nrm, c, sn, u, v):
                return (r * c, y, r * sn, nrm[0] * c, nrm[1], nrm[0] * sn, u, v)

            v00 = mk(r0, y0, n0, c0, s0, s / segs, v0)
            v10 = mk(r0, y0, n0, c1, s1, (s + 1) / segs, v0)
            v11 = mk(r1, y1, n1, c1, s1, (s + 1) / segs, v1)
            v01 = mk(r1, y1, n1, c0, s0, s / segs, v1)
            for vtx in (v00, v11, v10, v00, v01, v11):
                verts.extend(vtx)
    return np.array(verts, dtype=np.float32)


# ---------------------------------------------------------------------------
# 1. AUTHENTIC ROBLOX R6 HEAD + CURVED FACE DECAL WRAP
# ---------------------------------------------------------------------------
def build_roblox_head(segs=32):
    """Exact iconic chunky Roblox R6 SpecialMesh Head silhouette (fuller radius=0.665, height=1.14, crisp bevels)."""
    prof = [
        (0.00, -0.57),
        (0.48, -0.57),
        (0.60, -0.53),
        (0.655, -0.45),
        (0.665, -0.35),
        (0.665,  0.35),
        (0.655,  0.45),
        (0.60,  0.53),
        (0.48,  0.57),
        (0.00,  0.57),
    ]
    return _lathe(prof, segs=segs)


def build_face_wrap(radius=0.674, arc_deg=126.0, height=0.96, segs=22):
    """Curved cylindrical decal mesh hugging the front (+Z) of the chunky Roblox R6 Head seamlessly."""
    verts = []
    half_a = math.radians(arc_deg * 0.5)
    y_bot, y_top = -height * 0.5, height * 0.5
    for i in range(segs):
        u0 = i / segs
        u1 = (i + 1) / segs
        # Left (-X) is u=0, Right (+X) is u=1 when viewed from +Z looking toward -Z
        a0 = -half_a + u0 * (2 * half_a)
        a1 = -half_a + u1 * (2 * half_a)
        x0, z0 = radius * math.sin(a0), radius * math.cos(a0)
        x1, z1 = radius * math.sin(a1), radius * math.cos(a1)
        nx0, nz0 = math.sin(a0), math.cos(a0)
        nx1, nz1 = math.sin(a1), math.cos(a1)
        # PIL top=0 -> v=0 at y_top, v=1 at y_bot
        v00 = (x0, y_bot, z0, nx0, 0, nz0, u0, 1.0)
        v10 = (x1, y_bot, z1, nx1, 0, nz1, u1, 1.0)
        v11 = (x1, y_top, z1, nx1, 0, nz1, u1, 0.0)
        v01 = (x0, y_top, z0, nx0, 0, nz0, u0, 0.0)
        for vtx in (v00, v10, v11, v00, v11, v01):
            verts.extend(vtx)
    return np.array(verts, dtype=np.float32)


# ---------------------------------------------------------------------------
# 2. CLASSIC ROBLOX FLARED TOP HAT & SCULPTED 3D BOW TIE
# ---------------------------------------------------------------------------
def build_top_hat_ugc(segs=32):
    """Classic Roblox Top Hat with crisp flared silhouette (wider at crown top) & rounded brim."""
    prof = [
        (0.00, 0.00),
        (0.92, 0.00),
        (0.98, 0.04),
        (0.98, 0.12),
        (0.92, 0.16),
        (0.67, 0.18),
        (0.68, 0.42),
        (0.73, 0.84),
        (0.79, 1.24),
        (0.76, 1.32),
        (0.68, 1.35),
        (0.00, 1.35),
    ]
    return _lathe(prof, segs=segs)


def build_bowtie_ugc():
    """Solid sculpted puffed 3D Roblox Bow Tie (plush pillow wings with smooth rounded bevels, zero gaps!)."""
    parts = []
    # Smooth puffed butterfly wings built via lathed rounded pillows oriented horizontally left & right!
    wing_prof = [
        (0.00, 0.00),
        (0.11, 0.06),
        (0.24, 0.24),
        (0.32, 0.44),
        (0.30, 0.56),
        (0.21, 0.62),
        (0.00, 0.64),
    ]
    base_wing = _lathe(wing_prof, segs=22).reshape(-1, 8)
    # Squash slightly in Z (flat front-to-back) and stretch slightly in Y/X so it looks like a plush bow tie!
    for side in (-1.0, 1.0):
        w = base_wing.copy()
        # Rotate +Y axis -> +/-X axis: (x, y, z) -> (side * y, x * 1.15, z * 0.58)
        px = side * w[:, 1]
        py = w[:, 0] * 1.12
        pz = w[:, 2] * 0.56
        nx = side * w[:, 4]
        ny = w[:, 3] / 1.12
        nz = w[:, 5] / 0.56
        nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
        w[:, 0], w[:, 1], w[:, 2] = px, py, pz
        w[:, 3], w[:, 4], w[:, 5] = nx / nlen, ny / nlen, nz / nlen
        # (x,y,z)->(y,x,z) swaps X & Y (det=-1), so flip triangle winding when side > 0!
        if side > 0:
            tris = w.reshape(-1, 3, 8)
            tris[:, [1, 2], :] = tris[:, [2, 1], :]
            w = tris.reshape(-1, 8)
        parts.append(w.reshape(-1))
    return _concat(parts)


# ---------------------------------------------------------------------------
# 2b. AUTHENTIC ROBLOX CATALOG MESHES (CALIBRATED FROM OFFICIAL ROBLOX THUMBNAILS!)
#     - Workclock Headphones (172309919) / Clockwork's Headphones (1235488)
#     - Red ROBLOX Scarf (144303198) / Stylish ROBLOX Scarf (138054773)
#     - Beautiful Hair for Beautiful People (16630147) / Brown Charmer Hair (376548738)
#     - ROBLOX 'R' Baseball Cap (417457461) & Classic ROBLOX Fedora (1029025)
#     - Shaggy / Trecky Classic Hair (20573078 / 32278814)
# ---------------------------------------------------------------------------
def build_workclock_headphones(segs=26):
    """
    Faithful 3D model of Roblox's iconic Workclock / Clockwork Headphones (172309919):
      - Smooth wide arched headband clearing the hair crown cleanly
      - Thick sculpted rounded circular earcups on left (-X) and right (+X) sides!
    """
    parts = []
    # 1. Smooth arched over-head strap clearing Beautiful Hair crown cleanly (ZERO hair clipping!)
    arch_steps = 22
    w_z = 0.14  # half-width along Z (total width 0.28)
    th = 0.055  # half-thickness radially
    rx_in, ry_in = 0.85, 0.96
    ring_pts = []
    for i in range(arch_steps + 1):
        # Angle from 188 deg (left ear) over 90 deg (crown) to -8 deg (right ear)
        ang = math.radians(188.0 - i * (196.0 / arch_steps))
        ca, sa = math.cos(ang), math.sin(ang)
        cx, cy = ca * rx_in, 0.04 + sa * ry_in
        # Outward radial unit vector
        nx, ny = ca, sa
        # 4 corners of rectangular cross-section (beveled headband strap)
        p_in_f = np.array([cx - nx * th, cy - ny * th,  w_z], dtype=np.float32)
        p_out_f = np.array([cx + nx * th, cy + ny * th,  w_z], dtype=np.float32)
        p_out_b = np.array([cx + nx * th, cy + ny * th, -w_z], dtype=np.float32)
        p_in_b = np.array([cx - nx * th, cy - ny * th, -w_z], dtype=np.float32)
        ring_pts.append([p_in_f, p_out_f, p_out_b, p_in_b])

    verts = []
    for i in range(arch_steps):
        r0, r1 = ring_pts[i], ring_pts[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            a, b, c, d = r0[k], r0[kn], r1[kn], r1[k]
            n = _normalize(np.cross(b - a, d - a))
            for tri in ((a, b, c), (a, c, d)):
                for p in tri:
                    verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], 0.5, 0.5])
    parts.append(np.array(verts, dtype=np.float32))

    # 2. Iconic thick rounded circular Workclock earcups on Left (-X) & Right (+X)
    cup_prof = [
        (0.00, 0.00),
        (0.28, 0.00),
        (0.36, 0.05),
        (0.38, 0.14),
        (0.36, 0.23),
        (0.28, 0.27),
        (0.00, 0.27),
    ]
    base_cup = _lathe(cup_prof, segs=segs).reshape(-1, 8)
    for side in (-1.0, 1.0):
        c = base_cup.copy()
        # Rotate +Y axis -> side * +X axis; position flush at x = side * 0.74, y = 0.02
        px = side * (0.74 + c[:, 1])
        py = 0.02 + c[:, 0]
        pz = c[:, 2]
        nx = side * c[:, 4]
        ny = c[:, 3]
        nz = c[:, 5]
        c[:, 0], c[:, 1], c[:, 2] = px, py, pz
        c[:, 3], c[:, 4], c[:, 5] = nx, ny, nz
        if side > 0:
            tris = c.reshape(-1, 3, 8)
            tris[:, [1, 2], :] = tris[:, [2, 1], :]
            c = tris.reshape(-1, 8)
        parts.append(c.reshape(-1))
    return _concat(parts)


def build_red_roblox_scarf(segs=26):
    """
    Faithful 3D model of Roblox's iconic Red ROBLOX Scarf (144303198) / Stylish ROBLOX Scarf (138054773):
      - Sculpted plush draped neck-wrap ring sitting snugly around R6 collar
      - Iconic single clean hanging vertical front scarf tail draping down the right-front chest!
    Origin sits at torso neck base (y=1.98 on torso_pivot).
    """
    # 1. Plush sculpted collar wrap (rounded torus-like ring hugging neck & shoulders)
    collar_prof = [
        (0.56, -0.14),
        (0.84, -0.16),
        (0.95, -0.06),
        (0.96,  0.10),
        (0.90,  0.22),
        (0.74,  0.25),
        (0.58,  0.20),
        (0.56, -0.14),
    ]
    parts = [_lathe(collar_prof, segs=segs)]

    # 2. Iconic hanging vertical front scarf tail (exact Red ROBLOX Scarf 144303198 silhouette!)
    # Smooth curved 3D ribbon dropping cleanly down front-right chest (proud of torso z=0.50!)
    tail_steps = 10
    tw = 0.22  # half-width (total width 0.44)
    td = 0.055  # half-thickness
    t_rings = []
    for i in range(tail_steps + 1):
        u = i / tail_steps
        # Gentle organic drape curve outward over collar then straight down chest
        cx = 0.34 + math.sin(u * 1.4) * 0.05
        cy = 0.12 - u * 1.32
        cz = 0.64 + math.sin(u * math.pi) * 0.04 - u * 0.06
        w_cur = tw * (0.86 + 0.18 * u)
        t_rings.append([
            np.array([cx - w_cur, cy, cz + td], dtype=np.float32),
            np.array([cx + w_cur, cy, cz + td], dtype=np.float32),
            np.array([cx + w_cur, cy, cz - td], dtype=np.float32),
            np.array([cx - w_cur, cy, cz - td], dtype=np.float32),
        ])
    verts = []
    for i in range(tail_steps):
        r0, r1 = t_rings[i], t_rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            a, b, c, d = r0[k], r0[kn], r1[kn], r1[k]
            n = _normalize(np.cross(b - a, d - a))
            for tri in ((a, b, c), (a, c, d)):
                for p in tri:
                    verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], 0.5, 0.5])
    # Bottom end cap
    rb = t_rings[-1]
    for tri in ((rb[0], rb[1], rb[2]), (rb[0], rb[2], rb[3])):
        for p in tri:
            verts.extend([p[0], p[1], p[2], 0.0, -1.0, 0.0, 0.5, 0.5])
    parts.append(np.array(verts, dtype=np.float32))
    return _concat(parts)


def build_hair_beautiful_roblox():
    """
    Faithful 3D sculpted Roblox Catalog Hair inspired by Beautiful Hair for Beautiful People (16630147)
    & Brown Charmer Hair (376548738):
      - High clean hairline cap (y_base=0.29 — ZERO visor bar across eyebrows!)
      - Bold chunky sculpted side-swept fringe curving cleanly ABOVE eyes
      - Dramatic swept-back layered anime-Roblox spiky silhouette!
    """
    parts = [_hair_cap(radius=0.71, y_base=0.29, y_top=0.80, segs=28)]
    # 1. Chunky sculpted overlapping swept-right bangs across upper forehead (100% clear of eyes & brows!)
    bangs = [
        ((-0.42, 0.68, 0.42), (-0.58, 0.54, 0.64), (-0.68, 0.30, 0.60), (-0.70, -0.06, 0.44), 0.28, 0.13),
        ((-0.24, 0.73, 0.44), (-0.34, 0.62, 0.70), (-0.42, 0.48, 0.72), (-0.48, 0.32, 0.66), 0.28, 0.12),
        ((-0.06, 0.76, 0.44), (-0.04, 0.66, 0.74), ( 0.04, 0.52, 0.76), ( 0.14, 0.38, 0.71), 0.30, 0.12),
        (( 0.08, 0.74, 0.42), ( 0.28, 0.64, 0.72), ( 0.46, 0.48, 0.68), ( 0.60, 0.30, 0.56), 0.30, 0.12),
        (( 0.26, 0.68, 0.38), ( 0.52, 0.54, 0.62), ( 0.68, 0.28, 0.54), ( 0.72, -0.08, 0.40), 0.28, 0.13),
    ]
    for p0, p1, p2, p3, w, th in bangs:
        parts.append(build_hair_strand(p0, p1, p2, p3, width=w, thickness=th))

    # 2. Sleek sideburns & swept-back side volume (fits cleanly under Workclock Headphones!)
    for s in (-1.0, 1.0):
        parts.append(build_hair_strand((s * 0.42, 0.60, 0.14), (s * 0.73, 0.38, 0.14), (s * 0.76, 0.02, 0.06), (s * 0.65, -0.40, -0.04), width=0.28, thickness=0.13))
        parts.append(build_hair_strand((s * 0.40, 0.58, -0.16), (s * 0.75, 0.34, -0.24), (s * 0.78, -0.04, -0.34), (s * 0.65, -0.44, -0.42), width=0.30, thickness=0.13))

    # 3. Iconic Beautiful Hair / Charmer swept-back spikes flaring dynamically off rear!
    for deg in (-110, -78, -48, -18, 12, 42, 74, 106):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        flare = 1.12 if abs(deg) < 60 else 0.96
        parts.append(build_hair_strand(
            (sx * 0.26, 0.70, sz * 0.26),
            (sx * 0.72, 0.58, sz * 0.72),
            (sx * 0.90 * flare, 0.30, sz * 0.94 * flare),
            (sx * 0.82 * flare, -0.36, sz * 0.92 * flare),
            width=0.32, thickness=0.15
        ))
    # Rear windswept spikes tucked behind the Workclock headband arch!
    for xoff, lift in ((-0.26, 0.18), (0.0, 0.24), (0.28, 0.18)):
        parts.append(build_hair_strand(
            (xoff * 0.5, 0.68, -0.14),
            (xoff * 0.9, 0.78 + lift * 0.4, -0.44),
            (xoff * 1.1, 0.74 + lift * 0.6, -0.78),
            (xoff * 1.2, 0.52 + lift * 0.3, -1.08),
            width=0.26, thickness=0.13
        ))
    return _concat(parts)


def build_roblox_cap(segs=26):
    """Authentic Classic ROBLOX Baseball Cap (417457461 / 48474313): smooth dome + curved front visor!"""
    dome = _lathe([
        (0.00, 0.16),
        (0.66, 0.16),
        (0.73, 0.22),
        (0.74, 0.38),
        (0.70, 0.56),
        (0.54, 0.70),
        (0.28, 0.78),
        (0.00, 0.80),
    ], segs=segs)
    # Curved rounded visor brim sticking cleanly forward (+Z)
    brim_steps = 12
    verts = []
    for i in range(brim_steps):
        t0, t1 = i / brim_steps, (i + 1) / brim_steps
        a0 = math.radians(-58.0 + t0 * 116.0)
        a1 = math.radians(-58.0 + t1 * 116.0)
        # Inner edge at dome r=0.70, outer edge extending forward to r=1.22 at center!
        r_out0 = 0.74 + 0.50 * math.cos(a0 * 1.1)
        r_out1 = 0.74 + 0.50 * math.cos(a1 * 1.1)
        y_in = 0.24
        y_out0 = 0.14 + 0.04 * math.cos(a0 * 1.5)
        y_out1 = 0.14 + 0.04 * math.cos(a1 * 1.5)
        p00 = np.array([math.sin(a0) * 0.68, y_in, math.cos(a0) * 0.68], dtype=np.float32)
        p10 = np.array([math.sin(a1) * 0.68, y_in, math.cos(a1) * 0.68], dtype=np.float32)
        p11 = np.array([math.sin(a1) * r_out1, y_out1, math.cos(a1) * r_out1], dtype=np.float32)
        p01 = np.array([math.sin(a0) * r_out0, y_out0, math.cos(a0) * r_out0], dtype=np.float32)
        # Top & bottom faces (thin solid visor, thickness 0.05)
        th = np.array([0.0, 0.045, 0.0], dtype=np.float32)
        nt = _normalize(np.cross(p11 - p00, p10 - p00))
        if nt[1] < 0:
            nt = -nt
        for a, b, c in ((p00 + th, p01 + th, p11 + th), (p00 + th, p11 + th, p10 + th)):
            for p in (a, b, c):
                verts.extend([p[0], p[1], p[2], nt[0], nt[1], nt[2], 0.5, 0.5])
        for a, b, c in ((p00, p11, p01), (p00, p10, p11)):
            for p in (a, b, c):
                verts.extend([p[0], p[1], p[2], -nt[0], -nt[1], -nt[2], 0.5, 0.5])
        # Front rim edge
        nf = _normalize(np.array([math.sin(0.5 * (a0 + a1)), 0.0, math.cos(0.5 * (a0 + a1))], dtype=np.float32))
        for a, b, c in ((p01, p11, p11 + th), (p01, p11 + th, p01 + th)):
            for p in (a, b, c):
                verts.extend([p[0], p[1], p[2], nf[0], nf[1], nf[2], 0.5, 0.5])
    return _concat([dome, np.array(verts, dtype=np.float32)])


def build_classic_fedora(segs=44):
    """
    Authentic Sculpted Classic ROBLOX Fedora (1029025):
      - Swooping organic curved fedora brim (dips down gracefully in front +Z, curls up in back -Z!)
      - Tapered oval crown with real front-side pinches & center top crease indent!
      - Silky-smooth per-vertex normals with a crisp tailored seam where the brim meets the crown!
    """
    # Split cleanly into 2 smooth-shaded groups at the brim-to-crown crease:
    #   Group 0 (brim): underside -> outer lip -> upper brim to crown base
    #   Group 1 (crown): vertical crown walls -> front pinch -> top crease -> apex
    groups = [
        [
            (0.58,  0.00),
            (1.04, -0.02),
            (1.13,  0.03),
            (1.09,  0.09),
            (0.74,  0.13),
        ],
        [
            (0.74,  0.13),
            (0.73,  0.32),
            (0.70,  0.54),
            (0.62,  0.76),
            (0.48,  0.86),
            (0.24,  0.84),
            (0.00,  0.80),
        ],
    ]

    def deform(r, y, theta, is_brim):
        # theta=0 is +X, pi/2 is +Z (front), -pi/2 is -Z (back)
        ct, st = math.cos(theta), math.sin(theta)
        # Elongate slightly front-to-back (authentic fedora oval plan!)
        x = r * ct * 0.96
        z = r * st * 1.08
        yy = y
        # 1. Classic swooping fedora brim curve: front dips down (-0.09), back curls up (+0.11)!
        if is_brim and r > 0.72:
            brim_f = min(1.0, (r - 0.72) / 0.40)
            yy += brim_f * (-0.09 * st + 0.04 * (ct * ct))
        # 2. Classic pinched front sides on upper crown (around z > 0, y in 0.28..0.86)
        if not is_brim and y > 0.28:
            up_f = min(1.0, (y - 0.28) / 0.54)
            front_f = max(0.0, st)
            pinch = 0.16 * up_f * (front_f ** 1.6) * (abs(ct) ** 0.7)
            x *= (1.0 - pinch)
            # Subtle center top crease running front-to-back along X=0
            if y > 0.74:
                crease = 0.085 * math.exp(-((x / 0.26) ** 2)) * (1.0 - 0.35 * abs(st))
                yy -= crease
        return np.array([x, yy, z], dtype=np.float32)

    verts = []
    for g_idx, prof in enumerate(groups):
        is_brim = (g_idx == 0)
        n_rings = len(prof)
        grid = [[deform(r, y, 2.0 * math.pi * s / segs, is_brim) for s in range(segs)] for (r, y) in prof]

        # Compute oriented outward face normal for each quad (i, s)
        q_norm = [[None] * segs for _ in range(n_rings - 1)]
        q_flip = [[False] * segs for _ in range(n_rings - 1)]
        for i in range(n_rings - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                p00, p10, p11, p01 = grid[i][s], grid[i][sn], grid[i + 1][sn], grid[i + 1][s]
                e1, e2 = p10 - p00, p01 - p00
                cr = np.cross(e1, e2)
                if np.linalg.norm(cr) < 1e-7:
                    cr = np.cross(p11 - p10, p01 - p10)
                n1 = _normalize(cr)
                c_mid = (p00 + p10 + p11 + p01) * 0.25
                if is_brim:
                    # Underside faces down (-Y), outer lip faces radially out, upper brim faces up (+Y)
                    if i == 0:
                        ref = np.array([0.0, -1.0, 0.0], dtype=np.float32)
                    elif i == 1:
                        ref = np.array([c_mid[0], -0.15, c_mid[2]], dtype=np.float32)
                    elif i == 2:
                        ref = np.array([c_mid[0], 0.35, c_mid[2]], dtype=np.float32)
                    else:
                        ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
                else:
                    ref = np.array([c_mid[0], 0.75 if i >= n_rings - 3 else 0.08, c_mid[2]], dtype=np.float32)
                if np.dot(n1, ref) < 0:
                    n1 = -n1
                    q_flip[i][s] = True
                q_norm[i][s] = n1

        # Smooth per-vertex normals by averaging adjacent quads in this smooth group
        v_norm = [[np.zeros(3, dtype=np.float32) for _ in range(segs)] for _ in range(n_rings)]
        for i in range(n_rings):
            for s in range(segs):
                sp = (s - 1) % segs
                acc = np.zeros(3, dtype=np.float32)
                if i > 0:
                    acc += q_norm[i - 1][sp] + q_norm[i - 1][s]
                if i < n_rings - 1:
                    acc += q_norm[i][sp] + q_norm[i][s]
                v_norm[i][s] = _normalize(acc)
        # Crown center apex (r == 0) gets uniform +Y normal
        if not is_brim:
            for s in range(segs):
                v_norm[n_rings - 1][s] = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        for i in range(n_rings - 1):
            v0 = i / max(1, n_rings - 1)
            v1 = (i + 1) / max(1, n_rings - 1)
            for s in range(segs):
                sn = (s + 1) % segs
                u0, u1 = s / segs, (s + 1) / segs
                d00 = (grid[i][s],     v_norm[i][s],     u0, v0)
                d10 = (grid[i][sn],    v_norm[i][sn],    u1, v0)
                d11 = (grid[i + 1][sn], v_norm[i + 1][sn], u1, v1)
                d01 = (grid[i + 1][s],  v_norm[i + 1][s],  u0, v1)
                if q_flip[i][s]:
                    tris = ((d00, d01, d11), (d00, d11, d10))
                else:
                    tris = ((d00, d10, d11), (d00, d11, d01))
                for tri in tris:
                    for p, n, uu, vv in tri:
                        verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], uu, vv])
    return np.array(verts, dtype=np.float32)


def build_fedora_band(segs=44):
    """Crisp contrasting smooth-shaded crimson ribbon band hugging the Classic ROBLOX Fedora crown base!"""
    prof = [(0.745, 0.13), (0.765, 0.14), (0.755, 0.30), (0.725, 0.31)]
    n_rings = len(prof)
    grid = []
    norms = []
    for i, (r, y) in enumerate(prof):
        ring = []
        nring = []
        ny = -0.35 if i == 0 else (0.35 if i == n_rings - 1 else 0.0)
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            ct, st = math.cos(th), math.sin(th)
            ring.append(np.array([r * ct * 0.96, y, r * st * 1.08], dtype=np.float32))
            # Exact analytical smooth outward ellipse normal
            nring.append(_normalize(np.array([ct / 0.96, ny, st / 1.08], dtype=np.float32)))
        grid.append(ring)
        norms.append(nring)
    verts = []
    for i in range(n_rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            p00, p10, p11, p01 = grid[i][s], grid[i][sn], grid[i + 1][sn], grid[i + 1][s]
            n00, n10, n11, n01 = norms[i][s], norms[i][sn], norms[i + 1][sn], norms[i + 1][s]
            fn = _normalize(np.cross(p10 - p00, p01 - p00))
            c_mid = (p00 + p10 + p11 + p01) * 0.25
            if np.dot(fn, np.array([c_mid[0], 0.0, c_mid[2]], dtype=np.float32)) < 0:
                tris = (((p00, n00), (p01, n01), (p11, n11)), ((p00, n00), (p11, n11), (p10, n10)))
            else:
                tris = (((p00, n00), (p10, n10), (p11, n11)), ((p00, n00), (p11, n11), (p01, n01)))
            for tri in tris:
                for p, n in tri:
                    verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], s / segs, i / 3.0])
    return np.array(verts, dtype=np.float32)


def build_hair_shaggy_roblox():
    """Authentic Classic Roblox Shaggy (20573078) / Trecky Hair (32278814) solid sculpted locks (clear of brows!)."""
    parts = [_hair_cap(radius=0.71, y_base=0.28, y_top=0.78, segs=26)]
    for bx in (-0.36, -0.18, 0.0, 0.18, 0.36):
        parts.append(build_hair_strand(
            (bx * 0.55, 0.72, 0.38), (bx * 0.92, 0.62, 0.70), (bx * 1.04, 0.46, 0.74), (bx * 1.06, 0.32, 0.69),
            width=0.28, thickness=0.12
        ))
    for deg in (-145, -115, -85, -55, -25, 5, 35, 65, 95, 125, 155):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        parts.append(build_hair_strand(
            (sx * 0.30, 0.66, sz * 0.30),
            (sx * 0.76, 0.46, sz * 0.76),
            (sx * 0.84, 0.04, sz * 0.84),
            (sx * 0.76, -0.44, sz * 0.82),
            width=0.32, thickness=0.14
        ))
    return _concat(parts)


# ---------------------------------------------------------------------------
# 3. ROBLOX UGC LAYERED ANIME HAIR MESHES (SORA, BACON/TOMI, LONG GIRL, SPIKY)
# ---------------------------------------------------------------------------
def _hair_cap(radius=0.69, y_base=0.10, y_top=0.76, segs=24):
    """Smooth snug inner hair cap covering the crown so no head clips between locks."""
    prof = [
        (radius * 0.94, y_base),
        (radius * 1.00, y_base + 0.16),
        (radius * 0.98, y_base + 0.36),
        (radius * 0.82, y_base + 0.54),
        (radius * 0.46, y_top - 0.04),
        (0.0, y_top),
    ]
    return _lathe(prof, segs=segs)


def build_hair_sora_ugc():
    """
    Sora's Rank-S layered silver-white Roblox UGC anime hair (inspired by Aria in 01, 03, 05, 10):
      - Full layered crown & back hair shell
      - Swept parted curtain bangs arching cleanly ABOVE her cyan anime eyes
      - Curved framing side locks hugging her cheeks cleanly down past her chin
      - Layered spiky back tufts
    """
    parts = [_hair_cap(radius=0.71, y_base=0.14, y_top=0.78)]

    # 1. Swept parting bangs (forehead curtain parting left & right, ZERO eye obstruction!)
    parts.append(build_hair_strand((0.02, 0.68, 0.32), (-0.20, 0.64, 0.68), (-0.48, 0.44, 0.74), (-0.64, 0.08, 0.58), width=0.25, thickness=0.12))
    parts.append(build_hair_strand((-0.02, 0.68, 0.32), (0.20, 0.64, 0.68), (0.48, 0.44, 0.74), (0.64, 0.08, 0.58), width=0.25, thickness=0.12))
    # Wispy center forehead accent lock (stops high above brows!)
    parts.append(build_hair_strand((0.0, 0.72, 0.28), (0.04, 0.68, 0.66), (0.08, 0.54, 0.76), (0.14, 0.36, 0.72), width=0.17, thickness=0.09))
    parts.append(build_hair_strand((0.0, 0.72, 0.28), (-0.08, 0.68, 0.66), (-0.18, 0.56, 0.75), (-0.28, 0.38, 0.71), width=0.16, thickness=0.09))

    # 2. Long curved cheek-framing anime side locks hugging outer temples down to shoulders
    for s in (-1.0, 1.0):
        parts.append(build_hair_strand((s * 0.28, 0.64, 0.24), (s * 0.68, 0.48, 0.42), (s * 0.80, 0.02, 0.38), (s * 0.66, -0.68, 0.26), width=0.26, thickness=0.13))
        parts.append(build_hair_strand((s * 0.36, 0.58, 0.02), (s * 0.76, 0.34, 0.10), (s * 0.84, -0.14, 0.05), (s * 0.72, -0.78, -0.04), width=0.27, thickness=0.13))
        parts.append(build_hair_strand((s * 0.38, 0.52, -0.22), (s * 0.74, 0.24, -0.30), (s * 0.78, -0.22, -0.34), (s * 0.62, -0.70, -0.38), width=0.26, thickness=0.13))

    # 3. Voluminous crown & back layered spikes wrapping cleanly around the rear of the head
    for deg in (-150, -125, -95, -65, -35, 0, 35, 65, 95, 125, 150):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)  # -Z is back of head
        if abs(deg) <= 105:
            parts.append(build_hair_strand(
                (sx * 0.25, 0.70, sz * 0.25),
                (sx * 0.74, 0.56, sz * 0.74),
                (sx * 0.86, 0.12, sz * 0.86),
                (sx * 0.70, -0.58, sz * 0.76),
                width=0.28, thickness=0.14
            ))
    # Top dynamic crown ahoge/volume layers
    for s in (-1.0, 1.0):
        parts.append(build_hair_strand((0.0, 0.74, 0.08), (s * 0.34, 0.84, -0.12), (s * 0.68, 0.64, -0.46), (s * 0.86, 0.26, -0.74), width=0.22, thickness=0.11))

    return _concat(parts)


def build_hair_sora_ponytail():
    """Sora's sweeping multi-strand high anime ponytail (attached at back-top of head so it sways dynamically!)."""
    parts = [
        build_hair_strand((0.0, 0.0, 0.0), (0.0, 0.24, -0.52), (0.0, -0.18, -1.24), (0.0, -0.92, -1.78), width=0.34, thickness=0.18, steps=10),
        build_hair_strand((0.0, 0.0, 0.0), (-0.18, 0.16, -0.46), (-0.34, -0.26, -1.08), (-0.42, -0.88, -1.52), width=0.25, thickness=0.13, steps=9),
        build_hair_strand((0.0, 0.0, 0.0), (0.18, 0.16, -0.46), (0.34, -0.26, -1.08), (0.42, -0.88, -1.52), width=0.25, thickness=0.13, steps=9),
        build_hair_strand((0.0, 0.0, 0.0), (-0.10, 0.34, -0.50), (-0.22, 0.04, -1.26), (-0.26, -0.56, -1.86), width=0.21, thickness=0.11, steps=9),
        build_hair_strand((0.0, 0.0, 0.0), (0.10, 0.34, -0.50), (0.22, 0.04, -1.26), (0.26, -0.56, -1.86), width=0.21, thickness=0.11, steps=9),
    ]
    return _concat(parts)


def build_hair_bacon_ugc():
    """
    Authentic iconic Roblox Bacon Hair / Pal Hair (seen on Nico/Tomi & students in 05, 07, 08!):
    Chunky layered messy curved locks sticking playfully around forehead, temples, sides & back.
    """
    parts = [_hair_cap(radius=0.70, y_base=0.26, y_top=0.76)]

    # Iconic messy forehead bangs (5 chunky angled Roblox bacon locks cleanly above brow line!)
    bang_specs = [
        ((-0.18, 0.66, 0.38), (-0.46, 0.58, 0.68), (-0.64, 0.38, 0.72), (-0.70, 0.14, 0.60), 0.21),
        ((-0.06, 0.70, 0.38), (-0.22, 0.62, 0.72), (-0.34, 0.46, 0.78), (-0.38, 0.30, 0.72), 0.20),
        (( 0.00, 0.72, 0.36), ( 0.02, 0.64, 0.74), ( 0.05, 0.48, 0.80), ( 0.08, 0.32, 0.74), 0.21),
        (( 0.08, 0.70, 0.38), ( 0.24, 0.62, 0.72), ( 0.36, 0.46, 0.78), ( 0.40, 0.30, 0.72), 0.20),
        (( 0.18, 0.66, 0.38), ( 0.46, 0.58, 0.68), ( 0.64, 0.38, 0.72), ( 0.70, 0.14, 0.60), 0.21),
    ]
    for p0, p1, p2, p3, w in bang_specs:
        parts.append(build_hair_strand(p0, p1, p2, p3, width=w, thickness=0.12))

    # Flared side & back choppy spiky locks (classic messy Roblox hair silhouette!)
    for deg in (-140, -110, -80, -50, -20, 10, 40, 70, 100, 130):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        flare = 1.06 if (deg % 20 == 0) else 0.94
        parts.append(build_hair_strand(
            (sx * 0.30, 0.64, sz * 0.30),
            (sx * 0.74, 0.48, sz * 0.74),
            (sx * 0.88 * flare, 0.14, sz * 0.88 * flare),
            (sx * 0.82 * flare, -0.32, sz * 0.82 * flare),
            width=0.26, thickness=0.14
        ))
    # Top spiky tufts
    for s, zoff in ((-1, 0.05), (1, 0.05), (0, -0.15)):
        parts.append(build_hair_strand(
            (s * 0.10, 0.68, zoff),
            (s * 0.34, 0.86, zoff - 0.12),
            (s * 0.62, 0.82, zoff - 0.32),
            (s * 0.80, 0.64, zoff - 0.48),
            width=0.20, thickness=0.11
        ))
    return _concat(parts)


def build_hair_long_girl_ugc():
    """Authentic Roblox UGC Long Flowing Anime Girl Hair (seen on academy girls in 01 & 05!)."""
    parts = [_hair_cap(radius=0.71, y_base=0.26, y_top=0.78)]
    # Cute straight-swept bangs cleanly above brow
    for bx in (-0.36, -0.12, 0.12, 0.36):
        parts.append(build_hair_strand(
            (bx * 0.5, 0.70, 0.35), (bx * 0.9, 0.62, 0.70), (bx * 1.05, 0.48, 0.74), (bx * 1.1, 0.34, 0.70),
            width=0.22, thickness=0.10
        ))
    # Long flowing side & back locks cascading past shoulders
    for deg in (-125, -98, -72, -45, -18, 18, 45, 72, 98, 125):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        drop = -1.35 if abs(deg) < 90 else -1.05
        parts.append(build_hair_strand(
            (sx * 0.32, 0.64, sz * 0.32),
            (sx * 0.76, 0.36, sz * 0.76),
            (sx * 0.84, -0.35, sz * 0.84),
            (sx * 0.76, drop, sz * 0.88),
            width=0.30, thickness=0.14
        ))
    return _concat(parts)


def build_hair_spiky_ugc():
    """Classic Roblox Shonen Spiky Hair for male students."""
    parts = [_hair_cap(radius=0.70, y_base=0.18, y_top=0.74)]
    for deg in range(-150, 180, 35):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        up = 0.28 if abs(deg) > 100 else 0.10
        parts.append(build_hair_strand(
            (sx * 0.26, 0.66, sz * 0.26),
            (sx * 0.66, 0.78 + up, sz * 0.66),
            (sx * 0.96, 0.66 + up * 1.4, sz * 0.96),
            (sx * 1.12, 0.44 + up * 1.2, sz * 1.12),
            width=0.22, thickness=0.12
        ))
    return _concat(parts)


# ---------------------------------------------------------------------------
# 4. ROBLOX ACCESSORIES: ROUND GLASSES, TRAFFIC CONE, DIAMOND SWORD BLADE
# ---------------------------------------------------------------------------
def build_torus(major_r=0.22, minor_r=0.032, segs_maj=22, segs_min=10):
    """Smooth torus in XY plane (for glasses rims, hair rings, chandelier rings!)."""
    verts = []
    for i in range(segs_maj):
        u0 = 2 * math.pi * i / segs_maj
        u1 = 2 * math.pi * (i + 1) / segs_maj
        for j in range(segs_min):
            v0 = 2 * math.pi * j / segs_min
            v1 = 2 * math.pi * (j + 1) / segs_min

            def pt(u, v):
                cu, su, cv, sv = math.cos(u), math.sin(u), math.cos(v), math.sin(v)
                r = major_r + minor_r * cv
                return (r * cu, r * su, minor_r * sv, cu * cv, su * cv, sv, u / (2 * math.pi), v / (2 * math.pi))

            p00, p10, p11, p01 = pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)
            for vtx in (p00, p10, p11, p00, p11, p01):
                verts.extend(vtx)
    return np.array(verts, dtype=np.float32)


def build_scarf_ugc():
    """Cute Roblox UGC wrapped neck scarf collar + flowing trailing scarf tail!"""
    parts = [
        # Snug wrapped neck collar ring (lathed rounded ring)
        _lathe([
            (0.62, -0.14), (0.86, -0.14), (0.92, -0.06), (0.92, 0.14), (0.84, 0.20), (0.62, 0.20), (0.62, -0.14)
        ], segs=20),
        # Sweeping scarf tail draping over left shoulder/back
        build_hair_strand((0.55, 0.04, 0.40), (0.96, -0.02, 0.18), (1.36, -0.14, -0.26), (1.68, -0.22, -0.64),
                          width=0.26, thickness=0.08, steps=8),
    ]
    return _concat(parts)


def build_slash_arc(inner_r=2.48, outer_r=3.15, arc_deg=128.0, segs=22):
    """Sleek razor-sharp glowing crescent anime sword-slash arc ribbon in XY plane."""
    verts = []
    half = math.radians(arc_deg * 0.5)
    for i in range(segs):
        t0, t1 = i / segs, (i + 1) / segs
        a0 = -half + t0 * (2 * half)
        a1 = -half + t1 * (2 * half)
        # Taper thickness toward leading & trailing tips
        w0 = math.sin(t0 * math.pi)
        w1 = math.sin(t1 * math.pi)
        r0_in = outer_r - (outer_r - inner_r) * w0
        r1_in = outer_r - (outer_r - inner_r) * w1
        p00 = (math.cos(a0) * r0_in, math.sin(a0) * r0_in, 0.0)
        p10 = (math.cos(a0) * outer_r, math.sin(a0) * outer_r, 0.0)
        p11 = (math.cos(a1) * outer_r, math.sin(a1) * outer_r, 0.0)
        p01 = (math.cos(a1) * r1_in, math.sin(a1) * r1_in, 0.0)
        for p, uv in ((p00, (t0, 0)), (p10, (t0, 1)), (p11, (t1, 1)),
                      (p00, (t0, 0)), (p11, (t1, 1)), (p01, (t1, 0))):
            verts.extend([p[0], p[1], p[2], 0, 0, 1, uv[0], uv[1]])
    return np.array(verts, dtype=np.float32)


def build_diamond_blade():
    """Crisp Roblox sword blade with diamond cross-section & tapered point (height=1.0, base y=0, tip y=1)."""
    # 4-sided ridge cross-section: wide X, sharp thin Z ridge
    rings = [
        (0.00, 0.50, 0.50),
        (0.84, 0.44, 0.46),
        (1.00, 0.00, 0.00),
    ]
    pts_dir = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    verts = []
    for ri in range(len(rings) - 1):
        y0, wx0, wz0 = rings[ri]
        y1, wx1, wz1 = rings[ri + 1]
        for k in range(4):
            kn = (k + 1) % 4
            dx0, dz0 = pts_dir[k]
            dx1, dz1 = pts_dir[kn]
            p00 = np.array([dx0 * wx0, y0, dz0 * wz0], dtype=np.float32)
            p10 = np.array([dx1 * wx0, y0, dz1 * wz0], dtype=np.float32)
            p11 = np.array([dx1 * wx1, y1, dz1 * wz1], dtype=np.float32)
            p01 = np.array([dx0 * wx1, y1, dz0 * wz1], dtype=np.float32)
            # Crisp faceted flat normal so sword blade gleams like real Roblox crystal/metal!
            n = _normalize(np.cross(p10 - p00, p01 - p00))
            for a, b, c in ((p00, p10, p11), (p00, p11, p01)):
                for p in (a, b, c):
                    verts.extend([p[0], p[1], p[2], n[0], n[1], n[2], 0.5, p[1]])
    return np.array(verts, dtype=np.float32)
