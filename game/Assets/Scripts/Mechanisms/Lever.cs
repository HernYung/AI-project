using System.Collections;
using RPG.Interaction;
using UnityEngine;
using UnityEngine.Events;

namespace RPG.Mechanisms
{
    /// <summary>
    /// 켜짐/꺼짐 두 위치를 오가는 레버. 손잡이 피벗을 로컬 X축으로 돌린다.
    /// 손잡이가 notifyAt 비율만큼 넘어간 순간 onToggled(켜짐 여부)를 보낸다.
    /// </summary>
    public class Lever : MonoBehaviour, IInteractable
    {
        [Tooltip("회전하는 손잡이 피벗. 로컬 X축이 회전축이다.")]
        [SerializeField] private Transform handle;
        [SerializeField] private string label = "레버";
        [SerializeField] private string onVerb = "켜기";
        [SerializeField] private string offVerb = "끄기";
        [SerializeField] private float offAngle = 35f;
        [SerializeField] private float onAngle = -35f;
        [Tooltip("손잡이가 끝까지 넘어가는 시간(초)")]
        [SerializeField] private float throwTime = 0.35f;
        [Tooltip("손잡이가 이 비율만큼 넘어가면 신호를 보낸다. 1이면 끝까지 넘어간 뒤")]
        [SerializeField, Range(0f, 1f)] private float notifyAt = 0.6f;
        [SerializeField] private bool isOn;
        [Tooltip("시작할 때 현재 상태를 한 번 보내 연결된 장치를 맞춘다.")]
        [SerializeField] private bool notifyOnStart = true;
        [SerializeField] private UnityEvent<bool> onToggled = new UnityEvent<bool>();

        private Quaternion handleBase;
        private bool moving;

        public bool IsOn => isOn;
        public UnityEvent<bool> OnToggled => onToggled;
        public string Prompt => $"{label}: {(isOn ? offVerb : onVerb)}";
        public bool CanInteract => !moving && handle != null;

        private void Awake()
        {
            if (handle == null)
            {
                Debug.LogError($"{nameof(Lever)} '{name}': handle이 지정되지 않았습니다.", this);
                return;
            }
            handleBase = handle.localRotation;
            SetHandleAngle(isOn ? onAngle : offAngle);
        }

        private void Start()
        {
            if (notifyOnStart) onToggled.Invoke(isOn);
        }

        public void Interact(Interactor interactor)
        {
            if (!CanInteract) return;
            StartCoroutine(Throw(!isOn));
        }

        private IEnumerator Throw(bool turnOn)
        {
            moving = true;
            bool notified = false;
            float from = turnOn ? offAngle : onAngle;
            float to = turnOn ? onAngle : offAngle;
            for (float t = 0f; t < 1f; t += Time.deltaTime / Mathf.Max(0.01f, throwTime))
            {
                // 처음엔 뻑뻑하다가 끝에서 탁 걸리는 느낌: 가속 곡선
                float k = t * t;
                SetHandleAngle(Mathf.Lerp(from, to, k));
                if (!notified && k >= notifyAt)
                {
                    notified = true;
                    isOn = turnOn;
                    onToggled.Invoke(isOn);
                }
                yield return null;
            }
            SetHandleAngle(to);
            moving = false;
            if (!notified)
            {
                isOn = turnOn;
                onToggled.Invoke(isOn);
            }
        }

        private void SetHandleAngle(float degrees)
        {
            if (handle != null) handle.localRotation = handleBase * Quaternion.Euler(degrees, 0f, 0f);
        }
    }
}
