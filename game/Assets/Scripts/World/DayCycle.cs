using System;
using RPG.Creatures;
using UnityEngine;
using UnityEngine.Rendering;

namespace RPG.World
{
    /// <summary>
    /// 하루(LVL-0004): 시각을 흘리고 해·달·하늘·둘레 빛·안개 색·비침을 맞춘다. 방향광은 하나뿐이다: 낮에는 해, 밤에는 큰 달의 자리로 옮긴다(옮기는 순간의 세기는 0).
    /// 싸게 하려고 방향과 하늘은 매 프레임, 빛 색은 네 프레임에 한 번, 비침 큐브는 한 프레임에 한 면씩 새로 그린다.
    /// 9시 반~14시 반은 처음 고른 한낮 화면의 값 그대로이고, 12시에는 해와 달의 자리까지 같다.
    /// </summary>
    [DefaultExecutionOrder(-50)]
    public class DayCycle : MonoBehaviour
    {
        public static DayCycle I { get; private set; }
        /// <summary>시각이 한 시간 넘어갈 때(0~23).</summary>
        public static event Action<int> HourChanged;
        /// <summary>밤이 되거나 끝날 때.</summary>
        public static event Action<bool> NightChanged;
        /// <summary>등이 켜질 만큼 어두워지거나(전기 폭풍의 낮 포함) 다시 밝아질 때.</summary>
        public static event Action<bool> LampsChanged;
        public static bool Lamps { get; private set; }

        [Tooltip("비워 두면 Resources/Sky/SkyData")] public SkyData data;
        [Tooltip("비워 두면 RenderSettings.sun")] public Light sun;
        [Tooltip("한낮에 구워 둔 바깥 비침. 밤에는 어둡게 한다")] public ReflectionProbe[] outdoorProbes = Array.Empty<ReflectionProbe>();
        [Tooltip("시간이 흐르는 빠르기 배율. 0이면 멈춘다")] public float speed = 1f;

        /// <summary>지금 시각 0~24.</summary>
        public float Hour { get; private set; }
        /// <summary>며칠째(1부터).</summary>
        public int Day { get; private set; } = 1;
        public bool Night { get; private set; }
        public Vector3 SunDirection { get; private set; }
        public SkyKey Now { get; private set; }
        /// <summary>바깥 밝기: 빛 세기 + 둘레 빛.</summary>
        public float Brightness { get; private set; }

        private const int CubeSize = 64, LightEvery = 4;
        private const float CubeEvery = 0.2f; // 비침을 새로 그리는 간격(게임 시간)
        private static readonly int BaseId = Shader.PropertyToID("_SkyBaseTex"), MoonTexId = Shader.PropertyToID("_SkyMoonTex"), NoiseId = Shader.PropertyToID("_RpgNoise"), SunId = Shader.PropertyToID("_SkySun"), SunColorId = Shader.PropertyToID("_SkySunColor"), Moon1Id = Shader.PropertyToID("_SkyMoon1"), Moon2Id = Shader.PropertyToID("_SkyMoon2"),
            HorizonId = Shader.PropertyToID("_SkyHorizon"), ZenithId = Shader.PropertyToID("_SkyZenith"), SideId = Shader.PropertyToID("_SkySide"), GlowId = Shader.PropertyToID("_SkyGlow"), AntiId = Shader.PropertyToID("_SkyAnti"), RingId = Shader.PropertyToID("_SkyRing"), GiantId = Shader.PropertyToID("_SkyGiant"), TornId = Shader.PropertyToID("_SkyTorn"), SpinId = Shader.PropertyToID("_SkySpin"), CoverId = Shader.PropertyToID("_SkyCover"), CoverColorId = Shader.PropertyToID("_SkyCoverColor"),
            PrecipLightId = Shader.PropertyToID("_RpgPrecipLight"), FaceForwardId = Shader.PropertyToID("_FaceForward"), FaceRightId = Shader.PropertyToID("_FaceRight"), FaceDownId = Shader.PropertyToID("_FaceDown");
        private static readonly Vector3[] Forward = { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back }, Right = { Vector3.back, Vector3.forward, Vector3.right, Vector3.right, Vector3.right, Vector3.left }, Down = { Vector3.down, Vector3.down, Vector3.forward, Vector3.back, Vector3.down, Vector3.down };

