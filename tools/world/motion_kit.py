"""움직이는 장비의 동작을 적고 그려 본다. gear_kit.finish() 바로 뒤에 부른다.

MOTION = {"Work": dict(length=2.0, loop=True, tracks={"Drum": dict(rot=[(0, (0, 0, 0)), (2, (0, 0, 360))], ease="linear"),
                                                     "Arm": dict(rot=[(0, (0, 0, 0)), (.8, (0, 35, 0)), (2, (0, 0, 0))], pos=[(0, (0, 0, 0)), (1, (.1, 0, 0)), (2, (0, 0, 0))])},
                       events=[(.8, "spark")])}
시간은 초, pos는 미터(쉬는 자리에서 떨어진 거리), rot은 도(부품 원점 둘레, 모델 축 X 앞·Y 왼쪽·Z 위, XYZ 순서), scale은 배율. ease: smooth(기본, 천천히 떠서 천천히 멈춤) | linear(계속 도는 것).
부모가 움직이면 자식도 따라간다. 돌아가는 축은 finish(pivots=, parent=)로 맞춰 둔다."""
import bpy, json, math
from mathutils import Euler, Matrix, Vector

def value(keys, t, ease, rest):
    if not keys: return Vector(rest)
    if t <= keys[0][0]: return Vector(keys[0][1])
    for (a, u), (b, v) in zip(keys, keys[1:]):
        if t <= b: k = (t - a) / max(b - a, 1e-6); k = k if ease == "linear" else k * k * (3 - 2 * k); return Vector(u).lerp(Vector(v), k)
    return Vector(keys[-1][1])

def write(out, name, motion, info=None):
    """{out}/{name}.motion.json을 쓴다. 부품 이름, 시간, 반복 동작의 이음매를 확인한다. info = 다른 정보(걷는 속도 등)."""
    for clip, c in motion.items():
        for part, tr in c["tracks"].items():
            assert part in bpy.data.objects, f"{name}/{clip}: 부품 {part}이 없다"
            for kind in ("pos", "rot", "scale"):
                K = tr.get(kind)
                if not K: continue
                assert all(a[0] < b[0] for a, b in zip(K, K[1:])) and K[-1][0] <= c["length"] + 1e-4, f"{name}/{clip}/{part}: 시간 순서"
                if c.get("loop"):
                    d = Vector(K[-1][1]) - Vector(K[0][1]); assert all(abs(v % 360 if kind == "rot" else v) < 1e-3 or kind == "rot" and abs(v % 360 - 360) < 1e-3 for v in d), f"{name}/{clip}/{part}: 반복 이음매가 어긋난다"
    json.dump(dict(name=name, clips=motion, **(info or {})), open(f"{out}/{name}.motion.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("G 동작", name, list(motion))

def pose(motion, clip, t, rest={}):
    """그 순간의 자세로 놓는다. rest는 쉬는 자세 기억(그대로 둔다)."""
    for o in bpy.data.objects:
        if o.type == "MESH" and (o.name not in rest or rest[o.name][0] != o.as_pointer()): rest[o.name] = (o.as_pointer(), o.matrix_basis.copy())
        if o.name in rest: o.matrix_basis = rest[o.name][1]
    if clip is None: return
    for part, tr in motion[clip]["tracks"].items():
        e = tr.get("ease", "smooth"); o = bpy.data.objects[part]; p = value(tr.get("pos"), t, e, (0, 0, 0)); r = value(tr.get("rot"), t, e, (0, 0, 0)); s = value(tr.get("scale"), t, e, (1, 1, 1))
        o.matrix_basis = Matrix.Translation(p) @ rest[part][1] @ Euler([math.radians(v) for v in r]).to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))

def film(out, name, motion, clip, n=6, view="front", res=(700, 500)):
    """동작을 n장으로 그린다: {out}/{name}_{clip}_0.jpg … 카메라가 흔들리지 않게 쉬는 자세로 한 번 잡고 찍는다."""
    import gear_kit as gk
    pose(motion, None, 0); bpy.context.view_layer.update(); gk.preview(out, name, views=(view,), res=res); s = bpy.context.scene; cam = s.camera; cam.data.lens *= .8
    for i in range(n): pose(motion, clip, motion[clip]["length"] * i / max(1, n - 1)); bpy.context.view_layer.update(); s.render.filepath = f"{out}/{name}_{clip}_{i}.jpg"; bpy.ops.render.render(write_still=True)
    pose(motion, None, 0)
