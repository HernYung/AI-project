using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 빌더와 플레이 검사 여러 개를 Unity를 한 번만 켜서 차례로 돌린다. 빌더가 실패하면 멈추고, 검사(…PlayCheck)가 실패하면 적고 다음으로 간다.
    /// 명령줄(-quit 없이): 환경 변수 RPG_RUN="RegionBuilder.BuildFromCommandLine,StoryPlayCheck.Run" -executeMethod RPG.EditorTools.RunMany.Run
    /// 빌더와 검사는 EditorApplication.Exit 대신 RunMany.Exit를 부른다. 혼자 돌 때는 그대로 끝난다.
    /// </summary>
    [InitializeOnLoad]
    public static class RunMany
    {
        private const string Key = "RPG.RunMany", AtKey = Key + ".At", BadKey = Key + ".Bad", SinceKey = Key + ".Since", DoneKey = Key + ".Done";
        private const float MostSeconds = 2400f;
        private static int calm;

        static RunMany() { if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("RPG_RUN"))) AssetDatabase.DesiredWorkerCount = 1; if (Names.Length > 0) EditorApplication.update += Tick; } // 가져오기 일꾼이 여럿 뜨면 메모리가 바닥난다
        private static string[] Names => SessionState.GetString(Key, "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries);
        private static float Now => (float)EditorApplication.timeSinceStartup;

        public static void Run()
        {
            SessionState.SetString(Key, Environment.GetEnvironmentVariable("RPG_RUN") ?? ""); SessionState.SetInt(AtKey, -1); SessionState.SetInt(BadKey, 0); SessionState.SetBool(DoneKey, true); EditorApplication.update += Tick;
        }

        /// <summary>하나가 끝났다.</summary>
        public static void Exit(int code)
        {
            string[] names = Names; if (names.Length == 0) { EditorApplication.Exit(code); return; } if (SessionState.GetBool(DoneKey, false)) return;
            string name = names[SessionState.GetInt(AtKey, 0)]; Debug.Log($"[Many] 끝 {name} 코드 {code}, {Now - SessionState.GetFloat(SinceKey, 0f):F0}초 {DateTime.Now:HH:mm:ss}"); if (code != 0) SessionState.SetInt(BadKey, code); SessionState.SetBool(DoneKey, true);
            if (code != 0 && !name.Contains("PlayCheck")) SessionState.SetInt(AtKey, names.Length); if (EditorApplication.isPlaying) EditorApplication.ExitPlaymode();
        }

        private static void Tick()
        {
            string[] names = Names; if (names.Length == 0) return;
            if (!SessionState.GetBool(DoneKey, false)) { if (Now - SessionState.GetFloat(SinceKey, 0f) > MostSeconds) { Debug.LogError("[Many] 너무 오래 걸린다"); Exit(9); } return; }
            if (EditorApplication.isPlayingOrWillChangePlaymode || EditorApplication.isCompiling || EditorApplication.isUpdating) { calm = 0; return; } if (++calm < 10) return; calm = 0; // 플레이를 빠져나오는 도중에 장면을 열면 예외가 난다
            int at = SessionState.GetInt(AtKey, -1) + 1; if (at >= names.Length) { SessionState.EraseString(Key); /* 텍스처 제한은 여기서 풀지 않는다: 푸는 순간 떠 있는 텍스처를 모두 원래 크기로 다시 올려 3GB가 튄다. 설정 파일은 켠 스크립트(many.sh)가 되돌린다 */ EditorApplication.Exit(SessionState.GetInt(BadKey, 0)); return; }
            SessionState.SetInt(AtKey, at); SessionState.SetFloat(SinceKey, Now); SessionState.SetBool(DoneKey, false); Time.captureDeltaTime = 0f; Time.timeScale = 1f; EditorUtility.UnloadUnusedAssetsImmediate(); GC.Collect(); if (int.TryParse(Environment.GetEnvironmentVariable("RPG_MIPS"), out int mips)) QualitySettings.globalTextureMipmapLimit = names[at].Contains("PlayCheck") || Environment.GetEnvironmentVariable("RPG_LEAN") != null ? mips : 0; /* 텍스처를 줄여 메모리를 아낀다 */ Debug.Log($"[Many] 시작 {names[at]} {DateTime.Now:HH:mm:ss}");
            try
            {
                int dot = names[at].LastIndexOf('.'); MethodInfo m = Type.GetType("RPG.EditorTools." + names[at].Substring(0, dot))?.GetMethod(names[at].Substring(dot + 1), Type.EmptyTypes); if (m == null) throw new MissingMethodException(names[at]);
                m.Invoke(null, null); if (!EditorApplication.isPlayingOrWillChangePlaymode) Exit(0); // 스스로 끝을 알리지 않는 빌더
            }
            catch (Exception e) { Debug.LogException(e); Exit(1); }
        }
    }
}
