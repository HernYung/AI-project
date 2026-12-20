"""리깅된 GLB의 각 동작을 몇 프레임씩 렌더해 한 장으로 붙인다. 사용: run.py anim_preview.py in.glb out.jpg [프레임수] [방향각]"""
import sys, os, math
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy
from mathutils import Vector
src, out = sys.argv[1], sys.argv[2]
nf = int(sys.argv[3]) if len(sys.argv) > 3 else 5
ang = float(sys.argv[4]) if len(sys.argv) > 4 else -40
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=src)
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
acts = sorted(bpy.data.actions, key=lambda a: a.name)
mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
for o in objs:
    e = o.evaluated_get(dg); me = e.to_mesh()
    for v in me.vertices:
        w = e.matrix_world @ v.co; mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    e.to_mesh_clear()
size = max(mx - mn); ctr = (mn + mx) / 2; ctr.z = mn.z + (mx.z - mn.z) * 0.45
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, mn.z))
fm = bpy.data.materials.new("f"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.038, 0.035, 1)
bpy.context.object.data.materials.append(fm)
def light(loc, e, col):
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = e * size * size; L.data.size = size * 1.5; L.data.color = col
    L.location = ctr + Vector(loc) * size; L.rotation_euler = (ctr - L.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(L)
light((-1.5, -1.8, 2), 90, (1, .9, .8)); light((1.8, 1.2, 1.2), 110, (.55, .75, 1)); light((1.5, -1.5, .5), 15, (1, 1, 1))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.012, 0.013, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
a = math.radians(ang - 90); d = size * 1.8
cam.location = ctr + Vector((d * math.cos(a), d * math.sin(a), size * 0.3))
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "CYCLES"; sc.cycles.samples = 12; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True
R = 300; sc.render.resolution_x = sc.render.resolution_y = R
sc.view_settings.view_transform = "AgX"
from PIL import Image
rows = []
for act in acts:
    for r in rigs:
        r.animation_data_create(); r.animation_data.action = act
        if hasattr(r.animation_data, "action_slot") and act.slots: r.animation_data.action_slot = act.slots[0]
    f0, f1 = act.frame_range
    ims = []
    for k in range(nf):
        f = int(round(f0 + (f1 - f0) * k / nf)); sc.frame_set(f)
        p = f"/tmp/_ap_{k}.png"; sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        ims.append(Image.open(p).convert("RGB"))
    rows.append(ims); print("ACT", act.name, f0, f1)
S = Image.new("RGB", (R * nf, R * len(rows)))
for i, row in enumerate(rows):
    for k, im in enumerate(row): S.paste(im, (k * R, i * R))
S.save(out, quality=85)
