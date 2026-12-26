"""강화복을 게임용으로 내보낸다: 뼈대(더한 뼈와 실린더 뼈 포함), 저폴리 0~2단계, 동작, 제약 정보. Unity 폴더에는 넣지 않는다.
1) python worksuit_ship.py 원본폴더 motion                → ship/motion.npz(뼈마다 자세 행렬), ship/Suit.json
2) blender -b --python worksuit_ship.py -- 원본폴더 fbx    → ship/Suit.fbx(모형), Suit_Anim.fbx(동작 20), Suit.blend (텍스처는 worksuit_bake.py tex가 만든 것을 ship/에 옮긴다)
더한 뼈와 실린더 뼈에도 동작마다 키를 박으므로 게임에서는 제약 없이 그대로 움직인다. Suit.json의 constraints는 게임이 손·발·몸통을 따로 돌릴 때(IK, 조준) 다시 셈하는 식이다."""
import sys, os, json, time; import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True; T0 = time.time(); log = lambda *a: print("G", f"{time.time() - T0:4.0f}s", *a, flush=True)
CLIPS = "Idle Walk WalkBack StrafeL StrafeR Run Sprint TurnL TurnR CrouchIdle CrouchWalk JumpStart JumpAir JumpLand RifleIdle RifleAim RifleFire RifleReload RifleWalk RifleRun".split()
CY = np.array([[0., 1, 0], [0, 0, 1], [1, 0, 0]]); UN = np.array([[0., -1, 0], [0, 0, 1], [1, 0, 0]])      # 만든 좌표(앞 X, 왼쪽 Y, 위 Z) → FBX(위 Y, 앞 Z), → Unity(오른쪽 X, 위 Y, 앞 Z)
def screen(out, O0):
    """손목 화면 한 장(네 점, 쉬는 자세): 왼아래팔을 가슴 앞에 가로로 들고 볼 때 바로 서게. 게임이 그림을 바꿀 수 있도록 재질과 메시를 따로 둔다. → 점 넷(왼아래, 오른아래, 오른위, 왼위), 바깥 방향"""
    d = np.load(out + "/p_armL.npz"); i = [str(x) for x in d["names"]].index("screen"); V = d["V"][np.unique(d["F"][d["M"] == i])].astype(float); F = dict(zip([str(x) for x in d["FRn"]], d["FRm"]))["LowerArm_L"][:3, :3]; F = F / np.linalg.norm(F, axis=0); c = V.mean(0); n = np.linalg.svd(V - c, full_matrices=False)[2][2]; n = n * np.sign(n @ F[:, 1]); a = -F[:, 2]; a = a - n * (a @ n); a /= np.linalg.norm(a); b = np.cross(n, a); q = (V - c) @ np.stack([a, b, n], 1); m, M = q.min(0), q.max(0); P = np.array([c + a * x + b * y + n * (M[2] + .0006) for x, y in ((m[0], m[1]), (M[0], m[1]), (M[0], M[1]), (m[0], M[1]))]); T = O0["LowerArm_L"]; return P @ T[:3, :3].T + T[:3, 3], T[:3, :3] @ n
