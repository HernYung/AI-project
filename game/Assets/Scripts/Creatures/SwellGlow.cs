using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>부풀면 빛나는 살(apex의 목주머니): 뼈의 크기가 from에서 to로 커질수록 그 재질 자리만 밝아진다.</summary>
    public class SwellGlow : MonoBehaviour
    {
        public Transform bone;
        public Renderer skin;
        public int slot;
        public float from = 1.2f, to = 1.9f;
        [Tooltip("다 부풀었을 때의 세기")] public float power = 5f;

        /// <summary>지금 밝기 0~1.</summary>
        public float Now { get; private set; }
        private static readonly int EmissionId = Shader.PropertyToID("_EmissionColor");
        private MaterialPropertyBlock block;

        private void LateUpdate()
        {
            if (!skin.isVisible) return; float next = Mathf.InverseLerp(from, to, bone.localScale.x); if (Mathf.Abs(next - Now) < 0.004f) return; Now = next; block ??= new MaterialPropertyBlock();
            skin.GetPropertyBlock(block, slot); block.SetColor(EmissionId, Color.white * (0.02f + power * Now * Now)); skin.SetPropertyBlock(block, slot);
        }
    }
}
