using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Effects
{
    /// <summary>생물, 도구와 기계, 발걸음, 질량 변환, 순간 전송, 레이저.</summary>
    public static partial class Fx
    {
        // ---------- 생물 ----------
        public static Color Tint(DamageType type) => type switch { DamageType.Poison => Acid, DamageType.Fire => Hot, DamageType.Shock => Violet, _ => Bio };
        private static Color Glob(DamageType type) => type == DamageType.Fire ? new Color(0.5f, 0.12f, 0.02f) : Tint(type) * 0.55f;
        private static Color Pure(Color c) => c / Mathf.Max(0.01f, c.maxColorComponent);

        /// <summary>뱉거나 쏜 것이 나는 동안. 매 프레임 부른다. trail = 이번에 꼬리를 남길 때.</summary>
        public static void ShotFlight(Vector3 at, Vector3 vel, DamageType type, bool glob, bool trail)
        {
            FxCore c = C; if (c == null) return; Color t = Tint(type); Vector3 dir = vel.normalized;
            if (glob)
            {
                Color body = Glob(type); c.Add(new Bit { kind = BitKind.Liquid, at = at, axis = dir * 0.24f, size = 0.34f, color = A(body, 1f), heat = -0.35f }); c.Add(new Bit { kind = BitKind.Glow, at = at, size = 0.8f, color = A(t, 1f), heat = 0.22f }); if (!trail) return;
                c.Add(new Bit { kind = BitKind.Liquid, at = at - dir * 0.2f, vel = vel * 0.35f + Ball * 0.6f, size = 0.07f, grow = 0.13f, life = 0.45f, color = A(body, 0.9f), heat = -0.2f, lift = -9f }); c.Add(new Bit { at = at, vel = vel * 0.1f, size = 0.12f, grow = 0.5f, life = 0.6f, color = A(t * 0.4f, 0.35f), heat = -0.05f, from = 0.12f, to = 0.9f }); return;
            }
            c.Add(new Bit { kind = BitKind.Beam, at = at - dir * 0.35f, axis = dir * 0.45f, size = 0.15f, color = A(t, 1f), heat = 1.4f }); c.Add(new Bit { kind = BitKind.Glow, at = at, size = 0.55f, color = A(t, 1f), heat = 0.6f }); if (!trail) return;
            c.Add(new Bit { kind = BitKind.Glow, at = at - dir * 0.3f, vel = Ball * 0.4f, size = 0.07f, life = 0.35f, color = t, heat = 1.2f, cool = 0.2f }); if (type == DamageType.Shock) { Vector3 d = Ball * 0.3f; c.Add(new Bit { kind = BitKind.Bolt, at = at + d * 0.5f, axis = d, size = 0.12f, life = 0.06f, color = t }); }
        }

        /// <summary>뱉은 것이 떨어졌다: 튀는 방울, 녹는 자국, 피어오르는 김.</summary>
        public static void ShotLand(Vector3 at, Vector3 n, DamageType type, float radius, bool glob, Transform on = null)
        {
            FxCore c = C; if (c == null || c.Detail(at) <= 0f) return; Color t = Tint(type); float k = 0.5f + Mathf.Min(radius, 5f) * 0.35f; c.Add(new Bit { kind = BitKind.Glow, at = at, size = 0.9f * k, life = 0.12f, color = t, heat = 1.3f }); c.Shine(at + n * 0.2f, 3f * k, 3f, 0.2f, Pure(t));
            if (!glob)
            {
                Sparks(at, n, 10, 5f, t); c.Add(new Bit { kind = BitKind.Ring, at = at, size = 0.1f, grow = 0.9f * k, life = 0.2f, color = t, heat = 0.7f }); c.Add(new Bit { at = at, vel = n * 0.6f, size = 0.1f, grow = 0.6f * k, life = 0.8f, color = A(Soot * 3f, 0.45f), drag = 2f, from = 0.12f, to = 0.9f }); c.Stick(Mark.Zap, at, n, 0.22f * k, 25f, Color.white, 0f, 0.4f, 0.8f, on: on); return;
            }
            Color body = Glob(type); for (int i = c.Some(9 * k, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Liquid, at = at, vel = (n * 1.1f + Ball) * (R(1f, 3.5f) * k), size = 0.12f * k, grow = R(0.25f, 0.5f) * k, life = R(0.35f, 0.7f), color = A(body, 0.95f), heat = -0.25f, lift = -9f, fadeIn = 0.01f });
            for (int i = c.Some(7 * k, at); i > 0; i--) c.Add(new Bit { at = at + Vector3.ProjectOnPlane(Ball, n) * (0.4f * k), vel = n * R(0.3f, 0.8f) + Vector3.up * 0.4f, size = 0.12f, grow = R(0.5f, 0.9f) * k, life = R(0.8f, 1.6f), color = A(Color.Lerp(White, t, 0.5f), 0.45f), drag = 1.5f, from = 0.14f, to = 0.85f, delay = R(0f, 2.2f) }); // 치익거리며 녹는 동안
            if (type == DamageType.Fire) Scar(c, at, n, 0.5f * k, 1.1f, 4f); else c.Stick(Random.value < 0.5f ? Mark.Acid : Mark.Acid2, at, n, 0.55f * k, 40f, Color.Lerp(Color.white, Pure(t), 0.5f), 1f, -0.9f, 5f, 0.5f, on: on);
        }

        /// <summary>포자 구름: 떠다니는 빛 알갱이와 옅은 안개. 한 번에 뿜는다.</summary>
        public static void Spores(Vector3 at, float r)
        {
            FxCore c = C; if (c == null) return; for (int i = c.Some(9, at); i > 0; i--) c.Add(new Bit { at = at + Ball * (r * 0.2f), vel = Ball * (r * 0.7f) + Vector3.up * 0.5f, size = r * 0.25f, grow = r * R(0.7f, 1f), life = R(2.5f, 4.5f), color = new Color(0.20f, 0.24f, 0.18f, 0.35f), heat = -0.04f, drag = 1.3f, from = 0.13f, to = 0.7f, fadeIn = 0.12f, spin = R(-10f, 10f) });
            for (int i = c.Some(80, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Speck, at = at + Ball * (r * 0.3f), vel = Ball * (r * 1.3f) + Vector3.up * 0.7f, size = R(0.015f, 0.05f), life = R(2f, 5f), color = i % 4 == 0 ? new Color(0.45f, 0.25f, 0.7f) : new Color(0.2f, 0.7f, 0.55f), heat = -1.8f, cool = -0.4f, drag = 1.4f, lift = 0.04f, spin = R(-120f, 120f) });
        }

        /// <summary>주검이 삭는 동안: 김과 떨어져 나가는 재. 자주 부른다.</summary>
        public static void Decay(Bounds b, Color blood)
        {
            FxCore c = C; if (c == null) return; Vector3 p = b.center + Vector3.Scale(Ball, b.extents);
            if (c.Some(0.3f, p) > 0) c.Add(new Bit { at = p, vel = Vector3.up * 0.3f, size = 0.12f, grow = Mathf.Clamp(b.extents.magnitude * 0.6f, 0.4f, 1.6f), life = 1.6f, color = new Color(0.16f, 0.15f, 0.11f, 0.35f), from = 0.14f, to = 0.85f }); Motes(c, p, b.extents.magnitude * 0.2f, 1.5f, Vector3.up * 0.35f, Color.Lerp(blood, new Color(0.08f, 0.07f, 0.06f), 0.6f), 0f, 1.6f, 0.03f);
        }

        // ---------- 도구와 기계 ----------
        /// <summary>용접: 눈부신 점, 쏟아지는 불똥, 푸른 빛. 하는 동안 짧은 사이로 부른다. along을 주면 그쪽으로 이음 줄이 남는다. cut = 절단(불똥이 뒤로 쏟아진다).</summary>
        public static void Weld(Vector3 at, Vector3 n, bool cut = false, Vector3 along = default)
        {
            FxCore c = C; if (c == null) return; Vector3 p = at + n * 0.015f; float flick = R(0.6f, 1.3f);
            c.Add(new Bit { kind = BitKind.Star, at = p, size = R(0.22f, 0.4f), life = 0.05f, color = new Color(1.2f, 1.7f, 2.6f), heat = 2.2f * flick, fadeIn = 0.01f }); c.Add(new Bit { kind = BitKind.Glow, at = p, size = 0.75f, life = 0.07f, color = new Color(0.5f, 0.85f, 1.8f), heat = 0.8f * flick, fadeIn = 0.01f });
            Vector3 d = cut ? n * 0.25f + Vector3.down * 0.7f : n * 0.8f; for (int i = c.Some(cut ? 14 : 8, at); i > 0; i--) c.Add(new Bit { kind = BitKind.Spark, at = p, vel = (d + Ball * 0.75f) * R(1.2f, cut ? 6f : 4.5f), size = R(0.005f, 0.012f), life = R(0.3f, 1.1f), color = Hot, heat = 3f, cool = 0.7f, lift = -9.8f, drag = 0.5f, stretch = 0.014f });
            if (Random.value < 0.4f) c.Add(new Bit { at = p, vel = Vector3.up * 0.7f + n * 0.2f, size = 0.05f, grow = 0.45f, life = 1.2f, color = new Color(0.4f, 0.42f, 0.45f, 0.3f), drag = 0.8f, from = 0.12f, to = 0.85f }); c.Shine(at + n * 0.15f, 4.5f, 5f * flick, 0.09f, new Color(0.6f, 0.8f, 1f));
            if (along == default) c.Stick(Mark.Metal, at, n, 0.045f, 60f, new Color(0.6f, 0.6f, 0.65f), 0f, 1.2f, 1.2f, 0f); else c.Stick(Mark.Cut, at, n, 0.06f, 80f, Color.white, 0f, 1.3f, 1.6f, 0f, 1f, along, 0.05f);
        }

        /// <summary>캐기: 광석이면 결정 가루와 빛이 튄다.</summary>
        public static void Mine(Vector3 at, Vector3 n, bool ore)
        {
            FxCore c = C; if (c == null) return; float floor = FxCore.Floor(at); for (int i = c.Some(3, at); i > 0; i--) c.Toss(Piece.Rock, at, (n + Ball * 0.7f) * R(1f, 3f), R(0.012f, 0.04f), 2f, ore ? new Color(0.10f, 0.28f, 0.36f) : RockDust * 0.7f, floor, 0f, ore ? 0.9f : 0.1f);
            c.Add(new Bit { at = at, vel = n * 0.8f + Ball * 0.3f, size = 0.08f, grow = 0.6f, life = 1f, color = A(RockDust, 0.6f), drag = 2f, from = 0.1f, to = 0.85f }); Sparks(at, n, ore ? 5 : 3, 4f, ore ? Coil : Hot); if (ore) Motes(c, at, 0.05f, 4, n, new Color(0.3f, 0.8f, 1f), 1.5f, 0.8f, 0.015f);
        }

        public static void Steam(Vector3 at, Vector3 dir, float k = 1f)
        {
            FxCore c = C; if (c == null) return; for (int i = c.Some(6, at); i > 0; i--) c.Add(new Bit { at = at, vel = (dir + Ball * 0.16f) * (R(1.5f, 4f) * k), size = 0.05f * k, grow = R(0.4f, 0.8f) * k, life = R(0.6f, 1.3f), color = A(White, 0.45f), drag = 3f, lift = 0.7f, from = 0.12f, to = 0.9f, delay = i * 0.03f });
        }

        /// <summary>발걸음: 흙이면 먼지와 자국, 쇠면 아무것도. k = 무게(사람 1, 큰 생물 3).</summary>
        public static void Step(Vector3 at, Vector3 n, SurfaceKind kind, float speed, float k, Vector3 ahead)
        {
            FxCore c = C; if (c == null || kind == SurfaceKind.Metal) return; bool dirt = kind == SurfaceKind.Dirt; Color dust = dirt ? DirtDust : RockDust; float p = Mathf.Clamp01(speed / 6f) * k;
            for (int i = c.Some((dirt ? 2.5f : 1f) * Mathf.Max(0.5f, k), at); i > 0; i--) c.Add(new Bit { at = at + n * 0.03f, vel = Vector3.ProjectOnPlane(Ball - ahead * 0.5f, n) * (0.7f * p) + n * R(0.1f, 0.5f), size = 0.08f * k, grow = R(0.3f, 0.5f) * Mathf.Max(0.6f, k), life = R(0.6f, 1.2f), color = A(dust, 0.18f + 0.35f * Mathf.Clamp01(p)), drag = 2.4f, from = 0.13f, to = 0.85f });
            if (!dirt) return; if (k < 1.5f) c.Stick(Mark.Foot, at, n, 0.15f, 25f, Color.white, alpha: 0.75f, along: Vector3.Cross(n, ahead), deep: 0.08f);
            if (p > 1.2f) for (int i = c.Some(3 * k, at); i > 0; i--) c.Toss(Piece.Rock, at, (n + Ball * 0.6f) * R(1f, 2.5f), R(0.01f, 0.03f), 1.4f, dust * 0.5f, at.y);
        }

        private static readonly Dictionary<Texture, Color> means = new Dictionary<Texture, Color>();
        /// <summary>그 자리 땅의 평균 색(선형). 지형은 가장 많이 칠해진 층, 그 밖에는 재질의 바탕 그림에서 읽는다. 못 읽으면 흙먼지 색.</summary>
        private static Color Soil(Vector3 at)
        {
            if (!Physics.Raycast(at + Vector3.up * 0.5f, Vector3.down, out RaycastHit hit, 2f, ~0, QueryTriggerInteraction.Ignore)) return DirtDust;
            if (hit.collider is TerrainCollider && hit.collider.TryGetComponent(out Terrain land))
            {
                TerrainData t = land.terrainData; Vector3 p = at - land.transform.position; int w = t.alphamapResolution; float[,,] k = t.GetAlphamaps(Mathf.Clamp((int)(p.x / t.size.x * w), 0, w - 1), Mathf.Clamp((int)(p.z / t.size.z * w), 0, w - 1), 1, 1); int top = 0; for (int i = 1; i < k.GetLength(2); i++) if (k[0, 0, i] > k[0, 0, top]) top = i;
                TerrainLayer l = top < t.terrainLayers.Length ? t.terrainLayers[top] : null; if (l == null || l.diffuseTexture == null) return DirtDust; Color m = Mean(l.diffuseTexture), x = l.diffuseRemapMax; return new Color(m.r * x.r, m.g * x.g, m.b * x.b);
            }
            Renderer r = hit.collider.GetComponentInChildren<Renderer>(); Material a = r != null ? r.sharedMaterial : null; if (a == null || !a.HasProperty("_BaseColor")) return DirtDust;
            Color c = a.GetColor("_BaseColor").linear; Texture map = a.HasProperty("_BaseMap") ? a.GetTexture("_BaseMap") : null; return map == null ? c : c * Mean(map);
        }
        /// <summary>그림 한 장의 평균 색. 그래픽 카드에서 한 점을 읽어 오므로 그림마다 한 번만 한다.</summary>
        private static Color Mean(Texture map)
        {
            if (means.TryGetValue(map, out Color c)) return c; var small = RenderTexture.GetTemporary(1, 1, 0, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear); var old = RenderTexture.active; Graphics.Blit(map, small); RenderTexture.active = small;
            var px = new Texture2D(1, 1, TextureFormat.RGBAHalf, false, true); px.ReadPixels(new Rect(0, 0, 1, 1), 0, 0); c = px.GetPixel(0, 0); RenderTexture.active = old; RenderTexture.ReleaseTemporary(small); Object.Destroy(px); c.a = 1f; return means[map] = c;
        }

        /// <summary>땅을 크게 내리쳤다.</summary>
        public static void Slam(Vector3 at, float r)
        {
            FxCore c = C; if (c == null) return; Vector3 n; if (!Ground(ref at, out n)) return; DustRing(c, at, r, DirtDust, 18, 0.8f); c.Add(new Bit { kind = BitKind.Shock, at = at, size = r * 0.4f, grow = r * 2.2f, life = 0.28f, color = A(Color.white, 0.6f), fadeIn = 0.01f });
            Color soil = Soil(at);
            for (int i = c.Some(40, at); i > 0; i--) { Vector3 d = Around(); float big = Random.value * Random.value; c.Toss(Piece.Rock, at + d * (r * R(0.05f, 0.45f)), d * R(0.4f, 2.6f) + Vector3.up * R(0.8f, 3.6f) * (1.2f - big), R(0.04f, 0.09f) + 0.2f * big, R(14f, 24f), soil * R(0.75f, 1.05f), at.y); } // 흩어져 남는 흙덩이
            c.Stick(Mark.Crack, at, n, r * 0.75f, 40f, Color.white, growFor: 0.12f);
        }

        // ---------- 질량 변환, 순간 전송, 레이저 ----------
        /// <summary>질량 변환 중 모여드는 빛 알갱이. 만드는 동안 매 프레임 부른다. front = 지금 차오른 높이.</summary>
        public static void Matter(Bounds b, float front, float dt)
        {
            FxCore c = C; if (c == null) return; Vector3 mid = new Vector3(b.center.x, front, b.center.z); float r = new Vector2(b.extents.x, b.extents.z).magnitude;
            for (int i = c.Some(90f * dt * Mathf.Clamp(r, 0.4f, 3f), mid); i > 0; i--)
            {
                Vector3 d = Around(), from = mid + d * (r * R(1.2f, 2f)) + Vector3.up * R(0.1f, 0.9f), to = mid + d * (r * R(0f, 0.8f)); float life = R(0.4f, 0.8f);
                c.Add(new Bit { kind = BitKind.Glow, at = from, vel = (to - from) / life + Vector3.Cross(Vector3.up, d) * R(0.3f, 0.9f), size = R(0.02f, 0.045f), grow = 0.012f, life = life, color = Coil, heat = 1.6f, cool = 2.6f, fadeOut = 0.1f });
            }
            if (Random.value < dt * 14f) { Vector3 d = Around() * (r * 0.5f); c.Add(new Bit { kind = BitKind.Bolt, at = mid + d * 0.5f, axis = Vector3.Cross(d, Vector3.up) * 0.6f, size = 0.12f, life = 0.07f, color = Coil }); } if (Random.value < dt * 20f) c.Shine(mid, r * 3f + 1.5f, R(1.5f, 2.6f), 0.12f, ColdLight);
        }

        /// <summary>추출기로 빨려 가는(또는 붓는) 빛 알갱이. from에서 to로 굽어 흐른다.</summary>
        public static void Siphon(Vector3 from, Vector3 to, float dt)
        {
            FxCore c = C; if (c == null) return; Vector3 way = to - from; float far = way.magnitude; if (far < 0.01f) return;
            for (int i = c.Some(70f * dt, from); i > 0; i--)
            {
                Vector3 at = from + Around() * R(0f, 0.22f) + Vector3.up * R(-0.05f, 0.12f); float life = R(0.3f, 0.6f);
                c.Add(new Bit { kind = BitKind.Glow, at = at, vel = (to - at) / life, size = R(0.018f, 0.04f), grow = -0.01f, life = life, color = Coil, heat = 1.5f, cool = 1.4f, fadeOut = 0.12f });
            }
            if (Random.value < dt * 9f) c.Add(new Bit { kind = BitKind.Bolt, at = from + way * 0.5f, axis = way * 0.5f, size = 0.07f, life = 0.06f, color = Coil }); if (Random.value < dt * 12f) c.Shine(from, 2.2f, R(0.8f, 1.6f), 0.14f, ColdLight);
        }

        public static void MatterDone(Bounds b)
        {
            FxCore c = C; if (c == null) return; float r = b.extents.magnitude; c.Add(new Bit { kind = BitKind.Ring, at = b.center, size = r * 0.6f, grow = r * 2.6f, life = 0.35f, color = Coil, heat = 0.8f }); Motes(c, b.center, r * 0.6f, 24, Vector3.up * 0.2f, new Color(0.35f, 0.8f, 1.2f), 2f, 1.2f, 0.018f); c.Shine(b.center, r * 4f, 6f, 0.35f, ColdLight);
        }

        /// <summary>순간 전송: 빛기둥이 서고, 공기가 빨려 들거나(떠남) 터져 나온다(도착).</summary>
        public static void Teleport(Vector3 feet, float tall, bool arrive)
        {
            FxCore c = C; if (c == null) return; Vector3 mid = feet + Vector3.up * (tall * 0.5f); c.Shine(mid, tall * 4f, 9f, 0.5f, ColdLight);
            c.Add(new Bit { kind = BitKind.Beam, at = feet + Vector3.up * (tall * 1.6f), axis = Vector3.up * (tall * 1.9f), size = tall * 0.7f, grow = 0.05f, life = 0.45f, color = Coil, heat = 1.8f, cool = 0.6f, fadeIn = 0.15f }); c.Add(new Bit { kind = BitKind.Lens, at = mid, size = arrive ? 0.3f : tall * 2.2f, grow = arrive ? tall * 2.6f : 0.2f, life = 0.4f, color = Color.white });
            c.Add(new Bit { kind = BitKind.Glow, at = mid, size = tall * 1.6f, grow = 0.3f, life = 0.3f, color = Coil, heat = 1.8f, delay = arrive ? 0f : 0.25f }); c.Add(new Bit { kind = BitKind.Ring, at = feet + Vector3.up * 0.1f, size = arrive ? 0.3f : tall * 2f, grow = arrive ? tall * 2f : 0.2f, life = 0.4f, color = Coil, heat = 1f });
            for (int i = c.Some(60, mid); i > 0; i--) { float w = tall * R(0.15f, 0.5f); Vector3 d = Around(); c.Add(new Bit { kind = BitKind.Spark, at = feet + d * w + Vector3.up * (Random.value * tall), vel = Vector3.up * R(1.5f, 6f) + d * (arrive ? 1.5f : -w * 2f), size = 0.012f, life = R(0.25f, 0.8f), color = Coil, heat = 2f, cool = 0.5f, stretch = 0.025f, delay = R(0f, 0.2f) }); }
            for (int i = 0; i < 6; i++) { Vector3 d = Random.onUnitSphere * (tall * 0.35f); Zig(c, mid + d * 0.3f, mid + d * 1.6f, 0.25f, 1.2f, 0.10f, i * 0.05f); }
            if (Physics.Raycast(feet + Vector3.up * 0.4f, Vector3.down, out RaycastHit g, 1f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)) c.Stick(Mark.Zap, g.point, g.normal, tall * 0.5f, 20f, Color.white, 0f, 0.9f, 1f);
        }

        /// <summary>켜 둔 광선. 켜져 있는 동안 매 프레임 부른다. hit = 끝이 무언가에 닿았다(닿은 점이 달아오른다).</summary>
        public static void Laser(Vector3 from, Vector3 to, Color color, float width, bool hit)
        {
            FxCore c = C; if (c == null || c.Detail(from) <= 0f) return; color.a = 1f; c.Add(new Bit { kind = BitKind.Laser, at = (from + to) * 0.5f, axis = (to - from) * 0.5f, size = width, color = color, heat = 1f }); c.Add(new Bit { kind = BitKind.Glow, at = from, size = width * 2.2f, color = color, heat = 0.8f });
            c.Add(new Bit { kind = BitKind.Glow, at = to, size = width * (hit ? R(3f, 5f) : 2.2f), color = color, heat = hit ? 1.5f : 0.8f }); if (!hit || Random.value > 0.25f) return;
            Vector3 back = (from - to).normalized; Sparks(to, back, 2, 3f, Hot); c.Add(new Bit { at = to, vel = Vector3.up * 0.6f + back * 0.2f, size = 0.04f, grow = 0.3f, life = 0.8f, color = A(Soot * 4f, 0.35f), from = 0.12f, to = 0.9f });
        }
    }
}
