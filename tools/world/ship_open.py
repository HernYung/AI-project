"""배 안에서 여닫는 가구: 사물함, 침대 밑 서랍, 작업대 서랍, 공구 수레, 주방 찬장. ship_kit의 통짜 모양을 몸통과 움직이는 부품으로 나누고 속을 비운다(IDEA-0062).
blender -b --python tools/world/ship_open.py -- <출력> [크기] [preview] [set2]
묶음 둘: 기본 = 가구(ship_open, kit_open), set2 = 벽 점검판·보급 상자·화물 컨테이너(ship_open2, kit_open2).
결과: ship_open.fbx(M_<이름>), ship_open.json(부품: 축, 움직이는 만큼, 속 칸), kit_open_{color,orm,normal}.png
좌표: 앞 = -Y, 원점 = 원래 부품과 같다. json은 Unity 좌표(-x, z, -y)."""
import bpy, sys, os, math, json, bmesh
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ship_kit as sk
from ship_kit import box, cyl, bar, plate, bolt, louver, handle, end_panel, hulk, ring, hose, scr, tag, back, H
# 몸통 충돌 상자 (가운데, 크기). 열린 안쪽에 눈길이 닿게 칸 앞은 비운다
SOLID = dict(locker=[((0, -.12, 1.6), (3.0, .26, 3.2)), ((0, -.17, .1), (2.96, .36, .2))],
    bunk=[((0, .03, .18), (2.25, .94, .34)), ((0, -.02, 1.34), (2.25, 1.1, 1.96))], bench=[((0, 0, .92), (2.27, .93, .12)), ((-.98, 0, .43), (.3, .86, .86)), ((.98, 0, .43), (.28, .86, .86)), ((.55, .02, .6), (.74, .7, .52)), ((0, .4, 1.5), (2.24, .12, 1.2))],
    galley=[((0, -.28, .42), (2.24, .56, .84)), ((0, -.31, .87), (2.26, .66, .07)), ((0, -.02, 1.25), (2.2, .06, .8)), ((0, -.17, 1.82), (2.26, .34, .57)), ((-.72, -.26, 1.08), (.5, .42, .37))], cart=[((0, .02, .47), (.9, .44, .9)), ((.03, 0, .93), (1.02, .6, .08))],
    wall_plain=[((0, .016, 1.6), (3.0, .088, 3.2)), ((-1.42, -.07, 1.6), (.16, .2, 3.2)), ((1.42, -.07, 1.6), (.16, .2, 3.2))], crate=[((0, .06, .5), (1.32, .84, 1.0)), ((0, 0, .06), (1.35, .99, .12)), ((0, 0, .95), (1.33, .97, .11))],
    container=[((0, 0, .09), (5.9, 2.4, .18)), ((0, 0, 2.53), (6.0, 2.4, .16)), ((0, 1.15, 1.3), (5.95, .12, 2.5)), ((0, -1.15, 1.3), (5.95, .12, 2.5)), ((0, 0, 1.0), (3.0, 2.2, 1.9))])
PARTS = {}; PIECES = {}; NOW = [None]
U = lambda v: dict(x=-v[0], y=v[2], z=-v[1])

def put(name, at=(0, 0, 0)):
    """지금까지 만든 조각을 한 물체로 합친다. at = 축(원점)."""
    L = sk.OBJ; bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = name
    o.data.transform(__import__("mathutils").Matrix.Translation(-Vector(at))); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(32)); PIECES[name] = o; sk.OBJ = []; sk.tag("paint"); return o
def part(of, k, kind, at, amount, title, face=((0, 0, 0), (0, 0, 0)), slots=(), carry=0, long=0, twin=-1, yaw=0):
    """of의 k번째 부품. kind: hinge(세로 축) / flip(위 축) / slide(앞으로). face = 열린 자리 (가운데, 크기). slots = 물건 놓는 칸 (바닥 가운데, 크기)."""
    PARTS.setdefault(of, []).append(dict(mesh=f"{of}_{k}", kind=kind, pos=U(at), amount=amount, title=title, twin=twin, yaw=yaw, carry=carry, maxLength=long, face=U(face[0]), faceSize=dict(x=face[1][0], y=face[1][2], z=face[1][1]),
        slots=[dict(at=U(p), size=dict(x=s[0], y=s[2], z=s[1])) for p, s in slots])); put(f"{of}_{k}", at)
def tray(x0, x1, y0, y1, z0, z1, m="paint2", t=.012):
    """서랍 속통: 바닥과 네 벽."""
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2; box((cx, cy, z0 + t / 2), (x1 - x0, y1 - y0, t), 0, m=m)
    for x in (x0 + t / 2, x1 - t / 2): box((x, cy, cz), (t, y1 - y0, z1 - z0), .002, m=m); box((x + (t if x > cx else -t), cy, cz), (.012, (y1 - y0) * .96, .035), .003, m="steel")  # 레일
    for y in (y0 + t / 2, y1 - t / 2): box((cx, y, cz), (x1 - x0, t, z1 - z0), .002, m=m)
