"""우주용 차량 3종: Tripo로 만든 한 덩어리 외형에서 바퀴와 로봇팔을 떼어 회전축을 잡고, 폭과 높이를 우주선 램프(폭 4.2m, 높이 2.9m)에 맞춘다. 크레딧을 쓰지 않는다.
사용: blender -b --python vehicle_build.py -- GLB폴더 출력폴더
출력: vehicles.blend, vehicles.fbx(메시만, 원점 = 땅 위 가운데 또는 회전축), vehicles.json(바퀴·팔의 자리), 텍스처는 vehicle_to_unity가 GLB에서 뽑는다.
축: 앞 +Y, 위 +Z, 땅 z=0. 원본은 앞 +X."""
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector, Matrix
SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(OUT, exist_ok=True)
# 원본 좌표(길이 1). L 길이(m). wheel: 바퀴마다 (x, |y| 안쪽, 바깥쪽), 반지름. use: 네 바퀴에 돌려쓸 바퀴(+-x, +-y). squeeze: 몸통 밖(|y| > a)을 b배로 좁힌다. drop: 차체를 바퀴 쪽으로 내리는 양. trim: 엉킨 조각을 지우는 상자(|y|보다 밖, z보다 아래, x보다 뒤)
CFG = dict(
    rover=dict(L=3.8, r=.166, front=.303, rear=-.212, y=dict(front=(.325, .475), rear=(.29, .475)), yl=dict(front=(.245, .40), rear=(.20, .43)), use=(1, -1), squeeze=(.23, .62), drop=.05, trim=(.255, -.15), body=.42, wheel=.55),
    strider=dict(L=3.8, r=.134, front=.272, rear=-.372, y=dict(front=(.292, .45), rear=(.232, .37)), yl=dict(front=(.292, .45), rear=(.20, .35)), use=(1, -1), squeeze=(.22, .85), drop=0, trim=(.2, -.075, -.40), body=.55, wheel=.5, arm=True),
    scout=dict(L=2.8, r=.168, front=.283, rear=-.309, y=dict(front=(.365, .5), rear=(.295, .445)), yl=dict(front=(.365, .5), rear=(.295, .445)), use=(-1, -1), squeeze=(.27, .7), drop=.03, trim=None, body=.55, wheel=.5))
bpy.ops.wm.read_factory_settings(use_empty=True); INFO = {}; OUTM = {}
def arr(me): v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); return v.reshape(-1, 3)
def split(me, sel, keep):
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if sel[f.index] != keep], context="FACES"); m = bpy.data.meshes.new("p"); bm.to_mesh(m); bm.free(); [m.materials.append(x) for x in me.materials]; return m
def cut(me, p, n):
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p, plane_no=n, dist=1e-6); bm.to_mesh(me); bm.free()
def cen(me): c = np.empty(len(me.polygons) * 3); me.polygons.foreach_get("center", c); return c.reshape(-1, 3)
def slim(me, ratio):
    o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); d = o.modifiers.new("d", "DECIMATE"); d.ratio = ratio; m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); return m
def place(name, me, at=(0, 0, 0), flip=False):
    me.name = name; OUTM[name] = me; o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = at; o.scale = (-1 if flip else 1, 1, 1); return o
