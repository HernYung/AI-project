using System;
using RPG.Growth;
using RPG.Player;
using RPG.UI;
using RPG.World;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>
    /// 주인공의 강화복을 입었는가(SYS-0014). 공사용 중장비라 느리고 크지만, 밖에서 숨을 쉬게 하고 충격과 반동을 받쳐 준다. 입고 벗는 곳은 격납고의 정비대(ArmorDock)뿐이다.
    /// 우주복(BodySuit.Worn)은 따로 센다: 강화복 안에는 점프슈트를 입으므로 걸이의 우주복은 그대로 있다. 둘 중 하나라도 입었는지는 BodySuit.Sealed로 묻는다.
    /// </summary>
    public class PowerSuit : MonoBehaviour, GrowthCapsule.IPowerSuit
    {
        public static bool Worn { get; private set; }
        public static event Action Changed;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { Worn = false; Changed = null; }

        /// <summary>사람보다 더 큰 키와 반폭(m).</summary>
        public const float Rise = 0.30f, Girth = 0.13f;
        private const string Source = "power_suit";
        private static PowerSuit i;
        private PlayerView view;

        /// <summary>이보다 빠르면 달리는 것으로 본다(m/s). 강화복은 달려도 5.3이라 맨몸의 6에 닿지 않는다.</summary>
        public static float RunAt => Worn ? 4.5f : 6f;

        // 받는 피해와 반동은 줄고 걸음은 무겁다
        private static readonly StatMod[] Mods =
        {
            new StatMod { key = Stat.MoveSpeed, mul = 0.8f }, new StatMod { key = Stat.SprintSpeed, mul = 0.88f }, new StatMod { key = Stat.JumpHeight, mul = 0.7f }, new StatMod { key = Stat.DamageTaken, mul = 0.55f },
            new StatMod { key = Stat.PushTaken, mul = 0.3f }, new StatMod { key = Stat.Recoil, mul = 0.65f }, new StatMod { key = Stat.Sway, mul = 0.75f }, new StatMod { key = Stat.MeleeDamage, mul = 1.6f },
        };

        public void Setup(PlayerView v) { view = v; i = this; GrowthCapsule.Suit = this; Apply(); }
        private void OnDestroy() { if (i != this) return; i = null; Worn = false; StatSheet.Player.Remove(Source); if (ReferenceEquals(GrowthCapsule.Suit, this)) GrowthCapsule.Suit = null; }

        /// <summary>바로 바꾼다. 정비대와 불러오기, 검사가 쓴다.</summary>
        public static void Set(bool worn)
        {
            if (Worn == worn) return; Worn = worn; if (i != null) i.Apply(); SuitHelmet.Set(!worn && !BodySuit.Worn); BodySuit.Refresh(); Changed?.Invoke(); if (worn) RPG.Story.StoryEvents.Raise("armor.worn");
        }

        private void Apply()
        {
            if (Worn) StatSheet.Player.Set(Source, Mods); else StatSheet.Player.Remove(Source); if (view.Legs != null) view.Legs.Fit(Worn ? Rise : 0f, Worn ? Girth : 0f);
        }

        bool GrowthCapsule.IPowerSuit.On => Worn;
        /// <summary>정비대 밖에서는 혼자 벗지 못한다.</summary>
        bool GrowthCapsule.IPowerSuit.TakeOff() { Hud.Notice("강화복은 격납고의 정비대에서 벗는다", true); return false; }
    }
}
