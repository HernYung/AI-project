"""다른 개척함에서 떨어진 탈출정(m): lost_pod(멀쩡함, 문 Open), lost_pod_wreck(부서짐). people_build.py가 부른다. 길이 5m, 두 사람 자리."""
from people_kit import *
ROWS = [(-2.05, .62, .58, .22), (-1.72, .92, .88, .34), (-.95, 1.08, 1.04, .42), (.95, 1.10, 1.06, .42), (1.70, .98, .94, .36), (2.02, .84, .80, .28)]; ZC = 1.30          # x, 반폭, 반높이, 모따기. 가운데 높이
D0, D1 = -.12, .86                                                                                                    # 문틀 x
def cg(x0, x1, z0, z1, c): return cham(x0, x1, z0, z1, c)
def hull(m, ins=0):
    """팔각 단면의 배 껍데기. ins = 안쪽으로 줄인 두께."""
    return loft([[V((x * (1 - ins * .25), *H.octo(x, u, -ins))) for u in range(8)] for x, *_ in ROWS], m, 0 if ins else .03)
def plates(a, b, us, t, m, c=(.05, .05), inn=-.03): return H.shell_(a, b, us, t, m, c, .010, inn)
def seat(M):
    """충격 의자: 받침, 껍데기, 누빈 방석, 어깨띠."""
    bad = M != Matrix()
    with grp(T(-.62, 0, ZC - .655) @ M):
        [box((x, 0, .12), (.07, .40, .24), .012, m="dark") for x in (-.18, .20)]; box((.02, 0, .02), (.60, .46, .04), .01, m="gun"); box((.03, 0, .27), (.56, .54, .08), .025, m="paint"); [box((.05, q * .13, .345), (.52, .235, .11), .045, (0, -.06, 0), m="fabric") for q in (-1, 1)]; [box((.05, q * .275, .37), (.46, .07, .13), .03, (0, -.06, 0), m="canvas2") for q in (-1, 1)]
        with grp(T(-.25, 0, .34, 0, rad(-17))): box((-.05, 0, .46), (.07, .54, .98), .03, m="paint"); [box((.03, q * .125, .20 + .25 * k), (.12, .225, .235), .045, m="fabric") for q in (-1, 1) for k in range(3)]; [box((.05, q * .275, .46), (.16, .07, .60), .03, m="canvas2") for q in (-1, 1)]; box((.035, 0, 1.02), (.13, .32, .20), .05, m="fabric"); [box((.06, q * .19, 1.02), (.18, .06, .18), .025, m="canvas2") for q in (-1, 1)]
        for q in (-1, 1): e = (.10, q * .34, .30) if bad else (.10, q * .03, .43); strap([V(p) for p in ((-.42, q * .12, 1.18), (-.30, q * .11, 1.04), (-.20, q * .10, .72), (.0, (q * .06 + e[1]) / 2, .46), e)], [V((1, 0, .6))] * 5, .045, .006, "orange"); box((e[0], e[1], e[2] + .01), (.05, .05, .02), .005, m="steel"); box((.0, q * .33, .52), (.36, .06, .05), .02, m="rubber"); cyl((-.10, q * .33, .30), (-.10, q * .33, .52), .02, 8, m="gun")
