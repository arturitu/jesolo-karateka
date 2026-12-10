#!/usr/bin/env python3
"""
Minimal, zero-dependency glTF 2.0 binary (.glb) writer with full support for:
- Multi-primitive skinned meshes (POSITION, NORMAL, TEXCOORD_0, JOINTS_0, WEIGHTS_0)
- Joint hierarchies & inverseBindMatrices
- Embedded PNG textures (e.g., 4x4 facial expression sprite sheet)
- Skeletal animation clips (translation, rotation quaternion, scale)
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


# glTF 2.0 constants
COMP_UNSIGNED_SHORT = 5123
COMP_UNSIGNED_INT = 5125
COMP_FLOAT = 5126

TARGET_ARRAY_BUFFER = 34962
TARGET_ELEMENT_ARRAY_BUFFER = 34963


def euler_xyz_to_quat(rx: float, ry: float, rz: float) -> Tuple[float, float, float, float]:
    """Convert Euler angles in radians (intrinsic/extrinsic XYZ) to normalized quaternion (x, y, z, w)."""
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)

    # q = qz * qy * qx (standard Three.js 'XYZ' Euler order)
    qx = sx * cy * cz + cx * sy * sz
    qy = cx * sy * cz - sx * cy * sz
    qz = cx * cy * sz + sx * sy * cz
    qw = cx * cy * cz - sx * sy * sz

    length = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if length < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    return (qx / length, qy / length, qz / length, qw / length)


def deg_to_quat(rx_deg: float = 0.0, ry_deg: float = 0.0, rz_deg: float = 0.0) -> Tuple[float, float, float, float]:
    """Convenience helper: degrees (X, Y, Z) -> quaternion (x, y, z, w)."""
    return euler_xyz_to_quat(
        math.radians(rx_deg),
        math.radians(ry_deg),
        math.radians(rz_deg),
    )


class PrimitiveData:
    """Holds geometry & skinning attributes for a single glTF mesh primitive."""

    def __init__(self, material_name: str):
        self.material_name = material_name
        self.positions: List[Tuple[float, float, float]] = []
        self.normals: List[Tuple[float, float, float]] = []
        self.uvs: List[Tuple[float, float]] = []
        self.joints: List[Tuple[int, int, int, int]] = []
        self.weights: List[Tuple[float, float, float, float]] = []
        self.indices: List[int] = []

    def add_vertex(
        self,
        pos: Tuple[float, float, float],
        normal: Tuple[float, float, float],
        uv: Tuple[float, float],
        joints: Tuple[int, int, int, int],
        weights: Tuple[float, float, float, float],
    ) -> int:
        idx = len(self.positions)
        nx, ny, nz = normal
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen > 1e-8:
            normal = (nx / nlen, ny / nlen, nz / nlen)
        else:
            normal = (0.0, 1.0, 0.0)

        wsum = sum(weights)
        if wsum > 1e-8:
            weights = tuple(w / wsum for w in weights)  # type: ignore[assignment]
        else:
            weights = (1.0, 0.0, 0.0, 0.0)

        self.positions.append(pos)
        self.normals.append(normal)
        self.uvs.append(uv)
        self.joints.append(joints)
        self.weights.append(weights)
        return idx

    def add_triangle(self, a: int, b: int, c: int) -> None:
        self.indices.extend((a, b, c))


class GLBBuilder:
    """Constructs and writes a valid glTF 2.0 binary (.glb) file."""

    def __init__(self) -> None:
        self.bin_data = bytearray()
        self.buffer_views: List[dict] = []
        self.accessors: List[dict] = []
        self.materials: List[dict] = []
        self.material_index: Dict[str, int] = {}
        self.images: List[dict] = []
        self.samplers: List[dict] = []
        self.textures: List[dict] = []
        self.nodes: List[dict] = []
        self.meshes: List[dict] = []
        self.skins: List[dict] = []
        self.animations: List[dict] = []

    def _pad_bin(self) -> None:
        rem = len(self.bin_data) % 4
        if rem:
            self.bin_data.extend(b"\x00" * (4 - rem))

    def add_buffer_view(self, raw: bytes, target: Optional[int] = None) -> int:
        self._pad_bin()
        offset = len(self.bin_data)
        self.bin_data.extend(raw)
        bv = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
        }
        if target is not None:
            bv["target"] = target
        idx = len(self.buffer_views)
        self.buffer_views.append(bv)
        return idx

    def add_accessor(
        self,
        raw: bytes,
        component_type: int,
        count: int,
        acc_type: str,
        target: Optional[int] = None,
        min_vals: Optional[List[float]] = None,
        max_vals: Optional[List[float]] = None,
    ) -> int:
        bv_idx = self.add_buffer_view(raw, target=target)
        acc: dict = {
            "bufferView": bv_idx,
            "componentType": component_type,
            "count": count,
            "type": acc_type,
        }
        if min_vals is not None:
            acc["min"] = min_vals
        if max_vals is not None:
            acc["max"] = max_vals
        idx = len(self.accessors)
        self.accessors.append(acc)
        return idx

    def add_png_texture(self, png_path: Path, name: str = "Texture") -> int:
        raw = png_path.read_bytes()
        bv_idx = self.add_buffer_view(raw)
        img_idx = len(self.images)
        self.images.append({
            "name": name,
            "mimeType": "image/png",
            "bufferView": bv_idx,
        })
        if not self.samplers:
            self.samplers.append({
                "magFilter": 9729,  # LINEAR
                "minFilter": 9987,  # LINEAR_MIPMAP_LINEAR
                "wrapS": 33071,     # CLAMP_TO_EDGE
                "wrapT": 33071,     # CLAMP_TO_EDGE
            })
        tex_idx = len(self.textures)
        self.textures.append({
            "name": name,
            "sampler": 0,
            "source": img_idx,
        })
        return tex_idx

    def add_material(
        self,
        name: str,
        base_color: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
        metallic: float = 0.0,
        roughness: float = 0.5,
        texture_index: Optional[int] = None,
        alpha_mode: str = "OPAQUE",
        double_sided: bool = False,
    ) -> int:
        pbr: dict = {
            "baseColorFactor": list(base_color),
            "metallicFactor": metallic,
            "roughnessFactor": roughness,
        }
        if texture_index is not None:
            pbr["baseColorTexture"] = {"index": texture_index}
        mat: dict = {
            "name": name,
            "pbrMetallicRoughness": pbr,
        }
        if alpha_mode != "OPAQUE":
            mat["alphaMode"] = alpha_mode
        if double_sided:
            mat["doubleSided"] = True
        idx = len(self.materials)
        self.materials.append(mat)
        self.material_index[name] = idx
        return idx

    def add_skinned_mesh(self, name: str, primitives: Sequence[PrimitiveData]) -> int:
        gltf_prims = []
        for prim in primitives:
            if not prim.indices:
                continue
            vcount = len(prim.positions)

            # Positions + min/max
            pos_raw = bytearray()
            min_p = [float("inf")] * 3
            max_p = [float("-inf")] * 3
            for x, y, z in prim.positions:
                pos_raw.extend(struct.pack("<3f", x, y, z))
                if x < min_p[0]: min_p[0] = x
                if y < min_p[1]: min_p[1] = y
                if z < min_p[2]: min_p[2] = z
                if x > max_p[0]: max_p[0] = x
                if y > max_p[1]: max_p[1] = y
                if z > max_p[2]: max_p[2] = z

            norm_raw = b"".join(struct.pack("<3f", *n) for n in prim.normals)
            uv_raw = b"".join(struct.pack("<2f", *uv) for uv in prim.uvs)
            joints_raw = b"".join(struct.pack("<4H", *j) for j in prim.joints)
            weights_raw = b"".join(struct.pack("<4f", *w) for w in prim.weights)

            if vcount < 65535:
                idx_raw = struct.pack(f"<{len(prim.indices)}H", *prim.indices)
                idx_comp = COMP_UNSIGNED_SHORT
            else:
                idx_raw = struct.pack(f"<{len(prim.indices)}I", *prim.indices)
                idx_comp = COMP_UNSIGNED_INT

            pos_acc = self.add_accessor(bytes(pos_raw), COMP_FLOAT, vcount, "VEC3", TARGET_ARRAY_BUFFER, min_p, max_p)
            norm_acc = self.add_accessor(norm_raw, COMP_FLOAT, vcount, "VEC3", TARGET_ARRAY_BUFFER)
            uv_acc = self.add_accessor(uv_raw, COMP_FLOAT, vcount, "VEC2", TARGET_ARRAY_BUFFER)
            joints_acc = self.add_accessor(joints_raw, COMP_UNSIGNED_SHORT, vcount, "VEC4", TARGET_ARRAY_BUFFER)
            weights_acc = self.add_accessor(weights_raw, COMP_FLOAT, vcount, "VEC4", TARGET_ARRAY_BUFFER)
            idx_acc = self.add_accessor(idx_raw, idx_comp, len(prim.indices), "SCALAR", TARGET_ELEMENT_ARRAY_BUFFER)

            gltf_prims.append({
                "attributes": {
                    "POSITION": pos_acc,
                    "NORMAL": norm_acc,
                    "TEXCOORD_0": uv_acc,
                    "JOINTS_0": joints_acc,
                    "WEIGHTS_0": weights_acc,
                },
                "indices": idx_acc,
                "material": self.material_index[prim.material_name],
            })

        mesh_idx = len(self.meshes)
        self.meshes.append({"name": name, "primitives": gltf_prims})
        return mesh_idx

    def build_skeleton(
        self,
        bones: Sequence[Tuple[str, Optional[int], Tuple[float, float, float]]],
    ) -> Tuple[List[int], int]:
        """
        bones: list of (name, parent_bone_idx_or_None, world_rest_position)
        Returns (joint_node_indices, skin_index).
        """
        bone_node_indices: List[int] = []
        world_pos = [b[2] for b in bones]

        # Create nodes with local translation relative to parent
        for i, (bname, parent_idx, wpos) in enumerate(bones):
            if parent_idx is None:
                local_t = wpos
            else:
                pw = world_pos[parent_idx]
                local_t = (wpos[0] - pw[0], wpos[1] - pw[1], wpos[2] - pw[2])

            node_idx = len(self.nodes)
            self.nodes.append({
                "name": bname,
                "translation": [round(local_t[0], 6), round(local_t[1], 6), round(local_t[2], 6)],
                "rotation": [0.0, 0.0, 0.0, 1.0],
                "scale": [1.0, 1.0, 1.0],
            })
            bone_node_indices.append(node_idx)

        # Link children
        for i, (_, parent_idx, _) in enumerate(bones):
            if parent_idx is not None:
                pnode = self.nodes[bone_node_indices[parent_idx]]
                pnode.setdefault("children", []).append(bone_node_indices[i])

        # Inverse bind matrices (column-major 4x4 translation(-wpos))
        ibm_raw = bytearray()
        for wx, wy, wz in world_pos:
            # Column-major 4x4 matrix
            mat = (
                1.0, 0.0, 0.0, 0.0,
                0.0, 1.0, 0.0, 0.0,
                0.0, 0.0, 1.0, 0.0,
                -wx, -wy, -wz, 1.0,
            )
            ibm_raw.extend(struct.pack("<16f", *mat))

        ibm_acc = self.add_accessor(bytes(ibm_raw), COMP_FLOAT, len(bones), "MAT4")
        skin_idx = len(self.skins)
        self.skins.append({
            "name": "KaratekaArmature",
            "inverseBindMatrices": ibm_acc,
            "skeleton": bone_node_indices[0],
            "joints": bone_node_indices,
        })
        return bone_node_indices, skin_idx

    def add_animation(
        self,
        name: str,
        tracks: Dict[int, Dict[str, List[Tuple[float, Tuple[float, ...]]]]],
    ) -> int:
        """
        tracks: { node_index: { 'translation' | 'rotation' | 'scale': [(time_sec, value_tuple), ...] } }
        """
        channels = []
        samplers = []

        for node_idx, prop_map in tracks.items():
            for prop, keyframes in prop_map.items():
                if not keyframes:
                    continue
                keyframes = sorted(keyframes, key=lambda kv: kv[0])
                times = [kv[0] for kv in keyframes]
                vals = [kv[1] for kv in keyframes]

                t_raw = struct.pack(f"<{len(times)}f", *times)
                t_acc = self.add_accessor(
                    t_raw,
                    COMP_FLOAT,
                    len(times),
                    "SCALAR",
                    min_vals=[min(times)],
                    max_vals=[max(times)],
                )

                if prop == "rotation":
                    v_raw = b"".join(struct.pack("<4f", *v) for v in vals)
                    v_acc = self.add_accessor(v_raw, COMP_FLOAT, len(vals), "VEC4")
                else:
                    v_raw = b"".join(struct.pack("<3f", *v) for v in vals)
                    v_acc = self.add_accessor(v_raw, COMP_FLOAT, len(vals), "VEC3")

                sampler_idx = len(samplers)
                samplers.append({
                    "input": t_acc,
                    "interpolation": "LINEAR",
                    "output": v_acc,
                })
                channels.append({
                    "sampler": sampler_idx,
                    "target": {
                        "node": node_idx,
                        "path": prop,
                    },
                })

        anim_idx = len(self.animations)
        self.animations.append({
            "name": name,
            "channels": channels,
            "samplers": samplers,
        })
        return anim_idx

    def write_glb(self, out_path: Path, scene_root_nodes: Sequence[int]) -> Path:
        self._pad_bin()
        gltf: dict = {
            "asset": {
                "version": "2.0",
                "generator": "jesolo-karateka Python GLB Builder",
            },
            "scene": 0,
            "scenes": [{"name": "KaratekaScene", "nodes": list(scene_root_nodes)}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "skins": self.skins,
            "materials": self.materials,
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.bin_data)}],
        }
        if self.images:
            gltf["images"] = self.images
        if self.samplers:
            gltf["samplers"] = self.samplers
        if self.textures:
            gltf["textures"] = self.textures
        if self.animations:
            gltf["animations"] = self.animations

        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        json_pad = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b" " * json_pad

        bin_bytes = bytes(self.bin_data)
        total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("wb") as f:
            # GLB Header: magic, version=2, length
            f.write(struct.pack("<4sII", b"glTF", 2, total_length))
            # JSON chunk
            f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
            f.write(json_bytes)
            # BIN chunk
            f.write(struct.pack("<I4s", len(bin_bytes), b"BIN\x00"))
            f.write(bin_bytes)

        return out_path
