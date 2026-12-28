"""배의 감압실 부품(IDEA-0069): 격납고를 가로지르는 겹 격벽 문, 통로 문, 조작반(바늘과 등), 경고등, 공기 구멍, 우주복 걸이. 크레딧을 쓰지 않는다.
사용: blender -b --python tools/world/airlock_build.py -- <출력> [크기=4096] [preview]
결과: airlock.fbx(M_<이름>), airlock.json(재질 순서), kit_lock_{color,orm,normal}.png. 옮기기는 airlock_to_unity.py.
좌표: 앞 = -Y, 원점 = 바닥 가운데. 격벽은 격납고 바닥(z 5.6)에 놓는 크기다. 치수는 LockSetup.cs와 같다."""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ship_kit as sk
from ship_kit import box, cyl, bar, plate, bolt, louver, handle, hose, ring, poly, cham, rivets, row, hulk, ball
from ship_open import put, PIECES
HALF, OPEN, TOP = 3.7, 5.75, 7.62                                                          # 큰 문 반폭, 높이, 격납고 천장
CAT = (3.98, 5.20, 3.62, 5.72)                                                              # 위 통로 문: x0, x1, z0, z1
LEAF, STEP, CLEAF, CSTEP = 1.55, 1.40, 1.12, .98                                            # 문짝 높이와 펼친 간격
def both(f):
    """앞면을 만들고 180도 돌린 짝을 뒷면에 붙인다."""
    n = len(sk.OBJ); f(); R = Matrix.Rotation(math.pi, 4, "Z")
    for o in sk.OBJ[n:]: c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c); c.data.transform(R); sk.OBJ.append(c)
def stripes(x0, x1, z, h, y, n=None, d=.012):
    """빗금 띠: 어두운 바탕에 주황 조각."""
    box(((x0 + x1) / 2, y, z), (x1 - x0, d, h), .002, m="dark"); n = n or max(1, round((x1 - x0) / (h * 1.9))); w = (x1 - x0) / n
    for i in range(n): a = x0 + w * i; k = h * .5; poly([(a + w * .08, z - h / 2 + .006), (a + w * .5, z - h / 2 + .006), (a + w * .5 + min(k, w * .42), z + h / 2 - .006), (a + w * .08 + min(k, w * .42), z + h / 2 - .006)], y - d / 2, y - d / 2 - .005, 0, "hazard")

