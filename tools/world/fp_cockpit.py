from fp_kit import *
"""차량 운전석 안쪽 3종(cockpit_rover, cockpit_scout, cockpit_strider, 갈래 fp). 원점 = 운전자의 눈, 앞 +X, 왼쪽 +Y, 위 +Z, 1 = 10cm.
ship_kit.py의 cab_rover·cab_strider·dash_scout 자리를 통째로 대신한다(기존 파일은 그대로 두고 자리만 motion.json의 mount에 적는다).
부품: Frame(고정), Yoke/StickL/StickR/Bars(조종간), Lever, PedalL/PedalR, Needle0…(바늘). 회전축은 json의 controls."""
# 차량 좌표(앞 +Y)에서 눈 자리: VehicleAssembler.Specs의 eye
EYE = dict(rover=(0, .62, 2.10), strider=(0, .20, 2.0), scout=(-.42, .22, 1.86)); OLD = dict(rover="cab_rover", strider="cab_strider", scout="dash_scout")
NEED = []
def face(x, y, z, tilt, yaw=0):
    """운전자를 보는 판의 틀: X 오른쪽, Y 판을 따라 위, Z 운전자 쪽. tilt 0 = 곧게 섬, 90 = 하늘을 봄. yaw + = 왼쪽 판을 안으로 돌림."""
    s, c = sin(rad(tilt)), cos(rad(tilt)); return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rad(yaw), 4, "Z") @ cols(V((0, -1, 0)), V((s, 0, c)), V((-c, 0, s))).to_4x4()
def slab(w, h, t, m, c=.12, z=0, b=.02, at=(0, 0)):
    X, Y = at; return loft([[(X + x, Y + y, zz) for x, y in ((-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c))] for zz in (z, z + t)], m, b)
def monitor(x, y, w, h, keys=5, side=0):
    """두꺼운 테의 화면. 아래에 누름쇠, 귀퉁이에 완충 고무."""
    slab(w + .34, h + .34, .16, "dark", .10, 0, .025, (x, y)); slab(w + .10, h + .10, .02, "rubber", .04, .16, .006, (x, y)); screen((x, y, .186), (1, 0, 0), (0, 1, 0), w, h)
    for sx in (-1, 1):
        for sy in (-1, 1): box((x + sx * (w / 2 + .10), y + sy * (h / 2 + .10), .12), (.20, .20, .16), .03, m="rubber"); cap((x + sx * (w / 2 + .10), y + sy * (h / 2 + .10), .20), (0, 0, 1), .028)
    for k in range(keys): box((x + (k - (keys - 1) / 2) * w * .8 / keys, y - h / 2 - .11, .175), (w * .8 / keys * .62, .085, .05), .012, m="paint2" if k else "orange")
def gauge(x, y, r, name, a0=-120, a1=120, red=.8):
    """바늘 계기. 바늘은 따로 부품으로 뽑는다."""
    lathe([(0, r * 1.18), (.08, r * 1.18), (.13, r * 1.08), (.13, r), (.06, r * .96)], "gun", 36, (x, y, 0)); cyl((x, y, .0), (x, y, .062), r * .98, 36, m="dark")
    for k in range(25):
        a = rad(90 - (a0 + (a1 - a0) * k / 24)); big = k % 4 == 0; l = r * (.20 if big else .10); q = r * .90 - l / 2; box((x + cos(a) * q, y + sin(a) * q, .066), (l, r * (.045 if big else .022), .006), 0, (0, 0, a), m="orange" if k / 24 > red else "white")
    [cap((x + r * 1.1 * cos(a), y + r * 1.1 * sin(a), .10), (0, 0, 1), .020) for a in (.8, 2.35, 3.93, 5.5)]; box((x, y - r * .45, .066), (r * .5, r * .16, .006), 0, m="EmitWhite"); NEED.append((name, x, y, r))
def needle(M, x, y, r):
    with grp(M): loft([[(x - r * .035, y - r * .2, z), (x + r * .035, y - r * .2, z), (x + r * .012, y + r * .80, z), (x - r * .012, y + r * .80, z)] for z in (.078, .090)], "orange", 0); cyl((x, y, .066), (x, y, .105), r * .10, 18, .006, m="dark")
def toggles(x, y, n, step=.22, on=()):
    slab(n * step + .10, .42, .03, "gun", .05, 0, .008, (x, y))
    for k in range(n):
        q = x + (k - (n - 1) / 2) * step; cyl((q, y, .03), (q, y, .055), .055, 6, .004, m="steel"); d = V((0, .55 if k in on else -.55, 1)).normalized(); p = V((q, y, .05)); cyl(p, p + d * .17, .020, 12, 0, .030, m="steel"); ball(p + d * .18, .033, m="white" if k % 3 else "orange"); box((q, y + .16, .034), (.09, .035, .01), 0, m="EmitGreen" if k in on else "rubber")
        if k < n - 1: box((q + step / 2, y, .07), (.016, .26, .10), .005, m="dark")
def buttons(x, y, nx, ny, w=.20, h=.17, lit={}):
    slab(nx * w + .10, ny * h + .10, .03, "dark", .04, 0, .008, (x, y))
    for i in range(nx):
        for j in range(ny): p = (x + (i - (nx - 1) / 2) * w, y + (j - (ny - 1) / 2) * h); box((*p, .05), (w * .76, h * .72, .06), .014, m=lit.get((i, j), "paint2")); (i, j) in lit or box((*p, .0815), (w * .30, .012, .003), 0, m="white")
def dial(x, y, r=.13, m="dark"):
    lathe([(0, r * 1.25), (.02, r * 1.25), (.03, r), (.14, r * .92), (.16, r * .7)], m, 28, (x, y, 0)); [box((x + r * .97 * cos(a), y + r * .97 * sin(a), .085), (.014, .014, .09), .003, (0, 0, a), m="rubber") for a in np.arange(14) * pi / 7]; box((x, y + r * .55, .162), (.018, r * .6, .006), 0, m="white"); [box((x + r * 1.5 * cos(a), y + r * 1.5 * sin(a), .004), (.035, .010, .006), 0, (0, 0, a), m="white") for a in np.linspace(-.6, pi + .6, 9)]
