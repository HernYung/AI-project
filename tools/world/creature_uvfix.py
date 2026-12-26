"""creature_kit의 UV 펴기 뒤에, 거의 접혀서 텍스처가 뭉개지는 작은 곳(입술 가운데, 꼬리 끝)만 골라 다시 편다. 덧붙인 조각은 삼각형으로 나눠 접히지 않게 한다. 도구는 고치지 않는다.
키트 검사는 덩어리 하나의 5%가 넘게 찌그러져야 가르므로 작은 곳은 남는다. 쓰기: from creature_kit import * 다음에 import creature_uvfix"""
import math, bpy, bmesh, numpy as np, creature_kit as K
_uv = K.uv_body
def weak(o):
    """삼각형마다 가장 눌린 방향의 UV 길이 / 실제 길이."""
    me = o.data; T = K.tris(me); n = len(T); L = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get("loops", L); uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].uv.foreach_get("vector", uv)
    U = uv.reshape(-1, 2)[L.reshape(-1, 3)].astype(float); P = K.getP(o)[T].astype(float); a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; l = np.linalg.norm(a, axis=1) + 1e-12; x = a / l[:, None]; q = np.cross(a, b); y = np.cross(q / (np.linalg.norm(q, axis=1)[:, None] + 1e-15), x)
    j = (U[:, 1] - U[:, 0]) / l[:, None]; k = (U[:, 2] - U[:, 0] - j * (b * x).sum(1)[:, None]) / ((b * y).sum(1)[:, None] + 1e-12); f = np.empty(n, np.int32); me.loop_triangles.foreach_get("polygon_index", f)
    out = np.full(len(me.polygons), np.inf); np.minimum.at(out, f, np.linalg.svd(np.stack([j, k], 2), compute_uv=False)[:, 1]); return out
def split_quads():
    """덧붙인 조각(갑각판 등)의 비틀린 사각형은 펴면 한쪽 삼각형이 접힌다. 펴기 전에 삼각형으로 나눈다(삼각형 수는 같다)."""
    n = 0
    for o in K.PARTS:
        bm = bmesh.new(); bm.from_mesh(o.data); q = [f for f in bm.faces if len(f.verts) > 3]; n += len(q)
        if q: bmesh.ops.triangulate(bm, faces=q, quad_method="BEAUTY", ngon_method="BEAUTY"); bm.to_mesh(o.data); o.data.update()
        bm.free()
    K.log("조각의 사각형 나눔", n)
def widen(o, least=.002):
    """아주 가는 UV 조각은 픽셀이 하나도 걸리지 않아 옆 조각의 색이 번진다(어두운 팔에 크림색 실선). 폭이 least(그림 폭의 비율, 2048에서 4픽셀)보다 좁으면 그 방향으로만 넓힌다."""
    me = o.data; n = len(me.loops); uv = np.empty(n * 2, np.float32); lay = me.uv_layers[0].uv; lay.foreach_get("vector", uv); uv = uv.reshape(-1, 2); vi = np.empty(n, np.int32); me.loops.foreach_get("vertex_index", vi); par = list(range(len(me.polygons))); E = {}
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    key = [(int(v), int(round(float(x) * 1e6)), int(round(float(y) * 1e6))) for v, (x, y) in zip(vi, uv)]; loops = [list(p.loop_indices) for p in me.polygons]
    for p, l in enumerate(loops):
        for a, b in zip(l, l[1:] + l[:1]):
            q = (key[a], key[b]) if key[a] < key[b] else (key[b], key[a])
            if q in E: par[f(p)] = f(E[q])
            else: E[q] = p
    isl = {}; k = 0
    for p in range(len(par)): isl.setdefault(f(p), []).extend(loops[p])
    for l in isl.values():
        q = uv[l].astype(float); c = (q.max(0) + q.min(0)) / 2; w = np.linalg.svd(q - q.mean(0), full_matrices=False)[2][-1]; d = (q - c) @ w; e = np.ptp(d)
        if 1e-7 < e < least: uv[l] = q + np.outer(d * (least / e - 1), w); k += 1
    lay.foreach_set("vector", uv.ravel()); me.update(); K.log("가는 UV 조각을 넓힘", o.name, k, "/", len(isl)); return k
_stretch = K.stretch
def stretch(o):
    L = [q for q in (o, bpy.data.objects.get("Parts")) if q]; _stretch(o)
    if sum([widen(q) for q in L]):                                                       # 넓힌 뒤 키트와 같은 값으로 다시 담는다
        K.pick(L); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=.0012); bpy.ops.object.mode_set(mode="OBJECT"); _stretch(o)
    for q in L: w = weak(q); K.log("눌린 UV(중간값의 1/4 아래)", q.name, int((w < .25 * np.median(w)).sum()), "/", len(w))
K.stretch = stretch
def uv_body(o, *a, **k):
    split_quads(); dom = _uv(o, *a, **k); w = weak(o); bad = w < .4 * np.median(w); n0 = int(bad.sum())
    if not n0: K.log("눌린 UV 없음"); return dom
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); pick_ = bad.copy()
    for i in np.flatnonzero(bad):                                                        # 이웃 한 겹까지 떼어 낸다
        for v in bm.faces[i].verts:
            for f in v.link_faces: pick_[f.index] = True
    bm.free(); K.pick(o); me = o.data; bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT"); me.polygons.foreach_set("select", pick_); me.update()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.002, scale_to_bounds=False); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.object.mode_set(mode="OBJECT")
    me.calc_loop_triangles(); w = weak(o); fixed = w[pick_] / np.median(w[pick_]); K.log("눌린 UV 삼각형", n0, "다시 편 면", int(pick_.sum()), "그 안에 남은 눌림", int((fixed < .4).sum())); return dom
K.uv_body = uv_body
