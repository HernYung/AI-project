using RPG.UI;
using RPG.Core;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Player
{
    /// <summary>
    /// 1인칭 이동과 시점 조작.
    /// - 키보드·마우스: WASD 이동, 마우스 시점, Space 점프, 왼쪽 Shift 달리기, C 앉기·일어서기(키는 설정에서 바꾼다). Esc는 GameMenu가 받는다
    /// - 게임패드: 왼쪽 스틱 이동, 오른쪽 스틱 시점, 아래 버튼 점프, 왼쪽 스틱 누르기 달리기
    /// 입력은 새 Input System을 코드에서 직접 정의한다. 입력 에셋이 없어도 동작한다.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public partial class FirstPersonController : MonoBehaviour, ISaved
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
        [Tooltip("앉았을 때의 키(m), 눈이 내려오는 거리(m), 걷기에 견준 빠르기")]
        [SerializeField] private float crouchHeight = 1.2f;
        [SerializeField] private float crouchEye = 0.6f, crouchSpeed = 0.42f;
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
        private InputAction lockCursorAction;
        private InputAction crouchAction;

        private Vector3 horizontalVelocity;
        private float verticalVelocity;
        private Vector3 shove;
        /// <summary>몸을 떠민다(m/s). 0.2초쯤에 걸쳐 잦아든다.</summary>
        public void Shove(Vector3 push) => shove = Vector3.ClampMagnitude(shove + push, 6f);
        private float pitch;
        private bool grounded;
        private bool low;
        private float sunk, standHeight, standCenter, standEye;
        private float lastGroundedTime = float.NegativeInfinity;
        private float lastJumpPressedTime = float.NegativeInfinity;

        /// <summary>시점 감도 배율. 조준경으로 확대할 때 줄인다.</summary>
        public float LookScale { get; set; } = 1f;
        /// <summary>지난번 제 걸음에서 바닥에 닿았는가. controller.isGrounded는 승강기나 밀림이 몸을 옮기면 바닥에 있어도 false가 된다.</summary>
        public bool IsGrounded => grounded;
        /// <summary>앉아 있는가. 머리 위가 막히면 일어서지 못하고 앉은 채로 있다.</summary>
        public bool Crouching => low;
        public Vector3 Velocity => horizontalVelocity + Vector3.up * verticalVelocity;

        private void Awake()
        {
            controller = GetComponent<CharacterController>(); RPG.Effects.FootDust.On(gameObject, 0.8f, 0.11f, 1f);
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
            standHeight = controller.height; standCenter = controller.center.y; standEye = cameraPivot != null ? cameraPivot.localPosition.y : 0f;
            view = cameraPivot != null ? cameraPivot.GetComponentInChildren<Camera>() : null; ApplySettings(); GameSettings.Changed += ApplySettings;
            CreateActions();
        }

        private Camera view;
        private void ApplySettings() { if (view != null) view.fieldOfView = GameSettings.Now.fov; }

        private void CreateActions()
        {
            moveAction = GameInput.MakeMove();

            mouseLookAction = new InputAction("MouseLook", InputActionType.Value, "<Mouse>/delta");
            stickLookAction = new InputAction("StickLook", InputActionType.Value, "<Gamepad>/rightStick");

            jumpAction = GameInput.Make("Jump");
            sprintAction = GameInput.Make("Sprint");
            crouchAction = GameInput.Make("Crouch");
            lockCursorAction = new InputAction("LockCursor", InputActionType.Button, "<Mouse>/leftButton");
        }

        private void OnEnable()
        {
            SetActionsEnabled(true);
            SetCursorLocked(true);
        }

        private void OnDisable()
        {
            EndVault(); low = false; Sink(0f);
            SetActionsEnabled(false);
            SetCursorLocked(false);
        }

        private void OnDestroy()
        {
            GameSettings.Changed -= ApplySettings;
            moveAction?.Dispose();
            mouseLookAction?.Dispose();
            stickLookAction?.Dispose();
            jumpAction?.Dispose();
            sprintAction?.Dispose();
            crouchAction?.Dispose();
            lockCursorAction?.Dispose();
        }

        [System.Serializable] private struct Saved { public Vector3 at; public float yaw, pitch; public bool low; }
        public string Capture() => JsonUtility.ToJson(new Saved { at = transform.position, yaw = transform.eulerAngles.y, pitch = pitch, low = low });
        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); bool on = controller.enabled; controller.enabled = false; transform.SetPositionAndRotation(s.at, Quaternion.Euler(0f, s.yaw, 0f)); controller.enabled = on;
            low = s.low; Sink(low ? 1f : 0f); pitch = s.pitch; horizontalVelocity = Vector3.zero; verticalVelocity = 0f; if (cameraPivot != null && cameraPivot.parent == transform) cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
        }

        private void SetActionsEnabled(bool enabled)
        {
            InputAction[] actions =
            {
                moveAction, mouseLookAction, stickLookAction, jumpAction,
                sprintAction, crouchAction, lockCursorAction,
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
            bool free = PlayerState.CanMove;
            if (free && Cursor.lockState == CursorLockMode.Locked)
            {
                Look();
            }
            if (Vaulting) { StepVault(); PlayerState.Fell(transform.position); return; }
            Crouch(free);
            if (free && !PlayerFeel.Locked && jumpAction.WasPressedThisFrame() && moveAction.ReadValue<Vector2>().y > 0.3f && TryVault()) return;
            Move(free);
            PlayerState.Fell(transform.position);
        }

        private void HandleCursor()
        {
            if (UiFocus.Busy) return; // 창이 열린 동안 커서는 UiFocus 것이다
            if (Cursor.lockState != CursorLockMode.Locked && lockCursorAction.WasPressedThisFrame())
            {
                SetCursorLocked(true);
            }
        }

        private void Look()
        {
            if (cameraPivot == null) return;

            Vector2 mouse = mouseLookAction.ReadValue<Vector2>() * (mouseSensitivity * GameSettings.Now.mouse * LookScale);
            Vector2 stick = stickLookAction.ReadValue<Vector2>() * (gamepadLookSpeed * GameSettings.Now.stick * LookScale * Time.deltaTime);
            Vector2 delta = (mouse + stick) * PlayerFeel.Look;

            transform.Rotate(0f, delta.x, 0f, Space.Self);
            if (GameSettings.Now.invertY) delta.y = -delta.y;
            pitch = Mathf.Clamp(pitch - delta.y, minPitch, maxPitch);
            cameraPivot.localRotation = Quaternion.Euler(pitch, 0f, 0f);
        }

        /// <summary>누르면 앉고 다시 누르면 일어선다. 달리거나 뛰어도 일어선다.</summary>
        private void Crouch(bool free)
        {
            if (free && !PlayerFeel.Locked)
            {
                if (crouchAction.WasPressedThisFrame()) { if (!low) low = true; else if (HeadRoom()) low = false; }
                else if (low && (jumpAction.WasPressedThisFrame() || sprintAction.WasPressedThisFrame()) && HeadRoom()) low = false;
            }
            float to = low ? 1f : 0f; if (sunk != to) Sink(Mathf.MoveTowards(sunk, to, Time.deltaTime / 0.22f)); // 다 앉거나 선 뒤에는 카메라를 건드리지 않는다(연출이 쓴다)
        }

        private float grown, girth;
        /// <summary>몸의 키와 반폭이 평소보다 얼마나 큰가(m). 강화복이 부른다. 앉은 정도는 그대로다.</summary>
        public void Fit(float tall, float wide)
        {
            if (controller == null) return; float add = tall - grown; grown = tall; standHeight += add; standCenter += add * 0.5f; standEye += add; crouchHeight += add; controller.radius += wide - girth; girth = wide; float k = sunk; sunk = -1f; Sink(k);
        }

        private void Sink(float k)
        {
            if (sunk == k) return; sunk = k; float h = Mathf.Lerp(standHeight, crouchHeight, k); controller.height = h; Vector3 c = controller.center; c.y = standCenter - (standHeight - h) * 0.5f; controller.center = c; // 발은 제자리
            if (cameraPivot != null && cameraPivot.parent == transform) { Vector3 p = cameraPivot.localPosition; p.y = standEye - crouchEye * Mathf.SmoothStep(0f, 1f, k); cameraPivot.localPosition = p; }
        }

        private bool HeadRoom()
        {
            float r = controller.radius * 0.9f; Vector3 from = transform.TransformPoint(controller.center) + Vector3.up * (controller.height * 0.5f - r); return !Physics.SphereCast(from, r, Vector3.up, out _, standHeight - controller.height + 0.05f, ~0, QueryTriggerInteraction.Ignore);
        }

        /// <summary>free가 아니면 입력 없이 제자리에 선다(중력은 받는다).</summary>
        private void Move(bool free)
        {
            Vector2 input = free ? Vector2.ClampMagnitude(moveAction.ReadValue<Vector2>(), 1f) : Vector2.zero;

            // 달리기는 앞으로 갈 때만 적용한다.
            bool sprinting = !low && sprintAction.IsPressed() && input.y > 0.1f;
            float speed = (sprinting ? sprintSpeed * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.SprintSpeed] : walkSpeed * (low ? crouchSpeed : 1f)) * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.MoveSpeed] * PlayerFeel.Move;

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
            if (jumpAction.WasPressedThisFrame() && !PlayerFeel.Locked) lastJumpPressedTime = now;
            bool canJump = free && !low && now - lastGroundedTime <= coyoteTime && verticalVelocity <= 0f;
            if (canJump && now - lastJumpPressedTime <= jumpBufferTime)
            {
                verticalVelocity = Mathf.Sqrt(jumpHeight * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.JumpHeight] * -2f * gravity);
                lastJumpPressedTime = float.NegativeInfinity;
                lastGroundedTime = float.NegativeInfinity;
            }
            float before = verticalVelocity; shove = Vector3.Lerp(shove, Vector3.zero, 1f - Mathf.Exp(-5f * Time.deltaTime));
            verticalVelocity += gravity * Time.deltaTime;

            // 한 프레임의 앞뒤 속도를 평균해 움직인다. 그래야 점프 높이가 프레임 속도와 상관없이 같다.
            CollisionFlags flags = controller.Move((horizontalVelocity + shove + Vector3.up * ((before + verticalVelocity) * 0.5f)) * Time.deltaTime);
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
