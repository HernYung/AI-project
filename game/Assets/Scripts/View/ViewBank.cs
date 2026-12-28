using System;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>주인공 몸과 시점에 쓰는 것들. ViewSetup이 Resources/View/ViewBank로 만든다. 빈 칸이 있으면 그것만 나오지 않는다.</summary>
    public class ViewBank : ScriptableObject
    {
        [Serializable] public class Motion { public string name; public AnimationClip clip; [Tooltip("발이 미끄러지지 않는 빠르기(m/s, 돌기는 도/s)")] public float speed; }
        [Serializable] public class Helmet { [Tooltip("입은 헬멧의 물건 ID. 첫 줄이 기본")] public string item; public GameObject frame; }
        [Serializable] public class Prop { public string item; public GameObject prefab; }
        [Serializable] public class Control { public string part; [Tooltip("Blender 모델 축")] public Vector3 axis; public float min, max; [Tooltip("앞뒤와 옆으로 함께 눕는 막대")] public bool stick; }
        [Serializable] public class Cabin { [Tooltip("끌 메시 이름. 이것이 있는 차에 붙인다")] public string replaces; public GameObject prefab; public Control[] controls = Array.Empty<Control>(); }

        [Header("몸")] public GameObject body;
        [Tooltip("우주복을 벗은 몸. 없으면 body를 그대로 쓴다")] public GameObject bareBody; [Tooltip("골반 높이의 비율")] public float bareHips = 1f; [Tooltip("우주복을 벗은 1인칭 팔의 겉모습")] public GameObject bareArms;
        public Motion[] motions = Array.Empty<Motion>();
        [Header("강화복")] [Tooltip("1인칭 몸. 머리와 팔은 그림자만 진다")] public GameObject armorBody; public GameObject armorArms; public Motion[] armorMotions = Array.Empty<Motion>(); public float armorBack = 0.24f;
        [Tooltip("투구 틀로 쓸 헬멧")] public string armorHelmet = "helmet_heavy"; public Vector3 armorTerminalAt; public float armorTerminalSize = 1.3f;
        [Header("몸의 자리")] [Tooltip("눈보다 뒤로(m)")] public float bodyBack = 0.24f;
        [Tooltip("몸통이 앞으로 숙이는 한계(도)")] public float mostLean = 7f;
        [Tooltip("목이 눈보다 적어도 이만큼 뒤, 아래에 있다(m)")] public float neckBack = 0.17f, neckBelow = 0.16f;

        [Header("헬멧")] public Helmet[] helmets = Array.Empty<Helmet>();
        [Tooltip("꺼진 표시등")] public Material pipOff;
        [Tooltip("밤에 밖에 있을 때 끼는 김 0~1. 기온은 아직 정해지지 않았다")] public float coldFog = 0.35f;

        [Header("손목 단말기")] public GameObject terminal;
        [Tooltip("LowerArm_L에서 본 자리")] public Vector3 terminalAt, terminalScale = Vector3.one; public Quaternion terminalTurn = Quaternion.identity;

        [Header("쓰는 물건")] public Prop[] props = Array.Empty<Prop>();
        [Tooltip("바닥에서 타는 조명탄")] public GameObject flare;

        [Header("조종석")] public Cabin[] cabins = Array.Empty<Cabin>();

        public GameObject PropOf(string item) { foreach (Prop p in props) if (p.item == item) return p.prefab; return null; }
    }
}
