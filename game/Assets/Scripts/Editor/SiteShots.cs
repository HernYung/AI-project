using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>추락 자리를 사람 눈높이에서 찍고, 문 끝과 네 발이 땅에 닿는 자리를 잰다. 사진 폴더는 RPG_SHOTS 아래 site.</summary>
    public static class SiteShots
    {
        [MenuItem("RPG/점검/추락 자리 사진")] public static void Run() => RunIn("SiteShots", "Assets/Scenes/Region01.unity", () => { var o = Object.FindFirstObjectByType<RPG.Story.Opening>(FindObjectsInactive.Include); if (o != null) o.play = false; });

        private static Camera cam; private static RenderTexture hdr, ldr; private static Texture2D page; private static string dir;
        private static float Y(Vector3 p) => Terrain.activeTerrain.SampleHeight(p) + Terrain.activeTerrain.transform.position.y;
        private static Vector3 On(Vector3 p, float up = 1.65f) { p.y = Y(p) + up; return p; }

        /// <summary>안개와 먼지, 그리는 돌은 사람을 따라가므로 사람을 카메라 자리에 세우고 잠시 기다린 뒤 찍는다.</summary>
        private static IEnumerator Shot(string name, Vector3 from, Vector3 look, float fov = 60f)
        {
            string only = System.Environment.GetEnvironmentVariable("RPG_SITE_ONLY"); if (!string.IsNullOrEmpty(only) && !only.Split(',').Any(k => name.StartsWith(k))) yield break; /* 메모리가 모자라 몇 장씩 나눠 찍을 때 */
            Stand(from - Vector3.up * 1.65f); yield return 1.6f; foreach (var r in Man.GetComponentsInChildren<Renderer>()) r.enabled = false; /* 시점이 바뀌면 헬멧과 몸이 다시 켜진다 */ cam.fieldOfView = fov; cam.transform.position = from; cam.transform.LookAt(look); for (int i = 0; i < 4; i++) cam.Render();
            Graphics.Blit(hdr, ldr); RenderTexture.active = ldr; page.ReadPixels(new Rect(0, 0, page.width, page.height), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{name}.jpg", page.EncodeToJPG(90));
        }

        /// <summary>램프를 나와 처음 보는 자리(고정 촬영 자리). 격납고 옆문 문턱 안쪽에 선 사람의 눈에서 경사판이 뻗은 쪽을 수평으로 본다. foot이면 경사판을 다 내려온 땅 위.</summary>
        internal static (Vector3 from, Vector3 look) FirstView(ShipController ship, bool foot = false)
        {
            Vector3 way = Vector3.ProjectOnPlane(ship.transform.right, Vector3.up).normalized, eye = ship.transform.TransformPoint(ShipAssembler.Local(foot ? -16f : -3.3f, ShipAssembler.CargoY, ShipAssembler.LowerFloor));
            eye = foot ? On(eye) : eye + Vector3.up * 1.65f; return (eye, eye + way * 50f);
        }

        internal static IEnumerator Script()
        {
            string to = System.Environment.GetEnvironmentVariable("RPG_SHOTS"); dir = (string.IsNullOrEmpty(to) ? Path.GetFullPath("Temp/Shots") : to) + "/site"; Directory.CreateDirectory(dir);
            int pixels = System.Environment.GetEnvironmentVariable("RPG_SITE") == "covers" ? 2560 : 1600; cam = new GameObject("SiteEye").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.enabled = false; hdr = new RenderTexture(pixels, pixels * 9 / 16, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); ldr = new RenderTexture(pixels, pixels * 9 / 16, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); page = new Texture2D(pixels, pixels * 9 / 16, TextureFormat.RGB24, false); cam.targetTexture = hdr;
            var ship = Object.FindFirstObjectByType<ShipController>(); if (RPG.Creatures.PlayerHealth.I != null) RPG.Creatures.PlayerHealth.I.Invulnerable = true; Man.GetComponent<RPG.Player.FirstPersonController>().enabled = false; foreach (var r in Man.GetComponentsInChildren<Renderer>()) r.enabled = false; foreach (var c in Object.FindObjectsByType<RPG.Creatures.Creature>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            DayCycle.I.speed = 0f; if (Weather.I != null) { Weather.I.data.autoWeather = false; Weather.I.Set(WeatherKind.Clear, true); } yield return 2f;
            Vector3 W(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z)); Vector3 middle = W(0f, 0f, 9f);

            if (System.Environment.GetEnvironmentVariable("RPG_SITE") == "ores") // 채굴지: 배에서 오는 쪽 22m, 가까이 8m
            {
                DayCycle.I.SetHour(10f); yield return 1f;
                foreach (var g in Object.FindObjectsByType<RPG.Items.OreVein>(FindObjectsSortMode.None).Where(v => v.name.StartsWith("Ore_CrystalTrove")).GroupBy(v => v.name.Split(' ')[1]))
                {
                    var big = g.OrderByDescending(v => v.chunks).First(); Vector3 at = big.transform.position, to2 = Vector3.ProjectOnPlane(middle - at, Vector3.up).normalized; Report($"채굴지 {g.Key}", g.Count() >= 5, $"{g.Count()}덩이, 결정 {g.Sum(v => v.chunks)}개, 가장 먼 것 {g.Max(v => Vector3.Distance(v.transform.position, at)):F1}m");
                    yield return Shot($"ore_{g.Key}_far", On(at + to2 * 22f), at + Vector3.up, 60f); yield return Shot($"ore_{g.Key}_near", On(at + Quaternion.Euler(0f, 35f, 0f) * to2 * 9f), at + Vector3.up * .8f, 60f);
                }
                foreach (var w in Object.FindObjectsByType<RPG.Destruction.BreakWall>(FindObjectsSortMode.None).Where(w => w.name.EndsWith("_0"))) { Vector3 at = w.transform.position + Vector3.up, side = -w.transform.forward + w.transform.right * .5f; yield return Shot(w.name, On(w.transform.position + side * 6.5f), at, 60f); CheckKit.Report($"벽 {w.name}", w.Standing > 12, $"조각 {w.Standing}/{w.Total}"); }
                foreach (var pool in Object.FindObjectsByType<RPG.Items.PsiPool>(FindObjectsSortMode.None)) { string n = pool.name.Substring(8); Vector3 at = pool.transform.position, side = Quaternion.Euler(0f, 40f, 0f) * Vector3.forward; yield return Shot($"pool_{n}_far", On(at + side * 9f), at, 60f); yield return Shot($"pool_{n}_near", On(at - side * 3.6f), at, 60f); if (n == "base") { DayCycle.I.SetHour(23f); yield return 1f; yield return Shot("pool_base_night", On(at + side * 6f), at, 60f); DayCycle.I.SetHour(10f); yield return 1f; } }
                yield break;
            }
            if (System.Environment.GetEnvironmentVariable("RPG_SITE") == "covers") // 첫 화면과 불러오는 화면의 풍경 후보. 고른 것을 Resources/UI/Covers에 넣는다
            {
                var info = JsonUtility.FromJson<RegionBuilder.Region>(File.ReadAllText("Assets/World/Region01/Source~/region.json")); Vector3 Place(string n) { var s = info.sites.First(q => q.name == n); return new Vector3(s.x, 0f, s.z); } foreach (var (n, hour, from, look, fov) in Views()) { if (!string.IsNullOrEmpty(System.Environment.GetEnvironmentVariable("RPG_SITE_ONLY")) && !System.Environment.GetEnvironmentVariable("RPG_SITE_ONLY").Split(',').Any(k => ("cover_" + n).StartsWith(k))) continue; DayCycle.I.SetHour(hour); yield return 1f; yield return Shot("cover_" + n, from, look, fov); }
                IEnumerable<(string, float, Vector3, Vector3, float)> Views()
                {
                    foreach (float h in new[] { 6.3f, 18.4f, 23f }) for (int k = 0; k < 4; k++) { Vector3 way = Quaternion.Euler(0f, 45f + k * 90f, 0f) * Vector3.forward; yield return ($"ship_{h:F0}_{k}", h, On(middle + way * 62f, 3f), middle + Vector3.up * 5f, 50f); }
                    foreach (string s in new[] { "spire", "nest", "jungle", "wreck", "mine", "relay", "gate" }) { Vector3 at = Place(s); for (int k = 0; k < 3; k++) { Vector3 way = Quaternion.Euler(0f, 30f + k * 120f, 0f) * Vector3.forward; yield return ($"{s}_{k}", k == 1 ? 18.2f : 7f, On(at + way * (s == "spire" ? 95f : 55f), 3.5f), On(at, s == "spire" ? 10f : 4f), 50f); } }
                    Vector3 west = Quaternion.Euler(0f, 315f, 0f) * Vector3.forward; yield return ("title", 18.25f, On(middle + west * 74f, 2.6f), middle + Vector3.up * 13f + Quaternion.Euler(0f, 90f, 0f) * west * 12f, 42f); // 첫 화면: 배를 오른쪽에 두고 왼쪽은 메뉴 자리로 비운다
                    for (int k = 0; k < 4; k++) { Vector3 at = Place("nest") + new Vector3(-190f, 0f, -60f), way = Quaternion.Euler(0f, k * 90f, 0f) * Vector3.forward; yield return ($"shore_{k}", 18.4f, On(at, 3f), On(at, 3f) + way * 60f + Vector3.up * 4f, 55f); }
                }
                yield break;
            }
            string part = System.Environment.GetEnvironmentVariable("RPG_SITE"); if (part != "late") // 한 번에 다 찍으면 편집기 메모리가 한도를 넘는다: early, late로 나눈다
            {
            // 누운 배: 네 방향, 코 앞 흙더미, 산등성이, 고랑
            foreach (var (n, x, y) in new[] { ("bow", 6f, 58f), ("stern", -8f, -62f), ("left", -48f, 6f), ("right", 48f, 6f) }) yield return Shot("lie_" + n, On(W(x, y, 0f)), middle);
            yield return Shot("mound_side", On(W(-14f, 40f, 0f)), On(W(0f, 32f, 0f), .8f)); yield return Shot("mound_front", On(W(5f, 48f, 0f)), On(W(0f, 32f, 0f), 1f)); yield return Shot("furrow", On(W(3f, -70f, 0f)), On(W(0f, -30f, 0f), 1f)); yield return Shot("furrow_back", On(W(0f, -40f, 0f)), On(W(0f, -110f, 0f), 1f));
            for (int i = 0; i < 4; i++) { Vector3 way = Quaternion.Euler(0f, i * 90f, 0f) * Vector3.forward, at = On(W(0f, 45f, 0f)); yield return Shot("ridge_" + i, at, at + way * 60f + Vector3.up * 6f, 50f); }

            // 현장 불: 배 꼬리 뒤 두 곳을 낮과 밤에
            float noon = DayCycle.I.Hour; foreach (var (n, hour) in new[] { ("day", noon), ("night", 23f) }) { DayCycle.I.SetHour(hour); yield return 1f; int i = 0; foreach (var p in new[] { new Vector3(445.8f, 0f, 555.4f), new Vector3(430.4f, 0f, 554.7f) }) yield return Shot($"fire{i++}_{n}", On(p + Vector3.ProjectOnPlane(p - middle, Vector3.up).normalized * 7f + Vector3.forward * 2f), On(p, .8f), 55f); } DayCycle.I.SetHour(noon); yield return 1f;
            }
            if (part == "early") yield break;

            // 문을 연다: 옆문과 화물 경사판, 거주 모듈
            for (float w = 0f; ship.side.Shut && w < 1f; w += 1f) ship.side.Pad(); if (ship.DoorPhase < 1f && !ship.DoorMoving) ship.ToggleDoor(); ship.StartDeploy(); for (float w = 0f; w < 60f && (ship.DoorMoving || ship.side.Moving || ship.hab.State != HabModule.Stage.Landed || ship.hab.AnchorPhase < 1f); w += 1f) yield return 1f;
            if (!ship.side.IsRamp && ship.side.AtTop) { ship.side.Ride(); yield return 1f; for (float w = 0f; w < 20f && ship.side.Moving; w += 1f) yield return 1f; } ship.hab.ToggleDoor(); yield return 4f;
            Report("거주 모듈이 내려앉았다", ship.hab.State == HabModule.Stage.Landed, $"자리 {ship.hab.transform.position}"); Tip("화물 경사판", ship.rampSlides.Length > 0 ? ship.rampSlides[^1] : ship.ramp); Tip(ship.side.IsRamp ? "옆문 경사판" : "승강판", ship.side.IsRamp && ship.side.slides.Length > 0 ? ship.side.slides[^1] : ship.side.plate); Tip("거주 모듈 발판", ship.hab.ext1);
            { float was = DayCycle.I.Hour, wide = Man.GetComponentInChildren<Camera>().fieldOfView; foreach (var (n, foot) in new[] { ("first_out", false), ("first_foot", true) }) { var (from, look) = FirstView(ship, foot); Debug.Log($"[Site] {n}: 눈 {from:F2}, 보는 쪽 {(look - from).normalized:F3}, 화각 {wide:F0}, {was:F1}시"); yield return Shot(n, from, look, wide); } }
            Vector3 cargo = Middle(ship.rampSlides.Length > 0 ? ship.rampSlides[^1] : ship.ramp), plate = Middle(ship.side.plate), hab = ship.hab.transform.position;
            foreach (var (n, p) in new[] { ("cargo", cargo), ("plate", plate) }) { Vector3 o = Vector3.ProjectOnPlane(p - middle, Vector3.up).normalized, side = Vector3.Cross(Vector3.up, o); yield return Shot(n + "_front", On(p + o * 7f), p); yield return Shot(n + "_side", On(p + o * 2f + side * 6f), p); }
            for (int i = 0; i < 5; i++) { Vector3 at = On(Vector3.Lerp(plate + (hab - plate).normalized * 3f, hab, i / 5f)); yield return Shot("way_" + i, at, i < 4 ? hab + Vector3.up * 2f : hab + Vector3.up); } yield return Shot("way_back", On(hab + (plate - hab).normalized * 9f), middle);

            // 일으킨 배: 네 발
            if (ship.DoorPhase > 0f) ship.ToggleDoor(); if (ship.side.Open) ship.side.Close(); for (float w = 0f; w < 40f && (ship.DoorMoving || ship.side.Moving || !ship.side.Shut || ship.DoorPhase > 0f); w += 1f) yield return 1f;
            foreach (Transform d in ship.damage) if (ship.rig.brokenPod >= 0) ship.Repair(d.name); if (ship.rig.brokenPod >= 0) { Debug.Log("[Site] 부서진 포드를 점검에서만 고친 것으로 친다"); ship.rig.brokenPod = -1; } bool up = ship.ToggleGear(); yield return 1f; for (float w = 0f; w < 60f && ship.GearMoving; w += 1f) yield return 1f; Report("배를 일으켰다", up && ship.Gear >= 1f, $"{ship.Gear:F2}");
            foreach (var (n, x, y) in new[] { ("bow", 6f, 58f), ("stern", -8f, -62f), ("left", -48f, 6f), ("right", 48f, 6f) }) yield return Shot("up_" + n, On(W(x, y, 0f)), W(0f, 0f, 9f));
            for (int i = 0; i < ship.rig.legs.Length; i++) { Transform foot = ship.rig.legs[i].foot; Tip($"발 {i}", foot, true); Vector3 o = Vector3.ProjectOnPlane(foot.position - middle, Vector3.up).normalized; yield return Shot("foot_" + i, On(foot.position + o * 5f + Vector3.Cross(Vector3.up, o) * 2.5f, 1.2f), On(foot.position, .4f), 50f); }
            Object.Destroy(cam.gameObject); hdr.Release(); ldr.Release();
        }

        private static Vector3 Middle(Transform t) { var rs = t.GetComponentsInChildren<MeshRenderer>(); if (rs.Length == 0) return t.position; Bounds b = rs[0].bounds; foreach (var r in rs) b.Encapsulate(r.bounds); return b.center; }

        /// <summary>판이나 발의 바닥 쪽 꼭짓점이 땅과 이루는 높이차를 적는다. sole이면 밑면 전체, 아니면 가장 낮은 끝 0.3m.</summary>
        private static void Tip(string who, Transform t, bool sole = false)
        {
            var all = new List<Vector3>(); foreach (var f in t.GetComponentsInChildren<MeshFilter>()) if (f.sharedMesh != null && f.sharedMesh.isReadable) all.AddRange(f.sharedMesh.vertices.Select(v => f.transform.TransformPoint(v))); if (all.Count == 0) { Report($"{who}을 쟀다", false, "읽을 수 있는 모형이 없다"); return; }
            float low = all.Min(p => p.y); var end = all.Where(p => p.y < low + (sole ? .12f : .3f)).ToList(); var gap = end.Select(p => p.y - Y(p)).OrderBy(g => g).ToList(); Vector3 mid = end.Aggregate(Vector3.zero, (s, p) => s + p) / end.Count, a = end.Aggregate((p, q) => (q - mid).sqrMagnitude > (p - mid).sqrMagnitude ? q : p);
            Debug.Log($"[Site] {who}: 끝 가운데 ({mid.x:F2}, {mid.y:F2}, {mid.z:F2}), 먼 모서리 ({a.x:F2}, {a.z:F2}), 땅과의 차이 가장 낮은 {gap[0]:F2} 가운데 {gap[gap.Count / 2]:F2} 가장 높은 {gap[^1]:F2}m");
        }
    }
}
