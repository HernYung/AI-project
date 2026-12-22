using UnityEngine;

namespace RPG.Effects
{
    /// <summary>둥지 둘레 땅과 벽을 덮는 젖은 막. 낮은 상자 안의 면에 붙어 그려진다(데칼). 천천히 퍼지고, 둥지가 죽으면 Wither로 오그라든다.</summary>
    public class NestMembrane : MonoBehaviour
    {
        private static readonly int GrowId = Shader.PropertyToID("_Grow"), SeedId = Shader.PropertyToID("_Seed"), GlowId = Shader.PropertyToID("_Glow");
        private Material mat;
        private float grow, goal = 1f, speed;
        private Color glow;

        /// <summary>height = 땅 위로 덮는 높이(벽을 타게 하려면 크게). 은행이 없으면 null.</summary>
        public static NestMembrane Make(Transform parent, Vector3 at, float radius, float height = 0.6f, float seconds = 20f, float start = 0.6f)
        {
            if (FxCore.I == null) return null; GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube); Destroy(go.GetComponent<Collider>()); go.name = "Membrane"; go.transform.position = at + Vector3.up * (height * 0.5f - 0.4f); go.transform.localScale = new Vector3(radius * 2f, height + 0.8f, radius * 2f); go.transform.SetParent(parent, true);
            NestMembrane m = go.AddComponent<NestMembrane>(); m.mat = new Material(FxBank.I.membrane) { hideFlags = HideFlags.HideAndDontSave }; m.mat.SetFloat(SeedId, Mathf.Abs(at.x * 0.37f + at.z * 0.71f) % 50f); m.glow = m.mat.GetColor(GlowId); m.grow = start; m.speed = 1f / Mathf.Max(0.1f, seconds); m.mat.SetFloat(GrowId, start); MeshRenderer r = go.GetComponent<MeshRenderer>(); r.sharedMaterial = m.mat; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; return m;
        }

        public void Wither(float seconds = 12f) { goal = 0f; speed = 1f / Mathf.Max(0.1f, seconds); enabled = true; }

        private void Update()
        {
            grow = Mathf.MoveTowards(grow, goal, Time.deltaTime * speed); mat.SetFloat(GrowId, grow); if (goal <= 0f) mat.SetColor(GlowId, glow * grow); if (grow != goal) return; if (goal <= 0f) Destroy(gameObject); else enabled = false;
        }

        private void OnDestroy() => Destroy(mat);
    }
}
