using UnityEngine;

namespace RPG.Coop
{
    /// <summary>
    /// 함께 하는 사람 수와 그에 따른 어려움. 혼자 할 때는 모든 값이 1이다.
    /// 한 마리가 단단해지기보다 수가 늘어나는 쪽이다(docs/proposals/08). 급소 한 발의 무게는 그대로다.
    /// </summary>
    public static class Party
    {
        public const int Most = 5;
        private static readonly float[] crowd = { 1f, 1.3f, 1.6f, 1.9f, 2.2f }, health = { 1f, 1.15f, 1.3f, 1.4f, 1.5f };

        /// <summary>지금 함께 하는 사람 수(1~5).</summary>
        public static int Size { get; internal set; } = 1;
        /// <summary>남의 방에 들어와 있다. 생물과 세상은 방장이 움직인다.</summary>
        public static bool Guest { get; internal set; }
        public static bool Hosting { get; internal set; }
        public static bool On => Guest || Hosting;
        private static int Row => Mathf.Clamp(Size, 1, Most) - 1;
        /// <summary>생물 체력 배율. 태어날 때 한 번 곱한다.</summary>
        public static float Health => health[Row];
        /// <summary>한자리에 사는 수, 둥지가 내보내는 수.</summary>
        public static int Many(int n) => Size <= 1 ? n : Mathf.RoundToInt(n * crowd[Row]);

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Size = 1; Guest = Hosting = false; }
    }
}
