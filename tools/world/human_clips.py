"""사람 동작 자료. make(이름) → human_motion.M. 이름과 설명은 CLIPS, 푸는 방법은 human_motion.py.
손·발·총 자리는 m, 방향은 도. 손 자리는 '쉬는 자세로 서 있을 때의 좌표'로 적고 가슴을 따라간다(sp=1이면 세계 좌표)."""
import numpy as np
import human_motion as h
from human_motion import mocap, author, gunhold, armclear, add, calm, gait, mirror, mix, settle, softrot, drape, ground, fingers, legs, hands, still, pchip, sm, FPS
CLIPS = {}; _M = {}
def clip(loop=False, **info):
    def f(fn): CLIPS[fn.__name__] = (fn, dict(loop=loop, **info)); return fn
    return f
def make(n):
    if n not in _M: fn, i = CLIPS[n]; m = fn(); m.info["loop"] = i["loop"]; m.info.update({k: v for k, v in i.items() if k not in m.info}); _M[n] = m
    return _M[n]
def rng(a, b, sp=1.): n = int(round((b - a) / sp)); return a + (b - a) * np.arange(n + 1) / n
def cur(T, keys, loop=False): return pchip([a for a, _ in keys], [np.atleast_1d(np.asarray(v, float)) for _, v in keys], np.arange(T) / FPS, loop)
def fin(m, l=0., r=0.):
    for d, v in (("L", l), ("R", r)): v = np.full(m.T, float(v)); fingers(m, d, [q for q in ((1 - np.abs(v), "Relax"), (np.maximum(v, 0), "Fist"), (np.maximum(-v, 0), "Open")) if q[0].max() > 0])
    return m
def B(l, r=None, k="hand"):
    """왼손 값을 주면 양손 통로로(오른손은 거울상이 기본)."""
    l = tuple(l); r = tuple(r) if r is not None else (l[0], -l[1], l[2]); return {k + "L": l, k + "R": r}
def F(L=(0, .125, 0, 9, 0, 0), R=(0, -.125, 0, -9, 0, 0)): return dict(footL=L, footR=R)
def sway(C, u, L, duty=.6, side=.022, bob=.018, twist=5, roll=2.5, arm=.10, ph=0.):
    """식으로 만든 걸음의 몸: 디딘 발 쪽으로 실리고, 두 발이 닿을 때 가라앉고, 팔이 반대로 흔들린다."""
    a = 2 * np.pi * (u - duty / 2 - ph); s = np.cos(a); C["hip"][:, 1] += side * s; C["hip"][:, 2] += bob * np.cos(2 * a) - bob; C["hips"][:, 2] += -roll * s; C["hips"][:, 0] += twist * np.sin(a) * -1; C["chest"][:, 0] += twist * .8 * np.sin(a); C["chest"][:, 2] += roll * .5 * s; w = np.sin(a - .35)
    if arm: C["handL"][:, 0] += arm * w; C["handR"][:, 0] -= arm * w; C["handL"][:, 2] += np.abs(arm * w) * .25; C["handR"][:, 2] += np.abs(arm * w) * .25

# ---------- 서 있기 ----------
@clip(True, about="무게를 옮기며 서 있음")
def Idle(): return armclear(legs(fin(mocap("139_02", rng(56, 203, .85), True, look=.7), .05, .1), True))
@clip(True, about="좌우를 살핌")
def IdleLook():
    q = rng(5, 71, .95)[:-1]; m = mocap("111_28", np.concatenate([q, q, q, [5.]]), True, look=.8); T = m.T; add(m, chest=cur(T, [(0, (0, 0, 0)), (.7, (2, 0, 0)), (1.25, (16, 1, 0)), (2.5, (18, 2, 0)), (3.3, (-4, 0, 0)), (4.0, (-17, 0, 0)), (5.3, (-15, 3, 0)), (6.2, (0, 0, 0)), ((T - 1) / FPS, (0, 0, 0))]), head=cur(T, [(0, (0, 0, 0)), (.55, (6, 0, 0)), (.95, (34, -2, 0)), (1.7, (38, 4, 2)), (2.4, (30, -5, 0)), (2.9, (6, 2, 0)), (3.55, (-32, 0, -2)), (4.4, (-40, -4, 0)), (5.1, (-30, 9, 0)), (5.9, (-4, 2, 0)), ((T - 1) / FPS, (0, 0, 0))])); return armclear(legs(fin(m), True))
@clip(True, about="지쳐서 웅크린 채 숨을 몰아쉼")
def IdleTired():
    def hook(C, u): b = np.sin(2 * np.pi * 3 * u - 1.2); C["handL"][:, 2] += .010 * b; C["handR"][:, 2] += .010 * b; C["hip"][:, 2] += .004 * b
    k = dict(hip=(-.05, .035, -.055), hips=(4, 9, 2), chest=(3, 25, -2), head=(-3, 33, 2), **F((.03, .13, 0, 12, 0, 0), (-.05, -.14, 0, -16, 0, 0)), handL=(.22, .28, .845), handR=(.20, -.29, .85), spL=1, spR=1, hfL=(.05, -.05, -1), hfR=(.10, .05, -1), elL=(-.8, .5, -.2), elR=(-.8, -.5, -.2))
    return author(5.4, [(0, k), (1.6, dict(hip=(-.05, .03, -.06), head=(-6, 36, 3))), (2.9, dict(hip=(-.045, -.03, -.062), hips=(-3, 10, -2), chest=(-4, 27, 2), head=(6, 22, -2))), (4.2, dict(hip=(-.045, -.028, -.060), head=(3, 34, -2)))], True, 2.0, 4, breath=3, hook=hook)

# ---------- 걷기·달리기 ----------
@clip(True, about="무거운 걸음")
def Walk(): return armclear(legs(fin(mocap("17_08", rng(59, 114, 1.5), True, True, look=.8), .15, .15), True))
@clip(True, about="뒤로 걷기")
def WalkBack(): m = mocap("17_08", rng(59, 114, 1.25)[::-1], True, True, look=.8, back=True); add(m, chest=(0, 3, 0)); return armclear(legs(fin(m, .1, .1), True))
def _strafe(gun=False):
    L, v = .87, .62; F_, st = gait(L, (0, v), w=.205, duty=(.62, .62), lift=.055, heel=9, toe=3, turn=7, hold=(.02, -.03))
    def hook(C, u): sway(C, u, L, .62, .035, .014, 0, 2.5, 0); C["hips"][:, 0] += 7; C["chest"][:, 0] += 3; C["handL"][:, 1] += .012 * np.cos(2 * np.pi * u); C["handR"][:, 1] += .012 * np.cos(2 * np.pi * u)
    m = author(L, [(0, dict(hip=(-.02, 0, -.045), hips=(0, 4, 0), chest=(0, 9, 0), head=(4, 3, 0), handL=(.17, .335, 1.00), handR=(.17, -.335, 1.00), hfL=(.75, -.10, -.8), hfR=(.75, .10, -.8)))], True, .5, 2, feet=F_, hook=hook); m.info.update(speed=v, dir=(0, 1), steps=st); return m
