using System;
using System.Collections;
using RPG.Audio;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using RPG.World;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 우주복을 입었는가(SYS-0013). 배 입구의 탈의실에서 제 걸이에 벗어 걸고, 배 안에서는 속옷(작업복) 몸으로 다닌다.
    /// 벗은 동안: 헬멧이 없고, 차를 몰거나 밖으로 나갈 수 없다. 도구와 총은 쓰지만 우주복이 받쳐 주지 않아 무거운 총일수록 반동이 세고, 몸이 밀리고, 조준이 떨어진다(Burden). 공기 없는 곳에 있으면 숨이 막힌다. 저장은 WorldState가 맡는다.
    /// </summary>
    public class BodySuit : MonoBehaviour
    {
        public static bool Worn { get; private set; } = true;
        /// <summary>우주복이든 강화복이든 입어서 밖에서도 숨 쉴 수 있는가.</summary>
        public static bool Sealed => Worn || PowerSuit.Worn;
        public static bool Changing { get; private set; }
        public static event Action Changed;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { Worn = true; Changing = false; Changed = null; }

        private const float FadeSeconds = 0.35f, DressSeconds = 1.7f, HoldBreath = 3f, ChokePerSecond = 9f;
        private static BodySuit i;
        private PlayerView view; private float choke, next; private bool wasDown;

        public void Setup(PlayerView v) { view = v; i = this; Apply(); }
        private void OnDestroy() { if (i == this) { i = null; Worn = true; Changing = false; Hud.Veil = 0f; } }

        /// <summary>바로 바꾼다. 불러오기와 검사에서 쓴다.</summary>
        public static void Set(bool worn) { bool same = Worn == worn; Worn = worn; if (!worn && !PowerSuit.Worn) SuitHelmet.Set(true); if (i != null) i.Apply(); if (!same) Changed?.Invoke(); if (worn && !same) RPG.Story.StoryEvents.Raise("suit.worn"); }

        /// <summary>맨몸으로 이 총을 들 때의 버거움 0~1. 우주복을 입었으면 0이다.</summary>
        public static float Burden(WeaponData gun) => Sealed || gun == null ? 0f : gun.Heft;

        /// <summary>팔의 겉모습을 다시 맞춘다. 강화복을 입거나 벗은 뒤 부른다.</summary>
        internal static void Refresh() { if (i != null) i.Apply(); }
        private void Apply()
        {
            WeaponArsenal a = view != null ? view.Arsenal : null; if (a == null) return;
            if (view.Bank != null && a.View != null) a.View.DressArms(PowerSuit.Worn ? view.Bank.armorArms : Worn ? null : view.Bank.bareArms, PowerSuit.Worn); if (PlayerState.Riding == null && a.enabled) a.Show(true); // 연출이 감춘 손은 그대로 둔다
        }

        /// <summary>걸이 앞에서 입거나 벗는다. 화면이 잠깐 어두워진다.</summary>
        public static void Change(bool worn, Transform rack) { if (i != null && !Changing && Worn != worn) i.StartCoroutine(i.Swap(worn, rack)); }
        private IEnumerator Swap(bool worn, Transform rack)
        {
            Changing = true; float move = PlayerFeel.Move, look = PlayerFeel.Look; PlayerFeel.Move = 0f; PlayerFeel.Look = 0.15f; Vector3 at = rack.position + Vector3.up * 1.2f;
            try
            {
                Sound.Play("machine/latch", at, 0.8f, 0.9f); for (float t = 0f; t < 1f; t += Time.deltaTime / FadeSeconds) { Hud.Veil = t; yield return null; } Hud.Veil = 1f;
                Sound.Play(worn ? "body/capsule_open" : "machine/steam", at, 0.4f, 1.2f); yield return new WaitForSeconds(DressSeconds * 0.5f); Set(worn); if (worn) SuitHelmet.Set(true); // 헬멧은 벗은 채로 입는다. 공기 없는 곳에 가면 저절로 쓴다
                Sound.Play("machine/latch", at, 0.8f, 1.15f); yield return new WaitForSeconds(DressSeconds * 0.5f); for (float t = 1f; t > 0f; t -= Time.deltaTime / FadeSeconds) { Hud.Veil = t; yield return null; }
            }
            finally { Hud.Veil = 0f; PlayerFeel.Move = move; PlayerFeel.Look = look; Changing = false; }
            Hud.Notice(worn ? "우주복을 입었다" : "우주복을 벗어 걸었다. 밖에 나가려면 다시 입는다");
        }

        private void Update()
        {
            if (Sealed || view == null || PlayerHealth.I == null) { choke = 0f; wasDown = PlayerState.Down; return; }
            if (PlayerState.Down) { wasDown = true; choke = 0f; return; } bool here = Air.Breathable(view.Eye.position);
            if (wasDown) { wasDown = false; if (!here) { Set(true); return; } } // 밖에서 다시 깨어나면 입고 있다
            if (here) { choke = 0f; return; } choke += Time.deltaTime; if (choke < 0.5f || Time.time < next) return; next = Time.time + 1f; if (choke < 1.6f) Hud.Notice("숨을 쉴 수 없다. 우주복이 없다", true);
            if (choke > HoldBreath) PlayerHealth.I.TakeDamage(new DamageInfo { amount = ChokePerSecond, type = DamageType.Blast, point = view.Eye.position, direction = Vector3.down });
        }
    }
}
