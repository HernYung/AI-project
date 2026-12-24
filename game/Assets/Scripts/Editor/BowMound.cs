using RPG.World;
using UnityEngine;

namespace RPG.EditorTools
{
    /// <summary>
    /// 추락한 배의 코가 밀어낸 낮고 넓은 초승달 둔덕(높이 1.13m 아래)과, 배 속에 땅이 올라오지 않게 선체 안쪽을 파낸 자리. 지형 높이를 읽은 직후, SetHeights 앞에서 한 번 더한다.
    /// 식은 함선 담당의 crash/ship/shots.py ground()와 같다. 배 좌표 X = 오른쪽, Y = 앞(m). 잡음만 Unity의 펄린이라 울퉁불퉁한 자리는 그림과 조금 다르다.
    /// </summary>
    internal static class BowMound
    {
        private static float Step(float a, float b, float t) { t = Mathf.Clamp01((t - a) / (b - a)); return t * t * (3f - 2f * t); }
        private static float Noise(float x, float y) => .55f * Mathf.PerlinNoise(x + 41f, y + 17f) + .3f * Mathf.PerlinNoise(x * 2.1f + 48f, y * 2.1f + 24f) + .15f * Mathf.PerlinNoise(x * 4.3f + 54f, y * 4.3f + 30f);

        /// <summary>배 좌표 (X, Y)에서 더할 높이(m).</summary>
        internal static float Height(float X, float Y)
        {
            float ax = Mathf.Abs(X); if (ax > 20f || Y < 17f || Y > 42f) return 0f;
            float rr = Mathf.Pow(Mathf.Pow(ax / 7.7f, 3f) + Mathf.Pow(Mathf.Max(Y - 19.5f, 0f) / 12.6f, 3f), 1f / 3f), d = (rr - 1f) * 10f - .8f, w = d < 0f ? 2.4f : 2.1f;
            return Mathf.Exp(-d * d / (w * w)) * (.62f + .30f * Step(9f, 2f, ax)) * (.72f + .5f * Mathf.Clamp01(Noise(X * .45f, Y * .45f))) * Step(17f, 26f, Y);
        }

        /// <summary>
        /// 배 좌표 (X, Y)에서 배 속의 땅을 파낼 깊이(m). 배를 깔고 누우면 아래층 바닥(5.6m)이 땅 선(6.1m)보다 낮고 코 쪽으로 더 숙어서, 파지 않으면 땅이 방 안으로 올라온다.
        /// 바닥에서 0.6m 아래까지만 판다. 배가 일어선 뒤 드러나도 꼬리 쪽으로 걸어 나올 수 있는 얕은 자국이다. 폭은 선체 안에 들고 앞발이 디딜 자리는 남긴다.
        /// </summary>
        internal static float Dig(float X, float Y)
        {
            float ax = Mathf.Abs(X), half = Y < 11.5f ? Mathf.Lerp(6.4f, 4.5f, Y - 10.5f) : 4.4f + .4f * Mathf.Clamp01(Mathf.Min(Y - 11.25f, (19.5f - Y) / 1.5f)), inside = Mathf.Min(half - ax, Mathf.Min(20.9f - Y, Y + 11.5f)); if (inside <= 0f) return 0f;
            float deep = ShipController.CrashWaterline - ShipAssembler.LowerFloor + .6f + Mathf.Tan(ShipController.CrashPitch * Mathf.Deg2Rad) * Y + Mathf.Tan(ShipController.CrashRoll * Mathf.Deg2Rad) * ax; return Mathf.Max(0f, deep) * Step(0f, .3f, inside);
        }

        /// <summary>1 = 손대지 않을 자리: 네 발이 디딜 곳과 두 옆문 앞.</summary>
        private static float Keep(float X, float Y)
        {
            float ax = Mathf.Abs(X), foot = Step(0f, 1.2f, 3.4f - Mathf.Abs(ax - 5.8f)) * Step(0f, 1.4f, 4.6f - Mathf.Abs(Mathf.Abs(Y + .3f) - 21.2f)), door = Step(5f, 6.5f, ax) * Mathf.Max(Step(0f, 1.5f, 5f - Mathf.Abs(Y - 17f)), Step(0f, 1.5f, 5.5f - Mathf.Abs(Y + 3f)));
            return Mathf.Max(foot, door);
        }

        /// <summary>눌린 자국의 가운데에서 가장자리까지(0~1, 바깥은 1보다 크다). 테두리는 둥글고 고르지 않다.</summary>
        private static float Rim(float X, float Y) => Mathf.Pow(Mathf.Pow(Mathf.Abs(X) / 6f, 2.6f) + Mathf.Pow(Mathf.Abs(Y - 4.5f) / 17.5f, 2.6f), 1f / 2.6f) * (1f + .22f * (Mathf.PerlinNoise(X * .22f + 61f, Y * .22f + 23f) - .5f));

