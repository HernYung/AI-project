from fp_kit import *
"""들고 쓰는 소품 한 세트(fp_props, 갈래 fp). 물건마다 원점 = 쥐는 자리, 앞 +X(플레이어 쪽 면 = -X), 위 +Z. 1 = 10cm.
식량 팩, 물통, 산소통과 끼우는 자리, 사이오닉 광석, 데이터 칩, 열쇠 카드, 조명탄, 무전기, 신호기. 동작 Use는 한 클립(3초)에 물건마다의 트랙이 함께 들어 있다."""
GAP = 5.0
SHIFT = dict(Fp_Ration=(-.005, .040, .030), Fp_Water=(0, .018, 0), Fp_Ore=(0, .005, .025), Fp_Chip=(-.022, .012, .048), Fp_KeyCard=(-.022, .015, .058))   # 손안(P_Grenade_R)에서 물건을 옮기는 거리(m)
def ro(rows, m, e=2.4, n=32, b=0):
    """Z로 쌓은 둥근 단면. (z, 반x, 반y)"""
    return loft([[(se(cos(t), e) * r[1], se(sin(t), e) * r[2], r[0]) for t in np.arange(n) * 2 * pi / n] for r in rows], m, b)
def key(*a): return [(t, v) for t, v in a]
Z0 = (0, 0, 0)

W, H = .62, .92
def px(y, z):
    """식량 봉지의 두께 반: 가운데가 부풀고 위아래 붙인 자리에서 납작하다."""
    a, b = min(1, abs(y) / W), min(1, abs(z) / H); k = (1 - a ** 3.2) ** .6 * (1 - b ** 4.5) ** .7; return .012 + .24 * k + (.012 * sin(9 * y + 14 * z) * b ** 2 + .010 * sin(17 * z - 6 * y) * a ** 2 + .008 * sin(11 * y) * b) * min(1, k * 4)
def ration():
    ys, zs = np.linspace(-W, W, 33), np.linspace(-H, H - .16, 36); [grid([[(s * px(y, z), y, z) for y in ys] for z in zs], "tan", eye=(s * 9, 0, 0)) for s in (-1, 1)]
    def patch(y0, y1, z0, z1, m, d=.008, s=-1, n=10): grid([[(s * (px(y, z) + d), y, z) for y in np.linspace(y0, y1, n)] for z in np.linspace(z0, z1, max(2, int((z1 - z0) * 14)))], m, eye=(s * 9, 0, 0))
    patch(-.48, .48, -.52, .34, "white", .004, n=16); patch(-.48, .48, .20, .34, "orange", n=16); [patch(-.40, y, z, z + .03, "scrn") for y, z in ((.10, .06), (.26, -.02), (.18, -.10), (.02, -.18))]; patch(.24, .42, -.46, -.28, "orange"); patch(-.5, .5, -.40, .30, "paint2", .004, 1, 16); patch(-.40, .40, .10, .22, "hazard", .008, 1, 14)
    for k in range(9): y = -.40 + .045 * k + .012 * (k % 3); patch(y, y + (.012, .024, .018)[k % 3], -.46, -.28, "scrn", n=2)
    [box((0, 0, z), (.044, 2 * W - .03, .016), .005, m="tan") for z in (-H + .05, -H + .10, -H + .15)]; box((0, 0, -H + .02), (.030, 2 * W, .06), .006, m="foil"); box((0, 0, H - .175), (.036, 2 * W - .02, .035), .008, m="foil"); F = part("Fp_Ration")
    box((0, 0, H - .075), (.030, 2 * W, .15), .008, m="tan"); [box((0, 0, H - .115 + .035 * k), (.042, 2 * W - .03, .012), .004, m="tan") for k in range(4)]; [box((0, s * W, H - .075), (.034, .05, .06), .006, m="orange") for s in (-1, 1)]; Te = part("Fp_RationTear")
    lx([(-.10, .42, -.55, .50, .05, .05), (.10, .42, -.55, .50, .05, .05)], "food", .035); [box((s * .102, y, .30), (.02, .018, .34), .004, m="dark") for y in (-.21, 0, .21) for s in (-1, 1)]; box((0, 0, -.12), (.215, .86, .75), .02, m="foil"); [box((0, 0, .24 - .02 * k), (.23 - .006 * k, .87, .012), .004, (.03 * (-1) ** k, 0, 0), m="foil") for k in range(3)]; B = part("Fp_RationBar")
    return [F, Te, B], dict(Fp_RationTear=(0, .62, .77)), {}, dict(Fp_RationTear=dict(rot=key((0, Z0), (.25, Z0), (.75, (70, 0, 12)), (1.1, (110, 0, 40)), (3, (110, 0, 40))), pos=key((0, Z0), (.75, (0, 0, .004)), (1.1, (0, .05, -.01)), (1.5, (0, .18, -.35)), (3, (0, .18, -.35)))), Fp_RationBar=dict(pos=key((0, Z0), (1.3, Z0), (1.8, (0, 0, .062)), (3, (0, 0, .062)))))
