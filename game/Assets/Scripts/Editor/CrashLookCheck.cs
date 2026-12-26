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
    /// <summary>
    /// 추락 자리를 같은 카메라로 고치기 전(b_)과 뒤(n_)로 찍는다. 땅 재질과 불은 도는 동안에만 걸고 장면도 에셋도 저장하지 않는다. 낮 여덟 곳, 불 세 곳(낮·밤), 불의 연속 장면.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.CrashLookCheck.Run (사진 폴더 RPG_SHOTS 아래 crash_look)
    /// </summary>
    [InitializeOnLoad]
    public static class CrashLookCheck
    {
        private const string Key = "RPG.CrashLookCheck"; private const int W = 1600, H = 900;
        private static IEnumerator<float> script; private static float wake; private static bool failed; private static int errors; private static string first, dir; private static Camera eye; private static RenderTexture hdr, ldr; private static Texture2D read;

        static CrashLookCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        [MenuItem("RPG/점검/추락 자리 전후 사진")]
        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); foreach (var o in Object.FindObjectsByType<RPG.Story.Opening>(FindObjectsSortMode.None)) o.play = false; SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; first ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string note = "") { failed |= !ok; Debug.Log($"[CrashLookCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }
        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 2f || Time.time < wake) return; script ??= Script();
            try { if (script.MoveNext()) { wake = Time.time + script.Current; return; } } catch (Exception e) { Debug.LogException(e); failed = true; }
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {first}"); EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }

        private static IEnumerator<float> Script()
        {
            RPG.Core.SaveDisk.Folder = Path.Combine(Path.GetTempPath(), "RPG_CrashLook"); dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.Combine(Path.GetTempPath(), "rpg_shots"); dir += "/crash_look"; Directory.CreateDirectory(dir);
            hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { antiAliasing = 4 }; ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); read = new Texture2D(W, H, TextureFormat.RGB24, false);
            Transform man = CheckKit.Man; eye = man.GetComponentInChildren<Camera>(); foreach (var b in man.GetComponentsInChildren<MonoBehaviour>()) if (b is not UnityEngine.Rendering.Universal.UniversalAdditionalCameraData) b.enabled = false; foreach (var r in man.GetComponentsInChildren<Renderer>()) r.enabled = false; man.GetComponent<CharacterController>().enabled = false; eye.fieldOfView = 60f;
            foreach (var b in Object.FindObjectsByType<RPG.Creatures.Creature>(FindObjectsSortMode.None)) b.gameObject.SetActive(false);
            DayCycle day = DayCycle.I; day.speed = 0f; if (Weather.I != null) { Weather.I.data.autoWeather = false; Weather.I.Set(WeatherKind.Clear, true); } float noon = day.Hour; yield return 2f;

            // 배를 기준으로 한 평면 좌표: u 앞, v 오른쪽(m). 블렌더 확인 그림(crash_site.py)과 같은 자리
            var ship = Object.FindFirstObjectByType<ShipController>(); Terrain land = Terrain.activeTerrain; Vector3 home = ship.transform.position, ahead = Vector3.ProjectOnPlane(-ship.transform.forward, Vector3.up).normalized, right = new Vector3(ahead.z, 0f, -ahead.x);
            Vector3 At(float u, float v, float up) { Vector3 p = home + ahead * u + right * v; p.y = land.SampleHeight(p) + land.transform.position.y + up; return p; }
            var views = new (string name, Vector3 from, Vector3 to, float fov)[]
            {
                ("1hero", At(52, -60, 14), At(0, 0, 6), 46), ("2nose", At(63, -25, 1.7f), At(24, 0, 4), 52), ("3nose_close", At(42, -11, 1.65f), At(30, 0, .8f), 55), ("4door", At(15, 29, 1.65f), At(17, 5, 4), 60), ("5pod", At(-9, -30, 1.65f), At(-9, -12, 1.5f), 55),
                ("6tail", At(-60, 9, 1.7f), At(-22, 0, 4), 52), ("7ground", At(-60, 38, 1.5f), At(-64, 33, 0), 60), ("8ridge", At(17, 14, 3.2f), At(4, 80, 14), 50), ("9air", At(-150, 130, 90), At(-20, 0, 0), 46),
            };
            foreach (var s in views) { Look(s.from, s.to, s.fov); yield return 1.2f; Shoot("b_" + s.name); }

            // 불을 낼 잔해: 배에서 떨어진 조각 가운데 가까운 셋(서로 12m 넘게)
            var wrecks = Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(r => r.enabled && !r.transform.IsChildOf(ship.transform) && (r.name.Contains("Wreck") || r.transform.parent != null && r.transform.parent.name.Contains("Wreck")) && r.bounds.size.magnitude > 1.2f && r.bounds.size.magnitude < 14f)
                .Select(r => (r, d: Vector3.Distance(r.bounds.center, home))).Where(x => x.d > 24f && x.d < 95f).OrderBy(x => x.d).ToArray(); var chosen = new List<MeshRenderer>(); foreach (var (r, _) in wrecks) if (chosen.Count < 3 && chosen.All(c => Vector3.Distance(c.bounds.center, r.bounds.center) > 12f)) chosen.Add(r);
            Report("불을 낼 잔해", chosen.Count > 0, $"{wrecks.Length}개 가운데 {string.Join(", ", chosen.Select(c => $"{c.name} {c.bounds.center - home}"))}"); var spots = new List<(Vector3 at, Vector3 from)>();
            foreach (MeshRenderer c in chosen) { Bounds b = c.bounds; Vector3 side = Vector3.ProjectOnPlane(eye.transform.position - b.center, Vector3.up).normalized; Vector3 p = b.center + side * Mathf.Min(b.extents.x, b.extents.z) * .8f; p.y = land.SampleHeight(p) + land.transform.position.y; Vector3 e = p + Quaternion.Euler(0, 25, 0) * side * 6.5f; e.y = land.SampleHeight(e) + land.transform.position.y + 1.65f; spots.Add((p, e)); }
            for (int i = 0; i < spots.Count; i++) { Look(spots[i].from, spots[i].at + Vector3.up, 60); yield return .8f; Shoot($"b_fire{i + 1}"); } day.SetHour(0f); yield return 1f; if (spots.Count > 0) { Look(spots[0].from, spots[0].at + Vector3.up, 60); yield return .8f; Shoot("b_fire_night"); } day.SetHour(noon);

            // ---------- 고친 것 ----------
            Shader sh = Shader.Find("RPG/Ground"); Report("땅 셰이더", sh != null && sh.isSupported && !ShaderUtil.ShaderHasError(sh)); if (sh != null) land.materialTemplate = new Material(sh) { enableInstancing = true };
            for (int i = 0; i < spots.Count; i++) { var g = new GameObject("Wreck Fire"); g.transform.position = spots[i].at; g.AddComponent<WreckFire>().radius = i == 0 ? 1.3f : .8f; } yield return 9f;
            foreach (var s in views) { Look(s.from, s.to, s.fov); yield return 1.2f; Shoot("n_" + s.name); }
            for (int i = 0; i < spots.Count; i++) { Look(spots[i].from, spots[i].at + Vector3.up, 60); yield return 6f; Shoot($"n_fire{i + 1}"); }
            if (spots.Count > 0) { Look(spots[0].from, spots[0].at + Vector3.up, 60); day.SetHour(0f); yield return 6f; Shoot("n_fire_night"); Directory.CreateDirectory(dir + "/film"); for (int i = 0; i < 90; i++) { Shoot($"film/{i:000}"); yield return 1f / 24f; } day.SetHour(noon); }

            // 비용: 같은 자리에서 옛 땅과 새 땅
            Look(At(63, -25, 1.7f), At(24, 0, 4), 60); Material made = land.materialTemplate; Material old = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Region01/M_Terrain.mat");
            foreach (var (name, m) in new[] { ("새 땅", made), ("옛 땅", old), ("새 땅", made), ("옛 땅", old) }) { land.materialTemplate = m; yield return 1f; var clock = System.Diagnostics.Stopwatch.StartNew(); for (int i = 0; i < 40; i++) { eye.targetTexture = hdr; eye.Render(); } RenderTexture.active = hdr; read.ReadPixels(new Rect(0, 0, 4, 4), 0, 0); RenderTexture.active = null; eye.targetTexture = null; Debug.Log($"[CrashLookCheck] {name} {clock.Elapsed.TotalMilliseconds / 40:F2}ms/장"); }
            land.materialTemplate = old;
        }

        private static void Look(Vector3 from, Vector3 to, float fov) { eye.transform.SetPositionAndRotation(from, Quaternion.LookRotation(to - from)); eye.fieldOfView = fov; }
        private static void Shoot(string name)
        {
            RenderTexture was = eye.targetTexture, old = RenderTexture.active; eye.targetTexture = hdr; eye.Render(); Graphics.Blit(hdr, ldr); eye.targetTexture = was; eye.aspect = W / (float)H; RenderTexture.active = ldr; read.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{name}.jpg", read.EncodeToJPG(92));
        }
    }
}
