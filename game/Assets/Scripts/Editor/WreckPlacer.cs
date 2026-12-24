using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using RPG.Machines;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 함께 떨어진 다른 배의 잔해(STY-0007). 세트의 motion.json layouts에 적힌 배치대로 조각을 놓고, _lod.fbx의 먼 거리 모형(_LOD1, _LOD2)과 충돌 모양(COL_)을 붙인다.
    /// 새 난파선은 BuildSlots가 landmarks/wrecks/이름.prefab으로 만들고 현장 담당의 TracePlacer가 제자리에 놓는다. 그것이 놓였으면 여기의 임시 배치는 아무것도 하지 않는다.
    /// 배치 정보로 놓는 모델로 바뀌면 Set과 Layout만 바꾼다. 조각 이름은 배치 정보에서 읽는다.
    /// 자리 하나 = [조각, x, y, z, 도(Z), 도(X), 도(Y)] (Blender 축, m).
    /// </summary>
    public static class WreckPlacer
    {
        public const string Set = "landmarks/wrecked_colony_ship", Layout = "crash", NearName = "Relay Wreck", NearMain = "Wreck_Bow"; // NearMain은 새 난파선 모델이 합격하면 바꾼다
        /// <summary>앞머리 둘레에 흩어진 조각: 이름, 방향(도), 거리(m), 돌림(도).</summary>
        private static readonly (string piece, float turn, float far, float yaw)[] Loose = { ("Wreck_PlateA", 70f, 19f, 35f), ("Wreck_PlateB", 160f, 21f, 110f), ("Wreck_Ring", 245f, 27f, 20f), ("Wreck_PlateB", 320f, 22f, 200f) };
        private const string Slots = "landmarks/wrecks";

        /// <summary>새 난파선 세트(landmarks/wrecks의 fbx를 MachineCatalog나 GearCatalog가 조각낸 것)에 먼 거리 모형과 충돌 모양을 붙여 TracePlacer가 찾는 자리에 저장한다. 지역을 짓기 전에 부른다.</summary>
        [MenuItem("RPG/난파선 프리팹 만들기")]
        public static void BuildSlots()
        {
            string dir = $"{WeaponAssembler.Gear}/{Slots}"; int n = 0; if (!Directory.Exists(dir)) { Debug.LogWarning($"[Wreck] {dir}가 아직 없다"); return; }
            foreach (string name in new[] { "machines", "prefabs" }.Where(d => Directory.Exists($"{dir}/{d}")).SelectMany(d => Directory.GetFiles($"{dir}/{d}", "*.prefab")).Select(Path.GetFileNameWithoutExtension).Distinct()) if (Piece(Slots, name, $"{dir}/{name}.prefab") != null) n++;
            Debug.Log($"[Wreck] 난파선 프리팹 {n}개");
        }
        private static bool Real(string name) { GameObject g = GameObject.Find(name); return g != null && g.GetComponentInChildren<Renderer>() != null; }

        /// <summary>region.json의 "wreck" 자리에 난파선 한 척을 놓는다.</summary>
        public static void Place(Vector3 relay)
        {
            if (Real("Wreck_MainHull")) return; // 현장 담당이 새 난파선을 놓았다
            var info = JsonUtility.FromJson<RegionBuilder.Region>(File.ReadAllText("Assets/World/Region01/Source~/region.json")); RegionBuilder.Site site = info.sites.FirstOrDefault(s => s.name == "wreck"); if (site == null || !Directory.Exists($"{WeaponAssembler.Gear}/{Set}")) { Debug.LogWarning("[Wreck] 자리나 모형이 없다"); return; }
            List<(string piece, float[] at)> rows = Rows($"{WeaponAssembler.Gear}/{Set}", Layout); if (rows.Count == 0) { Debug.LogWarning($"[Wreck] {Set}: {Layout} 배치가 없다"); return; }
            Terrain land = Object.FindFirstObjectByType<Terrain>(); (Vector3 mid, float yaw) = Flat(land, new Vector3(site.x, 0f, site.z), rows, info.crash); Transform root = new GameObject("Colony Wreck").transform; root.SetPositionAndRotation(mid, Quaternion.Euler(0f, yaw, 0f)); int n = 0;
            foreach (var (piece, at) in rows) { GameObject prefab = Piece(Set, piece); if (prefab != null) Lay(land, prefab, root, $"{piece} {n++}", root.TransformPoint(new Vector3(-at[1], 0f, at[0])), yaw - at[3], at[2], at[4], at[5]); }
            Physics.SyncTransforms(); Debug.Log($"[Wreck] 난파선 조각 {n}/{rows.Count}개, 자리 {mid.x:F0}, {mid.z:F0}");
        }

        /// <summary>이야기의 "relay" 자리: 같은 때 떨어진 다른 개척선의 앞머리와 둘레에 흩어진 조각. 앞머리에서 신호 증폭기를 떼어 낸다(STY-0007). 큰 조각을 돌려준다.</summary>
        public static GameObject NearPiece(Vector3 relay)
        {
            Terrain land = Object.FindFirstObjectByType<Terrain>(); GameObject main = land != null && Directory.Exists($"{WeaponAssembler.Gear}/{Set}") ? Piece(Set, NearMain) : null; if (main == null) { Debug.LogWarning($"[Wreck] {NearMain}: 놓을 조각이 없다"); return null; }
            var root = new GameObject(NearName); root.transform.position = new Vector3(relay.x, Height(land, relay), relay.z); (Vector3 seat, float face) = Level(land, main, relay, 205f, 16f, null, Object.FindFirstObjectByType<RPG.World.ShipController>()?.transform.position); Lay(land, main, root.transform, NearMain, seat, face, -1.2f, 6f, 5f); // 살짝 기울어 땅에 박혔다
            var taken = new List<Bounds> { WeaponAssembler.BoundsOf(root.transform.Find(NearMain), null) }; Vector3 heart = taken[0].center;
            int k = 0; foreach (var (piece, turn, far, yaw) in Loose) { GameObject p = Piece(Set, piece); if (p == null) continue; (Vector3 at, float to) = Level(land, p, heart + Quaternion.Euler(0f, turn, 0f) * Vector3.forward * far, yaw, 16f, taken); Lay(land, p, root.transform, $"{piece} {k}", at, to, -0.15f, 0f, 0f); taken.Add(WeaponAssembler.BoundsOf(root.transform.Find($"{piece} {k++}"), null)); }
            Physics.SyncTransforms(); return root.transform.Find(NearMain).gameObject;
        }

        // ---------- 놓기 ----------
        private static float Height(Terrain land, Vector3 p) => land.SampleHeight(p) + land.transform.position.y;

        /// <summary>둘레(reach) 안에서 조각의 밑넓이가 가장 고르게 땅에 닿는 자리와 방향. 절벽 끝에 걸쳐 뜨지 않게 한다. 이미 놓인 조각(taken)과 2m 안으로 겹치는 곳은 피한다.</summary>
        private static (Vector3 at, float yaw) Level(Terrain land, GameObject prefab, Vector3 near, float yaw, float reach, List<Bounds> taken, Vector3? from = null)
        {
            var probe = (GameObject)PrefabUtility.InstantiatePrefab(prefab); probe.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity); Bounds b = WeaponAssembler.BoundsOf(probe.transform, probe.transform); Object.DestroyImmediate(probe); float best = float.MaxValue, face = yaw, gap = 0f; Vector3 found = near;
            for (float dx = -reach; dx <= reach; dx += 2f) for (float dz = -reach; dz <= reach; dz += 2f) for (float turn = 0f; turn < 360f; turn += 15f)
            {
                Vector3 at = near + new Vector3(dx, 0f, dz); float away = new Vector2(dx, dz).magnitude; if (away > reach) continue; Quaternion q = Quaternion.Euler(0f, yaw + turn, 0f); Vector3 mid = at + q * b.center; float wide = new Vector2(b.extents.x, b.extents.z).magnitude + 2f; if (taken != null && taken.Any(t => t.SqrDistance(new Vector3(mid.x, t.center.y, mid.z)) < wide * wide)) continue; float low = float.MaxValue, high = float.MinValue;
                for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) { float h = Height(land, at + q * new Vector3(b.center.x + b.extents.x * i * .55f, 0f, b.center.z + b.extents.z * j * .55f)); low = Mathf.Min(low, h); high = Mathf.Max(high, h); }
                float cost = high - low + away * .03f + Cliffs(land, mid, wide, from) * 20f; if (cost < best) { best = cost; found = at; face = yaw + turn; gap = high - low; }
            }
            if (best == float.MaxValue) Debug.LogWarning($"[Wreck] {prefab.name}: 겹치지 않는 자리가 없다");
            Debug.Log($"[Wreck] {prefab.name}: 크기 {b.size.x:F1}x{b.size.z:F1}m, {Vector3.Distance(near, found):F0}m 옮겨 앉힘, 밑 땅의 높낮이 {gap:F1}m"); return (found, face);
        }

        /// <summary>배 쪽(from)에서 곧장 다가올 때 걸어 오를 수 없는 곳(1m에 42도 넘는 높낮이)의 수. 사람은 배에서 걸어오므로 그쪽이 절벽이면 안 된다.</summary>
        private static int Cliffs(Terrain land, Vector3 mid, float wide, Vector3? from)
        {
            if (from == null) return 0; Vector3 way = from.Value - mid; way.y = 0f; way.Normalize(); Vector3 side = new Vector3(way.z, 0f, -way.x); int bad = 0;
            for (float s = -1f; s <= 1f; s++) { float was = Height(land, mid + side * s); for (float d = 1f; d <= wide + 8f; d++) { float h = Height(land, mid + side * s + way * d); if (Mathf.Abs(h - was) > .9f) bad++; was = h; } } return bad;
        }

        /// <summary>조각 하나를 땅에 앉힌다. 넓이 안의 땅 높이를 재어 가운데 값에 놓고, 비탈의 절반만큼 눕힌다. 그 자리의 나무는 쓰러져 없다.</summary>
        private static void Lay(Terrain land, GameObject prefab, Transform parent, string name, Vector3 at, float yaw, float up, float roll, float pitch)
        {
            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, parent); go.name = name; Quaternion turn = Quaternion.Euler(0f, yaw, 0f); go.transform.SetPositionAndRotation(at, turn); Bounds b = WeaponAssembler.BoundsOf(go.transform, go.transform); var ys = new List<float>(); float hx = b.extents.x * .8f, hz = b.extents.z * .8f;
            Vector3 Under(float x, float z) { Vector3 p = at + turn * new Vector3(b.center.x + x * hx, 0f, b.center.z + z * hz); p.y = Height(land, p); ys.Add(p.y); return p; }
            Vector3 e = Under(1f, 0f) - Under(-1f, 0f), n = Under(0f, 1f) - Under(0f, -1f); Under(0f, 0f); Vector3 slope = Vector3.Slerp(Vector3.up, Vector3.Cross(n, e).normalized, .5f); ys.Sort(); at.y = ys[2] + up;
            go.transform.SetPositionAndRotation(at, Quaternion.FromToRotation(Vector3.up, slope) * turn * Quaternion.AngleAxis(pitch, Vector3.right) * Quaternion.AngleAxis(-roll, Vector3.forward)); Clear(land, new[] { WeaponAssembler.BoundsOf(go.transform, null) });
        }

        private static void Clear(Terrain land, Bounds[] boxes)
        {
            TerrainData d = land.terrainData; Vector3 zero = land.transform.position, size = d.size; TreeInstance[] all = d.treeInstances; TreeInstance[] left = all.Where(t => { float x = t.position.x * size.x + zero.x, z = t.position.z * size.z + zero.z; return !boxes.Any(b => x > b.min.x - 1f && x < b.max.x + 1f && z > b.min.z - 1f && z < b.max.z + 1f); }).ToArray(); if (left.Length != all.Length) d.SetTreeInstances(left, false);
        }

        /// <summary>자리 둘레에서 배치 전체가 가장 평평하게 놓이는 가운데와 방향. 물과 길은 피한다.</summary>
        private static (Vector3 at, float yaw) Flat(Terrain land, Vector3 near, List<(string piece, float[] at)> rows, float[] crash)
        {
            float first = crash != null && crash.Length > 1 ? Mathf.Atan2(crash[0], crash[1]) * Mathf.Rad2Deg : 0f, best = float.MaxValue, yaw = first; Vector3 found = near; float edge = land.terrainData.size.x;
            for (float dx = -70f; dx <= 70f; dx += 14f) for (float dz = -70f; dz <= 70f; dz += 14f) foreach (float turn in new[] { 0f, 180f, 25f, -25f, 60f, -60f, 90f })
            {
                Vector3 at = near + new Vector3(dx, 0f, dz); Quaternion q = Quaternion.Euler(0f, first + turn, 0f); float low = float.MaxValue, high = float.MinValue, bad = new Vector2(dx, dz).magnitude * .03f + Mathf.Abs(turn) * .01f;
                foreach (var (_, r) in rows) for (int s = -1; s <= 1; s++) { Vector3 p = at + q * new Vector3(-r[1], 0f, r[0] + s * 11f); if (p.x < 30f || p.z < 30f || p.x > edge - 30f || p.z > edge - 30f) { bad += 1000f; continue; } float y = Height(land, p); low = Mathf.Min(low, y); high = Mathf.Max(high, y); if (y < 200f) bad += 40f; if (FloraPlanter.Road(p.x, p.z) < 9f) bad += 25f; }
                float score = bad + high - low; if (score < best) { best = score; found = at; yaw = first + turn; }
            }
            found.y = Height(land, found); return (found, yaw);
        }

        // ---------- 조각 ----------
        /// <summary>세트의 배치 정보. 숫자는 여섯 칸으로 채운다.</summary>
        internal static List<(string piece, float[] at)> Rows(string dir, string layout)
        {
            var list = new List<(string, float[])>(); string path = $"{dir}/{Path.GetFileName(dir)}.motion.json"; if (!File.Exists(path)) return list; var json = (Dictionary<string, object>)MachineCatalog.Json.Read(File.ReadAllText(path));
            if (!json.TryGetValue("layouts", out object l) || !((Dictionary<string, object>)l).TryGetValue(layout, out object rows)) return list;
            foreach (List<object> r in ((List<object>)rows).Cast<List<object>>()) { var at = new float[6]; for (int i = 1; i < r.Count && i < 7; i++) at[i - 1] = Convert.ToSingle(r[i], CultureInfo.InvariantCulture); list.Add(((string)r[0], at)); } return list;
        }

        /// <summary>조각에 먼 거리 모형과 충돌 모양을 붙인 프리팹. {세트}/placed에 저장한다. COL_이 없는 조각은 본래 충돌체를 그대로 쓴다.</summary>
        internal static GameObject Piece(string set, string name, string save = null)
        {
            string dir = $"{WeaponAssembler.Gear}/{set}", to = save ?? $"{dir}/placed/{name}.prefab", lod = $"{dir}/{Path.GetFileName(dir)}_lod.fbx"; GameObject from = new[] { "machines", "prefabs" }.Select(d => AssetDatabase.LoadAssetAtPath<GameObject>($"{dir}/{d}/{name}.prefab")).FirstOrDefault(p => p != null); if (from == null) { Debug.LogWarning($"[Wreck] {set}: {name} 조각이 없다"); return null; }
            var had = AssetDatabase.LoadAssetAtPath<GameObject>(to); if (had != null && File.GetLastWriteTimeUtc(to) > new[] { AssetDatabase.GetAssetPath(from), lod, "Assets/Scripts/Editor/WreckPlacer.cs" }.Where(File.Exists).Max(File.GetLastWriteTimeUtc)) return had;
            Directory.CreateDirectory(Path.GetDirectoryName(to)); var go = (GameObject)PrefabUtility.InstantiatePrefab(from); PrefabUtility.UnpackPrefabInstance(go, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction); go.name = name;
            try { foreach (Machine m in go.GetComponentsInChildren<Machine>(true)) Object.DestroyImmediate(m); Levels(go, lod, new[] { "_LOD1", "_LOD2" }, new[] { .32f, .09f, .008f }, true); return PrefabUtility.SaveAsPrefabAsset(go, to); }
            finally { Object.DestroyImmediate(go); }
        }

        /// <summary>
        /// 다른 fbx의 같은 이름 조각을 먼 거리 모형으로 붙인다. ends = 이름 끝("" 이면 같은 이름). screen = 각 단계가 끝나는 화면 높이 비율(단계 수 + 1).
        /// COL_이름이 있으면 그 조각의 충돌체를 바꾼다. 붙인 단계 수를 돌려준다.
        /// </summary>
        internal static int Levels(GameObject root, string fbx, string[] ends, float[] screen, bool shapes)
        {
            Renderer[] near = root.GetComponentsInChildren<MeshRenderer>(true); var levels = new List<Renderer[]> { near }; GameObject far = File.Exists(fbx) ? WeaponAssembler.Spawn(fbx) : null;
            if (far != null)
                try
                {
                    var by = new Dictionary<string, MeshFilter>(); foreach (MeshFilter f in far.GetComponentsInChildren<MeshFilter>(true)) by[f.name] = f;
                    foreach (string end in ends)
                    {
                        var made = new List<Renderer>(); foreach (Renderer r in near)
                        {
                            if (!by.TryGetValue(r.name + end, out MeshFilter f) || f.sharedMesh == null) continue; var g = new GameObject(r.name + (end == "" ? "_LOD1" : end)); g.transform.SetParent(r.transform, false); g.AddComponent<MeshFilter>().sharedMesh = f.sharedMesh; var m = g.AddComponent<MeshRenderer>(); Material[] own = r.sharedMaterials; m.sharedMaterials = Enumerable.Range(0, Mathf.Max(1, f.sharedMesh.subMeshCount)).Select(i => own[Mathf.Min(i, own.Length - 1)]).ToArray(); made.Add(m);
                        }
                        if (made.Count > 0) levels.Add(made.ToArray());
                    }
                    if (shapes) foreach (Renderer r in near) if (by.TryGetValue("COL_" + r.name, out MeshFilter c) && c.sharedMesh != null) { foreach (Collider old in r.GetComponents<Collider>()) Object.DestroyImmediate(old); r.gameObject.AddComponent<MeshCollider>().sharedMesh = c.sharedMesh; }
                }
                finally { Object.DestroyImmediate(far); }
            foreach (LODGroup g in root.GetComponentsInChildren<LODGroup>(true)) Object.DestroyImmediate(g); var group = root.AddComponent<LODGroup>();
            group.SetLODs(levels.Select((r, i) => new LOD(i == levels.Count - 1 ? screen[screen.Length - 1] : screen[i], r)).ToArray()); group.RecalculateBounds(); return levels.Count - 1;
        }
    }
}