def water():
    ro([(-1.05, .26, .44), (-1.02, .32, .50), (-.90, .34, .52), (.60, .34, .52), (.68, .334, .508), (.76, .312, .468), (.83, .275, .40), (.89, .230, .31), (.94, .190, .215), (.98, .17, .17), (1.06, .17, .17)], "blue"); s = ro([(-1.00, .355, .535), (-.92, .372, .552), (.36, .372, .552), (.44, .352, .532)], "canvas"); one(cut(s, [box((-.4, .20, -.28), (.16, .15, 1.0), .03)])); ro([(-1.09, .30, .47), (-1.06, .345, .525), (-.90, .378, .558), (-.86, .355, .535)], "rubber")
    box((-.335, .20, -.28), (.02, .13, .94), .004, m="scrn"); box((-.349, .20, -.41), (.012, .07, .64), .003, m="EmitCoil"); [box((-.352, .245, z), (.012, .03, .010), 0, m="white") for z in np.linspace(-.70, .14, 7)]
    for z in (-.62, .28): ro([(z - .05, .372, .552), (z - .045, .392, .572), (z + .045, .392, .572), (z + .05, .372, .552)], "canvas2")
    box((-.40, -.20, .28), (.05, .20, .15), .015, m="dark"); box((-.43, -.20, .28), (.02, .10, .05), .006, m="steel"); hose([(0, -.54, .30), (.0, -.72, .22), (.0, -.74, -.30), (.0, -.55, -.62)], .035, "fabric"); [box((-.386, -.14, z), (.02, .26, .07), .006, m=m) for z, m in ((-.05, "orange"), (-.16, "white"))]
    lathe([(1.02, .20), (1.04, .235), (1.12, .235), (1.14, .20)], "gun", 28); lathe([(1.12, .10), (1.13, .115), (1.24, .095), (1.30, .085), (1.31, .05)], "rubber", 24); [box((.27, s * .075, 1.09), (.10, .04, .08), .010, m="gun") for s in (-1, 1)]; cyl((.29, -.10, 1.10), (.29, .10, 1.10), .020, 12, m="steel"); F = part("Fp_Water")
    lathe([(1.145, .245), (1.16, .255), (1.36, .245), (1.40, .20)], "dark", 28); [box((.25 * cos(a), .25 * sin(a), 1.26), (.02, .03, .16), .004, (0, 0, a), m="rubber") for a in np.arange(16) * pi / 8]; cyl((0, 0, 1.395), (0, 0, 1.408), .12, 24, .004, m="orange"); box((.28, 0, 1.17), (.07, .10, .16), .012, m="gun"); box((-.27, 0, 1.20), (.06, .10, .05), .012, m="gun"); C = part("Fp_WaterCap")
    return [F, C], dict(Fp_WaterCap=(.29, 0, 1.10)), dict(Fx_Fp_Water=(0, 0, 1.32)), dict(Fp_WaterCap=dict(rot=key((0, Z0), (.2, Z0), (.42, (0, 138, 0)), (.55, (0, 126, 0)), (.7, (0, 130, 0)), (2.5, (0, 130, 0)), (2.78, (0, -3, 0)), (2.9, Z0), (3, Z0))))
