using System;
using RPG.Weapons;
using Unity.Profiling;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>
    /// 생물 하나: 감각 → 생각(상태 고르기) → 움직임. 몸은 CreatureBody, 발은 CreatureMover, 공격은 CreatureAttacker가 맡는다.
    /// 가까우면 매 프레임, 멀면 몇 프레임에 한 번 움직이고 드물게 생각한다. 아주 멀면 잔다. 도는 동안 할당하지 않는다.
    /// </summary>
    [RequireComponent(typeof(CreatureBody))]
    public class Creature : MonoBehaviour, IDamageable
    {
        /// <summary>쉬기, 거닐기, 살피기, 경고, 쫓기, 에워싸기, 공격, 달아나기, 숨어 있기, 숨어서 다가가기, 죽음.</summary>
        public enum State { Idle, Wander, Investigate, Warn, Chase, Circle, Attack, Retreat, Hidden, Stalk, Dead }

        public CreatureData data;
        public CreatureBody body;

        private const float NearRange = 60f, FarRange = 140f, SleepRange = 280f, KnowSeconds = 1.5f, SinkSeconds = 3f, BesideGap = 1.05f;
        /// <summary>시험장: 피해 숫자를 띄운다.</summary>
        public static bool ShowNumbers { get; set; }
        /// <summary>주검이 남아 있는 시간(초).</summary>
        public static float CorpseSeconds { get; set; } = 14f;

        public State Now { get; private set; }
        public float Health { get; private set; }
        public bool Dead => Now == State.Dead;
        public bool Engaged => Now == State.Warn || Now == State.Chase || Now == State.Circle || Now == State.Attack || Now == State.Stalk;
        /// <summary>땅속에 있다. 맞지도 부딪히지도 않는다.</summary>
        public bool Buried { get; private set; }
        public int Pack { get; private set; }
        public Vector3 Home { get; private set; }
        /// <summary>몸 겉에서 플레이어까지의 거리. 플레이어가 없으면 무한대.</summary>
        public float PlayerGap { get; private set; } = float.PositiveInfinity;
        public CreatureMover Mover { get; private set; }
        /// <summary>죽었을 때 한 번.</summary>
        public event Action<Creature> Died;

        private static readonly ProfilerMarker Thinking = new ProfilerMarker("Creature.Think"), Acting = new ProfilerMarker("Creature.Act");
        private CreatureAttacker attacker;
        private StatusEffects status;
        private int serial, order, orderOf = 1;
        private float stateAt, nextThink, lastThink, pending, sleepUntil, pauseUntil, vanishAt, surfacedAt;
        private float aware, lastSeen = float.NegativeInfinity, provokedAt = float.NegativeInfinity, calmUntil, nextCry, nextStagger, nextFlee, restFor, waited, orbit, diedAt, warnFor, hurt, nextNumber;
        private DamageType hurtType;
        private Vector3 lastPos, goal, hurtAt;
        private bool seen, arrived, burst;
        private static int serials;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { ShowNumbers = false; CorpseSeconds = 14f; serials = 0; }

        private void Awake()
        {
            serial = serials++; Health = data.health; Mover = new CreatureMover(transform, data); attacker = new CreatureAttacker(this); body.Prepare(data);
            Settle(transform.position, 0); orbit = Random.Range(0f, 360f); lastThink = Time.time; nextThink = Time.time + Random.value * 0.3f;
            if (data.stealth == Stealth.None) { Go(State.Idle); return; }
            Go(State.Hidden); if (data.stealth == Stealth.Still) { HoldHide(); return; }
            body.Show(false); if (data.stealth == Stealth.Burrow) { Buried = true; body.Solid(false); }
        }

        private void OnEnable() { if (!Dead) CreatureWorld.All.Add(this); }
        private void OnDisable() => CreatureWorld.All.Remove(this);

        /// <summary>집(돌아올 자리)과 무리 번호.</summary>
        public void Settle(Vector3 home, int pack) { Home = goal = home; Pack = pack; }

        /// <summary>검사와 연출: 남은 체력을 낮춘다.</summary>
        public void Weaken(float to) => Health = Mathf.Min(Health, to);

        /// <summary>전기를 잘 견디는 큰 것은 마비되지 않는다.</summary>
        private bool Stunned => data.shock > 0.35f && (status != null || TryGetComponent(out status)) && status.Has(StatusKind.Stunned);

        // ---------- 돌기 ----------
        private void Update()
        {
            float now = Time.time; if (hurt > 0f && now >= nextNumber) ShowHurt(); if (Dead) { Rot(now, Time.deltaTime); return; }
            if (now < sleepUntil) return;
            PlayerHealth p = PlayerHealth.I; float far = p != null ? Vector3.Distance(transform.position, p.transform.position) : 100f;
            if (far > SleepRange && !Engaged && !Mover.Airborne) { sleepUntil = now + Random.Range(0.8f, 1.3f); body.Move(0f, false); lastThink = now; pending = 0f; return; }
            pending += Time.deltaTime; int skip = far < NearRange || Engaged && far < FarRange ? 1 : far < FarRange ? 2 : 6; if ((Time.frameCount + serial) % skip != 0) return;
            float dt = Mathf.Min(pending, 0.2f); pending = 0f;
            if (now >= nextThink) { nextThink = now + (far < NearRange ? 0.12f : 0.45f) * Random.Range(0.8f, 1.2f); using (Thinking.Auto()) Think(now, p); lastThink = now; }
            using (Acting.Auto()) Act(now, dt, p, far > NearRange);
        }

        private void Go(State next)
        {
            Now = next; stateAt = Time.time; arrived = false; waited = 0f; if (next == State.Idle) restFor = Random.Range(3f, 9f); if (next == State.Wander) goal = PickGoal();
        }

        /// <summary>쫓기를 그만두고 돌아간다. ignore초 동안은 다시 알아채지 않는다.</summary>
        private void Calm(float ignore)
        {
            aware = 0f; provokedAt = float.NegativeInfinity; calmUntil = Time.time + ignore; if (data.stealth != Stealth.None) Vanish(State.Hidden); else Go(data.Rooted ? State.Idle : State.Wander);
        }

        // ---------- 감각 ----------
        private void Sense(float now, PlayerHealth p)
        {
            float dt = now - lastThink; seen = false; if (now < calmUntil) return;
            float d = Vector3.Distance(body.Eye, p.Center); bool feel = PlayerGap < data.smell;
            if (!Buried && d < data.sight)
            {
                Vector3 to = p.Center - body.Eye; to.y = 0f; if (Engaged || d < 3f || Vector3.Angle(Mover.Heading, to) < data.sightAngle * 0.5f) seen = Sees(p.Eye) || Sees(p.Center);
            }
            Vector3 v = p.Velocity; v.y = 0f; float steps = Mathf.Clamp01(v.magnitude / 7.5f); // 발소리: 걸으면 들릴락 말락, 뛰면 멀리서도 안다
            if (steps > 0.3f && PlayerGap < data.hearing * 0.16f * steps) feel |= Buried || PlayerGap < data.smell * 2f;
            if (seen || feel) { aware = Mathf.Min(1f, aware + Mathf.Max(feel ? 1.2f : 0f, seen ? Mathf.Lerp(4f, 0.8f, d / data.sight) : 0f) * dt); lastSeen = now; lastPos = p.transform.position; } // 멀리서는 1초 넘게 봐야 알아챈다
            else if (!Engaged) aware = Mathf.Max(0f, aware - 0.12f * dt);
        }

        private bool Sees(Vector3 at)
        {
            Vector3 eye = body.Eye; if (AreaZones.I != null && AreaZones.I.Blocks(eye, at)) return false; // 연막
            return !Physics.Linecast(eye, at, out RaycastHit hit, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || CreatureWorld.IsPlayer(hit.collider) || hit.collider.transform.IsChildOf(transform);
        }

        /// <summary>소리를 들었다. 크기 1이 data.hearing까지 들린다.</summary>
        public void Hear(Vector3 at, float loudness)
        {
            if (Dead || Engaged || Now == State.Retreat || loudness <= 0f) return; float d = Vector3.Distance(at, transform.position), reach = data.hearing * loudness; if (d > reach) return;
            sleepUntil = 0f; if (data.Rooted) { aware = Mathf.Max(aware, 0.6f); return; }
            lastPos = at + new Vector3(Random.Range(-0.12f, 0.12f), 0f, Random.Range(-0.12f, 0.12f)) * d;
            if (Now == State.Hidden) { if (d < reach * 0.35f) aware = Mathf.Max(aware, 0.7f); return; }
            if (data.temper == Temper.Docile) { if (d < reach * 0.4f && loudness > 0.3f) Go(State.Retreat); return; } // 순한 것은 가까운 총소리에 자리를 뜬다
            aware = Mathf.Max(aware, 0.35f); Go(State.Investigate);
        }

        /// <summary>동료가 알려 줬다. 싸움에 나서면 true.</summary>
        public bool Rally(Vector3 at)
        {
            if (Dead || Engaged || Now == State.Retreat || data.temper == Temper.Docile || data.fleeBelow >= 1f || data.Rooted && data.attacks.Length == 0) return false;
            sleepUntil = calmUntil = 0f; aware = 1f; lastSeen = Time.time; lastPos = at; if (data.Rooted) return false;
            if (data.stealth == Stealth.Burrow || data.stealth == Stealth.Cloak) Go(State.Stalk); else Fight(); return true;
        }

        // ---------- 생각 ----------
        private void Think(float now, PlayerHealth p)
        {
            bool live = p != null && !p.Dead; PlayerGap = live ? Mover.Gap(p.transform.position) : float.PositiveInfinity; float dt = now - lastThink;
            if (live) Sense(now, p); else { seen = false; aware = 0f; if (Engaged) { attacker.Cancel(); body.Release(); Calm(2f); } }
            if (data.Rooted) { if (Now != State.Attack) ThinkRooted(now); return; }
            Mover.Separate(this); if (Now == State.Attack || now < vanishAt) return; float t = now - stateAt;
            switch (Now)
            {
                case State.Idle: case State.Wander:
                    if (aware >= 1f && Notice(now)) break; if (Now == State.Idle ? t > restFor : t > 25f || arrived) Go(Now == State.Idle ? State.Wander : State.Idle); break;
                case State.Investigate:
                    if (aware >= 1f && Notice(now)) break; if (arrived) waited += dt; if (waited > 4f || t > 22f) Calm(0f); break;
                case State.Warn:
                    if (Provoked(now)) Fight(); else if (PlayerGap > data.territory * 1.35f || now - lastSeen > 4f) Calm(1f);
                    else { warnFor += dt; if (warnFor > data.warnSeconds || PlayerGap < data.territory * 0.25f) { provokedAt = now; Fight(); } } break;
                case State.Chase: case State.Circle: ThinkFight(now, t); break;
                case State.Retreat:
                    if (t > 4f && PlayerGap > 35f || t > 14f) Calm(4f); else if (PlayerGap < 1.5f && t > 1f && data.fleeBelow < 1f) attacker.TryStart(now, PlayerGap, seen); break; // 몰리면 덤빈다
                case State.Hidden:
                    if (now < calmUntil || !live || PlayerGap > data.territory * (aware >= 0.6f ? 2f : 1f)) break;
                    lastSeen = now; lastPos = p.transform.position; if (data.stealth == Stealth.Still) Surface(now); else Go(State.Stalk); break;
                case State.Stalk:
                    if (now - lastSeen > data.memory || TooFar) Calm(3f); else if (!Buried && body.Visible) Vanish(State.Stalk); else if (data.stealth == Stealth.Burrow ? PlayerGap > 0.75f && PlayerGap < 1.35f : PlayerGap < 2.2f) Surface(now); break; // 바로 밑에서 솟으면 눈이 몸속에 들어가 쏠 수 없다
            }
        }

        private bool Provoked(float now) => now - provokedAt < 20f;
        private bool TooFar => (transform.position - Home).sqrMagnitude > data.leash * data.leash && PlayerGap > 8f;

        /// <summary>플레이어를 알아챘다. 성격대로 한다. 상태를 바꿨으면 true.</summary>
        private bool Notice(float now)
        {
            if (data.temper == Temper.Docile || data.temper == Temper.Territorial)
            {
                if (data.fleeBelow >= 1f) { if (PlayerGap > data.territory) return false; Go(State.Retreat); return true; }
                if (Provoked(now)) { Fight(); return true; }
                if (PlayerGap > data.territory) return false; warnFor = 0f; Go(State.Warn); Cry(now); return true;
            }
            if (PlayerGap > 4f) Cry(now); else CreatureWorld.Alert(this, data.callRadius, lastPos);
            if (data.stealth == Stealth.Burrow || data.stealth == Stealth.Cloak) Go(State.Stalk); else Fight(); return true;
        }

        /// <summary>울부짖어 겁주고 동료를 부른다. 그동안 멈춰 선다.</summary>
        private void Cry(float now)
        {
            CreatureWorld.Alert(this, data.callRadius, lastPos); if (now < nextCry || !body.Has(CreatureClip.Roar)) return;
            nextCry = now + Random.Range(9f, 16f); float length = body.Play(CreatureClip.Roar); if (!data.flies) pauseUntil = now + Mathf.Min(length, 2f) * 0.85f;
        }

        private void Fight() => Go(data.ring > 0f || data.Rooted ? State.Circle : State.Chase);

        private void ThinkFight(float now, float t)
        {
            if (now - lastSeen > data.memory) { aware = 0.5f; Go(State.Investigate); return; }
            if (data.fleeBelow > 0f && Health < data.health * data.fleeBelow && now >= nextFlee) { nextFlee = now + 40f; Go(State.Retreat); return; }
            if (TooFar || (data.temper == Temper.Docile || data.temper == Temper.Territorial) && !Provoked(now) && PlayerGap > data.territory * 1.5f) { Calm(6f); return; }
            if (now < pauseUntil || Stunned || Mover.Airborne) return;
            bool turn = MyTurn(); if (attacker.TryStart(now, PlayerGap, seen, Now == State.Chase || turn || PlayerGap < 2f)) return;
            if (data.stealth == Stealth.Burrow && now - surfacedAt > 7f && PlayerGap > 1.5f || data.stealth == Stealth.Cloak && now - surfacedAt > 9f) { Go(State.Stalk); return; }
            if (data.ring <= 0f || !attacker.Close) return;
            if (Now == State.Chase) { if (t > 5f) Go(State.Circle); } else if (turn && t > 1.2f + serial % 5 * 0.4f) Go(State.Chase);
        }

        /// <summary>함께 싸우는 같은 종 가운데 몇 번째인지 세고(에워쌀 각도), 지금 덤비는 수가 적으면 true.</summary>
        private bool MyTurn()
        {
            int before = 0, total = 0, busy = 0; var all = CreatureWorld.All;
            for (int i = 0; i < all.Count; i++) { Creature c = all[i]; if (c.data != data || !c.Engaged) continue; total++; if (c.serial < serial) before++; if (c != this && (c.Now == State.Chase || c.Now == State.Attack)) busy++; }
            order = before; orderOf = Mathf.Max(1, total); return busy < data.attackers;
        }

        private void ThinkRooted(float now)
        {
            if (data.attacks.Length == 0) return;
            if (Now == State.Hidden) { if (now >= calmUntil && PlayerGap < data.territory && (seen || PlayerGap < data.smell)) Surface(now); return; }
            if (aware >= 1f && now >= pauseUntil && !Stunned) { if (Now == State.Idle) { Go(State.Circle); Cry(now); } else attacker.TryStart(now, PlayerGap, seen); }
            if (Now == State.Circle && now - lastSeen > data.memory) Calm(0f);
        }

        // ---------- 숨기 ----------
        private void HoldHide() { if (body.Has(CreatureClip.Hide)) body.Play(CreatureClip.Hide, 0.2f, true); }

        /// <summary>숨는 동작을 하고 사라진다. 끝나면 next 상태로 돈다.</summary>
        private void Vanish(State next)
        {
            Go(next); if (data.stealth == Stealth.Still) { HoldHide(); return; } if (Buried || !body.Visible) return;
            vanishAt = Time.time + (body.Has(CreatureClip.Hide) ? body.Play(CreatureClip.Hide, 0.15f, true) * 0.95f : 0.4f);
        }

        /// <summary>튀어나온다. Emerge 동작에 묶인 공격이 있으면 그것으로 덮친다.</summary>
        private void Surface(float now)
        {
            vanishAt = 0f; Buried = false; surfacedAt = lastSeen = now; aware = 1f; body.Show(true); body.Solid(true); body.Release(); Fight(); if (data.stealth == Stealth.Burrow) Dust(8);
            CreatureWorld.Alert(this, data.callRadius, lastPos); if (attacker.StartClip(CreatureClip.Emerge)) return;
            pauseUntil = now + (body.Has(CreatureClip.Emerge) ? body.Play(CreatureClip.Emerge, 0.05f) * 0.8f : 0.1f);
        }

        private void Dust(int n)
        {
            if (WeaponFx.I == null) return; float r = data.radius;
            for (int i = 0; i < n; i++) WeaponFx.I.Puff(transform.position + new Vector3(Random.Range(-r, r), 0.1f, Random.Range(-r, r)), Vector3.up * Random.Range(0.4f, 2f), 0.6f + r * 0.5f, 1.1f, WeaponFx.Dust);
        }

        // ---------- 움직임 ----------
        private void Act(float now, float dt, PlayerHealth p, bool cheap)
        {
            Vector3 at = transform.position; bool live = p != null && !p.Dead; Vector3 target = live && now - lastSeen < KnowSeconds ? p.transform.position : lastPos, face = target - at;
            if (live && (Engaged && now - lastSeen < 3f || aware > 0.5f && seen)) body.Look(p.Eye); else body.LookAway();
            if (vanishAt > 0f && now >= vanishAt)
            {
                vanishAt = 0f; body.Show(false); body.Release(); if (data.stealth == Stealth.Burrow) { Buried = true; body.Solid(false); if (TryGetComponent(out StatusEffects s)) s.Clear(); Dust(6); }
            }
            if (Mover.Airborne) { Mover.Fall(dt); if (Now == State.Attack) attacker.Tick(dt, p); return; }
            if (Now == State.Attack) { if (Stunned) { attacker.Cancel(); body.Release(); Fight(); } else attacker.Tick(dt, p); body.Move(Mover.Speed, attacker.Diving); return; }
            if (data.Rooted) { body.Move(0f, false); return; }
            if (now < pauseUntil || now < vanishAt || Stunned) { Stay(dt, Engaged ? face : Vector3.zero, cheap); body.Move(Mover.Speed, false); return; }
            float walk = data.walkSpeed, run = data.runSpeed;
            switch (Now)
            {
                case State.Idle: if (data.flies) Orbit(dt, Home, 7f, walk, cheap); else Stay(dt, aware > 0.5f ? face : Vector3.zero, cheap); break;
                case State.Wander: if (data.flies) Orbit(dt, goal, 14f, walk, cheap); else Travel(dt, goal, walk, cheap); break;
                case State.Investigate:
                    if (arrived) Stay(dt, Quaternion.Euler(0f, Mathf.Sin(now * 0.9f + serial) * 70f, 0f) * face, cheap); // 둘레를 두리번거린다
                    else Travel(dt, data.flies ? lastPos + Vector3.up * (data.altitude * 0.6f) : lastPos, Mathf.Lerp(walk, run, 0.25f), cheap, 2.5f); break;
                case State.Warn: Stay(dt, face, cheap); break;
                case State.Chase: if (PlayerGap <= attacker.Reach * 0.6f) Stay(dt, face, cheap); else Travel(dt, data.flies ? target + Vector3.up * 1.2f : target, run, cheap, 0.1f); break;
                case State.Circle: Surround(now, dt, target, face, cheap); break;
                case State.Retreat:
                    Vector3 away = new Vector3(-face.x, 0f, -face.z); away = away.sqrMagnitude > 0.01f ? away.normalized : -Mover.Heading; Vector3 to = at + away * 12f; if (data.flies) to.y = Home.y + data.altitude + 2f; Travel(dt, to, run, cheap); break;
                case State.Hidden: if (data.stealth == Stealth.Cloak && (at - Home).sqrMagnitude > 25f) Travel(dt, Home, walk, cheap); else Stay(dt, Vector3.zero, cheap); break;
                case State.Stalk: // 땅속이면 바로 옆으로, 투명하면 등 뒤로
                    if (data.stealth == Stealth.Burrow) { Vector3 beside = new Vector3(-face.x, 0f, -face.z); beside = beside.sqrMagnitude > 0.01f ? beside.normalized : Mover.Heading; Travel(dt, target + beside * (data.radius + CreatureMover.PlayerRadius + BesideGap), run, cheap, 0.1f); if (Time.frameCount % 5 == 0) Dust(1); break; }
                    Travel(dt, live && PlayerGap > 3f ? target - p.transform.forward * 3f : target, Mathf.Lerp(walk, run, 0.5f), cheap, 0.1f);
                    if (Time.frameCount % 12 == 0 && WeaponFx.I != null) WeaponFx.I.Puff(body.Chest, Vector3.zero, 0.7f, 0.5f, new Color32(150, 170, 175, 26)); break; // 투명해도 아지랑이가 보인다
            }
            body.Move(Mover.Speed, false);
        }

        /// <summary>제자리에 선다(나는 것은 떠 있는다).</summary>
        internal void Stay(float dt, Vector3 face, bool cheap = false)
        {
            if (data.Rooted) return; if (data.flies) Mover.Fly(dt, transform.position, 0f, face, data.radius + 0.8f, cheap); else Mover.Walk(dt, Vector3.zero, face, cheap);
        }

        /// <summary>to로 간다. near 안이면 다 왔다. straight = 돌진.</summary>
        internal void Travel(float dt, Vector3 to, float speed, bool cheap, float near = 1.2f, bool straight = false)
        {
            if (data.Rooted) return; Vector3 v = to - transform.position; if (data.flies) { arrived |= v.magnitude < near + 2f; Mover.Fly(dt, to, speed, v, straight ? data.height * 0.5f + 0.2f : data.radius + 0.8f, cheap); return; }
            v.y = 0f; float d = v.magnitude; if (d < near || d < 0.01f) { arrived = true; Stay(dt, Vector3.zero, cheap); return; }
            Mover.Walk(dt, v / d * (straight ? speed : speed * Mathf.Clamp(d / 1.5f, 0.3f, 1f)), v, cheap, straight);
        }

        /// <summary>나는 것: 가운데를 두고 원을 그린다. 번호에 따라 도는 쪽이 다르다.</summary>
        private void Orbit(float dt, Vector3 center, float radius, float speed, bool cheap)
        {
            float way = (serial & 1) == 0 ? 1f : -1f; orbit += speed / radius * Mathf.Rad2Deg * dt * way; Vector3 to = center + Quaternion.Euler(0f, orbit + 25f * way, 0f) * Vector3.forward * radius; to.y = center.y + data.altitude + Mathf.Sin(Time.time * 0.4f + serial) * 0.8f;
            Mover.Fly(dt, to, speed * 1.15f, to - transform.position, data.altitude * 0.6f, cheap);
        }

        /// <summary>에워싸기: 저마다 다른 각도로 가서 천천히 돈다. 자리에 서면 노려본다. 빨리 나는 것은 멈추지 않고 돈다.</summary>
        private void Surround(float now, float dt, Vector3 target, Vector3 face, bool cheap)
        {
            if (data.flies && data.runSpeed > 6f) { Orbit(dt, target, data.ring, Mathf.Lerp(data.walkSpeed, data.runSpeed, 0.6f), cheap); return; }
            float here = Mathf.Atan2(-face.x, -face.z) * Mathf.Rad2Deg, slot = order * 360f / orderOf + now * 7f, by = here + (orderOf > 1 ? Mathf.Clamp(Mathf.DeltaAngle(here, slot), -45f, 45f) : (serial & 1) == 0 ? 12f : -12f);
            Vector3 to = target + Quaternion.Euler(0f, by, 0f) * Vector3.forward * (data.ring + data.length * 0.4f); if (data.flies) { to.y = target.y + data.altitude; Mover.Fly(dt, to, data.runSpeed, face, data.radius + 1f, cheap); return; }
            Vector3 v = to - transform.position; v.y = 0f; float d = v.magnitude; bool stand = (data.attackers <= 0 || !attacker.Close) && seen && PlayerGap > data.ring * 0.6f && PlayerGap < data.ring * 1.3f; // 쏘는 것은 거리만 맞으면 선다
            if (d < 1.2f + data.radius || stand) Stay(dt, face, cheap); else Mover.Walk(dt, v / d * (d > 5f ? data.runSpeed : Mathf.Lerp(data.walkSpeed, data.runSpeed, 0.3f)), face, cheap);
        }

        /// <summary>거닐 자리. 무리는 먼저 태어난 것을 따라다닌다.</summary>
        private Vector3 PickGoal()
        {
            Vector2 r = Random.insideUnitCircle; var all = CreatureWorld.All;
            if (Pack != 0) for (int i = 0; i < all.Count; i++) if (all[i].Pack == Pack && all[i].serial < serial) return all[i].goal + new Vector3(r.x, 0f, r.y) * (3f + data.length * 1.5f);
            return Home + new Vector3(r.x, 0f, r.y) * Mathf.Clamp(data.territory * 1.2f, 6f, 30f);
        }

        // ---------- CreatureAttacker가 부른다 ----------
        internal void AttackBegun() { Now = State.Attack; stateAt = Time.time; }
        internal void AttackDone() { if (Dead) return; body.Release(); Fight(); }
        internal void Stagger(float seconds) => pauseUntil = Time.time + seconds;
        /// <summary>스스로 터진다.</summary>
        public void Explode() { if (!Dead) Die(Vector3.up); }

        // ---------- 피해 ----------
        public void TakeDamage(in DamageInfo hit)
        {
            if (Dead || Buried || hit.amount <= 0f || hit.source != null && hit.source.TryGetComponent(out Creature other) && other.data.faction == data.faction) return;
            float m = data.Against(hit.type), now = Time.time; Vector3 from = new Vector3(-hit.direction.x, 0f, -hit.direction.z); bool direct = from.sqrMagnitude > 0.1f; // 불탐·중독은 방향이 위쪽이다
            bool front = direct && data.frontArmor > 0f && Vector3.Angle(from, Mover.Heading) < data.frontAngle; if (front) m *= 1f - data.frontArmor;
            else if (hit.type == DamageType.Pierce && body.head != null && (hit.point - body.head.position).sqrMagnitude < body.headRadius * body.headRadius) m *= data.headMultiplier;
            float amount = hit.amount * m; if (amount <= 0f) return; Health -= amount;
            if (ShowNumbers) { if (hurt > 0f && hurtType != hit.type) ShowHurt(); hurt += amount; hurtType = hit.type; hurtAt = hit.point; }
            if (direct && WeaponFx.I != null) WeaponFx.I.Puff(hit.point, -hit.direction * 0.8f + Vector3.up * 0.3f, 0.12f + Mathf.Min(0.35f, amount * 0.006f), 0.5f, front ? WeaponFx.Dust : data.blood);
            if (Health <= 0f) { Die(hit.direction); return; }

            if (direct) body.Flinch(hit.direction, Mathf.Clamp(amount / data.health * 5f, 0.1f, 1f));
            if (direct && amount > data.health * 0.14f && data.radius < 1.1f && now >= nextStagger && !Mover.Airborne && body.Has(CreatureClip.Hit)) // 크게 맞으면 하던 공격이 끊긴다
            { nextStagger = now + 2f; if (Now == State.Attack) { attacker.Cancel(); Fight(); } pauseUntil = now + Mathf.Min(body.Play(CreatureClip.Hit, 0.06f), 0.7f); }
            if (PlayerHealth.I == null || hit.source != PlayerHealth.I.gameObject || data.Rooted && data.attacks.Length == 0) return;
            sleepUntil = calmUntil = 0f; aware = 1f; provokedAt = lastSeen = now; lastPos = PlayerHealth.I.transform.position;
            if (Now == State.Chase || Now == State.Circle || Now == State.Attack || Now == State.Retreat) return;
            if (data.fleeBelow >= 1f) Go(State.Retreat); else if (Now == State.Hidden || Now == State.Stalk) Surface(now); else if (!data.Rooted) { CreatureWorld.Alert(this, data.callRadius, lastPos); Fight(); }
        }

        private void ShowHurt() { if (WeaponFx.I != null) WeaponFx.I.ShowNumber(hurtAt, hurt, hurtType); hurt = 0f; nextNumber = Time.time + 0.12f; }

        private void Die(Vector3 direction)
        {
            Now = State.Dead; Health = 0f; diedAt = Time.time; vanishAt = 0f; CreatureWorld.All.Remove(this); attacker.Cancel(); body.Show(true); body.LookAway(); body.Flinch(direction, 1f); body.Solid(false); body.Play(CreatureClip.Death, 0.1f, true);
            if (TryGetComponent(out StatusEffects s)) s.Clear(); if (data.flies) Mover.Plummet();
            burst = attacker.Bursts; Died?.Invoke(this); // 터지기는 다음 프레임에: 남의 폭발을 나눠 주는 중(Area의 목록을 도는 중)일 수 있다
        }

        /// <summary>죽은 뒤: 터질 것은 터지고, 나던 것은 떨어지고, 잠시 뒤 가라앉아 사라진다.</summary>
        private void Rot(float now, float dt)
        {
            if (burst) { burst = false; body.Show(false); attacker.BurstNow(); diedAt = now - CorpseSeconds; }
            if (Mover.Airborne) Mover.Fall(dt, data.centered ? data.height * 0.25f : 0f);
            float t = now - diedAt - CorpseSeconds; if (t <= 0f) return; transform.position += Vector3.down * (data.height / SinkSeconds * dt); if (t > SinkSeconds) Destroy(gameObject);
        }
    }
}
