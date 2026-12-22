using RPG.UI;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Player
{
    /// <summary>
    /// 1인칭 이동과 시점 조작.
    /// - 키보드·마우스: WASD 이동, 마우스 시점, Space 점프, 왼쪽 Shift 달리기, Esc 커서 풀기, 왼쪽 클릭 커서 다시 잠금
    /// - 게임패드: 왼쪽 스틱 이동, 오른쪽 스틱 시점, 아래 버튼 점프, 왼쪽 스틱 누르기 달리기
    /// 입력은 새 Input System을 코드에서 직접 정의한다. 입력 에셋이 없어도 동작한다.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public class FirstPersonController : MonoBehaviour
    {
        [Header("참조")]
        [Tooltip("상하 회전을 받는 카메라(또는 카메라의 부모). 비워 두면 자식 Camera를 찾는다.")]
        [SerializeField] private Transform cameraPivot;

        [Header("이동")]
        [SerializeField] private float walkSpeed = 4.5f;
        [SerializeField] private float sprintSpeed = 7.5f;
        [Tooltip("지상 가속도 (m/s²)")]
        [SerializeField] private float groundAcceleration = 40f;
        [Tooltip("공중 가속도 (m/s²). 낮을수록 공중 조작이 둔하다.")]
        [SerializeField] private float airAcceleration = 8f;
        [SerializeField] private float jumpHeight = 1.2f;
        [SerializeField] private float gravity = -20f;
        [Tooltip("땅에서 떨어진 직후에도 점프를 받아 주는 시간(초)")]
        [SerializeField] private float coyoteTime = 0.1f;
        [Tooltip("착지 직전에 누른 점프를 기억해 두는 시간(초)")]
        [SerializeField] private float jumpBufferTime = 0.1f;

        [Header("시점")]
        [Tooltip("마우스 1픽셀당 회전 각도(도)")]
        [SerializeField] private float mouseSensitivity = 0.1f;
        [Tooltip("게임패드 스틱 최대 회전 속도(도/초)")]
        [SerializeField] private float gamepadLookSpeed = 180f;
        [SerializeField] private float minPitch = -85f;
        [SerializeField] private float maxPitch = 85f;

        private CharacterController controller;
        private InputAction moveAction;
        private InputAction mouseLookAction;
        private InputAction stickLookAction;
        private InputAction jumpAction;
        private InputAction sprintAction;
        private InputAction unlockCursorAction;
        private InputAction lockCursorAction;

        private Vector3 horizontalVelocity;
        private float verticalVelocity;
        private float pitch;
        private bool grounded;
        private float lastGroundedTime = float.NegativeInfinity;
        private float lastJumpPressedTime = float.NegativeInfinity;

        /// <summary>시점 감도 배율. 조준경으로 확대할 때 줄인다.</summary>
        public float LookScale { get; set; } = 1f;
        /// <summary>지난번 제 걸음에서 바닥에 닿았는가. controller.isGrounded는 승강기나 밀림이 몸을 옮기면 바닥에 있어도 false가 된다.</summary>
        public bool IsGrounded => grounded;
        public Vector3 Velocity => horizontalVelocity + Vector3.up * verticalVelocity;

        private void Awake()
        {
            controller = GetComponent<CharacterController>();
            // 기본값(0.001)이면 초고프레임에서 바닥으로 누르는 이동이 무시돼 isGrounded가 끊긴다(2000fps에서 점프 실패, devlog/pc/2026-12-16).
            controller.minMoveDistance = 0f;
            if (cameraPivot == null)
            {
                Camera cam = GetComponentInChildren<Camera>();
                if (cam != null) cameraPivot = cam.transform;
            }
            if (cameraPivot == null)
            {
                Debug.LogError($"{nameof(FirstPersonController)}: 카메라를 찾지 못했습니다. cameraPivot을 지정하세요.", this);
            }
            else
            {
                pitch = NormalizeAngle(cameraPivot.localEulerAngles.x);
            }
            CreateActions();
        }

        private void CreateActions()
        {
            moveAction = new InputAction("Move", InputActionType.Value);
            moveAction.AddCompositeBinding("2DVector")
                .With("Up", "<Keyboard>/w")
                .With("Down", "<Keyboard>/s")
                .With("Left", "<Keyboard>/a")
                .With("Right", "<Keyboard>/d");
            moveAction.AddBinding("<Gamepad>/leftStick");

            mouseLookAction = new InputAction("MouseLook", InputActionType.Value, "<Mouse>/delta");
            stickLookAction = new InputAction("StickLook", InputActionType.Value, "<Gamepad>/rightStick");

            jumpAction = new InputAction("Jump", InputActionType.Button, "<Keyboard>/space");
            jumpAction.AddBinding("<Gamepad>/buttonSouth");

            sprintAction = new InputAction("Sprint", InputActionType.Button, "<Keyboard>/leftShift");
            sprintAction.AddBinding("<Gamepad>/leftStickPress");

            unlockCursorAction = new InputAction("UnlockCursor", InputActionType.Button, "<Keyboard>/escape");
            lockCursorAction = new InputAction("LockCursor", InputActionType.Button, "<Mouse>/leftButton");
        }

        private void OnEnable()
        {
            SetActionsEnabled(true);
            SetCursorLocked(true);
        }

        private void OnDisable()
        {
            SetActionsEnabled(false);
            SetCursorLocked(false);
        }

        private void OnDestroy()
        {
            moveAction?.Dispose();
            mouseLookAction?.Dispose();
            stickLookAction?.Dispose();
            jumpAction?.Dispose();
            sprintAction?.Dispose();
            unlockCursorAction?.Dispose();
            lockCursorAction?.Dispose();
        }

        private void SetActionsEnabled(bool enabled)
        {
            InputAction[] actions =
            {
                moveAction, mouseLookAction, stickLookAction, jumpAction,
                sprintAction, unlockCursorAction, lockCursorAction,
            };
            foreach (InputAction action in actions)
            {
                if (action == null) continue;
                if (enabled) action.Enable();
                else action.Disable();
            }
        }

        private void Update()
        {
            HandleCursor();
            bool free = PlayerState.CanAct;
            if (free && Cursor.lockState == CursorLockMode.Locked)
            {
                Look();
            }
            Move(free);
            PlayerState.Fell(transform.position);
        }

        private void HandleCursor()
        {
            if (UiFocus.Busy) return; // 창이 열린 동안 커서는 UiFocus 것이다
            if (unlockCursorAction.WasPressedThisFrame())
            {
                SetCursorLocked(false);
            }
            else if (Cursor.lockState != CursorLockMode.Locked && lockCursorAction.WasPressedThisFrame())
            {
                SetCursorLocked(true);
            }
        }

        private void Look()
        {
            if (cameraPivot == null) return;

            Vector2 mouse = mouseLookAction.ReadValue<Vector2>() * (mouseSensitivity * LookScale);
            Vector2 stick = stickLookAction.ReadValue<Vector2>() * (gamepadLookSpeed * LookScale * Time.deltaTime);
            Vector2 delta = mouse + stick;

            transform.Rotate(0f, delta.x, 0f, Space.Self);
            pitch = Mathf.Clamp(pitch - delta.y, minPitch, maxPitch);
            cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
        }

        /// <summary>free가 아니면 입력 없이 제자리에 선다(중력은 받는다).</summary>
        private void Move(bool free)
        {
            Vector2 input = free ? Vector2.ClampMagnitude(moveAction.ReadValue<Vector2>(), 1f) : Vector2.zero;

            // 달리기는 앞으로 갈 때만 적용한다.
            bool sprinting = sprintAction.IsPressed() && input.y > 0.1f;
            float speed = sprinting ? sprintSpeed : walkSpeed;

            Vector3 targetVelocity = (transform.right * input.x + transform.forward * input.y) * speed;
            float acceleration = grounded ? groundAcceleration : airAcceleration;
            horizontalVelocity = Vector3.MoveTowards(horizontalVelocity, targetVelocity, acceleration * Time.deltaTime);

            if (grounded && verticalVelocity < 0f)
            {
                // 경사와 계단에서 바닥에 붙어 있도록 약하게 누른다.
                verticalVelocity = -2f;
            }
            // 점프 판정에 짧은 여유를 둔다. 프레임 길이와 상관없이, 착지 직전·이탈 직후 입력도 받아 준다.
            float now = Time.time;
            if (grounded) lastGroundedTime = now;
            if (jumpAction.WasPressedThisFrame()) lastJumpPressedTime = now;
            bool canJump = free && now - lastGroundedTime <= coyoteTime && verticalVelocity <= 0f;
            if (canJump && now - lastJumpPressedTime <= jumpBufferTime)
            {
                verticalVelocity = Mathf.Sqrt(jumpHeight * -2f * gravity);
                lastJumpPressedTime = float.NegativeInfinity;
                lastGroundedTime = float.NegativeInfinity;
            }
            float before = verticalVelocity;
            verticalVelocity += gravity * Time.deltaTime;

            // 한 프레임의 앞뒤 속도를 평균해 움직인다. 그래야 점프 높이가 프레임 속도와 상관없이 같다.
            CollisionFlags flags = controller.Move((horizontalVelocity + Vector3.up * ((before + verticalVelocity) * 0.5f)) * Time.deltaTime);
            grounded = (flags & CollisionFlags.Below) != 0;
            if ((flags & CollisionFlags.Above) != 0 && verticalVelocity > 0f)
            {
                // 천장에 부딪히면 상승을 멈춘다.
                verticalVelocity = 0f;
            }
        }

        private static void SetCursorLocked(bool locked)
        {
            if (UiFocus.Busy) return;
            Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !locked;
        }

        private static float NormalizeAngle(float degrees)
        {
            degrees %= 360f;
            return degrees > 180f ? degrees - 360f : degrees;
        }
    }
}
