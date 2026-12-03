"""
Motor Roblox Studio V6 — Sculpted Smooth-Normal UGC Meshes, Universal OBJ/GLB Loader,
1024x1024 HD Roblox Clothing Library, and PBR-Lite MaterialMode Rendering Helpers.

Exports:
  - load_obj_or_glb_mesh(path: str) -> np.ndarray  # contiguous (N, 8) float32 [px,py,pz,nx,ny,nz,u,v]
  - build_r6_uv_clean_block_mesh(wx, wy, wz, bevel=0.085, segs=4) -> np.ndarray
  - generate_all_v6_obj_meshes(force: bool = True) -> dict[str, str]
  - register_v6_ugc_meshes(eng, force_rebuild: bool = False) -> list[str]
  - generate_v6_hd_clothing() -> dict[str, np.ndarray]
  - draw_v6_headgear(eng, char_id, head_m, t, vel_y=0.0, face_pop=0.0, pose_h_oy=0.0)
  - draw_v6_torso_accessories(eng, char_id, torso_pivot, cape_dyn, t, extra_scarf=False)
  - draw_v6_prop(eng, prop_kind, hand_m, arm_m, pose, scale, t)
  - draw_crowd_member_v7(eng, idx, c, t, hype=1.0)
"""
from __future__ import annotations

import inspect
import json
import math
import os
import struct
import sys
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------------------
# ROBUST IMPORTS (works regardless of working directory or sys.path layout)
# ---------------------------------------------------------------------------
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_DEMO_DIR = os.path.dirname(_THIS_DIR)
_WORKSPACE_DIR = os.path.dirname(_DEMO_DIR)
_PILOT_DIR = os.path.join(_WORKSPACE_DIR, "piloto_1min")

MESHES_OBJ_DIR = os.path.join(_THIS_DIR, "meshes_obj")
V6_MESH_VERSION = 2  # Bump whenever sculpted OBJ geometry changes so force_rebuild=False auto-upgrades!

try:
    from .contracts_v6 import MaterialMode
except ImportError:
    if _THIS_DIR not in sys.path:
        sys.path.insert(0, _THIS_DIR)
    from contracts_v6 import MaterialMode