@clip(True, about="왼쪽 옆걸음")
def StrafeL(): return _strafe()
@clip(True, about="오른쪽 옆걸음")
def StrafeR(): m = mirror(_strafe()); m.info.update(dir=(0, -1)); return m
@clip(True, about="달리기")
def Run(): return armclear(legs(fin(mocap("02_03", rng(8, 31, 1.), True, True, 1.6, .04, look=.8), .55, .55), True))
@clip(True, about="전력 질주")
def Sprint(): m = mocap("09_01", rng(2, 24, 1.1), True, True, 2.2, .045, look=.8); add(m, chest=(0, 6, 0), head=(0, -5, 0)); return armclear(legs(fin(m, .8, .8), True))
def _turn():
    L = 1.; F_, st = gait(L, yaw=90, w=.135, duty=(.66, .66), lift=.05, heel=12, toe=3, turn=9)
    def hook(C, u): sway(C, u, L, .66, .026, .010, 3, 2, .02)
    m = author(L, [(0, dict(hip=(0, 0, -.03), hips=(4, 1, 0), chest=(11, 4, 0), head=(24, 5, 0), handL=(.03, .31, .93), handR=(.09, -.30, .93)))], True, .4, 3, feet=F_, hook=hook); m.info.update(turn=90., steps=st); return m
@clip(True, about="제자리에서 왼쪽으로 돌기(몸을 초당 90도 돌릴 때 발이 맞는다)")
def TurnL(): return _turn()
@clip(True, about="제자리에서 오른쪽으로 돌기(초당 90도)")
def TurnR(): m = mirror(_turn()); m.info["turn"] = -90.; return m
CR = dict(hip=(-.06, 0, -.34), hips=(-6, 18, 0), chest=(-4, 30, 0), head=(0, 6, 0), footL=(.17, .14, 0, 10, 0, 0), footR=(-.20, -.15, 0, -14, 34, 0), handL=(.30, .20, 1.02), handR=(.27, -.22, 1.00), hfL=(.85, -.25, -.5), hfR=(.85, .25, -.5), hbL=(.2, .9, .4), hbR=(.2, -.9, .4))
@clip(True, about="웅크려 살핌")
def CrouchIdle(): return author(4., [(0, CR), (1.3, dict(head=(16, 4, 0), chest=(1, 30, 0))), (2.7, dict(head=(-15, 7, 0), chest=(-8, 31, 0)))], True, 1, 7)
@clip(True, about="웅크려 걷기")
def CrouchWalk():
    L, v = 1.1, .85; F_, st = gait(L, (v, 0), w=.12, duty=(.64, .64), lift=.075, heel=34, toe=8, cx=-.02)
    def hook(C, u): sway(C, u, L, .64, .024, .014, 7, 3, .07)
    m = author(L, [(0, dict(CR, hip=(-.05, 0, -.27), hips=(0, 20, 0), chest=(0, 32, 0), head=(0, 6, 0)))], True, .4, 8, feet=F_, hook=hook); m.info.update(speed=v, steps=st); return m
@clip(True, about="오른쪽 다리를 절며 옆구리를 짚고 걸음")
def Limp():
    L, v = 1.33, .62; F_, st = gait(L, (v, 0), duty=(.74, .50), phase=(0, .60), lift=.05, w=.12, heel=24, toe=9, turn=11); F_["R"][:, 2] *= .55
    def hook(C, u):
        a = 2 * np.pi * (u - .85); r = np.exp(3 * (np.cos(a) - 1)); l = np.cos(2 * np.pi * (u - .37)); C["hip"][:, 2] -= .035 * r; C["hip"][:, 1] += .032 * l; C["hips"][:, 2] += 5 * r - 1.5; C["chest"][:, 2] -= 5 * r; C["chest"][:, 1] += 5 * r; C["head"][:, 1] += 5 * np.roll(r[:-1], 2)[np.arange(len(r)) % (len(r) - 1)]; C["handL"][:, 0] += .10 * np.sin(2 * np.pi * (u - .70)); C["handL"][:, 1] += .03 * r; C["handL"][:, 2] += .02 * r
    m = author(L, [(0, dict(hip=(0, .01, -.045), hips=(-4, 7, 0), chest=(-6, 17, 3), head=(3, 18, 2), handR=(.24, -.10, 1.12), hfR=(.10, 1, -.30), hbR=(1, -.12, .25), elR=(-.7, -.9, -.4), handL=(.06, .32, .94)))], True, .5, 9, feet=F_, hook=hook); m.info.update(speed=v, steps=st); return m

# ---------- 뛰기 ----------
AIR = dict(hip=(.0, 0, .02), hips=(0, 6, 0), chest=(0, 12, 0), head=(0, 8, 0), footL=(.12, .13, .20, 6, 14, 0), footR=(-.10, -.14, .10, -8, 34, 0), handL=(.22, .44, 1.14), handR=(.16, -.46, 1.10), hfL=(.8, .35, -.45), hfR=(.8, -.35, -.45), elL=(-.8, .7, -.3), elR=(-.8, -.7, -.3), gL=-.4, gR=-.4)
@clip(about="뛰어오르기. leave에서 발이 땅을 떠난다", leave=.27)
def JumpStart(): return author(.43, [(0, F()), (.14, dict(hip=(-.05, 0, -.19), hips=(0, 16, 0), chest=(0, 30, 0), head=(0, 10, 0), handL=(-.16, .33, 1.02), handR=(-.16, -.33, 1.02), hfL=(-.2, .1, -1), hfR=(-.2, -.1, -1), footL=(0, .125, 0, 9, 0, 0), footR=(0, -.125, 0, -9, 0, 0))), (.27, dict(hip=(.03, 0, .035), hips=(0, 4, 0), chest=(0, 6, 0), head=(0, 0, 0), handL=(.24, .36, 1.22), handR=(.24, -.36, 1.22), footL=(.0, .125, .0, 9, 40, 0), footR=(-.0, -.125, 0, -9, 40, 0))), (.43, AIR)], amp=0)
@clip(True, about="공중에 떠 있음")
def JumpAir(): return author(1., [(0, AIR), (.33, dict(handL=(.20, .46, 1.18), handR=(.14, -.45, 1.07), footL=(.13, .13, .21, 6, 18, 0))), (.66, dict(handL=(.23, .43, 1.11), handR=(.18, -.47, 1.14), footR=(-.12, -.14, .12, -8, 38, 0)))], True, .8, 5)
@clip(about="내려앉기. 0초에 발이 닿는다", events=[(0., "thud")])
def JumpLand(): return author(.9, [(0, dict(AIR, hip=(0, 0, -.02), footL=(.06, .14, 0, 8, 10, 0), footR=(-.05, -.15, 0, -10, 14, 0))), (.07, dict(footL=(.06, .14, 0, 8, 0, 0), footR=(-.05, -.15, 0, -10, 0, 0), hip=(-.01, 0, -.13))), (.19, dict(hip=(-.07, 0, -.285), hips=(0, 24, 0), chest=(0, 42, 0), head=(0, 20, 0), handL=(.20, .36, .98), handR=(.18, -.38, .97))), (.30, dict(hip=(-.065, 0, -.27), chest=(0, 40, 0), head=(0, 14, 0))), (.68, dict(hip=(-.01, 0, -.03), hips=(0, 2, 0), chest=(0, 4, 0), head=(0, 4, 0), handL=(.07, .31, .935), handR=(.07, -.31, .935), hfL=(.25, 0, -1), hfR=(.25, 0, -1), gL=0, gR=0)), (.9, dict(hip=(0, 0, -.018), hips=(0, 0, 0), chest=(0, 2, 0), head=(0, 3, 0), handL=(.045, .295, .925), handR=(.045, -.295, .925), footL=(.06, .14, 0, 8, 0, 0), footR=(-.05, -.15, 0, -10, 0, 0)))], amp=.0)

# ---------- 총 ----------
ST = dict(footL=(.17, .13, 0, 6, 0, 0), footR=(-.17, -.15, 0, -34, 0, 0)); LOW = (.245, -.135, 1.225, 38, 30, 0); AIM = (.39, -.105, 1.455, 0, 0, 0)
def rifle(L, keys, loop, amp=1., seed=0, C0=None, hook=None, **kw):
    m = author(L, keys, loop, amp, seed, hook=hook, arms=""); return gunhold(m, m.C["gun"], m.C.get("gs", 0.), m.C["lw"][:, 0] if "lw" in m.C else None, m.C, **kw)
