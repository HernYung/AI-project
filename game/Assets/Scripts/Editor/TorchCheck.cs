using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.FirstPerson;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 손전등을 실제 지역의 밤에 비춰 사진으로 본다: 추락 현장의 식물과 잔해, 어두운 땅의 군체와 토착 생물(15m), 배 안의 어두운 방.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.TorchCheck.Run (사진 폴더 RPG_SHOTS). 장면은 저장하지 않는다.
    /// </summary>
    [InitializeOnLoad]
    public static class TorchCheck
    {
        private const string Key = "RPG.TorchCheck"; private const int W = 1600, H = 900;
        private static IEnumerator<float> script; private static float wake; private static bool failed; private static int errors; private static string first, dir;
        private static Camera eye; private static RenderTexture hdr, ldr; private static Texture2D read;

        static TorchCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        [MenuItem("RPG/점검/손전등 밤 사진")]
        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); foreach (var o in Object.FindObjectsByType<RPG.Story.Opening>(FindObjectsSortMode.None)) o.play = false; SessionState.SetBool(Key, true); EditorUtility.UnloadUnusedAssetsImmediate(true); GC.Collect(); EditorApplication.EnterPlaymode();
        }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; first ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[TorchCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 2f || Time.time < wake) return; script ??= Script();
            try { if (script.MoveNext()) { wake = Time.time + script.Current; return; } } catch (Exception e) { Debug.LogException(e); failed = true; }
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {first}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }

        private static IEnumerator<float> Script()
        {
            RPG.Core.SaveDisk.Folder = Path.Combine(Path.GetTempPath(), "RPG_TorchCheck"); // 진짜 저장을 건드리지 않는다
            dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.Combine(Path.GetTempPath(), "rpg_shots"); Directory.CreateDirectory(dir);
            hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 }; ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); read = new Texture2D(W, H, TextureFormat.RGB24, false);
            Transform man = CheckKit.Man; eye = man.GetComponentInChildren<Camera>(); var ship = Object.FindFirstObjectByType<ShipController>(); var walker = man.GetComponent<RPG.Player.FirstPersonController>(); if (walker != null) walker.enabled = false;
            foreach (var b in Object.FindObjectsByType<RPG.Creatures.Creature>(FindObjectsSortMode.None)) b.gameObject.SetActive(false); // 사진 찍는 동안 덤비지 않게
            var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); var item = RPG.Items.ItemBook.Find("tool_flashlight"); bag.Store.Add(item, 1); bag.Use(bag.Store.Find(item)); yield return 2.5f;
            var t = RPG.Machines.HeldTool.InHand; Report("손전등 들기", t != null); if (t == null) yield break; t.Scripted = true; DayCycle day = DayCycle.I; day.speed = 0f; day.SetHour(0f); if (Weather.I != null) { Weather.I.data.autoWeather = false; Weather.I.Set(WeatherKind.Clear, true); } yield return 1f;

            // 1. 추락 현장 둘레에서 앞(6~20m)에 식물과 잔해가 많고 가까이 막히지 않은 자리
            Vector3 home = ship.transform.position; Terrain land = Terrain.activeTerrain; float Ground(Vector3 p) => land.SampleHeight(p) + land.transform.position.y;
            Bounds hull = new Bounds(home, Vector3.one); foreach (var r in ship.GetComponentsInChildren<MeshRenderer>()) hull.Encapsulate(r.bounds); hull.Expand(new Vector3(4f, 200f, 4f)); Debug.Log($"[TorchCheck] 배 상자 {hull.size}"); float mid = Mathf.Max(hull.extents.x, hull.extents.z);
            var things = Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(r => (r.bounds.center - home).sqrMagnitude < 130f * 130f && !r.transform.IsChildOf(ship.transform)).ToArray();
            var plants = things.Where(r => r.sharedMaterial != null && (r.sharedMaterial.shader.name.EndsWith("Flora") || r.sharedMaterial.shader.name.EndsWith("Foliage"))).Select(r => r.bounds.center).ToArray(); var wrecks = things.Where(r => r.transform.root.name.Contains("Wreck") || r.name.Contains("Wreck") || (r.transform.parent != null && r.transform.parent.name.Contains("Wreck"))).Select(r => r.bounds.center).ToArray();
            Debug.Log($"[TorchCheck] 둘레 식물 {plants.Length}, 잔해 {wrecks.Length}"); var spots = new List<(float score, Vector3 at, float yaw, bool open)>();
            for (float ring = 18f; ring < mid + 45f; ring += 6f) for (int a = 0; a < 360; a += 20)
            {
                Vector3 p = home + Quaternion.Euler(0f, a, 0f) * Vector3.forward * ring; p.y = Ground(p); if (hull.Contains(p) || Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .4f, ~0, QueryTriggerInteraction.Ignore)) continue;
                for (int yaw = 0; yaw < 360; yaw += 30)
                {
                    Vector3 f = Quaternion.Euler(0f, yaw, 0f) * Vector3.forward, e = p + Vector3.up * 1.65f; int Count(Vector3[] all, int cap) => Mathf.Min(cap, all.Count(c => { Vector3 v = c - e; float d = Vector3.Dot(v, f); return d > 5f && d < 20f && Vector3.Cross(f, v).magnitude < d * .5f; }));
                    bool free = !Physics.SphereCast(e, .3f, f, out _, 10f, ~0, QueryTriggerInteraction.Ignore), open = free && !Physics.SphereCast(e, .5f, f, out _, 17f, ~0, QueryTriggerInteraction.Ignore) && Mathf.Abs(Ground(p + f * 15f) - p.y) < .7f && Mathf.Abs(Ground(p + f * 7f) - p.y) < .4f;
                    if (free) spots.Add((Count(plants, 12) + Count(wrecks, 4) * 3f, p, yaw, open));
                }
            }
            var chosen = new List<(float score, Vector3 at, float yaw, bool open)>(); foreach (var s in spots.OrderByDescending(s => s.score)) { if (chosen.Count == 3) break; if (chosen.All(c => (c.at - s.at).magnitude > 15f)) chosen.Add(s); }
            int n = 0; foreach (var s in chosen) { CheckKit.Stand(s.at, s.yaw); eye.transform.localRotation = Quaternion.Euler(2f, 0f, 0f); yield return 1.5f; foreach (float w in Pair(t, $"night_crash{++n}")) yield return w; }

            // 배 바깥벽 앞: 맞닿는 충돌체가 있는지
            foreach (float a in new[] { 90f, 270f }) { Vector3 f = Quaternion.Euler(0f, a, 0f) * ship.transform.forward; f.y = 0f; f.Normalize(); Vector3 from = home + f * 60f; from.y = Ground(from) + 2.2f; bool h = Physics.Raycast(from, -f, out RaycastHit hit, 60f, ~0, QueryTriggerInteraction.Ignore); if (!h) { Debug.Log("[TorchCheck] 옆에서 배에 닿지 않는다"); continue; }
                Vector3 at = hit.point + f * 5f; at.y = Ground(at); CheckKit.Stand(at, Quaternion.LookRotation(-f).eulerAngles.y); eye.transform.localRotation = Quaternion.identity; yield return 1.5f; Debug.Log($"[TorchCheck] 닿은 것 {hit.collider.name} {hit.collider.GetType().Name}"); foreach (float w in Pair(t, a < 180f ? "night_hull1" : "night_hull2")) yield return w; var ray = new Ray(t.lamp.transform.position, t.lamp.transform.forward);
                foreach (var r in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(r => r.enabled && r.bounds.IntersectRay(ray, out float d) && d < 8f && !r.transform.IsChildOf(man)).Take(12)) Debug.Log($"[TorchCheck]   앞의 것 {r.name}, 충돌체 {r.GetComponent<Collider>() != null}"); Debug.Log($"[TorchCheck]   광선 {(Physics.Raycast(ray, out RaycastHit q2, 60f, ~0, QueryTriggerInteraction.Ignore) ? q2.collider.name + " " + q2.distance.ToString("F1") : "없음")}"); }

            // 배 밑: 외판에 충돌체가 있어 손전등이 거리를 재고, 하얗게 타지 않는지. 자리는 ShipAssembler.Local 좌표
            foreach (var (tag, x, y, z) in new[] { ("pod", -14f, 8.5f, 8.6f), ("stern", 7f, -21f, 7.5f), ("bow", 6.5f, 12f, 7.5f) })
            {
                Vector3 goal = ship.transform.TransformPoint(ShipAssembler.Local(x, y, z)); bool found = false; for (float far = 1f; far < 10f && !found; far += 1f) for (int a = 0; a < 360 && !found; a += 20)
                {
                    Vector3 p = goal + Quaternion.Euler(0f, a, 0f) * Vector3.forward * far; p.y = Ground(p); Vector3 e = p + Vector3.up * 1.7f; if (goal.y - e.y < .3f || Physics.CheckCapsule(p + Vector3.up * .5f, p + Vector3.up * 1.6f, .4f, ~0, QueryTriggerInteraction.Ignore)) continue;
                    found = true; CheckKit.Stand(p, Quaternion.LookRotation(Vector3.ProjectOnPlane(goal - p, Vector3.up)).eulerAngles.y); eye.transform.rotation = Quaternion.LookRotation(goal - eye.transform.position);
                }
                Report("배 밑에 설 자리 " + tag, found); if (!found) continue; yield return 1.5f; foreach (float w in Pair(t, "night_under_" + tag)) yield return w; bool hit = Physics.Raycast(t.lamp.transform.position, t.lamp.transform.forward, out RaycastHit q3, 15f, ~0, QueryTriggerInteraction.Ignore);
                Report("배 밑 외판에 광선이 닿는다 " + tag, hit && q3.collider.transform.IsChildOf(ship.transform), hit ? $"{q3.collider.name} {q3.distance:F1}m" : "없음");
            }

            // 2. 트인 어두운 땅의 군체와 토착 생물, 15m
            float darkest = 9f; var place = spots.FirstOrDefault(s => s.open); foreach (var s in spots.Where(s => s.open).OrderBy(s => s.score).Take(8)) { CheckKit.Stand(s.at, s.yaw); eye.transform.localRotation = Quaternion.Euler(2f, 0f, 0f); if (t.Lit) t.lamp.enabled = false; yield return .3f; Shoot(null); float m = Mean(.35f, .65f, .2f, .45f); if (m < darkest) { darkest = m; place = s; } }
            Report("트인 땅", place.open, $"밝기 {darkest:F3}"); if (place.open)
            {
                CheckKit.Stand(place.at, place.yaw); Quaternion q = Quaternion.Euler(0f, place.yaw, 0f); var made = new List<GameObject>();
                foreach (var (name, side, far) in new[] { ("hive_runner", -1.6f, 15f), ("wild_stalker", 1.4f, 15f) })
                {
                    var p = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/World/Creatures/{name}/{name}.prefab"); if (p == null) { Report(name, false, "프리팹이 없다"); continue; } var hold = new GameObject("Dummy"); hold.SetActive(false); GameObject g = Object.Instantiate(p, hold.transform);
                    foreach (MonoBehaviour b in g.GetComponentsInChildren<MonoBehaviour>(true)) b.enabled = false; foreach (Rigidbody b in g.GetComponentsInChildren<Rigidbody>(true)) b.isKinematic = true; foreach (var b in g.GetComponentsInChildren<UnityEngine.AI.NavMeshAgent>(true)) b.enabled = false;
                    Vector3 at = place.at + q * new Vector3(side, 0f, far); at.y = Ground(at); hold.transform.SetPositionAndRotation(at, q * Quaternion.Euler(0f, side > 0f ? 235f : 150f, 0f)); g.transform.localPosition = Vector3.zero; g.transform.localRotation = Quaternion.identity; hold.SetActive(true); made.Add(hold);
                }
                yield return 1.5f; foreach (float w in Pair(t, "night_creatures")) yield return w; float fov = eye.fieldOfView; eye.fieldOfView = 24f; Shoot("night_creatures_zoom"); eye.fieldOfView = fov; foreach (GameObject g in made) Object.Destroy(g);
            }

            // 3. 배 안: 불이 가장 약한 방 둘
            var rooms = new List<(float dim, string name, Vector3 at, float yaw)>(); foreach (var (name, x, y, floor) in RegionPlayCheck.Route.Where(r => r.name.Length > 0).GroupBy(r => r.name).Select(g => g.First()))
            {
                Vector3 at = ship.transform.TransformPoint(ShipAssembler.Local(x, y, floor)); if (t.Lit) t.lamp.enabled = false; float best = 0f, yaw = 0f; for (int a = 0; a < 360; a += 30) { Vector3 f = Quaternion.Euler(0f, a, 0f) * Vector3.forward; float d = Physics.Raycast(at + Vector3.up * 1.6f, f, out RaycastHit hit, 30f, ~0, QueryTriggerInteraction.Ignore) ? hit.distance : 30f; if (d > best) { best = d; yaw = a; } }
                CheckKit.Stand(at, yaw); eye.transform.localRotation = Quaternion.identity; yield return .8f; Shoot(null); float m = Mean(.2f, .8f, .2f, .8f); Debug.Log($"[TorchCheck] 방 {name} 밝기 {m:F3}, 앞 {best:F1}m"); if (best > 3f) rooms.Add((m, name, at, yaw));
            }
            n = 0; foreach (var r in rooms.OrderBy(r => r.dim).Take(2)) { CheckKit.Stand(r.at, r.yaw); yield return 1.5f; Debug.Log($"[TorchCheck] 어두운 방 {n + 1}: {r.name}"); foreach (float w in Pair(t, $"night_ship{++n}")) yield return w; }
            foreach (Light l in Object.FindObjectsByType<Light>(FindObjectsSortMode.None)) if (l.transform.IsChildOf(ship.transform)) l.enabled = false; foreach (float w in Pair(t, "night_ship_dark")) yield return w; // 불이 나간 방
        }

        /// <summary>끈 것과 켠 것. 켠 사진에서 탄 넓이와 손 쪽 밝기를 적는다.</summary>
        private static IEnumerable<float> Pair(RPG.Machines.HeldTool t, string name)
        {
            t.lamp.enabled = false; yield return .4f; Shoot(name + "_off"); float dim = Mean(.35f, .65f, .35f, .6f), hand = Mean(.62f, .85f, .05f, .4f); t.lamp.enabled = true; yield return 1.2f; Shoot(name); float lit = Mean(.35f, .65f, .35f, .6f), hand2 = Mean(.62f, .85f, .05f, .4f); Color[] px = read.GetPixels(W / 5, H / 6, W * 3 / 5, H * 2 / 3); float burnt = px.Count(c => c.r > .97f && c.g > .97f && c.b > .97f) / (float)px.Length;
            Report(name, lit > dim * 1.25f && burnt < .01f, $"가운데 {dim:F3} → {lit:F3}, 손 쪽 {hand:F3} → {hand2:F3}, 탄 넓이 {burnt:P2}, 세기 {t.lamp.intensity:F0}");
        }

        private static float Mean(float x0, float x1, float y0, float y1) => read.GetPixels((int)(W * x0), (int)(H * y0), (int)(W * (x1 - x0)), (int)(H * (y1 - y0))).Average(c => c.grayscale);
        private static void Shoot(string name)
        {
            RenderTexture was = eye.targetTexture, old = RenderTexture.active; eye.targetTexture = hdr; eye.Render(); Graphics.Blit(hdr, ldr); eye.targetTexture = was; eye.aspect = W / (float)H; RenderTexture.active = ldr; read.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; if (name != null) File.WriteAllBytes($"{dir}/{name}.jpg", read.EncodeToJPG(92));
        }
    }
}
