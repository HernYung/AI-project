from fp_kit import *
"""손목 단말기, 손에 드는 지도 투영기(갈래 fp). 소품은 fp_props.py.
wrist_terminal: 원점 = 왼 손목 관절. X 손가락 쪽, Y 새끼손가락 쪽(화면의 위), Z 손등 쪽. arms_fp의 LowerArm_L 뼈에 붙인다(자리는 motion.json의 mount).
map_table_hand: 원점 = 두 손 사이 가운데. 앞 +X."""
def rot(ax, deg, p): return Matrix.Translation(p) @ Matrix.Rotation(rad(deg), 4, ax) @ Matrix.Translation(-V(p))

# ====================================================== 손목 단말기 ======================================================
HY, HZ = .52, 1.00                                                                                # 뚜껑 경첩의 y, z
def wrist_terminal():
    x0, x1, c = -2.16, -1.00, -1.58
    for x in (-2.03, -1.13):                                                                       # 팔을 무는 집게 둘
        k = 1.0 if x < -1.6 else .93
        band([(x, -.86 * k, .18), (x, -.875 * k, .44), (x, -.56 * k, .815), (x, 0, .86), (x, .56 * k, .815), (x, .875 * k, .44), (x, .86 * k, .18)], .17, .07, "gun", (1, 0, 0), 26)
        band([(x, -.84 * k, .20), (x, -.845 * k, .43), (x, -.54 * k, .775), (x, 0, .825), (x, .54 * k, .775), (x, .845 * k, .43), (x, .84 * k, .20)], .22, .035, "rubber", (1, 0, 0), 26)
        for s in (-1, 1): box((x, s * .875 * k, .24), (.24, .10, .16), .02, m="dark"); cap((x, s * .925 * k, .24), (0, s, 0), .035)
    loft([[(x, y, z) for y, z in ((-.46, .82), (.46, .82), (.54, .90), (.54, .975), (.50, .995), (-.50, .995), (-.54, .975), (-.54, .90))] for x in (x0, x1)], "shell", .018)
    box((c, 0, .985), (1.06, .94, .045), .012, m="dark"); box((c, -.545, .925), (.70, .03, .05), .008, m="dark"); [box((c + k * .10, -.558, .925), (.055, .02, .026), .004, m="gun") for k in (-3, -2, -1, 0, 1, 2, 3)]
    for x in (x0, x1):
        s = 1 if x == x1 else -1; [box((x + s * .012, y, .91), (.03, .10, .09), .010, m="rubber") for y in (-.40, .40)]; [box((x + s * .006, y, .92), (.02, .035, .08), .004, m="dark") for y in np.linspace(-.22, .22, 6)]
    cyl((x0 - .02, .22, .90), (x0 - .10, .22, .90), .05, 18, .008, m="gun"); hose([(x0 - .08, .22, .90), (x0 - .24, .22, .88), (x0 - .34, .10, .80), (x0 - .40, -.05, .66), (x0 - .48, -.10, .55)], .030, "rubber", 3); cyl((x0 - .02, .06, .90), (x0 - .06, .06, .90), .035, 16, .005, m="orange")
    # 앞판: 자판 테, 돌리개 자리, 작은 창, 전지 막대
    box((c - .20, -.10, 1.008), (.60, .50, .012), .006, m="rubber"); box((c + .33, -.24, 1.008), (.30, .30, .014), .02, m="gun"); box((c + .33, .14, 1.010), (.30, .26, .016), .010, m="gun"); screen((c + .33, .14, 1.020), (1, 0, 0), (0, 1, 0), .25, .20)
    box((c - .20, .24, 1.010), (.60, .09, .014), .006, m="gun"); [box((c - .45 + k * .062, .24, 1.018), (.040, .040, .006), .002, m="EmitCoil" if k < 6 else "rubber") for k in range(9)]
    for x in (c - .50, c + .50):
        for y in (-.42, .40): cap((x, y, 1.006), (0, 0, 1), .022)
    box((c, -.44, 1.008), (.34, .05, .012), .004, m="hazard")
    for x in (x0 + .10, c, x1 - .10): cyl((x - .09, HY, HZ), (x + .09, HY, HZ), .062, 18, .008, m="gun"); box((x, HY + .01, HZ - .05), (.18, .10, .07), .012, m="gun")
    F = part("Frame")
    for r in range(4):
        for k in range(5): box((c - .20 + (k - 2) * .112, -.10 + (r - 1.5) * .114, 1.026), (.088, .088, .030), .012, m="paint2" if (r, k) not in ((0, 4), (3, 0)) else "orange"); box((c - .20 + (k - 2) * .112, -.10 + (r - 1.5) * .114, 1.0425), (.030, .012 if (k + r) % 2 else .030, .003), 0, m="white")
    Ke = part("Keys")
    with grp(T(c + .33, -.24, 0)): lathe([(1.012, .115), (1.03, .125), (1.075, .118), (1.085, .100)], "dark", 32); [box((.119 * cos(a), .119 * sin(a), 1.048), (.018, .012, .05), .003, (0, 0, a), m="rubber") for a in np.arange(20) * pi / 10]; cyl((0, 0, 1.08), (0, 0, 1.089), .075, 28, .003, m="gun"); box((0, .06, 1.091), (.014, .045, .005), 0, m="EmitCoil")
    Kn = part("Knob"); box((c, -.565, .955), (.24, .05, .10), .014, m="gun"); box((c, -.590, .97), (.16, .02, .035), .006, m="orange"); La = part("Latch")
    # 뚜껑: 닫힌 자리에서 만들고 115도 연다. 화면은 아랫면
    R = rot("X", -115, (0, HY, HZ)); n = len(sk.OBJ); z = 1.055
    loft([[(x, y, zz) for x, y in ((x0 + .05, -.50), (x1 - .05, -.50), (x1, -.45), (x1, .43), (x1 - .05, .47), (x0 + .05, .47), (x0, .43), (x0, -.45))] for zz in (z, z + .085)], "shell", .016)
    box((c, -.015, z + .004), (1.08, .90, .022), .010, m="dark"); box((c, .0, z - .004), (1.00, .80, .012), .004, m="rubber"); screen((c, -.005, z - .0112), (1, 0, 0), (0, -1, 0), .94, .74)
    for sx in (-1, 1):
        for sy in (-1, 1): box((c + sx * .545, -.015 + sy * .445, z + .035), (.13, .12, .105), .022, m="rubber")
    loft([[(c + sx * k, y, zz) for sx, y in ((-1, -.36), (1, -.36), (1, .30), (-1, .30))] for k, zz in ((.40, z + .08), (.34, z + .115))], "paint2", .012)
    [box((c - .24 + k * .08, .16, z + .118), (.045, .20, .012), .004, m="dark") for k in range(7)]; box((c, -.22, z + .118), (.22, .05, .006), 0, m="EmitCoil"); [cap((c + sx * .30, sy, z + .115), (0, 0, 1), .022) for sx in (-1, 1) for sy in (-.30, .24)]
    [cyl((x - .07, HY, HZ), (x + .07, HY, HZ), .056, 18, .006, m="steel") for x in (c - .28, c + .28)]; [box((x, .47, z), (.14, .10, .08), .012, m="gun") for x in (c - .28, c + .28)]; box((x1 + .012, -.02, z + .05), (.03, .72, .035), .006, m="dark"); [box((c - .42 + .045 * k, -.505, z + .045), (.025, .02, .03), .003, m="EmitGreen" if k == 0 else "rubber") for k in range(4)]
    [o.data.transform(R) for o in sk.OBJ[n:]]; Li = part("Lid"); n = len(sk.OBJ)
    w0, w1 = x1 + .02, x1 + .50; wc = (w0 + w1) / 2 + .01                                          # 뚜껑 뒤에서 옆으로 밀려 나오는 보조 화면
    loft([[(x, y, zz) for x, y in ((w0, -.40), (w1 - .06, -.40), (w1, -.34), (w1, .28), (w1 - .06, .34), (w0, .34))] for zz in (z + .02, z + .062)], "gun", .010); box((wc, -.03, z + .018), (.42, .64, .010), .004, m="rubber"); screen((wc, -.03, z + .012), (1, 0, 0), (0, -1, 0), .37, .58); box((w0 - .10, -.03, z + .04), (.24, .60, .025), .006, m="dark"); [box((w1 - .005, y, z + .042), (.03, .10, .05), .008, m="rubber") for y in (-.28, .22)]
    [o.data.transform(R) for o in sk.OBJ[n:]]; Wi = part("Wing"); stow = R.to_3x3() @ V((-.53, 0, .070))
    a0 = V((x0 + .07, .60, .93)); cyl(a0 - V((.04, 0, 0)), a0 + V((.04, 0, 0)), .050, 16, .006, m="gun"); cyl(a0, a0 + V((-.10, .05, .62)), .020, 12, 0, .014, m="dark"); cyl(a0 + V((-.10, .05, .62)), a0 + V((-.106, .053, .66)), .028, 12, .006, m="orange"); An = part("Ant")
    m = dict(Deploy=dict(length=1.5, tracks=dict(Latch=dict(rot=[(0, (0, 0, 0)), (.12, (-28, 0, 0)), (.35, (-28, 0, 0)), (.55, (0, 0, 0))]), Lid=dict(rot=back((115, 0, 0), .16, .72, .06)), Wing=dict(pos=back(tuple(stow * .1), .78, 1.08, .03)), Ant=dict(rot=back((0, 88, 0), .55, .95, .08))), events=[(.12, "beep"), (.74, "thud"), (1.08, "thud"), (1.2, "beep")]),
             Idle=dict(length=4.0, loop=True, tracks=dict(Ant=dict(rot=wob((1.4, .6, 0), 4.0)), Lid=dict(rot=wob((.35, 0, 0), 4.0, 1)))),
             Use=dict(length=1.2, tracks=dict(Keys=dict(pos=[(0, (0, 0, 0)), (.10, (0, 0, -.0009)), (.20, (0, 0, 0)), (.32, (0, 0, -.0009)), (.42, (0, 0, 0))]), Knob=dict(rot=[(0, (0, 0, 0)), (.55, (0, 0, 0)), (.72, (0, 0, -36)), (.80, (0, 0, -36)), (.98, (0, 0, -90)), (1.2, (0, 0, -90))]), Lid=dict(rot=[(0, (0, 0, 0)), (.1, (.5, 0, 0)), (.22, (0, 0, 0)), (.32, (.5, 0, 0)), (.46, (0, 0, 0))])), events=[(.1, "beep"), (.32, "beep"), (.72, "beep")]))
    info = dict(mount=dict(bone="LowerArm_L", rest="arms_fp 쉬는 자세(모델 좌표, m): 자리 (.55, .20, -.25), X = (1,0,0), Y = (0,0,-1), Z = (0,1,0)", note="손목 관절에서 아래팔을 따라 뒤로 10~22cm. 팔과 함께 움직이게 LowerArm_L의 자식으로 둔다."))
    return [F, Li, Wi, Ke, Kn, La, An], dict(pivots=dict(Lid=(c, HY, HZ), Wing=tuple(R @ V((x1, 0, z + .04))), Knob=(c + .33, -.24, 1.03), Keys=(c - .2, -.1, 1.02), Latch=(c, -.54, .91), Ant=tuple(a0)), parent=dict(Wing="Lid"), points=dict(Screen=tuple(R @ V((c, -.005, z - .012))), Touch=(c - .2, -.1, 1.05), Fx=(c, 0, 1.1))), m, info
