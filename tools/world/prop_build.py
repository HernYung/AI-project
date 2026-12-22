"""Tripo로 뽑은 묵직한 소품(우주복, 압력 용기, 조종대, 문 조작판)을 실내 모듈로 다듬는다. 크레딧을 쓰지 않는다.
사용: blender -b --python prop_build.py -- GLB폴더 kit폴더
출력: kit폴더/kit_tripo.blend 와 prop_<이름>_color/orm/normal.png (kit 세트와 같은 규칙. ship_build.py와 ship_to_unity.py가 읽는다)
- 앞 = -Y, 벽에 붙는 것은 등이 y=0. 화면 자리에는 게임 화면을 얹고, 색은 배 외피의 평균 색조로 옮긴다."""
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(__file__)); import ship_kit as sk
SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
# 크기(폭, 깊이, 높이 m), 삼각형, 남길 폭(잘라 낼 틀), 화면(가운데 x, z, 폭, 높이, Screens.png 칸), 불빛 자리
SPEC = dict(suit=dict(size=(1.62, .70, 2.12), tris=22000, crop=.53, back=True), tank=dict(size=(1.56, 1.52, 2.5), tris=12000, back=False),
            console=dict(gain=.8, size=(2.0, .97, 1.78), tris=14000, screens=((-.414, 1.455, .58, .40, 2), (.414, 1.455, .58, .40, 3)), back=False), doorpad=dict(size=(.27, .15, .40), tris=5000, screens=((0, .083, .106, .08, 3),), back=True, lamp=(0, .150)))
HULL = np.array((65., 64.5, 59.)) / 255                                                    # 배 외피 텍스처의 평균 색(sRGB)
bpy.ops.wm.read_factory_settings(use_empty=True); done = []
co = lambda me: np.array([v.co for v in me.vertices])

