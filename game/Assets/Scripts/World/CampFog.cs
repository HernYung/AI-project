using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.Universal;

namespace RPG.World
{
    /// <summary>
    /// 캠프 안개(LVL-0005): 걷힌 땅(areas) 밖에만 옅게 끼고, Unlock으로 하나씩 부드럽게 걷힌다. 날씨의 먼지와 비안개도 여기서 함께 그린다.
    /// 화면 한 장 셰이더(Resources/Sky/CampFog) 하나이고 URP Render Graph 패스로 넣는다. 렌더러 에셋은 건드리지 않는다.
    /// 처음부터 있던 옅은 원경 안개(RenderSettings.fog)는 그대로 두고 그 위에 더한다. 실내(Indoor)에는 끼지 않는다.
    /// </summary>
    public class CampFog : MonoBehaviour
    {
        [Serializable]
        public class Area { public string id, displayName; public Vector3 center; public float radius = 200f; [Tooltip("처음부터 걷혀 있다")] public bool open; [NonSerialized] public float amount; }

        public static CampFog I { get; private set; }
        /// <summary>안개가 걷히기 시작할 때(구역 id).</summary>
        public static event Action<string> Unlocked;

        [Tooltip("지도의 왼쪽 아래(x, z)와 한 변(m)")] public Vector2 mapMin; public float mapSize = 2048f;
        public Area[] areas = Array.Empty<Area>();
        [Header("안 걷힌 땅")]
        [Tooltip("1m마다 끼는 정도. 0.0035면 200m 들어가야 절반이 가려진다")] public float density = 0.0035f;
        [Tooltip("아무리 멀어도 이만큼은 비친다")] [Range(0f, 1f)] public float keep = 0.1f;
        [Tooltip("이 높이(월드 y)까지 가득 끼고, 그 위로 height마다 1/e로 옅어진다")] public float floor; public float height = 95f;
        [Tooltip("걷힌 경계가 흐려지는 너비(m)")] public float soft = 130f;
        [Tooltip("안개를 재는 거리(m)")] public float reach = 1500f;
        [Tooltip("원경 안개 색에 곱하는 값")] public Vector3 tint = new Vector3(0.94f, 0.97f, 1.02f);

        private const int MapPixels = 64;
        private static readonly int ClearId = Shader.PropertyToID("_FogClearTex"), AreaId = Shader.PropertyToID("_FogArea"), LockedId = Shader.PropertyToID("_FogLocked"), LowId = Shader.PropertyToID("_FogLow"), HazeId = Shader.PropertyToID("_FogHaze"), ColorId = Shader.PropertyToID("_FogColor"), HazeColorId = Shader.PropertyToID("_FogHazeColor"), SunColorId = Shader.PropertyToID("_FogSunColor");
        private readonly byte[] pixels = new byte[MapPixels * MapPixels];
        private Texture2D clear;
        private Material mat;
        private Pass pass;
        private float openSeconds = 6f, nextBake;
        private bool moving = true;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Unlocked = null; }

