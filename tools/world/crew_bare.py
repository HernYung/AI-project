"""승무원 다섯 사람의 맨몸(작업복 차림)을 게임 뼈대에 옮긴다. 우주복을 벗었을 때의 몸이다(IDEA-0069).
사용: blender -b --python crew_bare.py -- <사람 fbx> <suit_player.fbx> <출력 폴더> <이름>
MetaHuman 뼈대의 자세를 우주복 뼈대(53개)의 쉬는 자세에 맞춰 돌리고, 관절 자리는 그 사람 것을 지킨다. 뼈의 방향이 같으므로 우주복의 동작이 그대로 붙는다.
결과 fbx: 뼈대 + 메시(이름은 원래 것). 사람 얼굴 자료는 공개 저장소에 올리지 않는다."""
import bpy, sys, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion
src, suit, out, who = sys.argv[sys.argv.index("--") + 1:][:4]
MOST = dict(Mesh_Head=22000, Mesh_Hair=30000, Mesh_HairCap=9000, Mesh_Eyes=2600, Mesh_Mouth=1500, Mesh_HeadUnder=5000, Mesh_Bag=2500)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=src); crew = next(o for o in bpy.data.objects if o.type == "ARMATURE"); skins = [o for o in bpy.data.objects if o.type == "MESH"]; crew.name = "crew"
TURN = Matrix.Rotation(math.pi / 2, 4, "Z"); CJ = {b.name: (TURN @ crew.matrix_world @ b.head_local) for b in crew.data.bones}; UP = {b.name: b.parent.name if b.parent else None for b in crew.data.bones}
before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=suit, automatic_bone_orientation=False); new = [o for o in bpy.data.objects if o not in before]; rig = next(o for o in new if o.type == "ARMATURE"); [bpy.data.objects.remove(o) for o in new if o.type == "MESH"]
SJ = {b.name: rig.matrix_world @ b.head_local for b in rig.data.bones}; SP = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
# 게임 뼈 → 그 사람 관절
J = dict(Hips="pelvis", Spine="spine_02", Chest="spine_03", UpperChest="spine_04", Neck="neck_01", Head="head")
for s, l in (("L", "l"), ("R", "r")):
    J.update({f"Shoulder_{s}": f"clavicle_{l}", f"UpperArm_{s}": f"upperarm_{l}", f"LowerArm_{s}": f"lowerarm_{l}", f"Hand_{s}": f"hand_{l}", f"UpperLeg_{s}": f"thigh_{l}", f"LowerLeg_{s}": f"calf_{l}", f"Foot_{s}": f"foot_{l}", f"Toe_{s}": f"ball_{l}"})
    for a, b in (("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Little", "pinky"), ("Thumb", "thumb")): J.update({f"{a}_{k}_{s}": f"{b}_0{k}_{l}" for k in (1, 2, 3)})
J = {k: v for k, v in J.items() if k in SJ and v in CJ}; back = {v: k for k, v in J.items()}
def owner(n):
    """MetaHuman 뼈가 딸린 게임 뼈."""
    fix = {"root": "Hips", "spine_01": "Hips", "spine_05": "UpperChest", "neck_02": "Neck"}
    while n:
        if n in back: return back[n]
        if n in fix: return fix[n]
        n = UP.get(n)
    return "Hips"
NEXT = {}
for s in "LR": NEXT.update({f"UpperArm_{s}": f"LowerArm_{s}", f"LowerArm_{s}": f"Hand_{s}", f"UpperLeg_{s}": f"LowerLeg_{s}", f"LowerLeg_{s}": f"Foot_{s}", f"Foot_{s}": f"Toe_{s}"}); NEXT.update({f"{f}_{k}_{s}": f"{f}_{k + 1}_{s}" for f in ("Index", "Middle", "Ring", "Little", "Thumb") for k in (1, 2)})
# 빗장뼈는 돌리지 않는다: 우주복의 높은 어깨를 따라가면 맨몸의 어깨가 솟는다
print("B", who, "빗장뼈 차이", round(math.degrees((CJ["upperarm_l"] - CJ["clavicle_l"]).angle(SJ["UpperArm_L"] - SJ["Shoulder_L"]))))
def frame(a, b): x = a.normalized(); z = x.cross(b).normalized(); return Matrix((x, z.cross(x), z)).transposed()
R = {}; P = {}; order = [b.name for b in rig.data.bones]
def rot(n):
    up = SP[n]; base = R.get(up, Matrix.Identity(3))
    if n.startswith("Hand_"):
        s = n[-1]; q = lambda D, k: D[k]; cs = lambda k: CJ[J[k]]
        a = frame(SJ[f"Middle_1_{s}"] - SJ[n], SJ[f"Index_1_{s}"] - SJ[f"Little_1_{s}"]); b = frame(cs(f"Middle_1_{s}") - cs(n), cs(f"Index_1_{s}") - cs(f"Little_1_{s}")); return a @ b.transposed()
    if n in NEXT and n in J and NEXT[n] in J:
        d = base @ (CJ[J[NEXT[n]]] - CJ[J[n]]); return d.rotation_difference(SJ[NEXT[n]] - SJ[n]).to_matrix() @ base
    return base if n[0] in "IMRLT" and "_" in n and n[:3] in ("Ind", "Mid", "Rin", "Lit", "Thu") or n.startswith("Toe") else Matrix.Identity(3) if n not in J else base
