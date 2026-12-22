using System;
using System.Collections.Generic;
using RPG.Core;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>주운 기록 모음. 기록 화면은 Found와 Added를 쓴다. 교신은 Comms.Log에 있다.</summary>
    public class Journal : MonoBehaviour, ISaved
    {
        public static Journal I { get; private set; }
        public static event Action<LogEntry> Added;
        private readonly List<string> found = new List<string>();
        /// <summary>주운 차례대로의 기록 이름. 글은 StoryData.Log(이름).</summary>
        public IReadOnlyList<string> Found => found;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Added = null; }
        private void Awake() => I = this;
        private void OnDestroy() { if (I == this) I = null; }

        public static void Add(string id)
        {
            LogEntry e = StoryData.Log(id); if (e == null || I == null || I.found.Contains(id)) return;
            I.found.Add(id); Added?.Invoke(e); if (!string.IsNullOrEmpty(e.talk)) Dialogue.Play(e.talk); StoryEvents.Raise("log." + id); StoryEvents.Raise("log.found");
        }

        [Serializable] private class Saved { public List<string> found; }
        public string Capture() => JsonUtility.ToJson(new Saved { found = found });
        public void Restore(string state) { found.Clear(); found.AddRange(JsonUtility.FromJson<Saved>(state).found); }
    }
}
