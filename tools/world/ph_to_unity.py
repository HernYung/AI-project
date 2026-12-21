"""Poly Haven(CC0) 단일 물체 → Unity용 FBX(LOD0~2) + 색·노멀 PNG.
사용: blender -b --python ph_to_unity.py -- 이름.blend 출력폴더 새이름 삼각형0 삼각형1 삼각형2 [높이m]"""
import bpy, sys, os, glob
import numpy as np
from mathutils import Matrix
a = sys.argv[sys.argv.index("--") + 1:]; src, out, name = os.path.abspath(a[0]), os.path.abspath(a[1]), a[2]; tri = [int(x) for x in a[3:6]]; H = float(a[6]) if len(a) > 6 else None
os.makedirs(out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=src); scn = bpy.context.scene
al = [o for o in bpy.data.objects if o.type == "MESH"]; ms = [o for o in al if "LOD0" in o.name] or [o for o in al if "LOD" not in o.name] or al[:1]
for o in ms:
    if o.name not in scn.collection.objects: scn.collection.objects.link(o)                                   # 꺼진 컬렉션에 있어도 쓸 수 있게
for o in ms: o.hide_set(False); o.hide_viewport = False; o.data = o.data.copy(); o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix.Identity(4)
bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in ms]; bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
o = bpy.context.object; o.modifiers.clear(); v = np.array([x.co for x in o.data.vertices]); lo, hi = v.min(0), v.max(0); s = H / (hi[2] - lo[2]) if H else 1; b = v[v[:, 2] < lo[2] + .06 * (hi[2] - lo[2])].mean(0)
o.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation((-b[0], -b[1], -lo[2]))); n = sum(len(p.vertices) - 2 for p in o.data.polygons); L = []
for i in range(3):
    c = o.copy(); c.data = o.data.copy(); c.name = c.data.name = f"{name}_LOD{i}"; scn.collection.objects.link(c); bpy.ops.object.select_all(action="DESELECT"); c.select_set(True); bpy.context.view_layer.objects.active = c
    if tri[i] < n: m = c.modifiers.new("d", "DECIMATE"); m.ratio = tri[i] / n; bpy.ops.object.modifier_apply(modifier="d")
    L.append(c)
for k, pat in (("color", "*_diff_*"), ("normal", "*_nor_gl_*")):
    im = bpy.data.images.load(glob.glob(os.path.dirname(src) + "/textures/" + pat)[0], check_existing=False); im.colorspace_settings.name = "Non-Color"; px = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(px); q = bpy.data.images.new(k, *im.size, alpha=False); q.colorspace_settings.name = "Non-Color"; q.pixels.foreach_set(px); q.filepath_raw = f"{out}/{name}_{k}.png"; q.file_format = "PNG"; q.save()
bpy.ops.object.select_all(action="DESELECT"); [c.select_set(True) for c in L]; print("Q", name, "원래", n, [round(x, 1) for x in L[0].dimensions], [sum(len(p.vertices) - 2 for p in c.data.polygons) for c in L], [m.name for m in o.data.materials])
bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
