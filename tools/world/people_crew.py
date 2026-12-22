"""동면한 사람 4종(cryo_crew)과 동면 장치의 상태 조각(cryo_pod_states). people_build.py가 부른다.
둘 다 배의 동면 장치(ship_kit.cryo)와 원점·방향이 같다: 원점 = 바닥 가운데, 앞 = -Y. 장치와 같은 자리에 놓으면 맞는다."""
from people_kit import *
import people_kit as pk

# 몸 좌표: 엉덩관절 높이 = 0, 앞 +X, 위 +Z, 1 = 10cm (키 1.72m 기준). s = 키 배율, crown = 장치 안 머리끝 높이, L·R = (손목 자리, 늘어뜨린 팔인가)
CREW = dict(
    A=dict(s=.985, sh=1.04, hip=1.0, belly=1.12, fem=0, flex=30, skin="skinA", bow=9, turn=-7, crown=21.35, L=((.95, 2.12, -.25), 1), R=((1.42, -.62, 1.35), 0), jaw=1.08, nose=1.1),
    B=dict(s=.930, sh=.86, hip=1.04, belly=.92, fem=1, flex=16, skin="skinB", bow=12, turn=10, crown=20.95, L=((1.36, .50, 2.05), 0), R=((1.46, -.42, 1.55), 0), jaw=.88, nose=.86),
    C=dict(s=1.020, sh=.96, hip=.94, belly=.90, fem=0, flex=38, skin="skinC", bow=15, turn=3, crown=21.45, L=((.90, 2.05, -.35), 1), R=((.90, -2.05, -.35), 1), jaw=.98, nose=1.0),
    D=dict(s=.905, sh=.92, hip=1.12, belly=1.24, fem=1, flex=10, skin="skinD", bow=7, turn=-12, crown=20.70, L=((1.50, .80, 1.05), 0), R=((1.40, -.55, 3.30), 0), jaw=.94, nose=.94))
def hand_sdf(b, w, d, n, t, curl=1.):
    """맨손에 가까운 손. w 손목, d 손가락 쪽, n 손바닥이 보는 쪽, t 엄지 쪽."""
    w, d, n, t = V(w), V(d).normalized(), V(n), V(t); n = (n - d * n.dot(d)).normalized(); t = (t - d * t.dot(d) - n * t.dot(n)).normalized()
    b.tube([w - d * .25, w + d * .2, w + d * .62, w + d * .95], [(.27, .21), (.34, .20), (.42, .17), (.38, .14)], .08, up=tuple(n))
    for o, L, r, c in ((.30, .84, .088, 14), (.10, .94, .092, 18), (-.11, .88, .088, 24), (-.30, .70, .078, 32)):
        p = w + d * (.92 - abs(o - .05) * .25) + t * o; P = [p]; A = 0
        for k, l in enumerate((.46, .30, .24)): A += rad(c * curl * (1, 1.5, 1)[k]); p = p + (d * cos(A) + n * sin(A) + t * o * .06) * (L * l); P.append(p)
        b.tube(P, [r * 1.05, r, r * .94, r * .80], .035, n=4)
    p = w + d * .18 + t * .26; b.tube([p, p + (d * .55 + t * .42 + n * .15) * .55, p + (d * .72 + t * .44 + n * .28) * .85, p + (d * .85 + t * .40 + n * .40) * 1.08], [.17, .13, .105, .085], .07, n=4)

