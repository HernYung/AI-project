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
        public Motion[] motions = Array.Empty<Motion>();
        [Tooltip("모든 생물. 차례가 곧 번호다")] public RPG.Creatures.CreatureData[] creatures = Array.Empty<RPG.Creatures.CreatureData>();
        [Tooltip("Hand_R에서 본 총의 원점, 앞, 위")] public Vector3 gunAt, gunAhead = Vector3.forward, gunUp = Vector3.up;
        private static CoopBank i;
        public static CoopBank I => i != null ? i : i = Resources.Load<CoopBank>("Coop/CoopBank");
    }
}
