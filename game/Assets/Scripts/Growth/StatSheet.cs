using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>
    /// 성장이 바꾸는 능력치. 원래 수치(걷는 속도, 총의 반동)는 각 부품이 그대로 갖고, 여기는 거기에 곱하는 배율이다(기본 1).
    /// DarkSight(어두운 곳 밝기 0~1)와 HearRange(기척이 들리는 거리 m), BreatheAny(0보다 크면 밖의 공기로 숨 쉰다)만 기본 0인 양이다.
    /// </summary>
    public enum Stat { MaxHealth, DamageTaken, PoisonTaken, PushTaken, RegenRate, RegenDelay, MoveSpeed, SprintSpeed, JumpHeight, MeleeDamage, Recoil, Sway, Tiring, DarkSight, HearRange, BreatheAny,
        /// <summary>캐는 빠르기, 채광기가 달아오르는 빠르기, 캐는 소리, 결을 맞히는 폭, 공명이 쌓이는 빠르기, 장전 시간, 들 수 있는 무게, 추출 빠르기, 능력을 다시 쓰기까지.</summary>
        MineSpeed, MineHeat, MineNoise, SeamSize, Resonance, ReloadTime, Carry, Siphon, Cooldown }

    /// <summary>능력치 하나를 바꾸는 줄. 값 = (기본값 + add의 합) × mul의 곱.</summary>
    [Serializable]
    public class StatMod
    {
        public string stat;
        public float add;
        [Tooltip("0이면 1로 본다(적지 않은 것)")] public float mul;
        [NonSerialized] public Stat key; // GrowthData가 읽을 때 채운다
        public float Factor => mul == 0f ? 1f : mul;
    }

    /// <summary>능력치 표: 기본값 + 출처별 변경. 바꿀 때 미리 셈해 두고, 읽기는 배열 한 칸이라 할당이 없다.</summary>
    public sealed class StatSheet
    {
        private struct Entry { public string source; public Stat key; public float add, mul; }
        private static readonly int Count = Enum.GetValues(typeof(Stat)).Length; // Player보다 먼저 채워져야 한다
        /// <summary>플레이어의 능력치. 늘 있다. 성장이 없는 장면에서는 모두 기본값이다.</summary>
        public static readonly StatSheet Player = new StatSheet();

        private readonly List<Entry> entries = new List<Entry>(64);
        private readonly float[] basis = new float[Count], now = new float[Count];

        /// <summary>값이 바뀐 뒤.</summary>
        public event Action Changed;

        public StatSheet() { for (int i = 0; i < Count; i++) basis[i] = now[i] = Default((Stat)i); }
        public static float Default(Stat stat) => stat == Stat.DarkSight || stat == Stat.HearRange || stat == Stat.BreatheAny ? 0f : 1f;

        public float this[Stat stat] => now[(int)stat];
        public void SetBase(Stat stat, float value) { basis[(int)stat] = value; Refresh(); }

        /// <summary>한 출처의 변경을 통째로 바꾼다. 같은 출처를 다시 부르면 쌓이지 않고 갈아 끼운다.</summary>
        public void Set(string source, StatMod[] mods)
        {
            Drop(source); if (mods != null) foreach (StatMod m in mods) entries.Add(new Entry { source = source, key = m.key, add = m.add, mul = m.Factor }); Refresh();
        }

        public void Remove(string source) { if (Drop(source) > 0) Refresh(); }
        public void Clear() { entries.Clear(); for (int i = 0; i < Count; i++) basis[i] = Default((Stat)i); Refresh(); }

        private int Drop(string source) { int n = 0; for (int i = entries.Count - 1; i >= 0; i--) if (entries[i].source == source) { entries.RemoveAt(i); n++; } return n; }

        private void Refresh()
        {
            for (int s = 0; s < Count; s++)
            {
                float sum = basis[s], factor = 1f; for (int i = 0; i < entries.Count; i++) if ((int)entries[i].key == s) { sum += entries[i].add; factor *= entries[i].mul; }
                now[s] = Mathf.Max(0f, sum * factor);
            }
            Changed?.Invoke();
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Player.Changed = null; Player.Clear(); }
    }
}
