using System;
using RPG.Player;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Weapons
{
    /// <summary>
    /// 플레이어가 가진 무기, 탄약, 수류탄과 조작. 플레이어 오브젝트에 붙인다.
    /// 왼쪽 클릭 발사, 오른쪽 클릭 조준, R 장전, 1~6 칸 바꾸기(같은 칸은 다시 눌러 다음), 휠 앞뒤 무기, G 수류탄 던지기, T 수류탄 종류.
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
        public int GrenadeIndex { get; private set; }
        public GrenadeData Grenade => grenades.Length > 0 ? grenades[GrenadeIndex] : null;
        public int GrenadeCount => grenades.Length > 0 ? carried[GrenadeIndex] : 0;
        public int GrenadeKinds => grenades.Length;
        public WeaponData DataAt(int i) => weapons[i];
        public ViewModel View { get; private set; }
        /// <summary>던진 것이 부딪히지 않게 할 플레이어 몸.</summary>
        public Collider Body { get; private set; }
        public bool Switching => wanted != index || equip < 1f;

        private const float SwitchSeconds = 0.32f, ThrowSeconds = 0.45f;
        private Gun[] guns;
        private int[] ammo, carried;
        private int index = -1, wanted = -1;
        private float equip = 1f, throwAt = 10f;
        private bool thrown = true, wasLocked, scriptWasFiring;
        private CharacterController controller;
        private FirstPersonController look;
        private InputAction fire, aim, reload, cycle, next, toss, kind;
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
            if (guns.Length > 0) { wanted = 0; Swap(); }
        }

        private void CreateActions()
        {
            fire = Button("Fire", "<Mouse>/leftButton", "<Gamepad>/rightTrigger"); aim = Button("Aim", "<Mouse>/rightButton", "<Gamepad>/leftTrigger"); reload = Button("Reload", "<Keyboard>/r", "<Gamepad>/dpad/down"); next = Button("Next", "<Gamepad>/buttonNorth", null);
            toss = Button("Grenade", "<Keyboard>/g", "<Gamepad>/rightShoulder"); kind = Button("GrenadeKind", "<Keyboard>/t", "<Gamepad>/dpad/up"); cycle = new InputAction("Cycle", InputActionType.Value, "<Mouse>/scroll/y");
            for (int i = 0; i < slots.Length; i++) slots[i] = Button($"Slot{i + 1}", $"<Keyboard>/{i + 1}", null);
        }

        private static InputAction Button(string label, string key, string pad) { var a = new InputAction(label, InputActionType.Button, key); if (pad != null) a.AddBinding(pad); return a; }
        private void Each(Action<InputAction> act) { act(fire); act(aim); act(reload); act(next); act(toss); act(kind); act(cycle); foreach (var s in slots) act(s); }
        private void OnEnable() => Each(a => a.Enable());
        private void OnDisable() { Each(a => a.Disable()); if (look != null) look.LookScale = 1f; }
        private void OnDestroy() => Each(a => a.Dispose());

        // ---------- 탄약 ----------
        public int Ammo(AmmoType type) => ammo[(int)type];
        public int Take(AmmoType type, int n) { n = Mathf.Min(n, ammo[(int)type]); ammo[(int)type] -= n; return n; }
        public void AddAmmo(AmmoType type, int n) => ammo[(int)type] += n;
        public void Refill() { for (int i = 0; i < ammo.Length; i++) ammo[i] = i < reserve.Length ? reserve[i] : 0; for (int i = 0; i < carried.Length; i++) carried[i] = grenades[i].carry; }

        // ---------- 무기 바꾸기 ----------
        public void Equip(int i) { if (i >= 0 && i < guns.Length) wanted = i; }
        public void Equip(WeaponData data) => Equip(Array.IndexOf(weapons, data));
        private void Cycle(int step) { if (guns.Length > 0) wanted = (wanted + step + guns.Length) % guns.Length; }

        private void PickSlot(int slot)
        {
            for (int k = 1; k <= guns.Length; k++) { int i = ((weapons[wanted].slot == slot ? wanted : -1) + k + guns.Length) % guns.Length; if (weapons[i].slot == slot) { wanted = i; return; } }
        }

        private void Swap()
        {
            if (index >= 0) { guns[index].Holster(); guns[index].gameObject.SetActive(false); }
            index = wanted; guns[index].gameObject.SetActive(true); View.SetGun(guns[index]); equip = 0f; WeaponSounds.Play(SoundCue.Equip, transform.position, 0.1f, weapons[index]);
        }

        // ---------- 수류탄 ----------
        public void SelectGrenade(int i) { if (grenades.Length > 0) GrenadeIndex = (i + grenades.Length) % grenades.Length; }
        public bool Throw()
        {
            if (throwAt < ThrowSeconds || GrenadeCount <= 0) return false; throwAt = 0f; thrown = false; return true;
        }

        private void Release()
        {
            thrown = true; carried[GrenadeIndex]--; GrenadeData g = Grenade; Transform eye = View.Eye; Vector3 hand = eye.position + eye.forward * 0.45f - eye.right * 0.18f - eye.up * 0.05f;
            if (Physics.Linecast(eye.position, hand, ~0, QueryTriggerInteraction.Ignore)) hand = eye.position;
            Vector3 v = eye.forward * g.speed + Vector3.up * (g.speed * 0.12f) + (controller != null ? controller.velocity * 0.6f : Vector3.zero); WeaponSounds.Play(SoundCue.Throw, hand, 0.1f, g);
            RPG.Weapons.Grenade.Launch(g, hand, eye.rotation, v, gameObject, Body);
        }

        public void Kick(WeaponData data) => View.Kick(data);
        public void Reload() { if (Current != null) Current.StartReload(); }

        private void LateUpdate()
        {
            float dt = Time.deltaTime; bool locked = Cursor.lockState == CursorLockMode.Locked, live = !Scripted && locked && wasLocked; wasLocked = locked; // 커서를 다시 잠그는 클릭으로는 쏘지 않는다
            bool held = Scripted ? ScriptFire : live && fire.IsPressed(), pressed = Scripted ? ScriptFire && !scriptWasFiring : live && fire.WasPressedThisFrame(), aiming = Scripted ? ScriptAim : live && aim.IsPressed(); scriptWasFiring = Scripted && ScriptFire;
            if (live)
            {
                float wheel = cycle.ReadValue<float>(); if (wheel != 0f) Cycle(wheel > 0f ? -1 : 1); if (next.WasPressedThisFrame()) Cycle(1);
                for (int i = 0; i < slots.Length; i++) if (slots[i].WasPressedThisFrame()) PickSlot(i + 1);
                if (reload.WasPressedThisFrame()) Reload(); if (kind.WasPressedThisFrame()) SelectGrenade(GrenadeIndex + 1); if (toss.WasPressedThisFrame()) Throw();
            }
            // 내리고(0) 바꿔 들고(1) 올린다
            if (wanted != index) { equip = Mathf.MoveTowards(equip, 0f, dt / (SwitchSeconds * 0.5f)); if (equip <= 0f) Swap(); } else equip = Mathf.MoveTowards(equip, 1f, dt / SwitchSeconds);
            throwAt += dt; if (!thrown && throwAt > ThrowSeconds * 0.4f) Release();
            float tossPose = throwAt < ThrowSeconds ? Mathf.Sin(throwAt / ThrowSeconds * Mathf.PI) : 0f; bool ready = equip >= 0.95f && tossPose <= 0f && wanted == index;

            View.Look(dt); Gun gun = Current;
            if (gun != null) { bool canAim = aiming && ready && !gun.Reloading; View.Aim(canAim, gun.data, dt); gun.Tick(held && ready, pressed && ready, View.Eye, View.Aiming, dt); }
            View.Pose(dt, equip, tossPose, controller != null ? controller.velocity : Vector3.zero, controller == null || controller.isGrounded);
            if (look != null) look.LookScale = gun != null && View.Aiming > 0.5f ? 1f / gun.data.zoom : 1f; // 확대한 만큼 시점을 느리게
        }
    }
}