def guard_(x, y):
    """덮개 씌운 비상 단추."""
    slab(.42, .50, .03, "hazard", .05, 0, .008, (x, y)); cyl((x, y - .02, .03), (x, y - .02, .09), .13, 24, .01, m="red"); [box((x + s * .16, y, .09), (.025, .34, .14), .006, m="gun") for s in (-1, 1)]; box((x, y + .17, .13), (.35, .04, .10), .008, m="gun")
def leds(x, y, n, L, step=.13):
    slab(n * step + .08, .12, .03, "dark", .02, 0, .006, (x, y)); [box((x + (k - (n - 1) / 2) * step, y, .034), (.075, .050, .012), .004, m=L[k % len(L)]) for k in range(n)]
def grille(x, y, w, h, n=6):
    slab(w, h, .05, "gun", .06, 0, .012, (x, y)); [box((x, y + (k - (n - 1) / 2) * h * .8 / n, .05), (w * .84, h * .8 / n * .5, .04), .006, (.5, 0, 0), m="rubber") for k in range(n)]; [cap((x + sx * (w / 2 - .06), y + sy * (h / 2 - .06), .05), (0, 0, 1), .022) for sx in (-1, 1) for sy in (-1, 1)]
def screws(w, h, x=0, y=0, z=.0, r=.030, nx=2, ny=2): [cap((x + (i / (nx - 1) - .5) * w, y + (j / (ny - 1) - .5) * h, z), (0, 0, 1), r) for i in range(nx) for j in range(ny) if i in (0, nx - 1) or j in (0, ny - 1)]
def grip_(p, ax, l=1.25, r=.17, side=1):
    """손잡이 봉: 손가락 홈, 엄지 단추, 방아쇠. p = 가운데, ax = 위쪽 방향."""
    with grp(Matrix.Translation(p) @ V(ax).to_track_quat("Z", "Y").to_matrix().to_4x4()):
        ro_ = [(-l / 2, r * .9, r * 1.0), (-l / 2 + .06, r * 1.08, r * 1.2), (-l * .28, r * .95, r * 1.08), (-l * .10, r * 1.06, r * 1.16), (l * .08, r * .95, r * 1.06), (l * .25, r * 1.06, r * 1.15), (l / 2 - .10, r * 1.1, r * 1.2), (l / 2, r * .85, r * .95)]
        loft([[(b * cos(t), a * sin(t), z) for t in np.arange(24) * pi / 12] for z, a, b in ro_], "rubber", 0); [ring((0, 0, z), (0, 0, 1), r * 1.12, .010, 24, "dark") for z in (-l * .40, l * .38)]; cyl((0, 0, l / 2 - .02), (0, 0, l / 2 + .05), r * .72, 20, .01, m="gun"); cyl((-.0, .05, l / 2 + .04), (0, .05, l / 2 + .075), .045, 16, .008, m="red"); cyl((-.0, -.06, l / 2 + .04), (0, -.06, l / 2 + .07), .035, 16, .008, m="paint2")
def ribbon(P, w, t, m, n=20, wd=(0, 1, 0)): return band(P, w, t, m, wd, n)
def pedal(x, y, z, name, w=1.0):
    n = len(sk.OBJ)
    with grp(Matrix.Translation((x, y, z)) @ Matrix.Rotation(rad(-38), 4, "Y")): box((0, 0, .75), (.12, w, 1.5), .03, m="dark"); [box((-.075, 0, .15 + .17 * k), (.05, w * .86, .08), .015, m="rubber") for k in range(8)]; box((.09, 0, .5), (.08, .24, .8), .02, m="gun")
    cyl((x, y - w * .6, z), (x, y + w * .6, z), .09, 16, .01, m="steel"); return part(name)
def seat(x=-1.2, z=-6.6, zf=-9):
    lx([(x - 2.4, 2.3, z - 1.0, z + .25, .3, .1), (x + 1.4, 2.4, z - .9, z + .15, .3, .1), (x + 2.6, 2.2, z - .7, z - .1, .3, .1)], "pad", .08); [ribbon([(x - 2.2, y, z + .30), (x, y, z + .28), (x + 1.6, y, z + .2), (x + 2.6, y, z - .15)], .14, .04, "canvas2") for y in (-1.3, 1.3)]; box((x - .2, 0, (z + zf) / 2 - .4), (2.4, 2.6, abs(z - zf) - .8), .05, m="dark")
    with grp(Matrix.Translation((x - 2.4, 0, z)) @ Matrix.Rotation(rad(-9), 4, "Y")): lz([(.0, .55, 2.3, .3), (3.0, .55, 2.5, .35), (5.4, .5, 1.9, .3)], "pad", .08); box((-.5, 0, 2.6), (.3, 4.4, 5.0), .06, m="paint")
    for s in (-1, 1): box((x + .2, s * 2.95, z + 1.9), (3.2, .55, .3), .08, m="rubber"); box((x - .6, s * 2.95, z + .8), (.5, .3, 2.0), .04, m="dark")
