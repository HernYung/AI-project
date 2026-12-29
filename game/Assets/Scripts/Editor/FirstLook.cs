using System;
using System.Collections;
using System.IO;
using System.Linq;
using RPG.World;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 램프를 나와 처음 보는 풍경을 같은 자리에서 여러 안으로 찍는다. 안은 RPG_LOOKS 폴더의 json 하나씩(SkyData에 덮을 값만)이고 도는 동안에만 쓴다. 장면도 에셋도 저장하지 않는다.
    /// 이름이 before면 옛 값, final이면 한낮·노을·밤·아침과 밖의 다른 자리까지 찍는다. 사진은 RPG_SHOTS/look.
    /// </summary>
    public static class FirstLook
    {
        [MenuItem("RPG/점검/첫 풍경 안 찍기")] public static void Run() => RunIn("FirstLook", "Assets/Scenes/Region01.unity");

        private static Camera cam; private static RenderTexture hdr, ldr; private static Texture2D page; private static string dir;

        /// <summary>주인공의 몸, 팔, 헬멧 테두리는 이 사진에 들어오지 않게 끈다. 다시 켜는 코드가 있어 찍기 직전마다 부른다.</summary>
        private static void Hide() { foreach (var b in Man.GetComponentsInChildren<MonoBehaviour>()) if (b is RPG.FirstPerson.PlayerBody or RPG.FirstPerson.Visor) b.enabled = false; foreach (var r in Man.GetComponentsInChildren<Renderer>()) r.enabled = false; foreach (var l in Man.GetComponentsInChildren<Light>()) l.enabled = false; }

        private static IEnumerator Shot(string name, Vector3 from, Vector3 look, float fov)
        {
            Stand(from - Vector3.up * 1.65f); yield return 1.6f; cam.fieldOfView = fov; cam.transform.position = from; cam.transform.LookAt(look); Hide(); for (int i = 0; i < 4; i++) cam.Render();
            Graphics.Blit(hdr, ldr); RenderTexture.active = ldr; page.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{name}.jpg", page.EncodeToJPG(92));
        }

        internal static IEnumerator Script()
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"), looks = Environment.GetEnvironmentVariable("RPG_LOOKS"); dir = (string.IsNullOrEmpty(to) ? Path.GetFullPath("Temp/Shots") : to) + "/look"; Directory.CreateDirectory(dir);
            cam = new GameObject("LookEye").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.enabled = false; hdr = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); ldr = new RenderTexture(1600, 900, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); page = new Texture2D(1600, 900, TextureFormat.RGB24, false); cam.targetTexture = hdr;
            var opening = Object.FindFirstObjectByType<RPG.Story.Opening>(); if (opening != null) { opening.Skip(); yield return 4f; } // 깨어날 때의 번짐이 사진에 섞이지 않게
            var ship = Object.FindFirstObjectByType<ShipController>(); float wide = Man.GetComponentInChildren<Camera>().fieldOfView; Man.GetComponent<RPG.Player.FirstPersonController>().enabled = false; foreach (var r in Man.GetComponentsInChildren<Renderer>()) r.enabled = false; foreach (var c in Object.FindObjectsByType<RPG.Creatures.Creature>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            DayCycle day = DayCycle.I; day.speed = 0f; if (Weather.I != null) { Weather.I.data.autoWeather = false; Weather.I.Set(WeatherKind.Clear, true); } if (ship.DoorPhase < 1f && !ship.DoorMoving) ship.ToggleDoor(); for (float w = 0f; w < 30f && (ship.DoorMoving || ship.DoorPhase < 1f); w += 1f) yield return 1f; Report("화물문이 열렸다", ship.DoorPhase >= 1f);

            // 등이 허공에 뜨지 않게: 가장 높은 안테나 끝으로 옮긴다(지역을 다시 지으면 SkySetup이 한다)
            var lamp = ship.GetComponentsInChildren<MeshRenderer>(true).FirstOrDefault(r => r.name == "Ship Beacon"); Vector3 was = lamp != null ? lamp.transform.position : default; var tip = ship.GetComponentsInChildren<MeshRenderer>().Where(r => r.enabled && r.name != "Glow" && r != lamp).OrderByDescending(r => r.bounds.max.y).First().bounds;
            SkyData made = day.data; string[] files = string.IsNullOrEmpty(looks) ? Array.Empty<string>() : Directory.GetFiles(looks, "*.json").OrderBy(f => f).ToArray(); if (files.Length == 0) files = new[] { "final.json" }; Vector3 left = Vector3.ProjectOnPlane(ship.transform.right, Vector3.up).normalized, ahead = Vector3.ProjectOnPlane(-ship.transform.forward, Vector3.up).normalized; Terrain land = Terrain.activeTerrain;
            Vector3 On(float u, float v, float up) { Vector3 p = ship.transform.position + ahead * u + left * v; p.y = land.SampleHeight(p) + land.transform.position.y + up; return p; }
            if (Environment.GetEnvironmentVariable("RPG_LOOK") == "dusk") // 낮은 해의 반대쪽 하늘. 0은 빛을 끈 것
            {
                SkyData Lit(float k) { SkyData d = Object.Instantiate(made); d.autoWeather = false; for (int n = 0; n < d.keys.Length; n++) d.keys[n].anti *= k; return d; } var steps = new[] { ("0", Lit(0f)), ("1", Lit(1f)), ("2", Lit(1.6f)) }; day.SetHour(17.6f);
                Vector3 out_ = Vector3.ProjectOnPlane(-day.SunDirection, Vector3.up).normalized, at = default; for (float r = 50f; r <= 120f; r += 7f) for (float a = -50f; a <= 50f; a += 10f) { Vector3 p = ship.transform.position + Quaternion.Euler(0f, a, 0f) * out_ * r; p.y = land.SampleHeight(p) + land.transform.position.y + 1.7f; if (at == default || p.y > at.y) at = p; } // 배를 벗어난 높은 자리
                foreach (float hour in new[] { 6.1f, 16.9f, 17.4f, 17.8f, 18.4f }) foreach (var (tag, d) in steps)
                { day.data = d; day.SetHour(hour); yield return .6f; Vector3 s = Vector3.ProjectOnPlane(-day.SunDirection, Vector3.up).normalized; yield return Shot($"dusk_{hour:00.0}_{tag}_back", at, at + s * 10f + Vector3.up * 2.2f, wide); }
                Object.Destroy(cam.gameObject); hdr.Release(); ldr.Release(); yield break;
            }
            foreach (string f in files)
            {
                string name = Path.GetFileNameWithoutExtension(f); SkyData d = Object.Instantiate(made); if (File.Exists(f)) JsonUtility.FromJsonOverwrite(File.ReadAllText(f), d); /* 안이 없으면 지금 에셋 그대로 final */ d.autoWeather = false; day.data = d; day.Reload(); day.SetHour(d.startHour);
                if (lamp != null) { lamp.transform.position = name == "before" ? was : new Vector3(tip.center.x, tip.max.y + .1f, tip.center.z); lamp.transform.localScale = Vector3.one * (name == "before" ? .45f : .16f); }
                Vector3 s = day.SunDirection; Debug.Log($"[Look] {name}: {d.startHour:F1}시, 해 방위 {Mathf.Atan2(s.z, s.x) * Mathf.Rad2Deg:F0} 고도 {Mathf.Asin(s.y) * Mathf.Rad2Deg:F1}, 밝기 {day.Brightness:F2}, 등 {DayCycle.Lamps}"); yield return 1f;
                foreach (var (n, foot) in new[] { ("out", false), ("foot", true) }) { var (from, look) = SiteShots.FirstView(ship, foot); yield return Shot($"{name}_{n}", from, look, wide); }
                if (name != "before" && name != "final") continue; yield return Shot($"{name}_hero", On(56, 40, 1.7f), On(-2, 0, 4), 58f); yield return Shot($"{name}_tail", On(-62, 16, 1.7f), On(-10, 0, 5), 60f);
                if (name != "final") continue; foreach (float hour in new[] { 7.4f, 12f, 17.8f, 20f, 23.5f }) { day.SetHour(hour); yield return 1f; var (from, look) = SiteShots.FirstView(ship, true); yield return Shot($"final_{hour:00.0}_foot", from, look, wide); yield return Shot($"final_{hour:00.0}_hero", On(56, 40, 1.7f), On(-2, 0, 4), 58f); }
            }
            Object.Destroy(cam.gameObject); hdr.Release(); ldr.Release();
        }
    }
}
