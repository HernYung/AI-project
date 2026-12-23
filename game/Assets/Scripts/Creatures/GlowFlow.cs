using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>몸의 빛 줄을 따라 밝은 마디가 흐른다(지휘체의 머리 갑각). 빛 재질의 그림을 U 방향으로 민다.</summary>
    public class GlowFlow : MonoBehaviour
    {
        public Renderer skin;
        public int[] slots;
        [Tooltip("초당 U 이동. 양수면 줄의 처음에서 끝으로")] public float speed = 0.35f;

        private static readonly int BaseSt = Shader.PropertyToID("_BaseMap_ST");
        private MaterialPropertyBlock block;

        private void LateUpdate()
        {
            if (!skin.isVisible) return; block ??= new MaterialPropertyBlock(); var st = new Vector4(1f, 1f, -Mathf.Repeat(Time.time * speed, 1f), 0f);
            foreach (int i in slots) { skin.GetPropertyBlock(block, i); block.SetVector(BaseSt, st); skin.SetPropertyBlock(block, i); }
        }
    }
}
