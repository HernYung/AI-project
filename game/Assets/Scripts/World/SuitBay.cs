using System;
using RPG.Coop;
using RPG.FirstPerson;
using RPG.Interaction;
using UnityEngine;

namespace RPG.World
{
    /// <summary>탈의실의 우주복 걸이 한 칸. owner = 0 주인공, 1~4 승무원. 제 걸이에서만 벗고 입는다. 안에서 지내는 승무원의 우주복은 늘 걸려 있고, 함께 하는 사람이 입고 나가면 비어 있다.</summary>
    public class SuitBay : MonoBehaviour, IInteractable
    {
        public int owner;
        public string label = "우주복";
        public GameObject suit;
        [Tooltip("벗은 뒤 서 있을 자리")] public Transform stand;
        /// <summary>함께 하는 사람이 제 우주복을 입고 있는가. 없는 사람이면 null. CoopSession이 채운다.</summary>
        public static Func<int, bool?> MateWears;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => MateWears = null;

        private static int Me => CoopSession.I != null ? CoopSession.I.Number : 0;
        public bool Mine => owner == Me;
        public string Prompt => !Mine ? label : PowerSuit.Worn ? "우주복: 강화복을 벗어야 한다" : BodySuit.Worn ? "우주복: 벗어 걸기" : "우주복: 입기";
        public bool CanInteract => Mine && !BodySuit.Changing && !PowerSuit.Worn;
        public void Interact(Interactor who) => BodySuit.Change(!BodySuit.Worn, transform);

        private void OnEnable() => Look();
        private void Update() => Look();
        private void Look() { if (suit == null) return; bool worn = Mine ? BodySuit.Worn : MateWears?.Invoke(owner) ?? false; if (suit.activeSelf == worn) suit.SetActive(!worn); }
    }
}
