#!/usr/bin/env python3
"""
Continuous, watertight, all-quad Catmull-Clark subdivided 3D chibi karateka
mesh and 15-bone skeleton generator.

Instead of disconnected primitives (spheres/cylinders), the entire character
(head, neck, torso, gi skirt, belt ridge, arms, gloves, legs, and feet) is
built as a single continuous manifold quad control cage with proper animation
edge loops and subdivided via Catmull-Clark for organic chibi topology.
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

# (name, parent_index, world_rest_pos)
BONES: List[Tuple[str, Optional[int], Tuple[float, float, float]]] = [
    ("Root", None, (0.0, 0.0, 0.0)),
    ("Hips", BONE_ROOT, (0.0, 0.48, 0.0)),
    ("Spine", BONE_HIPS, (0.0, 0.64, 0.0)),
    ("Head", BONE_SPINE, (0.0, 0.87, 0.0)),
    ("ShoulderL", BONE_SPINE, (0.16, 0.78, 0.0)),
    ("ArmL", BONE_SHOULDER_L, (0.26, 0.76, 0.0)),
    ("ForearmL", BONE_ARM_L, (0.38, 0.63, 0.02)),
    ("ShoulderR", BONE_SPINE, (-0.16, 0.78, 0.0)),
    ("ArmR", BONE_SHOULDER_R, (-0.26, 0.76, 0.0)),
    ("ForearmR", BONE_ARM_R, (-0.38, 0.63, 0.02)),
    ("ThighL", BONE_HIPS, (0.11, 0.43, 0.0)),
    ("ShinL", BONE_THIGH_L, (0.13, 0.22, 0.0)),
    ("ThighR", BONE_HIPS, (-0.11, 0.43, 0.0)),
    ("ShinR", BONE_THIGH_R, (-0.13, 0.22, 0.0)),
    ("BeltTails", BONE_HIPS, (0.0, 0.49, 0.165)),
]


# ---------------------------------------------------------------------------
# Vector & Weight Helpers
# ---------------------------------------------------------------------------

def _v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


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


def _blend_weights(weight_dicts: Sequence[Dict[int, float]]) -> Dict[int, float]:
    acc: Dict[int, float] = {}
    inv = 1.0 / max(1, len(weight_dicts))
    for wd in weight_dicts:
        for b, w in wd.items():
            acc[b] = acc.get(b, 0.0) + w * inv
    return _normalize_weight_dict(acc)


def _normalize_weight_dict(wd: Dict[int, float]) -> Dict[int, float]:
    total = sum(wd.values())
    if total < 1e-9:
        return {BONE_HIPS: 1.0}
    return {b: w / total for b, w in wd.items() if w > 1e-5}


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

        # 1. Face points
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

        # 2. Edge points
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

        # 3. Updated original vertices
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

            np_x = (fx + 2.0 * rx + (n - 3.0) * p[0]) / n
            np_y = (fy + 2.0 * ry + (n - 3.0) * p[1]) / n
            np_z = (fz + 2.0 * rz + (n - 3.0) * p[2]) / n
            new_verts.append((np_x, np_y, np_z))
            new_wts.append(self.weights[vi])

        # Assemble combined vertex array: [orig_verts, face_pts, edge_pts]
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
        """Computes smooth area-weighted vertex normals and emits triangles per material."""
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

        # Emit per-material primitives with deduplicated vertices per primitive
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
                    # Simple cylindrical UV fallback
                    u = (math.atan2(pos[0], pos[2]) / (2.0 * math.pi)) + 0.5
                    v = pos[1]
                    vmap[vi] = prim.add_vertex(pos, nrm, (u, v), j, w)
                quad_out.append(vmap[vi])
            prim.add_triangle(quad_out[0], quad_out[1], quad_out[2])
            prim.add_triangle(quad_out[0], quad_out[2], quad_out[3])


# ---------------------------------------------------------------------------
# Continuous Chibi Body Control Cage Construction
# ---------------------------------------------------------------------------

def _oct_ring_positions(
    y: float,
    rx: float,
    rz: float,
    z_offset: float = 0.0,
    front_z_inset: float = 0.0,
    x_front_ratio: float = 0.44,
    z_side_ratio: float = 0.46,
) -> List[Tuple[float, float, float]]:
    """
    Generates 8 vertices around an octagonal ring in exact CCW order from +Y
    so quads connecting lower ring -> upper ring have outward-pointing normals:
      0: Front-Right (-xf, +zf)
      1: Front-Left  (+xf, +zf)
      2: Side-Left-Front (+rx, +zs)
      3: Side-Left-Back  (+rx, -zs)
      4: Back-Left   (+xf, -zf)
      5: Back-Right  (-xf, -zf)
      6: Side-Right-Back  (-rx, -zs)
      7: Side-Right-Front (-rx, +zs)
    """
    xf = rx * x_front_ratio
    zs = rz * z_side_ratio
    zf = rz - front_z_inset
    return [
        (-xf, y, z_offset + zf),
        (xf, y, z_offset + zf),
        (rx, y, z_offset + zs),
        (rx, y, z_offset - zs),
        (xf, y, z_offset - rz),
        (-xf, y, z_offset - rz),
        (-rx, y, z_offset - zs),
        (-rx, y, z_offset + zs),
    ]


def _extrude_loop(
    mesh: QuadMesh,
    loop: List[int],
    next_positions: List[Tuple[float, float, float]],
    next_weights: Dict[int, float],
    mat: str,
) -> List[int]:
    """
    Extrudes a 4-vertex directed loop [v0, v1, v2, v3] to 4 new vertices.
    Because the original socket face (v0, v1, v2, v3) is removed, each side
    quad (v_i, v_{i+1}, n_{i+1}, n_i) preserves outward normals!
    """
    nxt = [mesh.add_vert(p, next_weights) for p in next_positions]
    k = len(loop)
    for i in range(k):
        ni = (i + 1) % k
        mesh.add_quad(loop[i], loop[ni], nxt[ni], nxt[i], mat)
    return nxt


def _build_continuous_chibi_body() -> QuadMesh:
    mesh = QuadMesh()

    # 1. Define the 12 octagonal rings from Pelvis (y=0.40) -> Head Crown (y=1.68)
    # Note: Catmull-Clark slightly shrinks convex hulls (~8-10%), so control cage
    # radii are sized ~10% fuller than the target silhouette.
    ring_specs = [
        # (y, rx, rz, z_off, front_inset, weights)
        # 0: Pelvis / lower gi hem
        (0.39, 0.255, 0.190, 0.00, 0.00, {BONE_HIPS: 1.0}),
        # 1: Below belt (cinched waist)
        (0.45, 0.215, 0.165, 0.00, 0.00, {BONE_HIPS: 0.90, BONE_SPINE: 0.10}),
        # 2: Belt ridge bottom (puffed slightly outward)
        (0.47, 0.238, 0.186, 0.00, 0.00, {BONE_HIPS: 0.80, BONE_SPINE: 0.20}),
        # 3: Belt ridge top
        (0.54, 0.238, 0.186, 0.00, 0.00, {BONE_HIPS: 0.65, BONE_SPINE: 0.35}),
        # 4: Mid chest / above belt
        (0.60, 0.218, 0.168, 0.00, 0.00, {BONE_SPINE: 0.85, BONE_HIPS: 0.15}),
        # 5: Under-armpit (Arm socket bottom)
        (0.70, 0.228, 0.172, 0.00, 0.01, {BONE_SPINE: 1.0}),
        # 6: Shoulder top (Arm socket top)
        (0.84, 0.200, 0.152, 0.00, 0.015, {BONE_SPINE: 0.90, BONE_HEAD: 0.10}),
        # 7: Cute cinched chibi neck
        (0.89, 0.115, 0.105, 0.00, 0.00, {BONE_HEAD: 0.65, BONE_SPINE: 0.35}),
        # 8: Lower head / chubby cheeks
        (1.01, 0.370, 0.360, 0.00, 0.00, {BONE_HEAD: 1.0}),
        # 9: Mid-lower head (widest cute sphere equator)
        (1.18, 0.455, 0.445, 0.00, 0.00, {BONE_HEAD: 1.0}),
        # 10: Mid-upper head
        (1.37, 0.450, 0.440, 0.00, 0.00, {BONE_HEAD: 1.0}),
        # 11: Upper head crown
        (1.54, 0.335, 0.328, 0.00, 0.00, {BONE_HEAD: 1.0}),
        # 12: Top head cap
        (1.66, 0.165, 0.160, 0.00, 0.00, {BONE_HEAD: 1.0}),
    ]

    rings: List[List[int]] = []
    for y, rx, rz, z_off, f_inset, wdict in ring_specs:
        pts = _oct_ring_positions(y, rx, rz, z_offset=z_off, front_z_inset=f_inset)
        rings.append([mesh.add_vert(p, wdict) for p in pts])

    # Connect rings 0..12 with quads, skipping Face 2 & Face 6 on ring 5->6 (arm sockets!)
    for r in range(len(rings) - 1):
        lo = rings[r]
        hi = rings[r + 1]
        for i in range(8):
            # Leave arm sockets open on ring 5 -> 6
            if r == 5 and i in (2, 6):
                continue

            ni = (i + 1) % 8
            # Assign material cleanly by anatomical band
            if r == 2:
                # Belt band (Mat_TeamColor)
                mat = "Mat_TeamColor"
            elif r >= 7:
                # Neck & Head (Mat_TeamColor)
                mat = "Mat_TeamColor"
            elif r in (5, 6) and i == 0:
                # Front-center karate gi V-neck recess
                mat = "Mat_GiAccent"
            else:
                mat = "Mat_GiWhite"

            mesh.add_quad(lo[i], lo[ni], hi[ni], hi[i], mat)

    # Close Top of Head (Ring 12) with 3 pure quads facing +Y (zero poles!)
    top = rings[-1]
    mesh.add_quad(top[0], top[1], top[4], top[5], "Mat_TeamColor")
    mesh.add_quad(top[1], top[2], top[3], top[4], "Mat_TeamColor")
    mesh.add_quad(top[5], top[6], top[7], top[0], "Mat_TeamColor")

    # 2. EXTRUDE ARMS DIRECTLY FROM TORSO SIDE SOCKETS (Ring 5 -> Ring 6)
    # Left socket (Face 2, +X): boundary loop in torso is lo[2]->lo[3]->hi[3]->hi[2]
    # Right socket (Face 6, -X): boundary loop in torso is lo[6]->lo[7]->hi[7]->hi[6]
    lo_arm = rings[5]
    hi_arm = rings[6]

    for side, socket, sh_b, arm_b, fa_b in [
        (1.0, [lo_arm[2], lo_arm[3], hi_arm[3], hi_arm[2]], BONE_SHOULDER_L, BONE_ARM_L, BONE_FOREARM_L),
        (-1.0, [lo_arm[6], lo_arm[7], hi_arm[7], hi_arm[6]], BONE_SHOULDER_R, BONE_ARM_R, BONE_FOREARM_R),
    ]:
        # Helper to build 4 corner points matching the exact socket orientation:
        # Left (+1):  [0]=bot-front, [1]=bot-back, [2]=top-back, [3]=top-front
        # Right (-1): [0]=bot-back,  [1]=bot-front,[2]=top-front,[3]=top-back
        def arm_section(cx, cy, cz, ry, rz):
            if side > 0:
                return [
                    (cx, cy - ry, cz + rz),
                    (cx, cy - ry, cz - rz),
                    (cx, cy + ry, cz - rz),
                    (cx, cy + ry, cz + rz),
                ]
            else:
                return [
                    (cx, cy - ry, cz - rz),
                    (cx, cy - ry, cz + rz),
                    (cx, cy + ry, cz + rz),
                    (cx, cy + ry, cz - rz),
                ]

        arm_steps = [
            # (x_mag, y, z, ry, rz, mat, weights)
            (0.28, 0.75, 0.005, 0.078, 0.076, "Mat_GiWhite", {sh_b: 0.45, arm_b: 0.55}),
            (0.36, 0.68, 0.018, 0.072, 0.072, "Mat_GiWhite", {arm_b: 0.70, fa_b: 0.30}),
            (0.43, 0.60, 0.038, 0.076, 0.076, "Mat_GiWhite", {fa_b: 0.90, arm_b: 0.10}),
            # Wrist cuff transition to glove
            (0.47, 0.56, 0.052, 0.056, 0.056, "Mat_GiAccent", {fa_b: 1.0}),
            # Puffy rounded chibi karate glove / mitt
            (0.52, 0.51, 0.074, 0.095, 0.098, "Mat_TeamColor", {fa_b: 1.0}),
            (0.57, 0.47, 0.092, 0.068, 0.070, "Mat_TeamColor", {fa_b: 1.0}),
        ]

        cur = socket
        for x_mag, cy, cz, ry, rz, mat, wdict in arm_steps:
            pts = arm_section(side * x_mag, cy, cz, ry, rz)
            cur = _extrude_loop(mesh, cur, pts, wdict, mat)

        # Cap the glove tip cleanly with a single quad (outward winding matches socket!)
        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_TeamColor")

    # 3. PELVIS CROTCH BRIDGE + CONTINUOUS LEG EXTRUSIONS (Ring 0)
    pelvis = rings[0]
    # Central crotch quad facing -Y
    mesh.add_quad(pelvis[0], pelvis[5], pelvis[4], pelvis[1], "Mat_GiWhite")

    # Left Leg socket: [pelvis[1], pelvis[4], pelvis[3], pelvis[2]]
    #   [0]=front-inner, [1]=back-inner, [2]=back-outer, [3]=front-outer
    # Right Leg socket: [pelvis[5], pelvis[0], pelvis[7], pelvis[6]]
    #   [0]=back-inner, [1]=front-inner, [2]=front-outer, [3]=back-outer
    for side, socket, th_b, sh_b in [
        (1.0, [pelvis[1], pelvis[4], pelvis[3], pelvis[2]], BONE_THIGH_L, BONE_SHIN_L),
        (-1.0, [pelvis[5], pelvis[0], pelvis[7], pelvis[6]], BONE_THIGH_R, BONE_SHIN_R),
    ]:
        def leg_section(cx, cy, cz, rx, rz):
            if side > 0:
                return [
                    (cx - rx, cy, cz + rz),  # front-inner
                    (cx - rx, cy, cz - rz),  # back-inner
                    (cx + rx, cy, cz - rz),  # back-outer
                    (cx + rx, cy, cz + rz),  # front-outer
                ]
            else:
                return [
                    (cx + rx, cy, cz - rz),  # back-inner
                    (cx + rx, cy, cz + rz),  # front-inner
                    (cx - rx, cy, cz + rz),  # front-outer
                    (cx - rx, cy, cz - rz),  # back-outer
                ]

        leg_steps = [
            # (x_mag, y, z, rx, rz, mat, weights)
            (0.135, 0.34, 0.00, 0.092, 0.095, "Mat_GiWhite", {th_b: 0.85, BONE_HIPS: 0.15}),
            # Knee edge loop
            (0.145, 0.23, 0.00, 0.086, 0.088, "Mat_GiWhite", {th_b: 0.45, sh_b: 0.55}),
            # Lower trouser cuff
            (0.150, 0.12, 0.00, 0.088, 0.090, "Mat_GiWhite", {sh_b: 1.0}),
            # Ankle pinch -> karate foot protector
            (0.150, 0.08, 0.015, 0.068, 0.082, "Mat_TeamColor", {sh_b: 1.0}),
            # Cute rounded foot pad extending forward (+Z)
            (0.152, 0.042, 0.048, 0.076, 0.122, "Mat_TeamColor", {sh_b: 1.0}),
            # Flat sole resting on y=0.0
            (0.152, 0.000, 0.045, 0.062, 0.102, "Mat_TeamColor", {sh_b: 1.0}),
        ]

        cur = socket
        for x_mag, cy, cz, rx, rz, mat, wdict in leg_steps:
            pts = leg_section(side * x_mag, cy, cz, rx, rz)
            cur = _extrude_loop(mesh, cur, pts, wdict, mat)

        # Cap the sole cleanly facing -Y
        mesh.add_quad(cur[0], cur[1], cur[2], cur[3], "Mat_TeamColor")

    mesh.assert_manifold("ChibiBody")
    return mesh


def _build_subdivided_belt_knot_and_tails() -> QuadMesh:
    """Builds a soft, organic Catmull-Clark subdivided belt knot & two tails."""
    mesh = QuadMesh()

    def add_box_cage(
        cx: float, cy: float, cz: float,
        hx: float, hy: float, hz: float,
        tilt_x_deg: float, tilt_z_deg: float,
        wdict: Dict[int, float],
        mat: str = "Mat_TeamColor",
    ):
        rx = math.radians(tilt_x_deg)
        rz = math.radians(tilt_z_deg)
        crx, srx = math.cos(rx), math.sin(rx)
        crz, srz = math.cos(rz), math.sin(rz)

        def xf(x, y, z):
            y1 = y * crx - z * srx
            z1 = y * srx + z * crx
            x2 = x * crz - y1 * srz
            y2 = x * srz + y1 * crz
            return (cx + x2, cy + y2, cz + z1)

        # 8 corners of box
        v = [
            mesh.add_vert(xf(-hx, -hy, hz), wdict),  # 0: L B F
            mesh.add_vert(xf(hx, -hy, hz), wdict),   # 1: R B F
            mesh.add_vert(xf(hx, hy, hz), wdict),    # 2: R T F
            mesh.add_vert(xf(-hx, hy, hz), wdict),   # 3: L T F
            mesh.add_vert(xf(-hx, -hy, -hz), wdict), # 4: L B B
            mesh.add_vert(xf(hx, -hy, -hz), wdict),  # 5: R B B
            mesh.add_vert(xf(hx, hy, -hz), wdict),   # 6: R T B
            mesh.add_vert(xf(-hx, hy, -hz), wdict),  # 7: L T B
        ]
        # 6 outward quads
        mesh.add_quad(v[0], v[1], v[2], v[3], mat)  # +Z
        mesh.add_quad(v[5], v[4], v[7], v[6], mat)  # -Z
        mesh.add_quad(v[1], v[5], v[6], v[2], mat)  # +X
        mesh.add_quad(v[4], v[0], v[3], v[7], mat)  # -X
        mesh.add_quad(v[3], v[2], v[6], v[7], mat)  # +Y
        mesh.add_quad(v[4], v[5], v[1], v[0], mat)  # -Y

    # Soft pillowy belt knot
    add_box_cage(0.0, 0.50, 0.175, 0.056, 0.048, 0.042, 0.0, 0.0, {BONE_BELT_TAILS: 0.75, BONE_HIPS: 0.25})
    # Left & right hanging belt tails
    add_box_cage(0.068, 0.405, 0.188, 0.028, 0.105, 0.016, -12.0, 24.0, {BONE_BELT_TAILS: 1.0})
    add_box_cage(-0.068, 0.405, 0.188, 0.028, 0.105, 0.016, -12.0, -24.0, {BONE_BELT_TAILS: 1.0})

    mesh.assert_manifold("BeltKnotTails")
    return mesh.subdivide(levels=2)


# ---------------------------------------------------------------------------
# Surface-Conformed Curved Face Patch (2x Larger Expression Coverage)
# ---------------------------------------------------------------------------

def _ray_triangle_intersect(
    orig: Tuple[float, float, float],
    direction: Tuple[float, float, float],
    v0: Tuple[float, float, float],
    v1: Tuple[float, float, float],
    v2: Tuple[float, float, float],
) -> Optional[float]:
    """Möller–Trumbore ray-triangle intersection returning distance t > 0 or None."""
    e1 = _v_sub(v1, v0)
    e2 = _v_sub(v2, v0)
    h = _v_cross(direction, e2)
    a = _v_dot(e1, h)
    if abs(a) < 1e-8:
        return None
    f = 1.0 / a
    s = _v_sub(orig, v0)
    u = f * _v_dot(s, h)
    if u < -1e-5 or u > 1.0 + 1e-5:
        return None
    q = _v_cross(s, e1)
    v = f * _v_dot(direction, q)
    if v < -1e-5 or u + v > 1.0 + 1e-5:
        return None
    t = f * _v_dot(e2, q)
    return t if t > 1e-5 else None


def _add_conformed_face_patch(
    prim: PrimitiveData,
    head_mesh: QuadMesh,
    head_center: Tuple[float, float, float] = (0.0, 1.275, 0.0),
    surface_offset: float = 0.006,
    yaw_deg: float = 62.0,
    pitch_deg: float = 55.0,
    seg_u: int = 16,
    seg_v: int = 16,
) -> None:
    """
    Projects a curved face decal patch directly onto the actual subdivided
    chibi head surface so it hugs the continuous head tightly with zero
    clipping and displays the facial expression at ~2x size.
    """
    # Collect front-hemisphere head triangles for fast raycasting
    head_tris = []
    for a, b, c, d, mat in head_mesh.quads:
        if mat != "Mat_TeamColor":
            continue
        va, vb, vc, vd = head_mesh.verts[a], head_mesh.verts[b], head_mesh.verts[c], head_mesh.verts[d]
        if max(va[1], vb[1], vc[1], vd[1]) < 0.88:
            continue
        if max(va[2], vb[2], vc[2], vd[2]) < -0.05:
            continue
        head_tris.append((va, vb, vc))
        head_tris.append((va, vc, vd))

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

            ray_dir = (cp * syaw, sp, cp * cyaw)

            best_t = 0.395
            for v0, v1, v2 in head_tris:
                t = _ray_triangle_intersect(head_center, ray_dir, v0, v1, v2)
                if t is not None and t > 0.15:
                    best_t = t
                    break

            r = best_t + surface_offset
            px = head_center[0] + ray_dir[0] * r
            py = head_center[1] + ray_dir[1] * r
            pz = head_center[2] + ray_dir[2] * r

            # UVs map to tile (0, 0) of the 4x4 sprite sheet
            prim.add_vertex((px, py, pz), ray_dir, (tu * 0.25, tv * 0.25), joints, weights)

    stride = seg_u + 1
    for iv in range(seg_v):
        for iu in range(seg_u):
            tl = base + iv * stride + iu
            tr = tl + 1
            bl = tl + stride
            br = bl + 1
            prim.add_triangle(tl, bl, br)
            prim.add_triangle(tl, br, tr)


def build_karateka_primitives() -> List[PrimitiveData]:
    """Builds the continuous subdivided chibi karateka mesh + conformed face patch."""
    p_team = PrimitiveData("Mat_TeamColor")
    p_gi = PrimitiveData("Mat_GiWhite")
    p_accent = PrimitiveData("Mat_GiAccent")
    p_face = PrimitiveData("Mat_Face")

    prim_map = {
        "Mat_TeamColor": p_team,
        "Mat_GiWhite": p_gi,
        "Mat_GiAccent": p_accent,
    }

    # Build continuous all-quad chibi control cage and apply 2x Catmull-Clark subdivision
    control_cage = _build_continuous_chibi_body()
    smooth_body = control_cage.subdivide(levels=2)
    smooth_body.emit_to_primitives(prim_map)

    # Soft subdivided belt knot & swinging tails
    belt_knot = _build_subdivided_belt_knot_and_tails()
    belt_knot.emit_to_primitives(prim_map)

    # Conformed curved face patch (2x larger coverage) projected onto the subdivided head
    _add_conformed_face_patch(p_face, smooth_body)

    return [p_team, p_gi, p_accent, p_face]