def grid(x0, x1, y0, y1, z, h, nx, ny=1):
    """바닥 z에 물건 칸을 nx × ny로 나눈다."""
    w, d = (x1 - x0) / nx, (y1 - y0) / ny; return [((x0 + w * (i + .5), y0 + d * (j + .5), z), (w * .92, d * .92, h)) for j in range(ny) for i in range(nx)]

def locker():
    back(); box((0, -.17, .1), (2.96, .36, .2), .02, m="dark"); box((0, -.17, H - .1), (2.96, .36, .2), .02, m="dark"); box((0, -.012, H / 2), (2.94, .024, H - .3), .004, m="paint2")
    for x in (-1.46, -.75, 0, .75, 1.46): box((x, -.17, H / 2), (.1, .36, H - .1), .02, m="paint"); [bolt(x, -.35, z) for z in (.35, 1.3, 2.17, 2.85)]
    X = [-1.1 + i * .735 for i in range(4)]
    for x in X:
        box((x, -.16, 2.16), (.66, .28, .05), .006, m="dark"); box((x, -.29, 2.16), (.62, .08, .09), .014, m="dark")
        for z in (.92, 1.58): box((x, -.14, z), (.66, .235, .022), .004, m="steel"); box((x, -.252, z - .008), (.66, .012, .04), .003, m="steel")
        for s in (-1, 1): [box((x + s * .315, -.14, z), (.02, .2, .03), .003, m="dark") for z in (.895, 1.555)]
        [cyl((x + dx, -.024, 2.03), (x + dx, -.075, 2.045), .008, 8, m="steel") for dx in (-.2, 0, .2)]; box((x, -.026, 2.03), (.5, .008, .05), .002, m="dark")
        [box((x, -.0255, z), (.5, .004, .012), 0, m="dark") for z in (.45, .55, 1.15, 1.25)]
    put("locker")
    for i, x in enumerate(X):
        with sk.mt("paint2"): plate(x - .3, x + .3, .25, 2.08, -.285, .025, .06, True)
        box((x, -.279, 1.165), (.52, .012, 1.74), .003, m="dark"); [box((x + s * .27, -.27, 1.165), (.02, .03, 1.7), .004, m="steel") for s in (-1, 1)]; [box((x, -.27, z), (.52, .03, .02), .004, m="steel") for z in (.33, 1.165, 2.0)]   # 문 안쪽 테두리
        louver(x - .19, x + .19, 1.62, 1.94, -.33, 4); bar((x + .17, -.4, .95), (x + .17, -.4, 1.3)); [cyl((x + .17, -.32, z), (x + .17, -.4, z), .013, 10, m="steel") for z in (.97, 1.28)]; box((x - .08, -.335, 1.2), (.2, .02, .1), .005, m="steel"); box((x + .235, -.262, 1.12), (.03, .02, .14), .004, m="steel")
        [cyl((x - .3, -.33, z), (x - .3, -.33, z + .16), .026, 12, .004, m="steel") for z in (.5, 1.75)]
        S = [s for z, h in ((.2, .68), (.935, .6), (1.595, .4)) for s in grid(x - .3, x + .3, -.24, -.03, z, h, 2)]; part("locker", i, "hinge", (x - .3, -.33, 0), 112, "사물함", ((x, -.262, 1.165), (.58, .01, 1.8)), S, 60, .62)
    for i, x in enumerate(X):
        with sk.mt("paint"): plate(x - .3, x + .3, 2.24, 2.94, -.285, .025, .06, True)
        box((x, -.279, 2.59), (.52, .012, .6), .003, m="dark"); [box((x, -.27, z), (.52, .03, .02), .004, m="steel") for z in (2.32, 2.86)]; bar((x - .12, -.4, 2.45), (x + .12, -.4, 2.45), .018); [cyl((x + s * .1, -.32, 2.45), (x + s * .1, -.4, 2.45), .012, 10, m="steel") for s in (-1, 1)]; [cyl((x + s * .2 - .05, -.318, 2.945), (x + s * .2 + .05, -.318, 2.945), .016, 10, m="steel") for s in (-1, 1)]
        part("locker", i + 4, "flip", (x, -.318, 2.945), 86, "위 칸", ((x, -.262, 2.59), (.58, .01, .68)), grid(x - .3, x + .3, -.24, -.03, 2.19, .62, 2), 40, .62)