# ---------------------------------------------------------------------------
# MATRIX & FONT HELPERS (zero fragile external imports)
# ---------------------------------------------------------------------------
def _mat_translate(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def _mat_scale(sx: float, sy: float, sz: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = sx, sy, sz
    return m


def _mat_rot_x(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[1, 1], m[1, 2] = c, -s
    m[2, 1], m[2, 2] = s, c
    return m


def _mat_rot_y(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 2] = c, s
    m[2, 0], m[2, 2] = -s, c
    return m


def _mat_rot_z(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[0, 1] = c, -s
    m[1, 0], m[1, 1] = s, c
    return m


def mat_trs(pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)) -> np.ndarray:
    """Exact match to engine_3d.mat_trs (T * Ry * Rx * Rz * S, row-major float32)."""
    m = _mat_translate(float(pos[0]), float(pos[1]), float(pos[2]))
    if rot[1]:
        m = m @ _mat_rot_y(float(rot[1]))
    if rot[0]:
        m = m @ _mat_rot_x(float(rot[0]))
    if rot[2]:
        m = m @ _mat_rot_z(float(rot[2]))
    if scale != (1.0, 1.0, 1.0) and scale != (1, 1, 1):
        m = m @ _mat_scale(float(scale[0]), float(scale[1]), float(scale[2]))
    return m


def _find_font(prefer=("ariblk.ttf", "segoeuib.ttf", "arialbd.ttf", "bahnschrift.ttf")) -> Optional[str]:
    font_dir = r"C:\Windows\Fonts"
    for name in prefer:
        p = os.path.join(font_dir, name)
        if os.path.exists(p):
            return p
    return None


_FONT_HEAVY = _find_font(("ariblk.ttf", "arialbd.ttf", "impact.ttf", "segoeuib.ttf"))
_FONT_BOLD = _find_font(("segoeuib.ttf", "arialbd.ttf", "bahnschrift.ttf"))


def _load_font(path: Optional[str], size: int):
    if path and os.path.exists(path):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


# ===========================================================================
# 1. UNIVERSAL .OBJ / .GLB MESH LOADER & SMOOTH WAVEFRONT .OBJ EXPORTER
# ===========================================================================
def _normalize_vec(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    if n > 1e-8 and math.isfinite(n):
        return (v / n).astype(np.float32)
    return np.array([0.0, 1.0, 0.0], dtype=np.float32)


def _compute_smooth_normals_indexed(positions: np.ndarray, tri_indices: np.ndarray) -> np.ndarray:
    """Compute area-weighted smooth per-vertex normals for indexed triangle meshes."""
    n_verts = len(positions)
    accum = np.zeros((n_verts, 3), dtype=np.float64)
    p0 = positions[tri_indices[:, 0]].astype(np.float64)
    p1 = positions[tri_indices[:, 1]].astype(np.float64)
    p2 = positions[tri_indices[:, 2]].astype(np.float64)
    fn = np.cross(p1 - p0, p2 - p0)
    np.add.at(accum, tri_indices[:, 0], fn)
    np.add.at(accum, tri_indices[:, 1], fn)
    np.add.at(accum, tri_indices[:, 2], fn)
    lens = np.linalg.norm(accum, axis=1, keepdims=True)
    bad = (lens[:, 0] < 1e-10) | (~np.isfinite(lens[:, 0]))
    lens[bad] = 1.0
    out = (accum / lens).astype(np.float32)
    if np.any(bad):
        out[bad] = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    return out


def _fallback_uvs(positions: np.ndarray) -> np.ndarray:
    """Generate finite spherical/cylindrical fallback UVs in [0, 1] when a mesh lacks UVs."""
    if len(positions) == 0:
        return np.zeros((0, 2), dtype=np.float32)
    c = positions.mean(axis=0, keepdims=True)
    d = positions - c
    u = (np.arctan2(d[:, 0], d[:, 2]) / (2.0 * math.pi) + 0.5).astype(np.float32)
    y_min = float(positions[:, 1].min())
    y_span = max(1e-5, float(positions[:, 1].max()) - y_min)
    v = (1.0 - (positions[:, 1] - y_min) / y_span).astype(np.float32)
    return np.stack([np.clip(u, 0.0, 1.0), np.clip(v, 0.0, 1.0)], axis=1)


def _finalize_interleaved(arr: np.ndarray) -> np.ndarray:
    """Ensure contiguous (N, 8) float32 array with finite coordinates and unit non-zero normals."""
    arr = np.ascontiguousarray(arr, dtype=np.float32).reshape(-1, 8)
    if len(arr) == 0:
        return arr
    # Replace any accidental NaN/Inf safely
    if not np.all(np.isfinite(arr)):
        arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    norms = arr[:, 3:6]
    lens = np.linalg.norm(norms, axis=1, keepdims=True)
    bad = lens[:, 0] < 1e-6
    if np.any(bad):
        # Compute geometric face normal fallback for triangles with zero normals
        n_tris = len(arr) // 3
        tris = arr[: n_tris * 3].reshape(n_tris, 3, 8)
        fn = np.cross(tris[:, 1, :3] - tris[:, 0, :3], tris[:, 2, :3] - tris[:, 0, :3])
        fl = np.linalg.norm(fn, axis=1, keepdims=True)
        fbad = fl[:, 0] < 1e-8
        fl[fbad] = 1.0
        fn = fn / fl
        fn[fbad] = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        fn_rep = np.repeat(fn, 3, axis=0)
        norms[bad[: len(fn_rep)]] = fn_rep[bad[: len(fn_rep)]]
        lens = np.linalg.norm(norms, axis=1, keepdims=True)
        lens[lens < 1e-6] = 1.0
    arr[:, 3:6] = norms / lens
    return np.ascontiguousarray(arr, dtype=np.float32)


def _load_obj_mesh(path: str) -> np.ndarray:
    """Parse a Wavefront .obj file into contiguous (N, 8) float32 [px,py,pz,nx,ny,nz,u,v]."""
    positions: List[Tuple[float, float, float]] = []
    texcoords: List[Tuple[float, float]] = []
    normals: List[Tuple[float, float, float]] = []
    face_v: List[Tuple[int, int, int]] = []
    face_vt: List[Tuple[int, int, int]] = []
    face_vn: List[Tuple[int, int, int]] = []

    def _resolve_idx(tok: str, count: int) -> int:
        if not tok:
            return -1
        idx = int(tok)
        return (idx - 1) if idx > 0 else (count + idx)

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                positions.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif tag == "vt" and len(parts) >= 3:
                texcoords.append((float(parts[1]), float(parts[2])))
            elif tag == "vn" and len(parts) >= 4:
                normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif tag == "f" and len(parts) >= 4:
                nv, nvt, nvn = len(positions), len(texcoords), len(normals)
                poly_v: List[int] = []
                poly_vt: List[int] = []
                poly_vn: List[int] = []
                for tok in parts[1:]:
                    sub = tok.split("/")
                    vi = _resolve_idx(sub[0], nv)
                    vti = _resolve_idx(sub[1], nvt) if len(sub) > 1 else -1
                    vni = _resolve_idx(sub[2], nvn) if len(sub) > 2 else -1
                    poly_v.append(vi)
                    poly_vt.append(vti)
                    poly_vn.append(vni)
                # Fan triangulation for tris, quads, and convex n-gons
                for k in range(1, len(poly_v) - 1):
                    face_v.append((poly_v[0], poly_v[k], poly_v[k + 1]))
                    face_vt.append((poly_vt[0], poly_vt[k], poly_vt[k + 1]))
                    face_vn.append((poly_vn[0], poly_vn[k], poly_vn[k + 1]))

    if not positions or not face_v:
        raise ValueError(f"OBJ file contains no valid triangles: {path}")

    pos_arr = np.asarray(positions, dtype=np.float32)
    fv_arr = np.asarray(face_v, dtype=np.int32)
    fvt_arr = np.asarray(face_vt, dtype=np.int32)
    fvn_arr = np.asarray(face_vn, dtype=np.int32)

    tri_pos = pos_arr[fv_arr].reshape(-1, 3)

    # Smooth vertex normals (use OBJ vn if present and valid; otherwise compute area-weighted smooth normals)
    has_all_vn = len(normals) > 0 and bool(np.all((fvn_arr >= 0) & (fvn_arr < len(normals))))
    if has_all_vn:
        vn_arr = np.asarray(normals, dtype=np.float32)
        tri_norm = vn_arr[fvn_arr].reshape(-1, 3)
    else:
        smooth_vn = _compute_smooth_normals_indexed(pos_arr, fv_arr)
        tri_norm = smooth_vn[fv_arr].reshape(-1, 3)
        if len(normals) > 0:
            vn_arr = np.asarray(normals, dtype=np.float32)
            flat_fvn = fvn_arr.reshape(-1)
            valid_mask = (flat_fvn >= 0) & (flat_fvn < len(normals))
            tri_norm[valid_mask] = vn_arr[flat_fvn[valid_mask]]

    # UVs (use OBJ vt if present; otherwise fallback spherical/cylindrical UVs)
    has_all_vt = len(texcoords) > 0 and bool(np.all((fvt_arr >= 0) & (fvt_arr < len(texcoords))))
    if has_all_vt:
        vt_arr = np.asarray(texcoords, dtype=np.float32)
        tri_uv = vt_arr[fvt_arr].reshape(-1, 2)
    else:
        fb_uv = _fallback_uvs(pos_arr)
        tri_uv = fb_uv[fv_arr].reshape(-1, 2)
        if len(texcoords) > 0:
            vt_arr = np.asarray(texcoords, dtype=np.float32)
            flat_fvt = fvt_arr.reshape(-1)
            valid_mask = (flat_fvt >= 0) & (flat_fvt < len(texcoords))
            tri_uv[valid_mask] = vt_arr[flat_fvt[valid_mask]]

    out = np.concatenate([tri_pos, tri_norm, tri_uv], axis=1)
    return _finalize_interleaved(out)


# glTF 2.0 component type & accessor type tables
_GLTF_COMP_DTYPE = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
_GLTF_COMP_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
_GLTF_TYPE_NUM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def _read_gltf_accessor(gltf: dict, bin_blob: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    comp_type = int(acc["componentType"])
    dtype = _GLTF_COMP_DTYPE[comp_type]
    csize = _GLTF_COMP_SIZE[comp_type]
    ncomp = _GLTF_TYPE_NUM[acc["type"]]
    count = int(acc["count"])
    offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    elem_bytes = csize * ncomp
    stride = int(bv.get("byteStride", 0)) or elem_bytes

    if stride == elem_bytes:
        arr = np.frombuffer(bin_blob, dtype=dtype, count=count * ncomp, offset=offset)
        arr = arr.reshape(count, ncomp) if ncomp > 1 else arr.reshape(count)
    else:
        raw = np.frombuffer(bin_blob, dtype=np.uint8, count=stride * (count - 1) + elem_bytes, offset=offset)
        # Strided view per element
        rows = [
            np.frombuffer(raw[i * stride : i * stride + elem_bytes].tobytes(), dtype=dtype)
            for i in range(count)
        ]
        arr = np.vstack(rows) if ncomp > 1 else np.concatenate(rows)

    arr = arr.astype(np.float32 if comp_type == 5126 else arr.dtype, copy=True)
    if acc.get("normalized", False):
        if comp_type == 5121:
            arr = arr.astype(np.float32) / 255.0
        elif comp_type == 5123:
            arr = arr.astype(np.float32) / 65535.0
        elif comp_type == 5120:
            arr = np.maximum(arr.astype(np.float32) / 127.0, -1.0)
        elif comp_type == 5122:
            arr = np.maximum(arr.astype(np.float32) / 32767.0, -1.0)
    return arr


def _gltf_node_local_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        # glTF stores column-major 16-float matrices
        return np.asarray(node["matrix"], dtype=np.float32).reshape(4, 4).T
    t = node.get("translation", [0.0, 0.0, 0.0])
    r = node.get("rotation", [0.0, 0.0, 0.0, 1.0])  # [x, y, z, w]
    s = node.get("scale", [1.0, 1.0, 1.0])
    x, y, z, w = [float(v) for v in r]
    rot = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float32)
    return _mat_translate(t[0], t[1], t[2]) @ rot @ _mat_scale(s[0], s[1], s[2])


def _load_glb_mesh(path: str) -> np.ndarray:
    """Parse a binary glTF 2.0 (.glb) file into contiguous (N, 8) float32 [px,py,pz,nx,ny,nz,u,v]."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 20:
        raise ValueError(f"GLB file too short: {path}")
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Unsupported GLB header ({magic!r}, v{version}): {path}")

    pos = 12
    gltf_json = None
    bin_blob = b""
    while pos + 8 <= min(len(data), total_len):
        chunk_len, chunk_type = struct.unpack_from("<II", data, pos)
        pos += 8
        chunk_data = data[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type == 0x4E4F534A:  # JSON
            gltf_json = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:  # BIN
            bin_blob = chunk_data

    if gltf_json is None:
        raise ValueError(f"GLB missing JSON chunk: {path}")

    meshes = gltf_json.get("meshes", [])
    nodes = gltf_json.get("nodes", [])
    # Walk scene graph to collect (mesh_idx, world_matrix) pairs
    mesh_instances: List[Tuple[int, np.ndarray]] = []

    if nodes:
        scenes = gltf_json.get("scenes", [])
        scene_idx = int(gltf_json.get("scene", 0))
        root_nodes = scenes[scene_idx].get("nodes", []) if scenes and scene_idx < len(scenes) else list(range(len(nodes)))

        def _walk(n_idx: int, parent_m: np.ndarray):
            node = nodes[n_idx]
            wm = parent_m @ _gltf_node_local_matrix(node)
            if "mesh" in node:
                mesh_instances.append((int(node["mesh"]), wm))
            for ch in node.get("children", []):
                _walk(int(ch), wm)

        for rn in root_nodes:
            _walk(int(rn), np.eye(4, dtype=np.float32))

    if not mesh_instances:
        for mi in range(len(meshes)):
            mesh_instances.append((mi, np.eye(4, dtype=np.float32)))

    chunks_out: List[np.ndarray] = []
    for mesh_idx, wm in mesh_instances:
        mesh = meshes[mesh_idx]
        rot_m = wm[:3, :3].astype(np.float64)
        det = float(np.linalg.det(rot_m))
        if abs(det) > 1e-10:
            norm_m = np.linalg.inv(rot_m).T.astype(np.float32)
        else:
            norm_m = np.eye(3, dtype=np.float32)

        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            mode = int(prim.get("mode", 4))  # 4=TRIANGLES, 5=TRIANGLE_STRIP, 6=TRIANGLE_FAN
            raw_pos = _read_gltf_accessor(gltf_json, bin_blob, int(attrs["POSITION"])).astype(np.float32)
            # Apply node world transform
            pos_h = np.concatenate([raw_pos, np.ones((len(raw_pos), 1), dtype=np.float32)], axis=1)
            w_pos = (pos_h @ wm.T)[:, :3].astype(np.float32)

            if "indices" in prim:
                raw_idx = _read_gltf_accessor(gltf_json, bin_blob, int(prim["indices"])).astype(np.int32).reshape(-1)
            else:
                raw_idx = np.arange(len(w_pos), dtype=np.int32)

            if mode == 4:
                n_tri = len(raw_idx) // 3
                tri_idx = raw_idx[: n_tri * 3].reshape(n_tri, 3)
            elif mode == 5:
                tris = []
                for i in range(len(raw_idx) - 2):
                    if i % 2 == 0:
                        tris.append((raw_idx[i], raw_idx[i + 1], raw_idx[i + 2]))
                    else:
                        tris.append((raw_idx[i + 1], raw_idx[i], raw_idx[i + 2]))
                tri_idx = np.asarray(tris, dtype=np.int32)
            elif mode == 6:
                tris = [(raw_idx[0], raw_idx[i], raw_idx[i + 1]) for i in range(1, len(raw_idx) - 1)]
                tri_idx = np.asarray(tris, dtype=np.int32)
            else:
                continue

            if len(tri_idx) == 0:
                continue
            if det < 0.0:
                tri_idx = tri_idx[:, [0, 2, 1]]

            if "NORMAL" in attrs:
                raw_n = _read_gltf_accessor(gltf_json, bin_blob, int(attrs["NORMAL"])).astype(np.float32)
                w_norm = (raw_n @ norm_m.T).astype(np.float32)
            else:
                w_norm = _compute_smooth_normals_indexed(w_pos, tri_idx)

            if "TEXCOORD_0" in attrs:
                w_uv = _read_gltf_accessor(gltf_json, bin_blob, int(attrs["TEXCOORD_0"])).astype(np.float32)[:, :2]
            else:
                w_uv = _fallback_uvs(w_pos)

            flat_idx = tri_idx.reshape(-1)
            part = np.concatenate([w_pos[flat_idx], w_norm[flat_idx], w_uv[flat_idx]], axis=1)
            chunks_out.append(part)

    if not chunks_out:
        raise ValueError(f"GLB file contains no valid triangle meshes: {path}")
    return _finalize_interleaved(np.concatenate(chunks_out, axis=0))


def load_obj_or_glb_mesh(path: str) -> np.ndarray:
    """
    Universal 3D mesh loader supporting Wavefront `.obj` and binary glTF 2.0 `.glb`.
    Returns a contiguous `(N, 8)` float32 array `[px, py, pz, nx, ny, nz, u, v]`
    with smooth unit vertex normals ready for ModernGL VBO upload.
    """
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Mesh file not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".obj":
        return _load_obj_mesh(path)
    if ext == ".glb":
        return _load_glb_mesh(path)
    raise ValueError(f"Unsupported mesh extension '{ext}' (expected .obj or .glb): {path}")


def save_obj_mesh(path: str, arr: np.ndarray, name: str = "mesh") -> str:
    """
    Save an interleaved `(N, 8)` float32 triangle array as a clean, indexed Wavefront `.obj`
    preserving exact smooth normals (`vn`) and UVs (`vt`).
    """
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = _finalize_interleaved(arr)
    n_verts = len(data)
    if n_verts == 0 or (n_verts % 3) != 0:
        raise ValueError(f"Mesh '{name}' vertex count must be a non-zero multiple of 3 (got {n_verts})")

    v_map: Dict[Tuple[int, int, int], int] = {}
    vt_map: Dict[Tuple[int, int], int] = {}
    vn_map: Dict[Tuple[int, int, int], int] = {}
    v_list: List[Tuple[float, float, float]] = []
    vt_list: List[Tuple[float, float]] = []
    vn_list: List[Tuple[float, float, float]] = []
    tri_refs: List[Tuple[int, int, int]] = []

    for row in data:
        px, py, pz, nx, ny, nz, u, v = (
            float(row[0]), float(row[1]), float(row[2]),
            float(row[3]), float(row[4]), float(row[5]),
            float(row[6]), float(row[7]),
        )
        vk = (int(round(px * 1e5)), int(round(py * 1e5)), int(round(pz * 1e5)))
        vi = v_map.get(vk)
        if vi is None:
            vi = len(v_list) + 1
            v_map[vk] = vi
            v_list.append((px, py, pz))

        vtk = (int(round(u * 1e4)), int(round(v * 1e4)))
        vti = vt_map.get(vtk)
        if vti is None:
            vti = len(vt_list) + 1
            vt_map[vtk] = vti
            vt_list.append((u, v))

        vnk = (int(round(nx * 1e4)), int(round(ny * 1e4)), int(round(nz * 1e4)))
        vni = vn_map.get(vnk)
        if vni is None:
            vni = len(vn_list) + 1
            vn_map[vnk] = vni
            vn_list.append((nx, ny, nz))

        tri_refs.append((vi, vti, vni))

    lines: List[str] = [
        f"# Motor Roblox Studio V6 Sculpted UGC Mesh: {name}",
        f"# v6_mesh_version={V6_MESH_VERSION}",
        f"# vertices={len(v_list)} uvs={len(vt_list)} normals={len(vn_list)} tris={n_verts // 3}",
        f"o {name}",
    ]
    lines.extend(f"v {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}" for p in v_list)
    lines.extend(f"vt {t[0]:.5f} {t[1]:.5f}" for t in vt_list)
    lines.extend(f"vn {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}" for n in vn_list)
    lines.append("s 1")
    for i in range(0, len(tri_refs), 3):
        a, b, c = tri_refs[i], tri_refs[i + 1], tri_refs[i + 2]
        lines.append(f"f {a[0]}/{a[1]}/{a[2]} {b[0]}/{b[1]}/{b[2]} {c[0]}/{c[1]}/{c[2]}")

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return path


# ===========================================================================
# 2. HIGH-CRAFT SCULPTED LOFT / BEZIER / SUBDIVISION GEOMETRY PRIMITIVES
# ===========================================================================
def _concat_meshes(parts: Sequence[np.ndarray]) -> np.ndarray:
    arrs = [p.reshape(-1, 8).astype(np.float32) for p in parts if len(p) > 0]
    return np.ascontiguousarray(np.concatenate(arrs, axis=0), dtype=np.float32)


def _transform_mesh(arr: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Apply a 4x4 transform to an `(N, 8)` mesh, flipping triangle winding if det < 0."""
    out = arr.reshape(-1, 8).copy()
    pts = np.concatenate([out[:, :3], np.ones((len(out), 1), dtype=np.float32)], axis=1)
    out[:, :3] = (pts @ m.T)[:, :3]
    r3 = m[:3, :3].astype(np.float64)
    det = float(np.linalg.det(r3))
    nm = np.linalg.inv(r3).T.astype(np.float32) if abs(det) > 1e-10 else np.eye(3, dtype=np.float32)
    nrms = out[:, 3:6] @ nm.T
    lens = np.linalg.norm(nrms, axis=1, keepdims=True)
    lens[lens < 1e-6] = 1.0
    out[:, 3:6] = nrms / lens
    if det < 0.0:
        tris = out.reshape(-1, 3, 8)
        tris[:, [1, 2], :] = tris[:, [2, 1], :]
        out = tris.reshape(-1, 8)
    return np.ascontiguousarray(out, dtype=np.float32)


def _remap_uv(arr: np.ndarray, u0: float, u1: float, v0: float, v1: float) -> np.ndarray:
    """Map a mesh's existing `[0, 1]` UVs cleanly into a dedicated sub-band `[u0..u1] x [v0..v1]`."""
    out = arr.reshape(-1, 8).copy()
    out[:, 6] = u0 + np.clip(out[:, 6], 0.0, 1.0) * (u1 - u0)
    out[:, 7] = v0 + np.clip(out[:, 7], 0.0, 1.0) * (v1 - v0)
    return out


def _eval_cubic(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray, t: float) -> np.ndarray:
    u = 1.0 - t
    return (u ** 3) * p0 + 3.0 * (u ** 2) * t * p1 + 3.0 * u * (t ** 2) * p2 + (t ** 3) * p3


def _eval_cubic_tan(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray, t: float) -> np.ndarray:
    u = 1.0 - t
    return 3.0 * (u ** 2) * (p1 - p0) + 6.0 * u * t * (p2 - p1) + 3.0 * (t ** 2) * (p3 - p2)


def _loft_grid_smooth(
    grid: List[List[np.ndarray]],
    closed_u: bool = True,
    u_range: Tuple[float, float] = (0.0, 1.0),
    v_range: Tuple[float, float] = (0.0, 1.0),
    outward_center: Optional[np.ndarray] = None,
    flip_winding: bool = False,
) -> np.ndarray:
    """
    Build a watertight/smoothly shaded triangle mesh from a 2D grid of rings `[n_rings][n_segs]`.
    Automatically computes smooth area-weighted vertex normals and consistent CCW outward winding!
    """
    n_rings = len(grid)
    n_segs = len(grid[0])
    n_u_quads = n_segs if closed_u else (n_segs - 1)

    # First compute geometric normal per quad
    q_norms = [[np.zeros(3, dtype=np.float32) for _ in range(n_u_quads)] for _ in range(n_rings - 1)]
    orient_votes = 0.0

    for i in range(n_rings - 1):
        for j in range(n_u_quads):
            jn = (j + 1) % n_segs
            p00, p10 = grid[i][j], grid[i][jn]
            p11, p01 = grid[i + 1][jn], grid[i + 1][j]
            n1 = np.cross(p10 - p00, p11 - p00)
            n2 = np.cross(p11 - p00, p01 - p00)
            n_sum = n1 + n2
            q_norms[i][j] = n_sum.astype(np.float32)
            if outward_center is not None:
                c_mid = 0.25 * (p00 + p10 + p11 + p01)
                orient_votes += float(np.dot(n_sum, c_mid - outward_center))

    do_flip = flip_winding
    if outward_center is not None and orient_votes < 0.0:
        do_flip = not do_flip

    if do_flip:
        for i in range(n_rings - 1):
            for j in range(n_u_quads):
                q_norms[i][j] = -q_norms[i][j]

    # Average adjacent quad area-weighted normals per grid vertex
    v_norms = [[np.zeros(3, dtype=np.float32) for _ in range(n_segs)] for _ in range(n_rings)]
    for i in range(n_rings):
        for j in range(n_segs):
            acc = np.zeros(3, dtype=np.float32)
            js = []
            if closed_u:
                js = [(j - 1) % n_segs, j]
            else:
                if j > 0:
                    js.append(j - 1)
                if j < n_u_quads:
                    js.append(j)
            for jj in js:
                if i > 0:
                    acc += q_norms[i - 1][jj]
                if i < n_rings - 1:
                    acc += q_norms[i][jj]
            v_norms[i][j] = _normalize_vec(acc)

    # Collapse polar rings (where all vertices share a point) to clean average normal
    for pole_i in (0, n_rings - 1):
        ring_pts = np.asarray(grid[pole_i], dtype=np.float32)
        if float(np.max(np.linalg.norm(ring_pts - ring_pts[0], axis=1))) < 1e-4:
            avg_n = _normalize_vec(np.sum(np.asarray(v_norms[pole_i], dtype=np.float32), axis=0))
            for j in range(n_segs):
                v_norms[pole_i][j] = avg_n

    u0_r, u1_r = u_range
    v0_r, v1_r = v_range
    verts: List[float] = []
    for i in range(n_rings - 1):
        vf0 = v0_r + (i / max(1, n_rings - 1)) * (v1_r - v0_r)
        vf1 = v0_r + ((i + 1) / max(1, n_rings - 1)) * (v1_r - v0_r)
        for j in range(n_u_quads):
            jn = (j + 1) % n_segs
            uf0 = u0_r + (j / max(1, n_u_quads)) * (u1_r - u0_r)
            uf1 = u0_r + ((j + 1) / max(1, n_u_quads)) * (u1_r - u0_r)

            d00 = (grid[i][j], v_norms[i][j], uf0, vf0)
            d10 = (grid[i][jn], v_norms[i][jn], uf1, vf0)
            d11 = (grid[i + 1][jn], v_norms[i + 1][jn], uf1, vf1)
            d01 = (grid[i + 1][j], v_norms[i + 1][j], uf0, vf1)

            tris = ((d00, d11, d10), (d00, d01, d11)) if do_flip else ((d00, d10, d11), (d00, d11, d01))
            for a, b, c in tris:
                # Skip truly zero-area degenerate cap triangles
                if float(np.linalg.norm(np.cross(b[0] - a[0], c[0] - a[0]))) < 1e-10:
                    continue
                for p, n, uu, vv in (a, b, c):
                    verts.extend((float(p[0]), float(p[1]), float(p[2]),
                                  float(n[0]), float(n[1]), float(n[2]),
                                  float(uu), float(vv)))

    return np.asarray(verts, dtype=np.float32).reshape(-1, 8)


def _lathe_smooth(
    profile_ry: Sequence[Tuple[float, float]],
    segs: int = 36,
    sx: float = 1.0,
    sz: float = 1.0,
    v_range: Tuple[float, float] = (0.0, 1.0),
    deform_fn=None,
) -> np.ndarray:
    """
    Smooth revolved surface around +Y with optional oval scaling & custom `(r, y, theta) -> (x, y, z)` sculpting.
    Profile ordered from bottom to top or outer to inner; winding follows standard outward lathe normal.
    """
    grid: List[List[np.ndarray]] = []
    for r, y in profile_ry:
        ring: List[np.ndarray] = []
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            if deform_fn is not None:
                pt = deform_fn(r, y, th)
            else:
                pt = np.array([r * math.cos(th) * sx, y, r * math.sin(th) * sz], dtype=np.float32)
            ring.append(pt)
        grid.append(ring)

    # For ascending y profile with theta increasing CCW around -Y (cos, sin),
    # p10 - p00 = dP/dtheta = (-sin, 0, cos), p01 - p00 = dP/dy = (0, +1, 0),
    # cross = (-sin,0,cos) x (0,1,0) = (-cos, 0, -sin) -> INWARD, so flip_winding=True makes it OUTWARD!
    # We detect profile ascent automatically:
    flip = True if profile_ry[-1][1] >= profile_ry[0][1] else False
    return _loft_grid_smooth(grid, closed_u=True, v_range=v_range, flip_winding=flip)


def _build_sculpted_strand(
    p0, p1, p2, p3,
    width: float = 0.24,
    thickness: float = 0.12,
    steps: int = 12,
    roll_deg: float = 0.0,
    root_scale: float = 0.68,
    taper_pow: float = 0.80,
    sleek: bool = False,
) -> np.ndarray:
    """
    High-craft subdivided anime hair lock with 10-point almond-ridge cross-section,
    closed smooth root & pointed tip, silky vertex normals, and root->tip UV (v: 0..1)
    aligned with Roblox UGC hair halo highlight textures!
    When `sleek=True`, uses a flatter, crisply tapered gentleman/layered ribbon profile.
    """
    p0 = np.asarray(p0, dtype=np.float32)
    p1 = np.asarray(p1, dtype=np.float32)
    p2 = np.asarray(p2, dtype=np.float32)
    p3 = np.asarray(p3, dtype=np.float32)

    # 10-point sculpted anime hair ribbon cross-section: subtle glossy front ridge + soft rounded back
    if sleek:
        prof_pts_2d = [
            ( 1.00,  0.00),
            ( 0.76,  0.46),
            ( 0.38,  0.76),
            ( 0.00,  0.88),
            (-0.38,  0.76),
            (-0.76,  0.46),
            (-1.00,  0.00),
            (-0.70, -0.34),
            ( 0.00, -0.44),
            ( 0.70, -0.34),
        ]
    else:
        prof_pts_2d = [
            ( 1.00,  0.00),
            ( 0.72,  0.58),
            ( 0.34,  0.94),
            ( 0.00,  1.06),  # crisp gentle anime central specular ridge
            (-0.34,  0.94),
            (-0.72,  0.58),
            (-1.00,  0.00),
            (-0.66, -0.58),
            ( 0.00, -0.76),
            ( 0.66, -0.58),
        ]
    roll_r = math.radians(roll_deg)
    cs_r, sn_r = math.cos(roll_r), math.sin(roll_r)

    grid: List[List[np.ndarray]] = []
    # Build smooth parallel-transport frame along the cubic Bezier curve
    prev_out: Optional[np.ndarray] = None

    for s in range(steps + 1):
        t = s / steps
        c = _eval_cubic(p0, p1, p2, p3, t)
        tan = _normalize_vec(_eval_cubic_tan(p0, p1, p2, p3, max(0.005, min(0.995, t))))

        if prev_out is None:
            out_hint = _normalize_vec(c - np.array([0.0, 0.14, 0.0], dtype=np.float32))
            if abs(float(np.dot(out_hint, tan))) > 0.90:
                out_hint = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            side = _normalize_vec(np.cross(tan, out_hint))
            out = _normalize_vec(np.cross(side, tan))
        else:
            # Parallel transport to prevent sudden frame flips!
            out = prev_out - float(np.dot(prev_out, tan)) * tan
            if float(np.linalg.norm(out)) < 1e-5:
                out = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            out = _normalize_vec(out)
            side = _normalize_vec(np.cross(tan, out))
            out = _normalize_vec(np.cross(side, tan))
        prev_out = out

        side_r = side * cs_r + out * sn_r
        out_r = -side * sn_r + out * cs_r

        # Sculpted anime lock profile: soft root fullness -> lush belly at 24% -> crisp tapered tip!
        if t < 0.24:
            sc = root_scale + (1.0 - root_scale) * math.sin((t / 0.24) * math.pi * 0.5)
        elif t < 0.995:
            sc = max(0.015, (1.0 - (t - 0.24) / 0.76) ** taper_pow)
        else:
            sc = 0.0

        w = width * sc
        th = thickness * sc
        ring = [c + side_r * (ux * w) + out_r * (uy * th) for ux, uy in prof_pts_2d]
        grid.append(ring)

    # Close root gently so no hollow back hole is ever visible
    root_center = p0 - _normalize_vec(_eval_cubic_tan(p0, p1, p2, p3, 0.01)) * (thickness * 0.35)
    grid.insert(0, [root_center.copy() for _ in prof_pts_2d])

    # Determine outward winding from middle ring center
    mid_ring = grid[len(grid) // 2]
    mid_c = sum(mid_ring) / len(mid_ring)
    # Check winding on middle quad
    p00, p10, p11 = grid[len(grid) // 2][0], grid[len(grid) // 2][1], grid[len(grid) // 2 + 1][1]
    geo = np.cross(p10 - p00, p11 - p00)
    flip = float(np.dot(geo, p00 - mid_c)) < 0.0

    return _loft_grid_smooth(grid, closed_u=True, v_range=(0.0, 1.0), flip_winding=flip)


def _build_rounded_box_mesh(
    wx: float, wy: float, wz: float,
    bevel: float = 0.09,
    segs: int = 4,
    uv_band: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
) -> np.ndarray:
    """Watertight uniformly filleted box centered at origin with smooth Phong corner/edge highlights."""
    hx, hy, hz = wx * 0.5, wy * 0.5, wz * 0.5
    b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
    ix, iy, iz = hx - b, hy - b, hz - b
    u0_b, u1_b, v0_b, v1_b = uv_band

    faces = [
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
        ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
        ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
        ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
        ((0, 1, 0), (1, 0, 0), (0, 0, -1)),
        ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
    ]

    def axis_pts(half_ext: float) -> List[float]:
        ie = half_ext - b
        neg = [-(ie + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(segs, -1, -1)]
        pos = [(ie + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(0, segs + 1)]
        return neg + pos

    def round_pt(px: float, py: float, pz: float):
        cx = max(-ix, min(ix, px))
        cy = max(-iy, min(iy, py))
        cz = max(-iz, min(iz, pz))
        dx, dy, dz = px - cx, py - cy, pz - cz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln > 1e-6:
            nx, ny, nz = dx / ln, dy / ln, dz / ln
            return (cx + nx * b, cy + ny * b, cz + nz * b), (nx, ny, nz)
        return (px, py, pz), None

    verts: List[float] = []
    for nrm, u_ax, v_ax in faces:
        hu = abs(u_ax[0]) * hx + abs(u_ax[1]) * hy + abs(u_ax[2]) * hz
        hv = abs(v_ax[0]) * hx + abs(v_ax[1]) * hy + abs(v_ax[2]) * hz
        hn = abs(nrm[0]) * hx + abs(nrm[1]) * hy + abs(nrm[2]) * hz
        uc = axis_pts(hu)
        vc = axis_pts(hv)
        grid = []
        for sv in vc:
            vv = v0_b + (1.0 - (sv + hv) / (2.0 * hv)) * (v1_b - v0_b)
            row = []
            for su in uc:
                uu = u0_b + ((su + hu) / (2.0 * hu)) * (u1_b - u0_b)
                px = nrm[0] * hn + u_ax[0] * su + v_ax[0] * sv
                py = nrm[1] * hn + u_ax[1] * su + v_ax[1] * sv
                pz = nrm[2] * hn + u_ax[2] * su + v_ax[2] * sv
                pos, rn = round_pt(px, py, pz)
                row.append((pos, rn if rn is not None else nrm, (uu, vv)))
            grid.append(row)
        for j in range(len(vc) - 1):
            for i in range(len(uc) - 1):
                v00, v10 = grid[j][i], grid[j][i + 1]
                v11, v01 = grid[j + 1][i + 1], grid[j + 1][i]
                for tri in ((v00, v10, v11), (v00, v11, v01)):
                    for p, n, uv in tri:
                        verts.extend((p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]))
    return np.asarray(verts, dtype=np.float32).reshape(-1, 8)


def build_r6_uv_clean_block_mesh(
    wx: float,
    wy: float,
    wz: float,
    bevel: float = 0.085,
    segs: int = 4,
) -> np.ndarray:
    """
    Watertight uniformly filleted Roblox R6 Torso/Limb mesh with UV-clean end-caps:
      - Side faces (±X, ±Z): exact `[0.0 .. 1.0]` clothing UVs.
      - `+Y` top cap (shoulders / hip tops): `v_uv ∈ [0.02 .. 0.06]` (strictly inside `[0.02..0.08]`,
        sampling clean top sleeve / pants waist / torso shoulder fabric — ZERO sneakers on hips,
        ZERO hand skin on shoulders!).
      - `-Y` bottom cap (hand palms/knuckles / shoe soles): `v_uv ∈ [0.935 .. 0.98]` (strictly inside
        `[0.92..0.98]`, sampling 100% pure warm skin tone on hands — ZERO black sleeve squares on palms —
        and clean rubber/leather sole on feet!).
    Returns contiguous `(N, 8)` float32 `[px, py, pz, nx, ny, nz, u, v]`.
    """
    hx, hy, hz = wx * 0.5, wy * 0.5, wz * 0.5
    b = min(bevel, hx * 0.45, hy * 0.45, hz * 0.45)
    ix, iy, iz = hx - b, hy - b, hz - b

    faces = [
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),   # +Z (front)
        ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), # -Z (back)
        ((1, 0, 0), (0, 0, -1), (0, 1, 0)),  # +X (right)
        ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),  # -X (left)
        ((0, 1, 0), (1, 0, 0), (0, 0, -1)),  # +Y (top cap)
        ((0, -1, 0), (1, 0, 0), (0, 0, 1)),  # -Y (bottom cap)
    ]

    def axis_coords(half_ext: float) -> List[float]:
        ie = half_ext - b
        neg = [-(ie + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(segs, -1, -1)]
        pos = [(ie + b * math.tan((k / segs) * (math.pi * 0.25))) for k in range(0, segs + 1)]
        return neg + pos

    def round_pt(px: float, py: float, pz: float):
        cx = max(-ix, min(ix, px))
        cy = max(-iy, min(iy, py))
        cz = max(-iz, min(iz, pz))
        dx, dy, dz = px - cx, py - cy, pz - cz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln > 1e-6:
            nx, ny, nz = dx / ln, dy / ln, dz / ln
            return (cx + nx * b, cy + ny * b, cz + nz * b), (nx, ny, nz)
        return (px, py, pz), None

    verts: List[float] = []
    for nrm, u_ax, v_ax in faces:
        hu = abs(u_ax[0]) * hx + abs(u_ax[1]) * hy + abs(u_ax[2]) * hz
        hv = abs(v_ax[0]) * hx + abs(v_ax[1]) * hy + abs(v_ax[2]) * hz
        hn = abs(nrm[0]) * hx + abs(nrm[1]) * hy + abs(nrm[2]) * hz
        u_coords = axis_coords(hu)
        v_coords = axis_coords(hv)
        nu, nv = len(u_coords), len(v_coords)
        is_top_cap = (nrm == (0, 1, 0))
        is_bot_cap = (nrm == (0, -1, 0))

        grid = []
        for j in range(nv):
            sv = v_coords[j]
            raw_v = 1.0 - (sv + hv) / (2.0 * hv)
            if is_top_cap:
                v_uv = 0.02 + 0.04 * raw_v
            elif is_bot_cap:
                v_uv = 0.935 + 0.045 * raw_v
            else:
                v_uv = raw_v
            row = []
            for i in range(nu):
                su = u_coords[i]
                raw_u = (su + hu) / (2.0 * hu)
                u_uv = (0.04 + 0.92 * raw_u) if (is_top_cap or is_bot_cap) else raw_u
                px = nrm[0] * hn + u_ax[0] * su + v_ax[0] * sv
                py = nrm[1] * hn + u_ax[1] * su + v_ax[1] * sv
                pz = nrm[2] * hn + u_ax[2] * su + v_ax[2] * sv
                pos, rn = round_pt(px, py, pz)
                row.append((pos, rn if rn is not None else nrm, (u_uv, v_uv)))
            grid.append(row)

        for j in range(nv - 1):
            for i in range(nu - 1):
                v00, v10 = grid[j][i], grid[j][i + 1]
                v11, v01 = grid[j + 1][i + 1], grid[j + 1][i]
                for tri in ((v00, v10, v11), (v00, v11, v01)):
                    for p, n, uv in tri:
                        verts.extend((p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1]))

    return np.ascontiguousarray(np.asarray(verts, dtype=np.float32).reshape(-1, 8), dtype=np.float32)


def _build_tube_along_curve(
    centers: Sequence[np.ndarray],
    radii: Sequence[Tuple[float, float]],
    segs: int = 16,
    cap_ends: bool = True,
    uv_band: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
) -> np.ndarray:
    """Sweep a smooth elliptical tube along a 3D centerline with parallel-transport frames."""
    n = len(centers)
    grid: List[List[np.ndarray]] = []
    prev_n: Optional[np.ndarray] = None

    for i in range(n):
        c = np.asarray(centers[i], dtype=np.float32)
        if i == 0:
            tan = _normalize_vec(np.asarray(centers[1], dtype=np.float32) - c)
        elif i == n - 1:
            tan = _normalize_vec(c - np.asarray(centers[n - 2], dtype=np.float32))
        else:
            tan = _normalize_vec(np.asarray(centers[i + 1], dtype=np.float32) - np.asarray(centers[i - 1], dtype=np.float32))

        if prev_n is None:
            ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            if abs(float(np.dot(ref, tan))) > 0.9:
                ref = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            b_vec = _normalize_vec(np.cross(tan, ref))
            n_vec = _normalize_vec(np.cross(b_vec, tan))
        else:
            n_vec = prev_n - float(np.dot(prev_n, tan)) * tan
            n_vec = _normalize_vec(n_vec)
            b_vec = _normalize_vec(np.cross(tan, n_vec))
        prev_n = n_vec

        ra, rb = radii[i]
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(c + n_vec * (math.cos(a) * ra) + b_vec * (math.sin(a) * rb))
        grid.append(ring)

    if cap_ends:
        t0 = _normalize_vec(np.asarray(centers[1], dtype=np.float32) - np.asarray(centers[0], dtype=np.float32))
        t1 = _normalize_vec(np.asarray(centers[-1], dtype=np.float32) - np.asarray(centers[-2], dtype=np.float32))
        c0 = np.asarray(centers[0], dtype=np.float32) - t0 * (min(radii[0]) * 0.35)
        c1 = np.asarray(centers[-1], dtype=np.float32) + t1 * (min(radii[-1]) * 0.35)
        grid.insert(0, [c0.copy() for _ in range(segs)])
        grid.append([c1.copy() for _ in range(segs)])

    mid_i = len(grid) // 2
    mid_c = sum(grid[mid_i]) / len(grid[mid_i])
    geo = np.cross(grid[mid_i][1] - grid[mid_i][0], grid[mid_i + 1][1] - grid[mid_i][0])
    flip = float(np.dot(geo, grid[mid_i][0] - mid_c)) < 0.0
    return _loft_grid_smooth(
        grid, closed_u=True,
        u_range=(uv_band[0], uv_band[1]),
        v_range=(uv_band[2], uv_band[3]),
        flip_winding=flip,
    )


def _build_hair_cap_v6(
    radius: float = 0.71,
    y_front: float = 0.34,
    y_back: float = 0.06,
    y_top: float = 0.79,
    segs: int = 36,
) -> np.ndarray:
    """
    Smooth snug anime hair crown cap wrapping the R6 head (`r=0.665, y=[-0.57..+0.57]`).
    Lifts cleanly across the front forehead (`y >= y_front`, always clearing chibi eyebrows!)
    while curving gracefully lower down the rear nape (`y_back`) for zero scalp gaps!
    """
    t_steps = [0.0, 0.16, 0.36, 0.58, 0.78, 0.92, 1.0]
    r_fracs = [0.95, 1.01, 1.00, 0.90, 0.68, 0.36, 0.0]

    def deform(r_f: float, t_v: float, th: float) -> np.ndarray:
        ct, st = math.cos(th), math.sin(th)
        # Front is +Z (st > 0), back is -Z (st < 0)
        front_w = 0.5 + 0.5 * st
        y0 = y_back + (y_front - y_back) * (front_w ** 1.25)
        y = y0 + (y_top - y0) * t_v
        r = radius * r_f
        return np.array([r * ct * 1.00, y, r * st * 1.02], dtype=np.float32)

    prof = list(zip(r_fracs, t_steps))
    return _lathe_smooth(prof, segs=segs, v_range=(0.0, 0.55), deform_fn=deform)


def _build_faceted_polyhedron(
    verts_3d: Sequence[Tuple[float, float, float]],
    faces_idx: Sequence[Tuple[int, int, int]],
    uv_band: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
    smooth_blend: float = 0.16,
) -> np.ndarray:
    """
    Build a crisp jewel/crystal mesh with slight smooth-normal bevel sheen blending
    (`smooth_blend` blends facet normal toward radial vertex normal so specular catches gleam!).
    """
    pts = np.asarray(verts_3d, dtype=np.float32)
    f_arr = np.asarray(faces_idx, dtype=np.int32)
    center = pts.mean(axis=0)
    u0, u1, v0, v1 = uv_band

    # Orient all faces outward from centroid first
    oriented_faces = []
    for a, b, c in f_arr:
        p0, p1, p2 = pts[a], pts[b], pts[c]
        fn = np.cross(p1 - p0, p2 - p0)
        fc = (p0 + p1 + p2) / 3.0
        if float(np.dot(fn, fc - center)) < 0.0:
            oriented_faces.append((a, c, b))
        else:
            oriented_faces.append((a, b, c))
    f_arr = np.asarray(oriented_faces, dtype=np.int32)
    smooth_vn = _compute_smooth_normals_indexed(pts, f_arr)
    uvs = _fallback_uvs(pts)
    uvs[:, 0] = u0 + uvs[:, 0] * (u1 - u0)
    uvs[:, 1] = v0 + uvs[:, 1] * (v1 - v0)

    out: List[float] = []
    for a, b, c in f_arr:
        p0, p1, p2 = pts[a], pts[b], pts[c]
        fn = _normalize_vec(np.cross(p1 - p0, p2 - p0))
        for idx, p in ((a, p0), (b, p1), (c, p2)):
            n = _normalize_vec((1.0 - smooth_blend) * fn + smooth_blend * smooth_vn[idx])
            out.extend((float(p[0]), float(p[1]), float(p[2]),
                        float(n[0]), float(n[1]), float(n[2]),
                        float(uvs[idx, 0]), float(uvs[idx, 1])))
    return np.asarray(out, dtype=np.float32).reshape(-1, 8)


# ===========================================================================
# 3. ALL 16 BESPOKE SCULPTED V6 UGC MESH BUILDERS
# ===========================================================================
def build_v6_hair_dante() -> np.ndarray:
    """Dante: swept layered golden hero spikes (front bangs strictly y >= 0.34, zero brow overlap!)."""
    parts = [_build_hair_cap_v6(radius=0.715, y_front=0.34, y_back=0.05, y_top=0.80, segs=36)]

    # 1. Swept-up royal golden forehead bangs (cleanly above eyebrow line y >= 0.34!)
    front_bangs = [
        ((-0.18, 0.72, 0.36), (-0.34, 0.70, 0.66), (-0.50, 0.56, 0.74), (-0.60, 0.38, 0.66), 0.24, 0.12, -10.0),
        ((-0.06, 0.75, 0.36), (-0.12, 0.76, 0.70), (-0.18, 0.64, 0.78), (-0.22, 0.44, 0.72), 0.22, 0.11, -5.0),
        (( 0.04, 0.76, 0.36), ( 0.10, 0.80, 0.72), ( 0.18, 0.68, 0.82), ( 0.24, 0.46, 0.75), 0.24, 0.12,  6.0),
        (( 0.16, 0.73, 0.36), ( 0.34, 0.72, 0.68), ( 0.50, 0.58, 0.74), ( 0.58, 0.38, 0.65), 0.24, 0.12, 12.0),
        (( 0.00, 0.78, 0.30), ( 0.06, 0.92, 0.58), ( 0.16, 0.90, 0.82), ( 0.28, 0.74, 0.92), 0.19, 0.10,  8.0),
    ]
    for p0, p1, p2, p3, w, th, rl in front_bangs:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=12, roll_deg=rl))

    # 2. Sharp anime sideburns framing outer cheeks (strictly outside face wrap arc!)
    for s in (-1.0, 1.0):
        parts.append(_build_sculpted_strand(
            (s * 0.42, 0.60, 0.22), (s * 0.73, 0.44, 0.24),
            (s * 0.78, 0.14, 0.18), (s * 0.69, -0.28, 0.12),
            width=0.24, thickness=0.12, steps=12, roll_deg=s * 12.0,
        ))
        parts.append(_build_sculpted_strand(
            (s * 0.40, 0.58, -0.02), (s * 0.78, 0.46, -0.10),
            (s * 0.96, 0.24, -0.22), (s * 1.02, -0.12, -0.34),
            width=0.27, thickness=0.13, steps=12, roll_deg=s * 15.0,
        ))

    # 3. Layered swept-back golden hero mane (lower flared spikes + dynamic upper royal crest)
    for deg in (-96, -74, -52, -30, -10, 10, 30, 52, 74, 96):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        flare = 1.18 if abs(deg) < 55 else 1.04
        parts.append(_build_sculpted_strand(
            (sx * 0.28, 0.66, sz * 0.28),
            (sx * 0.74, 0.54, sz * 0.74),
            (sx * 0.96 * flare, 0.22, sz * 0.96 * flare),
            (sx * 0.94 * flare, -0.34, sz * 0.98 * flare),
            width=0.29, thickness=0.14, steps=12,
        ))

    # Dramatic swept-back upper flames behind the crown
    for deg, lift in ((-76, 0.20), (-42, 0.30), (-12, 0.36), (18, 0.34), (48, 0.28), (78, 0.18)):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        parts.append(_build_sculpted_strand(
            (sx * 0.24, 0.70, sz * 0.22),
            (sx * 0.66, 0.80 + lift * 0.45, sz * 0.64),
            (sx * 0.98, 0.74 + lift * 0.75, sz * 0.98),
            (sx * 1.16, 0.48 + lift * 0.45, sz * 1.18),
            width=0.25, thickness=0.13, steps=12,
        ))

    return _concat_meshes(parts)


def build_v6_crown_dante() -> np.ndarray:
    """Dante: sculpted golden circlet band with beveled molding + 5 beveled royal prongs & finials."""
    parts: List[np.ndarray] = []

    # 1. Sculpted beveled circlet ring (closed cross-section revolved around Y, subtle oval fit)
    band_prof = [
        (0.58, -0.09),
        (0.66, -0.09),
        (0.70, -0.06),
        (0.68, -0.02),
        (0.69,  0.04),
        (0.71,  0.09),
        (0.67,  0.13),
        (0.59,  0.12),
        (0.57,  0.02),
        (0.58, -0.09),
    ]
    parts.append(_lathe_smooth(band_prof, segs=44, sx=0.98, sz=1.03, v_range=(0.0, 0.55)))

    # 2. Five sculpted beveled royal prongs along the front crest (-68°, -34°, 0°, +34°, +68°)
    def _build_prong(height: float, base_w: float, base_d: float, flare_out: float) -> np.ndarray:
        rings_spec = [
            (0.00, 1.00, 1.00, 0.00),
            (0.18, 0.86, 0.90, flare_out * 0.18),
            (0.58, 0.62, 0.74, flare_out * 0.58),
            (0.86, 0.26, 0.36, flare_out * 0.86),
            (1.00, 0.00, 0.00, flare_out),
        ]
        # 6-point crisp diamond-bevel cross-section
        prof2d = [
            ( 1.00,  0.00),
            ( 0.42,  0.88),
            (-0.42,  0.88),
            (-1.00,  0.00),
            (-0.42, -0.88),
            ( 0.42, -0.88),
        ]
        grid = []
        for hf, wf, df, oz in rings_spec:
            y = hf * height
            ring = [
                np.array([ux * base_w * wf, y, uy * base_d * df + oz], dtype=np.float32)
                for ux, uy in prof2d
            ]
            grid.append(ring)
        prong = _loft_grid_smooth(grid, closed_u=True, v_range=(0.55, 0.90), flip_winding=False)
        # Beveled crown finial bead perched cleanly at prong apex
        fin_r = base_w * 0.46
        fin_prof = [
            (0.0, -fin_r),
            (fin_r * 0.75, -fin_r * 0.58),
            (fin_r, 0.0),
            (fin_r * 0.75, fin_r * 0.58),
            (0.0, fin_r),
        ]
        fin = _lathe_smooth(fin_prof, segs=14, v_range=(0.90, 1.0))
        fin = _transform_mesh(fin, mat_trs((0.0, height + fin_r * 0.65, flare_out)))
        return _concat_meshes([prong, fin])

    prong_specs = [
        (-68.0, 0.28, 0.085, 0.055, 0.05),
        (-34.0, 0.38, 0.098, 0.062, 0.07),
        (  0.0, 0.52, 0.120, 0.072, 0.09),
        ( 34.0, 0.38, 0.098, 0.062, 0.07),
        ( 68.0, 0.28, 0.085, 0.055, 0.05),
        # Smaller rear accent spires so the crown reads regal from 360 degrees
        (-112.0, 0.20, 0.070, 0.048, 0.03),
        ( 112.0, 0.20, 0.070, 0.048, 0.03),
        ( 180.0, 0.22, 0.075, 0.050, 0.03),
    ]
    for deg, h, bw, bd, fl in prong_specs:
        ang = math.radians(deg)
        px = math.sin(ang) * 0.635 * 0.98
        pz = math.cos(ang) * 0.635 * 1.03
        pr = _build_prong(h, bw, bd, fl)
        pr = _transform_mesh(pr, mat_trs((px, 0.08, pz), (0.0, deg, 0.0)))
        parts.append(pr)

    return _concat_meshes(parts)


def build_v6_hair_nube() -> np.ndarray:
    """Nube: smooth curved twin cyan side-locks + soft forehead bangs strictly clearing eyebrows (y >= 0.30!)."""
    parts = [_build_hair_cap_v6(radius=0.71, y_front=0.35, y_back=0.02, y_top=0.77, segs=36)]

    # 1. Soft feathered forehead bangs peeking cleanly out from UNDER Nube's beanie cuff (strictly y >= 0.30, zero cuff clipping!)
    bangs = [
        ((-0.26, 0.56, 0.44), (-0.42, 0.50, 0.62), (-0.54, 0.42, 0.66), (-0.60, 0.33, 0.60), 0.17, 0.075),
        ((-0.12, 0.58, 0.46), (-0.18, 0.52, 0.64), (-0.24, 0.44, 0.69), (-0.28, 0.35, 0.66), 0.16, 0.070),
        (( 0.00, 0.59, 0.46), ( 0.02, 0.53, 0.65), ( 0.04, 0.45, 0.70), ( 0.06, 0.36, 0.67), 0.16, 0.070),
        (( 0.14, 0.58, 0.46), ( 0.22, 0.52, 0.64), ( 0.30, 0.44, 0.68), ( 0.36, 0.35, 0.65), 0.16, 0.070),
        (( 0.28, 0.56, 0.44), ( 0.46, 0.50, 0.60), ( 0.56, 0.42, 0.63), ( 0.62, 0.33, 0.57), 0.17, 0.075),
    ]
    for p0, p1, p2, p3, w, th in bangs:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=12))

    # 2. Iconic smooth curved twin cyan cheek-framing side-locks (strictly outside face wrap arc, flowing to chest!)
    for s in (-1.0, 1.0):
        # Main plush S-curve side-lock hugging outer temple & curving forward at shoulder height
        parts.append(_build_sculpted_strand(
            (s * 0.44, 0.60, 0.14),
            (s * 0.80, 0.38, 0.20),
            (s * 0.90, -0.34, 0.24),
            (s * 0.70, -1.16, 0.30),
            width=0.26, thickness=0.13, steps=14, roll_deg=s * 10.0,
        ))
        # Secondary playful outer curl strand
        parts.append(_build_sculpted_strand(
            (s * 0.46, 0.56, -0.04),
            (s * 0.82, 0.28,  0.02),
            (s * 0.95, -0.44, -0.02),
            (s * 0.84, -1.24,  0.08),
            width=0.25, thickness=0.13, steps=14, roll_deg=-s * 8.0,
        ))
        # Soft outer-cheek framing wisp (stays cleanly beyond |x| > 0.64 & z <= 0.34!)
        parts.append(_build_sculpted_strand(
            (s * 0.48, 0.58, 0.18),
            (s * 0.76, 0.36, 0.28),
            (s * 0.80, -0.10, 0.28),
            (s * 0.68, -0.64, 0.24),
            width=0.16, thickness=0.085, steps=12,
        ))

    # 3. Smooth cascading back hair curtain with cute gentle outward flip at tips
    for deg in (-94, -74, -54, -34, -16, 0, 16, 34, 54, 74, 94):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        drop = -1.28 if abs(deg) < 75 else -1.04
        parts.append(_build_sculpted_strand(
            (sx * 0.30, 0.62, sz * 0.30),
            (sx * 0.76, 0.34, sz * 0.76),
            (sx * 0.84, -0.40, sz * 0.84),
            (sx * 0.92, drop, sz * 0.96),
            width=0.29, thickness=0.14, steps=14,
        ))

    return _concat_meshes(parts)


