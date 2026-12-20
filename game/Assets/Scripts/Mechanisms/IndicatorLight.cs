using UnityEngine;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 상태 표시등. 켜짐과 꺼짐에 따라 발광 색을 바꾸고, 자식 Light가 있으면 그 색도 맞춘다.
    /// URP Lit 머티리얼 기준이다(_BaseColor, _EmissionColor).
    /// </summary>
    [RequireComponent(typeof(Renderer))]
    public class IndicatorLight : MonoBehaviour
    {
        private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");
        private static readonly int EmissionColorId = Shader.PropertyToID("_EmissionColor");

        [SerializeField] private Color onColor = new Color(0.25f, 1f, 0.45f);
        [SerializeField] private Color offColor = new Color(1f, 0.3f, 0.15f);
        [SerializeField] private float emissionIntensity = 4f;

        private Material material;
        private Light glow;

        private void Awake()
        {
            material = GetComponent<Renderer>().material; // 이 표시등 전용 인스턴스
            material.EnableKeyword("_EMISSION");
            glow = GetComponentInChildren<Light>();
            SetOn(false);
        }

        public void SetOn(bool on)
        {
            Color c = on ? onColor : offColor;
            if (material != null)
            {
                material.SetColor(BaseColorId, c * 0.6f);
                material.SetColor(EmissionColorId, c * emissionIntensity);
            }
            if (glow != null) glow.color = c;
        }

        private void OnDestroy()
        {
            if (material != null) Destroy(material);
        }
    }
}
