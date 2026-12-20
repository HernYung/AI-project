using RPG.Player;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 첫 지역을 실제 플레이 상태로 돌려 검사한다: 플레이어가 땅에 서는가, 거주 모듈의 문·다리가 순서대로 끝까지 움직이는가.
    /// 명령줄(-quit 없이): -executeMethod RPG.EditorTools.RegionPlayCheck.Run
    /// </summary>
    [InitializeOnLoad]
    public static class RegionPlayCheck
    {
        private const string Key = "RPG.RegionPlayCheck";
        private static int step;
        private static float mark;
        private static HabModule module;

        static RegionPlayCheck()
        {
            if (SessionState.GetBool(Key, false)) EditorApplication.update += Tick;
        }

        public static void Run()
        {
            EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity");
            SessionState.SetBool(Key, true);
            EditorApplication.EnterPlaymode();
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 2f) return;
            if (step == 0)
            {
                var player = Object.FindFirstObjectByType<FirstPersonController>();
                float gap = player.transform.position.y - Terrain.activeTerrain.SampleHeight(player.transform.position);
                Report("플레이어가 땅에 서 있다", player.IsGrounded && Mathf.Abs(gap) < 0.3f, $"땅과의 차이 {gap:F2}m");
                foreach (HabModule m in Object.FindObjectsByType<HabModule>(FindObjectsSortMode.None)) if (!m.WantOpen) module = m;
                Report("처음 자세: 다리 폄, 문 닫힘", module.LegPhase == 1f && module.DoorPhase == 0f, "");
                module.ToggleLegs(); Next();
            }
            else if (Time.time - mark > 20f) { Report($"{step}단계 제한 시간", false, "움직임이 끝나지 않음"); Finish(); }
            else if (step == 1 && module.LegPhase == 0f) { Report("다리 접기", true, $"{Time.time - mark:F1}초"); module.ToggleDoor(); Next(); }
            else if (step == 2 && module.DoorPhase == 1f) { Report("접힌 상태에서 문 열기(다리 → 경사로 → 문)", module.LegPhase == 1f && module.RampPhase == 1f, $"{Time.time - mark:F1}초"); module.ToggleLegs(); Next(); }
            else if (step == 2 && module.DoorPhase > 0f && module.RampPhase < 1f) { Report("안전 순서", false, "경사로보다 문이 먼저 움직임"); Finish(); }
            else if (step == 3 && module.LegPhase < 1f && module.DoorPhase > 0f) { Report("안전 순서", false, "문이 열린 채 다리가 접힘"); Finish(); }
            else if (step == 3 && module.LegPhase == 0f) { Report("열린 상태에서 다리 접기(문 → 경사로 → 다리)", module.RampPhase == 0f, $"{Time.time - mark:F1}초"); Finish(); }
        }

        private static void Next() { step++; mark = Time.time; }
        private static void Report(string what, bool ok, string note) => Debug.Log($"[PlayCheck] {(ok ? "통과" : "실패")}: {what} {note}");

        private static void Finish()
        {
            EditorApplication.update -= Tick;
            SessionState.SetBool(Key, false);
            if (Application.isBatchMode) EditorApplication.Exit(0);
            else EditorApplication.ExitPlaymode();
        }
    }
}
