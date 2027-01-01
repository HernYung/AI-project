using System.Collections.Generic;
using RPG.Core;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Items;
using RPG.Machines;
using RPG.Player;
using RPG.Weapons;
using RPG.World;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 놀이 중 화면 표시. 플레이어가 있는 장면에서 저절로 생긴다. 필요할 때만 나타나고 저절로 흐려진다.
    /// 다른 체계가 부르는 것: Hud.Say(이름, 글, 초) 함선 AI와 교신 자막, Hud.Objective(글, 자리), Hud.Notice(글) 알림줄, Hud.Mark / Unmark 나침반 표시, Hud.Hurt(때린 자리, 세기), Hud.Hidden 연출 중 숨김.
    /// 체력, 탄약, 조준선, 상호작용, 타고 있는 차(PlayerState.Riding)는 플레이어 스크립트를 스스로 읽는다.
    /// </summary>
    public class Hud : MonoBehaviour
    {
        private const string GoalId = "objective";
        private const float AmmoSeconds = 6f, HealthSeconds = 3f, GoalSeconds = 9f, HurtSeconds = 1.4f, DriveHelp = 9f;
        private struct Line { public string name, text; public float seconds; }
        private class Note { public VisualElement box; public Label label; public string text; public float until; public int times; }
        private struct Hit { public Vector3 from; public float at, power; public VisualElement mark; }

        private static Hud i;
        private static Hud I { get { if (i == null && Application.isPlaying) Create(); return i; } }

        /// <summary>연출 중에 자막만 남기고 숨긴다.</summary>
        public static bool Hidden { get; set; }
        /// <summary>지금 목표 글. 일시정지 화면도 읽는다.</summary>
        public static string Goal { get; private set; } = "";

        private readonly Queue<Line> lines = new Queue<Line>();
        private readonly Note[] notes = new Note[5];
        private readonly Hit[] hits = new Hit[6];
        private readonly VisualElement[] cross = new VisualElement[4];
        private VisualElement play, ammo, toss, health, goal, prompt, subtitle, drive, bodyArm, bodyLeg, gunPicture, dot, scope, edge, haze, dark, talk;
        private readonly VisualElement[] ticks = new VisualElement[4]; private bool ticking; private HitKind tickWas;
        private Label rounds, spare, gunName, tossText, healthText, healthState, goalText, promptKey, promptText, who, words, speed, driveKeys;
        private VisorRing lifeRing, ammoRing;
        private Compass compass;

        private FirstPersonController player;
        private WeaponArsenal arsenal;
        private Interactor hands;
        private Transform eye; private Camera cam;
        private VehicleController car;
        private float nextLook, ammoAt = -99f, tossAt = -99f, healthAt = -99f, goalAt = -99f, driveAt, lineUntil, flash, lastHealth = -1f, diedAt, nextPrompt;
        private float ammoShow, tossShow, healthShow, goalShow, promptShow, driveShow, flashShown = -1f, gapShown = -1f, crossShown = -1f, scopeShown = -1f, hazeShown = -1f, darkShown = -1f;
        private int ammoKey = -1, tossKey = -1, healthKey = -1, speedKey = -1, nextHit; private WeaponData gunShown; private IInteractable target; private bool dead, usable; private Vector3 hurtFrom;
        private string promptWas;

        // ---------- 부르는 곳 ----------
        /// <summary>자막 한 줄. 앞 줄이 끝나면 이어 나온다. 초를 0으로 두면 글 길이에 맞춘다.</summary>
        public static void Say(string name, string text, float seconds = 0f) { if (I != null && !string.IsNullOrEmpty(text)) i.lines.Enqueue(new Line { name = name, text = text, seconds = seconds > 0f ? seconds : 1.6f + text.Length * 0.09f }); }
        /// <summary>남은 자막을 모두 지운다(연출을 건너뛸 때).</summary>
        public static void Hush() { if (i == null) return; i.lines.Clear(); i.lineUntil = 0f; }
        /// <summary>목표를 바꾼다. 자리를 주면 나침반에도 나온다. 빈 글이면 지운다.</summary>
        public static void Objective(string text, Vector3? at = null)
        {
            if (I == null) return; Goal = text ?? ""; i.goalText.text = Goal; i.goalAt = Goal.Length > 0 ? Time.unscaledTime : -99f; if (Goal.Length > 0 && at.HasValue) i.compass.Set(GoalId, null, at.Value, "목표", true); else i.compass.Remove(GoalId);
        }
        /// <summary>지금 목표를 잠시 다시 보여 준다.</summary>
        public static void ShowObjective() { if (i != null && Goal.Length > 0) i.goalAt = Time.unscaledTime; }
        /// <summary>오른쪽 알림줄. 같은 글이 이어 오면 한 줄로 센다.</summary>
        public static void Notice(string text, bool warn = false, float seconds = 4f) { if (I != null && !string.IsNullOrEmpty(text)) i.AddNote(text, warn, seconds); }
        /// <summary>나침반에 명소를 표시한다.</summary>
        public static void Mark(string id, Vector3 at, string name, bool goal = false) { if (I != null) i.compass.Set(id, null, at, name, goal); }
        /// <summary>움직이는 것을 표시한다. 사라지면 표시도 저절로 지워진다.</summary>
        public static void Mark(string id, Transform follow, string name, bool goal = false) { if (I != null && follow != null) i.compass.Set(id, follow, follow.position, name, goal); }
        public static void EachMark(System.Action<Vector3, string, bool> show) { if (i != null) i.compass.Each(show); }
        public static void Unmark(string id) { if (i != null) i.compass.Remove(id); }
        /// <summary>맞은 쪽을 가리킨다. power 0~1.</summary>
        public static void Hurt(Vector3 from, float power) { if (I == null) return; i.hurtFrom = from; ref Hit h = ref i.hits[i.nextHit]; h.from = from; h.at = Time.time; h.power = Mathf.Clamp01(power); i.nextHit = (i.nextHit + 1) % i.hits.Length; }

        // ---------- 생기기 ----------
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { i = null; Hidden = false; Goal = ""; Veil = 0f; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin() { if (i == null) Create(); }
        private static void Create() { var go = new GameObject("Hud"); DontDestroyOnLoad(go); i = go.AddComponent<Hud>(); }

        private void Awake()
        {
            i = this; Build(); SceneManager.sceneLoaded += OnScene; GameInput.Changed += OnKeys; UiFocus.Changed += OnFocus;
        }
        private void OnDestroy() { SceneManager.sceneLoaded -= OnScene; GameInput.Changed -= OnKeys; UiFocus.Changed -= OnFocus; if (i == this) i = null; }

        private void OnScene(Scene s, LoadSceneMode mode)
        {
            if (mode != LoadSceneMode.Single) return; compass.Clear(); lines.Clear(); lineUntil = 0f; Goal = ""; goalAt = -99f; car = null; Hidden = false; player = null; nextLook = 0f; lastHealth = -1f; dead = false; foreach (Note n in notes) n.until = 0f;
        }
        private void OnKeys() { promptWas = null; tossKey = -1; WriteKeys(); }
        private void OnFocus(bool busy) { if (!busy) ShowObjective(); }

        private void Build()
        {
            VisualElement root = Ui.Root(gameObject, 0); VisualElement Full(string css) { var e = Ui.Box(root, "full " + css); e.pickingMode = PickingMode.Ignore; return e; }
            haze = Full("haze"); scope = Full("scope"); Ui.Box(scope, "scope-side"); VisualElement mid = Ui.Box(scope, "scope-mid"); Ui.Box(mid, "scope-side"); Ui.Box(mid, "scope-glass"); Ui.Box(mid, "scope-side"); Ui.Box(scope, "scope-side"); edge = Full("edge");
            play = Full("");
            for (int k = 0; k < hits.Length; k++) { hits[k].at = -99f; hits[k].mark = Ui.Box(play, "hurt"); hits[k].mark.style.opacity = 0f; }
            VisualElement aim = Ui.Box(play, "aim"); dot = Ui.Box(aim, "aim-dot"); for (int k = 0; k < 4; k++) cross[k] = Ui.Box(aim, k < 2 ? "aim-line flat" : "aim-line tall"); for (int k = 0; k < 4; k++) { VisualElement arm = Ui.Box(aim, "hit-arm"); arm.style.rotate = new Rotate(45f + 90f * k); ticks[k] = Ui.Box(arm, "hit-tick"); arm.style.opacity = 0f; }
            compass = new Compass(play);
            goal = Ui.Box(play, "goal-line"); Ui.Text(goal, "목표", "goal-title"); goalText = Ui.Text(goal, "", "goal-text");
            prompt = Ui.Box(play, "prompt"); Ui.Box(prompt, "prompt-lead"); VisualElement tip = Ui.Box(prompt, "prompt-body strip"); promptKey = Ui.Text(tip, "", "key"); promptText = Ui.Text(tip, "", "prompt-text");
            chief = Ui.Box(play, "chief"); VisualElement top = Ui.Box(chief, "row chief-head"); chiefName = Ui.Text(top, "", "chief-name"); chiefState = Ui.Text(top, "", "chief-state"); chiefFill = Ui.Box(Ui.Box(chief, "bar chief-bar"), "bar-fill"); chief.style.opacity = 0f;
            health = Ui.Box(play, "health"); lifeRing = new VisorRing(health, "life-ring", 130f, 330f, 5f); VisualElement figure = Ui.Box(health, "figure"); bodyArm = Ui.Box(figure, "figure-arm"); bodyLeg = Ui.Box(figure, "figure-leg"); VisualElement said = Ui.Box(health, "health-said"); healthText = Ui.Text(said, "", "health-text"); healthState = Ui.Text(said, "", "health-state");
            VisualElement corner = Ui.Box(play, "ammo"); ammo = Ui.Box(corner, "col ammo-box"); ammoRing = new VisorRing(ammo, "ammo-ring", -52f, 46f, 7f, true); gunPicture = Ui.Box(ammo, "ammo-gun"); gunName = Ui.Text(ammo, "", "ammo-name"); VisualElement row = Ui.Box(ammo, "row end ammo-row"); rounds = Ui.Text(row, "", "ammo-now"); spare = Ui.Text(row, "", "ammo-spare"); toss = Ui.Box(corner, "row end"); tossText = Ui.Text(toss, "", "ammo-name");
            drive = Ui.Box(play, "drive"); speed = Ui.Text(drive, "", "drive-speed"); driveKeys = Ui.Text(drive, "", "drive-keys");
            dark = Full("dark"); veil = Full("dark"); veil.style.opacity = 0f;
            VisualElement side = Ui.Box(Layer("Notes", 40), "notes"); for (int k = 0; k < notes.Length; k++) { var n = new Note { box = Ui.Box(side, "note strip") }; n.label = Ui.Text(n.box, ""); n.box.style.opacity = 0f; Ui.Show(n.box, false); notes[k] = n; } Ignore(side);
            talk = Ui.Box(Layer("Talk", 28), "talk"); subtitle = Ui.Box(talk, "subtitle strip"); who = Ui.Text(subtitle, "", "subtitle-name"); words = Ui.Text(subtitle, "", "subtitle-text"); Ui.Show(subtitle, false); Ignore(talk);
            foreach (VisualElement e in new[] { ammo, toss, health, goal, prompt, drive, edge, scope, haze, dark }) e.style.opacity = 0f; Ignore(root); Ui.Show(play, false);
        }
        /// <summary>창 위에 뜨는 층. UIDocument 밑에 두면 그 안에 끼워져 순서가 섞이므로 따로 둔다.</summary>
        private static VisualElement Layer(string name, int order) { var go = new GameObject(name); DontDestroyOnLoad(go); return Ui.Root(go, order); }
        private static void Ignore(VisualElement e) { e.pickingMode = PickingMode.Ignore; foreach (VisualElement c in e.Children()) Ignore(c); } // HUD는 마우스를 막지 않는다

        // ---------- 프레임마다 ----------
        private void LateUpdate()
        {
            float now = Time.time, real = Time.unscaledTime, dt = Time.unscaledDeltaTime; if (!GameMenu.Open) { talkClock += dt; Talk(talkClock); } Notes(real, dt);
            if (player == null && real >= nextLook) { nextLook = real + 0.5f; FindPlayer(); }
            bool on = player != null && eye != null && !Hidden && !UiFocus.Busy; if (on != shown) { shown = on; Ui.Show(play, on); }
            if (veilShown != Veil) { veilShown = Veil; veil.style.opacity = Mathf.Clamp01(Veil); }
            if (player == null || eye == null) { Fade(edge, ref flashShown, 0f); Fade(dark, ref darkShown, 0f); Fade(scope, ref scopeShown, 0f); Fade(haze, ref hazeShown, 0f); return; }
            Body(now, dt, on); if (!on) { Fade(scope, ref scopeShown, 0f); return; }
            VehicleController ride = PlayerState.Riding; if (ride != car) { car = ride; driveAt = now; speedKey = -1; WriteKeys(); }
            compass.Turn(eye.position, eye.eulerAngles.y); Ease(chief, ref chiefShow, real - chiefAt < 2.5f, dt); Weapon(real, dt); Hands(real, dt); Driving(now, dt); Ease(goal, ref goalShow, Goal.Length > 0, dt); bool calm = real - goalAt >= GoalSeconds; if (calm != goalCalm) { goalCalm = calm; goal.EnableInClassList("quiet", calm); } // 큰 글이 물러나도 작은 한 줄은 남는다
        }
        /// <summary>우두머리의 이름, 남은 체력(0~1), 몸이 열렸는가. 싸우는 동안 프레임마다 부른다.</summary>
        public static void Boss(string name, float left, bool open) { if (i == null) return; i.chiefAt = Time.unscaledTime; if (i.chiefSaid != name) { i.chiefSaid = name; i.chiefName.text = RPG.Core.Loc.T(name); } if (i.chiefLeft != left) { i.chiefLeft = left; i.chiefFill.style.width = Length.Percent(left * 100f); } if (i.chiefOpen != open) { i.chiefOpen = open; i.chief.EnableInClassList("open", open); i.chiefState.text = open ? RPG.Core.Loc.T("몸이 열렸다") : ""; } }
        private VisualElement chief, chiefFill; private Label chiefName, chiefState; private string chiefSaid; private float chiefAt = -99f, chiefLeft = -1f, chiefShow; private bool chiefOpen;
        private bool shown, goalCalm;
        /// <summary>화면을 덮는 어둠 0~1(우주복 갈아입기).</summary>
        public static float Veil { get; set; }
        private VisualElement veil; private float veilShown;

        private void FindPlayer()
        {
            player = FindFirstObjectByType<FirstPersonController>(); if (player == null) return; arsenal = player.GetComponent<WeaponArsenal>(); hands = player.GetComponent<Interactor>(); cam = player.GetComponentInChildren<Camera>(); eye = cam != null ? cam.transform : null; lastHealth = -1f;
        }

        private static void Fade(VisualElement e, ref float was, float to) { if (Mathf.Abs(to - was) < 0.004f && (to > 0f || was == 0f)) return; was = to; e.style.opacity = to; }
        private static void Ease(VisualElement e, ref float t, bool on, float dt) { float to = on ? 1f : 0f; if (t == to) return; t = Mathf.MoveTowards(t, to, dt * (on ? 7f : 2.5f)); e.style.opacity = t; }

        private void Body(float now, float dt, bool on)
        {
            PlayerHealth p = PlayerHealth.I; if (p == null) { Fade(edge, ref flashShown, 0f); Fade(dark, ref darkShown, 0f); return; }
            if (lastHealth < 0f) lastHealth = p.Health; if (p.Health < lastHealth) { float drop = lastHealth - p.Health; if (drop > 1.5f) flash = Mathf.Max(flash, Mathf.Clamp01(0.3f + drop / p.maxHealth)); healthAt = now; } else if (p.Health < p.maxHealth || p.Wounded) healthAt = now; lastHealth = p.Health; flash = Mathf.MoveTowards(flash, 0f, Time.deltaTime * 1.6f);
            if (p.Dead != dead) { dead = p.Dead; diedAt = now; if (dead) Fell(); if (!dead) { flash = 0f; for (int k = 0; k < hits.Length; k++) hits[k].at = -99f; } }
            float low = 1f - p.Health / p.maxHealth; Fade(edge, ref flashShown, Hidden ? 0f : Mathf.Clamp01(flash * 0.8f + Mathf.InverseLerp(0.7f, 1f, low) * (0.65f + 0.2f * Mathf.Sin(now * 5f)))); Fade(dark, ref darkShown, dead ? Mathf.Clamp01((now - diedAt) / (p.WakeSeconds * 0.7f)) * (p.WakeSeconds > p.respawnSeconds ? 0.75f : 1f) : 0f);
            if (!on) return; int v = Mathf.CeilToInt(p.Health); int key = v * 16 + (p.Bleeding > 0f ? 1 : 0) + (p.LegHurt > 0.3f ? 2 : 0) + (p.ArmHurt > 0.3f ? 4 : 0) + (p.Pressing ? 8 : 0); if (key != healthKey) { healthKey = key; healthText.text = v.ToString(); healthState.text = ((p.Pressing ? "  지혈 중" : p.Bleeding > 0f ? "  출혈" : "") + (p.LegHurt > 0.3f ? "  다리 부상" : "") + (p.ArmHurt > 0.3f ? "  팔 부상" : "")).Trim(); Ui.Show(bodyArm, p.ArmHurt > 0.3f); Ui.Show(bodyLeg, p.LegHurt > 0.3f); lifeRing.Line(1f - low, low > 0.65f); health.EnableInClassList("low", low > 0.65f); }
            Ease(health, ref healthShow, !dead && now - healthAt < HealthSeconds, dt); Vector3 ahead = eye.forward; ahead.y = 0f;
            for (int k = 0; k < hits.Length; k++)
            {
                ref Hit h = ref hits[k]; if (h.power <= 0f) continue; float t = (now - h.at) / HurtSeconds; if (dead || t >= 1f) { h.power = 0f; h.mark.style.opacity = 0f; continue; }
                Vector3 to = h.from - eye.position; to.y = 0f; h.mark.style.rotate = new Rotate(Vector3.SignedAngle(ahead, to, Vector3.up)); h.mark.style.opacity = h.power * (1f - t);
            }
        }

        private void Weapon(float real, float dt)
        {
            Gun g = car == null && arsenal != null && arsenal.isActiveAndEnabled ? arsenal.Current : null; float aiming = g != null ? arsenal.View.Aiming : 0f, sight = g != null ? arsenal.View.Scope : 0f;
            float fog = AreaZones.I != null ? AreaZones.I.Density(eye.position) * 0.9f : 0f; Fade(haze, ref hazeShown, fog); Fade(scope, ref scopeShown, sight);
            float open = g != null && sight <= 0f ? 1f - Mathf.Clamp01(aiming / 0.6f) : 0f; if (open != crossShown) { crossShown = open; for (int k = 0; k < 4; k++) cross[k].style.opacity = open * 0.8f; }
            dot.style.opacity = car != null || dead || sight > 0f || aiming > 0.3f ? 0f : target != null ? 1f : g != null ? 0f : 0.55f;
            if (open > 0f)
            {
                float gap = Mathf.Round(Mathf.Tan((g.Spread(aiming) + g.data.pelletSpread) * 0.5f * Mathf.Deg2Rad) / Mathf.Tan(cam.fieldOfView * 0.5f * Mathf.Deg2Rad) * 540f + 4f); // 540 = 판 높이의 절반
                if (gap != gapShown) { gapShown = gap; cross[0].style.translate = new Translate(-gap - 9f, 0f); cross[1].style.translate = new Translate(gap, 0f); cross[2].style.translate = new Translate(0f, -gap - 9f); cross[3].style.translate = new Translate(0f, gap); }
            }
            if (g != null)
            {
                int left = arsenal.Ammo(g.data.ammo), key = g.Rounds * 100000 + left * 2 + (g.Reloading ? 1 : 0); bool few = g.Rounds <= Mathf.Max(1, g.data.magazine / 5);
                if (key != ammoKey || g.data != gunShown) { if (g.data != gunShown) { gunShown = g.data; gunName.text = g.data.displayName; tossAt = real; } ammoKey = key; ammoAt = real; rounds.text = g.Rounds.ToString(); spare.text = left.ToString(); ammoRing.Marks(g.Rounds, Mathf.Max(1, g.data.magazine), few); gunPicture.style.backgroundImage = Resources.Load<Texture2D>("UI/Guns/" + g.data.id); gunName.text = g.data.displayName + (g.Reloading ? "  장전 중" : g.Rounds <= 0 && left > 0 ? "  R 장전" : ""); /* 탄 수 줄에 붙이면 숫자가 밀려 헬멧 등과 겹친다 */ rounds.EnableInClassList("low", few); }
                if (few || g.Reloading || aiming > 0.5f) ammoAt = real;
            }
            Marks();
            HeldTool drill = g == null && HeldTool.InHand != null && HeldTool.InHand.kind == HeldTool.Kind.Miner ? HeldTool.InHand : null;
            if (drill != null) Drill(real); else gunName.RemoveFromClassList("warn");
            bool siphon = g == null && RPG.Machines.HeldTool.InHand != null && RPG.Machines.HeldTool.InHand.kind == RPG.Machines.HeldTool.Kind.Extractor && RPG.Items.PsiTank.I != null;
            if (siphon) // 추출기: 탱크에 든 양. 날것이 새는 동안은 그렇다고 적는다
            {
                var tank = RPG.Items.PsiTank.I; int key = -2 - Mathf.CeilToInt(tank.Total) * 4 - (tank.Raw > 0f ? 1 : 0); string say = tank.Say.Length > 0 ? tank.Say : tank.Raw > 0.5f ? "사이오닉 추출기  날것이 새는 중" : "사이오닉 추출기";
                if (key != ammoKey) { ammoKey = key; gunShown = null; rounds.text = Mathf.CeilToInt(tank.Total).ToString(); spare.text = $"{RPG.Items.PsiTank.Capacity:0}"; ammoRing.Marks(Mathf.CeilToInt(tank.Total / RPG.Items.PsiTank.Capacity * 40f), 40, false); gunPicture.style.backgroundImage = null; } if (gunName.text != say) gunName.text = say; ammoAt = real;
            }
            Ease(ammo, ref ammoShow, (g != null || siphon || drill != null) && real - ammoAt < AmmoSeconds, dt); if (arsenal == null || arsenal.Grenade == null) return;
            int t = arsenal.GrenadeIndex * 1000 + arsenal.GrenadeCount; if (t != tossKey) { tossKey = t; tossAt = real; tossText.text = $"{arsenal.Grenade.displayName} ×{arsenal.GrenadeCount}   [{GameInput.Label("Grenade")}] 던지기  [{GameInput.Label("GrenadeKind")}] 종류"; }
            Ease(toss, ref tossShow, car == null && arsenal.GrenadeCount > 0 && real - tossAt < AmmoSeconds, dt);
        }

        /// <summary>명중 표시: 네 금이 벌어졌다 사라진다. 튕기면 주황으로 짧게 안쪽에, 쓰러뜨리면 크게.</summary>
        private void Marks()
        {
            HitKind kind = HitFeedback.Last; float life = kind == HitKind.Kill ? 0.42f : kind == HitKind.Vital ? 0.26f : 0.17f, t = (Time.time - HitFeedback.At) / life; bool on = t < 1f && GameSettings.Now.hitMark; if (!on && !ticking) return; ticking = on;
            float gap = kind == HitKind.Bounce ? 4f : Mathf.Lerp(kind == HitKind.Kill ? 9f : 6f, kind == HitKind.Kill ? 20f : 10f, 1f - (1f - t) * (1f - t)), show = on ? (1f - t * t) * (kind == HitKind.Flesh ? 0.75f : 1f) : 0f;
            for (int k = 0; k < 4; k++) { VisualElement arm = ticks[k].parent; arm.style.opacity = show; ticks[k].style.left = gap; if (kind != tickWas) { ticks[k].EnableInClassList("bounce", kind == HitKind.Bounce); ticks[k].EnableInClassList("kill", kind == HitKind.Kill); ticks[k].EnableInClassList("vital", kind == HitKind.Vital); } } tickWas = kind;
        }

        /// <summary>채광기: 달아오른 정도(눈금), 이어 맞힌 결, 쌓인 공명.</summary>
        private void Drill(float real)
        {
            DrillHeat.Step(); OreVein v = OreVein.Working; int heat = Mathf.CeilToInt(DrillHeat.Level * 100f), run = v != null ? v.Streak : 0, hum = Mathf.RoundToInt(Resonance.Level * 20f) * 5, key = -100000 - heat - run * 200 - hum * 20000 - (DrillHeat.Jammed ? 100 : 0); if (v != null || heat > 0 || hum > 0) ammoAt = real;
            if (key == ammoKey) return; ammoKey = key; gunShown = null; gunPicture.style.backgroundImage = null; bool hot = heat >= 75 || DrillHeat.Jammed; rounds.text = heat.ToString(); spare.text = "열"; rounds.EnableInClassList("low", hot); ammoRing.Marks(Mathf.CeilToInt(DrillHeat.Level * 40f), 40, hot);
            gunName.text = DrillHeat.Jammed ? "과열: 식히는 중" : run > 1 ? $"결을 이어 맞힘 {run}" : hum > 0 ? $"공명 {hum}%" : "채광기"; if (run > 1 && hum > 0 && !DrillHeat.Jammed) gunName.text = $"결을 이어 맞힘 {run}   공명 {hum}%"; gunName.EnableInClassList("warn", hum >= 45 || DrillHeat.Jammed);
        }

        private void Hands(float real, float dt)
        {
            IInteractable at = hands != null && hands.isActiveAndEnabled && !dead ? hands.Current : null; if (at is Object o && o == null) at = null;
            if (at != null && (at != target || real >= nextPrompt)) // 안내 글은 만들 때마다 새 문자열이라 띄엄띄엄 읽는다
            {
                nextPrompt = real + 0.15f; string text = at.Prompt; if (text != promptWas) { promptWas = text; promptText.text = text; promptKey.text = GameInput.Label("Interact"); }
                bool can = at.CanInteract; if (can != usable) { usable = can; prompt.EnableInClassList("off", !can); Ui.Show(promptKey, can); }
            }
            if (at != target) { target = at; dot.EnableInClassList("on", at != null); } Ease(prompt, ref promptShow, at != null, dt);
        }

        private void Driving(float now, float dt)
        {
            Ease(drive, ref driveShow, car != null, dt); if (car == null) return;
            int v = Mathf.RoundToInt(Mathf.Abs(car.Speed) * 3.6f); if (v != speedKey) { speedKey = v; speed.text = $"{v} km/h"; } if (car.flight != null && car.flight.kind == CraftFlight.Kind.Lift) { int h = Mathf.RoundToInt(car.flight.Height); if (h != heightKey) { heightKey = h; speed.text = $"{v} km/h · {h} m"; } } bool help = now - driveAt < DriveHelp; if (help != helping) { helping = help; Ui.Show(driveKeys, help); }
        }
        private bool helping = true; private int heightKey = -1;

        private void WriteKeys()
        {
            if (car == null) return; string L(string id) => GameInput.Label(id);
            driveKeys.text = $"{car.displayName}\n{(GameInput.Pad ? "왼쪽 스틱" : $"{L("Forward")}/{L("Back")} 앞뒤 · {L("Left")}/{L("Right")} 돌기")} · {(car.crabs ? L("Crab") + " 옆걸음 · " : "")}{L("Brake")} {(car.flight != null && car.flight.kind == CraftFlight.Kind.Lift ? "떠오르기 · " + L("Sink") + " 내려가기" : "멈추기")} · {L("Lamp")} 전조등 · {L("Ramp")} 램프{(car.arms.Length > 0 ? $" · {L("Arms")} 작업 팔" : car.rig != null && car.rig.ToolName.Length > 0 ? $" · {L("Arms")} {car.rig.ToolName}" : "")} · {L("Interact")} 내리기";
        }

        // ---------- 자막과 알림 ----------
        private int size = -1; private float talkClock; // 메뉴를 열면 자막도 멎는다
        private void Talk(float real)
        {
            int want = GameSettings.Now.subtitle; if (want != size) { size = want; for (int k = 1; k <= 3; k++) words.EnableInClassList("size-" + k, k == want); }
            if (lineUntil > 0f && real < lineUntil) return; if (lines.Count == 0) { if (lineUntil >= 0f) { lineUntil = -1f; Ui.Show(subtitle, false); } return; }
            Line l = lines.Dequeue(); lineUntil = real + l.seconds; who.text = l.name ?? ""; Ui.Show(who, !string.IsNullOrEmpty(l.name)); words.text = l.text; Ui.Show(subtitle, want > 0);
        }

        /// <summary>쓰러진 까닭을 알린다: 마지막으로 때린 자리에 있던 생물의 이름.</summary>
        private void Fell()
        {
            Creature by = null; float near = 8f; foreach (Creature c in CreatureWorld.All) { if (c == null || c.data == null) continue; float d = Vector3.Distance(c.transform.position, hurtFrom); if (d < near) { near = d; by = c; } }
            if (PlayerHealth.I != null && PlayerHealth.I.WakeSeconds > PlayerHealth.I.respawnSeconds) AddNote("동료가 일으켜 줄 때까지 기다립니다.", false, 8f); AddNote(by != null ? $"쓰러졌다: {by.data.displayName}의 공격" : "쓰러졌다: 상처가 너무 깊었다", true, 8f);
        }

        private void AddNote(string text, bool warn, float seconds)
        {
            Note n = null; foreach (Note x in notes) if (x.until > 0f && x.text == text) n = x; if (n != null) n.times++;
            else { n = notes[0]; foreach (Note x in notes) if (x.until < n.until) n = x; n.times = 1; n.text = text; n.box.style.opacity = 0f; n.box.BringToFront(); }
            n.until = Time.unscaledTime + seconds; n.label.text = n.times > 1 ? $"{text} ×{n.times}" : text; n.box.EnableInClassList("warn", warn); Ui.Show(n.box, true);
        }
        private void Notes(float real, float dt)
        {
            foreach (Note n in notes) { if (n.until <= 0f) continue; float left = n.until - real; if (left <= 0f) { n.until = 0f; Ui.Show(n.box, false); } else n.box.style.opacity = Mathf.Clamp01(left * 2f); }
        }
    }
}
