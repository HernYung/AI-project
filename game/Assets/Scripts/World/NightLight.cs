using System;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.World
{
    /// <summary>
    /// 어두워지면 켜지는 등(투광등, 표지등). 켜질 때 형광등처럼 두어 번 떨고, 등마다 켜지는 때가 조금씩 다르다.
    /// 꺼져 있으면 Light와 발광 물체를 아예 끄므로 낮에는 비용이 없다. 켜지고 나면 Update도 돌지 않는다.
    /// </summary>
    public class NightLight : MonoBehaviour
    {
        public Light[] lamps = Array.Empty<Light>();
        [Tooltip("켜졌을 때만 보이는 것(빛나는 유리, 불빛)")] public Renderer[] glows = Array.Empty<Renderer>();
        [Tooltip("켜질 때까지 가장 오래 걸리는 시간(초)")] public float delay = 3f;
        [Tooltip("밤이 아니어도 늘 켜 둔다")] public bool always;

        private float[] power;
        private float at;
        private bool want;
        public bool On { get; private set; }

        private void Awake()
        {
            power = new float[lamps.Length]; for (int i = 0; i < power.Length; i++) power[i] = lamps[i].intensity;
            DayCycle.LampsChanged += Switch; Apply(always || DayCycle.Lamps ? 1f : 0f); enabled = false;
        }
        private void Start() { if (!always && DayCycle.Lamps != On) Apply(DayCycle.Lamps ? 1f : 0f); }
        private void OnDestroy() => DayCycle.LampsChanged -= Switch;

        private void Switch(bool on) { if (always) return; want = on; at = Time.time + Random.value * delay; enabled = true; }

        private void Update()
        {
            float t = Time.time - at; if (t < 0f) return; if (!want) { Apply(0f); enabled = false; return; }
            if (t > 0.9f) { Apply(1f); enabled = false; return; }
            Apply(t < 0.08f || t > 0.22f && t < 0.3f ? 0.7f : t < 0.55f ? 0f : 0.35f + 0.65f * Mathf.InverseLerp(0.55f, 0.9f, t));
        }

        private void Apply(float k)
        {
            On = k > 0f; for (int i = 0; i < lamps.Length; i++) if (lamps[i] != null) { lamps[i].enabled = On; lamps[i].intensity = power[i] * k; }
            foreach (Renderer r in glows) if (r != null) r.enabled = On;
        }
    }
}
