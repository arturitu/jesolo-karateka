#!/usr/bin/env python3
"""
Main build script for generating public/models/karateka.glb and its
normalized 4x4 facial expressions atlas + manifest.

Usage:
    python3 scripts/build_karateka.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow running from repository root or scripts/ directory
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from glb_builder import GLBBuilder
from karateka_animations import ANIMATION_CATALOG, build_all_animations
from karateka_mesh import BONES, build_karateka_primitives
from prepare_expressions import prepare_expressions


def build() -> None:
    expr_src = REPO_ROOT / "assets" / "expressions_raw.png"
    expr_dst = REPO_ROOT / "public" / "textures" / "expressions.png"
    glb_dst = REPO_ROOT / "public" / "models" / "karateka.glb"
    manifest_dst = REPO_ROOT / "public" / "models" / "karateka_manifest.json"

    # 1. Normalize the 4x4 expression sprite sheet
    prepare_expressions(expr_src, expr_dst)

    # 2. Initialize GLB builder & materials
    builder = GLBBuilder()
    face_tex_idx = builder.add_png_texture(expr_dst, name="ExpressionsAtlas")

    # Neutral red default for Mat_TeamColor (Three.js tints this per instance to Red or Blue)
    builder.add_material(
        "Mat_TeamColor",
        base_color=(0.92, 0.17, 0.17, 1.0),
        metallic=0.05,
        roughness=0.28,
    )
    builder.add_material(
        "Mat_GiWhite",
        base_color=(0.96, 0.96, 0.98, 1.0),
        metallic=0.0,
        roughness=0.72,
    )
    builder.add_material(
        "Mat_GiAccent",
        base_color=(0.14, 0.16, 0.21, 1.0),
        metallic=0.0,
        roughness=0.65,
    )
    builder.add_material(
        "Mat_Face",
        base_color=(1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.45,
        texture_index=face_tex_idx,
        alpha_mode="BLEND",
        double_sided=False,
    )

    # 3. Build skeleton & skinned mesh
    bone_nodes, skin_idx = builder.build_skeleton(BONES)
    primitives = build_karateka_primitives()
    mesh_idx = builder.add_skinned_mesh("KaratekaMesh", primitives)

    # Create container root node holding both the armature root and the skinned mesh
    mesh_node_idx = len(builder.nodes)
    builder.nodes.append({
        "name": "KaratekaBody",
        "mesh": mesh_idx,
        "skin": skin_idx,
    })

    character_root_idx = len(builder.nodes)
    builder.nodes.append({
        "name": "KaratekaCharacter",
        "children": [bone_nodes[0], mesh_node_idx],
    })

    # 4. Build all 16 skeletal animation clips
    clips = build_all_animations(bone_nodes)
    for item in ANIMATION_CATALOG:
        anim_id = item["id"]
        builder.add_animation(anim_id, clips[anim_id])

    # 5. Export GLB & manifest
    builder.write_glb(glb_dst, scene_root_nodes=[character_root_idx])

    total_verts = sum(len(p.positions) for p in primitives)
    total_tris = sum(len(p.indices) // 3 for p in primitives)
    size_kb = glb_dst.stat().st_size / 1024.0

    manifest = {
        "model": "models/karateka.glb",
        "expressionsAtlas": "textures/expressions.png",
        "grid": {"cols": 4, "rows": 4},
        "stats": {
            "bones": len(BONES),
            "vertices": total_verts,
            "triangles": total_tris,
            "animations": len(ANIMATION_CATALOG),
        },
        "animations": ANIMATION_CATALOG,
    }
    manifest_dst.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"[build] Generated {glb_dst.relative_to(REPO_ROOT)} "
        f"({size_kb:.1f} KB | {len(BONES)} bones | {total_verts} verts | {total_tris} tris | {len(ANIMATION_CATALOG)} animations)"
    )


if __name__ == "__main__":
    build()