        private void Awake()
        {
            I = this; mat = new Material(Resources.Load<Shader>("Sky/CampFog")); clear = new Texture2D(MapPixels, MapPixels, TextureFormat.R8, false, true) { name = "FogClear", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            foreach (Area a in areas) a.amount = a.open ? 1f : 0f; pass = new Pass(mat); Bake();
        }

        private void OnEnable() => RenderPipelineManager.beginCameraRendering += Enqueue;
        private void OnDisable() => RenderPipelineManager.beginCameraRendering -= Enqueue;
        private void OnDestroy() { if (I == this) I = null; Destroy(mat); Destroy(clear); }

        private Area Find(string id) { foreach (Area a in areas) if (a.id == id) return a; return null; }
        public bool IsOpen(string id) { Area a = Find(id); return a != null && a.open; }

        /// <summary>구역의 안개를 걷는다. 가운데에서 바깥으로 seconds초 동안 번진다. 처음 걷을 때만 true.</summary>
        public bool Unlock(string id, float seconds = 6f)
        {
            Area a = Find(id); if (a == null || a.open) return false; a.open = true; openSeconds = Mathf.Max(0.01f, seconds); moving = true; Unlocked?.Invoke(id); return true;
        }

        /// <summary>저장: 걷힌 구역의 id를 채워 준다.</summary>
        public void Save(List<string> ids) { ids.Clear(); foreach (Area a in areas) if (a.open) ids.Add(a.id); }
        /// <summary>불러오기: 처음부터 걷힌 구역은 그대로 두고, 적힌 구역을 바로 걷는다.</summary>
        public void Load(List<string> ids) { foreach (Area a in areas) { a.open |= ids.Contains(a.id); a.amount = a.open ? 1f : 0f; } Bake(); }

        /// <summary>그 자리가 걷힌 정도 0~1.</summary>
        public float ClearAt(Vector3 p)
        {
            float best = 0f;
            foreach (Area a in areas)
            {
                if (a.amount <= 0f) continue; float dx = p.x - a.center.x, dz = p.z - a.center.z, r = Mathf.Lerp(-soft, a.radius, a.amount), k = Mathf.Clamp01((r + soft - Mathf.Sqrt(dx * dx + dz * dz)) / soft); k = k * k * (3f - 2f * k); if (k > best) best = k;
            }
            return best;
        }

        private void Update()
        {
            if (moving)
            {
                moving = false; foreach (Area a in areas) if (a.open && a.amount < 1f) { a.amount = Mathf.Min(1f, a.amount + Time.deltaTime / openSeconds); moving = true; }
                if (!moving || Time.time >= nextBake) { nextBake = Time.time + 0.05f; Bake(); }
            }
            Push();
        }

        private void Bake()
        {
            float cell = mapSize / MapPixels; for (int z = 0, i = 0; z < MapPixels; z++) for (int x = 0; x < MapPixels; x++, i++) pixels[i] = (byte)(ClearAt(new Vector3(mapMin.x + (x + 0.5f) * cell, 0f, mapMin.y + (z + 0.5f) * cell)) * 255f);
            clear.SetPixelData(pixels, 0); clear.Apply(false);
        }

        private void Push()
        {
            WeatherMix w = Weather.Now; Vector3 fog = new Vector3(0.5f, 0.42f, 0.32f), sun = Vector3.zero; float day = 1f, warm = 0f, low = 0f, thin = 5f, tall = height;
            if (DayCycle.I != null) { SkyKey k = DayCycle.I.Now; fog = k.fog; day = k.sky.y / 0.51f; sun = k.sun; SkyData s = DayCycle.I.data; float slant = Mathf.Clamp01((0.5f - DayCycle.I.SunDirection.y) / 0.33f); warm = k.sunPower * Mathf.Lerp(0.16f, 0.28f, slant) * (1f - w.dim); low = s.lowFog * Mathf.Lerp(0.25f, 1f, slant); thin = s.lowFogHeight; tall = s.valleyHeight; } // 해가 낮을수록 바닥 안개가 짙고 해 쪽이 금색이다
            fog = Vector3.Scale(fog, tint) * (1f - w.dim * 0.45f); Vector3 haze = w.hazeColor * day;
            mat.SetTexture(ClearId, clear); mat.SetVector(AreaId, new Vector4(mapMin.x, mapMin.y, 1f / mapSize, floor)); mat.SetVector(LockedId, new Vector4(density, 1f / Mathf.Max(1f, tall), keep, reach)); mat.SetVector(LowId, new Vector4(low, 1f / Mathf.Max(0.5f, thin), floor - 6f, 700f));
            mat.SetVector(HazeId, new Vector4(w.haze, 260f, Mathf.Clamp01(w.sand * w.sand))); mat.SetVector(ColorId, fog); mat.SetVector(HazeColorId, haze); mat.SetVector(SunColorId, sun * warm);
        }

        private void Enqueue(ScriptableRenderContext context, Camera cam)
        {
            if (cam.cameraType != CameraType.Game && cam.cameraType != CameraType.SceneView || density <= 0f && Weather.Now.haze <= 0f) return;
            UniversalAdditionalCameraData d = cam.GetUniversalAdditionalCameraData(); if (d.renderType == CameraRenderType.Base) d.scriptableRenderer.EnqueuePass(pass);
        }

        /// <summary>불투명한 것과 하늘을 다 그린 뒤, 투명한 것을 그리기 전. 뒤에 그리는 불빛과 입자는 안개에 묻히지 않는다.</summary>
        private class Pass : ScriptableRenderPass
        {
            private class Data { public Material mat; }
            private readonly Material mat;
            public Pass(Material m) { mat = m; renderPassEvent = RenderPassEvent.BeforeRenderingTransparents; profilingSampler = new ProfilingSampler("CampFog"); ConfigureInput(ScriptableRenderPassInput.Depth); }

            public override void RecordRenderGraph(RenderGraph graph, ContextContainer frame)
            {
                var res = frame.Get<UniversalResourceData>(); if (!res.cameraDepthTexture.IsValid()) return;
                using (var b = graph.AddRasterRenderPass<Data>("CampFog", out Data data, profilingSampler))
                {
                    data.mat = mat; b.UseTexture(res.cameraDepthTexture); b.SetRenderAttachment(res.activeColorTexture, 0); // 이미 그린 색 위에 섞는다
                    b.SetRenderFunc(static (Data d, RasterGraphContext c) => c.cmd.DrawProcedural(Matrix4x4.identity, d.mat, 0, MeshTopology.Triangles, 3, 1));
                }
            }
        }
    }
}
