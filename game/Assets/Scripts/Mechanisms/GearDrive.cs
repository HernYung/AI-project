using UnityEngine;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 기어 열의 동력원(모터). 첫 기어(Gear.drive)에 연결한다.
    /// 켜고 끌 때 회전 속도가 서서히 오르내려 관성이 느껴지게 한다.
    /// </summary>
    public class GearDrive : MonoBehaviour
    {
        [Tooltip("최대 회전 속도(분당 회전수)")]
        [SerializeField] private float rpm = 30f;
        [Tooltip("멈춤에서 최대 속도까지 걸리는 시간(초)")]
        [SerializeField] private float spinUpTime = 1.5f;
        [SerializeField] private bool powered;
        [SerializeField] private bool reverse;

        private float speed; // 도/초

        public bool Powered => powered;
        /// <summary>현재 회전 속도(도/초)</summary>
        public float AngularSpeed => speed;
        /// <summary>이번 프레임에 돈 각도(도). Gear들이 LateUpdate에서 읽는다.</summary>
        public float DeltaAngle { get; private set; }

        public void SetPowered(bool on) => powered = on;

        private void Update()
        {
            float maxSpeed = rpm * 6f; // rpm → 도/초
            float targetSpeed = powered ? (reverse ? -maxSpeed : maxSpeed) : 0f;
            float acceleration = Mathf.Abs(maxSpeed) / Mathf.Max(0.01f, spinUpTime);
            speed = Mathf.MoveTowards(speed, targetSpeed, acceleration * Time.deltaTime);
            DeltaAngle = speed * Time.deltaTime;
        }
    }
}
