using RPG.Items;
using RPG.Story;
using RPG.UI;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.Audio
{
    /// <summary>화면 조작음. Ui.Root가 Listen을 한 번 부르면 그 화면의 모든 단추에서 스침과 누름이 난다. 창 여닫이, 물건 줍기, 목표 알림, 일시정지도 여기서 듣는다.</summary>
    public class UiSounds : MonoBehaviour
    {
        private static VisualElement over;
        private static float quiet;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { over = null; quiet = 0f; }

        private void OnEnable() { UiFocus.Changed += Window; GameMenu.Paused += Pause; Inventory.Taken += Took; Inventory.Said += No; Objectives.Shown += Told; }
        private void OnDisable() { UiFocus.Changed -= Window; GameMenu.Paused -= Pause; Inventory.Taken -= Took; Inventory.Said -= No; Objectives.Shown -= Told; AudioListener.pause = false; }

        public static void Listen(VisualElement root)
        {
            root.RegisterCallback<PointerOverEvent>(e => Hover(ButtonOf(e.target))); root.RegisterCallback<FocusInEvent>(e => Hover(ButtonOf(e.target)));
            root.RegisterCallback<ClickEvent>(e => Click(ButtonOf(e.target))); root.RegisterCallback<NavigationSubmitEvent>(e => Click(ButtonOf(e.target)));
        }

        private static Button ButtonOf(IEventHandler target) => target as Button ?? (target as VisualElement)?.GetFirstAncestorOfType<Button>();
        private static void Hover(Button b) { if (b == over) return; over = b; if (b != null && b.enabledInHierarchy && Time.unscaledTime > quiet) Sound.Flat("ui/hover"); }
        private static void Click(Button b) { if (b == null) return; quiet = Time.unscaledTime + 0.12f; Sound.Flat(b.ClassListContains("do") ? "ui/confirm" : "ui/click"); } // do = 되돌리기 어려운 일(시술, 만들기)

        private static void Window(bool open) { quiet = Time.unscaledTime + 0.25f; Sound.Flat(open ? "ui/open" : "ui/close"); }
        private static void Pause(bool on) => AudioListener.pause = on; // 화면음은 ignoreListenerPause라 그대로 난다
        private static void Took(ItemData item, int count) => Sound.Flat("ui/pickup");
        private static void No(string why) => Sound.Flat("ui/deny");
        private static void Told(string title, string text) { if (!string.IsNullOrEmpty(title)) Sound.Flat("ui/notice"); }
    }
}
