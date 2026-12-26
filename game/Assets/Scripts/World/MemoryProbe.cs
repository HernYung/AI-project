using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Profiling;
using UnityEngine.SceneManagement;

namespace RPG.World
{
    /// <summary>실행 파일을 "-mem 결과.txt"로 켜면 시작 화면, 배 안, 배 밖, 둥지에 차례로 서서 메모리를 적고 꺼진다. 평소에는 아무 일도 하지 않는다. 프로세스 전체와 그래픽 메모리는 바깥 스크립트가 같은 때에 잰다.</summary>
    public class MemoryProbe : MonoBehaviour
    {
        private const float Settle = 8f, Hold = 6f;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Boot()
        {
            string[] a = System.Environment.GetCommandLineArgs(); int i = System.Array.IndexOf(a, "-mem"); if (i < 0 || i + 1 >= a.Length) return;
            var probe = new GameObject("MemoryProbe").AddComponent<MemoryProbe>(); DontDestroyOnLoad(probe.gameObject); probe.StartCoroutine(probe.Run(a[i + 1]));
        }

        private IEnumerator Run(string path)
        {
            Application.runInBackground = true; File.WriteAllText(path, $"# {SystemInfo.graphicsDeviceName}, {Screen.width}x{Screen.height}, 화질 {QualitySettings.names[QualitySettings.GetQualityLevel()]}, 밉 {QualitySettings.globalTextureMipmapLimit}\n", new UTF8Encoding(true));
            yield return new WaitForSecondsRealtime(Settle); yield return Note(path, "시작 화면");
            Mark(path, "불러오기 시작"); RPG.Core.Save.NewGame("Region01"); float from = Time.realtimeSinceStartup; while (Time.realtimeSinceStartup - from < 120f && (SceneManager.GetActiveScene().name != "Region01" || Camera.main == null)) yield return null; Mark(path, $"불러오기 끝 {Time.realtimeSinceStartup - from:F1}초");
            yield return new WaitForSecondsRealtime(3f); var opening = FindFirstObjectByType<RPG.Story.Opening>(); if (opening != null) opening.Skip(); yield return new WaitForSecondsRealtime(2f);
            var ship = FindFirstObjectByType<ShipController>(); Camera cam = Camera.main; var player = cam.GetComponentInParent<RPG.Player.FirstPersonController>(); player.enabled = false; player.GetComponent<CharacterController>().enabled = false;
            Vector3 W(float x, float y, float z) => ship.transform.TransformPoint(new Vector3(-x, z, -y)); Vector3 Up(Vector3 p, float up) { p.y = Terrain.activeTerrain.SampleHeight(p) + Terrain.activeTerrain.transform.position.y + up; return p; }
            foreach (var (name, eye, look) in new[] { ("배 안", W(0f, 11.5f, 10.8f), W(0f, 15f, 10.5f)), ("배 밖", Up(W(-34f, -14f, 0f), 1.7f), W(0f, 2f, 10f)), ("둥지 근처", Up(new Vector3(1010f, 0f, 1240f), 1.7f), Up(new Vector3(1064f, 0f, 1280f), 4f)) })
            {
                float end = Time.realtimeSinceStartup + Settle; while (Time.realtimeSinceStartup < end) { player.transform.position = eye - (cam.transform.position - player.transform.position); cam.transform.rotation = Quaternion.LookRotation(look - eye); yield return null; } yield return Note(path, name);
            }
            Mark(path, "끝"); Application.Quit();
        }

        private static void Mark(string path, string text) => File.AppendAllText(path, $"@{System.DateTime.Now:HH:mm:ss.fff}|{text}\n");

