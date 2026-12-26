using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 추락 현장(LVL-0008)의 물건, 불, 연기와 다른 개척함의 잔해 자리를 놓는다. 자리표는 make_region.py가 지형과 함께 만든 Source~/site.json이다.
    /// 이 행성에 사람이 온 것은 처음이라(STY-0007) 야영지, 무덤, 버려진 물건은 놓지 않는다. 사람 물건은 함께 떨어진 배에서 갓 떨어져 나온 것뿐이다.
    /// 아직 굽지 않은 새 모델(Crash_*)과 난파선 모델(Wreck_MainHull 들)은 없으면 건너뛰고 이름을 알린다. 모델이 들어오면 다시 짓기만 하면 놓인다.
    /// </summary>
    internal static class CrashSite
    {
        [Serializable] private class Item { public string kind, name, tag; public float x, y, z, s; public float[] q; }
        [Serializable] private class Effect { public string kind, name; public float x, y, z, size; }
        private const bool Fused = false; // 녹은 모래 자국: 셰이더(FusedSand)를 따로 시험해 통과한 뒤 켠다
        [Serializable] private class Decal { public float x, z, size, yaw; }
        [Serializable] private class Slot { public string name, note; public float x, z, radius, yaw, smoke; }
        [Serializable] private class Site { public float yaw; public Item[] items; public Effect[] fx; public Slot[] slots; public Decal[] decals; }

        private const string CrashDir = "Assets/World/Props/crash", FloraDir = WeaponAssembler.Gear + "/flora";

        public static void Place(Vector3 mine)
        {
            var site = JsonUtility.FromJson<Site>(File.ReadAllText("Assets/World/Region01/Source~/site.json")); Transform root = new GameObject("Crash Site").transform; var absent = new SortedDictionary<string, int>(); int made = 0;
            Transform things = Group("Things", root), fires = Group("Smoke and Fire", root), wrecks = Group("Other Ships", root);
            foreach (Item i in site.items)
            {
                GameObject prefab = Prefab(i); if (prefab == null) { absent[i.name] = absent.TryGetValue(i.name, out int n) ? n + 1 : 1; continue; }
                var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, things); go.transform.SetPositionAndRotation(new Vector3(i.x, RegionBuilder.Ground(i.x, i.z) + i.y, i.z), new Quaternion(i.q[0], i.q[1], i.q[2], i.q[3])); go.transform.localScale = prefab.transform.localScale * i.s;
                if (i.kind == "plant" && i.tag == "burnt") Char(go); made++;
            }
            Vector3 zero = new Vector3(RegionBuilder.At("base").x, RegionBuilder.Belly + 2.7f, RegionBuilder.At("base").z); // 땅에 맞춰 만든 것의 원점(crash_site.py의 Z0). FBX가 (x, y, z)를 (-x, z, -y)로 옮겨 놓아 반 바퀴 돌려야 세계 축과 맞는다
            foreach (string fitted in new[] { "Crash_Cable" }) { GameObject p = Load($"{CrashDir}/site/{fitted}.prefab"); if (p == null) { absent[fitted] = 1; continue; } ((GameObject)PrefabUtility.InstantiatePrefab(p, things)).transform.SetPositionAndRotation(zero, Quaternion.Euler(0f, 180f, 0f)); made++; }
            foreach (Effect e in site.fx)
            {
                var at = new Vector3(e.x, RegionBuilder.Ground(e.x, e.z) + e.y, e.z);
                if (e.kind == "fire") { var g = new GameObject($"Fire {e.name}"); g.transform.SetParent(fires, false); g.transform.position = at; g.AddComponent<RPG.World.WreckFire>().radius = Mathf.Clamp(e.size, .6f, 1.5f); } else if (e.kind == "column") Column($"Smoke Column {e.name}", at, e.size, fires); else Dust($"Dust {e.name}", at, e.size, fires);
            }
            if (site.decals != null && Fused) foreach (Decal d in site.decals) CrashKit.Fused("Fused Sand", new Vector3(d.x, RegionBuilder.Ground(d.x, d.z), d.z), d.size, d.yaw, things); // 엔진 불길에 녹은 모래
            foreach (Slot s in site.slots) Wreck(s, wrecks, absent);
            Vein(mine, root);
            Debug.Log($"[Region] 추락 현장: 물건 {made}/{site.items.Length + 1}개, 불과 먼지 {site.fx.Length}곳, 다른 배 자리 {site.slots.Length}곳" + (absent.Count > 0 ? $". 모델이 아직 없는 것: {string.Join(", ", absent.Select(a => $"{a.Key} {a.Value}"))}" : ""));
        }

        private static Transform Group(string name, Transform root) { Transform t = new GameObject(name).transform; t.SetParent(root, false); return t; }
        private static GameObject Load(string path) => AssetDatabase.LoadAssetAtPath<GameObject>(path);

        private static GameObject Prefab(Item i) => i.kind switch
        {
            "wreck" => GearCatalog.Piece("field/wreckage", i.name), "rock" => GearCatalog.Piece("field/rocks", i.name), "supply" => GearCatalog.Piece("supply/supplies", i.name),
            "cargo" => ShipAssembler.KitProp(i.name), "plant" => Load($"{FloraDir}/{i.name}/{i.name}.prefab"), _ => Load($"{CrashDir}/site/{i.name}.prefab"),
        };

        /// <summary>
        /// 다른 개척함의 잔해: 난파선 모델이 있으면 놓고, 없으면 자리와 이름만 둔다. 멀리서 보이는 검은 연기 기둥이 길잡이가 된다.
        /// relay 자리의 개척선 조각은 WreckPlacer가 놓는다. 여기서는 놓지 않는다.
        /// </summary>
        private static void Wreck(Slot s, Transform root, SortedDictionary<string, int> absent)
        {
            var at = new Vector3(s.x, RegionBuilder.Ground(s.x, s.z), s.z); Transform slot = new GameObject(s.name).transform; slot.SetParent(root, false); slot.SetPositionAndRotation(at, Quaternion.Euler(0f, s.yaw, 0f));
            GameObject model = Load($"{WeaponAssembler.Gear}/landmarks/wrecks/{s.name}.prefab"); if (s.smoke > 0f && s.name != "Wreck_CargoRow") Column($"Smoke Column {s.name}", at, s.smoke, root, s.name == "Wreck_SternFar");
            if (model != null) { var go = (GameObject)PrefabUtility.InstantiatePrefab(model, slot); go.transform.localPosition = Vector3.zero; go.transform.localRotation = Quaternion.identity; return; }
            absent[s.name] = 1;
        }

        /// <summary>mine 자리: 땅이 갈라져 드러난 자연 광맥. 틈의 두 벽을 따라 광맥이 박히고 바닥에 떨어진 덩어리가 있다. 틈의 모양은 make_region.py가 판다.</summary>
        private static void Vein(Vector3 mine, Transform root)
        {
            Transform g = Group("Natural Vein", root); var r = new System.Random(19); float R(float a, float b) => a + (float)r.NextDouble() * (b - a); var mid = new Vector2(mine.x - 15f, mine.z + 10f); Vector2 along = new Vector2(.5f, .866f), across = new Vector2(.866f, -.5f); string[] kinds = { "Iron", "Copper", "Iron", "Crystal" }; int made = 0;
            for (int i = 0; i < 14; i++)
            {
                bool wall = i < 9; Vector2 q = mid + along * (wall ? -20f + i * 5f + R(-1f, 1f) : R(-18f, 18f)) + across * (wall ? (i % 2 * 2 - 1) * 3.2f : R(-1.2f, 1.2f)); GameObject ore = GearCatalog.Piece("field/ores", $"Ore_{kinds[i % kinds.Length]}{(wall ? "Vein" : "Chunk")}"); if (ore == null) continue;
                Vector2 toward = wall ? -across * (i % 2 * 2 - 1) : across; ((GameObject)PrefabUtility.InstantiatePrefab(ore, g)).transform.SetPositionAndRotation(new Vector3(q.x, RegionBuilder.Ground(q.x, q.y) - .15f, q.y), Quaternion.Euler(0f, Mathf.Atan2(toward.x, toward.y) * Mathf.Rad2Deg + R(-20f, 20f), 0f)); made++;
            }
            Debug.Log($"[Region] 드러난 광맥 {made}개");
        }

        // ---------- 불, 먼지, 연기 ----------
        /// <summary>그을려 죽은 식물: 같은 재질을 어둡게 한 벌씩 만들어 입힌다.</summary>
        private static void Char(GameObject go)
        {
            foreach (MeshRenderer r in go.GetComponentsInChildren<MeshRenderer>(true)) r.sharedMaterials = r.sharedMaterials.Select(m =>
            {
                if (m == null) return m; string path = $"{CrashDir}/M_Burnt_{m.name}.mat"; var done = AssetDatabase.LoadAssetAtPath<Material>(path); if (done != null) return done;
                done = new Material(m); done.SetColor("_BaseColor", new Color(.36f, .33f, .30f)); if (done.HasProperty("_TransStrength")) done.SetFloat("_TransStrength", 0f); AssetDatabase.CreateAsset(done, path); return done;
            }).ToArray();
        }

        private static Material FlameMat()
        {
            string path = $"{CrashDir}/M_Flame.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m != null) return m; m = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit"));
            m.SetTexture("_BaseMap", AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/World/Fx/Tex/fx_flame.png")); m.SetColor("_BaseColor", new Color(5f, 2.1f, .5f, 1f)); m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 2f); m.SetFloat("_SrcBlend", 1f); m.SetFloat("_DstBlend", 1f); m.SetFloat("_ZWrite", 0f);
            m.SetOverrideTag("RenderType", "Transparent"); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent; AssetDatabase.CreateAsset(m, path); return m;
        }

        private static ParticleSystem System_(string name, Vector3 at, Transform root, Material mat, int most)
        {
            var ps = new GameObject(name).AddComponent<ParticleSystem>(); ps.transform.SetParent(root, false); ps.transform.SetPositionAndRotation(at, Quaternion.Euler(-90f, 0f, 0f)); var m = ps.main; m.simulationSpace = ParticleSystemSimulationSpace.World; m.maxParticles = most; m.prewarm = true; m.cullingMode = ParticleSystemCullingMode.PauseAndCatchup;
            var r = ps.GetComponent<ParticleSystemRenderer>(); r.sharedMaterial = mat; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.maxParticleSize = 3f; return ps;
        }

        /// <summary>가라앉는 먼지: 고랑과 흙더미 위에 낮게 깔린다.</summary>
        private static void Dust(string name, Vector3 at, float size, Transform root)
        {
            ParticleSystem ps = System_(name, at, root, RegionBuilder.SmokeMat(), 40); var m = ps.main; m.startLifetime = new ParticleSystem.MinMaxCurve(14f, 22f); m.startSpeed = .12f; m.startSize = new ParticleSystem.MinMaxCurve(size * .45f, size * .85f); m.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f); m.startColor = new Color(.42f, .38f, .34f, .05f);
            var e = ps.emission; e.rateOverTime = 1.8f; var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(size * 1.6f, size * 1.1f, 3f); var f = ps.forceOverLifetime; f.enabled = true; f.space = ParticleSystemSimulationSpace.World; f.x = .02f; f.y = -.006f; f.z = .009f; var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(.25f, 1f, .6f, .9f);
        }

        /// <summary>멀리서 보이는 연기 기둥. 바람 쪽으로 눕고 위로 갈수록 넓고 옅다.</summary>
        internal static void Column(string name, Vector3 at, float power, Transform root, bool thread = false)
        {
            ParticleSystem ps = System_(name, at + Vector3.up * 2f, root, RegionBuilder.SmokeMat(), 150); var m = ps.main; m.startLifetime = new ParticleSystem.MinMaxCurve(42f, 58f); m.startSpeed = new ParticleSystem.MinMaxCurve(3.6f * power, 5f * power); m.startSize = new ParticleSystem.MinMaxCurve(7f * power, 12f * power); m.startRotation = new ParticleSystem.MinMaxCurve(0f, 6.28f); m.startColor = new ParticleSystem.MinMaxGradient(new Color(.030f, .029f, .030f, .72f), new Color(.060f, .057f, .056f, .6f));
            var e = ps.emission; e.rateOverTime = 2.6f; var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = 4f; sh.radius = 3f * power; var f = ps.forceOverLifetime; f.enabled = true; f.space = ParticleSystemSimulationSpace.World; f.x = .16f; f.z = .07f;
            var g = ps.sizeOverLifetime; g.enabled = true; g.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, .6f, 1f, 5.5f)); var ro = ps.rotationOverLifetime; ro.enabled = true; ro.z = new ParticleSystem.MinMaxCurve(-.06f, .06f); var col = ps.colorOverLifetime; col.enabled = true; col.color = Fade(.04f, 1f, .5f, .55f);
            if (!thread) return; // 먼 능선의 길잡이: 안개 색에 반쯤 녹아 바람에 눕는 가는 실 한 줄. 가까운 큰 기둥보다 눈에 덜 띈다
            m.startSize = new ParticleSystem.MinMaxCurve(3.5f * power, 5.5f * power); m.startColor = new ParticleSystem.MinMaxGradient(new Color(.24f, .24f, .25f, .30f), new Color(.32f, .31f, .31f, .22f)); sh.radius = 1f * power; sh.angle = 1.5f; f.x = .26f; f.z = .115f; g.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, .5f, 1f, 3.2f));
        }

        private static Gradient Fade(float rise, float full, float at, float then)
        {
            var g = new Gradient(); g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(full, rise), new GradientAlphaKey(then, at), new GradientAlphaKey(0f, 1f) }); return g;
        }
    }
}
