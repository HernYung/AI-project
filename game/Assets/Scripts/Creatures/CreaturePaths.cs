using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 길찾기: 플레이어 둘레 96m를 1m 칸으로 살피고, 플레이어에게서 바깥으로 거리를 퍼뜨린다. 쫓는 것은 모두 그 거리 하나를 함께 내려간다(마리마다 길을 찾지 않는다).
    /// NavMesh로 하지 않은 까닭: 2km 지형을 몸 크기마다 구워야 하고, 문·내려앉는 모듈·부서지는 벽마다 다시 구워야 한다. 여기서는 칸을 계속 다시 살피므로 저절로 따라간다.
    /// 처음 물을 때 생기고, 묻는 것이 없으면 쉰다. 프레임마다 정한 만큼만 일하고 할당하지 않는다.
    /// </summary>
    public class CreaturePaths : MonoBehaviour
    {
        /// <summary>몸 크기 갈래. 부수는 것은 부서지는 벽을 비싼 길로 친다.</summary>
        private enum Size { Small, Medium, Large, Breaker }
        private const int N = 96, Cells = N * N, Shift = 8, Far = int.MaxValue, Limit = 120000;
        private const byte Unknown = 0, Open = 1, Shut = 2, Breakable = 3;

        private class Field { public int[] cost = new int[Cells], work = new int[Cells]; public int ox, oz, wx, wz; public bool ready; public float wanted, madeAt = -9f;
            public int Cost(int x, int z) => x < ox || z < oz || x >= ox + N || z >= oz + N ? Far : cost[At(x, z)]; }

        private static readonly Unity.Profiling.ProfilerMarker Pathing = new Unity.Profiling.ProfilerMarker("Creature.Paths");
        private static CreaturePaths one;
        private static readonly Collider[] touch = new Collider[4];
        private static readonly int[] stepX = { 1, -1, 0, 0, 1, 1, -1, -1 }, stepZ = { 0, 0, 1, -1, 1, -1, 1, -1 };
        private readonly float[] high = new float[Cells], tilt = new float[Cells];
        private readonly byte[] state = new byte[Cells], near = new byte[Cells], wide = new byte[Cells]; // near, wide = 한 칸, 두 칸 안의 막힌 칸 수
        private readonly int[] fresh = new int[Cells], heap = new int[Cells * 5];
        private readonly Field[] fields = { new Field(), new Field(), new Field(), new Field() };
        private int ox = int.MinValue, oz, freshAt, freshCount, heapCount, inner, outer, busy = -1;
        private Terrain ground;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => one = null;

        private static int Mod(int v) { v %= N; return v < 0 ? v + N : v; }
        private static int At(int x, int z) => Mod(z) * N + Mod(x);

        /// <summary>at에서 플레이어에게 가는 다음 자리. 곧장 가면 되거나 길을 모르면 false.</summary>
        public static bool Way(Vector3 at, CreatureData d, PlayerHealth prey, out Vector3 to)
        {
            to = default; PlayerHealth p = PlayerHealth.I; if (p == null || prey != p) return false; /* 길 지도는 방장 둘레에만 있다. 다른 사람에게는 곧장 간다 */ if (one == null) one = new GameObject("CreaturePaths").AddComponent<CreaturePaths>();
            Field f = one.fields[(int)(d.breaks ? Size.Breaker : d.radius <= 0.55f ? Size.Small : d.radius <= 1.1f ? Size.Medium : Size.Large)]; f.wanted = Time.time + 1.5f; if (!f.ready) return false;
            int x = Mathf.FloorToInt(at.x), z = Mathf.FloorToInt(at.z), here = f.Cost(x, z); if (here == Far && !Nearest(f, ref x, ref z, ref here) || Mathf.Abs(one.high[At(x, z)] - at.y) > 2.5f) return false;
            Vector3 flat = p.transform.position - at; flat.y = 0f; if (here < flat.magnitude * 11.5f + 18f) return false; // 돌아갈 것이 없다
            int hops = d.radius > 1.1f ? 4 : 3; for (int k = 0; k < hops; k++) { int bx = x, bz = z, best = here; for (int i = 0; i < 8; i++) { int c = f.Cost(x + stepX[i], z + stepZ[i]); if (c < best && !(i > 3 && (f.Cost(x + stepX[i], z) == Far || f.Cost(x, z + stepZ[i]) == Far))) { best = c; bx = x + stepX[i]; bz = z + stepZ[i]; } } if (best == here) break; x = bx; z = bz; here = best; }
            to = new Vector3(x + 0.5f, at.y, z + 0.5f); return true;
        }

        /// <summary>벽이 무너졌거나 문이 바뀌었다. 그 둘레를 먼저 다시 살핀다.</summary>
        public static void Touch(Vector3 at, float radius)
        {
            if (one == null) return; int r = Mathf.CeilToInt(radius), cx = Mathf.FloorToInt(at.x), cz = Mathf.FloorToInt(at.z);
            for (int z = cz - r; z <= cz + r; z++) for (int x = cx - r; x <= cx + r; x++) if (one.Inside(x, z)) one.Queue(x, z);
        }

        /// <summary>검사용: 이 자리가 막힌 칸인가.</summary>
        public static bool Closed(Vector3 at) => one != null && one.state[At(Mathf.FloorToInt(at.x), Mathf.FloorToInt(at.z))] >= Shut;

        private static bool Nearest(Field f, ref int x, ref int z, ref int cost)
        {
            int bx = x, bz = z; for (int r = 1; r <= 2 && cost == Far; r++) for (int dz = -r; dz <= r; dz++) for (int dx = -r; dx <= r; dx++) { int c = f.Cost(x + dx, z + dz); if (c < cost) { cost = c; bx = x + dx; bz = z + dz; } }
            x = bx; z = bz; return cost != Far;
        }

        private bool Inside(int x, int z) => x >= ox && z >= oz && x < ox + N && z < oz + N;
        private void Queue(int x, int z) { if (freshCount < Cells) fresh[(freshAt + freshCount++) % Cells] = (x - ox) | (z - oz) << 8; }

        private void Update()
        {
            PlayerHealth p = PlayerHealth.I; if (p == null) return; float now = Time.time; bool wanted = false; foreach (Field f in fields) wanted |= f.wanted > now; if (!wanted) return; using var _ = Pathing.Auto();
            Vector3 at = p.transform.position; Follow(Mathf.FloorToInt(at.x) - N / 2, Mathf.FloorToInt(at.z) - N / 2);
            int n = Mathf.Clamp(Mathf.RoundToInt(Time.deltaTime * 1000f), 2, 24);
            if (freshCount > 0) for (int i = 0; i < n * 3 && freshCount > 0; i++) { int c = fresh[freshAt]; freshAt = (freshAt + 1) % Cells; freshCount--; Look(ox + (c & 255), oz + (c >> 8), at.y); }
            else for (int i = 0; i < n; i++) // 가까운 32m는 2초에 한 번, 나머지는 천천히 되짚는다
                if ((i & 1) == 0) { inner = (inner + 1) % 1024; Look(ox + N / 2 - 16 + inner % 32, oz + N / 2 - 16 + inner / 32, at.y); } else { outer = (outer + 1) % Cells; Look(ox + outer % N, oz + outer / N, at.y); }
            if (busy < 0) { float oldest = now - 0.35f; for (int i = 0; i < fields.Length; i++) if (fields[i].wanted > now && fields[i].madeAt < oldest) { oldest = fields[i].madeAt; busy = i; } if (busy >= 0) Begin(fields[busy], at); }
            if (busy >= 0) Spread(fields[busy], (Size)busy, Mathf.Clamp(Mathf.RoundToInt(Time.deltaTime * 27000f), 60, 900), now);
        }

        /// <summary>창을 플레이어에게 맞춘다. 8m씩만 옮긴다. 새로 들어온 칸은 다시 살핀다.</summary>
        private void Follow(int x, int z)
        {
            bool all = ox == int.MinValue || Mathf.Abs(x - ox) >= N || Mathf.Abs(z - oz) >= N; if (!all && Mathf.Abs(x - ox) < Shift && Mathf.Abs(z - oz) < Shift) return;
            int px = ox, pz = oz; if (freshCount > 0 && !all) for (int k = 0; k < freshCount; k++) { int i = (freshAt + k) % Cells, c = fresh[i], cx = (c & 255) + px - x, cz = (c >> 8) + pz - z; fresh[i] = cx < 0 || cz < 0 || cx >= N || cz >= N ? 0 : cx | cz << 8; }
            if (all) { freshAt = freshCount = 0; System.Array.Clear(state, 0, Cells); System.Array.Clear(near, 0, Cells); System.Array.Clear(wide, 0, Cells); foreach (Field f in fields) f.ready = false; busy = -1; }
            ox = x; oz = z; for (int r = 0; r <= N / 2; r++) // 가운데부터
                for (int dz = -r; dz <= r; dz++) for (int dx = -r; dx <= r; dx += Mathf.Abs(dz) == r ? 1 : Mathf.Max(1, 2 * r))
                { int cx = x + N / 2 + dx, cz = z + N / 2 + dz; if (!Inside(cx, cz) || !all && cx >= px && cz >= pz && cx < px + N && cz < pz + N) continue; if (!all) Set(cx, cz, Unknown); Queue(cx, cz); }
        }

        private void Set(int x, int z, byte value)
        {
            int i = At(x, z), was = state[i] >= Shut ? 1 : 0, now = value >= Shut ? 1 : 0; state[i] = value; if (was == now) return; int add = now - was;
            for (int dz = -2; dz <= 2; dz++) for (int dx = -2; dx <= 2; dx++) { int k = At(x + dx, z + dz); wide[k] = (byte)(wide[k] + add); if (dx > -2 && dx < 2 && dz > -2 && dz < 2) near[k] = (byte)(near[k] + add); }
        }

        /// <summary>한 칸을 살핀다: 땅 높이, 기울기, 사람 키만 한 몸이 설 자리.</summary>
        private void Look(int x, int z, float level)
        {
            var at = new Vector3(x + 0.5f, level, z + 0.5f); float down = 14f; if (ground == null) ground = Terrain.activeTerrain;
            if (ground != null) { Vector3 g = at - ground.transform.position, size = ground.terrainData.size; if (g.x >= 0f && g.z >= 0f && g.x <= size.x && g.z <= size.z) { float t = ground.SampleHeight(at) + ground.transform.position.y; at.y = Mathf.Max(level, t); down = Mathf.Max(down, at.y - t + 1f); } }
            if (CreatureLand.Deep(at) || !CreatureWorld.Ground(at, 2.2f, down, out RaycastHit hit) || hit.normal.y < 0.5f) { Set(x, z, Shut); return; }
            int i = At(x, z); high[i] = hit.point.y; tilt[i] = Mathf.Sqrt(1f - hit.normal.y * hit.normal.y) / hit.normal.y; byte value = Open; Vector3 foot = new Vector3(at.x, hit.point.y, at.z);
            int n = Physics.OverlapCapsuleNonAlloc(foot + Vector3.up * 0.95f, foot + Vector3.up * 1.35f, 0.38f, touch, CreatureWorld.Solid, QueryTriggerInteraction.Ignore);
            for (int k = 0; k < n; k++) { if (CreatureWorld.IsPlayer(touch[k])) continue; if (!CanBreak(touch[k])) { value = Shut; break; } value = Breakable; }
            Set(x, z, value);
        }

        /// <summary>부서지는 물건인가. 군체의 것은 군체가 부수지 않는다.</summary>
        public static bool CanBreak(Collider c) { IDamageable t = c.GetComponentInParent<IDamageable>(); return t != null && !(t is Creature) && !(t is PlayerHealth) && !(t is RPG.Machines.Machine m && m.maxHealth <= 0f); }

        // ---------- 거리 퍼뜨리기 ----------
        private void Begin(Field f, Vector3 at)
        {
            System.Array.Fill(f.work, Far); f.wx = ox; f.wz = oz; heapCount = 0; int x = Mathf.FloorToInt(at.x), z = Mathf.FloorToInt(at.z); if (state[At(x, z)] < Shut) { Put(f, x, z, 0); return; }
            for (int dz = -2; dz <= 2; dz++) for (int dx = -2; dx <= 2; dx++) { int i = At(x + dx, z + dz); if (state[i] == Open && Mathf.Abs(high[i] - at.y) < 2.2f) Put(f, x + dx, z + dz, 20); } // 플레이어가 물건에 붙어 섰다
        }

        private void Put(Field f, int x, int z, int cost)
        {
            int i = At(x, z); if (cost >= f.work[i] || cost > Limit || heapCount >= heap.Length) return; f.work[i] = cost; int v = cost << 14 | i, k = heapCount++;
            while (k > 0) { int up = (k - 1) >> 1; if (heap[up] <= v) break; heap[k] = heap[up]; k = up; } heap[k] = v;
        }

        private int Take()
        {
            int top = heap[0], v = heap[--heapCount], k = 0;
            while (true) { int c = k * 2 + 1; if (c >= heapCount) break; if (c + 1 < heapCount && heap[c + 1] < heap[c]) c++; if (heap[c] >= v) break; heap[k] = heap[c]; k = c; } heap[k] = v; return top;
        }

        private void Spread(Field f, Size size, int most, float now)
        {
            float steep = size >= Size.Large ? 0.65f : size == Size.Medium ? 0.85f : 1f;
            for (int n = 0; n < most && heapCount > 0; n++)
            {
                int v = Take(), i = v & 16383, cost = v >> 14; if (cost > f.work[i]) continue; int x = f.wx + Mod(i % N - f.wx), z = f.wz + Mod(i / N - f.wz);
                for (int k = 0; k < 8; k++)
                {
                    int nx = x + stepX[k], nz = z + stepZ[k]; if (nx < f.wx || nz < f.wz || nx >= f.wx + N || nz >= f.wz + N) continue; int j = At(nx, nz), add = k < 4 ? 10 : 14; if (f.work[j] <= cost + add) continue;
                    if (k > 3 && (state[At(nx, z)] >= Shut || state[At(x, nz)] >= Shut)) continue; // 모서리를 깎지 않는다
                    byte s = state[j]; if (s == Shut || s == Breakable && size != Size.Breaker) continue; if (s == Unknown) add += 6;
                    else
                    {
                        if (s == Breakable) add += 60; else if (size == Size.Medium && near[j] > 0 || size == Size.Large && wide[j] > 0) continue; else if (near[j] > 0) add += size == Size.Breaker ? 40 : 4;
                        if (state[i] == Open) { float t = Mathf.Max(tilt[i], tilt[j]); if (t > steep || Mathf.Abs(high[i] - high[j]) > 0.5f + t * (k < 4 ? 1.15f : 1.63f)) continue; } // 턱과 절벽
                    }
                    Put(f, nx, nz, cost + add);
                }
            }
            if (heapCount > 0) return; (f.cost, f.work) = (f.work, f.cost); f.ox = f.wx; f.oz = f.wz; f.ready = true; f.madeAt = now; busy = -1;
        }
    }
}
