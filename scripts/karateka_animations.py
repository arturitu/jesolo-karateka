#!/usr/bin/env python3
"""
Defines all 16 skeletal animations matching the 4x4 expression & pose reference sheet.
Each animation is smoothly loopable and designed to pair with its corresponding
facial expression tile in the 4x4 sprite sheet.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from glb_builder import deg_to_quat
from karateka_mesh import (
    BONES,
    BONE_ARM_L,
    BONE_ARM_R,
    BONE_BELT_TAILS,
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

HIPS_REST = BONES[BONE_HIPS][2]  # (0.0, 0.48, 0.0)


# Metadata for all 16 animations (matches 4x4 sprite sheet order row 0..3, col 0..3)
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


# All animated bones so crossFades reset cleanly with zero residual pose artifacts
ALL_ANIM_BONES = [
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
    BONE_BELT_TAILS,
]


def _make_clip(
    bone_node_indices: List[int],
    keyframes: List[Tuple[float, Dict[int, Tuple[float, float, float]], Tuple[float, float, float]]],
) -> Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]]:
    """
    Converts a list of (time_sec, {bone_idx: (rx_deg, ry_deg, rz_deg)}, hips_delta_xyz)
    into glTF animation tracks. Any bone not listed in a keyframe defaults to (0, 0, 0).
    """
    tracks: Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]] = {}

    for b in ALL_ANIM_BONES:
        nidx = bone_node_indices[b]
        tracks[nidx] = {"rotation": []}
    tracks[bone_node_indices[BONE_HIPS]]["translation"] = []

    for t, rot_map, hips_delta in keyframes:
        hx, hy, hz = HIPS_REST
        dx, dy, dz = hips_delta
        tracks[bone_node_indices[BONE_HIPS]]["translation"].append(
            (t, (hx + dx, hy + dy, hz + dz))
        )
        for b in ALL_ANIM_BONES:
            rx, ry, rz = rot_map.get(b, (0.0, 0.0, 0.0))
            tracks[bone_node_indices[b]]["rotation"].append((t, deg_to_quat(rx, ry, rz)))

    return tracks


def _stance_base() -> Dict[int, Tuple[float, float, float]]:
    """Classic chibi karate fighting guard stance (matching REPOSO / NEUTRAL)."""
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
        BONE_BELT_TAILS: (-8, 0, 0),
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

    # 1. IDLE (Reposo / Neutral) - Bouncy karate guard breathing
    clips["idle"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.02, 0.0)),
        (0.45, _merge(stance, {
            BONE_SPINE: (8, 10, 0),
            BONE_HEAD: (-5, 4, 2),
            BONE_ARM_L: (-54, -34, -14),
            BONE_ARM_R: (-36, 22, 22),
            BONE_THIGH_L: (-26, 12, 14),
            BONE_SHIN_L: (32, 0, -6),
            BONE_THIGH_R: (8, -10, -16),
            BONE_SHIN_R: (22, 0, 6),
            BONE_BELT_TAILS: (-14, 0, 3),
        }), (0.0, -0.055, 0.0)),
        (0.9, stance, (0.0, -0.02, 0.0)),
    ])

    # 2. FOCUS (Concentrado) - Grounded deep breath, steady guard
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
        BONE_BELT_TAILS: (-4, 0, 0),
    })
    clips["focus"] = _make_clip(bone_node_indices, [
        (0.0, focus_a, (0.0, -0.025, 0.0)),
        (0.9, focus_b, (0.0, -0.005, 0.0)),
        (1.8, focus_a, (0.0, -0.025, 0.0)),
    ])

    # 3. KIAI / ATAQUE - Snappy forward reverse punch (gyaku-zuki)
    windup = _merge(stance, {
        BONE_HIPS: (6, -26, 0),
        BONE_SPINE: (8, -20, 0),
        BONE_HEAD: (-4, 38, 0),
        BONE_ARM_L: (-20, -10, -25),
        BONE_FOREARM_L: (-70, -20, 20),
        BONE_ARM_R: (-45, 35, 20),
        BONE_FOREARM_R: (-55, 25, -10),
        BONE_THIGH_L: (-24, 12, 14),
        BONE_SHIN_L: (30, 0, -6),
        BONE_THIGH_R: (18, -12, -16),
        BONE_SHIN_R: (18, 0, 6),
        BONE_BELT_TAILS: (10, -18, 0),
    })
    punch = _merge(stance, {
        BONE_HIPS: (12, 34, 0),
        BONE_SPINE: (14, 32, 0),
        BONE_HEAD: (-8, -46, 0),
        BONE_SHOULDER_L: (0, -25, 10),
        BONE_ARM_L: (-78, -68, 24),
        BONE_FOREARM_L: (-6, -8, 6),
        BONE_ARM_R: (20, 25, 34),
        BONE_FOREARM_R: (-82, 30, -20),
        BONE_THIGH_L: (-36, 8, 12),
        BONE_SHIN_L: (40, 0, -6),
        BONE_THIGH_R: (34, -12, -12),
        BONE_SHIN_R: (10, 0, 6),
        BONE_BELT_TAILS: (-28, 28, 0),
    })
    clips["kiai_attack"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.02, 0.0)),
        (0.22, windup, (0.0, -0.04, -0.06)),
        (0.36, punch, (0.0, -0.07, 0.16)),
        (0.66, punch, (0.0, -0.065, 0.14)),
        (0.95, stance, (0.0, -0.02, 0.0)),
    ])

    # 4. FURIA / COMBATE - Rapid aggressive double punch flurry
    fury_l = _merge(punch, {
        BONE_HEAD: (6, -34, -6),
        BONE_SPINE: (18, 28, -5),
    })
    fury_r = _merge(stance, {
        BONE_HIPS: (14, -34, 0),
        BONE_SPINE: (18, -32, 5),
        BONE_HEAD: (6, 44, 6),
        BONE_SHOULDER_R: (0, 25, -10),
        BONE_ARM_R: (-78, 68, -24),
        BONE_FOREARM_R: (-6, 8, -6),
        BONE_ARM_L: (18, -24, -34),
        BONE_FOREARM_L: (-82, -30, 20),
        BONE_THIGH_L: (28, 12, 12),
        BONE_SHIN_L: (14, 0, -6),
        BONE_THIGH_R: (-34, -8, -12),
        BONE_SHIN_R: (38, 0, 6),
        BONE_BELT_TAILS: (-26, -28, 0),
    })
    clips["fury_combat"] = _make_clip(bone_node_indices, [
        (0.0, fury_l, (0.0, -0.06, 0.10)),
        (0.22, fury_r, (0.0, -0.07, 0.12)),
        (0.44, fury_l, (0.0, -0.06, 0.10)),
        (0.66, fury_r, (0.0, -0.07, 0.12)),
        (0.88, fury_l, (0.0, -0.06, 0.10)),
    ])

    # 5. SORPRESA / SHOCK - Startled jump back & trembling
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
        BONE_BELT_TAILS: (-24, 0, 0),
    }
    shock_b = _merge(shock_a, {
        BONE_HEAD: (-8, 0, 4),
        BONE_ARM_L: (-50, -10, 50),
        BONE_ARM_R: (-50, 10, -50),
    })
    clips["shock"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.02, 0.0)),
        (0.16, shock_a, (0.0, 0.11, -0.14)),
        (0.32, shock_b, (0.0, -0.03, -0.12)),
        (0.46, shock_a, (0.0, -0.02, -0.11)),
        (0.60, shock_b, (0.0, -0.03, -0.12)),
        (0.95, stance, (0.0, -0.02, 0.0)),
    ])

    # 6. GOLPEADO / DAÑO - Knocked backward, legs kicking up, arms flailing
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
        BONE_BELT_TAILS: (-48, 12, 0),
    }
    hit_rec = _merge(hit_peak, {
        BONE_HIPS: (-22, 6, -4),
        BONE_SPINE: (-14, 4, -3),
        BONE_THIGH_L: (-36, 8, 12),
    })
    clips["hit_damage"] = _make_clip(bone_node_indices, [
        (0.0, stance, (0.0, -0.02, 0.0)),
        (0.18, hit_peak, (0.0, 0.08, -0.22)),
        (0.45, hit_rec, (0.0, -0.03, -0.16)),
        (0.70, hit_peak, (0.0, 0.02, -0.18)),
        (1.05, stance, (0.0, -0.02, 0.0)),
    ])

    # 7. MAREADO / DÉBIL - Staggering side to side, wobbling head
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
        BONE_BELT_TAILS: (-12, 0, 16),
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
        BONE_BELT_TAILS: (-12, 0, -16),
    }
    clips["dizzy"] = _make_clip(bone_node_indices, [
        (0.0, dizzy_l, (-0.08, -0.03, 0.0)),
        (0.65, dizzy_r, (0.08, -0.03, 0.02)),
        (1.30, dizzy_l, (-0.08, -0.03, 0.0)),
    ])

    # 8. DERROTADO / TRISTE - Kneeling slumped on the mat, shoulders sobbing
    defeated_a = {
        BONE_HIPS: (16, 0, 0),
        BONE_SPINE: (24, 0, 0),
        BONE_HEAD: (26, 0, 0),
        BONE_ARM_L: (-18, -12, -38),
        BONE_FOREARM_L: (-36, -18, 12),
        BONE_ARM_R: (-18, 12, 38),
        BONE_FOREARM_R: (-36, 18, -12),
        BONE_THIGH_L: (-80, 18, 14),
        BONE_SHIN_L: (125, 0, 0),
        BONE_THIGH_R: (-80, -18, -14),
        BONE_SHIN_R: (125, 0, 0),
        BONE_BELT_TAILS: (18, 0, 0),
    }
    defeated_b = _merge(defeated_a, {
        BONE_SPINE: (30, 0, 0),
        BONE_HEAD: (32, 0, 0),
        BONE_SHOULDER_L: (0, 0, 8),
        BONE_SHOULDER_R: (0, 0, -8),
    })
    clips["defeated"] = _make_clip(bone_node_indices, [
        (0.0, defeated_a, (0.0, -0.24, 0.0)),
        (0.55, defeated_b, (0.0, -0.255, 0.0)),
        (1.10, defeated_a, (0.0, -0.24, 0.0)),
    ])

    # 9. VICTORIA / CELEBRACIÓN - Joyful jump with fist pumped high!
    vic_crouch = {
        BONE_HIPS: (10, 0, 0),
        BONE_SPINE: (8, 0, 0),
        BONE_HEAD: (-8, 0, 0),
        BONE_ARM_L: (-25, -18, -20),
        BONE_FOREARM_L: (-50, 0, 20),
        BONE_ARM_R: (-25, 18, 20),
        BONE_FOREARM_R: (-50, 0, -20),
        BONE_THIGH_L: (-38, 10, 12),
        BONE_SHIN_L: (56, 0, 0),
        BONE_THIGH_R: (-38, -10, -12),
        BONE_SHIN_R: (56, 0, 0),
        BONE_BELT_TAILS: (-14, 0, 0),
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
        BONE_BELT_TAILS: (-35, 0, 0),
    }
    clips["victory"] = _make_clip(bone_node_indices, [
        (0.0, vic_crouch, (0.0, -0.09, 0.0)),
        (0.32, vic_jump, (0.0, 0.24, 0.0)),
        (0.64, vic_crouch, (0.0, -0.09, 0.0)),
    ])

    # 10. SALUDO / RESPETO - Respectful karate bow (Rei)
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
        BONE_BELT_TAILS: (0, 0, 0),
    }
    bow_deep = _merge(stand_neat, {
        BONE_HIPS: (16, 0, 0),
        BONE_SPINE: (30, 0, 0),
        BONE_HEAD: (18, 0, 0),
        BONE_ARM_L: (10, 0, -44),
        BONE_ARM_R: (10, 0, 44),
        BONE_BELT_TAILS: (-28, 0, 0),
    })
    clips["bow"] = _make_clip(bone_node_indices, [
        (0.0, stand_neat, (0.0, 0.0, 0.0)),
        (0.55, bow_deep, (0.0, -0.02, 0.02)),
        (1.15, bow_deep, (0.0, -0.02, 0.02)),
        (1.75, stand_neat, (0.0, 0.0, 0.0)),
    ])

    # 11. BURLA / PROVOCACIÓN - Hand on hip, beckoning wave with other glove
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
        BONE_BELT_TAILS: (-6, 0, 6),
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

    # 12. MEDITACIÓN - Seated lotus pose with peaceful floating breath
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
        BONE_BELT_TAILS: (24, 0, 0),
    }
    med_b = _merge(med_a, {
        BONE_SPINE: (-5, 0, 0),
        BONE_HEAD: (0, 0, 0),
        BONE_ARM_L: (-28, -12, -16),
        BONE_ARM_R: (-28, 12, 16),
    })
    clips["meditation"] = _make_clip(bone_node_indices, [
        (0.0, med_a, (0.0, -0.28, 0.0)),
        (1.10, med_b, (0.0, -0.22, 0.0)),
        (2.20, med_a, (0.0, -0.28, 0.0)),
    ])

    # 13. BLOQUEO / DEFENSA - Tight high defensive guard bracing impact
    block_a = {
        BONE_HIPS: (8, -18, 0),
        BONE_SPINE: (10, 14, 0),
        BONE_HEAD: (8, 4, 0),
        BONE_ARM_L: (-72, -46, -12),
        BONE_FOREARM_L: (-86, -32, 32),
        BONE_ARM_R: (-64, 42, 18),
        BONE_FOREARM_R: (-90, 34, -30),
        BONE_THIGH_L: (-28, 12, 16),
        BONE_SHIN_L: (36, 0, -8),
        BONE_THIGH_R: (14, -12, -16),
        BONE_SHIN_R: (20, 0, 8),
        BONE_BELT_TAILS: (-12, 0, 0),
    }
    block_brace = _merge(block_a, {
        BONE_SPINE: (14, 18, 0),
        BONE_ARM_L: (-78, -50, -8),
        BONE_ARM_R: (-70, 48, 12),
    })
    clips["block"] = _make_clip(bone_node_indices, [
        (0.0, block_a, (0.0, -0.05, 0.0)),
        (0.28, block_brace, (0.0, -0.075, -0.05)),
        (0.75, block_a, (0.0, -0.05, 0.0)),
    ])

    # 14. AGOTADO / CANSADO - Hunched over, dangling arms, heavy panting
    exh_a = {
        BONE_HIPS: (20, 0, 0),
        BONE_SPINE: (32, 0, 0),
        BONE_HEAD: (18, 0, 0),
        BONE_ARM_L: (-42, 0, -32),
        BONE_FOREARM_L: (-12, 0, -8),
        BONE_ARM_R: (-42, 0, 32),
        BONE_FOREARM_R: (-12, 0, 8),
        BONE_THIGH_L: (-22, 6, 8),
        BONE_SHIN_L: (32, 0, -4),
        BONE_THIGH_R: (-22, -6, -8),
        BONE_SHIN_R: (32, 0, 4),
        BONE_BELT_TAILS: (-30, 0, 0),
    }
    exh_b = _merge(exh_a, {
        BONE_SPINE: (24, 0, 0),
        BONE_HEAD: (10, 0, 0),
        BONE_SHOULDER_L: (0, 0, 8),
        BONE_SHOULDER_R: (0, 0, -8),
    })
    clips["exhausted"] = _make_clip(bone_node_indices, [
        (0.0, exh_a, (0.0, -0.07, 0.0)),
        (0.55, exh_b, (0.0, -0.045, 0.0)),
        (1.10, exh_a, (0.0, -0.07, 0.0)),
    ])

    # 15. ESQUIVE / RAPIDEZ - Low explosive side-dash / sprint lean
    dodge_a = {
        BONE_HIPS: (28, -22, -10),
        BONE_SPINE: (26, 16, -6),
        BONE_HEAD: (-28, 12, 10),
        BONE_ARM_L: (-52, -30, -18),
        BONE_FOREARM_L: (-70, -18, 16),
        BONE_ARM_R: (38, 20, -24),
        BONE_FOREARM_R: (-30, 12, -10),
        BONE_THIGH_L: (-52, 12, 16),
        BONE_SHIN_L: (62, 0, -6),
        BONE_THIGH_R: (42, -10, -14),
        BONE_SHIN_R: (22, 0, 6),
        BONE_BELT_TAILS: (34, -18, 0),
    }
    dodge_b = _merge(dodge_a, {
        BONE_HIPS: (24, -18, -14),
        BONE_THIGH_L: (-44, 12, 18),
        BONE_SHIN_L: (52, 0, -6),
        BONE_BELT_TAILS: (42, -24, 0),
    })
    clips["dodge"] = _make_clip(bone_node_indices, [
        (0.0, dodge_a, (0.0, -0.11, 0.04)),
        (0.25, dodge_b, (0.14, -0.09, 0.14)),
        (0.55, dodge_a, (0.0, -0.11, 0.04)),
    ])

    # 16. ORGULLOSO - Arms crossed across chest, chin up, confident nod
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
        BONE_BELT_TAILS: (4, 0, 0),
    }
    proud_b = _merge(proud_a, {
        BONE_SPINE: (-14, -6, 0),
        BONE_HEAD: (-18, -4, -4),
    })
    clips["proud"] = _make_clip(bone_node_indices, [
        (0.0, proud_a, (0.0, 0.0, 0.0)),
        (0.75, proud_b, (0.0, 0.015, 0.0)),
        (1.50, proud_a, (0.0, 0.0, 0.0)),
    ])

    return clips