for name, sp in SPEC.items():
    bpy.ops.object.select_all(action="DESELECT"); bpy.ops.import_scene.gltf(filepath=f"{SRC}/{name}.glb"); L = [o for o in bpy.context.selected_objects if o.type == "MESH"]; bpy.context.view_layer.objects.active = L[0]
    for o in L: o.select_set(True)
    if len(L) > 1: bpy.ops.object.join()
    o = bpy.context.object; me = o.data; me.transform(o.matrix_world); o.parent = None; o.matrix_world.identity(); o.name = me.name = name
    v = co(me); v = np.stack([v[:, 1], -v[:, 0], v[:, 2]], 1); lo, hi = v.min(0), v.max(0); W, D, H = sp["size"]; v = (v - (lo + hi) / 2) / (hi - lo) * (W, D, H) + (0, -D / 2 if sp["back"] else 0, 0 if name == "doorpad" else H / 2)   # 앞(+X)을 -Y로
    me.vertices.foreach_set("co", v.ravel()); me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max(sp["size"]) * 2e-5); bm.to_mesh(me); bm.free()      # UV 경계에서 갈라진 점을 붙여야 줄일 때 틈이 생기지 않는다
    if sp.get("crop"):
        bm = bmesh.new(); bm.from_mesh(me); c = sp["crop"]
        for x in (-c, c): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1 if x > 0 else -1, 0, 0), clear_outer=True)
        top = max(q.co.z for q in bm.verts if abs(q.co.x) < .12 and q.co.y < -.3); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, top + .01), plane_no=(0, 0, 1), clear_outer=True); bmesh.ops.delete(bm, geom=[q for q in bm.verts if q.co.z > top - .1 and q.co.y > -.28], context="VERTS")   # 거치대 가로대 조각
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0); bm.to_mesh(me); bm.free()
    m = bpy.context.object.modifiers.new("d", "DECIMATE"); m.ratio = min(1, sp["tris"] / sum(len(p.vertices) - 2 for p in me.polygons)); bpy.ops.object.modifier_apply(modifier="d"); me = o.data; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    # ----- 텍스처: 색조만 배에 맞춘다
    imgs = {i.name.split("_")[0]: i for n in me.materials[0].node_tree.nodes if n.type == "TEX_IMAGE" for i in [n.image]}; print("P", name, list(imgs), [tuple(i.size) for i in imgs.values()], "삼각형", len(me.polygons)); g = bpy.data.materials.new(f"prop_{name}"); g.use_nodes = True; nt = g.node_tree; b = nt.nodes["Principled BSDF"]; col = None
    for src, kind in (("Color", "color"), ("ORM", "orm"), ("NormalGL", "normal")):
        im = imgs[src]; w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
        if kind == "color":
            c = px[..., :3]; lum = c.mean(2, keepdims=True); ok = lum[..., 0] > .03; mean = c[ok].mean(0); sat = np.abs(c - lum).max(2, keepdims=True) / (lum + 1e-3); rust = np.clip((c[..., :1] - c[..., 2:3]) / (lum + 1e-3) - .55, 0, 1)   # 주황 표시와 녹은 남긴다
            shift = HULL / HULL.mean() / (mean / mean.mean()); c = c * (1 + (shift - 1) * (1 - rust)); c = c * (HULL.mean() * sp.get("gain", 1.0) / mean.mean()) ** .8; blue = np.clip((c[..., 2:3] - c[..., :1]) * 6, 0, 1); c = c * (1 - blue) + c.mean(2, keepdims=True) * HULL / HULL.mean() * blue;   # 푸른 반사광이 그려진 곳은 쇠 색으로
            px[..., :3] = np.clip(c, 0, 1); col = px.copy()
        if kind == "orm": px[..., 1] = np.clip(px[..., 1] * .5 + .42, 0, 1); px[..., 2] *= .3                       # 생성 모델은 크롬처럼 번쩍인다. 배의 도장과 같은 무광으로 누른다
        if kind == "normal": px[..., :2] = .5 + (px[..., :2] - .5) * .75
        out = bpy.data.images.new(f"prop_{name}_{kind}", w, h); out.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"; out.pixels.foreach_set(px.ravel()); out.filepath_raw = f"{OUT}/prop_{name}_{kind}.png"; out.file_format = "PNG"; out.save()
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = out
        if kind == "color": nt.links.new(t.outputs[0], b.inputs["Base Color"])
        elif kind == "orm": s_ = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t.outputs[0], s_.inputs[0]); nt.links.new(s_.outputs[1], b.inputs["Roughness"]); nt.links.new(s_.outputs[2], b.inputs["Metallic"])
        else: q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    # ----- 화면: 어둡고 앞을 보는 넓은 면을 찾아 그 위에 얹는다
    sk.OBJ = []
    def hit(x, z):
        ok, p, *_ = o.ray_cast(Vector((x, -5, z)), Vector((0, 1, 0))); return p.y if ok else None
    for x, z, w, h, tile in sp.get("screens", ()):
        g_ = [(a, hit(x + b * w, z + a * h)) for a in np.linspace(-.42, .42, 9) for b in np.linspace(-.4, .4, 7)]; g_ = [q for q in g_ if q[1] is not None]; k, c = np.polyfit([q[0] * h for q in g_], [q[1] for q in g_], 1); r = [q[1] - (c + k * q[0] * h) for q in g_]; tilt = math.atan(k)
        print("P 화면", name, "깊이", round(c, 3), "기울기", round(math.degrees(tilt), 1), "면 고르기", round(min(r), 4), round(max(r), 4)); out_ = max(-min(r), 0) + .002; sk.scr((x, c - out_, z), w, h / math.cos(tilt), tile, tilt)
    if sp.get("lamp"): x, z = sp["lamp"]; front = min(filter(None, (hit(x + d, z) for d in (-.03, 0, .03)))); sk.box((x, front - .002, z), (.08, .014, .016), .003, m="EmitGreen")
    me.materials.clear(); me.materials.append(g); bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in sk.OBJ + [o]]; bpy.context.view_layer.objects.active = o
    if sk.OBJ: bpy.ops.object.join()
    o.location = (len(done) * 4, 0, 0); done.append(o); v = co(o.data); print("P 크기", name, v.min(0).round(2), v.max(0).round(2), [m.name for m in o.data.materials])
bpy.data.libraries.write(f"{OUT}/kit_tripo.blend", set(done), fake_user=True); print("P 끝")
