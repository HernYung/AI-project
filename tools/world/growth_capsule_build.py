"""거주 모듈의 시술 캡슐(GrowthCapsule). 1 = 1m, 앞 = -Y(Unity +Z), 위 = +Z, 원점 = 바닥 한가운데. Unity x = -(여기 x)라서 왼쪽 경첩(-0.6)은 여기서 x = +0.6.
사용: gbf.sh growth_capsule_build.py 출력폴더 [보기: front,open,inside,person,parts,rear]   → 굽지 않은 색칠 시안. 거주 모듈 벽·바닥·침상(ship_kit)을 뒤에 세워 같은 재질로 비교한다.
움직이는 부품: Lid(세로축 경첩, 밖으로 105도)  Arm{L,R}_Yaw > _Upper > _Fore > _Tool, 실린더는 _RamA(Yaw에 핀) _RodA(Upper에 핀) _RamB(Upper) _RodB(Fore)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear_kit import *
import gear_kit as gk
from base_machines_build import loft, slab, bt, rect, ram, tube, _mesh
from machines2_build import lathe, xf
V = Vector; X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
sk.PAL.update(skin=((150, 112, 90), .6, 0, 0, .1), med=((158, 155, 142), .5, .02, .8, .85), med2=((132, 131, 120), .55, .02, .9, .9), pad=((46, 48, 45), .72, 0, 0, .45), strap=((92, 80, 54), .9, 0, 0, .6), fr=((66, 68, 60), .52, .08, 1, 1))
sk.EMIT.update(EmitMed=((196, 226, 255), 7))
HINGE = V((.6, -.5, 1.25))
_add0 = sk._add
_ps = sk.paint_shader
def _shader(m):
    """잔 부품이 많아 둥근 모서리의 폭을 줄인다."""
    u = _ps(m); next(n for n in m.node_tree.nodes if n.type == "BEVEL").inputs["Radius"].default_value = .006; return u
sk.paint_shader = _shader
def _add1(o, bevel=.012, seg=2):
    """잔 모따기는 한 단으로 줄이고, 깨진 점이 생기면 바로 알린다."""
    o = _add0(o, 0 if bevel < .0045 else bevel, 1 if bevel < .009 else seg)      # 5mm보다 잔 모따기는 굽는 노멀이 대신한다
    if any(v.co.x != v.co.x for v in o.data.vertices): import traceback; print("G 깨진 점", "".join(traceback.format_stack(limit=5)[:3])[-400:].replace(chr(10), " "))
    return o
sk._add = _add1

# ---------- 보조 ----------
def oc(x0, x1, z0, z1, b=.05, t=None):
    """아래·위 모따기가 다른 여덟모."""
    t = b if t is None else t; return [(x0 + b, z0), (x1 - b, z0), (x1, z0 + b), (x1, z1 - t), (x1 - t, z1), (x0 + t, z1), (x0, z1 - t), (x0, z0 + b)]
def F(y, pts, t, m, b=.008, **k): return slab((0, y, 0), X, Z, pts, t, m, b, **k)                       # 앞(-Y)을 보는 판, 점은 (x, z)
def B(y, pts, t, m, b=.008, **k): return slab((0, y, 0), -X, Z, [(-x, z) for x, z in pts], t, m, b, **k)  # 뒤(+Y)를 보는 판
def S(x, s, pts, t, m, b=.008, **k): return slab((x, 0, 0), Y * s, Z, [(y * s, z) for y, z in pts], t, m, b, **k)   # 옆(s = 바라보는 X 쪽), 점은 (y, z)
def frame(y, outer, inner, t, m, b=.012):
    o = F(y, outer, t, m, 0); i = F(y + .05, inner, t + .1, m, 0); cut(o, [i]); md = o.modifiers.new("b", "BEVEL"); md.width = b; md.segments = 2; md.limit_method = "ANGLE"; md.angle_limit = math.radians(35); bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="b"); return o
def riv(p, q, n, gap=.075, r=.008, m="steel"):
    """p에서 q까지 납작한 리벳 한 줄."""
    p, q, n = V(p), V(q), V(n); k = max(1, round((q - p).length / gap)); bm = bmesh.new(); u = (q - p).normalized(); v = n.cross(u)
    for i in range(k + 1):
        c = p.lerp(q, i / k); A = [[bm.verts.new(c + (u * math.cos(a) + v * math.sin(a)) * r * f + n * h) for a in (j * math.pi / 3 for j in range(6))] for f, h in ((1.15, -.001), (.8, r * .55))]; t = bm.verts.new(c + n * r * .75)
        for j in range(6): e = (j + 1) % 6; bm.faces.new((A[0][j], A[0][e], A[1][e], A[1][j])); bm.faces.new((A[1][j], A[1][e], t))
    return _mesh(bm, 0, m)
def spline(P, step=.012):
    """점들을 지나는 매끈한 길을 고른 간격으로."""
    P = [V(p) for p in P]; Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; o = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]): o += [.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (k / 24 for k in range(24))]
    o.append(P[-1]); L = [0]
    for a, b in zip(o, o[1:]): L.append(L[-1] + (b - a).length)
    n = max(2, round(L[-1] / step)); r = []; j = 0
    for k in range(n + 1):
        s = L[-1] * k / n
        while j < len(L) - 2 and L[j + 1] < s: j += 1
        r.append(o[j].lerp(o[j + 1], min(1, (s - L[j]) / max(1e-9, L[j + 1] - L[j]))))
    return r
def tubeway(P, rf, m, n=12, step=.012):
    """길을 따라 반지름 rf(k)로 두른 관."""
    C = spline(P, step); bm = bmesh.new(); T = [(C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized() for i in range(len(C))]; u = T[0].orthogonal().normalized(); R = []
    for i, c in enumerate(C):
        u = (u - T[i] * u.dot(T[i])).normalized(); v = T[i].cross(u); r = rf(i); R.append([bm.verts.new(c + (u * math.cos(a) + v * math.sin(a)) * r) for a in (2 * math.pi * j / n for j in range(n))])
    for A, D in zip(R, R[1:]):
        for j in range(n): e = (j + 1) % n; bm.faces.new((A[j], A[e], D[e], D[j]))
    bm.faces.new(R[0]); bm.faces.new(R[-1]); return _mesh(bm, 0, m)
def duct(P, r=.04, m="rubber"):
    """주름진 굵은 호스와 양 끝 조임쇠."""
    tubeway(P, lambda i: r * (1 if i % 2 else .84), m, 12, .015); C = spline(P); [collar(a, b, r) for a, b in ((C[0], C[4]), (C[-1], C[-5]))]
def collar(a, b, r): d = (b - a).normalized(); cyl(a - d * .012, a + d * .05, r * 1.18, 20, .005, m="gun"); cyl(a + d * .012, a + d * .026, r * 1.28, 20, .003, m="steel")
def wire(P, r=.009, m="rubber"): return tubeway(P, lambda i: r, m, 8, .025)
def clip(c, n, w, m="steel"): """배선을 누르는 띠."""; c, n = V(c), V(n); return box(c, (w if abs(n.x) < .5 else .03, w if abs(n.y) < .5 else .03, .022), .004, m=m)
def trace(c, u, v, pts, w=.0035, m="EmitCoil"):
    c, u, v = V(c), V(u), V(v)
    for a, b in zip(pts, pts[1:]): p, q = c + u * a[0] + v * a[1], c + u * b[0] + v * b[1]; d = (q - p).normalized(); slab((p + q) / 2, d, u.cross(v).cross(d), rect((q - p).length + w * .6, w, 0), .002, m, 0)
def pinj(c, w, r, m="gun"):
    """X축 관절: 굵은 핀과 양쪽 육각 머리."""
    c = V(c); cyl(c - X * w / 2, c + X * w / 2, r, 28, .005, m=m); [(cyl(c + X * s * w / 2, c + X * s * (w / 2 + .006), r * .74, 24, .002, m="steel"), cyl(c + X * s * (w / 2 + .005), c + X * s * (w / 2 + .013), r * .36, 6, .001, m="dark")) for s in (-1, 1)]
def link(x, a, b, ra, rb, t, m, wa=1, b_=.006):
    """YZ 평면의 팔 판: a와 b를 둥글게 감싼다. x는 가운데, t는 두께."""
    a, b = V((0, *a)), V((0, *b)); d = (b - a).normalized(); n = X.cross(d); P = []
    P += [a + (-d * math.sin(k) + n * math.cos(k)) * ra for k in (math.pi * j / 10 for j in range(11))]; P += [b + (d * math.sin(k) - n * math.cos(k)) * rb for k in (math.pi * j / 10 for j in range(11))]
    return slab((x, 0, 0), Y, Z, [(p.y, p.z) for p in P], t, m, b_, True)
def octq(P, ins): g = V((sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))); return [tuple(V(p) + (g - V(p)).normalized() * ins) for p in P]

# ---------- 몸통 ----------
def body():
    # 바닥판: 지게차 구멍, 모서리 쇠, 미끄럼막이 발판, 수평 잭
    b = loft([(.035, .72, .67, .10), (.065, .75, .70, .10), (.145, .75, .70, .10), (.165, .73, .68, .10)], "dark", .008); cut(b, [box((s * .32, 0, .085), (.24, 1.6, .062), 0) for s in (-1, 1)])
    for s in (-1, 1): frame_ = F(-.688, cham(s * .32 - .15, s * .32 + .15, .040, .130, .02), .012, "steel", .003); cut(frame_, [box((s * .32, -.7, .085), (.24, .2, .062), 0)])
    for sx in (-1, 1):
        for sy in (-1, 1): cyl((sx * .64, sy * .59, 0), (sx * .64, sy * .59, .03), .062, 24, .006, m="gun"); cyl((sx * .64, sy * .59, .02), (sx * .64, sy * .59, .19), .020, 16, m="steel"); cyl((sx * .64, sy * .59, .163), (sx * .64, sy * .59, .182), .034, 6, .003, m="steel")
    slab((0, 0, .160), X, Y, [(-.50, -.68), (.50, -.68), (.56, -.62), (.56, -.52), (-.56, -.52), (-.56, -.62)], .020, "dark", .004); [slab((-.44 + .08 * i + (.04 if j % 2 else 0), -.65 + .034 * j, .180), V((1, .9 if (i + j) % 2 else -.9, 0)), V((-.9 if (i + j) % 2 else .9, 1, 0)), rect(.044, .010, .003), .004, "steel", 0) for i in range(12) for j in range(4)]
    slab((0, 0, .160), X, Y, oc(-.57, .57, -.50, .47, .03), .022, "med2", .005); [slab((s * .15, .03, .182), X, Y, oc(-.085, .085, -.19, .19, .035), .014, "pad", .005) for s in (-1, 1)]; [box((s * .15, -.12 + .05 * k, .197), (.125, .016, .006), .002, m="rubber") for s in (-1, 1) for k in range(7)]
    lathe([(.0, .181), (.045, .181), (.045, .187), (.0, .187)], "steel", 20, .001, (0, -.33, 0)); [cyl((.026 * math.cos(a), -.33 + .026 * math.sin(a), .186), (.026 * math.cos(a), -.33 + .026 * math.sin(a), .1885), .006, 8, m="rubber") for a in (k * math.pi / 3 for k in range(6))]
    # 앞뒤 뼈대: 위 모서리를 친 문 모양 주물
    frame(-.36, oc(-.765, .765, .165, 2.36, .03, .20), oc(-.552, .552, .184, 2.225, .02, .12), .095, "fr", .012)
    frame(.70, oc(-.75, .75, .165, 2.36, .03, .20), oc(-.50, .50, .30, 2.10, .05, .12), .16, "dark", .012)
    for s in (-1, 1): F(-.455, [(s * .612, .24), (s * .735, .24), (s * .735, .66), (s * .70, .70), (s * .612, .70)][::s], .012, "paint2", .005); riv((s * .72, -.467, .27), (s * .72, -.467, .64), -Y); [bt((s * .632, -.467, z), -Y, .011) for z in (.28, .65)]
    riv((-.735, -.455, .76), (-.735, -.455, 2.12), -Y); riv((.735, -.455, .76), (.735, -.455, 2.12), -Y)
    for s in (-1, 1): riv((s * .745, -.38, .26), (s * .745 + s * .02, -.38, .26), X * s) if 0 else None
    # 옆 들보: 앞뒤 뼈대를 잇는 굵은 관과 비낀 버팀
    for s in (-1, 1):
        for z in (.36, 1.36, 2.13): box((s * .665, .09, z), (.10, .92, .075), .012, m="dark"); [bt((s * .716, y, z), X * s, .012) for y in (-.31, .49)]
        S(s * .60, s, oc(-.36, .56, .18, 2.26, .02), .012, "rubber", 0)                          # 속판(그늘)
    # 안벽: 때 탄 의료 판 석 장과 이음 고무
    for s in (-1, 1):
        S(s * .605, -s, oc(-.44, .47, .18, 2.23, .01), .03, "rubber", 0)
        for z0, z1 in ((.20, .74), (.755, 1.55), (1.565, 2.21)): S(s * .575, -s, oc(-.265, .435, z0, z1, .022), .022, "med", .006); [bt((s * .553, y, z), -X * s, .0075) for y in (-.235, .405) for z in (z0 + .035, z1 - .035)]
        S(s * .553, -s, oc(-.20, .10, .30, .62, .03), .007, "med2", .003); [box((s * .5455, -.05, .36 + .034 * k), (.006, .22, .012), 0, (0, s * .5, 0), m="rubber") for k in range(7)]
        S(s * .575, -s, oc(-.425, -.275, .70, 1.80, .03), .024, "med2", .005); cyl((s * .505, -.35, .84), (s * .505, -.35, 1.66), .014, 16, .003, m="steel"); [(cyl((s * .551, -.35, z), (s * .505, -.35, z), .012, 14, m="steel"), cyl((s * .551, -.35, z), (s * .543, -.35, z), .026, 20, .002, m="gun")) for z in (.90, 1.60)]; [bt((s * .551, -.35, z), -X * s, .009) for z in (.74, 1.76)]
    # 등판
    F(.47, oc(-.575, .575, .18, 2.23, .01), .015, "rubber", 0)
    for s in (-1, 1):
        for z0, z1 in ((.20, .90), (.915, 1.60), (1.615, 2.21)): F(.462, [(s * a, z) for a, z in oc(.236, .565, z0, z1, .022)][::s], .020, "med", .006); [bt((s * x, .442, z), -Y, .0075) for x in (.266, .535) for z in (z0 + .035, z1 - .035)]
        F(.442, [(s * a, z) for a, z in oc(.275, .515, .30, .62, .04)][::s], .006, "med2", .003); [box((s * .395, .435, .36 + .034 * k), (.18, .006, .012), 0, (.5, 0, 0), m="rubber") for k in range(7)]
        # 청백색 세로 등: 어두운 홈 틀, 빛, 마개
        G = lambda y, a0, a1, z0, z1, c, h, m, b: F(y, [(s * a, z) for a, z in oc(a0, a1, z0, z1, c)][::s], h, m, b)
        G(.462, .150, .230, .32, 2.12, .02, .030, "gun", .006); [G(.432, a - .004, a + .004, .39, 2.05, .001, .012, "steel", 0) for a in (.166, .214)]; [G(.432, .154, .226, z - .030, z + .030, .010, .015, "dark", .004) for z in (.385, 1.06, 1.36, 2.055)]
    # 등받침 기둥과 받침대: 톱니 레일 위에 덩어리마다 높이 조절쇠
    F(.460, oc(-.145, .145, .20, 2.21, .02), .018, "dark", .005); [box((s * .085, .432, 1.23), (.026, .024, 1.86), .005, m="steel") for s in (-1, 1)]; [box((0, .438, .36 + .05 * k), (.06, .012, .020), .003, m="dark") for k in range(35)]
    for z, w, h, c in ((1.90, .115, .11, .045), (1.53, .162, .150, .05), (1.19, .152, .115, .05), (.905, .162, .105, .05)):
        box((0, .420, z), (.20, .03, .10), .008, m="dark"); [cyl((s * .098, .420, z), (s * .135, .420, z), .021, 12, .004, m="steel") for s in (-1, 1)]
        slab((0, .407, z), X, Z, oc(-w, w, -h, h, c), .016, "dark", .005); n = 3 if w > .15 else 1; e = 2 * w / n
        for k in range(n): a = -w + e * k; pts = [(max(-w + .012, a + .004), -h + (c if k == 0 else .012)), (min(w - .012, a + e - .004), -h + (c if k == n - 1 else .012)), (min(w - .012, a + e - .004), h - (c if k == n - 1 else .012)), (max(-w + .012, a + .004), h - (c if k == 0 else .012))]; slab((0, .391, z), X, Z, pts, .034 - (.008 if k == 1 else 0), "pad", .014)
    for s in (-1, 1):                                                                        # 머리 옆받이
        slab((s * .132, .400, 1.90), V((-s * .35, -1, 0)) if s > 0 else V((-s * .35, -1, 0)), Z, oc(-.01, .050, -.07, .07, .020), .018, "pad", .006, True)
    # 열린 고정대: 어깨와 허리의 접이 집게, 손목 고리, 늘어진 띠
    for s in (-1, 1):
        for z, r in ((1.62, .085), (1.02, .080)):
            box((s * .285, .425, z), (.09, .04, .06), .008, m="dark"); cyl((s * .315, .405, z - .042), (s * .315, .405, z + .042), .017, 16, .003, m="steel"); C = [V((s * (.315 + r * 1.05 * math.sin(a)), .402 - r * .42 * (1 - math.cos(a)) * .75, z)) for a in (math.radians(12 * j) for j in range(12))]
            bm = bmesh.new(); R = []
            for i, c in enumerate(C): t = (C[min(i + 1, 11)] - C[max(i - 1, 0)]).normalized(); n = V((-t.y, t.x, 0)); R.append([bm.verts.new(c + n * a * .011 + Z * h) for a, h in ((-1, -.032), (1, -.032), (1, .032), (-1, .032))])
            for A_, D_ in zip(R, R[1:]): [bm.faces.new((A_[k], A_[(k + 1) % 4], D_[(k + 1) % 4], D_[k])) for k in range(4)]
            bm.faces.new(R[0]); bm.faces.new(R[-1]); _mesh(bm, .004, "gun"); box(C[-1], (.030, .034, .050), .006, m="orange")
        q = [(s * .262, .400, 1.00), (s * .272, .392, .95), (s * .275, .395, .86), (s * .270, .402, .76)]; C = spline(q, .02); bm = bmesh.new(); R = [[bm.verts.new(c + V((a * .021, d * .002, 0))) for a, d in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for c in C]; [bm.faces.new((A_[k], A_[(k + 1) % 4], D_[(k + 1) % 4], D_[k])) for A_, D_ in zip(R, R[1:]) for k in range(4)]; bm.faces.new(R[0]); bm.faces.new(R[-1]); _mesh(bm, 0, "strap"); box((s * .270, .402, .74), (.056, .012, .046), .004, m="steel"); box((s * .270, .398, .715), (.034, .008, .030), .003, m="dark")
    # 천장
    slab((0, 0, 2.225), X, -Y, oc(-.55, .55, -.44, .43, .02), .02, "med2", .005); slab((0, -.02, 2.205), X, -Y, oc(-.30, .30, -.22, .22, .08), .018, "med", .006); lathe([(.0, 2.187), (.105, 2.187), (.105, 2.170), (.085, 2.160), (.075, 2.176), (.0, 2.176)], "gun", 32, .002, (0, -.02, 0)); lathe([(0, 2.176), (.05, 2.176), (.035, 2.158), (0, 2.153)], "rubber", 24, 0, (0, -.02, 0)); [bt((x, y, 2.187), -Z, .008) for x in (-.24, .24) for y in (-.19, .15)]
    for s in (-1, 1): tubeway([(s * .13, .43, 2.20), (s * .15, .40, 2.12), (s * .10, .412, 2.02), (s * .105, .430, 1.93)], lambda i: .012, "rubber", 8, .02)

def hood():
    # 머리통: 앞이 기운 기계실. 양 끝은 더 두꺼운 볼
    P = [(-.435, 2.235), (-.450, 2.318), (-.545, 2.345), (-.545, 2.415), (-.44, 2.55), (-.36, 2.585), (.40, 2.585), (.62, 2.48), (.70, 2.36), (.70, 2.235)]
    prism(P, -.56, .56, "paint", .014)
    for s in (-1, 1): Q = [(y * .985 + .002, 2.235 + (z - 2.235) * .90) for y, z in P]; a, b = sorted((s * .565, s * .655)); prism(Q, a, b, "dark", .02); a, b = sorted((s * .655, s * .70)); prism([(y * .9, 2.235 + (z - 2.235) * .72) for y, z in P], a, b, "gun", .02); [bt((s * .70, y, z), X * s, .013) for y, z in ((-.38, 2.29), (.52, 2.29), (-.28, 2.44), (.30, 2.44))]
    # 앞얼굴: 기운 면에 방열 홈, 볼트 판, 색 띠
    u = V((0, .105, .15)).normalized(); c = V((0, -.4925, 2.475)); n = X.cross(u)
    slab(c + X * -.27 - n * .004, X, u, oc(-.20, .20, -.062, .062, .02), .014, "paint2", .005, bolts=.009, inset=.030); slab(c + X * .22 - n * .012, X, u, oc(-.25, .25, -.066, .066, .015), .016, "gun", .005); slab(c + X * .22 + n * .001, X, u, oc(-.225, .225, -.050, .050, .005), .005, "rubber", 0); [box(c + X * (-.0 + .037 * k) + n * .008, (.010, .020, .098), .002, (-.61, 0, .0), m="paint") for k in range(13)]
    F(-.545, oc(-.50, .50, 2.348, 2.412, .010), .010, "paint", .004); riv((-.47, -.555, 2.38), (-.20, -.555, 2.38), -Y, .054); riv((.20, -.555, 2.38), (.47, -.555, 2.38), -Y, .054); F(-.555, oc(-.13, .13, 2.360, 2.400, .008), .003, "hazard", .001)
    # 윗면: 들고리, 거르개 통, 호스 꼭지
    for sx in (-1, 1):
        for y in (-.30, .34): box((sx * .46, y, 2.592), (.11, .07, .02), .005, m="dark"); ring((sx * .46, y, 2.625), Y, .032, .010, 20, m="steel")
    T = V((-.12, .02, 0)); lathe([(0, 2.58), (.175, 2.58), (.175, 2.61), (.15, 2.625), (.15, 2.70), (.165, 2.71), (.165, 2.735), (.13, 2.76), (0, 2.765)], "gun", 36, .006, T); [box(T + V((math.cos(a) * .152, math.sin(a) * .152, 2.663)), (.012, .012, .066), .002, (0, 0, a), m="dark") for a in (k * math.pi / 14 for k in range(28))]; cyl(T + Z * 2.76, T + Z * 2.778, .03, 6, .003, m="steel")
    box((.27, .03, 2.63), (.24, .30, .10), .018, m="paint2"); [box((.27, -.123, 2.605 + .022 * k), (.18, .012, .008), 0, m="rubber") for k in range(3)]; [bt((.27 + a, .03 + d, 2.68), Z, .010) for a in (-.09, .09) for d in (-.12, .12)]

def belt(P, wide, w=.022, t=.004, m="strap"):
    """꺾이는 길을 따라 두른 띠. wide = 폭 방향."""
    C = [V(p) for p in P]; wide = V(wide); bm = bmesh.new(); R = []
    for i, c in enumerate(C): d = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); n = d.cross(wide).normalized(); R.append([bm.verts.new(c + wide * a * w + n * b * t) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for A, D in zip(R, R[1:]): [bm.faces.new((A[k], A[(k + 1) % 4], D[(k + 1) % 4], D[k])) for k in range(4)]
    bm.faces.new(R[0]); bm.faces.new(R[-1]); return _mesh(bm, 0, m)
def buckle(c, n, u):
    """톱니 조임쇠."""
    c, n, u = V(c), V(n), V(u); v = n.cross(u); slab(c, u, v, rect(.075, .058, .008), .010, "gun", .003); slab(c + n * .010 + u * .010, u, v, rect(.050, .040, .006), .014, "steel", .003); cyl(c + n * .018 - v * .032 - u * .022, c + n * .018 + v * .032 - u * .022, .009, 14, .002, m="dark")
def flank():
    """바깥 옆구리: 왼쪽(열린 쪽, 여기 -X)은 약제통과 펌프, 오른쪽(경첩 쪽)은 접속함과 배선."""
    s = -1
    for y, m in ((-.17, "med2"), (.02, "paint2")):
        c = V((s * .680, y, 0)); lathe([(0, .43), (.070, .43), (.076, .445), (.076, 1.12), (.062, 1.17), (.035, 1.195), (.035, 1.215), (0, 1.215)], m, 28, .004, c); lathe([(0, 1.21), (.026, 1.21), (.026, 1.265), (.040, 1.27), (.040, 1.29), (0, 1.29)], "steel", 16, .002, c); cyl(c + V((s * .0, 0, 1.24)), c + V((s * .055, 0, 1.24)), .013, 12, m="copper"); ring(c + Z * 1.295, Z, .030, .006, 16, m="orange")
        box(c + V((s * .0745, 0, .79)), (.006, .05, .16), .002, m="gun")
    box((s * .70, -.075, .415), (.17, .40, .035), .008, m="dark")
    for z in (.62, 1.00): belt([(-.60, -.262, z), (-.70, -.262, z), (-.744, -.225, z), (-.762, -.17, z), (-.762, .02, z), (-.744, .075, z), (-.70, .112, z), (-.60, .112, z)], Z, .022); buckle((-.764, -.075, z), X * -1, Y)
    # 펌프와 압력계
    c = V((s * .70, .30, .60)); cyl(c - Z * .19, c + Z * .13, .070, 28, .008, m="gun"); [cyl(c + Z * (.02 + .024 * k), c + Z * (.030 + .024 * k), .082, 28, .002, m="dark") for k in range(5)]; cyl(c + Z * .13, c + Z * .19, .045, 20, .006, m="steel"); box(c - Z * .20, (.17, .19, .06), .01, m="dark")
    g = V((s * .725, .175, .93)); cyl(g, g + X * s * .035, .055, 28, .004, m="steel"); cyl(g + X * s * .030, g + X * s * .037, .045, 28, m="med"); trace(g + X * s * .037, -Y, Z, [(0, 0), (.022, .024)], .005, "orange"); [trace(g + X * s * .037, -Y, Z, [(.034 * math.cos(a), .034 * math.sin(a)), (.041 * math.cos(a), .041 * math.sin(a))], .003, "rubber") for a in (math.radians(-30 + 30 * k) for k in range(9))]; wire([g - Z * .05, g - Z * .10, g + V((0, .02, -.17)), V((s * .725, .255, .70)), V((s * .72, .29, .69))], .010, "copper"); box(g + X * -s * .02, (.05, .03, .03), .005, m="dark")
    S(s * .69, s, oc(-.27, .46, 1.46, 2.05, .07), .040, "paint", .012, bolts=.013, inset=.055); S(s * .73, s, oc(-.17, .14, 1.55, 1.96, .04), .012, "paint2", .005); riv((s * .742, -.14, 1.575), (s * .742, .11, 1.575), X * s, .05); riv((s * .742, -.14, 1.935), (s * .742, .11, 1.935), X * s, .05); [box((s * .738, .29, 1.60 + .045 * k), (.016, .18, .016), .003, (0, s * .5, 0), m="gun") for k in range(8)]
    cyl((s * .742, -.10, 1.66), (s * .775, -.10, 1.66), .010, 10, m="steel"); cyl((s * .742, .07, 1.66), (s * .775, .07, 1.66), .010, 10, m="steel"); cyl((s * .775, -.112, 1.66), (s * .775, .082, 1.66), .012, 12, .002, m="steel")
    duct([(s * .70, .30, .79), (s * .705, .31, .88), (s * .715, .41, 1.02), (s * .735, .46, 1.22), (s * .745, .52, 1.55), (s * .74, .55, 1.95), (s * .72, .52, 2.18), (s * .66, .46, 2.30)], .040)
    for y, k in ((-.17, 0), (.02, 1)): wire([(s * .735, y, 1.24), (s * .755, y + .02, 1.29), (s * .74, y + .05, 1.36), (s * .665, y + .06, 1.42), (s * .655, y + .06, 1.48)], .010, "copper")
    s = 1
    S(s * .69, s, oc(-.27, .46, .46, 1.26, .08), .040, "paint", .012, bolts=.013, inset=.055); S(s * .73, s, oc(-.18, .20, .56, .90, .04), .010, "gun", .004); [box((s * .742, .01, .60 + .037 * k), (.018, .32, .014), .002, (0, s * -.5, 0), m="dark") for k in range(8)]; S(s * .73, s, oc(-.18, .36, .98, 1.17, .03), .014, "paint2", .005, bolts=.009, inset=.03)
    S(s * .69, s, oc(-.27, .18, 1.46, 2.05, .07), .040, "paint", .012, bolts=.013, inset=.055); box((s * .735, -.05, 1.75), (.07, .28, .36), .014, m="gun"); [cyl((s * .77, -.12 + .14 * a, 1.66 + .17 * b), (s * .785, -.12 + .14 * a, 1.66 + .17 * b), .036, 20, .004, m="steel") for a in (0, 1) for b in (0, 1)]
    for k, y in enumerate((.26, .33, .40, .47)): wire([(s * .70, y, 2.22), (s * .72, y + .01 * (k % 2), 2.0), (s * .715, y - .01, 1.7), (s * .72, y, 1.5), (s * .715, y + .005, 1.30), (s * (.735 + .012), y - .01 * k, 1.20)], .015 if k % 2 else .020, ("rubber", "copper", "rubber", "orange")[k])
    for z in (1.98, 1.56): box((s * .735, .365, z), (.016, .32, .035), .004, m="steel"); [bt((s * .743, y, z), X * s, .009) for y in (.22, .51)]
    # 뒤
    for z0, z1 in ((.36, 1.18), (1.22, 2.06)): B(.650, oc(-.40, .40, z0, z1, .06), .018, "paint2", .008, bolts=.013, inset=.05)
    B(.668, oc(-.28, .28, .55, .95, .03), .012, "gun", .005); [box((0, .682, .60 + .043 * k), (.50, .014, .016), .003, (.5, 0, 0), m="dark") for k in range(8)]
    for x in (-.45, .45):
        for d, m_, q in ((-.022, "rubber", .018), (.020, "copper", .013)): wire([(x + d, .655, 2.08), (x + d * .8, .662, 1.7), (x + d * 1.1, .655, 1.2), (x + d, .660, .7), (x + d, .655, .32)], q, m_)
        [box((x, .665, z), (.085, .034, .03), .004, m="steel") for z in (1.90, 1.20, .50)]

def lashing():
    for s in (-1, 1):
        box((s * .505, .335, 2.196), (.110, .110, .020), .006, m="gun"); cyl((s * .491, .335, 2.170), (s * .491, .335, 2.190), .046, 24, .005, m="dark")      # 시술 팔의 어깨 자리
        P = [(s * .30, .20, 2.592), (s * .555, .20, 2.592), (s * .640, .20, 2.545), (s * .712, .20, 2.43), (s * .732, .205, 2.26), (s * .756, .21, 2.05), (s * .756, .21, 1.46), (s * .752, .21, 1.30), (s * .756, .21, 1.1), (s * .756, .21, .50), (s * .755, .21, .22), (s * .748, .21, .15)]
        if s > 0: belt(P, Y, .024); buckle((.757, .21, 1.36), X, Z); box((.752, .21, .14), (.02, .07, .05), .005, m="steel")
        # 옆 들손잡이
        for y in (-.36, .40): pass
        box((s * .752, .0, .105), (.012, .22, .05), .004, m="gun"); hose([(s * .755, -.08, .105), (s * .785, -.07, .105), (s * .785, .07, .105), (s * .755, .08, .105)], .008, "steel")

def front_gear():
    """앞 왼쪽 기둥의 상태 화면과 조작부, 빗장 받이. 글자 없음."""
    c = V((-.672, 0, 0)); F(-.455, oc(-.752, -.592, .92, 1.80, .03), .030, "dark", .008); [bt((x, -.485, z), -Y, .010) for x in (-.735, -.609) for z in (.95, 1.77)]
    # 화면: 살짝 위를 보게 기운 틀
    u, v = X, V((0, math.sin(.16), math.cos(.16))); n = u.cross(v); p = V((-.690, -.520, 1.585)); box((-.69, -.495, 1.585), (.10, .05, .20), .01, m="gun"); slab(p - n * .012, u, v, oc(-.090, .090, -.155, .155, .022), .030, "shell", .008); slab(p + n * .018, u, v, oc(-.074, .074, -.136, .136, .012), .003, "rubber", 0); e = p + n * .0215
    beat = [(-.064, 0), (-.040, 0), (-.034, .008), (-.028, 0), (-.018, 0), (-.013, -.008), (-.006, .040), (.002, -.018), (.008, 0), (.020, 0), (.028, .010), (.036, 0), (.064, 0)]; trace(e + v * .082, u, v, beat, .0032)
    trace(e + v * .034, u, v, [(-.064 + .008 * k, .009 * math.sin(k * .95)) for k in range(17)], .0026)
    for k, h in enumerate((.062, .044, .070, .030, .052)): x = -.055 + .017 * k; slab(e + u * x - v * (.110 - h / 2), u, v, rect(.010, h, 0), .002, "EmitCoil", 0)
    q = e + u * .044 - v * .070; trace(q, u, v, [(.022 * math.cos(a), .022 * math.sin(a)) for a in (math.radians(90 - 15 * k) for k in range(18))], .005); trace(e - v * .008, u, v, [(-.064, 0), (.064, 0)], .0012); [slab(p + n * .018 + u * x + v * z, u, v, rect(.011, .011, .003), .004, "steel", 0) for x in (-.081, .081) for z in (-.140, .140)]
    # 둥근 돌림쇠, 덮개 달린 빨간 단추, 누름쇠
    for z, m in ((1.335, "steel"),): cyl((-.672, -.485, z), (-.672, -.497, z), .046, 28, .003, m="gun"); cyl((-.672, -.495, z), (-.672, -.524, z), .030, 20, .005, m=m); box((-.672, -.528, z), (.012, .012, .052), .003, (0, .6, 0), m="dark")
    for k, m in enumerate(("gun", "gun", "gun")): box((-.710 + .038 * k, -.489, 1.245), (.028, .014, .030), .005, m=m); box((-.710 + .038 * k, -.4965, 1.252), (.012, .003, .004), 0, m="EmitCoil" if k == 0 else "rubber")
    cyl((-.672, -.485, 1.125), (-.672, -.494, 1.125), .050, 28, .003, m="hazard"); cyl((-.672, -.492, 1.125), (-.672, -.518, 1.125), .031, 24, .008, m="orange")
    box((-.672, -.490, 1.005), (.085, .020, .080), .008, m="gun"); [cyl((-.672 + d, -.498, 1.005), (-.672 + d, -.512, 1.005), .013, 16, .003, m="steel") for d in (-.020, .020)]
    wire([(-.692, -.512, 1.005), (-.70, -.545, .97), (-.705, -.535, .86), (-.70, -.49, .78), (-.70, -.472, .70)], .010); wire([(-.652, -.512, 1.005), (-.648, -.538, .96), (-.655, -.525, .85), (-.665, -.488, .77), (-.67, -.472, .70)], .008, "copper")
    # 경첩 기둥 쪽
    for z in (.55, 1.25, 1.95): box((.672, -.468, z), (.125, .030, .17), .008, m="dark"); [bt((.70, -.483, z + d), -Y, .012) for d in (-.055, .055)]; box((.634, -.487, z), (.060, .034, .058), .006, m="dark"); cyl((.6, -.5, z - .029), (.6, -.5, z + .029), .030, 24, .003, m="gun"); cyl((.6, -.5, z - .10), (.6, -.5, z + .10), .012, 16, m="steel")
    F(-.455, oc(.655, .745, .80, 1.10, .015), .012, "paint2", .004); F(-.455, oc(.655, .745, 1.40, 1.80, .015), .012, "paint2", .004); [bt((.70, -.467, z), -Y, .010) for z in (.83, 1.07, 1.43, 1.77)]
    # 바닥에 붙들어 맨 조임띠: 앞 두 모서리
    for s in (-1, 1): box((s * .69, -.60, .175), (.05, .07, .02), .004, m="steel")

def lid():
    """닫힌 자세로 만든다. 문틀 1.2 x 2.1, 유리 1.0 x 1.7."""
    y = -.462; W0 = .572                                                                       # 문틀 뒷면은 y, 두께 .07
    frame(y, oc(-.6, W0, .205, 2.30, .05, .15), oc(-.485, .487, .545, 2.205, .06, .11), .070, "fr", .010); frame(y + .004, oc(-.57, .545, .235, 2.27, .05, .14), oc(-.498, .500, .532, 2.218, .06, .11), .012, "rubber", .003)
    frame(y - .070, oc(-.515, .517, .515, 2.235, .06, .115), oc(-.478, .480, .552, 2.198, .06, .108), .012, "gun", .004)
    slab((0, y - .030, 0), X, Z, oc(-.495, .497, .535, 2.215, .06, .11), .010, "Glass", 0)
    # 아래 갑판, 방열창, 띠
    F(y - .070, oc(-.50, .475, .245, .490, .035), .014, "paint2", .006, bolts=.012, inset=.045); F(y - .084, oc(-.13, .36, .300, .435, .02), .006, "gun", .003); [box((.115, y - .094, .323 + .023 * k), (.44, .014, .010), .002, (.5, 0, 0), m="dark") for k in range(5)]; F(y - .084, oc(-.40, -.20, .325, .410, .012), .003, "hazard", .001)
    for x in (-.560, .545): riv((x, y - .070, .62), (x, y - .070, 2.08), -Y, .0975, .009)
    riv((-.36, y - .070, 2.267), (.36, y - .070, 2.267), -Y, .09, .009)
    # 손잡이: 받침 둘과 굵은 봉, 빗장 막대
    for z in (1.02, 1.38): box((-.547, y - .088, z), (.052, .040, .050), .008, m="dark"); bt((-.547, y - .108, z), -Y, .010)
    cyl((-.547, y - .125, .985), (-.547, y - .125, 1.415), .016, 18, .004, m="steel"); cyl((-.547, y - .125, 1.06), (-.547, y - .125, 1.34), .021, 18, .005, m="rubber"); [box((-.547, y - .112, z), (.034, .032, .030), .006, m="dark") for z in (1.02, 1.38)]
    for z in (.62, 1.90): box((-.555, y - .080, z), (.075, .024, .070), .006, m="gun"); box((-.575, y - .090, z), (.030, .020, .030), .004, m="orange")
    # 경첩 짝
    for z in (.55, 1.25, 1.95):
        for d in (-.058, .058): cyl((.6, -.5, z + d - .027), (.6, -.5, z + d + .027), .030, 24, .003, m="steel"); box((.560, -.512, z + d), (.075, .036, .048), .005, m="gun")
        F(y - .070, oc(.470, .565, z - .085, z + .085, .014), .012, "gun", .004); [bt((.492, y - .082, z + d), -Y, .009) for d in (-.055, .055)]
    # 안쪽: 의료 판, 밀개 손잡이
    B(y, oc(-.48, .46, .245, .500, .035), .012, "med", .005, bolts=.008, inset=.04); [box((x, y + .022, .37), (.028, .030, .05), .006, m="dark") for x in (-.17, .15)]; cyl((-.19, y + .040, .37), (.17, y + .040, .37), .013, 16, .003, m="steel")

# ---------- 시술 팔 ----------
A_S, A_E, A_W = (.335, 2.045), (.175, 1.475), (-.125, 1.905)                                  # 어깨, 팔꿈치, 손목의 (y, z)
P1, Q1 = (.185, 2.115), (.180, 1.690)                                                          # 첫 실린더: 어깨 받침 앞쪽 → 위팔
_d = (V((*A_W, 0)) - V((*A_E, 0))).normalized(); T2 = (A_E[0] - _d.x * .095, A_E[1] - _d.y * .095); P2 = (.360, 1.830)   # 둘째 실린더: 위팔 뒤 → 아래팔 꼬리
def arm(s, side):
    """접힌 팔 하나. X 쪽 층: 벽 받침 .55, 위팔 두 판 .520/.462, 아래팔은 그 사이 .491, 실린더도 .491."""
    n = f"Arm{side}"; o = []; piv = {}; par = {}; x0 = .491; yz = lambda p, x=x0: V((s * x, *p))
    def done(k, p, q=None): o.append(part(f"{n}_{k}")); piv[f"{n}_{k}"] = tuple(p); par[f"{n}_{k}"] = f"{n}_{q}" if q else "Frame"
    # 벽에서 도는 어깨 받침
    link(s * .531, (.335, 2.045), (.180, 2.120), .038, .030, .012, "dark"); box((s * .528, .335, 2.10), (.016, .066, .10), .005, m="dark"); link(s * .448, (.335, 2.045), (.180, 2.120), .045, .026, .012, "gun"); pinj(yz(A_S), .084, .034); pinj(yz(P1), .084, .015); cyl(yz((.335, 2.10)), yz((.335, 2.185)), .036, 24, .005, m="gun"); done("Yaw", yz((.335, 2.15)))
    # 위팔: 두 판과 사이 채움쇠
    for x, m in ((.519, "gun"), (.463, "shell")): link(s * x, A_S, A_E, .050, .042, .012, m, b_=.004)
    a, b = V((0, *A_S)), V((0, *A_E)); d = (b - a).normalized(); nn = X.cross(d)
    link(s * .463, tuple((a + d * .16 - X * 0)[1:]), tuple((a + d * .44)[1:]), .030, .026, .020, "paint2", b_=.004); [bt(V((s * .453, *(a + d * k)[1:])), -X * s, .009) for k in (.165, .43)]
    m_ = a + d * .30; box((s * x0, m_.y, m_.z), (.044, .034, .10), .005, (math.atan2(-d.y, -d.z) * -1, 0, 0), m="dark")
    for p, r in ((Q1, .024), (P2, .024)): q = V((0, *p)); f = a + d * (q - a).dot(d); [link(s * x, tuple(f[1:]), p, .034, r, .010, "gun", b_=.003) for x in (.519, .463)]; pinj(yz(p), .058, .012)
    pinj(yz(A_E), .082, .032)
    tubeway([V((s * .447, *(a + d * .10 + nn * .012)[1:])), V((s * .440, *(a + d * .13 + nn * .018)[1:])), V((s * .441, *(a + d * .35 + nn * .022)[1:])), V((s * .440, *(a + d * .50 + nn * .012)[1:])), V((s * .447, *(a + d * .555)[1:]))], lambda i: .009, "rubber", 8, .02); done("Upper", yz(A_S), "Yaw")
    # 아래팔: 상자 단면이 손목으로 가늘어진다. 꼬리에 실린더가 물린다
    e, w = V((0, *A_E)), V((0, *A_W)); d = (w - e).normalized(); nn = X.cross(d); link(s * x0, T2, A_E, .024, .040, .030, "gun", b_=.004); link(s * x0, A_E, A_W, .040, .028, .034, "shell", b_=.007); pinj(yz(T2), .062, .012)
    link(s * .472, tuple((e + d * .12)[1:]), tuple((e + d * .34)[1:]), .021, .017, .010, "gun", b_=.003); [slab(V((s * .467, *(e + d * k)[1:])), d, nn * s, rect(.012, .030, .003), .003, "rubber", 0) for k in (.15, .18, .21, .24, .27, .30)]
    tubeway([V((s * x0, *(e + d * .09 + nn * .036)[1:])), V((s * x0, *(e + d * .14 + nn * .060)[1:])), V((s * x0, *(e + d * .30 + nn * .056)[1:])), V((s * x0, *(e + d * .42 + nn * .050)[1:])), V((s * x0, *(e + d * .47 + nn * .024)[1:]))], lambda i: .010, "rubber", 8, .02)
    ring(e + d * .22 + X * s * x0 + nn * .040, d, .022, .005, 16, m="steel"); pinj(yz(A_W), .064, .026); done("Fore", yz(A_E), "Upper")
    # 손목 머리: 아래로 접힌 도구
    c = yz(A_W); [link(s * x, A_W, (A_W[0], A_W[1] - .075), .027, .024, .008, "dark", b_=.003) for x in (.516, .466)]; cyl(c - Z * .060, c - Z * .125, .034, 28, .005, m="shell"); cyl(c - Z * .123, c - Z * .131, .031, 28, m="EmitCoil"); cyl(c - Z * .130, c - Z * .165, .035, 28, .004, m="gun")
    if side == "L":                                                                            # 주입기 세 대
        for k in range(3): a = 2 * math.pi * k / 3 + .5; q = c + V((math.cos(a), math.sin(a), 0)) * .018 - Z * .165; cyl(q, q - Z * .075, .0125, 16, .002, m="med"); cyl(q - Z * .018, q - Z * .060, .0129, 16, m=("EmitCoil", "copper", "med2")[k]); cyl(q - Z * .075, q - Z * .095, .006, 12, m="steel"); cyl(q - Z * .095, q - Z * .150, .0016, 8, m="steel")
    else:                                                                                      # 둥근 살핌 눈과 집게 둘
        cyl(c - Z * .165, c - Z * .200, .024, 24, .003, m="dark"); cyl(c - Z * .200, c - Z * .205, .017, 24, m="rubber"); cyl(c - Z * .2045, c - Z * .2065, .007, 16, m="EmitCoil")
        for t in (-1, 1): poly_ = [(t * .026, -.160), (t * .040, -.190), (t * .036, -.255), (t * .010, -.300), (t * .006, -.296), (t * .026, -.250), (t * .028, -.195), (t * .016, -.165)]; slab(c, Y, Z, poly_[::t], .010, "steel", .002, True)
    done("Tool", c, "Fore")
    for k, p, q, pa, pb, r in (("A", P1, Q1, "Yaw", "Upper", .0165), ("B", P2, T2, "Upper", "Fore", .0165)):
        a, b = yz(p), yz(q); d = (b - a).normalized(); l = (b - a).length; cyl(a, b - d * l * .40, r, 20, .003, m="gun"); cyl(b - d * l * .42, b - d * l * .37, r * 1.22, 20, .003, m="steel"); cyl(a + d * l * .12, a + d * l * .15, r * 1.12, 20, .002, m="steel"); cyl(a - X * .014, a + X * .014, .019, 18, .003, m="gun"); done("Ram" + k, a, pa)
        cyl(a + d * l * .30, b, r * .56, 16, m="steel"); cyl(b - X * .013, b + X * .013, .019, 18, .003, m="steel"); done("Rod" + k, b, pb)
    return o, piv, par

def strips():
    for s in (-1, 1): F(.432, [(s * a, z) for a, z in oc(.173, .207, .40, 2.04, .010)][::s], .005, "EmitMed", 0)

def capsule():
    start(); body(); hood(); flank(); lashing(); front_gear(); P = [part("Frame")]; lid(); P.append(part("Lid")); strips(); P.append(part("Strips")); piv = {"Lid": tuple(HINGE)}; par = {}
    for s, n in ((-1, "R"), (1, "L")): o, a, b = arm(s, n); P += o; piv.update(a); par.update(b)
    return P, piv, par

# ---------- 시술 동작 ----------
LEN = 5.2
AIM = dict(L=dict(yaw=34, wrist=(.43, 1.985), tilt=0), R=dict(yaw=24.5, wrist=(.61, 1.565), tilt=35))            # 왼팔은 어깨 위로, 오른팔은 팔뚝 앞으로. wrist = 어깨 축에서 앞으로 나간 거리와 높이, tilt = 도구가 안쪽으로 눕는 각
def ease(t, a, b): k = min(1, max(0, (t - a) / (b - a))); return k * k * k * (k * (6 * k - 15) + 10)
def solve(side, t):
    """그 순간의 (어깨 돌기, 위팔, 아래팔, 도구, 실린더 몸통 둘) 각(도)."""
    T = AIM[side]; lag = 0 if side == "L" else .18; g = lambda a, b, c, d: ease(t, a + lag, b + lag) - ease(t, c - (.18 - lag), d - (.18 - lag)); y, e = (g(.85, 2.25, 3.05, 4.45), g(.25, 1.70, 3.60, 4.85)) if side == "L" else (g(.25, 1.75, 3.55, 4.85), g(.75, 2.25, 3.05, 4.55)); lift = .05 * (ease(t, .3, 1.1) - ease(t, 1.7, 2.3) + ease(t, 3.0, 3.5) - ease(t, 4.0, 4.8)) if side == "L" else 0; push = .10 * 4 * e * (1 - e) if side == "R" else 0; dip = .012 * (ease(t, 2.35 + lag, 2.55 + lag) - ease(t, 2.85, 3.0))
    S0, E0, W0 = (V((0, *p)) for p in (A_S, A_E, A_W)); w0 = V((0, A_W[0], A_W[1])); w1 = V((0, A_S[0] - T["wrist"][0], T["wrist"][1] )); w = w0.lerp(w1, e) + Z * (lift - dip) - Y * push; L1, L2 = (E0 - S0).length, (W0 - E0).length; D = w - S0; l = D.length; c = (L1 * L1 + l * l - L2 * L2) / (2 * L1 * l); assert abs(c) <= 1, (side, t, c)
    ang = lambda v: math.atan2(v.z, v.y); el = S0 + V((0, math.cos(ang(D) + math.acos(c)), math.sin(ang(D) + math.acos(c)))) * L1; el2 = S0 + V((0, math.cos(ang(D) - math.acos(c)), math.sin(ang(D) - math.acos(c)))) * L1; el = el if el.z < el2.z else el2
    u = ang(el - S0) - ang(E0 - S0); f = ang(w - el) - ang(W0 - E0); rot = lambda p, o, a, o2: o2 + V((0, (p.y - o.y) * math.cos(a) - (p.z - o.z) * math.sin(a), (p.y - o.y) * math.sin(a) + (p.z - o.z) * math.cos(a)))
    q = lambda p: V((0, *p)); qA, pB, qB = rot(q(Q1), S0, u, S0), rot(q(P2), S0, u, S0), rot(q(T2), E0, f, el); out = []
    for a0, b0, a, b in ((q(P1), q(Q1), q(P1), qA), (q(P2), q(T2), pB, qB)): k = (b - a).length / (b0 - a0).length; assert .72 < k < 1.28, (side, round(t, 2), "실린더 길이", round(k, 2)); out.append(ang(b - a) - ang(b0 - a0))
    N = lambda a: math.degrees((a + math.pi) % (2 * math.pi) - math.pi); tilt = math.radians(-T["tilt"]) * e; return y * T["yaw"], N(u), N(f - u), N(-tilt - f), N(out[0]), N(out[0] - u), N(out[1] - u), N(out[1] - f)
def motion():
    tr = {}; n = 52
    for s, k in ((-1, "R"), (1, "L")):
        K = [(round(LEN * i / n, 3), solve(k, LEN * i / n)) for i in range(n + 1)]
        for j, (p, ax) in enumerate((("Yaw", 2), ("Upper", 0), ("Fore", 0), ("Tool", 0), ("RamA", 0), ("RodA", 0), ("RamB", 0), ("RodB", 0))):
            Q = [(t, tuple(round(v[j] * (-s if ax == 2 else 1), 3) if i == ax else 0 for i in range(3))) for t, v in K]; tr[f"Arm{k}_{p}"] = dict(rot=[Q[0]] + [b for a, b, c in zip(Q, Q[1:], Q[2:]) if a[1] != b[1] or b[1] != c[1]] + [Q[-1]], ease="linear")
    return {"Surgery": dict(length=LEN, loop=False, tracks=tr, events=[])}
LIGHT = [(0, 1), (1.6, 1), (2.6, 2.6), (3.2, 2.4), (4.4, 1), (LEN, 1)]                       # 안의 등 밝기 배율. 게임(GrowthCapsule)이 같은 값을 쓴다

# ---------- 부품을 제자리에, 가려진 면 지우기, 먼 거리용 ----------
def place(P, piv, par):
    """finish()처럼 원점을 축으로 옮기고 부모를 잇는다(굽지 않을 때)."""
    by = {o.name: o for o in P}; at = {o.name: V(piv.get(o.name, (0, 0, 0))) for o in P}
    for o in P: o.data.transform(Matrix.Translation(-at[o.name])); o.location = at[o.name]
    for o in P[1:]: q = by[par.get(o.name, "Frame")]; o.parent = q; o.matrix_parent_inverse.identity(); o.location = at[o.name] - at[q.name]
    bpy.context.view_layer.update(); return by
def cull(P, reach=.22):
    """어디서도 보이지 않는 면(끼워 넣은 끝, 판 뒷면)을 지운다. 움직이는 부품은 제 부품에만 가려진 것으로 친다."""
    from mathutils.bvhtree import BVHTree
    D = []; g = math.pi * (3 - math.sqrt(5))
    for i in range(40): z = 1 - (i + .5) / 40; q = math.sqrt(1 - z * z); D.append((q * math.cos(g * i), q * math.sin(g * i), z))
    for o in P:
        if o.name == "Strips": continue
        bm = bmesh.new(); bm.from_mesh(o.data); glass = {i for i, m in enumerate(o.data.materials) if m.name == "Glass"}; T = [f for f in bm.faces if f.material_index not in glass]; bv = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in T]); dead = []
        for f in bm.faces:
            n = f.normal; c = f.calc_center_median(); a = n.orthogonal().normalized(); b = n.cross(a); vis = False; vs = [v.co for v in f.verts]; pts = [c] + [c.lerp(v, .86) for v in vs[::max(1, len(vs) // 6)]]
            for p in pts:
                p = p + n * .0012
                for d in D:
                    if bv.ray_cast(p, a * d[0] + b * d[1] + n * d[2], reach)[0] is None: vis = True; break
                if vis: break
            if not vis: dead.append(f)
        k = len(bm.faces); bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(o.data); bm.free()
        if len(dead) > 50: print("G 가려진 면", o.name, len(dead), "/", k)
def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)
def lods(P):
    """먼 거리용: 잔 조각(볼트, 리벳)을 빼고 면을 합친다. {부품}_LOD1, {부품}_LOD2는 같은 부품의 자식이라 함께 움직인다."""
    out = []
    for lv, small, ratio in ((1, .034, .34), (2, .11, .20)):
        for o in P:
            if lv == 2 and o.name.startswith("Arm"): continue
            c = o.copy(); c.data = o.data.copy(); c.name = c.data.name = f"{o.name}_LOD{lv}"; bpy.context.collection.objects.link(c); c.parent = o; c.matrix_parent_inverse.identity(); c.matrix_basis = Matrix()
            if o.name != "Strips":
                bm = bmesh.new(); bm.from_mesh(c.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.00002); seen = set(); dead = []
                for v in bm.verts:
                    if v in seen: continue
                    st, isl = [v], []; seen.add(v)
                    while st:
                        x = st.pop(); isl.append(x)
                        for e in x.link_edges:
                            w = e.other_vert(x)
                            if w not in seen: seen.add(w); st.append(w)
                    q = np.array([x.co for x in isl]); s = small * (.35 if o.name.startswith("Arm") else 1)
                    if np.linalg.norm(np.ptp(q, axis=0)) < s: dead += isl
                lit = {i for i, m in enumerate(c.data.materials) if m.name.startswith("Emit")}; dead = [v for v in dead if v.is_valid and not any(f.material_index in lit for f in v.link_faces)]; bmesh.ops.delete(bm, geom=dead, context="VERTS"); eb = None
                if any(f.material_index in lit for f in bm.faces): eb = c.copy(); eb.data = c.data.copy(); bpy.context.collection.objects.link(eb); b2 = bm.copy(); bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.material_index not in lit], context="FACES"); b2.to_mesh(eb.data); b2.free(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in lit], context="FACES")   # 빛나는 선은 줄이지 않고 그대로 둔다
                bm.to_mesh(c.data); bm.free(); sk.pick(c); m = c.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d"); c.data.polygons.foreach_set("use_smooth", [True] * len(c.data.polygons)); c.data.set_sharp_from_angle(angle=math.radians(38))
                if eb: nm = c.name; sk.pick([c, eb]); bpy.context.view_layer.objects.active = c; bpy.ops.object.join(); c.name = nm
            out.append(c)
    return out

# ---------- 굽기 전 확인 ----------
def tree(o, keep=None):
    from mathutils.bvhtree import BVHTree
    M = o.matrix_world; v = [M @ w.co for w in o.data.vertices]; f = [tuple(p.vertices) for p in o.data.polygons]
    if keep: f = [p for p in f if keep(sum((v[i] for i in p), V((0, 0, 0))) / len(p))]
    return BVHTree.FromPolygons(v, f), v, f
def near(a, b):
    """a의 점에서 b까지 가장 가까운 거리."""
    best = (9, None)
    for p in a[1]:
        q = b[0].find_nearest(p, best[0])
        if q[0] is not None and q[3] < best[0]: best = (q[3], tuple(round(c, 2) for c in p))
    return round(best[0], 3), best[1]
def check(P, bodies):
    by = {o.name: o for o in P}; up = bpy.context.view_layer.update; lid_ = by["Lid"]; fr = tree(by["Frame"], lambda c: not ((c.x - .6) ** 2 + (c.y + .5) ** 2 < .075 ** 2)); kit = []
    for y in (-4.6, -2.2):
        for s in (-1, 1): o = sk.build("bunk"); o.matrix_world = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((s * 2.3, y + 5.2, 0)) @ Matrix.Rotation(math.radians(-90 * s), 4, "Z"); kit.append(o)
    up(); K = [tree(o) for o in kit]; hit = {}; far = 9
    for a in range(0, 106, 3):
        lid_.rotation_euler = (0, 0, math.radians(a)); up(); l = tree(lid_, lambda c: ((c.x - .6) ** 2 + (c.y + .5) ** 2 > .075 ** 2)); h = l[0].overlap(fr[0])
        if h: hit[a] = (len(h), tuple(round(c, 3) for c in sum((l[1][i] for i in l[2][h[0][0]]), V((0, 0, 0))) / len(l[2][h[0][0]])))
        for k in K: far = min(far, near((None, l[1][::7]), k)[0]); assert not l[0].overlap(k[0]), ("침상", a)
    print("G 문 여닫기 0~105도: 틀과 겹침", hit or "없음", "침상까지 가장 가까울 때", far, "m"); lid_.rotation_euler = (0, 0, 0); [bpy.data.objects.remove(o) for o in kit]; up()
    lt = tree(lid_); mo = motion()["Surgery"]["tracks"]; names = [n for n in by if n.startswith("Arm")]; rest = {n: by[n].matrix_basis.copy() for n in names}; import motion_kit as mk; from mathutils import Euler
    adj = {("Yaw", "Upper"), ("Upper", "Fore"), ("Fore", "Tool"), ("Yaw", "RamA"), ("Upper", "RodA"), ("RamA", "RodA"), ("Upper", "RamB"), ("Fore", "RodB"), ("RamB", "RodB"), ("Upper", "RamA"), ("Fore", "RamB"), ("Upper", "RodB")}; bad = {}; close = {b[0]: {} for b in bodies}
    fr = tree(by["Frame"], lambda c: not (c.z > 2.16 and abs(abs(c.x) - .5) < .07 and abs(c.y - .335) < .07))
    for i in range(53):
        t = LEN * i / 52
        for n in names: by[n].matrix_basis = rest[n] @ Euler([math.radians(v) for v in mk.value(mo[n]["rot"], t, "linear", (0, 0, 0))]).to_matrix().to_4x4()
        up(); T = {n: tree(by[n]) for n in names}
        for n in names:
            for lab, q in (("틀", fr), ("문", lt)):
                h = T[n][0].overlap(q[0])
                if h: bad.setdefault((n, lab), []).append((round(t, 1), len(h), tuple(round(c, 2) for c in sum((T[n][1][j] for j in T[n][2][h[0][0]]), V((0, 0, 0))) / len(T[n][2][h[0][0]]))))
            for m in names:
                if n >= m: continue
                a, b = n.split("_"), m.split("_")
                if a[0] == b[0] and ((a[1], b[1]) in adj or (b[1], a[1]) in adj): continue
                h = T[n][0].overlap(T[m][0])
                if h: bad.setdefault((n, m), []).append((round(t, 1), len(h)))
            for bn, bt_ in bodies:
                h = T[n][0].overlap(bt_[0]); d = (0, None) if h else near((None, T[n][1][::3]), bt_)
                if n not in close[bn] or d[0] < close[bn][n][0]: close[bn][n] = (d[0], round(t, 1), d[1])
    print("G 팔 겹침", {k: (len(v), v[0], v[-1]) for k, v in bad.items()} or "없음"); [print("G 팔과 몸", b, {k: v for k, v in sorted(c.items(), key=lambda x: x[1][0])[:9]}) for b, c in close.items()]
    for n in names: by[n].matrix_basis = rest[n]
    up()

# ---------- 굽지 않고 칠한 채 보기 ----------
def live(m):
    """paint_shader의 색·거칠기를 바로 비추는 재질."""
    use, tx = sk.paint_shader(m); nt = m.node_tree; N = nt.nodes; em = next(n for n in N if n.type == "EMISSION"); bs = next(n for n in N if n.type == "BSDF_PRINCIPLED"); K = nt.links.new
    use("color"); K(em.inputs[0].links[0].from_socket, bs.inputs["Base Color"]); use("orm"); sp = N.new("ShaderNodeSeparateColor"); K(em.inputs[0].links[0].from_socket, sp.inputs[0]); K(sp.outputs[1], bs.inputs["Roughness"]); K(sp.outputs[2], bs.inputs["Metallic"]); use("normal")
    bv = next(n for n in N if n.type == "BEVEL"); K(bv.outputs[0], next(n for n in N if n.type == "BUMP").inputs["Normal"]); bv.inputs["Radius"].default_value = .006
def mats():
    for m in bpy.data.materials:
        if m.name in sk.PAL: c = sk.PAL[m.name]; w = (1, 1) if m.name not in ('dark', 'gun', 'steel') else (.8, .8); sk.PAL[m.name] = (*c[:3], c[3] * w[0], c[4] * w[1]); live(m); sk.PAL[m.name] = c
        elif m.name in sk.EMIT: m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Base Color"].default_value = c; b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = sk.EMIT[m.name][1] * (1.0 if m.name == "EmitMed" else .6)
        elif m.name == "Glass":
            m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.10, .13, .13, 1); b.inputs["Roughness"].default_value = .06; n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 7; n.inputs["Detail"].default_value = 9; r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value = .45; r.inputs[2].default_value = .8; r.inputs[3].default_value = .035; r.inputs[4].default_value = .16; g = nt.nodes.new("ShaderNodeNewGeometry"); nt.links.new(g.outputs["Position"], n.inputs[0]); nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Alpha"])
def room():
    """비교용 거주 모듈: 벽, 바닥, 천장 등, 옆 침상."""
    L = []; R = lambda ax, d: Matrix.Rotation(math.radians(d), 4, ax); T = Matrix.Translation
    for fn, M in (("wall_plain", T((-1.5, .86, 0))), ("wall_pipe", T((1.5, .86, 0))), ("wall_tech", T((-1.5, -4.7, 0)) @ R("Z", 180)), ("wall_plain", T((1.5, -4.7, 0)) @ R("Z", 180)), ("floor", T((-1.5, -2.3, 0)) @ R("X", -90)), ("floor", T((1.5, -2.3, 0)) @ R("X", -90)), ("floor", T((-1.5, -5.5, 0)) @ R("X", -90)), ("floor", T((1.5, -5.5, 0)) @ R("X", -90)), ("bunk", T((1.98, .22, 0))), ("wall_plain", T((3.0, -.9, 0)) @ R("Z", -90)), ("wall_plain", T((-3.0, -.9, 0)) @ R("Z", 90)), ("wall_pipe", T((-3.0, -3.9, 0)) @ R("Z", 90)), ("wall_plain", T((3.0, -3.9, 0)) @ R("Z", -90)), ("ceiling", T((-1.5, -2.3, 3.2)) @ R("X", 90)), ("ceiling", T((1.5, -2.3, 3.2)) @ R("X", 90)), ("ceiling", T((-1.5, .9, 3.2)) @ R("X", 90)), ("ceiling", T((1.5, .9, 3.2)) @ R("X", 90))):
        o = sk.build(fn); o.matrix_world = M; o.name = "Room_" + fn; L.append(o)
    return L
def person(at, turn, name="suit_player"):
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../game/Assets/World/Characters", name); have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f"{d}/{name}.fbx"); new = [o for o in bpy.data.objects if o not in have]
    m = bpy.data.materials.new("Person"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .6
    def tex(k, s): t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{d}/{name}_{k}.jpg"); t.image.colorspace_settings.name = s; return t
    nt.links.new(tex("color", "sRGB").outputs[0], b.inputs["Base Color"]); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("normal", "Non-Color").outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    ms = [o for o in new if o.type == "MESH"]; print("G 사람", [(o.name, len(o.data.vertices)) for o in ms])
    for o in ms:
        for sl in o.material_slots: sl.material = m
    keep = [o for o in ms if not any(k in o.name for k in ("LOD1", "LOD2", "LOD3", "_L1", "_L2", "_L3"))]; [setattr(o, "hide_render", o not in keep) for o in ms]
    for o in new:
        if o.type == "ARMATURE":
            for bn in o.pose.bones:
                l = bn.name.lower()
                if ("upperarm" in l or "upper_arm" in l or l.endswith("arm") and "fore" not in l and "lower" not in l) : print("G 뼈", bn.name)
    bpy.context.view_layer.update(); v = np.array([o.matrix_world @ V(c) for o in keep for c in o.bound_box]); print("G 사람 크기", (v.max(0) - v.min(0)).round(2)); M = Matrix.Translation(V(at)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Translation(-V(((v[:, 0].max() + v[:, 0].min()) / 2, (v[:, 1].max() + v[:, 1].min()) / 2, v[:, 2].min())))
    e = bpy.data.objects.new("PersonAt", None); bpy.context.scene.collection.objects.link(e); e.matrix_world = M
    for o in new:
        if o.parent is None: o.parent = e; o.matrix_parent_inverse.identity()
    bpy.context.view_layer.update(); v = np.array([o.matrix_world @ V(c) for o in keep for c in o.bound_box]); print("G 사람 자리", v.min(0).round(2), v.max(0).round(2))
    return new

VIEW = dict(front=((-.10, -4.15, 1.55), (.04, 0, 1.36), 34, 0), open=((-1.95, -2.75, 1.72), (.06, -.10, 1.33), 29, 105), inside=((0, -.05, 1.90), (0, -3.0, 1.55), 16, 0), person=((-.95, -4.0, 1.60), (-.30, 0, 1.30), 31, 105), flank=((-2.75, -1.35, 1.7), (-.2, .02, 1.33), 26, 0), arms=((-.25, -1.55, 1.72), (.12, .3, 1.72), 32, 105), joint=((-.12, -.28, 1.72), (.50, .12, 1.78), 26, 105), rear=((-1.9, 3.2, 1.9), (0, 0, 1.35), 34, 0), sfront=((0, -2.05, 1.72), (0, 0, 1.58), 38, 105), sside=((-1.05, -1.95, 1.75), (.08, 0, 1.55), 36, 105), sinside=((0, -.05, 1.90), (0, -3.0, 1.55), 16, 0), hinge=((1.7, -2.9, 1.7), (0, 0, 1.35), 32, 40))
def shoot(out, views, res=(1000, 1000), samples=72):
    s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = samples; s.cycles.use_denoising = True; s.cycles.transparent_max_bounces = 12; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.view_settings.exposure = .75; w = bpy.data.worlds.new("w"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.018, .020, .022, 1); s.world = w
    for loc, to, e, z, col in (((-1.3, -1.7, 3.0), (-.1, -.3, 1.0), 70, .9, (1, .95, .87)), ((1.5, -2.2, 3.0), (.2, -.2, 1.2), 42, .9, (1, .95, .87)), ((-2.4, -.6, 2.4), (0, 0, 1.2), 16, .7, (.80, .90, 1)), ((0, -3.0, 1.2), (0, 0, 1.2), 10, 1.6, (1, .97, .93))):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = z; l.data.color = col; l.location = loc; l.rotation_euler = (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler(); l.visible_camera = False; s.collection.objects.link(l)
    if 'rear' in views: l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'AREA')); l.data.energy = 120; l.data.size = 2; l.location = (-1.5, 3.5, 3); l.rotation_euler = (V((0, 0, 1.2)) - l.location).to_track_quat('-Z', 'Y').to_euler(); s.collection.objects.link(l)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.clip_start = .01; s.render.resolution_x, s.render.resolution_y = res; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 92; P = [o for o in bpy.data.objects if o.get("person")]
    for n0 in views:                                                                          # sfront@2.7 = 시술 2.7초의 그 보기, 이름 끝 /lod1
        n, _, lod = n0.partition("/lod"); n, _, tm = n.partition("@"); [setattr(o, "hide_render", (o.name.partition("_LOD")[2] or "0") != (lod or "0")) for o in bpy.data.objects if o.name.split("_")[0] in ("Frame", "Lid", "Strips", "ArmL", "ArmR")]; posed(float(tm) if tm else None); p, t, f, a = VIEW[n]; bpy.data.objects["Lid"].rotation_euler = (0, 0, math.radians(a)); [setattr(o, "hide_render", o.get("hide0", False) or n not in ("person", "sfront", "sside")) for o in P]; [setattr(o, "hide_render", n == "rear") for o in bpy.data.objects if o.name.startswith("Room_")]; cam.data.lens = f; cam.location = p; cam.rotation_euler = (V(t) - V(p)).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{out}/capsule_{n0.replace("@", "_").replace("/", "_")}.jpg"; bpy.ops.render.render(write_still=True); print("G 그림", n)

def posed(t):
    """시술 동작의 한 순간. t가 None이면 접힌 자세."""
    import motion_kit as mk; from mathutils import Euler
    for n, tr in motion()["Surgery"]["tracks"].items(): bpy.data.objects[n].rotation_euler = [math.radians(v) for v in mk.value(tr["rot"], t or 0, "linear", (0, 0, 0))]
    k = 1 if t is None else mk.value([(a, (b, 0, 0)) for a, b in LIGHT], t, "smooth", (1, 1, 1)).x; m = bpy.data.materials.get("EmitMed"); m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = sk.EMIT["EmitMed"][1] * k
def dressed(at, turn, name):
    """확인용 몸. name = 캐릭터 폴더 이름. 옷 조각을 하나로 본 (이름, 나무)."""
    new = person(at, turn, name); dg = bpy.context.evaluated_depsgraph_get(); from mathutils.bvhtree import BVHTree; vs, fs = [], []
    for o in new:
        if o.type != "MESH" or o.hide_render: continue
        e = o.evaluated_get(dg); m = e.to_mesh(); k = len(vs); vs += [e.matrix_world @ v.co for v in m.vertices]; fs += [tuple(k + i for i in p.vertices) for p in m.polygons]; e.to_mesh_clear()
    return new, (name, (BVHTree.FromPolygons(vs, fs), vs, fs))
def bare(at):
    """옷을 벗은 사람의 대역(키 1.78m): 팔을 늘어뜨린 몸. 살 두께만 맞춘 덩어리."""
    at = V(at); k = len(sk.OBJ); q = lambda x, y, z: at + V((x, y, z))
    def limb(a, b, r0, r1): cyl(a, b, r0, 20, 0, r1, m="skin"); ball(a, r0, m="skin"); ball(b, r1, m="skin")
    ball(q(0, 0, 1.665), .1, (.80, 1.0, 1.18), m="skin"); limb(q(0, .02, 1.42), q(0, .005, 1.57), .062, .056); loft([(z, a, b, min(a, b) * .7) for z, a, b in ((.84, .165, .105), (.98, .160, .10), (1.12, .145, .095), (1.30, .170, .115), (1.42, .165, .09), (1.47, .09, .06))], "skin", .02); xf(len(sk.OBJ) - 1, Matrix.Translation(at))
    for s in (-1, 1): limb(q(s * .195, .01, 1.425), q(s * .235, .02, 1.14), .062, .044); limb(q(s * .235, .02, 1.14), q(s * .255, -.05, .90), .044, .030); ball(q(s * .255, -.065, .84), .05, (.5, .8, 1.3), m="skin"); limb(q(s * .095, 0, .86), q(s * .105, 0, .47), .085, .055); limb(q(s * .105, 0, .47), q(s * .11, .02, .08), .055, .040); ball(q(s * .115, -.05, .04), .07, (.62, 1.6, .56), m="skin")
    o = part("Bare"); return [o], ("bare", tree(o))
def suit(at):
    """새 강화복(Suit_Anim.fbx)을 가만히 선 자세로."""
    f = os.environ.get("CAPSULE_SUIT", "C:/Users/USER/AppData/Local/Temp/claude/s/441074826103/scratchpad/astro/suit/mid/ship/Suit_Anim.fbx"); have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f); new = [o for o in bpy.data.objects if o not in have]; acts = [a for a in bpy.data.actions]; print("G 강화복 동작", [a.name for a in acts][:30])
    if not any(o.type == "MESH" for o in new):
        have = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f.replace("_Anim", "")); more = [o for o in bpy.data.objects if o not in have]; src = next(o for o in new if o.type == "ARMATURE"); arm_ = next(o for o in more if o.type == "ARMATURE")
        for pb in arm_.pose.bones:
            if pb.name in src.pose.bones: c = pb.constraints.new("COPY_TRANSFORMS"); c.target = src; c.subtarget = pb.name
        new += more; who = src
    else: who = next(o for o in new if o.type == "ARMATURE")
    idle = [a for a in acts if a.name.endswith("|Idle")]; print("G 서기", [a.name for a in idle]); who.animation_data_create(); a = idle[0]; who.animation_data.action = a
    if hasattr(a, "slots") and len(a.slots): who.animation_data.action_slot = a.slots[0]
    bpy.context.scene.frame_set(int(a.frame_range[0]) + 1); bpy.context.view_layer.update(); from mathutils.bvhtree import BVHTree; dg = bpy.context.evaluated_depsgraph_get(); vs, fs = [], []
    for o in new:
        if o.type != "MESH" or any(k in o.name for k in ("LOD1", "LOD2")): o.hide_render = True; continue
        e = o.evaluated_get(dg); m = e.to_mesh(); k = len(vs); vs += [e.matrix_world @ v.co for v in m.vertices]; fs += [tuple(k + i for i in p.vertices) for p in m.polygons]; print("G 조각", o.name, len(vs) - k); e.to_mesh_clear()
    v = np.array(vs); lo, hi = v.min(0), v.max(0); print("G 강화복 선 크기", (hi - lo).round(3), lo.round(2), hi.round(2)); wide = (hi - lo)[0] >= (hi - lo)[1]; M = Matrix.Translation(V(at)) @ (Matrix() if wide else Matrix.Rotation(math.radians(-90), 4, "Z")); low = v[v[:, 2] < lo[2] + .12]; c = V((float((low[:, 0].max() + low[:, 0].min()) / 2), float((low[:, 1].max() + low[:, 1].min()) / 2), float(lo[2]))); vs = [M @ (p - c) for p in vs]
    [setattr(o, "hide_render", True) for o in new]; return new, ("suit", (BVHTree.FromPolygons(vs, fs), vs, fs))
def slices(b):
    """높이마다 몸의 좌우 끝(m)과 안벽 .553에서 남는 틈."""
    v = np.array(b[1]); o = []
    for z in np.arange(.3, 2.25, .15):
        q = v[(v[:, 2] >= z) & (v[:, 2] < z + .15)]
        if len(q): o.append((round(float(z), 2), round(.553 - float(np.abs(q[:, 0]).max()), 3), round(float(q[:, 0].min()), 3), round(float(q[:, 0].max()), 3), round(float(q[:, 1].min()), 3), round(float(q[:, 1].max()), 3)))
    return o
def report(P):
    tr = {o.name: tris(o) for o in P}; v = np.array([o.matrix_world @ w.co for o in P for w in o.data.vertices]); print("G 크기", (v.max(0) - v.min(0)).round(3), v.min(0).round(3), v.max(0).round(3), "삼각형", sum(tr.values()), tr)

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] + [None] * 4; out, mode, res = a[0], a[1] or "front,open", int(a[2] or 800); os.makedirs(out, exist_ok=True)
    if mode.startswith("baked:"):                                                            # 구운 파일을 방에 놓고 찍는다
        bpy.ops.wm.open_mainfile(filepath=f"{a[3]}/growth_capsule.blend"); room(); mats(); shoot(out, mode[6:].split(","), (res, res)); sys.exit(0)
    P, piv, par = capsule(); cull(P)
    if mode == "bake":                                                                       # gb.sh로만: 확정 굽기
        import gear_kit; [gear_kit.WEAR0.update({k: tuple(v * .8 for v in gear_kit.WEAR0[k])}) for k in ("dark", "gun", "steel")]; gear_kit.WEAR0.update({k: (v[3], v[4]) for k, v in sk.PAL.items() if k not in gear_kit.WEAR0}); finish("growth_capsule", P, out, pivots=piv, parent=par, apart={o.name: ((0, -3, 0) if o.name == "Lid" else (0, 0, 6) if o.name == "Strips" else (4 if "ArmL" in o.name else -4, 0, 0)) for o in P if o.name != "Frame"}, size=res, scale=1, wear=(1, 1), points=dict(Seat=(0, .05, .20), Hinge=tuple(HINGE)))
        import motion_kit as mk; mk.write(out, "growth_capsule", motion(), dict(light=LIGHT)); L = lods(P); [print("G 단계", k, sum(tris(o) for o in L if o.name.endswith(k))) for k in ("LOD1", "LOD2")]
        marks = [o for o in bpy.data.objects if o.type == "EMPTY"]; sk.pick(P + marks + L); bpy.ops.export_scene.fbx(filepath=f"{out}/growth_capsule.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/growth_capsule.blend"); print("G 끝 굽기"); sys.exit(0)
    by = place(P, piv, par); report(P); ps = {}; views = [v for v in mode.split(",") if v != "check"]
    who = (a[3] or "bare").split(",")
    if mode.startswith("check"):
        B_ = []
        for n in who: o, b = bare((0, .02, .20)) if n == "bare" else suit((0, .02, .20)) if n == "suit" else dressed((0, .02, .20), -90, n); B_.append(b); print("G 높이별", n, slices(b[1])); ps[n] = o; v = np.array(b[1][1]); print("G 몸", n, v.min(0).round(3), v.max(0).round(3)); lay = {k: tree(by[k]) for k in by}; h = {k: (len(z), [tuple(round(float(c), 2) for c in f(np.array([b[1][1][b[1][2][i][0]] for i, _ in z]), 0)) for f in (np.min, np.max)]) for k, q in lay.items() for z in [b[1][0].overlap(q[0])] if z}; print("G 몸과 캡슐 겹침(면 쌍)", n, h)
        check(P, [b for b in B_ if b[0] == "bare"] or B_[:1])
    if views:
        views = [w for v in views for w in ([f"sside@{i / 10:.1f}" for i in range(0, 53)] if v == "film" else [v])]
        room(); L = lods(P) if any("/lod" in v for v in views) else []
        if "person" in views and not ps: ps["p"] = person((-1.32, -.55, 0), -62)
        for o in sum(ps.values(), []): o["person"] = 1; o["hide0"] = o.hide_render
        mats(); shoot(out, views, (res, res))
