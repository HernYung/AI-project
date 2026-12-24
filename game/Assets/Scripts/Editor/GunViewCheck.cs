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
            string part = Environment.GetEnvironmentVariable("GUN_PART") ?? ""; if (part != "tools") foreach (float w in Helmets(day)) yield return w;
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
                    gun.SetRounds(empty ? 0 : full / 2); arsenal.Refill(); yield return .3f; arsenal.Reload(); yield return 0f; float far = 0f; int i = 0; float[] marks = empty ? new[] { .10f, .22f, .36f, .46f, .56f, .64f, .70f, .76f, .82f, .88f } : new[] { .08f, .16f, .24f, .32f, .42f, .52f, .60f, .70f, .80f, .90f }; string tag = empty ? "empty" : "reload";
                    while (gun.Reloading) { far = Mathf.Max(far, m.MagazineOffset.magnitude); if (i < marks.Length && gun.ReloadPhase >= marks[i]) { Shoot(eye, $"{id}_4{tag}{i}"); Side(t, $"{id}_4{tag}{i}s", new Vector3(-.62f, .10f, .02f)); i++; } yield return 0f; }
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
                t.ScriptUse = false; day.SetHour(0f); yield return 1.2f; Shoot(eye, id + "_3night"); if (id == "tool_flashlight" && !t.Lit) { t.ScriptUse = true; yield return .2f; t.ScriptUse = false; yield return .3f; Shoot(eye, id + "_3nightlit"); } day.SetHour(12f); bag.Stow(); yield return 1.2f;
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
        private static void Around(Transform t, string id) { Bounds b = WeaponAssembler.BoundsOf(t, null); foreach (var (tag, d) in new[] { ("L", new Vector3(-1f, .35f, .25f)), ("R", new Vector3(1f, .35f, .25f)) }) { near.transform.position = b.center + t.TransformDirection(d.normalized) * (b.extents.magnitude * 2.6f + .12f); near.transform.LookAt(b.center, t.up); near.fieldOfView = 45f; Shoot(near, $"{id}_1side{tag}"); } }

        private static float dark;
        /// <summary>방금 찍은 사진의 왼쪽 위 풍경(총과 손이 없는 곳) 밝기.</summary>
        private static float Sky() => read.GetPixels(W / 5, H / 2, W / 4, H / 4).Average(c => c.grayscale);

        /// <summary>헬멧 테가 가리는 넓이를 잰다: 테를 한 가지 색으로 칠해 화면에서 센다. 네 헬멧, 16:9와 21:9.</summary>
        private static IEnumerable<float> Helmets(DayCycle day)
        {
            var visor = Object.FindFirstObjectByType<RPG.FirstPerson.Visor>(); var view = visor.GetComponent<RPG.FirstPerson.PlayerView>(); var bag = Object.FindFirstObjectByType<RPG.Items.Inventory>(); arsenal.EquipBare(); yield return 1.5f; var paint = new Material(Shader.Find("Universal Render Pipeline/Unlit")) { color = Color.magenta }; var post = eye.GetComponent<UnityEngine.Rendering.Universal.UniversalAdditionalCameraData>();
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

        /// <summary>잔량등을 가까이서.</summary>
        private static void Close(WeaponModel m)
        {
            Vector3 c = Vector3.zero; foreach (Renderer r in m.pips) c += r.bounds.center / m.pips.Length; Transform g = m.transform; near.transform.position = c - g.forward * .13f + g.up * .045f; near.transform.LookAt(c + g.up * .012f, g.up); near.fieldOfView = 34f;
        }

        private static void Side(Transform g, string name, Vector3 at) { near.transform.position = g.TransformPoint(at); near.transform.LookAt(g.TransformPoint(new Vector3(0f, .01f, at.z + (at.z < 0f ? .24f : .02f))), g.up); near.fieldOfView = 50f; Shoot(near, name); }

        private static void Shoot(Camera cam, string name)
        {
            RenderTexture was = cam.targetTexture; cam.targetTexture = hdr; cam.Render(); Graphics.Blit(hdr, ldr); cam.targetTexture = was; cam.aspect = hdr.width / (float)hdr.height; RenderTexture old = RenderTexture.active; RenderTexture.active = ldr; read.ReadPixels(new Rect(0, 0, hdr.width, hdr.height), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{name}.jpg", read.EncodeToJPG(92));
        }
    }
}