def bunk():
    [end_panel(s * 1.065, s, -.44, .44, .12, 2.2) for s in (-1, 1)]
    for x in (-1.03, 1.03): box((x, 0, 1.15), (.07, 1.02, 2.3), .015, m="paint"); [box((x, y, 1.16), (.15, .13, 2.32), .025, m="dark") for y in (-.46, .46)]; [bolt(x, -.525, z) for z in (.3, .95, 1.62, 2.2)]
    box((0, .5, 1.15), (2.1, .05, 2.3), .01, m="paint2")
    for z in (.38, 1.5):
        box((0, 0, z), (2.02, .98, .12), .015, m="dark"); box((0, -.01, z + .14), (1.9, .86, .17), .05, (0, 0, 0), 3, m="fabric"); box((-.72, -.01, z + .27), (.36, .6, .12), .05, (0, 0, 0), 3, m="pillow"); box((.25, -.03, z + .19), (1.34, .93, .12), .05, (0, 0, 0), 3, m="blanket")
        box((-.36, -.03, z + .235), (.16, .94, .06), .025, m="pillow"); box((0, -.49, z + .05), (2.0, .07, .17), .018, m="paint2"); [bolt(x, -.525, z + .05, .018) for x in (-.7, 0)]; box((-.8, .44, z + .62), (.3, .06, .08), .012, m="EmitWhite")
    box((0, 0, .015), (2.0, .96, .03), .004, m="dark"); box((0, 0, .17), (.05, .94, .3), .006, m="dark")
    for z in (.65, .95, 1.25): cyl((.62, -.56, z), (.98, -.56, z), .024, 12, m="steel")
    for x in (.62, .98): cyl((x, -.56, .45), (x, -.56, 1.85), .03, 12, m="steel")
    put("bunk")
    for i, x in enumerate((-.5, .5)):
        box((x, -.47, .17), (.92, .04, .28), .01, m="paint2"); handle(x, -.49, .2, .2); tray(x - .43, x + .43, -.45, .38, .045, .27)
        part("bunk", i, "slide", (x, -.47, .17), .62, "침대 밑 서랍", ((x, -.04, .3), (.84, .78, .01)), grid(x - .4, x + .4, -.42, .35, .06, .2, 3, 2), 50, .8)

def bench():
    box((0, 0, .92), (2.24, .9, .11), .018, m="steel"); [hulk(s * .98 - .13, s * .98 + .13, -.4, .4, 0, .88, .09) for s in (-1, 1)]; [bolt(x, -.45, .92) for x in (-.95, -.4, .15, .95)]; box((0, .1, .2), (1.86, .6, .04), .006, m="dark")
    for x in (.19, .91): box((x, 0, .62), (.02, .72, .5), .004, m="dark")
    box((.55, .35, .62), (.72, .02, .5), .004, m="dark"); box((.55, 0, .38), (.74, .72, .02), .004, m="dark"); [box((.55, -.35, z), (.72, .02, .012), .002, m="dark") for z in (.54, .70)]
    box((0, .41, 1.5), (2.2, .04, 1.1), .008, m="dark"); box((0, .3, 2.08), (2.0, .2, .06), .01, m="paint"); box((0, .3, 2.045), (1.8, .1, .012), 0, m="EmitWhite"); rnd = __import__("random").Random(7)
    for i in range(9): L = .18 + rnd.random() * .3; x = -.95 + i * .23; box((x, .37, 1.75 - L / 2), (.035, .025, L), .006, m="steel"); box((x, .36, 1.75 - L), (.05, .035, .12), .01, m=("orange", "rubber", "hazard")[i % 3]); box((x, .36, 1.77), (.075, .035, .07), .01, m="steel")
    put("bench")
    for i, z in enumerate((.46, .62, .78)):
        with sk.mt("paint2"): plate(.21, .89, z - .07, z + .07, -.36, .02, .01, False)
        bar((.42, -.45, z), (.68, -.45, z), .015); [cyl((x, -.385, z), (x, -.45, z), .01, 8, m="steel") for x in (.44, .66)]; tray(.23, .87, -.365, .3, z - .06, z + .045)
        part("bench", i, "slide", (.55, -.36, z), .46, "작업대 서랍", ((.55, -.03, z + .06), (.62, .62, .01)), grid(.25, .85, -.34, .28, z - .045, .135, 3, 2), 30, .6)

