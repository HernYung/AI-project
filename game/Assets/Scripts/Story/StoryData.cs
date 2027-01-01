using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>
    /// 이야기 자료. Resources/Story/*.json을 모두 읽어 하나로 합친다. 파일을 더하면 이야기가 늘어난다.
    /// source에는 근거를 적는다: 정사 번호(STY-0005) 또는 "Claude 제안".
    /// </summary>
    [Serializable]
    public class StoryFile { public Speaker[] speakers; public Talk[] talks; public Quest[] quests; public Message[] messages; public LogEntry[] logs; public CommsRules comms; }

    /// <summary>말하는 이. 이름이 정해지면 여기만 바꾼다.</summary>
    [Serializable] public class Speaker { public string id, name; }

    /// <summary>대사 한 묶음. 끝나면 "said.이름"이 일어난다. when이 차면 저절로 나온다(한 번).</summary>
    [Serializable]
    public class Talk
    {
        public string id, source; public Line[] lines; public string[] when;
        [Tooltip("여러 번 나와도 되는 대사")] public bool repeat;
        [Tooltip("기다리는 다른 대사보다 먼저")] public bool urgent;
        [NonSerialized] public Condition[] whenMet;
    }

    /// <summary>대사 한 줄. seconds가 0이면 글 길이로 정한다. sound는 Resources/Voice 아래 소리 이름(아직 비어 있다. 있으면 그 길이를 따른다).</summary>
    [Serializable] public class Line { public string who, text, sound; public float seconds, gap; }

    /// <summary>목표 한 줄기. start가 차면 시작하고, 끝나면 "이름.done"이 일어난다. 단계를 마칠 때마다 "목표.단계"가 일어난다.</summary>
    [Serializable]
    public class Quest { public string id, title, source; public string[] start, first; public Step[] steps; [NonSerialized] public Condition[] startMet; public Step Find(string id) => Array.Find(steps, s => s.id == id); }

    [Serializable]
    public class Step
    {
        public string id, text, hint;
        [Tooltip("화면에 가리킬 자리(StoryWatch의 자리 이름)")] public string mark;
        [Tooltip("제작기에서 만들어야 하는 물건 이름. 제작기 맨 위 '지금 필요한 것'에 나온다")] public string make;
        [Tooltip("시작할 때 나올 대사")] public string say;
        [Tooltip("이것이 모두 차면 끝난다")] public string[] done;
        [Tooltip("앞 단계가 끝났을 때 이것이 맞아야 시작한다(갈래)")] public string[] when;
        [Tooltip("이어지는 단계. 여럿이면 함께 시작한다")] public string[] next;
        [Tooltip("이 단계를 마치면 닫히는 다른 갈래")] public string[] closes;
        [Tooltip("마칠 때 일으킬 일")] public string[] raise;
        [NonSerialized] public Condition[] doneMet, whenMet;
    }

    /// <summary>개척단 교신 한 통. 알아들을 때까지 다시 온다. 충분히 들리면 "comms.이름"이 일어난다.</summary>
    [Serializable] public class Message { [Tooltip("기다리는 다른 교신보다 먼저")] public bool urgent; public string id, source, who, title; public string[] when, lines; public float min; [NonSerialized] public Condition[] whenMet; }

    /// <summary>줍는 기록. talk가 있으면 음성 기록이라 주울 때 재생된다.</summary>
    [Serializable] public class LogEntry { public string id, source, title, who, text, talk; }

    /// <summary>교신 품질 규칙. 값은 모두 임시다.</summary>
    [Serializable]
    public class CommsRules
    {
        public bool set; public string[] start; [NonSerialized] public Condition[] startMet;
        [Tooltip("품질: 고장, 수리 뒤, 개척선 조각의 신호 증폭기를 떼면(relay) 더함, 첨탑이 무너지면(sky) 더함, 높은 곳에서 더함, 폭풍이 뺌, 받을 때마다 흔들림")] public float broken, repaired, relay, sky, height, storm, wobble;
        [Tooltip("높이 덕을 보기 시작하는 높이와 다 보는 높이(기지에서 m)")] public float heightFrom, heightTo;
        [Tooltip("교신 사이(초), 처음, 부른 뒤 기다림")] public float gapMin, gapMax, firstGap, callWait;
        [Tooltip("이만큼 들으면 알아들은 것으로 친다")] public float understood;
    }

    public static class StoryData
    {
        private static Dictionary<string, Talk> talks; private static Dictionary<string, Quest> quests; private static Dictionary<string, LogEntry> logs; private static Dictionary<string, string> names;
        private static readonly List<Talk> auto = new List<Talk>(); private static readonly List<Message> messages = new List<Message>();
        private static CommsRules rules;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => talks = null;

        public static Dictionary<string, Quest>.ValueCollection Quests { get { Load(); return quests.Values; } }
        public static Dictionary<string, Talk>.ValueCollection Talks { get { Load(); return talks.Values; } }
        public static List<Talk> AutoTalks { get { Load(); return auto; } }
        public static List<Message> Messages { get { Load(); return messages; } }
        public static CommsRules Comms { get { Load(); return rules; } }
        public static Talk Talk(string id) { Load(); return Get(talks, id, "대사"); }
        public static Quest Quest(string id) { Load(); return Get(quests, id, "목표"); }
        public static LogEntry Log(string id) { Load(); return Get(logs, id, "기록"); }
        public static string NameOf(string who) { Load(); return names.TryGetValue(who ?? "", out string n) ? n : who; }

        private static T Get<T>(Dictionary<string, T> from, string id, string kind) where T : class { if (id != null && from.TryGetValue(id, out T v)) return v; Debug.LogWarning($"[Story] 없는 {kind}: {id}"); return null; }

        private static void Load()
        {
            if (talks != null) return; talks = new Dictionary<string, Talk>(); quests = new Dictionary<string, Quest>(); logs = new Dictionary<string, LogEntry>(); names = new Dictionary<string, string>(); auto.Clear(); messages.Clear(); rules = new CommsRules();
            foreach (TextAsset file in Resources.LoadAll<TextAsset>("Story"))
            {
                StoryFile f; try { f = JsonUtility.FromJson<StoryFile>(file.text); } catch (ArgumentException e) { Debug.LogError($"[Story] {file.name}.json: {e.Message}"); continue; }
                foreach (var s in f.speakers ?? Array.Empty<Speaker>()) names[s.id] = s.name;
                foreach (var t in f.talks ?? Array.Empty<Talk>()) { t.whenMet = Condition.Parse(t.when); talks[t.id] = t; if (t.whenMet.Length > 0) auto.Add(t); }
                foreach (var q in f.quests ?? Array.Empty<Quest>()) { q.startMet = Condition.Parse(q.start); foreach (Step s in q.steps) { s.doneMet = Condition.Parse(s.done); s.whenMet = Condition.Parse(s.when); } quests[q.id] = q; }
                foreach (var m in f.messages ?? Array.Empty<Message>()) { m.whenMet = Condition.Parse(m.when); messages.Add(m); }
                foreach (var l in f.logs ?? Array.Empty<LogEntry>()) logs[l.id] = l;
                if (f.comms != null && f.comms.set) { rules = f.comms; rules.startMet = Condition.Parse(rules.start); }
            }
            rules.startMet ??= Array.Empty<Condition>();
        }
    }
}
