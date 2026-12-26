"""결정게(wild_crystalback): 황무지. 광석을 갈아 먹고 등에 청백색 결정이 자란 여섯 다리 갑각류. 높이 1.2m, 폭 2m. 오른 집게가 방패만큼 크고, 결정은 그 반대쪽으로 기울어 무게를 맞춘다.
사용: bash gb.sh creature_crystalback.py 출력폴더 단계(clay | hi | all 형태 그림부터 내보내기까지 | full 형태 그림만 뺀 전부 | anim) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import creature_kit as K; from creature_kit import *; import creature_uvfix
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 4096
EMIT["EmitCrystal"] = ((132, 200, 244), .45)
LEG = {n: [f"Leg_{n}_{i:02d}" for i in range(1, 4)] for n in ("FL", "ML", "BL")}; AR = [f"Arm_R_{i:02d}" for i in range(1, 5)]; AL = [f"Arm_L_{i:02d}" for i in range(1, 5)]
# ---------- 도구에 없는 것 ----------
RT = ("shell", "limb", "mineral"); _w = K.weights
def rigid_weights(o, body, soft=.22):
    """갑각 구역의 정점은 그 마디의 뼈 하나에만 묶는다. 마디 사이 연한 막(joint)만 휜다."""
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
def crystal(p, d, l, r, seed, kind, bone="Spine_01"):
    """여섯모 결정: 굵기가 고르지 않은 기둥과 한쪽으로 치우친 뾰족한 끝. kind: stone 불투명 / glow 빛남 / both 아래는 돌, 위는 빛남."""
    g = random.Random(seed); d = V(d).normalized(); q = d.to_track_quat("Z", "Y").to_matrix(); w = [g.uniform(.78, 1.12) for _ in range(6)]; a0 = g.random() * 6; tilt = V((g.uniform(-.35, .35), g.uniform(-.35, .35), 0)); cap = g.uniform(.70, .84)
    ring = lambda t, s, j=0.: [V(p) + q @ V((math.cos(a0 + i * math.pi / 3) * r * w[i] * s, math.sin(a0 + i * math.pi / 3) * r * w[i] * s, l * t + (j * r * (math.cos(a0 + i * math.pi / 3) * tilt.x + math.sin(a0 + i * math.pi / 3) * tilt.y) * 3))) for i in range(6)]
    apex = V(p) + q @ V((tilt.x * r, tilt.y * r, l)); m = g.uniform(.54, .70)
    m, j = (m, 1.) if kind == "both" else (.4, 0.); P = [v for x in (ring(-.15, .92), ring(.12, 1.), ring(m, 1., j), ring(cap, .95, 1)) for v in x] + [apex]; A = [t for t in (0, .12, m, cap) for _ in range(6)] + [1.]
    F = [(i * 6 + k, i * 6 + (k + 1) % 6, (i + 1) * 6 + (k + 1) % 6, (i + 1) * 6 + k) for i in range(3) for k in range(6)] + [(18 + k, 18 + (k + 1) % 6, 24) for k in range(6)]
    o = obj("crystal", P, F, "mineral", {"t": A, "a": [k % 2 for _ in range(4) for k in range(6)] + [.5], "gl": [dict(stone=.0, both=.6, glow=1.)[kind]] * 25, "big": [min(1., l / .25)] * 25}); o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons)); fa = o.data.attributes.new("face", "FLOAT", "FACE"); fa.data.foreach_set("value", [g.random() for _ in F]); K._part(o, bone)
def k_mineral(s):
    """녹주석 같은 결정: 뿌리는 광석이 섞여 탁하고 짙다, 끝은 맑고 밝다. 면마다 밝기가 다르고 세로줄, 속의 금과 흰 안개, 이 빠진 모서리."""
    t, a, gl = s.attr("t"), s.attr("a"), s.attr("gl"); face = s.attr("face")
    cb = s.n("ShaderNodeCombineXYZ"); s.l(s.mul(a, 11.), cb.inputs[0]); s.l(s.mul(face, 60.), cb.inputs[1]); s.l(s.mul(t, 1.2), cb.inputs[2]); st = s.n("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 1; st.inputs["Detail"].default_value = 5; s.l(cb.outputs[0], st.inputs["Vector"]); st = st.outputs[0]
    big, mid, fine = s.noise(.09, 4, dist=1.5), s.noise(.022, 5, dist=.8), s.noise(.004, 4); e = s.cell(.16, .25, (1, 1, .45))[0]; ed = s.ramp(s.m("ABSOLUTE", s.m("SUBTRACT", a, .5)), .455, .495); ct = s.ramp(s.m("ABSOLUTE", s.m("SUBTRACT", a, .5)), .46, .05)
    u = s.add(t, s.var(big, .45), s.mul(gl, .16)); col = s.mix(s.ramp(u, .12, .50), lin((46, 56, 56)), lin((84, 122, 134))); col = s.mix(s.ramp(u, .48, 1.0), col, lin((178, 214, 224))); col = s.mix(s.mul(ct, s.ramp(t, 1., .5), .45), col, lin((48, 88, 104)))                                  # 두꺼운 가운데가 짙다
    mist = s.mul(s.ramp(s.add(big, s.var(mid, .7)), .46, .86), s.ramp(t, .95, .35)); col = s.mix(s.mul(mist, .45), col, lin((196, 210, 208))); col = s.scale(col, s.add(1., s.var(face, .75), s.var(st, .50), s.var(mid, .25)))
    ck = s.mul(s.ramp(e, .007, .0), s.ramp(big, .50, .62)); hz = s.mul(s.ramp(e, .16, .0), s.ramp(big, .46, .66)); col = s.mix(s.mul(hz, .35), col, lin((206, 226, 228))); col = s.mix(s.mul(ck, .5), col, lin((236, 246, 246)))
    chip = s.mul(ed, s.ramp(s.add(mid, s.var(fine, .4)), .42, .58)); col = s.mix(s.mul(chip, .75), col, lin((214, 232, 234))); rt = s.ramp(s.add(t, s.var(mid, .30), s.var(fine, .12)), .20, .05); col = s.mix(rt, col, s.mix(s.ramp(fine, .4, .6), lin((58, 50, 42)), lin((96, 80, 62))))
    return col, s.add(.10, s.mul(mist, .12), s.mul(chip, .35), s.mul(rt, .75), s.mul(s.ramp(fine, .60, .72), .10)), s.add(s.mul(st, .0010), s.mul(chip, -.0016), s.mul(ck, -.0006), s.mul(rt, s.var(mid, .006)))
KIND["mineral"] = k_mineral
def k_ore(s):
    """모암: 검은 잿빛 바위, 깨진 면, 박힌 청록 알갱이와 녹."""
    e, r, _ = s.cell(.030, .7); e2, r2, d2 = s.cell(.011, .5); mid, fine = s.noise(.03, 6), s.noise(.004, 4); col = s.mix(r, lin((40, 42, 42)), lin((84, 82, 76))); col = s.scale(col, s.add(1., s.var(mid, .8), s.var(fine, .5))); g = s.mul(s.ramp(r2, .80, .86), s.ramp(d2, .5, .3)); col = s.mix(s.mul(g, .85), col, lin((112, 168, 174))); col = s.mix(s.mul(s.ramp(e, .10, .0), s.ramp(mid, .45, .6), .6), col, lin((92, 56, 34)))
    return col, s.add(.78, s.var(mid, .2), s.mul(g, -.55)), s.add(s.mul(r, .003), s.var(mid, .003), s.var(fine, .0008), s.mul(s.ramp(fine, .5, .6), -.0006), s.mul(g, .001))
KIND["ore"] = k_ore
def k_crab(s):
    """게 껍질. 색은 얼룩이 아니라 점점이 짙어진다(배 뼈색 → 녹빛 → 등 쇳빛). 마디 끝 두꺼운 테, 흙 낀 이음 홈, 밝은 돌기 끝, 층이 드러난 깨진 자리, 검은 집게 끝."""
    pg, lip, gr, tub, ch, tp, gw = (s.attr(n) for n in ("pig", "lip", "grv", "tub", "chip", "tipd", "grow")); big, mid, fine = s.noise(.16, 4, dist=.6), s.noise(.028, 6), s.noise(.0035, 4); f1 = s.cell(.013, .5)[2]; f2 = s.cell(.0065, .4, (1.03, .97, 1.01))[2]; pit = s.ramp(s.cell(.017, .6)[2], .16, .07)
    p = s.add(pg, s.var(big, .30), s.var(mid, .22)); dots = s.add(s.mul(s.ramp(f1, .55, .15), .34), s.mul(s.ramp(f2, .5, .15), .16), -.20); q = s.add(p, dots); col = s.mix(s.ramp(q, .16, .46), lin((176, 152, 118)), lin((112, 64, 40))); col = s.mix(s.ramp(q, .44, .80), col, lin((46, 40, 40))); col = s.scale(col, s.add(1., s.var(fine, .45), s.var(mid, .30)))
    gl = s.m("SINE", s.add(s.mul(gw, 6.283), s.var(mid, 2.2))); g1 = s.mul(s.ramp(gl, .2, 1.), s.ramp(s.add(big, s.var(mid, .6)), .48, .66)); col = s.mix(s.mul(g1, .10), col, lin((150, 122, 90))); col = s.mix(s.mul(pit, .55), col, lin((34, 24, 20)))
    col = s.mix(s.mul(s.ramp(s.add(tub, s.var(fine, .2)), .30, .95), .60), col, s.mix(.35, s.scale(col, 1.8), lin((132, 98, 66))))                                                         # 돌기 끝
    scr = s.mul(s.ramp(s.noise(.030, 4, (1, 9, 9), .3), .63, .70), s.ramp(big, .40, .60)); scr2 = s.mul(s.ramp(s.noise(.034, 4, (8, 1, 6), .4, off=7), .64, .70), s.ramp(big, .62, .42)); sc = s.clamp(s.add(scr, scr2)); col = s.mix(s.mul(sc, .40), col, lin((182, 156, 120)))
    lw = s.mul(lip, s.ramp(s.add(mid, s.var(fine, .4)), .30, .50)); col = s.mix(s.mul(lw, .85), col, lin((186, 158, 118)))
    x = s.add(tp, s.var(mid, .22), s.var(fine, .06)); col = s.mix(s.mul(s.ramp(s.add(x, s.mul(dots, .5)), .26, .50), .85), col, s.scale(lin((104, 50, 29)), s.add(1., s.var(mid, .9), s.var(fine, .5)))); dk = s.ramp(s.add(x, s.mul(dots, .25)), .40, .56); blk = s.scale(lin((30, 25, 27)), s.add(1., s.var(mid, .7), s.var(fine, .4))); blk = s.mix(s.mul(sc, .55), blk, lin((120, 104, 92))); sl = s.mul(s.ramp(s.noise(.034, 4, (.8, 12, 12), .25, off=3), .56, .63), s.ramp(mid, .32, .52)); wr = s.mul(s.attr("bite"), s.ramp(s.add(s.attr("hgt"), s.var(mid, 1.8), s.var(fine, .8)), .15, .85)); blk = s.mix(s.mul(sl, .62), blk, lin((104, 90, 82))); blk = s.mix(s.mul(wr, .72), blk, s.scale(lin((138, 114, 92)), s.add(1., s.var(fine, .6)))); blk = s.mix(s.mul(lw, .9), blk, lin((172, 154, 134))); col = s.mix(dk, col, blk)
    c3 = s.mul(ch, 4.); fr = s.m("FRACT", s.add(c3, s.var(fine, .25))); on = s.ramp(ch, .02, .07); step = s.ramp(fr, .30, .0); cc = s.mix(s.ramp(ch, .2, .9), lin((156, 124, 90)), lin((206, 190, 160))); cc = s.scale(cc, s.add(.72, s.mul(step, .55), s.var(fine, .4), s.var(mid, .3))); col = s.mix(s.mul(on, .95), col, cc)
    dirt = s.clamp(s.add(s.ramp(s.add(gr, s.var(mid, .4)), .25, .70))); col = s.mix(s.mul(dirt, .92), col, s.mix(s.ramp(fine, .42, .60), lin((40, 28, 21)), lin((104, 78, 54))))
    ro = s.add(.70, s.var(big, .16), s.var(mid, .20), s.var(fine, .14), s.mul(dk, -.16), s.mul(wr, .12), s.mul(sl, dk, .12), s.mul(sc, .16), s.mul(tub, -.12), s.mul(on, .30), s.mul(dirt, .40)); h = s.add(s.var(mid, .0016), s.var(fine, .0004), s.mul(pit, s.ramp(mid, .42, .62), -.0006), s.mul(gl, s.ramp(s.add(big, s.var(mid, .6)), .50, .72), .00030), s.mul(sc, -.0006), s.mul(on, s.add(s.mul(step, .0012), s.var(fine, .0012))), s.mul(s.ramp(f1, .5, .1), .0006), s.mul(sl, dk, -.0009))
    nz = s.n("ShaderNodeSeparateXYZ"); s.l(s.N, nz.inputs[0]); du = s.clamp(s.mul(s.ramp(nz.outputs[2], .10, .75), s.clamp(s.add(s.ramp(s.attr("hgt"), .15, -.9), s.mul(s.ramp(s.attr("cav"), -.05, -.8), .7))), s.ramp(s.add(mid, s.var(big, .6)), .30, .58), .80)); col = s.mix(du, col, s.scale(lin((150, 116, 82)), s.add(1., s.var(fine, .35)))); ro = s.fmix(du, ro, .95)
    return col, ro, h
KIND["crab"] = k_crab

# ---------- 동작 ----------
def animate():
    load("wild_crystalback", OUT_); rig(); LN = ("FL", "FR", "ML", "MR", "BL", "BR")
    for n, c in LEG.items(): add_leg(n, c, 1); add_leg(flip("_" + n)[1:], [flip(b) for b in c], 1)
    follow("Tail", .05, .5)
    mark("Head", "Head", (.50, 0, .56)); mark("Mouth", "Head", (.56, 0, .47)); mark("Chest", "Hips", (0, 0, .55)); mark("Claw", "Arm_R_03", (1.12, -.27, .44)); [mark("Foot_" + n, f"Leg_{n}_03", BONES[f"Leg_{n}_03"][2]) for n in LN]
    A0 = {"Arm_R_01": (0, 0, 0), "Arm_R_02": (0, 0, 0), "Arm_R_03": (0, 0, 0), "Arm_R_04": (0, 0, 0), "Arm_L_01": (0, 0, 0), "Arm_L_02": (0, 0, 0), "Arm_L_03": (0, 0, 0), "Arm_L_04": (0, 0, 0)}; jaw = lambda o: {"Jaw_L": (0, 26 * o, 0), "Jaw_R": (0, -24 * o, 0)}; big = lambda o: {"Arm_R_04": (24 * o, 6 * o, 0)}; sml = lambda o: {"Arm_L_04": (24 * o, 0, 0)}
    E = {"Hips@": (0, 0, 0), "Hips": (0, 0, 0), "Spine_01": (0, 0, 0), "Head": (0, 0, 0), "Tail_01": (0, 0, 0), "Tail_02": (0, 0, 0), **A0, **jaw(0), **{n: (0, 0, 0, 0, 0, 0) for n in LN}}
    clip("Idle", 3.6, [(0, {**{k: v for k, v in E.items() if k not in LN}, "Hips@": (0, 0, 0)}), (.25, {**jaw(.5)}), (.5, {**jaw(.1), "Head": (0, 5, 0)}), (.75, {**jaw(.55)}), (.9, {"Hips@": (0, .008, -.018), "Spine_01": (.7, 0, 0), "Hips": (.6, 0, .6), "Arm_R_01": (-2, 1, 0), "Arm_R_03": (-3, 0, 0), **big(.15), **jaw(.05)}), (1.3, {"Arm_L_01": (-10, -4, 0), "Arm_L_02": (-14, 0, 0), "Arm_L_03": (-20, 0, 0), **sml(.7), **jaw(.1)}), (1.5, {**sml(0)}),       # 작은 집게로 부스러기를 집어 입으로 가져간다
        (2.0, {"Hips@": (0, -.006, 0), "Hips": (0, 0, -.5), "Spine_01": (0, 0, 0), "Head": (0, -6, 0), "Arm_L_01": (4, 16, 0), "Arm_L_02": (6, -26, 0), "Arm_L_03": (22, -40, 0), "Arm_R_01": (1, -1, 0), "Arm_R_03": (2, 0, 0), **big(.02), **jaw(.8)}), (2.2, {**jaw(.2), **sml(.4)}), (2.45, {**jaw(.7)}), (2.7, {**jaw(.1), **sml(.1), "Arm_L_03": (20, -38, 0), "Hips@": (0, 0, -.016), "Spine_01": (.7, 0, 0)}), (2.95, {**jaw(.5)}), (3.2, {**jaw(.1), "Arm_L_01": (0, 4, 0), "Arm_L_03": (4, -6, 0)})], True)
    PH = dict(FL=0, MR=.04, BL=-.04 % 1, FR=.5, ML=.54, BR=.46)                             # 세 발(앞·뒤 왼쪽 + 가운데 오른쪽)씩 번갈아, 앞뒤로 조금씩 어긋나게
    cox = lambda p, d, a, z: {f"Leg_{n}_01": (0, (1 if n[1] == "R" else -1) * -a * math.cos(2 * math.pi * (p + PH[n] - d / 2)) * (1 if n[1] == "L" else 1), 0) for n in LN}
    def walk(p): return {"Hips@": (wave(p, .006, 2, .1), wave(p, .016, 1, .1), -.012 + wave(p, .010, 2, .1)), "Hips": (wave(p, .9, 2, .2), wave(p, 1.5, 1, .1), wave(p, 1.8, 1, .3)), "Spine_01": (wave(p, .4, 2, .05), 0, wave(p, .5, 1, .1)), "Head": (0, wave(p, -2, 1, .1), 0), "Arm_R_01": (wave(p, 2, 2, .0), wave(p, 2, 1, .9), 0), "Arm_R_02": (0, wave(p, 2, 1, .8), 0), "Arm_R_03": (-2 + wave(p, 3, 2, .9), 0, wave(p, 2, 1, .8)), "Arm_L_01": (wave(p, 3, 2, .4), wave(p, 4, 1, .9), 0), "Arm_L_03": (wave(p, 5, 2, .3), 0, 0), "Tail_01": (wave(p, 3, 2, .1), wave(p, 3, 1, .8), 0), **jaw(.1), **cox(p, .58, 7, 0)}
    gait("Walk", .867, .80, PH, .58, .10, walk)
    def run(p): return {"Hips@": (wave(p, .008, 2, .1), wave(p, .022, 1, .1), -.05 + wave(p, .014, 2, .1)), "Hips": (2 + wave(p, 1.4, 2, .2), wave(p, 2.5, 1, .1), wave(p, 2.4, 1, .3)), "Head": (0, wave(p, -3, 1, .1), 0), "Arm_R_01": (8 + wave(p, 2, 2, .0), 4 + wave(p, 2, 1, .9), 0), "Arm_R_02": (0, 8, 0), "Arm_R_03": (4 + wave(p, 4, 2, .9), 8, 0), "Arm_L_01": (6 + wave(p, 3, 2, .4), -6, 0), "Arm_L_03": (wave(p, 6, 2, .3), -14, 0), "Tail_01": (8 + wave(p, 4, 2, .1), 0, 0), **jaw(.3), **cox(p, .5, 10, 0)}
    gait("Run", .4, 2.5, PH, .5, .13, run)
    H = {n: (0, 0, 0, 0, 0, 0) for n in LN}
    clip("Attack1", 1.2, [(0, E), (.36, {"Hips@": (-.13, -.02, -.07), "Hips": (3, -16, 0), "Head": (0, 10, 0), "Arm_R_01": (4, -26, 0), "Arm_R_02": (0, -22, 0), "Arm_R_03": (6, -12, 0), **big(1.15), "Arm_L_01": (6, 10, 0), **jaw(.5), **H}), (.42, {"Hips@": (-.14, -.02, -.075), "Hips": (3, -17, 0)}),                    # 큰 집게를 뒤로 당겼다가 몸째 비틀어 내질러 자른다
        (.533, {"Hips@": (.17, .03, -.05), "Hips": (-1, 13, 0), "Head": (0, -8, 0), "Arm_R_01": (3, 20, 0), "Arm_R_02": (2, 26, 0), "Arm_R_03": (0, -8, 0), **big(1.1), **H}), (.60, {"Hips@": (.19, .03, -.06), "Hips": (-1, 15, 0), **big(-.10)}), (.72, {"Hips@": (.15, .03, -.05), "Arm_R_03": (10, -4, 12), "Hips": (1, 11, 0)}), (.80, {"Arm_R_03": (6, -4, -8)}), (1.2, E)], hit=.567)
    clip("Attack2", 1.6, [(0, E), (.20, {"Hips@": (-.03, 0, -.07), "Arm_R_01": (-6, 0, 0), **H}), (.62, {"Hips@": (-.10, .02, -.01), "Hips": (15, -5, 5), "Head": (-8, 0, 0), "Arm_R_01": (52, 4, 0), "Arm_R_02": (18, 6, 0), "Arm_R_03": (28, 6, 0), **big(.5), "Arm_L_01": (20, 12, 0), "Arm_L_03": (10, 0, 0), **sml(1), **jaw(1), "FL": (.05, .02, .34, 0, 0, 0), "FR": (.03, .02, .24, 0, 0, 0)}), (.72, {"Hips": (16, -5, 5), "Arm_R_01": (55, 4, 0)}),      # 몸을 세워 큰 집게를 망치처럼 내려찍는다
        (.867, {"Hips@": (.10, 0, -.07), "Hips": (-5, 3, -3), "Head": (0, 0, 0), "Arm_R_01": (-5, 8, 0), "Arm_R_02": (-2, 4, 0), "Arm_R_03": (0, 4, 0), **big(.0), "Arm_L_01": (0, 0, 0), "FL": (.08, .02, 0, 0, 0, 0), "FR": (.08, 0, 0, 0, 0, 0)}), (.95, {"Hips@": (.10, 0, -.055), "Hips": (-3.5, 3, -2)}), (1.15, {"Hips@": (.08, 0, -.07), "Hips": (-4, 2, -2), "Arm_R_01": (-4, 6, 0), **jaw(.3), "FL": (.08, .02, 0, 0, 0, 0), "FR": (.08, 0, 0, 0, 0, 0)}), (1.3, {"FL": (.03, .01, .06, 0, 0, 0), "FR": (.08, 0, 0, 0, 0, 0)}), (1.4, {"FL": (0, 0, 0, 0, 0, 0), "FR": (.04, 0, .05, 0, 0, 0)}), (1.5, {"FR": (0, 0, 0, 0, 0, 0)}), (1.6, E)], hit=.85)
    clip("Hit", .6, [(0, E), (.08, {"Hips@": (-.06, .03, -.05), "Hips": (4, 6, -6), "Spine_01": (1.5, 0, -1), "Head": (-8, -6, 0), "Arm_R_01": (6, 14, 0), "Arm_R_02": (0, 14, 0), "Arm_R_03": (4, 14, 0), "Arm_L_01": (14, -12, 0), "Arm_L_03": (0, -20, 0), "Tail_01": (-14, 0, 0), **jaw(0)}), (.20, {"Hips@": (-.08, .03, -.09), "Hips": (1, 4, -2)}), (.36, {"Hips@": (-.03, .0, -.03), "Hips": (-1, -1, 1), "Spine_01": (0, 0, 0)}), (.6, E)])
    fold = lambda n, k: (-.12 * k * (1 if n[0] == "F" else 0 if n[0] == "M" else -1), -(.30 if n[1] == "L" else -.30) * k, .0)
    clip("Death", 2.2, [(0, E), (.15, {"Hips@": (-.05, 0, .02), "Hips": (7, 0, 3), "Arm_R_01": (26, -10, 0), "Arm_R_03": (10, 0, 0), **big(1), "Arm_L_01": (24, 10, 0), **jaw(1.1), **H}), (.55, {"Hips@": (.02, -.03, -.14), "Hips": (-7, 3, -7), "Arm_R_01": (10, 0, 0), "Arm_R_03": (3, 0, 0), **big(.5), "Arm_L_01": (4, 0, 0), **{n: (*fold(n, .25), 0, 0, 0) for n in LN}}),          # 집게 무게 쪽으로 기울며 주저앉고, 다리는 거미처럼 안으로 오그라든다
        (.80, {"Hips@": (.04, -.05, -.27), "Hips": (-3, 4, -7), "Arm_R_01": (10, 8, 0), "Arm_R_03": (2, 8, 0), **{n: (*fold(n, .5), 0, 0, 0) for n in LN}}), (.90, {"Hips@": (.04, -.05, -.25), "Hips": (-2, 4, -6)}), (1.02, {"Hips@": (.04, -.05, -.275), "Hips": (-2, 4, -7), "Arm_R_01": (12, 10, 0), **big(.2), "Arm_L_01": (0, 6, 0)}), (1.7, {**{n: (*(V(fold(n, 1.)) + V((0, 0, .03 + .05 * (i % 3)))), 0, 0, 0) for i, n in enumerate(LN)}, "Arm_L_01": (4, 0, 0), "Arm_L_03": (-10, -10, 0), **jaw(.5)}), (2.2, {"Hips@": (.04, -.05, -.28), "Hips": (-2, 4, -7), "Arm_R_01": (12, 10, 0), "Arm_R_03": (0, 8, 0), **big(.3), "Arm_L_03": (-10, -10, 0), **jaw(.35), **{n: (*(V(fold(n, 1.05)) + V((0, 0, .03 + .05 * (i % 3)))), 0, 0, 0) for i, n in enumerate(LN)}})], settle=True)
    clip("Roar", 1.9, [(0, E), (.35, {"Hips@": (-.05, 0, -.08), "Hips": (-3, 0, 0), "Arm_R_01": (-4, 6, 0), "Arm_L_01": (-4, -6, 0), **jaw(.1), **H}), (.60, {"Hips@": (-.02, 0, .05), "Hips": (11, 0, 2), "Arm_R_01": (30, -22, 0), "Arm_R_02": (6, -14, 0), "Arm_R_03": (14, -8, 0), **big(1.1), "Arm_L_01": (30, 24, 0), "Arm_L_02": (6, 14, 0), "Arm_L_03": (14, 0, 0), **sml(1.1), **jaw(1.2), "Tail_01": (-10, 0, 0)}), (.72, {**big(.05)}), (.84, {**big(1.0), "Hips": (11, 3, -1)}), (.96, {**big(.05), "Arm_R_03": (18, -8, 0)}), (1.08, {**big(1.0), "Hips": (11, -3, 2)}), (1.2, {**big(.05), **jaw(.9)}), (1.35, {**big(.9), "Hips": (9, 0, 0), "Hips@": (-.02, 0, .04), "Arm_R_01": (26, -18, 0), "Arm_L_01": (24, 18, 0), **sml(.6)}), (1.9, E)])      # 집게를 부딪쳐 딱딱 소리를 낸다
    film(list(K.CLIPS), 8, tag="film", view=(.6, -1, .30))
    for n, f, d in (("Attack1", 17, (.9, -.7, .3)), ("Attack2", 21, (.8, -1, .15)), ("Run", 4, (.8, -1, .25)), ("Walk", 6, (1, -.5, .25)), ("Death", 66, (.7, -1, .5)), ("Roar", 20, (1, -.4, .15))): play(n, f); gpu(48); stage([bpy.data.objects["Mesh"]], human=False); shot(f"act_{n}", (.2, 0, .6 if n != "Death" else .35), d, 5.6, (1400, 900))
    if "film" not in a_: save(radius=.75, height=1.2)
if STEP == "anim": animate(); sys.exit()

start("wild_crystalback", OUT_); AOS[0] = 1.3
bones({
    "Root": (None, (0, 0, 0), (.15, 0, 0)), "Hips": ("Root", (-.22, 0, .50), (.05, 0, .50)), "Spine_01": ("Hips", (-.10, 0, .60), (.20, 0, .60)), "Head": ("Hips", (.34, 0, .53), (.58, 0, .51)), "Jaw_L": ("Head", (.44, .085, .49), (.585, .015, .46)),
    "Tail_01": ("Hips", (-.41, 0, .50), (-.52, 0, .47)), "Tail_02": ("Tail_01", (-.52, 0, .47), (-.59, 0, .415)), "Tail_03": ("Tail_02", (-.59, 0, .415), (-.64, 0, .34)),
    "Leg_FL_01": ("Hips", (.20, .33, .45), (.28, .48, .50)), "Leg_FL_02": ("Leg_FL_01", (.28, .48, .50), (.44, .77, .70)), "Leg_FL_03": ("Leg_FL_02", (.44, .77, .70), (.60, .94, 0)),
    "Leg_ML_01": ("Hips", (-.03, .37, .45), (-.03, .53, .50)), "Leg_ML_02": ("Leg_ML_01", (-.03, .53, .50), (-.03, .86, .73)), "Leg_ML_03": ("Leg_ML_02", (-.03, .86, .73), (-.04, 1.0, 0)),
    "Leg_BL_01": ("Hips", (-.26, .32, .45), (-.35, .46, .50)), "Leg_BL_02": ("Leg_BL_01", (-.35, .46, .50), (-.55, .72, .69)), "Leg_BL_03": ("Leg_BL_02", (-.55, .72, .69), (-.74, .87, 0)),
    "Arm_L_01": ("Hips", (.34, .27, .44), (.54, .42, .52)), "Arm_L_02": ("Arm_L_01", (.54, .42, .52), (.65, .37, .47)), "Arm_L_03": ("Arm_L_02", (.65, .37, .47), (.80, .26, .38)), "Arm_L_04": ("Arm_L_03", (.775, .275, .425), (.92, .19, .36)),
})
for n, p, a, b in ((1, "Hips", (.32, -.29, .44), (.56, -.56, .54)), (2, "Arm_R_01", (.56, -.56, .54), (.72, -.52, .50)), (3, "Arm_R_02", (.72, -.52, .50), (1.02, -.33, .43)), (4, "Arm_R_03", (1.00, -.36, .52), (1.29, -.20, .44))): BONES[f"Arm_R_{n:02d}"] = (p, V(a), V(b))
B = Body(.0036 if STEP != "clay" else .006); L = dict(sym=True); SP = ["Spine_01"]; HP = ["Hips"]
# 등딱지: 앞이 넓고 처마처럼 내민 방패. 가운데와 아가미 자리가 부풀고, 왼쪽 뒤는 결정이 뚫고 나와 솟았다
B.tube([(-.44, 0, .585), (-.30, 0, .625), (-.08, 0, .655), (.16, 0, .665), (.34, 0, .645), (.47, 0, .605)], [(.20, .060), (.36, .105), (.475, .135), (.525, .140), (.47, .105), (.30, .045)], .02, bones=SP, tag="shell")
B.ball((.20, 0, .745), (.17, .20, .06), .05, bones=SP, tag="shell"); B.ball((.02, .28, .72), (.23, .16, .075), .05, (0, 0, 14), bones=SP, tag="shell", **L); B.ball((-.24, 0, .69), (.16, .18, .07), .05, bones=SP, tag="shell"); B.ball((.30, .24, .69), (.10, .12, .05), .04, bones=SP, tag="shell", **L)
B.tube([(.47, 0, .61), (.42, .22, .60), (.30, .43, .595), (.10, .53, .59), (-.14, .47, .57), (-.34, .32, .555), (-.45, .10, .55)], [.026, .028, .030, .030, .026, .024, .022], .025, bones=SP, tag="shell", **L)          # 두툼한 가장자리
B.tube([(-.42, 0, .47), (-.20, 0, .46), (.05, 0, .455), (.28, 0, .47), (.38, 0, .50)], [(.16, .07), (.31, .10), (.36, .11), (.29, .10), (.16, .07)], .03, bones=HP, tag="shell")                                      # 배판
for x in (-.28, -.15, -.02, .11, .24): B.cut_tube([(x, -.3, .36), (x + .02, 0, .335), (x, .3, .36)], [.012, .013, .012], .015, bones=HP, tag="shell")
MG = ((.47, .10, .05), (.425, .245, .062), (.355, .365, .078), (.250, .465, .092), (.115, .535, .080), (-.035, .535, .060), (-.18, .465, .048), (-.31, .355, .040))
for i, (x, y, l) in enumerate(MG):                                                       # 가운데서 가장자리 가시로 뻗는 모난 등성이. 사이는 조개처럼 팬다
    B.tube([(x * .42, y * .42, .775), (x * .72, y * .72, .735), (x * .95, y * .95, .640), (x * 1.06, y * 1.06, .600)], [(.018, .026), (.030, .040), (.036, .042), (.022, .024)], .016, bones=SP, tag="shell", **L)
    if i: u, v = (x + MG[i - 1][0]) / 2, (y + MG[i - 1][1]) / 2; B.cut_ball((u * 1.16, v * 1.16, .595), (.044, .044, .07), .030, bones=SP, tag="shell", **L)
B.tube([(.05, 0, .80), (.26, 0, .785), (.42, 0, .690), (.52, 0, .632)], [(.02, .02), (.045, .022), (.05, .022), (.025, .012)], .02, bones=SP, tag="shell")                                        # 얼굴을 가리는 처마
# 결정이 박힌 광석 덩이
for c, r, t in (((-.12, .20, .80), (.24, .20, .085), (10, 8, 20)), ((-.27, .06, .755), (.17, .17, .08), (0, 14, 0)), ((.06, .32, .765), (.15, .12, .065), (18, 0, 0)), ((-.05, -.10, .795), (.13, .12, .05), (-8, 0, 30)), ((.34, -.20, .715), (.07, .06, .03), (0, 0, 0))): B.ball(c, r, .02, t, bones=SP, tag="mineral")
# 얼굴 덩이와 옆으로 열리는 맷돌 턱
B.tube([(.30, 0, .535), (.42, 0, .535), (.50, 0, .53)], [(.17, .065), (.155, .062), (.115, .045)], .02, bones=["Head"], tag="shell"); B.cut_ball((.50, 0, .475), (.09, .075, .040), .015, bones=["Head"], tag="mouth")
B.tube([(.47, .02, .578), (.505, .07, .583), (.47, .125, .578)], [.012, .016, .012], .012, bones=["Head"], tag="shell", **L); B.cut_ball((.522, .058, .553), (.022, .021, .014), .008, bones=["Head"], tag="socket", **L); B.cut_ball((.492, .108, .553), (.016, .014, .011), .006, bones=["Head"], tag="socket", **L)
B.tube([(.42, .100, .50), (.48, .095, .475), (.545, .062, .455), (.590, .024, .445)], [(.030, .040), (.028, .050), (.024, .045), (.012, .026)], .01, bones=["Jaw_L"], tag="shell", **L); B.tube([(.43, .125, .53), (.50, .120, .53), (.57, .085, .515)], [.012, .013, .008], .008, bones=["Jaw_L"], tag="shell", **L)
for x, w, z, bn, t in ((-.475, .200, .500, "Tail_01", -16), (-.560, .170, .455, "Tail_02", -36), (-.615, .125, .385, "Tail_03", -60)):          # 겹친 꼬리판
    c_, s_ = math.cos(rad(t)), math.sin(rad(t)); at = lambda u, y, v: (x - u * c_ + v * s_, y, z + u * s_ + v * c_)
    B.tube([at(0, w * a, .035 * (1 - a * a)) for a in np.linspace(-1, 1, 7)], [(.030 + .032 * (1 - a * a), .011) for a in np.linspace(-1, 1, 7)], .01, up=(s_, 0, c_), bones=[bn], tag="shell"); B.tube([at(-.05, 0, .045), at(.05, 0, .052)], [.010, .016], .012, bones=[bn], tag="shell"); B.tube([(x + .10, 0, z + .055), (x + .05, 0, z + .025), (x, 0, z + .006)], [(w * .62, .030), (w * .60, .028), (w * .5, .020)], .012, bones=[{"Tail_01": "Hips", "Tail_02": "Tail_01", "Tail_03": "Tail_02"}[bn], bn], tag="joint")
def seg(a, b, r0, r1, bone, k=.010, up=(0, 0, 1), mid=1., sym=True, bow=(0, 0, 0)):
    """다리 마디 하나: 뿌리가 잘록하고 끝이 컵처럼 벌어진다. r = (옆, 위)."""
    a, b, w = V(a), V(b), V(bow); T = (.05, .16, .45, .78, .93, 1.0); Q = (.62, .92, mid, 1.0, 1.12, .92); B.tube([a.lerp(b, t) + w * math.sin(math.pi * t) for t in T], [((r0[0] * (1 - t) + r1[0] * t) * q, (r0[1] * (1 - t) + r1[1] * t) * q) for t, q in zip(T, Q)], k, up, bones=[bone], tag="limb", sym=sym)
def joint(p, r, bs, sym=True): B.ball(p, r, .006, bones=bs, tag="joint", sym=sym)
SPN = []
for n, c in LEG.items():
    a, k0, kn, tip = V(BONES[c[0]][1]), V(BONES[c[1]][1]), V(BONES[c[2]][1]), V(BONES[c[2]][2]); f = {"FL": 1.0, "ML": 1.08, "BL": .96}[n]
    joint(tuple(a), .055, ["Hips", c[0]]); seg(a, k0, (.058 * f, .060 * f), (.050 * f, .055 * f), c[0]); joint(tuple(k0), .040 * f, c[:2])
    seg(k0, kn, (.036 * f, .052 * f), (.034 * f, .058 * f), c[1], bow=(0, 0, .035), mid=1.25); joint(tuple(kn), .036 * f, c[1:3])
    ar = lambda t, u, v: tuple(k0.lerp(kn, t) + V((0, 0, .035 * math.sin(math.pi * t) + u)) + V((1, 0, 0)) * v); B.tube([ar(.12, .040 * f, 0), ar(.45, .064 * f, 0), ar(.80, .058 * f, 0), ar(1.0, .060 * f, 0)], [.006, .008, .009, .012], .012, bones=[c[1]], tag="limb", **L)          # 모난 마디: 위 등성이와 앞뒤 모서리
    for v in (1, -1): B.tube([ar(.15, -.012, .030 * f * v), ar(.5, -.008, .046 * f * v), ar(.92, .0, .036 * f * v)], [.005, .008, .009], .012, bones=[c[1]], tag="limb", **L)
    up = (kn - k0).normalized(); m = kn.lerp(tip, .42); out = V((0, 1, 0)) * .05 + (kn - k0) * V((1, 1, 0)) * .10                     # 정강마디: 굵은 앞 토막 → 옹이 → 휜 발톱
    B.tube([tuple(kn.lerp(tip, t) + out * q) for t, q in ((.02, .25), (.09, .75), (.24, 1.05), (.38, 1.0), (.44, .95))], [(.024 * f, .032 * f), (.034 * f, .046 * f), (.030 * f, .040 * f), (.029 * f, .038 * f), (.035 * f, .043 * f)], .008, up=tuple(up), bones=[c[2]], tag="limb", **L)
    B.tube([tuple(kn.lerp(tip, t) + out * q) for t, q in ((.43, .95), (.52, .95), (.70, .75), (.86, .40), (.96, .12))], [(.020 * f, .026 * f), (.024 * f, .031 * f), (.017 * f, .022 * f), (.011 * f, .014 * f), (.007, .008)], .006, up=tuple(up), bones=[c[2]], tag="limb", **L)
    for v in (1, -1): B.tube([tuple(kn.lerp(tip, t) + out * q + V((.028 * f * v * z, .016, 0))) for t, q, z in ((.05, .5, .7), (.22, 1.05, 1.), (.42, .95, 1.))], [.005, .008, .010], .010, bones=[c[2]], tag="limb", **L)
    SPN += [([tuple(kn.lerp(tip, .90) + out * .3), tuple(kn.lerp(tip, .96) + out * .10), tuple(tip)], .0095, c[2])]
    top = lambda t: k0.lerp(kn, t) + V((0, 0, .035 * math.sin(math.pi * t) + .052 * f)); d = (kn - k0).normalized()
    SPN += [([tuple(top(t) - V((0, 0, .012))), tuple(top(t) + V((0, 0, l * .6)) + d * l * .3), tuple(top(t) + V((0, 0, l)) + d * l * .8)], l * .34, c[1]) for t, l in ((.34, .022), (.52, .030), (.70, .026), (.90, .040))]
    SPN += [([tuple(kn.lerp(tip, t) + out * 1.0 + V((0, .012, 0))), tuple(kn.lerp(tip, t + .02) + out * 1.0 + V((0, .026 + l * .6, -.004))), tuple(kn.lerp(tip, t + .05) + out * 1.0 + V((0, .026 + l, -.02)))], l * .34, c[2]) for t, l in ((.15, .026), (.27, .022), (.43, .034), (.58, .018))]
# 큰 집게(오른쪽): 방패처럼 넓은 손바닥, 이 난 두 손가락
def arm(side, f, p, w, h):
    s = -1 if side == "R" else 1; bn = [f"Arm_{side}_{i:02d}" for i in range(1, 5)]; a, b, c, e = (V(BONES[x][1]) for x in bn[:3] + [bn[2]]); e = V(BONES[bn[2]][2]); d = (e - c).normalized(); kw = dict(sym=False)
    joint(tuple(a), .062 * f, ["Hips", bn[0]], False); seg(a, b, (.050 * f, .062 * f), (.060 * f, .078 * f), bn[0], sym=False, bow=(0, s * .02, .01), mid=.92); joint(tuple(b), .054 * f, bn[:2], False); seg(b, c, (.056 * f, .070 * f), (.062 * f, .080 * f), bn[1], sym=False, bow=(0, s * .02, .02), mid=1.02); joint(tuple(c), .052 * f, bn[1:3], False)
    for g0, g1, h0 in ((a, b, .066 * f), (b, c, .074 * f)):                               # 팔 마디 위 등성이와 옆 모서리
        for u, v, w_ in ((1., 0, .010), (.35, .80, .009), (.35, -.80, .009)): x_ = (g1 - g0).normalized().cross(V((0, 0, 1))); B.tube([tuple(g0.lerp(g1, t) + V((0, 0, h0 * u * z)) + x_ * h0 * v * z) for t, z in ((.18, .85), (.5, 1.02), (.95, 1.12))], [w_ * f, w_ * 1.5 * f, w_ * 1.7 * f], .014, bones=[bn[0] if g0 is a else bn[1]], tag="limb", **kw)
    q = lambda t, u, v=0.: tuple(c + d * p * t + V((0, 0, u)) + d.cross(V((0, 0, 1))) * v * -1)
    B.tube([q(.06, 0), q(.25, .0), q(.55, .0), q(.85, -.005), q(1.02, -.025)], [(w * .50, h * .52), (w * .92, h * .90), (w * 1.02, h * 1.06), (w * .85, h * .96), (w * .60, h * .66)], .012, bones=[bn[2]], tag="limb", **kw)
    B.tube([q(.85, -h * .45), q(1.15, -h * .62), q(1.50, -h * .56), q(1.80, -h * .30), q(1.93, -h * .10)], [(w * .62, h * .42), (w * .52, h * .34), (w * .40, h * .26), (w * .26, h * .17), (w * .10, h * .07)], .02, bones=[bn[2]], tag="limb", **kw)                # 고정된 손가락
    B.tube([q(.86, h * .50), q(1.02, h * .74), q(1.35, h * .78), q(1.68, h * .46), q(1.90, h * .08)], [(w * .40, h * .26), (w * .52, h * .34), (w * .44, h * .29), (w * .28, h * .19), (w * .10, h * .07)], .004, bones=[bn[3]], tag="limb", **kw); B.ball(q(.90, h * .42), h * .30, .006, bones=bn[2:4], tag="joint", **kw)
    for u0, u1, v in ((.55, .95, .1), (.18, .42, .95), (-.28, -.12, .98), (-.62, -.62, .55)): B.tube([q(.10, h * u0, w * v * .7), q(.32, h * (u0 + u1) * .52, w * v * 1.02), q(.62, h * u1, w * v * 1.06), q(.95, h * u1 * .8, w * v * .80)], [w * .10, w * .17, w * .19, w * .13], w * .22, bones=[bn[2]], tag="limb", **kw)          # 바깥 면의 모난 등성이
    for t, u in ((1.0, -.52), (1.3, -.60), (1.6, -.46)): B.ball(q(t, h * u, w * .42), h * .10, h * .08, bones=[bn[2]], tag="limb", **kw)
    for i in range(6): t = 1.10 + .12 * i; z0, z1 = np.interp(t, [.85, 1.15, 1.5, 1.8], [-.05, -.29, -.31, -.14]) * h, np.interp(t, [1.02, 1.35, 1.68, 1.9], [.40, .49, .27, .0]) * h; r = h * (.13, .17, .11, .14, .09, .07)[i]; B.ball(q(t, z0), (r, r * .9, r), .008, bones=[bn[2]], tag="limb", **kw); B.ball(q(t + .05, z1), (r * .9, r * .8, r * .9), .008, bones=[bn[3]], tag="limb", **kw)
    return q, bn
QR, BR_ = arm("R", 1.12, .36, .088, .175); QL, BL_ = arm("L", .62, .19, .038, .055)
HI = B.mesh()
CR = ((-.12, .20, .80, .46, .068, 0, 0, "both"), (-.02, .28, .80, .37, .054, .32, .24, "stone"), (-.25, .22, .78, .46, .062, -.45, .22, "stone"), (-.20, .08, .80, .33, .048, -.16, -.32, "both"), (-.05, .12, .82, .28, .036, .28, -.28, "stone"), (-.33, .10, .76, .36, .050, -.95, -.15, "both"), (.07, .35, .78, .29, .044, .50, .50, "both"), (-.14, .35, .77, .40, .054, -.10, .90, "both"), (-.28, .32, .73, .33, .044, -.75, .85, "stone"),
    (-.09, .24, .82, .22, .024, .1, .35, "glow"), (-.15, .13, .82, .23, .024, -.2, -.05, "glow"), (.02, .19, .81, .17, .023, .5, .0, "stone"), (-.04, -.08, .82, .17, .026, .2, -.55, "both"), (-.10, -.13, .80, .12, .020, .0, -.7, "stone"), (.03, -.13, .80, .10, .017, .55, -.7, "glow"), (.14, .40, .74, .17, .027, .8, .7, "stone"), (-.38, .02, .73, .22, .032, -1.1, -.5, "stone"), (.0, .43, .74, .22, .032, .1, 1.1, "stone"), (.34, -.20, .72, .09, .015, .4, -.5, "both"), (.31, -.17, .72, .07, .013, -.1, -.1, "stone"))
def cones(R, size, seed, lo, hi, keep):
    """흩어진 원뿔 돌기: (끝 1 → 밑동 0, 반지름 m)."""
    Q = R.P / size; I = np.floor(Q).astype(np.int32); best = np.zeros(len(Q), F32); rr = best.copy()
    for i in range(27):
        c = I + np.array([i % 3 - 1, i // 3 % 3 - 1, i // 9 - 1], np.int32); h = K._hash(c, seed); j = np.stack([K._r(h), K._r(h >> np.uint32(8)), K._r(h >> np.uint32(16))], 1); q = K._r(h >> np.uint32(5)); rad_ = lo + (hi - lo) * np.clip((q - keep) / (1 - keep), 0, 1) ** 2.2
        p = np.clip(1 - np.linalg.norm((c + .5 + (j - .5) * .85 - Q) * size, axis=1) / rad_, 0, 1) * (q > keep); m = p > best; best = np.where(m, p, best); rr = np.where(m, rad_, rr)
    return best.astype(F32), rr.astype(F32)
def fields(R):
    """껍질 구역: 마디 끝까지 거리, 등딱지 골, 깨진 자리, 광석이 뚫고 나온 자리."""
    if hasattr(R, "f"): return R.f
    x, y, z = R.P.T; w = R.w; n = len(x); nr = B.near(R.P)[1]; best = np.full(n, 9., F32); K_ = [k for k in nr if len(k[0]) == 1 and k[0][0][:3] in ("Leg", "Arm")]; who = np.full(n, -1)
    for i, k in enumerate(K_): m = nr[k] < best; best = np.where(m, nr[k], best); who[m] = i
    lip, grv, tip, dor, along = (np.zeros(n, F32) for _ in range(5)); limb = sm(.35, .75, w["limb"])
    for i, k in enumerate(K_):
        b = k[0][0]; m = who == i; a, c = arr(BONES[b][1]), arr(BONES[b][2]); D = c - a; L_ = np.linalg.norm(D); s = (R.P[m] - a) @ (D / L_); wob = .004 * R.fbm(.05, 2, 71)[m]; e = L_ - s + wob; al = s
        if b[:3] == "Arm" and b[-1] in "34":
            q = QR if "_R_" in b else QL; o = arr(q(0, 0)); d = arr(q(1, 0)) - o; p = np.linalg.norm(d); s = (R.P[m] - o) @ d / p ** 2; al = s * p; tip[m] = sm(1.02, 1.62, s + .10 * R.fbm(.06, 3, 72)[m]); e0 = s * p + wob
            if b[-1] == "3": lip[m] = np.exp(-((e0 - .045 * p / .36) / .010) ** 2); grv[m] = np.exp(-((e0 - .075 * p / .36) / .006) ** 2)
        elif b[-1] == "3": tip[m] = sm(.50, .92, s / L_ + .06 * R.fbm(.05, 2, 73)[m]); e = s + wob - .43 * L_; lip[m] = np.exp(-(e / .008) ** 2); grv[m] = np.exp(-((e + .019) / .006) ** 2)
        else: lip[m] = np.exp(-((e - .010) / .009) ** 2); grv[m] = np.exp(-((e - .029) / .006) ** 2)
        along[m] = al
    lip, grv = lip * limb, grv * limb; rim = np.sqrt((x / .47) ** 2 + (y / .54) ** 2) + .02 * R.fbm(.12, 2, 9); zr = np.interp(x, [-.45, -.14, .30, .47], [.550, .570, .595, .610]); sh = sm(.35, .75, w["shell"]) * (z > .50); top = sh * sm(-.05, .45, R.N[:, 2])
    ln = lambda *p: R.line([(a, b, np.interp(np.hypot(a / .47, b / .54), [0, .5, .8, 1], [.80, .765, .70, .62])) for a, b in p], .013, True); g = np.maximum.reduce([ln((.40, .04), (.29, .10), (.17, .19), (.02, .15), (-.02, .0)), ln((.17, .19), (.12, .32), (.17, .46)), ln((.02, .15), (-.13, .13), (-.30, .17)), ln((-.02, .28), (-.10, .40), (-.09, .50))]) * sm(.45, .6, z + .1 * top)
    seam = sh * sm(.86, .94, rim) * np.exp(-((z - zr + .020) / .0065) ** 2); er = sh * sm(.88, .98, rim) * np.exp(-((z - zr - .004) / .020) ** 2)
    near = np.zeros(n, F32)
    for a, b, c, l, r in [q[:5] for q in CR] : near = np.maximum(near, np.exp(-(np.linalg.norm((R.P - arr((a, b, c - .02))) * arr((1, 1, .7)), axis=1) / (r * 1.32 + .038)) ** 2))
    on = sm(.42, .60, np.maximum(near * 1.15, sm(.3, .8, w["mineral"])) + .22 * R.fbm(.06, 3, 74)) * (w["limb"] < .4); br = np.exp(-((on - .30) / .22) ** 2) * (on > .01) * (sh + w["mineral"] > .3)      # 광석과 껍질이 만나는 들린 가장자리
    ce, cr = R.cells(.040, 41, jit=.95); ce2, cr2 = R.cells(.018, 43, jit=.95); c = .55 * R.fbm(.11, 2, 41) + .75 * (cr - .5) + .40 * (cr2 - .5); big_ = np.clip(R.at((.98, -.36, .45), .30, False) * 1.4, 0, 1) * w["limb"]; hg = sm(.15, .55, R.fbm(.13, 2, 42)); ch = np.clip(np.maximum.reduce([er * sm(.10, .62, c), .6 * big_ * sm(.80, 1.05, c) * (tip < .15), .6 * top * sm(.66, 1., c), .9 * br * sm(-.2, .4, c)]), 0, 1) * (grv < .4)
    back = np.clip(top + limb * sm(-.2, .6, R.N[:, 2]) + .8 * big_ * sm(-.45, .5, R.N[:, 2]), 0, 1); p1, q1 = cones(R, .056, 5, .012, .028, .12); p2, q2 = cones(R, .028, 6, .006, .012, .10); calm = (1 - on) * (1 - np.clip(1.5 * np.maximum(g, np.maximum(lip, grv)), 0, 1)) * (tip < .45) * (1 - ch)
    calm = calm * (1 - w["socket"]) * ((x < .40) | (w["limb"] > .5)); dens = .55 + .45 * sm(-.35, .25, R.fbm(.15, 2, 6)); t1 = back * calm * p1 * (1 - .35 * (w["limb"] > .5)); t2 = back * calm * p2 * dens; gw = np.where(limb > .5, along / .017, rim * 27) + 2.2 * R.fbm(.09, 3, 77)
    bite = np.zeros(n, F32)
    for q, h in ((QR, .175), (QL, .055)):
        for i in range(6):
            t = 1.10 + .12 * i; z0, z1 = np.interp(t, [.85, 1.15, 1.5, 1.8], [-.05, -.29, -.31, -.14]) * h, np.interp(t, [1.02, 1.35, 1.68, 1.9], [.40, .49, .27, .0]) * h; k = h * (.13, .17, .11, .14, .09, .07)[i]
            for c_ in (q(t, z0 + k * .7), q(t + .05, z1 - k * .7)): bite = np.maximum(bite, np.exp(-(np.linalg.norm(R.P - arr(c_), axis=1) / (k * 1.05)) ** 2))
    bite = bite * limb; ea, ra = R.cells(.021, 81, jit=.95); eb, rb_ = R.cells(.010, 82, jit=.95); nick = sm(.12, .45, bite) * (.0036 * sm(.45, .60, ra) * sm(.0, .45, ea) * (.5 + ra) + .0007 * rb_ * sm(0, .4, eb))
    R.f = dict(bite=bite, nick=nick, lip=np.clip(lip + .75 * er * (ch < .1), 0, 1), grv=np.clip(grv + .9 * g * (1 - on) + seam, 0, 1), tipd=tip * limb, chip=ch, tub=np.clip(np.maximum(t1, t2 * .8), 0, 1), grow=gw, on=on, br=br, t1=t1 ** .85 * q1 * .62, t2=t2 ** .85 * q2 * .55, g=g, seam=seam, j=grv, l=lip); return R.f
def relief(R):
    w = R.w; f = fields(R); hard = w["shell"] + w["limb"]; d = hard * (.0030 * R.fbm(.09, 4, 1) + .0010 * R.fbm(.018, 3, 2))
    d = d + f["t1"] + f["t2"] + .0040 * f["l"] - .0055 * f["j"] - .0085 * f["g"] * (1 - f["on"]) - .0075 * f["seam"] - f["nick"] + .0060 * f["br"] - .0095 * np.floor(f["chip"] * 4 + .15 * R.fbm(.012, 2, 75)).clip(0, 4) / 4
    d = d + w["joint"] * .0028 * R.fiber(.012, 5, 2, 11, True); e, r = R.cells(.050, 12, jit=.9); e2, r2 = R.cells(.021, 13, jit=.9); d = d + f["on"] * (.026 * (r - .45) + .012 * (r2 - .5) - .003)
    return np.clip(d - .008 * scar(R) * hard, -.014, .018) * (1 - .8 * w["socket"])
def scar(R): return np.clip(R.line([(.30, -.34, .74), (.18, -.42, .73), (.04, -.44, .71)], .008) + R.line([(.84, -.52, .56), (.93, -.47, .50), (1.0, -.43, .40)], .008) + R.line([(.88, -.50, .60), (.98, -.45, .53)], .006), 0, 1)
def masks(R):
    x, y, z = R.P.T; w = R.w; f = fields(R); hard = w["shell"] + w["limb"]; sc = scar(R)
    pig = np.clip(sm(-.75, .75, R.N[:, 2]) * .95 + .10 * sm(.45, .8, z) - .25 * w["limb"] * sm(.45, .1, z), 0, 1)
    return dict(pig=pig, lip=np.clip(f["lip"] + .5 * sc, 0, 1), grv=np.clip(f["grv"] + .55 * sc, 0, 1), tub=f["tub"], chip=f["chip"], tipd=f["tipd"], grow=f["grow"], bite=np.clip(f["bite"] - 130 * f["nick"], 0, 1), ore=f["on"], jn=w["joint"], wet=np.clip(w["mouth"] + w["socket"], 0, 1))
if STEP != "clay": sculpt(HI, B, relief, masks)

# ---------- 단단한 조각 ----------
for p, r, bn in SPN: horn(p, [r, r * .62, r * .12], bn, "nail" if r == .0095 else "horn", 5, 1 if r > .0096 or r < .0094 else 2, .9, sym=True)
for x, y, l in MG[1:]:                                                                   # 등딱지 가장자리 가시
    d = V((x * 1.1 + .05, y, 0)).normalized(); c = V((x * 1.04, y * 1.04, .600)); horn([tuple(c), tuple(c + d * (.03 + l * .7) + V((0, 0, .002))), tuple(c + d * (.03 + l * 1.5) + V((.022, 0, .018)))], [.026, .019, .002], "Spine_01", "horn", 7, 2, 1., sym=True)
for t, u, l in ((.30, .175, .030), (.48, .195, .038), (.66, .185, .032)): horn([QR(t, u - .02), QR(t - .02, u + l * .5), QR(t - .08, u + l)], [.016, .011, .002], "Arm_R_03", "horn", 7, 2, 1.)
for q, bn, h_ in ((QR, "Arm_R", .165), (QL, "Arm_L", .055)): horn([q(1.84, -h_ * .24), q(1.95, -h_ * .06), q(1.99, h_ * .12)], [h_ * .12, h_ * .085, .001], bn + "_03", "nail", 7, 2, 1.); horn([q(1.82, h_ * .22), q(1.93, h_ * .02), q(1.96, -h_ * .16)], [h_ * .12, h_ * .085, .001], bn + "_04", "nail", 7, 2, 1.)
eye((.507, .055, .553), .0150, (1, .55, .05), "Head", True, 14); eye((.480, .101, .553), .0105, (.7, 1, .05), "Head", True, 12)
for i in range(4): x = .487 + .026 * i; y = np.interp(x, [.48, .545, .59], [.066, .038, .012]); horn([(x, y + .012, .462), (x, y - .002, .462), (x, y - .012, .458)], [.013, .011, .004], "Jaw_L", "tooth", 7, 2, 1.1, sym=True, tip=.3)                                                                    # 돌을 가는 어금니
for y, z, dx in ((.05, .590, .10), (.028, .575, .07)): horn([(.50, y * .5, .535), (.55, y * .8, z - .03), (.56 + dx * .6, y * 1.5, z - .02), (.56 + dx, y * 2.6, z - .05)], [.006, .004, .003, .001], "Head", "horn", 5, 3, 1., sym=True)                                                                # 더듬이
g = random.Random(11); LEAN = V((-.42, .42, 1))
for i, (x, y, z, l, r, a, b, k) in enumerate(CR): crystal((x, y, z - .02), LEAN + V((a, b, 0)) * 1.25, l * 1.04, r * 1.32, 40 + i, k)
for i in range(46):                                                                      # 결정 뿌리 둘레의 잔 결정
    a = g.random() * 6.28; q = .10 + .17 * g.random(); x, y = -.12 + q * math.cos(a) * 1.1, .18 + q * math.sin(a); h = HI.closest_point_on_mesh(V((x, y, .9))); p, nn = h[1], h[2]; crystal(p, nn + V((g.uniform(-.6, .4), g.uniform(-.4, .6), .3)), g.uniform(.03, .075), g.uniform(.007, .015), 100 + i, "glow" if i % 5 == 0 else "stone")
for i in range(9): t = .35 + .06 * i; crystal(QR(t, .12 - .02 * (i % 3), .075), V((-.2, -.7, .6 + .3 * (i % 2))), .035 + .02 * (i % 3), .010, 160 + i, "glow" if i % 3 == 0 else "stone", "Arm_R_03")            # 큰 집게 어깨에도 조금
DUST = ((164, 126, 88), .42)
layers("body", [layer("crab"), layer("ore", "ore"), layer("flesh", "jn", base=(122, 78, 58), alt=(74, 42, 34), rough=.36), layer("flesh", "wet")], DUST, (.0, .16), cavity=.6, edge=.12)
layers("horn", [layer("horn", base=(118, 86, 58), tip=(30, 25, 26), rough=.38)], DUST, (.0, .06)); layers("nail", [layer("horn", base=(62, 50, 48), tip=(24, 20, 22), rough=.32)]); layers("mineral", [layer("mineral")], cavity=.15, edge=.0); layers("tooth", [layer("tooth", base=(150, 136, 116), root=(66, 48, 36))]); layers("eye", [layer("eye", iris=(52, 44, 40), white=(20, 17, 16), slit=2.)])
HEAD = ((.50, 0, .55), .34); EX = [("claw", (1.0, -.36, .46), (.6, -1, .3), .42), ("crystal", (-.1, .15, .95), (.4, -1, .5), .45), ("foot", (.45, -.80, .35), (1, -.8, .3), .45)]
VW = ("front", "side", "rear")
if STEP != "clay": bpy.ops.wm.save_as_mainfile(filepath=f"{OUT_}/wild_crystalback_hi.blend", compress=True)          # 단계마다 남긴다
if STEP in ("clay", "hi", "all"): look([HI] + PARTS, VW, HEAD, EX if STEP != "clay" else (), STEP == "clay", 40, "clay" if STEP == "clay" else "hi"); STEP in ("clay", "hi") and sys.exit()
finish(HI, B, 18000, SIZE, [((.50, 0, .53), .14, .4)], (), {"Head": 1.5, "Jaw": 1.5, "Arm_R": 1.2}, extrude=.013)
bpy.data.orphans_purge(do_recursive=True); look([bpy.data.objects["Mesh"]], VW, HEAD, EX, samples=48, tag="low", mats=False)
animate()
