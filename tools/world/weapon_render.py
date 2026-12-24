"""weapon_build.py가 만든 무기 조각(p_*.npz)에 강화복과 같은 재질을 입혀 그린다. 확인용(굽지 않음).
사용: blender -b --python weapon_render.py -- 작업폴더 [그림,...] [표본=48] [크기 비율=1]
그림: 맨 앞에 make를 쓰면 형태부터 다시 만든다. L R Q B(뒤 위) n1(왼쪽 몸통) n2(가속기) n3(오른쪽 몸통) n4(총구) n5(손잡이) n6(개머리·조준기) sil(실루엣) fp(1인칭) set(강화복·포탑 옆). 끝난 뒤 {폴더}/next.txt(같은 인자 한 줄)를 200초 기다린다."""
import bpy, sys, os, time, traceback, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
os.environ.setdefault("SUIT_LIB", "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/surface/lib") and sys.path.insert(0, os.environ["SUIT_LIB"])      # 강화복 도구를 고치는 중일 때 고정한 사본을 쓴다
import importlib; sys.modules.pop("worksuit_render", None); import worksuit_render as R
from worksuit_render import V, Matrix, rgb, N, log, rad
PARTS = ("Frame", "Trigger", "Magazine", "Bolt", "Bit", "Head", "Lid", "Wing", "Keys", "Knob", "Latch", "Ant"); AT = Matrix.Translation((0, 0, 1.40)); T0 = time.time()
R.METAL.update(steel2=((150, 150, 144), .30), copper2=((120, 84, 62), .42), burnt=((78, 70, 62), .46)); R.SOFT.update(wrap=((52, 46, 37), .90), lens=((14, 26, 34), .06)); R.GLOW.update(glow=((186, 214, 238), .17), glow2=((170, 212, 240), .7))
bump = lambda d, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((d - a) / (b - a), 0, 1))
def spec(out): import json; return json.load(open(out + "/spec.json"))
def wear(o, Q):
    """자리마다 다른 낡음(spec.json): hand = 손이 닿는 곳(모서리 벗겨짐을 넓힌다), soot = 그을음, oil = 기름때."""
    me = o.data; n = len(me.vertices); P = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3); x = P[:, 0]
    dist = lambda c, q: np.sqrt((((P - np.array(c)) / np.array(q)) ** 2).sum(1)); hand = np.maximum.reduce([1 - bump(dist(c, q), .55, 1.) for c, q in Q["hand"]]); soot = np.maximum(bump(x, *Q["soot"]) * .95, .55 * (1 - bump(dist(*Q["port"]), .4, 1.))); oil = np.maximum.reduce([1 - bump(dist(c, q), .3, 1.) for c, q in Q["oil"]])
    C = me.attributes["conv"].data; c = np.empty(n, np.float32); C.foreach_get("value", c); nm = [q.name.split(".")[0] for q in me.materials]; pm = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", pm); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); vm = np.zeros(n, np.int32); vm[lv] = np.repeat(pm, lt); on = np.isin(vm, [i for i, q in enumerate(nm) if q.startswith("paint")]); dk = np.isin(vm, [i for i, q in enumerate(nm) if q == "dark"])
    wk = Q.get("wear", 1.); c = np.where(on, (c + hand * .075 + .055 * bump(c, .015, .05)) * wk, np.where(dk, c * (.38 + .5 * hand), c)); C.foreach_set("value", c.astype(np.float32))      # 검은 쇠에 고르게 쓸린 흰 모서리는 장난감처럼 보인다
    a = me.attributes.new("loc", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", P.ravel())
    for k, v in (("soot", soot), ("oil", oil)): a = me.attributes.new(k, "FLOAT", "POINT"); a.data.foreach_set("value", v.astype(np.float32))
def grime(m):
    """끝난 재질의 색과 거칠기 앞에 그을음과 기름때를 끼운다."""
    t = m.node_tree; b = [q for q in t.nodes if q.type == "BSDF_PRINCIPLED"]
    if not b or m.get("grime"): return
    b = b[0]; n = N.__new__(N); n.t = t; n.pos = n("NewGeometry"); col, ro = b.inputs["Base Color"], b.inputs["Roughness"]; src = lambda i: i.links[0].from_socket if i.links else i.default_value
    c0, r0 = src(col), src(ro); c0 = c0 if hasattr(c0, "node") else tuple(c0); s = n.mul(n.at("soot"), n.step(n.noise(24, 6, dist=.5), .28, .62, .45, 1.)); o = n.mul(n.at("oil"), n.step(n.noise(38, 6, w=3.), .44, .60)); c = n.mix(n.mul(o, .62), c0, rgb(24, 19, 13)); c = n.mix(n.mul(s, .80), c, rgb(17, 16, 15)); r = n.add(n.mul(r0, n.f("SUBTRACT", 1., n.mul(o, .45))), n.mul(s, .28)) if hasattr(r0, "node") else r0
    ao = n("AmbientOcclusion", 1, samples=8, only_local=False, i_1=.014); sa = n.mul(n.step(ao, .78, .35), n.step(n.noise(31, 5, w=5.), .40, .62), n.f("SUBTRACT", 1., n.at("soot"))); c = n.mix(n.mul(sa, .50), c, rgb(126, 104, 76))      # 틈에 낀 모래
    if m.name.split(".")[0] in ("wrap", "strap", "pad"):                                      # 천 짜임과 닳아 반들거리는 곳
        P = n("Attribute", 1, attribute_name="loc"); k = 2100 if m.name.startswith("pad") else 1900; a_, b_ = (n("Math", operation="SINE", i_0=n.mul(n("VectorMath", 1, operation="DOT_PRODUCT", i_0=P, i_1=q), k * 2)) for q in ((.8, .45, .45), (-.45, .3, .85))); w_ = n.add(n.mul(a_, .5), n.mul(b_, .5)); r = n.add(r0, n.mul(n.step(n.noise(16, 4, w=2.), .45, .7), -.18)); c = n.mix(n.mul(n.step(w_, .1, -.6), .34), c, rgb(16, 14, 11)); c = n.mix(n.mul(n.step(n.noise(19, 5, w=8.), .48, .68), .45), c, rgb(104, 92, 72)); t.links.new(n("Bump", i_0=.7, i_1=.0006, i_3=n.add(n.mul(w_, .4), n.mul(n.noise(90, 5), 1.3))), b.inputs["Normal"])
    if m.name.split(".")[0] in ("paint", "paint2", "dark", "burnt", "steel2"):                 # 주물 살결: 잔 알갱이와 드문 곰보, 짧은 찍힘
        k = dict(paint=1., paint2=1., dark=.7, burnt=.8).get(m.name.split(".")[0], .25); g1, g2 = n.noise(620, 3), n.noise(150, 4, w=6.); pit = n.step(n.noise(210, 2, w=4.), .70, .78); di = n.mul(n.step(n.noise(58, 2, (1, 1, 3.2), w=9.), .69, .74), n.step(n.noise(9, 3, w=1.), .46, .60)); h = n.add(n.mul(g1, .30), n.mul(g2, .55), n.mul(pit, -.55), n.mul(di, -.9)); q = b.inputs["Normal"]; b0 = [l.from_socket for l in q.links]; t.links.new(n("Bump", i_0=.50 * k, i_1=.0007, i_3=h, **({"i_4": b0[0]} if b0 else {})), q)
        if m.name.startswith("paint"): c = n.mix(n.mul(di, .8), c, rgb(120, 114, 102)); c = n.mix(n.mul(n.step(g2, .46, .30), .22), c, rgb(52, 48, 40)); r = n.add(r, n.mul(n.step(n.noise(12, 5, w=13.), .42, .62), .20), -.06)
    t.links.new(c, col); hasattr(r, "node") and t.links.new(r, ro); m["grime"] = 1
def gun(out, M=AT, parts=PARTS):
    O = []
    for p in parts:
        if not os.path.exists(f"{out}/p_{p}.npz"): continue
        n0 = set(bpy.data.objects); o = R.load(out, p); wear(o, spec(out)); [setattr(q, "matrix_world", M) for q in set(bpy.data.objects) - n0]; O += list(set(bpy.data.objects) - n0)
    R.mats(); [grime(m) for m in bpy.data.materials if m.node_tree and not m.get("grime") and m.name.split(".")[0] in {**R.PAINT, **R.METAL, **R.SOFT} and m.name != "lens" and any(m.name in q.data.materials for q in O)]; return O
c = (.15, 0, 1.475)
VIEW = dict(L=(c, (-.10, 1, .10), 2.7, 85, (1700, 760)), R=(c, (.10, -1, .10), 2.7, 85, (1700, 760)), Q=((.18, 0, 1.47), (1, .85, .28), 2.3, 85, (1500, 950)), B=((.12, 0, 1.47), (-1, .55, .62), 2.0, 70, (1500, 950)),
    n1=((.05, 0, 1.46), (-.12, 1, .16), .95, 70, (1400, 900)), n2=((.36, 0, 1.47), (.35, 1, .22), .85, 70, (1400, 900)), n3=((.05, 0, 1.46), (.25, -1, .16), .95, 70, (1400, 900)), n4=((.52, 0, 1.48), (1, .55, .12), .70, 70, (1400, 900)), n5=((.03, 0, 1.38), (.35, 1, .02), .80, 70, (1300, 950)), n6=((-.14, 0, 1.50), (-.55, 1, .30), .95, 70, (1400, 900)), sil=(c, (0, 1, 0), 2.7, 85, (1700, 760)),
    w1=(c, (.35, -1, .75), 1.9, 70, (1400, 1100)), w2=(c, (0, -.75, 1), 1.5, 70, (1400, 1100)), w3=(c, (-.7, 1, .5), 1.9, 70, (1400, 1100)), h1=(c, (1, .8, .3), 1.8, 70, (1100, 1300)), h2=(c, (-1, .8, .5), 1.8, 70, (1100, 1300)))
def make(out):
    """켜 둔 Blender 안에서 형태를 다시 만든다(든 파이썬이 같다)."""
    import worksuit_build as wb; wb.H_ = float(os.environ.get("SUIT_H", ".0014")); wb.T0 = time.time(); g = importlib.import_module(os.environ.get("MOD", "weapon_build")); importlib.reload(sys.modules["weapon_build"]); importlib.reload(g); g.build(out, g.PARTS, g.SPEC, None, g.SHIFT)
def fp(out, spp, root=None, tag="g"):
    """1인칭: weapon_fp.py가 푼 손과 함께. fp.jpg(화면 그대로), fpn.jpg(몸통 근접)."""
    import json; S = bpy.context.scene if root else R.reset(spp); d = out + "/../" + spec(out).get("fp", "fp"); g = json.load(open(d + "/gun.json")); M = Matrix([list(q) for q in g["R"]]).to_4x4(); M.translation = g["at"]; up = Matrix.Translation((0, 0, 1.7))
    if root: root.matrix_world = up @ M
    else: gun(out, up @ M)
    for p in [q for q in ("armL", "armR") if os.path.exists(f"{d}/p_{q}.npz")]: n0 = set(bpy.data.objects); R.load(d, p); [setattr(o, "matrix_world", up) for o in set(bpy.data.objects) - n0]
    root or R.stage(); R.mats(); c = S.camera; c.data.sensor_fit = "VERTICAL"; c.data.clip_start = .02
    for nm, fov, to in (("fp", 70, (1, 0, 0)), ("fpn", 34, (.42, -.12, -.16))): c.data.angle = rad(fov); c.location = (0, 0, 1.7); c.rotation_euler = V(to).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = 1600, 900; S.render.filepath = f"{out}/{tag}_{nm}.jpg"; bpy.ops.render.render(write_still=True); log(nm)
def together(out, spp):
    """강화복, 함선 포탑과 같은 빛에 실제 크기로 나란히."""
    S = R.reset(spp); S.render.use_simplify = True; S.cycles.texture_limit_render = "2048"; root = out + "/../.."; su = out + "/../suitc"; gun(out, Matrix.Translation((.55, .80, 1.22)) @ Matrix.Rotation(rad(74), 4, "Z") @ Matrix.Rotation(rad(-6), 4, "Y"))
    for p in "helmet collar chest core back armL armR belt legL legR".split(): R.load(su, p)
    with bpy.data.libraries.load(root + "/ship/ship.blend") as (a, b): L = [q for q in a.objects if "turret" in q.lower()]; b.objects = L
    log("포탑", L[:8]); O = [o for o in b.objects if o and o.type == "MESH" and not any(k in o.name for k in ("LOD1", "LOD2", "LOD3", "Coll"))][:1]
    for o in O:
        S.collection.objects.link(o); o.parent = None; o.hide_render = o.hide_viewport = False; q = np.array([v.co for v in o.data.vertices]) @ np.array(o.matrix_world.to_3x3()).T; lo, hi = q.min(0), q.max(0); log("포탑 크기", (hi - lo).round(2)); Z = o.matrix_world.to_3x3().to_4x4(); o.matrix_world = Matrix.Translation((-2.9, 2.6, -.05)) @ Matrix.Rotation(rad(float(os.environ.get("TUR", 215))), 4, "Z") @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])) @ Z
    R.stage(); R.mats(); R.shot(f"{out}/g_set.jpg", (-.3, .95, 1.25), (1, -.02, .06), 6.6, 60, (2000, 1150), 1.); R.shot(f"{out}/g_set2.jpg", (.45, .72, 1.36), (1, .15, .10), 2.7, 60, (1800, 1150), 1.)