def galley():
    X = [-.79 + k * .54 for k in range(4)]                                                # 문 가운데
    box((0, -.012, .42), (2.2, .024, .84), .004, m="paint2"); [box((s * 1.085, -.3, .42), (.03, .6, .84), .006, m="paint") for s in (-1, 1)]; box((0, -.31, .87), (2.24, .64, .05), .015, m="steel"); box((0, -.32, .06), (2.26, .66, .12), .02, m="dark"); box((0, -.55, .81), (2.2, .1, .06), .008, m="paint")
    [box((x, -.6, .45), (.09, .08, .8), .016, m="dark") for x in (-1.08, -.54, 0, .54, 1.08)]; [box((x, -.3, .45), (.02, .58, .78), .003, m="paint2") for x in (-.54, 0, .54)]; [box((x, -.28, .46), (.5, .5, .018), .003, m="steel") for x in X]
    box((0, -.02, 1.25), (2.2, .04, .75), .008, m="paint2"); [box((s * 1.085, -.19, 1.82), (.03, .38, .5), .006, m="paint") for s in (-1, 1)]; [box((0, -.19, z), (2.2, .38, .03), .006, m="paint") for z in (1.585, 2.055)]; box((0, -.012, 1.82), (2.2, .024, .5), .004, m="paint2"); [box((x, -.19, 1.82), (.03, .36, .46), .004, m="paint2") for x in (-.54, 0, .54)]
    [box((0, -.38, z), (2.26, .08, .07), .014, m="dark") for z in (1.57, 2.07)]; box((0, -.3, 1.56), (1.9, .05, .015), 0, m="EmitWhite")
    box((-.72, -.26, 1.08), (.5, .4, .36), .025, m="dark"); box((-.79, -.465, 1.08), (.3, .012, .26), .01, m="rubber"); scr((-.56, -.467, 1.16), .1, .08, 3); [box((-.56, -.468, 1.02 + k * .035), (.06, .01, .02), .003, m="orange") for k in range(3)]
    box((.55, -.3, .885), (.5, .38, .03), .02, m="dark"); hose([(.55, -.08, .9), (.55, -.08, 1.18), (.55, -.2, 1.22), (.55, -.24, 1.12)], .014, "steel")
    for k, (x, y, m) in enumerate(((-.3, -.22, "orange"), (-.2, -.36, "pillow"), (-.1, -.2, "paint"), (.02, -.34, "pillow"))): cyl((x, y, .895), (x, y, .985), .04, 16, .004, m=m); ring((x + .045, y, .94), (0, 1, 0), .026, .006, 14, m)
    cyl((.95, -.2, .895), (.95, -.2, 1.2), .07, 18, .01, m="steel"); box((.9, -.44, .93), (.24, .16, .06), .012, m="blanket"); [box((.2, -.22, .91 + k * .022), (.26, .18, .014), .004, m=("paint2", "hazard")[k % 2]) for k in range(3)]
    put("galley")
    for k, x in enumerate(X):
        with sk.mt("paint2"): plate(x - .22, x + .22, .15, .78, -.615, .02, .03, True)
        box((x, -.609, .465), (.38, .012, .56), .003, m="dark"); bar((x - .09, -.7, .68), (x + .09, -.7, .68), .016); [cyl((x + s * .075, -.64, .68), (x + s * .075, -.7, .68), .01, 8, m="steel") for s in (-1, 1)]; [cyl((x - .22, -.64, z), (x - .22, -.64, z + .08), .013, 10, m="steel") for z in (.22, .62)]
        part("galley", k, "hinge", (x - .22, -.64, 0), 86 if k == 0 else 108, "조리대 아래 칸", ((x, -.59, .465), (.44, .01, .62)), grid(x - .22, x + .22, -.52, -.05, .125, .3, 2, 2) + grid(x - .22, x + .22, -.52, -.05, .47, .26, 2, 2), 40, .5)
    for k, x in enumerate(X):
        with sk.mt("paint2"): plate(x - .23, x + .23, 1.6, 2.04, -.385, .022, .04, True)
        box((x, -.379, 1.82), (.38, .012, .36), .003, m="dark"); box((x + .17, -.44, 1.66), (.03, .04, .09), .006, m="steel"); [cyl((x - .23, -.412, z), (x - .23, -.412, z + .07), .012, 10, m="steel") for z in (1.65, 1.92)]
        part("galley", k + 4, "hinge", (x - .23, -.412, 0), 86 if k == 0 else 105, "찬장", ((x, -.36, 1.82), (.46, .01, .42)), grid(x - .23, x + .23, -.35, -.03, 1.602, .4, 3, 1), 25, .45)