@clip(True, about="총을 낮춰 들고 경계")
def RifleIdle(): return rifle(4., [(0, dict(ST, hip=(-.01, 0, -.035), hips=(-14, 1, 0), chest=(-10, 6, 0), head=(4, 4, 0), gun=LOW)), (1.4, dict(head=(20, 3, 0), hip=(-.01, .02, -.038), gun=(.245, -.135, 1.215, 40, 31, 0))), (2.8, dict(head=(-14, 5, 0), hip=(-.01, -.015, -.036), gun=(.247, -.135, 1.232, 36, 29, 0)))], True, 1, 11)
AK = dict(ST, hip=(.02, 0, -.055), hips=(-26, 4, 0), chest=(-36, 10, 0), head=(-3, 13, 13), gun=AIM, gs=1); AE = dict(elR=(0, -1, -.6), elL=(0, .15, -1))
@clip(True, about="조준")
def RifleAim(): return rifle(3., [(0, AK), (1.1, dict(gun=(.39, -.104, 1.459, .3, -.3, 0))), (2.1, dict(gun=(.39, -.106, 1.452, -.3, .3, 0)))], True, .45, 12, **AE)
@clip(about="한 발 쏘기(조준 자세에서 시작하고 끝난다)", hit=0., events=[(0., "flash")])
def RifleFire(): return rifle(.34, [(0, AK), (.04, dict(gun=(.363, -.106, 1.461, .5, -2.6, -1), chest=(-37, 8, 0), head=(-3, 11.5, 13))), (.12, dict(gun=(.378, -.105, 1.462, .2, -1.6, 0), chest=(-36.5, 9, 0))), (.22, dict(gun=(.389, -.105, 1.453, 0, .3, 0))), (.34, dict(AK))], False, 0, **AE)
RG = (.265, -.150, 1.275, 20, -16, 14)
@clip(about="탄창 갈기. mag_out, mag_in, bolt 순서", events=[(.62, "mag_out"), (1.62, "mag_in"), (2.12, "bolt")])
def RifleReload():
    MAG = (.12, .02, -.135)
    def hook(C, u):
        g = C["gun"]; p = g[:, :3] + h.mv(h.euler(g[:, 3:6]), np.array(MAG)); b = g[:, :3] + h.mv(h.euler(g[:, 3:6]), np.array([.06, .045, .105])); w, q = C["mw"], C["bw"]; C["handL"] = C["handL"] * (1 - w - q) + (p + [-.055, .035, -.055]) * w + (b + [-.09, .03, -.02]) * q
    U = dict(hfL=(.55, -.45, .70), hbL=(.25, .85, -.45)); D = dict(hfL=(.35, -.45, -.8), hbL=(.35, .9, 0)); H_ = dict(hfL=(.85, -.5, .1), hbL=(-.1, .55, .8))
    return rifle(2.7, [(0, dict(ST, hip=(-.01, 0, -.035), hips=(-14, 1, 0), chest=(-10, 6, 0), head=(4, 6, 0), gun=LOW, lw=1, mw=0, bw=0, gL=.4, handL=(.33, .12, 1.12), **U)), (.32, dict(gun=RG, head=(8, 24, 4), lw=.0, mw=.9)), (.45, dict(mw=1, lw=0, gL=.6, **U)), (.62, dict(mw=1, gun=(.262, -.15, 1.280, 20, -18, 16), gL=.65)), (.82, dict(mw=.15, handL=(.24, .24, 1.06))), (1.02, dict(mw=0, handL=(.10, .245, 1.00), gL=.1, chest=(-6, 9, 0), head=(16, 28, 4), **D)), (1.16, dict(handL=(.09, .245, .99), gL=.6, mw=0, **D)), (1.42, dict(mw=.86, head=(8, 25, 4), **U)), (1.62, dict(mw=1, gun=(.262, -.15, 1.292, 20, -17, 14), gL=.6)), (1.72, dict(mw=1, bw=0, gun=RG, gL=.3)), (1.98, dict(mw=0, bw=1, gL=.35, gun=(.262, -.15, 1.27, 18, -8, 4), **H_)), (2.12, dict(bw=.9, handL=(.02, .12, 1.36), gL=.5, head=(4, 14, 2))), (2.25, dict(bw=.35, lw=.1, mw=0, handL=(.25, .15, 1.22))), (2.45, dict(lw=1, bw=0)), (2.7, dict(gun=LOW, chest=(-10, 6, 0), head=(4, 4, 0), lw=1, **U))], False, .3, 13, hook=hook, gripL="RifleL")
def _carrygun(src, g, k, wob, seed=1):
    m = make(src).copy(); calm(m, ("Chest", "UpperChest"), k); T = m.T; u = np.linspace(0, 1, T); s = 2 * np.pi * u; G = np.tile(np.asarray(g, float), (T, 1)); G[:, 0] += wob * .4 * np.sin(2 * s); G[:, 1] += wob * np.sin(s + 1); G[:, 2] += wob * .9 * np.sin(2 * s + .6); G[:, 3] += wob * 150 * np.sin(s + .6); G[:, 4] += wob * 120 * np.sin(2 * s); return m, G
@clip(True, about="총을 들고 걷기")
def RifleWalk(): m, G = _carrygun("Walk", (.25, -.135, 1.235, 32, 24, 0), .6, .008); return gunhold(m, G)
@clip(True, about="총을 가슴 앞에 비껴 들고 달리기")
def RifleRun(): m, G = _carrygun("Run", (.245, -.165, 1.175, 52, -26, 0), .55, .016); return gunhold(m, G)

# ---------- 맨손 싸움 ----------
def guard(m, a=14):
    """두꺼운 가슴판에 팔뚝이 묻히지 않게 팔꿈치를 앞으로 든다."""
    for d in "LR": m.turn("UpperArm_" + d, h.aa(m.g("UpperChest")[:, :, 1], np.full(m.T, -np.radians(a))))
    return m
def peak(m, d): q = m.fk()[:, h.K.i["Hand_" + d], 0] - m.hip[:, 0]; return round(float(q.argmax()) / FPS, 3)
@clip(about="왼손 지르기")
def PunchL(): m = mocap("143_23", rng(4, 30, 1.), look=0., wrist=.3); m = armclear(guard(legs(fin(m, 1, 1), True))); m.info["hit"] = peak(m, "L"); return m
@clip(about="오른손 지르기")
def PunchR(): m = mocap("143_23", rng(64, 93, 1.), look=0., wrist=.3); m = armclear(guard(legs(fin(m, 1, 1), True))); m.info["hit"] = peak(m, "R"); return m
@clip(True, about="두 팔로 얼굴을 막음")
def Block(): return author(2., [(0, dict(footL=(.15, .13, 0, 2, 0, 0), footR=(-.17, -.15, 0, -36, 0, 0), hip=(-.02, 0, -.085), hips=(-22, 6, 0), chest=(-14, 16, 0), head=(0, 16, 0), handL=(.315, .075, 1.575), handR=(.265, -.095, 1.565), hfL=(-.15, -.28, 1), hfR=(-.15, .28, 1), hbL=(1, .45, .2), hbR=(1, -.45, .2), elL=(.25, .55, -1), elR=(.15, -.6, -1), gL=1, gR=1)), (.9, dict(handL=(.315, .07, 1.565), hip=(-.02, .012, -.09)))], True, .8, 15)