def body(w):
    door = lambda g, y0, y1: poly(cg(D0 - g, D1 + g, -.66 - g, .62 + g, .16), y0, y1, 0, m="dark"); win = lambda: poly(cg(-.72, -.38, .08, .44, .07), .7, 2, 0, m="dark"); o = hull("paint"); cut(o, [hull("dark", .13)]); cut(o, [door(0, -2, -.6)]); cut(o, [win()]); cut(o, [cyl((.30, 0, .7), (.30, 0, 2), .24, 24, m="dark")])
    if w: cut(o, [poly([(.95, .10), (1.25, .46), (1.62, .30), (1.86, .52), (1.70, -.08), (1.42, -.30), (1.12, -.16)], .5, 2, 0, m="dark")])                                                  # 왼쪽 앞의 찢긴 구멍
    # ----- 겉판: 등, 배, 옆. 문과 창 자리는 비운다
    for a, b, t, m in ((-1.66, -.98, .035, "paint2"), (-.90, -.20, .045, "paint"), (-.12, .88, .040, "paint2"), (.96, 1.64, .045, "paint")):
        torn = w and a > .9
        for u in (([6.12, 7, 7.22], [7.78, 8, 8.88]) if a == -.12 else ([6.12, 7, 8, 8.88],)): plates(a, b, u, t, m)
        plates(a, b, [2.12, 3, 4, 4.88], t, "dark")
        for u in ([1.12, 1.24], [1.56, 1.88]) if a == -.90 else () if torn else ([1.12, 1.88],): plates(a, b, u, t, m)
        if a != -.12: plates(a, b, [5.12, 5.88], t, m)
    [plates(x - .045, x + .045, list(range(9)), .075, "gun", (0, 0)) for x in (-1.72, -.94, 1.68)]; plates(.90, .96, list(range(9)), .075, "gun", (0, 0)); [H.facet_box(x, u, .05, (.10, .16, .05), "steel", .01) for x in (-1.60, -.55, .55, 1.35) for u in (6.5, .5)]; plates(-.70, -.54, [7.15, 7.42], .055, "orange", (0, 0)); plates(-.70, -.54, [7.58, 7.85], .055, "orange", (0, 0))
    # ----- 겉을 지나는 관, 손잡이, 접힌 안테나, 배기 틈
    for u, r, m in ((7.06, .020, "steel"), (6.94, .013, "rubber"), (1.93, .022, "gun")): pipe([H.on(x, u, .115)[0] for x in np.linspace(-1.60, 1.60, 9)], r, m, 26, 8); [H.facet_box(x, u, .075, (.05, .07, .08), "dark", .008) for x in (-1.5, -.8, -.05, .75, 1.5)]
    for x0, x1, u in ((-1.55, -1.10, 7.75), (1.05, 1.50, 7.5), (-.82, -.30, 6.30)): pipe([H.on(x0, u, .03)[0], H.on(x0 + .02, u, .13)[0], H.on(x1 - .02, u, .13)[0], H.on(x1, u, .03)[0]], .015, "steel", 18, 8)
    pipe([H.on(-1.50, 7.30, .10)[0], H.on(-.3, 7.30, .11)[0]], .012, "steel", 6, 8, .005); H.facet_box(-1.50, 7.30, .06, (.12, .10, .10), "dark", .012); [H.facet_box(-1.30 + .075 * k, 6.5, .042, (.035, .34, .03), "hole", 0) for k in range(4)]
    # ----- 앞: 탄 방열판. 뒤: 추진기 넷과 낙하산 통
    X = (1, 0, 0); c = (0, 0, -.02); lathe([(1.98, .90), (2.02, 1.02), (2.10, 1.10), (2.18, 1.10), (2.30, .92), (2.40, .62), (2.46, .30), (2.475, .02)], "char", 48, c, X); [hollow("rubber", [(-.03, r - .010), (-.03, r + .010), (.010, r + .008), (.010, r - .008)], (x, 0, -.02), X, 48) for r, x in ((.92, 2.30), (.62, 2.40), (.30, 2.46))]; [cyl((1.80, .92 * cos(t), .90 * sin(t)), (2.12, 1.02 * cos(t), 1.0 * sin(t)), .035, 10, m="steel") for t in np.arange(8) * pi / 4 + .39]
    if not w: cyl((-1.98, 0, .16), (-2.36, 0, .16), .34, 32, .03, m="paint2"); cyl((-2.35, 0, .16), (-2.40, 0, .16), .30, 32, .012, m="orange"); [bo((-2.40, .24 * cos(t), .16 + .24 * sin(t)), (-1, 0, 0), .018) for t in np.arange(6) * pi / 3]
    else: hollow("paint2", [(0, .28), (0, .34), (.36, .34), (.36, .28)], (-1.98, 0, .16), (-1, 0, 0), 32); cyl((-2.0, 0, .16), (-2.07, 0, .16), .3, 24, m="hole")
    for y, z in ((-.36, -.24), (.36, -.24), (-.42, .40), (.42, .40)): lathe([(-.10, .10), (.04, .12), (.08, .09), (.14, .10), (.34, .17)], "gun", 24, (-1.98, y, z), (-1, 0, 0)); cyl((-2.318, y, z), (-2.322, y, z), .15, 20, m="hole"); hollow("dark", [(-.03, .10), (-.03, .15), (.08, .15), (.08, .10)], (-1.98, y, z), (-1, 0, 0), 24)
    for s, u in ((-1, 6.5), (1, .5)): H.facet_box(1.32, u, .045, (.34, .20, .10), "gun", .02); p, n = H.on(1.32, u, .145); [cyl(p + V((q, 0, 0)), p + V((q, 0, 0)) + n * .006, .035, 12, m="hole") for q in (-.08, .08)]                                       # 자세 제어 분사구
    zf = -ZC + .06
    for s in (-1, 1):                                                                                                 # 충격 다리: 접이 스키 둘
        y = s * .98; lx([(-1.75, .10, zf + .16, zf + .22, .02, .02), (-1.45, .13, zf - .04, zf + .06, .02, .02), (1.35, .13, zf - .04, zf + .06, .02, .02), (1.72, .10, zf + .20, zf + .26, .02, .02)], "gun", .015, y)
        for x in (-1.05, 1.05): cyl((x, s * .62, -.86), (x * 1.06, y, zf + .05), .050, 14, m="steel"); cyl((x, s * .58, -.80), (x * 1.03, s * .80, -1.06), .085, 14, .01, m="dark"); box((x * 1.06, y, zf + .08), (.20, .16, .08), .015, m="dark")
    # ----- 문틀, 디딤대, 창
    f = poly(cg(D0 - .055, D1 + .035, -.70, .66, .17), -1.155, -1.00, .01, m="gun"); cut(f, [door(0, -2, 0)]); W.one(f); box((.37, -1.19, -.72), (.92, .22, .05), .012, m="tread"); [cyl((x, -1.06, -.74), (x, -1.24, -1.02), .016, 8, m="steel") for x in (.05, .69)]; cyl((.05, -1.24, -1.02), (.69, -1.24, -1.02), .022, 10, m="steel")
    f = poly(cg(-.79, -.31, .01, .51, .10), 1.00, 1.115, .01, m="gun"); cut(f, [win()]); W.one(f); hollow("gun", [(.98, .23), (.98, .30), (1.13, .30), (1.13, .23)], (.30, 0, 0), n=28)
    if not w: box((-.55, 1.045, .26), (.36, .02, .38), 0, m="Glass"); cyl((.30, 0, 1.06), (.30, 0, 1.08), .24, 24, m="Glass")
    else: [loft([[V((-.72 + a, y, .08 + b)) for a, b in t] for y in (1.045, 1.06)], "Glass", 0) for t in (((0, 0), (.20, 0), (.06, .15)), ((.34, .36), (.12, .36), (.34, .16)), ((0, .36), (0, .22), (.08, .36)))]
    # ----- 안: 바닥, 골조, 안감, 조명, 조종대, 짐
    box((0, 0, -.68), (3.1, 1.36, .05), .008, m="tread"); [box((x, 0, -.65), (.03, 1.34, .012), 0, m="rubber") for x in np.arange(-1.4, 1.5, .28)]
    for x in (-1.25, -.30, 1.00): [plates(x - .05, x + .05, u, -.105, "gun", (0, 0), -.18) for u in (([0, 1] if w and x > .9 else [0, 1, 2, 3]), [6, 7, 8])]
    for a, b in ((-1.18, -.37), (-.23, .93)): [plates(a, b, u, -.112, "blanket", (.03, .03), -.16) for u in ([.1, .9], [6.1, 6.9])]
    plates(-1.18, -.37, [5.05, 5.95], -.112, "blanket", (.03, .03), -.16); plates(-.23, .93, [1.05, 1.95], -.112, "blanket", (.03, .03), -.16); [box((x, s * .52, .895), (.62, .07, .04), .01, m="linen" if w else "EmitWhite") for x in (-.75, .55) for s in (-1, 1)]
    with grp(T(1.42, 0, -.02, 0, rad(18))):
        lx([(-.05, .70, -.30, .34, .06, .10), (.22, .66, -.40, .30, .06, .10)], "gun", .02)
        for y in (-.36, .36): box((-.052, y, .08), (.012, .50, .34), .004, m="hole" if w else "rubber"); w or quad(fm((-.060, y, .08), (-1, 0, 0), (0, 0, 1)), .46, .30)
        [cyl((-.05, -.6 + .15 * k, -.20), (-.085, -.6 + .15 * k, -.20), .022, 12, .003, m=("orange", "steel", "steel")[k % 3]) for k in range(9)]; box((-.06, 0, .08), (.03, .12, .30), .01, m="dark"); [led((-.078, -.03 + .06 * k, .16), (.004, .03, .03), "steel" if w else "EmitGreen") for k in range(2)]
    [box((1.45, s * .55, -.46), (.20, .12, .42), .02, m="dark") for s in (-1, 1)]
    for s in (-1, 1): box((-1.50, s * .36, -.36), (.34, .52, .56), .03, m="orange" if s > 0 else "paint"); box((-1.32, s * .36, -.30), (.02, .30, .06), .006, m="steel")
    if w: [pipe([(x, y, .84), (x + .1, y * .9, .55), (x + .05 * k, y * .8, .22 + .1 * k)], .013, ("rubber", "copper", "orange")[k % 3], 14, 6) for k, (x, y) in enumerate(((.7, .45), (.82, .40), (.62, .5), (-.3, -.35), (1.1, .2)))]