def wrist_frame(p, x, z):
    """아래팔 위 점 p(눈 기준 m)에 단말기 가운데가 오도록 손목 틀을 놓는다."""
    x = V(x).normalized(); z = V(z); z = (z - x * z.dot(x)).normalized(); y = z.cross(x); M = cols(x, y, z).to_4x4(); return Matrix.Translation(V(p) - M.to_3x3() @ V((-.158, 0, .09))) @ M
WREST = Matrix.Translation((.55, .20, -.25)) @ cols(V((1, 0, 0)), V((0, 0, -1)), V((0, 1, 0))).to_4x4()
def look_wrist(n, out, mo):
    stage(2.0, fill=.10); A = Arms(); M = wrist_frame((.36, .015, -.155), (.22, -1, .10), (-.30, -.05, 1)); A.O["Mesh_L"].hide_render = False; A.move(M @ WREST.inverted()); F = bpy.data.objects["Frame"]; rest = {}
    def put(clip, t): mk.pose(mo, clip, t, rest); F.matrix_world = M; bpy.context.view_layer.update()
    for i, (c, t) in enumerate(((None, 0), ("Deploy", 0), ("Deploy", .45), ("Deploy", .95))): put(c, t); eye(f"{out}/{n}_fp{i}.jpg", res=(1280, 720) if i == 0 else (800, 450))
    put(None, 0); q = M @ V((-.158, 0, .14)); eye(f"{out}/{n}_zoom.jpg", look=tuple(q), fov=30, res=(1100, 800)); p = V((.75, -.25, .10)); eye(f"{out}/{n}_side.jpg", at=p, look=tuple(q - p), fov=34, res=(900, 650))

