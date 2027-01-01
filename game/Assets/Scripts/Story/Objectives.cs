using System;
using System.Collections.Generic;
using RPG.Core;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>
    /// 목표. 자료(Quest, Step)를 따라 단계를 열고 닫는다. 여러 목표와 여러 갈래가 함께 갈 수 있다.
    /// 조건은 무슨 일이 일어났을 때만 살핀다. 화면은 Shown을 듣는다.
    /// </summary>
    public class Objectives : MonoBehaviour, ISaved
    {
        public class Active { public Quest quest; public Step step; public int[] from; }

        public static Objectives I { get; private set; }
        /// <summary>화면에 띄울 지금 목표: 글(없으면 빈 글), 도움말.</summary>
        public static event Action<string, string> Shown;
        /// <summary>마친 단계.</summary>
        public static event Action<Quest, Step> Completed;

        private readonly List<Active> active = new List<Active>();
        private readonly HashSet<string> started = new HashSet<string>(), done = new HashSet<string>();
        private bool dirty = true; private string shown = "";
        public IReadOnlyList<Active> All => active;
        /// <summary>따라가는 목표: 가장 나중에 열린 것.</summary>
        public Active Current => active.Count > 0 ? active[active.Count - 1] : null;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Shown = null; Completed = null; }

        private void Awake() { I = this; StoryEvents.Forget(); Save.Describe = () => I != null ? I.Current?.quest.title ?? "" : ""; }
        private void OnEnable() => StoryEvents.Raised += Mark;
        private void OnDisable() => StoryEvents.Raised -= Mark;
        private void OnDestroy() { if (I == this) I = null; }
        private void Mark(string id, int n) => dirty = true;
        /// <summary>이 목표를 따라간다: 화면과 나침반이 가리킨다.</summary>
        public void Track(Active a) { if (!active.Remove(a)) return; active.Add(a); shown = null; Show(); }

        private void Update() { if (!dirty || Save.Restoring) return; for (int i = 0; i < 32 && dirty; i++) { dirty = false; Check(); } Show(); }

        private void Check()
        {
            foreach (Quest q in StoryData.Quests)
            {
                if (started.Contains(q.id) || !Condition.All(q.startMet)) continue;
                started.Add(q.id); foreach (string s in q.first) Open(q, q.Find(s));
            }
            for (int i = 0; i < active.Count; i++) if (Finished(active[i])) { Close(active[i]); return; } // 하나 닫으면 처음부터 다시 본다(dirty가 켜진다)
        }

        private static bool Finished(Active a) { Condition[] c = a.step.doneMet; if (c.Length == 0) return false; for (int i = 0; i < c.Length; i++) if (!c[i].Met(a.from[i])) return false; return true; }

        private void Open(Quest q, Step s)
        {
            if (s == null || done.Contains(Key(q, s)) || active.Exists(a => a.step == s) || !Condition.All(s.whenMet)) return;
            active.Add(new Active { quest = q, step = s, from = Array.ConvertAll(s.doneMet, c => c.Base()) }); dirty = true;
            if (!string.IsNullOrEmpty(s.say)) Dialogue.Play(s.say);
        }

        private void Close(Active a)
        {
            Quest q = a.quest; Step s = a.step; active.Remove(a); done.Add(Key(q, s)); dirty = true;
            if (s.closes != null) active.RemoveAll(x => x.quest == q && Array.IndexOf(s.closes, x.step.id) >= 0);
            StoryEvents.Raise(Key(q, s)); if (s.raise != null) foreach (string r in s.raise) StoryEvents.Raise(r);
            if (s.next != null) foreach (string n in s.next) Open(q, q.Find(n));
            Completed?.Invoke(q, s); if (!active.Exists(x => x.quest == q)) StoryEvents.Raise(q.id + ".done");
        }

        private static string Key(Quest q, Step s) => q.id + "." + s.id;

        /// <summary>목표 글. 여럿 모으거나 여러 일을 해야 하는 단계면 뒤에 (2/5)를 붙인다.</summary>
        public static string TextOf(Active a) { Condition[] c = a.step.doneMet; if (c.Length == 1) return c[0].Need > 1 ? $"{a.step.text} ({c[0].Now(a.from[0])}/{c[0].Need})" : a.step.text; int met = 0; for (int i = 0; i < c.Length; i++) if (c[i].Met(a.from[i])) met++; return $"{a.step.text} ({met}/{c.Length})"; }

        private void Show() { Active a = Current; string t = a == null ? "" : TextOf(a); if (t == shown) return; shown = t; Shown?.Invoke(t, a?.step.hint ?? ""); }

        // ---------- 저장(이야기의 공책도 여기서 함께) ----------
        [Serializable] private class Opened { public string quest, step; public int[] from; }
        [Serializable] private class Saved { public List<string> ids = new List<string>(), started = new List<string>(), done = new List<string>(); public List<int> counts = new List<int>(); public List<Opened> open = new List<Opened>(); }

        public string Capture()
        {
            var s = new Saved(); s.started.AddRange(started); s.done.AddRange(done); StoryEvents.Write(s.ids, s.counts);
            foreach (Active a in active) s.open.Add(new Opened { quest = a.quest.id, step = a.step.id, from = a.from }); return JsonUtility.ToJson(s);
        }

        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); StoryEvents.Read(s.ids, s.counts); started.Clear(); started.UnionWith(s.started); done.Clear(); done.UnionWith(s.done); active.Clear();
            foreach (Opened o in s.open)
            {
                Quest q = StoryData.Quest(o.quest); Step t = q?.Find(o.step); if (t == null) continue; // 새 판에서 빠진 단계
                int[] from = o.from; if (from == null || from.Length != t.doneMet.Length) from = Array.ConvertAll(t.doneMet, c => c.Base());
                active.Add(new Active { quest = q, step = t, from = from });
            }
            dirty = true; shown = null;
        }
    }
}
