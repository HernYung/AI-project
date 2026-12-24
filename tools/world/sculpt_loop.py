"""눈으로 보며 손으로 빚기: 저장해 둔 .blend를 열어 한 단계만 고치고, 다시 저장하고, 큰 그림을 뽑는다. 누구나 쓸 수 있는 공용 도구다.
사용(Blender): blender -b --python sculpt_loop.py -- <작업폴더> <단계.py> [뷰=front,q,side,clay] [크기=700] [표본=40]
작업폴더/state.blend 를 읽는다(없으면 단계.py의 start(S)가 만든다). 단계.py 안에 쓰는 함수:
  start(S)  처음 한 번: S.body = 물체, S.frame(원점) 을 정한다        step(S)  이번에 고칠 것: 아래 붓을 부른다
  look(S)   (선택) 재질·눈·머리카락을 다시 입힌다                      views   (선택) {이름: (보는 점, 방향, 거리, 렌즈)}  방향·점은 얼굴 좌표
얼굴 좌표(cm): x = 그 사람의 왼쪽, y = 앞, z = 위, 원점 = S.frame. 붓은 기본으로 좌우 대칭이다. r은 수 또는 (x, y, z) 반지름.
  grab(c, r, d) 밀고 당기기 · inflate(c, r, a) 부풀리기(-는 꺼뜨리기) · smooth(c, r, k, n) · pinch(c, r, a) 가운데로 모으기 · scale(c, r, (sx, sy, sz)) · twist(c, r, 축, 각도) · flatten(c, r, k) 평평하게 · crease([점들], w, a) 선을 따라 파기(+는 돋우기) · slide(고른 점, 옮길 거리)
단계마다 steps/NN_이름.npy(점)를 남긴다. S.back(NN)으로 되돌린다. 그림 모으기는 blender 밖에서: python sculpt_loop.py sheet <작업폴더> <NN> [견줄 NN]"""
import sys, os, glob, math, json; import numpy as np
try: import bpy; from mathutils import Vector as V
except ImportError: bpy = None
A = lambda *v: np.array(v, float)
class Sculpt:
    def __init__(s, root): s.root, s.body, s.o, s.masks, s.pins = root, None, A(0, 0, 0), {}, []
    # ---------- 자리 ----------
    def frame(s, o): s.o = np.array(o, float); s.body["frame"] = list(map(float, o))
    def w(s, p): p = np.asarray(p, float); return s.o + np.stack([p[..., 0], -p[..., 1], p[..., 2]], -1) * .01
    def f(s, X): d = (np.asarray(X) - s.o) * 100; return np.stack([d[..., 0], -d[..., 1], d[..., 2]], -1)
    def load(s):
        me = s.body.data; n = len(me.vertices); a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a); s.P = s.f(a.reshape(-1, 3).astype(float)); e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", e); s.E = e.reshape(-1, 2); s.deg = np.bincount(s.E.ravel(), minlength=n)[:, None].astype(float); s.P0 = s.P.copy()
    def store(s): s.body.data.vertices.foreach_set("co", s.w(s.P).astype(np.float32).ravel()); s.body.data.update()
    def normals(s): s.store(); a = np.empty(len(s.P) * 3, np.float32); s.body.data.vertex_normals.foreach_get("vector", a); a = a.reshape(-1, 3).astype(float); return np.stack([a[:, 0], -a[:, 1], a[:, 2]], 1)
    def back(s, n): s.P = np.load(glob.glob(f"{s.root}/steps/{n:02d}_*.npy")[0]).astype(float); s.store()
    # ---------- 붓 ----------
    def fall(s, c, r, hard=0., only=None):
        """부드러운 세기(가운데 1 → 가장자리 0). hard = 가운데가 평평한 비율. only = 점 고르기(함수 또는 배열)."""
        t = np.linalg.norm((s.P - A(*c)) / (np.array(r, float) if np.ndim(r) else r), axis=1); t = np.clip((t - hard) / (1 - hard), 0, 1); k = (1 - t * t) ** 2; m = s.keep
        if only is not None: k = k * (only(s.P) if callable(only) else only)
        return k * m if m is not None else k
    keep = None
    def both(s, c, sym): return [(A(*c), 1.)] + ([(A(-c[0], c[1], c[2]), -1.)] if sym and abs(c[0]) > .05 else [])
    def _w(s, c, r, sym, **k): L = [(s.fall(q, r, **k), g) for q, g in s.both(c, sym)]; return L
    def grab(s, c, r, d, sym=True, **k):
        L = s._w(c, r, sym, **k); t = sum(a for a, _ in L); n = np.maximum(1, t)                                         # 두 붓이 겹치는 가운데는 넘치지 않게
        if len(L) == 1 and sym: d = (0, d[1], d[2])
        s.P += sum(a[:, None] * A(d[0] * g, d[1], d[2]) for a, g in L) / n[:, None]
    def inflate(s, c, r, a, sym=True, **k): N = s.normals(); s.P += N * (np.minimum(1, sum(w for w, _ in s._w(c, r, sym, **k))) * a)[:, None]
    def smooth(s, c, r, k=.5, n=5, sym=True, **q):
        w = np.minimum(1, sum(a for a, _ in s._w(c, r, sym, **q)))[:, None] * k
        for _ in range(n): S = np.zeros_like(s.P); np.add.at(S, s.E[:, 0], s.P[s.E[:, 1]]); np.add.at(S, s.E[:, 1], s.P[s.E[:, 0]]); s.P += (S / np.maximum(s.deg, 1) - s.P) * w
    def scale(s, c, r, k, sym=True, **q):
        for a, g in s._w(c, r, sym, **q): C = A(c[0] * g, c[1], c[2]); s.P += (s.P - C) * (A(*k) - 1) * a[:, None]
    def pinch(s, c, r, a, axes=(1, 1, 1), sym=True, **q): s.scale(c, r, tuple(1 - a * x for x in axes), sym, **q)
    def twist(s, c, r, ax, deg, sym=True, **q):
        for a, g in s._w(c, r, sym, **q):
            C = A(c[0] * g, c[1], c[2]); u = A(*ax) / np.linalg.norm(ax); th = np.radians(deg) * a * g; u = u if g > 0 else u * A(1, 1, 1); D = s.P - C; s.P = C + D * np.cos(th)[:, None] + np.cross(u, D) * np.sin(th)[:, None] + u * (D @ u)[:, None] * (1 - np.cos(th))[:, None]
    def flatten(s, c, r, k=.5, sym=True, **q):
        for a, g in s._w(c, r, sym, **q):
            if a.sum() < 1e-6: continue
            C = (s.P * a[:, None]).sum(0) / a.sum(); D = s.P - C; n = np.linalg.eigh((D * a[:, None]).T @ D)[1][:, 0]; s.P -= n * (D @ n * a * k)[:, None]
    def crease(s, pts, w, a, sym=True, front=None):
        P = np.array(pts, float); t = np.linspace(0, len(P) - 1, len(P) * 12); i = np.minimum(t.astype(int), len(P) - 2); u = (t - i)[:, None]; L = P[i] * (1 - u) + P[i + 1] * u; N = s.normals(); W = np.zeros(len(s.P)); q0 = np.linalg.norm(s.P - L.mean(0), axis=1).max()
        for g in (1, -1) if sym else (1,):
            Q = L * A(g, 1, 1); d = np.full(len(s.P), 9e9)
            for q in Q: d = np.minimum(d, np.linalg.norm(s.P - q, axis=1))
            W = np.maximum(W, (1 - np.clip(d / w, 0, 1) ** 2) ** 2)
        if s.keep is not None: W = W * s.keep
        s.P += N * (W * a)[:, None]
    def slide(s, w, d): s.P += np.asarray(w, float)[:, None] * A(*d)
    def even(s): i = s.mirror(); s.P = (s.P + s.P[i] * A(-1, 1, 1)) / 2
    def mirror(s):
        """좌우 짝(처음 모양에서 찾는다)."""
        if "mir" not in s.masks: from mathutils.kdtree import KDTree; k = KDTree(len(s.P)); [k.insert(p, i) for i, p in enumerate(s.P)]; k.balance(); s.masks["mir"] = np.array([k.find(p * A(-1, 1, 1))[1] for p in s.P])
        return s.masks["mir"]