for n in order:
    if n not in J: R[n] = Matrix.Identity(3); P[n] = Vector(SJ[n]); continue
    R[n] = rot(n); up = SP[n]; P[n] = CJ[J[n]].copy() if up not in J else P[up] + R[up] @ (CJ[J[n]] - CJ[J[up]])
print("B", who, "손목 비틀림", {s: round(math.degrees((R[f"Hand_{s}"] @ R[f"LowerArm_{s}"].transposed()).to_quaternion().angle)) for s in "LR"}, "위팔 돌림", {s: round(math.degrees(R[f"UpperArm_{s}"].to_quaternion().angle)) for s in "LR"})
def lower(s, t):
    """아래팔은 손목 쪽으로 갈수록 손의 비틀림을 따라간다."""
    d = (R[f"Hand_{s}"] @ R[f"LowerArm_{s}"].transposed()).to_quaternion(); ax = (SJ[f"Hand_{s}"] - SJ[f"LowerArm_{s}"]).normalized(); tw = 2 * math.atan2(Vector((d.x, d.y, d.z)).dot(ax), d.w); tw = (tw + math.pi) % (2 * math.pi) - math.pi
    return Quaternion(ax, tw * t).to_matrix() @ R[f"LowerArm_{s}"]
made = []; TW = {s: [np.array(lower(s, k / 8)) for k in range(9)] for s in "LR"}; low = 9.0
names = {o.name for o in skins}; SIZE = {o.name: len(o.data.polygons) for o in skins}
for o, n in [(o, o.name) for o in skins]:
    if n in names: o.name = "Raw"
    lod = n[-1] if "_LOD" in n else None
    if n.startswith("Mesh_Wear"):
        if lod not in ("1", "3"): continue
    elif lod == "2" or lod is None and n + "_LOD1" in names and len(o.data.polygons) > 60000: continue
    elif lod == "1" and SIZE[n[:-5]] <= 60000: continue
    if o.data.shape_keys: bpy.context.view_layer.objects.active = o; o.shape_key_clear()
    me = o.data; M = TURN @ o.matrix_world; N = len(me.vertices); co = np.empty(N * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ np.array(M.to_3x3()).T + np.array(M.translation); nor = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", nor); nor = nor.reshape(-1, 3) @ np.array(M.to_3x3().inverted().transposed()).T; li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    gi = {g.index: g.name for g in o.vertex_groups}; ids = {b: k for k, b in enumerate(order)}; W = np.zeros((N, len(order)))
    for v in me.vertices:
        for g in v.groups:
            if g.weight > 0: W[v.index, ids[owner(gi[g.group])]] += g.weight
    s = W.sum(1); W[s <= 0, ids["Head"]] = 1; top = np.argsort(-W, 1)[:, :4]; Q = np.zeros_like(W); np.put_along_axis(Q, top, np.take_along_axis(W, top, 1), 1); W = Q / Q.sum(1, keepdims=True)
    pos = np.zeros((N, 3)); lin = np.zeros((N, 3, 3))
    for b, k in ids.items():
        w = W[:, k]; on = w > 0
        if not on.any(): continue
        c = np.array(CJ[J[b]]) if b in J else np.array(SJ[b]); p = np.array(P[b]); m = np.repeat(np.array(R[b])[None], on.sum(), 0)
        if b.startswith("LowerArm"):
            s_ = b[-1]; e = np.array(CJ[J[f"Hand_{s_}"]]) - c; t = np.clip((co[on] - c) @ e / (e @ e), 0, 1); m = np.array(TW[s_])[np.rint(t * 8).astype(int)]
        pos[on] += w[on, None] * (np.einsum("nij,nj->ni", m, co[on] - c) + p); lin[on] += w[on, None, None] * m
    nn = np.einsum("nij,nj->ni", lin[li], nor); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
    o.parent = None; o.matrix_world = Matrix.Identity(4); [o.modifiers.remove(m) for m in list(o.modifiers)]; me.vertices.foreach_set("co", pos.ravel()); me.update(); o.vertex_groups.clear()
    me.normals_split_custom_set(nn.tolist())
    for b, k in ids.items():
        on = np.nonzero(W[:, k] > .002)[0]
        if len(on): g = o.vertex_groups.new(name=b); [g.add([int(i)], float(W[i, k]), "REPLACE") for i in on]
    if n.startswith("Mesh_Wear"): low = min(low, pos[:, 2].min())
    kind = n.split("_LOD")[0]; most = None if who == "w2" and kind in ("Mesh_Head", "Mesh_HeadUnder") else MOST.get(kind) # 기술자 머리는 조각이 잘아 줄이면 얼굴이 무너진다
    if most and len(me.polygons) > most: d = o.modifiers.new("d", "DECIMATE"); d.ratio = most / len(me.polygons); d.delimit = {"UV"}; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="d"); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.object.shade_smooth()
    if o.name.startswith("Mesh_Wear") and any("Tied" in m.name for m in o.data.materials if m) and "custom_normal" in o.data.attributes: o.data.attributes.remove(o.data.attributes["custom_normal"])  # 줄인 뒤에는 옛 노멀이 조각나 보인다
    o.name = "Tmp"; o.name = kind + ("_LOD1" if lod == "3" else ""); made.append(o)
