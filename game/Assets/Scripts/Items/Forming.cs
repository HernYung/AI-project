using System.Collections.Generic;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>빛에서 굳어 가는 물건. 아래부터 실제 모습으로 차오르고, 아직 차지 않은 위는 옅은 빛 윤곽으로 보인다(Resources/Items/Forming.shader).</summary>
    public class Forming : MonoBehaviour
    {
        private static readonly int LevelId = Shader.PropertyToID("_Level"), BaseMapId = Shader.PropertyToID("_BaseMap"), BaseColorId = Shader.PropertyToID("_BaseColor"), EmissionId = Shader.PropertyToID("_EmissionColor");
        private readonly List<Material> mats = new List<Material>();
        private Bounds bounds;
        public Vector3 Edge { get; private set; }
        public Vector3 Center => bounds.center;

        /// <summary>작업판 위에 물건 모형을 놓는다. 모형이나 셰이더가 없으면 null(제작은 그대로 된다).</summary>
        public static Forming Create(ItemData item, Transform plate)
        {
            GameObject prefab = item.WorldPrefab; Transform shape = prefab != null ? prefab.transform.Find("Model") : null; Shader shader = Resources.Load<Shader>("Items/Forming"); if (shape == null || shader == null || !shader.isSupported) return null;
            var f = new GameObject("Forming_" + item.id).AddComponent<Forming>(); f.transform.SetPositionAndRotation(plate.position, plate.rotation); Instantiate(shape.gameObject, f.transform, false); f.Prepare(shader, plate.position); return f;
        }

        private void Prepare(Shader shader, Vector3 on)
        {
            var made = new Dictionary<Material, Material>(); bool first = true; Renderer[] all = GetComponentsInChildren<Renderer>();
            foreach (Renderer r in all)
            {
                Material[] own = r.sharedMaterials;
                for (int i = 0; i < own.Length; i++)
                {
                    Material from = own[i]; if (from == null) continue; if (made.TryGetValue(from, out Material done)) { own[i] = done; continue; }
                    var m = new Material(shader); if (from.HasProperty(BaseMapId)) m.SetTexture(BaseMapId, from.GetTexture(BaseMapId)); if (from.HasProperty(BaseColorId)) m.SetColor(BaseColorId, from.GetColor(BaseColorId)); if (from.IsKeywordEnabled("_EMISSION")) m.SetColor(EmissionId, from.GetColor(EmissionId)); mats.Add(m); made[from] = m; own[i] = m;
                }
                r.sharedMaterials = own; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; if (first) { bounds = r.bounds; first = false; } else bounds.Encapsulate(r.bounds);
            }
            Vector3 move = on - new Vector3(bounds.center.x, bounds.min.y, bounds.center.z) + Vector3.up * 0.005f; transform.position += move; bounds.center += move;
        }

        public void Fill(float t)
        {
            float y = Mathf.Lerp(bounds.min.y - 0.01f, bounds.max.y + 0.01f, t); Edge = new Vector3(bounds.center.x, y, bounds.center.z); for (int i = 0; i < mats.Count; i++) mats[i].SetFloat(LevelId, y);
        }
        private void OnDestroy() { foreach (Material m in mats) Destroy(m); }
    }
}