def oxygen():
    lathe([(-.62, .24), (-.60, .30), (-.46, .32), (-.43, .29), (.74, .29), (.90, .25), (1.00, .15), (1.10, .13)], "white", 36); lathe([(-.63, .22), (-.61, .315), (-.44, .335), (-.40, .30)], "rubber", 36); [lathe([(z, .285), (z + .01, .315), (z + .07, .315), (z + .08, .285)], "gun", 36) for z in (-.22, .60)]; lathe([(.36, .285), (.36, .298), (.50, .298), (.50, .285)], "blue", 36)
    box((-.29, 0, .11), (.09, .20, .40), .018, m="dark"); [box((-.340, 0, -.03 + k * .065), (.014, .11, .040), .003, m="EmitCoil" if k < 4 else "rubber") for k in range(5)]; lathe([(1.02, .15), (1.04, .18), (1.12, .18), (1.14, .15)], "gun", 28); [box((.18 * cos(a), .18 * sin(a), 1.08), (.02, .045, .07), .004, (0, 0, a), m="dark") for a in np.arange(12) * pi / 6]; [box((s * .13, 0, 1.22), (.07, .10, .05), .008, m="steel") for s in (-1, 1)]; cyl((0, 0, 1.10), (0, 0, 1.30), .095, 20, .008, m="steel"); [ring((0, 0, z), (0, 0, 1), .096, .010, 24, "rubber") for z in (1.17, 1.26)]; [cap((-.312, 0, z), (-1, 0, 0), .016) for z in (-.185, .635)]; F = part("Fp_O2")
    hollow("shell", [(1.16, .27), (1.16, .37), (1.22, .40), (1.52, .40), (1.58, .35), (1.58, .20), (1.34, .20), (1.30, .27)], n=36); hollow("rubber", [(1.14, .25), (1.13, .30), (1.16, .33), (1.20, .30), (1.20, .25)], n=36); lathe([(1.50, .24), (1.60, .24), (1.68, .17), (1.76, .15)], "gun", 28); hose([(0, 0, 1.74), (0, 0, 1.95), (.14, .05, 2.14), (.40, .10, 2.20), (.66, .12, 2.12)], .080, "rubber", 4); [cyl((0, 0, 1.78 + k * .05), (0, 0, 1.805 + k * .05), .094, 20, m="dark") for k in range(4)]
    [box((.38 * cos(a), .38 * sin(a), 1.40), (.09, .15, .16), .02, (0, 0, a), m="dark") for a in (pi / 2, -pi / 2, 0)]; box((-.40, 0, 1.47), (.05, .16, .05), .01, m="dark"); [box((-.428, y, 1.47), (.012, .035, .022), 0, m=m) for y, m in ((-.04, "EmitGreen"), (.04, "EmitAmber"))]; [cap((-.385, y, 1.47), (-1, 0, 0), .018) for y in (-.13, .13)]; Dk = part("Fp_O2Dock")
    [box((-.18, s * .465, 1.40), (.60, .04, .08), .012, m="gun") for s in (-1, 1)]; box((-.485, 0, 1.40), (.06, .97, .07), .020, m="orange"); [cyl((0, s * .42, 1.40), (0, s * .50, 1.40), .06, 18, .008, m="steel") for s in (-1, 1)]; Lv = part("Fp_O2Lever"); o = (0, 0, -.17); t45 = (0, 0, 45)
    return [F, Dk, Lv], dict(Fp_O2Lever=(0, 0, 1.40)), dict(Fx_Fp_O2=(0, 0, 1.2)), dict(Fp_O2Lever=dict(rot=key((0, Z0), (.10, Z0), (.38, (0, 78, 0)), (.50, (0, 70, 0)), (2.35, (0, 70, 0)), (2.62, (0, -3, 0)), (2.74, Z0), (3, Z0))),
        Fp_O2=dict(rot=key((0, Z0), (.50, Z0), (.78, t45), (2.0, t45), (2.25, Z0), (3, Z0)), pos=key((0, Z0), (.80, Z0), (1.20, o), (1.50, o), (1.95, (0, 0, .001)), (2.02, Z0), (3, Z0))))