def warp(p):
    """앞 왼쪽이 우그러지고 등이 꺼진 모양."""
    q = V(p); d = lambda c, r: math.exp(-((p - V(c)).length / r) ** 2); q += V((-.34, -.30, .12)) * d((1.75, .95, .95), .62) + V((.05, .06, -.26)) * d((.75, .25, 2.36), .55) + V((.16, 0, .06)) * d((-1.95, -.6, 1.7), .5) + V((0, .13, .03)) * d((-1.1, -1.08, 1.0), .45); k = max(0, p.x - .4); q.z += .035 * k * k; q.y -= .03 * k * k; return q
def chute(w):
    """바람이 빠져 땅에 늘어진 낙하산과 줄."""
    x0, z0, cx, cy = (-1.9, .85, -4.6, -.9) if w else (-2.36, ZC + .16, -5.0, .5)
    def f(u, v): t = 2 * pi * v; r = (.12 + 1.45 * u) * (1 + .18 * sin(3 * t + 1) + .07 * sin(8 * t)); return (cx + r * cos(t) * .85, cy + r * sin(t) * 1.1, .03 + (1 - u ** 3) * (.16 * abs(sin(t * 6)) ** .7 + .10 + .14 * math.exp(-((u - .35) / .25) ** 2) * (1 + sin(2 * t))))
    sheet(f, 16, 96, .012, "linen", lambda u, v: not (w and u > .45 and abs(v - .30) < .03 + .05 * u), lambda u, v: "lining" if int(v * 12) % 3 == 0 else None); [pipe([(x0 + .04, .12 * cos(k), z0 + .12 * sin(k)), (x0 - .5, .1 * k - .2, .45), (cx + 1.55, cy + .28 * (k - 2), .04), (cx + 1.0 - .1 * k, cy + .4 * (k - 2), .10)], .008, "canvas", 22, 5) for k in range(5)]; return part("Pod_Chute")
