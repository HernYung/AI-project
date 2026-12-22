using System;
using System.Collections;
using System.Linq;
using RPG.Audio;
using RPG.Core;
using RPG.Effects;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Profiling;

namespace RPG.EditorTools
{
    /// <summary>
    /// 빈 장면에서 소리를 실제로 틀어 검사한다: 코드가 부르는 열쇠가 모두 표에 있는가, 거리·벽·동시 수·설정 음량이 듣는가, 화염과 이어지는 소리가 멎는가, 실내에서 배경이 바뀌는가, 할당이 없는가.
    /// 명령줄(-quit 없이, 소리 표가 없으면 스스로 만든다): -executeMethod RPG.EditorTools.SoundPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class SoundPlayCheck
    {
        private const string Key = "RPG.SoundPlayCheck";
        private static IEnumerator run;
        private static float waitUntil;
        private static bool failed;
        private static int errors;
        private static string firstError;

        static SoundPlayCheck() { if (!SessionState.GetBool(Key, false)) return; EditorApplication.update += Tick; Application.logMessageReceived += Listen; }

        public static void Run()
        {
            SoundBankBuilder.Build(); EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects); var floor = GameObject.CreatePrimitive(PrimitiveType.Cube); floor.name = "Ground"; floor.transform.position = new Vector3(0f, -0.5f, 0f); floor.transform.localScale = new Vector3(400f, 1f, 400f);
            Camera.main.transform.position = new Vector3(0f, 1.7f, 0f); SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        private static void Listen(string text, string trace, LogType type) { if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}"; }
        private static void Report(string what, bool ok, string more = "") { if (!ok) failed = true; Debug.Log($"[SoundCheck] {(ok ? "통과" : "실패")}: {what} {more}"); }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.realtimeSinceStartup < waitUntil || Time.frameCount < 10) return; run ??= Steps(); bool more;
            try { more = run.MoveNext(); } catch (Exception e) { Debug.LogException(e); failed = true; more = false; }
            if (more) { waitUntil = Time.realtimeSinceStartup + (run.Current is float s ? s : 0f); return; }
            Report("오류 기록이 없다", errors == 0, firstError ?? ""); SessionState.EraseBool(Key); EditorApplication.update -= Tick; EditorApplication.Exit(failed ? 1 : 0);
        }

        /// <summary>지금 켜져 있는 소리 가운데 이름이 맞는 것의 음량. 없으면 -1.</summary>
        private static float Loud(string clip, out AudioSource found) { found = UnityEngine.Object.FindObjectsByType<AudioSource>(FindObjectsSortMode.None).Where(a => a.isPlaying && a.clip != null && a.clip.name.StartsWith(clip)).OrderByDescending(a => a.volume).FirstOrDefault(); return found != null ? found.volume : -1f; }

        private static IEnumerator Steps()
        {
            SoundBank bank = Sound.Bank; Report("소리 표가 실렸다", bank != null && Sound.Ready, bank != null ? $"{bank.sounds.Length}가지" : ""); if (bank == null) yield break; Report("빈 소리가 없다", bank.sounds.All(e => e.clips.Length > 0 && e.clips.All(c => c != null && c.length > 0.02f)));
            string[] missing = KeysInCode().Where(k => bank.Find(k) == null).ToArray(); Report("코드가 부르는 열쇠가 모두 표에 있다", missing.Length == 0, string.Join(", ", missing)); Vector3 ear = Sound.Ear, ahead = Vector3.forward;

            Sound.Play("weapon/rifle_shot", ear + ahead * 2f); yield return 0.05f; float near = Loud("rifle_shot", out AudioSource a); float bright = a != null ? a.GetComponent<AudioLowPassFilter>().cutoffFrequency : 0f; yield return 2.5f;
            Sound.Play("weapon/rifle_shot", ear + ahead * 200f + Vector3.up * 60f); yield return 0.3f; float gun = Loud("rifle_shot", out a); bool late = a == null || a.time <= 0f; yield return 0.5f; float far = Loud("rifle_shot", out a); float dull = a != null ? a.GetComponent<AudioLowPassFilter>().cutoffFrequency : 0f;
            Report("멀면 작다", near > 0.05f && far > 0f && far < near * 0.3f, $"{near:F3} → {far:F3}"); Report("멀면 먹먹하다", dull > 0f && dull < bright * 0.7f, $"{bright:F0} → {dull:F0}Hz"); Report("먼 소리는 늦게 온다", late, $"0.3초 뒤 {gun:F3}"); yield return 2f;

            var wall = GameObject.CreatePrimitive(PrimitiveType.Cube); wall.transform.position = ear + ahead * 6f; wall.transform.localScale = new Vector3(12f, 8f, 0.4f); Physics.SyncTransforms(); Sound.Play("weapon/rifle_shot", ear + ahead * 12f); yield return 0.05f; Loud("rifle_shot", out a); float shut = a != null ? a.GetComponent<AudioLowPassFilter>().cutoffFrequency : 99999f;
            Report("벽에 가리면 먹먹하다", shut < 2500f, $"{shut:F0}Hz"); UnityEngine.Object.Destroy(wall); yield return 2f;

            for (int k = 0; k < 40; k++) Sound.Play("impact/rock", ear + ahead * (3f + k * 0.1f)); yield return 0.03f; int rocks = UnityEngine.Object.FindObjectsByType<AudioSource>(FindObjectsSortMode.None).Count(s => s.isPlaying && s.clip != null && s.clip.name.StartsWith("rock")); Report("동시에 나는 수를 지킨다", rocks > 1 && rocks <= bank.Find("impact/rock").limit, $"{rocks}개"); yield return 1f;
            foreach (SurfaceKind s in Enum.GetValues(typeof(SurfaceKind))) Impacts.Hit(ear + ahead * 4f, s, 30f); yield return 0.03f; Report("재질마다 탄착 소리가 난다", Sound.Playing >= 5, $"{Sound.Playing}개"); yield return 1f;

            float before = GameSettings.Now.volume[(int)SoundGroup.Effects]; GameSettings.Now.volume[(int)SoundGroup.Effects] = 0.5f; Sound.Play("weapon/rifle_shot", ear + ahead * 2f); yield return 0.05f; float half = Loud("rifle_shot", out a); GameSettings.Now.volume[(int)SoundGroup.Effects] = before; Report("설정 음량이 듣는다", Mathf.Abs(half / near - 0.25f / Mathf.Max(0.01f, before * before)) < 0.05f, $"{half / near:F2}배"); yield return 2f;

            WeaponData flame = Asset<WeaponData>("flamethrower"); if (flame != null)
            {
                for (int k = 0; k < 12; k++) { WeaponSounds.Play(SoundCue.Shot, ear + ahead, 1f, flame); yield return 0.1f; } Report("화염은 하나로 이어진다", Loud("flame_loop", out a) > 0f && Sound.Playing <= 3, $"{Sound.Playing}개"); yield return 1.5f; Report("화염이 멎는다", Loud("flame_loop", out a) < 0f);
            }
            else Report("화염방사기 데이터가 있다", false); GrenadeData fire = Asset<GrenadeData>("fire"); if (fire != null) { WeaponSounds.Play(SoundCue.Ignite, ear + ahead * 5f, 3f, fire); yield return 1f; Report("불 구역이 타는 소리", Loud("fire_loop", out a) > 0f); }

            AmbienceMixer mix = UnityEngine.Object.FindFirstObjectByType<AmbienceMixer>(); yield return 3f; Report("바깥 배경이 들린다", mix.Level("ambience/wasteland_day") + mix.Level("ambience/wasteland_night") > 0.3f); var room = new GameObject("Room").AddComponent<Indoor>(); room.transform.position = ear; yield return 3f;
            Report("실내에서 배 안 배경으로 바뀐다", mix.Level("ambience/ship") > 0.9f && Sound.Inside > 0.9f, $"{mix.Level("ambience/ship"):F2}"); UnityEngine.Object.Destroy(room.gameObject); yield return 2f;

            Recorder r = Recorder.Get("GC.Alloc"); r.enabled = false; r.FilterToCurrentThread(); r.enabled = true; for (int k = 0; k < 20; k++) { Sound.Play("impact/dirt", ear + ahead * 3f); Sound.Keep(77, "machine/fan_loop", ear + ahead * 3f); } r.enabled = false; r.CollectFromAllThreads(); Report("소리를 부를 때 할당 없음", r.sampleBlockCount == 0, $"{r.sampleBlockCount}번");
        }


        private static T Asset<T>(string id) where T : ScriptableObject => AssetDatabase.FindAssets("t:" + typeof(T).Name).Select(g => AssetDatabase.LoadAssetAtPath<T>(AssetDatabase.GUIDToAssetPath(g))).FirstOrDefault(x => x is WeaponData w ? w.id == id : x is GrenadeData b && b.id == id);

        /// <summary>Scripts/Audio의 글에서 "갈래/이름" 꼴을 모두 뽑는다.</summary>
        private static string[] KeysInCode() => System.IO.Directory.GetFiles("Assets/Scripts/Audio", "*.cs").SelectMany(f => System.Text.RegularExpressions.Regex.Matches(System.IO.File.ReadAllText(f), "\"((?:weapon|reload|grenade|explosion|impact|step|machine|ship|vehicle|robot|tool|ui|ambience|weather)/[a-z0-9_]+)\"").Select(m => m.Groups[1].Value)).Distinct().ToArray();
    }
}