# ---------- 그림 ----------
VIEWS = dict(front=((0, 0, -.6), (0, 1, 0), 95, 104), q=((0, -.5, -.6), (.72, 1, .02), 95, 104), side=((0, -3.5, -.6), (1, 0, 0), 95, 104), eye=((0, 0, .1), (0, 1, 0), 95, 270), low=((0, 0, -.6), (.5, 1, -.45), 95, 104))
def lights(S, rig="beauty"):
    """큰 부드러운 주광(위 왼쪽 앞), 약한 채움, 뒤쪽 테두리 빛."""
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    for p, e, sz, c in dict(beauty=(((-50, 95, 62), 19, 1.1, (1, .96, .92)), ((80, 80, -5), 3.4, .9, (1, .95, .94)), ((60, -80, 55), 6, .5, (.85, .93, 1)), ((-70, -70, 30), 3.5, .5, (1, .95, .9))), hard=(((-90, 60, 60), 26, .25, (1, 1, 1)), ((80, 60, 0), 1.2, .6, (1, 1, 1))))[rig]:
        d = bpy.data.lights.new("L", "AREA"); d.energy, d.size, d.color = e, sz, c; o = bpy.data.objects.new("L", d); bpy.context.scene.collection.objects.link(o); o.location = V(S.w(p)); o.rotation_euler = (V(S.w((0, 0, -2))) - o.location).to_track_quat("-Z", "Y").to_euler()
