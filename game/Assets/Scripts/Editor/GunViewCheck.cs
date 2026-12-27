using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Player;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 사격장을 실제로 플레이하면서 총을 1인칭으로 찍는다: 들기, 조준, 발사, 재장전, 잔량등, 낮과 밤. 아무것도 저장하지 않는다.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.GunViewCheck.Run. 환경 변수 RPG_SHOTS = 폴더, GUN_ONLY = 총 이름(쉼표로, 비우면 소총과 권총)
    /// </summary>
    [InitializeOnLoad]
    public static class GunViewCheck
    {
        private const string Key = "RPG.GunViewCheck";
        private const int W = 1600, H = 900; // 21:9는 2100×900
        private static IEnumerator<float> script;
        private static float wakeAt;
        private static bool failed;
        private static int errors;
        private static WeaponArsenal arsenal;
        private static Camera eye, near;
        private static RenderTexture hdr, ldr;
        private static Texture2D read;
        private static string dir;

        static GunViewCheck()
        {
            if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run() { EditorSceneManager.OpenScene(WeaponRangeBuilder.ScenePath); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode(); }

        private static void Listen(string text, string trace, LogType type)
        {
            if (EditorApplication.isPlaying && (type == LogType.Exception || type == LogType.Error)) errors++;
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.time < wakeAt) return; script ??= Script();
            try { if (script.MoveNext()) { wakeAt = Time.time + script.Current; return; } } catch (Exception e) { Debug.LogException(e); failed = true; }
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.EraseBool(Key); Time.captureDeltaTime = 0f; Report("오류 기록 없음", errors == 0, $"{errors}개"); RunMany.Exit(failed ? 1 : 0);
        }

        private static void Report(string what, bool ok, string more) { if (!ok) failed = true; Debug.Log($"[GunView] {(ok ? "통과" : "실패")}: {what} {more}"); }

        private static IEnumerator<float> Script()
        {
            Time.captureDeltaTime = 1f / 60f; dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/GunView"); Directory.CreateDirectory(dir);
            arsenal = Object.FindFirstObjectByType<WeaponArsenal>(); arsenal.GetComponent<FirstPersonController>().enabled = false; arsenal.Scripted = true; eye = arsenal.View.Eye.GetComponent<Camera>();
            var day = new GameObject("DayCycle").AddComponent<DayCycle>(); day.speed = 0f; day.SetHour(12f);
            foreach (TextMesh x in Object.FindObjectsByType<TextMesh>(FindObjectsSortMode.None)) x.GetComponent<MeshRenderer>().enabled = false; // 사격장 글자는 총 위로 비쳐 그림을 가린다
            near = new GameObject("NearCam").AddComponent<Camera>(); near.CopyFrom(eye); near.enabled = false; near.nearClipPlane = .01f; eye.aspect = near.aspect = W / (float)H; // 창 비율이 아니라 사진 비율로: 헬멧 테가 이것을 보고 늘어난다
            hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 }; ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); read = new Texture2D(W, H, TextureFormat.RGB24, false);
            string only = Environment.GetEnvironmentVariable("GUN_ONLY"); string[] names = string.IsNullOrEmpty(only) ? new[] { "rifle_gauss", "pistol_gauss" } : only.Split(',');
            string part = Environment.GetEnvironmentVariable("GUN_PART") ?? ""; if (part == "reload") { foreach (float w in Reloads()) yield return w; yield break; } if (part == "melee") { foreach (float w in Melee()) yield return w; yield break; } if (part == "mods") { foreach (float w in ModShots()) yield return w; yield break; } if (part != "tools") foreach (float w in Helmets(day)) yield return w;
            foreach (float w in Tools(day)) yield return w; if (part == "tools") yield break;
            foreach (string id in names)
            {
                int at = Enumerable.Range(0, arsenal.WeaponCount).First(i => arsenal.DataAt(i).id == id); arsenal.Equip(at); arsenal.Refill(); yield return .3f; while (arsenal.Switching) yield return 0f; yield return 1f;
                Gun gun = arsenal.Current; WeaponModel m = gun.model; Transform t = gun.transform; int full = gun.data.magazine, n = m.pips.Length; int Lit() => m.pips.Count(r => r.sharedMaterial == m.pipOn);
                Shoot(eye, id + "_1hold"); Side(t, id + "_1side", new Vector3(-.75f, .12f, .10f)); Side(t, id + "_1sideR", new Vector3(.75f, .12f, .10f));
                day.SetHour(0f); yield return 1.3f; Vector2 glow = ViewModel.Glow; foreach (float k in new[] { 0f, .5f, 1f, 2f }) { ViewModel.Glow = glow * k; yield return .05f; Shoot(eye, k == 1f ? id + "_night" : $"{id}_night_x{k:0.0}"); if (k == 0f) dark = Sky(); else if (k == 1f) Report($"{id} 밤 풍경은 그대로", Mathf.Abs(Sky() - dark) < .004f, $"풍경 밝기 {dark:F4} → {Sky():F4}"); } ViewModel.Glow = glow; day.SetHour(12f); yield return 1f; yield return .3f;

                for (int k = n; k >= 0; k--) { gun.SetRounds(k == 0 ? 0 : Mathf.FloorToInt(full * k / (float)n)); Report($"{id} 잔량등 {k}칸", Lit() == k, $"탄 {gun.Rounds}, 켜진 칸 {Lit()}"); yield return .05f; if (k == n || k == n / 2 || k <= 1) { Close(m); Shoot(near, $"{id}_pip{k}"); } }
                gun.SetRounds(full); arsenal.ScriptAim = true; yield return .7f; Shoot(eye, id + "_2aim"); Transform man = arsenal.transform; Quaternion level = man.rotation; foreach (var (tag, turn) in new[] { ("sky", new Vector3(-24f, 0f, 0f)), ("target", new Vector3(.8f, -8.2f, 0f)) }) { man.rotation = level * Quaternion.Euler(turn); yield return .6f; Shoot(eye, id + "_2aim_" + tag); } man.rotation = level; yield return .5f;
                int shots = gun.ShotsFired; arsenal.ScriptFire = true; while (gun.ShotsFired == shots) yield return 0f; Shoot(eye, id + "_3aimfire"); arsenal.ScriptFire = false; arsenal.ScriptAim = false; yield return .8f;
                shots = gun.ShotsFired; arsenal.ScriptFire = true; while (gun.ShotsFired == shots) yield return 0f; Shoot(eye, id + "_3fire"); for (int f = 1; f < 5; f++) { yield return 0f; Side(t, $"{id}_3bolt{f}", new Vector3(-.42f, .20f, -.18f)); } arsenal.ScriptFire = false; yield return .8f;

                foreach (bool empty in new[] { false, true })
                {
                    gun.SetRounds(empty ? 0 : full / 2); arsenal.Refill(); yield return .3f; arsenal.Reload(); yield return 0f; float far = 0f; int i = 0, rack = 0, tick = 0; float[] marks = empty ? new[] { .10f, .22f, .36f, .46f, .56f, .64f, .70f, .76f, .82f, .88f } : new[] { .08f, .16f, .24f, .32f, .42f, .52f, .60f, .70f, .80f, .90f }; string tag = empty ? "empty" : "reload";
                    while (gun.Reloading) { if (empty && gun.ReloadPhase > .62f && gun.ReloadPhase < .88f && rack < 16 && tick++ % 2 == 0) { Shoot(eye, $"{id}_5rack{rack:00}"); Rack(t, id, rack++); } far = Mathf.Max(far, m.MagazineOffset.magnitude); if (i < marks.Length && gun.ReloadPhase >= marks[i]) { Shoot(eye, $"{id}_4{tag}{i}"); Side(t, $"{id}_4{tag}{i}s", new Vector3(-.62f, .10f, .02f)); i++; } yield return 0f; }
                    Report($"{id} 재장전({tag})", gun.Rounds == full && far > .1f && Lit() == n, $"탄 {gun.Rounds}, 탄창 {far:F2}m"); yield return .5f;
                }
            }
        }

        /// <summary>손 도구(채광기, 손전등), 손목 단말, 조준경 부착물을 단 조준.</summary>
        private static IEnumerable<float> Tools(DayCycle day)
        {
            var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); if (bag == null) { Report("손 도구", false, "소지품이 없다"); yield break; }
            foreach (string id in new[] { "tool_flashlight", "tool_miner" })
            {
                var item = RPG.Items.ItemBook.Find(id); bag.Store.Add(item, 1); bag.Use(bag.Store.Find(item)); yield return 2f; var t = RPG.Machines.HeldTool.InHand; Report(id + " 들기", t != null && t.gameObject.activeInHierarchy, ""); if (t == null) continue;
                Shoot(eye, id + "_1hold"); Around(t.transform, id); t.Scripted = true; t.ScriptUse = true; yield return .6f; Shoot(eye, id + "_2use"); if (id == "tool_miner") { yield return .13f; Shoot(eye, id + "_2use2"); }
                t.ScriptUse = false; day.SetHour(0f); yield return 1.2f; if (id == "tool_flashlight") foreach (float w in Beam(t)) yield return w; Shoot(eye, id + "_3night"); if (id == "tool_flashlight" && !t.Lit) { t.ScriptUse = true; yield return .2f; t.ScriptUse = false; yield return .3f; Shoot(eye, id + "_3nightlit"); } day.SetHour(12f); bag.Stow(); yield return 1.2f;
            }
            var wrist = Object.FindFirstObjectByType<RPG.FirstPerson.WristTerminal>(); arsenal.EquipBare(); yield return 9f; /* 채광 먼지가 가라앉은 뒤 */ bool shown = false; bool up = wrist != null && wrist.Lift(() => shown = true); yield return .55f; Report("손목 단말 들기", up && wrist.Raised, ""); if (up) { Shoot(eye, "wrist_1up"); near.transform.position = Vector3.Lerp(eye.transform.position, wrist.Model.position, .30f) + eye.transform.right * .04f; near.transform.LookAt(wrist.Model.position, eye.transform.up); near.fieldOfView = 50f; Shoot(near, "wrist_1close"); }
            float end = Time.time + 6f; while (wrist != null && wrist.Raised && Time.time < end) yield return .1f; yield return 1f;
            var rifle = RPG.Items.ItemBook.Find("rifle_gauss"); bag.Take(new RPG.Items.Stack(rifle, 1)); var s = bag.Store.Find(rifle); bag.Use(s); yield return 2f;
            foreach (string mod in new[] { "mod_reflex", "mod_scope2" })
            {
                var m = RPG.Items.ItemBook.Find(mod); bag.Store.Add(m, 1); Report(mod + " 달기", bag.Attach(s, m), ""); yield return .4f; Shoot(eye, "optic_" + mod + "_1hold"); arsenal.ScriptAim = true; yield return .9f; Shoot(eye, "optic_" + mod + "_2aim"); Transform man = arsenal.transform; Quaternion level = man.rotation; man.rotation = level * Quaternion.Euler(.8f, -8.2f, 0f); yield return .6f; Shoot(eye, "optic_" + mod + "_2aim_target"); man.rotation = level; arsenal.ScriptAim = false; yield return .8f;
            }
            foreach (var m in s.mods.ToList()) bag.Detach(s, m); bag.Stow(); yield return 1f;
        }
        /// <summary>밤에 손전등을 비춘다: 앞이 트인 땅과 15m 앞 생물, 2m 앞 벽. 밝기를 재서 타지 않는지 본다.</summary>
        private static IEnumerable<float> Beam(RPG.Machines.HeldTool t)
        {
            Transform man = arsenal.transform; Vector3 at = man.position; Quaternion level = man.rotation; man.position = at + man.right * 60f; if (!t.Lit) { t.ScriptUse = true; yield return .2f; t.ScriptUse = false; } var made = new List<GameObject>();
            foreach (var (name, side, far) in new[] { ("hive_runner", -1.2f, 15f), ("hive_builder", 3.2f, 15.5f) })
            {
                var p = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/World/Creatures/{name}/{name}.prefab"); if (p == null) continue; var hold = new GameObject("Dummy"); hold.SetActive(false); GameObject g = Object.Instantiate(p, hold.transform); foreach (MonoBehaviour b in g.GetComponentsInChildren<MonoBehaviour>(true)) b.enabled = false; foreach (Rigidbody b in g.GetComponentsInChildren<Rigidbody>(true)) b.isKinematic = true; foreach (UnityEngine.AI.NavMeshAgent b in g.GetComponentsInChildren<UnityEngine.AI.NavMeshAgent>(true)) b.enabled = false;
                hold.transform.SetPositionAndRotation(man.position + man.forward * far + man.right * side, Quaternion.LookRotation(-man.forward)); g.transform.localPosition = Vector3.zero; g.transform.localRotation = Quaternion.identity; hold.SetActive(true); made.Add(hold);
            }
            man.rotation = level * Quaternion.Euler(2f, 0f, 0f); yield return 1f; Shoot(eye, "torch_15m"); near.transform.SetPositionAndRotation(eye.transform.position, eye.transform.rotation); near.fieldOfView = 24f; Shoot(near, "torch_15m_zoom"); float lit = Mean(.40f, .60f, .30f, .48f); Debug.Log($"[GunView] 손전등 세기 {t.lamp.intensity:F0}, 15m 언저리 밝기 {lit:F3}"); t.lamp.enabled = false; yield return .1f; Shoot(eye, "torch_15m_off"); float dim = Mean(.40f, .60f, .30f, .48f); t.lamp.enabled = true; Report("손전등이 15m 앞을 밝힌다", lit > dim * 2f, $"{dim:F3} → {lit:F3}");
            foreach (GameObject g in made) Object.Destroy(g); man.rotation = level; foreach (float far in new[] { 2f, 6f }) { var wall = GameObject.CreatePrimitive(PrimitiveType.Cube); wall.transform.localScale = new Vector3(8f, 5f, .3f); wall.transform.SetPositionAndRotation(man.position + man.forward * (far + .15f) + Vector3.up * 2f, man.rotation); wall.GetComponent<Renderer>().sharedMaterial = WeaponRangeBuilder.Mat("Plate", new Color32(150, 146, 134, 255), .35f); yield return 1.2f; Shoot(eye, $"torch_wall{far:F0}m"); Color[] px = read.GetPixels(W / 5, H / 4, W * 3 / 5, H / 2); float burnt = px.Count(c => c.r > .97f && c.g > .97f && c.b > .97f) / (float)px.Length, top = px.Max(c => c.grayscale); Report($"벽 {far:F0}m가 타지 않는다", burnt < .002f, $"세기 {t.lamp.intensity:F0}, 하얗게 탄 넓이 {burnt:P2}, 가장 밝은 곳 {top:F2}"); Object.Destroy(wall); yield return .1f; }
            man.position = at; yield return .8f;
        }
        private static float Mean(float x0, float x1, float y0, float y1) => read.GetPixels((int)(W * x0), (int)(H * y0), (int)(W * (x1 - x0)), (int)(H * (y1 - y0))).Average(c => c.grayscale);
        private static void Around(Transform t, string id) { Bounds b = WeaponAssembler.BoundsOf(t, null); foreach (var (tag, d) in new[] { ("L", new Vector3(-1f, .35f, .25f)), ("R", new Vector3(1f, .35f, .25f)) }) { near.transform.position = b.center + t.TransformDirection(d.normalized) * (b.extents.magnitude * 2.6f + .12f); near.transform.LookAt(b.center, t.up); near.fieldOfView = 45f; Shoot(near, $"{id}_1side{tag}"); } }

        private static float dark;
        /// <summary>방금 찍은 사진의 왼쪽 위 풍경(총과 손이 없는 곳) 밝기.</summary>
        private static float Sky() => read.GetPixels(W / 5, H / 2, W / 4, H / 4).Average(c => c.grayscale);

        /// <summary>헬멧 테가 가리는 넓이를 잰다: 테를 한 가지 색으로 칠해 화면에서 센다. 네 헬멧, 16:9와 21:9.</summary>
        private static IEnumerable<float> Helmets(DayCycle day)
        {
            var visor = Object.FindFirstObjectByType<RPG.FirstPerson.Visor>(); var view = visor.GetComponent<RPG.FirstPerson.PlayerView>(); var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); arsenal.EquipBare(); yield return 1.5f; var paint = new Material(Shader.Find("Universal Render Pipeline/Unlit")) { color = Color.magenta }; paint.SetFloat("_Cull", 0f); var post = eye.GetComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
            foreach (var h in view.Bank.helmets)
            {
                if (visor.Worn != h.item) { var item = RPG.Items.ItemBook.Find(h.item); if (bag == null || item == null) { Debug.Log("[GunView] 헬멧을 바꿀 수 없다 " + h.item); continue; } bag.Store.Add(item, 1); bag.Wear(bag.Store.Find(item)); yield return 1.5f; }
                foreach (int wide in new[] { 1600, 2100 })
                {
                    RenderTexture was = hdr, was2 = ldr; Texture2D old = read; hdr = new RenderTexture(wide, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 }; ldr = new RenderTexture(wide, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); read = new Texture2D(wide, H, TextureFormat.RGB24, false); eye.aspect = wide / (float)H; yield return .8f;
                    string tag = wide == 1600 ? "16x9" : "21x9", name = h.frame.name.Replace("visor_frame_", ""); Shoot(eye, $"helmet_{name}_{tag}"); if (h == view.Bank.helmets[0]) { day.SetHour(0f); yield return .3f; Shoot(eye, $"helmet_{name}_{tag}_night"); day.SetHour(12f); yield return .3f; visor.Set(0f, 0f, 0f, 3f); yield return 0f; Shoot(eye, $"helmet_{name}_{tag}_crack"); visor.Set(0f, 0f, 0f, 0f); yield return 0f; }
                    var shell = visor.transform.GetComponentInChildren<Camera>().transform.Find("Visor").GetComponentsInChildren<Renderer>().Where(x => x.enabled && x.name != "Glass" && x.name != "Soft").ToArray(); Renderer soft = eye.transform.Find("Visor/Soft")?.GetComponent<Renderer>(); var keep = shell.Select(x => x.sharedMaterials).ToArray(); foreach (Renderer x in shell) x.sharedMaterials = x.sharedMaterials.Select(_ => paint).ToArray(); if (soft != null) soft.enabled = false; bool on = post != null && post.renderPostProcessing; if (post != null) post.renderPostProcessing = false;
                    Shoot(eye, $"helmet_{name}_{tag}_area"); if (post != null) post.renderPostProcessing = on; if (soft != null) soft.enabled = true; for (int i = 0; i < shell.Length; i++) shell[i].sharedMaterials = keep[i]; Color32[] px = read.GetPixels32(); float area = px.Count(c => c.r > 150 && c.b > 150 && c.g < 110) / (float)px.Length; Report($"헬멧 테 {name} {tag}", area > .02f && area <= .15f, $"가리는 넓이 {area:P1}");
                    hdr.Release(); ldr.Release(); Object.Destroy(read); hdr = was; ldr = was2; read = old; eye.aspect = W / (float)H;
                }
            }
            if (bag != null && visor.Worn != view.Bank.helmets[0].item) { var item = RPG.Items.ItemBook.Find(view.Bank.helmets[0].item); if (item != null) { bag.Store.Add(item, 1); bag.Wear(bag.Store.Find(item)); yield return 1.5f; } }
        }

        /// <summary>탄창 가는 장전을 처음부터 끝까지. 네 틀마다 세 방향으로 찍고, 틀마다 손과 탄창 자리를 표로 적는다.</summary>
        private static IEnumerable<float> Reloads()
        {
            foreach (string id in new[] { "rifle_gauss", "pistol_gauss" }) foreach (bool empty in new[] { false, true })
            {
                int at = Enumerable.Range(0, arsenal.WeaponCount).First(i => arsenal.DataAt(i).id == id); arsenal.Equip(at); arsenal.Refill(); yield return .3f; while (arsenal.Switching) yield return 0f; yield return 1f;
                Gun gun = arsenal.Current; WeaponModel m = gun.model; Transform t = gun.transform, hand = arsenal.View.Arms.left.hand; gun.SetRounds(empty ? 0 : gun.data.magazine / 2); arsenal.Refill(); yield return .5f; string tag = empty ? "empty" : "half"; Vector3 c = id == "rifle_gauss" ? new Vector3(0f, -.03f, .14f) : new Vector3(0f, -.05f, -.01f);
                float began = Time.time; var table = new System.Text.StringBuilder("초,탄창이동mm,손x,손y,손z,탄창기준 손x,y,z,탄창보임\n"); var sounds = new System.Text.StringBuilder(); void Heard(SoundCue cue, Vector3 p, float loud, ScriptableObject from) => sounds.Append($"소리 {cue} {Time.time - began:F2}\n"); void Beat(string b) => sounds.Append($"박자 {b} {Time.time - began:F2}\n"); WeaponSounds.Played += Heard; arsenal.View.Beat += Beat;
                arsenal.Reload(); int tick = 0, n = 0; Vector3 was = t.InverseTransformPoint(hand.position); float worst = 0f, worstAt = 0f, end = Time.time + 8f, after = 0f; var show = m.magazine.GetComponentInChildren<Renderer>(true);
                while (Time.time < end && after < .25f)
                {
                    if (tick % 4 == 0) { Shoot(eye, $"rl_{id}_{tag}{n:00}"); foreach (var (k, d) in new[] { ("s", new Vector3(-.42f, .02f, .34f)), ("u", new Vector3(-.20f, -.40f, -.16f)) }) { near.transform.position = t.TransformPoint(c + d); near.transform.LookAt(t.TransformPoint(c), t.up); near.fieldOfView = 58f; Shoot(near, $"rl_{id}_{tag}{n:00}{k}"); } n++; }
                    Vector3 h = eye.transform.InverseTransformPoint(hand.position), rel = m.magazine.InverseTransformPoint(hand.position); if (tick > 0) { float step = (h - was).magnitude; if (step > worst) { worst = step; worstAt = Time.time - began; } } was = h; table.Append($"{Time.time - began:F3},{m.MagazineOffset.magnitude * 1000f:F0},{h.x:F3},{h.y:F3},{h.z:F3},{rel.x:F3},{rel.y:F3},{rel.z:F3},{(show != null && show.enabled && show.gameObject.activeInHierarchy ? 1 : 0)}\n"); tick++; if (!gun.Reloading) after += 1f / 60f; yield return 0f;
                }
                WeaponSounds.Played -= Heard; arsenal.View.Beat -= Beat; File.WriteAllText($"{dir}/rl_{id}_{tag}.csv", table.ToString()); File.WriteAllText($"{dir}/rl_{id}_{tag}_sound.txt", sounds.ToString()); Report($"{id} 장전({tag}) 손이 순간 이동하지 않는다", worst < .09f, $"한 틀(1/60초) 최대 {worst * 1000f:F0}mm, {worstAt:F2}초, 사진 {n}장"); yield return .5f;
            }
        }

        /// <summary>근접 무기를 하나씩 들고 휘두른다: 든 모습, 양옆, 휘두르는 연속 장면.</summary>
        private static IEnumerable<float> Melee()
        {
            var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); if (bag == null) { Report("근접 무기", false, "소지품이 없다"); yield break; } bag.Store.limit = 0f;
            { // 권총을 쉬며 드는 자리 후보. 조준과 장전은 그대로여야 한다
                int slot = Enumerable.Range(0, arsenal.WeaponCount).First(i => arsenal.DataAt(i).id == "pistol_gauss"); arsenal.Equip(slot); arsenal.Refill(); yield return .3f; while (arsenal.Switching) yield return 0f; Vector3 rest0 = ViewModel.PistolRest, arm0 = ViewModel.PistolArm; int k = 0;
                Vector3 mid = new Vector3(.03f, -.06f, .05f), deep = new Vector3(-.06f, -.35f, .25f); foreach (var (rest, arm) in new[] { (rest0, arm0), (rest0, deep), (mid, arm0), (mid, deep), (rest0, Vector3.zero) }) { ViewModel.PistolRest = rest; ViewModel.PistolArm = arm; yield return .8f; Shoot(eye, $"try_pistol{k}"); if (k < 2) Around(arsenal.Current.transform, $"try_pistol{k}"); k++; } ViewModel.PistolRest = rest0; ViewModel.PistolArm = arm0;
                arsenal.ScriptAim = true; yield return 1f; Shoot(eye, "try_pistol_aim"); arsenal.ScriptAim = false; yield return .8f; arsenal.Current.SetRounds(3); arsenal.Refill(); arsenal.Reload(); for (int i = 0; i < 5; i++) { yield return .35f; Shoot(eye, $"try_pistol_reload{i}"); } yield return 2f;
            }
            foreach (var (id, more) in new[] { ("tool_miner", new[] { (new Vector3(.30f, -.48f, .34f), new Vector3(-22f, -48f, 4f)) }), ("melee_chain", new[] { (new Vector3(.24f, -.44f, .36f), new Vector3(-22f, -26f, 0f)) }), ("melee_hammer", new[] { (new Vector3(.20f, -.42f, .36f), new Vector3(30f, -20f, 28f)), (new Vector3(.24f, -.40f, .30f), new Vector3(54f, -26f, 16f)) }), ("melee_spear", new[] { (new Vector3(.18f, -.32f, .20f), new Vector3(74f, -8f, 0f)) }) })
            { // 드는 자리 후보를 나란히 찍는다(자산 값은 되돌린다)
                var thing = RPG.Items.ItemBook.Find(id); bag.Store.Add(thing, 1); var src = Resources.Load<GameObject>("Items/Held/" + id); var hh = src != null ? src.GetComponent<Handholds>() : null; Report(id + " 드는 자리", hh != null, ""); if (hh == null) continue;
                Vector3 a0 = hh.restAt, t0 = hh.restTurn; int n = 0; foreach (var (a, e) in new[] { (a0, t0) }.Concat(more)) { hh.restAt = a; hh.restTurn = e; bag.Use(bag.Store.Find(thing)); yield return 2f; Shoot(eye, $"try_{id}{n}"); var held = RPG.Machines.HeldTool.InHand; if (held != null) { if (n == 0) Around(held.transform, "try_" + id); held.Scripted = true; held.ScriptUse = true; yield return .6f; Shoot(eye, $"try_{id}{n}_use"); held.ScriptUse = false; yield return .4f; } bag.Stow(); yield return 1.2f; n++; } hh.restAt = a0; hh.restTurn = t0;
            }
            foreach (string id in new[] { "melee_knife", "melee_baton", "melee_hammer", "melee_chain", "melee_spear", "melee_shield" })
            {
                var item = RPG.Items.ItemBook.Find(id); if (item == null) { Report(id, false, "물건이 없다"); continue; } bag.Store.Add(item, 1); bag.Use(bag.Store.Find(item)); yield return 2.2f; var t = RPG.Machines.HeldTool.InHand; Report(id + " 들기", t != null && t.gameObject.activeInHierarchy, ""); if (t == null) continue;
                Shoot(eye, id + "_1hold"); Around(t.transform, id); GameObject slab = GameObject.CreatePrimitive(PrimitiveType.Cube); slab.transform.localScale = new Vector3(.5f, .9f, .1f); slab.transform.SetPositionAndRotation(eye.transform.position + eye.transform.forward * (id == "melee_spear" ? 1.9f : 1.05f), eye.transform.rotation); /* 때릴 것: 실제 닿는 거리 */ t.Scripted = true; t.ScriptUse = true; for (int i = 0; i < 16; i++) { if (i == 3) t.ScriptUse = false; yield return 1f / 15f; Shoot(eye, $"{id}_2use{i:00}"); } t.ScriptUse = false; yield return 1.2f; Object.Destroy(slab); yield return .1f;
                var prey = CreatureAssembler.AllCreatures().FirstOrDefault(c => c.name == (id == "melee_baton" || id == "melee_spear" ? "C_hive_warrior" : "C_wild_stalker")); if (prey != null) // 살과 껍질에 맞는 효과
                {
                    Vector3 flat = eye.transform.forward; flat.y = 0f; var beast = RPG.Creatures.CreatureWorld.Spawn(prey, eye.transform.position + flat.normalized * (1.1f + prey.length * .5f), eye.transform.eulerAngles.y + 180f); yield return .15f;
                    if (beast != null) { beast.enabled = false; Quaternion before = eye.transform.localRotation; eye.transform.LookAt(beast.body.Chest); yield return .1f; t.ScriptUse = true; for (int i = 0; i < 10; i++) { if (i == 3) t.ScriptUse = false; yield return 1f / 15f; Shoot(eye, $"{id}_3beast{i:00}"); } yield return 1f; eye.transform.localRotation = before; Object.Destroy(beast.gameObject); }
                }
                bag.Stow(); yield return 1.2f;
            }
        }

        /// <summary>총마다 맞는 부착물을 하나씩 달아 옆, 이음매, 조준 화면을 찍는다. MOD_GUNS로 총을 고른다.</summary>
        private static IEnumerable<float> ModShots()
        {
            var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); string guns = Environment.GetEnvironmentVariable("MOD_GUNS"); if (bag == null) { Report("부착물", false, "소지품이 없다"); yield break; }
            foreach (string id in (string.IsNullOrEmpty(guns) ? "rifle_gauss,pistol_gauss,shotgun_breach" : guns).Split(','))
            {
                var item = RPG.Items.ItemBook.Find(id); var mounts = RPG.Items.ItemBook.Data.Mounts(id); if (item == null || mounts == null) { Report(id + " 부착 자리", false, ""); continue; }
                bag.Store.limit = 0f; if (bag.Store.Find(item) == null) bag.Take(new RPG.Items.Stack(item, 1)); var s = bag.Store.Find(item); if (s == null) { Report(id + " 지니기", false, ""); continue; } bag.Use(s); yield return 2f; while (arsenal.Switching) yield return 0f; Transform t = arsenal.Current.transform; foreach (float w in new[] { .5f }) yield return w;
                foreach (var at in mounts.mounts) foreach (var mod in at.fits)
                {
                    if (mod == null) continue; bag.Store.Add(mod, 1); bool ok = bag.Attach(s, mod); yield return .4f; Transform g = t.GetComponentsInChildren<Transform>().FirstOrDefault(x => x.name == mod.id); Report($"{id} {mod.id} 달기", ok && g != null, ""); if (g == null) continue;
                    Bounds b = default; bool first = true; foreach (Renderer r in g.GetComponentsInChildren<Renderer>()) { if (first) b = r.bounds; else b.Encapsulate(r.bounds); first = false; }
                    float half = 0f, top = float.MinValue; if (at.slot == RPG.Items.ModSlot.Sight) { foreach (MeshFilter f in t.GetComponentsInChildren<MeshFilter>()) { if (f.transform.IsChildOf(g) || f.sharedMesh == null || !f.sharedMesh.isReadable) continue; foreach (Vector3 v in f.sharedMesh.vertices) { Vector3 q = t.InverseTransformPoint(f.transform.TransformPoint(v)); if (Mathf.Abs(q.z - at.at.z) < .05f && q.y > at.at.y - .0035f && q.y < at.at.y + .003f && Mathf.Abs(q.x) < .03f) { half = Mathf.Max(half, Mathf.Abs(q.x)); top = Mathf.Max(top, q.y); } } } Debug.Log($"[GunView] 레일 {id}: 자리 {at.at:F4}, 윗면 {top:F4}, 반폭 {half * 1000f:F1}mm, 물건 밑면 {t.InverseTransformPoint(b.min).y:F4}"); }
                    string tag = $"mod_{id}_{mod.id.Substring(4)}"; float size = Mathf.Clamp(b.size.magnitude, .12f, .40f); Vector3 c = b.center; void Look(string k, Vector3 d, Vector3 to, float far) { near.transform.position = to + t.TransformDirection(d.normalized) * far; near.transform.LookAt(to, t.up); near.fieldOfView = 45f; Shoot(near, tag + k); }
                    Look("_a", new Vector3(-1f, .35f, .55f), c, size * 1.5f); Look("_b", new Vector3(-.45f, .15f, -1f), t.TransformPoint(at.For(mod)), .22f); Look("_c", new Vector3(1f, at.slot == RPG.Items.ModSlot.Under || at.slot == RPG.Items.ModSlot.Magazine ? -.25f : .2f, .35f), c, size * 1.6f); if (at.slot == RPG.Items.ModSlot.Under || at.slot == RPG.Items.ModSlot.Magazine) Look("_b", new Vector3(-1f, -.35f, .3f), t.TransformPoint(at.For(mod)), .45f); Shoot(eye, tag + "_h");
                    if (at.slot == RPG.Items.ModSlot.Sight) { arsenal.ScriptAim = true; yield return 1.1f; Shoot(eye, tag + "_aim"); arsenal.ScriptAim = false; yield return .6f; }
                    bag.Detach(s, mod); yield return .1f;
                }
                bag.Stow(); yield return 1.2f;
            }
        }

        /// <summary>잔량등을 가까이서.</summary>
        private static void Close(WeaponModel m)
        {
            Vector3 c = Vector3.zero; foreach (Renderer r in m.pips) c += r.bounds.center / m.pips.Length; Transform g = m.transform; near.transform.position = c - g.forward * .13f + g.up * .045f; near.transform.LookAt(c + g.up * .012f, g.up); near.fieldOfView = 34f;
        }

        /// <summary>장전 손잡이(슬라이드)를 쥔 손을 가까이서 두 방향으로.</summary>
        private static void Rack(Transform g, string id, int n) { Vector3 c = id.StartsWith("rifle") ? new Vector3(-.07f, .105f, .09f) : new Vector3(0f, .045f, -.01f); foreach (var (tag, d) in new[] { ("a", new Vector3(-.16f, .13f, .24f)), ("b", new Vector3(-.10f, .27f, -.13f)), ("c", new Vector3(-.27f, .02f, -.06f)) }) { near.transform.position = g.TransformPoint(c + d); near.transform.LookAt(g.TransformPoint(c), g.up); near.fieldOfView = 48f; Shoot(near, $"{id}_5rack{n:00}{tag}"); } }

        private static void Side(Transform g, string name, Vector3 at) { near.transform.position = g.TransformPoint(at); near.transform.LookAt(g.TransformPoint(new Vector3(0f, .01f, at.z + (at.z < 0f ? .24f : .02f))), g.up); near.fieldOfView = 50f; Shoot(near, name); }

        private static void Shoot(Camera cam, string name)
        {
            RenderTexture was = cam.targetTexture; cam.targetTexture = hdr; cam.Render(); Graphics.Blit(hdr, ldr); cam.targetTexture = was; cam.aspect = hdr.width / (float)hdr.height; RenderTexture old = RenderTexture.active; RenderTexture.active = ldr; read.ReadPixels(new Rect(0, 0, hdr.width, hdr.height), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{name}.jpg", read.EncodeToJPG(92));
        }
    }
}
