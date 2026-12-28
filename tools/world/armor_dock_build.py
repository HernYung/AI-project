"""강화복 정비대(IDEA-0073, SYS-0014): 격납고 왼쪽 벽에 세우는 넓은 틀. 어깨 집게 둘, 머리 위 멍에, 광석을 넣는 서랍이 움직인다. 크레딧을 쓰지 않는다.
사용: blender -b --python tools/world/armor_dock_build.py -- <출력> [크기=2048] [preview]
결과: dock.fbx(M_<이름>), dock.json(재질 순서), kit_dock_{color,orm,normal}.png. 옮기기는 armor_to_unity.py.
좌표: 앞 = -Y, 원점 = 뒷벽 바닥 가운데. 강화복은 (0, -.80)에 선다. 자리는 ArmorSetup.cs와 같다."""
import bpy, sys, os, math, json
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ship_kit as sk
from ship_kit import box, cyl, plate, bolt, louver, hose, ring, hulk, ball
from ship_open import put, PIECES
from airlock_build import stripes
W, D, H, SX = .98, 1.42, 2.82, .90                                                          # 반폭, 깊이, 높이, 옆 기둥 자리

def dock():
    # 발판: 낮은 단. 두 발 자리에 미끄럼 막이
    box((0, -D / 2, .045), (W * 2, D, .09), .02, m="dark"); box((0, -D + .02, .05), (W * 2 - .1, .06, .06), .015, m="steel"); stripes(-W + .06, W - .06, .046, .06, -D - .012, 9, .008)
    for s in (-1, 1): box((s * .27, -.80, .095), (.36, .62, .02), .006, m="tread"); [box((s * .27 + e * .19, -.80, .105), (.02, .62, .05), .004, m="steel") for e in (-1, 1)]; box((s * .27, -.47, .15), (.34, .04, .12), .01, m="steel")
    [bolt(x, -y, .092, .02) for x in (-.9, .9) for y in (.2, .7, 1.2)]
    # 등 기둥: 전원과 점검 장비가 든 상자
    hulk(-.46, .46, -.30, 0, .09, 2.62, .07, "paint", .04, False); plate(-.36, .36, .28, .92, -.30, .025, .07, m="paint2"); louver(-.26, .26, .36, .82, -.33, 7); plate(-.36, .36, 1.02, 1.30, -.30, .02, .05, m="paint2")
    hulk(-.17, .17, -.41, -.29, 1.38, 1.92, .03, "dark", .02, False); [box((0, -.415, 1.46 + .1 * k), (.16, .012, .035), .003, m="steel") for k in range(5)]                 # 등 배터리와 맞닿는 접점
    for s in (-1, 1):
        cyl((s * .30, -.30, 1.42), (s * .30, -.30, 2.45), .035, 18, .005, m="steel"); [box((s * .30, -.30, z), (.10, .08, .06), .01, m="dark") for z in (1.46, 1.95, 2.40)]
        hose([(s * .40, -.28, .5), (s * .58, -.34, .75), (s * .70, -.24, 1.4), (s * .82, -.16, 1.9)], .024, "rubber"); hose([(s * .42, -.22, .4), (s * .62, -.28, .6), (s * .76, -.18, 1.2), (s * .84, -.12, 1.7)], .015, "copper")
        # 옆 기둥과 버팀대
        box((s * SX, -.17, H / 2), (.13, .22, H), .02, m="paint"); box((s * SX, -.295, H / 2 + .05), (.06, .035, H - .5), .006, m="steel"); [bolt(s * SX, -.315, z, .014) for z in (.45, .85, 1.85, 2.25)]
        cyl((s * SX, -.24, .62), (s * SX, -1.18, .12), .032, 16, m="steel"); cyl((s * SX, -.22, .66), (s * SX, -.62, .43), .046, 16, .006, m="dark"); box((s * SX, -1.2, .11), (.14, .2, .08), .015, m="dark"); box((s * SX, -.16, .2), (.2, .3, .24), .025, m="dark")
        # 어깨 집게가 도는 축
        [box((s * SX, -.33, z), (.15, .14, .05), .012, m="dark") for z in (1.40, 1.72)]
        box((s * SX, -.30, 2.52), (.05, .02, .24), .005, m="EmitWhite")
    # 위 들보와 등
    box((0, -.17, H - .10), (W * 2 - .1, .24, .20), .025, m="paint"); plate(-.7, .7, H - .17, H - .03, -.29, .015, .03, m="paint2"); [box((s * .30, -.62, H - .06), (.09, .82, .10), .015, m="dark") for s in (-1, 1)]; box((0, -1.02, H - .06), (.75, .07, .09), .015, m="dark"); box((0, -1.02, H - .112), (.56, .05, .015), .003, m="EmitWhite")
    cyl((0, -.80, H - .16), (0, -.80, H - .02), .06, 24, .008, m="dark"); box((0, -.80, H - .03), (.68, .16, .05), .01, m="paint2")                                          # 멍에를 다는 통
    # 광석 넣는 함: 오른쪽 옆 기둥 앞
    hulk(.76, 1.10, -.62, -.30, .72, 1.34, .04, "paint2", .02, False); box((.93, -.625, 1.22), (.24, .012, .12), .008, m="rubber"); box((.93, -.60, 1.10), (.30, .03, .02), .004, m="steel"); box((.93, -.60, .84), (.30, .03, .02), .004, m="steel"); cyl((.93, -.46, .1), (.93, -.46, .73), .045, 18, .006, m="dark"); hose([(.93, -.36, .74), (.8, -.34, .55), (.6, -.36, .5), (.44, -.27, .6)], .03, "rubber")
    put("dock")

