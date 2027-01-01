using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>
    /// 이야기의 공책: 무슨 일이 몇 번 일어났는지 센다. 다른 체계는 StoryEvents.Raise("ore.mined", 3)처럼 알리기만 하면 되고, 목표·대사·교신은 이 횟수로 움직인다.
    /// 쓰는 이름은 Resources/Story의 자료와 StoryWatch 머리말에 있다.
    /// </summary>
    public static class StoryEvents
    {
        private static readonly Dictionary<string, int> counts = new Dictionary<string, int>();
        /// <summary>일어난 일의 이름과 지금까지의 횟수.</summary>
        public static event Action<string, int> Raised;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { counts.Clear(); Raised = null; }

        public static int Count(string id) => counts.TryGetValue(id, out int n) ? n : 0;
        /// <summary>이 앞글자로 시작하는 일이 몇 가지 일어났는가.</summary>
        public static int CountOf(string start) { int n = 0; foreach (string id in counts.Keys) if (id.StartsWith(start, StringComparison.Ordinal)) n++; return n; }
        public static bool Has(string id) => Count(id) > 0;
        public static void Raise(string id, int amount = 1) { if (string.IsNullOrEmpty(id) || amount <= 0) return; int n = counts[id] = Count(id) + amount; Raised?.Invoke(id, n); }

        internal static void Write(List<string> ids, List<int> ns) { foreach (var c in counts) { ids.Add(c.Key); ns.Add(c.Value); } }
        internal static void Read(List<string> ids, List<int> ns) { counts.Clear(); for (int i = 0; i < ids.Count; i++) counts[ids[i]] = ns[i]; }
        /// <summary>장면을 새로 열 때. 불러오기면 바로 뒤에 다시 채워진다.</summary>
        internal static void Forget() => counts.Clear();
    }

    /// <summary>
    /// 조건 한 줄. "ore.mined>=5" 다섯 번 이상, "ship.left" 한 번 이상, "!hab.landed" 아직, "+ship.entered" 이 단계가 시작된 뒤로 셈, "a|b>=2" 둘 중 하나.
    /// </summary>
    public class Condition
    {
        private struct Term { public string id; public int need; public bool not, fresh; }
        private Term[] terms;
        /// <summary>화면에 "2/5"로 보일 수. 하나면 1.</summary>
        public int Need => terms[0].need;

        public static Condition[] Parse(string[] lines) => lines == null ? Array.Empty<Condition>() : Array.ConvertAll(lines, l => new Condition { terms = Array.ConvertAll(l.Split('|'), One) });

        private static Term One(string s)
        {
            var t = new Term { need = 1 }; s = s.Trim(); int at = s.IndexOf(">=", StringComparison.Ordinal);
            if (at > 0) { t.need = int.Parse(s.Substring(at + 2)); s = s.Substring(0, at).Trim(); }
            if (s.StartsWith("!")) { t.not = true; s = s.Substring(1); } else if (s.StartsWith("+")) { t.fresh = true; s = s.Substring(1); }
            t.id = s; return t;
        }

        /// <summary>"+" 조건이 셈을 시작할 값.</summary>
        public int Base() { foreach (Term t in terms) if (t.fresh) return StoryEvents.Count(t.id); return 0; }
        public int Now(int from) { Term t = terms[0]; return Mathf.Clamp(StoryEvents.Count(t.id) - (t.fresh ? from : 0), 0, t.need); }
        public bool Met(int from = 0) { foreach (Term t in terms) if (StoryEvents.Count(t.id) - (t.fresh ? from : 0) >= t.need != t.not) return true; return false; }
        public static bool All(Condition[] list) { foreach (Condition c in list) if (!c.Met()) return false; return true; }
    }
}
