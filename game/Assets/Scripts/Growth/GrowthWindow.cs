using System;
using System.Text;
using RPG.UI;
using UnityEngine;
using UnityEngine.UIElements;

namespace RPG.Growth
{
    /// <summary>
    /// 시술 캡슐의 창. 왼쪽은 항목 목록, 오른쪽은 고른 항목이 지금 하는 일과 다음 단계, 드는 재료. 전체 레벨이나 경험치 막대는 없다.
    /// 화면은 고르거나 바뀔 때만 새로 짠다. 배치만 여기서 정하고 모양은 uss가 정한다.
    /// </summary>
    public sealed class GrowthWindow
    {
        public enum Tab { Start, Body, Ware, Skill }
        private static readonly string[] TabNames = { "시작", "신체 강화", "사이버웨어", "기술 학습" };

        private readonly GrowthCapsule capsule;
        private readonly VisualElement root, tabs, detail, mid, figure, tree;
        private string route;
        private readonly Label note; private readonly VisualElement stock;
        private readonly ScrollView list;
        private Tab tab;
        private string picked;

        private PlayerGrowth Guest => capsule.Guest;
        public bool Visible { get; private set; }

        public GrowthWindow(GrowthCapsule capsule)
        {
            this.capsule = capsule; var host = new GameObject("GrowthWindow"); host.transform.SetParent(capsule.transform, false); root = Ui.Root(host, 10); VisualElement body = Ui.Panel(Ui.Box(root, "screen"), "시술 캡슐", "growth");
            VisualElement top = Row(body, "between gap"); tabs = Row(top, ""); stock = Ui.Box(top, "row");
            VisualElement main = Row(body, "grow gap"); main.style.alignItems = Align.Stretch; list = Ui.List(main, "gap-x"); list.style.flexGrow = 0f; list.style.width = Length.Percent(32f); mid = Ui.Box(main, "growth-mid"); Ui.Box(mid, "stage-glow"); figure = Ui.Box(mid, "growth-body"); tree = Ui.Box(mid, "tree"); detail = Ui.Box(main, "growth-detail");
            VisualElement foot = Row(body, "between"); note = Ui.Text(foot, "", "text warn-text"); Ui.Button(foot, "나가기", capsule.Leave); Ui.Show(root, false);
        }

        private static VisualElement Row(VisualElement parent, string css) => Ui.Box(parent, "row " + css);

        public void Show(bool on)
        {
            Visible = on; Ui.Show(root, on); if (!on) return; if (picked == null) tab = string.IsNullOrEmpty(Guest.State.start) ? Tab.Start : Tab.Body; Draw();
        }

        public void Note(string text) => note.text = text;
        public void Open(Tab to, string id = "") { tab = to; picked = id; note.text = ""; Draw(); }

        // ---------- 목록 ----------
        private void Draw()
        {
            GrowthData d = GrowthData.I; stock.Clear(); foreach (MaterialDef m in d.materials) { VisualElement chip = Ui.Box(stock, "chip"); Ui.Text(chip, m.name, "muted small"); Ui.Text(chip, Guest.Stock(m.id).ToString(), "chip-num"); }
            tabs.Clear(); for (int i = 0; i < TabNames.Length; i++) { var t = (Tab)i; Ui.Button(tabs, TabNames[i], () => Open(t), t == tab ? "tab on" : "tab"); }
            list.Clear(); detail.Clear(); tree.Clear(); bool routes = tab == Tab.Skill; Ui.Show(figure, !routes); Ui.Show(tree, routes); mid.EnableInClassList("wide-mid", routes); list.style.width = Length.Percent(routes ? 18f : 32f);
            switch (tab)
            {
                case Tab.Start: foreach (StartDef s in d.starts) Item(s.id, s.name, Guest.State.start == s.id ? "고름" : "", () => Detail(s)); break;
                case Tab.Body: foreach (BodyDef b in d.body) { int n = Guest.LevelOf(b); Item(b.id, b.name, n > 0 ? "Lv" + n : "", () => Detail(b)); } break;
                case Tab.Ware:
                    foreach (SlotDef slot in d.slots)
                    {
                        Ui.Text(list, slot.name, "text small muted"); bool any = false; foreach (WareDef w in d.wares) if (w.slot == slot.id && (Guest.Owned(w) || Guest.Worn(w))) { any = true; Item(w.id, w.name, Guest.Worn(w) ? "장착" : "보관", () => Detail(w)); }
                        if (!any) Ui.Text(list, "비어 있음", "text muted");
                    }
                    break;
                case Tab.Skill:
                    SkillDef at = d.Skill(picked); if (at != null) route = at.root; if (string.IsNullOrEmpty(route)) route = d.roots[0].id;
                    foreach (RootDef r in d.roots) { int deep = Guest.Depth(r); string id = r.id; Ui.Button(list, deep > 0 ? $"{r.name}   {deep}" : r.name, () => { route = id; picked = null; note.text = ""; Draw(); }, route == id ? "wide on" : "wide"); }
                    Tree(d, Array.Find(d.roots, r => r.id == route)); break;
            }
        }