def render(S, out, views, size=700, samples=40, table=None, aspect=1.25):
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.cycles.max_bounces = 6; s.cycles.transparent_max_bounces = 24; s.render.film_transparent = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.render.image_settings.file_format = "PNG"; s.render.image_settings.color_mode = "RGBA"; s.render.resolution_x, s.render.resolution_y = size, int(size * aspect)
    if not s.world: s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True; b = s.world.node_tree.nodes.get("Background"); b.inputs[0].default_value = (.5, .54, .6, 1); b.inputs[1].default_value = .24
    if not s.camera: c = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); s.collection.objects.link(c); s.camera = c
    clay = bpy.data.materials.get("CLAY") or bpy.data.materials.new("CLAY"); clay.use_nodes = True; p = clay.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (.42, .40, .38, 1); p.inputs["Roughness"].default_value = .55
    for v in views:
        cl = v.startswith("clay"); at, fr, d, lens = {**VIEWS, **(table or {})}[(v[4:] or "front") if cl else v]; lights(S, "hard" if cl else "beauty"); hid = []
        if cl:
            hid = [o for o in bpy.data.objects if o.get("soft") and not o.hide_render]
            for o in hid: o.hide_render = True
        bpy.context.view_layer.material_override = clay if cl else None; c = s.camera; q = A(*fr) / np.linalg.norm(fr); c.location = V(S.w(A(*at) + q * d)); c.rotation_euler = (V(S.w(at)) - c.location).to_track_quat("-Z", "Y").to_euler(); c.data.lens = lens; c.data.clip_start = .01; s.render.filepath = f"{out}_{v}.png"; bpy.ops.render.render(write_still=True)
        for o in hid: o.hide_render = False
    bpy.context.view_layer.material_override = None
def main(a):
    root, sp = a[0], a[1]; views = (a[2] if len(a) > 2 else "front,q,side,clay").split(","); size = int(a[3]) if len(a) > 3 else 700; sam = int(a[4]) if len(a) > 4 else 40; os.makedirs(root + "/steps", exist_ok=True); st = f"{root}/state.blend"; sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.abspath(sp))]; ns = {"__file__": sp, "__name__": "step"}; exec(compile(open(sp, encoding="utf-8").read(), sp, "exec"), ns); S = Sculpt(root); n = os.path.splitext(os.path.basename(sp))[0]
    if os.path.exists(st) and "start" not in ns: bpy.ops.wm.open_mainfile(filepath=st, load_ui=False); S.body = bpy.data.objects["Body"]; S.o = np.array(S.body["frame"]); S.load()
    else: bpy.ops.wm.read_factory_settings(use_empty=True); ns["start"](S); S.load()
    L = [f for f in sorted(glob.glob(f"{root}/steps/*.npy")) if os.path.basename(f)[:2] < n[:2]]                    # 앞 단계의 점에서 시작한다: 같은 단계를 고쳐 다시 돌려도 겹쳐 쌓이지 않는다
    if L and "start" not in ns: S.P = np.load(L[-1]).astype(float); S.P0 = S.P.copy(); S.store(); j = L[-1][:-4] + '.json'; [S.body.__setitem__(k, v) for k, v in (json.load(open(j)) if os.path.exists(j) else {}).items()]
    if "step" in ns: ns["step"](S)
    S.store(); d = np.linalg.norm(S.P - S.P0, axis=1); print("G", n, "움직인 점", int((d > .002).sum()), "가장 많이(cm)", round(float(d.max()), 3), "빈 값" if np.isnan(S.P).any() else "", flush=True); np.save(f"{root}/steps/{n}.npy", S.P.astype(np.float32)); json.dump({k: list(v) if hasattr(v, "__len__") else v for k, v in S.body.items() if k != "frame" and not isinstance(v, str)}, open(f"{root}/steps/{n}.json", "w"))
    if "look" in ns: ns["look"](S)
    bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=st); render(S, f"{root}/shots_{n[:2]}", [v for v in views if v and v != "-"], size, sam, ns.get("views")); print("G 끝", n, flush=True)
