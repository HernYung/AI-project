using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace RPG.Items
{
    public class Recipe { public ItemData item; public int count; public float energy, seconds; public ItemAmount[] materials; }

    /// <summary>
    /// 만들기 숫자는 모두 표 하나(Resources/Items/Recipes.csv)에 있다. 줄마다: rule,이름,값 | fuel,물건,에너지 | make,물건,개수,에너지,초,재료(id*수 id*수).
    /// 재료 칸은 비워도 된다. 정사(SYS-0006)는 에너지만으로 만드는 것이라 기본 표에는 재료가 없다.
    /// </summary>
    public static class RecipeTable
    {
        private static List<Recipe> recipes;
        private static readonly Dictionary<ItemData, float> fuel = new Dictionary<ItemData, float>();
        private static readonly Dictionary<string, float> rules = new Dictionary<string, float>();

        public static List<Recipe> All { get { if (recipes == null) Load(); return recipes; } }
        public static Recipe For(ItemData item) { foreach (Recipe r in All) if (r.item == item) return r; return null; }
        /// <summary>하나를 넣으면 나오는 에너지. 연료가 아니면 0.</summary>
        public static float Fuel(ItemData item) { if (recipes == null) Load(); return item != null && fuel.TryGetValue(item, out float e) ? e : 0f; }
        public static float Rule(string name, float normal) { if (recipes == null) Load(); return rules.TryGetValue(name, out float v) ? v : normal; }

        private static void Load() { var t = Resources.Load<TextAsset>("Items/Recipes"); Read(t != null ? t.text : ""); }

        /// <summary>표를 읽는다. 틀린 줄은 줄 번호를 남기고 건너뛴다. 돌려주는 것은 틀린 줄 수.</summary>
        public static int Read(string text)
        {
            recipes = new List<Recipe>(); fuel.Clear(); rules.Clear(); int bad = 0; string[] lines = text.Split('\n');
            for (int i = 0; i < lines.Length; i++)
            {
                string line = lines[i].Trim().TrimStart('\uFEFF'); if (line.Length == 0 || line[0] == '#') continue; string[] c = line.Split(',');
                try { Row(c); } catch (Exception e) { bad++; Debug.LogWarning($"[Item] 제작 표 {i + 1}째 줄을 읽지 못했다: {line} ({e.Message})"); }
            }
            return bad;
        }

        private static void Row(string[] c)
        {
            switch (c[0].Trim())
            {
                case "rule": rules[c[1].Trim()] = Num(c[2]); break;
                case "fuel": fuel[Item(c[1])] = Num(c[2]); break;
                case "make":
                    var list = new List<ItemAmount>();
                    if (c.Length > 5) foreach (string part in c[5].Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries)) { string[] p = part.Split('*'); list.Add(new ItemAmount { item = Item(p[0]), count = p.Length > 1 ? int.Parse(p[1]) : 1 }); }
                    recipes.Add(new Recipe { item = Item(c[1]), count = Mathf.Max(1, int.Parse(c[2])), energy = Num(c[3]), seconds = Mathf.Max(0.1f, Num(c[4])), materials = list.ToArray() }); break;
                default: throw new FormatException("모르는 갈래");
            }
        }
        private static ItemData Item(string id) => ItemBook.Find(id.Trim()) ?? throw new FormatException("없는 물건 " + id);
        private static float Num(string s) => float.Parse(s, CultureInfo.InvariantCulture);

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        public static void ClearStatics() { recipes = null; fuel.Clear(); rules.Clear(); }
    }
}
