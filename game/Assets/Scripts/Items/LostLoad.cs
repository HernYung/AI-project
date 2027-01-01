using System.Collections.Generic;
using RPG.Creatures;
using RPG.UI;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>스스로 깨어날 때 지니고 있던 광석은 쓰러진 자리에 남는다. 나침반에 찍히고, 가서 다시 주우면 사라진다. 장비와 배운 것은 잃지 않는다. 동료가 일으키면 잃는 것이 없다.</summary>
    public static class LostLoad
    {
        private const string Id = "lost"; private const float Around = 7f;
        /// <summary>마지막으로 광석을 두고 온 자리. 없으면 null.</summary>
        public static Vector3? At { get; private set; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => At = null;

        private static bool Ore(ItemData d) => d != null && d.id.StartsWith("ore_", System.StringComparison.Ordinal);

        internal static void Leave(PlayerHealth who)
        {
            Inventory bag = who.GetComponent<Inventory>(); if (bag == null) return; var all = new List<Stack>(); foreach (Stack s in bag.Store.stacks) if (Ore(s.item)) all.Add(s); if (all.Count == 0) return;
            Vector3 mid = who.transform.position; int sum = 0; for (int i = 0; i < all.Count; i++)
            {
                Vector3 at = mid + Quaternion.Euler(0f, i * 137f, 0f) * Vector3.forward * (0.35f + 0.12f * i) + Vector3.up * 0.6f; Stack cut = bag.Store.Split(all[i], all[i].count); if (cut == null) continue;
                int n = cut.count; if (Pickup.Spawn(cut, at, Quaternion.Euler(0f, i * 70f, 0f), Vector3.up * 0.5f) == null) { bag.Store.Put(cut, true); continue; } sum += n;
            }
            if (sum == 0) return; Mark(mid); Hud.Notice($"캔 광석 {sum}덩이를 쓰러진 자리에 두고 왔다. 나침반에 표시했다", true, 7f);
        }

        /// <summary>불러올 때도 쓴다.</summary>
        internal static void Mark(Vector3? at) { At = at; if (at.HasValue) Hud.Mark(Id, at.Value, "두고 온 광석"); else Hud.Unmark(Id); }

        /// <summary>다 주웠으면 표시를 지운다.</summary>
        internal static void Look()
        {
            if (!At.HasValue) return; Vector3 at = At.Value; foreach (Pickup p in Pickup.Loose) if (p != null && p.Stack != null && Ore(p.Stack.item) && (p.transform.position - at).sqrMagnitude < Around * Around) return; Mark(null);
        }
    }
}
