using System.Collections.Generic;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>
    /// 오프닝과 교신의 소리 자리. Resources/Story/Audio에 같은 이름의 소리가 있으면 그것을, 없으면 계산으로 만든 임시 소리를 쓴다.
    /// 이름: rumble(되풀이), alarm(되풀이), impact, ring, static(되풀이)
    /// </summary>
    public static class StorySounds
    {
        private const int Rate = 22050;
        private static readonly Dictionary<string, AudioClip> made = new Dictionary<string, AudioClip>();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => made.Clear();

        public static AudioClip Clip(string name)
        {
            if (made.TryGetValue(name, out AudioClip c) && c != null) return c;
            c = Resources.Load<AudioClip>("Story/Audio/" + name); if (c == null) c = Make(name); return made[name] = c;
        }

        private static AudioClip Make(string name)
        {
            float seconds = name switch { "rumble" => 4f, "alarm" => 1.6f, "impact" => 1.8f, "ring" => 5f, _ => 3f }; int n = (int)(seconds * Rate); var d = new float[n]; uint r = 2463534242u; float a = 0f, b = 0f; const float P = Mathf.PI * 2f;
            float White() { r ^= r << 13; r ^= r >> 17; r ^= r << 5; return (r & 0xFFFF) / 32768f - 1f; }
            for (int i = 0; i < n; i++)
            {
                float t = (float)i / Rate, w = White();
                switch (name)
                {
                    case "rumble": a += (w - a) * 0.02f; b += (a - b) * 0.05f; d[i] = b * 9f + a * 1.2f; break;
                    case "alarm": { float beat = t < 0.8f ? 620f : 466f, u = t < 0.8f ? t : t - 0.8f, env = Mathf.Clamp01(u * 60f) * Mathf.Clamp01((0.62f - u) * 30f); d[i] = (Mathf.Sin(P * beat * t) + 0.35f * Mathf.Sin(P * beat * 2f * t) + 0.2f * Mathf.Sin(P * beat * 3f * t)) * 0.4f * env; break; }
                    case "impact": a += (w - a) * Mathf.Lerp(0.25f, 0.02f, Mathf.Clamp01(t * 3f)); d[i] = (a * 2.4f + Mathf.Sin(P * (58f - 14f * t) * t) * 0.8f) * Mathf.Exp(-3.2f * t) * Mathf.Clamp01(t * 400f); break;
                    case "ring": d[i] = Mathf.Sin(P * 3950f * t) * 0.12f * Mathf.Clamp01(t * 4f) * Mathf.Clamp01((5f - t) / 4f); break;
                    default: a += (w - a) * 0.35f; b = b * 0.9997f + (White() > 0.9985f ? 0.4f : 0f); d[i] = a * (0.35f + 0.25f * Mathf.Sin(P * t / 1.5f)) + w * b * 0.5f; break;
                }
            }
            if (name == "rumble" || name == "static") { int f = Rate / 4; for (int i = 0; i < f; i++) d[i] = Mathf.Lerp(d[n - f + i], d[i], (float)i / f); System.Array.Resize(ref d, n - f); } // 이음매를 겹쳐 잇는다
            for (int i = 0; i < d.Length; i++) d[i] = Mathf.Clamp(d[i], -1f, 1f);
            var c = AudioClip.Create(name, d.Length, 1, Rate, false); c.SetData(d, 0); return c;
        }
    }
}
