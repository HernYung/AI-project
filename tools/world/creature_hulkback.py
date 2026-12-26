"""돌등수(wild_hulkback): 황무지의 순한 거대 초식수. 높이 3.2m, 길이 6m. 지층이 드러난 바위산 같은 등딱지, 기둥 다리 여섯, 낮고 넓적한 머리와 들이받는 이마판.
사용: bash gb.sh creature_hulkback.py 출력폴더 단계(clay | hi | all 형태 그림부터 내보내기까지 | full 형태 그림만 뺀 전부 | anim) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import creature_kit as K; from creature_kit import *; import creature_uvfix, creature_lod; save = creature_lod.save(18000, 7000)
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 4096
if STEP == "hi" and "only" not in a_: STEP, SIZE = "all", 2048                             # 줄을 한 번만 선다
LEG = {n: [f"Leg_{n}_{i:02d}" for i in range(1, 5)] for n in ("FL", "ML", "BL")}
# ---------- 도구에 없는 것 ----------
def rock(B, c, r, rot, seed, bones, tag, k=.03, n=16, sym=False, lo=.72):
    """모난 바위 덩이: 여러 평면으로 깎은 볼록한 조각."""
    g = np.random.default_rng(seed); D = g.normal(size=(n, 3)); D = np.vstack([D / np.linalg.norm(D, axis=1, keepdims=True), [[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]]); off = np.concatenate([g.uniform(lo, 1, n), g.uniform(.85, 1, 6)]); r = np.array(r, float)
    M = np.array(__import__("mathutils").Euler([rad(a) for a in rot]).to_matrix()); Nn = D / r; q = np.linalg.norm(Nn, axis=1); Nn = arr((Nn / q[:, None]) @ M.T); off = arr(off / q); c = arr(c); m = float(r.max()) * 1.35
    def f(P):
        e = (P - c) @ Nn.T - off; s = .018 * float(r.max()); mx = e.max(1); return (mx + s * np.log(np.exp((e - mx[:, None]) / s).sum(1))).astype(F32)
    B._add(f, c - m, c + m, k, False, tag, bones, sym, "y")
RT = ("shell", "boss")
_w = K.weights
def rigid_weights(o, body, soft=.22):
    """갑각 구역의 정점은 뼈 하나에만 묶는다: 늘어나지 않는다."""
    X, n = _w(o, body, soft); P = getP(o); best = np.full(len(P), 9., F32); who = np.zeros(len(P), int); soft_ = best.copy()
    for op in body.ops:
        if op["cut"]: continue
        d = op["f"](P)
        if op["tag"] in RT: m = d < best; best = np.where(m, d, best); who[m] = n.index(op["bones"][0])
        else: soft_ = np.minimum(soft_, d)
    R = np.nonzero(best <= soft_ + .5 * body.h)[0]; X[R] = 0; X[R, who[R]] = 1
    for g in o.vertex_groups: g.remove(R.tolist())
    for j in np.unique(who[R]): o.vertex_groups[n[j]].add(R[who[R] == j].tolist(), 1., "REPLACE")
    log("단단한 정점", len(R), "/", len(P)); return X, n
K.weights = rigid_weights
_uv = K.uv_body
def uv_and_join(*a, **k):
    """따로 붙은 조각들을 굽기 전에 한 물체로 합친다: 조각마다 굽느라 오래 걸리고, 조각의 번짐 여백이 이웃 칸을 덮는 일을 막는다."""
    R = _uv(*a, **k); o = a[0]; d = K.density(o); f_ = np.where(~(d < 8 * np.median(d)))[0]          # 넓이가 0에 가까운 부스러기 면은 펴지지 않고 텍스처를 크게 차지한다: 한 점으로 줄인다
    uv = np.empty(len(o.data.loops) * 2, np.float32); u_ = o.data.uv_layers[0].uv; u_.foreach_get("vector", uv); q_ = uv.reshape(-1, 3, 2); m_ = q_[f_].mean(1, keepdims=True); q_[f_] = m_ + (q_[f_] - m_) * 1e-3; u_.foreach_set("vector", uv); K.log("줄인 부스러기 면", len(f_))
    L = [[o for o in K.PARTS if (o.data.materials[0].name in EMIT) == e] for e in (False, True)]
    for q in L:
        if len(q) > 1: pick(q); bpy.ops.object.join()
    K.PARTS[:] = [q[0] for q in L if q]; return R
K.uv_body = uv_and_join; K.max = lambda *a, **k: 1 if a == (4, SIZE // 512) and not k else max(*a, **k)          # 굽기 여백 1픽셀: 빈칸은 fill이 메운다
def k_rock(s, base=(86, 80, 74), alt=(60, 57, 55), pale=(126, 117, 104), dark=(28, 26, 25), lichen=(116, 122, 98), u=1.):
    """지층이 드러난 바위: 가로 층, 균열, 알갱이, 이끼 얼룩."""
    big, mid, fine, gr = s.noise(.55 * u, 5, dist=.8), s.noise(.09 * u, 6), s.noise(.016 * u, 5), s.noise(.004 * u, 3); b1 = s.noise(.10 * u, 5, (.10, .10, 1.), .3, off=4); b2 = s.noise(.028 * u, 4, (.12, .12, 1.), .5, off=9); e, r, _ = s.cell(.17 * u, .6); e2 = s.cell(.045 * u, .5)[0]
    col = s.mix(s.ramp(s.add(big, s.var(b1, 1.0)), .40, .60), lin(base), lin(alt)); col = s.mix(s.mul(s.ramp(b2, .56, .66), .55), col, lin(pale)); col = s.mix(s.mul(s.ramp(b1, .40, .30), .6), col, lin(dark)); col = s.scale(col, s.add(1., s.var(fine, .9), s.var(gr, .5), s.var(r, .35), s.var(mid, .5)))
    col = s.mix(s.mul(s.ramp(e, .03, .0), s.ramp(mid, .42, .6), .60), col, lin(dark)); col = s.mix(s.mul(s.ramp(e2, .03, .0), .12), col, lin(dark)); li = s.mul(s.ramp(s.noise(.07 * u, 5, dist=1.5, off=31), .60, .66), s.ramp(s.noise(.7 * u, 2, off=17), .45, .6)); col = s.mix(s.mul(li, .6), col, lin(lichen)); nz = s.n("ShaderNodeSeparateXYZ"); s.l(s.N, nz.inputs[0]); so = s.clamp(s.mul(s.ramp(nz.outputs[2], .25, .85), s.ramp(s.add(s.mul(s.attr("hgt"), -.30), s.var(big, .9), s.var(mid, .7)), -.10, .30), .85)); col = s.mix(so, col, s.scale(lin((134, 108, 80)), s.add(1., s.var(fine, .6), s.var(gr, .3))))
    h = s.add(s.var(b1, .016 * u), s.var(b2, .009 * u), s.var(mid, .010 * u), s.var(fine, .0045 * u), s.var(gr, .0012 * u), s.mul(s.ramp(e, .0, .05), .003 * u), s.mul(s.ramp(e2, .0, .05), .0006 * u)); return col, s.add(.86, s.var(fine, .2), s.mul(li, .06)), h
def k_moss(s, base=(74, 80, 52), alt=(106, 102, 68), dark=(36, 36, 26), u=1.):
    """마른 이끼와 흙: 잔 덤불 같은 알갱이."""
    big, mid, fine = s.noise(.16 * u, 5, dist=.6), s.noise(.03 * u, 5), s.noise(.007 * u, 4); e, r, c = s.cell(.012 * u, .6); col = s.mix(s.ramp(big, .4, .6), lin(base), lin(alt)); col = s.mix(s.ramp(c, .35, .75), col, lin(dark)); return s.scale(col, s.add(1., s.var(fine, .9), s.var(mid, .6))), .95, s.add(s.mul(s.ramp(c, .7, .1), .005 * u), s.var(mid, .010 * u), s.var(fine, .003 * u))
def k_elephant(s):
    """코끼리·코뿔소 살가죽: 엇갈려 흐르는 잔주름 그물, 골에 낀 어둠, 솟은 곳에만 묻은 마른 먼지. 색은 배·목 아래의 잿빛에서 등·무릎·발의 짙은 쇳빛으로 짙어지고, 메우는 것은 점이 아니라 주름이다."""
    pg, lg, col_, lid, lip = (s.attr(n) for n in ("pig", "legz", "collar", "lid", "lips")); big, mid, fine, gr = s.noise(.55, 4, dist=.6), s.noise(.09, 5), s.noise(.016, 4), s.noise(.005, 3)
    def crease(size, st, w, off, dist=.5): return s.ramp(s.m("ABSOLUTE", s.m("SUBTRACT", s.noise(size, 3, st, dist, .45, off), .5)), w, .0)
    wk = s.add(.25, s.mul(s.ramp(s.noise(.16, 3, off=41), .42, .60), .75)); A = s.mul(crease(.22, (3.0, .6, .9), .050, 2, .25), wk); B_ = s.mul(crease(.22, (.9, .6, 3.2), .050, 7, .25), wk); C_ = crease(.060, (2.3, .9, 1.2), .050, 11, .2); D_ = crease(.060, (1.1, .9, 2.4), .050, 16, .2); ms = s.ramp(big, .36, .60); major = s.fmix(lg, s.clamp(s.add(A, s.mul(B_, .45))), s.clamp(s.add(B_, s.mul(A, .25)))); net = s.mul(s.clamp(s.add(C_, D_)), s.add(.45, s.mul(s.ramp(mid, .35, .65), .55))); e, r, d = s.cell(.017, .5)
    p = s.add(pg, s.var(big, .40), s.var(mid, .28), s.mul(net, .04), s.mul(major, .06)); col = s.mix(s.ramp(p, .10, .50), lin((136, 126, 117)), lin((100, 93, 88))); col = s.mix(s.ramp(p, .48, .92), col, lin((72, 67, 64))); col = s.scale(col, s.add(1., s.var(fine, .45), s.var(gr, .30), s.var(r, .22)))
    col = s.mix(s.mul(lip, s.ramp(s.add(mid, s.var(fine, .5)), .32, .58), .55), col, lin((132, 104, 92))); col = s.mix(s.mul(s.ramp(s.add(col_, s.var(mid, .3)), .22, .62), .75), col, lin((146, 128, 108)))
    dust = s.clamp(s.mul(s.inv(s.clamp(s.add(major, s.mul(net, .8)))), s.ramp(s.add(s.attr("hgt"), s.var(big, 1.6), s.var(mid, 1.)), .15, 1.1), .34)); col = s.mix(dust, col, lin((146, 124, 100)))
    col = s.mix(s.mul(s.ramp(e, .10, .02), .18), col, lin((46, 42, 41))); col = s.mix(s.mul(net, .26), col, lin((44, 40, 39))); col = s.mix(s.mul(major, s.add(.16, s.mul(ms, .24))), col, lin((46, 41, 39))); col = s.mix(s.mul(s.ramp(lid, .10, 1.), .50), col, s.scale(lin((134, 118, 104)), s.add(1., s.var(fine, .5), s.mul(net, -.15))))
    return col, s.add(.80, s.var(fine, .16), s.var(mid, .10), s.mul(dust, .12)), s.add(s.mul(major, -.0048), s.mul(net, -.0013), s.mul(s.ramp(e, .0, .25), .0009), s.var(fine, .0016), s.var(gr, .0004), s.var(mid, .006))
def k_calm(s):
    """순한 초식수의 눈: 좁은 홍채, 둥근 큰 눈동자, 어두운 갈색 흰자, 홍채 둘레의 짙은 테."""
    t = s.attr("t"); fib = s.noise(.005, 5, dist=1.); big = s.noise(.03, 3); col = s.mix(s.ramp(t, .09, .165), lin((142, 92, 44)), lin((78, 46, 24))); col = s.scale(col, s.add(1., s.var(fib, 1.5))); col = s.mix(s.ramp(t, .150, .172), col, lin((26, 17, 12))); col = s.mix(s.ramp(t, .172, .200), col, s.scale(lin((74, 57, 45)), s.add(1., s.var(big, .5)))); return s.mix(s.ramp(t, .092, .078), col, lin((5, 4, 4))), .07, s.var(fib, 0.)
def k_tusk(s):
    """땅을 긁는 뺨 엄니: 뿌리는 잇진 때로 검누렇고, 가운데는 누런 상아, 끝은 닳아 매끈하고 흙물이 든다. 길이로 간 실금과 긁힌 자국."""
    t = s.attr("t"); big, mid, fine = s.noise(.10, 4, dist=.6), s.noise(.022, 5), s.noise(.005, 4); g = s.noise(.030, 4, (.12, 1., 1.), .3, off=5); ck = s.ramp(s.m("ABSOLUTE", s.m("SUBTRACT", s.noise(.045, 3, (.10, 1., 1.), .3, .45, 12), .5)), .014, .0); tt = s.add(t, s.var(big, .35), s.var(mid, .12))
    col = s.mix(s.ramp(tt, .06, .55), lin((70, 54, 37)), lin((128, 108, 78))); col = s.mix(s.mul(s.ramp(tt, .90, .99), .45), col, lin((104, 84, 60))); col = s.scale(col, s.add(1., s.var(g, .55), s.var(mid, .45), s.var(fine, .25))); col = s.mix(s.mul(s.ramp(t, .13, .0), .8), col, lin((36, 28, 21))); col = s.mix(s.mul(ck, .10), col, lin((60, 46, 32)))
    return col, s.add(.58, s.var(mid, .3), s.mul(s.ramp(t, .85, .97), -.16)), s.add(s.mul(ck, -.0003), s.var(g, .0022), s.var(mid, .0012))
KIND["calm"] = k_calm; KIND["tusk"] = k_tusk; KIND["rock"] = k_rock; KIND["moss"] = k_moss; KIND["elephant"] = k_elephant

# ---------- 동작 ----------
def animate():
    load("wild_hulkback", OUT_); rig()
    for n, c in LEG.items(): add_leg(n, c); add_leg(flip("_" + n)[1:], [flip(b) for b in c])
    LN = ("FL", "FR", "ML", "MR", "BL", "BR"); follow("Tail", .10, .8); follow("Neck", .07, .25)
    mark("Head", "Head", (2.45, 0, 1.12)); mark("Mouth", "Head", (2.96, 0, .74)); mark("Chest", "Spine_02", (.0, 0, 1.45)); [mark("Foot_" + n, f"Leg_{n}_04", (x, s * y, 0)) for n, x, y, s in (("FL", 1.30, .86, 1), ("FR", 1.30, .86, -1), ("ML", -.10, 1.0, 1), ("MR", -.10, 1.0, -1), ("BL", -1.45, .84, 1), ("BR", -1.45, .84, -1))]
    bk = K.bake_clip                                                                     # 넓은 발이 땅을 파지 않게, 걸을 때 발끝 숙임을 줄인다
    def soft_toe(name, length, fn, *a, **k): bk(name, length, (lambda t: {q: (*v[:4], v[4] * .22 if v[4] < 0 else v[4]) if q in LN and len(v) == 5 else v for q, v in fn(t).items()}) if name in ("Walk", "Run") else fn, *a, **k)
    K.bake_clip = soft_toe
    Z = -.045; R0 = {"Hips@": (0, 0, Z), "Neck_01": (0, 0, 0), "Neck_02": (0, 0, 0), "Head": (0, 0, 0), "Jaw": (0, 0, 0)}; ALL = {"Hips": (0, 0, 0), "Spine_01": (0, 0, 0), "Spine_02": (0, 0, 0), "Spine_03": (0, 0, 0), "Tail_01": (0, 0, 0), "Tail_02": (0, 0, 0), **{n: (0, 0, 0, 0, 0, 0) for n in LN}}; END = {**R0, **ALL}
    clip("Idle", 4.0, [(0, {**R0, "Hips": (0, 0, .3), "Tail_01": (0, 5, 0), "Tail_02": (0, 6, 0)}), (.7, {"Head": (-3, 3, 1), "Jaw": (-6, 3, 0), "Neck_01": (-2, 2, 0)}), (1.0, {"Jaw": (-1, 0, 0)}), (1.3, {"Hips@": (.0, .02, Z - .035), "Spine_02": (.7, 0, 0), "Neck_01": (-5, 5, 0), "Neck_02": (-4, 5, 0), "Head": (-4, 7, 3), "Jaw": (-7, -4, 0), "Tail_01": (0, -7, 0), "Tail_02": (0, -9, 0)}),
        (1.6, {"Jaw": (-1, 0, 0)}), (1.95, {"Jaw": (-7, 3, 0), "Head": (-1, 6, 1)}), (2.25, {"Jaw": (-1, 0, 0)}), (2.6, {"Hips@": (0, .01, Z), "Hips": (0, 0, -.4), "Spine_02": (0, 0, 0), "Neck_01": (2, -2, 0), "Neck_02": (3, -3, 0), "Head": (5, -6, -3), "Jaw": (-2, 0, 0), "Tail_01": (0, 6, 0)}), (3.3, {"Hips@": (0, -.015, Z - .03), "Spine_02": (.6, 0, 0), "Head": (4, -7, -2), "Jaw": (-3, 0, 0), "Tail_01": (0, 2, 0), "Tail_02": (0, 8, 0)})], True)
    def walk(p): return {"Hips@": (wave(p, .015, 2, .1), wave(p, .045, 1, .12), Z - .035 + wave(p, .014, 2, .05)), "Hips": (wave(p, .7, 2, .1), wave(p, 1.4, 1, .05), wave(p, 2.0, 1, .34)), "Spine_01": (0, wave(p, -.9, 1, .1), 0), "Spine_02": (0, wave(p, -.8, 1, .15), wave(p, -.8, 1, .3)), "Spine_03": (0, wave(p, -.8, 1, .2), wave(p, -.8, 1, .3)), "Neck_01": (-2 + wave(p, 2.2, 2, .30), wave(p, 2, 1, .35), 0), "Neck_02": (wave(p, 1.8, 2, .22), wave(p, 2, 1, .28), 0), "Head": (2 + wave(p, -2.4, 2, .24), wave(p, 1.5, 1, .2), wave(p, -2, 1, .2)), "Jaw": (-2 + wave(p, 1.2, 1), 0, 0), "Tail_01": (0, wave(p, 7, 1, .4), 0), "Tail_02": (0, wave(p, 9, 1, .27), 0)}
    PH = dict(BL=0, ML=.30, FL=.60, BR=.5, MR=.80, FR=.10)                                 # 뒤에서 앞으로 번지는 물결 걸음: 늘 네 발 이상이 땅에 있다
    gait("Walk", 2.2, .50, PH, .68, .15, walk, 14, 24)
    def run(p): return {"Hips@": (wave(p, .04, 2, .1), wave(p, .05, 1, .1), Z - .085 + wave(p, .045, 2, .05)), "Hips": (-2 + wave(p, 2.0, 2, .15), wave(p, 1.6), wave(p, 2.6, 1, .3)), "Spine_02": (wave(p, 1., 2, .3), wave(p, -1.5, 1, .1), 0), "Spine_03": (0, wave(p, -1, 1, .15), 0), "Neck_01": (-2 + wave(p, 3.5, 2, .35), wave(p, 1.5, 1, .3), 0), "Neck_02": (-2 + wave(p, 2.5, 2, .28), 0, 0), "Head": (-6 + wave(p, -3, 2, .3), 0, wave(p, -2.5, 1, .25)), "Jaw": (-3 + wave(p, 2, 2), 0, 0), "Tail_01": (12 + wave(p, 6, 2, .4), wave(p, 6, 1, .4), 0), "Tail_02": (5 + wave(p, 7, 2, .2), wave(p, 7, 1, .25), 0)}
    gait("Run", .667, 3.9, PH, .36, .27, run, 18, 26)
    clip("Attack1", 1.9, [(0, END), (.55, {"Hips@": (-.30, .02, Z - .15), "Hips": (-1, 0, 0), "Spine_03": (-3, 0, 0), "Neck_01": (-1, 0, 0), "Neck_02": (-2, 0, 0), "Head": (-14, 0, 0), "Jaw": (0, 0, 0), "Tail_01": (6, 0, 0), **{n: (0, 0, 0, 0, 0, 0) for n in LN}}), (.70, {"Hips@": (-.33, .02, Z - .16), "Head": (-15, 0, 0), "FL": (0, 0, 0, 0, 0, 0)}),       # 들이받기: 물러나 웅크림 → 온몸으로 밀고 → 이마로 치켜올림
        (.82, {"Hips@": (.05, 0, Z - .12), "Hips": (0, 0, 0), "Neck_01": (-1, 0, 0), "Neck_02": (-1, 0, 0), "Head": (-13, 0, 0), "FL": (.30, 0, .13, 12, -5, 0), "FR": (.10, 0, 0, 8, 0, 0), "MR": (.22, 0, .10, 12, 0, 0)}), (.90, {"Hips@": (.30, 0, Z - .12), "Hips": (2, 0, 0), "Neck_01": (3, 0, 0), "Neck_02": (4, 0, 0), "Head": (-6, 0, 0), "FL": (.46, 0, 0, 0, 0, 0), "FR": (.10, 0, 0, 14, 0, 0), "MR": (.32, 0, 0, 0, 0, 0), "Tail_01": (-8, 0, 0)}),
        (1.0, {"Hips@": (.36, .02, Z - .10), "Hips": (3, 2, 2), "Spine_03": (3, 2, 0), "Neck_01": (13, 3, 0), "Neck_02": (11, 3, 0), "Head": (13, 4, 7), "Jaw": (-9, 0, 0)}), (1.16, {"Hips@": (.35, .02, Z - .12), "Neck_01": (9, 2, 0), "Head": (6, 3, 4)}), (1.45, {"Hips@": (.22, 0, Z - .06), "Hips": (0, 0, 0), "Spine_03": (0, 0, 0), "Neck_01": (0, 0, 0), "Neck_02": (0, 0, 0), "Head": (0, 0, 0), "Jaw": (-3, 0, 0), "FL": (.46, 0, 0, 0, 0, 0), "FR": (.10, 0, 0, 0, 0, 0), "MR": (.32, 0, 0, 0, 0, 0)}), (1.62, {"FL": (.20, 0, .10, 10, -5, 0), "MR": (.32, 0, 0, 0, 0, 0)}), (1.74, {"FL": (0, 0, 0, 0, 0, 0), "MR": (.14, 0, .08, 10, 0, 0), "FR": (.04, 0, .03, 6, 0, 0)}), (1.9, END)], hit=.93)
    UPF = lambda x, z, l, h: (x, 0, z, h, -16, l)
    clip("Attack2", 2.4, [(0, END), (.35, {"Hips@": (-.10, 0, Z - .16), "Hips": (-3, 0, 0), "Neck_01": (-6, 0, 0), "Head": (-6, 0, 0), "Tail_01": (6, 0, 0), **{n: (0, 0, 0, 0, 0, 0) for n in LN}}),                                                                    # 앞몸을 들어 올려 내리찍기
        (.95, {"Hips@": (-.16, .02, Z - .10), "Hips": (15, 0, 3), "Spine_01": (4, 0, 0), "Spine_02": (3, 0, 0), "Spine_03": (3, 0, 0), "Neck_01": (6, 0, 0), "Neck_02": (4, 0, 0), "Head": (-6, 0, -4), "Jaw": (-12, 0, 0), "Tail_01": (-14, 0, 0), "FL": UPF(.10, 1.10, 0, 22), "FR": UPF(.20, 1.20, 0, 26), "ML": UPF(.05, .46, 0, 14), "MR": UPF(.05, .50, 0, 16)}), (1.08, {"Hips": (16, 0, 3), "FR": UPF(.24, 1.24, 0, 24), "FL": UPF(.14, 1.15, 0, 20)}),
        (1.28, {"Hips@": (.04, 0, Z - .16), "Hips": (-2, 0, 0), "Spine_01": (-1, 0, 0), "Spine_02": (-1, 0, 0), "Spine_03": (-3, 0, 0), "Neck_01": (0, 0, 0), "Neck_02": (0, 0, 0), "Head": (-2, 0, 0), "Jaw": (-2, 0, 0), "Tail_01": (12, 0, 0), "FL": (.16, 0, 0, 0, 0, 0), "FR": (.22, 0, 0, 0, 0, 0), "ML": (0, 0, 0, 0, 0, 0), "MR": (0, 0, 0, 0, 0, 0)}), (1.40, {"Hips@": (.06, 0, Z - .24), "Neck_01": (1, 0, 0), "Neck_02": (1, 0, 0), "Head": (4, 0, 0)}), (1.75, {"Hips@": (.04, 0, Z - .06), "Hips": (0, 0, 0), "Neck_01": (0, 0, 0), "Neck_02": (0, 0, 0), "FL": (.16, 0, 0, 0, 0, 0), "FR": (.22, 0, 0, 0, 0, 0)}), (1.92, {"FR": (.10, 0, .09, 10, -5, 0), "FL": (.16, 0, 0, 0, 0, 0)}), (2.08, {"FR": (0, 0, 0, 0, 0, 0), "FL": (.08, 0, .08, 10, -5, 0)}), (2.22, {"FL": (0, 0, 0, 0, 0, 0)}), (2.4, END)], hit=1.267)
    clip("Hit", .9, [(0, END), (.12, {"Hips@": (-.05, -.07, Z - .06), "Hips": (0, 1.5, 3), "Spine_03": (1, 3, 1), "Neck_01": (5, 9, 0), "Neck_02": (4, 8, 0), "Head": (8, 9, -9), "Jaw": (-13, 0, 0), "Tail_01": (6, -14, 0)}), (.30, {"Hips@": (-.07, -.08, Z - .10), "Neck_01": (-3, 4, 0), "Neck_02": (-2, 3, 0), "Head": (-7, 3, 3), "Jaw": (-5, 0, 0)}), (.55, {"Hips@": (-.02, -.02, Z - .05), "Hips": (0, -.4, -.7), "Neck_01": (-1, -2, 0), "Head": (-2, -2, 0), "Tail_01": (0, 5, 0)}), (.9, END)])
    clip("Death", 3.4, [(0, END), (.35, {"Hips@": (-.04, .03, Z - .06), "Hips": (2, 0, -2), "Neck_01": (9, 4, 0), "Neck_02": (7, 4, 0), "Head": (9, 0, 9), "Jaw": (-15, 0, 0)}), (.95, {"Hips@": (.10, -.05, Z - .30), "Hips": (-7, 0, 5), "Neck_01": (9, -3, 0), "Neck_02": (6, -3, 0), "Head": (4, 0, -6), "FL": (-.05, .10, 0, 18, 0, 0), "FR": (-.10, -.12, 0, 22, 0, 0), "ML": (0, 0, 0, 0, 0, 0), "MR": (0, 0, 0, 0, 0, 0), "BL": (0, 0, 0, 0, 0, 0), "BR": (0, 0, 0, 0, 0, 0)}),   # 앞다리가 꺾이고, 뒤가 따라 주저앉아 기운다
        (1.20, {"Hips@": (.12, -.06, Z - .34), "Hips": (-7.5, 0, 5)}), (1.72, {"Hips@": (.12, -.10, -.84), "Hips": (1, 0, 9), "Spine_03": (-2, 0, 0), "Neck_01": (25, -6, 0), "Neck_02": (16, -5, 0), "Head": (0, 0, -6), "Jaw": (-10, 0, 0), "FL": (.10, .38, 0, 10, 0, 0), "FR": (.0, -.22, 0, 14, 0, 0), "ML": (.05, .42, 0, 6, 0, 0), "MR": (.0, -.30, 0, 6, 0, 0), "BL": (-.08, .42, 0, 6, 0, 0), "BR": (-.10, -.30, 0, 6, 0, 0), "Tail_01": (10, 0, 0)}), (1.84, {"Hips@": (.12, -.11, -.80), "Hips": (.5, 0, 8)}), (2.0, {"Hips@": (.12, -.12, -.86), "Hips": (1, 0, 10), "Tail_01": (-14, 4, 0), "Neck_01": (17, -8, 0), "Neck_02": (9, -6, 0), "Head": (-6, -4, -8)}),
        (2.25, {"Neck_01": (15, -9, 0), "Neck_02": (8, -7, 0), "Head": (-14, -5, -10), "Jaw": (-3, 0, 0)}), (2.9, {"Hips@": (.12, -.12, -.87), "Head": (-14, -6, -12), "Jaw": (-4, 2, 0)}), (3.4, {"Hips@": (.12, -.12, -.87), "Hips": (1, 0, 10), "Neck_01": (15, -9, 0), "Neck_02": (8, -7, 0), "Head": (-14, -6, -12), "Jaw": (-4, 2, 0), "Tail_01": (-14, 5, 0)})], settle=True)
    clip("Roar", 2.8, [(0, END), (.55, {"Hips@": (-.10, 0, Z - .07), "Neck_01": (-8, 0, 0), "Neck_02": (-6, 0, 0), "Head": (-10, 0, 0), "Tail_01": (8, 0, 0)}), (.95, {"Hips@": (.02, 0, Z - .05), "Hips": (2, 0, 0), "Spine_03": (3, 0, 0), "Neck_01": (12, 0, 0), "Neck_02": (12, 0, 0), "Head": (10, 4, 5), "Jaw": (-24, 0, 0), "Tail_01": (-14, 6, 0), "FR": (0, 0, 0, 0, 0, 0)}), (1.25, {"Head": (12, -4, -5), "Jaw": (-26, 0, 0)}), (1.55, {"Head": (10, 3, 4), "Neck_02": (12, 0, 0), "Jaw": (-24, 0, 0), "FR": (.05, 0, .20, 16, -10, 0), "Hips@": (.0, .05, Z - .05)}),
        (1.70, {"FR": (.05, 0, 0, 0, 0, 0), "Hips@": (.02, .02, Z - .10), "Jaw": (-14, 0, 0), "Head": (0, 0, 0)}), (2.0, {"Hips@": (0, .0, Z - .05), "Neck_01": (0, 0, 0), "Neck_02": (0, 0, 0), "FR": (.05, 0, 0, 0, 0, 0)}), (2.25, {"FR": (.02, 0, .08, 10, 0, 0)}), (2.45, {"FR": (0, 0, 0, 0, 0, 0)}), (2.8, END)])
    film(list(K.CLIPS), 8, tag="film")
    for n, f, d in (("Attack1", 31, (.8, -1, .25)), ("Attack2", 32, (.8, -1, .15)), ("Run", 6, (.6, -1, .15)), ("Walk", 20, (.8, -1, .2)), ("Death", 102, (.7, -1, .5)), ("Roar", 36, (1, -.6, .1))): play(n, f); gpu(48); stage([bpy.data.objects["Mesh"]], human=False); shot(f"act_{n}", (.2, 0, 1.5 if n != "Death" else 1.1), d, 15.5, (1400, 900))
    if "film" not in a_: save(radius=1.45, height=3.2)
if STEP == "anim": animate(); sys.exit()

start("wild_hulkback", OUT_); AOS[0] = 4.
bones({
    "Root": (None, (0, 0, 0), (.4, 0, 0)), "Hips": ("Root", (-1.55, 0, 1.60), (-1.0, 0, 1.60)), "Spine_01": ("Hips", (-1.0, 0, 1.60), (-.3, 0, 1.62)), "Spine_02": ("Spine_01", (-.3, 0, 1.62), (.45, 0, 1.62)), "Spine_03": ("Spine_02", (.45, 0, 1.62), (1.35, 0, 1.55)),
    "Shell": ("Spine_02", (-.35, 0, 1.9), (.35, 0, 1.9)), "Neck_01": ("Spine_03", (1.35, 0, 1.55), (1.75, 0, 1.38)), "Neck_02": ("Neck_01", (1.75, 0, 1.38), (2.10, 0, 1.20)), "Head": ("Neck_02", (2.10, 0, 1.20), (3.0, 0, .92)), "Jaw": ("Head", (2.18, 0, .86), (2.88, 0, .66)),
    "Tail_01": ("Hips", (-1.95, 0, 1.50), (-2.40, 0, 1.28)), "Tail_02": ("Tail_01", (-2.40, 0, 1.28), (-2.85, 0, 1.0)),
    "Leg_FL_01": ("Spine_03", (1.12, .70, 1.52), (.97, .88, .98)), "Leg_FL_02": ("Leg_FL_01", (.97, .88, .98), (1.15, .86, .36)), "Leg_FL_03": ("Leg_FL_02", (1.15, .86, .36), (1.21, .86, .13)), "Leg_FL_04": ("Leg_FL_03", (1.21, .86, .13), (1.44, .87, .06)),
    "Leg_ML_01": ("Spine_02", (-.22, .78, 1.52), (-.37, 1.01, .98)), "Leg_ML_02": ("Leg_ML_01", (-.37, 1.01, .98), (-.21, 1.0, .36)), "Leg_ML_03": ("Leg_ML_02", (-.21, 1.0, .36), (-.15, 1.0, .13)), "Leg_ML_04": ("Leg_ML_03", (-.15, 1.0, .13), (.08, 1.02, .06)),
    "Leg_BL_01": ("Hips", (-1.55, .66, 1.52), (-1.36, .86, .98)), "Leg_BL_02": ("Leg_BL_01", (-1.36, .86, .98), (-1.60, .84, .36)), "Leg_BL_03": ("Leg_BL_02", (-1.60, .84, .36), (-1.54, .84, .13)), "Leg_BL_04": ("Leg_BL_03", (-1.54, .84, .13), (-1.31, .85, .06)),
})
B = Body(.011 if STEP != "clay" else .02); L = dict(sym=True); SP = ["Hips", "Spine_01", "Spine_02", "Spine_03"]; NK = ["Spine_03", "Neck_01", "Neck_02", "Head"]; HD = ["Head"]
# 몸통: 늘어진 배, 앞이 무거운 통
B.tube([(-2.02, 0, 1.52), (-1.7, 0, 1.53), (-1.1, 0, 1.49), (-.3, 0, 1.45), (.5, 0, 1.47), (1.1, 0, 1.50), (1.5, 0, 1.47)], [(.40, .40), (.72, .58), (.90, .61), (.98, .62), (.96, .61), (.80, .57), (.50, .44)], .12, bones=SP)
B.tube([(1.2, 0, 1.55), (1.6, 0, 1.42), (1.95, 0, 1.24), (2.25, 0, 1.12)], [(.56, .50), (.46, .42), (.42, .34), (.42, .27)], .14, bones=NK)
B.tube([(1.3, 0, 1.08), (1.6, 0, .98), (1.9, 0, .92), (2.2, 0, .88)], [(.20, .16), (.17, .17), (.15, .13), (.18, .08)], .12, bones=NK)                        # 늘어진 목살
B.tube([(1.15, .34, 1.46), (1.6, .27, 1.26), (2.0, .25, 1.12), (2.25, .22, 1.04)], [(.26, .34), (.24, .30), (.22, .25), (.20, .20)], .14, bones=NK, **L)          # 두 근육 사이를 메우는 목 옆살
B.muscle((1.15, .50, 1.75), (2.2, .34, 1.25), .17, (0, .03, .02), .12, bones=NK, **L); B.muscle((1.15, .50, 1.25), (2.2, .36, 1.02), .14, (0, .02, -.04), .12, bones=NK, **L)
B.tube([(-1.8, 0, 1.55), (-2.1, 0, 1.47), (-2.4, 0, 1.29), (-2.65, 0, 1.12), (-2.9, 0, .96)], [(.40, .36), (.28, .28), (.20, .19), (.14, .13), (.07, .06)], .14, bones=["Hips", "Tail_01", "Tail_02"])
def leg(n, h, kn, an, x, y, back):
    b = LEG[n]; top = "Spine_03" if n == "FL" else "Spine_02" if n == "ML" else "Hips"; hx, hy, hz = h; kx, ky, kz = kn; ax, ay, az = an; s = -1 if back else 1
    B.tube([(hx, hy - .16, hz + .22), (hx - .02 * s, hy, hz - .05), ((hx + kx) / 2, (hy + ky) / 2 + .02, 1.24), (kx + .02 * s, ky, kz)], [(.26, .42), (.30, .42), (.27, .34), (.215, .245)], .16, up=(1, 0, 0), bones=[top, b[0]], **L)          # 넓적다리·어깨
    B.tube([(kx + .02 * s, ky, kz + .05), ((kx * .6 + ax * .4), (ky + ay) / 2, .74), (ax - .005, ay, .50), (ax, ay, .36)], [(.215, .24), (.205, .225), (.165, .18), (.175, .19)], .06, up=(1, 0, 0), bones=b[:2], **L)          # 아랫다리: 발목으로 가늘어진다
    B.tube([(ax, ay, .40), (ax + .03, ay, .24), (ax + .06, ay, .11)], [(.175, .185), (.21, .23), (.245, .27)], .06, up=(1, 0, 0), bones=b[1:4], **L); B.ball((ax + .07, ay, .075), (.31, .275, .085), .05, bones=[b[3]], **L); B.ball((ax - .16, ay, .10), (.14, .19, .10), .05, bones=b[2:4], **L)          # 발과 뒤축 살
    B.muscle((hx + .10 * s, hy + .12, hz + .1), (kx + .14 * s, ky + .07, kz + .02), .17, (.05 * s, .07, 0), .05, bones=[b[0]], **L); B.muscle((hx - .20 * s, hy + .08, hz + .05), (kx - .13 * s, ky + .03, kz + .02), .18, (-.08 * s, .06, 0), .05, bones=[b[0]], **L)
    B.muscle((kx - .10 * s, ky + .05, kz), (ax - .09 * s, ay + .05, .42), .115, (-.05 * s, .04, 0), .035, peak=.3, bones=[b[1]], **L); B.muscle((kx + .12 * s, ky + .06, kz - .03), (ax + .10, ay + .05, .40), .085, (.02, .03, 0), .03, peak=.3, bones=[b[1]], **L)
    B.ball((kx + (-.17 * s), ky + .02, kz + .02), (.10, .13, .13), .07, bones=b[:2], **L); B.tube([(ax - .16, ay + .02, .56), (ax - .165, ay + .02, .40), (ax - .19, ay + .02, .2)], [.035, .03, .04], .035, bones=b[1:3], **L)                                    # 팔꿈치·무릎 돌기, 뒤꿈치 힘줄
    B._add(lambda P: P[:, 2] - 0., (ax - .45, ay - .45, -.4), (ax + .55, ay + .45, .02), .03, True, "hide", [b[3]], True, "y")          # 땅에 눌린 평평한 발바닥
    N = []
    for a, r in ((-52, .058), (-19, .074), (14, .078), (47, .062)): d = V((math.cos(rad(a)), math.sin(rad(a)), 0)); c = V((ax + .07, ay, 0)); B.ball(tuple(c + d * .235 + V((0, 0, .085))), (r * 1.35, r * 1.35, .085), .035, bones=[b[3]], **L); N.append(([tuple(c + d * q + V((0, 0, z))) for q, z in ((.25, .125), (.335, .085), (.385, .022))], r, b[3]))
    return N
NAIL = leg("FL", (1.12, .70, 1.52), (.97, .88, .98), (1.15, .86, .36), 0, 0, False) + leg("ML", (-.22, .78, 1.52), (-.37, 1.01, .98), (-.21, 1.0, .36), 0, 0, False) + leg("BL", (-1.55, .66, 1.52), (-1.36, .86, .98), (-1.60, .84, .36), 0, 0, True)
EYES = (((2.47, .499, 1.117), .056, (.42, 1, .02)), ((2.26, .465, 1.086), .034, (-.05, 1, .06)))
def lids(B, c, r, look, hi, lo):
    """눈알을 따라 감기는 눈꺼풀: 위는 홍채 윗부분을 덮어 졸리고, 아래는 얇다. 눈구석에서 둘이 만난다."""
    f = V(look).normalized(); s = V((0, 0, 1)).cross(f).normalized(); u = f.cross(s); pt = lambda a, e, g: tuple(V(c) + (f * math.cos(rad(e)) * math.cos(rad(a)) + s * math.cos(rad(e)) * math.sin(rad(a)) + u * math.sin(rad(e))) * (r + g))
    [B.ball(pt(a, e, -.55 * r), .60 * r, .35 * r, bones=HD, **L) for a, e in ((-75, -48), (0, -84), (75, -48))]; B.ball(pt(-88, 38, -.38 * r), .62 * r, .4 * r, bones=HD, **L); B.ball(pt(80, 42, -.40 * r), .60 * r, .4 * r, bones=HD, **L); B.tube([pt(-72, 0, -.004), pt(-36, 27, .001), pt(0, 36, .003), pt(36, 27, .001), pt(72, -4, -.004)], [hi * .7, hi, hi * 1.1, hi, hi * .7], .022, bones=HD, **L); B.tube([pt(-70, -8, -.005), pt(-36, -34, -.002), pt(0, -43, .0), pt(36, -36, -.002), pt(70, -10, -.005)], [lo * .7, lo, lo, lo, lo * .7], .022, bones=HD, **L)
# 머리: 삽처럼 넓은 주둥이. 이마에는 등딱지와 같은 바위판
B.tube([(1.98, 0, 1.17), (2.25, 0, 1.11), (2.52, 0, 1.02), (2.74, 0, .935), (2.90, 0, .885), (2.98, 0, .86)], [(.36, .30), (.46, .29), (.46, .255), (.44, .205), (.40, .155), (.30, .10)], .06, bones=HD)
B.tube([(2.12, .38, .98), (2.38, .46, .90), (2.62, .45, .84), (2.82, .37, .80), (2.95, .20, .79), (2.98, 0, .79)], [(.10, .13), (.085, .12), (.080, .11), (.070, .095), (.062, .080), (.060, .075)], .05, bones=HD, **L)                                                       # 두툼한 윗입술과 뺨
B.muscle((2.10, .34, 1.22), (2.45, .46, .92), .13, (0, .06, 0), .05, bones=HD, **L); B.tube([(2.52, .16, 1.22), (2.72, .19, 1.09), (2.88, .20, .97)], [.07, .065, .05], .06, bones=HD, **L)
B.cut_ball((2.47, .505, 1.115), (.062, .06, .046), .03, bones=HD, tag="socket", **L); lids(B, *EYES[0], .017, .014)
B.cut_ball((2.26, .468, 1.085), (.036, .045, .028), .02, bones=HD, tag="socket", **L); lids(B, *EYES[1], .013, .012)
B.cut_tube([(2.86, .15, 1.03), (2.905, .20, .985), (2.92, .26, .94)], [.018, .032, .016], .02, bones=HD, tag="socket", **L); B.tube([(2.80, .19, 1.04), (2.845, .26, .985), (2.86, .32, .93)], [.022, .036, .02], .03, bones=HD, **L)
B.cut_tube([(2.25, 0, .775), (2.6, 0, .745), (2.85, 0, .725), (3.1, 0, .71)], [(.38, .045), (.46, .042), (.42, .040), (.36, .036)], .015, bones=HD, tag="mouth")
B.tube([(2.22, .43, .90), (2.42, .455, .79), (2.62, .43, .715), (2.78, .355, .70), (2.89, .22, .725), (2.93, 0, .745)], [(.06, .08), (.060, .085), (.058, .080), (.055, .070), (.050, .055), (.045, .045)], .05, bones=HD, **L)          # 아래턱을 덮는 처진 입술: 입꼬리가 내려간다
JW = ["Jaw"]; B.tube([(2.08, 0, .87), (2.35, 0, .735), (2.62, 0, .645), (2.80, 0, .630), (2.90, 0, .640)], [(.32, .14), (.38, .12), (.36, .075), (.30, .055), (.20, .035)], .03, bones=JW, tag="jaw"); B.tube([(2.30, .35, .76), (2.58, .35, .665), (2.80, .26, .655)], [.06, .05, .038], .03, bones=JW, tag="jaw", **L)
B.tube([(2.30, 0, .690), (2.55, 0, .695), (2.72, 0, .680)], [(.20, .03), (.18, .028), (.10, .018)], .03, bones=JW, tag="mouth")
for c, r, t, sd in (((2.34, .0, 1.335), (.40, .40, .16), (3, 16, 5), 3), ((2.26, .30, 1.27), (.28, .20, .14), (-26, 10, 14), 4), ((2.30, -.29, 1.26), (.31, .21, .15), (28, 12, -10), 5), ((2.60, .06, 1.215), (.20, .27, .11), (-4, 24, 10), 6)): rock(B, c, r, t, sd, HD, "boss", .07)
# 등딱지: 가운데 등성이의 큰 바위들과 양옆으로 처마처럼 흘러내린 판. 좌우가 다르다
SH = ["Shell"]; B.tube([(-2.0, 0, 1.92), (-1.4, 0, 2.02), (-.4, 0, 2.10), (.6, 0, 2.08), (1.25, 0, 1.96)], [(.60, .24), (1.05, .42), (1.22, .52), (1.10, .48), (.62, .28)], .05, bones=SH, tag="shell")
for i, (c, r, t) in enumerate((((.62, .10, 2.44), (.66, .62, .46), (4, -16, 8)), ((.02, -.04, 2.72), (.62, .62, .52), (-5, 20, -10)), ((-1.22, .10, 2.44), (.52, .58, .46), (6, -26, 14)), ((-1.75, -.04, 2.12), (.50, .52, .34), (-4, -26, 0)), ((1.22, -.10, 2.12), (.44, .52, .30), (0, 10, -8)),
    ((.92, .74, 2.02), (.54, .42, .30), (-34, 6, -12)), ((.14, .90, 2.12), (.60, .46, .36), (-32, -6, 5)), ((-.76, .92, 2.04), (.58, .44, .32), (-36, -10, 10)), ((-1.50, .70, 1.94), (.50, .40, .28), (-32, -18, 24)),
    ((.86, -.80, 2.04), (.58, .42, .32), (36, 5, 14)), ((.0, -.94, 2.08), (.56, .44, .34), (34, -4, -6)), ((-.86, -.88, 2.10), (.62, .46, .36), (32, -12, -8)), ((-1.56, -.66, 1.92), (.48, .40, .26), (34, -20, -26)),
    ((.55, 1.16, 1.85), (.42, .22, .24), (-14, 4, -6)), ((-.32, 1.22, 1.86), (.46, .22, .25), (-12, -4, 0)), ((-1.14, 1.10, 1.82), (.42, .22, .22), (-14, -8, 12)), ((.48, -1.18, 1.84), (.46, .22, .25), (14, 3, 6)), ((-.44, -1.22, 1.87), (.44, .22, .26), (12, -5, 0)), ((-1.22, -1.08, 1.80), (.42, .22, .22), (15, -8, -12)),
    ((.30, .12, 2.98), (.46, .30, .22), (8, 24, 12)), ((-.02, -.34, 2.95), (.36, .22, .24), (-14, 16, -14)), ((-1.42, -.18, 2.70), (.26, .30, .20), (10, -30, 10)), ((.92, .30, 2.62), (.28, .24, .18), (6, 26, 20)))): rock(B, c, r, t, 20 + i, SH, "shell", .025, 18)
B.cut_tube([(-.72, -1.05, 2.62), (-.62, -.4, 2.66), (-.74, .2, 2.62), (-.60, 1.05, 2.60)], [(.13, .22), (.10, .26), (.13, .28), (.15, .20)], .05, bones=SH, tag="shell")                                   # 등을 가르는 골
HI = B.mesh()
def zone(R): return np.clip(R.w["shell"] + R.w["boss"], 0, 1)
def relief(R):
    w = R.w; P = R.P; x, y, z = P[:, 0], P[:, 1], P[:, 2]; s = zone(R); q = 1 - s; soft = q * (1 - np.clip(w["mouth"] + w["socket"], 0, 1)); hd = sm(2.0, 2.3, x)
    ph = (z + .16 * x + .10 * np.abs(y) + .055 * R.fbm(.6, 3, 21)) / .125; ph = ph + .42 * np.sin(ph * 1.31 + 1.1) + .30 * np.sin(ph * .57 + 2.3 + .5 * R.fbm(.9, 2, 65)) + .10 * np.sin(ph * 2.9); brk = sm(-.16, .12, R.fbm(.42, 3, 66) + .10 * np.sin(np.floor(ph) * 2.4)); f = ph - np.floor(ph); led = sm(0, .16, f) * (1 - .55 * sm(.3, 1., f)); hard = _hash_band(ph); e, r = R.cells(.42, 23); e2, _ = R.cells(.15, 24)
    d = s * (1 - .7 * w["boss"]) * (.036 * led * hard * (.12 + .88 * brk) + .030 * R.fbm(.30, 4, 22) - .030 * (1 - sm(0, .08, e)) * sm(.10, .45, R.fbm(.75, 2, 31)) - .005 * (1 - sm(0, .12, e2)) * sm(-.15, .25, R.fbm(.5, 2, 32)) + .010 * R.fbm(.05, 3, 25)) + s * w["boss"] * (.022 * R.fbm(.12, 4, 27) - .014 * (1 - sm(0, .12, e2)) + .010 * led)
    d = d + q * (.016 * R.fbm(.28, 3, 1) + .005 * R.fbm(.06, 3, 2) * (1 - .4 * hd)); fl = R.fiber(.085, 6, 2, 6, True); d = d - soft * (.012 * (1 - np.abs(fl)) ** 4) * (1 - .6 * hd)                      # 처진 살의 가로 주름
    belly = sm(1.35, 1.0, z) * sm(.75, .4, np.abs(y)) * sm(1.6, 1.2, x); d = d - .018 * belly * (1 - np.abs(np.sin(x * 21 + 2.5 * R.fbm(.4, 2, 8)))) ** 3
    F = [((1.62, 0, 1.25), (.85, 0, -.5), .30, .075, .030, None), ((1.98, 0, 1.12), (.85, 0, -.5), .18, .055, .022, None), ((-2.15, 0, 1.42), (-.8, 0, -.5), .24, .07, .022, None)]
    for n, sx in (("FL", 1), ("ML", 1), ("BL", -1)):
        h, k, a, t = (BONES[f"Leg_{n}_{i:02d}"][1] for i in range(1, 5)); F += [((k.x, k.y, k.z), (k - a), .15, .052, .017, (sx, 0, 0)), ((a.x, a.y, a.z + .02), (0, 0, 1), .10, .040, .013, None), ((h.x, h.y + .15, h.z - .12), (h - k), .22, .075, .020, (-sx, .3, 0))]
    for at, ax, wd, st, dp, sd in F: d = d + q * dp * R.folds(at, ax, wd, st, side=sd)
    e, r = R.cells(.075, 9, 1.2); arm = q * (sm(.75, .30, z) * .8 + .7 * hd * sm(-.3, .4, R.N[:, 2]) + .6 * sm(1.35, 1.7, z) * sm(.75, .95, np.abs(y)) + .5 * sm(-2.0, -2.4, x)); ft = 1 - .85 * sm(.85, .45, z) * (1 - hd); d = d + soft * ft * np.clip(arm, 0, 1) * .010 * sm(0, .5, e) * (.4 + r); e, _ = R.cells(.032, 10); d = d + soft * .0035 * ft * sm(0, .5, e)
    for p in (((2.2, .45, 1.2), (2.4, .53, 1.03), (2.6, .60, .95), (2.8, .56, .93)), ((1.28, 1.13, 1.0), (1.30, 1.06, .75), (1.24, 1.06, .5)), ((-1.35, 1.12, 1.05), (-1.4, 1.07, .8), (-1.5, 1.03, .55))): d = d + soft * .010 * R.line(p, .016, True)
    c_, g_ = collar(R); d = d + q * (.034 * c_ * (1 - .45 * np.abs(R.fiber(.10, 5, 2, 61))) - .030 * g_)
    for (ex, ey, ez), k in (((2.47, .52, 1.117), 1.), ((2.26, .47, 1.085), .6)): rr = np.linalg.norm((P * arr((1, 1, 1)) * np.stack([np.ones(len(x)), np.sign(y + 1e-6), np.ones(len(x))], 1) - arr((ex, ey, ez))) * arr((.85, 1, 1.15)), axis=1); d = d - soft * .006 * k * np.exp(-(rr / (.17 * k)) ** 2) * sm(.045 * k, .08 * k, rr) * (1 - np.abs(np.sin(math.pi * (rr + .008 * R.fbm(.08, 2, 63)) / .036))) ** 2
    fk = sm(.55, .85, np.abs(y)) * sm(.85, 1.15, z) * sm(1.95, 1.6, z) * sm(1.4, 1.1, np.abs(x)); d = d - soft * .020 * fk * (1 - np.abs(np.sin(math.pi * (x + .25 * (z - 1.3) + .07 * R.fbm(.45, 2, 64)) / .19))) ** 5
    d = d - .022 * scar(R) * soft; return np.clip(d, -.07, .07) * (1 - .85 * w["socket"])
def _hash_band(ph): i = np.floor(ph); return .45 + .55 * np.abs(np.sin(i * 12.9898) * 43758.547 % 1)
def scar(R): return np.clip(R.line([(1.35, -.98, 1.45), (1.18, -1.08, 1.25), (1.12, -1.10, 1.05)], .022) + R.line([(1.22, -.98, 1.5), (1.05, -1.1, 1.32), (.98, -1.14, 1.12)], .018) + R.line([(2.55, .25, 1.24), (2.72, .36, 1.12), (2.85, .40, .98)], .014) + R.line([(-1.7, .9, 1.4), (-1.55, 1.05, 1.2), (-1.5, 1.08, 1.0)], .02), 0, 1)
def collar(R):
    """등판과 살이 만나는 곳: (두툼하게 솟은 살 테, 판 바로 밑의 홈)."""
    if not hasattr(R, "cl"): D = np.maximum(B.near(R.P)[0]["shell"], 0); w = .02 * R.fbm(.25, 2, 62); R.cl = np.exp(-((D - .085 + w) / .055) ** 2), np.exp(-(D / .022) ** 2)
    return R.cl
def masks(R):
    x, y, z = R.P.T; N = R.N; s = zone(R); q = 1 - s; n = R.fbm(.3, 3, 31); hd = sm(2.0, 2.3, x); c_, g_ = collar(R); legz = sm(1.15, .85, z) * sm(1.9, 1.6, x) * sm(.45, .65, np.abs(y)); ay = np.abs(y); kn = sum(R.at(tuple(BONES[f"Leg_{k}_02"][1]), .26) for k in ("FL", "ML", "BL"))
    ey = np.linalg.norm(np.stack([(x - 2.47) * .85, (ay - .52), (z - 1.117) * 1.25], 1), axis=1); ey2 = np.linalg.norm(np.stack([(x - 2.26) * .85, ay - .47, (z - 1.085) * 1.2], 1), axis=1); lid = np.maximum(sm(.150, .062, ey), sm(.095, .040, ey2)); lid = np.clip(lid + .22 * R.fbm(.05, 3, 71) * (lid > .02), 0, 1); ring = np.exp(-((ey - .15) / .055) ** 2)
    pig = .42 + .30 * sm(1.1, 1.9, z) * (1 - hd) - .34 * sm(.1, -.7, N[:, 2]) * sm(.5, .9, z) + .40 * sm(.75, .10, z + .06 * n) + .22 * np.clip(kn, 0, 1) - .10 * hd + .16 * ring + .25 * g_ + .10 * n
    return dict(pig=np.clip(pig, 0, 1), legz=np.clip(legz + sm(1.5, 1.8, x) * (1 - hd) * .6, 0, 1), collar=c_ * q, lid=lid * q, lips=q * hd * np.clip(sm(.92, .80, z) * sm(2.3, 2.6, x) + .5 * sm(2.75, 2.95, x), 0, 1), stone=s, moss=s * sm(.50, .82, N[:, 2] + .25 * n) * sm(-.25, .20, R.fbm(.55, 3, 33)) * (1 - R.w["boss"] * .8), foot=q * .30 * sm(.30, .10, z + .10 * n), scar=scar(R) * q, wet=np.clip(R.w["mouth"] + .9 * R.w["socket"], 0, 1))
if STEP != "clay": sculpt(HI, B, relief, masks)

# ---------- 단단한 조각 ----------
rj = random.Random(5)
for p, r, bn in NAIL: horn(p, [r * .95, r * .9, r * .45], bn, "claw", 9, 2, .95, sym=True, tip=.3)
[eye(c, r, l, "Head", True, n) for (c, r, l), n in zip(EYES, (24, 14))]
for i in range(5): y = .035 + .054 * i; x = 2.84 - 1.3 * y * y; w = .023 + .004 * rj.random(); horn([(x - .04, y, .655), (x - .03, y, .680), (x - .03, y, .697 + .008 * rj.random())], [w, w, w * .7], "Jaw", "tooth", 8, 2, 1.1, up=(1, 0, 0), sym=True, tip=.5)          # 아랫앞니만 있다. 윗입술이 덮어 다물면 안 보인다
TC, TR = spline([(2.28, .47, .93), (2.42, .64, .86), (2.66, .74, .80), (2.92, .72, .86)], [.095, .086, .064, .032], 30); tl = np.append(0, np.cumsum(np.linalg.norm(np.diff(TC, axis=0), axis=1))); e_ = .034; tq = np.concatenate([np.linspace(0, tl[-1] - e_, 13), tl[-1] - e_ * (1 - np.sin(np.linspace(.3, 1.45, 6)))]); TQ = np.stack([np.interp(tq, tl, TC[:, i]) for i in range(3)], 1); TS = np.interp(tq, tl, np.interp(tl / tl[-1], [0, .3, .65, 1], [.095, .087, .062, .030])) * np.sqrt(np.clip(1 - np.clip(1 - (tl[-1] - tq) / e_, 0, 1) ** 2, .004, 1))
horn([tuple(p) for p in TQ], [float(v) for v in TS], "Head", "horn", 14, 1, .80, sym=True, tip=.02)                       # 땅을 긁는 뺨 뿔
DUST = ((150, 122, 92), .38)
layers("body", [layer("elephant"), layer("scale", "foot", base=(84, 78, 74), alt=(64, 60, 58), light=(124, 114, 104), u=3., grain=.012), layer("hide", "scar", base=(134, 106, 96), alt=(108, 84, 78), u=2., spots=0., rough=.7), layer("rock", "stone"), layer("moss", "moss"), layer("flesh", "wet", base=(92, 50, 48), alt=(48, 26, 28), u=3.)], DUST, (.0, .32), cavity=.45, edge=.12)
layers("claw", [layer("horn", base=(112, 102, 88), tip=(62, 55, 49), u=4., rough=.6)], DUST, (.0, .10)); layers("horn", [layer("tusk")], DUST, (0, .05)); layers("tooth", [layer("tooth", base=(150, 126, 86), root=(70, 46, 30), u=4.)], cavity=.4); layers("eye", [layer("calm")])
HEAD = ((2.55, 0, 1.02), 1.0); EX = [("eye", (2.47, -.55, 1.10), (.42, -1, .12), .17), ("seam", (.35, -1.05, 1.62), (.35, -1, -.05), .55), ("foot", (1.2, -.86, .45), (1, -.8, .25), .8), ("shell", (-.2, -.6, 2.3), (.3, -1, .45), 1.7)]
if STEP != "clay": bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_}/wild_hulkback_hi.blend", compress=True)          # 단계마다 남긴다
if STEP in ("clay", "hi", "all"): look([HI] + PARTS, ("side", "front", "rear"), HEAD, EX if STEP != "clay" else (), STEP == "clay", 40, "clay" if STEP == "clay" else "hi"); STEP in ("clay", "hi") and sys.exit()
JO = [((2.47, .55, 1.117), .10, .12)] + [((k.x, k.y, k.z), .30, .55) for n in LEG for k in [BONES[f"Leg_{n}_02"][1]]] + [((2.6, 0, .95), .62, .33), ((2.80, .25, .75), .30, .30)] + [((BONES[f"Leg_{n}_04"][1].x + .12, BONES[f"Leg_{n}_04"][1].y, .06), .34, .48) for n in LEG] + [((x, y, z), .30, .55) for x, y, z in ((1.25, .55, 1.95), (.95, 1.0, 1.85), (.4, 1.3, 1.8), (-.3, 1.35, 1.8), (-1.1, 1.25, 1.8), (-1.75, .9, 1.85), (-2.1, .3, 1.95))]          # 머리·턱·발·등판 가장자리에 면을 몰아준다
finish(HI, B, 35000, SIZE, JO, [b for n in LEG for b in (LEG[n][3], flip(LEG[n][3]))], {"Head": 1.6, "Jaw": 1.5, "Neck": 1.1}, extrude=.05)
bpy.data.orphans_purge(do_recursive=True); look([bpy.data.objects["Mesh"]], ("side", "front", "rear"), HEAD, EX, samples=48, tag="low", mats=False)
animate()
