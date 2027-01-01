using System;
using System.Collections.Generic;
using RPG.Creatures;
using RPG.Machines;
using RPG.Player;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;
using UnityEngine.InputSystem;

namespace RPG.Growth
{
    /// <summary>
    /// 성장으로 얻은 능력을 쓴다. X 쓰기, Z 다음 능력(게임패드 LB, 십자 오른쪽). 루트마다 시험용 능력 하나씩: 밀치기, 포탑, 빼앗기, 강타, 가속, 보호 피부.
    /// 수치는 GrowthData, 얻고 잃는 것은 PlayerGrowth가 정한다. 소리와 연출은 Used, Said를 듣는다.
    /// </summary>
    public class AbilityUser : MonoBehaviour
    {
        /// <summary>능력을 썼다(능력, 자리).</summary>
        public static event Action<AbilityDef, Vector3> Used;
        /// <summary>플레이어에게 보여 줄 짧은 말.</summary>
        public static event Action<string> Said;

        [Tooltip("세울 포탑(GunTurret이 붙은 것). 비우면 코드로 만든 시험용 포탑")] public GameObject turretPrefab;

        /// <summary>지금 가진 능력들과 고른 것.</summary>
        public readonly List<AbilityDef> Known = new List<AbilityDef>();
        public AbilityDef Current => Known.Count > 0 ? Known[at] : null;
        /// <summary>빼앗는 중이면 진행 0~1, 아니면 0.</summary>
        public float Casting => prey != null ? Mathf.Clamp01((Time.time - castAt) / cast.seconds) : 0f;
        public GameObject Turret { get; private set; }

        private const float DashEndSpeed = 0.35f;
        private static readonly Collider[] near = new Collider[256];
        private readonly List<Area.Victim> victims = new List<Area.Victim>(64);
        private readonly List<Rigidbody> pushed = new List<Rigidbody>(32);
        private float[] readyAt, wait, power, coolFactor, buffEnd;
        private int at;
        private AbilityDef cast, dash;
        private Component prey;
        private float castAt, dashAt = float.NegativeInfinity;
        private Vector3 dashWay;
        private PlayerGrowth growth;
        private PlayerHealth health;
        private CharacterController body;
        private FirstPersonController look;
        private Transform eye;
        private InputAction use, next;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Used = null; Said = null; }

        private void Awake()
        {
            int n = GrowthData.I.abilities.Length; readyAt = new float[n]; wait = new float[n]; power = new float[n]; coolFactor = new float[n]; buffEnd = new float[n];
            health = GetComponent<PlayerHealth>(); body = GetComponent<CharacterController>(); look = GetComponent<FirstPersonController>(); Camera cam = GetComponentInChildren<Camera>(); eye = cam != null ? cam.transform : transform;
            use = RPG.Core.GameInput.Make("Ability"); next = RPG.Core.GameInput.Make("NextAbility");
        }

        private void Start() { growth = GetComponent<PlayerGrowth>(); growth.Changed += Gather; Gather(); }
        private void OnEnable() { use.Enable(); next.Enable(); }
        private void OnDisable() { use.Disable(); next.Disable(); prey = null; }
        private void OnDestroy() { use.Dispose(); next.Dispose(); if (growth != null) growth.Changed -= Gather; if (Turret != null) Destroy(Turret); }

        /// <summary>배운 기술과 단 사이버웨어에서 능력을 다시 모은다. 재사용 시간은 이어진다.</summary>
        private void Gather()
        {
            AbilityDef held = Current; GrowthData d = GrowthData.I; Known.Clear(); for (int i = 0; i < power.Length; i++) power[i] = coolFactor[i] = 1f;
            foreach (WareDef w in d.wares) if (growth.Worn(w)) Know(d.Ability(w.ability));
            foreach (SkillDef s in d.skills)
            {
                AbilityDef a = d.Ability(s.ability); if (a == null || !growth.Learned(s)) continue; if (Worth(d, a)) Know(a); if (s.power > 0f) power[a.index] *= s.power; if (s.cooldown > 0f) coolFactor[a.index] *= s.cooldown;
            }
            at = Mathf.Max(0, Known.IndexOf(held));
        }

        /// <summary>사이버웨어에서 나오는 능력은 그것을 달고 있을 때만 쓴다(조율 기술만 배운 채 떼면 사라진다).</summary>
        private bool Worth(GrowthData d, AbilityDef a) { foreach (WareDef w in d.wares) if (w.ability == a.id) return Known.Contains(a); return true; }
        private void Know(AbilityDef a) { if (a != null && !Known.Contains(a)) Known.Add(a); }

