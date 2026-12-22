using System;
using UnityEngine;

namespace RPG.Effects
{
    /// <summary>레이저 울타리. 이 자리에서 reach까지 가로줄 여럿을 켠다. 무언가 가리면 거기서 끊기고 닿은 점이 달아오른다. 닿은 것은 Crossed로 알린다(피해·경보는 받는 쪽 일).</summary>
    public class LaserFence : MonoBehaviour
    {
        [Tooltip("반대편 기둥(이 물체 기준 위치)")] public Vector3 reach = new Vector3(3f, 0f, 0f);
        [Range(1, 12)] public int beams = 5;
        [Tooltip("맨 아래 줄 높이와 줄 사이(m)")] public float lowest = 0.25f, gap = 0.4f;
        public float width = 0.05f;
        [ColorUsage(false, true)] public Color color = new Color(3f, 0.12f, 0.06f);
        [Tooltip("켜져 있는가")] public bool live = true;

        /// <summary>누가 줄에 닿았다. 닿아 있는 동안 0.1초마다.</summary>
        public event Action<Collider, Vector3> Crossed;

        private readonly float[] cut = new float[12];
        private float nextLook, shown;

        private void Update()
        {
            shown = Mathf.MoveTowards(shown, live ? 1f : 0f, Time.deltaTime * 4f); if (shown <= 0f) return; Vector3 way = transform.TransformVector(reach); float length = way.magnitude; if (length < 0.05f) return;
            bool look = live && Time.time >= nextLook; if (look) nextLook = Time.time + 0.1f; int n = Mathf.Min(beams, cut.Length);
            for (int i = 0; i < n; i++)
            {
                Vector3 from = transform.position + transform.up * (lowest + gap * i); if (look) { bool hit = Physics.Raycast(from, way, out RaycastHit h, length, ~0, QueryTriggerInteraction.Ignore); cut[i] = hit ? h.distance : 0f; if (hit) Crossed?.Invoke(h.collider, h.point); }
                bool stopped = cut[i] > 0f; float reachNow = (stopped ? cut[i] : length) * Mathf.Clamp01(shown * (1f + i * 0.15f)); Fx.Laser(from, from + way * (reachNow / length), color * shown, width, stopped && shown >= 1f);
            }
        }

        private void OnDrawGizmosSelected() { Gizmos.color = Color.red; for (int i = 0; i < beams; i++) { Vector3 a = transform.position + transform.up * (lowest + gap * i); Gizmos.DrawLine(a, a + transform.TransformVector(reach)); } }
    }
}
