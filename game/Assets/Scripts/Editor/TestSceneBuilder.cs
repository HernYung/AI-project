using RPG.Interaction;
using RPG.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

namespace RPG.EditorTools
{
    /// <summary>
    /// 1인칭 이동 확인용 테스트 씬을 만든다.
    /// - 에디터 메뉴: RPG > 테스트 씬 만들기
    /// - 명령줄: Unity.exe -batchmode -quit -projectPath game -executeMethod RPG.EditorTools.TestSceneBuilder.BuildFromCommandLine
    /// 만든 씬은 Assets/Scenes/TestPlayground.unity에 저장하고 빌드 목록 맨 앞에 넣는다.
    /// 정면 5m에 기계 시험 구역(MechanismBayBuilder)이 있다. 레버는 E 키로 작동한다.
    /// 분위기(brain ART-0003): 해 질 녘의 어두운 개척지. 낮은 해, 옅은 안개, 블룸과 ACES 톤매핑.
    /// </summary>
    public static class TestSceneBuilder
    {
        private const string ScenePath = "Assets/Scenes/TestPlayground.unity";
        private const string VolumeProfilePath = "Assets/Settings/TestPlayground_Volume.asset";

        [MenuItem("RPG/테스트 씬 만들기")]
        public static void BuildFromMenu()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Build();
            EditorUtility.DisplayDialog("테스트 씬", $"{ScenePath}를 만들었습니다. Play를 눌러 확인하세요.", "확인");
        }

        public static void BuildFromCommandLine()
        {
            Build();
        }

        private static void Build()
        {
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            CreateLight();
            CreateEnvironment();
            CreatePostProcessing();
            CreateGround();
            CreateObstacles();
            CreatePlayer();
            // 옛 기계 부품은 지웠다(IDEA-0017). 부품이 다시 생기면 자동으로 세운다.
            if (AssetDatabase.LoadAssetAtPath<GameObject>($"{MechanismModelPostprocessor.Folder}/control_console.fbx") != null)
                MechanismBayBuilder.Build(new Vector3(0f, 0f, 5f));
            RiggedV2Setup.AddLineup(); // 리깅 2차 모델 시험 줄(z=42)

            System.IO.Directory.CreateDirectory("Assets/Scenes");
            EditorSceneManager.SaveScene(scene, ScenePath);
            AddToBuildSettings(ScenePath);
            Debug.Log($"[TestSceneBuilder] {ScenePath} 생성 완료");
        }

        private static void CreateLight()
        {
            var lightObject = new GameObject("Directional Light");
            Light light = lightObject.AddComponent<Light>();
            light.type = LightType.Directional;
            light.color = new Color(0.92f, 0.93f, 0.97f); // 거의 중성. 따뜻한 해는 ACES에서 회색 장갑을 갈색으로 바꾼다
            light.intensity = 0.9f;
            light.shadows = LightShadows.Soft;
            // 낮은 해가 비스듬히: 긴 그림자로 형태를 살린다.
            lightObject.transform.rotation = Quaternion.Euler(28f, -35f, 0f);
            // 그림자 톱니(그림자 여드름)를 줄이려고 파이프라인 기본값 대신 바이어스를 직접 준다.
            if (!lightObject.TryGetComponent(out UniversalAdditionalLightData data)) data = lightObject.AddComponent<UniversalAdditionalLightData>();
            data.usePipelineSettings = false;
            light.shadowBias = 0.12f;
            light.shadowNormalBias = 0.6f;
        }

