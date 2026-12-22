using RPG.Items;
using RPG.Player;
using RPG.Weapons;
using UnityEngine;

namespace RPG.FirstPerson
{
    /// <summary>몸, 투구, 손목 단말기, 쓰는 물건, 조종석을 플레이어에게 붙이는 한 곳. PlayerKit이 플레이어 오브젝트에 붙인다.</summary>
    public class PlayerView : MonoBehaviour
    {
        public const string BankPath = "View/ViewBank";
        /// <summary>투구 테두리가 눈앞 4cm부터라 이보다 멀면 잘린다. 깊이를 뒤집지 않는 기기는 먼 곳이 떨리므로 될 수 있는 대로 민다.</summary>
        public static float Near => SystemInfo.usesReversedZBuffer ? 0.03f : 0.04f;

        public ViewBank Bank { get; private set; }
        public Camera Cam { get; private set; }
        public Transform Eye { get; private set; }
        public WeaponArsenal Arsenal { get; private set; }
        public FirstPersonController Legs { get; private set; }
        public CharacterController Body { get; private set; }

        private void Start()
        {
            Cam = GetComponentInChildren<Camera>(); if (Cam == null) { enabled = false; return; } Eye = Cam.transform; Bank = Resources.Load<ViewBank>(BankPath);
            if (Bank == null) { Debug.LogWarning("[View] Resources/View/ViewBank가 없다. 메뉴 RPG/주인공 몸과 시점 만들기를 돌린다"); enabled = false; return; }
            Cam.nearClipPlane = Near; Arsenal = GetComponent<WeaponArsenal>(); Legs = GetComponent<FirstPersonController>(); Body = GetComponent<CharacterController>(); SuitAir.Minutes = Bank.airMinutes;
            Add<PlayerBody>().Setup(this); Add<Visor>().Setup(this); Add<Cockpit>().Setup(this); Inventory.Consume = UseUp; Pickup.Stood += Shine; foreach (Pickup p in Pickup.Loose) if (p.Standing) Shine(p); // 저장에서 먼저 돌아온 것
            if (Arsenal != null && Arsenal.View.Arms != null) { Add<WristTerminal>().Setup(this); if (TryGetComponent(out Inventory bag)) Add<ItemHands>().Setup(this, bag); }
        }
        private T Add<T>() where T : Component => TryGetComponent(out T had) ? had : gameObject.AddComponent<T>();
        private void OnDestroy() { if (Inventory.Consume == UseUp) Inventory.Consume = null; Pickup.Stood -= Shine; }
        private void Shine(Pickup p) { if (p.Stack != null && p.Stack.item.id == "beacon" && p.GetComponent<Lit>() == null) Lit.On(p.gameObject, Vector3.up * 0.35f, new Color(1f, 0.52f, 0.12f), 9f, 14f, 0f, 0.7f); }
        private void Update() => SuitAir.Tick(Time.deltaTime);

        /// <summary>제 발로 움직이는 중인가. 운전, 쓰러짐, 연출 동안은 아니다.</summary>
        public bool OnFoot => PlayerState.Riding == null && !PlayerState.Down && !RPG.Core.PlayerFeel.Locked && Eye.parent == transform;
        public Vector3 Velocity => Legs != null && Legs.enabled ? Legs.Velocity : Body != null ? Body.velocity : Vector3.zero;
        public bool Grounded => Legs != null ? Legs.IsGrounded : Body == null || Body.isGrounded;

        // ---------- 숨쉬기와 놓기 ----------
        /// <summary>지금 쓰면 쓰이는가. 쓰는 동작을 시작하기 전에 묻는다.</summary>
        public bool CanUse(ItemData item) => item.id == "oxygen" ? SuitAir.Level < 0.98f : item.id == "flares" ? Bank.flare != null : item.id == "beacon" && Spot(out _);

