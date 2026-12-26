using RPG.Weapons;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Effects
{
    /// <summary>
    /// 효과 차림표. 어디서나 Fx.이름(자리…)으로 부른다. 그리는 일은 FxCore가 한다. 색은 선형 값이고 1을 넘으면 번진다(블룸).
    /// 여러 단계는 delay로 미리 넣어 둔다. 은행이 없으면 아무 일도 하지 않는다. 총과 탄착은 여기, 폭발과 구역은 FxBlasts, 생물·기계는 FxWorld에 있다.
    /// </summary>
    public static partial class Fx
    {
        /// <summary>가우스 청백색, 달군 노랑, 생체 청록, 생체 보라, 산성, 피.</summary>
        public static readonly Color Coil = new Color(0.42f, 0.95f, 2.0f), Hot = new Color(2.2f, 1.0f, 0.32f), Bio = new Color(0.15f, 1.5f, 1.25f), Violet = new Color(0.85f, 0.35f, 2.1f), Acid = new Color(0.50f, 0.72f, 0.06f), Blood = new Color(0.20f, 0.008f, 0.012f);
        private static readonly Color DirtDust = new Color(0.27f, 0.215f, 0.155f), RockDust = new Color(0.42f, 0.39f, 0.35f), Soot = new Color(0.055f, 0.05f, 0.046f), White = new Color(0.62f, 0.63f, 0.64f), GasTint = new Color(0.26f, 0.33f, 0.05f), ColdLight = new Color(0.5f, 0.78f, 1f), FireLight = new Color(1f, 0.5f, 0.18f);

        private static FxCore C => FxCore.I;
        private static Vector3 Ball => Random.insideUnitSphere;
        private static float R(float a, float b) => Random.Range(a, b);
        private static Color A(Color c, float a) { c.a = a; return c; }
        private static Vector3 Flat(float a) => new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
        private static Vector3 Around() => Flat(R(0f, 6.2832f));

        // ---------- 기본 조각(WeaponFx의 공개 함수가 부른다) ----------
        public static void Flash(Vector3 at, float size, float life, Color color, float power = 1f)
        {
            FxCore c = C; if (c != null) c.Add(new Bit { kind = BitKind.Glow, at = at, size = size * 1.6f, life = life, color = color, heat = power, cool = power, fadeOut = 0.8f, fadeIn = 0.01f });
        }

        public static void Flame(Vector3 at, Vector3 vel, float size, float life)
        {
            FxCore c = C; if (c != null) c.Add(new Bit { kind = BitKind.Flame, at = at - Vector3.up * (size * 0.3f), vel = vel, axis = vel.sqrMagnitude > 9f ? vel.normalized : Vector3.zero, size = size * 1.5f, life = life, color = Color.white, drag = 2f, fadeIn = 0.15f });
        }

        public static void Puff(Vector3 at, Vector3 vel, float size, float life, Color color)
        {
            FxCore c = C; if (c == null || c.Some(1f, at) == 0) return;
            c.Add(new Bit { at = at, vel = vel, size = size * 1.1f, grow = size * 2.6f, life = life * 1.3f, color = color, drag = 1.6f, from = 0.10f, to = 0.85f, spin = R(-14f, 14f) });
        }

        public static void Sparks(Vector3 at, Vector3 around, int count, float speed, Color color)
        {
            FxCore c = C; if (c == null) return;
            for (int i = c.Some(count, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = at, vel = (around + Ball * 0.9f) * (speed * R(0.3f, 1.2f)), size = R(0.006f, 0.016f), life = R(0.15f, 0.55f), color = color, lift = -9f, drag = 1.2f, heat = 2.2f, cool = 0.7f });
        }

        public static void Shine(Vector3 at, float range, float power, float life, Color color) { FxCore c = C; if (c != null) c.Shine(at, range, power, life, color); }

        /// <summary>스스로 빛나며 떠다니는 알갱이.</summary>
        private static void Motes(FxCore c, Vector3 at, float r, float n, Vector3 vel, Color color, float glow, float life, float size = 0.02f)
        {
            for (int i = c.Some(n, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Speck, at = at + Ball * r, vel = vel + Ball * 0.5f, size = size * R(0.5f, 1.4f), life = life * R(0.5f, 1.2f), color = color, heat = -glow, cool = -glow * 0.3f, drag = 0.8f, lift = 0.05f, spin = R(-90f, 90f) });
        }

        private static void Embers(FxCore c, Vector3 at, float r, float n, float rise)
        {
            for (int i = c.Some(n, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Glow, at = at + Ball * r, vel = Vector3.up * (rise * R(0.4f, 1.3f)) + Ball * 0.9f, size = R(0.02f, 0.05f), life = R(0.8f, 2.4f), color = Hot, heat = 2.5f, cool = 0.4f, drag = 0.7f, lift = 0.5f });
        }

        // ---------- 총 ----------
        /// <summary>총구. 가우스는 청백색 전기, 화약(유탄·로켓)은 누런 불과 연기. k = 총소리 크기에 따른 배율.</summary>
        public static void Muzzle(Vector3 at, Vector3 f, float k, bool powder)
        {
            FxCore c = C; if (c == null) return; Color tint = powder ? Hot : Coil;
            c.Add(new Bit { kind = BitKind.Star, at = at + f * 0.03f, vel = f * 0.6f, size = 0.30f * k, grow = 0.46f * k, life = 0.055f, color = tint, heat = 1.5f, cool = 0.8f, fadeIn = 0.01f, fadeOut = 0.9f });
            c.Add(new Bit { kind = BitKind.Beam, at = at + f * (0.16f * k), axis = f * (0.20f * k), size = 0.10f * k, life = 0.045f, color = tint, heat = 1.6f, cool = 0.4f, fadeIn = 0.01f });
            if (powder)
                for (int i = 0; i < 5; i++) c.Add(new Bit { at = at + f * 0.05f, vel = (f + Ball * 0.25f) * R(1.5f, 5f), size = 0.12f, grow = R(0.5f, 0.9f), life = R(0.5f, 1.1f), color = A(White, 0.5f), heat = 0.5f, drag = 4f, lift = 0.3f, from = 0.05f, to = 0.9f });
            else
            {   // 레일이 풀리며 튀는 실 전기와 이온 김
                for (int i = 0; i < 2; i++) { Vector3 d = (f * 0.7f + Random.onUnitSphere).normalized * (R(0.05f, 0.11f) * k); c.Add(new Bit { kind = BitKind.Bolt, at = at + d, axis = d, size = 0.05f * k, life = R(0.05f, 0.10f), color = tint, heat = 1.2f, fadeIn = 0.01f, delay = i * 0.02f }); }
                c.Add(new Bit { at = at + f * 0.04f, vel = f * 0.9f + Vector3.up * 0.15f, size = 0.05f * k, grow = 0.26f * k, life = 0.45f, color = new Color(0.45f, 0.55f, 0.65f, 0.16f), drag = 3f, from = 0.1f, to = 0.9f });
            }
            c.Add(new Bit { kind = BitKind.Lens, at = at + f * 0.12f, size = 0.22f * k, grow = 0.42f * k, life = 0.09f, color = A(Color.white, 0.6f), fadeIn = 0.01f });
            Sparks(at, f, Mathf.RoundToInt(5 * k), 9f, tint); if (powder) c.Shine(at + f * 0.15f, 6f * k, 5f * k, 0.07f, new Color(1f, 0.7f, 0.4f)); else c.Shine(at + f * 0.7f, 3.2f * k, 1.1f * k, 0.06f, Color.Lerp(ColdLight, Color.white, 0.5f)); // 헬멧 안감과 팔이 파랗게 물들지 않게 총구에서 떨어뜨려 약하게
        }

        /// <summary>탄이 지난 길: 가는 빛줄기와 밀려난 공기. rail = 충전 무기(굵고 오래 남고 나선으로 전기가 돈다).</summary>
        public static void Tracer(Vector3 from, Vector3 to, bool rail, bool quiet, bool powder = false)
        {
            FxCore c = C; Vector3 half = (to - from) * 0.5f; float length = half.magnitude * 2f; if (c == null || length < 0.2f) return; Vector3 mid = from + half; Color tint = powder ? Hot : Coil;
            c.Add(new Bit { kind = BitKind.Beam, at = mid, axis = half, size = rail ? 0.13f : 0.035f, grow = rail ? 0.03f : 0.012f, life = rail ? 0.35f : 0.07f, color = tint, heat = quiet ? 0.25f : rail ? 2.4f : 1.3f, cool = 0.1f, fadeIn = 0.01f });
            if (!quiet && c.Detail(from) > 0.3f) c.Add(new Bit { kind = BitKind.Trail, at = mid, axis = half, size = rail ? 0.34f : 0.12f, grow = rail ? 0.9f : 0.22f, life = rail ? 0.8f : 0.28f, color = A(Color.white, rail ? 1f : 0.55f), fadeIn = 0.02f });
            if (!rail) return;
            Vector3 dir = half / (length * 0.5f), side = Vector3.Cross(dir, Mathf.Abs(dir.y) > 0.9f ? Vector3.right : Vector3.up).normalized, up = Vector3.Cross(side, dir); int n = Mathf.Min(16, (int)(length / 1.2f));
            for (int i = 0; i < n; i++)
            {
                float a = i * 1.9f; Vector3 p = from + dir * ((i + 0.5f) * length / n), q = (side * Mathf.Cos(a) + up * Mathf.Sin(a)) * 0.05f;
                c.Add(new Bit { kind = BitKind.Bolt, at = p + q, axis = dir * (length / n * 0.55f), vel = q * 3f, size = 0.12f, life = R(0.12f, 0.4f), color = tint, heat = 0.9f, cool = 0.3f, delay = i * 0.006f });
            }
        }

        /// <summary>충전 중 총구로 모여드는 빛. 매 프레임 부른다.</summary>
        public static void Charging(Vector3 at, float amount)
        {
            FxCore c = C; if (c == null) return; c.Add(new Bit { kind = BitKind.Gather, at = at, size = 0.10f + 0.20f * amount, color = A(Coil, 1f), heat = 0.4f + amount * 1.3f });
            if (Random.value < amount * 0.5f) { Vector3 d = Random.onUnitSphere * R(0.03f, 0.08f); c.Add(new Bit { kind = BitKind.Bolt, at = at + d, axis = d, size = 0.05f, life = 0.06f, color = Coil }); }
            if (amount > 0.6f) c.Add(new Bit { kind = BitKind.Lens, at = at, size = 0.16f * amount, color = A(Color.white, 0.5f) });
        }

        // ---------- 탄착 ----------
        /// <summary>재질에 따른 탄착. on = 맞은 콜라이더(움직이면 자국이 따라간다). k = 세기(0.5~2).</summary>
        public static void Impact(Vector3 at, Vector3 n, SurfaceKind kind, float k, Collider on = null)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; float floor = c.Detail(at) > 0.5f ? FxCore.Floor(at + n * 0.1f) : at.y - 30f; Transform move = on != null && on.attachedRigidbody != null ? on.transform : null; at += n * 0.01f;
            switch (kind)
            {
                case SurfaceKind.Dirt: // 곧게 솟는 흙 기둥, 흩어지는 덩이, 깔리는 먼지
                    for (int i = c.Some(5, at); i > 0; i--) c.Add(new Bit { at = at, vel = (n * 1.5f + Ball * 0.30f) * (R(1.2f, 3.4f) * k), size = 0.09f * k, grow = R(0.35f, 0.65f) * k, life = R(0.5f, 1.0f), color = A(DirtDust, 0.95f), drag = 3.2f, lift = -1.6f, from = 0.08f, to = 0.8f, spin = R(-30f, 30f) });
                    c.Add(new Bit { at = at + n * 0.05f, vel = n * 0.25f + Ball * 0.2f, size = 0.25f * k, grow = 0.9f * k, life = 1.7f, color = A(DirtDust, 0.35f), drag = 1.5f, from = 0.2f, to = 0.8f, delay = 0.05f });
                    for (int i = c.Some(6 * k, at); i > 0; i--) c.Toss(Piece.Rock, at, (n * 1.3f + Ball * 0.7f) * (R(1.5f, 4f) * k), R(0.012f, 0.035f), R(1f, 2.2f), DirtDust * 0.5f, floor);
                    c.Stick(Mark.Dirt, at, n, 0.13f * k, 45f, Color.white, on: move); break;
                case SurfaceKind.Rock: // 깨진 조각과 흰 가루, 마른 불똥
                    c.Add(new Bit { kind = BitKind.Glow, at = at, size = 0.22f * k, life = 0.05f, color = Hot, heat = 1.4f }); Sparks(at, n, Mathf.RoundToInt(4 * k), 6f, Hot);
                    for (int i = c.Some(4, at); i > 0; i--) c.Add(new Bit { at = at, vel = (n + Ball * 0.55f) * (R(0.8f, 3f) * k), size = 0.07f * k, grow = R(0.3f, 0.6f) * k, life = R(0.5f, 1.1f), color = A(RockDust, 0.8f), drag = 3.5f, lift = -0.4f, from = 0.08f, to = 0.85f });
                    for (int i = c.Some(9 * k, at); i > 0; i--) c.Toss(Piece.Rock, at, (n + Ball * 0.8f) * (R(2f, 6f) * k), R(0.012f, 0.045f), R(1.5f, 3f), RockDust * R(0.5f, 0.9f), floor);
                    c.Stick(Mark.Rock, at, n, 0.14f * k, 60f, Color.white, on: move); break;
                case SurfaceKind.Metal: // 쏟아지는 쇠 불꽃, 달아오른 구멍
                    c.Add(new Bit { kind = BitKind.Star, at = at + n * 0.02f, size = 0.26f * k, life = 0.06f, color = new Color(2f, 1.4f, 0.8f), heat = 1.4f }); c.Shine(at + n * 0.1f, 2.5f, 1.6f * k, 0.08f, new Color(1f, 0.75f, 0.45f));
                    for (int i = c.Some(20 * k, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = at, vel = (n * 0.9f + Ball) * (R(1.5f, 9f) * k), size = R(0.006f, 0.014f), life = R(0.2f, 0.85f), color = Hot, lift = -9.8f, drag = 0.9f, heat = 2.8f, cool = 0.8f, stretch = 0.014f });
                    for (int i = c.Some(2, at); i > 0; i--) c.Toss(Piece.Shard, at, (n + Ball * 0.6f) * R(2f, 5f), R(0.02f, 0.04f), 2f, new Color(0.35f, 0.34f, 0.33f), floor, 0.9f, 0.6f, 0.9f);
                    c.Add(new Bit { at = at, vel = n * 0.4f + Vector3.up * 0.3f, size = 0.04f, grow = 0.3f * k, life = 0.9f, color = A(Soot * 3f, 0.4f), drag = 2f, from = 0.1f, to = 0.9f }); c.Stick(Mark.Metal, at, n, 0.10f * k, 60f, Color.white, 0f, 0.9f, 0.7f, 0f, on: move); break;
                case SurfaceKind.Wood:
                    for (int i = c.Some(8 * k, at); i > 0; i--) c.Toss(Piece.Shard, at, (n + Ball * 0.8f) * R(1.5f, 4.5f), R(0.02f, 0.06f), R(1.5f, 3f), new Color(0.30f, 0.20f, 0.11f), floor);
                    c.Add(new Bit { at = at, vel = n, size = 0.08f, grow = 0.45f * k, life = 0.8f, color = new Color(0.34f, 0.26f, 0.17f, 0.6f), drag = 3f, from = 0.1f, to = 0.9f }); c.Stick(Mark.Rock, at, n, 0.10f * k, 60f, new Color(0.75f, 0.52f, 0.32f), on: move); break;
                default: Wound(at, n, kind == SurfaceKind.Shell, k, kind == SurfaceKind.Shell ? new Color(0.17f, 0.012f, 0.035f) : Blood); break;
            }
        }

        /// <summary>날이 스치고 지나간 자리: 짧은 불티 몇 개와 긁힌 선. 무른 것은 작은 부스러기.</summary>
        public static void Scratch(Vector3 at, Vector3 n, Vector3 along, SurfaceKind kind, Collider on = null)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; along = Vector3.ProjectOnPlane(along, n).normalized; Transform move = on != null && on.attachedRigidbody != null ? on.transform : null;
            if (kind == SurfaceKind.Metal || kind == SurfaceKind.Rock) for (int i = c.Some(kind == SurfaceKind.Metal ? 7 : 3, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = at + along * R(-0.08f, 0.08f), vel = (along * 1.2f + n * 0.5f + Ball * 0.35f) * R(0.8f, 2.6f), size = R(0.003f, 0.006f), life = R(0.07f, 0.24f), color = Hot, lift = -9.8f, drag = 1.2f, heat = 2f, cool = 0.8f, stretch = 0.012f });
            else Impact(at, n, kind, 0.35f, on);
            c.Stick(Mark.Cut, at + n * 0.01f, n, 0.09f, 60f, Color.white, 0f, 0f, 0.5f, 0.03f, 0.8f, along, 0.012f, 0f, move);
        }

        /// <summary>둔기와 날이 세게 부딪쳤다. 쇠에는 총알 구멍이 아니라 짧게 튀는 불티와 눌린 자국이 남는다. 나머지는 Impact와 같다.</summary>
        public static void Blow(Vector3 at, Vector3 n, Vector3 along, SurfaceKind kind, float k, Collider on = null, float light = 1f, bool cold = false)
        {
            if (kind != SurfaceKind.Metal) { Impact(at, n, kind, k, on); return; }
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; along = Vector3.ProjectOnPlane(along, n).normalized; Transform move = on != null && on.attachedRigidbody != null ? on.transform : null; at += n * 0.01f;
            if (cold) Crackle(at, n, k); else if (light > 0.3f) { c.Add(new Bit { kind = BitKind.Star, at = at + n * 0.02f, size = 0.14f * k, life = 0.05f, color = new Color(2f, 1.4f, 0.8f), heat = 1.2f }); c.Shine(at + n * 0.08f, 0.3f, 0.5f * k * light, 0.06f, new Color(1f, 0.75f, 0.45f)); }
            if (!cold) for (int i = c.Some(12 * k * Mathf.Lerp(0.3f, 1f, light), at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = at, vel = (n * 0.7f + along * 0.5f + Ball * 0.8f) * (R(1f, 4.5f) * k), size = R(0.004f, 0.009f), life = R(0.1f, 0.4f), color = Hot, lift = -9.8f, drag = 1f, heat = 2.4f, cool = 0.8f, stretch = 0.012f });
            c.Stick(Mark.Cut, at, n, 0.05f * k + 0.02f, 60f, Color.white, 0f, 0f, 0.5f, 0.03f, 0.7f, along, 0.022f * k + 0.006f, 0f, move);
        }

        /// <summary>전기가 닿아 튀는 작은 청백색 불티. 빛은 30cm까지만 닿는다.</summary>
        public static void Crackle(Vector3 at, Vector3 n, float k)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; var pale = new Color(1.1f, 1.6f, 2.4f);
            c.Add(new Bit { kind = BitKind.Star, at = at + n * 0.02f, size = 0.12f * k, life = 0.05f, color = pale, heat = 1.2f }); c.Shine(at + n * 0.08f, 0.3f, 0.5f * k, 0.06f, new Color(0.72f, 0.88f, 1f));
            for (int i = c.Some(10 * k, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = at, vel = (n * 0.7f + Ball) * (R(1f, 4f) * k), size = R(0.003f, 0.007f), life = R(0.06f, 0.25f), color = pale, lift = -5f, drag = 1.5f, heat = 1.8f, cool = 0.6f, stretch = 0.012f });
        }

        /// <summary>생물이 맞았다: 어두운 핏빛의 짧은 물보라와 잔방울(0.2초 안에 사라진다), 갑각이면 껍질 조각. 바닥과 뒤쪽 벽에 핏자국.</summary>
        public static void Wound(Vector3 at, Vector3 n, bool shell, float k, Color blood)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; float floor = FxCore.Floor(at);
            // 물방울 그림(Liquid)은 등불에 하얗게 번들거려 털뭉치처럼 보인다. 번들거리지 않는 알갱이로 뿌린다
            Color dark = blood * 0.55f; for (int i = c.Some(2, at); i > 0; i--) c.Add(new Bit { at = at, vel = (n + Ball * 0.3f) * R(0.4f, 1.2f), size = 0.03f * k, grow = R(0.09f, 0.15f) * k, life = R(0.10f, 0.18f), color = A(dark, 0.6f), drag = 5f, lift = -2f, from = 0.1f, to = 0.7f });
            for (int i = c.Some(12 * k, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Speck, at = at + Ball * (0.015f * k), vel = (n * 1.1f + Ball * 0.5f) * R(0.4f, 1.8f), size = R(0.005f, 0.014f) * k, life = R(0.09f, 0.19f), color = A(dark, 0.95f), drag = 1.5f, lift = -8f, fadeIn = 0.01f, fadeOut = 0.4f });
            if (shell) { for (int i = c.Some(6 * k, at); i > 0; i--) c.Toss(Piece.Plate, at, (n + Ball * 0.8f + Vector3.up * 0.3f) * R(1.5f, 5f), R(0.02f, 0.07f), R(2f, 4f), new Color(0.13f, 0.02f, 0.025f), floor, 0f, 0.8f); Sparks(at, n, 2, 5f, Hot * 0.7f); }
            else for (int i = c.Some(2 * k, at); i > 0; i--) c.Toss(Piece.Blob, at, (n + Ball * 0.7f + Vector3.up * 0.4f) * R(1f, 3f), R(0.015f, 0.035f), R(2f, 4f), blood, floor, 0f, 0.85f);
            if (k > 0.8f && Random.value < 0.5f && Physics.Raycast(at - n * 0.1f + Vector3.up * 0.05f, -n + Vector3.down * 0.7f + Ball * 0.4f, out RaycastHit h, 4f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) c.Stick(Random.value < 0.5f ? Mark.Splat : Mark.Splat2, h.point, h.normal, R(0.18f, 0.42f) * k, 50f, blood, 1f, 0f, 1f, 0.12f);
        }

        /// <summary>죽은 자리에 피가 고인다.</summary>
        public static void BloodPool(Vector3 at, float r, Color blood) { FxCore c = C; if (c != null) c.Stick(Mark.Pool, at, Vector3.up, r, 60f, blood, 1f, 0f, 1f, 5f); }
    }
}
