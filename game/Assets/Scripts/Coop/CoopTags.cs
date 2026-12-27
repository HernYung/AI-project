using System.Collections.Generic;
using RPG.UI;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.Coop
{
    /// <summary>다른 사람 머리 위의 이름. 멀면 거리도 보인다. 쓰러지면 색이 바뀐다.</summary>
    [DefaultExecutionOrder(200)]
    public class CoopTags : MonoBehaviour
    {
        private readonly Dictionary<int, (Label name, Label far)> tags = new Dictionary<int, (Label, Label)>(); private VisualElement root;
        private void Awake() { root = Ui.Root(gameObject, 2); root.pickingMode = PickingMode.Ignore; }

        private void LateUpdate()
        {
            CoopSession s = CoopSession.I; Camera cam = Camera.main; if (s == null || cam == null || root.panel == null) return;
            foreach (var t in tags) if (!s.Men.ContainsKey(t.Key)) { Ui.Show(t.Value.name.parent, false); }
            foreach (CoopMan m in s.Men.Values)
            {
                if (m == null) continue; if (!tags.TryGetValue(m.Number, out var tag)) { VisualElement box = Ui.Box(root, "coop-tag"); box.pickingMode = PickingMode.Ignore; var name = new Label { pickingMode = PickingMode.Ignore }; name.AddToClassList("coop-name"); box.Add(name); var far = new Label { pickingMode = PickingMode.Ignore }; far.AddToClassList("coop-far"); box.Add(far); tags[m.Number] = tag = (name, far); }
                VisualElement at = tag.name.parent; Vector3 v = cam.WorldToViewportPoint(m.Head); bool on = v.z > 0.3f && v.x > -0.1f && v.x < 1.1f && v.y > -0.1f && v.y < 1.1f && !UiFocus.Busy; Ui.Show(at, on); if (!on) continue;
                if (tag.name.text != m.Name) tag.name.text = m.Name; string far2 = v.z > 15f ? $"{Mathf.RoundToInt(v.z)}m" : ""; if (tag.far.text != far2) tag.far.text = far2; at.EnableInClassList("down", m.Now.dead); Rect r = root.layout; at.style.left = v.x * r.width; at.style.top = (1f - v.y) * r.height;
            }
        }
    }
}