def frame():
    x0, x1, z0, z1 = CAT
    # 뼈대: 두 면 사이는 문짝이 오르내리게 비운다
    for s in (-1, 1):
        box((s * (HALF + .14), 0, OPEN / 2), (.28, .64, OPEN), .03, m="dark"); box((s * (x0 + 5.52) / 2, 0, z0 / 2), (5.52 - x0 + .02, .34, z0), .02, m="paint"); box((s * 5.36, 0, (z0 + z1) / 2 + .1), (.32, .5, z1 - z0 + .3), .02, m="dark")
        box((s * (HALF + .06), 0, OPEN / 2), (.13, .46, OPEN - .02), .004, m="rubber"); box((s * (x0 + x1) / 2, 0, z0 - .02), (x1 - x0 + .1, .62, .07), .01, m="tread")
    [box((0, y, (OPEN + TOP) / 2), (11.04, .05, TOP - OPEN), .006, m="dark") for y in (-.255, .255)]; box((0, 0, TOP - .03), (11.04, .5, .06), 0, m="dark")
    [box((0, y, OPEN + .04), (HALF * 2 + .56, .11, .12), .02, m="steel") for y in (-.27, .27)]; box((0, 0, .008), (HALF * 2, .62, .016), .003, m="steel")
    def face():
        for s in (-1, 1):
            c = s * (HALF + .14); stripes(c - .1, c + .1, 1.0, 1.5, -.335, 1); [bolt(c + d, -.32, z, .03) for d in (-.09, .09) for z in (.12, 1.9, 2.5, 3.3, 4.1, 4.9, 5.6)]; plate(c - .11, c + .11, 2.0, 5.5, -.32, .02, .04, False, m="paint2"); cyl((c, -.37, 2.2), (c, -.37, 5.3), .035, 16, m="steel"); [box((c, -.35, z), (.12, .07, .08), .01, m="dark") for z in (2.3, 3.2, 4.2, 5.2)]
            a, b = sorted((s * 4.02, s * 5.48)); plate(a, b, .16, 1.2, -.17, .035, .08, m="paint2"); plate(a, b, 1.3, 2.55, -.17, .035, .08, m="paint2"); plate(a, b, 2.65, 3.45, -.17, .03, .06, m="paint"); louver((a + b) / 2 - .35, (a + b) / 2 + .35, 2.8, 3.3, -.215, 7); box(((a + b) / 2, -.2, 1.25), (b - a, .08, .07), .012, m="dark")
            [hose([(x, -.23, 3.5), (x, -.24, 2.2), (x + .03 * s, -.235, .2)], .022, k) for x, k in ((s * 5.3, "copper"), (s * 5.22, "rubber"))]
            j = s * (x0 + x1) / 2; [box((j + e * ((x1 - x0) / 2 + .02), -.27, (z0 + z1) / 2), (.07, .1, z1 - z0), .012, m="hazard") for e in (-1, 1)]
        # 위 상자: 판, 리브, 등, 감는 통
        for i in range(8): c = -4.76 + 1.36 * i; plate(c - .6, c + .6, 6.02, 7.0, -.28, .03, .09, m="paint" if i % 2 else "paint2"); box((c + .68, -.31, 6.66), (.1, .1, 1.72), .02, m="dark"); [bolt(c + .68, -.36, z, .024) for z in (6.0, 6.6, 7.3)]
        [louver(c - .5, c + .5, 7.1, 7.5, -.285, 5) for c in (-4.76, -2.04, .68, 3.4)]; [plate(c - .55, c + .55, 7.1, 7.5, -.28, .025, .05, m="paint2") for c in (-3.4, -.68, 2.04, 4.76)]
        stripes(-HALF, HALF, 5.86, .13, -.335, 22); [box((x, -.33, 5.99), (1.1, .05, .035), .004, m="EmitWhite") for x in (-2.4, 0, 2.4)]
        cyl((-5.4, -.36, 7.05), (5.4, -.36, 7.05), .03, 14, m="steel"); cyl((-5.4, -.35, 6.97), (5.4, -.35, 6.97), .018, 12, m="copper")
    both(face); put("frame")

def leaf(k):
    """큰 문짝 한 장. k = 0이 맨 아래. 원점 = 문짝 아래 가운데."""
    X = HALF + .1; win = k == 1; W = [(-2.3, -1.3), (-.5, .5), (1.3, 2.3)]
    if win: # 창이 뚫린 판
        z0, z1 = .16, .62; box((0, 0, z0 / 2), (X * 2, .05, z0), 0, m="dark"); box((0, 0, (z1 + LEAF) / 2), (X * 2, .05, LEAF - z1), 0, m="dark"); e = [-X] + [v for w in W for v in w] + [X]; [box(((e[i] + e[i + 1]) / 2, 0, (z0 + z1) / 2), (e[i + 1] - e[i], .05, z1 - z0), 0, m="dark") for i in range(0, len(e), 2)]; [box(((a + b) / 2, 0, (z0 + z1) / 2), (b - a, .012, z1 - z0), 0, m="Glass") for a, b in W]
    else: box((0, 0, LEAF / 2), (X * 2, .05, LEAF), .004, m="dark")
    for z in (.035, LEAF - .035): box((0, 0, z), (X * 2, .088, .07), .012, m="steel")
    if k == 0: box((0, 0, .0), (X * 2 - .1, .07, .05), .015, m="rubber")
    def face():
        n = 6; w = X * 2 / n
        for i in range(n):
            a, b = -X + w * i + .07, -X + w * (i + 1) - .07
            if win: plate(a, b, .74, 1.42, -.024, .012, .07, m="paint2" if i % 2 else "paint")
            elif k == 0: plate(a, b, .46, 1.42, -.024, .012, .09, m="paint2" if i % 2 else "paint")
            else: plate(a, b, .13, .74, -.024, .012, .07, m="paint"); plate(a, b, .82, 1.42, -.024, .012, .07, m="paint2")
        [box((-X + w * i, -.032, LEAF / 2), (.075, .024, LEAF - .14), .006, m="steel") for i in range(1, n)]
        if win: [box(((a + b) / 2, -.034, z), (b - a + .1, .022, .05), .006, m="steel") for a, b in W for z in (.14, .64)]; [box((x, -.034, .39), (.05, .022, .5), .006, m="steel") for w_ in W for x in w_]
        if k == 0: stripes(-X + .15, X - .15, .25, .26, -.034, 18, .01)
    both(face); put(f"leaf{k}")
