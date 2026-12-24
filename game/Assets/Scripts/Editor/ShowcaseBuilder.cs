using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using RPG.Interaction;
using RPG.Player;
using RPG.Weapons;
using RPG.World;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 체험 장면: 추락한 개척함 안에서 시작해 모든 방을 걷고, 오른쪽 옆문으로 나가면 사격장이 있다. 본편 장면과 빌드 목록은 건드리지 않는다.
    /// 캐릭터는 격납고 가운데의 받침 다섯(CharacterSlot_1~5)에 선다. Assets/World/Showcase/Characters/CharacterSlot_1.prefab처럼 자리 이름과 같은 프리팹을 넣고 장면을 다시 지으면 들어간다(원점 = 발바닥, 앞 = +Z).
    /// 명령줄: -executeMethod RPG.EditorTools.ShowcaseBuilder.BuildFromCommandLine (RPG_SHOTS 폴더가 있으면 사진도)
    /// </summary>
    public static class ShowcaseBuilder
    {
        public const string ScenePath = "Assets/Scenes/Showcase.unity", SlotName = "CharacterSlot_", People = Dir + "/Characters";
        private const string Dir = "Assets/World/Showcase"; private const float Size = 512f, Deep = 20f, Tall = 60f, Edge = 225f;
        /// <summary>사격장의 사선(월드). 총은 -X로 쏜다.</summary>
        internal static readonly Vector3 Line = new Vector3(-26f, 0f, -17f);
        private static Transform ship;
        internal static Vector3 S(Transform ship, float x, float y, float z) => ship.TransformPoint(ShipAssembler.Local(x, y, z));

        [MenuItem("RPG/체험 장면 만들기")]
        public static void Build()
        {
            Directory.CreateDirectory(Dir); Directory.CreateDirectory(People); AssetDatabase.Refresh(); GameObject prefab = null; if (ShipAssembler.Stale()) { Debug.LogWarning("[Showcase] 배 프리팹을 다시 만든다. 첫 지역 장면의 배 연결이 끊기니 RegionBuilder도 돌린 뒤 이것을 다시 돌린다"); ShipAssembler.BuildPrefab(); ShipDetail.Open = Array.Empty<string>(); ShipDetail.Apply(); } // 격납고 옆문 자리는 세부 모델이 이미 비워 두었다
            prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"{ShipAssembler.Dir}/Ship.prefab"); var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single); WeaponRangeBuilder.Light(); Ground();

            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab); ship = go.transform; var c = go.GetComponent<ShipController>(); c.SetSite(Vector3.zero, 0f, (x, z) => 0f); c.SetPose(0f); BowMound.Attach(c, UnityEngine.Object.FindFirstObjectByType<Terrain>(), Vector2.zero, new Vector2(0f, -1f)); Physics.SyncTransforms(); foreach (Renderer r in c.damage.Where(t => t.name.StartsWith("Dmg_Debris")).Select(t => t.GetComponent<Renderer>())) Debug.Log($"[Showcase] {r.name}: 땅(0m)에서 가장 낮은 곳 {r.bounds.min.y:F2}m, 가장 높은 곳 {r.bounds.max.y:F2}m, 자리 {r.bounds.center}");
            HabModule hab = c.hab; Vector3 land = new Vector3(38f, -.05f, -24f); hab.landPosition = land; hab.landRotation = Quaternion.Euler(0f, Quaternion.LookRotation(land - Vector3.up * land.y).eulerAngles.y, 0f);
            Vector3 lip = land + hab.landRotation * hab.ramp.localPosition; hab.rampAngle = Mathf.Asin(Mathf.Clamp(lip.y / HabModule.RampReach, .15f, .7f)) * Mathf.Rad2Deg;
            Cars(c); SkySetup.Rooms(c); foreach (Component k in go.GetComponentsInChildren<Component>(true).Where(k => k is ShipController || k is ShipSideHatch || k is HabModule || k is ShipRig)) PrefabUtility.RecordPrefabInstancePropertyModifications(k);

            Slots(); Range(); Player(); var world = AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab); if (world != null) PrefabUtility.InstantiatePrefab(world);
            var show = new GameObject("Showcase").AddComponent<Showcase>(); show.stops = Stops();
            ShipAssembler.BakeReflections(go, $"{Dir}/ShipReflections"); EditorSceneManager.SaveScene(scene, ScenePath); AssetDatabase.SaveAssets(); Debug.Log($"[Showcase] {ScenePath} 생성 완료");
        }

        public static void BuildFromCommandLine()
        {
            try { Build(); if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("RPG_SHOTS"))) Shots(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); }
        }

        // ---------- 땅 ----------
        private static void Ground()
        {
            const int n = 1025, m = 512; var h = new float[n, n]; float Smooth(float a, float b, float t) => Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(a, b, t));
            for (int j = 0; j < n; j++) for (int i = 0; i < n; i++)
            {
                float x = i * Size / (n - 1) - Size / 2f, z = j * Size / (n - 1) - Size / 2f, r = Mathf.Sqrt(x * x + z * z), y = 0f, lane = Mathf.Max(Smooth(16f, 30f, Mathf.Abs(z - Line.z)), Smooth(-22f, -12f, x));
                y += .5f * (Mathf.PerlinNoise(x * .045f + 40f, z * .045f + 7f) - .5f) * Smooth(48f, 90f, r) * lane; y += Smooth(185f, 250f, r) * (9f + 20f * Mathf.PerlinNoise(x * .013f + 3f, z * .013f + 90f));
                y -= BowMound.Dig(x, -z); // 배 속에 땅이 올라오지 않게 선체 안쪽만 판다
                h[j, i] = (y + Deep) / Tall;
            }
            string path = $"{Dir}/Showcase_Terrain.asset"; AssetDatabase.DeleteAsset(path); var data = new TerrainData { heightmapResolution = n, alphamapResolution = m, baseMapResolution = 1024 }; data.size = new Vector3(Size, Tall, Size); data.SetHeights(0, 0, h); AssetDatabase.CreateAsset(data, path);
            data.terrainLayers = new[] { "Ground109", "Gravel022", "Rock061" }.Select(l => AssetDatabase.LoadAssetAtPath<TerrainLayer>($"Assets/World/Ground/{l}.terrainlayer") ?? throw new FileNotFoundException(l)).ToArray(); var w = new float[m, m, 3];
            for (int j = 0; j < m; j++) for (int i = 0; i < m; i++) { float x = (i + .5f) * Size / m - Size / 2f, z = (j + .5f) * Size / m - Size / 2f, g = Smooth(.5f, .72f, Mathf.PerlinNoise(x * .06f, z * .06f + 20f)) * .8f, rock = Smooth(26f, 40f, data.GetSteepness((i + .5f) / m, (j + .5f) / m)); if (Mathf.Abs(x) < 12f && Mathf.Abs(z) < 34f) g = Mathf.Max(g, .7f); w[j, i, 2] = rock; w[j, i, 1] = g * (1f - rock); w[j, i, 0] = (1f - g) * (1f - rock); }
            data.SetAlphamaps(0, 0, w);
            GameObject[] rocks = AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/World/Props/boulder" }).Select(AssetDatabase.GUIDToAssetPath).Select(AssetDatabase.LoadAssetAtPath<GameObject>).ToArray();
            if (rocks.Length > 0)
            {
                data.treePrototypes = rocks.Select(r => new TreePrototype { prefab = r }).ToArray(); var rnd = new System.Random(5); var put = new List<TreeInstance>(); for (int k = 0; k < 420 && put.Count < 170; k++) { float a = (float)rnd.NextDouble() * Mathf.PI * 2f, r = 60f + 175f * Mathf.Sqrt((float)rnd.NextDouble()), x = Mathf.Cos(a) * r, z = Mathf.Sin(a) * r; if (x < 0f && Mathf.Abs(z - Line.z) < 24f || new Vector2(x - 38f, z + 24f).magnitude < 26f) continue; float u = x / Size + .5f, v = z / Size + .5f, big = .5f + 1.9f * Mathf.Pow((float)rnd.NextDouble(), 2.5f); put.Add(new TreeInstance { prototypeIndex = rnd.Next(rocks.Length), position = new Vector3(u, data.GetInterpolatedHeight(u, v) / Tall, v), widthScale = big, heightScale = big, rotation = (float)rnd.NextDouble() * 6.28f, color = Color.white, lightmapColor = Color.white }); }
                data.SetTreeInstances(put.ToArray(), false);
            }
            else Debug.LogWarning("[Showcase] 바위 프리팹이 없다");
            var land = Terrain.CreateTerrainGameObject(data); land.name = "Ground"; land.transform.position = new Vector3(-Size / 2f, -Deep, -Size / 2f); var t = land.GetComponent<Terrain>(); t.materialTemplate = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Region01/M_Terrain.mat"); t.drawInstanced = true; t.heightmapPixelError = 2f; t.basemapDistance = 400f; t.treeDistance = 600f; t.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.TwoSided;
            var edge = new GameObject("Edges"); for (int i = 0; i < 4; i++) { var b = edge.AddComponent<BoxCollider>(); bool side = i < 2; float s = i % 2 == 0 ? 1f : -1f; b.center = side ? new Vector3(s * (Edge + 5f), 60f, 0f) : new Vector3(0f, 60f, s * (Edge + 5f)); b.size = side ? new Vector3(10f, 240f, 500f) : new Vector3(500f, 240f, 10f); }
        }

        // ---------- 놓기 ----------
        private static void Cars(ShipController c)
        {
            VehicleAssembler.Park(c); int k = 0; foreach (VehicleController v in Object.FindObjectsByType<VehicleController>(FindObjectsSortMode.InstanceID).OrderBy(v => v.name)) { v.transform.SetPositionAndRotation(new Vector3(-24f, .03f, 5f + 8f * k++), Quaternion.Euler(0f, -90f, 0f)); if (v.tie != null) { v.tie.SetActive(false); v.tie = null; } } // 격납고는 캐릭터에게 내준다
        }

        /// <summary>격납고 가운데 한 줄. 오른쪽 통로를 본다. 배는 기울었지만 사람은 똑바로 선다.</summary>
        private static void Slots()
        {
            var root = new GameObject("Characters").transform; Material dark = WeaponRangeBuilder.Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f); Vector3 face = Vector3.ProjectOnPlane(-ship.right, Vector3.up).normalized;
            for (int i = 0; i < 5; i++)
            {
                float y = 6.6f - 2f * i, floor = ShipAssembler.LowerFloor; var stand = GameObject.CreatePrimitive(PrimitiveType.Cylinder); stand.name = $"Stand_{i + 1}"; stand.transform.SetParent(root, true); stand.transform.SetPositionAndRotation(S(ship, 0f, y, floor + .06f), ship.rotation); stand.transform.localScale = new Vector3(1.3f, .09f, 1.3f); stand.GetComponent<MeshRenderer>().sharedMaterial = dark; Object.DestroyImmediate(stand.GetComponent<Collider>()); stand.AddComponent<MeshCollider>().convex = true;
                var slot = new GameObject(SlotName + (i + 1)).transform; slot.SetParent(root, true); slot.SetPositionAndRotation(S(ship, 0f, y, floor + .15f), Quaternion.LookRotation(face)); var who = AssetDatabase.LoadAssetAtPath<GameObject>($"{People}/{slot.name}.prefab"); if (who != null) { var p = (GameObject)PrefabUtility.InstantiatePrefab(who, slot); p.transform.localPosition = Vector3.zero; p.transform.localRotation = Quaternion.identity; }
                Vector3 head = S(ship, 0f, y, floor + 1.65f); Spot("Key", slot, S(ship, 2.5f, y + .9f, floor + 3f), head, new Color(1f, .93f, .84f), 20f, 52f, true); Spot("Fill", slot, S(ship, 2.2f, y - 1.2f, floor + 1.7f), head - Vector3.up * .3f, new Color(.80f, .88f, 1f), 6f, 60f, false);
            }
        }
        private static void Spot(string name, Transform parent, Vector3 at, Vector3 look, Color color, float power, float angle, bool shadow) { var l = new GameObject(name).AddComponent<Light>(); l.transform.SetParent(parent, true); l.transform.SetPositionAndRotation(at, Quaternion.LookRotation(look - at)); l.type = LightType.Spot; l.color = color; l.intensity = power; l.range = 7f; l.spotAngle = angle; l.innerSpotAngle = angle * .4f; l.shadows = shadow ? LightShadows.Soft : LightShadows.None; }

        private static void Range()
        {
            Transform lanes = WeaponRangeBuilder.Lanes(); lanes.SetPositionAndRotation(Line, Quaternion.Euler(0f, -90f, 0f)); // 과녁 줄은 +Z를 보고 만들어져 있다
            Material paint = WeaponRangeBuilder.Mat("Orange", new Color32(150, 78, 34, 255)); var line = GameObject.CreatePrimitive(PrimitiveType.Cube); line.name = "FiringLine"; Object.DestroyImmediate(line.GetComponent<Collider>()); line.transform.SetPositionAndRotation(Line + Vector3.left * 1.2f + Vector3.up * .01f, Quaternion.identity); line.transform.localScale = new Vector3(.12f, .03f, 14f); line.GetComponent<MeshRenderer>().sharedMaterial = paint;
            foreach (var (x, z, turn) in new[] { (-27.2f, -25.5f, 10f), (-27.4f, -8.4f, -14f), (-28.6f, -8.9f, 40f) }) { var crate = (GameObject)PrefabUtility.InstantiatePrefab(ShipAssembler.KitProp("crate")); crate.transform.SetPositionAndRotation(new Vector3(x, 0f, z), Quaternion.Euler(0f, turn, 0f)); }
        }

        private static void Player()
        {
            var player = new GameObject("Player"); player.transform.SetPositionAndRotation(S(ship, 0f, 14.4f, ShipAssembler.UpperFloor + .1f), Quaternion.Euler(0f, ship.eulerAngles.y, 0f)); // 식당에서 격납고 쪽(배의 뒤)을 본다
            var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0f, .9f, 0f); c.stepOffset = .35f; c.slopeLimit = 48f; Camera cam = Eye(player.transform); cam.tag = "MainCamera"; cam.gameObject.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = cam.transform; so.ApplyModifiedPropertiesWithoutUndo(); player.AddComponent<Interactor>(); PlayerKit.Add(player, PlayerKit.Arms.All, false);
            WeaponData[] all = WeaponAssembler.AllWeapons(); player.GetComponent<WeaponArsenal>().Configure(new[] { "rifle_gauss", "pistol_gauss" }.Select(id => all.First(w => w.id == id)).ToArray(), new GrenadeData[0]);
        }
        private static Camera Eye(Transform parent)
        {
            var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(parent, false); cam.transform.localPosition = new Vector3(0f, 1.65f, 0f); cam.nearClipPlane = .03f; cam.farClipPlane = 2000f; cam.fieldOfView = 70f; cam.clearFlags = CameraClearFlags.Skybox;
            var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; d.antialiasingQuality = AntialiasingQuality.High; return cam;
        }

        // ---------- 사진 ----------
        private static Showcase.Stop[] Stops()
        {
            const float E = 1.65f, L = ShipAssembler.LowerFloor, U = ShipAssembler.UpperFloor, B = ShipAssembler.BridgeFloor, R = ShipAssembler.SternFloor; Showcase.Stop In(string name, float x, float y, float z, float a, float b, float d) => new Showcase.Stop { name = name, eye = S(ship, x, y, z), look = S(ship, a, b, d) }; Showcase.Stop Out(string name, Vector3 eye, Vector3 look) => new Showcase.Stop { name = name, eye = eye, look = look };
            Showcase.Stop Near(string name, float x, float y, float a, float b, float up) { Vector3 e = S(ship, x, y, 0f), l = S(ship, a, b, 0f); e.y = 1.7f; l.y = up; return Out(name, e, l); } // 배 좌표로 자리를 잡되 높이는 땅에서 잰다
            return new[]
            {
                In("01_식당_시작", 0f, 14.4f, U + E, 0f, 8f, U + 1f), In("02_격납고_위에서", 0f, 9.8f, U + E, 0f, 0f, L + 1f), In("03_캐릭터_줄", 2.9f, 8.2f, L + E, -.4f, 0f, L + 1.1f), In("04_캐릭터_앞", 2.75f, 2.6f, L + E, 0f, 2.6f, L + 1.2f), In("05_동면실", 0f, 19.35f, U + E, -1.2f, 21.2f, U + 1.1f), In("06_함교", 0f, 18.68f, B + E, 0f, 24f, B + 1.2f),
                In("07_정비소", 0f, 11.8f, L + E, 0f, 16f, L + 1.2f), In("08_창고", 0f, 17.4f, L + E, 1.2f, 20.4f, L + 1f), In("09_동력실", 0f, -11.4f, R + E, 0f, -16f, R + 1.4f), In("10_수경구역", 0f, -20.7f, R + E, 0f, -24f, R + 1.2f), In("11_에어록", 4.1f, 17.2f, U + E, 7.6f, 17.3f, U + 1.3f), In("12_격납고_뒤에서", 2.6f, -9f, L + E, -.5f, 6f, L + 1.6f),
                /* 07, 10은 자동문 문짝 사이를 벗어난 자리 */ Out("13_사격장_쏘는중", Line + new Vector3(0f, E, 0f), Line + new Vector3(-10f, 1.15f, 1.5f)), Out("14_사격장_뒤에서", Line + new Vector3(8f, 3f, 7f), Line + new Vector3(-40f, 0f, 0f)), Out("15_배_오른쪽", new Vector3(-46f, 1.8f, -46f), new Vector3(0f, 6f, 0f)), Out("16_배_왼쪽", new Vector3(44f, 1.8f, 34f), new Vector3(0f, 6f, 0f)), Out("17_옆문", new Vector3(-19f, 1.8f, -10f), new Vector3(-7f, 3f, -17f)), Near("18_코_앞", 9f, 44f, 0f, 27f, 3f), Near("19_코_파편", -8f, 37f, -1f, 29f, .3f), Near("20_엔진_이음", 24f, 24f, 9f, 9f, 8f),
                In("21_격납고_왼문", 1.5f, -3f, L + E, -7f, -3f, L + 1.6f), In("22_왼문_위_전선", -2.2f, .6f, L + E, -6f, -4.2f, L + 3.4f), In("23_에어록_단추", 5.6f, 17.4f, U + E, 7.2f, 17.99f, 10.5f), In("24_식당_벽천장", 1.2f, 11.9f, U + E, -2.6f, 14.8f, U + 2.3f), In("25_승강기방", 0f, 18.4f, U + E, 0f, 15f, U + 1.3f), In("26_정착모듈", 0f, 4f, 14.2f + 2.44f + E, 0f, -4f, 14.2f + 2.44f + 1.2f),
            };
        }

        /// <summary>stops 자리에서 사진을 찍는다. 옆문은 연 모습으로 찍고 저장하지 않는다.</summary>
        public static void Shots()
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); Directory.CreateDirectory(dir); EditorSceneManager.OpenScene(ScenePath); DynamicGI.UpdateEnvironment(); const int W = 1600, H = 900; var c = Object.FindFirstObjectByType<ShipController>(); ship = c.transform; c.side.SetPose(1f, 1f); Physics.SyncTransforms();
            var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var image = new Texture2D(W, H, TextureFormat.RGB24, false); Camera cam = Eye(null); cam.targetTexture = hdr; Camera.main.enabled = false; string only = Environment.GetEnvironmentVariable("RPG_SHOT_ONLY") ?? "";
            foreach (Showcase.Stop s in Stops()) { if (only != "" && !only.Split(',').Any(s.name.StartsWith)) continue; cam.transform.SetPositionAndRotation(s.eye, Quaternion.LookRotation(s.look - s.eye)); for (int i = 0; i < 2; i++) cam.Render(); Graphics.Blit(hdr, rt); RenderTexture old = RenderTexture.active; RenderTexture.active = rt; image.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; File.WriteAllBytes($"{dir}/{s.name}.jpg", image.EncodeToJPG(92)); }
            Object.DestroyImmediate(cam.gameObject); Debug.Log("[Showcase] 사진 끝: " + dir);
        }
        /// <summary>한 자리에서 본 화면의 한 점을 그린 물체를 찾는다: 하나씩 끄고 색이 바뀌는 것. RPG_WHO="01,1205,640"(사진 이름 앞, 가로, 위에서 세로)</summary>
        public static void Who()
        {
            string[] a = Environment.GetEnvironmentVariable("RPG_WHO").Split(','); EditorSceneManager.OpenScene(ScenePath); DynamicGI.UpdateEnvironment(); ship = Object.FindFirstObjectByType<ShipController>().transform; var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32); var px = new Texture2D(1, 1, TextureFormat.RGB24, false); Camera cam = Eye(null); cam.targetTexture = rt; Showcase.Stop s = Stops().First(q => q.name.StartsWith(a[0])); cam.transform.SetPositionAndRotation(s.eye, Quaternion.LookRotation(s.look - s.eye));
            Color Take() { cam.Render(); RenderTexture.active = rt; px.ReadPixels(new Rect(int.Parse(a[1]), SystemInfo.graphicsUVStartsAtTop ? int.Parse(a[2]) : 899 - int.Parse(a[2]), 1, 1), 0, 0); RenderTexture.active = null; return px.GetPixel(0, 0); }
            Take(); Color was = Take(); Ray ray = cam.ScreenPointToRay(new Vector3(int.Parse(a[1]), 899 - int.Parse(a[2]), 0f)); Debug.Log($"[Showcase] 점의 색 {was}");
            foreach (Renderer r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None).Where(r => r.enabled && r.bounds.IntersectRay(ray))) { r.enabled = false; Color now = Take(); r.enabled = true; float d = Mathf.Abs(now.r - was.r) + Mathf.Abs(now.g - was.g) + Mathf.Abs(now.b - was.b); if (d > .04f) Debug.Log($"[Showcase] 바뀜 {d:F2}: {r.transform.parent.name}/{r.name} 메시 {r.GetComponent<MeshFilter>()?.sharedMesh?.name} 강제 LOD {r.forceMeshLod} LOD 수 {r.GetComponent<MeshFilter>()?.sharedMesh?.lodCount} 자리 {ship.InverseTransformPoint(r.transform.position)}"); }
        }
        /// <summary>한 점에서 광선이 처음 닿는 삼각형들을 적는다(RPG_WHO 형식은 Who와 같고 ;로 여러 점). 화면과 메시가 다르면 여기서 드러난다</summary>
        public static void Probe()
        {
            EditorSceneManager.OpenScene(ScenePath); ship = Object.FindFirstObjectByType<ShipController>().transform; Camera cam = Eye(null); cam.aspect = 16f / 9f;
            foreach (string at in (Environment.GetEnvironmentVariable("RPG_WHO") ?? "01,1200,640").Split(';'))
            {
                string[] a = at.Split(','); Showcase.Stop s = Stops().First(q => q.name.StartsWith(a[0])); cam.transform.SetPositionAndRotation(s.eye, Quaternion.LookRotation(s.look - s.eye)); Ray ray = cam.ViewportPointToRay(new Vector3(int.Parse(a[1]) / 1600f, 1f - int.Parse(a[2]) / 900f, 0f)); var hits = new List<(float d, string t)>();
                foreach (MeshRenderer r in Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None).Where(r => r.enabled && r.bounds.IntersectRay(ray, out float far) && far < 12f)) { Mesh m = r.GetComponent<MeshFilter>()?.sharedMesh; if (m == null) continue; var box = r.gameObject.AddComponent<MeshCollider>(); box.sharedMesh = m; if (box.Raycast(ray, out RaycastHit hit, 12f)) hits.Add((hit.distance, $"{r.transform.parent.name}/{r.name} {m.name} LOD {m.lodCount} 배 자리 {ship.InverseTransformPoint(hit.point)} 메시 자리 {r.transform.InverseTransformPoint(hit.point)}")); Object.DestroyImmediate(box); }
                foreach (var (d, t) in hits.OrderBy(h => h.d).Take(5)) Debug.Log($"[Showcase] 점 {at} {d:F2}m {t}");
            }
            Object.DestroyImmediate(cam.gameObject);
        }
        public static void ShotsFromCommandLine() { try { Shots(); } catch (Exception e) { Debug.LogException(e); RunMany.Exit(1); } }
    }
}