        // ---------- 갈래의 나무 ----------
        /// <summary>처음 배우는 것이 맨 위. 먼저 필요한 것보다 한 줄 아래에 선다.</summary>
        private static int Row(GrowthData d, SkillDef s, int guard = 0)
        {
            int n = 0; if (s.needs != null && guard < 8) foreach (string id in s.needs) { SkillDef up = d.Skill(id); if (up != null && up.root == s.root) n = Mathf.Max(n, Row(d, up, guard + 1) + 1); } return n;
        }

        private void Tree(GrowthData d, RootDef r)
        {
            Ui.Text(tree, r.desc, "text gap muted"); SkillDef show = null; int last = 0; foreach (SkillDef s in d.skills) if (s.root == r.id) { if (show == null || s.id == picked) show = s; last = Mathf.Max(last, Row(d, s)); } if (show == null) return; picked = show.id;
            for (int row = 0; row <= last; row++)
            {
                if (row > 0) { bool lit = false; foreach (SkillDef s in d.skills) lit |= s.root == r.id && Row(d, s) == row && Guest.Learned(s); Ui.Box(tree, lit ? "tree-link lit" : "tree-link"); } VisualElement line = Ui.Box(tree, "tree-row");
                foreach (SkillDef s in d.skills)
                {
                    if (s.root != r.id || Row(d, s) != row) continue; string id = s.id; bool has = Guest.Learned(s), open = true; if (s.needs != null) foreach (string need in s.needs) open &= Guest.Has(need);
                    Ui.Button(line, s.name, () => { picked = id; note.text = ""; Draw(); }, "node" + (has ? " learned" : Guest.BlockLearn(s) == null ? " ready" : open ? "" : " far") + (id == picked ? " on" : ""));
                }
            }
            Detail(show);
        }

        /// <summary>목록 한 줄. 고른 것이 없으면 첫 줄을 고른다.</summary>
        private void Item(string id, string name, string state, Action show, string css = "wide")
        {
            if (string.IsNullOrEmpty(picked)) picked = id; bool on = picked == id; Button b = Ui.Button(list, state.Length > 0 ? $"{name}   {state}" : name, () => { picked = id; note.text = ""; Draw(); }, on ? css + " on" : css); if (css.EndsWith("child")) b.style.marginLeft = 22f; if (on) show();
        }

        // ---------- 자세히 ----------
        private void Head(string name, string desc) { Ui.Text(detail, name, "title gap"); Ui.Text(detail, desc, "text gap"); }

        private void Detail(StartDef s)
        {
            Head(s.name, s.desc); Ui.Text(detail, "하나를 거저 받는다. 나머지도 나중에 모두 배울 수 있다.", "text muted"); Act("이것으로 시작", Guest.BlockStart(s), () => Guest.Begin(s), GrowthData.I.learnSeconds);
        }

        private void Detail(BodyDef b)
        {
            int n = Guest.LevelOf(b); Head(n > 0 ? $"{b.name} Lv{n}" : b.name, b.desc); if (n > 0) Effects("지금", b.levels[n - 1].mods); if (n >= b.levels.Length) { Ui.Text(detail, "더 올릴 단계가 없다", "text muted"); return; }
            Effects($"Lv{n + 1}", b.levels[n].mods); Cost(b.levels[n].cost); Act("강화 시술", Guest.BlockRaise(b), () => Guest.Raise(b), GrowthData.I.surgerySeconds);
        }

