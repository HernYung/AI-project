using UnityEngine;

namespace RPG.Core
{
    /// <summary>연출이 잠시 줄이는 몸의 힘. 1이면 평소. 이동과 시점(FirstPersonController), 손에 든 것이 읽는다.</summary>
    public static class PlayerFeel
    {
        public static float Move { get; set; } = 1f;
        public static float Look { get; set; } = 1f;
        /// <summary>화면 흔들림 배율. 설정의 "흔들림 줄이기"가 넣는다.</summary>
        public static float Shake { get; set; } = 1f;
        /// <summary>연출이 몸을 붙들고 있다. 쏘기와 뛰기를 막는다.</summary>
        public static bool Locked => Move < 0.3f;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Move = Look = Shake = 1f;
    }
}
