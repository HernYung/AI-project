using RPG.Creatures;
using RPG.Effects;
using RPG.Player;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>플레이어 발소리. 걸은 거리로 박자를 세고, 발밑의 재질로 소리를 고른다. 빠르게 떨어졌으면 착지 소리.</summary>
    public class Footsteps : MonoBehaviour
    {
        private const float WalkStride = 1.55f, RunStride = 2.35f, WalkSpeed = 4.5f, LandSpeed = 3f;
        // 지형 레이어 차례(RegionBuilder.Layers): 흙, 모래, 바위, 눈, 자갈, 오염된 땅, 그을음, 풀
        private static readonly int[] layerKind = { 0, 0, 1, 0, 1, 0, 0, 2 };
        private static readonly string[] walk = { "step/sand_walk", "step/rock_walk", "step/grass_walk", "step/metal_walk" }, run = { "step/sand_run", "step/rock_run", "step/grass_run", "step/metal_run" }, land = { "step/sand_land", "step/rock_land", "step/grass_land", "step/metal_land" };

        private FirstPersonController body;
        private float walked, fall, nextFind;
        private bool wasGrounded = true;

        private void Update()
        {
            if (body == null) { if (Time.time < nextFind) return; nextFind = Time.time + 1f; body = FindFirstObjectByType<FirstPersonController>(); return; }
            if (!body.isActiveAndEnabled) { wasGrounded = true; fall = 0f; return; } // 차에 탄 동안
            Vector3 v = body.Velocity; if (!body.IsGrounded) { fall = Mathf.Max(fall, -v.y); wasGrounded = false; return; }
            if (!wasGrounded) { wasGrounded = true; if (fall > LandSpeed) { Step(land, Mathf.Clamp(fall / 7f, 0.6f, 1.3f)); walked = 0f; } fall = 0f; }
            v.y = 0f; float speed = v.magnitude; if (speed < 0.4f) { walked = WalkStride * 0.6f; return; } // 멈췄다 걸으면 첫 발이 빨리 난다
            bool plated = RPG.FirstPerson.PowerSuit.Worn, fast = speed > RPG.FirstPerson.PowerSuit.RunAt; float runs = plated ? 1.95f : RunStride, walks = plated ? 1.62f : WalkStride; /* 강화복은 다리가 길어 발이 드물게 닿는다. PlayerBody의 박자와 맞춘 값 */ float pace = Mathf.Clamp01(speed / WalkSpeed); walked += speed * Time.deltaTime; if (walked < (fast ? runs : walks * Mathf.Lerp(0.6f, 1f, pace))) return;
            walked = 0f; Step(fast ? run : walk, fast ? 1f : Mathf.Lerp(0.55f, 1f, pace));
        }

        private void Step(string[] set, float gain)
        {
            if (Physics.Raycast(body.transform.position + Vector3.up * 0.5f, Vector3.down, out RaycastHit hit, 1.2f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { bool heavy = RPG.FirstPerson.PowerSuit.Worn; Sound.Play(set[Ground(hit)], hit.point, heavy ? gain * 1.3f : gain, heavy ? 0.72f : 1f); if (heavy) Sound.Play(land[3], hit.point, gain * 0.35f, 0.6f); }
        }

        /// <summary>0 모래·흙, 1 바위, 2 풀, 3 쇠.</summary>
        public static int Ground(in RaycastHit hit)
        {
            if (hit.collider is TerrainCollider tc && tc.TryGetComponent(out Terrain t))
            {
                TerrainData d = t.terrainData; if (d.alphamapLayers == 0) return 0; Vector3 p = hit.point - t.transform.position; int w = d.alphamapWidth, h = d.alphamapHeight;
                float[,,] a = d.GetAlphamaps(Mathf.Clamp((int)(p.x / d.size.x * w), 0, w - 1), Mathf.Clamp((int)(p.z / d.size.z * h), 0, h - 1), 1, 1); // 한 걸음에 한 번 작은 배열 하나
                int best = 0; for (int k = 1; k < a.GetLength(2); k++) if (a[0, 0, k] > a[0, 0, best]) best = k; return best < layerKind.Length ? layerKind[best] : 0;
            }
            switch (Surfaces.Of(hit.collider)) { case SurfaceKind.Metal: return 3; case SurfaceKind.Rock: case SurfaceKind.Wood: return 1; default: return 0; }
        }
    }
}
