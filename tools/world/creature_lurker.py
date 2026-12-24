"""덩굴매복수(wild_lurker): 정글에 붙박여 사는 식물 같은 포식자. 높이 2.2m, 채찍 촉수 셋(4m), 꽃잎 같은 입 다섯 갈래. 줄기는 밑동의 잔 속으로 가라앉고, 넓은 가짜 잎이 봉오리를 감싸 숨는다.
사용: bash gb.sh creature_lurker.py 출력폴더 단계(clay | hi | full | anim) [텍스처 크기]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from creature_soft import *; import creature_uvfix
a_, OUT_, STEP, SIZE = args(); N_ = "wild_lurker"; GROUND = (74, 66, 48)
AX = V((.78, 0, .626)).normalized(); HC = V((.30, 0, 1.80)); SD = V((0, 1, 0)); UPX = AX.cross(SD) * -1                                                          # 머리 축, 꽃받침 가운데
UPX = UPX if UPX.z > 0 else -UPX
PT = [(90, 1.00, 36), (18, .92, 35), (-54, 1.08, 36), (-126, .95, 36), (162, 1.05, 37)]; BO = 32.                                                                    # 꽃잎: (둘레 각도, 길이 배율, 반폭 각도), 바인드에서 벌어진 각도
TE = dict(A=(46., .62, .078), B=(-40., .70, .072), C=(170., .66, .074)); NT, LT = 12, .335; BP = [12, 6, 0, -3, -4, -3, -2, 0, 0, 1, 1, 1]
LF = [(14, 1.25, .56, 28), (72, 1.50, .62, 42), (118, 1.15, .50, 22), (205, 1.55, .64, 40), (243, 1.20, .52, 26), (300, 1.45, .60, 38), (336, 1.05, .48, 18)]      # 가짜 잎: (방향, 길이, 폭, 들린 각도)
SPN = ["Spine_01", "Spine_02", "Spine_03", "Neck_01", "Head"]
ev = lambda f: SD * math.cos(rad(f)) + UPX * math.sin(rad(f))
def petal(i, s, a, dr=0.):
    """꽃잎 i 위의 점: s = 뿌리 0 → 끝 1, a = 폭 자리 -1~1, dr = 바깥으로."""
    f, l, hw = PT[i]; s_ = max(0, s); R = .155 + .115 * math.sin(math.pi * min(1, s_ * 1.25 + .05)) if s_ < .36 else .27 * max(0, 1 - ((s_ - .36) / .66) ** 1.9) + .012; g = rad(f + a * hw * (1.04 - .55 * s_ ** 4)); e = ev(f); p0 = e * .165; q = AX * (.64 * l * s) + ev(math.degrees(g)) * (R + dr); return HC + AX * .13 + p0 + turn(AX.cross(e), BO) @ (q - p0)

#ANIM
def animate():
    load(N_, OUT_); split_membrane(); rig(); mark("Head", "Head", tuple(HC)); mark("Mouth", "Head", tuple(HC + AX * .42)); mark("Chest", "Spine_02", (-.05, 0, 1.15)); mark("Fire", "Tent_A_12", BONES["Tent_A_12"][2]); [mark(f"Tip_{k}", f"Tent_{k}_12", BONES[f"Tent_{k}_12"][2]) for k in "ABC"]
    BM = {k: [Rq((BP[i], TE[k][0], 0)) for i in range(NT)] for k in TE}
    def conv(T, lag=.016):
        def f(v, t):
            q = {}; ph = 2 * math.pi * t / T; q["Hips"] = (0, 0, 0); q["Spine_01@"] = (0, 0, float(v["dz"][0]) - 1e-4)
            for i, n in enumerate(SPN): q[n] = (v["sp"][i] + float(v["wv"][0]) * 1.2 * math.sin(ph - .6 * i), v["sy"][i] + float(v["wv"][0]) * 1.5 * math.sin(ph - .6 * i + 1.3), v["sr"][0] * (1 if i in (1, 2, 3) else 0))
            for i, (fi, *_ ) in enumerate(PT):
                e = ev(fi); x = AX.cross(e); o = float(v["pe"][0]) * v["pm"][i] + (0, 3, -2, 4, 1)[i] * .6; sh = float(v["sh"][0]) * math.sin(t * 52 + i * 2.1); br = 1.5 * float(v["wv"][0]) * math.sin(2 * ph - i * .7); q[f"Jaw_0{i + 1}"] = rq(turn(x, o - BO + br + sh)); q[f"JawB_0{i + 1}"] = rq(turn(x, float(v["pc"][0]) + 1.4 * sh + 1.5 * br))
            for i, (az, *_ ) in enumerate(LF):
                x = V((0, 0, 1)).cross(V((math.cos(rad(az)), math.sin(rad(az)), 0))); d = 1.6 * math.sin(ph - i * 1.3) * float(v["wv"][0]) + float(v["lj"][0]) * math.sin(t * 38 + i); q[f"Leaf_0{i + 1}"] = rq(turn(x, -(float(v["lf"][0]) * (.9 + .05 * (i % 3)) + d))); q[f"LeafB_0{i + 1}"] = rq(turn(x, -(float(v["lb"][0]) + 1.6 * d)))
            for k, c in zip("ABC", (0, 2.1, 4.0)):
                P = []
                for i in range(NT): r = v["raw"](t - lag * i); w_ = float(r["wv"][0]) * (i / NT) ** .8; P.append((r["p" + k][i] + w_ * (7 + i * .9) * math.sin(ph - i * .55 + c), TE[k][0] + r["y" + k][i] + w_ * 9 * math.sin(ph - i * .45 + c * 1.7), 0))
                G = Matrix.Identity(3)
                for i in range(NT): n = f"Tent_{k}_{i + 1:02d}"; W = Rq(P[i]) @ BM[k][i].transposed(); q[n] = rq(G.transposed() @ W); G = W
            return q
        return f
    w = lambda *a: np.array(a, float); A = dict; O5 = np.zeros(5); cu = lambda *p: np.interp(np.arange(NT), np.linspace(0, NT - 1, len(p)), p)
    REST = dict(sp=O5, sy=O5, sr=0, dz=0, pe=20, pm=w(1, 1, 1, 1, 1), pc=2, sh=0, lf=0, lb=0, lj=0, wv=1, pA=w(55, 35, 5, -30, -50, -48, -30, -8, 15, 50, 95, 140), yA=cu(0, 10, 40), pB=w(65, 50, 25, -5, -35, -60, -60, -40, -10, 20, 60, 100), yB=cu(0, -5, -35), pC=w(70, 62, 48, 24, 0, -22, -45, -58, -48, -15, 35, 90), yC=cu(0, -30, -80))
    COIL = dict(pA=w(-48, -42, -6, 0, 0, 0, 1, 1, 0, 0, 0, 2), yA=w(18, 60, 92, 122, 152, 182, 212, 243, 275, 307, 339, 372), pB=w(-50, -46, -12, 0, 2, 3, 2, 0, -2, -2, 0, 3), yB=-w(20, 58, 90, 118, 146, 175, 204, 234, 265, 297, 330, 364), pC=w(-34, -30, -12, -3, 2, 4, 2, 0, -3, -3, 0, 5), yC=w(24, 62, 94, 123, 151, 180, 209, 239, 270, 302, 336, 372))
    HID = dict(sp=w(-6, -22, 8, 34, 34), sy=O5, sr=0, dz=-.52, pe=-1, pm=w(1, 1, 1, 1, 1), pc=-5, sh=0, lf=60, lb=30, lj=0, wv=.12, **COIL)
    keyed("Idle", 4.0, [(0, REST), (1.3, A(sp=w(0, 2, 2, 4, 6), sy=w(0, 4, 6, 8, 12), pe=27)), (1.6, A(pe=16)), (2.7, A(sp=w(0, -3, -2, -6, -8), sy=w(0, -4, -5, -7, -10), pe=24))], conv(4.0), True)
    keyed("Hidden", 4.0, [(0, HID), (2.0, A(pe=1.5, lf=58.5, dz=-.51))], conv(4.0), True)
    up = lambda y: dict(p=w(72, 88, 100, 110, 118, 126, 136, 148, 160, 172, 184, 196), y=cu(y * .5, y)); hitp = w(26, 14, 2, -7, -11, -11, -8, -5, -3, 0, 2, 4)
    keyed("Attack1", 1.5, [(0, REST), (.42, A(sp=w(0, 6, 8, 8, 4), sy=w(0, 6, 8, 6, 0), pe=30, wv=.25, pA=up(-20)["p"], yA=up(-20)["y"], pB=w(75, 80, 80, 75, 70, 70, 75, 85, 100, 115, 130, 150), yB=cu(8, 20), lf=6)), (.50, A(pA=up(-30)["p"] + 6, yA=up(-34)["y"])),    # 촉수를 뒤로 말아 올렸다가 채찍처럼 뿌리부터 풀어 내리친다
        (.633, A(pA=hitp, yA=cu(-36, -46, -48), sp=w(0, -8, -10, -10, -6), sy=w(0, -6, -8, -6, 0), pe=14, lf=-3)), (.76, A(pA=hitp + w(-10, -8, -4, 0, 2, 3, 3, 2, 1, 0, 0, 0), pB=w(70, 60, 45, 30, 15, 0, -15, -20, -10, 10, 40, 80))), (1.0, A(pA=w(40, 20, -8, -34, -42, -30, -12, 0, 8, 20, 40, 70), yA=cu(-20, -10), wv=.6, sp=O5, sy=O5)), (1.5, REST)], conv(3., .013), hit=.78)
    keyed("Attack2", 1.4, [(0, REST), (.40, A(sp=w(4, 18, 20, 4, -30), pe=12, pc=-4, dz=-.10, lf=10, wv=.3)), (.50, A(pe=50, pc=14, sp=w(4, 20, 22, 6, -30))), (.633, A(sp=w(-16, -42, -34, 10, 34), pe=62, pc=18, dz=.10, lf=-5, pA=w(40, 20, 0, -20, -30, -30, -20, 0, 20, 40, 60, 80), pB=w(45, 25, 5, -15, -30, -35, -25, -5, 15, 40, 70, 100))), (.70, A(pe=-1, pc=-8)),                       # 줄기를 젖혔다가 내뻗어 꽃잎을 다문다
        (.82, A(sp=w(-15, -40, -34, 6, 26), sy=w(0, 4, 6, 10, 14), sr=6)), (.94, A(sy=-w(0, 4, 6, 10, 12), sr=-5, sp=w(-13, -36, -30, 6, 24))), (1.1, A(sp=w(-4, -10, -8, 0, 4), sy=O5, sr=0, dz=0, pe=4)), (1.4, REST)], conv(2.8), hit=.69)
    keyed("Hit", .7, [(0, REST), (.09, A(sp=w(6, 14, 16, 14, 18), sy=-w(0, 8, 12, 14, 16), sr=5, pe=46, pc=16, pm=w(1.2, .7, 1, 1.3, .8), dz=-.06, lf=14, lb=8, wv=.5, pA=REST["pA"] + cu(12, 34, 20), pB=REST["pB"] + cu(16, 38, 30), pC=REST["pC"] - cu(5, 20, 30))), (.24, A(sp=-w(3, 6, 6, 5, 6), sy=w(0, 3, 5, 6, 4), sr=-2, pe=6, pc=-3, dz=-.10, lf=-4)), (.45, A(sp=w(0, 2, 2, 1, 0), sy=O5, sr=0, pe=24, pm=w(1, 1, 1, 1, 1), dz=-.01, lf=2, lb=0)), (.7, REST)], conv(2.8, .02))
    flat = lambda s, y: dict(p=w(-34, -44, -30, -4, 0, 0, 0, 0, 0, 0, 0, 2) * s + w(0, 0, 0, 0, 1, -1, 1, -1, 1, 0, 0, 0), y=y)
    keyed("Death", 3.0, [(0, REST), (.16, A(sp=w(6, 14, 16, 16, 20), pe=66, pc=22, sh=0, lf=18, wv=.3, pA=cu(80, 100, 120), pB=cu(80, 90, 130), pC=cu(80, 80, 60))), (.4, A(sh=2.5, sy=w(0, 8, 10, 14, 16), sr=6, pA=cu(70, 40, 160), pB=cu(75, 120, 60))), (.75, A(sp=w(4, 6, 4, -4, 0), sy=-w(0, 6, 10, 10, 8), sr=-5, pe=52, sh=1.5, lf=4, pC=cu(60, 10, -30))),                                      # 경련 → 줄기가 꺾여 앞으로 처지고 촉수와 잎이 늘어진다
        # 아래 값은 구운 그물로 바닥 깊이를 재며 찾았다: 꽃잎과 촉수가 땅에 3cm 넘게 묻히지 않는다
        (1.2, A(sp=w(-14.1, -40.1, -43, -25.4, -7.4), sy=w(0, 4, 8, 8, 8), sr=8, pe=58.8, pc=36.2, pm=w(1.26, .86, .63, 1.15, 1.53), sh=0, lf=-10, lb=-6, wv=0, pA=w(21.7, -10.7, -27.9, -44.8, -16.8, 1.5, 5.8, 3.4, .4, 2, 2.2, 1.9), yA=cu(10, 30, 60), pB=w(29.9, 8, -46.4, -54.7, -24.5, 2.8, 4.2, -1.7, 2.2, -3.3, -1.2, 3.4), yB=cu(-10, -40, -20), pC=w(16.2, 7.2, 6.7, 15.1, 13.2, 10.2, 4.9, 1.6, -2, -3.9, -8.6, -5.7))),
        (1.42, A(sp=w(-.8, -28.4, -46.6, -17.6, -24.1), dz=0, pe=56.2, pc=40.6, pm=w(1.16, .79, .58, 1.13, 1.7), pA=w(-10.2, -41.7, -17.3, -.9, 4.5, 6.3, -3.2, -2, 5.6, -8.1, -2.2, .2), pB=w(-27.4, -27.9, -17, 3.2, -5.4, 0, .4, -.4, .6, -1.2, 1.4, .4), pC=w(-30.3, -30.6, -33.7, -6.2, .5, -.5, -2, 6, 3.7, -6.2, 5.5, 13.1), yC=cu(0, 25, 70))), (1.55, A(sp=w(-9.9, -36.3, -48.1, -15.2, -13.4), pe=46.8, pc=49.4)),
        (1.75, A(sp=w(-11.4, -38.9, -49.1, -16.2, -15.7), pe=53.1, lf=-11, lb=-5, pA=w(-30.3, -46.1, -23.3, -1.2, -1.7, 4.5, -5.4, -.3, 3.8, -6.1, -.3, 2.7), pB=w(-42.5, -45.4, -29.8, -.4, -2.4, -.2, .6, .6, 0, -3.2, 9.4, -3.1), pC=w(-30.1, -37.6, -35.4, -6.5, 3, -.6, -5, 3.8, 2.8, -6.7, -.3, 9))),
        (3.0, A(sp=w(-11.4, -38.9, -49.1, -16.2, -15.7), pe=53.1, pc=32.5, pm=w(1.17, .78, .64, 1.11, 1.71), lf=-12, lb=-6, yA=cu(12, 36, 72), yB=cu(-12, -46, -24), dz=0))], conv(3.0, .022))
    keyed("Roar", 2.2, [(0, REST), (.42, A(sp=w(4, 12, 10, -10, -26), pe=2, pc=-6, dz=-.16, lf=16, lb=10, wv=.3, pA=cu(50, 20, 10), pB=cu(55, 25, 20))), (.78, A(sp=w(0, 6, 6, 2, -6), pe=70, pc=24, dz=.12, lf=-4, lb=-6, sh=0, pA=cu(75, 80, 70, 40), yA=cu(0, 15, 30), pB=cu(80, 85, 80, 60), yB=cu(0, -15, -30), pC=cu(85, 95, 110, 130), yC=cu(0, 0, 0))), (.9, A(sh=3, lj=2.5)), (1.45, A(sp=w(0, 2, 2, -4, -14), pe=64, sh=3, lj=2.5, pA=cu(70, 90, 100, 60), pB=cu(75, 70, 95, 90))), (1.65, A(sh=0, lj=0, pe=36, pc=8)), (2.2, REST)], conv(1.1))
    ERUPT = dict(sp=w(0, 8, 10, 4, -12), dz=.12, pe=64, pc=20, lf=-14, lb=-14, wv=.4, pA=cu(75, 85, 95, 100), yA=cu(0, -10, -20), pB=cu(78, 88, 95, 110), yB=cu(0, 10, 20), pC=cu(82, 95, 100, 120), yC=cu(0, 0))
    keyed("Emerge", 1.8, [(0, HID), (.22, A(pe=6, lf=53, dz=-.56, lj=0)), (.30, A(lj=3)), (.52, {**ERUPT, "lj": 0}), (.62, A(sp=w(0, 6, 8, 2, -14), dz=.14, pe=68, lf=-18)), (.95, A(sp=w(0, -4, -4, -4, -4), dz=-.03, pe=40, pc=6, lf=5, lb=4)), (1.8, REST)], conv(3.6, .012), hit=.52)
    keyed("Hide", 2.4, [(0, REST), (.45, A(pe=4, pc=-4, sp=w(0, 4, 4, 6, 10), pA=cu(30, 0, -30, 0, 0), pB=cu(30, 0, -30, 0, 0), pC=cu(30, 0, -30, 0, 0), wv=.4)), (1.25, A(dz=-.30, sp=w(-4, -14, 6, 24, 24), pe=0, lf=14, lb=8, pA=w(-30, -44, -30, -10, 0, 0, 0, 0, 0, 0, 0, 3), yA=COIL["yA"] * .45, pB=w(-30, -46, -34, -14, 0, 0, 0, 0, 0, 0, 0, 3), yB=COIL["yB"] * .45, pC=w(-28, -42, -28, -10, 0, 0, 0, 0, 0, 0, 0, 3), yC=COIL["yC"] * .45)), (2.0, {**HID, "lf": 63, "dz": -.54}), (2.4, HID)], conv(4.0, .012))
    film(None, 8, tag="film", view=(.8, -1, .35), at=(.5, 0, 1.0), zoom=1.55, w=460, h=300)
    if "film" in a_: return
    shots([("Idle", 40, (.2, 0, 1.0), (1, -.8, .2), 10), ("Hidden", 30, (0, 0, .7), (1, -.8, .25), 7), ("Attack1", 15, (.8, 0, 1.2), (.8, -1, .12), 13), ("Attack2", 20, (.6, 0, 1.2), (.8, -1, .1), 8), ("Roar", 26, (.2, 0, 1.4), (1, -.5, .0), 10), ("Death", 90, (.3, 0, .5), (.7, -1, .5), 11), ("Emerge", 16, (.2, 0, 1.2), (1, -.8, .1), 10)], 0, GROUND)
    save(radius=.55, height=2.2, reach=4.3)
#END
if STEP == "anim": animate(); sys.exit()
if STEP == "full" and resume(N_, OUT_, SIZE): animate(); sys.exit()      # 굽다 멈췄으면 이어서

start(N_, OUT_); K.AOS[0] = 1.6; rj = random.Random(9)
SP_ = [(0, 0, .36), (-.045, 0, .78), (-.055, 0, 1.16), (.02, 0, 1.50), (.14, 0, 1.68), tuple(HC + AX * .16)]
B_ = {"Root": (None, (0, 0, 0), (.3, 0, 0)), "Hips": ("Root", (0, 0, 0), (0, 0, .34))}
for i, n in enumerate(SPN): B_[n] = (SPN[i - 1] if i else "Hips", SP_[i], SP_[i + 1])
for i in range(5): B_[f"Jaw_0{i + 1}"] = ("Head", tuple(petal(i, 0, 0)), tuple(petal(i, .48, 0))); B_[f"JawB_0{i + 1}"] = (f"Jaw_0{i + 1}", tuple(petal(i, .48, 0)), tuple(petal(i, 1, 0)))
TP_ = {}
for k, (az, z, r) in TE.items():
    d = V((math.cos(rad(az)), math.sin(rad(az)), 0)); p = d * .40 + V((0, 0, z)); L_ = [p.copy()]
    for i in range(NT): p = p + (d * math.cos(rad(BP[i])) + V((0, 0, math.sin(rad(BP[i]))))) * LT; L_.append(p.copy())
    TP_[k] = L_; [B_.__setitem__(f"Tent_{k}_{i + 1:02d}", (f"Tent_{k}_{i:02d}" if i else "Hips", tuple(L_[i]), tuple(L_[i + 1]))) for i in range(NT)]
def leaf(i, s, a):
    """가짜 잎 i 위의 점: s = 뿌리 0 → 끝 1, a = 폭 -1~1."""
    az, l, wd, el = LF[i]; d = V((math.cos(rad(az)), math.sin(rad(az)), 0)); v = V((-d.y, d.x, 0)); W = wd * .5 * (.16 + .84 * math.sin(math.pi * min(1, .06 + s * .97) ** .85) ** .9) * (1 if s < .98 else .3); return d * (.36 + l * s * math.cos(rad(el * (1 - .4 * s)))) + v * (W * a) + V((0, 0, .30 + l * (math.sin(rad(el)) * s - .42 * s * s) + .10 * abs(a) * (1 - s * .6) - .015 * math.sin(s * 19 + i) * abs(a)))
for i in range(len(LF)): B_[f"Leaf_0{i + 1}"] = ("Hips", tuple(leaf(i, 0, 0)), tuple(leaf(i, .5, 0))); B_[f"LeafB_0{i + 1}"] = (f"Leaf_0{i + 1}", tuple(leaf(i, .5, 0)), tuple(leaf(i, 1, 0)))
bones(B_); K.RIGID.update({n for n in BONES if n.startswith("Leaf")})

# ---------- 살 ----------
B = Body(.0086 if STEP != "clay" else .009); ST = ["Hips"] + SPN; HB = ["Hips"]
# 밑동: 다육식물 같은 통통한 그루터기, 위는 잔처럼 벌어진 테두리
B.tube([(0, 0, -.02), (0, 0, .07), (0, 0, .25), (0, 0, .48), (0, 0, .68), (0, 0, .80)], [(.16, .16), (.46, .45), (.44, .42), (.39, .38), (.40, .385), (.375, .365)], .06, up=(1, 0, 0), bones=HB)
for i in range(11):                                                                      # 세로로 부푼 골과 혹
    a = 2 * math.pi * i / 11 + rj.uniform(-.1, .1); c, s = math.cos(a), math.sin(a); t = rj.uniform(.85, 1.12); B.tube([(.50 * c, .49 * s, .0), (.455 * c, .44 * s, .25), (.405 * c, .395 * s, .50), (.40 * c, .39 * s, .72), (.385 * c, .375 * s, .82 + .05 * rj.random())], [.095 * t, .085 * t, .068 * t, .058 * t, .036 * t], .035, up=(c, s, 0), bones=HB)
B.cut_ball((0, 0, -1.10), (3., 3., .95), .03, bones=HB); B.cut_tube([(0, 0, .40), (0, 0, .60), (0, 0, .80), (0, 0, 1.0)], [.27, .305, .325, .37], .04, up=(1, 0, 0), bones=HB, tag="cup")
for i in range(9):                                                                       # 뿌리: 땅을 움켜쥔다
    a = 2 * math.pi * i / 9 + rj.uniform(-.2, .2); l = rj.uniform(.55, .95); b = rj.uniform(-.5, .5); P = [V((r * math.cos(a + b * k), r * math.sin(a + b * k), z)) for r, z, k in ((.36, .16, 0), (.50, .09, .05), (.50 + l * .35, .045, .25), (.50 + l * .7, .005, .6), (.50 + l, -.06, 1.))]; r = rj.uniform(.8, 1.2); B.tube(P, [.13 * r, .10 * r, .070 * r, .046 * r, .02], .06, bones=HB, tag="root"); q = P[2] + (P[3] - P[2]) * .3; o = V((-math.sin(a), math.cos(a), 0)) * rj.choice((-1, 1)); B.tube([q, q + o * .12 + (P[3] - P[2]) * .4 - V((0, 0, .02)), q + o * .26 + (P[3] - P[2]) * .7 - V((0, 0, .08))], [.042 * r, .030 * r, .012], .03, bones=HB, tag="root")
# 줄기: 꼬인 힘살 다발
B.tube([(0, 0, .20)] + SP_[:4] + [SP_[4], tuple(HC - AX * .02)], [.20, .185, .160, .135, .130, .150, .19], .05, up=(1, 0, 0), bones=ST, tag="stalk")
C_, _ = spline(SP_[:5] + [tuple(HC)], [0] * 6, 8); T_ = unit(np.gradient(C_, axis=0))
for i in range(6):
    P = []
    for j in range(0, len(C_), 5): t = T_[j]; u = np.cross((0, 1, 0), t); u /= np.linalg.norm(u); g = i * math.pi / 3 + j * .035; rr = float(np.interp(j / len(C_), [0, .4, .75, 1], [.165, .128, .112, .150])); P.append(V(C_[j] + (u * math.cos(g) + np.array((0, 1, 0)) * math.sin(g)) * rr))
    B.tube(P, [float(np.interp(q, [0, .5, 1], [.052, .040, .044])) for q in np.linspace(0, 1, len(P))], .022, bones=ST, tag="stalk", n=4)
# 꽃받침과 꽃잎
B.tube([tuple(HC - AX * .10), tuple(HC), tuple(HC + AX * .10), tuple(HC + AX * .19)], [.165, .215, .225, .185], .05, up=tuple(UPX), bones=["Neck_01", "Head"], tag="calyx")
for i in range(5): f = PT[i][0] + 36; B.ball(tuple(HC + AX * .04 + ev(f) * .205), .055, .04, bones=["Head"], tag="calyx"); g = PT[i][0]; B.tube([tuple(HC - AX * .16 + ev(g) * .13), tuple(HC + ev(g) * .222), tuple(HC + AX * .12 + ev(g) * .215)], [.030, .045, .040], .03, up=tuple(UPX + AX * .1), bones=["Neck_01", "Head"], tag="calyx")
for i in range(5):
    J = [f"Jaw_0{i + 1}", f"JawB_0{i + 1}"]; e = ev(PT[i][0]); u_ = tuple(turn(AX.cross(e), BO) @ e)
    for a, r in ((-.92, .021), (-.62, .027), (-.31, .032), (0, .040), (.31, .032), (.62, .027), (.92, .021)): m = 1 - .16 * abs(a) ** 2; B.tube([tuple(petal(i, s * m, a, .010 * (1 - abs(a)))) for s in (-.06, .12, .32, .52, .72, .88, 1.0)], [(r * 1.55, r * 1.05), (r * 1.6, r), (r * 1.7, r * .95), (r * 1.6, r * .9), (r * 1.35, r * .8), (r, r * .62), (r * .6, r * .4)], .024, up=u_, bones=["Head"] + J, tag="petal")
    for a in (-.6, 0, .6): B.tube([tuple(petal(i, s, a, -.030)) for s in (-.05, .15, .4, .65, .84)], [(.050, .022), (.058, .022), (.058, .020), (.040, .016), (.018, .008)], .02, up=u_, bones=["Head"] + J, tag="mouth")
B.cut_tube([tuple(HC - AX * .04), tuple(HC + AX * .08), tuple(HC + AX * .19), tuple(HC + AX * .30)], [.055, .095, .125, .150], .03, up=tuple(UPX), bones=["Head"], tag="mouth")
# 촉수: 어깨 주머니에서 나와 끝은 잎 모양 곤봉
for k, (az, z, r) in TE.items():
    P = TP_[k]; d = V((math.cos(rad(az)), math.sin(rad(az)), 0)); TB = ["Hips"] + [f"Tent_{k}_{i + 1:02d}" for i in range(NT)]; B.ball(tuple(d * .37 + V((0, 0, z - .01))), (.15, .15, .17), .06, bones=HB); B.tube([tuple(d * .30 + V((0, 0, z - .02)))] + [tuple(p) for p in P], [r * 1.5] + [float(np.interp(i, [0, 1, 4, 9, 11, 12], [r * 1.25, r, r * .72, r * .42, r * .36, r * .30])) for i in range(NT + 1)], .05, bones=TB, tag="tent", n=5)
    for j in range(26): t = .6 + 11 * (j / 26) ** 1.05; i = int(t); p = P[i].lerp(P[i + 1], t - i); rr = float(np.interp(t, [0, 1, 4, 9, 12], [r * 1.25, r, r * .72, r * .42, r * .3])); B.ball(tuple(p), (.020 + rr * .25, rr * 1.13, rr * 1.13), .018, rot=(0, 0, az), bones=TB, tag="tent")       # 마디
    a, b = P[-2], P[-1]; e = (b - a).normalized(); B.tube([tuple(a + e * .08), tuple(a + e * .18), tuple(a + e * .32), tuple(a + e * .46), tuple(a + e * .56)], [(.028, .026), (.060, .038), (.086, .042), (.056, .032), (.014, .012)], .03, bones=TB[-2:], tag="club")
EY = [(54, .165, .021), (20, .175, .015), (-18, .17, .025), (126, .165, .023), (160, .172, .014), (200, .172, .018)]                                                     # 꽃받침 둘레의 작은 눈
def eyp(f, x, r, o): return HC + AX * (x - .10) + ev(f) * (.235 + o)
for f, x, r in EY: B.ball(tuple(eyp(f, x, r, .0)), r * 1.8, .018, bones=["Head"], tag="calyx"); B.cut_ball(tuple(eyp(f, x, r, r * 1.5)), r * 1.02, .007, bones=["Head"], tag="socket")
def relief(R):
    w, P = R.w, R.P; z = P[:, 2]; g = lambda k: w.get(k, 0); trunk = g("hide") + g("root"); rr = np.hypot(P[:, 0], P[:, 1])
    d = .010 * R.fbm(.14, 3, 1) * trunk + .004 * R.fbm(.07, 3, 2) + .0020 * R.fiber(.018, 6, 3, 3)
    bk = R.fiber(.055, 5, 3, 6); d = d + trunk * (.010 * bk - .012 * sm(.25, .02, np.abs(bk)) * .6); e, r = R.cells(.045, 7, 1.6); d = d + trunk * (.007 * sm(0, .5, e) * (.3 + r) - .003)                       # 갈라진 껍질
    wart = R.cells(.075, 21); d = d + (trunk + .5 * g("stalk") + g("calyx") * .6) * .012 * sm(.62, .85, wart[1]) * sm(.35, 1., wart[0])
    fl = R.fiber(.030, 6, 2, 9, True); d = d - (g("stalk") + g("tent")) * .0045 * (1 - np.abs(fl)) ** 4; e, r = R.cells(.014, 12, 1.5); d = d + (g("stalk") + g("tent") + g("calyx") + g("club")) * .0016 * sm(0, .5, e) * (.4 + r)
    d = d + g("petal") * (.0050 * vein(R) + .0014 * R.cells(.012, 14)[0] + .003 * R.fbm(.05, 3, 15)); d = d + (g("mouth") + g("cup")) * (.0045 * R.fiber(.022, 3, 3, 5, True) + .0025 * R.fbm(.03, 2, 7)); d = d - .010 * scar(R)
    return np.clip(d, -.024, .024) * (1 - .8 * g("socket"))
VN = []
for i in range(5):                                                                       # 꽃잎 잎맥: 가운데 줄기와 비스듬한 곁맥
    VN.append(([petal(i, s, 0, .045) for s in (.0, .3, .6, .95)], .010))
    for s0 in (.08, .24, .40, .56, .70): VN += [([petal(i, s0, 0, .045), petal(i, s0 + .10, e * .45, .035), petal(i, s0 + .17, e * .88, .022)], .006) for e in (1, -1)]
VC = {}
def vein(R):
    if id(R) not in VC: VC[id(R)] = np.max([R.line(p, r, n=4) for p, r in VN], 0)
    return VC[id(R)]
def scar(R): return np.clip(R.line([(.30, -.30, .62), (.38, -.24, .48), (.44, -.16, .36)], .014) + R.line([(-.10, -.15, 1.25), (-.02, -.16, 1.12), (.07, -.13, 1.02)], .010), 0, 1)
def SPK(R): e, q = R.cells(.034, 51, 1., 1.); return sm(.50, .62, q) * sm(.12, .5, e + .25 * R.fbm(.012, 2, 53))
def masks(R):
    w = R.w; g = lambda k: w.get(k, 0); n = R.fbm(.11, 3, 31); q = R.P - arr(HC); t = q @ arr(AX); gl = np.linalg.norm(q - t[:, None] * arr(AX), axis=1) / np.interp(t, [-.04, .08, .19, .30], [.066, .108, .14, .17]); r_ = np.hypot(R.P[:, 0], R.P[:, 1]); m = np.clip(g("mouth") + g("socket") + sm(1.12, 1.0, gl) * sm(-.10, -.06, t) + sm(.345, .31, r_) * sm(.36, .44, R.P[:, 2]) * sm(.84, .74, R.P[:, 2]) * (1 - g("stalk")), 0, 1); z = R.P[:, 2]; v = vein(R) * g("petal"); tn = np.clip(g("tent") + g("club"), 0, 1)
    return dict(moss=sm(.0, .55, R.N[:, 2] * .8 + n * .9 - .15) * np.clip(g("hide") + g("root") + .6 * g("tent") + .35 * g("stalk"), 0, 1) * sm(1.3, .8, z) , stalkm=np.clip(g("stalk") + g("calyx") + tn, 0, 1), petalm=np.clip(g("petal") * 1.3, 0, 1) * (1 - m), veinm=np.clip(v, 0, 1), bandm=np.clip(tn + g("stalk") * .7, 0, 1) * sm(.15, .7, R.fbm(.10, 3, 41)), pale=sm(-.1, -.7, R.N[:, 2]) * tn, scar=scar(R), wet=np.clip(m + g("cup"), 0, 1), speck=g("mouth") * SPK(R))
HI, tree = carve(B, *((relief, masks) if STEP != "clay" else (None, None)), __file__, .02); VC.clear()

# ---------- 단단한 조각과 잎 ----------
for i in range(5):                                                                       # 꽃잎 가장자리의 가시와 안쪽 이빨 줄
    J = (f"Jaw_0{i + 1}", f"JawB_0{i + 1}"); e = ev(PT[i][0])
    for s in (.20, .34, .48, .61, .73, .84, .93):
        for sd in (1, -1):
            l = (.075 + .065 * rj.random()) * (1.1 - .3 * s); m = 1 - .16 * .85; p = petal(i, s * m, .93 * sd, -.004); q = petal(i, s * m, 1.25 * sd, -.02); o = (q - p).normalized(); ii = (petal(i, s * m, .5 * sd, -.30) - p).normalized(); horn([tuple(p - o * .012), tuple(p + o * l * .55 + ii * l * .12), tuple(p + o * l * .75 + ii * l * .60)], [.0100, .0066, .0010], J[s > .5], "spine", 6, 2)
    for a in (-.34, .34):
        for s in (.08, .25, .42): l = .034 + .022 * rj.random(); p = petal(i, s, a, -.050); ii = (petal(i, s, a * .5, -.30) - p).normalized(); horn([tuple(p - ii * .012), tuple(p + ii * l * .6 - AX * l * .1), tuple(p + ii * l * .9 - AX * l * .55)], [.0085, .0060, .0010], J[s > .5], "spine", 5, 2)
    p, q = petal(i, .95, 0, .0), petal(i, 1.0, 0, .0); o = (q - p).normalized(); horn([tuple(p), tuple(q + o * .03), tuple(q + o * .06 - e * .035)], [.016, .011, .0015], J[1], "claw", 7, 3)
for k in range(14): f = 360 * k / 14; r0 = .118; p = HC + AX * (.15 + .012 * (k % 2)) + ev(f) * r0; l = .045 + .02 * rj.random(); horn([tuple(p + ev(f) * .012), tuple(p - ev(f) * l * .6 - AX * .005), tuple(p - ev(f) * l * .85 - AX * l * .5)], [.0085, .006, .001], "Head", "tooth", 5, 2)
for f, x, r in EY: eye(tuple(eyp(f, x, r, r * .45)), r, tuple(ev(f) + AX * .5), "Head", False, 12)
def bead(c, r, bone): eye(tuple(c), r, (0, 0, 1), bone, False, 8); PARTS[-1].data.materials.clear(); PARTS[-1].data.materials.append(bpy.data.materials.get("EmitEye") or bpy.data.materials.new("EmitEye"))
for k in range(4): bead(HC + AX * (.075 + .012 * (k % 2)) + ev(40 + 95 * k) * .078, .0085 + .003 * (k % 3), "Head")                                                       # 목구멍의 꿀빛 미끼 방울
for k, (az, z, r) in TE.items():
    P = TP_[k]; d = V((math.cos(rad(az)), math.sin(rad(az)), 0)); sd = V((-d.y, d.x, 0)); R_ = lambda t: float(np.interp(t, [0, 1, 4, 9, 12], [r * 1.25, r, r * .72, r * .42, r * .3])); at = lambda t: P[min(int(t), NT - 1)].lerp(P[min(int(t), NT - 1) + 1], t - min(int(t), NT - 1))
    for j in range(20):                                                                  # 아래쪽 갈고리 가시 두 줄
        t = 1.4 + 9.6 * j / 20; rr = R_(t); s = 1 if j % 2 else -1; o = (V((0, 0, -1)) + sd * s * rj.uniform(.3, .8)).normalized(); l = rj.uniform(.04, .065) * (1 - .025 * t); p = at(t) + o * rr * .85; horn([tuple(p), tuple(p + o * l * .6 - d * l * .15), tuple(p + o * l * .75 - d * l * .75)], [.0115 * (1 - .035 * t), .008 * (1 - .035 * t), .001], f"Tent_{k}_{int(t) + 1:02d}", "claw", 5, 2)
    tip, b = P[-1], P[-2]; e = (tip - b).normalized(); bn = f"Tent_{k}_12"
    for s in (1, -1):
        for x, l in ((.20, .07), (.30, .09), (.40, .08), (.48, .06)): p = b + e * x + sd * s * float(np.interp(x, [.18, .32, .46], [.052, .078, .050])); horn([tuple(p), tuple(p + sd * s * l * .6 - V((0, 0, .02))), tuple(p + sd * s * l * .7 - e * l * .7 - V((0, 0, .04)))], [.011, .008, .001], bn, "claw", 6, 3)
    p = b + e * .53; horn([tuple(p), tuple(p + e * .08 - V((0, 0, .01))), tuple(p + e * .12 - V((0, 0, .07)))], [.014, .010, .001], bn, "claw", 7, 3)
    for j, t in enumerate((1.2, 2.3, 3.5, 4.4, 5.6, 6.8, 8.1, 9.3)):                     # 덩굴인 척하는 작은 잎
        s = 1 if (j + ord(k)) % 2 else -1; p = at(t); l = rj.uniform(.14, .26) * (1 - .04 * t); o = (sd * s + d * rj.uniform(.2, .8) + V((0, 0, rj.uniform(.3, .8)))).normalized(); v = o.cross(V((0, 0, 1))).normalized(); n = v.cross(o); q = lambda x, a: tuple(p + o * (R_(t) * .6 + l * x) + v * (a * l * .34 * math.sin(math.pi * min(1, .10 + x * .88))) - V((0, 0, l * .55 * x * x)) + n * (abs(a) * l * .08)); X = (0, .3, .65, 1); sheet([[q(x, a) for x in X] for a in (-1, 0, 1)], [[(f"Tent_{k}_{int(t) + 1:02d}", 1)]] * 3, 4, 1, 0, 0, tuple(n), "membrane_leaf")
for i in range(len(LF)):                                                                 # 봉오리를 감쌀 넓은 가짜 잎: 가장자리가 찢기고 말렸다
    X = np.linspace(0, 1, 7); tear = [1 - .22 * rj.random() ** 2 for _ in range(14)]; b = (f"Leaf_0{i + 1}", f"LeafB_0{i + 1}"); W2 = [(b[0], .5), (b[1], 1)]; e_ = lambda a, o: [tuple(leaf(i, x, a * tear[j + o])) for j, x in enumerate(X)]; sheet([e_(-1, 0), [tuple(leaf(i, x, -.5) - V((0, 0, .02))) for x in X], [tuple(leaf(i, x, 0)) for x in X], [tuple(leaf(i, x, .5) - V((0, 0, .02))) for x in X], e_(1, 7)], [W2] * 5, 14, 2, 0, 0, (0, 0, 1), "membrane_leaf")
    az = LF[i][0]; c = V((math.cos(rad(az)), math.sin(rad(az)), 0)); P = [c * .28 + V((0, 0, .26))] + [leaf(i, x, 0) + V((0, 0, .004)) for x in (.0, .16, .33, .5)]; horn([tuple(p) for p in P], [.040, .034, .024, .018, .013], b[0], "stem", 7, 2, tip=.3); horn([tuple(leaf(i, x, 0) + V((0, 0, .004))) for x in (.49, .66, .82, .97)], [.0135, .010, .007, .002], b[1], "stem", 6, 2)
layers("body", [layer("hide", base=(78, 62, 52), alt=(56, 46, 44), dark=(26, 21, 22), light=(118, 100, 80), u=1.8, rough=.78), layer("hide", "stalkm", base=(82, 58, 66), alt=(58, 60, 44), dark=(30, 20, 28), light=(124, 98, 92), u=1.3, rough=.42), layer("hide", "petalm", base=(70, 82, 46), alt=(84, 50, 60), dark=(34, 24, 30), light=(120, 126, 78), u=1.3, rough=.40, patch=.13), layer("hide", "bandm", base=(44, 32, 42), alt=(34, 36, 28), dark=(20, 14, 20), light=(80, 62, 66), spots=.2, rough=.4), layer("hide", "pale", base=(128, 106, 90), alt=(104, 78, 74), dark=(62, 42, 44), spots=.2, rough=.4), layer("hide", "veinm", base=(158, 142, 96), alt=(140, 104, 88), dark=(90, 70, 50), spots=0.), layer("scale", "moss", base=(74, 88, 38), alt=(50, 68, 32), dark=(22, 30, 16), light=(122, 132, 64), rough=.92, u=.55), layer("hide", "scar", base=(150, 96, 84), alt=(120, 70, 66), grain=.006, spots=0., rough=.5), layer("flesh", "wet", base=(104, 50, 66), alt=(58, 26, 50), rough=.26, u=1.7), layer("flesh", "speck", base=(176, 146, 96), alt=(150, 108, 84), rough=.3)], ((70, 60, 40), .5), (.0, .25))
layers("tooth", [layer("tooth", base=(206, 186, 140), root=(104, 48, 44))], cavity=.3); layers("spine", [layer("horn", base=(150, 118, 70), tip=(42, 20, 26))], cavity=.3); layers("claw", [layer("horn", base=(96, 74, 56), tip=(28, 20, 22), u=1.4)], cavity=.4); layers("stem", [layer("horn", base=(92, 70, 52), tip=(104, 112, 60), u=1.6)], cavity=.4); layers("membrane_leaf", [layer("membrane", base=(58, 76, 38), alt=(80, 60, 44), vein=(124, 128, 74), rough=.5, u=1.7, bands=((44, 40, 40), 1.6))], ((80, 72, 48), .35), (-1, -.9), cavity=.2, edge=0.); layers("eye", [layer("eye", iris=(150, 104, 30), white=(24, 16, 18))])
HEAD = (tuple(HC + AX * .3), .60); VW = ("side", "front", "rear", "top"); EX = [("body", (.0, 0, 1.0), (1, -.8, .2), 1.45), ("maw", tuple(HC + AX * .35), tuple(AX), .62), ("base", (0, 0, .4), (.6, -1, .5), .8), ("tip", tuple(TP_["B"][11]), (.6, -1, .6), .45)]
if STEP in ("clay", "hi"): look([HI] + PARTS, VW, HEAD, EX, STEP == "clay", 32, STEP, ground=GROUND)
if STEP in ("clay", "hi") and "fast" not in a_: a_.append("film"); OUT_ = preview(HI, B, 12000, [(tuple(HC + AX * .3), .55, .45)], .22); animate()
if STEP in ("clay", "hi"): sys.exit()
finish(HI, B, 33000, SIZE, [(tuple(HC + AX * .3), .55, .45)] + [(tuple(TP_[k][11].lerp(TP_[k][12], .95)), .26, .55) for k in TP_], (), {"Head": 1.35, "Jaw": 1.4})
look([bpy.data.objects["Mesh"]], VW, HEAD, EX, samples=48, tag="low", mats=False, ground=GROUND)
animate()