def cart():
    hulk(-.44, .44, -.26, .26, .13, .92, .09, "paint", .1, False)
    core = [o for o in sk.OBJ if max(o.dimensions) > .7 and abs(o.dimensions.z - .79) < .01 and o.dimensions.x > .5][0]; sk.OBJ.remove(core); bpy.data.objects.remove(core)   # 속을 채운 덩어리를 빼고 판으로 두른다
    [box((s * .405, 0, .52), (.02, .46, .78), .003, m="dark") for s in (-1, 1)]; box((0, .225, .52), (.82, .02, .78), .003, m="dark"); box((0, 0, .2), (.82, .46, .02), .003, m="dark"); [box((0, -.22, z), (.78, .02, .014), .002, m="dark") for z in (.3675, .5225, .6775)]
    box((0, 0, .94), (.94, .58, .05), .015, m="steel"); [cyl((x - .035, y, .085), (x + .035, y, .085), .085, 20, .012, m="rubber") for x in (-.36, .36) for y in (-.18, .18)]; [box((x, y, .12), (.12, .1, .1), .012, m="dark") for x in (-.36, .36) for y in (-.18, .18)]; bar((.53, -.2, .86), (.53, .2, .86), .024); [box((.49, y, .86), (.1, .05, .05), .01, m="dark") for y in (-.18, .18)]
    put("cart")
    for k in range(4):
        z = .29 + k * .155; box((0, -.25, z), (.68, .05, .135), .012, m="orange" if k == 3 else "paint2"); bar((-.2, -.315, z), (.2, -.315, z), .014); [cyl((x, -.27, z), (x, -.315, z), .01, 8, m="steel") for x in (-.17, .17)]; tray(-.33, .33, -.23, .2, z - .062, z + .05)
        part("cart", k, "slide", (0, -.25, z), .34, "수레 서랍", ((0, -.02, z + .062), (.64, .4, .01)), grid(-.31, .31, -.21, .18, z - .048, .13, 3, 1), 25, .6)

def wall_plain():
    """벽 점검판: 아래 두 문과 위 오른쪽 문이 열리고 속에 배관, 차단기, 단자가 있다. 이름 끝 s = 가려서 못 여는 자리에 쓰는 볼트 고정판."""
    dk = lambda x0, x1, z0, z1: box(((x0 + x1) / 2, .02, (z0 + z1) / 2), (x1 - x0, .04, z1 - z0), 0, m="dark")
    box((0, .05, H / 2), (sk.W, .02, H), 0, m="dark"); dk(-1.5, 1.5, 0, .29); dk(-1.5, 1.5, 1.10, 1.20); dk(-1.5, 1.5, 2.50, H); dk(-1.5, .60, 1.2, 2.5); dk(1.32, 1.5, 0, 2.6); dk(-1.5, -1.32, 0, 1.2); dk(-.05, .05, .2, 1.2); sk.frame_posts()
    with sk.mt("paint2"): plate(-1.34, .52, 1.18, 2.52, 0, .04, .12); plate(-1.3, 1.3, 2.7, 3.02, 0, .035, .05)
    box((0, -.045, 2.62), (2.64, .09, .1), .015, m="dark"); box((0, -.075, 2.565), (2.5, .03, .014), 0, m="EmitWhite"); plate(-1.16, -.35, 1.42, 2.28, -.04, .02, .07, m="paint"); box((0, -.06, 1.85), (.05, .05, .9), .01, m="steel"); box((.3, -.045, 1.85), (.22, .02, .34), .006, m="dark")
    for z, r, m in ((.42, .024, "copper"), (.52, .024, "steel"), (.66, .032, "paint"), (.98, .016, "orange")):                      # 왼쪽 아래: 배관
        cyl((-1.31, .004, z), (-.06, .004, z), r, 14, m=m); [box((x, .012, z), (.03, .05, r * 2 + .02), .003, m="steel") for x in (-1.12, -.3)]
    cyl((-.72, .004, .66), (-.72, .004, .98), .016, 12, m="copper"); ring((-.72, -.028, .82), (0, 1, 0), .045, .007, 18, "orange"); cyl((-.72, .0, .82), (-.72, -.03, .82), .009, 8, m="steel"); cyl((-1.0, .0, .84), (-1.0, -.022, .84), .045, 20, .003, m="steel"); cyl((-1.0, -.022, .84), (-1.0, -.024, .84), .036, 20, m="pillow")
    for r in range(2):                                                                   # 오른쪽 아래: 차단기 두 줄
        z = .88 - r * .3; box((.68, .02, z), (1.16, .02, .2), .003, m="steel"); [box((.16 + c * .087, .0, z), (.076, .04, .14), .004, m="rubber" if (c + r) % 5 else "orange") for c in range(13)]; [box((.16 + c * .087, -.026, z + (.02 if (c * 7 + r) % 6 else -.02)), (.026, .018, .036), .002, m="pillow") for c in range(13)]; box((.68, .018, z + .125), (1.1, .012, .02), 0, m="pillow")
    for k in range(5): hose([(.2 + k * .22, .012, .5), (.22 + k * .22, .0, .42), (.3 + k * .2, .012, .3)], .009, ("rubber", "orange", "copper")[k % 3])
    for k in range(6): x = .68 + k * .056; hose([(x, .012, 2.48), (x + .012 * (k % 3 - 1), .0, 2.2), (x, .004, 1.98)], .0095, ("rubber", "orange", "rubber", "copper", "pillow", "rubber")[k])   # 위 오른쪽: 배선 다발과 단자
    box((.83, .014, 1.9), (.4, .03, .14), .004, m="paint2"); [cyl((.67 + k * .053, .0, 1.9), (.67 + k * .053, -.012, 1.9), .012, 10, m="steel") for k in range(7)]; box((1.17, .008, 1.95), (.2, .05, .72), .006, m="paint"); [box((1.17, -.02, 2.2 - k * .1), (.13, .008, .05), .002, m="rubber") for k in range(6)]; [box((.83, .02, 1.5 + k * .1), (.42, .02, .06), .003, m=("steel", "dark")[k % 2]) for k in range(3)]
    put("wall_plain")
    for k, (x0, x1, hx, sgn) in enumerate(((-1.34, -.03, -1.34, 1), (.03, 1.34, 1.34, -1))):
        for seal in (False, True):
            with sk.mt("paint"): plate(x0, x1, .27, 1.12, -.04, .024, .08)
            if not seal:
                e = x1 - .1 if sgn > 0 else x0 + .1; handle(e, -.07, .7, .2, True); [cyl((hx + sgn * .012, -.082, z), (hx + sgn * .012, -.082, z + .12), .016, 10, m="steel") for z in (.38, .88)]; box(((x0 + x1) / 2, -.034, .695), (1.16, .012, .72), .003, m="dark"); part("wall_plain", k, "hinge", (hx, -.075, 0), 100 * sgn, "점검 뚜껑")
            else: [bolt((x0 + x1) / 2 + s * .22, -.078, z) for s in (-1, 1) for z in (.36, 1.03)]; put(f"wall_plain_{k}s", (hx, -.075, 0))
    for seal in (False, True):
        with sk.mt("paint"): plate(.58, 1.34, 1.18, 2.52, -.04, .034, .09)
        louver(.76, 1.24, 1.36, 1.86, -.09, 7); plate(.76, 1.24, 2.0, 2.36, -.09, .012, .03, m="orange")
        if not seal: handle(.66, -.085, 1.93, .18, True); [cyl((1.328, -.092, z), (1.328, -.092, z + .13), .016, 10, m="steel") for z in (1.4, 2.15)]; box((.96, -.034, 1.85), (.62, .012, 1.18), .003, m="dark"); part("wall_plain", 2, "hinge", (1.34, -.085, 0), -105, "배선 뚜껑")
        else: put("wall_plain_2s", (1.34, -.085, 0))

