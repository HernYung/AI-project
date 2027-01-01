using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Creatures;
using RPG.Growth;
using RPG.Items;
using RPG.Weapons;
using RPG.World;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>다른 체계가 내놓은 저장 자리를 하나로 묶는다: 시각과 날씨, 걷힌 안개, 성장, 소지품과 입은 것, 가진 탄, 생물 도감, 떨어진 물건. 그 체계가 장면에 없으면 건너뛴다.</summary>
    public class WorldState : MonoBehaviour, ISaved
    {
        [Serializable] private struct Left { public string id; public int n; }
        [Serializable] private class Saved
        {
            public bool sky, bag, arms, bare, unsuited, lost, marked; public Vector3 lostAt, markAt; public int day, weather; public float hour; public List<string> fog = new List<string>(); public string growth = "";
            public List<SavedStack> items = new List<SavedStack>(), worn = new List<SavedStack>(); public List<Left> rounds = new List<Left>(), bombs = new List<Left>(); public List<string> quick = new List<string>(); public List<int> ammo = new List<int>();
            public string[] codex = Array.Empty<string>(); public List<Pickup.Saved> loose = new List<Pickup.Saved>();
        }
        private void Awake() { if (!TryGetComponent(out RPG.Destruction.GlassMemory _)) gameObject.AddComponent<RPG.Destruction.GlassMemory>(); } // 깨진 창도 함께 저장한다

        private static readonly AmmoType[] ammoTypes = (AmmoType[])Enum.GetValues(typeof(AmmoType));

        public string Capture()
        {
            var s = new Saved { bare = RPG.FirstPerson.SuitHelmet.Bare, unsuited = !RPG.FirstPerson.BodySuit.Worn }; if (DayCycle.I != null) { s.sky = true; s.day = DayCycle.I.Day; s.hour = DayCycle.I.Hour; s.weather = Weather.I != null ? (int)Weather.I.Kind : -1; }
            if (LostLoad.At.HasValue) { s.lost = true; s.lostAt = LostLoad.At.Value; } if (RPG.UI.MapWindow.Mark.HasValue) { s.marked = true; s.markAt = RPG.UI.MapWindow.Mark.Value; }
            if (CampFog.I != null) CampFog.I.Save(s.fog); if (PlayerGrowth.I != null) s.growth = JsonUtility.ToJson(PlayerGrowth.I.State);
            s.codex = CreatureCodex.Save(); var makers = FindObjectsByType<MassConverter>(FindObjectsSortMode.None);
            foreach (Pickup p in Pickup.Loose) if (p.Stack != null && !Array.Exists(makers, m => m.Holds(p))) s.loose.Add(p.State());
            Inventory bag = Inventory.I; if (bag == null) return JsonUtility.ToJson(s);
            s.bag = true; bag.CountTool(); s.items = SavedStack.All(bag.Store); foreach (WearSlot w in Enum.GetValues(typeof(WearSlot))) if (w != WearSlot.None && bag.Worn(w) != null) s.worn.Add(SavedStack.Of(bag.Worn(w)));
            foreach (ItemData q in bag.Quick) s.quick.Add(q != null ? q.id : "");
            if (bag.TryGetComponent(out WeaponArsenal arms))
            {
                s.arms = true; foreach (AmmoType t in ammoTypes) s.ammo.Add(arms.Ammo(t));
                for (int i = 0; i < arms.WeaponCount; i++) s.rounds.Add(new Left { id = arms.DataAt(i).id, n = arms.RoundsOf(i) }); for (int i = 0; i < arms.GrenadeKinds; i++) s.bombs.Add(new Left { id = arms.GrenadeAt(i).id, n = arms.GrenadesOf(i) });
            }
            return JsonUtility.ToJson(s);
        }

        /// <summary>남의 방에 들어갈 때: 시각, 안개, 떨어진 물건은 방장의 것, 소지품과 성장은 내 것. 처음 온 사람은 새 소지품으로 시작한다.</summary>
        internal static string Visit(string host, string mine)
        {
            Saved h = JsonUtility.FromJson<Saved>(host), m = string.IsNullOrEmpty(mine) ? new Saved() : JsonUtility.FromJson<Saved>(mine);
            m.sky = h.sky; m.day = h.day; m.hour = h.hour; m.weather = h.weather; m.fog = h.fog; m.loose = h.loose; m.lost = m.marked = false; return JsonUtility.ToJson(m);
        }
        /// <summary>내 것만: 소지품, 성장, 도감.</summary>
        internal string Own() { var s = JsonUtility.FromJson<Saved>(Capture()); s.fog.Clear(); s.loose.Clear(); s.lost = s.marked = false; return JsonUtility.ToJson(s); }

        /// <summary>이력에 적을 주인공: 성장, 소지품, 입은 것, 탄, 도감. 거점 제작기에 담긴 에너지도 제 몫으로 넣는다.</summary>
        internal string Hero()
        {
            var s = JsonUtility.FromJson<Saved>(Own()); s.sky = false; s.day = s.weather = 0; s.hour = 0f; int left = MassConverter.Main != null ? Mathf.FloorToInt(MassConverter.Main.Energy) : 0; if (left <= 0 || s.growth.Length == 0) return JsonUtility.ToJson(s);
            var g = JsonUtility.FromJson<GrowthState>(s.growth); CostLine has = g.stock.Find(x => x.id == GrowthStock.Energy); if (has == null) g.stock.Add(new CostLine { id = GrowthStock.Energy, amount = left }); else has.amount += left; s.growth = JsonUtility.ToJson(g); return JsonUtility.ToJson(s);
        }
        /// <summary>이력의 주인공이 된다. 시각, 안개, 떨어진 물건은 지금 세상의 것을 둔다.</summary>
        internal void Become(string hero, bool clothes)
        {
            var s = JsonUtility.FromJson<Saved>(hero); s.sky = false; if (CampFog.I != null) CampFog.I.Save(s.fog); if (!clothes) { s.bare = RPG.FirstPerson.SuitHelmet.Bare; s.unsuited = !RPG.FirstPerson.BodySuit.Worn; } Restore(JsonUtility.ToJson(s));
        }

        public void Restore(string state)
        {
            var s = JsonUtility.FromJson<Saved>(state); RPG.FirstPerson.SuitHelmet.Set(s.bare); RPG.FirstPerson.BodySuit.Set(!s.unsuited); if (s.sky && DayCycle.I != null) { DayCycle.I.Restore(s.day, s.hour); if (s.weather >= 0 && Weather.I != null) Weather.I.Set((WeatherKind)s.weather, true); }
            if (CampFog.I != null) CampFog.I.Load(s.fog); if (s.growth.Length > 0 && PlayerGrowth.I != null) PlayerGrowth.I.Load(JsonUtility.FromJson<GrowthState>(s.growth));
            CreatureCodex.Load(s.codex); foreach (Pickup.Saved l in s.loose) { Stack k = l.stack.Back(); if (k == null) continue; Pickup p = Pickup.Spawn(k, l.at, l.turn, Vector3.zero); if (p != null) p.Place(l); }
            LostLoad.Mark(s.lost ? s.lostAt : (Vector3?)null); RPG.UI.MapWindow.SetMark(s.marked ? s.markAt : (Vector3?)null);
            Inventory bag = Inventory.I; if (!s.bag || bag == null) return;
            foreach (WearSlot w in Enum.GetValues(typeof(WearSlot))) if (w != WearSlot.None) bag.TakeOff(w);
            bag.Store.stacks.Clear(); bag.Store.Touch(); foreach (SavedStack i in s.worn) { Stack k = i.Back(); if (k == null) continue; bag.Store.stacks.Add(k); bag.Wear(k); }
            foreach (SavedStack i in s.items) { Stack k = i.Back(); if (k != null) bag.Store.stacks.Add(k); } bag.Store.Touch();
            for (int i = 0; i < bag.Quick.Length && i < s.quick.Count; i++) bag.SetQuick(i, s.quick[i].Length > 0 ? ItemBook.Find(s.quick[i]) : null);
            if (!s.arms || !bag.TryGetComponent(out WeaponArsenal arms)) return; for (int i = 0; i < ammoTypes.Length && i < s.ammo.Count; i++) arms.SetAmmo(ammoTypes[i], s.ammo[i]);
            foreach (Left r in s.rounds) for (int i = 0; i < arms.WeaponCount; i++) if (arms.DataAt(i).id == r.id) { arms.SetRounds(i, r.n); if (r.n > arms.RoundsOf(i)) arms.AddAmmo(arms.DataAt(i).ammo, r.n - arms.RoundsOf(i)); } // 큰 탄창은 꺼낼 때 끼워지므로 넘친 탄은 예비로 돌린다
            foreach (Left b in s.bombs) for (int i = 0; i < arms.GrenadeKinds; i++) if (arms.GrenadeAt(i).id == b.id) arms.SetGrenades(i, b.n);
        }
    }
}