def cam(out, v):
    (cx, _, cz), k = spec(out)["cam"]; p, d, dist, lens, res = VIEW[v]; return (cx + (p[0] - .15) * k, p[1] * k, 1.4 + cz + (p[2] - 1.475) * k), d, dist * k, lens, res
def run(a):
    try: run_(a)
    except Exception: open(a[0] + "/err.txt", "w", encoding="utf-8").write(traceback.format_exc()); raise
def run_(a):
    out = a[0]; views = a[1].split(","); spp = int(a[2]) if len(a) > 2 else 48; rs = float(a[3]) if len(a) > 3 else 1.
    if views[0] == "make": views = views[1:]; make(out)
    [f(out, spp) for k, f in (("fp", fp), ("set", together)) if k in views]; views = [v for v in views if v in VIEW]
    if not views: return
    S = R.reset(spp); O = gun(out); log("면", sum(len(o.data.polygons) for o in O)); R.stage(); bpy.data.objects.remove(bpy.data.objects["Plane"])
    bpy.ops.mesh.primitive_plane_add(size=300); bpy.context.object.data.materials.append(bpy.data.materials["GROUND"])
    for v in views:
        if v == "sil": m = bpy.data.materials.new("K"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0, 0, 0, 1); S.view_layers[0].material_override = m
        R.shot(f"{out}/g_{v}.jpg", *cam(out, v), rs); S.view_layers[0].material_override = None
if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; nx = a[0] + "/next.txt"
    while a:
        try: import importlib, weapon_render as me; importlib.reload(me); me.run(a)                    # 고친 코드를 새로 읽는다
        except Exception: [print("G !!", x, flush=True) for x in traceback.format_exc().splitlines()[-8:]]
        log("끝"); open(nx[:-8] + "ready", "w").close(); t = time.time(); a = None
        while time.time() - t < 200 and time.time() - T0 < 470:
            if os.path.exists(nx): time.sleep(.3); a = open(nx, encoding="utf-8").read().split(); os.remove(nx); break
            time.sleep(.5)
    log("꺼짐")
