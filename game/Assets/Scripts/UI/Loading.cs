using System.Collections;
using RPG.Core;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;

namespace RPG.UI
{
    /// <summary>
    /// 불러오는 화면. 장면을 뒤에서 읽는 동안 게임 안 풍경, 도움말, 진행 막대를 보이고, 다 읽은 뒤 첫 몇 장면이 고르게 그려지면 걷힌다.
    /// 풍경은 Resources/UI/Covers의 그림이고 SiteShots(RPG_SITE=covers)가 게임 안에서 찍는다.
    /// </summary>
    public class Loading : MonoBehaviour
    {
        public static bool On { get; private set; }
        public static readonly string[] Covers = { "ship", "night", "shore", "relay", "wreck", "jungle" };
        private const float LongestWait = 6f, FadeTime = 0.7f, TipTime = 9f;

        public static readonly string[] Tips =
        {
            "총은 어디를 맞히느냐가 중요합니다. 다리를 쏘면 느려지고, 절반이 넘게 다치면 기어 다닙니다.",
            "다리를 다치면 걸음이 느려지고, 팔을 다치면 조준이 흔들립니다.",
            "산소는 떨어지지 않습니다. 하지만 먹고 마시려면 헬멧을 벗어야 합니다.",
            "야생 생물이 모두 먼저 덤비지는 않습니다. 제 땅을 지키는 것은 물러서면 보내 주기도 합니다.",
            "사이오닉 광석은 무리 지어 박혀 있습니다. 하나를 찾으면 둘레도 살펴보세요.",
            "서랍과 상자, 문은 대부분 열립니다. 잔해 속도 뒤져 보세요.",
            "잠시 멈추고 들어 보세요. 보이기 전에 소리가 먼저 들립니다.",
            "군체에 감염된 것은 되돌릴 수 없습니다.",
            "밤에는 멀리 보이지 않습니다. 떠나기 전에 시간을 확인하세요."
        };

        private static Loading i;
        private VisualElement root, back, bar; private Label tip; private float shown, from, tipAt; private int tipNo;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { i = null; On = false; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Begin() => Save.OpenScene ??= Go;

        /// <summary>장면을 연다. 빌드 목록에 없는 장면은 그대로 연다(편집기).</summary>
        public static void Go(string scene)
        {
            if (On) return; if (!Application.CanStreamedLevelBeLoaded(scene)) { SceneManager.LoadScene(scene); return; }
            if (i == null) { var go = new GameObject("Loading"); DontDestroyOnLoad(go); i = go.AddComponent<Loading>(); }
            i.StartCoroutine(i.Run(scene));
        }

        /// <summary>풍경 그림 하나. 없으면 어두운 바탕만 남는다.</summary>
        public static void Cover(VisualElement to, string name) { var t = Resources.Load<Texture2D>("UI/Covers/" + name); if (t != null) to.style.backgroundImage = t; }

        private IEnumerator Run(string scene)
        {
            On = true; UiFocus.Push(); root ??= Ui.Root(gameObject, 50); root.Clear(); root.style.opacity = 1f; root.pickingMode = PickingMode.Position;
            VisualElement full = Ui.Box(root, "load"); back = Ui.Box(full, "load-back"); Cover(back, Covers[Random.Range(0, Covers.Length)]); Ui.Box(full, "load-shade"); VisualElement foot = Ui.Box(full, "load-foot");
            tipNo = Random.Range(0, Tips.Length); Ui.Text(foot, "도움말", "goal-title"); tip = Ui.Text(foot, Tips[tipNo], "load-tip"); bar = Ui.Bar(foot, "thin load-bar"); shown = 0f; from = tipAt = Time.unscaledTime;
            yield return null; yield return null; // 화면이 먼저 그려진 뒤에 읽기 시작한다
            AsyncOperation op = SceneManager.LoadSceneAsync(scene); if (op == null) { End(); UiFocus.Pop(); yield break; }
            while (!op.isDone) { Step(op.progress); yield return null; }
            // 장면이 바뀌면 UiFocus가 센 것을 지운다. 되살리기가 끝나고 그림이 고르게 그려질 때까지만 덮어 둔다
            float at = Time.unscaledTime; int smooth = 0; while (Time.unscaledTime - at < LongestWait && (Save.Restoring || smooth < 4)) { smooth = Time.unscaledDeltaTime < 0.08f ? smooth + 1 : 0; Step(1f); yield return null; }
            root.pickingMode = PickingMode.Ignore; for (float t = 0f; t < FadeTime; t += Mathf.Min(Time.unscaledDeltaTime, 0.05f)) { Step(1f); root.style.opacity = 1f - t / FadeTime; yield return null; }
            End();
        }
        private void End() { root.Clear(); root.pickingMode = PickingMode.Ignore; On = false; }

        private void Step(float to)
        {
            shown = Mathf.MoveTowards(shown, to, Time.unscaledDeltaTime * 0.9f); Ui.Fill(bar, shown); float age = Time.unscaledTime - from; back.style.scale = new Scale(Vector3.one * (1f + Mathf.Min(age * 0.0035f, 0.08f)));
            if (Time.unscaledTime - tipAt > TipTime) { tipAt = Time.unscaledTime; tipNo = (tipNo + 1) % Tips.Length; tip.text = Tips[tipNo]; }
        }
    }
}