def build_v6_beanie_nube() -> np.ndarray:
    """
    Nube: sculpted knitted cuffed slouch beanie + pom-pom + beveled 3D star charm.
    UV bands: dome/pom [0.04..0.42], ribbed cuff [0.50..0.78], star charm [0.84..0.96].
    """
    parts: List[np.ndarray] = []

    # 1. Slouchy knitted dome (sized cleanly outside Nube's hair crown so ZERO hair pokes through!)
    dome_prof = [
        (0.77, 0.49),
        (0.81, 0.59),
        (0.79, 0.71),
        (0.69, 0.83),
        (0.49, 0.93),
        (0.24, 0.98),
        (0.00, 0.99),
    ]

    def dome_deform(r: float, y: float, th: float) -> np.ndarray:
        ct, st = math.cos(th), math.sin(th)
        h_f = max(0.0, (y - 0.49) / 0.50)
        # Subtle ribbed knit fluting + cute back slouch (-Z)
        rib = 1.0 + 0.018 * math.cos(th * 24.0) * (1.0 - 0.6 * h_f)
        x = r * ct * 1.01 * rib
        z = r * st * 1.04 * rib - 0.10 * (h_f ** 1.4)
        # Lift front slightly so hairline stays cleanly high
        yy = y + 0.03 * st * (1.0 - h_f)
        return np.array([x, yy, z], dtype=np.float32)

    parts.append(_lathe_smooth(dome_prof, segs=44, v_range=(0.04, 0.42), deform_fn=dome_deform))

    # 2. Plush folded ribbed cuff (sits cleanly at y >= 0.38 in front, zero hair clipping or brow blocking!)
    cuff_prof = [
        (0.73, 0.38),
        (0.80, 0.37),
        (0.85, 0.41),
        (0.86, 0.49),
        (0.84, 0.57),
        (0.78, 0.60),
        (0.75, 0.56),
    ]

    def cuff_deform(r: float, y: float, th: float) -> np.ndarray:
        ct, st = math.cos(th), math.sin(th)
        rib = 1.0 + 0.022 * math.cos(th * 28.0)
        x = r * ct * 1.01 * rib
        z = r * st * 1.05 * rib - 0.02
        yy = y + 0.045 * st  # gently tilted back so front rim clears forehead & brows!
        return np.array([x, yy, z], dtype=np.float32)

    parts.append(_lathe_smooth(cuff_prof, segs=44, v_range=(0.50, 0.78), deform_fn=cuff_deform))

    # 3. Cute sculpted knitted pom-pom at back-top of slouch crown
    pom_prof = [
        (0.00, -0.15),
        (0.11, -0.12),
        (0.16, -0.04),
        (0.16,  0.05),
        (0.11,  0.13),
        (0.00,  0.16),
    ]

    def pom_deform(r: float, y: float, th: float) -> np.ndarray:
        # Taper fluff amplitude smoothly to 0 at poles so winding stays 100.0% CCW!
        pole_fade = min(1.0, r / 0.14)
        fluff = 1.0 + 0.06 * pole_fade * math.sin(th * 10.0)
        return np.array([r * math.cos(th) * fluff, y, r * math.sin(th) * fluff], dtype=np.float32)

    pom = _lathe_smooth(pom_prof, segs=24, v_range=(0.06, 0.22), deform_fn=pom_deform)
    parts.append(_transform_mesh(pom, mat_trs((0.0, 1.04, -0.14))))

    # 4. Sculpted beveled 5-pointed 3D star charm seated cleanly on front-right cuff!
    r_out, r_in, dz = 0.145, 0.066, 0.042
    s_verts: List[Tuple[float, float, float]] = [(0.0, 0.0, dz), (0.0, 0.0, -dz * 0.45)]
    for k in range(10):
        a = math.radians(90.0 + k * 36.0)
        rr = r_out if (k % 2 == 0) else r_in
        s_verts.append((math.cos(a) * rr, math.sin(a) * rr, 0.0))
    s_faces: List[Tuple[int, int, int]] = []
    for k in range(10):
        kn = (k + 1) % 10
        s_faces.append((0, 2 + k, 2 + kn))
        s_faces.append((1, 2 + kn, 2 + k))
    star = _build_faceted_polyhedron(s_verts, s_faces, uv_band=(0.08, 0.92, 0.85, 0.95), smooth_blend=0.22)
    star = _transform_mesh(star, mat_trs((0.30, 0.53, 0.83), (-14.0, 20.0, -8.0)))
    parts.append(star)

    return _concat_meshes(parts)


def build_v6_hair_beto() -> np.ndarray:
    """
    Beto: layered brown windswept bangs tucked cleanly underneath `v6_cap_beto`'s orange rim
    (ZERO headband/crown Z-fighting, front bangs strictly y >= 0.30 above eyebrows!) + tousled rear locks.
    """
    parts = [_build_hair_cap_v6(radius=0.692, y_front=0.34, y_back=0.06, y_top=0.70, segs=36)]

    # 1. Layered windswept diagonal bangs emerging cleanly BELOW Beto's cap rim (strictly r <= 0.72 above y=0.43!)
    bangs = [
        ((-0.30, 0.48, 0.38), (-0.44, 0.41, 0.46), (-0.58, 0.34, 0.52), (-0.68, 0.26, 0.46), 0.15, 0.055, -8.0),
        ((-0.16, 0.49, 0.44), (-0.24, 0.42, 0.56), (-0.36, 0.36, 0.64), (-0.45, 0.31, 0.63), 0.15, 0.055, -6.0),
        ((-0.02, 0.50, 0.45), (-0.07, 0.43, 0.58), (-0.13, 0.37, 0.66), (-0.20, 0.32, 0.65), 0.15, 0.055, -4.0),
        (( 0.12, 0.50, 0.45), ( 0.09, 0.43, 0.58), ( 0.05, 0.37, 0.66), ( 0.00, 0.32, 0.65), 0.15, 0.055,  4.0),
        (( 0.25, 0.49, 0.43), ( 0.32, 0.42, 0.54), ( 0.40, 0.36, 0.61), ( 0.48, 0.31, 0.59), 0.15, 0.055,  8.0),
        (( 0.34, 0.47, 0.36), ( 0.48, 0.40, 0.44), ( 0.62, 0.32, 0.44), ( 0.72, 0.23, 0.35), 0.15, 0.055, 12.0),
    ]
    for p0, p1, p2, p3, w, th, rl in bangs:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=12, roll_deg=rl, sleek=True))

    # 2. Tousled sideburns & casual nape locks peeking naturally from under Beto's backwards cap
    for s in (-1.0, 1.0):
        parts.append(_build_sculpted_strand(
            (s * 0.46, 0.44, 0.14), (s * 0.72, 0.28, 0.12),
            (s * 0.78, 0.00, 0.08), (s * 0.70, -0.26, 0.04),
            width=0.20, thickness=0.09, steps=11, sleek=True,
        ))
    for deg in (-96, -74, -52, -30, -10, 10, 30, 52, 74, 96):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        flare = 1.06 if (abs(deg) % 40 < 20) else 0.96
        parts.append(_build_sculpted_strand(
            (sx * 0.34, 0.45, sz * 0.34),
            (sx * 0.69, 0.30, sz * 0.69),
            (sx * 0.84 * flare, 0.02, sz * 0.84 * flare),
            (sx * 0.80 * flare, -0.34, sz * 0.82 * flare),
            width=0.25, thickness=0.11, steps=12, sleek=True,
        ))

    return _concat_meshes(parts)


def build_v6_cap_beto() -> np.ndarray:
    """
    Beto: sculpted backwards-style streetwear cap with 6-panel crown seams, expanded rolled rim band
    (+0.036 radial clearance outside `v6_hair_beto` -> ZERO Z-fighting!), top button stud, and curved rear visor (-Z).
    UV bands: olive crown [0.04..0.46], orange visor/rim/button [0.54..0.76], patch/strap [0.84..0.96].
    """
    parts: List[np.ndarray] = []

    # 1. Six-panel sculpted dome expanded cleanly outside Beto's hair cap (+0.036 clearance!)
    dome_prof = [
        (0.750, 0.40),
        (0.790, 0.45),
        (0.798, 0.57),
        (0.755, 0.71),
        (0.590, 0.82),
        (0.320, 0.88),
        (0.000, 0.90),
    ]

    def cap_dome_deform(r: float, y: float, th: float) -> np.ndarray:
        ct, st = math.cos(th), math.sin(th)
        h_f = max(0.0, (y - 0.40) / 0.50)
        panel = 1.0 + 0.013 * abs(math.sin(th * 3.0)) * (1.0 - 0.5 * h_f)
        x = r * ct * 1.00 * panel
        z = r * st * 1.035 * panel - 0.01
        yy = y + 0.032 * st * (1.0 - h_f)
        return np.array([x, yy, z], dtype=np.float32)

    parts.append(_lathe_smooth(dome_prof, segs=44, v_range=(0.04, 0.46), deform_fn=cap_dome_deform))

    # 2. Contrasting orange rolled rim / sweatband seam (+0.036 outside hair -> 0% Z-fighting!)
    rim_prof = [
        (0.742, 0.37),
        (0.806, 0.37),
        (0.838, 0.40),
        (0.838, 0.45),
        (0.798, 0.48),
        (0.758, 0.47),
    ]

    def rim_deform(r: float, y: float, th: float) -> np.ndarray:
        ct, st = math.cos(th), math.sin(th)
        return np.array([r * ct * 1.00, y + 0.036 * st, r * st * 1.045 - 0.01], dtype=np.float32)

    parts.append(_lathe_smooth(rim_prof, segs=44, v_range=(0.54, 0.76), deform_fn=rim_deform))

    # 3. Top cap button stud
    btn = _lathe_smooth([(0.0, 0.88), (0.09, 0.89), (0.095, 0.92), (0.06, 0.945), (0.0, 0.95)],
                        segs=18, v_range=(0.56, 0.74))
    parts.append(_transform_mesh(btn, mat_trs((0.0, 0.0, -0.01))))

    # 4. Sculpted curved backwards visor extending cleanly toward -Z (rear of head!)
    brim_u = 18
    brim_rings = 7
    grid_brim: List[List[np.ndarray]] = []
    for i in range(brim_u + 1):
        t = i / brim_u
        ang = math.radians(-58.0 + t * 116.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ext = 0.46 * (math.cos(ang * 1.12) ** 1.15)
        r_in = 0.75
        r_out = 0.78 + ext
        r_mid = 0.5 * (r_in + r_out)
        y_in = 0.39
        y_mid = 0.37 + 0.025 * ca
        y_out = 0.33 + 0.035 * ca
        th_b = 0.030
        sec = [
            np.array([sa * r_in,  y_in + th_b,        -ca * r_in - 0.01], dtype=np.float32),
            np.array([sa * r_mid, y_mid + th_b * 1.1, -ca * r_mid - 0.01], dtype=np.float32),
            np.array([sa * r_out, y_out + th_b * 0.7, -ca * r_out - 0.01], dtype=np.float32),
            np.array([sa * (r_out + 0.025), y_out,    -ca * (r_out + 0.025) - 0.01], dtype=np.float32),
            np.array([sa * r_out, y_out - th_b * 0.7, -ca * r_out - 0.01], dtype=np.float32),
            np.array([sa * r_mid, y_mid - th_b * 0.9, -ca * r_mid - 0.01], dtype=np.float32),
            np.array([sa * r_in,  y_in - th_b,        -ca * r_in - 0.01], dtype=np.float32),
        ]
        grid_brim.append(sec)
    c_start = sum(grid_brim[0]) / len(grid_brim[0])
    c_end = sum(grid_brim[-1]) / len(grid_brim[-1])
    grid_brim.insert(0, [c_start.copy() for _ in range(brim_rings)])
    grid_brim.append([c_end.copy() for _ in range(brim_rings)])

    mid_b = grid_brim[len(grid_brim) // 2]
    mid_bc = sum(mid_b) / len(mid_b)
    geo_b = np.cross(mid_b[1] - mid_b[0], grid_brim[len(grid_brim) // 2 + 1][1] - mid_b[0])
    flip_b = float(np.dot(geo_b, mid_b[0] - mid_bc)) < 0.0
    parts.append(_loft_grid_smooth(grid_brim, closed_u=True, v_range=(0.56, 0.74), flip_winding=flip_b))

    # 5. Crisp stitched front emblem badge mounted cleanly proud of expanded front dome (zero dome poke-through!)
    badge = _build_rounded_box_mesh(0.24, 0.145, 0.055, bevel=0.020, segs=3, uv_band=(0.15, 0.85, 0.85, 0.95))
    parts.append(_transform_mesh(badge, mat_trs((0.0, 0.59, 0.832), (-16.0, 0.0, 0.0))))

    return _concat_meshes(parts)


def build_v6_hair_rocco() -> np.ndarray:
    """
    Maestro Rocco (V7 Resculpt): sleek, distinguished side-parted swept-back silver anime gentleman hair!
    Uses flat overlapping layered skull-hugging ribbons (zero lumpy dough spheres!) with crisp
    parted forehead clearance strictly above eyebrows (y >= 0.30).
    """
    parts = [_build_hair_cap_v6(radius=0.715, y_front=0.35, y_back=0.04, y_top=0.765, segs=36)]

    # 1. Sleek 70/30 side-parted swept-back crown layers (originating along part x=-0.22, hugging skull smoothly!)
    # Right-sweeping layered silver ribbons (flowing diagonally up-right & smoothly back to rear crown)
    crown_right = [
        ((-0.24, 0.69, 0.44), (-0.02, 0.76, 0.44), (0.36, 0.74, 0.16), (0.60, 0.48, -0.38), 0.22, 0.058, 8.0),
        ((-0.22, 0.72, 0.26), ( 0.06, 0.79, 0.20), (0.44, 0.74, -0.10), (0.66, 0.40, -0.58), 0.24, 0.062, 6.0),
        ((-0.20, 0.74, 0.04), ( 0.12, 0.80, -0.06), (0.48, 0.70, -0.36), (0.60, 0.28, -0.78), 0.25, 0.064, 4.0),
        ((-0.18, 0.64, 0.52), ( 0.12, 0.70, 0.56), (0.48, 0.64, 0.36), (0.72, 0.36, -0.12), 0.20, 0.054, 12.0),
        (( 0.04, 0.60, 0.56), ( 0.34, 0.61, 0.54), (0.62, 0.52, 0.30), (0.75, 0.20, -0.16), 0.19, 0.052, 14.0),
    ]
    for p0, p1, p2, p3, w, th, rl in crown_right:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=14, roll_deg=rl, sleek=True))

    # Left-sweeping sleek ribbons from the side part framing the left temple & sweeping smoothly back
    crown_left = [
        ((-0.22, 0.69, 0.42), (-0.48, 0.69, 0.36), (-0.68, 0.56, 0.08), (-0.72, 0.26, -0.38), 0.21, 0.056, -10.0),
        ((-0.22, 0.72, 0.20), (-0.50, 0.73, 0.06), (-0.70, 0.56, -0.24), (-0.70, 0.20, -0.62), 0.23, 0.060, -8.0),
        ((-0.24, 0.60, 0.50), (-0.50, 0.56, 0.48), (-0.69, 0.44, 0.26), (-0.75, 0.14, -0.16), 0.19, 0.052, -14.0),
    ]
    for p0, p1, p2, p3, w, th, rl in crown_left:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=14, roll_deg=rl, sleek=True))

    # 2. Refined thin parted forehead accent wisps (graceful anime hairline strictly above brows y >= 0.31!)
    wisps = [
        ((-0.22, 0.58, 0.52), (-0.06, 0.52, 0.68), ( 0.14, 0.45, 0.70), ( 0.34, 0.36, 0.62), 0.13, 0.044,  6.0),
        ((-0.18, 0.56, 0.54), ( 0.02, 0.49, 0.70), ( 0.22, 0.43, 0.68), ( 0.42, 0.35, 0.58), 0.12, 0.042,  8.0),
        ((-0.26, 0.56, 0.52), (-0.40, 0.49, 0.66), (-0.54, 0.42, 0.62), (-0.64, 0.34, 0.48), 0.12, 0.042, -8.0),
    ]
    for p0, p1, p2, p3, w, th, rl in wisps:
        parts.append(_build_sculpted_strand(p0, p1, p2, p3, width=w, thickness=th, steps=12, roll_deg=rl, sleek=True))

    # 3. Crisp tapered silver gentleman sideburns & layered swept-back collar mane
    for s in (-1.0, 1.0):
        parts.append(_build_sculpted_strand(
            (s * 0.48, 0.50, 0.22), (s * 0.71, 0.34, 0.18),
            (s * 0.74, 0.04, 0.02), (s * 0.66, -0.26, -0.18),
            width=0.17, thickness=0.064, steps=12, sleek=True,
        ))
    for deg in (-92, -70, -48, -24, 0, 24, 48, 70, 92):
        a = math.radians(deg)
        sx, sz = math.sin(a), -math.cos(a)
        parts.append(_build_sculpted_strand(
            (sx * 0.26, 0.66, sz * 0.26),
            (sx * 0.71, 0.48, sz * 0.71),
            (sx * 0.80, 0.08, sz * 0.82),
            (sx * 0.82, -0.34, sz * 0.86),
            width=0.25, thickness=0.082, steps=13, sleek=True,
        ))

    return _concat_meshes(parts)


def build_v6_mustache_rocco() -> np.ndarray:
    """
    Maestro Rocco: smooth sculpted handlebar mustache centered at origin `(0, 0, 0)` (nose bridge).
    Curves gently around the cylindrical R6 face (`z` wraps slightly back as `|x|` increases)
    and curls proudly upward into crisp handlebar tips!
    """
    parts: List[np.ndarray] = []
    # Central smooth bridge knot joining left & right wings seamlessly
    knot = _lathe_smooth([
        (0.00, -0.055), (0.06, -0.048), (0.085, 0.0), (0.06, 0.048), (0.00, 0.055)
    ], segs=18, sx=1.15, sz=0.82)
    parts.append(knot)

    for side in (-1.0, 1.0):
        # Smooth 3D handlebar curve: lush droop -> proud outer upward curl
        p0 = np.array([side * 0.01,  0.005,  0.015], dtype=np.float32)
        p1 = np.array([side * 0.16,  0.018,  0.005], dtype=np.float32)
        p2 = np.array([side * 0.34, -0.075, -0.075], dtype=np.float32)
        p3 = np.array([side * 0.44,  0.055, -0.145], dtype=np.float32)

        steps = 18
        centers = [_eval_cubic(p0, p1, p2, p3, i / steps) for i in range(steps + 1)]
        radii = []
        for i in range(steps + 1):
            t = i / steps
            if t < 0.30:
                sc = 0.72 + 0.28 * math.sin((t / 0.30) * math.pi * 0.5)
            else:
                sc = max(0.14, (1.0 - (t - 0.30) / 0.70) ** 0.72)
            # Plush elliptical cross-section with soft flat back against head
            radii.append((0.068 * sc, 0.082 * sc))
        parts.append(_build_tube_along_curve(centers, radii, segs=16, cap_ends=True))

    return _concat_meshes(parts)


