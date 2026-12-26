using System.Collections;
using System.IO;
using RPG.Core;
using RPG.Player;
using RPG.Story;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>첫 풍경을 위해 멈춘 시각이 저장하고 불러와도 어긋나지 않는지: 배 안에서, 밖에 나와 풀리기 전에, 풀린 뒤에.</summary>
    public static class SkyHoldCheck
    {
        [MenuItem("RPG/점검/멈춘 시각과 저장")] public static void Run() => RunIn("SkyHold", "Assets/Scenes/Region01.unity");

        private static void Place(bool out_) { var ship = Object.FindFirstObjectByType<ShipController>(); Man.GetComponent<FirstPersonController>().enabled = false; if (!out_) { Stand(ship.transform.TransformPoint(ShipAssembler.Local(0f, 3.6f, ShipAssembler.LowerFloor))); return; } Vector3 p = ship.transform.TransformPoint(ShipAssembler.Local(-30f, -3f, 0f)); Terrain t = Terrain.activeTerrain; p.y = t.SampleHeight(p) + t.transform.position.y; Stand(p); }
        private static IEnumerator Pass(float seconds) { Time.timeScale = 5f; yield return seconds; Time.timeScale = 1f; }
        private static IEnumerator Again(string what)
        {
            float was = DayCycle.I.Hour; bool wrote = Save.Write("slot1"); yield return Until(() => File.Exists(SaveDisk.PathOf("slot1")), 5f); yield return .5f; DayCycle.I.SetHour(3f); bool read = Save.Load("slot1"); yield return .2f; yield return Until(() => !Save.Restoring && DayCycle.I != null, 30f); yield return .3f;
            Report($"{what}: 불러오면 그 시각", wrote && read && Mathf.Abs(DayCycle.I.Hour - was) < .02f, $"{was:F3} → {DayCycle.I.Hour:F3}시 {Save.WhyNot}"); File.Delete(SaveDisk.PathOf("slot1"));
        }

        internal static IEnumerator Script()
        {
            string dir = Path.Combine(Path.GetTempPath(), "RPG_SkyHold"); if (Directory.Exists(dir)) Directory.Delete(dir, true); SaveDisk.Folder = dir; Save.OpenScene = p => EditorSceneManager.LoadSceneInPlayMode("Assets/Scenes/Region01.unity", new LoadSceneParameters(LoadSceneMode.Single));
            Object.FindFirstObjectByType<Opening>().Skip(); yield return 1f; float start = DayCycle.I.Hour; Place(false); yield return Pass(30f); Report("배 안에서는 시각이 멈춘다", DayCycle.I.Hour == start, $"{start:F3} → {DayCycle.I.Hour:F3}"); yield return Again("배 안에서 저장");
            Place(false); yield return Pass(20f); Report("불러온 뒤에도 배 안에서는 멈춘다", Mathf.Abs(DayCycle.I.Hour - start) < .001f, $"{DayCycle.I.Hour:F3}"); Place(true); yield return Pass(90f); Report("밖에 나와 150초 전까지 멈춘다", Mathf.Abs(DayCycle.I.Hour - start) < .001f, $"{DayCycle.I.Hour:F3}"); yield return Again("풀리기 전에 저장");
            Place(true); yield return Pass(120f); Report("불러오면 150초를 처음부터 센다", Mathf.Abs(DayCycle.I.Hour - start) < .001f, $"{DayCycle.I.Hour:F3}"); yield return Pass(60f); float flow = DayCycle.I.Hour; Report("150초가 지나면 흐른다", flow > start + .002f, $"{flow:F3}"); yield return Again("풀린 뒤에 저장");
            Place(true); float a = DayCycle.I.Hour; yield return Pass(60f); Report("풀린 뒤에 저장한 것은 이어서 흐른다", DayCycle.I.Hour > a + .002f, $"{a:F3} → {DayCycle.I.Hour:F3}"); Save.OpenScene = null;
        }
    }
}
