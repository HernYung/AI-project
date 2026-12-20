"""Tripo GLB → Unity용 FBX(LOD 3단계, 바닥 중앙 기준점, 실제 크기) + 텍스처(색, 노멀, 금속·매끈함).
사용: blender -b --python prop_to_fbx.py -- in.glb 출력폴더 이름 높이m [LOD1비율 LOD2비율] [바닥에 묻을 비율]"""
import bpy, sys, os
import numpy as np
from mathutils import Matrix
a = sys.argv[sys.argv.index("--") + 1:]; src, out, name, H = a[0], a[1], a[2], float(a[3])
r1, r2 = (float(a[4]), float(a[5])) if len(a) > 5 else (.35, .1); sink = float(a[6]) if len(a) > 6 else 0
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
ms = [o for o in bpy.data.objects if o.type == "MESH"]
for o in ms: o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix.Identity(4)
bpy.ops.object.select_all(action="DESELECT")
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
o = bpy.context.view_layer.objects.active; m = o.data
v = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
mn, mx = v.min(0), v.max(0); s = H / (mx[2] - mn[2]); v = (v - [(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]]) * s; v[:, 2] -= sink * H
m.vertices.foreach_set("co", v.ravel()); m.update()
img = {}
for n in m.materials[0].node_tree.nodes:
    if n.type == "TEX_IMAGE" and n.image:
        k = n.image.name.lower(); img["color" if "color" in k else "normal" if "normal" in k else "orm"] = n.image
def save(im, px, p):
    q = bpy.data.images.new("t", im.size[0], im.size[1], alpha=True); q.colorspace_settings.name = "Non-Color"; q.pixels.foreach_set(px.ravel()); q.filepath_raw = p; q.file_format = "PNG"; q.save()
def px(im):
    im.colorspace_settings.name = "Non-Color"; b = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(b); return b.reshape(-1, 4)
for k in ("color", "normal"):
    if k in img: im = img[k]; im.scale(2048, 2048) if im.size[0] > 2048 else None; save(im, px(im), os.path.abspath(f"{out}/{name}_{k}.png"))
if "orm" in img:
    im = img["orm"]; im.scale(1024, 1024); b = px(im); c = np.ones_like(b); c[:, 0] = c[:, 1] = c[:, 2] = b[:, 2]; c[:, 3] = 1 - b[:, 1]; save(im, c, os.path.abspath(f"{out}/{name}_metallic.png"))
o.name = f"{name}_LOD0"; lods = [o]
for i, r in ((1, r1), (2, r2)):
    c = o.copy(); c.data = o.data.copy(); c.name = f"{name}_LOD{i}"; bpy.context.collection.objects.link(c)
    d = c.modifiers.new("d", "DECIMATE"); d.ratio = r; bpy.context.view_layer.objects.active = c; c.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); lods.append(c)
bpy.ops.object.select_all(action="DESELECT")
for c in lods:
    c.select_set(True); print(c.name, "삼각형", sum(len(p.vertices) - 2 for p in c.data.polygons))
print(name, "크기", (mx - mn) * s, list(img))
bpy.ops.export_scene.fbx(filepath=os.path.abspath(f"{out}/{name}.fbx"), use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
