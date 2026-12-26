using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Effects
{
    /// <summary>추락 잔해에서 꺼지지 않고 타는 불. WreckFire가 0.05초마다 부른다.</summary>
    public static partial class Fx
    {
        /// <summary>r = 불이 난 자리의 반지름(m), k = 지금 세기(0~1.3), wind = 바람(m/초).</summary>
        public static void WreckBurn(Vector3 at, float r, float k, Vector3 wind)
        {
            FxCore c = C; if (c == null) return; float many = (9f + r * 11f) * k * 0.05f;
            for (int i = c.Some(many, at); i > 0; i--) // 가운데는 크고 느린 불, 가장자리는 낮고 빠른 혀
            {
                float q = Mathf.Sqrt(Random.value); bool core = q < 0.45f; Vector3 p = at + Around() * (q * r * 0.75f); if (!Ground(ref p, out _)) p.y = at.y;
                float size = (core ? R(1.7f, 2.5f) : R(0.8f, 1.5f)) * Mathf.Lerp(0.75f, 1.35f, Mathf.Clamp01(r - 0.4f)) * (0.7f + 0.3f * k);
                c.Add(new Bit { kind = BitKind.Flame, at = p - Vector3.up * (size * 0.06f), vel = wind * 0.25f + Vector3.up * R(0.05f, 0.35f), size = size * 0.85f, grow = size, axis = (Vector3.up + wind * 0.10f + Ball * 0.12f) * (core ? 1.25f : 1f), life = core ? R(0.8f, 1.5f) : R(0.45f, 0.9f), color = core ? new Color(0.50f, 0.66f, 0.25f) : new Color(0.50f, 0.52f, 0.20f), heat = core ? 1.05f : 0.9f, cool = 0.55f, fadeIn = 0.22f, fadeOut = 0.5f });
            }
            if (Random.value < 0.5f) c.Add(new Bit { kind = BitKind.Glow, at = at + Around() * (r * 0.3f * Random.value) + Vector3.up * R(0.3f, 0.8f), vel = Vector3.up * 0.8f, size = r * R(1.1f, 1.7f), life = 0.5f, color = new Color(1f, 0.42f, 0.10f), heat = 0.22f * k, cool = 0.05f, fadeIn = 0.3f, fadeOut = 0.5f }); // 불꽃 사이를 채우는 속불: 혀가 낱장으로 보이지 않게
            if (Random.value < 0.34f * c.Detail(at)) // 검은 기름 연기. 불 바로 위만 속이 조금 붉다
                c.Add(new Bit { at = at + Around() * (r * 0.35f * Random.value) + Vector3.up * R(0.9f, 1.4f) * (0.7f + r * 0.4f), vel = Vector3.up * R(1.5f, 2.4f) + wind * 0.8f + Ball * 0.25f, size = 0.55f + r * 0.35f, grow = R(1.9f, 3.0f) * (0.7f + r * 0.5f), life = R(3.0f, 5.0f), color = A(Soot * 0.22f, 0.74f), heat = 0.05f, cool = -0.04f, drag = 0.22f, lift = 0.10f, from = 0.08f, to = 0.82f, fadeIn = 0.08f, fadeOut = 0.55f, spin = R(-16f, 16f) });
            if (Random.value < 0.10f) c.Add(new Bit { kind = BitKind.Haze, at = at + Vector3.up * (1.2f + r), vel = Vector3.up * 1.1f + wind * 0.4f, size = r * 1.2f, grow = r * 2f, life = 1.3f, color = A(Color.white, 0.55f) });
            Embers(c, at + Vector3.up * 0.5f, r * 0.5f, 0.55f * k, 1.6f);
        }

        /// <summary>불 밑의 탄 자국과 숯. 자국은 시간이 지나면 사라지므로 WreckFire가 다시 찍는다.</summary>
        public static void WreckScar(Vector3 at, float r)
        {
            FxCore c = C; if (c == null) return;
            for (int i = 0; i < 4; i++) { Vector3 p = at + (i == 0 ? Vector3.zero : Around() * (r * R(0.45f, 0.9f))); if (Ground(ref p, out Vector3 n)) Scar(c, p, n, (i == 0 ? 0.95f : 0.55f) * (0.6f + r * 0.6f), i == 0 ? 0.9f : 0.6f, 60f); }
        }
    }
}