# ---------- 맞기·쓰러지기·일어나기 ----------
N = dict(F(), hip=(0, 0, -.018), hips=(0, 0, 0), chest=(0, 2, 0), head=(0, 3, 0), handL=(.045, .295, .925), handR=(.045, -.295, .925), hfL=(.22, 0, -1), hfR=(.22, 0, -1), elL=(-.75, .55, -.35), elR=(-.75, -.55, -.35), gL=0, gR=0)
@clip(about="앞에서 맞아 뒤로 밀림", hit=0.)
def HitFront(): return author(.9, [(0, N), (.07, dict(hip=(-.035, 0, -.03), hips=(4, -5, 0), chest=(12, -13, 3), head=(4, 12, 0), handL=(.18, .34, 1.02), handR=(.15, -.37, 1.02), footR=(0, -.125, 0, -9, 0, 0))), (.17, dict(hip=(-.095, -.01, -.06), hips=(6, -7, 0), chest=(16, -11, 4), head=(10, -12, 3), handL=(.27, .36, 1.12), handR=(.24, -.40, 1.10), footR=(-.12, -.14, .05, -18, 18, 0), elL=(-.6, .8, -.3), elR=(-.6, -.8, -.3))), (.27, dict(footR=(-.23, -.16, 0, -26, 0, 0), hip=(-.125, -.015, -.085))), (.40, dict(hip=(-.12, -.01, -.085), hips=(2, 2, 0), chest=(5, 9, 1), head=(3, 10, 0), handL=(.17, .33, .99), handR=(.12, -.34, .97), footR=(-.23, -.16, 0, -26, 0, 0))), (.56, dict(footR=(-.23, -.16, 0, -26, 0, 0))), (.70, dict(footR=(-.10, -.14, .045, -16, 12, 0), hip=(-.03, .02, -.035), hips=(0, 1, 0), chest=(1, 5, 0), head=(0, 4, 0))), (.82, dict(footR=N["footR"])), (.9, N)], amp=0)
@clip(about="뒤에서 맞아 앞으로 밀림", hit=0.)
def HitBack(): return author(.95, [(0, N), (.07, dict(hip=(.05, 0, -.03), hips=(0, -4, 0), chest=(-6, -9, 0), head=(0, -16, 0), handL=(-.12, .37, .99), handR=(-.12, -.37, .99), footL=N["footL"])), (.20, dict(hip=(.12, .01, -.075), hips=(-4, 10, 0), chest=(-8, 20, -3), head=(-3, 0, 0), footL=(.17, .13, .05, 8, -6, 0), handL=(.10, .42, 1.06), handR=(.02, -.44, 1.05), elL=(-.7, .8, -.2), elR=(-.7, -.8, -.2))), (.29, dict(footL=(.27, .13, 0, 8, 0, 0), hip=(.15, .015, -.105))), (.42, dict(hip=(.145, .01, -.11), hips=(-2, 14, 0), chest=(-3, 27, 0), head=(0, 22, 0), handL=(.15, .35, .98), handR=(.10, -.36, .97), footL=(.27, .13, 0, 8, 0, 0))), (.60, dict(footL=(.27, .13, 0, 8, 0, 0))), (.75, dict(footL=(.12, .13, .045, 8, 10, 0), hip=(.04, -.02, -.04), hips=(0, 3, 0), chest=(0, 8, 0), head=(0, 6, 0))), (.86, dict(footL=N["footL"])), (.95, N)], amp=0)
UPK = dict(knL=(.1, .25, 1), knR=(.1, -.25, 1))
@clip(about="앞에서 맞고 뒤로 넘어져 등으로 누움(끝 자세 유지)", hit=0., events=[(.80, "thud"), (1.02, "thud")])
def DeathFront():
    W = dict(spL=1, spR=1)
    m = author(2.1, [(0, dict(N, spL=0, spR=0, knL=(1, .15, 0), knR=(1, -.15, 0))), (.08, dict(hip=(-.05, 0, -.03), hips=(5, -6, 0), chest=(15, -16, 4), head=(6, 10, 0), handL=(.20, .36, 1.05), handR=(.16, -.40, 1.05), footR=N["footR"])), (.22, dict(footR=(-.16, -.16, .06, -16, 14, 0), hip=(-.14, 0, -.07), head=(10, -14, 0))), (.34, dict(footR=(-.32, -.19, 0, -24, 0, 0), footL=(0, .125, 0, 9, 0, 0), hip=(-.22, -.01, -.13), hips=(6, -10, 0), chest=(16, -14, 5), head=(10, -8, 4), handL=(.38, .30, 1.20), handR=(.30, -.44, 1.18), elL=(-1, .5, -.3), elR=(-1, -.5, -.3), spL=0, spR=0)),
        (.58, dict(hip=(-.40, -.02, -.40), hips=(6, -20, 0), chest=(14, -14, 4), head=(8, 4, 2), footL=(.03, .14, .0, 12, -10, 0), footR=(-.30, -.20, 0, -26, 0, 0), knL=(.8, .35, .5), knR=(.8, -.5, .4), spL=0, spR=0, handL=(.16, .58, 1.25), handR=(.12, -.60, 1.22), hfL=(0, .8, -.6), hfR=(0, -.8, -.6), hbL=(-.6, .5, .6), hbR=(-.6, -.5, .6))), (.80, dict(hip=(-.56, -.02, -.80), hips=(4, -42, 0), chest=(10, -34, 5), head=(6, -14, 4), footL=(.10, .16, .02, 16, -30, 0), footR=(-.10, -.24, .02, -34, -20, 0), handL=(-.45, .56, .40), handR=(-.62, -.58, .30), hfL=(-.4, .9, -.1), hfR=(-.5, -.8, -.1), hbL=(-.1, .1, -1), hbR=(-.1, -.1, -1), **W)),
        (1.02, dict(hip=(-.58, -.01, -.835), hips=(3, -84, 0), chest=(8, -80, 4), head=(8, -62, 6), footL=(.16, .19, .07, 20, -50, 0), footR=(-.05, -.28, .02, -40, -34, 0), handL=(-1.00, .62, .16), handR=(-1.10, -.60, .12))), (1.12, dict(chest=(8, -88, 4), head=(10, -88, 8), hips=(3, -82, 0))), (1.24, dict(chest=(8, -85, 4), head=(10, -80, 6), ht=(8, 0, 0))), (1.42, dict(hip=(-.58, -.01, -.835), hips=(3, -90, 0), chest=(7, -90, 3), head=(9, -88, 4), ht=(26, 0, 0), footL=(.235, .21, 0, 26, -72, 0), footR=(.05, -.34, 0, -52, -62, 0), knL=(.2, .45, 1), knR=(.1, -1, .8), handL=(-.95, .66, .06), handR=(-1.18, -.62, .06))), (2.1, dict(head=(9, -88, 4), ht=(48, 0, 0), footL=(.245, .22, 0, 34, -72, 0), footR=(.06, -.36, 0, -60, -62, 0), knR=(.1, -1, .45), hfL=(-.3, 1, -.03), hfR=(-.75, -.7, -.03), hbL=(.05, .1, -1), hbR=(0, .1, -1), handL=(-.95, .67, .05), handR=(-1.18, -.63, .05), gL=.05, gR=.1))], amp=0)
    t = np.arange(m.T) / FPS; return settle(drape(softrot(softrot(m, 1.), 2.2, "Shoulder UpperArm LowerArm Hand"), sm(.8, 1.25, t)), 1.5, sm(.95, 1.3, t))
