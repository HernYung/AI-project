using System;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 열려 있는 첫 지역에 하루·날씨·캠프 안개를 단다: 하늘 물체, 방마다의 실내 상자(비침 상자를 그대로 쓴다), 배와 거주 모듈의 투광등, 배 꼭대기 불빛.
    /// RegionBuilder.Build가 배를 놓은 뒤 부른다. 편집 중인 화면은 바꾸지 않고(한낮 그대로) 실행할 때부터 시간이 흐른다.
    /// </summary>
    public static class SkySetup
    {
        private const string Dir = "Assets/World/Sky", DataPath = "Assets/Resources/Sky/SkyData.asset";
        [Serializable] private class Site { public string name; public float x, z; }
        [Serializable] private class Region { public float size; public Site[] sites; }
        // 안개 구역: 자리 이름, 보이는 이름, 반지름, 처음부터 걷힘. 무엇으로 걷는지는 정해지지 않았다(LVL-0005)
        private static readonly (string id, string name, float radius, bool open)[] Zones =
        {
            ("base", "추락 지점", 320f, true), ("farm", "흩어진 화물", 190f, false), ("mine", "드러난 광맥", 230f, false), ("relay", "떨어진 개척선 조각", 230f, false), ("jungle", "외계 정글", 260f, false),
            ("gate", "관문", 240f, false), ("wreck", "부러진 개척함", 260f, false), ("nest", "둥지", 230f, false), ("spire", "첨탑", 320f, false),
        };

        [MenuItem("RPG/하늘과 날씨 달기")]
        public static void Apply()
        {
            var old = GameObject.Find("Sky and Weather"); if (old != null) UnityEngine.Object.DestroyImmediate(old);
            if (AssetDatabase.LoadAssetAtPath<SkyData>(DataPath) == null) AssetDatabase.CreateAsset(ScriptableObject.CreateInstance<SkyData>(), DataPath); var data = AssetDatabase.LoadAssetAtPath<SkyData>(DataPath);
            var info = JsonUtility.FromJson<Region>(File.ReadAllText("Assets/World/Region01/Source~/region.json")); Terrain land = Terrain.activeTerrain; Physics.SyncTransforms();
            Vector3 At(string n) { Site s = info.sites.First(q => q.name == n); var p = new Vector3(s.x, 0f, s.z); if (land != null) p.y = land.SampleHeight(p) + land.transform.position.y; if (n == "base" && UnityEngine.Object.FindFirstObjectByType<RPG.World.ShipController>() is { hasSite: true } c) p.y = c.SiteGround; return p; }

            var go = new GameObject("Sky and Weather"); var day = go.AddComponent<DayCycle>(); day.data = data; day.sun = RenderSettings.sun; var weather = go.AddComponent<Weather>(); weather.data = data; weather.jungleCenter = At("jungle"); weather.jungleRadius = 260f;
            var fog = go.AddComponent<CampFog>(); fog.mapSize = info.size; fog.floor = At("base").y + 6f; fog.areas = Zones.Select(z => new CampFog.Area { id = z.id, displayName = z.name, radius = z.radius, open = z.open, center = At(z.id) }).ToArray();

            Material lamp = Glow("M_LampGlow", new Color(5f, 4.1f, 3f), new Vector4(0.32f, 0.0012f, 0f, 1f)), beacon = Glow("M_Beacon", new Color(9f, 0.7f, 0.2f), new Vector4(0.9f, 0.0016f, 0.45f, 0.35f));
            var ship = UnityEngine.Object.FindFirstObjectByType<ShipController>(); int lamps = 0;
            if (ship != null)
            {
                Rooms(ship);
                day.outdoorProbes = ship.GetComponentsInChildren<ReflectionProbe>(true).Where(p => p.name.EndsWith("Under")).ToArray();
                foreach (NightLight n in ship.GetComponentsInChildren<NightLight>(true)) UnityEngine.Object.DestroyImmediate(n.gameObject);
                Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
                foreach (float y in new[] { -20f, -2f, 14f }) foreach (float side in new[] { -1f, 1f }) Flood(ship.transform, S(side * 40f, y, 9.5f), S(0f, y, 9.5f), S(side * 26f, y, 0f), 20f, 22f, 80f); // 배 양옆 벽에서 땅으로
                Flood(ship.transform, S(0f, 50f, 9f), S(0f, 0f, 9f), S(0f, 44f, 0f), 26f, 28f, 70f); Flood(ship.transform, S(0f, -4f, 0.6f), S(0f, -4f, 8f), S(0f, -13f, 0f), 12f, 14f, 100f); // 뱃머리, 램프 위
                if (ship.hab != null) { Transform h = ship.hab.transform; Flood(h, h.TransformPoint(new Vector3(0f, 5.2f, -14f)), h.TransformPoint(new Vector3(0f, 5.2f, 0f)), h.TransformPoint(new Vector3(0f, 0f, -11f)), 16f, 16f, 100f); } // 거주 모듈 문 앞
                Renderer tip = ship.GetComponentsInChildren<MeshRenderer>().Where(r => r.enabled && r.name != "Glow" && r.name != "Ship Beacon").OrderByDescending(r => r.bounds.max.y).First(); Beacon("Ship Beacon", new Vector3(tip.bounds.center.x, tip.bounds.max.y + 0.1f, tip.bounds.center.z), 0.16f, ship.transform); // 가장 높은 안테나 끝. 연기까지 넣어 재면 등이 허공에 떠 산 앞의 분홍 점이 된다
            }
            Debug.Log($"[Sky] 구역 {fog.areas.Length}, 투광등 {lamps}"); return;

            // 벽에 다는 등: from에서 toward로 재어 처음 닿는 벽에 붙이고 look을 비춘다
            void Flood(Transform parent, Vector3 from, Vector3 toward, Vector3 look, float power, float range, float angle)
            {
                Vector3 d = toward - from; Vector3 at = Physics.Raycast(from, d.normalized, out RaycastHit hit, d.magnitude) ? hit.point + hit.normal * 0.35f : from + d * 0.7f;
                var g = new GameObject($"Flood {lamps++}"); g.transform.SetParent(parent, true); g.transform.SetPositionAndRotation(at, Quaternion.LookRotation(look - at));
                var l = g.AddComponent<Light>(); l.type = LightType.Spot; l.color = new Color(1f, 0.93f, 0.83f); l.intensity = power; l.range = range; l.spotAngle = angle; l.innerSpotAngle = angle * 0.35f; l.shadows = LightShadows.None; l.enabled = false;
                var n = g.AddComponent<NightLight>(); n.lamps = new[] { l }; n.glows = new Renderer[] { Board("Glow", at, lamp, g.transform) };
            }
            void Beacon(string name, Vector3 at, float size, Transform parent) { MeshRenderer r = Board(name, at, beacon, parent); r.transform.localScale = Vector3.one * size; r.enabled = true; }
        }

        private static MeshRenderer Board(string name, Vector3 at, Material m, Transform parent)
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Quad); UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>()); g.name = name; g.transform.SetParent(parent, true); g.transform.position = at;
            var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; r.enabled = false; return r;
        }

        /// <summary>방의 비침 상자 = 실내 상자. 벽 두께만큼 넓혀 이어 붙인다. 안개를 막고, 헬멧을 벗을 수 있는 자리가 된다.</summary>
        internal static void Rooms(ShipController ship)
        {
            foreach (ReflectionProbe p in ship.GetComponentsInChildren<ReflectionProbe>(true))
            {
                if (!p.TryGetComponent(out Indoor room)) room = p.gameObject.AddComponent<Indoor>(); bool under = p.name.EndsWith("Under"); room.center = p.center; room.size = p.size + (under ? Vector3.zero : Vector3.one * 0.5f); room.blocksFog = !under;
            }
            // 승강기 통로: 위층과 함교 사이가 방 상자들 틈에 비어 있었다. 우주복 없이 타도 숨 쉰다
            ShipLift lift = ship.GetComponentInChildren<ShipLift>(true); if (lift == null) return; Transform shaft = ship.transform.Find("Lift Air"); if (shaft == null) { shaft = new GameObject("Lift Air").transform; shaft.SetParent(ship.transform, false); }
            if (!shaft.TryGetComponent(out Indoor air)) air = shaft.gameObject.AddComponent<Indoor>(); Vector3 at = ship.transform.InverseTransformPoint(lift.transform.position); float low = ShipAssembler.UpperFloor, high = ShipAssembler.BridgeFloor + 2f; air.center = new Vector3(at.x, (low + high) * .5f, at.z); air.size = new Vector3(2f, high - low, 2f); air.blocksFog = true;
        }

        private static Material Glow(string name, Color color, Vector4 shape)
        {
            string path = $"{Dir}/{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Resources.Load<Shader>("Sky/Glow")); AssetDatabase.CreateAsset(m, path); }
            m.SetColor("_Color", color); m.SetVector("_Shape", shape); EditorUtility.SetDirty(m); return m;
        }
    }
}
