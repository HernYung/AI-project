using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>첫 지역의 동쪽 끝에 개척지를 세운다. 땅은 tools/world/colony_land.py가 깎아 둔 것을 얹고, 길과 터의 나무·바위·풀을 걷고, 전쟁 단계마다 다른 모습을 놓는다. 지역을 다시 만들면 다시 부른다. 명령줄: ColonySetup.Run</summary>
    public static class ColonySetup
    {
        private const string Src = "Assets/World/Region01/Source~", Gear = "Assets/World/Props/gear/", Hive = "Assets/World/Props/gear/hive/"; private static readonly Vector2 Center = new Vector2(1890f, 950f); private const float Flat = 60f;
        private static Terrain land; private static Transform root, into;

        public static void Run() { EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); Apply(); EditorSceneManager.SaveOpenScenes(); AssetDatabase.SaveAssets(); }

        [MenuItem("RPG/개척지 세우기")]
        public static void Apply()
        {
            land = Terrain.activeTerrain; var old = GameObject.Find("Colony"); if (old != null) Object.DestroyImmediate(old); Shape(); Physics.SyncTransforms();
            root = new GameObject("Colony").transform; root.position = new Vector3(Center.x, Height(Center.x, Center.y), Center.y); var c = root.gameObject.AddComponent<Colony>();
            Transform Point(string n, float x, float z) { var t = new GameObject(n).transform; t.SetParent(root, false); t.localPosition = new Vector3(x, 0.1f, z); return t; }
            c.gate = Point("Gate", -50f, 0f); c.yard = Point("Yard", 0f, 2f); Town(); for (int s = 0; s < 4; s++) { var g = new GameObject($"Stage{s}"); g.transform.SetParent(root, false); into = g.transform; c.stages[s] = g; Stage(s); }
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true)) if (t.GetComponent<MeshRenderer>() != null && t.GetComponentInParent<Animator>() == null && t.GetComponentInParent<RPG.Machines.Machine>() == null && t.GetComponentInParent<Rigidbody>() == null) GameObjectUtility.SetStaticEditorFlags(t.gameObject, StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccludeeStatic);
            EditorSceneManager.MarkSceneDirty(root.gameObject.scene); Debug.Log($"[Colony] 세움: {root.GetComponentsInChildren<Renderer>(true).Length}개, 높이 {root.position.y:F0}m");
        }

        // ---------- 땅 ----------
        private static void Shape()
        {
            TerrainData d = land.terrainData; byte[] raw = File.ReadAllBytes($"{Src}/colony.bin"); var f = new float[raw.Length / 4]; Buffer.BlockCopy(raw, 0, f, 0, raw.Length); int x0 = (int)f[0], z0 = (int)f[1], w = (int)f[2], h = (int)f[3]; var y = new float[h, w]; for (int z = 0, k = 4; z < h; z++) for (int x = 0; x < w; x++, k++) y[z, x] = f[k] / d.size.y;
            float[,] was = d.GetHeights(x0, z0, w, h); float[,] moved = new float[h, w]; for (int z = 0; z < h; z++) for (int x = 0; x < w; x++) moved[z, x] = (y[z, x] - was[z, x]) * d.size.y; d.SetHeights(x0, z0, y);
            Vector3[] way = File.ReadAllLines($"{Src}/colony_road.txt").Where(l => l.Length > 0).Select(l => { string[] s = l.Split(' '); return new Vector3(F(s[0]), F(s[1]), F(s[2])); }).ToArray(); static float F(string s) => float.Parse(s, System.Globalization.CultureInfo.InvariantCulture);
            float Road(float x, float z) { float b = float.MaxValue; foreach (Vector3 p in way) b = Mathf.Min(b, (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z)); return Mathf.Sqrt(b); } float Town(float x, float z) => Vector2.Distance(Center, new Vector2(x, z));
            float Moved(float x, float z) { int i = Mathf.RoundToInt(x) - x0, j = Mathf.RoundToInt(z) - z0; return i < 0 || j < 0 || i >= w || j >= h ? 0f : moved[j, i]; }
            int cut = 0; var keep = new List<TreeInstance>(); foreach (TreeInstance t in d.treeInstances) { float x = t.position.x * d.size.x, z = t.position.z * d.size.z; TreeInstance n = t; if (x > x0 && z > z0 && z < z0 + h) { if (Town(x, z) < Flat + 6f || x < Center.x - 20f && Road(x, z) < 6.5f) { cut++; continue; } n.position.y += Moved(x, z) / d.size.y; } keep.Add(n); } d.SetTreeInstances(keep.ToArray(), false);
            int s2 = d.alphamapResolution, L = d.alphamapLayers, ax = x0 * s2 / (int)d.size.x, az = z0 * s2 / (int)d.size.z, aw = s2 - ax, ah = h * s2 / (int)d.size.z; float cell = d.size.x / s2; float[,,] a = d.GetAlphamaps(ax, az, aw, ah);
            for (int z = 0; z < ah; z++) for (int x = 0; x < aw; x++) { float px = (ax + x + .5f) * cell, pz = (az + z + .5f) * cell, n = Mathf.PerlinNoise(px * .09f, pz * .09f) * 7f, k = Mathf.Max(Mathf.InverseLerp(Flat + 9f, Flat - 9f, Town(px, pz) + n), px < Center.x - 10f ? Mathf.InverseLerp(6.5f, 3f, Road(px, pz) + n * .25f) : 0f); if (k <= 0f) continue; float grit = .35f + .4f * Mathf.PerlinNoise(px * .05f + 9f, pz * .05f); for (int l = 0; l < L; l++) a[z, x, l] = a[z, x, l] * (1f - k) + (l == 6 ? k * (1f - grit) : l == 4 ? k * grit : 0f); }
            d.SetAlphamaps(ax, az, a); int dr = d.detailResolution, dx = x0 * dr / (int)d.size.x, dz = z0 * dr / (int)d.size.z, dw = dr - dx, dh = h * dr / (int)d.size.z; float dc = d.size.x / dr; for (int l = 0; l < d.detailPrototypes.Length; l++) { int[,] m = d.GetDetailLayer(dx, dz, dw, dh, l); for (int z = 0; z < dh; z++) for (int x = 0; x < dw; x++) if (m[z, x] > 0) { float px = (dx + x) * dc, pz = (dz + z) * dc; if (Town(px, pz) < Flat + 3f || px < Center.x - 20f && Road(px, pz) < 4.5f) m[z, x] = 0; } d.SetDetailLayer(dx, dz, l, m); }
            foreach (StoneField q in Object.FindObjectsByType<StoneField>(FindObjectsSortMode.None)) Debug.Log($"[Colony] 잔돌 {q.name}은 추락 자리에만 있다"); EditorUtility.SetDirty(d); Debug.Log($"[Colony] 땅: 나무·바위 {cut}개를 걷었다, 길 {way.Length}점");
        }
        private static float Height(float x, float z) => land.SampleHeight(new Vector3(x, 0f, z)) + land.transform.position.y;

        // ---------- 놓기 ----------
        /// <summary>터 가운데에서 동쪽·북쪽(m), 도는 각. 바닥이 땅에 닿게 앉힌다.</summary>
        private static GameObject Put(string path, float x, float z, float turn = 0f, float sink = 0.04f, float lean = 0f, float size = 1f)
        {
            string file = (path.StartsWith("Assets") ? path : Gear + path) + ".prefab"; var p = AssetDatabase.LoadAssetAtPath<GameObject>(file); if (p == null) { Debug.LogError("[Colony] 없음: " + file); return null; }
            var g = (GameObject)PrefabUtility.InstantiatePrefab(p, into != null ? into : root); g.transform.localScale *= size; float wx = Center.x + x, wz = Center.y + z; g.transform.SetPositionAndRotation(new Vector3(wx, 0f, wz), Quaternion.Euler(lean, turn, 0f)); bool any = false; Bounds b = default; foreach (Renderer r in g.GetComponentsInChildren<Renderer>()) { if (r is ParticleSystemRenderer) continue; if (any) b.Encapsulate(r.bounds); else { b = r.bounds; any = true; } }
            g.transform.position += Vector3.up * (Height(wx, wz) - (any ? b.min.y : 0f) - sink); return g;
        }
        private static GameObject B(string name, float x, float z, float turn = 0f) { GameObject g = Put($"build/{name}/machines/{name}", x, z, turn); if (g != null && into == null) { Bounds b = new Bounds(g.transform.position, Vector3.zero); foreach (Renderer r in g.GetComponentsInChildren<Renderer>()) b.Encapsulate(r.bounds); Debug.Log($"[Colony] {name}: {b.size:F1}m"); } return g; }
        private static void Fire(float x, float z, float r, float up = 0.2f) { var g = new GameObject("Fire"); g.transform.SetParent(into, false); g.transform.localPosition = new Vector3(x, Height(Center.x + x, Center.y + z) - root.position.y + up, z); g.AddComponent<WreckFire>().radius = r; }

        /// <summary>언제나 있는 것: 건물, 배, 울타리.</summary>
        private static void Town()
        {
            into = null; B("bld_command", 4f, 27f, 180f); B("bld_comm_tower", 27f, 32f); B("bld_barracks", -24f, 24f, 180f); B("bld_barracks", -24f, -24f); B("bld_greenhouse", 2f, -29f); B("bld_workshop", 34f, 8f, 270f); B("bld_reactor", 43f, 27f, 225f);
            Put("base/landing_pad/prefabs/landing_pad", 30f, -24f); Put("base/solar_array/prefabs/solar_array", -6f, 46f); Put("base/solar_array/prefabs/solar_array", 8f, 46f); Put("base/water_condenser/prefabs/water_condenser", -12f, -38f); Put("base/storage_crate_large/prefabs/storage_crate_large", 20f, 14f, 12f); Put("base/storage_crate_large/prefabs/storage_crate_large", 22.5f, 10f, 95f);
            const string F = "build/kit_barrier/machines/Fence_4m"; const float R = 54f; int n = Mathf.RoundToInt(2f * Mathf.PI * R / 4.05f); // 둥근 울타리, 서쪽은 문
            for (int k = 0; k < n; k++) { float a = k * 360f / n; if (Mathf.Abs(Mathf.DeltaAngle(a, 270f)) < 7f) continue; float r = a * Mathf.Deg2Rad; Put(F, Mathf.Sin(r) * R, Mathf.Cos(r) * R, a); }
            B("bld_watchtower", -47f, 13f, 270f); B("bld_bunker", -44f, -13f, 270f);
        }

        /// <summary>단계마다 다른 것. 0 평온, 1 교전, 2 포위, 3 괴멸.</summary>
        private static void Stage(int s)
        {
            if (s < 3) { foreach (var (x, z) in new[] { (-36f, 8f), (-14f, 12f), (14f, -12f), (24f, 24f) }) Put("base/light_mast/prefabs/light_mast", x, z); }
            string gun = "base/turret_gauss/machines/turret_gauss"; if (s < 3) Put(gun, -46f, 27f, 290f); if (s < 2) Put(gun, -46f, -27f, 250f); if (s == 0) { Put(gun, 44f, -32f, 120f); Put("vehicles/hover_bike/machines/hover_bike", -18f, -7f, 60f); Put("base/shield_generator/machines/shield_generator", 14f, 3f); }
            if (s < 2) { Put("vehicles/dropship/machines/dropship", 30f, -24f, 300f, -0.6f); Put("vehicles/hauler/machines/hauler", -12f, -13f, 75f); } else Put("vehicles/dropship_wreck/machines/dropship_wreck", 30f, -24f, 300f);
            if (s == 1 || s == 2) { for (int k = 0; k < 4; k++) Put("build/kit_barrier/machines/Sandbag_4m", -38f, -9f + k * 6f, 90f); Put("field/wreckage/prefabs/Wreck_HullA", -58f, 9f, 40f); Put("field/wreckage/prefabs/Wreck_Crate", -33f, 14f, 20f); Put("field/wreckage/prefabs/Wreck_FrameA", -40f, -30f, 110f); Fire(-57f, 10f, 0.8f); }
            if (s == 1) { Put("base/mortar_auto/machines/mortar_auto", -12f, 3f, 270f); }
            if (s >= 2) { Put("vehicles/hauler_wreck/machines/hauler_wreck", -16f, -12f, 130f); Put("field/wreckage/prefabs/Wreck_HullB", 12f, -18f, 200f); Put("field/wreckage/prefabs/Wreck_Pipes", 30f, 2f, 70f); Put("field/wreckage/prefabs/Wreck_Door", -19f, 15f, 30f); }
            if (s == 2) { Fire(-16f, -11f, 1.3f, 0.8f); Fire(4f, -24f, 1f); for (int k = 0; k < 3; k++) Put("build/kit_barrier/machines/Barrier_4m", -3f + k * 5f, 15f, 0f); }
            if (s == 3)
            {
                var rnd = new System.Random(7); float R(float a, float b) => a + (float)rnd.NextDouble() * (b - a); for (int k = 0; k < 26; k++) { float a = R(0f, 6.28f), d = R(6f, 46f); Put(Hive + (k % 3 == 0 ? "hive_creep/machines/hive_creep_large" : k % 3 == 1 ? "hive_creep/machines/hive_creep_strip" : "hive_creep/machines/hive_creep_small"), Mathf.Sin(a) * d, Mathf.Cos(a) * d, R(0f, 360f), 0.06f); }
                for (int k = 0; k < 9; k++) { float a = R(0f, 6.28f), d = R(12f, 34f); Put(Hive + "hive_egg/machines/hive_egg_husk", Mathf.Sin(a) * d, Mathf.Cos(a) * d, R(0f, 360f)); } foreach (var (x, z) in new[] { (22f, -14f), (-12f, 34f), (38f, 16f) }) Put(Hive + "hive_inner/machines/hive_pod_light", x, z, 40f * x);
                GameObject log = Put("living/living_office/machines/Radio", 4f, 13.2f, 180f); Meet(log != null ? log.transform.position + Vector3.up * 0.4f : root.position, "마지막 기록을 듣는다", 0.9f); return;
            }
            // 사람: 마당의 통신 담당, 문을 지키는 사람, 일하는 사람. 모두 헬멧을 쓴 우주복 차림이다
            var all = new List<(float x, float z, float turn, int who)> { (1f, 9f, 200f, 2), (-41f, 4.5f, 265f, 3) }; if (s < 2) { all.Add((-41f, -5f, 280f, 1)); all.Add((8f, 15f, 140f, 4)); } if (s == 2) { all.Add((6f, 16f, 250f, 1)); all.Add((-4f, 17f, 170f, 4)); } if (s == 0) { all.Add((9.4f, 14.2f, 300f, 3)); all.Add((-15f, -9f, 20f, 1)); all.Add((20f, -14f, 330f, 2)); }
            string[] says = s == 0 ? new[] { "포탑은 규정이라 세웠습니다. 쏜 적은 없어요.", "울타리 밖에 선 것들 말입니까. 며칠째 저러고 있습니다.", "하역이 끝나면 온실부터 봅니다. 상추가 올라왔어요.", "정말 혼자 걸어왔습니까.", "커피 한 잔 하겠습니까. 아껴 둔 겁니다.", "총을 그렇게 들고 다니지 않아도 됩니다. 여기는 안전해요." } : s == 1 ? new[] { "서쪽을 보고 있습니다. 늘 서쪽에서 와요.", "탄은 창고에 있습니다. 쓴 만큼 적어 주세요.", "어젯밤엔 잠을 잤습니다. 그 정도면 좋은 날입니다." } : new[] { "문은 제가 봅니다. 쉬세요.", "이 동만은 안 됩니다.", "몇 명 남았냐고요. 보이는 대로입니다." };
            int spoke = 0; bool first = true; foreach (var p in all) { var g = new GameObject("Colonist"); g.transform.SetParent(into, false); g.transform.SetPositionAndRotation(new Vector3(Center.x + p.x, Height(Center.x + p.x, Center.y + p.z), Center.y + p.z), Quaternion.Euler(0f, p.turn, 0f)); var c = g.AddComponent<CrewIdle>(); c.number = p.who; c.suited = true; var b = g.AddComponent<CapsuleCollider>(); b.center = Vector3.up * 0.9f; b.height = 1.8f; b.radius = 0.35f; if (first) g.AddComponent<ColonyMeet>(); else g.AddComponent<ColonyFolk>().line = says[spoke++ % says.Length]; first = false; }
        }
        private static void Meet(Vector3 at, string prompt, float r) { var g = new GameObject("Record"); g.transform.SetParent(into, false); g.transform.position = at; var c = g.AddComponent<SphereCollider>(); c.radius = r; g.AddComponent<ColonyMeet>().prompt = prompt; }
    }
}
