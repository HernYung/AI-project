using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>
    /// 물건에 손이 닿는 자리들. HandGripBaker가 손을 실제 모양에 대고 손가락을 닿을 때까지 감아 채운다(뚫거나 뜨지 않는다).
    /// 자리는 물건 뿌리 기준(앞 +Z, 위 +Y, 원점 = 손잡이 윗면 가운데)이고, part가 있으면 그 부품을 따라 움직인다.
    /// </summary>
    public class Handholds : MonoBehaviour
    {
        [Serializable] public class Hold
        {
            public string name; public bool left;
            [Tooltip("따라 움직이는 부품 이름(비우면 몸통)")] public string part;
            [Tooltip("손목 자리와 손 회전")] public Vector3 wrist; public Quaternion hand = Quaternion.identity;
            [Tooltip("손바닥이 물건을 보는 방향")] public Vector3 toward;
            public Quaternion[] fingers;
        }

        [Tooltip("동작 갈래. HandClips가 이 이름으로 동작을 고른다.")] public string style;
        [Tooltip("도구·근접 무기: 눈에서 본 쉬는 자리와 각도. 총은 WeaponData.hip을 쓴다.")] public Vector3 restAt, restTurn;
        [Tooltip("탄을 밀어 넣는 곳")] public Vector3 feed;
        [Tooltip("소품에서 빠지는 조각(안전핀)")] public Transform pin;
        public Hold[] holds = Array.Empty<Hold>();
        private Dictionary<string, Hold> rightHolds, leftHolds;

        public Hold Find(string hold, bool left)
        {
            if (rightHolds == null) { rightHolds = new Dictionary<string, Hold>(); leftHolds = new Dictionary<string, Hold>(); foreach (Hold h in holds) (h.left ? leftHolds : rightHolds)[h.name] = h; }
            return (left ? leftHolds : rightHolds).TryGetValue(hold, out Hold found) ? found : null;
        }
    }
}
