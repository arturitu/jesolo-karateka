#!/usr/bin/env python3
"""
Defines all 16 skeletal animations matching the 4x4 expression & pose reference sheet,
plus a periodic damped-spring physics baker that generates overlapping cloth-inertia
keyframes for the 4 articulated obi belt bones (BeltL_1, BeltL_2, BeltR_1, BeltR_2).

Because the secondary belt inertia is baked directly into the GLB bone tracks,
it works with ZERO runtime physics cost when rendering hundreds of instanced characters.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from glb_builder import deg_to_quat
from karateka_mesh import (
    BONES,
    BONE_ARM_L,
    BONE_ARM_R,
    BONE_BELT_L1,
    BONE_BELT_L2,
    BONE_BELT_R1,
    BONE_BELT_R2,
    BONE_FOREARM_L,
    BONE_FOREARM_R,
    BONE_HEAD,
    BONE_HIPS,
    BONE_SHIN_L,
    BONE_SHIN_R,
    BONE_SHOULDER_L,
    BONE_SHOULDER_R,
    BONE_SPINE,
    BONE_THIGH_L,
    BONE_THIGH_R,
)

HIPS_REST = BONES[BONE_HIPS][2]


ANIMATION_CATALOG = [
    {"id": "idle",        "label": "Reposo / Neutral",       "row": 0, "col": 0},
    {"id": "focus",       "label": "Concentrado",            "row": 0, "col": 1},
    {"id": "kiai_attack", "label": "Kiai / Ataque",          "row": 0, "col": 2},
    {"id": "fury_combat", "label": "Furia / Combate",        "row": 0, "col": 3},
    {"id": "shock",       "label": "Sorpresa / Shock",       "row": 1, "col": 0},
    {"id": "hit_damage",  "label": "Golpeado / Daño",        "row": 1, "col": 1},
    {"id": "dizzy",       "label": "Mareado / Débil",        "row": 1, "col": 2},
    {"id": "defeated",    "label": "Derrotado / Triste",     "row": 1, "col": 3},
    {"id": "victory",     "label": "Victoria / Celebración", "row": 2, "col": 0},
    {"id": "bow",         "label": "Saludo / Respeto",       "row": 2, "col": 1},
    {"id": "taunt",       "label": "Burla / Provocación",    "row": 2, "col": 2},
    {"id": "meditation",  "label": "Meditación",             "row": 2, "col": 3},
    {"id": "block",       "label": "Bloqueo / Defensa",      "row": 3, "col": 0},
    {"id": "exhausted",   "label": "Agotado / Cansado",      "row": 3, "col": 1},
    {"id": "dodge",       "label": "Esquive / Rapidez",      "row": 3, "col": 2},
    {"id": "proud",       "label": "Orgulloso",              "row": 3, "col": 3},
]


BODY_ANIM_BONES = [
    BONE_HIPS,
    BONE_SPINE,
    BONE_HEAD,
    BONE_SHOULDER_L,
    BONE_ARM_L,
    BONE_FOREARM_L,
    BONE_SHOULDER_R,
    BONE_ARM_R,
    BONE_FOREARM_R,
    BONE_THIGH_L,
    BONE_SHIN_L,
    BONE_THIGH_R,
    BONE_SHIN_R,
]

BELT_BONES = [BONE_BELT_L1, BONE_BELT_L2, BONE_BELT_R1, BONE_BELT_R2]


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def _sample_keyframes(
    keyframes: List[Tuple[float, Dict[int, Tuple[float, float, float]], Tuple[float, float, float]]],
    t: float,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Linearly samples (hips_rot_deg, hips_delta_xyz) at time t within the clip."""
    if t <= keyframes[0][0]:
        return keyframes[0][1].get(BONE_HIPS, (0.0, 0.0, 0.0)), keyframes[0][2]
    if t >= keyframes[-1][0]:
        return keyframes[-1][1].get(BONE_HIPS, (0.0, 0.0, 0.0)), keyframes[-1][2]

    for i in range(len(keyframes) - 1):
        t0, r0, d0 = keyframes[i]
        t1, r1, d1 = keyframes[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            hr0 = r0.get(BONE_HIPS, (0.0, 0.0, 0.0))
            hr1 = r1.get(BONE_HIPS, (0.0, 0.0, 0.0))
            hr = (
                hr0[0] + (hr1[0] - hr0[0]) * u,
                hr0[1] + (hr1[1] - hr0[1]) * u,
                hr0[2] + (hr1[2] - hr0[2]) * u,
            )
            hd = (
                d0[0] + (d1[0] - d0[0]) * u,
                d0[1] + (d1[1] - d0[1]) * u,
                d0[2] + (d1[2] - d0[2]) * u,
            )
            return hr, hd
    return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)