def build_v6_solar_blade() -> np.ndarray:
    """
    Heroic Solar Broadsword Blade (`y in [0.0 .. 3.65]`, origin at crossguard socket).
    Features a 12-point beveled cutting profile, recessed central fuller groove on both front/back faces,
    crisp ricasso step, and tapering diamond spear-point tip!
    """
    # 12-point symmetric blade cross-section (X=blade width, Z=thickness with central recessed fuller!)
    # Ordered CCW around +Y when viewed from +Y
    prof_base = [
        ( 1.00,  0.00),  # +X razor edge
        ( 0.56,  0.76),  # +X front bevel ridge
        ( 0.24,  1.00),  # +X front fuller lip
        ( 0.14,  0.54),  # +X recessed fuller wall
        (-0.14,  0.54),  # -X recessed fuller wall
        (-0.24,  1.00),  # -X front fuller lip
        (-0.56,  0.76),  # -X front bevel ridge
        (-1.00,  0.00),  # -X razor edge
        (-0.56, -0.76),  # -X back bevel ridge
        (-0.24, -1.00),  # -X back fuller lip
        (-0.14, -0.54),  # -X back fuller wall
        ( 0.14, -0.54),  # +X back fuller wall
        ( 0.24, -1.00),  # +X back fuller lip
        ( 0.56, -0.76),  # +X back bevel ridge
    ]
    # Profile without fuller groove near tip (y > 2.75) merges smoothly into a crisp diamond ridge
    prof_tip = [
        ( 1.00,  0.00),
        ( 0.56,  0.64),
        ( 0.24,  0.90),
        ( 0.08,  1.00),
        (-0.08,  1.00),
        (-0.24,  0.90),
        (-0.56,  0.64),
        (-1.00,  0.00),
        (-0.56, -0.64),
        (-0.24, -0.90),
        (-0.08, -1.00),
        ( 0.08, -1.00),
        ( 0.24, -0.90),
        ( 0.56, -0.64),
    ]

    # (y, half_width_x, half_thick_z, fuller_blend 0=fuller..1=diamond)
    stations = [
        (0.00, 0.30, 0.095, 0.30),
        (0.20, 0.35, 0.104, 0.00),  # Heroic wide ricasso flare
        (0.48, 0.30, 0.094, 0.00),
        (1.25, 0.29, 0.090, 0.00),
        (2.15, 0.27, 0.084, 0.00),
        (2.68, 0.25, 0.078, 0.18),
        (2.96, 0.23, 0.070, 0.85),  # Fuller terminates smoothly into crisp heroic spine
        (3.26, 0.15, 0.048, 1.00),
        (3.48, 0.06, 0.022, 1.00),
        (3.65, 0.00, 0.000, 1.00),  # Crisp spear point tip
    ]

    grid: List[List[np.ndarray]] = []
    # Bottom tang cap at y=0
    grid.append([np.array([0.0, 0.0, 0.0], dtype=np.float32) for _ in prof_base])
    for y, wx, wz, fb in stations:
        ring = []
        for (bx, bz), (tx, tz) in zip(prof_base, prof_tip):
            ux = bx * (1.0 - fb) + tx * fb
            uz = bz * (1.0 - fb) + tz * fb
            ring.append(np.array([ux * wx, y, uz * wz], dtype=np.float32))
        grid.append(ring)

    # Check winding on station 2 (y=0.45) outward from center (0, 0.45, 0)
    mid_c = np.array([0.0, 0.45, 0.0], dtype=np.float32)
    p00, p10, p11 = grid[3][0], grid[3][1], grid[4][1]
    geo = np.cross(p10 - p00, p11 - p00)
    flip = float(np.dot(geo, p00 - mid_c)) < 0.0
    return _loft_grid_smooth(grid, closed_u=True, v_range=(0.0, 1.0), flip_winding=flip)


def build_v6_solar_guard() -> np.ndarray:
    """
    Heroic Solar Sword Winged Sun Crossguard + Ribbed Leather Grip + Sun Pommel Socket.
    Origin `(0, 0, 0)` at grip center; leaves open beveled bezel socket at `(0, 0.50, 0)`
    so `v6_crimson_crystal` seats cleanly & visibly from every camera angle!
    UV bands: gold crossguard/bezel [0.04..0.46], dark ribbed leather grip [0.52..0.78], pommel [0.84..0.96].
    """
    parts: List[np.ndarray] = []

    # 1. Ergonomic ribbed leather-wrapped grip (`y in [-0.52 .. +0.36]`)
    grip_prof: List[Tuple[float, float]] = [(0.0, -0.52), (0.115, -0.52)]
    n_ribs = 28
    for i in range(n_ribs + 1):
        u = i / n_ribs
        y = -0.50 + u * 0.86
        # Ergonomic swell in palm center + 7 sculpted leather wrap ribs!
        swell = 0.118 + 0.016 * math.sin(u * math.pi)
        rib = 0.012 * math.sin(u * 7.0 * 2.0 * math.pi)
        grip_prof.append((swell + rib, y))
    grip_prof.append((0.0, 0.36))
    parts.append(_lathe_smooth(grip_prof, segs=28, sx=0.92, sz=1.12, v_range=(0.52, 0.78)))

    # 2. Sculpted royal sun pommel socket (`y in [-0.82 .. -0.48]`)
    pom_prof = [
        (0.00, -0.82),
        (0.10, -0.80),
        (0.19, -0.73),
        (0.22, -0.65),
        (0.20, -0.56),
        (0.15, -0.50),
        (0.12, -0.48),
        (0.00, -0.48),
    ]

    def pom_deform(r: float, y: float, th: float) -> np.ndarray:
        # Subtle 8-point faceted royal octagon sun pommel
        oct_f = 1.0 + 0.06 * math.cos(th * 8.0)
        return np.array([r * math.cos(th) * oct_f, y, r * math.sin(th) * oct_f * 0.90], dtype=np.float32)

    parts.append(_lathe_smooth(pom_prof, segs=32, v_range=(0.84, 0.96), deform_fn=pom_deform))

    # 3. Central beveled crystal bezel ring housing around `(0, 0.50, 0)` (OPEN center for crimson gem!)
    # Swept oval torus bezel in XY plane framing the octahedral crystal cleanly!
    maj_segs = 32
    min_segs = 12
    rx_b, ry_b = 0.23, 0.25
    mr_x, mr_z = 0.068, 0.105
    grid_bez: List[List[np.ndarray]] = []
    for i in range(maj_segs + 1):
        u = 2.0 * math.pi * (i % maj_segs) / maj_segs
        cu, su = math.cos(u), math.sin(u)
        cx, cy = rx_b * cu, 0.50 + ry_b * su
        out_xy = _normalize_vec(np.array([cu / rx_b, su / ry_b, 0.0], dtype=np.float32))
        ring = []
        for j in range(min_segs):
            v = 2.0 * math.pi * j / min_segs
            cv, sv = math.cos(v), math.sin(v)
            p = np.array([cx, cy, 0.0], dtype=np.float32) + out_xy * (cv * mr_x) + np.array([0.0, 0.0, sv * mr_z], dtype=np.float32)
            ring.append(p)
        grid_bez.append(ring)
    mid_ring = grid_bez[0]
    mc = sum(mid_ring) / len(mid_ring)
    geo = np.cross(grid_bez[0][1] - grid_bez[0][0], grid_bez[1][1] - grid_bez[0][0])
    flip_bez = float(np.dot(geo, grid_bez[0][0] - mc)) < 0.0
    parts.append(_loft_grid_smooth(grid_bez, closed_u=True, v_range=(0.06, 0.44), flip_winding=flip_bez))

    # 4. Sweeping Winged Sun Crossguard arms extending left (-X) and right (+X)
    for side in (-1.0, 1.0):
        # Upper primary sun-wing curving heroically upward toward the blade!
        wing_pts = [
            np.array([side * 0.20, 0.49, 0.0], dtype=np.float32),
            np.array([side * 0.42, 0.47, 0.0], dtype=np.float32),
            np.array([side * 0.64, 0.53, 0.0], dtype=np.float32),
            np.array([side * 0.80, 0.66, 0.0], dtype=np.float32),
            np.array([side * 0.88, 0.78, 0.0], dtype=np.float32),
        ]
        wing_rad = [(0.11, 0.13), (0.10, 0.12), (0.085, 0.095), (0.055, 0.062), (0.015, 0.018)]
        parts.append(_build_tube_along_curve(wing_pts, wing_rad, segs=12, cap_ends=True, uv_band=(0.05, 0.95, 0.06, 0.44)))

        # Secondary lower sun-feather accent swept gracefully below main wing
        f_pts = [
            np.array([side * 0.22, 0.42, 0.0], dtype=np.float32),
            np.array([side * 0.44, 0.38, 0.0], dtype=np.float32),
            np.array([side * 0.62, 0.40, 0.0], dtype=np.float32),
            np.array([side * 0.72, 0.48, 0.0], dtype=np.float32),
        ]
        f_rad = [(0.065, 0.085), (0.058, 0.075), (0.044, 0.054), (0.014, 0.016)]
        parts.append(_build_tube_along_curve(f_pts, f_rad, segs=10, cap_ends=True, uv_band=(0.05, 0.95, 0.06, 0.44)))

    # 5. Beveled blade-socket collar cleanly above crystal bezel (y=0.72..0.86) so crystal apex is 100% framed!
    collar = _build_rounded_box_mesh(0.58, 0.14, 0.24, bevel=0.04, segs=3, uv_band=(0.05, 0.95, 0.06, 0.44))
    parts.append(_transform_mesh(collar, mat_trs((0.0, 0.78, 0.0))))

    return _concat_meshes(parts)


def build_v6_crimson_crystal() -> np.ndarray:
    """
    Faceted 180g Crimson Solar Crystal Gem (origin `(0, 0, 0)`, height `~0.44`, width `~0.30`, depth `~0.26`).
    Designed as a hero emerald-cut/octahedral RPG gemstone that seats cleanly inside `v6_solar_guard`'s
    bezel socket `(0, 0.50, 0)` AND shines dramatically in B006 macro close-ups!
    """
    # 3-ring faceted octahedral crystal:
    #   Apex top (0, +0.23, 0)
    #   Upper crown 8-gon ring (y=+0.115)
    #   Main girdle 8-gon ring (y=0.0)
    #   Lower pavilion 8-gon ring (y=-0.115)
    #   Apex bottom (0, -0.23, 0)
    verts: List[Tuple[float, float, float]] = [
        (0.0,  0.235, 0.0),  # 0: top apex
        (0.0, -0.235, 0.0),  # 1: bottom apex
    ]

    def _ring(y: float, rx: float, rz: float, phase_deg: float = 22.5) -> int:
        start = len(verts)
        for k in range(8):
            a = math.radians(phase_deg + k * 45.0)
            # Slightly narrower corner bevels for authentic cut-gemstone silhouette!
            s_rad = 1.0 if (k % 2 == 0) else 0.94
            verts.append((math.cos(a) * rx * s_rad, y, math.sin(a) * rz * s_rad))
        return start

    r_top = _ring( 0.120, 0.105, 0.095, 22.5)
    r_mid = _ring( 0.000, 0.165, 0.145, 22.5)
    r_bot = _ring(-0.120, 0.105, 0.095, 22.5)

    faces: List[Tuple[int, int, int]] = []
    for k in range(8):
        kn = (k + 1) % 8
        # Top star facets
        faces.append((0, r_top + k, r_top + kn))
        # Upper bezel facets
        faces.append((r_top + k, r_mid + k, r_mid + kn))
        faces.append((r_top + k, r_mid + kn, r_top + kn))
        # Lower pavilion facets
        faces.append((r_mid + k, r_bot + k, r_bot + kn))
        faces.append((r_mid + k, r_bot + kn, r_mid + kn))
        # Bottom culet facets
        faces.append((1, r_bot + kn, r_bot + k))

    return _build_faceted_polyhedron(verts, faces, uv_band=(0.0, 1.0, 0.0, 1.0), smooth_blend=0.12)


def build_v6_gomita_outer() -> np.ndarray:
    """
    150g Gomita Rebotadora — Rounded glossy candy gumdrop dome (diameter ~1.0, origin `(0, 0, 0)`).
    Smooth 36x22 subdivided organic pillow-dome with subtle 6-lobe candy charm & silky specular normals!
    """
    # Smooth closed gumdrop profile (flat-ish soft resting base -> plush belly -> rounded dome top)
    prof: List[Tuple[float, float]] = [(0.0, -0.40)]
    steps = 20
    for i in range(1, steps):
        u = i / steps  # 0..1 from bottom to top
        ang = -math.pi * 0.48 + u * (math.pi * 0.98)
        # Gumdrop silhouette: wider gently near lower belly, plush glossy crown
        r = 0.50 * (math.cos(ang) ** 0.78) * (1.06 - 0.16 * u)
        y = -0.40 + 0.86 * (0.5 + 0.5 * math.sin(ang))
        prof.append((max(0.01, r), y))
    prof.append((0.0, 0.46))

    def candy_deform(r: float, y: float, th: float) -> np.ndarray:
        # Whisper-soft 6-lobe gummy candy contour (subtle & delicious, zero faceting!)
        mid_w = math.exp(-((y - 0.02) / 0.28) ** 2)
        lobe = 1.0 + 0.026 * math.cos(th * 6.0) * mid_w
        return np.array([r * math.cos(th) * lobe, y, r * math.sin(th) * lobe], dtype=np.float32)

    return _lathe_smooth(prof, segs=36, v_range=(0.0, 1.0), deform_fn=candy_deform)


def build_v6_gomita_core() -> np.ndarray:
    """
    150g Gomita Inner Translucent Sparkle Core — beveled 3D glowing star-crystal nucleus
    + 2 floating micro-sparkle bubbles suspended cleanly inside `v6_gomita_outer`!
    """
    parts: List[np.ndarray] = []

    # 1. Sculpted glowing 8-point candy sparkle star-core
    r_out, r_in, h_top = 0.25, 0.125, 0.23
    verts: List[Tuple[float, float, float]] = [(0.0, h_top, 0.0), (0.0, -h_top * 0.85, 0.0)]
    for k in range(16):
        a = 2.0 * math.pi * k / 16
        rr = r_out if (k % 2 == 0) else r_in
        verts.append((math.cos(a) * rr, 0.02, math.sin(a) * rr))
    faces: List[Tuple[int, int, int]] = []
    for k in range(16):
        kn = (k + 1) % 16
        faces.append((0, 2 + k, 2 + kn))
        faces.append((1, 2 + kn, 2 + k))
    parts.append(_build_faceted_polyhedron(verts, faces, smooth_blend=0.35))

    # 2. Cute floating micro-bubbles inside the jelly dome
    b_prof = [(0.0, -0.055), (0.045, -0.035), (0.058, 0.0), (0.045, 0.035), (0.0, 0.055)]
    bub = _lathe_smooth(b_prof, segs=14)
    parts.append(_transform_mesh(bub, mat_trs((0.18, 0.16, 0.12), scale=(1.0, 1.0, 1.0))))
    parts.append(_transform_mesh(bub, mat_trs((-0.16, -0.10, 0.16), scale=(0.78, 0.78, 0.78))))
    parts.append(_transform_mesh(bub, mat_trs((0.06, 0.22, -0.15), scale=(0.68, 0.68, 0.68))))

    return _concat_meshes(parts)


def build_v6_backpack_beto() -> np.ndarray:
    """
    Beto: rounded beveled adventure backpack with curved top flap, front utility pocket,
    side mesh pockets, brass buckles, top carry handle, and twin shoulder harness straps!
    Origin `(0, 0, 0)` matches `torso_pivot @ mat_trs((0.0, 1.08, -0.74))`.
    UV bands: olive body [0.04..0.36], orange top flap [0.42..0.64], front pouch [0.70..0.84],
              charcoal straps [u<0.55, v 0.88..0.97], brass buckles [u>0.60, v 0.88..0.97].
    """
    parts: List[np.ndarray] = []

    # 1. Rounded beveled main pack body
    body = _build_rounded_box_mesh(1.34, 1.40, 0.56, bevel=0.14, segs=4, uv_band=(0.04, 0.96, 0.04, 0.36))
    parts.append(body)

    # 2. Sculpted curved top rain flap (draping gracefully over top & upper back -Z)
    flap = _build_rounded_box_mesh(1.40, 0.44, 0.64, bevel=0.11, segs=4, uv_band=(0.04, 0.96, 0.42, 0.64))
    parts.append(_transform_mesh(flap, mat_trs((0.0, 0.48, -0.04), (8.0, 0.0, 0.0))))

    # 3. Front (outer -Z) zippered utility pouch
    pouch = _build_rounded_box_mesh(0.96, 0.54, 0.22, bevel=0.06, segs=3, uv_band=(0.04, 0.96, 0.70, 0.84))
    parts.append(_transform_mesh(pouch, mat_trs((0.0, -0.22, -0.32))))

    # 4. Twin rounded side pockets on -X and +X
    for s in (-1.0, 1.0):
        sp = _build_rounded_box_mesh(0.18, 0.56, 0.38, bevel=0.05, segs=3, uv_band=(0.04, 0.96, 0.06, 0.34))
        parts.append(_transform_mesh(sp, mat_trs((s * 0.70, -0.22, -0.02))))

    # 5. Twin front flap straps + brass buckle clasps
    for s in (-1.0, 1.0):
        st = _build_rounded_box_mesh(0.14, 0.54, 0.06, bevel=0.018, segs=2, uv_band=(0.06, 0.50, 0.89, 0.96))
        parts.append(_transform_mesh(st, mat_trs((s * 0.34, 0.34, -0.37), (6.0, 0.0, 0.0))))
        bk = _build_rounded_box_mesh(0.18, 0.13, 0.08, bevel=0.02, segs=2, uv_band=(0.64, 0.94, 0.89, 0.96))
        parts.append(_transform_mesh(bk, mat_trs((s * 0.34, 0.16, -0.39))))

    # 6. Top nylon carry handle loop
    h_pts = [
        np.array([-0.22, 0.68,  0.04], dtype=np.float32),
        np.array([-0.16, 0.86,  0.02], dtype=np.float32),
        np.array([ 0.00, 0.92,  0.00], dtype=np.float32),
        np.array([ 0.16, 0.86,  0.02], dtype=np.float32),
        np.array([ 0.22, 0.68,  0.04], dtype=np.float32),
    ]
    parts.append(_build_tube_along_curve(h_pts, [(0.036, 0.048)] * 5, segs=10, cap_ends=True,
                                         uv_band=(0.06, 0.50, 0.89, 0.96)))

    # 7. Twin ergonomic shoulder straps hooking neatly toward Beto's torso shoulders (+Z)
    for s in (-1.0, 1.0):
        sh_pts = [
            np.array([s * 0.46,  0.56, 0.24], dtype=np.float32),
            np.array([s * 0.52,  0.64, 0.44], dtype=np.float32),
            np.array([s * 0.54,  0.42, 0.50], dtype=np.float32),
            np.array([s * 0.52, -0.34, 0.48], dtype=np.float32),
            np.array([s * 0.48, -0.52, 0.24], dtype=np.float32),
        ]
        parts.append(_build_tube_along_curve(sh_pts, [(0.045, 0.095)] * 5, segs=10, cap_ends=True,
                                             uv_band=(0.06, 0.50, 0.89, 0.96)))

    return _concat_meshes(parts)


def build_v6_cafe_mug() -> np.ndarray:
    """
    Sculpted Harbor Café Ceramic Mug (origin at base center `y = 0.0`, height `0.42`, radius `0.18`).
    Includes real hollow ceramic interior, smooth rounded drinking rim, curved C-handle, and latte foam surface!
    UV bands: glazed ceramic + handle [0.04..0.62], creamy latte foam [0.70..0.96].
    """
    parts: List[np.ndarray] = []

    # 1. Thick-walled ceramic cup body (outer profile up to lip, rolling smoothly inside down to bottom!)
    cup_prof = [
        (0.00, 0.00),
        (0.145, 0.00),
        (0.162, 0.025),
        (0.175, 0.08),
        (0.182, 0.22),
        (0.188, 0.39),
        (0.184, 0.418),
        (0.168, 0.425),
        (0.154, 0.412),
        (0.150, 0.34),
        (0.144, 0.07),
        (0.00,  0.06),
    ]
    parts.append(_lathe_smooth(cup_prof, segs=32, v_range=(0.04, 0.62)))

    # 2. Smooth 16-segment cubic-Bezier C-shaped ergonomic ceramic handle attached cleanly on +X side
    hp0 = np.array([0.162, 0.345, 0.0], dtype=np.float32)
    hp1 = np.array([0.360, 0.355, 0.0], dtype=np.float32)
    hp2 = np.array([0.365, 0.085, 0.0], dtype=np.float32)
    hp3 = np.array([0.158, 0.095, 0.0], dtype=np.float32)
    h_steps = 16
    h_centers = [_eval_cubic(hp0, hp1, hp2, hp3, i / h_steps) for i in range(h_steps + 1)]
    parts.append(_build_tube_along_curve(h_centers, [(0.026, 0.036)] * (h_steps + 1), segs=14, cap_ends=True,
                                         uv_band=(0.06, 0.35, 0.06, 0.18)))

    # 3. Gentle convex latte foam crema disk inside cup top (y=0.355..0.372)
    foam_prof = [
        (0.152, 0.355),
        (0.110, 0.366),
        (0.055, 0.372),
        (0.000, 0.374),
    ]
    parts.append(_lathe_smooth(foam_prof, segs=24, v_range=(0.70, 0.96)))

    return _concat_meshes(parts)


def build_v6_rulebook() -> np.ndarray:
    """
    Sculpted Hardcover Copa / Guild Rulebook (origin `(0, 0, 0)`, ~`0.78 x 0.17 x 0.98`, lying flat on XZ).
    Features overhanging beveled leather covers, ribbed curved spine, recessed page block, and silk bookmark ribbon!
    UV bands: navy/gold leather cover+spine [0.04..0.48], ivory page block [0.54..0.80], crimson bookmark [0.86..0.96].
    """
    parts: List[np.ndarray] = []

    # 1. Top & bottom overhanging beveled leather cover boards
    top_cov = _build_rounded_box_mesh(0.76, 0.032, 0.98, bevel=0.012, segs=3, uv_band=(0.04, 0.96, 0.04, 0.48))
    parts.append(_transform_mesh(top_cov, mat_trs((0.02,  0.072, 0.0))))
    parts.append(_transform_mesh(top_cov, mat_trs((0.02, -0.072, 0.0))))

    # 2. Recessed ivory paper page block
    pages = _build_rounded_box_mesh(0.70, 0.118, 0.91, bevel=0.014, segs=2, uv_band=(0.04, 0.96, 0.54, 0.80))
    parts.append(_transform_mesh(pages, mat_trs((0.02, 0.0, 0.0))))

    # 3. Sculpted curved spine wrapping `-X` edge cleanly + 3 raised binding ribs!
    spine_pts = [
        np.array([-0.36, 0.0, -0.485], dtype=np.float32),
        np.array([-0.36, 0.0,  0.000], dtype=np.float32),
        np.array([-0.36, 0.0,  0.485], dtype=np.float32),
    ]
    parts.append(_build_tube_along_curve(spine_pts, [(0.088, 0.058)] * 3, segs=16, cap_ends=True,
                                         uv_band=(0.04, 0.25, 0.04, 0.48)))
    for z_rib in (-0.28, 0.0, 0.28):
        rib_pts = [
            np.array([-0.36, 0.0, z_rib - 0.022], dtype=np.float32),
            np.array([-0.36, 0.0, z_rib + 0.022], dtype=np.float32),
        ]
        parts.append(_build_tube_along_curve(rib_pts, [(0.098, 0.068)] * 2, segs=14, cap_ends=True,
                                             uv_band=(0.47, 0.53, 0.21, 0.27)))

    # 4. Delicate curved crimson silk bookmark ribbon peeking out bottom page edge (+Z)
    bm_pts = [
        np.array([0.08, 0.00, 0.42], dtype=np.float32),
        np.array([0.11, -0.015, 0.53], dtype=np.float32),
        np.array([0.16, -0.032, 0.62], dtype=np.float32),
    ]
    parts.append(_build_tube_along_curve(bm_pts, [(0.008, 0.036), (0.007, 0.038), (0.006, 0.034)],
                                         segs=8, cap_ends=True, uv_band=(0.10, 0.90, 0.87, 0.95)))

    return _concat_meshes(parts)


# Registry of all 16 sculpted V6 OBJ meshes
V6_MESH_BUILDERS = {
    "v6_hair_dante": build_v6_hair_dante,
    "v6_crown_dante": build_v6_crown_dante,
    "v6_hair_nube": build_v6_hair_nube,
    "v6_beanie_nube": build_v6_beanie_nube,
    "v6_hair_beto": build_v6_hair_beto,
    "v6_cap_beto": build_v6_cap_beto,
    "v6_hair_rocco": build_v6_hair_rocco,
    "v6_mustache_rocco": build_v6_mustache_rocco,
    "v6_solar_blade": build_v6_solar_blade,
    "v6_solar_guard": build_v6_solar_guard,
    "v6_crimson_crystal": build_v6_crimson_crystal,
    "v6_gomita_outer": build_v6_gomita_outer,
    "v6_gomita_core": build_v6_gomita_core,
    "v6_backpack_beto": build_v6_backpack_beto,
    "v6_cafe_mug": build_v6_cafe_mug,
    "v6_rulebook": build_v6_rulebook,
}


def _obj_matches_version(obj_path: str) -> bool:
    """Return True iff `obj_path` exists and its header declares `V6_MESH_VERSION`."""
    if not os.path.isfile(obj_path):
        return False
    expected = f"# v6_mesh_version={V6_MESH_VERSION}"
    try:
        with open(obj_path, "r", encoding="utf-8", errors="ignore") as f:
            for _ in range(5):
                line = f.readline()
                if not line:
                    break
                if line.strip() == expected:
                    return True
    except OSError:
        return False
    return False


def generate_all_v6_obj_meshes(force: bool = True, out_dir: str = MESHES_OBJ_DIR) -> Dict[str, str]:
    """
    Generate and save all 16 sculpted smooth-normal Wavefront `.obj` files into `meshes_obj/`.
    Automatically upgrades stale `.obj` files whenever `V6_MESH_VERSION` is bumped, even when `force=False`!
    """
    os.makedirs(out_dir, exist_ok=True)
    paths: Dict[str, str] = {}
    for name, builder in V6_MESH_BUILDERS.items():
        obj_path = os.path.join(out_dir, f"{name}.obj")
        if force or not _obj_matches_version(obj_path):
            arr = builder()
            save_obj_mesh(obj_path, arr, name=name)
        paths[name] = obj_path
    return paths