def motion(out):
    import worksuit_rig as w, human_clips as hc; h = w.h; R = w.Rig(out); K = R.SU; h.use(K); D = {}; I4 = np.eye(4); os.makedirs(out + "/ship", exist_ok=True); O0 = R.pose(h.M(1), 0); O0 = {b: m @ R.X(b) for b, m in O0.items()}; par = {n: b["p"] for n, b in R.B.items()}; head = {n: np.array(b["h"]) for n, b in R.B.items()}; tail = {n: np.array(b["t"]) for n, b in R.B.items()}; at = lambda m, p: m[:3, :3] @ np.asarray(p) + m[:3, 3]
    for n, p in R.add.items(): par[n] = p; head[n] = at(O0[n], R.FR[n][:3, 3]); q = tail[p] - head[p]; tail[n] = head[n] + q / np.linalg.norm(q) * .12
    rams = {}
    for q in R.rams:
        n = q["n"]; a, b = at(O0[n + "_a"], q["a"]), at(O0[n + "_b"], q["b"]); u = w.unit(b - a); par[n + "_a"], par[n + "_b"] = q["A"], q["B"]; head[n + "_a"], tail[n + "_a"], head[n + "_b"], tail[n + "_b"] = a, a + u * .10, b, b - u * .10
        if q.get("mid"): par[n + "_m"] = n + "_a"; head[n + "_m"] = (a + b) / 2; tail[n + "_m"] = head[n + "_m"] + u * .08
        rams[n] = dict(barrel=n + "_a", rod=n + "_b", mid=n + "_m" if q.get("mid") else None, barrelParent=q["A"], rodParent=q["B"], barrelLength=round(q["bar"], 4), rodLength=round(q["rod"], 4), restLength=round(float(np.linalg.norm(b - a)), 4), axis=np.round(UN @ u, 5).tolist(), range=[9., 0.], slack=9.)
    par["Weapon"] = "Root"; head["Weapon"] = np.zeros(3); tail["Weapon"] = np.array((.2, 0, 0)); order = list(par); done = []
    while len(done) < len(order): done += [n for n in order if n not in done and (par[n] is None or par[n] in done)]
    order = done; J = {}; inv0 = {n: np.linalg.inv(O0[n]) if n in O0 else I4 for n in order}; bad = {}
    for c in CLIPS:
        m = R.clip(c); P = np.zeros((m.T, len(order), 4, 4), np.float32); Tc = m.info.get("T"); lp = bool(m.info.get("loop")); low = 9
        for k in range(m.T):
            O = R.pose(m, k)
            for i, n in enumerate(order):
                if n == "Weapon": M = I4.copy(); m.gun and (M.__setitem__((slice(3), slice(3)), m.gun[1][k]), M.__setitem__((slice(3), 3), m.gun[0][k]))
                else: M = O[n] @ R.X(n) @ inv0[n] if n in O else I4
                P[k, i] = M
            for n, (d, rod, bar, _) in R.gap.items():
                r = rams[n]; r["range"] = [min(r["range"][0], round(float(d), 4)), max(r["range"][1], round(float(d), 4))]; q = [x for x in R.rams if x["n"] == n][0]; s = (bar + rod - d) if not q.get("mid") else 9
                if s < .005 or d - rod < .002: bad.setdefault(c, {}).setdefault(n, []).append((k, round(s * 1000), round((d - rod) * 1000)))
        if Tc: P = np.concatenate([P, P[:1]]); L = Tc; t = np.arange(m.T + 1) * Tc / m.T
        else: t = np.arange(m.T) / 30.; L = t[-1]
        D["P_" + c] = P; D["t_" + c] = t; i = hc.info(c) if c in hc.CLIPS else {}; J[c] = dict(length=round(float(L), 4), loop=lp, about=i.get("about", ""), speed=round(float(m.info.get("speed", i.get("speed", 0)) or 0) * (1 if Tc else R.k), 3), **{k: i[k] for k in ("dir", "events", "turn", "leave") if k in i})
        if not Tc and "steps" in i: J[c]["steps"] = i["steps"]
        elif Tc: J[c]["steps"] = [[0., "L"], [round(Tc / 2, 3), "R"]]
        log(c, len(P), "장", round(float(L), 2), "초")
    log("실린더 빠짐·바닥(가장 나쁜 물림, 바닥 mm)", {c: {n: (min(x[1] for x in v), min(x[2] for x in v), len(v)) for n, v in q.items()} for c, q in bad.items()} or "없음"); np.savez_compressed(out + "/ship/motion.npz", order=np.array(order), par=np.array([par[n] or "" for n in order]), head=np.array([head[n] for n in order]), tail=np.array([tail[n] for n in order]), O0=np.array([O0.get(n, I4) for n in order]), **D)
    rd = lambda v: np.round(np.asarray(v, float), 4).tolist(); un = lambda v: rd(UN @ np.asarray(v, float)); add = {}
    for d, s in (("_L", 1), ("_R", -1)):
        add["Pauldron" + d] = dict(parent="Shoulder" + d, rule="가슴(UpperChest) 틀에서 쉬는 위팔 방향을 지금 위팔 방향으로 옮기는 회전의 amount만큼만 돈다", amount=w.PAUL, amountRun=.85, restArm=un(R.arm0[d]), slide=[dict(axis=un([0, w.SLIDE * s, .016]), by="위팔을 옆으로 든 각", deg=[14, 58]), dict(axis=un([0, -.012 * s, .055]), by="위팔을 든 각", deg=[35, 110])])
        add["Knee" + d] = dict(parent="UpperLeg" + d, rule="UpperLeg와 LowerLeg 회전을 amount로 섞고, 무릎을 15~80도 굽히는 동안 slide만큼 판 틀에서 밀린다", amount=w.KNEE, slide=un(w.KIN)); add["HipPlate" + d] = dict(parent="Hips", rule="Hips와 UpperLeg 회전을 amount로 섞는다. 경첩은 이 뼈의 머리", amount=.42, follow="UpperLeg" + d); add["AnkleGuard" + d] = dict(parent="LowerLeg" + d, rule="LowerLeg와 Foot 회전을 amount로 섞는다. 머리는 LowerLeg에 붙는다", amount=.5, follow="Foot" + d)
        add["LowerArm" + d] = dict(parent="UpperArm" + d, rule="팔꿈치를 12도 넘게 굽히면 UpperArm과 LowerArm을 제 길이 축으로 돌려 팔꿈치 원판의 축을 굽힘 축에 맞춘다. 남는 비틀림은 Hand(손목 링)가 받는다", deg=[12, 30])
    add["Visor"] = dict(parent="Head", rule="X축으로 돌려 연다(평소 0, 닫힘)"); add["Antenna"] = dict(parent="UpperChest", rule="X축으로 눕힌다(평소 0)"); add["Weapon"] = dict(parent="Root", rule="총을 든 동작에서 총 원점(손잡이 윗면), +Z 총구, +Y 위. 재장전에서는 왼손이 총을 떠난다")
    json.dump(dict(name="Suit", fps=30, rig="Suit", forward="+Z", up="+Y", axes="Unity 좌표(오른쪽 X, 위 Y, 앞 Z), m. 모든 뼈의 기본 회전은 0이라 localRotation이 곧 기본 자세에서 돈 만큼이고, 축은 사람의 오른쪽·위·앞이다", inPlace=True, height=rd(2.2 if 0 else head["Head"][2]), clips=J, notes="동작에 모든 뼈의 키가 박혀 있어 제약 없이 재생해도 실린더와 판이 맞는다. 손·발을 게임에서 따로 옮긴 뒤에만 constraints를 순서대로(add, 그다음 rams) 다시 셈한다", constraints=dict(add=add, rams=rams, ramRule="barrel 뼈는 barrelParent에, rod 뼈는 rodParent에 머리(핀)가 붙고 기본 자세의 axis(통 쪽 핀에서 봉 쪽 핀으로)가 지금 두 핀을 잇는 방향을 보게 두 뼈를 함께 돌린다. mid 뼈는 두 핀의 가운데, 방향은 barrel과 같다. 핀 사이는 range(동작에서 잰 값, m) 안에서만 움직인다")), open(out + "/ship/Suit.json", "w", encoding="utf8"), ensure_ascii=False, indent=1, default=float); log("motion", round(os.path.getsize(out + "/ship/motion.npz") / 1e6, 1), "MB 뼈", len(order))
    for r in rams.values(): r.pop("slack", 0)
