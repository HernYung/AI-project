"""우주인 여섯(astro_engineer medic miner scout pilot guard)을 human_kit의 몸에 입혀 굽고 뼈대에 올린다. 형태는 astro_crew_six.py(numpy).
1) python astro_crew_six.py DATA                      조각을 npz로(시스템 파이썬, scipy 필요)
2) bash gb.sh astro_crew_build.py OUT DATA 할일 이름,…|all    할일 = look(굽지 않은 그림) bake save(뼈대, 비율, LOD1, fbx) 를 쉼표로
몸은 한 번 만들어 OUT/base.blend에 두고 여섯이 함께 쓴다. 키와 비율은 다 구운 뒤 뼈마다의 행렬로 몸·장비·뼈대를 같이 옮겨 넣는다(그래서 뼈 이름과 계층이 같다)."""
import sys, os, json, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from human_kit import *
import human_kit as hk, human_player as hp, astro_crew_parts as ap, astro_crew_six as six
a_ = sys.argv[sys.argv.index("--") + 1:]; OUTR, DATA, DO = a_[0], a_[1], a_[2].split(","); NAMES = list(six.CREW) if a_[3] == "all" else [n if n.startswith("astro_") else "astro_" + n for n in a_[3].split(",")]; TRIS = 34500; BASE = OUTR; SIZE = int(a_[4]) if len(a_) > 4 else 4096
C0 = arr((0, 0, 1.32))
NEW = dict(leather=((74, 54, 38), .72, 0, .35, .6), leather2=((52, 39, 30), .70, 0, .4, .6), hood=((94, 83, 62), .95, 0, 0, .5), hood2=((68, 60, 47), .95, 0, 0, .5), rope=((128, 112, 82), .95, 0, 0, .6), cord=((118, 105, 78), .95, 0, 0, .4), chalk=((176, 174, 160), .95, 0, 0, .2), chalk2=((40, 45, 60), .9, 0, 0, 0),
           skin1=((112, 82, 64), .6, 0, 0, 0), skin2=((88, 62, 48), .6, 0, 0, 0), skin3=((78, 58, 46), .6, 0, 0, 0), screen=((9, 13, 17), .25, 0, 0, 0), lens=((22, 38, 62), .10, 0, 0, 0), lensdark=((12, 16, 14), .12, 0, 0, 0), visor=((74, 54, 28), .22, .55, .5, .3), ore=((92, 124, 132), .35, 0, 0, .1), white2=((142, 141, 128), .52, .02, 1, 1))
sk.PAL.update(NEW); W.gk.WEAR0.update({k: (v[3], v[4]) for k, v in NEW.items()}); PAL0 = dict(sk.PAL)
# 사람마다: 안감 색, 먼지, 닳음(벗겨짐, 때), 도장·천 색조
LOOK = dict(
    astro_engineer=dict(cloth=(60, 58, 50), panel=(76, 70, 54), dust=((70, 60, 48), .30, .5), wear=(.75, .75), tint=dict(paint=(1.02, .99, .90), paint2=(1, .97, .90))),
    astro_medic=dict(cloth=(74, 77, 74), panel=(88, 92, 84), dust=((116, 100, 80), .22, .35), wear=(.35, .28), tint=dict(paint=(1, 1.04, 1.06), paint2=(1.08, 1.12, 1.12), canvas=(1.0, 1.12, 1.12), white=(.92, .92, .92))),
    astro_miner=dict(cloth=(70, 60, 47), panel=(86, 74, 54), dust=((138, 108, 76), .85, 1.5), wear=(1.0, 1.0), tint=dict(paint=(1.22, 1.08, .84), paint2=(1.18, 1.05, .84), dark=(1.25, 1.1, .9), canvas=(1.15, 1.0, .8), gun=(1.15, 1.03, .88))),
    astro_scout=dict(cloth=(64, 58, 47), panel=(80, 70, 52), dust=((128, 108, 82), .5, .8), wear=(.55, .5), tint=dict(paint=(1, .95, .84), paint2=(.95, .90, .78))),
    astro_pilot=dict(cloth=(92, 90, 80), panel=(76, 80, 78), dust=((116, 100, 80), .20, .3), wear=(.55, .40), tint=dict(paint=(.95, .98, 1.04), steel=(1.05, 1.05, 1.05), canvas=(.9, .98, 1.0))),
    astro_guard=dict(cloth=(44, 46, 44), panel=(54, 58, 50), dust=((104, 92, 74), .30, .5), wear=(.70, .5), tint=dict(shell=(.80, .84, .82), paint2=(.72, .76, .76), paint=(.8, .84, .84))))