def crew(key):
    c = CREW[key]; s, sh, hw, fem, bl, jw, ns = (c[k] for k in ("s", "sh", "hip", "fem", "belly", "jaw", "nose")); fx = rad(c["flex"]); sides = (("L", 1), ("R", -1))
    M = T(0, .50, c["crown"] - 8.15 * s) @ Matrix.Rotation(-pi / 2, 4, "Z") @ Matrix.Scale(s, 4) @ T(-.20, 0, 0); MI = M.inverted()
    wall = lambda x, y, z: MI @ V((x, y, z)); zz = lambda z: (M @ V((0, 0, z))).z                                     # wall = 장치 좌표(10cm)의 자리를 몸 좌표로
    # ----- 몸통과 팔다리
    b = ck.Body(.062); b.tube([(-.05, 0, -.75), (-.05, 0, .15), (.0, 0, 1.6), (.03, 0, 3.0), (-.02, 0, 4.2), (-.14, 0, 5.0)], [(1.25 * hw, .80), (1.58 * hw, 1.0), ((1.10 if fem else 1.28) * (.5 + .5 * bl), .84 * (.4 + .6 * bl)), (1.42 * sh, 1.0), (1.60 * sh, 1.04), (1.15 * sh, .72)], .3, up=(1, 0, 0))
    if bl > 1: b.ball((.50, 0, 1.15), (.75 * bl, 1.05 * bl, 1.0), .5)
    b.ball((.72, .70 * sh, 3.72 if fem else 4.0), (.50, .60, .58) if fem else (.40, .78, .50), .38, sym=True); b.tube([(-.10, 0, 4.7), (.05, 0, 6.2)], [.56, .52], .3); b.tube([(-.18, .3, 5.75), (-.10, 1.30 * sh, 5.02)], [.36, .34], .4, sym=True); b.ball((-.06, 1.86 * sh, 4.72), (.58, .52, .68), .3, sym=True); b.ball((-.60, .74 * hw, -.18), (.72, .84, .88), .35, sym=True)
    HP, KN, AN, TO, WR, EL = {}, {}, {}, {}, {}, {}
    for q, sg in sides:
        e = 1 + .10 * sg; h = V((-.02, sg * .88 * hw, -.12)); k = h + V((sin(fx * e), sg * .035, -cos(fx * e))) * 4.15; a = k + V((-sin(fx * .9), -sg * .02, -cos(fx * .9))) * 3.95; d = V((.62, sg * .16, -.78)).normalized(); t = a + d * 2.0; HP[q], KN[q], AN[q], TO[q] = h, k, a, t
        b.tube([h, h.lerp(k, .35), h.lerp(k, .75), k], [(.98 * hw, 1.02), (.88 * hw, .94), (.64, .68), (.56, .60)], .28, up=(1, 0, 0)); b.ball(k + V((.10, 0, .02)), (.52, .46, .60), .22)
        b.tube([k, k.lerp(a, .3), k.lerp(a, .7), a], [(.54, .54), (.56, .58), (.42, .42), (.33, .35)], .2, up=(1, 0, 0)); b.ball(k.lerp(a, .30) - V((.24, 0, 0)), (.42, .44, .85), .3)
        b.ball(a - V((.22, 0, .22)), (.38, .33, .40), .16); b.tube([a, a.lerp(t, .45), a.lerp(t, .8), t], [(.33, .34), (.40, .28), (.44, .20), (.34, .14)], .14, up=(-d.z, 0, d.x))
        w, far = V(c[q][0]), c[q][1]; S_ = V((-.06, sg * 1.92 * sh, 4.66)); e_ = ik(S_, w, 2.85, 2.50, (-.55, sg * (.55 if far else 1.0), -.25)); WR[q], EL[q] = w, e_; b.tube([S_, S_.lerp(e_, .4), e_, e_.lerp(w, .3), w], [(.52, .52), (.50, .54), (.40, .40), (.42, .42), (.29, .24)], .18)
    fo = folds(.62, .032, ord(key), (1, 1, 1.7)); body = flesh(b, "suitc", 11500, lambda P, N: fo(P, N) * (P[:, 2] < 5.4)); bv = bvh(body)
    zb = min(AN["L"].z, AN["R"].z) - .10; cutline(body, ((0, 0, zb), (0, 0, 1)), ((-.35, 0, 0), (1, 0, 0)), ((0, 0, 5.2), (0, 0, 1)), ((0, 0, -1.4), (0, 0, 1))); repaint(body, "suitd", lambda p: p.z < zb or (p.x < -.35 and -1.4 < p.z < 5.2))          # 등과 발은 어두운 천
    # ----- 손
    for q, sg in sides:
        w, d = WR[q], (WR[q] - EL[q]).normalized(); hb = ck.Body(.036)
        if c[q][1]: hand_sdf(hb, w, d * .8 + V((.25, 0, -.5)), (-.2, -sg, 0), (1, 0, 0), 1.0)                          # 허벅지 옆에 늘어진 손
        else: hand_sdf(hb, w, (.10, -sg, -.22 if w.z < 3 else .25), (-1, 0, -.1), (0, 0, 1), .8)                       # 배나 가슴에 얹은 손
        flesh(hb, "suitd", 1500, None, 1); hollow("rubber", [(-.10, .22), (-.10, .33), (.10, .35), (.10, .24)], w - d * .12, d, 16)
    # ----- 머리
    R = Matrix.Translation((.24, 0, 7.0)) @ Matrix.Rotation(rad(c["turn"]), 4, "Z") @ Matrix.Rotation(rad(c["bow"]), 4, "Y"); hb = ck.Body(.036); head = lambda *p: R @ V(p)
    hb.ball((-.10, 0, .20), (.98, .78, .94), .02); hb.ball((.20, 0, -.42), (.66, .60 * jw, .74), .30); hb.ball((.64, 0, -.93), (.20, .24 * jw, .17), .20); hb.tube([(.10, .52 * jw, -.42), (.50, .33 * jw, -.86)], [.14, .13], .2, sym=True)
    hb.tube([(.84, 0, .20), (.97, 0, -.02), (1.07 * (.5 + .5 * ns), 0, -.24)], [.075, .09, .125 * ns], .10); hb.ball((.90, .11 * ns, -.27), (.10, .075, .075), .05, sym=True); hb.tube([(.88, .10, .24), (.80, .36, .28), (.60, .60, .20)], [.085, .085, .07], .16, sym=True); hb.ball((.62, .46, -.16), (.20, .19, .16), .22, sym=True)
    hb.ball((.93, .31, .04), (.17, .20, .12), .13, sym=True, cut=True); hb.ball((.735, .31, .035), (.155, .185, .135), .035, sym=True); hb.tube([(.86, .13, -.62), (.88, 0, -.60), (.86, -.13, -.62)], [.055, .07, .055], .06); hb.tube([(-.10, 0, -.3), (-.20, 0, -1.5)], [.54, .56], .25)
    ov = lambda x, y, z: (y / .60) ** 2 + ((z + .12) / .86) ** 2 + 9 * (x < .12); hd = flesh(hb, "suitc", 5200, lambda P, N: np.where(ov(P[:, 0], P[:, 1], P[:, 2]) < 1, 0, .055 + .02 * fbm(P, .4, 4)), 1); repaint(hd, c["skin"], lambda p: ov(p.x, p.y, p.z) < 1.02); hv = bvh(hd); hd.data.transform(R)
    def ray(y, z, o=0.): h = hv.ray_cast(V((3, y, z)), V((-1, 0, 0))); return h[0] + V((o, 0, 0)) if h[0] is not None else V((.3, y, z))
    with grp(R):
        rim = [ray(.60 * cos(t), -.12 + .86 * sin(t)) for t in np.arange(30) * 2 * pi / 30]; strap(rim, [V((.35, p.y, p.z)) for p in rim], .13, .055, "suitd", True)
        for sg in (-1, 1):                                                                                            # 감은 눈의 속눈썹 줄과 눈썹
            pipe([ray(sg * y, z, .004) for y, z in ((.14, -.005), (.22, -.045), (.32, -.058), (.42, -.040), (.49, .0))], .013, "lash", 12, 5); pipe([ray(sg * y, z, .004) for y, z in ((.14, .245), (.28, .295), (.42, .285), (.55, .21))], .026, "lash", 12, 5, .012)
        with grp(T(.86, 0, -.47, 0, .10)):                                                                            # 산소 마스크: 코와 입을 덮는 고무 컵, 앞판, 날숨 밸브
            loft([[V((x, sy * cos(t), sz * sin(t) - .05 - .10 * (sin(t) < 0) * abs(cos(t)) + dz)) for t in np.arange(24) * 2 * pi / 24] for x, sy, sz, dz in ((-.20, .43, .52, .02), (-.08, .45, .53, .02), (.10, .38, .45, .0), (.24, .27, .32, -.03), (.30, .20, .24, -.03))], "rubber", 0)
            hollow("gun", [(.14, .20), (.14, .27), (.36, .24), (.40, .19), (.40, .13)], (0, 0, -.08), (1, 0, 0), 24); cyl((.36, 0, -.08), (.385, 0, -.08), .15, 18, m="dark"); [box((.392, 0, -.08 + k * .06), (.012, .20, .022), 0, m="steel") for k in (-1, 0, 1)]; [cyl((.05, q * .33, -.16), (.17, q * .47, -.20), .105, 16, .012, m="gun") for q in (-1, 1)]; led((.27, 0, .17), (.02, .10, .025), "EmitCyan")
        P, N = around(hv, (-.05, 0, -.18), (-.10, 0, 1), 30, .03, 3, (rad(50), rad(310))); strap(P, N, .13, .03, "fabric"); P, N = around(hv, (-.05, 0, .30), (.50, 0, 1), 26, .03, 3, (rad(38), rad(322))); strap(P, N, .10, .03, "fabric")
        for y in (.52, -.58): l, n, *_ = hv.find_nearest(V((.55, y, .33))); cyl(l, l + n * .035, .095, 14, .006, m="tape"); cyl(l + n * .03, l + n * .06, .035, 10, m="steel")
    # ----- 목 가스켓, 누빈 냉각 줄, 무릎
    hollow("suitd", [(-.18, .52), (-.18, .72), (.0, .76), (.16, .66), (.16, .50)], (-.03, 0, 5.62), (.15, 0, 1), 28); hollow("gun", [(-.05, .55), (-.05, .80), (.05, .80), (.05, .55)], (-.05, 0, 5.50), (.15, 0, 1), 28)
    def line(pts, r, k): P, N = hug(bv, pts, .012, k); pipe(P, r, "suitd", k, 5)
    for q, sg in sides:
        h, k, a = HP[q], KN[q], AN[q]
        for o in (-.28, 0, .28): line([h + V((1.4, o * 1.2 + sg * .1, .1)), h.lerp(k, .4) + V((1.3, o * 1.1, 0)), h.lerp(k, .82) + V((1.1, o * .9, 0))], .038, 16)
        for o in (-.17, .17): line([k.lerp(a, .18) + V((1, o, 0)), k.lerp(a, .55) + V((1, o, 0)), k.lerp(a, .92) + V((1, o * .8, 0))], .034, 12)
        for o in (.22, .44, .66): line([(1.6, sg * o, 4.55), (1.7, sg * o * 1.05, 3.4), (1.6, sg * o * 1.25, 2.1), (1.5, sg * o * 1.2, .9)], .036, 18)
        P, N = hug(bv, [k + V((.8, y, z)) for y, z in ((-.42, .3), (0, .42), (.42, .3))], .02, 8); strap(P, N, .10, .03, "rubber"); P, N = around(bv, h.lerp(k, .22), k - h, 26, .03, 2.2); strap(P, N, .26, .05, "fabric", True); P, N = around(bv, a.lerp(TO[q], .42), TO[q] - a, 18, .02, 1.2); strap(P, N, .22, .05, "fabric", True)
    # ----- 몸을 붙드는 띠: 가슴, 골반(뒤판 옆 고리로 간다), 어깨 둘
    for z, w_ in ((2.95, .34), (.35, .36)): P, N = around(bv, (0, 0, z), (0, 0, 1), 34, .05, 4, (rad(-128), rad(128))); strap([wall(-3.55, 1.45, zz(P[0].z))] + P + [wall(3.55, 1.45, zz(P[-1].z))], [V((0, -1, 0))] + N + [V((0, 1, 0))], w_, .055, "fabric")
    for sg in (-1, 1): P, N = hug(bv, [(-.8, sg * .95 * sh, 5.4), (0, sg * 1.02 * sh, 5.8), (.9, sg * .98 * sh, 4.6), (1.5, sg * .95 * sh, 3.0)], .05, 18); strap(P, N, .30, .06, "fabric"); buckle(tuple(P[12] + N[12] * .05), .30, (0, 0, 0))
    # ----- 가슴의 접속판과 관
    x = bv.ray_cast(V((5, 0, 2.95)), V((-1, 0, 0)))[0].x + .16; lx([(x - .14, .44, 2.60, 3.30, .10, .10), (x + .06, .40, 2.64, 3.26, .12, .12)], "gun", .03); box((x + .075, 0, 3.07), (.03, .50, .15), .008, m="dark"); [led((x + .094, -.17 + .085 * i, 3.07), (.006, .045, h), "EmitCyan") for i, h in enumerate((.05, .09, .04, .10, .06))]; [cyl((x, y, 2.62), (x + .02, y * 1.05, 2.48), .075, 12, .01, m="steel") for y in (-.24, 0, .24)]; box((x + .072, 0, 2.80), (.02, .34, .06), .004, m="orange")
    corr([head(1.24, .02, -.66), head(1.45, .10, -1.05), (x + .30, .30, 4.55), (x + .12, .30, 3.75), (x - .02, .22, 3.28)], .125, "rubber", .10); pipe([(x, -.24, 2.5), (x + .22, -.75, 2.15), (x - .1, -1.75, 2.2), wall(-3.5, -.4, zz(2.6)), wall(-3.95, -.2, zz(2.9))], .115, "rubber", 26, 8); pipe([(x, .24, 2.5), (x + .20, .80, 2.25), (x - .15, 1.85, 2.4), wall(3.5, -.3, zz(3.0)), wall(3.95, -.1, zz(3.3))], .080, "tape", 26, 8)
    # ----- 감지기와 수액관
    spots = [(1.4, .95, 4.45), (1.4, -.55, 4.75), (1.5, .55, 1.55), (1.5, -.95, .75), HP["L"].lerp(KN["L"], .55) + V((.9, .55, 0)), HP["R"].lerp(KN["R"], .35) + V((.9, -.55, 0)), AN["R"] + V((.6, 0, .5))]
    for i, p in enumerate(spots):
        p = V(p); l, n, *_ = bv.find_nearest(p); cyl(l - n * .01, l + n * .045, .16, 16, .010, m="tape"); cyl(l + n * .04, l + n * .085, .055, 10, .006, m="steel")
        if i < 6: e = V((x - .02, .30 * (1 if p.y > 0 else -1), 2.75 if p.z < 3 else 3.2)); P, N = hug(bv, [l + n * .1, l.lerp(e, .3) + V((.6, .12 * (-1) ** i, 0)), l.lerp(e, .7) + V((.7, 0, 0)), e], .05, 18); P[0] = l + n * .075; P[-1] = e; pipe(P, .022, ("rubber", "orange", "rubber")[i % 3], 24, 5)
    q, sg = sides[key in "BD"]; m_ = EL[q].lerp(WR[q], .35); l, n, *_ = bv.find_nearest(m_ + V((1, sg * .2, .1))); P, N = around(bv, m_, WR[q] - EL[q], 18, .02, 1.0); strap(P, N, .34, .035, "tape", True); cyl(l + n * .05, l + n * .16, .07, 10, .01, m="copper"); pipe([l + n * .14, l + n * .6 + V((0, sg * .3, .3)), wall(sg * 3.3, -.2, zz(3.6)), wall(sg * 3.95, .0, zz(3.9))], .035, "tape", 22, 6)
    if key == "B":                                                                                                    # 가슴 띠에 끼워 둔 사진 한 장
        Mp = fm(bv.ray_cast(V((5, .72, 4.35)), V((-1, 0, 0)))[0] + V((.05, 0, .06)), (1, .15, .25), (.1, .25, 1)); quad(Mp @ T(.016), .52, .66)
        with grp(Mp): box((0, 0, 0), (.02, .62, .80), .004, m="linen")
    if key == "D": d = (WR["R"] - EL["R"]).normalized(); [hollow(m, [(-.03, .27), (-.03, .33), (.03, .33), (.03, .27)], WR["R"] - d * (.30 + .075 * i), d, 16) for i, m in enumerate(("lining", "wool", "linen"))]          # 손목의 실 팔찌
    # ----- 장치 쪽 받침: 머리 받침과 발판
    with grp(T(*(R @ V((-.20, 0, -.05))), 0, rad(c["bow"]) * .4, rad(c["turn"]) * .4)): lx([(-1.35, 1.0, -.62, .50, .16, .16), (-.86, .92, -.55, .44, .14, .14)], "rubber", .06); [box((-.72, sg * .98, -.05), (.95, .24, .80), .09, (0, 0, -sg * .22), m="fabric") for sg in (-1, 1)]
    zf = (MI @ V((0, 0, 4.42))).z; a, z_ = max(TO["L"].x, TO["R"].x), min(TO["L"].z, TO["R"].z) - .16
    if z_ > zf: lx([(a - 1.9, 1.35, zf, z_ + .45, .1, .05), (a - .9, 1.35, zf, z_ + .0, .1, .05), (a + .25, 1.30, zf, z_, .1, .1)], "dark", .04)
    [o.data.transform(M) for o in sk.OBJ]; o = part("Crew_" + key); v = np.array([p.co for p in o.data.vertices]); print("G 크루", key, "키(m)", round(1.713 * s, 2), "발판 여유(cm)", round((z_ - zf) * 10, 1), "장치 안 범위(10cm)", v.min(0).round(2), v.max(0).round(2), flush=True); return o

