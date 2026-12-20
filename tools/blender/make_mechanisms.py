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
    "Hull":            dict(color=(0.115, 0.125, 0.135), metal=0.15, rough=0.5, kind="paint", wear=1.0, rust=1.0),
    "HullLight":       dict(color=(0.27, 0.265, 0.24), metal=0.1, rough=0.55, kind="paint", wear=1.15, rust=0.8),
    "AccentOrange":    dict(color=(0.5, 0.15, 0.025), metal=0.05, rough=0.5, kind="paint", wear=1.15, rust=0.9),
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
    "EmissiveAmber":   dict(color=(0.08, 0.04, 0.01), metal=0.0, rough=0.3, kind="emit", wear=0.5, rust=0.0, emit=(1.0, 0.45, 0.05, 5.0)),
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
    ao.inputs["Distance"].default_value = 0.3
    grime_raw = g.mr(ao.outputs["AO"], 0.97, 0.4)
    bevel = g.new("ShaderNodeBevel", samples=8)
    bevel.inputs["Radius"].default_value = 0.012
    dot = g.new("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.set(dot.inputs[0], bevel.outputs["Normal"])
    g.set(dot.inputs[1], geo.outputs["Normal"])
    edge_raw = g.mr(dot.outputs["Value"], 0.985, 0.8)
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

    # 공통 잡음
    n_chip = g.noise(pos, 16.0, 10.0, 0.7)
    n_big = g.noise(pos, 1.8, 4.0, 0.55)
    n_fine = g.noise(pos, 55.0, 6.0, 0.6)
    n_streak = g.noise(g.mapping(pos, scale=(4.0, 4.0, 0.22)), 2.5, 8.0, 0.6)
    vertical = g.inv(g.math("ABSOLUTE", nz))
    up = g.mr(nz, 0.55, 0.95)
    convex = g.mul(edge, g.inv(g.mul(grime, 1.5)))
    streak = g.mul(g.mul(g.mr(n_streak, 0.52, 0.7), vertical), wear)
    dust = g.mul(up, g.mr(g.add(g.mul(n_big, 0.6), g.mul(n_fine, 0.4)), 0.38, 0.62))
    vor = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.set(vor.inputs["Vector"], g.mapping(pos, scale=(1.0, 1.0, 1.0), rot=(0.3, 0.7, 0.2)))
    vor.inputs["Scale"].default_value = 9.0
    scratch = g.mul(g.mr(vor.outputs["Distance"], 0.0035, 0.0), g.mul(g.mr(n_big, 0.55, 0.68), wear))
    rust_src = g.add(g.add(g.mul(grime, 0.55), g.mul(streak, 0.3)), g.add(g.mul(g.sub(n_chip, 0.5), 0.7), g.mul(g.sub(n_big, 0.5), 0.6)))
    rust = g.mul(g.mr(rust_src, 0.6, 0.78), rust_amt)

    grime_col = (0.03, 0.026, 0.021)
    dust_col = (0.3, 0.27, 0.23)
    rust_col = g.mixc(n_fine, (0.2, 0.075, 0.025), (0.09, 0.04, 0.018))
    emit_col = None
    height = g.mul(n_fine, 0.00012)

    if kind in ("paint", "decal"):
        if kind == "paint":
            chip = g.mul(g.mr(g.add(g.add(g.mul(convex, 1.15), g.mul(g.sub(n_chip, 0.5), 0.9)), g.mul(g.sub(n_big, 0.5), 0.6)), 0.56, 0.6), wear)
            under = g.mixc(n_fine, (0.36, 0.36, 0.37), (0.24, 0.24, 0.25))   # 벗겨진 밑바탕 금속
        else:  # 도장 글씨: 벗겨지면 밑의 선체색이 드러난다
            chip = g.mr(g.add(g.mul(g.sub(n_chip, 0.5), 1.2), g.mul(g.sub(n_big, 0.5), 0.8)), 0.12, 0.2)
            under = MATERIALS["Hull"]["color"]
        c = g.mixc(n_big, scaled(base, 0.78), scaled(base, 1.12))
        c = g.mixc(g.mul(streak, 0.9), c, (0.045, 0.035, 0.025))
        c = g.mixc(g.mul(grime, 0.92), c, grime_col)
        c = g.mixc(rust, c, rust_col)
        c = g.mixc(g.mul(dust, 0.5), c, dust_col)
        c = g.mixc(g.mul(scratch, 0.7), c, (0.4, 0.4, 0.41))
        c = g.mixc(chip, c, under)
        bare = 1.0 if kind == "paint" else MATERIALS["Hull"]["metal"]
        metal = g.mixf(chip, spec["metal"], bare)
        metal = g.mixf(g.mul(scratch, 0.7), metal, 1.0)
        metal = g.mul(metal, g.inv(g.add(rust, g.mul(grime, 0.5))))
        rough = g.add(spec["rough"], g.add(g.mul(grime, 0.25), g.add(g.mul(dust, 0.2), g.mul(g.sub(n_fine, 0.5), 0.12))))
        rough = g.add(rough, g.mul(streak, 0.1))
        rough = g.mixf(chip, rough, 0.36)
        rough = g.mixf(rust, rough, 0.88)
        # 도장 두께: 벗겨진 곳은 낮고, 녹은 울퉁불퉁하다
        height = g.add(height, g.mul(g.inv(chip), 0.0005))
        height = g.add(height, g.mul(g.mul(rust, n_chip), 0.0004))
        height = g.sub(height, g.mul(scratch, 0.0002))
    elif kind == "metal":
        c = g.mixc(n_big, scaled(base, 0.8), scaled(base, 1.1))
        c = g.mixc(g.mul(convex, 0.85), c, scaled(base, 1.6) if base[0] > 0.2 else (0.32, 0.32, 0.33))  # 닳아 반짝이는 모서리
        c = g.mixc(g.mul(streak, 0.6), c, (0.05, 0.042, 0.03))
        c = g.mixc(g.mul(grime, 0.9), c, (0.018, 0.016, 0.013))   # 기름때
        c = g.mixc(rust, c, rust_col)
        c = g.mixc(g.mul(dust, 0.4), c, dust_col)
        metal = g.mul(spec["metal"], g.inv(g.add(rust, g.mul(dust, 0.5))))
        rough = g.add(spec["rough"], g.add(g.mul(g.sub(n_fine, 0.5), 0.16), g.add(g.mul(streak, 0.15), g.mul(dust, 0.3))))
        rough = g.sub(rough, g.mul(convex, 0.14))
        rough = g.mixf(g.mul(grime, 0.8), rough, 0.3)   # 기름은 번들거린다
        rough = g.mixf(rust, rough, 0.85)
        height = g.add(height, g.mul(g.mul(rust, n_chip), 0.0004))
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
        self.face_mats: list[str] = []  # bm 면 순서대로 재질 이름

    # 조각 추가: 함수가 bm에 기하를 넣으면, 새로 생긴 면에 재질을 붙인다.
    def _add(self, mat: str, build) -> None:
        before = len(self.bm.faces)
        build(self.bm)
        self.bm.faces.ensure_lookup_table()
        self.face_mats.extend([mat] * (len(self.bm.faces) - before))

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
        mats = [mat_override or (names[f.material_index] if f.material_index < len(names) else names[0]) for f in tmp.faces]
        tmp.to_mesh(mesh)
        tmp.free()
        before = len(self.bm.faces)
        self.bm.from_mesh(mesh)
        self.face_mats.extend(mats[: len(self.bm.faces) - before])
        bpy.data.meshes.remove(mesh)
        bpy.data.objects.remove(obj)

    def build(self, bevel=0.006, segments=2, angle=40.0) -> bpy.types.Object:
        mesh = bpy.data.meshes.new(self.name)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        order: list[str] = []
        for m in self.face_mats:
            if m not in order:
                order.append(m)
        for m in order:
            mesh.materials.append(bpy.data.materials[m])
        self.bm.faces.ensure_lookup_table()
        for f, m in zip(self.bm.faces, self.face_mats):
            f.material_index = order.index(m)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        if bevel > 0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel
            mod.segments = segments
            mod.limit_method = "ANGLE"
            mod.angle_limit = math.radians(angle)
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
        rings.append([bm.verts.new(pt + (nrm * math.cos(2 * math.pi * s / segments) + bin_ * math.sin(2 * math.pi * s / segments)) * radius)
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



# ───────────────────────── 해치와 피스톤 ─────────────────────────

def rivet_row(p: Part, a, b, n, normal, size=0.007, mat="DarkMetal"):
    a, b = Vector(a), Vector(b)
    for k in range(n):
        hex_bolt(p, a.lerp(b, k / max(1, n - 1)), normal=normal, size=size, mat=mat)


def make_hatch_door() -> bpy.types.Object:
    """경첩선(원점)에서 아래(-Z)로 매달린 두꺼운 장갑 해치. 앞면은 +Y."""
    w, h, t = 1.6, 1.4, 0.08
    p = Part("hatch_door")
    p.chamfer_box((0, 0, -h / 2 - 0.005), (w, t, h - 0.01), 0.025, "Hull", axis="Y")
    fy = t / 2
    # 테두리 장갑(밝은 도장) — 위·아래·양옆, 모서리를 깎은 두꺼운 판
    p.chamfer_box((0, fy + 0.016, -0.075), (w - 0.02, 0.032, 0.13), 0.02, "HullLight")
    p.chamfer_box((0, fy + 0.016, -h + 0.12), (w - 0.02, 0.032, 0.22), 0.02, "HullLight")
    for sx in (-1, 1):
        p.chamfer_box((sx * (w / 2 - 0.07), fy + 0.016, -h / 2 - 0.02), (0.12, 0.032, h - 0.37), 0.02, "HullLight")
    # 가운데 주황 장갑판 2장(두껍게, 모따기)
    for zc, hh in ((-0.43, 0.46), (-0.95, 0.44)):
        p.chamfer_box((0, fy + 0.02, zc), (w - 0.36, 0.04, hh), 0.045, "AccentOrange")
        p.box((0, fy + 0.041, zc + hh / 2 - 0.06), (w - 0.6, 0.004, 0.012), "DarkMetal")   # 판 홈
        p.box((0, fy + 0.041, zc - hh / 2 + 0.06), (w - 0.6, 0.004, 0.012), "DarkMetal")
    # 세로 등뼈 보강재와 볼트
    p.chamfer_box((0, fy + 0.045, -0.69), (0.12, 0.05, 1.04), 0.03, "DarkMetal")
    rivet_row(p, (0, fy + 0.071, -0.22), (0, fy + 0.071, -1.15), 7, "Y", size=0.009, mat="BareMetal")
    # 도장 글씨
    p.text("07", 0.2, (-0.42, fy + 0.04, -0.43), "+Y", "Decal")
    p.text("HYD-ASSIST", 0.035, (0.42, fy + 0.04, -0.27), "+Y", "Decal")
    p.text("KEEP CLEAR", 0.05, (0.42, fy + 0.04, -0.95), "+Y", "DecalRed")
    # 아래 경고 띠
    stripe_z = -h + 0.12
    n = 12
    seg = (w - 0.1) / n
    for k in range(n):
        x0 = -w / 2 + 0.05 + k * seg
        pts = [(x0, stripe_z - 0.07), (x0 + seg, stripe_z - 0.07), (x0 + seg + 0.06, stripe_z + 0.07), (x0 + 0.06, stripe_z + 0.07)]
        p.prism(pts, fy + 0.03, fy + 0.036, "HazardYellow" if k % 2 == 0 else "HazardBlack", plane="XZ")
    # 손잡이 2개(굵은 관을 U자로)
    for x in (-0.5, 0.5):
        y0 = fy + 0.032
        p.pipe([(x - 0.1, y0, -h + 0.3), (x - 0.1, y0 + 0.07, -h + 0.3), (x + 0.1, y0 + 0.07, -h + 0.3), (x + 0.1, y0, -h + 0.3)],
               0.014, "BareMetal", segments=12, bend=0.03)
        for sx in (-0.1, 0.1):
            p.chamfer_box((x + sx, y0 + 0.006, -h + 0.3), (0.05, 0.012, 0.05), 0.01, "DarkMetal")
    # 경첩 너클(문 쪽). 하우징 쪽 너클은 이 사이(x 0, ±0.4, ±0.8)에 있다.
    for x in (-0.6, -0.2, 0.2, 0.6):
        p.cyl((x, 0.0, 0.0), 0.045, 0.17, "DarkMetal", axis="X", segments=24)
        p.box((x, 0.0, -0.05), (0.17, 0.06, 0.06), "DarkMetal")
        p.cyl((x, 0.0, 0.0), 0.05, 0.02, "BareMetal", axis="X", segments=24, rot=Matrix.Translation((0.075, 0, 0)))
    # 잠금장치 + 발광 줄
    p.chamfer_box((0, fy + 0.05, -h + 0.23), (0.38, 0.06, 0.12), 0.02, "DarkMetal")
    p.box((0, fy + 0.081, -h + 0.23), (0.26, 0.004, 0.02), "EmissiveCyan")
    # 피스톤 장착 브래킷: 문 양옆 바깥으로, 경첩에서 0.25 아래
    for sx in (-1, 1):
        p.chamfer_box((sx * (w / 2 + 0.035), 0, -0.25), (0.07, 0.06, 0.12), 0.012, "DarkMetal", axis="X")
        p.cyl((sx * (w / 2 + 0.06), 0, -0.25), 0.017, 0.03, "BareMetal", axis="X", segments=14)
    # 뒷면 보강 리브(열렸을 때 아래에서 보인다)
    for z in (-0.35, -0.75, -1.15):
        p.chamfer_box((0, -t / 2 - 0.02, z), (w - 0.2, 0.04, 0.07), 0.012, "DarkMetal", axis="X")
    # 테두리 리벳
    for sx in (-1, 1):
        rivet_row(p, (sx * (w / 2 - 0.07), fy + 0.034, -0.2), (sx * (w / 2 - 0.07), fy + 0.034, -h + 0.28), 8, "Y", size=0.008)
    rivet_row(p, (-w / 2 + 0.15, fy + 0.034, -0.075), (w / 2 - 0.15, fy + 0.034, -0.075), 10, "Y", size=0.008)
    return p.build(bevel=0.005, segments=2)


def make_strut_body() -> bpy.types.Object:
    p = Part("strut_body")
    p.cyl((0, 0, 0), 0.022, 0.035, "BareMetal", axis="X", segments=18)     # 장착 눈
    p.box((0, 0, 0.03), (0.035, 0.03, 0.05), "DarkMetal")
    p.cyl((0, 0, 0.33), 0.028, 0.54, "DarkMetal", segments=24)             # 실린더
    p.cyl((0, 0, 0.07), 0.032, 0.04, "BareMetal", segments=24)             # 아래 칼라
    p.cyl((0, 0, 0.6), 0.033, 0.035, "BareMetal", segments=24)             # 끝 캡(막대 실)
    p.cyl((0, 0, 0.22), 0.0295, 0.03, "HazardYellow", segments=24)         # 표식 띠
    p.cyl((0, 0, 0.45), 0.0295, 0.012, "AccentOrange", segments=24)
    p.pipe([(0.03, 0, 0.1), (0.045, 0, 0.12), (0.045, 0, 0.5), (0.03, 0, 0.56)], 0.006, "Rubber", segments=8, bend=0.02)  # 유압 호스
    return p.build(bevel=0.0018, segments=2)


def make_strut_rod() -> bpy.types.Object:
    p = Part("strut_rod")
    p.cyl((0, 0, 0), 0.02, 0.035, "BareMetal", axis="X", segments=16)
    p.box((0, 0, 0.03), (0.03, 0.028, 0.05), "DarkMetal")
    p.cyl((0, 0, 0.31), 0.012, 0.56, "BareMetal", segments=18)
    return p.build(bevel=0.001, segments=2)


# ───────────────────────── 레버 ─────────────────────────

def make_lever_base() -> bpy.types.Object:
    p = Part("lever_base")
    p.chamfer_box((0, 0, -0.15), (0.24, 0.36, 0.06), 0.02, "Hull", axis="Z")   # 받침판
    p.box((0, 0, -0.105), (0.17, 0.3, 0.03), "DarkMetal")                         # 홈 판
    for sx in (-1, 1):
        p.box((sx * 0.055, 0, -0.06), (0.03, 0.3, 0.06), "Hull")                   # 가이드 레일
        p.chamfer_box((sx * 0.1, 0, -0.03), (0.035, 0.13, 0.13), 0.025, "HullLight", axis="X")  # 축 귀
        hex_bolt(p, (sx * 0.12, 0, 0), normal="X", size=0.013)
    p.cyl((0, 0, 0), 0.018, 0.24, "BareMetal", axis="X", segments=16)  # 회전축
    p.box((0.075, -0.14, -0.088), (0.03, 0.03, 0.006), "EmissiveCyan")
    p.box((0.075, 0.14, -0.088), (0.03, 0.03, 0.006), "AccentOrange")
    for x, y in ((-0.1, -0.15), (0.1, -0.15), (-0.1, 0.15), (0.1, 0.15)):
        hex_bolt(p, (x, y, -0.118), size=0.009)
    return p.build(bevel=0.003, segments=2)


def make_lever_handle() -> bpy.types.Object:
    p = Part("lever_handle")
    p.chamfer_box((0, 0, 0), (0.07, 0.06, 0.08), 0.015, "DarkMetal", axis="X")   # 축 블록
    p.cyl((0, 0, 0.22), 0.015, 0.4, "BareMetal", segments=16)                      # 자루
    p.cyl((0, 0, 0.47), 0.027, 0.14, "Rubber", segments=20)                        # 고무 그립
    for k in range(5):
        p.cyl((0, 0, 0.415 + k * 0.027), 0.029, 0.008, "Rubber", segments=20)
    p.cyl((0, 0, 0.555), 0.031, 0.03, "AccentOrange", segments=20)                 # 끝 캡
    p.cyl((0, 0, 0.405), 0.023, 0.012, "BareMetal", segments=20)
    return p.build(bevel=0.002, segments=2)


# ───────────────────────── 함체 ─────────────────────────

def hazard_band(p: Part, x0, x1, z, height, y, vertical=False, n_per_m=9):
    """앞면(+Y)에 붙는 노랑/검정 사선 띠."""
    length = (x1 - x0)
    n = max(2, int(abs(length) * n_per_m))
    seg = length / n
    s = 0.04
    for k in range(n):
        a = x0 + k * seg
        if not vertical:
            pts = [(a, z - height / 2), (a + seg, z - height / 2), (a + seg + s, z + height / 2), (a + s, z + height / 2)]
        else:  # x0~x1은 z 범위, z는 x 위치로 해석
            pts = [(z - height / 2, a), (z + height / 2, a + s), (z + height / 2, a + seg + s), (z - height / 2, a + seg)]
        p.prism(pts, y, y + 0.008, "HazardYellow" if k % 2 == 0 else "HazardBlack", plane="XZ")


def vent(p: Part, center_x, center_z, y_face, width, height, normal_sign=1):
    """앞면(±Y)에 붙는 통풍 그릴."""
    d = 0.03 * normal_sign
    p.chamfer_box((center_x, y_face + d / 2, center_z), (width, abs(d), height), 0.012, "DarkMetal")
    n = int(height / 0.035)
    for k in range(n):
        z = center_z - height / 2 + 0.02 + k * (height - 0.04) / max(1, n - 1)
        p.box((center_x, y_face + d + 0.004 * normal_sign, z), (width - 0.04, 0.012, 0.014), "Hull",
              rot=Matrix.Rotation(math.radians(30), 4, "X"))


def side_vent(p: Part, x_face, center_y, center_z, depth, height, sign):
    """옆면(±X)에 붙는 통풍 그릴."""
    p.chamfer_box((x_face + sign * 0.015, center_y, center_z), (0.03, depth, height), 0.012, "DarkMetal", axis="X")
    n = int(height / 0.035)
    for k in range(n):
        z = center_z - height / 2 + 0.02 + k * (height - 0.04) / max(1, n - 1)
        p.box((x_face + sign * 0.032, center_y, z), (0.012, depth - 0.04, 0.014), "Hull",
              rot=Matrix.Rotation(math.radians(30 * sign), 4, "Y"))


def make_machine_housing() -> bpy.types.Object:
    """앞면 바닥 중앙이 원점. 몸통은 -Y(깊이 1.2), 폭 2.4, 높이 2.2. 개구부 x ±0.8, z 0.4~1.8."""
    W, H, D = 2.4, 2.2, 1.2
    p = Part("machine_housing")
    # 받침대: 바닥 프레임, 모따기한 받침, 모서리 고정 발판
    p.box((0, -D / 2, 0.06), (W + 0.1, D + 0.1, 0.12), "DarkMetal")
    p.chamfer_box((0, -D / 2 - 0.02, 0.26), (W, D - 0.04, 0.28), 0.05, "Hull", axis="X")
    p.box((0, -0.03, 0.2), (W - 0.3, 0.06, 0.1), "DarkMetal")
    for sx in (-1, 1):
        for y in (0.04, -D - 0.04):
            p.chamfer_box((sx * 1.26, y, 0.03), (0.26, 0.26, 0.06), 0.04, "DarkMetal", axis="Z")
            for bx, by in ((-0.08, -0.08), (0.08, -0.08), (-0.08, 0.08), (0.08, 0.08)):
                hex_bolt(p, (sx * 1.26 + bx, y + by, 0.065), size=0.016)
    # 벽과 지붕
    p.box((-(W / 2 - 0.05), -D / 2, 1.2), (0.1, D, 1.6), "Hull")
    p.box((W / 2 - 0.05, -D / 2, 1.2), (0.1, D, 1.6), "Hull")
    p.box((0, -D + 0.05, 1.2), (W, 0.1, 1.6), "Hull")
    p.chamfer_box((0, -D / 2, 2.13), (W + 0.06, D + 0.06, 0.16), 0.05, "Hull", axis="X")
    # 모서리 기둥(두꺼운 장갑 기둥 4개)
    for sx in (-1, 1):
        for y in (-0.02, -D + 0.02):
            p.chamfer_box((sx * 1.19, y, 1.24), (0.2, 0.2, 2.36), 0.05, "Hull", axis="Z")
            p.chamfer_box((sx * 1.19, y, 0.55), (0.23, 0.23, 0.12), 0.05, "DarkMetal", axis="Z")
            p.chamfer_box((sx * 1.19, y, 2.0), (0.23, 0.23, 0.08), 0.05, "DarkMetal", axis="Z")
    # 앞면 틀: 두꺼운 문설주와 상인방(모따기), 위에 비스듬한 차양 장갑
    p.chamfer_box((-0.99, -0.08, 1.1), (0.38, 0.16, 1.44), 0.03, "HullLight", axis="Z")
    p.chamfer_box((0.99, -0.08, 1.1), (0.38, 0.16, 1.44), 0.03, "HullLight", axis="Z")
    p.chamfer_box((0, -0.08, 2.0), (2.18, 0.16, 0.4), 0.04, "HullLight", axis="X")
    p.box((0, -0.05, 0.37), (W - 0.2, 0.1, 0.06), "DarkMetal")
    p.prism([(0.0, 2.1), (0.12, 2.15), (0.12, 2.2), (0.0, 2.26)], -1.1, 1.1, "Hull", plane="YZ")
    # 하우징 쪽 경첩 너클과 경첩 핀(문 너클 사이)
    for x in (-0.8, -0.4, 0.0, 0.4, 0.8):
        p.cyl((x, 0.04, 1.8), 0.045, 0.2 if abs(x) < 0.7 else 0.08, "DarkMetal", axis="X", segments=24)
        p.box((x, 0.0, 1.84), (0.2 if abs(x) < 0.7 else 0.08, 0.09, 0.07), "DarkMetal")
    p.cyl((0, 0.04, 1.8), 0.016, 1.74, "BareMetal", axis="X", segments=12)
    # 틀 안쪽 테 (개구부 깊이감)
    p.box((-0.82, -0.3, 1.1), (0.04, 0.5, 1.4), "DarkMetal")
    p.box((0.82, -0.3, 1.1), (0.04, 0.5, 1.4), "DarkMetal")
    p.box((0, -0.3, 1.82), (1.68, 0.5, 0.04), "DarkMetal")
    p.box((0, -0.3, 0.38), (1.68, 0.5, 0.04), "DarkMetal")
    # 경고 띠: 개구부 양옆
    for x in (-0.86, 0.86):
        hazard_band(p, 0.42, 1.74, x, 0.06, 0.0, vertical=True)
    # 상인방: 발광 줄, 도장 글씨, 명판
    p.box((0, 0.006, 2.075), (1.3, 0.012, 0.022), "EmissiveCyan")
    p.text("MECH BAY 07", 0.075, (0.25, 0.0, 2.0), "+Y", "Decal")
    p.chamfer_box((-0.72, 0.01, 2.0), (0.36, 0.02, 0.12), 0.01, "DarkMetal")
    p.text("DANGER  MOVING PARTS", 0.022, (-0.72, 0.02, 2.0), "+Y", "HazardYellow")
    # 네온 표지(사이버펑크): 오른쪽 앞 기둥(Blender -X = Unity 오른쪽, 조작대 쪽)에 세로 네온관
    p.cyl((-1.19, 0.095, 1.25), 0.012, 1.3, "EmissiveMagenta", segments=12)
    for z in (0.62, 1.25, 1.88):
        p.chamfer_box((-1.19, 0.09, z), (0.06, 0.03, 0.03), 0.008, "DarkMetal")
    p.text("07", 0.14, (1.19, 0.08, 1.55), "+Y", "Decal")
    # 앞면 양옆 통풍 그릴 (피스톤 아래쪽)
    for x in (-1.0, 1.0):
        vent(p, x, 0.62, 0.0, 0.22, 0.28)
    # 옆면: 덧댄 장갑판, 보강 리브, 그릴, 볼트
    for sx in (-1, 1):
        xf = sx * W / 2
        p.chamfer_box((xf + sx * 0.02, -0.4, 1.3), (0.04, 0.5, 1.25), 0.03, "HullLight", axis="X")
        p.chamfer_box((xf + sx * 0.02, -0.9, 1.72), (0.04, 0.42, 0.5), 0.03, "HullLight", axis="X")
        side_vent(p, xf, -0.9, 0.98, 0.42, 0.5, sx)
        for z in (0.62, 1.95):
            p.chamfer_box((xf + sx * 0.03, -D / 2, z), (0.06, D - 0.3, 0.07), 0.015, "DarkMetal", axis="Y")
        for y, z in ((-0.2, 0.75), (-0.2, 1.85), (-0.6, 0.75), (-0.6, 1.85)):
            hex_bolt(p, (xf + sx * 0.042, y, z), normal="X", size=0.016)
    p.text("B-07", 0.18, (W / 2 + 0.041, -0.4, 1.35), "+X", "Decal")
    p.text("NO STEP", 0.05, (-W / 2 - 0.041, -0.4, 1.75), "-X", "DecalRed")
    # 오른쪽(Blender -X) 굵은 배관: 바닥에서 올라와 지붕 위로 꺾여 들어간다
    for y, r in ((-0.38, 0.05), (-0.6, 0.036)):
        x = -(W / 2 + 0.13)
        p.pipe([(x, y, 0.0), (x, y, 2.32), (-0.85, y, 2.32), (-0.85, y, 2.15)], r, "BareMetal", segments=18, bend=0.14)
        for z in (0.45, 1.0, 1.55):
            p.chamfer_box((x + 0.06, y, z), (0.14, r * 2.8, 0.05), 0.01, "DarkMetal", axis="X")
        p.cyl((x, y, 0.08), r * 1.4, 0.05, "DarkMetal", segments=18)   # 바닥 플랜지
        p.cyl((x, y, 1.27), r * 1.3, 0.04, "DarkMetal", segments=18)   # 이음 플랜지
    # 밸브 핸들
    p.cyl((-(W / 2 + 0.2), -0.38, 1.27), 0.012, 0.08, "BareMetal", axis="X", segments=10)
    ring = [Vector((-(W / 2 + 0.22), -0.38 + 0.075 * math.cos(a), 1.27 + 0.075 * math.sin(a)))
            for a in (2 * math.pi * k / 24 for k in range(25))]
    p._add("AccentOrange", lambda bm: sweep_circle(bm, ring, 0.011, 8, True))
    for k in range(3):
        a = 2 * math.pi * k / 3
        p.box((-(W / 2 + 0.22), -0.38 + 0.037 * math.cos(a), 1.27 + 0.037 * math.sin(a)), (0.012, 0.075, 0.012), "AccentOrange",
              rot=Matrix.Rotation(a, 4, "X"))
    # 바닥 케이블 접속함(bay_floor의 케이블이 여기로 들어온다)
    p.chamfer_box((-(W / 2 + 0.07), -0.25, 0.32), (0.1, 0.14, 0.16), 0.02, "DarkMetal", axis="Z")
    # 왼쪽(Blender +X) 늘어진 케이블 묶음과 접속함
    jb = Vector((W / 2 + 0.09, -0.75, 2.0))
    p.chamfer_box(tuple(jb), (0.14, 0.24, 0.2), 0.03, "DarkMetal", axis="Z")
    p.chamfer_box((W / 2 + 0.09, -0.35, 0.3), (0.14, 0.2, 0.16), 0.03, "DarkMetal", axis="Z")
    for k in range(4):
        dy = -0.06 + k * 0.04
        p.cable((jb.x + 0.02, jb.y + dy, jb.z - 0.1), (W / 2 + 0.11, -0.35 + dy * 0.5, 0.38), 0.12 + 0.05 * k, 0.011, "Rubber")
    p.cable((W / 2 + 0.13, -0.7, 2.06), (W / 2 + 0.13, -0.15, 2.06), 0.18, 0.009, "Rubber")
    # 지붕 장비: 배기 유닛(팬 그릴), 경광등, 안테나, 덕트
    p.chamfer_box((0.5, -0.6, 2.3), (0.72, 0.62, 0.2), 0.05, "DarkMetal", axis="Z")
    p.cyl((0.5, -0.6, 2.41), 0.24, 0.03, "Hull", segments=36)
    for k in range(6):
        p.box((0.5, -0.6, 2.43), (0.46, 0.016, 0.014), "BareMetal", rot=Matrix.Rotation(math.radians(30 * k), 4, "Z"))
    p.cyl((0.5, -0.6, 2.44), 0.05, 0.02, "BareMetal", segments=20)
    p.cyl((-0.35, -0.25, 2.27), 0.07, 0.06, "DarkMetal", segments=20)          # 경광등 받침
    p.cyl((-0.35, -0.25, 2.36), 0.055, 0.12, "EmissiveAmber", segments=20)     # 경광등
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        p.cyl((-0.35 + 0.062 * math.cos(a), -0.25 + 0.062 * math.sin(a), 2.36), 0.006, 0.13, "DarkMetal", segments=6)
    p.cyl((-0.35, -0.25, 2.43), 0.065, 0.012, "DarkMetal", segments=20)
    p.chamfer_box((-0.55, -0.9, 2.26), (0.6, 0.2, 0.1), 0.03, "Hull", axis="X")
    p.cyl((-0.95, -1.0, 2.55), 0.012, 0.65, "BareMetal", segments=10)
    p.cyl((-0.95, -1.0, 2.89), 0.022, 0.035, "EmissiveMagenta", segments=12)
    # 내부: 뒷벽 장착판(격자), 배관, 조명
    p.box((0, -1.09, 1.1), (1.6, 0.02, 1.4), "DarkMetal")
    for z in (0.7, 1.1, 1.5):
        p.box((0, -1.075, z), (1.58, 0.01, 0.015), "Hull")
    for x in (-0.4, 0.0, 0.4):
        p.box((x, -1.075, 1.1), (0.015, 0.01, 1.38), "Hull")
    for z, r in ((0.52, 0.03), (1.7, 0.025)):
        p.pipe([(0.82, -1.04, z), (-0.82, -1.04, z)], r, "BareMetal", segments=14)
    p.box((0, -0.15, 1.78), (1.5, 0.02, 0.02), "EmissiveCyan")  # 개구부 안쪽 위 조명
    # 피스톤 장착점(하우징 쪽): 개구부 양옆 아래, 경첩에서 1.0 아래
    for sx in (-1, 1):
        p.chamfer_box((sx * 0.88, 0.02, 0.8), (0.09, 0.04, 0.12), 0.012, "DarkMetal")
        p.cyl((sx * 0.88, 0.04, 0.8), 0.016, 0.1, "BareMetal", axis="X", segments=12)
    # 앞면 볼트
    for x, z in ((-0.99, 0.48), (0.99, 0.48), (-0.99, 1.72), (0.99, 1.72), (-0.5, 2.15), (0.5, 2.15)):
        hex_bolt(p, (x, 0.004, z), normal="Y", size=0.015)
    return p.build(bevel=0.008, segments=2)


def make_control_console() -> bpy.types.Object:
    """앞면 바닥 중앙이 원점. 몸통은 -Y(깊이 0.5), 폭 0.7. 레버 데크 윗면 z = 1.0."""
    p = Part("control_console")
    W, D = 0.7, 0.5
    p.chamfer_box((0, -D / 2, 0.04), (W + 0.08, D + 0.08, 0.08), 0.02, "DarkMetal", axis="Z")   # 발판
    p.box((0, -D / 2 - 0.03, 0.5), (W - 0.08, D - 0.06, 0.84), "Hull")                           # 몸통
    # 앞면 비스듬한 장갑(아래가 앞으로 나온 쐐기)
    p.prism([(-0.02, 0.1), (0.03, 0.1), (0.0, 0.88), (-0.05, 0.88)], -(W / 2 - 0.05), W / 2 - 0.05, "HullLight", plane="YZ")
    vent(p, 0, 0.3, 0.02, W - 0.34, 0.2)
    hazard_band(p, -W / 2 + 0.05, W / 2 - 0.05, 0.13, 0.05, 0.03)
    p.chamfer_box((0, -D / 2, 0.96), (W, D, 0.08), 0.02, "Hull", axis="X")          # 데크
    p.chamfer_box((0, -0.02, 0.96), (W + 0.02, 0.07, 0.09), 0.03, "HullLight", axis="X")  # 데크 앞 모서리
    for sx in (-1, 1):
        p.chamfer_box((sx * (W / 2 - 0.01), -D / 2, 0.52), (0.06, D + 0.02, 0.96), 0.02, "HullLight", axis="Z")  # 옆 기둥
        p.chamfer_box((sx * (W / 2 + 0.015), -D / 2, 0.52), (0.02, D - 0.1, 0.5), 0.02, "Hull", axis="X")
        for y in (-0.1, -0.4):
            for z in (0.3, 0.74):
                hex_bolt(p, (sx * (W / 2 + 0.026), y, z), normal="X", size=0.01)
    # 뒤 계기판(윗부분이 뒤로 15도 기운 판): 판 좌표계에서 부품을 배치한다.
    tilt = Matrix.Rotation(math.radians(15), 4, "X")
    origin = Vector((0, -0.47, 1.25))

    def on_panel(local, size, mat, c=0.0):
        center = origin + tilt.to_3x3() @ Vector(local)
        p.box(center, size, mat, rot=tilt)

    on_panel((0, 0, 0), (W, 0.07, 0.52), "Hull")
    on_panel((0, 0.038, 0.07), (0.38, 0.012, 0.28), "DarkMetal")   # 화면 테
    on_panel((0, 0.045, 0.07), (0.32, 0.004, 0.22), "Screen")
    on_panel((0, 0.04, 0.245), (W - 0.04, 0.008, 0.014), "EmissiveMagenta")   # 네온 줄
    on_panel((0, -0.05, 0.0), (W - 0.1, 0.03, 0.4), "DarkMetal")   # 뒤판 보강
    for sx in (-1, 1):
        # 표시등 소켓: Unity 씬 생성 도구가 이 위치(콘솔 기준 x ±0.25, 높이 1.15)에 전구를 둔다
        p.cyl((sx * 0.25, -0.40, 1.15), 0.045, 0.03, "DarkMetal", axis="Y", segments=20)
    # 데크 가운데 작은 키패드(레버 받침 사이)
    for i in range(2):
        for j in range(4):
            p.box((-0.02 + i * 0.04, -0.08 - j * 0.045, 1.004), (0.03, 0.035, 0.01), "HullLight" if (i + j) % 3 else "AccentOrange")
    p.box((0, -0.03, 1.002), (W - 0.06, 0.004, 0.003), "EmissiveCyan")
    p.text("BAY-07 CTRL", 0.03, (0, 0.015, 0.96), "+Y", "Decal")
    # 뒤로 빠지는 케이블(바닥 케이블과 이어진다)
    for k, x in enumerate((-0.12, 0.0, 0.12)):
        p.pipe([(x, -D + 0.03, 0.7), (x, -D - 0.04, 0.62), (x, -D - 0.05, 0.05)], 0.016 - k * 0.002, "Rubber", segments=10, bend=0.06)
    return p.build(bevel=0.004, segments=2)


# ───────────────────────── 바닥 ─────────────────────────

def make_bay_floor() -> bpy.types.Object:
    """시험 구역 바닥. 원점은 구역 원점(함체 앞면 바닥 중앙). 윗면 z 0.03.
    Unity 좌표(x, z) → Blender (-x, -z). 조작대(Unity x 1.75, z -0.6)는 Blender (-1.75, 0.6)."""
    p = Part("bay_floor")
    top = 0.03
    p.chamfer_box((-0.4, 0.4, 0.0), (5.2, 4.4, 0.06), 0.02, "Concrete", axis="Z")
    # 작업 구역 안전선(노란 도장 띠)
    for (x0, y0), (x1, y1) in (((-2.2, 1.9), (1.6, 1.9)), ((-2.2, -1.5), (1.6, -1.5))):
        p.box(((x0 + x1) / 2, y0, top + 0.0006), (x1 - x0, 0.08, 0.0012), "HazardYellow")
    for x in (-2.2, 1.6):
        p.box((x, 0.2, top + 0.0006), (0.08, 3.48, 0.0012), "HazardYellow")
    # 해치 앞 위험 구역(사선 띠)
    for k in range(10):
        x0 = -0.9 + k * 0.18
        pts = [(x0, 0.15), (x0 + 0.09, 0.15), (x0 + 0.19, 0.55), (x0 + 0.1, 0.55)]
        p.prism(pts, top, top + 0.0012, "HazardYellow", plane="XY")
    # 배수구 그레이팅
    p.box((0.9, 1.2, top + 0.002), (0.5, 0.3, 0.004), "DarkMetal")
    for k in range(9):
        p.box((0.9 - 0.2 + k * 0.05, 1.2, top + 0.006), (0.012, 0.28, 0.006), "BareMetal")
    # 바닥 이음매
    for x in (-1.6, 0.4):
        p.box((x, 0.4, top + 0.0004), (0.012, 4.3, 0.001), "DarkMetal")
    p.text("BAY 07", 0.35, (0.5, 1.45, top), "+Zr", "Decal")
    # 조작대 → 함체 바닥 케이블과 케이블 덮개
    for k, x in enumerate((-1.63, -1.75, -1.87)):
        r = 0.016 - k * 0.002
        z = top + r
        xe = -1.26 - k * 0.03
        p.pipe([(x, 0.32, z), (x, -0.2 - k * 0.02, z), (xe, -0.25, z), (xe, -0.25, 0.3)], r, "Rubber", segments=10, bend=0.12)
    p.prism([(-0.14, top), (-0.05, top + 0.04), (0.05, top + 0.04), (0.14, top)], -1.95, -1.5, "HazardBlack", plane="YZ",
            offset=(0, 0.1, 0))
    return p.build(bevel=0.004, segments=2)

# ───────────────────────── 텍스처 굽기 ─────────────────────────

def apply_modifiers(obj: bpy.types.Object) -> None:
    """베벨을 적용하고 삼각형으로 나눈다. 굽기와 Unity가 같은 삼각형, 같은 탄젠트를 쓰게 하려는 것이다."""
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
