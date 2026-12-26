using System.Collections.Generic;
using System.Linq;
using RPG.Items;
using RPG.World;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 떨어지며 튀어나온 짐 상자. 램프에서 보이는 잔해 둘레에 셋, 고랑을 따라 셋. 찌그러지고 흙에 반쯤 박혀 있다.
    /// 총은 넣지 않는다(UseSetup.Audit이 살핀다). 자리는 배 기준이고, 그 자리에 다른 것이 있으면 둘레의 빈 곳으로 비킨다.
    /// </summary>
    internal static class SalvageSetup
    {
        private const string Dir = "Assets/World/Props/crash";
        // 배의 왼쪽(램프 쪽)과 앞쪽으로 몇 m인가, 큰 상자인가, 기운 정도, 든 것
        private static readonly (float side, float front, bool large, float tilt, (string id, int n)[] holds)[] Spots =
        {
            (29f, 4.5f, true, 15f, new[] { ("ration", 2), ("water", 1), ("ammo_pistol", 24) }), // 램프에서 나오면 바로 보이는 첫 상자. 차가 램프에서 나와 도는 자리(24, 4 / 24, -10)는 비워 둔다
            (30f, -13f, false, 24f, new[] { ("ammo_rifle", 45), ("part_cables", 1) }),
            (24f, 14f, true, 20f, new[] { ("part_circuit", 1), ("part_boltbox", 1), ("water", 1) }),
            (22f, -54f, true, 32f, new (string, int)[0]), // 부서져 비었다
            (-20f, -62f, false, 18f, new[] { ("ration", 1), ("ammo_pistol", 18), ("mat_scrap", 2) }),
            (24f, -106f, true, 22f, new[] { ("part_coilpack", 1), ("part_cell", 1), ("ammo_rifle", 30), ("water", 1) }),
        };

        // 같은 때 떨어진 개척선에서 흩어진 짐. 큰 광맥으로 가는 길목에 두어 숨을 고르게 한다. 자리, 방향(도), 거리(m)
        private static readonly (string site, float turn, float far, bool large, float tilt, (string id, int n)[] holds)[] Afar =
        {
            ("farm", 225f, 34f, true, 19f, new[] { ("ammo_pistol", 28), ("ration", 1), ("part_boltbox", 1) }),
            ("mine", 169f, 46f, false, 22f, new[] { ("ammo_rifle", 32), ("water", 1), ("part_cables", 1) }),
            ("relay", 120f, 24f, true, 17f, new[] { ("ammo_rifle", 45), ("part_coilpack", 1), ("ration", 1) }),
            ("relay", 235f, 30f, false, 25f, new[] { ("ammo_pistol", 28), ("part_circuit", 1) }),
            ("wreck", 60f, 36f, true, 21f, new[] { ("ammo_rifle", 64), ("part_cell", 1), ("water", 1) }),
            ("wreck", 250f, 40f, false, 16f, new[] { ("ammo_pistol", 42), ("part_circuit", 1), ("ration", 1) }),
        };

        internal static void Place(ShipController ship)
        {
            var land = Object.FindFirstObjectByType<Terrain>(); if (land == null) return; Transform root = new GameObject("Salvage").transform; Vector3 middle = ship.transform.position, side = Flat(ship.transform.right), front = Flat(-ship.transform.forward); int made = 0; Physics.SyncTransforms();
            var all = Spots.Select(o => (want: middle + side * o.side + front * o.front, o.large, o.tilt, o.holds)).ToList(); var info = JsonUtility.FromJson<RegionBuilder.Region>(System.IO.File.ReadAllText("Assets/World/Region01/Source~/region.json"));
            foreach (var o in Afar) { RegionBuilder.Site s = info.sites.FirstOrDefault(k => k.name == o.site); if (s != null && UseSetup.Spot(s.x, s.z, o.turn, o.far, 1.2f, 18f, out Vector3 found, out _)) all.Add((found, o.large, o.tilt, o.holds)); else Debug.LogWarning($"[Salvage] {o.site} {o.turn:F0}도: 상자 자리가 없다"); }
            for (int i = 0; i < all.Count; i++)
            {
                var spot = all[i]; var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(spot.large ? ItemCatalog.CratePath : ItemCatalog.FootlockerPath); if (prefab == null) { Debug.LogWarning("[Salvage] 상자 프리팹이 없다"); return; }
                Vector3 want = spot.want, at = want; bool free = false;
                for (int k = 0; k < 40 && !free; k++) { float far = k * .22f, turn = k * 2.4f; at = want + new Vector3(Mathf.Cos(turn), 0f, Mathf.Sin(turn)) * far; at.y = land.SampleHeight(at) + land.transform.position.y; free = Physics.OverlapSphere(at + Vector3.up * .7f, 1.1f, ~0, QueryTriggerInteraction.Ignore).All(c => c is TerrainCollider); }
                if (!free) { Debug.LogWarning($"[Salvage] 상자 {i}: 빈자리가 없다 {want:F0}"); continue; }
                Vector3 p = land.transform.InverseTransformPoint(at); Vector3 up = land.terrainData.GetInterpolatedNormal(p.x / land.terrainData.size.x, p.z / land.terrainData.size.z); float yaw = 40f + i * 67f;
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, root); go.name = "Salvage Crate " + i; go.transform.rotation = Quaternion.FromToRotation(Vector3.up, up) * Quaternion.Euler(0f, yaw, 0f) * Quaternion.Euler(spot.tilt * .55f, 0f, spot.tilt); go.transform.position = at;
                Bounds b = WeaponAssembler.BoundsOf(go.transform, null); go.transform.position += Vector3.up * (at.y - b.min.y - b.size.y * .34f); Dent(go, i); // 셋에 하나는 흙 속
                var s = go.GetComponent<Storage>(); s.title = spot.holds.Length == 0 ? "부서진 짐 상자" : "떨어진 짐 상자"; var list = new List<ItemAmount>(); foreach (var (id, n) in spot.holds) { ItemData d = ItemBook.Find(id); if (d != null) list.Add(new ItemAmount { item = d, count = n }); else Debug.LogWarning("[Salvage] 없는 물건: " + id); }
                s.startsWith = list.ToArray(); PrefabUtility.RecordPrefabInstancePropertyModifications(s); made++; Debug.Log($"[Salvage] 상자 {i}: {go.transform.position:F1}, 바란 자리에서 {Vector3.Distance(Flat2(want), Flat2(at)):F1}m, {string.Join(", ", list.Select(a => a.item.displayName + " " + a.count))}");
            }
            Debug.Log($"[Salvage] 짐 상자 {made}/{Spots.Length + Afar.Length}개");
        }

        private static Vector3 Flat(Vector3 v) => Vector3.ProjectOnPlane(v, Vector3.up).normalized;
        private static Vector3 Flat2(Vector3 v) => new Vector3(v.x, 0f, v.z);

        /// <summary>위 모서리 하나를 안으로 눌러 찌그러뜨린다. 뚜껑과 몸통이 같은 자리에서 함께 눌린다.</summary>
        private static void Dent(GameObject go, int seed)
        {
            var parts = go.GetComponentsInChildren<MeshFilter>(true).Where(f => f.sharedMesh != null).ToArray(); if (parts.Length == 0) return; Matrix4x4 root = go.transform.worldToLocalMatrix; Bounds all = default; bool any = false;
            foreach (MeshFilter f in parts) { Matrix4x4 m = root * f.transform.localToWorldMatrix; foreach (Vector3 v in f.sharedMesh.vertices) { Vector3 q = m.MultiplyPoint3x4(v); if (!any) { all = new Bounds(q, Vector3.zero); any = true; } else all.Encapsulate(q); } }
            Vector3 hit = all.center + Vector3.Scale(all.extents, new Vector3(seed % 2 == 0 ? 1f : -1f, 1f, seed % 4 < 2 ? 1f : -1f)); float reach = all.size.magnitude * .42f, deep = all.size.magnitude * .11f; Vector3 push = (all.center - hit).normalized;
            for (int k = 0; k < parts.Length; k++)
            {
                MeshFilter f = parts[k]; Matrix4x4 to = root * f.transform.localToWorldMatrix, back = to.inverse; Mesh mesh = Object.Instantiate(f.sharedMesh); Vector3[] v = mesh.vertices, n = mesh.normals; bool[] moved = new bool[v.Length]; bool touched = false;
                for (int i = 0; i < v.Length; i++)
                {
                    Vector3 q = to.MultiplyPoint3x4(v[i]); float t = 1f - (q - hit).magnitude / reach; if (t <= 0f) continue; float rough = .75f + .5f * Mathf.PerlinNoise(q.x * 7f + seed, q.z * 7f + q.y * 5f);
                    v[i] = back.MultiplyPoint3x4(q + push * (deep * t * t * (3f - 2f * t) * rough)); moved[i] = touched = true;
                }
                if (!touched) { Object.DestroyImmediate(mesh); continue; }
                mesh.vertices = v; mesh.RecalculateNormals(); Vector3[] fresh = mesh.normals; for (int i = 0; i < n.Length; i++) if (moved[i]) n[i] = fresh[i]; mesh.normals = n; mesh.RecalculateBounds(); string path = $"{Dir}/Salvage_{seed}_{k}.asset"; AssetDatabase.DeleteAsset(path); AssetDatabase.CreateAsset(mesh, path); f.sharedMesh = mesh;
                PrefabUtility.RecordPrefabInstancePropertyModifications(f);
            }
        }
    }
}