def arm(s):
    """어깨 집게. 축 = (s*.90, -.33). 닫히면 강화복의 어깨 앞까지 감싼다."""
    a = s * SX; n = "R" if s > 0 else "L"; cyl((a, -.33, 1.44), (a, -.33, 1.68), .05, 24, .006, m="steel"); box((a, -.62, 1.56), (.075, .54, .13), .02, m="paint"); box((a, -.62, 1.56), (.095, .30, .05), .006, m="dark"); box((a - s * .10, -.90, 1.56), (.26, .075, .13), .02, m="paint")
    box((a - s * .20, -.86, 1.56), (.09, .05, .17), .015, m="rubber"); [bolt(a + e * .0, -.925, 1.56, .016) for e in (0,)]; cyl((a - s * .045, -.40, 1.56), (a - s * .045, -.74, 1.56), .018, 14, m="steel"); box((a + s * .0, -.945, 1.56), (.05, .02, .07), .004, m="orange"); put("arm" + n, (a, -.33, 1.56))

def yoke():
    """머리 위에서 내려와 목 둘레 고리를 잡는 멍에. 원점 = 통 아래 가운데."""
    z = H - .16; cyl((0, -.80, z - .22), (0, -.80, z + .10), .035, 20, .004, m="steel"); box((0, -.80, z - .24), (.52, .10, .07), .015, m="paint")
    for s in (-1, 1): box((s * .25, -.80, z - .34), (.05, .09, .24), .012, m="dark"); box((s * .235, -.80, z - .46), (.045, .13, .05), .01, m="rubber"); cyl((s * .13, -.80, z - .205), (s * .13, -.80, z - .05), .012, 10, m="copper")
    put("yoke", (0, -.80, z))

def drawer():
    """사이오닉 광석을 얹는 서랍. 앞(-Y)으로 .30 나온다. 원점 = 함 앞면 가운데."""
    c = (.93, -.62, .97); box((.93, -.63, .97), (.27, .03, .22), .01, m="paint"); box((.93, -.47, .875), (.23, .30, .02), .004, m="dark"); [box((.93 + e * .11, -.47, .905), (.012, .30, .06), .003, m="steel") for e in (-1, 1)]
    cyl((.93, -.47, .885), (.93, -.47, .93), .085, 28, .006, m="steel"); ring((.93, -.47, .935), (0, 0, 1), .075, .008, 28, "copper"); [box((.93 + .07 * math.cos(t), -.47 + .07 * math.sin(t), .96), (.014, .014, .07), .003, m="dark") for t in (.5, 2.6, 4.7)]
    [cyl((.93 + e * .07, -.64, .99), (.93 + e * .07, -.685, .99), .009, 10, m="steel") for e in (-1, 1)]; cyl((.86, -.685, .99), (1.0, -.685, .99), .011, 12, m="steel"); put("drawer", c)

