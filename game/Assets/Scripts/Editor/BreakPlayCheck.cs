using System;
using System.Collections;
using System.IO;
using System.Linq;
using RPG.Destruction;
using RPG.Player;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 부서지는 엄폐물(IDEA-0064)을 실제 플레이로 검사하고 영상 장면을 찍는다: 벽 쪼개기·무너짐·저장, 유리 금·쏟아짐, 바퀴 바람, 타 넘기.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.BreakPlayCheck.Run. RPG_FILM=폴더면 장면마다 초당 24장을 남긴다.
    /// </summary>
    public static class BreakPlayCheck
    {
        private static Camera film; private static string folder; private static RenderTexture target; private static Texture2D page;

        public static void Run() => CheckKit.Run("Break", () =>
        {
            GlassBankBuilder.Build(); SoundBankBuilder.Build(); MakePlayer(new Vector3(0f, .05f, -6f), 0f, PlayerKit.Arms.All); BreakSetup.Rock(null, "tall", Vector3.zero, 0f, 4.4f, 2.7f, 5); BreakSetup.Rock(null, "blast", new Vector3(12f, 0f, 0f), 0f, 4.4f, 2.6f, 8); BreakSetup.Shell(null, "hive", new Vector3(24f, 0f, 0f), 0f, 4.2f, 2.5f, 4); BreakSetup.Rock(null, "low", new Vector3(-12f, 0f, 0f), 0f, 4.6f, 1.15f, 9);
            Box("Thick", new Vector3(-24f, .5f, 2f), new Vector3(4f, 1f, 4f), new Color32(92, 88, 80, 255)); Box("Tall", new Vector3(-34f, 1.2f, 1f), new Vector3(4f, 2.4f, 1f), new Color32(92, 88, 80, 255));
            Prop("Assets/World/Props/ship/Vehicle_scout.prefab", new Vector3(0f, .9f, 40f), 90f); Prop("Assets/World/Props/gear/base/outpost_kit/prefabs/Window_4m.prefab", new Vector3(30f, 0f, 44f), 180f).name = "HouseWindow";
            var ship = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/World/Props/ship/Ship.prefab"); MeshFilter pane = ship.GetComponentsInChildren<MeshFilter>(true).First(f => f.sharedMesh != null && f.sharedMesh.name == "M_window"); var bridge = new GameObject("BridgeWindow"); bridge.transform.position = new Vector3(44f, .2f, 44f); bridge.AddComponent<LODGroup>(); var part = new GameObject("Pane"); part.transform.SetParent(bridge.transform, false); part.transform.localRotation = pane.transform.localRotation; part.AddComponent<MeshFilter>().sharedMesh = pane.sharedMesh; part.AddComponent<MeshRenderer>().sharedMaterials = pane.GetComponent<MeshRenderer>().sharedMaterials; part.AddComponent<MeshCollider>().sharedMesh = pane.sharedMesh;
        });

        private static void Open(string name, Vector3 from, Vector3 look, float fov = 45f)
        {
            string root = Environment.GetEnvironmentVariable("RPG_FILM"); if (string.IsNullOrEmpty(root)) return; if (film == null) { film = new GameObject("Film").AddComponent<Camera>(); film.enabled = false; target = new RenderTexture(960, 540, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); page = new Texture2D(960, 540, TextureFormat.RGB24, false); film.targetTexture = target; } film.fieldOfView = fov; film.transform.position = from; film.transform.LookAt(look); folder = $"{root}/{name}"; if (Directory.Exists(folder)) Directory.Delete(folder, true); Directory.CreateDirectory(folder); shots = 0; Time.captureFramerate = 24;
        }
        private static int shots;
        private static void Snap() { if (folder == null) return; film.Render(); var was = RenderTexture.active; RenderTexture.active = target; page.ReadPixels(new Rect(0, 0, 960, 540), 0, 0); RenderTexture.active = was; File.WriteAllBytes($"{folder}/{shots++:D4}.jpg", page.EncodeToJPG(88)); }
        private static void Close() { folder = null; Time.captureFramerate = 0; }
        private static IEnumerator Roll(float seconds, Action each = null) { float end = Time.time + seconds; while (Time.time < end) { each?.Invoke(); Snap(); yield return null; } }

        /// <summary>눈에서 겨눈 곳으로 총알 한 발. 게임의 총알 길을 그대로 쓴다.</summary>
        private static bool Fire(Vector3 from, Vector3 to, float damage)
        {
            if (!Area.Ray(from, (to - from).normalized, out RaycastHit h, 60f, Man.gameObject)) return false; Vector3 dir = (to - from).normalized; var car = h.collider.GetComponentInParent<VehicleController>(); if (car != null && car.Shot(h.point, dir, damage)) return true; IDamageable t = h.collider.GetComponentInParent<IDamageable>(); t?.TakeDamage(new DamageInfo { amount = damage, type = DamageType.Pierce, point = h.point, direction = dir, source = Man.gameObject }); if (!Glass.Hit(h, dir, damage)) WeaponFx.I?.Impact(h.point, h.normal, damage); return true;
        }

        internal static IEnumerator Script()
        {
            yield return 1f; BreakWall W(string n) => Object.FindObjectsByType<BreakWall>(FindObjectsSortMode.None).First(w => w.name.EndsWith("_" + n)); BreakWall tall = W("tall"), blast = W("blast"), hive = W("hive"), low = W("low");
            // ---- 벽: 아래를 쏘아 무너뜨린다
            Report("벽이 선다", tall.Standing > 40 && tall.GetComponent<MeshCollider>().sharedMesh != null, $"조각 {tall.Standing}/{tall.Total}"); int full = tall.Standing; Stand(new Vector3(0f, 0f, -6f)); Open("wall", new Vector3(-2.6f, 1.7f, -4.6f), new Vector3(.1f, 1.1f, 0f), 50f); yield return Roll(.6f); Vector3 gun = new Vector3(.2f, 1.6f, -6f);
            Fire(gun, new Vector3(.9f, 1.9f, 0f), 30f); yield return Roll(.2f); Report("한 발로는 깨지지 않는다", tall.Standing == full); for (int i = 0; i < 8; i++) { Fire(gun, new Vector3(.9f + UnityEngine.Random.Range(-.25f, .25f), 1.9f + UnityEngine.Random.Range(-.25f, .25f), 0f), 42f); yield return Roll(.11f); } yield return Roll(.6f);
            int hole = tall.Standing; Report("맞은 곳만 깨진다", hole < full && hole > full * .6f, $"{full} → {hole}, 잔해 {Rubble.Count}"); var dice = new System.Random(3); float until = Time.time + 9f; int row = 0; while (tall.Falls == 0 && Time.time < until) { Fire(gun, new Vector3(-2f + 4f * (float)dice.NextDouble(), .22f + .3f * (float)dice.NextDouble(), 0f), 60f); row++; yield return Roll(.07f); }
            yield return Roll(2.8f); Report("아래를 잃으면 위가 통째로 떨어진다", tall.Falls > 0 && tall.Standing < full * .5f, $"{row}발, 남은 조각 {tall.Standing}, 떨어진 덩이 {tall.Falls}, 잔해 {Rubble.Count}"); Close(); Report("덩이는 땅에서 조각난다", GameObject.Find("Fall_rock") == null && Rubble.Count > 10, $"잔해 {Rubble.Count}");
            string kept = tall.Capture(); int left = tall.Standing; BreakWall copy = Object.Instantiate(tall.gameObject, new Vector3(0f, 0f, -60f), Quaternion.identity).GetComponent<BreakWall>(); yield return null; int whole = copy.Standing; copy.Restore(kept); Report("깨진 모양이 저장된다", whole == full && copy.Standing == left, $"{whole} → {copy.Standing}, 원래 {left}"); Object.Destroy(copy.gameObject);
            // ---- 폭발
            Open("blast", new Vector3(8.6f, 1.8f, -4.6f), new Vector3(12f, 1f, 0f), 50f); yield return Roll(.4f); int b0 = blast.Standing; Vector3 at = new Vector3(12f, .7f, -.7f); WeaponFx.I?.Explosion(at, 3f, Payload.Frag); Area.Explode(at, 4f, 160f, DamageType.Blast, StatusKind.None, 0f, 0f, Man.gameObject); yield return Roll(2.6f); Close(); Report("폭발은 구멍을 낸다", blast.Standing < b0 * .8f, $"{b0} → {blast.Standing}");
            Open("hive", new Vector3(21f, 1.7f, -4.4f), new Vector3(24f, 1f, 0f), 50f); yield return Roll(.4f); int h0 = hive.Standing; for (int i = 0; i < 26; i++) { Fire(new Vector3(24f, 1.6f, -6f), new Vector3(23.2f + 1.6f * (float)dice.NextDouble(), .5f + 1.3f * (float)dice.NextDouble(), 0f), 45f); yield return Roll(.08f); } yield return Roll(1.6f); Close(); Report("껍질벽도 깨진다", hive.Standing < h0, $"{h0} → {hive.Standing}");
            // ---- 타 넘기: 키로
            FirstPersonController me = Man.GetComponent<FirstPersonController>(); IEnumerator Leap(float x, float z) { Stand(new Vector3(x, 0f, z), 0f); yield return .3f; Press(Key.W); yield return CheckKit.Until(() => Man.position.z > z + 1.6f, 1.5f); Press(Key.W, Key.Space); yield return .1f; Press(Key.W); yield return CheckKit.Until(() => !me.Vaulting, 2f); yield return .1f; Press(); yield return .4f; }
            float high = 0f; bool over = false; int count = 0; void Went(float h, bool o) { high = h; over = o; count++; } FirstPersonController.Vaulted += Went; yield return Leap(-12f, -3f); Report("낮은 바위벽을 타 넘는다", count == 1 && over && Man.position.z > .4f && Man.position.y < .3f, $"높이 {high:F2}m, 넘음 {over}, 자리 {Man.position:F2}");
            yield return Leap(-24f, -2.4f); Report("두꺼운 것에는 올라선다", count == 2 && !over && Man.position.y > .9f, $"높이 {high:F2}m, 자리 {Man.position:F2}"); int before = count; yield return Leap(-34f, -2f); Report("키보다 높은 벽은 넘지 못한다", count == before && Man.position.z < .5f, $"자리 {Man.position:F2}"); int free = count; Stand(new Vector3(-50f, 0f, -4f)); yield return .3f; Press(Key.W); yield return .3f; Press(Key.W, Key.Space); yield return .1f; Press(); float top = 0f; float t0 = Time.time; while (Time.time < t0 + .9f) { top = Mathf.Max(top, Man.position.y); yield return null; } Report("앞이 비면 그냥 뛴다", count == free && top > .9f, $"높이 {top:F2}m"); FirstPersonController.Vaulted -= Went;
            // ---- 타 넘는 눈높이 영상
            if (Environment.GetEnvironmentVariable("RPG_FILM") != null) { Stand(new Vector3(-12f, 0f, -4f), 0f); yield return .2f; Open("vault", Vector3.zero, Vector3.forward, 70f); Transform eye = me.GetComponentInChildren<Camera>().transform; void Ride() => film.transform.SetPositionAndRotation(eye.position, eye.rotation); Press(Key.W); yield return Roll(.55f, Ride); Press(Key.W, Key.Space); yield return Roll(.1f, Ride); Press(Key.W); yield return Roll(.9f, Ride); Press(); yield return Roll(.4f, Ride); Close(); }
            // ---- 차: 바퀴와 앞유리
            VehicleController car = Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.None).First(); Stand(new Vector3(-4f, 0f, 33f), 0f); car.Board(me, null); yield return 2f; car.Leave(true); yield return CheckKit.Until(() => car.Parked, 6f); float tilt0 = Tilt(car); VehicleController.Wheel wheel = car.wheels.OrderBy(w => w.spin.position.z).ThenBy(w => w.spin.position.x).First(); Vector3 hub = wheel.spin.position, side = new Vector3(hub.x, hub.y + .1f, hub.z - 5f), tread = hub + Vector3.up * car.radius * .75f;
            Open("tire", new Vector3(hub.x - 3.2f, 1.3f, hub.z - 4.4f), new Vector3(hub.x + 1f, .8f, hub.z + 1f), 45f); yield return Roll(.5f); bool holed = false; for (int i = 0; i < 4; i++) { Fire(side, tread + Vector3.right * (.1f * i - .15f), 45f); holed |= wheel.hole > 0f; yield return Roll(.15f); } yield return Roll(4.5f); Close(); Report("바퀴에 구멍이 난다", holed && wheel.air < .3f, $"바람 {wheel.air:F2}, 구멍 {wheel.hole:F2}"); float tilt1 = Tilt(car); Report("차체가 주저앉은 쪽으로 기운다", tilt1 > tilt0 + .6f, $"{tilt0:F2}° → {tilt1:F2}°");
            string saved = car.Capture(); wheel.air = 1f; wheel.hole = 0f; car.Restore(saved); Report("바퀴 상태가 저장된다", wheel.air < .3f && wheel.hole > 0f); for (float t = 0f; t < 9f; t += .1f) { car.Patch(wheel.spin.position, .1f); yield return .02f; } yield return 2.5f; Report("때우면 다시 부푼다", wheel.air > .99f && wheel.hole <= 0f && Tilt(car) < tilt0 + .4f, $"바람 {wheel.air:F2}, 기울기 {Tilt(car):F2}°");
            yield return Panes("windshield", GameObject.Find("BridgeWindow").GetComponent<LODGroup>(), false); yield return Panes("window", GameObject.Find("HouseWindow").transform, true);
        }

        private static float Tilt(VehicleController c) => Vector3.Angle(c.transform.up, Vector3.up);

        private static IEnumerator Panes(string name, Component root, bool soft)
        {
            GlassBank bank = GlassBank.I; var all = root.GetComponentsInChildren<MeshFilter>().Select(f => (f, e: bank.Find(f.sharedMesh))).Where(p => p.e != null && p.f.GetComponent<MeshRenderer>().enabled).SelectMany(p => p.e.panes.Select(g => (p.f.transform, g, p.e.tempered))).OrderByDescending(p => p.g.area).ToList(); Report($"{name}: 유리를 안다", all.Count > 0, $"창 {all.Count}장"); if (all.Count == 0) yield break;
            Vector3 mid = WeaponAssembler.BoundsOf(root.transform, null).center; System.Type root0 = root.GetType(); GameObject fresh = soft ? Object.Instantiate(root.gameObject, root.transform.position, root.transform.rotation) : null; if (fresh != null) fresh.SetActive(false); bool struck = false, burst = false; void Got(Vector3 p, bool b) { struck = true; burst |= b; } Glass.Struck += Got; Vector3 at = default, n = default; Transform t = null; bool seen = false;
            foreach (var p in all.Take(40)) { t = p.transform; int k = 0; float big = 0f; for (int i = 0; i < p.g.tris.Length; i += 3) { float a = Vector3.Cross(p.g.at[p.g.tris[i + 1]] - p.g.at[p.g.tris[i]], p.g.at[p.g.tris[i + 2]] - p.g.at[p.g.tris[i]]).magnitude; if (a > big) { big = a; k = i; } } at = t.TransformPoint((p.g.at[p.g.tris[k]] + p.g.at[p.g.tris[k + 1]] + p.g.at[p.g.tris[k + 2]]) / 3f); n = t.TransformDirection(p.g.normal); if (Vector3.Dot(n, at - mid) < 0f) n = -n; Vector3 eye = at + n * 3f; if (eye.y < .4f || Mathf.Abs(n.y) > .8f) continue; if (Area.Ray(eye, -n, out RaycastHit h, 6f, null) && h.collider.transform.IsChildOf(root.transform) && Vector3.Distance(h.point, at) < .6f) { seen = true; break; } }
            Report($"{name}: 바깥에서 쏠 수 있는 창이 있다", seen); if (!seen) { Glass.Struck -= Got; yield break; } Vector3 from = at + n * 3f, x = Vector3.Cross(Vector3.up, n).normalized; Open(name, at + n * 1.9f + x * .9f + Vector3.up * .25f, at, 45f); yield return Roll(.4f); int left = -1; for (int i = 0; i < (soft ? 3 : 6); i++) { Vector3 to = at + x * UnityEngine.Random.Range(-.25f, .25f) + Vector3.up * UnityEngine.Random.Range(-.12f, .12f); Fire(from, to, 30f); yield return Roll(soft ? .45f : .3f); left = Glass.Left(root); }
            yield return Roll(1.6f); Close(); Glass.Struck -= Got; int webs = root.GetComponentsInChildren<Transform>().Count(w => w.name == "GlassWeb"); if (soft) Report($"{name}: 강화 유리는 쏟아진다", struck && burst, $"남은 창 {left}"); if (soft)
            {
                // 저장하고 다시 연 것처럼: 같은 자리에 새 물체를 두고 적어 둔 창을 되살린다
                string kept = Glass.Broken; int place = root.transform.GetSiblingIndex(); Transform up = root.transform.parent; string title = root.name; Object.DestroyImmediate(root.gameObject); fresh.name = title; fresh.transform.SetSiblingIndex(place); fresh.SetActive(true); if (up != null) fresh.transform.SetParent(up, true); yield return Roll(.1f);
                var memory = new GameObject("GlassMemory").AddComponent<GlassMemory>(); memory.Restore(kept); yield return Roll(.1f); int again = Glass.Left(fresh.GetComponentInChildren(root0) ?? fresh.transform); Report($"{name}: 다시 열어도 쏟아진 창은 비어 있다", kept.Length > 0 && Glass.Broken == kept && again == left, $"{left} -> {again}, {kept.Replace('\n', ',')}");
            }
            if (!soft) Report($"{name}: 접합 유리는 금만 쌓인다", struck && !burst && webs >= 3, $"금 {webs}개, 남은 창 {left}");
        }
    }
}
