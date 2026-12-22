using System;
using System.IO;
using RPG.Interaction;
using RPG.Player;
using RPG.Weapons;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object = UnityEngine.Object;

namespace RPG.EditorTools
{
    /// <summary>
    /// 시험 사격장 장면을 만들고 무기 사진을 찍는다. 본편 장면과 빌드 목록에는 연결하지 않는다.
    /// - 정면(+Z): 거리별 과녁 10~150m와 움직이는 과녁. 뒤: 무기 진열대(E로 들기)와 탄약 상자.
    /// - 오른쪽(x 30): 폭발 시험 구역. 왼쪽(x -30): 화염·가스·전기 시험 구역.
    /// 명령줄: -executeMethod RPG.EditorTools.WeaponRangeBuilder.BuildFromCommandLine (조립 → 장면 → 환경 변수 RPG_SHOTS가 있으면 그 폴더에 사진)
    /// </summary>
    public static class WeaponRangeBuilder
    {
        public const string ScenePath = "Assets/Scenes/WeaponRange.unity";
        private const string Dir = "Assets/World/WeaponRange";

        [MenuItem("RPG/무기 사격장 만들기")]
        public static void Build()
        {
            WeaponData[] weapons = WeaponAssembler.AllWeapons(); if (weapons.Length == 0) throw new InvalidOperationException("만들어진 무기가 없다. 먼저 WeaponAssembler.Build를 돌린다");
            Directory.CreateDirectory(Dir); AssetDatabase.Refresh(); var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Light(); Ground(); Lanes(); Zones(); Rack(weapons); Player(weapons);
            PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.WorldPrefab));
            EditorSceneManager.SaveScene(scene, ScenePath); AssetDatabase.SaveAssets(); Debug.Log($"[Weapon] {ScenePath} 생성 완료: 무기 {weapons.Length}, 수류탄 {WeaponAssembler.AllGrenades().Length}, 팔 {(Arms() != null ? "있음" : "없음")}");
        }

        public static void BuildFromCommandLine()
        {
            try { WeaponAssembler.Build(); Build(); if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("RPG_SHOTS"))) Shots(); }
            catch (Exception e) { Debug.LogException(e); EditorApplication.Exit(1); }
        }

        private static GameObject Arms() => AssetDatabase.LoadAssetAtPath<GameObject>(WeaponAssembler.ArmsPrefab);

        // ---------- 장면 ----------
        /// <summary>첫 지역의 하늘과 화면 색이 있으면 그대로 써서 본편과 같은 밝기로 본다.</summary>
        internal static void Light()
        {
            var sun = new GameObject("Sun").AddComponent<Light>(); sun.type = LightType.Directional; sun.color = new Color(1f, .95f, .87f); sun.intensity = 1.7f; sun.shadows = LightShadows.Soft; sun.shadowStrength = .95f; sun.transform.rotation = Quaternion.Euler(38f, -38f, 0f);
            RenderSettings.skybox = AssetDatabase.LoadAssetAtPath<Material>("Assets/World/Region01/M_Sky.mat"); RenderSettings.sun = sun;
            var sky = AssetDatabase.LoadAssetAtPath<Cubemap>("Assets/World/Region01/SkyReflection.asset"); if (sky != null) { RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom; RenderSettings.customReflectionTexture = sky; RenderSettings.reflectionIntensity = .8f; }
            RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(.52f, .51f, .50f).gamma; RenderSettings.ambientEquatorColor = new Color(.48f, .45f, .41f).gamma; RenderSettings.ambientGroundColor = new Color(.34f, .30f, .26f).gamma;
            var profile = AssetDatabase.LoadAssetAtPath<VolumeProfile>("Assets/World/Region01/Region01_Volume.asset"); if (profile == null) { Debug.LogWarning("[Weapon] 첫 지역의 화면 색 설정이 없어 기본 색으로 둔다"); return; }
            var v = new GameObject("Global Volume").AddComponent<Volume>(); v.isGlobal = true; v.sharedProfile = profile;
        }

        internal static Material Mat(string name, Color32 color, float smooth = .3f, float metal = 0f)
        {
            string path = $"{Dir}/M_{name}.mat"; var m = AssetDatabase.LoadAssetAtPath<Material>(path); if (m == null) { m = new Material(Shader.Find("Universal Render Pipeline/Lit")); AssetDatabase.CreateAsset(m, path); }
            m.SetColor("_BaseColor", color); m.SetFloat("_Smoothness", smooth); m.SetFloat("_Metallic", metal); EditorUtility.SetDirty(m); return m;
        }
        private static Material Paint => Mat("Paint", new Color32(88, 90, 78, 255));
        private static Material Dark => Mat("Dark", new Color32(48, 49, 45, 255), .45f, .1f);
        private static Material Plate => Mat("Plate", new Color32(150, 146, 134, 255), .35f);
        private static Material Orange => Mat("Orange", new Color32(150, 78, 34, 255));

        private static GameObject Box(string name, Transform parent, Vector3 at, Vector3 size, Material mat, bool solid = true, PrimitiveType type = PrimitiveType.Cube)
        {
            var g = GameObject.CreatePrimitive(type); g.name = name; g.transform.SetParent(parent, false); g.transform.localPosition = at; g.transform.localScale = size; g.GetComponent<MeshRenderer>().sharedMaterial = mat; if (!solid) Object.DestroyImmediate(g.GetComponent<Collider>()); return g;
        }

        private static TextMesh Text(string text, Transform parent, Vector3 at, float size)
        {
            var t = new GameObject("Text").AddComponent<TextMesh>(); t.transform.SetParent(parent, false); t.transform.localPosition = at; var font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"); t.font = font; t.GetComponent<MeshRenderer>().sharedMaterial = font.material;
            t.fontSize = 64; t.characterSize = size * .16f; t.anchor = TextAnchor.MiddleCenter; t.text = text; t.color = new Color(.85f, .95f, 1f); return t;
        }

        private static void Ground()
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Plane); g.name = "Ground"; g.transform.localScale = new Vector3(45, 1, 45); g.GetComponent<MeshRenderer>().sharedMaterial = Mat("Ground", new Color32(104, 96, 84, 255), .1f);
            var line = new GameObject("Line").transform; Box("FiringLine", line, new Vector3(0, .01f, 1.2f), new Vector3(16, .02f, .12f), Orange, false); Box("Backstop", line, new Vector3(0, 3, 165), new Vector3(60, 6, 2), Dark);
        }

        /// <summary>과녁 하나. 총 쏘는 쪽(-Z)을 보고 뒤로 넘어진다.</summary>
        public static RangeTarget Target(string name, Vector3 at, float travel = 0f, bool plain = false)
        {
            var root = new GameObject(name); root.transform.position = at; var t = root.AddComponent<RangeTarget>(); t.travel = travel; var board = new GameObject("Board").transform; board.SetParent(root.transform, false); t.board = board;
            Box("Torso", board, new Vector3(0, 1.12f, 0), new Vector3(.5f, .72f, .06f), Plate); Box("Head", board, new Vector3(0, 1.62f, 0), new Vector3(.22f, .26f, .06f), Plate); Box("Post", board, new Vector3(0, .42f, .02f), new Vector3(.08f, .68f, .05f), Dark); Box("Mark", board, new Vector3(0, 1.16f, -.032f), new Vector3(.16f, .16f, .01f), Orange, false); Box("Base", root.transform, new Vector3(0, .03f, 0), new Vector3(.6f, .06f, .4f), Dark, false);
            if (travel > 0f) { var rb = root.AddComponent<Rigidbody>(); rb.isKinematic = true; }
            if (!plain) t.label = Text("0", root.transform, new Vector3(0, 2.05f, 0), .35f); return t;
        }

        private static void Lanes()
        {
            var root = new GameObject("Lanes").transform; (float x, float z)[] spots = { (-1.5f, 10), (1.5f, 10), (-3f, 25), (3f, 25), (0, 50), (-5f, 75), (5f, 100), (0, 150) };
            foreach (var (x, z) in spots) { Target($"Target_{z}m", new Vector3(x, 0, z)).transform.SetParent(root, true); Box("Sign", root, new Vector3(x + 1.1f, .4f, z), new Vector3(.9f, .5f, .05f), Dark); Text($"{z}m", root, new Vector3(x + 1.1f, .4f, z - .04f), Mathf.Clamp(z * .012f, .2f, .5f)); }
            Target("Mover_18m", new Vector3(-9, 0, 18), 3f).transform.SetParent(root, true); RangeTarget fast = Target("Mover_35m", new Vector3(9, 0, 35), 4f); fast.speed = 6f; fast.transform.SetParent(root, true);
        }

        private static void Zones()
        {
            var blast = new GameObject("BlastZone").transform; blast.position = new Vector3(30, 0, 18); Text("폭발 시험", blast, new Vector3(0, 3.2f, 6), .9f);
            for (int i = 0; i < 8; i++) { float a = i * Mathf.PI / 4f, r = i % 2 == 0 ? 2.5f : 5f; Target($"Blast_{i}", blast.position + new Vector3(Mathf.Cos(a) * r, 0, Mathf.Sin(a) * r)).transform.SetParent(blast, true); }
            Box("Cover", blast, new Vector3(-1.8f, .6f, -3.4f), new Vector3(2f, 1.2f, .4f), Paint); Target("Covered", blast.position + new Vector3(-1.8f, 0, -4.4f)).transform.SetParent(blast, true); // 벽 뒤는 덜 다치는지 본다
            for (int i = 0; i < 6; i++) { var g = Box($"Crate_{i}", blast, new Vector3(-.9f + i % 3 * .9f, .3f + i / 3 * .6f, 0), Vector3.one * .58f, Paint); g.AddComponent<Rigidbody>().mass = 18f; }
            var fire = new GameObject("FireZone").transform; fire.position = new Vector3(-30, 0, 14); Text("화염·가스·전기 시험", fire, new Vector3(0, 3.2f, 5), .9f);
            for (int i = 0; i < 7; i++) Target($"Fire_{i}", fire.position + new Vector3((i - 3) * 1.3f, 0, i % 2 * 1.8f)).transform.SetParent(fire, true);
        }

        /// <summary>사수 뒤의 진열대. 돌아서서 바라보고 E로 든다.</summary>
        private static void Rack(WeaponData[] weapons)
        {
            var root = new GameObject("Rack").transform; root.position = new Vector3(0, 0, -4.2f); const int columns = 5; Box("Wall", root, new Vector3(0, 1.4f, -.25f), new Vector3(columns * 1.55f + .3f, 2.8f, .1f), Dark);
            for (int i = 0; i < weapons.Length; i++)
            {
                Vector3 at = new Vector3((columns - 1) / 2f * 1.55f - i % columns * 1.55f, 2.05f - i / columns * .68f, 0); var spot = new GameObject(weapons[i].id).transform; spot.SetParent(root, false); spot.localPosition = at; spot.gameObject.AddComponent<RangeStation>().weapon = weapons[i];
                var model = (GameObject)PrefabUtility.InstantiatePrefab(weapons[i].prefab, spot); model.transform.localRotation = Quaternion.LookRotation(Vector3.left); // 보는 사람의 오른쪽이 총구
                Bounds b = WeaponAssembler.BoundsOf(model.transform, spot); model.transform.localPosition = -b.center; var c = spot.gameObject.AddComponent<BoxCollider>(); c.size = b.size + Vector3.one * .04f;
                Box("Hook", spot, new Vector3(0, -b.extents.y - .02f, -.1f), new Vector3(Mathf.Min(.5f, b.size.x * .6f), .025f, .22f), Orange, false); TextMesh t = Text(weapons[i].displayName, spot, new Vector3(0, -b.extents.y - .09f, 0), .09f); t.transform.localRotation = Quaternion.Euler(0, 180, 0);
            }
            Box("Table", root, new Vector3(-5.2f, .45f, 0), new Vector3(1.8f, .9f, .7f), Paint); GrenadeData[] grenades = WeaponAssembler.AllGrenades();
            for (int i = 0; i < grenades.Length; i++) // 물리와 스크립트를 뗀 모형만 놓는다
            {
                var g = Object.Instantiate(grenades[i].prefab, root); g.name = grenades[i].id; Object.DestroyImmediate(g.GetComponent<Grenade>()); Object.DestroyImmediate(g.GetComponent<Rigidbody>()); g.transform.localPosition = new Vector3(-5.9f + i * .2f, .9f + grenades[i].halfHeight, 0);
            }
            Box("AmmoCrate", root, new Vector3(5.2f, .35f, 0), new Vector3(1.1f, .7f, .7f), Paint).AddComponent<RangeStation>();
        }

        private static void Player(WeaponData[] weapons)
        {
            var player = new GameObject("Player"); player.transform.position = new Vector3(0, .05f, 0); var c = player.AddComponent<CharacterController>(); c.height = 1.8f; c.radius = .35f; c.center = new Vector3(0, .9f, 0); c.stepOffset = .35f; c.slopeLimit = 48f;
            Camera cam = Eye(player.transform); cam.tag = "MainCamera"; cam.gameObject.AddComponent<AudioListener>();
            var so = new SerializedObject(player.AddComponent<FirstPersonController>()); so.FindProperty("cameraPivot").objectReferenceValue = cam.transform; so.ApplyModifiedPropertiesWithoutUndo();
            player.AddComponent<Interactor>(); player.AddComponent<ViewModel>().Configure(cam, Arms()); player.AddComponent<WeaponArsenal>().Configure(weapons, WeaponAssembler.AllGrenades()); player.AddComponent<WeaponHud>();
        }

        private static Camera Eye(Transform parent)
        {
            var cam = new GameObject("CameraPivot").AddComponent<Camera>(); cam.transform.SetParent(parent, false); cam.transform.localPosition = new Vector3(0, 1.65f, 0); cam.nearClipPlane = .03f; cam.farClipPlane = 2000f; cam.fieldOfView = 70f; // 조준하면 가늠자가 눈 6cm 앞까지 온다
            cam.clearFlags = CameraClearFlags.Skybox; var d = cam.GetUniversalAdditionalCameraData(); d.renderPostProcessing = true; d.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; d.antialiasingQuality = AntialiasingQuality.High; return cam;
        }

        // ---------- 사진 ----------
        /// <summary>무기마다 진열 사진(rack_), 1인칭(fp_), 조준(aim_)과 사격장 전경을 PNG로 찍는다. 폴더: 환경 변수 RPG_SHOTS, 없으면 Temp/WeaponShots. -nographics로는 안 된다.</summary>
        public static void Shots()
        {
            string dir = Environment.GetEnvironmentVariable("RPG_SHOTS"); if (string.IsNullOrEmpty(dir)) dir = Path.GetFullPath("Temp/WeaponShots"); Directory.CreateDirectory(dir);
            EditorSceneManager.OpenScene(ScenePath); DynamicGI.UpdateEnvironment(); const int W = 1600, H = 900;
            var hdr = new RenderTexture(W, H, 24, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var rt = new RenderTexture(W, H, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB); var image = new Texture2D(W, H, TextureFormat.RGB24, false); // RegionBuilder.Shots와 같은 방식
            void Snap(Camera cam, string name)
            {
                cam.targetTexture = hdr; for (int i = 0; i < 2; i++) cam.Render(); Graphics.Blit(hdr, rt); RenderTexture old = RenderTexture.active; RenderTexture.active = rt; image.ReadPixels(new Rect(0, 0, W, H), 0, 0); RenderTexture.active = old; cam.targetTexture = null; File.WriteAllBytes($"{dir}/{name}.png", image.EncodeToPNG());
            }
            var free = Eye(null); free.name = "ShotCam"; void Look(Vector3 from, Vector3 to, float fov) { free.transform.position = from; free.transform.LookAt(to); free.fieldOfView = fov; }
            Look(new Vector3(6, 4.5f, -9), new Vector3(0, .5f, 22), 60); Snap(free, "range_overview"); Look(new Vector3(0, 1.65f, 1.5f), new Vector3(0, 1.35f, -4.2f), 75); Snap(free, "range_rack");

            var studio = new GameObject("Studio").transform; studio.position = new Vector3(0, 0, -80); Box("Back", studio, new Vector3(0, 1.5f, -1.2f), new Vector3(12, 6, .1f), Dark); int count = 0;
            var stand = new GameObject("Stand").transform; stand.position = new Vector3(0, 0, -60); // 1인칭 사진은 빈 땅에서 과녁을 보고 찍는다
            Target("ShotTarget", stand.position + Vector3.forward * 14f, 0f, true); Camera eye = Eye(stand); var view = stand.gameObject.AddComponent<ViewModel>(); view.Configure(eye, Arms()); view.Prepare();
            foreach (WeaponData w in WeaponAssembler.AllWeapons())
            {
                var show = Object.Instantiate(w.prefab, studio); Ready(show, w); show.transform.localRotation = Quaternion.LookRotation(Vector3.left); Bounds b = WeaponAssembler.BoundsOf(show.transform, null); show.transform.position += studio.position + Vector3.up * 1.5f - b.center;
                Vector3 mid = studio.position + Vector3.up * 1.5f; Look(mid + new Vector3(-.45f, .28f, 1f).normalized * (b.size.magnitude * 1.75f), mid, 36); Snap(free, "rack_" + w.id); Object.DestroyImmediate(show);

                var held = Object.Instantiate(w.prefab, view.Mount, false); Ready(held, w); foreach (Renderer r in held.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off; var gun = held.GetComponent<Gun>(); view.PoseStill(gun, false); Snap(eye, "fp_" + w.id); view.PoseStill(gun, true); Snap(eye, "aim_" + w.id); Object.DestroyImmediate(held); count++;
            }
            Object.DestroyImmediate(hdr); Object.DestroyImmediate(rt); Object.DestroyImmediate(image); EditorSceneManager.OpenScene(ScenePath); Debug.Log($"[Weapon] 사진 {count * 3 + 2}장: {dir}"); // 사진용 물체는 저장하지 않고 버린다
        }

        public static void ShotsFromCommandLine()
        {
            try { Shots(); } catch (Exception e) { Debug.LogException(e); EditorApplication.Exit(1); }
        }

        private static void Ready(GameObject go, WeaponData w) { var m = go.GetComponent<WeaponModel>(); m.Prepare(); m.SetAmmo(w.magazine, w.magazine); go.GetComponent<Gun>().data = w; }
    }
}
