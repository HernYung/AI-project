using System;
using RPG.Audio;
using RPG.Core;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>내가 맞힌 것이 어떻게 됐는지. 튕김(뚫지 못했다), 맞음, 급소, 쓰러뜨림.</summary>
    public enum HitKind { Bounce, Flesh, Vital, Kill }

    /// <summary>명중 확인: 바이저의 짧은 표시(Hud)와 낮은 소리. 체력이나 피해 숫자는 보여 주지 않는다(SYS-0009).</summary>
    public static class HitFeedback
    {
        public static event Action<HitKind> Landed;
        /// <summary>마지막에 알린 것과 그때(검사와 화면).</summary>
        public static HitKind Last { get; private set; }
        public static float At { get; private set; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Landed = null; Last = HitKind.Flesh; At = float.NegativeInfinity; }

        public static void Tell(HitKind kind, float size = 0.5f)
        {
            float now = Time.time; if (now - At < 0.05f && kind < Last) return; bool again = now - At < 0.05f && kind == Last; Last = kind; At = now; Landed?.Invoke(kind); if (again) return; // 산탄 구슬이 한꺼번에 맞으면 한 번만 울린다
            switch (kind)
            {
                case HitKind.Flesh: Sound.Flat("feel/hit", 0.6f); break;
                case HitKind.Vital: Sound.Flat("feel/hit", 1f); Feel.Thump(new Vector3(-3f, 0f, 0f)); break;
                case HitKind.Kill: Sound.Flat("feel/kill"); Feel.Thump(new Vector3(-7f, 0f, UnityEngine.Random.value < 0.5f ? 5f : -5f)); Feel.Rumble(0.5f, 0.2f, 0.09f + 0.05f * Mathf.Clamp01(size)); break;
            }
        }
    }
}
