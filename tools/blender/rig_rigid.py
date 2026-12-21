"""AI 3D 기계 모델(문, 탈것, 보행 기계, 무기)을 단단한 부품으로 나눠 뼈대에 붙이고 동작을 만든다.

사용: run.py rig_rigid.py <입력.glb> <출력 접두어> <설정.json>

메시를 실제로 자르지 않는다. 조각(이어진 면 묶음)마다 뼈 하나에 가중치 1.0을 준다.
그래서 부품이 단단하게 따로 움직이고, 하나의 스킨 메시로 Unity에 들어간다.

설정 json:
  L            가장 긴 변 길이(m). 모델을 이 크기로 맞추고 바닥 z=0, 가운데 원점에 둔다. 앞은 -Y.
  bones        [{name, head, tail, parent}]  좌표는 m 단위(정규화 뒤)
  assign       [{bone, min, max}]  조각 중심이 상자 안이면 그 뼈. 위에서부터 먼저 맞는 것.
  nearest      [뼈 이름...]  상자에 안 걸린 조각은 이 뼈들 중 가장 가까운 뼈(선분 거리)
  default      나머지 조각의 뼈
  actions      [{name, frames, keys:[{bone, f, loc?, rot?:[[축],도]}], spins:[{bone, axis, f0, f1, turns}]}]
"""
import sys, os, json, math
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy, bmesh
import numpy as np
from mathutils import Vector, Quaternion

src, out, cfgp = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = json.load(open(cfgp))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=src)
body = [o for o in bpy.data.objects if o.type == "MESH"][0]
mw = body.matrix_world.copy(); body.parent = None; body.matrix_world = mw
for o in list(bpy.data.objects):
    if o is not body: bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = body; body.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if cfg.get("merge", False):  # glTF가 UV 이음매에서 갈라 놓은 점을 다시 합친다(텍스처는 그대로)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-6); bpy.ops.object.mode_set(mode="OBJECT")
V = np.array([v.co[:] for v in body.data.vertices]); mn, mx = V.min(0), V.max(0)
s = cfg["L"] / (mx - mn).max()
V = (V - np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])) * s
body.data.vertices.foreach_set("co", V.ravel()); body.data.update()

# --- 조각 ---
bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
seen = np.zeros(len(bm.verts), bool); islands = []
for v in bm.verts:
    if seen[v.index]: continue
    st = [v]; comp = []; seen[v.index] = True
    while st:
        x = st.pop(); comp.append(x.index)
        for e in x.link_edges:
            y = e.other_vert(x)
            if not seen[y.index]: seen[y.index] = True; st.append(y)
    islands.append(comp)
bm.free()

# --- 뼈대 ---
arm_d = bpy.data.armatures.new("Armature"); rig = bpy.data.objects.new("Armature", arm_d)
sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for b in cfg["bones"]:
    e = arm_d.edit_bones.new(b["name"]); e.head = b["head"]; e.tail = b["tail"]
    if b.get("parent"): e.parent = arm_d.edit_bones[b["parent"]]
    e.use_deform = b.get("deform", True)
bpy.ops.object.mode_set(mode="OBJECT")
segs = {b["name"]: (np.array(b["head"]), np.array(b["tail"])) for b in cfg["bones"]}
def segdist(p, a, b):
    ab = b - a; t = np.clip(np.dot(p - a, ab) / max(1e-9, np.dot(ab, ab)), 0, 1)
    return np.linalg.norm(p - (a + t * ab))

auto = cfg.get("weights") == "auto"
part = {}
count = {}
for comp in islands:
    c = V[comp].mean(0); hit = None
    for r in cfg.get("assign", []):
        if all(r["min"][i] <= c[i] <= r["max"][i] for i in range(3)): hit = r["bone"]; break
    if hit is None and cfg.get("nearest"):
        hit = min(cfg["nearest"], key=lambda n: segdist(c, *segs[n]))
    if hit is None: hit = cfg["default"]
    part.setdefault(hit, []).extend(comp); count[hit] = count.get(hit, 0) + 1
if not auto:
    for b in cfg["bones"]:
        g = body.vertex_groups.new(name=b["name"])
        if b["name"] in part: g.add(part[b["name"]], 1.0, "REPLACE")
    print("PARTS", {k: (count[k], len(v)) for k, v in part.items()})
