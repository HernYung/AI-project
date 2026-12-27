using System.Collections;
using System.Collections.Generic;
using System.Linq;
using RPG.Creatures;
using RPG.Player;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 점검: 배와 난파선의 외판 충돌체. 바깥 26방향에서 격자로 광선을 쏴 보이는 겉면과 충돌체가 0.4m 넘게 어긋난 넓이를 재고(편집 상태),
    /// 플레이에서 소총탄이 외판에서 멈추는지, 플레이어가 외판 안으로 들어가지 못하는지 본다. 배 안 길과 승하선은 RegionPlayCheck가 본다.
    /// </summary>
    public static class HullCheck
    {
        private const string Lines = "RPG.HullCheck.Lines", Spots = "RPG.HullCheck.Spots"; private const float Step = .5f, Far = .4f, Most = .025f; // 2%에서 2.5%로: 총괄의 결정(2026-12-25). 빈 곳과 튀어나온 곳을 합친 값

        [MenuItem("RPG/점검/외판 충돌체")] public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); var ship = Object.FindFirstObjectByType<ShipController>(); var note = new List<string>(); var spots = new List<string>(); Measure("배", ship.transform, note, spots);
            foreach (Transform w in Wrecks()) Measure("난파선 " + w.name, w, note, null); SessionState.SetString(Lines, string.Join("\n", note)); SessionState.SetString(Spots, string.Join("\n", spots)); RunIn("Hull", "Assets/Scenes/Region01.unity");
        }

        private static IEnumerable<Transform> Wrecks() => Object.FindObjectsByType<LODGroup>(FindObjectsSortMode.None).Select(l => l.transform).Where(t => t.GetComponentInParent<ShipController>() == null && t.GetComponentsInParent<Transform>().Any(p => p.name.Contains("Wreck") || p.name == WreckPlacer.NearName || p.name.Contains("Crash"))).Where(t => !Passable.Any(t.name.StartsWith)); // 외판과 조각만 잰다
        /// <summary>밟고 지나가게 만든 것(CrashKit: 자갈, 흙더미, 전선)과 잎으로 보이는 넓이가 줄기보다 훨씬 넓은 풀과 나무는 외판이 아니다.</summary>
        private static readonly string[] Passable = { "Crash_Gravel", "Crash_Heap", "Crash_Cable", "scrub_", "succ_", "dead_" };

        private static Vector3[] Ways() { var d = new List<Vector3>(); for (int x = -1; x < 2; x++) for (int y = -1; y < 2; y++) for (int z = -1; z < 2; z++) if (x != 0 || y != 0 || z != 0) d.Add(new Vector3(x, y, z).normalized); return d.ToArray(); }

        private static void Measure(string name, Transform T, List<string> note, List<string> spots)
        {
            var real = new HashSet<Collider>(T.GetComponentsInChildren<Collider>().Where(c => c.enabled && !c.isTrigger)); var hidden = new HashSet<Renderer>(); foreach (LODGroup g in T.GetComponentsInChildren<LODGroup>()) { LOD[] l = g.GetLODs(); foreach (Renderer r in l.Skip(1).SelectMany(k => k.renderers)) hidden.Add(r); if (l.Length > 0) foreach (Renderer r in l[0].renderers) hidden.Remove(r); }
            GameObject temp = Skins(T, hidden, out Dictionary<Collider, string> skins, out Bounds b); if (skins.Count == 0) { Object.DestroyImmediate(temp); return; } var fat = new Dictionary<string, int>(); var holes = new Dictionary<string, int>(); // 2m 칸마다 빈 넓이
            Physics.SyncTransforms(); float reach = b.extents.magnitude + 1f, step = Mathf.Max(.1f, Mathf.Min(Step, b.size.magnitude / 40f)); int all = 0, open = 0, proud = 0; var parts = new Dictionary<string, int>(); var hits = new RaycastHit[256];
            foreach (Vector3 d in Ways())
            {
                Vector3 u = Vector3.Cross(d, Mathf.Abs(d.y) > .9f ? Vector3.right : Vector3.up).normalized, v = Vector3.Cross(d, u);
                for (float x = -reach; x < reach; x += step) for (float y = -reach; y < reach; y += step)
                {
                    Vector3 from = b.center + u * x + v * y - d * reach; int n = Physics.RaycastNonAlloc(from, d, hits, reach * 2f, ~0, QueryTriggerInteraction.Ignore); float seen = float.MaxValue, solid = float.MaxValue; string skin = "", what = ""; Vector3 face = d;
                    for (int i = 0; i < n; i++) { if (skins.TryGetValue(hits[i].collider, out string s)) { if (hits[i].distance < seen) { seen = hits[i].distance; skin = s; face = hits[i].normal; } } else if (real.Contains(hits[i].collider) && hits[i].distance < solid) { solid = hits[i].distance; Transform o = hits[i].collider.transform; what = o.name == "Solid" ? o.parent.name + "/Solid" : o.name; } }
                    if (seen == float.MaxValue || Vector3.Dot(face, d) > -.25f) continue; all++; if (solid > seen + Far) { open++; Vector3 k = T.InverseTransformPoint(from + d * seen) / 2f; string cell2 = $"({Mathf.Floor(k.x) * 2f + 1f}, {Mathf.Floor(k.y) * 2f + 1f}, {Mathf.Floor(k.z) * 2f + 1f}) {skin}"; holes[cell2] = holes.TryGetValue(cell2, out int q) ? q + 1 : 1; parts[skin] = parts.TryGetValue(skin, out int c) ? c + 1 : 1; } else if (solid < seen - Far && !Physics.CheckSphere(from + d * solid, Far, 1 << 2, QueryTriggerInteraction.Ignore)) { /* 가장자리를 스치는 광선은 조각에 먼저 닿고 겉면은 한참 뒤에 만난다. 닿은 점에서 가장 가까운 겉면까지의 실제 거리로 본다 */ proud++; fat[what] = fat.TryGetValue(what, out int c) ? c + 1 : 1; }
                    if (spots != null && all % 397 == 0 && Skin(skin)) spots.Add(string.Join("|", new[] { from.x, from.y, from.z, d.x, d.y, d.z, seen }.Select(k => k.ToString("R", System.Globalization.CultureInfo.InvariantCulture))) + "|" + skin);
                }
            }
            Object.DestroyImmediate(temp); float cell = step * step; bool ok = all > 0 && open + proud <= all * Most; string Top(Dictionary<string, int> q) => string.Join(", ", q.OrderByDescending(p => p.Value).Take(10).Select(p => $"{p.Key} {p.Value * cell:F0}")); note.Add($"{(ok ? 1 : 0)}|{name}: 겉면과 충돌체가 0.4m 안에서 맞는다|훑은 {all * cell:F0}㎡(26방향 합) 가운데 비거나 안쪽 {open * cell:F0}㎡({100f * open / Mathf.Max(1, all):F1}%), 바깥으로 튀어나온 {proud * cell:F0}㎡({100f * proud / Mathf.Max(1, all):F1}%). 빈 곳 {Top(parts)} / 튀어나온 곳 {Top(fat)} / 가장 빈 칸(배 기준 가운데 자리) {Top(holes)}");
        }

        /// <summary>보이는 겉면 그대로의 임시 충돌체(레이어 2).</summary>
        private static GameObject Skins(Transform T, HashSet<Renderer> hidden, out Dictionary<Collider, string> skins, out Bounds b)
        {
            var temp = new GameObject("HullSkins"); skins = new Dictionary<Collider, string>(); b = new Bounds(T.position, Vector3.zero);
            foreach (MeshRenderer r in T.GetComponentsInChildren<MeshRenderer>().Where(r => r.enabled && !hidden.Contains(r) && r.TryGetComponent(out MeshFilter f) && f.sharedMesh != null && !Skip(r.name)))
            {
                if (skins.Count == 0) b = r.bounds; else b.Encapsulate(r.bounds); var g = new GameObject(r.name) { layer = 2 }; g.transform.SetParent(temp.transform); g.transform.SetPositionAndRotation(r.transform.position, r.transform.rotation); g.transform.localScale = r.transform.lossyScale; var m = g.AddComponent<MeshCollider>(); m.sharedMesh = r.GetComponent<MeshFilter>().sharedMesh; skins[m] = r.name;
            }
            return temp;
        }

        /// <summary>충돌 조각이 있을 때와 없을 때의 물리 시간과 메모리, 조각을 불러오는 시간.</summary>
        private static IEnumerator Cost()
        {
            GameObject[] solid = Object.FindFirstObjectByType<ShipController>().GetComponentsInChildren<Transform>(true).Where(t => t.name == "Solid").Select(t => t.gameObject).ToArray(); var watch = new System.Diagnostics.Stopwatch(); var step = new double[2]; var ray = new double[2]; var memory = new long[2]; Vector3 eye = Man.position + Vector3.up * 1.6f;
            using var used = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Memory, "Physics Used Memory"); SimulationMode mode = Physics.simulationMode; yield return .5f;
            for (int on = 1; on >= 0; on--)
            {
                foreach (GameObject g in solid) g.SetActive(on == 1); yield return .5f; memory[on] = used.LastValue; Physics.simulationMode = SimulationMode.Script; for (int i = 0; i < 20; i++) Physics.Simulate(.02f); watch.Restart(); for (int i = 0; i < 300; i++) Physics.Simulate(.02f); step[on] = watch.Elapsed.TotalMilliseconds / 300; watch.Restart(); for (int i = 0; i < 20000; i++) Physics.Raycast(eye, Quaternion.Euler(i % 90 - 45, i * 7 % 360, 0) * Vector3.forward, 60f); ray[on] = watch.Elapsed.TotalMilliseconds / 20; Physics.simulationMode = mode;
            }
            watch.Restart(); foreach (GameObject g in solid) g.SetActive(true); Physics.SyncTransforms(); double wake = watch.Elapsed.TotalMilliseconds; watch.Restart(); GameObject[] copy = solid.Select(g => Object.Instantiate(g)).ToArray(); double make = watch.Elapsed.TotalMilliseconds; foreach (GameObject g in copy) Object.Destroy(g); long mesh = solid.SelectMany(g => g.GetComponents<MeshCollider>()).Select(c => c.sharedMesh).Distinct().Sum(m => UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(m));
            Report("외판 충돌 조각의 값", step[1] - step[0] < .5, $"조각 {solid.Sum(g => g.GetComponents<MeshCollider>().Length)}, 물리 한 번 {step[0]:F3} → {step[1]:F3}ms, 광선 1000줄 {ray[0]:F2} → {ray[1]:F2}ms, 물리 메모리 {memory[0] / 1048576f:F1} → {memory[1] / 1048576f:F1}MB, 조각 그물 {mesh / 1048576f:F1}MB, 만드는 시간 +{make:F0}ms, 켜는 시간 {wake:F0}ms");
        }

        private static bool Skip(string n) => n.StartsWith("Dmg_Soot") || n.StartsWith("Dmg_Scrape") || n.StartsWith("Dmg_Dirt") || n.StartsWith("Dmg_Debris") || n.EndsWith("_Flame");
        private static bool Skin(string n) => n.StartsWith("Hull_") || n.StartsWith("Pod") && n.EndsWith("_Body") || n.StartsWith("Tower");

        internal static IEnumerator Script()
        {
            foreach (string l in SessionState.GetString(Lines, "").Split('\n')) { string[] p = l.Split('|'); if (p.Length == 3) Report(p[1], p[0] == "1", p[2]); }
            yield return 1f; Man.GetComponent<FirstPersonController>().enabled = false; PlayerHealth me = PlayerHealth.I; me.maxHealth = 1e6f; me.Heal(1e6f); WeaponData rifle = Resources.FindObjectsOfTypeAll<WeaponData>().FirstOrDefault(w => w.id == "rifle_gauss") ?? AssetDatabase.FindAssets("t:WeaponData").Select(g => AssetDatabase.LoadAssetAtPath<WeaponData>(AssetDatabase.GUIDToAssetPath(g))).First(w => w.id == "rifle_gauss"); var body = Man.GetComponent<CharacterController>(); int rays = 0, lights = 0, shots = 0, through = 0, walks = 0, inside = 0; var ends = new List<(string spot, Vector3 at)>(); string bad = "", deep = "";
            { IEnumerator cost = Cost(); while (cost.MoveNext()) yield return cost.Current; }
            foreach (string l in SessionState.GetString(Spots, "").Split('\n').Where(s => s.Length > 0))
            {
                string[] p = l.Split('|'); float F(int i) => float.Parse(p[i], System.Globalization.CultureInfo.InvariantCulture); Vector3 from = new Vector3(F(0), F(1), F(2)), d = new Vector3(F(3), F(4), F(5)); float seen = F(6); Vector3 at = from + d * seen; rays++; if (Physics.Raycast(from, d, out RaycastHit lit, seen + 1f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore) && lit.distance < seen + Far) lights++; if (Terrain.activeTerrain.SampleHeight(at) + Terrain.activeTerrain.transform.position.y > at.y - 1f) continue;
                Creature c = null; if (shots < 40) { c = CreatureWorld.Spawn(CreatureAssembler.Load("wild_stalker"), at, 0f); c.enabled = false; c.body.enabled = false; c.transform.position = at + d * 1.4f - Vector3.up * .5f; Physics.SyncTransforms(); yield return .02f; float life = c.Health; Vector3 aim = at - d * 6f; string first = Physics.Raycast(aim, d, out RaycastHit wall, 12f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore) ? $"{wall.collider.transform.root.name}/{wall.collider.name} {wall.distance - 6f:F2}m" : "없음"; Ballistics.I.Fire(rifle, aim, d, aim, me.gameObject); yield return .08f; shots++; if (c.Health < life) { through++; if (bad.Length < 600) bad += $" {p[7]} {at:F1} 배 기준 {Object.FindFirstObjectByType<ShipController>().transform.InverseTransformPoint(at):F1} 줄이 처음 닿은 것 {first}"; } Object.Destroy(c.gameObject); }
                // 걸어서(또는 떨어져서) 밀고 들어가 본다
                body.enabled = false; Vector3 start = at - d * 1.6f - Vector3.up * .9f; Man.position = start; body.enabled = true; Physics.SyncTransforms(); for (int i = 0; i < 40; i++) body.Move(d * .1f); float went = Vector3.Dot(Man.position + Vector3.up * .9f - at, d); walks++; if (went > .3f) ends.Add(($"{p[7]} {at:F1} {went:F1}m", Man.position + Vector3.up * .9f)); if (walks % 8 == 0) yield return null;
            }
            // 밀고 들어간 만큼 외판 안인지, 비스듬한 면을 따라 바깥에서 미끄러진 것인지: 몸 가운데가 바깥 26방향 가운데 셋도 안 보이면 안이다
            Transform ship = Object.FindFirstObjectByType<ShipController>().transform; var far = new HashSet<Renderer>(); foreach (LODGroup g in ship.GetComponentsInChildren<LODGroup>()) { LOD[] q = g.GetLODs(); foreach (Renderer r in q.Skip(1).SelectMany(k => k.renderers)) far.Add(r); if (q.Length > 0) foreach (Renderer r in q[0].renderers) far.Remove(r); }
            GameObject skin = Skins(ship, far, out _, out _); Physics.SyncTransforms(); foreach ((string spot, Vector3 at) in ends) if (Ways().Count(d => !Physics.Raycast(at - d * 60f, d, 60f, 1 << 2, QueryTriggerInteraction.Ignore)) < 3) { inside++; if (deep.Length < 300) deep += " " + spot; } Object.Destroy(skin);
            Report("손전등 빛줄기가 외판에 닿는다", rays >= 40 && lights >= rays * .97f, $"{rays}줄 가운데 {lights}"); Report("소총탄이 외판에서 멈춘다", shots >= 20 && through == 0, $"{shots}발 가운데 뚫은 것 {through}{bad}"); Report("플레이어가 외판 안으로 들어가지 못한다", walks >= 40 && inside == 0, $"{walks}곳을 밀어 봄(0.3m 넘게 나아간 {ends.Count}곳은 겉면으로 다시 확인), 들어간 곳 {inside}{deep}");
        }
    }
}
