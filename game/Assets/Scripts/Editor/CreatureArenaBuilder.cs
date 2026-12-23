using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Creatures;
using RPG.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 생물 시험장. 무기 사격장 장면을 바탕으로 과녁을 치우고 플레이어 체력, 부르기 단추판(오른쪽), 바위와 엄폐물, 언덕(z 45 너머)을 둔다. 본편과 빌드 목록에는 연결하지 않는다.
    /// 명령줄: -executeMethod RPG.EditorTools.CreatureArenaBuilder.BuildFromCommandLine (조립 → 장면 → 환경 변수 RPG_SHOTS가 있으면 그 폴더에 동작 사진)
    /// 모델이 없는 종은 건너뛴다. 환경 변수 RPG_STANDINS=1이면 상자 대역으로 채운다.
    /// </summary>
    public static class CreatureArenaBuilder
    {
        public const string ScenePath = "Assets/Scenes/CreatureArena.unity";
        private const string Dir = "Assets/World/CreatureArena";
        /// <summary>언덕의 가운데.</summary>
        public static readonly Vector3 Hills = new Vector3(0f, 0f, 125f);

        [MenuItem("RPG/생물 시험장 만들기")]
        public static void Build()
        {
            CreatureData[] all = CreatureAssembler.AllCreatures(); if (all.Length == 0) throw new InvalidOperationException("만들어진 생물이 없다. 먼저 CreatureAssembler.Build를 돌린다"); if (!File.Exists(WeaponRangeBuilder.ScenePath)) WeaponRangeBuilder.Build();
            Directory.CreateDirectory(Dir); AssetDatabase.Refresh(); var scene = EditorSceneManager.OpenScene(WeaponRangeBuilder.ScenePath);
            foreach (GameObject g in scene.GetRootGameObjects()) if (g.name == "Lanes" || g.name == "BlastZone" || g.name == "FireZone" || g.name == "Line") Object.DestroyImmediate(g);
            var player = Object.FindFirstObjectByType<FirstPersonController>(); if (player == null) throw new InvalidOperationException("사격장에 플레이어가 없다"); PlayerKit.Add(player.gameObject, PlayerKit.Arms.All);
            Cover(); Ground(); Board(all); EditorSceneManager.SaveScene(scene, ScenePath); AssetDatabase.SaveAssets(); Debug.Log($"[Creature] {ScenePath} 생성 완료: {all.Length}종"); // 다른 이름으로 저장하므로 사격장 장면은 그대로다
        }

        public static void BuildFromCommandLine()
        {
            try { bool failed = CreatureAssembler.Build(Environment.GetEnvironmentVariable("RPG_STANDINS") == "1").Count > 0; Build(); if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("RPG_SHOTS"))) Shots(); if (failed) RunMany.Exit(2); }
            catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        private static GameObject Box(string name, Transform parent, Vector3 at, Vector3 size, Material mat)
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Cube); g.name = name; g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = mat; return g;
        }

        /// <summary>돌아가야 하는 바위와 숨을 벽.</summary>
        private static void Cover()
        {
            var root = new GameObject("Cover").transform; var random = new System.Random(7); float R(float a, float b) => Mathf.Lerp(a, b, (float)random.NextDouble()); Material rock = WeaponRangeBuilder.Mat("Rock", new Color32(130, 90, 65, 255), .1f), wall = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f);
            for (int i = 0; i < 16; i++) { float s = R(1.2f, 3.2f); Box($"Rock_{i}", root, new Vector3(R(-32, 32), s * .25f, R(12, 44)), new Vector3(s, s, s * R(.7f, 1.3f)), rock).transform.localRotation = Quaternion.Euler(R(-20, 20), R(0, 360), R(-20, 20)); }
            Box("Wall_L", root, new Vector3(-7, 1, 6), new Vector3(4, 2, .4f), wall); Box("Wall_R", root, new Vector3(5, .6f, 7), new Vector3(3, 1.2f, .4f), wall);
        }

        /// <summary>경사에서 걷는 것을 볼 언덕. 가장자리는 바닥과 이어진다.</summary>
        private static void Ground()
        {
            const int n = 129; const float size = 160f, high = 14f; string path = $"{Dir}/Arena_Terrain.asset"; var data = AssetDatabase.LoadAssetAtPath<TerrainData>(path); if (data == null) { data = new TerrainData(); AssetDatabase.CreateAsset(data, path); }
            data.heightmapResolution = n; data.size = new Vector3(size, high, size); var h = new float[n, n];
            for (int z = 0; z < n; z++) for (int x = 0; x < n; x++) { float u = x / (n - 1f), v = z / (n - 1f), edge = Mathf.SmoothStep(0, 1, Mathf.Min(Mathf.Min(u, 1 - u), Mathf.Min(v, 1 - v)) * 5f); h[z, x] = edge * (.55f * Mathf.PerlinNoise(u * 4f + 3f, v * 4f + 8f) + .25f * Mathf.PerlinNoise(u * 11f, v * 11f + 5f)); }
            data.SetHeights(0, 0, h); string layer = AssetDatabase.FindAssets("t:TerrainLayer", new[] { "Assets/World" }).Select(AssetDatabase.GUIDToAssetPath).FirstOrDefault(); if (layer != null) data.terrainLayers = new[] { AssetDatabase.LoadAssetAtPath<TerrainLayer>(layer) }; EditorUtility.SetDirty(data);
            GameObject go = Terrain.CreateTerrainGameObject(data); go.name = "Hills"; go.transform.position = Hills + new Vector3(-size / 2f, -.05f, -size / 2f); string mat = $"{Dir}/M_Hills.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(mat); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Terrain/Lit")); AssetDatabase.CreateAsset(m, mat); } go.GetComponent<Terrain>().materialTemplate = m;
        }

        /// <summary>단추판: 종마다 하나, 무리로 다니는 종은 무리 단추 하나 더. 마지막은 모두 치우기.</summary>
        private static void Board(CreatureData[] all)
        {
            var spot = new GameObject("CreatureSpot").transform; spot.position = new Vector3(0, 0, 26); var root = new GameObject("CreatureBoard").transform; root.SetPositionAndRotation(new Vector3(7.5f, 0, 1.5f), Quaternion.LookRotation(Vector3.right)); const int columns = 6; const float wide = 1.15f, tall = .36f; // 플레이어는 판의 +Z를 보고 읽는다
            var list = new List<(CreatureData data, bool pack)>(); foreach (CreatureData d in all) { list.Add((d, false)); if (d.pack.y > 1) list.Add((d, true)); } list.Add((null, false)); int rows = (list.Count + columns - 1) / columns; Material dark = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f);
            Box("Wall", root, new Vector3(0, rows * tall / 2f + .5f, .1f), new Vector3(columns * wide + .2f, rows * tall + .3f, .1f), dark); Font font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            for (int i = 0; i < list.Count; i++)
            {
                var (d, pack) = list[i]; Material mat = d == null ? WeaponRangeBuilder.Mat("Orange", new Color32(150, 78, 34, 255)) : d.faction == Faction.Hive ? WeaponRangeBuilder.Mat("Hive", new Color32(96, 26, 38, 255)) : WeaponRangeBuilder.Mat("Wild", new Color32(92, 78, 52, 255));
                GameObject key = Box(d == null ? "Clear" : d.id + (pack ? "_pack" : ""), root, new Vector3((i % columns - (columns - 1) / 2f) * wide, (rows - i / columns - .5f) * tall + .5f, 0), new Vector3(wide * .94f, tall * .86f, .08f), mat); var t = key.AddComponent<CreatureTerminal>(); t.data = d; t.pack = pack; t.spot = spot;
                var text = new GameObject("Text").AddComponent<TextMesh>(); text.transform.SetParent(root, false); text.transform.localPosition = key.transform.localPosition + Vector3.back * .05f; text.font = font; text.GetComponent<MeshRenderer>().sharedMaterial = font.material; text.fontSize = 64; text.characterSize = .017f; text.anchor = TextAnchor.MiddleCenter; text.alignment = TextAlignment.Center; text.text = d == null ? "모두 치우기" : pack ? d.displayName + "\n무리" : d.displayName; text.color = new Color(.92f, .95f, .95f);
            }
        }

        // ---------- 사진 ----------
        /// <summary>종마다 한 장(creature_이름): 쉬기, 걷기, 달리기(날기), 공격 1의 맞는 순간, 공격 2, 위협, 죽음을 옆으로 늘어놓는다. 그리고 시험장 전경. 폴더: 환경 변수 RPG_SHOTS. -nographics로는 안 된다.</summary>
        public static void Shots()
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/CreatureShots"); Directory.CreateDirectory(dir); EditorSceneManager.OpenScene(ScenePath); DynamicGI.UpdateEnvironment(); const int W = 2400, H = 640;
            var cam = new GameObject("ShotCam").AddComponent<Camera>(); cam.nearClipPlane = .03f; cam.farClipPlane = 2000f; cam.GetUniversalAdditionalCameraData().renderPostProcessing = true; var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var image = new Texture2D(W, H, TextureFormat.RGB24, false);
            void Snap(string name) { cam.targetTexture = hdr; for (int i = 0; i < 2; i++) cam.Render(); Graphics.Blit(hdr, rt); RenderTexture old = RenderTexture.active; RenderTexture.active = rt; image.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{name}.png", image.EncodeToPNG()); }
            cam.fieldOfView = 34f; cam.transform.position = new Vector3(4, 6, -14); cam.transform.LookAt(new Vector3(0, 1, 30)); Snap("arena_overview"); var stage = new Vector3(0, 0, -120); int count = 1;
            string[] side = (Environment.GetEnvironmentVariable("RPG_SIDE") ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries); // 이 종만 똑바로 옆에서 찍는다(side_이름)
            foreach (CreatureData d in CreatureAssembler.AllCreatures())
            {
                if (side.Length > 0 && !side.Contains(d.id)) continue;
                var poses = new List<(CreatureClip clip, float at)> { (CreatureClip.Idle, .2f), (CreatureClip.Walk, .25f), (d.flies ? CreatureClip.Fly : CreatureClip.Run, .3f), (CreatureClip.Attack1, -d.hit1), (CreatureClip.Attack2, -d.hit2), (CreatureClip.Roar, .4f), (CreatureClip.Death, 1f) }; // 음수는 초
                Bounds one = CreatureAssembler.BoundsOf(d.prefab.transform); float gap = Mathf.Max(one.size.x, one.size.z) * 1.12f; var made = new List<GameObject>(); AnimationClip[] clips = CreatureAssembler.Clips(d.prefab);
                foreach (var (clip, when) in poses)
                {
                    AnimationClip s = clips.FirstOrDefault(x => x.name.EndsWith("|" + clip) || x.name == clip.ToString()); if (s == null && clip != CreatureClip.Idle) continue;
                    var go = Object.Instantiate(d.prefab, stage, Quaternion.identity); made.Add(go); if (s != null) s.SampleAnimation(go.GetComponentInChildren<Animation>().gameObject, when < 0f ? -when : when * s.length); if (side.Length > 0) break; // 서 있는 모습만
                }
                float lift = d.centered ? d.height * .8f : 0f; for (int i = 0; i < made.Count; i++) made[i].transform.SetPositionAndRotation(stage + new Vector3((i - (made.Count - 1) / 2f) * gap, lift, 0), Quaternion.Euler(0, side.Length > 0 ? 90 : 140, 0)); // 비스듬히 앞모습
                float span = made.Count * gap, fov = 24f, far = Mathf.Max(span * H / W, d.height * 1.35f) / 2f / Mathf.Tan(fov * .5f * Mathf.Deg2Rad) + gap * .5f; Vector3 mid = stage + Vector3.up * (lift + (d.centered ? 0f : d.height * .48f)); cam.fieldOfView = fov; cam.transform.position = mid + new Vector3(0, side.Length > 0 ? .02f : .22f, -1f).normalized * far; cam.transform.LookAt(mid); Snap((side.Length > 0 ? "side_" : "creature_") + d.id); count++; foreach (GameObject g in made) Object.DestroyImmediate(g);
            }
            Object.DestroyImmediate(hdr); Object.DestroyImmediate(rt); Object.DestroyImmediate(image); EditorSceneManager.OpenScene(ScenePath); Debug.Log($"[Creature] 사진 {count}장: {dir}");
        }

        public static void ShotsFromCommandLine()
        {
            try { Shots(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }
    }
}
