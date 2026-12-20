using UnityEngine;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 유압·가스 피스톤. 몸통은 한쪽 장착점에, 막대는 반대쪽 장착점에 붙인다.
    /// 매 프레임 서로를 향하게 돌린다. 두 장착점 사이 거리가 변하면 막대가 몸통 안으로 미끄러져 들어가는 것처럼 보인다.
    /// 몸통·막대 피벗의 로컬 +Z가 상대 장착점을 향한다.
    /// </summary>
    public class PistonStrut : MonoBehaviour
    {
        [Tooltip("몸통 피벗(고정된 쪽, 예: 함체)")]
        [SerializeField] private Transform body;
        [Tooltip("막대 피벗(움직이는 쪽, 예: 해치 문)")]
        [SerializeField] private Transform rod;
        [Tooltip("피스톤이 움직이는 평면의 법선(이 오브젝트 기준). 비틀림을 막는다.")]
        [SerializeField] private Vector3 upAxis = Vector3.right;

        /// <summary>현재 장착점 사이 거리(m)</summary>
        public float Length { get; private set; }

        private void Start() => UpdatePose();
        private void LateUpdate() => UpdatePose();

        private void UpdatePose()
        {
            if (body == null || rod == null) return;
            Vector3 d = rod.position - body.position;
            Length = d.magnitude;
            if (Length < 1e-4f) return;
            Vector3 up = transform.TransformDirection(upAxis);
            body.rotation = Quaternion.LookRotation(d, up);
            rod.rotation = Quaternion.LookRotation(-d, up);
        }
    }
}
