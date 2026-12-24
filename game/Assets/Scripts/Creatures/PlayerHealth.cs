using RPG.Player;
using RPG.Weapons;
using RPG.UI;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>
    /// 플레이어의 체력: 맞고, 잠시 뒤 저절로 낫고, 죽으면 시작 자리에서 다시 깨어난다. 화면 표시는 Hud가 한다.
    /// 플레이어 오브젝트(CharacterController가 있는 곳)에 붙인다. 생물은 PlayerHealth.I로 플레이어를 찾는다.
    /// </summary>
    [RequireComponent(typeof(CharacterController))]
    public partial class PlayerHealth : MonoBehaviour, ICreatureTarget, RPG.Core.ISaved
    {
        public static PlayerHealth I { get; private set; }

        public float maxHealth = 100f;
        [Tooltip("마지막으로 맞은 뒤 낫기 시작할 때까지(초)")] public float regenDelay = 5f;
        [Tooltip("초당 낫는 양")] public float regenPerSecond = 14f;
        [Tooltip("쓰러진 뒤 다시 깨어날 때까지(초)")] public float respawnSeconds = 2.8f;

        private float hurtAt = float.NegativeInfinity, diedAt;
        private Vector3 start, push;
        private Quaternion startTurn;
        private bool lookWasOn;
        private CharacterController controller;
        private FirstPersonController look;
        private Transform eye;

        public float Health { get; private set; }
        public bool Dead { get; private set; }
        /// <summary>검사용: 다치지 않는다.</summary>
        public bool Invulnerable { get; set; }
        public Collider Body => controller;
        public Vector3 Feet => transform.position;
        public float BodyRadius => CreatureMover.PlayerRadius;
        public float BodyHeight => CreatureMover.PlayerHeight;
        public GameObject Thing => gameObject;
        public Vector3 Center => transform.TransformPoint(controller.center);
        public Vector3 Eye => eye != null ? eye.position : Center;
        public Vector3 Velocity => controller.velocity;
        /// <summary>보는 쪽.</summary>
        public Vector3 Looking => eye != null ? eye.forward : transform.forward;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => I = null;

        private void Awake()
        {
            I = this; controller = GetComponent<CharacterController>(); look = GetComponent<FirstPersonController>(); Camera cam = GetComponentInChildren<Camera>(); if (cam != null) eye = cam.transform;
            Health = maxHealth; SetStart(transform.position, transform.rotation);
        }

        private void OnDestroy() { if (I == this) I = null; }

        /// <summary>다시 깨어날 자리.</summary>
        public void SetStart(Vector3 at, Quaternion turn) { start = at; startTurn = turn; }
        public void Heal(float amount) { if (!Dead) Health = Mathf.Min(maxHealth, Health + amount); }
        /// <summary>몸을 민다(m/s). 빠르게 줄어든다.</summary>
        public void Push(Vector3 velocity) => push = Vector3.ClampMagnitude(push + velocity * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.PushTaken], 14f);

        public string Capture() { var c = System.Globalization.CultureInfo.InvariantCulture; return string.Join("|", Health.ToString("R", c), Bleeding.ToString("R", c), LegHurt.ToString("R", c), ArmHurt.ToString("R", c)); }
        /// <summary>최대치로 자르지 않는다: 최대 체력을 늘리는 성장이 뒤에 되살아날 수 있다. 자르는 것은 PlayerGrowth.Load가 한다.</summary>
        public void Restore(string state)
        {
            string[] s = state.Split('|'); float At(int k) => s.Length > k ? float.Parse(s[k], System.Globalization.CultureInfo.InvariantCulture) : 0f; // 예전 저장에는 체력만 있다
            SetHealth(At(0)); Bleeding = At(1); LegHurt = At(2); ArmHurt = At(3); shownLegs = shownArms = -1; Show();
        }
        /// <summary>불러올 때만 쓴다.</summary>
        public void SetHealth(float value) => Health = Mathf.Max(1f, value);

        public void TakeDamage(in DamageInfo hit)
        {
            if (Dead || Invulnerable || hit.amount <= 0f) return;
            if (hit.source == gameObject && hit.type != DamageType.Blast) return; // 화염과 전기는 쏘는 순간 제 몸도 걸린다(Gun.Spray, Gun.Discharge). 제 폭발에는 다친다
            float pass = Guarding.Pass(gameObject, hit); if (pass < 0.1f && hit.amount * pass < 0.5f) return; // 방패로 다 막았다
            Health -= Wound(hit, hit.amount * pass) * hit.amount * pass * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.DamageTaken] * (hit.type == DamageType.Poison ? RPG.Growth.StatSheet.Player[RPG.Growth.Stat.PoisonTaken] : 1f); hurtAt = Time.time;
            Hud.Hurt(hit.source != null && hit.source != gameObject ? hit.source.transform.position : hit.point - hit.direction * 3f, 0.45f + hit.amount * pass / 40f);
            if (Health <= 0f) Fall();
        }

        private void Fall()
        {
            Health = 0f; Dead = true; diedAt = Time.time; push = Vector3.zero; lookWasOn = look != null && look.enabled; if (lookWasOn) look.enabled = false; // 조작과 발사가 멎는다(커서가 풀린다)
        }

        private void Update()
        {
            float now = Time.time, dt = Time.deltaTime;
            if (Dead) { if (now - diedAt >= respawnSeconds) Respawn(); return; }
            Bleed(dt); if (Dead) return;
            if (Bleeding <= 0f && Health < maxHealth && now - hurtAt >= regenDelay) Health = Mathf.Min(maxHealth, Health + regenPerSecond * dt);
            if (push.sqrMagnitude > 0.05f && controller.enabled) { controller.Move(push * dt); push = Vector3.Lerp(push, Vector3.zero, 1f - Mathf.Exp(-6f * dt)); }
        }

        private void Respawn()
        {
            controller.enabled = false; transform.SetPositionAndRotation(start, startTurn); controller.enabled = true; if (TryGetComponent(out StatusEffects s)) s.Clear();
            Dead = false; Health = maxHealth; ClearWounds(); if (lookWasOn) look.enabled = true;
        }

    }
}
