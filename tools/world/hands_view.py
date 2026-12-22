"""hands_build.py가 만든 arms_fp.blend의 자세들을 그려 본다. 사용: blender -b --python hands_view.py -- 폴더 [rest,Open,GripPistol,… 고르기]
v_<자세> = 눈 위치에서 시야각 60도, c_ = 손등 쪽 가까이, o_ = 손바닥 쪽 가까이, u_ = 아래에서. 쥐는 물건은 gear_kit 조각으로 만든 시험용이다."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from gear_kit import *
a_ = sys.argv[sys.argv.index("--") + 1:]; OUT = a_[0]; ONLY = a_[1].split(",") if len(a_) > 1 else None; bpy.ops.wm.open_mainfile(filepath=f"{OUT}/arms_fp.blend"); S = bpy.context.scene; V = Vector; rad = math.radians
RIG = bpy.data.objects["Arms"]; pb = RIG.pose.bones; MR_, ML_ = bpy.data.objects["Mesh_R"], bpy.data.objects["Mesh_L"]; PO = S["poses"]; F_ = {n: Matrix([list(r) for r in PO[n]["F"]]) for n in PO.keys()}; P_ = {n: V(PO[n]["P"]) for n in PO.keys()}; Gc, SC, SUP = V(S["gc"]), V(S["sc"]), V(S["sup"]); FLIP = Matrix.Diagonal((1, -1, 1, 1))
s = S; s.render.engine = "CYCLES"; pf = bpy.context.preferences.addons["cycles"].preferences; pf.compute_device_type = "OPTIX"; pf.get_devices(); [setattr(d, "use", d.type != "CPU") for d in pf.devices]; s.cycles.device = "GPU"; s.cycles.samples = 48; s.cycles.use_denoising = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("pv"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.16, .17, .18, 1); s.world = w
for d, e, z, col in (((.1, -.9, .9), 13, .5, (1, .94, .85)), ((-.3, .9, .7), 9, .6, (.78, .88, 1)), ((1.3, .2, .5), 9, .4, (1, .85, .7)), ((.3, 0, -.9), 4, .8, (1, 1, 1))):
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = z; l.data.color = col; l.location = d; l.rotation_euler = (V((.45, 0, -.18)) - l.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(l)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; cam.data.clip_start = .01; s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 90
sk.OBJ = []
def prop(name, f, M):
    f(); o = part(name); o.data.transform(M @ Matrix.Scale(.1, 4)); o.hide_render = True
    for m in o.data.materials:
        m.use_nodes = True; b = m.node_tree.nodes.get("Principled BSDF")
        if b and m.name in sk.PAL: b.inputs["Base Color"].default_value = (*sk.lin(sk.PAL[m.name][0]), 1); b.inputs["Roughness"].default_value = sk.PAL[m.name][1]
        elif b and m.name in sk.EMIT: b.inputs["Emission Color"].default_value = (*sk.lin(sk.EMIT[m.name][0]), 1); b.inputs["Emission Strength"].default_value = 5
    return o
def pistol_(): grip(0, 0); guard(.30, .92, .02); trigger(.52, 0); prism(oct_(.2, .0, .50), -.36, 1.35, "shell", .02); coil(1.35, 1.9, .28, .11, 5)
def rifle_(): grip(0, 0); guard(.30, .92, .02); trigger(.52, 0); prism(oct_(.24, .0, .75), -1.2, 1.8, "shell", .03); cyl((1.8, 0, .30), (4.0, 0, .30), .30, 24, .02, m="dark"); cyl((4.0, 0, .40), (5.0, 0, .40), .12, 20, m="gun")
def gren_(): ball((0, 0, 0), .32, m="paint"); ring((0, 0, 0), (0, 0, 1), .32, .03, 32, "gun"); cyl((0, 0, .28), (0, 0, .46), .11, 16, .01, m="gun")
def T(n, c): return Matrix.Translation(P_[n] + F_[n] @ c)
PR = {"GripPistol": prop("pi", pistol_, T("GripPistol", Gc)), "HoldGrenade": prop("gr", gren_, T("HoldGrenade", SC))}; PR["GripRifleL"] = PR["GripRifleR"] = prop("ri", rifle_, T("GripRifleR", Gc))
def pose(n, side="RL"):
    fc = [t.strips[0].action for t in RIG.animation_data.nla_tracks if t.name == n][0]
    for c in fc.layers[0].strips[0].channelbags[0].fcurves:
        b = pb[c.data_path.split('"')[1]]
        if b.name[-1] in side: getattr(b, c.data_path.split(".")[-1])[c.array_index] = c.evaluate(1)
    bpy.context.view_layer.update()
def shot(fn, loc, to, fov, res): cam.location = loc; cam.rotation_euler = (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler(); cam.data.sensor_fit = "VERTICAL"; cam.data.angle = rad(fov); S.render.resolution_x, S.render.resolution_y = res; S.render.filepath = f"{OUT}/{fn}.jpg"; bpy.ops.render.render(write_still=True)
for n in PO.keys():
    if ONLY and n not in ONLY: continue
    [setattr(o, "hide_render", True) for o in PR.values()]; pose(n); MR_.hide_render = ML_.hide_render = False
    if n in PR: PR[n].hide_render = False
    if n in ("GripPistol", "HoldGrenade"): ML_.hide_render = True
    ONE = n in ("Open", "Fist")
    if n == "GripRifleR": pose("GripRifleL", "L")
    if n == "GripRifleL": pose("GripRifleR", "R")
    L = n == "GripRifleL"; h, m = ("Hand_L", "Middle1_L") if L else ("Hand_R", "Middle1_R"); c = pb[m].head.copy(); k = 1 if L else -1
    if n != "GripRifleL": shot("v_" + n, (0, 0, 0), (1, 0, -.12), 60, (1280, 720))
    if n == "GripRifleR" or ONE: ML_.hide_render = True
    if L: MR_.hide_render = True
    shot("c_" + n, c + V((-.10, .42 * k, .16)), c, 36, (900, 700)); shot("o_" + n, c + V((.10, -.25 * k, .34) if L else (.14, -.42 * k, .10)), c, 36, (900, 700)); shot("u_" + n, c + V((.14, -.22 * k, -.38)), c, 36, (900, 700))
if not ONLY or "rest" in ONLY:
    [(setattr(b, "rotation_quaternion", (1, 0, 0, 0)), setattr(b, "location", (0, 0, 0))) for b in pb]; bpy.context.view_layer.update(); [setattr(o, "hide_render", True) for o in PR.values()]; MR_.hide_render = False; ML_.hide_render = True; h = V((.50, -.20, -.25))
    shot("r_back", h + V((-.05, -.95, .30)), h, 36, (1400, 640)); shot("r_top", h + V((-.05, .25, 1.0)), h, 36, (1400, 640)); shot("r_palm", h + V((0, 1.0, .1)), h, 36, (1400, 640))
print("G 그림 끝")
