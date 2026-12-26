using RPG.Effects;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 추락 현장의 불. 불꽃, 불똥, 검은 연기는 FxCore가 그리고, 여기서는 둘레의 땅과 잔해를 비추는 진짜 불빛 하나를 흔든다.
    /// 불빛의 자리도 조금씩 움직여 그림자가 일렁인다. 멀면 불꽃을 쉬고, 더 멀면 불빛도 끈다.
    /// </summary>
    public class WreckFire : MonoBehaviour
    {
        [Tooltip("불이 난 자리의 반지름(m)")] public float radius = 0.9f;
        [Tooltip("불빛 세기(반지름 1m 기준)와 닿는 거리(m)")] public float power = 7f, reach = 7f;
        public Vector3 wind = new Vector3(1.7f, 0f, 0.75f);
        [Tooltip("이보다 멀면 불꽃을, 두 배 멀면 불빛을 쉰다(m)")] public float far = 110f;
        private static readonly Color Warm = new Color(1f, 0.60f, 0.24f), Deep = new Color(1f, 0.45f, 0.12f);
        private Light lamp; private float next, scar, seed;

        private void OnEnable()
        {
            seed = Random.value * 90f; scar = 0f; if (lamp != null) return; var g = new GameObject("Fire Light"); g.transform.SetParent(transform, false); lamp = g.AddComponent<Light>(); lamp.type = LightType.Point; lamp.range = reach * (0.6f + radius * 0.5f); lamp.shadows = LightShadows.Soft; lamp.shadowStrength = 0.85f; lamp.shadowNearPlane = 0.2f;
        }

        private void Update()
        {
            Camera eye = Camera.main; float d = eye == null ? 0f : Vector3.Distance(eye.transform.position, transform.position); lamp.enabled = d < far * 2f; if (!lamp.enabled) return;
            float t = Time.time, slow = Mathf.PerlinNoise(t * 0.7f, seed), quick = Mathf.PerlinNoise(t * 5.5f, seed + 7f), spit = Mathf.PerlinNoise(t * 13f, seed + 13f), k = 0.62f + slow * 0.42f + quick * 0.30f + spit * 0.12f;
            lamp.intensity = power * radius * k; lamp.color = Color.Lerp(Deep, Warm, slow * 0.6f + quick * 0.5f); lamp.transform.localPosition = new Vector3((quick - 0.5f) * 0.35f * radius, 0.55f + radius * 0.55f + (slow - 0.5f) * 0.3f, (spit - 0.5f) * 0.35f * radius);
            if (d > far || t < next) return; next = t + 0.05f; Fx.WreckBurn(transform.position, radius, Mathf.Clamp(k, 0.6f, 1.3f), wind); if (t >= scar) { scar = t + 45f; Fx.WreckScar(transform.position, radius); }
        }
    }
}
