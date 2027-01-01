using System;
using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>갈래: 야생, 군체. 같은 갈래끼리는 다치지 않는다.</summary>
    public enum Faction { Wild, Hive }
    /// <summary>성격: 순함(건드리거나 너무 다가오면 화낸다), 영역(경고한 뒤 덤빈다), 사냥, 무리(에워싼다), 매복, 붙박이.</summary>
    public enum Temper { Docile, Territorial, Hunter, Pack, Ambush, Rooted }
    /// <summary>숨는 법: 없음, 가만히 있기, 땅속, 투명.</summary>
    public enum Stealth { None, Still, Burrow, Cloak }
    /// <summary>공격 방식: 근접, 돌진(나는 것은 급강하), 도약, 뱉기(곡사), 쏘기(직사), 폭발(자기도 죽는다), 부르기.</summary>
    public enum AttackKind { Melee, Charge, Leap, Spit, Shoot, Burst, Call }
    /// <summary>모델에 든 동작 이름. 테이크 이름 "이름|Idle"의 뒷부분과 같다.</summary>
    public enum CreatureClip { Idle, Walk, Run, Attack1, Attack2, Hit, Death, Roar, Fly, Dive, Emerge, Hide }

    /// <summary>다른 종을 대하는 태도: 무시, 먹이로 사냥, 두려워 달아남, 적으로 싸움.</summary>
    public enum Bond { Ignore, Prey, Fear, Foe }

    [Serializable]
    public class CreatureAttack
    {
        public AttackKind kind;
        public CreatureClip clip = CreatureClip.Attack1;
        public DamageType type;
        public float damage = 10f;
        [Tooltip("몸 겉에서 잰 거리(m). 이 사이에 있을 때 쓴다.")]
        public float minRange;
        public float range = 1.2f;
        public float cooldown = 1.5f;
        [Tooltip("동작을 시작하고 맞는 순간까지(초). 음수면 모델 json의 값")]
        public float hitAt = -1f;
        [Tooltip("돌진, 도약, 탄의 속도(m/s)")]
        public float speed = 10f;
        [Tooltip("터지는 반경. 0이면 맞은 것만 다친다.")]
        public float radius;
        [Tooltip("쏘기·뱉기: 한 번에 나가는 수, 사이(초), 퍼짐(도)")]
        public int shots = 1;
        public float interval = 0.12f, spread = 1.5f;
        [Tooltip("맞은 사람을 미는 속도(m/s)")]
        public float push;
        [Tooltip("여러 공격이 가능할 때 고르는 비중")]
        public float weight = 1f;

        [Tooltip("때리는 방향(도, 음수 = 제 왼쪽)과 그 둘레로 닿는 각(도, 한쪽). arc가 0이면 공격 방식의 기본 각")]
        public float aim, arc;

        [Header("걸리는 효과와 남는 구역")]
        public StatusKind status;
        public float statusSeconds, statusPerSecond;
        public GrenadeData zone;

        public bool Ranged => kind == AttackKind.Spit || kind == AttackKind.Shoot || kind == AttackKind.Call;
    }

    /// <summary>생물 하나의 수치. CreatureAssembler가 처음 한 번 CreatureCatalog의 기본값으로 만들고, 그 뒤에는 고친 값을 지킨다(맨 아래 "모델에서 잰 값"만 새로 쓴다).</summary>
    [CreateAssetMenu(menuName = "RPG/생물 데이터")]
    public class CreatureData : ScriptableObject
    {
        [Header("이름")]
        public string id;
        public string displayName;
        [Tooltip("소리를 빌리는 종. 비우면 제 이름")] public string voice;
        public Faction faction;
        public GameObject prefab;

        [Header("몸")]
        public float health = 100f;
        [Tooltip("받는 피해 배율")]
        public float pierce = 1f, blast = 1f, fire = 1f, poison = 1f, shock = 1f;
        [Tooltip("머리(P_Head)를 총으로 맞혔을 때")]
        public float headMultiplier = 2f;
        [Tooltip("앞에서 온 피해를 줄이는 비율(0~1)과 앞으로 치는 각(도, 한쪽)")]
        public float frontArmor, frontAngle = 50f;
        public Color32 blood = new Color32(96, 18, 20, 170);

        [Header("움직임")]
        public float walkSpeed = 1.5f;
        public float runSpeed = 6f;
        public float acceleration = 12f;
        [Tooltip("도/초")] public float turnSpeed = 200f;
        [Tooltip("오를 수 있는 경사(도)")] public float maxSlope = 42f;
        [Tooltip("몸을 땅 기울기에 맞추는 정도. 두 발로 서면 작게. 나는 것은 위아래로 기우는 정도")] public float tilt = 1f;
        public bool flies;
        [Tooltip("나는 높이(m)")] public float altitude = 8f;

        [Header("감각")]
        public float sight = 45f;
        [Tooltip("보이는 각(도, 전체)")] public float sightAngle = 150f;
        [Tooltip("보통 총소리(크기 1)가 들리는 거리")] public float hearing = 90f;
        [Tooltip("보지 않아도 알아채는 거리")] public float smell = 5f;

        [Header("성격")]
        public Temper temper = Temper.Hunter;
        public Stealth stealth;
        [Tooltip("경고하거나(순함·영역), 덮치기 시작하거나(매복·붙박이), 놀라 달아나는 거리")] public float territory = 12f;
        [Tooltip("경고하고 덤비기까지(초)")] public float warnSeconds = 3f;
        [Tooltip("집에서 이만큼 멀어지면 쫓기를 그만둔다")] public float leash = 90f;
        [Tooltip("놓친 뒤 기억하는 시간(초)")] public float memory = 8f;
        [Tooltip("체력이 이 비율보다 낮으면 달아난다. 1이면 언제나 싸우지 않고 달아난다.")] public float fleeBelow;
        [Tooltip("0보다 크면 이 거리에서 에워싸고 돈다")] public float ring;
        [Tooltip("에워싼 무리에서 한꺼번에 덤비는 수. 0이면 거리를 지키며 쏘고, 코앞에 온 것만 때린다")] public int attackers = 2;
        [Tooltip("발견하면 이 거리 안의 동료를 부른다")] public float callRadius = 25f;
        public Vector2Int pack = Vector2Int.one;
        public CreatureAttack[] attacks = Array.Empty<CreatureAttack>();

        [Header("생태: 종 이름, 갈래 이름(wild·hive)")]
        [Tooltip("배고프면 사냥한다")] public string[] prey = Array.Empty<string>();
        [Tooltip("보면 달아난다")] public string[] fears = Array.Empty<string>();
        [Tooltip("보면 싸운다")] public string[] foes = Array.Empty<string>();
        [Tooltip("종을 가리지 않고 크게 다친 야생을 사냥한다")] public bool huntsWounded;
        [Tooltip("시체 냄새를 맡는 거리(m). 0이면 시체를 먹지 않는다")] public float scent;
        [Tooltip("배부른 뒤 다시 굶주릴 때까지(초)")] public float hungerSeconds = 420f;
        [Tooltip("밤에 보는 거리의 배율")] public float nightSight = 0.7f;
        public CreatureHabitat.Hours hours;

        [Header("전술")]
        [Tooltip("엄폐하고 번갈아 쏘고 옆으로 돈다")] public bool covers;
        [Tooltip("둘레의 군체를 지휘한다")] public bool commands;
        [Tooltip("부서지는 벽을 부수고 지나간다")] public bool breaks;
        [Tooltip("겉모습을 그림에 다 구워 넣은 몸: 군체의 젖은 막과 흐르는 빛무늬를 덧씌우지 않는다")] public bool ownSkin;
        [HideInInspector] public int ecology;

        [Header("버릇")]
        [Tooltip("갑옷이 치우친 쪽(도, 음수 = 제 왼쪽)")] public float armorSide;
        [Tooltip("겁주거나 덤빌 때 몸이 열려 갑옷이 없어진다")] public bool opens;
        [Tooltip("체력이 이 비율 아래로 내려가면 껍질을 버린다. 0이면 버리지 않는다")] public float shedBelow;
        [Tooltip("껍질을 버린 뒤 빨라지는 배율")] public float shedPace = 1f;
        [Tooltip("드러난 살이 받는 피해 배율")] public float bare = 1f;

        [Header("모델에서 잰 값(조립할 때마다 새로 쓴다)")]
        public float height = 1f;
        public float length = 1f, radius = 0.4f, clipWalk = 1.5f, clipRun = 6f, hit1 = 0.4f, hit2 = 0.5f;
        [Tooltip("원점이 땅이 아니라 몸 가운데")] public bool centered;
        [Tooltip("Death가 끝난 자세에서 원점이 바닥에서 뜨는 높이(m). 0이면 키로 어림한다")] public float deathLie;
        [Tooltip("나던 것이 죽은 뒤 이 시간(초)에 바닥에 닿아야 Death와 맞는다. 0이면 그냥 떨어진다")] public float deathFall;
        public float Lie => deathLie > 0f ? deathLie : centered ? height * 0.25f : 0f;

        public float Against(DamageType type) => type switch { DamageType.Pierce => pierce, DamageType.Blast => blast, DamageType.Fire => fire, DamageType.Poison => poison, _ => shock };
        public float HitTime(CreatureAttack a) => a.hitAt >= 0f ? a.hitAt : a.clip == CreatureClip.Attack2 ? hit2 : a.clip == CreatureClip.Attack1 ? hit1 : 0.4f;
        public bool Rooted => temper == Temper.Rooted;

        [NonSerialized] private Dictionary<CreatureData, Bond> bonds;
        private void OnValidate() => bonds = null;

        /// <summary>그 종을 어떻게 대하는가. 두려움이 먼저다.</summary>
        public Bond Toward(CreatureData o)
        {
            bonds ??= new Dictionary<CreatureData, Bond>(); if (bonds.TryGetValue(o, out Bond b)) return b;
            string side = o.faction == Faction.Hive ? "hive" : "wild"; bool In(string[] list) => Array.IndexOf(list, o.id) >= 0 || Array.IndexOf(list, side) >= 0;
            b = o == this ? Bond.Ignore : In(fears) ? Bond.Fear : In(prey) ? Bond.Prey : In(foes) ? Bond.Foe : Bond.Ignore; bonds[o] = b; return b;
        }
    }
}