@clip(about="뒤에서 맞고 무릎을 꿇은 뒤 앞으로 엎어짐(끝 자세 유지)", hit=0., events=[(.66, "thud"), (1.24, "thud")])
def DeathBack():
    m = author(2.2, [(0, dict(N, spL=0, spR=0, knL=(1, .15, 0), knR=(1, -.15, 0))), (.08, dict(hip=(.05, 0, -.03), hips=(0, -7, 0), chest=(-6, -14, 0), head=(0, -20, 0), handL=(-.10, .40, 1.03), handR=(-.12, -.40, 1.02), footL=N["footL"])), (.26, dict(footL=(.17, .13, 0, 10, 0, 0), hip=(.14, 0, -.15), hips=(-3, 2, 0), chest=(-6, 4, -3), head=(-4, 0, 0), handL=(.12, .40, 1.06), handR=(.04, -.42, 1.02))), (.48, dict(footL=(.10, .13, 0, 10, 26, 0), footR=(-.06, -.13, 0, -9, 34, 0), hip=(.22, 0, -.30))),
        (.66, dict(hip=(.20, 0, -.455), hips=(-2, 4, 0), chest=(-4, 14, -3), head=(-3, 26, 0), footL=(-.12, .13, 0, 6, 62, 0), footR=(-.20, -.13, 0, -6, 66, 0), handL=(.10, .34, .98), handR=(.08, -.34, .96), knL=(1, .12, -.3), knR=(1, -.12, -.3))), (.90, dict(hip=(.24, 0, -.47), hips=(-2, 12, 0), chest=(-4, 26, -4), head=(-4, 40, 4), footL=(-.17, .13, 0, 4, 78, 0), footR=(-.23, -.13, 0, -4, 80, 0), spL=0, spR=0, handL=(.16, .30, .97), handR=(.12, -.32, .95))), (1.08, dict(hip=(.36, 0, -.60), hips=(-2, 48, 0), chest=(-3, 60, -3), head=(-4, 54, 8), spL=1, spR=1, handL=(.92, .36, .16), handR=(.74, -.42, .20), elL=(-.4, 1, .1), elR=(-.4, -1, .1))),
        (1.24, dict(hip=(.46, 0, -.83), hips=(-2, 86, 0), chest=(-3, 88, 0), head=(-4, 70, 0), ht=(24, 0, 0), footL=(-.58, .15, .02, 8, 115, 0), footR=(-.60, -.16, .02, -8, 115, 0), elL=(-.3, 1, 0), elR=(-.3, -1, 0))), (1.36, dict(hips=(-2, 84, 0), chest=(-3, 86, 0), head=(-4, 80, 0), ht=(42, 0, 0))), (1.6, dict(hip=(.46, 0, -.83), hips=(-2, 90, 0), chest=(-3, 90, 0), head=(-4, 85, 0), ht=(60, 0, 0), handL=(1.10, .40, .06), handR=(.42, -.44, .06))), (2.2, dict(hip=(.46, 0, -.83), head=(-4, 86, 0), ht=(66, 0, 0), footL=(-.63, .16, 0, 14, 128, 0), footR=(-.66, -.18, 0, -18, 128, 0), handL=(1.10, .41, .05), handR=(.40, -.45, .05), hfL=(1, -.15, -.03), hfR=(-1, -.10, -.03), hbL=(0, .1, 1), hbR=(0, -.1, -1), knL=(.1, .3, -1), knR=(.1, -.4, -1), gR=.1))], amp=0)
    t = np.arange(m.T) / FPS; return settle(drape(m, sm(1.0, 1.4, t)), 1.5, sm(1.1, 1.45, t))
def _rise():
    q = [(404, 380, 12), (380, 262, 34), (262, 200, 24), (200, 120, 48), (120, 62, 44), (62, 2, 34)]; t = np.concatenate([np.linspace(a, b, n + 1)[:-1] for a, b, n in q] + [[2.] * 6]); t = h.smooth(t, 3); f = h_floor(); m = mocap("111_12", t, floor=f); x = (m.g("UpperChest") + m.g("Hips"))[-1, :, 0]; m = mocap("111_12", t, floor=f, yawfix=-np.degrees(np.arctan2(x[1], x[0]))); s = m.hip[-1, :2] - h.K.h("Hips")[:2]; m.hip[:, :2] -= s
    for d in "LR":
        m.foot[d][:, :2] -= s; F_ = m.g("Foot_" + d); S = m.g("LowerLeg_" + d); r = h.quat(h.tr(S) @ F_); a = 2 * np.degrees(np.arccos(np.clip(np.abs(r[:, 0]), 0, 1))); w = np.minimum(1, 48 / np.maximum(a, 1)); m.turn("Foot_" + d, h.rlerp(S, F_, w) @ h.tr(F_))         # 발목이 48도 넘게 꺾이지 않게
    softrot(softrot(fin(m, -.1, -.1), 1.3), 3., "Foot Toe Hand"); e = author((m.T - 1) / FPS, [(0, dict(N, footL=tuple(m.foot["L"][-1] * [1, 1, 0, 1, 0, 0]), footR=tuple(m.foot["R"][-1] * [1, 1, 0, 1, 0, 0])))], amp=0); t = np.arange(m.T); return ground(mix(drape(m, 1 - sm(14, 48, t)), e, sm(m.T - 28, m.T - 2, t)), 2.)
def h_floor():
    D = h.load("111_12"); return float(np.percentile(np.minimum(D["P"][:20, D["i"]["ltoes"], 2], D["P"][:20, D["i"]["rtoes"], 2]), 20)) - .02
@clip(about="누운 자리에서 일어나기(Downed에서 이어진다)")
def GetUp(): return _rise()
@clip(True, about="쓰러져 움직이지 못하고 누워 숨 쉼. 살릴 수 있는 상태")
def Downed():
    a = make("GetUp"); m = still(a, 0, 109); u = np.linspace(0, 1, 109); b = np.sin(2 * np.pi * 2 * u); z = 0 * b; side = 1.; add(m, chest=np.stack([z, side * 1.6 * b, z], 1), head=np.stack([z, z, 9 * np.sin(2 * np.pi * u) ** 3], 1)); return m

# ---------- 일하기 ----------
@clip(True, about="콘솔 조작(판 높이 약 0.95m, 앞으로 0.45m)")
def WorkStand():
    P = dict(hfL=(1, -.12, -.30), hfR=(1, .12, -.30), hbL=(.28, .10, 1), hbR=(.28, -.10, 1), elL=(-.5, .75, -.6), elR=(-.5, -.75, -.6), spL=1, spR=1, gL=-.3, gR=-.2); t = lambda x, y, z=1.045: (x, y, z)
    return author(5., [(0, dict(P, footL=(.03, .13, 0, 8, 0, 0), footR=(-.05, -.14, 0, -12, 0, 0), hip=(.0, .015, -.03), hips=(0, 4, 0), chest=(0, 13, 0), head=(3, 27, 0), handL=t(.36, .17), handR=t(.35, -.15))), (.35, dict(handR=t(.40, -.09, 1.075))), (.48, dict(handR=t(.405, -.09, 1.035))), (.62, dict(handR=t(.40, -.10, 1.07))), (.85, dict(handR=t(.38, -.17, 1.035), head=(-6, 28, 0))), (1.0, dict(handR=t(.38, -.17, 1.07), handL=t(.36, .17))), (1.45, dict(handL=t(.41, .11, 1.065), head=(8, 26, 0))), (1.9, dict(handL=t(.41, .24, 1.05), handR=t(.35, -.16), head=(12, 26, 0), hip=(0, .025, -.03))), (2.3, dict(handL=t(.37, .20), head=(2, 6, 0), chest=(2, 9, 0))), (3.1, dict(head=(-10, 4, 0), handR=t(.35, -.16), hip=(0, -.015, -.032))), (3.5, dict(handR=t(.42, -.20, 1.08), head=(-7, 25, 0), chest=(-3, 13, 0))), (3.65, dict(handR=t(.425, -.20, 1.035))), (3.85, dict(handR=t(.41, -.13, 1.07))), (4.0, dict(handR=t(.41, -.13, 1.035))), (4.3, dict(handR=t(.39, -.13, 1.065), handL=t(.36, .18)))], True, .7, 21)