def pod(w):
    keep = HN["ST"]; HN["ST"] = ROWS; at = T(0, 0, ZC); B = "Pod_Wreck" if w else "Lost_Pod"
    try:
        with grp(at): body(w)
        with grp(T(0, .34, 0)): seat(Matrix())
        with grp(T(0, -.34, 0)): seat(T(.16, .08, .02, rad(16), rad(13), rad(24)) if w else Matrix())
        if w:                                                                                                         # 우그러뜨리고, 앞이 박힌 채 옆으로 기울인다
            TL = T(0, 0, -.30, rad(-9), rad(7), 0)
            for o in sk.OBJ:
                e = V(o.bound_box[6]) - V(o.bound_box[0]); n = o.data.materials[0].name
                if max(e) > .5 and n not in ("fabric", "Glass"): split(o, .20, 4)
                for v in o.data.vertices: v.co = TL @ warp(v.co)
                if max(e) > .5 and n not in ("fabric", "Glass"): bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.dissolve_limit(bm, angle_limit=rad(2.2), verts=bm.verts, edges=bm.edges, delimit={"MATERIAL"}); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
                o.data.update()
        P = [part(B)]; piv = {B: (0, 0, 0), "Pod_Door": (.37, -1.08, ZC), "Door_Wheel": (.30, -1.2, ZC - .26), "Pod_Chute": (0, 0, 0)}
        with grp(at):
            for g, y0, y1, m, c in ((.012, -1.16, -1.075, "paint", .15), (.05, -1.08, -.99, "dark", .14)): poly(cg(D0 + g, D1 - g, -.66 + g, .62 - g, c), y0, y1, .012, m=m)
            for z0, z1 in ((-.50, -.02), (.06, .50)): poly(cg(D0 + .14, D1 - .14, z0, z1, .08), -1.19, -1.155, .010, m="paint2")
            poly(cg(.20, .54, .15, .41, .06), -1.20, -1.18, .008, m="gun"); box((.37, -1.203, .28), (.27, .008, .18), 0, m="hole" if w else "Glass"); [box((x, -1.194, -.45), (.07, .012, .035), .003, (0, .7, 0), m="hazard") for x in np.arange(.10, .70, .12)]; [bo((x, -1.16, z), (0, -1, 0), .017) for x in (D0 + .07, D1 - .07) for z in (-.44, -.02, .40)]; [box((x, -1.02, z), (.10, .07, .07), .01, m="steel") for x in (D0 + .06, D1 - .06) for z in (-.3, .25)]; pipe([(.66, -1.18, -.40), (.66, -1.25, -.38), (.66, -1.25, -.12), (.66, -1.18, -.10)], .016, "steel", 14, 8)
        Dr = part("Pod_Door")
        with grp(at @ T(.30, 0, -.26)): hollow("orange", [(1.195, .115), (1.195, .150), (1.225, .150), (1.225, .115)], (0, 0, 0), (0, -1, 0), 28); [box((.065 * cos(t), -1.21, .065 * sin(t)), (.13, .022, .024), .004, (0, -t, 0), m="orange") for t in np.arange(3) * 2 * pi / 3]; cyl((0, -1.17, 0), (0, -1.228, 0), .035, 16, .004, m="steel")
        Wh = part("Door_Wheel"); P += [Dr, Wh]
        if w:                                                                                                         # 떨어져 나간 문은 땅에 누웠다
            Md = T(1.1, -2.75, .12, rad(-86), 0, rad(33)) @ T(-.37, 1.08, -ZC); [o.data.transform(Md) for o in (Dr, Wh)]; piv["Pod_Door"] = (1.1, -2.75, 0); piv["Door_Wheel"] = tuple(Md @ V((.30, -1.2, ZC - .26))); rg = random.Random(8)
            dune((.5, .1, 0), 3.4, 2.3, lambda x, y: .10 + .50 * math.exp(-((x - 1.75) ** 2 / .7 + (y - .15) ** 2 / 1.3)) + .26 * math.exp(-(x ** 2 / 3.5 + (y - 1.15) ** 2 / .16)), 30, 80, seed=5, edge=-.12, grain=.35)
            for i in range(9): t = rg.uniform(-.9, 1.6); r = rg.uniform(2.6, 3.4); s = rg.uniform(.10, .24); M_ = T(.6 + r * cos(t) * .9, r * sin(t) * .8, .07, rg.uniform(-.3, .3), rg.uniform(-.3, .3), rg.uniform(0, 6)); loft([[M_ @ V((x * s, y * s, z)) for x, y in ((-1, -.6), (.7, -.8), (1.1, .3), (.1, .9), (-.8, .4))] for z in (-.015, .015)], ("paint", "char", "gun")[i % 3], .004)
            P.append(part("Wreck_Ground")); piv["Wreck_Ground"] = (0, 0, 0)
        P.append(chute(w))
    finally: HN["ST"] = keep
    return P, piv
