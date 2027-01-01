using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Player;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 첫 화면, 일시정지, 설정, 조작 키. 저절로 생기고 장면이 바뀌어도 남는다. 장면 이름이 Title이면 첫 화면을 띄우고, 그 밖에는 Esc나 Start로 일시정지를 연다.
    /// 다른 체계는 Items에 항목을 더하고(저장, 불러오기) Page로 제 화면을 얹는다. 모두 방향키나 스틱, 확인(Enter, A), 뒤로(Esc, B)로 움직인다.
    /// </summary>
    public class GameMenu : MonoBehaviour
    {
        public const string TitleScene = "Title";
        private const string WorkName = "FirstPersonRPG"; // 게임 이름이 정해지기 전의 개발용 이름. 첫 화면에는 보이지 않고 자리만 비워 둔다. PlayerSettings의 이름을 바꾸면 그 이름이 나온다
        /// <summary>처음 시작할 장면.</summary>
        public static string FirstScene { get; set; } = "Region01";
        /// <summary>첫 화면이나 일시정지에 더하는 항목. shown이 거짓이면 숨는다.</summary>
        public class Item { public string label; public bool title, pause; public Func<bool> shown; public Action click; }
        public static readonly List<Item> Items = new List<Item>();
        /// <summary>"새로 시작"이 하는 일. 저장 체계가 바꾼다.</summary>
        public static Action NewGame { get; set; }
        /// <summary>일시정지가 걸리고 풀릴 때. 소리가 듣는다.</summary>
        public static event Action<bool> Paused;
        public static bool Open => i != null && i.pages.Count > 0;

        private static readonly string[] Tabs = { "화면", "소리", "조작", "조작 키", "접근성" };
        private static readonly string[] Qualities = { "낮음", "보통", "높음", "최고" }, Sizes = { "끔", "작게", "보통", "크게" }, Aids = { "끔", "적색약", "녹색약", "청색약" }, Sounds = { "전체", "효과음", "음성", "음악" };
        private const float KeepSeconds = 12f;

        private static GameMenu i;
        private readonly List<Action> pages = new List<Action>(); // 뒤로 가면 앞 화면을 다시 그린다
        private readonly List<Vector2Int> screens = new List<Vector2Int>();
        private VisualElement root, box, asking;
        private Label keepText; private float keepUntil; private int keepShown;
        private VisualElement last, titleBack; // titleBack: 첫 화면의 풍경. 천천히 다가가며 흐른다
        private InputAction pause, back, tabLeft, tabRight;
        private bool title, stopped; private int tab, focusFrame, wantW, wantH; private bool wantWindow, inSettings; private float timeWas = 1f, quietUntil;

        // ---------- 생기기 ----------
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { i = null; Items.Clear(); NewGame = null; Paused = null; FirstScene = "Region01"; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin() { var go = new GameObject("GameMenu"); DontDestroyOnLoad(go); i = go.AddComponent<GameMenu>(); if (SceneManager.GetActiveScene().name == TitleScene) i.ShowTitle(); }

        private void Awake()
        {
            root = Ui.Root(gameObject, 30); SceneManager.sceneLoaded += OnScene; UiFocus.Changed += OnFocus;
            pause = Keys("Pause", "<Keyboard>/escape", "<Gamepad>/start"); back = Keys("Back", "<Keyboard>/escape", "<Gamepad>/buttonEast"); tabLeft = Keys("TabLeft", "<Keyboard>/pageUp", "<Gamepad>/leftShoulder"); tabRight = Keys("TabRight", "<Keyboard>/pageDown", "<Gamepad>/rightShoulder");
        }
        private static InputAction Keys(string name, string key, string pad) { var a = new InputAction(name, InputActionType.Button, key); a.AddBinding(pad); a.Enable(); return a; }
        private void OnDestroy() { SceneManager.sceneLoaded -= OnScene; UiFocus.Changed -= OnFocus; pause.Dispose(); back.Dispose(); tabLeft.Dispose(); tabRight.Dispose(); if (stopped) Time.timeScale = 1f; }
        private void OnFocus(bool busy) => focusFrame = Time.frameCount;
        private void OnScene(Scene s, LoadSceneMode mode) { if (mode != LoadSceneMode.Single) return; Close(); if (s.name == TitleScene) ShowTitle(); }
        private void OnApplicationFocus(bool on) { if (!on && !Application.isEditor && !Application.runInBackground && !UiFocus.Busy && FindFirstObjectByType<FirstPersonController>() != null) Pause(); } // 다른 창으로 가면 멈춘다

        // ---------- 열고 닫기 ----------
        public static void Pause() { if (i == null || Open) return; i.title = false; i.Stop(true); i.Show(i.PausePage); }
        public static void Resume() { if (i != null && !i.title) i.Close(); }
        private void ShowTitle() { title = true; Show(TitlePage); }

        /// <summary>화면 하나를 얹는다. 뒤로 가면 앞 화면으로 돌아간다.</summary>
        public static void Page(string name, Action<VisualElement> build, string css = "w-m") => i?.Show(() => { VisualElement body = Ui.Panel(i.Shade(), name, css); build(body); i.Hint(false); });
        public static void Back() { if (i != null) i.GoBack(); }
        /// <summary>한 번 더 묻는다.</summary>
        public static void Confirm(string question, string yes, Action click) => i?.Show(() => { VisualElement body = Ui.Panel(i.Shade(), "확인", "warn w-m"); Ui.Text(body, question, "text gap"); Button no = Ui.Button(body, "취소", Back, "wide"); Ui.Button(body, yes, click, "wide danger"); i.First(no); });

        /// <summary>놀이 도중에 묻는다. 대답할 때까지 멈춘다.</summary>
        public static void Ask(string question, string yes, Action click)
        {
            if (i == null || Open) return; i.title = false; i.Stop(true); i.Show(() => { VisualElement body = Ui.Panel(i.Shade(), "확인", "warn w-m"); Ui.Text(body, question, "text gap"); Button no = Ui.Button(body, "아직", i.Close, "wide"); Ui.Button(body, yes, () => { i.Close(); click(); }, "wide"); i.First(no); });
        }

        private void Show(Action page) { if (pages.Count == 0) UiFocus.Push(); pages.Add(page); Draw(); }
        private void Draw() { root.Clear(); box = asking = null; keepText = null; last = null; inSettings = false; pages[^1](); if (last == null) { var b = root.Q<Button>(); if (b != null) First(b); } }
        private void GoBack()
        {
            if (keepText != null) { Revert(); return; } if (pages.Count > 1) { pages.RemoveAt(pages.Count - 1); Draw(); } else if (!title) Close();
        }
        private void Close() { if (pages.Count == 0) { Stop(false); return; } pages.Clear(); root.Clear(); box = asking = null; keepText = null; last = null; title = inSettings = false; Stop(false); UiFocus.Pop(); }
        private void Stop(bool on) { if (on == stopped) return; stopped = on; if (on) { timeWas = Time.timeScale; if (!RPG.Coop.Party.On) Time.timeScale = 0f; } else Time.timeScale = timeWas; // 함께 할 때는 세상이 멈추지 않는다
            Paused?.Invoke(on); }

        private VisualElement Shade() => Ui.Box(root, title ? "screen title-shade" : "screen");
        /// <summary>패드로 바로 움직일 수 있게 첫 항목을 잡는다.</summary>
        private void First(VisualElement e) { last = e; e.schedule.Execute(() => { if (e.panel != null) e.Focus(); }); }

        private void Update()
        {
            if (pages.Count == 0) { if (pause.WasPressedThisFrame() && !UiFocus.Busy && focusFrame != Time.frameCount && FindFirstObjectByType<FirstPersonController>() != null) Pause(); return; }
            if (title && titleBack?.panel != null) { float t = Time.unscaledTime * 0.045f; titleBack.style.scale = new Scale(Vector3.one * (1.06f + 0.025f * Mathf.Sin(t))); titleBack.style.translate = new Translate(Length.Percent(1.2f * Mathf.Sin(t * 0.7f)), Length.Percent(0.5f * Mathf.Cos(t))); }
            UnityEngine.Cursor.visible = !GameInput.Pad; if (keepText != null) CountKeep(); if (GameInput.Asking || Time.unscaledTime < quietUntil) return;
            if (focusFrame != Time.frameCount && (back.WasPressedThisFrame() || pause.WasPressedThisFrame())) { if (pause.WasPressedThisFrame() && !back.WasPressedThisFrame() && !title) Close(); else GoBack(); return; }
            if (inSettings && keepText == null) { int step = (tabRight.WasPressedThisFrame() ? 1 : 0) - (tabLeft.WasPressedThisFrame() ? 1 : 0); if (step != 0) { tab = (tab + step + Tabs.Length) % Tabs.Length; Draw(); } }
            var now = root.focusController?.focusedElement as VisualElement; if (now != null && root.Contains(now)) last = now; else if (last != null && last.panel != null) last.Focus(); // 빈 곳을 눌러 초점을 잃어도 패드가 멎지 않게
        }

        // ---------- 첫 화면과 일시정지 ----------
        private void TitlePage()
        {
            VisualElement full = Ui.Box(root, "screen title"); titleBack = Ui.Box(full, "load-back"); Loading.Cover(titleBack, "title"); Ui.Box(full, "title-side"); VisualElement col = Ui.Box(full, "title-col"); Ui.Text(col, Application.productName == WorkName ? "\u00a0" : Application.productName, "title-name"); Ui.Text(col, "개척함 단말", "title-sub");
            AddItems(col, true, true); Ui.Button(col, "새로 시작", StartNew, "wide"); AddItems(col, true, false); Ui.Button(col, "설정", () => Show(SettingsPage), "wide"); Ui.Button(col, "게임 종료", () => Confirm("게임을 종료할까요?", "종료", Application.Quit), "wide"); Ui.Text(Ui.Box(root, "title-foot"), "버전 " + Application.version, "muted small");
        }
        private static void StartNew() { if (NewGame != null) NewGame(); else if (Application.CanStreamedLevelBeLoaded(FirstScene)) Loading.Go(FirstScene); else Debug.LogWarning($"[Menu] 장면이 빌드 목록에 없다: {FirstScene}"); }

        private void PausePage()
        {
            VisualElement body = Ui.Panel(Shade(), "일시정지", "w-s"); if (Hud.Goal.Length > 0) { Ui.Text(body, "현재 목표", "muted small"); Ui.Text(body, Hud.Goal, "text gap"); }
            Ui.Button(body, "계속하기", Close, "wide"); AddItems(body, false, false); Ui.Button(body, "설정", () => Show(SettingsPage), "wide");
            if (Application.CanStreamedLevelBeLoaded(TitleScene)) Ui.Button(body, "첫 화면으로", () => Confirm("첫 화면으로 돌아갈까요? 저장하지 않은 진행은 사라집니다.", "첫 화면으로", () => SceneManager.LoadScene(TitleScene)), "wide");
            Ui.Button(body, "게임 종료", () => Confirm("게임을 종료할까요? 저장하지 않은 진행은 사라집니다.", "종료", Application.Quit), "wide");
        }
        /// <summary>앞자리(이어하기)는 title이면서 pause가 아닌 첫 항목.</summary>
        private static void AddItems(VisualElement to, bool inTitle, bool lead)
        {
            bool first = true; foreach (Item it in Items) { if (!(inTitle ? it.title : it.pause) || it.shown != null && !it.shown()) continue; bool leads = inTitle && first && !it.pause; first = false; if (!inTitle || leads == lead) Ui.Button(to, it.label, it.click, "wide"); }
        }

        /// <summary>아래쪽 조작 안내.</summary>
        private void Hint(bool tabs) => Ui.Text(Ui.Box(root, "menu-hint"), GameInput.Pad ? (tabs ? "LB / RB 갈래    ◀ ▶ 바꾸기    " : "") + "A 확인    B 뒤로" : (tabs ? "Page Up / Page Down 갈래    ◀ ▶ 바꾸기    " : "") + "Enter 확인    Esc 뒤로", "muted small");

        // ---------- 설정 ----------
        private void SettingsPage()
        {
            GameSettings.Data d = GameSettings.Now; inSettings = true; VisualElement body = Ui.Panel(Shade(), "설정", "w-l settings"); VisualElement head = Ui.Box(body, "row gap");
            for (int k = 0; k < Tabs.Length; k++) { int at = k; Button b = Ui.Button(head, Tabs[k], () => { tab = at; Draw(); }, k == tab ? "tab on" : "tab"); if (k == tab) First(b); }
            VisualElement list = box = Ui.List(body);
            switch (tab)
            {
                case 0:
                    Choice(list, "언어", () => Loc.Names[(int)Loc.Now], s => { d.language = ((int)Loc.Now + s + 4) % 4; GameSettings.Apply(); Draw(); });
                    wantW = d.width; wantH = d.height; wantWindow = d.windowed; FindScreens(); Button use = null; void Differs() => Ui.Show(use, wantW != d.width || wantH != d.height || wantWindow != d.windowed);
                    Choice(list, "그래픽 품질", () => Qualities[d.quality], s => { d.quality = Mathf.Clamp(d.quality + s, 0, 3); GameSettings.Apply(); });
                    Choice(list, "해상도", () => wantW == 0 ? "모니터에 맞춤" : $"{wantW} × {wantH}", s => { int at = Mathf.Clamp(screens.IndexOf(new Vector2Int(wantW, wantH)) + s, 0, screens.Count - 1); wantW = screens[at].x; wantH = screens[at].y; Differs(); });
                    Choice(list, "화면 모드", () => wantWindow ? "창" : "전체 화면", s => { wantWindow = !wantWindow; Differs(); });
                    use = Ui.Button(list, "해상도와 화면 모드 적용", TryScreen, "wide"); Differs();
                    Choice(list, "수직동기", () => d.vsync ? "켬" : "끔", s => { d.vsync = !d.vsync; GameSettings.Apply(); });
                    Slide(list, "시야각", GameSettings.MinFov, GameSettings.MaxFov, 1f, () => d.fov, v => d.fov = v, v => $"{v:F0}°"); break;
                case 1: for (int k = 0; k < 4; k++) { int at = k; Slide(list, Sounds[k], 0f, 1f, 0.05f, () => d.volume[at], v => d.volume[at] = v, Percent); } break;
                case 2:
                    Slide(list, "마우스 감도", 0.1f, 3f, 0.05f, () => d.mouse, v => d.mouse = v, v => $"{v:F2}"); Slide(list, "스틱 감도", 0.1f, 3f, 0.05f, () => d.stick, v => d.stick = v, v => $"{v:F2}");
                    Choice(list, "위아래 뒤집기", () => d.invertY ? "켬" : "끔", s => { d.invertY = !d.invertY; GameSettings.Apply(); }); break;
                case 3: KeyList(list); break;
                case 4:
                    Label sample = null; void Size() { for (int k = 1; k <= 3; k++) sample.EnableInClassList("size-" + k, k == d.subtitle); Ui.Show(sample, d.subtitle > 0); }
                    Choice(list, "자막 크기", () => Sizes[d.subtitle], s => { d.subtitle = Mathf.Clamp(d.subtitle + s, 0, 3); GameSettings.Apply(); Size(); }); sample = Ui.Text(list, "자막은 이 크기로 나옵니다.", "subtitle-text sample"); Size();
                    Choice(list, "색각 보정", () => Aids[(int)d.color], s => { d.color = (ColorAid)Mathf.Clamp((int)d.color + s, 0, 3); GameSettings.Apply(); }); Slide(list, "화면 흔들림", 0f, 1f, 0.1f, () => d.shake, v => d.shake = v, Percent);
                    Choice(list, "명중 표시", () => d.hitMark ? "보임" : "숨김", s => { d.hitMark = !d.hitMark; GameSettings.Apply(); });
                    Choice(list, "헬멧 테두리", () => d.visor ? "보임" : "숨김", s => { d.visor = !d.visor; GameSettings.Apply(); }); Slide(list, "헬멧 유리의 김과 얼룩", 0f, 1f, 0.1f, () => d.glass, v => d.glass = v, Percent); break;
            }
            VisualElement foot = Ui.Box(body, "row between foot"); Ui.Button(foot, "뒤로", GoBack);
            if (tab == 3) Ui.Button(foot, "키를 처음 값으로", () => Confirm("조작 키를 모두 처음 값으로 되돌릴까요?", "되돌리기", () => { GameInput.ResetAll(); GoBack(); })); else Ui.Button(foot, "설정을 처음 값으로", () => Confirm("조작 키를 뺀 모든 설정을 처음 값으로 되돌릴까요?", "되돌리기", () => { GameSettings.Defaults(); GoBack(); }));
            Hint(true);
        }
        private static string Percent(float v) => $"{Mathf.RoundToInt(v * 100f)}%";

        /// <summary>좌우로 고르는 줄. 단추를 누르면 다음 값으로 간다.</summary>
        private VisualElement Row(VisualElement list, string label, Action<int> step)
        {
            VisualElement row = Ui.Box(list, "option"); row.focusable = true; Ui.Text(row, label, "option-name");
            row.RegisterCallback<NavigationMoveEvent>(e => { if (e.direction != NavigationMoveEvent.Direction.Left && e.direction != NavigationMoveEvent.Direction.Right) return; step(e.direction == NavigationMoveEvent.Direction.Right ? 1 : -1); e.StopPropagation(); row.focusController.IgnoreEvent(e); });
            row.RegisterCallback<FocusInEvent>(e => (box as ScrollView)?.ScrollTo(row)); return row;
        }
        private void Choice(VisualElement list, string label, Func<string> show, Action<int> step)
        {
            Label value = null; void Step(int s) { step(s); value.text = show(); } VisualElement row = Row(list, label, Step); row.RegisterCallback<NavigationSubmitEvent>(e => Step(1));
            Arrow(row, "◀", () => Step(-1)); value = Ui.Text(row, show(), "option-value"); Arrow(row, "▶", () => Step(1));
        }
        private static void Arrow(VisualElement row, string text, Action click) { Button b = Ui.Button(row, text, click, "arrow"); b.focusable = false; }

        private void Slide(VisualElement list, string label, float min, float max, float unit, Func<float> get, Action<float> set, Func<float, string> show)
        {
            Label value = null; VisualElement fill = null; void Put(float v) { v = Mathf.Clamp(Mathf.Round(v / unit) * unit, min, max); if (Mathf.Approximately(v, get())) return; set(v); GameSettings.Apply(); Write(); } void Write() { value.text = show(get()); Ui.Fill(fill, Mathf.InverseLerp(min, max, get())); }
            VisualElement row = Row(list, label, s => Put(get() + s * unit)); fill = Ui.Bar(row, "option-bar"); value = Ui.Text(row, "", "option-value short"); Write(); VisualElement bar = fill.parent;
            void Drag(Vector2 at) => Put(Mathf.Lerp(min, max, at.x / Mathf.Max(1f, bar.layout.width)));
            bar.RegisterCallback<PointerDownEvent>(e => { bar.CapturePointer(e.pointerId); Drag(e.localPosition); }); bar.RegisterCallback<PointerMoveEvent>(e => { if (bar.HasPointerCapture(e.pointerId)) Drag(e.localPosition); }); bar.RegisterCallback<PointerUpEvent>(e => bar.ReleasePointer(e.pointerId));
        }

        // ---------- 해상도 ----------
        private void FindScreens()
        {
            screens.Clear(); screens.Add(Vector2Int.zero); foreach (Resolution r in Screen.resolutions) { var v = new Vector2Int(r.width, r.height); if (r.height >= 720 && !screens.Contains(v)) screens.Add(v); }
            var now = new Vector2Int(wantW, wantH); if (!screens.Contains(now)) screens.Add(now);
        }
        /// <summary>바꿔 보고, 확인이 없으면 되돌린다. 화면이 안 나와도 빠져나올 수 있게.</summary>
        private void TryScreen()
        {
            GameSettings.Data d = GameSettings.Now; (int, int, bool) was = (d.width, d.height, d.windowed); d.width = wantW; d.height = wantH; d.windowed = wantWindow; GameSettings.Apply(true); revert = () => { d.width = was.Item1; d.height = was.Item2; d.windowed = was.Item3; GameSettings.Apply(true); };
            Show(() => { VisualElement body = Ui.Panel(Shade(), "화면 확인", "w-m"); Ui.Text(body, "이 화면을 계속 쓸까요?", "text"); keepText = Ui.Text(body, "", "muted gap"); keepUntil = Time.unscaledTime + KeepSeconds; keepShown = -1; First(Ui.Button(body, "되돌리기", Revert, "wide")); Ui.Button(body, "계속 쓰기", () => { keepText = null; GoBack(); }, "wide"); });
        }
        private Action revert;
        private void CountKeep() { int s = Mathf.CeilToInt(keepUntil - Time.unscaledTime); if (s <= 0) { Revert(); return; } if (s != keepShown) { keepShown = s; keepText.text = $"{s}초 뒤에 저절로 되돌립니다."; } }
        private void Revert() { keepText = null; revert?.Invoke(); GoBack(); }

        // ---------- 조작 키 ----------
        private void KeyList(VisualElement list)
        {
            VisualElement head = Ui.Box(list, "option bare"); Ui.Text(head, "", "option-name"); Ui.Text(head, "키보드 · 마우스", "key-head"); Ui.Text(head, "게임패드", "key-head");
            foreach (GameInput.Entry e in GameInput.All)
            {
                if (e.id == "Forward") Ui.Text(list, "공통", "title key-group"); else if (e.id == "Jump") Ui.Text(list, "걸을 때", "title key-group"); else if (e.id == "Crab") Ui.Text(list, "차량", "title key-group");
                VisualElement row = Ui.Box(list, "option"); Ui.Text(row, e.label, "option-name"); bool move = Array.IndexOf(MoveIds, e.id) >= 0; KeyButton(row, e, false); if (move) Ui.Text(row, "왼쪽 스틱", "key-head muted"); else KeyButton(row, e, true);
            }
        }
        private static readonly string[] MoveIds = { "Forward", "Back", "Left", "Right" };
        private readonly List<(Button, GameInput.Entry, bool)> keyButtons = new List<(Button, GameInput.Entry, bool)>();

        private void KeyButton(VisualElement row, GameInput.Entry e, bool pad)
        {
            if (e.id == "Forward" && !pad) keyButtons.Clear(); Button b = null; b = Ui.Button(row, GameInput.Label(e, pad), () => AskKey(b, e, pad), "key-button"); keyButtons.Add((b, e, pad)); b.RegisterCallback<FocusInEvent>(_ => (box as ScrollView)?.ScrollTo(b));
        }

        private void AskKey(Button b, GameInput.Entry e, bool pad)
        {
            if (GameInput.Asking) return; if (pad && Gamepad.current == null) { Hud.Notice("연결된 게임패드가 없습니다.", true); return; }
            asking = Ui.Box(root, "screen"); VisualElement body = Ui.Panel(asking, e.label, "w-m"); Ui.Text(body, pad ? "게임패드에서 새 단추를 누르세요." : "새 키를 누르세요.", "big gap"); Ui.Text(body, "Esc를 누르거나 5초가 지나면 그대로 둡니다.", "muted"); VisualElement cover = asking; b.Blur(); last = null;
            GameInput.Ask(e, pad, (changed, swapped) =>
            {
                quietUntil = Time.unscaledTime + 0.25f; if (cover.panel == null) return; cover.RemoveFromHierarchy(); foreach (var (button, entry, side) in keyButtons) button.text = GameInput.Label(entry, side); b.schedule.Execute(() => { last = b; b.Focus(); }).StartingIn(250); // 방금 누른 키가 단추까지 누르지 않게
                if (swapped != null) Hud.Notice($"{swapped.label}: {GameInput.Label(swapped, pad)}(으)로 바꿨습니다.");
            });
        }
    }
}