def shell_cab(hw, xb, xs, zf, sill, top, roof, xt):
    """벽, 바닥, 천장, 창틀. xb 뒷벽, xs 앞창 아래 끝, xt 앞창 위 끝, zf 바닥, sill 창턱, top 창 위, roof 천장."""
    box(((xb + xs) / 2, 0, zf - .2), (xs - xb, hw * 2, .4), .02, m="dark"); [box((x, y, zf + .02), (1.05, hw / 2.6, .05), .012, m="tread") for x in np.arange(xb + 1.2, xs - .4, 1.15) for y in np.linspace(-hw * .76, hw * .76, 5)]; box((xb, 0, (zf + roof) / 2), (.4, hw * 2, roof - zf), .02, m="paint"); box((xb + .28, 0, (zf + roof) / 2), (.16, hw * 1.2, (roof - zf) * .8), .10, m="paint2")
    box((xs - .12, 0, (zf + sill) / 2), (.24, hw * 2, sill - zf), .02, m="dark"); xm = xb + (xt - xb) * .45; box(((xb + xt) / 2, 0, roof + .1), (xt - xb, hw * 2, .3), .02, m="paint"); [box((x, 0, roof - .10), (.16, hw * 1.96, .16), .03, m="dark") for x in np.linspace(xb + .8, xt - 2.6, 4)]
    for s in (-1, 1):
        y = s * hw; box(((xb + xs) / 2, y, (zf + sill) / 2), (xs - xb, .3, sill - zf), .02, m="paint"); box(((xb + xm) / 2, y, (sill + roof) / 2), (xm - xb, .3, roof - sill), .02, m="paint")
        with grp(Matrix.Translation(((xb + xs) / 2 + 1.2, y - s * .16, (zf + sill) / 2 + .6)) @ cols(V((s * 1.0, 0, 0)), V((0, 0, 1)), V((0, -s, 0))).to_4x4()):                      # 문 안쪽: 덧판, 손잡이, 주머니, 볼트
            w, h = (xs - xb) * .52, (sill - zf) * .66; slab(w, h, .12, "paint2", .3, 0, .03); screws(w - .4, h - .4, z=.12, r=.045, nx=5, ny=3); slab(w * .52, h * .36, .16, "dark", .12, .10, .03, (-w * .12, -h * .22)); [box((-w * .12 - w * .2 + k * w * .1, -h * .22, .26), (.06, h * .26, .05), .012, m="gun") for k in range(5)]; hose([(w * .18, h * .30, .10), (w * .18, h * .30, .42), (w * .40, h * .30, .42), (w * .40, h * .30, .10)], .07, "gun"); slab(.7, .34, .05, "hazard", .06, .11, .01, (-w * .33, h * .33))
        n = 9; rail = [(xm + (xs - .1 - xm) * k / (n - 1), y - s * .12, sill + .06) for k in range(n)]; hose(rail, .16, "rubber"); hose([(xm, y - s * .12, sill), (xm, y - s * .12, roof - .3), (xt - .5, y - s * .16, roof - .22)], .13, "rubber"); hose([(xb + .5, y - s * .3, roof - .5), (xm, y - s * .34, roof - .42), (xt - .6, y - s * .30, roof - .40)], .055, "dark"); hose([(xb + .5, y - s * .3, roof - .66), (xm, y - s * .34, roof - .56), (xt - .6, y - s * .30, roof - .52)], .035, "copper")
        a, b = V((xs - .15, s * hw * .985, sill)), V((xt, s * hw * .90, roof - .1)); d = b - a                                                                     # 앞 기둥: 완충재를 댄 굵은 틀과 전선
        loft([[p + V(q) for q in ((-.30, -s * .34, 0), (.18, -s * .34, 0), (.26, 0, 0), (-.30, 0, 0))][::s] for p in (a, a + d * .5, b)], "paint", .04); loft([[p + V(q) for q in ((-.42, -s * .28, 0), (-.28, -s * .36, 0), (-.28, -s * .04, 0), (-.42, -s * .10, 0))][::s] for p in (a + d * .12, a + d * .5, a + d * .88)], "pad2", .03); hose([a + d * k + V((-.36, -s * .40, 0)) for k in (0, .3, .6, 1)], .045, "rubber"); [box(a + d * k + V((-.36, -s * .38, 0)), (.16, .14, .12), .02, m="gun") for k in (.15, .5, .85)]
        p, q = V((xs - .2, s * hw * .5, sill)), V((xt, s * hw * .42, top)); loft([[c + V((dx, dy, 0)) for dx, dy in ((-.24, -.10), (.10, -.14), (.10, .14), (-.24, .10))] for c in (p, q)], "dark", .03)
    p = [V((xs - .15, y, sill)) for y in np.linspace(-hw, hw, 7)]; hose(p, .16, "rubber"); hose([V((xt, y, top + .06)) for y in np.linspace(-hw * .92, hw * .92, 7)], .14, "rubber"); box((xt - .3, 0, (top + roof) / 2 + .1), (.6, hw * 1.86, roof - top + .1), .06, m="paint")
def cowl(x, z, w, xs, zs, lip=.55):
    """눈부심을 막는 덮개: 계기판 위로 나온 검은 고무 챙."""
    P = [(x - lip, z - .06), (x - lip - .06, z + .04), (x - lip + .04, z + .14), (x + .3, z + .20), (xs - .1, zs + .02), (xs - .1, zs - .3), (x + .2, z - .1)]; loft([[(px, y, pz - .22 * (abs(y) / w) ** 4) for px, pz in P] for y in np.linspace(-w, w, 15)], "foam", .02); [box((x - .10, y, z + .165 - .22 * (abs(y) / w) ** 4), (.66, .05, .03), .008, (0, -.074, 0), m="dark") for y in np.linspace(-w * .85, w * .85, 13)]
def finish_(key, L, controls, pts, mo, piv, parent=None):
    e = EYE[key]; info = dict(mount=dict(vehicle=f"Vehicle_{key}", replaces=OLD[key], eye=list(e), note="차량 좌표(Blender: x 오른쪽, y 앞, z 위, m)의 눈 자리에 이 모델의 원점을 둔다. 앞은 차 앞과 같다. cabScale은 1로 둔다. replaces의 메시는 끈다"), controls=controls)
    return L, dict(pivots=piv, points=dict(Eye=(0, 0, 0), **pts), parent=parent), mo, info
def needles(M):
    out = []
    for name, x, y, r in NEED: needle(M[name], x, y, r); out.append((part(name), tuple(M[name] @ V((x, y, .08))), tuple(M[name].to_3x3() @ V((0, 0, 1)))))
    NEED.clear(); return out