KN = dict(footL=(.20, .16, 0, 12, 0, 0), footR=(-.36, -.13, 0, -6, 74, 0), knL=(1, .22, .3), knR=(1, -.18, -.4))
@clip(True, about="한쪽 무릎을 꿇고 바닥을 고침(앞으로 0.5m)")
def WorkKneel():
    return author(4., [(0, dict(KN, hip=(-.13, -.02, -.585), hips=(-4, 26, 0), chest=(-6, 50, 0), head=(-2, 56, 0), spL=1, spR=1, handL=(.36, .10, .17), handR=(.40, -.12, .20), hfL=(.75, -.45, -.55), hfR=(.70, .30, -.65), hbL=(.35, .55, .75), hbR=(.45, -.55, .70), elL=(-.3, 1, .2), elR=(-.3, -1, .3), gL=.25, gR=.75)), (.45, dict(handR=(.44, -.03, .19), hbR=(.45, -.10, .9), chest=(-1, 51, 0))), (.85, dict(handR=(.38, -.16, .22), hbR=(.40, -.75, .55), chest=(-8, 49, 0))), (1.3, dict(handR=(.44, -.03, .19), hbR=(.45, -.10, .9), chest=(-1, 51, 0))), (1.7, dict(handR=(.38, -.16, .22), hbR=(.40, -.75, .55), chest=(-8, 49, 0), handL=(.36, .10, .17))), (2.2, dict(handR=(.34, -.17, .24), handL=(.41, .05, .18), head=(6, 50, 6), chest=(-5, 45, 0))), (2.9, dict(handR=(.35, -.16, .22), handL=(.39, .13, .17), head=(-6, 58, -4), chest=(-5, 50, 0))), (3.4, dict(handR=(.44, -.05, .18), hbR=(.45, -.2, .9)))], True, .7, 22)
@clip(True, about="무릎을 꿇고 용접(앞으로 0.8m, 높이 0.7m). 오른손 용접기, 왼손 받침", events=[(0., "spark")])
def Weld():
    m = author(4., [(0, dict(KN, hip=(-.10, -.01, -.44), hips=(-8, 10, 0), chest=(-14, 24, 0), head=(-4, 30, 0), gs=1, gun=(.40, -.10, .86, 6, 22, 0))), (.8, dict(gun=(.405, -.085, .855, 9, 23, 0))), (1.6, dict(gun=(.40, -.07, .862, 12, 22, 2), chest=(-12, 25, 0))), (2.0, dict(gun=(.385, -.075, .885, 11, 17, 2), head=(-2, 27, 0))), (2.5, dict(gun=(.385, -.12, .885, 1, 17, 0), head=(-6, 32, 6), chest=(-15, 23, 0))), (2.9, dict(gun=(.40, -.115, .858, 2, 23, 0), head=(-6, 31, 3)))], True, .5, 23, arms=""); u = np.linspace(0, 1, m.T); G = m.C["gun"].copy(); G[:, 1] += .0035 * np.sin(2 * np.pi * 9 * u); G[:, 2] += .0025 * np.sin(2 * np.pi * 9 * u + 1.2); return gunhold(m, G, 1., grip="RifleR", sup=np.array([.105, .035, .0]), elL=(-.1, .8, -.7), elR=(-.5, -.8, -.6))
@clip(True, about="오른손 도끼·곡괭이로 내려치기(앞으로 0.9m)", hit=.70, events=[(.70, "thud")])
def MineSwing():
    S = dict(footL=(.20, .14, 0, 8, 0, 0), footR=(-.20, -.16, 0, -30, 0, 0))
    m = author(1.6, [(0, dict(S, hip=(-.02, 0, -.06), hips=(-12, 4, 0), chest=(-10, 12, 0), head=(0, 12, 0), gun=(.30, -.19, 1.20, 4, 12, 0), handL=(.24, .30, 1.10), hfL=(.8, -.1, -.45), gL=.3)), (.30, dict(hip=(-.07, -.02, -.055), hips=(-26, -2, 0), chest=(-40, -2, 5), head=(-6, 8, 0), gun=(.10, -.36, 1.50, -10, -55, 10), handL=(.36, .20, 1.28))), (.50, dict(hip=(-.08, -.03, -.05), hips=(-30, -5, 0), chest=(-50, -9, 7), head=(-6, 10, 0), gun=(-.02, -.31, 1.66, -8, -88, 6), handL=(.40, .16, 1.34))), (.62, dict(hip=(.02, .01, -.09), hips=(-10, 8, 0), chest=(-16, 16, 0), gun=(.34, -.20, 1.60, 2, -5, 0), handL=(.18, .34, 1.18))), (.70, dict(hip=(.05, .03, -.14), hips=(4, 16, 0), chest=(12, 34, -4), head=(4, 24, 0), gun=(.45, -.09, 1.22, 6, 68, 0), handL=(-.04, .40, 1.05))), (.78, dict(gun=(.44, -.09, 1.20, 6, 64, 0), chest=(13, 36, -4), hip=(.05, .03, -.15))), (.98, dict(gun=(.44, -.09, 1.21, 6, 70, 0), chest=(12, 34, -4), hip=(.045, .03, -.145))), (1.2, dict(gun=(.38, -.15, 1.20, 4, 38, 0), chest=(2, 22, -1), hip=(.0, .01, -.09), handL=(.10, .35, 1.06)))], True, .4, 24, arms="")
    hands(m, m.C, "L"); return gunhold(m, m.C["gun"], 0., grip="Grip", hands_="R", elR=(-.5, -.9, -.35))
BX = dict(handL=(.285, .245, 1.00), handR=(.285, -.245, 1.00), hfL=(1, -.16, .12), hfR=(1, .16, .12), hbL=(.05, .75, -.65), hbR=(.05, -.75, -.65), elL=(-.6, .6, -.6), elR=(-.6, -.6, -.6), gL=-.2, gR=-.2)
@clip(True, about="상자를 앞에 안고 서 있음(상자 폭 0.46m, 가운데 앞 0.42m, 높이 1.05m)")
def Carry(): return author(3.6, [(0, dict(BX, footL=(.02, .15, 0, 11, 0, 0), footR=(-.03, -.15, 0, -12, 0, 0), hip=(.035, .01, -.04), hips=(0, -3, 0), chest=(0, -5, 0), head=(0, 6, 0))), (1.8, dict(hip=(.035, -.014, -.044), handL=(.285, .245, .992), handR=(.285, -.245, .992)))], True, 1, 25)
@clip(True, about="상자를 안고 걷기")
def CarryWalk():
    m = make("Walk"); n = int(round((m.T - 1) * 1.12)); q = mocap("17_08", rng(59, 114, 55 / n), True, True, look=.8); calm(q, ("Chest", "UpperChest"), .6); add(q, chest=(0, -7, 0), head=(0, 4, 0)); q.hip[:, 2] -= .012; legs(q, True); T = q.T; C = h.track([(0, BX)], T, True); s = 2 * np.pi * np.linspace(0, 1, T); z = .007 * np.sin(2 * s + .5)
    for d in "LR": C["hand" + d][:, 2] += z
    return hands(q, C)