def ore():
    from mathutils import noise
    r = random.Random(5); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=.42); o = bpy.context.object; cuts = [(V(n).normalized(), d) for n, d in (((.2, -.5, .8), .33), ((-.9, .2, .1), .35), ((.6, .7, -.2), .36), ((-.3, -.8, -.4), .37), ((.1, .3, -1), .30))]
    for v in o.data.vertices:
        q = v.co.normalized(); k = 1 + .30 * noise.noise(q * 1.5 + V((3, 1, 7))) + .13 * noise.noise(q * 4) + .05 * noise.noise(q * 11)
        for n_, d in cuts:                                                                         # 쪼개진 넓은 면
            e = q.dot(n_) * k * .42; k = k * (d + (e - d) * .15) / e if e > d else k
        v.co = q * .42 * k; v.co.z *= .86; v.co.y *= 1.12
    with mt("rock"): sk._add(o, 0)
    def shard(p, d, l, w, m):
        d = V(d).normalized(); q = d.to_track_quat("Z", "Y"); a0 = r.random() * 6; tilt = r.uniform(-.4, .4); S = []
        for z, k in ((-.12, .8), (.0, 1.0), (l * .72, .92), (l, .16)): S.append([V(p) + q @ V((w * k * cos(a0 + i * pi / 3) * (1.0 if i % 2 else .82), w * k * sin(a0 + i * pi / 3), z + (w * tilt * cos(i * pi / 3) if z > l * .5 else 0))) for i in range(6)])
        loft(S, m, .004)
    for p, d, l, w in (((-.10, -.05, .30), (-.25, -.1, 1), .62, .105), ((.06, .10, .28), (.25, .35, 1), .46, .085), ((-.20, .12, .22), (-.7, .4, .9), .40, .075), ((.02, -.20, .24), (.1, -.75, .9), .42, .080), ((-.28, -.10, .10), (-1, -.25, .5), .34, .066), ((.20, -.06, .24), (.7, -.2, .9), .30, .060), ((-.26, .22, -.04), (-1, .7, .1), .26, .055)): shard(p, d, l, w, "crys")
    for k in range(18):
        a, b = r.random() * 6.3, r.uniform(-.1, .8); q = V((-abs(cos(a) * cos(b)) if k % 3 else cos(a) * cos(b), sin(a) * cos(b), sin(b))); shard(q * .33, q + V((r.uniform(-.3, .3), r.uniform(-.3, .3), .2)), r.uniform(.12, .22), r.uniform(.020, .036), "EmitCrystal")
    return [part("Fp_Ore")], {}, dict(Fx_Fp_Ore=(-.1, 0, .5)), {}
def chip():
    loft([[(x, y, z) for y, z in ((-.30, -.22), (.30, -.22), (.30, .12), (.20, .22), (-.30, .22))] for x in (-.030, .030)], "dark", .010); loft([[(x, y, z) for y, z in ((-.27, -.08), (.27, -.08), (.27, .11), (.19, .19), (-.27, .19))] for x in (-.044, -.028)], "shell", .006); box((-.045, -.13, .06), (.006, .20, .16), .004, m="chip"); [box((-.050, -.20 + .035 * k, .06), (.004, .012, .12), 0, m="copper") for k in range(5)]
    box((-.046, .10, .10), (.008, .14, .05), .004, m="gun"); box((-.051, .10, .10), (.004, .10, .018), 0, m="EmitCoil"); box((-.046, .10, .0), (.006, .16, .022), .002, m="orange"); [box((s * .033, -.255 + .0567 * k, -.155), (.010, .034, .100), .002, m="brass") for k in range(10) for s in (-1, 1)]; [box((-.034, y, .0), (.02, .02, .14), .004, m="rubber") for y in (-.305, .305)]; cap((-.044, .22, -.04), (-1, 0, 0), .018); [box((.032, 0, z), (.008, .44, .018), .003, m="gun") for z in (.0, .05, .10, .15)]
    return [part("Fp_Chip")], {}, {}, {}