# ====================================================== 손에 드는 지도 투영기 ======================================================
def terrain(x, y): return .16 * math.exp(-((x - .35) ** 2 + (y - .5) ** 2) / .10) + .11 * math.exp(-((x + .30) ** 2 / .05 + (y + .65) ** 2 / .20)) + .03 * sin(7 * x + 2 * y) * cos(5 * y) + .035 - .06 * math.exp(-((y - .55 * sin(2.2 * x) + .1) / .13) ** 2)
PITCH, HOLD_AT = -50, (.45, 0, -.185)
def map_table_hand():
    W = 1.18; X0, X1, X2, X3 = -1.02, -.35, .35, 1.10; zt = .100; u = lambda x: (x - X0) / (X3 - X0)
    def top(a, b, near):
        """가운데 몸통(0)이나 접히는 날개(-1 가까운 쪽, 1 먼 쪽)의 판과 화면. 지도 UV는 세 조각에 이어진다."""
        cy = .10; P = [(a, -W), (b, -W), (b, W), (a, W)] if near == 0 else [(a, -W + cy), (a + cy, -W), (b, -W), (b, W), (a + cy, W), (a, W - cy)] if near < 0 else [(a, -W), (b - cy, -W), (b, -W + cy), (b, W - cy), (b - cy, W), (a, W)]
        loft([[(x, y, z) for x, y in P] for z in (.030, zt)], "shell", .012); ia, ib = a + (.055 if near < 0 else .012), b - (.055 if near > 0 else .012); box(((ia + ib) / 2, 0, zt), (ib - ia, 2 * W - .12, .010), .004, m="rubber")
        ia += .012 if near < 0 else 0; ib -= .012 if near > 0 else 0; w = W - .075; quad([(ia, w, zt + .0062), (ia, -w, zt + .0062), (ib, -w, zt + .0062), (ib, w, zt + .0062)], "Screen", ((0, u(ia)), (1, u(ia)), (1, u(ib)), (0, u(ib))))
    top(X1, X2, 0); lx([(-.35, 1.16, -.16, .035, .02, .08), (-.24, 1.20, -.24, .035, .02, .10), (.24, 1.20, -.24, .035, .02, .10), (.35, 1.16, -.16, .035, .02, .08)], "dark", .02)
    lathe([(-.34, .20), (-.33, .24), (-.24, .26), (-.20, .26)], "gun", 28); [box((0, y, -.245), (.40, .05, .03), .008, m="gun") for y in np.r_[np.linspace(-1.0, -.4, 6), np.linspace(.4, 1.0, 6)]]
    for s in (-1, 1):                                                                              # 양쪽 손잡이: 앞뒤 팔에 걸린 굵은 봉
        poly([(-.52, -.10), (.52, -.10), (.58, .02), (.52, .085), (-.52, .085), (-.58, .02)], *sorted((s * 1.16, s * 1.30)), .02, m="gun")
        for x in (-.56, .56): lx([(x - .07, .16, -.09, .07, .03, .03), (x + .07, .16, -.09, .07, .03, .03)], "gun", .015, s * 1.44)
        cyl((-.54, s * 1.60, -.01), (.54, s * 1.60, -.01), .140, 24, .02, m="dark"); [cyl((x - .022, s * 1.60, -.01), (x + .022, s * 1.60, -.01), .155, 24, .010, m="rubber") for x in np.linspace(-.42, .42, 13)]; [cyl((x - .035, s * 1.60, -.01), (x + .035, s * 1.60, -.01), .185, 24, .012, m="shell") for x in (-.54, .54)]
        box((.0, s * 1.245, .09), (.70, .10, .035), .012, m="shell"); [cap((x, s * 1.245, .108), (0, 0, 1), .018) for x in (-.31, .31)]; [box((x, s * 1.245, .110), (.05, .035, .008), .003, m=q if s > 0 else "EmitCoil") for x, q in zip((-.20, -.10, 0), ("EmitGreen", "EmitAmber", "rubber"))]
    box((-.30, 0, -.03), (.16, .60, .10), .02, m="dark"); box((-.385, 0, -.06), (.02, .34, .05), .006, m="hazard"); hose([(.30, .95, -.10), (.44, 1.05, -.12), (.62, 1.18, -.09), (.62, 1.36, -.03)], .022, "rubber")
    for x, z in ((X2 + .006, zt), (X1 - .006, zt + .04)): [cyl((x, y - .10, z), (x, y + .10, z), .030, 14, .005, m="steel") for y in (-.95, -.32, .32, .95)]
    F = part("Frame")
    def leaf(a, b, near, name):
        top(a, b, near); e = a if near < 0 else b; k = near; [box(((a + b) / 2, y, .024), (abs(b - a) * .72, .06, .024), .006, m="dark") for y in (-.8, -.4, 0, .4, .8)]; box((e - k * .02, 0, .065), (.05, 1.4, .045), .010, m="dark"); [box((e + k * .004, y, .065), (.012, .10, .020), 0, m="orange") for y in (-.5, .5)]
        [cap((e - k * .16, s * (W - .028), zt), (0, 0, 1), .017) for s in (-1, 1)]; [box((X2 + .05 if k > 0 else X1 - .05, y, zt - .02 + (.02 if k < 0 else 0)), (.10, .14, .035), .008, m="gun") for y in (-.63, 0, .63)]; return part(name)
    LF = leaf(X2 + .015, X3, 1, "LeafF"); LB = leaf(X0, X1 - .015, -1, "LeafB")
    def posts(x, name):
        for s in (-1, 1):
            y = s * (W - .11); cyl((x, y, .17), (x, y, .235), .034, 16, .004, m="steel"); lathe([(.215, .050), (.23, .064), (.275, .064), (.30, .046)], "dark", 20, (x, y, 0)); cyl((x, y, .245), (x, y, .262), .0655, 20, m="EmitCoil")
        return part(name)
    PF = posts(X3 - .11, "PostF"); PB = posts(X0 + .11, "PostB")
    lathe([(-.05, .085), (.0, .10), (.05, .10), (.09, .085)], "orange", 28, (.20, -1.44, .06), (0, 1, 0)); [box((.20 + .1 * cos(a), -1.42, .06 + .1 * sin(a)), (.018, .11, .018), .003, (0, -a, 0), m="rubber") for a in np.arange(14) * pi / 7]; Di = part("Dial")
    nx, ny = 40, 52; xs, ys = np.linspace(X0 + .16, X3 - .16, nx), np.linspace(W - .16, -W + .16, ny); grid([[(x, y, .20 + 1.5 * terrain(x, y)) for y in ys] for x in xs], "Holo", uv=lambda i, j: (j / (ny - 1), i / (nx - 1)), eye=(0, 0, 9)); H = part("Holo")
    m = dict(Deploy=dict(length=2.2, tracks=dict(LeafF=dict(rot=back((0, -180, 0), .30, 1.0, .02)), LeafB=dict(rot=back((0, 180, 0), .08, .72, .02)), PostF=dict(pos=back((0, 0, -.022), 1.05, 1.28, .08)), PostB=dict(pos=back((0, 0, -.022), .85, 1.08, .08)), Holo=dict(scale=[(0, (.001, .001, .001)), (1.35, (.001, .001, .001)), (1.38, (.6, .6, .01)), (1.75, (1, 1, .05)), (2.05, (1, 1, 1.08)), (2.2, (1, 1, 1))]), Dial=dict(rot=[(0, (0, -120, 0)), (.3, (0, 0, 0))])), events=[(.72, "thud"), (1.0, "thud"), (1.3, "beep"), (1.4, "flash")]),
             Idle=dict(length=5.0, loop=True, tracks=dict(Holo=dict(pos=wob((0, 0, .0012), 5.0)), Dial=dict(rot=[(0, (0, 0, 0)), (1.0, (0, 0, 0)), (1.4, (0, 25, 0)), (3.0, (0, 25, 0)), (3.4, (0, 0, 0)), (5.0, (0, 0, 0))]))))
    return [F, LF, LB, PF, PB, Di, H], dict(pivots=dict(LeafF=(X2 + .006, 0, zt), LeafB=(X1 - .006, 0, zt + .04), PostF=(X3 - .11, 0, .1), PostB=(X0 + .11, 0, .1), Dial=(.20, -1.42, .06), Holo=(.04, 0, .13)), parent=dict(PostF="LeafF", PostB="LeafB"), points=dict(HandL=(0, 1.60, -.01), HandR=(0, -1.60, -.01), Screen=(.04, 0, zt), Fx=(.04, 0, .2)), apart=dict(Holo=(0, 0, 9))), m, dict(hold=dict(at=list(HOLD_AT), pitch=PITCH, note="눈 기준 m, 앞쪽을 50도 든다. 손은 GripPistol 자세를 봉 방향에 맞춰 돌린다"))
