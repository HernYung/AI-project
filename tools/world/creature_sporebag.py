"""포자풍선(wild_sporebag): 정글에 떠다니는 기체 주머니. 지름 1.4m, 원점은 몸 가운데. 터지면 독 구름을 뿜고 쭈그러든다.
사용: bash gb.sh creature_sporebag.py 출력폴더 단계(clay 형태, hi 재질과 512 시험, full 굽기·동작·내보내기, anim 동작만) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from creature_kit import *; import creature_kit as K, creature_swell as W_, creature_uvfix
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 2048; GR = (62, 58, 42)
PV = V((0, 0, -.34)); PD = {f"Bag_P{i + 1}": V((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for i, (a, e) in enumerate(((.2, .25), (1.5, -.05), (2.9, .75), (4.3, .10), (5.3, .85)))}; TN = "ABCDEF"; FALL = 1.15; SUB = {"Bag_A": ((-.20, .16, .02), (-.50, .40, .22)), "Bag_B": ((.18, -.16, -.10), (.42, -.42, -.02)), "Bag_C": ((-.10, -.22, .10), (-.26, -.52, .30))}
SURF = lambda d: V((d.x * .60, d.y * .58, .08 + d.z * .60))
def bag(v, dent=0., sq=0., j=0.):
    """주머니 전체를 v만큼 부풀린다(0 = 만든 모양). sq = 위아래로 눌림, dent = 겉이 우그러든 깊이(m), j = 방마다 어긋남."""
    q = {"Bag_M*": (v + sq * .5, v - sq, v + sq * .5)}
    for i, (n, d) in enumerate(PD.items()): s = SURF(d); o = s - PV; k = dent * (1 + .5 * math.sin(i * 2.3)); q[n + "@"] = (o.x * (v + sq * .5) - d.x * k, o.y * (v + sq * .5) - d.y * k, o.z * (v - sq) - d.z * k); q[n + "*"] = (v * .6,) * 3
    for i, (n, (h, _)) in enumerate(SUB.items()): o = V(h) - PV; w = v + j * (-1) ** i; q[n + "*"] = (w, w, w); q[n + "@"] = (o.x * (v + sq * .5), o.y * (v + sq * .5), o.z * (v - sq))
    return q
#ANIM
def split():
    """주머니 겉면만 막 재질(membrane_)로 나눈다. 텍스처는 같다."""
    if "membrane_sporebag" in bpy.data.materials: return
    o = bpy.data.objects["Mesh"]; me = o.data; g0 = me.materials["wild_sporebag"]; mb = g0.copy(); mb.name = "membrane_sporebag"; me.materials.append(mb); ix = len(me.materials) - 1; gb = {g.index for g in o.vertex_groups if g.name.startswith("Bag_")}      # 주머니 겉면만 막 재질로 나눈다(텍스처는 같다)
    isb = np.array([sum(g.weight for g in v.groups if g.group in gb) for v in me.vertices]); m0 = me.materials.find("wild_sporebag"); k = 0
    for p in me.polygons:
        if p.material_index == m0 and min(isb[i] for i in p.vertices) > .6: p.material_index = ix; k += 1
    log("막 면", k)
def animate():
    load("wild_sporebag", OUT_); split(); rig(); W_.swell("Bag_M", *PD, *SUB); sv_ = K.solve; K.solve = lambda p: (lambda G: sv_({k: (tuple(G @ V(v)) if k.endswith("@") and k.startswith("Bag_") else v) for k, v in p.items()}))(sv_({k: v for k, v in p.items() if k.startswith("Hips")})[0]["Hips"]);      # 주머니 조각의 이동은 몸통과 함께 돈다
    AOS[0] = 1.3; fl = {}
    [follow(f"Tent_{t}", .10 + .02 * (i % 3), .9) for i, t in enumerate(TN)]; mark("Head", "Head", (.0, 0, .08)); mark("Mouth", "Head", (.10, 0, -.62)); mark("Chest", "Hips", (0, 0, 0)); mark("Fire", "Hips", (.52, 0, .28))
    ANG = [2 * math.pi * i / 6 + .3 for i in range(6)]
    def tent(p, a=6., out=0., k=1, curl=0.):
        """수염: 뿌리에서 끝으로 흐르는 물결. out = 바깥으로 벌어짐(도). 수염 뼈는 아래를 보므로 끄덕임 +가 앞(+X)으로 든다."""
        q = {}
        for i, t in enumerate(TN):
            for m in range(4): w = a * (.5 + .4 * m); u = 2 * math.pi * (k * p - .16 * m + .17 * i); o = (out if m == 0 else out * .35) + curl * m; q[f"Tent_{t}_{m + 1:02d}"] = (w * math.sin(u) + o * math.cos(ANG[i]), 0, w * .8 * math.sin(u + 1.3) + o * math.sin(ANG[i]))
        return q
    def loop(name, L, fn, **k): bake_clip(name, L, fn, True, **k)
    br = lambda p, a: a * (math.sin(2 * math.pi * p) + .25 * math.sin(4 * math.pi * p + .6))
    loop("Idle", 4.0, lambda t: {"Hips@": (.03 * math.sin(2 * math.pi * t / 4), .03 * math.cos(2 * math.pi * t / 4), .06 * math.sin(2 * math.pi * (t / 4 - .15))), "Hips": (wave(t / 4, 3), 0, wave(t / 4, 3.5, 1, .3)), **bag(br(t / 4, .055), 0, wave(t / 4, .02, 1, .2), wave(t / 4, .035, 1, .35)), **tent(t / 4, 6)})
    loop("Fly", 2.4, lambda t: {"Hips@": (0, .02 * math.cos(2 * math.pi * t / 2.4), .07 * math.sin(2 * math.pi * (t / 2.4 - .2))), "Hips": (-9 + wave(t / 2.4, 4), 0, wave(t / 2.4, 3, 1, .3)), **bag(br(t / 2.4, .075) - .01, 0, wave(t / 2.4, .045, 1, .2), wave(t / 2.4, .03, 1, .3)), **{k: (v[0] - 11, v[1], v[2]) for k, v in tent(t / 2.4, 8).items()}}); INFO["Fly"]["speed"] = .9
    loop("Dive", 1.0, lambda t: {"Hips@": (0, 0, wave(t, .02)), "Hips": (-24 + wave(t, 2), 0, wave(t, 3, 1, .3)), **bag(-.13 + br(t, .02), .01, -.08), **tent(t, 5, 26, 1, -4)}); INFO["Dive"]["speed"] = 2.5
    Z = {**bag(0), **tent(0, 0), "Hips": (0, 0, 0), "Hips@": (0, 0, 0)}
    W_.clip("Attack1", 1.7, [(0, Z), (.55, {**bag(.20, 0, -.04, .03), **tent(.2, 5, 14), "Hips": (10, 0, 3), "Hips@": (-.05, 0, .08)}), (.68, {**bag(.235, 0, -.05, -.03), "Hips": (12, 0, 3)}), (.77, {**bag(-.17, .03, .10, .05), **tent(.5, 6, -10), "Hips": (-10, 0, -2), "Hips@": (.03, 0, -.10)}), (.92, {**bag(-.10, .015, .02, -.05), "Hips": (-4, 0, 3), "Hips@": (-.08, 0, .05)}), (1.15, {**bag(-.06, .005, .0, .03), **tent(.8, 7, 6), "Hips": (3, 0, -2)}), (1.7, Z)], hit=.77)                 # 부풀렸다가 쥐어짜 포자를 뿜는다
    lash = lambda a, b: {f"Tent_{t}_{m + 1:02d}": ((a if math.cos(ANG[i]) > -.2 else a * .35) + b * m, 0, (6 * math.sin(ANG[i]))) for i, t in enumerate(TN) for m in range(4)}
    W_.clip("Attack2", 1.5, [(0, Z), (.42, {**lash(-20, -6), "Hips": (-14, 0, 0), "Hips@": (-.12, 0, .10), **bag(.07)}), (.60, {**lash(27, -9), "Hips": (18, 6, 4), "Hips@": (.14, 0, .02), **bag(-.05, 0, .04)}), (.70, {**lash(26, 11), "Hips": (22, 8, 4), "Hips@": (.18, 0, .02)}), (.95, {**lash(8, 4), "Hips": (6, 0, -3), "Hips@": (.05, 0, -.03), **bag(.03)}), (1.5, Z)], hit=.63)                                        # 수염 채찍
    W_.clip("Hit", .8, [(0, Z), (.08, {**bag(-.10, .05, .08, .10), "Hips": (16, 0, 10), "Hips@": (-.16, .06, .0), **tent(.3, 8, 10)}), (.22, {**bag(.08, -.01, -.04, -.08), "Hips": (9, 0, 5), "Hips@": (-.20, .07, .03)}), (.40, {**bag(-.04, .01, .02, .05), "Hips": (-6, 0, -4), "Hips@": (-.10, .03, .0), **tent(.7, 8, 4)}), (.8, Z)])
    W_.clip("Roar", 2.6, [(0, Z), (.35, {**bag(-.08, .01, .03), "Hips@": (0, 0, -.05)}), (.95, {**bag(.30, 0, -.03, .04), **tent(.1, 5, 24), "Hips": (6, 0, 0), "Hips@": (0, 0, .12)})] + [(1.05 + i * .10, {**bag(.25 + .05 * (i % 2), 0, .02 * (-1) ** i, .05 * (-1) ** i), "Hips": (6, 0, 2.5 * (-1) ** i)}) for i in range(9)] + [(2.6, Z)])                                                                                 # 경고: 크게 부풀어 떤다
    # 죽음: 터져 쭈그러들며 앞으로 고꾸라져 옆으로 눕는다. 떨어지는 것은 게임(CreatureMover.Plummet)이 하므로 동작은 제자리에서 돌고, FALL초에 바닥에 닿는다
    [K.FOLLOW.__setitem__(k, (v[0], .2, v[2])) for k, v in list(K.FOLLOW.items())]; flop = lambda k: {f"Tent_{t}_{m + 1:02d}": (k * ((-1 - 17 * math.cos(ANG[i])) if m == 0 else (5, -7, -4)[m - 1]), 0, k * (26 * math.sin(ANG[i]) if m == 0 else (6, -9, 12)[m - 1] * (-1) ** i)) for i, t in enumerate(TN) for m in range(4)}
    W_.clip("Death", 2.8, [(0, Z), (.30, {**bag(.26, 0, -.05, .08), "Hips": (5, 0, 4), **tent(.2, 6, 20)}), (.40, {**bag(.36, 0, -.04, -.10), "Hips": (3, 0, -4)}), (.47, {**bag(-.22, .10, .10, .12), "Hips": (-14, 0, 14), "Hips@": (-.08, -.06, .06), **tent(.5, 10, 30)}), (.68, {**bag(-.44, .07, .12, -.08), "Hips": (-46, 6, -10), "Hips@": (.04, .04, .05), **flop(.4)}),
        (.88, {**bag(-.50, .06, .02, .05), "Hips": (-74, 10, 8), "Hips@": (.08, 0, .04), **flop(.8)}), (FALL, {**bag(-.54, .07, .24, .04), "Hips": (-84, 12, 4), "Hips@": (.12, 0, 0), **flop(1)}), (FALL + .17, {**bag(-.51, .06, .18, -.04), "Hips": (-79, 12, 6), "Hips@": (.13, 0, .025), **flop(.9)}), (FALL + .36, {**bag(-.54, .07, .24, .02), "Hips": (-82, 12, 5), "Hips@": (.14, 0, 0), **flop(1)}), (2.8, {**bag(-.56, .07, .26, .03), "Hips": (-82, 12, 5), "Hips@": (.15, 0, 0), **flop(1)})])
    play("Death", 2.8 * 30 + 1); low = lowest(); mg = [(play("Death", f + 1), lowest() + (-low + (2.4 + low) * max(0, 1 - (f / 30 / FALL) ** 2)), f + 1)[1:] for f in range(85)]; log("Death 바닥 아래로(m, 프레임), 높이 2.4m에서 떨어질 때", min(mg)); st_ = K.stage; K.stage = lambda L, *a, **k: st_(L, GR, False, -2.4); film(["Idle", "Fly", "Dive", "Attack1", "Attack2", "Hit", "Death", "Roar"], 8, tag="film", zoom=.8, at=(0, 0, -.75)); K.stage = st_
    if "film" not in a_:
        for n, f, d in (("Idle", 30, (.9, -1, -.1)), ("Attack1", 20, (.8, -1, .1)), ("Attack1", 24, (.8, -1, .1)), ("Roar", 32, (.9, -1, .1)), ("Attack2", 20, (.5, -1, .1)), ("Death", 85, (.6, -1, .5))): play(n, f); gpu(48); c, R = stage([bpy.data.objects["Mesh"]], GR, human=False, z=low if n == "Death" else -2.0); shot(f"act_{n}{f}", c, d, R * (4.2 if n == "Death" else 5.4), (1400, 900))
        W_.save(origin="center", radius=.7, height=.72, hoverHeight=2.2, deathGround=round(low, 3), deathFall=FALL)      # deathGround: Death 끝 자세에서 원점 아래 바닥의 높이
if STEP == "anim": animate(); sys.exit()
#END
if STEP == "full" and resume("wild_sporebag", OUT_, SIZE): animate(); sys.exit()      # 굽다 멈췄으면 이어서
start("wild_sporebag", OUT_); AOS[0] = 1.3
BB = {"Root": (None, (0, 0, 0), (.15, 0, 0)), "Hips": ("Root", (0, 0, -.42), (0, 0, -.16)), "Head": ("Hips", (0, 0, -.46), (.02, 0, -.66)), "Bag_M": ("Hips", PV, (0, 0, .62))}
for n, d in PD.items(): s = SURF(d); BB[n] = ("Hips", s, s + d * .12)
for n, (h, t) in SUB.items(): BB[n] = ("Hips", h, t)
TP = {}; rj = random.Random(4)
for i, t in enumerate(TN):                                                               # 굵은 수염 여섯: 길이와 굽이가 다르다
    a = 2 * math.pi * i / 6 + .3; ln = (1.15, .82, 1.32, .95, 1.22, .74)[i]; x, y = math.cos(a), math.sin(a); TP[t] = [V((x * r, y * r, z)) + V((.05 * rj.uniform(-1, 1), .05 * rj.uniform(-1, 1), 0)) * (k / 4) for k, (r, z) in enumerate(((.13, -.50), (.24, -.50 - ln * .24), (.25, -.50 - ln * .5), (.20, -.50 - ln * .76), (.23, -.50 - ln)))]
    for m in range(4): BB[f"Tent_{t}_{m + 1:02d}"] = (f"Tent_{t}_{m:02d}" if m else "Hips", TP[t][m], TP[t][m + 1])
bones(BB); B = Body(.0042 if STEP != "clay" else .007); BG = ["Bag_M", *PD]
# 주머니: 큰 방 하나와 옆에 눌려 붙은 작은 방 셋. 위는 질긴 뚜껑
B.ball((0, 0, .08), (.56, .54, .57), .06, bones=BG, tag="bag"); [B.ball(c, q, .09, bones=BG, tag="bag") for c, q in (((.17, .15, .20), (.47, .45, .46)), ((-.13, .02, -.06), (.50, .49, .41)), ((.10, -.20, .28), (.42, .40, .38)))]; B.tube([(.02, .0, .54), (.03, .01, .66), (.055, .02, .725)], [(.22, .22), (.13, .13), (.05, .05)], .10, up=(1, 0, 0), bones=["Bag_M", "Bag_P3", "Bag_P5"], tag="cap")
for n, c, r in (("Bag_A", (-.40, .33, .14), (.31, .29, .33)), ("Bag_B", (.37, -.35, -.08), (.26, .25, .29)), ("Bag_C", (-.20, -.49, .27), (.19, .18, .21))): B.ball(c, r, .035, bones=[n], tag="bag")
B.tube([(0, 0, -.30), (0, 0, -.44), (.01, 0, -.56), (.02, 0, -.66)], [(.30, .30), (.19, .19), (.13, .13), (.085, .085)], .12, up=(1, 0, 0), bones=["Hips", "Head"], tag="stem")
for i in range(9): a = 2 * math.pi * i / 9 + .1; x, y = math.cos(a), math.sin(a); B.tube([(x * .42, y * .41, -.26), (x * .30, y * .29, -.36), (x * .19, y * .19, -.46), (x * .12, y * .12, -.57)], [.008, .022, .026, .016], .035, bones=["Hips"], tag="stem")                              # 주머니를 붙드는 힘줄 버팀
B.cut_tube([(.02, 0, -.60), (.03, 0, -.74)], [.030, .055], .015, up=(1, 0, 0), bones=["Head"], tag="mouth")
VENT = []
for (x, y, z), r, bn in (((.80, .10, .42), .052, "Bag_P1"), ((.22, .90, .20), .046, "Bag_P2"), ((-.50, .06, .86), .050, "Bag_P3"), ((.42, -.30, .86), .055, "Bag_P5"), ((-.72, -.52, -.02), .042, "Bag_M")):      # 포자 구멍: 오므린 입술처럼 솟은 관
    d = V((x, y, z)).normalized(); s = SURF(d) if bn != "Bag_M" else SURF(d) * .98; B.tube([tuple(s - d * .05), tuple(s + d * .035), tuple(s + d * .085)], [r * 1.9, r * 1.15, r * 1.05], .05, up=(.3, .2, 1), bones=[bn], tag="vent"); B.cut_tube([tuple(s + d * .02), tuple(s + d * .07), tuple(s + d * .13)], [r * .35, r * .48, r * .75], .012, up=(.3, .2, 1), bones=[bn], tag="mouth"); VENT.append((s, d, r, bn))
for i, t in enumerate(TN):
    p = TP[t]; r0 = (.040, .032, .042, .034, .038, .030)[i]; B.tube([tuple(p[0] + V((0, 0, .06))), *map(tuple, p)], [r0 * 1.2, r0, r0 * .78, r0 * .58, r0 * .42, r0 * .16], .035, up=(1, 0, 0), bones=["Hips"] + [f"Tent_{t}_{m + 1:02d}" for m in range(4)], tag="tent"); C, _ = spline([tuple(q) for q in p], [0] * 5, 4)
    for j in range(3, 16, 2): c = C[j]; q = 1 - j / 18; a = rj.uniform(0, 6.28); B.ball((c[0] + math.cos(a) * r0 * .5 * q, c[1] + math.sin(a) * r0 * .5 * q, c[2]), r0 * (.35 + .65 * q) * rj.uniform(.8, 1.15), .012, bones=[f"Tent_{t}_{min(4, 1 + j // 4):02d}"], tag="tent")                                    # 끈적한 알갱이 마디
HI = B.mesh()
CC = [arr((0, 0, .08)), arr((-.40, .33, .14)), arr((.37, -.35, -.08)), arr((-.20, -.49, .27))]
def seams(R):
    """방마다 위에서 아래로 도는 솔기. (솔기에 가까운 정도 0~1, 가까운 방에서의 각)."""
    D = np.stack([np.linalg.norm(R.P - c, axis=1) / r for c, r in zip(CC, (.60, .31, .26, .19))]); k = D.argmin(0); a = np.arctan2(R.P[:, 1] - arr(CC)[k][:, 1], R.P[:, 0] - arr(CC)[k][:, 0]); n = np.array([7, 5, 4, 4])[k]; return (1 - np.abs(np.sin(a * n / 2 + 1.1 * R.fbm(.34, 2, 77) + .35 * R.fbm(.09, 2, 78) + k))) * (.55 + .45 * sm(-.35, .25, R.fbm(.24, 2, 83))), k
def masks(R):
    w = R.w; z = R.P[:, 2]; s, _ = seams(R); n = R.fbm(.12, 3, 31); bagm = np.clip(w["bag"], 0, 1); cap = np.clip(w["cap"] + bagm * sm(.38, .56, z + .10 * n), 0, 1); e, r = R.cells(.052, 21); sp = bagm * sm(.30, .75, e) * sm(.42, .62, r) * sm(.0, .30, R.fbm(.26, 2, 91))
    return dict(cap=cap, seam=.8 * bagm * sm(.70, .98, s) * (1 - cap), spot=sp * (1 - cap), low=bagm * np.clip(sm(.15, -.55, z + .45 * n) + .7 * sm(-.05, .60, R.fbm(.20, 4, 55)), 0, 1), stemz=np.clip(w["stem"], 0, 1), tentz=w["tent"], ventz=np.clip(w["vent"], 0, 1), moss=sm(.1, .5, R.fbm(.13, 4, 61) + .7 * cap - .3) * sm(.3, .55, z), wet=w["mouth"])
def relief(R):
    w = R.w; s, _ = seams(R); z = R.P[:, 2]; b = w["bag"]; d = .006 * R.fbm(.16, 3, 1) * b + .0024 * R.fbm(.03, 3, 2); d = d + b * (-.034 * sm(.45, 1, s) + .010 * sm(.92, 1, s) + .016 * R.fbm(.30, 2, 88))                                          # 솔기는 팽팽히 당겨 들어가고 가운데에 힘줄
    e, r = R.cells(.062, 5); d = d + b * .0045 * sm(.25, .0, e) * sm(-.3, .2, R.fbm(.2, 2, 6)); e, r = R.cells(.052, 21); d = d + b * .013 * sm(.08, .8, e) * sm(.42, .62, r) * sm(.0, .30, R.fbm(.26, 2, 91))                                   # 그물 핏줄과 포자 혹
    e, r = R.cells(.05, 9); cap = np.clip(w["cap"] + b * sm(.40, .56, z), 0, 1); d = d + cap * (.011 * sm(0, .5, e) * (.4 + r) - .004); ph = np.sin(z * 2 * math.pi / .022 + 2 * R.fbm(.08, 2, 12)); d = d + w["stem"] * (.0035 * ph + .003 * R.fbm(.03, 3, 13)) + w["tent"] * (.0022 * np.sin(z * 2 * math.pi / .017 + 1.5 * R.fbm(.05, 2, 14)))
    a = np.zeros(len(z), F32)
    for p, u, r_, _ in VENT: q = R.P - arr(p); h = q @ arr(u); rr = np.linalg.norm(q - h[:, None] * arr(u), axis=1); e1 = unit(np.cross(arr(u), arr((.3, .2, 1)))); e2 = np.cross(arr(u), e1); a = a + np.exp(-np.maximum(rr - r_ * 2.4, 0) / .012) * sm(.16, .10, np.abs(h)) * np.sin(11 * np.arctan2(q @ e2, q @ e1))
    return np.clip(d + .0045 * a * (w["vent"] + .5 * b), -.03, .03) * (1 - .6 * w["mouth"])
if STEP != "clay": sculpt(HI, B, relief, masks)
T = bvh(HI)
for i in range(11):                                                                      # 뚜껑 둘레의 마른 꽃받침 조각
    a = 2 * math.pi * i / 11 + rj.uniform(-.12, .12); x, y = math.cos(a), math.sin(a); l = rj.uniform(.15, .30); h, m, *_ = T.ray_cast(V((x * .20, y * .20, 1.2)), V((0, 0, -1)), 2); up = rj.uniform(.03, .10); horn([h - V((0, 0, .02)), h + V((x * l * .45, y * l * .45, up * .5 - .01)), h + V((x * l * .85, y * l * .85, up - .05)), h + V((x * l, y * l, up * 1.3))], [.050, .058, .036, .004], "Bag_M", "bract", 8, 3, .95, up=(0, 0, 1)); q = PARTS[-1]; P = getP(q); c = P.mean(0)
    P[:, 2] = P[:, 2] * .22 + (np.interp((P[:, 0] - h.x) * x + (P[:, 1] - h.y) * y, [0, l * .45, l * .85, l], [h.z, h.z + up * .5, h.z + up - .05, h.z + up * 1.3])) * .78; setP(q, P)
for i in range(30):                                                                      # 가는 수염: 밑동과 굵은 수염에
    if i < 16: a = 2 * math.pi * i / 16; p = V((.13 * math.cos(a), .13 * math.sin(a), -.53)); bn = "Hips"; l = rj.uniform(.25, .62); o = V((math.cos(a), math.sin(a), 0)) * .10
    else: t = TN[i % 6]; m = 1 + i % 3; p = TP[t][m].copy(); bn = f"Tent_{t}_{m + 1:02d}"; l = rj.uniform(.16, .34); o = V((rj.uniform(-1, 1), rj.uniform(-1, 1), 0)) * .09
    horn([p, p + o * .5 + V((0, 0, -l * .35)), p + o * .75 + V((rj.uniform(-.03, .03), 0, -l * .7)), p + o * .7 + V((rj.uniform(-.05, .05), .02, -l))], [.009, .0065, .0045, .0012], bn, "hair", 5, 3, up=(1, 0, 0))
IH = [V(p).normalized() for p in ((0, 1, 1.618), (0, -1, 1.618), (0, 1, -1.618), (0, -1, -1.618), (1, 1.618, 0), (-1, 1.618, 0), (1, -1.618, 0), (-1, -1.618, 0), (1.618, 0, 1), (-1.618, 0, 1), (1.618, 0, -1), (-1.618, 0, -1))]; IT = [t_ for t_ in ((a, b, c) for a in range(12) for b in range(a + 1, 12) for c in range(b + 1, 12)) if all((IH[u] - IH[v]).length < 1.1 for u, v in ((t_[0], t_[1]), (t_[1], t_[2]), (t_[0], t_[2])))]; IT = [(a, b, c) if (IH[b] - IH[a]).cross(IH[c] - IH[a]).dot(IH[a]) > 0 else (a, c, b) for a, b, c in IT]
for s, d, r, bn in VENT:                                                                 # 구멍 바닥에 뭉친 포자 알: 깊은 곳에서 희미하게 빛난다(납작한 판은 비스듬히 보면 종잇조각 같다)
    q = d.to_track_quat("Z", "Y").to_matrix(); P, F = [], []
    for m in range(6): a = m * 1.257 + rj.uniform(-.3, .3); o = 0 if m == 5 else r * rj.uniform(.17, .25); w = r * rj.uniform(.10, .16); c = s + d * (.014 + rj.uniform(-.003, .004)) + q @ V((math.cos(a) * o, math.sin(a) * o, 0)); F += [tuple(len(P) + u for u in t_) for t_ in IT]; P += [c + h * w for h in IH]
    K._part(obj("glow", P, F, "EmitEye"), bn)
EMIT["EmitEye"] = ((176, 150, 52), .8)
layers("body", [layer("membrane", base=(86, 78, 60), alt=(70, 50, 66), vein=(44, 20, 32), rough=.42, u=1.6), layer("hide", "low", base=(62, 46, 60), alt=(46, 38, 50), dark=(22, 16, 26), light=(98, 80, 82), rough=.38, spots=.3), layer("hide", "spot", base=(116, 100, 56), alt=(94, 68, 44), dark=(48, 32, 28), light=(154, 138, 84), rough=.45, spots=.3), layer("hide", "seam", base=(70, 40, 50), alt=(52, 32, 46), dark=(24, 14, 22), rough=.5), layer("hide", "ventz", base=(104, 62, 58), alt=(78, 44, 52), dark=(38, 18, 28), rough=.35), layer("scale", "cap", base=(74, 64, 44), alt=(52, 46, 38), light=(128, 114, 78), grain=.018),
    layer("hide", "stemz", base=(92, 62, 62), alt=(70, 46, 58), dark=(30, 18, 26), rough=.42), layer("hide", "tentz", base=(98, 74, 70), alt=(74, 50, 66), dark=(32, 20, 28), light=(150, 122, 100), rough=.30, spots=.6), layer("hide", "moss", base=(54, 60, 32), alt=(40, 44, 26), dark=(20, 24, 15), light=(92, 98, 54), rough=.9), layer("flesh", "wet")], None, cavity=.7, edge=.3)
layers("bract", [layer("horn", base=(96, 82, 54), tip=(70, 48, 36), rough=.8, u=2.)], None, cavity=.6); layers("hair", [layer("horn", base=(84, 56, 58), tip=(120, 100, 70), rough=.35)], None)
EX = [("vent", VENT[0][0], (1, -.5, .4), .28), ("under", (0, 0, -.55), (1, -.7, -.15), .42)]; HEAD = None
def view(L, tag, clay=False): look(L, (), None, [("side", (0, 0, -.50), (.1, -1, .02), 2.4), ("front", (0, 0, -.50), (1, -.5, .15), 2.4), ("rear", (0, 0, -.50), (-1, .5, .3), 2.4)] + EX, clay, 40, tag, human=False, ground=None, mats=tag != "low")
if STEP in ("clay", "hi"): view([HI] + PARTS, STEP, STEP == "clay"); (sys.exit() if STEP == "clay" or "only" in a_ else None); SIZE = min(SIZE, 512); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type in ("LIGHT", "CAMERA") or o.name.startswith("st_")]      # hi는 그림을 본 뒤 1024로 시험 굽기와 동작까지 이어 간다(only면 그림만)
finish(HI, B, 15000, SIZE, [(tuple(s + d * .06), .13, .5) for s, d, _, _ in VENT], (), {"Tent": 1.0})
view([bpy.data.objects["Mesh"]], "low"); animate()
