using RPG.Creatures;
using RPG.Effects;
using RPG.Machines;
using RPG.Weapons;
using UnityEngine;

namespace RPG.World
{
    /// <summary>레이저 울타리(laser_fence). 켜져 있는 동안 두 기둥 사이의 다섯 줄에 닿은 것을 태우고, 플레이어는 온 쪽으로 밀어낸다. Machine이 시작될 때 Gadgets가 붙인다. 피해는 임시 값이다.</summary>
    public class FenceGate : MonoBehaviour
    {
        public float damage = 7f; // 0.1초마다
        public bool Live => fence != null && fence.live;
        public int Burned { get; private set; }
        private Machine machine; private LaserFence fence; private readonly System.Collections.Generic.Dictionary<IDamageable, float> last = new System.Collections.Generic.Dictionary<IDamageable, float>();

        public void Setup(Machine m)
        {
            machine = m; var g = new GameObject("Beams"); g.transform.SetParent(transform, false); g.transform.localPosition = new Vector3(-1.68f, 0f, 0f); fence = g.AddComponent<LaserFence>(); fence.reach = new Vector3(3.36f, 0f, 0f); fence.beams = 5; fence.lowest = 0.4f; fence.gap = 0.38f; fence.live = false; fence.Crossed += Touch;
            foreach (Transform t in m.motion.parts) if (t.name.StartsWith("Beam_")) foreach (Collider c in t.GetComponents<Collider>()) c.enabled = false; // 빛줄기 모형에 몸이 걸리지 않게
        }
        private void OnDestroy() { if (fence != null) fence.Crossed -= Touch; }
        private void Update() => fence.live = machine.Now == Machine.State.On || machine.Now == Machine.State.Working;

        private void Touch(Collider c, Vector3 at)
        {
            if (c.transform.IsChildOf(transform)) return; IDamageable who = c.GetComponentInParent<IDamageable>(); if (who == null || last.TryGetValue(who, out float t) && Time.time - t < 0.09f) return; if (last.Count > 40) last.Clear(); last[who] = Time.time; Burned++; // 여러 줄에 함께 닿아도 한 번
            Vector3 away = transform.forward * Mathf.Sign(transform.InverseTransformPoint(((Component)who).transform.position).z); who.TakeDamage(new DamageInfo { amount = damage, type = DamageType.Fire, point = at, direction = away, source = gameObject });
            if (who is PlayerHealth man) man.Push(away * 3.5f);
        }
    }
}