        private readonly RenderTexture[] cubes = new RenderTexture[2]; // 보이는 것과 그리는 것
        private Material skyMat, cubeMat;
        private MaterialPropertyBlock face;
        private CommandBuffer cmd;
        private Vector3 sunNoon, moonNoon, smallNoon, pole;
        private SkyKey noon;
        private float[] probeBase;
        private float cubeHour = -99f, flash;
        private int cubeFace = 6, back;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Lamps = false; HourChanged = null; NightChanged = null; LampsChanged = null; }

        /// <summary>data의 해와 달 길을 다시 읽는다(점검에서 값을 바꾼 뒤).</summary>
        public void Reload() { sunNoon = SkyData.Direction(data.sunNoon); moonNoon = SkyData.Direction(data.bigMoonNoon); smallNoon = SkyData.Direction(data.smallMoonNoon); pole = SkyData.Direction(data.pole); noon = data.At(12f); }

        private float outside; private bool waiting = true; // 첫 풍경을 볼 때까지 시각을 붙든다

        private void Awake()
        {
            I = this; if (data == null) data = SkyData.Default; if (sun == null) sun = RenderSettings.sun;
            Reload();
            skyMat = new Material(Resources.Load<Shader>("Sky/Sky")); cubeMat = new Material(Resources.Load<Shader>("Sky/SkyCube")); face = new MaterialPropertyBlock(); cmd = new CommandBuffer { name = "SkyCube" };
            Shader.SetGlobalTexture(BaseId, Resources.Load<Texture2D>("Sky/SkyBase")); Shader.SetGlobalTexture(MoonTexId, Resources.Load<Texture2D>("Sky/Moons")); Shader.SetGlobalTexture(NoiseId, Resources.Load<Texture2D>("Sky/Noise"));
            for (int i = 0; i < 2; i++) { cubes[i] = new RenderTexture(CubeSize, CubeSize, 0, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear) { name = "SkyCube", dimension = TextureDimension.Cube, useMipMap = true, autoGenerateMips = false }; cubes[i].Create(); }
            probeBase = new float[outdoorProbes.Length]; for (int i = 0; i < probeBase.Length; i++) if (outdoorProbes[i] != null) probeBase[i] = outdoorProbes[i].intensity;
            RenderSettings.skybox = skyMat; RenderSettings.sun = sun; RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
            Hour = data.startHour;
        }

        private void Start() => Refresh();

        private void OnDestroy()
        {
            if (I == this) I = null; if (RenderSettings.skybox == skyMat) RenderSettings.skybox = null; if (cubes[0] != null && RenderSettings.customReflectionTexture is RenderTexture) RenderSettings.customReflectionTexture = null;
            foreach (RenderTexture c in cubes) if (c != null) { c.Release(); Destroy(c); }
            Destroy(skyMat); Destroy(cubeMat); cmd?.Dispose();
        }

        private void Update()
        {
            float before = Hour, step = Time.deltaTime * speed * 24f / Mathf.Max(0.01f, data.dayMinutes * 60f); if (waiting) { if (Time.timeSinceLevelLoad > 1f && Indoor.Amount < 0.1f) outside += Time.deltaTime; waiting = outside < data.firstLook; step = 0f; } else if (Day == 1 && Hour >= data.startHour - 0.01f && Hour < 17.8f) step *= data.firstDaySlow; Advance(step);
            flash = Mathf.MoveTowards(flash, 0f, Time.deltaTime * 5f);
            Aim(); if (Time.frameCount % LightEvery == 0 || flash > 0f) Shine(); if ((int)before != (int)Hour) HourChanged?.Invoke((int)Hour);
            if (cubeFace < 6) DrawFace(); else if (Mathf.Abs(Mathf.DeltaAngle(cubeHour * 15f, Hour * 15f)) > CubeEvery * 15f || Weather.Changing && Time.frameCount % 90 == 0) { cubeHour = Hour; cubeFace = 0; }
        }

        private void LateUpdate() { Camera cam = Camera.main; if (cam != null) Indoor.Refresh(cam.transform.position, Time.deltaTime); }

        private void Advance(float hours) { Hour += hours; while (Hour >= 24f) { Hour -= 24f; Day++; } }