_bm = ck.build_mats
def bm_():
    U = _bm(); m = bpy.data.materials.get("Glass")
    if m: b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Emission Strength"].default_value = 0; b.inputs["Alpha"].default_value = .32; m.surface_render_method = "BLENDED"
    return U
ck.build_mats = bm_
_gpu = ck.gpu
def gpu(n): S = _gpu(n * 3 if n > 10 else n); S.cycles.use_denoising = False; S.render.use_persistent_data = False; S.cycles.texture_limit_render = "2048"; return S          # 잡음 지우개가 메모리를 1GB쯤 쓴다
ck.gpu = hk.gpu = gpu

def units(): return {b: (arr(h) - C0) * 10 for b, (p, h, t) in BONES.items()}
def base():
    """함께 쓰는 몸과 팔. base.blend가 있으면 그것을 연다."""
    begin("astro_base", OUTR); ck.EMIT["Glass"] = ((14, 18, 20), 0); b = suit_body(.0028); f = f"{BASE}/base.blend"
    if not os.path.exists(f):
        HI = b.mesh(); dress(HI, b); arms(5200, screen=False); HI.name = "HI"; g = [o for o in PARTS if o.data.materials[0].name in ck.EMIT]; h = [o for o in PARTS if o not in g]
        for L, n in ((h, "ArmsHard"), (g, "ArmsGlow")):
            if L: pick(L); (bpy.ops.object.join() if len(L) > 1 else None); bpy.context.object.name = n
        PARTS.clear(); bpy.ops.wm.save_as_mainfile(filepath=f, compress=True); json.dump(dict(MATS=ck.MATS), open(f"{BASE}/base.json", "w"), default=float); ck.mem("몸")
    ck.MATS.update(json.load(open(f"{BASE}/base.json"))["MATS"]); return b
def gear(name):
    """npz의 조각들을 쉬는 자세(팔 40도)로 옮겨 단단한 것과 빛·유리 두 메시로 만든다."""
    D = np.load(f"{DATA}/{name}.npz"); J = units(); J.update({"HandEnd" + s: (arr(BONES["Hand" + s][2]) - C0) * 10 for s in ("_L", "_R")}); X = []; bones = [str(b) for b in D["bones"]]
    for b in bones:
        k, s = b[:-2], b[-2:]
        if k in ap.NEXT:
            A_, B_ = ap.limb_frame(ap.REF, k, s), ap.limb_frame(J, k, s); n = ap.NEXT[k] + s; e = np.linalg.norm(J[n] - J[b]) / np.linalg.norm(ap.REF[n] - ap.REF[b]); X.append(B_ @ np.diag([e, 1, 1, 1]) @ np.linalg.inv(A_))
        elif k in ("Foot", "Toe"): d = J["Foot" + s] - ap.REF["Foot" + s]; d[2] = 0; X.append(ap.T(*d))
        else: X.append(np.eye(4))
    X = np.stack(X); v = np.c_[D["v"], np.ones(len(D["v"]))]; P = np.einsum("nk,nkij,nj->ni", D["w"], X[D["b"]], v)[:, :3] / 10 + C0
    st = np.r_[0, np.cumsum(D["n"])]; F = [D["f"][st[i]:st[i + 1]].tolist() for i in range(len(D["n"]))]; mats = [str(m) for m in D["mats"]]; em = np.array([m in ck.EMIT for m in mats])[D["m"]]
    for flag, nm in ((False, "GearHard"), (True, "GearGlow")):
        ix = np.nonzero(em == flag)[0]
        if not len(ix): continue
        use = np.unique(np.concatenate([F[i] for i in ix])); mp = np.full(len(P), -1); mp[use] = np.arange(len(use)); o = ck.obj(nm, P[use], [tuple(int(mp[k]) for k in F[i]) for i in ix]); ms = sorted({int(D["m"][i]) for i in ix}); o.data.materials.clear(); [o.data.materials.append(bpy.data.materials.get(mats[k]) or bpy.data.materials.new(mats[k])) for k in ms]
        o.data.polygons.foreach_set("material_index", [ms.index(int(D["m"][i])) for i in ix]); pick(o); bpy.ops.object.shade_smooth_by_angle(angle=rad(36)); Wt = np.zeros((len(use), len(bones))); np.add.at(Wt, (np.arange(len(use))[:, None], D["b"][use]), D["w"][use]); hk._groups(o, Wt, bones); PARTS.append(o)