def _bake_belt_inertia(
    keyframes: List[Tuple[float, Dict[int, Tuple[float, float, float]], Tuple[float, float, float]]],
) -> Dict[int, List[Tuple[float, Tuple[float, float, float, float]]]]:
    """
    Runs a periodic damped-spring simulation over the Hips motion of a clip
    to bake organic overlapping cloth inertia into the 2-bone Left & Right
    obi belt chains (BeltL_1 -> BeltL_2 and BeltR_1 -> BeltR_2).
    """
    duration = keyframes[-1][0]
    n_steps = max(16, int(round(duration * 24)))
    dt = duration / n_steps

    # Sample periodic Hips position & rotation
    hips_rot = []
    hips_pos = []
    for k in range(n_steps):
        hr, hd = _sample_keyframes(keyframes, k * dt)
        hips_rot.append(hr)
        hips_pos.append(hd)

    # Compute periodic velocities & accelerations
    lin_acc = []
    ang_vel = []
    for k in range(n_steps):
        kp = (k + 1) % n_steps
        km = (k - 1) % n_steps
        ax = (hips_pos[kp][0] - 2.0 * hips_pos[k][0] + hips_pos[km][0]) / (dt * dt)
        ay = (hips_pos[kp][1] - 2.0 * hips_pos[k][1] + hips_pos[km][1]) / (dt * dt)
        az = (hips_pos[kp][2] - 2.0 * hips_pos[k][2] + hips_pos[km][2]) / (dt * dt)
        lin_acc.append((ax, ay, az))

        wx = (hips_rot[kp][0] - hips_rot[km][0]) / (2.0 * dt)
        wy = (hips_rot[kp][1] - hips_rot[km][1]) / (2.0 * dt)
        wz = (hips_rot[kp][2] - hips_rot[km][2]) / (2.0 * dt)
        ang_vel.append((wx, wy, wz))

    # Simulate 2-bone damped spring chain for Left (+1) and Right (-1) tails
    baked: Dict[int, List[Tuple[float, Tuple[float, float, float, float]]]] = {
        b: [] for b in BELT_BONES
    }

    for side, b1, b2, stiff_mul in [
        (1.0, BONE_BELT_L1, BONE_BELT_L2, 1.00),
        (-1.0, BONE_BELT_R1, BONE_BELT_R2, 0.92),  # Slight asymmetry so tails feel alive!
    ]:
        # Spring states: [angle, velocity] for pitch (rx) and side-swing (rz) on upper (1) and tip (2)
        rx1, vx1 = 0.0, 0.0
        rz1, vz1 = 0.0, 0.0
        rx2, vx2 = 0.0, 0.0
        rz2, vz2 = 0.0, 0.0

        k1, d1 = 95.0 * stiff_mul, 10.5
        k2, d2 = 62.0 * stiff_mul, 8.2

        # Run 3 warm-up cycles so the 4th cycle is perfectly periodic (seamless loop!)
        total_cycles = 4
        for cycle in range(total_cycles):
            for k in range(n_steps):
                hrx, _, hrz = hips_rot[k]
                ax, ay, az = lin_acc[k]
                _, wy, wz = ang_vel[k]

                # Target upper-tail angles driven by gravity + linear & rotational inertia
                # Forward hip lean (+hrx) -> belt hangs down (-hrx * 0.55)
                # Forward lunge (+az) -> belt trails back (+rx); knockback (-az) -> whips forward (-rx)
                # Jumping up (+ay) -> trails down, apex (-ay) -> flares outward (-rx)
                target_rx1 = _clamp(
                    -hrx * 0.52 + az * 4.2 + ay * 3.4 - abs(wy) * 0.045,
                    -28.0,
                    22.0,
                )
                target_rz1 = _clamp(
                    -hrz * 0.45 - ax * 5.0 - wy * 0.14 - wz * 0.08 + side * max(0.0, -ay) * 2.2,
                    -32.0,
                    32.0,
                )

                # Sub-step integration (4 substeps per frame for rock-solid spring stability)
                sub_dt = dt * 0.25
                for _ in range(4):
                    ax1 = k1 * (target_rx1 - rx1) - d1 * vx1
                    az1 = k1 * (target_rz1 - rz1) - d1 * vz1
                    vx1 += ax1 * sub_dt
                    vz1 += az1 * sub_dt
                    rx1 += vx1 * sub_dt
                    rz1 += vz1 * sub_dt

                    # Tip bone lags behind upper bone with extra whip & gentle flutter!
                    target_rx2 = _clamp(rx1 * 0.72 - vx1 * 0.065, -34.0, 28.0)
                    target_rz2 = _clamp(rz1 * 0.85 - vz1 * 0.080, -38.0, 38.0)

                    ax2 = k2 * (target_rx2 - rx2) - d2 * vx2
                    az2 = k2 * (target_rz2 - rz2) - d2 * vz2
                    vx2 += ax2 * sub_dt
                    vz2 += az2 * sub_dt
                    rx2 += vx2 * sub_dt
                    rz2 += vz2 * sub_dt

                if cycle == total_cycles - 1:
                    t = k * dt
                    baked[b1].append((t, deg_to_quat(rx1, -rz1 * 0.22, rz1)))
                    baked[b2].append((t, deg_to_quat(rx2, -rz2 * 0.25, rz2)))

        # Close loop exactly at t = duration using t = 0 state
        baked[b1].append((duration, baked[b1][0][1]))
        baked[b2].append((duration, baked[b2][0][1]))

    return baked


