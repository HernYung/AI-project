"""생물 FBX에 거리별 그물(Mesh_LOD0·1·2)을 함께 넣는다. 뼈대·동작·텍스처는 하나를 같이 쓰고, 무게와 UV는 가까운 그물에서 이어받는다.
쓰는 법: 몸 스크립트 맨 위에 `import creature_lod; save = creature_lod.save(18000, 7000)` 처럼 중간·먼 단계의 삼각형 수를 준다. 나머지 인자는 creature_kit.save와 같다.
Unity는 이름이 _LOD0, _LOD1…로 끝나는 그물을 보고 LODGroup을 스스로 만든다. 바뀌는 거리는 Unity 쪽에서 정한다."""
import bpy, numpy as np, creature_kit as K
def _less(o, n, i):
    """o를 복사해 삼각형 n개로 줄인다. 정점 무게는 뼈 4개까지, 합 1로 다시 맞춘다."""
    c = o.copy(); c.data = o.data.copy(); c.name = c.data.name = f"Mesh_LOD{i}"; bpy.context.scene.collection.objects.link(c); K.pick0(c)
    m = c.modifiers.new("lod", "DECIMATE"); m.ratio = n / len(K.tris(o.data)); m.use_collapse_triangulate = True; bpy.ops.object.modifier_move_to_index(modifier="lod", index=0); bpy.ops.object.modifier_apply(modifier="lod")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    a = K.getP(o); b = K.getP(c); w = np.array([sum(g.weight for g in v.groups) for v in c.data.vertices]); K.log(f"단계 {i}", len(K.tris(c.data)), "삼각형 크기 차이(mm)", (np.abs(np.r_[a.min(0) - b.min(0), a.max(0) - b.max(0)]).max() * 1000).round(1), "무게 합", w.min().round(3), w.max().round(3), "뼈대", [m.object.name for m in c.modifiers if m.type == "ARMATURE"]); return c
def save(*steps):
    def run(*a, **k):
        far = []; K.pick0 = K.pick
        def pick(L):
            """내보내기 직전에 불린다: 단계 그물을 만들어 함께 고른다."""
            if isinstance(L, list) and K.RIG in L and not far:
                o = bpy.data.objects["Mesh"]; far.extend(_less(o, n, i + 1) for i, n in enumerate(steps)); o.name = o.data.name = "Mesh_LOD0"; L = L + far
            return K.pick0(L)
        K.pick = pick
        try: return K.save(*a, **k)
        finally: K.pick = K.pick0
    return run
