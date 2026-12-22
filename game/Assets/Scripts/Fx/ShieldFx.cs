using UnityEngine;

namespace RPG.Effects
{
    /// <summary>둥근 보호막. ShieldFx.Make로 붙이고 On으로 켜고 끈다. 맞은 자리를 Hit으로 알리면 물결이 퍼진다. 막는 일(피해)은 하지 않고 보이기만 한다.</summary>
    public class ShieldFx : MonoBehaviour
    {
        private static readonly int PowerId = Shader.PropertyToID("_Power"), HitsId = Shader.PropertyToID("_Hits"), RadiusId = Shader.PropertyToID("_Radius"), ColorId = Shader.PropertyToID("_Color");
        private readonly Vector4[] hits = new Vector4[8];
        private Material mat;
        private MeshRenderer body;
        private float radius, power;
        private int next;

        /// <summary>켜져 있는가. 켜면 아래서 위로 닫히고 끄면 열린다.</summary>
        public bool On { get; set; }

        /// <summary>은행이 없으면 null.</summary>
        public static ShieldFx Make(Transform parent, Vector3 center, float radius, Color? color = null)
        {
            if (FxCore.I == null) return null; GameObject go = GameObject.CreatePrimitive(PrimitiveType.Sphere); Destroy(go.GetComponent<Collider>()); go.name = "Shield"; go.transform.SetParent(parent, false); go.transform.localPosition = center; Vector3 s = go.transform.lossyScale; go.transform.localScale = new Vector3(1f / s.x, 1f / s.y, 1f / s.z) * (radius * 2f);
            ShieldFx f = go.AddComponent<ShieldFx>(); f.radius = radius; f.mat = new Material(FxBank.I.shield) { hideFlags = HideFlags.HideAndDontSave }; f.mat.SetFloat(RadiusId, radius); if (color.HasValue) f.mat.SetColor(ColorId, color.Value); f.body = go.GetComponent<MeshRenderer>(); f.body.sharedMaterial = f.mat; f.body.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; f.body.enabled = false;
            for (int i = 0; i < 8; i++) f.hits[i].w = -1f; f.mat.SetVectorArray(HitsId, f.hits); f.On = true; return f;
        }

        public void Hit(Vector3 at)
        {
            Vector3 p = (at - transform.position).normalized * radius; hits[next] = new Vector4(p.x, p.y, p.z, 0f); next = (next + 1) % hits.Length; at = transform.position + p; Fx.Sparks(at, p.normalized, 6, 4f, Fx.Coil); Fx.Shine(at, 3f, 2.5f, 0.12f, new Color(0.5f, 0.78f, 1f));
        }

        private void Update()
        {
            power = Mathf.MoveTowards(power, On ? 1f : 0f, Time.deltaTime * 2.2f); if (body.enabled != power > 0f) body.enabled = power > 0f; if (power <= 0f) return;
            for (int i = 0; i < hits.Length; i++) if (hits[i].w >= 0f) { hits[i].w += Time.deltaTime; if (hits[i].w > 0.9f) hits[i].w = -1f; } mat.SetFloat(PowerId, power); mat.SetVectorArray(HitsId, hits);
        }

        private void OnDestroy() => Destroy(mat);
    }
}