        private void Detail(WareDef w)
        {
            Head(w.name, w.desc); Ability(w.ability); Effects("달면", w.mods); if (Guest.Worn(w)) { Act("떼어 내기", null, () => Guest.Unequip(w), GrowthData.I.surgerySeconds); return; }
            WareDef old = Guest.InSlot(w.slot); if (old != null) Ui.Text(detail, $"{old.name} 대신 단다", "text muted"); Cost(w.cost); Act("장착 시술", Guest.BlockEquip(w), () => Guest.Equip(w), GrowthData.I.surgerySeconds);
        }

        private void Detail(SkillDef s)
        {
            Head(s.name, s.desc); Ability(s.ability); Effects("배우면", s.mods); if (Guest.Learned(s)) { Ui.Text(detail, "이미 배웠다", "text muted"); return; }
            if (s.needs != null) foreach (string id in s.needs) Ui.Text(detail, $"필요: {Guest.NameOf(id)}{(Guest.Has(id) ? " (갖춤)" : "")}", Guest.Has(id) ? "text muted" : "text warn-text"); Cost(s.cost); Act("학습", Guest.BlockLearn(s), () => Guest.Learn(s), GrowthData.I.learnSeconds);
        }

        private void Ability(string id) { AbilityDef a = GrowthData.I.Ability(id); if (a != null) Ui.Text(detail, $"능력: {a.name} (다시 쓰기 {a.cooldown:0.#}초)", "text"); }
        private void Cost(CostLine[] cost) { if (cost != null) foreach (CostLine c in cost) { int have = Guest.Stock(c.id); Ui.Text(detail, $"{GrowthData.I.MaterialName(c.id)} {c.amount} (가진 것 {have})", have >= c.amount ? "text" : "text warn-text"); } }
        private void Effects(string when, StatMod[] mods) { if (mods == null || mods.Length == 0) return; Ui.Text(detail, when, "text small muted"); foreach (StatMod m in mods) Ui.Text(detail, Describe(m), "text"); }

        private void Act(string label, string block, Func<bool> act, float seconds)
        {
            Button b = Ui.Button(detail, label, () => { note.text = ""; capsule.Operate(act, seconds); }, "do"); b.style.marginTop = 14f; b.SetEnabled(block == null); if (block != null) Ui.Text(detail, block, "text warn-text");
        }

        /// <summary>능력치 한 줄을 사람 말로.</summary>
        public static string Describe(StatMod m)
        {
            string name = m.key switch
            {
                Stat.MaxHealth => "최대 체력", Stat.DamageTaken => "받는 피해", Stat.PoisonTaken => "독 피해", Stat.PushTaken => "맞을 때 밀리는 힘", Stat.RegenRate => "낫는 속도", Stat.RegenDelay => "낫기 시작할 때까지", Stat.MoveSpeed => "이동 속도", Stat.SprintSpeed => "달리기 속도",
                Stat.JumpHeight => "점프 높이", Stat.MeleeDamage => "근접 피해", Stat.Recoil => "총 반동", Stat.Sway => "조준 흔들림", Stat.Tiring => "숨이 차는 속도", Stat.DarkSight => "어두운 곳 밝기", Stat.BreatheAny => "밖의 공기로 숨 쉴 수 있다",
                Stat.MineSpeed => "캐는 빠르기", Stat.MineHeat => "채광기가 달아오르는 빠르기", Stat.MineNoise => "캐는 소리", Stat.SeamSize => "결을 맞히는 폭", Stat.Resonance => "공명이 쌓이는 빠르기", Stat.ReloadTime => "장전 시간", Stat.Carry => "들 수 있는 무게", Stat.Siphon => "추출 빠르기", Stat.Cooldown => "능력을 다시 쓰기까지", _ => "기척이 들리는 거리"
            };
            if (m.key == Stat.BreatheAny) return name; if (m.key == Stat.HearRange) return $"{name} +{m.add:0}m"; if (m.add != 0f) return $"{name} {m.add * 100f:+0;-0}%"; return $"{name} {(m.Factor - 1f) * 100f:+0;-0}%";
        }
    }
}