def quat(R):
    """(n,3,3) → (n,4) wxyz, 앞뒤가 튀지 않게 부호를 잇는다."""
    from mathutils import Matrix; q = np.array([Matrix(m.tolist()).to_quaternion() for m in R]); s = np.sign((q[1:] * q[:-1]).sum(1)); s[s == 0] = 1; q[1:] *= np.cumprod(s)[:, None]; return q
def check(fn):
    """파일에 적힌 뼈의 시작 회전과 배율이 0과 1인지 본다."""
    from io_scene_fbx import parse_fbx; R, _ = parse_fbx.parse(fn); O = next(e for e in R.elems if e.id == b"Objects"); bad = []
    for m in O.elems:
        if m.id != b"Model": continue
        for x in next(q for q in m.elems if q.id == b"Properties70").elems:
            if x.props[0] in (b"Lcl Rotation", b"PreRotation", b"PostRotation", b"Lcl Scaling"): e = np.abs(np.array(x.props[4:7]) - (1 if b"Scal" in x.props[0] else 0)).max(); e > 1e-3 and bad.append((m.props[1].split(b"\0")[0].decode(), x.props[0].decode(), float(e)))
    assert not bad, ("뼈에 기본 회전이 남았다", len(bad), bad[:4]); log("뼈 기본 회전 0, 배율 1")