else:
    # 생물: 복셀 대리 메시에 자동 가중치 → 원래 메시로 옮김 → 작은 조각은 조각 평균
    proxy = body.copy(); proxy.data = body.data.copy(); sc.collection.objects.link(proxy)
    rm = proxy.modifiers.new("vox", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = cfg.get("voxel", 0.01) * cfg["L"]
    bpy.ops.object.select_all(action="DESELECT"); proxy.select_set(True); bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier="vox")
    dc = proxy.modifiers.new("dec", "DECIMATE"); dc.ratio = min(1.0, cfg.get("proxy_tris", 60000) / max(1, len(proxy.data.polygons)))
    bpy.ops.object.modifier_apply(modifier="dec")
    bpy.ops.object.select_all(action="DESELECT"); proxy.select_set(True); rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    print("PROXY", len(proxy.data.vertices), "groups", {g.name: sum(1 for v in proxy.data.vertices for x in v.groups if x.group == g.index and x.weight > 0.5) for g in proxy.vertex_groups})
    bpy.ops.object.select_all(action="DESELECT"); body.select_set(True); bpy.context.view_layer.objects.active = body
    for b in cfg["bones"]:
        if b.get("deform", True): body.vertex_groups.new(name=b["name"])
    dt = body.modifiers.new("dt", "DATA_TRANSFER"); dt.object = proxy; dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.datalayout_transfer(modifier="dt"); bpy.ops.object.modifier_apply(modifier="dt")
    bpy.data.objects.remove(proxy)
    if cfg.get("smooth_w", 3):  # 관절 경계 다듬기
        body.vertex_groups.active_index = 0
        bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=cfg.get("smooth_w", 3))
        bpy.ops.object.mode_set(mode="OBJECT")
    gn = [g.name for g in body.vertex_groups]
    Wt = np.zeros((len(V), len(gn)))
    for v in body.data.vertices:
        for g in v.groups: Wt[v.index, g.group] = g.weight
    lim = cfg.get("rigid_frac", 0.03) * len(V)
    for comp in islands:
        if len(comp) < lim: Wt[comp] = Wt[comp].mean(0)
    for i in range(len(Wt)):
        r = Wt[i]; idx = np.argsort(r)[::-1]; r[idx[4:]] = 0; sm = r.sum(); Wt[i] = r / sm if sm > 0 else r
    if (Wt.sum(1) == 0).any(): Wt[Wt.sum(1) == 0, gn.index(cfg["default"])] = 1.0
    for gi, nm in enumerate(gn):
        g = body.vertex_groups[nm]; g.remove(list(range(len(V))))
        for i in np.nonzero(Wt[:, gi] > 1e-4)[0]: g.add([int(i)], float(Wt[i, gi]), "REPLACE")
    dom = Wt.argmax(1)
    names = [b["name"] for b in cfg["bones"]]
    for i, nm in enumerate(gn): part[nm] = list(np.nonzero(dom == i)[0])
    print("AUTO dominant", {k: len(v) for k, v in part.items() if len(v)})
am = body.modifiers.new("Armature", "ARMATURE"); am.object = rig; body.parent = rig

# 확인용: 부품마다 색을 칠한 색 속성
pal = [(0.9,0.2,0.2),(0.2,0.8,0.3),(0.2,0.4,0.95),(0.95,0.8,0.1),(0.8,0.3,0.9),(0.1,0.85,0.85),(0.95,0.5,0.1),(0.6,0.6,0.6),(0.5,0.9,0.5),(0.9,0.6,0.7),(0.4,0.3,0.8),(0.7,0.9,0.2),(0.3,0.6,0.4),(0.9,0.9,0.9)]
col = np.zeros((len(V), 4)); col[:, 3] = 1
for i, b in enumerate(cfg["bones"]):
    if b["name"] in part: col[part[b["name"]], :3] = pal[i % len(pal)]

