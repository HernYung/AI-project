using RPG.Player;
using RPG.Core;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Interaction
{
    /// <summary>
    /// 화면 중앙(시선)의 상호작용 대상을 찾고, E 키(게임패드 왼쪽 버튼)로 작동시킨다.
    /// 플레이어 오브젝트에 붙인다. 안내 문구와 조준점은 Hud가 그린다.
    /// </summary>
    public class Interactor : MonoBehaviour
    {
        [Tooltip("시선 출발점. 비워 두면 자식 Camera를 쓴다.")]
        [SerializeField] private Transform viewOrigin;
        [SerializeField] private float range = 2.5f;

        private InputAction interactAction;

        /// <summary>지금 바라보고 있는 대상. 없으면 null.</summary>
        public IInteractable Current { get; private set; }

        private void Awake()
        {
            if (viewOrigin == null)
            {
                Camera cam = GetComponentInChildren<Camera>();
                if (cam != null) viewOrigin = cam.transform;
            }
            interactAction = GameInput.Make("Interact");
        }

        private void OnEnable() => interactAction.Enable();
        private void OnDisable() => interactAction.Disable();
        private void OnDestroy() => interactAction.Dispose();

        private void Update()
        {
            Current = PlayerState.CanAct ? FindTarget() : null; // 쓰러졌거나, 차에 탔거나, 창이 열렸으면 아무것도 누르지 못한다
            if (Current != null && Current.CanInteract && interactAction.WasPressedThisFrame())
            {
                Current.Interact(this);
            }
        }

        private IInteractable FindTarget()
        {
            if (viewOrigin == null) return null;
            // 눈이 캡슐 위에 있어 내려다보면 제 몸이 먼저 맞는다. 제 몸은 건너뛴다.
            if (!RPG.Weapons.Area.Ray(viewOrigin.position, viewOrigin.forward, out RaycastHit hit, range, gameObject))
            {
                return null;
            }
            return hit.collider.GetComponentInParent<IInteractable>();
        }

    }
}