def drive(nd, extra, ax, steer=70):
    """공통 동작: 시동(바늘이 훑는다), 떨림, 돌리기."""
    r = random.Random(3); idle = {o.name: about(a, [(round(3 * k / 12, 3), -40 + 25 * i + (r.uniform(-2.5, 2.5) if 0 < k < 12 else 0)) for k in range(13)], 2) for i, (o, p, a) in enumerate(nd)}; st = {o.name: about(a, [(0, 118), (.35 + .1 * i, 118), (.85 + .1 * i, -118), (1.5 + .1 * i, -40 + 25 * i), (2.2, -40 + 25 * i)], 8) for i, (o, p, a) in enumerate(nd)}
    return dict(Start=dict(length=2.2, tracks={**st, **extra.get("Start", {})}, events=[(.1, "thud"), (.35, "beep"), (1.6, "beep")]), Idle=dict(length=3.0, loop=True, tracks={**idle, **extra.get("Idle", {})}), Turn=dict(length=2.4, tracks={k: about(a, [(0, 0), (.6, steer * s), (.9, steer * s), (1.5, -steer * s), (1.8, -steer * s), (2.4, 0)]) for k, a, s in ax}), Use=dict(length=1.0, tracks=extra["Use"], events=[(.45, "thud")]))

def cockpit_rover():
    """여압 탐사차: 넓은 세 쪽 계기판, 두 손 조종간, 오른쪽 변속 레버, 머리 위 스위치판."""
    hw = 7.0; shell_cab(hw, -6.0, 8.8, -9.0, -2.6, 2.6, 3.6, 6.2); seat(); M = {}
    C = face(7.15, 0, -3.35, 34); WL, WR = face(6.75, 4.75, -3.40, 34, 24), face(6.75, -4.75, -3.40, 34, -24)
    loft([[(x, y, z) for x, z in ((5.75, -4.95), (6.15, -4.70), (8.05, -1.95), (8.7, -2.7), (8.7, -6.4), (7.2, -6.6), (6.3, -5.6))] for y in (-6.8, 6.8)], "dark", .05)
    with grp(C):
        slab(6.3, 3.0, .10, "paint", .25, -.02, .03); screws(5.9, 2.7, z=.08, r=.045, nx=6, ny=3); monitor(-1.62, .42, 2.05, 1.36); monitor(1.62, .42, 2.05, 1.36); slab(.98, 2.0, .06, "dark", .10, .08, .02, (0, .40))
        with grp(Matrix.Translation((0, 0, .13))): gauge(0, .92, .36, "Needle0"); gauge(0, .02, .36, "Needle1", red=.7)
        with grp(Matrix.Translation((0, 0, .08))): toggles(-2.3, -1.12, 6, .22, (0, 1, 4)); buttons(-.02, -1.12, 8, 2, .21, .19, {(0, 1): "EmitAmber", (3, 0): "EmitGreen", (7, 1): "orange"}); toggles(2.3, -1.12, 6, .22, (2, 3)); leds(-1.62, 1.33, 8, ("EmitGreen", "EmitGreen", "rubber", "EmitAmber")); leds(1.62, 1.33, 8, ("rubber", "EmitGreen", "EmitGreen", "rubber"))
    for W_, s in ((WL, 1), (WR, -1)):
        with grp(W_):
            slab(3.3, 3.0, .10, "paint2", .25, -.02, .03); screws(2.95, 2.7, z=.08, r=.045, nx=4, ny=3)
            with grp(Matrix.Translation((0, 0, .08))):
                if s > 0: monitor(.42, .55, 1.45, 1.0, 4); dial(-1.05, .85, .20); dial(-1.05, .22, .20, "orange"); buttons(.45, -.72, 6, 3, .23, .19, {(1, 2): "EmitGreen", (4, 0): "EmitAmber"}); guard_(-1.08, -.72)
                else: gauge(-.72, .62, .44, "Needle2", red=.85); gauge(.42, .62, .44, "Needle3", red=.6); grille(-.45, -.70, 1.7, .95, 6); toggles(.95, -.70, 4, .22, (1,)); dial(1.28, .62, .17)
    for k, F_ in (("Needle0", C @ Matrix.Translation((0, 0, .13))), ("Needle1", C @ Matrix.Translation((0, 0, .13))), ("Needle2", WR @ Matrix.Translation((0, 0, .08))), ("Needle3", WR @ Matrix.Translation((0, 0, .08)))): M[k] = F_
    cowl(7.95, -1.98, 6.75, 8.7, -2.55)
    for s in (-1, 1):                                                                              # 옆 조작대
        lx([(-1.4, .72, -5.2, -4.25, .12, .1), (4.4, .72, -5.2, -4.25, .12, .1), (5.6, .72, -5.2, -4.5, .12, .1)], "paint2", .04, s * 6.1); box((1.0, s * 6.1, -4.22), (4.6, 1.1, .06), .02, m="dark")
        with grp(Matrix.Translation((1.6, s * 6.1, -4.18)) @ cols(V((0, -1, 0)), V((1, 0, 0)), V((0, 0, 1))).to_4x4()): buttons(0, 1.35, 4, 4, .22, .20, {(0, 3): "EmitGreen", (3, 3): "orange"}); dial(-.26, .35, .16); dial(.26, .35, .16); toggles(0, -.35, 4, .22, (0, 2)); guard_(0, -1.2)
    with grp(face(4.35, 0, 2.95, -62)):                  # 머리 위 스위치판
        slab(5.2, 2.0, .30, "dark", .3, -.28, .04); slab(4.9, 1.7, .05, "paint2", .2, .0, .02); screws(4.6, 1.45, z=.05, r=.04, nx=5)
        with grp(Matrix.Translation((0, 0, .05))): toggles(-1.5, .38, 7, .22, (0, 1, 2, 5)); toggles(1.5, .38, 7, .22, (3, 4)); buttons(0, .36, 5, 2, .22, .20, {(2, 1): "EmitAmber"}); leds(0, -.10, 12, ("EmitGreen", "EmitGreen", "EmitAmber", "rubber")); [dial(x, -.42, .15) for x in (-1.9, -1.3, 1.3, 1.9)]; box((0, -.50, .05), (1.4, .20, .08), .02, m="gun"); box((0, -.50, .095), (1.2, .10, .01), 0, m="EmitWhite")
    with grp(face(7.0, 0, -6.6, -6)): slab(8.0, 2.4, .10, "paint2", .3, 0, .04); grille(-2.6, 0, 2.0, 1.2, 7); grille(2.6, 0, 2.0, 1.2, 7); screws(7.5, 2.0, z=.10, r=.05, nx=6)
    hb = V((4.75, 0, -3.95)); ca = V((-.84, 0, .54)).normalized(); root = hb - ca * 2.5; [cyl(root - ca * .1 + ca * .22 * k, root + ca * (.05 + .22 * k), .36 - .02 * (k % 2) * 3, 24, .02, m="rubber") for k in range(5)]; cyl(root + ca * .9, hb - ca * .35, .17, 20, m="steel"); F = part("Frame")
    U = ca.cross(V((0, 1, 0))).normalized(); U = U if U.z > 0 else -U; at = lambda y, u, c=0: hb + V((0, y, 0)) + U * u + ca * c; YM = Matrix.Translation(hb) @ cols(V((0, -1, 0)), U, ca).to_4x4()        # 조종간: 판의 X 오른쪽, Y 위, Z 운전자 쪽
    with grp(YM):
        cyl((0, 0, -.38), (0, 0, -.05), .30, 28, .03, m="gun"); slab(1.5, .95, .30, "dark", .22, -.12, .05); slab(1.1, .62, .06, "shell", .14, .17, .02)
        with grp(Matrix.Translation((0, 0, .22))): buttons(0, -.06, 4, 2, .21, .19, {(0, 1): "EmitCoil", (3, 1): "orange"})
        for s in (-1, 1): hose([(s * .6, -.12, .02), (s * 1.15, -.22, .0), (s * 1.68, -.10, .0), (s * 1.80, .20, .0)], .13, "gun"); box((s * 1.80, .22, 0), (.42, .16, .40), .04, m="dark"); hose([(s * 1.80, 1.55, .0), (s * 1.62, 1.74, -.03), (s * 1.30, 1.66, -.06)], .05, "gun"); box((s * 1.24, 1.60, -.06), (.26, .20, .16), .03, m="dark"); box((s * 1.24, 1.60, .03), (.14, .10, .02), .006, m="EmitAmber" if s > 0 else "EmitGreen")
        [grip_((s * 1.80, .92, .0), (s * .10, 1, -.05), 1.30, .17) for s in (-1, 1)]
    Y_ = part("Yoke")
    p = V((6.05, -3.35, -4.65)); box(p + V((.05, 0, -.05)), (.9, .60, .24), .05, m="gun"); box(p + V((.02, 0, .09)), (.72, .10, .05), .01, m="rubber"); G2 = part("LeverBase"); d = V((-.30, 0, 1)).normalized(); cyl(p, p + d * 1.35, .075, 16, m="steel"); [ring(p + d * x, d, .10, .03, 18, "rubber") for x in (.18, .28, .38)]; q = p + d * 1.45
    with grp(Matrix.Translation(q) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()): lathe([(-.22, .12), (-.16, .20), (.02, .24), (.20, .22), (.28, .12)], "dark", 24); [ring((0, 0, z), (0, 0, 1), .232, .014, 24, "rubber") for z in (-.06, .04, .14)]; cyl((0, 0, .26), (0, 0, .30), .08, 18, .01, m="orange")
    Lv = part("Lever"); PL = pedal(7.6, 1.1, -8.7, "PedalL"); PR = pedal(7.6, -1.1, -8.7, "PedalR"); nd = needles(M); hand = lambda s: YM @ V((s * 1.80, .92, 0)); up = tuple((YM.to_3x3() @ V((0, 1, 0))))
    piv = dict(Yoke=tuple(hb), Lever=tuple(p), PedalL=(7.6, 1.1, -8.7), PedalR=(7.6, -1.1, -8.7), **{o.name: a for o, a, b in nd}); ex = dict(Use=dict(Lever=dict(rot=key((0, 0), (.15, -4), (.45, 34), (.6, 30), (1.0, 30)))), Start=dict(Lever=dict(rot=key((0, 0), (2.2, 0))), Yoke=about(tuple(ca), [(0, 0), (.3, 0), (.6, 6), (.9, -4), (1.2, 0), (2.2, 0)])), Idle=dict(Yoke=about(tuple(ca), [(round(.25 * k, 2), .4 * sin(pi * k / 3) if 0 < k < 12 else 0) for k in range(13)], 2)))
    return finish_("rover", [F, Y_, Lv, PL, PR, G2] + [o for o, a, b in nd], dict(Yoke=dict(axis=list(ca), max=75), Lever=dict(axis=[0, 1, 0], min=-4, max=30), PedalL=dict(axis=[0, 1, 0], max=18), PedalR=dict(axis=[0, 1, 0], max=18), gripAxis=list(up)), dict(HandL=tuple(hand(-1)), HandR=tuple(hand(1)), Lever=tuple(q)), drive(nd, ex, [("Yoke", tuple(ca), 1)]), piv)