# ===========================================================================
# 3b. COMPANION UV-BAND TEXTURES FOR MULTI-MATERIAL SCULPTED PROPS
# ===========================================================================
def _make_prop_textures() -> Dict[str, np.ndarray]:
    """Build crisp 512x512 opaque RGBA8 companion textures matching the exact UV bands of our sculpted props."""
    S = 512
    out: Dict[str, np.ndarray] = {}

    # 1. Nube Beanie (coral knit dome [0..0.46], cream ribbed cuff [0.46..0.81], bright gold star [0.81..1.0])
    im = Image.new("RGB", (S, S), (238, 86, 102))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, int(S * 0.46), 12):
        for x in range(0, S, 16):
            d.line((x, y, x + 7, y + 8), fill=(214, 68, 84, 140), width=2)
            d.line((x + 8, y + 8, x + 15, y), fill=(252, 118, 132, 130), width=2)
    d.rectangle((0, int(S * 0.46), S, int(S * 0.81)), fill=(250, 246, 232, 255))
    for x in range(0, S, 18):
        d.rectangle((x, int(S * 0.46), x + 6, int(S * 0.81)), fill=(228, 222, 206, 255))
    d.rectangle((0, int(S * 0.81), S, S), fill=(255, 224, 66, 255))
    d.rectangle((0, int(S * 0.81), S, int(S * 0.89)), fill=(255, 242, 132, 255))
    out["v6_beanie_nube"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    # 2. Beto Cap (forest-olive crown [0..0.50], orange visor & rim [0.50..0.80], cream/orange 'B' badge [0.80..1.0])
    im = Image.new("RGB", (S, S), (66, 106, 56))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, int(S * 0.50), 8):
        d.line((0, y, S, y), fill=(56, 92, 48, 95), width=2)
    d.rectangle((0, int(S * 0.50), S, int(S * 0.80)), fill=(244, 126, 34, 255))
    for y in (int(S * 0.56), int(S * 0.64), int(S * 0.72)):
        for x in range(0, S, 18):
            d.line((x, y, x + 10, y), fill=(255, 174, 88, 190), width=3)
    d.rectangle((0, int(S * 0.80), S, S), fill=(248, 242, 226, 255))
    d.rectangle((14, int(S * 0.82), S - 14, S - 12), outline=(242, 122, 32, 255), width=10)
    out["v6_cap_beto"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    # 3. Beto Backpack (olive body [0..0.39], orange flap [0.39..0.67], sage pouch [0.67..0.86], straps/brass [0.86..1.0])
    im = Image.new("RGB", (S, S), (62, 92, 56))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, int(S * 0.39), 10):
        d.line((0, y, S, y), fill=(52, 78, 46, 100), width=2)
    d.rectangle((0, int(S * 0.39), S, int(S * 0.67)), fill=(242, 122, 32, 255))
    d.rectangle((0, int(S * 0.61), S, int(S * 0.67)), fill=(214, 96, 22, 255))
    d.rectangle((0, int(S * 0.67), S, int(S * 0.86)), fill=(86, 122, 74, 255))
    d.rectangle((48, int(S * 0.72), S - 48, int(S * 0.745)), fill=(44, 52, 46, 255))
    for x in range(54, S - 54, 14):
        d.rectangle((x, int(S * 0.722), x + 6, int(S * 0.742)), fill=(216, 220, 226, 255))
    d.rectangle((0, int(S * 0.86), int(S * 0.58), S), fill=(42, 48, 56, 255))
    d.rectangle((int(S * 0.58), int(S * 0.86), S, S), fill=(238, 194, 66, 255))
    out["v6_backpack_beto"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    # 4. Solar Sword Guard (royal gold wings [0..0.49], ribbed mahogany leather grip [0.49..0.81], gold pommel [0.81..1.0])
    im = Image.new("RGB", (S, S), (252, 206, 62))
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(0, int(S * 0.49)):
        f = y / max(1, int(S * 0.49))
        sh = 1.0 + 0.14 * math.sin(f * math.pi * 2.0)
        c = (min(255, int(248 * sh)), min(255, int(198 * sh)), min(255, int(58 * sh)), 255)
        d.line((0, y, S, y), fill=c, width=1)
    d.rectangle((0, int(S * 0.49), S, int(S * 0.81)), fill=(68, 38, 26, 255))
    for y in range(int(S * 0.50), int(S * 0.80), 22):
        d.line((0, y, S, y), fill=(42, 22, 14, 230), width=5)
        d.line((0, y + 6, S, y + 6), fill=(104, 62, 42, 160), width=3)
    d.rectangle((0, int(S * 0.81), S, S), fill=(246, 192, 48, 255))
    out["v6_solar_guard"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    # 5. Harbor Cafe Mug (ceramic glaze + teal stripe [0..0.66], latte crema foam [0.66..1.0])
    im = Image.new("RGB", (S, S), (248, 244, 236))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((0, int(S * 0.24), S, int(S * 0.36)), fill=(34, 152, 164, 255))
    d.rectangle((0, int(S * 0.22), S, int(S * 0.24)), fill=(238, 178, 62, 255))
    d.rectangle((0, int(S * 0.36), S, int(S * 0.38)), fill=(238, 178, 62, 255))
    d.rectangle((0, int(S * 0.66), S, S), fill=(154, 96, 56, 255))
    d.rectangle((0, int(S * 0.82), S, S), fill=(236, 212, 176, 255))
    out["v6_cafe_mug"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    # 6. Rulebook (royal navy leather + gold filigree [0..0.51], ivory pages [0.51..0.83], crimson ribbon [0.83..1.0])
    im = Image.new("RGB", (S, S), (28, 42, 82))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((28, 22, S - 28, int(S * 0.46)), outline=(242, 198, 66, 255), width=10)
    d.rectangle((46, 38, S - 46, int(S * 0.43)), outline=(242, 198, 66, 180), width=4)
    cx, cy = S // 2, int(S * 0.24)
    d.polygon([(cx, cy - 52), (cx + 42, cy), (cx, cy + 52), (cx - 42, cy)],
              fill=(242, 198, 66, 255), outline=(146, 98, 18, 255), width=4)
    d.rectangle((0, int(S * 0.51), S, int(S * 0.83)), fill=(244, 236, 214, 255))
    for y in range(int(S * 0.52), int(S * 0.83), 7):
        d.line((0, y, S, y), fill=(214, 202, 176, 200), width=2)
    d.rectangle((0, int(S * 0.83), S, S), fill=(212, 36, 48, 255))
    out["v6_rulebook"] = np.array(im.convert("RGBA"), dtype=np.uint8)

    return out


def register_v6_ugc_meshes(eng, force_rebuild: bool = False) -> List[str]:
    """
    Generate/save all 16 sculpted smooth-normal `.obj` files in `demo_1min_v2/v6/meshes_obj/`
    (auto-rebuilding stale `.obj` files whenever `V6_MESH_VERSION` increments),
    load each through `load_obj_or_glb_mesh`, and upload VBO + `(vao_main, vao_sh)` into `eng.meshes`.
    Also overwrites `eng.meshes["r6_torso"]` and `eng.meshes["r6_limb"]` with UV-clean R6 end-cap meshes
    (`build_r6_uv_clean_block_mesh`) and uploads companion prop textures into `eng.tex`.
    """
    obj_paths = generate_all_v6_obj_meshes(force=force_rebuild)
    if not hasattr(eng, "_v6_vbos"):
        eng._v6_vbos = {}

    def _upload_mesh(mname: str, arr: np.ndarray):
        old_pair = eng.meshes.get(mname)
        vbo = eng.ctx.buffer(np.ascontiguousarray(arr, dtype=np.float32).tobytes())
        vao_main = eng.ctx.vertex_array(
            eng.prog_scene,
            [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")],
        )
        vao_sh = eng.ctx.vertex_array(
            eng.prog_shadow,
            [(vbo, "3f 20x", "in_pos")],
        )
        eng._v6_vbos[mname] = vbo
        eng.meshes[mname] = (vao_main, vao_sh)
        if old_pair is not None:
            for old_vao in old_pair:
                try:
                    old_vao.release()
                except Exception:
                    pass

    # Always upgrade `r6_torso` & `r6_limb` with UV-clean end-caps (zero sleeve squares on palms, zero sneakers on hips!)
    if force_rebuild or not getattr(eng, "_v7_r6_uv_clean_registered", False) or "r6_torso" not in eng.meshes or "r6_limb" not in eng.meshes:
        for r6_name, dims in (
            ("r6_torso", (1.98, 1.98, 0.98, 0.088)),
            ("r6_limb",  (0.96, 1.98, 0.96, 0.082)),
        ):
            r6_arr = build_r6_uv_clean_block_mesh(dims[0], dims[1], dims[2], bevel=dims[3], segs=4)
            _upload_mesh(r6_name, r6_arr)
        eng._v7_r6_uv_clean_registered = True

    registered: List[str] = []
    for name, obj_path in obj_paths.items():
        if name in eng.meshes and not force_rebuild:
            registered.append(name)
            continue
        arr = load_obj_or_glb_mesh(obj_path)
        _upload_mesh(name, arr)
        registered.append(name)

    if hasattr(eng, "_upload_tex") and hasattr(eng, "tex"):
        prop_tex = _make_prop_textures()
        for tkey, rgba in prop_tex.items():
            if tkey not in eng.tex or force_rebuild:
                eng.tex[tkey] = eng._upload_tex(rgba, repeat=False, mipmap=True)

    return registered


# ===========================================================================
# 4. 1024x1024 HD ROBLOX CLOTHING LIBRARY (ALL CAST + CROWD 0..7)
# ===========================================================================
def _hd_fabric_canvas(
    size: int,
    base_rgb: Tuple[int, int, int],
    weave: str = "cotton",
    fold_amp: float = 0.055,
    seed: int = 1,
) -> Image.Image:
    """
    Create a crisp `1024x1024` RGBA8 fabric base with subtle textile micro-weave,
    soft anatomical drape shading folds, and zero ugly vertical jail-stripes.
    """
    y = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, size, dtype=np.float32)[None, :]

    # Soft studio chest/limb lighting gradient + natural drape folds near lower hem & waist
    grad = 1.03 + 0.055 * (1.0 - y) - 0.075 * (x * x)
    fold1 = fold_amp * np.sin(x * math.pi * 2.5 + 0.4 * seed) * np.exp(-((y - 0.74) / 0.16) ** 2)
    fold2 = (fold_amp * 0.55) * np.cos((x * 2.0 + y * 1.4) * math.pi) * np.exp(-((y - 0.34) / 0.22) ** 2)

    # Subtle fabric weave pattern
    yi = np.arange(size, dtype=np.float32)[:, None]
    xi = np.arange(size, dtype=np.float32)[None, :]
    if weave == "denim":
        tex = 0.022 * np.sin((xi + yi) * (2.0 * math.pi / 6.0)) + 0.010 * np.cos(xi * (2.0 * math.pi / 4.0))
    elif weave == "fleece":
        tex = 0.016 * np.sin(xi * 0.7) * np.cos(yi * 0.7) + 0.010 * np.sin((xi - yi) * 0.35)
    elif weave == "velvet":
        tex = 0.024 * np.sin(y * math.pi * 3.0) + 0.010 * np.cos(x * math.pi * 4.0)
    elif weave == "satin":
        tex = 0.032 * np.exp(-((x + 0.25) / 0.38) ** 2) * (1.0 - 0.4 * y)
    else:  # tailored cotton
        tex = 0.012 * np.sin(xi * (2.0 * math.pi / 5.0)) * np.sin(yi * (2.0 * math.pi / 5.0))

    mul = np.clip(grad + fold1 + fold2 + tex, 0.72, 1.18)
    arr = np.empty((size, size, 3), dtype=np.uint8)
    for ch in range(3):
        arr[:, :, ch] = np.clip(base_rgb[ch] * mul, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def _apply_hd_edge_ao(img: Image.Image, strength: float = 0.13) -> np.ndarray:
    """Bake crisp subtle Roblox R6 bevel-border Ambient Occlusion into a 1024x1024 opaque RGBA8 array."""
    arr = np.array(img.convert("RGBA"), dtype=np.float32)
    h, w, _ = arr.shape
    x = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    y = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    edge = np.maximum(np.abs(x) ** 8, np.abs(y) ** 8)
    ao = 1.0 - strength * edge
    arr[:, :, :3] = np.clip(arr[:, :, :3] * ao[:, :, None], 0.0, 255.0)
    arr[:, :, 3] = 255.0
    return arr.astype(np.uint8)


def _draw_stitch(d: ImageDraw.Draw, p0: Tuple[float, float], p1: Tuple[float, float],
                 color: Tuple[int, int, int, int], dash: float = 16.0, gap: float = 11.0, width: int = 3):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    dist = math.hypot(dx, dy)
    if dist < 1.0:
        return
    ux, uy = dx / dist, dy / dist
    step = dash + gap
    pos = 0.0
    while pos < dist:
        e = min(dist, pos + dash)
        d.line((p0[0] + ux * pos, p0[1] + uy * pos, p0[0] + ux * e, p0[1] + uy * e), fill=color, width=width)
        pos += step


def _draw_button_hd(d: ImageDraw.Draw, cx: float, cy: float, r: float,
                    fill=(235, 204, 86, 255), rim=(108, 76, 20, 255)):
    d.ellipse((cx - r + 2, cy - r + 4, cx + r + 2, cy + r + 4), fill=(10, 12, 18, 95))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill, outline=rim, width=max(3, int(r * 0.22)))
    # Glossy upper crescent + twin stitch holes
    d.ellipse((cx - r * 0.52, cy - r * 0.56, cx + r * 0.16, cy - r * 0.06), fill=(255, 255, 255, 130))
    hr = max(2.0, r * 0.16)
    for ox in (-r * 0.26, r * 0.26):
        d.ellipse((cx + ox - hr, cy - hr, cx + ox + hr, cy + hr), fill=rim)


def _draw_zipper_hd(d: ImageDraw.Draw, x: float, y0: float, y1: float,
                    tape_col=(36, 40, 48, 255), metal_col=(196, 204, 216, 255), step: int = 12):
    d.rectangle((x - 10, y0, x + 10, y1), fill=tape_col)
    for idx, yy in enumerate(range(int(y0) + 4, int(y1) - 4, step)):
        off = -4 if (idx % 2 == 0) else 1
        d.rectangle((x + off, yy, x + off + 5, yy + 6), fill=metal_col)


def _draw_star_2d(d: ImageDraw.Draw, cx: float, cy: float, r_out: float, r_in: float,
                  fill, outline=None, width: int = 6):
    pts = []
    for i in range(10):
        a = math.radians(-90.0 + i * 36.0)
        r = r_out if (i % 2 == 0) else r_in
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=fill)
    if outline:
        d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def _draw_hd_hand(d: ImageDraw.Draw, S: int, y_start: float, skin_rgb: Tuple[int, int, int]):
    """Clean Roblox R6 hand region with subtle wrist shadow and knuckle warmth."""
    ys = int(S * y_start)
    d.rectangle((0, ys, S, S), fill=(*skin_rgb, 255))
    # Subtle soft cuff drop shadow across top of hand
    for dy in range(28):
        a = int(72 * (1.0 - dy / 28.0))
        d.line((0, ys + dy, S, ys + dy), fill=(84, 54, 38, a), width=1)
    # Subtle warm fingertip tint near bottom
    sh_c = tuple(max(0, c - 14) for c in skin_rgb) + (110,)
    d.rectangle((0, int(S * 0.94), S, S), fill=sh_c)


def _draw_hd_sneaker(
    d: ImageDraw.Draw,
    S: int,
    upper_rgb: Tuple[int, int, int],
    accent_rgb: Tuple[int, int, int],
    sole_rgb: Tuple[int, int, int] = (246, 248, 252),
    lace_rgb: Tuple[int, int, int] = (250, 252, 255),
    y_top: float = 0.72,
):
    """Crisp high-resolution Roblox sneaker with padded collar, stitched overlays, shoelaces, eyelets & rubber sole."""
    yt = int(S * y_top)
    ys_sole = int(S * 0.895)
    dark_up = tuple(max(0, c - 36) for c in upper_rgb) + (255,)
    hi_up = tuple(min(255, c + 28) for c in upper_rgb) + (255,)

    # Main sneaker upper + padded ankle collar
    d.rectangle((0, yt, S, ys_sole), fill=(*upper_rgb, 255))
    d.rectangle((0, yt, S, yt + 24), fill=dark_up)
    d.rectangle((0, yt + 24, S, yt + 40), fill=(*accent_rgb, 255))

    # Side contour panels & racing stripe
    d.polygon([(0, yt + 84), (S * 0.30, yt + 52), (S * 0.30, ys_sole), (0, ys_sole)], fill=dark_up)
    d.polygon([(S, yt + 84), (S * 0.70, yt + 52), (S * 0.70, ys_sole), (S, ys_sole)], fill=dark_up)
    d.line((0, yt + 116, S * 0.28, yt + 82), fill=(*accent_rgb, 255), width=18)
    d.line((S, yt + 116, S * 0.72, yt + 82), fill=(*accent_rgb, 255), width=18)

    # Crisp center shoe tongue + 4 criss-cross laces + metallic eyelets!
    tx0, tx1 = int(S * 0.33), int(S * 0.67)
    d.rounded_rectangle((tx0, yt + 14, tx1, ys_sole - 8), radius=24, fill=(*lace_rgb, 255), outline=dark_up, width=5)
    for k in range(4):
        ly = yt + 40 + k * 32
        # Eyelets
        d.ellipse((tx0 - 16, ly - 9, tx0 + 2, ly + 9), fill=(214, 220, 228, 255), outline=(42, 46, 56, 255), width=3)
        d.ellipse((tx1 - 2, ly - 9, tx1 + 16, ly + 9), fill=(214, 220, 228, 255), outline=(42, 46, 56, 255), width=3)
        # Laces with subtle drop shadow
        d.line((tx0 + 6, ly + 4, tx1 - 6, ly + 4), fill=(150, 158, 174, 210), width=12)
        d.line((tx0 + 6, ly, tx1 - 6, ly), fill=(*lace_rgb, 255), width=10)

    # Stitched mudguard & sculpted vulcanized rubber sole + tread notches
    _draw_stitch(d, (24, ys_sole - 18), (tx0 - 18, ys_sole - 18), hi_up, dash=14, gap=10, width=3)
    _draw_stitch(d, (tx1 + 18, ys_sole - 18), (S - 24, ys_sole - 18), hi_up, dash=14, gap=10, width=3)
    d.rectangle((0, ys_sole, S, S), fill=(*sole_rgb, 255))
    d.rectangle((0, ys_sole, S, ys_sole + 10), fill=(192, 198, 210, 255))
    d.rectangle((0, ys_sole + 26, S, ys_sole + 36), fill=(*accent_rgb, 255))
    # Bottom tread groove band
    d.rectangle((0, int(S * 0.965), S, S), fill=(170, 176, 188, 255))
    for tx in range(16, S, 42):
        d.rectangle((tx, int(S * 0.968), tx + 22, S), fill=(134, 140, 152, 255))


def _paint_metallic_gold_panel(img: Image.Image, poly_pts: Sequence[Tuple[float, float]],
                               border_col=(138, 92, 16, 255), border_w: int = 12):
    """Render a brushed directional metallic gold armor plate clipped cleanly to `poly_pts`."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly_pts, fill=255)

    # Diagonal brushed metallic sheen band (authentic polished golden armor!)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    diag = nx * 0.72 + ny * 0.68
    sheen = 0.24 * np.exp(-((diag - 0.42) / 0.14) ** 2) + 0.14 * np.exp(-((diag - 0.88) / 0.10) ** 2)
    brush = 0.024 * np.sin(xx * 0.8 + yy * 0.15)
    base = np.clip(0.84 + sheen + brush - 0.16 * ((nx - 0.5) ** 2 * 2.2), 0.56, 1.18)

    plate = np.empty((h, w, 3), dtype=np.uint8)
    plate[:, :, 0] = np.clip(242 * base, 0, 255).astype(np.uint8)
    plate[:, :, 1] = np.clip(190 * base + 22 * sheen, 0, 255).astype(np.uint8)
    plate[:, :, 2] = np.clip(48 * base + 60 * sheen, 0, 255).astype(np.uint8)
    img.paste(Image.fromarray(plate, mode="RGB"), (0, 0), mask)

    d = ImageDraw.Draw(img, "RGBA")
    d.line(list(poly_pts) + [poly_pts[0]], fill=border_col, width=border_w, joint="curve")


def generate_v6_hd_clothing() -> Dict[str, np.ndarray]:
    """
    Generate high-resolution `1024x1024` RGBA8 Roblox R6 clothing textures for ALL characters
    and crowd members expected by `roblox_r6_engine.py`:
      - Cast: `kiro`, `dante`, `beto`, `nube`, `rocco` (+ `mia`, `vex` for full engine safety)
      - Crowd: `crowd_torso_0..7`, `crowd_arm_0..7`, `crowd_leg`
        AND aliased `crowd_0..7_torso`, `crowd_0..7_arm`, `crowd_0..7_leg`!
    """
    S = 1024
    out: Dict[str, np.ndarray] = {}

    # -----------------------------------------------------------------------
    # 1. KIRO — Tailored Charcoal Streetwear Jacket + Crisp Tee + Black Denim + Red/White High-Tops
    # -----------------------------------------------------------------------
    k_jkt = (34, 39, 49)
    k_lapel = (46, 53, 66, 255)
    k_tee = (245, 247, 251, 255)
    k_red = (214, 38, 48, 255)
    k_skin = (252, 217, 184)

    img = _hd_fabric_canvas(S, k_jkt, weave="cotton", fold_amp=0.055, seed=1)
    d = ImageDraw.Draw(img, "RGBA")
    # Crisp pearl-white inner crew-neck tee + collar ribbing
    d.rectangle((S * 0.30, 0, S * 0.70, S * 0.89), fill=k_tee)
    d.arc((S * 0.35, -S * 0.11, S * 0.65, S * 0.145), 0, 180, fill=(214, 220, 232, 255), width=18)
    d.arc((S * 0.36, -S * 0.10, S * 0.64, S * 0.135), 0, 180, fill=(182, 190, 206, 255), width=5)
    # Iconic minimalist tilted crimson-and-white streetwear diamond logo on inner tee
    d.polygon([(S * 0.50, S * 0.30), (S * 0.585, S * 0.42), (S * 0.50, S * 0.54), (S * 0.415, S * 0.42)], fill=k_red)
    d.polygon([(S * 0.50, S * 0.365), (S * 0.54, S * 0.42), (S * 0.50, S * 0.475), (S * 0.46, S * 0.42)], fill=k_tee)
    # Tailored jacket lapels with crisp top-stitching + metallic silver zipper tracks!
    d.polygon([(S * 0.22, 0), (S * 0.31, 0), (S * 0.31, S * 0.46), (S * 0.18, S * 0.32)], fill=k_lapel)
    d.polygon([(S * 0.78, 0), (S * 0.69, 0), (S * 0.69, S * 0.46), (S * 0.82, S * 0.32)], fill=k_lapel)
    _draw_stitch(d, (S * 0.21, 14), (S * 0.19, S * 0.31), (96, 106, 124, 210), dash=14, gap=10, width=3)
    _draw_stitch(d, (S * 0.79, 14), (S * 0.81, S * 0.31), (96, 106, 124, 210), dash=14, gap=10, width=3)
    _draw_zipper_hd(d, S * 0.30, 0, S * 0.89)
    _draw_zipper_hd(d, S * 0.70, 0, S * 0.89)
    # Angled welt pockets with subtle highlight & top-stitching + crimson pocket tab
    for sx in (-1, 1):
        px0 = S * 0.08 if sx < 0 else S * 0.92
        px1 = S * 0.24 if sx < 0 else S * 0.76
        d.line((px0, S * 0.78, px1, S * 0.65), fill=(18, 22, 29, 255), width=16)
        d.line((px0, S * 0.77, px1, S * 0.64), fill=(66, 74, 90, 255), width=6)
        _draw_stitch(d, (px0, S * 0.75), (px1, S * 0.62), (96, 106, 126, 200), dash=12, gap=9, width=3)
    d.rectangle((S * 0.17, S * 0.68, S * 0.21, S * 0.70), fill=k_red)
    # Ribbed waist hem
    d.rectangle((0, S * 0.885, S, S), fill=(24, 28, 36, 255))
    for rx in range(0, S, 18):
        d.line((rx, S * 0.89, rx, S), fill=(42, 48, 60, 190), width=4)
    out["kiro_torso"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, k_jkt, weave="cotton", fold_amp=0.045, seed=2)
    d = ImageDraw.Draw(img, "RGBA")
    # Subtle shoulder seam stitch + crimson cuff accent + ribbed knit cuff + warm hand
    _draw_stitch(d, (0, S * 0.09), (S, S * 0.09), (74, 82, 98, 200), dash=16, gap=12, width=3)
    d.rectangle((0, S * 0.645, S, S * 0.695), fill=k_red)
    d.rectangle((0, S * 0.695, S, S * 0.76), fill=(22, 26, 34, 255))
    for rx in range(0, S, 18):
        d.line((rx, S * 0.70, rx, S * 0.76), fill=(44, 50, 64, 180), width=4)
    _draw_hd_hand(d, S, 0.76, k_skin)
    out["kiro_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (42, 46, 58), weave="denim", fold_amp=0.05, seed=3)
    d = ImageDraw.Draw(img, "RGBA")
    # Denim seams, front pocket arcs, rivets & knee whiskers
    d.line((S * 0.50, 0, S * 0.50, S * 0.72), fill=(26, 30, 40, 255), width=8)
    _draw_stitch(d, (S * 0.485, 16), (S * 0.485, S * 0.71), (92, 100, 118, 200), dash=14, gap=10, width=3)
    d.arc((S * 0.03, S * 0.03, S * 0.36, S * 0.27), 0, 96, fill=(84, 92, 110, 255), width=7)
    d.arc((S * 0.64, S * 0.03, S * 0.97, S * 0.27), 84, 180, fill=(84, 92, 110, 255), width=7)
    for rx in (S * 0.34, S * 0.66):
        d.ellipse((rx - 8, S * 0.16 - 8, rx + 8, S * 0.16 + 8), fill=(198, 174, 116, 255))
    # Detailed crimson-and-white high-top sneakers!
    _draw_hd_sneaker(d, S, upper_rgb=(198, 36, 46), accent_rgb=(245, 247, 251), sole_rgb=(246, 248, 252))
    out["kiro_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 2. DANTE — Welded Brushed-Gold Solar Armor + Pearl Gambeson + Crimson Sun Crest
    # -----------------------------------------------------------------------
    d_white = (244, 240, 230)
    d_skin = (245, 212, 179)

    img = _hd_fabric_canvas(S, d_white, weave="satin", fold_amp=0.04, seed=10)
    d = ImageDraw.Draw(img, "RGBA")
    # Quilted diamond gambeson stitching visible at collar & lower sides
    for k in range(-S, S * 2, 72):
        d.line((k, 0, k + S, S), fill=(214, 206, 192, 130), width=3)
        d.line((k, S, k + S, 0), fill=(214, 206, 192, 130), width=3)
    # Heavy welded brushed-gold metallic breastplate!
    breast_poly = [
        (S * 0.06, S * 0.07), (S * 0.94, S * 0.07),
        (S * 0.87, S * 0.69), (S * 0.50, S * 0.80), (S * 0.13, S * 0.69),
    ]
    _paint_metallic_gold_panel(img, breast_poly, border_col=(142, 92, 16, 255), border_w=14)
    d = ImageDraw.Draw(img, "RGBA")
    # Embossed pectoral bevel highlight plate + center ridge line + perimeter rivets!
    d.polygon([(S * 0.14, S * 0.13), (S * 0.86, S * 0.13), (S * 0.79, S * 0.37), (S * 0.21, S * 0.37)],
              fill=(255, 224, 98, 125))
    d.line((S * 0.50, S * 0.10, S * 0.50, S * 0.78), fill=(168, 114, 22, 220), width=8)
    for rx, ry in [(0.11, 0.12), (0.89, 0.12), (0.14, 0.38), (0.86, 0.38), (0.18, 0.64), (0.82, 0.64)]:
        _draw_button_hd(d, S * rx, S * ry, 14, fill=(255, 228, 110, 255), rim=(132, 86, 16, 255))
    # Radiant Crimson-Gold Solar Medallion Crest in center
    d.ellipse((S * 0.37, S * 0.23, S * 0.63, S * 0.49), fill=(208, 32, 38, 255), outline=(255, 236, 128, 255), width=16)
    d.ellipse((S * 0.39, S * 0.25, S * 0.61, S * 0.47), outline=(126, 22, 24, 255), width=6)
    _draw_star_2d(d, S * 0.50, S * 0.36, S * 0.105, S * 0.046, fill=(255, 238, 126, 255), outline=(168, 108, 18, 255), width=5)
    # Heavy royal crimson belt + gilded solar buckle
    d.rectangle((0, S * 0.79, S, S * 0.935), fill=(156, 26, 32, 255))
    _draw_stitch(d, (16, S * 0.81), (S - 16, S * 0.81), (242, 198, 72, 210), dash=16, gap=10, width=4)
    _draw_stitch(d, (16, S * 0.915), (S - 16, S * 0.915), (242, 198, 72, 210), dash=16, gap=10, width=4)
    d.rounded_rectangle((S * 0.38, S * 0.77, S * 0.62, S * 0.955), radius=24,
                        fill=(252, 206, 62, 255), outline=(126, 82, 14, 255), width=12)
    d.rounded_rectangle((S * 0.42, S * 0.805, S * 0.58, S * 0.92), radius=12,
                        fill=(196, 34, 38, 255), outline=(255, 236, 134, 255), width=6)
    out["dante_torso"] = _apply_hd_edge_ao(img, 0.13)

    img = _hd_fabric_canvas(S, d_white, weave="satin", fold_amp=0.04, seed=11)
    # Shoulder golden plate + forearm heavy riveted golden gauntlet!
    _paint_metallic_gold_panel(img, [(0, 0), (S, 0), (S, S * 0.27), (0, S * 0.27)], border_w=10)
    _paint_metallic_gold_panel(img, [(0, S * 0.48), (S, S * 0.48), (S, S * 0.76), (0, S * 0.76)], border_w=12)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.27, S, S * 0.30), fill=(186, 30, 36, 255))
    d.rectangle((0, S * 0.45, S, S * 0.485), fill=(186, 30, 36, 255))
    for rx in (0.16, 0.50, 0.84):
        _draw_button_hd(d, S * rx, S * 0.55, 13, fill=(255, 232, 122, 255), rim=(132, 86, 16, 255))
        _draw_button_hd(d, S * rx, S * 0.70, 13, fill=(255, 232, 122, 255), rim=(132, 86, 16, 255))
    _draw_hd_hand(d, S, 0.76, d_skin)
    out["dante_arm"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, (238, 234, 224), weave="satin", fold_amp=0.04, seed=12)
    # Heavy welded 8kg golden greaves + knee guard plate + armored bronze boots!
    _paint_metallic_gold_panel(img, [(0, S * 0.49), (S, S * 0.49), (S, S * 0.90), (0, S * 0.90)], border_w=12)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.46, S, S * 0.515), fill=(196, 32, 38, 255))
    # Sculpted knee cop shield
    d.rounded_rectangle((S * 0.22, S * 0.48, S * 0.78, S * 0.65), radius=34,
                        fill=(255, 220, 88, 255), outline=(136, 88, 16, 255), width=10)
    for rx in (0.18, 0.82):
        _draw_button_hd(d, S * rx, S * 0.76, 12, fill=(255, 232, 122, 255), rim=(128, 82, 14, 255))
    d.rectangle((0, S * 0.90, S, S), fill=(112, 74, 18, 255))
    d.rectangle((0, S * 0.90, S, S * 0.92), fill=(252, 214, 86, 255))
    out["dante_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 3. BETO — Olive & Orange Varsity Jacket + 'B' Patch + Backpack Straps + Cargo Pants + Orange Kicks
    # -----------------------------------------------------------------------
    b_olive = (62, 92, 56)
    b_org = (240, 122, 32, 255)
    b_cream = (246, 240, 226, 255)
    b_skin = (240, 199, 161)

    img = _hd_fabric_canvas(S, b_olive, weave="fleece", fold_amp=0.055, seed=20)
    d = ImageDraw.Draw(img, "RGBA")
    # Warm cream inner henley tee + dual orange varsity placket trim
    d.rectangle((S * 0.40, 0, S * 0.60, S * 0.89), fill=b_cream)
    d.rectangle((S * 0.375, 0, S * 0.415, S * 0.89), fill=b_org)
    d.rectangle((S * 0.585, 0, S * 0.625, S * 0.89), fill=b_org)
    _draw_stitch(d, (S * 0.365, 16), (S * 0.365, S * 0.87), (248, 240, 224, 195), dash=14, gap=10, width=3)
    _draw_stitch(d, (S * 0.635, 16), (S * 0.635, S * 0.87), (248, 240, 224, 195), dash=14, gap=10, width=3)
    # Brushed gold varsity snap buttons
    for by in (0.16, 0.31, 0.46, 0.61, 0.76):
        _draw_button_hd(d, S * 0.50, S * by, 20, fill=(246, 200, 60, 255), rim=(44, 64, 38, 255))
    # Embroidered chenille varsity 'B' patch on left chest
    d.rounded_rectangle((S * 0.11, S * 0.21, S * 0.34, S * 0.45), radius=34, fill=b_org, outline=b_cream, width=14)
    f_b = _load_font(_FONT_HEAVY, 178)
    d.text((S * 0.225, S * 0.325), "B", font=f_b, fill=(255, 252, 242, 255), anchor="mm")
    # Glossy lime-green jelly pin badge on right chest!
    d.ellipse((S * 0.68, S * 0.26, S * 0.84, S * 0.42), fill=(96, 236, 94, 255), outline=(28, 96, 38, 255), width=12)
    d.ellipse((S * 0.71, S * 0.29, S * 0.77, S * 0.34), fill=(234, 255, 220, 210))
    # Backpack harness straps over shoulders with brass buckles!
    for sx0, sx1 in ((0.03, 0.105), (0.895, 0.97)):
        d.rectangle((S * sx0, 0, S * sx1, S * 0.87), fill=(40, 46, 54, 255))
        _draw_stitch(d, (S * (sx0 + 0.015), 14), (S * (sx0 + 0.015), S * 0.86), (86, 96, 110, 200), dash=14, gap=10, width=3)
        d.rounded_rectangle((S * (sx0 + 0.008), S * 0.52, S * (sx1 - 0.008), S * 0.59), radius=8,
                            fill=(238, 192, 62, 255), outline=(92, 68, 18, 255), width=5)
    # Angled welt pockets + striped ribbed varsity waistband
    d.line((S * 0.13, S * 0.79, S * 0.31, S * 0.67), fill=b_org, width=16)
    d.line((S * 0.87, S * 0.79, S * 0.69, S * 0.67), fill=b_org, width=16)
    d.rectangle((0, S * 0.885, S, S), fill=b_org)
    d.rectangle((0, S * 0.925, S, S * 0.96), fill=b_cream)
    for rx in range(0, S, 18):
        d.line((rx, S * 0.89, rx, S), fill=(186, 86, 18, 90), width=3)
    out["beto_torso"] = _apply_hd_edge_ao(img, 0.13)

    img = _hd_fabric_canvas(S, (236, 228, 208), weave="fleece", fold_amp=0.05, seed=21)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.635, S, S * 0.755), fill=b_org)
    d.rectangle((0, S * 0.675, S, S * 0.715), fill=(62, 92, 56, 255))
    for rx in range(0, S, 18):
        d.line((rx, S * 0.64, rx, S * 0.75), fill=(176, 84, 18, 85), width=3)
    _draw_hd_hand(d, S, 0.755, b_skin)
    out["beto_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (80, 72, 58), weave="cotton", fold_amp=0.055, seed=22)
    d = ImageDraw.Draw(img, "RGBA")
    # Cargo bellows pockets with flap & wooden button + reinforced knee stitch
    d.rounded_rectangle((S * 0.12, S * 0.27, S * 0.88, S * 0.52), radius=22,
                        fill=(68, 60, 48, 255), outline=(44, 38, 30, 255), width=8)
    d.rounded_rectangle((S * 0.12, S * 0.27, S * 0.88, S * 0.35), radius=16,
                        fill=(86, 76, 62, 255), outline=(44, 38, 30, 255), width=7)
    _draw_button_hd(d, S * 0.50, S * 0.31, 15, fill=(196, 154, 72, 255), rim=(44, 38, 30, 255))
    _draw_stitch(d, (S * 0.15, S * 0.495), (S * 0.85, S * 0.495), (122, 110, 92, 200), dash=14, gap=10, width=3)
    _draw_hd_sneaker(d, S, upper_rgb=(238, 118, 28), accent_rgb=(62, 92, 56), sole_rgb=(250, 248, 240))
    out["beto_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 4. NUBE — Teal & Coral Star Hoodie + Drawstrings + Kangaroo Pocket + Teal High-Tops
    # -----------------------------------------------------------------------
    n_teal = (24, 154, 164)
    n_coral = (246, 96, 108, 255)
    n_white = (246, 250, 254, 255)
    n_skin = (252, 219, 194)

    img = _hd_fabric_canvas(S, n_teal, weave="fleece", fold_amp=0.055, seed=30)
    d = ImageDraw.Draw(img, "RGBA")
    # Crisp dynamic diagonal coral + white streetwear colorblock stripe
    d.polygon([(0, S * 0.55), (S, S * 0.43), (S, S * 0.64), (0, S * 0.76)], fill=n_coral)
    d.polygon([(0, S * 0.53), (S, S * 0.41), (S, S * 0.435), (0, S * 0.555)], fill=n_white)
    # Plush ribbed white hoodie collar + metallic eyelets + sunny-yellow drawstrings + aglets!
    d.rounded_rectangle((S * 0.28, -S * 0.03, S * 0.72, S * 0.155), radius=64,
                        fill=n_white, outline=(16, 102, 112, 255), width=12)
    for gx, sign in ((0.41, -1), (0.59, 1)):
        d.ellipse((S * gx - 14, S * 0.12 - 14, S * gx + 14, S * 0.12 + 14),
                  fill=(196, 208, 218, 255), outline=(24, 62, 72, 255), width=4)
        # Curved yellow hoodie drawstring + metal aglet tip
        pts_s = [(S * gx, S * 0.125), (S * (gx + sign * 0.012), S * 0.24), (S * (gx - sign * 0.008), S * 0.34)]
        d.line(pts_s, fill=(14, 78, 86, 120), width=20, joint="curve")
        d.line(pts_s, fill=(255, 228, 86, 255), width=14, joint="curve")
        ex, ey = pts_s[-1]
        d.rounded_rectangle((ex - 9, ey - 4, ex + 9, ey + 24), radius=6, fill=(238, 242, 248, 255), outline=(42, 54, 64, 255), width=3)
    # Embroidered double star chest emblem!
    _draw_star_2d(d, S * 0.50, S * 0.47, S * 0.165, S * 0.074, fill=(255, 252, 238, 255), outline=(16, 88, 98, 255), width=14)
    _draw_star_2d(d, S * 0.50, S * 0.47, S * 0.088, S * 0.040, fill=(255, 216, 62, 255))
    # Cozy kangaroo hoodie pocket with slanted entry cutouts & top-stitching
    d.rounded_rectangle((S * 0.21, S * 0.70, S * 0.79, S * 0.90), radius=42,
                        fill=(18, 128, 140, 255), outline=(12, 86, 96, 255), width=10)
    _draw_stitch(d, (S * 0.24, S * 0.72), (S * 0.76, S * 0.72), (164, 238, 244, 200), dash=14, gap=10, width=3)
    d.line((S * 0.21, S * 0.75, S * 0.26, S * 0.89), fill=(10, 68, 76, 255), width=12)
    d.line((S * 0.79, S * 0.75, S * 0.74, S * 0.89), fill=(10, 68, 76, 255), width=12)
    # Ribbed white waist hem
    d.rectangle((0, S * 0.915, S, S), fill=n_white)
    for rx in range(0, S, 18):
        d.line((rx, S * 0.92, rx, S), fill=(214, 224, 232, 190), width=4)
    out["nube_torso"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, n_teal, weave="fleece", fold_amp=0.045, seed=31)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.33, S, S * 0.44), fill=n_coral)
    d.rectangle((0, S * 0.315, S, S * 0.33), fill=n_white)
    d.rectangle((0, S * 0.66, S, S * 0.755), fill=n_white)
    for rx in range(0, S, 18):
        d.line((rx, S * 0.665, rx, S * 0.75), fill=(214, 224, 232, 180), width=4)
    _draw_hd_hand(d, S, 0.755, n_skin)
    out["nube_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (46, 64, 96), weave="denim", fold_amp=0.05, seed=32)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, 0, S, S * 0.28), fill=(58, 78, 118, 255))
    d.rectangle((0, S * 0.28, S, S * 0.31), fill=n_coral)
    _draw_stitch(d, (S * 0.50, S * 0.32), (S * 0.50, S * 0.71), (112, 136, 174, 180), dash=14, gap=10, width=3)
    _draw_hd_sneaker(d, S, upper_rgb=(26, 178, 188), accent_rgb=(246, 98, 108), sole_rgb=(250, 252, 255))
    out["nube_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 5. MAESTRO ROCCO — Burgundy & Gold Ceremonial Guild Master Coat + Leather Dress Boots
    # -----------------------------------------------------------------------
    r_burg = (112, 22, 34)
    r_gold = (242, 196, 62, 255)
    r_cream = (246, 238, 220, 255)
    r_skin = (240, 199, 166)

    img = _hd_fabric_canvas(S, r_burg, weave="velvet", fold_amp=0.06, seed=40)
    d = ImageDraw.Draw(img, "RGBA")
    # Crisp pleated cream ascot V-collar + gold-piped structured lapels
    d.polygon([(S * 0.30, 0), (S * 0.70, 0), (S * 0.50, S * 0.38)], fill=r_cream)
    for k in (-3, -1, 1, 3):
        d.line((S * 0.50 + k * 24, 0, S * 0.50 + k * 8, S * 0.34), fill=(214, 202, 178, 170), width=4)
    d.line([(S * 0.29, 0), (S * 0.50, S * 0.39), (S * 0.71, 0)], fill=r_gold, width=16)
    # Center ornate gold placket + 3 braided frog clasps with gleaming gold buttons!
    d.rectangle((S * 0.465, S * 0.36, S * 0.535, S), fill=(224, 174, 48, 255))
    for by in (0.44, 0.59, 0.74):
        d.line((S * 0.26, S * by, S * 0.74, S * by), fill=r_gold, width=22)
        d.line((S * 0.26, S * by, S * 0.74, S * by), fill=(168, 118, 24, 210), width=5)
        _draw_button_hd(d, S * 0.26, S * by, 26, fill=(255, 224, 96, 255), rim=(128, 86, 18, 255))
        _draw_button_hd(d, S * 0.74, S * by, 26, fill=(255, 224, 96, 255), rim=(128, 86, 18, 255))
    # Dark mahogany leather belt + engraved gold Guild buckle
    d.rectangle((0, S * 0.85, S, S * 0.945), fill=(56, 28, 22, 255))
    d.rounded_rectangle((S * 0.40, S * 0.835, S * 0.60, S * 0.96), radius=18,
                        fill=r_gold, outline=(112, 74, 16, 255), width=10)
    d.rounded_rectangle((S * 0.44, S * 0.865, S * 0.56, S * 0.93), radius=8, fill=(56, 28, 22, 255))
    out["rocco_torso"] = _apply_hd_edge_ao(img, 0.13)

    img = _hd_fabric_canvas(S, r_burg, weave="velvet", fold_amp=0.05, seed=41)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.625, S, S * 0.745), fill=r_gold)
    d.rectangle((0, S * 0.665, S, S * 0.705), fill=(154, 34, 46, 255))
    for rx in (0.28, 0.50, 0.72):
        _draw_button_hd(d, S * rx, S * 0.685, 14, fill=(255, 228, 108, 255), rim=(118, 76, 18, 255))
    _draw_hd_hand(d, S, 0.745, r_skin)
    out["rocco_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (44, 38, 42), weave="cotton", fold_amp=0.05, seed=42)
    d = ImageDraw.Draw(img, "RGBA")
    # Tailored vertical trouser crease + subtle gold side braid + polished leather boots
    d.line((S * 0.50, 0, S * 0.50, S * 0.71), fill=(62, 54, 60, 180), width=6)
    d.rectangle((0, S * 0.71, S, S * 0.93), fill=(66, 38, 24, 255))
    d.rectangle((0, S * 0.71, S, S * 0.74), fill=r_gold)
    _draw_stitch(d, (24, S * 0.84), (S - 24, S * 0.84), (118, 76, 48, 210), dash=14, gap=10, width=4)
    d.rectangle((0, S * 0.93, S, S), fill=(34, 20, 14, 255))
    out["rocco_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 6. MIA & VEX (Full parity with roblox_r6_engine._SKINS at 1024x1024!)
    # -----------------------------------------------------------------------
    img = _hd_fabric_canvas(S, (24, 38, 84), weave="satin", fold_amp=0.05, seed=50)
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(S * 0.25, 0), (S * 0.75, 0), (S * 0.50, S * 0.42)], fill=(238, 246, 255, 255))
    d.line([(S * 0.25, 0), (S * 0.50, S * 0.42), (S * 0.75, 0)], fill=(138, 214, 255, 255), width=18)
    d.polygon([(S * 0.50, S * 0.26), (S * 0.57, S * 0.35), (S * 0.50, S * 0.44), (S * 0.43, S * 0.35)],
              fill=(86, 232, 255, 255), outline=(245, 252, 255, 255), width=10)
    for by in (0.52, 0.66):
        _draw_button_hd(d, S * 0.34, S * by, 20, fill=(226, 238, 252, 255), rim=(20, 34, 72, 255))
        _draw_button_hd(d, S * 0.66, S * by, 20, fill=(226, 238, 252, 255), rim=(20, 34, 72, 255))
    d.rectangle((0, S * 0.78, S, S * 0.87), fill=(16, 26, 58, 255))
    d.rounded_rectangle((S * 0.42, S * 0.76, S * 0.58, S * 0.89), radius=14,
                        fill=(216, 234, 252, 255), outline=(92, 218, 255, 255), width=8)
    d.rectangle((0, S * 0.94, S, S), fill=(112, 224, 255, 255))
    out["mia_torso"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, (26, 42, 92), weave="satin", fold_amp=0.04, seed=51)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.63, S, S * 0.74), fill=(236, 245, 255, 255))
    d.rectangle((0, S * 0.67, S, S * 0.70), fill=(92, 218, 255, 255))
    _draw_hd_hand(d, S, 0.74, (252, 228, 214))
    out["mia_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (20, 30, 62), weave="cotton", fold_amp=0.05, seed=52)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.61, S, S), fill=(236, 245, 255, 255))
    d.rectangle((0, S * 0.61, S, S * 0.67), fill=(92, 218, 255, 255))
    d.rectangle((0, S * 0.92, S, S), fill=(26, 40, 78, 255))
    out["mia_leg"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, (28, 24, 38), weave="cotton", fold_amp=0.05, seed=60)
    d = ImageDraw.Draw(img, "RGBA")
    d.polygon([(S * 0.09, 0), (S * 0.28, 0), (S * 0.91, S * 0.84), (S * 0.72, S * 0.84)], fill=(48, 36, 68, 255))
    d.polygon([(S * 0.91, 0), (S * 0.72, 0), (S * 0.09, S * 0.84), (S * 0.28, S * 0.84)], fill=(48, 36, 68, 255))
    d.line([(S * 0.18, S * 0.16), (S * 0.82, S * 0.66)], fill=(176, 74, 255, 255), width=22)
    d.line([(S * 0.82, S * 0.16), (S * 0.18, S * 0.66)], fill=(176, 74, 255, 255), width=22)
    d.rectangle((0, S * 0.81, S, S * 0.93), fill=(18, 14, 26, 255))
    d.rounded_rectangle((S * 0.37, S * 0.82, S * 0.63, S * 0.92), radius=12, fill=(162, 64, 248, 255))
    out["vex_torso"] = _apply_hd_edge_ao(img, 0.12)

    img = _hd_fabric_canvas(S, (30, 26, 42), weave="cotton", fold_amp=0.04, seed=61)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.56, S, S * 0.74), fill=(158, 62, 244, 255))
    _draw_hd_hand(d, S, 0.74, (244, 214, 192))
    out["vex_arm"] = _apply_hd_edge_ao(img, 0.11)

    img = _hd_fabric_canvas(S, (24, 20, 34), weave="cotton", fold_amp=0.05, seed=62)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((0, S * 0.66, S, S * 0.72), fill=(166, 68, 250, 255))
    d.rectangle((0, S * 0.72, S, S), fill=(16, 14, 24, 255))
    out["vex_leg"] = _apply_hd_edge_ao(img, 0.12)

    # -----------------------------------------------------------------------
    # 7. CROWD 0..7 (8 Varied 1024x1024 Roblox Streetwear & Academy Outfits!)
    #    Populates BOTH `crowd_torso_{i}` / `crowd_arm_{i}` / `crowd_leg` (roblox_r6_engine.py)
    #    AND `crowd_{i}_torso` / `crowd_{i}_arm` / `crowd_{i}_leg`!
    # -----------------------------------------------------------------------
    crowd_specs = [
        # (main_rgb, trim_rgb, pants_rgb, shoe_rgb, style)
        ((198, 42, 48),  (244, 246, 250), (44, 52, 68),  (204, 44, 52),  "hoodie"),   # 0: Red Hoodie
        ((38, 128, 78),  (244, 246, 250), (48, 56, 66),  (42, 138, 86),  "hoodie"),   # 1: Emerald Hoodie
        ((232, 168, 34), (38, 42, 54),    (46, 50, 62),  (228, 152, 30), "jacket"),   # 2: Gold Varsity
        ((38, 108, 186), (244, 246, 250), (40, 52, 74),  (44, 114, 192), "jacket"),   # 3: Royal Jacket
        ((42, 46, 58),   (220, 44, 52),   (36, 40, 50),  (214, 44, 52),  "jacket"),   # 4: Midnight Street
        ((134, 86, 178), (248, 242, 254), (54, 48, 70),  (144, 92, 188), "hoodie"),   # 5: Lavender Hoodie
        ((28, 146, 156), (242, 248, 250), (42, 54, 68),  (32, 154, 164), "track"),    # 6: Teal Track Top
        ((158, 34, 58),  (238, 198, 82),  (40, 38, 48),  (58, 42, 34),   "blazer"),   # 7: Academy Blazer
    ]
    for idx, (mc, tc, pc, sc, style) in enumerate(crowd_specs):
        img = _hd_fabric_canvas(S, mc, weave="fleece" if style == "hoodie" else "cotton", fold_amp=0.05, seed=70 + idx)
        d = ImageDraw.Draw(img, "RGBA")
        if style == "hoodie":
            d.arc((S * 0.29, -S * 0.12, S * 0.71, S * 0.16), 0, 180, fill=(*tc, 235), width=20)
            d.line((S * 0.42, S * 0.14, S * 0.415, S * 0.40), fill=(*tc, 255), width=14)
            d.line((S * 0.58, S * 0.14, S * 0.585, S * 0.40), fill=(*tc, 255), width=14)
            d.rounded_rectangle((S * 0.21, S * 0.60, S * 0.79, S * 0.88), radius=34, outline=(*tc, 210), width=10)
            _draw_stitch(d, (S * 0.24, S * 0.625), (S * 0.76, S * 0.625), (*tc, 180), dash=14, gap=10, width=3)
            d.rectangle((0, S * 0.90, S, S), fill=tuple(max(0, c - 26) for c in mc) + (255,))
        elif style == "blazer":
            d.polygon([(S * 0.30, 0), (S * 0.70, 0), (S * 0.50, S * 0.40)], fill=(246, 248, 252, 255))
            d.polygon([(S * 0.46, S * 0.05), (S * 0.54, S * 0.05), (S * 0.50, S * 0.37)], fill=(*tc, 255))
            d.line([(S * 0.29, 0), (S * 0.50, S * 0.41), (S * 0.71, 0)], fill=(*tc, 255), width=12)
            for by in (0.50, 0.66):
                _draw_button_hd(d, S * 0.50, S * by, 18, fill=(*tc, 255), rim=(96, 68, 22, 255))
            d.rectangle((0, S * 0.88, S, S), fill=(*tc, 255))
        elif style == "track":
            d.rectangle((S * 0.47, 0, S * 0.53, S * 0.90), fill=(*tc, 255))
            _draw_zipper_hd(d, S * 0.50, 0, S * 0.90)
            d.line((S * 0.08, S * 0.24, S * 0.92, S * 0.24), fill=(*tc, 235), width=18)
            d.rectangle((0, S * 0.89, S, S), fill=(26, 34, 42, 255))
        else:  # open streetwear jacket
            d.rectangle((S * 0.31, 0, S * 0.69, S * 0.89), fill=(*tc, 255))
            _draw_zipper_hd(d, S * 0.31, 0, S * 0.89)
            _draw_zipper_hd(d, S * 0.69, 0, S * 0.89)
            d.rectangle((0, S * 0.89, S, S), fill=(26, 30, 38, 255))
        t_arr = _apply_hd_edge_ao(img, 0.12)
        out[f"crowd_torso_{idx}"] = t_arr
        out[f"crowd_{idx}_torso"] = t_arr

        aimg = _hd_fabric_canvas(S, mc, weave="cotton", fold_amp=0.045, seed=90 + idx)
        ad = ImageDraw.Draw(aimg, "RGBA")
        ad.rectangle((0, S * 0.66, S, S * 0.745), fill=(*tc, 255))
        _draw_hd_hand(ad, S, 0.745, k_skin)
        a_arr = _apply_hd_edge_ao(aimg, 0.11)
        out[f"crowd_arm_{idx}"] = a_arr
        out[f"crowd_{idx}_arm"] = a_arr

        limg = _hd_fabric_canvas(S, pc, weave="denim", fold_amp=0.05, seed=110 + idx)
        ld = ImageDraw.Draw(limg, "RGBA")
        ld.line((S * 0.50, 0, S * 0.50, S * 0.72), fill=(24, 28, 38, 220), width=7)
        ld.rounded_rectangle((S * 0.14, S * 0.30, S * 0.86, S * 0.50), radius=18, outline=(86, 96, 114, 175), width=6)
        _draw_hd_sneaker(ld, S, upper_rgb=sc, accent_rgb=tc, sole_rgb=(246, 248, 252))
        l_arr = _apply_hd_edge_ao(limg, 0.12)
        out[f"crowd_{idx}_leg"] = l_arr
        if idx == 0:
            out["crowd_leg"] = l_arr

    return out


# ===========================================================================
# 5. SAFE PBR-LITE QUEUE WRAPPER & V6 CHARACTER / PROP RENDERING HELPERS
# ===========================================================================
_QUEUE_MAT_MODE_CACHE: Dict[type, bool] = {}


def _queue_v6(
    eng,
    mesh: str,
    model: np.ndarray,
    color=(1.0, 1.0, 1.0, 1.0),
    tex=None,
    uv_scale=(1.0, 1.0),
    emissive: float = 0.0,
    spec_str: float = 0.22,
    spec_pow: float = 32.0,
    unlit: bool = False,
    cast_shadow: bool = True,
    alpha: bool = False,
    double_sided: bool = False,
    mat_mode: MaterialMode = MaterialMode.SMOOTH_PLASTIC,
):
    """
    Safely invoke `eng.queue(...)`, automatically forwarding `mat_mode=MaterialMode.*`
    when `eng.queue` accepts it (V6 engine) and cleanly falling back when it does not (V2/V4 engine).
    """
    eng_cls = type(eng)
    supports_mat = _QUEUE_MAT_MODE_CACHE.get(eng_cls)
    if supports_mat is None:
        try:
            sig = inspect.signature(eng.queue)
            supports_mat = ("mat_mode" in sig.parameters) or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            )
        except Exception:
            supports_mat = False
        _QUEUE_MAT_MODE_CACHE[eng_cls] = supports_mat

    if supports_mat:
        eng.queue(
            mesh, model,
            color=color, tex=tex, uv_scale=uv_scale,
            emissive=emissive, spec_str=spec_str, spec_pow=spec_pow,
            unlit=unlit, cast_shadow=cast_shadow, alpha=alpha,
            double_sided=double_sided, mat_mode=mat_mode,
        )
    else:
        eng.queue(
            mesh, model,
            color=color, tex=tex, uv_scale=uv_scale,
            emissive=emissive, spec_str=spec_str, spec_pow=spec_pow,
            unlit=unlit, cast_shadow=cast_shadow, alpha=alpha,
            double_sided=double_sided,
        )


def _ensure_registered(eng):
    if hasattr(eng, "meshes") and "v6_hair_dante" not in eng.meshes:
        register_v6_ugc_meshes(eng)


def draw_v6_headgear(
    eng,
    char_id: str,
    head_m: np.ndarray,
    t: float,
    vel_y: float = 0.0,
    face_pop: float = 0.0,
    pose_h_oy: float = 0.0,
):
    """
    Draw V6 sculpted hair & headgear for any cast character.
    - Preserves Kiro's exact raised Fedora (`y=0.365, pitch=-9.5`) so his eyes stay 100% clear!
    - Keeps all front bangs strictly above eyebrow line so V5 chibi faces are NEVER obscured!
    """
    _ensure_registered(eng)
    hair_tex = eng.tex.get("hair") if hasattr(eng, "tex") else None

    if char_id == "kiro":
        fed_pop = 1.0 + (math.sin(face_pop * math.pi) * 0.05 if face_pop > 0.001 else 0.0)
        fed_lift = max(0.0, min(0.16, -vel_y * 0.025)) + max(0.0, pose_h_oy * 0.65)
        fed_pitch = -9.5 - max(-5.0, min(7.0, vel_y * 1.6))
        fed_m = head_m @ mat_trs(
            (0.0, 0.365 + (fed_pop - 1.0) * 0.35 + fed_lift, -0.02),
            (fed_pitch, 0.0, -4.0),
            (1.03 * fed_pop, 1.0, 1.03 * fed_pop),
        )
        _queue_v6(
            eng, "fedora", fed_m,
            color=(0.14, 0.15, 0.19, 1.0), spec_str=0.34, spec_pow=40.0,
            double_sided=True, mat_mode=MaterialMode.FABRIC,
        )
        _queue_v6(
            eng, "fedora_band", fed_m,
            color=(0.82, 0.13, 0.17, 1.0), spec_str=0.30, spec_pow=36.0,
            mat_mode=MaterialMode.FABRIC,
        )

    elif char_id == "dante":
        _queue_v6(
            eng, "v6_hair_dante", head_m,
            color=(0.98, 0.78, 0.22, 1.0), tex=hair_tex,
            spec_str=0.54, spec_pow=54.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
        cr_m = head_m @ mat_trs((0.0, 0.70, 0.00), (-8.0, 0.0, 0.0), (1.06, 1.06, 1.06))
        _queue_v6(
            eng, "v6_crown_dante", cr_m,
            color=(1.0, 0.84, 0.24, 1.0), emissive=0.22,
            spec_str=0.92, spec_pow=64.0, mat_mode=MaterialMode.METAL,
        )

    elif char_id == "nube":
        _queue_v6(
            eng, "v6_hair_nube", head_m,
            color=(0.16, 0.78, 0.80, 1.0), tex=hair_tex,
            spec_str=0.44, spec_pow=50.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
        beanie_tex = eng.tex.get("v6_beanie_nube") if hasattr(eng, "tex") else None
        _queue_v6(
            eng, "v6_beanie_nube", head_m,
            color=(1.0, 1.0, 1.0, 1.0) if beanie_tex is not None else (0.94, 0.36, 0.42, 1.0),
            tex=beanie_tex, spec_str=0.24, spec_pow=28.0,
            mat_mode=MaterialMode.FABRIC,
        )

    elif char_id == "beto":
        _queue_v6(
            eng, "v6_hair_beto", head_m,
            color=(0.34, 0.20, 0.12, 1.0), tex=hair_tex,
            spec_str=0.32, spec_pow=40.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
        cap_tex = eng.tex.get("v6_cap_beto") if hasattr(eng, "tex") else None
        _queue_v6(
            eng, "v6_cap_beto", head_m,
            color=(1.0, 1.0, 1.0, 1.0) if cap_tex is not None else (0.28, 0.44, 0.24, 1.0),
            tex=cap_tex, spec_str=0.24, spec_pow=30.0,
            mat_mode=MaterialMode.FABRIC,
        )

    elif char_id == "rocco":
        _queue_v6(
            eng, "v6_hair_rocco", head_m,
            color=(0.86, 0.88, 0.92, 1.0), tex=hair_tex,
            spec_str=0.34, spec_pow=42.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
        _queue_v6(
            eng, "v6_mustache_rocco", head_m @ mat_trs((0.0, -0.135, 0.675)),
            color=(0.94, 0.95, 0.98, 1.0),
            spec_str=0.24, spec_pow=32.0, mat_mode=MaterialMode.FABRIC,
        )

    elif char_id == "mia":
        hc = (0.18, 0.24, 0.52, 1.0)
        if "hair_sora" in eng.meshes:
            _queue_v6(eng, "hair_sora", head_m, color=hc, tex=hair_tex, spec_str=0.45, spec_pow=54.0,
                      mat_mode=MaterialMode.SMOOTH_PLASTIC)
        if "hair_sora_pony" in eng.meshes:
            pony_m = head_m @ mat_trs((0.0, 0.42, -0.66), (math.cos(t * 3.1) * 4.0 - vel_y * 2.5, math.sin(t * 4.2) * 8.0, 0.0))
            _queue_v6(eng, "hair_sora_pony", pony_m, color=hc, tex=hair_tex, spec_str=0.45,
                      mat_mode=MaterialMode.SMOOTH_PLASTIC)

    elif char_id == "vex":
        if "hair_spiky" in eng.meshes:
            _queue_v6(eng, "hair_spiky", head_m, color=(0.24, 0.12, 0.42, 1.0), tex=hair_tex, spec_str=0.45,
                      mat_mode=MaterialMode.SMOOTH_PLASTIC)


def draw_v6_torso_accessories(
    eng,
    char_id: str,
    torso_pivot: np.ndarray,
    cape_dyn: float,
    t: float,
    extra_scarf: bool = False,
):
    """Draw V6 sculpted torso accessories (scarves, Beto's beveled backpack, Dante's cape & pauldrons, Rocco's cape)."""
    _ensure_registered(eng)

    if char_id == "kiro":
        sc_m = torso_pivot @ mat_trs((0.0, 1.96, 0.02))
        if "red_scarf" in eng.meshes:
            _queue_v6(eng, "red_scarf", sc_m, color=(0.78, 0.11, 0.15, 1.0),
                      spec_str=0.20, mat_mode=MaterialMode.FABRIC)
        if "quad" in eng.meshes and hasattr(eng, "tex") and "r_badge" in eng.tex:
            _queue_v6(
                eng, "quad", sc_m @ mat_trs((0.39, -0.96, 0.665), (0.0, 0.0, 0.0), (0.34, 0.34, 1.0)),
                color=(1.0, 1.0, 1.0, 1.0), tex=eng.tex["r_badge"],
                cast_shadow=False, alpha=True, mat_mode=MaterialMode.FABRIC,
            )

    elif char_id == "beto":
        bp_m = torso_pivot @ mat_trs((0.0, 1.08, -0.74))
        bp_tex = eng.tex.get("v6_backpack_beto") if hasattr(eng, "tex") else None
        _queue_v6(
            eng, "v6_backpack_beto", bp_m,
            color=(1.0, 1.0, 1.0, 1.0) if bp_tex is not None else (0.26, 0.38, 0.24, 1.0),
            tex=bp_tex, spec_str=0.24, spec_pow=30.0,
            mat_mode=MaterialMode.FABRIC,
        )

    elif char_id == "dante":
        cm = torso_pivot @ mat_trs((0.0, 1.92, -0.54), (cape_dyn + 2.0, 0.0, 0.0))
        if "box" in eng.meshes:
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -1.42, -0.06), (0.0, 0.0, 0.0), (2.26, 2.86, 0.11)),
                      color=(0.76, 0.12, 0.16, 1.0), spec_str=0.22, mat_mode=MaterialMode.FABRIC)
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -2.78, -0.04), (0.0, 0.0, 0.0), (2.28, 0.22, 0.14)),
                      color=(1.0, 0.80, 0.22, 1.0), emissive=0.35, spec_str=0.88, mat_mode=MaterialMode.METAL)
            for sx in (-1.16, 1.16):
                _queue_v6(
                    eng, "box", torso_pivot @ mat_trs((sx, 1.98, 0.0), (0.0, 0.0, -sx * 16.0), (0.82, 0.34, 1.24)),
                    color=(0.98, 0.78, 0.20, 1.0), spec_str=0.92, spec_pow=64.0,
                    mat_mode=MaterialMode.METAL,
                )
        # Sculpted glowing crimson crystal pauldron pins (replacing legacy spheres!)
        for sx in (-1.16, 1.16):
            _queue_v6(
                eng, "v6_crimson_crystal",
                torso_pivot @ mat_trs((sx * 1.16, 2.04, 0.44), (0.0, 0.0, -sx * 14.0), (0.62, 0.62, 0.56)),
                color=(1.0, 0.20, 0.22, 1.0), emissive=1.25, spec_str=0.96, spec_pow=72.0,
                mat_mode=MaterialMode.NEON,
            )

    elif char_id == "rocco":
        cm = torso_pivot @ mat_trs((0.0, 1.90, -0.52), (max(6.0, cape_dyn * 0.7), 0.0, 0.0))
        if "box" in eng.meshes:
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -1.35, -0.06), (0.0, 0.0, 0.0), (2.22, 2.72, 0.10)),
                      color=(0.46, 0.08, 0.14, 1.0), spec_str=0.20, mat_mode=MaterialMode.FABRIC)
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -2.62, -0.04), (0.0, 0.0, 0.0), (2.24, 0.20, 0.14)),
                      color=(0.98, 0.80, 0.24, 1.0), spec_str=0.80, mat_mode=MaterialMode.METAL)

    elif char_id == "mia":
        cm = torso_pivot @ mat_trs((0.0, 1.88, -0.52), (cape_dyn, 0.0, 0.0))
        if "box" in eng.meshes:
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -1.35, -0.06), (0.0, 0.0, 0.0), (2.14, 2.70, 0.10)),
                      color=(0.10, 0.18, 0.42, 1.0), spec_str=0.22, mat_mode=MaterialMode.FABRIC)
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -2.62, -0.04), (0.0, 0.0, 0.0), (2.16, 0.16, 0.13)),
                      color=(0.44, 0.90, 1.0, 1.0), emissive=0.55, mat_mode=MaterialMode.NEON)
            for sx in (-1.04, 1.04):
                _queue_v6(eng, "box", torso_pivot @ mat_trs((sx, 1.96, 0.0), (0.0, 0.0, -sx * 10.0), (0.60, 0.22, 1.08)),
                          color=(0.86, 0.93, 0.99, 1.0), spec_str=0.82, mat_mode=MaterialMode.METAL)
        if extra_scarf and "red_scarf" in eng.meshes:
            _queue_v6(eng, "red_scarf", torso_pivot @ mat_trs((0.0, 1.96, 0.02)),
                      color=(0.80, 0.12, 0.16, 1.0), spec_str=0.20, mat_mode=MaterialMode.FABRIC)

    elif char_id == "vex":
        if "scarf" in eng.meshes:
            _queue_v6(eng, "scarf", torso_pivot @ mat_trs((0.0, 1.98, 0.02)),
                      color=(0.48, 0.18, 0.78, 1.0), spec_str=0.26, mat_mode=MaterialMode.FABRIC)
        if "box" in eng.meshes:
            cm = torso_pivot @ mat_trs((0.0, 1.84, -0.50), (cape_dyn + 3.0, 0.0, 0.0))
            _queue_v6(eng, "box", cm @ mat_trs((0.0, -1.20, -0.05), (0.0, 0.0, 0.0), (1.96, 2.38, 0.08)),
                      color=(0.14, 0.10, 0.22, 1.0), mat_mode=MaterialMode.FABRIC)