def keycard():
    c = .05; loft([[(x, y, z) for y, z in ((-.43 + c, -.27), (.43 - c, -.27), (.43, -.27 + c), (.43, .27 - c), (.43 - c, .27), (-.43 + c, .27), (-.43, .27 - c), (-.43, -.27 + c))] for x in (-.012, .012)], "white", .005); box((-.0135, 0, .195), (.004, .855, .085), 0, m="orange"); box((-.0135, 0, .142), (.004, .855, .010), 0, m="scrn")
    box((-.015, .27, -.02), (.007, .15, .12), .003, m="brass"); [box((-.019, .27, -.02 + z), (.003, .15, .006), 0, m="scrn") for z in (-.025, .025)]; box((-.019, .27, -.02), (.003, .006, .12), 0, m="scrn"); box((-.0145, -.26, -.04), (.005, .22, .26), .002, m="scrn"); box((-.0175, -.26, -.115), (.003, .16, .07), 0, m="paint2"); cyl((-.0165, -.26, -.01), (-.0190, -.26, -.01), .0475, 20, m="paint2")
    [box((-.0135, .02, z), (.004, w, .014), 0, m="scrn") for z, w in ((.08, .22), (.04, .16), (.0, .20))]; [box((-.0135, -.10 + .022 * k, -.21), (.004, (.006, .012, .009)[k % 3], .07), 0, m="scrn") for k in range(16)]; box((-.0145, .345, -.21), (.005, .09, .05), .002, m="EmitCoil"); box((.0135, 0, .16), (.004, .855, .11), 0, m="scrn"); box((.0135, 0, -.06), (.004, .74, .20), 0, m="paint2")
    box((0, 0, .30), (.050, .20, .10), .012, m="gun"); ring((0, 0, .385), (1, 0, 0), .054, .011, 24, "steel"); hose([(0, 0, .43), (0, -.03, .56), (.04, -.14, .66), (.10, -.30, .62), (.16, -.42, .44), (.20, -.46, .16)], .022, "fabric", 3); [cap((-.026, s * .06, .30), (-1, 0, 0), .016) for s in (-1, 1)]
    return [part("Fp_KeyCard")], {}, {}, {}
def flare():
    lathe([(-1.0, .15), (-.98, .17), (-.86, .17), (-.84, .155), (.72, .155), (.74, .13), (.88, .13)], "orange", 28); lathe([(-1.01, .14), (-1.0, .18), (-.82, .18), (-.80, .16)], "rubber", 28); [lathe([(z, .15), (z + .015, .176), (z + .055, .176), (z + .07, .15)], "rubber", 28) for z in np.arange(-.62, .10, .09)]; lathe([(.22, .150), (.22, .160), (.52, .160), (.52, .150)], "white", 28); lathe([(.56, .15), (.57, .172), (.70, .172), (.71, .15)], "gun", 28); [box((-.160, 0, .30 + .055 * k), (.008, .10 - .02 * k, .018), 0, m="scrn") for k in range(3)]
    lathe([(.86, .11), (.90, .11), (.92, .095)], "dark", 24); lathe([(.91, .085), (.93, .080)], "foam", 20); box((-.17, 0, -.90), (.05, .10, .12), .012, m="gun"); ring((-.23, 0, -.90), (0, 1, 0), .066, .011, 22, "steel"); F = part("Fp_Flare")
    lathe([(.745, .150), (.76, .172), (1.10, .172), (1.14, .145), (1.15, .10)], "dark", 28); [box((.172 * cos(a), .172 * sin(a), .93), (.016, .022, .26), .003, (0, 0, a), m="rubber") for a in np.arange(14) * pi / 7]; lathe([(1.14, .11), (1.165, .10)], "red", 24); C = part("Fp_FlareCap"); ro([(.92, .055, .055), (.97, .075, .075), (1.06, .050, .050), (1.16, .012, .012)], "EmitFlare", 2, 14); B = part("Fp_FlareFlame"); e = (-.05, .25, -.35)
    return [F, C, B], dict(Fp_FlareFlame=(0, 0, .92), Fp_FlareCap=(0, 0, .95)), dict(Fx_Fp_Flare=(0, 0, 1.0)), dict(Fp_FlareCap=dict(pos=key((0, Z0), (.30, (0, 0, .003)), (.62, (0, .03, .06)), (.80, (-.035, .010, .045)), (.92, (-.030, -.030, .028)), (1.15, (-.08, .06, .02)), (1.6, e), (3, e)), rot=key((0, Z0), (.30, (0, 0, 70)), (.62, (0, 0, 80)), (.80, (180, 0, 80)), (1.6, (260, 0, 80)), (3, (260, 0, 80)))),
        Fp_FlareFlame=dict(ease="linear", scale=key((0, (.01, .01, .01)), (.90, (.01, .01, .01)), (.96, (1.5, 1.5, 1.8)), (1.1, (.7, .7, .6))) + [(round(1.1 + .1 * k, 2), (1 + .12 * sin(k * 2.1), 1 + .12 * sin(k * 2.9), 1 + .25 * sin(k * 1.7))) for k in range(1, 20)]))
