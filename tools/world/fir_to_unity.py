"""Poly Haven fir_tree_01(CC0) → Unity용 전나무 2종. LOD0=원본 LOD1, LOD1=원본 LOD2의 잎 카드를 솎고 키움, LOD2=십자 그림판.
사용: blender -b --python fir_to_unity.py -- fir_tree_01.blend 출력폴더"""
import bpy, sys, os, math, random
import numpy as np
from mathutils import Vector, Matrix
src, out = sys.argv[sys.argv.index("--") + 1:][:2]; src, out = os.path.abspath(src), os.path.abspath(out); os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=src); tex = os.path.dirname(src) + "/textures/"
def load(n, size=None):
    im = bpy.data.images.load(tex + n, check_existing=False); im.colorspace_settings.name = "Non-Color"
    if size: im.scale(size, size)
    b = np.empty(im.size[0] * im.size[1] * 4, "f4"); im.pixels.foreach_get(b); return b.reshape(im.size[1], im.size[0], 4)
def save(a, n):
    q = bpy.data.images.new("t", a.shape[1], a.shape[0], alpha=True); q.colorspace_settings.name = "Non-Color"; q.pixels.foreach_set(a.astype("f4").ravel()); q.filepath_raw = f"{out}/{n}.png"; q.file_format = "PNG"; q.save()
d = load("fir_tree_01_twig_diff_2k.png"); d[..., 3] = load("fir_tree_01_twig_alpha_2k.png")[..., 0]
a = d[..., 3:4]; w = a.copy(); c = d[..., :3] * a                                        # 잎 밖으로 색을 번지게 해 밉맵 테두리가 하얘지지 않게
for s in (1, 2, 4, 8, 16, 32):
    for ax in (0, 1):
        for k in (-s, s): m = w < .02; cc, ww = np.roll(c, k, ax), np.roll(w, k, ax); c = np.where(m, c + cc, c); w = np.where(m, w + ww, w)
d[..., :3] = np.where(a > .5, d[..., :3], c / np.maximum(w, 1e-4)); save(d, "fir_twig_color"); save(load("fir_tree_01_twig_nor_gl_2k.png", 1024), "fir_twig_normal")
for n in ("bark", "trunk_a", "trunk_c"): save(load(f"fir_tree_01_{n}_diff_2k.png", 1024), f"fir_{n}_color"); save(load(f"fir_tree_01_{n}_nor_gl_2k.png", 1024), f"fir_{n}_normal")

scn = bpy.context.scene
def thin(o, name, keep, grow):
    """잎 카드 묶음(떨어진 조각)을 keep 비율만 남기고 grow배 키운다. 줄기·가지는 줄인다"""
    c = o.copy(); c.data = o.data.copy(); c.name = name; scn.collection.objects.link(c); m = c.data; n = len(m.vertices); par = np.arange(n); e = np.empty(len(m.edges) * 2, int); m.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    while True:
        lo = np.minimum(par[e[:, 0]], par[e[:, 1]]); q = par.copy(); np.minimum.at(q, e[:, 0], lo); np.minimum.at(q, e[:, 1], lo); q = q[q]
        if (q == par).all(): break
        par = q
    tw = [i for i, x in enumerate(m.materials) if x and "twig" in x.name]; mi = np.empty(len(m.polygons), int); m.polygons.foreach_get("material_index", mi); first = np.array([p.vertices[0] for p in m.polygons]); leaf = np.isin(mi, tw)
    ids = np.unique(par[first[leaf]]); r = np.random.default_rng(4); kill = set(ids[r.random(len(ids)) > keep].tolist()); co = np.empty(n * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3); isleaf = np.isin(par, ids)
    cnt = np.bincount(par, minlength=n); cen = np.stack([np.bincount(par, co[:, k], n) / np.maximum(cnt, 1) for k in range(3)], 1)[par]; co = np.where(isleaf[:, None], cen + (co - cen) * grow, co); m.vertices.foreach_set("co", co.ravel())
    dead = [i for i, x in enumerate(m.materials) if x and "dead" in x.name]
    import bmesh; b = bmesh.new(); b.from_mesh(m); b.verts.ensure_lookup_table(); bmesh.ops.delete(b, geom=[v for v in b.verts if int(par[v.index]) in kill], context="VERTS"); bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index in dead], context="FACES"); b.to_mesh(m); b.free()
    return c
