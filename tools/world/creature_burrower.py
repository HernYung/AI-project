"""모래잠복충(wild_burrower): 땅속에서 튀어나오는 긴 몸. 길이 5m, 굵기 0.8m. 세 갈래 입, 삽 같은 앞다리와 파는 다리 다섯 쌍, 꼬리 위로 솟은 숨관.
사용: bash gb.sh creature_burrower.py 출력폴더 단계(clay | hi | full | anim) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from creature_soft import *; import creature_uvfix
a_, OUT_, STEP, SIZE = args(); N_ = "wild_burrower"
CH = [f"Tail_{i:02d}" for i in range(5, 0, -1)] + ["Hips"] + [f"Spine_{i:02d}" for i in range(1, 5)] + ["Neck_01", "Head"]                                      # 꼬리 끝 → 머리
XJ = [-2.33, -1.93, -1.56, -1.19, -.82, -.45, -.06, .30, .65, 1.00, 1.33, 1.62, 1.95]; ZJ = [.10, .17, .23, .28, .32, .345, .36, .37, .375, .38, .39, .40, .40]
LG = [("Arm", 1.14, 1.), ("Leg_F", .58, .84), ("Leg_M", .06, .92), ("Dig1", -.48, .86), ("Leg_B", -1.00, .74), ("Dig2", -1.48, .58)]; OPEN = 24.
nm = lambda b, s="L": f"{b}{s}" if b.endswith(("_F", "_M", "_B")) else f"{b}_{s}"
LEGN = [(nm(b, s), s) for b, *_ in LG for s in "LR"]
PHI = dict(Jaw_01=90., Jaw_L=-30., Jaw_R=210.)

# ---------- 동작: 몸을 마디마다의 세계 각도(끄덕임 p, 돌리기 y, 기울기 r)와 엉덩이 자리 h로 적는다 ----------
#ANIM
def animate():
    load(N_, OUT_); split_membrane(); rig(); g = [[f"{n}_{i:02d}" for i in range(1, 4 if b == "Arm" else 3)] for b, *_ in LG for n in (nm(b),)]
    for (b, *_), c in zip(LG, g): add_leg(nm(b), c); add_leg(nm(b, "R"), [flip(x) for x in c])
    mark("Head", "Head", (1.90, 0, .40)); mark("Mouth", "Head", (2.15, 0, .40)); mark("Chest", "Spine_01", (.1, 0, .37)); mark("Fire", "Head", (2.2, 0, .40)); mark("Siphon", "Siph_03", (-1.98, 0, 1.12))
    [mark(f"Foot_{nm(b, s)}", (f"{nm(b, s)}_0{3 if b == 'Arm' else 2}"), (x + .1, .8 * (1 if s == "L" else -1), 0)) for b, x, _ in LG[:3] for s in "LR"]
    FR = {"Frill_01": (0, 1), "Frill_02_L": (.8, .6), "Frill_02_R": (-.8, .6), "Frill_03_L": (.97, -.2), "Frill_03_R": (-.97, -.2)}
    RST = dict(Jaw_01=9., Jaw_L=27., Jaw_R=27.)                                          # 쉴 때 벌어진 각도: 아랫갈래 둘이 옆으로 늘어진다
    def jaw(o, a=(1, 1, 1), g=1.):                                                             # o = 다문 데서 벌어진 각도
        R = {}
        for (n, f), k in zip(PHI.items(), a): e = V((0, math.cos(rad(f)), math.sin(rad(f)))); R[n] = rq(turn(V((1, 0, 0)).cross(e), (max(0, o * k) ** 4 + (RST[n] * g) ** 4) ** .25 - OPEN))
        return R
    def frill(o, j=0., t=0.):                                                            # 삽 깃: 0 = 몸에 붙음, 1 = 활짝
        return {n: rq(turn(V((1, 0, 0)).cross(V((0, *e))), -(50 * o + j * math.sin(t * 40 + i * 2)))) for i, (n, e) in enumerate(FR.items())}
    def conv(v, t):
        p, y, r = v["p"], v.get("y", np.zeros(12)), v.get("r", np.zeros(12)); W = [Rq((p[i], y[i], r[i])) for i in range(12)]; q = {"Hips@": tuple(v["h"]), "Hips": (p[5], y[5], r[5])}
        for i in range(6, 12): q[CH[i]] = rq(W[i - 1].transposed() @ W[i])
        for i in range(4, -1, -1): q[CH[i]] = rq(W[i + 1].transposed() @ W[i])
        q.update(jaw(float(v["j"][0]), v.get("ja", (1, 1, 1)), float(np.clip(v.get("jr", (1,))[0], 0, 1)))); q.update(frill(float(v["f"][0]), float(v.get("fj", (0,))[0]), t)); s = v.get("s", (0, 0))
        for i in (1, 2, 3): q[f"Siph_0{i}"] = (s[0] * (.6 + .4 * i) + 2.5 * math.sin(t * 3.491 - i * .8), s[1] * (.6 + .4 * i) + 3 * math.sin(t * 1.7453 - i * .9), 0)
        for n, _ in LEGN: q[n] = tuple(v.get(n, (0,) * 6))
        return q
    Z = np.zeros(12); IDLE = np.array([0, 0, 0, 0, 0, 2, 13, 34, 52, 50, 20, -12.]); hang = lambda b: dict(Arm=(-.10, -.10, -.02), Leg_F=(-.05, -.06, .02)).get(b, (0, 0, 0))
    def legs(lo, off=None, paddle=0., t=0.):
        """lo = {다리: 늘어짐}. 공중에 뜬 앞다리는 가슴에 모인다."""
        R = {}
        for i, (n, s) in enumerate(LEGN):
            b = LG[i // 2][0]; l = lo.get(b, 0) if isinstance(lo, dict) else lo; h = np.array(hang(b)) * l; h[1] *= 1 if s == "L" else -1; o = np.array((off or {}).get(n, (off or {}).get(b, (0, 0, 0))), float); a = t * 14 - i // 2 * .9 + (math.pi if s == "R" else 0); h = h + o + paddle * np.array((.14 * math.cos(a), 0, .10 * math.sin(a))); R[n] = (*h, 0, 14 * paddle * math.sin(a), l)
        return R
    w = lambda *a: np.array(a, float); A = dict; F8 = lambda *a: np.concatenate([np.zeros(12 - len(a)), a])
    UP = {"Arm": 1, "Leg_F": 1, "Leg_M": .25}; BD = dict(p=IDLE, y=Z, r=Z, h=(0, 0, 0), j=0, ja=(1, 1, 1), jr=1, f=.12, fj=0, s=(0, 0)); ID = {**BD, **legs(UP)}
    keyed("Idle", 3.6, [(0, ID), (.8, A(p=IDLE + F8(1, 2, 2, 1, 2, 3, 4), y=F8(2, 4, 7, 11, 17, 24), j=5, f=.18)), (1.0, A(ja=(1, 1, 1), **legs(UP))), (1.15, A(y=F8(2, 5, 9, 13, 20, 27), j=11, ja=(1.2, .9, 1), f=.26, **legs(UP, {"Arm_L": (.05, 0, .04)}))), (1.35, A(j=3, ja=(1, 1, 1))),
        (1.9, A(p=IDLE + F8(-2, -2, 0, 1, 1, -3), y=Z, f=.12, **legs(UP, {"Arm_R": (.04, 0, .05)}))), (2.6, A(p=IDLE + F8(1, 1, 0, -3, -8, -13, -17), y=F8(-2, -4, -7, -10, -14, -19), j=8, ja=(.8, 1.3, 1))), (2.8, A(j=2))], conv, True)
    def crawl(amp, lift, k, nod, jw, fr, T):
        def f(p):                                                                        # 물결이 머리에서 꼬리로 흐른다
            i = np.arange(12); ph = 2 * math.pi * (p + k * i / 12); y = amp * (.45 + .55 * np.abs(i - 6) / 6) * np.cos(ph); pt = F8(0, 2, 10, 24, 34, -6) * lift + nod * np.sin(2 * ph + .6) * np.clip((i - 5) / 6, 0, 1); r = -.35 * amp * np.sin(ph)
            q = {a: b for a, b in conv(dict(p=pt, y=y, r=r, h=(0, .0035 * amp * math.sin(2 * math.pi * (p + k * .42)), .012), j=(jw + 3 * math.sin(4 * math.pi * p),), f=(fr,), jr=(.6,), s=(-8 * lift, 0)), 0).items() if not a.startswith(("Arm", "Leg", "Dig"))}
            for n in (1, 2, 3): q[f"Siph_0{n}"] = (-7 + 4 * math.sin(4 * math.pi * p - n), 5 * math.sin(2 * math.pi * p - n), 0)
            return q
        return f
    ph = {n: (.19 * (i // 2) + (.5 if s == "R" else 0)) % 1 for i, (n, s) in enumerate(LEGN)}
    gait("Walk", .9, .95, ph, .58, .13, crawl(9, 1, .85, 1.5, 3, .05, .9), 0, 0, {n: .02 for n in ph}, {n: (-.14 if n[:3] == "Arm" else -.04) * (1 if s == "L" else -1) for n, s in LEGN})
    gait("Run", .467, 3.1, ph, .33, .17, crawl(15, .8, .95, 3, 9, 0, .467), 0, 0, {n: .02 for n in ph}, {n: (-.14 if n[:3] == "Arm" else -.05) * (1 if s == "L" else -1) for n, s in LEGN})
    SW = lambda x, z: {"Arm": (x, 0, z), "Leg_F": (x * .6, 0, z * .6)}; GR = {"Arm": 0, "Leg_F": 0, "Leg_M": 0}
    keyed("Attack1", 1.3, [(0, ID), (.36, A(p=F8(3, 8, 32, 62, 82, 78, 30, -16), y=F8(2, 4, 6, 6, 4, 0, -4), h=(-.22, 0, .03), j=14, f=.55, s=(-10, 0), **legs(UP, SW(-.10, .08)))), (.44, A(p=F8(3, 8, 33, 64, 84, 74, 20, -18), j=26)),    # 움츠렸다가 앞으로 내리꽂아 문다
        (.567, A(p=F8(2, 10, 18, 14, 4, -8, -14), y=Z, h=(.26, 0, 0), j=72, f=.2, s=(14, 0), **legs(UP, SW(.22, .05)))), (.62, A(p=F8(1, 7, 13, 8, -2, -12, -14), h=(.32, 0, 0), j=62, jr=1)), (.667, A(j=0, jr=0, p=F8(1, 7, 12, 7, -3, -13, -12))), (.78, A(p=F8(1, 8, 15, 12, 4, -6, -10), y=F8(1, 3, 6, 11, 18, 24), r=F8(3, 6, 9, 14, 20), h=(.30, 0, 0))), (.90, A(y=-F8(1, 3, 6, 10, 15, 19), r=-F8(3, 5, 8, 12, 16), h=(.24, 0, 0), j=4, jr=0)), (1.3, ID)], conv, hit=.64)
    HIGH = F8(5, 16, 46, 74, 86, 84, 62, 22)
    keyed("Attack2", 1.7, [(0, ID), (.42, A(p=HIGH * .85, h=(-.18, 0, .06), j=10, f=.7, **legs(UP, SW(.10, .16)))), (.66, A(p=HIGH, y=F8(-2, -3, -4, -5, -5, -3), h=(-.22, 0, .08), j=34, f=1, s=(-14, 0), **legs(UP, SW(.28, .30)))), (.76, A(p=HIGH + F8(1, 1, 2, 2, 0, -8, -20), j=30)),               # 높이 섰다가 삽 앞다리로 내리찍는다
        (.85, {n: v for n, v in legs({"Arm": .65}, SW(.20, .15)).items() if n[:3] == "Arm"}), (.933, A(p=F8(4.5, 3.2, -4.4, -10.4, -7.1, 2), y=Z, h=(.06, 0, .045), j=16, jr=.3, f=.1, s=(18, 0), **legs(GR, {"Arm": (.12, 0, 0)}))), (1.0, A(p=F8(5.5, 6.2, .6, -5.4, -1.1, 8), h=(.06, 0, .015), s=(-8, 0))), (1.12, A(p=F8(4.5, 4.2, -1.4, -6.4, -5.1, 0), h=(.05, 0, .015), s=(0, 0), j=6, **legs(GR, {"Arm": (.05, 0, 0)}))), (1.7, ID)], conv, hit=.933)
    keyed("Hit", .7, [(0, ID), (.09, A(p=IDLE + F8(1, 4, 10, 18, 26, 32, 38), y=-F8(3, 7, 12, 17, 24, 30), r=F8(2, 4, 7, 10, 14, 18), h=(-.09, -.04, 0), j=34, ja=(1.3, .7, 1), f=.75, s=(16, 10), **legs(UP, SW(.10, .12)))), (.22, A(p=IDLE + F8(2, 2, 2, -4, -14, -22), y=F8(-3, -5, -6, -5, -2, 4), r=Z, h=(-.11, -.04, 0), j=14, s=(-10, -6))), (.42, A(p=IDLE + F8(-1, -3, -4, 0, 5), y=F8(1, 3, 4, 5, 5), j=6, f=.4)), (.7, ID)], conv)
    D = w(2.5, 2.7, 3, 5.3, 9.7, 7.3, 10.8, 9, 14, -18, -23.8, -16.9); low0 = K.lowest; K.lowest = lambda: low0() + .06; TK = {"Arm_R": (.546, .451, .107), "Leg_FR": (-.155, .106, .241), "Leg_MR": (-.143, .272, .242), "Dig1_R": (-.116, .166, .25), "Leg_BR": (-.091, .149, .194), "Dig2_R": (-.079, .082, .127)}      # 깔린 쪽 다리는 몸에 접고 앞발은 머리 옆으로 뻗는다
    keyed("Death", 2.6, [(0, ID), (.18, A(p=IDLE + F8(4, 12, 20, 26, 34, 46, 56), y=F8(3, 6, 10, 14, 20, 26), h=(-.08, 0, .04), j=60, ja=(1.1, .8, 1.1), f=1, s=(20, 0), **legs(UP, SW(.15, .2)))), (.55, A(p=F8(2, 8, 30, 58, 72, 64, 30, -6), y=-F8(2, 5, 12, 18, 20, 16, 8), r=-F8(4, 8, 12, 14, 16, 18), j=36, s=(-10, 14), **legs(UP, SW(-.05, .1)))),
        (.98, A(p=F8(2, 8, 14, 10, -4, -16, -22), y=w(6, 4, 0, -4, -4, -4, -9, -20, -30, -36, -38, -34), r=w(4, 6, 8, 10, 14, 18, 26, 36, 46, 52, 56, 58), h=(0, -.02, .02), j=42, f=.6, s=(10, 20), **legs({"Arm": 1, "Leg_F": 1, "Leg_M": .6, "Dig1": .3}, SW(.05, .05)))),
        (1.16, A(p=D, y=w(12, 8, 2, -5, -7, -6, -12, -24, -36, -44, -48, -46), r=w(8, 14, 22, 32, 42, 50, 60, 68, 74, 78, 80, 82), h=(0, -.05, .02), j=50, f=.25, s=(-6, 26), **legs(1, {**TK, "Arm_L": (.05, 0, .1)}))), (1.28, A(p=D + F8(1, 3, 5, 5, 3, 0), j=30)), (1.42, A(p=D, j=38, ja=(1, 1, .5), jr=.4)), (1.75, A(y=w(22, 14, 4, -5, -8, -7, -13, -25, -38, -48, -54, -54), j=30, ja=(1, 1, .15), jr=.25, s=(-4, 34), **legs(1, {**TK, "Arm_L": (-.12, -.10, -.02), "Leg_FL": (-.08, -.12, 0), "Leg_ML": (-.05, -.12, 0), "Dig1_L": (-.05, -.1, 0)}))), (2.6, A(p=D, j=34, r=w(8, 15, 24, 34, 45, 53, 63, 71, 77, 81, 83, 85), f=.12))], conv, settle=True); K.lowest = low0                                                # 어깨판은 모래에 6cm 박힌다. D와 TK는 구운 그물로 틈을 재며 찾은 값
    keyed("Roar", 2.3, [(0, ID), (.42, A(p=F8(2, 6, 18, 30, 34, 22, -6, -34), h=(-.12, 0, .03), j=4, f=0, **legs(UP, SW(-.08, 0)))), (.78, A(p=HIGH * .92 + F8(-6, -14, -12), h=(-.12, 0, .05), j=78, f=1.05, fj=0, s=(-12, 0), **legs(UP, SW(.20, .22)))), (.9, A(fj=5)), (1.5, A(p=HIGH * .92 + F8(1, 0, -9, -20, -20), j=70, fj=5, **legs(UP, SW(.24, .18)))), (1.7, A(fj=0, j=40, f=.8)), (2.3, ID)], conv,
        over=lambda t, p: {"Head": tuple(np.array(p["Head"]) + float(sm(.75, .9, t) * sm(1.7, 1.5, t)) * np.array((2.5 * math.sin(t * 45), 6 * math.sin(t * 17), 4 * math.sin(t * 31))))})
    # 땅속 길: 몸이 길을 따라 미끄러진다
    def ride(path, sh): J = [path.at(sh - (XJ[12] - x)) for x in XJ]; return np.array([pitchyaw(b - a)[0] for a, b in zip(J, J[1:])]), J[5] - np.array((XJ[5], 0, ZJ[5]))
    EP = Path([(-1.05, 0, -9), (-1.05, 0, -5), (-1.0, 0, -2), (-.92, 0, 0), (-.62, 0, 1.25), (.05, 0, 2.02), (.95, 0, 2.0), (1.75, 0, 1.35), (2.4, 0, .55), (3.2, 0, .38), (5, 0, .38)]); s_g = EP.near((-.92, 0, 0))
    HP = Path([(-6, 0, .36), (-2.6, 0, .36), (-1, 0, .36), (.0, 0, .40), (.75, 0, .95), (1.35, 0, 1.18), (1.95, 0, .72), (2.22, 0, -.3), (2.3, 0, -1.6), (2.3, 0, -5), (2.3, 0, -12)]); s_h = HP.near((2.18, 0, 0))
    def tunnel(path, s0):
        def f(v, t):                                                                     # k = 길에 매인 정도(1 = 길, 0 = 적은 자세)
            k = float(v["k"][0]); p, h = ride(path, s0 + float(v["sh"][0])); q = dict(v); q["p"] = p * k + v["p"] * (1 - k); q["h"] = h * k + np.array(v["h"]) * (1 - k); a = float(sm(0, .5, k)); L, M = legs(1, None, float(v["pd"][0]), t), legs(UP); q.update({n: tuple(np.array(L[n]) * a + np.array(M[n]) * (1 - a)) for n, _ in LEGN}); return conv(q, t)
        return f
    LOW_ = F8(2, 1, -5, -8, -6, -2)
    keyed("Emerge", 2.6, [(0, A(sh=-.95, k=1, pd=1, p=LOW_, h=(0, 0, 0), j=0, jr=0, f=0, r=Z + 40, s=(-55, 0))), (.16, A(sh=-.62, j=0, jr=0)), (.42, A(sh=2.1, j=74, jr=1, f=.4, r=Z + 8)), (.62, A(sh=2.75, j=80, f=1, k=1, r=Z)), (.80, A(sh=3.5, k=.94, j=60, p=LOW_, pd=.8, s=(-45, 0))), (1.12, A(sh=5.2, k=.05, j=22, f=.2, pd=.3)), (1.18, A(k=0, p=LOW_, h=(0, 0, .02), s=(20, 0))), (1.32, A(p=LOW_ + F8(2, 4, 5, 6, 8, 12), h=(0, 0, 0), j=30, pd=0, s=(-8, 0))), (1.5, A(p=LOW_ * .8, j=10)), (2.6, BD)], tunnel(EP, s_g), hit=.42, info=dict(hole=-.9))
    keyed("Hide", 2.4, [(0, {**BD, "sh": -.45, "k": 0, "pd": 0}), (.35, A(p=IDLE + F8(3, 10, 16, 14, 6, -8, -24), h=(-.10, 0, .02), k=0, sh=-.45, j=8, f=.4)), (.72, A(k=1, sh=.25, j=0, jr=0, f=0, pd=.6, r=Z)), (1.0, A(sh=.75, pd=1.1, r=Z + 10, f=.35)), (1.25, A(sh=1.5, f=0)), (2.05, A(sh=5.0, r=Z + 45, pd=1, s=(-20, 0))), (2.4, A(sh=7.2, s=(-60, 0), pd=.6, r=Z + 60))], tunnel(HP, s_h), info=dict(hole=2.2))
    film(None, 8, tag="film", view=(.25, -1, .22), at=(.3, 0, .9), zoom=1.15, w=460, h=280)
    if "film" in a_: return
    shots([("Idle", 0, (.1, 0, .55), (.06, -1, .06), 12), ("Idle", 0, (.6, 0, .6), (1, -.8, .2), 9), ("Walk", 6, (.1, 0, .5), (.06, -1, .06), 12), ("Attack1", 18, (1.0, 0, .7), (1, -.9, .15), 8), ("Attack2", 21, (.5, 0, 1.2), (1, -.75, .1), 10), ("Roar", 32, (.5, 0, 1.2), (1, -.45, .05), 9.5), ("Run", 5, (0, 0, .4), (.7, -1, .4), 11), ("Death", 78, (0, 0, .3), (.5, -1, .7), 11), ("Emerge", 16, (.2, 0, 1.2), (1, -.9, .12), 10), ("Hide", 34, (.6, 0, .4), (.6, -1, .3), 11)])
    save(radius=.6, height=1.7)
#END
if STEP == "anim": animate(); sys.exit()
if STEP == "full" and resume(N_, OUT_, SIZE): animate(); sys.exit()      # 굽다 멈췄으면 이어서

start(N_, OUT_); K.AOS[0] = 2.2
B_ = {"Root": (None, (0, 0, 0), (.3, 0, 0)), "Hips": ("Root", (XJ[5], 0, ZJ[5]), (XJ[6], 0, ZJ[6]))}
for i in range(6, 12): B_[CH[i]] = (CH[i - 1], (XJ[i], 0, ZJ[i]), (XJ[i + 1], 0, ZJ[i + 1]))
for i in range(4, -1, -1): B_[CH[i]] = (CH[i + 1], (XJ[i + 1], 0, ZJ[i + 1]), (XJ[i], 0, ZJ[i]))
XS_ = [-2.33, -2.0, -1.5, -.9, -.2, .5, 1.0, 1.4, 1.7, 1.97]; RX = lambda x: np.interp(x, XS_, [.05, .13, .235, .325, .385, .405, .40, .365, .335, .325]); RZ = lambda x: np.interp(x, XS_, [.05, .12, .205, .285, .335, .36, .365, .345, .325, .315]); ZC = lambda x: np.interp(x, XJ, ZJ)
sb = lambda x: CH[int(np.clip(np.searchsorted(XJ, x) - 1, 0, 11))]
PIV = 1.93; LL = .51
def lobe(phi, s, a, dr=0.):
    """입 갈래 위의 점: s = 뿌리 0 → 끝 1, a = 갈래 안의 각도(도), dr = 바깥으로."""
    c = V((PIV, 0, .40)); R = .272 * max(0, 1 - max(0, s) ** 2.3) ** .62 + .030 + dr; f = rad(phi + a * (1 - .25 * max(0, s) ** 3)); q = V((LL * s, R * math.cos(f), R * math.sin(f))); e = V((0, math.cos(rad(phi)), math.sin(rad(phi)))); p0 = e * .255; return tuple(c + p0 + turn(V((1, 0, 0)).cross(e), OPEN) @ (q - p0))
for n, f in (("Jaw_01", 90.), ("Jaw_L", -30.)): e = V((0, math.cos(rad(f)), math.sin(rad(f)))); B_[n] = ("Head", tuple(V((PIV, 0, .40)) + e * .255), lobe(f, 1., 0))
def legj(b, x, k):                                                                       # 어깨, 팔꿈치, 손목(발끝), 삽 끝
    y, z = float(RX(x)), float(ZC(x))
    if b == "Arm": return (x, y - .10, z + .02), (x + .03, y + .24, z + .23), (x + .20, y + .34, .21), (x + .42, y + .40, .115)
    return (x, y - .08, z), (x + .02, y + .20 * k, z + .20 * k), (x + .12 * k, y + .42 * k, .015)
for b, x, k in LG:
    q = legj(b, x, k); [B_.__setitem__(f"{nm(b)}_{i + 1:02d}", (f"{nm(b)}_{i:02d}" if i else sb(x), q[i], q[i + 1])) for i in range(len(q) - 1)]
SI = [(-1.72, 0, .36), (-1.86, .01, .60), (-1.95, .015, .86), (-1.93, .01, 1.12)]
for i in range(3): B_[f"Siph_0{i + 1}"] = (f"Siph_0{i}" if i else "Tail_04", SI[i], SI[i + 1])
FRL = [("Frill_01", 90., .62, .46), ("Frill_02_L", 38., .55, .40), ("Frill_03_L", -12., .46, .34)]
def fr(f, r, x): return (x, r * math.cos(rad(f)), .40 + r * math.sin(rad(f)))
for n, f, L_, W_ in FRL: B_[n] = ("Neck_01", fr(f, .315, 1.60), fr(f, .315 + L_ * .42, 1.60 - L_ * .9))
bones(B_); K.RIGID.update({n for n in BONES if n.startswith("Frill")})

# ---------- 살 ----------
B = Body(.0074 if STEP != "clay" else .011); L = dict(sym=True)
B.tube([(x, 0, float(ZC(x))) for x in XS_], [(RX(x), RZ(x)) for x in XS_], .05, bones=CH, n=8)
SEG = [1.50 - .205 * i for i in range(18)]
for i, x in enumerate(SEG):                                                              # 고리 마디: 배와 옆구리가 마디마다 부풀고, 옆에 살주머니
    r, z, q = float(RX(x)), float(ZC(x)), float(RZ(x)); B.ball((x, 0, z - .012), (.115, r * 1.035, q * 1.02), .05, bones=CH)
    if x > -1.9: B.ball((x - .02, r * .93, z - q * .32), (.085, .055 * r / .4 + .012, .075 * r / .4 + .01), .045, bones=CH, **L)
B.tube([(1.56, 0, .40), (1.72, 0, .40), (1.84, 0, .40), (1.90, 0, .40)], [(.33, .32), (.355, .345), (.345, .335), (.31, .305)], .04, bones=["Neck_01", "Head"])                                   # 머리 고리
for k in range(9):                                                                       # 목을 도는 힘줄 다발
    a = rad(20 * k - 82); c, s = math.cos(a), math.sin(a); B.muscle((1.38, .33 * c, .39 + .32 * s), (1.90, .315 * c, .40 + .305 * s), .040, (0, .035 * c, .035 * s), .022, bones=["Spine_04", "Neck_01", "Head"], **L)
for f, bn, sy in ((90., "Jaw_01", False), (-30., "Jaw_L", True)):                        # 세 갈래 입: 골이 진 삽날 셋
    J = [bn]
    for a, r in ((-45, .050), (-23, .062), (0, .072), (23, .062), (45, .050)): B.tube([lobe(f, s, a, .012 if a == 0 else 0) for s in (-.06, .15, .4, .65, .85, .97)], [r * 1.1, r * 1.1, r, r * .86, r * .62, r * .42], .022, up=(-.3, math.cos(rad(f)), math.sin(rad(f))), bones=["Head"] + J if a else J, tag="jaw", sym=sy)
    for a in (-32, 0, 32): B.tube([lobe(f, s, a, -.064) for s in (-.05, .2, .45, .7, .86)], [.050, .048, .040, .028, .014], .03, bones=J, tag="mouth", sym=sy)
    B.tube([lobe(f, s, 0, -.098) for s in (-.05, .2, .45, .68)], [.030, .032, .024, .010], .02, bones=J, tag="mouth", sym=sy)                                             # 가운데 혀 등성이
    for a in (-52, 52): B.ball(lobe(f, -.05, a, .01), .060, .03, bones=["Head", bn], sym=sy)
B.cut_tube([(1.45, 0, .40), (1.70, 0, .40), (1.90, 0, .40), (2.08, 0, .40), (2.30, 0, .40)], [.10, .172, .245, .315, .34], .03, bones=["Head"], tag="mouth")
for x, r in ((1.60, .150), (1.72, .180), (1.84, .208)):                                  # 목구멍 고리 주름
    B.tube([(x, r * math.cos(t), .40 + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 13)], [.020] * 13, .02, up=(1, 0, 0), bones=["Head"], tag="mouth", n=3)
# 다리
CL = []
for b, x, k in LG:
    q = [V(p) for p in legj(b, x, k)]; n = nm(b); b1, b2 = f"{n}_01", f"{n}_02"; big = b == "Arm"; g = 1.45 if big else k * .92; up = (1, 0, 0); S_ = sb(x)
    B.tube([q[0] - V((0, .10, 0)), q[0].lerp(q[1], .3), q[0].lerp(q[1], .72), q[1]], [(.115 * g, .10 * g), (.098 * g, .088 * g), (.070 * g, .062 * g), (.062 * g, .058 * g)], .05, up, bones=[S_, b1], **L)
    B.muscle(q[0] + V((-.05 * g, -.02, .09 * g)), q[1] + V((0, 0, .02)), .062 * g, (-.01, 0, .035 * g), .018, bones=[S_, b1], **L); B.muscle(q[0] + V((.07 * g, 0, -.02)), q[1] + V((.02, 0, -.02)), .050 * g, (.02 * g, 0, -.01), .016, bones=[S_, b1], **L); B.ball(q[1] + V((-.008, .012, .012)), (.055 * g, .052 * g, .058 * g), .02, bones=[b1, b2], **L)
    if big:
        b3 = f"{n}_03"; B.tube([q[1], q[1].lerp(q[2], .35), q[1].lerp(q[2], .75), q[2]], [(.078, .070), (.112, .092), (.100, .070), (.104, .056)], .03, up, bones=[b1, b2], **L); B.muscle(q[1] + V((-.03, .03, 0)), q[2] + V((-.03, .02, .03)), .055, (-.02, .03, .01), .015, peak=.3, bones=[b2], **L); B.muscle(q[1] + V((.04, -.01, .0)), q[2] + V((.0, -.04, .03)), .046, (.03, -.02, .01), .015, peak=.3, bones=[b2], **L)
        d = (q[3] - q[2]).normalized(); PN = (0, .30, .95); B.tube([q[2] - d * .04, q[2] + d * .08, q[2] + d * .18], [(.100, .058), (.190, .056), (.195, .034)], .025, up=PN, bones=[b2, b3], **L)
        for j, (a, l, wd) in enumerate(((-40, .27, .150), (-14, .35, .172), (12, .34, .166), (37, .26, .142))): dd = turn(PN, a) @ d; c = q[2] + d * .10 + (dd - d) * .22; CL.append((c, dd, V(PN) + dd * .3 + V((0, 0, .02 * (j % 2))), l, wd, b3, j))
    else:
        m = q[1].lerp(q[2], .5) + V((.0, .035 * k, .02 * k)); B.tube([q[1], q[1].lerp(m, .6), m, q[2].lerp(m, .22)], [(.056 * g, .054 * g), (.070 * g, .058 * g), (.054 * g, .042 * g), (.030 * g, .024 * g)], .02, up, bones=[b1, b2], **L); B.muscle(q[1] + V((-.03 * k, .01, 0)), q[2].lerp(m, .35), .040 * g, (-.015, .012, 0), .01, peak=.3, bones=[b2], **L)
        d = (q[2] - m).normalized(); [CL.append((m + d * .04 * k + V((o * .030 * k, o * .01, 0)), d + V((o * .28, 0, 0)), V((0, 1, .5)), l * k, .074 * k, b2, j + 4)) for j, (o, l) in enumerate(((-1, .22), (0, .30), (1, .24)))]
# 숨관: 꼬리 위로 솟은 굴뚝 같은 관과 부러진 짧은 관
SB = ["Tail_04", "Siph_01", "Siph_02", "Siph_03"]; B.tube([(-1.66, 0, .28), SI[0], SI[1], SI[2], SI[3]], [(.13, .12), (.095, .085), (.066, .058), (.054, .048), (.070, .062)], .07, up=(1, 0, 0), bones=SB, tag="siphon")
for i in range(7): t = i / 6; p = V(SI[1]).lerp(V(SI[3]), t) + V((-.03 * math.sin(math.pi * t), 0, 0)); B.ball(p, (.070 - .010 * t, .068 - .010 * t, .016), .014, bones=SB[1:], tag="siphon")
for i in range(6): a = i * 1.047 + .3; B.ball((SI[3][0] + .066 * math.cos(a), .01 + .060 * math.sin(a), 1.125 + .022 * (i % 3)), (.024, .024, .040), .018, bones=["Siph_03"], tag="siphon")
B.cut_tube([(-1.95, .015, .92), (-1.93, .01, 1.10), (-1.92, .01, 1.24)], [.022, .044, .062], .012, bones=["Siph_03"], tag="mouth"); B.tube([(-1.40, .10, .40), (-1.44, .135, .52), (-1.49, .155, .62)], [.060, .042, .048], .05, bones=["Tail_03"], tag="siphon"); B.cut_tube([(-1.47, .15, .57), (-1.50, .16, .68)], [.020, .036], .01, bones=["Tail_03"], tag="mouth")
EY = [(fr(f_, .345, x), fr(f_, .345 + r * 1.25, x), fr(f_, .345 + r * .25, x), f_, r) for f, x, r, k in ((38, 1.80, .022, 0), (24, 1.838, .016, 0), (52, 1.842, .014, 0), (31, 1.862, .013, 1), (65, 1.82, .013, 0), (9, 1.832, .014, -1), (77, 1.846, .013, 1), (-6, 1.80, .013, 1), (-61, 1.84, .015, 0), (-75, 1.81, .013, -1)) for f_ in ((f, 180 - f) if k == 0 else (f,) if k > 0 else (180 - f,))]   # 턱뿌리를 따라 흩어진 흔적뿐인 작은 눈
for a, b, _, f, r in EY: B.ball(a, r * 1.8, .02, bones=["Head"]); B.cut_ball(b, r * 1.02, .006, bones=["Head"], tag="socket")
FI = lambda R: np.degrees(np.arctan2(R.P[:, 2] - ZC(R.P[:, 0]), np.abs(R.P[:, 1]) + 1e-6))                                                       # 단면에서의 각도: 90 = 등, -90 = 배
def trunk(R): x = R.P[:, 0]; return sm(1.99, 1.90, x) * np.clip(R.w.get("hide", 0), 0, 1) * sm(1.32, 1.12, np.hypot(R.P[:, 1] / RX(x), (R.P[:, 2] - ZC(x)) / RZ(x)))
def relief(R):
    w, x = R.w, R.P[:, 0]; T = trunk(R); f = FI(R); hide = w["hide"] + w["siphon"]
    d = .009 * R.fbm(.20, 3, 1) + .0022 * R.fiber(.022, 4, 3, 2) * hide
    p = (x + .012 * R.fbm(.18, 2, 5) - 1.60) / .205; g = np.abs(np.sin(math.pi * p)); d = d - T * .020 * (1 - g) ** 3.0                                                                   # 마디 골
    q = np.abs(np.sin(math.pi * p * 4 + .7 * R.fbm(.12, 2, 8))); d = d - T * .0060 * (1 - q) ** 2.2 * (.35 + .65 * sm(30, -20, f))                                                    # 배의 잔고리
    e, r = R.cells(.036, 4, 1.); d = d + T * sm(-5, 35, f) * (.0065 * sm(0, .5, e) * (.4 + r) - .002); e, r = R.cells(.015, 9); d = d + hide * .0016 * sm(0, .5, e) * (.5 + r)
    wr = R.fiber(.040, 6, 2, 6, True); d = d - hide * (1 - T) * .0040 * (1 - np.abs(wr)) ** 4
    ln = R.fiber(.030, 7, 3, 12); d = d + w["jaw"] * (.0060 * ln + .006 * R.fbm(.05, 3, 13) - .010 * sm(.35, .75, R.fbm(.028, 2, 15)) * sm(.3, .8, R.fbm(.11, 2, 16)))                    # 입 갈래의 긁힌 각질
    d = d + w["mouth"] * (.0050 * R.fiber(.022, 3, 3, 5, True) + .003 * R.fbm(.03, 2, 7)); d = d - .012 * scar(R) + .005 * sm(.02, .3, scar(R)) * sm(.6, .3, scar(R)); return np.clip(d, -.028, .024) * (1 - .8 * w["socket"])
def scar(R): return np.clip(R.line([(.62, -.30, .62), (.44, -.38, .50), (.22, -.40, .38), (.05, -.38, .24)], .016) + R.line([(.50, -.33, .60), (.32, -.40, .46), (.15, -.40, .33)], .012) + R.line([(-.70, .30, .50), (-.62, .34, .36), (-.66, .32, .2)], .014) + R.line([(1.60, .22, .66), (1.72, .27, .60), (1.83, .28, .57)], .010), 0, 1)
def masks(R):
    T = trunk(R); f = FI(R); x = R.P[:, 0]; n = R.fbm(.16, 3, 31); gl = np.hypot(R.P[:, 1], R.P[:, 2] - .40) / np.interp(x, [1.35, 1.70, 1.90, 2.08], [.11, .19, .262, .33]); m = np.clip(R.w["mouth"] + R.w["socket"] + sm(1.10, 1.0, gl) * sm(1.33, 1.4, x) * (1 - R.w["jaw"]), 0, 1); band = sm(.1, .8, np.sin((x + .05 * n + .001 * np.abs(f)) * 2 * math.pi / .615) + .55 * R.fbm(.14, 3, 41)); return dict(back=T * sm(12, 38, f + 14 * n), belly=T * sm(-18, -42, f + 12 * n), bars=T * band * sm(-22, 0, f + 8 * n) * .9, limb=(1 - T) * R.w["hide"] * sm(1.9, 1.7, x), scar=scar(R), wet=m, shell=np.clip(R.w["jaw"] * 1.2, 0, 1) * (1 - m))
HI, tree = carve(B, *((relief, masks) if STEP != "clay" else (None, None)), __file__, .016)

# ---------- 단단한 조각 ----------
rj = random.Random(11)
class Trunk:
    """다리 위에 걸친 판이 다리 살을 따라 구겨지지 않게, 몸통 밖으로 벗어난 자리는 몸통 타원에 붙인다."""
    def ray_cast(s, o, d, dist=9.):
        h, m, *r = tree.ray_cast(o, d, dist); g = lambda p: math.hypot(p.y / float(RX(p.x)), (p.z - float(ZC(p.x))) / float(RZ(p.x)))
        if h and g(h) < 1.12: return (h, m, *r)
        for k in range(400):
            p = o + d * (dist * k / 400)
            if g(p) <= 1.03: return p, V((0, p.y / float(RX(p.x)) ** 2, (p.z - float(ZC(p.x))) / float(RZ(p.x)) ** 2)).normalized(), 0, 0
        return h, m, 0, 0
BENT = {(0, 1), (1, 1), (2, 1), (4, 1), (5, 1), (7, 1), (10, 1), (13, 1), (0, -1), (2, -1), (4, -1), (6, -1), (7, -1), (10, -1)}      # 다리 살에 걸려 구겨지던 옆판(몸통 두께의 1.3배 밖을 맞힌 점이 있는 것)
def sh(ch, s): q = [1 - ch * random.Random(s + j).random() for j in range(9)]; return lambda a: max(.12, 1 - abs(a) ** 3.2) ** .5 * q[int((a + 1) * 3.99)]
x, i = 1.50, 0
while x > -2.0:                                                                          # 등딱지: 어깨는 넓은 방패 몇 장, 꼬리로 갈수록 잘고 어긋난다. 하나는 빠지고 몇은 깨졌다
    t = (1.50 - x) / 3.5; l = .54 - .40 * t ** .75; x0 = x - l * .34; r, z, h = float(RX(x0)), float(ZC(x0)), float(RZ(x0)); k = r / .4; jx = lambda q: rj.uniform(-q, q)
    if i != 5: plate(tree, (x0, jx(.045) * k, z + h), (jx(.05), jx(.10), 1), (1, jx(.13), 0), l * rj.uniform(.92, 1.08), (.74 - .30 * t) * k, (.034 - .014 * t) * k + .006, sb(x0), "shell", .060 - .034 * t, 6 if t < .5 else 4, 9 if t < .4 else 6, (.034 - .026 * t) * k, sh(.26, i * 10))
    for s in (1, -1):
        if (i, s) in ((3, -1), (8, 1), (11, -1)): continue
        a = rad(20 + 22 * min(1, t * 1.6) + jx(5)); xs = x0 - l * (.12 if s > 0 else .34); r1, z1, h1 = float(RX(xs)), float(ZC(xs)), float(RZ(xs)); plate(Trunk() if (i, s) in BENT else tree, (xs, s * r1 * math.cos(a), z1 + h1 * math.sin(a)), (0, s * math.cos(a), math.sin(a)), (1, 0, jx(.16)), l * rj.uniform(.62, .92), (.38 - .10 * t) * k * rj.uniform(.8, 1.1), .020 * k + .006, sb(xs), "shell", .040 - .016 * t, 5 if t < .5 else 4, 6 if t < .5 else 5, 0., sh(.30, i * 10 + 5 * s + 5))
    x -= l * .66; i += 1
for i, x in enumerate(SEG):
    k = float(RX(x)) / .4
    if i % 2 == 0 and x > -1.8:                                                          # 옆구리의 더듬 가시
        for s in (1, -1): l = (.13 + .09 * rj.random()) * k; p = V((x - .10, s * float(RX(x)) * .985, float(ZC(x)) + .03)); horn([p, p + V((-.35 * l, s * .7 * l, .1 * l)), p + V((-.9 * l, s * 1.0 * l, .05 * l))], [.013 * k, .009 * k, .0015], sb(x), "horn", 5, 2)
for n, f, L_, W_ in FRL:                                                                 # 목둘레의 삽 깃
    c = V(fr(f, .305, 1.60)); u = V(fr(f, .305 + L_ * .42, 1.60 - L_ * .9)) - c; blade(c, u, (0, math.cos(rad(f)), math.sin(rad(f))), L_, W_, .040, n, "shell", -.05, .10, None, .16, 7, 8, n.endswith("L"), int(L_ * 100), .02)
for c, d, n, l, wd, bn, j in CL: blade(c, d, n, l, wd, .024 * l / .2, bn, "claw", .05 * l / .2, .010, (lambda a: max(.10, 1 - .72 * a ** 3)) if "Arm" in bn else (lambda a: max(.06, 1 - .75 * a ** 1.7)), .0 if j % 3 else .12, 5, 4, True, j + 3, .006)
inl = lambda f, s, a, dr: V(lobe(f, s, a, dr))
for f, bn, sy in ((90., "Jaw_01", False), (-30., "Jaw_L", True)):                        # 안으로 굽은 이빨 두 줄과 끝 삽
    for a, ss, l0 in ((-40, (.15, .35, .54, .71, .85), .080), (40, (.23, .43, .62, .79), .074), (-14, (.12, .38), .045), (15, (.24, .50), .045)):
        for s in ss: l = l0 * (.7 + .6 * rj.random()) * (1 - .3 * s); p = inl(f, s, a, (-.086 if abs(a) > 20 else -.112) * (1 - .62 * float(sm(.45, .90, s)))); i_ = (inl(f, s, a * .3, -.25) - p).normalized(); bk = V((-1, 0, 0)); horn([p - i_ * .015, p + i_ * l * .6 + bk * l * .10, p + i_ * l * .92 + bk * l * .50], [.0125 * l / .06 + .002, .009 * l / .06, .0012], bn, "tooth", 6, 2, .8, sym=sy)
    t0, t1 = inl(f, .80, 0, .040), inl(f, 1.0, 0, .034); e = V((0, math.cos(rad(f)), math.sin(rad(f)))); blade(t0 - (t1 - t0) * .4, t1 - t0, e + V((.4, 0, 0)), .20, .18, .056, bn, "claw", .03, .035, lambda a: max(.10, 1 - .8 * a ** 1.8), .0, 6, 6, sy, 5, .012)
for f, bn, sy in ((90., "Jaw_01", False), (-30., "Jaw_L", True)):                        # 갈래 등의 단단한 삽날 갑각
    e = V((0, math.cos(rad(f)), math.sin(rad(f)))); p, q, q2 = inl(f, .04, 0, .069), inl(f, .42, 0, .075), inl(f, .93, 0, .052); u = q - p; n_ = turn(V((1, 0, 0)).cross(e), OPEN) @ e; n_ = (n_ - u.normalized() * n_.dot(u.normalized())).normalized(); l = (q2 - p).length; blade(p, u, n_, l, .40, .045, bn, "shell", (p + u.normalized() * l - q2).dot(n_), .10, lambda a: max(.16, 1 - .80 * a ** 2.4), .07, 9, 8, sy, 8, .022)
for k in range(10): t = 2 * math.pi * k / 10; c = lambda r, x: (x, r * math.cos(t), .40 + r * math.sin(t)); horn([c(.205, 1.80), c(.165, 1.79), c(.135, 1.755)], [.011, .008, .001], "Head", "tooth", 5, 2)
for _, _, c, f, r in EY: eye(c, r, (.5, math.cos(rad(f)), math.sin(rad(f))), "Head", False, 10)
QS = (-.04, .13, .28, .42)
MR = lambda f, a, s=1: [V((p.x, p.y * s, p.z)) for p in (V(lobe(f, q, a, -.02)) for q in QS)]
for s in (1, -1): J_ = "Jaw_L" if s > 0 else "Jaw_R"; sheet([MR(90., -48, s), MR(-30., 48, s)], [[("Jaw_01", 1)], [(J_, 1)]], 6, 8, .26, 0, (1, s, .6))     # 갈래 사이의 늘어나는 볼 막
sheet([MR(-30., -48), MR(-30., -48, -1)], [[("Jaw_L", 1)], [("Jaw_R", 1)]], 6, 8, .26, 0, (.5, 0, -1))

DUST = ((178, 142, 100), .85)
layers("body", [layer("hide", base=(158, 122, 86), alt=(126, 94, 66), dark=(66, 47, 35), light=(192, 158, 116), u=2.2), layer("hide", "bars", base=(76, 53, 40), alt=(58, 41, 32), dark=(34, 25, 21), light=(130, 98, 70), spots=.2, u=2.2), layer("scale", "back", base=(104, 78, 56), alt=(74, 55, 42), light=(160, 128, 92), u=1.8), layer("hide", "belly", base=(196, 168, 132), alt=(176, 138, 106), dark=(120, 80, 62), light=(214, 190, 156), spots=.15, u=2.2, rough=.6), layer("hide", "limb", base=(112, 84, 62), alt=(84, 62, 47), dark=(44, 32, 26), light=(152, 120, 88), u=1.7), layer("horn", "shell", base=(122, 94, 68), tip=(96, 72, 52), u=3.), layer("hide", "scar", base=(186, 128, 104), alt=(156, 98, 80), grain=.006, spots=0., rough=.5), layer("flesh", "wet", base=(134, 58, 48), alt=(84, 28, 30), u=2.)], DUST, (.0, .45))
layers("shell", [layer("chitin", base=(92, 67, 49), alt=(56, 42, 34), edge=(186, 152, 112), dark=(38, 28, 22), rough=.62, u=2.4)], ((178, 142, 100), .8), (0, .2), edge=.6); layers("claw", [layer("horn", base=(108, 86, 64), tip=(48, 38, 31), u=2.)], DUST, (.0, .06)); layers("horn", [layer("horn", base=(120, 94, 70), tip=(52, 40, 32), u=2.)], DUST, (0, .02)); layers("membrane", [layer("membrane", base=(150, 74, 60), alt=(104, 44, 40), vein=(66, 16, 22), rough=.35, u=2.)], cavity=.3); layers("tooth", [layer("tooth", u=2.)], cavity=.3); layers("eye", [layer("eye", iris=(70, 46, 26), white=(30, 22, 18), u=2.)])
HEAD = ((2.1, 0, .42), .62); VW = ("side", "front", "rear", "top"); EX = [("arm", (1.25, -.62, .25), (.7, -1, .5), .36), ("mouth", (2.1, 0, .40), (1, -.06, .02), .55), ("skin", (.2, -.35, .5), (.1, -1, .4), .32), ("siph", (-1.85, 0, .7), (-.6, -1, .3), .45)]
if STEP in ("clay", "hi"): look([HI] + PARTS, VW, HEAD, EX if STEP == "hi" else EX[:2], STEP == "clay", 32, STEP)
if STEP in ("clay", "hi") and "fast" not in a_: a_.append("film"); OUT_ = preview(HI, B, 14000, [((2.2, 0, .40), .60, .45)], .3); animate()
if STEP in ("clay", "hi"): sys.exit()
finish(HI, B, 35000, SIZE, [((2.2, 0, .40), .60, .45)], (), {"Head": 1.35, "Jaw": 1.45, "Arm": 1.15}, soft=.3)
look([bpy.data.objects["Mesh"]], VW, HEAD, EX, samples=48, tag="low", mats=False)
animate()
