using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using RPG.UI;

namespace RPG.EditorTools
{
    /// <summary>첫 화면 장면(Assets/Scenes/Title.unity): 어두운 하늘과 먼지 낀 땅, 멀리 도는 빛. 글과 단추는 GameMenu가 얹는다. 명령줄: -executeMethod RPG.EditorTools.TitleSceneBuilder.Build</summary>
    public static class TitleSceneBuilder
    {
        public const string ScenePath = "Assets/Scenes/" + GameMenu.TitleScene + ".unity";

        [MenuItem("RPG/화면/첫 화면 장면 만들기")]
        public static void Build()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = new Color(0.05f, 0.06f, 0.055f); RenderSettings.fog = true; RenderSettings.fogMode = FogMode.Linear; RenderSettings.fogColor = new Color(0.035f, 0.045f, 0.04f); RenderSettings.fogStartDistance = 10f; RenderSettings.fogEndDistance = 90f;
            var cam = new GameObject("Camera").AddComponent<Camera>(); cam.tag = "MainCamera"; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = RenderSettings.fogColor; cam.fieldOfView = 50f; cam.transform.SetPositionAndRotation(new Vector3(0f, 1.6f, 0f), Quaternion.Euler(-2f, 0f, 0f)); cam.gameObject.AddComponent<AudioListener>(); cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane); ground.name = "Ground"; ground.transform.localScale = Vector3.one * 30f;
            var light = new GameObject("Light").AddComponent<Light>(); light.type = LightType.Directional; light.color = new Color(0.59f, 0.84f, 1f); light.intensity = 0.7f; light.transform.rotation = Quaternion.Euler(12f, 150f, 0f);
            EditorSceneManager.SaveScene(scene, ScenePath);
            var list = EditorBuildSettings.scenes.Where(s => s.path != ScenePath).ToList(); list.Insert(0, new EditorBuildSettingsScene(ScenePath, true)); EditorBuildSettings.scenes = list.ToArray(); Debug.Log("[Ui] 첫 화면 장면을 만들고 빌드 맨 앞에 넣었다");
        }
    }
}
