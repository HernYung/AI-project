"""강화복 확인 그림(굽지 않음): 자세, 1인칭, 단계별 저폴리곤, 직종. blender -b --python worksuit_show.py -- 작업폴더
{폴더}/tasks/*.json을 이름 차례로 그리고 지운다. 새 일을 70초 기다리고, 모두 8분 안에 끝낸다. 재질은 worksuit_render.py의 것.
일: dict(kind="full|pose|fp|lod", name=그림 이름, dir=조각 폴더, parts=[..], views=[[이름, 가운데, 방향, 거리, 렌즈, [가로, 세로]], ..], spp, rs)"""
import bpy, sys, os, shutil, json, time, math, glob, traceback, numpy as np
from mathutils import Matrix, Vector as V
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
import worksuit_render as R
from worksuit_render import log, rgb, N
PARTS = "helmet collar chest core back armL armR belt legL legR".split(); GEAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Props/gear"); M4 = lambda x: Matrix([list(r) for r in x])
def gun(name, at, rot):
    old = set(bpy.data.objects); d = f"{GEAR}/{os.path.dirname(name)}" if "/" in name else f"{GEAR}/arms/{name}"; name = os.path.basename(name); bpy.ops.import_scene.fbx(filepath=f"{d}/{name}.fbx", use_anim=False); G = [o for o in bpy.data.objects if o not in old]; X = Matrix.Translation(at) @ M4(rot).to_4x4(); m = bpy.data.materials.new("GUN"); n = N(m); n.pos = n("NewGeometry"); f = lambda k: next(iter(glob.glob(f"{d}/{name}_{k}.*g")), None); img = lambda k, cs: n("TexImage", image=(lambda i: (setattr(i.colorspace_settings, "name", cs), i)[1])(bpy.data.images.load(f(k))))
    kw = dict(Metallic=.55, Roughness=.46); f("color") and kw.update(Base_Color=img("color", "sRGB")); f("normal") and kw.update(Normal=n("NormalMap", i_1=img("normal", "Non-Color"))); n.bsdf(**kw)
    for o in G:
        if o.parent not in G: o.matrix_world = X @ o.matrix_world
        if o.type == "MESH":
            o.data.materials.clear(); o.data.materials.append(m)
            if any(k in o.name for k in ("LOD1", "LOD2", "Collider")): o.hide_render = True
    return G
def head_light(H):
    for e, c, p in ((1., (.80, .92, 1), (.15, 0, 2.135)), (.7, (1, .86, .7), (.155, .04, 1.955))): g = bpy.data.objects.new("g", bpy.data.lights.new("g", "POINT")); g.data.energy = e; g.data.shadow_soft_size = .02; g.data.color = c; g.location = H @ V(p); bpy.context.scene.collection.objects.link(g)
