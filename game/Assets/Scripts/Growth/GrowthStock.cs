using RPG.Items;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>성장 재료를 소지품에서 낸다. "ore_energy"는 제작기와 함께 쓰는 거점 에너지다: 제작기에 담긴 것과 지닌 광석을 풀면 나올 것을 더한다. 나머지 id는 물건의 id다.</summary>
    public static class GrowthStock
    {
        public const string Energy = "ore_energy";
        private static float Worth(string id, ItemData item) => id == Energy ? RecipeTable.Fuel(item) : item.id == id ? 1f : 0f;

        public static int InBag(string id)
        {
            float sum = id == Energy && MassConverter.Main != null ? MassConverter.Main.Energy : 0f; if (Inventory.I != null) foreach (Stack s in Inventory.I.Store.stacks) sum += Worth(id, s.item) * s.count; return Mathf.FloorToInt(sum + 0.001f);
        }

        /// <summary>need를 채울 때까지 뺀다. 뺀 양을 돌려준다(광석은 덩이째라 조금 넘칠 수 있다).</summary>
        public static int Pull(string id, int need)
        {
            MassConverter home = id == Energy ? MassConverter.Main : null; float got = home != null ? home.Spend(need) : 0f; if (Inventory.I == null) return Mathf.FloorToInt(got + 0.001f); ItemStore bag = Inventory.I.Store; // 담긴 것부터 쓰고, 모자라면 지닌 광석을 푼다
            for (int i = bag.stacks.Count - 1; i >= 0 && got < need - 0.001f; i--)
            {
                Stack s = bag.stacks[i]; float each = Worth(id, s.item); if (each <= 0f) continue; int n = Mathf.Min(s.count, Mathf.CeilToInt((need - got) / each - 0.001f)); bag.Split(s, n); got += each * n;
            }
            if (home != null && got > need) { home.Refund(got - need); return need; } return Mathf.FloorToInt(got + 0.001f);
        }
    }
}
