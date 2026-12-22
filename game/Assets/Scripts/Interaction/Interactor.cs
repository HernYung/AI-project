using RPG.Player;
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

        private InputAction interactAction;
        private GUIStyle promptStyle;
        private readonly GUIContent promptText = new GUIContent();
        private string shownPrompt;
        private int styledFor;

        /// <summary>지금 바라보고 있는 대상. 없으면 null.</summary>
        public IInteractable Current { get; private set; }

        private void Awake()
        {
            useGUILayout = false;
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

        private void OnGUI()
        {
            if (Event.current.type != EventType.Repaint || Cursor.lockState != CursorLockMode.Locked) return;

            // 조준점
            float cx = Screen.width * 0.5f;
            float cy = Screen.height * 0.5f;
            Color dotColor = Current != null ? new Color(1f, 0.85f, 0.3f, 0.95f) : new Color(1f, 1f, 1f, 0.6f);
            Color previous = GUI.color;
            GUI.color = dotColor;
            GUI.DrawTexture(new Rect(cx - 2f, cy - 2f, 4f, 4f), Texture2D.whiteTexture);
            GUI.color = previous;

            if (Current == null) return;

            if (styledFor != Screen.height) { styledFor = Screen.height; promptStyle = null; } // 창 크기가 바뀌면 글자도 다시
            promptStyle ??= new GUIStyle(GUI.skin.label)
            {
                alignment = TextAnchor.MiddleCenter,
                fontSize = Mathf.RoundToInt(Screen.height * 0.025f),
            };
            string prompt = Current.Prompt; if (prompt != shownPrompt) { shownPrompt = prompt; promptText.text = "[E] " + prompt; }
            var rect = new Rect(cx - 300f, cy + 24f, 600f, 40f);
            // 네온처럼 밝은 배경에서도 읽히도록 반투명 검은 띠와 그림자를 먼저 그린다.
            Vector2 size = promptStyle.CalcSize(promptText);
            GUI.color = new Color(0f, 0f, 0f, 0.55f);
            GUI.DrawTexture(new Rect(cx - size.x * 0.5f - 12f, rect.center.y - size.y * 0.5f - 4f, size.x + 24f, size.y + 8f), Texture2D.whiteTexture);
            GUI.color = previous;
            promptStyle.normal.textColor = new Color(0f, 0f, 0f, 0.75f);
            GUI.Label(new Rect(rect.x + 1.5f, rect.y + 1.5f, rect.width, rect.height), promptText, promptStyle);
            promptStyle.normal.textColor = Current.CanInteract ? Color.white : new Color(1f, 1f, 1f, 0.4f);
            GUI.Label(rect, promptText, promptStyle);
        }
    }
}