def cryo_crew():
    FOLD.update(suitc=(1.6, .07), suitd=(1.6, .06), fabric=(5, .012)); COAT.update({"*": ("frost", .80), "skinA": ("frost", .85), "skinB": ("frost", .85), "skinC": ("frost", .80), "skinD": ("frost", .85), "lash": ("frost", 1.2), "suitc": ("frost", .95), "suitd": ("frost", .95)})
    P = [crew(k) for k in CREW]
    def shots(out):
        t = ENV["TAG"]; O = bpy.data.objects; sk.OBJ = []; sk.cryo(); pod = part("PODBODY"); flat([], "", "", 0); link = bpy.context.scene.collection.objects.link
        for i, k in enumerate(CREW):
            O[f"Crew_{k}"].location.x = i * 1.25
            if i: d = pod.copy(); link(d); d.location.x = i * 1.25
        stage(out, "x"); fr_ = bpy.data.materials["Frost"].node_tree.nodes["Principled BSDF"].inputs["Alpha"]; fr_.default_value = .22; snap(f"{out}/{t}_pods.jpg", (1.875, 0, 1.25), (0, -1, .03), 7.6, 50, (1600, 900)); body = lambda n: n.startswith("Crew")
        snap(f"{out}/{t}_front.jpg", (1.875, 0, 1.28), (0, -1, .03), 6.4, 50, (1600, 760), body); snap(f"{out}/{t}_side.jpg", (1.875, 0, 1.28), (.75, -1, .15), 6.4, 50, (1600, 760), body)
        for i, k in enumerate(CREW): snap(f"{out}/{t}_face{k}.jpg", (i * 1.25, 0, CREW[k]["crown"] / 10 - .19), (.22 - .1 * i, -1, .10), 1.25, 60, (700, 700), body)
    return P, dict(parent={}, scale=.1, apart={f"Crew_{k}": (12. * i, 0, 0) for i, k in enumerate(CREW)}, points={f"Face_{k}": (0, -.75, c["crown"] - 1.2 * c["s"]) for k, c in CREW.items()}), {}, shots

