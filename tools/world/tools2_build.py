import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from gear_kit import *; import gear_kit as gk, motion_kit as mk
"""손에 드는 도구 둘째 묶음 12종(움직임 포함).
사용: bash gb.sh tools2_build.py 출력폴더 [이름,…|all] [텍스처크기, 0 = 굽지 않고 색만] [보기,…|none] [필름 = 동작:장수:보기,…|none]
결과: 출력폴더/<이름>/<이름>.fbx, .motion.json 등. 1 = 10cm, 앞 +X, 원점 = 손잡이 윗면 가운데. 동작의 pos는 만든 단위(10cm)로 적고 저장할 때 미터로 바꾼다."""
exec(open(HERE + "/supply_build.py", encoding="utf-8").read().split("# ---------- 도구 ----------")[0].split("\n", 1)[1])   # loft lx lz lathe soft bo bos hose grp T slab, 의료·연료 색을 같이 쓴다
sk.PAL.update(serum=((64, 168, 112), .22, .0, 0, 0), frost=((168, 184, 190), .6, .05, .3, .3), optic=((26, 66, 88), .10, .55, 0, 0))
from mathutils import Quaternion
X = (1, 0, 0); PI = math.pi

# ---------- 보조 ----------
def LX(prof, m, z=0, n=32, y=0, hollow=False):
    """X축으로 돌려 깎기. 되돌아오는 단면(대롱)이나 안쪽 반지름에서 시작해 끝나는 단면(테)은 양 끝을 막지 않고 고리로 잇는다."""
    xs = [a for a, _ in prof]; hollow = hollow or any(b < a - 1e-9 for a, b in zip(xs, xs[1:])) or (xs[0] == xs[1] and xs[-1] == xs[-2] and prof[0][1] < prof[1][1])
    if not hollow: return lathe(prof, m, n, (0, y, z), X)
    bm = bmesh.new(); V = [[bm.verts.new((a, y + r * math.cos(2 * PI * k / n), z + r * math.sin(2 * PI * k / n))) for k in range(n)] for a, r in prof]
    for a, c in zip(V, V[1:] + V[:1]):
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], c[(k + 1) % n], c[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m)
    return sk.OBJ[-1]
