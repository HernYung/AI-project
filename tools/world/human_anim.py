"""사람 동작(human_clips.py)을 뼈대에 굽고 Human.fbx, Human.json과 필름 그림을 낸다.
사용: blender -b --python human_anim.py -- 출력폴더 [구운 몸 폴더(…/suit_player) | 몸.blend/.fbx | -] [동작,동작|all] [film|nofilm|filmonly|hands(총 쥔 손 가까이)]
몸이 -이면 출력폴더 옆 ../../human/suit_player를 쓰고, 그것도 없으면 human_kit 치수의 뼈대와 단순한 몸으로 돈다. FBX에는 뼈대와 테이크(Human|<동작>)만 들어간다(그물은 몸 FBX에 있다)."""
import bpy, sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import numpy as np
from mathutils import Matrix, Vector
import human_motion as h, human_clips as hc
a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; BODY = a[1] if len(a) > 1 and a[1] != "-" else None; NAMES = hc.ORDER if len(a) < 3 or a[2] == "all" else a[2].split(","); MODE = a[3] if len(a) > 3 else "film"; os.makedirs(OUT, exist_ok=True); _k = os.path.normpath(f"{OUT}/../../human/suit_player"); BODY = BODY or (_k if os.path.exists(f"{_k}/suit_player_low.blend") else None); T0 = time.time()
def log(*x): print("G", f"{time.time() - T0:5.0f}s", *x, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = 30
NEED = "Hips Spine Chest UpperChest Neck Head".split() + [f"{b}_{d}" for d in "LR" for b in "Shoulder UpperArm LowerArm Hand UpperLeg LowerLeg Foot Toe".split()] + [f"{f}_{k}_{d}" for d in "LR" for f in h.F5 for k in (1, 2, 3)]
def standin():
    global S
    try:
        import human_kit as hk; hk.begin("Human", OUT); sk = h.Skel({n: dict(p=p, h=list(q), t=list(t)) for n, (p, q, t) in hk.ck.BONES.items()}); bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = 30; log("뼈대 치수: human_kit")
    except Exception as e: import traceback; traceback.print_exc(); log("human_kit을 못 읽어 시험용 뼈대로", e); sk = h.standin()
    ad = bpy.data.armatures.new("Human"); rig = bpy.data.objects.new("Human", ad); S.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
    for i, n in enumerate(sk.n):
        b = ad.edit_bones.new(n); b.head, b.tail = sk.H[i], sk.T[i]
        if sk.par[i] >= 0: b.parent = ad.edit_bones[sk.n[sk.par[i]]]
    bpy.ops.object.mode_set(mode="OBJECT"); R = dict(UpperArm=.055, LowerArm=.052, Hand=.035, UpperLeg=.085, LowerLeg=.06, Foot=.045, Toe=.035, Spine=.13, Chest=.14, UpperChest=.15, Hips=.14, Neck=.06, Head=.12, Shoulder=.05)
    for i, n in enumerate(sk.n):
        if n == "Root": continue
        r = R.get(n.split("_")[0], .013); p, q = Vector(sk.H[i]), Vector(sk.T[i]); bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=(q - p).length + r * .8, location=(p + q) / 2, rotation=(q - p).to_track_quat("Z", "Y").to_euler()); o = bpy.context.object; o.vertex_groups.new(name=n).add(range(len(o.data.vertices)), 1, "REPLACE"); o.modifiers.new("A", "ARMATURE").object = rig; o.color = (.8, .45, .2, 1) if n.endswith("_L") else (.25, .5, .85, 1) if n.endswith("_R") else (.45, .47, .38, 1)
    return rig
if BODY:
    if os.path.isdir(BODY): import human_kit as hk; hk.wake(os.path.basename(BODY.rstrip("/")), BODY); S = bpy.context.scene; S.render.fps = 30
    elif BODY.endswith(".blend"): bpy.ops.wm.open_mainfile(filepath=BODY); S = bpy.context.scene; S.render.fps = 30
    else: bpy.ops.import_scene.fbx(filepath=BODY)
    RIG = next(o for o in bpy.data.objects if o.type == "ARMATURE" and "Hips" in o.data.bones)
else: RIG = standin()
bpy.context.view_layer.update(); MW = RIG.matrix_world.copy(); BN = {b.name: b for b in RIG.data.bones}; miss = [n for n in NEED if n not in BN]; log("뼈대", RIG.name, len(BN), "빠진 뼈", miss, "배율", tuple(round(x, 3) for x in MW.to_scale())); assert not miss
keep = [b for b in BN if b in NEED or b == "Root"]; bones = {}
for n in keep:
    p = BN[n].parent
    while p and p.name not in keep: p = p.parent
    bones[n] = dict(p=p.name if p else None, h=list(MW @ BN[n].head_local), t=list(MW @ BN[n].tail_local))
