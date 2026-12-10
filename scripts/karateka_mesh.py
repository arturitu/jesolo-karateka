#!/usr/bin/env python3
"""
Procedural 3D chibi karateka mesh and 15-bone skeleton generator.

Designed for high-performance GPU skinning (low poly ~2.4k tris, compact 15-bone rig)
so hundreds of animated instances can render smoothly in Three.js.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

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
    ("Head", BONE_SPINE, (0.0, 0.86, 0.0)),
    ("ShoulderL", BONE_SPINE, (0.16, 0.78, 0.0)),
    ("ArmL", BONE_SHOULDER_L, (0.25, 0.76, 0.0)),
    ("ForearmL", BONE_ARM_L, (0.37, 0.63, 0.03)),
    ("ShoulderR", BONE_SPINE, (-0.16, 0.78, 0.0)),
    ("ArmR", BONE_SHOULDER_R, (-0.25, 0.76, 0.0)),
    ("ForearmR", BONE_ARM_R, (-0.37, 0.63, 0.03)),
    ("ThighL", BONE_HIPS, (0.11, 0.44, 0.0)),
    ("ShinL", BONE_THIGH_L, (0.13, 0.22, 0.0)),
    ("ThighR", BONE_HIPS, (-0.11, 0.44, 0.0)),
    ("ShinR", BONE_THIGH_R, (-0.13, 0.22, 0.0)),
    ("BeltTails", BONE_HIPS, (0.0, 0.50, 0.16)),
]


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-8:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def _add_ellipsoid(
    prim: PrimitiveData,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    joints: Tuple[int, int, int, int],
    weights: Tuple[float, float, float, float],
    seg_u: int = 20,
    seg_v: int = 14,
) -> None:
    cx, cy, cz = center
    rx, ry, rz = radii
    base = len(prim.positions)

    for iv in range(seg_v + 1):
        phi = math.pi * iv / seg_v  # 0 (north pole +Y) -> pi (south pole -Y)
        sp, cp = math.sin(phi), math.cos(phi)
        for iu in range(seg_u + 1):
            theta = 2.0 * math.pi * iu / seg_u
            st, ct = math.sin(theta), math.cos(theta)

            nx, ny, nz = sp * st, cp, sp * ct
            px = cx + rx * nx
            py = cy + ry * ny
            pz = cz + rz * nz

            # Surface normal for ellipsoid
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


def _add_lofted_tube(
    prim: PrimitiveData,
    rings: List[Tuple[Tuple[float, float, float], float, float, Tuple[int, int, int, int], Tuple[float, float, float, float]]],
    seg_u: int = 16,
    cap_start: bool = True,
    cap_end: bool = True,
    axis_hint: Optional[Tuple[float, float, float]] = None,
) -> None:
    """
    Lofts an elliptical cross-section along a sequence of rings.
    Each ring: (center_xyz, radius_x, radius_z, joints, weights)
    Rings are ordered along the limb/torso axis.
    """
    n_rings = len(rings)
    if n_rings < 2:
        return

    # Compute tangent and orthonormal frame (right, forward) per ring
    frames = []
    for i in range(n_rings):
        if i == 0:
            tang = _v_sub(rings[1][0], rings[0][0])
        elif i == n_rings - 1:
            tang = _v_sub(rings[-1][0], rings[-2][0])
        else:
            tang = _v_sub(rings[i + 1][0], rings[i - 1][0])
        tang = _v_norm(tang)

        up_ref = axis_hint if axis_hint is not None else (0.0, 0.0, 1.0)
        if abs(tang[0] * up_ref[0] + tang[1] * up_ref[1] + tang[2] * up_ref[2]) > 0.92:
            up_ref = (1.0, 0.0, 0.0)
        right = _v_norm(_v_cross(up_ref, tang))
        fwd = _v_norm(_v_cross(tang, right))
        frames.append((tang, right, fwd))

    base = len(prim.positions)
    for ir, (center, rx, rz, joints, weights) in enumerate(rings):
        _, right, fwd = frames[ir]
        v_coord = ir / max(1, n_rings - 1)
        for iu in range(seg_u + 1):
            theta = 2.0 * math.pi * iu / seg_u
            ct, st = math.cos(theta), math.sin(theta)
            offset = _v_add(_v_mul(right, rx * ct), _v_mul(fwd, rz * st))
            pos = _v_add(center, offset)
            norm = _v_norm(_v_add(_v_mul(right, ct / max(rx, 1e-4)), _v_mul(fwd, st / max(rz, 1e-4))))
            prim.add_vertex(pos, norm, (iu / seg_u, v_coord), joints, weights)

    stride = seg_u + 1
    for ir in range(n_rings - 1):
        for iu in range(seg_u):
            a = base + ir * stride + iu
            b = a + 1
            c = a + stride
            d = c + 1
            prim.add_triangle(a, b, c)
            prim.add_triangle(b, d, c)

    if cap_start:
        c0, _, _, j0, w0 = rings[0]
        t0 = _v_mul(frames[0][0], -1.0)
        center_idx = prim.add_vertex(c0, t0, (0.5, 0.0), j0, w0)
        for iu in range(seg_u):
            a = base + iu
            b = base + iu + 1
            prim.add_triangle(center_idx, b, a)

    if cap_end:
        cn, _, _, jn, wn = rings[-1]
        tn = frames[-1][0]
        center_idx = prim.add_vertex(cn, tn, (0.5, 1.0), jn, wn)
        ring_base = base + (n_rings - 1) * stride
        for iu in range(seg_u):
            a = ring_base + iu
            b = ring_base + iu + 1
            prim.add_triangle(center_idx, a, b)


def _add_face_patch(
    prim: PrimitiveData,
    head_center: Tuple[float, float, float],
    radius: float,
    yaw_deg: float = 48.0,
    pitch_deg: float = 46.0,
    seg_u: int = 12,
    seg_v: int = 12,
) -> None:
    """
    Curved spherical patch sitting just in front (+Z) of the head.
    UVs span [0.0, 0.25] x [0.0, 0.25] (tile 0,0 = REPOSO / NEUTRAL by default).
    """
    cx, cy, cz = head_center
    yaw_rad = math.radians(yaw_deg)
    pitch_rad = math.radians(pitch_deg)

    base = len(prim.positions)
    joints = (BONE_HEAD, 0, 0, 0)
    weights = (1.0, 0.0, 0.0, 0.0)

    for iv in range(seg_v + 1):
        tv = iv / seg_v  # 0 (top) -> 1 (bottom)
        pitch = pitch_rad * (1.0 - 2.0 * tv)  # +pitch (top) -> -pitch (bottom)
        cp, sp = math.cos(pitch), math.sin(pitch)
        for iu in range(seg_u + 1):
            tu = iu / seg_u  # 0 (viewer left = -X) -> 1 (viewer right = +X)
            yaw = yaw_rad * (2.0 * tu - 1.0)  # -yaw (-X) -> +yaw (+X)
            cyaw, syaw = math.cos(yaw), math.sin(yaw)

            nx = cp * syaw
            ny = sp
            nz = cp * cyaw

            px = cx + radius * nx
            py = cy + radius * ny
            pz = cz + radius * nz

            # Map directly to cell (0, 0) of the 4x4 sprite sheet
            u = tu * 0.25
            v = tv * 0.25
            prim.add_vertex((px, py, pz), (nx, ny, nz), (u, v), joints, weights)

    stride = seg_u + 1
    for iv in range(seg_v):
        for iu in range(seg_u):
            tl = base + iv * stride + iu
            tr = tl + 1
            bl = tl + stride
            br = bl + 1
            # Outward (+Z) winding
            prim.add_triangle(tl, bl, br)
            prim.add_triangle(tl, br, tr)


def _add_rounded_box(
    prim: PrimitiveData,
    center: Tuple[float, float, float],
    half_extents: Tuple[float, float, float],
    joints: Tuple[int, int, int, int],
    weights: Tuple[float, float, float, float],
    tilt_x_deg: float = 0.0,
    tilt_z_deg: float = 0.0,
) -> None:
    """Adds a softly beveled box/ribbon segment (used for belt tails and gi lapels)."""
    cx, cy, cz = center
    hx, hy, hz = half_extents
    rx = math.radians(tilt_x_deg)
    rz = math.radians(tilt_z_deg)
    crx, srx = math.cos(rx), math.sin(rx)
    crz, srz = math.cos(rz), math.sin(rz)

    def xform(x, y, z):
        # Rotate X then Z
        y1 = y * crx - z * srx
        z1 = y * srx + z * crx
        x2 = x * crz - y1 * srz
        y2 = x * srz + y1 * crz
        return (cx + x2, cy + y2, cz + z1)

    def xnorm(nx, ny, nz):
        y1 = ny * crx - nz * srx
        z1 = ny * srx + nz * crx
        x2 = nx * crz - y1 * srz
        y2 = nx * srz + y1 * crz
        return _v_norm((x2, y2, z1))

    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    for n, corners in faces:
        base = len(prim.positions)
        tn = xnorm(*n)
        for u, v, c in zip((0, 1, 1, 0), (0, 0, 1, 1), corners):
            prim.add_vertex(xform(*c), tn, (float(u), float(v)), joints, weights)
        prim.add_triangle(base, base + 1, base + 2)
        prim.add_triangle(base, base + 2, base + 3)


def build_karateka_primitives() -> List[PrimitiveData]:
    """Builds all skinned mesh primitives for the chibi karateka."""
    p_team = PrimitiveData("Mat_TeamColor")
    p_gi = PrimitiveData("Mat_GiWhite")
    p_accent = PrimitiveData("Mat_GiAccent")
    p_face = PrimitiveData("Mat_Face")

    # 1. HEAD (Glossy spherical team-colored head) + FACE PATCH
    head_center = (0.0, 1.24, 0.0)
    _add_ellipsoid(
        p_team,
        center=head_center,
        radii=(0.395, 0.385, 0.390),
        joints=(BONE_HEAD, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        seg_u=28,
        seg_v=18,
    )
    _add_face_patch(
        p_face,
        head_center=head_center,
        radius=0.402,
        yaw_deg=48.0,
        pitch_deg=45.0,
        seg_u=14,
        seg_v=14,
    )

    # Small neck connector (dark/shadowed under chin)
    _add_ellipsoid(
        p_team,
        center=(0.0, 0.87, 0.0),
        radii=(0.095, 0.06, 0.095),
        joints=(BONE_HEAD, BONE_SPINE, 0, 0),
        weights=(0.6, 0.4, 0.0, 0.0),
        seg_u=12,
        seg_v=8,
    )

    # 2. TORSO / KARATE GI JACKET & SKIRT
    torso_rings = [
        # Flared gi skirt bottom
        ((0.0, 0.35, 0.0), 0.245, 0.175, (BONE_HIPS, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        ((0.0, 0.43, 0.0), 0.220, 0.160, (BONE_HIPS, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        # Waist (cinched under belt)
        ((0.0, 0.50, 0.0), 0.185, 0.140, (BONE_HIPS, BONE_SPINE, 0, 0), (0.75, 0.25, 0.0, 0.0)),
        # Mid torso
        ((0.0, 0.62, 0.0), 0.195, 0.148, (BONE_SPINE, BONE_HIPS, 0, 0), (0.75, 0.25, 0.0, 0.0)),
        # Chest
        ((0.0, 0.75, 0.0), 0.205, 0.150, (BONE_SPINE, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        # Shoulders / collar base
        ((0.0, 0.84, 0.0), 0.165, 0.125, (BONE_SPINE, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
    ]
    _add_lofted_tube(p_gi, torso_rings, seg_u=20, cap_start=True, cap_end=True)

    # V-neck karate gi lapels (raised white strips + dark inner V shadow)
    _add_rounded_box(
        p_gi,
        center=(0.048, 0.69, 0.148),
        half_extents=(0.024, 0.155, 0.016),
        joints=(BONE_SPINE, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        tilt_x_deg=-4.0,
        tilt_z_deg=-22.0,
    )
    _add_rounded_box(
        p_gi,
        center=(-0.048, 0.69, 0.148),
        half_extents=(0.024, 0.155, 0.016),
        joints=(BONE_SPINE, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        tilt_x_deg=-4.0,
        tilt_z_deg=22.0,
    )
    # Dark V-neck inner crease accent
    _add_rounded_box(
        p_accent,
        center=(0.0, 0.76, 0.136),
        half_extents=(0.042, 0.075, 0.012),
        joints=(BONE_SPINE, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        tilt_x_deg=-6.0,
    )

    # 3. KARATE BELT (OBI) + KNOT + HANGING TAILS
    belt_rings = [
        ((0.0, 0.468, 0.0), 0.205, 0.158, (BONE_HIPS, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        ((0.0, 0.502, 0.0), 0.214, 0.166, (BONE_HIPS, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        ((0.0, 0.536, 0.0), 0.205, 0.158, (BONE_HIPS, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
    ]
    _add_lofted_tube(p_team, belt_rings, seg_u=20, cap_start=True, cap_end=True)

    # Belt knot
    _add_ellipsoid(
        p_team,
        center=(0.0, 0.50, 0.168),
        radii=(0.048, 0.042, 0.036),
        joints=(BONE_BELT_TAILS, BONE_HIPS, 0, 0),
        weights=(0.7, 0.3, 0.0, 0.0),
        seg_u=12,
        seg_v=8,
    )
    # Two hanging belt tails
    _add_rounded_box(
        p_team,
        center=(0.062, 0.405, 0.178),
        half_extents=(0.024, 0.095, 0.012),
        joints=(BONE_BELT_TAILS, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        tilt_x_deg=-10.0,
        tilt_z_deg=24.0,
    )
    _add_rounded_box(
        p_team,
        center=(-0.062, 0.405, 0.178),
        half_extents=(0.024, 0.095, 0.012),
        joints=(BONE_BELT_TAILS, 0, 0, 0),
        weights=(1.0, 0.0, 0.0, 0.0),
        tilt_x_deg=-10.0,
        tilt_z_deg=-24.0,
    )

    # 4. ARMS (Left = +X, Right = -X) + PADDED KARATE GLOVES
    for side, sh_b, arm_b, fa_b in [
        (1.0, BONE_SHOULDER_L, BONE_ARM_L, BONE_FOREARM_L),
        (-1.0, BONE_SHOULDER_R, BONE_ARM_R, BONE_FOREARM_R),
    ]:
        # Shoulder cap
        _add_ellipsoid(
            p_gi,
            center=(side * 0.21, 0.77, 0.0),
            radii=(0.088, 0.082, 0.085),
            joints=(sh_b, BONE_SPINE, 0, 0),
            weights=(0.75, 0.25, 0.0, 0.0),
            seg_u=14,
            seg_v=10,
        )

        # Arm gi sleeve (shoulder -> elbow -> wrist)
        arm_rings = [
            ((side * 0.22, 0.77, 0.00), 0.075, 0.075, (arm_b, sh_b, 0, 0), (0.65, 0.35, 0.0, 0.0)),
            ((side * 0.31, 0.70, 0.015), 0.068, 0.068, (arm_b, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
            ((side * 0.37, 0.63, 0.03), 0.066, 0.066, (arm_b, fa_b, 0, 0), (0.45, 0.55, 0.0, 0.0)),
            ((side * 0.44, 0.56, 0.055), 0.072, 0.072, (fa_b, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        ]
        _add_lofted_tube(p_gi, arm_rings, seg_u=14, cap_start=True, cap_end=True, axis_hint=(0.0, 1.0, 0.0))

        # Wrist strap accent
        _add_ellipsoid(
            p_accent,
            center=(side * 0.46, 0.54, 0.062),
            radii=(0.052, 0.052, 0.052),
            joints=(fa_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=12,
            seg_v=8,
        )

        # Padded karate mitt / glove (team colored)
        _add_ellipsoid(
            p_team,
            center=(side * 0.51, 0.495, 0.085),
            radii=(0.084, 0.080, 0.088),
            joints=(fa_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=16,
            seg_v=12,
        )
        # Cute thumb bulb on the inner-top side of the glove
        _add_ellipsoid(
            p_team,
            center=(side * 0.465, 0.525, 0.138),
            radii=(0.038, 0.038, 0.044),
            joints=(fa_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=10,
            seg_v=8,
        )

    # 5. LEGS (Left = +X, Right = -X) + KARATE FOOT PROTECTORS
    for side, th_b, sh_b in [
        (1.0, BONE_THIGH_L, BONE_SHIN_L),
        (-1.0, BONE_THIGH_R, BONE_SHIN_R),
    ]:
        leg_rings = [
            ((side * 0.11, 0.44, 0.0), 0.098, 0.095, (th_b, BONE_HIPS, 0, 0), (0.7, 0.3, 0.0, 0.0)),
            ((side * 0.12, 0.33, 0.0), 0.086, 0.084, (th_b, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
            ((side * 0.13, 0.22, 0.0), 0.080, 0.080, (th_b, sh_b, 0, 0), (0.4, 0.6, 0.0, 0.0)),
            ((side * 0.14, 0.11, 0.0), 0.082, 0.082, (sh_b, 0, 0, 0), (1.0, 0.0, 0.0, 0.0)),
        ]
        _add_lofted_tube(p_gi, leg_rings, seg_u=14, cap_start=True, cap_end=True)

        # Foot protector (team colored) resting cleanly on y=0.0
        _add_ellipsoid(
            p_team,
            center=(side * 0.145, 0.052, 0.048),
            radii=(0.070, 0.052, 0.112),
            joints=(sh_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=14,
            seg_v=10,
        )
        # Subtle dark sole pad under foot
        _add_ellipsoid(
            p_accent,
            center=(side * 0.145, 0.014, 0.045),
            radii=(0.062, 0.015, 0.098),
            joints=(sh_b, 0, 0, 0),
            weights=(1.0, 0.0, 0.0, 0.0),
            seg_u=12,
            seg_v=6,
        )

    return [p_team, p_gi, p_accent, p_face]