# --- 동작 ---
rig.animation_data_create()
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
REST = {b.name: b.matrix_local.to_quaternion() for b in arm_d.bones}
def apply_key(bn, loc=None, rot=None):
    pb = rig.pose.bones[bn]; R = REST[bn]
    if loc is not None: pb.location = R.inverted() @ Vector(loc)
    if rot is not None:
        q = Quaternion((1, 0, 0, 0))
        for axis, deg in rot: q = Quaternion(Vector(axis), math.radians(deg)) @ q
        pb.rotation_quaternion = R.inverted() @ q @ R
acts = []
for A in cfg.get("actions", []):
    act = bpy.data.actions.new(A["name"]); act.use_fake_user = True
    rig.animation_data.action = act
    used = set(k["bone"] for k in A.get("keys", [])) | set(sp["bone"] for sp in A.get("spins", []))
    # 처음과 끝에 쉬는 자세 키
    for f in ((1, A["frames"] + 1) if A.get("rest_ends", True) else ()):
        for bn in used:
            pb = rig.pose.bones[bn]; pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
            pb.keyframe_insert("location", frame=f); pb.keyframe_insert("rotation_quaternion", frame=f)
    for k in A.get("keys", []):
        pb = rig.pose.bones[k["bone"]]; pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0)
        apply_key(k["bone"], k.get("loc"), k.get("rot"))
        if "loc" in k: pb.keyframe_insert("location", frame=k["f"] + 1)
        if "rot" in k: pb.keyframe_insert("rotation_quaternion", frame=k["f"] + 1)
    for sp in A.get("spins", []):
        pb = rig.pose.bones[sp["bone"]]; n = max(2, int(abs(sp["turns"]) * 12))
        for i in range(n + 1):
            t = i / n; f = sp["f0"] + (sp["f1"] - sp["f0"]) * t
            apply_key(sp["bone"], rot=[[sp["axis"], 360 * sp["turns"] * t]])
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
    # 회전 키는 직선 보간(돌림이 고르게), 나머지는 부드럽게
    fcs = []
    try:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags: fcs += list(cb.fcurves)
    except AttributeError:
        fcs = list(getattr(act, "fcurves", []))
    for fc in fcs:
        lin = "rotation_quaternion" in fc.data_path and any(sp["bone"] in fc.data_path for sp in A.get("spins", []))
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR" if lin or A.get("linear") else "BEZIER"
    acts.append(act)
rig.animation_data.action = None
for a in acts:
    tr = rig.animation_data.nla_tracks.new(); tr.name = a.name
    st = tr.strips.new(a.name, 1, a); st.name = a.name; tr.mute = True

# --- 내보내기 ---
bpy.ops.object.select_all(action="DESELECT"); body.select_set(True); rig.select_set(True)
bpy.ops.export_scene.gltf(filepath=out + ".glb", export_format="GLB", use_selection=True,
                          export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_image_format="JPEG", export_jpeg_quality=88)
bpy.ops.export_scene.fbx(filepath=out + ".fbx", use_selection=True, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True,
                         path_mode="COPY", embed_textures=True, axis_forward="-Z", axis_up="Y")

# 부품 색 확인 그림(정면·측면 직교)
if not os.environ.get("NO_PREVIEW"):
    arm_d.pose_position = "REST"  # 동작 자세가 아니라 기본 자세로 찍는다
    ca = body.data.color_attributes.new("parts", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", col.ravel())
    m = bpy.data.materials.new("dbg"); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    a_ = nt.nodes.new("ShaderNodeAttribute"); a_.attribute_name = "parts"
    em = nt.nodes.new("ShaderNodeEmission"); o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(a_.outputs["Color"], em.inputs["Color"]); nt.links.new(em.outputs[0], o_.inputs[0])
    body.data.materials.clear(); body.data.materials.append(m)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; Lm = cfg["L"]; cam.data.ortho_scale = 1.1 * Lm
    sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.device = "CPU"
    sc.render.resolution_x = sc.render.resolution_y = 500
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.1, 0.1, 0.1, 1)
    cz = (V[:, 2].min() + V[:, 2].max()) / 2
    for nm, loc, rot in (("front", (0, -20, cz), (math.pi / 2, 0, 0)), ("side", (20, 0, cz), (math.pi / 2, 0, math.pi / 2))):
        cam.location = loc; cam.rotation_euler = rot
        sc.render.filepath = f"{out}_parts_{nm}.png"; bpy.ops.render.render(write_still=True)
print("DONE", out)
