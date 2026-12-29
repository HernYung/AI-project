using System;
using System.Collections.Generic;
using System.IO;
using RPG.Creatures;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 하루·안개·날씨 검사. 작은 장면을 스스로 만들어: 한낮이 처음 고른 화면과 같은가, 시간·밤·등·안개 걷기·실내·날씨가 제대로 도는가를 보고, 하루 여덟 시각과 날씨마다 사진을 찍고, 1080p에서 드는 시간을 잰다.
    /// 명령줄(-quit 없이, -nographics 없이): -executeMethod RPG.EditorTools.SkyPlayCheck.Run (사진 폴더 RPG_SHOTS). 첫 지역에서 보려면 SkyPlayCheck.RunRegion
    /// </summary>
    [InitializeOnLoad]
    public static class SkyPlayCheck
    {
        private const string Key = "RPG.SkyPlayCheck", RegionKey = "RPG.SkyPlayCheck.Region";
        private const int W = 1600, H = 900;
        private static readonly (string name, float hour)[] Hours = { ("1_0시", 0f), ("2_4시48분", 4.8f), ("3_6시12분", 6.2f), ("4_7시30분", 7.5f), ("5_12시", 12f), ("6_16시30분", 16.5f), ("7_17시48분", 17.8f), ("8_19시12분", 19.2f) };
        private static IEnumerator<float> script;
        private static float wakeAt;
        private static int errors, hoursHeard, nightsHeard, lampsHeard, unlocked, changed, strikes;
        private static readonly bool[] sounds = new bool[4];
        private static bool failed;
        private static string firstError;
        private static Camera cam;
        private static RenderTexture hdr, ldr;
        private static Texture2D read;
        private static bool Region => SessionState.GetBool(RegionKey, false);

        static SkyPlayCheck()
        {
            if (!SessionState.GetBool(Key, false)) return;
            EditorApplication.update += Tick; Application.logMessageReceived += Listen;
        }

        public static void Run() { SessionState.SetBool(RegionKey, false); BuildScene(); Begin(); }
        public static void RunRegion() { SessionState.SetBool(RegionKey, true); EditorSceneManager.OpenScene("Assets/Scenes/Region01.unity"); foreach (var o in Object.FindObjectsByType<RPG.Story.Opening>(FindObjectsSortMode.None)) o.play = false; if (Object.FindFirstObjectByType<DayCycle>() == null) SkySetup.Apply(); Begin(); }
        private static void Begin() { SessionState.SetBool(Key, true); EditorApplication.EnterPlaymode(); }

        private static void Listen(string text, string trace, LogType type)
        {
            if (type != LogType.Exception && type != LogType.Error && type != LogType.Assert || !EditorApplication.isPlaying) return; errors++; firstError ??= $"{text} {trace}";
        }

        private static void Tick()
        {
            if (!EditorApplication.isPlaying || Time.time < 1f || Time.time < wakeAt) return; script ??= Script();
            try { if (script.MoveNext()) { wakeAt = Time.time + script.Current; return; } } catch (Exception e) { Debug.LogException(e); failed = true; }
            Finish();
        }

        // ---------- 작은 장면 ----------
        private static void BuildScene()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Material Lit(Color c, float smooth = 0.15f, float metal = 0f) { var m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = c }; m.SetFloat("_Smoothness", smooth); m.SetFloat("_Metallic", metal); return m; }
            GameObject Put(PrimitiveType t, Vector3 at, Vector3 size, Material m, Transform parent = null) { var g = GameObject.CreatePrimitive(t); g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<Renderer>().sharedMaterial = m; return g; }
            Material sand = Lit(new Color(0.66f, 0.56f, 0.46f)), rock = Lit(new Color(0.55f, 0.47f, 0.40f)), hull = Lit(new Color(0.78f, 0.76f, 0.71f), 0.4f), metal = Lit(new Color(0.8f, 0.8f, 0.8f), 0.85f, 1f), red = Lit(new Color(0.8f, 0.12f, 0.08f));
            Put(PrimitiveType.Plane, Vector3.zero, new Vector3(400f, 1f, 400f), sand); var r = new System.Random(2); for (int i = 0; i < 90; i++) { float a = (float)r.NextDouble() * 6.28f, q = 14f + (float)r.NextDouble() * 500f, s = 1f + (float)r.NextDouble() * q * 0.05f; Put(PrimitiveType.Cube, new Vector3(Mathf.Cos(a) * q, s * 0.2f, Mathf.Sin(a) * q), new Vector3(s, s, s * 1.4f), rock).transform.rotation = Quaternion.Euler((float)r.NextDouble() * 40f, (float)r.NextDouble() * 360f, 20f); }
            Put(PrimitiveType.Sphere, new Vector3(3f, 1f, 9f), Vector3.one * 2f, hull); Put(PrimitiveType.Sphere, new Vector3(5.6f, 1f, 9.5f), Vector3.one * 2f, metal); Put(PrimitiveType.Cube, new Vector3(0f, 25f, 420f), new Vector3(12f, 50f, 12f), red).name = "Tower";

            var room = new GameObject("Room"); room.transform.position = new Vector3(-7f, 0f, 9f); void Wall(Vector3 at, Vector3 size) => Put(PrimitiveType.Cube, at, size, hull, room.transform); // 앞(+z)이 트인 방
            Wall(new Vector3(-3f, 1.5f, 0f), new Vector3(0.2f, 3f, 6f)); Wall(new Vector3(3f, 1.5f, 0f), new Vector3(0.2f, 3f, 6f)); Wall(new Vector3(0f, 1.5f, -3f), new Vector3(6f, 3f, 0.2f)); Wall(new Vector3(0f, 3f, 0f), new Vector3(6.2f, 0.2f, 6.2f));
            var inside = room.AddComponent<Indoor>(); inside.center = new Vector3(0f, 1.5f, 0f); inside.size = new Vector3(6f, 3f, 6f);
            var lamp = new GameObject("Lamp"); lamp.transform.position = new Vector3(-3.6f, 3.2f, 12.4f); lamp.transform.rotation = Quaternion.LookRotation(new Vector3(0.7f, -1f, 0.5f)); var l = lamp.AddComponent<Light>(); l.type = LightType.Spot; l.range = 24f; l.intensity = 40f; l.spotAngle = 110f; l.color = new Color(1f, 0.88f, 0.72f); lamp.AddComponent<NightLight>().lamps = new[] { l };

            var leaf = new Material(Shader.Find("RPG/Foliage")); leaf.SetFloat("_Cull", 0f); leaf.color = new Color(0.45f, 0.48f, 0.22f); Mesh blade = Blade(); // 풀
            for (int i = 0; i < 500; i++) { var g = new GameObject("grass"); g.transform.SetPositionAndRotation(new Vector3((float)r.NextDouble() * 8f + 1f, 0f, (float)r.NextDouble() * 5f + 3.5f), Quaternion.Euler(0f, (float)r.NextDouble() * 360f, 0f)); g.AddComponent<MeshFilter>().sharedMesh = blade; g.AddComponent<MeshRenderer>().sharedMaterial = leaf; }

            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.shadows = LightShadows.Soft; sun.shadowStrength = 0.95f; RenderSettings.sun = sun; Old(sun);
            var v = new GameObject("Global Volume").AddComponent<Volume>(); v.isGlobal = true; v.sharedProfile = AssetDatabase.LoadAssetAtPath<VolumeProfile>("Assets/World/Region01/Region01_Volume.asset");
            var sky = new GameObject("Sky and Weather"); sky.AddComponent<DayCycle>().sun = sun; sky.AddComponent<Weather>(); var fog = sky.AddComponent<CampFog>(); fog.mapMin = new Vector2(-1024f, -1024f); fog.floor = 6f;
            fog.areas = new[] { new CampFog.Area { id = "camp", radius = 150f, open = true }, new CampFog.Area { id = "tower", center = new Vector3(0f, 0f, 420f), radius = 300f } };
        }

        private static Mesh Blade()
        {
            var m = new Mesh { name = "Blade", vertices = new[] { new Vector3(-0.03f, 0f), new Vector3(0.03f, 0f), new Vector3(0f, 0.55f, 0.08f) }, normals = new[] { Vector3.up, Vector3.up, Vector3.up }, uv = new[] { Vector2.zero, Vector2.right, Vector2.up }, triangles = new[] { 0, 2, 1 } }; m.RecalculateTangents(); return m;
        }

        /// <summary>처음 고른 한낮: RegionBuilder.CreateSky와 같은 값. 이것과 12시를 견준다.</summary>
        private static void Old(Light sun)
        {
            float lon = (0.5f - 0.5997f) * 2f * Mathf.PI, el = 37.9f * Mathf.Deg2Rad; sun.color = new Color(1f, 0.95f, 0.87f); sun.intensity = 1.7f; sun.transform.rotation = Quaternion.LookRotation(-new Vector3(Mathf.Cos(lon) * Mathf.Cos(el), Mathf.Sin(el), Mathf.Sin(lon) * Mathf.Cos(el)));
            RenderSettings.skybox = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Region01/M_Sky.mat"); RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.customReflectionTexture = AssetDatabase.LoadAssetAtPath<Cubemap>("Assets/World/Region01/SkyReflection.asset"); RenderSettings.reflectionIntensity = 0.8f;
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(0.52f, 0.51f, 0.50f).gamma; RenderSettings.ambientEquatorColor = new Color(0.48f, 0.45f, 0.41f).gamma; RenderSettings.ambientGroundColor = new Color(0.34f, 0.30f, 0.26f).gamma;
            RenderSettings.fog = true; RenderSettings.fogMode = FogMode.ExponentialSquared; RenderSettings.fogDensity = 0.00055f; RenderSettings.fogColor = new Color(0.74f, 0.68f, 0.60f);
        }

        // ---------- 검사 ----------
        private static IEnumerator<float> Script()
        {
            foreach (string s in new[] { "Sky/Sky", "Sky/SkyCube", "Sky/CampFog", "Sky/Precip", "Sky/Glow" }) { var sh = Resources.Load<Shader>(s); Report($"셰이더 {s}", sh != null && sh.isSupported && !ShaderUtil.ShaderHasError(sh), ""); }
            Shader leaf = Shader.Find("RPG/Foliage"); Report("셰이더 Foliage", leaf != null && leaf.isSupported && !ShaderUtil.ShaderHasError(leaf), "");
            DayCycle day = DayCycle.I; Weather weather = Weather.I; CampFog fog = CampFog.I; if (day == null || weather == null || fog == null) { Report("하늘 물체가 있다", false, ""); yield break; }
            bool auto = weather.data.autoWeather; weather.data.autoWeather = false; weather.Set(WeatherKind.Clear, true); day.speed = 0f; Camera2(); Vector3 home = cam.transform.position; Quaternion look = cam.transform.rotation;
            DayCycle.HourChanged += _ => hoursHeard++; DayCycle.NightChanged += _ => nightsHeard++; DayCycle.LampsChanged += _ => lampsHeard++; CampFog.Unlocked += _ => unlocked++; Weather.Changed += _ => changed++; Weather.Sound += (k, size, _) => { if (size > 0.02f) sounds[(int)k] = true; }; Weather.Struck += _ => strikes++;
            yield return 0.5f;

            // 한낮 = 처음 고른 화면
            day.SetHour(12f); Light sun = day.sun; Vector3 want = SkyData.Direction(day.data.sunNoon); /* 한낮 값은 2026-12-26에 새로 골랐다 */ Color c = sun.color, f = RenderSettings.fogColor, a = RenderSettings.ambientSkyColor.linear, g = RenderSettings.ambientGroundColor.linear;
            Report("한낮 해", Mathf.Abs(sun.intensity - 2.5f) < 0.005f && Near(c, 1f, 0.936f, 0.832f) && Vector3.Angle(-sun.transform.forward, want) < 0.2f, $"세기 {sun.intensity:F3}, 색 {c}, 어긋난 각 {Vector3.Angle(-sun.transform.forward, want):F2}도");
            Report("한낮 둘레 빛과 안개 색", Near(a, 0.263f, 0.315f, 0.399f) && Near(g, 0.179f, 0.152f, 0.126f) && Near(f, 0.708f, 0.665f, 0.605f), $"{a} {g} {f}");
            fog.enabled = false; yield return 0.3f; Color32[] now = Shoot("0_한낮_새하늘"); var keepSky = RenderSettings.skybox; var keepCube = RenderSettings.customReflectionTexture; day.enabled = false; Old(sun); Color32[] before = Shoot("0_한낮_처음"); float gap = Gap(now, before, 0, H), gapSky = Gap(now, before, H * 3 / 4, H);
            Debug.Log($"[SkyCheck] 맨 처음 화면과의 차이 {gap:F2}/255, 하늘 쪽 {gapSky:F2}/255"); Report("낮은 해의 반대쪽 빛은 한낮과 밤에 꺼진다", day.data.At(12f).anti == Vector3.zero && day.data.At(23f).anti == Vector3.zero && day.data.At(17.8f).anti.x > .3f, ""); RenderSettings.skybox = keepSky; RenderSettings.customReflectionTexture = keepCube; day.enabled = true; fog.enabled = true; day.Refresh(); yield return 0.2f;
            float noonLight = Mean(now, 0, H / 3);

            // 시간
            hoursHeard = 0; float h0 = day.Hour; day.speed = day.data.dayMinutes * 60f / 24f; yield return 2f; day.speed = 0f; float went = day.Hour - h0; Report("시간이 흐른다", went > 1.2f && went < 3.5f && hoursHeard >= 1, $"2초에 {went:F1}시간, 시각 알림 {hoursHeard}번");
            int d0 = day.Day; day.SetHour(20f); day.Skip(10f); Report("건너뛰면 날이 바뀐다", day.Day == d0 + 1 && Mathf.Abs(day.Hour - 6f) < 0.01f, $"{day.Day}일째 {day.Hour:F1}시");
            day.SetHour(12f); yield return 4.5f; nightsHeard = lampsHeard = 0; bool dayFlag = CreatureWorld.Night; var lights = Object.FindObjectsByType<NightLight>(FindObjectsSortMode.None); int litDay = Count(lights); day.SetHour(0f); yield return 5f; int litNight = Count(lights);
            Report("밤 신호", !dayFlag && CreatureWorld.Night && day.Night && nightsHeard == 1, $"알림 {nightsHeard}번"); Report("밤에 등이 켜진다", lights.Length > 0 && litDay == 0 && litNight == lights.Length && lampsHeard == 1, $"낮 {litDay}, 밤 {litNight}/{lights.Length}"); Report("밤에는 달이 비춘다", sun.intensity > 0.1f && sun.transform.forward.y < -0.3f, $"세기 {sun.intensity:F2}, 고도 {Mathf.Asin(-sun.transform.forward.y) * Mathf.Rad2Deg:F0}도");

            // 여덟 시각
            float darkest = 255f; foreach (var (name, hour) in Hours) { day.SetHour(hour); yield return 4f; Color32[] p = Shoot(name); darkest = Mathf.Min(darkest, Mean(p, 0, H / 3)); }
            Report("밤이 너무 캄캄하지 않다", darkest > 18f && darkest < noonLight * 0.7f, $"가장 어두운 땅 {darkest:F0}/255, 한낮 {noonLight:F0}/255"); day.SetHour(12f);

            // 안개
            if (!Region)
            {
                Vector3 tower = new Vector3(0f, 0f, 420f); cam.transform.SetPositionAndRotation(new Vector3(0f, 1.7f, 20f), Quaternion.LookRotation(new Vector3(0f, 0.045f, 1f))); yield return 0.2f; Color32[] hazy = Shoot("a_안개"); float red0 = Redness(hazy);
                bool first = fog.Unlock("tower", 1.5f), again = fog.Unlock("tower"); yield return 0.75f; float half = fog.ClearAt(new Vector3(0f, 0f, 260f)); yield return 1.2f; Color32[] open = Shoot("b_안개_걷힘"); float red1 = Redness(open);
                Report("먼 탑이 안개에 흐리지만 보인다", red0 > 3f && red0 < red1 * 0.85f, $"붉은 정도 {red0:F0} → 걷은 뒤 {red1:F0}"); Report("안개가 걷힌다", first && !again && unlocked == 1 && fog.IsOpen("tower") && fog.ClearAt(tower) > 0.99f && half < 0.99f, $"중간에 {half:F2}");
                var ids = new List<string>(); fog.Save(ids); Report("걷힌 구역 저장", ids.Count == 2 && ids.Contains("tower"), string.Join(", ", ids));

                Vector3 room = new Vector3(-7f, 1.6f, 9f); cam.transform.SetPositionAndRotation(room, Quaternion.LookRotation(Vector3.back)); yield return 0.3f; weather.Set(WeatherKind.Sandstorm, true); yield return 1f; Color32[] storm = Shoot(null); fog.enabled = false; Color32[] bare = Shoot(null); fog.enabled = true;
                float inGap = Gap(storm, bare, 0, H); cam.transform.SetPositionAndRotation(room, Quaternion.LookRotation(Vector3.forward)); Color32[] door = Shoot("c_방에서_본_모래폭풍"); fog.enabled = false; float outGap = Gap(door, Shoot(null), H / 2, H); fog.enabled = true; Report("실내에는 안개가 없고 밖은 보인다", inGap < 0.5f && outGap > 5f, $"방 안 {inGap:F2}/255, 문밖 {outGap:F1}/255"); Report("실내 표시", Indoor.Amount > 0.9f, $"{Indoor.Amount:F2}");
            }

            // 날씨
            cam.transform.SetPositionAndRotation(home, look); foreach (WeatherType t in weather.data.weathers)
            {
                changed = 0; weather.Set(WeatherKind.Clear, true); bool clear = t.kind == WeatherKind.Clear; changed = 0; weather.Set(t.kind, true); yield return 2.5f; if (t.kind == WeatherKind.ElectricStorm) weather.StrikeAt(cam.transform.position + cam.transform.forward * 260f); Shoot($"w_{(int)t.kind}_{t.displayName}");
                Report($"날씨 {t.displayName}", weather.Kind == t.kind && Mathf.Approximately(Weather.Sight, t.mix.sight) && Mathf.Approximately(Weather.Hearing, t.mix.hearing) && Weather.Wind.magnitude > t.mix.wind * 0.3f && (clear || changed == 1), $"바람 {Weather.Wind.magnitude:F1}m/s, 시야 {Weather.Sight:P0}, 청각 {Weather.Hearing:P0}");
            }
            weather.Set(WeatherKind.Clear); yield return 0.3f; Report("날씨가 천천히 넘어간다", Weather.Changing && Weather.Now.dim > 0.5f, $"가림 {Weather.Now.dim:F2}"); yield return 2.5f; Report("소리 자리", sounds[0] && sounds[1] && sounds[2] && sounds[3], $"바람 {sounds[0]}, 비 {sounds[1]}, 모래 {sounds[2]}, 천둥 {sounds[3]}"); Report("번개", strikes > 0, $"{strikes}번");
            day.SetHour(0f); foreach (WeatherKind k in new[] { WeatherKind.Sandstorm, WeatherKind.ElectricStorm }) { weather.Set(k, true); yield return 2f; Shoot($"x_밤_{weather.data.Find(k).displayName}"); } // 밤의 거친 날씨

            // 드는 시간: 1080p로 여러 장 그려 켠 것과 끈 것의 차이를 잰다(GPU가 끝날 때까지 기다린다)
            day.SetHour(12f); weather.Set(WeatherKind.Clear, true); yield return 0.5f; fog.enabled = false; float none = Cost(); fog.enabled = true; float camp = Cost(); weather.Set(WeatherKind.Sandstorm, true); yield return 0.5f; float worst = Cost(); weather.Set(WeatherKind.JungleRain, true); yield return 0.5f; float wet = Cost(); weather.Set(WeatherKind.Clear, true);
            day.SetHour(0f); float nightSky = Cost(); day.SetHour(12f); Debug.Log($"[SkyCheck] 1080p 한 장: 안개 끔 {none:F2}ms, 캠프 안개 +{camp - none:F2}ms, 모래폭풍 +{worst - none:F2}ms, 정글 비 +{wet - none:F2}ms, 밤하늘(등 포함) {nightSky - camp:+0.00;-0.00}ms"); Report("날씨까지 1.5ms 아래", Mathf.Max(worst, wet) - none < 1.5f, "편집기에서 잰 어림값");
            weather.data.autoWeather = auto;
        }

        private static void Camera2()
        {
            foreach (Camera old in Object.FindObjectsByType<Camera>(FindObjectsSortMode.None)) old.enabled = false; cam = new GameObject("ShotCam") { tag = "MainCamera" }.AddComponent<Camera>(); cam.nearClipPlane = 0.08f; cam.farClipPlane = 4000f; cam.fieldOfView = 70f;
            var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; d.antialiasingQuality = AntialiasingQuality.High;
            hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); ldr = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); read = new Texture2D(W, H, TextureFormat.RGB24, false); cam.targetTexture = hdr;
            var ship = Object.FindFirstObjectByType<ShipController>();
            if (ship != null) { Vector3 S(float x, float y, float z) => ship.transform.TransformPoint(ShipAssembler.Local(x, y, z)); Vector3 p = S(-44f, 46f, 0f); if (Terrain.activeTerrain != null) p.y = Terrain.activeTerrain.SampleHeight(p) + Terrain.activeTerrain.transform.position.y + 1.65f; cam.transform.SetPositionAndRotation(p, Quaternion.LookRotation(S(0f, 0f, 13f) - p)); }
            else cam.transform.SetPositionAndRotation(new Vector3(0f, 1.7f, -1f), Quaternion.LookRotation(new Vector3(0.04f, 0.10f, 1f)));
        }

        private static Color32[] Shoot(string name)
        {
            for (int i = 0; i < 3; i++) cam.Render(); Graphics.Blit(hdr, ldr); RenderTexture old = RenderTexture.active; RenderTexture.active = ldr; read.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old;
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (name != null && !string.IsNullOrEmpty(dir)) { Directory.CreateDirectory(dir); File.WriteAllBytes($"{dir}/sky_{(Region ? "r" : "s")}_{name}.jpg", read.EncodeToJPG(90)); }
            return read.GetPixels32();
        }

        private static float Cost()
        {
            var big = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var dot = new Texture2D(1, 1, TextureFormat.RGBAHalf, false); cam.targetTexture = big;
            void Sync() { RenderTexture old = RenderTexture.active; RenderTexture.active = big; dot.ReadPixels(new Rect(0, 0, 1, 1), 0, 0); RenderTexture.active = old; }
            for (int i = 0; i < 20; i++) cam.Render(); Sync(); var watch = System.Diagnostics.Stopwatch.StartNew(); const int n = 150; for (int i = 0; i < n; i++) cam.Render(); Sync(); float ms = (float)watch.Elapsed.TotalMilliseconds / n;
            cam.targetTexture = hdr; big.Release(); Object.Destroy(big); Object.Destroy(dot); return ms;
        }

        private static bool Near(Color c, float r, float g, float b) => Mathf.Abs(c.r - r) < 0.006f && Mathf.Abs(c.g - g) < 0.006f && Mathf.Abs(c.b - b) < 0.006f;
        private static int Count(NightLight[] all) { int n = 0; foreach (NightLight l in all) if (l.On) n++; return n; }
        /// <summary>아래에서 y0~y1 줄의 평균 밝기와, 두 사진의 평균 차이.</summary>
        private static float Mean(Color32[] p, int y0, int y1) { double s = 0; for (int i = y0 * W; i < y1 * W; i++) s += p[i].r + p[i].g + p[i].b; return (float)(s / 3 / ((y1 - y0) * W)); }
        private static float Gap(Color32[] a, Color32[] b, int y0, int y1) { double s = 0; for (int i = y0 * W; i < y1 * W; i++) s += Mathf.Abs(a[i].r - b[i].r) + Mathf.Abs(a[i].g - b[i].g) + Mathf.Abs(a[i].b - b[i].b); return (float)(s / 3 / ((y1 - y0) * W)); }
        /// <summary>화면 한가운데에서 가장 붉은 점: 탑이 얼마나 또렷한가.</summary>
        private static float Redness(Color32[] p) { float best = 0f; for (int y = H / 2 - 60; y < H / 2 + 60; y++) for (int x = W / 2 - 30; x < W / 2 + 30; x++) { Color32 c = p[y * W + x]; best = Mathf.Max(best, c.r - (c.g + c.b) * 0.5f); } return best; }

        private static void Report(string what, bool ok, string note) { failed |= !ok; Debug.Log($"[SkyCheck] {(ok ? "통과" : "실패")}: {what} {note}"); }

        private static void Finish()
        {
            Report("도는 동안 오류 기록 없음", errors == 0, errors == 0 ? "" : $"{errors}건, 처음: {firstError}"); Debug.Log($"[SkyCheck] 끝: {(failed ? "실패한 항목이 있다" : "모두 통과")}");
            EditorApplication.update -= Tick; Application.logMessageReceived -= Listen; SessionState.SetBool(Key, false); if (Application.isBatchMode) RunMany.Exit(failed ? 3 : 0); else EditorApplication.ExitPlaymode();
        }
    }
}