def hollow(test):
    """hulk가 채운 속 덩어리를 뺀다."""
    o = next(o for o in sk.OBJ if test(o.dimensions)); sk.OBJ.remove(o); bpy.data.objects.remove(o)

def crate():
    hulk(-.65, .65, -.47, .47, 0, 1.0, .15, "paint", .12, False); hollow(lambda d: d.x > 1.1 and d.y > .8 and d.z > .95)
    [box((s * .595, 0, .5), (.02, .86, .96), .003, m="dark") for s in (-1, 1)]; box((0, .42, .5), (1.2, .02, .96), .003, m="dark"); box((0, 0, .14), (1.2, .86, .02), .003, m="paint2"); box((0, 0, .9), (1.2, .86, .02), .003, m="dark"); box((0, .02, .52), (1.18, .76, .018), .003, m="steel")
    box((0, .455, .5), (.95, .04, .62), .015, m="paint2"); [box((x, .475, .5), (.09, .05, .7), .014, m="dark") for x in (-.26, .26)]; box((0, 0, .985), (.9, .6, .05), .015, m="paint2"); [box((x, 0, 1.0), (.09, .8, .05), .012, m="dark") for x in (-.3, .3)]
    put("crate")
    box((0, -.455, .52), (.98, .035, .72), .014, m="paint2"); [box((x, -.475, .52), (.09, .04, .7), .012, m="dark") for x in (-.26, .26)]; box((0, -.478, .34), (.38, .012, .07), .003, m="hazard"); bar((-.17, -.55, .62), (.17, -.55, .62)); [cyl((x, -.47, .62), (x, -.55, .62), .014, 10, m="steel") for x in (-.15, .15)]; [box((.42, -.49, z), (.1, .05, .06), .008, m="steel") for z in (.3, .74)]; [cyl((-.49, -.485, z), (-.49, -.485, z + .12), .016, 10, m="steel") for z in (.24, .68)]
    part("crate", 0, "hinge", (-.49, -.485, 0), 112, "보급 상자", ((0, -.425, .52), (.96, .01, .7)), grid(-.56, .56, -.38, .38, .152, .35, 3, 2) + grid(-.56, .56, -.38, .38, .53, .35, 3, 2), 200, 1.0)

