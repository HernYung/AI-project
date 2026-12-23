using System.Collections.Generic;
using System.Linq;
using Unity.Collections;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역의 길목에 먼저 온 사람들의 흔적을 놓는다(gear/people, gear/build의 기계 표 프리팹). 누구의 것인지, 무슨 일이 있었는지는 정해지지 않아 글이나 조작을 붙이지 않는다.
    /// 자리는 길(roads.bin의 줄 번호, 0~1)과 길에서 옆으로 떨어진 거리다. 바위나 나무와 겹치거나 비탈이면 가까운 빈자리로 옮긴다.
    /// </summary>
    internal static class TracePlacer
    {
        // 물건, 길, 어디쯤, 옆으로(m, 음수는 왼쪽), 차지하는 반경
        private static readonly (string set, string name, int road, float at, float side, float body)[] Roadside =
        {
            ("people/remains", "Remain_Helmet", 0, .12f, 4.5f, .8f), ("people/remains", "Remain_Pack", 0, .17f, -5f, 1f), ("people/remains", "Remain_Rest", 0, .24f, 6f, 1.6f), ("people/lost_pod_wreck", "lost_pod_wreck", 0, .46f, 19f, 5f), // 배에서 협곡 어귀까지. 협곡 안의 길옆은 비탈이라 놓을 수 없다
            ("people/remains", "Remain_Drag", 0, .205f, -11f, 1.7f), ("people/remains", "Remain_Buried", 0, .08f, -13f, 1.6f), ("people/remains", "Remain_Grave", 4, .52f, 8f, 1.7f), // 배에서 나온 길의 모래땅 둘(모래 둔덕이 딸려 있어 다른 땅에서는 색이 튄다), 광산 가는 길의 무덤
        };
        // 중계탑 곁에 남은 야영 자리: 물건, 탑에서 오른쪽·앞(m), 도는 각
        private static readonly (string set, string name, float right, float ahead, float yaw)[] Camp =
        {
            ("people/camp_life", "Camp_Bag", -8.4f, 5.2f, 100f), ("people/camp_life", "Camp_BagRoll", -8.9f, 7.4f, 20f), ("people/camp_life", "Camp_Chair", -6.2f, 7.6f, 200f), ("people/camp_life", "Camp_Dishes", -6.6f, 6.1f, 40f), ("people/camp_life", "Camp_ToolRoll", -5.2f, 4.6f, 75f), ("people/camp_life", "Camp_Line", -10.6f, 9.4f, 60f),
            ("build/kit_barrier", "Fence_4m", 4.4f, 9.2f, 0f), ("build/kit_barrier", "Fence_4m", 8.4f, 9.2f, 0f), ("build/kit_barrier", "Fence_Post", 10.4f, 9.2f, 0f), ("build/kit_barrier", "Sandbag_Curve", -2.6f, 9.6f, 180f),
        };

        public static void Place(Vector3 relay)
        {
            Transform root = new GameObject("Traces").transform; int made = 0; float[] rd = RegionBuilder.Floats("roads"); TerrainData data = Object.FindFirstObjectByType<Terrain>().terrainData; float size = data.size.x; Vector2[] trees = data.treeInstances.Select(t => new Vector2(t.position.x, t.position.z) * size).ToArray();
            foreach (var t in Roadside)
            {
                int at = 1; for (int i = 0; i < t.road; i++) at += 1 + (int)rd[at] * 4; int n = (int)rd[at], k = Mathf.RoundToInt(t.at * (n - 1)); Vector2 P(int i) => new Vector2(rd[at + 1 + i * 4], rd[at + 2 + i * 4]); bool found = false;
                for (int step = 0; step < 60 && !found; step++) // 길을 따라 조금씩, 옆으로 조금씩 옮겨 가며 찾는다
                {
                    int q = Mathf.Clamp(k + (step / 3 % 2 == 0 ? 1 : -1) * (step / 6), 1, n - 2); Vector2 dir = (P(q + 1) - P(q - 1)).normalized, out1 = new Vector2(dir.y, -dir.x) * Mathf.Sign(t.side), p = P(q) + out1 * (Mathf.Abs(t.side) + step % 3 * 1.5f);
                    if (data.GetSteepness(p.x / size, p.y / size) > 14f || FloraPlanter.Road(p.x, p.y) < t.body + .5f || trees.Any(o => (o - p).sqrMagnitude < (t.body + 1f) * (t.body + 1f))) continue;
                    found = Put(root, t.set, t.name, p.x, p.y, Mathf.Atan2(-out1.x, -out1.y) * Mathf.Rad2Deg + (t.name == "Remain_Rest" ? 150f : 0f)); if (!found) break; // 앞이 길을 본다. 기대앉은 옷은 투구를 목에 씌운 모델이 올 때까지 길에서 등과 바위가 보이게 돌린다
                }
                if (found) made++; else Debug.LogWarning($"[Region] {t.name}: 놓지 못했다");
            }
            foreach (var c in Camp) if (Put(root, c.set, c.name, relay.x + c.right, relay.z + c.ahead, c.yaw)) made++;
            Debug.Log($"[Region] 사람의 흔적 {made}/{Roadside.Length + Camp.Length}개");
        }

        /// <summary>땅에 맞춰 기울여 놓는다. 조금 묻어 모래 둔덕의 끝이 떠 보이지 않게 한다.</summary>
        private static bool Put(Transform root, string set, string name, float x, float z, float yaw)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/{set}/machines/{name}.prefab"); if (prefab == null) { Debug.LogWarning($"[Region] {set}/{name}: 프리팹이 없다. MachineCatalog를 먼저 돌린다"); return false; }
            Vector3 up = Vector3.Slerp(Vector3.up, Object.FindFirstObjectByType<Terrain>().terrainData.GetInterpolatedNormal(x / RegionBuilder.Size, z / RegionBuilder.Size), set.StartsWith("build") ? .3f : 1f);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.transform.SetPositionAndRotation(new Vector3(x, RegionBuilder.Ground(x, z) - (name == "Remain_Grave" ? .16f : .03f), z), Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, yaw, 0f)); if (name.StartsWith("Remain_")) Blend(go, name); return true;
        }

        /// <summary>
        /// 모델에 딸린 모래 둔덕의 색은 텍스처에 구워져 있어 둘레 땅과 다르다. 둔덕(가장 넓게 퍼진 한 덩어리)만 골라 살짝 위에 한 겹 덮고, 그 자리 땅의 재질을 땅과 이어지는 무늬로 입힌다.
        /// </summary>
        private static void Blend(GameObject go, string name)
        {
            MeshFilter from = go.GetComponentsInChildren<MeshFilter>(true).Where(f => f.sharedMesh != null).OrderByDescending(f => f.sharedMesh.vertexCount).FirstOrDefault(); if (from == null) return;
            Vector3[] v, n; var tris = new List<int>();
            using (Mesh.MeshDataArray all = MeshUtility.AcquireReadOnlyMeshData(from.sharedMesh))
            {
                Mesh.MeshData d = all[0]; using var p = new NativeArray<Vector3>(d.vertexCount, Allocator.TempJob); using var q = new NativeArray<Vector3>(d.vertexCount, Allocator.TempJob); d.GetVertices(p); d.GetNormals(q); v = p.ToArray(); n = q.ToArray();
                for (int s = 0; s < d.subMeshCount; s++) { using var i = new NativeArray<int>(d.GetSubMesh(s).indexCount, Allocator.TempJob); d.GetIndices(i, s); tris.AddRange(i); }
            }
            // 자리가 같은 점은 하나로 보고, 이어진 덩어리마다 월드에서 넓이를 잰다
            Transform t = from.transform; for (int i = 0; i < v.Length; i++) { v[i] = t.TransformPoint(v[i]); n[i] = t.TransformDirection(n[i]).normalized; }
            var first = new Dictionary<Vector3Int, int>(); int[] root = new int[v.Length]; for (int i = 0; i < v.Length; i++) { Vector3Int key = Vector3Int.RoundToInt((v[i] - go.transform.position) * 5000f); if (!first.TryGetValue(key, out int k)) first[key] = k = i; root[i] = k; }
            int Find(int i) { while (root[i] != i) i = root[i] = root[root[i]]; return i; }
            for (int i = 0; i < tris.Count; i += 3) { int a = Find(tris[i]); root[Find(tris[i + 1])] = a; root[Find(tris[i + 2])] = a; }
            var box = new Dictionary<int, Bounds>(); for (int i = 0; i < v.Length; i++) { int k = Find(i); if (box.TryGetValue(k, out Bounds b)) { b.Encapsulate(v[i]); box[k] = b; } else box[k] = new Bounds(v[i], Vector3.zero); }
            int dune = box.OrderByDescending(b => b.Value.size.x * b.Value.size.z).First().Key;

            Terrain land = Object.FindFirstObjectByType<Terrain>(); TerrainData data = land.terrainData; Vector3 at = go.transform.position, zero = land.transform.position; int res = data.alphamapResolution; float[,,] w = data.GetAlphamaps(Mathf.Clamp((int)((at.x - zero.x) / data.size.x * res), 0, res - 1), Mathf.Clamp((int)((at.z - zero.z) / data.size.z * res), 0, res - 1), 1, 1);
            int best = 0; for (int i = 1; i < data.alphamapLayers; i++) if (w[0, 0, i] > w[0, 0, best]) best = i; TerrainLayer layer = data.terrainLayers[best];

            var index = new Dictionary<int, int>(); var vs = new List<Vector3>(); var ns = new List<Vector3>(); var us = new List<Vector2>(); var ts = new List<Vector4>(); var tri = new List<int>();
            foreach (int i in tris)
            {
                if (Find(i) != dune) continue;
                if (!index.TryGetValue(i, out int k)) { index[i] = k = vs.Count; Vector3 p = v[i] + n[i] * .008f, side = Vector3.ProjectOnPlane(Vector3.right, n[i]).normalized; vs.Add(go.transform.InverseTransformPoint(p)); ns.Add(go.transform.InverseTransformDirection(n[i])); us.Add(new Vector2((p.x - zero.x) / layer.tileSize.x, (p.z - zero.z) / layer.tileSize.y)); side = go.transform.InverseTransformDirection(side); ts.Add(new Vector4(side.x, side.y, side.z, -1f)); }
                tri.Add(k);
            }
            string dir = "Assets/World/Region01/Traces"; if (!AssetDatabase.IsValidFolder(dir)) AssetDatabase.CreateFolder("Assets/World/Region01", "Traces");
            var mesh = new Mesh { name = name + "_Sand" }; mesh.SetVertices(vs); mesh.SetNormals(ns); mesh.SetUVs(0, us); mesh.SetTangents(ts); mesh.SetTriangles(tri, 0); mesh.RecalculateBounds(); AssetDatabase.DeleteAsset($"{dir}/{mesh.name}.asset"); AssetDatabase.CreateAsset(mesh, $"{dir}/{mesh.name}.asset");

            string path = $"{dir}/M_{layer.name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            Vector4 tint = layer.diffuseRemapMax; m.SetTexture("_BaseMap", layer.diffuseTexture); m.SetColor("_BaseColor", new Color(tint.x, tint.y, tint.z).gamma); m.SetTexture("_BumpMap", layer.normalMapTexture); m.SetFloat("_BumpScale", layer.normalScale); m.EnableKeyword("_NORMALMAP"); m.SetFloat("_Smoothness", layer.smoothness); m.SetFloat("_Metallic", 0f); EditorUtility.SetDirty(m);
            var skin = new GameObject(mesh.name); skin.transform.SetParent(go.transform, false); skin.AddComponent<MeshFilter>().sharedMesh = mesh; skin.AddComponent<MeshRenderer>().sharedMaterial = m;
            Debug.Log($"[Region] {name}: 둔덕 {tri.Count / 3}면({box[dune].size.x:F1}x{box[dune].size.z:F1}m)에 땅 {layer.name}을 입힘");
        }
    }
}
