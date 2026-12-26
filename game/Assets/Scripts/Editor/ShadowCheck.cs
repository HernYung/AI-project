using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Effects;
using RPG.Player;
using RPG.FirstPerson;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using static RPG.EditorTools.CheckKit;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 사진과 값: 그림자가 발에서 떨어지는지. 그림자 설정마다 낮은 해, 보통 해, 높은 해에서 생물과 사람과 가는 막대를 찍고, 막대 밑에서 그림자가 시작되는 거리와 빈 땅의 얼룩을 잰다.
    /// 설정은 복사본을 바꿔 끼우고 되돌린다. 끝에 큰 생물이 내려친 땅도 찍는다. 폴더 RPG_SHOTS/shadow.
    /// </summary>
    public static class ShadowCheck
    {
        [MenuItem("RPG/점검/그림자")] public static void Run() => RunIn("Shadow", CreatureArenaBuilder.ScenePath);

        // 이름, 그림자 지도 크기, 단계 끝(거리 180m에 대한 비율), 깊이 밀기, 면 방향 밀기
        private static readonly (string id, int map, Vector3 split, float depth, float normal)[] Ways = { ("a_old", 2048, new Vector3(.123f, .2926f, .536f), .1f, .5f), ("b_split", 2048, new Vector3(.045f, .15f, .42f), .1f, .5f), ("c_4096", 4096, new Vector3(.045f, .15f, .42f), .1f, .5f), ("d_4096_less", 4096, new Vector3(.045f, .15f, .42f), .1f, .25f), ("e_4096_least", 4096, new Vector3(.045f, .15f, .42f), .05f, .1f) };

        /// <summary>발마다 가장 낮은 점이 땅에서 얼마나 떨어졌는지(cm, 음수는 박힌 것) 적는다. 사람은 좌우 둘, 네발은 넷.</summary>
        internal static void Feet(string who, Transform root, bool four)
        {
            var low = new Dictionary<int, Vector3>(); Vector3 mid = Vector3.zero; var all = new List<Vector3>(); foreach (var s in root.GetComponentsInChildren<SkinnedMeshRenderer>()) { if (!s.enabled) continue; var m = new Mesh(); s.BakeMesh(m, true); foreach (Vector3 v in m.vertices) all.Add(s.transform.TransformPoint(v)); Object.Destroy(m); }
            if (all.Count == 0) { Report(who + " 발을 찾았다", false); return; } float floor = all.Min(q => q.y); var near = all.Where(p => p.y < floor + .25f).ToList(); foreach (Vector3 p in near) mid += p / near.Count;
            foreach (Vector3 p in near) { Vector3 l = root.InverseTransformDirection(p - mid); int k = (l.x > 0f ? 1 : 0) + (four && l.z > 0f ? 2 : 0); if (!low.TryGetValue(k, out Vector3 o) || p.y < o.y) low[k] = p; }
            var body = root.GetComponentInParent<PlayerBody>(); Debug.Log($"[Feet] {who}: " + string.Join(", ", low.OrderBy(k => k.Key).Select(k => { CreatureWorld.Ground(k.Value, .5f, 2f, out RaycastHit h); return $"{(k.Key > 1 ? "앞" : four ? "뒤" : "")}{(k.Key % 2 == 1 ? "오른발" : "왼발")} {(k.Value.y - h.point.y) * 100f:F1}cm"; })) + (body != null ? $", 몸을 내린 거리 {body.Drop * 100f:F1}cm" : ""));
        }

        internal static IEnumerator Script()
        {
            string to = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(to)) to = Path.GetFullPath("Temp/Shots"); string dir = $"{to}/shadow"; Directory.CreateDirectory(dir); var was = QualitySettings.renderPipeline; var source = (UniversalRenderPipelineAsset)(was != null ? was : GraphicsSettings.defaultRenderPipeline);
            const int W = 1280, H = 720; var cam = new GameObject("Film").AddComponent<Camera>(); RegionBuilder.SetupCamera(cam); cam.enabled = false; var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); cam.targetTexture = hdr; var page = new Texture2D(W, H, TextureFormat.RGB24, false);
            void Draw() { cam.Render(); Graphics.Blit(hdr, rt); RenderTexture.active = rt; page.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = null; }
            void Shoot(string name) { Draw(); File.WriteAllBytes($"{dir}/{name}.jpg", page.EncodeToJPG(92)); }
            PlayerHealth me = PlayerHealth.I; me.maxHealth = 1e6f; me.Heal(1e6f); foreach (Creature c in CreatureWorld.All.ToArray()) Object.Destroy(c.gameObject); Creature.ShowNumbers = false; Vector3 spot = new Vector3(-180f, 0f, -120f); if (CreatureWorld.Ground(spot, 60f, 80f, out RaycastHit soil)) spot = soil.point;
            Creature runner = CreatureWorld.Spawn(CreatureAssembler.Load("hive_runner"), spot + new Vector3(-1.2f, 0f, .6f), 110f); Stand(spot + new Vector3(1.8f, 0f, 0f), 200f); var steel = new Material(Shader.Find("Universal Render Pipeline/Lit")) { color = new Color(.35f, .35f, .35f) }; Vector3 pole = spot + new Vector3(3.4f, 0f, 0f); foreach (var (x, thick) in new[] { (0f, .10f), (.7f, .04f), (1.4f, .02f) }) { var g = GameObject.CreatePrimitive(PrimitiveType.Cylinder); Object.Destroy(g.GetComponent<Collider>()); g.transform.position = pole + new Vector3(x, .6f, 0f); g.transform.localScale = new Vector3(thick, .6f, thick); g.GetComponent<MeshRenderer>().sharedMaterial = steel; }
            yield return 2f; StepFilm.Dress(); Feet("사람, 평지", me.GetComponentInChildren<PlayerBody>().transform.Find("Body"), false); Feet("hive_runner, 평지", runner.transform, true); cam.fieldOfView = 12f; cam.transform.position = me.transform.position + new Vector3(.4f, .5f, -4f); cam.transform.LookAt(me.transform.position + Vector3.up * .15f); Shoot("feet_man"); cam.transform.position = runner.transform.position + new Vector3(.4f, .5f, -4f); cam.transform.LookAt(runner.transform.position + Vector3.up * .15f); Shoot("feet_runner"); runner.enabled = false; Light sun = RenderSettings.sun; Quaternion turn = sun.transform.rotation; float before = Time.timeScale;
            foreach (var way in Ways)
            {
                var asset = Object.Instantiate(source); var so = new SerializedObject(asset); so.FindProperty("m_MainLightShadowmapResolution").intValue = way.map; so.FindProperty("m_Cascade4Split").vector3Value = way.split; so.FindProperty("m_ShadowDepthBias").floatValue = way.depth; so.FindProperty("m_ShadowNormalBias").floatValue = way.normal; so.ApplyModifiedPropertiesWithoutUndo(); QualitySettings.renderPipeline = asset; yield return null;
                foreach (var (high, id) in new[] { (12f, "low"), (38f, "mid"), (65f, "high") })
                {
                    sun.transform.rotation = Quaternion.Euler(high, 60f, 0f); cam.fieldOfView = 42f; cam.transform.position = spot + new Vector3(.6f, 1.3f, -6.5f); cam.transform.LookAt(spot + new Vector3(.8f, .5f, 0f)); yield return null; Shoot($"{id}_{way.id}_near"); cam.transform.position = spot + new Vector3(.6f, 3.5f, -28f); cam.fieldOfView = 14f; cam.transform.LookAt(spot + new Vector3(.8f, .5f, 0f)); Shoot($"{id}_{way.id}_far");
                    // 막대 밑에서 그림자 방향으로 땅의 밝기를 위에서 재어, 해 비친 땅의 80% 아래로 처음 어두워지는 거리
                    Vector3 along = Vector3.ProjectOnPlane(sun.transform.forward, Vector3.up).normalized; string gaps = ""; foreach (float x in new[] { 0f, .7f, 1.4f })
                    {
                        Vector3 foot = pole + Vector3.right * x; cam.fieldOfView = 20f; cam.transform.position = foot + along * .6f + Vector3.up * 5f; cam.transform.rotation = Quaternion.LookRotation(Vector3.down, along); Draw(); float open = Bright(page, cam, foot + along * .6f + Vector3.Cross(along, Vector3.up) * .5f), start = -1f, dark = 1f;
                        for (float s = x == 0f ? .06f : .03f; s < 1.1f; s += .01f) { float k = Bright(page, cam, foot + along * s) / Mathf.Max(open, 1e-3f); dark = Mathf.Min(dark, k); if (k < .8f && start < 0f) start = s; } gaps += $" {start * 100f:F0}cm(가장 어두운 곳 {dark * 100f:F0}%)";
                    }
                    cam.fieldOfView = 30f; cam.transform.position = spot + new Vector3(0f, 3f, 14f); cam.transform.LookAt(spot + new Vector3(0f, 0f, 20f)); Draw(); Color32[] px = page.GetPixels32(); double rough = 0; int n = 0; for (int y = 4; y < H / 2; y += 3) for (int x = 4; x < W - 4; x += 3) { rough += Math.Abs(px[y * W + x].g * 2 - px[y * W + x - 2].g - px[y * W + x + 2].g); n++; }
                    Debug.Log($"[Shadow] {way.id} 해 {high:F0}도: 막대 10, 4, 2cm 밑에서 그림자 시작{gaps}, 빈 땅 얼룩 {rough / n:F3}");
                }
                QualitySettings.renderPipeline = was; Object.Destroy(asset); yield return null;
            }
            sun.transform.rotation = turn; Object.Destroy(runner.gameObject); Vector3 hit = spot + new Vector3(0f, 0f, 30f); Stand(hit + new Vector3(3.2f, 0f, 1.5f)); Fx.Slam(hit, 5f); yield return 1.2f; Shot(hit, 7f, "slam_near"); yield return 3f; Shot(hit, 7f, "slam_near_later"); Shot(hit, 16f, "slam_far"); Vector3 hill = CreatureArenaBuilder.Hills + new Vector3(10f, 0f, 0f); if (CreatureWorld.Ground(hill, 60f, 80f, out RaycastHit h)) hill = h.point; Stand(hill + new Vector3(4f, 1f, 2f)); yield return 1.5f; Feet("사람, 비탈", me.GetComponentInChildren<PlayerBody>().transform.Find("Body"), false); cam.fieldOfView = 12f; cam.transform.position = me.transform.position + new Vector3(.4f, 1.2f, -4f); cam.transform.LookAt(me.transform.position + Vector3.up * .15f); Shoot("feet_hill"); cam.fieldOfView = 42f; cam.transform.position = hill + new Vector3(0f, 3f, -7f); Fx.Slam(hill, 5f); yield return 3f; Shot(hill, 7f, "slam_hill");
            void Shot(Vector3 at, float away, string name) { cam.fieldOfView = 42f; cam.transform.position = at + new Vector3(.3f, .42f, -1f) * away; cam.transform.LookAt(at); Shoot(name); }
            Report("사진과 값을 남겼다", File.Exists($"{dir}/slam_hill.jpg")); Report("화질 설정을 되돌렸다", QualitySettings.renderPipeline == was); Object.Destroy(cam.gameObject); hdr.Release(); rt.Release();
        }

        private static float Bright(Texture2D page, Camera cam, Vector3 at)
        {
            Vector3 v = cam.WorldToViewportPoint(at); int x = Mathf.RoundToInt(v.x * page.width), y = Mathf.RoundToInt(v.y * page.height); float sum = 0f; for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) sum += page.GetPixel(Mathf.Clamp(x + i, 0, page.width - 1), Mathf.Clamp(y + j, 0, page.height - 1)).g; return sum / 9f;
        }
    }
}
