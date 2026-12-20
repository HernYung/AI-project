"""시험용 SF 기계 부품을 만들어 FBX로 내보낸다.

실행 (Blender 5.3 기준, 화면 없이):
    blender -b --factory-startup -P tools/blender/make_mechanisms.py -- --out game/Assets/Models/Mechanisms

만드는 부품 (단위 m). 부품마다 FBX 하나이고, 원점이 곧 회전축(피벗)이다.
- gear_t10, gear_t12, gear_t24, gear_t32
  - 평기어. 모듈 0.02이므로 피치 반지름 = 0.01 x 잇수, 두께 0.06
  - 회전축은 Blender Z(Unity에서는 Y). 0번 이는 +X 방향
- hatch_door
  - 1.6 x 1.4 패널과 보강 리브
  - 원점이 경첩선(위쪽 가장자리 중앙). 패널은 Blender -Y 쪽으로 내려간다
- lever_base: 레버 받침. 원점은 레버 회전축
- lever_handle: 레버 손잡이. 원점이 회전축이고 +Z(Unity +Y)로 뻗는다

맞물림 규칙: 두 기어의 중심 거리 = 피치 반지름의 합. 위상은 Unity의 Gear 컴포넌트가 자동으로 맞춘다.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import bpy  # bpy를 먼저 불러와야 bmesh가 생긴다(독립 bpy 모듈 환경)
import bmesh
from mathutils import Matrix, Vector

MODULE = 0.02  # 모듈(m): 피치 지름 / 잇수
GEAR_THICKNESS = 0.06
GEARS = (10, 12, 24, 32)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="game/Assets/Models/Mechanisms")
    return parser.parse_args(argv)


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def new_object(name: str, bm: bmesh.types.BMesh) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_box(bm: bmesh.types.BMesh, center, size) -> None:
    """bm에 축 정렬 상자를 더한다. center와 size는 (x, y, z)."""
    m = Matrix.Translation(Vector(center)) @ Matrix.Diagonal(Vector((*size, 1.0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def add_cylinder(bm: bmesh.types.BMesh, center, radius, depth, segments=24, axis="Z") -> None:
    rot = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    m = Matrix.Translation(Vector(center)) @ rot
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=depth, matrix=m)


def gear_outline(teeth: int) -> list[tuple[float, float]]:
    """이 외곽선 (반시계). 이 하나당 점 4개, 0번 이의 중심이 +X."""
    pitch_r = MODULE * teeth / 2
    tip_r = pitch_r + MODULE
    root_r = pitch_r - 1.25 * MODULE
    p = 2 * math.pi / teeth
    pts = []
    for i in range(teeth):
        c = i * p
        for da, r in ((-0.28, root_r), (-0.13, tip_r), (0.13, tip_r), (0.28, root_r)):
            a = c + da * p
            pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def make_gear(teeth: int) -> bpy.types.Object:
    outer = gear_outline(teeth)
    pitch_r = MODULE * teeth / 2
    bore_r = min(0.025, pitch_r * 0.3)
    n = len(outer)
    h = GEAR_THICKNESS / 2
    bm = bmesh.new()
    # 바깥 외곽과 같은 각도에 축 구멍 점을 두어 링을 사각형으로 잇는다.
    inner = [(bore_r * math.cos(math.atan2(y, x)), bore_r * math.sin(math.atan2(y, x))) for x, y in outer]
    ot = [bm.verts.new((x, y, h)) for x, y in outer]
    ob = [bm.verts.new((x, y, -h)) for x, y in outer]
    it = [bm.verts.new((x, y, h)) for x, y in inner]
    ib = [bm.verts.new((x, y, -h)) for x, y in inner]
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((ot[k], ot[j], it[j], it[k]))      # 윗면
        bm.faces.new((ob[k], ib[k], ib[j], ob[j]))      # 아랫면
        bm.faces.new((ob[k], ob[j], ot[j], ot[k]))      # 바깥 옆면(이)
        bm.faces.new((ib[k], it[k], it[j], ib[j]))      # 축 구멍 벽
    # 큰 기어에는 허브 링을 덧대어 기계 느낌을 낸다(축 구멍은 막지 않는다).
    if teeth >= 24:
        hub_outer = bore_r * 2.2
        hub_h = GEAR_THICKNESS * 0.8
        segs = 32
        rings = []
        for z in (h, h + hub_h * 0.4):
            rings.append(([bm.verts.new((hub_outer * math.cos(2 * math.pi * s / segs), hub_outer * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)],
                          [bm.verts.new((bore_r * 1.05 * math.cos(2 * math.pi * s / segs), bore_r * 1.05 * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)]))
        (o0, i0), (o1, i1) = rings
        for s in range(segs):
            t = (s + 1) % segs
            bm.faces.new((o1[s], o1[t], i1[t], i1[s]))
            bm.faces.new((o0[s], o0[t], o1[t], o1[s]))
            bm.faces.new((i0[s], i1[s], i1[t], i0[t]))
            bm.faces.new((o0[s], i0[s], i0[t], o0[t]))
    return new_object(f"gear_t{teeth}", bm)


def make_hatch_door() -> bpy.types.Object:
    w, hgt, t = 1.6, 1.4, 0.06
    bm = bmesh.new()
    add_box(bm, (0, -hgt / 2, 0), (w, hgt, t))
    # 보강 리브: 가로 2줄, 세로 2줄 (바깥쪽 -Z 면에 돌출, Unity에서 플레이어 쪽)
    for y in (-0.35, -1.05):
        add_box(bm, (0, y, -t / 2 - 0.02), (w * 0.9, 0.08, 0.04))
    for x in (-0.55, 0.55):
        add_box(bm, (x, -hgt / 2, -t / 2 - 0.02), (0.08, hgt * 0.9, 0.04))
    # 경첩 통 3개
    for x in (-0.6, 0.0, 0.6):
        add_cylinder(bm, (x, 0, 0), 0.045, 0.22, segments=16, axis="X")
    # 손잡이
    add_box(bm, (0, -hgt + 0.12, -t / 2 - 0.05), (0.3, 0.05, 0.06))
    return new_object("hatch_door", bm)


def make_lever_base() -> bpy.types.Object:
    bm = bmesh.new()
    add_box(bm, (0, 0, -0.12), (0.26, 0.34, 0.12))     # 받침판
    add_box(bm, (-0.1, 0, -0.02), (0.04, 0.16, 0.16))  # 좌측 귀
    add_box(bm, (0.1, 0, -0.02), (0.04, 0.16, 0.16))   # 우측 귀
    add_cylinder(bm, (0, 0, 0), 0.025, 0.26, segments=16, axis="X")  # 회전축 핀
    return new_object("lever_base", bm)


def make_lever_handle() -> bpy.types.Object:
    bm = bmesh.new()
    add_box(bm, (0, 0, 0), (0.12, 0.06, 0.06))            # 축 블록
    add_cylinder(bm, (0, 0, 0.25), 0.018, 0.5, segments=12)  # 자루
    add_cylinder(bm, (0, 0, 0.53), 0.04, 0.1, segments=16)   # 손잡이
    return new_object("lever_handle", bm)


def export_fbx(obj: bpy.types.Object, out_dir: str) -> str:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(out_dir, f"{obj.name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=True,  # Unity에서 회전 (-90,0,0) 없이 들어오게 한다
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
    )
    return path


def main() -> None:
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)
    reset_scene()
    objects = [make_gear(n) for n in GEARS] + [make_hatch_door(), make_lever_base(), make_lever_handle()]
    for obj in objects:
        path = export_fbx(obj, out_dir)
        dims = obj.dimensions
        print(f"[make_mechanisms] {os.path.basename(path)}  verts={len(obj.data.vertices)}  size=({dims.x:.3f}, {dims.y:.3f}, {dims.z:.3f})")
    print(f"[make_mechanisms] 완료: {len(objects)}개 -> {out_dir}")


if __name__ == "__main__":
    main()
