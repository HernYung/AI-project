using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>터졌을 때: 파편, 폭발, 화염, 가스, 연막, 전기.</summary>
    public enum Payload { Frag, Blast, Fire, Gas, Smoke, Shock }
    /// <summary>터지는 때: 부딪히면, 시간이 지나면, 붙은 뒤 시간이 지나면, 밟으면(지뢰).</summary>
    public enum Fuse { Impact, Timer, Stick, Mine }

    /// <summary>수류탄, 유탄, 로켓처럼 물리로 나는 탄의 수치.</summary>
    [CreateAssetMenu(menuName = "RPG/수류탄 데이터")]
    public class GrenadeData : ScriptableObject
    {
        public string id;
        public string displayName;
        public GameObject prefab;
        public Payload payload;
        public Fuse fuse;
        [Tooltip("Timer는 던진 뒤, Stick은 붙은 뒤, Mine은 켜질 때까지(초)")]
        public float fuseSeconds = 3f;
        public float speed = 15f;
        [Tooltip("0보다 크면 로켓: 떨어지지 않고 이 속도까지 가속한다")]
        public float thrustSpeed;
        [Tooltip("처음 가진 개수")]
        public int carry = 4;
        [Tooltip("몸통 높이의 절반. 바닥에 붙일 때 쓴다.")]
        public float halfHeight = 0.04f;

        [Header("폭발")]
        public float radius = 6f;
        public float damage = 100f;
        public DamageType damageType = DamageType.Blast;
        public StatusKind status;
        public float statusSeconds;
        public float statusPerSecond;

        [Header("남는 구역(화염, 가스, 연막)")]
        public float zoneRadius;
        public float zoneSeconds;
        public float zonePerSecond;
    }
}