        /// <summary>시각을 바로 옮긴다. 하늘과 비침까지 한 번에 새로 만든다.</summary>
        public void SetHour(float hour) { waiting = false; int before = (int)Hour; Hour = Mathf.Repeat(hour, 24f); Refresh(); if (before != (int)Hour) HourChanged?.Invoke((int)Hour); }
        /// <summary>시간을 건너뛴다(잠자기 따위). 자정을 넘으면 날이 바뀐다.</summary>
        public void Skip(float hours) { waiting = false; int before = (int)Hour; Advance(Mathf.Max(0f, hours)); Refresh(); if (before != (int)Hour) HourChanged?.Invoke((int)Hour); }
        /// <summary>저장한 시각으로.</summary>
        public void Restore(int day, float hour) { Day = Mathf.Max(1, day); SetHour(hour); waiting = Day == 1 && Mathf.Abs(hour - data.startHour) < 0.001f; }
        /// <summary>번갯불: 하늘과 둘레가 잠깐 밝아진다.</summary>
        public void Flash(float power) => flash = Mathf.Max(flash, power);

        public void Refresh() { Aim(); Shine(); cubeHour = Hour; cubeFace = 0; while (cubeFace < 6) DrawFace(); }

        /// <summary>해와 달, 별의 자리.</summary>
        private void Aim()
        {
            float turn = (Hour - 12f) * 15f; Quaternion spin = Quaternion.AngleAxis(turn, pole); Vector3 moon = spin * moonNoon, small = spin * smallNoon; SunDirection = spin * sunNoon; SkyKey k = Now = data.At(Hour);
            if (sun != null) sun.transform.rotation = Quaternion.LookRotation(-(k.moonPower > 0f ? moon : SunDirection));
            Shader.SetGlobalVector(SunId, new Vector4(SunDirection.x, SunDirection.y, SunDirection.z, Mathf.Lerp(14f, 60f, k.sunPower / 1.7f) * (1f - Weather.Now.dim * 0.9f))); Shader.SetGlobalVector(SunColorId, k.sun);
            Shader.SetGlobalVector(Moon1Id, Pack(moon, Mathf.Sin(data.bigMoonRadius * Mathf.Deg2Rad))); Shader.SetGlobalVector(Moon2Id, Pack(small, Mathf.Sin(data.smallMoonRadius * Mathf.Deg2Rad)));
            Shader.SetGlobalVector(HorizonId, Pack(k.horizon, turn / 360f)); Shader.SetGlobalVector(ZenithId, Pack(k.zenith, k.stars)); Shader.SetGlobalVector(SideId, Pack(k.side, k.moon)); Shader.SetGlobalVector(GlowId, Pack(k.glow, data.ring)); Shader.SetGlobalVector(AntiId, k.anti);
            Shader.SetGlobalVector(GiantId, Pack(SkyData.Direction(data.giant), data.giantGain > 0f ? Mathf.Sin(data.giantRadius * Mathf.Deg2Rad) : 0f)); Shader.SetGlobalVector(TornId, new Vector4(data.torn * (1f - Weather.Now.cover), data.giantGain, 0f, 0f));
            Shader.SetGlobalMatrix(SpinId, Matrix4x4.Rotate(Quaternion.Inverse(spin))); if (data.ring > 0f) Shader.SetGlobalVector(RingId, Quaternion.AngleAxis(38f, Vector3.right) * Vector3.up);

            bool night = SunDirection.y < Mathf.Sin(data.nightSunAngle * Mathf.Deg2Rad); CreatureWorld.Night = night; if (night != Night) { Night = night; NightChanged?.Invoke(night); }
        }

