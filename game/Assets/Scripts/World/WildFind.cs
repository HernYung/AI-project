using System.Collections.Generic;
using RPG.Creatures;
using RPG.Growth;
using RPG.Interaction;
using RPG.Items;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 넓은 땅의 볼일. 가까이 가면 나침반에 뜨고, 순서도 시한도 없다. 화물 = 열면 물자와 쪽지. 선체 = 상처를 살피면 누가 쏘았는지의 단서. 수신점 = 맞추면 둘레의 볼일이 지도에 찍힌다.
    /// 물든 무리 = 군체로 바뀌는 중인 돌등수. 끊어 주면 전쟁이 조금 늦고, 두고 가면 그대로 잊히지 않는다. 몫은 함께 하는 모두가 저마다 받는다.
    /// </summary>
    public class WildFind : MonoBehaviour, IInteractable
    {
        public enum Kind { Cargo, Hull, Perch, Herd }
        public Kind kind; public string id; [TextArea] public string note = "";
        public static readonly List<WildFind> All = new List<WildFind>();
        private const float See = 70f, Reach = 420f; private float next; private bool pinned; private readonly List<Creature> herd = new List<Creature>(); private bool grazing; private float graze;
        private static readonly string[] titles = { "떨어진 화물", "부서진 선체", "높은 수신점", "물든 무리" };

        public string Key => "find." + id;
        public bool Done => StoryEvents.Has(Key);
        private bool Ready => StoryEvents.Has("opening.done");
        public string Prompt => Done ? "" : kind switch { Kind.Cargo => "화물을 연다", Kind.Hull => "상처를 살핀다", Kind.Perch => "수신기를 맞춘다", _ => "" };
        public bool CanInteract => !Done && kind != Kind.Herd && Ready;
        public void Interact(Interactor who) { if (CanInteract) StoryEvents.Raise(Key); }

        private void OnEnable() { All.Add(this); StoryEvents.Raised += Heard; }
        private void OnDisable() { All.Remove(this); StoryEvents.Raised -= Heard; if (pinned) Hud.Unmark(Key); }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || PlayerHealth.I == null) return; next = Time.time + Random.Range(0.5f, 0.7f); Vector3 p = PlayerHealth.I.transform.position; float far = Vector3.Distance(p, transform.position); bool show = Ready && !Done && (far < See || StoryEvents.Has("hint." + id) && far < 900f);
            if (show != pinned) { pinned = show; if (show) { Hud.Mark(Key, transform.position + Vector3.up * 1.5f, titles[(int)kind]); } else Hud.Unmark(Key); } if (kind == Kind.Herd) { if (!RPG.Coop.Party.Guest) Herd(); else if (!Done && far < 300f) Stain(); }
        }

        /// <summary>들어온 사람의 화면에서도 물든 것으로 보이게 한다. 생물의 모습은 방장이 보내지 않는다.</summary>
        private void Stain() { herd.RemoveAll(c => c == null); foreach (Creature c in CreatureWorld.All) if (c != null && c.data != null && c.data.id == "wild_hulkback" && !herd.Contains(c) && Vector3.Distance(c.transform.position, transform.position) < 30f) { RPG.Effects.SurfaceFx.Dress(c.body.skins, RPG.Effects.SurfaceFx.Look.Hive); herd.Add(c); } }

        private void Herd()
        {
            if (Done || !StoryEvents.Has("firstday.done")) { return; } float near = float.MaxValue; foreach (PlayerHealth q in PlayerHealth.All) if (q != null) near = Mathf.Min(near, Vector3.Distance(q.transform.position, transform.position));
            if (!grazing) { if (near > 130f || near < 45f || RPG.Coop.CoopBank.I == null) return; CreatureData d = System.Array.Find(RPG.Coop.CoopBank.I.creatures, x => x != null && x.id == "wild_hulkback"); int pack = CreatureWorld.NewPack(); for (int k = 0; k < 12 && herd.Count < 2; k++) { Vector2 r = Random.insideUnitCircle * 9f; if (!CreatureWorld.Ground(transform.position + new Vector3(r.x, 0f, r.y), 40f, 90f, out RaycastHit g) || g.normal.y < 0.7f || CreatureLand.Deep(g.point)) continue; Creature c = CreatureWorld.Spawn(d, g.point, Random.Range(0f, 360f), pack); if (c == null) break; RPG.Effects.SurfaceFx.Dress(c.body.skins, RPG.Effects.SurfaceFx.Look.Hive); herd.Add(c); } grazing = herd.Count > 0; return; }
            herd.RemoveAll(c => c == null || c.Dead); if (herd.Count == 0) { StoryEvents.Raise(Key); StoryEvents.Raise("herd.ended"); return; } if (near < 40f && !StoryEvents.Has("herd.seen")) StoryEvents.Raise("herd.seen"); if (near < 40f) graze = 1f; if (near < 300f) return; foreach (Creature c in herd) Destroy(c.gameObject); herd.Clear(); grazing = false; if (graze > 0f && !StoryEvents.Has("herd.left")) StoryEvents.Raise("herd.left"); graze = 0f;
        }

        /// <summary>찾은 일은 모두에게 가므로 셈은 저마다 제 것만 올린다. 다시 보내지 않는다.</summary>
        private static void Count(string id) => RPG.Coop.CoopSession.Quietly(() => StoryEvents.Raise(id));

        private void Heard(string what, int count)
        {
            if (what != Key || count > 1) return; PlayerGrowth g = PlayerGrowth.I; Inventory bag = Inventory.I; void Energy(int n) { if (g != null) g.AddStock(GrowthStock.Energy, n); }
            switch (kind)
            {
                case Kind.Cargo: // 물자는 연 자리에 쏟아진다. 탄은 저마다 받는다
                    Energy(10); if (bag != null && bag.TryGetComponent(out WeaponArsenal arms)) { arms.AddAmmo(AmmoType.Rifle, 60); arms.AddAmmo(AmmoType.Light, 24); }
                    if (!RPG.Coop.Party.Guest) for (int k = 0; k < 3; k++) { ItemData item = ItemBook.Find(k == 0 ? "ore_copper" : "ore_iron"); if (item != null) Pickup.Spawn(item, 2, transform.position + Vector3.up * 1.2f + Quaternion.Euler(0f, k * 120f, 0f) * Vector3.forward * 0.9f, Vector3.up * 1.5f); }
                    RPG.Audio.Sound.Play("ui/open", transform.position); Hud.Notice("소총탄 60, 권총탄 24, 에너지 +10", false, 4f); break;
                case Kind.Hull: Energy(20); Count("wreck.seen"); break;
                case Kind.Perch: Energy(15); Count("perch.tuned"); int marked = 0; foreach (WildFind f in All) if (f != this && !f.Done && Vector3.Distance(f.transform.position, transform.position) < Reach && !StoryEvents.Has("hint." + f.id)) { marked++; Count("hint." + f.id); } Hud.Notice(marked > 0 ? $"둘레의 볼일 {marked}곳이 나침반에 잡혔다. 에너지 +15" : "둘레에 남은 볼일이 없다. 에너지 +15", false, 6f); break;
                case Kind.Herd: Energy(40); Hud.Notice("물든 무리를 끊었다. 에너지 +40", false, 5f); break;
            }
            if (note.Length > 0) Hud.Say(kind == Kind.Cargo ? "쪽지" : "", note, 0f);
        }
    }
}
