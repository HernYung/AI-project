using System.Collections.Generic;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 추락 현장의 작은 돌 수만 개를 GPU 인스턴싱으로 그린다. 게임 오브젝트도 충돌체도 없다(발에 걸리지 않는 크기).
    /// 땅을 칸으로 나눠, 보이는 칸만 그린다. 가까운 칸은 본모습, 멀면 면을 줄인 모양, 더 멀면 그리지 않는다. 작은 돌이 먼저 사라진다.
    /// 자리는 RegionBuilder가 stones.bin에서 만든 stones.bytes: 돌마다 float 다섯(x, y, z, 반지름, 도).
    /// </summary>
    public class StoneField : MonoBehaviour
    {
        [System.Serializable] public struct Kind { public Mesh near, mid, far; public Material material; }
        public TextAsset data; public Kind[] kinds;
        [Tooltip("본모습, 줄인 모양을 쓰는 거리(m)")] public float near = 9f, mid = 26f;
        [Tooltip("반지름 1m당 보이는 거리(m)와 그 아래위 한도")] public float reach = 700f, least = 34f, most = 130f;
        private const float Cell = 16f; private const int Batch = 1000;

        private class Block { public int kind; public float far; public Bounds box; public Matrix4x4[] at; }
        private readonly List<Block> blocks = new List<Block>(); private readonly Plane[] planes = new Plane[6]; private Camera eye;
        /// <summary>이번 프레임에 그린 돌의 수(점검용).</summary>
        public int Drawn { get; private set; }
        public int Total { get; private set; }

        private void OnEnable()
        {
            blocks.Clear(); Total = 0; if (data == null || kinds == null || kinds.Length == 0) return; byte[] raw = data.bytes; var f = new float[raw.Length / 4]; System.Buffer.BlockCopy(raw, 0, f, 0, f.Length * 4);
            var groups = new Dictionary<(int, int, int, int), List<Matrix4x4>>();
            for (int i = 0; i + 4 < f.Length; i += 5)
            {
                float s = f[i + 3]; var key = (Mathf.FloorToInt(f[i] / Cell), Mathf.FloorToInt(f[i + 2] / Cell), i / 5 % kinds.Length, s < .06f ? 0 : s < .11f ? 1 : 2); if (!groups.TryGetValue(key, out var list)) groups[key] = list = new List<Matrix4x4>();
                list.Add(Matrix4x4.TRS(new Vector3(f[i], f[i + 1], f[i + 2]), Quaternion.Euler(0f, f[i + 4], 0f), Vector3.one * s)); Total++;
            }
            foreach (var g in groups)
                for (int from = 0; from < g.Value.Count; from += Batch)
                {
                    Matrix4x4[] at = g.Value.GetRange(from, Mathf.Min(Batch, g.Value.Count - from)).ToArray(); var box = new Bounds(at[0].GetPosition(), Vector3.zero); foreach (Matrix4x4 m in at) box.Encapsulate(m.GetPosition()); box.Expand(1f);
                    blocks.Add(new Block { kind = g.Key.Item3, far = Mathf.Clamp(new[] { .05f, .085f, .18f }[g.Key.Item4] * reach, least, most), box = box, at = at });
                }
        }

        private void LateUpdate()
        {
            Drawn = 0; if (eye == null || !eye.isActiveAndEnabled) eye = Camera.main; if (eye == null) return; Vector3 p = eye.transform.position; GeometryUtility.CalculateFrustumPlanes(eye, planes);
            foreach (Block b in blocks)
            {
                float d = Mathf.Sqrt(b.box.SqrDistance(p)); if (d > b.far) continue; Bounds seen = b.box; if (d < 12f) seen.Expand(6f); if (!GeometryUtility.TestPlanesAABB(planes, seen)) continue;
                Kind k = kinds[b.kind]; Mesh mesh = d < near ? k.near : d < mid ? k.mid : k.far;
                Graphics.RenderMeshInstanced(new RenderParams(k.material) { worldBounds = b.box, receiveShadows = true, shadowCastingMode = d < mid ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.Off, layer = gameObject.layer }, mesh, 0, b.at); Drawn += b.at.Length;
            }
        }
    }
}
