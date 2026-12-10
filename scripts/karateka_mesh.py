#!/usr/bin/env python3
"""
Exaggerated super-deformed chibi karateka 3D mesh & 15-bone skeleton generator:
- Exaggerated chibi proportions: huge perfectly spherical matte head (~62% of total height)
  resting freely on a compact, stout pure-white karate gi body.
- Extra-large curved facial expression patch (74° x 66°) hugging the spherical head.
- Clean, continuous, watertight Catmull-Clark subdivided pure-white gi body with a
  smooth, rounded pelvis/glutes -> upper-thigh junction (no pinching or harsh creases).
- Big, simple, rounded independent karate mitts (guantillas) and booties (patucos).
- Lovingly sculpted obi belt: snug waist wrap + continuous central knot and gracefully
  curved hanging tails draping over the flared gi skirt.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from glb_builder import PrimitiveData

# Bone index constants
BONE_ROOT = 0
BONE_HIPS = 1
BONE_SPINE = 2
BONE_HEAD = 3
BONE_SHOULDER_L = 4
BONE_ARM_L = 5
BONE_FOREARM_L = 6
BONE_SHOULDER_R = 7
BONE_ARM_R = 8
BONE_FOREARM_R = 9
BONE_THIGH_L = 10
BONE_SHIN_L = 11
BONE_THIGH_R = 12
BONE_SHIN_R = 13
BONE_BELT_TAILS = 14

# Exaggerated chibi skeleton (body height ~0.60, huge round head diameter 0.92 -> ~62% head!)
BONES: List[Tuple[str, Optional[int], Tuple[float, float, float]]] = [
    ("Root", None, (0.0, 0.0, 0.0)),
    ("Hips", BONE_ROOT, (0.0, 0.32, 0.0)),
    ("Spine", BONE_HIPS, (0.0, 0.43, 0.0)),
    ("Head", BONE_SPINE, (0.0, 0.59, 0.0)),
    ("ShoulderL", BONE_SPINE, (0.15, 0.53, 0.0)),
    ("ArmL", BONE_SHOULDER_L, (0.21, 0.51, 0.0)),
    ("ForearmL", BONE_ARM_L, (0.29, 0.43, 0.02)),
    ("ShoulderR", BONE_SPINE, (-0.15, 0.53, 0.0)),
    ("ArmR", BONE_SHOULDER_R, (-0.21, 0.51, 0.0)),
    ("ForearmR", BONE_ARM_R, (-0.29, 0.43, 0.02)),
    ("ThighL", BONE_HIPS, (0.105, 0.28, 0.0)),
    ("ShinL", BONE_THIGH_L, (0.120, 0.15, 0.0)),
    ("ThighR", BONE_HIPS, (-0.105, 0.28, 0.0)),
    ("ShinR", BONE_THIGH_R, (-0.120, 0.15, 0.0)),
    ("BeltTails", BONE_HIPS, (0.0, 0.365, 0.185)),
]


# ---------------------------------------------------------------------------
# Vector & Skin Weight Helpers
# ---------------------------------------------------------------------------

def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-9:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def _normalize_weight_dict(wd: Dict[int, float]) -> Dict[int, float]:
    total = sum(wd.values())
    if total < 1e-9:
        return {BONE_HIPS: 1.0}
    return {b: w / total for b, w in wd.items() if w > 1e-5}


def _blend_weights(weight_dicts: Sequence[Dict[int, float]]) -> Dict[int, float]:
    acc: Dict[int, float] = {}
    inv = 1.0 / max(1, len(weight_dicts))
    for wd in weight_dicts:
        for b, w in wd.items():
            acc[b] = acc.get(b, 0.0) + w * inv
    return _normalize_weight_dict(acc)


def _pack_skin_weights(wd: Dict[int, float]) -> Tuple[Tuple[int, int, int, int], Tuple[float, float, float, float]]:
    items = sorted(wd.items(), key=lambda kv: kv[1], reverse=True)[:4]
    while len(items) < 4:
        items.append((0, 0.0))
    total = sum(w for _, w in items)
    if total < 1e-8:
        return (0, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)
    joints = tuple(b for b, _ in items)
    weights = tuple(w / total for _, w in items)
    return joints, weights  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# All-Quad Manifold Mesh + Catmull-Clark Subdivision
# ---------------------------------------------------------------------------

class QuadMesh:
    """Manifold all-quad control cage with per-vertex skin weights & per-face materials."""

    def __init__(self) -> None:
        self.verts: List[Tuple[float, float, float]] = []
        self.weights: List[Dict[int, float]] = []
        self.quads: List[Tuple[int, int, int, int, str]] = []

    def add_vert(self, pos: Tuple[float, float, float], weight_dict: Dict[int, float]) -> int:
        idx = len(self.verts)
        self.verts.append(pos)
        self.weights.append(_normalize_weight_dict(weight_dict))
        return idx

    def add_quad(self, a: int, b: int, c: int, d: int, mat: str) -> None:
        self.quads.append((a, b, c, d, mat))

    def assert_manifold(self, label: str = "mesh") -> None:
        half_edges = {}
        for qi, (a, b, c, d, _) in enumerate(self.quads):
            for u, v in ((a, b), (b, c), (c, d), (d, a)):
                if (u, v) in half_edges:
                    raise ValueError(f"[{label}] Duplicate half-edge {(u, v)} on quad {qi}")
                half_edges[(u, v)] = qi
        for (u, v), qi in half_edges.items():
            if (v, u) not in half_edges:
                raise ValueError(f"[{label}] Boundary / non-manifold edge {(u, v)} on quad {qi}")

    def subdivide(self, levels: int = 1) -> "QuadMesh":
        mesh = self
        for _ in range(levels):
            mesh = mesh._catmull_clark_once()
        return mesh

    def _catmull_clark_once(self) -> "QuadMesh":
        n_v = len(self.verts)
        n_f = len(self.quads)

        face_pts: List[Tuple[float, float, float]] = []
        face_wts: List[Dict[int, float]] = []
        edge_to_faces: Dict[Tuple[int, int], List[int]] = {}
        vert_to_faces: List[List[int]] = [[] for _ in range(n_v)]
        vert_to_edges: List[set] = [set() for _ in range(n_v)]

        for fi, (a, b, c, d, _) in enumerate(self.quads):
            va, vb, vc, vd = self.verts[a], self.verts[b], self.verts[c], self.verts[d]
            fp = (
                (va[0] + vb[0] + vc[0] + vd[0]) * 0.25,
                (va[1] + vb[1] + vc[1] + vd[1]) * 0.25,
                (va[2] + vb[2] + vc[2] + vd[2]) * 0.25,
            )
            face_pts.append(fp)
            face_wts.append(_blend_weights([self.weights[a], self.weights[b], self.weights[c], self.weights[d]]))

            for v in (a, b, c, d):
                vert_to_faces[v].append(fi)
            for u, v in ((a, b), (b, c), (c, d), (d, a)):
                ek = (u, v) if u < v else (v, u)
                edge_to_faces.setdefault(ek, []).append(fi)
                vert_to_edges[u].add(ek)
                vert_to_edges[v].add(ek)

        edge_keys = list(edge_to_faces.keys())
        edge_index: Dict[Tuple[int, int], int] = {}
        edge_pts: List[Tuple[float, float, float]] = []
        edge_wts: List[Dict[int, float]] = []

        for ei, ek in enumerate(edge_keys):
            edge_index[ek] = ei
            u, v = ek
            vu, vv = self.verts[u], self.verts[v]
            adj_f = edge_to_faces[ek]
            if len(adj_f) == 2:
                f0, f1 = face_pts[adj_f[0]], face_pts[adj_f[1]]
                ep = (
                    (vu[0] + vv[0] + f0[0] + f1[0]) * 0.25,
                    (vu[1] + vv[1] + f0[1] + f1[1]) * 0.25,
                    (vu[2] + vv[2] + f0[2] + f1[2]) * 0.25,
                )
                ew = _blend_weights([self.weights[u], self.weights[v], face_wts[adj_f[0]], face_wts[adj_f[1]]])
            else:
                ep = ((vu[0] + vv[0]) * 0.5, (vu[1] + vv[1]) * 0.5, (vu[2] + vv[2]) * 0.5)
                ew = _blend_weights([self.weights[u], self.weights[v]])
            edge_pts.append(ep)
            edge_wts.append(ew)

        new_verts: List[Tuple[float, float, float]] = []
        new_wts: List[Dict[int, float]] = []

        for vi in range(n_v):
            adj_f = vert_to_faces[vi]
            adj_e = list(vert_to_edges[vi])
            n = len(adj_e)
            p = self.verts[vi]
            if n < 3 or len(adj_f) != n:
                new_verts.append(p)
                new_wts.append(self.weights[vi])
                continue

            fx = sum(face_pts[fi][0] for fi in adj_f) / n
            fy = sum(face_pts[fi][1] for fi in adj_f) / n
            fz = sum(face_pts[fi][2] for fi in adj_f) / n

            rx = sum((self.verts[u][0] + self.verts[v][0]) * 0.5 for u, v in adj_e) / n
            ry = sum((self.verts[u][1] + self.verts[v][1]) * 0.5 for u, v in adj_e) / n
            rz = sum((self.verts[u][2] + self.verts[v][2]) * 0.5 for u, v in adj_e) / n

            new_verts.append((
                (fx + 2.0 * rx + (n - 3.0) * p[0]) / n,
                (fy + 2.0 * ry + (n - 3.0) * p[1]) / n,
                (fz + 2.0 * rz + (n - 3.0) * p[2]) / n,
            ))
            new_wts.append(self.weights[vi])

        out = QuadMesh()
        face_offset = n_v
        edge_offset = n_v + n_f
        out.verts = new_verts + face_pts + edge_pts
        out.weights = new_wts + face_wts + edge_wts

        for fi, (a, b, c, d, mat) in enumerate(self.quads):
            fp_i = face_offset + fi
            eab = edge_offset + edge_index[(a, b) if a < b else (b, a)]
            ebc = edge_offset + edge_index[(b, c) if b < c else (c, b)]
            ecd = edge_offset + edge_index[(c, d) if c < d else (d, c)]
            eda = edge_offset + edge_index[(d, a) if d < a else (a, d)]

            out.quads.append((a, eab, fp_i, eda, mat))
            out.quads.append((eab, b, ebc, fp_i, mat))
            out.quads.append((fp_i, ebc, c, ecd, mat))
            out.quads.append((eda, fp_i, ecd, d, mat))

        return out

    def emit_to_primitives(self, prim_map: Dict[str, PrimitiveData]) -> None:
        n_v = len(self.verts)
        acc_n = [[0.0, 0.0, 0.0] for _ in range(n_v)]

        for a, b, c, d, _ in self.quads:
            va, vb, vc, vd = self.verts[a], self.verts[b], self.verts[c], self.verts[d]
            n1 = _v_cross(_v_sub(vb, va), _v_sub(vc, va))
            n2 = _v_cross(_v_sub(vc, va), _v_sub(vd, va))
            for idx, fn in ((a, n1), (b, n1), (c, n1), (a, n2), (c, n2), (d, n2)):
                acc_n[idx][0] += fn[0]
                acc_n[idx][1] += fn[1]
                acc_n[idx][2] += fn[2]

        smooth_normals = [_v_norm((nx, ny, nz)) for nx, ny, nz in acc_n]
        mat_vert_map: Dict[str, Dict[int, int]] = {m: {} for m in prim_map}

        for a, b, c, d, mat in self.quads:
            prim = prim_map[mat]
            vmap = mat_vert_map[mat]
            quad_out = []
            for vi in (a, b, c, d):
                if vi not in vmap:
                    pos = self.verts[vi]
                    nrm = smooth_normals[vi]
                    j, w = _pack_skin_weights(self.weights[vi])
                    u = (math.atan2(pos[0], pos[2]) / (2.0 * math.pi)) + 0.5
                    v = pos[1]
                    vmap[vi] = prim.add_vertex(pos, nrm, (u, v), j, w)
                quad_out.append(vmap[vi])
            prim.add_triangle(quad_out[0], quad_out[1], quad_out[2])
            prim.add_triangle(quad_out[0], quad_out[2], quad_out[3])


# ---------------------------------------------------------------------------
# 1. Continuous Pure-White Exaggerated Chibi Gi Body (Clean Pelvis -> Legs!)
# ---------------------------------------------------------------------------

def _oct_ring_positions(
    y: float,
    rx: float,
    rz: float,
    back_z_extra: float = 0.0,
    front_z_inset: float = 0.0,
    x_front_ratio: float = 0.36,
    z_side_ratio: float = 0.50,
    crotch_drop: float = 0.0,
) -> List[Tuple[float, float, float]]:
    """
    8-vertex octagonal ring with optional rounded glute fullness (back_z_extra)
    and gentle crotch arch (crotch_drop on center vertices 0,1,4,5) so the
    pelvis/butt flows organically into both legs with zero pinching.
    """
    xf = rx * x_front_ratio
    zs = rz * z_side_ratio
    zf = rz - front_z_inset
    zb = rz + back_z_extra
    yc = y - crotch_drop
    return [
        (-xf, yc, zf),      # 0: Front-Right (inner)
        (xf, yc, zf),       # 1: Front-Left  (inner)
        (rx, y, zs),        # 2: Side-Left-Front
        (rx, y, -zs),       # 3: Side-Left-Back
        (xf, yc, -zb),      # 4: Back-Left   (inner glute)
        (-xf, yc, -zb),     # 5: Back-Right  (inner glute)
        (-rx, y, -zs),      # 6: Side-Right-Back
        (-rx, y, zs),       # 7: Side-Right-Front
    ]


def _extrude_loop(
    mesh: QuadMesh,
    loop: List[int],
    next_positions: List[Tuple[float, float, float]],
    next_weights: Dict[int, float],
    mat: str,
) -> List[int]:
    nxt = [mesh.add_vert(p, next_weights) for p in next_positions]
    k = len(loop)
    for i in range(k):
        ni = (i + 1) % k
        mesh.add_quad(loop[i], loop[ni], nxt[ni], nxt[i], mat)
    return nxt


def _build_continuous_chibi_gi_body() -> QuadMesh:
    """
    Compact, stout, pure-white chibi gi body with a cleanly rounded pelvis/butt
    transitioning smoothly into short stubby legs and short stubby sleeves.
    """
    mesh = QuadMesh()

    # Pelvis vertices get per-side hip/thigh blending so glutes never pinch when legs bend!
    def pelvis_ring_weights(i: int, thigh_w: float) -> Dict[int, float]:
        hips_w = 1.0 - thigh_w
        if i in (1, 2, 3, 4):
            return {BONE_HIPS: hips_w, BONE_THIGH_L: thigh_w}
        return {BONE_HIPS: hips_w, BONE_THIGH_R: thigh_w}

    # Ring 0: Lower rounded pelvis / glutes (gentle crotch arch + smooth fullness in back)
    r0_pts = _oct_ring_positions(
        y=0.255, rx=0.228, rz=0.168,
        back_z_extra=0.018,
        x_front_ratio=0.18,   # Narrow clean crotch bridge so inner thighs sit naturally close
        z_side_ratio=0.52,
        crotch_drop=0.015,
    )
    ring0 = [mesh.add_vert(p, pelvis_ring_weights(i, 0.35)) for i, p in enumerate(r0_pts)]

    # Ring 1: Full cute chibi hips / lower gi skirt flare
    r1_pts = _oct_ring_positions(
        y=0.315, rx=0.256, rz=0.192,
        back_z_extra=0.022,
        x_front_ratio=0.38,
        z_side_ratio=0.50,
    )
    ring1 = [mesh.add_vert(p, pelvis_ring_weights(i, 0.15)) for i, p in enumerate(r1_pts)]

    upper_specs = [
        # (y, rx, rz, back_extra, front_inset, weights)
        # 2: Waist under obi belt
        (0.375, 0.210, 0.160, 0.006, 0.000, {BONE_HIPS: 0.70, BONE_SPINE: 0.30}),
        # 3: Mid chest
        (0.450, 0.222, 0.172, 0.004, 0.006, {BONE_SPINE: 0.90, BONE_HIPS: 0.10}),
        # 4: Under-armpit (arm socket bottom)
        (0.500, 0.224, 0.168, 0.000, 0.010, {BONE_SPINE: 1.0}),
        # 5: Shoulder top (arm socket top)
        (0.600, 0.194, 0.148, 0.000, 0.014, {BONE_SPINE: 1.0}),
        # 6: Rounded shoulder cap (head rests freely on top)
        (0.625, 0.130, 0.108, 0.000, 0.008, {BONE_SPINE: 1.0}),
    ]

    rings: List[List[int]] = [ring0, ring1]
    for y, rx, rz, b_extra, f_inset, wdict in upper_specs:
        pts = _oct_ring_positions(y, rx, rz, back_z_extra=b_extra, front_z_inset=f_inset)
        rings.append([mesh.add_vert(p, wdict) for p in pts])

    # Connect rings 0..6, leaving arm sockets open on ring 4 -> 5
    for r in range(len(rings) - 1):
        lo = rings[r]
        hi = rings[r + 1]
        for i in range(8):
            if r == 4 and i in (2, 6):
                continue
            ni = (i + 1) % 8
            mesh.add_quad(lo[i], lo[ni], hi[ni], hi[i], "Mat_GiWhite")

    # Close shoulder top cleanly with 3 pure-white quads
    top = rings[-1]
    mesh.add_quad(top[0], top[1], top[4], top[5], "Mat_GiWhite")
    mesh.add_quad(top[1], top[2], top[3], top[4], "Mat_GiWhite")
    mesh.add_quad(top[5], top[6], top[7], top[0], "Mat_GiWhite")

    # Extrude short stubby chibi sleeves directly from torso sides (Ring 4 -> Ring 5)
    lo_arm = rings[4]
    hi_arm = rings[5]
    for side, socket, sh_b, arm_b, fa_b in [
        (1.0, [lo_arm[2], lo_arm[3], hi_arm[3], hi_arm[2]], BONE_SHOULDER_L, BONE_ARM_L, BONE_FOREARM_L),
        (-1.0, [lo_arm[6], lo_arm[7], hi_arm[7], hi_arm[6]], BONE_SHOULDER_R, BONE_ARM_R, BONE_FOREARM_R),
    ]:
        def arm_section(cx, cy, cz, ry, rz):
            if side > 0:
                return [
                    (cx, cy - ry, cz + rz),
                    (cx, cy - ry, cz - rz),
                    (cx, cy + ry, cz - rz),
                    (cx, cy + ry, cz + rz),
                ]
            return [
                (cx, cy - ry, cz - rz),
                (cx, cy - ry, cz + rz),
                (cx, cy + ry, cz + rz),
                (cx, cy + ry, cz - rz),
            ]

        arm_steps = [
            (0.240, 0.525, 0.005, 0.072, 0.072, {sh_b: 0.45, arm_b: 0.55}),
            (0.295, 0.465, 0.016, 0.070, 0.070, {arm_b: 0.55, fa_b: 0.45}),
            (0.340, 0.415, 0.030, 0.074, 0.074, {fa_b: 1.0}),
        ]
        cur = socket
        for x_mag, cy, cz, ry, rz, wdict in arm_steps:
            cur = _extrude_loop(mesh, cur, arm_section(side * x_mag, cy, cz, ry, rz), wdict, "Mat_GiWhite")
        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_GiWhite")

    # Clean rounded pelvis crotch bridge + smooth upper-thigh transition into stubby legs!
    pelvis = rings[0]
    mesh.add_quad(pelvis[0], pelvis[5], pelvis[4], pelvis[1], "Mat_GiWhite")

    for side, socket, th_b, sh_b in [
        (1.0, [pelvis[1], pelvis[4], pelvis[3], pelvis[2]], BONE_THIGH_L, BONE_SHIN_L),
        (-1.0, [pelvis[5], pelvis[0], pelvis[7], pelvis[6]], BONE_THIGH_R, BONE_SHIN_R),
    ]:
        def leg_section(cx, cy, cz, rx, rz):
            if side > 0:
                return [
                    (cx - rx, cy, cz + rz),
                    (cx - rx, cy, cz - rz),
                    (cx + rx, cy, cz - rz),
                    (cx + rx, cy, cz + rz),
                ]
            return [
                (cx + rx, cy, cz - rz),
                (cx + rx, cy, cz + rz),
                (cx - rx, cy, cz + rz),
                (cx - rx, cy, cz - rz),
            ]

        leg_steps = [
            # Smooth upper-hip transition loop (eliminates butt/crotch pinching!)
            (0.118, 0.215, -0.004, 0.098, 0.102, {th_b: 0.70, BONE_HIPS: 0.30}),
            # Stubby knee loop
            (0.125, 0.150, 0.000, 0.092, 0.094, {th_b: 0.45, sh_b: 0.55}),
            # Lower trouser cuff
            (0.130, 0.090, 0.000, 0.094, 0.094, {sh_b: 1.0}),
        ]
        cur = socket
        for x_mag, cy, cz, rx, rz, wdict in leg_steps:
            cur = _extrude_loop(mesh, cur, leg_section(side * x_mag, cy, cz, rx, rz), wdict, "Mat_GiWhite")
        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_GiWhite")

    mesh.assert_manifold("ChibiGiBody")
    return mesh.subdivide(levels=2)


# ---------------------------------------------------------------------------
# 2. Independent Huge Spherical Head + Extra-Large Curved Expression Patch
# ---------------------------------------------------------------------------

def _add_sphere(
    prim: PrimitiveData,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    joints: Tuple[int, int, int, int],
    weights: Tuple[float, float, float, float],
    seg_u: int = 34,
    seg_v: int = 24,
) -> None:
    cx, cy, cz = center
    rx, ry, rz = radii
    base = len(prim.positions)

    for iv in range(seg_v + 1):
        phi = math.pi * iv / seg_v
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(seg_u + 1):
            theta = 2.0 * math.pi * iu / seg_u
            st, ct = math.sin(theta), math.cos(theta)
            nx, ny, nz = sp * st, cp, sp * ct
            px = cx + rx * nx
            py = cy + ry * ny
            pz = cz + rz * nz
            en = _v_norm((nx / rx, ny / ry, nz / rz))
            prim.add_vertex((px, py, pz), en, (iu / seg_u, iv / seg_v), joints, weights)

    stride = seg_u + 1
    for iv in range(seg_v):
        for iu in range(seg_u):
            a = base + iv * stride + iu
            b = a + 1
            c = a + stride
            d = c + 1
            if iv > 0:
                prim.add_triangle(a, c, b)
            if iv < seg_v - 1:
                prim.add_triangle(b, c, d)


def _add_spherical_face_patch(
    prim: PrimitiveData,
    head_center: Tuple[float, float, float],
    radius: float,
    yaw_deg: float = 74.0,
    pitch_deg: float = 66.0,
    seg_u: int = 18,
    seg_v: int = 18,
) -> None:
    """Extra-large curved face decal wrapping boldly across the oversized chibi head."""
    cx, cy, cz = head_center
    yaw_rad = math.radians(yaw_deg)
    pitch_rad = math.radians(pitch_deg)
    base = len(prim.positions)
    joints = (BONE_HEAD, 0, 0, 0)
    weights = (1.0, 0.0, 0.0, 0.0)

    for iv in range(seg_v + 1):
        tv = iv / seg_v
        pitch = pitch_rad * (1.0 - 2.0 * tv)
        cp, sp = math.cos(pitch), math.sin(pitch)
        for iu in range(seg_u + 1):
            tu = iu / seg_u
            yaw = yaw_rad * (2.0 * tu - 1.0)
            cyaw, syaw = math.cos(yaw), math.sin(yaw)

            nx, ny, nz = cp * syaw, sp, cp * cyaw
            px = cx + radius * nx
            py = cy + radius * ny
            pz = cz + radius * nz
            prim.add_vertex((px, py, pz), (nx, ny, nz), (tu * 0.25, tv * 0.25), joints, weights)

    stride = seg_u + 1
    for iv in range(seg_v):
        for iu in range(seg_u):
            tl = base + iv * stride + iu
            tr = tl + 1
            bl = tl + stride
            br = bl + 1
            prim.add_triangle(tl, bl, br)
            prim.add_triangle(tl, br, tr)


# ---------------------------------------------------------------------------
# 3. Lovingly Sculpted Obi (Karate Belt): Snug Wrap + Knot + Curved Tails
# ---------------------------------------------------------------------------

def _build_obi_belt_wrap() -> QuadMesh:
    mesh = QuadMesh()
    segs = 16
    y_center = 0.365
    half_h = 0.042
    rx_inner, rz_inner = 0.192, 0.148
    rx_outer, rz_outer = 0.236, 0.184

    ring_profiles = [
        (y_center - half_h, rx_inner, rz_inner),
        (y_center - half_h, rx_outer, rz_outer),
        (y_center + half_h, rx_outer, rz_outer),
        (y_center + half_h, rx_inner, rz_inner),
    ]
    wdict = {BONE_HIPS: 0.80, BONE_SPINE: 0.20}

    grid: List[List[int]] = []
    for s in range(segs):
        theta = 2.0 * math.pi * s / segs
        st, ct = math.sin(theta), math.cos(theta)
        sec = [mesh.add_vert((rx * st, py, rz * ct), wdict) for py, rx, rz in ring_profiles]
        grid.append(sec)

    for s in range(segs):
        ns = (s + 1) % segs
        a, b = grid[s], grid[ns]
        for k in range(4):
            nk = (k + 1) % 4
            mesh.add_quad(a[k], b[k], b[nk], a[nk], "Mat_TeamColor")

    mesh.assert_manifold("ObiBeltWrap")
    return mesh.subdivide(levels=2)


def _build_obi_knot_and_tails() -> QuadMesh:
    mesh = QuadMesh()

    xs = [-0.068, -0.014, 0.014, 0.068]
    ys = [0.326, 0.408]
    zs = [0.156, 0.218]
    knot_w = {BONE_HIPS: 0.55, BONE_BELT_TAILS: 0.45}

    v = [[[0] * 2 for _ in range(2)] for _ in range(4)]
    for ix, x in enumerate(xs):
        for iy, y in enumerate(ys):
            for iz, z in enumerate(zs):
                bulge_z = 0.012 if (ix in (1, 2) and iz == 1) else 0.0
                bulge_y = 0.006 if (ix in (1, 2) and iy == 1) else 0.0
                v[ix][iy][iz] = mesh.add_vert((x, y + bulge_y, z + bulge_z), knot_w)

    for ix in range(3):
        mesh.add_quad(v[ix][0][1], v[ix + 1][0][1], v[ix + 1][1][1], v[ix][1][1], "Mat_TeamColor")
        mesh.add_quad(v[ix + 1][0][0], v[ix][0][0], v[ix][1][0], v[ix + 1][1][0], "Mat_TeamColor")
        mesh.add_quad(v[ix][1][1], v[ix + 1][1][1], v[ix + 1][1][0], v[ix][1][0], "Mat_TeamColor")

    mesh.add_quad(v[0][0][0], v[0][0][1], v[0][1][1], v[0][1][0], "Mat_TeamColor")
    mesh.add_quad(v[3][0][1], v[3][0][0], v[3][1][0], v[3][1][1], "Mat_TeamColor")
    mesh.add_quad(v[1][0][0], v[2][0][0], v[2][0][1], v[1][0][1], "Mat_TeamColor")

    for side, ix_start in [(-1.0, 0), (1.0, 2)]:
        socket = [
            v[ix_start][0][0],
            v[ix_start + 1][0][0],
            v[ix_start + 1][0][1],
            v[ix_start][0][1],
        ]

        tail_steps = [
            (side * 0.056, 0.296, 0.198, 0.028, 0.016, {BONE_BELT_TAILS: 0.80, BONE_HIPS: 0.20}),
            (side * 0.088, 0.250, 0.206, 0.032, 0.014, {BONE_BELT_TAILS: 0.95, BONE_HIPS: 0.05}),
            (side * 0.120, 0.205, 0.208, 0.035, 0.012, {BONE_BELT_TAILS: 1.0}),
            (side * 0.142, 0.175, 0.204, 0.030, 0.009, {BONE_BELT_TAILS: 1.0}),
        ]

        cur = socket
        for cx, cy, cz, hw, ht, wdict in tail_steps:
            dy_outer = -0.010 if side < 0 else 0.009
            dy_inner = 0.009 if side < 0 else -0.010
            pts = [
                (cx - hw, cy + dy_outer, cz - ht),
                (cx + hw, cy + dy_inner, cz - ht),
                (cx + hw, cy + dy_inner, cz + ht),
                (cx - hw, cy + dy_outer, cz + ht),
            ]
            cur = _extrude_loop(mesh, cur, pts, wdict, "Mat_TeamColor")

        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_TeamColor")

    mesh.assert_manifold("ObiKnotAndTails")
    return mesh.subdivide(levels=2)


# ---------------------------------------------------------------------------
# 4. Sculpted Pure-White Karate Gi Collar Lapels
# ---------------------------------------------------------------------------

def _build_white_gi_lapels() -> QuadMesh:
    mesh = QuadMesh()
    wdict = {BONE_SPINE: 0.90, BONE_HIPS: 0.10}

    for side in (-1.0, 1.0):
        steps = [
            (side * 0.080, 0.585, 0.122, 0.025, 0.014),
            (side * 0.055, 0.515, 0.156, 0.027, 0.015),
            (side * 0.026, 0.445, 0.168, 0.027, 0.015),
            (side * 0.004, 0.378, 0.166, 0.023, 0.012),
        ]
        c0 = steps[0]
        ring0 = [
            mesh.add_vert((c0[0] - c0[3], c0[1], c0[2] - c0[4]), wdict),
            mesh.add_vert((c0[0] + c0[3], c0[1], c0[2] - c0[4]), wdict),
            mesh.add_vert((c0[0] + c0[3], c0[1], c0[2] + c0[4]), wdict),
            mesh.add_vert((c0[0] - c0[3], c0[1], c0[2] + c0[4]), wdict),
        ]
        mesh.add_quad(ring0[0], ring0[3], ring0[2], ring0[1], "Mat_GiWhite")

        cur = ring0
        for cx, cy, cz, hw, ht in steps[1:]:
            pts = [
                (cx - hw, cy, cz - ht),
                (cx + hw, cy, cz - ht),
                (cx + hw, cy, cz + ht),
                (cx - hw, cy, cz + ht),
            ]
            cur = _extrude_loop(mesh, cur, pts, wdict, "Mat_GiWhite")
        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_GiWhite")

    mesh.assert_manifold("WhiteGiLapels")
    return mesh.subdivide(levels=1)


# ---------------------------------------------------------------------------
# Main Builder
# ---------------------------------------------------------------------------

def build_karateka_primitives() -> List[PrimitiveData]:
    p_team = PrimitiveData("Mat_TeamColor")
    p_gi = PrimitiveData("Mat_GiWhite")
    p_face = PrimitiveData("Mat_Face")

    prim_map = {
        "Mat_TeamColor": p_team,
        "Mat_GiWhite": p_gi,
    }

    # 1. Continuous pure-white exaggerated chibi gi body + white lapels
    gi_body = _build_continuous_chibi_gi_body()
    gi_body.emit_to_primitives(prim_map)

    gi_lapels = _build_white_gi_lapels()
    gi_lapels.emit_to_primitives(prim_map)

    # 2. Huge perfectly round, independent matte chibi head + extra-large face patch
    head_center = (0.0, 1.03, 0.0)
    head_radius = 0.460
    _add_sphere(
        p_team,
        center=head_center,
        radii=(head_radius, head_radius, head_radius),
        joints=(BONE_HEAD, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        seg_u=36,
        seg_v=26,
    )
    _add_spherical_face_patch(
        p_face,
        head_center=head_center,
        radius=head_radius + 0.004,
        yaw_deg=74.0,
        pitch_deg=66.0,
        seg_u=18,
        seg_v=18,
    )

    # 3. Big, simple, chunky rounded independent guantillas (gloves)
    for side, fa_b in [(1.0, BONE_FOREARM_L), (-1.0, BONE_FOREARM_R)]:
        _add_sphere(
            p_team,
            center=(side * 0.395, 0.375, 0.048),
            radii=(0.118, 0.112, 0.122),
            joints=(fa_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=20,
            seg_v=14,
        )

    # 4. Big, simple, chunky rounded independent patucos (booties) resting on y=0.0
    for side, sh_b in [(1.0, BONE_SHIN_L), (-1.0, BONE_SHIN_R)]:
        _add_sphere(
            p_team,
            center=(side * 0.138, 0.072, 0.048),
            radii=(0.095, 0.072, 0.140),
            joints=(sh_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=20,
            seg_v=14,
        )

    # 5. Sculpted obi belt wrap + continuous knot & curved hanging tails
    obi_wrap = _build_obi_belt_wrap()
    obi_wrap.emit_to_primitives(prim_map)

    obi_knot = _build_obi_knot_and_tails()
    obi_knot.emit_to_primitives(prim_map)

    return [p_team, p_gi, p_face]
