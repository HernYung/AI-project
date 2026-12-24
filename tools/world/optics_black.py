"""반사 조준기와 2배 조준경의 안쪽 벽을 빛을 먹는 검은 무광(재질 SightBlack)으로 바꾸고 얕은 고리 홈을 넣는다. 다시 굽지 않는다.
blender -b --python optics_black.py -- mods_optics.blend 나갈.fbx [미리보기.jpg]   mods_build.py로 mods_optics를 다시 구우면 이것도 다시 돌린다. 좌표 단위는 mods_build.py와 같다(1 = 10cm)."""
import bpy, bmesh, sys, os, math, numpy as np
from mathutils import Vector
src, dst = sys.argv[sys.argv.index("--") + 1:][:2]; prev = (sys.argv[sys.argv.index("--") + 1:] + [""])[2] if len(sys.argv[sys.argv.index("--") + 1:]) > 2 else ""
bpy.ops.wm.open_mainfile(filepath=src); U = .1
black = bpy.data.materials.get("SightBlack") or bpy.data.materials.new("SightBlack"); black.use_nodes = True; b = black.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.006, .006, .007, 1); b.inputs["Roughness"].default_value = .95; b.inputs["Specular IOR Level"].default_value = .1
oct_ = lambda a, z0, z1, c: [(-a + c, z0), (a - c, z0), (a, z0 + c), (a, z1 - c), (a - c, z1), (-a + c, z1), (-a, z1 - c), (-a, z0 + c)]
# 구멍의 단면 표: (x, 반너비, 아래, 위, 모따기), 고리 홈의 (처음, 끝, 간격, 깊이)
Z2 = .47; HOLES = dict(Mod_Scope2=([(-.64, .14, Z2 - .13, Z2 + .13, .04), (-.05, .14, Z2 - .13, Z2 + .13, .04), (.35, .225, Z2 - .23, Z2 + .23, .06), (.66, .225, Z2 - .23, Z2 + .23, .06)], (-.585, .30, .034, .0075), True), Mod_Reflex_Hood=([(-.04, .125, .185, .52, .045), (.22, .125, .185, .52, .045)], (.004, .178, .029, .0060), False))
LEFT = dict(Mod_Scope2=-.70, Mod_Reflex_Hood=-.05); OFF = {}
def sec(T, x):
    X = [t[0] for t in T]; return [float(np.interp(x, X, [t[i] for t in T])) for i in (1, 2, 3, 4)]
def gap(y, z, a, z0, z1, c):
    """팔각 구멍 벽까지: 안이 +"""
    m = (z0 + z1) / 2; h = (z1 - z0) / 2; dy, dz = a - abs(y), h - abs(z - m); return min(dy, dz, (dy + dz - c) / math.sqrt(2))
for name, (T, (r0, r1, step, deep), eye) in HOLES.items():
    o = bpy.data.objects[name]; me = o.data; M = o.matrix_world.copy(); X0 = round(min((M @ v.co).x for v in me.vertices) / U - LEFT[name], 2); M = __import__("mathutils").Matrix.Translation((-X0 * U, 0, 0)) @ M; I = M.inverted()      # 물건들은 X로 한 줄로 늘어놓여 있다: 제 원점으로 당겨서 본다
    me.materials.append(black); k = len(me.materials) - 1; bm = bmesh.new(); bm.from_mesh(me); n = 0; q3 = M.to_3x3()
    for f in bm.faces:
        if not me.materials[f.material_index].name.startswith("mods_optics") and me.materials[f.material_index].name.startswith(("Emit", "Glass", "Screen")): continue
        c = M @ f.calc_center_median() / U; w = (q3 @ f.normal).normalized(); s = sec(T, c.x); ax = Vector((0, c.y, c.z - (s[1] + s[2]) / 2)); ok = T[0][0] - .02 <= c.x <= T[-1][0] + .02 and abs(gap(c.y, c.z, *s)) < .016 and ax.length > .01 and w.dot(ax.normalized()) < -.15
        if eye and not ok and -.72 < c.x < -.58: ok = math.hypot(c.y, c.z - Z2) < .165 and (w.dot(ax.normalized()) < -.15 or w.x < -.5 and math.hypot(c.y, c.z - Z2) < .152)      # 눈가리개 고무의 안쪽
        if ok: f.material_index = k; n += 1
    uv = bm.loops.layers.uv.active; rings = 0
    for x in np.arange(r0, r1, step):                                                          # 톱니 고리: 눈 쪽이 비스듬하고 앞쪽이 가파르다
        rows = []
        for dx, d in ((0, -.002), (step * .42, deep), (step * .60, deep), (step * .62, -.002)): a, z0, z1, c = sec(T, x + dx); rows.append([bm.verts.new(I @ (Vector((x + dx, y, z)) * U)) for y, z in oct_(a - d, z0 + d, z1 - d, c)])
        for A_, B_ in zip(rows[:-1], rows[1:]):
            for j in range(8):
                f = bm.faces.new((A_[j], A_[(j + 1) % 8], B_[(j + 1) % 8], B_[j])); f.normal_update(); cc = M @ f.calc_center_median() / U; f.material_index = k; f.smooth = False
                if (q3 @ f.normal).dot(Vector((0, cc.y, cc.z - (z0 + z1) / 2))) > 0: f.normal_flip()
                if uv: [setattr(l[uv], "uv", (.001, .001)) for l in f.loops]
        rings += 1
    bm.to_mesh(me); bm.free(); me.update(); OFF[name] = X0; print("G", name, "자리", X0, "검게 바꾼 면", n, "고리", rings, "면", len(me.polygons))
for q in bpy.data.objects: q.hide_set(False); q.select_set(q.type in ("MESH", "EMPTY"))
bpy.ops.export_scene.fbx(filepath=dst, use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); print("G 저장", os.path.getsize(dst), [q.type for q in bpy.data.objects].count("MESH"))
if prev:
    S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.samples = 24; S.render.resolution_x, S.render.resolution_y = 700, 700; wd = S.world or bpy.data.worlds.new("w"); S.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.7, .72, .75, 1); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(cam); S.camera = cam; cam.data.clip_start = .005; cam.data.angle = math.radians(40)
    for i, (nm, at) in enumerate((("Mod_Scope2", (-1.35, .02, Z2 + .01)), ("Mod_Reflex", (-.85, .02, .37)))):
        for q in bpy.data.objects:
            if q.type == "MESH": q.hide_render = not q.name.startswith(nm)
        cam.location = (Vector(at) + Vector((OFF.get(nm, 0), 0, 0))) * U; cam.rotation_euler = Vector((1, 0, 0)).to_track_quat("-Z", "Y").to_euler(); S.render.filepath = prev.replace(".jpg", f"_{i}.jpg"); S.render.image_settings.file_format = "JPEG"; bpy.ops.render.render(write_still=True)
    print("G 그림")
