"""SF 기계 시험 구역 부품을 만들고, 사용감(때, 녹, 벗겨진 도장)을 텍스처로 구워 FBX로 내보낸다.

실행 (Blender 5.3 기준, 화면 없이):
    blender -b --factory-startup -P tools/blender/make_mechanisms.py -- --out game/Assets/Models/Mechanisms
선택 인자:
    --only machine_housing,hatch_door   일부 부품만 만든다
    --tex-scale 0.5                     텍스처 크기 배율(빠른 시험용)
    --no-bake                           굽지 않고 FBX만 내보낸다(재질 슬롯 이름 유지)

부품마다 FBX 하나와 텍스처 세트(Textures/<부품>_BaseColor·MetallicSmoothness·Normal[·Emission].png)를 만든다.
원점이 곧 피벗(회전축 또는 설치 기준점)이다. 단위는 m이다.
| 부품 | 원점(피벗) | 비고 |
|---|---|---|
| gear_t10/12/24/32 | 기어 중심 | 인벌류트 치형, 모듈 0.02, 축은 Blender Z |
| hatch_door | 경첩선 중앙 | 1.6 x 1.4, Blender -Z로 매달림, 앞면은 Blender +Y |
| strut_body / strut_rod | 장착 눈(eye) 중심 | 유압 피스톤 몸통과 막대, Blender +Z로 뻗음 |
| lever_base | 레버 회전축 | 받침 바닥이 원점 아래 0.18 |
| lever_handle | 레버 회전축 | Blender +Z로 뻗음 |
| machine_housing | 앞면 바닥 중앙 | 2.4 x 2.2 x 1.2, 앞면 개구부 1.6 x 1.4 (z 0.4~1.8), 몸통은 Blender -Y로 |
| control_console | 앞면 바닥 중앙 | 0.7 x 0.5, 레버 데크 높이 1.0, 몸통은 Blender -Y로 |
| bay_floor | 시험 구역 원점 | 콘크리트 바닥판, 안전선, 바닥 케이블. 윗면 z 0.03 |

아트 방향(brain ART-0003): 깔끔한 SF가 아니라 오래 굴린 공업 기계. 두꺼운 장갑, 노출 배관과 케이블,
모서리 도장 벗겨짐, 틈새의 기름때와 녹, 흘러내린 얼룩. 발광 부품(네온, 화면)으로 사이버펑크 색을 더한다.

텍스처 굽기 순서(부품마다):
1. 베벨을 적용하고 UV를 자동으로 편다(Smart UV Project).
2. 마스크 굽기: 틈새(AO)와 모서리(Bevel 노드)를 R, G 채널에 굽는다. 광선 추적이 필요한 유일한 단계다.
3. 마스크를 바탕으로 절차적 사용감 셰이더의 색, 거칠기, 금속성, 발광, 노멀을 각각 굽는다.
4. 금속성(R)과 부드러움(A = 1 - 거칠기)을 Unity URP용 한 장으로 합친다.
발광 텍스처는 실제 세기를 EMISSION_SCALE로 나눠 저장한다. Unity 머티리얼은 발광색을 흰색 x EMISSION_SCALE로 둔다.

기어 맞물림 규칙: 중심 거리 = 피치 반지름의 합(0.01 x 잇수). 잇수는 짝수만 쓴다.
Unity로 가져오면 X축이 뒤집히는데, 짝수 잇수면 이 배치가 대칭이라 위상이 그대로 맞는다.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time

import bpy  # bpy를 먼저 불러와야 bmesh가 생긴다(독립 bpy 모듈 환경)
import bmesh
import numpy as np
from mathutils import Matrix, Vector

MODULE = 0.02
PRESSURE_ANGLE = math.radians(20)
GEAR_THICKNESS = 0.06
GEARS = (10, 12, 24, 32)
EMISSION_SCALE = 8.0

# 이름: 기본색, 금속성, 거칠기, 종류, 사용감(도장 벗겨짐·흠집 정도), 녹, 발광 (R, G, B, 세기)
# 종류: paint(도장), metal(맨 금속), rubber, decal(도장 글씨), concrete, emit(발광 부품), screen(화면)
MATERIALS = {
    "Hull":            dict(color=(0.085, 0.088, 0.092), metal=0.4, rough=0.5, kind="paint", wear=1.0, rust=1.0),
    "HullLight":       dict(color=(0.29, 0.272, 0.205), metal=0.1, rough=0.55, kind="paint", wear=1.2, rust=0.8),
    "AccentOrange":    dict(color=(0.56, 0.3, 0.04), metal=0.05, rough=0.5, kind="paint", wear=1.15, rust=0.9),
    "HazardYellow":    dict(color=(0.75, 0.52, 0.03), metal=0.05, rough=0.55, kind="paint", wear=1.35, rust=0.9),
    "HazardBlack":     dict(color=(0.022, 0.022, 0.024), metal=0.05, rough=0.6, kind="paint", wear=1.35, rust=0.9),
    "BareMetal":       dict(color=(0.5, 0.5, 0.52), metal=1.0, rough=0.34, kind="metal", wear=1.0, rust=0.35),
    "DarkMetal":       dict(color=(0.07, 0.072, 0.078), metal=0.85, rough=0.45, kind="metal", wear=1.0, rust=0.7),
    "Brass":           dict(color=(0.62, 0.44, 0.19), metal=1.0, rough=0.36, kind="metal", wear=1.0, rust=0.0),
    "Rubber":          dict(color=(0.018, 0.018, 0.02), metal=0.0, rough=0.8, kind="rubber", wear=1.0, rust=0.0),
    "Decal":           dict(color=(0.5, 0.48, 0.43), metal=0.0, rough=0.6, kind="decal", wear=1.0, rust=0.0),
    "DecalRed":        dict(color=(0.45, 0.04, 0.03), metal=0.0, rough=0.6, kind="decal", wear=1.0, rust=0.0),
    "Concrete":        dict(color=(0.3, 0.295, 0.285), metal=0.0, rough=0.85, kind="concrete", wear=1.0, rust=0.0),
    "EmissiveCyan":    dict(color=(0.02, 0.05, 0.06), metal=0.0, rough=0.3, kind="emit", wear=0.5, rust=0.0, emit=(0.2, 0.85, 1.0, 6.0)),
    "EmissiveMagenta": dict(color=(0.06, 0.01, 0.04), metal=0.0, rough=0.3, kind="emit", wear=0.5, rust=0.0, emit=(1.0, 0.08, 0.55, 7.0)),
    "EmissiveAmber":   dict(color=(0.08, 0.04, 0.01), metal=0.0, rough=0.3, kind="emit", wear=0.5, rust=0.0, emit=(1.0, 0.3, 0.02, 3.0)),  # 너무 세면 톤매핑에서 연노랑으로 바랜다
    "Screen":          dict(color=(0.01, 0.015, 0.02), metal=0.0, rough=0.15, kind="screen", wear=0.3, rust=0.0, emit=(0.1, 0.6, 0.75, 2.2)),
}

# 굽기 해상도(한 변 픽셀). 부품 크기에 맞춘다.
TEXTURE_SIZE = {
    "machine_housing": 2048, "hatch_door": 2048, "bay_floor": 2048, "control_console": 1024,
    "gear_t32": 1024, "gear_t24": 1024, "gear_t12": 512, "gear_t10": 512,
    "strut_body": 512, "strut_rod": 256, "lever_base": 512, "lever_handle": 512,
}


# ───────────────────────── 기본 도우미 ─────────────────────────

def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="game/Assets/Models/Mechanisms")
    parser.add_argument("--only", default="")
    parser.add_argument("--tex-scale", type=float, default=1.0)
    parser.add_argument("--no-bake", action="store_true")
    return parser.parse_args(argv)


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    WEAR.clear()
    for name, spec in MATERIALS.items():
        build_wear_material(name, spec)


# ───────────────────────── 사용감 셰이더 ─────────────────────────

class Graph:
    """셰이더 노드를 짧게 잇기 위한 도우미. 인자는 소켓이거나 상수다."""

    def __init__(self, mat: bpy.types.Material):
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.L = self.nt.links

    def new(self, kind: str, **props):
        n = self.N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def set(self, inp, v) -> None:
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, inp)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and inp.type == "RGBA":
            inp.default_value = (*v, 1.0)
        else:
            inp.default_value = v

    def math(self, op, a, b=0.0, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b, clamp=False):
        return self.math("ADD", a, b, clamp)

    def mul(self, a, b, clamp=False):
        return self.math("MULTIPLY", a, b, clamp)

    def sub(self, a, b, clamp=False):
        return self.math("SUBTRACT", a, b, clamp)

    def inv(self, a):
        return self.math("SUBTRACT", 1.0, a, True)

    def mr(self, x, a, b, c=0.0, d=1.0):
        """x를 [a, b]에서 [c, d]로 옮긴다(잘라냄)."""
        n = self.new("ShaderNodeMapRange", clamp=True)
        self.set(n.inputs["Value"], x)
        self.set(n.inputs["From Min"], a)
        self.set(n.inputs["From Max"], b)
        self.set(n.inputs["To Min"], c)
        self.set(n.inputs["To Max"], d)
        return n.outputs[0]

    def mixc(self, fac, a, b):
        n = self.new("ShaderNodeMix", data_type="RGBA", clamp_factor=True)
        self.set(n.inputs[0], fac)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.new("ShaderNodeMix", data_type="FLOAT", clamp_factor=True)
        self.set(n.inputs[0], fac)
        self.set(n.inputs[2], a)
        self.set(n.inputs[3], b)
        return n.outputs[0]

    def noise(self, vec, scale, detail=6.0, rough=0.6, distortion=0.0):
        n = self.new("ShaderNodeTexNoise")
        self.set(n.inputs["Vector"], vec)
        self.set(n.inputs["Scale"], scale)
        self.set(n.inputs["Detail"], detail)
        self.set(n.inputs["Roughness"], rough)
        self.set(n.inputs["Distortion"], distortion)
        return n.outputs[0]

    def mapping(self, vec, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0)):
        n = self.new("ShaderNodeMapping")
        self.set(n.inputs["Vector"], vec)
        n.inputs["Location"].default_value = loc
        n.inputs["Rotation"].default_value = rot
        n.inputs["Scale"].default_value = scale
        return n.outputs[0]

    def reroute(self):
        return self.new("NodeReroute")


# 재질 이름 -> 굽기용 소켓과 노드
WEAR: dict[str, dict] = {}


def scaled(c, k):
    return tuple(min(1.0, x * k) for x in c)


def build_wear_material(name: str, spec: dict) -> bpy.types.Material:
    """절차적 사용감 재질. 마스크(틈새 grime, 모서리 edge)는 처음엔 AO/Bevel 노드에서, 마스크를 구운 뒤엔 그 이미지에서 읽는다."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    g = Graph(mat)
    g.N.clear()
    out = g.new("ShaderNodeOutputMaterial")
    bsdf = g.new("ShaderNodeBsdfPrincipled")
    emission = g.new("ShaderNodeEmission")
    g.L.new(bsdf.outputs[0], out.inputs["Surface"])

    kind = spec["kind"]
    base = spec["color"]
    wear = spec["wear"]
    rust_amt = spec["rust"]
    mat.diffuse_color = (*base, 1)

    pos = g.new("ShaderNodeTexCoord").outputs["Object"]
    geo = g.new("ShaderNodeNewGeometry")
    nz = g.new("ShaderNodeSeparateXYZ")
    g.set(nz.inputs[0], geo.outputs["Normal"])
    nz = nz.outputs["Z"]

    # 마스크 원천: 광선 추적 노드
    ao = g.new("ShaderNodeAmbientOcclusion", samples=16, only_local=True)
    ao.inputs["Distance"].default_value = 0.4
    grime_raw = g.mr(ao.outputs["AO"], 0.98, 0.5)
    bevel = g.new("ShaderNodeBevel", samples=8)
    bevel.inputs["Radius"].default_value = 0.012
    dot = g.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.set(dot.inputs[0], bevel.outputs["Normal"])
    g.set(dot.inputs[1], geo.outputs["Normal"])
    edge_bevel = g.mr(dot.outputs["Value"], 0.985, 0.8)
    # 베벨 모디파이어가 만든 굴림 면(면 모서리 속성 edge_band = 1). 크게 굴린 모서리도 정확히 잡는다.
    band = g.new("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="edge_band")
    edge_raw = g.math("MAXIMUM", edge_bevel, band.outputs["Factor"])
    mask_pack = g.new("ShaderNodeCombineColor")
    g.set(mask_pack.inputs[0], grime_raw)
    g.set(mask_pack.inputs[1], edge_raw)

    # 마스크 소비 지점(재연결 가능)
    r_grime = g.reroute()
    r_edge = g.reroute()
    g.L.new(grime_raw, r_grime.inputs[0])
    g.L.new(edge_raw, r_edge.inputs[0])
    mask_tex = g.new("ShaderNodeTexImage")
    mask_sep = g.new("ShaderNodeSeparateColor")
    g.L.new(mask_tex.outputs["Color"], mask_sep.inputs[0])
    grime = r_grime.outputs[0]
    edge = r_edge.outputs[0]

    # 바닥 가까이 쌓인 흙과 튄 자국. 오브젝트 속성 ground_z = 원점의 설치 높이(없으면 0).
    gz = g.new("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="ground_z")
    pz = g.new("ShaderNodeSeparateXYZ")
    g.set(pz.inputs[0], pos)
    world_z = g.add(pz.outputs["Z"], gz.outputs["Factor"])

    # 공통 잡음
    n_chip = g.noise(pos, 9.0, 10.0, 0.72)
    n_big = g.noise(pos, 1.8, 4.0, 0.55)
    n_fine = g.noise(pos, 55.0, 6.0, 0.6)
    n_streak = g.noise(g.mapping(pos, scale=(4.0, 4.0, 0.22)), 2.5, 3.0, 0.5)
    vertical = g.inv(g.math("ABSOLUTE", nz))
    up = g.mr(nz, 0.55, 0.95)
    convex = g.mul(edge, g.inv(g.mul(grime, 1.5)))
    streak = g.mul(g.mul(g.mr(n_streak, 0.52, 0.7), vertical), wear)
    dust = g.mul(up, g.mr(g.add(g.mul(n_big, 0.6), g.mul(n_fine, 0.4)), 0.38, 0.62))
    n_mud = g.noise(pos, 6.0, 8.0, 0.7)
    mud = g.mul(g.mr(g.add(world_z, g.mul(g.sub(n_mud, 0.5), 0.25)), 0.38, 0.0, 0.0, 0.75), wear)
    dents = g.noise(pos, 3.0, 3.0, 0.5)
    vor = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.set(vor.inputs["Vector"], g.mapping(pos, scale=(1.0, 1.0, 1.0), rot=(0.3, 0.7, 0.2)))
    vor.inputs["Scale"].default_value = 9.0
    vor2 = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.set(vor2.inputs["Vector"], g.mapping(pos, scale=(1.0, 1.0, 1.0), rot=(1.1, 0.2, 0.9)))
    vor2.inputs["Scale"].default_value = 23.0
    scratch_lines = g.math("MAXIMUM", g.mr(vor.outputs["Distance"], 0.004, 0.0), g.mul(g.mr(vor2.outputs["Distance"], 0.003, 0.0), 0.8))
    scratch = g.mul(scratch_lines, g.mul(g.mr(n_big, 0.5, 0.64), wear))
    rust_src = g.add(g.add(g.mul(grime, 0.55), g.mul(streak, 0.3)), g.add(g.mul(g.sub(n_chip, 0.5), 0.7), g.mul(g.sub(n_big, 0.5), 0.6)))
    rust = g.mul(g.mr(rust_src, 0.6, 0.78), rust_amt)

    grime_col = (0.014, 0.012, 0.01)
    dust_col = (0.3, 0.27, 0.23)
    rust_col = g.mixc(n_fine, (0.2, 0.075, 0.025), (0.09, 0.04, 0.018))
    emit_col = None
    height = g.mul(n_fine, 0.00012)

    if kind in ("paint", "decal"):
        if kind == "paint":
            chip = g.mul(g.mr(g.add(g.add(g.mul(convex, 1.05), g.mul(g.sub(n_chip, 0.5), 1.1)), g.mul(g.sub(n_big, 0.5), 0.8)), 0.44, 0.48), wear)
            under = g.mixc(n_fine, (0.46, 0.46, 0.47), (0.3, 0.3, 0.31))   # 벗겨진 밑바탕 금속
        else:  # 도장 글씨: 벗겨지면 밑의 선체색이 드러난다
            chip = g.mr(g.add(g.mul(g.sub(n_chip, 0.5), 1.2), g.mul(g.sub(n_big, 0.5), 0.8)), 0.12, 0.2)
            under = MATERIALS["Hull"]["color"]
        c = g.mixc(n_big, scaled(base, 0.68), scaled(base, 1.2))
        # 모서리를 따라 닳아 밝아진 띠(손으로 칠한 듯한 테란풍 하이라이트). 벗겨진 금속보다 넓고 부드럽다.
        c = g.mixc(g.mul(g.mr(convex, 0.1, 0.6), 0.75), c, g.mixc(0.45, scaled(base, 1.8), (0.5, 0.49, 0.46)))
        c = g.mixc(g.mul(streak, 0.8), c, (0.035, 0.028, 0.02))
        patch = g.mr(g.noise(pos, 4.5, 6.0, 0.6), 0.5, 0.7)   # 손때와 그을음 얼룩
        c = g.mixc(g.mul(g.mul(patch, wear), 0.75), c, (0.035, 0.03, 0.024))
        c = g.mixc(grime, c, grime_col)
        c = g.mixc(rust, c, rust_col)
        c = g.mixc(g.mul(dust, 0.5), c, dust_col)
        c = g.mixc(g.mul(scratch, 0.85), c, (0.5, 0.5, 0.51))
        c = g.mixc(chip, c, under)
        c = g.mixc(g.mul(mud, 0.85), c, (0.07, 0.055, 0.04))
        bare = 1.0 if kind == "paint" else MATERIALS["Hull"]["metal"]
        metal = g.mixf(chip, spec["metal"], bare)
        metal = g.mixf(g.mul(scratch, 0.7), metal, 1.0)
        metal = g.mul(metal, g.inv(g.add(rust, g.mul(grime, 0.5))))
        rough = g.add(spec["rough"], g.add(g.mul(grime, 0.25), g.add(g.mul(dust, 0.2), g.mul(g.sub(n_fine, 0.5), 0.12))))
        rough = g.add(rough, g.mul(streak, 0.1))
        rough = g.mixf(chip, rough, 0.36)
        rough = g.mixf(rust, rough, 0.88)
        rough = g.mixf(mud, rough, 0.9)
        # 도장 두께: 벗겨진 곳은 낮고(1mm 단차), 녹은 울퉁불퉁하고, 판은 군데군데 찌그러져 있다
        height = g.add(height, g.mul(g.inv(chip), 0.001))
        height = g.add(height, g.mul(dents, 0.004))
        height = g.add(height, g.mul(g.mul(rust, n_chip), 0.0004))
        height = g.sub(height, g.mul(scratch, 0.0002))
    elif kind == "metal":
        c = g.mixc(n_big, scaled(base, 0.8), scaled(base, 1.1))
        c = g.mixc(g.mul(convex, 0.85), c, scaled(base, 1.6) if base[0] > 0.2 else (0.32, 0.32, 0.33))  # 닳아 반짝이는 모서리
        c = g.mixc(g.mul(streak, 0.6), c, (0.05, 0.042, 0.03))
        c = g.mixc(g.mul(grime, 0.9), c, (0.018, 0.016, 0.013))   # 기름때
        c = g.mixc(rust, c, rust_col)
        c = g.mixc(g.mul(dust, 0.4), c, dust_col)
        c = g.mixc(g.mul(mud, 0.7), c, (0.06, 0.048, 0.035))
        metal = g.mul(spec["metal"], g.inv(g.add(g.add(rust, g.mul(dust, 0.5)), g.mul(mud, 0.8))))
        rough = g.add(spec["rough"], g.add(g.mul(g.sub(n_fine, 0.5), 0.16), g.add(g.mul(streak, 0.15), g.mul(dust, 0.3))))
        rough = g.sub(rough, g.mul(convex, 0.14))
        rough = g.mixf(g.mul(grime, 0.8), rough, 0.3)   # 기름은 번들거린다
        rough = g.mixf(rust, rough, 0.85)
        height = g.add(height, g.mul(g.mul(rust, n_chip), 0.0004))
        height = g.add(height, g.mul(dents, 0.0012))
        height = g.sub(height, g.mul(scratch, 0.00015))
    elif kind == "rubber":
        c = g.mixc(g.mul(dust, 0.6), base, dust_col)
        c = g.mixc(g.mul(n_big, 0.3), c, (0.04, 0.038, 0.035))
        metal = 0.0
        rough = g.add(spec["rough"], g.mul(dust, 0.15))
    elif kind == "concrete":
        n_agg = g.noise(pos, 140.0, 2.0, 0.5)
        c = g.mixc(n_big, scaled(base, 0.75), scaled(base, 1.15))
        c = g.mixc(g.mr(n_agg, 0.55, 0.75), c, scaled(base, 1.35))
        cracks = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        g.set(cracks.inputs["Vector"], g.mapping(pos, scale=(1.0, 1.0, 1.0)))
        cracks.inputs["Scale"].default_value = 1.3
        crack = g.mul(g.mr(cracks.outputs["Distance"], 0.006, 0.0), g.mr(n_chip, 0.45, 0.6))
        oil = g.mr(g.noise(pos, 0.7, 5.0, 0.6), 0.6, 0.7)
        oil2 = g.mr(g.noise(pos, 3.5, 4.0, 0.5), 0.66, 0.74)
        oil = g.math("MAXIMUM", oil, oil2)
        c = g.mixc(g.mul(oil, 0.85), c, (0.03, 0.028, 0.025))
        c = g.mixc(g.mul(grime, 0.8), c, grime_col)
        c = g.mixc(crack, c, (0.04, 0.038, 0.035))
        c = g.mixc(g.mul(dust, 0.3), c, dust_col)
        metal = 0.0
        rough = g.mixf(g.mul(oil, 0.9), spec["rough"], 0.22)
        rough = g.add(rough, g.mul(g.sub(n_fine, 0.5), 0.1))
        height = g.add(g.mul(n_agg, 0.0008), g.mul(crack, -0.0015))
    else:  # emit, screen: 유리나 발광체 위의 때
        c = g.mixc(g.mul(grime, 0.7), base, grime_col)
        metal = 0.0
        rough = g.add(spec["rough"], g.add(g.mul(grime, 0.4), g.mul(dust, 0.3)))
        e = spec["emit"]
        strength = e[3] / EMISSION_SCALE
        dirt = g.inv(g.add(g.mul(grime, 0.55), g.mul(dust, 0.35)))
        if kind == "screen":
            brick = g.new("ShaderNodeTexBrick")
            g.set(brick.inputs["Vector"], pos)
            brick.inputs["Scale"].default_value = 28.0
            brick.inputs["Mortar Size"].default_value = 0.08
            brick.inputs["Color1"].default_value = (0.25, 0.25, 0.25, 1)
            brick.inputs["Color2"].default_value = (1.0, 1.0, 1.0, 1)
            brick.inputs["Mortar"].default_value = (0.03, 0.03, 0.03, 1)
            brick.inputs["Bias"].default_value = 0.2
            wave = g.new("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
            g.set(wave.inputs["Vector"], pos)
            wave.inputs["Scale"].default_value = 90.0
            bw = g.new("ShaderNodeRGBToBW")
            g.set(bw.inputs[0], brick.outputs["Color"])
            pattern = g.mul(bw.outputs[0], g.add(0.75, g.mul(wave.outputs[1], 0.25)))
            dirt = g.mul(dirt, pattern)
        emit_col = g.mixc(g.mul(g.inv(dirt), 1.0), (e[0] * strength, e[1] * strength, e[2] * strength), (0.0, 0.0, 0.0))

    bump = g.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 1.0
    g.set(bump.inputs["Height"], height)
    g.set(bsdf.inputs["Base Color"], c)
    g.set(bsdf.inputs["Metallic"], metal)
    g.set(bsdf.inputs["Roughness"], rough)
    g.L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if emit_col is not None:
        g.set(bsdf.inputs["Emission Color"], emit_col)
        bsdf.inputs["Emission Strength"].default_value = EMISSION_SCALE

    target = g.new("ShaderNodeTexImage")
    target.name = "BakeTarget"
    WEAR[name] = dict(
        graph=g, out=out, bsdf=bsdf, emission=emission, target=target,
        mask=mask_pack.outputs[0], mask_tex=mask_tex, mask_sep=mask_sep, r_grime=r_grime, r_edge=r_edge,
        grime_raw=grime_raw, edge_raw=edge_raw,
        albedo=c, rough=rough, metal=metal, emit=emit_col,
    )
    return mat

# ───────────────────────── 조형 ─────────────────────────

class Part:
    """조각(bmesh + 재질)을 모아 하나의 메시 오브젝트로 만든다."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.mat_names: list[str] = []  # 면 속성 mat_id가 가리키는 재질 이름
        self.bv: float | None = None    # 지금 만드는 조각의 모서리 굴림 반지름(None이면 build의 기본값)

    def _mat_id(self, mat: str) -> int:
        if mat not in self.mat_names:
            self.mat_names.append(mat)
        return self.mat_names.index(mat)

    def _merge(self, piece: bmesh.types.BMesh, mat_ids) -> None:
        """조각 bmesh의 면마다 재질 번호와 굴림 반지름을 면 속성으로 새긴 뒤 본체에 합친다.
        bmesh는 면 메모리를 재사용해 순서가 바뀔 수 있으므로, 순서가 아니라 속성으로 재질을 기억한다."""
        lay_m = piece.faces.layers.int.get("mat_id") or piece.faces.layers.int.new("mat_id")
        lay_b = piece.faces.layers.float.get("bv_r") or piece.faces.layers.float.new("bv_r")
        bv = -1.0 if self.bv is None else self.bv
        for f, mid in zip(piece.faces, mat_ids):
            f[lay_m] = mid
            f[lay_b] = bv
        mesh = bpy.data.meshes.new("piece")
        piece.to_mesh(mesh)
        piece.free()
        self.bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)

    # 조각 추가: 함수가 새 bmesh에 기하를 넣으면, 그 면들에 재질과 현재 굴림 반지름을 붙여 합친다.
    def _add(self, mat: str, build) -> None:
        piece = bmesh.new()
        build(piece)
        mid = self._mat_id(mat)
        self._merge(piece, [mid] * len(piece.faces))

    def bevel(self, radius: float | None):
        """with p.bevel(0.04): ... 안에서 만든 조각은 모서리를 그 반지름으로 굴린다."""
        part = self

        class _Ctx:
            def __enter__(self_):
                self_.prev = part.bv
                part.bv = radius

            def __exit__(self_, *exc):
                part.bv = self_.prev
        return _Ctx()

    def box(self, center, size, mat, rot=None):
        def b(bm):
            m = Matrix.Translation(Vector(center))
            if rot is not None:
                m = m @ rot
            m = m @ Matrix.Diagonal(Vector((*size, 1.0)))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        self._add(mat, b)

    def cyl(self, center, radius, depth, mat, axis="Z", segments=24, radius2=None, rot=None):
        def b(bm):
            base = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
            m = Matrix.Translation(Vector(center)) @ (rot if rot is not None else Matrix.Identity(4)) @ base
            bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                                  radius2=radius if radius2 is None else radius2, depth=depth, matrix=m)
        self._add(mat, b)

    def tube(self, center, r_in, r_out, depth, mat, segments=32):
        """축 Z의 관(구멍 뚫린 원기둥)."""
        def b(bm):
            cx, cy, cz = center
            rings = []
            for z in (cz - depth / 2, cz + depth / 2):
                outer = [bm.verts.new((cx + r_out * math.cos(2 * math.pi * s / segments), cy + r_out * math.sin(2 * math.pi * s / segments), z)) for s in range(segments)]
                inner = [bm.verts.new((cx + r_in * math.cos(2 * math.pi * s / segments), cy + r_in * math.sin(2 * math.pi * s / segments), z)) for s in range(segments)]
                rings.append((outer, inner))
            (o0, i0), (o1, i1) = rings
            for s in range(segments):
                t = (s + 1) % segments
                bm.faces.new((o1[s], o1[t], i1[t], i1[s]))
                bm.faces.new((o0[t], o0[s], i0[s], i0[t]))
                bm.faces.new((o0[s], o0[t], o1[t], o1[s]))
                bm.faces.new((i0[t], i0[s], i1[s], i1[t]))
        self._add(mat, b)

    def prism(self, pts2d, z0, z1, mat, plane="XY", offset=(0, 0, 0)):
        """2D 볼록/별 모양 외곽선을 두께 방향으로 밀어 올린 기둥. plane의 법선 방향으로 밀어 올린다."""
        def b(bm):
            def p3(u, v, w):
                if plane == "XY":
                    x, y, z = u, v, w
                elif plane == "XZ":
                    x, y, z = u, w, v
                else:  # "YZ"
                    x, y, z = w, u, v
                return (x + offset[0], y + offset[1], z + offset[2])
            bot = [bm.verts.new(p3(u, v, z0)) for u, v in pts2d]
            top = [bm.verts.new(p3(u, v, z1)) for u, v in pts2d]
            n = len(pts2d)
            bm.faces.new(top)
            bm.faces.new(list(reversed(bot)))
            for k in range(n):
                j = (k + 1) % n
                bm.faces.new((bot[k], bot[j], top[j], top[k]))
        self._add(mat, b)

    def add_object(self, obj: bpy.types.Object, mat_override: str | None = None):
        """다른 오브젝트(불리언 결과 등)를 재질 슬롯째 합친다."""
        depsgraph = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(ev)
        mesh.transform(obj.matrix_world)
        names = [m.name if m else "Hull" for m in mesh.materials] or ["Hull"]
        tmp = bmesh.new()
        tmp.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
        mats = [mat_override or (names[f.material_index] if f.material_index < len(names) else names[0]) for f in tmp.faces]
        self._merge(tmp, [self._mat_id(m) for m in mats])
        bpy.data.objects.remove(obj)

    def build(self, bevel=0.006, segments=3, angle=30.0) -> bpy.types.Object:
        """조각마다 정한 반지름으로 모서리를 굴린다(베벨 가중치). 큰 장갑판은 크게, 볼트는 작게 굴려 투박한 덩어리감을 낸다."""
        mesh = bpy.data.meshes.new(self.name)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for m in self.mat_names:
            mesh.materials.append(bpy.data.materials[m])
        self.bm.faces.ensure_lookup_table()
        lay_m = self.bm.faces.layers.int.get("mat_id")
        lay_b = self.bm.faces.layers.float.get("bv_r")
        for f in self.bm.faces:
            f.material_index = f[lay_m]
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.faces.index_update()
        radii = [(f[lay_b] if f[lay_b] >= 0 else bevel) for f in self.bm.faces]
        max_r = max([r for r in radii if r] or [0.0])
        if max_r > 0:
            layer = self.bm.edges.layers.float.get("bevel_weight_edge") or self.bm.edges.layers.float.new("bevel_weight_edge")
            limit = math.radians(angle)
            for e in self.bm.edges:
                if len(e.link_faces) != 2:
                    continue
                try:
                    if e.calc_face_angle() < limit:
                        continue
                except ValueError:
                    continue
                r = min(radii[e.link_faces[0].index], radii[e.link_faces[1].index])
                e[layer] = r / max_r
        self.bm.faces.layers.int.remove(lay_m)
        self.bm.faces.layers.float.remove(lay_b)
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        if max_r > 0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = max_r
            mod.segments = segments
            mod.limit_method = "WEIGHT"
            mod.harden_normals = True
            mod.use_clamp_overlap = True
        return obj

    # ───── 덧붙인 조형 도우미 ─────
    def chamfer_box(self, center, size, c, mat, axis="Y"):
        """axis 방향으로 뻗은 상자. axis에 수직인 단면의 네 모서리를 c만큼 모따기한다."""
        sx, sy, sz = size
        cx, cy, cz = center
        if axis == "Y":
            hu, hv, w0, w1, plane, off = sx / 2, sz / 2, cy - sy / 2, cy + sy / 2, "XZ", (cx, 0, cz)
        elif axis == "Z":
            hu, hv, w0, w1, plane, off = sx / 2, sy / 2, cz - sz / 2, cz + sz / 2, "XY", (cx, cy, 0)
        else:
            hu, hv, w0, w1, plane, off = sy / 2, sz / 2, cx - sx / 2, cx + sx / 2, "YZ", (0, cy, cz)
        c = min(c, hu * 0.9, hv * 0.9)
        pts = [(hu - c, -hv), (hu, -hv + c), (hu, hv - c), (hu - c, hv),
               (-hu + c, hv), (-hu, hv - c), (-hu, -hv + c), (-hu + c, -hv)]
        self.prism(pts, w0, w1, mat, plane=plane, offset=off)

    def pipe(self, points, radius, mat, segments=16, bend=0.1, steps=6, caps=True):
        """꺾은선을 따라 휘어지는 관. 꺾이는 곳은 bend 반지름 정도로 둥글린다."""
        path = fillet_path(points, bend, steps)
        self._add(mat, lambda bm: sweep_circle(bm, path, radius, segments, caps))

    def cable(self, a, b, sag, radius, mat, segments=10, n=16):
        """두 점 사이에 늘어진 케이블(포물선)."""
        a, b = Vector(a), Vector(b)
        path = [a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t))) for t in (k / n for k in range(n + 1))]
        self._add(mat, lambda bm: sweep_circle(bm, path, radius, segments, True))

    def text(self, body, size, loc, facing, mat, depth=0.0008, align="CENTER"):
        """표면에 칠한 글씨. loc은 글씨 중심, facing은 글씨가 바라보는 방향(+Y, -Y, +X, -X, +Z)."""
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body = body
        cu.size = size
        cu.align_x = align
        cu.align_y = "CENTER"
        cu.extrude = depth
        cu.resolution_u = 3
        obj = bpy.data.objects.new("txt", cu)
        bpy.context.scene.collection.objects.link(obj)
        n = Vector(FACING_NORMAL[facing])
        obj.matrix_world = Matrix.Translation(Vector(loc) + n * (depth + 0.0006)) @ FACING[facing]
        self.add_object(obj, mat_override=mat)
        bpy.data.curves.remove(cu)


FACING = {
    "+Y": Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"),
    "-Y": Matrix.Rotation(math.pi / 2, 4, "X"),
    "+X": Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"),
    "-X": Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"),
    "+Z": Matrix.Identity(4),
    "+Zr": Matrix.Rotation(math.pi, 4, "Z"),
}
FACING_NORMAL = {"+Y": (0, 1, 0), "-Y": (0, -1, 0), "+X": (1, 0, 0), "-X": (-1, 0, 0), "+Z": (0, 0, 1), "+Zr": (0, 0, 1)}


def fillet_path(points, bend, steps):
    pts = [Vector(q) for q in points]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = b - a, c - b
        r = min(bend, d1.length * 0.45, d2.length * 0.45)
        s, e = b - d1.normalized() * r, b + d2.normalized() * r
        for k in range(steps + 1):
            t = k / steps
            out.append((1 - t) ** 2 * s + 2 * (1 - t) * t * b + t * t * e)
    out.append(pts[-1])
    clean = [out[0]]
    for q in out[1:]:
        if (q - clean[-1]).length > 1e-5:
            clean.append(q)
    return clean


def sweep_circle(bm, path, radius, segments, caps):
    """경로를 따라 원을 밀어 관을 만든다(평행 이동 틀로 비틀림 없이)."""
    tangents = []
    for i in range(len(path)):
        if i == 0:
            t = path[1] - path[0]
        elif i == len(path) - 1:
            t = path[-1] - path[-2]
        else:
            t = path[i + 1] - path[i - 1]
        tangents.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tangents[0].cross(ref).normalized()
    rings = []
    for i, (pt, t) in enumerate(zip(path, tangents)):
        if i > 0:
            nrm = tangents[i - 1].rotation_difference(t) @ nrm
            nrm = (nrm - t * nrm.dot(t)).normalized()
        bin_ = t.cross(nrm)
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        rings.append([bm.verts.new(pt + (nrm * math.cos(2 * math.pi * s / segments) + bin_ * math.sin(2 * math.pi * s / segments)) * r)
                      for s in range(segments)])
    for r0, r1 in zip(rings, rings[1:]):
        for s in range(segments):
            k = (s + 1) % segments
            bm.faces.new((r0[s], r0[k], r1[k], r1[s]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def mesh_object(name: str, build_part) -> bpy.types.Object:
    """Part 하나를 바로 (모디파이어 적용 전) 오브젝트로 만든다. 불리언 대상용."""
    p = Part(name)
    build_part(p)
    return p.build(bevel=0)


def boolean_diff(target: bpy.types.Object, cutters: list[bpy.types.Object]) -> None:
    for c in cutters:
        mod = target.modifiers.new(f"Cut {c.name}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = c
        c.hide_render = True
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = target.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(ev)
    old = target.data
    target.modifiers.clear()
    target.data = new_mesh
    bpy.data.meshes.remove(old)
    for c in cutters:
        mesh = c.data
        bpy.data.objects.remove(c)
        bpy.data.meshes.remove(mesh)


def hex_bolt(p: Part, center, normal="Z", size=0.012, mat="BareMetal"):
    rot = {"Z": None, "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[normal]
    p.cyl(center, size, size * 0.7, mat, axis="Z", segments=6, rot=rot)


# ───────────────────────── 기어 ─────────────────────────

def involute_outline(teeth: int, backlash=0.06) -> list[tuple[float, float]]:
    """인벌류트 평기어 외곽선(반시계). 0번 이의 중심이 +X."""
    m = MODULE
    rp = m * teeth / 2
    rb = rp * math.cos(PRESSURE_ANGLE)
    ra = rp + m
    rf = rp - 1.25 * m
    inv = lambda a: math.tan(a) - a
    psi = math.pi / teeth * (1 - backlash)  # 피치원에서 이 두께(각)

    def half_angle(r):
        r = max(r, rb)
        alpha = math.acos(min(1.0, rb / r))
        return psi / 2 + inv(PRESSURE_ANGLE) - inv(alpha)

    r_start = max(rf, rb)
    flank_r = [r_start + (ra - r_start) * k / 6 for k in range(7)]
    p = 2 * math.pi / teeth
    pts = []
    for i in range(teeth):
        c = i * p
        pts.append((rf, c - p / 2))                       # 홈 바닥 중앙
        pts.append((rf, c - half_angle(r_start) - 0.04 * p))
        if rf < rb:
            pts.append((rb, c - half_angle(rb)))
        pts += [(r, c - half_angle(r)) for r in flank_r]   # 왼쪽 치면 (안 → 밖)
        tip = half_angle(ra)
        pts.append((ra, c))                                # 이끝 가운데
        pts += [(r, c + half_angle(r)) for r in reversed(flank_r)]
        if rf < rb:
            pts.append((rb, c + half_angle(rb)))
        pts.append((rf, c + half_angle(r_start) + 0.04 * p))
        del tip
    # 같은 반지름, 같은 각의 중복점 제거
    out = []
    for r, a in pts:
        xy = (r * math.cos(a), r * math.sin(a))
        if not out or (abs(out[-1][0] - xy[0]) > 1e-7 or abs(out[-1][1] - xy[1]) > 1e-7):
            out.append(xy)
    return out


def gear_body(teeth: int, bore_r: float) -> bpy.types.Object:
    """치형 링(축 구멍 포함). 외곽점마다 같은 각도의 구멍점을 이어 사각형 띠로 만든다."""
    outer = involute_outline(teeth)
    h = GEAR_THICKNESS / 2
    p = Part(f"gear_body_{teeth}")

    def b(bm):
        inner = [(bore_r * math.cos(math.atan2(y, x)), bore_r * math.sin(math.atan2(y, x))) for x, y in outer]
        ot = [bm.verts.new((x, y, h)) for x, y in outer]
        ob = [bm.verts.new((x, y, -h)) for x, y in outer]
        it = [bm.verts.new((x, y, h)) for x, y in inner]
        ib = [bm.verts.new((x, y, -h)) for x, y in inner]
        n = len(outer)
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((ot[k], ot[j], it[j], it[k]))
            bm.faces.new((ob[k], ib[k], ib[j], ob[j]))
            bm.faces.new((ob[k], ob[j], ot[j], ot[k]))
            bm.faces.new((ib[k], it[k], it[j], ib[j]))
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    p._add("Hull", b)
    return p.build(bevel=0)


def make_gear(teeth: int) -> bpy.types.Object:
    rp = MODULE * teeth / 2
    rf = rp - 1.25 * MODULE
    big = teeth >= 24
    bore_r = 0.012 if teeth < 24 else 0.016
    hub_r = 0.035 if teeth < 24 else 0.05
    rim_in = rf - 0.022
    metal = {10: "BareMetal", 12: "BareMetal", 24: "DarkMetal", 32: "Brass"}.get(teeth, "BareMetal")

    body = gear_body(teeth, bore_r)
    for poly in body.data.polygons:
        poly.material_index = 0
    body.data.materials.clear()
    body.data.materials.append(bpy.data.materials[metal])

    cutters = []
    if big and rim_in - hub_r > 0.03:
        # 양면 웹 오목부(테두리와 허브 사이를 얇게)
        recess = 0.014
        for side in (1, -1):
            z = side * (GEAR_THICKNESS / 2 - recess / 2 + 0.0005)
            cutters.append(mesh_object("recess", lambda p, z=z: p.tube((0, 0, z), hub_r, rim_in, recess + 0.001, "Hull", segments=48)))
        # 살빼기 구멍 6개
        hole_ring = (hub_r + rim_in) / 2
        hole_r = (rim_in - hub_r) * 0.32
        for k in range(6):
            a = 2 * math.pi * k / 6 + math.pi / 6
            cutters.append(mesh_object("hole", lambda p, a=a: p.cyl((hole_ring * math.cos(a), hole_ring * math.sin(a), 0), hole_r, GEAR_THICKNESS * 2, "Hull", segments=20)))
    # 키 홈
    cutters.append(mesh_object("key", lambda p: p.box((bore_r + 0.004, 0, 0), (0.012, 0.008, GEAR_THICKNESS * 3), "Hull")))
    boolean_diff(body, cutters)

    part = Part(f"gear_t{teeth}")
    part.add_object(body)
    # 허브(양면으로 조금 돌출) + 볼트
    hub_depth = GEAR_THICKNESS + 0.02
    part.tube((0, 0, 0), bore_r, hub_r, hub_depth, "BareMetal" if metal != "BareMetal" else "DarkMetal", segments=40)
    bolt_n = 6 if big else 4
    for k in range(bolt_n):
        a = 2 * math.pi * k / bolt_n
        r = hub_r * 0.68 if big else hub_r * 0.62
        hex_bolt(part, (r * math.cos(a), r * math.sin(a), hub_depth / 2 + 0.003), size=0.006 if big else 0.005)
    return part.build(bevel=0.0018, segments=2, angle=35)



# ───────────────────────── 투박한 조형 도우미 ─────────────────────────
# 아트 방향(ART-0003, 2026-12-20 보강): 매끈한 사실주의가 아니라, 첨단 장비인데 과하게 두껍고 투박한 공업 기계.
# 모서리를 크게 굴리고, 판을 겹겹이 덧대고, 테두리를 돋우고, 볼트와 용접 자국을 크게 드러낸다.

# 면 좌표계: 열이 (u 오른쪽, v 위, n 바깥). 보는 사람 기준 오른쪽·위다.
FRAME = {
    "+Y": Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0))),
    "-Y": Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))),
    "+X": Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))),
    "-X": Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))),
    "+Z": Matrix.Identity(3),
}


def fbox(p: Part, origin, facing, local, size, mat):
    """면 좌표계(local = (u, v, n))로 놓는 상자. size도 (u, v, n) 순서."""
    R = FRAME[facing]
    p.box(Vector(origin) + R @ Vector(local), size, mat, rot=R.to_4x4())


def big_bolt(p: Part, pos, facing, size=0.016, mat="BareMetal"):
    """와셔 위의 큰 육각 볼트. pos는 붙는 표면의 점."""
    n = Vector(FACING_NORMAL[facing])
    axis = "XYZ"[[abs(c) for c in n].index(1.0)]
    rot = {"Z": None, "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    with p.bevel(size * 0.2):
        p.cyl(Vector(pos) + n * size * 0.18, size * 1.45, size * 0.36, "DarkMetal", segments=14, rot=rot)
        p.cyl(Vector(pos) + n * size * 0.7, size, size * 0.7, mat, segments=6, rot=rot)


def armor_panel(p: Part, origin, facing, w, h, mat, t=0.035, rim=0.045, rim_h=0.016, bolts=True, bolt_size=0.013,
                rim_mat=None, bv=0.022):
    """덧댄 장갑판: 두꺼운 판 + 돋운 테두리 + 테두리 위 볼트. origin은 붙는 표면의 중심. 판 윗면 높이(n)를 돌려준다."""
    rim_mat = rim_mat or mat
    with p.bevel(bv):
        fbox(p, origin, facing, (0, 0, t / 2), (w, h, t), mat)
    with p.bevel(min(bv, rim_h * 0.45)):
        for sy in (-1, 1):
            fbox(p, origin, facing, (0, sy * (h / 2 - rim / 2), t + rim_h / 2), (w, rim, rim_h), rim_mat)
        for sx in (-1, 1):
            fbox(p, origin, facing, (sx * (w / 2 - rim / 2), 0, t + rim_h / 2), (rim, h - 2 * rim, rim_h), rim_mat)
    if bolts:
        R = FRAME[facing]
        top = t + rim_h
        xs = [-(w / 2 - rim / 2), w / 2 - rim / 2]
        ys = [-(h / 2 - rim / 2), h / 2 - rim / 2]
        pts = [(x, y) for x in xs for y in ys]
        n_w = max(0, int(w / 0.32) - 1)
        n_h = max(0, int(h / 0.32) - 1)
        pts += [(xs[0] + (xs[1] - xs[0]) * (k + 1) / (n_w + 1), y) for k in range(n_w) for y in ys]
        pts += [(x, ys[0] + (ys[1] - ys[0]) * (k + 1) / (n_h + 1)) for k in range(n_h) for x in xs]
        for x, y in pts:
            big_bolt(p, Vector(origin) + R @ Vector((x, y, top)), facing, size=bolt_size)
    return t


def weld(p: Part, points, r=0.008, mat="DarkMetal", seed=1):
    """울퉁불퉁한 용접 비드."""
    import random
    rnd = random.Random(seed)
    pts = [Vector(q) for q in points]
    path = []
    for a, b in zip(pts, pts[1:]):
        n = max(2, int((b - a).length / (r * 1.3)))
        path += [a.lerp(b, k / n) for k in range(n)]
    path.append(pts[-1])
    radii = [r * (0.75 + 0.5 * rnd.random()) for _ in path]
    with p.bevel(None):
        p._add(mat, lambda bm: sweep_circle(bm, path, radii, 8, True))


def ring(p: Part, center, radius, tube, mat, facing="+Z", n=28):
    R = FRAME[facing]
    path = [Vector(center) + R @ Vector((radius * math.cos(2 * math.pi * k / n), radius * math.sin(2 * math.pi * k / n), 0)) for k in range(n + 1)]
    with p.bevel(None):
        p._add(mat, lambda bm: sweep_circle(bm, path, tube, 8, True))


def cage(p: Part, center, radius, height, mat="DarkMetal", bars=6, bar_r=0.006):
    """등 둘레 보호 철망(세로 살 + 위아래 고리)."""
    cx, cy, cz = center
    with p.bevel(None):
        for k in range(bars):
            a = 2 * math.pi * k / bars
            p.cyl((cx + radius * math.cos(a), cy + radius * math.sin(a), cz), bar_r, height, mat, segments=6)
    for z in (cz - height / 2, cz + height / 2):
        ring(p, (cx, cy, z), radius, bar_r * 1.2, mat)


def hazard_band(p: Part, x0, x1, z, height, y, vertical=False, n_per_m=7, depth=0.008):
    """앞면(+Y)에 붙는 노랑/검정 사선 띠."""
    length = (x1 - x0)
    n = max(2, int(abs(length) * n_per_m))
    seg = length / n
    s = 0.05
    with p.bevel(0.002):
        for k in range(n):
            a = x0 + k * seg
            if not vertical:
                pts = [(a, z - height / 2), (a + seg, z - height / 2), (a + seg + s, z + height / 2), (a + s, z + height / 2)]
            else:  # x0~x1은 z 범위, z는 x 위치로 해석
                pts = [(z - height / 2, a), (z + height / 2, a + s), (z + height / 2, a + seg + s), (z - height / 2, a + seg)]
            p.prism(pts, y, y + depth, "HazardYellow" if k % 2 == 0 else "HazardBlack", plane="XZ")


def slat_vent(p: Part, origin, facing, w, h, depth=0.05, mat="DarkMetal"):
    """깊은 통풍 그릴: 두꺼운 테 + 안쪽으로 비스듬한 살."""
    with p.bevel(0.015):
        for sy in (-1, 1):
            fbox(p, origin, facing, (0, sy * (h / 2 - 0.02), depth / 2), (w, 0.04, depth), mat)
        for sx in (-1, 1):
            fbox(p, origin, facing, (sx * (w / 2 - 0.02), 0, depth / 2), (0.04, h - 0.08, depth), mat)
    with p.bevel(0.004):
        fbox(p, origin, facing, (0, 0, 0.004), (w - 0.06, h - 0.06, 0.008), "Rubber")
        n = max(2, int((h - 0.08) / 0.04))
        R = FRAME[facing]
        tilt = Matrix.Rotation(math.radians(35), 3, "X")
        for k in range(n):
            y = -(h - 0.1) / 2 + k * (h - 0.1) / (n - 1)
            c = Vector(origin) + R @ Vector((0, y, depth * 0.55))
            p.box(c, (w - 0.08, 0.012, depth * 0.8), "Hull", rot=(R @ tilt).to_4x4())


def plate(p: Part, origin, facing, center, w, h, t, c, mat, taper=0.0):
    """앞 모서리를 비스듬히 깎은 두꺼운 장갑판(테란풍 덩어리의 기본 단위).
    면 좌표계에서 center = (u, v, n0)가 뒷면 중심이다. 옆면은 n0에서 n0 + t - c까지 곧게(taper만큼 안으로 기울게) 서고,
    맨 앞 c 두께에서 45도로 깎여 앞면은 (w - 2c) x (h - 2c)가 된다. c는 숫자 하나 또는 (u쪽, v쪽)."""
    R = FRAME[facing]
    o = Vector(origin)
    cu, cv = (c, c) if not isinstance(c, (tuple, list)) else c
    u0, v0, n0 = center
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))

    def ring(hw, hh, n):
        return [o + R @ Vector((u0 + su * hw, v0 + sv * hh, n)) for su, sv in corners]

    def b(bm):
        rings = [ring(w / 2, h / 2, n0),
                 ring(w / 2 - taper, h / 2 - taper, n0 + t - max(cu, cv)),
                 ring(w / 2 - taper - cu, h / 2 - taper - cv, n0 + t)]
        vs = [[bm.verts.new(q) for q in r] for r in rings]
        bm.faces.new(list(reversed(vs[0])))
        bm.faces.new(vs[2])
        for r0, r1 in zip(vs, vs[1:]):
            for k in range(4):
                j = (k + 1) % 4
                bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
    p._add(mat, b)
    return n0 + t


def hose(p: Part, points, r, mat="Rubber", bend=0.12, pitch=0.03, segments=12):
    """주름 호스: 경로를 따라 굵은 마디와 가는 골이 번갈아 나온다."""
    path = fillet_path(points, bend, 8)
    dense = [path[0]]
    for a, b in zip(path, path[1:]):
        n = max(1, int((b - a).length / (pitch / 4)))
        dense += [a.lerp(b, k / n) for k in range(1, n + 1)]
    radii = [r * (1.0 if (i // 2) % 2 == 0 else 0.8) for i in range(len(dense))]
    with p.bevel(0.0):   # 마디마다 베벨이 붙으면 삼각형이 몇 배로 는다
        p._add(mat, lambda bm: sweep_circle(bm, dense, radii, segments, True))


def foot(p: Part, x, y):
    """테란풍 착지 발: 둥근 발판 + 보강 귀 + 유압 다리."""
    with p.bevel(0.022):
        p.cyl((x, y, 0.035), 0.2, 0.07, "DarkMetal", segments=32)
    with p.bevel(0.015):
        p.cyl((x, y, 0.095), 0.14, 0.05, "Hull", segments=28)
    with p.bevel(0.006):
        p.cyl((x, y, 0.17), 0.07, 0.12, "BareMetal", segments=20)
        p.cyl((x, y, 0.135), 0.085, 0.025, "DarkMetal", segments=20)
    with p.bevel(0.01):
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            p.box((x + 0.13 * math.cos(a), y + 0.13 * math.sin(a), 0.1), (0.12, 0.035, 0.06), "DarkMetal",
                  rot=Matrix.Rotation(a, 4, "Z"))
    for k in range(8):
        a = k * math.pi / 4
        big_bolt(p, (x + 0.175 * math.cos(a), y + 0.175 * math.sin(a), 0.07), "+Z", size=0.011)


# ───────────────────────── 해치와 피스톤 ─────────────────────────

def make_hatch_door() -> bpy.types.Object:
    """경첩선(원점)에서 아래(-Z)로 매달린 두꺼운 장갑 해치. 앞면은 +Y.
    열면 경첩 앞 상인방에 닿지 않도록, 위쪽 6cm 안에서는 앞면 두께를 0.085 안으로 둔다."""
    w, h, t = 1.6, 1.4, 0.1
    p = Part("hatch_door")
    fy = t / 2
    with p.bevel(0.04):
        p.box((0, 0, -h / 2 - 0.005), (w, t, h - 0.01), "Hull")
    # 맨 위 띠(경첩 쪽은 얇게)와 양옆 굵은 기둥(카키 외피)
    with p.bevel(0.02):
        p.box((0, fy + 0.0175, -0.105), (w - 0.02, 0.035, 0.09), "HullLight")
    with p.bevel(0.03):
        for sx in (-1, 1):
            plate(p, (sx * (w / 2 - 0.08), fy, 0), "+Y", (0, -0.72, 0), 0.15, 1.12, 0.06, 0.03, "HullLight")
    # 큰 장갑판 4장(SCV 황토색): 가운데 등뼈를 사이에 두고 위아래로. 판 사이 틈으로 어두운 골조가 보인다.
    with p.bevel(0.03):
        for sx in (-1, 1):
            plate(p, (sx * 0.385, fy, 0), "+Y", (0, -0.47, 0), 0.5, 0.5, 0.075, 0.05, "AccentOrange")
            plate(p, (sx * 0.385, fy, 0), "+Y", (0, -0.94, 0), 0.5, 0.36, 0.075, 0.05, "AccentOrange")
    pf = fy + 0.075   # 장갑판 앞면
    p.text("07", 0.17, (0.385, pf, -0.47), "+Y", "Decal")
    p.text("HYD-ASSIST", 0.03, (-0.385, pf, -0.33), "+Y", "Decal")
    p.text("KEEP CLEAR", 0.042, (-0.385, pf, -0.94), "+Y", "DecalRed")
    for sx in (-1, 1):
        for zc, hh in ((-0.47, 0.5), (-0.94, 0.36)):
            for bx in (-0.17, 0.17):
                for bz in (-hh / 2 + 0.08, hh / 2 - 0.08):
                    big_bolt(p, (sx * 0.385 + bx, pf, zc + bz), "+Y", size=0.011)
    # 가운데 등뼈: 굵은 어두운 들보 + 큰 볼트 + 용접
    with p.bevel(0.03):
        plate(p, (0, fy, 0), "+Y", (0, -0.7, 0), 0.15, 1.04, 0.1, 0.035, "DarkMetal")
    for k in range(6):
        big_bolt(p, (0, fy + 0.1, -0.27 - k * 0.17), "+Y", size=0.014)
    for sx in (-1, 1):
        weld(p, [(sx * 0.077, fy + 0.003, -0.19), (sx * 0.077, fy + 0.003, -1.2)], 0.008, seed=3 + sx)
    # 아래 걷어차는 판(경고 띠)
    with p.bevel(0.025):
        plate(p, (0, fy, 0), "+Y", (0, -h + 0.11, 0), w - 0.04, 0.2, 0.05, 0.025, "HazardBlack")
    stripe_z = -h + 0.11
    n = 12
    seg = (w - 0.2) / n
    with p.bevel(0.002):
        for k in range(0, n, 2):
            x0 = -w / 2 + 0.1 + k * seg
            pts = [(x0, stripe_z - 0.07), (x0 + seg, stripe_z - 0.07), (x0 + seg + 0.07, stripe_z + 0.07), (x0 + 0.07, stripe_z + 0.07)]
            p.prism(pts, fy + 0.05, fy + 0.056, "HazardYellow", plane="XZ")
    # 손잡이와 잠금장치(발광 줄)
    for x in (-0.52, 0.52):
        y0 = fy + 0.05
        with p.bevel(0.01):
            for sx in (-0.11, 0.11):
                p.box((x + sx, y0 + 0.012, -h + 0.25), (0.06, 0.024, 0.07), "DarkMetal")
        p.pipe([(x - 0.11, y0 + 0.02, -h + 0.25), (x - 0.11, y0 + 0.085, -h + 0.25), (x + 0.11, y0 + 0.085, -h + 0.25), (x + 0.11, y0 + 0.02, -h + 0.25)],
               0.017, "BareMetal", segments=12, bend=0.035)
    with p.bevel(0.03):
        plate(p, (0, fy + 0.05, 0), "+Y", (0, -h + 0.11, 0), 0.42, 0.17, 0.06, 0.03, "DarkMetal")
    with p.bevel(0.002):
        p.box((0, fy + 0.111, -h + 0.11), (0.26, 0.004, 0.024), "EmissiveCyan")
    for sx in (-1, 1):
        big_bolt(p, (sx * 0.17, fy + 0.11, -h + 0.11), "+Y", size=0.012)
    # 경첩 너클(문 쪽). 하우징 쪽 너클은 이 사이(x 0, ±0.4, ±0.8)에 있다.
    with p.bevel(0.01):
        for x in (-0.6, -0.2, 0.2, 0.6):
            p.cyl((x, 0.0, 0.0), 0.05, 0.18, "DarkMetal", axis="X", segments=24)
            p.box((x, 0.0, -0.06), (0.18, 0.08, 0.08), "DarkMetal")
            p.cyl((x + 0.08, 0.0, 0.0), 0.054, 0.02, "BareMetal", axis="X", segments=24)
    # 피스톤 장착 브래킷: 문 양옆 바깥으로, 경첩에서 0.25 아래
    for sx in (-1, 1):
        with p.bevel(0.015):
            p.box((sx * (w / 2 + 0.035), 0, -0.25), (0.07, 0.07, 0.14), "DarkMetal")
        with p.bevel(0.004):
            p.cyl((sx * (w / 2 + 0.06), 0, -0.25), 0.018, 0.03, "BareMetal", axis="X", segments=14)
    # 뒷면 보강 리브(열렸을 때 아래에서 보인다)
    with p.bevel(0.02):
        for z in (-0.35, -0.75, -1.15):
            p.box((0, -fy - 0.025, z), (w - 0.2, 0.05, 0.08), "DarkMetal")
        p.box((0, -fy - 0.02, -0.75), (0.1, 0.04, 1.1), "DarkMetal")
    # 양옆 기둥 볼트
    for sx in (-1, 1):
        for k in range(6):
            big_bolt(p, (sx * (w / 2 - 0.08), fy + 0.06, -0.26 - k * 0.17), "+Y", size=0.011)
    return p.build(bevel=0.004)


def make_strut_body() -> bpy.types.Object:
    p = Part("strut_body")
    with p.bevel(0.006):
        p.cyl((0, 0, 0), 0.024, 0.04, "BareMetal", axis="X", segments=18)       # 장착 눈
        p.box((0, 0, 0.035), (0.04, 0.034, 0.06), "DarkMetal")
    with p.bevel(0.008):
        p.cyl((0, 0, 0.34), 0.03, 0.54, "DarkMetal", segments=24)               # 실린더
        p.cyl((0, 0, 0.08), 0.036, 0.05, "BareMetal", segments=24)              # 아래 칼라
        p.cyl((0, 0, 0.6), 0.037, 0.045, "BareMetal", segments=24)              # 끝 캡(막대 실)
        p.cyl((0, 0, 0.22), 0.0315, 0.04, "HazardYellow", segments=24)          # 표식 띠
        p.cyl((0, 0, 0.45), 0.033, 0.02, "DarkMetal", segments=24)
    hose(p, [(0.034, 0, 0.1), (0.05, 0, 0.13), (0.05, 0, 0.5), (0.034, 0, 0.56)], 0.008, bend=0.02, pitch=0.014, segments=8)  # 유압 주름 호스
    return p.build(bevel=0.002)


def make_strut_rod() -> bpy.types.Object:
    p = Part("strut_rod")
    with p.bevel(0.006):
        p.cyl((0, 0, 0), 0.022, 0.04, "BareMetal", axis="X", segments=16)
        p.box((0, 0, 0.035), (0.034, 0.03, 0.06), "DarkMetal")
    p.cyl((0, 0, 0.32), 0.013, 0.56, "BareMetal", segments=18)
    return p.build(bevel=0.002)


# ───────────────────────── 레버 ─────────────────────────

def make_lever_base() -> bpy.types.Object:
    p = Part("lever_base")
    with p.bevel(0.02):
        p.box((0, 0, -0.15), (0.24, 0.36, 0.06), "Hull")              # 받침판
    with p.bevel(0.008):
        p.box((0, 0, -0.105), (0.16, 0.3, 0.03), "DarkMetal")         # 홈 판
    for sx in (-1, 1):
        with p.bevel(0.01):
            p.box((sx * 0.06, 0, -0.06), (0.035, 0.3, 0.06), "Hull")   # 가이드 레일
        with p.bevel(0.016):
            p.box((sx * 0.1, 0, -0.03), (0.04, 0.13, 0.14), "HullLight")  # 축 귀
        big_bolt(p, (sx * 0.12, 0, 0), "+X" if sx > 0 else "-X", size=0.012)
    with p.bevel(0.003):
        p.cyl((0, 0, 0), 0.019, 0.24, "BareMetal", axis="X", segments=16)  # 회전축
        p.box((0.075, -0.14, -0.088), (0.03, 0.03, 0.006), "EmissiveCyan")
        p.box((0.075, 0.14, -0.088), (0.03, 0.03, 0.006), "AccentOrange")
    for x, y in ((-0.095, -0.15), (0.095, -0.15), (-0.095, 0.15), (0.095, 0.15)):
        big_bolt(p, (x, y, -0.12), "+Z", size=0.009)
    return p.build(bevel=0.003)


def make_lever_handle() -> bpy.types.Object:
    p = Part("lever_handle")
    with p.bevel(0.015):
        p.box((0, 0, 0), (0.075, 0.065, 0.085), "DarkMetal")            # 축 블록
    with p.bevel(0.004):
        p.cyl((0, 0, 0.22), 0.016, 0.4, "BareMetal", segments=16)       # 자루
    with p.bevel(0.006):
        p.cyl((0, 0, 0.47), 0.029, 0.14, "Rubber", segments=20)         # 고무 그립
        for k in range(5):
            p.cyl((0, 0, 0.415 + k * 0.027), 0.031, 0.009, "Rubber", segments=20)
        p.cyl((0, 0, 0.56), 0.034, 0.04, "AccentOrange", segments=20)   # 끝 캡
        p.cyl((0, 0, 0.405), 0.025, 0.014, "BareMetal", segments=20)
    return p.build(bevel=0.002)


# ───────────────────────── 함체 ─────────────────────────

def make_machine_housing() -> bpy.types.Object:
    """앞면 바닥 중앙이 원점. 몸통은 -Y. 개구부 x ±0.8, z 0.4~1.8, 경첩선 (y 0.04, z 1.8).
    테란풍 구성(2026-12-20 3차): 어두운 골조 위에 앞 모서리를 크게 깎은 카키 외피 덩어리를 겹친다.
    가운데 문틀 양옆에 두툼한 어깨 포드, 위에 앞으로 튀어나온 차양, 네 귀퉁이에 둥근 착지 발.
    포드 외피는 위아래 두 덩어리로 갈라, 그 틈에 깊은 통풍 살과 발광 슬릿을 둔다.
    해치가 열리며 지나가는 자리(|x| < 0.95, 경첩 앞 z 2.2 아래)와 조작대 자리(x < -1.34, y > 0.35)는 비워 둔다."""
    p = Part("machine_housing")
    # ── 받침: 모따기한 받침대, 밑 치마, 네 귀퉁이 착지 발
    with p.bevel(0.035):
        p.chamfer_box((0, -0.54, 0.24), (2.76, 1.52, 0.28), 0.09, "Hull", axis="X")
    with p.bevel(0.02):
        p.box((0, -0.55, 0.055), (2.2, 1.3, 0.11), "DarkMetal")
    hazard_band(p, -1.2, 1.2, 0.24, 0.09, 0.22, n_per_m=9)
    for sx in (-1, 1):
        for y in (0.04, -1.18):
            foot(p, sx * 1.36, y)
    # ── 골조: 양옆 포드 몸통, 뒷벽, 문설주, 상인방
    with p.bevel(0.04):
        for sx in (-1, 1):
            p.box((sx * 1.17, -0.62, 1.29), (0.38, 1.24, 1.82), "Hull")
        p.box((0, -1.17, 1.29), (1.96, 0.1, 1.82), "Hull")
    with p.bevel(0.03):
        for sx in (-1, 1):
            p.box((sx * 0.89, -0.115, 1.1), (0.18, 0.27, 1.44), "Hull")
        p.box((0, -0.115, 2.015), (1.96, 0.27, 0.39), "Hull")
    for x in (-0.86, 0.86):
        hazard_band(p, 0.42, 1.76, x, 0.06, 0.02, vertical=True)
    for sx in (-1, 1):
        for z in (0.55, 1.05, 1.3, 1.6):
            big_bolt(p, (sx * 0.95, 0.02, z), "+Y", size=0.013)
        weld(p, [(sx * 0.8, 0.023, 1.82), (sx * 0.98, 0.023, 1.82)], 0.008, seed=10 + sx)
    # 상인방 외피 판(경첩 너클이 지나갈 아래 13cm는 비운다) + 명판
    with p.bevel(0.025):
        plate(p, (0, 0.02, 0), "+Y", (0, 2.06, 0), 1.9, 0.26, 0.05, 0.03, "HullLight")
    p.text("MECH BAY 07", 0.075, (0.3, 0.07, 2.06), "+Y", "Decal")
    with p.bevel(0.012):
        plate(p, (-0.6, 0.07, 0), "+Y", (0, 2.06, 0), 0.42, 0.13, 0.02, 0.01, "DarkMetal")
    p.text("DANGER  MOVING PARTS", 0.022, (-0.6, 0.09, 2.06), "+Y", "HazardYellow")
    for x in (-0.9, 0.9):
        big_bolt(p, (x, 0.07, 2.06), "+Y", size=0.013)
    # 하우징 쪽 경첩 너클과 핀
    with p.bevel(0.012):
        for x in (-0.8, -0.4, 0.0, 0.4, 0.8):
            ln = 0.2 if abs(x) < 0.7 else 0.08
            p.cyl((x, 0.04, 1.8), 0.046, ln, "DarkMetal", axis="X", segments=24)
            p.box((x, -0.03, 1.86), (ln, 0.08, 0.08), "DarkMetal")
    with p.bevel(0.004):
        p.cyl((0, 0.04, 1.8), 0.017, 1.74, "BareMetal", axis="X", segments=12)
    # ── 어깨 포드 외피: 위 덩어리와 아래 덩어리, 그 사이 깊은 통풍 살과 발광 슬릿
    for sx in (-1, 1):
        xc = sx * 1.19
        with p.bevel(0.035):
            plate(p, (xc, 0.0, 0), "+Y", (0, 1.58, 0), 0.42, 0.78, 0.26, 0.085, "HullLight", taper=0.01)
            plate(p, (xc, 0.0, 0), "+Y", (0, 0.645, 0), 0.42, 0.5, 0.22, 0.07, "HullLight", taper=0.01)
        slat_vent(p, (xc, 0.0, 1.05), "+Y", 0.34, 0.27, depth=0.07)
        with p.bevel(0.003):
            p.box((xc, 0.12, 1.176), (0.3, 0.1, 0.022), "EmissiveAmber" if sx > 0 else "EmissiveMagenta")
        # 아래 덩어리 앞면: 경고 띠와 볼트
        hazard_band(p, xc - 0.12, xc + 0.12, 0.6, 0.16, 0.22, n_per_m=17, depth=0.006)
        for bx in (-0.09, 0.09):
            big_bolt(p, (xc + bx, 0.22, 0.77), "+Y", size=0.012)
            for bz in (1.32, 1.84):
                big_bolt(p, (xc + bx, 0.26, bz), "+Y", size=0.012)
        # 포드 바깥 옆면 장갑판(앞쪽 18cm는 비워 네온과 배관 자리를 둔다)
        facing = "+X" if sx > 0 else "-X"
        with p.bevel(0.025):
            plate(p, (sx * 1.36, -0.68, 0), facing, (0, 1.25, 0), 1.0, 1.3, 0.06, 0.03, "HullLight")
        for by in (-0.24, -1.12):
            for bz in (0.66, 1.84):
                big_bolt(p, (sx * 1.42, by, bz), facing, size=0.013)
    # 오른쪽(Blender -X, 조작대 쪽) 포드: 큰 번호와 세로 네온관
    p.text("07", 0.16, (-1.19, 0.26, 1.62), "+Y", "Decal")
    with p.bevel(0.004):
        p.cyl((-1.415, 0.09, 1.2), 0.013, 1.46, "EmissiveMagenta", segments=12)
    with p.bevel(0.008):
        for z in (0.55, 1.05, 1.35, 1.85):
            p.box((-1.405, 0.09, z), (0.04, 0.07, 0.035), "DarkMetal")
    # 왼쪽(Blender +X) 포드: 작은 표시판과 상태등
    with p.bevel(0.01):
        plate(p, (1.19, 0.26, 0), "+Y", (0, 1.6, 0), 0.2, 0.24, 0.02, 0.01, "DarkMetal")
    p.text("PWR", 0.045, (1.19, 0.28, 1.65), "+Y", "Decal")
    with p.bevel(0.002):
        p.box((1.19, 0.281, 1.55), (0.12, 0.004, 0.018), "EmissiveCyan")
    # ── 차양(지붕 덩어리): 앞으로 30cm 튀어나와 문틀 위를 덮는다. 밑면에 개구부 조명 줄.
    with p.bevel(0.04):
        p.chamfer_box((0, -0.48, 2.36), (2.92, 1.6, 0.3), 0.1, "HullLight", axis="X")
    with p.bevel(0.003):
        p.box((0, 0.13, 2.202), (1.56, 0.05, 0.016), "EmissiveCyan")
        p.box((0, 0.323, 2.335), (2.4, 0.006, 0.018), "AccentOrange")
    for k in range(7):
        big_bolt(p, (-1.2 + k * 0.4, 0.32, 2.385), "+Y", size=0.012)
    # 차양 위 지휘 모듈: 깎은 덩어리 + 앞면 호박색 눈(차광 턱 아래)
    with p.bevel(0.035):
        plate(p, (0.15, -0.55, 2.51), "+Z", (0, 0, 0), 1.3, 0.85, 0.2, 0.07, "HullLight", taper=0.02)
    with p.bevel(0.004):
        p.box((0.15, -0.13, 2.585), (0.62, 0.05, 0.028), "EmissiveAmber")
    with p.bevel(0.012):
        p.box((0.15, -0.11, 2.62), (0.78, 0.08, 0.03), "DarkMetal")
    # 모듈 위 배기 팬(철망 테)
    with p.bevel(0.01):
        p.cyl((0.35, -0.6, 2.72), 0.23, 0.03, "DarkMetal", segments=36)
        for k in range(6):
            p.box((0.35, -0.6, 2.74), (0.42, 0.02, 0.016), "BareMetal", rot=Matrix.Rotation(math.radians(30 * k), 4, "Z"))
        p.cyl((0.35, -0.6, 2.75), 0.055, 0.03, "BareMetal", segments=20)
    ring(p, (0.35, -0.6, 2.755), 0.235, 0.012, "DarkMetal")
    # 뒤쪽 배기통 두 개, 경광등(철망), 안테나, 덕트
    for x in (0.95, 1.18):
        with p.bevel(0.012):
            p.cyl((x, -1.0, 2.68), 0.08, 0.34, "DarkMetal", segments=20)
            p.cyl((x, -1.0, 2.6), 0.095, 0.05, "Hull", segments=20)
            p.cyl((x, -1.0, 2.86), 0.092, 0.04, "BareMetal", segments=20)
    with p.bevel(0.015):
        p.cyl((-0.75, -0.3, 2.55), 0.08, 0.08, "DarkMetal", segments=20)
    with p.bevel(0.01):
        p.cyl((-0.75, -0.3, 2.66), 0.055, 0.14, "EmissiveAmber", segments=20)
    cage(p, (-0.75, -0.3, 2.66), 0.075, 0.15)
    with p.bevel(0.01):
        p.cyl((-0.75, -0.3, 2.745), 0.085, 0.02, "DarkMetal", segments=20)
    with p.bevel(0.03):
        p.box((-0.75, -0.95, 2.57), (0.5, 0.24, 0.12), "Hull")
    with p.bevel(0.004):
        p.cyl((-1.15, -1.0, 2.86), 0.013, 0.7, "BareMetal", segments=10)
        p.cyl((-1.15, -1.0, 3.22), 0.024, 0.035, "EmissiveMagenta", segments=12)
    # ── 왼쪽(Blender +X) 옆: 큰 원통 동력 드럼, 고리 띠, 주름 호스
    dx, dy, dz = 1.74, -0.62, 1.05
    with p.bevel(0.03):
        p.cyl((dx, dy, dz), 0.3, 0.84, "HullLight", axis="Y", segments=40)
    with p.bevel(0.012):
        for oy in (-0.3, -0.1, 0.1, 0.3):
            p.cyl((dx, dy + oy, dz), 0.325, 0.05, "DarkMetal", axis="Y", segments=40)
        for oy in (-0.44, 0.44):
            p.cyl((dx, dy + oy, dz), 0.25, 0.05, "DarkMetal", axis="Y", segments=36)
            p.cyl((dx, dy + oy * 1.1, dz), 0.09, 0.05, "BareMetal", axis="Y", segments=24)
        for oy in (-0.26, 0.26):
            p.box((1.47, dy + oy, dz), (0.12, 0.1, 0.34), "DarkMetal")
    for k in range(8):
        a = k * math.pi / 4
        big_bolt(p, (dx + 0.19 * math.cos(a), dy + 0.465, dz + 0.19 * math.sin(a)), "+Y", size=0.011)
    hose(p, [(dx, -0.45, dz + 0.28), (dx, -0.45, 1.78), (1.42, -0.45, 1.86)], 0.04, bend=0.14)
    hose(p, [(dx, -0.8, dz - 0.28), (dx, -0.8, 0.5), (1.38, -0.8, 0.28)], 0.035, bend=0.12)
    p.text("B-07", 0.15, (1.42, -0.72, 1.58), "+X", "Decal")
    # ── 오른쪽(Blender -X) 옆: 굵은 배관(바닥에서 차양 위로), 주름 호스, 밸브, 바닥 케이블 접속함
    x = -1.53
    p.pipe([(x, -0.42, 0.02), (x, -0.42, 2.64), (-1.1, -0.42, 2.64), (-1.1, -0.42, 2.5)], 0.06, "BareMetal", segments=20, bend=0.16)
    for z in (0.55, 1.05, 1.6):
        with p.bevel(0.012):
            p.box((x + 0.06, -0.42, z), (0.12, 0.16, 0.06), "DarkMetal")
    with p.bevel(0.01):
        p.cyl((x, -0.42, 0.06), 0.087, 0.07, "DarkMetal", segments=20)
        p.cyl((x, -0.42, 1.32), 0.081, 0.05, "DarkMetal", segments=20)
    for k in range(6):
        a = 2 * math.pi * k / 6
        big_bolt(p, (x + 0.072 * math.cos(a), -0.42 + 0.072 * math.sin(a), 1.345), "+Z", size=0.007)
    hose(p, [(x, -0.66, 0.02), (x, -0.66, 2.58), (-1.2, -0.66, 2.58), (-1.2, -0.66, 2.5)], 0.045, bend=0.16)
    with p.bevel(0.003):
        p.cyl((x - 0.09, -0.42, 1.0), 0.013, 0.09, "BareMetal", axis="X", segments=10)
    vx = x - 0.14
    ring(p, (vx, -0.42, 1.0), 0.08, 0.013, "AccentOrange", facing="-X")
    with p.bevel(0.003):
        for k in range(3):
            a = 2 * math.pi * k / 3
            p.box((vx, -0.42 + 0.04 * math.cos(a), 1.0 + 0.04 * math.sin(a)), (0.014, 0.08, 0.014), "AccentOrange",
                  rot=Matrix.Rotation(a, 4, "X"))
    with p.bevel(0.02):
        p.box((-1.44, -0.25, 0.3), (0.12, 0.16, 0.16), "DarkMetal")
    p.text("NO STEP", 0.05, (-1.42, -0.95, 1.5), "-X", "DecalRed")
    # ── 뒷면 보강 리브
    with p.bevel(0.02):
        for x in (-0.6, 0.0, 0.6):
            p.box((x, -1.25, 1.3), (0.1, 0.06, 1.6), "DarkMetal")
    # ── 내부: 터널 테, 옆벽, 천장, 뒷벽 장갑판, 배관, 조명
    with p.bevel(0.015):
        p.box((-0.83, -0.32, 1.1), (0.06, 0.5, 1.4), "DarkMetal")
        p.box((0.83, -0.32, 1.1), (0.06, 0.5, 1.4), "DarkMetal")
        p.box((0, -0.32, 1.83), (1.72, 0.5, 0.06), "DarkMetal")
        p.box((0, -0.32, 0.37), (1.72, 0.5, 0.06), "DarkMetal")
    with p.bevel(0.01):
        for sx in (-1, 1):
            p.box((sx * 0.92, -0.84, 1.1), (0.12, 0.56, 1.46), "DarkMetal")
        p.box((0, -0.84, 1.86), (1.84, 0.56, 0.06), "DarkMetal")
        p.box((0, -1.09, 1.1), (1.6, 0.02, 1.4), "DarkMetal")
    for x in (-0.4, 0.4):
        armor_panel(p, (x, -1.08, 1.1), "+Y", 0.74, 1.3, "DarkMetal", t=0.015, rim=0.04, rim_h=0.01, bolt_size=0.01, bv=0.008)
    for z, r in ((0.52, 0.032), (1.7, 0.027)):
        p.pipe([(0.82, -1.03, z), (-0.82, -1.03, z)], r, "BareMetal", segments=14)
    with p.bevel(0.004):
        p.box((0, -0.15, 1.79), (1.5, 0.02, 0.02), "EmissiveCyan")  # 개구부 안쪽 위 조명
    # 피스톤 장착점(하우징 쪽): 개구부 양옆 아래, 경첩에서 1.0 아래
    for sx in (-1, 1):
        with p.bevel(0.015):
            p.box((sx * 0.88, 0.02, 0.8), (0.1, 0.04, 0.14), "DarkMetal")
        with p.bevel(0.004):
            p.cyl((sx * 0.88, 0.04, 0.8), 0.017, 0.1, "BareMetal", axis="X", segments=12)
    return p.build(bevel=0.006)


def make_control_console() -> bpy.types.Object:
    """앞면 바닥 중앙이 원점. 몸통은 -Y(깊이 0.5), 폭 0.7. 레버 데크 윗면 z = 1.0.
    함체와 같은 말투: 어두운 골조 + 앞 모서리를 깎은 카키 외피, 외피 사이 통풍 살과 호박색 슬릿, 주름 호스."""
    p = Part("control_console")
    W, D = 0.7, 0.5
    with p.bevel(0.03):
        p.chamfer_box((0, -D / 2, 0.06), (W + 0.16, D + 0.16, 0.12), 0.04, "DarkMetal", axis="X")   # 발판
    with p.bevel(0.03):
        p.box((0, -D / 2 - 0.02, 0.54), (W - 0.1, D - 0.06, 0.84), "Hull")  # 골조
    # 앞면 외피 두 덩어리와 그 사이 통풍 살, 슬릿
    with p.bevel(0.025):
        plate(p, (0, -0.02, 0), "+Y", (0, 0.32, 0), W - 0.1, 0.34, 0.1, 0.04, "HullLight")
        plate(p, (0, -0.02, 0), "+Y", (0, 0.78, 0), W - 0.1, 0.32, 0.1, 0.04, "HullLight")
    slat_vent(p, (0, -0.02, 0.555), "+Y", W - 0.2, 0.13, depth=0.05)
    with p.bevel(0.003):
        p.box((0, 0.045, 0.611), (W - 0.26, 0.07, 0.016), "EmissiveAmber")
    hazard_band(p, -0.24, 0.24, 0.27, 0.1, 0.08, n_per_m=12, depth=0.006)
    for x in (-0.23, 0.23):
        big_bolt(p, (x, 0.08, 0.7), "+Y", size=0.012)
        big_bolt(p, (x, 0.08, 0.4), "+Y", size=0.012)
    p.text("BAY-07 CTRL", 0.032, (0, 0.08, 0.85), "+Y", "Decal")
    # 옆 볼: 두툼한 외피 + 덧댄 어두운 판
    for sx in (-1, 1):
        facing = "+X" if sx > 0 else "-X"
        with p.bevel(0.035):
            plate(p, (sx * 0.3, -D / 2, 0), facing, (0, 0.54, 0), D + 0.04, 0.88, 0.1, 0.05, "HullLight")
        with p.bevel(0.01):
            plate(p, (sx * 0.4, -D / 2, 0), facing, (0, 0.5, 0), 0.3, 0.42, 0.016, 0.008, "DarkMetal")
        for by in (-0.13, 0.13):
            for bz in (0.33, 0.67):
                big_bolt(p, (sx * 0.416, -D / 2 + by, bz), facing, size=0.01)
    # 데크와 앞 범퍼
    with p.bevel(0.025):
        p.box((0, -D / 2, 0.96), (W + 0.06, D + 0.04, 0.08), "Hull")
    p.pipe([(-(W / 2 - 0.02), 0.05, 0.97), ((W / 2 - 0.02), 0.05, 0.97)], 0.028, "Rubber", segments=14)
    # 옆 보호 난간(관)
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.0)
        p.pipe([(x, 0.0, 1.0), (x, 0.0, 1.12), (x, -0.32, 1.12), (x, -0.32, 1.0)], 0.016, "BareMetal", segments=12, bend=0.05)
    # 뒤 계기판(윗부분이 뒤로 15도 기운 판): 판 좌표계에서 부품을 배치한다.
    tilt = Matrix.Rotation(math.radians(15), 4, "X")
    origin = Vector((0, -0.47, 1.25))

    def on_panel(local, size, mat):
        p.box(origin + tilt.to_3x3() @ Vector(local), size, mat, rot=tilt)

    with p.bevel(0.035):
        on_panel((0, 0, 0), (W, 0.08, 0.54), "HullLight")
    with p.bevel(0.02):
        on_panel((0, 0.045, 0.07), (0.42, 0.035, 0.32), "DarkMetal")   # 두꺼운 화면 테
    with p.bevel(0.002):
        on_panel((0, 0.062, 0.07), (0.32, 0.006, 0.22), "Screen")
        on_panel((0, 0.042, 0.255), (W - 0.06, 0.008, 0.016), "EmissiveMagenta")   # 네온 줄
    with p.bevel(0.02):
        on_panel((0, -0.06, 0.0), (W - 0.12, 0.04, 0.42), "DarkMetal")   # 뒤판 보강
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = origin + tilt.to_3x3() @ Vector((sx * 0.3, 0.04, sz * 0.22))
            big_bolt(p, c, "+Y", size=0.011)
    with p.bevel(0.008):
        for sx in (-1, 1):
            # 표시등 소켓: Unity 씬 생성 도구가 이 위치(콘솔 기준 x ±0.25, 높이 1.15)에 전구를 둔다
            p.cyl((sx * 0.25, -0.40, 1.15), 0.05, 0.035, "DarkMetal", axis="Y", segments=20)
    # 데크 가운데 작은 키패드(레버 받침 사이)
    with p.bevel(0.004):
        for i in range(2):
            for j in range(4):
                p.box((-0.02 + i * 0.04, -0.08 - j * 0.045, 1.006), (0.032, 0.036, 0.014), "HullLight" if (i + j) % 3 else "AccentOrange")
        p.box((0, -0.03, 1.002), (W - 0.1, 0.004, 0.003), "EmissiveCyan")
    # 뒤로 빠지는 주름 호스(바닥 케이블과 이어진다)
    for k, x in enumerate((-0.12, 0.0, 0.12)):
        hose(p, [(x, -D + 0.03, 0.7), (x, -D - 0.04, 0.62), (x, -D - 0.05, 0.05)], 0.019 - k * 0.002, bend=0.06, pitch=0.022, segments=10)
    return p.build(bevel=0.004)


# ───────────────────────── 바닥 ─────────────────────────

def make_bay_floor() -> bpy.types.Object:
    """시험 구역 바닥. 원점은 구역 원점(함체 앞면 바닥 중앙). 윗면 z 0.03.
    Unity 좌표(x, z) → Blender (-x, -z). 조작대(Unity x 1.75, z -0.6)는 Blender (-1.75, 0.6)."""
    p = Part("bay_floor")
    top = 0.03
    with p.bevel(0.02):
        p.box((-0.4, 0.4, 0.0), (5.2, 4.4, 0.06), "Concrete")
    with p.bevel(None):
        for (x0, y0), (x1, y1) in (((-2.2, 1.9), (1.6, 1.9)), ((-2.2, -1.5), (1.6, -1.5))):
            p.box(((x0 + x1) / 2, y0, top + 0.0006), (x1 - x0, 0.08, 0.0012), "HazardYellow")
        for x in (-2.2, 1.6):
            p.box((x, 0.2, top + 0.0006), (0.08, 3.48, 0.0012), "HazardYellow")
        for k in range(10):
            x0 = -0.9 + k * 0.18
            pts = [(x0, 0.15), (x0 + 0.09, 0.15), (x0 + 0.19, 0.55), (x0 + 0.1, 0.55)]
            p.prism(pts, top, top + 0.0012, "HazardYellow", plane="XY")
        for x in (-1.6, 0.4):
            p.box((x, 0.4, top + 0.0004), (0.012, 4.3, 0.001), "DarkMetal")
    # 배수구 그레이팅(두꺼운 테 + 살)
    with p.bevel(0.01):
        p.box((0.9, 1.2, top + 0.006), (0.56, 0.36, 0.012), "DarkMetal")
    with p.bevel(0.002):
        for k in range(9):
            p.box((0.9 - 0.2 + k * 0.05, 1.2, top + 0.013), (0.014, 0.3, 0.008), "BareMetal")
    p.text("BAY 07", 0.35, (0.5, 1.45, top), "+Zr", "Decal")
    # 조작대 → 함체 바닥 케이블과 케이블 덮개
    for k, x in enumerate((-1.63, -1.75, -1.87)):
        r = 0.017 - k * 0.002
        z = top + r
        xe = -1.41 - k * 0.03
        p.pipe([(x, 0.32, z), (x, -0.2 - k * 0.02, z), (xe, -0.25, z), (xe, -0.25, 0.3)], r, "Rubber", segments=10, bend=0.12)
    with p.bevel(0.015):
        p.prism([(-0.15, top), (-0.06, top + 0.045), (0.06, top + 0.045), (0.15, top)], -1.97, -1.5, "HazardBlack", plane="YZ",
                offset=(0, 0.1, 0))
    return p.build(bevel=0.004)


# ───────────────────────── 텍스처 굽기 ─────────────────────────

BEVEL_MARK = "__BevelMark"


def apply_modifiers(obj: bpy.types.Object) -> None:
    """베벨을 적용하고 삼각형으로 나눈다. 굽기와 Unity가 같은 삼각형, 같은 탄젠트를 쓰게 하려는 것이다.
    베벨이 만든 굴림 면은 표시용 재질로 받아 낸 뒤, 면 모서리 속성 edge_band(1)로 옮기고 이웃 면의 재질로 되돌린다."""
    bevel = obj.modifiers.get("Bevel")
    mark = -1
    if bevel is not None:
        marker = bpy.data.materials.get(BEVEL_MARK) or bpy.data.materials.new(BEVEL_MARK)
        obj.data.materials.append(marker)
        mark = len(obj.data.materials) - 1
        bevel.material = mark
    tri = obj.modifiers.new("Triangulate", "TRIANGULATE")
    tri.quad_method = "BEAUTY"
    tri.ngon_method = "BEAUTY"
    tri.keep_custom_normals = True
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)
    old = obj.data
    obj.modifiers.clear()
    obj.data = mesh
    mesh.name = obj.name
    bpy.data.meshes.remove(old)
    if mark >= 0:
        mark_bevel_faces(mesh, mark)


def mark_bevel_faces(mesh: bpy.types.Mesh, mark: int) -> None:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    band = [f.material_index == mark for f in bm.faces]
    # 굴림 면의 재질을 이웃한 원래 면에서 물려받는다(굴림 면끼리는 번져 나간다).
    pending = [f for f in bm.faces if f.material_index == mark]
    while pending:
        rest = []
        for f in pending:
            src = None
            for e in f.edges:
                for o in e.link_faces:
                    if o is not f and o.material_index != mark:
                        src = o.material_index
                        break
                if src is not None:
                    break
            if src is None:
                rest.append(f)
            else:
                f.material_index = src
        if len(rest) == len(pending):
            for f in rest:
                f.material_index = 0
            break
        pending = rest
    bm.to_mesh(mesh)
    bm.free()
    attr = mesh.attributes.new("edge_band", "FLOAT", "CORNER")
    values = [0.0] * len(mesh.loops)
    for poly in mesh.polygons:
        if band[poly.index]:
            for li in poly.loop_indices:
                values[li] = 1.0
    attr.data.foreach_set("value", values)
    mesh.materials.pop(index=mark)


def select_only(obj: bpy.types.Object) -> None:
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def unwrap(obj: bpy.types.Object, size: int) -> None:
    select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=4.0 / size, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def new_image(name: str, size: int, color: bool) -> bpy.types.Image:
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return img


def route(obj: bpy.types.Object, pass_name: str, image: bpy.types.Image) -> None:
    """obj의 모든 재질에서 굽기 대상 이미지와 출력 연결을 pass_name에 맞춘다."""
    for m in obj.data.materials:
        w = WEAR[m.name]
        g: Graph = w["graph"]
        w["target"].image = image
        g.N.active = w["target"]
        for link in list(w["out"].inputs["Surface"].links):
            g.L.remove(link)
        for link in list(w["emission"].inputs["Color"].links):
            g.L.remove(link)
        if pass_name == "normal":
            g.L.new(w["bsdf"].outputs[0], w["out"].inputs["Surface"])
            continue
        src = w[pass_name]
        if src is None:
            w["emission"].inputs["Color"].default_value = (0, 0, 0, 1)
        elif isinstance(src, bpy.types.NodeSocket):
            g.L.new(src, w["emission"].inputs["Color"])
        else:
            w["emission"].inputs["Color"].default_value = (src, src, src, 1)
        w["emission"].inputs["Strength"].default_value = 1.0
        g.L.new(w["emission"].outputs[0], w["out"].inputs["Surface"])


def use_mask(obj: bpy.types.Object, mask: bpy.types.Image | None) -> None:
    """마스크 소비 지점을 구운 마스크 이미지(또는 다시 광선 추적 노드)에 잇는다."""
    for m in obj.data.materials:
        w = WEAR[m.name]
        g: Graph = w["graph"]
        for r in (w["r_grime"], w["r_edge"]):
            for link in list(r.inputs[0].links):
                g.L.remove(link)
        if mask is None:
            g.L.new(w["grime_raw"], w["r_grime"].inputs[0])
            g.L.new(w["edge_raw"], w["r_edge"].inputs[0])
        else:
            w["mask_tex"].image = mask
            g.L.new(w["mask_sep"].outputs[0], w["r_grime"].inputs[0])
            g.L.new(w["mask_sep"].outputs[1], w["r_edge"].inputs[0])


def bake(pass_type: str, samples: int, margin: int) -> None:
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.margin = margin
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True
    sc.render.bake.target = "IMAGE_TEXTURES"
    if pass_type == "NORMAL":
        sc.render.bake.normal_space = "TANGENT"
    bpy.ops.object.bake(type=pass_type)


def pixels(img: bpy.types.Image) -> np.ndarray:
    arr = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    return arr.reshape(-1, 4)


def save_png(img: bpy.types.Image, path: str) -> None:
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def bake_object(obj: bpy.types.Object, tex_dir: str, tex_scale: float) -> dict[str, str]:
    """사용감 텍스처를 굽고, 오브젝트 재질을 구운 텍스처를 쓰는 재질 하나로 바꾼다. 저장한 파일 경로를 돌려준다."""
    name = obj.name
    size = max(128, int(TEXTURE_SIZE.get(name, 512) * tex_scale))
    margin = max(4, size // 128)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    for o in sc.objects:
        o.hide_render = o is not obj
    apply_modifiers(obj)
    unwrap(obj, size)
    select_only(obj)
    t0 = time.time()

    mask = new_image(f"{name}_Mask", size, False)
    use_mask(obj, None)
    route(obj, "mask", mask)
    bake("EMIT", 16, margin)
    use_mask(obj, mask)

    images = {}
    for pass_name, color in (("albedo", True), ("rough", False), ("metal", False)):
        img = new_image(f"{name}_{pass_name}", size, color)
        route(obj, pass_name, img)
        bake("EMIT", 4, margin)
        images[pass_name] = img
    has_emit = any(WEAR[m.name]["emit"] is not None for m in obj.data.materials)
    if has_emit:
        img = new_image(f"{name}_emit", size, True)
        route(obj, "emit", img)
        bake("EMIT", 4, margin)
        images["emit"] = img
    normal = new_image(f"{name}_normal", size, False)
    route(obj, "normal", normal)
    bake("NORMAL", 4, margin)
    images["normal"] = normal

    os.makedirs(tex_dir, exist_ok=True)
    files = {}
    files["BaseColor"] = os.path.join(tex_dir, f"{name}_BaseColor.png")
    save_png(images["albedo"], files["BaseColor"])
    # 금속성(R)과 부드러움(A) 합치기
    metal = pixels(images["metal"])[:, 0]
    rough = pixels(images["rough"])[:, 0]
    ms = np.zeros((metal.shape[0], 4), dtype=np.float32)
    ms[:, 0] = metal
    ms[:, 1] = metal
    ms[:, 2] = metal
    ms[:, 3] = 1.0 - rough
    ms_img = bpy.data.images.new(f"{name}_ms", size, size, alpha=True, float_buffer=False)
    ms_img.colorspace_settings.name = "Non-Color"
    ms_img.alpha_mode = "STRAIGHT"
    ms_img.pixels.foreach_set(ms.ravel())
    files["MetallicSmoothness"] = os.path.join(tex_dir, f"{name}_MetallicSmoothness.png")
    save_png(ms_img, files["MetallicSmoothness"])
    files["Normal"] = os.path.join(tex_dir, f"{name}_Normal.png")
    save_png(images["normal"], files["Normal"])
    if has_emit:
        files["Emission"] = os.path.join(tex_dir, f"{name}_Emission.png")
        save_png(images["emit"], files["Emission"])
    if os.environ.get("MM_DEBUG"):
        save_png(mask, os.path.join(tex_dir, f"{name}_DebugMask.png"))
    for img in (mask, ms_img, *images.values()):
        bpy.data.images.remove(img)

    # 구운 텍스처를 쓰는 재질 하나로 바꾼다(재질 이름 = 부품 이름).
    baked = baked_material(name, files)
    obj.data.materials.clear()
    obj.data.materials.append(baked)
    obj.data.polygons.foreach_set("material_index", [0] * len(obj.data.polygons))
    print(f"[make_mechanisms]   {name}: {size}px 텍스처 굽기 {time.time() - t0:.1f}초")
    return files


def baked_material(name: str, files: dict[str, str]) -> bpy.types.Material:
    """구운 텍스처를 쓰는 재질(미리보기와 FBX 재질 이름용). Unity는 이 이름으로 M_부품 머티리얼을 찾는다."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])

    def tex(key, color):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(files[key], check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        return node

    nt.links.new(tex("BaseColor", True).outputs["Color"], bsdf.inputs["Base Color"])
    ms = tex("MetallicSmoothness", False)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(ms.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[0], bsdf.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(ms.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("Normal", False).outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if "Emission" in files:
        nt.links.new(tex("Emission", True).outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = EMISSION_SCALE
    return mat


# ───────────────────────── 내보내기 ─────────────────────────

def export_fbx(obj: bpy.types.Object, out_dir: str) -> str:
    select_only(obj)
    path = os.path.join(out_dir, f"{obj.name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=True,
        mesh_smooth_type="OFF",  # 베벨이 만든 사용자 노멀을 그대로 내보낸다
        use_tspace=True,
        path_mode="STRIP",
        embed_textures=False,
        add_leaf_bones=False,
    )
    return path


# 부품 원점이 실제로 놓이는 높이(m). 바닥 흙이 얼마나 묻을지 정한다.
GROUND_Z = {"bay_floor": 5.0, "hatch_door": 1.8, "lever_base": 1.18, "lever_handle": 1.18, "strut_body": 0.8, "strut_rod": 1.55,
            **{f"gear_t{n}": 1.1 for n in GEARS}}

BUILDERS = {
    **{f"gear_t{n}": (lambda n=n: make_gear(n)) for n in GEARS},
    "hatch_door": make_hatch_door, "strut_body": make_strut_body, "strut_rod": make_strut_rod,
    "lever_base": make_lever_base, "lever_handle": make_lever_handle,
    "machine_housing": make_machine_housing, "control_console": make_control_console, "bay_floor": make_bay_floor,
}


def build_all(names=None, bake_dir: str | None = None, tex_scale: float = 1.0) -> list[bpy.types.Object]:
    """부품을 만든다. bake_dir를 주면 부품마다 텍스처를 굽는다."""
    reset_scene()
    objects = []
    for name, builder in BUILDERS.items():
        if names and name not in names:
            continue
        obj = builder()
        obj["ground_z"] = GROUND_Z.get(name, 0.0)  # 사용감 셰이더의 바닥 흙 높이 기준
        if bake_dir is not None:
            bake_object(obj, bake_dir, tex_scale)
        objects.append(obj)
    for o in objects:
        o.hide_render = False
    return objects


def main() -> None:
    args = parse_args()
    out_dir = os.path.abspath(args.out)
    tex_dir = os.path.join(out_dir, "Textures")
    os.makedirs(out_dir, exist_ok=True)
    names = [n for n in args.only.split(",") if n] or None
    t0 = time.time()
    objects = build_all(names, None if args.no_bake else tex_dir, args.tex_scale)
    for obj in objects:
        path = export_fbx(obj, out_dir)
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons) if not obj.modifiers else -1
        dims = obj.dimensions
        mats = ",".join(m.name for m in obj.data.materials)
        print(f"[make_mechanisms] {os.path.basename(path)}  tris={tris}  size=({dims.x:.3f}, {dims.y:.3f}, {dims.z:.3f})  mats={mats}")
    print(f"[make_mechanisms] 완료: {len(objects)}개 -> {out_dir} ({time.time() - t0:.0f}초)")


if __name__ == "__main__":
    main()
