using System;
using System.Collections.Generic;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>한 칸. 총은 끼운 부착물, 도구는 쓴 횟수를 함께 들고 다닌다.</summary>
    [Serializable]
    public class Stack
    {
        public ItemData item;
        public int count = 1;
        public List<ItemData> mods = new List<ItemData>();
        public int used;
        public Stack() { }
        public Stack(ItemData item, int count) { this.item = item; this.count = count; }
        /// <summary>같은 물건끼리 합쳐도 잃는 것이 없는가.</summary>
        public bool Plain => mods.Count == 0 && used == 0;
        public float Weight { get { float w = item.weight * count; for (int i = 0; i < mods.Count; i++) w += mods[i].weight; return w; } }
    }

    /// <summary>저장 파일에 적는 한 칸.</summary>
    [Serializable]
    public class SavedStack
    {
        public string id = ""; public int count, used; public List<string> mods = new List<string>();
        public static SavedStack Of(Stack s) { var o = new SavedStack { id = s.item.id, count = s.count, used = s.used }; foreach (ItemData m in s.mods) o.mods.Add(m.id); return o; }
        /// <summary>없어진 물건이면 null. 나머지는 그대로 돌려준다.</summary>
        public Stack Back()
        {
            ItemData d = ItemBook.Find(id); if (d == null) { Debug.LogWarning($"[Save] 없는 물건: {id}"); return null; } var s = new Stack(d, count) { used = used };
            foreach (string m in mods) { ItemData mod = ItemBook.Find(m); if (mod != null) s.mods.Add(mod); } return s;
        }
        public static List<SavedStack> All(ItemStore store) { var all = new List<SavedStack>(); foreach (Stack s in store.stacks) all.Add(Of(s)); return all; }
        /// <summary>무게를 따지지 않고 적힌 그대로 채운다.</summary>
        public static void Fill(ItemStore store, List<SavedStack> from) { store.stacks.Clear(); foreach (SavedStack i in from) { Stack s = i.Back(); if (s != null) store.stacks.Add(s); } store.Touch(); }
    }

    /// <summary>물건을 담는 곳: 소지품, 상자, 창고. 무게와 길이로만 막는다.</summary>
    public class ItemStore
    {
        public readonly List<Stack> stacks = new List<Stack>();
        /// <summary>담을 수 있는 무게(kg). 0이면 끝이 없다.</summary>
        public float limit;
        /// <summary>들어가는 가장 긴 물건(m). 0이면 가리지 않는다.</summary>
        public float maxLength;
        /// <summary>담지 않았지만 함께 지는 무게(입은 장비).</summary>
        public float extra;
        public float Weight { get; private set; }
        public event Action Changed;

        /// <summary>count개 가운데 몇 개가 들어가는가.</summary>
        public int Room(ItemData item, int count) => Fits(item) ? limit <= 0f || item.weight <= 0f ? count : Mathf.Clamp(Mathf.FloorToInt((limit - extra - Weight) / item.weight + 0.001f), 0, count) : 0;
        public bool Fits(ItemData item) => item != null && item.Carried && (maxLength <= 0f || item.Length <= maxLength);
        public bool Accepts(Stack s) => Fits(s.item) && (limit <= 0f || Weight + extra + s.Weight <= limit + 0.001f);

        public int Count(ItemData item) { int n = 0; foreach (Stack s in stacks) if (s.item == item) n += s.count; return n; }
        public Stack Find(ItemData item) { foreach (Stack s in stacks) if (s.item == item) return s; return null; }

        /// <summary>들어가는 만큼 담고 담은 수를 돌려준다.</summary>
        public int Add(ItemData item, int count) { int n = Room(item, count); if (n <= 0) return 0; Fill(item, n); Touch(); return n; }

        /// <summary>한 칸을 통째로 담는다. 부착물과 쓴 횟수가 남는다. force면 무게를 넘겨도 담는다(벗은 장비).</summary>
        public bool Put(Stack s, bool force = false)
        {
            if (!force && !Accepts(s) || !s.item.Carried) return false; if (s.Plain) Fill(s.item, s.count); else stacks.Add(s); Touch(); return true;
        }

        private void Fill(ItemData item, int n)
        {
            int most = Mathf.Max(1, item.stack);
            for (int i = 0; i < stacks.Count && n > 0; i++) { Stack s = stacks[i]; if (s.item != item || !s.Plain || s.count >= most) continue; int k = Mathf.Min(n, most - s.count); s.count += k; n -= k; }
            while (n > 0) { int k = Mathf.Min(n, most); stacks.Add(new Stack(item, k)); n -= k; }
        }

        /// <summary>한 칸에서 n개를 떼어 낸다. 없는 칸이면 null.</summary>
        public Stack Split(Stack s, int n)
        {
            if (n <= 0 || !stacks.Contains(s)) return null; Stack cut = s; if (n < s.count) { s.count -= n; cut = new Stack(s.item, n); } else stacks.Remove(s); Touch(); return cut;
        }

        /// <summary>n개를 없앤다. 모자라면 아무것도 하지 않는다. 부착물이 달린 칸은 나중에 쓴다.</summary>
        public bool Remove(ItemData item, int n)
        {
            if (Count(item) < n) return false;
            for (int pass = 0; pass < 2; pass++) for (int i = stacks.Count - 1; i >= 0 && n > 0; i--) { Stack s = stacks[i]; if (s.item != item || pass == 0 && !s.Plain) continue; int k = Mathf.Min(n, s.count); s.count -= k; n -= k; if (s.count == 0) stacks.RemoveAt(i); }
            Touch(); return true;
        }

        /// <summary>from의 한 칸에서 n개를 여기로 옮긴다. 옮긴 수를 돌려준다.</summary>
        public int Pull(ItemStore from, Stack s, int n)
        {
            if (from == this || !from.stacks.Contains(s)) return 0; n = Mathf.Min(n, s.count); if (s.Plain) n = Room(s.item, n); else if (!Accepts(s)) n = 0; if (n <= 0) return 0; Put(from.Split(s, n), true); return n;
        }

        /// <summary>내용이 밖에서 바뀌었을 때(부착물)도 부른다.</summary>
        public void Touch() { Weight = 0f; foreach (Stack s in stacks) Weight += s.Weight; Changed?.Invoke(); }
    }
}