def _make_clip(
    bone_node_indices: List[int],
    keyframes: List[Tuple[float, Dict[int, Tuple[float, float, float]], Tuple[float, float, float]]],
) -> Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]]:
    """
    Converts keyframes into glTF tracks and automatically bakes overlapping
    spring-inertia tracks onto all 4 obi belt bones.
    """
    tracks: Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]] = {}

    for b in BODY_ANIM_BONES:
        nidx = bone_node_indices[b]
        tracks[nidx] = {"rotation": []}
    tracks[bone_node_indices[BONE_HIPS]]["translation"] = []

    for t, rot_map, hips_delta in keyframes:
        hx, hy, hz = HIPS_REST
        dx, dy, dz = hips_delta
        tracks[bone_node_indices[BONE_HIPS]]["translation"].append(
            (t, (hx + dx, hy + dy, hz + dz))
        )
        for b in BODY_ANIM_BONES:
            rx, ry, rz = rot_map.get(b, (0.0, 0.0, 0.0))
            tracks[bone_node_indices[b]]["rotation"].append((t, deg_to_quat(rx, ry, rz)))

    # Bake real damped-spring inertia into BeltL_1, BeltL_2, BeltR_1, BeltR_2
    belt_tracks = _bake_belt_inertia(keyframes)
    for b, kfs in belt_tracks.items():
        tracks[bone_node_indices[b]] = {"rotation": kfs}

    return tracks


def _stance_base() -> Dict[int, Tuple[float, float, float]]:
    """Classic chibi karate fighting guard stance."""
    return {
        BONE_HIPS: (4, -14, 0),
        BONE_SPINE: (5, 10, 0),
        BONE_HEAD: (-3, 4, 0),
        BONE_ARM_L: (-48, -32, -18),
        BONE_FOREARM_L: (-52, -18, 22),
        BONE_ARM_R: (-32, 20, 26),
        BONE_FOREARM_R: (-65, 28, -18),
        BONE_THIGH_L: (-18, 12, 12),
        BONE_SHIN_L: (22, 0, -6),
        BONE_THIGH_R: (12, -10, -14),
        BONE_SHIN_R: (14, 0, 6),
    }


def _merge(base: Dict[int, Tuple[float, float, float]], overrides: Dict[int, Tuple[float, float, float]]):
    out = dict(base)
    out.update(overrides)
    return out


