"""구운 총(.blend)을 게임에서 움직일 수 있게 부품만 다듬어 다시 내보낸다(다시 굽지 않는다). blender -b --python weapon_fix.py -- 들어온폴더 나갈폴더
소총: 장전 손잡이를 홈 앞끝으로 옮긴다(홈 뒤끝에 있으면 노리쇠가 뒤로 갈 자리가 없다). 권총: 뒤 화면 틀과 잔량등을 슬라이드에 붙인다(슬라이드가 물러나며 화면을 삼킨다)."""
import bpy, bmesh, sys, os, shutil; from mathutils import Vector as V; from mathutils.geometry import closest_point_on_tri
SRC, DST = sys.argv[sys.argv.index("--") + 1:][:2]; HANDLE = .074; EYE, ZS = -.150, .212   # 눈과 조준창 사이 155mm, 조준선 높이
def islands(bm):
    bm.verts.ensure_lookup_table(); key = {}; [key.setdefault(tuple(round(c, 5) for c in v.co), []).append(v) for v in bm.verts]; seen, out = set(), []
    for v0 in bm.verts:
        if v0 in seen: continue
        st, q = [v0], []; seen.add(v0)
        while st:
            v = st.pop(); q.append(v)
            for w in [e.other_vert(v) for e in v.link_edges] + key[tuple(round(c, 5) for c in v.co)]:
                if w not in seen: seen.add(w); st.append(w)
        out.append(q)
    return out
def box(o, q): c = [o.matrix_world @ v.co for v in q]; return [min(p[i] for p in c) for i in range(3)], [max(p[i] for p in c) for i in range(3)]
def cut(o, want):
    """want(작은 구석, 큰 구석)이 참인 덩어리들을 따로 떼어 낸 물체(부모와 자리는 같다)."""
    bm = bmesh.new(); bm.from_mesh(o.data); pick = set()
    for q in islands(bm):
        a, b = box(o, q)
        if want(a, b): pick |= set(q); (len(q) > 4 and print("G 뗀 조각", len(q), [round(x, 3) for x in a + b]))
    for v in bm.verts: v.select = v in pick
    for e in bm.edges: e.select = all(v in pick for v in e.verts)
    for f in bm.faces: f.select = all(v in pick for v in f.verts)
    bm.to_mesh(o.data); bm.free(); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT"); new = [x for x in bpy.context.selected_objects if x != o][0]
    if o.parent is None: m = new.matrix_world.copy(); new.parent = o; new.matrix_parent_inverse.identity(); new.matrix_world = m
    return new
