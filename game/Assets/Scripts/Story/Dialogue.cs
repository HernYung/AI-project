using System;
using System.Collections.Generic;
using RPG.Core;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>화면에 띄울 자막 한 줄. radio면 교신이라 지직거리게 그려도 된다. noise는 0(또렷함)~1.</summary>
    public struct Spoken { public string who, text; public float seconds, noise; public bool radio; }

    /// <summary>대사 차례. 자료의 대사를 한 줄씩 내보내고, 끝나면 "said.이름"을 일으킨다. 자막은 Said를 듣는다.</summary>
    public class Dialogue : MonoBehaviour, ISaved
    {
        public static Dialogue I { get; private set; }
        public static event Action<Spoken> Said;
        /// <summary>기다리던 말이 모두 끝났을 때.</summary>
        public static event Action Quiet;

        private struct Item { public Spoken line; public string sound, ends; public float gap; }
        private readonly List<Item> queue = new List<Item>();
        private readonly List<string> waiting = new List<string>(), replay = new List<string>(); // 아직 끝나지 않은 묶음, 불러온 뒤 다시 들려줄 묶음
        private AudioSource voice; private float left; private bool speaking, look = true; private string ends;
        public bool Busy => speaking || queue.Count > 0;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Said = null; Quiet = null; }

        private void Awake() { I = this; voice = gameObject.AddComponent<AudioSource>(); voice.playOnAwake = false; voice.spatialBlend = 0f; }
        private void OnEnable() => StoryEvents.Raised += Heard;
        private void OnDisable() => StoryEvents.Raised -= Heard;
        private void OnDestroy() { if (I == this) I = null; }
        private void Heard(string id, int n) => look = true;

        /// <summary>대사 묶음을 차례에 넣는다. 한 번만 나오는 대사는 이미 나왔거나 기다리는 중이면 넘어간다.</summary>
        public static void Play(string id)
        {
            Talk t = I != null ? StoryData.Talk(id) : null; if (t == null || I.waiting.Contains(id) || !t.repeat && StoryEvents.Has("said." + id)) return;
            I.waiting.Add(id); int at = t.urgent ? 0 : I.queue.Count, last = t.lines.Length - 1;
            for (int i = 0; i <= last; i++)
            {
                Line l = t.lines[i]; var s = new Spoken { who = StoryData.NameOf(l.who), text = l.text, seconds = l.seconds > 0f ? l.seconds : ReadTime(l.text) };
                I.queue.Insert(at + i, new Item { line = s, sound = l.sound, gap = l.gap > 0f ? l.gap : 0.35f, ends = i == last ? id : null });
            }
        }

        /// <summary>자료에 없는 줄(교신)을 넣는다.</summary>
        public static void Add(in Spoken line) { if (I != null) I.queue.Add(new Item { line = line, gap = 0.5f }); }
        /// <summary>한국어 자막을 읽을 시간(초): 1초에 열한 글자쯤.</summary>
        public static float ReadTime(string text) => Mathf.Clamp(1.3f + text.Length * 0.09f, 1.8f, 9f);
        /// <summary>지금 줄을 넘긴다.</summary>
        public static void Skip() { if (I != null && I.speaking) { I.left = 0f; I.voice.Stop(); } }

        private void Update()
        {
            if (Save.Restoring) return;
            if (replay.Count > 0) { foreach (string id in replay) Play(id); replay.Clear(); } // 센 횟수(Objectives)까지 되살아난 뒤에
            if (look) { look = false; foreach (Talk t in StoryData.AutoTalks) if (!StoryEvents.Has("said." + t.id) && Condition.All(t.whenMet)) Play(t.id); }
            if (speaking)
            {
                voice.volume = RPG.Core.GameSettings.Volume(RPG.Core.SoundGroup.Voice); left -= Time.deltaTime; if (left > 0f) return; speaking = false; string id = ends; ends = null;
                if (id != null) { waiting.Remove(id); StoryEvents.Raise("said." + id); }
                if (queue.Count == 0) { Quiet?.Invoke(); return; }
            }
            if (queue.Count == 0) return;
            Item next = queue[0]; queue.RemoveAt(0); Spoken s = next.line; AudioClip clip = string.IsNullOrEmpty(next.sound) ? null : Resources.Load<AudioClip>("Voice/" + next.sound);
            if (clip != null) { s.seconds = clip.length; voice.clip = clip; voice.Play(); }
            speaking = true; ends = next.ends; left = s.seconds + next.gap; Said?.Invoke(s);
        }

        // 말하던 중에 저장했으면 불러온 뒤 그 묶음을 처음부터 다시 들려준다(뒤 진행이 "said."에 걸려 있다)
        [Serializable] private class Saved { public List<string> waiting; }
        public string Capture() => JsonUtility.ToJson(new Saved { waiting = waiting });
        public void Restore(string state) { queue.Clear(); waiting.Clear(); speaking = false; ends = null; look = true; replay.Clear(); replay.AddRange(JsonUtility.FromJson<Saved>(state).waiting); }
    }
}