        /// <summary>다시 쓸 수 있기까지의 비율 1(방금 씀)~0(준비됨).</summary>
        public float Cooling(AbilityDef a) => wait[a.index] > 0f ? Mathf.Clamp01((readyAt[a.index] - Time.time) / wait[a.index]) : 0f;
        public bool Buffed(AbilityDef a) => Time.time < buffEnd[a.index];
        public void Select(int i) { if (Known.Count > 0) at = (i % Known.Count + Known.Count) % Known.Count; }

        private void Update()
        {
            float now = Time.time;
            for (int i = 0; i < buffEnd.Length; i++) if (buffEnd[i] > 0f && (now >= buffEnd[i] || health.Dead)) { buffEnd[i] = 0f; StatSheet.Player.Remove(GrowthData.I.abilities[i].source); }
            if (dash != null) Rush(now); if (prey != null) TickCast(now);
            if (!PlayerState.CanAct || look != null && !look.enabled || UnityEngine.Cursor.lockState != CursorLockMode.Locked) return;
            if (next.WasPressedThisFrame()) Select(at + 1); if (use.WasPressedThisFrame() && Current != null) Use(Current);
        }

        /// <summary>능력을 쓴다. 준비가 안 됐거나 쓸 수 없는 자리면 false.</summary>
        public bool Use(AbilityDef a)
        {
            if (a == null || health.Dead || !Known.Contains(a) || Time.time < readyAt[a.index] || prey != null) return false;
            switch (a.Kind)
            {
                case AbilityKind.Push: Shove(a); break;
                case AbilityKind.Turret: if (!Place(a)) return false; break;
                case AbilityKind.Seize: return Reach(a); // 다 잇고 나서야 재사용 시간이 돈다
                case AbilityKind.Slam: Slam(a); break;
                case AbilityKind.Dash: Dash(a); break;
                case AbilityKind.Buff: StatSheet.Player.Set(a.source, a.mods); buffEnd[a.index] = Time.time + a.seconds; health.Heal(a.power * power[a.index]); break;
            }
            Spent(a, transform.position); return true;
        }

        private void Spent(AbilityDef a, Vector3 where)
        {
            wait[a.index] = a.cooldown * coolFactor[a.index] * StatSheet.Player[Stat.Cooldown]; RPG.Core.Feel.Shake(a.Kind == AbilityKind.Slam ? 0.8f : a.Kind == AbilityKind.Push ? 0.45f : 0.15f, 0.85f); RPG.Core.Feel.Punch(a.Kind == AbilityKind.Dash ? 4f : a.Kind == AbilityKind.Push ? 2.5f * Mathf.Sign(a.push) : 0f); RPG.Core.Feel.Rumble(0.6f, 0.4f, 0.16f); readyAt[a.index] = Time.time + wait[a.index]; Used?.Invoke(a, where); if (a.noise <= 0f) return;
            var all = CreatureWorld.All; for (int i = all.Count - 1; i >= 0; i--) all[i].Hear(where, a.noise);
        }

        // ---------- 사이오닉: 밀치기 ----------
        private void Shove(AbilityDef a)
        {
            Vector3 from = eye.position, ahead = eye.forward; Collect(from, a.range); float hurt = a.power * power[a.index];
            for (int i = 0; i < victims.Count; i++)
            {
                Area.Victim v = victims[i]; if (v.body == null) continue; Vector3 way = Middle(v.body) - from; if (v.covered || Vector3.Angle(ahead, way) > a.angle && v.distance > 1f) continue;
                Hit(v, hurt, way.normalized); Throw(v.body, way, a.push * power[a.index] * Mathf.Lerp(1f, 0.5f, v.distance / a.range), 12f);
            }
            Loose(from, a.range, ahead, a.angle, a.push * power[a.index]);
            if (WeaponFx.I == null) return; Vector3 tip = from + ahead * 1.2f; WeaponFx.I.Glow(tip, 7f, 4f, 0.2f, WeaponFx.Coil); for (int i = 0; i < 14; i++) WeaponFx.I.Puff(tip, (ahead + UnityEngine.Random.insideUnitSphere * 0.45f) * 14f, 0.5f, 0.35f, WeaponFx.Dust);
        }

