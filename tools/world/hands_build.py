"""1인칭 화면에 보이는 개척단 장갑복 양팔(arms_fp). 뼈대·무게·자세까지 만들어 내보낸다. 크레딧을 쓰지 않는다.
사용: blender -b --python hands_build.py -- 출력폴더 [텍스처 크기=4096, 0이면 굽지 않고 모양만]
출력: arms_fp.blend/.fbx/_color/_orm/_normal.png. 확인 그림은 hands_view.py가 그린다.
- 오른팔 하나를 '손 좌표'에서 만든다: 1 = 10cm, 손목 = 원점, 손가락 +X, 엄지 쪽 +Y, 손등 +Z. 왼팔은 거울상이고 같은 UV를 함께 쓴다(왼팔만 손목 표시창, 오른팔은 덮개).
- 모델 원점 = 눈. 앞 +X, 위 +Z, 오른쪽 -Y. 쉬는 자세(바인드) = 두 팔을 앞으로 곧게 뻗고 손바닥이 서로 마주 본다.
- 뼈의 +X 회전 = 굽히기(왼쪽·오른쪽 같은 부호). 손가락이 물건에 닿는 각도는 close_()가 물건 모양(거리 함수)으로 찾는다.
- 기준점(뼈의 자식인 빈 물체): P_Weapon_R(무기 원점이 올 자리), P_Grenade_R(수류탄 가운데), P_Support_L(무기의 P_HandL이 올 자리), P_Screen_L(손목 표시창)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
from gear_kit import _bake
import openvdb
from mathutils import Quaternion
from mathutils.bvhtree import BVHTree
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT = a_[0]; SIZE = int(a_[1]) if len(a_) > 1 else 4096; NAME = "arms_fp"; os.makedirs(OUT, exist_ok=True)
V = Vector; rad = math.radians; X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1)); I4 = Matrix()
def sm(a, b, x): t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

# ---------- 뼈대 치수 (손 좌표) ----------
ELBOW, SHOULDER = V((-2.8, 0, 0)), V((-5.8, 0, 0)); F4 = ("Index", "Middle", "Ring", "Pinky")
FING = {}                                                                              # 이름: (첫 마디 시작, 방향, 손톱 쪽, 마디 길이 3개, 굵기)
for n, p, dy, L, r in (("Index", (.98, .39, .0), .07, (.47, .29, .25), .130), ("Middle", (1.03, .125, .03), .015, (.50, .32, .25), .134), ("Ring", (.98, -.14, .01), -.04, (.46, .30, .25), .129), ("Pinky", (.88, -.385, -.04), -.10, (.37, .23, .23), .118)):
    FING[n] = (V(p), V((1, dy, 0)).normalized(), Z.copy(), L, r)
_d = V((.72, .60, -.34)).normalized(); _n = V((-.2, .85, .45)); _n = (_n - _d * _n.dot(_d)).normalized(); FING["Thumb"] = (V((.18, .24, -.10)), _d, _n, (.50, .38, .31), .142)
def cols(x, y, z): return Matrix((x, y, z)).transposed()
def frame(f, s):
    """마디 틀: x = 마디 방향, z = 손톱 쪽, 원점 = 뿌리에서 s만큼."""
    p, d, n, L, r = FING[f]; return Matrix.Translation(p + d * s) @ cols(d, n.cross(d), n).to_4x4()

# ---------- 조각 도구 ----------
def bind(w):
    """아직 무게가 없는 조각에 무게를 준다. w = 뼈 이름(단단히) 또는 함수(점 → {뼈: 무게})."""
    for o in sk.OBJ:
        if o.vertex_groups: continue
        if isinstance(w, str): o.vertex_groups.new(name=w).add(range(len(o.data.vertices)), 1, "REPLACE"); continue
        for v in o.data.vertices:
            for b, k in w(v.co).items():
                if k > .004: (o.vertex_groups.get(b) or o.vertex_groups.new(name=b)).add([v.index], k, "REPLACE")
def solid(P, F, m, b=0, seg=1):
    me = bpy.data.meshes.new("s"); me.from_pydata([tuple(p) for p in P], [], F); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("s", me); bpy.context.collection.objects.link(o)
    with mt(m): return sk._add(o, b, seg)
def slab(P, Q, nu, nv, m, b, seg=1):
    """안쪽 격자 P와 바깥 격자 Q(각 (nu+1)×(nv+1))를 닫힌 판으로."""
    k = (nu + 1) * (nv + 1); F = []
    def i(u, v): return u * (nv + 1) + v
    for u in range(nu):
        for v in range(nv): q = (i(u, v), i(u + 1, v), i(u + 1, v + 1), i(u, v + 1)); F += [q, tuple(k + x for x in q[::-1])]
    for u in range(nu): F += [(i(u, w), i(u + 1, w), k + i(u + 1, w), k + i(u, w)) for w in (0, nv)]
    for v in range(nv): F += [(i(w, v), i(w, v + 1), k + i(w, v + 1), k + i(w, v)) for w in (0, nu)]
    return solid(P + Q, F, m, b, seg)
def wrap(M, sec, x0, x1, us, t, m, nx=1, c=(0, 0), b=.008, inn=-.02, crown=0, seg=1):
    """둥근 몸을 감싸는 장갑판. sec(x, u, 띄움) = (y, z), us = 둘레 위치들, c = 앞뒤 모서리를 잘라 낸 길이, crown = 가운데가 더 두꺼운 정도, t = 두께(수 또는 x비율 함수)."""
    P, Q = [], []; n = len(us) - 1
    for i in range(nx + 1):
        for j, u in enumerate(us):
            e = 1 if j in (0, n) else 0; q = i / nx; x = (x0 + c[0] * e) * (1 - q) + (x1 - c[1] * e) * q; h = (t(q) if callable(t) else t) + crown * (1 - abs(2 * j / n - 1))
            for S_, o in ((P, inn), (Q, h)): S_.append(M @ V((x, *sec(x, u, o))))
    return slab(P, Q, nx, n, m, b, seg)
def dome(M, sec, prof, us, m, inn, crown, trim, b, seg=1):
    """앞뒤 두께가 변하는 덮개. prof = [(x, 두께)]."""
    P, Q = [], []; n = len(us) - 1; k = len(prof) - 1
    for i, (x, h) in enumerate(prof):
        for j, u in enumerate(us):
            e = trim if j in (0, n) else 0; x_ = x + (e if i == 0 else -e if i == k else 0)
            for S_, o in ((P, inn), (Q, h + crown * (1 - abs(2 * j / n - 1)))): S_.append(M @ V((x_, *sec(x, u, o))))
    return slab(P, Q, k, n, m, b, seg)
def tube(rings, m, na=16):
    """고리들 [(틀 행렬, ry, rz)]을 이은 부드러운 관. 단면은 살짝 네모난 타원."""
    P, F = [], []; e = .86
    for M, ry, rz in rings:
        for k in range(na): a = 2 * math.pi * k / na; s, c = math.sin(a), math.cos(a); P.append(M @ V((0, ry * math.copysign(abs(s) ** e, s), rz * math.copysign(abs(c) ** e, c))))
    for i in range(len(rings) - 1): F += [(i * na + k, i * na + (k + 1) % na, (i + 1) * na + (k + 1) % na, (i + 1) * na + k) for k in range(na)]
    return solid(P, F + [tuple(range(na)), tuple(range(len(P) - na, len(P)))], m)
def ang(a0, a1, n): return [rad(a0 + (a1 - a0) * k / n) for k in range(n + 1)]
def ell(ry, rz): return lambda x, u, o: ((ry + o) * math.sin(u), (rz + o) * math.cos(u))
def bolt_(p, n, r=.03):
    p, n = V(p), V(n).normalized(); cyl(p - n * .012, p + n * .016, r * 1.12, 9, 0, r * .85, m="steel"); cyl(p + n * .014, p + n * .019, r * .5, 6, m="rubber")

# ---------- 손 ----------
def seg_d(p, a, b): ab = b - a; t = min(1, max(0, (p - a).dot(ab) / ab.length_squared)); return (p - a - ab * t).length, t
def w_wrist(p): w = sm(-.24, .10, p.x); return {"Hand": w, "LowerArm": 1 - w}
def w_elbow(p): w = sm(-3.12, -2.48, p.x); return {"LowerArm": w, "UpperArm": 1 - w}
def w_palm(p):
    T0, Td = FING["Thumb"][:2]; dt, t = seg_d(p, T0, T0 + Td * .5); dh = min(seg_d(p, V((.0, .1 - .07 * k, 0)), FING[f][0])[0] for k, f in enumerate(F4)); w = sm(-.12, .12, dh - dt) * sm(-.05, .55, t); a = w_wrist(p)["LowerArm"] * (1 - w)
    return {"Thumb1": w, "Hand": 1 - w - a, "LowerArm": a}
def w_fing(f):
    p0, d, n, L, r = FING[f]; J = (0, L[0], L[0] + L[1]); k = .10
    def w(p):
        s = (p - p0).dot(d); a = [sm(j - k, j + k, s) for j in J]
        if f == "Thumb": a[0] = 1
        return {"Hand": 1 - a[0], f + "1": a[0] * (1 - a[1]), f + "2": a[1] * (1 - a[2]), f + "3": a[2]}
    return w
def palm():
    """손바닥 살: 뼈마다 굵은 관을 부드럽게 녹여 붙인 거리 함수 → 고른 사각형 그물."""
    h = .055; lo = np.array([-.30, -.75, -.60]); N = (37, 34, 22); G = np.stack(np.meshgrid(*[lo[k] + h * np.arange(N[k]) for k in range(3)], indexing="ij"), -1)
    def cap(a, b, ra, rb): a, b = np.array(a), np.array(b); ab = b - a; t = np.clip(((G - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(G - (a + ab * t[..., None]), axis=-1) - (ra + (rb - ra) * t)
    T0, Td = FING["Thumb"][:2]
    L = [cap((-.10, .10 - .07 * k, -.01), FING[f][0] - V((.02, 0, .01)), .165, .162) for k, f in enumerate(F4)]
    L += [cap(T0 - Td * .1, T0 + Td * .5, .185, .142), cap((.15, -.24, -.09), (.72, -.34, -.08), .15, .13), cap(T0 + Td * .25, (.80, .34, -.05), .12, .09), cap((-.15, 0, 0), (.0, 0, 0), .20, .20)]
    d = L[0]
    for q in L[1:]: k = .09; w = np.clip(.5 + .5 * (d - q) / k, 0, 1); d = d * (1 - w) + q * w - k * w * (1 - w)
    g = openvdb.FloatGrid(1.0); g.copyFromArray(d.astype(np.float32)); P, Q = g.convertToQuads(0.0); o = solid([lo + p * h for p in P], [tuple(int(x) for x in q) for q in Q], "fabric")
    m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 3; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="s"); return o
def finger(f):
    p0, d, n, L, r = FING[f]; th = f == "Thumb"; tot = sum(L); at = [0, L[0], L[0] + L[1]]; J = at[1:] if th else at; R = []
    def body(s): return r * (1.02 - .15 * max(0, s) / tot)
    S_ = [(L[0] - .16 if th else -.16, .90)]
    for j in J: S_ += [(j - .080, 1.0), (j - .045, .925), (j - .015, 1.01), (j + .015, 1.01), (j + .045, .925), (j + .080, 1.0)]      # 관절마다 고무 주름
    for a, b in zip(J, J[1:] + [tot]): S_.append(((a + b) / 2, 1.0))
    e = tot - r * .75; S_ += [(e, 1.0), (e + r * .35, .93), (e + r * .62, .74), (e + r * .80, .45)]
    for s, q in sorted(S_): R.append((frame(f, s), body(s) * q, body(s) * q * .96))
    tube(R, "fabric", 12); bind(w_fing(f))
    for k in range(3):                                                                   # 마디마다 장갑판과 손가락 안쪽 패드
        l = L[k]; x0, x1 = .10 if k == 0 else .075, l - (.085 if k == 0 else .06 if k == 1 else .0); rr = body(at[k] + l / 2); sec = ell(rr, rr * .96); M = frame(f, at[k])
        if th and k == 0: continue
        if k == 0 or th:
            wrap(M, sec, x0 - .015, x1, ang(-74, 74, 6), lambda q: .040 - .012 * q, "shell" if k == 0 else "gun", 2, (.03, .06 if k == 0 else .03), .008, crown=.014)
            wrap(M, sec, x0 + .03, x0 + (x1 - x0) * .80, ang(-36, 36, 2), .070, "paint" if k == 0 else "dark", 1, (.02, .045 if k == 0 else .02), .008, inn=.02, crown=.008)
        elif k == 1: wrap(M, sec, x0, x1, ang(-70, 70, 6), lambda q: .046 - .012 * q, "gun", 1, (.022, .022), .007, crown=.016)
        else:                                                                            # 끝마디: 손톱 쪽을 덮고 끝에서 숙이는 골무
            P, Q = [], []
            for i, (x, q) in enumerate(((x0, 1.0), (l * .55, 1.0), (l * .78, .95), (l * .95, .80))):
                for j, u in enumerate(ang(-62, 62, 6)):
                    ed = (.02 if i == 0 else -.02 if i == 3 else 0) if j in (0, 6) else 0
                    for A, o in ((P, -.02), (Q, .036 + .012 * (1 - abs(j / 3 - 1)))): A.append(M @ V((x + ed + (o * .4 if i == 3 else 0), (rr * q + o) * math.sin(u), (rr * q + o) * math.cos(u) - rr * (1 - q) * .35)))
            slab(P, Q, 3, 6, "gun", .006)
        wrap(M, sec, .10 if k or th else .14, x1 - (.10 if k == 2 else 0), ang(118, 242, 4), .016, "rubber", 1, (.03, .03), .006); bind(f"{f}{k + 1}")
def knuckles():
    for f in F4: r = FING[f][4]; dome(frame(f, 0), lambda x, u, o: ((r + .012 + o) * math.sin(u), (r + .035 + o) * math.cos(u)), [(-.24, .055), (-.10, .072), (.0, .068), (.075, .030)], ang(-68, 68, 6), "shell", .005, .018, .05, .012)
    bind("Hand")
def dsec(x, u, o): R = .80; return (R + o) * math.sin(u), (R + o) * math.cos(u) - R + .185            # 손등의 완만한 둥근 면
def backplate():
    wrap(I4, dsec, .06, .80, [rad(k) for k in (-37, -26, -9, 9, 26, 36)], lambda q: .070 + .02 * q, "paint", 2, (.20, .07), .016, inn=-.06, crown=.02, seg=2)
    wrap(I4, dsec, .17, .66, [rad(k) for k in (-19, -10, 10, 19)], .150, "shell", 1, (.10, .10), .014, inn=.05, seg=2)
    box((.415, 0, .352), (.26, .13, .03), .01, m="rubber"); box((.415, 0, .366), (.20, .030, .012), .003, m="EmitCoil")          # 손등 표시등
    for x, u in ((.27, 28), (.70, 29), (.27, -28), (.70, -29)): u = rad(u); bolt_((x, *dsec(x, u, .085)), (0, math.sin(u), math.cos(u)), .030)
    for s in (-1, 1): box((.05, s * .20, .245), (.16, .11, .07), .015, m="gun")
    wrap(I4, lambda x, u, o: ((.485 + o) * math.sin(u), (.19 + o) * math.cos(u) - .05), .14, .74, ang(-128, -66, 3), .045, "gun", 1, (.07, .07), .012, inn=-.05); bind("Hand")
    r = .150; M = frame("Thumb", 0); s = ell(r + .03, r + .015); wrap(M, s, .10, .44, ang(-85, 72, 6), lambda q: .058 - .015 * q, "shell", 2, (.07, .06), .012, crown=.016, seg=2); wrap(M, s, .15, .36, ang(-30, 26, 2), .098, "paint", 1, (.03, .04), .010, inn=.03); bind("Thumb1")
def pads(o):
    """손바닥 고무 패드: 네 귀퉁이를 준 판을 손바닥 면에 눌러 붙인다."""
    bv = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    for C in (((.62, .47), (.92, .50), (.96, .05), (.66, .05)), ((.64, .0), (.95, .0), (.80, -.47), (.52, -.44)), ((.06, -.08), (.56, -.10), (.46, -.42), (.10, -.36))):
        P, Q = [], []; q = [V((*c, 0)) for c in C]; m = (q[0] + q[1] + q[2] + q[3]) / 4
        for i in range(4):
            for j in range(4):
                u, v = i / 3, j / 3; p = (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v; p = m + (p - m) * (1 - .10 * (abs(2 * u - 1) * abs(2 * v - 1)) ** 2); hit, n, *_ = bv.ray_cast(V((p.x, p.y, -1)), Z)
                if hit is None: hit, n = V((p.x, p.y, -.12)), -Z
                P.append(hit - n * .012); Q.append(hit + n * .022)
        slab(P, Q, 3, 3, "rubber", .010)
    bind(w_palm)

# ---------- 팔 ----------
ST = [(-2.52, .58, .55, .21), (-2.25, .66, .62, .24), (-1.45, .65, .60, .23), (-.80, .54, .48, .18), (-.44, .47, .40, .15)]      # 토시 단면: x, 반폭 y, 반높이 z, 모따기
def octo(x, u, o):
    """토시의 팔각 단면. u = 둘레(0~8): 0~1 엄지쪽 위 모따기, 1~2 엄지 쪽, 3~4 손바닥 쪽, 5~6 새끼 쪽, 7~8 손등 쪽."""
    k = 0
    while k < len(ST) - 2 and x > ST[k + 1][0]: k += 1
    a, b = ST[k], ST[k + 1]; t = (x - a[0]) / (b[0] - a[0]); y, z, c = (a[i] + (b[i] - a[i]) * t for i in (1, 2, 3)); y += o; z += o; c += o * .586
    C = [(y - c, z), (y, z - c), (y, -z + c), (y - c, -z), (-y + c, -z), (-y, -z + c), (-y, z - c), (-y + c, z)]; i = math.floor(u); f = u - i; p, q = C[i % 8], C[(i + 1) % 8]; return p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
def on(x, u, o):
    """토시 면 위의 점과 바깥 방향."""
    p = octo(x, u, o); i = math.floor(u); a, b = octo(x, i, o), octo(x, i + .999, o); t = V((0, b[0] - a[0], b[1] - a[1])).normalized(); n = V((0, -t.z, t.y)); n = n if n.dot(V((0, *p))) > 0 else -n; return V((x, *p)), n
def face_rot(n): return cols(X, n.cross(X), n)
def facet_box(x, u, o, s, m, b=.01):
    """토시 면에 붙은 상자. s = (길이, 폭, 높이)."""
    p, n = on(x, u, o); return box(tuple(p + n * s[2] / 2), s, b, tuple(face_rot(n).to_euler()), m=m)
def ringp(x0, x1, t, m, b=.012): return solid([V((x, *octo(x, u, t))) for x in (x0, x1) for u in range(8)], [tuple(range(8)), tuple(range(8, 16))] + [(k, (k + 1) % 8, 8 + (k + 1) % 8, 8 + k) for k in range(8)], m, b, 2)
def shell_(x0, x1, us, t, m, c, b=.018, inn=-.03):
    """토시 판. 단면이 꺾이는 자리마다 줄을 넣는다."""
    L = [x0] + [s[0] for s in ST if x0 < s[0] < x1] + [x1]; P, Q = [], []; n = len(us) - 1; e = len(L) - 1
    for i, x in enumerate(L):
        for j, u in enumerate(us):
            x_ = x + ((c[0] if i == 0 else -c[1] if i == e else 0) if j in (0, n) else 0)
            for S_, o in ((P, inn), (Q, t)): S_.append(V((x_, *octo(x_, u, o))))
    return slab(P, Q, e, n, m, b, 2)
def forearm():
    P = [V((s[0], *octo(s[0], u, 0))) for s in ST for u in range(8)]; n = len(ST)
    solid(P, [tuple(range(8)), tuple(range(len(P) - 8, len(P)))] + [(i * 8 + k, i * 8 + (k + 1) % 8, (i + 1) * 8 + (k + 1) % 8, (i + 1) * 8 + k) for i in range(n - 1) for k in range(8)], "dark", .012)
    shell_(-2.38, -.66, [5.45, 6, 7, 8, 9, 9.30], .085, "paint", (.12, .06)); shell_(-2.38, -.98, [1.72, 2, 3, 4, 4.70], .075, "paint", (.12, .20)); shell_(-.92, -.56, [2.15, 3, 4, 4.70], .06, "shell", (.05, .08), .014)
    C = shell_(-2.12, -1.02, [6.62, 7, 8, 8.42], .165, "shell", (.20, .26), .020, .03); cut(C, [facet_box(x, 7.5, .135, (.055, .42, .10), "dark", 0) for x in (-1.52, -1.41, -1.30, -1.19)])      # 손등 쪽 덧판과 방열 홈
    ringp(-2.52, -2.22, .125, "shell", .03); ringp(-2.60, -2.50, .055, "rubber", .02); ringp(-.60, -.50, .055, "gun"); ringp(-.505, -.36, .085, "gun", .022); ringp(-.38, -.31, .03, "rubber")
    shell_(-2.05, -.92, [5.12, 5.88], .155, "gun", (.10, .10), .02, .04); [facet_box(x, 5.5, .150, (.16, .46, .03), "rubber", .012) for x in (-1.85, -1.61, -1.37, -1.13)]           # 새끼 쪽 받침 보강대
    # 엄지 쪽(플레이어가 내려다보는 면): 갈라진 틈으로 기계와 빛이 보인다
    [cyl(on(-2.2, u, .02)[0], on(-1.0, u, .02)[0], .032, 10, m=mm) for u, mm in ((1.40, "rubber"), (1.61, "copper"))]; facet_box(-1.60, 1.505, .015, (.62, .035, .03), "EmitCoil", .004)
    for x in (-2.02, -1.60, -1.18): facet_box(x, 1.51, .0, (.10, .26, .115), "gun", .014)
    shell_(-1.98, -1.30, [2.30, 3, 3.62], .125, "shell", (.12, .12), .018, .03); facet_box(-1.10, 3.45, .075, (.20, .035, .008), "hazard", 0)
    for x, u, o in ((-2.0, 6.2, .085), (-.95, 6.35, .085), (-.92, 8.80, .085), (-2.05, 8.75, .085), (-2.08, 4.42, .075), (-1.18, 4.35, .075), (-1.1, 2.35, .075), (-2.12, 2.12, .075)): bolt_(*on(x, u, o), .040)
    for k in range(8): bolt_(*on(-2.37, k + .5, .125), .034); bolt_(*on(-.43, k + .5, .085), .022)
    bind("LowerArm")
def display(screen):
    """손목 위(엄지 쪽) 표시창 또는 막음판. 왼팔·오른팔만 다르다."""
    x, u = -.80, 1.5
    if screen:
        facet_box(x, u, .02, (.46, .50, .13), "gun", .025); facet_box(x - .01, u, .145, (.34, .36, .012), "rubber", .006); p, n = on(x - .01, u, .158); R = face_rot(n); t = R.col[1]
        for k, w in enumerate((.20, .13, .24, .09)): q = p + t * (.10 - .062 * k) + X * (-.13 + w / 2); box(tuple(q), (w, .024, .006), 0, tuple(R.to_euler()), m="EmitCoil")
        [facet_box(x + .205, u + s, .145, (.03, .06, .014), "steel", .004) for s in (-.14, .0, .14)]
    else:
        facet_box(x, u, .02, (.46, .46, .10), "shell", .03); facet_box(x, u, .115, (.26, .22, .022), "gun", .01); [bolt_(*on(x + sx * .17, u + s * .26, .12), .024) for sx in (-1, 1) for s in (-1, 1)]
    bind("LowerArm")
def hose_(pts, r):
    """면 수를 아낀 호스."""
    L = [V(p) for p in pts]; R = []
    for i, p in enumerate(L): d = (L[min(i + 1, len(L) - 1)] - L[max(i - 1, 0)]).normalized(); y = Z.cross(d).normalized(); R.append((Matrix.Translation(p) @ cols(d, y, d.cross(y)).to_4x4(), r, r))
    tube(R, "rubber", 8)
def soft():
    def T(x): return Matrix.Translation((x, 0, 0))
    R = [(T(-.42), .34, .30), (T(-.33), .36, .31)]
    for k, x in enumerate(np.arange(-.30, .115, .032)): q = 1.0 if k % 2 else .91; g = sm(-.3, .1, x); R.append((T(x), (.365 - .02 * g) * q, (.31 - .055 * g) * q))
    tube(R, "rubber", 18); bind(w_wrist)
    R = [(T(-4.45), .50, .50), (T(-3.6), .50, .50), (T(-3.25), .48, .48)]
    for k, x in enumerate(np.arange(-3.16, -2.40, .063)): q = 1.0 if k % 2 else .92; R.append((T(x), .475 * q, .475 * q))
    tube(R + [(T(-2.3), .45, .45)], "fabric", 20); bind(w_elbow)
    for y in (.13, -.14): hose_([(-.54, y * 1.3, .36), (-.42, y * 1.3, .43), (-.28, y * 1.25, .44), (-.15, y * 1.2, .39), (-.05, y * 1.35, .31), (.08, y * 1.5, .25)], .030)
    bind(w_wrist)
def upper():
    s = ell(.52, .52); wrap(I4, s, -4.55, -3.36, ang(60, 290, 8), .075, "paint", 1, (.0, .22), .02, seg=2); wrap(I4, s, -4.35, -3.62, ang(220, 300, 3), .150, "shell", 1, (.0, .16), .02, inn=.03, seg=2); wrap(I4, s, -4.0, -3.80, ang(-70, 60, 6), .05, "gun", 1, (0, 0), .012); bind("UpperArm")
    dome(I4, ell(.49, .49), [(-3.10, .06), (-2.92, .15), (-2.70, .15), (-2.56, .09)], ang(205, 335, 6), "shell", .035, .05, .06, .02, 2); bolt_((-2.80, -.68, 0), -Y, .07); bind("LowerArm")      # 팔꿈치 덮개(굽힐 때 바깥쪽)

start(); o = palm(); bind(w_palm); pads(o); [finger(f) for f in FING]; knuckles(); backplate(); soft(); forearm(); upper(); ARM = part("Arm_R")
display(True); SCR = part("Screen_L"); display(False); CAP = part("Cover_R")
S = bpy.context.scene; S["gear_scale"] = .1; S["gear_wear"] = (.45, .3)
def plain(mats):
    """굽지 않을 때 쓰는 단색 재질."""
    for m in mats:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        if m.name in sk.PAL: b.inputs["Base Color"].default_value = (*sk.lin(sk.PAL[m.name][0]), 1); b.inputs["Roughness"].default_value = sk.PAL[m.name][1]
        elif m.name in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = 5
if SIZE: CAP.location = (0, 0, 8); bpy.context.view_layer.update(); _bake([ARM, SCR, CAP], NAME, OUT, SIZE); CAP.location = (0, 0, 0)
else: plain(bpy.data.materials)

# ---------- 뼈대 ----------
SH = V((-.03, -.20, -.25)); REST = cols(X, Z, -Y)                                          # 오른팔 쉬는 자세: 손 좌표의 엄지 쪽이 위, 손등이 바깥(-Y)
MR = Matrix.Translation(SH) @ REST.to_4x4() @ Matrix.Scale(.1, 4) @ Matrix.Translation(-SHOULDER); FLIP = Matrix.Diagonal((1, -1, 1, 1)); FL3 = FLIP.to_3x3()
adata = bpy.data.armatures.new("Arms"); RIG = bpy.data.objects.new("Arms", adata); S.collection.objects.link(RIG); sk.pick(RIG); bpy.ops.object.mode_set(mode="EDIT")
CH = [("UpperArm", None, SHOULDER, ELBOW, Z), ("LowerArm", "UpperArm", ELBOW, V((0, 0, 0)), Z), ("Hand", "LowerArm", V((0, 0, 0)), V((.95, 0, 0)), Z)]
for f, (p, d, n, L, r) in FING.items():
    s = 0
    for k in range(3): CH.append((f"{f}{k + 1}", f"{f}{k}" if k else "Hand", p + d * s, p + d * (s + L[k]), n)); s += L[k]
for sd, M in (("_R", MR), ("_L", FLIP @ MR)):
    for n, pa, h, t, up in CH:
        b = adata.edit_bones.new(n + sd); b.head, b.tail = M @ h, M @ t; b.align_roll(-(M.to_3x3() @ up)); b.use_deform = True
        if pa: b.parent = adata.edit_bones[pa + sd]; b.use_connect = n[-1] in "23" or n in ("LowerArm", "Hand")
bpy.ops.object.mode_set(mode="OBJECT"); BR = {b.name: b.matrix_local.copy() for b in adata.bones}
def arm(name, sd, M, src):
    L = []
    for s in src:
        o = s.copy(); o.data = s.data.copy(); S.collection.objects.link(o); o.data.transform(M); L.append(o)
        if sd == "_L": o.data.flip_normals()
        for g in o.vertex_groups: g.name += sd
    sk.pick(L); bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = name; return o
MESH = [arm("Mesh_R", "_R", MR, (ARM, CAP)), arm("Mesh_L", "_L", FLIP @ MR, (ARM, SCR))]
for o in (ARM, SCR, CAP): bpy.data.objects.remove(o)
for o in MESH:
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = RIG; o.parent = RIG; sk.pick(o); bpy.ops.object.vertex_group_limit_total(limit=4); bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bad = [v.index for v in o.data.vertices if not 1 <= len([g for g in v.groups if g.weight > 0]) <= 4 or abs(sum(g.weight for g in v.groups) - 1) > .01]; print("G", o.name, "삼각형", sum(len(p.vertices) - 2 for p in o.data.polygons), "무게가 틀린 정점", len(bad), {m.name: sum(len(p.vertices) - 2 for p in o.data.polygons if p.material_index == i) for i, m in enumerate(o.data.materials)})

# ---------- 자세 ----------
def seg_fk(f, c, s):
    """손 좌표에서 손가락 마디들의 (시작, 끝)."""
    p, d, n, L, r = FING[f]; q = Quaternion(-n, s); out = []; A = 0
    for k in range(3): A += c[k]; e = p + (q @ (Quaternion(n.cross(d), A) @ d)) * L[k]; out.append((p.copy(), e)); p = e
    return out
def close_(f, sdf, s=0, mx=(80, 100, 65), eps=.012):
    """손가락을 뿌리부터 감아 물건 겉면에 닿으면 멈춘다. 각도(도)를 돌려준다."""
    r = FING[f][4] * .93 + .012; c = [0, 0, 0]
    def hit(k): a, b = seg_fk(f, [rad(x) for x in c], rad(s))[k]; return min(sdf(a.lerp(b, t)) for t in (.35, .55, .75, .9)) - r < -eps
    for k in range(3):
        while c[k] < mx[k] and not hit(k): c[k] += 1.5
    return tuple(c)
def rbox(p, c, h, r): q = p - V(c); q = V((abs(q.x) - h[0] + r, abs(q.y) - h[1] + r, abs(q.z) - h[2] + r)); return V((max(q.x, 0), max(q.y, 0), max(q.z, 0))).length + min(0, max(q)) - r
# 손 좌표 ↔ 무기 좌표(원점 = 손잡이 윗면 가운데). 손잡이는 뒤로 15도 누웠으므로 손가락은 15도 아래를 본다
Gc = V((.99, .42, -.345)); tilt = math.atan(.27); wx = V((math.cos(tilt), math.sin(tilt), 0)); wz = V((-math.sin(tilt), math.cos(tilt), 0)); W2H = Matrix.Translation(Gc) @ cols(wx, wz.cross(wx), wz).to_4x4(); H2W = W2H.inverted(); LEAN = Matrix.Rotation(tilt, 4, "Y").inverted()
def GRIP(p): return rbox(LEAN @ (H2W @ p), (0, 0, -.55), (.26, .165, .60), .06)
SUC = V((.74, .06, -.50)); SUD = V((.45, .89, 0)).normalized(); SC = V((.80, .10, -.50))
def SUP(p): return seg_d(p, SUC - SUD * 1.5, SUC + SUD * 1.5)[0] - .30                     # 앞 받침: 지름 6cm 덮개가 손바닥을 비스듬히 지난다
def GREN(p): return (p - SC).length - .32
def grips(sdf, **k): return {f: (close_(f, sdf, **k), 0) for f in F4}
# 엄지는 마디마다 (방향, 손톱 쪽)을 손 좌표로 준다
FP = dict(Open={"Index": ((8, 14, 8), 3), "Middle": ((10, 16, 10), 0), "Ring": ((13, 18, 10), -2), "Pinky": ((15, 20, 12), -5), "Thumb": None},                      # 손가락: 굽힘 3개, 벌리기
          Fist={"Index": ((80, 98, 55), 3), "Middle": ((82, 98, 55), 1), "Ring": ((84, 98, 55), -2), "Pinky": ((84, 98, 55), -5), "Thumb": [((.55, .28, -.79), (0, .8, -.3)), ((.75, -.15, -.55), (.2, .5, -.8)), ((.55, -.8, -.05), (.1, 0, -1))]},
          GripPistol={**grips(GRIP), "Index": ((14, 38, 22), 2), "Thumb": [((.66, .22, -.72), (-.3, .9, 0)), ((.80, -.02, -.58), (0, .85, -.35)), ((.99, -.08, .08), (0, .8, -.6))]}, GripRifleR={**grips(GRIP), "Index": ((12, 30, 18), 3), "Thumb": [((.66, .22, -.72), (-.3, .9, 0)), ((.80, -.02, -.58), (0, .85, -.35)), ((.99, -.08, .08), (0, .8, -.6))]},
          GripRifleL={**grips(SUP, mx=(75, 80, 50)), "Thumb": [((.25, .50, -.83), (-.8, .6, 0)), ((.50, .2, -.84), (-.7, .5, -.4)), ((.92, .1, -.3), (-.3, .3, -.9))]}, HoldGrenade={**grips(GREN, mx=(70, 80, 55)), "Thumb": [((.50, .45, -.74), (-.3, .8, .1)), ((.72, 0, -.69), (0, .85, -.5)), ((.80, -.45, -.40), (.1, .6, -.8))]})
for k, v in FP.items(): print("G 손가락", k, v)
def basis(x, z): x = V(x).normalized(); z = V(z); z = (z - x * z.dot(x)).normalized(); return cols(x, z.cross(x), z)      # 손 틀: x = 손가락 쪽, z = 손등 쪽
def limb(F, at, fd):
    """손목 자리와 아래팔 방향 fd에서 팔을 거꾸로 푼다. 위팔은 어깨 쪽을 향하고, 남는 거리만큼 어깨 뼈의 위치를 옮긴다(화면 밖). 비틀림은 아래팔이 다 진다."""
    fd = V(fd).normalized(); el = at - fd * .28; ud = (el - (SH + V((-.10, -.03, -.05)))).normalized(); u = V((.1, .3, 1))
    def fr(e): y = (u - e * u.dot(e)).normalized(); return cols(e, y, e.cross(y))
    D = fr(fd); y = F.col[1]; y = (y - fd * y.dot(fd)).normalized(); tw = math.atan2(D.col[1].cross(y).dot(fd), D.col[1].dot(y))
    return {"UpperArm": (Matrix.Rotation(tw * .3, 3, ud) @ fr(ud), el - ud * .30), "LowerArm": (Matrix.Rotation(tw * .8, 3, fd) @ D, el), "Hand": (F, at)}, math.degrees(tw)
F_, P_ = {}, {}; FD = dict(Open=(.92, .24, .22), Fist=(.92, .22, .22), GripPistol=(.93, .22, .22), GripRifleR=(.90, .12, .30), GripRifleL=(.78, .60, .26), HoldGrenade=(.88, .26, .36))                                                                         # 자세마다 오른손 틀과 손목 자리(눈 기준 m). 왼손은 거울상
def held(n, at): F_[n] = H2W.to_3x3(); P_[n] = V(at) - F_[n] @ (Gc * .1)
F_["Open"], P_["Open"] = basis((.93, .22, .22), (-.15, -.62, .55)), V((.40, -.17, -.17)); F_["Fist"], P_["Fist"] = basis((.95, .20, .16), (-.1, -.55, .75)), V((.37, -.16, -.17))
held("GripPistol", (.48, -.09, -.130)); held("GripRifleR", (.38, -.12, -.150)); SUPAT = V((.62, -.12, -.120))
_z = V((0, -.35, -.94)).normalized(); F_["GripRifleL"] = cols(X, _z.cross(X), _z) @ cols(SUD, Z.cross(SUD), Z).inverted(); P_["GripRifleL"] = FLIP @ SUPAT - F_["GripRifleL"] @ (SUC * .1)
F_["HoldGrenade"], P_["HoldGrenade"] = basis((.80, .42, .42), (.2, -.9, -.1)), V((.38, -.17, -.17))
RIG.animation_data_create(); pb = RIG.pose.bones; [setattr(b, "rotation_mode", "QUATERNION") for b in pb]; ACT = {}
def setpose(name):
    LB, tw = limb(F_[name], P_[name], FD[name])
    for sd in ("_R", "_L"):
        G = {}; sg = 1 if sd == "_R" else -1
        for n, pa in (("UpperArm", None), ("LowerArm", "UpperArm"), ("Hand", "LowerArm")):
            F, at = LB[n]; M = F @ REST.inverted() @ BR[n + "_R"].to_3x3()
            if sd == "_L": M = FL3 @ M; M.col[0] = -M.col[0]; at = FLIP @ at
            G[n] = Matrix.Translation(at) @ M.to_4x4(); rl = BR[n + sd]; l = (G[pa] @ BR[pa + sd].inverted() @ rl if pa else rl).inverted() @ G[n]; pb[n + sd].rotation_quaternion = l.to_quaternion(); pb[n + sd].location = (0, 0, 0) if pa else l.translation
        for f, v in FP[name].items():
            if f == "Thumb":
                q0, d0, n0 = Matrix.Identity(3), FING[f][1], FING[f][2]; B0 = cols(n0.cross(d0), d0, -n0)              # 뼈 축: x = 굽힘축, y = 마디 방향, z = 손바닥 쪽
                for k in range(3):
                    d, n = v[k] if v else (d0, n0); d = V(d).normalized(); n = V(n); n = (n - d * n.dot(d)).normalized(); B = cols(n.cross(d), d, -n); q = (B0.inverted() @ B).to_quaternion(); B0 = B; pb[f"Thumb{k + 1}{sd}"].rotation_quaternion = (q.w, q.x, q.y * sg, q.z * sg)
                continue
            q = Quaternion(Z, rad(v[1]) * sg); pb[f + "1" + sd].rotation_quaternion = q @ Quaternion(X, rad(v[0][0]))
            for k in (1, 2): pb[f"{f}{k + 1}{sd}"].rotation_quaternion = Quaternion(X, rad(v[0][k]))
    bpy.context.view_layer.update(); return tw
for name in ("Open", "GripPistol", "GripRifleR", "GripRifleL", "HoldGrenade", "Fist"):
    act = bpy.data.actions.new(name); RIG.animation_data.action = act; tw = setpose(name); act.use_fake_user = True; ACT[name] = act
    for b in pb: b.keyframe_insert("rotation_quaternion", frame=1); b.keyframe_insert("location", frame=1)
    print("G 자세", name, "손목 오차(mm)", round((pb["Hand_R"].head - P_[name]).length * 1000, 1), round((pb["Hand_L"].head - FLIP @ P_[name]).length * 1000, 1), "비틀림", round(tw))
RIG.animation_data.action = None
for name, act in ACT.items(): t = RIG.animation_data.nla_tracks.new(); t.name = name; st = t.strips.new(name, 1, act); st.name = name; t.mute = True
for b in pb: b.rotation_quaternion = (1, 0, 0, 0); b.location = (0, 0, 0)
bpy.context.view_layer.update()

# ---------- 기준점과 내보내기 ----------
def mark_(n, bone, M, L=False):
    """M = 손 좌표의 자리와 방향. 왼쪽은 거울상 자리에 두되 방향은 오른손 규칙을 지킨다."""
    p, r = MR @ M.translation, REST @ M.to_3x3()
    if L: p, r = FLIP @ p, FL3 @ r @ FL3
    e = bpy.data.objects.new(n, None); S.collection.objects.link(e); e.empty_display_size = .01; e.parent = RIG; e.parent_type = "BONE"; e.parent_bone = bone; bpy.context.view_layer.update(); e.matrix_world = Matrix.Translation(p) @ r.to_4x4(); return e
MARK = [mark_("P_Weapon_R", "Hand_R", W2H), mark_("P_Grenade_R", "Hand_R", Matrix.Translation(SC) @ F_["HoldGrenade"].inverted().to_4x4()), mark_("P_Support_L", "Hand_L", Matrix.Translation(SUC - F_["GripRifleL"].inverted() @ V((0, 0, .30))) @ F_["GripRifleL"].inverted().to_4x4(), True), mark_("P_Screen_L", "LowerArm_L", Matrix.Translation(on(-.81, 1.5, .16)[0]), True)]
bpy.context.view_layer.update(); v = np.array([w.co for o in MESH for w in o.data.vertices]); print("G 크기(m)", (v.max(0) - v.min(0)).round(3), "손목~중지 끝(cm)", round((v[:, 0].max() - (MR @ V((0, 0, 0))).x) * 100, 1))
S["poses"] = {n: dict(F=[list(r) for r in F_[n]], P=list(P_[n])) for n in ACT}; S["gc"] = list(Gc * .1); S["sc"] = list(SC * .1); S["sup"] = list(SUPAT)
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}.blend")
S.frame_start = S.frame_end = 1; [setattr(t, "mute", False) for t in RIG.animation_data.nla_tracks]; sk.pick([RIG] + MESH + MARK)
bpy.ops.export_scene.fbx(filepath=f"{OUT}/{NAME}.fbx", use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY"}, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=True, bake_anim_simplify_factor=0, apply_scale_options="FBX_SCALE_ALL")
print("G 끝")
