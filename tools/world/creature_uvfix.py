"""creature_kit의 UV 펴기 뒤에, 거의 접혀서 텍스처가 뭉개지는 작은 곳(입술 가운데, 꼬리 끝)만 골라 다시 편다. 도구는 고치지 않는다.
키트 검사는 덩어리 하나의 5%가 넘게 찌그러져야 가르므로 작은 곳은 남는다. 쓰기: from creature_kit import * 다음에 import creature_uvfix"""
import math, bpy, bmesh, numpy as np, creature_kit as K
_uv = K.uv_body
def weak(o):
    """삼각형마다 가장 눌린 방향의 UV 길이 / 실제 길이."""
    me = o.data; T = K.tris(me); n = len(T); L = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get("loops", L); uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].uv.foreach_get("vector", uv)
    U = uv.reshape(-1, 2)[L.reshape(-1, 3)].astype(float); P = K.getP(o)[T].astype(float); a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; l = np.linalg.norm(a, axis=1) + 1e-12; x = a / l[:, None]; q = np.cross(a, b); y = np.cross(q / (np.linalg.norm(q, axis=1)[:, None] + 1e-15), x)
    j = (U[:, 1] - U[:, 0]) / l[:, None]; k = (U[:, 2] - U[:, 0] - j * (b * x).sum(1)[:, None]) / ((b * y).sum(1)[:, None] + 1e-12); f = np.empty(n, np.int32); me.loop_triangles.foreach_get("polygon_index", f)
    out = np.full(len(me.polygons), np.inf); np.minimum.at(out, f, np.linalg.svd(np.stack([j, k], 2), compute_uv=False)[:, 1]); return out
def uv_body(o, *a, **k):
    dom = _uv(o, *a, **k); w = weak(o); bad = w < .4 * np.median(w); n0 = int(bad.sum())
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
