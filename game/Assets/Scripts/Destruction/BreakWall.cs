using System;
using System.Collections.Generic;
using RPG.Audio;
using RPG.Core;
using RPG.Effects;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>
    /// 총과 폭발에 맞은 곳만 쪼개지고, 받쳐 주던 아래쪽을 잃으면 위가 무너지는 벽(IDEA-0064).
    /// 씨앗 값 하나로 언제나 같은 조각이 나오므로 저장은 깨진 조각 번호만 적는다.
    /// 받침: 땅에 닿은 조각에서 이웃으로 퍼져 닿지 않는 덩이는 떨어진다. 무게: 위의 무게를 아래 이웃에게 나누어 보내, 견디지 못하는 조각은 잠시 버티다 으스러진다.
    /// </summary>
    [RequireComponent(typeof(MeshFilter), typeof(MeshRenderer), typeof(MeshCollider))]
    public class BreakWall : MonoBehaviour, IDamageable, ISaved
    {
        public float width = 4f, height = 2.6f, thick = 0.45f;
        [Tooltip("조각 하나의 크기(m)")] public float grain = 0.42f;
        public int seed = 1;
        [Tooltip("조각 하나를 깨는 데 드는 피해")] public float toughness = 70f;
        [Tooltip("조각 하나가 견디는 무게(조각 수)")] public float bearing = 22f;
        [Tooltip("윤곽과 겉의 울퉁불퉁함 0~1")] public float rugged = 1f;
        [Tooltip("땅속에 묻힌 깊이(m)")] public float buried = 0.6f;
        [Tooltip("모서리마다 땅 높이가 다를 때: 왼쪽 끝과 오른쪽 끝의 땅 높이(m, 제자리 기준)")] public Vector2 ground;
        public Material skin, core;
        public Color dust = new Color(0.55f, 0.47f, 0.38f);

        /// <summary>조각이 깨졌다(자리, 한꺼번에 깨진 수). 소리와 흔들림이 쓴다.</summary>
        public static event Action<Vector3, int> Broke;
        public int Total => cells.Length;
        public int Standing { get; private set; }
        /// <summary>한 번이라도 통째로 떨어진 덩이 수(점검용).</summary>
        public int Falls { get; private set; }

        private Shards.Cell[] cells = Array.Empty<Shards.Cell>(); private bool[] alive, foot; private float[] hurt, load, breakAt; private int[] step;
        private Mesh mesh; private MeshCollider solid; private readonly Shards.Builder build = new Shards.Builder(); private readonly List<int> order = new List<int>(); private bool dirty, straining;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => Broke = null;

        [Serializable] private struct Kept { public string gone; }
        public string Capture() { var s = new System.Text.StringBuilder(cells.Length); foreach (bool a in alive) s.Append(a ? '1' : '0'); return JsonUtility.ToJson(new Kept { gone = s.ToString() }); }
        public void Restore(string state) { if (cells.Length == 0) Make(); string s = JsonUtility.FromJson<Kept>(state).gone; if (s == null || s.Length != cells.Length) return; for (int i = 0; i < s.Length; i++) if (s[i] == '0') alive[i] = false; dirty = true; Rebuild(); }

        private void Awake() { if (cells.Length == 0) Make(); }
        private void OnDestroy() { if (mesh != null) { if (Application.isPlaying) Destroy(mesh); else DestroyImmediate(mesh); } }

        // ---------- 나누기 ----------
        /// <summary>조각을 나누고 메시를 세운다. 편집기에서 미리 보일 때도 부른다.</summary>
        public void Make()
        {
            var dice = new System.Random(seed); float R(float a, float b) => a + (float)dice.NextDouble() * (b - a); float half = width * 0.5f; var seeds = new List<Vector2>(); int nx = Mathf.Max(2, Mathf.RoundToInt(width / grain)), ny = Mathf.Max(2, Mathf.RoundToInt((height + buried) / grain));
            for (int y = 0; y < ny; y++) for (int x = 0; x < nx; x++) seeds.Add(new Vector2(-half + (x + 0.5f + (y % 2 == 0 ? 0.2f : -0.2f) + R(-0.33f, 0.33f)) * width / nx, -buried + (y + 0.5f + R(-0.33f, 0.33f)) * (height + buried) / ny));
            cells = Shards.Split(new[] { new Vector2(-half, -buried), new Vector2(half, -buried), new Vector2(half, height), new Vector2(-half, height) }, seeds); int n = cells.Length; alive = new bool[n]; foot = new bool[n]; hurt = new float[n]; load = new float[n]; breakAt = new float[n]; step = new int[n];
            for (int i = 0; i < n; i++) { Shards.Cell c = cells[i]; alive[i] = c.area > 1e-4f && (rugged <= 0f || c.mid.y < Crest(c.mid.x)); float low = float.MaxValue; foreach (Vector2 p in c.corners) low = Mathf.Min(low, p.y - Ground(p.x)); foot[i] = low < 0.02f; }
            // 윗선을 따라 모서리를 깎아 계단처럼 보이지 않게 한다. 같은 점은 같은 곳으로 가므로 이웃과 틈이 없다
            if (rugged > 0f) for (int i = 0; i < n; i++) if (alive[i]) for (int k = 0; k < cells[i].corners.Count; k++) { Vector2 p = cells[i].corners[k]; float top = Mathf.Max(Crest(p.x), -buried) + 0.05f; if (p.y > top) cells[i].corners[k] = new Vector2(p.x, Mathf.Lerp(p.y, top, 0.85f)); }
            Support(false); dirty = true; Rebuild();
        }

        private float Ground(float x) => Mathf.Lerp(ground.x, ground.y, x / width + 0.5f);
        private float Noise(float x, float y) => Mathf.PerlinNoise(x + seed * 7.31f, y + seed * 3.17f) * 2f - 1f;
        /// <summary>바위벽의 윗선: 양 끝으로 낮아지고 들쭉날쭉하다.</summary>
        private float Crest(float x) { float u = Mathf.Abs(x) / (width * 0.5f); return height * Mathf.Lerp(1f, Mathf.Pow(Mathf.Clamp01(1f - u * u * 1.16f), 0.42f) * (0.86f + 0.26f * Noise(x * 0.9f, 0f) + 0.07f * Noise(x * 3.3f, 9f)) - 0.45f * Mathf.Pow(u, 6f), rugged); }
        /// <summary>벽면 위 한 점의 두께 절반. 이웃 조각이 같은 값을 쓰므로 틈이 없다.</summary>
        private float Deep(Vector2 p, int face)
        {
            float u = Mathf.Clamp01(Mathf.Abs(p.x) / (width * 0.5f)), v = Mathf.Clamp01(p.y / height), slim = Mathf.Lerp(1f, (1.55f - 0.75f * v) * (1f - 0.45f * u * u) * Mathf.Lerp(0.30f, 1f, Mathf.SmoothStep(0f, 1f, (Crest(p.x) + 0.25f - p.y) / 0.75f)), rugged); return thick * 0.5f * slim * (1f + rugged * (0.55f * Noise(p.x * 1.1f + face * 31f, p.y * 1.1f) + 0.32f * Noise(p.x * 3.1f + face * 17f, p.y * 3.1f)));
        }
        private Vector3 Front(Vector2 p) => new Vector3(p.x, p.y, -Deep(p, 0)); private Vector3 Back(Vector2 p) => new Vector3(p.x, p.y, Deep(p, 1));

        // ---------- 메시 ----------
        private bool Alive(int i) => i >= 0 && alive[i];
        private void Shape(int i, Vector2 zero, Func<int, bool> with)
        {
            Shards.Cell c = cells[i]; Vector3 o = zero; Vector3 fm = Front(c.mid) - o, bm = Back(c.mid) - o; const float k = 0.5f; Vector2 um = c.mid * k; int n = c.corners.Count;
            for (int e = 0; e < n; e++)
            {
                Vector2 a = c.corners[e], b = c.corners[(e + 1) % n]; if ((a - b).sqrMagnitude < 1e-8f) continue; Vector3 fa = Front(a) - o, fb = Front(b) - o, ba = Back(a) - o, bb = Back(b) - o;
                build.Triangle(fm, fb, fa, um, b * k, a * k, 0); build.Triangle(bm, ba, bb, um, a * k, b * k, 0); if (with(c.side[e])) continue; int s = c.side[e] < 0 ? 0 : 1; // 이웃이 있던 면은 속살
                // 끊긴 면은 가운데를 들쭉날쭉하게 꺾는다
                Vector2 m = (a + b) * 0.5f; float rough = s == 1 ? (Noise(m.x * 9f, m.y * 9f) * 0.05f) : 0f; Vector3 away = new Vector3(b.y - a.y, a.x - b.x, 0f).normalized * rough, mid = (fa + fb + ba + bb) * 0.25f + away; float len = (a - b).magnitude; Vector2 u0 = new Vector2(a.x + a.y * 0.7f, a.x * 0.3f) * k, u1 = u0 + Vector2.right * len * k, up = Vector2.up * (fa - ba).magnitude * k;
                build.Triangle(mid, fa, fb, (u0 + u1 + up) * 0.5f, u0, u1, s); build.Triangle(mid, fb, bb, (u0 + u1 + up) * 0.5f, u1, u1 + up, s); build.Triangle(mid, bb, ba, (u0 + u1 + up) * 0.5f, u1 + up, u0 + up, s); build.Triangle(mid, ba, fa, (u0 + u1 + up) * 0.5f, u0 + up, u0, s);
            }
        }

        private void Rebuild()
        {
            if (!dirty) return; dirty = false; if (mesh == null) mesh = new Mesh { name = "BreakWall", hideFlags = HideFlags.DontSave }; build.Clear(); Standing = 0; for (int i = 0; i < cells.Length; i++) if (alive[i]) { Standing++; Shape(i, Vector2.zero, Alive); }
            build.Fill(mesh); GetComponent<MeshFilter>().sharedMesh = mesh; if (solid == null) solid = GetComponent<MeshCollider>(); solid.sharedMesh = null; solid.enabled = Standing > 0; if (Standing > 0) solid.sharedMesh = mesh; if (skin != null) GetComponent<MeshRenderer>().sharedMaterials = new[] { skin, core != null ? core : skin };
        }

        // ---------- 맞기 ----------
        public void TakeDamage(in DamageInfo hit)
        {
            if (hit.amount <= 0f || Standing == 0) return; Vector3 local = transform.InverseTransformPoint(hit.point); Vector2 at = local; Vector3 way = hit.direction.sqrMagnitude > 0.01f ? hit.direction.normalized : -transform.forward; int broke = 0;
            if (hit.type == DamageType.Blast)
            {
                float reach = Mathf.Clamp(1.1f * Mathf.Sqrt(hit.amount / 60f), 0.5f, 3.5f); for (int i = 0; i < cells.Length; i++) { if (!alive[i]) continue; float d = Vector2.Distance(cells[i].mid, at); if (d > reach) continue; hurt[i] += hit.amount * 2.2f * (1f - d / reach); if (hurt[i] >= toughness) { Crumble(i, (transform.TransformPoint(Middle(i)) - hit.point).normalized * 0.6f + way * 0.6f, 1.6f); broke++; } }
            }
            else
            {
                int i = Nearest(at); if (i < 0) return; float k = hit.type == DamageType.Pierce ? 1f : 0.35f; hurt[i] += hit.amount * k; for (int e = 0; e < cells[i].side.Count; e++) { int o = cells[i].side[e]; if (Alive(o)) hurt[o] += hit.amount * k * 0.18f; } // 금은 이웃으로도 번진다
                if (hurt[i] >= toughness) { Crumble(i, way, 1f); broke++; }
            }
            if (broke > 0) Settle(broke, hit.point);
        }

        private Vector3 Middle(int i) => new Vector3(cells[i].mid.x, cells[i].mid.y, 0f);
        private int Nearest(Vector2 at) { int best = -1; float near = 0.8f; for (int i = 0; i < cells.Length; i++) if (alive[i]) { float d = (cells[i].seed - at).sqrMagnitude; if (d < near) { near = d; best = i; } } return best; }

        /// <summary>조각 하나를 더 잘게 쪼개 흩뿌린다.</summary>
        private void Crumble(int i, Vector3 way, float push)
        {
            alive[i] = false; dirty = true; Vector3 at = transform.TransformPoint(Middle(i)); Shards.Cell c = cells[i]; var dice = new System.Random(seed * 1000 + i); var seeds = new List<Vector2>(); int n = Rubble.Room > 40 ? 4 : 2; for (int k = 0; k < n; k++) seeds.Add(Vector2.Lerp(c.mid, c.corners[dice.Next(c.corners.Count)], 0.25f + 0.4f * (float)dice.NextDouble()));
            foreach (Shards.Cell bit in Shards.Split(c.corners, seeds))
            {
                if (bit.area < 0.004f || bit.corners.Count < 3) continue; float z = thick * 0.5f * (float)(dice.NextDouble() - 0.5); Mesh m = Bit(bit, 0.55f + 0.4f * (float)dice.NextDouble(), z); Vector3 spot = transform.TransformPoint(new Vector3(bit.mid.x, bit.mid.y, z)); Vector3 v = way * (push * UnityEngine.Random.Range(0.8f, 2.6f)) + UnityEngine.Random.insideUnitSphere * (0.9f * push) + Vector3.up * 0.4f; Rubble r = Rubble.Add(m, spot, transform.rotation, skin, core, bit.area * thick * 1800f, v, true); if (solid != null) Physics.IgnoreCollision(r.GetComponent<Collider>(), solid); // 구멍에 끼지 않는다
            }
            Fx.Puff(at, way * 0.6f + Vector3.up * 0.3f, 0.35f, 1.3f, new Color(dust.r, dust.g, dust.b, 0.75f)); Fx.Impact(at, way, SurfaceKind.Rock, 1.4f);
        }

        private Mesh Bit(Shards.Cell bit, float full, float z)
        {
            var b = new Shards.Builder(); float d = thick * 0.5f * full; int n = bit.corners.Count; Vector2 o = bit.mid; Vector3 F(Vector2 p, float s) { Vector2 q = p - o; float shy = .9f - (s > 0f ? .34f : .10f) * Mathf.PerlinNoise(p.x * 9f + 3f * s, p.y * 9f + seed); return new Vector3(q.x * shy, q.y * shy, s * d * (0.75f + 0.35f * Mathf.PerlinNoise(p.x * 5f + s, p.y * 5f))); }
            for (int e = 0; e < n; e++)
            {
                Vector2 a2 = bit.corners[e], b2 = bit.corners[(e + 1) % n]; Vector3 fa = F(a2, -1), fb = F(b2, -1), ba = F(a2, 1), bb = F(b2, 1), fm = new Vector3(0, 0, -d * 1.1f), bm = new Vector3(0, 0, d * 1.1f); b.Triangle(fm, fb, fa, o * .5f, b2 * .5f, a2 * .5f, 0); b.Triangle(bm, ba, bb, o * .5f, a2 * .5f, b2 * .5f, 1); float along = (a2 - b2).magnitude * .5f; Vector2 q0 = a2 * .5f, q1 = q0 + Vector2.right * along, deep = Vector2.up * d; Vector3 cm = (fa + fb + ba + bb) * .25f * (1f + .18f * (Mathf.PerlinNoise(a2.x * 7f, b2.y * 7f) - .35f)); Vector2 qm = (q0 + q1 + deep) * .5f; b.Triangle(cm, fa, fb, qm, q0, q1, 1); b.Triangle(cm, fb, bb, qm, q1, q1 + deep, 1); b.Triangle(cm, bb, ba, qm, q1 + deep, q0 + deep, 1); b.Triangle(cm, ba, fa, qm, q0 + deep, q0, 1);
            }
            var m = new Mesh { name = "Bit" }; b.Fill(m); return m;
        }

        // ---------- 버티기 ----------
        private void Settle(int broke, Vector3 at) { Support(true); Rebuild(); Broke?.Invoke(at, broke); if (Sound.Ready) Sound.Play("impact/rock", at, Mathf.Clamp(0.7f + broke * 0.12f, 0.7f, 1.6f), broke > 3 ? 0.55f : 0.75f); }

        /// <summary>땅에서부터 이어진 조각을 찾고, 떠 버린 덩이를 떨어뜨리고, 무게를 잰다.</summary>
        private void Support(bool fall)
        {
            int n = cells.Length; order.Clear(); for (int i = 0; i < n; i++) { step[i] = -1; load[i] = 1f; if (alive[i] && foot[i]) { step[i] = 0; order.Add(i); } }
            for (int k = 0; k < order.Count; k++) foreach (int o in cells[order[k]].side) if (Alive(o) && step[o] < 0) { step[o] = step[order[k]] + 1; order.Add(o); }
            if (!fall) { for (int i = 0; i < n; i++) if (alive[i] && step[i] < 0) alive[i] = false; return; }
            for (int i = 0; i < n; i++) if (alive[i] && step[i] < 0) Drop(i);
            straining = false;
            for (int k = order.Count - 1; k >= 0; k--) // 먼 조각부터 무게를 아래 이웃에게 고루 넘긴다
            {
                int i = order[k]; if (step[i] == 0) continue; int under = 0; foreach (int o in cells[i].side) if (Alive(o) && step[o] == step[i] - 1) under++; foreach (int o in cells[i].side) if (Alive(o) && step[o] == step[i] - 1) load[o] += load[i] / Mathf.Max(1, under);
            }
            foreach (int i in order) { bool over = load[i] > bearing && cells[i].mid.y > Ground(cells[i].mid.x); if (!over) { breakAt[i] = 0f; continue; } if (breakAt[i] <= 0f) breakAt[i] = Time.time + UnityEngine.Random.Range(0.25f, 0.6f); straining = true; }
        }

        private void Drop(int from)
        {
            var part = new List<int> { from }; alive[from] = false; for (int k = 0; k < part.Count; k++) foreach (int o in cells[part[k]].side) if (Alive(o) && step[o] < 0) { alive[o] = false; part.Add(o); } dirty = true;
            var inside = new HashSet<int>(part); Vector2 mid = Vector2.zero; float area = 0f; foreach (int i in part) { mid += cells[i].mid * cells[i].area; area += cells[i].area; } mid /= Mathf.Max(0.001f, area); if (part.Count < 3) { foreach (int i in part) Crumble(i, Vector3.down, 0.5f); return; }
            build.Clear(); foreach (int i in part) Shape(i, mid, inside.Contains); var m = new Mesh { name = "Fall" }; build.Fill(m); Falls++; var bits = new List<(Mesh, Vector3)>(); foreach (int i in part) bits.Add((Bit(cells[i], 0.9f, 0f), (Vector3)(cells[i].mid - mid)));
            Vector3 at = transform.TransformPoint(mid); Vector3 lean = transform.forward * ((seed & 1) == 0 ? 0.35f : -0.35f); Rubble.Add(m, at, transform.rotation, skin, core, area * thick * 1800f, lean, false, bits, dust); if (Sound.Ready) Sound.Play("impact/collapse", at, Mathf.Clamp(0.5f + part.Count * 0.03f, 0.5f, 1.2f), part.Count > 12 ? 0.85f : 1.1f);
        }

        private void Update()
        {
            if (!straining) return; float now = Time.time; int broke = 0; Vector3 at = default; for (int i = 0; i < cells.Length; i++) if (alive[i] && breakAt[i] > 0f && now >= breakAt[i]) { at = transform.TransformPoint(Middle(i)); Crumble(i, transform.forward * UnityEngine.Random.Range(-1f, 1f), 0.8f); breakAt[i] = 0f; broke++; }
            if (broke > 0) Settle(broke, at);
        }
    }
}
