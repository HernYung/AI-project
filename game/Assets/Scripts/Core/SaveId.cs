using UnityEngine;

namespace RPG.Core
{
    /// <summary>
    /// 장면 물체의 고정 ID. 비어 있으면 장면 안의 경로로 정한다. 장면을 만들 때 SaveSetup.Bake가 적어 두므로 나중에 부모가 바뀌어도 그대로다.
    /// ISaved가 없는 물체에 붙이면 "부서져 없어졌는가"만 저장한다.
    /// </summary>
    [DisallowMultipleComponent]
    public class SaveId : MonoBehaviour
    {
        public string id = "";

        private void OnDestroy() => Save.Lost(this);

        /// <summary>장면 이름/부모/…/이름. 같은 이름의 형제는 #번호로 가른다.</summary>
        public static string PathOf(Transform t)
        {
            string path = "";
            for (; t != null; t = t.parent)
            {
                int same = 0; string name = t.name;
                if (t.parent != null) { for (int i = 0; i < t.GetSiblingIndex(); i++) if (t.parent.GetChild(i).name == name) same++; }
                else foreach (GameObject g in t.gameObject.scene.GetRootGameObjects()) { if (g == t.gameObject) break; if (g.name == name) same++; }
                path = $"/{name}{(same > 0 ? "#" + same : "")}{path}"; if (t.parent == null) return t.gameObject.scene.name + path;
            }
            return path;
        }
    }
}
