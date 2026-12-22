using UnityEngine;

namespace RPG.World
{
    /// <summary>실내 미닫이문. 사람이 다가오면 문짝 둘이 벽 속으로 들어간다.</summary>
    public class ShipDoor : MonoBehaviour
    {
        public Transform left, right;
        public float reach = 2.1f, seconds = 0.45f;
        private const float Travel = 0.76f;
        private static readonly Collider[] hits = new Collider[256]; // 방 안의 물건까지 다 걸리므로 넉넉하게. 모자라면 사람을 놓친다
        private float nextLook; private bool near;
        public float Phase { get; private set; }

        private void Update()
        {
            if (Time.time >= nextLook)
            {
                nextLook = Time.time + 0.12f; near = false;
                int n = Physics.OverlapSphereNonAlloc(transform.position + Vector3.up, reach, hits, ~0, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < n && !near; i++) near = hits[i] is CharacterController;
            }
            float p = Mathf.MoveTowards(Phase, near ? 1f : 0f, Time.deltaTime / seconds);
            if (p != Phase) SetPose(p);
        }

        public void SetPose(float phase)
        {
            Phase = phase; float x = Travel * Mathf.SmoothStep(0f, 1f, phase);
            right.localPosition = new Vector3(-x, 0f, 0f); left.localPosition = new Vector3(x, 0f, 0f);
        }
    }
}