def container():
    """화물 컨테이너: 양 끝 문이 짝으로 열리고 사람이 들어간다. 안쪽 짐 더미에서 물건을 꺼낸다."""
    [box((0, s * 1.14, 1.3), (5.86, .03, 2.44), .004, m="paint") for s in (-1, 1)]; box((0, 0, 2.53), (5.86, 2.26, .04), .004, m="paint"); box((0, 0, .1), (5.86, 2.26, .1), .006, m="dark"); [box((-2.7 + i * .6, 0, .156), (.5, 2.2, .012), .003, m="tread") for i in range(10)]
    [box((sx * 2.94, sy * 1.14, 1.3), (.16, .16, 2.6), .015, m="dark") for sx in (-1, 1) for sy in (-1, 1)]; [box((0, sy * 1.14, z), (6.0, .16, .16), .015, m="dark") for sy in (-1, 1) for z in (.08, 2.52)]; [box((sx * 2.94, 0, z), (.12, 2.2, .14), .012, m="dark") for sx in (-1, 1) for z in (.08, 2.54)]
    for s in (-1, 1):
        [box((-2.7 + i * .3, s * 1.165, 1.3), (.14, .05, 2.26), .012, m="paint") for i in range(19)]; [box((-2.7 + i * .3, s * 1.115, 1.3), (.12, .03, 2.26), .008, m="paint2") for i in range(19)]; box((0, s * 1.2, 1.9), (1.5, .012, .5), 0, m="orange"); box((0, s * .5, 2.5), (4.6, .05, .02), .004, m="EmitWhite")
        for z in (.95, 1.75): box((0, s * 1.09, z), (5.6, .02, .05), .004, m="steel")
    for i, (x, y, z, w, d, h, m) in enumerate(((-.8, -.55, .17, 1.3, 1.0, .85, "paint"), (.6, -.5, .17, 1.4, 1.1, .7, "paint2"), (-.7, .55, .17, 1.4, 1.0, .6, "paint2"), (.75, .55, .17, 1.2, 1.0, .95, "paint"), (-.75, -.5, 1.03, 1.0, .8, .6, "orange"), (.6, -.5, .88, 1.1, .8, .55, "paint"), (-.65, .55, .78, 1.1, .8, .7, "paint"), (.7, .55, 1.13, .9, .7, .45, "blanket"))):
        box((x, y, z + h / 2), (w, d, h), .02, m=m); [box((x + s * w * .3, y, z + h / 2), (.05, d + .02, h + .02), .008, m="dark") for s in (-1, 1)]; [box((x + s * (w / 2 + .004), y, z + h * .55), (.012, d * .5, .1), .003, m="hazard" if i % 3 == 0 else "steel") for s in (-1, 1)]
    put("container")
    for e in (-1, 1):
        for j, y in enumerate((-1, 1)):
            box((e * 2.965, y * .55, 1.3), (.05, 1.04, 2.28), .015, m="paint2"); box((e * 2.935, y * .55, 1.3), (.012, .9, 2.1), .004, m="dark"); [cyl((e * 3.01, y * c, .22), (e * 3.01, y * c, 2.38), .025, 10, m="steel") for c in (.3, .8)]; [box((e * 3.0, y * c, z), (.06, .1, .06), .008, m="dark") for c in (.3, .8) for z in (.4, 1.3, 2.2)]; bar((e * 3.05, y * .3, 1.12), (e * 3.05, y * .52, 1.12), .014); [cyl((e * 2.99, y * 1.065, z), (e * 2.99, y * 1.065, z + .16), .022, 10, m="steel") for z in (.45, 1.25, 2.0)]
            k = (0 if e < 0 else 2) + j; face = dict(face=((e * 1.56, 0, .95), (.012, 2.0, 1.5)), slots=[((e * 1.95, -.7 + .7 * i, .165), (.72, .66, .7)) for i in range(3)], carry=400, long=1.4) if j == 0 else {}
            part("container", k, "hinge", (e * 2.99, y * 1.065, 0), 105 * (1 if e * y > 0 else -1), "화물 문", twin=k + 1 if j == 0 else k - 1, **face)

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; SIZE = int(a[1]) if len(a) > 1 else 4096; PRE = "preview" in a; TWO = "set2" in a; FN, KIT = ("ship_open2", "kit_open2") if TWO else ("ship_open", "kit_open"); os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 24
    for f in ((wall_plain, crate, container) if TWO else (locker, bunk, bench, galley, cart)): sk.OBJ = []; sk.tag("paint"); f()
    L = list(PIECES.values()); print("O 조각", len(L), "삼각형", sum(len(p.vertices) - 2 for o in L for p in o.data.polygons)); [setattr(o, "location", (i % 10 * 8.0, i // 10 * 6.0, 0)) for i, o in enumerate(L)]
    solid = lambda k: [dict(at=U(c), size=dict(x=s[0], y=s[2], z=s[1])) for c, s in SOLID[k]]
    if "json" in a:                                                                      # 모양은 그대로 두고 표만 다시 쓴다: -- <출력> 0 json
        f = f"{OUT}/{FN}.json"; old = json.load(open(f, encoding="utf-8")); old["furniture"] = [dict(name=k, parts=v, solid=solid(k)) for k, v in PARTS.items()]; json.dump(old, open(f, "w", encoding="utf-8"), ensure_ascii=False); print("O 표"); sys.exit(0)
    if not PRE:
        rest = []; s.render.bake.margin = 8
        for o in L:
            if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
            bad = [o.data.materials[p.material_index].name not in sk.PAL for p in o.data.polygons]
            if any(bad):
                sk.pick(o); s.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad)
                bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
            sk.pick(o); bpy.ops.object.material_slot_remove_unused()
        sk.pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0008); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
        for o in L:                                                                      # 컨테이너는 커서 무늬를 성기게 쓴다
            if o.data.name.startswith("container"): uv = o.data.uv_layers.active.data; q = np.empty(len(uv) * 2, np.float32); uv.foreach_get("uv", q); uv.foreach_set("uv", q * .45)
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.0008, rotate=True); bpy.ops.object.mode_set(mode="OBJECT")
        use = [sk.paint_shader(m) for m in {sl.material for o in L for sl in o.material_slots}]
        for kind in ("color", "orm", "normal"):
            im = bpy.data.images.new(f"{KIT}_{kind}", SIZE, SIZE); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
            for u, tx in use: u(kind); tx.image = im
            sk.pick(L); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=True); im.filepath_raw = f"{OUT}/{KIT}_{kind}.png"; im.file_format = "PNG"; im.save()
        g = bpy.data.materials.new(KIT)
        for o in L: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        for o, r in rest: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
        json.dump(dict(furniture=[dict(name=k, parts=v, solid=solid(k)) for k, v in PARTS.items()], meshes=[dict(name=o.data.name, mats=[o.data.materials[i].name.split(".")[0] for i in sorted({p.material_index for p in o.data.polygons})]) for o in L]), open(f"{OUT}/{FN}.json", "w", encoding="utf-8"), ensure_ascii=False)
        bpy.ops.object.select_all(action="DESELECT")
        for o in L: o.location = (0, 0, 0); o.name = "M_" + o.data.name; o.select_set(True)
        bpy.context.view_layer.objects.active = L[0]; bpy.ops.export_scene.fbx(filepath=f"{OUT}/{FN}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
        print("O 내보냄"); sys.exit(0)
    # ---------- 미리보기: 반쯤 연 모습 ----------
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF"); c = sk.PAL.get(m.name, ((255, 240, 215),))[0]
        if b: b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = .55
    from mathutils import Matrix
    for o in L:
        if o.name.endswith("s") and "_" in o.name: o.hide_render = True
    for i, n in enumerate(PARTS):
        B = Vector((i * 9.0, 60, 0)); PIECES[n].location = B
        for q in PARTS[n]:
            o = PIECES[q["mesh"]]; p = Vector((-q["pos"]["x"], -q["pos"]["z"], q["pos"]["y"])); r = math.radians(q["amount"]) if q["kind"] != "slide" else 0
            o.matrix_world = Matrix.Translation(B + p + (Vector((0, -q["amount"], 0)) if q["kind"] == "slide" else Vector())) @ (Matrix.Rotation(-r, 4, "Z") if q["kind"] == "hinge" else Matrix.Rotation(-r, 4, "X") if q["kind"] == "flip" else Matrix())
    s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True; s.world.node_tree.nodes["Background"].inputs[0].default_value = (.5, .53, .58, 1); s.world.node_tree.nodes["Background"].inputs[1].default_value = .7
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 2.5; sun.rotation_euler = (.7, .2, -.5); s.collection.objects.link(sun); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.lens = 32; s.render.resolution_x, s.render.resolution_y = 760, 620
    for i, n in enumerate(PARTS):
        d = {"locker": 4.2, "cart": 2.0, "wall_plain": 4.0, "crate": 2.6, "container": 6.5}.get(n, 3.3); t = Vector((i * 9.0 + (2 if n == "container" else 0), 59.8, {"locker": 1.6, "cart": .5, "wall_plain": 1.5, "crate": .5, "container": 1.2}.get(n, .95))); cam.location = t + Vector((1.6 if n == "container" else .45, -.7 if n == "container" else -1, .32)).normalized() * d; cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{OUT}/pre_{n}.png"; bpy.ops.render.render(write_still=True)
