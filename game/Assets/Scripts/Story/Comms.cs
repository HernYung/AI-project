using System;
using System.Collections.Generic;
using RPG.Core;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Story
{
    /// <summary>
    /// 개척단 교신(STY-0004): 가끔, 간신히 이어진다.
    /// - 품질 = 통신 장비 상태 + 높은 곳 + 떼어 온 신호 증폭기 - 날씨. 규칙 값은 Resources/Story/comms.json에 있다.
    /// - 드문드문 신호가 들어온다. 품질만큼 글자가 깨지고, 들은 조각은 쌓인다. 알아들을 만큼 모이면 "comms.이름"이 일어나고 다음 교신으로 넘어간다.
    /// - 날씨 체계는 Comms.Storm에 0~1을 넣는다. "comms.call"이 일어나면(통신기에서 부르기) 곧 한 번 시도한다.
    /// </summary>
    public class Comms : MonoBehaviour, ISaved
    {
        public static Comms I { get; private set; }
        /// <summary>전파를 막는 날씨의 세기 0~1. 날씨 체계가 넣는다.</summary>
        public static float Storm { get; set; }
        /// <summary>교신이 들어올 때(품질). 화면의 안테나 표시 자리.</summary>
        public static event Action<float> Opened;

        [Tooltip("높이를 재는 기준(m). 기지 땅 높이")] public float groundHeight;
        private readonly Dictionary<string, string[]> known = new Dictionary<string, string[]>(); // 교신마다 줄마다 들은 글자
        private AudioSource noise; private float wait = -1f, hiss; private int tries; private Transform eye;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Storm = 0f; Opened = null; }

        private void Awake() { I = this; noise = gameObject.AddComponent<AudioSource>(); noise.playOnAwake = false; noise.loop = true; noise.spatialBlend = 0f; noise.volume = 0f; }
        private void OnEnable() => StoryEvents.Raised += Heard;
        private void OnDisable() => StoryEvents.Raised -= Heard;
        private void OnDestroy() { if (I == this) I = null; }
        private void Heard(string id, int n) { if (id == "comms.call") wait = wait < 0f ? StoryData.Comms.callWait : Mathf.Min(wait, StoryData.Comms.callWait); }

        public float Quality
        {
            get
            {
                CommsRules c = StoryData.Comms; if (eye == null && Camera.main != null) eye = Camera.main.transform; float up = eye != null ? eye.position.y - groundHeight : 0f;
                if (eye != null && RPG.Creatures.HiveStructure.Jams(eye.position)) return 0f; // 첨탑 둘레에서는 아무것도 들리지 않는다
                return Mathf.Clamp01((StoryEvents.Has("comms.repaired") ? c.repaired : c.broken) + (StoryEvents.Has("relay.restored") ? c.relay : 0f) + (RPG.World.Frontier.Ebbing ? c.sky : 0f) + c.height * Mathf.InverseLerp(c.heightFrom, c.heightTo, up) - c.storm * Mathf.Clamp01(Storm));
            }
        }

        private void Update()
        {
            if (Save.Restoring) return; CommsRules c = StoryData.Comms; float dt = Time.deltaTime;
            if (noise.isPlaying) { hiss -= dt; noise.volume = Mathf.MoveTowards(noise.volume, hiss > 0f ? 0.16f * RPG.Core.GameSettings.Volume(RPG.Core.SoundGroup.Voice) : 0f, dt * 0.4f); if (noise.volume <= 0f && hiss <= 0f) noise.Stop(); }
            if (!c.set || !Condition.All(c.startMet)) return;
            if (wait < 0f) { wait = c.firstGap; return; }
            wait -= dt; if (wait > 0f || Dialogue.I == null || Dialogue.I.Busy) return;
            wait = Random.Range(c.gapMin, c.gapMax); Message m = Next(); if (m != null) Receive(m, Quality + Random.Range(-c.wobble, c.wobble));
        }

        /// <summary>아직 다 알아듣지 못한 첫 교신.</summary>
        public static Message Next() { for (int k = 0; k < 2; k++) foreach (Message m in StoryData.Messages) if (m.urgent == (k == 0) && !StoryEvents.Has("comms." + m.id) && Condition.All(m.whenMet)) return m; return null; }

        /// <summary>교신 한 통을 받는다. 품질이 모자라면 잡음만 들린다.</summary>
        public void Receive(Message m, float quality)
        {
            quality = Mathf.Clamp01(quality); tries++; Opened?.Invoke(quality); if (noise.clip == null) noise.clip = StorySounds.Clip("static"); if (!noise.isPlaying) noise.Play();
            string who = StoryData.NameOf(m.who); if (quality < m.min) { hiss = 2.5f; Dialogue.Add(new Spoken { who = who, text = "(잡음)", seconds = 2f, noise = 1f, radio = true }); StoryEvents.Raise("comms.noise"); return; }
            if (!known.TryGetValue(m.id, out string[] lines) || lines.Length != m.lines.Length) known[m.id] = lines = Array.ConvertAll(m.lines, Garble.Hide);
            float total = 0f, share = 0f;
            for (int i = 0; i < lines.Length; i++)
            {
                string text = Garble.Break(m.lines[i], quality, (uint)(tries * 131 + i * 17 + m.id.Length), ref lines[i], out float heard); float time = Dialogue.ReadTime(m.lines[i]); total += time + 0.5f; share += Garble.Share(lines[i]) / lines.Length;
                Dialogue.Add(new Spoken { who = who, text = heard < 0.12f ? "(잡음)" : text, seconds = time, noise = 1f - heard, radio = true });
            }
            hiss = total; StoryEvents.Raise("comms.heard"); if (share >= StoryData.Comms.understood) StoryEvents.Raise("comms." + m.id);
        }

        /// <summary>기록 화면용: 받은 교신과 지금까지 맞춰진 글.</summary>
        public IEnumerable<(Message message, string text)> Log() { foreach (Message m in StoryData.Messages) if (known.TryGetValue(m.id, out string[] l)) yield return (m, string.Join("\n", Array.ConvertAll(l, Garble.Read))); }

        [Serializable] private class Saved { public float wait; public int tries; public List<string> ids = new List<string>(), texts = new List<string>(); }
        public string Capture() { var s = new Saved { wait = wait, tries = tries }; foreach (var k in known) { s.ids.Add(k.Key); s.texts.Add(string.Join("\n", k.Value)); } return JsonUtility.ToJson(s); }
        public void Restore(string state) { var s = JsonUtility.FromJson<Saved>(state); wait = s.wait; tries = s.tries; known.Clear(); for (int i = 0; i < s.ids.Count; i++) known[s.ids[i]] = s.texts[i].Split('\n'); }
    }
}
