using System.Collections.Generic;
using RPG.Core;
using RPG.Items;
using RPG.UI;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>물건 체계의 일을 이야기에 알린다: 물건을 얻음(got.물건이름), 사이오닉 광석을 얻음(ore.mined), 제작기로 만듦(craft.made, craft.물건이름).</summary>
    public class StoryItems : MonoBehaviour
    {
        private const string Ore = "ore_crystal";
        private readonly List<MassConverter> makers = new List<MassConverter>(); private string making;
        private void OnEnable() { Inventory.Taken += Taken; Inventory.Fetched += Got; MassConverter.Opened += Opened; }
        private void OnDisable() { Inventory.Taken -= Taken; Inventory.Fetched -= Got; MassConverter.Opened -= Opened; foreach (MassConverter m in makers) if (m != null) { m.Started -= Started; m.Finished -= Finished; } makers.Clear(); }
        private static void Taken(ItemData item, int n) { Got(item, n); if (item.id == Ore) StoryEvents.Raise("ore.mined", n); }
        private static void Got(ItemData item, int n)
        {
            StoryEvents.Raise("got." + item.id, n);
            if (item.use == ItemUse.Equip) Once("hint.gun", $"무기 바꾸기 {(GameInput.Pad ? $"[{GameInput.Label("Next")}]" : $"[{GameInput.Label("Slot1")}]~[{GameInput.Label("Slot6")}] 또는 마우스 휠")}, 장전 [{GameInput.Label("Reload")}]"); // 처음 한 번만
            else if (item.id == "tool_miner" && Inventory.I != null) { int i = System.Array.IndexOf(Inventory.I.Quick, item); Once("hint.miner", i >= 0 ? $"채광기 들기 [{GameInput.Label("Quick" + i)}]" : $"채광기는 소지품 [{GameInput.Label("Bag")}]에서 든다"); }
        }
        private static void Once(string id, string text) { if (StoryEvents.Has(id)) return; StoryEvents.Raise(id); Hud.Notice(text, false, 9f); }
        private void Opened(MassConverter m, Inventory bag) { if (makers.Contains(m)) return; makers.Add(m); m.Started += Started; m.Finished += Finished; }
        private void Started(MassConverter m) => making = m.Now == MassConverter.State.Making && m.Item != null ? m.Item.id : null;
        private void Finished(MassConverter m) { if (making == null) return; StoryEvents.Raise("craft.made"); StoryEvents.Raise("craft." + making); making = null; }
    }
}
