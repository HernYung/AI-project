using RPG.Weapons;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Effects
{
    /// <summary>폭발 여섯 갈래, 전기 줄기, 불과 남는 구역.</summary>
    public static partial class Fx
    {
        public static void Explosion(Vector3 at, float radius, Payload payload)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; float r = Mathf.Clamp(radius, 0.5f, 9f);
            bool ground = Physics.Raycast(at + Vector3.up * 0.4f, Vector3.down, out RaycastHit g, 0.6f + r * 0.5f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore); Vector3 low = ground ? g.point : at, up = ground ? g.normal : Vector3.up; float floor = ground ? g.point.y : at.y - 30f;
            Color dust = ground && Surfaces.Of(g.collider) == SurfaceKind.Dirt ? DirtDust : RockDust;
            switch (payload)
            {
                case Payload.Frag: Frag(c, at, low, up, r, floor, ground, dust); break;
                case Payload.Blast: Blast(c, at, low, up, r, floor, ground, dust); break;
                case Payload.Fire: Burst(c, at, low, up, r, floor, ground); break;
                case Payload.Gas: Vent(c, at, GasTint, 0.10f, 0.7f); break;
                case Payload.Smoke: Vent(c, at, White, 0f, 1f); break;
                default: Shock(c, at, low, up, r, ground); break;
            }
        }

        /// <summary>첫 순간: 흰 섬광, 가시, 밀려나는 공기.</summary>
        private static void Pop(FxCore c, Vector3 at, float r, Color light, float power)
        {
            c.Add(new Bit { kind = BitKind.Glow, at = at, size = r * 2.2f, grow = r * 1.2f, life = 0.10f, color = light, heat = power, cool = power * 0.4f, fadeIn = 0.01f, fadeOut = 0.9f }); c.Add(new Bit { kind = BitKind.Star, at = at, size = r * 0.8f, grow = r * 1.7f, life = 0.09f, color = light, heat = power, fadeIn = 0.01f });
            c.Add(new Bit { kind = BitKind.Shock, at = at, size = r * 0.6f, grow = r * 3.4f, life = 0.32f, color = Color.white, fadeIn = 0.01f, fadeOut = 0.7f });
        }

        /// <summary>땅을 따라 밀려 나가는 먼지 고리.</summary>
        private static void DustRing(FxCore c, Vector3 low, float r, Color dust, float n, float a)
        {
            int all = c.Some(n, low);
            for (int i = 0; i < all; i++) { Vector3 d = Flat((i + Random.value) * 6.2832f / all); c.Add(new Bit { at = low + d * (r * 0.25f) + Vector3.up * 0.15f, vel = d * (r * R(2.2f, 3.6f)) + Vector3.up * R(0.2f, 0.9f), size = r * 0.18f, grow = r * R(0.6f, 0.9f), life = R(1.2f, 2.4f), color = A(dust, a), drag = 3.6f, lift = 0.1f, from = 0.12f, to = 0.8f, spin = R(-20f, 20f), delay = 0.03f }); }
        }

        private static void Fireball(FxCore c, Vector3 at, float r, float n, float heat, float life, float delay)
        {
            for (int i = c.Some(n, at); i > 0; i--) { Vector3 d = Random.onUnitSphere; d.y = Mathf.Abs(d.y) * 0.9f; c.Add(new Bit { at = at + d * (r * 0.12f), vel = d * (r * R(0.8f, 2.2f)), size = r * 0.45f, grow = r * R(0.9f, 1.4f), life = life * R(0.7f, 1.2f), color = A(Soot, 1f), heat = heat, cool = heat * 0.8f, drag = 4f, lift = 1.2f, from = 0f, to = 0.75f, fadeIn = 0.02f, spin = R(-25f, 25f), delay = delay * Random.value }); }
        }

        /// <summary>폭발 자리: 그을음과 식어 가는 잔불.</summary>
        private static void Scar(FxCore c, Vector3 at, Vector3 n, float half, float ember, float cool = 3f) => c.Stick(Random.value < 0.5f ? Mark.Scorch : Mark.Scorch2, at, n, half * 1.5f, 70f, Color.white, 0f, ember, cool, 0f, 0.95f, deep: Mathf.Clamp(half * 0.6f, 0.1f, 0.7f));

        private static void Frag(FxCore c, Vector3 at, Vector3 low, Vector3 up, float r, float floor, bool ground, Color dust)
        {
            Pop(c, at, r * 0.45f, new Color(2.6f, 1.8f, 1.0f), 2f); c.Shine(at + up * 0.4f, r * 3f, 16f, 0.16f, new Color(1f, 0.75f, 0.45f)); Fireball(c, at, r * 0.32f, 6, 1f, 0.8f, 0.03f);
            for (int i = c.Some(70, at); i > 0; i--) { Vector3 d = Random.onUnitSphere; if (ground) d.y = Mathf.Abs(d.y) * 0.8f; c.Add(new Bit { kind = BitKind.Spark, at = at, vel = d * (r * R(3f, 9f)), size = R(0.012f, 0.028f), life = R(0.12f, 0.6f), color = Hot, heat = 3f, cool = 0.7f, lift = -9.8f, drag = 1.6f, stretch = 0.02f }); }
            for (int i = c.Some(16, at); i > 0; i--) { Vector3 d = Random.onUnitSphere; if (ground) d.y = Mathf.Abs(d.y); c.Toss(Piece.Shard, at, d * (r * R(1.2f, 3f)), R(0.03f, 0.08f), R(2f, 4f), new Color(0.22f, 0.21f, 0.20f), floor, 1f, 0.5f, 0.9f, i % 2 == 0); }
            if (ground)
            {
                DustRing(c, low, r * 0.55f, dust, 14, 0.7f); Scar(c, low, up, r * 0.34f, 0.7f);
                for (int i = c.Some(10, at); i > 0; i--) c.Add(new Bit { at = low, vel = (up * 1.6f + Ball * 0.7f) * (r * R(0.5f, 1.4f)), size = 0.3f, grow = r * R(0.25f, 0.45f), life = R(0.9f, 1.7f), color = A(dust * 0.8f, 0.9f), drag = 2.6f, lift = -2.5f, from = 0.1f, to = 0.85f, delay = 0.02f });
            }
            for (int i = c.Some(7, at); i > 0; i--) c.Add(new Bit { at = at + Ball * (r * 0.12f), vel = Vector3.up * R(0.5f, 1.6f) + Ball * 0.6f, size = r * 0.18f, grow = r * R(0.45f, 0.65f), life = R(1.8f, 3.4f), color = A(Soot * 2f, 0.75f), drag = 1.2f, lift = 0.25f, from = 0.12f, to = 0.8f, delay = R(0.08f, 0.25f), spin = R(-12f, 12f) });
        }

        private static void Blast(FxCore c, Vector3 at, Vector3 low, Vector3 up, float r, float floor, bool ground, Color dust)
        {
            Pop(c, at, r * 0.8f, new Color(2.8f, 1.9f, 1.0f), 2.6f); c.Shine(at + up * 0.8f, r * 4f, 26f, 0.5f, new Color(1f, 0.62f, 0.3f));
            Fireball(c, at, r * 0.55f, 11, 1.2f, 1.25f, 0.05f); Fireball(c, at + up * (r * 0.2f), r * 0.4f, 5, 1.1f, 1.5f, 0.22f); Sparks(at, up * 0.5f, 50, r * 2.6f, Hot); // 불덩이가 두 번 부푼다
            c.Add(new Bit { kind = BitKind.Haze, at = at + up * (r * 0.4f), vel = up * 1.2f, size = r * 0.9f, grow = r * 1.8f, life = 1.8f, color = A(Color.white, 0.8f), delay = 0.1f });
            if (ground)
            {
                c.Add(new Bit { kind = BitKind.Ring, at = low + up * 0.2f, size = r * 0.5f, grow = r * 2.6f, life = 0.16f, color = new Color(1.4f, 0.9f, 0.6f), heat = 0.5f, cool = 0.1f, fadeIn = 0.01f }); DustRing(c, low, r * 0.8f, dust, 20, 0.85f); Scar(c, low, up, r * 0.6f, 1f);
                for (int i = c.Some(14, at); i > 0; i--) c.Add(new Bit { at = low, vel = (up * 1.7f + Ball * 0.75f) * (r * R(0.7f, 1.9f)), size = r * 0.08f, grow = r * R(0.28f, 0.5f), life = R(1.1f, 2.2f), color = A(dust * 0.75f, 1f), drag = 1.9f, lift = -4.5f, from = 0.08f, to = 0.85f, delay = 0.02f }); // 흙 기둥
                for (int i = c.Some(26, at); i > 0; i--) c.Toss(Piece.Rock, low + up * 0.1f, (up * 1.1f + Ball) * (r * R(0.8f, 2f)), R(0.03f, 0.14f), R(2.5f, 5f), dust * 0.5f, floor, Random.value < 0.3f ? 0.6f : 0f, 0.1f, 0f, i % 4 == 0);
            }
            for (int i = c.Some(11, at); i > 0; i--) // 솟아오르는 검은 연기
            {
                float h = Random.value; c.Add(new Bit { at = at + up * (h * r * 0.4f) + Ball * (r * 0.2f), vel = up * (r * (0.25f + h * 0.35f)) + Ball * 0.8f, size = r * 0.3f, grow = r * (0.6f + h * 0.55f), life = R(2.6f, 4.8f), color = A(Soot * 1.6f, 0.9f), heat = 0.35f, drag = 0.9f, lift = 0.15f, from = 0.1f, to = 0.8f, delay = 0.12f + h * 0.35f, spin = R(-10f, 10f) });
            }
            Embers(c, at + up * (r * 0.3f), r * 0.5f, 26, 1.6f);
        }

        private static void Burst(FxCore c, Vector3 at, Vector3 low, Vector3 up, float r, float floor, bool ground)
        {
            Pop(c, at, r * 0.5f, new Color(2.6f, 1.3f, 0.5f), 1.6f); c.Shine(at + up * 0.5f, r * 3.5f, 15f, 1.0f, FireLight); Fireball(c, at, r * 0.5f, 9, 1.3f, 1.0f, 0.06f);
            for (int i = c.Some(14, at); i > 0; i--) c.Toss(Piece.Blob, at, (Ball + up * 0.7f) * (r * R(0.9f, 1.8f)), R(0.04f, 0.08f), R(1f, 1.8f), new Color(0.05f, 0.03f, 0.02f), floor, 1f, 0.3f, 0f, true, BitKind.Flame); // 불붙은 연료 방울
            if (!ground) return; Scar(c, low, up, r * 0.7f, 1.1f, 9f);
            for (int i = c.Some(26, at); i > 0; i--) { float q = Mathf.Sqrt(Random.value); c.Add(new Bit { kind = BitKind.Flame, at = low + Around() * (q * r), size = R(0.7f, 1.5f), grow = R(0.8f, 1.2f), life = R(0.7f, 1.4f), color = Color.white, heat = 1.15f, cool = 0.8f, delay = q * 0.35f, fadeIn = 0.15f }); } // 가운데서 바깥으로 옮겨붙는다
        }

        /// <summary>가스와 연막: 통에서 세 줄로 뿜고 부풀어 뒤엉킨다.</summary>
        private static void Vent(FxCore c, Vector3 at, Color tint, float glow, float a)
        {
            c.Add(new Bit { kind = BitKind.Glow, at = at, size = 0.7f, life = 0.08f, color = glow > 0f ? Acid : Hot }); Sparks(at, Vector3.up, 8, 4f, Hot);
            for (int j = 0; j < 3; j++)
            {
                Vector3 d = (Flat(j * 2.094f + 0.5f) + Vector3.up * 0.55f).normalized;
                for (int i = c.Some(8, at); i > 0; i--) c.Add(new Bit { at = at, vel = (d + Ball * 0.18f) * R(4f, 8f), size = 0.12f, grow = R(1.2f, 2.2f), life = R(1.4f, 2.6f), color = A(tint, a), heat = -glow, cool = -glow, drag = 3.2f, lift = 0.1f, from = 0.10f, to = 0.55f, delay = i * 0.05f, spin = R(-25f, 25f) });
            }
        }

        private static void Shock(FxCore c, Vector3 at, Vector3 low, Vector3 up, float r, bool ground)
        {
            Pop(c, at, r * 0.6f, Coil * 1.3f, 2.2f); c.Shine(at + up * 0.4f, r * 3.5f, 18f, 0.7f, ColdLight); c.Add(new Bit { kind = BitKind.Ring, at = at, size = r * 0.4f, grow = r * 2.1f, life = 0.28f, color = Coil, heat = 1.2f, cool = 0.2f, fadeIn = 0.01f });
            for (int wave = 0; wave < 4; wave++) for (int i = c.Some(6 - wave, at); i > 0; i--)
            {
                Vector3 d = Random.onUnitSphere; if (ground) d.y = Mathf.Abs(d.y) * 0.45f; Vector3 end = at + d.normalized * (r * R(0.45f, 0.95f)); if (ground && Random.value < 0.6f) end.y = low.y + 0.03f;
                float delay = wave * R(0.10f, 0.2f); Zig(c, at, end, 0.5f, 1.4f - wave * 0.25f, R(0.09f, 0.2f), delay); c.Add(new Bit { kind = BitKind.Glow, at = end, size = 0.5f, life = 0.12f, color = Coil, delay = delay, heat = 1.3f });
            }
            Sparks(at, up * 0.4f, 50, r * 1.7f, Coil);
            for (int i = c.Some(6, at); i > 0; i--) c.Add(new Bit { at = at + Ball * 0.3f, vel = Ball * 1.5f + Vector3.up * 0.6f, size = 0.3f, grow = r * 0.5f, life = R(1f, 1.8f), color = new Color(0.32f, 0.38f, 0.45f, 0.3f), drag = 2f, from = 0.12f, to = 0.85f, delay = 0.05f });
            if (!ground) return; c.Stick(Mark.Zap, low, up, r * 0.5f, 40f, Color.white, 0f, 0.8f, 1.2f, 0.05f);
            for (int i = c.Some(10, at); i > 0; i--) { Vector3 h = Ball * 0.18f; h.y = Mathf.Abs(h.y); c.Add(new Bit { kind = BitKind.Bolt, at = low + Around() * (r * R(0.1f, 0.8f)) + h, axis = h * 1.6f, size = 0.16f, life = 0.08f, color = Coil, delay = R(0.3f, 1.5f) }); } // 땅에 남아 튀는 잔전기
        }

        // ---------- 전기 ----------
        private static void Zig(FxCore c, Vector3 from, Vector3 to, float width, float power, float life, float delay) => c.Add(new Bit { kind = BitKind.Bolt, at = (from + to) * 0.5f, axis = (to - from) * 0.5f, size = width, life = life, color = Coil, heat = power, cool = power * 0.3f, delay = delay, fadeIn = 0.01f, fadeOut = 0.6f });

        /// <summary>전기 줄기: 굵은 줄 하나, 겹쳐 떠는 줄, 곁가지.</summary>
        public static void Arc(Vector3 from, Vector3 to)
        {
            FxCore c = C; if (c == null) return; Vector3 v = to - from; float length = v.magnitude; if (length < 0.05f) return; float w = Mathf.Clamp(length * 0.10f, 0.12f, 0.9f); Zig(c, from, to, w, 1.8f, 0.13f, 0f); Zig(c, from, to, w * 1.5f, 0.9f, 0.18f, 0.03f);
            for (int i = c.Some(Mathf.Clamp(length * 0.6f, 1f, 6f), to); i > 0; i--) { Vector3 p = from + v * R(0.15f, 0.9f); Zig(c, p, p + (v / length + Random.onUnitSphere * 0.9f) * (length * R(0.06f, 0.16f)), w * 0.5f, 0.8f, R(0.06f, 0.14f), R(0f, 0.06f)); }
            c.Add(new Bit { kind = BitKind.Star, at = to, size = 0.5f, life = 0.10f, color = Coil, heat = 1.4f }); Sparks(to, Vector3.up * 0.4f, 12, 5f, Coil); c.Shine(to, 6f, 6f, 0.16f, ColdLight); c.Shine(from + v * 0.3f, 5f, 3f, 0.1f, ColdLight);
        }

        // ---------- 불과 남는 구역 ----------
        /// <summary>로켓 뒤로 뿜는 바람.</summary>
        public static void Backblast(Vector3 at, Vector3 back)
        {
            FxCore c = C; if (c == null) return; c.Shine(at + back * 0.5f, 7f, 7f, 0.15f, new Color(1f, 0.6f, 0.3f)); c.Add(new Bit { kind = BitKind.Haze, at = at + back, vel = back * 3f, size = 1f, grow = 2.5f, life = 0.7f, color = Color.white });
            for (int i = c.Some(12, at); i > 0; i--) c.Add(new Bit { at = at, vel = (back + Ball * 0.25f) * R(4f, 13f), size = 0.18f, grow = R(0.9f, 1.8f), life = R(0.9f, 1.8f), color = A(RockDust, 0.7f), heat = 1.1f, drag = 3.2f, lift = 0.2f, from = 0f, to = 0.85f, fadeIn = 0.02f });
        }

        /// <summary>화염 방사기 한 번(짧은 사이로 거듭 부른다): 굵은 불줄기, 끝에서 말려 오르는 불덩이, 검은 연기, 아지랑이.</summary>
        public static void FlameJet(Vector3 at, Vector3 dir, float range)
        {
            FxCore c = C; if (c == null) return;
            for (int i = 0; i < 3; i++) c.Add(new Bit { at = at + dir * R(0.05f, 0.5f), vel = (dir + Ball * 0.07f) * (range * R(1.7f, 2.3f)), size = 0.10f, grow = R(1.1f, 1.9f), life = R(0.5f, 0.8f), color = A(Soot, 0.9f), heat = 1.5f, cool = 1.7f, drag = 1.5f, lift = 1.4f, from = 0f, to = 0.16f, fadeIn = 0.02f, fadeOut = 0.35f, spin = R(-60f, 60f) });
            c.Add(new Bit { kind = BitKind.Beam, at = at + dir * 0.35f, axis = dir * 0.35f, size = 0.09f, life = 0.05f, color = new Color(0.7f, 0.9f, 2.0f), heat = 0.8f });
            if (Random.value < 0.35f) c.Add(new Bit { at = at + dir * (range * 0.75f), vel = dir * 1.5f + Vector3.up * 1.8f, size = 0.6f, grow = 2.2f, life = 1.8f, color = A(Soot, 0.6f), heat = 0.3f, drag = 1f, from = 0.12f, to = 0.8f });
            if (Random.value < 0.25f) c.Add(new Bit { kind = BitKind.Haze, at = at + dir * (range * R(0.3f, 0.8f)) + Vector3.up * 0.4f, vel = dir * 2f + Vector3.up, size = 1f, grow = 1.8f, life = 0.6f, color = A(Color.white, 0.7f) });
            if (Random.value < 0.4f) Embers(c, at + dir * (range * 0.6f), 0.4f, 1.5f, 2f); c.Shine(at + dir * (range * 0.35f), 7f, 5f, 0.14f, FireLight);
            if (Random.value < 0.15f && Physics.Raycast(at, dir, out RaycastHit h, range, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) Scar(c, h.point, h.normal, 0.45f, 1f, 4f);
        }

        private static bool Ground(ref Vector3 p, out Vector3 n)
        {
            if (Physics.Raycast(p + Vector3.up * 1.2f, Vector3.down, out RaycastHit h, 3f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) { p = h.point; n = h.normal; return true; } n = Vector3.up; return false;
        }

        /// <summary>타오르는 땅. AreaZones가 0.05초마다 부른다. r = 지금 반경, left = 남은 시간(초).</summary>
        public static void FireZone(Vector3 at, float r, float left)
        {
            FxCore c = C; if (c == null) return; float k = Mathf.Clamp01(left / 2f), many = Mathf.Min(24f, 5f + r * r * 1.3f) * k * 0.05f;
            for (int i = c.Some(many, at); i > 0; i--)
            {
                float q = Mathf.Sqrt(Random.value); Vector3 p = at + Around() * (q * r); if (!Ground(ref p, out Vector3 n)) continue; if (Random.value < 0.10f) Scar(c, p, n, R(0.5f, 0.9f), 1.1f, 5f);
                c.Add(new Bit { kind = BitKind.Flame, at = p, size = R(0.8f, 1.6f) * (1.15f - q * 0.45f) * (0.5f + 0.5f * k), life = R(0.8f, 1.4f), color = Color.white, heat = 1.1f, cool = 0.9f, fadeIn = 0.25f });
            }
            if (Random.value < 0.16f * c.Detail(at)) c.Add(new Bit { at = at + Around() * (r * 0.5f * Random.value) + Vector3.up * 1.1f, vel = Vector3.up * R(1f, 1.8f) + Ball * 0.3f, size = 0.6f, grow = R(1.8f, 2.8f), life = R(1.8f, 3f), color = A(Soot * 1.3f, 0.6f * k), heat = 0.25f, drag = 0.4f, from = 0.12f, to = 0.8f });
            if (Random.value < 0.08f) c.Add(new Bit { kind = BitKind.Haze, at = at + Vector3.up * 1.3f, vel = Vector3.up * 0.8f, size = r, grow = r * 1.5f, life = 1.4f, color = A(Color.white, 0.6f * k) });
            Embers(c, at + Vector3.up * 0.4f, r * 0.6f, 0.7f * k, 1.3f); if (Random.value < 0.5f) c.Shine(at + Vector3.up * 0.7f, r * 2.6f, R(3f, 4.5f) * k, 0.16f, FireLight);
        }

        public static void GasZone(Vector3 at, float r, float left)
        {
            FxCore c = C; if (c == null || left < 2.5f) return;
            for (int i = c.Some(Mathf.Min(24f, 8f + r * 3f) * 0.0125f, at); i > 0; i--)
            {
                Vector2 q = Random.insideUnitCircle * r; c.Add(new Bit { at = at + new Vector3(q.x, R(0.15f, 0.9f), q.y), vel = new Vector3(q.x, 0f, q.y) * 0.05f + Ball * 0.15f, size = r * 0.35f, grow = r * 0.75f, life = R(3.2f, 4.8f), color = A(GasTint, 0.55f), heat = -0.05f, cool = -0.02f, from = 0.14f, to = 0.5f, fadeIn = 0.25f, spin = R(-9f, 9f) });
            }
            Motes(c, at + Vector3.up * 0.6f, r * 0.8f, 0.35f, Vector3.up * 0.1f, new Color(0.55f, 0.75f, 0.12f), 0.8f, 2.5f, 0.025f);
        }

        /// <summary>연막. AreaZones.Blocks가 가린다고 보는 공 안을 빈틈없이 채운다.</summary>
        public static void SmokeZone(Vector3 at, float r, float left)
        {
            FxCore c = C; if (c == null || left < 2.5f || Random.value > 0.55f * Mathf.Clamp(c.Detail(at), 0.5f, 1f)) return; Vector3 q = Ball * 0.8f; q.y = Mathf.Abs(q.y) * 0.75f;
            c.Add(new Bit { at = at + q * r, vel = q * 0.12f + Vector3.up * 0.06f, size = r * 0.8f, grow = r * 1.15f, life = R(3f, 4.2f), color = A(White, 1f), from = 0.13f, to = 0.36f, fadeIn = 0.14f, fadeOut = 0.35f, spin = R(-7f, 7f) });
        }

        /// <summary>불붙은 몸. 0.06초마다 부른다.</summary>
        public static void BodyFire(Bounds b)
        {
            FxCore c = C; if (c == null) return; float size = Mathf.Clamp(b.size.magnitude * 0.35f, 0.3f, 1.6f);
            for (int i = c.Some(1.3f, b.center); i > 0; i--) c.Add(new Bit { kind = BitKind.Flame, at = b.center + Vector3.Scale(Ball, b.extents) - Vector3.up * (size * 0.3f), vel = Vector3.up * 0.7f, size = size * R(0.7f, 1.2f), life = R(0.35f, 0.65f), color = Color.white, heat = 1.05f, fadeIn = 0.2f });
            if (Random.value < 0.15f) c.Add(new Bit { at = b.center + Vector3.up * b.extents.y, vel = Vector3.up * 1.4f, size = size * 0.5f, grow = size * 1.7f, life = 1.5f, color = A(Soot * 1.3f, 0.5f), heat = 0.25f, from = 0.12f, to = 0.85f });
            Embers(c, b.center, size * 0.4f, 0.35f, 1.4f); if (Random.value < 0.4f) c.Shine(b.center, 4f, R(1.8f, 3f), 0.14f, FireLight);
        }

        /// <summary>감전된 몸: 살갗을 타는 전기.</summary>
        public static void BodyShock(Bounds b)
        {
            FxCore c = C; if (c == null) return; for (int i = c.Some(1f, b.center); i > 0; i--) { Vector3 p = b.center + Vector3.Scale(Random.onUnitSphere, b.extents) * 0.85f, q = b.center + Vector3.Scale(Random.onUnitSphere, b.extents) * 0.85f; Zig(c, p, Vector3.Lerp(p, q, 0.5f), 0.2f, 1f, R(0.05f, 0.12f), 0f); }
            if (Random.value < 0.2f) c.Shine(b.center, 3f, 1.6f, 0.08f, ColdLight);
        }

        /// <summary>중독된 몸: 새는 김과 떨어지는 방울.</summary>
        public static void BodyPoison(Bounds b)
        {
            FxCore c = C; if (c == null) return; Vector3 p = b.center + Vector3.Scale(Ball, b.extents); if (Random.value < 0.3f) c.Add(new Bit { at = p, vel = Vector3.up * 0.35f, size = 0.12f, grow = 0.5f, life = 1.1f, color = A(GasTint, 0.45f), heat = -0.06f, from = 0.14f, to = 0.8f });
            if (Random.value < 0.15f) c.Add(new Bit { kind = BitKind.Liquid, at = p, size = 0.05f, grow = 0.09f, life = 0.4f, color = A(Acid * 0.5f, 0.9f), lift = -8f });
        }
    }
}
