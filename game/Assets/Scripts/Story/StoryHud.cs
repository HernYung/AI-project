using RPG.Core;
using RPG.UI;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>이야기를 화면에 잇는다: 대사와 교신은 자막, 목표는 목표 줄과 나침반, 주운 기록은 알림줄. 연출 동안 HUD는 자막만 남긴다.</summary>
    public class StoryHud : MonoBehaviour
    {
        private StoryWatch watch; private bool hidden;
        private void Awake() => watch = GetComponent<StoryWatch>();
        private void OnEnable() { Dialogue.Said += Say; Objectives.Shown += Goal; Journal.Added += Found; }
        private void OnDisable() { Dialogue.Said -= Say; Objectives.Shown -= Goal; Journal.Added -= Found; if (hidden) Hud.Hidden = hidden = false; }
        private void Update() { if (PlayerFeel.Locked != hidden) Hud.Hidden = hidden = PlayerFeel.Locked; }

        private static void Say(Spoken s) => Hud.Say(s.who, s.text, s.seconds);
        private static void Found(LogEntry e) => Hud.Notice($"기록을 얻었다: {e.title}");
        private void Goal(string text, string hint)
        {
            string mark = Objectives.I.Current?.step.mark; Hud.Objective(text, !string.IsNullOrEmpty(mark) && watch.Find(mark, out Vector3 at) ? at : (Vector3?)null);
            if (hint.Length > 0) Hud.Notice(hint, false, 7f);
        }
    }
}