# ---------- 앉기·눕기·깨어나기 ----------
SEAT = dict(hip=(-.375, 0, -.225), hips=(0, -7, 0), chest=(0, 1, 0), head=(0, 6, 0), footL=(.08, .14, 0, 9, 0, 0), footR=(.05, -.15, 0, -11, 0, 0), spL=1, spR=1, handL=(-.10, .165, .775), handR=(-.12, -.175, .775), hfL=(1, -.18, -.30), hfR=(1, .18, -.30), hbL=(.28, .30, 1), hbR=(.28, -.30, 1), elL=(-.7, .8, -.3), elR=(-.7, -.8, -.3), gL=-.1, gR=-.1)
@clip(about="뒤의 의자(앉는 면 높이 0.61m, 의자 가운데가 0.38m 뒤)에 앉기")
def Sit():
    m = author(1.7, [(0, dict(N, footL=(.02, .14, 0, 9, 0, 0), footR=(.0, -.15, 0, -11, 0, 0), spL=0, spR=0)), (.35, dict(hip=(-.07, 0, -.06), hips=(0, 12, 0), chest=(4, 18, 0), head=(12, 24, 0), handL=(.05, .31, .94), handR=(.04, -.31, .94))), (.85, dict(hip=(-.27, 0, -.20), hips=(0, 24, 0), chest=(2, 38, 0), head=(4, 24, 0), spL=.6, spR=.6, handL=(.02, .22, .80), handR=(.0, -.23, .80), hfL=(.8, -.1, -.6), hfR=(.8, .1, -.6))), (1.08, dict(hip=(-.355, 0, -.232), hips=(0, 12, 0), chest=(0, 30, 0), handL=(-.02, .175, .79), handR=(-.04, -.18, .79), spL=1, spR=1)), (1.7, dict(SEAT))], amp=0)
    f = m.foot; return m
SITF = dict(footL=(.02, .14, 0, 9, 0, 0), footR=(.0, -.15, 0, -11, 0, 0))
SEAT.update(SITF)
@clip(True, about="의자에 앉아 있음")
def SitIdle(): return author(5.2, [(0, SEAT), (1.6, dict(head=(14, 8, 0), chest=(3, 2, 0), handR=(-.115, -.172, .776))), (3.3, dict(head=(-9, 14, 0), chest=(-2, 3, 0), hip=(-.375, .006, -.225)))], True, 1, 31)
CY = dict(F((.0, .12, .0, 12, 0, 0), (-.01, -.12, .0, -14, 0, 0)), hip=(-.01, 0, -.012), hips=(0, -2, 0), chest=(0, -1, 1), head=(3, 17, 5), handL=(.13, .235, .945), handR=(.12, -.24, .94), hfL=(.35, -.30, -1), hfR=(.35, .30, -1), hbL=(.75, .65, .1), hbR=(.75, -.65, .1), elL=(-.6, .75, -.3), elR=(-.6, -.75, -.3), gL=.1, gR=.1)
@clip(True, about="동면 자세. 세워 둔 캡슐에 등을 기대고 힘을 뺀 채 선다. 90도 눕혀도 쓸 수 있다")
def LieCryo(): return author(6., [(0, CY)], True, .25, 33, breath=1)
@clip(about="동면에서 깨어남: 손가락, 고개, 짚기, 무릎 짚고 숨 고르기, 일어서기")
def WakeCryo():
    HK = dict(spL=1, spR=1, handL=(.205, .165, .665), handR=(.195, -.17, .66), hfL=(.35, -.25, -1), hfR=(.35, .25, -1), hbL=(.9, .4, .3), hbR=(.9, -.4, .3), elL=(-.3, 1, .1), elR=(-.3, -1, .1), gL=.1, gR=.1)
    def hook(C, u): t = u * 6.2; C["gR"][:, 0] += .30 * np.exp(-((t - .45) / .10) ** 2) + .25 * np.exp(-((t - .75) / .09) ** 2); w = sm(2.9, 3.4, t) * (1 - sm(4.4, 5.0, t)); C["chest"][:, 1] += 3 * w * np.sin(2 * np.pi * 1.1 * t); C["hip"][:, 2] += .005 * w * np.sin(2 * np.pi * 1.1 * t)
    return author(6.2, [(0, dict(CY, spL=0, spR=0)), (.7, dict(head=(3, 18, 5), chest=(0, -1, 1))), (1.15, dict(head=(8, 4, -6), chest=(3, -4, -1), hip=(-.01, 0, -.026))), (1.5, dict(head=(2, -4, 3), handR=(.12, -.24, .94), handL=(.13, .235, .945), footL=(.0, .12, 0, 12, 0, 0), footR=(-.01, -.12, 0, -14, 0, 0))), (1.95, dict(handR=(.36, -.27, 1.38), hfR=(.8, -.05, .6), hbR=(-.6, -.1, .8), gR=-.5, gL=.2, head=(-14, 6, 0), chest=(-5, 2, 0), hip=(.02, -.015, -.035), footL=(.0, .12, 0, 10, 0, 0), footR=(-.01, -.12, 0, -12, 0, 0), elR=(-.2, -.8, -.8))), (2.35, dict(handR=(.38, -.28, 1.36), head=(4, 18, 0), chest=(0, 10, 0), handL=(.20, .30, 1.06), hfL=(.6, 0, -.8), spL=0, spR=0, hip=(.03, .02, -.07))), (2.85, dict(hip=(-.08, .01, -.13), hips=(0, 24, 0), chest=(2, 46, 2), head=(3, 58, 4), handR=(.22, -.2, .72), spL=.9, spR=.8)), (3.2, dict(HK, hip=(-.11, 0, -.165), hips=(0, 30, 0), chest=(0, 56, 0), head=(0, 66, 2))), (4.4, dict(HK, hip=(-.11, .01, -.16), hips=(0, 30, 0), chest=(-2, 54, 0), head=(-4, 50, -3))), (4.85, dict(head=(-3, 34, 0), chest=(-1, 40, 0), hips=(0, 20, 0), hip=(-.07, .01, -.10), spL=.55, spR=.55, handL=(.17, .24, .80), handR=(.16, -.25, .80), hfR=(.35, .2, -1), hbR=(.6, -.8, .2))), (5.5, dict(hip=(-.005, 0, -.022), hips=(0, 1, 0), chest=(1, 1, 0), head=(6, -3, 0), spL=0, spR=0, handL=(.06, .31, .93), handR=(.05, -.31, .93), hfL=(.25, 0, -1), hfR=(.25, 0, -1))), (6.2, dict({k: v for k, v in N.items() if "foot" not in k}, footL=(.0, .12, 0, 10, 0, 0), footR=(-.01, -.12, 0, -12, 0, 0)))], amp=.4, seed=34, hook=hook)

# ---------- 몸짓 ----------
S0 = dict(footL=(.02, .13, 0, 10, 0, 0), footR=(-.03, -.13, 0, -13, 0, 0), hip=(0, .012, -.022))
@clip(about="오른손을 들어 흔듦")
def Wave():
    W = dict(hfR=(.05, -.05, 1), hbR=(-1, -.15, 0), elR=(.1, -.55, -1), gR=-.8); a = lambda y, r: dict(handR=(.21, y, 1.665), hfR=(.05, r, 1))
    return author(2.4, [(0, dict(N, **S0)), (.40, dict(W, handR=(.24, -.40, 1.54), head=(-4, 0, 3), chest=(-4, 0, 3), hip=(0, .028, -.024))), (.62, a(-.44, -.35)), (.86, a(-.35, .22)), (1.10, a(-.45, -.38)), (1.34, a(-.35, .22)), (1.58, dict(a(-.42, -.25), head=(-3, 1, 2), chest=(-3, 1, 2), hbR=(-1, -.15, 0), elR=(.1, -.55, -1), gR=-.7)), (2.1, dict(handR=(.09, -.33, 1.0), hfR=(.4, 0, -1), hbR=(.1, -1, .1), gR=0)), (2.4, dict(N, **S0))], amp=.5, seed=41)
