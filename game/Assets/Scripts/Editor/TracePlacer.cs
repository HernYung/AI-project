using System.Linq;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역의 길목에 같은 때 함께 떨어진 것의 잔해를 놓는다(gear/people의 기계 표 프리팹). 살아남아 지낸 흔적과 옛 구조물은 놓지 않는다(STY-0007). 글이나 조작은 붙이지 않는다.
    /// 자리는 길(roads.bin의 줄 번호, 0~1)과 길에서 옆으로 떨어진 거리다. 바위나 나무와 겹치거나 비탈이면 가까운 빈자리로 옮긴다.
    /// </summary>
    internal static class TracePlacer
    {
        // 물건, 길, 어디쯤, 옆으로(m, 음수는 왼쪽), 차지하는 반경
        private static readonly (string set, string name, int road, float at, float side, float body)[] Roadside =
        {
            ("people/lost_pod_wreck", "lost_pod_wreck", 0, .46f, 19f, 5f), // 배에서 협곡 어귀 사이. 협곡 안의 길옆은 비탈이라 놓을 수 없다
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
                    found = Put(root, t.set, t.name, p.x, p.y, Mathf.Atan2(-out1.x, -out1.y) * Mathf.Rad2Deg); if (!found) break; // 앞이 길을 본다
                }
                if (found) made++; else Debug.LogWarning($"[Region] {t.name}: 놓지 못했다");
            }
            Debug.Log($"[Region] 함께 떨어진 잔해 {made}/{Roadside.Length}개");
        }

        /// <summary>땅에 맞춰 기울여 놓는다. 조금 묻어 모래 둔덕의 끝이 떠 보이지 않게 한다.</summary>
        private static bool Put(Transform root, string set, string name, float x, float z, float yaw)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/{set}/machines/{name}.prefab"); if (prefab == null) { Debug.LogWarning($"[Region] {set}/{name}: 프리팹이 없다. MachineCatalog를 먼저 돌린다"); return false; }
            Vector3 up = Vector3.Slerp(Vector3.up, Object.FindFirstObjectByType<Terrain>().terrainData.GetInterpolatedNormal(x / RegionBuilder.Size, z / RegionBuilder.Size), set.StartsWith("build") ? .3f : 1f);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.transform.SetPositionAndRotation(new Vector3(x, RegionBuilder.Ground(x, z) - .03f, z), Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, yaw, 0f)); return true;
        }
    }
}
