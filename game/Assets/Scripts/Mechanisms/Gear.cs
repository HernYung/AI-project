using UnityEngine;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 맞물려 도는 평기어. 회전축은 로컬 Z, 0번 이는 로컬 +X 방향이다.
    ///
    /// 연결 방식:
    /// - 첫 기어: driver를 비우고 drive(GearDrive)를 지정한다.
    /// - 맞물린 기어: driver에 상대 기어를 지정한다. 속도 = -상대 속도 x 상대 잇수 / 내 잇수
    /// - 같은 축 기어: driver를 지정하고 sameShaftAsDriver를 켠다. 같은 속도로 돈다.
    ///
    /// autoPhase를 켜면 시작 위치에서 이와 홈이 맞물리도록 처음 각도를 자동으로 맞춘다.
    /// 이때 맞물린 두 기어는 같은 부모 아래에 있어야 하고, 시작 회전이 같아야 한다(보통 identity).
    /// </summary>
    public class Gear : MonoBehaviour
    {
        [SerializeField, Min(3)] private int teeth = 12;
        [Tooltip("모듈(m). 맞물림 거리 확인에만 쓴다. Blender 부품은 0.02")]
        [SerializeField] private float module = 0.02f;
        [SerializeField] private Gear driver;
        [SerializeField] private bool sameShaftAsDriver;
        [Tooltip("첫 기어에만 지정한다.")]
        [SerializeField] private GearDrive drive;
        [SerializeField] private bool autoPhase = true;
        [Tooltip("추가 위상(도)")]
        [SerializeField] private float phaseOffset;

        private Quaternion baseRotation;
        private float angle;
        private float ratio = 1f;
        private GearDrive root;
        private bool initialized;
        private bool initializing;

        public int Teeth => teeth;
        public float PitchRadius => module * teeth * 0.5f;
        /// <summary>시작 각도(도)</summary>
        public float Phase { get; private set; }
        /// <summary>동력원 대비 회전비. 음수면 반대 방향이다.</summary>
        public float Ratio => ratio;

        private void Awake() => EnsureInitialized();

        private void EnsureInitialized()
        {
            if (initialized) return;
            if (initializing)
            {
                Debug.LogError($"{nameof(Gear)} '{name}': driver 연결이 순환합니다.", this);
                return;
            }
            initializing = true;
            baseRotation = transform.localRotation;

            if (driver == null)
            {
                ratio = 1f;
                root = drive;
                Phase = phaseOffset;
            }
            else
            {
                driver.EnsureInitialized();
                root = driver.root;
                if (sameShaftAsDriver)
                {
                    ratio = driver.ratio;
                    Phase = phaseOffset;
                }
                else
                {
                    ratio = -driver.ratio * driver.teeth / teeth;
                    Phase = phaseOffset + (autoPhase ? MeshPhase() : 0f);
                    CheckDistance();
                }
            }

            angle = Phase;
            Apply();
            initializing = false;
            initialized = true;
        }

        /// <summary>
        /// 상대 기어의 이가 접점을 향할 때 이쪽은 홈이 접점을 향하게 하는 시작 각도.
        /// 상대가 접점에서 δ만큼 돌아가 있으면, 이쪽은 굴러간 만큼 반대로 δ x N1/N2 돌린다.
        /// </summary>
        private float MeshPhase()
        {
            Vector3 d = transform.localPosition - driver.transform.localPosition;
            float beta = Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg; // 상대 → 나 방향
            float halfPitch = 180f / teeth;
            return beta + 180f + halfPitch - (driver.Phase - beta) * driver.teeth / teeth;
        }

        private void CheckDistance()
        {
            Vector3 d = transform.localPosition - driver.transform.localPosition;
            float planar = new Vector2(d.x, d.y).magnitude;
            float expected = PitchRadius + driver.PitchRadius;
            if (Mathf.Abs(planar - expected) > module * 0.25f)
            {
                Debug.LogWarning($"{nameof(Gear)} '{name}': '{driver.name}'과의 중심 거리 {planar:F3}m가 맞물림 거리 {expected:F3}m와 다릅니다.", this);
            }
        }

        private void LateUpdate()
        {
            if (root == null) return;
            // 기어마다 자기 각도를 360도 안에서 누적한다. 오래 돌려도 정밀도가 떨어지지 않는다.
            angle = Mathf.Repeat(angle + root.DeltaAngle * ratio, 360f);
            Apply();
        }

        private void Apply()
        {
            transform.localRotation = baseRotation * Quaternion.AngleAxis(angle, Vector3.forward);
        }
    }
}
