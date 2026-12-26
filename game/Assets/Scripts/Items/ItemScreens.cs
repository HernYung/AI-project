using System;
using System.Collections.Generic;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace RPG.Items
{
    /// <summary>
    /// 소지품(Tab), 상자, 제작기 창. 플레이어 오브젝트에 Inventory와 함께 붙인다. 내용이 바뀔 때만 다시 그린다.
    /// 왼쪽은 언제나 소지품, 가운데는 고른 물건의 설명과 할 일, 오른쪽은 입은 장비·상자·제작기.
    /// </summary>
    [RequireComponent(typeof(Inventory))]
    public class ItemScreens : MonoBehaviour
    {
        public enum Page { None, Bag, Box, Converter }
        public Page Open { get; private set; }
        /// <summary>소지품을 열기 전에 손목 단말기를 든다(WristTerminal). true면 다 든 뒤 ShowBag을 부른다.</summary>
        public static Func<ItemScreens, bool> Raise { get; set; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearRaise() => Raise = null;
        /// <summary>화면 바탕(Resources/UI/Panel)이 있어 창을 띄울 수 있는가.</summary>
        public bool Usable => root != null;
        public VisualElement Root => root;

        private const float ToastSeconds = 2.6f;
        private static readonly string[] KindNames = { "무기", "근접 무기", "탄약", "수류탄", "도구", "입는 장비", "총 부착물", "보급품", "부품", "재료", "광석", "생활용품", "설치물" };
        private static readonly string[] SlotNames = { "", "머리", "가슴", "어깨", "왼팔", "오른팔", "허리", "등허리", "등", "다리", "발" };
        private static readonly string[] ModNames = { "", "조준", "총구", "총열 밑", "탄창", "옆면", "개머리" };
        private static readonly string[] AxisNames = { "소리", "허리 사격 퍼짐", "조준 사격 퍼짐", "산탄 퍼짐", "반동", "사거리", "탄속", "피해", "연사", "장탄 수", "장전 시간", "조준 시간", "충전 시간", "배율" };

        private Inventory bag;
        private WeaponArsenal arsenal;
        private Storage box;
        private MassConverter converter;
        private VisualElement root, window, left, middle, right, bar;
        private Label title;
        private InputAction toggle, close;
        private Stack picked;
        private ItemData shown; // 제작 목록에서 고른 것
        private bool pickedInBox, breaking, dirty;
        private int openedFrame;

        private void Awake()
        {
            bag = GetComponent<Inventory>(); arsenal = GetComponent<WeaponArsenal>(); toggle = RPG.Core.GameInput.Make("Bag"); close = new InputAction("CloseBag", InputActionType.Button, "<Keyboard>/escape"); close.AddBinding("<Gamepad>/buttonEast");
            if (Resources.Load<PanelSettings>("UI/Panel") == null || Resources.Load<StyleSheet>("UI/Ui") == null) { Debug.LogWarning("[Item] Resources/UI/Panel과 Ui가 없어 소지품 창을 띄우지 않는다"); return; }
            var host = new GameObject("ItemScreens"); host.transform.SetParent(transform, false); root = Ui.Root(host, 10); window = Ui.Box(root, "items-window"); title = Ui.Text(window, "", "panel-title"); VisualElement columns = Ui.Box(window, "items-columns");
            left = Ui.Box(columns, "items-side"); middle = Ui.Box(columns, "items-detail"); right = Ui.Box(columns, "items-side"); Ui.Show(window, false);
        }

        private void OnEnable()
        {
            toggle.Enable(); close.Enable(); bag.Store.Changed += Mark; bag.GearChanged += Mark; Storage.Opened += ShowBox; MassConverter.Opened += ShowConverter; Inventory.Said += Toast; Inventory.Taken += OnTaken;
        }
        private void OnDisable()
        {
            Close(); toggle.Disable(); close.Disable(); bag.Store.Changed -= Mark; bag.GearChanged -= Mark; Storage.Opened -= ShowBox; MassConverter.Opened -= ShowConverter; Inventory.Said -= Toast; Inventory.Taken -= OnTaken;
        }
        private void OnDestroy() { toggle.Dispose(); close.Dispose(); }
        private void Mark() => dirty = true;

        // ---------- 여닫기 ----------
        public void ShowBag() => Show(Page.Bag);
        public void ShowBox(Storage s, Inventory who) { if (who != bag) return; if (root == null) { s.Close(); return; } Close(); box = s; box.Store.Changed += Mark; Show(Page.Box); }
        public void ShowConverter(MassConverter c, Inventory who) { if (who != bag || root == null) return; Close(); converter = c; c.Started += OnConverter; c.Finished += OnConverter; c.EnergyChanged += OnConverter; c.Progress += OnProgress; breaking = false; Recipe first = Needed() ?? (RecipeTable.All.Count > 0 ? RecipeTable.All[0] : null); shown = first?.item; Show(Page.Converter); }
        private void OnConverter(MassConverter c) => dirty = true;
        private void OnProgress(MassConverter c, float t, Vector3 at) { if (bar != null) Ui.Fill(bar, t); }

        private void Show(Page page)
        {
            if (root == null || Open == page) return; if (Open == Page.None) UiFocus.Push(); Open = page; openedFrame = Time.frameCount; Ui.Show(window, true); Refresh();
        }
        public void Close()
        {
            if (box != null) { box.Store.Changed -= Mark; box.Close(); box = null; }
            if (converter != null) { converter.Started -= OnConverter; converter.Finished -= OnConverter; converter.EnergyChanged -= OnConverter; converter.Progress -= OnProgress; converter = null; }
            picked = null; bar = null; if (Open == Page.None) return; Open = Page.None; Ui.Show(window, false); UiFocus.Pop();
        }

        private void Update()
        {
            if (root == null) return;
            if (Open == Page.None) { if (toggle.WasPressedThisFrame() && PlayerState.CanDrive && !RPG.Core.PlayerFeel.Locked && (Raise == null || !Raise(this))) ShowBag(); return; }
            if (PlayerState.Down) { Close(); return; }
            if (Time.frameCount != openedFrame && (toggle.WasPressedThisFrame() || close.WasPressedThisFrame())) { Close(); return; }
            Component far = box != null ? box : converter; if (far != null && (far.transform.position - transform.position).sqrMagnitude > 36f || Open == Page.Box && box == null || Open == Page.Converter && converter == null) { Close(); return; }
            if (dirty) Refresh();
        }

        // ---------- 짧은 알림 ----------
        private void OnTaken(ItemData item, int n) => Toast(n > 1 ? $"{item.displayName} {n}개" : item.displayName);
        private static void Toast(string text) => Hud.Notice(text, false, ToastSeconds);

        // ---------- 그리기 ----------
        private void Refresh()
        {
            dirty = false; bar = null; ItemStore from = pickedInBox && box != null ? box.Store : bag.Store; if (picked != null && !from.stacks.Contains(picked)) picked = null;
            if (picked == null && Open == Page.Box) { pickedInBox = box.Store.stacks.Count > 0; ItemStore first = pickedInBox ? box.Store : bag.Store; if (first.stacks.Count > 0) picked = first.stacks[0]; } // 빈 판 대신 첫 물건을 보여 준다
            window.EnableInClassList("items-small", Open == Page.Box); window.style.height = Open == Page.Box ? Mathf.Clamp(260f + 62f * Mathf.Max(Lines(bag.Store), Lines(box.Store)), 500f, 860f) : new StyleLength(StyleKeyword.Null);
            Vector2 l = Scrolled(left), r = Scrolled(right); left.Clear(); middle.Clear(); right.Clear(); title.text = Open == Page.Bag ? "소지품" : Open == Page.Box ? box.title : converter.title; StoreList(left, "소지품", bag.Store, false);
            if (Open == Page.Bag) { Detail(); Gear(); } else if (Open == Page.Box) { Detail(); StoreList(right, box.title, box.Store, true); } else Converter();
            Scroll(left, l); Scroll(right, r);
        }

        /// <summary>목록이 차지하는 줄 수(종류 이름은 반 줄).</summary>
        private static float Lines(ItemStore s) { float n = s.stacks.Count; int kinds = 0; foreach (Stack x in s.stacks) kinds |= 1 << (int)x.item.kind; for (; kinds != 0; kinds &= kinds - 1) n += 0.55f; return n; }

        // 다시 그려도 보던 자리를 지킨다
        private static Vector2 Scrolled(VisualElement side) => side.Q<ScrollView>()?.scrollOffset ?? Vector2.zero;
        private static void Scroll(VisualElement side, Vector2 to) { ScrollView v = side.Q<ScrollView>(); if (v != null && to != Vector2.zero) v.schedule.Execute(() => v.scrollOffset = to); }

        private static string Kg(float kg) => kg >= 10f ? $"{kg:F0}kg" : kg >= 0.1f ? $"{kg:F1}kg" : $"{kg * 1000f:F0}g";
        private static string Long(float m) => m >= 1f ? $"{m:F1}m" : $"{m * 100f:F0}cm";

        private void StoreList(VisualElement parent, string name, ItemStore store, bool inBox)
        {
            float load = store.Weight + store.extra; Ui.Text(parent, name, "items-head"); Ui.Text(parent, store.limit > 0f ? $"{load:F1} / {store.limit:F0}kg" : $"{load:F1}kg", "items-note"); if (store.limit > 0f) Ui.Fill(Ui.Bar(parent), load / store.limit);
            ScrollView list = Ui.List(parent); if (store.stacks.Count == 0) Ui.Text(list, "비어 있다", "items-note");
            for (int k = 0; k < KindNames.Length; k++)
            {
                bool head = false;
                foreach (Stack s in store.stacks)
                {
                    if ((int)s.item.kind != k) continue; if (!head) { head = true; Ui.Text(list, KindNames[k], "items-kind"); }
                    Stack one = s; Row(list, s.item, s.count, Kg(s.Weight), picked == s, () => { picked = one; pickedInBox = inBox; breaking = Open == Page.Converter; dirty = true; });
                }
            }
        }

        private static void Row(VisualElement parent, ItemData item, int count, string note, bool on, Action click)
        {
            Button b = Ui.Button(parent, "", click, on ? "item-row item-on" : "item-row"); VisualElement icon = Ui.Box(b, "item-icon"); if (item.icon != null) icon.style.backgroundImage = new StyleBackground(item.icon);
            Ui.Text(b, count > 1 ? $"{item.displayName} ×{count}" : item.displayName, "item-name"); Ui.Text(b, note, "item-note"); foreach (VisualElement c in b.Children()) c.pickingMode = PickingMode.Ignore;
        }

        private void About(ItemData item, Stack s)
        {
            VisualElement icon = Ui.Box(middle, "item-picture"); if (item.icon != null) icon.style.backgroundImage = new StyleBackground(item.icon);
            Ui.Text(middle, item.displayName, "items-head"); Ui.Text(middle, $"{KindNames[(int)item.kind]} · {Kg(item.weight)} · 길이 {Long(item.Length)}", "items-note"); Ui.Text(middle, item.description, "text item-text");
            if (item.wear != WearSlot.None) Ui.Text(middle, $"입는 자리: {SlotNames[(int)item.wear]}" + (item.carryBonus > 0f ? $", 더 들 수 있는 무게 {item.carryBonus:F0}kg" : ""), "items-note");
            foreach (ModEffect e in item.effects) Ui.Text(middle, e.axis == ModAxis.Zoom ? $"배율 {e.value:0.#}배" : $"{AxisNames[(int)e.axis]} {(e.value - 1f) * 100f:+0;-0}%", "items-note");
            if (s != null && s.item.mod != ModSlot.None) Ui.Text(middle, "맞는 총: " + Guns(item), "items-note");
        }

        private static string Guns(ItemData mod)
        {
            string text = ""; foreach (WeaponMounts w in ItemBook.Data.mounts) if (w.Find(mod) != null) foreach (ItemData d in ItemBook.Data.items) if (d.kind == ItemKind.Weapon && d.weaponId == w.weaponId) text += (text == "" ? "" : ", ") + d.displayName; return text == "" ? "없음" : text;
        }

        /// <summary>고른 물건의 설명과 할 일.</summary>
        private void Detail()
        {
            if (picked == null) { Ui.Text(middle, "물건을 고른다", "items-note"); return; }
            Stack s = picked; ItemData item = s.item; About(item, s); VisualElement act = Ui.Box(middle, "items-actions");
            if (Open == Page.Box)
            {
                ItemStore to = pickedInBox ? bag.Store : box.Store; string verb = pickedInBox ? "꺼내기" : "넣기";
                void Move(int n) { if (pickedInBox) bag.TakeFrom(box.Store, s, n); else if (to.Pull(bag.Store, s, n) == 0) Toast(to.Fits(item) ? "더 들어가지 않는다" : "너무 길어서 들어가지 않는다"); dirty = true; }
                Ui.Button(act, verb, () => Move(1)); if (s.count > 1) Ui.Button(act, $"모두 {verb}", () => Move(s.count)); return;
            }
            string use = item.use switch { ItemUse.Equip => "들기", ItemUse.Hold => "들기", ItemUse.Throw => "던지기", ItemUse.Load => "채우기", ItemUse.Heal => "쓰기", ItemUse.Wear => "입기", ItemUse.Eat => "먹기", ItemUse.Drink => "마시기", ItemUse.Breathe => "쓰기", ItemUse.Place => "놓기", _ => null };
            if (use != null) Ui.Button(act, use, () => { bag.Ask(s); dirty = true; });
            Ui.Button(act, "내려놓기", () => { bag.Drop(s, 1); dirty = true; }); if (s.count > 1) Ui.Button(act, "모두 내려놓기", () => { bag.Drop(s, s.count); dirty = true; });
            if (use != null && item.use != ItemUse.Wear)
            {
                VisualElement quick = Ui.Box(middle, "items-actions"); Ui.Text(quick, "빠른 칸", "items-note"); for (int i = 0; i < bag.Quick.Length; i++) { int at = i; bool mine = bag.Quick[i] == item; Ui.Button(quick, bag.QuickKey(i), () => bag.SetQuick(at, mine ? null : item), mine ? "small item-on" : "small"); }
            }
            if (item.kind == ItemKind.Weapon) Mounts(s);
        }

        /// <summary>총의 붙는 자리마다: 끼운 것(누르면 뺀다)과 지닌 것 가운데 맞는 부착물(누르면 끼운다).</summary>
        private void Mounts(Stack gun)
        {
            WeaponMounts mounts = ItemBook.Data.Mounts(gun.item.weaponId); if (mounts == null || mounts.mounts.Length == 0) return; ScrollView list = Ui.List(middle, "items-mounts");
            foreach (ModMount m in mounts.mounts)
            {
                Ui.Text(list, ModNames[(int)m.slot], "items-kind"); bool any = false;
                foreach (ItemData mod in m.fits)
                {
                    ItemData one = mod; if (gun.mods.Contains(mod)) { any = true; Row(list, mod, 1, "빼기", true, () => { bag.Detach(gun, one); dirty = true; }); } else if (bag.Store.Count(mod) > 0) { any = true; Row(list, mod, 1, "끼우기", false, () => { bag.Attach(gun, one); dirty = true; }); }
                }
                if (!any) Ui.Text(list, "비었음", "items-note");
            }
        }

        /// <summary>입은 장비, 빠른 칸, 예비 탄.</summary>
        private void Gear()
        {
            ScrollView list = Ui.List(right); Ui.Text(list, "입은 장비", "items-head");
            for (int i = 1; i < SlotNames.Length; i++) { var slot = (WearSlot)i; Stack w = bag.Worn(slot); if (w == null) { Ui.Text(list, SlotNames[i] + ": 없음", "items-note"); continue; } Row(list, w.item, 1, SlotNames[i] + " · 벗기", false, () => bag.TakeOff(slot)); }
            Ui.Text(list, "빠른 칸", "items-head"); for (int i = 0; i < bag.Quick.Length; i++) { ItemData q = bag.Quick[i]; if (q == null) Ui.Text(list, bag.QuickKey(i) + ": 없음", "items-note"); else { int at = i; Row(list, q, bag.Store.Count(q), bag.QuickKey(i) + " · 비우기", false, () => bag.SetQuick(at, null)); } }
            if (arsenal == null || ItemBook.Data == null) return; Ui.Text(list, "예비 탄", "items-head");
            foreach (ItemData d in ItemBook.Data.items) { if (d.use != ItemUse.Load || d.kind != ItemKind.Ammo || d.rounds > 30) continue; ItemData one = d; Row(list, d, 1, $"{arsenal.Ammo(d.ammo)} · 덜어내기", false, () => { if (!bag.Unload(one)) Toast("덜어낼 수 없다"); dirty = true; }); }
        }

        // ---------- 제작기 ----------
        /// <summary>따라가는 목표가 만들라고 한 물건.</summary>
        private static Recipe Needed()
        {
            var goals = RPG.Story.Objectives.I; if (goals == null) return null; for (int i = goals.All.Count - 1; i >= 0; i--) { string id = goals.All[i].step.make; if (!string.IsNullOrEmpty(id)) return RecipeTable.All.Find(r => r.item.id == id); } return null;
        }
        private void Converter()
        {
            MassConverter c = converter; Ui.Text(right, "거점 에너지", "items-head"); Ui.Text(right, "시술 캡슐과 함께 쓴다", "items-note"); Ui.Text(right, $"{c.Energy:F0} / {c.capacity:F0}", "items-note"); Ui.Fill(Ui.Bar(right, "bar-energy"), c.Energy / c.capacity);
            VisualElement feed = Ui.Box(right, "items-actions"); bool any = false; foreach (Stack s in bag.Store.stacks) { if (RecipeTable.Fuel(s.item) <= 0f) continue; any = true; ItemData ore = s.item; Ui.Button(feed, $"{ore.displayName} 넣기", () => Pour(ore, 1)); Ui.Button(feed, "모두", () => Pour(ore, int.MaxValue), "small"); break; } if (!any) Ui.Text(feed, "넣을 광석이 없다", "items-note");
            Recipe need = Needed(); if (need != null) { Ui.Text(right, "지금 필요한 것", "items-head"); Row(right, need.item, need.count, $"{need.energy:0.#}", !breaking && shown == need.item, () => { shown = need.item; breaking = false; picked = null; dirty = true; }); }
            Ui.Text(right, "만들 수 있는 물건", "items-head"); ScrollView list = Ui.List(right);
            for (int k = 0; k < KindNames.Length; k++)
            {
                bool head = false; foreach (Recipe r in RecipeTable.All) { if ((int)r.item.kind != k || !r.item.Carried) continue; if (!head) { head = true; Ui.Text(list, KindNames[k], "items-kind"); } ItemData one = r.item; Row(list, r.item, r.count, $"{r.energy:0.#}", !breaking && shown == r.item, () => { shown = one; breaking = false; picked = null; dirty = true; }); }
            }

            if (c.Now != MassConverter.State.Idle)
            {
                About(c.Item, null); Ui.Text(middle, c.Now == MassConverter.State.Making ? "만드는 중" : "에너지로 되돌리는 중", "items-note"); bar = Ui.Bar(middle, "bar-energy"); Ui.Fill(bar, c.Filled); if (c.Now == MassConverter.State.Making) Ui.Button(Ui.Box(middle, "items-actions"), "그만두기", () => c.Cancel(bag.Store)); return;
            }
            if (breaking && picked != null)
            {
                Stack s = picked; About(s.item, s); float worth = MassConverter.Worth(s.item), fuel = RecipeTable.Fuel(s.item); VisualElement act = Ui.Box(middle, "items-actions");
                if (fuel > 0f) { Ui.Text(middle, $"하나에 에너지 {fuel:0.#}", "items-note"); Ui.Button(act, "넣기", () => Pour(s.item, 1)); Ui.Button(act, "모두 넣기", () => Pour(s.item, s.count)); }
                else if (worth > 0f) { Ui.Text(middle, $"되돌아오는 에너지 {worth:0.#}", "items-note"); Ui.Button(act, "분해하기", () => { if (!c.Break(bag.Store, s)) Toast(c.PlateBusy ? "작업판에 물건이 남아 있다" : "에너지를 더 담을 수 없다"); dirty = true; }); }
                else Ui.Text(middle, "제작기로 분해할 수 없다", "items-note"); return;
            }
            Recipe pick = shown != null ? RecipeTable.For(shown) : null; if (pick == null) { Ui.Text(middle, "만들 물건을 고른다", "items-note"); return; }
            About(pick.item, null); Ui.Text(middle, $"에너지 {pick.energy:0.#} · {pick.seconds:0.#}초" + (pick.count > 1 ? $" · {pick.count}개" : ""), "items-note"); foreach (ItemAmount m in pick.materials) Ui.Text(middle, $"{m.item.displayName} {bag.Store.Count(m.item)}/{m.count}", "items-note");
            string why = c.Why(pick, bag.Store); if (why != null) Ui.Text(middle, why, "items-note"); Button make = Ui.Button(Ui.Box(middle, "items-actions"), "만들기", () => { string no = c.Why(pick, bag.Store); if (no != null) Toast(no); else c.Make(pick, bag.Store); dirty = true; }); make.SetEnabled(why == null);
        }
        private void Pour(ItemData ore, int n) { if (converter.Feed(bag.Store, ore, n) == 0) Toast("에너지를 더 담을 수 없다"); dirty = true; }
    }
}
