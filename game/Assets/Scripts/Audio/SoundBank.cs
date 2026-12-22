using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Audio
{
    /// <summary>게임의 모든 소리 표. SoundBankBuilder가 Assets/World/Audio와 sounds.json을 읽어 Resources/Audio/SoundBank에 만든다.</summary>
    public class SoundBank : ScriptableObject
    {
        [Serializable]
        public class Entry
        {
            [Tooltip("갈래/이름. 예: weapon/rifle_shot")] public string key;
            public AudioClip[] clips = Array.Empty<AudioClip>();
            [Range(0f, 1f)] public float volume = 1f;
            [Tooltip("음높이를 흔드는 폭")] public float vary = 0.04f;
            [Tooltip("이 안에서는 제 크기로 들린다(m)")] public float near = 3f;
            [Tooltip("이보다 멀면 들리지 않는다(m). 0이면 자리가 없는 소리")] public float far = 60f;
            [Tooltip("동시에 울리는 수")] public int limit = 4;
            public bool loop;
            [NonSerialized] public int last = -1;

            /// <summary>방금 쓴 것을 빼고 고른다.</summary>
            public AudioClip Pick()
            {
                if (clips.Length < 2) return clips.Length == 0 ? null : clips[0]; bool first = last < 0 || last >= clips.Length;
                int i = UnityEngine.Random.Range(0, first ? clips.Length : clips.Length - 1); if (!first && i >= last) i++; last = i; return clips[i];
            }
        }

        public Entry[] sounds = Array.Empty<Entry>();
        private Dictionary<string, Entry> map;

        public Entry Find(string key)
        {
            if (map == null) { map = new Dictionary<string, Entry>(sounds.Length); foreach (Entry e in sounds) { e.last = -1; map[e.key] = e; } }
            return key != null && map.TryGetValue(key, out Entry found) ? found : null;
        }

        private void OnDisable() => map = null;
    }
}