        /// <summary>배가 일어선 뒤 남는 자국: 코 쪽이 깊고(1m) 가장자리가 35도보다 완만하게 무너진 바닥, 배가 끌리며 긁은 줄.</summary>
        internal static float Print(float X, float Y)
        {
            float rr = Rim(X, Y); if (rr >= 1f) return 0f; float deep = .35f + .65f * Mathf.Clamp01((Y + 12f) / 30f), wall = Step(0f, .55f, 1f - rr);
            return -deep * wall * (.85f + .3f * Mathf.PerlinNoise(X * .5f + 9f, Y * .5f + 34f)) + .07f * Mathf.Sin(X * 2.3f + 3f * Mathf.PerlinNoise(X * .13f + 5f, Y * .08f + 50f)) * wall;
        }

        /// <summary>자국 둘레로 밀려난 흙과, 꼬리 뒤로 길게 끌린 고랑. 배가 누워 있을 때도 보인다.</summary>
        internal static float Scar(float X, float Y)
        {
            float rr = (Rim(X, Y) - 1.18f) / .13f, h = Mathf.Abs(rr) < 3f ? .3f * Mathf.Exp(-rr * rr) * (.35f + .9f * Mathf.PerlinNoise(X * .3f + 70f, Y * .3f + 12f)) * (1f - Keep(X, Y)) : 0f; if (Y > -25.5f || Y < -80f || Mathf.Abs(X) > 12f) return h;
            float fade = Step(-25.5f, -30.5f, Y) * Step(-80f, -52f, Y), sway = .9f * Mathf.Sin(Y * .09f) + .5f * Mathf.Sin(Y * .23f + 1f), t = 0f; float Bell(float c, float w) { float d = (X - c - sway) / w; return Mathf.Exp(-d * d); }
            t -= .34f * Bell(-2.9f, 1.5f) + .42f * Bell(2.5f, 1.7f) + .2f * Bell(.2f, 1.2f); t += .22f * (Bell(-5.4f, 1.1f) + Bell(5.3f, 1.1f)) * (.5f + Mathf.PerlinNoise(X * .4f + 3f, Y * .25f + 88f)); return h + t * fade;
        }

        /// <summary>긁히고 뒤집혀 속흙이 드러난 정도(0~1). 땅의 재질을 칠할 때 쓴다.</summary>
        internal static float Raw(float X, float Y)
        {
            float streak = .55f + .45f * Mathf.PerlinNoise(X * .9f + 15f, Y * .07f + 40f), rr = Rim(X, Y), bed = Step(1.35f, .85f, rr); return Mathf.Clamp01(Mathf.Max(bed * .8f, -Scar(X, Y) * 2.2f)) * streak;
        }

        /// <summary>누운 땅과 일어선 뒤의 땅을 담은 HullPrint를 장면에 둔다. 지형에는 누운 땅(Dig까지 한 것)이 이미 들어 있어야 한다.</summary>
        internal static void Attach(ShipController ship, Terrain land, Vector2 at, Vector2 ahead)
        {
            TerrainData d = land.terrainData; int n = d.heightmapResolution; float cell = d.size.x / (n - 1); ahead.Normalize(); var right = new Vector2(ahead.y, -ahead.x); at -= new Vector2(land.transform.position.x, land.transform.position.z);
            var p = new GameObject("Hull Print").AddComponent<HullPrint>(); p.ship = ship; p.land = land; p.width = Mathf.CeilToInt(56f / cell); p.x0 = Mathf.Clamp(Mathf.RoundToInt(at.x / cell) - p.width / 2, 0, n - p.width); p.z0 = Mathf.Clamp(Mathf.RoundToInt(at.y / cell) - p.width / 2, 0, n - p.width);
            float[,] h = d.GetHeights(p.x0, p.z0, p.width, p.width); p.lying = new float[p.width * p.width]; p.standing = new float[p.width * p.width];
            for (int z = 0, k = 0; z < p.width; z++) for (int x = 0; x < p.width; x++, k++) { Vector2 q = new Vector2((p.x0 + x) * cell, (p.z0 + z) * cell) - at; float X = Vector2.Dot(q, right), Y = Vector2.Dot(q, ahead); p.lying[k] = h[z, x]; p.standing[k] = h[z, x] + (Dig(X, Y) + Print(X, Y)) / d.size.y; }
        }

        /// <summary>h = 지형 높이(0~1, [z, x]), at = 배 가운데(지역 좌표 x, z), ahead = 배 앞 방향, size = 지형 한 변(m), hmax = 높이 1의 m.</summary>
        internal static void Shape(float[,] h, Vector2 at, Vector2 ahead, float size, float hmax, System.Func<float, float, float> shape)
        {
            int n = h.GetLength(0); float cell = size / (n - 1); ahead.Normalize(); var right = new Vector2(ahead.y, -ahead.x);
            int x0 = Mathf.Max(0, Mathf.FloorToInt((at.x - 48f) / cell)), x1 = Mathf.Min(n - 1, Mathf.CeilToInt((at.x + 48f) / cell)), z0 = Mathf.Max(0, Mathf.FloorToInt((at.y - 48f) / cell)), z1 = Mathf.Min(n - 1, Mathf.CeilToInt((at.y + 48f) / cell));
            for (int z = z0; z <= z1; z++) for (int x = x0; x <= x1; x++) { Vector2 p = new Vector2(x * cell, z * cell) - at; float up = shape(Vector2.Dot(p, right), Vector2.Dot(p, ahead)); h[z, x] = Mathf.Clamp01(h[z, x] + up / hmax); }
        }
    }
}