def look_map(n, out, mo):
    stage(1.6, fill=.10); rest = {}; F = bpy.data.objects["Frame"]; M = Matrix.Translation(HOLD_AT) @ Matrix.Rotation(rad(PITCH), 4, "Y"); hands = [(hold(M @ V((0, k * .160, -.001)), M.to_3x3() @ V((1, 0, 0)), s), s) for s, k in (("R", -1), ("L", 1))]
    def put(c, t): mk.pose(mo, c, t, rest); F.matrix_world = M; bpy.context.view_layer.update()
    for i, (c, t) in enumerate(((None, 0), ("Deploy", 0), ("Deploy", .55), ("Deploy", 1.2))): put(c, t); eye(f"{out}/{n}_fp{i}.jpg", res=(1280, 720) if i == 0 else (800, 450))
    put(None, 0); [A.hide(s) for A, s in hands]; eye(f"{out}/{n}_zoom.jpg", look=(.45, .10, -.18), fov=26, res=(1100, 800)); p = V((.05, -.42, .10)); eye(f"{out}/{n}_side.jpg", at=p, look=tuple(M.translation - p), fov=36, res=(900, 650))
ALL = dict(wrist_terminal=(wrist_terminal, look_wrist, 2048), map_table_hand=(map_table_hand, look_map, 4096))
