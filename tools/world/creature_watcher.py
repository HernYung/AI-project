"""감시체(hive_watcher): 떠다니며 정찰하는 눈. 폭 1.6m, 원점은 몸 가운데. 닻처럼 휘어 내린 갑각 활 밑에 겹눈 일곱이 자루마다 따로 논다. 뒤로 신경 다발이 늘어진다.
사용: bash gb.sh creature_watcher.py 출력폴더 단계 [텍스처 크기]   (단계: clay, hi, full, anim)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from creature_kit import *; from creature_hivefour import *; import creature_kit as K, creature_uvfix
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 4096; NM = "hive_watcher"; GR = (96, 84, 76)
WL = [f"Wing_L_{i:02d}" for i in (1, 2, 3)]; TN = "ABCDEF"
EYES = [((.395, .025, -.030), .108, (1, .04, -.05)), ((.315, .200, .055), .070, (.92, .42, .10)), ((.325, -.190, .075), .078, (.92, -.40, .14)), ((.300, .125, -.185), .056, (.90, .25, -.42)), ((.290, -.140, -.175), .064, (.88, -.32, -.40)), ((.200, .305, -.055), .050, (.62, .78, -.06)), ((.205, -.300, -.045), .046, (.60, -.80, .02))]
TP = {}; TR0 = (.046, .042, .034, .035, .028, .026); rj = random.Random(5)
for i, t in enumerate(TN):                                                               # 신경 다발: 굵은 가운데 둘과 가는 넷
    y0, y1, ln, x1 = ((.045, .06, 1.12, -.40), (-.05, -.10, .98, -.52), (.13, .26, .80, -.44), (-.135, -.24, .86, -.36), (.075, .15, .66, -.62), (-.09, -.17, .60, -.66))[i]; TP[t] = [V((-.13 + (x1 + .13) * (f ** .75) + .035 * rj.uniform(-1, 1) * (k > 0), y0 + (y1 - y0) * f + .03 * rj.uniform(-1, 1) * (k > 0), -.10 - ln * f ** 1.15)) for k, f in enumerate((0, .2, .4, .6, .8, 1.))]
#ANIM ---------- 동작 ----------
def animate():
    load(NM, OUT_); after_load(); rig(); [follow(f"Tent_{t}", .085 + .015 * (i % 3), 1.) for i, t in enumerate(TN)]
    mark("Head", "Head", (.42, .02, -.02)); mark("Mouth", "Head", (.44, 0, -.24)); mark("Chest", "Hips", (0, 0, .04)); mark("Fire", "Head", (.52, .02, -.03)); Z = (0, 0, 0); side = [TP[t][-1].y for t in TN]; N7 = range(7)
    def tent(p, a=5., back=0., fan=0., curl=0., k=1):
        """신경 다발의 물결: 뿌리에서 끝으로 늦게 흐른다. back = 뒤로 쓸림(도), fan = 옆으로 벌어짐."""
        q = {}
        for i, t in enumerate(TN):
            for m in range(5): u = k * p - .13 * m + .19 * i; w = a * (.35 + .32 * m); q[f"Tent_{t}_{m + 1:02d}"] = (w * S1(u) - (back if m == 0 else back * .12) - curl * m, 0, w * .7 * S1(u + .27) + (fan if m == 0 else fan * .2) * side[i] * 4)
        return q
    wing = lambda o, tw=0., l=0.: both({WL[0]: (tw, 0, o), WL[1]: (tw * .5, 0, o * .9 + l), WL[2]: (0, 0, o * .7 + l)})      # o + = 활이 위로 펴진다
    def beat(p, a, tw=3.):
        q = {}
        for sg, L_ in ((1, WL), (-1, [flip(b) for b in WL])):
            for i, b in enumerate(L_): q[b] = (tw * S1(p - .10 * i + .2), 0, sg * a * (.6 + .3 * i) * S1(p - .11 * i + .02 * (sg < 0)))
        return q
    # 겹눈: 저마다 다른 때에 홱 옮겨 붙드는 눈길
    SQ = [[(.0, 0, 0), (1.10, 14, 3), (2.10, 14, -6), (3.00, -10, 2)], [(.25, 6, 4), (1.22, 20, 2), (1.80, -14, 10), (3.12, -6, 0)], [(.10, -4, -4), (1.16, 16, 4), (2.45, -22, 8), (3.07, -14, 2)], [(.55, 10, -8), (1.30, 12, 6), (2.60, -20, -4), (3.20, -6, 4)], [(.40, -12, 8), (1.25, 18, 0), (2.02, 4, -12), (3.16, -12, 0)], [(.70, 22, 0), (1.65, -8, 12), (2.80, 18, -8)], [(.35, -20, 6), (1.40, 6, -4), (2.25, -24, 6), (3.40, -4, 0)]]
    def eyes(t, L, g=1., s=4.):
        q = {}
        for i, sq in enumerate(SQ): y, p = saccade(t * s / L, s, sq, .075 * s / L); y2, p2 = saccade((t - .05) * s / L, s, sq, .22 * s / L); q[f"Eye_{i + 1:02d}"] = (p * g, y * g, 0); q[f"Stalk_{i + 1:02d}"] = (p2 * g * .35 + 1.5 * S1(t / L + i * .2), y2 * g * .35 + 1.5 * S1(t / L + i * .37), 0)
        return q
    def stare(g=1., y=0., p=0.):
        """모든 눈이 앞의 한 점을 본다."""
        q = {f"Stalk_{i + 1:02d}": Z for i in N7}
        for i, (_, _, d) in enumerate(EYES): d = V(d).normalized(); q[f"Eye_{i + 1:02d}"] = (-math.degrees(math.asin(d.z)) * g * .85 + p, -math.degrees(math.atan2(d.y, d.x)) * g * .85 + y, 0)
        return q
    stalks = lambda a, b: {f"Stalk_{i + 1:02d}": (a * (-1) ** i, b * (-1) ** (i // 2), 0) for i in N7}; dart = lambda a, b: {f"Eye_{i + 1:02d}": (a * (-1) ** i, b * (-1) ** (i // 2), 0) for i in N7}
    loop = lambda n, L, fn: K.bake_clip(n, L, fn, True)
    loop("Idle", 4., lambda t: add({"Hips@": (.02 * S1(t / 4 + .3), .035 * S1(t / 4), .05 * S1(t / 2)), "Hips": (2 * S1(t / 4 + .1), 3 * S1(t / 4 + .2), 3 * S1(t / 4 + .05)), "Head": (1.5 * S1(t / 4 + .3), 5 * S1(t / 4 + .55), 0)}, beat(t / 2, 4.5), tent(t / 4, 5.5), eyes(t, 4.)))
    loop("Walk", 2., lambda t: add({"Hips@": (0, .02 * S1(t / 2), .04 * S1(t)), "Hips": (-7 + 1.5 * S1(t), 2 * S1(t / 2), 3 * S1(t / 2)), "Head": (6, 4 * S1(t / 2 + .4), 0)}, beat(t, 8, 5), tent(t / 2, 6, 14), eyes(t, 2., .8))); INFO["Walk"]["speed"] = 2.5
    loop("Fly", 1.2, lambda t: add({"Hips@": (0, .015 * S1(t / 1.2), .035 * S1(t / .6 + .1)), "Hips": (-17 + 2 * S1(t / .6), 2 * S1(t / 1.2), 3 * S1(t / 1.2 + .2)), "Head": (14, 0, 0)}, wing(4, -6), beat(t / .6, 13, 8), tent(t / 1.2, 7, 34, 6), {k: tuple(.35 * x for x in v) for k, v in eyes(t, 1.2).items()})); INFO["Fly"]["speed"] = 5.5
    loop("Dive", .8, lambda t: add({"Hips@": (0, .008 * S1(t / .8), .012 * S1(t / .4)), "Hips": (-38 + 1.2 * S1(t / .4), 0, 2 * S1(t / .8)), "Head": (24, 0, 0)}, wing(-15, -10, -5), beat(t / .4, 2.5, 2), tent(t / .8, 4, 46, -6, -2), stare(.6))); INFO["Dive"]["speed"] = 9.
    B0 = add({"Hips": Z, "Hips@": Z, "Head": Z}, wing(0), tent(0, 0), stare(0)); live = lambda a=1.: (lambda t: add(tent(t / 2.4, 4 * a), {f"Stalk_{i + 1:02d}": (2 * a * S1(t * .9 + i * .3), 2 * a * S1(t * .7 + i * .41), 0) for i in N7}))
    act("Attack1", 1.7, [(0, B0), (.30, add({"Hips": (6, 0, 0), "Hips@": (-.05, 0, .03)}, wing(9, 4))), (.36, stare(1.)), (.62, add({"Hips": (12, 0, 2), "Hips@": (-.12, 0, .06), "Head": (-6, 0, 0)}, wing(20, 9, 3), tent(0, 0, -8, 5), stare(1.15))), (.70, {"Hips": (12.5, 0, -2)}), (.80, add({"Hips": (-10, 0, 0), "Hips@": (.10, 0, -.03), "Head": (6, 0, 0)}, wing(-13, -8, -4), tent(0, 0, 22, -4), stare(1.))),      # 눈길을 한 점에 모아 파동을 쏜다
        (.92, add({"Hips": (3, 0, 1), "Hips@": (-.08, 0, .02)}, wing(6, 2))), (1.15, stare(.8)), (1.7, B0)], live(), hit=.80)
    act("Attack2", 1.4, [(0, B0), (.34, add({"Hips": (22, -10, 5), "Hips@": (-.10, .03, .12), "Head": (-14, 6, 0)}, wing(13, 6), tent(0, 0, 38, 2, 5), stare(.8))), (.54, add({"Hips": (46, 6, -5), "Hips@": (.05, 0, .15), "Head": (-30, -4, 0)}, wing(-8, -4), tent(0, 0, -52, 5, -9), stare(1.))), (.62, add({"Hips": (50, 8, -6), "Hips@": (.09, 0, .14), "Head": (-34, -4, 0)}, tent(0, 0, -58, 7, -14))), (.88, add({"Hips": (18, 3, 2), "Hips@": (.0, 0, .04), "Head": (-10, 0, 0)}, wing(8, 2), tent(0, 0, -8, 3, 2), stare(.4))), (1.4, B0)], live(.7), hit=.57)      # 신경 다발을 앞으로 후려친다
    act("Hit", .8, [(0, B0), (.08, add({"Hips": (17, 9, 13), "Hips@": (-.15, .05, .03), "Head": (8, 10, 6)}, wing(-19, 6, -6), tent(0, 0, -14, 6), dart(22, 26), stalks(-10, 9))), (.22, add({"Hips": (-7, -5, -9), "Hips@": (-.19, .07, -.05), "Head": (-6, -6, 0)}, wing(12, 0, 4))), (.36, stare(.7)), (.45, {"Hips": (4, 2, 4), "Hips@": (-.08, .03, .02)}), (.8, B0)], live())
    act("Roar", 2.6, [(0, B0), (.35, add({"Hips@": (0, 0, -.07), "Hips": (-7, 0, 0)}, wing(-17, -4, -5), tent(0, 0, 6, -3), stare(.6))), (.75, add({"Hips@": (-.03, 0, .13), "Hips": (15, 0, 0), "Head": (-4, 0, 0)}, wing(27, 8, 7), tent(0, 0, 0, 13), stare(1.)))] + [(.90 + .12 * i, {"Hips": (14, 0, 3 * (-1) ** i), "Head": (-4, 3 * (-1) ** i, 0)}) for i in range(8)] + [(1.8, add({"Hips@": (-.03, 0, .11), "Hips": (11, 0, 0)}, wing(22, 6, 5), tent(0, 0, 0, 9), stare(.9))), (2.6, B0)], lambda t: add(live()(t), beat(t / .24, 2.6 * float(sm(.75, .95, t) * sm(1.95, 1.7, t)), 0)))           # 동료를 부른다: 활을 활짝 펴고 떤다
    GZ_ = -.80; Zp = add(wing(-4, 6, 8), {"Hips@": (.05, .04, -.62), "Hips": (-12, 14, 9), "Head": (-8, 6, 0)}, {f"Eye_{i + 1:02d}": (-30 + 9 * i, 25 * (-1) ** i, 0) for i in N7}, {f"Stalk_{i + 1:02d}": (-13, 6 * (-1) ** i, 0) for i in N7})
    for i, t in enumerate(TN):
        for m in range(5): Zp[f"Tent_{t}_{m + 1:02d}"] = ((-50, -14, -10, -4, 4)[m], ((-34, 22, -12, 30, -24, 8)[i]) * (.4 if m else .7) * (-1) ** (m // 2), 0)
    og = K.gaps; K.gaps = lambda G, H: {b: v - GZ_ for b, v in og(G, H).items()}; WR = [flip(b) for b in WL]
    q = K.lie(Zp, {"Hips@": (0, 0, .12), "Hips": (18, 0, 14), **{b: (10, 0, 30) for b in WL + WR}, "Head": (12, 0, 0), **{f"Tent_{t}_{m + 1:02d}": (26 if m < 2 else 16, 0, 10) for t in TN for m in range(5)}}, ["Hips", WL[2], WR[2], "Tent_A_03", "Tent_D_03"] + [f"Tent_{t}_05" for t in TN], 5000); q = ground(q, [(WL + WR, (2,), 60), ([f"Tent_{t}_{m + 1:02d}" for t in TN for m in range(5)], (0, 2), 72)], 3); K.gaps = og; q = {k: v for k, v in q.items() if k in Zp or k in B0}; up = lambda k, *v: tuple(np.add(q[k], v))
    FW = dict(K.FOLLOW); K.FOLLOW.clear()      # 넘어질 때는 가닥이 땅에 닿는 것을 직접 잡는다
    act("Death", 2.4, [(0, B0), (.10, add({"Hips": (14, 10, 16), "Hips@": (-.12, .04, .06), "Head": (10, 0, 0)}, wing(20, 0, 8), stare(-.6))), (.40, add({"Hips": (-16, 24, -20), "Hips@": (-.04, .05, .03)}, wing(-20, 5, -8), tent(0, 0, 12, 4), dart(24, 20))), (.72, add({"Hips": (-26, 10, 26), "Hips@": (.02, .05, -.30)}, wing(16, 0, 8), tent(0, 0, 16, 5, 4))), (.90, {**q, "Hips": up("Hips", -5, 0, 4), "Hips@": up("Hips@", 0, 0, .015)}), (1.02, {**q, "Hips@": up("Hips@", 0, 0, .045), "Hips": up("Hips", 3, 0, -3)}), (1.18, q), (2.4, q)], limbs=[([f"Tent_{t}_{m:02d}" for m in range(1, 6)], [(f"Tent_{t}_{m:02d}", 0, 8.) for m in (1, 2, 3, 4)] + [(f"Tent_{t}_01", 2, 8.)]) for t in TN] + [(W_, [(W_[1], 2, 8.), (W_[2], 2, 8.)]) for W_ in (WL, WR)], floor=lambda t: -1.9 + (GZ_ + 1.9) * min(1., t / .9) ** 2); K.FOLLOW.update(FW)      # 원점은 게임이 0.9초 동안 1.9m에서 0.8m로 떨어뜨린다
    st_ = K.stage; K.stage = lambda *a, **k: st_(*a, **{"z": -1.9, **k}); film(["Idle", "Walk", "Fly", "Dive", "Attack1", "Attack2", "Hit", "Death", "Roar"], 8, tag="film", w=360, h=330, zoom=.95, at=(-.05, 0, -.25), view=(.8, -1, .12)); K.stage = st_      # 떠 있는 몸이라 바닥을 그 아래에 둔다
    for n, f, d in (("Idle", 50, (1, -.5, .05)), ("Attack1", 20, (1, -.6, .1)), ("Attack2", 18, (.6, -1, .1)), ("Fly", 8, (.7, -1, .1)), ("Roar", 24, (1, -.35, .05)), ("Death", 73, (.8, -1, .6))): play(n, f); gpu(40); c, R = stage([bpy.data.objects["Mesh"]], GR, human=False, z=GZ_ if n == "Death" else -1.9); shot(f"act_{n}", c, d, R * 4., (1100, 900))
    save(origin="center", radius=.8, height=1.6, hoverHeight=1.9, deathGround=GZ_, deathFall=.9, eyes=[f"Eye_{i + 1:02d}" for i in N7])
if STEP == "anim": animate(); sys.exit()
#END
EC = [(c, r) for c, r, _ in EYES]; CLOSE = [("eyes", (.28, 0, -.03), (1, -.35, .05), .34), ("arch", (0, .42, .12), (.7, .9, .5), .42), ("root", (-.12, 0, -.20), (-.8, -1, .05), .40), ("under", (.1, 0, 0), (.7, -.4, -1), .60)]
def view(L_, tag, clay=False, mats=True): look(L_, ("side", "front", "rear"), None, CLOSE, clay, 40, tag, (1100, 1000), human=False, ground=None, mats=mats)
if STEP == "full" and resume(NM, OUT_, SIZE): view([bpy.data.objects["Mesh"]], "low", mats=False); animate(); sys.exit()
start(NM, OUT_)
# ---------- 뼈대 ----------
AP = [V(p) for p in ((.03, .10, .215), (.02, .36, .265), (-.07, .62, .130), (-.235, .765, -.200))]                                                            # 갑각 활의 줄기
BB = {"Root": (None, (0, 0, 0), (.15, 0, 0)), "Hips": ("Root", (-.06, 0, .04), (.10, 0, .05)), "Head": ("Hips", (.10, 0, .0), (.40, 0, -.02))}
for i, b in enumerate(WL): BB[b] = (WL[i - 1] if i else "Hips", AP[i], AP[i + 1])
for i, (c, r, d) in enumerate(EYES): c = V(c); d = V(d).normalized(); BB[f"Stalk_{i + 1:02d}"] = ("Head", c - d * (r + .10), c - d * r * .4); BB[f"Eye_{i + 1:02d}"] = (f"Stalk_{i + 1:02d}", c, c + d * r * 1.2)
for t in TN:
    for m in range(5): BB[f"Tent_{t}_{m + 1:02d}"] = (f"Tent_{t}_{m:02d}" if m else "Hips", TP[t][m], TP[t][m + 1])
bones(BB); RIGID.update(f"Eye_{i + 1:02d}" for i in range(7)); CO = ["Hips"]; HD = ["Hips", "Head"]; B = Body(.0026 if STEP != "clay" else .006)
# ---------- 살 ----------
B.ball((-.03, 0, .05), (.235, .215, .165), .05, bones=CO); B.ball((.13, 0, -.015), (.16, .185, .165), .06, bones=HD); B.ball((-.17, 0, .02), (.13, .13, .12), .05, bones=CO)
for a, b, r in (((-.18, .08, .10), (.16, .12, .15), .055), ((-.16, .15, .0), (.20, .17, .02), .050), ((-.14, .11, -.09), (.21, .09, -.13), .050), ((-.20, .03, -.02), (.20, .03, -.17), .045)): B.muscle(a, b, r, (0, .02, 0), .014, bones=HD, sym=True)
for i, (c, r, d) in enumerate(EYES):                                                     # 눈자루와 눈을 감싼 컵
    c = V(c); d = V(d).normalized(); a = V((.08, c.y * .45, c.z * .5)); s = f"Stalk_{i + 1:02d}"; B.tube([tuple(a), tuple(a.lerp(c - d * r, .55) + V((0, 0, .008))), tuple(c - d * r * .75)], [r * .80, r * .58, r * .74], .025, bones=["Head", s]); B.ball(tuple(c - d * r * .30), r * .97, .012, bones=[s])
    for j in range(5): q = 2 * math.pi * j / 5 + i; e = (d.cross(V((.1, .2, 1)))).normalized(); f = d.cross(e); n = e * math.cos(q) + f * math.sin(q); B.muscle(tuple(a.lerp(c, .35) + n * r * .45), tuple(c - d * r * .25 + n * r * .90), r * .22, tuple(n * r * .1), .006, bones=["Head", s])                    # 눈을 당기는 힘살
for i in range(3): a, b = AP[i], AP[i + 1]; B.tube([tuple(a.lerp(b, f) + V((-.01, 0, -.03))) for f in (0, .35, .7, 1)], [((.105, .060), (.098, .055), (.085, .048), (.072, .042)), ((.072, .042), (.066, .040), (.056, .035), (.046, .032)), ((.046, .032), (.040, .028), (.028, .020), (.010, .009))][i], .03, up=(0, 0, 1), bones=[WL[i - 1]] * (i > 0) + [WL[i]] + WL[i + 1:i + 2] + (CO if i == 0 else []), sym=True)
B.tube([(-.03, .0, .20), (.0, .10, .19), (.02, .24, .22)], [(.12, .07), (.11, .065), (.09, .05)], .05, bones=CO + WL[:1], sym=True)
for x, y, z, r in ((.03, .27, .150, .066), (-.030, .39, .150, .058), (-.075, .485, .080, .042), (-.140, .570, .000, .032), (-.055, .235, .120, .048), (.055, .375, .175, .036)): B.ball((x, y, z), (r, r * .92, r * .82), .012, bones=[WL[0] if y < .37 else WL[1]], tag="sac", sym=True)      # 활 밑의 뜨는 주머니
B.cut_tube([(.18, 0, -.185), (.24, 0, -.235), (.30, 0, -.27)], [(.030, .02), (.045, .022), (.05, .02)], .02, bones=["Head"], tag="mouth")
for i, t in enumerate(TN):
    p = TP[t]; r0 = TR0[i]; bn = CO + [f"Tent_{t}_{m + 1:02d}" for m in range(5)]; B.tube([tuple(p[0] + V((.07, 0, .06))), *map(tuple, p)], [r0 * 1.5, r0 * 1.05, r0 * .72, r0 * .58, r0 * .44, r0 * .32, r0 * .18], .035, up=(1, 0, 0), bones=bn, tag="nerve")
    C, _ = spline([tuple(q) for q in p], [0] * 6, 5)
    for j, f in ((5, 1.5), (10, 1.55), (15, 1.5), (20, 1.5)): c = C[j]; R_ = r0 * (1.02 - .036 * j); B.ball(tuple(c), (R_ * f * .82, R_ * f * .82, R_ * f * 1.25), .022, bones=[f"Tent_{t}_{min(5, 1 + j // 5):02d}", f"Tent_{t}_{max(1, j // 5):02d}"], tag="nerve")                    # 신경 마디
    for s_ in (0, 2.1, 4.2): B.tube([tuple(C[j] + r0 * (.95 - .032 * j) * np.array((math.cos(j * .55 + s_), math.sin(j * .55 + s_), 0))) for j in range(0, 25, 2)], [r0 * (.34 - .010 * j) for j in range(0, 25, 2)], .005, bones=bn, tag="nerve", n=3)      # 꼬인 가닥
HI = B.mesh()
def relief(R):
    w = R.w; h = np.clip(w["hide"], 0, 1); d = .0016 * R.fbm(.08, 2, 1) + h * (.0026 * R.fiber(.013, 16, 1, 3) + .0008 * R.fiber(.006, 16, 1, 5)); e, r = R.cells(.030, 12); d = d + w["sac"] * (.0040 * sm(.22, .0, e) + .002 * R.fbm(.02, 2, 4)) + w["nerve"] * (.0010 * R.fiber(.007, 10, 2, 9) + .0006 * R.fbm(.01, 2, 3))
    return np.clip(sockets(R, EC, d, .055), -.010, .010) * (1 - .8 * w["mouth"])
def masks(R): return dict(fib=fib(R), sinew=np.clip(sum(np.exp(-((np.linalg.norm(R.P - arr(c), axis=1) - r * 1.06) / (.20 * r)) ** 2) for c, r in EC), 0, 1) * .9, sac=R.w["sac"], nerve=R.w["nerve"], wet=R.w["mouth"])
if STEP != "clay": sculpt(HI, B, relief, masks)
# ---------- 갑각: 가운데 용골 + 양옆 세 장이 겹치며 휘어 내린다 ----------
SH = {}; T_ = dict(sym=True, inner=True)
SH["keel"] = shell([((.330, 0, .165), (.8, 0, .6), .020, .10), ((.270, 0, .235), (.55, 0, .85), .075, .13), ((.120, 0, .305), (.1, 0, 1), .118, .16), ((-.080, 0, .300), (-.25, 0, 1), .120, .16), ((-.250, 0, .215), (-.6, 0, .8), .080, .13), ((-.385, 0, .085), (-.75, 0, .6), .030, .09), ((-.450, 0, .0), (-.8, 0, .5), .006, .06)], "Hips", .018, 18, 6, keel=.020, inner=True)
SH["a"] = shell([((.075, .035, .268), (.05, -.1, 1), .120, .20), ((.070, .160, .300), (.05, .10, 1), .190, .24), ((.045, .320, .315), (.05, .30, 1), .200, .24), ((.0, .460, .265), (.0, .60, .9), .160, .22), ((-.045, .555, .190), (-.05, .8, .7), .060, .18)], WL[0], .017, 16, 6, keel=.010, lift=.012, **T_)
SH["b"] = shell([((.005, .390, .262), (.0, .50, .9), .110, .18), ((-.035, .520, .205), (.0, .72, .75), .150, .19), ((-.100, .640, .100), (-.05, .92, .45), .140, .18), ((-.165, .722, -.020), (-.1, 1, .25), .095, .15), ((-.215, .765, -.130), (-.1, 1, .15), .024, .12)], WL[1], .016, 15, 6, keel=.010, lift=.010, **T_)
SH["c"] = shell([((-.115, .668, .040), (0, .95, .4), .060, .13), ((-.165, .735, -.075), (0, 1, .2), .092, .14), ((-.225, .782, -.215), (0, 1, .05), .078, .12), ((-.285, .790, -.355), (0, 1, -.05), .046, .10), ((-.330, .770, -.480), (0, 1, -.2), .010, .07)], WL[2], .014, 16, 5, keel=.010, **T_)
SH["brow"] = shell([((.120, .150, .205), (0, .5, .9), .030, .10), ((.200, .165, .185), (.35, .5, .8), .065, .10), ((.265, .200, .160), (.6, .4, .7), .050, .09), ((.310, .225, .140), (.8, .4, .5), .008, .07)], "Head", .010, 7, 5, sym=True, inner=True)
for i, (x, z, w, nz) in enumerate(((-.262, .115, .165, .45), (-.300, .020, .150, .10), (-.292, -.080, .125, -.25), (-.252, -.170, .090, -.55))): u = V((nz, 0, 1)).normalized(); c = V((x, 0, z)); n = V((-1, 0, nz)).normalized(); SH[f"tail{i}"] = shell([(tuple(c + u * .070 + V((.012, 0, 0))), tuple(n), w * .75, .20 - .02 * i), (tuple(c), tuple(n), w, .19 - .02 * i), (tuple(c - u * .075), tuple(n), w * .72, .18 - .02 * i), (tuple(c - u * .115), tuple(n), w * .12, .15)], "Hips", .013, 6, 7, keel=.012, lift=.016, inner=i == 3)
SH["jawp"] = shell([((.150, .020, -.200), (.2, .2, -1), .050, .10), ((.215, .060, -.205), (.4, .3, -1), .050, .10), ((.270, .075, -.225), (.6, .3, -.9), .008, .08)], "Head", .010, 6, 4, sym=True, inner=True)
for i, (c, r, d) in enumerate(EYES):                                                     # 눈알, 위아래 꺼풀 갑각, 곁에 박힌 홑눈
    s = f"Stalk_{i + 1:02d}"; y = .45 * (c[1] > .05) - .45 * (c[1] < -.05); g = max(.006, r * .10); big = i < 3; pod(c, r, d, f"Eye_{i + 1:02d}", 18 if i == 0 else 14, .17); SH[f"hood{i}"] = hood(c, r, d, s, (.0, y, 1), 27 + 4 * (i % 3), 150, (1.22, 1.15, 1.20, 1.05, 1.1, 1., 1.)[i], g, 9 if i == 0 else 7, 6 if big else 5); SH[f"lid{i}"] = hood(c, r, d, s, (.0, y * .6, -1), 44 + 5 * (i % 2), 150, .98, g * .85, 6, 5)
    d_ = V(d).normalized(); e = d_.cross(V((0, 0, 1))).normalized(); f = e.cross(d_)
    for k in range((5, 3, 4, 2, 2, 0, 0)[i]): a = rad((-8 + 26 * k) if k % 2 else (188 + 22 * k)); n = (e * math.cos(a) + f * math.sin(a)) * .97 + d_ * (.10 - .05 * k); q = r * (.25 - .025 * k); p = V(c) + n * r * 1.04; eye(tuple(p), q, tuple(n + d_ * .8), s, False, 8)
for k, (y, l) in enumerate(((.028, .13), (.055, .09))): horn([(.262 - .02 * k, y, -.215), (.285 - .02 * k, y * 1.3, -.215 - l * .5), (.262 - .02 * k, y * .8, -.215 - l)], [.013, .010, .002], "Head", "horn", 6, 3, .8, sym=True, ridge=.14)
for i, t in enumerate(TN): p = TP[t]; d = (p[5] - p[4]).normalized(); horn([tuple(p[5] - d * .02), tuple(p[5] + d * .05), tuple(p[5] + d * .10 + V((-.02, 0, .01)))], [.0085, .006, .001], f"Tent_{t}_05", "horn", 5, 2, .8)
for k, (x, y, z, l, b) in enumerate(((-.090, .165, .275, .40, 0), (-.115, .290, .265, .44, 0), (-.140, .410, .225, .40, 0), (-.170, .525, .150, .34, 1), (-.210, .620, .050, .28, 1), (-.255, .690, -.060, .22, 1))):
    d = V((-1, .10 + .07 * k, -.10 - .11 * k)).normalized(); p = V((x + .05, y - .01, z - .012)); horn([tuple(p), tuple(p + d * l * .35 + V((0, .004, .012))), tuple(p + d * l * .72 + V((0, .008, .004))), tuple(p + d * l + V((0, .006, -.035)))], [.021 - .0018 * k, .0165 - .0014 * k, .010 - .0008 * k, .0012], WL[b], "horn", 6, 3, .62, sym=True, ridge=.05)
SH["flank"] = shell([((-.02, .205, .175), (0, .8, .6), .030, .12), ((-.05, .235, .085), (-.1, 1, .1), .095, .14), ((-.07, .220, -.020), (-.1, 1, -.3), .090, .14), ((-.075, .165, -.115), (-.1, .8, -.7), .012, .10)], "Hips", .013, 8, 5, sym=True)
# ---------- 생체광 ----------
hive_mats(.16, (-3., -2.), facet=.0085)
vein(SH["a"], -.72, .72, (-.22, .02, .10), .0050, n=18, seed=2); vein(SH["b"], -.62, .70, (-.18, .10, .08), .0046, n=16, seed=3); vein(SH["c"], -.60, .86, (-.10, .04, .05), .0040, n=16, seed=5); vein(SH["keel"], -.70, .72, (.46, .0, -.10), .0040, both=True, n=18, seed=4)
dots(SH["b"], [(-.36 + .24 * i, .50 - .04 * i, 1.1 - .14 * i) for i in range(4)], .0070)
for i, t in enumerate(TN):                                                               # 신경 마디 사이로 비치는 보랏빛 가닥
    C, _ = spline([tuple(q) for q in TP[t]], [0] * 6, 5); r0 = TR0[i]
    for j0, s_ in ((1, 1.0), (6, 3.2), (11, 5.1)): filament([tuple(C[j] + r0 * (1.10 - .030 * j) * np.array((math.cos(j * .55 + s_), math.sin(j * .55 + s_), 0))) for j in range(j0, j0 + 5)], .0042 - .0006 * (j0 // 5), f"Tent_{t}_{1 + (j0 + 1) // 5:02d}", "EmitViolet", 4, 2)
if STEP in ("clay", "hi"): piece_count(); view([HI] + PARTS, STEP, STEP == "clay"); sys.exit()
finish(HI, B, 17500, SIZE, (((.30, .0, -.02), .30, .5),), (), {"Head": 1.2, "Stalk": 1.2})
view([bpy.data.objects["Mesh"]], "low", mats=False); animate()