for name, c in CFG.items():
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f"{SRC}/{name}.glb"); L = [o for o in bpy.data.objects if o not in before]; o = [o for o in L if o.type == "MESH"][0]; me = o.data.copy(); me.transform(o.matrix_world); [bpy.data.objects.remove(x) for x in L]
    me.materials[0].name = "veh_" + name; v = arr(me); zb = v[:, 2].min(); cz = zb + c["r"]; W = {}; f = cen(me); gone = np.zeros(len(f), bool)
    for kx in ("front", "rear"):
        for sy in (1, -1):
            y0, y1 = (c["yl"] if sy > 0 else c["y"])[kx]; y = f[:, 1] * sy; d = np.hypot(f[:, 0] - c[kx], f[:, 2] - cz); m = (y > y0) & (y < y1 + .03) & (d < c["r"] * 1.06)
            if name == "scout" and kx == "front": m &= d < c["r"] * .985
            W[kx, sy] = m; gone |= m
    ux, uy = c["use"]; k = "front" if ux > 0 else "rear"; wm = split(me, W[k, uy], True); y0, y1 = (c["yl"] if uy > 0 else c["y"])[k]; w = arr(wm); mid = uy * (y0 + y1) / 2; lo, hi = np.percentile(w, [.5, 99.5], axis=0); print("V", name, "바퀴 범위", lo.round(3), hi.round(3))
    hub = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)); half = float(hi[1] - lo[1]) / 2; R = float(hi[2] - lo[2]) / 2
    if c["trim"]: a, z, x = (*c["trim"], 9)[:3]; gone |= (abs(f[:, 1]) > a) & (f[:, 2] < z) & (f[:, 0] < x)
    arms = {}; body = me; arm = np.zeros(len(f), bool)
    if c.get("arm"):
        arm = (abs(f[:, 1]) > .205) & (f[:, 2] > -.01) & (f[:, 0] > -.075) & (f[:, 2] > .02 - (f[:, 0] - .06) * .1) & ~((f[:, 2] < .16) & (f[:, 0] > .075) & (abs(f[:, 1]) < .245)); arm |= (abs(f[:, 1]) > .17) & (f[:, 2] > .17) & (f[:, 0] > .1) & (abs(f[:, 1]) > .195 + 0 * f[:, 0])
        for s in (1, -1): arms[s] = split(me, arm & (np.sign(f[:, 1]) == s), True)
    body = split(me, gone | arm, False); a, b = c["squeeze"]; S = c["L"]
    zq = lambda z: np.where(z > -.1, z - c["drop"], cz + (z - cz) * (-.1 - c["drop"] - cz) / (-.1 - cz)) if c["drop"] else z
    def warp(m):
        q = arr(m); y = q[:, 1]; q = np.stack([-np.where(abs(y) > a, np.sign(y) * (a + (abs(y) - a) * b), y), q[:, 0], np.where(q[:, 2] > cz, zq(q[:, 2]), q[:, 2])], 1); q[:, 2] -= zb; m.vertices.foreach_set("co", (q * S).ravel()); m.update(); return q * S
    def off(m, p): m.transform(Matrix.Translation(-Vector(p)))
    warp(body); body = slim(body, c["body"]); place(name + "_body", body)
    wm.transform(Matrix.Translation(-hub)); wm.transform(Matrix.Rotation(math.pi / 2, 4, "Z")); wm.transform(Matrix.Scale(S, 4)); wm = slim(wm, c["wheel"])   # 바깥쪽: use의 y가 -1이면 돌린 뒤 +X
    if uy > 0: raise SystemExit("바깥이 +X인 바퀴를 고른다")
    wl = []
    for kx in ("front", "rear"):
        for s in (1, -1):                                                                # s = +1 오른쪽(+X) = 원본 -y
            y0, y1 = (c["y"] if s > 0 else c["yl"])[kx]; y0 = max(y0, y1 - 2 * half); y = a + (y0 - a) * b if y0 > a else y0; at = (s * (y + half) * S, c[kx] * S, R * S); place(name + "_wheel", wm, at, s < 0); wl.append(dict(x=at[0], y=at[1], z=at[2]))
    info = dict(name=name, radius=R * S, wheels=wl, arms=[])
    for s, m in arms.items():
        q = warp(m); sh = Vector((0, .01 * S, (.067 - zb) * S)); el = Vector((0, .135 * S, (.225 - zb) * S)); sh.x = el.x = float(np.median(q[:, 0])); n = Vector((0, .75, .66)).normalized(); cut(m, el, n); g = cen(m); up = ((g - np.array(el)) @ np.array(n)) > 0; lower, upper = split(m, up, False), split(m, up, True); off(lower, sh); off(upper, el); side = "L" if s > 0 else "R"
        lower, upper = slim(lower, .6), slim(upper, .6); p = place(f"{name}_arm{side}", lower, sh); q2 = place(f"{name}_fore{side}", upper, el - sh); q2.parent = p; info["arms"].append(dict(side=side, shoulder=dict(x=sh.x, y=sh.y, z=sh.z), elbow=dict(x=0, y=el.y - sh.y, z=el.z - sh.z)))
    q = np.concatenate([arr(body)]); info["size"] = dict(x=float(max(abs(w["x"]) for w in wl) + half * S) * 2, y=float(np.ptp(q[:, 1])), z=float(q[:, 2].max())); INFO[name] = info
    print("V", name, "크기", [round(x, 2) for x in info["size"].values()], "면", len(body.polygons), "바퀴", len(wm.polygons), "반지름", round(R * S, 2), [tuple(round(x, 2) for x in w.values()) for w in wl])
json.dump(dict(vehicles=list(INFO.values())), open(f"{OUT}/vehicles.json", "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/vehicles.blend")
bpy.ops.object.select_all(action="DESELECT")
for n, m in OUTM.items(): o = bpy.data.objects.new("M_" + n, m); bpy.context.scene.collection.objects.link(o); o.select_set(True)
bpy.ops.export_scene.fbx(filepath=f"{OUT}/vehicles.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
