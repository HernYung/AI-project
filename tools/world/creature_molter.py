"""허물벗이(hive_molter)와 껍질지기(wild_sheller)가 함께 쓰는 몸, 그리고 허물벗이 자신. 허물벗이는 높이 2.8m, 여섯 발. 낮고 넓은 옛 몸의 등이 갈라지고 창백한 새 몸이 활처럼 솟아 나오다 멈췄다.
사용: bash gbf.sh creature_molter.py 출력폴더 clay|hi, bash gb.sh creature_molter.py 출력폴더 full|anim [텍스처 크기]
껍질과 속몸은 살(Body)을 따로 빚는다. 굽기는 도구를 고치지 않고 한 번에 한다: 속몸을 옆으로 SPLIT만큼 떼어 놓고 한 그림에 구운 뒤(겹친 두 겹이 서로를 잘못 맞히지 않는다) 불러올 때 제자리로 돌린다.
내보낼 때만 Shell_LOD0·1·2(껍질)와 Mesh_LOD0·1·2(속몸)로 나눈다. 뼈대·재질·그림은 하나다. 크게 다치면 게임이 Shell로 시작하는 그물과 뼈의 콜라이더를 떼어 낸다. 다리 뼈는 둘이 함께 쓴다."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creature_beast as CB, creature_lod; from creature_beast import *
import creature_kit as K
SPLIT = 20.; limb, socket, pol = AC.limb, AC.socket, AC.pol; LN6 = ("FL", "FR", "ML", "MR", "BL", "BR")
# 갓 벗은 살은 창백하고 젖어 있다. 껍질 속은 붉은 고기가 아니라 말라붙은 갈색 막이다
AS.PAL["shell"] = {**AS.PAL["shell"], "wet": ((140, 98, 78), (84, 54, 44), (52, 28, 26)), "soft": dict(base=(204, 186, 164), alt=(170, 148, 132), hot=(166, 126, 110), vein=(104, 82, 98), pale=(224, 210, 186), dark=(92, 58, 54), rough=.50, veins=.9, flake=.18, scratch=.05, net=.8, knob=1.5, fold=1.0), "husk": ((124, 100, 70), (68, 53, 38), (184, 164, 126))}
def nail(pts, r, bone, mat="bone", sides=8, n=3, flat=1., up=(0, 0, 1), sym=False, ridge=0., tip=.06):
    """발톱은 뿌리가 각지지 않게 둘레 14조각, 이는 6조각."""
    big = mat == "bone"; return K.horn(pts, r, CTX[1] if bone == "b0" else bone, "claw" if big else mat, CTX[2] if big else 6, 4 if big else 2, flat, up, False, 0., tip)
AC.horn = nail; AC.eye = lambda c, r, d, b, **k: K.eye(c, r, d, "Head", seg=18 if r > .04 else 12)
def flap(rows, bone, t=.042, nu=54, nv=12, rough=.10, tooth=0., pleat=.050, waves=8., curl=.0):
    """등딱지 반쪽. 안쪽 면까지 있어 벌어져도 속이 비지 않는다. 가장자리는 이가 빠지고, 겉에는 자란 줄이 있다. pleat = 앞 겹이 뒤 겹을 덮는 자란 층의 턱 높이. 가장자리로 갈수록 높고 뒤로 휜다(두 종이 같은 짐승임을 알리는 무늬)."""
    o = K.shell(rows, bone, t, nu, nv, inner=True, tooth=tooth).o; P = getP(o); g = lambda n: (lambda a: (o.data.attributes[n].data.foreach_get("value", a), a)[1])(np.empty(len(P), F32)); A, C_ = g("pv"), g("pu"); w = max(r_[2] for r_ in rows); nz = noise(P / (w * .5), 7)
    P = P + getN(o.data) * (t * (.16 * np.sin(A * 17 + nz * 1.2) * (1 - A * A) + .30 * np.abs(np.sin(C_ * 7 + 2.4 * A * A + nz)) ** 6))[:, None]; Nn = getN(o.data); k_ = max(1, len(P) // 2); up = np.concatenate([Nn[:k_], Nn[:k_]]) if len(P) == 2 * k_ else Nn; e_ = np.abs(A); fr = (waves * .5 * (C_ + 1) + .02) % 1.; fan = .45 + .55 * sm(.1, .95, e_); P = P + up * (pleat * (1 - fr) * fan + curl * sm(.55, 1., e_) ** 2)[:, None]; Q = P / (w * .55); off = np.stack([noise(Q, 40 + i) for i in range(3)], 1) * w * rough + np.stack([noise(Q * 3.7, 50 + i) for i in range(3)], 1) * w * rough * .4; setP(o, P + off - arr((1, 0, 0)) * (.13 * w * e_ ** 2.2)[:, None]); setA(o, "cav", 1.1 * sm(.30, .0, fr) - 1.25 * sm(.72, .95, fr)); setA(o, "pu", -.5 + .75 * (C_ + 1)); C = np.array([r_[0] for r_ in rows]); [setA(o, k, np.full(len(P), v, F32)) for k, v in dict(pl=float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum()) / 2, sd=AC.rnd.random(), vm=0., va=0., vb=1.).items()]
# ---------- 다리: 껍질과 속몸이 같은 뼈를 쓴다 ----------
LEGS6 = dict(FL=(.72, .56, .98, -30), ML=(-.30, .74, 1.08, 3), BL=(-1.25, .50, 1.0, 36), FR=(.72, -.56, 1.04, 24), MR=(-.30, -.74, 1.0, -6), BR=(-1.25, -.50, 1.06, -40))      # 시안은 발끝이 가운데로 모였다. 버티고 걷도록 앞은 앞으로, 뒤는 뒤로 벌렸다
def legpts(n):
    x, y, L, q = LEGS6[n]; d = pol(1, (90 if y > 0 else -90) + q); h = V((x, y, .92)); k = h + d * .46 * L + V((0, 0, .34)); a = h + d * .86 * L + V((0, 0, -.38)); f = h + d * .98 * L; f.z = .13; return h, k, a, f, (d + V((.75, 0, 0))).normalized()
def legbones(D, top):
    for n in LN6: h, k, a, f, d = legpts(n); q = [h, k, a, V((f.x, f.y, .06)), V((f.x, f.y, .04)) + d * .30]; [D.__setitem__(f"Leg_{n}_{i + 1:02d}", (top if i == 0 else f"Leg_{n}_{i:02d}", q[i], q[i + 1])) for i in range(4)]
def foot(B, n, e, d, w, tl, cl, z0, tag):
    """땅에 눌린 발: 살덩이 위에 발가락 셋, 평평한 바닥, 끝이 땅에 닿는 발톱."""
    L4 = [f"Leg_{n}_03", f"Leg_{n}_04"]; ctx(L4); rnd = AC.rnd; bl(e + d * .02 + V((0, 0, -.045)), (w * 1.18, w * 1.18, .085 * w / .135), w * .4, tag)
    for a in (-44, 0, 42):
        q = Matrix.Rotation(rad(a + rnd.uniform(-5, 5)), 3, "Z") @ d; L = tl * rnd.uniform(.9, 1.1) * (1.08 if a == 0 else 1); z = lambda v: v * w / .135 + z0; p1 = V((*(e + q * L * .52).xy, z(.095))); p2 = V((*(e + q * L).xy, z(.050))); tb([V((e.x, e.y, z(.09))), p1, p2], [w * .60, w * .50, w * .42], w * .22, tag, ax=False); FOLD = AC.FOLD; FOLD.append((tuple(p1), tuple((p2 - p1).normalized()), w * .6, w * .32, w * .06, None))
        AC.horn([tuple(p2 - q * w * .30 + V((0, 0, w * .10))), tuple(p2 + q * cl * .50 + V((0, 0, w * .10))), tuple(V((*(p2 + q * cl).xy, z0 + .012)))], [w * .34, w * .25, w * .03], "b0", "bone")
    B._add(lambda P: P[:, 2] - z0, (e.x - .55, e.y - .55, -.5), (e.x + .55, e.y + .55, z0 + .014), .02, True, tag, L4, False, "y")
def reset(B):
    """다음 살을 빚기 전에 앞 살의 주름과 관절 기록을 비운다."""
    AC.B = B; BONES.clear(); [q.clear() for q in (AC.CUM, AC.FOLD, AC.JNT, AC.CALM, AC.MAWS, AC.FINE, AC.EYES)]
def oldlegs(B, top):
    """옛 껍질의 다리: 굵고, 넓적다리 등에 갑각이 얹힌다."""
    for n in LN6:
        h, k, a, f, d = legpts(n); ctx([top] + [f"Leg_{n}_{i:02d}" for i in (1, 2, 3)]); limb([h, k, a, f], [.27, .185, .125, .120], 0, mus=3); ctx([f"Leg_{n}_01"])
        for i in range(2): c = h.lerp(k, .45 + .5 * i); bl(c + V((0, 0, .15)), (.17, .17, .09), .06, "plate")
        foot(B, n, f, d, .135, .25, .17, .005, "hide")
TRUNK = ([(-1.85, .02, .72), (-1.35, 0, .92), (-.55, 0, 1.00), (.25, 0, .98), (.85, 0, .90)], [(.20, .14), (.58, .32), (.80, .38), (.74, .37), (.42, .28)])
FACE = ([(.70, 0, .92), (1.12, 0, .82), (1.55, 0, .62), (1.84, 0, .47)], [(.38, .28), (.42, .24), (.37, .165), (.22, .085)])
# ---------- 허물벗이 ----------
ARCH = [V(q) for q in ((-1.05, 0, 1.00), (-.98, .02, 1.55), (-.66, .05, 2.08), (-.08, .06, 2.38), (.52, .04, 2.32), (.98, .02, 1.98), (1.22, 0, 1.70))]; AW = [.44, .42, .40, .38, .34, .29, .25]
HB, HD_, HU = V((1.20, 0, 1.72)), V((.70, 0, -.71)).normalized(), V((.71, 0, .70)).normalized(); hh = lambda a, y, b: HB + HD_ * a + V((0, y, 0)) + HU * b
ARM_L = [(.30, .30, 2.12), (.62, .78, 1.92), (1.00, .68, 1.58), (1.11, .58, 1.45)]; ARM_R = [(.28, -.28, 2.10), (.52, -.74, 1.84), (.38, -.72, 1.50), (.35, -.74, 1.37)]      # 손이 다리·아랫몸 살과 녹아 붙지 않게 20cm 넘게 띄운다
CH = ["Hips", "Spine_01", "Spine_02", "Spine_03", "Spine_04", "Neck_01", "Neck_02", "Head"]
def skeleton():
    D = {}
    def bn(n, p, a, b): D[n] = (p, V(a), V(b))
    bn("Root", None, (0, 0, 0), (.4, 0, 0)); bn("Hips", "Root", (-.95, 0, .98), (.45, 0, .98)); p = "Hips"
    for n, a, b in zip(("Spine_01", "Spine_02", "Spine_03", "Spine_04", "Neck_01", "Neck_02"), ARCH[:-1], ARCH[1:]): bn(n, p, a, b); p = n
    bn("Head", "Neck_02", HB, hh(.66, 0, 0)); bn("Jaw", "Head", hh(.0, 0, -.13), hh(.58, 0, -.28))
    for s, A in (("L", ARM_L), ("R", ARM_R)): e = V(A[3]); [bn(f"Arm_{s}_{i + 1:02d}", "Spine_04" if i == 0 else f"Arm_{s}_{i:02d}", A[i], A[i + 1] if i < 2 else e + (e - V(A[2])) * .8) for i in range(3)]
    bn("Shell_Body", "Hips", (-1.4, 0, .85), (.55, 0, .85)); bn("Shell_L", "Shell_Body", (-.38, .84, 1.22), (-.38, 1.40, 2.05)); bn("Shell_R", "Shell_Body", (-.38, -.80, 1.18), (-.38, -1.42, 1.72)); bn("Shell_Face", "Shell_Body", (.78, 0, .90), (1.84, 0, .47)); legbones(D, "Hips"); return D
def softbody(h0):
    """새 몸: 아랫몸(여섯 다리) + 등의 틈에서 솟아 앞으로 숙인 활 + 넓적한 머리 + 새 앞발 둘. 껍질이 없어도 구멍 없이 온전하다."""
    B = BoneBody(h0); reset(B); rnd, FOLD = AC.rnd, AC.FOLD; CTX[2] = 12; ctx(["Hips"]); T = [(-1.34, 0, .96), (-.95, 0, .99), (-.40, 0, 1.0), (.18, 0, .99), (.56, 0, .97), (.74, .01, .96)]; tb(T, [(.20, .17), (.40, .25), (.44, .25), (.38, .24), (.24, .18), (.12, .10)], .10, "raw")
    for x, w, z in ((-.62, .45, .26), (-.36, .455, .262), (-.10, .43, .255), (.14, .40, .245), (.36, .33, .22), (.55, .25, .18)): tb([(x + .02 * math.cos(3 * a), w * math.cos(a), .99 + z * math.sin(a)) for a in np.linspace(rad(-30), rad(210), 9)], [q * rnd.uniform(.8, 1.15) for q in (.02, .05, .07, .08, .085, .08, .07, .05, .02)], .07, "raw", ax=False, n=4); FOLD.append(((x + .12, 0, 1.0), (1, 0, 0), .42, .07, .016, None))
    for i in range(7): a = 6.283 * i / 7; tb([(.60, .17 * math.cos(a), .965 + .14 * math.sin(a)), (.74, .10 * math.cos(a + .2), .96 + .085 * math.sin(a + .2)), (.80, .035 * math.cos(a + .4), .955 + .03 * math.sin(a + .4))], [.030, .038, .020], .03, "raw", ax=False, n=4)      # 앞 끝은 배꼽처럼 오므라져 아물었다
    for n in LN6:
        h, k, a, f, d = legpts(n); LG = [f"Leg_{n}_{i:02d}" for i in (1, 2, 3)]; ctx(["Hips", LG[0]]); tb([(h.x, h.y * .30, .98), (h.x, h.y * .75, .96), h.lerp(k, .15)], [(.21, .18), (.19, .17), .165], .10, "raw", ax=False); ctx(["Hips"] + LG); limb([h, k, a, f], [.160, .105, .070, .068], 0, tag="raw", mus=3); foot(B, n, f, d, .080, .20, .085, .013, "raw")
        for t in (.30, .55, .78): c = h.lerp(k, t); FOLD.append((tuple(c), tuple((k - h).normalized()), .12, .055, .010, None))
    # ---- 활: 마디마다 부풀었다
    C = ARCH; W = AW; ctx(CH); tb(C, [(w * 1.08, w) for w in W], .10, "raw", n=7); Q, _ = spline([tuple(q) for q in C], [0] * 7, 14); Q = [V(q) for q in Q]; n_ = len(Q); s = V((0, 1, 0))
    for i, z in enumerate((.07, .17, .25, .37, .46, .59, .68, .80)):
        k_ = (.8, .5, 1.0, .55, .9, .45, .8, .5)[i]; j = int(z * (n_ - 2)); c = Q[j]; d = (Q[j + 1] - Q[max(j - 1, 0)]).normalized(); w = float(np.interp(z, np.linspace(0, 1, 7), W)); out = (c - V((.05, 0, 1.35))).normalized(); out = (out - d * out.dot(d)).normalized()
        tb([c + (out * math.cos(rad(a)) + s * math.sin(rad(a)) * 1.08) * w for a in (-105, -72, -38, 0, 38, 72, 105)], [q_ * k_ * rnd.uniform(.8, 1.15) for q_ in (.025, .055, .085, .10, .085, .055, .025)], .085, "raw", ax=False, n=4); FOLD.append((tuple(c + d * .11), tuple(d), w * .95, .07, .020, None))
    for z in (.14, .26, .38, .50, .62, .74): j = int(z * (n_ - 2)); c = Q[j]; d = (Q[j + 1] - Q[j - 1]).normalized(); w = float(np.interp(z, np.linspace(0, 1, 7), W)); inn = -(c - V((.05, 0, 1.35))).normalized(); inn = (inn - d * inn.dot(d)).normalized(); tb([c + (inn * math.cos(rad(a)) + s * math.sin(rad(a)) * 1.05) * w * .97 for a in (-60, -30, 0, 30, 60)], [.02, .05, .06, .05, .02], .06, "raw", ax=False, n=4)      # 배 쪽에도 납작한 마디
    # ---- 머리: 넓적한 삽
    u, d, h = HU, HD_, hh; HD = ["Head"]; JB = ["Head", "Jaw"]; ctx(["Neck_02", "Head"]); tb([h(-.18, 0, .02), h(.10, 0, .07), h(.40, 0, .05), h(.64, 0, .0)], [(.27, .25), (.37, .20), (.39, .13), (.30, .065)], .06, "raw", up=tuple(u), ax=False); ctx(JB); tb([h(.0, 0, -.15), h(.25, 0, -.235), h(.55, 0, -.275)], [(.25, .10), (.30, .07), (.24, .045)], .05, "raw", up=tuple(u), ax=False)
    for g in (1, -1): ctx(JB, "Head"); bl(h(.05, .29 * g, -.05), (.075, .065, .085), .04, "raw"); B.muscle(tuple(h(-.06, .25 * g, .17)), tuple(h(.24, .285 * g, -.20)), .085, (0, .05 * g, 0), .03, tag="raw"); ctx(HD); tb([h(-.05, .24 * g, .20), h(.18, .35 * g, .13), h(.42, .37 * g, .06), h(.60, .27 * g, .015)], [.04, .05, .04, .03], .04, "raw", ax=False)
    ctx(JB); B.tube([tuple(h(.78, 0, -.13)), tuple(h(.42, 0, -.125)), tuple(h(.12, 0, -.095))], [(.44, .075), (.335, .060), (.20, .025)], .015, tuple(u), tag="wet", cut=True); AC.MAWS.append((tuple(h(.45, 0, -.13)), .30, .05)); ctx(["Jaw"]); tb([h(.12, 0, -.17), h(.36, .02, -.185), h(.50, .03, -.19)], [(.12, .03), (.10, .028), (.05, .015)], .02, "wet", up=tuple(u), ax=False); ctx(HD)
    for g in (1, -1): socket(h(.15, .335 * g, .145), .050, V((0, .9 * g, 0)) + u * .5 + d * .2, lid=1.55, tag="raw"); socket(h(.33, .345 * g, .095), .030, V((0, .85 * g, 0)) + u * .5 + d * .4, lid=1.6, tag="raw"); bl(h(.58, .085 * g, .055), (.03, .022, .02), .02, "raw"); bl(h(.61, .088 * g, .06), .016, .008, cut=True)
    for g in (-1, 1):
        ctx(["Jaw"] if g < 0 else HD)
        for y in np.linspace(-.27, .27, 15): rnd.random() < .85 and AC.peg(h(.60 - 1.9 * y * y - .02 * (g < 0), y * (1. if g > 0 else .82), -.13), u, g, rnd.uniform(.030, .062), .016)
    # ---- 새 앞발: 왼쪽은 밖으로 나왔고 오른쪽 손은 아직 껍질 속이다
    for A, sd, fw in ((ARM_L, "L", (.8, -.1, -.5)), (ARM_R, "R", (.05, -.15, -.95))): CTX[2] = 10; ctx(["Spine_04"] + [f"Arm_{sd}_{i:02d}" for i in (1, 2, 3)]); limb(A, [.15, .105, .080, .072], 3, .19, 40, fw, "raw")
    HI = AC.skin(lambda R: np.full(len(R.P), -9., F32), .20, .0, glow=lambda R: .9 * sm(1.2, 1.7, R.P[:, 2]) * sm(1.0, .3, R.P[:, 0]), lipw=(.020, .005), wound=lambda R: .34 + .7 * R.fbm(.24, 3, 71)); HI.name = "HighSoft"; return HI, B
A_ = [((-1.62, .52, 1.30), (-.5, .8, -.25), .16, .5), ((-1.10, .96, 1.56), (-.1, .84, -.50), .42, .62), ((-.38, 1.14, 1.68), (0, .84, -.54), .54, .72), ((.34, 1.04, 1.58), (.1, .86, -.45), .46, .66), ((.92, .70, 1.28), (.4, .85, -.2), .16, .4)]
D_ = [((-1.62, -.50, 1.24), (-.5, -.8, -.1), .15, .5), ((-1.10, -.92, 1.40), (-.1, -.93, -.25), .33, .6), ((-.38, -1.06, 1.46), (0, -.95, -.30), .40, .7), ((.34, -.98, 1.42), (.1, -.95, -.22), .36, .65), ((.92, -.66, 1.22), (.4, -.88, 0), .14, .4)]
def oldshell(h0):
    """속이 빈 옛 껍질. 등이 길게 갈라져 벌어지고, 속은 다리 뿌리까지 비어 있다. 얼굴도 비었다."""
    B = BoneBody(h0); reset(B); CTX[2] = 14; S = ["Shell_Body"]; ctx(S); tb(*TRUNK, .12); oldlegs(B, "Shell_Body")
    for g, rows, b in ((1, A_, "Shell_L"), (-1, D_, "Shell_R")): ctx(["Shell_Body", b]); tb([V(c) + V((0, -.52 * w * g, -.74 * w)) for c, _, w, _ in rows], [.07, .10, .12, .11, .07], .08, "plate", ax=False)
    ctx(["Shell_Body", "Shell_Face"]); tb(*FACE, .08, "plate"); ctx(["Shell_Face"]); [bl((1.16, .30 * g, .98), (.17, .09, .07), .05, "plate", rot=(0, 24, 0)) for g in (1, -1)]
    ctx(S); B.tube([(-1.62, 0, 1.40), (-1.15, 0, 1.40), (-.40, 0, 1.44), (.35, 0, 1.40), (.95, 0, 1.24)], [(.12, .20), (.42, .30), (.54, .32), (.46, .32), (.20, .24)], .05, tag="wet", cut=True); B.tube([(-1.40, 0, 1.02), (-.95, 0, 1.03), (-.40, 0, 1.05), (.25, 0, 1.03), (.80, 0, 1.0)], [(.26, .18), (.47, .25), (.60, .27), (.52, .26), (.24, .20)], .06, tag="wet", cut=True)
    for n in LN6: h, k, *_ = legpts(n); B.tube([(h.x, h.y * .5, 1.02), tuple(h + V((0, 0, .02))), tuple(h.lerp(k, .55))], [.21, .195, .10], .04, tag="wet", cut=True)
    ctx(["Shell_Body", "Shell_Face"]); B.tube([(.62, .0, 1.18), (1.02, .02, 1.08), (1.36, -.02, .90), (1.62, .01, .74)], [(.17, .22), (.21, .25), (.13, .20), (.02, .08)], .025, tag="wet", cut=True); ctx(["Shell_Face"]); B.tube([(1.98, 0, .43), (1.66, 0, .47), (1.34, 0, .56)], [(.30, .030), (.32, .028), (.20, .012)], .012, tag="wet", cut=True)
    for g in (1, -1): bl((1.32, .385 * g, .78), (.075, .085, .055), .015, "wet", cut=True); bl((1.54, .35 * g, .66), (.045, .06, .035), .012, "wet", cut=True)
    HI = AC.skin(lambda R: .55 * R.N[:, 2] + .30 - 1.1 * sm(.30, .12, R.P[:, 2]), .20, .034, miss=.12, lipw=(.020, .005), wound=lambda R: -.4 + 0 * R.P[:, 0]); HI.name = "HighShell"; flap(A_, "Shell_L", rough=.15); flap(D_, "Shell_R", rough=.15); return HI, B
def two(out, name, clay):
    """속몸과 껍질을 차례로 빚는다. 돌려주는 것: [(그물, Body, 조각들)…] 속몸 먼저."""
    AC.LINE[name] = "shell"; AC.ROOT = os.path.dirname(out); start(name, out); h0 = .02 if clay else .0104; AC.begin(name, h0, 1.15); MATS["claw"] = MATS["bone"]; R = []
    for f in (softbody, oldshell): PARTS.clear(); H, B = f(h0); R.append((H, B, list(PARTS)))
    PARTS[:] = R[0][2] + R[1][2]; BONES.clear(); BONES.update(skeleton()); log("조각 삼각형 속몸·껍질", *[sum(len(tris(o.data)) for o in q[2]) for q in R]); return R
def finish2(R, n, dense, size, feet, big, soft=.28, extrude=.040):
    """두 살을 저마다 줄이고 무게를 매긴 뒤, 속몸을 옆으로 떼어 하나로 묶어 kit.finish에 넘긴다."""
    if K._stage(size): return
    L0, W0 = K.lowpoly, K.weights
    def low(_, __, ___):
        lo = []
        for (H, B, Q), m, ds in zip(R, n, dense): o = L0(H, m - sum(len(tris(q.data)) for q in Q), ds); PARTS[:] = Q; W0(o, B, soft); lo.append(o)
        PARTS[:] = R[0][2] + R[1][2]
        for o in [lo[0], R[0][0]] + R[0][2]: P = getP(o); P[:, 1] += SPLIT; setP(o, P)
        pick([R[1][0], R[0][0]]); bpy.ops.object.join(); pick(lo[::-1]); bpy.ops.object.join(); return bpy.context.object
    def wt(o, *_):
        nm = [g.name for g in o.vertex_groups]; X = np.zeros((len(o.data.vertices), len(nm)), F32)
        for v in o.data.vertices:
            for g in v.groups: X[v.index, g.group] = g.weight
        return X, nm
    K.lowpoly, K.weights = low, wt
    try: finish(R[1][0], R[1][1], sum(n), size, (), feet, big, extrude=extrude)
    finally: K.lowpoly, K.weights = L0, W0
def load2(name, out):
    """구운 몸을 불러 속몸을 제자리로 돌린다. 어느 쪽인지는 점마다 soft에 적는다."""
    load(name, out); o = bpy.data.objects["Mesh"]; P = getP(o); s = P[:, 1] > SPLIT / 2; P[s, 1] -= SPLIT; setP(o, P); a = o.data.attributes.new("soft", "INT", "POINT"); a.data.foreach_set("value", s.astype(np.int32)); log("속몸·껍질 점", int(s.sum()), int((~s).sum()))
def part(o, soft, name):
    """o를 복사해 속몸(1) 또는 껍질(0)만 남긴다."""
    c = o.copy(); c.data = o.data.copy(); c.name = c.data.name = name; bpy.context.scene.collection.objects.link(c); a = np.empty(len(c.data.vertices), np.int32); c.data.attributes["soft"].data.foreach_get("value", a); bm = bmesh.new(); bm.from_mesh(c.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[v for v in bm.verts if a[v.index] != soft], context="VERTS"); bm.to_mesh(c.data); bm.free(); c.data.attributes.remove(c.data.attributes["soft"]); return c
def tears(top=6):
    """동작마다 그물의 변이 처음 길이의 몇 배로 늘어나는지 잰다. 다른 부위끼리 살이 붙어 있으면 길게 늘어난 실이 생긴다."""
    o = bpy.data.objects["Mesh"]; E = edges(o); l0 = np.linalg.norm(np.subtract(*getP(o)[E.T]), axis=1); W = np.array([max(v.groups, key=lambda g: g.weight).group for v in o.data.vertices]); nm = [g.name for g in o.vertex_groups]
    for n in K.CLIPS:
        best = l0 * 0
        for f in np.linspace(1, 1 + 30 * K.INFO[n]["length"], 12): play(n, f); P = getP(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); best = np.maximum(best, np.linalg.norm(np.subtract(*P[E.T]), axis=1))
        bad = np.nonzero((best > 2.6 * l0) & (best > .07))[0]; c = {}
        for i in bad: k = "/".join(sorted({nm[W[E[i, 0]]], nm[W[E[i, 1]]]})); c[k] = max(c.get(k, 0), float(best[i]))
        log("늘어난 변", n, len(bad), {k: round(v, 2) for k, v in sorted(c.items(), key=lambda q: -q[1])[:top]})
def bare(on):
    """그림용: 껍질을 감추거나 되돌린다(가리개 수정자)."""
    o = bpy.data.objects["Mesh"]; m = o.modifiers.get("bare")
    if m: o.modifiers.remove(m)
    g = o.vertex_groups.get("_soft")
    if on:
        if not g: a = np.empty(len(o.data.vertices), np.int32); o.data.attributes["soft"].data.foreach_get("value", a); g = o.vertex_groups.new(name="_soft"); g.add(np.nonzero(a)[0].tolist(), 1., "REPLACE")
        m = o.modifiers.new("bare", "MASK"); m.vertex_group = "_soft"
    elif g: o.vertex_groups.remove(g)
def save2(steps, **k):
    """creature_kit.save를 쓰되, 내보내기 직전에 Shell_LOD0·1·2와 Mesh_LOD0·1·2로 나눈다. steps = [(속몸, 껍질) 삼각형 수…]."""
    pick0 = K.pick; K.pick0 = pick0; done = []
    def pk(L):
        if isinstance(L, list) and K.RIG in L and not done:
            o = bpy.data.objects["Mesh"]; o.name = "Whole"; out = []; done.append(1)
            for s, nm in ((1, "Mesh"), (0, "Shell")):
                a = part(o, s, f"{nm}_LOD0"); out.append(a)
                for i, q in enumerate(steps): c = creature_lod._less(a, q[1 - s], i + 1); c.name = c.data.name = f"{nm}_LOD{i + 1}"; out.append(c)
            L = [q for q in L if q is not o] + out; log("나눠 내보냄", {q.name: len(tris(q.data)) for q in out})
        return pick0(L)
    K.pick = pk
    try: K.save(**k)
    finally: K.pick = pick0
#ANIM
z3 = (0, 0, 0); o0 = (0,) * 6; SP6 = ("Spine_01", "Spine_02", "Spine_03", "Spine_04", "Neck_01", "Neck_02")
def arc(*a, y=0, r=0): return {b: (v, y, r) for b, v in zip(SP6, a)}          # 활의 마디마다 끄덕임을 한 번에
WAVE6 = dict(BL=(0, .66), ML=(.30, .66), FL=(.60, .66), BR=(.5, .66), MR=(.80, .66), FR=(.10, .66))
def animate():
    """껍질이 있을 때와 없을 때 같은 동작을 쓴다. 활은 뿌리(Spine_01)를 작게, 위쪽 마디를 크게 움직여 갈라진 등을 뚫지 않는다. 오른손은 껍질 속에 박혀 있어 공격과 울음 때만 빠져나온다."""
    load2("hive_molter", OUT_); rig(); [add_leg(n, [f"Leg_{n}_{i:02d}" for i in range(1, 5)]) for n in LN6]
    mark("Head", "Head", hh(.18, 0, .10)); mark("Mouth", "Head", hh(.58, 0, -.12)); mark("Chest", "Spine_03", (-.35, .05, 2.15)); [mark("Foot_" + n, f"Leg_{n}_04", (*legpts(n)[3].xy, 0)) for n in LN6]
    Z = -.05; ARM = {f"Arm_{s}_{i:02d}": z3 for s in "LR" for i in (1, 2, 3)}; SH = {"Shell_L": z3, "Shell_R": z3, "Shell_Face": z3, "Shell_Body": z3}; END = {"Hips@": (0, 0, Z), "Hips": z3, **arc(0, 0, 0, 0, 0, 0), "Head": z3, "Jaw": (4, 0, 0), **ARM, **SH, **{n: o0 for n in LN6}}
    only = os.environ.get("ONLY", "").split(",") if os.environ.get("ONLY") else None; ok = lambda n: only is None or n in only
    # 서기: 왼쪽 뒷다리에 기대 숨을 쉰다. 머리가 옛 얼굴을 내려다보다 고개를 돌려 살피고, 몸을 한 번 빼내려다 만다
    ST = {"FL": (.10, .02, 0, 0, 0, 0), "FR": (-.10, 0, 0, 0, 0, 0), "ML": (-.04, 0, 0, 0, 0, 0), "MR": (.12, .04, 0, 10, 0, 0), "BL": (.05, 0, 0, 0, 0, 0), "BR": (-.10, -.04, 0, 0, 0, 0)}; Zi = Z - .02
    if ok("Idle"): clip("Idle", 6.0, [(0, {**ST, "Hips@": (-.02, .06, Zi), "Hips": (0, 0, -2.5), **arc(0, 1, 1, 2, 3, 3, y=1), "Head": (6, 2, 3), "Jaw": (6, 0, 0), **ARM, **SH}), (.9, {"Hips@": (-.02, .06, Zi - .025), **arc(.6, 2, 2, 1, 1, 1, y=2), "Head": (3, 4, 4), "Jaw": (1, 0, 0), "Shell_L": (0, 0, 2), "Shell_R": (0, 0, -2)}), (1.7, {"Hips@": (-.02, .06, Zi), **arc(0, 1, 1, 2, 4, 5, y=3), "Head": (9, 9, 7), "Jaw": (5, 0, 0), "Shell_L": z3, "Shell_R": z3, "Arm_L_01": (4, 0, 0), "Arm_L_02": (8, 0, 0), "Arm_L_03": (-14, 0, 0)}), (2.3, {**arc(0, 1, 2, 4, 6, 7, y=3.5), "Head": (13, 12, 9), "Arm_L_03": (6, 0, 0)}), (2.6, {"Jaw": (-4, 0, 0)}), (2.9, {"Hips@": (-.02, .06, Zi - .025), "Head": (12, 13, 8), "Jaw": (4, 0, 0), "Arm_L_01": z3, "Arm_L_02": z3}),
        (3.5, {**arc(-1, 0, 0, 0, 0, 0, y=-1), "Head": (0, -6, -4), "Hips@": (-.03, .06, Zi - .045)}), (3.9, {"Hips@": (.0, .05, Zi - .01), **arc(3, 4, 4, 4, 3, 2, y=-2.5), "Head": (4, -9, -6), "Jaw": (-9, 0, 0), "Shell_L": (0, 0, 5), "Shell_R": (0, 0, -6), "Shell_Face": (3, 0, 0), "Arm_R_01": (7, 0, 0), "Arm_R_02": (-6, 0, 0), "Arm_L_01": (-6, 0, 0)}), (4.05, {"Shell_L": (0, 0, 2.5), "Shell_R": (0, 0, -3), **arc(2.4, 3.4, 4, 4, 3, 2, y=-2.8)}), (4.2, {"Shell_L": (0, 0, 5), "Shell_R": (0, 0, -6), **arc(3, 4.4, 4, 4, 3, 2, y=-2.4)}), (4.9, {"Hips@": (-.02, .06, Zi - .03), **arc(0, 0, 0, 0, -1, -2, y=-1), "Head": (-2, -4, -2), "Jaw": (5, 0, 0), "Shell_L": z3, "Shell_R": z3, "Shell_Face": z3, "Arm_R_01": z3, "Arm_R_02": z3, "Arm_L_01": z3})], True)
    # 걷기: 뒤에서 앞으로 번지는 물결 걸음. 무거운 활이 디딤마다 뒤늦게 출렁이고, 벌어진 껍질이 덜컥인다
    def body(k, n):
        w = lambda p, a, m=1, o=0.: a * math.sin(2 * math.pi * (m * p + o))
        return lambda p: {"Hips@": (w(p, .015 * k, 2, .1), w(p, .055, 1, .12), Z - .03 * k + w(p, .018 * k, 2, .05)), "Hips": (w(p, 1.0 * k, 2, .1), w(p, 2.0, 1, .05), w(p, 2.4, 1, .34)), "Spine_01": (w(p, .8 * k, 2, -.02), w(p, -1.2, 1, .0), w(p, -1.2, 1, .28)), "Spine_02": (n + w(p, 1.6 * k, 2, -.08), w(p, -1.8, 1, -.04), 0), "Spine_03": (n + w(p, 2.0 * k, 2, -.14), w(p, -2.2, 1, -.08), 0), "Spine_04": (2 * n + w(p, 2.2 * k, 2, -.20), w(p, -2.2, 1, -.12), 0), "Neck_01": (2 * n + w(p, 2.4 * k, 2, -.26), w(p, 1.5, 1, -.1), 0), "Neck_02": (2 * n + w(p, 2.0 * k, 2, -.32), w(p, 2.5, 1, -.1), 0), "Head": (3 * n + 2 + w(p, -3.0 * k, 2, -.30), w(p, 3, 1, -.05), w(p, -3, 1, .2)), "Jaw": (1 - 3 * k + w(p, 2.5, 2, -.4), 0, 0),
            "Arm_L_01": (w(p, 6, 2, -.25), w(p, 4, 1), 0), "Arm_L_02": (w(p, 8, 2, -.32), 0, 0), "Arm_L_03": (w(p, 12, 2, -.4), 0, 0), "Arm_R_01": (w(p, 2, 2, -.2), 0, 0), "Shell_L": (0, 0, 1.5 + w(p, 2.2 * k, 2, -.12)), "Shell_R": (0, 0, -1.5 + w(p, 2.2 * k, 2, .30)), "Shell_Face": (w(p, 2.0 * k, 2, -.15), w(p, 1.5, 1), 0)}
    if ok("Walk"): gait2("Walk", 1.6, .85, {n: (a, d, .16, 10, 20, 5) for n, (a, d) in WAVE6.items()}, body(1., .4))
    # 달리기: 셋씩 번갈아 딛되 뒤가 조금 먼저. 활을 앞으로 뻗는다
    if ok("Run"): gait2("Run", .60, 4.2, {n: (a, .37, .26, 14, 26, 7) for n, a in dict(BL=.0, FL=.07, MR=.04, BR=.5, FR=.57, ML=.54).items()}, body(1.7, 1.6))
    # 물어 치기: 활을 뒤로 당겼다가 채찍처럼 풀며 앞으로 뻗어 문다. 왼손이 뒤따라 할퀸다
    if ok("Attack1"): clip("Attack1", 1.9, [(0, END), (.35, {"Hips@": (-.10, .02, Z - .06), "Hips": (2, 0, 0), **arc(3, 6, 6, 6, 4, 4, y=2), "Head": (10, 4, 0), "Jaw": (0, 0, 0)}), (.72, {"Hips@": (-.20, .03, Z - .09), "Hips": (4, 1, 1), **arc(6, 13, 12, 10, 8, 6, y=3), "Head": (16, 6, 4), "Jaw": (-16, 0, 0), "Arm_L_01": (18, 16, 0), "Arm_L_02": (14, 0, 0), "Arm_L_03": (18, 0, 0), "Arm_R_01": (6, 0, 0), "Shell_L": (0, 0, 5), "Shell_R": (0, 0, -5), **{n: o0 for n in LN6}}), (.82, {"Hips@": (-.21, .03, Z - .09), **arc(6, 14, 12.5, 11, 8, 6, y=3), "Jaw": (-20, 0, 0)}),
        (.92, {"Hips@": (.10, 0, Z - .08), "Hips": (0, 0, 0), **arc(-8, -8, 2, 10, 10, 8), "Head": (8, 0, 0), "Jaw": (-24, 0, 0), "Arm_L_01": (20, 6, 0), "FL": (.12, 0, .08, 8, 0, 0), "FR": o0}), (1.0, {"Hips@": (.24, -.02, Z - .10), "Hips": (-2, -2, 0), **arc(-11, -10, 3, 20, 20, 15, y=-1), "Head": (8, -3, -3), "Jaw": (6, 0, 0), "FL": (.26, 0, 0, 0, 0, 0), "Arm_L_01": (-14, -10, 0), "Arm_L_02": (-10, 0, 0), "Arm_L_03": (-10, 0, 0), "Shell_L": (0, 0, -1), "Shell_R": (0, 0, 1), "Shell_Face": (5, 0, 0)}), (1.10, {"Hips@": (.26, -.02, Z - .12), **arc(-12, -12, 2, 18, 18, 13, y=-2.5), "Head": (2, -10, -9), "Jaw": (7, 0, 0), "Arm_L_01": (-30, -16, 0), "Arm_L_02": (-18, 0, 0)}), (1.24, {"Head": (2, 6, 8), **arc(-11, -10, 1, 15, 15, 11, y=0)}),
        (1.50, {"Hips@": (.14, 0, Z - .04), "Hips": z3, **arc(-4, -3, 0, 4, 4, 3), "Head": (2, 0, 0), "Jaw": (5, 0, 0), "FL": (.26, 0, 0, 0, 0, 0), "Arm_L_01": z3, "Arm_L_02": z3, "Arm_L_03": z3, "Arm_R_01": z3, "Shell_Face": z3}), (1.66, {"FL": (.12, 0, .10, 10, -4, 0)}), (1.8, {"FL": o0, "Hips@": (.01, 0, Z - .02)}), (1.9, END)], hit=.98)
    # 덮쳐 뛰기: 게임이 맞는 순간의 절반(0.60초)에 몸을 띄우고 1.20초쯤 내려앉힌다. 여기서는 웅크림 → 뻗음 → 짓누름만 만든다
    fly = lambda x, y, z, h, t: (x, y, z + .10, h, t * .4, .85)
    if ok("Attack2"): clip("Attack2", 2.2, [(0, END), (.30, {"Hips@": (-.10, 0, Z - .20), "Hips": (-1, 0, 0), **arc(1, 4, 5, 4, 2, 2), "Head": (12, 0, 0), "Jaw": (0, 0, 0)}), (.50, {"Hips@": (-.18, 0, Z - .30), "Hips": (2, 0, 0), **arc(3, 9, 9, 7, 4, 4), "Head": (16, 0, 0), "Jaw": (-6, 0, 0), "Arm_L_01": (10, 0, 0), "Shell_L": (0, 0, -3), "Shell_R": (0, 0, 3), **{n: o0 for n in LN6}}), (.60, {"Hips@": (.02, 0, Z - .06), "Hips": (9, 0, 0), **arc(0, 3, 6, 10, 8, 6), "FL": (.05, 0, .10, 20, -10, .3), "FR": (.05, 0, .10, 20, -10, .3), "ML": o0, "MR": o0, "BL": o0, "BR": o0}),
        (.72, {"Hips@": (.10, 0, Z + .24), "Hips": (11, 0, 2), **arc(-4, -2, 6, 13, 12, 8), "Head": (10, 0, 0), "Jaw": (-22, 0, 0), "FL": fly(.34, .10, .34, 18, -12), "FR": fly(.38, -.10, .38, 18, -12), "ML": fly(.0, .10, .12, 24, -10), "MR": fly(.0, -.10, .12, 24, -10), "BL": fly(-.30, .02, .06, 38, -12), "BR": fly(-.30, -.02, .06, 38, -12), "Arm_L_01": (18, 16, 0), "Arm_L_02": (14, 0, 0), "Arm_L_03": (18, 0, 0), "Arm_R_01": (30, 26, 0), "Arm_R_02": (50, 0, 0), "Arm_R_03": (24, 0, 0), "Shell_L": (0, 0, 9), "Shell_R": (0, 0, -9), "Shell_Face": (6, 0, 0)}), (1.0, {"Hips@": (.14, 0, Z + .24), "Hips": (3, 0, 1), **arc(-8, -6, 4, 14, 12, 8), "Jaw": (-26, 0, 0), "FL": fly(.42, .10, .26, 4, -4), "FR": fly(.42, -.10, .26, 4, -4), "ML": fly(.12, .10, .18, 14, -6), "MR": fly(.12, -.10, .18, 14, -6), "BL": fly(.02, .02, .22, 30, -8), "BR": fly(.02, -.02, .22, 30, -8)}),
        (1.18, {"Hips@": (.16, 0, Z + .0), "Hips": (-3, 0, 0), **arc(-11, -10, 3, 19, 18, 13), "Head": (10, 0, 0), "Jaw": (-24, 0, 0), "FL": (.34, .06, 0, 0, 0, 0), "FR": (.34, -.06, 0, 0, 0, 0), "ML": (.10, .06, 0, 0, 0, 0), "MR": (.10, -.06, 0, 0, 0, 0), "BL": (.06, 0, .10, 14, 0, 0), "BR": (.06, 0, .10, 14, 0, 0), "Arm_L_01": (0, 0, 0), "Arm_R_01": (10, 0, 0)}), (1.28, {"Hips@": (.20, 0, Z - .22), "Hips": (-3, 0, 0), **arc(-11, -10, 2, 17, 18, 15), "Head": (8, 0, 0), "Jaw": (4, 0, 0), "BL": (.08, 0, 0, 0, 0, 0), "BR": (.08, 0, 0, 0, 0, 0), "Arm_L_01": (-30, -10, 0), "Arm_L_02": (-16, 0, 0), "Arm_L_03": z3, "Arm_R_01": (-16, 10, 0), "Arm_R_02": (0, 0, 0), "Arm_R_03": z3, "Shell_L": (0, 0, -4), "Shell_R": (0, 0, 4), "Shell_Face": (13, 0, 0)}), (1.40, {"Hips@": (.20, 0, Z - .20), "Shell_Face": (9, 0, 0), "Head": (4, 7, 7), "Shell_L": (0, 0, 2), "Shell_R": (0, 0, -2)}),
        (1.72, {"Hips@": (.14, 0, Z - .07), "Hips": z3, **arc(-3, -3, 0, 3, 3, 2), "Head": (0, 0, 0), "FL": (.34, .06, 0, 0, 0, 0), "FR": (.34, -.06, 0, 0, 0, 0), "ML": (.10, .06, 0, 0, 0, 0), "MR": (.10, -.06, 0, 0, 0, 0), "BL": (.08, 0, 0, 0, 0, 0), "BR": (.08, 0, 0, 0, 0, 0), "Arm_L_01": z3, "Arm_L_02": z3, "Arm_R_01": z3, **SH}), (1.84, {"FL": (.16, .03, .09, 10, 0, 0), "MR": (.05, -.03, .07, 8, 0, 0), "BL": (.04, 0, .06, 8, 0, 0)}), (1.94, {"FL": o0, "MR": o0, "BL": o0, "FR": (.34, -.06, 0, 0, 0, 0), "ML": (.10, .06, 0, 0, 0, 0), "BR": (.08, 0, 0, 0, 0, 0)}), (2.04, {"FR": (.16, -.03, .09, 10, 0, 0), "ML": (.05, .03, .07, 8, 0, 0), "BR": (.04, 0, .06, 8, 0, 0)}), (2.14, {"FR": o0, "ML": o0, "BR": o0}), (2.2, END)], hit=1.20)
    if ok("Hit"): clip("Hit", .9, [(0, END), (.11, {"Hips@": (-.07, .05, Z - .07), "Hips": (1, -1.5, -3), **arc(4, 7, 7, 6, 3, 0, y=-3), "Head": (8, -10, 12), "Jaw": (-15, 0, 0), "Arm_L_01": (18, 10, 0), "Arm_L_02": (16, 0, 0), "Shell_L": (0, 0, 7), "Shell_R": (0, 0, -7), "Shell_Face": (5, 0, 0)}), (.28, {"Hips@": (-.09, .06, Z - .12), **arc(-2, -4, -4, -3, -3, -4, y=-1), "Head": (-8, -3, -4), "Jaw": (2, 0, 0), "Arm_L_01": (-6, 0, 0), "Shell_L": (0, 0, -2), "Shell_R": (0, 0, 2)}), (.55, {"Hips@": (-.03, .02, Z - .05), "Hips": (0, 0, 1), **arc(1, 1, 1, 1, 1, 1, y=1), "Head": (3, 3, 0), "Shell_L": (0, 0, 1), "Shell_R": (0, 0, -1)}), (.9, END)])
    # 쓰러짐: 활이 치솟아 떨다가 힘이 풀려 제 등 위로 접히고, 머리가 옛 얼굴 옆 땅에 떨어진다. 다리는 바깥으로 미끄러진다
    if ok("Death"):
        out = {}; [out.update(K.sprawl(n, (.06, -.04, -.62), *q)) for n, q in dict(FL=(.80, 58, 14), FR=(.70, -66, -6), ML=(.86, 48, -10), MR=(.76, 60, 12), BL=(.72, -62, 8), BR=(.84, -50, -12)).items()]; half = {k: tuple(v * .45 for v in q) for k, q in out.items()}
        E = {"Hips@": (.06, -.04, -.62), "Hips": (0, 7, -4), "Spine_01": (-14, -4, 0), "Spine_02": (-32, -9, 0), "Spine_03": (12, -12, 0), "Spine_04": (16, -12, 4), "Neck_01": (10, -8, 6), "Neck_02": (16, 4, 6), "Head": (22, 10, 10), "Jaw": (-8, 4, 0), "Arm_L_01": (-10, 20, 0), "Arm_L_02": (30, 0, 0), "Arm_R_01": (20, -10, 0), "Shell_Face": (17, 0, 0), "Shell_Body": z3, "Shell_L": (0, 0, 24), "Shell_R": (0, 0, -20), **out}
        E = lie(E, {"Hips@": (0, 0, .10), "Hips": (2, 0, 2), "Spine_02": (6, 0, 0), "Spine_03": (8, 0, 0), "Spine_04": (8, 0, 0), "Neck_01": (10, 0, 0), "Neck_02": (10, 0, 6), "Head": (12, 0, 8), "Jaw": (6, 0, 0), "Shell_Face": (6, 0, 0), "Arm_L_01": (20, 20, 0), "Arm_L_02": (20, 0, 0), "Arm_R_01": (20, 20, 0), "Arm_R_02": (20, 0, 0)}, ["Hips", "Shell_Body", "Head", "Jaw", "Neck_02", "Arm_L_03"], 1800, press=dict(Hips=.09, Shell_Body=.09)); up_ = lambda k, d: (E[k][0] + d, *E[k][1:])
        clip("Death", 3.6, [(0, END), (.35, {"Hips@": (-.05, .03, Z - .05), "Hips": (3, 0, 2), **arc(5, 10, 9, 8, 6, 5, y=2), "Head": (20, 6, 8), "Jaw": (-22, 0, 0), "Arm_L_01": (26, 10, 0), "Arm_L_02": (20, 0, 0), "Shell_L": (0, 0, 7), "Shell_R": (0, 0, -7), **{n: o0 for n in LN6}}), (.60, {"Head": (16, -6, -8), **arc(4, 10, 10, 9, 6, 5, y=-2)}), (.85, {"Hips@": (-.02, .0, Z - .12), "Head": (20, 5, 6), "Hips": (0, 0, -3), "FL": o0, "BR": o0, "FR": (.0, -.03, 0, 0, 0, 0)}), (1.15, {"Hips@": (.03, -.03, Z - .28), "Hips": (-4, 0, -6), **arc(-3, -4, 2, 8, 6, 4, y=-4), "Head": (4, 0, 0), "Jaw": (-8, 0, 0), **half}),
            (1.50, {**{k: E[k] for k in ("Hips", "Shell_Face", "Shell_L", "Shell_R", "Arm_L_01", "Arm_L_02", "Arm_R_01")}, "Hips@": (.06, -.04, E["Hips@"][2]), "Spine_01": up_("Spine_01", 2), "Spine_02": up_("Spine_02", 7), "Spine_03": up_("Spine_03", 4), "Spine_04": up_("Spine_04", 5), "Neck_01": up_("Neck_01", 7), "Neck_02": up_("Neck_02", 6), "Head": up_("Head", 0), "Jaw": (-12, 0, 0), **out}), (1.62, {"Hips@": (.06, -.04, E["Hips@"][2] + .05), "Shell_L": (0, 0, 29), "Shell_R": (0, 0, -25)}), (1.78, {**E, "Hips@": E["Hips@"], "Jaw": (-14, 0, 0)}), (1.90, {"Neck_01": up_("Neck_01", 3), "Neck_02": up_("Neck_02", 3), "Head": up_("Head", 3), "Hips@": E["Hips@"]}), (2.05, {**E}), (2.5, {"Jaw": (-10, 4, 0), "Spine_02": up_("Spine_02", 1.5)}), (2.9, {**E}), (3.6, {**E})], settle=.09)
    # 울음: 껍질을 비집고 활을 세워 올리며 벌어진 껍질을 떤다
    if ok("Roar"): clip("Roar", 2.9, [(0, END), (.50, {"Hips@": (-.06, 0, Z - .14), "Hips": (-2, 0, 0), **arc(-3, -4, -4, -4, -4, -4), "Head": (-6, 0, 0), "Jaw": (6, 0, 0), "Shell_L": (0, 0, -4), "Shell_R": (0, 0, 4)}), (.95, {"Hips@": (-.04, 0, Z + .02), "Hips": (3, 0, 0), **arc(5, 11, 11, 11, 9, 8, y=1.5), "Head": (24, 5, 5), "Jaw": (-26, 0, 0), "Arm_L_01": (18, 28, 0), "Arm_L_02": (14, 0, 0), "Arm_L_03": (16, 0, 0), "Arm_R_01": (14, -8, 0), "Shell_L": (0, 0, 10), "Shell_R": (0, 0, -10), "Shell_Face": (6, 0, 0)}), *[(1.10 + .12 * i, {"Head": (25, (-4, 4)[i % 2], (-5, 5)[i % 2]), "Jaw": ((-28, -24)[i % 2], 0, 0), "Shell_L": (0, 0, (6, 11)[i % 2]), "Shell_R": (0, 0, (-6, -11)[i % 2]), **arc(5, 11.5, 11 + (i % 2), 11, 9, 8, y=(-1.2, 1.2)[i % 2])}) for i in range(8)],
        (2.35, {"Hips@": (-.02, 0, Z - .08), "Hips": z3, **arc(-1, -1, 0, 0, 0, 0), "Head": (2, 0, 0), "Jaw": (0, 0, 0), "Arm_L_01": z3, "Arm_L_02": z3, "Arm_L_03": z3, "Arm_R_01": z3, **SH}), (2.9, END)])
    # 빠져나옴: 뛰쳐나온 몸이 낮게 내려앉았다가 활을 끝까지 펴고, 젖은 몸을 털고, 선다
    if ok("Emerge"): clip("Emerge", .90, [(0, {**END, "Hips@": (.14, 0, Z - .22), "Hips": (-2, 0, 0), **arc(-9, -6, 4, 16, 16, 12), "Head": (16, 0, 0), "Jaw": (-14, 0, 0), "Arm_L_01": (16, 16, 0), "Arm_L_02": (16, 0, 0), "Arm_R_01": (20, 20, 0), "Arm_R_02": (50, 0, 0), "Arm_R_03": (24, 0, 0), "FL": (.10, .04, 0, 0, 0, 0), "FR": (.10, -.04, 0, 0, 0, 0)}), (.24, {"Hips@": (0, 0, Z + .05), "Hips": (3, 0, 0), **arc(4, 11, 12, 13, 12, 10), "Head": (22, 0, 0), "Jaw": (-26, 0, 0), "Arm_L_01": (20, 30, 0), "Arm_L_02": (16, 0, 0), "Arm_R_01": (30, -20, 0), "Arm_R_02": (50, 0, 0), "FL": (.10, .04, 0, 0, 0, 0), "FR": (.10, -.04, 0, 0, 0, 0)}),
        *[(.33 + .07 * i, {"Hips": (3 - .5 * i, (-2, 2)[i % 2], (3, -3)[i % 2]), **arc(4 - i * .7, 11 - 2 * i, 12 - 2 * i, 13 - 2.2 * i, 12 - 2 * i, 10 - 2 * i, y=(3, -3)[i % 2] * (1 - .16 * i)), "Head": (20 - 3 * i, (-9, 9)[i % 2] * (1 - .16 * i), (12, -12)[i % 2] * (1 - .16 * i))}) for i in range(5)], (.62, {"Hips@": (.0, 0, Z - .02), "FL": (.05, .02, .07, 8, 0, 0), "FR": (.10, -.04, 0, 0, 0, 0)}), (.72, {"FL": o0, "Arm_R_01": (10, -4, 0), "Jaw": (-4, 0, 0), "FR": (.06, -.02, .04, 6, 0, 0)}), (.80, {"FR": o0}), (.90, END)])
    tears(); VW = dict(view=(.8, -1, .16), at=(.25, 0, 1.35), dist=14.5, samples=8); [strip(n, 12 if n in ("Walk", "Run") else 16, **VW) for n in K.CLIPS]; bare(True)
    for n in [q for q in ("Idle", "Run", "Attack2", "Death", "Emerge") if q in K.CLIPS]: os.replace(f"{OUT_}/strip_{n}.jpg", f"{OUT_}/_keep.jpg"); strip(n, 12, **VW); os.replace(f"{OUT_}/strip_{n}.jpg", f"{OUT_}/strip_bare_{n}.jpg"); os.replace(f"{OUT_}/_keep.jpg", f"{OUT_}/strip_{n}.jpg")
    G_ = lambda L: gallery([q for q in L if q[1] in K.CLIPS]); G_([("bare_idle", "Idle", .5, (.2, 0, 1.3), (1, -.75, .1), 13), ("bare_rear", "Idle", .5, (.2, 0, 1.3), (-1, -.8, .3), 13), ("bare_dead", "Death", 3.5, (.3, 0, .5), (.9, -1, .35), 13), ("bare_out", "Emerge", .26, (.2, 0, 1.5), (1, -.7, .1), 13), ("bare_head", "Idle", 2.3, (1.35, .05, 1.9), (.9, -1, .1), 4.0)]); bare(False)
    G_([("idle", "Idle", .5, (.2, 0, 1.3), (1, -.75, .1), 13), ("bite", "Attack1", 1.02, (.5, 0, 1.3), (.7, -1, .1), 13), ("leap", "Attack2", .85, (.3, 0, 1.5), (.9, -.8, .05), 13.5), ("dead", "Death", 3.5, (.3, 0, .5), (.9, -1, .35), 13), ("dead2", "Death", 3.5, (.3, 0, .5), (.4, 1, .5), 13), ("roar", "Roar", 1.3, (.4, 0, 1.7), (1, -.6, .05), 13), ("rear", "Roar", 1.3, (.0, 0, 1.4), (-1, -.8, .35), 13)])
    if "film" not in a_ and only is None: save2([(9500, 9000), (4000, 3600)], radius=1.1, height=2.8)
#END
if __name__ == "__main__":
    NM = "hive_molter"; a_ = sys.argv[sys.argv.index("--") + 1:]; OUT_, STEP = a_[0], a_[1]; SIZE = int(a_[2]) if len(a_) > 2 and a_[2].isdigit() else 4096
    if STEP == "anim": animate(); sys.exit()
    if STEP == "full" and resume(NM, OUT_, SIZE): animate(); sys.exit()
    R = two(OUT_, NM, STEP == "clay"); HEAD = (tuple(hh(.25, 0, 0)), .85); FT = (*legpts("FR")[3].xy, .15)
    if STEP in ("clay", "hi"):
        cl = STEP == "clay"; look([R[0][0], R[1][0]] + PARTS, ("side", "front", "rear", "left"), HEAD, [("foot", FT, (.8, -1, .5), .45), ("face", (1.45, 0, .75), (1, -.8, .5), .8), ("open", (-.3, 0, 1.3), (.4, .9, .9), 1.5)], cl, 24, STEP)
        for o in [R[1][0]] + R[1][2]: o.hide_render = True
        look([R[0][0]] + R[0][2], ("side", "front", "rear"), None, [("foot", FT, (.8, -1, .5), .45)], cl, 24, STEP + "_bare", mats=False)
        for o in [R[1][0]] + R[1][2]: o.hide_render = False
        for o in [R[0][0]] + R[0][2]: o.hide_render = True
        look([R[1][0]] + R[1][2], ("front", "rear"), None, [("in", (-.3, 0, 1.2), (.5, -.6, 1), 1.4)], cl, 24, STEP + "_husk", mats=False); sys.exit()
    JF = [(tuple(hh(.45, 0, -.12)), .34, .25), (tuple(hh(.22, .33, .12)), .17, .2), ((.95, .65, 1.2), .28, .35), ((.28, -.55, 1.2), .28, .35)] + [(tuple(legpts(n)[i]), r_, .45) for n in ("FL", "ML", "BL") for i, r_ in ((1, .22), (2, .18), (3, .26))]
    JS = [((1.5, 0, .7), .42, .5)] + [(tuple(legpts(n)[i]), r_, .5) for n in ("FL", "ML", "BL") for i, r_ in ((1, .28), (2, .24), (3, .30))]
    finish2(R, (19500, 22500), (JF, JS), SIZE, [f"Leg_{n}_04" for n in LN6], {"Head": 1.7, "Jaw": 1.5, "Neck": 1.15, "Spine": 1.1}); load2(NM, OUT_); W = [bpy.data.objects["Mesh"]]; EXL = [("foot", FT, (.8, -1, .5), .45), ("face", (1.45, 0, .75), (1, -.8, .5), .8), ("open", (-.3, 0, 1.3), (.4, .9, .9), 1.5)]
    look(W, ("side", "front", "rear", "left"), HEAD, EXL, samples=40, tag="low", mats=False); S_, H_ = part(W[0], 1, "s"), part(W[0], 0, "h"); W[0].hide_render = H_.hide_render = True; look([S_], ("side", "front", "rear"), HEAD, (("foot", FT, (.8, -1, .5), .45),), samples=40, tag="low_bare", mats=False); S_.hide_render = True; H_.hide_render = False; look([H_], ("front", "rear"), None, [("in", (-.3, 0, 1.2), (.5, -.6, 1), 1.4)], samples=40, tag="low_husk", mats=False); animate()