def strip(c, ratio):
    g = c.vertex_groups.new(name="wood"); tw = [i for i, x in enumerate(c.data.materials) if x and "twig" in x.name]; s = {v for p in c.data.polygons if p.material_index not in tw for v in p.vertices}; g.add(list(s), 1, "REPLACE")
    d = c.modifiers.new("d", "DECIMATE"); d.ratio = ratio; d.vertex_group = "wood"; bpy.context.view_layer.objects.active = c; bpy.ops.object.select_all(action="DESELECT"); c.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); c.vertex_groups.clear()
def board(o, key):
    """나무를 옆에서 그려 십자 그림판으로 만든다"""
    for x in bpy.data.objects: x.hide_render = x is not o
    H = o.dimensions.z; W = max(o.dimensions.x, o.dimensions.y); bb = [o.matrix_world @ Vector(v) for v in o.bound_box]; cx = sum(v.x for v in bb) / 8; cy = sum(v.y for v in bb) / 8; z0 = min(v.z for v in bb); S = max(H, W) * 1.02
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); scn.collection.objects.link(cam); cam.data.type = "ORTHO"; cam.data.ortho_scale = S; cam.location = (cx, cy - 60, z0 + H / 2); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.clip_end = 200; scn.camera = cam
    L = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN")); L.data.energy = 1.5; L.rotation_euler = (.5, .2, 0); scn.collection.objects.link(L); wd = bpy.data.worlds.new("w"); wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = .8; scn.world = wd
    scn.render.engine = "BLENDER_EEVEE"; scn.render.film_transparent = True; scn.render.resolution_x = scn.render.resolution_y = 1024; scn.render.resolution_percentage = 100; scn.view_settings.view_transform = "Standard"; scn.render.image_settings.file_format = "PNG"; scn.render.image_settings.color_mode = "RGBA"; scn.render.filepath = f"{out}/fir_{key}_board_color.png"; bpy.ops.render.render(write_still=True)
    v, f, uv = [], [], []
    for ang in (0, 60, 120):
        dx, dy = math.cos(math.radians(ang)) * S / 2, math.sin(math.radians(ang)) * S / 2; i = len(v); zb = z0 + H / 2 - S / 2; v += [(cx - dx, cy - dy, zb), (cx + dx, cy + dy, zb), (cx + dx, cy + dy, zb + S), (cx - dx, cy - dy, zb + S)]; f.append((i, i + 1, i + 2, i + 3)); uv += [(0, 0), (1, 0), (1, 1), (0, 1)]
    m = bpy.data.meshes.new("b"); m.from_pydata(v, [], f); u = m.uv_layers.new(name="UVMap")
    for i, q in enumerate(uv): u.data[i].uv = q
    m.materials.append(bpy.data.materials.new(f"fir_{key}_board")); b = bpy.data.objects.new(f"fir_{key}_LOD2", m); scn.collection.objects.link(b); b.matrix_world = Matrix.Identity(4); bpy.data.objects.remove(cam); bpy.data.objects.remove(L); return b
for key in ("a", "c"):
    o = bpy.data.objects[f"fir_tree_01_{key}_LOD2"]; big = bpy.data.objects[f"fir_tree_01_{key}_LOD1"]; L2 = board(big, key); L0 = thin(big, f"fir_{key}_LOD0", .7 if key == "a" else 1, 1.12 if key == "a" else 1); L1 = thin(o, f"fir_{key}_LOD1", .2 if key == "a" else .34, 1.9 if key == "a" else 1.55); strip(L0, .3); strip(L1, .12)
    bb = [big.matrix_world @ Vector(v) for v in big.bound_box]; c0 = Vector((sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8, 0)); trunk = [big.matrix_world @ v.co for v in big.data.vertices if v.co.z < .5]; c0 = Vector((sum(v.x for v in trunk) / len(trunk), sum(v.y for v in trunk) / len(trunk), 0)) if trunk else c0
    bpy.ops.object.select_all(action="DESELECT")
    for q in (L0, L1, L2):
        q.hide_set(False); q.hide_viewport = False; q.data.transform(Matrix.Translation(-c0) @ q.matrix_world); q.parent = None; q.matrix_world = Matrix.Identity(4); q.select_set(True); print("T", q.name, sum(len(p.vertices) - 2 for p in q.data.polygons), [m.name for m in q.data.materials], [round(x, 1) for x in q.dimensions])
    bpy.ops.export_scene.fbx(filepath=f"{out}/fir_{key}.fbx", use_selection=True, add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True, path_mode="STRIP")