def radio():
    loft([[(x * k, y * k2, z) for x, y in ((-.24, -.30), (-.16, -.38), (.16, -.38), (.24, -.30), (.24, .30), (.16, .38), (-.16, .38), (-.24, .30))] for z, k, k2 in ((-.92, .92, .94), (-.86, 1, 1), (.50, 1, 1), (.60, .96, .97), (.66, .85, .92))], "shell", .02); box((-.235, 0, .30), (.05, .56, .34), .02, m="dark"); box((-.262, 0, .32), (.012, .48, .23), .006, m="rubber"); screen((-.2695, 0, .32), (0, -1, 0), (0, 0, 1), .43, .19); [box((-.262, -.18 + .12 * k, .165), (.02, .085, .040), .008, m="paint2" if k else "orange") for k in range(4)]
    box((-.235, 0, -.32), (.05, .56, .62), .03, m="dark"); [box((-.262, 0, -.57 + .062 * k), (.022, .44 - .025 * abs(k - 4), .026), .006, m="rubber") for k in range(9)]; [cap((-.260, sy * .245, z), (-1, 0, 0), .020) for sy in (-1, 1) for z in (-.585, -.05)]; [box((sx * .20, sy * .345, z), (.14, .10, h), .025, m="rubber") for sx in (-1, 1) for sy in (-1, 1) for z, h in ((-.80, .20), (.54, .18))]
    box((.27, 0, -.10), (.09, .52, 1.10), .025, m="gun"); [box((.32, 0, z), (.02, .40, .05), .008, m="dark") for z in (-.45, -.30, -.15, .0, .15)]; box((.345, 0, .20), (.05, .22, .52), .015, m="steel"); box((0, -.02, .665), (.28, .56, .03), .008, m="dark"); box((-.13, -.20, .685), (.05, .10, .02), .004, m="EmitGreen"); lathe([(.66, .075), (.68, .085), (.78, .085), (.80, .065)], "gun", 24, (0, .24, 0)); F = part("Fp_Radio")
    lathe([(.79, .058), (.81, .070), (.95, .062), (1.00, .042), (1.62, .034), (1.66, .040), (1.72, .040), (1.74, .025)], "rubber", 20, (0, .24, 0)); [ring((0, .24, z), (0, 0, 1), .040, .007, 18, "dark") for z in np.arange(1.04, 1.6, .06)]; A_ = part("Fp_RadioAnt"); box((-.02, .395, .12), (.24, .05, .42), .022, m="orange"); [box((-.02, .422, .12 + z), (.17, .012, .022), .004, m="rubber") for z in (-.12, -.06, 0, .06, .12)]; K_ = part("Fp_RadioKey")
    lathe([(.68, .080), (.70, .092), (.80, .088), (.82, .070)], "dark", 24, (0, -.08, 0)); [box((.089 * cos(a), -.08 + .089 * sin(a), .75), (.012, .014, .09), .002, (0, 0, a), m="rubber") for a in np.arange(14) * pi / 7]; box((-.05, -.08, .823), (.06, .016, .006), 0, m="white"); N_ = part("Fp_RadioKnob"); d = (0, -.0025, 0)
    return [F, A_, K_, N_], dict(Fp_RadioAnt=(0, .24, .80), Fp_RadioKey=(-.02, .38, .12), Fp_RadioKnob=(0, -.08, .75)), dict(Fx_Fp_Radio=(-.28, 0, -.3)), dict(Fp_RadioKnob=dict(rot=key((0, Z0), (.15, Z0), (.45, (0, 0, -60)), (3, (0, 0, -60)))), Fp_RadioKey=dict(pos=key((0, Z0), (.7, Z0), (.82, d), (2.3, d), (2.42, Z0), (3, Z0))), Fp_RadioAnt=dict(rot=key((0, Z0), (.75, Z0), (.9, (3, 2, 0)), (1.1, (-2, -1, 0)), (1.35, (1, 0, 0)), (1.6, Z0), (3, Z0))))
