using System;
using System.Collections.Generic;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>관찰 기록: 처음 봄, 처음 잡음, 약점 발견. 도감 화면과 저장은 Noted를 듣거나 Save·Load를 쓴다. 같은 것은 한 번만 알린다.</summary>
    public static class CreatureCodex
    {
        public enum Note { Seen, Killed, Weakness, WeakHead }
        /// <summary>새 기록. 약점이면 셋째 값이 피해 종류다.</summary>
        public static event Action<CreatureData, Note, DamageType> Noted;
        private static readonly HashSet<string> notes = new HashSet<string>();
        private static readonly Dictionary<CreatureData, int> quick = new Dictionary<CreatureData, int>(); // 이미 아는 것을 할당 없이 거른다

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { notes.Clear(); quick.Clear(); Noted = null; }

        private static int Bit(Note note, DamageType type) => 1 << (note == Note.Weakness ? 8 + (int)type : (int)note);
        private static string Key(string id, Note note, DamageType type) => note == Note.Weakness ? $"{id}:{note}:{type}" : $"{id}:{note}";

        public static bool Has(CreatureData d, Note note, DamageType type = default)
        {
            int bit = Bit(note, type); if (quick.TryGetValue(d, out int had) && (had & bit) != 0) return true; if (!notes.Contains(Key(d.id, note, type))) return false; quick[d] = had | bit; return true;
        }

        internal static void Add(CreatureData d, Note note, DamageType type = default)
        {
            if (Has(d, note, type)) return; notes.Add(Key(d.id, note, type)); quick[d] = (quick.TryGetValue(d, out int had) ? had : 0) | Bit(note, type); Noted?.Invoke(d, note, type);
        }

        public static string[] Save() { var all = new string[notes.Count]; notes.CopyTo(all); return all; }
        public static void Load(string[] saved) { notes.Clear(); quick.Clear(); if (saved != null) notes.UnionWith(saved); }
    }
}
