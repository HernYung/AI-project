using RPG.Growth;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>채광기의 열. 돌리면 오르고 쉬면 식는다. 끝까지 오르면 김을 뿜으며 잠시 멈춘다. 결을 따라가면 덜 뜨거워진다.</summary>
    public static class DrillHeat
    {
        private const float Rise = 0.135f, OnSeam = 0.35f, Cool = 0.3f, Wait = 0.35f, JamSeconds = 2.2f;
        public static float Level { get; private set; }
        /// <summary>과열로 멈춰 있다.</summary>
        public static bool Jammed => Time.time < jamEnd;
        public static float JamLeft => Mathf.Clamp01((jamEnd - Time.time) / JamSeconds);
        private static float jamEnd, usedAt, steppedAt;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Level = 0f; jamEnd = 0f; usedAt = steppedAt = float.NegativeInfinity; }

        /// <summary>seconds만큼 돌았다. 이번에 과열됐으면 true.</summary>
        public static bool Work(float seconds, bool seam)
        {
            Step(); usedAt = Time.time; Level = Mathf.Min(1f, Level + Rise * seconds * (seam ? OnSeam : 1f) * StatSheet.Player[Stat.MineHeat]); if (Level < 1f) return false; jamEnd = Time.time + JamSeconds; return true;
        }

        /// <summary>식은 만큼 내린다. 화면이 읽을 때도 부른다.</summary>
        public static void Step()
        {
            float now = Time.time, dt = Mathf.Min(now - steppedAt, 30f); steppedAt = now; if (dt <= 0f || now - usedAt < Wait && !Jammed) return; Level = Mathf.MoveTowards(Level, 0f, (Jammed ? 1f / JamSeconds : Cool) * dt);
        }
    }
}
