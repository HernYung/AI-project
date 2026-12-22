"""flora_build.py가 만든 메시를 FBX로 내보내고 확인 그림을 그린다. 재질은 아틀라스 넷을 모두가 나눠 쓴다. 굽지 않는다.
사용: blender -b --python flora_blender.py -- 폴더 [fbx] [check] [sheet] [scene] [이름,이름…(sheet만)]
출력: {폴더}/<이름>/<이름>.fbx(물체 <이름>_LOD0..2), {폴더}/_sheet/<이름>.jpg, {폴더}/scene_jungle0..2.jpg"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); TAU = 2 * math.pi

def materials(out):
    M = {}
    for k in ("bark", "earth", "leaf", "far"):
        m = M[k] = bpy.data.materials.new("flora_" + k); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; N = nt.nodes.new; link = nt.links.new; cut = k in ("leaf", "far")
        def tx(s, e, cs="Non-Color"): t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{out}/_atlas/flora_{k}_{s}.{e}"); t.image.colorspace_settings.name = cs; t.image.alpha_mode = "CHANNEL_PACKED"; return t
        c = tx("color", "png" if cut else "jpg", "sRGB"); vc = N("ShaderNodeVertexColor"); vc.layer_name = "Col"; mu = N("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = .85; link(c.outputs[0], mu.inputs[6]); link(vc.outputs[1], mu.inputs[7]); link(mu.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9
        if k != "far":
            mk = tx("mask", "png"); iv = N("ShaderNodeMath"); iv.operation = "SUBTRACT"; iv.inputs[0].default_value = 1; link(mk.outputs[1], iv.inputs[1]); link(iv.outputs[0], b.inputs["Roughness"]); nm = N("ShaderNodeNormalMap"); link(tx("normal", "jpg").outputs[0], nm.inputs["Color"]); link(nm.outputs[0], b.inputs["Normal"])
            sp = N("ShaderNodeSeparateColor"); link(mk.outputs[0], sp.inputs[0]); em = N("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = .04; link(sp.outputs[2], em.inputs[0]); link(em.outputs[0], b.inputs["Emission Strength"]); b.inputs["Emission Color"].default_value = (.32, .72, .30, 1)
        if cut:
            tl = N("ShaderNodeBsdfTranslucent"); link(mu.outputs[2], tl.inputs[0]); ms = N("ShaderNodeMixShader"); ms.inputs[0].default_value = .35; link(b.outputs[0], ms.inputs[1]); link(tl.outputs[0], ms.inputs[2]); tr = N("ShaderNodeBsdfTransparent"); m2 = N("ShaderNodeMixShader"); gt = N("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .4
            link(c.outputs[1], gt.inputs[0]); link(gt.outputs[0], m2.inputs[0]); link(tr.outputs[0], m2.inputs[1]); link(ms.outputs[0], m2.inputs[2]); link(m2.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return M
def obj(name, D, M):
    """D = {재질: P N UV W F} → 물체. 정점 색은 선형 값 그대로(바람)."""
    P, N, U, W, F, I, b = [], [], [], [], [], [], 0
    for i, (k, d) in enumerate(D.items()): P.append(d["P"]); N.append(d["N"]); U.append(d["UV"]); W.append(d["W"]); F.append(d["F"] + b); I += [i] * len(d["F"]); b += len(d["P"])
    P, N, U, W, F = map(np.concatenate, (P, N, U, W, F)); me = bpy.data.meshes.new(name); me.from_pydata(P.tolist(), [], F.tolist()); [me.materials.append(M[k]) for k in D]; me.polygons.foreach_set("material_index", I); me.polygons.foreach_set("use_smooth", [True] * len(F))
    li = np.empty(len(me.loops), "i4"); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="UVMap").data.foreach_set("uv", U[li].astype("f4").ravel()); me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", W[li].astype("f4").ravel()); me.normals_split_custom_set_from_vertices(N.tolist()); me.update(); return bpy.data.objects.new(name, me)
def load(out, n):
    z = np.load(f"{out}/{n}/mesh.npz"); L = {}
    for k in z.files: i, m, a = k.split("_"); L.setdefault(int(i), {}).setdefault(m, {})[a] = z[k]
    L[2] = {"far": dict(np.load(f"{out}/{n}/far.npz"))}; return L
def gpu(s, n):
    s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = n; s.cycles.use_denoising = True; s.cycles.transparent_max_bounces = 24; s.cycles.max_bounces = 6
    s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 91
def link(o): bpy.context.scene.collection.objects.link(o); return o
def poly(name, V, F, mat): me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.materials.append(mat); return link(bpy.data.objects.new(name, me))
BOX = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def world(col, st): w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*col, 1); w.node_tree.nodes["Background"].inputs[1].default_value = st; bpy.context.scene.world = w
def sun(rot, e, ang=.02, col=(1, .93, .82)): l = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))); l.data.energy = e; l.data.angle = ang; l.data.color = col; l.rotation_euler = rot
def look(cam, p, q): cam.location = p; cam.rotation_euler = (Vector(q) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
def camera(lens): c = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))); c.data.lens = lens; c.data.clip_end = 900; bpy.context.scene.camera = c; return c
def plain(name, rgb): m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = .95; return m
def clear(): [bpy.context.scene.collection.objects.unlink(o) for o in list(bpy.context.scene.collection.objects)]

def fbx(out, O, names):
    kw = dict(use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP", mesh_smooth_type="OFF", use_tspace=True, colors_type="LINEAR")
    for n in names:
        clear(); L = [link(O[n, i]) for i in range(3)]; bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.export_scene.fbx(filepath=f"{out}/{n}/{n}.fbx", **kw)
    clear(); old = set(bpy.data.objects); n = "shrub_elephant"; bpy.ops.import_scene.fbx(filepath=f"{out}/{n}/{n}.fbx", colors_type="LINEAR"); new = [o for o in bpy.data.objects if o not in old]
    def col(o): a = np.empty(len(o.data.loops) * 4, "f4"); o.data.color_attributes[0].data.foreach_get("color", a); return np.sort(a)
    for o in new: a, b = col(o), col(O[n, int(o.name.split("LOD")[1][0])]); print("G 되읽기", o.name, "정점색 최대 차", float(np.abs(a - b).max()) if len(a) == len(b) else "개수 다름", [round(x, 2) for x in o.dimensions], [m.name for m in o.data.materials])
    [bpy.data.objects.remove(o) for o in new]; print("G fbx", len(names))

def sheet(out, O, K, names):
    """한 칸에 하나씩. LOD0, 주황 막대 = 사람 키 1.8m."""
    s = bpy.context.scene; clear(); world((.52, .56, .62), .75); sun((.75, .1, -.6), 3.6); poly("fl", [(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [(0, 1, 2, 3)], plain("fl", (.10, .092, .085))); w = .05; bar = poly("bar", [(x, y, z) for z in (0, 1.8) for x, y in ((-w, -w), (w, -w), (w, w), (-w, w))], BOX, plain("bar", (.75, .25, .06))); wl = poly("wl", [(-60, .02, -60), (60, .02, -60), (60, .02, 60), (-60, .02, 60)], [(0, 1, 2, 3)], plain("wl", (.17, .13, .11)))
    cam = camera(50); s.render.resolution_x = s.render.resolution_y = 500; s.cycles.samples = 64; os.makedirs(f"{out}/_sheet", exist_ok=True)
    for n in names:
        j = f"{out}/_sheet/{n}.jpg"
        if os.path.exists(j) and os.path.getmtime(j) > os.path.getmtime(f"{out}/{n}/far.npz"): continue        # 끊기면 이어서 한다
        k = K[n]; o = link(O[n, 0]); bb = np.array([tuple(v) for v in o.bound_box]); lo, hi = bb.min(0), bb.max(0); at = k.get("attach", ""); hang = "hang" in at; wall = at.startswith("wall"); o.location = (0, 0, -lo[2] + .3 if hang else 0); H = hi[2] - lo[2] + .3 if hang else hi[2]; W = max(hi[:2] - lo[:2]); R = max(H, W * .85) * (1.12 if H > 1 else 1.05); c = Vector((0, 0, H / 2)); wl.hide_render = not wall
        el, az, D = .75 if k.get("flat") else .2, .12 if wall else -.5, R * 1.62; p = c + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * D; p.z = max(p.z, .12); look(cam, p, c); cam.data.clip_start = D * .02; bar.location = (min(W / 2 + .2, R * .48), -.4 if wall else -W * .2, 0); bar.hide_render = bool(R < 1.0); s.render.filepath = f"{out}/_sheet/{n}.jpg"; bpy.ops.render.render(write_still=True); s.collection.objects.unlink(o)
    print("G sheet", len(names))

def scene(out, O):
    """1.65m 눈높이, 정글 한가운데. 가까이는 LOD0, 멀리는 LOD1."""
    s = bpy.context.scene; clear(); r = np.random.default_rng(12); h = lambda x, y: .35 * math.sin(x * .13 + 1) * math.cos(y * .11) + .16 * math.sin(x * .41 + y * .3) + .05 * math.sin(x * 1.3) * math.sin(y * 1.1) + .0022 * max(0, min(abs(x), 25) - 3) ** 2
    n = 200; g = np.linspace(-1, 1, n); g = np.sign(g) * np.abs(g) ** 1.7 * 90; gm = plain("ground", (.05, .04, .032)); nt = gm.node_tree; gd = os.path.join(HERE, "../../game/Assets/World/Ground/Ground048_color.jpg"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.4, .4, .4); t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(gd); hs = nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = .75; hs.inputs["Value"].default_value = .8; nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], hs.inputs["Color"]); nt.links.new(hs.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    go = poly("ground", [(x, y + 40, h(x, y + 40)) for y in g for x in g], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)], gm); go.data.polygons.foreach_set("use_smooth", [True] * len(go.data.polygons)); P = []
    def put(k, x, y, sc=1, rot=None, z=None, tilt=.04, lod=0): o = link(bpy.data.objects.new(k, O[k, lod].data)); o.location = (x, y, (h(x, y) - .02) if z is None else z); o.scale = (sc,) * 3; o.rotation_euler = (r.normal() * tilt, r.normal() * tilt, r.random() * TAU if rot is None else rot)
    path = lambda y: 1.0 * math.sin(y * .16)                                           # 짐승길: 덤불이 비는 자리
    for a, x, y, sc, ro in (("tree_buttress", -7.2, 15, 1.0, 1.1), ("tree_hangroot", 9.5, 21, 1.0, .4), ("tree_canopy", 6.2, 9.5, .85, 0), ("tree_fern", -3.6, 8.2, .95, 2), ("tree_paddle", 3.9, 15.5, .95, 1), ("tree_twist", -4.8, 24, 1.0, 1), ("tree_fern", 5.4, 5.6, .72, .5), ("tree_canopy", -11, 7, 1, 1), ("tree_buttress", 2.2, 38, 1.0, .5)): put(a, x, y, sc, ro); P.append((x, y, 2.6 if "tree_b" in a else 1.2))
    big = ("tree_buttress", "tree_canopy", "tree_hangroot")
    for _ in range(900):
        x, y = r.uniform(-60, 60), r.uniform(-14, 120); a = r.choice([*big, "tree_fern", "tree_paddle", "tree_twist"], p=[.14, .22, .14, .2, .14, .16])
        if np.hypot(x, y) < 9 or abs(x - path(y)) < 3 and y < 40 or any(np.hypot(x - q[0], y - q[1]) < (7 if a in big else 3.6) + q[2] for q in P): continue
        put(a, x, y, r.uniform(.8, 1.2), lod=0 if y < 45 else 1); P.append((x, y, 1.5))
    for a, x, y, sc, ro in (("log_fallen", -4.4, 11.6, .8, .5), ("stump", 3.0, 6.7, .8, 1.), ("fungus_tall", 1.9, 5.2, .55, 2.), ("fungus_cup", -1.7, 4.1, .7, 1), ("flower_hood", -2.2, 5.4, .95, .3), ("flower_spire", 2.6, 8.6, .95, 1), ("flower_star", 1.35, 3.5, .8, 1), ("fungus_finger", -2.7, 6.4, 1, 1), ("shrub_elephant", -2.9, 4.6, .85, 2.0), ("shrub_lobed", 3.3, 4.7, .75, .5)): put(a, x, y, sc, ro)
    def field(names, p, cnt, R0, R1, xs, sc, gap):
        for _ in range(cnt):
            x, y = r.uniform(-xs, xs), r.uniform(1.6, R1); a = r.choice(names, p=p)
            if abs(x - path(y)) < gap * (1 + .2 * r.normal()) or np.hypot(x, y) < R0 or any(np.hypot(x - q[0], y - q[1]) < q[2] * .6 for q in P): continue
            put(a, x, y, r.uniform(*sc), tilt=.1, lod=0 if y < 14 else 1)
    field(["shrub_elephant", "shrub_lobed", "shrub_strap", "shrub_round"], [.26, .2, .22, .32], 700, 4.2, 60, 30, (.6, 1.15), 2.0); field(["ground_fern", "ground_curl", "ground_pads", "ground_blades"], [.3, .08, .24, .38], 5200, 1.8, 40, 20, (.6, 1.4), .75); field(["fungus_cup", "fungus_finger", "flower_hood", "flower_spire"], [.3, .3, .2, .2], 60, 4, 40, 16, (.6, 1.1), 1.4)
    for x, y, z, k, sc in ((1.6, 9.6, 8.6, "vine_hang", 1.0), (-2.4, 13, 9.4, "vine_hang", 1.1), (3.4, 11, 7.2, "moss_hang", 1.4), (-5.6, 9.5, 7.8, "moss_hang", 1.5), (7.2, 17, 9, "vine_hang", 1.2), (-.8, 20, 10.6, "vine_hang", 1.2)): put(k, x, y, sc, r.normal() * .5, z, .02)
    put("fungus_shelf", 5.75, 9.2, 1, -.55, 1.1, 0); world((.42, .50, .56), .9); sun((.62, .25, .9), 7.5, .03, (1, .90, .74)); fm = bpy.data.materials.new("fog"); fm.use_nodes = True; nt = fm.node_tree; nt.nodes.remove(nt.nodes["Principled BSDF"]); v = nt.nodes.new("ShaderNodeVolumeScatter"); v.inputs["Color"].default_value = (.80, .86, .92, 1); v.inputs["Density"].default_value = .0065; v.inputs["Anisotropy"].default_value = .5; nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"]); poly("fog", [(x, y, z) for z in (-5, 45) for x, y in ((-100, -40), (100, -40), (100, 140), (-100, 140))], BOX, fm)
    c = camera(20); s.render.resolution_x, s.render.resolution_y = 1920, 1080; s.cycles.samples = 200; s.view_settings.exposure = 1.05; eye = (path(0), 0, h(0, 0) + 1.65)
    for i, (x, y, up) in enumerate(((path(14) * .6, 14, 2.7), (-4.5, 13, 3.4), (4.8, 12, 3.0))): look(c, eye, (x, y, h(x, y) + up)); s.render.filepath = f"{out}/scene_jungle{i}.jpg"; bpy.ops.render.render(write_still=True); print("G scene", i, len(s.collection.objects))

A = sys.argv[sys.argv.index("--") + 1:]; out, what = A[0], A[1:]; K = json.load(open(f"{out}/plants.json", encoding="utf8")); only = [n for w in what for n in w.split(",") if n in K]
bpy.ops.wm.read_factory_settings(use_empty=True); M = materials(out); O = {(n, i): obj(f"{n}_LOD{i}", D, M) for n in K if not only or n in only for i, D in load(out, n).items()}; print("G 메시", len(O))
if "check" in what: fbx(out, O, ["shrub_elephant"])
if "fbx" in what: fbx(out, O, only or list(K))
gpu(bpy.context.scene, 96)
import traceback
for w, f in (("scene", lambda: scene(out, O)), ("sheet", lambda: sheet(out, O, K, only or list(K)))):
    if w in what:
        try: f()                                                                       # 하나가 틀려도 다른 그림은 얻는다
        except Exception: traceback.print_exc()
print("G 끝")
