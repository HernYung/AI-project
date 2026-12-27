"""외팔이 한 짝(creature_onearm.py 군체, creature_longarm.py 토착)이 함께 쓰는 몸. 빚기와 피부는 합격한 시안 alien_concept.beast와 alien_skin을 그대로 이어 쓰고, 여기서는 게임에 넣을 수 있게 바꾼다.
  - 살덩이마다 움직일 뼈를 적는다(ctx). 시안은 뼈가 없었다.
  - 덧붙인 조각(껍질, 이, 발톱)의 면을 줄인다. 점액 실은 넣지 않는다.
  - 젖은 자리와 비치는 핏줄까지 굽는다(build_mats).
  - 동작용: 자세에 "FL^": (끄덕임, 돌리기, 기울기) = 손목에서 손만 돌리기, "FL%": (도,) = 어깨~손목 축으로 팔꿈치 돌리기, SOLVE["jaw"] = 다문 입까지의 각도.
build(st)  st 0 = 토착, 2 = 흡수됨."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import creature_kit as K; from creature_kit import *
import alien_concept as AC, alien_skin as AS, creature_uvfix, creature_lod
save = creature_lod.save(18000, 7000)
# ---------- 뼈를 적는 살, 가벼운 조각 ----------
CTX = [None, "Head", 0]
def ctx(bones_, part=None): CTX[0] = tuple(bones_); CTX[1] = part or bones_[-1]
class BoneBody(Body):
    def _add(s, f, lo, hi, k, cut, tag, bn, sym, half): super()._add(f, lo, hi, k, cut, tag, bn or CTX[0], sym, half)
def horn2(pts, r, bone, mat="horn", sides=8, n=3, flat=1., up=(0, 0, 1), sym=False, ridge=0., tip=.06):
    """시안의 이·발톱을 적은 면으로. 토착의 발톱은 무디다."""
    big = mat == "bone"
    if big and CTX[2] == 0:
        r = [r[0] * 1.06, r[1] * 1.12, max(r[-1], r[0] * .52)]; tip = .4
        if pts[0][0] < 0: a, b, c = map(V, pts); r = [r[0] * 1.30, r[0] * 1.22, r[0] * .70]; pts = [tuple(a), tuple(a.lerp(b, .75) - V((0, 0, .012))), tuple(a.lerp(b, 1.35) - V((0, 0, .040)))]
    if big and pts[0][2] < .5: pts = [(x, y, max(z, q * .9 + .004)) for (x, y, z), q in zip(pts, r)]
    return K.horn(pts, r, CTX[1] if bone == "b0" else bone, "claw" if big else mat, (10 if big else 5) if CTX[2] else 9, 3 if big else 2, flat, up, sym, 0., tip)
def eye2(c, r, look_, bone, **k): return K.eye(c, r, look_, "Head", seg=18 if r > .04 else 10)
AC.horn, AC.eye = horn2, eye2; tb, bl, h_ = AC.tb, AC.bl, None
def husk(rows, bone, t=.03, nu=30, nv=16, rough=.05):
    """자란 큰 판(AC.husk와 같은 모양, 면은 1/6)."""
    sh = K.shell(rows, bone, t, nu, nv); o = sh.o; P = getP(o); g = lambda n: (lambda a: (o.data.attributes[n].data.foreach_get("value", a), a)[1])(np.empty(len(P), F32)); A, C_ = g("pv"), g("pu"); nz = noise(P / (rows[1][2] * .5), 7); P = P + getN(o.data) * (t * (.16 * np.sin(A * 17 + nz * 1.2) * (1 - A * A) + .22 * np.abs(np.sin(C_ * 8 + 2.4 * A * A + nz)) ** 6))[:, None]; w = max(r_[2] for r_ in rows); Q = P / (w * .55); off = np.stack([noise(Q, 40 + i) for i in range(3)], 1) * w * rough + np.stack([noise(Q * 3.7, 50 + i) for i in range(3)], 1) * w * rough * .4; setP(o, P + off); C = np.array([r_[0] for r_ in rows]); [setA(o, k, np.full(len(P), v, F32)) for k, v in dict(pl=float(np.linalg.norm(np.diff(C, axis=0), axis=1).sum()) / 2, sd=AC.rnd.random(), vm=0., va=0., vb=1.).items()]
# ---------- 재질 ----------
def k_doe(s):
    """순한 초식수의 눈: 어두운 밤색 홍채, 옆으로 긴 큰 눈동자, 흰자가 거의 없다."""
    t = s.attr("t"); fib, big = s.noise(.005, 5, dist=1.), s.noise(.03, 3); col = s.mix(s.ramp(t, .12, .24), lin((112, 70, 34)), lin((58, 34, 20))); col = s.scale(col, s.add(1., s.var(fib, 1.3))); col = s.mix(s.ramp(t, .25, .29), col, lin((24, 16, 12))); col = s.mix(s.ramp(t, .32, .37), col, s.scale(lin((70, 54, 44)), s.add(1., s.var(big, .5))))
    return s.mix(s.ramp(t, .155, .135), col, lin((5, 4, 4))), .07, s.var(fib, 0.)
K.KIND["doe"] = k_doe
_bm = K.build_mats
def build_mats():
    """시안의 겉(AS.finish)이 셰이더로 얹던 젖은 자리와 청록 핏줄을 구울 수 있는 색과 거칠기로 옮긴다."""
    U = _bm(); u = AOS[0]; ru = u ** .62; m = bpy.data.materials.get("body")
    if "body" not in U: return U
    use, tx = U["body"]; nt = m.node_tree; use("orm"); em = next(n for n in nt.nodes if n.type == "EMISSION"); orm = em.inputs[0].links[0].from_node; rl = orm.inputs[1].links[0].from_socket; use("color"); src = em.inputs[0].links[0].from_socket; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); s = AS.peek(m)
    w = s.ramp(s.add(s.mul(s.attr("damp"), .80), s.var(s.noise(.09 * ru, 5, dist=.8, off=31), 1.5)), .38, .78); col = s.mix(w, src, s.scale(src, .62)); ro = s.clamp(s.fmix(s.mul(w, .85), rl, .24), .14, .97); s.l(ro, b.inputs["Roughness"]); s.l(ro, orm.inputs[1])
    g = s.attr("glow"); e = AS.fcell(s, AS.flow(s, .20 * ru, 2.6, False, 11.), 1.7)[0]; e2 = AS.fcell(s, AS.flow(s, .075 * ru, 2.4, False, 13.), 1.5)[0]; on = s.mul(s.ramp(g, .15, .60), s.ramp(s.noise(.16 * ru, 4, off=33), .44, .62), s.add(1., s.mul(s.attr("crust"), -.85))); wide = s.clamp(s.add(s.ramp(e, .085, .0), s.mul(s.ramp(e2, .06, .0), .55)))
    col = s.mix(s.mul(s.clamp(s.add(s.ramp(e, .030, .004), s.mul(s.ramp(e2, .022, .002), .6))), on, .42), s.mix(s.mul(wide, on, .28), col, lin((76, 86, 82))), lin((44, 82, 78))); s.l(col, b.inputs["Base Color"])
    def use2(kind):
        use(kind)
        if kind == "color": s.l(col, em.inputs[0])
    use("normal"); U["body"] = (use2, tx); return U
K.build_mats = build_mats
# ---------- 몸 ----------
SPB = ["Hips", "Spine_01", "Spine_02", "Spine_03"]
def build(st, name, out, clay=False):
    """몸을 빚는다. 돌려주는 것: (고해상도 그물, Body, 머리 자리 함수 h). BONES에는 진짜 뼈대가 남는다."""
    CTX[2] = st; AC.LINE[name] = "bare" if st else "bare0"; h0 = .0112 if not clay else .02; AC.ROOT = os.path.dirname(out); start(name, out); AC.begin(name, h0, 1.35, 8); B = AC.B = BoneBody(h0); rnd = AC.rnd; f = lambda a, c: c if st else a; low = f(0, .09); FOLD, surf, basis, limb, socket = AC.FOLD, AC.surf, AC.basis, AC.limb, AC.socket
    MATS["claw"] = MATS["bone"]
    if not st: MATS["eye"] = dict(MATS["eye"], L=[layer("doe")]); MATS["tooth"] = dict(L=[layer("tooth", base=(150, 128, 92), root=(84, 58, 40), rough=.5, u=3.)], dust=None, dz=(0, .5), cavity=.5, edge=.1)
    # ---- 머리는 목 뿌리를 축으로 돌려 놓는다
    off = V((0, -.05, .16)) if st else V((0, 0, 0)); pv = V((.95, 0, 2.34)); M = (Matrix.Rotation(rad(-20), 3, "Z") @ Matrix.Rotation(rad(9), 3, "Y") @ Matrix.Rotation(rad(10), 3, "X")) if st else Matrix.Identity(3); h = lambda *p: pv + off + M @ (V(p) - pv); hd = lambda *p: M @ V(p); rot = tuple(math.degrees(v) for v in M.to_euler()); jw = f(.105, .17)
    SP = f([(-1.15, 0, 1.55), (-.65, 0, 1.76), (.02, 0, 2.02), (.46, 0, 2.30)], [(-1.15, .02, 1.50), (-.66, .03, 1.82), (-.02, .06, 2.20), (.40, .10, 2.50)]); SR = f([(.40, .46), (.53, .58), (.56, .70), (.44, .54)], [(.40, .45), (.50, .56), (.58, .74), (.52, .60)])
    AL = f([(.36, .50, 2.12), (.10, .64, 1.34), (.46, .62, .64), (.54, .62, .20)], [(.40, .82, 2.54), (.42, 1.46, 1.78), (1.02, 1.46, .98), (1.22, 1.38, .50)]); RL = f([.37, .24, .19, .165], [.48, .345, .355, .36])
    # ---- 진짜 뼈대
    S_ = [V(p) for p in SP]; T = lambda x: S_[0].lerp(S_[1], x * 3) if x < 1 / 3 else S_[1].lerp(S_[2], x * 3 - 1) if x < 2 / 3 else S_[2].lerp(S_[3], x * 3 - 2); D = {}
    def bn(n, p, a, b): D[n] = (p, V(a), V(b))
    bn("Root", None, (0, 0, 0), (.4, 0, 0)); bn("Hips", "Root", T(0), T(.25)); bn("Spine_01", "Hips", T(.25), T(.5)); bn("Spine_02", "Spine_01", T(.5), T(.76)); bn("Spine_03", "Spine_02", T(.76), T(1)); bn("Neck_01", "Spine_03", T(1), pv + off); bn("Neck_02", "Neck_01", pv + off, h(1.38, 0, 2.30)); bn("Head", "Neck_02", h(1.38, 0, 2.30), h(2.40, 0, 1.95)); bn("Jaw", "Head", h(1.54, 0, 2.05), h(2.34, 0, 1.70 - jw * .93)); bn("Tail_01", "Hips", (-1.40, .02, 1.72), (-1.76, .04, 1.42)); bn("Tail_02", "Tail_01", (-1.76, .04, 1.42), (-1.86, .02, 1.00))
    for s, n in ((1, "L"), (-1, "R")):
        z = -low * s; k_ = [(-1.08, .36 * s, 1.52 + z), (-.62, .50 * s, .98 + z * .5), (-1.20, .50 * s, .52), (-1.02, .50 * s, .11), (-.70, .54 * s, .05)]; [bn(f"Leg_B{n}_{i + 1:02d}", "Hips" if i == 0 else f"Leg_B{n}_{i:02d}", k_[i], k_[i + 1]) for i in range(4)]
    for s, n in ((1, "L"), (-1, "R")):
        if st and s < 0: continue
        a = [V((q[0], q[1] * s, q[2])) for q in AL]; bn(f"Shoulder_{n}", "Spine_03", V((a[0].x - .06, a[0].y * .42, a[0].z + .12)) if not st else (.36, .30, 2.56), a[0]); e = f(V((.58, .62 * s, .11)), V((1.28, 1.38, .13))); t = f(V((.90, .62 * s, .05)), V((1.86, 1.34, .05))); q = [a[0], a[1], a[2], e, t]; [bn(f"Leg_F{n}_{i + 1:02d}", f"Shoulder_{n}" if i == 0 else f"Leg_F{n}_{i:02d}", q[i], q[i + 1]) for i in range(4)]
    AR2 = [(.46, -.50, 2.38), (.84, -.74, 2.08), (1.10, -.60, 2.22), (1.20, -.56, 2.10)]
    if st:
        bn("Arm_R_01", "Spine_03", AR2[0], AR2[1]); bn("Arm_R_02", "Arm_R_01", AR2[1], AR2[2]); bn("Arm_R_03", "Arm_R_02", AR2[2], (1.26, -.50, 1.98))
        mc, md, mu = V((.06, -.575, 1.80)), V((.56, -.82, .02)).normalized(), V((-.66, -.40, -.64)); mu = (mu - md * mu.dot(md)).normalized(); ms = mu.cross(md)
        for n, g in (("Maw_01", 1), ("Maw_02", -1)): bn(n, "Spine_02", mc + ms * g * .20 - mu * .34, mc + ms * g * .20 + mu * .34)
    LG = lambda n, top: [top] + [f"Leg_{n}_{i:02d}" for i in range(1, 5)]
    # ---- 몸통
    ctx(SPB); tb(SP, SR, .15); bl((-.34, .02, 1.60 + .10 * (st == 2)), (.66, .50, .43), .15); ctx(["Spine_02", "Spine_03"] + (["Shoulder_L"] if st else ["Shoulder_L", "Shoulder_R"])); tb([(.40, -.50, f(2.18, 2.28)), (.36, .0, f(2.42, 2.56)), (.40, f(.50, .82), f(2.18, 2.58))], [.33, .36, f(.33, .47)], .15)
    for s, n in ((1, "L"), (-1, "R")):
        ctx(SPB)
        for i in range(6): x = -.78 + .21 * i; B.muscle((x + .08, .40 * s, 2.26 + .10 * i * .6), (x - .10, .46 * s, 1.42 + .04 * i), .055, (0, .10 * s, 0), .06, tag="hide")
        ctx(LG("B" + n, "Hips")); z = -low * s; K_ = V((-.62, .50 * s, .98 + z * .5)); H = V((-1.20, .50 * s, .52)); limb([(-1.08, .36 * s, 1.52 + z), K_, H, (-1.02, .50 * s, .11)], [.39, .22, .12, .125], 3, .34, 40, (1, .12 * s, 0), claw=f(.55, 1.)); B.muscle((-1.18, .40 * s, 1.72 + z), (-.72, .56 * s, 1.10), .20, (.05, .10 * s, .02), .05, tag="hide"); bl(K_ + V((.17, 0, .01)), (.085, .10, .12), .03); tb([K_ + V((.10, 0, .30)), K_ + V((.20, 0, .13)), K_ + V((.20, 0, -.09)), K_.lerp(H, .45) + V((.10, 0, 0))], [.05, .035, .03, .02], .03, ax=False); tb([K_.lerp(H, .35) + V((-.12, 0, -.02)), H + V((-.10, 0, .12)), H + V((-.10, 0, -.02))], [.05, .030, .045], .03, ax=False); bl(H + V((-.07, 0, .02)), (.09, .08, .09), .04)
    ctx(["Hips", "Tail_01", "Tail_02"]); tb([(-1.40, .02, 1.72), (-1.78, .04, 1.42), (-1.86, .02, 1.02)], [.14, .068, .028], .10)
    # ---- 앞다리
    gd = lambda s: [AC.pol(1, a * s) for a in (-34, 2, 38)]
    def hand(e, D_):
        for d in D_:
            d = V(d).normalized(); L = rnd.uniform(.92, 1.08); a = e + d * .20 * L + V((0, 0, .06)); b = e + d * .36 * L + V((0, 0, -.04)); tb([e, a, b], [.16, .125, .100], .08, ax=False); FOLD.append((tuple(a), tuple((b - e).normalized()), .13, .055, .012, None)); q = (b - a).normalized(); w = .098
            AC.horn([tuple(b - q * .05 + V((0, 0, .02))), tuple(V((*(b + d * .13).xy, .083))), tuple(V((*(b + d * .21).xy, .056)))], [w, w * .82, w * .5], "b0", "bone")
    ctx(LG("FL", "Shoulder_L")); limb(AL, RL, 0, mus=f(4, 5))
    if not st:
        ctx(["Leg_FL_03", "Leg_FL_04"]); hand(V((.56, .62, .14)), gd(1)); AR = [(x, -y, z) for x, y, z in AL]; ctx(LG("FR", "Shoulder_R")); limb(AR, RL, 0, mus=4); ctx(["Leg_FR_03", "Leg_FR_04"]); hand(V((.56, -.62, .14)), gd(-1))
        for A_, n in ((AL, "FL"), (AR, "FR")):                                                                                      # 팔꿈치 머리와 손목뼈
            ctx(LG(n, "Shoulder_" + n[1])[1:4]); a, b, c = V(A_[0]), V(A_[1]), V(A_[2]); B.muscle(tuple(a.lerp(b, .45)), tuple(b.lerp(c, .55)), .22, (.02, 0, 0), .10, tag="hide"); bl(b + V((-.20, 0, .05)), (.085, .075, .13), .05); tb([b + V((-.21, 0, .02)), b.lerp(c, .4) + V((-.13, 0, 0)), b.lerp(c, .85) + V((-.09, 0, 0))], [.055, .032, .022], .04, ax=False); bl(c + V((.12, .06, .02)), (.055, .06, .075), .035); bl(c + V((.12, -.06, .02)), (.055, .06, .075), .035); bl(c + V((-.12, 0, -.02)), (.05, .06, .06), .04)
            for i, F_ in enumerate(FOLD):
                if (V(F_[0]) - b).length < .02: FOLD[i] = F_[:4] + (F_[4] * .35,) + F_[5:]
    else:
        PALM = V((1.26, 1.38, .20)); ctx(["Leg_FL_03", "Leg_FL_04"]); bl(PALM + V((.02, 0, -.03)), (.44, .41, .20), .12)
        for a, L in ((-55, .85), (-8, 1.08), (40, .92), (128, .62)):
            ctx(["Leg_FL_03"] if a > 90 else ["Leg_FL_03", "Leg_FL_04"]); d = AC.pol(1, a); tb([PALM + V((0, 0, .08)), PALM + d * .38 * L + V((0, 0, .06)), PALM + d * .64 * L + V((0, 0, -.06))], [.24, .185, .140], .09, ax=False); q = PALM + d * .38 * L; FOLD.append((tuple(q), tuple(d), .16, .07, .020, None)); AC.horn([tuple(PALM + d * .54 * L + V((0, 0, -.03))), tuple(PALM + d * .86 * L + V((0, 0, -.05))), tuple(PALM + d * 1.10 * L + V((0, 0, -.17)))], [.135, .092, .010], "b0", "bone")
        ctx(LG("FL", "Shoulder_L")[1:4])
        for i in (1, 2):                                                                                                               # 팔꿈치와 손목: 겹겹이 접힌 속살
            c = V(AL[i]); d = (V(AL[i + 1]) - V(AL[i - 1])).normalized(); _, s, u = basis(d); w = RL[i]
            for j in range(4): z = (j - 1.5) * .105; tb([c + d * (z + .02 * math.sin(a * 2 + j)) + (s * math.cos(a) + u * math.sin(a)) * w * rnd.uniform(1.0, 1.10) for a in np.linspace(0, 2 * math.pi, 13)], [rnd.uniform(.034, .060) for _ in range(13)], .022, "hide", ax=False, n=3)
            if i == 1:
                for a0, a1, z in ((-1.2, .1, -.05), (.5, 1.3, .06), (2.2, 3.7, -.02)): tb([c + d * (z + .025 * math.sin(a * 5)) + (s * math.cos(a) + u * math.sin(a)) * w * 1.035 for a in np.linspace(a0, a1, 6)], [.010, .024, .030, .022, .028, .010], .014, "raw", ax=False, n=3)
            FOLD.append((tuple(c), tuple(d), .20, .060, .022, None))
        ctx(["Spine_03", "Arm_R_01", "Arm_R_02", "Arm_R_03"]); limb(AR2, [.17, .075, .052, .042], 3, .17, 40, (.5, .3, -.8))
    # ---- 목과 머리
    NK = ["Spine_03", "Neck_01", "Neck_02", "Head"]; HD = ["Head"]; JB = ["Head", "Jaw"]; ctx(NK); tb([S_[3] + V((-.02, 0, .02)), pv + off, h(1.40, 0, 2.32), h(1.66, 0, 2.26)], [(.42, .50), (.32, .39), (.25, .28), (.22, .23)], .12); jz = lambda x: jw * (x - 1.55) / .85
    if st: head_onearm(B, ctx, h, hd, M, rot, jz, HD, JB, jw)
    else: head_native(B, ctx, h, hd, jz, HD, JB)
    # ---- 눈, 귀, 목 옆 숨구멍
    for s in (1, -1):
        ctx(HD); er, y0 = f(.054, .050), f(.196, .185); socket(h(1.72, y0 * s, 2.255), er, hd(.28, .95 * s, .10), lid=1.40, brow=f(.8, .55)); AC.creases(h(1.72, y0 * s, 2.255), er, hd(.28, .95 * s, .10)); e_ = h(1.44, .245 * s, 2.36)
        if st: bl(e_, (.060, .035, .050), .03); bl(e_ + hd(.01, .030 * s, 0), (.030, .022, .026), .012, cut=True)
        else: tb([e_ + V((.02, -.02 * s, -.02)), e_ + V((-.06, .05 * s, .03)), e_ + V((-.17, .085 * s, .02))], [(.05, .045), (.036, .062), (.016, .022)], .03, ax=False); B.tube([tuple(e_ + V((-.02, .065 * s, .02))), tuple(e_ + V((-.07, .10 * s, .03))), tuple(e_ + V((-.13, .115 * s, .025)))], [(.016, .022), (.020, .036), (.008, .012)], .012, cut=True)
        for x, y, z, r_, lk in ((1.92, f(.176, .150), f(2.165, 2.175), .030, (.4, .9, .2)), (1.575, .230, 2.350, .026, (.1, .95, .3))): socket(h(x, y * s, z), r_ * f(.92, 1.12), hd(lk[0], lk[1] * s, lk[2]), lid=1.9)
        ctx(NK)
        for i in range(4): o = hd(0, s, .12); c = AC.hit(h(1.30 - .125 * i, .30 * s, 2.24 + .015 * i), o, .5); d_, s2, u2 = basis(o); tb([c + (s2 * .042 * math.cos(a) + u2 * .075 * math.sin(a)) for a in np.linspace(0, 6.2832, 9)], [.020] * 9, .02, ax=False, n=3); B.tube([tuple(c + o * .03 + u2 * .045), tuple(c + o * .02), tuple(c + o * .03 - u2 * .045)], [.012, .026, .012], .01, tag="wet", cut=True, n=4)
    AC.FINE.append((tuple(h(1.95, 0, 2.05)), .40)); FOLD.append((tuple(pv + off + V((.12, 0, -.20))), tuple(hd(1, 0, -.1)), .34, .115, .032, tuple(hd(0, 0, -1)))); [FOLD.append(((.42, .52 * s, 1.80), (0, .3 * s, 1), .26, .10, .026, None)) for s in (1, -1)]; FOLD.append(((-.86, 0, 1.40), (1, 0, .3), .22, .12, .022, (0, 0, -1)))
    # ---- 껍질: 머리 방패, 등, 팔
    ctx(HD); hs = [(h(1.00, 0, 2.560), hd(-.05, 0, 1), .200, .40), (h(1.30, 0, 2.640), hd(.05, 0, 1), .275, .36), (h(1.56, 0, 2.555), hd(.28, 0, 1), .265, .30), (h(1.84, 0, 2.385), hd(.45, 0, .9), .165, .22), (h(2.07, 0, 2.225), hd(.50, 0, .85), .075, .15)]; tb([h(1.80, 0, 2.31), h(1.48, 0, 2.43), h(1.20, 0, 2.52)], [(.13, .05), (.20, .07), (.17, .08)], .08, ax=False); SH_ = [([(tuple(a - V(b).normalized() * .006), tuple(b), c, d) for a, b, c, d in hs], .05, "Head")]
    ctx(SPB); zr = [q[1] for q in SR]; SV = [V(q) for q in SP]; tb([surf(SV, zr, x, 0)[0] + V((-.30, 0, .95)) * (surf(SV, zr, x, 0)[3] - .035) for x in (.02, .25, .5, .75, 1.)], [(.19, .11), (.29, .13), (.33, .13), (.31, .13), (.22, .11)], .10, ax=False); SH_ += [(*q, b) for q, b in zip(AC.plates_on(SP, zr, [(.72, 1.0, (-.15, 0, 1), .30), (.44, .76, (-.35, 0, 1), .39), (.18, .48, (-.4, 0, 1), .36), (.0, .22, (-.6, 0, 1), .24)], .045), ("Spine_03", "Spine_02", "Spine_01", "Hips"))]
    if st: SH_ += [(*q, b) for q, b in zip(AC.plates_on(AL, RL, [(.0, .20, (.1, .75, .7), .38), (.45, .60, (-.15, 1, .1), .25)], .045), ("Leg_FL_01", "Leg_FL_02"))]
    if st:                                                                                                                             # 옆구리의 입: 양 입술이 저마다 뼈 하나를 따른다
        AC.maw_horn = None; ctx(["Spine_02", "Maw_01", "Maw_02"]); keep = AC.horn
        def side(pts, r, bone, mat="tooth", *a, **k): CTX[1] = "Maw_01" if (V(pts[0]) - mc).dot(ms) > 0 else "Maw_02"; return keep(pts, r, bone, mat, *a, **k)
        AC.horn = side; AC.maw(tuple(mc), tuple(md), tuple(mu), .145, .50, .42, 19, .21, 3, .24, 0, bite=.0); AC.horn = keep; ctx(SPB); [bl((rnd.uniform(-1.0, -.4), -rnd.uniform(.38, .52), rnd.uniform(1.5, 2.2)), rnd.uniform(.06, .14), .05, "sac") for _ in range(8)]
    for n, (x, y, g) in dict(BL=(-.85, .53, .55), BR=(-.85, -.53, .55), FL=f((.72, .62, .60), (1.35, 1.38, 1.0)), **({} if st else dict(FR=(.72, -.62, .60)))).items(): B._add(lambda P: P[:, 2] - .006, (x - g, y - g, -.5), (x + g, y + g, .02), .02, True, "hide", [f"Leg_{n}_03", f"Leg_{n}_04"], False, "y")          # 땅에 눌린 평평한 발바닥
    RM = [q for i, (rows, _, b) in enumerate(SH_) for q in (ctx([b]) or AC.collar(rows, .024 if i == 0 else .034))]
    def rim(R):
        i_ = np.nonzero(R.P[:, 2] > .5)[0]; m = np.full(len(R.P), 9., F32); P_ = R.P[i_]; q_ = np.full(len(i_), 9., F32)
        for c in RM[::2]: q_ = np.minimum(q_, ((P_ - arr(c)) ** 2).sum(1))
        m[i_] = q_; return np.exp(-m / .055 ** 2)
    gap = lambda R: sum(np.exp(-(((R.P - arr(AL[i])) ** 2).sum(1) / .42 ** 2) ** 2) for i in (1, 2))
    def armor(R):
        """큰 팔 바깥의 갑각: 시안처럼 빽빽하지 않게, 살이 넓게 드러나고 몇 무리만 남는다."""
        if not st: return 0
        on = sm(.80, 1.20, R.P[:, 1]); _, rd, _ = R.plates(.17 * 1.35, 11); grp = sm(.02, .34, R.fbm(.62, 2, 57) + .10); return on * (1.95 * sm(-.05, .40, R.N @ arr((-.42, .82, .40))) * grp - .45 - 1.6 * (rd > .60))
    HI = AC.skin(lambda R: 1.05 * rim(R) * (1 - .8 * np.exp(-((R.P - arr(tuple(h(1.55, 0, 2.45)))) ** 2).sum(1) / .45 ** 2)) * sm(-.35, .25, R.fbm(.10, 2, 47)) - (2.2 * gap(R) if st else 0) - .74 + 1.0 * sm(.25, .9, R.N[:, 2]) * sm(1.9, 2.5, R.P[:, 2]) * sm(1.0, .6, R.P[:, 0]) + (.45 * sm(.9, .5, R.P[:, 2]) * sm(.25, .45, R.P[:, 2]) * (np.abs(R.P[:, 1]) > .3)) * (R.P[:, 0] > -.2) * (1 if not st else R.P[:, 1] < .8) + armor(R), .17, f(.026, .038), miss=f(.16, .0), glow=(lambda R: sm(.62, .95, R.P[:, 1]) * sm(.5, .9, R.P[:, 2]) * (1 - .6 * sm(2.5, 2.9, R.P[:, 2]))) if st else None, lipw=f((.014, .003), (.03, .008)))
    [husk(rows, b, th, rough=.035) for rows, th, b in SH_]; BONES.clear(); BONES.update(D); HI.name = "High"; cnt = {}
    for o in PARTS: k = o.data.materials[0].name; cnt[k] = cnt.get(k, 0) + len(tris(o.data))
    log("조각 삼각형", cnt, sum(cnt.values())); return HI, B, h
def head_onearm(B, ctx, h, hd, M, rot, jz, HD, JB, jw):
    """시안 그대로의 머리: 벌어진 입과 어긋난 이."""
    rnd, FOLD = AC.rnd, AC.FOLD; ctx(HD); tb([h(1.52, 0, 2.27), h(1.86, 0, 2.14), h(2.18, 0, 1.98), h(2.42, 0, 1.862)], [(.215, .22), (.155, .175), (.112, .122), (.074, .066)], .05); bl(h(1.98, 0, 2.17), (.20, .075, .075), .07, rot=rot)
    ctx(JB, "Jaw"); tb([h(1.48, 0, 2.04), h(1.80, 0, 1.915 - jz(1.80)), h(2.12, 0, 1.80 - jz(2.12)), h(2.36, 0, 1.700 - jz(2.36))], [(.15, .13), (.115, .09), (.085, .062), (.075, .045)], .05, ax=False)
    for s in (1, -1): B.muscle(tuple(h(1.50, .15 * s, 2.30)), tuple(h(1.74, .125 * s, 1.93 - jz(1.74))), .10, tuple(hd(0, .035 * s, 0)), .04, tag="hide"); ctx(HD); tb([h(1.90, .13 * s, 2.13), h(1.70, .19 * s, 2.24), h(1.50, .20 * s, 2.28)], [.035, .045, .04], .05, ax=False); ctx(JB, "Jaw")
    zs = lambda x: float(np.interp(x, (1.85, 2.2, 2.36, 2.60), (1.965, 1.850, 1.752, 1.690))); B.tube([tuple(h(x, 0, zs(x) - jz(x) * .5)) for x in (2.60, 2.38, 2.12, 1.84)], [(.20, .020 + jz(2.60) * .46), (.18, .016 + jz(2.38) * .46), (.17, .007 + jz(2.12) * .44), (.10, .004 + jz(1.84) * .30)], .010, tuple(hd(0, 0, 1)), tag="wet", cut=True); AC.MAWS.append((tuple(h(2.25, 0, zs(2.25))), .20, .03)); ctx(HD)
    for s in (1, -1): n_ = h(2.385, .066 * s, 1.895); bl(n_, (.060, .026, .034), .035); B.tube([tuple(n_ + hd(.030, .050 * s, -.004)), tuple(n_ + hd(.0, .016 * s, .004)), tuple(n_ + hd(-.050, -.022 * s, .012))], [(.013, .020), (.015, .021), .013], .010, cut=True); FOLD.append((tuple(h(1.92, .12 * s, 1.98)), tuple(hd(.9, 0, -.35)), .10, .045, .012, None)); FOLD.append((tuple(h(2.36, .08 * s, 1.93)), tuple(hd(.85, 0, -.4)), .08, .045, .008, None))
    for x in np.linspace(1.98, 2.36, 7): x = x + rnd.uniform(-.015, .015); w_ = float(np.interp(x, (1.9, 2.18, 2.42), (.150, .118, .098))); z_ = float(np.interp(x, (1.86, 2.18, 2.42), (2.14, 1.98, 1.862))); q = float(np.interp(x, (1.86, 2.18, 2.42), (.172, .126, .086))); tb([h(x + .03 * math.cos(rad(a)) ** 2, w_ * math.sin(rad(a)), z_ + q * math.cos(rad(a))) for a in np.linspace(-78, 78, 7) * rnd.uniform(.6, 1.)], [.009, .013, .016, .017, .016, .013, .009], .016, ax=False, n=3)
    for s in (1, -1): B.ball(tuple(h(2.60, .175 * s, 1.88)), (.17, .105, .20), .025, tuple(math.degrees(v) for v in (M @ Matrix.Rotation(rad(-28 * s), 3, "Z")).to_euler()), tag="hide", cut=True)
    for s in (1, -1): tb([h(1.90, .085 * s, 2.255), h(2.08, .062 * s, 2.135), h(2.26, .048 * s, 2.035), h(2.40, .040 * s, 1.945), h(2.47, .022 * s, 1.885)], [.020, .026, .024, .024, .014], .022, ax=False, n=4)
    tb([h(2.36, -.082, 1.826), h(2.455, -.046, 1.806), h(2.485, 0, 1.800), h(2.455, .046, 1.806), h(2.36, .082, 1.826)], [.016, .020, .018, .020, .016], .025, ax=False)
    lo_ = lambda x: zs(x) - jz(x) * .95 - .030; X_ = np.linspace(1.96, 2.36, 7)
    def root(x, y, g):
        z0 = zs(x) - jz(x) * .5
        for k in (1., .85, .7, .5):
            T = np.linspace(0, .17, 60); i = np.nonzero(B.sdf(arr([tuple(h(x, y * k, z0 - g * a)) for a in T])) < -.003)[0]
            if len(i): return h(x, y * k, z0 - g * float(T[i[0]]))
    TE = [(x, y * s, 1) for s in (1, -1) for x, y in zip(np.linspace(1.98, 2.34, 8), [.062] * 8)] + [(2.375, -.036, 1), (2.385, 0, 1), (2.375, .036, 1)] + [(x, float(np.interp(x, (2.0, 2.2, 2.38), (.092, .080, .058))) * s, -1) for s in (1, -1) for x in np.linspace(1.98, 2.36, 8)] + [(2.42, -.028, -1), (2.42, .028, -1)]
    TE = [(x, y, g, root(x, y, g)) for x, y, g in TE]; TE = [q for q in TE if q[3] is not None]; GU = [(g, [q for q in (root(x, y * s, g) for x in X_) if q is not None]) for s in (1, -1) for y, g in ((.066, 1), (.078, -1))]
    for g, q in GU: ctx(["Jaw"] if g > 0 else HD); len(q) > 2 and tb(q, [.022 * rnd.uniform(.8, 1.2) for _ in q], .014, "wet", ax=False, n=3)
    ctx(["Jaw"]); tb([h(2.36, -.068, lo_(2.36) - .012), h(2.415, 0, lo_(2.40) - .012), h(2.36, .068, lo_(2.36) - .012)], [.024] * 3, .014, "wet", ax=False); B.tube([tuple(h(1.86, 0, lo_(1.9) - .01)), tuple(h(2.10, .01, lo_(2.1) + .02)), tuple(h(2.30, .015, lo_(2.3) + .012))], [(.050, .024), (.044, .020), (.022, .010)], .015, tuple(hd(0, 0, 1)), tag="wet")
    for x, y, g, b in TE:
        if rnd.random() < .12: continue
        ctx(["Jaw"] if g > 0 else HD); k = rnd.choice((.6, .8, 1., 1.35)) * .85; sharp = rnd.random() < .65; l = (rnd.uniform(.06, .13) if sharp else rnd.uniform(.030, .050) * k); w = .0165 * k ** .7; e = hd(rnd.uniform(-.25, .35), rnd.uniform(-.25, .25) + .15 * np.sign(y), g); AC.horn([tuple(b - e * .030), tuple(b + e * l * .5 + e * .008), tuple(b + e * l + hd(-l * .15, 0, 0))], [w * 1.05, w, w * (.10 if sharp else .55)], "b0", "tooth")
def head_native(B, ctx, h, hd, jz, HD, JB):
    """토착의 머리. 시안의 긴 주둥이·방패·옆눈은 지키고 악어로 읽히던 것을 바꿨다: 위아래로 깊은 둥근 콧등, 뭉툭하고 늘어진 윗입술, 짧은 입, 두툼한 볼, 밖으로 보이지 않는 이."""
    rnd, FOLD = AC.rnd, AC.FOLD; ctx(HD); tb([h(1.52, 0, 2.25), h(1.84, 0, 2.115), h(2.10, 0, 1.975), h(2.30, 0, 1.865)], [(.215, .240), (.182, .228), (.160, .205), (.146, .172)], .06); bl(h(2.06, 0, 2.125), (.22, .10, .095), .10, rot=(0, 25, 0)); bl(h(2.345, 0, 1.855), (.118, .142, .142), .07)
    bl(h(2.425, 0, 1.755), (.070, .112, .098), .05)                                                                                    # 늘어진 윗입술 끝
    ctx(JB, "Jaw"); tb([h(1.46, 0, 2.03), h(1.78, 0, 1.885 - jz(1.78)), h(2.08, 0, 1.745 - jz(2.08)), h(2.29, 0, 1.660 - jz(2.29))], [(.170, .165), (.145, .135), (.118, .100), (.100, .072)], .05, ax=False)
    for s in (1, -1): B.muscle(tuple(h(1.47, .165 * s, 2.27)), tuple(h(1.80, .125 * s, 1.88 - jz(1.80))), .125, tuple(hd(0, .035 * s, 0)), .06, tag="hide"); ctx(HD); tb([h(1.92, .150 * s, 2.09), h(1.72, .20 * s, 2.215), h(1.50, .21 * s, 2.27)], [.035, .045, .04], .06, ax=False); ctx(JB, "Jaw")
    zs = lambda x: float(np.interp(x, (1.95, 2.15, 2.32, 2.60), (1.872, 1.802, 1.735, 1.640))); B.tube([tuple(h(x, 0, zs(x) - jz(x) * .5)) for x in (2.62, 2.36, 2.16, 1.99)], [(.20, .014 + jz(2.62) * .46), (.18, .010 + jz(2.36) * .46), (.16, .006 + jz(2.16) * .42), (.12, .004 + jz(1.99) * .26)], .012, tuple(hd(0, 0, 1)), tag="wet", cut=True); AC.MAWS.append((tuple(h(2.28, 0, zs(2.28))), .12, .03)); ctx(HD)
    for s in (1, -1):
        tb([h(1.99, .138 * s, 1.880), h(2.14, .140 * s, 1.822), h(2.28, .130 * s, 1.760), h(2.40, .082 * s, 1.705), h(2.445, 0, 1.688)], [(.026, .034), (.030, .046), (.032, .052), (.030, .046), (.028, .040)], .035, ax=False, n=4)   # 이를 덮는 윗입술
        n_ = h(2.385, .100 * s, 1.895); bl(n_, (.050, .034, .044), .035); B.tube([tuple(n_ + hd(.045, .040 * s, -.012)), tuple(n_ + hd(.012, .016 * s, .006)), tuple(n_ + hd(-.045, -.012 * s, .020))], [(.012, .024), (.016, .027), .014], .012, cut=True)
        FOLD.append((tuple(h(1.96, .13 * s, 1.92)), tuple(hd(.8, 0, -.5)), .11, .048, .012, None)); FOLD.append((tuple(h(2.30, .10 * s, 1.84)), tuple(hd(.75, 0, -.55)), .10, .045, .009, None)); FOLD.append((tuple(h(1.62, .20 * s, 2.02)), tuple(hd(.6, 0, -.8)), .14, .060, .012, None))
    for x in np.linspace(2.02, 2.32, 6): x = x + rnd.uniform(-.015, .015); w_ = float(np.interp(x, (1.9, 2.18, 2.42), (.172, .140, .110))); z_ = float(np.interp(x, (1.84, 2.10, 2.30), (2.115, 1.975, 1.865))); q = float(np.interp(x, (1.84, 2.10, 2.30), (.214, .180, .140))); tb([h(x + .03 * math.cos(rad(a)) ** 2, w_ * math.sin(rad(a)), z_ + q * math.cos(rad(a))) for a in np.linspace(-74, 74, 7) * rnd.uniform(.6, 1.)], [.008, .012, .014, .015, .014, .012, .008], .018, ax=False, n=3)
    ctx(["Jaw"]); lo_ = lambda x: zs(x) - jz(x) - .012
    tb([h(2.04, .100, lo_(2.04) - .02), h(2.18, .096, lo_(2.18) - .008), h(2.31, .070, lo_(2.31) - .002), h(2.365, 0, lo_(2.36) - .002), h(2.31, -.070, lo_(2.31) - .002), h(2.18, -.096, lo_(2.18) - .008), h(2.04, -.100, lo_(2.04) - .02)], [.022, .026, .026, .026, .026, .026, .022], .028, ax=False)       # 아랫입술
    B.tube([tuple(h(1.98, 0, lo_(1.98) + .0)), tuple(h(2.12, 0, lo_(2.12) + .012)), tuple(h(2.26, 0, lo_(2.26) + .010))], [(.050, .022), (.046, .020), (.026, .012)], .015, (0, 0, 1), tag="wet")
    for i in range(-2, 3): c = h(2.325 - .009 * i * i, .021 * i, lo_(2.32) + .006); K.horn([tuple(c - V((.004, 0, .03))), tuple(c + V((.004, 0, .008))), tuple(c + V((.012, 0, .026)))], [.0115, .0118, .0085], "Jaw", "tooth", 6, 2, 1., (1, 0, 0), tip=.5)                       # 풀을 뜯는 낮은 앞니
# ---------- 동작 도우미 ----------
SOLVE = dict(jaw=0.); _solve = K.solve
def solve(pose):
    """creature_kit.solve에 손목 돌리기("다리^"), 팔꿈치 돌리기("다리%"), 다문 입 기준을 더한다."""
    if SOLVE["jaw"]: j = pose.get("Jaw", (0, 0, 0)); pose = {**pose, "Jaw": (j[0] + SOLVE["jaw"], j[1], j[2])}
    fr = [n for n in SOLVE.get("stiff", ()) if n in K.LEGS]; [K.LEGS[n].update(free=True) for n in fr]          # 굵은 팔: 닿지 않는다고 손목을 저절로 꺾지 않는다
    G, H, miss = _solve(pose); [K.LEGS[n].update(free=False) for n in fr]
    for n, l in K.LEGS.items():
        c = l["c"][l["ik"]:]; a = pose.get(n + "%"); r = pose.get(n + "^")
        if a and abs(a[0]) > 1e-4: u = (H[c[2]] - H[c[0]]).normalized(); Q = Matrix.Rotation(rad(a[0]), 3, u); h = H[c[0]]; H[c[1]] = h + Q @ (H[c[1]] - h); G[c[0]], G[c[1]] = Q @ G[c[0]], Q @ G[c[1]]
        if r and max(map(abs, r)) > 1e-4: Q = Rq(r); e = H[c[2]]; H[c[3]] = e + Q @ (H[c[3]] - e); G[c[2]], G[c[3]] = Q @ G[c[2]], Q @ G[c[3]]
    return G, H, miss
K.solve = solve
def gait2(name, period, speed, legs, body, shift={}, wide={}, mod=None):
    """다리마다 땅에 붙은 비율이 다른 걸음(절뚝임). legs = {다리: (발이 닿는 때 0~1, 붙은 비율, 드는 높이, 뒤꿈치 들림, 접힘, 발끝 숙임)}. mod(p, 자세)로 마지막에 덧붙인다."""
    period = round(period * FPS) / FPS; ph = lambda l, t: (t / period - legs[l][0]) % 1; g = lambda l, t: ph(l, t) < legs[l][1] - 1e-6
    def fn(t):
        p = (t / period) % 1; q = dict(body(p))
        for l, (_, duty, lift, heel, fold, dip) in legs.items():
            u = ph(l, t); S_ = speed * period * duty
            if u < duty: a = u / duty; x, z = S_ * (.5 - a), 0; h = heel * float(sm(.60, 1, a)) ** 1.5; toe = 0
            else:
                a = (u - duty) / (1 - duty); v = -min(speed * period * (1 - duty), .5 * S_); x = (2 * a ** 3 - 3 * a * a + 1) * -S_ / 2 + (a ** 3 - 2 * a * a + a) * v + (3 * a * a - 2 * a ** 3) * S_ / 2 + (a ** 3 - a * a) * v; z = lift * math.sin(math.pi * a ** .8) ** 1.3; h = heel * (1 - float(sm(0, .3, a))) + fold * math.sin(math.pi * min(1, a * 1.15)) ** 2 * (1 - a * .4) - .2 * fold * float(sm(.6, .85, a)) * float(sm(1, .9, a)); toe = -dip * math.sin(math.pi * min(1, a * 1.4)) ** 2 + 10 * float(sm(.6, .85, a)) * float(sm(1, .93, a))
            q[l] = (x + shift.get(l, 0), wide.get(l, 0), z, h, toe)
        return mod(p, q) if mod else q
    bake_clip(name, period, fn, True, g, speed, info=dict(speed=speed))
def strip(name, n, view=(.35, -1, .12), at=(.3, .2, 1.45), dist=15., wh=(520, 400), cols=4, t0=0., t1=None, samples=12, lens=70):
    """동작 하나를 크게 이어 붙인 그림 strip_이름.jpg. 눈으로 볼 때 쓴다."""
    gpu(samples); play(name, 1); stage([bpy.data.objects["Mesh"]], human=False); w, h = wh; L = K.INFO[name]["length"]; t1 = L if t1 is None else t1; R = []
    for i in range(n): play(name, 1 + 30 * (t0 + (t1 - t0) * i / (n if K.INFO[name]["loop"] and t1 == L else n - 1))); p = shot("_s", at, view, dist, wh, lens); im = bpy.data.images.load(p, check_existing=False); x = np.empty(w * h * 4, F32); im.pixels.foreach_get(x); R.append(x.reshape(h, w, 4)); bpy.data.images.remove(im)
    while len(R) % cols: R.append(np.zeros_like(R[0]))
    A = np.concatenate([np.concatenate(R[i:i + cols], 1) for i in range(0, len(R), cols)][::-1], 0); im = bpy.data.images.new("s", A.shape[1], A.shape[0]); im.pixels.foreach_set(A.ravel()); im.filepath_raw = f"{K.OUT}/strip_{name}.jpg"; im.file_format = "JPEG"; im.save(); os.remove(f"{K.OUT}/_s.jpg"); log("연속 그림", name)
def gallery(L, samples=40, res=(1000, 800)):
    """동작 가운데 한 순간을 크게 본다. L = [(이름, 동작, 초, 가운데, 방향, 거리)]."""
    gpu(samples)
    for n, c, s, at, d, dist in L: play(c, 1 + 30 * s); stage([bpy.data.objects["Mesh"]], human=False); shot(f"g_{n}", at, d, dist, res)
    log("순간 그림", [q[0] for q in L])