def seat(z=.61, x=-.42):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z / 2)); o = bpy.context.object; o.scale = (.52, .56, z); o.data.materials.append(bpy.data.materials.get("dark") or bpy.data.materials.new("dark"))
def GUNM(): R.METAL.update(steel2=((150, 150, 144), .30), copper2=((120, 84, 62), .42), burnt=((78, 70, 62), .46)); R.SOFT.update(wrap=((52, 46, 37), .90), lens=((14, 26, 34), .06)); R.GLOW.update(glow=((186, 214, 238), .17), glow2=((170, 212, 240), .7))
def game(o, t, S):
    """게임용 확인: 내보낸 FBX를 그대로 읽어 동작의 한 장면을 그린다. FBX의 뼈가 셈한 자세(motion.npz)와 맞는지도 잰다."""
    d = t["dir"] if ":" in t["dir"] else f"{o}/{t['dir']}"; bpy.ops.import_scene.fbx(filepath=d + "/Suit_Anim.fbx"); [bpy.data.objects.remove(x) for x in list(bpy.data.objects) if x.type == "ARMATURE"]; bpy.ops.import_scene.fbx(filepath=d + "/Suit.fbx"); rig = next(x for x in bpy.data.objects if x.type == "ARMATURE"); want = t.get("lod", "LOD0"); act = {a.name.split("|")[1] if "|" in a.name else a.name: a for a in bpy.data.actions}; log("동작", len(act), sorted(act)[:30]); Z = np.load(d + "/motion.npz"); on = [str(x) for x in Z["order"]]
    for ob in [x for x in bpy.data.objects if x.type == "MESH"]:
        if want not in ob.name: bpy.data.objects.remove(ob); continue
        k = ob.data.materials[0].name.split(".")[0]; m = bpy.data.materials.new("G_" + k); n = N(m); tx = lambda q, cs: n("TexImage", image=(lambda i: (setattr(i.colorspace_settings, "name", cs), i)[1])(bpy.data.images.load(f"{d}/{k}_{q}.png", check_existing=True))); sp = n.t.nodes.new("ShaderNodeSeparateColor"); n.t.links.new(tx("orm", "Non-Color"), sp.inputs[0]); n.bsdf(Base_Color=n.mix(n.mul(n.f("SUBTRACT", 1., sp.outputs[0]), .55), tx("color", "sRGB"), (0, 0, 0, 1)), Roughness=sp.outputs[1], Metallic=sp.outputs[2], Normal=n("NormalMap", i_1=tx("normal", "Non-Color")), Emission_Color=tx("emit", "sRGB"), Emission_Strength=7.); ob.data.materials[0] = m; log(ob.name, len(ob.data.polygons), "뼈 묶음", len(ob.vertex_groups))
    GN = []
    if t.get("gun"): GUNM(); GN = [R.load(t["gun"], p) for p in ("Frame", "Trigger", "Magazine", "Bolt")]; GN = [x for x in bpy.data.objects if x.name.split("_label")[0].split(".")[0] in ("Frame", "Trigger", "Magazine", "Bolt")]; R.mats()
    R.stage(); rig.animation_data_create(); rig.animation_data.use_nla = False; em = bpy.data.objects.new("turn", None); bpy.context.scene.collection.objects.link(em); em.rotation_euler.z = math.pi / 2; rig.parent = em      # FBX의 앞(-Y)을 만든 좌표의 앞(+X)으로
    for c, u, views in t["poses"]:
        a = act[c]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]; T_ = Z["t_" + c]; k = int(round(u * (len(T_) - 1))); f = a.frame_range[0] + T_[k] * 30; S.frame_set(int(f), subframe=f % 1); bpy.context.view_layer.update(); er = []
        for i, b in enumerate(on):
            pb = rig.pose.bones.get(b)
            if pb: P = Z["P_" + c][k][i]; er.append((np.linalg.norm(np.array(rig.matrix_world @ pb.head) - (P[:3, :3] @ Z["head"][i] + P[:3, 3])) * 1000, b))
        for x in GN: x.hide_render = not c.startswith("Rifle"); x.matrix_world = M4(Z["P_" + c][k][on.index("Weapon")])
        er.sort(reverse=True); log(c, u, "뼈", len(er), "자리 오차 최대(mm)", round(er[0][0], 2), er[0][1])
        for v in views: R.shot(f"{o}/{t['name']}_{c}_{v[0]}.jpg", *v[1:], t.get("rs", 1.))
def strip(o, t, d, P, S):
    """자세 여러 장: 모양은 한 번만 읽고 뼈 행렬(frames 파일)로 점만 옮긴다. 자세별 사본을 저장하지 않는다."""
    fr = json.load(open(t["frames"])); L = []
    for p in P:
        q = np.load(f"{d}/p_{p}.npz"); bn = [str(x) for x in q["bones"]]; R.load(d, p)
        for ob in [x for x in bpy.data.objects if x.name.split(".")[0] in (p, p + "_label")]: vid = np.empty(len(ob.data.vertices), np.int32); ob.data.attributes["vid"].data.foreach_get("value", vid); L.append((ob, bn, q["V"][vid].astype(np.float32), q["B"][vid], q["W"][vid].astype(np.float32)))
    R.stage(); R.mats()
    for i, B in enumerate(fr):
        for ob, bn, V_, Bi, W in L:
            M = np.array([B[b] for b in bn], np.float32); h_ = lambda c: np.einsum("nij,nj->ni", M[Bi[:, c], :3, :3], V_) + M[Bi[:, c], :3, 3]; ob.data.vertices.foreach_set("co", (h_(0) * (1 - W)[:, None] + h_(1) * W[:, None]).ravel()); ob.data.update()
        for v in t["views"] if not t.get("fviews") else t["fviews"][i]: R.shot(f"{o}/{t['name']}_{i}_{v[0]}.jpg", *v[1:], t.get("rs", 1.))