def cloth_bones(name):
    """그 사람의 조각이 쓰는 옷자락 뼈만 뼈대에 더한다."""
    D = np.load(f"{DATA}/{name}.npz"); u = {str(D["bones"][i]) for i in np.unique(D["b"][D["w"] > .01])}; [BONES.pop(b) for b in list(BONES) if b.startswith("Cloth_")]
    for b, (p, h, t) in ap.CLOTH_BONES.items():
        if b in u or b[:-1] + "2" in u: BONES[b] = (p, V(h / 10 + C0), V(t / 10 + C0))
def dressup(name):
    """몸을 열어 그 사람의 색과 장비를 입힌다."""
    bpy.ops.wm.open_mainfile(filepath=f"{BASE}/base.blend", load_ui=False); PARTS.clear(); q = LOOK[name]; O = bpy.data.objects; HI = O["HI"]; [O.remove(o) for o in list(O) if o.name not in ("HI", "ArmsHard", "ArmsGlow")]; [PARTS.append(O[n]) for n in ("ArmsHard", "ArmsGlow") if n in O]; ck.NAME, ck.OUT = name, f"{OUTR}/{name}"; os.makedirs(ck.OUT, exist_ok=True)
    sk.PAL.clear(); sk.PAL.update(PAL0); [sk.PAL.__setitem__(k, (tuple(min(235, c * t) for c, t in zip(PAL0[k][0], v)), *PAL0[k][1:])) for k, v in q["tint"].items()]; hk.WEAR[:] = q["wear"]; c, p = q["cloth"], q["panel"]; R = (30, 30, 29); d, da, dz = q["dust"]
    layers("body", [layer("suit", base=c, alt=tuple(v * .78 for v in c)), layer("suit", "panel", base=p, alt=tuple(v * .84 for v in p)), layer("rub", "bellow", base=R), layer("rub", "boots", base=tuple(v * 1.15 for v in R), rough=.62)], dust=(d, da), dust_z=(.0, dz), cavity=.55, edge=.22)
    cloth_bones(name); gear(name); log(name, "장비+팔 삼각형", hk.total()); return HI

# ---------- 비율: 구운 뒤 몸·장비·뼈대를 함께 옮긴다 ----------
MM = {}
def parent_(b): return "Root" if b == "Root" else re.sub(r"(Thumb|Index|Middle|Ring|Little)_\d", "Hand", b).replace("Toe", "Foot") if not b.startswith("Cloth_") else "UpperChest" if "Cape" in b else "Hips"
def warp(c):
    """BONES와 Mesh를 그 사람의 비율로."""
    N, M = six.joints(units(), c); MM.clear()
    for b in BONES:
        q = parent_(b); X = np.eye(4) if q == "Root" else M[q]; Y = np.eye(4); Y[:3, :3] = X[:3, :3]; Y[:3, 3] = C0 + X[:3, 3] / 10 - X[:3, :3] @ C0; MM[b] = Y
    f = lambda b, p: V((MM[b] @ np.r_[arr(p), 1])[:3]); [BONES.__setitem__(b, (p, f(b, h), f(b, t))) for b, (p, h, t) in list(BONES.items())]
    o = bpy.data.objects["Mesh"]; P = getP(o); g = [x.name for x in o.vertex_groups]; Wt = np.zeros((len(P), len(g)), F32)
    for v in o.data.vertices:
        for q in v.groups: Wt[v.index, q.group] = q.weight
    Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-6); X = np.stack([MM.get(n, np.eye(4)) for n in g]); Q = np.einsum("nk,kij,nj->ni", Wt, X, np.c_[P, np.ones(len(P))])[:, :3]; o.data.vertices.foreach_set("co", Q.astype(F32).ravel()); o.data.update()
