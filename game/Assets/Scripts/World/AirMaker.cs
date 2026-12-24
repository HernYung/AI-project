using System;
using RPG.Core;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 공기 만드는 기계: 충전재(산소통, 산소 배낭)를 넣으면 그동안 둘레에서 숨 쉴 수 있다. 바라보고 E로 충전한다. 충전재가 얼마나 가는지는 임시 값이다.
    /// 아직 장면에 놓인 것은 없다. 어떤 기계든 이 부품을 붙이면 된다.
    /// </summary>
    public class AirMaker : MonoBehaviour, IInteractable, ISaved
    {
        [Serializable] public struct Filler { public string item; public float minutes; }

        public string title = "공기 만드는 기계";
        [Tooltip("숨 쉴 수 있는 둘레(m)")] public float radius = 9f;
        [Tooltip("담을 수 있는 가장 긴 시간(분). 임시 값")] public float most = 60f;
        [Tooltip("임시 값")] public Filler[] fillers = { new Filler { item = "oxygen", minutes = 15f }, new Filler { item = "pack_oxygen", minutes = 40f } };
        [Tooltip("돌 때만 켜는 등")] public Light glow;

        /// <summary>남은 시간(분).</summary>
        public float Left { get; private set; }
        public bool Running => Left > 0f;
        private static readonly System.Collections.Generic.List<AirMaker> all = new System.Collections.Generic.List<AirMaker>();
        private string said; private int saidFor = -1; private bool saidReady;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => all.Clear();
        private void OnEnable() => all.Add(this);
        private void OnDisable() => all.Remove(this);
        public static bool Covers(Vector3 p) { foreach (AirMaker m in all) if (m.Running && (m.transform.position - p).sqrMagnitude < m.radius * m.radius) return true; return false; }

        private void Update()
        {
            bool was = Running; if (was) Left = Mathf.Max(0f, Left - Time.deltaTime / 60f); if (glow != null && glow.enabled != Running) glow.enabled = Running;
            if (was) { RPG.Audio.Sound.Keep(GetInstanceID(), "machine/generator_loop", transform, 0.5f); if (!Running) RPG.UI.Hud.Notice(title + ": 충전재가 떨어졌다", true); }
        }

        private int Pick() { if (Inventory.I != null) for (int i = 0; i < fillers.Length; i++) { ItemData d = ItemBook.Find(fillers[i].item); if (d != null && Left + fillers[i].minutes <= most + 0.5f && Inventory.I.Store.Count(d) > 0) return i; } return -1; }
        public string Prompt
        {
            get { bool ready = Pick() >= 0; int left = Mathf.CeilToInt(Left); if (left == saidFor && ready == saidReady && said != null) return said; saidFor = left; saidReady = ready; string rest = left > 0 ? $"{left}분 남음" : "멈춤"; return said = ready ? $"{title} ({rest}): 충전재 넣기" : left > 0 ? $"{title} ({rest})" : $"{title} (멈춤): 산소통이 필요하다"; }
        }
        public bool CanInteract => Pick() >= 0;
        public void Interact(Interactor interactor)
        {
            int i = Pick(); if (i < 0) return; if (!Inventory.I.Store.Remove(ItemBook.Find(fillers[i].item), 1)) return; Left = Mathf.Min(most, Left + fillers[i].minutes); RPG.Audio.Sound.Play("machine/power_on", transform.position + Vector3.up);
        }

        [Serializable] private struct Saved { public float left; }
        public string Capture() => JsonUtility.ToJson(new Saved { left = Left });
        public void Restore(string state) => Left = JsonUtility.FromJson<Saved>(state).left;
    }
}
