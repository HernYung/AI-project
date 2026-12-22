using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Unity.Profiling;
using UnityEngine;

namespace RPG.World
{
    /// <summary>실행 파일을 "-perf 결과.csv"로 켜면 정해진 자리마다 카메라를 세우고 프레임 시간을 재어 적은 뒤 꺼진다. 평소에는 아무 일도 하지 않는다.</summary>
    public class PerfProbe : MonoBehaviour
    {
        // 우주선 기준 자리(Blender 좌표 x, y, z)와 바라볼 곳
        private static readonly (string name, Vector3 at, Vector3 look)[] Spots =
        {
            ("함교", new Vector3(0, 18.68f, 20.55f), new Vector3(0, 24f, 20.1f)), ("식당", new Vector3(0, 11.5f, 10.8f), new Vector3(0, 15f, 10.5f)), ("동면실", new Vector3(0, 19.3f, 10.8f), new Vector3(0, 21f, 10.5f)),
            ("격납고 위", new Vector3(0, 9.8f, 10.85f), new Vector3(0, -6f, 6.2f)), ("격납고 뒤에서", new Vector3(1.5f, -9.5f, 7.2f), new Vector3(-.5f, 6f, 7.5f)), ("동력실", new Vector3(0, -11.4f, 8.4f), new Vector3(0, -15f, 8.8f)), ("수경 구역", new Vector3(0, -20.2f, 8.4f), new Vector3(0, -25f, 8f)),
            ("배 밑", new Vector3(0, -24f, 1.8f), new Vector3(0, 0, 6f)), ("배 옆", new Vector3(-34f, -14f, 2f), new Vector3(0, 2f, 10f)), ("배 멀리", new Vector3(-90f, 60f, 4f), new Vector3(0, 0, 10f)), ("황무지", new Vector3(-30f, -30f, 2f), new Vector3(-160f, -90f, 10f)),
        };

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            string[] a = System.Environment.GetCommandLineArgs(); int i = System.Array.IndexOf(a, "-perf");
            if (i >= 0 && i + 1 < a.Length) new GameObject("PerfProbe").AddComponent<PerfProbe>().StartCoroutine(Run(a[i + 1]));
        }

        private static IEnumerator Run(string path)
        {
            QualitySettings.vSyncCount = 0; Application.targetFrameRate = -1; Application.runInBackground = true;
            var opening = FindFirstObjectByType<RPG.Story.Opening>(); if (opening != null) opening.play = false; // Start보다 먼저 온다
            var ship = FindFirstObjectByType<ShipController>(); Camera cam = Camera.main; var player = cam.GetComponentInParent<RPG.Player.FirstPersonController>(); player.enabled = false; player.GetComponent<CharacterController>().enabled = false;
            string[] names = { "Draw Calls Count", "SetPass Calls Count", "Triangles Count", "Shadow Casters Count" }; var counters = new List<ProfilerRecorder>(); foreach (string n in names) counters.Add(ProfilerRecorder.StartNew(ProfilerCategory.Render, n));
            var text = new StringBuilder($"# {SystemInfo.graphicsDeviceName}, {Screen.width}x{Screen.height}, {QualitySettings.names[QualitySettings.GetQualityLevel()]}\n자리,평균ms,느린1%ms,CPUms,GPUms,그리기,SetPass,삼각형(백만),그림자물체\n"); var timing = new FrameTiming[1];
            yield return new WaitForSecondsRealtime(4f);
            foreach (var (name, at, look) in Spots)
            {
                Vector3 W(Vector3 v) => ship.transform.TransformPoint(new Vector3(-v.x, v.z, -v.y)); Vector3 eye = W(at);
                if (at.z < 4.5f) { Vector3 p = eye; p.y = Terrain.activeTerrain.SampleHeight(p) + Terrain.activeTerrain.transform.position.y + at.z; eye = p; }
                player.transform.position = eye - (cam.transform.position - player.transform.position); cam.transform.rotation = Quaternion.LookRotation(W(look) - eye);
                yield return new WaitForSecondsRealtime(2f);
                var frames = new List<float>(); double cpu = 0, gpu = 0; int got = 0; float end = Time.realtimeSinceStartup + 3f;
                while (Time.realtimeSinceStartup < end)
                {
                    yield return null; frames.Add(Time.unscaledDeltaTime * 1000f); FrameTimingManager.CaptureFrameTimings();
                    if (FrameTimingManager.GetLatestTimings(1, timing) == 1 && timing[0].gpuFrameTime > 0) { cpu += timing[0].cpuMainThreadFrameTime; gpu += timing[0].gpuFrameTime; got++; }
                }
                frames.Sort(); float sum = 0; foreach (float f in frames) sum += f; got = Mathf.Max(1, got);
                text.AppendLine(string.Format(CultureInfo.InvariantCulture, "{0},{1:F2},{2:F2},{3:F2},{4:F2},{5},{6},{7:F2},{8}", name, sum / frames.Count, frames[(int)(frames.Count * .99f)], cpu / got, gpu / got, counters[0].LastValue, counters[1].LastValue, counters[2].LastValue / 1e6, counters[3].LastValue));
            }
            File.WriteAllText(path, text.ToString(), new UTF8Encoding(true)); foreach (var c in counters) c.Dispose(); Application.Quit();
        }
    }
}
