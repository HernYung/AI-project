using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Growth;
using RPG.Items;
using RPG.Weapons;
using RPG.World;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>다른 체계가 내놓은 저장 자리를 하나로 묶는다: 시각과 날씨, 걷힌 안개, 성장, 소지품과 입은 것, 가진 탄. 그 체계가 장면에 없으면 건너뛴다.</summary>
    public class WorldState : MonoBehaviour, ISaved
    {
        [Serializable] private class Item { public string id; public int count, used; public List<string> mods = new List<string>(); }
        [Serializable] private class Saved
        {
            public bool sky, bag, arms; public int day, weather; public float hour; public List<string> fog = new List<string>(); public string growth = "";
            public List<Item> items = new List<Item>(), worn = new List<Item>(); public List<string> quick = new List<string>(); public List<int> ammo = new List<int>();
        }
        private static readonly AmmoType[] ammoTypes = (AmmoType[])Enum.GetValues(typeof(AmmoType));

        public string Capture()
        {
            var s = new Saved(); if (DayCycle.I != null) { s.sky = true; s.day = DayCycle.I.Day; s.hour = DayCycle.I.Hour; s.weather = Weather.I != null ? (int)Weather.I.Kind : -1; }
            if (CampFog.I != null) CampFog.I.Save(s.fog); if (PlayerGrowth.I != null) s.growth = JsonUtility.ToJson(PlayerGrowth.I.State);
            Inventory bag = Inventory.I; if (bag == null) return JsonUtility.ToJson(s);
            s.bag = true; foreach (Stack k in bag.Store.stacks) s.items.Add(Write(k)); foreach (WearSlot w in Enum.GetValues(typeof(WearSlot))) if (w != WearSlot.None && bag.Worn(w) != null) s.worn.Add(Write(bag.Worn(w)));
            foreach (ItemData q in bag.Quick) s.quick.Add(q != null ? q.id : "");
            if (bag.TryGetComponent(out WeaponArsenal arms)) { s.arms = true; foreach (AmmoType t in ammoTypes) s.ammo.Add(arms.Ammo(t)); }
            return JsonUtility.ToJson(s);
        }

        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); if (s.sky && DayCycle.I != null) { DayCycle.I.Restore(s.day, s.hour); if (s.weather >= 0 && Weather.I != null) Weather.I.Set((WeatherKind)s.weather, true); }
            if (CampFog.I != null) CampFog.I.Load(s.fog); if (s.growth.Length > 0 && PlayerGrowth.I != null) PlayerGrowth.I.Load(JsonUtility.FromJson<GrowthState>(s.growth));
            Inventory bag = Inventory.I; if (!s.bag || bag == null) return;
            foreach (WearSlot w in Enum.GetValues(typeof(WearSlot))) if (w != WearSlot.None) bag.TakeOff(w);
            bag.Store.stacks.Clear(); bag.Store.Touch(); foreach (Item i in s.worn) { Stack k = Read(i); if (k == null) continue; bag.Store.stacks.Add(k); bag.Wear(k); }
            foreach (Item i in s.items) { Stack k = Read(i); if (k != null) bag.Store.stacks.Add(k); } bag.Store.Touch();
            for (int i = 0; i < bag.Quick.Length && i < s.quick.Count; i++) bag.SetQuick(i, s.quick[i].Length > 0 ? ItemBook.Find(s.quick[i]) : null);
            if (s.arms && bag.TryGetComponent(out WeaponArsenal arms)) for (int i = 0; i < ammoTypes.Length && i < s.ammo.Count; i++) arms.SetAmmo(ammoTypes[i], s.ammo[i]);
        }

        private static Item Write(Stack k) { var i = new Item { id = k.item.id, count = k.count, used = k.used }; foreach (ItemData m in k.mods) i.mods.Add(m.id); return i; }
        /// <summary>없어진 물건이면 null. 나머지는 그대로 돌려준다.</summary>
        private static Stack Read(Item i) { ItemData d = ItemBook.Find(i.id); if (d == null) { Debug.LogWarning($"[Save] 없는 물건: {i.id}"); return null; } var k = new Stack(d, i.count) { used = i.used }; foreach (string m in i.mods) { ItemData mod = ItemBook.Find(m); if (mod != null) k.mods.Add(mod); } return k; }
    }
}
