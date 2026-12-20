"""리깅된 GLB의 각 동작을 렌더한다. Blender 본체만 있으면 된다(PIL 불필요, 이어 붙이기는 PATH의 ffmpeg).
시트:  blender -b --python anim_preview.py -- in.glb out.jpg [프레임수=8] [방향각=-40] [동작,동작]
영상:  blender -b --python anim_preview.py -- in.glb out.mp4 [초=4] [방향각=-40] [동작,동작]   (동작마다 out_<동작>.mp4)
"""
import bpy, sys, math, os, tempfile, subprocess
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
src, out = a[0], a[1]
num = float(a[2]) if len(a) > 2 else (4 if out.endswith("mp4") else 8)
ang = float(a[3]) if len(a) > 3 else -40
only = a[4].split(",") if len(a) > 4 and a[4] else None
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]: bpy.data.objects.remove(o)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
acts = sorted((x for x in bpy.data.actions if not only or x.name in only), key=lambda x: x.name)
def is_loop(n): return any(k in n.lower() for k in ("idle", "walk", "run"))
def use(act):
    rig.animation_data_create()
    for t in list(rig.animation_data.nla_tracks): rig.animation_data.nla_tracks.remove(t)
    rig.animation_data.action = act
    if hasattr(rig.animation_data, "action_slot") and act.slots: rig.animation_data.action_slot = act.slots[0]
rig.data.pose_position = "REST"; bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
rig.data.pose_position = "POSE"
z0 = min(p.z for p in pts); hz = max(p.z for p in pts) - z0; size = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
ctr = Vector((0, 0, z0 + hz * 0.47))
bpy.ops.mesh.primitive_grid_add(size=40 * size, location=(0, 0, z0))
fm = bpy.data.materials.new("f"); fm.use_nodes = True; nt = fm.node_tree
ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 40 * size / (hz * 0.28)
ck.inputs["Color1"].default_value = (.10, .10, .11, 1); ck.inputs["Color2"].default_value = (.16, .16, .17, 1)
tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["UV"], ck.inputs["Vector"])
b = nt.nodes["Principled BSDF"]; nt.links.new(ck.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .8
bpy.context.object.data.materials.append(fm)
def light(loc, e, col):
    L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = e * size * size; L.data.size = size; L.data.color = col
    L.location = ctr + Vector(loc) * size; L.rotation_euler = (ctr - L.location).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(L)
light((-1.5, -1.8, 2), 130, (1, .93, .85)); light((1.8, 1.2, 1.2), 110, (.6, .78, 1)); light((1.5, -1.5, .6), 45, (1, 1, 1))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.05, .055, .065, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
r = math.radians(ang - 90); d = size * 2.25
def look(off):
    c = ctr + off; cam.location = c + Vector((d * math.cos(r), d * math.sin(r), size * .25))
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
look(Vector())
HIPS = next((b for b in rig.pose.bones if b.name.lower().endswith('hips')), None)
def follow():
    # 앞으로 나아가는 동작은 엉덩이를 따라간다
    if HIPS:
        q = rig.matrix_world @ HIPS.head; look(Vector((q.x, q.y, 0)))
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 16
vid = out.endswith("mp4"); R = 512 if vid else 260
sc.render.resolution_x = sc.render.resolution_y = R; sc.view_settings.view_transform = "AgX"
sc.render.image_settings.file_format = "PNG"
tmp = tempfile.mkdtemp()
ff = ["ffmpeg", "-y", "-loglevel", "error"]
k = 0
for act in acts:
    use(act); f0, f1 = act.frame_range; n = int(round(f1 - f0))
    if vid:
        for x in os.listdir(tmp): os.remove(f"{tmp}/{x}")
        loop = is_loop(act.name); N = int(num * 30) if loop else n + 12
        for i in range(N):
            sc.frame_set(int(f0 + (i % n if loop else min(i, n)))); follow(); sc.render.filepath = f"{tmp}/f_{i:04d}.png"; bpy.ops.render.render(write_still=True)
        o = out[:-4] + "_" + act.name.replace(":", "-") + ".mp4"
        subprocess.run(ff + ["-framerate", "30", "-i", f"{tmp}/f_%04d.png", "-pix_fmt", "yuv420p", "-crf", "20", o], check=True)
    else:
        m = int(num)
        for i in range(m):
            f = f0 + n * i / (m if is_loop(act.name) else m - 1)
            sc.frame_set(int(round(f))); follow(); sc.render.filepath = f"{tmp}/{k:04d}.png"; k += 1; bpy.ops.render.render(write_still=True)
    print("ACT", act.name, f0, f1)
if not vid:
    subprocess.run(ff + ["-i", f"{tmp}/%04d.png", "-vf", f"tile={int(num)}x{len(acts)}", "-frames:v", "1", "-q:v", "3", out], check=True)
import shutil; shutil.rmtree(tmp)