for name in [n for n in ("rifle_gauss", "pistol_gauss") if os.path.exists(f"{SRC}/{n}/{n}.blend")]:
    d = f"{DST}/{name}"; os.makedirs(d, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=f"{SRC}/{name}/{name}.blend"); O = bpy.data.objects; fr, bo = O["Frame"], O["Bolt"]; print("G", name, "커스텀 노멀", bo.data.has_custom_normals, [o.name for o in O if o.name.startswith("Pip")])
    if name == "rifle_gauss":
        bm = bmesh.new(); bm.from_mesh(bo.data); n = 0
        for q in islands(bm):
            a, b = box(bo, q)
            if a[1] >= .015: n += 1; [setattr(v, "co", v.co + V((HANDLE, 0, 0))) for v in q]
        bm.to_mesh(bo.data); bm.free(); print("G 손잡이 조각", n); cut(fr, lambda a, b: (a[2] > .1475 or a[2] > .140 and b[2] > .160) and a[0] > -.085 and b[0] < .10).name = "OwnSight" # 조준경 부착물을 달면 게임이 숨긴다
        sc = O["OwnSight"]
        import math; X = .006; P, F = [], []                                                    # 조준점: 가운데 점, 끊어진 고리, 바깥 눈금 셋. 창 유리에 비친 것처럼 창 자리에 둔다
        uv = sc.data.uv_layers[0]; dark = [uv.data[l].uv.copy() for f in sc.data.polygons if (sc.matrix_world @ f.center).z > .2425 for l in f.loop_indices]; dark = dark[len(dark) // 2]
        def fan(pts): k = len(P); P.extend(pts); F.append(tuple(range(k, k + len(pts))))
        U = ((1, 0), (-1, 0), (0, -1)); disc = lambda x, r: fan([(x, r * math.cos(-t * math.pi / 16), ZS + r * math.sin(-t * math.pi / 16)) for t in range(32)])
        def arc(x, a, b, g):
            for q in range(4):
                t0, t1 = math.radians(q * 90 + g), math.radians(q * 90 + 90 - g); T_ = [t0 + (t1 - t0) * k / 16 for k in range(17)]
                for u, v in zip(T_, T_[1:]): fan([(x, r_ * math.cos(t), ZS + r_ * math.sin(t)) for r_, t in ((a, u), (b, u), (b, v), (a, v))])
        def tick(x, a, b, w):
            for u in U: h = (-u[1], u[0]); fan([(x, u[0] * k + h[0] * j, ZS + u[1] * k + h[1] * j) for k, j in ((a, w), (b, w), (b, -w), (a, -w))])
        disc(X, .00080); arc(X, .00530, .00575, 14); tick(X, .0050, .0086, .00022); n_ = len(F); disc(X + .0004, .00112); arc(X + .0004, .00505, .00600, 11); tick(X + .0004, .0047, .0089, .00046)   # 뒤쪽의 조금 큰 어두운 판이 하늘과 과녁 위에서 윤곽을 만든다
        me = bpy.data.meshes.new("OwnSightDot"); me.from_pydata(P, [], F); me.materials.append(bpy.data.materials.new("EmitDot")); me.materials.append(sc.data.materials[0]); [setattr(f, "material_index", int(i >= n_)) for i, f in enumerate(me.polygons)]; me.uv_layers.new(name=uv.name); d_ = bpy.data.objects.new("OwnSightDot", me); bpy.context.scene.collection.objects.link(d_); d_.parent = sc
        bm = bmesh.new(); bm.from_mesh(me); [f.normal_update() or (f.normal.x > 0 and f.normal_flip()) for f in bm.faces]; bm.to_mesh(me); bm.free()
        for l in d_.data.uv_layers[0].data: l.uv = dark
        me = bpy.data.meshes.new("OwnSightBore"); me.from_pydata([(0, -.001, .165), (0, .001, .165), (0, 0, .167)], [], [(0, 1, 2)]); me.materials.append(sc.data.materials[0]); me.uv_layers.new(name=uv.name); b_ = bpy.data.objects.new("OwnSightBore", me); bpy.context.scene.collection.objects.link(b_); b_.parent = sc   # 받침 속에 묻힌 표시: 게임이 이것을 보고 앞부분을 숨긴다
        bm = bmesh.new(); bm.from_mesh(fr.data); n = 0                                          # 구멍으로 비치는 총 앞부분: 조준하는 동안만 숨긴다(SightFront)
        for x in list(bm.faces) + list(bm.edges) + list(bm.verts): x.select = False
        for f in bm.faces:
            c = fr.matrix_world @ f.calc_center_median()
            if c.x < .06: continue
            T_ = [V((0, (fr.matrix_world @ v.co).y, (fr.matrix_world @ v.co).z)) for v in f.verts][:3]
            if (closest_point_on_tri(V((0, 0, ZS)), *T_) - V((0, 0, ZS))).length < .142 * (max((fr.matrix_world @ v.co).x for v in f.verts) - EYE): f.select_set(True); n += 1
        bm.to_mesh(fr.data); bm.free(); print("G 앞부분 면", n); bpy.ops.object.select_all(action="DESELECT"); fr.select_set(True); bpy.context.view_layer.objects.active = fr; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.separate(type="SELECTED"); bpy.ops.object.mode_set(mode="OBJECT")
        q = [x for x in bpy.context.selected_objects if x != fr][0]; q.name = "SightFront"; m = q.matrix_world.copy(); q.parent = fr; q.matrix_parent_inverse.identity(); q.matrix_world = m
        O["P_Sight"].location = (EYE, 0, ZS); O["P_Screen"].location = (-.0737, 0, .1357)
    else:
        O["P_Sight"].location = (-.270, 0, .0712)                                              # 팔을 편 거리: 뒷면이 과녁을 가리지 않는다
        new = cut(fr, lambda a, b: b[0] < -.074 and a[2] > .010)
        bpy.ops.object.select_all(action="DESELECT"); new.select_set(True); bo.select_set(True); bpy.context.view_layer.objects.active = bo; bpy.ops.object.join()
        for o in [o for o in O if o.name.startswith("Pip") or o.name == "P_Screen"]: m = o.matrix_world.copy(); o.parent = bo; o.matrix_parent_inverse.identity(); o.matrix_world = m
    bpy.context.view_layer.update(); print("G", {o.name: (o.parent.name if o.parent else None, len(o.data.polygons) if o.type == "MESH" else 0) for o in O})
    bpy.ops.object.select_all(action="SELECT"); bpy.context.view_layer.objects.active = fr
    bpy.ops.export_scene.fbx(filepath=f"{d}/{name}.fbx", use_selection=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="STRIP", bake_anim=False); bpy.ops.wm.save_as_mainfile(filepath=f"{d}/{name}.blend")
    [shutil.copy(f"{SRC}/{name}/{name}_{k}.png", d) for k in ("color", "orm", "normal") if os.path.abspath(SRC) != os.path.abspath(DST)]
