using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 배가 눌러 놓은 땅. 배를 깔고 누운 동안은 방 바닥 밑으로 깊이 파인 땅(lying)이고, 배가 몸을 떼면 가장자리 흙이 무너져 내려 완만한 자국(standing)이 된다. 다시 앉으면 거꾸로 간다.
    /// 배의 일어선 정도만 따르므로 따로 저장할 것이 없다. 지형은 시작할 때 만든 사본만 고친다: 원본을 고치면 에디터에서 일어선 땅이 그대로 저장되고, 새로 시작할 때 땅이 배 안으로 솟는다.
    /// </summary>
    public class HullPrint : MonoBehaviour
    {
        public ShipController ship; public Terrain land; public int x0, z0, width;
        [HideInInspector] public float[] lying, standing;
        private float shown; private float[,] now; private TerrainData own;

        private void Awake()
        {
            if (land == null) return; own = Instantiate(land.terrainData); land.terrainData = own; if (land.TryGetComponent(out TerrainCollider c)) c.terrainData = own;
        }

        private void LateUpdate()
        {
            if (ship == null || own == null) return;
            float u = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(Mathf.Lerp(ShipController.Touch, ShipController.PushEnd, .4f), ShipController.PushEnd, ship.Gear)); bool end = u == 0f || u == 1f;
            if (u != shown && (end || Mathf.Abs(u - shown) > .02f)) Show(u, end);
        }

        /// <summary>u = 0 누운 자리, 1 일어선 자리.</summary>
        public void Show(float u, bool settle)
        {
            shown = u; now ??= new float[width, width]; for (int z = 0, k = 0; z < width; z++) for (int x = 0; x < width; x++, k++) now[z, x] = Mathf.Lerp(lying[k], standing[k], u);
            own.SetHeightsDelayLOD(x0, z0, now); if (settle) own.SyncHeightmap();
        }

        private void OnDestroy() { if (own != null) Destroy(own); }
    }
}
