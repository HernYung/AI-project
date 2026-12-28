using System;
using RPG.Core;
using RPG.Player;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Weapons
{
    /// <summary>
    /// 플레이어가 가진 무기, 탄약, 수류탄과 조작. 플레이어 오브젝트에 붙인다.
    /// 왼쪽 클릭 발사, 오른쪽 클릭 조준, R 장전, 1~6 칸 바꾸기(같은 칸은 다시 눌러 다음), 휠 앞뒤 무기, G 수류탄 던지기, T 수류탄 종류, V 개머리판 치기, B 살펴보기, H 맨손(왼쪽 클릭 주먹, 오른쪽 클릭 막기).
    /// 게임패드: RT 발사, LT 조준, 십자 아래 장전, Y 다음 무기, RB 던지기, 십자 위 수류탄 종류.
    /// 시점 조작(FirstPersonController.Update)이 끝난 LateUpdate에서 반동 → 발사 → 무기 자세 순으로 움직인다.
    /// </summary>
    [RequireComponent(typeof(ViewModel))]
    public class WeaponArsenal : MonoBehaviour
    {
        [SerializeField] private WeaponData[] weapons = Array.Empty<WeaponData>();
        [SerializeField] private GrenadeData[] grenades = Array.Empty<GrenadeData>();
        [Tooltip("탄약 종류마다 처음 가진 수(AmmoType 순서)")]
        [SerializeField] private int[] reserve = { 180, 300, 60, 40, 24, 10, 300, 40 };

        /// <summary>검사나 연출이 입력 대신 조작한다.</summary>
        public bool Scripted { get; set; }
        public bool ScriptFire { get; set; }
        public bool ScriptAim { get; set; }

        public Gun Current => index >= 0 ? guns[index] : null;
        public int Index => index;
        public int WeaponCount => weapons.Length;
        public WeaponData WeaponAt(int i) => weapons[i];
        public int GrenadeIndex { get; private set; }
        public GrenadeData Grenade => grenades.Length > 0 ? grenades[GrenadeIndex] : null;
        public int GrenadeCount => grenades.Length > 0 ? carried[GrenadeIndex] : 0;
        public int GrenadeKinds => grenades.Length;
        public WeaponData DataAt(int i) => weapons[i];
        public ViewModel View { get; private set; }
        /// <summary>던진 것이 부딪히지 않게 할 플레이어 몸.</summary>
        public Collider Body { get; private set; }
        public bool Switching => wanted != index || equip < 1f;
        /// <summary>맨손이거나 도구를 들고 있다.</summary>
        public bool HandsOnly => index < 0;

        private const float StowSeconds = 0.24f, StrikeReach = 1.9f, StrikeRadius = 0.22f;
        private static readonly RaycastHit[] strikes = new RaycastHit[16];
        private Gun[] guns;
        private int[] ammo, carried;
        private int index = -1, wanted = -1;
        private float equip = 1f;
        private bool wasLocked, scriptWasFiring, leftPunch;
        private GameObject item;
        private CharacterController controller;
        private FirstPersonController look;
        private InputAction fire, aim, reload, cycle, next, toss, kind, bash, inspect, bare;
        private readonly InputAction[] slots = new InputAction[6];


        /// <summary>장면을 만드는 도구가 채운다.</summary>
        public void Configure(WeaponData[] w, GrenadeData[] g) { weapons = w; grenades = g; }

        private void Awake()
        {
            View = GetComponent<ViewModel>(); View.Prepare(); controller = GetComponent<CharacterController>(); Body = controller; look = GetComponent<FirstPersonController>();
            guns = new Gun[weapons.Length];
            for (int i = 0; i < guns.Length; i++)
            {
                GameObject go = Instantiate(weapons[i].prefab, View.Mount, false); go.name = weapons[i].id; foreach (Renderer r in go.GetComponentsInChildren<Renderer>(true)) r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                guns[i] = go.GetComponent<Gun>(); guns[i].data = weapons[i]; guns[i].Setup(this); go.SetActive(false);
            }
            ammo = new int[Enum.GetValues(typeof(AmmoType)).Length]; carried = new int[grenades.Length]; Refill(); CreateActions();
            View.Beat += OnBeat; if (guns.Length > 0) { wanted = 0; Swap(); } else View.SetBare();
        }

        private void CreateActions()
        {
            fire = GameInput.Make("Fire"); aim = GameInput.Make("Aim"); reload = GameInput.Make("Reload"); next = GameInput.Make("Next"); toss = GameInput.Make("Grenade"); kind = GameInput.Make("GrenadeKind"); bash = GameInput.Make("Bash"); inspect = GameInput.Make("Inspect"); bare = GameInput.Make("Bare"); cycle = new InputAction("Cycle", InputActionType.Value, "<Mouse>/scroll/y");
            for (int i = 0; i < slots.Length; i++) slots[i] = GameInput.Make($"Slot{i + 1}");
        }

        private void Each(Action<InputAction> act) { act(fire); act(aim); act(reload); act(next); act(toss); act(kind); act(cycle); act(bash); act(inspect); act(bare); foreach (var s in slots) act(s); }
        private void OnEnable() => Each(a => a.Enable());
        private void OnDisable() { Each(a => a.Disable()); if (look != null) look.LookScale = 1f; }
        private void OnDestroy() => Each(a => a.Dispose());

        // ---------- 탄약 ----------
        public int Ammo(AmmoType type) => ammo[(int)type];
        public int Take(AmmoType type, int n) { n = Mathf.Min(n, ammo[(int)type]); ammo[(int)type] -= n; return n; }
        public void AddAmmo(AmmoType type, int n) => ammo[(int)type] += n;
        public void Refill() { for (int i = 0; i < ammo.Length; i++) ammo[i] = i < reserve.Length ? reserve[i] : 0; for (int i = 0; i < carried.Length; i++) carried[i] = grenades[i].carry; }

        /// <summary>저장한 값을 되돌린다: 가진 탄, 수류탄 수, 무기에 든 탄.</summary>
        public void SetAmmo(AmmoType type, int n) => ammo[(int)type] = Mathf.Max(0, n);
        public void SetGrenades(int kind, int n) => carried[kind] = Mathf.Max(0, n);
        /// <summary>수류탄이 손을 떠났다. 소지품이 하나 줄인다.</summary>
        public event Action<GrenadeData> Threw;
        public int GrenadesOf(int kind) => carried[kind];
        public GrenadeData GrenadeAt(int kind) => grenades[kind];
        public void SetRounds(int weapon, int n) => guns[weapon].SetRounds(n);
        public int RoundsOf(int weapon) => guns[weapon].Rounds;

        // ---------- 무기 바꾸기 ----------
        public void Equip(int i) { if (i >= 0 && i < guns.Length) wanted = i; }
        public void Equip(WeaponData data) => Equip(Array.IndexOf(weapons, data));
        /// <summary>무기를 넣고 맨손이 된다.</summary>
        public void EquipBare() { ownItem = null; wanted = -1; if (index < 0) Swap(); }
        /// <summary>무기를 넣고 도구나 근접 무기를 든다. held = 장면에 만들어 둔 물체(Handholds가 붙은 것). 다른 무기를 들면 꺼지기만 하고 지워지지 않는다.</summary>
        public void EquipItem(GameObject held) { ownItem = held; wanted = -1; if (index < 0) Swap(); }
        private GameObject ownItem;
        /// <summary>도구를 집어 손에 다 들 때까지. 이때 무기를 고르면 꺼 둔 도구가 켜지지 않은 채 사라지므로 고르는 단추를 받지 않는다.</summary>
        private bool Taking => wanted < 0 && ownItem != null && (item != ownItem || equip < 1f);
        private int lastGun, throwing;
        /// <summary>지닌 총만 고르게 거른다. null이면 모두 된다. 소지품을 쓰는 장면에서 Inventory.Owns를 넣는다.</summary>
        public Func<WeaponData, bool> Allowed { get => allowed; set { allowed = value; if (index >= 0 && !Can(index)) { ownItem = null; wanted = -1; Swap(); } } } // 못 쓰는 총을 들고 시작했으면 보이기 전에 치운다
        private Func<WeaponData, bool> allowed;
        /// <summary>운전과 연출 동안 손과 무기를 감추고 조작도 받지 않는다.</summary>
        public void Show(bool on)
        {
            enabled = on; if (!on) { View.Mount.gameObject.SetActive(false); if (View.Arms != null) View.Arms.gameObject.SetActive(false); } /* 켤 때는 View.Pose가 자세를 잡고 켠다. 먼저 켜면 한 프레임 눈앞에 뜬다 */ if (TryGetComponent(out WeaponHud hud)) hud.enabled = on;
        }
        private bool Can(int i) => Allowed == null || Allowed(weapons[i]);
        private void Cycle(int step)
        {
            int n = guns.Length, from = wanted < 0 ? (step > 0 ? -1 : 0) : wanted; for (int k = 1; k <= n; k++) { int i = ((from + step * k) % n + n) % n; if (Can(i)) { wanted = i; return; } }
        }

        private void PickInput()
        {
            float wheel = cycle.ReadValue<float>(); if (wheel != 0f) Cycle(wheel > 0f ? -1 : 1); if (next.WasPressedThisFrame()) Cycle(1); for (int i = 0; i < slots.Length; i++) if (slots[i].WasPressedThisFrame()) PickSlot(i + 1);
            if (bare.WasPressedThisFrame()) { if (wanted >= 0) { lastGun = wanted; EquipBare(); } else if (guns.Length > 0 && Can(lastGun)) Equip(lastGun); }
        }

        private void PickSlot(int slot)
        {
            for (int k = 1; k <= guns.Length; k++) { int i = ((wanted >= 0 && weapons[wanted].slot == slot ? wanted : -1) + k + guns.Length) % guns.Length; if (weapons[i].slot == slot && Can(i)) { wanted = i; return; } }
        }

        private void Swap()
        {
            if (index >= 0) { guns[index].Holster(); guns[index].gameObject.SetActive(false); } if (item != null) item.SetActive(false); item = null;
            index = wanted; equip = 0f; if (index >= 0) { guns[index].gameObject.SetActive(true); View.SetGun(guns[index]); WeaponSounds.Play(SoundCue.Equip, transform.position, 0.1f, weapons[index]); return; }
            item = ownItem; if (item != null) { item.SetActive(true); View.SetItem(item); } else View.SetBare();
        }

        // ---------- 수류탄 ----------
        public void SelectGrenade(int i) { if (grenades.Length > 0) { GrenadeIndex = (i + grenades.Length) % grenades.Length; if (View != null) View.SetGrenade(Grenade.id); } }
        /// <summary>핀을 뽑고 던지기 시작한다. 실제로 손을 떠나는 것은 동작의 "Release" 박자다.</summary>
        public bool Throw()
        {
            if (Throwing || GrenadeCount <= 0 || equip < 1f || wanted != index) return false; throwing = GrenadeIndex; View.SetGrenade(Grenade.id); if (Current != null) Current.Holster(); return View.Act(Grenade.fuse == Fuse.Mine ? "Lay" : Grenade.fuse == Fuse.Stick ? "ThrowArm" : "Throw");
        }
        private bool Throwing => View.Acting != null && (View.Acting.StartsWith("Throw") || View.Acting == "Lay");

        private void Release()
        {
            if (carried[throwing] <= 0) return; carried[throwing]--; GrenadeData g = grenades[throwing]; Transform eye = View.Eye; Vector3 hand = eye.position + eye.forward * 0.45f - eye.right * 0.18f - eye.up * 0.05f;
            if (Area.Ray(eye.position, hand - eye.position, out _, Vector3.Distance(eye.position, hand), gameObject)) hand = eye.position;
            Vector3 v = eye.forward * g.speed + Vector3.up * (g.speed * 0.12f) + (controller != null ? controller.velocity * 0.6f : Vector3.zero); WeaponSounds.Play(SoundCue.Throw, hand, 0.1f, g);
            RPG.Weapons.Grenade.Launch(g, hand, eye.rotation, v, gameObject, Body); Threw?.Invoke(g);
        }

        // ---------- 때리기 ----------
        private void OnBeat(string beat)
        {
            if (beat == "Release") Release(); else if (beat == "Hit") Strike((index >= 0 ? 45f : 28f) * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.MeleeDamage]); else if (Current != null) Current.OnBeat(beat);
        }

        /// <summary>눈앞의 하나를 때린다(개머리판, 주먹). 제 몸은 건너뛴다. 근접 무기는 자기 스크립트가 피해를 정한다.</summary>
        private void Strike(float damage)
        {
            if (item != null) return; Transform eye = View.Eye; int n = Physics.SphereCastNonAlloc(eye.position, StrikeRadius, eye.forward, strikes, StrikeReach, ~0, QueryTriggerInteraction.Ignore), best = -1;
            for (int i = 0; i < n; i++) if (!Area.Owns(gameObject, strikes[i].collider) && (best < 0 || strikes[i].distance < strikes[best].distance)) best = i; if (best < 0) return;
            RaycastHit hit = strikes[best]; Vector3 at = hit.distance > 0f ? hit.point : eye.position + eye.forward * 0.4f; IDamageable target = hit.collider.GetComponentInParent<IDamageable>(); target?.TakeDamage(new DamageInfo { amount = damage, type = DamageType.Pierce, point = at, direction = eye.forward, source = gameObject });
            if (hit.rigidbody != null && !hit.rigidbody.isKinematic) hit.rigidbody.AddForceAtPosition(eye.forward * damage * 0.12f, at, ForceMode.Impulse); if (WeaponFx.I != null) WeaponFx.I.Impact(at, hit.distance > 0f ? hit.normal : -eye.forward, damage); RPG.Audio.Impacts.Hit(at, RPG.Effects.Surfaces.Of(hit.collider), damage); View.Jolt(new Vector3(0, 0, -0.5f), new Vector3(-30f, 0, 0));
        }

        /// <summary>개머리판(맨손이면 주먹)으로 친다.</summary>
        public bool Bash() { if (Busy) return false; if (Current != null) { Current.Holster(); return View.Act("Bash"); } if (item != null) return View.Act("Primary"); leftPunch = !leftPunch; return View.Act(leftPunch ? "PunchL" : "PunchR"); }
        /// <summary>든 물건을 돌려 본다.</summary>
        public bool Inspect() => !Busy && (Current == null || !Current.Reloading) && View.Act("Inspect");
        private bool Busy => equip < 1f || wanted != index || View.Acting != null && View.Acting != "Inspect";

        private const float ShovePerKick = 34f;
        /// <summary>반동. 우주복이 없으면 총이 무거운 만큼 몸도 뒤로 밀린다. 앉으면 덜 밀린다.</summary>
        public void Kick(WeaponData data)
        {
            View.Kick(data); float burden = RPG.FirstPerson.BodySuit.Burden(data); if (burden <= 0f || look == null) return;
            Vector3 back = Vector3.ProjectOnPlane(-View.Eye.forward, Vector3.up); look.Shove(back.normalized * (data.kickBack * burden * ShovePerKick * (look.Crouching ? 0.45f : 1f)));
        }
        public void Reload() { if (Current != null && !Throwing) { if (View.ActingKind == "Inspect") View.StopAct(); if (View.Acting == null) Current.StartReload(); } }

        private void LateUpdate()
        {
            float dt = Time.deltaTime; bool locked = Cursor.lockState == CursorLockMode.Locked && PlayerState.CanAct, live = !Scripted && locked && wasLocked; wasLocked = locked; // 커서를 다시 잠그는 클릭으로는 쏘지 않는다
            bool held = Scripted ? ScriptFire : live && fire.IsPressed(), pressed = Scripted ? ScriptFire && !scriptWasFiring : live && fire.WasPressedThisFrame(), aiming = Scripted ? ScriptAim : live && aim.IsPressed(); scriptWasFiring = Scripted && ScriptFire;
            if (live)
            {
                if (!Taking) PickInput();
                if (reload.WasPressedThisFrame()) Reload(); if (kind.WasPressedThisFrame()) SelectGrenade(GrenadeIndex + 1); if (toss.WasPressedThisFrame()) Throw(); if (bash.WasPressedThisFrame()) Bash(); if (inspect.WasPressedThisFrame()) Inspect();
            }
            if (wanted >= 0 && !Can(wanted)) EquipBare(); // 내려놓거나 상자에 넣은 총
            // 내리고(0) 바꿔 들고(1) 올린다
            bool stowing = wanted != index; if (stowing) { equip = Mathf.MoveTowards(equip, 0f, dt / StowSeconds); if (equip <= 0f) { Swap(); stowing = false; } } else equip = Mathf.MoveTowards(equip, 1f, dt / HandClips.Draw(View.Style, false).length);
            bool ready = equip >= 0.95f && !stowing; if (ready && View.ActingKind == "Inspect" && (held || aiming)) View.StopAct(); ready &= View.Acting == null;

            View.Look(dt); Gun gun = Current;
            if (gun != null) { bool canAim = aiming && ready && !gun.Reloading; View.Aim(canAim, gun.data, dt); gun.Tick(held && ready, pressed && ready, View.Eye, View.Aiming, dt); }
            else if (item == null || RPG.Machines.HeldTool.InHand != null && RPG.Machines.HeldTool.InHand.kind == RPG.Machines.HeldTool.Kind.Melee) { if (pressed && item == null) Bash(); if (aiming && View.Acting == null && equip >= 1f) View.Act("Block"); else if (!aiming && View.ActingKind == "Block") View.StopAct(); }
            View.Pose(dt, equip, stowing, controller != null ? controller.velocity : Vector3.zero, look == null || look.IsGrounded);
            if (look != null) look.LookScale = gun != null && View.Aiming > 0.5f ? 1f / gun.data.zoom : 1f; // 확대한 만큼 시점을 느리게
        }
    }
}
