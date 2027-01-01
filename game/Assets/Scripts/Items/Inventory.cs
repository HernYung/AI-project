using System;
using System.Collections.Generic;
using RPG.Creatures;
using RPG.Interaction;
using RPG.Machines;
using RPG.Player;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Items
{
    /// <summary>
    /// 플레이어의 소지품: 무게 제한, 빠른 칸, 입은 장비, 부착물. 플레이어 오브젝트에 붙인다.
    /// 무기는 WeaponArsenal, 도구는 HeldTool이 그대로 맡고 여기서는 꺼내고 넣기만 한다. 탄약은 줍는 즉시 WeaponArsenal의 예비 탄이 된다.
    /// </summary>
    public class Inventory : MonoBehaviour
    {
        public static Inventory I { get; private set; }

        [Tooltip("맨몸으로 들 수 있는 무게(kg)")] [SerializeField] private float carry = 40f;
        [Tooltip("빠른 칸 단추. 1~6은 WeaponArsenal이 쓰고 있어 7부터 쓴다")] [SerializeField] private string[] quickKeys = { "7", "8", "9", "0" };
        [Tooltip("주운 총만 들 수 있다. 끄면 WeaponArsenal의 총이 모두 나온다(사격장)")] [SerializeField] private bool ownedOnly;
        [SerializeField] private ItemAmount[] startsWith = Array.Empty<ItemAmount>();

        public ItemStore Store { get; } = new ItemStore();
        public ItemData[] Quick { get; private set; }
        public string QuickKey(int i) => quickKeys[i];
        /// <summary>지금 손에 든 도구의 칸. 없으면 null.</summary>
        public Stack InHand => tool != null ? toolStack : null;
        public float Limit => Store.limit;
        public float Load => Store.Weight + Store.extra;

        /// <summary>주웠다, 내려놓았다, 썼다.</summary>
        public static event Action<ItemData, int> Taken, Dropped;
        /// <summary>상자에서 꺼냈다. 넣었다 꺼내기를 되풀이할 수 있어 Taken과 나눈다.</summary>
        public static event Action<ItemData, int> Fetched;
        public static event Action<ItemData> Used;
        /// <summary>숨쉬기·설치 규칙이 생기면 여기에 넣는다. true를 돌려주면 하나 줄어든다.</summary>
        public static Func<ItemData, bool> Consume { get; set; }
        /// <summary>지금 쓰면 안 되는 까닭을 돌려준다(헬멧을 쓰고 먹기). null이면 써도 된다.</summary>
        public static Func<ItemData, string> Stops { get; set; }
        /// <summary>손에 들고 쓰는 동작이 맡는다(ItemHands). true면 동작이 끝날 때 Use를 부른다.</summary>
        public static Func<Stack, bool> Perform { get; set; }
        /// <summary>플레이어가 쓰라고 했다: 동작이 있으면 동작으로, 없으면 바로.</summary>
        public bool Ask(Stack s) => Perform != null && Perform(s) || Use(s);
        /// <summary>입은 것이나 빠른 칸이 바뀌었다.</summary>
        public event Action GearChanged;
        /// <summary>화면에 짧게 띄울 말.</summary>
        public static event Action<string> Said;

        private readonly Stack[] worn = new Stack[Enum.GetValues(typeof(WearSlot)).Length];
        private InputAction[] keys = Array.Empty<InputAction>();
        private WeaponArsenal arsenal;
        private Interactor hands;
        private Transform eye;
        private CharacterController body;
        private HeldTool tool;
        private Stack toolStack;
        private Gun fitted;
        private bool refit;
        private ItemData draw;
        private float carried = 1f;
        private void Stronger() { if (carried != RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Carry]) Weigh(); }
        /// <summary>손이 비었으면 방금 얻은 총이나 채광 도구를 든다. 창을 닫은 뒤에 든다.</summary>
        private void Draw(ItemData item)
        {
            if (bombs.Length == 0 || item.use != ItemUse.Equip && !(item.use == ItemUse.Hold && item.kind == ItemKind.Tool)) return; if (item.use == ItemUse.Hold && Array.IndexOf(Quick, item) < 0) { int free = Array.IndexOf(Quick, null); if (free >= 0) SetQuick(free, item); } // 도구는 빈 빠른 칸에 저절로 걸린다
            if (draw == null || draw.use == ItemUse.Hold) draw = item;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; Taken = Dropped = Fetched = null; Used = null; Consume = null; Perform = null; Stops = null; Said = null; }

        private void Awake()
        {
            if (GetComponent<PsiTank>() == null) gameObject.AddComponent<PsiTank>();
            I = this; arsenal = GetComponent<WeaponArsenal>(); hands = GetComponent<Interactor>(); body = GetComponent<CharacterController>(); Camera cam = GetComponentInChildren<Camera>(); eye = cam != null ? cam.transform : transform;
            Quick = new ItemData[quickKeys.Length]; keys = new InputAction[quickKeys.Length]; for (int i = 0; i < keys.Length; i++) keys[i] = i < 4 ? RPG.Core.GameInput.Make("Quick" + i) : new InputAction("Quick" + i, InputActionType.Button, "<Keyboard>/" + quickKeys[i]);
            Store.limit = carry; Store.Changed += OnStore; foreach (ItemAmount a in startsWith) if (a.item != null) Store.Add(a.item, a.count);
        }
        private void Start() { if (!ownedOnly) return; OwnedOnly(); if (arsenal != null) foreach (AmmoType t in Enum.GetValues(typeof(AmmoType))) arsenal.SetAmmo(t, 0); } // 예비 탄도 주워서 모은다
        private void OnEnable() { RPG.Growth.StatSheet.Player.Changed += Stronger; foreach (InputAction k in keys) k.Enable(); }
        private void OnDisable() { RPG.Growth.StatSheet.Player.Changed -= Stronger; foreach (InputAction k in keys) k.Disable(); }
        private void OnDestroy() { foreach (InputAction k in keys) k.Dispose(); if (I == this) I = null; }

        private ItemData[] bombs = Array.Empty<ItemData>(); // 수류탄 종류 번호 → 물건
        /// <summary>지닌 총만 들고, 수류탄 수를 소지품과 맞춘다. 총과 수류탄을 주워서 쓰는 장면에서 켠다(사격장은 켜지 않는다).</summary>
        public void OwnedOnly()
        {
            if (arsenal == null || ItemBook.Data == null || bombs.Length > 0) return; bombs = new ItemData[arsenal.GrenadeKinds];
            for (int i = 0; i < bombs.Length; i++) bombs[i] = ItemBook.Find("grenade_" + arsenal.GrenadeAt(i).id);
            arsenal.Allowed = Owns; arsenal.Threw += g => { ItemData d = ItemBook.Find("grenade_" + g.id); if (d != null) Store.Remove(d, 1); }; OnStore();
        }

        private void OnStore() { refit = true; for (int i = 0; i < bombs.Length; i++) if (bombs[i] != null) arsenal.SetGrenades(i, Store.Count(bombs[i])); if (tool != null && !Store.stacks.Contains(toolStack)) Stow(); }
        private static void Say(string text) => Said?.Invoke(text);

        // ---------- 줍기와 내려놓기 ----------
        private bool Loads(ItemData item) => item.use == ItemUse.Load && item.rounds > 0 && arsenal != null;
        public bool CanTake(Stack s) => Loads(s.item) || (s.Plain ? Store.Room(s.item, 1) > 0 : Store.Accepts(s));

        /// <summary>들 수 있는 만큼 담고 s의 남은 수를 줄인다. 담은 수를 돌려준다.</summary>
        public int Take(Stack s)
        {
            int n; ItemData item = s.item;
            if (Loads(item)) { n = s.count; arsenal.AddAmmo(item.ammo, item.rounds * n); }
            else if (s.Plain) n = Store.Add(item, s.count);
            else { var copy = new Stack(item, s.count) { mods = s.mods, used = s.used }; n = Store.Put(copy) ? s.count : 0; }
            s.count -= n; if (n > 0) { Draw(item); Taken?.Invoke(item, n); } if (s.count > 0) Say("무거워서 더 들 수 없다"); return n;
        }

        /// <summary>상자에서 꺼낸다.</summary>
        public int TakeFrom(ItemStore from, Stack s, int n)
        {
            if (!Loads(s.item)) { ItemData item = s.item; n = Store.Pull(from, s, n); if (n == 0) Say("무거워서 더 들 수 없다"); else { Draw(item); Fetched?.Invoke(item, n); } return n; }
            Stack cut = from.Split(s, Mathf.Min(n, s.count)); return cut != null ? Take(cut) : 0;
        }

        /// <summary>예비 탄에서 하나 몫을 덜어 물건으로 만든다(상자에 넣거나 버릴 때).</summary>
        public bool Unload(ItemData item)
        {
            if (!Loads(item) || arsenal.Ammo(item.ammo) < item.rounds || Store.Room(item, 1) < 1) return false; arsenal.Take(item.ammo, item.rounds); return Store.Add(item, 1) == 1;
        }

        public Pickup Drop(Stack s, int n)
        {
            Stack cut = Store.Split(s, Mathf.Min(n, s.count)); if (cut == null) return null; Vector3 dir = eye.forward, at = eye.position + dir * 0.2f - Vector3.up * 0.25f; float free = 0.8f; if (Area.Ray(eye.position, dir, out RaycastHit wall, 1.1f, gameObject)) free = Mathf.Max(0f, wall.distance - 0.3f);
            Pickup p = Pickup.Spawn(cut, at + dir * free, Quaternion.Euler(0f, transform.eulerAngles.y, 0f), dir * 1.6f + (body != null ? body.velocity * 0.5f : Vector3.zero)); if (p == null) { Store.Put(cut, true); return null; }
            if (body != null) Physics.IgnoreCollision(p.GetComponent<Collider>(), body); Dropped?.Invoke(cut.item, cut.count); return p;
        }

        // ---------- 쓰기 ----------
        public void SetQuick(int i, ItemData item)
        {
            for (int k = 0; k < Quick.Length; k++) if (k == i) Quick[k] = item; else if (Quick[k] == item) Quick[k] = null; GearChanged?.Invoke();
        }
        public bool UseQuick(int i)
        {
            ItemData item = Quick[i]; if (item == null) return false; Stack s = Store.Find(item); if (s == null) { Say(item.displayName + ": 남은 것이 없다"); return false; }
            if (tool != null && toolStack.item == item) { Stow(); return true; } return Ask(s);
        }

        /// <summary>물건을 쓴다. 쓰였으면 true.</summary>
        public bool Use(Stack s)
        {
            ItemData item = s.item; bool done = false; string stop = Stops?.Invoke(item); if (stop != null) { Say(stop); return false; }
            switch (item.use)
            {
                case ItemUse.Equip: done = Equip(item); break;
                case ItemUse.Hold: done = Hold(s); break;
                case ItemUse.Throw: done = Throw(item); if (done) Store.Remove(item, 1); break;
                case ItemUse.Load: if (Loads(item)) { arsenal.AddAmmo(item.ammo, item.rounds); Store.Remove(item, 1); done = true; } break;
                case ItemUse.Eat: case ItemUse.Drink: case ItemUse.Heal: PlayerHealth hp = PlayerHealth.I; if (hp == null || hp.Dead || hp.Health >= hp.maxHealth && !(item.use == ItemUse.Heal && hp.Wounded)) { Say(item.use == ItemUse.Heal ? "다친 곳이 없다" : "지금은 필요 없다"); return false; } hp.Heal(item.heal); if (item.use == ItemUse.Heal) hp.Treat(Mathf.Clamp01(item.heal / 45f)); Store.Remove(item, 1); done = true; break;
                case ItemUse.Wear: done = Wear(s); break;
                case ItemUse.Breathe: case ItemUse.Place: if (Consume != null && Consume(item)) { done = true; if (item.rounds > 1 && ++s.used < item.rounds) { Say($"{item.displayName}: {item.rounds - s.used}발 남음"); break; } s.used = 0; Store.Remove(item, 1); } break; // 여러 번 쓰는 것은 다 쓰면 하나가 준다
            }
            if (done) Used?.Invoke(item); else Say(item.displayName + ": 지금은 쓸 수 없다"); return done;
        }

        private bool Equip(ItemData item)
        {
            if (arsenal == null) return false; for (int i = 0; i < arsenal.WeaponCount; i++) if (arsenal.DataAt(i).id == item.weaponId) { Stow(); arsenal.Equip(i); return true; } return false;
        }

        private bool Hold(Stack s)
        {
            if (tool != null && toolStack == s) return true; GameObject prefab = s.item.HeldPrefab; if (prefab == null || hands == null) return false; Stow();
            HeldTool source = prefab.GetComponent<HeldTool>(); int full = source.charges; source.charges = Mathf.Max(full > 0 ? 1 : 0, full - s.used); // 쓰던 만큼 줄여서 꺼낸다
            tool = Instantiate(prefab, eye.position, eye.rotation).GetComponent<HeldTool>(); source.charges = full; toolFull = full; tool.name = s.item.id; toolStack = s; tool.Interact(hands); if (tool.Held) return true; Destroy(tool.gameObject); tool = null; toolStack = null; return false;
        }
        private int toolFull;
        /// <summary>들고 있는 도구의 쓴 횟수를 칸에 적는다. 저장하기 직전에 부른다.</summary>
        public void CountTool() { if (tool != null && toolFull > 0) toolStack.used = toolFull - tool.Left; }

        /// <summary>손에 든 도구를 넣는다.</summary>
        public void Stow()
        {
            if (tool == null) return; HeldTool t = tool; Stack s = toolStack; tool = null; toolStack = null; if (toolFull > 0) s.used = toolFull - t.Left;
            t.Drop(); t.gameObject.SetActive(false); Destroy(t.gameObject); if (toolFull > 0 && t.Left <= 0 && Store.stacks.Contains(s)) Store.Split(s, 1);
        }

        /// <summary>소지품에서 바로 던진다. 손동작은 WeaponArsenal의 G가 맡으므로 여기서는 물건만 나간다.</summary>
        private bool Throw(ItemData item)
        {
            if (arsenal == null) return false; int before = arsenal.GrenadeIndex; GrenadeData g = null; for (int i = 0; i < arsenal.GrenadeKinds && g == null; i++) { arsenal.SelectGrenade(i); if (arsenal.Grenade.id == item.weaponId) g = arsenal.Grenade; } arsenal.SelectGrenade(before); if (g == null) return false;
            Vector3 hand = eye.position + eye.forward * 0.45f - eye.right * 0.18f; if (Area.Ray(eye.position, hand - eye.position, out _, 0.5f, gameObject)) hand = eye.position;
            Grenade.Launch(g, hand, eye.rotation, eye.forward * g.speed + Vector3.up * (g.speed * 0.12f), gameObject, body); WeaponSounds.Play(SoundCue.Throw, hand, 0.1f, g); return true;
        }

        // ---------- 입기 ----------
        public Stack Worn(WearSlot slot) => worn[(int)slot];
        public bool Wear(Stack s)
        {
            WearSlot slot = s.item.wear; if (slot == WearSlot.None) return false; Stack on = Store.Split(s, 1); if (on == null) return false; Stack old = worn[(int)slot]; worn[(int)slot] = on; if (old != null) Store.Put(old, true); Weigh(); return true;
        }
        public bool TakeOff(WearSlot slot) { Stack old = worn[(int)slot]; if (old == null) return false; worn[(int)slot] = null; Store.Put(old, true); Weigh(); return true; }
        private void Weigh() { Store.extra = 0f; Store.limit = carry * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Carry]; carried = RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Carry]; foreach (Stack w in worn) if (w != null) { Store.extra += w.Weight; Store.limit += w.item.carryBonus; } Store.Touch(); GearChanged?.Invoke(); }

        // ---------- 부착물 ----------
        /// <summary>총 한 칸에 부착물을 끼운다. 같은 자리에 있던 것은 소지품으로 돌아온다.</summary>
        public bool Attach(Stack gun, ItemData mod)
        {
            WeaponMounts mounts = ItemBook.Data != null ? ItemBook.Data.Mounts(gun.item.weaponId) : null; ModMount at = mounts?.Find(mod); if (at == null || Store.Count(mod) < 1 || !Store.stacks.Contains(gun)) return false;
            for (int i = gun.mods.Count - 1; i >= 0; i--) if (mounts.Find(gun.mods[i])?.slot == at.slot) { ItemData old = gun.mods[i]; gun.mods.RemoveAt(i); Store.Put(new Stack(old, 1), true); } Store.Remove(mod, 1); gun.mods.Add(mod); Store.Touch(); return true;
        }
        public bool Detach(Stack gun, ItemData mod) { if (!gun.mods.Remove(mod)) return false; Store.Put(new Stack(mod, 1), true); return true; }

        private Stack GunStack(string weaponId) { List<Stack> all = Store.stacks; for (int i = 0; i < all.Count; i++) if (all[i].item.use == ItemUse.Equip && all[i].item.weaponId == weaponId) return all[i]; return null; }
        /// <summary>이 총을 지니고 있는가. WeaponArsenal이 고를 수 있는 총을 거를 때 쓴다.</summary>
        public bool Owns(WeaponData d) => GunStack(d.id) != null;

        private void LateUpdate()
        {
            if (draw != null && PlayerState.CanAct && !RPG.UI.UiFocus.Busy) { ItemData d = draw; draw = null; if (tool == null && arsenal != null && arsenal.isActiveAndEnabled && arsenal.Current == null) { Stack had = Store.Find(d); if (had != null) { if (d.use == ItemUse.Equip) Equip(d); else Hold(had); } } }
            if (Cursor.lockState == CursorLockMode.Locked && PlayerState.CanAct) for (int i = 0; i < keys.Length; i++) if (keys[i].WasPressedThisFrame()) UseQuick(i);
            if (tool != null && (!tool.Held || toolFull > 0 && tool.Left <= 0 && (tool.motion == null || !tool.motion.Busy(PartMotion.Action)))) Stow(); // Q로 내려놓거나 총을 들면 소지품으로 돌아온다. 다 쓴 도구는 버린다
            if (arsenal == null || !refit && arsenal.Current == fitted) return; refit = false; fitted = arsenal.Current; if (fitted == null) return;
            WeaponData normal = arsenal.DataAt(arsenal.Index); Stack s = GunStack(normal.id); Vector3 sight = fitted.model.sight.localPosition; GunMods.Apply(fitted, normal, s?.mods, ItemBook.Data != null ? ItemBook.Data.Mounts(normal.id) : null);
            if (sight != fitted.model.sight.localPosition) arsenal.View.SetGun(fitted); // 조준점이 옮겨졌다
        }
    }
}