def key(*K): return [(t, (0, a, 0)) for t, a in K]

def stick(s, x, z, name):
    """팔걸이 끝의 조종 막대. 받침은 앞 부품에 남기고 막대만 따로 묶는다."""
    return [cyl((x, s * 2.75, z - .42), (x, s * 2.75, z - .18), .42, 28, .04, m="gun"), [cyl((x, s * 2.75, z - .20 + .09 * k), (x, s * 2.75, z - .13 + .09 * k), .34 - .045 * k, 24, .02, m="rubber") for k in range(5)]]
def cockpit_strider():
    """다리바퀴 작업차: 좁고 높은 운전석. 두 막대로 다리와 팔을 부린다. 위 모서리에 팔 끝을 보는 화면 둘."""
    hw = 5.0; shell_cab(hw, -5.6, 8.2, -8.8, -3.8, 3.0, 4.0, 6.0); seat(-1.4, -6.7, -8.8); M = {}; C = face(6.9, 0, -4.05, 40)
    loft([[(x, y, z) for x, z in ((5.3, -5.55), (5.7, -5.35), (7.75, -2.95), (8.1, -3.8), (8.1, -7.0), (6.9, -7.2), (6.0, -6.3))] for y in (-4.85, 4.85)], "dark", .05)
    with grp(C):
        slab(9.4, 3.0, .10, "paint", .25, -.02, .03); screws(9.0, 2.7, z=.08, r=.045, nx=8, ny=3); monitor(0, .38, 2.5, 1.46, 6)
        with grp(Matrix.Translation((0, 0, .08))):
            for s in (-1, 1):                                                                      # 양팔의 짐 무게 막대등
                slab(.95, 2.25, .05, "dark", .08, 0, .02, (s * 2.05, .22)); [box((s * 2.05 + dx, -.68 + .19 * k, .058), (.26, .12, .016), .004, m="rubber" if k > (6 if s > 0 else 4) + (dx > 0) else "EmitCoil" if k < 7 else "EmitAmber") for k in range(10) for dx in (-.17, .17)]
            gauge(-3.25, .72, .46, "Needle0"); gauge(3.25, .72, .46, "Needle1", red=.7); toggles(-3.3, -.35, 6, .22, (1, 2)); toggles(3.3, -.35, 6, .22, (0, 5)); buttons(0, -1.10, 10, 2, .22, .19, {(0, 0): "EmitAmber", (4, 1): "EmitGreen", (5, 1): "EmitGreen", (9, 0): "orange"}); dial(-2.0, -1.18, .17); dial(2.0, -1.18, .17, "orange"); guard_(4.1, -1.05); guard_(-4.1, -1.05); buttons(-3.1, -1.10, 4, 2, .22, .19); buttons(3.1, -1.10, 4, 2, .22, .19, {(1, 0): "EmitCoil"})
    M["Needle0"] = M["Needle1"] = C @ Matrix.Translation((0, 0, .08)); cowl(7.65, -2.90, 4.75, 8.05, -3.75, .5)
    for s in (-1, 1):                                                                              # 매단 화면
        W_ = face(5.55, s * 3.55, 2.35, -20, s * 24)
        with grp(W_): monitor(0, 0, 1.55, 1.05, 4); slab(1.5, 1.0, .22, "paint2", .2, -.22, .04); leds(0, .80, 6, ("EmitGreen", "rubber", "EmitAmber"))
        hose([W_ @ V((0, .5, -.2)), W_ @ V((0, .9, -.3)), (5.3, s * 3.55, 3.9)], .10, "gun"); hose([W_ @ V((.5, .5, -.2)), W_ @ V((.7, .95, -.35)), (4.6, s * 3.9, 3.85)], .045, "rubber")
        lx([(-1.2, .55, -4.9, -4.25, .12, .1), (3.4, .55, -4.7, -4.10, .12, .1), (4.9, .52, -4.4, -3.75, .12, .1)], "paint2", .04, s * 2.75); band([(-1.0, s * 2.75, -4.20), (1.2, s * 2.75, -4.10), (3.4, s * 2.75, -4.03)], .85, .14, "pad"); poly([(2.0, -4.7), (4.4, -4.5), (5.8, -7.2), (5.2, -7.2)], *sorted((s * 2.55, s * 2.95)), .04, m="dark"); stick(s, 4.45, -3.40, "")
        with grp(Matrix.Translation((3.55, s * 2.75, -4.02 + .06)) @ cols(V((0, -1, 0)), V((.99, 0, .11)), V((-.11, 0, .99))).to_4x4()): buttons(0, .06, 4, 1, .22, .20, {(1, 0): "EmitGreen"})
    with grp(face(4.4, 0, 3.35, -62)):
        slab(3.6, 1.7, .30, "dark", .3, -.28, .04); slab(3.3, 1.4, .05, "paint2", .2, 0, .02); screws(3.05, 1.2, z=.05, r=.04, nx=4)
        with grp(Matrix.Translation((0, 0, .05))): toggles(-.8, .26, 6, .22, (0, 3)); toggles(.8, .26, 6, .22, (1, 2)); [dial(x, -.30, .15) for x in (-1.1, 1.1)]; box((0, -.32, .05), (1.2, .20, .08), .02, m="gun"); box((0, -.32, .095), (1.0, .10, .01), 0, m="EmitWhite")
    F = part("Frame"); S_, piv, pts = [], {}, {}
    for s, n in ((1, "L"), (-1, "R")):
        p = V((4.45, s * 2.75, -3.35)); d = V((-.10, -s * .06, 1)).normalized(); cyl(p, p + d * .55, .11, 18, .01, m="steel"); g = p + d * 1.02; grip_(g, d, 1.15, .18)
        with grp(Matrix.Translation(p + d * 1.72) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()): lz([(-.14, .24, .24, .08), (-.02, .30, .30, .10), (.14, .28, .28, .10), (.20, .20, .20, .08)], "dark", .02); ball((0, 0, .24), .09, (1, 1, .6), "rubber"); [box((dx, dy, .205), (.08, .08, .04), .012, m=m) for dx, dy, m in ((-.14, .12, "orange"), (-.14, -.12, "EmitCoil"))]
        S_.append(part("Stick" + n)); piv["Stick" + n] = tuple(p); pts["Hand" + n] = tuple(g)
    p = V((5.55, 0, -5.35)); box(p + V((.05, 0, -.05)), (.8, .60, .24), .05, m="gun"); B = part("LeverBase"); d = V((-.35, 0, 1)).normalized(); cyl(p, p + d * .95, .07, 16, m="steel"); hose([p + d * .95 + V((0, y, 0)) + d * z for y, z in ((-.42, .30), (-.42, .02), (0, -.03), (.42, .02), (.42, .30))], .06, "gun"); cyl(p + d * 1.25 + V((0, -.5, 0)), p + d * 1.25 + V((0, .5, 0)), .10, 20, .02, m="orange"); Lv = part("Lever"); piv["Lever"] = tuple(p); PL = pedal(7.0, 1.5, -8.5, "PedalL", 1.3); PR = pedal(7.0, -1.5, -8.5, "PedalR", 1.3); piv.update(PedalL=(7.0, 1.5, -8.5), PedalR=(7.0, -1.5, -8.5)); nd = needles(M); piv.update({o.name: a for o, a, b in nd})
    k3 = lambda *K: dict(rot=list(K)); sw = lambda a, b: k3((0, (0, 0, 0)), (.5, (a, 12, 0)), (.9, (a, 12, 0)), (1.5, (b, -10, 0)), (1.8, (b, -10, 0)), (2.4, (0, 0, 0))); ex = dict(Use=dict(Lever=dict(rot=key((0, 0), (.15, 4), (.5, -36), (.65, -32), (1.0, -32)))), Idle=dict(StickL=dict(rot=wob((.5, .3, 0), 3.0)), StickR=dict(rot=wob((-.4, .4, 0), 3.0, 2))), Start=dict(StickL=k3((0, (0, 0, 0)), (.4, (0, 0, 0)), (.6, (0, 8, 0)), (.8, (0, -8, 0)), (1.0, (0, 0, 0)), (2.2, (0, 0, 0))), StickR=k3((0, (0, 0, 0)), (.5, (0, 0, 0)), (.7, (0, 8, 0)), (.9, (0, -8, 0)), (1.1, (0, 0, 0)), (2.2, (0, 0, 0)))))
    m = drive(nd, ex, []); m["Turn"]["tracks"] = dict(StickL=sw(-14, 14), StickR=sw(-14, 14)); tilt = dict(axisForward=[0, 1, 0], axisSide=[1, 0, 0], max=18)
    return finish_("strider", [F] + S_ + [Lv, PL, PR, B] + [o for o, a, b in nd], dict(StickL=tilt, StickR=tilt, Lever=dict(axis=[0, 1, 0], min=-32, max=4), PedalL=dict(axis=[0, 1, 0], max=18), PedalR=dict(axis=[0, 1, 0], max=18), gripAxis=[-.1, 0, 1]), pts, m, piv)

