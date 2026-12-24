"""무기 원본(p_*.npz, 강화복 재질)을 게임용(low/p_*.npz)에 굽는다. blender -b --python weapon_bake.py -- 원본폴더 이름 나갈폴더 [크기=4096] [만드는 모듈=weapon_build]
→ {나갈폴더}/{이름}.blend/.fbx/_color/_orm/_normal.png (gear_kit.finish와 같은 규약: R 가림, G 거칠기, B 금속). 시간과 최대 메모리를 적고, 1인칭 손 배치가 있으면 원본과 나란히 그린다."""
import bpy, sys, os, time, math, json, ctypes, importlib, traceback, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True; import weapon_render as W; from weapon_render import R, V, Matrix, N, rgb, log
T0 = time.time(); TM = {}
def peak():
    class C(ctypes.Structure): _fields_ = [("cb", ctypes.c_uint32), ("f", ctypes.c_uint32)] + [(k, ctypes.c_size_t) for k in "pw w a b c d page ppage".split()]
    c = C(); c.cb = ctypes.sizeof(c); ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p; ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(c), c.cb); return round(c.pw / 2**30, 2), round(c.ppage / 2**30, 2)
def lap(k, t): TM[k] = round(time.time() - t, 1); log(k, TM[k], "초, 최대 메모리(GB) 실제/커밋", *peak())
def low(out, p):
    d = np.load(f"{out}/low/p_{p}.npz"); me = bpy.data.meshes.new(p); G = d["G"]; G = np.minimum(G, 1) if GL.get("nopip") else G; me.from_pydata(d["V"].tolist(), [], d["F"][G < 2].tolist()); me.materials.append(bpy.data.materials.get("BAKED") or bpy.data.materials.new("BAKED")); me.materials.append(bpy.data.materials.get("EmitCoil") or bpy.data.materials.new("EmitCoil")); me.polygons.foreach_set("material_index", G[G < 2].astype(np.int32)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.validate(); me.set_sharp_from_angle(angle=math.radians(42)); o = bpy.data.objects.new("LOW_" + p, me); bpy.context.scene.collection.objects.link(o)
    for i in range(2, int(G.max()) + 1): f = d["F"][G == i]; u, q = np.unique(f, return_inverse=True); m = bpy.data.meshes.new(f"Pip_{i - 2:02d}"); m.from_pydata(d["V"][u].tolist(), [], q.reshape(-1, 3).tolist()); m.materials.append(me.materials[1]); PIPS.append(m)
    return o
PIPS = []; GL = {}
def pick(L, act=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in L: o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = act or L[0]
def tap(m, kind):
    """재질의 한 값만 빛으로 내보내게 잇는다."""
    t = m.node_tree; b = [n for n in t.nodes if n.type == "BSDF_PRINCIPLED"]; out = [n for n in t.nodes if n.type == "OUTPUT_MATERIAL"][0]; e = t.nodes.get("TAP") or t.nodes.new("ShaderNodeEmission"); e.name = "TAP"; col = e.inputs[0]; [t.links.remove(l) for l in list(col.links)]
    if kind == "ao": a = t.nodes.new("ShaderNodeAmbientOcclusion"); a.samples = 12; a.inputs["Distance"].default_value = .06; t.links.new(a.outputs["AO"], col)
    elif not b: col.default_value = (0, 0, 0, 1)
    else:
        i = b[0].inputs[dict(color="Base Color", rough="Roughness", metal="Metallic")[kind]]
        if i.links: t.links.new(i.links[0].from_socket, col)
        else: v = i.default_value; col.default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
    t.links.new(e.outputs[0], out.inputs[0])
def bake(out, name, dst, size, mod):
    PIPS.clear(); S = R.reset(12); S.cycles.use_denoising = False; S.cycles.max_bounces = 2; os.makedirs(dst, exist_ok=True); t = time.time(); H = W.gun(out, W.AT, mod.PARTS); GL.clear(); GL.update(nopip=getattr(mod, "NOPIP", False)); off = {k: Matrix.Translation(v) for k, v in getattr(mod, "APART", dict(Magazine=(0, 0, -.5), Bolt=(0, .5, 0), Trigger=(0, -.5, 0))).items()}
    lab = [o for o in H if "_label" in o.name]; H = [o for o in H if o not in lab]; L = [low(out, p) for p in mod.PARTS]
    for o in H + lab + L: k = o.name.replace("LOW_", "").split("_label")[0].split(".")[0]; o.matrix_world = off.get(k, Matrix()) @ W.AT
    lap("불러오기", t); t = time.time(); pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.0012); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=.0012); bpy.ops.object.mode_set(mode="OBJECT"); a = 0
    for o in L: o.data.calc_loop_triangles(); uv = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers[0].data.foreach_get("uv", uv); tr = np.array([q.loops[:] for q in o.data.loop_triangles]); q = uv.reshape(-1, 2)[tr]; a += np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])).sum() / 2
    log("펼친 넓이 비율", round(float(a), 3)); lap("펼치기", t); IM = {}; mb = L[0].data.materials; nodes = []
    for o in L:
        for m in o.data.materials:
            m.use_nodes = True
            if not m.node_tree.nodes.get("BK"): x = m.node_tree.nodes.new("ShaderNodeTexImage"); x.name = "BK"; m.node_tree.nodes.active = x; nodes.append(x)
    B = S.render.bake; B.use_selected_to_active = True; B.cage_extrusion = .0055; B.max_ray_distance = .012; B.margin = max(4, size // 512); HM = {m for o in H for m in o.data.materials if m}; LM = {m for o in lab for m in o.data.materials if m and m.name.startswith("label")}
    def go(kind, src, clear=True):
        t = time.time(); im = IM.get(kind) or bpy.data.images.new(f"{name}_{kind}", size, size, alpha=False, float_buffer=False); IM[kind] = im; im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
        for x in nodes: x.image = im
        for i, l in enumerate(L):
            k = l.name[4:]; q = [o for o in src if o.name.split("_label")[0].split(".")[0] == k]
            for o in H + lab + L: o.hide_render = not (o in q or o is l or (kind != "label" and o in H))
            if q: pick(q + [l], l); B.use_clear = clear and i == 0; bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=B.use_clear, use_selected_to_active=True)
        lap("굽기 " + kind, t)
    S.cycles.samples = 8; go("normal", H)
    for k, sp in (("color", 12), ("rough", 6), ("metal", 4), ("ao", 16)): S.cycles.samples = sp; [tap(m, k) for m in HM]; go(k, H)
    if lab:
        for m in LM:
            nt = m.node_tree; mx = [n for n in nt.nodes if n.type == "MIX_SHADER"][0]; e = nt.nodes.new("ShaderNodeEmission"); nt.links.new(mx.inputs[0].links[0].from_socket, e.inputs[0]); nt.links.new(e.outputs[0], [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0].inputs[0])
        S.cycles.samples = 8; go("label", lab)
    t = time.time(); px = lambda k: (lambda a: (IM[k].pixels.foreach_get(a), a.reshape(-1, 4))[1])(np.empty(size * size * 4, np.float32)); C = px("color")
    if "label" in IM: a = px("label")[:, :1]; C[:, :3] = C[:, :3] * (1 - a) + np.array([188, 186, 170], np.float32) / 255 * a
    C[:, 3] = 1; IM["color"].pixels.foreach_set(C.ravel()); del C; O_ = np.ones((size * size, 4), np.float32); O_[:, 0] = px("ao")[:, 0]; O_[:, 1] = px("rough")[:, 0]; O_[:, 2] = px("metal")[:, 0]; im = bpy.data.images.new(name + "_orm", size, size); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_set(O_.ravel()); IM["orm"] = im; log("거칠기 평균/편차", O_[:, 1].mean().round(3), O_[:, 1].std().round(3)); del O_
    for k in ("color", "orm", "normal"): IM[k].filepath_raw = f"{dst}/{name}_{k}.png"; IM[k].file_format = "PNG"; IM[k].save()
    for k in ("rough", "metal", "ao", "label"): k in IM and bpy.data.images.remove(IM[k])
    lap("저장", t); return L, IM