# ====================================================== 동면 장치의 상태 조각 (m) ======================================================
def arc(r, n): return [((.41 + r) * cos(t), -.12 - (.24 + r) * sin(t)) for t in np.linspace(pi, 0, n)]
def pane(name, m, r=.006, n=24, k=8):
    """UV가 0~1인 휜 유리 한 장(u = 왼쪽→오른쪽, v = 아래→위)."""
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); G = [[bm.verts.new((x, y, z)) for x, y in arc(r, n)] for z in np.linspace(.44, 2.16, k + 1)]
    for j in range(k):
        for i in range(n - 1):
            f = bm.faces.new((G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]))
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))): l[uv].uv = (a / (n - 1), b / k)
    sk.raw(bm, m); return part(name)
def ferns(n, N, seed, reach):
    """유리 가장자리와 쇠 띠에서 안쪽으로 자란 고사리 모양 얼음 결정. 크기 1.04 x 1.72 m 유리의 덮인 정도(0~)."""
    g = np.random.default_rng(seed); wd, ht = 1.04, 1.72; k = g.random(N); s = g.random(N); x, y, a = np.zeros(N), np.zeros(N), np.zeros(N); L = reach * g.uniform(.25, 1, N) ** 1.6
    for lo, hi, X, Y, A in ((0, .26, 0 * s, s * ht, 0), (.26, .52, 0 * s + wd, s * ht, pi), (.52, .74, s * wd, 0 * s, pi / 2), (.74, .80, s * wd, 0 * s + ht, -pi / 2), (.80, .85, s * wd, 0 * s + .54, pi / 2), (.85, .90, s * wd, 0 * s + .54, -pi / 2), (.90, .95, s * wd, 0 * s + 1.11, pi / 2), (.95, 1.01, s * wd, 0 * s + 1.11, -pi / 2)): q = (k >= lo) & (k < hi); x[q], y[q], a[q] = X[q], Y[q], A
    L[k > .74] *= .5; a = a + g.normal(0, .45, N); D = np.zeros((n, n)); S = [(x, y, a, L, np.ones(N))]
    for m, f in ((12, .42), (7, .40)):                                                                                # 곁가지, 잔가지
        x, y, a, L, w = S[-1]; t = np.tile((np.arange(m) + .5) / m, (len(x), 1)); sd_ = np.where(np.arange(m) % 2, 1, -1); r = lambda v: np.repeat(v, m).reshape(-1, m); S.append(tuple(v.ravel() for v in (r(x) + np.cos(r(a)) * r(L) * t, r(y) + np.sin(r(a)) * r(L) * t, r(a) + sd_ * 1.0 + g.normal(0, .08, t.shape), r(L) * f * (1.05 - t) * g.uniform(.6, 1.1, t.shape), r(w) * .62)))
    for x, y, a, L, w in S:
        m = max(4, int(L.max() / wd * n * .8)); t = np.linspace(0, 1, m)
        for i in range(0, len(x), 20000):
            c = slice(i, i + 20000); px = ((x[c, None] + np.cos(a[c, None]) * L[c, None] * t) / wd * n).astype(int); py = ((y[c, None] + np.sin(a[c, None]) * L[c, None] * t) / ht * n).astype(int); W_ = (w[c, None] * (1 - .6 * t) * np.minimum(1, L[c, None] / wd * n / m)); q = (px >= 0) & (px < n) & (py >= 0) & (py < n); np.add.at(D, (n - 1 - py[q], px[q]), W_[q])
    return D