def drape(p):
    """자세 p에 옷자락 뼈의 회전을 더한다: 앞자락은 앞으로 든 허벅지를, 뒷자락은 뒤로 뻗은 허벅지를 따라간다. Unity의 ClothFollow.cs와 같은 셈."""
    p = dict(p); G = ck.solve(p)[0]; Hi = Matrix(G["Hips"]).inverted()
    for s in "LR":
        v = Hi @ Matrix(G["UpperLeg_" + s]) @ V((0, 0, -1)); kn = math.degrees((Matrix(G["UpperLeg_" + s]).inverted() @ Matrix(G["LowerLeg_" + s]) @ V((0, 0, -1))).angle(V((0, 0, -1))))
        for f, g in (("F", 1), ("B", -1)):
            if f"Cloth_{f}{s}_1" not in BONES: continue
            d = V((v.x, v.y * .7, v.z)) if v.x * g > 0 else V((0, v.y * .7, -math.sqrt(max(.05, 1 - (v.y * .7) ** 2)))); p[f"Cloth_{f}{s}_1"] = rot3(V((0, 0, -1)).rotation_difference(d.normalized()).to_matrix())
            if f"Cloth_{f}{s}_2" in BONES: p[f"Cloth_{f}{s}_2"] = (-.25 * kn if f == "B" and v.x < .3 else 0, 0, 0)
    return p
def lod(n=8000):
    """작은 조각을 빼고 줄인 먼 거리용. 같은 UV와 뼈대."""
    s = bpy.data.objects["Mesh"]; o = s.copy(); o.data = s.data.copy(); o.modifiers.clear(); o.name = o.data.name = "Mesh_LOD1"; bpy.context.scene.collection.objects.link(o); bm = bmesh.new(); bm.from_mesh(o.data); seen = set(); I = []
    for v in bm.verts:
        if v in seen: continue
        st, c = [v], [v]; seen.add(v)
        while st:
            for e in st.pop().link_edges:
                for q in e.verts:
                    if q not in seen: seen.add(q); st.append(q); c.append(q)
        p = np.array([q.co for q in c]); I.append((np.linalg.norm(p.max(0) - p.min(0)), c))
    bmesh.ops.delete(bm, geom=[v for d, c in I if d < .085 for v in c], context="VERTS"); bm.to_mesh(o.data); bm.free(); thin(o, n); attach(o); log("LOD1", tri(o)); return o
_load, _pick = ck.load, ck.pick
def fbx_check(path, name, want, rest):
    """FBX를 새 장면에 읽어 바인드와 Stand의 모든 뼈 자리를 잰다. 붙는 자리(S_*)의 동작을 뼈대에 잘못 걸었을 때의 값도 함께 적는다(공용 검사의 큰 값이 여기서 오는지 보려고)."""
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = 30; bpy.ops.import_scene.fbx(filepath=path); r = next(x for x in bpy.data.objects if x.type == "ARMATURE"); W0 = r.matrix_basis.copy()
    def use(a):
        r.matrix_basis = W0
        for b in r.pose.bones: b.matrix_basis = Matrix()
        r.animation_data.action = a; r.animation_data.action_slot = a.slots[0]
    def diff(f): S.frame_set(f); bpy.context.view_layer.update(); return max(((r.matrix_world @ r.pose.bones[b].head - q).length * 1000, b) for b, q in want.items())
    r.animation_data.action = None; bind = max(((r.matrix_world @ r.data.bones[b].matrix_local).translation - q).length * 1000 for b, q in rest.items()); A_ = [a for a in bpy.data.actions if a.name.split("|")[0] == name]; use(A_[0]); st = max(diff(f) for f in range(1, 1 + int(round(A_[0].frame_range[1])))); bad = {}
    for a in bpy.data.actions:
        if a.name.startswith("S_") and len(bad) < 3: use(a); bad[a.name] = (round(diff(4)[0]), [round(v, 3) for v in r.matrix_world.translation], [round(v, 3) for v in r.matrix_world.to_scale()])
    use(A_[0]); r.matrix_basis = W0; log("FBX 검사", name, "없는 뼈", sorted(set(want) - {b.name for b in r.data.bones}), "바인드 차이 mm", round(bind, 3), "| 자기 동작", A_[0].name, "차이 mm", round(st[0], 3), st[1], "| 엉뚱한 S_ 동작을 걸면(mm, 뼈대 자리, 크기)", bad); return bind < 1 and st[0] < 1
