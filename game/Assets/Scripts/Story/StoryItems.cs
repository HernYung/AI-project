using System.Collections.Generic;
using RPG.Items;
using UnityEngine;

namespace RPG.Story
{
    /// <summary>물건 체계의 일을 이야기에 알린다: 사이오닉 광석을 얻음(ore.mined), 제작기로 만듦(craft.made, craft.물건이름).</summary>
    public class StoryItems : MonoBehaviour
    {
        private const string Ore = "ore_crystal";
        private readonly List<MassConverter> makers = new List<MassConverter>(); private string making;
        private void OnEnable() { Inventory.Taken += Taken; MassConverter.Opened += Opened; }
        private void OnDisable() { Inventory.Taken -= Taken; MassConverter.Opened -= Opened; foreach (MassConverter m in makers) if (m != null) { m.Started -= Started; m.Finished -= Finished; } makers.Clear(); }
        private static void Taken(ItemData item, int n) { if (item.id == Ore) StoryEvents.Raise("ore.mined", n); }
        private void Opened(MassConverter m, Inventory bag) { if (makers.Contains(m)) return; makers.Add(m); m.Started += Started; m.Finished += Finished; }
        private void Started(MassConverter m) => making = m.Now == MassConverter.State.Making && m.Item != null ? m.Item.id : null;
        private void Finished(MassConverter m) { if (making == null) return; StoryEvents.Raise("craft.made"); StoryEvents.Raise("craft." + making); making = null; }
    }
}
