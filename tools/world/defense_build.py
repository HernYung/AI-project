"""방어·의료·지원 기계 14종(갈래 base). 1 = 1m, 앞 = +X, 원점 = 바닥 가운데. 움직임은 <이름>.motion.json.
사용: gb.sh defense_build.py 출력뿌리 [크기=1024 | clay] [이름,이름…|all] [보기,보기…|none] [film]   → 출력뿌리/<이름>/
clay = 굽지 않고 재질 색만으로 빨리 본다. film = 물건마다 정한 동작 장면을 그린다.
부품: Base(받침, 첫째) Yaw(Z축) Pitch(부모 Yaw, Y축). 기준점 Muzzle은 포신을 따라간다.
빛줄기·홀로그램(laser_fence Beam_*, decoy_projector Holo)은 모델에 켜진 채로 들어 있고 Idle이 scale로 숨긴다. Start로 켜고 Work로 이어 간다."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gear_kit import *
from base_machines_build import V, X, Y, Z, loft, slab, bt, rect, ram, foot, rad, tube, lug, console
import gear_kit as gk, motion_kit as mk
from mathutils import Euler

# ---------- 모양 보조 ----------
def about(p, ax, deg): return Matrix.Translation(V(p)) @ Matrix.Rotation(math.radians(deg), 4, V(ax)) @ Matrix.Translation(-V(p))
class turned:
    """안에서 만든 조각을 p를 지나는 ax 둘레로 deg만큼 돌린다."""
    def __init__(s, deg, ax=Z, p=(0, 0, 0)): s.M = about(p, ax, deg)
    def __enter__(s): s.k = {o.as_pointer() for o in sk.OBJ}
    def __exit__(s, *a): [o.data.transform(s.M) for o in sk.OBJ if o.as_pointer() not in s.k]
def rad_yz(a): return V((0, math.cos(math.radians(a)), math.sin(math.radians(a))))
def panel(c, w, h, m="paint2", v=Z, t=.03, c_=.05, bolts=.016, inset=.055, b=.01): return slab(c, Y, v, rect(w, h, c_), t, m, b, bolts=bolts, inset=inset)
def lamp(c, w, h, m="EmitCoil", v=Z):
    slab(c, Y, v, rect(w + .05, h + .05, .012), .022, "dark", .005); slab(V(c) + Y.cross(V(v)).normalized() * .021, Y, v, rect(w, h, .004), .006, m, 0)
def grille(c, w, h, n=6):
    box(c, (.03, w, h), 0, m="rubber"); [box((c[0] + .02, c[1], c[2] - h / 2 + h * (k + .5) / n), (.035, w, .016), 0, (0, .5, 0), m="gun") for k in range(n)]
    for s in (-1, 1): box((c[0] + .012, c[1], c[2] + s * (h / 2 + .012)), (.05, w + .06, .03), .006, m="dark"); box((c[0] + .012, c[1] + s * (w / 2 + .012), c[2]), (.05, .03, h + .05), .006, m="dark")
def limb(p, q, n, w0, w1, t, m="shell", ends=(.1, .1), core="dark"):
    """관절 p에서 q로 가는 팔: 어두운 뼈대에 장갑 껍데기를 씌운다."""
    p, q, n = V(p), V(q), V(n).normalized(); a = (q - p).normalized(); w = n.cross(a); L = (q - p).length; slab(p, a, w, [(0, -w0 * .7), (L, -w1 * .7), (L, w1 * .7), (0, w0 * .7)], t * .7, core, .01, True)
    slab(p, a, w, [(ends[0], -w0), (L * .55, -(w0 + w1) * .56), (L - ends[1], -w1), (L - ends[1], w1), (L * .4, (w0 + w1) * .5), (ends[0], w0)], t, m, .018, True)
def joint(p, n, r, w, cap=True):
    p, n = V(p), V(n).normalized(); cyl(p - n * w, p + n * w, r, 28, .012, m="gun")
    for s in (-1, 1) if cap else (): cyl(p + n * s * w * .98, p + n * s * (w + .02), r * .66, 24, .006, m="dark"); cyl(p + n * s * (w + .015), p + n * s * (w + .034), r * .34, 6, m="steel")
def arch(x, t, w, z0, z1, th, m, b=.01, k=.45):
    """X를 보는 문 모양 띠. 반폭 w, 바닥 z0, 꼭대기 z1, 살 두께 th."""
    f = lambda w, z1: [(-w, z0), (-w, z0 + (z1 - z0) * k), (-w * .58, z1), (w * .58, z1), (w, z0 + (z1 - z0) * k), (w, z0)]
    return slab((x, 0, 0), Y, Z, f(w, z1) + f(w - th, z1 - th)[::-1], t, m, b, True)

# ---------- 움직임 보조: 시간표 → motion_kit 열쇠 ----------
rx, ry, rz = [lambda *K, i=i: [(t, tuple(float(a) if j == i else 0.0 for j in range(3))) for t, a in K] for i in range(3)]
px, py, pz = rx, ry, rz
def al(d, *K): return [(t, tuple(float(c) * a for c in d)) for t, a in K]
def sc(*K): return [(t, a if isinstance(a, tuple) else (float(a),) * 3) for t, a in K]
def val(K, t, ease="smooth"): return mk.value([(a, (b, 0, 0)) for a, b in K], t, ease, (0, 0, 0))[0]
def times(K, step=.05): return [float(t) for t in sorted({round(t, 3) for t, _ in K} | {round(float(t), 3) for t in np.arange(K[0][0], K[-1][0], step)})]
def axis(ax, *K, ease="smooth"):
    """기운 축 둘레 회전. 촘촘히 떠서 linear로 튼다."""
    e = Euler((0, 0, 0)); out = []
    for t in times(K): e = Matrix.Rotation(math.radians(val(K, t, ease)), 3, V(ax)).to_euler("XYZ", e); out.append((t, tuple(round(math.degrees(v), 3) for v in e)))
    return dict(rot=out, ease="linear")
def link(ax, C, P, Q, *K):
    """피스톤: 몸통은 P(고정된 쪽), 막대는 Q(C 둘레로 도는 물체). (몸통 동작, 막대 동작)"""
    ax, C, P, Q = V(ax), V(C), V(P), V(Q); u = (Q - P).normalized(); A, B = [], []
    for t in times(K): th = val(K, t); d = (about(C, ax, th) @ Q - P).normalized(); f = math.degrees(math.atan2(u.cross(d).dot(ax), u.dot(d))); A.append((t, f)); B.append((t, f - th))
    return axis(ax, *A, ease="linear"), axis(ax, *B, ease="linear")
def rot(K, **k): return dict(rot=K, **k)
def pos(K, **k): return dict(pos=K, **k)
def clip(L, tracks, ev=(), loop=False): return dict(length=float(L), loop=loop, tracks=tracks, events=[list(e) for e in ev])
OFF = .001

# ---------- 물건: (부품, finish 인자, 동작, 찍을 장면) ----------
def turret_missile():
    H = 1.80; T = [(y, z) for z in (.15, -.15) for y in (-.3, 0, .3)]
    loft([(0, .60, .60, .25), (.12, .64, .64, .27)], "dark"); loft([(.09, .72, .72, .30), (.24, .74, .74, .31), (.58, .54, .54, .22), (.70, .54, .54, .22)], "shell", .025); cyl((0, 0, .66), (0, 0, .80), .50, 40, .012, m="dark")
    for a in (45, 135, 225, 315):
        with turned(a):
            slab((0, 0, 0), X, Z, [(.55, .08), (1.08, 0), (1.22, 0), (1.22, .12), (1.06, .24), (.66, .56), (.50, .56)], .20, "dark", .015, True); [slab((0, s * .13, 0), X, Z, [(.70, .16), (1.06, .09), (1.12, .17), (1.0, .26), (.72, .46), (.62, .46)], .07, "shell", .016, True) for s in (-1, 1)]
            [bt((x, s * .165, z), Y * s, .022) for x, z in ((.78, .30), (1.0, .18)) for s in (-1, 1)]; box((1.17, 0, .03), (.26, .36, .06), .015, m="dark")
    v = V((-.20, 0, .34)); panel((.635, 0, .41), .50, .26, v=v); lamp((.672, 0, .435), .22, .04, v=v)
    for a in (90, 270):
        with turned(a): panel((.635, 0, .41), .50, .26, v=v)
    with turned(180): panel((.635, 0, .41), .54, .28, "dark", v=v); cyl((.62, 0, .40), (.80, 0, .36), .075, 20, .008, m="gun"); hose([(.78, 0, .36), (.95, 0, .33), (1.05, .05, .05), (1.4, .12, .05)], .045)
    P = [part("Base")]
    # 회전대: 갑판에 재장전 구멍 여섯
    cyl((0, 0, .80), (0, 0, .90), .56, 40, .015, m="gun"); loft([(.88, .54, .74, .18), (1.0, .50, .70, .17)], "shell", .02); slab((0, 0, 1.0), X, Y, rect(.68, .98, .08), .012, "dark", .004)
    for y, z in T: cyl((-z, y, .99), (-z, y, 1.024), .138, 24, .004, m="gun"); cyl((-z, y, 1.02), (-z, y, 1.028), .115, 24, m="rubber")
    for s in (-1, 1):
        y = s * .62; slab((0, y, 0), X, Z, [(-.44, .92), (.40, .92), (.42, 1.06), (.22, 1.52), (.20, 1.92), (.10, 2.0), (-.14, 2.0), (-.26, 1.86), (-.32, 1.36)], .13, "shell", .022, True); slab((0, y, 0), X, Z, [(-.26, 1.04), (.24, 1.04), (.10, 1.50), (-.16, 1.50)], .16, "dark", .01, True)
        [bt((x, s * .70, z), Y * s, .022) for x, z in ((-.34, 1.02), (.30, 1.02), (-.22, 1.62), (.14, 1.60))]; joint((0, s * .66, H), Y, .15, .09)
    cyl((-.02, -.66, 1.26), (-.02, -.88, 1.26), .14, 28, .02, m="gun"); hose([(-.12, -.80, 1.28), (-.34, -.80, 1.42), (-.30, -.74, 1.72), (-.08, -.72, 1.80)], .024); loft([(1.08, .20, .09, .04, -.02, .78), (1.42, .20, .09, .04, -.02, .78)], "dark", .015); [box((-.14 + k * .06, .873, 1.30), (.034, .008, .06), 0, m="EmitCoil") for k in range(5)]
    cyl((-.02, .62, 1.98), (-.02, .62, 2.10), .05, 16, .008, m="dark"); P.append(part("Yaw"))
    # 발사관 묶음
    x_ = lambda x, w, h, c=.1: (x, w, h, c, 0, H); b = loft([x_(-.52, .47, .32), x_(.50, .47, .32)], "dark", .015, "x"); f = loft([x_(.46, .49, .34, .11), x_(.56, .49, .34, .11), x_(.585, .47, .32, .10)], "gun", .01, "x"); C = lambda: [cyl((.05, y, H + z), (.8, y, H + z), .115, 28) for y, z in T]; cut(b, C()); cut(f, C())
    loft([x_(-.60, .40, .26), x_(-.50, .45, .31)], "shell", .02, "x"); [(cyl((-.625, y, H + z), (-.59, y, H + z), .118, 24, .006, m="gun"), cyl((-.632, y, H + z), (-.62, y, H + z), .09, 24, m="rubber")) for y, z in T]
    for s in (-1, 1): slab((0, 0, H + s * .315), X, Y * s, [(-.46, -.44), (.30, -.44), (.44, -.34), (.44, .34), (.30, .44), (-.46, .44)], .055, "shell", .018); [bt((x, y, H + s * .37), Z * s, .018) for x in (-.36, .24) for y in (-.33, .33)]; slab((0, s * .465, H), X, Z * s, [(-.44, -.22), (.42, -.26), (.42, .26), (-.44, .22)], .035, "shell", .014, True); cyl((0, s * .46, H), (0, s * .55, H), .20, 32, .012, m="dark")
    [box((-.30 + k * .075, 0, H + .372), (.035, .40, .02), .004, m="rubber") for k in range(4)]; slab((.16, 0, H + .37), X, Y, rect(.18, .30, .03), .02, "paint2", .006); loft([(.10, .10, .07, .03, -.26, H + .43), (.34, .12, .085, .035, -.26, H + .43)], "shell", .014, "x"); lens((.35, -.30, H + .43), .042); lens((.35, -.20, H + .43), .022, 1, "EmitRed"); P.append(part("Pitch"))
    piv, par = dict(Yaw=(0, 0, .8), Pitch=(0, 0, H)), dict(Pitch="Yaw")
    for k, (y, z) in enumerate(T):
        s = 1 if z > 0 else -1; slab((.59, y, H + z), Y, Z, rect(.27, .27, .06), .035, "shell", .012); slab((.622, y, H + z), Y, Z, rect(.15, .15, .035), .014, "paint2", .005); box((.63, y, H + z - s * .10), (.014, .10, .02), .002, m="hazard"); [box((.60, y + e * .08, H + z + s * .137), (.05, .05, .045), .008, m="steel") for e in (-1, 1)]; P.append(part(f"Lid_{k}")); piv[f"Lid_{k}"] = (.60, y, H + s * .295); par[f"Lid_{k}"] = "Pitch"
    for k, (y, z) in enumerate(T):
        c = V((0, y, H + z)); cyl(c - X * .50, c + X * .26, .084, 20, .006, m="paint2"); cyl(c + X * .25, c + X * .30, .086, 20, m="hazard"); cyl(c + X * .30, c + X * .40, .084, 20, r2=.056, m="paint2"); cyl(c + X * .40, c + X * .46, .056, 20, r2=.016, m="steel"); [slab(c, X, rad_yz(a), [(-.50, .07), (-.32, .07), (-.42, .108), (-.50, .108)], .012, "dark", 0, True) for a in (45, 135, 225, 315)]; cyl(c - X * .54, c - X * .50, .05, 16, r2=.07, m="gun"); P.append(part(f"Missile_{k}")); piv[f"Missile_{k}"] = tuple(c); par[f"Missile_{k}"] = "Pitch"
    slab((.02, .62, 2.20), Y, Z, cham(-.20, .20, -.09, .09, .04), .035, "shell", .012, True); slab((.045, .62, 2.20), Y, Z, cham(-.16, .16, -.06, .06, .025), .01, "rubber", 0); cyl((-.02, .62, 2.10), (-.02, .62, 2.13), .06, 16, m="gun"); box((-.02, .62, 2.17), (.05, .10, .12), .01, m="dark"); P.append(part("Radar")); piv["Radar"] = (-.02, .62, 2.10); par["Radar"] = "Yaw"
    ls = lambda k: (-1 if T[k][1] > 0 else 1) * 112; O = [2, 3, 0, 5, 1, 4]
    fire = {f"Lid_{k}": rot(ry((.06 * i, 0), (.06 * i + .28, ls(k) * 1.06), (.06 * i + .42, ls(k)))) for i, k in enumerate(O)}; ev = [(0, "beep")]
    for i, k in enumerate(O): t = .8 + .28 * i; fire[f"Missile_{k}"] = dict(pos=px((t, 0), (t + .12, .5), (t + .34, 7)), scale=sc((t + .34, 1), (t + .36, OFF)), ease="linear"); ev += [(t, "flash"), (t + .1, "steam")]
    fire["Pitch"] = rot(ry((0, 0), (.6, -16), *[q for i in range(6) for q in ((.84 + .28 * i, -18.5), (1.02 + .28 * i, -16))], (3.0, -16), (3.6, 0)))
    rel = dict(Pitch=rot(ry((0, 0), (1.2, -92), (1.4, -90), (3.6, -90), (4.7, 2), (5.0, 0)))); rel.update({f"Lid_{k}": rot(ry((0, ls(k)), (4.5 + .07 * i, ls(k)), (4.8 + .07 * i, 0))) for i, k in enumerate(O)})
    for k in range(6): t = 1.6 + .16 * k; rel[f"Missile_{k}"] = dict(pos=px((0, -1.36), (t, -1.36), (t + .75, .03), (t + .9, 0)), scale=sc((0, OFF), (1.45, OFF), (1.5, 1)))
    M = dict(Idle=clip(8, dict(Yaw=rot(rz((0, 0), (2.4, 28), (3.4, 28), (6.4, -22), (7.0, -22), (8, 0))), Pitch=rot(ry((0, 0), (2.8, -7), (5, 3), (8, 0))), Radar=rot(rz((0, 0), (8, 1080)), ease="linear")), loop=True),
             Fire=clip(3.6, fire, ev), Reload=clip(5.3, rel, [(0, "beep"), (1.2, "thud"), (1.6, "steam"), (3.4, "thud"), (5.0, "thud")]),
             Break=clip(2.6, dict(Yaw=rot([(0, (0, 0, 0)), (.3, (0, 0, -14)), (.8, (5, 3, 22)), (1.1, (4, 2, 20))]), Pitch=rot(ry((0, 0), (.3, -12), (1.0, 31), (1.25, 24), (1.5, 28))), Radar=rot([(0, (0, 0, 0)), (.5, (0, 0, 200)), (1.0, (62, 0, 260)), (1.2, (55, 0, 260))]), Lid_1=rot(ry((.2, 0), (.5, -70), (1.1, -20), (1.4, -48))), Lid_4=rot(ry((.3, 0), (.9, 100), (1.2, 80), (1.5, 92))), Lid_5=rot(ry((.5, 0), (1.2, 60), (1.5, 52)))), [(.05, "flash"), (.3, "spark"), (1.0, "thud"), (1.4, "steam"), (2.0, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Muzzle=(.64, 0, H), Fx=(-.64, 0, H), In=(0, 0, 1.03)), move=dict(P_Muzzle="Pitch", P_Fx="Pitch", P_In="Yaw")), M, [("Fire", [.5, .95, 1.8]), ("Reload", [1.4, 2.2, 3.4]), ("Break", [2.6])]

def turret_flame():
    H = .98; loft([(.06, .62, .62, .26), (.22, .66, .66, .27), (.42, .48, .48, .20)], "shell", .025); loft([(0, .52, .52, .2), (.1, .56, .56, .2)], "dark"); cyl((0, 0, .38), (0, 0, .50), .46, 40, .012, m="dark")
    for a in (0, 120, 240):                                                                # 넓적한 삼각 발
        with turned(a): slab((0, 0, .02), X, Y, [(.45, -.30), (.86, -.20), (1.04, -.10), (1.04, .10), (.86, .20), (.45, .30)], .09, "dark", .015); slab((0, 0, 0), X, Z, [(.46, .10), (.94, .10), (.92, .18), (.66, .36), (.46, .38)], .26, "shell", .02, True); [bt((.78, s * .15, .11), Z, .02) for s in (-1, 1)]; cyl((.97, 0, .09), (.97, 0, .13), .055, 6, .005, m="steel")
    v = V((-.18, 0, .20))
    with turned(60): panel((.585, 0, .32), .40, .18, v=v, inset=.045); lamp((.615, 0, .33), .16, .03, "EmitAmber", v=v)
    with turned(180): panel((.585, 0, .32), .40, .18, "dark", v=v, inset=.045)
    P = [part("Base")]
    cyl((0, 0, .50), (0, 0, .58), .50, 40, .012, m="gun"); slab((0, 0, .57), X, Y, [(-.92, -.34), (-.78, -.56), (.20, -.52), (.40, -.36), (.40, .36), (.20, .52), (-.78, .56), (-.92, .34)], .09, "shell", .02)
    for s in (-1, 1):                                                                      # 뒤에 선 큰 연료통 둘
        c = V((-.56, s * .30, 0)); cyl(c + Z * .70, c + Z * 1.42, .255, 36, m="paint2"); ball(c + Z * 1.42, .255, (1, 1, .55), "paint2"); ball(c + Z * .72, .255, (1, 1, .4), "paint2"); [cyl(c + Z * z, c + Z * (z + .07), .275, 36, .012, m="dark") for z in (.78, 1.30)]; cyl(c + Z * 1.02, c + Z * 1.12, .258, 36, m="hazard"); cyl(c + Z * 1.54, c + Z * 1.64, .06, 20, .008, m="gun"); cyl(c + Z * 1.63, c + Z * 1.67, .09, 8, .008, m="steel")
        hose([c + V((0, 0, 1.60)), c + V((.10, 0, 1.76)), c + V((.34, -s * .02, 1.60)), c + V((.42, -s * .06, 1.20)), V((-.02, s * .20, H + .10))], .032); slab(c + Y * s * .25 + Z * 1.06, X * -s, Z, rect(.12, .44, .03), .02, "dark", .005); box(c + V((0, s * .275, 1.20)), (.02, .012, .14), 0, m="EmitAmber")
        slab((0, s * .37, 0), X, Z, [(-.24, .60), (.28, .60), (.26, .80), (.14, 1.08), (-.12, 1.10), (-.24, .94)], .12, "shell", .02, True); joint((0, s * .40, H), Y, .11, .07); [bt((x, s * .43, .72), Y * s, .018) for x in (-.14, .18)]
    box((-.56, 0, 1.06), (.16, .16, .72), .02, m="dark"); cyl((-.84, 0, 1.12), (-.64, 0, 1.12), .15, 32, .012, m="dark"); cyl((-.848, 0, 1.12), (-.835, 0, 1.12), .125, 32, m="pillow"); [box((-.852, .10 * math.cos(math.radians(a)), 1.12 + .10 * math.sin(math.radians(a))), (.006, .012, .03), 0, (math.radians(a + 90), 0, 0), m="hazard" if a < 30 else "rubber") for a in range(-30, 240, 30)]
    P.append(part("Yaw")); box((-.858, 0, 1.165), (.006, .014, .11), 0, m="orange"); cyl((-.864, 0, 1.12), (-.85, 0, 1.12), .02, 12, m="steel"); P.append(part("Gauge"))
    # 짧은 포와 넓은 노즐
    x_ = lambda x, w, h, c=.05, d=0: (x, w, h, c, 0, H + d); loft([x_(-.34, .20, .15, .06, .02), x_(-.20, .27, .20, .07, .02), x_(.22, .27, .20, .07, .02), x_(.34, .22, .15, .06)], "shell", .02, "x"); cyl((0, -.36, H), (0, .36, H), .08, 24, m="steel"); loft([x_(.30, .17, .12), x_(.44, .19, .12), x_(.74, .40, .10, .04), x_(.92, .44, .10, .04)], "dark", .012, "x")
    n = loft([x_(.90, .47, .125, .04), x_(1.02, .47, .125, .04)], "gun", .01, "x"); cut(n, [box((1.0, 0, H), (.20, .82, .10), 0)]); box((.915, 0, H), (.02, .80, .10), 0, m="rubber"); [box((.96, y, H), (.09, .014, .10), 0, m="steel") for y in np.linspace(-.32, .32, 7)]
    for x, w in ((.46, .23), (.56, .285), (.66, .34)): box((x, 0, H), (.030, w * 2, .27), .008, m="gun")                                                    # 식힘 판
    for s in (-1, 1): cyl((.72, s * .47, H + .02), (1.04, s * .52, H + .02), .035, 16, .005, m="gun"); cyl((1.04, s * .52, H + .02), (1.07, s * .525, H + .02), .024, 16, m="EmitAmber"); hose([(.74, s * .47, H + .02), (.58, s * .44, H + .06), (.30, s * .28, H + .10)], .016); cyl((-.12, s * .14, H + .19), (-.12, s * .14, H + .27), .05, 16, .006, m="steel")
    slab((0, 0, H + .215), X, Y, rect(.34, .30, .05), .03, "paint2", .008, bolts=.014, inset=.045); loft([(.10, .06, .045, .02, 0, H + .29), (.26, .07, .055, .02, 0, H + .29)], "dark", .01, "x"); lens((.27, 0, H + .29), .036); P.append(part("Pitch"))
    for nme, s in (("Jaw_U", 1), ("Jaw_L", -1)): slab((0, 0, H + s * .14), X, Y * s, [(.70, -.40), (.86, -.50), (1.02, -.50), (1.16, -.42), (1.16, .42), (1.02, .50), (.86, .50), (.70, .40)], .05, "shell", .018); box((1.12, 0, H + s * .085), (.045, .82, .16), .01, m="shell"); [bt((.90, y, H + s * .19), Z * s, .02) for y in (-.38, 0, .38)]; [cyl((.72, y - .05, H + s * .15), (.72, y + .05, H + s * .15), .035, 16, .005, m="steel") for y in (-.26, .26)]; box((1.02, 0, H + s * .192), (.05, .30, .008), .001, m="hazard"); P.append(part(nme))
    jaw = lambda s: ry((0, 0), (.25, -s * 34), (.36, -s * 28), *[(.5 + .15 * k, -s * (28 + (k % 2) * 3)) for k in range(12)], (2.35, -s * 28), (2.65, s * 2), (2.8, 0))
    M = dict(Idle=clip(6, dict(Yaw=rot(rz((0, 0), (1.8, 35), (2.4, 35), (4.6, -35), (5.0, -35), (6, 0))), Pitch=rot(ry((0, 0), (2.4, -6), (4.8, 5), (6, 0))), Gauge=rot(rx((0, 0), (1, 6), (2.2, -4), (3.5, 5), (6, 0)))), loop=True),
             Fire=clip(2.8, dict(Jaw_U=rot(jaw(1)), Jaw_L=rot(jaw(-1)), Pitch=dict(rot=ry((.35, 0), (.5, -4), *[(.65 + .15 * k, -3 - (k % 2) * 1.2) for k in range(11)], (2.6, 0)), pos=px((.35, 0), (.5, -.05), (2.2, -.05), (2.6, 0))), Gauge=rot(rx((.4, 0), (2.3, 110), (2.8, 100)))), [(.0, "beep"), (.4, "flash"), (1.0, "flash"), (1.6, "flash"), (2.4, "steam")]),
             Work=clip(4, dict(Yaw=rot(rz((0, 0), (1, 40), (3, -40), (4, 0))), Jaw_U=rot(ry((0, -28), (2, -30), (4, -28))), Jaw_L=rot(ry((0, 28), (2, 30), (4, 28))), Pitch=rot(ry((0, -2), (2, 2), (4, -2)))), [(0, "flash"), (1, "flash"), (2, "flash"), (3, "flash")], True),
             Break=clip(2.4, dict(Yaw=rot([(0, (0, 0, 0)), (.25, (0, -7, 12)), (.7, (0, 5, 26)), (.95, (0, 3, 24))]), Pitch=rot(ry((0, 0), (.3, -20), (.9, 30), (1.1, 22), (1.3, 26))), Jaw_U=rot(ry((.2, 0), (.6, -80), (1.0, -50), (1.2, -58))), Jaw_L=rot(ry((.4, 0), (1.0, 62), (1.3, 48))), Gauge=rot(rx((0, 0), (.5, 200), (.7, 170)))), [(.05, "flash"), (.4, "spark"), (.9, "thud"), (1.3, "steam")]))
    return P, dict(pivots=dict(Yaw=(0, 0, .5), Pitch=(0, 0, H), Jaw_U=(.72, 0, H + .15), Jaw_L=(.72, 0, H - .15), Gauge=(-.855, 0, 1.12)), parent=dict(Pitch="Yaw", Gauge="Yaw", Jaw_U="Pitch", Jaw_L="Pitch"), points=dict(Muzzle=(1.10, 0, H), Fx=(-.56, 0, 1.7)), move=dict(P_Muzzle="Pitch", P_Fx="Yaw")), M, [("Fire", [0, .3, 1.5]), ("Break", [2.4])]

def turret_arc():
    loft([(.10, .56, .56, .23), (.30, .62, .62, .26), (.62, .40, .40, .17), (.78, .40, .40, .17)], "shell", .025); loft([(.04, .5, .5, .2), (.14, .52, .52, .2)], "dark"); cyl((0, 0, .74), (0, 0, .88), .46, 36, .015, m="dark")
    for a in (0, 120, 240):                                                                # 발톱 다리와 이어진 안내 기둥
        with turned(a):
            slab((0, 0, 0), X, Z, [(.40, .20), (.90, .05), (1.16, 0), (1.26, 0), (1.26, .10), (1.12, .24), (.82, .62), (.72, .96), (.56, .96), (.50, .60)], .20, "dark", .018, True); [slab((0, s * .12, 0), X, Z, [(.66, .26), (1.08, .10), (1.16, .13), (1.04, .27), (.78, .60), (.69, .88), (.60, .88), (.58, .56)], .06, "shell", .016, True) for s in (-1, 1)]; [bt((x, s * .15, z), Y * s, .022) for x, z in ((.98, .20), (.72, .46), (.645, .78)) for s in (-1, 1)]
            box((1.20, 0, .03), (.28, .40, .06), .015, m="dark"); box((.66, 0, 1.92), (.09, .10, 1.96), .012, m="gun"); box((.72, 0, 1.92), (.05, .16, 1.90), .012, m="shell"); [bt((.745, 0, z), X, .018) for z in (1.1, 1.6, 2.1, 2.6)]; slab((0, 0, 0), X, Z, [(.16, 2.80), (.60, 2.74), (.78, 2.74), (.78, 2.92), (.66, 3.0), (.16, 2.96)], .16, "shell", .016, True); lamp((.745, 0, 2.35), .05, .16)
    cyl((0, 0, .85), (0, 0, 2.95), .075, 20, m="copper")
    for k in range(13): r = .30 - .009 * k; z = .95 + .145 * k; cyl((0, 0, z), (0, 0, z + .055), r, 32, .012, r * .86, m="rubber" if k % 3 else "gun"); cyl((0, 0, z + .05), (0, 0, z + .15), .13, 20, m="dark")
    cyl((0, 0, 2.78), (0, 0, 3.02), .24, 32, .02, m="dark"); cyl((0, 0, 3.02), (0, 0, 3.06), .20, 32, m="EmitCoil")
    with turned(60): console((.58, 0, .62), .30, .20, .75)
    with turned(180): [(cyl((.50, y, .36), (.66, y, .34), .06, 20, .008, m="gun"), hose([(.64, y, .34), (.84, y, .31), (.92, y * 1.1, .05), (1.35, y * 1.3, .05)], .045)) for y in (-.13, .13)]
    P = [part("Base")]; piv, par = {}, {}
    for k, z in enumerate((1.12, 1.56, 2.0)):                                              # 충전 고리: 기둥을 타고 오른다
        tube((0, 0, z - .085), (0, 0, z + .085), .56, .43, "gun", 48, .014); tube((0, 0, z - .035), (0, 0, z + .035), .575, .50, "EmitCoil", 48, 0)
        for a in range(0, 360, 60):
            with turned(a + 30): slab((.50, 0, z), Y, Z, rect(.26, .22, .05), .11, "shell", .014)
        for a in (0, 120, 240):
            with turned(a): box((.60, 0, z), (.15, .24, .13), .012, m="dark"); [cyl((.66, s * .075, z - .05), (.66, s * .075, z + .05), .03, 12, m="steel") for s in (-1, 1)]
        P.append(part(f"Ring_{k}")); piv[f"Ring_{k}"] = (0, 0, z)
    # 방전 머리: 공 전극을 움켜쥔 세 갈래
    ball((0, 0, 3.42), .24, m="steel"); cyl((0, 0, 3.06), (0, 0, 3.24), .10, 24, m="copper"); cyl((0, 0, 3.36), (0, 0, 3.48), .246, 36, .008, m="dark"); cyl((0, 0, 3.40), (0, 0, 3.44), .252, 36, m="EmitCoil"); cyl((0, 0, 3.06), (0, 0, 3.13), .34, 36, .015, m="gun"); P.append(part("Orb")); piv["Orb"] = (0, 0, 3.06)
    for k in range(3):
        with turned(60 + 120 * k): slab((0, 0, 0), X, Z, [(.24, 3.04), (.42, 3.04), (.62, 3.30), (.62, 3.62), (.44, 3.92), (.36, 3.92), (.50, 3.58), (.50, 3.36), (.34, 3.18), (.24, 3.18)], .09, "dark", .012, True); [slab((0, s * .06, 0), X, Z, [(.48, 3.22), (.62, 3.34), (.62, 3.58), (.54, 3.70), (.50, 3.54), (.50, 3.38)], .05, "shell", .012, True) for s in (-1, 1)]; cyl((.40, 0, 3.88), (.33, 0, 4.00), .035, 16, r2=.010, m="steel"); cyl((.33, -.09, 3.11), (.33, .09, 3.11), .05, 16, .006, m="steel")
        P.append(part(f"Prong_{k}")); piv[f"Prong_{k}"] = tuple(rad(60 + 120 * k) * .33 + Z * 3.11); par[f"Prong_{k}"] = "Orb"
    top = (.42, .40, .38); R = range(3); pr = lambda k, *K: axis(Z.cross(rad(60 + 120 * k)), *K)
    M = dict(Idle=clip(4, {**{f"Ring_{k}": pos(pz((0, 0), (1 + k * .4, .05), (2.6 + k * .4, -.03), (4, 0))) for k in R}, "Orb": rot(rz((0, 0), (4, 360)), ease="linear")}, loop=True),
             Work=clip(3, {**{f"Ring_{2 - i}": pos(pz((0, 0), (.25 * i + .01, 0), (.25 * i + .9, top[2 - i] + .02), (.25 * i + 1.1, top[2 - i]), (2.0 + .1 * i, top[2 - i]), (2.8 + .08 * i, 0))) for i in R}, "Orb": rot(rz((0, 0), (3, 360)), ease="linear"), **{f"Prong_{k}": pr(k, (0, 0), (1.4, 10), (2.0, 10), (3, 0)) for k in R}}, [(.9, "beep"), (1.15, "beep"), (1.4, "beep"), (2.0, "spark")], True),
             Fire=clip(1.6, {**{f"Ring_{k}": pos(pz((0, 0), (.12 + .05 * (2 - k), top[k]), (.40, top[k]), (.52, top[k] - .30), (.64, top[k] - .22), (1.5, 0))) for k in R}, **{f"Prong_{k}": pr(k, (0, 0), (.25, -8), (.36, 26), (.6, 20), (1.4, 0)) for k in R}, "Orb": pos(pz((.3, 0), (.36, .06), (.5, -.03), (.9, 0)))}, [(.0, "beep"), (.36, "flash"), (.40, "spark"), (.9, "steam")]),
             Break=clip(2.6, {"Ring_2": dict(pos=pz((.1, 0), (.7, -.62), (.8, -.56), (.95, -.60)), rot=rx((.1, 0), (.7, 9), (.95, 7))), "Ring_1": dict(pos=pz((.2, 0), (.65, -.27), (.75, -.23), (.9, -.26)), rot=ry((.2, 0), (.65, -5))), "Ring_0": pos(pz((.3, 0), (.6, -.08))), "Orb": rot([(0, (0, 0, 0)), (.4, (0, 0, 40)), (1.2, (19, 6, 60)), (1.4, (15, 4, 60))]), "Prong_0": pr(0, (.1, 0), (.8, 75), (1.0, 62), (1.2, 68)), "Prong_1": pr(1, (.3, 0), (1.0, 25))}, [(.05, "flash"), (.2, "spark"), (.7, "thud"), (1.2, "thud"), (1.8, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Muzzle=(0, 0, 3.75), Fx=(0, 0, 3.0), Use=tuple(rad(60) * 1.3)), move=dict(P_Muzzle="Orb")), M, [("Work", [0, .8, 1.7]), ("Fire", [.36]), ("Break", [2.6])]

def turret_pop():
    H = 1.30; o = loft([(0, 1.10, 1.10, .46), (.10, 1.10, 1.10, .46), (.24, .96, .96, .40)], "shell", .02); cut(o, [loft([(-.1, .90, .80, .30), (.5, .90, .80, .30)], "dark", 0)]); slab((0, 0, .03), X, Y, rect(1.86, 1.66, .30), .012, "rubber", 0)
    for a in range(45, 405, 90):
        with turned(a): cyl((1.13, 0, 0), (1.13, 0, .12), .10, 20, .012, m="gun"); cyl((1.13, 0, .11), (1.13, 0, .15), .055, 6, .005, m="steel")
    for s in (-1, 1): box((s * .935, 0, .238), (.05, .70, .02), .004, m="hazard"); [cyl((x - .10, s * .84, .255), (x + .10, s * .84, .255), .045, 20, .006, m="steel") for x in (-.38, .38)]; box((s * 1.035, .30 * s, .18), (.02, .16, .03), .004, (0, s * .8, 0), m="EmitCoil")
    P = [part("Base")]
    cyl((0, 0, -.60), (0, 0, .72), .34, 36, .01, m="gun"); [cyl((0, 0, z), (0, 0, z + .05), .36, 36, .008, m="dark") for z in (.20, .44, .66)]; [box((.34 * math.cos(a), .34 * math.sin(a), .10), (.05, .09, 1.2), .008, (0, 0, a), m="steel") for a in (math.pi / 4, 3 * math.pi / 4, -math.pi / 4, -3 * math.pi / 4)]; cyl((0, 0, .70), (0, 0, .82), .44, 40, .02, m="dark"); P.append(part("Lift"))
    # 납작한 돔 머리(접으면 구멍에 들어가는 폭)
    cyl((0, 0, .82), (0, 0, .90), .46, 40, .012, m="gun"); h = loft([(.88, .50, .52, .20), (1.05, .62, .60, .24), (1.32, .56, .56, .23), (1.50, .34, .40, .15)], "shell", .025); cut(h, [box((.40, 0, 1.40), (1.4, .50, .62), 0)]); box((-.02, 0, 1.06), (.78, .52, .12), .01, m="dark")
    for s in (-1, 1):
        with turned(s * 90): slab((.585, 0, 1.185), Y, V((-.04, 0, .27)), rect(.52, .22, .05), .03, "paint2", .01, bolts=.016, inset=.05); lamp((.613, 0, 1.19), .16, .03, v=V((-.04, 0, .27)))
        joint((0, s * .27, H), Y, .10, .05, False)
    with turned(180): grille((.595, 0, 1.12), .40, .20, 5)
    lens((.60, .40, 1.12), .05); lens((.60, -.40, 1.12), .035, 1, "EmitRed"); P.append(part("Yaw"))
    loft([(-.30, .19, .14, .05, 0, H), (.10, .21, .17, .06, 0, H), (.42, .20, .15, .05, 0, H)], "shell", .018, "x"); cyl((0, -.27, H), (0, .27, H), .08, 24, m="steel"); box((.44, 0, H), (.08, .34, .20), .012, m="dark"); slab((-.02, 0, H + .165), X, Y, rect(.34, .22, .04), .025, "paint2", .008, bolts=.012, inset=.04); P.append(part("Pitch"))
    for s in (-1, 1):
        y = s * .10; coil(.46, .96, H, .078, 5, y); cyl((.94, y, H), (1.16, y, H), .066, 24, .008, m="gun"); [box((1.02 + .06 * k, y, H), (.028, .15, .06), .004, m="dark") for k in range(2)]; cyl((1.155, y, H), (1.163, y, H), .042, 20, m="rubber"); cyl((.0, y, H), (.50, y, H), .05, 20, m="steel")
    slab((.62, 0, H + .085), X, Y, [(-.16, -.15), (.22, -.12), (.32, -.06), (.32, .06), (.22, .12), (-.16, .15)], .035, "shell", .01); P.append(part("Barrels"))
    # 두 쪽 덮개: 열리면 옆 방패가 된다. 닫힌 모양으로 만들고 연 자세로 돌려 둔다
    OP = 118; piv = dict(Lift=(0, 0, 0), Yaw=(0, 0, .82), Pitch=(0, 0, H), Barrels=(.44, 0, H))
    for n, s in (("Door_L", 1), ("Door_R", -1)):
        hg = V((0, s * .84, .25))
        with turned(-s * OP, X, hg):
            q = lambda e, L: [(x, s * y) for x, y in ((-L, e), (L, e), (L, .52), (L - .24, .80 - e), (.24 - L, .80 - e), (-L, .52))][::s]
            slab((0, 0, .235), X, Y, q(.006, .89), .055, "dark", .01); slab((0, 0, .285), X, Y, q(.02, .85), .05, "shell", .018)
            slab((0, s * .36, .333), X, Y, rect(.90, .40, .09), .02, "paint2", .008, bolts=.02, inset=.07); [box((x, s * .06, .336), (.14, .05, .008), .001, m="hazard") for x in (-.6, -.3, 0, .3, .6)]; [box((x, s * .76, .255), (.10, .20, .06), .012, m="gun") for x in (-.38, .38)]; [slab((x, s * .36, .20), X, Y, rect(.06, .60, .01), .05, "gun", .008) for x in (-.55, 0, .55)]; box((0, s * .035, .215), (.20, .05, .05), .008, m="steel")
        P.append(part(n)); piv[n] = tuple(hg)
    M = dict(Idle=clip(6, dict(Yaw=rot(rz((0, 0), (1.6, 45), (2.2, 45), (4.4, -45), (5, -45), (6, 0))), Pitch=rot(ry((0, 0), (2, -8), (4, 2), (6, 0)))), loop=True),
             Deploy=clip(3.2, dict(Door_L=rot(rx((0, OP), (.35, OP), (1.0, -7), (1.2, 3), (1.35, 0))), Door_R=rot(rx((0, -OP), (.45, -OP), (1.12, 7), (1.32, -3), (1.47, 0))), Lift=pos(pz((0, -1.75), (.8, -1.75), (1.8, .06), (1.95, -.02), (2.1, 0))), Pitch=rot(ry((0, -90), (1.75, -90), (2.4, 4), (2.6, 0))), Barrels=pos(px((0, -.40), (2.3, -.40), (2.55, .02), (2.7, 0))), Yaw=rot(rz((0, 0), (2.5, 0), (2.8, 14), (3.2, 0)))), [(0, "beep"), (.3, "steam"), (1.2, "thud"), (1.95, "thud"), (2.6, "thud")]),
             Fire=clip(.5, dict(Barrels=pos(px((0, 0), (.05, -.16), (.14, -.12), (.42, 0))), Pitch=rot(ry((0, 0), (.06, -2.5), (.3, 0))), Lift=pos(pz((0, 0), (.08, -.015), (.3, 0)))), [(0, "flash")]),
             Break=clip(2.4, dict(Lift=dict(pos=pz((.2, 0), (.9, -.38), (1.0, -.33), (1.15, -.36)), rot=[(.2, (0, 0, 0)), (.9, (5, 7, 0))]), Yaw=rot(rz((0, 0), (.6, 48), (.9, 40))), Pitch=rot(ry((0, 0), (.3, -18), (1.0, 20), (1.2, 14))), Barrels=pos(px((.3, 0), (.9, -.20))), Door_L=rot(rx((.4, 0), (1.2, 42), (1.4, 34), (1.6, 38)))), [(.05, "flash"), (.3, "spark"), (.95, "thud"), (1.4, "thud"), (1.8, "steam")]))
    return P, dict(pivots=piv, parent=dict(Yaw="Lift", Pitch="Yaw", Barrels="Pitch"), points=dict(Muzzle=(1.17, 0, H), Fx=(0, 0, .35)), move=dict(P_Muzzle="Barrels")), M, [("Deploy", [0, .85, 1.35, 1.95, 2.5]), ("Break", [2.4])]

def mortar_auto():
    E0 = 58; C = V((-.10, 0, .86)); D = V((math.cos(math.radians(E0)), 0, math.sin(math.radians(E0)))); tl = lambda p: about(C, Y, -E0) @ V(p); c = C.z; dr = c + .30
    cyl((0, 0, 0), (0, 0, .07), 1.02, 48, .015, m="dark"); cyl((0, 0, .06), (0, 0, .16), .90, 48, .02, .80, m="shell"); cyl((0, 0, .14), (0, 0, .20), .74, 48, .01, m="dark")
    for a in range(30, 390, 60):                                                           # 땅에 박는 말뚝
        with turned(a): slab((0, 0, .05), X, Y, [(.86, -.15), (1.10, -.12), (1.20, -.06), (1.20, .06), (1.10, .12), (.86, .15)], .07, "shell", .015); cyl((1.09, 0, 0), (1.09, 0, .19), .055, 16, .006, m="gun"); cyl((1.09, 0, .18), (1.09, 0, .22), .075, 6, .008, m="steel")
    P = [part("Base")]
    cyl((0, 0, .20), (0, 0, .28), .72, 48, .012, m="gun"); slab((0, 0, .27), X, Y, [(-.70, -.38), (-.52, -.66), (.42, -.66), (.80, -.40), (.80, .40), (.42, .66), (-.52, .66), (-.70, .38)], .07, "shell", .02)
    for s in (-1, 1):
        slab((0, s * .60, 0), X, Z, [(-.52, .32), (.34, .32), (.30, .50), (.08, .92), (-.02, 1.02), (-.20, 1.02), (-.30, .92), (-.46, .56)], .11, "shell", .022, True); slab((0, s * .60, 0), X, Z, [(-.34, .42), (.16, .42), (-.02, .74), (-.18, .74)], .14, "dark", .01, True); joint((C.x, s * .60, C.z), Y, .13, .08); [bt((x, s * .66, .42), Y * s, .022) for x in (-.42, .24)]
        [slab((.62, s * y, .34), X, Z, [(-.12, 0), (.12, 0), (.06, .14), (-.06, .14)], .05, "gun", .01, True) for y in (.16, .30)]
    lamp((.80, 0, .305), .30, .025); box((-.56, .30, .42), (.26, .40, .20), .02, m="dark"); slab((-.56, .30, .52), X, Y, rect(.22, .34, .04), .02, "paint2", .008); [box((-.62, .18 + .07 * k, .545), (.05, .035, .012), 0, m="EmitCoil") for k in range(4)]; P.append(part("Yaw"))
    A = [(.62, s * .23, .44) for s in (-1, 1)]; B = [tuple(tl((.86, s * .23, c - .04))) for s in (-1, 1)]; RT = [(.30 * math.cos(math.radians(a)), .30 * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    # 누운 자세로 만들고 세운다: 등에 큰 회전 탄창, 앞에 굵고 짧은 포신
    with turned(-E0, Y, C):
        for x0, x1 in ((-.56, -.42), (.34, .46)): slab((x0, 0, 0), Y, Z, [(-.30, c - .20), (.30, c - .20), (.47, c - .02), (.49, c + .34), (.30, c + .62), (.12, c + .68), (-.12, c + .68), (-.30, c + .62), (-.49, c + .34), (-.47, c - .02)], x1 - x0, "shell", .022)
        for s in (-1, 1): slab((0, s * .46, 0), X, Z, [(-.46, c - .10), (.38, c - .10), (.38, c + .10), (.12, c + .16), (-.20, c + .16), (-.46, c + .10)], .04, "dark", .012, True); cyl((C.x, s * .44, c), (C.x, s * .53, c), .11, 28, .01, m="gun")
        [slab((x, 0, dr), Y * d, Z, rect(.34, .34, .10), .04, "dark", .01) for x, d in ((-.56, -1), (.46, 1))]; [bt((-.565, y, z), -X, .022) for y, z in ((-.36, c + .30), (.36, c + .30), (-.24, c - .10), (.24, c - .10))]; cyl((-.66, 0, c), (-.55, 0, c), .15, 28, .02, m="gun"); cyl((.44, 0, c), (.60, 0, c), .235, 36, .02, m="dark")
    P.append(part("Pitch"))
    with turned(-E0, Y, C):
        o = cyl((.50, 0, c), (1.42, 0, c), .185, 40, m="gun"); cut(o, [cyl((.7, 0, c), (1.6, 0, c), .125, 32)]); m_ = cyl((1.32, 0, c), (1.50, 0, c), .225, 40, .02, m="dark"); cut(m_, [cyl((1.2, 0, c), (1.7, 0, c), .128, 32)]); [cyl((x, 0, c), (x + .035, 0, c), .205, 40, .006, m="dark") for x in (1.10, 1.17, 1.24)]; cyl((.98, 0, c), (1.06, 0, c), .19, 40, m="EmitCoil"); cyl((.80, 0, c), (.92, 0, c), .215, 36, .012, m="shell")
        for a in (90, 210, 330): d = rad_yz(a); slab(V((0, 0, c)) + d * .165, X, d.cross(X), [(.62, -.10), (1.30, -.075), (1.30, .075), (.62, .10)], .07, "shell", .014, True); [bt(V((x, 0, c)) + d * .20, d, .018) for x in (.72, 1.20)]
        [box((.86, s * .20, c - .04), (.12, .10, .12), .015, m="shell") for s in (-1, 1)]; cyl((.86, -.29, c - .04), (.86, .29, c - .04), .035, 16, m="steel")
    P.append(part("Barrel"))
    with turned(-E0, Y, C):
        cyl((-.40, 0, dr), (.32, 0, dr), .13, 28, m="gun"); cyl((.255, 0, dr), (.275, 0, dr), .16, 28, m="EmitCoil")
        for x in (-.36, .12): o = cyl((x, 0, dr), (x + .13, 0, dr), .425, 48, .014, m="shell" if x > 0 else "dark"); cut(o, [cyl((x - .1, y, dr + z), (x + .3, y, dr + z), .112, 24) for y, z in RT])
        for k, (y, z) in enumerate(RT):
            q = V((0, y, dr + z)); cyl(q - X * .38, q - X * .33, .09, 20, m="steel"); cyl(q - X * .33, q + X * .10, .098, 24, .008, m="paint2"); cyl(q + X * .10, q + X * .26, .098, 24, r2=.05, m="gun"); cyl(q + X * .26, q + X * .31, .05, 16, r2=.03, m="steel"); cyl(q - X * .06, q, .101, 24, m="hazard"); a = math.radians(60 * k); box((-.02, .39 * math.cos(a), dr + .39 * math.sin(a)), (.46, .05, .10), .012, (a, 0, 0), m="dark")
    P.append(part("Drum"))
    for k, (a, b) in enumerate(zip(A, B)):
        a, b = V(a), V(b); d = (b - a).normalized(); cyl(a - d * .02, a + d * .42, .058, 20, .008, m="dark"); cyl(a + d * .38, a + d * .45, .07, 20, .006, m="gun"); cyl(a - Y * .06, a + Y * .06, .05, 16, .006, m="steel"); P.append(part(f"Ram_{k}")); cyl(b - d * ((b - a).length - .12), b, .034, 16, m="steel"); cyl(b - Y * .05, b + Y * .05, .055, 16, .006, m="gun"); P.append(part(f"Rod_{k}"))
    piv = dict(Yaw=(0, 0, .2), Pitch=tuple(C), Barrel=tuple(C + D * .6), Drum=tuple(tl((-.05, 0, dr))), Ram_0=A[0], Ram_1=A[1], Rod_0=B[0], Rod_1=B[1]); par = dict(Pitch="Yaw", Barrel="Pitch", Drum="Pitch", Ram_0="Yaw", Ram_1="Yaw", Rod_0="Pitch", Rod_1="Pitch")
    def el(*K): r = dict(Pitch=axis(Y, *K)); [r.update(zip((f"Ram_{k}", f"Rod_{k}"), link(Y, C, A[k], B[k], *K))) for k in (0, 1)]; return r
    M = dict(Idle=clip(6, {**el((0, 0), (2.5, -3), (4.5, 1.5), (6, 0)), "Yaw": rot(rz((0, 0), (2.2, 10), (5, -8), (6, 0)))}, loop=True),
             Work=clip(6, {**el((0, 0), (1.4, 18), (2.0, 18), (3.6, -16), (4.4, -16), (6, 0)), "Yaw": rot(rz((0, 0), (1.6, 38), (2.4, 38), (4.2, -24), (6, 0)))}, [(1.4, "thud"), (3.6, "thud")], True),
             Fire=clip(1.8, {**el((0, 0), (.08, 3.5), (.5, 0)), "Barrel": pos(al(D, (0, 0), (.06, -.10), (.2, -.08), (.8, 0))), "Drum": axis(D, (.85, 0), (1.35, 64), (1.5, 58.5), (1.65, 60)), "Yaw": pos(pz((0, 0), (.06, -.012), (.3, 0)))}, [(0, "flash"), (.1, "steam"), (.8, "thud"), (1.6, "thud")]),
             Reload=clip(4, {**el((0, 0), (.8, 24), (3.0, 24), (3.8, -1), (4, 0)), "Drum": axis(D, *[q for k in range(6) for q in ((.9 + .33 * k, 60 * k), (1.15 + .33 * k, 60 * k + 60))])}, [(.0, "beep"), *[(1.15 + .33 * k, "thud") for k in range(6)]]),
             Break=clip(2.6, {**el((0, 0), (.2, -8), (.95, 27), (1.1, 22), (1.3, 25)), "Barrel": pos(al(D, (.2, 0), (.9, -.09))), "Drum": axis(D, (0, 0), (1.2, 205), (1.5, 190)), "Yaw": rot([(.1, (0, 0, 0)), (.8, (0, 2.5, -16)), (1.0, (0, 1.5, -14))])}, [(.05, "flash"), (.3, "spark"), (.95, "thud"), (1.6, "steam")]))
    return P, dict(pivots=piv, parent=par, points=dict(Muzzle=tuple(tl((1.52, 0, c))), Fx=tuple(tl((.3, 0, c + .7))), Use=(-1.4, .3, 0)), move=dict(P_Muzzle="Barrel", P_Fx="Pitch")), M, [("Work", [1.4, 3.6]), ("Fire", [.06, 1.1]), ("Break", [2.6])]

def shield_generator():
    N = 6; hx = lambda r: [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    slab((0, 0, 0), X, Y, hx(1.02), .12, "dark", .02); slab((0, 0, .10), X, Y, hx(.94), .16, "shell", .03); slab((0, 0, .24), X, Y, hx(.80), .16, "dark", .02)
    for k in range(N):
        with turned(60 * k): panel((.80, 0, .185), .56, .10, c_=.02, t=.025, bolts=.012, inset=.03); [slab((.66, s * .17, .30), X, Z, [(-.12, 0), (.12, 0), (.08, .22), (.03, .27), (-.03, .27), (-.10, .20)], .06, "gun", .01, True) for s in (-1, 1)]; [bt((.66, s * .203, .52), Y * s, .02) for s in (-1, 1)]
        with turned(60 * k + 30): cyl((.98, 0, 0), (.98, 0, .20), .12, 24, .015, m="gun"); cyl((.98, 0, .19), (.98, 0, .24), .07, 6, .006, m="steel")
    cyl((0, 0, .38), (0, 0, .56), .50, 48, .02, .40, m="gun"); tube((0, 0, .54), (0, 0, .66), .40, .30, "dark", 48); cyl((0, 0, .50), (0, 0, .60), .295, 40, m="EmitCoil"); [cyl((0, 0, z), (0, 0, z + .03), r, 40, .005, m="gun") for z, r in ((.60, .24), (.63, .17), (.66, .10))]; cyl((0, 0, .60), (0, 0, .78), .05, 16, r2=.015, m="steel"); hose([(-.82, .1, .18), (-1.1, .12, .16), (-1.2, .15, .05), (-1.6, .2, .05)], .05)
    P = [part("Base")]; piv, par = {}, {}; OP = 38; hg = V((.66, 0, .52))
    for k in range(N):                                                                     # 꽃잎 판: 곧추세워 만들고 바깥으로 눕힌다
        with turned(60 * k):
            with turned(OP, Y, hg):
                L = [(.66, .52, .14), (.74, .80, .25), (.74, 1.30, .31), (.60, 1.72, .22), (.42, 1.98, .09)]
                for (x0, z0, w0), (x1, z1, w1) in zip(L, L[1:]):
                    v = V((x1 - x0, 0, z1 - z0)); h = v.length; c = V((x0, 0, z0)); n = Y.cross(v.normalized()); g = .028; e_ = (w1 - w0) * .5; slab(c, Y, v, [(-w0, 0), (w0, 0), (w1, h), (-w1, h)], .06, "dark", .008, True); slab(c + n * .03, Y, v, [(-w0 + g, g), (w0 - g, g), (w1 - g, h - g), (-w1 + g, h - g)], .035, "shell", .012)
                    slab(c - n * .034, Y, v, [(-.028, .05), (.028, .05), (.028, h - .05), (-.028, h - .05)], .012, "EmitCoil", 0, True); [slab(c - n * .036, Y, v, [(s * w0 * .55 - .02, .04), (s * w0 * .55 + .02, .04), (s * (w0 * .55 + e_) + .02, h - .04), (s * (w0 * .55 + e_) - .02, h - .04)], .03, "gun", .004, True) for s in (-1, 1)]
                slab((.79, 0, 1.05), Y, Z, rect(.26, .30, .05), .025, "paint2", .008, bolts=.014, inset=.045); cyl((.66, -.14, .52), (.66, .14, .52), .055, 20, .008, m="steel"); ball((.42, 0, 1.99), .055, m="EmitCoil"); cyl((.42, 0, 1.92), (.42, 0, 1.97), .07, 16, .008, m="gun")
        P.append(part(f"Petal_{k}")); piv[f"Petal_{k}"] = tuple(Matrix.Rotation(math.radians(60 * k), 3, "Z") @ hg)
    K = V((0, 0, 1.45)); ball(K, .17, m="EmitCoil"); [slab(K, rad(a), Z, [(.10, -.30), (.20, -.22), (.25, 0), (.20, .22), (.10, .30), (.10, .22), (.155, .15), (.185, 0), (.155, -.15), (.10, -.22)], .07, "gun", .01, True) for a in range(0, 360, 90)]
    for s in (-1, 1): cyl(K + Z * s * .22, K + Z * s * .32, .13, 28, .015, .07, m="shell"); cyl(K + Z * s * .32, K + Z * s * .40, .035, 16, r2=.012, m="steel")
    P.append(part("Core")); piv["Core"] = tuple(K)
    with turned(16, X, K): tube(K - Z * .03, K + Z * .03, .42, .36, "gun", 56, .008); tube(K - Z * .012, K + Z * .012, .428, .40, "EmitCoil", 56, 0); [slab(K + rad(a) * .39, rad(a + 90), Z, rect(.16, .10, .02), .09, "shell", .01, True) for a in (0, 120, 240)]
    P.append(part("Halo")); piv["Halo"] = tuple(K); par["Halo"] = "Core"; AX = [Z.cross(rad(60 * k)) for k in range(N)]; ha = Matrix.Rotation(math.radians(16), 3, "X") @ Z; BR = (34, 8, 40, -24, 30, 12)
    pet = lambda f: {f"Petal_{k}": axis(AX[k], *f(k)) for k in range(N)}
    M = dict(Idle=clip(4, {"Core": pos(pz((0, 0), (1.9, .05), (4, 0))), "Halo": axis(ha, (0, 0), (4, 360), ease="linear")}, loop=True),
             Deploy=clip(3.6, {**pet(lambda k: ((0, -OP - 3), (.3 + .1 * k, -OP - 3), (1.3 + .1 * k, 5), (1.55 + .1 * k, -2), (1.75 + .1 * k, 0))), "Core": dict(pos=pz((0, -.36), (1.5, -.36), (2.8, .08), (3.2, -.02), (3.6, 0)), scale=sc((0, .55), (1.5, .55), (2.4, 1)), rot=rz((0, 0), (1.5, 0), (3.6, 360))), "Halo": dict(scale=sc((0, .5), (2.0, .5), (3.0, 1.06), (3.3, 1)))}, [(0, "beep"), (.3, "steam"), (1.5, "thud"), (2.0, "thud"), (2.8, "flash")]),
             Work=clip(3, {**pet(lambda k: ((0, 0), (.25 * (k % 3) + .8, 7), (.25 * (k % 3) + 1.8, -2), (3, 0))), "Core": dict(pos=pz((0, 0), (1.5, .14), (3, 0))), "Halo": axis(ha, (0, 0), (3, 1080), ease="linear")}, [(1.5, "flash")], True),
             Break=clip(2.8, {**pet(lambda k: ((.1 + .07 * k, 0), (.7 + .08 * k, BR[k] * 1.12), (.95 + .08 * k, BR[k]))), "Core": dict(pos=[(0, (0, 0, 0)), (.2, (0, 0, .12)), (.75, (.05, .03, -.50)), (.9, (.06, .04, -.44)), (1.05, (.07, .04, -.50))], rot=[(.2, (0, 0, 0)), (.75, (24, 12, 80))]), "Halo": rot([(.2, (0, 0, 0)), (.75, (-12, 10, 40))])}, [(.05, "flash"), (.2, "spark"), (.75, "thud"), (1.2, "thud"), (1.9, "steam")]))
    return P, dict(pivots=piv, parent=par, points=dict(Muzzle=tuple(K), Fx=(0, 0, .66), Use=(1.7, 0, 0)), move=dict(P_Muzzle="Core")), M, [("Deploy", [0, 1.1, 1.8, 2.8]), ("Work", [1.5]), ("Break", [2.8])]

def laser_fence():
    ZS = (.40, .78, 1.16, 1.54, 1.92); P, piv, par, heads = [], {}, {}, []
    for s in (-1, 1):
        y0 = s * 2.0; loft([(0, .30, .30, .10, 0, y0), (.12, .32, .32, .11, 0, y0)], "dark"); o = loft([(.10, .27, .27, .10, 0, y0), (.42, .21, .21, .07, 0, y0), (1.95, .17, .17, .05, 0, y0), (2.14, .22, .22, .07, 0, y0)], "shell", .02); cut(o, [box((0, y0 - s * .20, 1.16), (.17, .24, 1.76), 0)]); box((0, y0 - s * .04, 1.16), (.17, .02, 1.76), 0, m="rubber")
        for e in (-1, 1):                                                                  # 앞뒤로 버티는 다리
            slab((0, y0, 0), X * e, Z, [(.16, .10), (.62, 0), (.82, 0), (.82, .10), (.70, .20), (.34, 1.02), (.16, 1.26)], .13, "dark", .015, True); [slab((0, y0 + q * .08, 0), X * e, Z, [(.26, .22), (.62, .12), (.70, .14), (.38, .82), (.26, .98)], .05, "shell", .014, True) for q in (-1, 1)]; box((e * .76, y0, .03), (.24, .32, .06), .015, m="dark"); [cyl((e * .78, y0 + q * .10, .05), (e * .78, y0 + q * .10, .09), .028, 6, m="steel") for q in (-1, 1)]; [bt((e * x, y0 + q * .105, z), Y * q, .018) for x, z in ((.36, .72), (.58, .24)) for q in (-1, 1)]
        slab((0, y0 + s * .165, 1.25), X * -s, Z, rect(.20, .80, .04), .05, "paint2", .012, bolts=.014, inset=.04); [box((0, y0 + s * .218, 1.05 + .10 * k), (.12, .01, .04), .002, m="hazard" if k % 2 else "rubber") for k in range(5)]; hose([(0, y0 + s * .18, .55), (0, y0 + s * .36, .50), (.05, y0 + s * .42, .05), (.1, y0 + s * .8, .04)], .035)
    P.append(part("Base"))
    for s, n in ((1, "L"), (-1, "R")):
        y0 = s * 2.0; heads.append(f"Emit_{n}"); box((0, y0 - s * .11, 1.16), (.13, .10, 1.70), .012, m="dark")
        for z in ZS: q = V((0, y0 - s * .14, z)); d = Y * -s; cyl(q, q + d * .10, .062, 20, .008, m="gun"); cyl(q + d * .08, q + d * .15, .045, 20, .005, r2=.034, m="steel"); cyl(q + d * .148, q + d * .158, .026, 16, m="EmitRed"); box(q + Z * .19 if z < 1.9 else q - Z * .10, (.10, .05, .12 if z < 1.9 else .03), .01, m="shell")
        P.append(part(f"Emit_{n}")); piv[f"Emit_{n}"] = (0, y0 - s * .11, 1.16)
        loft([(2.10, .15, .15, .05, 0, y0), (2.24, .15, .15, .05, 0, y0)], "gun", .01); cyl((0, y0, 2.22), (0, y0, 2.31), .10, 24, m="EmitRed"); loft([(2.29, .19, .19, .07, 0, y0), (2.36, .22, .22, .08, 0, y0), (2.46, .12, .12, .04, 0, y0)], "shell", .015); cyl((0, y0, 2.45), (0, y0, 2.62), .010, 8, m="rubber"); P.append(part(f"Head_{n}")); piv[f"Head_{n}"] = (0, y0, 2.10)
    for k, z in enumerate(ZS): cyl((0, -1.70, z), (0, 1.70, z), .013, 12, m="EmitRed"); P.append(part(f"Beam_{k}")); piv[f"Beam_{k}"] = (0, -1.70, z)
    off = lambda K: {f"Beam_{k}": dict(scale=K(k), ease="linear") for k in range(5)}; hid = (1.0, OFF, 1.0); on = (1.0, 1.0, 1.0); em = lambda f: {f"Emit_{n}": pos(py(*[(t, s * a) for t, a in f])) for n, s in (("L", 1), ("R", -1))}; hd = lambda *K: {f"Head_{n}": pos(pz(*K)) for n in "LR"}
    M = dict(Idle=clip(4, {**off(lambda k: [(0, hid), (4, hid)]), **em([(0, .10), (4, .10)]), **hd((0, -.10), (1.6, -.085), (4, -.10))}, loop=True),
             Start=clip(2.2, {**off(lambda k: [(0, hid), (.95 + .2 * k, hid), (1.05 + .2 * k, on), (1.09 + .2 * k, (.3, 1.0, .3)), (1.13 + .2 * k, (1.6, 1.0, 1.6)), (1.25 + .2 * k, on)]), **em([(0, .10), (.4, .10), (.85, -.012), (.95, 0)]), **hd((0, -.10), (.35, .02), (.5, 0))}, [(0, "beep"), (.4, "thud"), *[(1.05 + .2 * k, "flash") for k in range(5)]]),
             Work=clip(2, {**off(lambda k: [(0, on), (.2 + .3 * k, on), (.28 + .3 * k, (1.7, 1, 1.7)), (.36 + .3 * k, (.6, 1, .6)), (.44 + .3 * k, on), (2, on)]), **hd((0, 0), (1, .012), (2, 0))}, loop=True),
             Stop=clip(1.4, {**off(lambda k: [(0, on), (.1 * (4 - k) + .02, on), (.1 * (4 - k) + .10, (.2, 1, .2)), (.1 * (4 - k) + .12, hid)]), **em([(.6, 0), (1.1, .11), (1.2, .10)]), **hd((.8, 0), (1.3, -.10))}, [(0, "beep"), (1.1, "thud")]),
             Break=clip(2.0, {**off(lambda k: [(0, on), (.08 + .06 * k, (.3, 1, .3)), (.14 + .06 * k, (2, 1, 2)), (.24 + .06 * k, hid)]), "Head_R": dict(pos=[(0, (0, 0, 0)), (.3, (0, 0, .12)), (.8, (.06, -.05, .0))], rot=[(.2, (0, 0, 0)), (.8, (26, 18, 10)), (1.0, (20, 14, 10))]), "Emit_R": rot(rx((.3, 0), (.9, -5), (1.1, -4))), "Head_L": pos(pz((.3, 0), (.7, -.10)))}, [(.05, "flash"), (.2, "spark"), (.8, "thud"), (1.3, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Fx=(0, -2, 2.2), Muzzle=(0, 1.7, 1.16))), M, [("Start", [0, 1.5]), ("Break", [2.0])]

def radar_mast():
    loft([(.10, .44, .44, .18), (.24, .48, .48, .19), (.56, .34, .34, .13), (.70, .30, .30, .11)], "shell", .025); loft([(.05, .36, .36, .14), (.14, .40, .40, .15)], "dark"); tr = lambda z0, z1, r, m="shell": loft([(z0, r, r, r * .38), (z1, r, r, r * .38)], m, .012)
    tr(.66, 1.86, .175); [tr(z, z + .10, .205, "dark") for z in (.72, 1.78)]
    for a in range(0, 360, 90):
        with turned(a): panel((.170, 0, 1.30), .19, .78, t=.02, c_=.03, bolts=.012, inset=.035); [slab((.40, s * .125, .40), X, Z, [(-.12, -.12), (.10, -.12), (.10, .05), (.04, .12), (-.04, .12), (-.12, .02)], .06, "gun", .01, True) for s in (-1, 1)]
        with turned(a + 45): lamp((.485, 0, .23), .10, .03, v=V((-.14, 0, .32))) if a in (0,) else panel((.475, 0, .20), .22, .10, "dark", v=V((-.14, 0, .32)), bolts=0)
    with turned(-45): box((.56, 0, .55), (.20, .36, .26), .02, m="dark"); console((.68, 0, .68), .30, .20, .7)
    with turned(135): hose([(.45, 0, .22), (.62, 0, .20), (.72, .02, .05), (1.3, .1, .05)], .045)
    P = [part("Base")]; piv, par = {}, {}
    for k in range(4):                                                                     # 펴서 버티는 다리
        with turned(90 * k): slab((0, 0, 0), X, Z, [(.38, .34), (.52, .34), (1.22, .10), (1.36, .10), (1.36, .20), (1.24, .24), (.54, .52), (.38, .50)], .13, "dark", .015, True); [slab((0, s * .075, 0), X, Z, [(.56, .38), (1.14, .17), (1.18, .22), (.60, .45)], .045, "shell", .012, True) for s in (-1, 1)]; cyl((1.29, 0, .04), (1.29, 0, .30), .05, 16, .006, m="steel"); cyl((1.29, 0, 0), (1.29, 0, .05), .17, 24, .012, m="dark"); cyl((1.29, 0, .20), (1.29, 0, .27), .075, 20, .008, m="gun"); cyl((.42, -.17, .43), (.42, .17, .43), .045, 16, .006, m="steel")
        P.append(part(f"Leg_{k}")); piv[f"Leg_{k}"] = tuple(rad(90 * k) * .42 + Z * .43)
    tr(1.30, 3.00, .125, "gun"); tr(2.90, 3.02, .150, "dark"); [box((e * .125 * (1 - i), e * .125 * i, 2.35), (.02 if not i else .10, .10 if not i else .02, 1.0), .004, m="shell") for e in (-1, 1) for i in (0, 1)]; P.append(part("Mast_1")); piv["Mast_1"] = (0, 0, 1.86)
    tr(2.40, 4.16, .085, "steel"); cyl((0, 0, 4.06), (0, 0, 4.20), .15, 28, .015, m="dark"); cyl((0, 0, 4.19), (0, 0, 4.215), .12, 28, m="EmitCoil"); P.append(part("Mast_2")); piv["Mast_2"] = (0, 0, 3.0); par["Mast_2"] = "Mast_1"
    # 도는 머리: 넓고 휜 격자 안테나
    zc = 4.78; cyl((0, 0, 4.21), (0, 0, 4.32), .17, 32, .015, m="gun"); loft([(4.30, .20, .18, .06, -.04, 0), (4.44, .18, .20, .06, -.06, 0), (4.62, .10, .16, .05, -.10, 0)], "shell", .018); loft([(-.42, .20, .19, .06, 0, zc), (-.36, .26, .25, .08, 0, zc), (-.14, .26, .25, .08, 0, zc)], "shell", .02, "x"); [box((-.43, 0, zc - .10 + .05 * k), (.03, .26, .018), 0, m="rubber") for k in range(5)]
    def web(y0, y1, x0, x1, h0, h1):                                                       # 격자 한 폭(끝으로 갈수록 앞으로 휘고 낮아진다)
        d = V((x1 - x0, y1 - y0, 0)); L = d.length; u = d.normalized(); c = V((x0, y0, zc))
        for w, m, t, b in (((0, .045), "dark", .09, .008),): [slab(c, u, Z, [(0, s * h0), (L, s * h1), (L, s * (h1 + .05)), (0, s * (h0 + .05))][::s], .08, "shell", .012, True) for s in (-1, 1)]
        for k in range(9): f = -1 + 2 * (k + .5) / 9; slab(c, u, Z, [(0, f * h0 - .014), (L, f * h1 - .014), (L, f * h1 + .014), (0, f * h0 + .014)], .035, "gun", 0, True)
        for e in (.02, .5, .98): h = h0 + (h1 - h0) * e; box(c + u * L * e - X * .035, (.05, .035, h * 2 + .08), .006, m="dark")
    web(-.62, 0, .02, 0, .36, .38); web(0, .62, 0, .02, .38, .36); box((-.10, 0, zc), (.12, .30, .56), .015, m="dark"); slab((0, 0, 0), X, Z, [(-.04, 4.36), (.10, 4.30), (.66, 4.34), (.74, 4.44), (.74, 4.70), (.66, 4.70), (.64, 4.48), (.10, 4.42)], .06, "gun", .01, True); box((.70, 0, zc), (.12, .30, .16), .02, m="shell"); box((.635, 0, zc), (.012, .24, .09), 0, m="EmitCoil"); cyl((-.25, 0, zc + .24), (-.25, 0, zc + .34), .045, 16, .006, m="dark"); cyl((-.25, 0, zc + .33), (-.25, 0, zc + .40), .035, 16, .006, m="EmitRed"); P.append(part("Yaw")); piv["Yaw"] = (0, 0, 4.21); par["Yaw"] = "Mast_2"
    for n, s in (("Wing_L", 1), ("Wing_R", -1)): web(*((.65, 1.22, .03, .16, .355, .25) if s > 0 else (-.65, -1.22, .03, .16, .355, .25))); cyl((.03, s * .635, zc - .30), (.03, s * .635, zc + .30), .028, 14, .004, m="steel"); P.append(part(n)); piv[n] = (.03, s * .635, zc); par[n] = "Yaw"
    leg = lambda k, *K: axis(rad(90 * k).cross(Z), *K); R = range(4)
    M = dict(Idle=clip(8, dict(Yaw=rot(rz((0, 0), (8, 360)), ease="linear")), loop=True), Work=clip(3, dict(Yaw=rot(rz((0, 0), (3, 360)), ease="linear")), [(1.5, "beep")], True),
             Deploy=clip(5, {**{f"Leg_{k}": leg(k, (0, 84), (.2 + .12 * k, 84), (.95 + .12 * k, -1.5), (1.1 + .12 * k, 1.5), (1.25 + .12 * k, 0)) for k in R}, "Mast_1": pos(pz((0, -1.10), (1.5, -1.10), (2.6, .02), (2.75, 0))), "Mast_2": pos(pz((0, -1.10), (2.2, -1.10), (3.3, .02), (3.45, 0))), "Wing_L": rot(rz((0, -166), (3.3, -166), (4.2, 5), (4.45, 0))), "Wing_R": rot(rz((0, 166), (3.5, 166), (4.4, -5), (4.65, 0))), "Yaw": rot(rz((0, -24), (4.3, -24), (5, 0)))}, [(0, "beep"), *[(.95 + .12 * k, "thud") for k in R], (1.5, "steam"), (2.6, "thud"), (3.3, "thud"), (4.4, "thud")]),
             Break=clip(3, {"Yaw": rot([(0, (0, 0, 0)), (.6, (0, 0, 70)), (1.3, (14, 26, 118)), (1.5, (11, 21, 112)), (1.7, (12, 23, 114))]), "Mast_2": dict(pos=pz((.5, 0), (1.2, -.75), (1.3, -.70), (1.45, -.73)), rot=ry((.5, 0), (1.2, 3))), "Wing_L": rot(rz((.4, 0), (1.3, -70), (1.6, -52))), "Wing_R": rot([(.6, (0, 0, 0)), (1.4, (24, 0, 30)), (1.6, (18, 0, 22))])}, [(.05, "flash"), (.5, "spark"), (1.2, "thud"), (1.7, "steam"), (2.2, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Fx=(0, 0, 4.2), Use=tuple(rad(-45) * 1.35))), M, [("Deploy", [0, 1.1, 2.6, 3.9]), ("Break", [3])]

def med_pod():
    x_ = lambda x, w, z0, z1, c: (x, w, (z1 - z0) / 2, c, 0, (z0 + z1) / 2)
    loft([x_(-1.30, .44, .16, .66, .12), x_(-1.12, .58, .10, .72, .14), x_(1.02, .58, .10, .72, .14), x_(1.22, .48, .16, .66, .12)], "shell", .03, "x"); loft([x_(-1.05, .44, .02, .16, .05), x_(.98, .44, .02, .16, .05)], "dark", .015, "x"); [box((x, s * .46, .04), (.34, .26, .08), .02, m="dark") for x in (-.85, .80) for s in (-1, 1)]
    slab((0, 0, .70), X, Y, [(-1.05, -.50), (1.04, -.50), (1.12, -.40), (1.12, .40), (1.04, .50), (-1.05, .50)], .045, "dark", .01); [box((.10, s * .43, .752), (1.80, .035, .014), 0, m="EmitWhite") for s in (-1, 1)]; [box((.10, s * .30, .75), (1.9, .04, .03), .004, m="steel") for s in (-1, 1)]
    for s in (-1, 1):
        for x, w, m in ((-.62, .56, "paint2"), (.02, .56, "shell"), (.66, .56, "paint2")): slab((x, s * .575, .42), X * -s, Z, rect(w, .32, .07), .035, m, .014, bolts=.018, inset=.06)
        box((.02, s * .615, .42), (.34, .010, .035), .002, m="EmitGreen"); cyl((-.95, s * .57, .42), (-.95, s * .62, .42), .10, 24, .01, m="dark"); cyl((-.95, s * .615, .42), (-.95, s * .63, .42), .07, 6, m="steel")
    lamp((1.222, 0, .42), .34, .035, "EmitGreen"); [bt((1.215, s * .32, .42), X, .022) for s in (-1, 1)]
    # 머리맡 기계: 약통과 조작반
    loft([x_(-1.42, .44, .62, 1.40, .13), x_(-1.32, .52, .60, 1.50, .15), x_(-.92, .52, .60, 1.50, .15), x_(-.84, .47, .64, 1.45, .13)], "shell", .028, "x"); box((-1.12, 0, 1.51), (.36, .50, .05), .015, m="dark"); [cyl((-1.12, y, 1.52), (-1.12, y, 1.72), .075, 24, m="EmitGreen" if y else "EmitWhite") for y in (-.17, 0, .17)]; [(cyl((-1.12, y, 1.52), (-1.12, y, 1.57), .092, 24, .008, m="gun"), cyl((-1.12, y, 1.68), (-1.12, y, 1.77), .092, 24, .012, m="dark"), [box((-1.12 + .085 * math.cos(q), y + .085 * math.sin(q), 1.62), (.02, .02, .14), 0, (0, 0, q), m="gun") for q in (0, 1.57, 3.14, 4.71)]) for y in (-.17, 0, .17)]
    with turned(180): grille((1.415, 0, 1.0), .50, .34, 7); lamp((1.42, 0, 1.28), .30, .03, "EmitGreen")
    with turned(-90, Z, (-1.12, 0, 0)): console((-1.12 + .60, 0, 1.15), .32, .24, .45); box((-1.12 + .50, 0, 1.08), (.12, .30, .20), .02, m="dark")
    slab((-1.12, .52, 1.10), X * -1, Z, rect(.32, .44, .07), .035, "paint2", .012, bolts=.018, inset=.055); hose([(-1.30, .50, .85), (-1.40, .66, .80), (-1.20, .74, .55), (-1.0, .62, .42)], .03); hose([(-1.36, -.2, .30), (-1.56, -.2, .28), (-1.62, -.22, .05), (-2.0, -.3, .05)], .045); [cyl((-.86, s * .40, 1.38), (-.86, s * .28, 1.38), .06, 20, .008, m="gun") for s in (-1, 1)]
    P = [part("Base")]
    # 유리 뚜껑: 굵은 테와 등뼈
    for x, t in ((-.76, .10), (.18, .08), (1.08, .12)): arch(x, t, .545, .755, 1.36, .055, "shell", .014)
    arch(.16, 1.80, .525, .765, 1.340, .018, "Glass", 0); slab((.16, 0, 0), Y, Z, [(-.17, 1.335), (.17, 1.335), (.13, 1.385), (-.13, 1.385)], 1.86, "shell", .014, True); box((.16, 0, 1.39), (1.2, .06, .02), .004, m="dark"); [box((.16, s * .525, .785), (1.86, .05, .06), .010, m="dark") for s in (-1, 1)]
    slab((1.10, 0, 0), Y, Z, [(-.50, .765), (.50, .765), (.50, 1.02), (.295, 1.325), (-.295, 1.325), (-.50, 1.02)], .02, "Glass", 0); box((1.14, 0, .80), (.06, .60, .07), .014, m="gun"); box((1.175, 0, .80), (.01, .20, .025), 0, m="EmitWhite"); [slab((-.80, s * .34, 1.36), X, Z, [(-.14, -.05), (.10, -.05), (.10, .04), (-.02, .08), (-.14, .06)], .07, "gun", .01, True) for s in (-1, 1)]; P.append(part("Lid"))
    arch(-.62, .10, .455, .775, 1.27, .05, "gun", .010); arch(-.62, .035, .448, .775, 1.262, .062, "EmitCoil", 0); box((-.62, 0, 1.225), (.16, .20, .07), .015, m="dark"); cyl((-.62, 0, 1.14), (-.62, 0, 1.20), .045, 20, r2=.06, m="steel"); P.append(part("Scanner"))
    box((.10, 0, .772), (1.80, .56, .028), .006, m="gun"); [box((.10, s * .285, .775), (1.80, .03, .045), .006, m="steel") for s in (-1, 1)]; P.append(part("Rail"))
    slab((.10, 0, .790), X, Y, rect(1.86, .70, .16), .045, "shell", .015)
    for x0, x1 in ((-.40, -.08), (-.06, .30), (.32, .66), (.68, .99)): box(((x0 + x1) / 2, 0, .855), (x1 - x0, .56, .07), .026, m="pillow")
    box((-.60, 0, .875), (.32, .42, .10), .04, m="fabric"); [slab((.0, s * .33, .835), X, Y * s, [(-.55, -.02), (.55, -.02), (.50, .03), (-.50, .03)], .06, "dark", .01) for s in (-1, 1)]; [box((x, 0, .892), (.05, .60, .010), .003, m="orange") for x in (-.07, .50)]; box((1.045, 0, .815), (.02, .34, .03), .006, m="EmitGreen"); P.append(part("Bed"))
    piv = dict(Lid=(-.86, 0, 1.38), Scanner=(-.62, 0, .775), Rail=(.10, 0, .77), Bed=(.10, 0, .79)); par = {}
    M = dict(Idle=clip(5, dict(Scanner=pos(px((0, 0), (2.4, .10), (5, 0)))), loop=True),
             Open=clip(3.6, dict(Lid=rot(ry((0, 0), (.25, 1.0), (1.5, -66), (1.75, -61), (2.0, -62))), Rail=pos(px((0, 0), (1.5, 0), (2.8, .72), (3.0, .70))), Bed=pos(px((0, 0), (1.5, 0), (3.0, 1.43), (3.25, 1.395), (3.45, 1.40)))), [(0, "beep"), (.25, "steam"), (1.5, "thud"), (3.0, "thud")]),
             Work=clip(4, dict(Scanner=pos(px((0, 0), (1.8, 1.50), (2.1, 1.50), (3.8, 0), (4, 0))), Bed=pos(pz((0, 0), (2, .008), (4, 0)))), [(0, "beep"), (1.9, "beep")], True),
             Break=clip(2.6, dict(Lid=rot([(0, (0, 0, 0)), (.3, (0, -30, 0)), (.8, (3, -12, 2)), (1.0, (4, -19, 3)), (1.25, (4, -15, 3))]), Scanner=dict(pos=px((.2, 0), (.7, .72)), rot=[(.4, (0, 0, 0)), (1.0, (0, 13, 5)), (1.2, (0, 10, 5))]), Rail=pos(px((.5, 0), (1.2, .30))), Bed=dict(pos=px((.5, 0), (1.3, .55)), rot=ry((.9, 0), (1.3, 3.5)))), [(.05, "flash"), (.2, "steam"), (.8, "thud"), (1.3, "thud"), (1.9, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Use=(-1.12, -1.15, 0), Out=(2.6, 0, 0), Fx=(-.7, 0, .8))), M, [("Open", [0, 1.4, 3.6]), ("Work", [1.0]), ("Break", [2.6])]

def charging_dock():
    PX = -.10; loft([(0, .50, .62, .16, -.05, 0), (.12, .54, .66, .17, -.05, 0)], "dark"); loft([(.10, .48, .60, .16, -.05, 0), (.30, .44, .56, .15, -.05, 0), (.62, .28, .40, .11, -.12, 0), (.86, .34, .44, .13, -.10, 0)], "shell", .025)
    # 앞: 비스듬한 전지 자리 넷
    v = V((-.30, 0, .52)).normalized(); n = Y.cross(v); q0 = V((.40, 0, .47)); slab(q0 - n * .10, Y, v, rect(1.16, .56, .07), .12, "dark", .02); piv, par, cells = {}, {}, []
    for y in (-.405, -.135, .135, .405): slab(q0 + n * .02 + Y * y, Y, v, rect(.225, .46, .03), .006, "rubber", 0); [slab(q0 + n * .02 + Y * (y + s * .121), Y, v, rect(.024, .50, .006), .08, "shell", .006) for s in (-1, 1)]; slab(q0 + n * .02 + Y * y + v * .262, Y, v, rect(.225, .035, .006), .07, "shell", .006)
    slab(q0 + n * .02 - v * .268, Y, v, rect(1.12, .04, .01), .10, "gun", .008)
    with turned(180): panel((.42, 0, .42), .62, .30, "dark", v=V((-.16, 0, .32)), bolts=.02); hose([(.44, .1, .30), (.62, .1, .28), (.70, .12, .05), (1.1, .2, .05)], .045)
    [slab((-.05, s * .52, .44), X * -s, V((0, -s * .16, .32)), rect(.44, .28, .06), .03, "paint2", .010, bolts=.016, inset=.05) for s in (-1, 1)]
    # 위: 드론이 앉는 둥근 판
    C = V((PX, 0, 0)); cyl(C + Z * .84, C + Z * .92, .46, 48, .015, .60, m="dark"); tube(C + Z * .91, C + Z * .99, .64, .50, "shell", 56, .014); cyl(C + Z * .90, C + Z * .962, .505, 56, m="gun"); cyl(C + Z * .95, C + Z * .972, .485, 56, m="EmitCoil"); cyl(C + Z * .95, C + Z * .980, .455, 56, .005, m="steel"); [slab(C + Z * .98, rad(a), Z.cross(rad(a)), [(.16, -.02), (.40, -.035), (.40, .035), (.16, .02)], .005, "rubber", 0) for a in range(0, 360, 45)]
    [slab(C + Z * .985 + rad(a) * .57, rad(a), Z.cross(rad(a)), rect(.07, .16, .01), .012, "hazard" if a % 120 else "gun", .003) for a in range(0, 360, 60)]; [box(C + rad(a) * .635 + Z * .93, (.06, .20, .10), .010, (0, 0, math.radians(a)), m="gun") for a in (60, 180, 300)]
    # 뒤 기둥
    slab((0, 0, 0), X, Z, [(-.94, .10), (-.56, .10), (-.62, .40), (-.80, .62), (-.80, 1.72), (-.94, 1.80), (-1.02, 1.72), (-1.02, .30)], .20, "dark", .018, True); [slab((0, s * .115, 0), X, Z, [(-.92, .50), (-.84, .62), (-.84, 1.60), (-.90, 1.70), (-.98, 1.66), (-.98, .56)], .06, "shell", .014, True) for s in (-1, 1)]; box((-.90, 0, .06), (.42, .40, .12), .02, m="dark"); lamp((-.80, 0, 1.40), .06, .30); cyl((-.90, 0, 1.76), (-.90, 0, 1.86), .10, 24, .012, m="gun"); P = [part("Base")]
    for k in range(4): box(q0 + n * .034 + Y * (-.45 + .27 * k + .045) + v * .264 + n * .058, (.012, .12, .022), .002, (0, -math.atan2(.30, .52), 0), m="EmitCoil"); P.append(part(f"Pip_{k:02d}"))
    for k, y in enumerate((-.405, -.135, .135, .405)):
        c = q0 + Y * y + n * .026 - v * .01; slab(c, Y, v, rect(.195, .43, .04), .085, "paint2" if k % 2 else "shell", .018); slab(c + n * .083, Y, v, rect(.13, .16, .03), .012, "dark", .005); slab(c + n * .094 + v * .03, Y, v, rect(.08, .022, .004), .005, "EmitCoil", 0); p, q = c + n * .085 + v * .15 - Y * .06, c + n * .085 + v * .15 + Y * .06; hose([p, p + n * .05, q + n * .05, q], .014, "steel"); slab(c - v * .15 + n * .084, Y, v, rect(.14, .035, .006), .006, "hazard" if k == 2 else "gun", .002); P.append(part(f"Cell_{k}")); piv[f"Cell_{k}"] = tuple(c)
    for k, a in enumerate((60, 180, 300)):                                                  # 드론을 잡는 집게
        with turned(a, Z, C): slab(C, X, Z, [(.60, .90), (.72, .90), (.80, 1.02), (.76, 1.22), (.62, 1.33), (.50, 1.33), (.50, 1.27), (.60, 1.25), (.68, 1.16), (.70, 1.05), (.60, .98)], .09, "shell", .014, True); slab(C, X, Z, [(.44, 1.23), (.54, 1.25), (.54, 1.36), (.44, 1.36)], .14, "rubber", .012, True); cyl(C + V((.665, -.10, .935)), C + V((.665, .10, .935)), .04, 16, .006, m="steel")
        P.append(part(f"Claw_{k}")); piv[f"Claw_{k}"] = tuple(C + rad(a) * .665 + Z * .935)
    B = V((-.90, 0, 1.86)); limb(B + Z * .07 - X * .06, B + V((.80, 0, .12)), Y, .085, .055, .15); cyl(B, B + Z * .15, .09, 24, .010, m="dark"); hose([B + V((-.04, .06, .12)), B + V((.25, .10, .26)), B + V((.62, .06, .22)), B + V((.80, 0, .16))], .02); cyl(B + V((.80, 0, 0)), B + V((.80, 0, .18)), .075, 24, .010, m="gun"); P.append(part("Boom")); piv["Boom"] = tuple(B)
    e = B + X * .80; cyl(e - Z * .22, e + Z * .16, .032, 16, m="steel"); cyl(e - Z * .34, e - Z * .20, .065, 24, .012, m="shell"); cyl(e - Z * .40, e - Z * .34, .045, 16, .004, m="gun"); cyl(e - Z * .285, e - Z * .265, .068, 24, m="EmitCoil"); P.append(part("Plug")); piv["Plug"] = tuple(e); par["Plug"] = "Boom"
    cl = lambda k, *K: axis(Z.cross(rad((60, 180, 300)[k])), *K); G = 17
    pp = lambda L, c: {f"Pip_{k:02d}": dict(scale=sc((0, (1, 1, 1)), (c + L * k / 8 + .01, (1, 1, 1)), (c + L * k / 8 + .12, (1, OFF, 1)), (c + L * k / 8 + .5, (1, OFF, 1)), (c + L * k / 8 + .62, (1, 1, 1)), (L, (1, 1, 1)))) for k in range(4)}
    M = dict(Idle=clip(4, {"Boom": rot(rz((0, 40), (2, 42), (4, 40))), **pp(4, .2)}, loop=True),
             Start=clip(3, {"Boom": rot(rz((0, 40), (.3, 40), (1.2, -1.5), (1.4, 0))), "Plug": pos(pz((0, 0), (1.5, 0), (2.2, -.17), (2.4, -.16))), **{f"Claw_{k}": cl(k, (0, 0), (.9 + .1 * k, 22), (1.5 + .1 * k, 22), (2.1 + .1 * k, -G - 2), (2.3 + .1 * k, -G)) for k in range(3)}}, [(0, "beep"), (1.2, "thud"), (2.2, "thud"), (2.3, "spark")]),
             Work=clip(2.4, {"Plug": pos(pz((0, -.16), (1.2, -.152), (2.4, -.16))), **{f"Claw_{k}": cl(k, (0, -G), (1.2, -G + 1.5), (2.4, -G)) for k in range(3)}, **pp(2.4, .05)}, [(1.2, "beep")], True),
             Use=clip(1.8, {"Cell_1": pos(al(n, (0, 0), (.15, -.01), (.6, .17), (.75, .155), (1.2, .155), (1.7, 0)))}, [(.1, "beep"), (1.65, "thud")]),
             Break=clip(2.2, {"Boom": rot([(0, (0, 0, 0)), (.4, (0, -8, 20)), (1.0, (0, 27, 34)), (1.2, (0, 21, 33)), (1.4, (0, 24, 33))]), "Claw_0": cl(0, (.1, 0), (.7, 85), (.9, 72)), "Claw_2": cl(2, (.2, 0), (.8, -24)), "Cell_2": dict(pos=al(n * .9 - v * .5, (.3, 0), (.8, .20)), rot=ry((.4, 0), (.8, 14))), **{f"Pip_{k:02d}": dict(scale=sc((0, 1), (.2 + .1 * k, 1), (.25 + .1 * k, OFF))) for k in range(4)}}, [(.05, "flash"), (.3, "spark"), (1.0, "thud"), (1.5, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Use=(1.35, 0, 0), Out=(PX, 0, .985), Fx=(PX, 0, 1.4))), M, [("Start", [0, 1.45, 3]), ("Use", [.7]), ("Break", [2.2])]

def repair_station():
    # 바닥 보와 들어 올리는 받침
    for s in (-1, 1):
        y = s * 2.35; loft([(-2.70, .16, .06, .02, y, .08), (-2.52, .26, .10, .04, y, .10), (2.52, .26, .10, .04, y, .10), (2.70, .16, .06, .02, y, .08)], "dark", .015, "x"); [box((0, y + e * .13, .215), (4.9, .06, .05), .006, m="steel") for e in (-1, 1)]; [slab((e * 2.52, y, 0), X * e, Z, [(-.08, .18), (.10, .18), (.10, .30), (.02, .42), (-.08, .42)], .40, "shell", .018, True) for e in (-1, 1)]; [box((e * 2.43, y, .36), (.02, .30, .06), .004, m="hazard") for e in (-1, 1)]
        [panel_y((x, y + s * .255, .10), s, .70, .12) for x in (-1.5, -.5, .5, 1.5)]
        slab((0, s * .95, 0), X, Y, [(-1.95, -.30), (1.95, -.30), (2.05, -.20), (2.05, .20), (1.95, .30), (-1.95, .30), (-2.05, .20), (-2.05, -.20)], .07, "dark", .015); [cyl((x, s * .95, .06), (x, s * .95, .13), .17, 28, .012, m="gun") for x in (-1.3, 1.3)]
    [box((x, 0, .03), (.22, 4.3, .06), .012, m="dark") for x in (-1.3, 1.3)]; box((2.25, -2.95, .45), (.36, .50, .90), .03, m="dark"); slab((2.44, -2.95, .40), Y, Z, rect(.40, .56, .06), .03, "shell", .012, bolts=.016, inset=.05); console((2.36, -2.95, 1.02), .40, .28, .6); P = [part("Base")]; piv, par = {}, {}
    for s in (-1, 1):
        slab((0, s * .95, .13), X, Y, [(-1.85, -.26), (1.85, -.26), (2.02, -.16), (2.02, .16), (1.85, .26), (-1.85, .26), (-2.02, .16), (-2.02, -.16)], .09, "shell", .018); [slab((x, s * .95, .215), X, Y, rect(.40, .42, .04), .02, "tread", 0) for x in np.linspace(-1.5, 1.5, 7)]; [cyl((x, s * .95, -.50), (x, s * .95, .16), .10, 24, m="steel") for x in (-1.3, 1.3)]; [box((e * 1.98, s * .95, .20), (.04, .26, .03), .004, m="hazard") for e in (-1, 1)]
    P.append(part("Lift")); piv["Lift"] = (0, 0, .13)
    # 문틀: 레일을 타고 앞뒤로 간다
    for s in (-1, 1):
        y = s * 2.35; loft([(-.62, .20, .13, .05, y, .36), (.62, .20, .13, .05, y, .36)], "shell", .02, "x"); [cyl((x, y + e * .13 - .03, .27), (x, y + e * .13 + .03, .27), .085, 20, .008, m="steel") for x in (-.42, .42) for e in (-1, 1)]
        slab((0, y, 0), X, Z, [(-.54, .44), (.54, .44), (.40, .86), (.24, 2.60), (.24, 3.10), (-.24, 3.10), (-.24, 2.60), (-.40, .86)], .20, "dark", .02, True); [slab((0, y + e * .125, 0), X, Z, [(-.42, .56), (.42, .56), (.31, .92), (.24, 1.60), (-.24, 1.60), (-.31, .92)], .06, "shell", .018, True) for e in (-1, 1)]; [slab((0, y + e * .125, 0), X, Z, [(-.21, 1.72), (.21, 1.72), (.16, 2.62), (-.16, 2.62)], .06, "paint2", .014, True) for e in (-1, 1)]; [bt((x, y + s * .155, z), Y * s, .028) for x, z in ((-.30, .66), (.30, .66), (-.17, 1.50), (.17, 1.50), (-.12, 2.50), (.12, 2.50))]
        slab((0, 0, 0), Y * s, Z, [(1.75, 3.0), (2.32, 2.42), (2.32, 2.70), (1.98, 3.04)], .16, "shell", .015, True); cyl((-.36, y + s * .16, .46), (-.12, y + s * .16, .46), .10, 24, .012, m="gun"); slab((.18, y - s * .13, 1.9), X * s, Z, rect(.05, .60, .01), .02, "dark", .004); box((.262, y, 2.0), (.012, .05, .8), 0, m="EmitCoil"); box((.245, y, 2.0), (.03, .10, .86), .006, m="dark")
    slab((0, 0, 0), Y, Z, [(-2.50, 3.06), (2.50, 3.06), (2.50, 3.34), (2.30, 3.52), (-2.30, 3.52), (-2.50, 3.34)], .46, "shell", .03, True); box((0, 0, 3.08), (.30, 4.0, .10), .012, m="dark")
    for e in (-1, 1): [slab((e * .23, y, 3.30), Y * e, Z, rect(.78, .24, .05), .03, "paint2" if abs(y) > .5 else "dark", .012, bolts=.018 if abs(y) > 1 else 0, inset=.05) for y in (-1.75, -.875, 0, .875, 1.75)]; [box((e * .264, y, 3.30), (.012, .46, .05), 0, m="EmitWhite") for y in (0,)]
    [(cyl((0, y, 3.50), (0, y, 3.60), .09, 20, .01, m="dark"), cyl((0, y, 3.59), (0, y, 3.70), .06, 20, .01, m="EmitAmber")) for y in (-2.2, 2.2)]; [slab((0, s * 1.15, 0), X, Z, [(-.20, 3.06), (.20, 3.06), (.13, 2.80), (-.13, 2.80)], .34, "gun", .016, True) for s in (-1, 1)]
    hose([(-.2, -2.2, 3.4), (-.34, -1.6, 3.44), (-.34, 1.6, 3.44), (-.2, 2.2, 3.4)], .035); P.append(part("Gantry")); piv["Gantry"] = (0, 0, .20)
    # 양쪽 수리 팔: 어깨 → 팔꿈치 → 공구
    J = {}
    for n, s in (("L", 1), ("R", -1)):
        S, E, W = V((0, s * 1.15, 2.84)), V((0, s * 1.72, 2.12)), V((0, s * 1.18, 1.62)); J[n] = S, E, W
        joint(S, X, .21, .27); limb(S, E, X, .20, .16, .34, ends=(.16, .12)); [cyl(E + X * e * .15, E + X * e * .24, .18, 28, .014, m="dark") for e in (-1, 1)]; [ram(S + V((e * .11, s * .24, -.04)), E + V((e * .11, s * .19, .16)), .055) for e in (-1, 1)]; P.append(part(f"Arm_{n}")); piv[f"Arm_{n}"] = tuple(S); par[f"Arm_{n}"] = "Gantry"
        joint(E, X, .14, .245); limb(E, W, X, .155, .11, .26, "paint2", (.17, .10)); hose([E + V((.15, 0, .15)), E + V((.21, -s * .20, .06)), W + V((.18, s * .12, .17)), W + V((.13, 0, .03))], .025); [cyl(W + X * e * .09, W + X * e * .17, .115, 24, .012, m="dark") for e in (-1, 1)]; P.append(part(f"Fore_{n}")); piv[f"Fore_{n}"] = tuple(E); par[f"Fore_{n}"] = f"Arm_{n}"
        d = V((0, -s * .5, -.866)); big = turned(0); big.M = Matrix.Translation(W) @ Matrix.Scale(1.5, 4) @ Matrix.Translation(-W); big.__enter__(); joint(W, X, .06, .125)
        if s > 0:                                                                          # 용접 머리
            cyl(W, W + d * .16, .075, 24, .010, m="gun"); cyl(W + d * .15, W + d * .30, .095, 6, .012, m="shell"); cyl(W + d * .30, W + d * .42, .06, 20, r2=.022, m="dark"); cyl(W + d * .42, W + d * .50, .012, 12, m="copper"); cyl(W + d * .295, W + d * .31, .078, 24, m="EmitCoil"); hz = X.cross(d); slab(W + d * .36 + hz * .14, X, d, rect(.26, .26, .05), .012, "Glass", 0, True); box(W + d * .24 + hz * .12, (.05, .05, .10), .008, m="gun"); lens(W + V((.10, 0, -.10)), .03)
        else:                                                                              # 집게 머리
            cyl(W, W + d * .16, .08, 24, .010, m="gun"); cyl(W + d * .14, W + d * .24, .12, 28, .014, m="shell"); cyl(W + d * .235, W + d * .25, .09, 24, m="EmitCoil")
        big.__exit__(); P.append(part(f"Tool_{n}")); piv[f"Tool_{n}"] = tuple(W); par[f"Tool_{n}"] = f"Fore_{n}"
        if s < 0:
            u = X.cross(d).normalized()
            for i, e in enumerate((-1, 1)): c = W + d * .24; big.__enter__(); slab(c, u * e, d, [(.03, -.02), (.10, .02), (.15, .14), (.12, .26), (.03, .34), (.02, .29), (.075, .22), (.085, .14), (.03, .08)], .08, "steel", .010, True); big.__exit__(); P.append(part(f"Jaw_{i}")); piv[f"Jaw_{i}"] = tuple(W + d * .36 + u * e * .09); par[f"Jaw_{i}"] = "Tool_R"
    M = dict(Idle=clip(6, {"Arm_L": rot(rx((0, 0), (3, -3), (6, 0))), "Fore_L": rot(rx((0, 0), (3, 4), (6, 0))), "Arm_R": rot(rx((0, 0), (2.5, 3), (6, 0))), "Tool_R": rot(rx((0, 0), (3, -8), (6, 0)))}, loop=True),
             Work=clip(8, {"Gantry": pos(px((0, 0), (1.4, 1.35), (3.6, 1.35), (5.4, -1.35), (7.0, -1.35), (8, 0))), "Lift": pos(pz((0, .42), (4, .44), (8, .42))),
                           "Arm_L": rot(rx((0, 0), (1.5, -26), (1.8, -22), (2.6, -28), (3.6, -22), (5.4, -8), (6.0, -30), (6.8, -26), (8, 0))), "Fore_L": rot(rx((0, 0), (1.6, 24), (2.6, 14), (3.6, 24), (5.4, 8), (6.0, 26), (8, 0))), "Tool_L": rot(rx((0, 0), (1.6, 14), (2.6, 24), (3.6, 10), (6.0, 16), (8, 0))),
                           "Arm_R": rot(rx((0, 0), (1.2, 6), (2.0, 24), (3.2, 20), (4.4, 0), (6.2, 27), (8, 0))), "Fore_R": rot(rx((0, 0), (2.0, -20), (3.2, -10), (4.4, 6), (6.2, -22), (8, 0))), "Tool_R": rot(rx((0, 0), (2.0, -12), (4.4, 20), (6.2, -10), (8, 0))),
                           "Jaw_0": axis(X, (0, 0), (1.6, 20), (2.1, -8), (4.2, -8), (4.6, 20), (6.4, -8), (8, 0)), "Jaw_1": axis(X, (0, 0), (1.6, -20), (2.1, 8), (4.2, 8), (4.6, -20), (6.4, 8), (8, 0))}, [(1.8, "spark"), (2.2, "spark"), (2.7, "spark"), (3.2, "spark"), (6.1, "spark"), (6.6, "spark"), (2.1, "thud")], True),
             Start=clip(2, {"Lift": pos(pz((0, 0), (.3, 0), (1.6, .43), (1.8, .42)))}, [(0, "beep"), (.3, "steam"), (1.7, "thud")]),
             Break=clip(3, {"Gantry": dict(pos=px((0, 0), (.4, .10)), rot=[(.3, (0, 0, 0)), (1.0, (0, 1.2, 2.2)), (1.2, (0, .6, 1.8))]), "Arm_L": rot(rx((.2, 0), (.9, -48), (1.2, -36), (1.5, -41))), "Fore_L": rot(rx((.3, 0), (1.0, 56), (1.3, 44), (1.6, 49))), "Tool_L": rot(rx((.4, 0), (1.1, 40), (1.5, 25))), "Arm_R": dict(rot=[(.3, (0, 0, 0)), (1.1, (30, 8, 0)), (1.4, (24, 6, 0))]), "Fore_R": rot(rx((.4, 0), (1.2, -50), (1.5, -40)))}, [(.05, "flash"), (.3, "spark"), (1.0, "thud"), (1.3, "steam"), (2.0, "spark")]))
    S, E, W = J["L"]; tip = W + V((0, -.5, -.866)) * .75
    return P, dict(pivots=piv, parent=par, points=dict(Fx=tuple(tip), Muzzle=tuple(tip), Use=(2.95, -2.95, 0), In=(3.4, 0, 0)), move=dict(P_Fx="Tool_L", P_Muzzle="Tool_L")), M, [("Work", [2.0, 6.0]), ("Break", [3])]
def panel_y(c, s, w, h): slab(c, X * -s, Z, rect(w, h, .03), .02, "paint2", .006)

def siren_post():
    loft([(0, .34, .34, .12), (.10, .36, .36, .13)], "dark"); loft([(.09, .30, .30, .11), (.34, .26, .26, .10), (.50, .15, .15, .05), (.62, .13, .13, .05)], "shell", .02); cyl((0, 0, .55), (0, 0, 2.62), .085, 24, m="gun"); [loft([(z, .125, .125, .045), (z + h, .125, .125, .045)], m, .012) for z, h, m in ((.60, .52, "paint2"), (1.62, .10, "dark"), (2.34, .26, "shell"))]
    for a in range(45, 405, 90):
        with turned(a): slab((0, 0, 0), X, Z, [(.10, .08), (.52, 0), (.60, 0), (.60, .08), (.20, .52), (.10, .60)], .08, "dark", .012, True); cyl((.53, 0, .02), (.53, 0, .11), .032, 6, m="steel"); box((.075, 0, 1.40), (.03, .04, 1.9), .004, m="steel")
    box((.17, 0, 1.36), (.14, .30, .42), .02, m="dark"); slab((.24, 0, 1.36), Y, Z, rect(.28, .40, .05), .03, "shell", .012, bolts=.012, inset=.04); lamp((.27, -.05, 1.47), .10, .05, "EmitAmber"); grille((.272, -.05, 1.28), .12, .12, 4)
    cyl((0, 0, 2.58), (0, 0, 2.66), .16, 32, .012, m="dark"); [cyl((s * .0, s * .09, 1.75), (s * .0, s * .09, 2.40), .018, 10, m="rubber") for s in (-1, 1)]; P = [part("Base")]
    cyl((.29, .085, 1.36), (.325, .085, 1.36), .038, 20, .005, m="gun"); slab((.325, .085, 1.36), Y, Z, [(-.018, -.02), (.018, -.02), (.014, .16), (-.014, .16)], .018, "steel", .005); ball((.336, .085, 1.525), .030, m="hazard"); P.append(part("Lever"))
    # 도는 머리: 등을 맞댄 큰 나팔 둘
    c = 2.92; cyl((0, 0, 2.66), (0, 0, 2.74), .15, 32, .012, m="gun"); loft([(2.72, .17, .17, .06), (3.12, .17, .17, .06), (3.20, .12, .12, .04)], "shell", .02)
    for a in (0, 180):
        with turned(a):
            h = lambda e, m, b: loft([(x, w - e, z - e, (w - e) * .32, 0, c) for x, w, z in ((.16, .10, .10), (.30, .12, .11), (.52, .21, .17), (.72, .36, .26), (.80, .38, .28))], m, b, "x"); o = h(0, "shell", .008); k = loft([(x, w, z, w * .32, 0, c) for x, w, z in ((.34, .07, .06), (.55, .16, .12), (.74, .32, .22), (.90, .36, .26))], "dark", 0, "x"); cut(o, [k]); box((.36, 0, c), (.02, .12, .10), 0, m="rubber"); slab((.40, 0, c), X, Z, [(-.02, -.03), (.30, -.012), (.30, .012), (-.02, .03)], .05, "steel", .008, True); [box((.60, 0, c + z), (.02, .44, .014), 0, m="gun") for z in (-.10, .10)]; loft([(.24, .15, .14, .05, 0, c), (.30, .15, .14, .05, 0, c)], "dark", .008, "x")
        with turned(a + 90): panel((.168, 0, 2.93), .22, .28, t=.025, bolts=.012, inset=.035); lamp((.192, 0, 2.93), .10, .03, "EmitAmber")
    cyl((0, 0, 3.19), (0, 0, 3.27), .13, 28, .012, m="dark"); cyl((0, 0, 3.26), (0, 0, 3.46), .10, 28, m="Glass"); cyl((0, 0, 3.45), (0, 0, 3.50), .115, 28, .015, m="dark"); [cyl(rad(a) * .108 + Z * 3.26, rad(a) * .108 + Z * 3.46, .008, 8, m="steel") for a in (45, 135, 225, 315)]; P.append(part("Horns"))
    cyl((0, 0, 3.27), (0, 0, 3.45), .035, 16, m="EmitAmber"); slab((0, 0, 3.36), Y, Z, rect(.13, .15, .02), .012, "steel", .003, True); box((.045, 0, 3.36), (.03, .10, .12), .004, m="EmitAmber"); P.append(part("Beacon"))
    M = dict(Idle=clip(6, dict(Horns=rot(rz((0, 0), (2.4, 14), (4.8, -10), (6, 0)))), loop=True), Use=clip(1.2, dict(Lever=rot(rx((0, 0), (.15, 5), (.6, -128), (.72, -118), (.85, -122)))), [(.62, "thud"), (.7, "beep")]),
             Work=clip(3, dict(Horns=rot(rz((0, 0), (3, 360)), ease="linear"), Beacon=rot(rz((0, 0), (3, 1080)), ease="linear"), Lever=rot(rx((0, -122), (3, -122)))), [(0, "beep"), (.75, "beep"), (1.5, "beep"), (2.25, "beep")], True),
             Break=clip(2.4, dict(Horns=dict(pos=[(.3, (0, 0, 0)), (1.0, (.05, .03, -.03))], rot=[(0, (0, 0, 0)), (.4, (0, 0, 70)), (1.1, (12, 34, 110)), (1.3, (9, 26, 104)), (1.55, (10, 30, 106))]), Beacon=rot([(0, (0, 0, 0)), (.8, (0, 0, 260))]), Lever=rot(rx((.4, 0), (1.0, -150), (1.3, -140)))), [(.05, "flash"), (.4, "spark"), (1.1, "thud"), (1.7, "spark")]))
    return P, dict(pivots=dict(Lever=(.32, .085, 1.36), Horns=(0, 0, 2.66), Beacon=(0, 0, 3.27)), parent=dict(Beacon="Horns"), points=dict(Use=(1.0, 0, 0), Fx=(0, 0, 2.7))), M, [("Work", [.4]), ("Use", [.8]), ("Break", [2.4])]

def decoy_projector():
    loft([(.07, .36, .36, .15), (.14, .42, .42, .17), (.26, .40, .40, .16), (.34, .31, .31, .13)], "shell", .02); loft([(.03, .28, .28, .11), (.09, .32, .32, .13)], "dark"); tube((0, 0, .32), (0, 0, .39), .29, .20, "dark", 48); cyl((0, 0, .30), (0, 0, .36), .205, 40, m="EmitCoil"); cyl((0, 0, .34), (0, 0, .375), .15, 40, .006, m="gun"); lens_up((0, 0, .375), .11)
    for a in (60, 180, 300):
        with turned(a): [slab((.40, s * .075, .22), X, Z, [(-.10, -.10), (.08, -.10), (.08, .02), (.02, .07), (-.10, .05)], .035, "gun", .008, True) for s in (-1, 1)]
    lamp((.425, 0, .20), .14, .035); [bt((.42, s * .13, .20), X, .014) for s in (-1, 1)]
    with turned(120): panel((.415, 0, .20), .24, .10, c_=.02, t=.02, bolts=.010, inset=.025)
    with turned(240): panel((.415, 0, .20), .24, .10, c_=.02, t=.02, bolts=.010, inset=.025)
    P = [part("Base")]; piv, par = {}, {}
    for k, a in enumerate((60, 180, 300)):
        with turned(a): slab((0, 0, 0), X, Z, [(.38, .17), (.46, .16), (.70, .02), (.80, 0), (.80, .05), (.72, .08), (.48, .24), (.38, .24)], .085, "dark", .010, True); slab((0, 0, 0), X, Z, [(.50, .15), (.68, .06), (.70, .08), (.52, .21)], .11, "shell", .010, True); cyl((.76, 0, 0), (.76, 0, .035), .075, 20, .008, m="gun"); cyl((.41, -.10, .205), (.41, .10, .205), .026, 14, .004, m="steel")
        P.append(part(f"Leg_{k}")); piv[f"Leg_{k}"] = tuple(rad(a) * .41 + Z * .205)
    tube((0, 0, .385), (0, 0, .425), .275, .235, "gun", 48, .006); [slab((0, 0, .42), rad(a), Z, [(.225, 0), (.285, 0), (.285, .05), (.255, .10), (.235, .10)], .05, "shell", .008, True) for a in (0, 120, 240)]; [cyl(rad(a) * .245 + Z * .515, rad(a) * .225 + Z * .53, .014, 10, m="EmitCoil") for a in (0, 120, 240)]; P.append(part("Emitter")); piv["Emitter"] = (0, 0, .385)
    # 소리로 꾀는 나팔 기둥(뒤쪽)
    h = V((-.37, 0, .30)); [slab(h + Y * s * .045, X, Z, [(-.05, -.04), (.05, -.04), (.04, .05), (-.04, .05)], .02, "gun", .005, True) for s in (-1, 1)]; cyl(h, h + Z * .56, .022, 14, m="steel"); cyl(h + Z * .30, h + Z * .36, .032, 14, .004, m="dark"); q = h + Z * .62
    for a in (35, -35):
        with turned(a, Z, q): cyl(q + X * .02, q + X * .20, .035, 24, r2=.105, m="shell"); cyl(q + X * .195, q + X * .215, .112, 24, .005, m="dark"); cyl(q + X * .205, q + X * .218, .090, 24, m="rubber"); cyl(q + X * .16, q + X * .224, .03, 16, r2=.012, m="steel")
    cyl(q - Z * .07, q + Z * .07, .055, 20, .008, m="dark"); cyl(q + Z * .06, q + Z * .42, .006, 8, m="rubber"); cyl(q + Z * .41, q + Z * .44, .013, 10, m="EmitCoil"); cyl(h - Y * .07, h + Y * .07, .022, 14, m="steel"); P.append(part("Speaker")); piv["Speaker"] = tuple(h)
    # 홀로그램 병사: 얇은 빛 조각을 쌓은 윤곽(장갑 입은 사람)
    def sl(x, y, z, a, b, n=16):                                                           # 속이 빈 얇은 테 한 겹
        bm = bmesh.new(); W = [[bm.verts.new((x + (a - d) * math.cos(q), y + (b - d) * math.sin(q), z + h)) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)] for d, h in ((0, .004), (0, -.004), (.010, 0))]
        for p, q in ((0, 1), (1, 2), (2, 0)): [bm.faces.new((W[p][k], W[p][(k + 1) % n], W[q][(k + 1) % n], W[q][k])) for k in range(n)]
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "EmitCoil")
    ip = lambda T, z: [float(np.interp(z, [t[0] for t in T], [t[i] for t in T])) for i in range(1, len(T[0]))]; g = .064
    LEG = [(.50, .17, .09, .02, .13), (.58, .13, .085, .0, .13), (.72, .10, .085, 0, .13), (.92, .11, .10, .01, .13), (1.02, .10, .09, .02, .125), (1.30, .13, .115, 0, .115)]; TOR = [(1.34, .15, .22, 0), (1.46, .14, .20, 0), (1.62, .18, .25, .01), (1.84, .21, .31, .01), (1.98, .17, .28, 0), (2.04, .10, .15, 0)]; HD = [(2.08, .12, .12, .02), (2.14, .165, .15, .03), (2.26, .17, .155, .03), (2.33, .13, .12, .02), (2.38, .06, .06, .01)]; ARM = [(1.50, .07, .075, .20, .28), (1.60, .075, .08, .10, .35), (1.72, .085, .085, .02, .39), (1.86, .12, .12, 0, .39), (1.98, .10, .10, 0, .36)]
    for z in np.arange(.50, 1.31, g): a, b, x, y = ip(LEG, z); [sl(x + s * .05, s * y, z, a, b) for s in (-1, 1)]
    for z in np.arange(1.34, 2.05, g): a, b, x = ip(TOR, z); sl(x, 0, z, a, b)
    for z in np.arange(2.08, 2.41, g): a, b, x = ip(HD, z); sl(x, 0, z, a, b)
    for z in np.arange(1.50, 1.99, g): a, b, x, y = ip(ARM, z); [sl(x, s * y, z, a, b) for s in (-1, 1)]
    for k in range(4): slab((.30, 0, 1.49 + .04 * k), X, Y, [(-.22, -.24), (.10 + .12 * (k in (1, 2)), .30 + .12 * (k in (1, 2))), (.06 + .12 * (k in (1, 2)), .34 + .12 * (k in (1, 2))), (-.26, -.19)], .007, "EmitCoil", 0)
    P.append(part("Holo")); piv["Holo"] = (0, 0, .43); lg = lambda k, *K: axis(rad((60, 180, 300)[k]).cross(Z), *K); hid = (.3, .3, OFF)
    M = dict(Idle=clip(4, {"Holo": dict(scale=sc((0, OFF), (4, OFF))), "Emitter": rot(rz((0, 0), (4, 360)), ease="linear"), "Speaker": rot(ry((0, 0), (1.6, 2.5), (4, 0)))}, loop=True),
             Deploy=clip(2.4, {"Holo": dict(scale=sc((0, OFF), (2.4, OFF))), **{f"Leg_{k}": lg(k, (0, 100), (.2 + .12 * k, 100), (.7 + .12 * k, -3), (.85 + .12 * k, 0)) for k in range(3)}, "Speaker": rot(ry((0, 84), (1.1, 84), (1.8, -6), (2.0, 2), (2.15, 0)))}, [(0, "beep"), (.7, "thud"), (.82, "thud"), (.94, "thud"), (1.8, "thud")]),
             Start=clip(1.6, {"Emitter": rot(rz((0, 0), (1.6, 720))), "Holo": dict(scale=[(0, hid), (.5, hid), (.75, (1.25, 1.25, .25)), (.85, (.8, .8, .22)), (1.2, (1.0, 1.0, 1.06)), (1.26, (1.1, .9, .96)), (1.4, (1.0, 1.0, 1.0))])}, [(0, "beep"), (.5, "flash"), (1.2, "beep")]),
             Work=clip(4, {"Emitter": rot(rz((0, 0), (4, 1440)), ease="linear"), "Holo": dict(rot=rz((0, 0), (.9, 24), (1.5, 24), (2.6, -30), (3.2, -30), (4, 0)), scale=[(0, (1.0, 1.0, 1.0)), (1.9, (1.0, 1.0, 1.0)), (1.94, (1.12, .92, .98)), (1.98, (.94, 1.05, 1.02)), (2.03, (1.0, 1.0, 1.0)), (4, (1.0, 1.0, 1.0))])}, [(1.9, "beep")], True),
             Break=clip(2, {"Holo": dict(scale=[(0, (1.0, 1.0, 1.0)), (.1, (1.5, .7, .9)), (.18, (.6, 1.4, 1.1)), (.3, (1.2, 1.2, .1)), (.36, hid)]), "Leg_0": lg(0, (.2, 0), (.6, 46), (.75, 38)), "Speaker": rot([(.1, (0, 0, 0)), (.8, (-58, -20, 0)), (.95, (-48, -16, 0)), (1.1, (-52, -18, 0))]), "Emitter": dict(pos=[(.1, (0, 0, 0)), (.3, (.02, 0, .10)), (.6, (.05, .02, .01))], rot=[(.1, (0, 0, 0)), (.3, (12, 8, 90)), (.6, (3, 5, 120))])}, [(.05, "flash"), (.3, "spark"), (.8, "thud"), (1.4, "steam")]))
    return P, dict(pivots=piv, parent=par, points=dict(Fx=(0, 0, .45), Use=(.95, 0, 0))), M, [("Deploy", [0, 1.5]), ("Start", [.8]), ("Work", [1.2]), ("Break", [2])]
def lens_up(c, r): c = V(c); cyl(c - Z * .02, c + Z * .012, r * 1.15, 32, .005, m="dark"); cyl(c + Z * .008, c + Z * .022, r, 32, m="Glass")

def teleport_relay():
    H = 1.98; C = V((0, 0, H)); slab((0, 0, 0), X, Y, [(-.62, -1.95), (.62, -1.95), (.86, -1.66), (.86, 1.66), (.62, 1.95), (-.62, 1.95), (-.86, 1.66), (-.86, -1.66)], .14, "dark", .02); o = slab((0, 0, .12), X, Y, [(-.54, -1.86), (.54, -1.86), (.76, -1.60), (.76, 1.60), (.54, 1.86), (-.54, 1.86), (-.76, 1.60), (-.76, -1.60)], .16, "shell", .035); cut(o, [cyl((0, 0, .05), (0, 0, .5), .56, 56)])
    cyl((0, 0, .10), (0, 0, .20), .56, 56, m="dark"); cyl((0, 0, .18), (0, 0, .215), .44, 56, m="EmitCoil"); [tube((0, 0, .18), (0, 0, .25 + .02 * i), r, r - .07, "gun", 48, .008) for i, r in enumerate((.53, .37, .21))]; [slab((0, 0, .17), rad(a), Z.cross(rad(a)), [(.10, -.03), (.52, -.05), (.52, .05), (.10, .03)], .085, "dark", .008) for a in range(30, 390, 60)]
    for s in (-1, 1):                                                                      # 바깥 고리를 붙드는 기둥
        slab((0, s * 1.70, 0), X, Z, [(-.56, .20), (.56, .20), (.50, .50), (.24, 1.10), (.22, 1.90), (.13, 2.26), (-.13, 2.26), (-.22, 1.90), (-.24, 1.10), (-.50, .50)], .22, "dark", .02, True); slab((0, s * 1.83, 0), X, Z, [(-.44, .34), (.44, .34), (.38, .56), (.17, 1.08), (-.17, 1.08), (-.38, .56)], .09, "shell", .02, True); slab((0, s * 1.83, 0), X, Z, [(-.15, 1.18), (.15, 1.18), (.14, 1.62), (-.14, 1.62)], .09, "paint2", .016, True); joint((0, s * 1.72, H), Y, .19, .16); [bt((x, s * 1.875, z), Y * s, .026) for x, z in ((-.32, .44), (.32, .44), (-.10, .98), (.10, .98), (0, 1.54))]
        for e in (-1, 1): slab((e * .255, s * 1.70, 1.45), Y * e, Z, rect(.07, .62, .01), .02, "dark", .004); box((e * .278, s * 1.70, 1.45), (.008, .035, .54), 0, m="EmitCoil"); hose([(e * .40, s * 1.62, .62), (e * .44, s * 1.40, .60), (e * .50, s * 1.24, .40), (e * .56, s * 1.10, .26)], .045)
        slab((0, s * 1.10, .28), X, Y, rect(.80, .50, .08), .025, "paint2", .010, bolts=.02, inset=.07)
    [slab((e * .81, 0, .14), Y * e, Z, rect(.9, .10, .02), .05, "gun", .008) for e in (-1, 1)]; [box((.865, y, .14), (.01, .16, .03), 0, m="EmitCoil") for y in (-.25, .25)]
    box((.62, -1.30, .52), (.22, .40, .56), .025, m="dark"); console((.72, -1.30, .88), .36, .26, .7)
    P = [part("Base")]; AI = Matrix.Rotation(math.radians(34), 3, "Z") @ V((0, .7071, .7071)); piv, par = {k: tuple(C) for k in ("Ring_0", "Ring_1", "Ring_2", "Core")}, dict(Ring_1="Ring_0", Ring_2="Ring_1")
    def hoop(R, r, t, n, a0, m):                                                           # X를 보는 고리: 빛나는 속테, 장갑 토막
        tube(C - X * t, C + X * t, R, r, "gun", 72, .012); tube(C - X * t * .30, C + X * t * .30, R - .02, r - .010, "EmitCoil", 72, 0)
        for k in range(n):
            with turned(a0 + 360 / n * k, X, C): w = 2 * math.pi * R / n * .36; f = lambda q: [(-w, R - .010), (-w * .82, R + q), (w * .82, R + q), (w, R - .010), (w * .86, r + .035), (-w * .86, r + .035)]; [slab(C + X * e * (t - .012), Y * e, Z, f(.035), .055, m if k % 2 else "shell", .012) for e in (-1, 1)]; box(C + Z * (R + .012), (t * 1.7, w * 1.5, .035), .008, m="dark"); [bt(C + X * e * (t + .043) + Z * (R + r) / 2 + Y * y, X * e, .016) for e in (-1, 1) for y in (-w * .6, w * .6)]
    hoop(1.40, 1.23, .085, 8, 22.5, "paint2"); [cyl(C + Y * s * 1.38, C + Y * s * 1.60, .10, 28, .012, m="steel") for s in (-1, 1)]; [cyl(C + Z * s * 1.13, C + Z * s * 1.26, .055, 20, .006, m="steel") for s in (-1, 1)]; P.append(part("Ring_0"))
    with turned(34, Z, C): hoop(1.09, .95, .070, 6, 30, "shell"); [cyl(C + V((0, .7071, .7071)) * s * .86, C + V((0, .7071, .7071)) * s * .98, .045, 20, .005, m="steel") for s in (-1, 1)]
    P.append(part("Ring_1"))
    with turned(42, AI, C):
        with turned(34, Z, C): hoop(.82, .70, .058, 6, 15, "paint2")
    P.append(part("Ring_2"))
    ball(C, .15, m="EmitCoil"); [slab(C, rad(a), Z, [(.10, -.20), (.17, -.12), (.20, 0), (.17, .12), (.10, .20), (.11, .10), (.145, 0), (.11, -.10)], .05, "dark", .006, True) for a in range(0, 360, 60)]; [cyl(C + Z * s * .15, C + Z * s * .34, .07, 6, .008, r2=.012, m="steel") for s in (-1, 1)]; P.append(part("Core"))
    AS = lambda *K, **k: axis(AI, *K, **k)
    M = dict(Idle=clip(12, dict(Ring_0=rot(ry((0, 0), (4, 9), (8, -7), (12, 0))), Ring_1=rot(rz((0, 0), (12, 360)), ease="linear"), Ring_2=AS((0, 0), (12, -360), ease="linear"), Core=dict(pos=pz((0, 0), (6, .05), (12, 0)))), loop=True),
             Start=clip(4, dict(Ring_0=rot(ry((0, 0), (.6, -14), (4, 360))), Ring_1=rot(rz((0, 0), (.4, 0), (4, 720))), Ring_2=AS((0, 0), (.8, 0), (4, -720)), Core=dict(rot=rz((0, 0), (4, 720)), scale=sc((0, 1), (2, .8), (3.4, 1.35), (4, 1.2)))), [(0, "beep"), (.6, "thud"), (2, "spark"), (3.6, "flash")]),
             Work=clip(4, dict(Ring_0=rot(ry((0, 0), (4, 720)), ease="linear"), Ring_1=rot(rz((0, 0), (4, 1080)), ease="linear"), Ring_2=AS((0, 0), (4, -1440), ease="linear"), Core=dict(scale=sc((0, 1.2), (2, 1.5), (4, 1.2)))), [(1, "spark"), (2, "flash"), (3, "spark")], True),
             Break=clip(3.2, dict(Ring_0=rot(ry((0, 0), (.5, 70), (1.4, 24), (1.8, 34), (2.2, 30))), Ring_1=rot(rz((0, 0), (.8, 120), (1.6, 74), (2.0, 84))), Ring_2=AS((0, 0), (.9, -150), (1.8, -96), (2.2, -106)), Core=dict(pos=pz((.4, 0), (.6, .12), (1.3, -1.62), (1.45, -1.52), (1.6, -1.60)), rot=[(.5, (0, 0, 0)), (1.3, (70, 30, 0))], scale=sc((0, 1), (.4, 1.5), (.6, .8), (3.2, .8)))), [(.05, "flash"), (.5, "spark"), (1.3, "thud"), (1.8, "steam"), (2.4, "spark")]))
    return P, dict(pivots=piv, parent=par, points=dict(Muzzle=tuple(C), Fx=(0, 0, .3), Use=(1.45, -1.30, 0))), M, [("Work", [.35, 1.1]), ("Break", [3.2])]

ALL = [f for n, f in list(globals().items()) if callable(f) and n in "turret_missile turret_flame turret_arc turret_pop mortar_auto shield_generator laser_fence radar_mast med_pod charging_dock repair_station siren_post decoy_projector teleport_relay".split()]
SIZE = dict(laser_fence=2048, siren_post=2048, decoy_projector=2048, charging_dock=2048)                                                                                  # 4096보다 작게 굽는 것
def clay(main, name, out, size):
    """굽지 않고 재질 색만 칠한다."""
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; e = sk.EMIT.get(m.name)
        if e: b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*sk.lin(e[0]), 1); b.inputs["Emission Strength"].default_value = 5
        elif m.name == "Glass": b.inputs["Base Color"].default_value = (.03, .045, .05, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .45
        elif m.name in sk.PAL: b.inputs["Base Color"].default_value = (*sk.lin(sk.PAL[m.name][0]), 1); b.inputs["Roughness"].default_value = sk.PAL[m.name][1]; b.inputs["Metallic"].default_value = sk.PAL[m.name][2]
def film(out, n, M, shots, res=(620, 560), view="front"):
    mk.pose(M, None, 0); bpy.context.view_layer.update(); gk.preview(out, n + "_x", views=(view,), res=res); s = bpy.context.scene; s.cycles.samples = 24; s.camera.data.lens *= .78; bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -.004)); g = bpy.context.object; g.name = "_ground"; m = bpy.data.materials.new("_g"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.10, .09, .08, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9; g.data.materials.append(m); rest = {}
    for c, T in shots:
        for t in T: mk.pose(M, c, t, rest); bpy.context.view_layer.update(); s.render.filepath = f"{out}/{n}_film_{c}_{int(t * 100):03d}.jpg"; bpy.ops.render.render(write_still=True)
    mk.pose(M, None, 0, rest); bpy.data.objects.remove(g)
if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]; root, size = A[0], A[1] if len(A) > 1 else "1024"; want = A[2].split(",") if len(A) > 2 and A[2] != "all" else [f.__name__ for f in ALL]; views = A[3].split(",") if len(A) > 3 and A[3] != "none" else []; real = gk._bake
    for f in ALL:
        n = f.__name__
        if n not in want: continue
        start(); P, kw, M, shots = f(); move = kw.pop("move", {}); out = f"{root}/{n}"; O = bpy.data.objects; gk._bake = clay if size == "clay" else real
        if size == "clay": [o.data.uv_layers.new(name="UVMap") for o in P if not o.data.uv_layers]
        kw.setdefault("apart", {o.name: (0, 9 * (k // 6), 9 * (k % 6)) for k, o in enumerate(P)}); finish(n, P, out, size=1024 if size == "clay" else min(int(size), SIZE.get(n, 4096)), scale=1, **kw)
        if move:                                                                           # 기준점을 움직이는 부품에 매단다
            for k, q in move.items(): e = O[k]; w = e.matrix_world.translation.copy(); e.parent = O[q]; e.matrix_parent_inverse.identity(); e.location = w - O[q].matrix_world.translation
            bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{n}.blend"); sk.pick([o for o in O if o.type in ("MESH", "EMPTY")]); bpy.ops.export_scene.fbx(filepath=f"{out}/{n}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False)
        mk.write(out, n, M)
        if views: preview(out, n, views, res=(1000, 900))
        if "film" in A: film(out, n, M, shots)