        private static void CreateEnvironment()
        {
            // 하늘 대신 어두운 단색 배경과 3색 주변광. 안개로 먼 곳을 흐린다.
            RenderSettings.skybox = null;
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.1f, 0.12f, 0.17f);
            RenderSettings.ambientEquatorColor = new Color(0.07f, 0.07f, 0.08f);
            RenderSettings.ambientGroundColor = new Color(0.03f, 0.03f, 0.03f);
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.Exponential;
            RenderSettings.fogDensity = 0.035f;
            RenderSettings.fogColor = new Color(0.2f, 0.23f, 0.28f);
        }

        private static void CreatePostProcessing()
        {
            // 볼륨 프로필을 새로 만든다(구성 요소는 프로필 에셋의 하위 에셋으로 저장).
            if (AssetDatabase.LoadAssetAtPath<VolumeProfile>(VolumeProfilePath) != null) AssetDatabase.DeleteAsset(VolumeProfilePath);
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, VolumeProfilePath);

            var tonemapping = profile.Add<Tonemapping>(true);
            tonemapping.mode.Override(TonemappingMode.ACES);
            var bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(0.9f);
            bloom.intensity.Override(0.8f);
            bloom.scatter.Override(0.65f);
            var color = profile.Add<ColorAdjustments>(true);
            color.postExposure.Override(0.6f);
            color.contrast.Override(4f);
            color.saturation.Override(-12f);
            var vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.28f);
            vignette.smoothness.Override(0.45f);
            var grain = profile.Add<FilmGrain>(true);
            grain.type.Override(FilmGrainLookup.Thin1);
            grain.intensity.Override(0.12f);
            foreach (VolumeComponent component in profile.components) AssetDatabase.AddObjectToAsset(component, profile);
            EditorUtility.SetDirty(profile);
            AssetDatabase.SaveAssets();

            var volumeObject = new GameObject("Global Volume");
            Volume volume = volumeObject.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;
        }

        private static void CreateGround()
        {
            GameObject ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            ground.transform.localScale = new Vector3(10f, 1f, 10f); // 100m x 100m
            Material groundMaterial = MechanismBayBuilder.GetMaterial("Ground");
            if (groundMaterial != null) ground.GetComponent<Renderer>().sharedMaterial = groundMaterial;
        }

        private static void CreateObstacles()
        {
            var root = new GameObject("Obstacles").transform;

            // 상자: 충돌과 거리감 확인
            for (int i = 0; i < 6; i++)
            {
                CreateBox(root, $"Box {i + 1}", new Vector3(-10f + i * 4f, 0.5f, 10f), Vector3.one);
            }

            // 계단: CharacterController의 stepOffset 확인 (단 높이 0.2m)
            for (int i = 0; i < 8; i++)
            {
                CreateBox(root, $"Step {i + 1}", new Vector3(10f, 0f, i * 0.4f), new Vector3(3f, 0.2f * (i + 1), 0.4f), anchorBottom: true);
            }

            // 경사로: 약 25도
            GameObject ramp = CreateBox(root, "Ramp", new Vector3(-10f, 1f, -5f), new Vector3(4f, 0.3f, 8f));
            ramp.transform.rotation = Quaternion.Euler(-25f, 0f, 0f);

            // 점프 확인용 단: 높이 1m
            CreateBox(root, "Ledge", new Vector3(0f, 0.5f, -10f), new Vector3(6f, 1f, 3f));

            // 천장 충돌 확인용 낮은 지붕 (바닥에서 2.6m)
            CreateBox(root, "Low Roof", new Vector3(0f, 2.75f, 20f), new Vector3(6f, 0.3f, 6f));
        }

        private static GameObject CreateBox(Transform parent, string name, Vector3 position, Vector3 size, bool anchorBottom = false)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            box.name = name;
            box.transform.SetParent(parent, false);
            box.transform.localScale = size;
            box.transform.position = anchorBottom ? new Vector3(position.x, size.y * 0.5f, position.z) : position;
            return box;
        }

        private static void CreatePlayer()
        {
            var player = new GameObject("Player");
            player.transform.position = Vector3.zero;

            CharacterController controller = player.AddComponent<CharacterController>();
            controller.height = 1.8f;
            controller.radius = 0.35f;
            controller.center = new Vector3(0f, 0.9f, 0f);
            controller.stepOffset = 0.3f;
            controller.slopeLimit = 45f;

            var pivot = new GameObject("CameraPivot");
            pivot.transform.SetParent(player.transform, false);
            pivot.transform.localPosition = new Vector3(0f, 1.65f, 0f);
            Camera camera = pivot.AddComponent<Camera>();
            camera.nearClipPlane = 0.05f;
            camera.fieldOfView = 70f;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.2f, 0.23f, 0.28f); // 안개색과 같게: 먼 곳이 하늘로 녹아든다
            if (!pivot.TryGetComponent(out UniversalAdditionalCameraData cameraData)) cameraData = pivot.AddComponent<UniversalAdditionalCameraData>();
            cameraData.renderPostProcessing = true;
            cameraData.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            cameraData.antialiasingQuality = AntialiasingQuality.High;
            pivot.tag = "MainCamera";
            pivot.AddComponent<AudioListener>();

            FirstPersonController fpc = player.AddComponent<FirstPersonController>();
            var serialized = new SerializedObject(fpc);
            serialized.FindProperty("cameraPivot").objectReferenceValue = pivot.transform;
            serialized.ApplyModifiedPropertiesWithoutUndo();

            player.AddComponent<Interactor>();
        }

        private static void AddToBuildSettings(string path)
        {
            var scenes = new System.Collections.Generic.List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
            scenes.RemoveAll(s => s.path == path);
            scenes.Insert(0, new EditorBuildSettingsScene(path, true));
            EditorBuildSettings.scenes = scenes.ToArray();
        }
    }
}
