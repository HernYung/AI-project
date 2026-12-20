using RPG.Interaction;
using RPG.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace RPG.EditorTools
{
    /// <summary>
    /// 1인칭 이동 확인용 테스트 씬을 만든다.
    /// - 에디터 메뉴: RPG > 테스트 씬 만들기
    /// - 명령줄: Unity.exe -batchmode -quit -projectPath game -executeMethod RPG.EditorTools.TestSceneBuilder.BuildFromCommandLine
    /// 만든 씬은 Assets/Scenes/TestPlayground.unity에 저장하고 빌드 목록 맨 앞에 넣는다.
    /// 정면 5m에 기계 시험 구역(MechanismBayBuilder)이 있다. 레버는 E 키로 작동한다.
    /// </summary>
    public static class TestSceneBuilder
    {
        private const string ScenePath = "Assets/Scenes/TestPlayground.unity";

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
            CreateGround();
            CreateObstacles();
            CreatePlayer();
            MechanismBayBuilder.Build(new Vector3(0f, 0f, 5f));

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
            light.intensity = 1.2f;
            light.shadows = LightShadows.Soft;
            lightObject.transform.rotation = Quaternion.Euler(50f, -30f, 0f);
        }

        private static void CreateGround()
        {
            GameObject ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "Ground";
            ground.transform.localScale = new Vector3(10f, 1f, 10f); // 100m x 100m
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