def lost(w):
    FOLD.update(linen=(7, .010), lining=(7, .010), fabric=(9, .008), blanket=(9, .008)); COAT.update({"*": ("soot", .85) if w else ("dust", .40), "sand": (None, 0), "hole": (None, 0), "linen": ("dust", .6), "lining": ("dust", .6), "fabric": ("dust", .4), "blanket": ("dust", .3)}); P, piv = pod(w); B = P[0].name; name = "lost_pod_wreck" if w else "lost_pod"; mo = {}; z0 = (0, 0, 0)
    kw = dict(scale=1, pivots=piv, parent={o.name: ("Pod_Door" if o.name == "Door_Wheel" else B) for o in P[1:]}, apart=dict(Pod_Door=(0, 0 if w else -3, 0), Door_Wheel=(0, -.5 if w else -4, 0)), points=dict(Use=(.37, -1.9, 0), Seat_L=(-.55, .34, ZC - .25), Seat_R=(-.55, -.34, ZC - .25), Fx=(1.4, .9, 1.2) if w else (-2.3, 0, ZC)))
    if not w: mo = dict(Open=dict(length=3.6, tracks=dict(Door_Wheel=dict(rot=[(0, z0), (.15, (0, -12, 0)), (.95, (0, 270, 0)), (1.1, (0, 262, 0))]), Pod_Door=dict(pos=[(0, z0), (1.1, z0), (1.6, (0, -.17, 0)), (1.75, (0, -.16, 0)), (3.15, (-1.10, -.16, 0)), (3.35, (-1.06, -.16, 0)), (3.6, (-1.07, -.16, 0))])), events=[(1.0, "thud"), (1.15, "steam"), (3.15, "thud")]))
    def shots(out):
        t = ENV["TAG"]; stage(out, name, ground=(120, 96, 72)); L_ = bpy.data.lights.new("IN", "POINT"); L_.energy = 14; L_.shadow_soft_size = .25; l_ = bpy.data.objects.new("IN", L_); bpy.context.scene.collection.objects.link(l_); l_.location = (.55, 0, 1.75); q = V((-.3, 0, 1.0)); set_ = lambda s: (mk.pose(mo, "Open", s) if mo else None, bpy.context.view_layer.update()); snap(f"{out}/{t}_a.jpg", q, (.75, -1, .35), 9.5, 50, (1200, 800)); snap(f"{out}/{t}_b.jpg", q, (-.9, .8, .4), 9.5, 50, (1200, 800)); set_(3.6); snap(f"{out}/{t}_c.jpg", (.1, -.2, 1.2), (.15, -1, .12), 4.6, 40, (1200, 800)); snap(f"{out}/{t}_d.jpg", (-.2, -.1, 1.15), (.95, -.35, .25), 1.45, 20, (1200, 800))
        if mo: [(set_(s), snap(f"{out}/{t}_open{i}.jpg", (0, -.2, 1.2), (.5, -1, .25), 6.5, 50, (900, 600))) for i, s in enumerate((1.0, 1.7, 2.6))]; mk.pose(mo, None, 0)
    return P, kw, mo, shots
def lost_pod(): return lost(False)
def lost_pod_wreck(): return lost(True)
