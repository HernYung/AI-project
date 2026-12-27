using System;
using System.Collections.Generic;
using System.Linq;
using RPG.Destruction;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>프리팹을 훑어 유리 재질을 쓰는 모델의 유리만 떼어 Resources/GlassBank에 담는다. 이어진 삼각형 한 덩이가 창 하나다. 명령줄: -executeMethod RPG.EditorTools.GlassBankBuilder.BuildFromCommandLine</summary>
    public static class GlassBankBuilder
    {
        private const string Path = "Assets/Resources/GlassBank.asset", CrackPath = "Assets/Resources/View/M_GlassWeb.mat";
        public static void BuildFromCommandLine() { try { Build(); RunMany.Exit(0); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }

        public static void Build()
        {
            var crack = AssetDatabase.LoadAssetAtPath<Material>(CrackPath); if (crack == null) { crack = new Material(Shader.Find("RPG/GlassWeb")) { name = "M_GlassWeb" }; AssetDatabase.CreateAsset(crack, CrackPath); }
            var table = new Dictionary<string, GlassBank.Entry>(); int prefabs = 0;
            foreach (string path in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/World/Props" }).Select(AssetDatabase.GUIDToAssetPath).Distinct())
            {
                if (!(path.Contains("/ship/") || path.Contains("/gear/build/") || path.Contains("/gear/vehicles/") || path.Contains("/gear/living/") || path.Contains("/growth_capsule/") || path.Contains("/gear/base/"))) continue; var root = AssetDatabase.LoadAssetAtPath<GameObject>(path); if (root == null) continue; prefabs++; bool soft = path.Contains("/gear/build/") || path.Contains("/gear/living/") || path.Contains("/gear/base/");
                foreach (MeshFilter f in root.GetComponentsInChildren<MeshFilter>(true))
                {
                    if (f.sharedMesh == null || !f.TryGetComponent(out MeshRenderer r)) continue; string key = GlassBank.KeyOf(f.sharedMesh); if (table.ContainsKey(key)) continue; int slot = Array.FindIndex(r.sharedMaterials, m => m != null && m.name.IndexOf("Glass", StringComparison.OrdinalIgnoreCase) >= 0); if (slot < 0) continue; if (slot >= f.sharedMesh.subMeshCount) { Debug.LogWarning($"[Glass] {key}: 재질 {slot}번이 모델에 없다"); continue; }
                    var panes = Panes(f.sharedMesh, slot, Mathf.Abs(f.transform.lossyScale.x)); if (panes.Length == 0) Debug.LogWarning($"[Glass] {path} {key}: 유리 조각을 읽지 못했다 {f.sharedMesh.GetSubMesh(slot).indexCount}"); else table[key] = new GlassBank.Entry { key = key, slot = slot, tempered = soft, panes = panes };
                }
                }
            var bank = AssetDatabase.LoadAssetAtPath<GlassBank>(Path); bool fresh = bank == null; if (fresh) bank = ScriptableObject.CreateInstance<GlassBank>(); bank.entries = table.Values.OrderBy(e => e.key).ToArray(); bank.crack = AssetDatabase.LoadAssetAtPath<Material>(CrackPath); if (fresh) AssetDatabase.CreateAsset(bank, Path); EditorUtility.SetDirty(bank); AssetDatabase.SaveAssets();
            Debug.Log($"[Glass] 프리팹 {prefabs}개에서 유리 있는 모델 {table.Count}개(강화 {table.Values.Count(e => e.tempered)}), 창 {table.Values.Sum(e => e.panes.Length)}개, 꼭짓점 {table.Values.Sum(e => e.panes.Sum(p => p.at.Length))}"); foreach (var e in bank.entries) Debug.Log($"[Glass] {e.key}: {(e.tempered ? "강화" : "접합")} {e.panes.Length}장, 가장 큰 것 {e.panes.Max(p => p.area):F2}㎡");
        }

        private static GlassBank.Pane[] Panes(Mesh mesh, int slot, float scale)
        {
            using var data = MeshUtility.AcquireReadOnlyMeshData(mesh); var d = data[0]; var at = new Unity.Collections.NativeArray<Vector3>(d.vertexCount, Unity.Collections.Allocator.Temp); d.GetVertices(at); var sub = d.GetSubMesh(slot); if (sub.topology != MeshTopology.Triangles || sub.indexCount == 0) { at.Dispose(); return Array.Empty<GlassBank.Pane>(); }
            var tri = new Unity.Collections.NativeArray<int>(sub.indexCount, Unity.Collections.Allocator.Temp); d.GetIndices(tri, slot); // baseVertex까지 더해진 값
            var same = new Dictionary<Vector3Int, int>(); var parent = new List<int>(); var spot = new List<Vector3>(); int Id(int v) { Vector3 p = at[v]; var k = Vector3Int.RoundToInt(p * (2000f * scale)); if (same.TryGetValue(k, out int id)) return id; id = parent.Count; same[k] = id; parent.Add(id); spot.Add(p); return id; }
            int Find(int a) { while (parent[a] != a) a = parent[a] = parent[parent[a]]; return a; } var ids = new int[tri.Length]; for (int i = 0; i < tri.Length; i++) ids[i] = Id(tri[i]); for (int i = 0; i < ids.Length; i += 3) { parent[Find(ids[i])] = Find(ids[i + 1]); parent[Find(ids[i + 1])] = Find(ids[i + 2]); }
            var list = new List<GlassBank.Pane>(); foreach (var g in Enumerable.Range(0, ids.Length / 3).GroupBy(i => Find(ids[i * 3])))
            {
                var map = new Dictionary<int, int>(); var v = new List<Vector3>(); var t = new List<int>(); Vector3 n = Vector3.zero; float area = 0f; foreach (int i in g) { for (int k = 0; k < 3; k++) { int id = ids[i * 3 + k]; if (!map.TryGetValue(id, out int m)) { m = v.Count; map[id] = m; v.Add(spot[id]); } t.Add(m); } Vector3 c = Vector3.Cross(spot[ids[i * 3 + 1]] - spot[ids[i * 3]], spot[ids[i * 3 + 2]] - spot[ids[i * 3]]); area += c.magnitude * .5f * scale * scale; if (Vector3.Dot(c, n) < 0f) c = -c; n += c; }
                if (area < .01f) continue; list.Add(new GlassBank.Pane { at = v.ToArray(), tris = t.ToArray(), middle = v.Aggregate(Vector3.zero, (a, b) => a + b) / v.Count, normal = n.normalized, area = area * .5f }); // 상자 모양 유리는 앞뒤 두 겹이다
            }
            at.Dispose(); tri.Dispose(); return list.ToArray();
        }
    }
}
