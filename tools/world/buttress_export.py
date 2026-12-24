"""mesh.npz(LOD0·1) + 예전 far.npz(LOD2) → tree_buttress.fbx. flora_blender.py의 obj()와 fbx() 설정을 그대로 쓴다. blender -b --python buttress_export.py -- mesh.npz far.npz 나갈.fbx"""
import bpy, os, sys, numpy as np
mesh, far, to = sys.argv[sys.argv.index("--") + 1:]; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "flora_blender.py"), encoding="utf8").read(); a, b = src.index("def obj("), src.index("def load("); exec(src[a:b]); kw = src[src.index("    kw = dict(") + 4:]; exec(kw[:kw.index("\n")])
bpy.ops.wm.read_factory_settings(use_empty=True); z = np.load(mesh); L = {0: {}, 1: {}, 2: {"far": dict(np.load(far))}}
for k in z.files: i, m, a = k.split("_"); L[int(i)].setdefault(m, {})[a] = z[k]
M = {k: bpy.data.materials.new("flora_" + k) for k in ("bark", "earth", "leaf", "far", "trunk")}; O = []
for i in range(3): o = obj(f"tree_buttress_LOD{i}", L[i], M); bpy.context.scene.collection.objects.link(o); O.append(o)
[o.select_set(True) for o in O]; bpy.context.view_layer.objects.active = O[0]; bpy.ops.export_scene.fbx(filepath=to, **kw)
print("G", [(o.name, len(o.data.polygons), [m.name for m in o.data.materials]) for o in O])