        // ---------- 무력: 지면 강타 ----------
        private void Slam(AbilityDef a)
        {
            Vector3 feet = transform.position, from = feet + Vector3.up * 0.5f; Collect(from, a.range); float hurt = a.power * power[a.index] * StatSheet.Player[Stat.MeleeDamage];
            for (int i = 0; i < victims.Count; i++)
            {
                Area.Victim v = victims[i]; if (v.body == null || v.covered) continue; Vector3 way = Middle(v.body) - from; way.y = 0f; float k = Mathf.Lerp(1f, 0.4f, v.distance / a.range);
                Hit(v, hurt * k, way.normalized); Throw(v.body, way, a.push * k, 4f);
            }
            Loose(from, a.range, Vector3.up, 180f, a.push * 1.5f); if (TryGetComponent(out ViewModel view)) view.Jolt(new Vector3(0f, -1.1f, 0.3f), new Vector3(120f, 0f, 0f));
            if (WeaponFx.I == null) return; WeaponFx.I.Glow(from, 6f, 3f, 0.15f, WeaponFx.Hot);
            for (int i = 0; i < 24; i++) { Vector3 way = Quaternion.Euler(0f, i * 15f, 0f) * Vector3.forward; WeaponFx.I.Puff(feet + way * 0.8f + Vector3.up * 0.1f, way * (a.range * 1.6f) + Vector3.up * 0.8f, 0.8f, 0.8f, WeaponFx.Dust); }
        }

        /// <summary>둘레의 대상. 나와 내 편 기계는 뺀다. 맞은 것이 터지며 Area의 목록을 다시 쓸 수 있어 옮겨 담는다.</summary>
        private void Collect(Vector3 from, float range)
        {
            victims.Clear(); victims.AddRange(Area.Gather(from, range)); for (int i = victims.Count - 1; i >= 0; i--) if (victims[i].body.gameObject == gameObject || Friendly(victims[i].body)) victims.RemoveAt(i);
        }

        private static bool Friendly(Component c) { MachineSide side = c.GetComponentInParent<MachineSide>(); return side != null && side.side == MachineSide.Side.Player; }
        private static Vector3 Middle(Component c) { Collider hit = c.GetComponentInChildren<Collider>(); return hit != null ? hit.bounds.center : c.transform.position; }
        private void Hit(in Area.Victim v, float amount, Vector3 way) => v.target.TakeDamage(new DamageInfo { amount = amount, type = DamageType.Blast, point = v.point, direction = way, source = gameObject });

        /// <summary>생물을 way 쪽으로 metres만큼 날린다. 몸이 크면 덜 날아가고, 붙박이와 땅속의 것은 그대로다.</summary>
        private static void Throw(Component on, Vector3 way, float metres, float speed)
        {
            if (metres < 0f) { way.y = 0f; metres = -Mathf.Min(-metres, way.magnitude - 1.8f); if (metres >= 0f) return; way = -way; metres = -metres; } // 끌어오기: 코앞에서 멈춘다
            if (!(on is Creature c) || c.Dead || c.Buried || c.data.Rooted) return; metres *= Mathf.Clamp(0.6f / Mathf.Max(0.1f, c.data.radius), 0.15f, 1f); c.Stagger(0.9f); if (metres < 0.4f) return;
            way.y = 0f; if (way.sqrMagnitude < 0.01f) way = -c.Mover.Heading; c.Mover.Leap(c.transform.position + way.normalized * metres, speed);
        }

        /// <summary>굴러다니는 물건을 민다.</summary>
        private void Loose(Vector3 from, float range, Vector3 ahead, float angle, float speed)
        {
            pushed.Clear(); int n = Physics.OverlapSphereNonAlloc(from, range, near, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                Rigidbody rb = near[i].attachedRigidbody; if (rb == null || rb.isKinematic || pushed.Contains(rb) || Area.Owns(gameObject, near[i])) continue; Vector3 way = rb.worldCenterOfMass - from; if (Vector3.Angle(ahead, way) > angle) continue;
                pushed.Add(rb); rb.AddForce((way.normalized + Vector3.up * 0.25f) * (speed * Mathf.Clamp(60f / rb.mass, 0.1f, 1f)), ForceMode.VelocityChange);
            }
        }