def draw_v6_prop(
    eng,
    prop_kind: str,
    hand_m: np.ndarray,
    arm_m: Optional[np.ndarray],
    pose,
    scale: float,
    t: float,
) -> Tuple[float, float, float]:
    """
    Draw V6 sculpted hero props with PBR-Lite MaterialModes and return exact world `(x, y, z)` position.
    Supports: `"solar_sword"`, `"solar_hilt_only"`, `"gomita_150g"`, `"crimson_crystal_180g"`,
    `"mic_staff"`, plus optional `"cafe_mug"` and `"rulebook"`.
    """
    _ensure_registered(eng)
    hand_pos = (float(hand_m[0, 3]), float(hand_m[1, 3]), float(hand_m[2, 3]))
    prop_oy = float(getattr(pose, "prop_oy", 0.0)) if pose is not None else 0.0
    guard_tex = eng.tex.get("v6_solar_guard") if hasattr(eng, "tex") else None

    if prop_kind == "solar_sword":
        _queue_v6(
            eng, "v6_solar_guard", hand_m,
            color=(1.0, 1.0, 1.0, 1.0) if guard_tex is not None else (0.98, 0.78, 0.22, 1.0),
            tex=guard_tex, spec_str=0.90, spec_pow=62.0,
            mat_mode=MaterialMode.METAL,
        )
        # Faceted 180g Crimson Crystal visibly seated inside the crossguard bezel socket!
        cryst_em = 1.65 + 0.25 * math.sin(t * 5.2)
        _queue_v6(
            eng, "v6_crimson_crystal", hand_m @ mat_trs((0.0, 0.50, 0.0), (0.0, 0.0, 0.0), (1.06, 1.06, 1.14)),
            color=(1.0, 0.16, 0.22, 1.0), emissive=cryst_em,
            spec_str=0.98, spec_pow=76.0, mat_mode=MaterialMode.NEON,
        )
        _queue_v6(
            eng, "v6_solar_blade", hand_m @ mat_trs((0.0, 0.78, 0.0)),
            color=(1.0, 0.80, 0.26, 1.0), emissive=1.18,
            spec_str=0.96, spec_pow=72.0, mat_mode=MaterialMode.METAL,
        )
        return hand_pos

    if prop_kind == "solar_hilt_only":
        _queue_v6(
            eng, "v6_solar_guard", hand_m,
            color=(1.0, 1.0, 1.0, 1.0) if guard_tex is not None else (0.94, 0.74, 0.20, 1.0),
            tex=guard_tex, spec_str=0.84, spec_pow=54.0,
            mat_mode=MaterialMode.METAL,
        )
        # Post-swap 150g Gomita jammed into the empty crystal socket!
        sq = 1.0 + math.sin(t * 11.0) * 0.08
        gm = hand_m @ mat_trs((0.0, 0.56, 0.04), (0.0, t * 38.0, 0.0), (0.48 / math.sqrt(sq), 0.48 * sq, 0.48 / math.sqrt(sq)))
        _queue_v6(
            eng, "v6_gomita_core", gm,
            color=(0.78, 1.0, 0.52, 1.0), emissive=1.55,
            spec_str=0.90, mat_mode=MaterialMode.NEON,
        )
        _queue_v6(
            eng, "v6_gomita_outer", gm,
            color=(0.30, 0.96, 0.46, 0.82), emissive=0.58,
            spec_str=0.96, spec_pow=74.0, alpha=True,
            mat_mode=MaterialMode.GLASS_JELLY,
        )
        return hand_pos

    if prop_kind == "gomita_150g":
        palm_m = (arm_m @ mat_trs((0.0, -1.46, 0.34))) if arm_m is not None else hand_m
        px_w = float(palm_m[0, 3])
        py_w = float(palm_m[1, 3]) + prop_oy * scale
        pz_w = float(palm_m[2, 3])
        toss_sq = 1.0 + math.sin(t * 10.0) * 0.07 + min(0.22, abs(prop_oy) * 0.18)
        s_xz = (0.54 * scale) / math.sqrt(toss_sq)
        s_y = (0.54 * scale) * toss_sq
        g_mat = mat_trs((px_w, py_w, pz_w), (0.0, t * 28.0, 0.0), (s_xz, s_y, s_xz))
        _queue_v6(
            eng, "v6_gomita_core", g_mat,
            color=(0.80, 1.0, 0.54, 1.0), emissive=1.65,
            spec_str=0.92, mat_mode=MaterialMode.NEON,
        )
        _queue_v6(
            eng, "v6_gomita_outer", g_mat,
            color=(0.28, 0.96, 0.44, 0.78), emissive=0.55,
            spec_str=0.96, spec_pow=76.0, alpha=True,
            mat_mode=MaterialMode.GLASS_JELLY,
        )
        return (px_w, py_w, pz_w)

    if prop_kind == "crimson_crystal_180g":
        palm_m = (arm_m @ mat_trs((0.0, -1.46, 0.34))) if arm_m is not None else hand_m
        px_w = float(palm_m[0, 3])
        py_w = float(palm_m[1, 3]) + prop_oy * scale
        pz_w = float(palm_m[2, 3])
        c_sc = 1.35 * scale
        cm = mat_trs((px_w, py_w, pz_w), (10.0, t * 42.0, 0.0), (c_sc, c_sc, c_sc))
        cryst_em = 1.75 + 0.30 * math.sin(t * 5.8)
        _queue_v6(
            eng, "v6_crimson_crystal", cm,
            color=(1.0, 0.14, 0.22, 1.0), emissive=cryst_em,
            spec_str=0.98, spec_pow=80.0, mat_mode=MaterialMode.NEON,
        )
        return (px_w, py_w, pz_w)

    if prop_kind == "mic_staff":
        if "cyl" in eng.meshes:
            _queue_v6(
                eng, "cyl", hand_m @ mat_trs((0.0, 0.45, 0.0), (0.0, 0.0, 0.0), (0.14, 1.48, 0.14)),
                color=(0.96, 0.78, 0.24, 1.0), spec_str=0.88, spec_pow=58.0,
                mat_mode=MaterialMode.METAL,
            )
            _queue_v6(
                eng, "cyl", hand_m @ mat_trs((0.0, 1.06, 0.0), (0.0, 0.0, 0.0), (0.22, 0.12, 0.22)),
                color=(1.0, 0.84, 0.30, 1.0), spec_str=0.92, spec_pow=64.0,
                mat_mode=MaterialMode.METAL,
            )
        if "sphere" in eng.meshes:
            _queue_v6(
                eng, "sphere", hand_m @ mat_trs((0.0, 1.26, 0.0), (0.0, 0.0, 0.0), (0.40, 0.44, 0.40)),
                color=(0.24, 0.27, 0.35, 1.0), emissive=0.18, spec_str=0.82, spec_pow=56.0,
                mat_mode=MaterialMode.METAL,
            )
        if "torus" in eng.meshes:
            _queue_v6(
                eng, "torus", hand_m @ mat_trs((0.0, 1.26, 0.0), (90.0, 0.0, 0.0), (0.94, 0.94, 0.94)),
                color=(1.0, 0.84, 0.28, 1.0), emissive=0.25, spec_str=0.90,
                mat_mode=MaterialMode.METAL,
            )
        return hand_pos

    if prop_kind == "cafe_mug":
        mug_tex = eng.tex.get("v6_cafe_mug") if hasattr(eng, "tex") else None
        _queue_v6(
            eng, "v6_cafe_mug", hand_m @ mat_trs((0.0, -0.15, 0.10), (-75.0, 0.0, 0.0), (1.15, 1.15, 1.15)),
            color=(1.0, 1.0, 1.0, 1.0) if mug_tex is not None else (0.96, 0.94, 0.90, 1.0),
            tex=mug_tex, spec_str=0.72, spec_pow=54.0,
            mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
        return hand_pos

    if prop_kind == "rulebook":
        rb_tex = eng.tex.get("v6_rulebook") if hasattr(eng, "tex") else None
        _queue_v6(
            eng, "v6_rulebook", hand_m @ mat_trs((0.0, 0.12, 0.16), (-60.0, 0.0, 0.0), (0.95, 0.95, 0.95)),
            color=(1.0, 1.0, 1.0, 1.0) if rb_tex is not None else (0.16, 0.24, 0.46, 1.0),
            tex=rb_tex, spec_str=0.32, spec_pow=36.0,
            mat_mode=MaterialMode.FABRIC,
        )
        return hand_pos

    return hand_pos


# ---------------------------------------------------------------------------
# 5b. CLEAN V7 CROWD RENDERER (UV-CLEAN R6 + MATERIALMODE + ZERO HAIR/HAT CLIP!)
# ---------------------------------------------------------------------------
def _ease_quad_out(x: float) -> float:
    x = 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)
    return 1.0 - (1.0 - x) * (1.0 - x)