def lights():
    """깨어나면 켜지는 줄등. 청백색."""
    for s in (-1, 1): box((s * .245, -.335, 1.66), (.022, .012, .46), .003, m="EmitCyan")
    [box((-.24 + .12 * k, -.325, 1.16), (.07, .012, .035), .003, m="EmitCyan") for k in range(5)]; box((.93, -.634, 1.22), (.19, .008, .03), .002, m="EmitCyan"); put("lights")

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]; OUT = a[0]; SIZE = int(a[1]) if len(a) > 1 and a[1].isdigit() else 2048; PRE = "preview" in a; os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 24
    sk.OBJ = []; sk.tag("paint"); dock(); arm(-1); arm(1); yoke(); drawer(); lights()
    L = list(PIECES.values()); at = {"armL": (-SX, -.33, 1.56), "armR": (SX, -.33, 1.56), "yoke": (0, -.80, H - .16), "drawer": (.93, -.62, .97)}; print("A 조각", {o.data.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in L})
    if PRE:
        for m in bpy.data.materials:
            m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF"); c = sk.PAL.get(m.name, (sk.EMIT.get(m.name, ((255, 240, 215),))[0],))[0]
            if b: b.inputs["Base Color"].default_value = (*sk.lin(c), 1); b.inputs["Roughness"].default_value = .55; e = m.name in sk.EMIT; b.inputs["Emission Color"].default_value = (*sk.lin(c), 1); b.inputs["Emission Strength"].default_value = 3 if e else 0
        for o in L: o.location = at.get(o.data.name, (0, 0, 0))
        if len(a) > 2 and a[-1].endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=a[-1]); [setattr(o, "hide_render", True) for o in bpy.data.objects if "LOD1" in o.name or "LOD2" in o.name]; r = next(o for o in bpy.data.objects if o.type == "ARMATURE"); r.location = (0, -.80, .10); r.rotation_euler.z += 0
            for sd, q in (("L", 1), ("R", -1)): b = r.pose.bones["UpperArm_" + sd]; m = b.matrix.copy(); from mathutils import Matrix; p = m.translation.copy(); R = Matrix.Rotation(math.radians(q * 42), 4, "Z" if abs((r.matrix_world.to_3x3() @ Vector((0, 0, 1))).y) > .5 else "Y"); b.matrix = Matrix.Translation(p) @ R @ Matrix.Translation(-p) @ m
        s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True; s.world.node_tree.nodes["Background"].inputs[0].default_value = (.5, .53, .58, 1); sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 2.5; sun.rotation_euler = (.7, .2, -.5); s.collection.objects.link(sun); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; s.render.resolution_x, s.render.resolution_y = 760, 860
        for n, p, look, lens in (("front", (1.6, -5.2, 1.9), (0, -.4, 1.38), 42), ("side", (4.6, -2.6, 2.1), (0, -.5, 1.38), 42)): cam.location = p; cam.data.lens = lens; cam.rotation_euler = (Vector(look) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); s.render.filepath = f"{OUT}/pre_{n}.png"; bpy.ops.render.render(write_still=True)
        sys.exit(0)
    [setattr(o, "location", (i * 6.0, 0, 0)) for i, o in enumerate(L)]; rest = []; s.render.bake.margin = 8
    for o in L:
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
        bad = [o.data.materials[p.material_index].name not in sk.PAL for p in o.data.polygons]
        if all(bad): rest.append((o, None)); continue
        if any(bad):
            sk.pick(o); s.tool_settings.mesh_select_mode = (False, False, True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); o.data.polygons.foreach_set("select", bad)
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); r = [x for x in bpy.context.selected_objects if x != o][0]; r.hide_render = True; sk.pick(r); bpy.ops.object.material_slot_remove_unused(); rest.append((o, r))
        sk.pick(o); bpy.ops.object.material_slot_remove_unused()
    T = [o for o in L if not any(o is q and r is None for q, r in rest)]; sk.pick(T); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.001); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.001, rotate=True); bpy.ops.object.mode_set(mode="OBJECT")
    use = [sk.paint_shader(m) for m in {sl.material for o in T for sl in o.material_slots}]
    for kind in ("color", "orm", "normal"):
        im = bpy.data.images.new(f"kit_dock_{kind}", SIZE, SIZE); im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
        for u, tx in use: u(kind); tx.image = im
        sk.pick(T); bpy.ops.object.bake(type="NORMAL" if kind == "normal" else "EMIT", use_clear=True); im.filepath_raw = f"{OUT}/kit_dock_{kind}.png"; im.file_format = "PNG"; im.save()
    g = bpy.data.materials.new("kit_dock")
    for o in T: o.data.materials.clear(); o.data.materials.append(g); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    for o, r in rest:
        if r is not None: r.hide_render = False; sk.pick([o, r]); bpy.ops.object.join()
    json.dump(dict(meshes=[dict(name=o.data.name, mats=[o.data.materials[i].name.split(".")[0] for i in sorted({p.material_index for p in o.data.polygons})]) for o in L]), open(f"{OUT}/dock.json", "w", encoding="utf-8"), ensure_ascii=False)
    bpy.ops.object.select_all(action="DESELECT")
    for o in L: o.location = (0, 0, 0); o.name = "M_" + o.data.name; o.select_set(True)
    bpy.context.view_layer.objects.active = L[0]; bpy.ops.export_scene.fbx(filepath=f"{OUT}/dock.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP"); print("A 내보냄")
