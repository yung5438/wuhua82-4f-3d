#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
五華街82號4樓 室內空間 3D 建模生成器
依據現場 13 張實景照片，建構兩組空間（獨立套房 A、一廳二房較大戶型 B）的 3D 模型，
並同步輸出：
  1. glTF 2.0 Binary (.glb) — 含 PBR 材質與節點群組，可直接匯入 Blender / SketchUp / Unity / Windows 3D 檢視器
  2. Wavefront OBJ (.obj + .mtl) — 通用 3D 網格與材質檔
  3. scene_data.js — 供互動式 3D 網頁檢視器直接離線載入（無 CORS 問題）
"""

import json
import math
import os
import struct
from typing import Dict, List, Optional, Tuple


# ============================================================
# 基礎幾何與材質定義
# ============================================================

class Material:
    def __init__(
        self,
        name: str,
        color: Tuple[float, float, float],
        roughness: float = 0.75,
        metalness: float = 0.0,
        opacity: float = 1.0,
        emissive: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    ):
        self.name = name
        self.color = color
        self.roughness = roughness
        self.metalness = metalness
        self.opacity = opacity
        self.emissive = emissive

    def to_dict(self):
        return {
            "name": self.name,
            "color": list(self.color),
            "roughness": self.roughness,
            "metalness": self.metalness,
            "opacity": self.opacity,
            "emissive": list(self.emissive),
        }


def hex_rgb(hex_str: str) -> Tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


# 預定義材質庫（精準對照照片色調）
MATERIALS: Dict[str, Material] = {
    "wall_white": Material("wall_white", hex_rgb("#F2EFE9"), roughness=0.88),
    "wall_cream": Material("wall_cream", hex_rgb("#EAE4D6"), roughness=0.88),
    "wall_wood_h": Material("wall_wood_h", hex_rgb("#B8AA99"), roughness=0.65),
    "wall_tile_gray": Material("wall_tile_gray", hex_rgb("#B5B2AA"), roughness=0.28),
    "wall_tile_white": Material("wall_tile_white", hex_rgb("#E5E3DD"), roughness=0.35),
    "floor_tile_white": Material("floor_tile_white", hex_rgb("#ECEAE4"), roughness=0.22),
    "floor_tile_dark": Material("floor_tile_dark", hex_rgb("#3A332E"), roughness=0.65),
    "floor_balcony": Material("floor_balcony", hex_rgb("#C9C5BC"), roughness=0.75),
    "baseboard_dark": Material("baseboard_dark", hex_rgb("#3B2820"), roughness=0.55),
    "ceiling_white": Material("ceiling_white", hex_rgb("#F7F7F5"), roughness=0.92),
    "ceiling_wood": Material("ceiling_wood", hex_rgb("#C48A47"), roughness=0.52),
    "cabinet_taupe": Material("cabinet_taupe", hex_rgb("#A89A8B"), roughness=0.38),
    "cabinet_wood_gray": Material("cabinet_wood_gray", hex_rgb("#9E948A"), roughness=0.55),
    "wood_light": Material("wood_light", hex_rgb("#D6C7B2"), roughness=0.62),
    "wood_oak": Material("wood_oak", hex_rgb("#C9A679"), roughness=0.55),
    "steel": Material("steel", hex_rgb("#C8CCD0"), roughness=0.28, metalness=0.82),
    "chrome": Material("chrome", hex_rgb("#DFE4E8"), roughness=0.15, metalness=0.92),
    "glass_backsplash": Material("glass_backsplash", hex_rgb("#BBD5D8"), roughness=0.12, metalness=0.05),
    "glass_clear": Material("glass_clear", hex_rgb("#CDE6F2"), roughness=0.08, metalness=0.1, opacity=0.32),
    "glass_frosted": Material("glass_frosted", hex_rgb("#DCE6EA"), roughness=0.45, metalness=0.05, opacity=0.68),
    "window_frame": Material("window_frame", hex_rgb("#E8E7E1"), roughness=0.42, metalness=0.2),
    "iron_grille": Material("iron_grille", hex_rgb("#EAEAE6"), roughness=0.45, metalness=0.35),
    "door_cream": Material("door_cream", hex_rgb("#E8E1CF"), roughness=0.48),
    "gold_trim": Material("gold_trim", hex_rgb("#B59348"), roughness=0.28, metalness=0.85),
    "door_wood_light": Material("door_wood_light", hex_rgb("#CFC4B4"), roughness=0.58),
    "black_glass": Material("black_glass", hex_rgb("#1C1E22"), roughness=0.15, metalness=0.25),
    "dark_plastic": Material("dark_plastic", hex_rgb("#2C2F35"), roughness=0.55),
    "white_appliance": Material("white_appliance", hex_rgb("#F4F5F7"), roughness=0.30),
    "porcelain": Material("porcelain", hex_rgb("#F7F8FA"), roughness=0.18),
    "purple_lid": Material("purple_lid", hex_rgb("#9D2B6B"), roughness=0.25, opacity=0.88),
    "curtain_gold": Material("curtain_gold", hex_rgb("#9E7A4B"), roughness=0.85),
    "curtain_floral_pink": Material("curtain_floral_pink", hex_rgb("#D8B8B8"), roughness=0.88),
    "curtain_floral_blue": Material("curtain_floral_blue", hex_rgb("#C9C7D4"), roughness=0.88),
    "curtain_lavender": Material("curtain_lavender", hex_rgb("#A69CA3"), roughness=0.88),
    "bed_sheet_blue": Material("bed_sheet_blue", hex_rgb("#7C9CB5"), roughness=0.85),
    "bed_stripe_yellow": Material("bed_stripe_yellow", hex_rgb("#DFD27B"), roughness=0.85),
    "pillow_stripe": Material("pillow_stripe", hex_rgb("#94B0C2"), roughness=0.85),
    "sofa_beige": Material("sofa_beige", hex_rgb("#B8AFA2"), roughness=0.88),
    "cutting_board_yellow": Material("cutting_board_yellow", hex_rgb("#DEC342"), roughness=0.45),
    "cloth_red": Material("cloth_red", hex_rgb("#B82528"), roughness=0.88),
    "cloth_gray": Material("cloth_gray", hex_rgb("#929699"), roughness=0.88),
    "led_light": Material("led_light", hex_rgb("#FFFDF5"), roughness=0.2, emissive=hex_rgb("#FFF8DC")),
    "led_orange": Material("led_orange", hex_rgb("#FF8A1F"), roughness=0.2, emissive=hex_rgb("#FF6A00")),
    "ps4_box": Material("ps4_box", hex_rgb("#1A2338"), roughness=0.45),
    "bottle_orange": Material("bottle_orange", hex_rgb("#D97A2B"), roughness=0.25),
    "bottle_teal": Material("bottle_teal", hex_rgb("#3EA6A8"), roughness=0.3),
}


class SceneBuilder:
    """收集 3D 幾何體（支援盒體 Box 與圓柱 Cylinder），並可同時匯出 GLB、OBJ 與前端 JSON"""

    def __init__(self, unit_id: str, title: str, subtitle: str):
        self.unit_id = unit_id
        self.title = title
        self.subtitle = subtitle
        self.items: List[dict] = []
        self.annotations: List[dict] = []
        self.cameras: List[dict] = []

    def add_box(
        self,
        name: str,
        x: float,
        y: float,
        z: float,
        w: float,
        h: float,
        d: float,
        mat: str,
        layer: str = "furniture",
        ry: float = 0.0,
    ):
        """加入一個以最小角落或中心定義？為了建築精準，這裡統一使用 (x, y, z) 為【底面最小角 (minX, minY, minZ)】"""
        cx = x + w / 2.0
        cy = y + h / 2.0
        cz = z + d / 2.0
        self.items.append({
            "type": "box",
            "name": name,
            "layer": layer,
            "mat": mat,
            "pos": [round(cx, 4), round(cy, 4), round(cz, 4)],
            "size": [round(w, 4), round(h, 4), round(d, 4)],
            "ry": round(ry, 4),
        })

    def add_cylinder(
        self,
        name: str,
        cx: float,
        y_bottom: float,
        cz: float,
        r: float,
        h: float,
        mat: str,
        layer: str = "furniture",
        segments: int = 16,
    ):
        cy = y_bottom + h / 2.0
        self.items.append({
            "type": "cylinder",
            "name": name,
            "layer": layer,
            "mat": mat,
            "pos": [round(cx, 4), round(cy, 4), round(cz, 4)],
            "radius": round(r, 4),
            "height": round(h, 4),
            "segments": segments,
        })

    def add_annotation(self, label: str, x: float, y: float, z: float, detail: str = ""):
        self.annotations.append({
            "label": label,
            "pos": [round(x, 3), round(y, 3), round(z, 3)],
            "detail": detail,
        })

    def add_camera(self, name: str, pos: List[float], target: List[float]):
        self.cameras.append({
            "name": name,
            "pos": pos,
            "target": target,
        })


# ============================================================
# 幾何網格展開工具（用於產生 GLB 與 OBJ）
# ============================================================

def build_box_mesh(pos, size, ry=0.0):
    cx, cy, cz = pos
    w, h, d = size
    hx, hy, hz = w / 2.0, h / 2.0, d / 2.0
    cos_r = math.cos(ry)
    sin_r = math.sin(ry)

    def xform(lx, ly, lz):
        rx = lx * cos_r + lz * sin_r + cx
        ry_v = ly + cy
        rz = -lx * sin_r + lz * cos_r + cz
        return (rx, ry_v, rz)

    def xform_n(nx, ny, nz):
        return (nx * cos_r + nz * sin_r, ny, -nx * sin_r + nz * cos_r)

    # 6 faces, each 4 vertices, 2 triangles (CCW)
    faces = [
        # +Z front
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        # -Z back
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        # +X right
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        # -X left
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        # +Y top
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        # -Y bottom
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    verts, norms, indices = [], [], []
    for n, corners in faces:
        base = len(verts)
        tn = xform_n(*n)
        for c in corners:
            verts.append(xform(*c))
            norms.append(tn)
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return verts, norms, indices


def build_cylinder_mesh(pos, r, h, segments=16):
    cx, cy, cz = pos
    hy = h / 2.0
    verts, norms, indices = [], [], []

    # Side wall
    for i in range(segments):
        a0 = 2.0 * math.pi * i / segments
        a1 = 2.0 * math.pi * (i + 1) / segments
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        base = len(verts)
        verts.extend([
            (cx + r * c0, cy - hy, cz + r * s0),
            (cx + r * c1, cy - hy, cz + r * s1),
            (cx + r * c1, cy + hy, cz + r * s1),
            (cx + r * c0, cy + hy, cz + r * s0),
        ])
        norms.extend([
            (c0, 0.0, s0),
            (c1, 0.0, s1),
            (c1, 0.0, s1),
            (c0, 0.0, s0),
        ])
        # Outward CCW when looking from outside (+X, +Z)
        indices.extend([base, base + 2, base + 1, base, base + 3, base + 2])

    # Top cap
    top_center = len(verts)
    verts.append((cx, cy + hy, cz))
    norms.append((0.0, 1.0, 0.0))
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        verts.append((cx + r * math.cos(a), cy + hy, cz + r * math.sin(a)))
        norms.append((0.0, 1.0, 0.0))
    for i in range(segments):
        nxt = (i + 1) % segments
        indices.extend([top_center, top_center + 1 + nxt, top_center + 1 + i])

    # Bottom cap
    bot_center = len(verts)
    verts.append((cx, cy - hy, cz))
    norms.append((0.0, -1.0, 0.0))
    for i in range(segments):
        a = 2.0 * math.pi * i / segments
        verts.append((cx + r * math.cos(a), cy - hy, cz + r * math.sin(a)))
        norms.append((0.0, -1.0, 0.0))
    for i in range(segments):
        nxt = (i + 1) % segments
        indices.extend([bot_center, bot_center + 1 + i, bot_center + 1 + nxt])

    return verts, norms, indices


# ============================================================
# 匯出 glTF 2.0 Binary (.glb)
# ============================================================

def export_glb(scene: SceneBuilder, out_path: str):
    # 按材質合併網格以獲得高效、乾淨且相容性極佳的 GLB，同時保留各群組節點（依 layer_mat 分組）
    groups: Dict[Tuple[str, str], dict] = {}
    used_mats: List[str] = []

    for item in scene.items:
        key = (item["layer"], item["mat"])
        if key not in groups:
            groups[key] = {"verts": [], "norms": [], "indices": []}
        if item["mat"] not in used_mats:
            used_mats.append(item["mat"])

        if item["type"] == "box":
            v, n, idx = build_box_mesh(item["pos"], item["size"], item.get("ry", 0.0))
        else:
            v, n, idx = build_cylinder_mesh(
                item["pos"], item["radius"], item["height"], item.get("segments", 16)
            )
        g = groups[key]
        offset = len(g["verts"])
        g["verts"].extend(v)
        g["norms"].extend(n)
        g["indices"].extend([i + offset for i in idx])

    mat_index = {m: i for i, m in enumerate(used_mats)}
    gltf_materials = []
    for m_name in used_mats:
        m = MATERIALS[m_name]
        mat_def = {
            "name": m.name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [m.color[0], m.color[1], m.color[2], m.opacity],
                "metallicFactor": m.metalness,
                "roughnessFactor": m.roughness,
            },
            "doubleSided": True,
        }
        if m.opacity < 0.99:
            mat_def["alphaMode"] = "BLEND"
        if any(e > 0 for e in m.emissive):
            mat_def["emissiveFactor"] = list(m.emissive)
        gltf_materials.append(mat_def)

    bin_chunks = bytearray()
    buffer_views = []
    accessors = []
    meshes = []
    nodes = []

    def append_buffer(data: bytes, target: Optional[int] = None) -> int:
        # 4-byte alignment
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        offset = len(bin_chunks)
        bin_chunks.extend(data)
        bv = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(data),
        }
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    for (layer, mat_name), g in groups.items():
        verts = g["verts"]
        norms = g["norms"]
        indices = g["indices"]
        if not verts:
            continue

        min_v = [min(v[i] for v in verts) for i in range(3)]
        max_v = [max(v[i] for v in verts) for i in range(3)]

        v_bytes = b"".join(struct.pack("<3f", *v) for v in verts)
        n_bytes = b"".join(struct.pack("<3f", *n) for n in norms)
        i_bytes = b"".join(struct.pack("<I", i) for i in indices)

        bv_v = append_buffer(v_bytes, 34962)  # ARRAY_BUFFER
        bv_n = append_buffer(n_bytes, 34962)
        bv_i = append_buffer(i_bytes, 34963)  # ELEMENT_ARRAY_BUFFER

        acc_v = len(accessors)
        accessors.append({
            "bufferView": bv_v,
            "componentType": 5126,  # FLOAT
            "count": len(verts),
            "type": "VEC3",
            "min": min_v,
            "max": max_v,
        })
        acc_n = len(accessors)
        accessors.append({
            "bufferView": bv_n,
            "componentType": 5126,
            "count": len(norms),
            "type": "VEC3",
        })
        acc_i = len(accessors)
        accessors.append({
            "bufferView": bv_i,
            "componentType": 5125,  # UNSIGNED_INT
            "count": len(indices),
            "type": "SCALAR",
        })

        mesh_idx = len(meshes)
        mesh_name = f"{layer}_{mat_name}"
        meshes.append({
            "name": mesh_name,
            "primitives": [{
                "attributes": {"POSITION": acc_v, "NORMAL": acc_n},
                "indices": acc_i,
                "material": mat_index[mat_name],
            }],
        })
        nodes.append({"name": mesh_name, "mesh": mesh_idx})

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)

    gltf = {
        "asset": {
            "version": "2.0",
            "generator": "WuhuaSt82-4F-3D-Builder",
        },
        "scene": 0,
        "scenes": [{"name": scene.unit_id, "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": gltf_materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    header = struct.pack("<3I", 0x46546C67, 2, total_length)  # 'glTF', v2
    json_chunk_header = struct.pack("<2I", len(json_bytes), 0x4E4F534A)  # 'JSON'
    bin_chunk_header = struct.pack("<2I", len(bin_chunks), 0x004E4942)   # 'BIN\0'

    with open(out_path, "wb") as f:
        f.write(header)
        f.write(json_chunk_header)
        f.write(json_bytes)
        f.write(bin_chunk_header)
        f.write(bin_chunks)


# ============================================================
# 匯出 Wavefront OBJ (.obj + .mtl)
# ============================================================

def export_obj(scene: SceneBuilder, out_obj_path: str):
    base_dir = os.path.dirname(out_obj_path)
    mtl_filename = os.path.splitext(os.path.basename(out_obj_path))[0] + ".mtl"
    mtl_path = os.path.join(base_dir, mtl_filename)

    used_mats = []
    for item in scene.items:
        if item["mat"] not in used_mats:
            used_mats.append(item["mat"])

    # Write MTL
    with open(mtl_path, "w", encoding="utf-8") as fm:
        fm.write(f"# Material library for {scene.title}\n\n")
        for m_name in used_mats:
            m = MATERIALS[m_name]
            r, g, b = m.color
            fm.write(f"newmtl {m.name}\n")
            fm.write(f"Ka {r*0.2:.4f} {g*0.2:.4f} {b*0.2:.4f}\n")
            fm.write(f"Kd {r:.4f} {g:.4f} {b:.4f}\n")
            spec = (1.0 - m.roughness) * 0.6
            fm.write(f"Ks {spec:.4f} {spec:.4f} {spec:.4f}\n")
            fm.write(f"d {m.opacity:.4f}\n")
            fm.write("illum 2\n\n")

    # Write OBJ
    with open(out_obj_path, "w", encoding="utf-8") as fo:
        fo.write(f"# {scene.title} - 3D Interior Model\n")
        fo.write(f"mtllib {mtl_filename}\n\n")
        v_offset = 1
        n_offset = 1
        for idx_item, item in enumerate(scene.items):
            if item["type"] == "box":
                verts, norms, indices = build_box_mesh(
                    item["pos"], item["size"], item.get("ry", 0.0)
                )
            else:
                verts, norms, indices = build_cylinder_mesh(
                    item["pos"], item["radius"], item["height"], item.get("segments", 16)
                )
            safe_name = f"{item['layer']}_{idx_item:03d}_{item['name']}"
            fo.write(f"o {safe_name}\n")
            fo.write(f"usemtl {item['mat']}\n")
            for v in verts:
                fo.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
            for n in norms:
                fo.write(f"vn {n[0]:.4f} {n[1]:.4f} {n[2]:.4f}\n")
            for i in range(0, len(indices), 3):
                a = indices[i]
                b = indices[i + 1]
                c = indices[i + 2]
                fo.write(
                    f"f {a+v_offset}//{a+n_offset} {b+v_offset}//{b+n_offset} {c+v_offset}//{c+n_offset}\n"
                )
            v_offset += len(verts)
            n_offset += len(norms)


# ============================================================
# 空間 A：獨立套房（2020 年照片：床＋電陶爐流理台＋木天花板衛浴）
# ============================================================

def build_unit_a_studio() -> SceneBuilder:
    s = SceneBuilder(
        unit_id="unit_a_studio",
        title="獨立套房 A（2020 實景）",
        subtitle="五華街82號4樓｜雙人床・單口電陶爐流理台・外推鐵窗・木質天花板衛浴",
    )

    H = 2.70  # 主空間層高
    BH = 2.38 # 衛浴木天花板高度
    T = 0.12  # 牆厚

    # 座標系：主室 x in [0, 3.60], z in [0, 3.80]
    # 衛浴位於東側（右邊），北牆與流理台／爐具切齊：x in [3.60, 5.35], z in [0.0, 2.05]

    # ---------- 1. 地板 ----------
    s.add_box("main_floor", 0.0, -0.06, 0.0, 3.60, 0.06, 3.80, "floor_tile_white", layer="floor")
    s.add_box("bath_floor", 3.60, -0.06, 0.0, 1.75, 0.06, 2.05, "floor_tile_dark", layer="floor")
    # 外推窗台底板
    s.add_box("window_balcony_slab", -0.55, 0.90, 0.25, 0.55, 0.08, 1.65, "floor_balcony", layer="floor")

    # ---------- 2. 牆體 ----------
    # 北牆 (z = 0, 主室床頭與流理台背牆，延伸至東側衛浴北牆並留衛浴高窗 x: 3.90~4.65, y: 1.55~2.28)
    s.add_box("wall_north", -T, 0.0, -T, 3.60 + T, H, T, "wall_white", layer="wall")
    s.add_box("bath_wall_n_left", 3.60, 0.0, -T, 0.30, H, T, "wall_tile_gray", layer="wall")
    s.add_box("bath_wall_n_win_b", 3.90, 0.0, -T, 0.75, 1.55, T, "wall_tile_gray", layer="wall")
    s.add_box("bath_wall_n_win_t", 3.90, 2.28, -T, 0.75, H - 2.28, T, "wall_tile_gray", layer="wall")
    s.add_box("bath_wall_n_right", 4.65, 0.0, -T, 0.70 + T, H, T, "wall_tile_gray", layer="wall")

    # 東牆／主室與衛浴隔間牆 (x = 3.60)：
    #   z: 0.0~0.75 為流理台右側橫紋木牆
    #   z: 0.75~1.55 為衛浴拉門洞（高 2.05m，緊鄰流理台前方）
    #   z: 1.55~3.80 為白牆（掛 HERAN 冷氣）
    s.add_box("wall_east_wood", 3.60, 0.0, 0.0, T, H, 0.75, "wall_wood_h", layer="wall")
    s.add_box("wall_east_door_above", 3.60, 2.05, 0.75, T, H - 2.05, 0.80, "wall_white", layer="wall")
    s.add_box("wall_east_white", 3.60, 0.0, 1.55, T, H, 2.25, "wall_white", layer="wall")

    # 衛浴外牆（東牆 x = 5.35、南牆 z = 2.05，灰色壁磚）
    s.add_box("bath_wall_east", 5.35, 0.0, 0.0, T, H, 2.05 + T, "wall_tile_gray", layer="wall")
    s.add_box("bath_wall_south", 3.60, 0.0, 2.05, 1.75 + T, H, T, "wall_tile_gray", layer="wall")

    # 南牆 (z = 3.80, 含套房出入口門洞 x: 2.35~3.25)
    s.add_box("wall_south_left", -T, 0.0, 3.80, 2.35 + T, H, T, "wall_white", layer="wall")
    s.add_box("wall_south_right", 3.25, 0.0, 3.80, 0.35 + T, H, T, "wall_white", layer="wall")
    s.add_box("wall_south_header", 2.35, 2.08, 3.80, 0.90, H - 2.08, T, "wall_white", layer="wall")

    # 西牆 (x = 0, 北段窗洞 z: 0.28~1.88, 窗台高 0.95, 窗頂 2.25; 南段為完整白牆)
    s.add_box("wall_west_n_corner", -T, 0.0, 0.0, T, H, 0.28, "wall_white", layer="wall")
    s.add_box("wall_west_win_below", -T, 0.0, 0.28, T, 0.95, 1.60, "wall_white", layer="wall")
    s.add_box("wall_west_win_above", -T, 2.25, 0.28, T, H - 2.25, 1.60, "wall_white", layer="wall")
    s.add_box("wall_west_south", -T, 0.0, 1.88, T, H, 1.92, "wall_white", layer="wall")

    # ---------- 3. 天花板與嵌燈 ----------
    s.add_box("main_ceiling", 0.0, H, 0.0, 3.60, 0.08, 3.80, "ceiling_white", layer="ceiling")
    s.add_cylinder("main_light_1", 1.25, H - 0.02, 1.10, 0.08, 0.03, "led_light", layer="ceiling")
    s.add_cylinder("main_light_2", 2.55, H - 0.02, 2.40, 0.08, 0.03, "led_light", layer="ceiling")

    # 衛浴原木企口板天花板 + 抽風扇 + 圓形嵌燈
    s.add_box("bath_ceiling_wood", 3.60, BH, 0.0, 1.75, 0.06, 2.05, "ceiling_wood", layer="ceiling")
    s.add_box("bath_exhaust_fan", 4.05, BH - 0.02, 0.28, 0.30, 0.03, 0.30, "white_appliance", layer="ceiling")
    s.add_cylinder("bath_light", 4.55, BH - 0.02, 1.02, 0.08, 0.03, "led_light", layer="ceiling")

    # ---------- 4. 門窗與防盜鐵窗 ----------
    # 主窗鋁框與玻璃 (西牆 z: 0.28~1.88, y: 0.95~2.25)
    s.add_box("win_frame_bot", -0.10, 0.95, 0.28, 0.10, 0.05, 1.60, "window_frame", layer="window")
    s.add_box("win_frame_top", -0.10, 2.20, 0.28, 0.10, 0.05, 1.60, "window_frame", layer="window")
    s.add_box("win_frame_l", -0.10, 0.95, 0.28, 0.10, 1.30, 0.05, "window_frame", layer="window")
    s.add_box("win_frame_r", -0.10, 0.95, 1.83, 0.10, 1.30, 0.05, "window_frame", layer="window")
    s.add_box("win_frame_mid", -0.09, 0.95, 1.06, 0.06, 1.30, 0.05, "window_frame", layer="window")
    # 窗右霧面玻璃 (靠近床頭) + 窗左透明玻璃
    s.add_box("win_glass_frosted", -0.06, 1.00, 0.33, 0.02, 1.20, 0.73, "glass_frosted", layer="window")
    s.add_box("win_glass_clear", -0.06, 1.00, 1.11, 0.02, 1.20, 0.72, "glass_clear", layer="window")

    # 外推白色防盜鐵窗
    for i in range(6):
        z_bar = 0.36 + i * 0.28
        s.add_box(f"grille_v_{i}", -0.52, 0.98, z_bar, 0.03, 1.35, 0.03, "iron_grille", layer="window")
    for j in range(4):
        y_bar = 1.15 + j * 0.34
        s.add_box(f"grille_h_{j}", -0.52, y_bar, 0.28, 0.03, 0.03, 1.60, "iron_grille", layer="window")
    # 鐵窗頂蓋
    s.add_box("grille_roof", -0.55, 2.33, 0.25, 0.55, 0.04, 1.65, "iron_grille", layer="window")

    # 咖啡金色窗簾（掛於主窗右側靠近床頭）
    s.add_cylinder("curtain_rod", 0.04, 2.28, 0.22, 0.015, 0.015, "wood_light", layer="furniture")
    s.add_box("curtain_rod_bar", 0.03, 2.26, 0.22, 0.025, 0.025, 1.72, "window_frame", layer="furniture")
    s.add_box("curtain_gold_top", 0.03, 1.95, 0.26, 0.07, 0.32, 0.62, "curtain_gold", layer="furniture")
    s.add_box("curtain_gold_drape", 0.03, 1.12, 0.26, 0.09, 0.85, 0.36, "curtain_gold", layer="furniture")

    # 衛浴淺灰木紋拉門（位於東牆流理台前方 z: 0.75~1.55）+ 上方 PS4 Pro 盒
    s.add_box("bath_sliding_door", 3.55, 0.01, 1.38, 0.04, 2.04, 0.86, "door_wood_light", layer="fixture")
    s.add_box("bath_door_track", 3.53, 2.05, 0.72, 0.06, 0.05, 1.55, "door_wood_light", layer="fixture")
    s.add_box("ps4_box", 3.45, 2.10, 0.85, 0.14, 0.16, 0.42, "ps4_box", layer="furniture")

    # 衛浴小氣窗（北牆高處 x: 3.90~4.65, y: 1.55~2.28）
    s.add_box("bath_win_frame", 3.90, 1.55, -0.08, 0.75, 0.73, 0.08, "window_frame", layer="window")
    s.add_box("bath_win_glass", 3.95, 1.60, -0.04, 0.65, 0.63, 0.02, "glass_clear", layer="window")

    # 套房大門
    s.add_box("entry_door", 2.35, 0.0, 3.81, 0.90, 2.08, 0.05, "door_cream", layer="fixture")
    s.add_box("entry_door_handle", 2.43, 0.95, 3.76, 0.12, 0.04, 0.06, "chrome", layer="fixture")

    # ---------- 5. 雙人床組（靠北牆左側） ----------
    # 床頭箱 (x: 0.42~1.98, z: 0.0~0.28)
    s.add_box("headboard_frame", 0.42, 0.0, 0.0, 1.56, 0.96, 0.28, "wood_light", layer="furniture")
    s.add_box("headboard_cushion", 0.48, 0.42, 0.26, 1.44, 0.34, 0.06, "wall_cream", layer="furniture")
    # 床底座 (x: 0.42~1.98, z: 0.28~2.20)
    s.add_box("bed_base", 0.42, 0.0, 0.28, 1.56, 0.28, 1.92, "wood_light", layer="furniture")
    # 床墊（藍灰條紋床包 + 黃色條紋色塊）
    s.add_box("mattress", 0.44, 0.28, 0.30, 1.52, 0.22, 1.88, "bed_sheet_blue", layer="furniture")
    s.add_box("mattress_stripe_y", 0.435, 0.285, 1.15, 1.53, 0.222, 0.26, "bed_stripe_yellow", layer="furniture")
    # 枕頭與棉被
    s.add_box("pillow_left", 0.56, 0.50, 0.38, 0.58, 0.16, 0.38, "pillow_stripe", layer="furniture")
    s.add_box("pillow_right", 1.24, 0.50, 0.38, 0.58, 0.16, 0.38, "pillow_stripe", layer="furniture")
    s.add_box("duvet_fold", 0.65, 0.50, 0.80, 1.05, 0.14, 0.65, "bed_sheet_blue", layer="furniture")

    # 窗下黑色行李箱與圓椅
    s.add_box("suitcase", 0.05, 0.0, 0.36, 0.28, 0.62, 0.42, "dark_plastic", layer="furniture")
    s.add_cylinder("stool_seat", 0.22, 0.44, 1.08, 0.19, 0.04, "wall_cream", layer="furniture")
    s.add_cylinder("stool_leg_1", 0.10, 0.0, 0.98, 0.015, 0.44, "chrome", layer="furniture")
    s.add_cylinder("stool_leg_2", 0.34, 0.0, 0.98, 0.015, 0.44, "chrome", layer="furniture")
    s.add_cylinder("stool_leg_3", 0.10, 0.0, 1.18, 0.015, 0.44, "chrome", layer="furniture")
    s.add_cylinder("stool_leg_4", 0.34, 0.0, 1.18, 0.015, 0.44, "chrome", layer="furniture")

    # ---------- 6. 一字型流理台廚具（靠北牆右側 x: 2.06~3.58） ----------
    # 左側防濺隔板（分隔床與水槽）
    s.add_box("kitchen_side_panel", 2.04, 0.0, 0.0, 0.03, 1.62, 0.62, "cabinet_taupe", layer="fixture")
    # 下櫃
    s.add_box("kitchen_lower_cab", 2.07, 0.0, 0.0, 1.51, 0.84, 0.58, "cabinet_taupe", layer="fixture")
    # 門片把手
    for hx in [2.32, 2.52, 2.95, 3.32]:
        s.add_box(f"cab_handle_{hx:.2f}", hx, 0.68, 0.58, 0.12, 0.02, 0.03, "chrome", layer="fixture")
    # 不鏽鋼檯面
    s.add_box("kitchen_countertop", 2.07, 0.84, 0.0, 1.51, 0.04, 0.60, "steel", layer="fixture")
    # 水槽盆 (左側)
    s.add_box("kitchen_sink", 2.18, 0.85, 0.10, 0.48, 0.04, 0.38, "dark_plastic", layer="fixture")
    s.add_cylinder("kitchen_faucet_base", 2.16, 0.88, 0.25, 0.025, 0.18, "chrome", layer="fixture")
    s.add_box("kitchen_faucet_spout", 2.16, 1.03, 0.24, 0.18, 0.025, 0.025, "chrome", layer="fixture")
    # 單口電陶爐 (右側)
    s.add_box("induction_cooktop", 3.05, 0.88, 0.12, 0.38, 0.02, 0.36, "black_glass", layer="fixture")
    # 湖水綠強化烤漆玻璃背板
    s.add_box("kitchen_backsplash", 2.07, 0.88, 0.01, 1.51, 0.72, 0.02, "glass_backsplash", layer="fixture")
    # 黃色砧板、紅色抹布、洗碗精與水壺細節
    s.add_box("yellow_cutting_board", 2.46, 1.05, 0.035, 0.24, 0.34, 0.015, "cutting_board_yellow", layer="furniture")
    s.add_box("red_dishcloth", 2.75, 0.885, 0.24, 0.22, 0.015, 0.20, "cloth_red", layer="furniture")
    s.add_cylinder("soap_bottle", 2.12, 0.88, 0.09, 0.035, 0.22, "bottle_orange", layer="furniture")
    s.add_box("water_pitcher_1", 3.02, 0.88, 0.08, 0.10, 0.22, 0.10, "bottle_teal", layer="furniture")
    s.add_cylinder("electric_kettle", 3.38, 0.88, 0.12, 0.075, 0.22, "steel", layer="furniture")

    # 上吊櫃：左側白色烘碗機 + 右側奶茶色上櫃與抽油煙機
    s.add_box("dish_dryer", 2.07, 1.60, 0.0, 0.74, 0.44, 0.34, "white_appliance", layer="fixture")
    s.add_box("upper_cab_right", 2.81, 1.68, 0.0, 0.77, 0.56, 0.34, "cabinet_taupe", layer="fixture")
    s.add_box("range_hood", 2.85, 1.58, 0.0, 0.70, 0.10, 0.42, "steel", layer="fixture")

    # ---------- 7. HERAN 冷氣室內機（東牆南段上方，避開衛浴拉門） ----------
    s.add_box("ac_unit_body", 3.35, 2.22, 2.35, 0.24, 0.28, 0.86, "white_appliance", layer="fixture")
    s.add_box("ac_led_display", 3.34, 2.34, 2.47, 0.015, 0.06, 0.06, "led_orange", layer="fixture")

    # ---------- 8. 衛浴設備（位於右側 x: 3.60~5.35, z: 0.0~2.05，由拉門朝東看完美還原 133896.jpg） ----------
    # 馬桶（面向西，背靠衛浴東牆 x = 5.35，位於中間 z = 1.00）
    s.add_box("toilet_tank", 5.13, 0.38, 0.79, 0.20, 0.42, 0.42, "porcelain", layer="fixture")
    s.add_cylinder("toilet_bowl", 4.96, 0.0, 1.00, 0.20, 0.40, "porcelain", layer="fixture")
    s.add_box("toilet_lid_open", 5.09, 0.42, 0.83, 0.04, 0.40, 0.34, "porcelain", layer="fixture")
    # 雙層毛巾架與毛巾（馬桶上方，東牆）
    s.add_box("towel_rack_top", 5.24, 1.48, 0.69, 0.09, 0.025, 0.62, "chrome", layer="fixture")
    s.add_box("towel_rack_bot", 5.24, 1.32, 0.69, 0.09, 0.025, 0.62, "chrome", layer="fixture")
    s.add_box("towel_gray", 5.24, 1.12, 0.82, 0.02, 0.22, 0.20, "cloth_gray", layer="furniture")
    s.add_box("towel_red", 5.31, 0.90, 1.12, 0.02, 0.24, 0.14, "cloth_red", layer="furniture")

    # 直立式紫蓋洗衣機（靠東牆右側／東南角 x: 4.76~5.32, z: 1.46~2.00）
    s.add_box("washer_body", 4.76, 0.0, 1.46, 0.56, 0.88, 0.54, "white_appliance", layer="fixture")
    s.add_box("washer_lid_purple", 5.16, 0.88, 1.50, 0.12, 0.22, 0.46, "purple_lid", layer="fixture")

    # 左側淋浴花灑滑桿 + 洗手台（靠北牆 z = 0.0，氣窗下方）
    s.add_cylinder("shower_rod", 4.25, 0.85, 0.08, 0.016, 1.05, "chrome", layer="fixture")
    s.add_box("shower_mixer", 4.16, 0.82, 0.04, 0.18, 0.08, 0.10, "chrome", layer="fixture")
    s.add_cylinder("bath_sink", 3.92, 0.72, 0.26, 0.22, 0.16, "porcelain", layer="fixture")

    # ---------- 9. 空間標註與預設視角 ----------
    s.add_annotation("雙人床組", 1.20, 0.85, 1.20, "淺木紋床底＋置物床頭箱，緊鄰流理台")
    s.add_annotation("流理台與爐具區", 2.82, 1.35, 0.35, "不鏽鋼檯面・烘碗機・抽油煙機・與右側衛浴切齊")
    s.add_annotation("對外鋁窗與白鐵窗", -0.15, 1.65, 1.10, "外推防盜鐵窗曬衣區＋咖啡金色窗簾")
    s.add_annotation("木天花板衛浴（右側切齊）", 4.50, 1.35, 1.02, "原木企口天花板・淋浴區・馬桶・紫蓋洗衣機")
    s.add_annotation("HERAN 分離式冷氣", 3.40, 2.35, 2.75, "東側牆面高處安裝")

    s.add_camera("全景鳥瞰", [6.8, 5.2, 6.6], [2.4, 0.9, 1.7])
    s.add_camera("床與流理台視角（照片還原）", [0.85, 1.45, 3.45], [2.15, 0.95, 0.35])
    s.add_camera("流理台近景", [2.65, 1.35, 1.75], [2.85, 1.15, 0.15])
    s.add_camera("衛浴實景視角（右側）", [3.15, 1.45, 1.12], [5.15, 1.05, 1.02])
    s.add_camera("垂直平面俯視", [2.5, 9.2, 2.0], [2.5, 0.0, 1.9])

    return s


# ============================================================
# 空間 B：較大戶型／一廳二房（2022 年照片：544084–544088）
# ============================================================

def build_unit_b_apartment() -> SceneBuilder:
    s = SceneBuilder(
        unit_id="unit_b_apartment",
        title="一廳二房戶型 B（2022 實景）",
        subtitle="五華街82號4樓｜玄關・瓦斯爐廚房客廳・陽台落地窗・空房・L型衣櫃主臥",
    )

    H = 2.75  # 層高
    T = 0.12  # 牆厚

    # 總佔地：主室內 x in [0.0, 6.60], z in [0.0, 5.80]
    # 外推陽台：x in [6.60, 7.55], z in [3.30, 5.80]
    # 區域劃分：
    #   北側（z: 0.0 ~ 3.10）：
    #     - 次臥／空房（544087）：x in [0.0, 2.45], z in [0.0, 3.10]
    #     - 中央走廊（544084）：  x in [2.45, 3.65], z in [0.0, 3.30]
    #     - 主臥室（544088）：    x in [3.65, 6.60], z in [0.0, 3.10]（與走廊端相通或開放式衣櫃區）
    #   南側（z: 3.10 ~ 5.80）：
    #     - 玄關入口（544085）：  x in [0.0, 1.45], z in [3.10, 5.80]
    #     - 廚房＋客廳（544086）：x in [1.45, 6.60], z in [3.10, 5.80]
    #     - 陽台（544086）：      x in [6.60, 7.55], z in [3.30, 5.80]

    # ---------- 1. 地板 ----------
    s.add_box("apt_main_floor", 0.0, -0.06, 0.0, 6.60, 0.06, 5.80, "floor_tile_white", layer="floor")
    s.add_box("apt_balcony_floor", 6.60, -0.08, 3.30, 0.95, 0.06, 2.50, "floor_balcony", layer="floor")

    # ---------- 2. 外牆與隔間牆 ----------
    # 北外牆 (z = 0, 含次臥窗 x: 0.45~1.95, 主臥窗 x: 3.95~5.25)
    s.add_box("b_wall_n_1", -T, 0.0, -T, 0.45 + T, H, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_win1_b", 0.45, 0.0, -T, 1.50, 0.88, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_win1_t", 0.45, 2.30, -T, 1.50, H - 2.30, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_mid", 1.95, 0.0, -T, 2.00, H, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_win2_b", 3.95, 0.0, -T, 1.30, 0.92, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_win2_t", 3.95, 2.32, -T, 1.30, H - 2.32, T, "wall_cream", layer="wall")
    s.add_box("b_wall_n_right", 5.25, 0.0, -T, 1.35 + T, H, T, "wall_cream", layer="wall")

    # 西外牆 (x = 0)
    s.add_box("b_wall_west", -T, 0.0, 0.0, T, H, 5.80, "wall_cream", layer="wall")

    # 南外牆 (z = 5.80, 含玄關大門洞 x: 0.22~1.18)
    s.add_box("b_wall_s_left", -T, 0.0, 5.80, 0.22 + T, H, T, "wall_cream", layer="wall")
    s.add_box("b_wall_s_door_t", 0.22, 2.12, 5.80, 0.96, H - 2.12, T, "wall_cream", layer="wall")
    s.add_box("b_wall_s_main", 1.18, 0.0, 5.80, 5.42 + T, H, T, "wall_cream", layer="wall")

    # 東外牆 (x = 6.60, 北段實牆 z: 0~3.35, 南段大面陽台落地窗 z: 3.35~5.60)
    s.add_box("b_wall_e_north", 6.60, 0.0, 0.0, T, H, 3.35, "wall_cream", layer="wall")
    s.add_box("b_wall_e_slider_t", 6.60, 2.28, 3.35, T, H - 2.28, 2.25, "wall_cream", layer="wall")
    s.add_box("b_wall_e_south", 6.60, 0.0, 5.60, T, H, 0.20, "wall_cream", layer="wall")

    # 內部隔間牆
    # 1) 玄關右側橫紋木牆 (x = 1.45, z: 3.80~5.80，544085 實景)
    s.add_box("entry_wood_wall", 1.45, 0.0, 3.80, 0.22, H, 2.00, "wall_wood_h", layer="wall")
    # 木牆上的百葉小門（高處）
    s.add_box("entry_louver_door", 1.43, 1.65, 5.05, 0.03, 0.72, 0.45, "wood_oak", layer="fixture")
    # 玄關轉折對講機白牆 (z = 3.80, x: 1.67~2.45)
    s.add_box("intercom_wall", 1.67, 0.0, 3.80, 0.85, H, T, "wall_white", layer="wall")
    # 白色對講機與三開關
    s.add_box("intercom_unit", 2.18, 1.38, 3.92, 0.11, 0.24, 0.05, "wall_cream", layer="fixture")
    s.add_box("light_switch_3", 1.98, 1.32, 3.92, 0.12, 0.07, 0.02, "white_appliance", layer="fixture")

    # 2) 次臥（空房）與走廊隔間牆 (x = 2.45, z: 0.0~3.10，留門洞 z: 2.05~2.90)
    s.add_box("room1_wall_e_n", 2.45, 0.0, 0.0, T, H, 2.05, "wall_cream", layer="wall")
    s.add_box("room1_wall_e_t", 2.45, 2.10, 2.05, T, H - 2.10, 0.85, "wall_cream", layer="wall")
    s.add_box("room1_wall_e_s", 2.45, 0.0, 2.90, T, H, 0.20, "wall_cream", layer="wall")
    # 次臥南牆 (z = 3.10, x: 0.0~2.57)
    s.add_box("room1_wall_s", 0.0, 0.0, 3.10, 2.57, H, T, "wall_cream", layer="wall")

    # 3) 廚房背牆／主臥南隔間牆 (z = 3.10, x: 3.65~6.60)
    # 讓走廊 (x: 2.57~3.65) 直通北側主臥區，完美呈現 544084 走廊盡頭見系統衣櫃的視角！
    s.add_box("kitchen_back_wall", 3.65, 0.0, 3.10, 2.95, H, T, "wall_cream", layer="wall")

    # 深咖啡色踢腳板（重現 544084 / 544087 / 544088 特色）
    s.add_box("bb_r1_n", 0.0, 0.0, 0.0, 2.45, 0.10, 0.02, "baseboard_dark", layer="wall")
    s.add_box("bb_r1_w", 0.0, 0.0, 0.0, 0.02, 0.10, 3.10, "baseboard_dark", layer="wall")
    s.add_box("bb_r1_e", 2.43, 0.0, 0.0, 0.02, 0.10, 2.05, "baseboard_dark", layer="wall")
    s.add_box("bb_corr_w", 2.57, 0.0, 0.0, 0.02, 0.10, 2.05, "baseboard_dark", layer="wall")
    s.add_box("bb_master_n", 3.65, 0.0, 0.0, 2.95, 0.10, 0.02, "baseboard_dark", layer="wall")

    # ---------- 3. 天花板與嵌燈 ----------
    s.add_box("apt_ceiling", 0.0, H, 0.0, 6.60, 0.08, 5.80, "ceiling_white", layer="ceiling")
    for lx, lz in [(3.10, 1.0), (3.10, 2.5), (1.2, 1.5), (5.0, 1.6), (4.8, 4.5), (2.8, 4.8)]:
        s.add_cylinder(f"apt_led_{lx}_{lz}", lx, H - 0.02, lz, 0.08, 0.03, "led_light", layer="ceiling")

    # ---------- 4. 玄關大門（米白鑲金線） ----------
    s.add_box("main_entry_door", 0.22, 0.0, 5.79, 0.96, 2.12, 0.06, "door_cream", layer="fixture")
    s.add_box("door_gold_line_1", 0.42, 0.02, 5.78, 0.02, 2.08, 0.015, "gold_trim", layer="fixture")
    s.add_box("door_gold_line_2", 0.62, 0.02, 5.78, 0.02, 2.08, 0.015, "gold_trim", layer="fixture")
    s.add_box("door_lock_set", 0.30, 0.95, 5.74, 0.10, 0.05, 0.06, "gold_trim", layer="fixture")

    # 次臥房門（半開狀態）
    s.add_box("room1_door", 2.47, 0.0, 2.05, 0.04, 2.10, 0.82, "door_cream", layer="fixture", ry=0.45)

    # ---------- 5. 次臥／空房細節（544087 實景） ----------
    # 雙層白鋁窗 + 木頭窗台 + 粉藍花紋窗簾
    s.add_box("r1_win_sill", 0.40, 0.86, 0.0, 1.60, 0.04, 0.24, "wood_oak", layer="window")
    s.add_box("r1_win_frame_b", 0.45, 0.88, -0.06, 1.50, 0.05, 0.08, "window_frame", layer="window")
    s.add_box("r1_win_frame_t", 0.45, 2.25, -0.06, 1.50, 0.05, 0.08, "window_frame", layer="window")
    s.add_box("r1_win_frame_m", 0.45, 1.88, -0.06, 1.50, 0.04, 0.08, "window_frame", layer="window")
    s.add_box("r1_win_glass", 0.48, 0.92, -0.03, 1.44, 1.34, 0.02, "glass_clear", layer="window")
    s.add_box("r1_curtain_l", 0.35, 0.80, 0.04, 0.28, 1.55, 0.08, "curtain_floral_blue", layer="furniture")
    s.add_box("r1_curtain_r", 1.78, 0.80, 0.04, 0.28, 1.55, 0.08, "curtain_floral_blue", layer="furniture")

    # ---------- 6. 主臥室：L 型頂天系統衣櫃＋轉角書桌＋霧面窗（544084 & 544088 實景） ----------
    # 霧面玻璃窗 + 淺紫灰窗簾 (x: 3.95~5.25)
    s.add_box("r2_win_frame_b", 3.95, 0.92, -0.06, 1.30, 0.05, 0.08, "window_frame", layer="window")
    s.add_box("r2_win_frame_t", 3.95, 2.27, -0.06, 1.30, 0.05, 0.08, "window_frame", layer="window")
    s.add_box("r2_win_glass", 3.98, 0.96, -0.03, 1.24, 1.32, 0.02, "glass_frosted", layer="window")
    s.add_box("r2_curtain_l", 3.82, 0.72, 0.04, 0.26, 1.68, 0.08, "curtain_lavender", layer="furniture")
    s.add_box("r2_curtain_r", 5.12, 0.72, 0.04, 0.26, 1.68, 0.08, "curtain_lavender", layer="furniture")

    # 轉角書桌／化妝桌（窗左側 x: 3.15~3.85, z: 0.0~0.55）
    s.add_box("corner_desk_top", 3.18, 0.74, 0.02, 0.70, 0.06, 0.48, "cabinet_wood_gray", layer="furniture")
    s.add_box("corner_desk_leg", 3.18, 0.0, 0.02, 0.05, 0.74, 0.48, "cabinet_wood_gray", layer="furniture")

    # L 型頂天灰木紋系統衣櫃（窗右側沿北牆與東牆，並與走廊盡頭對齊）
    # 北段高身衣櫃 (x: 5.38~6.60, z: 0.0~0.60, 高 2.68)
    s.add_box("wardrobe_north", 5.38, 0.0, 0.0, 1.22, 2.68, 0.60, "cabinet_wood_gray", layer="fixture")
    # 東段高身衣櫃 (x: 6.00~6.60, z: 0.60~2.15, 高 2.68)
    s.add_box("wardrobe_east", 6.00, 0.0, 0.60, 0.60, 2.68, 1.55, "cabinet_wood_gray", layer="fixture")
    # 走廊盡頭視覺衣櫃（對應 544084 走廊盡頭左轉見衣櫃的立體感：於北牆 x: 2.58~3.15 處加設走廊端收納櫃或衣櫃）
    s.add_box("wardrobe_corridor_end", 2.58, 0.0, 0.0, 0.60, 2.68, 0.56, "cabinet_wood_gray", layer="fixture")
    # 衣櫃金屬長把手
    for wx in [5.86, 5.96]:
        s.add_box(f"wardrobe_h_n_{wx}", wx, 1.15, 0.60, 0.02, 0.16, 0.03, "chrome", layer="fixture")
    for wz in [1.18, 1.28]:
        s.add_box(f"wardrobe_h_e_{wz}", 5.98, 1.15, wz, 0.03, 0.16, 0.02, "chrome", layer="fixture")
    # 走廊上方冷氣
    s.add_box("apt_ac_unit", 3.55, 2.28, 0.85, 0.24, 0.28, 0.86, "white_appliance", layer="fixture")

    # ---------- 7. 開放式廚房（雙口瓦斯爐，544086 實景，沿 z = 3.22 北牆擺放） ----------
    # 下櫃 (x: 3.72~5.82, z: 3.22~3.82)
    s.add_box("b_kit_lower", 3.72, 0.0, 3.22, 2.10, 0.85, 0.60, "cabinet_taupe", layer="fixture")
    s.add_box("b_kit_counter", 3.72, 0.85, 3.22, 2.10, 0.04, 0.62, "steel", layer="fixture")
    # 水槽 (左側)
    s.add_box("b_kit_sink", 3.86, 0.86, 3.32, 0.52, 0.04, 0.40, "dark_plastic", layer="fixture")
    # 雙口瓦斯爐 (右側)
    s.add_box("b_gas_stove_base", 4.92, 0.89, 3.32, 0.72, 0.03, 0.42, "steel", layer="fixture")
    s.add_cylinder("b_burner_l", 5.12, 0.92, 3.52, 0.10, 0.035, "dark_plastic", layer="fixture")
    s.add_cylinder("b_burner_r", 5.44, 0.92, 3.52, 0.10, 0.035, "dark_plastic", layer="fixture")
    # 上吊櫃 + 烘碗機 + 抽油煙機
    s.add_box("b_kit_backsplash", 3.72, 0.89, 3.23, 2.10, 0.72, 0.02, "glass_backsplash", layer="fixture")
    s.add_box("b_dish_dryer", 3.72, 1.62, 3.22, 0.78, 0.44, 0.34, "white_appliance", layer="fixture")
    s.add_box("b_upper_cab", 4.50, 1.72, 3.22, 1.32, 0.68, 0.34, "cabinet_taupe", layer="fixture")
    s.add_box("b_range_hood", 4.88, 1.60, 3.22, 0.80, 0.12, 0.44, "steel", layer="fixture")
    # 廚房右側同色高身儲藏櫃 (x: 5.82~6.52)
    s.add_box("b_tall_cabinet", 5.82, 0.0, 3.22, 0.70, 2.40, 0.58, "cabinet_taupe", layer="fixture")

    # ---------- 8. 客廳家具（米灰沙發、木紋茶几、小推車，544086 實景） ----------
    # 米灰色布沙發（靠南牆 x: 4.10~5.95, z: 4.95~5.75）
    s.add_box("sofa_base", 4.10, 0.0, 4.95, 1.85, 0.42, 0.80, "sofa_beige", layer="furniture")
    s.add_box("sofa_back", 4.10, 0.42, 5.55, 1.85, 0.44, 0.20, "sofa_beige", layer="furniture")
    s.add_box("sofa_arm_l", 4.10, 0.42, 4.95, 0.18, 0.24, 0.80, "sofa_beige", layer="furniture")
    s.add_box("sofa_arm_r", 5.77, 0.42, 4.95, 0.18, 0.24, 0.80, "sofa_beige", layer="furniture")
    # 原木色矮茶几（沙發前方）
    s.add_box("coffee_table_top", 4.55, 0.40, 4.25, 0.92, 0.04, 0.52, "wood_oak", layer="furniture")
    for tx in [4.60, 5.40]:
        for tz in [4.30, 4.70]:
            s.add_box(f"ct_leg_{tx}_{tz}", tx, 0.0, tz, 0.04, 0.40, 0.04, "wood_oak", layer="furniture")
    # 白色小推車（玄關轉角旁）
    s.add_box("rolling_cart", 2.65, 0.0, 4.30, 0.42, 0.75, 0.30, "white_appliance", layer="furniture")

    # ---------- 9. 陽台落地窗＋粉碎花窗簾＋白鐵窗陽台（544086 實景） ----------
    s.add_box("balcony_door_frame_t", 6.60, 2.23, 3.35, 0.10, 0.05, 2.25, "window_frame", layer="window")
    s.add_box("balcony_door_frame_m", 6.60, 0.0, 4.45, 0.08, 2.25, 0.06, "window_frame", layer="window")
    s.add_box("balcony_glass_n", 6.63, 0.05, 3.38, 0.02, 2.18, 1.07, "glass_clear", layer="window")
    s.add_box("balcony_glass_s", 6.63, 0.05, 4.51, 0.02, 2.18, 1.07, "glass_frosted", layer="window")
    # 粉碎花落地窗簾
    s.add_box("balcony_curtain_n", 6.46, 0.05, 3.32, 0.10, 2.25, 0.34, "curtain_floral_pink", layer="furniture")
    s.add_box("balcony_curtain_s", 6.46, 0.05, 5.32, 0.10, 2.25, 0.34, "curtain_floral_pink", layer="furniture")

    # 陽台矮牆與白鐵窗格柵
    s.add_box("balcony_low_wall_e", 7.45, 0.0, 3.30, 0.10, 1.05, 2.50, "wall_tile_white", layer="wall")
    s.add_box("balcony_wall_n", 6.60, 0.0, 3.30, 0.95, 2.40, 0.10, "wall_tile_white", layer="wall")
    s.add_box("balcony_wall_s", 6.60, 0.0, 5.70, 0.95, 2.40, 0.10, "wall_tile_white", layer="wall")
    for i in range(8):
        bz = 3.45 + i * 0.30
        s.add_box(f"bal_grille_v_{i}", 7.48, 1.05, bz, 0.03, 1.35, 0.03, "iron_grille", layer="window")
    for j in range(3):
        by = 1.35 + j * 0.42
        s.add_box(f"bal_grille_h_{j}", 7.48, by, 3.35, 0.03, 0.03, 2.38, "iron_grille", layer="window")
    # 陽台黑色置物層架
    s.add_box("balcony_rack", 6.85, 0.0, 3.45, 0.42, 1.15, 0.35, "dark_plastic", layer="furniture")

    # ---------- 10. 空間標註與預設視角 ----------
    s.add_annotation("玄關大門與木紋牆", 0.95, 1.35, 5.10, "米白雙金線大門・橫紋木質收納牆・對講機")
    s.add_annotation("雙口瓦斯爐廚房", 4.85, 1.35, 3.55, "奶茶色廚具・雙口瓦斯爐・烘碗機・高身儲藏櫃")
    s.add_annotation("客廳與陽台落地窗", 5.60, 1.15, 4.75, "米灰沙發・原木茶几・粉碎花窗簾・外推鐵窗陽台")
    s.add_annotation("次臥／空房", 1.25, 1.15, 1.55, "深咖啡踢腳板・木窗台雙層窗・粉藍花紋窗簾")
    s.add_annotation("主臥與 L 型系統衣櫃", 5.20, 1.45, 1.35, "灰木紋頂天 L 型衣櫃・轉角書桌・霧面玻璃窗")

    s.add_camera("全景鳥瞰", [9.2, 6.8, 9.5], [3.4, 0.8, 2.9])
    s.add_camera("走廊望衣櫃（544084 還原）", [3.10, 1.48, 3.65], [3.10, 1.35, 0.25])
    s.add_camera("客廳廚房陽台（544086 還原）", [3.30, 1.45, 5.25], [6.20, 1.10, 4.10])
    s.add_camera("玄關大門（544085 還原）", [1.05, 1.45, 3.55], [0.85, 1.25, 5.75])
    s.add_camera("主臥衣櫃與書桌（544088 還原）", [4.25, 1.45, 2.75], [5.10, 1.25, 0.25])
    s.add_camera("次臥空房（544087 還原）", [2.15, 1.45, 2.65], [0.85, 1.15, 0.20])
    s.add_camera("垂直平面俯視", [3.5, 11.8, 3.1], [3.5, 0.0, 2.9])

    return s


# ============================================================
# 主程式：輸出 GLB、OBJ/MTL 與 scene_data.js
# ============================================================

def main():
    out_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out_dir, exist_ok=True)

    unit_a = build_unit_a_studio()
    unit_b = build_unit_b_apartment()

    for sc in [unit_a, unit_b]:
        glb_path = os.path.join(out_dir, f"{sc.unit_id}.glb")
        obj_path = os.path.join(out_dir, f"{sc.unit_id}.obj")
        export_glb(sc, glb_path)
        export_obj(sc, obj_path)
        print(
            f"[OK] {sc.unit_id}: "
            f"GLB={os.path.getsize(glb_path):,} bytes, "
            f"OBJ={os.path.getsize(obj_path):,} bytes, "
            f"items={len(sc.items)}"
        )

    # 輸出給互動式網頁直接引用的 scene_data.js
    payload = {
        "materials": {k: v.to_dict() for k, v in MATERIALS.items()},
        "units": {
            unit_a.unit_id: {
                "id": unit_a.unit_id,
                "title": unit_a.title,
                "subtitle": unit_a.subtitle,
                "items": unit_a.items,
                "annotations": unit_a.annotations,
                "cameras": unit_a.cameras,
            },
            unit_b.unit_id: {
                "id": unit_b.unit_id,
                "title": unit_b.title,
                "subtitle": unit_b.subtitle,
                "items": unit_b.items,
                "annotations": unit_b.annotations,
                "cameras": unit_b.cameras,
            },
        },
    }
    js_path = os.path.join(out_dir, "scene_data.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by generate_3d_models.py\n")
        f.write("window.WUHUA_3D_DATA = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    print(f"[OK] scene_data.js: {os.path.getsize(js_path):,} bytes")


if __name__ == "__main__":
    main()