def ship(L, IM, name, dst, mod):
    """원본을 버리고 게임용만 규약대로 내보낸다."""
    for o in list(bpy.data.objects):
        if o not in L: bpy.data.objects.remove(o)
    g = bpy.data.materials["BAKED"]; g.name = name; nt = g.node_tree; nt.nodes.clear(); o_ = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); nt.links.new(b.outputs[0], o_.inputs[0])
    def tex(k): x = nt.nodes.new("ShaderNodeTexImage"); x.image = IM[k]; return x.outputs[0]
    sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tex("orm"), sp.inputs[0]); mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; nt.links.new(tex("color"), b.inputs["Base Color"]); nt.links.new(sp.outputs[1], b.inputs["Roughness"]); nt.links.new(sp.outputs[2], b.inputs["Metallic"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal"), q.inputs[1]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    e = bpy.data.materials["EmitCoil"]; n = N(e); n.bsdf(Base_Color=rgb(*R.GLOW["glow"][0]), Emission_Color=rgb(*R.GLOW["glow"][0]), Emission_Strength=R.GLOW["glow"][1]); by = {}
    for o in L: k = o.name[4:]; o.name = o.data.name = k; by[k] = o; p = V(mod.PIVOT.get(k, (0, 0, 0))); o.data.transform(Matrix.Translation(-p)); o.matrix_world = Matrix.Translation(p); o.hide_render = False; bpy.context.view_layer.objects.active = o; bpy.ops.object.material_slot_remove_unused()
    for o in L[1:]: o.parent = L[0]; o.matrix_parent_inverse.identity()
    for k, v in getattr(mod, "PARENT", {}).items(): by[k].parent = by[v]; by[k].matrix_parent_inverse.identity(); by[k].location = V(mod.PIVOT[k]) - V(mod.PIVOT[v])
    for k, v in getattr(mod, "EMIT", {}).items(): m = e.copy(); m.name = v; [setattr(s, "material", m) for s in by[k].material_slots if s.material == e]      # 게임이 이름을 보고 빛을 정한다
    for k, v in getattr(mod, "SCREENS", {}).items():                                         # 화면 면: 재질 Screen, UV는 화면 하나가 0~1 전부
        sc = bpy.data.materials.get("Screen") or bpy.data.materials.new("Screen"); P, F = [], []
        for c, u, w_, a, b_ in v: c, u, w_ = V(c) - V(mod.PIVOT.get(k, (0, 0, 0))), V(u).normalized(), V(w_).normalized(); i = len(P); P += [c - u * a / 2 - w_ * b_ / 2, c + u * a / 2 - w_ * b_ / 2, c + u * a / 2 + w_ * b_ / 2, c - u * a / 2 + w_ * b_ / 2]; F.append((i, i + 1, i + 2, i + 3))
        me = bpy.data.meshes.new("Screen"); me.from_pydata(P, [], F); me.materials.append(sc); u = me.uv_layers.new(name=by[k].data.uv_layers[0].name); [setattr(l, "uv", ((0, 0), (1, 0), (1, 1), (0, 1))[i % 4]) for i, l in enumerate(u.data)]; q = bpy.data.objects.new("scr", me); bpy.context.scene.collection.objects.link(q); q.matrix_world = by[k].matrix_world; bpy.context.view_layer.update(); q.matrix_world = by[k].matrix_world; pick([q, by[k]], by[k]); bpy.ops.object.join()
    M = []
    for m in PIPS: q = bpy.data.objects.new(m.name, m); bpy.context.scene.collection.objects.link(q); c = np.array([v.co for v in m.vertices]).mean(0); m.transform(Matrix.Translation(-V(c))); q.parent = L[0]; q.location = c; M.append(q)
    for k, p in mod.POINTS.items(): q = bpy.data.objects.new("P_" + k, None); bpy.context.scene.collection.objects.link(q); q.empty_display_size = .01; q.parent = L[0]; q.location = p; M.append(q)
    bpy.context.view_layer.update(); pick(L + M); bpy.ops.export_scene.fbx(filepath=f"{dst}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); bpy.ops.wm.save_as_mainfile(filepath=f"{dst}/{name}.blend", compress=True); log("삼각형", sum(len(o.data.polygons) for o in L), {o.name: len(o.data.polygons) for o in L})
def pair(out, name, dst):
    """1인칭 화면과 근접, 옆모습: 게임용. 원본은 weapon_render.py가 같은 카메라로 그린다."""
    S = R.reset(48)
    with bpy.data.libraries.load(f"{dst}/{name}.blend") as (a, b): b.objects = list(a.objects)
    O = [o for o in b.objects if o]; [S.collection.objects.link(o) for o in O]; root = [o for o in O if o.name == "Frame"][0]; R.stage(); R.mats(); root.matrix_world = W.AT; bpy.context.view_layer.update(); [R.shot(f"{out}/b_{v}.jpg", *W.cam(out, v), .75) for v in ("L", "R", "n1", "n2")]; gj = os.path.join(out, "..", W.spec(out).get("fp", "fp"), "gun.json")
    if os.path.exists(gj): W.fp(out, 48, root, "b")
def main(a):
    out, name, dst = a[:3]; size = int(a[3]) if len(a) > 3 else 4096; mod = importlib.import_module(a[4] if len(a) > 4 else "weapon_build"); t = time.time(); TM.clear()
    if not (len(a) > 5 and a[5] == "pair"): L, IM = bake(out, name, dst, size, mod); ship(L, IM, name, dst, mod); json.dump(dict(sec=TM, total=round(time.time() - t), peak=peak()), open(f"{dst}/{name}_time.json", "w"), ensure_ascii=False); log("모두", round(time.time() - t), "초")
    pair(out, name, dst); log("끝")
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; k = 0
    while a:                                                                                    # 끝나거나 실패하면 {원본폴더}/bake.txt(같은 인자)를 잠깐 기다린다: 줄을 다시 서지 않고 고친 코드로 잇는다
        try: import weapon_bake as me; importlib.reload(W); importlib.reload(me); me.main(a); er = 0
        except Exception: er = 1; open(a[0] + "/err.txt", "w", encoding="utf-8").write(traceback.format_exc())
        fn = a[0] + "/bake.txt"; open(a[0] + "/baked", "w").write(str(er)); t = time.time(); a = None; k += 1
        while time.time() - t < (300 if er else 150) and k < 6:
            if os.path.exists(fn): time.sleep(.3); a = open(fn, encoding="utf-8").read().split(); os.remove(fn); break
            time.sleep(1)
