using System;
using System.Collections.Generic;
using RPG.Audio;
using RPG.Core;
using RPG.Creatures;
using RPG.FirstPerson;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>감압실 조작반: 바늘이 기압을 가리키고 등이 상태를 알린다(초록 = 공기 있음, 주황 = 바뀌는 중, 빨강 = 공기 없음).</summary>
    public class AirlockPanel : MonoBehaviour, IInteractable
    {
        public ShipAirlock airlock;
        public Transform needle;
        public Renderer lamp;
        [Tooltip("초록, 주황, 빨강")] public Material[] colors;
        private int shown = -1; private float at = 1f;
        public string Prompt => airlock.Prompt;
        public bool CanInteract => airlock.CanInteract;
        public void Interact(Interactor who) => airlock.Interact(who);
        private void Update()
        {
            float to = airlock.Level + (airlock.Busy && airlock.Level > 0.02f && airlock.Level < 0.98f ? Mathf.Sin(Time.time * 31f) * 0.008f : 0f); if (Mathf.Abs(to - at) > 0.0005f) { at = to; needle.localRotation = Quaternion.Euler(0f, 0f, Mathf.Lerp(-135f, 135f, at)); }
            int now = airlock.Busy ? 1 : airlock.Level < 0.5f ? 2 : 0; if (now != shown) { shown = now; lamp.sharedMaterial = colors[now]; }
        }
    }
}