def cleaf(k):
    w = CAT[1] - CAT[0] + .1; box((0, 0, CLEAF / 2), (w, .05, CLEAF), .004, m="dark"); [box((0, 0, z), (w, .085, .06), .01, m="steel") for z in (.03, CLEAF - .03)]
    def face():
        if k: plate(-w / 2 + .08, w / 2 - .08, .12, CLEAF - .12, -.024, .012, .1, m="paint2"); box((0, -.045, .55), (.5, .012, .28), .01, m="rubber"); box((0, -.052, .55), (.42, .01, .2), .004, m="Glass")
        else: plate(-w / 2 + .08, w / 2 - .08, .3, CLEAF - .1, -.024, .012, .1, m="paint"); stripes(-w / 2 + .08, w / 2 - .08, .17, .16, -.034, 5, .01)
    both(face); put(f"cleaf{k}")

def panel():
    """벽 조작반. 원점 = 벽면 가운데. 바늘 축 = (0, -.115, .13)."""
    hulk(-.24, .24, -.09, 0, -.36, .36, .05, "paint", .02, False); plate(-.21, .21, -.33, .33, -.075, .012, .03, m="paint2")
    c = (0, .13); cyl((0, -.085, .13), (0, -.108, .13), .152, 40, .006, m="dark"); cyl((0, -.107, .13), (0, -.111, .13), .135, 40, 0, m="pillow"); ring((0, -.112, .13), (0, 1, 0), .146, .011, 40, "steel")
    for i in range(21): a = math.radians(225 - 270 * i / 20); L = .028 if i % 5 == 0 else .014; box((math.cos(a) * (.122 - L / 2), -.1125, .13 + math.sin(a) * (.122 - L / 2)), (L, .003, .005), 0, (0, -a, 0), m="rubber")
    for i in range(5): a = math.radians(225 - 270 * i / 20); box((math.cos(a) * .088, -.1125, .13 + math.sin(a) * .088), (.018, .003, .02), 0, (0, -a, 0), m="orange")
    [ring((x, -.098, -.09), (0, 1, 0), .03, .007, 20, "steel") for x in (-.12, 0, .12)]; box((0, -.1, -.235), (.2, .03, .13), .012, m="dark"); box((0, -.125, -.235), (.15, .04, .09), .014, m="orange"); [cyl((s * .125, -.09, -.3), (s * .125, -.14, -.3), .01, 10, m="steel") for s in (-1, 1)]; cyl((-.125, -.14, -.3), (.125, -.14, -.3), .011, 12, m="steel")
    [hose([(x, -.04, -.35), (x, -.05, -.55), (x * 1.6, -.01, -.8)], .014, k) for x, k in ((-.1, "rubber"), (.02, "copper"), (.12, "rubber"))]; put("panel")
    cyl((0, .0, 0), (0, -.012, 0), .016, 20, .003, m="dark"); box((0, -.006, .045), (.009, .005, .12), 0, m="orange"); box((0, -.006, -.025), (.014, .005, .03), 0, m="orange"); put("needle")
    ball((0, 0, 0), .025, (1, .55, 1), m="EmitGreen"); put("lamp")
def beacon():
    """도는 경고등. 원점 = 붙는 면 가운데, 위로 솟는다."""
    cyl((0, 0, 0), (0, 0, .05), .1, 28, .01, m="dark"); cyl((0, 0, .05), (0, 0, .07), .075, 24, m="steel"); [cyl((.082 * math.cos(t), .082 * math.sin(t), .04), (.082 * math.cos(t), .082 * math.sin(t), .2), .005, 8, m="steel") for t in np.arange(6) * math.pi / 3]; ring((0, 0, .2), (0, 0, 1), .082, .006, 24, "steel"); ring((0, 0, .13), (0, 0, 1), .082, .005, 24, "steel"); put("beacon")
    cyl((0, 0, .07), (0, 0, .175), .032, 18, .004, m="EmitAmber"); poly([(-.05, .075), (.05, .075), (.05, .17), (-.05, .17)], .036, .044, .002, "steel"); put("beacon_core")