        private bool UseUp(ItemData item)
        {
            if (!CanUse(item)) return false;
            if (item.id == "oxygen") { SuitAir.Fill(); return true; }
            if (item.id == "beacon")
            {
                Spot(out Vector3 at); Pickup p = Pickup.Spawn(item, 1, at, Vector3.zero); if (p == null) return false; Quaternion turn = Quaternion.Euler(0f, transform.eulerAngles.y, 0f);
                p.transform.SetPositionAndRotation(at, turn); var body = p.GetComponent<Rigidbody>(); body.position = at; body.rotation = turn; body.angularVelocity = Vector3.zero;
                p.Stand(); return true;
            }
            GameObject f = Instantiate(Bank.flare, Eye.position + Eye.forward * 0.5f - Eye.up * 0.1f, Eye.rotation); f.name = "Flare";
            if (f.TryGetComponent(out Rigidbody r)) { r.linearVelocity = Eye.forward * 9f + Vector3.up * 2.5f + Velocity * 0.5f; r.angularVelocity = Eye.right * 7f; } if (Body != null && f.TryGetComponent(out Collider c)) Physics.IgnoreCollision(c, Body);
            Lit.On(f, Vector3.up * 0.1f, new Color(1f, 0.22f, 0.12f), 16f, 22f, 45f, 0f); return true;
        }

        /// <summary>한 걸음 앞의 평평한 바닥.</summary>
        private bool Spot(out Vector3 at)
        {
            Vector3 from = transform.position + Vector3.up; at = default; if (Area.Ray(from, transform.forward, out _, 1.3f, gameObject) || !Area.Ray(from + transform.forward * 1.1f, Vector3.down, out RaycastHit hit, 2f, gameObject) || hit.normal.y < 0.8f) return false; at = hit.point; return true;
        }
    }

    /// <summary>우주복의 산소 0~1. 줄어드는 규칙은 아직 정해지지 않아 처음에는 줄지 않는다(ViewBank.airMinutes).</summary>
    public static class SuitAir
    {
        public static float Level { get; private set; } = 1f;
        public static float Minutes { get; set; }
        public static void Fill() => Level = 1f;
        public static void Set(float level) => Level = Mathf.Clamp01(level);
        public static void Tick(float dt) { if (Minutes > 0f && !PlayerState.Down) Level = Mathf.Max(0f, Level - dt / (Minutes * 60f)); }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { Level = 1f; Minutes = 0f; }
    }

    /// <summary>놓아둔 빛: 표지등은 도는 것처럼 밝아졌다 어두워지고, 조명탄은 일렁이다가 꺼진다.</summary>
    public class Lit : MonoBehaviour
    {
        private Light lamp;
        private float power, left, beat, clock;
        private bool ends;

        /// <summary>seconds = 0이면 꺼지지 않는다. pulse = 1초에 도는 횟수, 0이면 불꽃처럼 일렁인다.</summary>
        public static Lit On(GameObject on, Vector3 at, Color color, float power, float range, float seconds, float pulse)
        {
            var go = new GameObject("Light"); go.transform.SetParent(on.transform, false); go.transform.localPosition = at; var l = on.AddComponent<Lit>(); l.lamp = go.AddComponent<Light>(); l.lamp.type = LightType.Point; l.lamp.color = color; l.lamp.range = range; l.lamp.shadows = LightShadows.None; l.power = power; l.left = seconds; l.ends = seconds > 0f; l.beat = pulse; return l;
        }

        private void Update()
        {
            clock += Time.deltaTime; float k = beat > 0f ? Mathf.Pow(Mathf.Clamp01(Mathf.Sin(clock * beat * Mathf.PI * 2f)), 3f) + 0.05f : 0.75f + 0.25f * Mathf.PerlinNoise(clock * 14f, 0f);
            if (ends) { left -= Time.deltaTime; if (left <= 0f) { Destroy(gameObject); return; } k *= Mathf.Clamp01(left / 4f); } lamp.intensity = power * k;
        }
    }
}