def signal():
    ro([(-1.0, .15, .15), (-.97, .20, .20), (-.80, .21, .21), (-.76, .185, .185), (.10, .185, .185), (.20, .24, .24)], "dark", 2, 28); [lathe([(z, .18), (z + .015, .208), (z + .05, .208), (z + .065, .18)], "rubber", 28) for z in np.arange(-.70, .06, .085)]; [box((.205 * cos(a), .205 * sin(a), -.88), (.05, .08, .16), .012, (0, 0, a), m="shell") for a in np.arange(3) * 2 * pi / 3]
    lz([(.18, .24, .24, .08), (.26, .33, .33, .11), (.60, .35, .35, .12), (.68, .30, .30, .10)], "shell", .02); box((-.345, 0, .44), (.03, .30, .20), .012, m="dark"); [box((-.363, -.09 + .06 * k, .47), (.010, .036, .06), 0, m="EmitCoil" if k < 3 else "rubber") for k in range(4)]; box((-.365, 0, .385), (.014, .20, .04), .006, m="orange"); [cap((-.352, y, .56), (-1, 0, 0), .016) for y in (-.12, .12)]; hollow("gun", [(.66, .12), (.66, .26), (.74, .28), (.80, .26), (.80, .12)], n=28); P3 = [k * 2 * pi / 3 + pi for k in range(3)]; [box((.30 * cos(a), .30 * sin(a), .69), (.10, .16, .07), .015, (0, 0, a), m="gun") for a in P3]; F = part("Fp_Signal"); A_, piv, tr = [], {}, {}
    for i, a in enumerate(P3):                                                                     # 펴진 안테나 날개. 접으면 몸통 옆에 붙는다
        with grp(Matrix.Rotation(a, 4, "Z")):
            lx([(.38, .085, .70, .76, .015, .015), (.52, .105, .70, .775, .02, .02), (.98, .070, .72, .775, .02, .02), (1.10, .035, .73, .765, .01, .01)], "shell", .010); box((.70, 0, .782), (.46, .035, .012), .003, m="copper"); [box((.54 + .12 * k, 0, .780), (.022, .13 - .015 * k, .012), .003, m="dark") for k in range(4)]; cyl((.38, -.09, .73), (.38, .09, .73), .038, 14, .005, m="steel"); box((1.06, 0, .772), (.05, .03, .010), 0, m="orange")
        A_.append(part(f"Fp_SignalArm{i}")); piv[f"Fp_SignalArm{i}"] = (.38 * cos(a), .38 * sin(a), .73); q = .10 * i; tr[f"Fp_SignalArm{i}"] = about((-sin(a), cos(a), 0), key((0, 86), (.15 + q, 86), (.55 + q, -5), (.70 + q, 2), (.82 + q, 0), (3, 0)))
    cyl((0, 0, .62), (0, 0, .92), .075, 18, .006, m="steel"); lathe([(.90, .12), (.92, .15), (.98, .15), (1.0, .12)], "gun", 28); lathe([(.99, .085), (1.20, .085), (1.24, .05)], "EmitAmber", 24); [cyl((.125 * cos(a), .125 * sin(a), .97), (.125 * cos(a), .125 * sin(a), 1.24), .012, 8, m="gun") for a in np.arange(6) * pi / 3]; lathe([(1.22, .13), (1.24, .15), (1.29, .14), (1.31, .08)], "shell", 28); L_ = part("Fp_SignalLamp"); piv["Fp_SignalLamp"] = (0, 0, .9); d = (0, 0, -.018)
    tr["Fp_SignalLamp"] = dict(pos=key((0, d), (.75, d), (1.05, (0, 0, .002)), (1.2, Z0), (3, Z0)), rot=key((0, Z0), (1.2, Z0), (3, (0, 0, 540)))); return [F] + A_ + [L_], piv, dict(Fx_Fp_Signal=(0, 0, 1.1)), tr

