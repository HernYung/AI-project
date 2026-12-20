"""GLB 정지 자세를 4방향으로 렌더. 사용: run.py still4.py in.glb out.jpg [해상도] [액션 프레임(액션이름:프레임)]"""
import sys, math
argv = sys.argv[sys.argv.index("--") + 1:]
import bpy
from mathutils import Vector
src, out = argv[0], argv[1]; R = int(argv[2]) if len(argv) > 2 else 420
pose = argv[3] if len(argv) > 3 else None
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=src)
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
if pose:
    an, fr = pose.split(":"); act = bpy.data.actions[an]
    for r in rigs:
        r.animation_data_create(); r.animation_data.action = act
        if hasattr(r.animation_data, "action_slot") and act.slots: r.animation_data.action_slot = act.slots[0]
    sc.frame_set(int(float(fr)))
else:
    for r in rigs:
        if r.animation_data: r.animation_data.action = None
        for pb in r.pose.bones: pb.matrix_basis.identity()
objs = [o for o in bpy.data.objects if o.type == "MESH"]
dg = bpy.context.evaluated_depsgraph_get(); mn = Vector((1e9,) * 3); mx = -mn
for o in objs:
    e = o.evaluated_get(dg); me = e.to_mesh()
    for v in me.vertices: w = e.matrix_world @ v.co; mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    e.to_mesh_clear()
size = max(mx - mn); ctr = (mn + mx) / 2
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, mn.z))
fm = bpy.data.materials.new("f"); fm.use_nodes = True; fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.05, 0.05, 1)
bpy.context.object.data.materials.append(fm)
def light(loc, e, col, s=1.5):
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = e * size * size; L.data.size = size * s; L.data.color = col
    L.location = ctr + Vector(loc) * size; L.rotation_euler = (ctr - L.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(L)
light((-1.4, -1.8, 1.6), 140, (1, .93, .85)); light((1.8, 1.0, 1.0), 120, (.6, .78, 1)); light((1.2, -1.6, -0.1), 30, (1, 1, 1)); light((0, 2, 2.5), 80, (1, 1, 1))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.03, 0.035, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 70
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True
sc.render.resolution_x = R; sc.render.resolution_y = int(R * 1.3); sc.view_settings.view_transform = "AgX"
from PIL import Image
ims = []
for ang in (0, -40, -90, 180):
    a = math.radians(ang - 90); d = size * float(__import__("os").environ.get("CAMD", "3.0"))
    cam.location = ctr + Vector((d * math.cos(a), d * math.sin(a), size * 0.25))
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    p = f"/tmp/_s4_{ang}.png"; sc.render.filepath = p; bpy.ops.render.render(write_still=True); ims.append(Image.open(p).convert("RGB"))
S = Image.new("RGB", (R * 4, ims[0].height))
for i, im in enumerate(ims): S.paste(im, (i * R, 0))
S.save(out, quality=90)