def cockpit_scout():
    """정찰차: 지붕 없는 차. 낮은 바람막이 뒤의 작은 계기 뭉치와 손잡이 막대(핸들바), 브레이크 레버."""
    M = {}; C = face(6.55, 0, -3.55, 36); hw = 2.6
    loft([[C @ V((x * k, y * k + dy, z)) for x, y in ((-2.35, -.75), (-1.9, -1.1), (1.9, -1.1), (2.35, -.75), (2.35, .55), (1.75, 1.05), (-1.75, 1.05), (-2.35, .55))] for z, k, dy in ((-1.5, .55, -.2), (-.9, .92, -.05), (-.1, 1.0, 0), (.02, .97, 0))], "shell", .05)
    with grp(C @ Matrix.Translation((0, 0, .03))):
        slab(4.2, 1.85, .05, "dark", .35, -.02, .02); screws(3.75, 1.5, z=.03, r=.04, nx=4); monitor(0, .16, 1.62, 1.02, 5); gauge(-1.48, .32, .44, "Needle0"); gauge(1.48, .32, .44, "Needle1", red=.7); toggles(-1.38, -.62, 4, .20, (0, 2)); toggles(1.38, -.62, 4, .20, (1,)); leds(0, -.78, 9, ("EmitGreen", "EmitGreen", "EmitAmber", "rubber"), .15)
    M["Needle0"] = M["Needle1"] = C @ Matrix.Translation((0, 0, .03))
    top = [C @ V((x, 1.02 - .20 * (abs(x) / 2) ** 3, z)) for x in np.linspace(-1.95, 1.95, 9) for z in (0,)]; loft([[p + V((dx, 0, dz)) for dx, dz in ((-.42, .02), (-.46, .10), (-.36, .16), (.7, .10), (.9, -.12), (.2, -.10))] for p in top], "foam", .02)
    n = 13; W_ = lambda u, k: C @ V((u * (2.25 - .35 * k), .95 + .75 * k - .18 * abs(u) ** 3, -.75 - .55 * k + .45 * abs(u) ** 2)); grid([[W_(u, k) for u in np.linspace(-1, 1, n)] for k in np.linspace(0, 1, 5)], "Glass", eye=(0, 0, 0)); hose([W_(u, 1) for u in np.linspace(-1, 1, n)], .045, "rubber"); [hose([W_(s, k) for k in np.linspace(0, 1, 5)], .04, "gun") for s in (-1, 1)]; [cap(W_(u, .06), C.to_3x3() @ V((0, 0, 1)), .05) for u in (-.8, -.3, .3, .8)]
    for s in (-1, 1): hose([(7.6, s * 1.2, -4.6), (8.0, s * 1.5, -5.6), (8.2, s * 1.7, -7.2)], .16, "gun"); box((8.2, s * 1.7, -7.2), (.7, .6, .3), .05, m="dark"); [cap((8.2 + dx, s * 1.7, -7.05), (0, 0, 1), .06) for dx in (-.22, .22)]; hose([C @ V((s * 1.0, -.9, -.8)), (7.0, s * 1.0, -5.4), (7.6, s * .7, -6.6), (8.0, s * .4, -7.6)], .07, "rubber"); hose([C @ V((s * 1.3, -.9, -.8)), (6.9, s * 1.5, -5.2), (7.7, s * 1.25, -6.7)], .045, "copper")
    hb = V((5.35, 0, -4.95)); ca = V((-.72, 0, .69)).normalized(); root = hb - ca * 3.3; cyl(root, hb - ca * .5, .20, 22, .02, m="dark"); [cyl(root + ca * k, root + ca * (k + .12), .27, 22, .02, m="gun") for k in (.6, 1.6, 2.4)]; box(root, (.9, 1.6, .5), .06, m="gun")
    lx([(4.6, .30, -6.4, -5.9, .08, .06), (6.6, .34, -6.6, -5.8, .08, .06), (7.6, .30, -7.2, -6.2, .08, .06)], "paint2", .04, -2.35); F = part("Frame")
    U = ca.cross(V((0, 1, 0))).normalized(); U = U if U.z > 0 else -U; YM = Matrix.Translation(hb) @ cols(V((0, -1, 0)), U, ca).to_4x4(); H = {}
    with grp(YM):
        cyl((0, 0, -.55), (0, 0, .02), .26, 26, .03, m="gun"); slab(1.3, .8, .22, "dark", .18, -.05, .04); slab(.95, .5, .05, "shell", .12, .17, .02); [cap((x, y, .22), (0, 0, 1), .04) for x in (-.36, .36) for y in (-.14, .14)]; box((0, 0, .23), (.30, .07, .02), .005, m="EmitCoil")
        for s in (-1, 1):
            hose([(s * .4, .10, .02), (s * .95, .55, .05), (s * 1.45, .86, .14), (s * 1.75, .92, .22)], .10, "steel"); a, b = V((s * 1.70, .92, .20)), V((s * 2.95, .74, .56)); d = (b - a).normalized(); H[s] = (a + d * .72, d)
            cyl(a + d * .12, b, .155, 22, .02, m="dark"); [cyl(a + d * (.18 + .115 * k), a + d * (.25 + .115 * k), .178, 22, .012, m="rubber") for k in range(9)]; cyl(b, b + d * .10, .20, 22, .02, m="gun"); cyl(a - d * .06, a + d * .13, .21, 22, .02, m="gun")
            p = a - d * .22; box(p + V((0, 0, .05)), (.34, .34, .40), .05, m="dark"); [box(p + V((dx * s, dy, .27)), (.10, .09, .05), .012, m=m) for dx, dy, m in ((-.08, .07, "orange" if s > 0 else "EmitGreen"), (.08, .07, "paint2"), (-.08, -.08, "paint2"), (.08, -.08, "red" if s > 0 else "paint2"))]
            hose([p + V((0, .16, -.05)), p + V((s * .25, .42, -.10)), a + d * .55 + V((0, .40, -.06)), a + d * 1.15 + V((0, .34, -.04))], .045, "steel"); hose([p + V((0, .1, -.12)), p + V((-s * .2, .5, -.5)), (s * .7, .5, -.9), (s * .3, -.1, -1.1)], .035, "rubber")
    B = part("Bars"); p = V((5.6, -2.35, -5.85)); d = V((-.12, 0, 1)).normalized(); cyl(p, p + d * 1.15, .08, 16, m="steel"); lathe([(-.18, .10), (-.12, .18), (.04, .21), (.18, .18), (.24, .08)], "orange", 24, p + d * 1.25, d); Lv = part("Lever"); PL = pedal(8.0, 1.0, -9.6, "PedalL", .9); PR = pedal(8.0, -1.0, -9.6, "PedalR", .9); nd = needles(M)
    piv = dict(Bars=tuple(hb), Lever=tuple(p), PedalL=(8.0, 1.0, -9.6), PedalR=(8.0, -1.0, -9.6), **{o.name: a for o, a, b in nd}); ex = dict(Use=dict(Lever=dict(rot=key((0, 0), (.15, 4), (.45, -34), (.6, -30), (1.0, -30)))), Start=dict(Bars=about(tuple(ca), [(0, 0), (.3, 0), (.6, 8), (.9, -8), (1.2, 0), (2.2, 0)])), Idle=dict(Bars=about(tuple(ca), [(round(.25 * k, 2), .5 * sin(pi * k / 3) if 0 < k < 12 else 0) for k in range(13)], 2)))
    return finish_("scout", [F, B, Lv, PL, PR] + [o for o, a, b in nd], dict(Bars=dict(axis=list(ca), max=35), Lever=dict(axis=[0, 1, 0], min=-30, max=4), PedalL=dict(axis=[0, 1, 0], max=18), PedalR=dict(axis=[0, 1, 0], max=18), gripAxisL=list(YM.to_3x3() @ -H[-1][1]), gripAxisR=list(YM.to_3x3() @ -H[1][1])), dict(HandL=tuple(YM @ H[-1][0]), HandR=tuple(YM @ H[1][0]), Lever=tuple(p + d * 1.25)), drive(nd, ex, [("Bars", tuple(ca), 1)], 32), piv)

