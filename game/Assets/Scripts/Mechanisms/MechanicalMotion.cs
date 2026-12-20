using UnityEngine;
using UnityEngine.Events;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 닫힘 자세와 열림 자세 사이를 부드럽게 오가는 기계 동작(경첩 문, 해치, 미닫이 패널, 피스톤).
    /// 시작 시 자세를 닫힘으로 기억하고, 열림은 회전·이동 오프셋으로 정한다.
    /// 문처럼 콜라이더가 함께 움직이면 같은 오브젝트에 키네마틱 Rigidbody를 붙인다.
    /// </summary>
    public class MechanicalMotion : MonoBehaviour
    {
        [Tooltip("열림 자세의 로컬 회전 오프셋(도)")]
        [SerializeField] private Vector3 openRotation = new Vector3(100f, 0f, 0f);
        [Tooltip("열림 자세의 로컬 위치 오프셋(m)")]
        [SerializeField] private Vector3 openOffset = Vector3.zero;
        [SerializeField] private float duration = 1.2f;
        [Tooltip("명령을 받고 움직이기 시작할 때까지의 지연(초). 잠금이 풀리는 느낌을 준다.")]
        [SerializeField] private float startDelay = 0.15f;
        [SerializeField] private AnimationCurve easing = AnimationCurve.EaseInOut(0f, 0f, 1f, 1f);
        [SerializeField] private bool startOpen;
        [SerializeField] private UnityEvent<bool> onMoveStarted = new UnityEvent<bool>();
        [SerializeField] private UnityEvent<bool> onMoveFinished = new UnityEvent<bool>();

        private Quaternion closedRotation;
        private Vector3 closedPosition;
        private float progress;
        private float target;
        private float delayTimer;

        /// <summary>0(닫힘)~1(열림). 이징을 적용한 값이다.</summary>
        public float Progress => easing.Evaluate(progress);
        public bool IsOpen => target >= 1f;
        public bool IsMoving => !Mathf.Approximately(progress, target);

        private void Awake()
        {
            closedRotation = transform.localRotation;
            closedPosition = transform.localPosition;
            progress = target = startOpen ? 1f : 0f;
            Apply();
        }

        public void SetOpen(bool open)
        {
            float next = open ? 1f : 0f;
            if (Mathf.Approximately(next, target)) return;
            target = next;
            delayTimer = startDelay;
            onMoveStarted.Invoke(open);
        }

        public void Toggle() => SetOpen(!IsOpen);

        private void Update()
        {
            if (!IsMoving) return;
            if (delayTimer > 0f)
            {
                delayTimer -= Time.deltaTime;
                return;
            }
            progress = Mathf.MoveTowards(progress, target, Time.deltaTime / Mathf.Max(0.01f, duration));
            Apply();
            if (!IsMoving) onMoveFinished.Invoke(IsOpen);
        }

        private void Apply()
        {
            float e = easing.Evaluate(progress);
            transform.localRotation = closedRotation * Quaternion.Euler(openRotation * e);
            transform.localPosition = closedPosition + openOffset * e;
        }
    }
}