        /// <summary>한 자리의 값: 엔진이 잡은 양, 종류별 합, 큰 것 열 가지. 크기는 형식과 크기로 셈한 값이다(출시판에서는 엔진이 물건마다의 크기를 알려 주지 않는다).</summary>
        private static IEnumerator Note(string path, string place)
        {
            Mark(path, place); var all = new List<(string kind, string name, long size, string note)>();
            foreach (Texture t in Resources.FindObjectsOfTypeAll<Texture>())
            {
                if (t is RenderTexture r) { if (!r.IsCreated()) continue; long s = (long)r.width * r.height * Mathf.Max(1, r.volumeDepth) * (r.dimension == UnityEngine.Rendering.TextureDimension.Cube ? 6 : 1) * r.antiAliasing * (Bytes(r.graphicsFormat) + Bytes(r.depthStencilFormat)); all.Add(("그리는 판", r.name, r.useMipMap ? s * 4 / 3 : s, $"{r.width}x{r.height} {r.antiAliasing}배")); continue; }
                int cut = t is Texture2D u && !u.ignoreMipmapLimit ? Mathf.Min(QualitySettings.globalTextureMipmapLimit, t.mipmapCount - 1) : 0, deep = t is Texture2DArray a ? a.depth : t is Texture3D v ? v.depth : t is Cubemap ? 6 : 1; long one = 0; for (int m = cut; m < t.mipmapCount; m++) one += Level(Mathf.Max(1, t.width >> m), Mathf.Max(1, t.height >> m), t.graphicsFormat); all.Add(("텍스처", t.name, one * deep * (t.isReadable ? 2 : 1), $"{t.width}x{t.height}{(deep > 1 ? "x" + deep : "")} {t.graphicsFormat}{(t.isReadable ? " 본체에도 둠" : "")}"));
            }
            foreach (Mesh m in Resources.FindObjectsOfTypeAll<Mesh>()) { long s = 0; for (int i = 0; i < m.vertexBufferCount; i++) s += (long)m.vertexCount * m.GetVertexBufferStride(i); long index = 0; for (int i = 0; i < m.subMeshCount; i++) index += m.GetIndexCount(i); s += index * (m.indexFormat == UnityEngine.Rendering.IndexFormat.UInt32 ? 4 : 2); all.Add(("모형", m.name, m.isReadable ? s * 2 : s, $"꼭짓점 {m.vertexCount}{(m.isReadable ? " 본체에도 둠" : "")}")); }
            foreach (AudioClip c in Resources.FindObjectsOfTypeAll<AudioClip>()) if (c.loadState == AudioDataLoadState.Loaded && c.loadType == AudioClipLoadType.DecompressOnLoad) all.Add(("소리", c.name, (long)c.samples * c.channels * 2, $"{c.length:F0}초"));
            foreach (TerrainData d in Resources.FindObjectsOfTypeAll<TerrainData>()) all.Add(("지형", d.name, (long)d.heightmapResolution * d.heightmapResolution * 2 + (long)d.alphamapResolution * d.alphamapResolution * d.alphamapLayers + (long)d.detailResolution * d.detailResolution * d.detailPrototypes.Length, $"높이 {d.heightmapResolution}, 칠 {d.alphamapResolution}x{d.alphamapLayers}, 풀 {d.detailResolution}x{d.detailPrototypes.Length}"));
            string M(long b) => (b / 1048576f).ToString("F0", CultureInfo.InvariantCulture); var text = new StringBuilder($"== {place} | 엔진이 쓰는 것 {M(Profiler.GetTotalAllocatedMemoryLong())} / 잡아 둔 것 {M(Profiler.GetTotalReservedMemoryLong())} | C# {M(Profiler.GetMonoUsedSizeLong())}\n");
            text.AppendLine("종류별: " + string.Join(", ", all.GroupBy(x => x.kind).OrderByDescending(g => g.Sum(x => x.size)).Select(g => $"{g.Key} {M(g.Sum(x => x.size))}MB({g.Count()}개)")));
            int n = 0; foreach (var x in all.OrderByDescending(x => x.size).Take(10)) text.AppendLine($"{++n}. {x.kind} {x.name} {M(x.size)}MB {x.note}"); File.AppendAllText(path, text.ToString()); yield return new WaitForSecondsRealtime(Hold);
        }

        private static long Bytes(GraphicsFormat f) => f == GraphicsFormat.None ? 0 : f == GraphicsFormat.D32_SFloat_S8_UInt ? 8 : GraphicsFormatUtility.IsDepthStencilFormat(f) ? 4 : GraphicsFormatUtility.GetBlockSize(f);
        private static long Level(int w, int h, GraphicsFormat f) { if (f == GraphicsFormat.None) return 0; int x = (int)GraphicsFormatUtility.GetBlockWidth(f), y = (int)GraphicsFormatUtility.GetBlockHeight(f); return (long)((w + x - 1) / x) * ((h + y - 1) / y) * GraphicsFormatUtility.GetBlockSize(f); }
    }
}
