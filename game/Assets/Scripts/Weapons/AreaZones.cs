using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>터진 자리에 남는 구역: 불바다, 독가스, 연막. 연막은 시선을 가린다(Blocks).</summary>
    public class AreaZones : MonoBehaviour
    {
        public static AreaZones I { get; private set; }

        private struct Zone { public Vector3 at; public GrenadeData data; public float born, until, nextTick, nextFx; public GameObject source; }
        private const float TickSeconds = 0.25f, GrowSeconds = 1.6f, FadeSeconds = 2.5f;
        private readonly List<Zone> zones = new List<Zone>(16);

        private void Awake() => I = this;
        public int Count => zones.Count;

        public void Add(GrenadeData data, Vector3 at, GameObject source)
        {
            if (Physics.Raycast(at + Vector3.up * 0.3f, Vector3.down, out RaycastHit hit, 4f, ~0, QueryTriggerInteraction.Ignore) && data.payload == Payload.Fire) at = hit.point; // 불은 바닥에 깔린다
            zones.Add(new Zone { at = at, data = data, born = Time.time, until = Time.time + data.zoneSeconds, source = source });
        }

        private static float RadiusOf(in Zone z) => z.data.zoneRadius * Mathf.Clamp01(0.25f + 0.75f * (Time.time - z.born) / GrowSeconds);

        private void Update()
        {
            float now = Time.time;
            for (int i = zones.Count - 1; i >= 0; i--)
            {
                Zone z = zones[i]; if (now >= z.until) { zones.RemoveAt(i); continue; }
                float r = RadiusOf(z);
                if (now >= z.nextTick && z.data.payload != Payload.Smoke)
                {
                    z.nextTick = now + TickSeconds; var list = Area.Gather(z.at + Vector3.up * 0.4f, r); DamageType type = z.data.payload == Payload.Fire ? DamageType.Fire : DamageType.Poison;
                    for (int k = 0; k < list.Count; k++)
                    {
                        if (list[k].covered) continue;
                        list[k].target.TakeDamage(new DamageInfo { amount = z.data.zonePerSecond * TickSeconds, type = type, point = list[k].point, direction = Vector3.up, source = z.source });
                        StatusEffects.Apply(list[k].body, z.data.status, z.data.statusSeconds, z.data.statusPerSecond, z.source);
                    }
                }
                if (now >= z.nextFx && WeaponFx.I != null) { z.nextFx = now + 0.05f; if (z.until - now > FadeSeconds || z.data.payload == Payload.Fire) Draw(z, r); }
                zones[i] = z;
            }
        }

        private static void Draw(in Zone z, float r)
        {
            WeaponFx fx = WeaponFx.I; Vector2 c = Random.insideUnitCircle * r; Vector3 low = z.at + new Vector3(c.x, 0.1f, c.y);
            switch (z.data.payload)
            {
                case Payload.Fire:
                    for (int i = 0; i < 3; i++) { c = Random.insideUnitCircle * r; fx.Flame(z.at + new Vector3(c.x, 0.1f, c.y), Vector3.up * Random.Range(0.8f, 2f), Random.Range(0.5f, 1f), Random.Range(0.4f, 0.8f)); }
                    if (Random.value < 0.25f) fx.Puff(low + Vector3.up, Vector3.up * 1.5f, 1.2f, 2f, WeaponFx.Soot);
                    fx.Glow(z.at + Vector3.up * 0.6f, r * 2.5f, 3f, 0.08f, WeaponFx.Fire); break;
                case Payload.Gas: fx.Puff(low + Vector3.up * Random.value, (low - z.at) * 0.15f + Vector3.up * 0.15f, r * 0.5f, FadeSeconds, WeaponFx.Gas); break;
                case Payload.Smoke:
                    for (int i = 0; i < 2; i++) { Vector3 p = Random.insideUnitSphere * r; p.y = Mathf.Abs(p.y) * 0.8f; fx.Puff(z.at + p, p * 0.08f + Vector3.up * 0.1f, r * 0.75f, FadeSeconds + 0.5f, WeaponFx.Screen); } break;
            }
        }

        /// <summary>두 점 사이를 연막이 가리는가. 연기 속을 지나는 길이로 잰다. 적의 눈이 이것을 묻는다.</summary>
        public bool Blocks(Vector3 a, Vector3 b)
        {
            float inside = 0f, length = Vector3.Distance(a, b); if (length < 0.01f) return false; Vector3 d = (b - a) / length;
            for (int i = 0; i < zones.Count; i++)
            {
                if (zones[i].data.payload != Payload.Smoke) continue;
                Vector3 m = a - zones[i].at; float r = RadiusOf(zones[i]), k = Vector3.Dot(m, d), q = k * k - (m.sqrMagnitude - r * r); if (q <= 0f) continue;
                q = Mathf.Sqrt(q); inside += Mathf.Max(0f, Mathf.Min(length, -k + q) - Mathf.Max(0f, -k - q));
            }
            return inside > 1.5f;
        }

        /// <summary>이 점이 연막에 얼마나 잠겼나(0~1). 화면을 뿌옇게 할 때 쓴다.</summary>
        public float Density(Vector3 p)
        {
            float d = 0f;
            for (int i = 0; i < zones.Count; i++) if (zones[i].data.payload == Payload.Smoke) d = Mathf.Max(d, Mathf.Clamp01((1f - Vector3.Distance(p, zones[i].at) / RadiusOf(zones[i])) * 2.5f) * Mathf.Clamp01((zones[i].until - Time.time) / FadeSeconds));
            return d;
        }
    }
}