def finishup(name):
    out = f"{OUTR}/{name}"; c = six.CREW[name]
    ck.load = lambda n, o: (_load(n, o), warp(c)); wake(name, out); ck.load = _load
    for e in ck.MARKS:
        if e.type == "EMPTY": m = e.matrix_world.copy(); m.translation = V((MM[e.parent_bone] @ np.r_[arr(m.translation), 1])[:3]); e.matrix_world = m
    bpy.context.view_layer.update(); D = hp.tests(); D["walk"] = {**stand(), **arm_pose("L", -22, 9, 22), **arm_pose("R", 24, 8, 26), "Leg_L": (.24, 0, .02, 0, 14), "Leg_R": (-.26, 0, .03, 34, 0), "Hips@": (0, 0, -.03)}; D["sit"] = {**stand(), **arm_pose("L", 38, 10, 50), **arm_pose("R", 38, 10, 50), "Hips@": (-.20, 0, -.42), "Leg_L": (.18, .05, 0, 0, 0), "Leg_R": (.18, -.05, 0, 0, 0)}; D = {k: drape(D[k]) for k in ("stand", "walk", "run", "crouch", "sit", "reach")}; pose(D["stand"]); gpu(40); stage(meshes(), (150, 115, 80), False)
    for i, v in enumerate(((1, -.50, .10), (-1, .55, .16))): shot(f"stand{i}", (0, 0, 1.03), v, 6.2, (680, 1200), 85)
    shot("bust", (0, 0, 1.0 + c["h"] * .36), (1, -.45, .05), 2.3, (900, 800), 85); poses({k: v for k, v in D.items() if k != "stand"}, "poses", samples=20); P = getP(bpy.data.objects["Mesh"]); hgt = round(float(np.percentile(P[:, 2], 99.9)), 3)
    n0 = tri(bpy.data.objects["Mesh"]); n1 = tri(lod()); clip("Stand", 1 / 3, [(0, D["stand"])], loop=True)
    def pk(L):                                                                             # 내보내기 직전에 이름을 _LOD0, _LOD1로: Unity가 LODGroup을 스스로 단다
        if isinstance(L, list) and L and L[0] == ck.RIG and "Mesh" in bpy.data.objects: o = bpy.data.objects["Mesh"]; o.name = o.data.name = "Mesh_LOD0"
        return _pick(L)
    pose(D["stand"]); want = {b: ck.RIG.matrix_world @ ck.RIG.pose.bones[b].head for b in BONES}; pose({}); rest = {b: V(BONES[b][1]) for b in BONES}; ck.pick = pk; body_h = c["h"]
    try: save_human(bodyHeight=body_h, sex=c["sex"], lod1=n1, cloth=[dict(bone=x, leg=x[7]) for x in BONES if x.startswith("Cloth_") and "Cape" not in x and x.endswith("_1")], eye=round(body_h - .13, 2))
    finally: ck.pick = _pick
    ok = fbx_check(f"{out}/{name}.fbx", name, want, rest)
    if not ok: os.replace(f"{out}/{name}.fbx", f"{out}/{name}.fbx.hold"); log("보류: 뼈 자리가 어긋나 Unity로 보내지 않는다", name)          # human_to_unity는 .fbx가 없으면 멈춘다
    f = f"{out}/{name}.json"; J = json.load(open(f, encoding="utf8")); J["triangles"] = n0; json.dump(J, open(f, "w", encoding="utf8"), ensure_ascii=False, indent=1); log("끝", name, "LOD0", n0, "LOD1", n1)

os.makedirs(OUTR, exist_ok=True); ck.VIEWS.update(hk.V4); b = None
def run(names, DO, SIZE):
    for name in names:
        try:
            out = f"{OUTR}/{name}"
            if "look" in DO: b = base(); HI = dressup(name); look_hi(HI, "hi", ("front", "back"), [("head", (0, 0, 1.68), (1, -.6, .12), .5), ("torso", (0, 0, 1.25), (1, -.4, .15), .75)], samples=28, res=(700, 1100))
            if "bake" in DO and not ck.resume(name, out, SIZE): b = base(); HI = dressup(name); bake(HI, b, TRIS, SIZE)
            if "save" in DO: begin(name, out); finishup(name)
            ck.mem(name)
        except BaseException:
            log("실패", name); traceback.print_exc(); f = f"{OUTR}/{name}/{name}.fbx"; (os.replace(f, f + ".hold") if "save" in DO and os.path.exists(f) else None)

run(NAMES, DO, SIZE)
