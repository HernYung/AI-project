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
        private Label title, hint; private readonly int[] kinds = { -1, -1, -1 }; // 소지품, 상자, 제작 목록에서 고른 갈래. -1 = 모두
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
            left = Ui.Box(columns, "items-side"); middle = Ui.Box(columns, "items-detail"); right = Ui.Box(columns, "items-side"); hint = Ui.Text(window, "", "items-hint"); Ui.Show(window, false);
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
                        Vector2 l = Scrolled(left), r = Scrolled(right); int at = Focused(); hint.text = ""; left.Clear(); middle.Clear(); right.Clear(); title.text = Open == Page.Bag ? "소지품" : Open == Page.Box ? box.title : converter.title; StoreList(left, "소지품", bag.Store, false);
            if (Open == Page.Bag) { Detail(); Gear(); } else if (Open == Page.Box) { Detail(); StoreList(right, box.title, box.Store, true); } else Converter();
            Scroll(left, l); Scroll(right, r); if (at >= 0) window.schedule.Execute(() => { List<Button> all = window.Query<Button>().ToList(); if (all.Count > 0) all[Mathf.Min(at, all.Count - 1)].Focus(); });
        }
        /// <summary>초점이 간 단추의 차례. 다시 그린 뒤 같은 자리로 돌려놓아 패드가 처음으로 튀지 않게 한다.</summary>
        private int Focused() => window.panel?.focusController?.focusedElement is Button now ? window.Query<Button>().ToList().IndexOf(now) : -1;

        // 다시 그려도 보던 자리를 지킨다
        private static Vector2 Scrolled(VisualElement side) => side.Q<ScrollView>()?.scrollOffset ?? Vector2.zero;
        private static void Scroll(VisualElement side, Vector2 to) { ScrollView v = side.Q<ScrollView>(); if (v != null && to != Vector2.zero) v.schedule.Execute(() => v.scrollOffset = to); }

        private static string Kg(float kg) => kg >= 10f ? $"{kg:F0}kg" : kg >= 0.1f ? $"{kg:F1}kg" : $"{kg * 1000f:F0}g";
        private static string Long(float m) => m >= 1f ? $"{m:F1}m" : $"{m * 100f:F0}cm";

        private void StoreList(VisualElement parent, string name, ItemStore store, bool inBox)
        {
            float load = store.Weight + store.extra; VisualElement top = Ui.Box(parent, "items-top"); Ui.Text(top, name, "items-head"); Ui.Text(top, store.limit > 0f ? $"{load:F1} / {store.limit:F0}kg" : $"{load:F1}kg", "items-load num"); if (store.limit > 0f) { VisualElement full = Ui.Bar(parent, load > store.limit * 0.9f ? "thin warn" : "thin"); Ui.Fill(full, load / store.limit); }
            int page = inBox ? 1 : 0, mask = 0; foreach (Stack s in store.stacks) mask |= 1 << (int)s.item.kind; Kinds(parent, mask, page);
            ScrollView list = Ui.List(parent); VisualElement grid = Ui.Box(list, "grid"); if (store.stacks.Count == 0) Ui.Text(list, "비어 있다", "items-note");
            for (int k = 0; k < KindNames.Length; k++)
                foreach (Stack s in store.stacks)
                {
                    if ((int)s.item.kind != k || kinds[page] >= 0 && kinds[page] != k) continue; Stack one = s;
                    Cell(grid, s.item, s.count > 1 ? s.count.ToString() : "", $"{s.item.displayName} · {Kg(s.Weight)}", picked == s, () => { picked = one; pickedInBox = inBox; breaking = Open == Page.Converter; dirty = true; });
                }
        }

        /// <summary>갈래 탭. 있는 갈래만 보인다. 하나뿐이면 탭을 두지 않는다.</summary>
        private void Kinds(VisualElement parent, int mask, int page)
        {
            if (kinds[page] >= 0 && (mask & 1 << kinds[page]) == 0) kinds[page] = -1; VisualElement row = Ui.Box(parent, "items-tabs"); if ((mask & mask - 1) == 0) return;
            for (int k = -1; k < KindNames.Length; k++) { if (k >= 0 && (mask & 1 << k) == 0) continue; int to = k; Ui.Button(row, k < 0 ? "모두" : KindNames[k], () => { kinds[page] = to; dirty = true; }, kinds[page] == k ? "items-tab on" : "items-tab"); }
        }

        /// <summary>그림 칸 하나. 가리키면 아래 줄에 이름과 할 일이 나온다.</summary>
        private Button Cell(VisualElement parent, ItemData item, string count, string says, bool on, Action click, string css = "")
        {
            Button b = Ui.Button(parent, "", click, "cell " + css + (on ? " on" : "")); VisualElement icon = Ui.Box(b, "icon"); icon.pickingMode = PickingMode.Ignore; if (item.icon != null) icon.style.backgroundImage = new StyleBackground(item.icon); if (count != "") Ui.Text(b, count, "count").pickingMode = PickingMode.Ignore;
            b.RegisterCallback<PointerEnterEvent>(_ => hint.text = says); b.RegisterCallback<PointerLeaveEvent>(_ => hint.text = ""); b.RegisterCallback<FocusEvent>(_ => hint.text = says); return b;
        }
        /// <summary>빈칸. 무엇이 들어갈 자리인지 작게 적는다.</summary>
        private static void Hole(VisualElement parent, string name, string css = "") { VisualElement e = Ui.Box(parent, "cell hole " + css); Ui.Text(e, name, "hole-name"); }

        private static void Row(VisualElement parent, ItemData item, int count, string note, bool on, Action click)
        {
            Button b = Ui.Button(parent, "", click, on ? "item-row item-on" : "item-row"); VisualElement icon = Ui.Box(b, "item-icon"); if (item.icon != null) icon.style.backgroundImage = new StyleBackground(item.icon);
            Ui.Text(b, count > 1 ? $"{item.displayName} ×{count}" : item.displayName, "item-name"); Ui.Text(b, note, "item-note"); foreach (VisualElement c in b.Children()) c.pickingMode = PickingMode.Ignore;
        }

        private void About(ItemData item, Stack s)
        {
            VisualElement stage = Ui.Box(middle, "stage"); Ui.Box(stage, "stage-glow"); Ui.Box(stage, "stage-ring"); Ui.Box(stage, "stage-ring thin"); VisualElement icon = Ui.Box(stage, "item-picture"); if (item.icon != null) icon.style.backgroundImage = new StyleBackground(item.icon);
            Ui.Text(middle, KindNames[(int)item.kind], "goal-title"); Ui.Text(middle, item.displayName, "item-title"); Ui.Text(middle, item.description, "text item-text");
            VisualElement specs = Ui.Box(middle, "specs"); if (item.kind == ItemKind.Weapon) Power(specs, item); VisualElement two = Ui.Box(specs, "spec-two"); Spec(two, "무게", Kg(item.weight)); Spec(two, "길이", Long(item.Length));
            if (item.wear != WearSlot.None) Spec(specs, "입는 자리", SlotNames[(int)item.wear]); if (item.carryBonus > 0f) Spec(specs, "더 들 수 있는 무게", $"+{item.carryBonus:F0}kg");
            foreach (ModEffect e in item.effects) Spec(specs, e.axis == ModAxis.Zoom ? "배율" : AxisNames[(int)e.axis], e.axis == ModAxis.Zoom ? $"{e.value:0.#}×" : $"{(e.value - 1f) * 100f:+0;-0}%");
            if (s != null && s.item.mod != ModSlot.None) Ui.Text(middle, "맞는 총: " + Guns(item), "items-note");
        }
        /// <summary>이름과 값 한 줄. fill이 0보다 크면 가는 막대로 견준다.</summary>
        private static void Spec(VisualElement parent, string name, string value, float fill = -1f) { VisualElement row = Ui.Box(parent, "spec"); Ui.Text(row, name, "spec-name"); if (fill >= 0f) Ui.Fill(Ui.Bar(row, "thin spec-bar"), fill); Ui.Text(row, value, "spec-value num"); }

        /// <summary>총의 세기를 다른 총과 견주어 보인다. 막대는 가장 센 총이 가득 찬 것.</summary>
        private void Power(VisualElement parent, ItemData item)
        {
            if (arsenal == null) return; WeaponData gun = null; float hit = 1f, rate = 1f, far = 1f, clip = 1f; for (int i = 0; i < arsenal.WeaponCount; i++) { WeaponData w = arsenal.DataAt(i); if (w == null) continue; if (w.id == item.weaponId) gun = w; hit = Mathf.Max(hit, Hit(w)); rate = Mathf.Max(rate, w.rpm); far = Mathf.Max(far, w.range); clip = Mathf.Max(clip, w.magazine); }
            if (gun == null) return; float Root(float a, float most) => Mathf.Sqrt(a / most); Spec(parent, "피해", $"{Hit(gun):F0}", Root(Hit(gun), hit)); Spec(parent, "연사", $"{gun.rpm:F0}", Root(gun.rpm, rate)); Spec(parent, "사거리", $"{gun.range:F0}m", Root(gun.range, far)); Spec(parent, "장탄 수", $"{gun.magazine}", Root(gun.magazine, clip));
        }
        private static float Hit(WeaponData w) => w.damage * Mathf.Max(1, w.pellets);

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

        /// <summary>입은 장비는 몸 둘레의 칸에, 그 밑에 빠른 칸과 예비 탄.</summary>
        private void Gear()
        {
            ScrollView list = Ui.List(right); Ui.Text(list, "입은 장비", "items-head"); VisualElement doll = Ui.Box(list, "doll"), near = Ui.Box(doll, "doll-side"); Ui.Box(Ui.Box(doll, "doll-mid"), "doll-body"); VisualElement away = Ui.Box(doll, "doll-side");
            for (int i = 1; i < SlotNames.Length; i++) { var slot = (WearSlot)i; Stack w = bag.Worn(slot); VisualElement to = i % 2 == 1 ? near : away; if (w == null) Hole(to, SlotNames[i]); else Cell(to, w.item, "", $"{SlotNames[i]} · {w.item.displayName} · 벗기", false, () => bag.TakeOff(slot)); }
            Ui.Text(list, "빠른 칸", "items-head"); VisualElement quick = Ui.Box(list, "grid");
            for (int i = 0; i < bag.Quick.Length; i++) { ItemData q = bag.Quick[i]; int at = i; if (q == null) Hole(quick, bag.QuickKey(i)); else { Button b = Cell(quick, q, bag.Store.Count(q) > 1 ? bag.Store.Count(q).ToString() : "", $"{q.displayName} · 비우기", false, () => bag.SetQuick(at, null)); Ui.Text(b, bag.QuickKey(i), "cell-key").pickingMode = PickingMode.Ignore; } }
            if (arsenal == null || ItemBook.Data == null) return; Ui.Text(list, "예비 탄", "items-head"); VisualElement rounds = Ui.Box(list, "grid");
            foreach (ItemData d in ItemBook.Data.items) { if (d.use != ItemUse.Load || d.kind != ItemKind.Ammo || d.rounds > 30) continue; ItemData one = d; Button b = Cell(rounds, d, arsenal.Ammo(d.ammo).ToString(), $"{d.displayName} · 덜어내기", false, () => { if (!bag.Unload(one)) Toast("덜어낼 수 없다"); dirty = true; }); b.EnableInClassList("empty", arsenal.Ammo(d.ammo) == 0); }
        }

        // ---------- 제작기 ----------
        /// <summary>따라가는 목표가 만들라고 한 물건.</summary>
        private static Recipe Needed()
        {
            var goals = RPG.Story.Objectives.I; if (goals == null) return null; for (int i = goals.All.Count - 1; i >= 0; i--) { string id = goals.All[i].step.make; if (!string.IsNullOrEmpty(id)) return RecipeTable.All.Find(r => r.item.id == id); } return null;
        }
        private void Converter()
        {
            MassConverter c = converter; VisualElement top = Ui.Box(right, "items-top"); Ui.Text(top, "거점 에너지", "items-head"); Ui.Text(top, $"{c.Energy:F0} / {c.capacity:F0}", "items-load num"); Ui.Fill(Ui.Bar(right, "thin bar-energy"), c.Energy / c.capacity); Ui.Text(right, "시술 캡슐과 함께 쓴다", "items-note small");
            VisualElement feed = Ui.Box(right, "items-actions"); bool any = false; foreach (Stack s in bag.Store.stacks) { if (RecipeTable.Fuel(s.item) <= 0f) continue; any = true; ItemData ore = s.item; Ui.Button(feed, $"{ore.displayName} 넣기", () => Pour(ore, 1)); Ui.Button(feed, "모두", () => Pour(ore, int.MaxValue), "small"); break; } if (!any) Ui.Text(feed, "넣을 광석이 없다", "items-note");
            Recipe need = Needed(); if (need != null) { Ui.Text(right, "지금 필요한 것", "items-head"); Row(right, need.item, need.count, $"{need.energy:0.#}", !breaking && shown == need.item, () => { shown = need.item; breaking = false; picked = null; dirty = true; }); }
            Ui.Text(right, "만들 수 있는 물건", "items-head"); int mask = 0; foreach (Recipe x in RecipeTable.All) if (x.item.Carried) mask |= 1 << (int)x.item.kind; Kinds(right, mask, 2); VisualElement grid = Ui.Box(Ui.List(right), "grid");
            for (int k = 0; k < KindNames.Length; k++)
                foreach (Recipe x in RecipeTable.All)
                {
                    if ((int)x.item.kind != k || !x.item.Carried || kinds[2] >= 0 && kinds[2] != k) continue; ItemData one = x.item; Button b = Cell(grid, x.item, $"{x.energy:0.#}", x.count > 1 ? $"{x.item.displayName} ×{x.count}" : x.item.displayName, !breaking && shown == x.item, () => { shown = one; breaking = false; picked = null; dirty = true; });
                    b.EnableInClassList("empty", c.Why(x, bag.Store) != null); // 지금 만들 수 없는 것은 흐리게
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
            About(pick.item, null); Ui.Text(middle, $"에너지 {pick.energy:0.#} · {pick.seconds:0.#}초" + (pick.count > 1 ? $" · {pick.count}개" : ""), "items-note"); if (pick.materials.Length > 0) { VisualElement needs = Ui.Box(middle, "grid"); foreach (ItemAmount m in pick.materials) { int have = bag.Store.Count(m.item); Button b = Cell(needs, m.item, $"{have}/{m.count}", m.item.displayName, false, null); b.focusable = false; b.EnableInClassList("lack", have < m.count); } }
            string why = c.Why(pick, bag.Store); if (why != null) Ui.Text(middle, why, "items-note"); Button make = Ui.Button(Ui.Box(middle, "items-actions"), "만들기", () => { string no = c.Why(pick, bag.Store); if (no != null) Toast(no); else c.Make(pick, bag.Store); dirty = true; }, "do"); make.SetEnabled(why == null);
        }
        private void Pour(ItemData ore, int n) { if (converter.Feed(bag.Store, ore, n) == 0) Toast("에너지를 더 담을 수 없다"); dirty = true; }
    }
}