@clip(about="오른손으로 앞을 가리킴", hit=.45)
def Point():
    P = dict(handR=(.545, -.165, 1.485), hfR=(1, .03, .03), hbR=(.0, -.35, 1), elR=(-.2, -.8, -.8), gwR=1)
    return author(2., [(0, dict(N, **S0, gwR=0)), (.22, dict(handR=(.20, -.30, 1.25), hfR=(.6, 0, .4), hbR=(-.2, -.8, .6), chest=(-6, 1, 0), gwR=.7)), (.45, dict(P, chest=(13, 5, 0), head=(-2, 3, 0), hip=(.03, .02, -.028))), (.58, dict(P, handR=(.530, -.168, 1.470))), (1.3, dict(P, handR=(.535, -.166, 1.478), chest=(12, 5, 0), hip=(.028, .02, -.027))), (1.72, dict(handR=(.10, -.32, 1.0), hfR=(.4, 0, -1), hbR=(.2, -1, .1), gwR=0)), (2., dict(N, **S0))], amp=.4, seed=42, grip=dict(R="Point"))
T1 = dict(S0, chest=(3, 3, 0), head=(0, 4, 0), handL=(.19, .27, 1.12), handR=(.22, -.25, 1.13), hfL=(1, -.25, .10), hfR=(1, .25, .10), hbL=(.05, .80, -.55), hbR=(.05, -.80, -.55), elL=(-.7, .6, -.5), elR=(-.7, -.6, -.5), gL=-.2, gR=-.2)
@clip(True, about="차분히 설명함(두 손을 펴 보임)")
def Talk1(): return author(4.6, [(0, T1), (.45, dict(handR=(.31, -.27, 1.22), hbR=(.0, -.55, -.85), head=(4, 7, -3), chest=(5, 4, 0))), (.75, dict(handR=(.30, -.29, 1.17), handL=(.19, .27, 1.12), head=(2, 2, -2))), (1.25, dict(handL=(.30, .30, 1.20), hbL=(0, .55, -.85), handR=(.29, -.29, 1.17), head=(-4, 6, 2), chest=(0, 5, 0), hip=(0, -.012, -.024))), (1.6, dict(handL=(.29, .31, 1.15), handR=(.22, -.26, 1.13), head=(-3, 3, 2))), (2.3, dict(handL=(.20, .26, 1.10), head=(6, 9, 0), chest=(4, 3, 0))), (2.9, dict(handR=(.29, -.13, 1.22), handL=(.29, .15, 1.21), hbR=(.15, -1, .1), hbL=(.15, 1, .1), head=(1, 5, 0))), (3.2, dict(handR=(.31, -.15, 1.13), handL=(.31, .17, 1.12), head=(1, 10, 0), chest=(2, 6, 0))), (3.7, dict(handR=(.23, -.24, 1.13), handL=(.20, .26, 1.12), head=(-2, 3, 0)))], True, .9, 43)
@clip(True, about="강하게 말함(한 손은 허리, 한 손으로 짚어 가며)")
def Talk2():
    return author(4., [(0, dict(S0, hip=(0, -.02, -.026), chest=(-4, 3, 0), head=(2, 3, 0), handL=(.095, .245, 1.045), hfL=(.75, -.75, -.40), hbL=(.60, .75, .30), elL=(-.45, 1, -.1), gL=.35, handR=(.20, -.27, 1.10), hfR=(1, .15, .1), hbR=(.1, -.9, .45), elR=(-.7, -.6, -.5), gR=-.1)), (.40, dict(handR=(.33, -.22, 1.32), hfR=(1, .1, .45), head=(0, -1, -2), chest=(2, 1, 0))), (.56, dict(handR=(.38, -.21, 1.19), hfR=(1, .1, -.05), head=(0, 9, -1), chest=(5, 7, 0))), (.95, dict(handR=(.33, -.23, 1.31), hfR=(1, .1, .4), head=(-3, 1, 0), chest=(3, 3, 0))), (1.10, dict(handR=(.38, -.23, 1.18), hfR=(1, .1, -.05), head=(-3, 9, 0), chest=(6, 7, 0))), (1.7, dict(handR=(.27, -.36, 1.20), hbR=(-.1, -.5, -.85), hfR=(.9, -.35, .2), head=(-10, 2, 5), chest=(-6, 1, 0))), (2.3, dict(handR=(.26, -.37, 1.17), head=(-8, 3, 5), hip=(0, -.024, -.028))), (2.9, dict(handR=(.30, -.18, 1.24), hfR=(.9, .35, .3), hbR=(.1, -.9, .45), head=(6, 4, -2), chest=(4, 5, 0))), (3.4, dict(handR=(.21, -.26, 1.11), head=(4, 5, 0)))], True, .9, 44)
@clip(about="고개를 끄덕임")
def Nod(): return author(1.2, [(0, dict(N, **S0)), (.24, dict(head=(0, 23, 0), chest=(0, 4, 0))), (.44, dict(head=(0, 1, 0))), (.66, dict(head=(0, 17, 0), chest=(0, 3.5, 0))), (.92, dict(head=(0, 3, 0), chest=(0, 2, 0))), (1.2, dict(N, **S0))], amp=.3, seed=45)

ORDER = "Idle IdleLook IdleTired Walk WalkBack StrafeL StrafeR Run Sprint TurnL TurnR CrouchIdle CrouchWalk Limp JumpStart JumpAir JumpLand RifleIdle RifleAim RifleFire RifleReload RifleWalk RifleRun PunchL PunchR Block HitFront HitBack DeathFront DeathBack Downed GetUp WorkStand WorkKneel Weld MineSwing Carry CarryWalk Sit SitIdle LieCryo WakeCryo Wave Point Talk1 Talk2 Nod".split(); assert set(ORDER) == set(CLIPS)
def steps(m):
    """발이 땅에 닿는 때(초). 발소리용."""
    L = (m.T - 1) / FPS; st = m.info.get("steps")
    if st and all(len(v) and v[0][1] - v[0][0] < m.T - 2 for v in st.values()): return sorted([round((a % (m.T - 1)) / FPS, 3), d] for d, v in st.items() for a, _ in v)
    out = []
    for d in "LR":
        z = m.foot[d][:, 2]; up = z > .018; out += [[round(k / FPS, 3), d] for k in range(1, m.T) if up[max(0, k - 3):k].any() and z[k] <= .004 < z[k - 1]]
    return sorted(out)
def info(n):
    m = make(n); I = m.info; J = dict(length=round((m.T - 1) / FPS, 4), loop=I["loop"], about=I["about"], source="CMU " + I["src"] if "src" in I else "hand")
    for k in ("hit", "leave"):
        if k in I: J[k] = I[k]
    if "speed" in I: J["speed"] = round(abs(I["speed"]), 3); J["dir"] = [round(float(c) * (1 if I["speed"] >= 0 else -1)) for c in I.get("dir", (1, 0))]
    if "turn" in I: J["turn"] = I["turn"]
    if I.get("events"): J["events"] = [list(e) for e in I["events"]]
    s = steps(m)
    if s and n not in ("DeathFront", "DeathBack", "GetUp"): J["steps"] = s
    return J
if __name__ == "__main__":
    import sys, time
    h.use(h.standin()) if h.K is None else None
    for n in (sys.argv[1].split(",") if len(sys.argv) > 1 else ORDER): t = time.time(); m = make(n); print(n, (m.T - 1) / FPS, h.check(m), "out", m.info.get("out_L"), m.info.get("out_R"), "drop", round(m.info.get("drop", 0), 3), "v", m.info.get("speed") and round(m.info["speed"], 2), steps(m), f"{time.time() - t:.1f}s")