        // ---------- 메카닉: 포탑 ----------
        private bool Place(AbilityDef a)
        {
            if (Ballistics.I == null) { Said?.Invoke("여기서는 포탑을 쓸 수 없다"); return false; }
            Vector3 ahead = Vector3.ProjectOnPlane(transform.forward, Vector3.up).normalized, spot = transform.position + ahead * 2.2f;
            if (!CreatureWorld.Ground(spot, 1.3f, 2.5f, out RaycastHit g) || g.normal.y < 0.75f || Physics.CheckSphere(g.point + Vector3.up * 0.85f, 0.45f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || Physics.Linecast(eye.position, g.point + Vector3.up * 0.85f, out RaycastHit wall, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) && !Area.Owns(gameObject, wall.collider)) { Said?.Invoke("포탑을 세울 자리가 없다"); return false; }
            if (Turret != null) Destroy(Turret); Quaternion turn = Quaternion.LookRotation(ahead);
            if (turretPrefab != null) { Turret = Instantiate(turretPrefab, g.point, turn); if (Turret.TryGetComponent(out Machine m)) m.startsOn = true; } else Turret = PlacedTurret.Make(g.point, turn, a.power * power[a.index], a.range);
            Turret.AddComponent<MachineSide>().side = MachineSide.Side.Player; Destroy(Turret, a.seconds); PartMotion.Show(FxCue.Thud, g.point, Vector3.up); PartMotion.Show(FxCue.Beep, g.point + Vector3.up, Vector3.up); return true;
        }

        // ---------- 해킹: 조종 빼앗기 ----------
        /// <summary>겨눈 기계에 잇기 시작한다. 생체형에는 아직 통하지 않는다(Q-0005가 열려 있다).</summary>
        private bool Reach(AbilityDef a)
        {
            Component c = Aimed(a, out bool alive); if (c == null) { Said?.Invoke(alive ? "기계가 아니다" : "겨눈 곳에 기계가 없다"); return false; }
            if (c.TryGetComponent(out MachineSide s) && s.side == MachineSide.Side.Player && !s.Operable) { Said?.Invoke("이미 내 편이다"); return false; }
            prey = c; cast = a; castAt = Time.time; return true;
        }

        private void TickCast(float now)
        {
            if (health.Dead || !InSight(prey, cast.range, cast.angle * 1.8f)) { prey = null; Said?.Invoke("연결이 끊겼다"); return; }
            if (WeaponFx.I != null && Time.frameCount % 6 == 0) WeaponFx.I.Sparks(Middle(prey), Vector3.up, 1, 2f, WeaponFx.Coil); if (now - castAt < cast.seconds) return;
            Component c = prey; prey = null; if (!c.TryGetComponent(out MachineSide side)) { side = c.gameObject.AddComponent<MachineSide>(); side.side = MachineSide.Side.Free; }
            side.Seize(); if (WeaponFx.I != null) WeaponFx.I.Arc(eye.position + eye.right * 0.2f - eye.up * 0.2f, Middle(c)); Spent(cast, c.transform.position); Said?.Invoke("조종을 가져왔다");
        }

        /// <summary>시선에 가장 가까운 기계. alive = 기계는 없고 생물을 겨눴다.</summary>
        private Component Aimed(AbilityDef a, out bool alive)
        {
            alive = false; Component best = null; float least = a.angle; int n = Physics.OverlapCapsuleNonAlloc(eye.position, eye.position + eye.forward * a.range, a.range * Mathf.Tan(a.angle * Mathf.Deg2Rad), near, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                Component c = Controlled(near[i]); if (c == null) { alive |= Vector3.Angle(eye.forward, near[i].bounds.center - eye.position) < a.angle && near[i].GetComponentInParent<Creature>() != null; continue; }
                float off = Vector3.Angle(eye.forward, Middle(c) - eye.position); if (off < least && InSight(c, a.range, a.angle)) { least = off; best = c; }
            }
            return best;
        }

        private static Component Controlled(Collider c) { Component m = c.GetComponentInParent<GunTurret>(); if (m == null) m = c.GetComponentInParent<Robot>(); return m != null ? m : c.GetComponentInParent<Machine>(); }
        private bool InSight(Component c, float range, float angle)
        {
            if (c == null) return false; Vector3 mid = Middle(c), way = mid - eye.position; return way.magnitude < range + 2f && Vector3.Angle(eye.forward, way) < angle && Area.Sees(eye.position, mid, c, gameObject);
        }

        // ---------- 사이버웨어: 순간 가속 ----------
        private void Dash(AbilityDef a)
        {
            Vector3 v = body.velocity; v.y = 0f; dashWay = v.sqrMagnitude > 1f ? v.normalized : Vector3.ProjectOnPlane(transform.forward, Vector3.up).normalized; dash = a; dashAt = Time.time; // 가던 쪽으로, 서 있으면 앞으로
            if (WeaponFx.I != null) for (int i = 0; i < 8; i++) WeaponFx.I.Puff(transform.position + Vector3.up * 0.2f, -dashWay * 4f + UnityEngine.Random.insideUnitSphere, 0.4f, 0.5f, WeaponFx.Dust);
        }

        private void Rush(float now)
        {
            float t = (now - dashAt) / dash.seconds; if (t >= 1f || health.Dead || !body.enabled) { dash = null; return; } body.Move(dashWay * (dash.power * power[dash.index] * Mathf.Lerp(1f, DashEndSpeed, t * t) * Time.deltaTime));
        }
    }
}
