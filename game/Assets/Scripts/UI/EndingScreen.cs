using System.Collections;
using System.Collections.Generic;
using RPG.Core;
using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using RPG.World;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>결말의 글. 화면이 어두워지고 한 줄씩 뜬다(아무 단추로 넘긴다). 덧줄은 겪은 일에 따라 붙는다. 다 읽으면 지나온 날을 적고 이력을 남긴 뒤, 이 땅에 더 머물지 첫 화면으로 갈지 묻는다.</summary>
    public class EndingScreen : MonoBehaviour
    {
        private static readonly Dictionary<string, (string title, string[] lines)> Ends = new Dictionary<string, (string, string[])>
        {
            ["prewar"] = ("먼저 온 사람", new[] { "울타리 안에는 아직 커피 냄새가 난다.", "이들은 무엇이 오고 있는지 모른다. 나는 안다.", "내가 본 것을 전부 말해야 한다.", "전쟁은 아직 시작되지 않았다." }),
            ["war"] = ("남은 사람들", new[] { "살아남은 사람은 절반이 안 된다.", "그래도 문은 열렸고, 누군가 내 이름을 명단에 적었다.", "오늘부터 나는 혼자가 아니다.", "전쟁은 이제 시작이다." }),
            ["siege"] = ("마지막 한 동", new[] { "남은 사람을 한 손으로 셀 수 있다.", "그들은 나를 구조대라고 불렀다. 나는 고개를 젓지 못했다.", "이 한 동을 지키는 것에서 다시 시작한다." }),
            ["fallen"] = ("빈 개척지", new[] { "아무도 대답하지 않는다.", "명단 맨 끝에 내 이름이 있다. '도착 예정'.", "교신기에서 익숙한 목소리가 난다. \"들립니까. 여기는 개척단 통신실.\"", "그 방은 비어 있다." }),
        };
        private static EndingScreen i; public static bool Playing { get; private set; }
        /// <summary>지금 보이는 글(점검용).</summary>
        public static string Shown { get; private set; } = "";
        private VisualElement root, sheet; private Label line; private InputAction skip; private bool pressed, covered; private VisualElement card;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { i = null; Playing = false; Shown = ""; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)] private static void Make() { if (i != null) return; var go = new GameObject("EndingScreen"); DontDestroyOnLoad(go); i = go.AddComponent<EndingScreen>(); }
        private void Awake()
        {
            root = Ui.Root(gameObject, 26); sheet = Ui.Box(root, "full ending"); line = Ui.Text(sheet, "", "ending-line"); Ui.Show(sheet, false);
            skip = new InputAction("Skip", InputActionType.Button, "<Keyboard>/space"); foreach (string k in new[] { "<Keyboard>/enter", "<Keyboard>/e", "<Mouse>/leftButton", "<Gamepad>/buttonSouth" }) skip.AddBinding(k); skip.performed += _ => pressed = true;
        }
        private void OnEnable() { StoryEvents.Raised += Heard; UnityEngine.SceneManagement.SceneManager.sceneLoaded += Cut; } private void OnDisable() { StoryEvents.Raised -= Heard; UnityEngine.SceneManagement.SceneManager.sceneLoaded -= Cut; } private void OnDestroy() => skip.Dispose();
        private void Heard(string id, int n) { if (id == Colony.Joined && n == 1 && !Playing && !Save.Restoring) StartCoroutine(Tell()); }

        /// <summary>글을 읽는 동안 장면이 바뀌면(방장이 방을 닫았을 때) 걷는다. 이력은 글보다 먼저 적어 두었다.</summary>
        private void Cut(UnityEngine.SceneManagement.Scene s, UnityEngine.SceneManagement.LoadSceneMode m)
        {
            if (!Playing || m != UnityEngine.SceneManagement.LoadSceneMode.Single) return; StopAllCoroutines(); Save.Release(this); card?.RemoveFromHierarchy(); card = null; line.text = Shown = ""; Ui.Show(sheet, false); skip.Disable(); if (covered) { UiFocus.Pop(); Hud.Hidden = false; } covered = Leave = Playing = false; Time.timeScale = 1f;
        }

        /// <summary>겪은 일에 따라 붙는 줄.</summary>
        public static List<string> More()
        {
            var t = new List<string>(); int crew = StoryEvents.Count("crew.awake"); t.Add(crew == 0 ? "배에는 아직 네 사람이 자고 있다. 돌아가야 한다." : crew < 4 ? "나는 혼자 깨어 있지 않다. 남은 사람도 데리러 간다." : "다섯이 떠나 다섯이 닿았다.");
            if (StoryEvents.Has(Frontier.SpireFallen)) t.Add("서쪽 하늘은 내가 열었다. 그 길로 사람이 다닐 수 있다."); if (StoryEvents.Has("trace.done")) t.Add("우리를 쏜 것이 어디 있는지, 이제 나만 안다."); if (StoryEvents.Count(Marches.Broken) >= 5) t.Add("내가 막은 만큼 이들은 하루를 더 살았다."); if (StoryEvents.Count("boss.killed") >= 4) t.Add("큰 것들은 이제 그 땅에 없다."); if (StoryEvents.Count("growth.gained") >= 30) t.Add("이 몸은 이 땅이 만들었다."); if (StoryEvents.Has("herd.left") && !StoryEvents.Has("herd.ended")) t.Add("그때 그 무리를 두고 왔다. 이제 다른 것이 되어 있을 것이다."); return t;
        }

        private IEnumerator Tell()
        {
            Playing = true; Save.Hold(this); PlayerHealth me = PlayerHealth.I; bool safe = me != null && me.Invulnerable; if (me != null) me.Invulnerable = true; /* 이 사이의 저장에는 결말도 이력도 남지 않는다 */ string end = Road.Ending; CareerFile file = RPG.Coop.Party.Guest ? Career.Seal(end) : null; /* 손님은 방이 먼저 닫힐 수 있어 지금 적는다 */ (string title, string[] lines) e = Ends[end]; yield return new WaitForSecondsRealtime(0.6f); Dialogue d = Dialogue.I; for (float t = 0f; t < 12f && d != null && d.Busy; t += Time.unscaledDeltaTime) yield return null;
            UiFocus.Push(); covered = true; Hud.Hidden = true; skip.Enable(); Ui.Show(sheet, true); for (float t = 0f; t < 1f; t += Time.unscaledDeltaTime / 2.2f) { sheet.style.opacity = t; yield return null; } sheet.style.opacity = 1f; if (!RPG.Coop.Party.On) Time.timeScale = 0f;
            var all = new List<string>(e.lines); all.AddRange(More()); foreach (string s in all) yield return Say(s, 2.2f + Loc.T(s).Length * 0.085f); yield return Say(e.title, 3.5f, "title"); line.text = ""; Shown = "";
            file ??= Career.Seal(end); Save.Release(this); DayCycle day = DayCycle.I; VisualElement body = card = Ui.Panel(sheet, Loc.T(e.title), "w-m"); int minutes = Mathf.FloorToInt(Save.PlaySeconds / 60f);
            Ui.Text(body, $"지난 날: {(day != null ? day.Day : 1)}일째"); Ui.Text(body, $"걸린 시간: {minutes / 60}시간 {minutes % 60}분"); Ui.Text(body, $"익힌 것: {StoryEvents.Count("growth.gained")}가지"); Ui.Text(body, $"막은 진군대: {StoryEvents.Count(Marches.Broken)}"); Ui.Text(body, $"쓰러뜨린 우두머리: {StoryEvents.Count("boss.killed")} / 4", "text gap");
            Ui.Text(body, file != null ? "지금까지의 몸과 짐을 이력에 적었다. 다음 이야기에서 그대로 이어진다." : "이력을 적지 못했습니다. 디스크 공간을 확인하세요.", file != null ? "muted small gap" : "text gap"); int chosen = 0; Button stay = Ui.Button(body, "이 땅에 더 머문다", () => chosen = 1, "wide"); Ui.Button(body, "첫 화면으로", () => chosen = 2, "wide"); stay.Focus(); Shown = "끝";
            while (chosen == 0 && !Leave) yield return null; Leave = false; body.RemoveFromHierarchy(); card = null; covered = false; Time.timeScale = 1f; if (me != null) me.Invulnerable = safe; skip.Disable(); UiFocus.Pop(); Hud.Hidden = false; Shown = "";
            if (chosen == 2 && !RPG.Coop.Party.Guest && !Save.Write(Road.Slot, "개척지")) { Hud.Notice(Save.WhyNot ?? "저장하지 못했습니다.", true, 6f); chosen = 1; }
            if (chosen == 2) { Ui.Show(sheet, false); Playing = false; Loading.Go(GameMenu.TitleScene); yield break; }
            for (float t = 1f; t > 0f; t -= Time.unscaledDeltaTime / 1.5f) { sheet.style.opacity = t; yield return null; } Ui.Show(sheet, false); Playing = false;
        }
        /// <summary>점검용: 머물기를 고른 것과 같다.</summary>
        public static bool Leave;

        private IEnumerator Say(string s, float seconds, string css = null)
        {
            line.EnableInClassList("title", css != null); line.text = Shown = Loc.T(s); pressed = false; for (float t = 0f; t < seconds && !pressed; t += Time.unscaledDeltaTime) { line.style.opacity = Mathf.Min(1f, t / 0.7f, (seconds - t) / 0.5f); yield return null; }
            for (float t = line.resolvedStyle.opacity; t > 0f; t -= Time.unscaledDeltaTime * 4f) { line.style.opacity = t; yield return null; } line.style.opacity = 0f; yield return new WaitForSecondsRealtime(0.25f);
        }
    }
}