        /// <summary>빛의 색과 세기. 날씨가 가린 만큼 줄인다.</summary>
        private void Shine()
        {
            SkyKey k = Now; WeatherMix w = Weather.Now; bool moon = k.moonPower > 0f; float open = 1f - w.dim, power = (moon ? k.moonPower : k.sunPower) * open; Vector3 tone = moon ? data.moonLight : k.sun;
            if (sun != null) { sun.color = Gamma(tone); sun.intensity = Mathf.Max(power, 0.001f); } // 0으로 끄면 그림자 셰이더가 바뀌며 끊긴다
            Vector3 veil = Vector3.Lerp(Vector3.one, w.cloud, w.dim * 0.8f) * (1f - w.dim * 0.35f), bolt = new Vector3(0.75f, 0.85f, 1f) * (flash * 0.5f);
            float floor = data.indoorAmbient * Indoor.Amount; Vector3 sky = Vector3.Max(Vector3.Scale(k.sky, veil), noon.sky * floor), equator = Vector3.Max(Vector3.Scale(k.equator, veil), noon.equator * floor), ground = Vector3.Max(Vector3.Scale(k.ground, veil), noon.ground * floor);
            float shade = 1f + data.lowSunShade * Mathf.InverseLerp(-0.02f, 0.1f, SunDirection.y) * (1f - Mathf.InverseLerp(0.4f, 0.65f, SunDirection.y)); sky *= shade; equator *= shade; ground *= shade; // 해가 낮을 때 그늘진 앞땅의 결이 읽히게
            RenderSettings.ambientSkyColor = Gamma(sky + bolt); RenderSettings.ambientEquatorColor = Gamma(equator + bolt * 0.7f); RenderSettings.ambientGroundColor = Gamma(ground + bolt * 0.3f);
            RenderSettings.fogColor = Gamma(Vector3.Scale(k.fog, veil)); RenderSettings.fogDensity = data.farFog * Mathf.Lerp(1f, 2.6f, Mathf.InverseLerp(0.25f, 0.6f, SunDirection.y)); // 해가 높으면 겹친 산이 빛으로 갈리지 않으니 먼지로 물러나게 한다

            float day = Luma(k.sky) / 0.51f; /* 0.51 = 처음 고른 한낮의 하늘빛. 비침과 구름은 그 값에 맞춰 두었다 */ Vector3 cloud = Vector3.Scale(k.sky * 0.75f + tone * (power * 0.12f), w.cloud);
            Vector2 drift = Weather.Shift / 900f; Shader.SetGlobalVector(CoverId, new Vector4(w.cover, 0.96f, drift.x, drift.y)); Shader.SetGlobalVector(CoverColorId, Pack(cloud, flash)); Shader.SetGlobalVector(PrecipLightId, Pack(k.sky * 1.1f + tone * (power * 0.25f) + bolt, 1f));
            for (int i = 0; i < probeBase.Length; i++) if (outdoorProbes[i] != null) outdoorProbes[i].intensity = probeBase[i] * Mathf.Clamp01(day * open + 0.03f);

            Brightness = power * Luma(tone) * Mathf.Clamp01(Mathf.Abs(sun != null ? sun.transform.forward.y : 1f)) + Luma(Vector3.Scale(k.sky, veil)); bool lamps = Brightness < data.lampLight * (Lamps ? 1.25f : 1f); if (lamps != Lamps) { Lamps = lamps; LampsChanged?.Invoke(lamps); }
        }

        /// <summary>물과 금속에 비칠 하늘 큐브의 한 면. 여섯 면이 차면 보이는 것과 바꾼다.</summary>
        private void DrawFace()
        {
            RenderTexture to = cubes[back]; int f = cubeFace++; cmd.Clear(); face.SetVector(FaceForwardId, Pack(Forward[f], CubeSize)); face.SetVector(FaceRightId, Right[f]); face.SetVector(FaceDownId, Down[f]);
            cmd.SetRenderTarget(to, 0, (CubemapFace)f); cmd.SetViewport(new Rect(0f, 0f, CubeSize, CubeSize)); cmd.DrawProcedural(Matrix4x4.identity, cubeMat, 0, MeshTopology.Triangles, 3, 1, face); if (f == 5) cmd.GenerateMips(to);
            Graphics.ExecuteCommandBuffer(cmd); if (f == 5) { RenderSettings.customReflectionTexture = to; back = 1 - back; }
        }

        private static Vector4 Pack(Vector3 v, float w) => new Vector4(v.x, v.y, v.z, w);
        private static float Luma(Vector3 c) => c.x * 0.2126f + c.y * 0.7152f + c.z * 0.0722f;
        public static Color Gamma(Vector3 linear) => new Color(linear.x, linear.y, linear.z).gamma;
    }
}
