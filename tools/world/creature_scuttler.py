"""청소벌레(wild_scuttler): 어디나 떼로 다니며 부스러기를 쓸어 먹는 작은 여섯 다리 다족류. 길이 0.35m. 겹친 등판, 앞에 빗자루 같은 빗살 팔 한 쌍, 뒤로 치켜든 갈래 꼬리.
사용: bash gb.sh creature_scuttler.py 출력폴더 단계(clay | hi | all 형태 그림부터 내보내기까지 | full 형태 그림만 뺀 전부 | anim) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import creature_kit as K; from creature_kit import *
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 2048
LEG = {n: [f"Leg_{n}_{i:02d}" for i in range(1, 4)] for n in ("FL", "ML", "BL")}
RT = ("shell", "limb"); _w = K.weights
def rigid_weights(o, body, soft=.22):
    """등판과 다리 마디는 뼈 하나에만 묶는다. 사이의 연한 막(joint, belly)만 휜다."""
    X, n = _w(o, body, soft); P = getP(o); best = np.full(len(P), 9., F32); who = np.zeros(len(P), int); soft_ = best.copy()
    for op in body.ops:
        if op["cut"]: continue
        d = op["f"](P)
        if op["tag"] in RT: m = d < best; best = np.where(m, d, best); who[m] = n.index(op["bones"][0])
        else: soft_ = np.minimum(soft_, d)
    R = np.nonzero(best <= soft_ + .8 * body.h)[0]; X[R] = 0; X[R, who[R]] = 1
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

def animate():
    load("wild_scuttler", OUT_); rig(); LN = ("FL", "FR", "ML", "MR", "BL", "BR")
    for n, c in LEG.items(): add_leg(n, c, 1); add_leg(flip("_" + n)[1:], [flip(b) for b in c], 1)
    follow("Tail", .03, .6)
    mark("Head", "Head", (.135, 0, .062)); mark("Mouth", "Head", (.165, 0, .045)); mark("Chest", "Hips", (0, 0, .07)); [mark("Foot_" + n, f"Leg_{n}_03", BONES[f"Leg_{n}_03"][2]) for n in LN]
    jaw = lambda o: {"Jaw_L": (0, 30 * o, 0), "Jaw_R": (0, -30 * o, 0)}; H = {n: (0, 0, 0, 0, 0, 0) for n in LN}
    comb = lambda l, r, u=0: {"Arm_L_01": (u, l * .5, 0), "Arm_L_02": (u * .5, l, 0), "Arm_R_01": (u, -r * .5, 0), "Arm_R_02": (u * .5, -r, 0)}
    E = {"Hips@": (0, 0, 0), "Hips": (0, 0, 0), "Spine_01": (0, 0, 0), "Spine_02": (0, 0, 0), "Head": (0, 0, 0), "Tail_01": (0, 0, 0), "Tail_02": (0, 0, 0), "Tail_03": (0, 0, 0), **comb(0, 0), **jaw(0)}
    clip("Idle", 2.4, [(0, E), (.2, {**comb(18, -22, 3), "Head": (-3, 4, 0), **jaw(.5)}), (.4, {**comb(-24, 16, -2), **jaw(.1)}), (.6, {**comb(16, -20, 3), "Head": (-2, -5, 0), "Hips@": (0, .002, -.003), **jaw(.6)}), (.8, {**comb(-22, 18, -2), **jaw(.1)}), (1.0, {**comb(0, 0, 12), "Head": (8, 0, 0), "Spine_02": (4, 0, 0), "Tail_01": (6, 0, 0)}), (1.35, {"Head": (10, 14, 6), **comb(6, 6, 16), "Tail_01": (8, 5, 0)}), (1.42, {"Head": (10, 13, 6)}), (1.6, {"Head": (8, -14, -6), **comb(2, 2, 14), "Tail_01": (6, -6, 0)}), (1.95, {**comb(20, -20, 2), "Head": (-2, 0, 0), "Spine_02": (0, 0, 0), "Hips@": (0, -.002, -.003), **jaw(.4)}), (2.15, {**comb(-20, 18, -2), **jaw(.1)})], True)      # 번갈아 쓸어 담다가 고개를 들고 살핀다
    PH = dict(FL=0, MR=.03, BL=.97, FR=.5, ML=.53, BR=.47)                                 # 세 발씩 번갈아
    cox = lambda p, d, a: {f"Leg_{n}_01": (0, (-1 if n[1] == "L" else 1) * a * math.cos(2 * math.pi * (p + PH[n] - d / 2)), 0) for n in LN}
    def walk(p): return {"Hips@": (0, wave(p, .003, 1, .1), wave(p, .0016, 2, .1)), "Hips": (wave(p, 1, 2, .2), wave(p, 3, 1, .1), wave(p, 2, 1, .3)), "Spine_01": (0, wave(p, -2, 1, .1), 0), "Spine_02": (0, wave(p, -2.5, 1, .1), 0), "Head": (wave(p, 2, 2, .1), wave(p, -2, 1, .2), 0), "Tail_01": (0, wave(p, -4, 1, .0), 0), "Tail_02": (0, wave(p, -5, 1, .9), 0), "Tail_03": (0, wave(p, -6, 1, .8), 0), **comb(wave(p, 16), wave(p, 16, 1, .5), 4), **jaw(.2), **cox(p, .56, 10)}
    gait("Walk", .467, .28, PH, .56, .022, walk)
    def run(p): return {"Hips@": (0, wave(p, .004, 1, .1), -.006 + wave(p, .002, 2, .1)), "Hips": (3 + wave(p, 1.5, 2, .2), wave(p, 5, 1, .1), wave(p, 3, 1, .3)), "Spine_01": (0, wave(p, -3, 1, .1), 0), "Spine_02": (0, wave(p, -4, 1, .1), 0), "Head": (4, wave(p, -3, 1, .2), 0), "Tail_01": (10, wave(p, -6, 1, .0), 0), "Tail_02": (6, wave(p, -7, 1, .9), 0), "Tail_03": (4, wave(p, -8, 1, .8), 0), **comb(-26, -26, 14), **jaw(.2), **cox(p, .5, 13)}
    gait("Run", .2, 1.15, PH, .5, .028, run)
    clip("Attack1", .7, [(0, E), (.18, {"Hips@": (-.035, 0, -.020), "Hips": (5, 0, 0), "Spine_02": (6, 0, 0), "Head": (12, 0, 0), "Tail_01": (12, 0, 0), **comb(34, 34, 22), **jaw(1.2), **H}), (.267, {"Hips@": (.060, 0, .000), "Hips": (2, 0, 0), "Spine_02": (-4, 0, 0), "Head": (-6, 0, 0), "Tail_01": (-14, 0, 0), **comb(-30, -30, 0), **jaw(1.1), "FL": (.05, 0, 0, 0, 0, 0), "FR": (.04, 0, 0, 0, 0, 0)}), (.30, {"Hips@": (.064, 0, -.004), **jaw(-.1), "FL": (.05, 0, 0, 0, 0, 0), "FR": (.04, 0, 0, 0, 0, 0)}),              # 튀어나가 물고 뜯기
        (.38, {"Hips": (3, 6, 8), "Head": (2, 14, 14)}), (.46, {"Hips": (3, -6, -8), "Head": (2, -14, -14), "Hips@": (.050, 0, -.004), "FL": (.05, 0, 0, 0, 0, 0), "FR": (.04, 0, 0, 0, 0, 0)}), (.54, {"FL": (.02, 0, .015, 0, 0, 0), "FR": (.04, 0, 0, 0, 0, 0)}), (.60, {"FL": (0, 0, 0, 0, 0, 0), "FR": (.02, 0, .015, 0, 0, 0)}), (.7, {**E, "FR": (0, 0, 0, 0, 0, 0)})], hit=.3)
    J = lambda x, z, l: {n: (x * (1 if n[0] == "F" else .4 if n[0] == "M" else -.6), 0, z, 0, 0, l) for n in LN}
    clip("Attack2", .9, [(0, {**E, **H}), (.22, {"Hips@": (-.02, 0, -.030), "Hips": (6, 0, 0), "Head": (6, 0, 0), "Tail_01": (-10, 0, 0), **comb(10, 10, 6), **H}), (.30, {"Hips@": (.05, 0, .05), "Hips": (22, 0, 0), **J(.02, .01, .6), **comb(36, 36, 34), **jaw(1.2)}), (.40, {"Hips@": (.13, 0, .10), "Hips": (14, 0, 0), "Tail_01": (12, 0, 0), **J(.035, .02, 1)}), (.467, {"Hips@": (.15, 0, .075), "Hips": (-6, 0, 0), **J(.04, .01, 1), **comb(-34, -34, 6), **jaw(.0)}),                          # 뛰어올라 덮치며 빗살로 긁는다
        (.56, {"Hips@": (.14, 0, -.022), "Hips": (-1, 0, 0), "Head": (6, 0, 0), "Tail_01": (-12, 0, 0), **comb(-20, -20, 24), **{n: (.14, 0, 0, 0, 0, 0) for n in LN}}), (.64, {"Hips@": (.12, 0, -.008), **{n: (.14 if n in ("FL", "MR", "BL") else .10, 0, 0 if n in ("FL", "MR", "BL") else .014, 0, 0, 0) for n in LN}}), (.72, {"Hips@": (.08, 0, 0), **{n: (.10 if n in ("FL", "MR", "BL") else .05, 0, .014 if n in ("FL", "MR", "BL") else 0, 0, 0, 0) for n in LN}}), (.80, {**{n: (.05 if n in ("FL", "MR", "BL") else .02, 0, 0 if n in ("FL", "MR", "BL") else .012, 0, 0, 0) for n in LN}}), (.9, {**E, **H})], hit=.467)
    clip("Hit", .4, [(0, E), (.067, {"Hips@": (-.03, .012, -.012), "Hips": (6, 10, -10), "Spine_02": (-4, 8, 0), "Head": (-14, 8, 0), "Tail_01": (-14, -10, 0), "Tail_02": (-8, 0, 0), **comb(-30, -34, 26)}), (.16, {"Hips@": (-.035, .012, -.016), "Hips": (0, 5, -3)}), (.27, {"Hips@": (-.012, 0, .004), "Hips": (-1, -2, 2)}), (.4, E)])
    curl = lambda k, j=0.: {n: tuple(V((-.10 if n[0] == "F" else 0 if n[0] == "M" else .10, -.115 if n[1] == "L" else .115, .030)) * k + V((0, 0, .012 * j * (-1) ** i))) + (0, 0, 1) for i, n in enumerate(LN)} | {f"Leg_{n}_01": (0, 0, (-55 if n[1] == "L" else 55) * k) for n in LN}
    clip("Death", 1.4, [(0, {**E, **H}), (.10, {"Hips@": (-.02, 0, .035), "Hips": (14, 0, 25), "Head": (14, 0, 0), **comb(30, 30, 30), **jaw(1), **{n: (0, 0, .02, 0, 0, .7) for n in LN}}), (.24, {"Hips@": (-.05, -.03, .06), "Hips": (6, 6, 105), **{n: (0, 0, 0, 0, 0, 1) for n in LN}}), (.38, {"Hips@": (-.06, -.045, -.012), "Hips": (0, 10, 186), "Tail_01": (36, 0, 0), "Tail_02": (20, 0, 0), **curl(.15)}), (.46, {"Hips@": (-.06, -.05, .004), "Hips": (0, 11, 172)}), (.56, {"Hips@": (-.06, -.05, -.014), "Hips": (0, 11, 182), **curl(.25, 1)}),            # 튕겨 뒤집히고, 다리가 떨리다 오그라든다
        (.66, curl(.45, -1)), (.76, curl(.45, 1)), (.88, {**curl(.7, -.6), "Tail_01": (34, 0, 0), "Tail_02": (18, 0, 0), "Head": (-10, 0, 0), **comb(-20, -26, 0), **jaw(.3)}), (1.15, curl(.95)), (1.4, {"Hips@": (-.06, -.05, -.014), "Hips": (0, 11, 183), "Tail_01": (38, 0, 0), "Tail_02": (22, 0, 0), "Head": (-14, 0, 0), **curl(1), **comb(-24, -30, 0), **jaw(.3)})], settle=True)
    clip("Roar", 1.2, [(0, E), (.2, {"Hips@": (-.02, 0, -.018), "Tail_01": (-6, 0, 0), **comb(0, 0, 18), **H}), (.36, {"Hips@": (-.015, 0, .012), "Hips": (20, 0, 0), "Spine_02": (8, 0, 0), "Head": (6, 0, 0), "Tail_01": (-16, 0, 0), "Tail_02": (-10, 0, 0), **comb(40, 40, 36), **jaw(1.2), "FL": (.02, 0, .055, 0, 0, 0), "FR": (.02, 0, .045, 0, 0, 0)}), *[(.44 + .07 * i, {**comb(40 - 24 * (i % 2), 16 + 24 * (i % 2), 36), "Tail_02": (-10, 8 * (-1) ** i, 0), "Head": (6, 5 * (-1) ** i, 0), **jaw(1.2 - .7 * (i % 2))}) for i in range(7)], (.92, {"Hips": (16, 0, 0), "FL": (.02, 0, .045, 0, 0, 0), "FR": (.02, 0, .04, 0, 0, 0)}), (1.08, {"FL": (0, 0, 0, 0, 0, 0), "FR": (0, 0, 0, 0, 0, 0)}), (1.2, E)])
    film(list(K.CLIPS), 8, tag="film", view=(.6, -1, .35))
    for n, f, d in (("Attack1", 9, (.9, -.8, .35)), ("Attack2", 13, (.7, -1, .2)), ("Run", 2, (.8, -1, .4)), ("Walk", 5, (.6, -1, .5)), ("Death", 42, (.7, -1, .7)), ("Roar", 14, (1, -.6, .2))): play(n, f); gpu(48); stage([bpy.data.objects["Mesh"]], human=False); shot(f"act_{n}", (.02 if n != "Attack2" else .1, 0, .07), d, 1.05, (1400, 900))
    if "film" not in a_: save(radius=.15, height=.16)
if STEP == "anim": animate(); sys.exit()

start("wild_scuttler", OUT_); AOS[0] = .30
bones({
    "Root": (None, (0, 0, 0), (.05, 0, 0)), "Hips": ("Root", (-.045, 0, .072), (.005, 0, .076)), "Spine_01": ("Hips", (.005, 0, .076), (.045, 0, .074)), "Spine_02": ("Spine_01", (.045, 0, .074), (.090, 0, .068)), "Head": ("Spine_02", (.090, 0, .066), (.160, 0, .050)), "Jaw_L": ("Head", (.142, .016, .044), (.172, .005, .036)),
    "Tail_01": ("Hips", (-.045, 0, .072), (-.085, 0, .072)), "Tail_02": ("Tail_01", (-.085, 0, .072), (-.120, 0, .078)), "Tail_03": ("Tail_02", (-.120, 0, .078), (-.150, 0, .090)),
    "Leg_FL_01": ("Spine_01", (.050, .026, .056), (.062, .044, .060)), "Leg_FL_02": ("Leg_FL_01", (.062, .044, .060), (.100, .092, .104)), "Leg_FL_03": ("Leg_FL_02", (.100, .092, .104), (.138, .138, 0)),
    "Leg_ML_01": ("Hips", (.004, .032, .056), (.005, .052, .060)), "Leg_ML_02": ("Leg_ML_01", (.005, .052, .060), (.002, .112, .112)), "Leg_ML_03": ("Leg_ML_02", (.002, .112, .112), (-.004, .166, 0)),
    "Leg_BL_01": ("Hips", (-.040, .028, .056), (-.051, .046, .060)), "Leg_BL_02": ("Leg_BL_01", (-.051, .046, .060), (-.094, .096, .116)), "Leg_BL_03": ("Leg_BL_02", (-.094, .096, .116), (-.150, .140, 0)),
    "Arm_L_01": ("Spine_02", (.092, .030, .050), (.128, .064, .072)), "Arm_L_02": ("Arm_L_01", (.128, .064, .072), (.188, .058, .030)),
})
B = Body(.0009 if STEP != "clay" else .0016); L = dict(sym=True); CORE = ["Hips", "Spine_01", "Spine_02", "Tail_01", "Tail_02", "Tail_03"]
B.tube([(-.145, 0, .080), (-.115, 0, .068), (-.07, 0, .060), (-.01, 0, .060), (.05, 0, .058), (.10, 0, .056)], [(.010, .007), (.020, .011), (.030, .015), (.035, .018), (.031, .017), (.022, .013)], .006, bones=CORE, tag="belly")
def tergite(x, z, w, h, l, tilt, bn, skew=0.):
    """겹친 등판 하나: 가로로 휜 아치. 뒤 가장자리가 들려 다음 판을 덮는다."""
    c, s = math.cos(rad(tilt)), math.sin(rad(tilt)); at = lambda u, y, v: (x + u * c - v * s, y, z + u * s + v * c)
    for u, q, r in ((.30, .93, .0044), (.02, 1., .0050), (-.28, 1.05, .0046), (-.50, 1.10, .0030)): B.tube([at(u * l - .010 * abs(a) ** 2.2, w * q * math.sin(a * 1.42) * 1.0, h * q * (math.cos(a * 1.42)) - .004 + (.0058 if u < -.4 else .0015 if u < -.2 else 0)) for a in np.linspace(-1, 1, 7)], [(l * .24, r * k) for k in (.45, .8, 1, 1, 1, .8, .45)], .004, bones=[bn], tag="shell", n=4)
    B.ball(at(-.36 * l, .30 * w, h * 1.02), (l * .20, .004, .0032), .004, bones=[bn], tag="shell", **L); B.ball(at(-.30 * l, 0, h * 1.10), (l * .26, .0042, .0050), .005, bones=[bn], tag="shell")
for x, z, w, h, l, t, bn in ((.076, .056, .040, .034, .046, -12, "Spine_02"), (.038, .058, .047, .044, .042, -4, "Spine_01"), (.000, .059, .050, .050, .042, 2, "Hips"), (-.038, .058, .047, .047, .042, 6, "Hips"), (-.074, .059, .040, .038, .040, 4, "Tail_01"), (-.107, .064, .030, .028, .036, -8, "Tail_02"), (-.136, .073, .020, .019, .032, -20, "Tail_03")): tergite(x, z, w, h, l, t, bn)
# 머리: 처마 밑의 뭉툭한 쐐기, 아래로 향한 입
B.tube([(.092, 0, .060), (.115, 0, .062), (.138, 0, .057), (.156, 0, .048)], [(.022, .013), (.027, .016), (.024, .014), (.014, .008)], .004, bones=["Head"], tag="shell"); B.tube([(.100, .018, .070), (.122, .023, .070), (.143, .018, .062)], [.004, .0052, .003], .004, bones=["Head"], tag="shell", **L); B.cut_ball((.156, 0, .040), (.014, .011, .007), .003, bones=["Head"], tag="mouth")
for x, y, z, r in ((.136, .0222, .061, .0046), (.127, .0262, .058, .0034), (.143, .0165, .0635, .0030)): B.cut_ball((x, y, z), r * 1.15, .0015, bones=["Head"], tag="socket", **L)
def seg(a, b, r0, r1, bone, bow=(0, 0, 0), mid=1.1):
    a, b, w = V(a), V(b), V(bow); T = (.04, .16, .42, .76, .92, 1.0); Q = (.50, .86, mid, .70, 1.12, .85); B.tube([a.lerp(b, t) + w * math.sin(math.pi * t) for t in T], [((r0 * (1 - t) + r1 * t) * q * .58, (r0 * (1 - t) + r1 * t) * q * 1.06) for t, q in zip(T, Q)], .002, bones=[bone], tag="limb", n=4, **L)
SP_ = []
for n, c in LEG.items():
    a, k0, kn, tip = V(BONES[c[0]][1]), V(BONES[c[1]][1]), V(BONES[c[2]][1]), V(BONES[c[2]][2]); f = {"FL": .95, "ML": 1., "BL": 1.12}[n]; par = BONES[c[0]][0]
    B.ball(tuple(a), .0098, .003, bones=[par, c[0]], tag="joint", **L); seg(a, k0, .0098 * f, .0086 * f, c[0]); B.ball(tuple(k0), .0064, .0015, bones=c[:2], tag="joint", **L); seg(k0, kn, .0070 * f, .0066 * f, c[1], (0, 0, .007), 1.35); B.ball(tuple(kn), .0054, .0015, bones=c[1:3], tag="joint", **L)
    for v in (1, -1): B.tube([tuple(k0.lerp(kn, t) + V((.0036 * f * v * z, 0, .007 * math.sin(math.pi * t) + .001))) for t, z in ((.14, .8), (.42, 1.15), (.72, .8), (.94, 1.))], [.0007, .0012, .0010, .0014], .0018, bones=[c[1]], tag="limb", n=4, **L)          # 마디 옆 모서리
    out = V((0, 1, 0)) * .010; q = lambda t: tuple(kn.lerp(tip, t) + out * math.sin(math.pi * min(1, t * 1.1)))
    B.tube([q(.03), q(.14), q(.34), q(.50), q(.55)], [(.0032 * f, .0040 * f), (.0036 * f, .0058 * f), (.0030 * f, .0044 * f), (.0026 * f, .0036 * f), (.0040 * f, .0048 * f)], .002, bones=[c[2]], tag="limb", **L); B.tube([q(.54), q(.62), q(.80), q(.95)], [.0034 * f, .0040 * f, .0027 * f, .0018], .0015, bones=[c[2]], tag="limb", **L); SP_.append(([q(.90), q(.96), tuple(tip)], .0022, c[2], 4))
    for t, l in ((.22, .010), (.36, .012), (.52, .014), (.68, .009)): p = V(q(t)); SP_.append(([tuple(p), tuple(p + V((-.004, l * .8, -l * .35)))], .0014, c[2], 3))
    for t, l in ((.45, .009), (.70, .011), (.95, .013)): p = k0.lerp(kn, t) + V((0, 0, .007 * math.sin(math.pi * t) + .005)); SP_.append(([tuple(p), tuple(p + V((-.003, l * .25, l)))], .0015, c[1], 3))
A1, A2 = "Arm_L_01", "Arm_L_02"; a, b, e = V(BONES[A1][1]), V(BONES[A2][1]), V(BONES[A2][2]); B.ball(tuple(a), .0075, .002, bones=["Spine_02", A1], tag="joint", **L); seg(a, b, .0062, .0058, A1, (0, .004, .004)); B.ball(tuple(b), .0050, .0015, bones=[A1, A2], tag="joint", **L); seg(b, e, .0056, .0040, A2, (.006, .004, .006), 1.2)
HI = B.mesh()
def relief(R):
    w = R.w; x, y, z = R.P.T; s, l = w["shell"], w["limb"]; d = (s + l) * .0004 * R.fbm(.012, 3, 1); e, r = R.cells(.0062, 5); d = d + s * sm(-.1, .5, R.N[:, 2]) * .0007 * sm(.1, .8, e) * r * (r > .4); e, r = R.cells(.0026, 6); d = d + (s + l) * .00022 * sm(.1, .6, e) * r
    d = d - s * .0006 * (1 - np.abs(R.fbm(.010, 2, 8, .5))) ** 8 + (w["belly"] + w["joint"]) * .0005 * R.fiber(.004, 5, 2, 11, True); return np.clip(d - .0014 * scar(R) * s, -.0020, .0020) * (1 - .8 * w["socket"])
def scar(R): return np.clip(R.line([(.02, -.018, .108), (.005, -.03, .10), (-.012, -.040, .088)], .0018) + R.line([(-.06, .012, .098), (-.075, .026, .088)], .0016), 0, 1)
def masks(R):
    x, y, z = R.P.T; w = R.w; n = R.fbm(.03, 3, 31); hard = w["shell"] + w["limb"]; q = np.min([np.where(x > c - .5 * l - .010, np.abs(x + .22 * np.abs(y) - (c - .47 * l)), 9) for c, l in ((.076, .046), (.038, .042), (.0, .042), (-.038, .042), (-.074, .040), (-.107, .036), (-.136, .032))], 0)
    return dict(edge=np.clip(w["shell"] * sm(.0052, .0020, q + .001 * n) * sm(.105, .09, x) + hard * scar(R), 0, 1), dark=w["shell"] * np.clip(sm(.013, .004, np.abs(y) + .005 * n) + .8 * sm(.15, .4, R.fbm(.035, 3, 33, .5)), 0, 1) * .95, legd=w["limb"] * np.clip(sm(.070, .030, z + .008 * n), 0, 1), soft=np.clip(w["belly"] + w["joint"], 0, 1), wet=np.clip(w.get("mouth", 0) + w["socket"], 0, 1))
if STEP != "clay": sculpt(HI, B, relief, masks)
rj = random.Random(4)
for p, r, bn, s in SP_: horn(p, [r] + [r * .7] * (len(p) - 2) + [r * .1], bn, "horn", s, 1 if len(p) < 3 else 2, 1., sym=True)
for i in range(11):                                                                      # 빗자루 빗살: 안으로 휜 긴 털
    t = .18 + .80 * i / 10; p = b.lerp(e, t) + V((.006, .004, .006)) * math.sin(math.pi * t); l = (.026 + .012 * math.sin(math.pi * t)) * (.85 + .3 * rj.random()); horn([tuple(p), tuple(p + V((.004, -.012, -l * .55))), tuple(p + V((-.004, -.030, -min(l, p.z - .002))))], [.0015, .0012, .0003], A2, "bristle", 3, 1, 1., sym=True)
horn([(.143, .013, .046), (.160, .013, .040), (.172, .003, .037)], [.0044, .0034, .0004], "Jaw_L", "horn", 6, 2, .8, sym=True)
for s, l in ((1, .115), (-1, .092)): horn([(-.146, .008 * s, .088), (-.146 - l * .35, .020 * s, .088 + l * .42), (-.146 - l * .72, .034 * s, .088 + l * .66), (-.146 - l, .052 * s, .088 + l * .60)], [.0040, .0028, .0019, .0004], "Tail_03", "horn", 5, 3, 1., ridge=.12)      # 치켜든 갈래 꼬리(길이가 다르다)
for s in (1, -1): horn([(.150, .012 * s, .058), (.178, .024 * s, .082), (.208, .044 * s, .084), (.232, .066 * s, .070)], [.0016, .0012, .0009, .0002], "Head", "bristle", 3, 2, 1.)
for x, y, z, r in ((.136, .0215, .061, .0046), (.127, .0255, .058, .0034), (.143, .0160, .0635, .0030)): eye((x, y, z), r, (.5, 1, .2), "Head", True, 10 if r > .004 else 8)
for x, w, z in ((.066, .040, .058), (.026, .047, .061), (-.014, .050, .062), (-.052, .047, .062), (-.088, .040, .064)): horn([(x, w * .97, z), (x - .008, w * 1.10, z - .002), (x - .020, w * 1.16, z - .001)], [.0034, .0024, .0004], {.066: "Spine_02", .026: "Spine_01", -.014: "Hips", -.052: "Hips", -.088: "Tail_01"}[x], "horn", 4, 1, .8, sym=True)      # 등판 옆 가시
DUST = ((172, 140, 104), .55); C_ = dict(u=.25, rough=.46)
layers("body", [layer("chitin", base=(112, 84, 58), alt=(88, 66, 48), edge=(160, 130, 94), dark=(34, 26, 22), **C_), layer("chitin", "dark", base=(52, 42, 36), alt=(40, 33, 30), edge=(96, 78, 60), **C_), layer("chitin", "legd", base=(66, 48, 38), alt=(48, 36, 31), **C_), layer("chitin", "edge", base=(186, 156, 112), alt=(160, 128, 90), **C_), layer("flesh", "soft", base=(150, 116, 92), alt=(116, 82, 68), rough=.5, u=.3), layer("flesh", "wet", u=.3)], DUST, (.0, .05), edge=.4)
layers("horn", [layer("horn", base=(104, 78, 54), tip=(40, 30, 26), u=.3)]); layers("bristle", [layer("horn", base=(120, 88, 56), tip=(186, 150, 104), u=.3)], cavity=.2); layers("eye", [layer("eye", iris=(40, 26, 18), white=(16, 12, 11), slit=2.5, u=.2)])
HEAD = ((.135, 0, .058), .075); EX = [("top", (.0, 0, .08), (.25, -.5, 1), .24), ("leg", (.05, -.08, .06), (.6, -1, .4), .11)]; VW = ("side", "front", "rear")
if STEP != "clay": bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_}/wild_scuttler_hi.blend", compress=True)          # 단계마다 남긴다
if STEP in ("clay", "hi", "all"): look([HI] + PARTS, VW, HEAD, EX, STEP == "clay", 40, "clay" if STEP == "clay" else "hi", human=False); STEP in ("clay", "hi") and sys.exit()
finish(HI, B, 6000, SIZE, [((.135, 0, .055), .035, .45)], (), {"Head": 1.4}, extrude=.0032)
bpy.data.orphans_purge(do_recursive=True); look([bpy.data.objects["Mesh"]], VW, HEAD, EX, samples=48, tag="low", mats=False, human=False)
animate()