PROPS = [ration, water, oxygen, ore, chip, keycard, flare, radio, signal]
def fp_props():
    sk.PAL.update(crys=((112, 160, 188), .20, .0, .15, .15)); L, piv, pts, tr, items = [], {}, {}, {}, {}
    for i, f in enumerate(PROPS):
        P, pv, pt, t = f(); d = V((0, GAP * i, 0)); items[P[0].name] = dict(parts=[o.name for o in P], use=bool(t), hold=list(SHIFT.get(P[0].name, (0, 0, 0))))
        for o in P: o.data.transform(Matrix.Translation(d)); piv[o.name] = tuple(V(pv.get(o.name, Z0)) + d)
        for k, p in pt.items(): pts[k] = tuple(V(p) + d)
        L += P; tr.update(t)
    ev = [(.3, "beep", "Fx_Fp_Radio"), (.38, "thud", "Fx_Fp_O2"), (.8, "steam", "Fx_Fp_O2"), (.92, "spark", "Fx_Fp_Flare"), (.96, "flash", "Fx_Fp_Flare"), (1.2, "beep", "Fx_Fp_Signal"), (2.02, "thud", "Fx_Fp_O2")]
    m = dict(Use=dict(length=3.0, tracks=tr, events=ev), Idle=dict(length=3.0, loop=True, tracks=dict(Fp_FlareFlame=dict(ease="linear", scale=lin(lambda u: (1 + .1 * sin(4 * pi * u), 1 + .1 * sin(6 * pi * u), 1 + .2 * sin(8 * pi * u)), 3.0, 24)), Fp_SignalLamp=dict(rot=key((0, Z0), (3, (0, 0, 360))), ease="linear"))))
    return L, dict(pivots=piv, parent={}, points=pts), m, dict(items=items, hold=dict(bone="Hand_R", at="arms_fp의 P_Grenade_R", pose="HoldGrenade", note="물건의 원점을 P_Grenade_R에서 items의 hold만큼 옮겨 둔다"))
def look_props(n, out, mo):
    O = bpy.data.objects; stage(1.8, fill=.10); A = Arms(); A.pose("HoldGrenade", "R"); g = A.at("P_Grenade_R").translation; rest = {}; mk.pose(mo, None, 0, rest); IT = json.load(open(f"{out}/{n}.motion.json", encoding="utf-8"))["items"]; home = {k: O[k].location.copy() for i in IT.values() for k in i["parts"]}
    turn = Matrix.Translation(g) @ Matrix.Rotation(rad(14), 4, "Z") @ Matrix.Rotation(rad(-14), 4, "Y"); hand = A.O["Mesh_R"]
    for j, (top, it) in enumerate(IT.items()):
        for c, t in ((None, 0), ("Use", 1.0)) if it["use"] else ((None, 0),):
            mk.pose(mo, c, t, rest); d = Matrix.Translation(V(it["hold"]) - home[top])
            for k in home: O[k].hide_render = k not in it["parts"]
            for k in it["parts"]: O[k].matrix_basis = turn @ d @ O[k].matrix_basis
            bpy.context.view_layer.update(); eye(f"{out}/p{j}_{'u' if c else 'r'}_fp.jpg", res=(960, 540))
            if not c: hand.hide_render = True; eye(f"{out}/p{j}_zoom.jpg", at=g + V((-.40, .02, .06)), look=(.40, -.02, -.05), fov=34, res=(960, 540)); hand.hide_render = False
ALL = dict(fp_props=(fp_props, look_props, 4096))
