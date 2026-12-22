using System;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 열려 있는 첫 지역에 하루·날씨·캠프 안개를 단다: 하늘 물체, 방마다의 실내 상자(비침 상자를 그대로 쓴다), 배와 거주 모듈의 투광등, 등대 불빛.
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
            ("base", "불시착 지점", 250f, true), ("farm", "버려진 농장", 190f, false), ("mine", "광산", 230f, false), ("relay", "중계탑", 230f, false), ("jungle", "외계 정글", 260f, false),
            ("gate", "관문", 240f, false), ("wreck", "잔해", 260f, false), ("nest", "둥지", 230f, false), ("spire", "첨탑", 320f, false),
        };

        [MenuItem("RPG/하늘과 날씨 달기")]
        public static void Apply()
        {
            var old = GameObject.Find("Sky and Weather"); if (old != null) UnityEngine.Object.DestroyImmediate(old);
            if (AssetDatabase.LoadAssetAtPath<SkyData>(DataPath) == null) AssetDatabase.CreateAsset(ScriptableObject.CreateInstance<SkyData>(), DataPath); var data = AssetDatabase.LoadAssetAtPath<SkyData>(DataPath);
            var info = JsonUtility.FromJson<Region>(File.ReadAllText("Assets/World/Region01/Source~/region.json")); Terrain land = Terrain.activeTerrain; Physics.SyncTransforms();
            Vector3 At(string n) { Site s = info.sites.First(q => q.name == n); var p = new Vector3(s.x, 0f, s.z); if (land != null) p.y = land.SampleHeight(p) + land.transform.position.y; return p; }

            var go = new GameObject("Sky and Weather"); var day = go.AddComponent<DayCycle>(); day.data = data; day.sun = RenderSettings.sun; var weather = go.AddComponent<Weather>(); weather.data = data; weather.jungleCenter = At("jungle"); weather.jungleRadius = 260f;
            var fog = go.AddComponent<CampFog>(); fog.mapSize = info.size; fog.floor = At("base").y + 6f; fog.areas = Zones.Select(z => new CampFog.Area { id = z.id, displayName = z.name, radius = z.radius, open = z.open, center = At(z.id) }).ToArray();

            Material lamp = Glow("M_LampGlow", new Color(5f, 4.1f, 3f), new Vector4(0.32f, 0.0012f, 0f, 1f)), beacon = Glow("M_Beacon", new Color(7f, 0.9f, 0.35f), new Vector4(0.9f, 0.0065f, 0.45f, 0.35f));
            var ship = UnityEngine.Object.FindFirstObjectByType<ShipController>(); int lamps = 0;
            if (ship != null)
            {
                foreach (ReflectionProbe p in ship.GetComponentsInChildren<ReflectionProbe>(true)) // 방의 비침 상자 = 실내 상자. 벽 두께만큼 넓혀 이어 붙인다
                {
                    if (!p.TryGetComponent(out Indoor room)) room = p.gameObject.AddComponent<Indoor>(); bool under = p.name.EndsWith("Under"); room.center = p.center; room.size = p.size + (under ? Vector3.zero : Vector3.one * 0.5f); room.blocksFog = !under;
                }
                day.outdoorProbes = ship.GetComponentsInChildren<ReflectionProbe>(true).Where(p => p.name.EndsWith("Under")).ToArray();
                foreach (NightLight n in ship.GetComponentsInChildren<NightLight>(true)) UnityEngine.Object.DestroyImmediate(n.gameObject);
                Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
                foreach (float y in new[] { -20f, -2f, 14f }) foreach (float side in new[] { -1f, 1f }) Flood(ship.transform, S(side * 40f, y, 9.5f), S(0f, y, 9.5f), S(side * 26f, y, 0f), 130f, 36f, 95f); // 배 양옆 벽에서 땅으로
                Flood(ship.transform, S(0f, 50f, 9f), S(0f, 0f, 9f), S(0f, 44f, 0f), 130f, 40f, 90f); Flood(ship.transform, S(0f, -4f, 0.6f), S(0f, -4f, 8f), S(0f, -13f, 0f), 45f, 20f, 120f); // 뱃머리, 램프 위
                if (ship.hab != null) { Transform h = ship.hab.transform; Flood(h, h.TransformPoint(new Vector3(0f, 5.2f, -14f)), h.TransformPoint(new Vector3(0f, 5.2f, 0f)), h.TransformPoint(new Vector3(0f, 0f, -11f)), 40f, 20f, 110f); } // 거주 모듈 문 앞
                Bounds hull = Box(ship.gameObject); Beacon("Ship Beacon", new Vector3(ship.transform.position.x, hull.max.y + 0.5f, ship.transform.position.z), 0.45f, ship.transform);
            }
            Transform mast = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsSortMode.None).FirstOrDefault(t => t.name.StartsWith("RelayTower")); Vector3 top = At("relay") + Vector3.up * 20f; if (mast != null) { Bounds b = Box(mast.gameObject); top = new Vector3(b.center.x, b.max.y + 0.4f, b.center.z); }
            Beacon("Relay Beacon", top, 1f, go.transform); // 안개 너머로 비쳐 길잡이가 된다(LVL-0005)
            Debug.Log($"[Sky] 구역 {fog.areas.Length}, 투광등 {lamps}, 중계탑 불빛 높이 {top.y - At("relay").y:F0}m"); return;

            // 벽에 다는 등: from에서 toward로 재어 처음 닿는 벽에 붙이고 look을 비춘다
            void Flood(Transform parent, Vector3 from, Vector3 toward, Vector3 look, float power, float range, float angle)
            {
                Vector3 d = toward - from; Vector3 at = Physics.Raycast(from, d.normalized, out RaycastHit hit, d.magnitude) ? hit.point + hit.normal * 0.35f : from + d * 0.7f;
                var g = new GameObject($"Flood {lamps++}"); g.transform.SetParent(parent, true); g.transform.SetPositionAndRotation(at, Quaternion.LookRotation(look - at));
                var l = g.AddComponent<Light>(); l.type = LightType.Spot; l.color = new Color(1f, 0.88f, 0.72f); l.intensity = power; l.range = range; l.spotAngle = angle; l.innerSpotAngle = angle * 0.35f; l.shadows = LightShadows.None; l.enabled = false;
                var n = g.AddComponent<NightLight>(); n.lamps = new[] { l }; n.glows = new Renderer[] { Board("Glow", at, lamp, g.transform) };
            }
            void Beacon(string name, Vector3 at, float size, Transform parent) { MeshRenderer r = Board(name, at, beacon, parent); r.transform.localScale = Vector3.one * size; r.enabled = true; }
        }

        private static MeshRenderer Board(string name, Vector3 at, Material m, Transform parent)
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Quad); UnityEngine.Object.DestroyImmediate(g.GetComponent<Collider>()); g.name = name; g.transform.SetParent(parent, true); g.transform.position = at;
            var r = g.GetComponent<MeshRenderer>(); r.sharedMaterial = m; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false; r.enabled = false; return r;
        }

        private static Bounds Box(GameObject g) { Renderer[] all = g.GetComponentsInChildren<Renderer>(); Bounds b = all.Length > 0 ? all[0].bounds : new Bounds(g.transform.position, Vector3.one); foreach (Renderer r in all) b.Encapsulate(r.bounds); return b; }

        private static Material Glow(string name, Color color, Vector4 shape)
        {
            string path = $"{Dir}/{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Resources.Load<Shader>("Sky/Glow")); AssetDatabase.CreateAsset(m, path); }
            m.SetColor("_Color", color); m.SetVector("_Shape", shape); EditorUtility.SetDirty(m); return m;
        }
    }
}
