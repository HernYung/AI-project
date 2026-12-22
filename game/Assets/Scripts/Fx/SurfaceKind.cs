using System;
using System.Collections.Generic;
using RPG.Creatures;
using UnityEngine;

namespace RPG.Effects
{
    /// <summary>맞은 면의 재질: 흙, 바위(콘크리트), 쇠, 살, 갑각, 나무.</summary>
    public enum SurfaceKind { Dirt, Rock, Metal, Flesh, Shell, Wood }

    /// <summary>콜라이더에서 재질을 알아낸다. 생물이면 갈래로, 아니면 물리 재질·오브젝트·그리기 재질의 이름에 든 낱말로 고른다. 한 번 본 것은 기억한다.</summary>
    public static class Surfaces
    {
        private static readonly Dictionary<Collider, SurfaceKind> known = new Dictionary<Collider, SurfaceKind>(256);
        private static readonly (string word, SurfaceKind kind)[] words =
        {
            ("rock", SurfaceKind.Rock), ("boulder", SurfaceKind.Rock), ("stone", SurfaceKind.Rock), ("ore_", SurfaceKind.Rock), ("cliff", SurfaceKind.Rock), ("concrete", SurfaceKind.Rock), ("fir_", SurfaceKind.Wood), ("trunk", SurfaceKind.Wood), ("wood", SurfaceKind.Wood), ("bark", SurfaceKind.Wood),
            ("ground", SurfaceKind.Dirt), ("soil", SurfaceKind.Dirt), ("dirt", SurfaceKind.Dirt), ("sand", SurfaceKind.Dirt), ("hill", SurfaceKind.Dirt), ("terrain", SurfaceKind.Dirt), ("flesh", SurfaceKind.Flesh), ("shell", SurfaceKind.Shell), ("hive", SurfaceKind.Shell), ("metal", SurfaceKind.Metal),
        };

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => known.Clear();

        public static SurfaceKind Of(Collider c)
        {
            if (c == null) return SurfaceKind.Dirt; if (known.TryGetValue(c, out SurfaceKind k)) return k; if (known.Count > 1024) known.Clear(); return known[c] = Look(c);
        }

        private static SurfaceKind Look(Collider c)
        {
            if (c is TerrainCollider) return SurfaceKind.Dirt; Creature body = c.GetComponentInParent<Creature>(); if (body != null) return body.data.faction == Faction.Hive ? SurfaceKind.Shell : SurfaceKind.Flesh;
            SurfaceKind k; if (c.sharedMaterial != null && Match(c.sharedMaterial.name, out k)) return k; if (Match(c.name, out k)) return k;
            Renderer r = c.GetComponentInChildren<Renderer>(); if (r == null) r = c.GetComponentInParent<Renderer>(); return r != null && r.sharedMaterial != null && Match(r.sharedMaterial.name, out k) ? k : SurfaceKind.Metal;
        }

        private static bool Match(string name, out SurfaceKind kind)
        {
            foreach ((string word, SurfaceKind k) in words) if (name.IndexOf(word, StringComparison.OrdinalIgnoreCase) >= 0) { kind = k; return true; }
            kind = SurfaceKind.Metal; return false;
        }
    }
}
