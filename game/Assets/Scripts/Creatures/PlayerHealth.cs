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
        /// <summary>이 컴퓨터의 플레이어.</summary>
        public static PlayerHealth I { get; private set; }
        /// <summary>세상에 있는 모든 플레이어. 혼자 할 때는 I 하나뿐이다. 생물은 이 가운데 하나를 노린다.</summary>
        public static readonly System.Collections.Generic.List<PlayerHealth> All = new System.Collections.Generic.List<PlayerHealth>();
        /// <summary>참이면 지금 만드는 것은 다른 사람의 몸이다(함께 하기). Awake가 읽는다.</summary>
        internal static bool MakingRemote;
        /// <summary>다른 컴퓨터의 플레이어. 체력은 그쪽이 셈하고 여기서는 맞은 것을 알리기만 한다.</summary>
        public bool Remote { get; private set; }
        /// <summary>다른 사람의 몸이 맞았거나 밀렸다. 함께 하기가 그 사람에게 보낸다.</summary>
        public static event System.Action<PlayerHealth, DamageInfo> RemoteHurt;
        public static event System.Action<PlayerHealth, Vector3> RemotePush;
        /// <summary>이 물체가 플레이어 가운데 하나인가.</summary>
        public static PlayerHealth Of(GameObject g) { if (g != null) for (int i = 0; i < All.Count; i++) if (All[i].gameObject == g) return All[i]; return null; }
        /// <summary>가장 가까운 산 사람. keep을 노리던 중이면 훨씬 가까운 사람이 있을 때만 바꾼다. 모두 쓰러졌으면 아무나.</summary>
        public static PlayerHealth Nearest(Vector3 at, PlayerHealth keep = null)
        {
            if (All.Count == 1) return All[0]; PlayerHealth best = null; float least = float.MaxValue;
            for (int i = 0; i < All.Count; i++) { PlayerHealth p = All[i]; float d = (p.transform.position - at).sqrMagnitude + (p.Dead ? 1e8f : 0f); if (p == keep) d *= 0.5f; if (d < least) { least = d; best = p; } }
            return best;
        }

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
        public Vector3 Velocity => Remote ? mirrored : controller.velocity;
        /// <summary>보는 쪽.</summary>
        public Vector3 Looking => eye != null ? eye.forward : transform.forward;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { I = null; All.Clear(); MakingRemote = false; RemoteHurt = null; RemotePush = null; }

        private void Awake()
        {
            Remote = MakingRemote; All.Add(this); if (!Remote) I = this; controller = GetComponent<CharacterController>(); look = GetComponent<FirstPersonController>(); Camera cam = GetComponentInChildren<Camera>(); if (cam != null) eye = cam.transform;
            Health = maxHealth; SetStart(transform.position, transform.rotation);
        }

        private void OnDestroy() { All.Remove(this); if (I == this) I = null; }

        /// <summary>다른 사람의 몸에 그쪽에서 알려 온 것을 적는다.</summary>
        internal void Mirror(float health, bool dead, Vector3 velocity, Transform eyeAt) { Health = health; Dead = dead; mirrored = velocity; eye = eyeAt; }
        private Vector3 mirrored;

        /// <summary>다시 깨어날 자리.</summary>
        public void SetStart(Vector3 at, Quaternion turn) { start = at; startTurn = turn; }
        /// <summary>푹 쉬어 상처가 낫는다.</summary>
        public void Mend() { if (!Dead) ClearWounds(); }
        public void Heal(float amount) { if (!Dead) Health = Mathf.Min(maxHealth, Health + amount); }
        /// <summary>몸을 민다(m/s). 빠르게 줄어든다.</summary>
        public void Push(Vector3 velocity) { if (Remote) { RemotePush?.Invoke(this, velocity); return; } push = Vector3.ClampMagnitude(push + velocity * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.PushTaken], 14f); }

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
            if (Dead || Invulnerable || hit.amount <= 0f) return; if (All.Count > 1 && hit.source != null && hit.source != gameObject && Of(hit.source) != null) return; // 함께 하는 사람끼리는 다치지 않는다
            if (Remote) { if (!CreatureShots.Landing) RemoteHurt?.Invoke(this, hit); return; }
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
            if (Remote) return; float now = Time.time, dt = Time.deltaTime;
            if (Dead) { if (now - diedAt >= WakeSeconds) Respawn(); return; }
            Bleed(dt); if (Dead) return;
            if (Bleeding <= 0f && Health < maxHealth && now - hurtAt >= regenDelay) Health = Mathf.Min(maxHealth, Health + regenPerSecond * dt);
            if (push.sqrMagnitude > 0.05f && controller.enabled) { controller.Move(push * dt); push = Vector3.Lerp(push, Vector3.zero, 1f - Mathf.Exp(-6f * dt)); }
        }

        /// <summary>함께 할 때 동료가 일으켜 주기를 기다리는 시간.</summary>
        public const float HelpSeconds = 30f;
        /// <summary>쓰러진 뒤 스스로 깨어날 때까지(초). 일으켜 줄 동료가 있으면 길다.</summary>
        public float WakeSeconds => Helped() ? HelpSeconds : respawnSeconds;
        /// <summary>일으켜 줄 수 있는, 서 있는 동료가 있는가.</summary>
        private bool Helped() { foreach (PlayerHealth p in All) if (p != this && !p.Dead) return true; return false; }
        /// <summary>동료가 일으켰다. 쓰러진 자리에서 일부 체력으로 일어난다. 피는 멎는다.</summary>
        public void Raise(float share)
        {
            if (!Dead || Remote) return; Dead = false; ClearWounds(); if (TryGetComponent(out StatusEffects s)) s.Clear(); Health = Mathf.Max(1f, maxHealth * share); hurtAt = Time.time; if (lookWasOn) look.enabled = true;
        }

        private void Respawn()
        {
            RPG.Items.LostLoad.Leave(this);
            Vector3 wake = start; Quaternion turn = startTurn; RPG.World.WakePlace.Nearest(transform.position, ref wake, ref turn); controller.enabled = false; transform.SetPositionAndRotation(wake, turn); controller.enabled = true; if (TryGetComponent(out StatusEffects s)) s.Clear();
            Dead = false; Health = maxHealth; ClearWounds(); if (lookWasOn) look.enabled = true;
        }

    }
}
