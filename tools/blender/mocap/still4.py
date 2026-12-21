"""GLB 정지 검수: 앞·비스듬히·옆·뒤 4장 + 상체·손 확대 2장을 한 줄로 렌더하고 메시 정보를 출력한다(ffmpeg 필요).
사용: blender -b --python still4.py -- in.glb out.jpg [한 칸 크기=640]"""
import bpy, sys, math, os, tempfile, subprocess, shutil
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; src, out = a[0], a[1]; R = int(a[2]) if len(a) > 2 else 640
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
ms = [o for o in bpy.data.objects if o.type == "MESH"]
for r in [o for o in bpy.data.objects if o.type == "ARMATURE"]:
    r.data.pose_position = "REST"; print("뼈", len(r.data.bones), [b.name for b in r.data.bones])
bpy.context.view_layer.update()
P = [o.matrix_world @ v.co for o in ms for v in list(o.data.vertices)[::7]]
mn = Vector([min(p[i] for p in P) for i in range(3)]); mx = Vector([max(p[i] for p in P) for i in range(3)])
h = mx.z - mn.z; c = (mn + mx) / 2
print("메시", len(ms), "삼각형", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in ms), "크기", [round(x, 2) for x in mx - mn])
for im in bpy.data.images: print("텍스처", im.name, tuple(im.size))
bpy.ops.mesh.primitive_plane_add(size=h * 30, location=(c.x, c.y, mn.z))
m = bpy.data.materials.new("f"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.12, .12, .13, 1); bpy.context.object.data.materials.append(m)
def light(loc, e, col):
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = e * h * h; L.data.size = h; L.data.color = col
    L.location = c + Vector(loc) * h; L.rotation_euler = (c - L.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(L)
light((-1.3, -1.8, 1.4), 90, (1, .95, .88)); light((1.8, 1.3, 1.2), 90, (.65, .8, 1)); light((1.6, -1.5, .4), 35, (1, 1, 1)); light((-1.5, 1.6, .8), 40, (1, 1, 1))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.12, .13, .15, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.lens = 70; sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 32; sc.render.resolution_x = sc.render.resolution_y = R; sc.view_settings.view_transform = "AgX"
hand = max(P, key=lambda p: p.x)  # 모델 왼손 쪽 끝
t = tempfile.mkdtemp()
shots = [(c, d, h * 2.35) for d in (0, 40, 90, 180)] + [(Vector((c.x, c.y, mn.z + h * .82)), 25, h * .95), (Vector((hand.x - h * .03, hand.y, hand.z)), 20, h * .6)]
for i, (q, ang, d) in enumerate(shots):
    r = math.radians(ang - 90); cam.location = q + Vector((d * math.cos(r), d * math.sin(r), d * .1))
    cam.rotation_euler = (q - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"{t}/{i}.png"; bpy.ops.render.render(write_still=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{t}/%d.png", "-vf", "tile=3x2", "-frames:v", "1", "-q:v", "3", out], check=True); shutil.rmtree(t)