def vent():
    """벽 아래 공기 구멍: 큰 관에서 나온 노즐 셋. 원점 = 벽면 바닥."""
    hulk(-.45, .45, -.2, 0, 0, .5, .07, "paint", .05, False); louver(-.36, .36, .1, .42, -.19, 6); cyl((-.45, -.1, .6), (.45, -.1, .6), .055, 20, .004, m="steel"); [ring((x, -.1, .6), (1, 0, 0), .06, .012, 20, "dark") for x in (-.4, 0, .4)]
    for x in (-.25, 0, .25): cyl((x, -.1, .6), (x, -.2, .64), .028, 14, m="copper"); cyl((x, -.2, .64), (x, -.27, .665), .024, 14, 0, .04, m="dark")
    [cyl((s * .4, -.1, .5), (s * .4, -.1, .6), .04, 14, m="steel") for s in (-1, 1)]; put("vent")

def bay():
    """우주복 걸이 한 칸: 폭 .72, 깊이 .62, 높이 2.3. 원점 = 뒷벽 바닥 가운데. 옷은 (0, -.33)에 선다."""
    w, d, h = .36, .60, 2.3
    box((0, -.025, h / 2), (w * 2, .05, h), .004, m="dark"); plate(-w + .05, w - .05, .2, 1.0, -.05, .012, .06, m="paint2"); plate(-w + .05, w - .05, 1.08, 1.98, -.05, .012, .06, m="paint")
    for s in (-1, 1):
        poly([(0, 0), (0, 0), (0, 0)], 0, .001, 0) if False else None; box((s * (w - .015), -.17, h / 2), (.03, .3, h), .008, m="paint"); box((s * (w - .02), -.33, h / 2), (.045, .05, h), .012, m="dark"); box((s * (w - .02), -.46, .06), (.05, .28, .12), .012, m="dark"); box((s * (w - .02), -.45, h - .06), (.05, .27, .12), .012, m="dark")
        [bolt(s * (w - .02), -.355, z, .012) for z in (.4, 1.0, 1.6, 2.05)]; cyl((s * .2, -.05, 1.56), (s * .2, -.12, 1.56), .02, 12, m="steel"); box((s * .2, -.13, 1.56), (.06, .03, .09), .01, m="rubber")   # 어깨 받침
        box((s * .115, -.33, .115), (.16, .36, .02), .006, m="tread"); [box((s * .115 + e * .085, -.33, .14), (.012, .34, .05), .003, m="steel") for e in (-1, 1)]; box((s * .115, -.16, .16), (.17, .02, .09), .006, m="steel")  # 발 놓는 틀
    box((0, -.3, .05), (w * 2, d, .1), .02, m="dark"); stripes(-w + .06, w - .06, .05, .06, -.602, 5, .008); box((0, -.3, h - .04), (w * 2, d, .1), .02, m="dark"); box((0, -.42, h - .095), (.5, .12, .02), .004, m="EmitWhite")
    box((0, -.09, 2.08), (.34, .07, .1), .014, m="orange"); hose([(-.27, -.06, 2.05), (-.29, -.2, 1.9), (-.29, -.16, 1.4), (-.27, -.07, 1.2)], .017, "rubber"); cyl((-.27, -.05, 1.2), (-.27, -.1, 1.2), .03, 14, .004, m="steel"); hose([(.27, -.06, 2.05), (.3, -.18, 1.8), (.28, -.1, 1.35)], .012, "copper")
    box((.245, -.075, 1.18), (.12, .05, .2), .01, m="dark"); [box((.245, -.102, 1.24 - k * .035), (.08, .006, .016), 0, m="EmitCyan") for k in range(3)]; put("bay")

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; SIZE = int(a[1]) if len(a) > 1 and a[1].isdigit() else 4096; PRE = "preview" in a; os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 24
    sk.OBJ = []; sk.tag("paint"); frame(); [leaf(k) for k in range(4)]; [cleaf(k) for k in range(2)]; panel(); beacon(); vent(); bay()
    L = list(PIECES.values()); print("A 조각", {o.data.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in L}); [setattr(o, "location", (i % 5 * 14.0, i // 5 * 12.0, 0)) for i, o in enumerate(L)]
    if not PRE:
        rest = []; s.render.bake.margin = 8
        for o in L:
            if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
            bad = [o.data.materials[p.material_index].name not in sk.PAL for p in o.data.polygons]
            if all(bad): rest.append((o, None)); continue
            if any(bad):
                sk.pick(o); s.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad)
                bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
            sk.pick(o); bpy.ops.object.material_slot_remove_unused()
        T = [o for o in L if not any(o is q and r is None for q, r in rest)]; small = ("panel", "needle", "beacon", "bay", "vent")
        sk.pick(T); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0008); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT")
        for o in T:                                                                      # 큰 격벽은 무늬를 성기게, 눈앞에서 보는 조작반은 촘촘하게
            k = .42 if o.data.name == "frame" else .62 if o.data.name.startswith("leaf") else 1.7 if o.data.name in ("panel", "needle") else 1; uv = o.data.uv_layers.active.data; q = np.empty(len(uv) * 2, np.float32); uv.foreach_get("uv", q); uv.foreach_set("uv", q * k)
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(margin=.0008, rotate=True); bpy.ops.object.mode_set(mode="OBJECT")
        use = [sk.paint_shader(m) for m in {sl.material for o in T for sl in o.material_slots}]
        for kind in ("color", "orm", "normal"):
            im = bpy.data.images.new(f"kit_lock_{kind}", SIZE, SIZE); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
            for u, tx in use: u(kind); tx.image = im
            sk.pick(T); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=True); im.filepath_raw = f"{OUT}/kit_lock_{kind}.png"; im.file_format = "PNG"; im.save()
        g = bpy.data.materials.new("kit_lock")
        for o in T: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
        for o, r in rest:
            if r is not None: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
        json.dump(dict(meshes=[dict(name=o.data.name, mats=[o.data.materials[i].name.split(".")[0] for i in sorted({p.material_index for p in o.data.polygons})]) for o in L]), open(f"{OUT}/airlock.json", "w", encoding="utf-8"), ensure_ascii=False)
        bpy.ops.object.select_all(action="DESELECT")
        for o in L: o.location = (0, 0, 0); o.name = "M_" + o.data.name; o.select_set(True)
        bpy.context.view_layer.objects.active = L[0]; bpy.ops.export_scene.fbx(filepath=f"{OUT}/airlock.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP"); print("A 내보냄"); sys.exit(0)
    for m in bpy.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF"); c = sk.PAL.get(m.name, (sk.EMIT.get(m.name, ((255, 240, 215),))[0],))[0]
        if b: b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = .55
    P = PIECES; [setattr(o, "location", (0, -300, 0)) for o in L]; P["frame"].location = (0, 0, 0); p = .45; y0 = 5.92 * (1 - p)
    for k in range(4): P[f"leaf{k}"].location = (0, -.165 + .11 * k, min(5.92, y0 + STEP * k))
    P["cleaf0"].location = (4.59, -.05, 4.6); P["cleaf1"].location = (4.59, .05, 5.58); P["bay"].location = (-8, 0, 0); P["panel"].location = (-9.5, 0, 1.3); P["needle"].location = (-9.5, -.115, 1.43); P["vent"].location = (-11, 0, 0); P["beacon"].location = (-10.3, -.2, .8); P["beacon_core"].location = (-10.3, -.2, .8); P["lamp"].location = (-9.5, -.1, 1.21)
    s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True; s.world.node_tree.nodes["Background"].inputs[0].default_value = (.5, .53, .58, 1); sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 2.5; sun.rotation_euler = (.7, .2, -.5); s.collection.objects.link(sun); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; s.render.resolution_x, s.render.resolution_y = 1100, 760
    for n, at, look, lens in (("gate", (-3, -13, 2), (0, 0, 3.7), 30), ("small", (-9.4, -4.2, 1.5), (-9.4, 0, 1.15), 32), ("panel", (-9.3, -1.3, 1.4), (-9.5, 0, 1.3), 45), ("side", (3.0, -4.5, 5.2), (4.6, 0, 4.4), 28)):
        cam.location = at; cam.data.lens = lens; cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{OUT}/pre_{n}.png"; bpy.ops.render.render(write_still=True)
