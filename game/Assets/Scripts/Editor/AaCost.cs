using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.World;
using Unity.Profiling;
using UnityEditor;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.Universal;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>재기: 가장자리 다듬기 방식마다 프레임 값과 그래픽 메모리, 같은 자리의 사진. 화질 설정은 복사본을 바꿔 끼우고 끝나면 되돌린다.</summary>
    public static class AaCost
    {
        [MenuItem("RPG/점검/가장자리 다듬기 값")] public static void Run() => RunIn("AaCost", "Assets/Scenes/Region01.unity");

        private static readonly (string id, int msaa, AntialiasingMode mode)[] Ways = { ("a_smaa", 1, AntialiasingMode.SubpixelMorphologicalAntiAliasing), ("b_msaa4", 4, AntialiasingMode.None), ("c_msaa2", 2, AntialiasingMode.None), ("d_taa", 1, AntialiasingMode.TemporalAntiAliasing), ("e_msaa4_smaa", 4, AntialiasingMode.SubpixelMorphologicalAntiAliasing), ("f_shadow4096", 1, AntialiasingMode.SubpixelMorphologicalAntiAliasing), ("g_ground", 1, AntialiasingMode.SubpixelMorphologicalAntiAliasing), ("i_msaa4_rough", 4, AntialiasingMode.None), ("j_ground_old", 4, AntialiasingMode.None), ("k_rock_old", 4, AntialiasingMode.None) };

        /// <summary>실제로 그려지는 그림의 샘플 수를 적는다.</summary>
        private class Peek : ScriptableRenderPass
        {
            internal int camera, color, depth; internal string path; private class None { }
            internal Peek() { renderPassEvent = RenderPassEvent.AfterRenderingOpaques; }
            public override void RecordRenderGraph(RenderGraph graph, ContextContainer frame)
            {
                var c = frame.Get<UniversalCameraData>(); var r = frame.Get<UniversalResourceData>(); camera = c.cameraTargetDescriptor.msaaSamples; color = (int)r.activeColorTexture.GetDescriptor(graph).msaaSamples; depth = (int)r.activeDepthTexture.GetDescriptor(graph).msaaSamples; path = typeof(UniversalRenderer).GetProperty("renderingModeActual", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic)?.GetValue(c.renderer)?.ToString() ?? "?";
            }
        }

        internal static IEnumerator Script()
        {
            Terrain land = Terrain.activeTerrain; Material soil = land.materialTemplate; RenderPipelineAsset was = QualitySettings.renderPipeline; float speed = Time.timeScale; string dir = System.Environment.GetEnvironmentVariable("AA_DIR") ?? Path.Combine(Path.GetTempPath(), "aa"); Directory.CreateDirectory(dir); var cost = new Dictionary<string, List<float>>(); var gpuCost = new Dictionary<string, List<float>>(); var memory = new Dictionary<string, long[]>(); var real = new Dictionary<string, int>();
            CustomSampler mark = CustomSampler.Create("AaEye", true); Recorder gpu = mark.GetRecorder(); gpu.enabled = true; using var textures = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Render Textures Bytes"); using var video = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "Gfx Used Memory");
            var ship = Object.FindFirstObjectByType<ShipController>(); Camera main = Camera.main; main.cullingMask = 0; var eye = new GameObject("AaEye").AddComponent<Camera>(); eye.CopyFrom(main); eye.enabled = false; eye.cullingMask = ~0; UniversalAdditionalCameraData from = main.GetUniversalAdditionalCameraData(), to = eye.GetUniversalAdditionalCameraData(); to.renderPostProcessing = from.renderPostProcessing; to.volumeLayerMask = from.volumeLayerMask; to.renderShadows = from.renderShadows; to.antialiasingQuality = AntialiasingQuality.High;
            var peek = new Peek(); void Begin(ScriptableRenderContext c, Camera who) { if (who != eye) return; to.scriptableRenderer.EnqueuePass(peek); var b = new CommandBuffer(); b.BeginSample(mark); c.ExecuteCommandBuffer(b); b.Release(); } void End(ScriptableRenderContext c, Camera who) { if (who != eye) return; var b = new CommandBuffer(); b.EndSample(mark); c.ExecuteCommandBuffer(b); b.Release(); }
            RenderPipelineManager.beginCameraRendering += Begin; RenderPipelineManager.endCameraRendering += End; yield return 3f;
            float Y(Vector3 p) => Terrain.activeTerrain.SampleHeight(p) + Terrain.activeTerrain.transform.position.y; Vector3 Up(Vector3 p, float h) { p.y = Y(p) + h; return p; } Vector3 W(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z));
            var spots = new (string id, Vector3 at, Vector3 look)[] { ("jungle", Up(new Vector3(150f, 0f, 200f), 1.7f), Up(new Vector3(60f, 0f, 90f), 4f)), ("ship_front", Up(W(-14f, 46f, 0f), 1.7f), W(0f, 0f, 9f)), ("ship_inside", W(0f, 11.5f, 10.8f), W(0f, 15f, 10.5f)), Rail(), ("ramp", Up(W(-32f, -3f, 0f), 1.7f), Up(W(-19f, -3f, 0f), .2f)), ("ship_whole", Up(W(-72f, 62f, 0f), 2.5f), W(0f, 0f, 12f)), ("relay_way", Up(new Vector3(594f, 0f, 672f), 1.7f), Up(new Vector3(798f, 0f, 822f), 6f)), Rock("rock_ship", W(-32f, -3f, 0f)), Rock("rock_bow", new Vector3(792f, 0f, 814f)) }; if (float.TryParse(System.Environment.GetEnvironmentVariable("AA_HOUR"), out float hour) && DayCycle.I != null) DayCycle.I.SetHour(hour);
            // 얇은 난간: 눈높이 근처에서 앞이 2.5m 넘게 트인 첫 난간을 고른다
            // 바위가 화면을 채우는 자리: 가까운 큰 바위에서 두 걸음 앞
            (string, Vector3, Vector3) Rock(string id, Vector3 by)
            {
                by.y = Y(by); MeshRenderer big = Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(k => k.sharedMaterials.Any(m => m != null && m.name.StartsWith("M_rocks")) && Vector3.Distance(k.bounds.center, by) < 90f).OrderByDescending(k => Mathf.Min(k.bounds.size.y, 6f) * 10f - Vector3.Distance(k.bounds.center, by) * .3f).FirstOrDefault();
                if (big == null) { Debug.Log($"[Aa] {id}: 90m 안에 큰 바위가 없다"); return (id, Up(by, 1.7f), Up(by + Vector3.forward * 5f, 1.5f)); }
                Vector3 mid = big.bounds.center, way = by - mid; way.y = 0f; way.Normalize(); Vector3 at = Up(mid + way * (new Vector2(big.bounds.extents.x, big.bounds.extents.z).magnitude * .8f + 1.8f), 1.7f); Debug.Log($"[Aa] {id}: {big.name} 크기 {big.bounds.size:F1}, 선 자리 {at:F0}, 셰이더 {big.sharedMaterial.shader.name}"); return (id, at, mid);
            }
            (string, Vector3, Vector3) Rail()
            {
                foreach (var r in ship.GetComponentsInChildren<MeshRenderer>().Where(k => k.name.StartsWith("rail")).OrderBy(k => (k.bounds.center - W(0f, 11.5f, 10.8f)).sqrMagnitude))
                    for (int a = 0; a < 360; a += 45) { Vector3 way = Quaternion.Euler(-12f, a, 0f) * Vector3.forward, from = r.bounds.center + way * .3f; if (!Physics.Raycast(from, way, 2.6f, ~0, QueryTriggerInteraction.Ignore) && Physics.Raycast(from + way * 2.2f, Vector3.down, 2.5f, ~0, QueryTriggerInteraction.Ignore)) return ("rail", from + way * 2.2f, r.bounds.center); }
                return ("rail", W(0f, 11.5f, 10.8f), W(3f, 12f, 10f));
            }
            float At(List<float> v, float q) { if (v.Count == 0) return -1f; var s = v.OrderBy(k => k).ToList(); return s[(int)((s.Count - 1) * q)]; } var clock = new System.Diagnostics.Stopwatch(); var pixel = new Texture2D(1, 1, TextureFormat.RGBAFloat, false); Time.timeScale = 0f; Debug.Log($"[Aa] {SystemInfo.graphicsDeviceName} {SystemInfo.graphicsDeviceType} 화질 {QualitySettings.names[QualitySettings.GetQualityLevel()]} 밉 {QualitySettings.globalTextureMipmapLimit}, GPU 기록 {gpu.isValid}");
            try
            {
                string[] only = (System.Environment.GetEnvironmentVariable("AA_WAYS") ?? "").Split(new[] { ',' }, System.StringSplitOptions.RemoveEmptyEntries); int h = int.TryParse(System.Environment.GetEnvironmentVariable("AA_HEIGHT"), out int tall) ? tall : 1080, w = h * 16 / 9; /* 한 번에 한 크기만: 두 크기를 이어 재면 메모리가 한도를 넘는다 */ var picked = Ways.Where(k => k.id != Ways[0].id && (only.Length == 0 || only.Contains(k.id))).ToArray(); var order = new List<(int pass, (string id, int msaa, AntialiasingMode mode) way)> { (-1, Ways[0]), (0, Ways[0]) }; foreach (var w0 in picked) order.Add((0, w0)); order.Add((1, Ways[0])); foreach (var w0 in picked) order.Add((1, w0)); order.Add((2, Ways[0]));
                foreach (var c in Object.FindObjectsByType<RPG.Creatures.Creature>(FindObjectsSortMode.None)) c.gameObject.SetActive(false); // 생물이 화면에 끼면 값이 달라진다
                string[] near = (System.Environment.GetEnvironmentVariable("AA_SPOTS") ?? "").Split(new[] { ',' }, System.StringSplitOptions.RemoveEmptyEntries); var shiny = ship.GetComponentsInChildren<MeshRenderer>().Where(k => (k.bounds.center - spots[3].Item3).magnitude < 12f).Select(k => (k, k.sharedMaterials)).ToArray(); var dulled = new Dictionary<Material, Material>();
                Material Dull(Material m) { if (m == null || !m.HasProperty("_Smoothness")) return m; if (!dulled.TryGetValue(m, out Material d)) { d = new Material(m); d.SetFloat("_Smoothness", m.GetFloat("_Smoothness") * .6f); dulled[m] = d; } return d; }
                Material[] stones = Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).SelectMany(k => k.sharedMaterials).Where(m => m != null && m.shader.name == "RPG/Rock").Distinct().ToArray(); Shader rock = Shader.Find("RPG/Rock"), lit = Shader.Find("Universal Render Pipeline/Lit"); Debug.Log($"[Aa] 바위 셰이더를 쓰는 재질 {stones.Length}개: {string.Join(", ", stones.Select(m => m.name))}");
                foreach (var (pass, way) in order) // 몸풀기(-1)는 적지 않는다. 지금 설정과 고른 방식을 번갈아 두 바퀴 돌고 지금 설정으로 끝낸다
                {
                    var asset = Object.Instantiate((UniversalRenderPipelineAsset)was); asset.msaaSampleCount = way.msaa; if (way.id == "f_shadow4096") { var so = new SerializedObject(asset); so.FindProperty("m_MainLightShadowmapResolution").intValue = 4096; so.FindProperty("m_Cascade4Split").vector3Value = new Vector3(.045f, .15f, .42f); so.FindProperty("m_ShadowNormalBias").floatValue = .25f; so.ApplyModifiedPropertiesWithoutUndo(); } QualitySettings.renderPipeline = asset; foreach (Material m in stones) m.shader = way.id == "k_rock_old" ? lit : rock; if (way.id == "g_ground") land.materialTemplate = new Material(Shader.Find("RPG/Ground")) { enableInstancing = true }; else if (way.id == "j_ground_old" && Shader.Find("RPG/GroundOld") != null) land.materialTemplate = new Material(soil) { shader = Shader.Find("RPG/GroundOld") }; /* 견줄 옛 땅 셰이더: 잴 때만 넣는 임시 파일 */ else land.materialTemplate = soil; foreach (var (k, plain) in shiny) k.sharedMaterials = way.id == "i_msaa4_rough" ? System.Array.ConvertAll(plain, Dull) : plain; // 반짝임 시험: 배 안 재질의 매끄러움을 낮춘다
                     to.antialiasing = way.mode; eye.allowMSAA = way.msaa > 1;
                    var shot = new RenderTexture(w, h, 24, RenderTextureFormat.DefaultHDR) { antiAliasing = way.msaa }; var flat = new RenderTexture(w, h, 0, RenderTextureFormat.DefaultHDR); eye.targetTexture = shot; eye.aspect = (float)w / h; yield return null;
                    if (pass == 0) // 샘플이 정말 걸렸나: 검은 바탕에 비스듬한 흰 상자만 그려 윤곽의 중간색 점을 센다(후처리 없이)
                    {
                        int mask = eye.cullingMask; CameraClearFlags clear = eye.clearFlags; Color back = eye.backgroundColor; bool post = to.renderPostProcessing; AntialiasingMode mode = to.antialiasing; eye.cullingMask = 1 << 31; eye.clearFlags = CameraClearFlags.SolidColor; eye.backgroundColor = Color.black; to.renderPostProcessing = false; to.antialiasing = AntialiasingMode.None;
                        eye.transform.SetPositionAndRotation(Vector3.up * 900f, Quaternion.identity); var box = GameObject.CreatePrimitive(PrimitiveType.Cube); box.layer = 31; box.transform.SetPositionAndRotation(eye.transform.position + Vector3.forward * 3f, Quaternion.Euler(0f, 0f, 7f)); var white = new Material(Shader.Find("Universal Render Pipeline/Unlit")) { color = Color.white }; box.GetComponent<MeshRenderer>().sharedMaterial = white; for (int i = 0; i < 3; i++) { yield return null; eye.Render(); }
                        Graphics.Blit(shot, flat); RenderTexture.active = flat; var all = new Texture2D(w, h, TextureFormat.RGBAFloat, false); all.ReadPixels(new Rect(0, 0, w, h), 0, 0); RenderTexture.active = null; int part = 0, full = 0; foreach (Color k in all.GetPixels()) if (k.g > .95f) full++; else if (k.g > .04f) part++;
                        Debug.Log($"[Aa] 샘플 {w}x{h} {way.id}|렌더링 {peek.path}, 설정 {asset.msaaSampleCount}, 받는 그림 {shot.antiAliasing}, 카메라 허용 {eye.allowMSAA}, 카메라 서술 {peek.camera}, 실제 색 {peek.color} 깊이 {peek.depth}|흰 점 {full}, 윤곽의 중간색 점 {part}");
                        Object.Destroy(all); Object.Destroy(box); Object.Destroy(white); eye.cullingMask = mask; eye.clearFlags = clear; eye.backgroundColor = back; to.renderPostProcessing = post; to.antialiasing = mode;
                    }
                    foreach (var (spot, at, look) in spots.Where(k => near.Length == 0 || near.Contains(k.id)))
                    {
                        string key = $"{w}x{h} {spot} {way.id}{(pass < 0 ? " 몸풀기" : pass == 0 ? "" : $" {pass + 1}회")}"; if (!cost.ContainsKey(key)) { cost[key] = new List<float>(); gpuCost[key] = new List<float>(); } eye.transform.SetPositionAndRotation(at, Quaternion.LookRotation(look - at)); Time.timeScale = 1f; Man.GetComponent<RPG.Player.FirstPersonController>().enabled = false; Stand(at - Vector3.up * 1.65f); eye.enabled = false; Hide(); for (float until = Time.realtimeSinceStartup + 6f; Time.realtimeSinceStartup < until;) yield return null; Time.timeScale = 0f; // 안개와 먼지는 사람이 선 자리의 것을 따른다
                        Hide(); if (pass < 0) { for (int i = 0; i < 120; i++) { yield return null; eye.Render(); } cost.Remove(key); gpuCost.Remove(key); continue; }
                        void Draw() { eye.Render(); Graphics.Blit(shot, flat); RenderTexture.active = flat; pixel.ReadPixels(new Rect(w / 2, h / 2, 1, 1), 0, 0); RenderTexture.active = null; }
                        for (int i = 0; i < 260; i++) { yield return null; clock.Restart(); Draw(); if (i < 60) continue; cost[key].Add((float)clock.Elapsed.TotalMilliseconds); if (gpu.gpuElapsedNanoseconds > 0) gpuCost[key].Add(gpu.gpuElapsedNanoseconds / 1e6f); }
                        real[key] = peek.color; memory[key] = new[] { textures.LastValue, video.LastValue, Profiler.GetAllocatedMemoryForGraphicsDriver() }; string k = key; Debug.Log($"[Aa] {k}|실제 샘플 {real[k]}|한 장 평균 {cost[k].Average():F2} 가운데 {At(cost[k], .5f):F2} 99% {At(cost[k], .99f):F2}ms|GPU 평균 {(gpuCost[k].Count > 0 ? gpuCost[k].Average() : -1f):F2} 99% {At(gpuCost[k], .99f):F2}ms ({gpuCost[k].Count})|화면 그림 {memory[k][0] / 1048576f:F0} 그래픽 {memory[k][1] / 1048576f:F0} 드라이버 {memory[k][2] / 1048576f:F0}MB");
                        Save(flat, $"{dir}/{spot}_{h}_{way.id}_{pass + 1}.png"); if (pass == 0) { Save(flat, $"{dir}/{spot}_{h}_{way.id}.png"); for (int i = 0; i < 40; i++) { yield return null; eye.transform.position += eye.transform.right * .02f; Draw(); } Save(flat, $"{dir}/{spot}_{h}_{way.id}_move.png"); }
                    }
                    eye.targetTexture = null; shot.Release(); flat.Release(); Object.Destroy(shot); Object.Destroy(flat); QualitySettings.renderPipeline = was; Object.Destroy(asset); yield return null; Resources.UnloadUnusedAssets(); yield return null;
                }
            }
            finally
            {
                land.materialTemplate = soil; QualitySettings.renderPipeline = was; Time.timeScale = speed; RenderPipelineManager.beginCameraRendering -= Begin; RenderPipelineManager.endCameraRendering -= End; gpu.enabled = false;
            }
            Report("재기를 마쳤다", cost.Count >= 3, $"{cost.Count}칸"); Report("화질 설정을 되돌렸다", QualitySettings.renderPipeline == was);
        }

        /// <summary>주인공의 몸, 팔, 총, 눈앞의 헬멧 테두리는 재는 카메라에 들어오지 않게 끈다.</summary>
        private static void Hide() { foreach (var b in Man.GetComponentsInChildren<MonoBehaviour>()) if (b is RPG.FirstPerson.PlayerBody or RPG.FirstPerson.Visor) b.enabled = false; foreach (var r in Man.GetComponentsInChildren<Renderer>()) r.enabled = false; }

        private static void Save(RenderTexture hdr, string path)
        {
            var ldr = RenderTexture.GetTemporary(hdr.width, hdr.height, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); Graphics.Blit(hdr, ldr); RenderTexture.active = ldr; var t = new Texture2D(hdr.width, hdr.height, TextureFormat.RGB24, false); t.ReadPixels(new Rect(0, 0, hdr.width, hdr.height), 0, 0); RenderTexture.active = null; File.WriteAllBytes(path, t.EncodeToPNG()); Object.Destroy(t); RenderTexture.ReleaseTemporary(ldr);
        }
    }
}
