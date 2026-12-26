using System;
using System.Collections;
using System.IO;
using RPG.Machines;
using UnityEditor;
using UnityEngine;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>기지 생산 기계가 열리고, 켜지고, 일하고, 꺼지는 모습을 초당 60장으로 찍는다. 폴더 RPG_SHOTS/film_machines, 종은 MACHINES(쉼표), 도는 각의 가운데는 MACHINE_YAW. 판정은 영상으로 한다.</summary>
    public static class MachineFilm
    {
        [MenuItem("RPG/점검/생산 기계 영상")]
        public static void Run() => CheckKit.Run("MachineFilm", () => MakePlayer(new Vector3(0f, .05f, -60f), 180f, PlayerKit.Arms.Owned));

        internal static IEnumerator Script()
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(to)) to = Path.GetFullPath("Temp/Film"); string dir = $"{to}/film_machines"; if (Directory.Exists(dir)) Directory.Delete(dir, true); Directory.CreateDirectory(dir);
            string[] ids = (Environment.GetEnvironmentVariable("MACHINES") ?? "smelter,assembler_arm,ore_crusher,recycler,chem_lab,research_bench,weapon_bench,hydroponics,press_stamper").Split(','); float.TryParse(Environment.GetEnvironmentVariable("MACHINE_YAW") ?? "0", out float middle); int frame = 0;
            var cam = new GameObject("Film").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.fieldOfView = 36f; cam.enabled = false; var hdr = new RenderTexture(1280, 720, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(1280, 720, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr; var page = new Texture2D(1280, 720, TextureFormat.RGB24, false); Time.captureDeltaTime = 1f / 60f;
            foreach (string id in ids)
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{WeaponAssembler.Gear}/base/{id}/machines/{id}.prefab"); if (prefab == null) { Report($"{id}: 프리팹", false); continue; }
                GameObject g = Object.Instantiate(prefab, Vector3.zero, Quaternion.identity); var m = g.GetComponentInChildren<Machine>(); yield return .3f; Bounds b = WeaponAssembler.BoundsOf(g.transform, null); float away = b.extents.magnitude / Mathf.Tan(cam.fieldOfView * .5f * Mathf.Deg2Rad) * 1.12f; int first = frame + 1; float began = Time.time, rest = began + 1f; string story = "", now = ""; int uses = 0; bool worked = false, moved = false;
                while (Time.time - began < 26f)
                {
                    yield return null; float t = Time.time - began; Vector3 way = Quaternion.Euler(-16f, middle + Mathf.Lerp(-55f, 45f, t / 22f), 0f) * Vector3.forward; cam.transform.position = b.center + way * away; cam.transform.LookAt(b.center);
                    cam.Render(); Graphics.Blit(hdr, rt); RenderTexture.active = rt; page.ReadPixels(new Rect(0, 0, 1280, 720), 0, 0); RenderTexture.active = null; File.WriteAllBytes($"{dir}/{++frame:D5}.jpg", page.EncodeToJPG(90));
                    if (m == null) { if (t > 6f) break; continue; } moved |= m.Moving; worked |= m.Now == Machine.State.Working; string s = m.Now + (m.Opened ? "(열림)" : ""); if (s != now) { now = s; story += $" {t:F1}초 {s}"; rest = Time.time + (m.Now == Machine.State.Working ? 7f : 1.2f); }
                    if (m.Moving) rest = Mathf.Max(rest, Time.time + 1f); if (Time.time < rest || !m.CanInteract) { if (uses > 1 && m.Now == Machine.State.Off && !m.Moving && Time.time > rest) break; if (!m.CanInteract && !m.Moving && t > 9f) break; continue; }
                    if (uses > 1 && m.Now == Machine.State.Off && !m.Opened || uses > 6) break; m.Use(); uses++; rest = Time.time + 1.5f;
                }
                Debug.Log($"[Film] {id}: 장 {first}~{frame},{story}"); Report($"{id}: 움직인다", worked || moved, $"일하기 {worked}"); Object.Destroy(g); yield return .2f;
            }
            Time.captureDeltaTime = 0f; Object.Destroy(cam.gameObject); hdr.Release(); rt.Release();
        }
    }
}