def _ease_expo_out(x: float) -> float:
    x = 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)
    return 1.0 if x >= 1.0 else 1.0 - math.pow(2.0, -10.0 * x)


def _ease_back_out(x: float, s: float = 1.3) -> float:
    x = 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)
    u = x - 1.0
    return 1.0 + (s + 1.0) * (u * u * u) + s * (u * u)


def draw_crowd_member_v7(eng, idx: int, c: dict, t: float, hype: float = 1.0):
    """
    Drop-in V7 replacement for `roblox_r6_engine.draw_crowd_member_v3`:
      - Uses UV-clean `r6_torso` & `r6_limb` (pure skin palms, clean shoulders & hip tops!).
      - Tags clothing/hats with `MaterialMode.FABRIC` and heads/hair with `MaterialMode.SMOOTH_PLASTIC`.
      - Uses per-spectator `crowd_{si}_leg` (matched sneakers!) when available in `eng.cloth`.
      - Strictly non-clipping V6 sculpted hair + hat pairings (ZERO legacy hair poking through caps/fedoras!).
    """
    _ensure_registered(eng)
    x, y, z = c["pos"]
    ph = float(c.get("phase", 0.0))
    beh = idx % 5

    air_y = 0.0
    tp, ty, tr = 0.0, 0.0, 0.0
    hp, hy, hr = 0.0, 0.0, 0.0
    lax, laz = -10.0, -8.0
    rax, raz = -10.0, 8.0
    llx, rlx = 0.0, 0.0

    if beh == 0:
        cy = (t * (2.2 + 0.6 * hype) + ph) % 1.0
        clap = _ease_expo_out(min(1.0, cy / 0.25)) if cy < 0.5 else (1.0 - _ease_quad_out((cy - 0.5) / 0.5))
        tp = 4.0
        lax, rax = -74.0, -74.0
        laz = 24.0 - clap * 14.0
        raz = -24.0 + clap * 14.0
        hp = -3.0 * clap
    elif beh == 1:
        cy = (t * (1.8 + 0.5 * hype) + ph) % 1.0
        pump = _ease_back_out(min(1.0, cy / 0.28), s=1.3) if cy < 0.55 else (1.0 - _ease_quad_out((cy - 0.55) / 0.45))
        air_y = max(0.0, pump) * 0.14 * hype
        tp = -4.0 * pump
        lax, laz = 14.0, -14.0
        rax, raz = -70.0 - pump * 84.0, 18.0 + pump * 10.0
    elif beh == 2:
        cy = (t * (0.72 + 0.22 * hype) + ph * 0.37) % 1.0
        if cy < 0.14:
            tp = 12.0 * (cy / 0.14)
            lax, rax = -28.0, -28.0
        elif cy < 0.48:
            u = (cy - 0.14) / 0.34
            arc = math.sin(u * math.pi)
            air_y = arc * 0.52 * hype
            tp = -8.0 * arc
            lax, laz = -146.0 * arc - 20.0, -26.0 * arc - 8.0
            rax, raz = -146.0 * arc - 20.0, 26.0 * arc + 8.0
            llx, rlx = -18.0 * arc, 14.0 * arc
        else:
            lax, laz, rax, raz = -18.0, -10.0, -18.0, 10.0
    elif beh == 3:
        tp = 14.0 + math.sin(t * 1.9 + ph) * 2.0
        hy = math.sin(t * 1.1 + ph) * 14.0
        hp = -10.0
        lax, laz = -52.0, -12.0
        rax, raz = -46.0, 12.0
    else:
        side_dir = 1.0 if (idx % 2 == 0) else -1.0
        cy = (t * 1.2 + ph) % 1.0
        act = _ease_back_out(min(1.0, cy / 0.25), s=1.2) if cy < 0.6 else (1.0 - _ease_quad_out((cy - 0.6) / 0.4))
        ty = side_dir * 22.0
        hy = side_dir * (12.0 + act * 6.0)
        rax, raz = -24.0 - act * 54.0, 18.0 + act * 14.0
        lax, laz = -12.0, -10.0

    root = mat_trs((x, y + air_y, z), (0.0, float(c.get("yaw", 0.0)), 0.0), (0.94, 0.94, 0.94))
    torso_p = root @ mat_trs((0.0, 2.0, 0.0), (tp, ty, tr))
    si = int(c.get("shirt_idx", idx)) % 8
    skin_rgb = c.get("skin", (0.98, 0.85, 0.73))
    head_c = (float(skin_rgb[0]), float(skin_rgb[1]), float(skin_rgb[2]), 1.0)

    cloth = getattr(eng, "cloth", {})
    torso_tex = cloth.get(f"crowd_torso_{si}") or cloth.get(f"crowd_{si}_torso")
    arm_tex = cloth.get(f"crowd_arm_{si}") or cloth.get(f"crowd_{si}_arm")
    leg_tex = cloth.get(f"crowd_{si}_leg") or cloth.get("crowd_leg")

    _queue_v6(
        eng, "r6_torso", torso_p @ mat_trs((0.0, 1.0, 0.0)),
        color=(1.0, 1.0, 1.0, 1.0), tex=torso_tex,
        spec_str=0.18, spec_pow=32.0, mat_mode=MaterialMode.FABRIC,
    )
    for sx, lx in ((-1, llx), (1, rlx)):
        leg_m = torso_p @ mat_trs((sx * 0.50, 0.0, 0.0), (lx, 0.0, 0.0))
        _queue_v6(
            eng, "r6_limb", leg_m @ mat_trs((0.0, -1.0, 0.0)),
            color=(1.0, 1.0, 1.0, 1.0), tex=leg_tex,
            spec_str=0.16, spec_pow=30.0, mat_mode=MaterialMode.FABRIC,
        )
    for sx, ax, az in ((-1, lax, laz), (1, rax, raz)):
        arm_m = torso_p @ mat_trs((sx * 1.48, 1.50, 0.0), (ax, 0.0, az))
        _queue_v6(
            eng, "r6_limb", arm_m @ mat_trs((0.0, -0.50, 0.0)),
            color=(1.0, 1.0, 1.0, 1.0), tex=arm_tex,
            spec_str=0.18, spec_pow=32.0, mat_mode=MaterialMode.FABRIC,
        )

    head_m = torso_p @ mat_trs((0.0, 2.58, 0.0), (hp, hy, hr))
    if "r6_head" in eng.meshes:
        _queue_v6(
            eng, "r6_head", head_m,
            color=head_c, spec_str=0.30, spec_pow=42.0,
            mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )

    faces_map = getattr(eng, "faces", {})
    fk = c.get("face", "crowd_ugc_0")
    if fk not in faces_map and "crowd_ugc_0" in faces_map:
        fk = "crowd_ugc_0"
    if hasattr(eng, "face_rig_queue"):
        try:
            from roblox_face_engine import FaceRigState, natural_blink_curve
            bl = natural_blink_curve(t, period=3.1 + (idx % 5) * 0.35, phase=ph)
            lift = 0.018 * min(1.0, hype - 0.8) if hype > 0.9 else 0.0
            c_st = FaceRigState(
                expr=fk,
                blink_l=bl,
                blink_r=bl,
                brow_l=(0.0, lift, 1.0, -3.0 if lift > 0 else 0.0),
                brow_r=(0.0, lift, 1.0,  3.0 if lift > 0 else 0.0),
                mouth_sy=1.0 + max(0.0, math.sin(t * 6.0 + ph)) * 0.14 * hype,
            )
            eng.face_rig_queue.append((head_m @ mat_trs((0.0, -0.01, 0.0)), c_st))
        except Exception:
            pass
    elif "face_wrap" in eng.meshes and fk in faces_map:
        _queue_v6(
            eng, "face_wrap", head_m,
            color=(1.0, 1.0, 1.0, 1.0), tex=faces_map[fk],
            emissive=0.05, cast_shadow=False, alpha=True,
            mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )

    # Strictly non-clipping V6 sculpted hair + hat pairings (ZERO legacy blocky hair poking through caps!)
    hair_rgb = c.get("hair", (0.28, 0.18, 0.12))
    hair_col = (float(hair_rgb[0]), float(hair_rgb[1]), float(hair_rgb[2]), 1.0)
    hair_tex = eng.tex.get("hair") if hasattr(eng, "tex") else None
    hat_spec = c.get("hat")

    if hat_spec is None:
        v6_hairs = ("v6_hair_beto", "v6_hair_nube", "v6_hair_dante", "v6_hair_rocco")
        h_mesh = v6_hairs[idx % len(v6_hairs)]
        _queue_v6(
            eng, h_mesh, head_m,
            color=hair_col, tex=hair_tex,
            spec_str=0.34, spec_pow=44.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
        )
    else:
        hm, hc = hat_spec
        hat_col = (float(hc[0]), float(hc[1]), float(hc[2]), 1.0)
        if hm == "rblx_cap":
            if idx % 2 == 0:
                _queue_v6(
                    eng, "v6_hair_beto", head_m,
                    color=hair_col, tex=hair_tex,
                    spec_str=0.32, spec_pow=40.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
                )
                _queue_v6(
                    eng, "v6_cap_beto", head_m,
                    color=hat_col, spec_str=0.22, spec_pow=28.0,
                    mat_mode=MaterialMode.FABRIC,
                )
            else:
                if "rblx_cap" in eng.meshes:
                    _queue_v6(
                        eng, "rblx_cap", head_m @ mat_trs((0.0, 0.14, 0.0), (0.0, 0.0, 0.0), (1.04, 1.02, 1.04)),
                        color=hat_col, spec_str=0.24, spec_pow=30.0,
                        mat_mode=MaterialMode.FABRIC,
                    )
                else:
                    _queue_v6(
                        eng, "v6_cap_beto", head_m,
                        color=hat_col, spec_str=0.22, mat_mode=MaterialMode.FABRIC,
                    )
        elif hm == "fedora":
            if "fedora" in eng.meshes:
                _queue_v6(
                    eng, "fedora", head_m @ mat_trs((0.0, 0.365, -0.02), (-9.5, 0.0, -3.0), (1.03, 1.0, 1.03)),
                    color=hat_col, spec_str=0.28, spec_pow=36.0,
                    double_sided=True, mat_mode=MaterialMode.FABRIC,
                )
            else:
                _queue_v6(
                    eng, "v6_hair_rocco", head_m,
                    color=hair_col, tex=hair_tex, spec_str=0.34, mat_mode=MaterialMode.SMOOTH_PLASTIC,
                )
        else:
            _queue_v6(
                eng, "v6_hair_nube", head_m,
                color=hair_col, tex=hair_tex,
                spec_str=0.36, spec_pow=44.0, mat_mode=MaterialMode.SMOOTH_PLASTIC,
            )
            _queue_v6(
                eng, "v6_beanie_nube", head_m,
                color=hat_col, spec_str=0.22, spec_pow=28.0,
                mat_mode=MaterialMode.FABRIC,
            )


