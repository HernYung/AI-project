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

        /// <summary>무엇을 눌렀다. 함께 하기가 다른 사람에게 알릴 때를 안다.</summary>
        public static event System.Action<IInteractable> Used;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => Used = null;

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
                Press(Current);
        }

        /// <summary>누른 것과 같다. 함께 하는 사람에게도 알려진다.</summary>
        internal void Press(IInteractable what) { Used?.Invoke(what); what.Interact(this); }

        private IInteractable FindTarget()
        {
            if (viewOrigin == null) return null;
            // 눈이 캡슐 위에 있어 내려다보면 제 몸이 먼저 맞는다. 제 몸은 건너뛴다.
            bool struck = RPG.Weapons.Area.Ray(viewOrigin.position, viewOrigin.forward, out RaycastHit hit, range, gameObject);
            IInteractable straight = struck ? hit.collider.GetComponentInParent<IInteractable>() : null; if (RPG.Items.Suction.Flying(straight as Component) || straight is RPG.Items.OreVein && (RPG.Creatures.Resonance.Swarming || ReferenceEquals(straight, RPG.Items.OreVein.Working))) straight = null; return straight != null && straight.CanInteract ? straight : Beside(struck ? hit.distance : range) ?? straight; // 쓸 수 없는 것보다 곁의 집을 물건이 먼저다
        }

        private const float Slack = 0.16f; // 시선에서 이만큼 빗나가도 집힌다(m)
        private static readonly Collider[] around = new Collider[24];

        /// <summary>바로 맞은 것이 없으면 시선 곁의 작은 물건을 고른다. 다른 것에 가린 것은 고르지 않는다.</summary>
        private IInteractable Beside(float far)
        {
            Vector3 eye = viewOrigin.position, ahead = viewOrigin.forward; int n = Physics.OverlapCapsuleNonAlloc(eye + ahead * 0.3f, eye + ahead * Mathf.Max(0.3f, far), Slack, around, ~0, QueryTriggerInteraction.Ignore); RPG.Items.Pickup best = null; float least = float.MaxValue;
            for (int i = 0; i < n; i++)
            {
                var p = around[i].GetComponentInParent<RPG.Items.Pickup>(); if (p == null || RPG.Items.Suction.Flying(p)) continue; Vector3 to = around[i].bounds.center - eye; float off = Vector3.Cross(ahead, to).magnitude; if (off >= least || to.magnitude > range + 0.2f) continue;
                if (RPG.Weapons.Area.Ray(eye, to, out RaycastHit seen, to.magnitude + 0.05f, gameObject) && seen.collider.GetComponentInParent<RPG.Items.Pickup>() != p) continue; best = p; least = off;
            }
            return best;
        }

    }
}
