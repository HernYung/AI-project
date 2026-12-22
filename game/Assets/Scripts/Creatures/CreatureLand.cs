using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>지역의 땅 정보: 깊은 물(건너지 않는다)과 안전한 둘레(배 근처. 화나지 않은 야생은 들어오지 않는다). CreaturePlacer가 채운다. 장면에 없으면 모두 마른 땅이다.</summary>
    public class CreatureLand : MonoBehaviour
    {
        private static CreatureLand one;
        public Vector2 corner;
        [Tooltip("칸 한 변(m)")] public float cell = 2f;
        [Tooltip("한 줄의 칸 수")] public int size;
        [Tooltip("깊은 물이면 1인 비트")] [HideInInspector] public byte[] deep = System.Array.Empty<byte>();
        public Vector3 safe; public float safeRadius;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => one = null;
        private void OnEnable() => one = this;
        private void OnDisable() { if (one == this) one = null; }

        public void SetDeep(int x, int z) { if (x < 0 || z < 0 || x >= size || z >= size) return; int i = z * size + x; deep[i >> 3] |= (byte)(1 << (i & 7)); }

        /// <summary>깊은 물인가.</summary>
        public static bool Deep(Vector3 at)
        {
            if (one == null || one.size == 0) return false; int x = Mathf.FloorToInt((at.x - one.corner.x) / one.cell), z = Mathf.FloorToInt((at.z - one.corner.y) / one.cell);
            if (x < 0 || z < 0 || x >= one.size || z >= one.size) return false; int i = z * one.size + x; return (one.deep[i >> 3] & 1 << (i & 7)) != 0;
        }

        /// <summary>안전한 둘레인가.</summary>
        public static bool Safe(Vector3 at) { if (one == null) return false; at -= one.safe; at.y = 0f; return at.sqrMagnitude < one.safeRadius * one.safeRadius; }
    }
}
