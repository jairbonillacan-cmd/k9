"""
7 Bespoke 3D Roblox Sets for EP1 (15-Minute Storytime Episode):
  1. coliseo      — Floating Sunset Coliseo Celestial (gold arches, magic ring, clouds, 24 crowd, confetti!)
  2. guild_hall   — Grand Salón de Gremios (marble hall, spinning 3D Ruleta, Guild Ranking Board, golden Trophy!)
  3. night_market — Rainy Neon Mercado Nocturno (brick alley, glowing TACOS sign, wet puddles, rain, Beto's Jelly Wall!)
  4. harbor_cafe  — Warm Sunlit Cafetería del Puerto (wood booths, steaming soup & tacos, sunlit ocean harbor view!)
  5. lava_bridge  — Volcanic Puente de Lava (bubbling glowing magma chasm, suspended basalt bridges, collapsible gap!)
  6. starlit_pier — Serene Starlit Ocean Pier at Night (shimmering dark ocean, wooden pier, glowing hanging lanterns!)
  7. ice_vault    — Frozen Crystal Bóveda de Hielo (translucent crystal pillars, ice cage, glowing crystal crown, portal!)
"""
import math
import numpy as np


def _trs(pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = pos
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
    if scale != (1, 1, 1):
        sc = np.eye(4, dtype=np.float32)
        sc[0, 0], sc[1, 1], sc[2, 2] = scale
        m = m @ sc
    return m


def _draw_trophy(eng, pos, scale=1.0, t=0.0):
    """Gleaming golden Copa de los 5 Reinos trophy on a marble pedestal."""
    x, y, z = pos
    eng.queue("box", _trs((x, y + 0.75 * scale, z), (0, 0, 0), (1.7 * scale, 1.5 * scale, 1.7 * scale)),
              color=(0.92, 0.89, 0.82, 1.0), tex=eng.tex["guild_marble"], spec_str=0.32)
    eng.queue("box", _trs((x, y + 1.54 * scale, z), (0, 0, 0), (1.92 * scale, 0.16 * scale, 1.92 * scale)),
              color=(0.94, 0.76, 0.24, 1.0), spec_str=0.72, spec_pow=48.0)
    # Floating rotating golden chalice
    bob = math.sin(t * 2.6) * 0.08 * scale
    ty = y + 2.32 * scale + bob
    rot_y = (t * 28.0) % 360.0
    eng.queue("cyl", _trs((x, ty - 0.56 * scale, z), (0, rot_y, 0), (0.76 * scale, 0.20 * scale, 0.76 * scale)),
              color=(0.98, 0.80, 0.22, 1.0), spec_str=0.88, spec_pow=64.0, emissive=0.22)
    eng.queue("cyl", _trs((x, ty - 0.24 * scale, z), (0, rot_y, 0), (0.28 * scale, 0.52 * scale, 0.28 * scale)),
              color=(0.98, 0.80, 0.22, 1.0), spec_str=0.88, spec_pow=64.0, emissive=0.22)
    eng.queue("cyl", _trs((x, ty + 0.34 * scale, z), (0, rot_y, 0), (1.02 * scale, 0.92 * scale, 1.02 * scale)),
              color=(1.0, 0.84, 0.26, 1.0), spec_str=0.92, spec_pow=64.0, emissive=0.35)
    for sx in (-0.64, 0.64):
        eng.queue("torus", _trs((x + sx * scale, ty + 0.34 * scale, z), (0, rot_y, 0), (1.15 * scale, 1.35 * scale, 0.9 * scale)),
                  color=(1.0, 0.86, 0.28, 1.0), spec_str=0.9, emissive=0.25)
    # 5 glowing kingdom gems orbiting rim!
    gem_cols = [
        (1.0, 0.82, 0.22), (0.36, 0.92, 1.0), (0.76, 0.36, 1.0),
        (1.0, 0.38, 0.24), (0.38, 0.96, 0.52),
    ]
    for i, gc in enumerate(gem_cols):
        ang = math.radians(rot_y + i * 72.0)
        gx = x + math.cos(ang) * 0.68 * scale
        gz = z + math.sin(ang) * 0.68 * scale
        eng.queue("sphere", _trs((gx, ty + 0.88 * scale, gz), (0, 0, 0), (0.18 * scale, 0.22 * scale, 0.18 * scale)),
                  color=(*gc, 1.0), emissive=1.35, cast_shadow=False)


# ===========================================================================
# SET 1: COLISEO CELESTIAL (GOLDEN SUNSET SKY ARENA + CROWD + CONFETTI!)
# ===========================================================================
def build_coliseo(eng, t, fx_set=None, draw_crowd_fn=None, victory=False):
    fx_set = fx_set or set()
    # Floating golden-stone circular battle platform
    eng.queue("cyl", _trs((0, -0.50, 0), (0, 0, 0), (19.6, 1.25, 19.6)),
              color=(0.94, 0.88, 0.78, 1.0), tex=eng.tex["guild_marble"], uv_scale=(4.0, 4.0), spec_str=0.26)
    # Ornate crimson-gold outer rim bevel
    eng.queue("cyl", _trs((0, -0.05, 0), (0, 0, 0), (20.4, 0.38, 20.4)),
              color=(0.94, 0.74, 0.24, 1.0), spec_str=0.62, spec_pow=46.0)
    # Glowing solar magic ring on the arena floor
    eng.queue("disk", _trs((0, 0.145, 0), (0, t * 7.5, 0), (12.8, 1.0, 12.8)),
              color=(1.0, 0.82, 0.34, 0.85), tex=eng.tex["magic"], emissive=0.72, cast_shadow=False, alpha=True)

    # Outer tiered Coliseo bleachers built as clean arc segments AROUND the perimeter (center battle ring 100% OPEN!)
    for tier, rad, y, h in [(0, 11.4, 0.65, 1.30), (1, 13.3, 1.95, 1.50), (2, 15.2, 3.45, 1.80)]:
        seg_n = 20
        for s in range(seg_n):
            deg = -180.0 + (s + 0.5) * (360.0 / seg_n)
            # Keep front camera corridor (+Z, around deg = +90) completely unobstructed!
            if 42.0 < deg < 138.0:
                continue
            ang = math.radians(deg)
            bx, bz = math.cos(ang) * rad, math.sin(ang) * rad
            arc_w = (2.0 * math.pi * rad / seg_n) * 1.08
            eng.queue("box", _trs((bx, y, bz), (0, -deg + 90.0, 0), (arc_w, h, 2.05)),
                      color=(0.86 - tier * 0.05, 0.78 - tier * 0.04, 0.68 - tier * 0.03, 1.0),
                      tex=eng.tex["stone_tile"], uv_scale=(1.6, 0.8), spec_str=0.14)

    # 12 Coliseo marble pillars & warm fluttering tournament banners
    for k in range(12):
        ang = math.radians(k * 30.0 + 15.0)
        px, pz = math.cos(ang) * 14.8, math.sin(ang) * 14.8
        if -0.35 < math.sin(ang) and abs(px) < 4.5 and pz > 6.0:
            continue  # Keep front camera corridor open!
        eng.queue("cyl", _trs((px, 4.6, pz), (0, 0, 0), (1.05, 8.6, 1.05)),
                  color=(0.95, 0.90, 0.80, 1.0), tex=eng.tex["guild_marble"], spec_str=0.22)
        eng.queue("box", _trs((px, 9.0, pz), (0, -math.degrees(ang), 0), (1.55, 0.65, 1.55)),
                  color=(0.96, 0.76, 0.24, 1.0), spec_str=0.65)
        # Burning golden braziers atop alternating pillars!
        if k % 2 == 0:
            fl = 1.0 + math.sin(t * 9.0 + k) * 0.14
            eng.queue("sphere", _trs((px, 9.75, pz), (0, 0, 0), (0.85 * fl, 1.25 * fl, 0.85 * fl)),
                      color=(1.0, 0.62, 0.18, 0.92), emissive=1.85, cast_shadow=False, alpha=True)
        else:
            b_col = (0.86, 0.18, 0.22, 1.0) if k % 4 == 1 else (0.18, 0.56, 0.82, 1.0)
            sway = math.sin(t * 2.8 + k) * 4.5
            eng.queue("box", _trs((px * 0.93, 6.2, pz * 0.93), (sway, -math.degrees(ang) + 90, 0), (0.14, 3.8, 1.25)),
                      color=b_col, tex=eng.tex["banner"], spec_str=0.14)

    # Fluffy golden-tinted clouds floating majestically below the Sky Coliseo!
    for ci, (cx, cy, cz, sx, sz) in enumerate([
        (-16, -2.8, -14, 9.5, 6.5), (15, -3.2, -16, 11.0, 7.2),
        (0, -4.0, -22, 14.0, 8.0), (-21, -2.0, 4, 8.5, 6.0), (22, -2.4, 3, 9.0, 6.2),
    ]):
        drift = math.sin(t * 0.35 + ci * 1.3) * 1.4
        eng.queue("sphere", _trs((cx + drift, cy, cz), (0, 0, 0), (sx, 2.8, sz)),
                  color=(1.0, 0.84, 0.70, 0.94), unlit=True, cast_shadow=False)

    # 24 cheering Roblox UGC crowd spectators around the Coliseo!
    if draw_crowd_fn is not None:
        draw_crowd_fn(t, hype=1.4 if victory else 0.85)

    # Floating colorful confetti shower during victory!
    if victory or "confetti" in fx_set:
        c_cols = [(1.0, 0.84, 0.22), (0.34, 0.92, 1.0), (1.0, 0.34, 0.52), (0.42, 0.98, 0.52), (0.86, 0.44, 1.0)]
        for i in range(42):
            seed = i * 1.61803
            cx = math.sin(seed * 7.3) * 8.2 + math.sin(t * 1.8 + seed) * 0.8
            cz = math.cos(seed * 5.1) * 6.8 + math.cos(t * 1.4 + seed) * 0.6
            cy = 9.5 - ((t * (1.8 + (i % 5) * 0.28) + i * 0.41) % 9.2)
            col = c_cols[i % len(c_cols)]
            eng.queue("box", _trs((cx, cy, cz), (t * 160 + i * 29, t * 110 + i * 41, i * 17), (0.24, 0.14, 0.04)),
                      color=(*col, 1.0), emissive=0.55, cast_shadow=False)

    return {
        "sky_key": "sky_sunset",
        "sun_dir": (0.58, 0.46, 0.66),
        "sun_col": (1.28, 0.94, 0.64),
        "sky_amb": (0.52, 0.38, 0.44),
        "gnd_amb": (0.36, 0.24, 0.20),
        "fog_col": (0.94, 0.58, 0.38),
        "fog_density": 0.014,
        "pt_lights": [
            ((0.0, 4.8, 0.0), (1.0, 0.78, 0.36), 15.0),
            ((-7.5, 6.2, -7.5), (1.0, 0.52, 0.20), 14.0),
            ((7.5, 6.2, -7.5), (1.0, 0.52, 0.20), 14.0),
        ],
    }


# ===========================================================================
# SET 2: SALÓN DE GREMIOS (GRAND HALL + RULETA 3D + GUILD BOARD + TROPHY!)
# ===========================================================================
def build_guild_hall(eng, t, fx_set=None, after_win=False):
    fx_set = fx_set or set()
    # Grand gold-veined marble floor + royal red carpet aisle
    eng.queue("box", _trs((0, -0.5, 0), (0, 0, 0), (34, 1.0, 32)),
              color=(0.98, 0.96, 0.92, 1.0), tex=eng.tex["guild_marble"], uv_scale=(6.5, 6.5), spec_str=0.30)
    eng.queue("box", _trs((0, 0.025, 0.5), (0, 0, 0), (4.8, 0.05, 22.0)),
              color=(0.78, 0.14, 0.20, 1.0), spec_str=0.10)
    for sx in (-2.55, 2.55):
        eng.queue("box", _trs((sx, 0.03, 0.5), (0, 0, 0), (0.28, 0.06, 22.0)),
                  color=(0.96, 0.78, 0.24, 1.0), spec_str=0.55)

    # Back marble cathedral wall + towering stained glass windows
    eng.queue("box", _trs((0, 6.5, -11.5), (0, 0, 0), (34, 13.5, 1.2)),
              color=(0.90, 0.86, 0.78, 1.0), tex=eng.tex["brick"], uv_scale=(5.0, 2.5), spec_str=0.14)
    for sx in (-10.2, 10.2):
        eng.queue("box", _trs((sx, 6.8, -10.75), (0, 0, 0), (3.8, 7.6, 0.18)),
                  color=(1, 1, 1, 1), tex=eng.tex["glass"], emissive=0.42)
    # Side colonnade pillars + guild banners
    for sx in (-12.5, 12.5):
        for pz in (-7.5, -1.5, 4.5):
            eng.queue("cyl", _trs((sx, 5.4, pz), (0, 0, 0), (1.35, 10.8, 1.35)),
                      color=(0.95, 0.91, 0.84, 1.0), tex=eng.tex["guild_marble"], spec_str=0.24)
            eng.queue("box", _trs((sx * 0.88, 7.2, pz), (0, 90 if sx < 0 else -90, 0), (0.12, 3.6, 1.35)),
                      color=(0.82, 0.16, 0.22, 1.0), tex=eng.tex["banner"])

    # GIANT ILLUMINATED GUILD RANKING BOARD (center back!)
    board_tex = eng.tex["guild_board_win"] if after_win else eng.tex["guild_board_99"]
    eng.queue("box", _trs((0, 6.35, -10.55), (0, 0, 0), (10.6, 6.75, 0.42)),
              color=(0.92, 0.74, 0.24, 1.0), spec_str=0.72)
    eng.queue("quad", _trs((0, 6.35, -10.30), (0, 0, 0), (10.0, 6.25, 1.0)),
              color=(1, 1, 1, 1), tex=board_tex, emissive=0.22, cast_shadow=False)

    # GIANT SPINNING 3D RULETA DE HABILIDADES (left stage!)
    rx, rz = -6.8, -6.4
    eng.queue("box", _trs((rx, 1.0, rz), (0, 18, 0), (2.4, 2.0, 1.6)),
              color=(0.24, 0.26, 0.36, 1.0), spec_str=0.40)
    wheel_spin = (t * 95.0) % 360.0 if not after_win else 20.0
    wheel_root = _trs((rx, 4.35, rz), (0, 18, 0))
    eng.queue("cyl", wheel_root @ _trs((0, 0, -0.14), (90, 0, 0), (4.6, 0.34, 4.6)),
              color=(0.94, 0.76, 0.24, 1.0), spec_str=0.70)
    eng.queue("quad", wheel_root @ _trs((0, 0, 0.12), (0, 0, wheel_spin), (4.35, 4.35, 1.0)),
              color=(1, 1, 1, 1), tex=eng.tex["roulette"], emissive=0.18, cast_shadow=False, alpha=True, double_sided=True)
    # Red pointer arrow at top of roulette!
    eng.queue("cone", wheel_root @ _trs((0, 2.50, 0.24), (180, 0, 0), (0.65, 0.95, 0.45)),
              color=(0.95, 0.18, 0.22, 1.0), emissive=0.45)

    # GLEAMING COPA DE LOS 5 REINOS TROPHY (right stage!)
    _draw_trophy(eng, (6.4, 0.0, -5.8), scale=1.05, t=t)

    # Confetti on award ceremony!
    if after_win or "confetti" in fx_set:
        c_cols = [(1.0, 0.84, 0.22), (0.34, 0.92, 1.0), (1.0, 0.34, 0.52), (0.42, 0.98, 0.52)]
        for i in range(30):
            seed = i * 2.13
            cx = math.sin(seed * 4.7) * 7.0
            cz = -2.0 + math.cos(seed * 3.1) * 4.5
            cy = 8.6 - ((t * 1.9 + i * 0.43) % 8.4)
            eng.queue("box", _trs((cx, cy, cz), (t * 150 + i * 20, i * 33, t * 90), (0.22, 0.14, 0.04)),
                      color=(*c_cols[i % 4], 1.0), emissive=0.55, cast_shadow=False)

    return {
        "sky_key": "sky_guild",
        "sun_dir": (0.42, 0.78, 0.46),
        "sun_col": (1.16, 1.08, 0.94),
        "sky_amb": (0.46, 0.50, 0.62),
        "gnd_amb": (0.32, 0.28, 0.24),
        "fog_col": (0.86, 0.88, 0.94),
        "fog_density": 0.010,
        "pt_lights": [
            ((0.0, 7.6, -6.5), (1.0, 0.90, 0.64), 18.0),
            ((6.4, 4.2, -5.0), (1.0, 0.82, 0.30), 12.0),
            ((-6.8, 5.2, -4.8), (0.62, 0.88, 1.0), 12.0),
        ],
    }


# ===========================================================================
# SET 3: MERCADO NOCTURNO (RAINY NEON ALLEY + TACOS AWNING + JELLY WALL!)
# ===========================================================================
def build_night_market(eng, t, fx_set=None):
    fx_set = fx_set or set()
    # Wet rain-slicked neon alley street
    eng.queue("box", _trs((0, -0.5, 0), (0, 0, 0), (24, 1.0, 34)),
              color=(0.88, 0.92, 1.0, 1.0), tex=eng.tex["wet_asphalt"], uv_scale=(4.0, 5.0), spec_str=0.72, spec_pow=58.0)

    # Brick cyber-market alley walls on left & right + back archway
    for sx in (-8.4, 8.4):
        eng.queue("box", _trs((sx, 5.5, -2.0), (0, 0, 0), (1.6, 11.5, 28.0)),
                  color=(0.48, 0.44, 0.56, 1.0), tex=eng.tex["brick_dark"], uv_scale=(6.0, 3.0), spec_str=0.22)
        # Glowing neon trim pipes running along walls!
        neon_c = (0.28, 0.94, 1.0, 1.0) if sx < 0 else (1.0, 0.34, 0.66, 1.0)
        eng.queue("box", _trs((sx * 0.89, 5.2, -2.0), (0, 0, 0), (0.14, 0.16, 22.0)),
                  color=neon_c, emissive=1.55, cast_shadow=False)

    # Back street alley shopfront & glowing TACOS EL PRO awning overhead (Nube floats under this!)
    eng.queue("box", _trs((0, 5.5, -13.5), (0, 0, 0), (18.0, 11.5, 1.4)),
              color=(0.36, 0.34, 0.48, 1.0), tex=eng.tex["brick_dark"], uv_scale=(4.0, 3.0))
    # Overhead red-and-white striped Taco Stall Awning at y=5.8!
    eng.queue("box", _trs((-1.8, 5.85, -3.5), (12, 0, 0), (7.4, 0.36, 4.4)),
              color=(0.88, 0.22, 0.28, 1.0), spec_str=0.28)
    eng.queue("box", _trs((-1.8, 5.75, -1.45), (0, 0, 0), (7.4, 0.42, 0.24)),
              color=(0.98, 0.92, 0.78, 1.0), emissive=0.22)
    # Glowing Neon 'TACOS EL PRO' sign above awning!
    eng.queue("quad", _trs((-1.8, 7.25, -1.30), (0, 0, 0), (6.4, 2.1, 1.0)),
              color=(1, 1, 1, 1), tex=eng.tex["neon_tacos"], emissive=0.95, cast_shadow=False)
    # Second Neon Sign on right wall ('COPA 5 REINOS')
    eng.queue("quad", _trs((7.3, 6.2, -6.5), (0, -90, 0), (5.8, 1.9, 1.0)),
              color=(1, 1, 1, 1), tex=eng.tex["neon_gremios"], emissive=0.90, cast_shadow=False)

    # Warm Wooden Taco Stand Cart & Hanging Glowing Paper Lanterns!
    eng.queue("box", _trs((-5.4, 1.25, -4.2), (0, 16, 0), (3.4, 2.4, 2.2)),
              color=(0.66, 0.40, 0.22, 1.0), tex=eng.tex["wood"], spec_str=0.18)
    for lx, lz, col in [
        (-5.2, -7.8, (1.0, 0.56, 0.24)), (5.2, -7.8, (0.34, 0.94, 1.0)),
        (-5.2, -0.5, (1.0, 0.36, 0.62)), (5.2, -0.5, (1.0, 0.80, 0.26)),
    ]:
        sw = math.sin(t * 2.2 + lx) * 4.0
        eng.queue("sphere", _trs((lx, 5.2, lz), (0, 0, sw), (0.72, 0.96, 0.72)),
                  color=(*col, 0.95), emissive=1.45, cast_shadow=False, alpha=True)

    # Animated falling neon-lit rain streaks!
    for i in range(44):
        rx = ((i * 3.71) % 14.0) - 7.0
        rz = ((i * 5.29) % 16.0) - 9.0
        ry = 9.5 - ((t * 15.5 + i * 0.73) % 9.5)
        eng.queue("box", _trs((rx, ry, rz), (0, 0, -6), (0.035, 0.78, 0.035)),
                  color=(0.72, 0.88, 1.0, 0.42), emissive=0.65, cast_shadow=False, alpha=True)

    # Beto's translucent glowing neon-green MURO DE GELATINA when triggered!
    if "jelly_wall" in fx_set:
        wobble = 1.0 + math.sin(t * 14.0) * 0.045
        eng.queue("box", _trs((0.2, 2.2, 0.9), (0, 0, 0), (5.4 * wobble, 4.2 / wobble, 0.95)),
                  color=(0.32, 0.98, 0.44, 0.64), emissive=0.72, spec_str=0.92, spec_pow=64.0, alpha=True, cast_shadow=False)

    return {
        "sky_key": "sky_night_rain",
        "sun_dir": (-0.35, 0.65, 0.65),
        "sun_col": (0.48, 0.56, 0.84),
        "sky_amb": (0.24, 0.28, 0.46),
        "gnd_amb": (0.16, 0.14, 0.26),
        "fog_col": (0.14, 0.14, 0.28),
        "fog_density": 0.022,
        "pt_lights": [
            ((-1.8, 5.8, -1.5), (1.0, 0.44, 0.58), 14.0),
            ((4.5, 4.8, -3.5), (0.28, 0.90, 1.0), 13.0),
            ((0.0, 3.0, 2.5), (0.98, 0.78, 0.44), 12.0),
        ],
    }


# ===========================================================================
# SET 4: CAFETERÍA DEL PUERTO (COZY SUNLIT HARBOR DINER + SOUP + TACOS!)
# ===========================================================================
def build_harbor_cafe(eng, t, fx_set=None):
    fx_set = fx_set or set()
    # Warm sunlit wooden floorboards
    eng.queue("box", _trs((0, -0.5, 0), (0, 0, 0), (26, 1.0, 24)),
              color=(0.88, 0.70, 0.48, 1.0), tex=eng.tex["wood"], uv_scale=(4.5, 4.5), spec_str=0.22)
    # Cozy cream walls with wide panoramic harbor window looking out at blue sea!
    eng.queue("box", _trs((0, 1.4, -9.8), (0, 0, 0), (26, 3.0, 0.9)),
              color=(0.94, 0.88, 0.76, 1.0), tex=eng.tex["wood"], uv_scale=(4.0, 1.0))
    eng.queue("box", _trs((0, 7.6, -9.8), (0, 0, 0), (26, 2.6, 0.9)),
              color=(0.94, 0.88, 0.76, 1.0))
    for wx in (-9.6, -3.2, 3.2, 9.6):
        eng.queue("box", _trs((wx, 4.6, -9.8), (0, 0, 0), (0.75, 4.4, 0.95)),
                  color=(0.48, 0.30, 0.16, 1.0), tex=eng.tex["wood"])
    # Sparkling blue harbor sea visible through windows!
    eng.queue("box", _trs((0, -0.4, -22.0), (0, 0, 0), (54, 0.8, 22)),
              color=(0.18, 0.64, 0.88, 1.0), spec_str=0.82, spec_pow=54.0, unlit=True)
    # Cute white sailboat bobbing outside harbor window!
    boat_y = 0.55 + math.sin(t * 1.8) * 0.16
    eng.queue("box", _trs((-5.5 + math.sin(t * 0.25) * 1.4, boat_y, -17.5), (0, 12, math.sin(t * 1.8) * 3), (3.8, 0.9, 1.6)),
              color=(0.96, 0.94, 0.90, 1.0), unlit=True)
    eng.queue("cone", _trs((-5.5 + math.sin(t * 0.25) * 1.4, boat_y + 2.1, -17.5), (0, 12, 0), (2.2, 3.6, 0.35)),
              color=(1.0, 0.38, 0.34, 1.0), unlit=True)

    # Cozy round wooden dining tables + chairs + SOUP BOWL & TACO STACK props!
    for tx, tz in [(0.0, -2.0), (-5.8, -4.6), (5.8, -4.6)]:
        eng.queue("cyl", _trs((tx, 1.38, tz), (0, 0, 0), (2.85, 0.18, 2.85)),
                  color=(0.76, 0.48, 0.24, 1.0), tex=eng.tex["wood"], spec_str=0.28)
        eng.queue("cyl", _trs((tx, 0.68, tz), (0, 0, 0), (0.42, 1.36, 0.42)),
                  color=(0.34, 0.24, 0.18, 1.0))
        # Cute bright red café stools around each table
        for sx in (-1.9, 1.9):
            eng.queue("cyl", _trs((tx + sx, 0.72, tz), (0, 0, 0), (0.92, 0.18, 0.92)),
                      color=(0.86, 0.24, 0.26, 1.0))
            eng.queue("cyl", _trs((tx + sx, 0.36, tz), (0, 0, 0), (0.22, 0.72, 0.22)),
                      color=(0.24, 0.26, 0.32, 1.0))

    # Center table props: Steaming Tomato Soup Bowl + Plate of Golden Roblox Tacos!
    eng.queue("cyl", _trs((0.55, 1.68, -2.0), (0, 0, 0), (0.76, 0.36, 0.76)),
              color=(0.96, 0.96, 0.98, 1.0), spec_str=0.55)
    eng.queue("cyl", _trs((0.55, 1.84, -2.0), (0, 0, 0), (0.64, 0.08, 0.64)),
              color=(0.94, 0.34, 0.14, 1.0), emissive=0.22)  # hot orange soup!
    # Taco plate on left of table
    eng.queue("cyl", _trs((-0.55, 1.54, -2.0), (0, 0, 0), (0.92, 0.10, 0.92)),
              color=(0.98, 0.96, 0.92, 1.0))
    for ti in range(3):
        eng.queue("box", _trs((-0.75 + ti * 0.22, 1.72, -2.0), (0, 12, 18), (0.16, 0.34, 0.56)),
                  color=(0.96, 0.76, 0.26, 1.0))

    # Warm hanging harbor café pendant lights!
    for lx in (-4.8, 0.0, 4.8):
        eng.queue("cone", _trs((lx, 6.2, -2.6), (0, 0, 0), (1.15, 0.72, 1.15)),
                  color=(0.96, 0.74, 0.24, 1.0), spec_str=0.52)
        eng.queue("sphere", _trs((lx, 5.75, -2.6), (0, 0, 0), (0.42, 0.42, 0.42)),
                  color=(1.0, 0.94, 0.72, 1.0), emissive=1.55, cast_shadow=False)

    return {
        "sky_key": "sky_harbor",
        "sun_dir": (0.52, 0.72, 0.45),
        "sun_col": (1.22, 1.12, 0.92),
        "sky_amb": (0.50, 0.56, 0.64),
        "gnd_amb": (0.38, 0.30, 0.22),
        "fog_col": (0.86, 0.92, 0.96),
        "fog_density": 0.010,
        "pt_lights": [
            ((0.0, 5.2, -2.2), (1.0, 0.88, 0.62), 14.0),
            ((-5.2, 5.2, -3.0), (1.0, 0.84, 0.58), 11.0),
            ((5.2, 5.2, -3.0), (1.0, 0.84, 0.58), 11.0),
        ],
    }


# ===========================================================================
# SET 5: PUENTE DE LAVA (VOLCANIC LAVA CHASM + FLOATING BASALT BRIDGES!)
# ===========================================================================
def build_lava_bridge(eng, t, fx_set=None, collapsed=False):
    fx_set = fx_set or set()
    # Glowing undulating molten magma river far below (y = -3.8)
    lava_pulse = 0.85 + math.sin(t * 3.5) * 0.16
    eng.queue("box", _trs((0, -4.2, -4.0), (0, 0, 0), (68, 0.8, 68)),
              color=(1.0, 0.58 * lava_pulse, 0.22, 1.0), tex=eng.tex["lava"],
              uv_scale=(6.0, 6.0), emissive=1.18, unlit=True, cast_shadow=False)

    # Bubbling rising fiery magma spheres & drifting embers!
    for i in range(26):
        ex = ((i * 5.17) % 24.0) - 12.0
        ez = ((i * 4.33) % 24.0) - 14.0
        ey = -3.4 + ((t * (1.8 + (i % 4) * 0.45) + i * 0.67) % 10.5)
        sc = 0.18 + (i % 3) * 0.08
        eng.queue("sphere", _trs((ex, ey, ez), (0, 0, 0), (sc, sc, sc)),
                  color=(1.0, 0.78, 0.24, 0.92), emissive=1.95, cast_shadow=False, alpha=True)

    # Suspended dark obsidian stone bridge segments spanning Z = +8 -> -14!
    # Middle segment (z = -2.0) cracks & drops when `collapsed=True` (B039/B040)!
    segs = [
        (0.0, -0.5, 4.2, 7.6, 1.0, 6.6, False),
        (0.0, -0.5, -2.8, 7.2, 1.0, 5.4, collapsed),
        (0.0, -0.5, -10.4, 8.8, 1.0, 7.6, False),
    ]
    for sx, sy, sz, wx, hy, dz, drop in segs:
        if drop:
            # Collapsed tilting basalt chunks sinking into magma!
            eng.queue("box", _trs((-1.6, -2.5, sz), (22, 14, -26), (3.1, 0.9, 3.6)),
                      color=(0.24, 0.20, 0.24, 1.0), tex=eng.tex["stone_tile"])
            eng.queue("box", _trs((1.8, -2.9, sz + 0.4), (-18, -12, 24), (2.9, 0.9, 3.2)),
                      color=(0.24, 0.20, 0.24, 1.0), tex=eng.tex["stone_tile"])
        else:
            eng.queue("box", _trs((sx, sy, sz), (0, 0, 0), (wx, hy, dz)),
                      color=(0.30, 0.26, 0.30, 1.0), tex=eng.tex["stone_tile"], uv_scale=(2.0, 2.0), spec_str=0.22)
            # Glowing lava-orange safety edge curbs
            for ex in (-wx * 0.48, wx * 0.48):
                eng.queue("box", _trs((ex, 0.08, sz), (0, 0, 0), (0.34, 0.28, dz)),
                          color=(1.0, 0.46, 0.14, 1.0), emissive=0.95)

    # Towering volcanic obsidian spires flanking the chasm + heavy iron chains!
    for sx, sz, h in [(-11.5, -8.5, 16.0), (11.5, -8.5, 15.0), (-12.0, 2.0, 13.0), (12.0, 2.0, 14.0)]:
        eng.queue("cone", _trs((sx, h * 0.35 - 3.5, sz), (0, 0, 0), (5.8, h, 5.8)),
                  color=(0.20, 0.15, 0.18, 1.0), tex=eng.tex["brick_dark"])
    # Checkered Golden Finish-Line Archway at far bridge end (z = -12.8)!
    for sx in (-4.0, 4.0):
        eng.queue("cyl", _trs((sx, 3.8, -12.8), (0, 0, 0), (0.72, 7.6, 0.72)),
                  color=(0.94, 0.76, 0.24, 1.0), emissive=0.28)
    eng.queue("box", _trs((0, 7.4, -12.8), (0, 0, 0), (8.8, 1.15, 0.82)),
              color=(1.0, 0.84, 0.26, 1.0), emissive=0.55)

    return {
        "sky_key": "sky_lava",
        "sun_dir": (0.30, 0.55, 0.78),
        "sun_col": (1.28, 0.72, 0.42),
        "sky_amb": (0.46, 0.22, 0.18),
        "gnd_amb": (0.64, 0.24, 0.08),
        "fog_col": (0.58, 0.20, 0.10),
        "fog_density": 0.018,
        "pt_lights": [
            ((0.0, -1.2, -2.0), (1.0, 0.44, 0.10), 18.0),
            ((-5.0, 3.2, 2.0), (1.0, 0.52, 0.18), 14.0),
            ((0.0, 6.2, -12.0), (1.0, 0.84, 0.34), 14.0),
        ],
    }


# ===========================================================================
# SET 6: MUELLE ESTRELLADO (SERENE STARLIT NIGHT OCEAN PIER — ACT 3 HEART!)
# ===========================================================================
def build_starlit_pier(eng, t, fx_set=None):
    fx_set = fx_set or set()
    # Shimmering dark-sapphire night ocean stretching to horizon
    eng.queue("box", _trs((0, -1.6, -12.0), (0, 0, 0), (80, 0.6, 70)),
              color=(0.45, 0.64, 0.96, 1.0), tex=eng.tex["ocean_night"], uv_scale=(9.0, 9.0),
              spec_str=0.88, spec_pow=64.0, emissive=0.08)

    # Rustic wooden pier deck & supporting pilings extending over the water!
    eng.queue("box", _trs((0, -0.35, -1.0), (0, 0, 0), (8.2, 0.72, 20.0)),
              color=(0.64, 0.48, 0.34, 1.0), tex=eng.tex["wood"], uv_scale=(2.0, 5.0), spec_str=0.18)
    # Wooden pier bollards + cozy warm swaying pier lantern posts!
    for pz in (-9.6, -5.2, -0.8, 3.6):
        for sx in (-3.75, 3.75):
            eng.queue("cyl", _trs((sx, 0.65, pz), (0, 0, 0), (0.48, 2.2, 0.48)),
                      color=(0.42, 0.28, 0.18, 1.0), tex=eng.tex["wood"])
        # Warm glowing lantern posts on alternating bollards
        if pz in (-9.6, -0.8):
            for sx in (-3.75, 3.75):
                eng.queue("cyl", _trs((sx, 2.8, pz), (0, 0, 0), (0.18, 4.2, 0.18)),
                          color=(0.24, 0.26, 0.34, 1.0))
                sw = math.sin(t * 1.6 + pz) * 3.5
                eng.queue("sphere", _trs((sx * 0.92, 4.7, pz), (0, 0, sw), (0.58, 0.72, 0.58)),
                          color=(1.0, 0.86, 0.46, 0.96), emissive=1.65, cast_shadow=False, alpha=True)

    # Quiet wooden pier railing at far water edge (z = -10.8) where Mía looks at the moon!
    eng.queue("box", _trs((0, 1.45, -10.7), (0, 0, 0), (8.0, 0.18, 0.22)),
              color=(0.56, 0.40, 0.26, 1.0), tex=eng.tex["wood"])
    # Soft drifting golden fireflies over the calm ocean water!
    for i in range(18):
        fx = math.sin(t * 0.55 + i * 2.1) * 7.5
        fy = 1.2 + math.cos(t * 0.9 + i * 1.7) * 1.4 + (i % 3) * 0.8
        fz = -11.5 + math.sin(t * 0.4 + i * 1.3) * 4.5
        eng.queue("sphere", _trs((fx, fy, fz), (0, 0, 0), (0.12, 0.12, 0.12)),
                  color=(1.0, 0.92, 0.54, 0.90), emissive=1.85, cast_shadow=False, alpha=True)

    return {
        "sky_key": "sky_starlit",
        "sun_dir": (0.35, 0.62, -0.70),
        "sun_col": (0.54, 0.68, 1.02),
        "sky_amb": (0.24, 0.34, 0.58),
        "gnd_amb": (0.18, 0.22, 0.34),
        "fog_col": (0.08, 0.14, 0.28),
        "fog_density": 0.016,
        "pt_lights": [
            ((-3.4, 4.6, -0.8), (1.0, 0.82, 0.44), 14.0),
            ((3.4, 4.6, -0.8), (1.0, 0.82, 0.44), 14.0),
            ((0.0, 4.6, -9.2), (1.0, 0.80, 0.46), 15.0),
        ],
    }


# ===========================================================================
# SET 7: BÓVEDA DE HIELO (CRYSTAL FORTRESS + ICE CAGE + CRYSTAL CROWN!)
# ===========================================================================
def build_ice_vault(eng, t, fx_set=None, cage_pos=(-4.8, 0.0, -3.2), crown_present=True):
    fx_set = fx_set or set()
    # Glossy translucent reflective frozen fortress floor
    eng.queue("box", _trs((0, -0.5, 0), (0, 0, 0), (34, 1.0, 34)),
              color=(0.74, 0.92, 1.0, 1.0), tex=eng.tex["ice_crack"], uv_scale=(4.0, 4.0),
              spec_str=0.86, spec_pow=64.0)
    # Glowing frost rune circle around central Crown Pedestal
    eng.queue("disk", _trs((0, 0.04, -3.2), (0, -t * 10.0, 0), (9.5, 1.0, 9.5)),
              color=(0.44, 0.94, 1.0, 0.80), tex=eng.tex["magic"], emissive=0.92, cast_shadow=False, alpha=True)

    # Towering faceted glowing blue ice-crystal pillars!
    for px, pz, h in [
        (-9.5, -9.0, 12.0), (9.5, -9.0, 12.0), (-11.0, -1.5, 10.5),
        (11.0, -1.5, 10.5), (-8.5, 5.5, 9.0), (8.5, 5.5, 9.0),
    ]:
        eng.queue("cyl", _trs((px, h * 0.5, pz), (0, 22, 0), (2.2, h, 2.2)),
                  color=(0.48, 0.86, 1.0, 0.84), emissive=0.35, spec_str=0.92, spec_pow=64.0, alpha=True)
        eng.queue("cone", _trs((px, h + 1.4, pz), (0, 22, 0), (2.2, 2.8, 2.2)),
                  color=(0.68, 0.96, 1.0, 0.88), emissive=0.55, alpha=True)

    # Swirling cyan Exit Portal Arch at back center (z = -11.5)!
    eng.queue("torus", _trs((0, 4.2, -11.5), (0, 0, t * 25.0), (15.5, 15.5, 4.5)),
              color=(0.44, 0.94, 1.0, 1.0), emissive=1.35)
    eng.queue("disk", _trs((0, 4.2, -11.5), (90, 0, -t * 40.0), (6.4, 1.0, 6.4)),
              color=(0.32, 0.86, 1.0, 0.52), tex=eng.tex["magic"], emissive=1.45, cast_shadow=False, alpha=True)

    # Central Ice Pedestal + Floating Glowing CORONA DE CRISTAL!
    eng.queue("cyl", _trs((0, 0.85, -3.2), (0, 0, 0), (2.1, 1.7, 2.1)),
              color=(0.74, 0.94, 1.0, 1.0), spec_str=0.88)
    if crown_present:
        cy = 2.45 + math.sin(t * 3.2) * 0.14
        rot_y = (t * 48.0) % 360.0
        eng.queue("torus", _trs((0, cy, -3.2), (90, rot_y, 0), (2.3, 2.3, 2.3)),
                  color=(0.56, 0.96, 1.0, 1.0), emissive=1.55)
        for k in range(5):
            a = math.radians(rot_y + k * 72.0)
            eng.queue("cone", _trs((math.cos(a) * 0.48, cy + 0.34, -3.2 + math.sin(a) * 0.48), (0, 0, 0), (0.20, 0.56, 0.20)),
                      color=(0.82, 0.98, 1.0, 1.0), emissive=1.65)

    # Translucent Cyan JAULA DE HIELO trapping Nube (when `ice_cage` in fx_set)!
    if "ice_cage" in fx_set:
        cx, cy, cz = cage_pos
        eng.queue("box", _trs((cx, cy + 2.4, cz), (0, 0, 0), (3.1, 4.8, 3.1)),
                  color=(0.46, 0.92, 1.0, 0.34), emissive=0.72, spec_str=0.95, alpha=True, cast_shadow=False)
        for bx in (-1.45, 1.45):
            for bz in (-1.45, 1.45):
                eng.queue("cyl", _trs((cx + bx, cy + 2.4, cz + bz), (0, 0, 0), (0.18, 4.9, 0.18)),
                          color=(0.72, 0.98, 1.0, 0.90), emissive=1.15, alpha=True)

    # Beto's Jelly Wall inside the Ice Vault during his heroic sacrifice (B055–B056)!
    if "jelly_wall" in fx_set:
        wob = 1.0 + math.sin(t * 14.0) * 0.04
        eng.queue("box", _trs((1.8, 2.4, -0.8), (0, 18, 0), (5.6 * wob, 4.6 / wob, 1.0)),
                  color=(0.32, 0.98, 0.46, 0.66), emissive=0.82, spec_str=0.92, alpha=True, cast_shadow=False)

    # Falling shimmering frost crystals
    for i in range(28):
        fx = ((i * 4.71) % 18.0) - 9.0
        fz = ((i * 3.83) % 16.0) - 9.0
        fy = 9.0 - ((t * 1.4 + i * 0.52) % 8.8)
        eng.queue("sphere", _trs((fx, fy, fz), (0, 0, 0), (0.11, 0.11, 0.11)),
                  color=(0.82, 0.98, 1.0, 0.85), emissive=1.35, cast_shadow=False, alpha=True)

    return {
        "sky_key": "sky_ice",
        "sun_dir": (0.38, 0.72, 0.58),
        "sun_col": (0.86, 0.98, 1.18),
        "sky_amb": (0.34, 0.52, 0.74),
        "gnd_amb": (0.28, 0.44, 0.62),
        "fog_col": (0.32, 0.62, 0.84),
        "fog_density": 0.015,
        "pt_lights": [
            ((0.0, 4.2, -3.2), (0.38, 0.92, 1.0), 16.0),
            ((-4.8, 3.6, -3.2), (0.42, 0.94, 1.0), 12.0),
            ((0.0, 4.8, -10.2), (0.32, 0.86, 1.0), 15.0),
        ],
    }
