"""수류탄 8종(grenades)과 탄약(ammo)을 만든다. 크레딧을 쓰지 않는다.
사용: blender -b --python grenade_build.py -- 출력폴더 [grenades,ammo] [텍스처크기=4096] [보기 단계 0~2]
좌표: 1 = 10cm. 물건을 X로 띄워 놓고 한 텍스처로 굽는다. 작은 탄은 K배로 크게 만들어 굽고 내보낼 때 줄인다.
- grenades: Gren_<종류> 원점 = 자기 중심, 위 = +Z. Pin_<종류>는 그 수류탄의 자식(원점 = 핀이 꽂힌 자리).
  Leg_Mine_0~2 = 지뢰 다리(원점 = 경첩, 로컬 Y축으로 -FOLD도 돌리면 몸통에 붙게 접힌다).
- ammo: 탄·유탄·로켓은 머리 = +X, 원점 = 중심. 연료통·축전지·상자는 위 = +Z, 원점 = 바닥 가운데."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
sk.PAL.update(fuel=((255, 142, 34), .2, 0, 0, 0), gel=((176, 128, 58), .3, 0, 0, .2), pale=((168, 168, 156), .6, .02, .8, .8), foil=((146, 100, 72), .34, .7, .1, .3))
Z = (0, 0, 1); T = 2 * math.pi; FOLD = 148
sk._add.__defaults__ = (.012, 1); sk.box.__defaults__ = (.012, (0, 0, 0), 1, None)                     # 작은 물건이라 모깎기는 한 단(나머지는 노멀맵이 둥글린다)

# ---------- 도우미 ----------
def mesh(bm, m, b=0, seg=2):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("l"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("l", me); bpy.context.collection.objects.link(o)
    with mt(m): return sk._add(o, b, seg)
def lathe(prof, n=32, m="gun", b=0):
    """(반지름, z) 윤곽을 Z축으로 돌린다. 양 끝은 막는다."""
    bm = bmesh.new(); R = [[bm.verts.new((r * math.cos(T * k / n), r * math.sin(T * k / n), z)) for k in range(n)] if r > 1e-4 else [bm.verts.new((0, 0, z))] for r, z in prof]
    for a, c in zip(R, R[1:]):
        for k in range(n):
            j = (k + 1) % n; f = list(dict.fromkeys([a[k % len(a)], a[j % len(a)], c[j % len(c)], c[k % len(c)]]))
            if len(f) > 2: bm.faces.new(f)
    for r in (R[0], R[-1]):
        if len(r) > 1: bm.faces.new(r)
    return mesh(bm, m, b)
def hose(pts, r=.03, m="rubber"):
    """ship_kit.hose와 같고 면만 적다."""
    c = bpy.data.curves.new("c", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 1 if r < .03 else 2; c.resolution_u = 4; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 3
    for k, q in enumerate(pts): s.points[k].co = (*q, 1)
    o = bpy.data.objects.new("c", c); bpy.context.collection.objects.link(o); sk.pick(o); bpy.ops.object.convert(target="MESH")
    with mt(m): return sk._add(bpy.context.object, 0)
def pellet(x, y, z, r): lathe([(r * math.sin(math.pi * k / 7), z - r * math.cos(math.pi * k / 7)) for k in range(8)], 14, "steel").data.transform(Matrix.Translation((x, y, 0)))
def holes(rows, n, r, a0=9):
    """둘레에 뚫을 구멍(파낼 조각들)."""
    return [cyl((.18 * math.cos(t), .18 * math.sin(t), z), (.45 * math.cos(t), .45 * math.sin(t), z), r, 10) for i, z in enumerate(rows) for t in [math.radians(a0) + T * (k + .5 * (i % 2)) / n for k in range(n)]]
def lever(path, w, t, a, b):
    """안전 손잡이쇠: 어두운 쇠판 위에 장갑 띠(path[a:b])를 덧댄다."""
    strip(path, w, t, .01, "gun"); Q = path[a:b]; o = strip(Q, w * .6, t + .022, .008, "shell"); return o
def shard(prof, a, w, t=.05, na=2, b=.01, m="shell"):
    """축을 감싼 휜 장갑판. prof = 바깥 윤곽 (r, z), a = 가운데 각(도), w = 벌어진 각(도), t = 두께."""
    bm = bmesh.new(); A = [math.radians(a - w / 2 + w * k / na) for k in range(na + 1)]; G = [[[bm.verts.new(((r - d) * math.cos(q), (r - d) * math.sin(q), z)) for q in A] for r, z in prof] for d in (0, t)]; N = len(prof) - 1; F = bm.faces.new
    for i in range(N):
        for g in G: [F((g[i][k], g[i][k + 1], g[i + 1][k + 1], g[i + 1][k])) for k in range(na)]
        for k in (0, na): F((G[0][i][k], G[0][i + 1][k], G[1][i + 1][k], G[1][i][k]))
    for i in (0, N): [F((G[0][i][k], G[0][i][k + 1], G[1][i][k + 1], G[1][i][k])) for k in range(na)]
    return mesh(bm, m, b, 1)
def turn(i, deg):
    """i번째 뒤로 만든 조각들을 Z축으로 돌린다."""
    M = Matrix.Rotation(math.radians(deg), 4, "Z"); [o.data.transform(M) for o in sk.OBJ[i:]]
def spin(fn, n, a0=0):
    """fn이 +X 쪽에 만든 조각을 Z축 둘레로 n번."""
    for k in range(n): i = len(sk.OBJ); fn(); turn(i, a0 + 360 * k / n)
def strip(path, w, t=.035, b=.008, m="steel"):
    """XZ 길을 따라 꺾인 폭 w의 쇠판(손잡이쇠)."""
    P = [Vector(p) for p in path]; U = []
    for i in range(len(P)): d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); U.append(P[i] + Vector((-d.y, d.x)) * t)
    return poly([tuple(p) for p in P] + [tuple(p) for p in reversed(U)], -w / 2, w / 2, b, m=m)
def hexbolt(r, z, R=.035): cyl((r, 0, z - .01), (r, 0, z + .018), R, 6, .004, m="steel")
def studs(r, z, n, a0=0, R=.03): spin(lambda: cyl((r - .02, 0, z), (r + .014, 0, z), R, 6, .004, m="steel"), n, a0)
def ringpin(x, z, y1=.17, R=.15):
    """가로로 꿴 안전핀과 당김 고리(-Y쪽)."""
    cyl((x, -y1 - .06, z), (x, y1 + .05, z), .021, 10, m="steel"); cyl((x, y1 + .02, z), (x, y1 + .07, z), .035, 10, .008, m="steel"); cyl((x, -y1 - .075, z), (x, -y1 - .02, z), .04, 12, .006, m="steel"); ring((x, -y1 - .075, z - R + .012), (1, .25, 0), R, .021, 24, "steel")
def head(z, r=.17):
    """공통 신관 머리: 목, 육각 이음쇠, 손잡이쇠를 무는 홈통. 핀 자리는 (0, z + .25)."""
    lathe([(r * 1.35, z - .02), (r * 1.35, z + .04), (r * 1.15, z + .07), (r, z + .07), (r, z + .12)], 24, "dark"); lathe([(r * 1.25, z + .10), (r * 1.25, z + .17)], 6, "steel", .01)
    box((0, 0, z + .235), (r * 1.9, .24, .15), .025, m="gun"); [box((0, s * .135, z + .25), (r * 1.5, .05, .20), .018, m="dark") for s in (-1, 1)]

P, PIV, PAR, ROT, KS = [], {}, {}, {}, {}
def put(name, x, piv=(0, 0, 0), par=None, K=1, lay=False):
    o = part(name); o.data.transform(Matrix.Translation((x, 0, 0)) @ (Matrix.Rotation(math.pi / 2, 4, "Y") if lay else Matrix())); PIV[name] = tuple(Vector(piv) + Vector((x, 0, 0)))
    if par: PAR[name] = par
    KS[name] = KS[par] if par else K; P.append(o)
def mid(name):
    """원점을 물건의 상자 가운데로."""
    v = np.array([w.co for w in bpy.data.objects[name].data.vertices]); PIV[name] = tuple(float(q) for q in (v.min(0) + v.max(0)) / 2)

# ---------- A. 수류탄 ----------
def g_frag(x):
    R = lambda z: .445 * math.sqrt(max(0, 1 - (z / .60) ** 2)) ** .8; prof = lambda a, b, d=0, k=3: [(R(a + (b - a) * i / k) - d, a + (b - a) * i / k) for i in range(k + 1)]
    lathe(prof(-.50, .47, .085, 10), 24, "dark")
    for i, (a, b) in enumerate([(-.47, -.20), (-.165, .125), (.16, .42)]): [shard(prof(a, b), 45 * k + 22.5 * (i % 2), 36, .085, 2, .022, "shell" if (k + i) % 4 else "gun") for k in range(8)]
    lathe([(.24, -.56), (.27, -.53), (.27, -.45), (.2, -.43)], 8, "gun", .012); cyl((0, 0, -.585), (0, 0, -.55), .1, 6, .008, m="steel")
    lathe([(.30, .39), (.30, .45), (.22, .49)], 24, "gun"); head(.47)
    lever([(-.19, .80), (.17, .80), (.36, .66), (.49, .36), (.52, .02), (.49, -.28), (.53, -.36)], .22, .04, 2, 6); [lathe([(.372, z - .008), (.372, z + .008)], 24, "EmitCoil") for z in (-.182, .142)]; box((-.17, 0, .79), (.07, .24, .07), .012, m="steel")
    put("Gren_Frag", x); ringpin(0, .72); put("Pin_Frag", x, (0, 0, .72), "Gren_Frag")
def g_he(x):
    lathe([(0, -.46), (.47, -.46), (.485, -.2), (.49, 0), (.485, .2), (.47, .46), (0, .46)], 36, "shell")
    for s in (-1, 1): lathe([(.40, s * .58), (.50, s * .58), (.575, s * .51), (.575, s * .36), (.53, s * .31), (.46, s * .31)], 36, "gun", .012); studs(.575, s * .435, 6, 30, .036)
    lathe([(.499, -.05), (.499, .05)], 36, "hazard"); [lathe([(.503, z - .012), (.503, z + .012)], 36, "dark") for z in (-.075, .075)]
    lathe([(.36, -.60), (.40, -.57), (.40, -.5)], 32, "dark"); lathe([(.41, .50), (.41, .60), (.34, .66), (.22, .68)], 32, "paint"); spin(lambda: hexbolt(.33, .665, .03), 6, 30)
    head(.66, .2); lever([(-.23, 1.0), (.25, 1.0), (.50, .86), (.66, .62), (.67, .2), (.63, .1)], .30, .05, 2, 5); spin(lambda: box((.57, 0, .435), (.03, .09, .035), .006, m="EmitCoil"), 3, 60); box((.62, 0, .40), (.09, .16, .1), .015, m="dark"); box((-.2, 0, .985), (.07, .32, .08), .014, m="steel")
    put("Gren_HE", x, K=1.1); ringpin(0, .91, .19, .17); put("Pin_HE", x, (0, 0, .91), "Gren_HE")
def g_fire(x):
    lathe([(.34, -.70), (.40, -.66), (.42, -.60), (.42, -.42), (.38, -.39)], 32, "gun", .01); lathe([(.38, .33), (.42, .36), (.42, .50), (.30, .62), (.20, .64)], 32, "orange", .01); lathe([(.425, .40), (.425, .45)], 32, "dark")
    lathe([(.352, -.40), (.352, .17)], 32, "fuel"); lathe([(.365, -.40), (.365, .34)], 32, "Glass"); cyl((0, 0, .15), (0, 0, .36), .07, 12, m="foil"); lathe([(.12, .30), (.12, .335)], 16, "EmitAmber")
    spin(lambda: (poly([(.36, -.48), (.45, -.52), (.475, -.40), (.445, -.30), (.445, .22), (.475, .32), (.44, .46), (.36, .42), (.385, .2), (.385, -.3)], -.05, .05, .014, m="shell"), cyl((.45, 0, -.44), (.482, 0, -.44), .03, 6, .004, m="steel"), cyl((.45, 0, .37), (.476, 0, .37), .03, 6, .004, m="steel")), 4, 45)
    ring((0, 0, -.06), Z, .392, .026, 32, "gun"); spin(lambda: box((.43, 0, -.55), (.03, .10, .07), .008, m="hazard"), 4)
    head(.62, .16); cyl((-.10, 0, .87), (-.10, 0, 1.0), .055, 12, .01, m="foil"); lever([(-.05, .95), (.18, .95), (.40, .80), (.52, .55), (.54, .12), (.50, .02)], .20, .04, 2, 5)
    put("Gren_Fire", x, K=1.12); ringpin(.02, .87); put("Pin_Fire", x, (.02, 0, .87), "Gren_Fire")
def g_gas(x):
    def tube(z0, z1, rows, n):
        o = lathe([(.27, z0), (.30, z0 + .02), (.30, z1 - .02), (.27, z1)], 28, "shell"); C = [cyl((0, 0, z0 - .1), (0, 0, z1 + .1), .235, 24)]
        C += holes(rows, 2 * n, .046)
        cut(o, C); cyl((0, 0, z0 + .02), (0, 0, z1 - .02), .15, 16, m="rubber"); [lathe([(.175, z - .018), (.175, z + .018)], 16, "EmitGreen") for z in rows]
    tube(.24, .66, (.34, .45, .56), 4); tube(-.72, -.46, (-.59,), 4)
    lathe([(.26, -.48), (.33, -.46), (.33, -.40), (.265, -.36), (.265, .15), (.33, .19), (.33, .25), (.26, .27)], 24, "gun"); [shard([(.315, -.33), (.325, -.28), (.325, .08), (.315, .13)], 60 + 120 * k, 92, .05, 5, .014, "paint") for k in range(3)]
    for k in range(3): i = len(sk.OBJ); box((.275, 0, -.10), (.03, .055, .36), .008, m="dark"); [box((.292, 0, -.22 + .08 * j), (.012, .034, .05), .003, m="EmitGreen" if k == 2 else "steel") for j in range(4)]; turn(i, 120 * k)
    lathe([(.26, -.82), (.31, -.79), (.33, -.74), (.33, -.69), (.27, -.67)], 24, "gun"); lathe([(.27, .63), (.33, .65), (.33, .72), (.27, .80), (.14, .82)], 24, "gun"); studs(.33, .685, 6, 0, .024)
    lathe([(.15, .80), (.15, .88), (.11, .92)], 6, "steel", .01); lathe([(.334, .205), (.334, .235)], 24, "hazard")
    put("Gren_Gas", x, K=1.32); cyl((0, 0, .74), (0, 0, .97), .035, 12, m="steel"); lathe([(.075, .925), (.075, .965)], 12, "dark", .008); ring((0, 0, 1.105), (0, 1, 0), .15, .024, 24, "steel"); put("Pin_Gas", x, (0, 0, .92), "Gren_Gas")
def g_smoke(x):
    lathe([(.40, -.52), (.47, -.48), (.49, -.42), (.49, -.34), (.45, -.31), (.45, .03), (.49, .06), (.49, .13), (.43, .2), (.30, .22)], 40, "paint2", .008); lathe([(.456, -.22), (.456, -.04)], 40, "pale"); spin(lambda: box((.47, 0, -.14), (.05, .07, .38), .012, m="gun"), 6)
    lathe([(.17, .2), (.17, .52)], 20, "rubber"); lathe([(.36, .19), (.38, .22), (.36, .26), (.30, .27)], 32, "gun")
    spin(lambda: poly([(.16, .22), (.33, .24), (.41, .50), (.16, .50)], -.018, .018, .005, m="gun"), 10); lathe([(.20, .48), (.44, .47), (.47, .50), (.47, .55), (.38, .63), (.24, .66), (.23, .60), (0, .58)], 40, "shell"); lathe([(.473, .505), (.473, .535)], 40, "pale")
    spin(lambda: box((.12, 0, .62), (.24, .03, .05), .006, m="dark"), 6); cyl((0, 0, .57), (0, 0, .69), .07, 8, .01, m="steel")
    box((.52, 0, .11), (.14, .22, .16), .02, m="dark"); lever([(.24, .66), (.44, .645), (.58, .53), (.61, .20), (.58, -.22), (.62, -.30)], .21, .042, 2, 5)      # 갓 위를 누르다가 옆으로 꺾여 몸통을 감싼다
    put("Gren_Smoke", x, K=1); ringpin(.53, .12, .15, .14); put("Pin_Smoke", x, (.53, 0, .12), "Gren_Smoke")
def g_shock(x):
    lathe([(.20, -.78), (.27, -.74), (.29, -.68), (.29, -.60), (.24, -.57)], 8, "gun", .012); lathe([(.225, -.60), (.225, -.08)], 20, "dark"); [lathe([(.22, z), (.262, z + .015), (.262, z + .05), (.22, z + .065)], 20, "rubber") for z in np.arange(-.55, -.12, .085)]
    lathe([(.24, -.12), (.34, -.08), (.38, -.02), (.38, .08), (.30, .13), (.2, .13)], 8, "shell", .014); studs(.352, .03, 8, 22.5, .026)
    cyl((0, 0, .1), (0, 0, .62), .105, 20, m="EmitCoil"); [lathe([(.10, z), (.185, z + .008), (.185, z + .045), (.10, z + .053)], 20, "foil" if k % 2 else "gun") for k, z in enumerate(np.arange(.15, .57, .083))]
    lathe([(.14, .58), (.21, .61), (.21, .69), (.13, .76)], 8, "gun", .012)
    def prong():
        poly([(.25, .10), (.36, .08), (.44, .24), (.47, .44), (.61, .66), (.57, .70), (.40, .50), (.355, .28)], -.05, .05, .014, m="gun"); poly([(.36, .02), (.46, .05), (.505, .26), (.47, .28), (.42, .14), (.36, .13)], -.075, .075, .014, m="shell")
        cyl((.565, 0, .655), (.62, 0, .735), .058, 10, .008, m="rubber"); cyl((.60, 0, .71), (.70, 0, .87), .034, 10, 0, .006, m="steel"); cyl((.555, 0, .640), (.575, 0, .669), .064, 12, m="EmitCoil"); hose([(.2, 0, .64), (.32, 0, .70), (.44, 0, .62), (.52, 0, .60)], .018, "foil")
    spin(prong, 4, 45); box((.283, 0, -.34), (.06, .1, .34), .012, m="shell"); box((.315, 0, -.27), (.012, .04, .12), .003, m="EmitCoil")
    put("Gren_Shock", x, K=1.1); cyl((0, 0, .7), (0, 0, .86), .035, 12, m="steel"); box((0, 0, .90), (.12, .36, .085), .025, m="rubber"); box((0, 0, .90), (.128, .05, .092), .008, m="hazard"); put("Pin_Shock", x, (0, 0, .76), "Gren_Shock")
def g_sticky(x):
    lathe([(.36, -.16), (.50, -.13), (.54, -.06), (.54, .03), (.46, .07), (.3, .09)], 36, "dark"); [shard([(.55, .0), (.53, .07), (.40, .15), (.27, .175)], 60 * k + 30, 50, .055, 4, .012, "shell") for k in range(6)]
    lathe([(.36, -.21), (.40, -.19), (.40, -.14)], 36, "gel"); [lathe([(r - .03, -.24), (r, -.235), (r, -.2)], 24, "gel") for r in (.33, .22, .11)]
    def foot():
        box((.55, 0, -.01), (.20, .13, .10), .018, m="gun"); cyl((.61, -.10, -.02), (.61, .10, -.02), .05, 12, .006, m="steel"); poly([(.57, .02), (.66, .035), (.78, -.08), (.78, -.15), (.68, -.12), (.58, -.06)], -.055, .055, .012, m="shell"); cyl((.76, 0, -.17), (.76, 0, -.11), .115, 12, .012, m="gun"); cyl((.76, 0, -.245), (.76, 0, -.17), .135, 12, .012, .10, m="gel")
    spin(foot, 6); lathe([(.28, .13), (.28, .22), (.24, .25), (.205, .25), (.20, .17), (0, .17)], 24, "gun"); lathe([(.185, .16), (.185, .205)], 24, "EmitRed"); lathe([(.155, .17), (.155, .25), (.13, .275), (0, .285)], 28, "orange", .006); spin(lambda: box((.275, 0, .20), (.08, .10, .13), .014, m="gun"), 3, 30)
    put("Gren_Sticky", x, K=1.15)
def g_mine(x):
    lathe([(.30, -.27), (.38, -.20), (.38, -.10), (.34, -.08), (.34, .22), (.38, .24), (.38, .31), (.27, .40), (.2, .41)], 6, "dark", .012); [shard([(.41, -.10), (.44, -.03), (.44, .14), (.40, .24)], 60 * k + 30, 46, .06, 1, .014, "paint" if k % 2 else "shell") for k in range(6)]
    lathe([(.29, .38), (.29, .44), (.24, .47)], 24, "gun"); lathe([(.225, .45), (.225, .61)], 24, "rubber"); lathe([(.232, .518), (.232, .542)], 24, "EmitRed"); lathe([(.25, .45), (.25, .61)], 24, "Glass"); spin(lambda: box((.25, 0, .53), (.05, .06, .18), .01, m="gun"), 3)      # 사방을 보는 감지 띠
    lathe([(.27, .595), (.33, .625), (.33, .67), (.20, .75), (.1, .76)], 6, "shell", .014); cyl((0, 0, .75), (0, 0, .79), .07, 12, .008, m="gun"); cyl((0, 0, .78), (0, 0, .81), .035, 10, m="EmitRed"); spin(lambda: box((.40, 0, .165), (.12, .20, .13), .016, m="gun"), 3)
    i = len(sk.OBJ); cyl((.36, 0, .03), (.46, 0, .03), .12, 20, .012, m="gun"); cyl((.45, 0, .03), (.49, 0, .03), .085, 20, .01, m="orange"); turn(i, -90)      # 누름 장치
    lathe([(.14, -.31), (.20, -.29), (.20, -.26)], 16, "gun"); put("Gren_Mine", x, K=1.05)
    for k in range(3):
        cyl((.47, -.115, .165), (.47, .115, .165), .055, 12, .008, m="steel"); poly([(.43, .17), (.49, .225), (.56, .15), (.70, -.09), (.63, -.13), (.45, .11)], -.065, .065, .016, m="gun"); poly([(.60, -.02), (.655, .01), (.865, -.36), (.855, -.45), (.79, -.44), (.585, -.09)], -.05, .05, .014, m="shell"); box((.725, 0, -.10), (.02, .05, .10), .004, (0, -.52, 0), m="hazard")
        cyl((.64, -.072, -.05), (.64, .072, -.05), .034, 6, .004, m="steel"); box((.835, 0, -.47), (.16, .17, .05), .014, m="rubber"); cyl((.83, -.07, -.43), (.83, .07, -.43), .035, 10, .006, m="steel")
        turn(0, 120 * k); n = f"Leg_Mine_{k}"; put(n, x, Matrix.Rotation(math.radians(120 * k), 3, "Z") @ Vector((.47, 0, .165)), "Gren_Mine"); ROT[n] = 120 * k

# ---------- B. 탄약 (Z로 세워 만들고 눕힌다. K = 크게 만든 배수) ----------
def a_pistol(x):                                                                         # 3.6cm: 짧고 굵은 탄자
    lathe([(0, .74), (.03, .68), (.10, .42), (.155, .10), (.165, -.10), (.165, -.16)], 28, "steel"); lathe([(.150, -.18), (.185, -.15), (.185, -.06), (.168, -.04)], 28, "gun"); lathe([(.14, -.16), (.14, -.62)], 24, "dark")
    [lathe([(.14, z), (.178, z + .015), (.178, z + .075), (.14, z + .09)], 28, "foil") for z in (-.30, -.42, -.54)]; lathe([(.10, -.70), (.17, -.68), (.17, -.61), (.12, -.58)], 28, "gun"); lathe([(.06, -.715), (.06, -.69)], 12, "foil"); put("Ammo_Pistol", x, K=4, lay=True)
def a_rifle(x):                                                                          # 6.2cm: 길고 날렵, 꼬리 고리 4개와 짧은 날개
    lathe([(0, .95), (.022, .86), (.07, .52), (.105, .12), (.11, -.05)], 24, "steel"); lathe([(.10, -.08), (.135, -.05), (.135, .05), (.108, .09)], 24, "gun"); lathe([(.085, 0), (.085, -.86)], 20, "dark")
    [lathe([(.085, z), (.118, z + .012), (.118, z + .06), (.085, z + .072)], 24, "foil") for z in (-.18, -.28, -.38, -.48)]; spin(lambda: poly([(.07, -.55), (.09, -.55), (.155, -.76), (.155, -.90), (.07, -.90)], -.013, .013, .004, m="gun"), 4, 45); lathe([(.05, -.93), (.095, -.91), (.095, -.84)], 20, "foil"); put("Ammo_Rifle", x, K=3, lay=True)
def a_sniper(x):                                                                         # 12.5cm: 바늘 탄자 + 벌어지는 받침 4쪽 + 큰 날개
    lathe([(0, 1.25), (.012, 1.14), (.05, .55), (.062, .1), (.062, -.95)], 20, "steel"); [shard([(.075, .46), (.135, .24), (.14, .12), (.105, .04), (.105, -.18), (.14, -.24), (.14, -.31), (.085, -.35)], 90 * k, 78, .05, 4, .006, "dark" if k % 2 else "gun") for k in range(4)]
    lathe([(.112, -.13), (.112, -.03)], 24, "foil"); [lathe([(.06, z), (.092, z + .01), (.092, z + .05), (.06, z + .06)], 20, "foil") for z in (-.44, -.53, -.62, -.71)]
    spin(lambda: poly([(.05, -.72), (.07, -.72), (.19, -1.02), (.19, -1.22), (.16, -1.22), (.13, -1.14), (.05, -1.14)], -.012, .012, .004, m="steel"), 4, 45); lathe([(.045, -1.20), (.075, -1.17), (.075, -.92)], 16, "gun"); put("Ammo_Sniper", x, K=2, lay=True)
def a_shell(x):                                                                          # 7.4cm: 앞이 열려 산탄이 보이는 통
    o = lathe([(.21, -.52), (.22, -.50), (.22, .70), (.205, .73)], 32, "paint"); cut(o, [cyl((0, 0, .52), (0, 0, 1), .185, 28)]); [pellet(.115 * math.cos(T * k / 6), .115 * math.sin(T * k / 6), .62, .062) for k in range(6)]; pellet(0, 0, .64, .062)
    lathe([(.17, -.76), (.255, -.74), (.255, -.68), (.225, -.66), (.232, -.40), (.225, -.38)], 32, "gun"); lathe([(.224, .30), (.232, .31), (.232, .37), (.224, .38)], 32, "foil"); lathe([(.224, .47), (.224, .52)], 32, "hazard"); spin(lambda: box((.222, 0, -.04), (.02, .035, .46), .006, m="dark"), 8); lathe([(.07, -.77), (.07, -.74)], 16, "foil"); put("Ammo_Shell", x, K=2, lay=True)
def glcase():
    lathe([(.24, -.88), (.345, -.86), (.345, -.79), (.30, -.77), (.31, -.74), (.31, -.10), (.29, -.07)], 36, "dark"); [lathe([(.305, z), (.322, z + .01), (.322, z + .06), (.305, z + .07)], 36, "foil") for z in (-.62, -.50)]; lathe([(.09, -.895), (.09, -.86)], 16, "foil"); lathe([(.30, -.12), (.335, -.09), (.335, -.02), (.30, .01)], 36, "gun")
def a_glhe(x):
    glcase(); lathe([(.29, 0), (.315, .03), (.315, .38), (.27, .56), (.16, .66), (.15, .66)], 36, "shell"); lathe([(.319, .14), (.319, .22)], 36, "hazard"); lathe([(.16, .64), (.16, .72), (.11, .76), (0, .77)], 24, "steel", .006); put("Ammo_GL_HE", x, K=1.5, lay=True)
def a_glfire(x):
    glcase(); lathe([(.22, 0), (.22, .40)], 28, "fuel"); lathe([(.255, 0), (.255, .42)], 32, "Glass"); spin(lambda: box((.275, 0, .21), (.055, .09, .46), .012, m="gun"), 4); lathe([(.30, .38), (.315, .41), (.315, .47), (.10, .86), (.05, .90), (0, .90)], 32, "orange"); lathe([(.30, -.01), (.315, 0), (.315, .06), (.28, .08)], 32, "gun"); put("Ammo_GL_Fire", x, K=1.5, lay=True)
def a_glgas(x):
    glcase(); o = lathe([(.28, 0), (.31, .02), (.31, .66), (.27, .71), (0, .71)], 36, "paint2"); C = holes((.20, .36, .52), 10, .05); cut(o, [cyl((0, 0, .05), (0, 0, .62), .25, 24)] + C)
    cyl((0, 0, .02), (0, 0, .66), .17, 20, m="rubber"); [lathe([(.195, z - .02), (.195, z + .02)], 20, "EmitGreen") for z in (.20, .36, .52)]; lathe([(.12, .70), (.12, .77), (.08, .79)], 6, "steel", .008); put("Ammo_GL_Gas", x, K=1.5, lay=True)
def a_glshock(x):
    glcase(); lathe([(.29, 0), (.31, .03), (.31, .16), (.22, .22)], 32, "shell"); cyl((0, 0, .2), (0, 0, .54), .11, 20, m="EmitCoil"); [lathe([(.1, z), (.18, z + .008), (.18, z + .045), (.1, z + .053)], 28, "foil" if k % 2 else "gun") for k, z in enumerate((.24, .32, .40, .48))]; lathe([(.12, .53), (.15, .55), (.15, .60), (.08, .64)], 8, "gun", .008)
    spin(lambda: (poly([(.22, .14), (.31, .12), (.315, .5), (.235, .68), (.20, .66), (.25, .46)], -.045, .045, .012, m="gun"), cyl((.225, 0, .65), (.16, 0, .92), .035, 10, 0, .006, m="steel")), 4); put("Ammo_GL_Shock", x, K=1.5, lay=True)
def a_rocket(x):                                                                         # 46cm
    lathe([(.37, .55), (.44, .62), (.455, .95), (.42, 1.35), (.30, 1.82), (.17, 2.10), (.15, 2.12)], 40, "shell"); lathe([(.15, 2.10), (.15, 2.20), (.09, 2.30), (0, 2.31)], 20, "steel"); lathe([(.461, .84), (.458, .97)], 40, "hazard"); [shard([(.475, .66), (.475, .80)], 90 * k + 45, 30, .05, 3, .01, "gun") for k in range(4)]
    lathe([(.33, -1.7), (.345, -1.68), (.345, .52), (.38, .56)], 36, "dark"); [shard([(.38, -.95), (.40, -.90), (.40, .30), (.375, .40)], 120 * k + 60, 104, .05, 6, .014, "paint") for k in range(3)]; spin(lambda: (box((.355, 0, -.28), (.03, .06, 1.1), .008, m="gun"), box((.372, 0, .22), (.012, .035, .14), .003, m="EmitCoil")), 3)
    [lathe([(.34, z), (.375, z + .015), (.375, z + .085), (.34, z + .10)], 36, "foil") for z in (-1.13, -1.27)]; lathe([(.34, .41), (.41, .44), (.41, .52), (.36, .55)], 36, "gun"); studs(.41, .48, 8, 0, .028)
    lathe([(.33, -1.36), (.41, -1.40), (.41, -1.78), (.36, -1.84), (.31, -1.84)], 36, "gun")
    spin(lambda: (poly([(.38, -1.32), (.46, -1.38), (.80, -1.86), (.80, -2.12), (.72, -2.16), (.40, -1.80)], -.03, .03, .012, m="shell"), poly([(.38, -1.40), (.50, -1.46), (.50, -1.74), (.38, -1.80)], -.065, .065, .014, m="gun")), 4, 45)
    o = lathe([(.20, -1.80), (.24, -1.98), (.31, -2.24), (.29, -2.26)], 32, "steel"); cut(o, [cyl((0, 0, -2.3), (0, 0, -1.86), .265, 24, 0, .12)]); put("Ammo_Rocket", x, lay=True)
def a_fuel(x):                                                                           # 31cm
    lathe([(.60, 0), (.68, .05), (.70, .12), (.70, .34), (.64, .40)], 40, "gun", .012); lathe([(.60, .3), (.60, 2.0), (.52, 2.22), (.34, 2.36), (.2, 2.38)], 40, "dark"); [shard([(.655, .42), (.67, .47), (.67, 1.78), (.655, 1.83)], 90 * k + 45, 74, .06, 6, .018, "paint") for k in range(4)]; [shard([(.655, 1.90), (.60, 2.12), (.42, 2.33)], 90 * k + 45, 80, .06, 6, .016, "orange") for k in range(4)]
    for k in range(4):                                                                   # 네 틈: 앞은 연료 눈금창, 나머지는 띠쇠
        i = len(sk.OBJ)
        if k == 3: box((.61, 0, 1.12), (.10, .19, 1.28), .02, m="gun"); box((.655, 0, .98), (.02, .09, .88), .004, m="fuel"); box((.668, 0, 1.12), (.012, .105, 1.14), .003, m="Glass"); [box((.672, 0, .64 + .2 * j), (.02, .13, .022), .003, m="gun") for j in range(6)]
        else: box((.61, 0, 1.12), (.09, .10, 1.42), .014, m="gun"); [cyl((.64, 0, z), (.67, 0, z), .032, 6, .004, m="steel") for z in (.55, 1.12, 1.69)]
        turn(i, 90 * k)
    lathe([(.24, 2.34), (.24, 2.44), (.17, 2.48), (.17, 2.62)], 24, "gun"); lathe([(.21, 2.58), (.21, 2.72)], 6, "steel", .014); lathe([(.13, 2.70), (.13, 2.86), (.09, 2.88), (.08, 2.80), (0, 2.80)], 20, "dark"); ring((0, 0, 2.80), Z, .132, .016, 24, "EmitAmber")
    for s in (-1, 1): hose([(s * .50, 0, 2.18), (s * .52, 0, 2.55), (s * .46, 0, 2.98), (s * .2, 0, 3.06), (0, 0, 3.06)], .05, "gun"); box((s * .50, 0, 2.24), (.16, .18, .14), .025, m="gun")
    cyl((-.22, 0, 3.06), (.22, 0, 3.06), .075, 14, .012, m="rubber"); [box((.70 * math.cos(q), .70 * math.sin(q), .22), (.03, .22, .12), .006, (0, 0, q), m="hazard") for q in (-T / 8, T * 3 / 8)]; put("Ammo_Fuel", x)
def a_cell(x):                                                                           # 19cm: 가운데 코일이 보이는 축전지
    box((0, 0, .09), (1.16, .84, .18), .04, m="gun"); box((0, 0, 1.44), (1.16, .84, .20), .045, m="gun"); box((0, 0, .78), (.94, .20, 1.3), .03, m="dark")
    for s in (-1, 1):
        prism([(-.40, .22), (.40, .22), (.44, .30), (.44, 1.22), (.40, 1.30), (-.40, 1.30), (-.44, 1.22), (-.44, .30)], *sorted((s * .40, s * .60)), "shell", .03); box((s * .605, 0, .78), (.03, .44, .62), .012, m="paint"); [cyl((s * .60, y, z), (s * .632, y, z), .034, 6, .004, m="steel") for y in (-.33, .33) for z in (.36, 1.16)]
        cyl((s * .34, 0, 1.52), (s * .34, 0, 1.60), .15, 20, .014, m="dark"); cyl((s * .34, 0, 1.58), (s * .34, 0, 1.70), .09, 18, .012, m="foil")
    for y in (-.22, .22): cyl((0, y, .2), (0, y, 1.34), .155, 20, m="EmitCoil"); [cyl((0, y, z - .042), (0, y, z + .042), .20, 20, .01, m="foil" if k % 4 == 1 else "gun") for k, z in enumerate(np.linspace(.27, 1.27, 9))]; box((0, y * 1.9, .78), (.86, .05, .13), .014, m="gun")
    [box((-.27 + .135 * k, -.425, 1.445), (.09, .02, .06), .004, m="EmitCoil" if k < 4 else "rubber") for k in range(5)]; hose([(0, -.34, 1.52), (0, -.36, 1.74), (0, -.22, 1.86), (0, .22, 1.86), (0, .36, 1.74), (0, .34, 1.52)], .042, "gun"); cyl((0, -.2, 1.86), (0, .2, 1.86), .062, 12, .01, m="rubber"); put("Ammo_Cell", x)
def a_boxl(x):                                                                           # 큰 상자
    prism(oct_(.98, .10, 1.72, .06, .12), -1.92, 1.92, "paint", .03); prism([(-1.02, 1.76), (1.02, 1.76), (1.02, 2.06), (.74, 2.28), (-.74, 2.28), (-1.02, 2.06)], -1.98, 1.98, "shell", .035); box((0, 0, 1.74), (3.8, 1.92, .10), .01, m="rubber")
    for s in (-1, 1):
        for q in (-1, 1): prism([(q * .74, 0), (q * 1.08, 0), (q * 1.08, 1.68), (q * .98, 1.68), (q * .98, .34), (q * .74, .12)], *sorted((s * 1.62, s * 2.02)), "gun", .025); [cyl((s * 1.82, q * 1.07, z), (s * 1.82, q * 1.105, z), .06, 6, .008, m="steel") for z in (.25, 1.45)]; box((s * 1.80, q * .97, 1.94), (.36, .20, .28), .04, m="gun")
        box((s * 1.95, 0, .95), (.08, 1.3, 1.0), .03, m="dark"); hose([(s * 1.98, -.42, 1.12), (s * 2.18, -.38, 1.10), (s * 2.18, .38, 1.10), (s * 1.98, .42, 1.12)], .05, "steel"); cyl((s * 2.17, -.28, 1.10), (s * 2.17, .28, 1.10), .075, 12, .012, m="rubber"); [box((s * 1.99, y, 1.12), (.10, .16, .22), .02, m="gun") for y in (-.42, .42)]
        box((s * .95, -1.04, 1.72), (.36, .12, .50), .025, m="gun"); box((s * .95, -1.12, 1.66), (.22, .06, .36), .018, m="steel"); box((s * .95, 1.0, 1.76), (.5, .14, .22), .03, m="gun")
    for q in (-1, 1): poly([(-1.42, .42), (-1.22, .24), (1.22, .24), (1.42, .42), (1.42, 1.22), (1.22, 1.38), (-1.22, 1.38), (-1.42, 1.22)], *sorted((q * .96, q * 1.03)), .02, m="paint2")
    for k in range(3): u = -.34 + .34 * k; cyl((u, -1.05, .48), (u, -1.05, .84), .085, 16, .008, m="dark"); cyl((u, -1.05, .58), (u, -1.05, .66), .092, 16, .006, m="foil"); cyl((u, -1.05, .84), (u, -1.05, 1.20), .08, 16, 0, .008, m="steel")   # 글자 대신 탄 모양 돋을새김
    [box((x_, 0, 2.27), (.16, 1.38, .06), .02, m="gun") for x_ in (-1.15, 1.15)]; box((0, 0, 2.27), (1.5, 1.0, .05), .02, m="paint"); box((1.12, -1.035, .82), (.10, .03, .5), .008, m="hazard"); box((0, -1.03, 1.96), (.34, .05, .07), .01, m="EmitCoil"); put("Ammo_BoxL", x)
def a_boxs(x):                                                                           # 손잡이 달린 한 손용 작은 상자
    poly([(-1.0, .06), (.86, .06), (1.0, .22), (1.0, .98), (.98, 1.02), (-1.0, 1.02)], -.52, .52, .025, m="shell"); poly([(-1.06, 1.05), (1.06, 1.05), (1.06, 1.17), (.80, 1.36), (-.94, 1.36), (-1.06, 1.24)], -.58, .58, .03, m="paint"); box((0, 0, 1.04), (1.92, 1.0, .07), .006, m="rubber")
    for s in (-1, 1):
        poly([(-.78, .22), (.66, .22), (.78, .34), (.78, .84), (-.78, .84)], *sorted((s * .51, s * .56)), .016, m="paint2"); box((-.2, s * .565, .53), (.62, .03, .40), .012, m="dark"); box((.45, s * .57, .53), (.08, .02, .4), .006, m="hazard")
        for k in range(3): u = -.39 + .19 * k; cyl((u, s * .575, .37), (u, s * .575, .53), .05, 12, .005, m="foil"); cyl((u, s * .575, .53), (u, s * .575, .70), .045, 12, 0, .006, m="steel")
        box((-.94, s * .5, .12), (.28, .16, .24), .025, m="gun"); box((.78, s * .5, .12), (.30, .16, .24), .025, m="gun"); box((s * .52, 0, 1.40), (.20, .36, .14), .03, m="gun")
    hose([(-.52, 0, 1.42), (-.50, 0, 1.68), (-.36, 0, 1.74), (.36, 0, 1.74), (.50, 0, 1.68), (.52, 0, 1.42)], .05, "steel"); cyl((-.3, 0, 1.74), (.3, 0, 1.74), .085, 14, .014, m="rubber"); box((1.05, 0, 1.02), (.10, .34, .40), .02, m="gun"); box((1.11, 0, .98), (.05, .20, .28), .014, m="steel"); box((-1.05, 0, 1.06), (.10, .7, .16), .03, m="gun"); put("Ammo_BoxS", x)

# ---------- 내보내기 ----------
UP = ("Ammo_Fuel", "Ammo_Cell", "Ammo_BoxL", "Ammo_BoxS")
def fam(n): return [n] + [k for k, q in PAR.items() if q == n]
def fin(name, out, size):
    """finish()로 굽고, 작은 탄을 제 크기로 줄이고 핀·다리를 부모에 붙여 다시 내보낸다."""
    finish(name, P, out, PIV, {}, size=size); B = {o.name: o for o in P}
    for n, k in KS.items():
        if k != 1: B[n].data.transform(Matrix.Scale(1 / k, 4))
    for n, a in ROT.items(): B[n].data.transform(Matrix.Rotation(-math.radians(a), 4, "Z")); B[n].rotation_mode = "XYZ"; B[n].rotation_euler = (0, 0, math.radians(a))
    at = {n: o.location.copy() for n, o in B.items()}
    for n, q in PAR.items(): B[n].parent = B[q]; B[n].matrix_parent_inverse.identity(); B[n].location = (at[n] - at[q]) / KS[q]
    bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}.blend"); sk.pick(P); bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
    for o in P:
        if o.parent: continue
        F = [B[n] for n in fam(o.name)]; v = np.array([f.matrix_world @ w.co for f in F for w in f.data.vertices]) * 100; print("G", o.name, "cm", (v.max(0) - v.min(0)).round(1), "삼각형", sum(len(p.vertices) - 2 for f in F for p in f.data.polygons))
def line(out, tag_, names, gap, tilt, yaw, res):
    """이름들을 실제 크기 비율로 나란히 놓고 한 장."""
    def pose(O):
        x = 0
        for n in names:
            o = O[n]; o.rotation_mode = "XYZ"; o.rotation_euler = (math.radians(tilt), 0, math.radians(yaw)); w = max(o.dimensions[:2]) if yaw else o.dimensions[0]; o.location = (x + w / 2, 0, 0 if n in UP else o.dimensions[2] / 2); x += w + gap
    preview(out, tag_, ("right",), pose, res, [m for n in names for m in fam(n)])

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; W = a[1].split(",") if len(a) > 1 else ["grenades", "ammo"]; SIZE = int(a[2]) if len(a) > 2 else 4096; LV = int(a[3]) if len(a) > 3 else 2
    for w in W:
        start(); P, PIV, PAR, ROT, KS = [], {}, {}, {}, {}; out = f"{OUT}/{w}"
        if w == "grenades":
            for k, f in enumerate((g_frag, g_he, g_fire, g_gas, g_smoke, g_shock, g_sticky, g_mine)): f(k * 2.4)
            N = [o.name for o in P if o.name.startswith("Gren_")]; [mid(n) for n in N]; rows = [N[:4], N[4:]]; opt = (.03, 14, -28, (1800, 760))
        else:
            for k, f in enumerate((a_pistol, a_rifle, a_sniper, a_shell, a_glhe, a_glfire, a_glgas, a_glshock, a_rocket, a_fuel, a_cell, a_boxl, a_boxs)): f(k * 5.0)
            N = [o.name for o in P]; [mid(n) for n in N if n not in UP]; rows = [N[:4], N[4:8], N[8:]]; opt = (.015, 18, 0, (1800, 620))
        fin(w, out, SIZE)
        if LV > 1:
            for n in N: preview(out, n, ("front",), None, (800, 700), fam(n)); preview(out, n + "_b", ("low" if w == "grenades" else "rear",), None, (800, 700), fam(n))
        if w == "grenades" and LV > 1:
            def fold(O, d=-FOLD):
                for k in range(3): O[f"Leg_Mine_{k}"].rotation_euler = (Matrix.Rotation(math.radians(120 * k), 3, "Z") @ Matrix.Rotation(math.radians(d), 3, "Y")).to_euler()
            preview(out, "Mine_fold", ("front",), fold, (800, 700), fam("Gren_Mine")); fold(bpy.data.objects, 0)
        if LV: [line(out, f"{w}_line{i}", r, *opt) for i, r in enumerate(rows)]