MESH = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == RIG for m in o.modifiers)]; heel, sole = -.075, 0.
if BODY:
    Q = [o.matrix_world @ v.co for o in MESH for g in [o.vertex_groups.get("Foot_L")] if g for v in o.data.vertices if any(e.group == g.index and e.weight > .5 for e in v.groups)]
    if Q: sole = min(q.z for q in Q); heel = min(q.x for q in Q if q.z < sole + .025) - bones["Foot_L"]["h"][0] + .012
surf = {}
if BODY:                                                                                   # 뼈마다 살 표면에서 가장 튀어나온 점들(누웠을 때 바닥에 앉히는 데 쓴다)
    k = np.arange(90) + .5; ph = np.arccos(1 - 2 * k / 90); th = np.pi * (1 + 5 ** .5) * k; DR = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1); got = {}
    for o in MESH:
        nm = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            if v.groups: g = max(v.groups, key=lambda e: e.weight); got.setdefault(nm[g.group], []).append(tuple(o.matrix_world @ v.co))
    for b, q in got.items():
        if b not in keep or b == "Root": continue
        q = np.array(q); q = q[q[:, 2] < 1.86] if b == "Head" else q; surf[b] = np.unique(q[np.argmax(q @ DR.T, 0)], axis=0).round(4).tolist()
sk = h.Skel(bones, heel, sole); sk.surf = surf or None; h.use(sk); json.dump(dict(bones=bones, heel=heel, sole=sole, surf=surf), open(f"{OUT}/skeleton.json", "w"), indent=0); log("발", "뒤꿈치", round(heel, 3), "바닥", round(sole, 4), "발목", round(sk.ank, 3), "팔", sk.arm["L"], "다리", sk.leg["L"])
RIG.animation_data_clear(); RIG.name = "Human"; RIG.data.name = "Human"; RIG.animation_data_create(); PB = RIG.pose.bones
for b in PB: b.rotation_mode = "QUATERNION"; b.matrix_basis = Matrix()
REST = {n: np.array((MW @ BN[n].matrix_local).to_3x3().normalized()) for n in keep}; ACT = {}; INFO = {}; Wi = np.array(MW.to_3x3().inverted()); r2 = lambda v: round(float(v), 4)
def bake(n):
    m = hc.make(n); act = bpy.data.actions.new(n); act.use_fake_user = True; RIG.animation_data.action = act; slot = act.slots.new("OBJECT", "Human"); RIG.animation_data.action_slot = slot; cb = act.layers.new("L").strips.new(type="KEYFRAME").channelbag(slot, ensure=True); fr = np.arange(1, m.T + 1, dtype=float)
    def put(path, i, v, g): c = cb.fcurves.new(path, index=i, group_name=g); c.keyframe_points.add(m.T); c.keyframe_points.foreach_set("co", np.stack([fr, v], 1).ravel().astype(np.float32)); c.keyframe_points.foreach_set("interpolation", [1] * m.T); c.update()
    for b in keep:                                                                         # 부모에 대한 쉬는 자세 대비 회전
        i = sk.i[b]; p = sk.par[i]; D = m.G[:, i] if p < 0 else h.tr(m.G[:, p]) @ m.G[:, i]; q = h.cont(h.quat(REST[b].T @ D @ REST[b])); [put(f'pose.bones["{b}"].rotation_quaternion', k, q[:, k], b) for k in range(4)]
    p = bones["Hips"]["p"]; d = m.hip - sk.h("Hips"); L = np.array((BN["Hips"].matrix_local.to_3x3()).inverted()) @ Wi; [put('pose.bones["Hips"].location', k, (d @ L.T)[:, k], "Hips") for k in range(3)]; ACT[n] = act; INFO[n] = hc.info(n); return m
bad = []
for n in NAMES:
    m = bake(n); k = (m.T - 1) // 2; S.frame_set(k + 1); P = m.fk()[k]; e = max((MW @ PB[b].head - Vector(P[sk.i[b]])).length for b in keep); bad.append(e); c = h.check(m); INFO[n]["_check"] = c; log(n, m.T, "뼈 자리 차이(mm)", round(e * 1000, 2), "미끄럼", c["slip"], "이음매", c["seam"], "무릎", c["knee"], "뚫림", c["in"], "손 모자람", c["miss"], "바닥", c["low"])