def serve(d, minutes=9.5, idle=100.):
    """한 번 켠 Blender로 여러 단계를 잇는다(줄 서는 시간을 아낀다). d/todo/*.job 한 줄 = main의 인자(칸은 |). 다 쓰면 .done, 시간이 다 되거나 idle초 동안 일이 없으면 끝낸다."""
    import time, traceback, importlib; os.makedirs(d + "/todo", exist_ok=True); t0 = last = time.time(); print("G 켜짐", flush=True); open(d + "/up", "w").write("1")
    while time.time() - t0 < minutes * 60 and time.time() - last < idle and not os.path.exists(d + "/stop"):
        J = sorted(glob.glob(d + "/todo/*.job"))
        if not J: time.sleep(.3); continue
        j = J[0]; a = open(j, encoding="utf-8").read().strip().split("|"); log = ""
        for m in [m for m in sys.modules if m.startswith(("crew_look", "crew_hair", "mh_base", "look_", "sculpt_loop"))]: del sys.modules[m]
        import builtins; pr = builtins.print; rec = []; builtins.print = lambda *x, **k: (rec.append(" ".join(map(str, x))), pr(*x, **k))[1]
        try: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); importlib.import_module('sculpt_loop').main(a)
        except Exception: log = traceback.format_exc()[-1500:]; print("# 실패", log.replace("\n", " | "), flush=True)
        builtins.print = pr
        os.path.exists(j) and os.replace(j, j[:-4] + ".done"); open(j[:-4] + ".done", "w", encoding="utf-8").write("\n".join(rec) + "\n" + log); last = time.time()
    os.remove(d + "/up"); print("G 꺼짐", flush=True)
def sheet(root, n, prev=None, out=None):
    """큰 그림 한 줄(정면·3/4·옆·점토) + 아랫줄: 앞 단계, 뒤집은 정면, 흑백 명암, 실루엣."""
    from PIL import Image, ImageDraw, ImageOps
    def im(k, v): f = f"{root}/shots_{int(k):02d}_{v}.png"; return Image.open(f).convert("RGBA") if os.path.exists(f) else None
    def on(i, c=(74, 80, 86)): b = Image.new("RGB", i.size, c); b.paste(i, mask=i.split()[3]); return b
    T = [im(n, v) for v in ("front", "q", "side", "eye", "clayq", "clay")]; T = [i for i in T if i][:4]; w, h = T[0].size; B = Image.new("RGB", (w * len(T), h + h // 2), (40, 42, 45)); [B.paste(on(i), (k * w, 0)) for k, i in enumerate(T)]; f = T[0]; sm = lambda i: i.resize((w // 2, h // 2), Image.LANCZOS); L = []
    if prev is not None: L += [sm(on(i)) for i in (im(prev, "front"), im(prev, "q")) if i]
    L += [sm(ImageOps.mirror(on(f))), sm(ImageOps.autocontrast(on(f).convert("L"))).convert("RGB")]
    for i in T[:3]: k = Image.new("RGB", i.size, (235, 235, 235)); k.paste((20, 20, 20), mask=i.split()[3]); L.append(sm(k))
    [B.paste(i, (k * w // 2, h)) for k, i in enumerate(L[:len(T) * 2])]; ImageDraw.Draw(B).text((8, 8), f"{int(n):02d}", fill=(255, 220, 90)); B.save(out or f"{root}/sheet_{int(n):02d}.jpg", quality=90)
if __name__ == "__main__":
    if bpy and "serve" in sys.argv: serve(sys.argv[sys.argv.index("serve") + 1])
    elif bpy and "--" in sys.argv: main(sys.argv[sys.argv.index("--") + 1:])
    elif len(sys.argv) > 1 and sys.argv[1] == "sheet": sheet(*sys.argv[2:])
