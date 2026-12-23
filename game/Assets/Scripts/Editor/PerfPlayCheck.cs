using System;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역을 편집기에서 플레이하며 PerfProbe의 자리마다 그리기 수, 삼각형, 프레임 시간을 어림으로 잰다. 절대값은 실행 파일과 다르니 같은 방법으로 잰 앞뒤만 견준다.
    /// 환경 변수 RPG_PERF = 결과 csv. 명령줄(-quit 없이): -executeMethod RPG.EditorTools.PerfPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class PerfPlayCheck
    {
        private const string Key = "RPG.PerfPlayCheck";
        private static bool begun;

        static PerfPlayCheck() { if (SessionState.GetBool(Key, false)) EditorApplication.update += Tick; }

        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); foreach (var o in Object.FindObjectsByType<RPG.Story.Opening>(FindObjectsSortMode.None)) o.play = false;
            SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode();
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f) return; if (!begun) { begun = true; PerfProbe.Begin(Environment.GetEnvironmentVariable("RPG_PERF")); return; } if (!PerfProbe.Done && Time.time < 600f) return;
            EditorApplication.update -= Tick; SessionState.SetBool(Key, false); RunMany.Exit(PerfProbe.Done ? 0 : 1);
        }
    }
}