P_ = {n: P[n] - Vector((0, 0, low)) for n in order}; P_["Root"] = Vector((0, 0, 0))
for o in made: o.data.transform(Matrix.Translation((0, 0, -low)))
# 뼈대: 방향은 우주복 것, 자리는 이 사람 것
bpy.ops.object.select_all(action="DESELECT"); rig.select_set(True); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT"); inv = rig.matrix_world.inverted()
for b in rig.data.edit_bones: b.use_connect = False
for b in rig.data.edit_bones: d = b.tail - b.head; r = b.roll; h = inv @ P_[b.name]; b.head = h; b.tail = h + d; b.roll = r
bpy.ops.object.mode_set(mode="OBJECT"); rig.animation_data_clear(); [bpy.data.actions.remove(a) for a in list(bpy.data.actions)]
for o in made: o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted(); m = o.modifiers.new("Armature", "ARMATURE"); m.object = rig
for o in [o for o in bpy.data.objects if o not in made and o != rig]: bpy.data.objects.remove(o)
rig.name = who; print("B", who, {o.name: len(o.data.polygons) for o in made}, "골반", round(P_["Hips"].z, 3), "머리 뼈", round(P_["Head"].z, 3), "키", round(max(max(v.co.z for v in o.data.vertices) for o in made), 3))
bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in made + [rig]]; bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(filepath=f"{out}/{who}_bare.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", path_mode="STRIP", use_armature_deform_only=False)
# 확인 그림: 쉬는 자세와, 팔을 내린 자세
s = bpy.context.scene; s.render.engine = "BLENDER_WORKBENCH"; s.display.shading.light = "STUDIO"; s.display.shading.color_type = "MATERIAL"; s.render.resolution_x, s.render.resolution_y = 620, 1000; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.lens = 60; [setattr(o, "hide_render", o.name.endswith("LOD1")) for o in made]
def shot(n, az): a = math.radians(az); c = Vector((0, 0, .95)); cam.location = c + Vector((math.cos(a), math.sin(a), .05)) * 4.2; cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}/{who}_{n}.png"; bpy.ops.render.render(write_still=True)
shot("rest", 0)
for b, ax in (("UpperArm_L", -38), ("UpperArm_R", 38)): q = rig.pose.bones[b]; M = q.bone.matrix_local.to_3x3(); w = Matrix.Rotation(math.radians(ax), 3, "X"); q.rotation_mode = "QUATERNION"; q.rotation_quaternion = (M.inverted() @ w @ M).to_quaternion()
for b, ax in (("UpperLeg_L", -50), ("LowerLeg_L", 60)): q = rig.pose.bones[b]; M = q.bone.matrix_local.to_3x3(); w = Matrix.Rotation(math.radians(ax), 3, "Y"); q.rotation_mode = "QUATERNION"; q.rotation_quaternion = (M.inverted() @ w @ M).to_quaternion()
bpy.context.view_layer.update(); shot("pose", 35)