def turn(x, z, t, y=0, ry=0):
    """X축 둘레 t만큼 돈 자리. 안에서는 +Z가 바깥, +X가 앞. ry < 0이면 바깥으로 벌어진다."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(t, 4, "X") @ Matrix.Rotation(ry, 4, "Y")
def out_(t, r): return Vector((0, -math.sin(t) * r, math.cos(t) * r))
def tan_(t): return (0, math.cos(t), math.sin(t))
def led(x, y, z, s, n=3, gap=.07, d=(1, 0, 0), m="EmitCoil"): [box(Vector((x, y, z)) + Vector(d) * gap * k, s, 0, m=m) for k in range(n)]
def bat(x, z=-1.03, w=.24, m="shell"):
    """손잡이 밑 전지."""
    lx([(x - .46, w * .8, z - .36, z - .04, .05, .06), (x - .34, w, z - .40, z, .05, .07), (x + .34, w, z - .40, z, .05, .07), (x + .46, w * .8, z - .34, z - .04, .05, .06)], m, .018); side([(x - .28, z - .30), (x + .18, z - .30), (x + .24, z - .22), (x + .18, z - .12), (x - .28, z - .12)], w - .006, .016, "dark"); [box((x - .18 + k * .10, s * (w + .012), z - .21), (.05, .010, .08), 0, m="EmitCoil") for k in range(4) for s in (-1, 1)]
def base(x0=-.46, x1=.95, w=.17, z1=.24, h=1.05, gx=.33):
    """손잡이, 방아쇠울, 아래 틀."""
    lx([(x0, w, -.02, z1, .02, .03), (x1, w, -.02, z1, .02, .03)], "dark", .015); grip(0, .02, h); guard(gx, x1 - .02, .0)
def trig(x=.52): trigger(x, .0); return part("Trigger")
# 동작 적기: 각도·거리 하나짜리 열쇠를 축 방향으로 편다
def on(i, K): return [(round(t, 3), tuple(v if k == i else 0 for k in range(3))) for t, v in K]
rX, rY, rZ = (lambda K: on(0, K)), (lambda K: on(1, K)), (lambda K: on(2, K)); pX, pY, pZ = rX, rY, rZ
def go(t0, t1, a, b, k=.06): return [(t0, a), (t1, b + (b - a) * k), (t1 + .09, b - (b - a) * k * .35), (t1 + .17, b)]     # 가서 멈출 때 살짝 되튄다
def ease(K, t): return mk.value([(a, (v, 0, 0)) for a, v in K], t, "smooth", (0, 0, 0))[0]
def samp(K, dt=.04): return sorted({round(float(t), 3) for t in list(np.arange(K[0][0], K[-1][0], dt)) + [a for a, _ in K]})
def tilt(axis, K, **kw):
    """기운 축 둘레 회전(도). 잘게 나눠 적는다."""
    out, last = [], None
    for t in samp(K): last = Quaternion(axis, math.radians(ease(K, t))).to_euler("XYZ", last) if last else Quaternion(axis, math.radians(ease(K, t))).to_euler("XYZ"); out.append((t, tuple(round(math.degrees(v), 3) for v in last)))
    return dict(rot=out, ease="linear", **kw)
def fn(K, f): return [(t, tuple(f(ease(K, t)))) for t in samp(K)]
def clip(length, tracks, events=(), loop=False): return dict(length=length, loop=loop, tracks=tracks, events=[list(e) for e in events])
def PULL(a, b): return dict(rot=rY([(a, 0), (a + .08, 18), (b, 18), (b + .12, 0)]))

# ---------- 도구 ----------
def tool_grapple():
    """갈고리 발사기: 낚싯대 감개 같은 큰 드럼, 굵은 발사관, 네 발톱."""
    z = .80; dc = (-.72, .74)
    base(-.30, .98); lx([(-.30, .24, .16, .50, .04, .04), (.10, .34, .14, 1.16, .12, .06), (.95, .33, .14, 1.16, .14, .08), (1.20, .27, .36, 1.08, .12, .08)], "shell", .02)
    side([(.14, .22), (.86, .22), (1.02, .36), (.86, .54), (.14, .54)], .325, .04, "dark"); bos(.26, .38, .366); bos(.80, .38, .366); [mark(.36, .70, .30, .04, s, .338) for s in (-1, 1)]
    for s in (-1, 1):                                                                                                # 감개를 잡는 두 판
        a, b = sorted((s * .31, s * .40)); f = poly([(.34, .34), (.34, 1.02), (.02, 1.20), (-.52, 1.38), (-.98, 1.34), (-1.32, 1.02), (-1.36, .56), (-1.12, .24), (-.66, .12), (-.10, .16)], a, b, .018, m="shell")
        cut(f, [poly([(dc[0] + r * math.cos(t0 + dt), dc[1] + r * math.sin(t0 + dt)) for dt, r in ((.18, .20), (.9, .20), (.92, .46), (.54, .50), (.16, .46))], -1, 1, 0) for t0 in np.arange(5) * 2 * PI / 5 + .35]); soft(f, .008)
        cyl((dc[0], s * .39, dc[1]), (dc[0], s * .47, dc[1]), .17, 24, .015, m="dark"); cyl((dc[0], s * .47, dc[1]), (dc[0], s * .50, dc[1]), .08, 6, .006, m="steel"); [bo((x, s * .40, q), (0, s, 0), .036) for x, q in ((-1.20, .52), (-.98, 1.22), (-.18, .28))]
    [cyl((x, -.32, q), (x, .32, q), .05, 14, m="gun") for x, q in ((-1.22, .52), (-1.0, 1.22))]; box((-.06, 0, 1.02), (.30, .30, .18), .03, m="gun")
    LX([(1.10, .29), (1.16, .33), (1.30, .33), (1.36, .29)], "gun", z, 36, 0, True); LX([(1.30, .27), (1.36, .27), (2.02, .27), (2.06, .30), (2.24, .30), (2.28, .27), (2.28, .185), (.9, .185)], "dark", z, 36); [LX([(x, .26), (x + .01, .305), (x + .08, .305), (x + .09, .26)], "shell", z, 32, 0, True) for x in (1.44, 1.60, 1.76)]; LX([(1.90, .26), (1.90, .285), (1.95, .285), (1.95, .26)], "EmitCoil", z, 32)
    [bo((2.15, .30 * math.sin(t), z + .30 * math.cos(t)), (0, math.sin(t), math.cos(t)), .03) for t in np.arange(4) * PI / 2]
    lx([(1.30, .16, .20, .50, .03, .06), (1.98, .16, .26, .52, .03, .06)], "rubber", .025); [box((1.40 + .10 * k, 0, .27 + .008 * k), (.035, .345, .16), .01, m="fabric") for k in range(6)]
    box((.70, 0, 1.20), (.46, .20, .08), .02, m="dark"); prism([(-.09, 1.22), (.09, 1.22), (.06, 1.42), (-.06, 1.42)], .84, .90, "gun", .01); cyl((.83, 0, 1.38), (.835, 0, 1.38), .022, 12, m="EmitAmber"); [box((.50, s * .09, 1.30), (.06, .05, .16), .01, m="gun") for s in (-1, 1)]; box((-.215, 0, 1.03), (.02, .24, .10), .004, m="rubber"); led(-.23, -.08, 1.03, (.012, .035, .06), 4, .053, (0, 1, 0))
    F = part("Frame"); Tr = trig()
    lathe([(-.24, .16)] + [(-.24 + .48 * k / 16, .40 + (.024 if k % 2 else 0)) for k in range(17)] + [(.24, .16)], "steel", 32, (dc[0], 0, dc[1]), (0, 1, 0))
    for s in (-1, 1): f = cyl((dc[0], s * .235, dc[1]), (dc[0], s * .285, dc[1]), .50, 36, .01, m="gun"); cut(f, [cyl((dc[0] + .30 * math.cos(t), -1, dc[1] + .30 * math.sin(t)), (dc[0] + .30 * math.cos(t), 1, dc[1] + .30 * math.sin(t)), .075, 14) for t in np.arange(6) * PI / 3]); box((dc[0] + .43, s * .286, dc[1]), (.09, .012, .05), .003, m="orange")
    D = part("Drum")
    cyl((.60, 0, z), (1.45, 0, z), .034, 12, m="steel"); C = part("Cable"); TS = [PI / 4 + PI / 2 * k for k in range(4)]
    LX([(1.42, .08), (1.46, .16), (2.10, .16), (2.12, .10), (2.28, .10), (2.30, .25), (2.36, .29), (2.50, .29), (2.58, .24), (2.70, .22), (2.74, .10), (2.86, .03)], "gun", z, 32); LX([(2.40, .285), (2.40, .30), (2.45, .30), (2.45, .285)], "EmitCoil", z, 28)
    for t in TS:
        with grp(turn(2.56, z, t)): [box((0, s * .115, .24), (.20, .05, .20), .015, m="dark") for s in (-1, 1)]
    H = part("Hook"); L = []
    for k, t in enumerate(TS):
        with grp(turn(2.56, z, t) @ Matrix.Translation((0, 0, .28)) @ Matrix.Rotation(-.42, 4, "Y")):
            poly([(-.09, -.05), (.06, -.09), (.30, .10), (.62, .20), (.86, .12), (1.02, -.02), (1.06, .04), (.98, .28), (.70, .44), (.34, .36), (.02, .12), (-.08, .07)], -.085, .085, .02, m="gun"); side([(.16, .15), (.38, .20), (.66, .27), (.84, .27), (.68, .35), (.40, .29)], .082, .025, "shell", .008)
            loft([[(x, -w, q0), (x, w, q0), (x, w, q1), (x, -w, q1)] for x, w, q0, q1 in ((.86, .070, .06, .30), (1.04, .055, -.14, .10), (1.16, .012, -.30, -.24))], "edge", .006); [box((q, 0, .02 + q * .24 - .01), (.05, .13, .06), .01, (0, .5, 0), m="edge") for q in (.42, .56)]
            cyl((0, -.15, 0), (0, .15, 0), .055, 16, .006, m="steel")
        L.append(part(f"Claw_{k}"))
    piv = {f"Claw_{k}": tuple(Vector((2.56, 0, z)) + out_(t, .28)) for k, t in enumerate(TS)}; d = 5.5; ln = .85; shot = [(.12, 0), (.42, d), (.62, d), (1.55, 0), (1.62, .05), (1.70, 0)]; seat = [(0, -.10), (.18, -.10), (.36, .04), (.46, 0)]
    rope = lambda K: dict(scale=fn(K, lambda v: (1 + v / ln, 1, 1)), ease="linear")
    M = dict(Use=clip(1.9, dict(Trigger=PULL(0, .5), Hook=dict(pos=fn(shot, lambda v: (v, 0, 0)), ease="linear"), Cable=rope(shot), Drum=dict(rot=rY([(.10, 0), (.44, 760), (.62, 740), (1.56, 0)])), **{f"Claw_{k}": tilt(tan_(t), [(0, 0), (.10, 21), (.24, 21), (.38, -26), (.48, -26), (.60, 20), (.66, 17), (1.62, 18), (1.82, 0)]) for k, t in enumerate(TS)}), [(.12, "flash"), (.58, "spark"), (1.56, "thud")]),
             Deploy=clip(.9, dict(Hook=dict(pos=fn(seat, lambda v: (v, 0, 0)), ease="linear"), Cable=rope(seat), Drum=dict(rot=rY([(0, -40), (.3, 6), (.4, 0)])), **{f"Claw_{k}": tilt(tan_(t), [(0, 21), (.30 + .05 * k, 21), (.52 + .05 * k, -8), (.64 + .05 * k, 2), (.72 + .05 * k, 0)]) for k, t in enumerate(TS)}), [(.34, "thud")]))
    return [F, Tr, D, C, H] + L, dict(pivots=dict(Trigger=(.52, 0, 0), Drum=(dc[0], 0, dc[1]), Cable=(.60, 0, z), Hook=(2.40, 0, z), **piv), parent={f"Claw_{k}": "Hook" for k in range(4)}, apart=dict(Hook=(3, 0, 0), Cable=(0, 3, 0), Drum=(0, -4, 0), **{f"Claw_{k}": (6 + 3 * k, 0, 0) for k in range(4)}), points=dict(Fx=(3.6, 0, z), Muzzle=(2.28, 0, z), HandL=(1.64, 0, .22), Sight=(-1.9, 0, 1.38))), M

def helix(x0, x1, r0, r1, turns, th, m, n=22):
    """나사날: 가운데 r0에서 바깥 r1(0~1에 따라 바뀌는 함수)까지."""
    bm = bmesh.new(); N = int(turns * n); V = []
    for k in range(N + 1):
        q = k / N; t = 2 * PI * turns * q; x = x0 + (x1 - x0) * q; R = r1(q); c, s = math.cos(t), math.sin(t); V.append([bm.verts.new((x + a, r * c, r * s)) for a, r in ((-th, r0), (-th * .45, R), (th * .45, R), (th, r0))])
    for p, q in zip(V, V[1:]):
        for k in range(4): bm.faces.new((p[k], p[(k + 1) % 4], q[(k + 1) % 4], q[k]))
    bm.faces.new(V[0]); bm.faces.new(V[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, m)

def tool_drill():
    """휴대용 천공기: 위로 선 방열 전동기, 고리 손잡이, 긴 나사 날. 망치 통이 앞뒤로 친다."""
    z = .74; b = lx([(-.62, .20, .34, 1.02, .10, .06), (-.30, .32, .20, 1.16, .14, .08), (1.10, .37, .12, 1.18, .16, .12), (1.52, .33, .22, 1.10, .14, .14)], "shell", .02); cut(b, [box((-.10 + .11 * k, s * .38, .92), (.05, .14, .20), 0, (0, .35, 0)) for k in range(4) for s in (-1, 1)]); soft(b, .007)
    base(-.50, .98); side([(-.24, .30), (1.04, .24), (1.22, .42), (1.04, .66), (-.10, .66), (-.26, .54)], .335, .06, "paint2", .02); [bos(x, q, .397, .04) for x, q in ((-.08, .46), (.98, .38))]; [mark(.44, .46, .36, .05, s, .398) for s in (-1, 1)]
    poly([(-.62, .92), (-.98, .74), (-1.10, .30), (-1.02, -.80), (-.84, -1.10), (-.02, -1.16), (-.02, -.94), (-.70, -.90), (-.84, -.70), (-.90, .22), (-.82, .52), (-.58, .64)], -.10, .10, .035, m="dark"); side([(-1.07, .20), (-.93, .20), (-.88, -.62), (-.99, -.66)], .092, .025, "rubber", .01)   # 고리 손잡이
    mx = .62; lathe([(1.06, .30), (1.10, .43), (1.22, .43), (1.24, .30)], "gun", 36, (mx, 0, 0)); lathe([(1.22, .30)] + [(1.26 + .068 * k + q, r) for k in range(9) for q, r in ((0, .31), (.012, .42), (.040, .42), (.052, .31))] + [(1.90, .30)], "dark", 32, (mx, 0, 0)); [lz([(1.24, .055, .035, .01), (1.88, .055, .035, .01)], "steel", .006, (mx + .40 * math.cos(t), .40 * math.sin(t))) for t in np.arange(4) * PI / 2 + PI / 4]   # 위로 선 전동기
    lathe([(1.86, .36), (1.90, .46), (2.08, .46), (2.16, .40), (2.16, .32), (2.02, .32)], "shell", 36, (mx, 0, 0)); [cyl((mx + .33 * math.cos(t), .33 * math.sin(t), 2.145), (mx - .33 * math.cos(t), -.33 * math.sin(t), 2.145), .016, 8, m="steel") for t in np.arange(3) * PI / 3]; ring((mx, 0, 2.145), (0, 0, 1), .20, .014, 24, m="steel")
    hose([(mx + .10, .40, 1.96), (mx + .20, .62, 1.80), (mx + .44, .58, 1.30), (mx + .74, .34, .98)], .05); box((mx, -.46, 1.98), (.22, .03, .09), .006, m="orange")
    LX([(1.18, .36), (1.22, .43), (1.42, .43), (1.46, .36)], "gun", z, 36); lathe([(.36, .10), (.48, .12), (.52, .085), (.56, .085)], "gun", 24, (1.32, 0, z), (0, 1, 0)); lathe([(.54, .10)] + [(.56 + .56 * k / 14, .145 if k % 2 else .122) for k in range(15)] + [(1.16, .15), (1.20, .10)], "rubber", 24, (1.32, 0, z), (0, 1, 0))                                        # 왼손 가로 손잡이
    LX([(1.46, .34), (1.50, .38), (1.66, .38), (1.70, .34), (1.70, .27), (1.3, .27)], "dark", z, 36); [cyl((1.5, s * .33, z + q), (2.62, s * .33, z + q), .034, 14, m="steel") for s, q in ((-1, -.17), (-1, .17), (1, -.17), (1, .17))]
    LX([(2.56, .30), (2.58, .43), (2.70, .43), (2.72, .30), (2.72, .29), (2.56, .29)], "shell", z, 32); box((1.52, 0, 1.18), (.26, .20, .14), .03, m="dark"); lens((1.66, 0, 1.19), .058, 1, "EmitWhite"); box((-.625, 0, .84), (.03, .24, .26), .01, m="dark"); led(-.645, 0, .78, (.012, .16, .03), 3, .05, (0, 0, 1))
    F = part("Frame"); Tr = trig(); bat(0, -1.13); B = part("Magazine"); cyl((mx, 0, 2.04), (mx, 0, 2.10), .09, 20, .01, m="steel")
    for k in range(6):
        with grp(Matrix.Translation((mx, 0, 2.07)) @ Matrix.Rotation(k * PI / 3, 4, "Z")): box((.18, 0, 0), (.22, .10, .014), .003, (.5, 0, 0), m="gun")
    Fa = part("Fan")
    LX([(1.36, .20), (1.40, .255), (1.80, .255), (1.84, .22)] + [(1.88 + .05 * k, .285 if k % 2 else .235) for k in range(9)] + [(2.32, .22), (2.34, .275), (2.52, .275), (2.56, .20)], "gun", z, 32); LX([(2.38, .27), (2.38, .284), (2.45, .284), (2.45, .27)], "EmitCoil", z, 28); Hm = part("Hammer")
    LX([(2.50, .12), (2.52, .19), (2.74, .19), (2.80, .155), (2.98, .155), (3.02, .085), (4.86, .075), (4.90, .03)], "steel", z, 24); [bo((2.88, .15 * math.cos(t), z + .15 * math.sin(t)), (0, math.cos(t), math.sin(t)), .03) for t in np.arange(3) * 2 * PI / 3]
    with grp(T(0, 0, z)): helix(3.02, 4.84, .06, lambda q: .10 + .13 * min(1, q * 5) - .02 * q, 5, .040, "edge")
    for s in (0, PI):                                                                                                  # 날 끝: 엇갈린 두 쐐기
        with grp(turn(4.78, z, s)): loft([[(x, -.05, a), (x, .05, a), (x, .05 * e, c_), (x, -.05 * e, c_)] for x, a, c_, e in ((0, 0, .24, 1), (.10, 0, .25, .6), (.26, 0, .06, .3))], "edge", .004)
    Bt = part("Bit"); hits = lambda T0, n, dt, a: [p for k in range(n) for p in ((T0 + k * dt, 0), (T0 + k * dt + dt * .35, a), (T0 + k * dt + dt * .75, -a * .35))] + [(T0 + n * dt, 0)]
    M = dict(Work=clip(.6, dict(Bit=dict(rot=rX([(0, 0), (.6, 1080)]), ease="linear"), Hammer=dict(pos=pX(hits(0, 5, .12, .13))), Fan=dict(rot=rZ([(0, 0), (.6, 720)]), ease="linear")), [(.04 + .24 * k, "spark") for k in range(3)], True),
             Use=clip(1.6, dict(Trigger=PULL(0, 1.15), Bit=dict(rot=rX([(.06, 0), (.40, 300), (1.2, 2100), (1.6, 2520)])), Hammer=dict(pos=pX([(0, 0), (.20, -.06)] + hits(.30, 7, .12, .13))), Fan=dict(rot=rZ([(0, 0), (1.6, 1440)]))), [(.35 + .24 * k, "spark") for k in range(4)] + [(1.2, "steam")]),
             Idle=clip(2.0, dict(Fan=dict(rot=rZ([(0, 0), (2, 720)]), ease="linear"), Hammer=dict(pos=pX([(0, 0), (1, .012), (2, 0)]))), (), True))
    return [F, Tr, B, Fa, Hm, Bt], dict(pivots=dict(Trigger=(.52, 0, 0), Magazine=(0, 0, -1.1), Fan=(mx, 0, 2.07), Hammer=(1.9, 0, z), Bit=(2.6, 0, z)), parent=dict(Bit="Hammer"), apart=dict(Hammer=(0, -4, 0), Bit=(4, 0, 0), Magazine=(0, 0, -2), Fan=(0, 0, 2)), points=dict(Fx=(5.05, 0, z), Muzzle=(5.05, 0, z), HandL=(1.32, .84, z), MagOut=(0, 0, -1.7), Sight=(-1.9, 0, 1.6))), M

def tool_sampler():
    """시료 채취기: 톱니 원통이 나갔다 들어오고 둥근 뚜껑이 닫힌다. 위에는 먼저 뜬 시료병."""
    z = .70; b = lx([(-1.02, .24, .34, 1.02, .12, .10), (-.76, .38, .14, 1.16, .16, .12), (.78, .42, .10, 1.18, .18, .14), (1.04, .36, .22, 1.12, .16, .14)], "shell", .02)
    cut(b, [cyl((-.70, 0, z), (1.2, 0, z), .335, 32)] + [poly([(-.46, .56), (-.34, .46), (.50, .46), (.62, .56), (.62, .84), (.50, .94), (-.34, .94), (-.46, .84)], *q, .015) for q in ((-1, -.1), (.1, 1))]); soft(b, .008); base(-.48, .98)
    [LX([(x, .312), (x, .332), (x + .04, .332), (x + .04, .312)], "gun", z, 32) for x in (-.50, .06, .64)]; cyl((-.74, 0, z), (-.66, 0, z), .33, 32, m="dark")
    side([(-.62, .20), (.74, .18), (.84, .28), (.72, .40), (-.54, .40), (-.66, .32)], .40, .04, "dark"); [bos(x, .30, .43, .034) for x in (-.48, .62)]; [mark(.06, .30, .34, .04, s, .443) for s in (-1, 1)]
    LX([(.90, .32), (.98, .36), (1.02, .47), (1.20, .50), (1.34, .50), (1.38, .46), (1.38, .31), (.90, .31)], "gun", z, 40); LX([(1.24, .495), (1.24, .512), (1.29, .512), (1.29, .495)], "EmitCoil", z, 36); [bo((1.10, .485 * math.sin(t), z + .485 * math.cos(t)), (0, math.sin(t), math.cos(t)), .034) for t in np.arange(6) * PI / 3 + PI / 6]
    [box((1.27, s * .13, z + .53), (.22, .07, .16), .015, m="gun") for s in (-1, 1)]; cyl((1.30, -.20, z + .57), (1.30, .20, z + .57), .045, 16, .005, m="steel")
    for a in (-.62, .62): hd = Vector((0, 0, z)) + out_(PI + a, .50); LX([(1.0, .05), (1.52, .05), (1.56, .08), (1.66, .08)], "rubber", hd.z, 16, hd.y)                                                                       # 바위에 대는 받침 발
    lx([(-.78, .20, 1.10, 1.26, .03, .02), (.70, .20, 1.12, 1.26, .03, .02)], "dark", .015)
    for k, m in enumerate(("tan", "copper", "frost")):                                                                 # 시료병 셋
        x = -.52 + .42 * k; lathe([(1.24, .15), (1.26, .175), (1.32, .175), (1.34, .15)], "gun", 20, (x, 0, 0)); cyl((x, 0, 1.32), (x, 0, 1.52 + .06 * k), .118, 20, m=m); cyl((x, 0, 1.32), (x, 0, 1.70), .145, 20, m="Glass"); lathe([(1.68, .13), (1.69, .175), (1.80, .175), (1.84, .13)], "orange" if k == 0 else "shell", 20, (x, 0, 0))
    box((.60, 0, 1.36), (.10, .30, .24), .03, m="gun"); prism(cham(-.27, .27, 1.24, 1.62, .07), -1.0, -.84, "shell", .02); box((-1.005, 0, 1.44), (.02, .40, .24), .006, m="scrn"); [box((-1.017, -.13 + .065 * k, 1.36 + .02 * (k * 2 % 5)), (.006, .035, .05 + .04 * (k * 2 % 5)), 0, m="EmitCoil") for k in range(5)]; LX([(-1.16, .10), (-1.12, .20), (-1.0, .24)], "gun", z, 24)
    F = part("Frame"); Tr = trig()
    LX([(-.30, .20), (-.28, .29), (-.18, .29), (-.16, .22)], "steel", z, 32); LX([(.80, .225), (.80, .275), (1.10, .275), (1.12, .285), (1.24, .285), (1.24, .225)], "steel", z, 32); [LX([(x, .24), (x, .276), (x + .03, .276), (x + .03, .24)], "gun", z, 32) for x in (.12, .46)]; [cyl((-.2, .258 * math.sin(t), z + .258 * math.cos(t)), (.85, .258 * math.sin(t), z + .258 * math.cos(t)), .022, 10, m="steel") for t in np.arange(4) * PI / 2 + PI / 4]
    for k in range(12):
        with grp(turn(1.22, z, k * PI / 6)): loft([[(0, -.06, .222), (0, .06, .222), (0, .06, .288), (0, -.06, .288)], [(.13, .035, .235), (.13, .06, .235), (.13, .06, .280), (.13, .035, .280)]], "edge", .003)
    [cyl((a, 0, z), (b_, 0, z), .235 if b_ < .8 else .215, 24, .006, m=m) for a, b_, m in ((-.18, .06, "tan"), (.06, .14, "frost"), (.14, .36, "copper"), (.36, .44, "soil"), (.44, .62, "tan"), (.62, .70, "frost"), (.70, .79, "copper"), (.78, 1.0, "tan"))]; Co = part("Core"); hy = Vector((1.30, 0, z + .57))
    with grp(Matrix.Translation(hy) @ Matrix.Rotation(math.radians(-112), 4, "Y") @ Matrix.Translation(-hy)):
        LX([(1.40, .40), (1.41, .47), (1.48, .47), (1.54, .36), (1.56, .10)], "shell", z, 36); LX([(1.385, .30), (1.385, .39), (1.41, .40)], "rubber", z, 32); box((1.40, 0, z + .50), (.16, .17, .22), .02, m="gun"); LX([(1.52, .22), (1.56, .22), (1.60, .14)], "dark", z, 24); box((1.46, 0, z - .47), (.10, .16, .10), .02, m="orange"); [bo((1.50, .41 * math.sin(t), z + .41 * math.cos(t)), X, .03) for t in np.arange(5) * PI / 3 + PI / 3]
    Li = part("Lid")
    M = dict(Use=clip(3.0, dict(Trigger=PULL(0, 1.3), Core=dict(pos=pX([(.10, 0), (.40, .75), (.55, .72), (1.25, 1.10), (1.40, 1.10), (1.95, -.03), (2.03, 0)]), rot=rX([(.15, 0), (1.35, 1080)])), Lid=dict(rot=rY([(0, 0), (.12, -14), (1.95, -14), (2.28, 112), (2.34, 106), (2.40, 112), (2.65, 112), (2.95, 0)]))), [(.45, "spark"), (.85, "spark"), (1.25, "spark"), (2.28, "thud"), (2.5, "beep")]),
             Deploy=clip(1.0, dict(Lid=dict(rot=rY([(0, 112), (.22, 112), (.62, -10), (.74, 3), (.82, 0)])), Core=dict(pos=pX([(0, -.12), (.5, -.12), (.80, .04), (.92, 0)]))), [(.20, "beep")]))
    return [F, Tr, Co, Li], dict(pivots=dict(Trigger=(.52, 0, 0), Core=(.5, 0, z), Lid=tuple(hy)), apart=dict(Core=(4, 0, 0), Lid=(0, 3, 0)), points=dict(Fx=(2.4, 0, z), Muzzle=(1.38, 0, z), HandL=(.70, .30, .10), Screen=(-1.017, 0, 1.44), Sight=(-2.0, 0, 1.9))), M

def tool_repair():
    """수리 건: 어깨에 달린 두 작은 팔이 앞을 감싸고, 가운데 노즐이 보수재를 쏜다."""
    z = .66; lx([(-1.0, .22, .28, .92, .10, .08), (-.72, .32, .14, 1.02, .14, .08), (.20, .34, .12, 1.04, .16, .08), (.62, .46, .16, 1.00, .16, .10), (1.02, .44, .22, .96, .14, .12), (1.18, .28, .34, .90, .10, .10)], "shell", .02); base(-.48, .98)
    side([(-.70, .26), (.12, .24), (.26, .36), (.14, .52), (-.62, .52), (-.74, .42)], .325, .035, "dark"); [bos(x, .38, .355, .034) for x in (-.56, .04)]; [mark(-.26, .72, .30, .04, s, .335) for s in (-1, 1)]
    LX([(1.12, .24), (1.16, .29), (1.30, .29), (1.36, .22)], "gun", z, 32); coil(1.34, 1.74, z, .20, 3); LX([(1.72, .20), (1.76, .23), (1.84, .23), (1.98, .13), (2.02, .13), (2.02, .08), (1.90, .07)], "white", z, 28); cyl((1.90, 0, z), (1.98, 0, z), .072, 16, m="EmitCoil")
    lx([(-.86, .28, .98, 1.12, .03, .02), (.30, .28, .98, 1.12, .03, .02)], "dark", .015); O = (0, 1, 0)
    for x, m in ((-.58, "serum"), (-.06, "orange")):                                                                    # 등에 가로로 얹은 보수재 통
        with grp(T(x, 0, 1.30)): lathe([(-.40, .16), (-.37, .23), (-.27, .23), (-.25, .18)], "gun", 28, ax=O); lathe([(.25, .18), (.27, .23), (.37, .23), (.40, .16)], "gun", 28, ax=O); cyl((0, -.26, 0), (0, .26, 0), .19, 28, m="Glass"); cyl((0, -.26, 0), (0, .20, 0), .155, 24, m=m); [box((q, 0, -.19), (.05, .56, .06), .01, m="gun") for q in (-.14, .14)]; cyl((0, .38, 0), (0, .44, 0), .07, 6, .006, m="steel")
    [hose([(.10, s * .30, 1.28), (.42, s * .34, 1.26), (.78, s * .22, 1.10), (1.10, s * .14, .84)], .04) for s in (-1, 1)]
    box((-1.01, 0, .62), (.03, .26, .24), .01, m="dark"); led(-1.03, -.07, .62, (.012, .04, .12), 3, .07, (0, 1, 0))
    sx, sy = .74, .60; zu, zf = .60, .82
    for s in (-1, 1): cyl((sx, s * sy, .40), (sx, s * sy, .46), .13, 24, .012, m="gun"); cyl((sx, s * sy, .76), (sx, s * sy, .82), .13, 24, .012, m="gun"); [box((sx, s * (sy - .12), q), (.26, .26, .07), .015, m="dark") for q in (.43, .79)]; cyl((sx, s * sy, .30), (sx, s * sy, .87), .06, 6, .005, m="steel")
    F = part("Frame"); Tr = trig(); bat(0); B = part("Magazine"); A1, A2 = math.radians(30), math.radians(-34); l1, l2 = .92, .72; P = []; piv = {}; par = {}; an = {}
    for s, n in ((1, "L"), (-1, "R")):
        a1, a2 = s * A1, s * A2; E = Vector((sx + l1 * math.cos(a1), s * sy + l1 * math.sin(a1), 0))
        with grp(Matrix.Translation((sx, s * sy, 0)) @ Matrix.Rotation(a1, 4, "Z")):
            cyl((0, 0, .47), (0, 0, .75), .15, 24, .012, m="dark"); slab([(-.02, -.11), (l1, -.085), (l1, .085), (-.02, .11)], .50, .70, "gun", .02); slab([(.17, -.12), (l1 - .20, -.10), (l1 - .20, .10), (.17, .12)], .47, .73, "paint2", .02); cyl((l1, 0, .47), (l1, 0, .95), .115, 24, .012, m="gun"); cyl((l1, 0, .95), (l1, 0, .98), .055, 6, m="steel"); box((l1 * .48, 0, .732), (.22, .05, .012), .002, m="hazard")
        P.append(part(f"Arm_{n}")); piv[f"Arm_{n}"] = (sx, s * sy, zu); W = Matrix.Translation(E) @ Matrix.Rotation(a2, 4, "Z")
        with grp(W):
            cyl((0, 0, .735), (0, 0, .92), .140, 24, .01, m="dark"); slab([(0, -.10), (l2, -.07), (l2, .07), (0, .10)], .74, .90, "shell", .02); cyl((.14, 0, .93), (.50, 0, .93), .035, 14, m="steel"); cyl((.10, 0, .93), (.30, 0, .93), .052, 14, .006, m="dark"); lathe([(l2 - .06, .08), (l2 - .03, .115), (l2 + .08, .115), (l2 + .11, .08)], "gun", 24, (0, 0, .82), X)
            if s < 0: LX([(l2 + .10, .05), (l2 + .18, .05)], "steel", .82, 14)
            else: box((l2 + .13, 0, .82), (.10, .22, .12), .02, m="gun")
        P.append(part(f"Fore_{n}")); piv[f"Fore_{n}"] = (E.x, E.y, zf); par[f"Fore_{n}"] = f"Arm_{n}"; an[n] = W
    for q, nm in ((1, "Finger_A"), (-1, "Finger_B")):
        with grp(an["L"] @ T(l2 + .15, q * .075, .82)): slab([(0, q * -.03), (.14, q * .06), (.34, q * .02), (.36, q * -.055), (.28, q * -.05), (.13, q * -.01), (.03, q * -.055)], -.05, .05, "edge", .008); cyl((0, 0, -.07), (0, 0, .07), .035, 12, m="dark")
        P.append(part(nm)); piv[nm] = tuple(an["L"] @ Vector((l2 + .15, q * .075, .82))); par[nm] = "Fore_L"
    with grp(an["R"] @ T(l2 + .16, 0, .82)): LX([(0, .06), (.02, .085), (.10, .085), (.14, .04), (.30, .035), (.34, .02)], "steel", 0, 6); LX([(.06, .083), (.06, .096), (.09, .096), (.09, .083)], "copper", 0, 18)
    P.append(part("Driver")); piv["Driver"] = tuple(an["R"] @ Vector((l2 + .16, 0, .82))); par["Driver"] = "Fore_R"; dax = tuple((an["R"].to_3x3() @ Vector(X)).normalized()); f1, f2 = 144, -140
    M = dict(Deploy=clip(1.5, {**{k: v for s, n, d in ((1, "L", 0), (-1, "R", .14)) for k, v in ((f"Arm_{n}", dict(rot=rZ([(0, s * f1)] + go(.12 + d, .72 + d, s * f1, 0)))), (f"Fore_{n}", dict(rot=rZ([(0, s * f2)] + go(.42 + d, 1.0 + d, s * f2, 0)))))}, "Finger_A": dict(rot=rZ([(0, -8), (1.1, -8), (1.22, 24), (1.36, 0)])), "Finger_B": dict(rot=rZ([(0, 8), (1.1, 8), (1.22, -24), (1.36, 0)])), "Driver": tilt(dax, [(0, 0), (1.05, 0), (1.45, 360)])}, [(.10, "thud"), (.90, "thud"), (1.40, "beep")]),
             Use=clip(2.0, dict(Trigger=PULL(0, 1.6), Arm_L=dict(rot=rZ([(0, 0), (.25, -7), (.7, -2), (1.1, -9), (1.5, -4), (1.9, 0)])), Fore_L=dict(rot=rZ([(0, 0), (.25, 4), (.7, -10), (1.1, 5), (1.5, -6), (1.9, 0)])), Finger_A=dict(rot=rZ([(.1, 0), (.3, 22), (.5, -8), (1.2, -8), (1.4, 22), (1.8, 0)])), Finger_B=dict(rot=rZ([(.1, 0), (.3, -22), (.5, 8), (1.2, 8), (1.4, -22), (1.8, 0)])), Arm_R=dict(rot=rZ([(0, 0), (.4, 8), (.8, 3), (1.2, 9), (1.6, 0)])), Fore_R=dict(rot=rZ([(0, 0), (.4, -8), (.8, 4), (1.2, -9), (1.6, 0)])), Driver=tilt(dax, [(0, 0), (.3, 0), (1.7, 1800)])), [(.4, "spark"), (.8, "flash"), (1.2, "spark"), (1.7, "beep")]))
    return [F, Tr, B] + P, dict(pivots=dict(Trigger=(.52, 0, 0), Magazine=(0, 0, -1.03), **piv), parent=par, apart=dict(Magazine=(0, 0, -2), **{o.name: (4 + 2.5 * k, 0, 0) for k, o in enumerate(P)}), points=dict(Fx=(2.12, 0, z), Muzzle=(2.02, 0, z), HandL=(.80, .1, -.02), MagOut=(0, 0, -1.6), Sight=(-1.9, 0, 1.75))), M

def tool_hacker():
    """해킹 단말: 접힌 세 폭 화면이 서고, 양옆 안테나가 올라온다. 앞에는 꽂는 단자."""
    lx([(-.52, .20, -.04, .22, .02, .03), (.60, .20, -.04, .22, .02, .03)], "dark", .015); grip(0, .0, 1.0, .16)
    b = slab([(-.62, -.90), (-.50, -1.02), (.56, -1.02), (.76, -.82), (.76, .82), (.56, 1.02), (-.50, 1.02), (-.62, .90)], .18, .40, "shell", .03); cut(b, [box((-.02, 0, .42), (.86, 1.62, .10), .02)]); soft(b, .007); slab([(-.44, -.62), (.52, -.62), (.66, -.46), (.66, .46), (.52, .62), (-.44, .62)], .06, .20, "gun", .03)
    box((-.02, 0, .365), (.84, 1.60, .02), .004, m="dark"); [box((-.30 + .15 * i, -.68 + .125 * j, .385), (.115, .095, .035), .010, m="orange" if (i, j) == (3, 7) else "rubber") for i in range(4) for j in range(8)]
    cyl((-.18, .56, .37), (-.18, .56, .43), .13, 24, .012, m="gun"); cyl((.18, .56, .37), (.18, .56, .42), .085, 24, .012, m="gun"); [box((.36, .46 + .08 * k, .38), (.05, .05, .02), 0, m=m) for k, m in enumerate(("EmitGreen", "EmitAmber", "EmitCoil"))]
    for s in (-1, 1): lz([(.12, .40, .09, .03), (.46, .40, .09, .03)], "rubber", .02, (-.12, s * 1.05)); [box((-.40 + .14 * k, s * 1.145, .29), (.05, .02, .24), .005, m="fabric") for k in range(5)]; [box((.66, s * y, .49), (.18, .10, .26), .025, m="gun") for y in (.36, .74)]; mark(-.2, .13, .3, .035, s, .62); cyl((.52, s * 1.00, .30), (.52, s * 1.21, .30), .13, 24, .012, m="gun")
    hz = Vector((.70, 0, .58)); LE = .30; MS = Matrix.Translation(hz) @ Matrix.Rotation(LE, 4, "Y"); cyl((.70, -.80, .58), (.70, .80, .58), .045, 16, m="steel"); box((.70, 0, .16), (.24, .52, .20), .03, m="dark"); hose([(.62, -.30, .12), (.70, -.52, -.06), (.48, -.60, -.16), (.20, -.50, -.10), (.10, -.36, .08)], .04)
    F = part("Frame")
    with grp(MS):                                                                                                       # 가운데 화면(사용자 쪽 = -X)
        b = prism(cham(-.92, .92, .07, 1.22, .10), -.04, .07, "shell", .02); cut(b, [box((-.05, 0, .66), (.08, 1.62, .92), .02)]); soft(b, .006); box((-.012, 0, .66), (.012, 1.60, .90), 0, m="scrn"); prism(cham(-.60, .60, .24, 1.02, .16), .065, .115, "dark", .015); [box((.12, 0, .42 + .11 * k), (.02, .80, .035), .006, m="gun") for k in range(5)]; box((.0, 0, .02), (.09, 1.28, .12), .02, m="gun"); [bo((.07, y, q), X, .03) for y in (-.78, .78) for q in (.22, 1.08)]; rr = random.Random(3)
        for r in range(9):
            y = .72
            for _ in range(4):
                w = rr.choice((.06, .1, .16, .22)); y -= w + .04
                if y < -.02: break
                box((-.020, y + w / 2 + .02, .98 - .075 * r), (.006, w, .026), 0, m="EmitCoil" if rr.random() < .85 else "EmitAmber")
        [ring((-.020, -.40, .68), X, r, .007, 28, m="EmitCoil") for r in (.13, .23, .32)]; [box((-.020, -.40 + .23 * math.cos(t), .68 + .23 * math.sin(t)), (.008, .05, .05), 0, m="EmitAmber" if k == 1 else "EmitCoil") for k, t in enumerate(np.arange(5) * 2 * PI / 5)]
    Sc = part("Screen_Mid"); W = []; piv = dict(Screen_Mid=tuple(hz)); WA = math.radians(28); up = tuple((MS.to_3x3() @ Vector((0, 0, 1))).normalized())
    for s, n in ((1, "L"), (-1, "R")):
        c_ = MS @ Matrix.Translation((-.06, s * .93, 0)); piv["Screen_" + n] = tuple(c_ @ Vector((0, 0, .64)))
        with grp(c_ @ Matrix.Rotation(s * WA, 4, "Z")):
            prism([(s * y, q) for y, q in ((.0, .16), (.50, .22), (.62, .34), (.62, .98), (.50, 1.08), (.0, 1.14))], .0, .07, "shell", .015); prism([(s * y, q) for y, q in ((.06, .26), (.47, .30), (.55, .38), (.55, .93), (.47, 1.0), (.06, 1.04))], -.006, .004, "scrn", 0); cyl((0, 0, .20), (0, 0, 1.10), .035, 14, m="gun")
            [box((-.010, s * (.12 + .065 * k), .40 + .5 * h), (.006, .035, h), 0, m="EmitCoil") for k, h in enumerate((.18, .34, .26, .46, .12, .30))] if s > 0 else [box((-.010, s * (.12 + .5 * h), .40 + .08 * k), (.006, h, .025), 0, m="EmitCoil") for k, h in enumerate((.3, .2, .36, .14, .26, .32, .1))]
        W.append(part("Screen_" + n))
    A = []
    for s, n in ((1, "L"), (-1, "R")):                                                                                 # 안테나: 왼쪽은 빗살, 오른쪽은 굵은 채찍. 끝마디가 밀려 나온다
        at = Matrix.Translation((.52, s * 1.28, .30)); piv["Ant_" + n] = (.52, s * 1.28, .30); piv["Tip_" + n] = (.52, s * 1.28, 1.2)
        with grp(at):
            cyl((0, -.07, 0), (0, .07, 0), .115, 24, .012, m="dark"); lz([(.0, .06, .055, .015), (.30, .05, .05, .015)], "shell", .012); cyl((0, 0, .25), (0, 0, .95), .042, 16, m="gun")
            if s > 0: [(box((0, 0, q), (.44 - .05 * k, .035, .035), .008, m="steel"), box((0, 0, q), (.07, .08, .08), .01, m="dark")) for k, q in enumerate((.42, .60, .78))]
            else: lathe([(.30, .05), (.32, .085), (.70, .085), (.74, .05)], "rubber", 20); lathe([(.50, .084), (.50, .092), (.54, .092), (.54, .084)], "EmitCoil", 20)
        A.append(part("Ant_" + n))
        with grp(at):
            cyl((0, 0, .45), (0, 0, 1.42), .024, 12, m="steel"); lathe([(1.40, .025), (1.41, .045), (1.50, .045), (1.53, .02)], "EmitAmber" if s < 0 else "dark", 14)
            if s > 0: [box((0, 0, q), (.24 - .05 * k, .028, .028), .006, m="steel") for k, q in enumerate((1.30, 1.38))]
        A.append(part("Tip_" + n))
    box((.86, 0, .16), (.30, .30, .12), .02, m="gun"); [box((1.05, y, .16), (.12, .05, .05), .006, m="copper") for y in (-.08, 0, .08)]; box((.985, 0, .16), (.04, .34, .16), .012, m="orange"); Pl = part("Plug"); fold = 89 + math.degrees(LE); cl = 150; wing = lambda s, K: tilt(up, [(t, s * v) for t, v in K])
    M = dict(Deploy=clip(2.0, dict(Screen_Mid=dict(rot=rY([(0, -fold)] + go(.10, .70, -fold, 0, .05))), Screen_L=wing(1, [(0, cl), (.62, cl), (1.02, -6), (1.12, 2), (1.2, 0)]), Screen_R=wing(-1, [(0, cl), (.78, cl), (1.18, -6), (1.28, 2), (1.36, 0)]), Ant_L=dict(rot=rY([(0, -90)] + go(.95, 1.35, -90, 0, .08))), Ant_R=dict(rot=rY([(0, -90)] + go(1.10, 1.50, -90, 0, .08))), Tip_L=dict(pos=pZ([(0, -.40), (1.40, -.40), (1.66, .02), (1.72, 0)])), Tip_R=dict(pos=pZ([(0, -.62), (1.55, -.62), (1.82, .02), (1.88, 0)]))), [(.08, "thud"), (.75, "thud"), (1.90, "beep")]),
             Use=clip(2.2, dict(Plug=dict(pos=pX([(.05, 0), (.22, -.06), (.42, .12), (.48, .10), (1.8, .10), (2.1, 0)])), Ant_L=dict(rot=rY([(0, 0), (.5, 16), (1.0, -14), (1.5, 9), (2.0, 0)])), Ant_R=dict(rot=rY([(.2, 0), (.8, -10), (1.4, 6), (2.0, 0)])), Screen_Mid=dict(rot=rY([(.40, 0), (.48, 1.6), (.60, 0)]))), [(.42, "thud"), (.7, "beep"), (1.0, "beep"), (1.3, "beep"), (1.7, "flash")]),
             Idle=clip(4.0, dict(Ant_L=dict(rot=rY([(0, 0), (1.2, 7), (2.6, -6), (4, 0)])), Tip_R=dict(pos=pZ([(0, 0), (2, -.05), (4, 0)]))), (), True))
    return [F, Sc] + W + A + [Pl], dict(pivots=dict(Plug=(.9, 0, .16), **piv), parent=dict(Screen_L="Screen_Mid", Screen_R="Screen_Mid", Tip_L="Ant_L", Tip_R="Ant_R"), apart=dict(Screen_Mid=(3, 0, 0), Screen_L=(6, 0, 0), Screen_R=(6, 0, 0), Ant_L=(0, 2, 0), Ant_R=(0, -2, 0), Tip_L=(0, 4, 0), Tip_R=(0, -4, 0), Plug=(3, 0, -2)), points=dict(Fx=(1.12, 0, .16), HandL=(-.12, 1.12, .28), Screen=tuple(MS @ Vector((-.02, 0, .66))), Sight=(-2.6, 0, 1.55))), M

def tool_binocular():
    """전술 쌍안경: 굵은 대물 통 둘, 튀어 올라간 렌즈 덮개, 돌아가는 조절링. 밑에 짧은 손잡이."""
    z, w = .70, .43; lx([(-.40, .17, -.02, .34, .03, .03), (.52, .17, -.02, .34, .03, .03)], "dark", .015); grip(0, .02, .95, .20); box((.30, 0, -.05), (.12, .13, .12), .025, m="orange")
    lx([(-.62, .26, .42, .92, .08, .06), (-.40, .34, .30, 1.04, .12, .08), (.40, .34, .28, 1.06, .14, .08), (.74, .24, .40, .96, .10, .08)], "shell", .02)
    for s in (-1, 1):
        y = s * w; LX([(-.72, .20), (-.68, .25), (-.52, .27), (-.40, .34), (.12, .35), (.16, .31), (.40, .31), (.42, .28), (.40, .24), (-.72, .15)], "dark", z, 36, y); ribs_ = [(-.98, .15), (-.97, .21)] + [(-.95 + .05 * k, .225 if k % 2 else .205) for k in range(6)] + [(-.68, .20), (-.68, .13), (-.90, .13)]; LX(ribs_, "rubber", z, 28, y); cyl((-.90, y, z), (-.88, y, z), .135, 24, m="Glass")
        c = LX([(-.46, .36), (-.42, .385), (.02, .39), (.06, .36), (.06, .33), (-.46, .33)], "shell", z, 36, y); cut(c, [box((-.2, s * (w - .35), z), (1, .36, 2), 0)]); soft(c, .006); [bo((-.36 + .32 * k, y + s * .355 * math.cos(a), z + .355 * math.sin(a)), (0, s * math.cos(a), math.sin(a)), .028) for k in (0, 1) for a in (-.7, .7)]; box((-.20, s * (w + .388), z), (.26, .014, .05), .002, m="hazard")
        loopz = [(-.50, s * (w + .30), z - .14), (-.52, s * (w + .56), z - .12), (-.10, s * (w + .66), z - .10), (.36, s * (w + .54), z - .12), (.34, s * (w + .27), z - .14)]; hose(loopz, .045, "fabric")
    box((.10, 0, 1.10), (.62, .34, .14), .03, m="dark"); lx([(.02, .13, 1.10, 1.30, .04, .02), (.56, .13, 1.10, 1.30, .04, .02)], "gun", .015); lens((.57, 0, 1.20), .070); box((-.02, 0, 1.24), (.05, .14, .07), .01, m="rubber"); lens((.76, 0, .62), .085, 1, "EmitCoil"); [box((-.10 + .10 * k, s * .29, 1.055), (.06, .06, .03), .008, m="rubber") for k in range(3) for s in (-1, 1)]; box((-.625, 0, .66), (.03, .30, .16), .01, m="dark"); led(-.643, -.09, .66, (.010, .035, .08), 4, .06, (0, 1, 0))
    F = part("Frame"); lathe([(-.17, .10), (-.15, .15)] + [(-.13 + .26 * k / 10, .155 if k % 2 else .140) for k in range(11)] + [(.15, .15), (.17, .10)], "gun", 24, (-.32, 0, 1.12), (0, 1, 0)); box((-.32, 0, 1.268), (.05, .10, .02), .003, m="orange"); Wh = part("Wheel"); P = []; piv = dict(Wheel=(-.32, 0, 1.12)); par = {}
    for s, n in ((1, "L"), (-1, "R")):
        y = s * w; LX([(.10, .22), (.10, .265), (.44, .27), (.52, .30), (.70, .39), (1.22, .40), (1.28, .37), (1.28, .325), (1.06, .30), (.70, .29), (.60, .22)], "gun", z, 40, y); LX([(.84, .385), (.86, .418), (1.12, .418), (1.14, .385)], "shell", z, 40, y, True); LX([(1.0, .31), (1.09, .305), (1.125, .24), (1.145, .14), (1.150, .03)], "optic", z, 36, y); LX([(1.10, .292), (1.10, .312), (1.115, .312), (1.115, .292)], "EmitCoil", z, 36, y)
        [box((1.25, y + q * .09, z + .42), (.16, .05, .12), .012, m="gun") for q in (-1, 1)]; P.append(part("Tube_" + n)); piv["Tube_" + n] = (.6, y, z)
        LX([(.44, .30), (.45, .35)] + [(.47 + .02 * k, .375 if k % 2 else .345) for k in range(9)] + [(.65, .35), (.66, .30), (.66, .27), (.44, .27)], "rubber", z, 40, y); box((.55, y, z + .375), (.14, .05, .02), .003, m="hazard"); P.append(part("Ring_" + n)); piv["Ring_" + n] = (.55, y, z); hy = Vector((1.25, y, z + .46))
        with grp(Matrix.Translation(hy) @ Matrix.Rotation(math.radians(-118), 4, "Y") @ Matrix.Translation(-hy)):
            LX([(1.295, .30), (1.295, .385), (1.33, .39), (1.38, .34), (1.39, .10)], "shell", z, 36, y); box((1.32, y, z + .42), (.10, .11, .16), .012, m="gun"); LX([(1.37, .24), (1.40, .24), (1.42, .19)], "dark", z, 28, y); box((1.33, y, z - .40), (.06, .13, .07), .012, m="rubber"); cyl((1.25, y - .15, z + .46), (1.25, y + .15, z + .46), .035, 14, m="steel")
        P.append(part("Cover_" + n)); piv["Cover_" + n] = tuple(hy); par["Cover_" + n] = "Tube_" + n
    zm = [(0, 0), (.15, 0), (.75, .16), (.95, .13), (1.1, .14), (1.9, .14), (2.3, 0)]
    M = dict(Deploy=clip(1.4, dict(Cover_L=dict(rot=rY([(0, 118), (.10, 118), (.36, -10), (.46, 5), (.56, 0)])), Cover_R=dict(rot=rY([(0, 118), (.24, 118), (.50, -10), (.60, 5), (.70, 0)])), Tube_L=dict(pos=pX([(0, -.14), (.45, -.14), (.95, .015), (1.05, 0)])), Tube_R=dict(pos=pX([(0, -.14), (.55, -.14), (1.05, .015), (1.15, 0)])), Wheel=dict(rot=rY([(.45, 0), (1.1, 220)]))), [(.12, "thud"), (.26, "thud"), (1.2, "beep")]),
             Use=clip(2.4, dict(Ring_L=dict(rot=rX([(.1, 0), (.8, 130), (1.0, 112), (1.2, 118), (1.8, 118), (2.3, 0)])), Ring_R=dict(rot=rX([(.18, 0), (.9, -130), (1.1, -112), (1.3, -118), (1.8, -118), (2.35, 0)])), Tube_L=dict(pos=pX(zm)), Tube_R=dict(pos=pX([(0, 0)] + [(t + .06, v) for t, v in zm[1:]])), Wheel=dict(rot=rY([(.1, 0), (.9, 300), (1.2, 270), (1.8, 270), (2.3, 0)])), Cover_L=dict(rot=rY([(.15, 0), (.4, 3), (.8, -2), (1, 0)])), Cover_R=dict(rot=rY([(.2, 0), (.45, 3), (.85, -2), (1.05, 0)]))), [(1.0, "beep"), (1.4, "beep")]))
    return [F, Wh] + P, dict(pivots=piv, parent=par, apart={o.name: (3 + 2 * k, 0, 0) for k, o in enumerate(P)}, points=dict(Fx=(.79, 0, .62), HandL=(-.10, w + .40, z), Sight=(-1.4, 0, z), Screen=(-.9, -w, z))), M

def tool_shovel():
    """접이삽: 오목한 날이 자루를 감싸며 접히고 자루가 늘어난다. 한쪽 날은 톱니."""
    lz([(-1.50, .16, .13, .05), (-1.42, .18, .15, .05), (-.02, .17, .15, .05), (.04, .15, .13, .05)], "gun", .015); lz([(-1.08, .205, .17, .06), (-.14, .20, .17, .06)], "rubber", .02); [lz([(q - .03, .222, .184, .06), (q + .03, .222, .184, .06)], "fabric", .01) for q in np.linspace(-1.0, -.22, 8)]
    lz([(-1.40, .215, .18, .06), (-1.16, .215, .18, .06)], "shell", .015); box((0, -.182, -1.28), (.20, .012, .05), .002, m="hazard")
    h = prism([(-.12, -1.44), (.12, -1.44), (.20, -1.62), (.46, -1.74), (.50, -2.02), (.42, -2.12), (-.42, -2.12), (-.50, -2.02), (-.46, -1.74), (-.20, -1.62)], -.09, .09, "gun", .025); cut(h, [prism([(-.14, -1.70), (.14, -1.70), (.34, -1.80), (.36, -1.94), (-.36, -1.94), (-.34, -1.80)], -1, 1, "gun", .02)]); soft(h, .008); cyl((0, -.36, -2.03), (0, .36, -2.03), .105, 20, .02, m="rubber")
    F = part("Frame")
    lathe([(.02, .15), (.04, .215), (.10, .225), (.26, .225), (.32, .20), (.34, .13)], "shell", 28); [box((.222 * math.cos(t), .222 * math.sin(t), .18), (.035, .05, .15), .01, (0, 0, t), m="dark") for t in np.arange(8) * PI / 4]; lathe([(.265, .2235), (.265, .2275), (.285, .2255), (.285, .21)], "EmitCoil", 28); Co = part("Collar")
    b = lz([(-.12, .10, .075, .03), (1.52, .10, .075, .03)], "steel", .012); [box((.098, 0, q), (.02, .06, .05), .004, m="dark") for q in np.arange(.50, 1.35, .16)]                                                                        # 늘어나는 안 자루
    lz([(1.36, .13, .13, .04), (1.44, .16, .17, .05), (1.62, .16, .17, .05), (1.68, .13, .14, .04)], "shell", .015); hx, hz = .27, 1.70
    [poly([(-.10, 1.58), (.14, 1.52), (.36, 1.60), (.38, 1.76), (.27, 1.82), (.14, 1.80), (-.06, 1.70)], *sorted((s * .115, s * .19)), .015, m="gun") for s in (-1, 1)]; cyl((hx, -.24, hz), (hx, .24, hz), .06, 16, .008, m="steel"); [cyl((hx, s * .235, hz), (hx, s * .262, hz), .085, 6, .006, m="dark") for s in (-1, 1)]; S = part("Shaft")
    def blade(rows, th, m, x0, b=.004):
        N = 10; R = []
        for q, w, c in rows: Y = [(-1 + 2 * k / N) for k in range(N + 1)]; R.append([(x0 + c * (y * y) - c * .35 + .03 * math.sin(q * 1.3), y * w, hz + q) for y in Y] + [(x0 + th + c * (y * y) - c * .35 + .03 * math.sin(q * 1.3), y * w, hz + q) for y in Y[::-1]])
        return loft(R, m, b)
    e = blade([(.30, .50, .17), (.40, .60, .20), (1.20, .60, .19), (1.52, .52, .16), (1.80, .34, .10), (2.02, .06, .03)], .030, "edge", hx, 0); teeth = [box((hx + .1, .625, hz + q), (.6, .10, .075), 0, (PI / 4, 0, 0)) for q in np.arange(.46, 1.26, .105)]; cut(e, teeth)
    blade([(.26, .40, .13), (.36, .52, .16), (1.18, .50, .15), (1.46, .42, .12), (1.68, .28, .08), (1.80, .12, .04)], .045, "gun", hx + .008)
    [poly([(hx - .012 + a, hz + .28), (hx + .10 + a, hz + .34), (hx + .085, hz + 1.20), (hx + .03, hz + 1.40), (hx - .005, hz + 1.20)], y - .025, y + .025, .010, m="dark") for y, a in ((-.17, 0), (.17, 0), (0, .02))]
    prism([(-.10, hz - .07), (.10, hz - .07), (.11, hz + .16), (.30, hz + .34), (.24, hz + .48), (-.24, hz + .48), (-.30, hz + .34), (-.11, hz + .16)], hx - .055, hx + .075, "shell", .015); [bo((hx + .075, y, hz + .40), X, .034) for y in (-.18, .18)]; box((hx + .08, 0, hz + .26), (.012, .05, .16), .002, m="EmitCoil"); B = part("Blade")
    dn = -1.18
    M = dict(Deploy=clip(1.5, dict(Collar=dict(rot=rZ([(0, 0), (.14, -60), (.60, -60), (1.18, -60), (1.34, 8), (1.42, 0)])), Shaft=dict(pos=pZ([(0, dn), (.14, dn), (.50, .05), (.58, -.02), (.64, 0)])), Blade=dict(rot=rY([(0, 180), (.46, 180), (.98, -5), (1.08, 2.5), (1.16, 0)]))), [(.5, "thud"), (1.0, "thud"), (1.36, "beep")]),
             Use=clip(1.2, dict(Blade=dict(rot=rY([(0, 0), (.18, -4), (.30, 5)] + [(.36 + .06 * k, 2.2 * (-1) ** k * (1 - k / 9)) for k in range(8)] + [(.95, 0)])), Shaft=dict(pos=pZ([(0, 0), (.18, .03), (.30, -.05), (.42, .01), (.55, 0)])), Collar=dict(rot=rZ([(0, 0), (.26, 0), (.34, 6), (.5, 0)]))), [(.30, "spark"), (.42, "thud")]))
    return [F, Co, S, B], dict(pivots=dict(Collar=(0, 0, .18), Shaft=(0, 0, 0), Blade=(hx, 0, hz)), parent=dict(Blade="Shaft"), apart=dict(Collar=(0, 2, 0), Shaft=(3, 0, 0), Blade=(6, 0, 0)), points=dict(Fx=(hx, 0, hz + 2.0), Muzzle=(hx, 0, hz + 2.02), HandL=(0, 0, -2.03))), M

def tool_breaker():
    """유압 벌림기: 굵은 유압통이 가로대를 밀고 당기고, 넓은 두 턱이 좌우로 벌어진다."""
    z = .74; LX([(-1.16, .20), (-1.12, .34), (-.98, .38), (-.80, .38), (-.78, .33), (.52, .33), (.54, .40), (.74, .40), (.78, .34), (.78, .13), (.4, .13)], "gun", z, 40); cyl((-1.18, 0, z), (-1.0, 0, z), .21, 28, .02, m="dark"); base(-.62, .98, .17, .40); lx([(-.62, .22, .20, .50, .04, .03), (.70, .22, .20, .50, .04, .03)], "dark", .02)
    c = LX([(-.74, .40), (-.70, .43), (.40, .43), (.46, .39), (.46, .33), (-.74, .33)], "shell", z, 40); cut(c, [box((-.14, s * .5, z + .02), (.72, .36, .26), .03) for s in (-1, 1)] + [box((-.14, 0, z - .5), (3, .4, .4), 0)]); soft(c, .008); [box((-.40 + .14 * k, s * .335, z + .02), (.05, .03, .20), .006, m="dark") for k in range(5) for s in (-1, 1)]; LX([(.56, .399), (.56, .412), (.64, .412), (.64, .399)], "hazard", z, 40)
    for s in (-1, 1):                                                                                                   # 턱을 잡는 위아래 두꺼운 판
        slab([(.50, -.30), (.74, -.44), (1.20, -.46), (1.78, -.44), (1.98, -.30), (2.02, 0), (1.98, .30), (1.78, .44), (1.20, .46), (.74, .44), (.50, .30)], *sorted((z + s * .20, z + s * .32)), "shell", .02); slab([(.90, -.24), (1.30, -.28), (1.42, -.14), (1.42, .14), (1.30, .28), (.90, .24)], *sorted((z + s * .315, z + s * .345)), "dark", .01)
        for y in (-.26, .26): cyl((1.75, y, z + s * .30), (1.75, y, z + s * .37), .13, 24, .012, m="gun"); cyl((1.75, y, z + s * .36), (1.75, y, z + s * .40), .075, 6, .006, m="steel")
    [cyl((1.75, y, z - .3), (1.75, y, z + .3), .075, 20, m="steel") for y in (-.26, .26)]
    [poly([(x, 1.08), (x + .16, 1.08), (x + .16 + d, 1.62), (x + d, 1.62)], -.08, .08, .02, m="gun") for x, d in ((.14, .10), (1.00, -.10))]; cyl((.20, 0, 1.56), (1.10, 0, 1.56), .095, 24, .02, m="gun"); lathe([(.36, .10)] + [(.36 + .58 * k / 14, .145 if k % 2 else .125) for k in range(1, 14)] + [(.94, .10)], "rubber", 24, (0, 0, 1.56), X)
    lx([(-.62, .20, 1.06, 1.30, .06, .03), (-.10, .20, 1.06, 1.34, .06, .03)], "paint2", .02); cyl((-.62, 0, 1.20), (-.68, 0, 1.20), .13, 24, .01, m="dark"); cyl((-.67, 0, 1.20), (-.685, 0, 1.20), .105, 24, m="white"); led(-.40, .0, 1.335, (.05, .16, .02), 3, .10)
    [hose([(-.24, s * .16, 1.24), (.06, s * .40, 1.22), (.44, s * .52, 1.02), (.66, s * .43, .80)], .045) for s in (-1, 1)]; [LX([(.60, .05), (.62, .07), (.70, .07), (.72, .05)], "steel", .80, 14, s * .43) for s in (-1, 1)]; F = part("Frame"); Tr = trig(); bat(0); Bt = part("Magazine")
    box((-.692, 0, 1.235), (.010, .018, .10), .002, m="orange"); cyl((-.685, 0, 1.20), (-.70, 0, 1.20), .02, 10, m="dark"); Ne = part("Needle"); th0 = 13; Lk, cy, lug = .62, .50, (.15, .31); pv = Vector((1.75, .26))
    def kin(th): a = math.radians(th); u = Vector((pv.x + lug[0] * math.cos(a) - lug[1] * math.sin(a), pv.y + lug[0] * math.sin(a) + lug[1] * math.cos(a))); x = u.x - math.sqrt(Lk ** 2 - (u.y - cy) ** 2); return x, math.degrees(math.atan2(u.y - cy, u.x - x))
    x0, l0 = kin(th0); cyl((.10, 0, z), (x0, 0, z), .115, 28, m="steel"); slab([(x0 - .12, -.62), (x0 + .02, -.62), (x0 + .09, -.52), (x0 + .09, .52), (x0 + .02, .62), (x0 - .12, .62), (x0 - .16, .40), (x0 - .16, -.40)], z - .075, z + .075, "gun", .015); cyl((x0 - .20, 0, z), (x0 + .12, 0, z), .17, 6, .012, m="dark"); [cyl((x0, s * cy, z - .19), (x0, s * cy, z + .19), .05, 14, m="steel") for s in (-1, 1)]; Cr = part("Cross"); L = []; piv = dict(Trigger=(.52, 0, 0), Magazine=(0, 0, -1.03), Needle=(-.69, 0, 1.20), Cross=(x0, 0, z)); par = {}
    for s, n in ((1, "L"), (-1, "R")):
        with grp(Matrix.Translation((x0, s * cy, z)) @ Matrix.Rotation(math.radians(s * l0), 4, "Z")):
            [slab([(-.07, -.05), (0, -.085), (Lk, -.085), (Lk + .07, -.05), (Lk + .07, .05), (Lk, .085), (0, .085), (-.07, .05)], *sorted((q * .085, q * .15)), "paint2", .012) for q in (-1, 1)]; cyl((Lk, 0, -.18), (Lk, 0, .18), .045, 14, m="steel")
        L.append(part("Link_" + n)); piv["Link_" + n] = (x0, s * cy, z); par["Link_" + n] = "Cross"
        with grp(Matrix.Translation((pv.x, s * pv.y, z)) @ Matrix.Rotation(math.radians(s * th0), 4, "Z")):
            f = lambda P: [(x, s * y) for x, y in P]
            slab(f([(-.14, -.12), (.10, -.24), (1.95, -.245), (2.06, -.20), (2.02, -.10), (1.30, .16), (.62, .26), (.22, .20), (-.06, .16), (-.16, .04)]), -.165, .165, "gun", .025); slab(f([(-.02, .06), (.24, .10), (.25, .32), (.18, .40), (.10, .39), (.04, .30)]), -.07, .07, "gun", .012)
            [slab(f([(.34, -.12), (1.40, -.14), (1.52, -.10), (1.20, .06), (.64, .15), (.38, .12)]), *sorted((q * .16, q * .195)), "shell", .012) for q in (-1, 1)]; [slab(f([(1.62, -.20), (1.86, -.20), (1.92, -.15), (1.62, -.05)]), *sorted((q * .16, q * .172)), "hazard", .003) for q in (-1, 1)]
            [box((x, s * -.238, 0), (.07, .05, .30), .012, m="edge") for x in np.arange(.40, 1.95, .125)]; loft([[(1.93, s * -.235, -.14), (1.93, s * -.09, -.14), (1.93, s * -.09, .14), (1.93, s * -.235, .14)], [(2.16, s * -.23, -.10), (2.16, s * -.19, -.10), (2.16, s * -.19, .10), (2.16, s * -.23, .10)]], "edge", .006); [bo((x, s * y, .195), (0, 0, 1), .032) for x, y in ((.50, 0), (1.22, -.05))]
        L.append(part("Jaw_" + n)); piv["Jaw_" + n] = (pv.x, s * pv.y, z)
    K = [(0, 0), (.10, 0), (.55, 9), (.70, 8.5), (1.35, 33), (1.42, 32), (1.75, 32), (2.45, -9), (2.55, -8), (2.62, -8), (2.9, 0)]; sy = lambda s, v: (0, 0, s * v)
    tr = {f"Jaw_{n}": dict(rot=fn(K, lambda v, s=s: sy(s, v)), ease="linear") for s, n in ((1, "L"), (-1, "R"))} | {f"Link_{n}": dict(rot=fn(K, lambda v, s=s: sy(s, kin(th0 + v)[1] - l0)), ease="linear") for s, n in ((1, "L"), (-1, "R"))}
    M = dict(Use=clip(3.0, dict(Trigger=PULL(0, 1.4), Cross=dict(pos=fn(K, lambda v: (kin(th0 + v)[0] - x0, 0, 0)), ease="linear"), Needle=dict(rot=rX([(0, 0), (.3, 60), (.55, 110), (.70, 150), (1.3, 215), (1.45, 200), (1.8, 60), (2.4, 90), (2.9, 0)])), **tr), [(.06, "steam"), (.60, "spark"), (1.35, "thud"), (1.8, "steam"), (2.5, "thud")]),
             Idle=clip(2.0, dict(Needle=dict(rot=rX([(0, 0), (.4, 5), (.9, -2), (1.5, 4), (2, 0)]))), (), True))
    return [F, Tr, Bt, Ne, Cr] + L, dict(pivots=piv, parent=par, apart=dict(Magazine=(0, 0, -2), Cross=(0, 0, 4), Needle=(-2, 0, 0), **{o.name: (3 + 3 * k, 0, 0) for k, o in enumerate(L)}), points=dict(Fx=(3.6, 0, z), Muzzle=(3.8, 0, z), HandL=(.65, 0, 1.56), MagOut=(0, 0, -1.6), Sight=(-1.9, 0, 1.95))), M

def tool_injector():
    """치료 주입기: 약병 다섯이 든 회전 약실, 뒤에서 미는 누름대, 앞의 굵은 바늘과 보호통. 흰 의료 장비."""
    za, r_ = .86, .27; zc = za - r_; base(-.44, .92, .15, .16, .98, .32); lx([(-.60, .16, .10, .34, .04, .04), (-.40, .20, .06, .40, .05, .04), (1.10, .20, .06, .34, .05, .04), (1.24, .14, .10, .28, .04, .04)], "white", .018)
    lx([(-.62, .20, .28, 1.06, .10, .05), (-.52, .30, .14, 1.16, .14, .06), (-.10, .32, .12, 1.16, .14, .06), (.02, .29, .16, 1.10, .12, .06)], "white", .02); lx([(.98, .29, .16, 1.10, .12, .06), (1.06, .32, .14, 1.16, .14, .06), (1.26, .28, .20, 1.10, .14, .08), (1.40, .17, .60, 1.04, .10, .08)], "white", .02)
    lx([(-.40, .11, 1.12, 1.26, .04, .02), (1.18, .11, 1.12, 1.26, .04, .02)], "dark", .015); side([(-.46, .60), (-.12, .60), (-.12, .82), (-.46, .82)], .305, .025, "leafg", .008)
    for s in (-1, 1): box((-.29, s * .335, .71), (.18, .012, .055), .002, m="white"); box((-.29, s * .335, .71), (.055, .012, .18), .002, m="white"); bo((-.42, s * .32, .30), (0, s, 0), .032); bo((1.14, s * .32, .30), (0, s, 0), .032); box((1.14, s * .322, .70), (.06, .012, .26), .002, m="leafg")
    LX([(1.38, .15), (1.42, .185), (1.52, .185), (1.56, .15), (1.56, .10), (1.38, .10)], "gun", za, 28); [box((-.625, 0, .46 + .09 * k), (.03, .20, .05), .004, m="EmitGreen" if k < 3 else "dark") for k in range(4)]; cyl((-.12, 0, zc), (1.08, 0, zc), .06, 16, m="steel"); led(.10, 0, 1.262, (.05, .10, .012), 4, .16, m="EmitCoil"); hose([(1.16, .20, 1.10), (.6, .37, 1.18), (-.10, .33, 1.12), (-.36, .24, 1.05)], .028)
    F = part("Frame"); Tr = trig()
    LX([(.05, .06), (.06, .34), (.09, .37), (.15, .37), (.17, .32), (.17, .08)], "gun", zc, 40); LX([(.83, .08), (.83, .32), (.85, .37), (.91, .37), (.94, .34), (.95, .06)], "gun", zc, 40); cyl((.1, 0, zc), (.9, 0, zc), .10, 20, m="dark")
    for k in range(5):
        with grp(turn(0, zc, k * 2 * PI / 5) @ Matrix.Translation((0, 0, r_))): cyl((.15, 0, 0), (.83, 0, 0), .125, 24, m="Glass"); cyl((.22, 0, 0), (.74, 0, 0), .100, 20, m="serum"); LX([(.14, .10), (.15, .137), (.23, .137), (.24, .11)], "steel", 0, 20); LX([(.72, .11), (.74, .137), (.82, .137), (.86, .07), (.955, .05)], "steel", 0, 20); cyl((.23, 0, 0), (.27, 0, 0), .112, 20, m="rubber")
        with grp(turn(0, zc, (k + .5) * 2 * PI / 5)): box((.12, 0, .33), (.08, .10, .07), .012, m="dark"); box((.88, 0, .33), (.06, .10, .07), .012, m="dark")
    D = part("Drum"); LX([(-1.16, .10), (-1.14, .20), (-1.02, .22), (-.98, .17), (-.96, .05), (-.02, .05), (-.01, .085), (.045, .085)], "steel", za, 24); LX([(-1.165, .05), (-1.15, .13), (-1.14, .13)], "leafg", za, 24); [LX([(x, .049), (x, .062), (x + .02, .062), (x + .02, .049)], "dark", za, 16) for x in (-.88, -.80, -.72, -.64)]; Pu = part("Plunger")
    LX([(1.30, .05), (1.44, .085), (1.70, .085), (1.76, .05), (1.80, .032), (2.30, .028), (2.42, .004)], "steel", za, 18); LX([(1.60, .084), (1.60, .092), (1.66, .092), (1.66, .084)], "EmitGreen", za, 18); N = part("Needle"); LX([(1.44, .105), (1.44, .145), (1.98, .145), (2.02, .17), (2.10, .17), (2.13, .14), (2.13, .105)], "Glass", za, 28); LX([(2.0, .148), (2.02, .18), (2.10, .18), (2.13, .15), (2.13, .10), (2.0, .11)], "rubber", za, 28); [LX([(x, .143), (x, .156), (x + .03, .156), (x + .03, .143)], "gun", za, 24) for x in (1.60, 1.80)]; Sh = part("Shroud")
    M = dict(Use=clip(2.2, dict(Trigger=PULL(.55, 1.5), Drum=dict(rot=rX([(0, 0), (.08, -5), (.36, 78), (.44, 70), (.50, 72), (2.2, 72)])), Plunger=dict(pos=pX([(0, 0), (.06, -.05), (.62, -.05), (.90, .04), (1.45, .55), (1.62, .55), (2.05, 0)])), Needle=dict(pos=pX([(.58, 0), (.72, .22), (.78, .20), (1.62, .20), (1.86, 0)])), Shroud=dict(pos=pX([(.55, 0), (.72, -.36), (1.60, -.36), (1.86, .02), (1.94, 0)]))), [(.46, "thud"), (.74, "thud"), (.95, "steam"), (1.5, "beep")]),
             Deploy=clip(1.0, dict(Needle=dict(pos=pX([(0, -.48), (.30, -.48), (.62, .02), (.70, 0)])), Shroud=dict(pos=pX([(0, -.46), (.12, -.46), (.46, .02), (.54, 0)])), Plunger=dict(pos=pX([(0, .55), (.40, .55), (.80, -.02), (.90, 0)]))), [(.5, "thud"), (.92, "beep")]))
    return [F, Tr, D, Pu, N, Sh], dict(pivots=dict(Trigger=(.52, 0, 0), Drum=(.5, 0, zc), Plunger=(-1, 0, za), Needle=(1.5, 0, za), Shroud=(1.8, 0, za)), apart=dict(Drum=(0, 4, 0), Plunger=(-3, 0, 0), Needle=(4, 0, 0), Shroud=(8, 0, 0)), points=dict(Fx=(2.45, 0, za), Muzzle=(2.42, 0, za), HandL=(1.05, .20, .10), Sight=(-2.0, 0, 1.45))), M

def tool_medbeam():
    """원격 치료기: 꽃잎처럼 펴지는 접시, 가운데 치료 방출구, 등에 진 두 약액통."""
    z = .80; lx([(-1.10, .30, .34, .96, .10, .10), (-.86, .42, .18, 1.06, .16, .12), (.30, .44, .14, 1.10, .20, .14), (1.00, .36, .26, 1.16, .20, .16), (1.24, .26, .46, 1.10, .16, .16)], "white", .025); base(-.50, .98)
    side([(-.76, .28), (.34, .24), (.52, .40), (.34, .56), (-.68, .56), (-.80, .44)], .425, .035, "dark"); [bos(x, .42, .455, .036) for x in (-.62, .32)]; [box((-.14, s * .468, .41), (.22, .012, .065), .002, m="leafg") for s in (-1, 1)]; [box((-.14, s * .468, .41), (.065, .012, .22), .002, m="leafg") for s in (-1, 1)]
    lx([(-1.00, .34, 1.00, 1.14, .04, .02), (.24, .34, 1.02, 1.16, .04, .02)], "dark", .02); P = []; piv = dict(Trigger=(.52, 0, 0)); par = {}
    for s in (-1, 1):                                                                                                   # 약액통 둘
        y, q = s * .29, 1.30; cyl((-1.02, y, q), (.12, y, q), .225, 32, m="Glass"); cyl((-1.0, y, q), (.10, y, q), .180, 28, m="serum"); LX([(-1.20, .10), (-1.16, .20), (-1.10, .255), (-.98, .255), (-.96, .21)], "gun", q, 32, y); LX([(.08, .21), (.10, .255), (.22, .255), (.30, .18), (.34, .10)], "gun", q, 32, y); [LX([(x, .224), (x, .245), (x + .05, .245), (x + .05, .224)], "steel", q, 28, y) for x in (-.62, -.24)]; hose([(.30, y, q), (.56, y, 1.32), (.86, y * .7, 1.22), (1.10, y * .6, 1.06)], .050)
    LX([(1.18, .30), (1.24, .37), (1.40, .37), (1.46, .33), (1.46, .20)], "gun", z, 36); LX([(1.29, .368), (1.29, .382), (1.35, .382), (1.35, .368)], "EmitGreen", z, 36); TS = [PI / 3 * k for k in range(6)]
    for t in TS:
        with grp(turn(1.44, z, t)): [box((0, q * .10, .27), (.14, .04, .14), .012, m="dark") for q in (-1, 1)]
    poly([(.66, .30), (1.02, .34), (1.06, -.06), (1.02, -.62), (.86, -.70), (.76, -.64), (.80, -.06)], -.12, .12, .035, m="dark"); [box((.92 - .006 * k, 0, -.02 - .10 * k), (.31 - .012 * k, .262, .04), .012, m="rubber") for k in range(6)]                              # 앞 손잡이
    box((-1.10, 0, .66), (.04, .34, .26), .012, m="dark"); led(-1.125, -.10, .66, (.012, .05, .14), 4, .067, (0, 1, 0), "EmitGreen"); F = part("Frame"); Tr = trig()
    for s, n in ((1, "L"), (-1, "R")): y = s * .29; LX([(-.95, .10), (-.95, .206), (-.86, .206), (-.86, .184), (-.90, .184), (-.90, .10)], "rubber", 1.30, 28, y); LX([(-.915, .205), (-.915, .212), (-.895, .212), (-.895, .205)], "EmitGreen", 1.30, 28, y); P.append(part("Piston_" + n)); piv["Piston_" + n] = (-.9, y, 1.30)
    LX([(1.20, .10), (1.46, .10), (1.48, .15), (1.60, .15), (1.62, .07), (1.90, .06)], "steel", z, 24); LX([(1.70, .06), (1.72, .10), (1.76, .10), (1.78, .06)], "gun", z, 24); ball((1.98, 0, z), .095, m="EmitGreen")
    for k in range(3):
        with grp(turn(0, z, k * 2 * PI / 3 + PI / 6)): poly([(1.80, .05), (1.88, .07), (2.02, .135), (2.08, .10), (2.10, .115), (2.03, .175), (1.86, .11), (1.80, .10)], -.022, .022, .006, m="gun")
    E = part("Emitter"); LX([(1.62, .25), (1.62, .30), (1.70, .30), (1.70, .25)], "gun", z, 36); LX([(1.70, .262), (1.712, .262), (1.712, .288), (1.70, .288)], "EmitGreen", z, 36)
    for k in range(3):
        with grp(turn(1.66, z, k * 2 * PI / 3)): box((0, 0, .175), (.05, .05, .17), .008, m="gun"); box((0, 0, .31), (.11, .13, .05), .01, m="shell")
    LX([(1.63, .075), (1.63, .11), (1.69, .11), (1.69, .075)], "gun", z, 24); Ha = part("Halo")
    for k, t in enumerate(TS):
        with grp(turn(1.44, z, t) @ Matrix.Translation((0, 0, .30)) @ Matrix.Rotation(math.radians(-56), 4, "Y")):
            pl = lambda rows, m, h, th, b: loft([[(x, -w, c - e + h), (x, -w * .4, c + h), (x, w * .4, c + h), (x, w, c - e + h), (x, w, c - e + h + th), (x, w * .4, c + h + th), (x, -w * .4, c + h + th), (x, -w, c - e + h + th)] for x, w, c, e in rows], m, b)
            R = [(.03, .10, .00, .02), (.22, .20, .035, .04), (.52, .255, .05, .05), (.74, .21, .02, .04), (.88, .10, -.04, .015)]; pl(R, "white", 0, .045, .010); pl([(x, w * .72, c, e * .6) for x, w, c, e in R[1:4]], "gun", -.014, .02, .004); box((.44, 0, .024), (.34, .05, .014), .002, m="EmitGreen"); pl([(x, w * .55, c, e * .4) for x, w, c, e in R[1:4]], "leafg" if k % 2 == 0 else "dark", .040, .022, .006); cyl((0, -.13, 0), (0, .13, 0), .045, 14, m="steel"); box((.04, 0, .02), (.12, .13, .07), .012, m="gun")
        P.append(part(f"Petal_{k}")); piv[f"Petal_{k}"] = tuple(Vector((1.44, 0, z)) + out_(t, .30))
    pet = lambda f: {f"Petal_{k}": tilt(tan_(t), f(k)) for k, t in enumerate(TS)}; order = [0, 3, 1, 4, 2, 5]
    M = dict(Deploy=clip(1.5, dict(Emitter=dict(pos=pX([(0, -.10), (.70, -.10), (1.10, .02), (1.20, 0)])), Halo=dict(pos=pX([(0, -.06), (.55, -.06), (.8, 0)]), rot=rX([(.5, 0), (1.4, 240)])), **pet(lambda k: [(0, 34), (.10 + .07 * order[k], 34), (.52 + .07 * order[k], -6), (.64 + .07 * order[k], 2), (.74 + .07 * order[k], 0)])), [(.12, "thud"), (1.15, "beep")]),
             Use=clip(2.4, dict(Trigger=PULL(0, 2.0), Emitter=dict(pos=pX([(0, 0), (.35, .14), (.8, .10), (1.3, .14), (1.8, .10), (2.3, 0)]), rot=rX([(0, 0), (2.4, -240)])), Halo=dict(rot=rX([(0, 0), (.4, 100), (2.0, 1300), (2.4, 1440)])), Piston_L=dict(pos=pX([(.2, 0), (1.9, .75), (2.4, 0)])), Piston_R=dict(pos=pX([(.4, 0), (2.0, .68), (2.4, 0)])), **pet(lambda k: [(0, 0), (.30, 10), (.6 + .05 * order[k], 4), (1.0 + .05 * order[k], 11), (1.5 + .05 * order[k], 4), (1.95, 9), (2.3, 0)])), [(.3, "flash"), (1.0, "beep"), (1.6, "beep")]),
             Idle=clip(3.0, dict(Halo=dict(rot=rX([(0, 0), (3, 360)]), ease="linear"), Emitter=dict(pos=pX([(0, 0), (1.5, -.02), (3, 0)]))), (), True))
    return [F, Tr, E, Ha] + P, dict(pivots=dict(Emitter=(1.5, 0, z), Halo=(1.66, 0, z), **piv), apart=dict(Emitter=(4, 0, 0), Halo=(8, 0, 0), **{o.name: (10 + 3 * k, 0, 0) if o.name[1] == "e" else (0, 6 if o.name[-1] == "L" else -6, 0) for k, o in enumerate(P)}), points=dict(Fx=(2.10, 0, z), Muzzle=(2.10, 0, z), HandL=(.90, 0, -.28), Sight=(-1.9, 0, 1.9))), M

def tool_builder():
    """건설 투사기: 세 갈래 넓은 투사 날개가 열리고 고리 둘이 엇갈려 돈다. 등에는 자재 벽돌이 든 통."""
    z = .84; b = lx([(-1.30, .26, .40, 1.00, .10, .10), (-1.05, .38, .20, 1.14, .14, .12), (.20, .44, .12, 1.22, .18, .14), (.90, .48, .22, 1.40, .26, .20), (1.26, .36, .40, 1.28, .22, .20)], "shell", .025); cut(b, [box((-.52 + .13 * k, s * .46, .60), (.06, .2, .30), 0, (0, .35, 0)) for k in range(4) for s in (-1, 1)]); soft(b, .008); base(-.56, .98)
    side([(.10, .24), (.82, .30), (1.00, .48), (.84, .72), (.24, .72), (.06, .50)], .44, .06, "paint2", .02); [bos(x, q, .505, .042) for x, q in ((.24, .38), (.80, .60))]; [mark(.52, .50, .36, .07, s, .503) for s in (-1, 1)]
    # 자재 통: 뒤로 누운 상자, 옆 창으로 벽돌이 보인다
    MH = T(-.46, 0, 1.10, 0, -.38)
    with grp(MH):
        h = lz([(-.10, .34, .25, .06), (.84, .34, .25, .06)], "shell", .02); cut(h, [box((0, 0, .5), (.52, .36, 2), 0), box((0, 0, .40), (.36, 1, .58), .02)]); soft(h, .007); lz([(.80, .37, .28, .07), (.90, .37, .28, .07), (.95, .30, .21, .06)], "dark", .015); lz([(-.14, .38, .29, .07), (.04, .38, .29, .07)], "dark", .015); [box((x, s * .255, .40), (.05, .03, .62), .008, m="gun") for x in (-.21, .21) for s in (-1, 1)]; box((0, 0, .955), (.24, .16, .03), .01, m="hazard")
    LX([(1.18, .34), (1.24, .46), (1.42, .48), (1.52, .44), (1.52, .30), (1.40, .26)], "gun", z, 42); LX([(1.33, .474), (1.33, .488), (1.38, .488), (1.38, .474)], "EmitCoil", z, 40); cyl((1.38, 0, z), (1.46, 0, z), .27, 32, m="dark"); LX([(1.44, .14), (1.47, .19), (1.54, .19), (1.56, .10), (2.02, .06)], "steel", z, 28); LX([(2.0, .06), (2.02, .10), (2.10, .10), (2.12, .07), (2.08, .05)], "gun", z, 24); cyl((2.06, 0, z), (2.105, 0, z), .055, 16, m="EmitCoil"); TS = [2 * PI / 3 * k for k in range(3)]
    for t in TS:
        with grp(turn(1.44, z, t)): [box((0, q * .17, .46), (.24, .07, .22), .018, m="gun") for q in (-1, 1)]; [cyl((0, q * .20, .50), (0, q * .235, .50), .07, 6, .006, m="steel") for q in (-1, 1)]
    poly([(.98, .34), (1.30, .42), (1.34, .10), (1.30, -.48), (1.14, -.56), (1.04, -.50), (1.08, .08)], -.12, .12, .035, m="dark"); [box((1.20 - .004 * k, 0, .08 - .10 * k), (.29 - .010 * k, .262, .04), .012, m="rubber") for k in range(6)]
    prism(cham(-.30, .30, 1.36, 1.80, .08), .52, .62, "shell", .02); box((.515, 0, 1.58), (.012, .48, .32), .004, m="scrn"); [box((.505, y, q), s_, 0, m=m) for y, q, s_, m in ((0, 1.47, (.006, .30, .012), "EmitCoil"), (-.10, 1.53, (.006, .08, .10), "EmitCoil"), (.02, 1.56, (.006, .08, .16), "EmitCoil"), (.14, 1.52, (.006, .08, .08), "EmitAmber"))]; box((.58, 0, 1.34), (.14, .24, .14), .02, m="gun"); lx([(-1.50, .20, .44, .96, .08, .08), (-1.40, .27, .36, 1.02, .10, .10), (-1.26, .27, .38, 1.02, .10, .10)], "rubber", .025); [hose([(-.10, s * .30, 1.20), (.20, s * .44, 1.24), (.70, s * .42, 1.32), (1.10, s * .36, 1.18), (1.30, s * .30, 1.12)], .045) for s in (-1, 1)]; F = part("Frame"); Tr = trig()
    with grp(MH): [box((0, 0, .06 + .16 * k), (.46, .32, .135), .02, m="orange" if k % 2 else "tan") for k in range(5)]
    St = part("Stack"); up = (MH.to_3x3() @ Vector((0, 0, 1))).normalized(); L = []; piv = {}
    for nm, x, R, n, m in (("Ring_A", 1.68, .34, 6, "shell"), ("Ring_B", 1.90, .23, 4, "gun")):
        LX([(x - .045, R - .05), (x - .045, R), (x + .045, R), (x + .045, R - .05)], "gun", z, 40); LX([(x + .044, R - .036), (x + .054, R - .036), (x + .054, R - .014), (x + .044, R - .014)], "EmitCoil", z, 36); LX([(x - .04, .055), (x - .04, .12), (x + .04, .12), (x + .04, .055)], "dark", z, 24)
        for k in range(n):
            with grp(turn(x, z, k * 2 * PI / n)):
                box((0, 0, R + .012), (.13, R * .42, .06), .012, m=m)
                if k % 2 == 0: box((0, 0, (R + .08) / 2), (.05, .05, R - .10), .008, m="steel")
        L.append(part(nm)); piv[nm] = (x, 0, z)
    for k, t in enumerate(TS):
        with grp(turn(1.44, z, t) @ Matrix.Translation((0, 0, .50)) @ Matrix.Rotation(math.radians(-20), 4, "Y")):
            cyl((0, -.13, 0), (0, .13, 0), .075, 16, m="steel"); lx([(-.10, .12, -.08, .09, .03, .03), (.18, .125, -.07, .12, .03, .03), (.34, .24, -.02, .12, .04, .03)], "gun", .015); f = lx([(.26, .26, -.03, .11, .04, .03), (.50, .33, .02, .15, .05, .03), (1.10, .33, .10, .23, .05, .03), (1.50, .20, .00, .12, .04, .03)], "shell", .015); cut(f, [box((.80, s * .165, .1), (.46, .20, .5), .02) for s in (-1, 1)]); soft(f, .006)
            [box((.80, s * .165, .115), (.50, .23, .03), .004, (0, -.13, 0), m="dark") for s in (-1, 1)]; [box((.62 + .12 * j, s * .165, .118 + .016 * j), (.045, .19, .045), .004, (0, -.13, 0), m="gun") for j in range(4) for s in (-1, 1)]; box((.82, 0, .185), (.60, .07, .05), .01, (0, -.13, 0), m="hazard"); box((.80, 0, .040), (.62, .05, .03), .004, (0, -.13, 0), m="EmitCoil"); loft([[(x, -w, q0), (x, w, q0), (x, w, q1), (x, -w, q1)] for x, w, q0, q1 in ((1.44, .13, -.03, .12), (1.60, .10, -.10, .04), (1.72, .04, -.17, -.12))], "gun", .012); box((1.63, 0, -.085), (.12, .06, .06), .006, (0, .75, 0), m="EmitCoil")
        L.append(part(f"Wing_{k}")); piv[f"Wing_{k}"] = tuple(Vector((1.44, 0, z)) + out_(t, .50))
    dn = lambda K: dict(pos=[(t, tuple(up * v)) for t, v in K]); wg = lambda f: {f"Wing_{k}": tilt(tan_(t), f(k)) for k, t in enumerate(TS)}
    M = dict(Deploy=clip(1.6, dict(Ring_A=dict(rot=rX([(.55, 0), (1.5, 300)]), pos=pX([(0, -.10), (.60, -.10), (.95, .01), (1.05, 0)])), Ring_B=dict(rot=rX([(.65, 0), (1.55, -360)]), pos=pX([(0, -.24), (.60, -.24), (1.05, .02), (1.15, 0)])), **wg(lambda k: [(0, 21), (.12 + .14 * k, 21), (.62 + .14 * k, -6), (.76 + .14 * k, 2), (.86 + .14 * k, 0)])), [(.12, "thud"), (.26, "thud"), (.40, "thud"), (1.3, "beep")]),
             Use=clip(2.6, dict(Trigger=PULL(0, 2.1), Stack=dn([(.25, 0), (.36, -.09), (.42, -.08), (2.2, -.08), (2.5, 0)]), Ring_A=dict(rot=rX([(0, 0), (.6, 200), (2.0, 1300), (2.6, 1440)])), Ring_B=dict(rot=rX([(0, 0), (.6, -300), (2.0, -1700), (2.6, -1800)])), **wg(lambda k: [(0, 0), (.35 + .06 * k, -12), (.75 + .06 * k, -7), (1.25 + .06 * k, -13), (1.75 + .06 * k, -7), (2.15, -11), (2.5, 0)])), [(.36, "thud"), (.5, "flash"), (1.2, "spark"), (1.8, "spark"), (2.2, "beep")]),
             Idle=clip(4.0, dict(Ring_A=dict(rot=rX([(0, 0), (4, 360)]), ease="linear"), Ring_B=dict(rot=rX([(0, 0), (4, -360)]), ease="linear")), (), True))
    return [F, Tr, St] + L, dict(pivots=dict(Trigger=(.52, 0, 0), Stack=tuple(MH @ Vector((0, 0, .4))), **piv), apart=dict(Stack=(0, 5, 0), **{o.name: (4 + 3 * k, 0, 0) for k, o in enumerate(L)}), points=dict(Fx=(2.6, 0, z), Muzzle=(2.12, 0, z), HandL=(1.18, 0, -.18), Screen=(.505, 0, 1.58), Sight=(-1.9, 0, 2.0))), M

def tool_extinguisher():
    """소화·냉각 분사기: 붉은 압력통, 손바퀴 밸브와 눈금, 앞으로 벌어진 큰 나팔."""
    z, zt = .74, 1.00; base(-.50, .98); lx([(-1.30, .22, .22, .60, .05, .05), (-1.10, .34, .18, .66, .06, .06), (.30, .34, .16, .66, .06, .06), (.52, .28, .20, .60, .06, .06)], "dark", .02)
    LX([(-1.72, .12), (-1.70, .22), (-1.62, .34), (-1.48, .43), (-1.30, .47), (.02, .47), (.18, .43), (.30, .33), (.36, .20), (.36, .10)], "red", zt, 48); c = LX([(-1.04, .46), (-1.02, .505), (-.20, .505), (-.18, .46)], "shell", zt, 48); cut(c, [box((-.6, 0, zt - .5), (3, 3, .92), 0)] + [box((-.6, s * .5, zt + .16), (.44, .6, .10), .02) for s in (-1, 1)]); soft(c, .008); LX([(-1.40, .440), (-1.40, .468), (-1.33, .474), (-1.33, .440)], "white", zt, 48); [bo((x, s * .40, zt + .31), (0, s * .8, .6), .032) for x in (-.94, -.27) for s in (-1, 1)]
    for x in (-1.22, -.10): LX([(x, .465), (x, .505), (x + .13, .505), (x + .13, .465)], "gun", zt, 44); box((x + .065, 0, zt + .52), (.17, .16, .07), .015, m="dark"); [box((x + .065, s * .42, .66), (.15, .16, .30), .02, m="dark") for s in (-1, 1)]
    lx([(-1.84, .16, .84, 1.16, .05, .05), (-1.68, .20, .80, 1.20, .06, .06)], "rubber", .02)
    lx([(.30, .22, .50, 1.14, .08, .08), (.44, .29, .34, 1.22, .12, .10), (.96, .29, .32, 1.16, .12, .10), (1.12, .22, .44, 1.04, .10, .10)], "shell", .02); side([(.46, .44), (.92, .42), (.98, .54), (.88, .68), (.46, .68)], .285, .03, "dark"); [bos(x, .56, .31, .034) for x in (.54, .86)]; cyl((.70, 0, 1.18), (.70, 0, 1.40), .075, 20, .008, m="steel"); lathe([(1.17, .16), (1.19, .19), (1.25, .19), (1.27, .12)], "gun", 28, (.70, 0, 0))
    c = Vector((.36, 0, 1.44)); cyl(c - Vector((.05, 0, 0)), c + Vector((.07, 0, 0)), .165, 32, .012, m="gun"); cyl(c - Vector((.058, 0, 0)), c - Vector((.045, 0, 0)), .135, 28, m="white"); [box(c + Vector((-.060, .112 * math.sin(a), .112 * math.cos(a))), (.008, .016, .035), 0, (-a, 0, 0), m="red" if k < 2 else "dark") for k, a in enumerate(np.linspace(2.2, -2.2, 9))]; cyl((.36, 0, 1.14), (.36, 0, 1.30), .05, 14, m="steel")
    LX([(1.08, .20), (1.12, .25), (1.24, .25), (1.28, .18), (1.60, .17)], "gun", z, 32); [LX([(x, .16), (x + .008, .29 - .012 * k), (x + .035, .29 - .012 * k), (x + .043, .16)], "steel", z, 32) for k, x in enumerate(np.arange(1.30, 1.62, .075))]; poly([(1.00, .40), (1.36, .52), (1.42, .30), (1.36, -.34), (1.20, -.42), (1.10, -.36), (1.12, .16)], -.115, .115, .035, m="dark"); [box((1.255 - .004 * k, 0, .16 - .10 * k), (.28 - .008 * k, .252, .04), .012, m="rubber") for k in range(6)]
    hose([(.20, .34, 1.14), (.44, .48, 1.22), (.92, .50, 1.10), (1.30, .34, .92), (1.50, .20, .86)], .055, "copper"); [LX([(x, .05), (x, .085), (x + .08, .085), (x + .08, .05)], "steel", q, 16, y) for x, y, q in ((1.42, .235, .875),)]; F = part("Frame"); Tr = trig()
    ring((.70, 0, 1.40), (0, 0, 1), .23, .040, 32, m="orange"); lathe([(1.33, .05), (1.34, .09), (1.44, .09), (1.47, .05)], "gun", 20, (.70, 0, 0))
    for k in range(3):
        with grp(Matrix.Translation((.70, 0, 1.395)) @ Matrix.Rotation(k * 2 * PI / 3, 4, "Z")): box((.14, 0, 0), (.17, .055, .035), .010, m="gun")
    V = part("Valve"); box(c + Vector((-.066, 0, .045)), (.008, .018, .115), .002, m="red"); cyl(c - Vector((.074, 0, 0)), c - Vector((.058, 0, 0)), .022, 12, m="dark"); Ne = part("Needle")
    LX([(1.56, .19), (1.60, .23), (1.72, .23), (1.78, .22), (2.00, .29), (2.30, .43), (2.58, .60), (2.64, .62), (2.68, .60), (2.68, .565), (2.56, .555), (2.28, .385), (1.98, .245), (1.78, .16)], "dark", z, 48); [LX([(x, r), (x + .012, r + .040), (x + .05, r + .046), (x + .062, r + .015)], "gun", z, 40, 0, True) for x, r in ((1.90, .245), (2.10, .325), (2.30, .420))]; h = LX([(2.40, .50), (2.42, .545), (2.60, .645), (2.66, .645), (2.66, .60), (2.56, .56)], "shell", z, 48); cyl((1.76, 0, z), (1.80, 0, z), .20, 28, m="rubber"); ring((1.96, 0, z), X, .225, .014, 32, m="EmitCoil"); [bo((2.67, .588 * math.sin(t), z + .588 * math.cos(t)), X, .026) for t in np.arange(8) * PI / 4]; Ho = part("Horn")
    LX([(1.78, .05), (1.80, .075), (2.04, .075), (2.14, .03)], "steel", z, 20)
    for k in range(6):
        with grp(turn(1.94, z, k * PI / 3)): box((0, 0, .145), (.13, .014, .15), .003, (0, 0, .6), m="frost")
    Ro = part("Rotor"); sh = [p for k in range(14) for p in ((.42 + .10 * k, -.05), (.47 + .10 * k, -.025))]
    M = dict(Use=clip(2.4, dict(Valve=dict(rot=rZ([(0, 0), (.32, -150), (.40, -144), (1.80, -144), (2.15, 4), (2.22, 0)])), Trigger=PULL(.22, 1.75), Needle=dict(rot=rX([(.30, 0), (.42, 34), (.55, 22), (1.7, 78), (1.85, 66), (2.3, 0)])), Rotor=dict(rot=rX([(.30, 0), (.70, 500), (1.8, 2900), (2.4, 3240)])), Horn=dict(pos=pX([(0, 0), (.36, 0)] + sh + [(1.95, .015), (2.1, 0)]))), [(.36, "steam"), (.7, "steam"), (1.1, "steam"), (1.5, "steam"), (2.18, "thud")]),
             Idle=clip(3.0, dict(Needle=dict(rot=rX([(0, 0), (.4, 4), (.8, -1), (1.6, 3), (2.2, -3), (3, 0)])), Rotor=dict(rot=rX([(0, 0), (1.5, 14), (3, 0)]))), (), True))
    return [F, Tr, V, Ne, Ho, Ro], dict(pivots=dict(Trigger=(.52, 0, 0), Valve=(.70, 0, 1.40), Needle=tuple(c - Vector((.06, 0, 0))), Horn=(1.7, 0, z), Rotor=(1.94, 0, z)), parent=dict(Rotor="Horn"), apart=dict(Valve=(0, 0, 2), Needle=(-3, 0, 2), Horn=(3, 0, 0), Rotor=(6, 0, 0)), points=dict(Fx=(2.72, 0, z), Muzzle=(2.68, 0, z), HandL=(1.24, 0, -.10), Sight=(-2.2, 0, 1.75))), M

# ---------- 실행 ----------
TOOLS = [tool_grapple, tool_drill, tool_sampler, tool_repair, tool_hacker, tool_binocular, tool_shovel, tool_breaker, tool_injector, tool_medbeam, tool_builder, tool_extinguisher]
def flat(main, name, out, size):
    """굽지 않고 재질 색만 입힌다(모양과 동작을 빨리 볼 때)."""
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; k = m.name
        if k in sk.PAL: b.inputs["Base Color"].default_value = (*sk.lin(sk.PAL[k][0]), 1); b.inputs["Roughness"].default_value = sk.PAL[k][1]; b.inputs["Metallic"].default_value = sk.PAL[k][2]
        elif k in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[k][0]), 1); b.inputs["Emission Strength"].default_value = 5
        elif k == "Glass": b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .45
if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:] + [None] * 5; size = int(A[2] or 1024); views = (A[3] or "right,front").split(","); films = [f.split(":") for f in (A[4] or "none").split(",") if f != "none"]
    if not size: gk._bake = flat
    for f in TOOLS:
        n = f.__name__
        if A[1] not in (None, "all") and n not in A[1].split(","): continue
        try:
            start(); L, kw, M = f(); out = f"{A[0]}/{n}"; kw.setdefault("origin", (0, 0, .02)); finish(n, L, out, size=size or 1024, **kw)
            for c in M.values():
                for tr in c["tracks"].values():
                    if "pos" in tr: tr["pos"] = [(t, tuple(round(v * .1, 5) for v in p)) for t, p in tr["pos"]]
            mk.write(out, n, M)
            if views != ["none"]: preview(out, n, views, res=(1100, 680) if n != "tool_shovel" else (680, 1100))
            for c, k, v in films:
                if c in M: mk.film(out, n, M, c, int(k), v, (700, 460) if n != "tool_shovel" else (460, 700))
        except Exception as e: import traceback; print("G 실패", n); traceback.print_exc()