def job(o, t):
    kind = t["kind"]; S = R.reset(t.get("spp", 40)); d = t.get("dir", o); d = d if ":" in d else f"{o}/{d}"; P = t.get("parts", PARTS); rs = t.get("rs", 1.); nm = t["name"]
    if kind == "strip": return strip(o, t, d, P, S)
    if kind == "game": return game(o, t, S)
    if kind == "lod":
        cl = bpy.data.materials.new("CLAY"); n = N(cl); n.pos = n("NewGeometry"); n.bsdf(Base_Color=rgb(150, 150, 142), Roughness=.6); wm = bpy.data.materials.new("WIRE"); n = N(wm); n.pos = n("NewGeometry"); w = n("Wireframe", use_pixel_size=True, i_0=.9); n.bsdf(Base_Color=n.mix(w, rgb(150, 150, 142), rgb(20, 24, 30)), Roughness=.7); D = t["dirs"]
        for i, (q, wire) in enumerate(D):
            for p in P:
                ob = R.load(q if ":" in q else f"{o}/{q}", p); ob.data.materials.clear(); ob.data.materials.append(wm if wire else cl); ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons)); ob.location.y = ((len(D) - 1) / 2 - i) * t.get("gap", 1.3); ob.rotation_euler.z = math.radians(t.get("turn", 25))
        for ob in [x for x in bpy.data.objects if x.name.endswith("_label")]: bpy.data.objects.remove(ob)
        R.stage()
    else:
        H = Matrix(); bj = f"{d}/bones.json"
        if os.path.exists(bj): B = json.load(open(bj)); H = M4(B["Head"]) if "Head" in B else H
        for p in P: R.load(d, p)
        if t.get("seat"): seat()
        if t.get("weapon"):                                                                  # 새 총 조각도 같이 그린다(강화복에 없는 재질만 더한다)
            GUNM()
            for p in ("Frame", "Trigger", "Magazine", "Bolt"): R.load(d, p)
        R.stage(); R.mats()
        if t.get("gun"): g = json.load(open(f"{d}/gun.json")); gun(g.get("asset", t["gun"]), g["at"], g["R"])
        if kind == "fp":
            up = Matrix.Translation((0, 0, 2.06)); bpy.context.view_layer.update(); [setattr(ob, "matrix_world", up @ ob.matrix_world) for ob in bpy.data.objects if ob.parent is None and ob.type != "LIGHT" and not ob.name.startswith("Plane")]
            c = S.camera; c.data.sensor_fit = "VERTICAL"; c.data.angle = math.radians(t.get("fov", 70)); c.data.clip_start = .02; c.location = (0, 0, 2.06); c.rotation_euler = V((1, 0, 0)).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = 1600, 900; S.render.filepath = f"{o}/{nm}.jpg"; bpy.ops.render.render(write_still=True); log(nm)
    for v in t.get("views", []): R.shot(f"{o}/{nm}_{v[0]}.jpg", *v[1:], rs)
    for j in t.get("jobs", []):
        n0 = set(bpy.data.objects); R.load(o, j); R.mats(); [R.shot(f"{o}/{nm}_{j}_{v[0]}.jpg", *v[1:], rs) for v in t["jviews"]]; [bpy.data.objects.remove(x) for x in set(bpy.data.objects) - n0]
def main(o):
    last = time.time(); os.makedirs(o + "/tasks", exist_ok=True)
    while time.time() - last < 70 and time.time() - R.T0 < 420:
        L = sorted(glob.glob(o + "/tasks/*.json"))
        if not L: time.sleep(.5); continue
        time.sleep(.2); t = json.load(open(L[0], encoding="utf8")); os.remove(L[0]); log("일", t["name"])
        try: job(o, t)
        except Exception: [print("G !!", x, flush=True) for x in traceback.format_exc().splitlines()[-6:]]
        if t.get("drop"): q = t["dir"] if ":" in t["dir"] else f"{o}/{t['dir']}"; any(k in os.path.basename(q) for k in ("pose_", "bend_")) and shutil.rmtree(q, ignore_errors=True)      # 자세 사본은 그린 뒤 버린다
        open(f"{o}/done_{t['name']}", "w").close(); last = time.time()
    log("꺼짐")
if __name__ == "__main__": main(sys.argv[sys.argv.index("--") + 1])
