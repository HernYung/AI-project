using System.Linq;
using RPG.Core;
using RPG.Items;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace RPG.EditorTools
{
    /// <summary>장면에서 저장되는 물체(ISaved)와 가져가면 없어지는 것(물건, 광맥)마다 고정 ID를 적어 둔다. 장면을 만드는 도구가 끝에 부른다. 이미 있는 ID는 바꾸지 않는다.</summary>
    public static class SaveSetup
    {
        [MenuItem("RPG/저장 ID 붙이기")]
        private static void BakeOpen() { Scene s = SceneManager.GetActiveScene(); Bake(s); EditorSceneManager.MarkSceneDirty(s); }

        public static void Bake(Scene scene)
        {
            int made = 0; var all = scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<MonoBehaviour>(true)).Where(m => m is ISaved || m is SaveId || m is Pickup || m is OreVein).Select(m => m.gameObject).Distinct().ToArray();
            foreach (GameObject g in all)
            {
                if (!g.TryGetComponent(out SaveId o)) o = g.AddComponent<SaveId>();
                if (o.id.Length == 0) { o.id = SaveId.PathOf(g.transform); made++; }
                if (PrefabUtility.IsPartOfPrefabInstance(o)) PrefabUtility.RecordPrefabInstancePropertyModifications(o);
            }
            foreach (var same in all.Select(g => g.GetComponent<SaveId>()).GroupBy(o => o.id).Where(k => k.Count() > 1)) Debug.LogError($"[Save] 같은 ID가 {same.Count()}개: {same.Key}", same.First());
            Debug.Log($"[Save] 저장 물체 {all.Length}개, 새 ID {made}개");
        }
    }
}
