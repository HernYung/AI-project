using RPG.Core;
using RPG.FirstPerson;
using RPG.Player;
using RPG.World;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 지도 창. M으로 여닫고 Esc로도 닫는다. 위가 북쪽(+Z)이다. 땅의 높낮이로 그림을 만들고, 안개가 걷히지 않은 곳(CampFog)은 어둡게 가린다.
    /// 나, 우주선, 차량, 나침반에 찍힌 것과 목표, 걷힌 구역의 이름을 보여 준다. 땅이 없는 장면에서는 열리지 않는다.
    /// </summary>
    public class MapWindow : MonoBehaviour
    {
        private const int Pixels = 512; private const float Side = 900f;
        private static MapWindow i;
        public static MapWindow I => i;
        public bool Open { get; private set; }
        public int Shown { get; private set; }
        /// <summary>내가 찍은 자리. 나침반에도 보이고 저장된다.</summary>
        public static Vector3? Mark { get; private set; }
        public static void SetMark(Vector3? at) { Mark = at; if (at.HasValue) Hud.Mark("mine", at.Value, "내 표시"); else Hud.Unmark("mine"); }
        /// <summary>지도 위의 점(왼쪽 위가 0)을 눌렀다: 찍거나, 찍은 곳을 다시 누르면 지운다.</summary>
        public void Touch(Vector2 on)
        {
            if (!Open || drawn == null) return; if (Mark.HasValue && (At(Mark.Value) - on).magnitude < 20f) { SetMark(null); RPG.Audio.Sound.Flat("ui/close"); Marks(); return; }
            var p = new Vector3(min.x + on.x / Side * size, 0f, min.y + (1f - on.y / Side) * size); p.y = drawn.SampleHeight(p) + drawn.transform.position.y + 1f; SetMark(p); RPG.Audio.Sound.Flat("ui/click"); Marks();
        }

        private VisualElement root, window, sheet, marks, me, jobs; private Label place, foot, war; private InputAction toggle, close; private Texture2D picture; private Color32[] land; private Terrain drawn; private Vector2 min; private float size = 1f, next;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { i = null; Mark = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)] private static void Begin() { if (i != null) return; var go = new GameObject("MapWindow"); DontDestroyOnLoad(go); i = go.AddComponent<MapWindow>(); }

        private void Awake()
        {
            toggle = GameInput.Make("Map"); close = new InputAction("CloseMap", InputActionType.Button, "<Keyboard>/escape"); close.AddBinding("<Gamepad>/buttonEast"); toggle.Enable(); close.Enable(); SceneManager.sceneLoaded += OnScene;
            if (Resources.Load<PanelSettings>("UI/Panel") == null || Resources.Load<StyleSheet>("UI/Ui") == null) return; root = Ui.Root(gameObject, 12); root.pickingMode = PickingMode.Ignore;
            window = Ui.Box(root, "screen map");
            VisualElement head = Ui.Box(window, "map-head"); Ui.Text(head, "지도", "goal-title"); place = Ui.Text(head, "", "item-title"); foot = Ui.Text(head, "", "muted small"); war = Ui.Text(head, "", "text gap"); jobs = Ui.Box(head, "map-jobs"); VisualElement keys = Ui.Box(window, "map-keys"); Key(keys, "pin goal", "목표"); Key(keys, "pin", "우주선과 차량");
            sheet = Ui.Box(window, "map-sheet"); sheet.style.width = sheet.style.height = Side; sheet.style.overflow = Overflow.Hidden; for (int g = 1; g < 6; g++) { VisualElement a = Ui.Box(sheet, "map-line"), b = Ui.Box(sheet, "map-line"); a.style.left = Length.Percent(g * 100f / 6f); a.style.width = 1f; a.style.top = a.style.bottom = 0f; b.style.top = Length.Percent(g * 100f / 6f); b.style.height = 1f; b.style.left = b.style.right = 0f; } sheet.RegisterCallback<PointerDownEvent>(e => { if (e.button == 0) Touch(e.localPosition); }); marks = Ui.Box(sheet, "full"); me = Ui.Box(sheet, ""); me.style.position = Position.Absolute; me.style.width = me.style.height = 0f; me.generateVisualContent += Arrow; Ui.Show(window, false);
        }
        private static void Key(VisualElement parent, string pin, string name) { VisualElement row = Ui.Box(parent, "map-key"); VisualElement dot = Ui.Box(row, pin); dot.style.position = Position.Relative; dot.style.left = dot.style.top = 0f; dot.style.marginLeft = 0f; dot.style.marginRight = 14f; Ui.Text(row, name, "small"); }
        private void OnDestroy() { SceneManager.sceneLoaded -= OnScene; toggle.Dispose(); close.Dispose(); if (picture != null) Destroy(picture); if (i == this) i = null; }
        private void OnScene(Scene s, LoadSceneMode mode) { if (mode == LoadSceneMode.Single) { Hide(); drawn = null; Mark = null; } }

        private void Update()
        {
            if (Open) { if (toggle.WasPressedThisFrame() || close.WasPressedThisFrame() || PlayerState.Down) { Hide(); return; } if (Time.unscaledTime >= next) { next = Time.unscaledTime + 0.2f; Marks(); } }
            else if (toggle.WasPressedThisFrame() && !UiFocus.Busy && !PlayerState.Down) Show();
        }

        public bool Show()
        {
            if (Open || root == null || FindFirstObjectByType<FirstPersonController>() == null) return false; Terrain t = Terrain.activeTerrain; if (t == null) { Hud.Notice("여기서는 지도를 쓸 수 없다", true, 2.5f); return false; }
            if (t != drawn) Draw(t); Veil(); UiFocus.Push(); Open = true; Ui.Show(window, true); Jobs(); Marks(); return true;
        }
        public void Hide() { if (!Open) return; Open = false; Ui.Show(window, false); UiFocus.Pop(); }

        // ---------- 그림 ----------
        private void Draw(Terrain t)
        {
            drawn = t; TerrainData d = t.terrainData; min = new Vector2(t.transform.position.x, t.transform.position.z); size = d.size.x; float low = float.MaxValue, high = float.MinValue; var h = new float[Pixels * Pixels]; land = new Color32[h.Length];
            for (int y = 0; y < Pixels; y++) for (int x = 0; x < Pixels; x++) { float v = h[y * Pixels + x] = d.GetInterpolatedHeight((x + 0.5f) / Pixels, (y + 0.5f) / Pixels); low = Mathf.Min(low, v); high = Mathf.Max(high, v); }
            float cell = size / Pixels, step = Mathf.Max(8f, Mathf.Round((high - low) / 14f / 5f) * 5f); Color deep = new Color(0.045f, 0.075f, 0.09f), top = new Color(0.20f, 0.29f, 0.34f), sea = new Color(0.03f, 0.16f, 0.25f), rim = new Color(0.55f, 0.78f, 0.92f); // 빛으로 띄운 지형
            for (int y = 0; y < Pixels; y++) for (int x = 0; x < Pixels; x++)
            {
                bool wet = WaterFlow.Still(min.x + (x + 0.5f) * cell, min.y + (y + 0.5f) * cell, out float w); float water = wet ? w - t.transform.position.y : float.MinValue, v = h[y * Pixels + x], e = h[y * Pixels + Mathf.Min(x + 1, Pixels - 1)], n = h[Mathf.Min(y + 1, Pixels - 1) * Pixels + x]; Color c = v < water ? sea : Color.Lerp(deep, top, Mathf.InverseLerp(low, high, v)) * Mathf.Clamp(1f + ((e - v) + (v - n)) / cell * 0.9f, 0.55f, 1.5f); // 북서쪽에서 드는 빛
                if (v >= water && (Mathf.Floor(v / step) != Mathf.Floor(e / step) || Mathf.Floor(v / step) != Mathf.Floor(n / step))) c = Color.Lerp(c, rim, Mathf.Floor(v / step) % 5f == 0f || Mathf.Floor(e / step) % 5f == 0f ? 0.42f : 0.2f); c.a = 1f; land[y * Pixels + x] = c;
            }
        }

        /// <summary>안개가 걷히지 않은 곳을 가린다. 열 때마다 다시 칠한다.</summary>
        private void Veil()
        {
            if (picture == null) { picture = new Texture2D(Pixels, Pixels, TextureFormat.RGBA32, false) { name = "Map", wrapMode = TextureWrapMode.Clamp }; sheet.style.backgroundImage = new StyleBackground(picture); } var c = new Color32[land.Length]; CampFog fog = CampFog.I; const int block = 4; var hide = new Color32(8, 12, 15, 255);
            for (int y = 0; y < Pixels; y += block) for (int x = 0; x < Pixels; x += block)
            {
                float k = fog == null ? 1f : fog.ClearAt(new Vector3(min.x + (x + block * 0.5f) / Pixels * size, 0f, min.y + (y + block * 0.5f) / Pixels * size)); k = Mathf.Lerp(0.12f, 1f, k);
                for (int b = y; b < y + block && b < Pixels; b++) for (int a = x; a < x + block && a < Pixels; a++) c[b * Pixels + a] = Color32.Lerp(hide, land[b * Pixels + a], k);
            }
            picture.SetPixels32(c); picture.Apply(false);
        }

        // ---------- 전황과 할 일 ----------
        /// <summary>개척지의 처지와 열려 있는 목표들. 누른 것을 따라간다. 순서는 내가 정한다.</summary>
        private void Jobs()
        {
            war.text = Loc.T(WarClock.Line); Ui.Show(war, war.text.Length > 0); jobs.Clear(); RPG.Story.Objectives o = RPG.Story.Objectives.I; if (o == null || o.All.Count == 0) return; Ui.Text(jobs, "할 일", "muted small");
            for (int k = o.All.Count - 1; k >= 0; k--) { RPG.Story.Objectives.Active a = o.All[k]; Ui.Button(jobs, $"{Loc.T(a.quest.title)}\n{Loc.T(a.step.text)}", () => { o.Track(a); RPG.Audio.Sound.Flat("ui/click"); Jobs(); }, k == o.All.Count - 1 ? "wide job on" : "wide job"); }
            RPG.Story.Step now = o.Current.step; if (!string.IsNullOrEmpty(now.hint)) Ui.Text(jobs, now.hint, "muted small");
        }

        // ---------- 표시 ----------
        private Vector2 At(Vector3 p) => new Vector2((p.x - min.x) / size * Side, (1f - (p.z - min.y) / size) * Side);
        private void Pin(Vector3 p, string name, bool goal, bool icon)
        {
            Vector2 at = At(p); if (at.x < 0f || at.y < 0f || at.x > Side || at.y > Side) return; Shown++; VisualElement e = Ui.Box(marks, ""); e.style.position = Position.Absolute; e.style.left = at.x; e.style.top = at.y; e.style.alignItems = Align.Center; e.style.translate = new Translate(Length.Percent(-50f), icon ? new Length(0f) : new Length(-52f));
            if (icon) { VisualElement dot = Ui.Box(e, goal ? "pin goal" : "pin"); dot.style.position = Position.Relative; dot.style.left = 0f; dot.style.marginLeft = 0f; dot.style.marginTop = goal ? -16f : -11f; dot.style.top = 0f; } Ui.Text(e, name, icon ? "text small" : "text small muted");
        }

        private void Marks()
        {
            marks.Clear(); Shown = 0; if (CampFog.I != null) foreach (CampFog.Area a in CampFog.I.areas) if (a.open) Pin(a.center, a.displayName, false, false);
            foreach (ShipController s in FindObjectsByType<ShipController>(FindObjectsSortMode.None)) Pin(s.transform.position, "우주선", false, true);
            foreach (VehicleController v in FindObjectsByType<VehicleController>(FindObjectsSortMode.None)) if (v.ship == null || (v.transform.position - v.ship.transform.position).magnitude > 25f) if (v != PlayerState.Riding) Pin(v.transform.position, v.displayName, false, true); // 배 안에 묶인 차는 적지 않는다
            Hud.EachMark((at, name, goal) => { if (goal) Pin(at, name, true, true); }); if (Marches.Now.HasValue && RPG.Story.StoryEvents.Has(Marches.SeenIt)) Pin(Marches.Now.Value, "진군대", false, true); if (Mark.HasValue) Pin(Mark.Value, "내 표시", false, true); if (RPG.Items.LostLoad.At.HasValue) Pin(RPG.Items.LostLoad.At.Value, "두고 온 광석", false, true);
            Camera eye = Camera.main; if (eye == null) return; Vector3 p = eye.transform.position; Vector2 m = At(p); me.style.left = m.x; me.style.top = m.y; me.style.rotate = new Rotate(eye.transform.eulerAngles.y); string near = ""; if (CampFog.I != null) { float best = float.MaxValue; foreach (CampFog.Area a in CampFog.I.areas) { float d = Vector2.Distance(new Vector2(p.x, p.z), new Vector2(a.center.x, a.center.z)); if (a.open && d < a.radius && d < best) { best = d; near = a.displayName; } } } place.text = near; foot.text = $"땅을 누르면 표시한다   [{GameInput.Label("Map")}] 닫기";
        }

        private static void Arrow(MeshGenerationContext c) { Painter2D p = c.painter2D; p.fillColor = new Color(1f, 1f, 1f); p.BeginPath(); p.MoveTo(new Vector2(0f, -13f)); p.LineTo(new Vector2(9f, 11f)); p.LineTo(new Vector2(0f, 6f)); p.LineTo(new Vector2(-9f, 11f)); p.ClosePath(); p.Fill(); }
    }
}
