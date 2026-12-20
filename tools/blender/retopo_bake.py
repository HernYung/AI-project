"""AI 3D 메시를 '한 장의 깨끗한 피부'로 다시 만들고 원래 텍스처를 새 메시에 옮겨 굽는다.

AI 메시(조각 수백 개, 겹침·구멍)는 관절이 고무처럼 휘지 않는다. 이 스크립트가 하는 일:
  1. 복셀 리메시: 모델을 잘게 쪼갠 정육면체 격자로 다시 떠서 구멍 없는 한 겹 표면을 만든다.
  2. 줄이기: 게임용 면 수로 줄인다(모양이 큰 곳은 남기고 평평한 곳부터 줄인다).
  3. UV 펴기: 새 메시에 텍스처 좌표를 새로 깐다.
  4. 굽기(bake): 원래 메시의 색·금속도·거칠기를 새 메시로 옮긴다. 원래 메시의 굴곡은 노멀 맵으로 굽는다.

사용: run.py retopo_bake.py <입력.glb> <출력.glb> [설정 json]
  설정: voxel(긴 변 대비 복셀 크기, 기본 0.004), tris(목표 삼각형 수, 기본 40000),
        tex(텍스처 한 변, 기본 2048), smooth(복셀 뒤 다듬기 횟수, 기본 1)
크기·방향은 입력 그대로 둔다(리깅 스크립트가 다시 맞춘다).
"""
import sys, json, math, time
if "--" in sys.argv: sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]
import bpy, bmesh

src, dst = sys.argv[1], sys.argv[2]
cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
VOX = cfg.get("voxel", 0.004); TRIS = cfg.get("tris", 40000); TEX = cfg.get("tex", 2048)
t0 = time.time()
def log(*a): print("[%5.1fs]" % (time.time() - t0), *a, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=src)
hi = [o for o in bpy.data.objects if o.type == "MESH"][0]
mw = hi.matrix_world.copy(); hi.parent = None; hi.matrix_world = mw
for o in list(bpy.data.objects):
    if o is not hi: bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = hi; hi.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
L = max(hi.dimensions)
log("입력", len(hi.data.polygons), "면, 긴 변", round(L, 3))

# --- 1. 복셀 리메시 ---
lo = hi.copy(); lo.data = hi.data.copy(); lo.name = "clean"
sc.collection.objects.link(lo)
for m in list(lo.data.materials): pass
lo.data.materials.clear()
lo.data.remesh_voxel_size = VOX * L
lo.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = lo; lo.select_set(True)
bpy.ops.object.voxel_remesh()
log("복셀 뒤", len(lo.data.polygons), "면")
for _ in range(cfg.get("smooth", 1)):
    md = lo.modifiers.new("sm", "SMOOTH"); md.factor = 0.5; md.iterations = 1
    bpy.ops.object.modifier_apply(modifier=md.name)

# --- 2. 줄이기 ---
tri_now = sum(len(p.vertices) - 2 for p in lo.data.polygons)
md = lo.modifiers.new("dec", "DECIMATE"); md.ratio = min(1.0, TRIS / tri_now)
bpy.ops.object.modifier_apply(modifier=md.name)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.quads_convert_to_tris()
# 아주 작은 떠다니는 조각(복셀 부스러기) 제거
bpy.ops.object.mode_set(mode="OBJECT")
bm = bmesh.new(); bm.from_mesh(lo.data)
seen = set(); islands = []
for f in bm.faces:
    if f.index in seen: continue
    st = [f]; isl = []; seen.add(f.index)
    while st:
        g = st.pop(); isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); st.append(h)
    islands.append(isl)
kill = [f for isl in islands if len(isl) < 40 for f in isl]
bmesh.ops.delete(bm, geom=kill, context="FACES")
bm.to_mesh(lo.data); bm.free()
log("줄인 뒤", len(lo.data.polygons), "삼각형, 덩어리", len(islands), "→ 부스러기", len(kill), "면 제거")
for p in lo.data.polygons: p.use_smooth = True

# --- 3. UV ---
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015, area_weight=0.0)
bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")
log("UV 완료")

# --- 4. 굽기 ---
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
bk = sc.render.bake
bk.use_selected_to_active = True; bk.cage_extrusion = 0.01 * L; bk.max_ray_distance = 0.03 * L
bk.margin = 6; bk.use_clear = True

srcmat = hi.data.materials[0]
nt = srcmat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
def src_socket(name):
    s = bsdf.inputs[name]
    return s.links[0].from_socket if s.is_linked else None
base_s = src_socket("Base Color")
# 금속도·거칠기는 같은 텍스처의 B·G 채널. 굽기 위해 원래 이미지 자체를 내보낸다.
mr_img = None
for n in nt.nodes:
    if n.type == "TEX_IMAGE" and n.image and ("metal" in n.image.name.lower() or "rough" in n.image.name.lower()):
        mr_img = n
if mr_img is None:
    for n in nt.nodes:
        if n.type == "TEX_IMAGE" and n.outputs["Color"].links and any(l.to_node.type == "SEPARATE_COLOR" for l in n.outputs["Color"].links):
            mr_img = n

lomat = bpy.data.materials.new("clean_mat"); lomat.use_nodes = True
lo.data.materials.append(lomat)
lnt = lomat.node_tree
timg = lnt.nodes.new("ShaderNodeTexImage"); lnt.nodes.active = timg

emit = nt.nodes.new("ShaderNodeEmission")
keep_link = outn.inputs["Surface"].links[0].from_socket
def bake_emit(sock, name, colorspace):
    img = bpy.data.images.new(name, TEX, TEX, alpha=False)
    img.colorspace_settings.name = colorspace
    timg.image = img
    nt.links.new(sock, emit.inputs["Color"]); nt.links.new(emit.outputs[0], outn.inputs["Surface"])
    bpy.ops.object.select_all(action="DESELECT"); hi.select_set(True); lo.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type="EMIT")
    log("굽기", name); return img

base_img = bake_emit(base_s, "baseColor", "sRGB")
mrimg = bake_emit(mr_img.outputs["Color"], "metalRough", "Non-Color") if mr_img else None
nt.links.new(keep_link, outn.inputs["Surface"])
nimg = bpy.data.images.new("normal", TEX, TEX, alpha=False); nimg.colorspace_settings.name = "Non-Color"
timg.image = nimg
bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
log("굽기 normal")

# --- 새 재질 연결 ---
lnt.nodes.remove(timg)
lb = lnt.nodes["Principled BSDF"]
def tex(img, x):
    n = lnt.nodes.new("ShaderNodeTexImage"); n.image = img; n.location = (x, 300); return n
tb = tex(base_img, -600); lnt.links.new(tb.outputs["Color"], lb.inputs["Base Color"])
if mrimg:
    tm = tex(mrimg, -600); sp = lnt.nodes.new("ShaderNodeSeparateColor")
    lnt.links.new(tm.outputs["Color"], sp.inputs[0])
    lnt.links.new(sp.outputs["Green"], lb.inputs["Roughness"]); lnt.links.new(sp.outputs["Blue"], lb.inputs["Metallic"])
tn = tex(nimg, -600); nm = lnt.nodes.new("ShaderNodeNormalMap")
lnt.links.new(tn.outputs["Color"], nm.inputs["Color"]); lnt.links.new(nm.outputs["Normal"], lb.inputs["Normal"])
for img in (base_img, mrimg, nimg):
    if img: img.file_format = "JPEG" if img is not nimg else "PNG"; img.pack()

bpy.data.objects.remove(hi)
bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", use_selection=True, export_image_format="AUTO")
log("저장", dst, len(lo.data.polygons), "삼각형")
