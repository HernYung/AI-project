using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>발사 방식: 단발, 연발, 점사, 분사, 충전.</summary>
    public enum FireMode { Semi, Auto, Burst, Spray, Charge }
    /// <summary>나가는 것: 탄자(레이캐스트), 물리로 나는 탄, 화염, 전기.</summary>
    public enum ShotKind { Bullet, Launch, Flame, Arc }
    public enum AmmoType { Light, Rifle, Shell, Heavy, Grenade40, Rocket, Fuel, Cell }

    /// <summary>무기 하나의 수치. WeaponAssembler가 처음 한 번 기본값으로 만들고, 그 뒤에는 고친 값을 지킨다.</summary>
    [CreateAssetMenu(menuName = "RPG/무기 데이터")]
    public class WeaponData : ScriptableObject
    {
        [Header("이름")]
        public string id;
        public string displayName;
        [Tooltip("숫자 키 칸(1~6). 같은 칸이면 누를 때마다 다음 무기로 넘어간다.")]
        public int slot = 1;
        public GameObject prefab;

        [Header("발사")]
        public FireMode mode;
        public ShotKind shot;
        public DamageType damageType;
        [Tooltip("탄자 하나(분사는 한 번)의 피해")]
        public float damage = 20f;
        public int pellets = 1;
        [Tooltip("분당 발사 수")]
        public float rpm = 400f;
        public int burstCount = 3;
        public float burstPause = 0.25f;
        [Tooltip("충전 방식: 다 찰 때까지 누르고 있는 시간")]
        public float chargeTime = 0.6f;
        [Tooltip("탄속(m/s)")]
        public float speed = 600f;
        public float range = 200f;
        [Tooltip("몸을 몇 번 뚫고 지나가는가")]
        public int pierce;
        [Tooltip("물리로 나는 탄(유탄, 로켓)")]
        public GrenadeData projectile;

        [Header("걸리는 효과")]
        public StatusKind status;
        public float statusSeconds;
        public float statusPerSecond;

        [Header("퍼짐(도)과 반동")]
        public float spreadHip = 2f;
        public float spreadAim = 0.3f;
        [Tooltip("산탄이 퍼지는 각. 조준과 상관없다.")]
        public float pelletSpread;
        public float spreadPerShot = 0.3f;
        public float spreadMax = 3f;
        public float recoilUp = 1f;
        public float recoilSide = 0.3f;
        [Tooltip("총이 뒤로 밀리는 거리(m)")]
        public float kickBack = 0.03f;

        [Header("탄약")]
        public AmmoType ammo;
        public int magazine = 20;
        public float reloadTime = 2f;
        [Tooltip("한 발씩 채운다. 쏘면 멈춘다.")]
        public bool singleLoad;

        [Header("조준과 화면")]
        public float zoom = 1.25f;
        [Tooltip("조준경으로 화면을 확대한다")]
        public bool scope;
        public float aimTime = 0.18f;
        [Tooltip("카메라에서 본 손잡이 자리")]
        public Vector3 hip = new Vector3(0.12f, -0.15f, 0.38f);
        [Tooltip("1 = 보통 총. 소리와 총구 섬광 크기")]
        public float loudness = 1f;

        /// <summary>우주복의 힘 없이 들 때 얼마나 버거운가. 0 = 한 손 총, 1 = 두 손으로도 겨우. 반동과 조준에 걸리는 시간으로 셈하고, 중화기(5·6번 칸)는 적어도 0.75다.</summary>
        public float Heft => ammo == AmmoType.Light ? (mode == FireMode.Auto ? 0.15f : 0f) : Mathf.Clamp(0.35f + (aimTime - 0.18f) * 1.6f + kickBack * 4f, slot >= 5 ? 0.75f : 0.35f, 1f);
        public float Interval => 60f / Mathf.Max(1f, rpm);
    }
}
