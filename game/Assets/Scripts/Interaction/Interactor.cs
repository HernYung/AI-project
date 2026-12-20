using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Interaction
{
    /// <summary>
    /// 화면 중앙(시선)의 상호작용 대상을 찾고, E 키(게임패드 왼쪽 버튼)로 작동시킨다.
    /// 플레이어 오브젝트에 붙인다. 안내 문구와 조준점은 임시로 IMGUI로 그린다.
    /// </summary>
    public class Interactor : MonoBehaviour
    {
        [Tooltip("시선 출발점. 비워 두면 자식 Camera를 쓴다.")]
        [SerializeField] private Transform viewOrigin;
        [SerializeField] private float range = 2.5f;
        [SerializeField] private LayerMask layers = ~0;

        private InputAction interactAction;
        private GUIStyle promptStyle;

        /// <summary>지금 바라보고 있는 대상. 없으면 null.</summary>
        public IInteractable Current { get; private set; }

        private void Awake()
        {
            if (viewOrigin == null)
            {
                Camera cam = GetComponentInChildren<Camera>();
                if (cam != null) viewOrigin = cam.transform;
            }
            interactAction = new InputAction("Interact", InputActionType.Button, "<Keyboard>/e");
            interactAction.AddBinding("<Gamepad>/buttonWest");
        }

        private void OnEnable() => interactAction.Enable();
        private void OnDisable() => interactAction.Disable();
        private void OnDestroy() => interactAction.Dispose();

        private void Update()
        {
            Current = FindTarget();
            if (Current != null && Current.CanInteract && interactAction.WasPressedThisFrame())
            {
                Current.Interact(this);
            }
        }

        private IInteractable FindTarget()
        {
            if (viewOrigin == null) return null;
            // 시작점이 플레이어 캡슐 안이라 플레이어 자신은 맞지 않는다.
            if (!Physics.Raycast(viewOrigin.position, viewOrigin.forward, out RaycastHit hit, range, layers, QueryTriggerInteraction.Ignore))
            {
                return null;
            }
            return hit.collider.GetComponentInParent<IInteractable>();
        }

        private void OnGUI()
        {
            if (Cursor.lockState != CursorLockMode.Locked) return;

            // 조준점
            float cx = Screen.width * 0.5f;
            float cy = Screen.height * 0.5f;
            Color dotColor = Current != null ? new Color(1f, 0.85f, 0.3f, 0.95f) : new Color(1f, 1f, 1f, 0.6f);
            Color previous = GUI.color;
            GUI.color = dotColor;
            GUI.DrawTexture(new Rect(cx - 2f, cy - 2f, 4f, 4f), Texture2D.whiteTexture);
            GUI.color = previous;

            if (Current == null) return;

            promptStyle ??= new GUIStyle(GUI.skin.label)
            {
                alignment = TextAnchor.MiddleCenter,
                fontSize = Mathf.RoundToInt(Screen.height * 0.025f),
            };
            string text = $"[E] {Current.Prompt}";
            var rect = new Rect(cx - 300f, cy + 24f, 600f, 40f);
            // 네온처럼 밝은 배경에서도 읽히도록 반투명 검은 띠와 그림자를 먼저 그린다.
            Vector2 size = promptStyle.CalcSize(new GUIContent(text));
            GUI.color = new Color(0f, 0f, 0f, 0.55f);
            GUI.DrawTexture(new Rect(cx - size.x * 0.5f - 12f, rect.center.y - size.y * 0.5f - 4f, size.x + 24f, size.y + 8f), Texture2D.whiteTexture);
            GUI.color = previous;
            promptStyle.normal.textColor = new Color(0f, 0f, 0f, 0.75f);
            GUI.Label(new Rect(rect.x + 1.5f, rect.y + 1.5f, rect.width, rect.height), text, promptStyle);
            promptStyle.normal.textColor = Current.CanInteract ? Color.white : new Color(1f, 1f, 1f, 0.4f);
            GUI.Label(rect, text, promptStyle);
        }
    }
}
