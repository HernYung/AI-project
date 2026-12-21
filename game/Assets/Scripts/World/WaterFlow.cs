using UnityEngine;

namespace RPG.World
{
    /// <summary>물 표면의 노멀 맵을 흘려 물결처럼 보이게 한다.</summary>
    [RequireComponent(typeof(Renderer))]
    public class WaterFlow : MonoBehaviour
    {
        [Tooltip("초당 텍스처 이동량(UV)")]
        public Vector2 speed = new Vector2(0f, 0.05f);

        private static readonly int BumpMapSt = Shader.PropertyToID("_BaseMap_ST");
        private Renderer target;
        private MaterialPropertyBlock block;
        private Vector4 st;

        private void Awake()
        {
            target = GetComponent<Renderer>();
            block = new MaterialPropertyBlock();
            st = target.sharedMaterial.GetVector(BumpMapSt);
        }

        private void Update()
        {
            st.z = Mathf.Repeat(Time.time * speed.x, 1f);
            st.w = Mathf.Repeat(Time.time * speed.y, 1f);
            block.SetVector(BumpMapSt, st);
            target.SetPropertyBlock(block);
        }
    }
}