def look_cab(n, out, mo):
    k = n.split("_")[1]; e = EYE[k]; stage(2.6, fill=.0); info = json.load(open(f"{out}/{n}.motion.json", encoding="utf-8"))
    with bpy.data.libraries.load(f"{S_}/vout/vehicles.blend") as (a, b): b.objects = [k + "_body"]
    o = b.objects[0]; bpy.context.scene.collection.objects.link(o); o.matrix_world = Matrix(((0, 1, 0, -e[1]), (-1, 0, 0, e[0]), (0, 0, 1, -e[2]), (0, 0, 0, 1)))
    for m in o.data.materials:                                                                     # 게임처럼 뒷면을 비친다
        nt = m.node_tree; u = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"); s = u.inputs[0].links[0].from_socket; mx, tr, g = (nt.nodes.new("ShaderNode" + t) for t in ("MixShader", "BsdfTransparent", "NewGeometry")); nt.links.new(g.outputs["Backfacing"], mx.inputs[0]); nt.links.new(s, mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], u.inputs[0])
    if k != "scout": l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = 5; l.data.size = .5; l.location = (-.1, 0, .30); l.rotation_euler = V((.8, 0, -.6)).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.collection.objects.link(l)
    eye(f"{out}/{n}_fp.jpg"); eye(f"{out}/{n}_down.jpg", look=(1, 0, -.8)); eye(f"{out}/{n}_right.jpg", look=(.7, -.8, -.45)); H = [bpy.data.objects["P_Hand" + s].matrix_world.translation.copy() for s in "LR"]; c = info["controls"]; ax = [c.get("gripAxisL", c.get("gripAxis")), c.get("gripAxisR", c.get("gripAxis"))]
    hold(H[0], ax[0], "L"); hold(H[1], ax[1], "R"); eye(f"{out}/{n}_hands.jpg")
ALL = dict(cockpit_rover=(cockpit_rover, look_cab, 4096), cockpit_strider=(cockpit_strider, look_cab, 4096), cockpit_scout=(cockpit_scout, look_cab, 4096))