# ===========================================================================
# 6. STANDALONE SMOKE TEST (OBJ + GLB + CLOTHING + HEADLESS MODERNGL)
# ===========================================================================
def _build_tiny_test_glb(path: str) -> str:
    """Create a tiny valid binary glTF 2.0 (.glb) cube/tetrahedron to verify GLB parsing end-to-end."""
    positions = np.array([
        [0.0, 0.5, 0.0],
        [-0.5, -0.5, 0.5],
        [0.5, -0.5, 0.5],
        [0.0, -0.5, -0.5],
    ], dtype=np.float32)
    indices = np.array([0, 1, 2, 0, 2, 3, 0, 3, 1, 1, 3, 2], dtype=np.uint16)

    pos_bytes = positions.tobytes()
    idx_bytes = indices.tobytes()
    while len(idx_bytes) % 4 != 0:
        idx_bytes += b"\x00"
    bin_blob = pos_bytes + idx_bytes

    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "translation": [0.0, 1.0, 0.0]}],
        "meshes": [{
            "primitives": [{
                "attributes": {"POSITION": 0},
                "indices": 1,
                "mode": 4,
            }]
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(indices.tobytes())},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5123, "count": 12, "type": "SCALAR"},
        ],
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    c0 = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    c1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob
    with open(path, "wb") as f:
        f.write(header + c0 + c1)
    return path


def run_smoke_test() -> dict:
    """Comprehensive standalone verification of all OBJ meshes, GLB loader, 1024x1024 clothing, and ModernGL upload."""
    import tempfile
    import time
    import moderngl

    t0 = time.perf_counter()

    # 1. Generate all 16 sculpted smooth-normal OBJ files
    obj_paths = generate_all_v6_obj_meshes(force=True)
    assert len(obj_paths) == 16, f"Expected 16 OBJ meshes, got {len(obj_paths)}"

    mesh_stats = {}
    hair_names = {"v6_hair_dante", "v6_hair_nube", "v6_hair_beto", "v6_hair_rocco", "v6_beanie_nube", "v6_cap_beto"}

    for name, path in obj_paths.items():
        arr = load_obj_or_glb_mesh(path)
        assert arr.dtype == np.float32 and arr.ndim == 2 and arr.shape[1] == 8, f"{name}: bad shape {arr.shape}"
        assert arr.flags["C_CONTIGUOUS"], f"{name}: not contiguous"
        assert len(arr) > 0 and len(arr) % 3 == 0, f"{name}: invalid vertex count {len(arr)}"
        assert np.all(np.isfinite(arr)), f"{name}: non-finite values detected!"

        norms = arr[:, 3:6]
        nlens = np.linalg.norm(norms, axis=1)
        assert float(nlens.min()) > 0.95 and float(nlens.max()) < 1.05, (
            f"{name}: non-unit normals [{nlens.min():.4f}, {nlens.max():.4f}]"
        )
        uvs = arr[:, 6:8]
        assert np.all(np.isfinite(uvs)), f"{name}: non-finite UVs"

        # Winding sanity check: majority of non-degenerate triangles must match vertex normals (CCW outward)
        tris = arr.reshape(-1, 3, 8)
        fn = np.cross(tris[:, 1, :3] - tris[:, 0, :3], tris[:, 2, :3] - tris[:, 0, :3])
        area2 = np.linalg.norm(fn, axis=1)
        valid_t = area2 > 1e-7
        avg_n = tris[valid_t, :, 3:6].mean(axis=1)
        dots = np.sum(fn[valid_t] * avg_n, axis=1)
        ccw_ratio = float(np.mean(dots > 0.0))
        assert ccw_ratio > 0.95, f"{name}: bad winding consistency ({ccw_ratio:.2%})"

        # Eyebrow clearance assertion for all 4 hair meshes!
        if name in hair_names:
            front_mask = (arr[:, 2] > 0.48) & (np.abs(arr[:, 0]) < 0.48)
            if np.any(front_mask):
                min_front_y = float(arr[front_mask, 1].min())
                assert min_front_y >= 0.27, f"{name}: front bangs drop too low (y={min_front_y:.3f} < 0.27)!"

        mesh_stats[name] = {
            "verts": int(len(arr)),
            "tris": int(len(arr) // 3),
            "bytes": int(os.path.getsize(path)),
            "ccw_ratio": round(ccw_ratio, 4),
        }

    # 1b. V7 UV-Clean R6 End-Cap Assertion (`+Y` cap v_uv <= 0.10, `-Y` cap v_uv >= 0.90, sides span [0..1])
    for r6_label, dims in (("r6_torso", (1.98, 1.98, 0.98, 0.088)), ("r6_limb", (0.96, 1.98, 0.96, 0.082))):
        r6_arr = build_r6_uv_clean_block_mesh(dims[0], dims[1], dims[2], bevel=dims[3], segs=4)
        assert r6_arr.dtype == np.float32 and r6_arr.ndim == 2 and r6_arr.shape[1] == 8 and r6_arr.flags["C_CONTIGUOUS"]
        assert np.all(np.isfinite(r6_arr))
        top_mask = r6_arr[:, 4] > 0.99   # pure +Y flat top cap vertices
        bot_mask = r6_arr[:, 4] < -0.99  # pure -Y flat bottom cap vertices
        side_mask = np.abs(r6_arr[:, 4]) < 0.01
        assert np.any(top_mask) and np.any(bot_mask) and np.any(side_mask)
        top_vmax = float(r6_arr[top_mask, 7].max())
        bot_vmin = float(r6_arr[bot_mask, 7].min())
        assert top_vmax <= 0.10, f"{r6_label}: +Y cap v_uv max {top_vmax:.4f} > 0.10!"
        assert bot_vmin >= 0.90, f"{r6_label}: -Y cap v_uv min {bot_vmin:.4f} < 0.90!"
        assert float(r6_arr[side_mask, 7].min()) <= 0.05 and float(r6_arr[side_mask, 7].max()) >= 0.95

    # 1c. V7 Beto Headband Zero-Z-Fighting Clearance Assertion!
    beto_hair = load_obj_or_glb_mesh(obj_paths["v6_hair_beto"])
    beto_cap = load_obj_or_glb_mesh(obj_paths["v6_cap_beto"])
    # Check front upper headband/crown zone (y in [0.43..0.82], z > 0.30): hair radius must stay cleanly inside cap!
    bh_front = beto_hair[(beto_hair[:, 1] > 0.43) & (beto_hair[:, 2] > 0.30)]
    bc_front = beto_cap[(beto_cap[:, 1] > 0.43) & (beto_cap[:, 1] < 0.65) & (beto_cap[:, 2] > 0.30)]
    max_hair_r = float(np.sqrt(bh_front[:, 0] ** 2 + (bh_front[:, 2] + 0.01) ** 2).max())
    min_cap_r = float(np.sqrt(bc_front[:, 0] ** 2 + (bc_front[:, 2] + 0.01) ** 2).min())
    assert max_hair_r <= min_cap_r - 0.025, (
        f"Beto hair pokes into cap band! max_hair_r={max_hair_r:.4f} vs min_cap_r={min_cap_r:.4f}"
    )

    # 1d. V7 Sleek Rocco Hair Assertion (no high lumpy dough crown bulging > 0.84, clean brow clearance!)
    rocco_hair = load_obj_or_glb_mesh(obj_paths["v6_hair_rocco"])
    assert float(rocco_hair[:, 1].max()) <= 0.85, f"Rocco hair top too puffy/tall: {rocco_hair[:, 1].max():.3f}"
    rocco_front = rocco_hair[(rocco_hair[:, 2] > 0.46) & (np.abs(rocco_hair[:, 0]) < 0.48)]
    assert float(rocco_front[:, 1].min()) >= 0.29, f"Rocco front hairline too low: {rocco_front[:, 1].min():.3f}"

    # 1e. Verify versioned auto-rebuild works when force=False on stale OBJ
    with tempfile.TemporaryDirectory() as td_v:
        stale_p = os.path.join(td_v, "v6_hair_rocco.obj")
        with open(stale_p, "w", encoding="utf-8") as sf:
            sf.write("# old unversioned obj\nv 0 0 0\n")
        assert not _obj_matches_version(stale_p)
        rebuilt = generate_all_v6_obj_meshes(force=False, out_dir=td_v)
        assert _obj_matches_version(rebuilt["v6_hair_rocco"])

    # 2. Verify binary glTF 2.0 (.glb) loader round-trip
    with tempfile.TemporaryDirectory() as td:
        glb_p = _build_tiny_test_glb(os.path.join(td, "smoke_test.glb"))
        glb_arr = load_obj_or_glb_mesh(glb_p)
        assert glb_arr.shape == (12, 8) and glb_arr.dtype == np.float32 and glb_arr.flags["C_CONTIGUOUS"]
        assert np.all(np.isfinite(glb_arr))
        assert abs(float(glb_arr[:, 1].max()) - 1.5) < 1e-4  # node translation +1.0 applied!
        assert float(np.linalg.norm(glb_arr[:, 3:6], axis=1).min()) > 0.99

    # 3. Generate and validate ALL 1024x1024 RGBA8 clothing textures
    t_cl0 = time.perf_counter()
    clothing = generate_v6_hd_clothing()
    t_cl = time.perf_counter() - t_cl0

    required_keys = [
        "kiro_torso", "kiro_arm", "kiro_leg",
        "dante_torso", "dante_arm", "dante_leg",
        "beto_torso", "beto_arm", "beto_leg",
        "nube_torso", "nube_arm", "nube_leg",
        "rocco_torso", "rocco_arm", "rocco_leg",
        "crowd_leg",
    ]
    for i in range(8):
        required_keys.extend([
            f"crowd_torso_{i}", f"crowd_arm_{i}",
            f"crowd_{i}_torso", f"crowd_{i}_arm", f"crowd_{i}_leg",
        ])

    for k in required_keys:
        assert k in clothing, f"Missing clothing key: {k}"
        tex = clothing[k]
        assert tex.shape == (1024, 1024, 4) and tex.dtype == np.uint8, f"{k}: bad shape/dtype {tex.shape}/{tex.dtype}"
        assert int(tex[:, :, 3].min()) == 255, f"{k}: unexpected transparent pixels"

    # 4. Small headless ModernGL smoke test (upload all 16 meshes + exercise all render helpers + release GPU!)
    ctx = moderngl.create_standalone_context(require=330)
    try:
        prog_scene = ctx.program(
            vertex_shader="""
            #version 330 core
            in vec3 in_pos; in vec3 in_norm; in vec2 in_uv;
            out vec3 v_n; out vec2 v_uv;
            void main() { v_n = in_norm; v_uv = in_uv; gl_Position = vec4(in_pos, 1.0); }
            """,
            fragment_shader="""
            #version 330 core
            in vec3 v_n; in vec2 v_uv; out vec4 f_col;
            void main() { f_col = vec4(v_n * 0.5 + 0.5, 1.0); }
            """,
        )
        prog_shadow = ctx.program(
            vertex_shader="""
            #version 330 core
            in vec3 in_pos;
            void main() { gl_Position = vec4(in_pos, 1.0); }
            """,
            fragment_shader="#version 330 core\nvoid main() {}",
        )

        class _DummyEng:
            def __init__(self, c, ps, psh, with_mat_mode=True):
                self.ctx = c
                self.prog_scene = ps
                self.prog_shadow = psh
                self.meshes = {}
                self.tex = {}
                self.queued = []
                # Provide dummy standard mesh names so Kiro/Dante/Rocco helpers can queue cleanly
                dummy_vbo = c.buffer(np.zeros((3, 8), dtype=np.float32).tobytes())
                d_vao = c.vertex_array(ps, [(dummy_vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")])
                d_sh = c.vertex_array(psh, [(dummy_vbo, "3f 20x", "in_pos")])
                for prim in ("fedora", "fedora_band", "rblx_cap", "r6_head", "face_wrap", "red_scarf", "quad", "box", "cyl", "sphere", "torus"):
                    self.meshes[prim] = (d_vao, d_sh)
                self.cloth = {}
                self.faces = {"crowd_ugc_0": None}

            def _upload_tex(self, rgba: np.ndarray, repeat=False, mipmap=True):
                h, w, _ = rgba.shape
                tx = self.ctx.texture((w, h), 4, rgba.tobytes())
                if mipmap:
                    tx.build_mipmaps()
                return tx

            def queue(self, mesh, model, color=(1, 1, 1, 1), tex=None, uv_scale=(1, 1),
                      emissive=0.0, spec_str=0.22, spec_pow=32.0, unlit=False,
                      cast_shadow=True, alpha=False, double_sided=False,
                      mat_mode=MaterialMode.SMOOTH_PLASTIC):
                self.queued.append((mesh, int(mat_mode)))

        class _LegacyEng(_DummyEng):
            def queue(self, mesh, model, color=(1, 1, 1, 1), tex=None, uv_scale=(1, 1),
                      emissive=0.0, spec_str=0.22, spec_pow=32.0, unlit=False,
                      cast_shadow=True, alpha=False, double_sided=False):
                self.queued.append((mesh, None))

        eng_v6 = _DummyEng(ctx, prog_scene, prog_shadow)
        reg = register_v6_ugc_meshes(eng_v6)
        assert len(reg) == 16
        assert "r6_torso" in eng_v6.meshes and "r6_limb" in eng_v6.meshes
        fbo = ctx.simple_framebuffer((64, 64))
        fbo.use()
        for name in list(reg) + ["r6_torso", "r6_limb"]:
            vao_main, vao_sh = eng_v6.meshes[name]
            vao_main.render()
            vao_sh.render()
        assert ctx.error == "GL_NO_ERROR", f"OpenGL error: {ctx.error}"

        # Exercise all draw helpers + draw_crowd_member_v7 against BOTH V6 (mat_mode) and Legacy engines!
        ident = np.eye(4, dtype=np.float32)
        sample_crowd = [
            {"pos": (-8.0, 1.2, -8.0), "yaw": 35.0, "shirt_idx": 0, "skin": (0.99, 0.85, 0.73), "hair": (0.3, 0.2, 0.1), "hat": None, "face": "crowd_ugc_0", "phase": 0.2},
            {"pos": (-4.0, 1.2, -9.0), "yaw": 15.0, "shirt_idx": 1, "skin": (0.92, 0.74, 0.58), "hair": (0.9, 0.7, 0.3), "hat": ("rblx_cap", (0.16, 0.44, 0.78)), "face": "crowd_ugc_0", "phase": 1.1},
            {"pos": ( 0.0, 1.2, -9.5), "yaw":  0.0, "shirt_idx": 2, "skin": (0.84, 0.64, 0.48), "hair": (0.14, 0.24, 0.48), "hat": ("rblx_cap", (0.76, 0.16, 0.18)), "face": "crowd_ugc_0", "phase": 2.3},
            {"pos": ( 4.0, 1.2, -9.0), "yaw": -15.0, "shirt_idx": 3, "skin": (0.98, 0.90, 0.84), "hair": (0.86, 0.42, 0.54), "hat": ("fedora", (0.20, 0.22, 0.28)), "face": "crowd_ugc_0", "phase": 3.4},
            {"pos": ( 8.0, 1.2, -8.0), "yaw": -35.0, "shirt_idx": 4, "skin": (0.97, 0.82, 0.68), "hair": (0.13, 0.11, 0.13), "hat": ("headphones", (0.90, 0.22, 0.26)), "face": "crowd_ugc_0", "phase": 4.5},
        ]
        for eng_t in (eng_v6, _LegacyEng(ctx, prog_scene, prog_shadow)):
            register_v6_ugc_meshes(eng_t)
            for cid in ("kiro", "dante", "nube", "beto", "rocco"):
                draw_v6_headgear(eng_t, cid, ident, 1.2, vel_y=0.5, face_pop=0.2, pose_h_oy=0.02)
                draw_v6_torso_accessories(eng_t, cid, ident, 14.0, 1.2)
            for pkind in ("solar_sword", "solar_hilt_only", "gomita_150g", "crimson_crystal_180g", "mic_staff", "cafe_mug", "rulebook"):
                wp = draw_v6_prop(eng_t, pkind, ident, ident, None, 1.0, 1.2)
                assert len(wp) == 3 and all(math.isfinite(v) for v in wp)
            for ci, cm in enumerate(sample_crowd):
                draw_crowd_member_v7(eng_t, ci, cm, 1.2, hype=1.15)
            # Ensure NO legacy hair meshes are ever queued by draw_crowd_member_v7!
            queued_names = {q[0] for q in eng_t.queued}
            assert not (queued_names & {"hair_shaggy", "hair_bacon", "hair_girl", "hair_beautiful", "hair_spiky"})
            assert len(eng_t.queued) > 55
        assert ctx.error == "GL_NO_ERROR", f"OpenGL error after helper test: {ctx.error}"
    finally:
        ctx.release()

    elapsed = time.perf_counter() - t0
    return {
        "meshes": len(mesh_stats),
        "total_tris": sum(s["tris"] for s in mesh_stats.values()),
        "clothing_keys": len(clothing),
        "clothing_time_s": round(t_cl, 2),
        "total_time_s": round(elapsed, 2),
        "mesh_stats": mesh_stats,
    }


if __name__ == "__main__":
    res = run_smoke_test()
    print(f"SMOKE TEST PASSED in {res['total_time_s']}s | {res['meshes']} OBJs ({res['total_tris']} tris) | {res['clothing_keys']} 1024x1024 clothing keys ({res['clothing_time_s']}s)")
    for k, st in res["mesh_stats"].items():
        print(f"  {k:20s}: {st['tris']:5d} tris, {st['verts']:6d} verts, {st['bytes']:7d} B, ccw={st['ccw_ratio']:.1%}")
