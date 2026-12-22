using RPG.Items;
using UnityEngine;

namespace RPG.Growth
{
    /// <summary>성장 재료를 소지품에서 낸다. "ore_energy"는 광석을 풀면 나오는 에너지(제작 표의 연료)이고, 나머지 id는 물건의 id다.</summary>
    public static class GrowthStock
    {
        public const string Energy = "ore_energy";
        private static float Worth(string id, ItemData item) => id == Energy ? RecipeTable.Fuel(item) : item.id == id ? 1f : 0f;

        public static int InBag(string id)
        {
            if (Inventory.I == null) return 0; float sum = 0f; foreach (Stack s in Inventory.I.Store.stacks) sum += Worth(id, s.item) * s.count; return Mathf.FloorToInt(sum + 0.001f);
        }

        /// <summary>need를 채울 때까지 뺀다. 뺀 양을 돌려준다(광석은 덩이째라 조금 넘칠 수 있다).</summary>
        public static int Pull(string id, int need)
        {
            if (Inventory.I == null) return 0; ItemStore bag = Inventory.I.Store; float got = 0f;
            for (int i = bag.stacks.Count - 1; i >= 0 && got < need - 0.001f; i--)
            {
                Stack s = bag.stacks[i]; float each = Worth(id, s.item); if (each <= 0f) continue; int n = Mathf.Min(s.count, Mathf.CeilToInt((need - got) / each - 0.001f)); bag.Split(s, n); got += each * n;
            }
            return Mathf.FloorToInt(got + 0.001f);
        }
    }
}
