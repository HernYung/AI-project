using UnityEngine;

namespace RPG.World
{
    /// <summary>비상등 깜빡임. Pulse는 경보처럼 일정하게, Flicker는 고장 난 등처럼 불규칙하게.</summary>
    [RequireComponent(typeof(Light))]
    public class LightFlicker : MonoBehaviour
    {
        public enum Mode { Pulse, Flicker }
        public Mode mode = Mode.Pulse;
        public float speed = 1.2f, low = 0.15f;
        private Light lamp;
        private float baseIntensity, seed;

        private void Awake() { lamp = GetComponent<Light>(); baseIntensity = lamp.intensity; seed = Random.value * 100f; }

        private void Update()
        {
            float t = Time.time * speed + seed, k;
            if (mode == Mode.Pulse) k = Mathf.Lerp(low, 1f, Mathf.Pow(0.5f + 0.5f * Mathf.Sin(t * Mathf.PI * 2f), 2f));
            else k = Mathf.PerlinNoise(t * 3f, seed) > 0.35f ? Mathf.Lerp(0.7f, 1f, Mathf.PerlinNoise(t * 9f, 1f)) : low;
            lamp.intensity = baseIntensity * k;
        }
    }
}
