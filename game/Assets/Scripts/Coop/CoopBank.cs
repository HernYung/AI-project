using System;
using UnityEngine;

namespace RPG.Coop
{
    /// <summary>다른 사람의 몸과 동작. CoopSetup이 Resources/Coop/CoopBank로 만든다. 0은 방장(주인공), 1~4는 승무원.</summary>
    public class CoopBank : ScriptableObject
    {
        [Serializable] public class Motion { public string name; public AnimationClip clip; [Tooltip("발이 미끄러지지 않는 빠르기(m/s)")] public float speed; }
        public GameObject[] bodies = Array.Empty<GameObject>();
        [Tooltip("몸마다 골반 높이의 비율. 동작은 0번 몸으로 만들었다")] public float[] hips = Array.Empty<float>();
        [Tooltip("우주복을 벗은 몸. 없으면 우주복 몸을 쓴다")] public GameObject[] bare = Array.Empty<GameObject>(); [Tooltip("작업복 윗도리를 허리에 묶은 몸. 골반 높이는 bare와 같다")] public GameObject[] tied = Array.Empty<GameObject>();
        /// <summary>벗은 몸 하나. 묶은 차림이 있으면 그것을 먼저 쓴다.</summary>
        public GameObject Bare(int i, bool loose = true) => loose && i < tied.Length && tied[i] != null ? tied[i] : i < bare.Length ? bare[i] : null;
        public float[] bareHips = Array.Empty<float>();
        public Motion[] motions = Array.Empty<Motion>();
        [Tooltip("강화복을 입은 모습과 그 동작, 총 자리")] public GameObject armor; public Motion[] armorMotions = Array.Empty<Motion>(); public Vector3 armorGunAt, armorGunAhead = Vector3.forward, armorGunUp = Vector3.up;
        [Tooltip("모든 생물. 차례가 곧 번호다")] public RPG.Creatures.CreatureData[] creatures = Array.Empty<RPG.Creatures.CreatureData>();
        [Tooltip("Hand_R에서 본 총의 원점, 앞, 위")] public Vector3 gunAt, gunAhead = Vector3.forward, gunUp = Vector3.up;
        private static CoopBank i;
        public static CoopBank I => i != null ? i : i = Resources.Load<CoopBank>("Coop/CoopBank");
    }
}
