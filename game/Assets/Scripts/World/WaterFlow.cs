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

        private static readonly System.Collections.Generic.List<WaterFlow> all = new System.Collections.Generic.List<WaterFlow>();
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => all.Clear();
        private void OnEnable() => all.Add(this);
        private void OnDisable() => all.Remove(this);

        /// <summary>그 자리에 고인 물(평평한 물판)의 높이. 비탈진 강은 세지 않는다. 물은 콜라이더가 없다.</summary>
        public static bool Still(float x, float z, out float y)
        {
            y = float.MinValue; foreach (WaterFlow w in all) { if (w.target == null) continue; Bounds b = w.target.bounds; if (b.size.y < 0.5f && x > b.min.x && x < b.max.x && z > b.min.z && z < b.max.z) y = Mathf.Max(y, b.max.y); }
            return y > float.MinValue;
        }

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
