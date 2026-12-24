using System.Collections.Generic;
using RPG.Effects;
using RPG.Machines;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 전송 중계기(teleport_relay). 두 대를 켜 두고 한쪽을 작동시키면, 고리가 도는 가운데(2초)에 앞에 선 사람이 다른 쪽 앞으로 옮겨진다.
    /// 여러 대면 켜진 순서대로 다음 것으로 간다. Machine이 시작될 때 Gadgets가 붙인다.
    /// </summary>
    public class TeleportPad : MonoBehaviour
    {
        public const float Reach = 3.2f, FlashAt = 2f, Length = 4f;
        private static readonly List<TeleportPad> all = new List<TeleportPad>();
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => all.Clear();

        private Machine machine; private float clock = -1f; private bool sent;
        public bool Ready => machine != null && (machine.Now == Machine.State.On || machine.Now == Machine.State.Working);
        /// <summary>사람이 나오는 자리. 고리 앞.</summary>
        public Vector3 Stand => transform.position + transform.forward * 1.9f;

        public void Setup(Machine m) { machine = m; if (!all.Contains(this)) all.Add(this); }
        private void OnDestroy() => all.Remove(this);

        private TeleportPad Other() { int me = all.IndexOf(this); for (int k = 1; k < all.Count; k++) { TeleportPad p = all[(me + k) % all.Count]; if (p != null && p.Ready) return p; } return null; }

        private void Update()
        {
            if (machine.Now != Machine.State.Working) { clock = -1f; return; } if (clock < 0f) { clock = 0f; sent = false; } clock += Time.deltaTime;
            if (!sent && clock >= FlashAt) { sent = true; Send(); } if (clock >= Length) { clock = -1f; machine.Work(false); }
        }

        private void Send()
        {
            CharacterController man = PartMotion.Man; if (man == null || !man.enabled || (man.transform.position - transform.position).magnitude > Reach) return; TeleportPad to = Other(); if (to == null) { Hud.Notice("받는 쪽 전송 중계기가 켜져 있지 않다", true); return; }
            if (!to.Spot(man, out Vector3 at)) { Hud.Notice("받는 쪽 앞이 막혀 있다", true); return; } Fx.Shine(man.transform.position + Vector3.up, 6f, 5f, 0.25f, new Color(0.5f, 0.78f, 1f));
            man.enabled = false; man.transform.SetPositionAndRotation(at, Quaternion.LookRotation(Vector3.ProjectOnPlane(to.transform.forward, Vector3.up))); man.enabled = true; Physics.SyncTransforms(); Fx.Shine(at + Vector3.up, 6f, 5f, 0.3f, new Color(0.5f, 0.78f, 1f));
        }

        private bool Spot(CharacterController man, out Vector3 at)
        {
            foreach (Vector3 p in new[] { Stand, Stand + transform.forward, Stand + transform.right, Stand - transform.right, transform.position - transform.forward * 1.9f })
                if (Physics.Raycast(p + Vector3.up * 1.5f, Vector3.down, out RaycastHit hit, 4f, ~0, QueryTriggerInteraction.Ignore) && !Physics.CheckCapsule(hit.point + Vector3.up * 0.45f, hit.point + Vector3.up * 1.5f, man.radius * 0.9f, ~0, QueryTriggerInteraction.Ignore)) { at = hit.point + Vector3.up * 0.04f; return true; }
            at = default; return false;
        }
    }

    /// <summary>기계의 종류에 맞는 작동을 붙인다. Machine.Start가 부른다. 프리팹을 다시 만들지 않아도 어디에 놓인 것이든 일한다.</summary>
    public static class Gadgets
    {
        public static void Dress(Machine m)
        {
            if (m.motion == null || m.motion.data == null) return; string name = m.motion.data.name;
            if (name.StartsWith("laser_fence")) { if (!m.TryGetComponent(out FenceGate _)) m.gameObject.AddComponent<FenceGate>().Setup(m); }
            else if (name.StartsWith("teleport_relay")) { if (!m.TryGetComponent(out TeleportPad _)) m.gameObject.AddComponent<TeleportPad>().Setup(m); }
        }
    }
}
