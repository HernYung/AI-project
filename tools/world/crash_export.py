"""추락 현장의 새 물건을 게임용으로 내보낸다: 뜯긴 외판 네 장의 그을음을 그림 한 벌로 굽고, 멀리 쓰는 모양(LOD)을 만들고, 녹은 모래 데칼 그림을 만든다.
사용: bash gb.sh crash_export.py <region/out> <출력 폴더>
출력: crash_site.fbx, crash_plate_{color.jpg,normal.jpg,mask.png}, fused_sand_{color,normal}.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math, numpy as np, crash_site as c
from mathutils import Matrix, noise as mn, Vector
OUT, scn, LIB, SIZE = c.OUT, c.scn, c.LIB, 2048
def save(px, name, fmt="PNG", alpha=False):
    h, w = px.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=alpha); im.colorspace_settings.name = "Non-Color"; full = np.ones((h, w, 4), np.float32); full[..., :px.shape[2]] = px; im.pixels.foreach_set(full.ravel())
    s = scn.render.image_settings; s.file_format = fmt; s.color_mode = "RGBA" if alpha else "RGB"; s.quality = 93; im.file_format = fmt; im.filepath_raw = f"{OUT}/{name}"; im.save()
def fused(n=1024):
    """녹아 굳은 모래: 짙은 유리질 덩이와 덜 녹은 모래가 얼룩지고, 가장자리는 흙으로 스민다"""
    v = np.linspace(-1.15, 1.15, n, dtype=np.float32); k = 256; g = np.linspace(-1.15, 1.15, k); f = lambda s, sd, o=5: np.array([[mn.fractal(Vector((x * s, y * s, sd)), 1, 2, o) for x in g] for y in g], np.float32); up = lambda a: np.stack([np.interp(v, g, r) for r in np.stack([np.interp(v, g, a[:, i]) for i in range(k)], 1)])
    big, mid, fine = up(f(2.0, 3)), up(f(6, 7)), up(f(22, 11)); X, Y = np.meshgrid(v, v); d = np.hypot(X, Y) + .30 * big + .16 * mid + .06 * fine; a = np.clip((1 - d) / .42, 0, 1); a = a * a * (3 - 2 * a) * .94; m = np.clip((mid + .5 * big + .25) / .6, 0, 1)[..., None]
    col = np.array([.035, .042, .034]) * m + np.array([.20, .135, .075]) * (1 - m); col = np.clip(col * (1 + .5 * fine[..., None]), 0, 1); col = np.where(col < .0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - .055); save(np.dstack([col, a]), "fused_sand_color.png", alpha=True)
    H = .5 * mid + .22 * fine; gy, gx = np.gradient(H, v[1] - v[0]); nv = np.dstack([-gx * .10, -gy * .10, np.ones_like(H)]); nv /= np.linalg.norm(nv, axis=2, keepdims=True); save(nv * .5 + .5, "fused_sand_normal.png")
def low(me, ratio, name):
    o = c.inst("t", me.copy(), Matrix.Identity(4)); m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; bpy.context.view_layer.update(); n = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); n.name = name; bpy.data.objects.remove(o); LIB[name] = n; return n
def bake_plates():
    obs = [c.inst(k, LIB[k], Matrix.Identity(4)) for k in sorted(LIB) if k.startswith("Crash_Plate")]; bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True); o.data.uv_layers.new(name="bake"); o.data.uv_layers.active = o.data.uv_layers["bake"]
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.003); bpy.ops.uv.pack_islands(margin=.003); bpy.ops.object.mode_set(mode="OBJECT")
    mats = {s.material for o in obs for s in o.material_slots}; tex = {}
    for m in mats: t = m.node_tree.nodes.new("ShaderNodeTexImage"); m.node_tree.nodes.active = t; tex[m] = t
    # 재질의 그림은 본래 UV를 계속 읽는다
    for o in obs: next(l for l in o.data.uv_layers if l.name != "bake").active_render = True
    scn.render.engine = "CYCLES"; scn.cycles.samples = 8; scn.cycles.device = "CPU"; b = scn.render.bake; b.margin = 10; b.use_clear = False; b.use_pass_direct = b.use_pass_indirect = False; b.use_pass_color = True; res = {}
    def run(kind, data):
        im = bpy.data.images.new(kind + str(len(res)), SIZE, SIZE, float_buffer=True); im.colorspace_settings.name = "Non-Color"
        for t in tex.values(): t.image = im
        bpy.ops.object.bake(type=kind); a = np.empty(SIZE * SIZE * 4, np.float32); im.pixels.foreach_get(a); res[data] = a.reshape(SIZE, SIZE, 4)[..., :3]
    metal = {m: m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value for m in mats}
    for m in mats: m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0      # 금속이면 확산색이 검게 구워진다
    run("DIFFUSE", "color"); run("NORMAL", "normal"); run("ROUGHNESS", "rough"); col = np.clip(res["color"], 0, 1); save(np.where(col < .0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - .055), "crash_plate_color.jpg", "JPEG"); save(res["normal"], "crash_plate_normal.jpg", "JPEG")
    mk = np.zeros((SIZE, SIZE, 4), np.float32); mk[..., 0] = np.mean(list(metal.values())); mk[..., 1] = 1; mk[..., 3] = 1 - np.clip(res["rough"][..., 0], 0, 1); save(mk, "crash_plate_mask.png", alpha=True)
    one = c.pbr("CrashPlate", None, None, None, (.4, .4, .4), .7)
    for o in obs:
        me = o.data; [me.uv_layers.remove(l) for l in [l for l in me.uv_layers if l.name != "bake"]]; me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32)); me.materials.clear(); me.materials.append(one); bpy.data.objects.remove(o)
    c.log("외판 색 평균", res["color"].mean((0, 1)).round(3), "빈 곳", float((res["color"].sum(2) == 0).mean()))
def main():
    P, G = c.P, c.GEAR; c.load_ship(); c.library(G + "/field/rocks/rocks.fbx", c.pset(G + "/field/rocks", "rocks", size=1024)); c.glass = lambda: None; c.new_items(); fused(); bake_plates()
    for k in [k for k in LIB if k.startswith("Crash_")]:
        if k == "Crash_Cable": o = bpy.data.objects.new("t", LIB[k]); scn.collection.objects.link(o); bpy.context.view_layer.update(); LIB[k] = bpy.data.meshes.new_from_object(o); LIB[k].name = k; bpy.data.objects.remove(o); continue
        n = len(LIB[k].polygons)
        for i, r in enumerate((.16, .035) if "Stone" in k else (.3, .08) if "Gravel" in k or "Heap" in k else (.35, .1)): low(LIB[k], r, f"{k}_LOD{i + 1}")
        c.log(k, "면", n, len(LIB[k + "_LOD1"].polygons), len(LIB[k + "_LOD2"].polygons))
    for o in list(scn.objects): bpy.data.objects.remove(o)
    for k in LIB:
        if k.startswith("Crash_"): c.inst(k, LIB[k], Matrix.Identity(4)).select_set(True)
    bpy.ops.export_scene.fbx(filepath=OUT + "/crash_site.fbx", use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", bake_anim=False, add_leaf_bones=False, use_tspace=True); c.log("내보냄", len(scn.objects))
if __name__ == "__main__": main()