def blur(a, r):
    for ax in (0, 1):
        for _ in range(2): p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], "edge"); c = np.cumsum(p, ax); a = (np.take(c, range(2 * r + 1, c.shape[ax]), ax) - np.take(c, range(c.shape[ax] - 2 * r - 1), ax)) / (2 * r + 1)
    return a
def frost_maps(n, nz):
    """서리 두 장의 (이름, 색, 투명도). nz(점, 크기, 씨앗, 겹) = 잡음."""
    y, x = np.mgrid[0:n, 0:n] / n; v = 1 - y; P = np.stack([x * 1.04, v * 1.72, x * 0], -1).reshape(-1, 3).astype(np.float32); big = nz(P, .32, 1, 4).reshape(n, n); fine = nz(P, .02, 6, 3).reshape(n, n); gr = np.random.default_rng(1).random((n, n)); hole = np.exp(-(((x - .5) / .19) ** 2 + ((v - .80) / .10) ** 2) ** 2)
    e = np.maximum(np.maximum(np.clip(1 - np.minimum(x, 1 - x) / .22, 0, 1) ** 1.4, np.clip(1 - v / .26, 0, 1)), np.clip(1 - np.min([np.abs(v - (z - .44) / 1.72) for z in (.98, 1.55, 2.14)], 0) / .06, 0, 1) * .7)
    for nm, N, reach, haze, amt, h, top in (("FrostLight", 420, .20, .05, .30, .65, .74), ("FrostHeavy", 1500, .46, .30, .62, .50, .95)):
        D = ferns(n, N, 3, reach); f = 1 - np.exp(-(D + .8 * blur(D, 1)) * .55); s = 1 - np.exp(-blur(D, max(3, n // 130)) * .9); a = haze * (1 + .5 * big) + amt * np.clip(e * .9 + big * .45, 0, 1) + .30 * s + .42 * f + .06 * (gr - .5) + .05 * fine; a = np.clip(a * (1 - h * hole), .03, top); c = np.stack([.62 + .30 * f + .05 * fine, .72 + .23 * f + .05 * fine, .79 + .19 * f + .04 * fine], -1).clip(0, 1); yield nm, c, a
def frost_tex(out, n=1024):
    """유리에 끼는 서리 두 장(RGBA). 가장자리와 쇠 띠에서 자라고 얼굴 높이는 덜 낀다."""
    for nm, c, a in frost_maps(n, fbm): im = bpy.data.images.new(nm, n, n, alpha=True); im.pixels.foreach_set(np.dstack([c, a])[::-1].astype(np.float32).ravel()); im.filepath_raw = f"{out}/cryo_pod_states_{nm}.png"; im.file_format = "PNG"; im.save()
def sign(name, kind):
    """머리판에 덧대는 표시판. 글자 없이 색과 막대로 읽힌다."""
    y = -.475; box((0, y, 2.31), (.70, .05, .24), .014, m="gun"); box((0, y - .022, 2.31), (.60, .016, .165), .006, m="rubber"); q = y - .032
    def stroke(P, r, m, close=False): [cyl((a, q, b), (c, q, d), r, 6, m=m) for (a, b), (c, d) in zip(P, P[1:] + (P[:1] if close else []))]
    if kind == "ok": stroke([(a, 2.315 + b) for a, b in ((-.27, 0), (-.16, 0), (-.13, .018), (-.10, 0), (-.07, 0), (-.05, -.022), (-.025, .062), (.0, -.034), (.02, 0), (.09, 0), (.12, .016), (.15, 0), (.20, 0))], .0035, "EmitCyan"); [box((-.25 + .022 * i, q, 2.252), (.014, .004, .012), 0, m="EmitCyan") for i in range(14)]; cyl((.255, q + .008, 2.31), (.255, q - .012, 2.31), .022, 20, .003, m="EmitGreen")
    elif kind == "warn":
        stroke([(-.23, 2.262), (-.13, 2.262), (-.18, 2.358)], .006, "EmitAmber", True); box((-.18, q, 2.310), (.010, .006, .034), 0, m="EmitAmber"); box((-.18, q, 2.280), (.010, .006, .010), 0, m="EmitAmber"); cyl((.255, q + .01, 2.31), (.255, q - .008, 2.31), .034, 20, .004, m="dark")
        for i, h in enumerate((.115, .095, .10, .075, .06, .05, .028, .02, .02)): box((-.07 + .030 * i, q, 2.252 + h / 2), (.018, .004, h), 0, m="EmitRed" if i > 5 else "EmitAmber")
    else: q += .003; [box((-.25 + .03 * i, q, 2.252), (.016, .003, .012), 0, m="dark") for i in range(17)]; [stroke(P, .0022, "steel") for P in ([(-.02, 2.385), (.05, 2.32), (.02, 2.27)], [(.05, 2.32), (.14, 2.30), (.20, 2.24)], [(.05, 2.32), (.11, 2.38)])]; cyl((.255, q + .01, 2.31), (.255, q - .004, 2.31), .022, 20, .003, m="dark")
    [cyl((sx * .325, y - .02, z), (sx * .325, y - .036, z), .009, 6, m="steel") for sx in (-1, 1) for z in (2.215, 2.405)]; return part(name)
def bed():
    """비어 있는 침상: 사람 모양으로 눌린 자국, 풀린 띠, 걸린 마스크, 빠진 관."""
    x, z = np.meshgrid(np.linspace(-.375, .375, 76), np.linspace(.46, 2.15, 170), indexing="ij")
    def seg(a, b, r): d = (b[0] - a[0], b[1] - a[1]); t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2), 0, 1); return r - np.hypot(x - a[0] - d[0] * t, z - a[1] - d[1] * t)
    D = np.max([seg(a, b, r) for a, b, r in (((0, 1.93), (0, 1.99), .10), ((-.10, 1.66), (.10, 1.66), .12), ((0, 1.30), (0, 1.60), .16), ((-.02, 1.20), (.02, 1.20), .17), ((-.09, 1.14), (-.115, .60), .075), ((.09, 1.14), (.10, .60), .075), ((-.20, 1.64), (-.27, 1.18), .05), ((.20, 1.64), (.26, 1.16), .05))], 0); im = ck.sm(-.045, .05, D)
    quilt = np.abs(np.sin(x * pi / .125)) ** .35 * np.abs(np.sin(z * pi / .155)) ** .30; ed = (np.minimum(.375 - np.abs(x), np.minimum(z - .46, 2.15 - z)) / .03).clip(0, 1) ** .5; pq = np.stack([x, z, x * 0], -1).reshape(-1, 3).astype(np.float32); h = .020 + ed * (.038 + .026 * quilt) - .040 * im + .006 * np.abs(fbm(pq, .10, 3)).reshape(x.shape) * im; pw = ck.sm(.21, .175, np.abs(x)) * ck.sm(1.785, 1.82, z) * ck.sm(2.115, 2.08, z); h = h + .022 * pw; nx, nz = x.shape
    o = ck.obj("bed", np.stack([x, .172 - h, z], -1).reshape(-1, 3), [(i * nz + j, (i + 1) * nz + j, (i + 1) * nz + j + 1, i * nz + j + 1) for i in range(nx - 1) for j in range(nz - 1)], "fabric")
    if sum(p.normal.y for p in o.data.polygons) > 0: o.data.flip_normals()
    deci(o, 7000); sk.OBJ.append(o); cutline(o, ((.195, 0, 0), (1, 0, 0)), ((-.195, 0, 0), (1, 0, 0)), ((0, 0, 1.80), (0, 0, 1)), ((0, 0, 2.10), (0, 0, 1))); repaint(o, "pillow", lambda c: abs(c.x) < .195 and 1.80 < c.z < 2.10); up = lambda n, a=0: [V((a, -1, 0))] * n
    for s in (-1, 1):
        strap([V(p) for p in ((s * .30, .13, 2.05), (s * .16, .085, 1.86), (s * .14, .055, 1.62), (s * .17, .035, 1.40), (s * .15, .03, 1.24))], up(5), .034, .005, "canvas"); box((s * .15, .024, 1.215), (.045, .014, .055), .004, m="steel")
        strap([V(p) for p in ((s * .375, .12, 1.16), (s * .30, .055, 1.10), (s * .235, .02, .98), (s * .215, .02, .83), (s * .20, .03, .70))], up(5, -s * .3), .040, .005, "canvas"); box((s * .198, .028, .675), (.05, .016, .06), .005, m="gun")
    pipe([(.30, .10, 2.12), (.25, -.02, 2.00), (.22, -.05, 1.78), (.23, -.05, 1.60)], .013, "rubber", 26, 10); egg(((.235, -.055, 1.53), .055, .035, .045, .060, .055, 2.2), 0, "rubber", 24, 12); cyl((.235, -.10, 1.525), (.235, -.125, 1.525), .025, 18, .003, m="gun"); strap([V(p) for p in ((.19, -.05, 1.55), (.13, -.02, 1.50), (.15, -.01, 1.40), (.22, -.03, 1.41), (.27, -.05, 1.50))], up(5), .014, .003, "canvas2")
    for k, (a, e, m) in enumerate(((-.33, .62, "tape"), (-.28, .88, "rubber"), (-.36, .74, "orange"))): q = a + .02 * k; pipe([(-.385, .02, 1.62 + .06 * k), (a, -.06, 1.45), (a + .05, -.04, 1.10), (q, -.05, e)], .006 if k else .009, m, 24, 6); cyl((q, -.05, e), (q, -.052, e - .03), .010, 10, .002, m="steel")
    [cyl((a, .035, b), (a + .004, .026, b), .015, 14, .002, m="tape") for a, b in ((-.06, 1.52), (.05, 1.44), (-.03, 1.32))]; box((0, .0, .475), (.50, .24, .05), .015, m="dark"); [box((a, 0, .505), (.12, .22, .02), .006, m="rubber") for a in (-.12, .12)]; return part("Bed_Empty")
def cryo_pod_states():
    FOLD.update(fabric=(9, .010), pillow=(9, .010)); COAT.update(fabric=("frost", .55), pillow=("frost", .6), rubber=("frost", .35))
    sk.cryo(); i = [k for k, o in enumerate(sk.OBJ) if o.data.materials[0].name == "Frost"][0]; dead = sk.OBJ[i:i + 37]; del sk.OBJ[i:i + 37]; [bpy.data.objects.remove(o) for o in dead]       # 붙박이 유리와 쇠 띠(4줄 × 9조각)를 뺀 같은 장치
    [box((s * .405, -.115, 1.30), (.022, .05, 1.78), .006, m="rubber") for s in (-1, 1)]; [box((0, -.10, z), (.80, .30, .018), .005, m="rubber") for z in (.44, 2.165)]; px, py = -.50, -.375
    for z in (.80, 1.86): cyl((px, -.34, z), (px, -.30, z), .050, 20, .006, m="dark"); box((.44, -.325, z), (.09, .06, .15), .012, m="dark")
    S = part("Pod_Shell")
    # 문: 앞으로 밀려 나왔다가 왼쪽 축을 돌아 열린다
    for z in (.80, 1.86): cyl((px, py + .03, z), (px, py + .52, z), .026, 16, m="steel"); box((px, py + .012, z), (.085, .075, .15), .014, m="gun")
    cyl((px, py, .70), (px, py, 1.96), .020, 16, m="steel"); Hi = part("Hinge")
    for z, h in ((.46, .085), (.98, .06), (1.55, .06), (2.14, .085)):
        for r0, r1, m, hh in ((-.020, .026, "steel", h), (.020, .036, "dark", h * .45)): loft([[V((a[0], a[1], z - hh / 2)), V((b[0], b[1], z - hh / 2)), V((b[0], b[1], z + hh / 2)), V((a[0], a[1], z + hh / 2))] for a, b in zip(arc(r0, 13), arc(r1, 13))], m, .003)
    [box((s * .412, -.150, 1.30), (.036, .055, 1.76), .008, m="gun") for s in (-1, 1)]
    for z in (.80, 1.86): box((-.462, -.27, z), (.055, .22, .10), .012, (0, 0, .10), m="gun"); cyl((px, py, z - .058), (px, py, z + .058), .036, 18, .005, m="dark"); box((-.462, py + .005, z), (.09, .05, .085), .010, m="gun")
    pipe([(.405, -.215, 1.12), (.435, -.285, 1.14), (.435, -.285, 1.40), (.405, -.215, 1.42)], .013, "steel", 18, 8); box((.415, -.205, 1.27), (.05, .05, .44), .010, m="dark"); box((.443, -.205, 1.27), (.008, .03, .20), .002, m="hazard"); Ld = part("Lid"); La = []
    for i, z in enumerate((.80, 1.86)): lx([(.385, .022, z - .035, z + .035, .01, .01), (.475, .016, z - .026, z + .026, .008, .008)], "orange", .006, -.372); cyl((.44, -.395, z), (.44, -.350, z), .022, 14, .004, m="steel"); La.append(part(f"Latch_{i}"))
    P = [S, Hi, Ld] + La + [pane("Glass_Light", "FrostLight"), pane("Glass_Heavy", "FrostHeavy"), bed(), sign("Sign_OK", "ok"), sign("Sign_Warn", "warn"), sign("Sign_Off", "off")]
    c = V((.255, -.515, 2.31)); hollow("EmitAmber", [(0, .010), (0, .028), (.030, .024), (.030, .010)], c, (0, -1, 0), 20); box((.255, -.530, 2.31), (.014, .034, .052), .002, m="dark"); P.append(part("Beacon"))
    for s in (-1, 1): box((s * .393, -.200, 1.25), (.030, .038, 1.50), .004, m="dark"); [box((s * .386, -.2215, .56 + .115 * k), (.012, .008, .075), 0, m="EmitAmber") for k in range(13)]
    P.append(part("Strips_Warn")); frost_tex(ENV["OUT"])
    mo = dict(Open=dict(length=4.2, tracks=dict(Latch_0=dict(rot=[(0, (0, 0, 0)), (.35, (0, -80, 0)), (.45, (0, -75, 0))]), Latch_1=dict(rot=[(0, (0, 0, 0)), (.2, (0, 0, 0)), (.55, (0, 80, 0)), (.65, (0, 75, 0))]), Hinge=dict(pos=[(0, (0, 0, 0)), (.8, (0, 0, 0)), (1.0, (0, -.03, 0)), (1.3, (0, -.03, 0)), (2.1, (0, -.27, 0)), (2.25, (0, -.26, 0))]), Lid=dict(rot=[(0, (0, 0, 0)), (2.1, (0, 0, 0)), (3.6, (0, 0, -106)), (3.85, (0, 0, -101)), (4.2, (0, 0, -103))])), events=[(.35, "beep"), (.9, "steam"), (1.2, "steam"), (3.6, "thud")]),
              Idle=dict(length=1.6, loop=True, tracks=dict(Beacon=dict(rot=[(0, (0, 0, 0)), (1.6, (0, 360, 0))], ease="linear"))))
    pv = (px, py, 0); kw = dict(scale=1, pivots=dict(Hinge=pv, Lid=pv, Latch_0=(.44, -.372, .80), Latch_1=(.44, -.372, 1.86), Glass_Light=pv, Glass_Heavy=pv, Beacon=tuple(c)), parent=dict(Lid="Hinge", Glass_Light="Lid", Glass_Heavy="Lid", Beacon="Sign_Warn"), apart={o.name: (2. * (i + 1), 0, 0) for i, o in enumerate(P[1:])}, points=dict(Fx=(0, -.30, .5), Use=(.44, -.9, 0), Out=(0, -.9, 0)))
    def shots(out):
        t = ENV["TAG"]; pk.FROST = out + "/cryo_pod_states_{}.png"; f = f"{os.path.dirname(out)}/cryo_crew/cryo_crew.blend"
        if os.path.exists(f):
            with bpy.data.libraries.load(f) as (a, b): b.objects = ["Crew_B", "Crew_C"]
            for o in b.objects: bpy.context.scene.collection.objects.link(o); o.location = (0, 0, 0)
        stage(out, "x"); base = ("Pod_Shell", "Hinge", "Lid", "Latch_0", "Latch_1"); G = ((*base, "Glass_Light", "Sign_OK", "Crew_C"), (*base, "Glass_Heavy", "Sign_Warn", "Beacon", "Strips_Warn", "Crew_B"), (*base, "Glass_Light", "Sign_Off", "Bed_Empty")); r = (640, 900)
        def go(i, tm, nm, at, frm, dist): mk.pose(mo, "Open" if tm else None, tm); bpy.context.view_layer.update(); snap(f"{out}/{t}_{nm}.jpg", at, frm, dist, 60, r, lambda n: n in G[i])
        go(0, 0, "s0", (0, -.1, 1.28), (.35, -1, .10), 5.4); go(1, 0, "s1", (0, -.1, 1.28), (.35, -1, .10), 5.4); go(0, 0, "face", (0, 0, 1.85), (.25, -1, .12), 2.0); go(1, 0, "sign", (0, 0, 2.05), (-.3, -1, .1), 2.0); go(2, 4.2, "s2", (-.1, -.1, 1.28), (.35, -1, .10), 5.8); go(2, 4.2, "bed", (0, 0, 1.45), (.25, -1, .1), 2.7)
        for i, q in enumerate((.6, 2.2, 2.9)): go(2, q, f"open{i}", (-.1, -.2, 1.28), (.5, -1, .5), 5.8)
        mk.pose(mo, None, 0)
    return P, kw, mo, shots
