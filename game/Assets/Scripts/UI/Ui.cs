using System;
using RPG.Core;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>화면 조각을 만드는 한 곳. 모든 창과 HUD가 이것만 써서 같은 그림체를 지킨다. 모양은 Resources/UI/Ui.uss가 정한다.</summary>
    public static class Ui
    {
        /// <summary>화면 전체를 덮는 뿌리. order가 큰 것이 위에 뜬다(HUD 0, 창 10, 물건 알림 20, 자막 28, 메뉴 30, 알림줄 40).</summary>
        public static VisualElement Root(GameObject host, int order)
        {
            var doc = host.AddComponent<UIDocument>(); doc.panelSettings = Resources.Load<PanelSettings>("UI/Panel"); doc.sortingOrder = order;
            VisualElement root = doc.rootVisualElement; root.styleSheets.Add(Resources.Load<StyleSheet>("UI/Ui")); root.AddToClassList("root"); Tongue(root); void Turned() => Tongue(root); root.RegisterCallback<AttachToPanelEvent>(_ => { Loc.Changed -= Turned; Loc.Changed += Turned; }); root.RegisterCallback<DetachFromPanelEvent>(_ => Loc.Changed -= Turned); Loc.Changed += Turned; root.pickingMode = PickingMode.Ignore; RPG.Audio.UiSounds.Listen(root); return root;
        }
        /// <summary>말마다 글꼴이 다르다. 글자 모양은 Ui.uss의 lang-*가 정한다.</summary>
        private static void Tongue(VisualElement root) { for (int k = 0; k < 4; k++) root.EnableInClassList(Tongues[k], k == (int)Loc.Now); }
        private static readonly string[] Tongues = { "lang-ko", "lang-en", "lang-ja", "lang-zh" };
        public static VisualElement Box(VisualElement parent, string css) { var e = new VisualElement(); Add(parent, e, css); return e; }
        /// <summary>제목 줄이 있는 창. 돌려주는 것은 내용이 들어갈 자리.</summary>
        public static VisualElement Panel(VisualElement parent, string title, string css = "") { VisualElement p = Box(parent, "panel " + css); Text(p, title, "panel-title"); return Box(p, "panel-body"); }
        public static Label Text(VisualElement parent, string text, string css = "text") { var e = new Words { text = text }; Add(parent, e, css); return e; }
        public static Button Button(VisualElement parent, string text, Action click, string css = "") { var e = new Press(click) { text = text }; Add(parent, e, "button " + css); return e; }
        /// <summary>채워지는 막대. 돌려주는 것의 너비를 Fill로 바꾼다.</summary>
        public static VisualElement Bar(VisualElement parent, string css = "") => Box(Box(parent, "bar " + css), "bar-fill");
        public static void Fill(VisualElement bar, float t) => bar.style.width = Length.Percent(Mathf.Clamp01(t) * 100f);
        public static ScrollView List(VisualElement parent, string css = "") { var e = new ScrollView(); Add(parent, e, "list " + css); return e; }
        public static void Show(VisualElement e, bool on) => e.style.display = on ? DisplayStyle.Flex : DisplayStyle.None;

        private static void Add(VisualElement parent, VisualElement e, string css) { foreach (string c in css.Split(' ')) if (c.Length > 0) e.AddToClassList(c); parent?.Add(e); }
    }

    /// <summary>한국어로 받아 지금 말로 보이는 글. 말이 바뀌면 스스로 고쳐 쓴다. text를 읽으면 보이는 글이 나온다(너비를 그것으로 잰다). 받은 한국어는 Raw.</summary>
    public sealed class Words : Label
    {
        private string raw = "";
        public Words() { RegisterCallback<AttachToPanelEvent>(_ => { Loc.Changed -= Again; Loc.Changed += Again; Again(); }); RegisterCallback<DetachFromPanelEvent>(_ => Loc.Changed -= Again); }
        public override string text { get => base.text; set { if (raw == value) return; raw = value; base.text = Loc.T(value); } }
        /// <summary>받은 한국어.</summary>
        public string Raw => raw ?? "";
        private void Again() => base.text = Loc.T(raw);
    }

    /// <summary>Words와 같은 단추.</summary>
    public sealed class Press : Button
    {
        private string raw = "";
        public Press(Action click) : base(click) { RegisterCallback<AttachToPanelEvent>(_ => { Loc.Changed -= Again; Loc.Changed += Again; Again(); }); RegisterCallback<DetachFromPanelEvent>(_ => Loc.Changed -= Again); }
        public override string text { get => base.text; set { if (raw == value) return; raw = value; base.text = Loc.T(value); } }
        /// <summary>받은 한국어.</summary>
        public string Raw => raw ?? "";
        private void Again() => base.text = Loc.T(raw);
    }

    /// <summary>창이 열려 있는지 한 곳에서 센다. 창이 열리면 커서가 풀리고 이동·사격이 멈춘다.</summary>
    public static class UiFocus
    {
        private static int open;
        public static bool Busy => open > 0;
        public static event Action<bool> Changed;
        public static void Push() { if (++open == 1) Set(true); }
        public static void Pop() { if (open > 0 && --open == 0) Set(false); }
        private static void Set(bool busy) { UnityEngine.Cursor.lockState = busy ? CursorLockMode.None : CursorLockMode.Locked; UnityEngine.Cursor.visible = busy; Changed?.Invoke(busy); }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { open = 0; Changed = null; SceneManager.sceneLoaded -= Clear; SceneManager.sceneLoaded += Clear; }
        /// <summary>창을 연 채 장면이 바뀌면 센 것이 남는다. 장면을 넘어 사는 창(GameMenu)은 불러온 뒤 스스로 닫거나 다시 연다.</summary>
        private static void Clear(Scene s, LoadSceneMode mode) { if (mode == LoadSceneMode.Single && open > 0) { open = 0; Set(false); } }
    }
}