def fbx(out):
    import bpy; from mathutils import Matrix, Vector; Z = np.load(out + "/ship/motion.npz"); order = [str(x) for x in Z["order"]]; par = [str(x) for x in Z["par"]]; O0 = {n: m for n, m in zip(order, Z["O0"])}; bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = 30; ad = bpy.data.armatures.new("Suit"); rig = bpy.data.objects.new("Suit", ad); S.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
    for i, n in enumerate(order):
        b = ad.edit_bones.new(n); q = CY @ Z["head"][i]; b.head, b.tail, b.roll = q, q + (0, max(.03, float(np.linalg.norm(Z["tail"][i] - Z["head"][i]))), 0), 0.      # 모두 같은 쪽으로 세운다: 뼈에 기본 회전이 남지 않아 축이 곧 사람의 오른쪽·위·앞이다
        if par[i]: b.parent = ad.edit_bones[par[i]]
    bpy.ops.object.mode_set(mode="OBJECT"); rest = np.array([np.array(ad.bones[n].matrix_local) for n in order]); ix = {n: i for i, n in enumerate(order)}; meshes = []; tri = {}; assert np.abs(rest[:, :3, :3] - np.eye(3)).max() < 1e-5; rig.matrix_world = Matrix.Rotation(np.pi / 2, 4, "X"); RS = {}
    for L in (0, 1, 2):
        with bpy.data.libraries.load(f"{out}/bake/L{L}.blend") as (a, b): b.objects = [x for x in a.objects if x.startswith("LOW_")]
        G = {}
        for o in b.objects:
            S.collection.objects.link(o); G.setdefault(o.data.materials[0].name.split(".")[0], []).append(o); me = o.data; nv = len(me.vertices); g = lambda k, t: (lambda a: (me.attributes[k].data.foreach_get("value", a), a)[1])(np.empty(nv, t)); b0, b1, w = g("b0", np.int32), g("b1", np.int32), g("w1", np.float32); bn = json.loads(o["bones"]); X = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", X); X = X.reshape(-1, 3); M = np.array([O0[x] for x in bn], np.float32); f = lambda i: np.einsum("nij,nj->ni", M[i, :3, :3], X) + M[i, :3, 3]
            X = f(b0) * (1 - w)[:, None] + f(b1) * w[:, None]; RS.setdefault(f"{L}_" + o.data.materials[0].name.split(".")[0], []).append((X.astype(np.float32), np.array([ix[x] for x in bn])[np.stack([b0, b1], 1)], w)); me.vertices.foreach_set("co", (X @ CY.T).astype(np.float32).ravel()); me.update()
            for i, x in enumerate(bn):
                k0, k1 = np.where((b0 == i) & (w < .999))[0], np.where((b1 == i) & (w > .001))[0]
                if len(k0) + len(k1):
                    vg = o.vertex_groups.new(name=x)
                    for k, ww in ((k0, 1 - w), (k1, w)):
                        v = np.round(ww[k], 3)
                        for q in np.unique(v): vg.add(k[v == q].tolist(), float(q), "ADD")
            for k in ("b0", "b1", "w1"): me.attributes.remove(me.attributes[k])
        for mn, O in G.items():
            bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in O]; bpy.context.view_layer.objects.active = O[0]; bpy.ops.object.join(); o = O[0]; o.name = o.data.name = {"Suit_Body": "Suit_Body_LOD0", "Suit_Arms": "Suit_Arms_LOD0", "Suit_L1": "Suit_LOD1", "Suit_L2": "Suit_LOD2"}[mn]; o.pop("bones", None); o.parent = rig; o.modifiers.new("A", "ARMATURE").object = rig; assert len(o.data.materials) == 1, (o.name, [m.name for m in o.data.materials]); meshes.append(o); tri[o.name] = len(o.data.polygons); m = o.data.materials[0]; m.name = mn; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); bs = nt.nodes.new("ShaderNodeBsdfPrincipled"); nt.links.new(bs.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0]); st = mn[5:]
            def tx(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(f"{out}/ship/{mn}_{k}.png", check_existing=True); x.image.colorspace_settings.name = "sRGB" if k in ("color", "emit") else "Non-Color"; return x.outputs[0]
            if os.path.exists(f"{out}/ship/{mn}_color.png"): sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tx("orm"), sp.inputs[0]); nt.links.new(tx("color"), bs.inputs["Base Color"]); nt.links.new(sp.outputs[1], bs.inputs["Roughness"]); nt.links.new(sp.outputs[2], bs.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tx("normal"), q.inputs[1]); nt.links.new(q.outputs[0], bs.inputs["Normal"]); nt.links.new(tx("emit"), bs.inputs["Emission Color"]); bs.inputs["Emission Strength"].default_value = 7
    P, _ = screen(out, O0); me = bpy.data.meshes.new("Suit_Screen"); me.from_pydata((P @ CY.T).tolist(), [], [(0, 1, 2, 3)]); me.uv_layers.new(name="UVMap").data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); o = bpy.data.objects.new("Suit_Screen", me); S.collection.objects.link(o); o.vertex_groups.new(name="LowerArm_L").add([0, 1, 2, 3], 1., "ADD"); o.parent = rig; o.modifiers.new("A", "ARMATURE").object = rig; m = bpy.data.materials.new("Suit_Screen"); me.materials.append(m); m.use_nodes = True; nt = m.node_tree; bs = [x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"][0]; bs.inputs["Base Color"].default_value = (.01, .015, .02, 1); bs.inputs["Roughness"].default_value = .25; x = nt.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(out + "/ship/Suit_Screen.png"); nt.links.new(x.outputs[0], bs.inputs["Emission Color"]); bs.inputs["Emission Strength"].default_value = 1.6; meshes.append(o)
    np.savez_compressed(out + "/ship/rest.npz", **{f"{k}|{q}": np.concatenate([x[i] for x in v]) for k, v in RS.items() for i, q in enumerate("VBW")})
    log("삼각형", tri); inv = np.linalg.inv; Lr = np.array([inv(rest[ix[p]]) @ rest[i] if p else rest[i] for i, p in enumerate(par)]); Li = inv(Lr); rig.animation_data_create(); acts = []
    for c in [k[2:] for k in Z.files if k.startswith("P_")]:
        P = Z["P_" + c].astype(float); fr = 1 + Z["t_" + c] * 30; c4 = np.eye(4); c4[:3, :3] = CY; P = c4 @ P @ c4.T; A_ = P @ rest[None]; act = bpy.data.actions.new(c); act.use_fake_user = True; rig.animation_data.action = act; slot = act.slots.new("OBJECT", "Suit"); rig.animation_data.action_slot = slot; cb = act.layers.new("L").strips.new(type="KEYFRAME").channelbag(slot, ensure=True); T = len(fr)
        def put(path, i, v, g): f = cb.fcurves.new(path, index=i, group_name=g); f.keyframe_points.add(T); f.keyframe_points.foreach_set("co", np.stack([fr, v], 1).ravel().astype(np.float32)); f.keyframe_points.foreach_set("interpolation", [1] * T); f.update()
        for i, n in enumerate(order):
            B = (Li[i][None] @ inv(A_[:, ix[par[i]]]) @ A_[:, i]) if par[i] else Li[i][None] @ A_[:, i]; q = quat(B[:, :3, :3]); [put(f'pose.bones["{n}"].rotation_quaternion', j, q[:, j], n) for j in range(4)]; np.abs(B[:, :3, 3]).max() > 2e-5 and [put(f'pose.bones["{n}"].location', j, B[:, j, 3], n) for j in range(3)]
        acts.append((c, act)); log(c, T)
    rig.animation_data.action = None
    for c, act in acts: t = rig.animation_data.nla_tracks.new(); t.name = c; s = t.strips.new(c, 1, act); s.name = c; s.action_slot = act.slots[0]; s.extrapolation = "NOTHING"
    for b in rig.pose.bones: b.matrix_basis = Matrix.Identity(4)
    S.frame_start = S.frame_end = 1; S.frame_set(-5); bpy.context.view_layer.update(); tilt = max(np.abs(np.array(b.matrix) - np.array(b.bone.matrix_local)).max() for b in rig.pose.bones); assert tilt < 1e-5, tilt      # FBX는 지금 자세를 뼈의 시작값으로 적는다: 기본 자세에서 내보내야 게임에서 뼈 회전이 0에서 시작한다
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in meshes + [rig]]; bpy.context.view_layer.objects.active = rig
    ex = lambda fn, ty, anim: bpy.ops.export_scene.fbx(filepath=f"{out}/ship/{fn}", use_selection=True, object_types=ty, mesh_smooth_type="FACE", use_tspace="MESH" in ty, path_mode="STRIP", add_leaf_bones=False, bake_anim=anim, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True, bake_anim_simplify_factor=.05, apply_scale_options="FBX_SCALE_ALL")
    ex("Suit.fbx", {"ARMATURE", "MESH"}, False)                                               # 모형과 동작을 나눈다: Unity는 동작이 든 파일을 꺼낼 때 뼈를 첫 동작의 자세로 세워 기본 회전이 0이 아니게 된다
    bpy.ops.object.select_all(action="DESELECT"); rig.select_set(True); ex("Suit_Anim.fbx", {"ARMATURE"}, True); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/ship/Suit.blend", compress=True); [check(f"{out}/ship/{k}") for k in ("Suit.fbx", "Suit_Anim.fbx")]; log("FBX", round(os.path.getsize(f"{out}/ship/Suit.fbx") / 1e6, 1), "MB")
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]; (motion if a[1] == "motion" else fbx)(a[0])