def build_all_animations(
    bone_node_indices: List[int],
) -> Dict[str, Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]]]:
    """Returns dict of {animation_id: gltf_tracks} for all 16 animations."""
    clips: Dict[str, Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]]] = {}
    stance = _stance_base()

    # 1. IDLE (Reposo / Neutral)
    clips["idle"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.015, 0.0)),
        (0.45, _merge(stance, {
            BONE_SPINE: (8, 10, 0),
            BONE_HEAD: (-5, 4, 2),
            BONE_ARM_L: (-54, -34, -14),
            BONE_ARM_R: (-36, 22, 22),
            BONE_THIGH_L: (-26, 12, 14),
            BONE_SHIN_L: (32, 0, -6),
            BONE_THIGH_R: (8, -10, -16),
            BONE_SHIN_R: (22, 0, 6),
        }), (0.0, -0.042, 0.0)),
        (0.9, stance, (0.0, -0.015, 0.0)),
    ])

    # 2. FOCUS (Concentrado)
    focus_a = _merge(stance, {
        BONE_HIPS: (2, 0, 0),
        BONE_SPINE: (3, 0, 0),
        BONE_HEAD: (6, 0, 0),
        BONE_ARM_L: (-42, -26, -24),
        BONE_FOREARM_L: (-60, -24, 18),
        BONE_ARM_R: (-42, 26, 24),
        BONE_FOREARM_R: (-60, 24, -18),
        BONE_THIGH_L: (-14, 8, 14),
        BONE_SHIN_L: (18, 0, -8),
        BONE_THIGH_R: (-14, -8, -14),
        BONE_SHIN_R: (18, 0, 8),
    })
    focus_b = _merge(focus_a, {
        BONE_SPINE: (-2, 0, 0),
        BONE_HEAD: (2, 0, 0),
        BONE_ARM_L: (-48, -26, -20),
        BONE_ARM_R: (-48, 26, 20),
    })
    clips["focus"] = _make_clip(bone_node_indices, [
        (0.0, focus_a, (0.0, -0.02, 0.0)),
        (0.9, focus_b, (0.0, -0.005, 0.0)),
        (1.8, focus_a, (0.0, -0.02, 0.0)),
    ])

    # 3. KIAI / ATAQUE (arm & hip twist thrust without throwing giant head into opponent)
    windup = _merge(stance, {
        BONE_HIPS: (4, -28, 0),
        BONE_SPINE: (5, -20, 0),
        BONE_HEAD: (-3, 36, 0),
        BONE_ARM_L: (-20, -10, -25),
        BONE_FOREARM_L: (-70, -20, 20),
        BONE_ARM_R: (-45, 35, 20),
        BONE_FOREARM_R: (-55, 25, -10),
        BONE_THIGH_L: (-24, 12, 14),
        BONE_SHIN_L: (30, 0, -6),
        BONE_THIGH_R: (18, -12, -16),
        BONE_SHIN_R: (18, 0, 6),
    })
    punch = _merge(stance, {
        BONE_HIPS: (6, 36, 0),
        BONE_SPINE: (7, 32, 0),
        BONE_HEAD: (-8, -46, 0),
        BONE_SHOULDER_L: (0, -32, 10),
        BONE_ARM_L: (-82, -72, 24),
        BONE_FOREARM_L: (-4, -8, 6),
        BONE_ARM_R: (20, 25, 34),
        BONE_FOREARM_R: (-82, 30, -20),
        BONE_THIGH_L: (-32, 8, 12),
        BONE_SHIN_L: (36, 0, -6),
        BONE_THIGH_R: (30, -12, -12),
        BONE_SHIN_R: (10, 0, 6),
    })
    clips["kiai_attack"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.015, 0.0)),
        (0.22, windup, (0.0, -0.025, -0.05)),
        (0.36, punch, (0.0, -0.04, 0.05)),
        (0.66, punch, (0.0, -0.035, 0.04)),
        (0.95, stance, (0.0, -0.015, 0.0)),
    ])

    # 4. FURIA / COMBATE (rapid double punch flurry keeping head clear)
    fury_l = _merge(punch, {
        BONE_HEAD: (-4, -36, -5),
        BONE_SPINE: (9, 28, -5),
    })
    fury_r = _merge(stance, {
        BONE_HIPS: (7, -36, 0),
        BONE_SPINE: (9, -32, 5),
        BONE_HEAD: (-4, 44, 5),
        BONE_SHOULDER_R: (0, 32, -10),
        BONE_ARM_R: (-82, 72, -24),
        BONE_FOREARM_R: (-4, 8, -6),
        BONE_ARM_L: (18, -24, -34),
        BONE_FOREARM_L: (-82, -30, 20),
        BONE_THIGH_L: (24, 12, 12),
        BONE_SHIN_L: (14, 0, -6),
        BONE_THIGH_R: (-30, -8, -12),
        BONE_SHIN_R: (34, 0, 6),
    })
    clips["fury_combat"] = _make_clip(bone_node_indices, [
        (0.0, fury_l, (0.0, -0.035, 0.03)),
        (0.22, fury_r, (0.0, -0.045, 0.04)),
        (0.44, fury_l, (0.0, -0.035, 0.03)),
        (0.66, fury_r, (0.0, -0.045, 0.04)),
        (0.88, fury_l, (0.0, -0.035, 0.03)),
    ])

    # 5. SORPRESA / SHOCK
    shock_a = {
        BONE_HIPS: (-12, 0, 0),
        BONE_SPINE: (-14, 0, 0),
        BONE_HEAD: (-10, 0, -4),
        BONE_ARM_L: (-45, -10, 42),
        BONE_FOREARM_L: (-45, -15, 18),
        BONE_ARM_R: (-45, 10, -42),
        BONE_FOREARM_R: (-45, 15, -18),
        BONE_THIGH_L: (-24, 14, 18),
        BONE_SHIN_L: (28, 0, -8),
        BONE_THIGH_R: (-24, -14, -18),
        BONE_SHIN_R: (28, 0, 8),
    }
    shock_b = _merge(shock_a, {
        BONE_HEAD: (-8, 0, 4),
        BONE_ARM_L: (-50, -10, 50),
        BONE_ARM_R: (-50, 10, -50),
    })
    clips["shock"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.015, 0.0)),
        (0.16, shock_a, (0.0, 0.10, -0.12)),
        (0.32, shock_b, (0.0, -0.02, -0.10)),
        (0.46, shock_a, (0.0, -0.01, -0.09)),
        (0.60, shock_b, (0.0, -0.02, -0.10)),
        (0.95, stance, (0.0, -0.015, 0.0)),
    ])

    # 6. GOLPEADO / DAÑO
    hit_peak = {
        BONE_HIPS: (-34, 12, -8),
        BONE_SPINE: (-22, 8, -6),
        BONE_HEAD: (-18, -10, 10),
        BONE_ARM_L: (-20, 20, 62),
        BONE_FOREARM_L: (-20, 0, 20),
        BONE_ARM_R: (-55, 18, -45),
        BONE_FOREARM_R: (-25, 0, -15),
        BONE_THIGH_L: (-62, 12, 16),
        BONE_SHIN_L: (16, 0, 0),
        BONE_THIGH_R: (12, -10, -14),
        BONE_SHIN_R: (26, 0, 0),
    }
    hit_rec = _merge(hit_peak, {
        BONE_HIPS: (-22, 6, -4),
        BONE_SPINE: (-14, 4, -3),
        BONE_THIGH_L: (-36, 8, 12),
    })
    clips["hit_damage"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.015, 0.0)),
        (0.18, hit_peak, (0.0, 0.07, -0.20)),
        (0.45, hit_rec, (0.0, -0.02, -0.14)),
        (0.70, hit_peak, (0.0, 0.02, -0.16)),
        (1.05, stance, (0.0, -0.015, 0.0)),
    ])

    # 7. MAREADO / DÉBIL
    dizzy_l = {
        BONE_HIPS: (-6, -12, -14),
        BONE_SPINE: (-4, -8, -14),
        BONE_HEAD: (8, -16, -20),
        BONE_ARM_L: (-20, -10, 48),
        BONE_FOREARM_L: (-25, 0, 15),
        BONE_ARM_R: (10, 10, 12),
        BONE_FOREARM_R: (-20, 0, -10),
        BONE_THIGH_L: (-12, 8, 14),
        BONE_SHIN_L: (18, 0, 0),
        BONE_THIGH_R: (-26, -10, -12),
        BONE_SHIN_R: (28, 0, 0),
    }
    dizzy_r = {
        BONE_HIPS: (-6, 12, 14),
        BONE_SPINE: (-4, 8, 14),
        BONE_HEAD: (8, 16, 20),
        BONE_ARM_L: (10, -10, -12),
        BONE_FOREARM_L: (-20, 0, 10),
        BONE_ARM_R: (-20, 10, -48),
        BONE_FOREARM_R: (-25, 0, -15),
        BONE_THIGH_L: (-26, 10, 12),
        BONE_SHIN_L: (28, 0, 0),
        BONE_THIGH_R: (-12, -8, -14),
        BONE_SHIN_R: (18, 0, 0),
    }
    clips["dizzy"] = _make_clip(bone_node_indices, [
        (0.0, dizzy_l, (-0.07, -0.02, 0.0)),
        (0.65, dizzy_r, (0.07, -0.02, 0.02)),
        (1.30, dizzy_l, (-0.07, -0.02, 0.0)),
    ])

    # 8. DERROTADO / TRISTE
    defeated_a = {
        BONE_HIPS: (12, 0, 0),
        BONE_SPINE: (16, 0, 0),
        BONE_HEAD: (22, 0, 0),
        BONE_ARM_L: (-18, -12, -38),
        BONE_FOREARM_L: (-36, -18, 12),
        BONE_ARM_R: (-18, 12, 38),
        BONE_FOREARM_R: (-36, 18, -12),
        BONE_THIGH_L: (-80, 18, 14),
        BONE_SHIN_L: (125, 0, 0),
        BONE_THIGH_R: (-80, -18, -14),
        BONE_SHIN_R: (125, 0, 0),
    }
    defeated_b = _merge(defeated_a, {
        BONE_SPINE: (20, 0, 0),
        BONE_HEAD: (28, 0, 0),
        BONE_SHOULDER_L: (0, 0, 8),
        BONE_SHOULDER_R: (0, 0, -8),
    })
    clips["defeated"] = _make_clip(bone_node_indices, [
        (0.0, defeated_a, (0.0, -0.09, -0.04)),
        (0.55, defeated_b, (0.0, -0.10, -0.04)),
        (1.10, defeated_a, (0.0, -0.09, -0.04)),
    ])

    # 9. VICTORIA / CELEBRACIÓN
    vic_crouch = {
        BONE_HIPS: (8, 0, 0),
        BONE_SPINE: (6, 0, 0),
        BONE_HEAD: (-8, 0, 0),
        BONE_ARM_L: (-25, -18, -20),
        BONE_FOREARM_L: (-50, 0, 20),
        BONE_ARM_R: (-25, 18, 20),
        BONE_FOREARM_R: (-50, 0, -20),
        BONE_THIGH_L: (-38, 10, 12),
        BONE_SHIN_L: (56, 0, 0),
        BONE_THIGH_R: (-38, -10, -12),
        BONE_SHIN_R: (56, 0, 0),
    }
    vic_jump = {
        BONE_HIPS: (-8, 10, -6),
        BONE_SPINE: (-10, 6, -6),
        BONE_HEAD: (-14, -8, 6),
        BONE_SHOULDER_L: (0, 0, 20),
        BONE_ARM_L: (-25, -10, 118),
        BONE_FOREARM_L: (-18, 0, 12),
        BONE_ARM_R: (-10, 15, -42),
        BONE_FOREARM_R: (-35, 0, -20),
        BONE_THIGH_L: (-54, 10, 14),
        BONE_SHIN_L: (74, 0, 0),
        BONE_THIGH_R: (18, -8, -10),
        BONE_SHIN_R: (36, 0, 0),
    }
    clips["victory"] = _make_clip(bone_node_indices, [
        (0.0, vic_crouch, (0.0, -0.04, 0.0)),
        (0.32, vic_jump, (0.0, 0.22, 0.0)),
        (0.64, vic_crouch, (0.0, -0.04, 0.0)),
    ])

    # 10. SALUDO / RESPETO (clean bow without head-bonking opponent)
    stand_neat = {
        BONE_HIPS: (0, 0, 0),
        BONE_SPINE: (0, 0, 0),
        BONE_HEAD: (4, 0, 0),
        BONE_ARM_L: (0, 0, -48),
        BONE_FOREARM_L: (-10, 0, -8),
        BONE_ARM_R: (0, 0, 48),
        BONE_FOREARM_R: (-10, 0, 8),
        BONE_THIGH_L: (0, 0, -4),
        BONE_SHIN_L: (0, 0, 4),
        BONE_THIGH_R: (0, 0, 4),
        BONE_SHIN_R: (0, 0, -4),
    }
    bow_deep = _merge(stand_neat, {
        BONE_HIPS: (10, 0, 0),
        BONE_SPINE: (18, 0, 0),
        BONE_HEAD: (16, 0, 0),
        BONE_ARM_L: (8, 0, -44),
        BONE_ARM_R: (8, 0, 44),
    })
    clips["bow"] = _make_clip(bone_node_indices, [
        (0.0, stand_neat, (0.0, 0.0, 0.0)),
        (0.55, bow_deep, (0.0, -0.015, -0.04)),
        (1.15, bow_deep, (0.0, -0.015, -0.04)),
        (1.75, stand_neat, (0.0, 0.0, 0.0)),
    ])

    # 11. BURLA / PROVOCACIÓN
    taunt_a = {
        BONE_HIPS: (0, -14, -6),
        BONE_SPINE: (-4, 8, 6),
        BONE_HEAD: (-4, 12, -8),
        BONE_ARM_L: (-58, -28, 22),
        BONE_FOREARM_L: (-62, -10, 12),
        BONE_ARM_R: (8, 12, 22),
        BONE_FOREARM_R: (-55, 42, 48),
        BONE_THIGH_L: (-6, 10, 10),
        BONE_SHIN_L: (8, 0, -6),
        BONE_THIGH_R: (4, -8, -12),
        BONE_SHIN_R: (6, 0, 6),
    }
    taunt_b = _merge(taunt_a, {
        BONE_HEAD: (-6, 8, 6),
        BONE_ARM_L: (-66, -32, 34),
        BONE_FOREARM_L: (-92, -16, 18),
        BONE_HIPS: (0, -10, 4),
    })
    clips["taunt"] = _make_clip(bone_node_indices, [
        (0.0, taunt_a, (0.0, -0.01, 0.0)),
        (0.40, taunt_b, (0.0, 0.0, 0.0)),
        (0.80, taunt_a, (0.0, -0.01, 0.0)),
    ])

    # 12. MEDITACIÓN
    med_a = {
        BONE_HIPS: (0, 0, 0),
        BONE_SPINE: (-2, 0, 0),
        BONE_HEAD: (4, 0, 0),
        BONE_ARM_L: (-26, -12, -20),
        BONE_FOREARM_L: (-36, -16, 8),
        BONE_ARM_R: (-26, 12, 20),
        BONE_FOREARM_R: (-36, 16, -8),
        BONE_THIGH_L: (-82, 38, 46),
        BONE_SHIN_L: (96, -24, -22),
        BONE_THIGH_R: (-82, -38, -46),
        BONE_SHIN_R: (96, 24, 22),
    }
    med_b = _merge(med_a, {
        BONE_SPINE: (-5, 0, 0),
        BONE_HEAD: (0, 0, 0),
        BONE_ARM_L: (-28, -12, -16),
        BONE_ARM_R: (-28, 12, 16),
    })
    clips["meditation"] = _make_clip(bone_node_indices, [
        (0.0, med_a, (0.0, -0.10, 0.0)),
        (1.10, med_b, (0.0, -0.06, 0.0)),
        (2.20, med_a, (0.0, -0.10, 0.0)),
    ])

    # 13. BLOQUEO / DEFENSA
    block_a = {
        BONE_HIPS: (4, -18, 0),
        BONE_SPINE: (6, 14, 0),
        BONE_HEAD: (4, 4, 0),
        BONE_ARM_L: (-72, -46, -12),
        BONE_FOREARM_L: (-86, -32, 32),
        BONE_ARM_R: (-64, 42, 18),
        BONE_FOREARM_R: (-90, 34, -30),
        BONE_THIGH_L: (-28, 12, 16),
        BONE_SHIN_L: (36, 0, -8),
        BONE_THIGH_R: (14, -12, -16),
        BONE_SHIN_R: (20, 0, 8),
    }
    block_brace = _merge(block_a, {
        BONE_SPINE: (8, 18, 0),
        BONE_ARM_L: (-78, -50, -8),
        BONE_ARM_R: (-70, 48, 12),
    })
    clips["block"] = _make_clip(bone_node_indices, [
        (0.0, block_a, (0.0, -0.04, -0.03)),
        (0.28, block_brace, (0.0, -0.06, -0.08)),
        (0.75, block_a, (0.0, -0.04, -0.03)),
    ])

    # 14. AGOTADO / CANSADO (hunched safely without leaning forward into opponent)
    exh_a = {
        BONE_HIPS: (12, 0, 0),
        BONE_SPINE: (18, 0, 0),
        BONE_HEAD: (16, 0, 0),
        BONE_ARM_L: (-42, 0, -32),
        BONE_FOREARM_L: (-12, 0, -8),
        BONE_ARM_R: (-42, 0, 32),
        BONE_FOREARM_R: (-12, 0, 8),
        BONE_THIGH_L: (-22, 6, 8),
        BONE_SHIN_L: (32, 0, -4),
        BONE_THIGH_R: (-22, -6, -8),
        BONE_SHIN_R: (32, 0, 4),
    }
    exh_b = _merge(exh_a, {
        BONE_SPINE: (13, 0, 0),
        BONE_HEAD: (10, 0, 0),
        BONE_SHOULDER_L: (0, 0, 8),
        BONE_SHOULDER_R: (0, 0, -8),
    })
    clips["exhausted"] = _make_clip(bone_node_indices, [
        (0.0, exh_a, (0.0, -0.05, -0.04)),
        (0.55, exh_b, (0.0, -0.03, -0.04)),
        (1.10, exh_a, (0.0, -0.05, -0.04)),
    ])

    # 15. ESQUIVE / RAPIDEZ (sidestep/slip sideways & slightly back — never clips opponent!)
    dodge_a = {
        BONE_HIPS: (12, -22, -12),
        BONE_SPINE: (10, 16, -8),
        BONE_HEAD: (-10, 12, 10),
        BONE_ARM_L: (-52, -30, -18),
        BONE_FOREARM_L: (-70, -18, 16),
        BONE_ARM_R: (38, 20, -24),
        BONE_FOREARM_R: (-30, 12, -10),
        BONE_THIGH_L: (-48, 12, 16),
        BONE_SHIN_L: (56, 0, -6),
        BONE_THIGH_R: (36, -10, -14),
        BONE_SHIN_R: (20, 0, 6),
    }
    dodge_b = _merge(dodge_a, {
        BONE_HIPS: (10, -18, -16),
        BONE_THIGH_L: (-40, 12, 18),
        BONE_SHIN_L: (48, 0, -6),
    })
    clips["dodge"] = _make_clip(bone_node_indices, [
        (0.0, dodge_a, (0.02, -0.07, -0.05)),
        (0.25, dodge_b, (0.18, -0.05, -0.08)),
        (0.55, dodge_a, (0.02, -0.07, -0.05)),
    ])

    # 16. ORGULLOSO
    proud_a = {
        BONE_HIPS: (-6, 10, 0),
        BONE_SPINE: (-10, -6, 0),
        BONE_HEAD: (-12, -4, 4),
        BONE_ARM_L: (-50, -56, -34),
        BONE_FOREARM_L: (-78, -58, 36),
        BONE_ARM_R: (-54, 56, 34),
        BONE_FOREARM_R: (-78, 58, -36),
        BONE_THIGH_L: (0, 8, 8),
        BONE_SHIN_L: (0, 0, -6),
        BONE_THIGH_R: (0, -8, -8),
        BONE_SHIN_R: (0, 0, 6),
    }
    proud_b = _merge(proud_a, {
        BONE_SPINE: (-14, -6, 0),
        BONE_HEAD: (-18, -4, -4),
    })
    clips["proud"] = _make_clip(bone_node_indices, [
        (0.0, proud_a, (0.0, 0.0, 0.0)),
        (0.75, proud_b, (0.0, 0.012, 0.0)),
        (1.50, proud_a, (0.0, 0.0, 0.0)),
    ])

    return clips
