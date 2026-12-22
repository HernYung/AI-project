using RPG.Core;
using UnityEngine;

namespace RPG.World
{
    /// <summary>위층과 함교를 잇는 승강기. 탄 사람을 함께 옮기고, 내려가는 바닥 밑에 사람이 있으면 멈춘다. 바닥이 함교에 없을 때는 난간이 올라와 승강로를 막는다.</summary>
    public class ShipLift : MonoBehaviour, ISaved
    {
        public Transform gate;
        [Tooltip("아래층에 섰을 때의 로컬 높이")] public float lowHeight;
        public float speed = 1.8f;
        [SerializeField, HideInInspector] private float topHeight, gateHeight;
        private const float GateDrop = 1.15f;
        private static readonly Collider[] hits = new Collider[128];
        private bool wantLow;

        public bool Moving { get; private set; }
        public bool AtTop => !Moving && !wantLow;
        public void CaptureHome() { topHeight = transform.localPosition.y; gateHeight = gate.localPosition.y; SetHeight(topHeight); }
        public void Toggle() { if (!Moving) wantLow = !wantLow; }
        public void Call(bool low) { if (!Moving) wantLow = low; }
        private void Update() => Tick(Time.deltaTime);
        [System.Serializable] private struct Saved { public bool low; public float height; }
        public string Capture() => JsonUtility.ToJson(new Saved { low = wantLow, height = transform.localPosition.y });
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); wantLow = s.low; SetHeight(s.height); }

        private static CharacterController Find(Vector3 center, Vector3 half, Quaternion rot)
        {
            int n = Physics.OverlapBoxNonAlloc(center, half, hits, rot, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) if (hits[i] is CharacterController c) return c;
            return null;
        }

        public void Tick(float dt)
        {
            float y = transform.localPosition.y, to = Mathf.MoveTowards(y, wantLow ? lowHeight : topHeight, speed * dt);
            Moving = to != y; if (!Moving) return;
            Vector3 up = transform.up; CharacterController rider = Find(transform.position + up * 1f, new Vector3(0.98f, 0.95f, 0.98f), transform.rotation);
            if (to < y && Find(transform.position - up * 1.1f, new Vector3(0.95f, 0.85f, 0.95f), transform.rotation) is CharacterController under && under != rider) return;
            if (to > y && rider != null) rider.Move(up * (to - y));
            SetHeight(to); Physics.SyncTransforms(); // 바닥이 물리에도 바로 옮겨져야 탄 사람이 뜨지 않는다
            if (to < y && rider != null) rider.Move(up * (to - y));
        }

        private void SetHeight(float y)
        {
            Vector3 p = transform.localPosition; p.y = y; transform.localPosition = p;
            Vector3 g = gate.localPosition; g.y = gateHeight - GateDrop * Mathf.Clamp01(1f - (topHeight - y) / 0.6f); gate.localPosition = g;
        }
    }
}