log("뼈 자리 가장 큰 차이(mm)", round(max(bad) * 1000, 2))
def rest():
    RIG.animation_data.action = None
    for b in PB: b.matrix_basis = Matrix()
    bpy.context.view_layer.update()
GUN = []
def gun(m, k):
    """총 든 동작이면 소총을 총 자리에 놓고, 아니면 숨긴다."""
    if not GUN:
        before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/gear/arms/carbine_scout/carbine_scout.fbx")); G = [o for o in bpy.data.objects if o not in before]; mt = bpy.data.materials.new("gun"); mt.diffuse_color = (.35, .37, .40, 1); [o.data.materials.clear() or o.data.materials.append(mt) for o in G if o.type == "MESH"]; GUN.append([(o, o.matrix_world.copy()) for o in G if o.parent not in G]); GUN.append([o for o in G if o.type == "MESH"])
    for o in GUN[1]: o.hide_render = not m
    if m: X = Matrix.Translation(Vector(m.gun[0][k])) @ Matrix(m.gun[1][k].tolist()).to_4x4(); [setattr(o, "matrix_world", X @ M0) for o, M0 in GUN[0]]
def film(names, fn, n=8, w=300, hh=330):
    """동작마다 앞옆 모습과 앞모습 두 줄."""
    S.render.engine = "BLENDER_WORKBENCH"; d = S.display.shading; d.light = "STUDIO"; d.color_type = "TEXTURE" if BODY else "OBJECT"; d.show_cavity = True; d.show_shadows = True; S.display.render_aa = "5"; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = w, hh, 100; S.render.image_settings.file_format = "PNG"; S.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.get("fcam") or bpy.data.objects.new("fcam", bpy.data.cameras.new("fcam")); cam.name = "fcam"; cam.name in S.collection.objects or S.collection.objects.link(cam); S.camera = cam; cam.data.type = "ORTHO"; cam.data.clip_start = .01
    if not bpy.data.objects.get("floor"): bpy.ops.mesh.primitive_plane_add(size=5, location=(0, 0, -.001)); o = bpy.context.object; o.name = "floor"; o.color = (.32, .30, .27, 1); mt = bpy.data.materials.new("floor"); mt.diffuse_color = (.32, .30, .27, 1); o.data.materials.append(mt)
    rows = []
    for nm in names:
        m = hc.make(nm); RIG.animation_data.action = ACT[nm]; RIG.animation_data.action_slot = ACT[nm].slots[0]; P = m.fk(); lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0); c = Vector(((lo + hi) / 2).tolist()); wide = max(2.0, float(np.linalg.norm((hi - lo)[:2])) + .5); c.z = min(c.z, .98) if hi[2] > 1.2 else .35
        for v in (Vector((.45, -1, .22)), Vector((1, .28, .15))):
            row = []; cam.data.ortho_scale = max(wide, 2.15) * (1 if hh >= w else w / hh); cam.location = c + v.normalized() * 6; cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
            for i in range(n):
                k = round((m.T - 1) * i / (n - (0 if m.info["loop"] else 1))); S.frame_set(1 + k); gun(m if nm.startswith("Rifle") else None, k); S.render.filepath = f"{OUT}/_f.png"; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(S.render.filepath, check_existing=False); px = np.empty(w * hh * 4, np.float32); im.pixels.foreach_get(px); row.append(px.reshape(hh, w, 4)); bpy.data.images.remove(im)
            rows.append(np.concatenate(row, 1))
    if not rows: return
    A = np.concatenate(rows[::-1], 0); A[..., :3] = np.clip(A[..., :3], 0, 1) ** .6; im = bpy.data.images.new("film", A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = f"{OUT}/{fn}.jpg"; im.file_format = "JPEG"; im.save(); bpy.data.images.remove(im); os.remove(f"{OUT}/_f.png"); log("그림", fn, names)
def closeup(names, fn, n=4, w=460):
    """손과 총을 가까이서 본다. 총은 carbine_scout를 총 자리에 놓는다."""
    film(names[:0], "_"); S.render.resolution_x = S.render.resolution_y = w; cam = S.camera; cam.data.ortho_scale = .8; rows = []
    for nm in names:
        m = hc.make(nm); RIG.animation_data.action = ACT[nm]; RIG.animation_data.action_slot = ACT[nm].slots[0]; P = m.fk()
        for v in (Vector((.5, -1, .25)), Vector((.6, 1, .1))):
            row = []
            for i in range(n):
                k = round((m.T - 1) * i / n); S.frame_set(k + 1); gun(m if m.gun else None, k)
                c = Vector(((P[k, sk.i["Hand_R"]] + P[k, sk.i["Hand_L"]]) / 2).tolist()); cam.location = c + v.normalized() * 6; cam.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler(); S.render.filepath = f"{OUT}/_f.png"; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(S.render.filepath, check_existing=False); px = np.empty(w * w * 4, np.float32); im.pixels.foreach_get(px); row.append(px.reshape(w, w, 4)); bpy.data.images.remove(im)
            rows.append(np.concatenate(row, 1))
    A = np.concatenate(rows[::-1], 0); im = bpy.data.images.new("film", A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = f"{OUT}/{fn}.jpg"; im.file_format = "JPEG"; im.save(); log("그림", fn)
if MODE == "hands": closeup(NAMES, "hands"); log("끝"); sys.exit(0)
if MODE != "filmonly":
    rest(); ad = RIG.animation_data
    for n, act in ACT.items(): t = ad.nla_tracks.new(); t.name = n; s = t.strips.new(n, 1, act); s.name = n; s.action_slot = act.slots[0]
    J = dict(name="Human", fps=30, rig="Human", forward="+X", inPlace=True, clips={n: {k: v for k, v in i.items() if k != "_check"} for n, i in INFO.items()}, notes=dict(speed="m/s. dir은 (앞, 왼쪽). 제자리 동작이라 몸을 이 속도로 옮기면 발이 미끄러지지 않는다", turn="도/초. 왼쪽이 +", steps="발이 땅에 닿는 때(초)와 발. 발소리용", hit="타격(또는 맞는) 순간(초)", Downed="GetUp의 첫 자세와 같다. 일어난 뒤 두 발 자리가 원점이다", LieCryo="세워 둔 캡슐용", Sit="앉는 면 높이 0.61m, 의자 가운데는 0.38m 뒤"), weapon=dict(about="총을 든 동작에서 Hand_R 기준 총 원점(손잡이 윗면)과 축. arms_fp의 P_Weapon_R과 같은 손 좌표", handAxes={d: dict(finger=[r2(x) for x in sk.tri[d][:, 0]], thumb=[r2(x) for x in sk.tri[d][:, 1]], back=[r2(x) for x in sk.tri[d][:, 2]]) for d in "LR"}, origin=[r2(x) for x in sk.tri["R"] @ (h.GC * .1)], forward=[r2(x) for x in sk.tri["R"] @ h.WX], up=[r2(x) for x in sk.tri["R"] @ h.WZ], supportFromOrigin=[r2(x) for x in h.SUPX]), check={n: i["_check"] for n, i in INFO.items()})
    json.dump(J, open(f"{OUT}/Human.json", "w", encoding="utf8"), ensure_ascii=False, indent=1, default=float); extra = [b for b in BN if b not in keep]; log("동작에 쓰지 않은 뼈", extra)
    bpy.ops.object.select_all(action="DESELECT"); RIG.hide_set(False); RIG.select_set(True); bpy.context.view_layer.objects.active = RIG; S.frame_start = S.frame_end = 1
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/Human.fbx", use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True, bake_anim_simplify_factor=.1, apply_scale_options="FBX_SCALE_ALL"); log("FBX", round(os.path.getsize(f"{OUT}/Human.fbx") / 1e6, 1), "MB")
    [ad.nla_tracks.remove(t) for t in list(ad.nla_tracks)]
if MODE != "nofilm":
    for i in range(0, len(NAMES), 6): film(NAMES[i:i + 6], f"film_{i // 6 + 1}" if len(NAMES) > 8 else "film_part")
if MODE != "filmonly":
    chk = {n: {b: hc.make(n).fk()[:, sk.i[b]] for b in ("Head", "Hand_L", "Hand_R", "Index_3_R", "Toe_L", "Toe_R")} for n in NAMES}; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps = 30; bpy.ops.import_scene.fbx(filepath=f"{OUT}/Human.fbx"); r = next(o for o in bpy.data.objects if o.type == "ARMATURE"); got = []; w = 0
    for act in bpy.data.actions:
        n = next((x for x in act.name.split("|") if x in chk), None)
        if not n: continue
        r.animation_data.action = act; r.animation_data.action_slot = act.slots[0]; got.append(n)
        for k in range(0, len(chk[n]["Head"]), 5): bpy.context.scene.frame_set(1 + k); w = max(w, max((r.matrix_world @ r.pose.bones[b].head - Vector(q[k])).length for b, q in chk[n].items()))
    log("다시 불러옴", len(got), "개, 빠진 것", sorted(set(NAMES) - set(got)), "이름 보기", [x.name for x in bpy.data.actions][:2], "가장 큰 차이(mm)", round(w * 1000, 2))
log("끝")
