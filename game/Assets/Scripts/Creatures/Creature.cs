using System;
using RPG.Weapons;
using Unity.Profiling;
using RPG.Effects;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>
    /// 생물 하나: 감각 → 생각(상태 고르기) → 움직임. 몸은 CreatureBody, 발은 CreatureMover, 공격은 CreatureAttacker가 맡는다.
    /// 가까우면 매 프레임, 멀면 몇 프레임에 한 번 움직이고 드물게 생각한다. 아주 멀면 잔다. 도는 동안 할당하지 않는다.
    /// </summary>
    [RequireComponent(typeof(CreatureBody))]
    public partial class Creature : MonoBehaviour
    {
        /// <summary>쉬기, 거닐기, 살피기, 경고, 쫓기, 에워싸기, 공격, 달아나기, 숨어 있기, 숨어서 다가가기, 먹기, 죽음.</summary>
        public enum State { Idle, Wander, Investigate, Warn, Chase, Circle, Attack, Retreat, Hidden, Stalk, Feed, Dead }

        public CreatureData data;
        public CreatureBody body;

        private const float NearRange = 60f, FarRange = 140f, SleepRange = 280f, KnowSeconds = 1.5f, SinkSeconds = 3f, BesideGap = 1.05f;
        /// <summary>시험장: 피해 숫자를 띄운다.</summary>
        public static bool ShowNumbers { get; set; }
        /// <summary>주검이 남아 있는 시간(초).</summary>
        public static float CorpseSeconds { get; set; } = 40f;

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
        /// <summary>지금 마음에 둔 플레이어. 혼자 할 때는 늘 그 한 사람이다.</summary>
        public PlayerHealth Prey { get; private set; }
        /// <summary>몸 겉에서 지금 상대(플레이어나 다른 생물)까지의 거리.</summary>
        public float Gap { get; private set; } = float.PositiveInfinity;
        public CreatureMover Mover { get; private set; }
        /// <summary>죽었을 때 한 번.</summary>
        public event Action<Creature> Died;

        private static readonly ProfilerMarker Thinking = new ProfilerMarker("Creature.Think"), Acting = new ProfilerMarker("Creature.Act");
        private CreatureAttacker attacker;
        private StatusEffects status;
        private int serial, order, orderOf = 1;
        private float stateAt, nextThink, lastThink, pending, sleepUntil, pauseUntil, vanishAt, surfacedAt;
        private float aware, lastSeen = float.NegativeInfinity, provokedAt = float.NegativeInfinity, calmUntil, nextCry, nextStagger, nextFlee, restFor, waited, orbit, diedAt, firstDied, warnFor, hurt, nextNumber;
        private DamageType hurtType;
        private Vector3 lastPos, goal, hurtAt;
        private bool seen, arrived, burst, pooled;
        private static int serials;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { ShowNumbers = false; CorpseSeconds = 40f; serials = 0; }

        private void Awake()
        {
            serial = serials++; Prey = PlayerHealth.Nearest(transform.position); Health = FullHealth = data.health * RPG.Coop.Party.Health; Mover = new CreatureMover(transform, data) { Dry = !data.flies }; attacker = new CreatureAttacker(this); body.Prepare(data); MapWounds();
            if (data.faction == Faction.Hive && !data.ownSkin) SurfaceFx.Dress(body.skins, SurfaceFx.Look.Hive); if (!data.flies && !data.Rooted && data.radius > 0.45f) FootDust.On(gameObject, Mathf.Max(0.7f, data.length * 0.5f), data.radius * 0.5f, Mathf.Clamp(data.radius * 2f, 1.5f, 3f)); // 군체 겉모습, 큰 몸의 발먼지
            Settle(transform.position, 0); orbit = Random.Range(0f, 360f); Hunger = Random.Range(0.4f, 0.75f); lastThink = Time.time; nextThink = Time.time + Random.value * 0.3f;
            if (data.stealth == Stealth.None) { Go(State.Idle); return; }
            Go(State.Hidden); if (data.stealth == Stealth.Still) { HoldHide(); return; }
            body.Show(false, data.stealth == Stealth.Cloak); if (data.stealth == Stealth.Burrow) { Buried = true; body.Solid(false); }
        }

        private void OnEnable() { if (!Dead) CreatureWorld.All.Add(this); }
        private void OnDisable() { CreatureWorld.All.Remove(this); CreatureWorld.Corpses.Remove(this); }

        /// <summary>집(돌아올 자리)과 무리 번호.</summary>
        public void Settle(Vector3 home, int pack) { Home = goal = home; Pack = pack; }

        /// <summary>검사와 연출: 남은 체력을 낮춘다.</summary>
        public void Weaken(float to) => Health = Mathf.Min(Health, to);

        /// <summary>전기를 잘 견디는 큰 것은 마비되지 않는다.</summary>
        private bool Stunned => data.shock > 0.35f && (status != null || TryGetComponent(out status)) && status.Has(StatusKind.Stunned);

        // ---------- 돌기 ----------
        private void Update()
        {
            float now = Time.time; if (hurt > 0f && now >= nextNumber) ShowHurt(); if (Dead) { Rot(now, Time.deltaTime); return; } Bleed(now); if (Dead) return;
            if (now < sleepUntil) return;
            if (Puppet) { Follow(now, Time.deltaTime); return; } Prey = PlayerHealth.Nearest(transform.position, Prey); PlayerHealth p = Prey; float far = p != null ? Vector3.Distance(transform.position, p.transform.position) : 100f;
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
            aware = 0f; Rival = null; springAt = watched = 0f; provokedAt = float.NegativeInfinity; calmUntil = Time.time + ignore; if (data.stealth != Stealth.None) Vanish(State.Hidden); else Go(data.Rooted ? State.Idle : State.Wander);
        }

        // ---------- 감각 ----------
        private void Sense(float now, PlayerHealth p)
        {
            float dt = now - lastThink, sight = Sight; bool sees = false; seen = false; if (PlayerGap < 60f && !CreatureCodex.Has(data, CreatureCodex.Note.Seen)) Spotted(p);
            if (Rival != null) { seen = Gap < sight && Sees(Rival.Center); if (seen || Gap < 3f) { lastSeen = now; lastPos = Rival.transform.position; } } if (now < calmUntil) return;
            float d = Vector3.Distance(body.Eye, p.Center); bool feel = PlayerGap < data.smell;
            if (!Buried && d < sight)
            {
                Vector3 to = p.Center - body.Eye; to.y = 0f; if (Engaged || d < 3f || Vector3.Angle(Mover.Heading, to) < data.sightAngle * 0.5f) sees = Sees(p.Eye) || Sees(p.Center);
            }
            Vector3 v = p.Velocity; v.y = 0f; float steps = Mathf.Clamp01(v.magnitude / 7.5f); // 발소리: 걸으면 들릴락 말락, 뛰면 멀리서도 안다
            if (steps > 0.3f && PlayerGap < data.hearing * RPG.World.Weather.Hearing * 0.16f * steps) feel |= Buried || PlayerGap < data.smell * 2f;
            if (sees || feel) { aware = Mathf.Min(1f, aware + Mathf.Max(feel ? 1.2f : 0f, sees ? Mathf.Lerp(4f, 0.8f, d / sight) : 0f) * dt); if (Rival == null) { lastSeen = now; lastPos = p.transform.position; } } // 멀리서는 1초 넘게 봐야 알아챈다
            else if (!Engaged || Rival != null) aware = Mathf.Max(0f, aware - 0.12f * dt); if (Rival == null) seen = sees;
        }

        /// <summary>플레이어가 나를 보았는가(내가 플레이어를 보는지와 상관없다). 숨은 것은 세지 않는다.</summary>
        private void Spotted(PlayerHealth p)
        {
            if (Buried || !body.Visible || Now == State.Hidden || Vector3.Dot(p.Looking, (body.Chest - p.Eye).normalized) <= 0.85f || !Sees(p.Eye)) return; CreatureCodex.Add(data, CreatureCodex.Note.Seen);
            if (data.temper != Temper.Docile || data.Rooted || data.flies || Engaged || Now == State.Retreat) return; // 처음 본 순한 짐승은 고개를 들어 이쪽을 보며 옆으로 걷는다: 바위가 아니라 산 것으로 보인다
            sleepUntil = 0f; regardUntil = Time.time + 7f; Go(State.Wander); Vector3 across = Vector3.Cross(Vector3.up, transform.position - p.transform.position); across.y = 0f; across = across.normalized * 9f; Vector3 a = transform.position + across, b = transform.position - across; goal = (a - Home).sqrMagnitude < (b - Home).sqrMagnitude ? a : b;
        }

        private bool Sees(Vector3 at)
        {
            Vector3 eye = body.Eye; if (AreaZones.I != null && AreaZones.I.Blocks(eye, at)) return false; // 연막
            return !Physics.Linecast(eye, at, out RaycastHit hit, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) || CreatureWorld.IsPlayer(hit.collider) || hit.collider.transform.IsChildOf(transform);
        }

        /// <summary>소리를 들었다. 크기 1이 data.hearing까지 들린다.</summary>
        public void Hear(Vector3 at, float loudness)
        {
            if (Dead || Engaged || Now == State.Retreat || loudness <= 0f) return; float d = Vector3.Distance(at, transform.position), reach = data.hearing * RPG.World.Weather.Hearing * loudness; if (d > reach) return;
            sleepUntil = 0f; if (data.Rooted) { aware = Mathf.Max(aware, 0.6f); return; }
            lastPos = at + new Vector3(Random.Range(-0.12f, 0.12f), 0f, Random.Range(-0.12f, 0.12f)) * d;
            if (Now == State.Hidden) { if (d < reach * 0.35f) aware = Mathf.Max(aware, 0.7f); return; }
            if (data.temper == Temper.Docile) { if (d < reach * 0.4f && loudness > 0.3f) Go(State.Retreat); return; } // 순한 것은 가까운 총소리에 자리를 뜬다
            aware = Mathf.Max(aware, 0.35f); Go(State.Investigate);
        }

        private float calledUntil;
        /// <summary>공명에 불려 왔다: 그동안은 제 영역만 지키는 것도, 눈에서 놓친 것도 사람을 찾아온다.</summary>
        public void Summon(Vector3 at, float seconds) { calledUntil = Time.time + seconds; provokedAt = Time.time; Rally(at); }

        /// <summary>싸우지 않을 때 이 자리로 걸어간다(진군). 가는 길에 사람을 보면 여느 때처럼 덤빈다.</summary>
        public void March(Vector3 to) { if (Dead || Engaged || Now == State.Retreat || data.Rooted) return; sleepUntil = 0f; Home = lastPos = to; if (Now != State.Investigate) Go(State.Investigate); stateAt = Time.time; waited = 0f; arrived = false; }

        /// <summary>동료가 알려 줬다. 싸움에 나서면 true.</summary>
        public bool Rally(Vector3 at, Creature foe = null)
        {
            if (Dead || Engaged || Now == State.Retreat || data.temper == Temper.Docile || data.fleeBelow >= 1f || data.Rooted && data.attacks.Length == 0) return false;
            if (foe != null) // 동료의 사냥을 거든다
            {
                if (foe.Dead || data.Rooted || data.stealth != Stealth.None || Rival != null) return false; Bond b = Toward(foe); if (b == Bond.Ignore || b == Bond.Fear) return false;
                sleepUntil = 0f; Rival = foe; giveUpAt = Time.time + HuntSeconds; lastSeen = Time.time; lastPos = at; Fight(); return true;
            }
            sleepUntil = calmUntil = 0f; aware = 1f; lastSeen = Time.time; lastPos = at; if (data.Rooted) return false;
            if (data.stealth == Stealth.Burrow || data.stealth == Stealth.Cloak) Go(State.Stalk); else Fight(); return true;
        }

        // ---------- 생각 ----------
        private void Think(float now, PlayerHealth p)
        {
            bool live = p != null && !p.Dead; PlayerGap = live ? Mover.Gap(p.transform.position) : float.PositiveInfinity; float dt = now - lastThink;
            if (Rival == null && !ReferenceEquals(Rival, null)) { Rival = null; if (Engaged || Now == State.Retreat) { attacker.Cancel(); body.Release(); Go(State.Idle); } } // 상대가 사라졌다
            Gap = Rival != null ? Mover.Gap(Rival) : PlayerGap;
            if (live) Sense(now, p); else { seen = false; aware = 0f; if (Engaged && Rival == null) { attacker.Cancel(); body.Release(); Calm(2f); } }
            if (live && now < calledUntil && Rival == null) { lastSeen = provokedAt = now; lastPos = p.transform.position; aware = 1f; }
            if (data.Rooted) { if (Now != State.Attack) ThinkRooted(now); return; }
            if (Now != State.Attack) { LookAround(now); Gap = Rival != null ? Mover.Gap(Rival) : PlayerGap; } Mover.Separate(this); if (Now == State.Attack || now < vanishAt) return; float t = now - stateAt;
            switch (Now)
            {
                case State.Idle: case State.Wander:
                    if (aware >= 1f && Notice(now)) break; if (Now == State.Idle ? t > restFor : t > 25f || arrived) Go(Now == State.Idle ? State.Wander : State.Idle); break;
                case State.Investigate:
                    if (aware >= 1f && Notice(now)) break; if (arrived) waited += dt; if (waited > 4f || t > 22f) Calm(0f); break;
                case State.Warn:
                    if (Provoked(now)) Fight(); else if (PlayerGap > data.territory * 1.35f || now - lastSeen > 4f) Calm(1f);
                    else { warnFor += dt; if (warnFor > data.warnSeconds || PlayerGap < data.territory * 0.25f) { provokedAt = now; Fight(); } } break;
                case State.Chase: case State.Circle: if (Meek && Rival == null && PlayerGap > Cornered * 2.4f) Bolt(); else ThinkFight(now, t); break; // 순한 것은 한 번 들이받고 떨어지면 떠난다
                case State.Feed: ThinkFeed(now, t); break;
                case State.Retreat:
                    if (t > 4f && Gap > (Rival != null ? 20f : 35f) || t > 14f) Calm(Rival != null ? 0f : 4f); else if (Gap < 1.5f && t > 1f && data.fleeBelow < 1f) attacker.TryStart(now, Gap, seen); break; // 몰리면 덤빈다
                case State.Hidden:
                    if (now < calmUntil || !live || PlayerGap > data.territory * (aware >= 0.6f ? 2f : 1f)) break;
                    lastSeen = now; lastPos = p.transform.position; if (data.stealth == Stealth.Still) Surface(now); else Go(State.Stalk); break;
                case State.Stalk:
                    if (now - lastSeen > data.memory || TooFar) Calm(3f); else if (!Buried && body.Visible) Vanish(State.Stalk); else if (data.stealth == Stealth.Cloak) ThinkAmbush(now); else if (PlayerGap > 0.75f && PlayerGap < 1.35f) Surface(now); break; // 바로 밑에서 솟으면 눈이 몸속에 들어가 쏠 수 없다
            }
        }

        private bool Provoked(float now) => now - provokedAt < 20f;
        private bool TooFar { get { if (Time.time < calledUntil) return false; float far = data.leash * (Hunger > 0.7f ? 1.3f : 1f); return (transform.position - Home).sqrMagnitude > far * far && Gap > 8f; } } // 굶주리면 더 멀리까지 쫓는다

        /// <summary>플레이어를 알아챘다. 성격대로 한다. 상태를 바꿨으면 true.</summary>
        private bool Notice(float now)
        {
            if (!Provoked(now) && data.faction == Faction.Wild && (PlayerGap > 6f && CreatureLand.Safe(Prey.transform.position) || Sated && PlayerGap > 7f)) return false;
            if (data.temper == Temper.Docile || data.temper == Temper.Territorial)
            {
                if (data.fleeBelow >= 1f) { if (PlayerGap > data.territory) return false; Go(State.Retreat); return true; }
                if (Provoked(now)) { if (Meek && PlayerGap > Cornered) Bolt(); else Fight(); return true; } // 달아났다가 되돌아와 덤비지 않는다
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
            if (now - lastSeen > data.memory) { if (Rival != null) { Rival = null; Go(State.Idle); return; } aware = 0.5f; Go(State.Investigate); return; }
            if (data.fleeBelow > 0f && Health < data.health * data.fleeBelow * (Hunger > 0.8f ? 0.5f : 1f) && now >= nextFlee) { nextFlee = now + 40f; Go(State.Retreat); return; }
            if (TooFar || (data.temper == Temper.Docile || data.temper == Temper.Territorial) && !Provoked(now) && Rival == null && PlayerGap > data.territory * 1.5f) { Calm(6f); return; }
            if (now < pauseUntil || Stunned || Mover.Airborne) return;
            if (data.breaks && Mover.Wall != null && CreaturePaths.CanBreak(Mover.Wall) && attacker.Breach(Mover.Wall, now)) { CreatureWorld.Tell(this, CreatureWorld.Sign.Breach); return; }
            bool turn = Commanded(now, MyTurn()); Plan(now); if (now < pauseUntil) return;
            if ((!data.covers || Rival != null || FireTurn && !Flanking || PlayerGap < 4f) && attacker.TryStart(now, Gap, seen, Now == State.Chase || turn || Gap < 2f)) return;
            if (data.stealth == Stealth.Burrow && now - surfacedAt > 7f && PlayerGap > 1.5f || data.stealth == Stealth.Cloak && now - surfacedAt > 9f) { Go(State.Stalk); return; }
            if (data.ring <= 0f || !attacker.Close) return;
            if (Now == State.Chase) { if (t > (Shaken ? 12f : 5f)) Go(State.Circle); } else if (turn && t > 1.2f + serial % 5 * 0.4f) Go(State.Chase);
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
            Vector3 at = transform.position; bool live = p != null && !p.Dead; ICreatureTarget foe = Target; Vector3 target = foe != null && !foe.Dead && now - lastSeen < KnowSeconds ? foe.Feet : lastPos, face = target - at;
            if (Rival != null) body.Look(Rival.Eye); else if (live && (now < regardUntil || Engaged && now - lastSeen < 3f || aware > 0.5f && seen)) body.Look(p.Eye); else body.LookAway();
            if (vanishAt > 0f && now >= vanishAt)
            {
                vanishAt = 0f; body.Show(false, data.stealth == Stealth.Cloak); body.Release(); if (data.stealth == Stealth.Burrow) { Buried = true; body.Solid(false); if (TryGetComponent(out StatusEffects s)) s.Clear(); Dust(6); }
            }
            body.LooseFeet(Mover.Airborne || cheap); if (Mover.Airborne) { Mover.Fall(dt); if (Now == State.Attack) attacker.Tick(dt, foe); return; }
            if (Now == State.Attack) { if (Stunned) { attacker.Cancel(); body.Release(); Fight(); } else attacker.Tick(dt, foe); body.Move(Mover.Speed, attacker.Diving); return; }
            if (data.Rooted) { body.Move(0f, false); return; }
            if (now < pauseUntil || now < vanishAt || Stunned) { Stay(dt, Engaged ? face : Vector3.zero, cheap); body.Move(Mover.Speed, false); return; }
            float walk = data.walkSpeed, run = data.runSpeed * Vigor * Haste;
            switch (Now)
            {
                case State.Idle: if (data.flies) Orbit(dt, Home, 7f, walk, cheap); else Stay(dt, aware > 0.5f ? face : Vector3.zero, cheap); break;
                case State.Wander: if (data.flies) Orbit(dt, goal, 14f, walk, cheap); else Travel(dt, goal, walk, cheap); break;
                case State.Investigate:
                    if (arrived) Stay(dt, Quaternion.Euler(0f, Mathf.Sin(now * 0.9f + serial) * 70f, 0f) * face, cheap); // 둘레를 두리번거린다
                    else if (!data.flies && live && (lastPos - p.transform.position).sqrMagnitude < 150f && Path(dt, run * 0.4f, cheap)) { }
                    else Travel(dt, data.flies ? lastPos + Vector3.up * (data.altitude * 0.6f) : lastPos, Mathf.Lerp(walk, run, 0.25f), cheap, 2.5f); break;
                case State.Warn: Stay(dt, face, cheap); break;
                case State.Feed: ActFeed(now, dt, cheap); break;
                case State.Chase: if (Gap <= attacker.Reach * 0.6f) Stay(dt, face, cheap); else if (data.flies || !Path(dt, run, cheap)) Travel(dt, data.flies ? target + Vector3.up * 1.2f : target, run, cheap, 0.1f); break;
                case State.Circle: if (data.covers && Skirmish(dt, target, face, cheap) || !seen && !data.flies && Path(dt, run, cheap)) break; Surround(now, dt, target, face, cheap); break;
                case State.Retreat:
                    Vector3 away = new Vector3(-face.x, 0f, -face.z); away = away.sqrMagnitude > 0.01f ? away.normalized : -Mover.Heading; Vector3 to = at + away * 12f; if (data.flies) to.y = Home.y + data.altitude + 2f; Travel(dt, to, run, cheap); break;
                case State.Hidden: if (data.stealth == Stealth.Cloak && (at - Home).sqrMagnitude > 25f) Travel(dt, Home, walk, cheap); else Stay(dt, Vector3.zero, cheap); break;
                case State.Stalk: // 땅속이면 바로 옆으로, 투명하면 등 뒤로
                    if (data.stealth == Stealth.Burrow) { Vector3 beside = new Vector3(-face.x, 0f, -face.z); beside = beside.sqrMagnitude > 0.01f ? beside.normalized : Mover.Heading; Travel(dt, target + beside * (data.radius + CreatureMover.PlayerRadius + BesideGap), run, cheap, 0.1f); if (Time.frameCount % 5 == 0) Dust(1); break; }
                    if (Frozen(dt, p, face)) { Stay(dt, face, cheap); break; } if (!seen && Path(dt, run * 0.6f, cheap)) break;
                    Travel(dt, live && PlayerGap > 3f ? target - p.transform.forward * 3f : target, Mathf.Lerp(walk, run, 0.5f), cheap, 0.1f);
                    break; // 투명해도 몸 뒤 풍경이 휘어 보인다(SurfaceFx.Cloak)
            }
            body.Move(Mover.Speed, false);
        }

        /// <summary>플레이어에게 돌아가는 길이 있으면 한 걸음 간다. 곧장 가면 되면 false.</summary>
        private bool Path(float dt, float speed, bool cheap)
        {
            if (Rival != null || Buried || !CreaturePaths.Way(transform.position, data, Prey, out Vector3 to)) return false; to -= transform.position; to.y = 0f; Mover.Walk(dt, to.normalized * speed, to, cheap, false, true); return true;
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
            Vector3 to = Home; for (int i = 0; i < 4; i++) { to = Home + new Vector3(r.x, 0f, r.y) * Mathf.Clamp(data.territory * 1.2f, 6f, 30f); if (!CreatureLand.Deep(to) && !CreatureLand.Safe(to)) break; r = Random.insideUnitCircle; } return to;
        }

        // ---------- CreatureAttacker가 부른다 ----------
        internal void AttackBegun() { Now = State.Attack; stateAt = Time.time; }
        internal void AttackDone() { if (Dead) return; body.Release(); Fight(); }
        internal void Stagger(float seconds) => pauseUntil = Time.time + seconds;
        /// <summary>스스로 터진다.</summary>
        public void Explode() { if (!Dead) Die(Vector3.up); }

        // ---------- 피해 ----------
        /// <summary>이 컴퓨터의 사람이 맞혔는가. 명중 표시는 그 사람에게만 보인다.</summary>
        private static bool Own(in DamageInfo hit) => PlayerHealth.I != null && PlayerHealth.Of(hit.source) == PlayerHealth.I;
        public void TakeDamage(in DamageInfo hit)
        {
            if (Dead || Buried || Immortal || hit.amount <= 0f) return; if (Puppet) { Forward(hit); return; } Creature by = null; if (hit.source != null) hit.source.TryGetComponent(out by);
            if (by != null && by.data.faction == data.faction && by.Rival != this && Rival != by) return; // 같은 갈래는 서로 노릴 때만 다친다
            PlayerHealth shooter = PlayerHealth.Of(hit.source); bool mine = shooter != null; if (mine && !shooter.Dead) Prey = shooter; // 쏜 사람에게 돌아선다
            float m = data.Against(hit.type), now = Time.time; Vector3 from = new Vector3(-hit.direction.x, 0f, -hit.direction.z); bool direct = from.sqrMagnitude > 0.1f; // 불탐·중독은 방향이 위쪽이다
            bool front = direct && Armored(from); m *= Bare; if (front) m *= 1f - data.frontArmor;
            else if (hit.type == DamageType.Pierce && body.head != null && (hit.point - body.head.position).sqrMagnitude < body.headRadius * body.headRadius) { m *= data.headMultiplier; if (mine && data.headMultiplier > 1.2f) CreatureCodex.Add(data, CreatureCodex.Note.WeakHead); }
            if (mine && data.Against(hit.type) >= 1.25f) CreatureCodex.Add(data, CreatureCodex.Note.Weakness, hit.type);
            float amount = hit.amount * m; if (amount <= 0f) return; if (Boss != null) amount = Mathf.Clamp(Health - Boss.Floor, 0f, amount); Health -= amount; hurtAtTime = now;
            if (ShowNumbers) { if (hurt > 0f && hurtType != hit.type) ShowHurt(); hurt += amount; hurtType = hit.type; hurtAt = hit.point; }
            if (direct && (hit.type == DamageType.Pierce || hit.type == DamageType.Blast)) Fx.Wound(hit.point, -hit.direction.normalized, front || data.faction == Faction.Hive, Mathf.Clamp(0.5f + amount * 0.012f, 0.5f, 1.8f), ((Color)data.blood).linear); // 앞 갑옷이나 군체는 껍질 조각이 튄다
            if (Health <= 0f) { if (mine) CreatureCodex.Add(data, CreatureCodex.Note.Killed); if (Own(hit)) HitFeedback.Tell(HitKind.Kill, data.radius); Die(hit.direction); return; } if (direct && (hit.type == DamageType.Pierce || hit.type == DamageType.Blast) && Own(hit)) HitFeedback.Tell(front ? HitKind.Bounce : HitKind.Flesh);
            Molt(now);

            if (direct) body.Flinch(hit.direction, Mathf.Clamp(amount / data.health * 5f, 0.1f, 1f));
            if (direct && amount > data.health * 0.14f && data.radius < 1.1f && now >= nextStagger && !Mover.Airborne && body.Has(CreatureClip.Hit)) // 크게 맞으면 하던 공격이 끊긴다
            { nextStagger = now + 2f; if (Now == State.Attack) { attacker.Cancel(); Fight(); } pauseUntil = now + Mathf.Min(body.Play(CreatureClip.Hit, 0.06f), 0.7f); }
            if (by != null) { Struck(by, now); return; } Provoke(mine, now);
        }

        /// <summary>맞고 나서 할 일을 정한다: 쏜 쪽을 알아채고 덤비거나 달아난다.</summary>
        private void Provoke(bool mine, float now)
        {
            if (mine && Rival != null) { Rival = null; if (Now == State.Attack) { attacker.Cancel(); body.Release(); } Go(State.Idle); }
            if (!mine || data.Rooted && data.attacks.Length == 0) return;
            sleepUntil = calmUntil = 0f; aware = 1f; provokedAt = lastSeen = now; lastPos = Prey.transform.position;
            if (data.temper == Temper.Docile && !data.Rooted && Now != State.Attack && Now != State.Retreat && PlayerGap > Cornered) { Bolt(); return; } // 순한 것은 맞으면 달아난다. 코앞까지 몰렸을 때만 들이받는다
            if (Now == State.Chase || Now == State.Circle || Now == State.Attack || Now == State.Retreat) return;
            if (data.fleeBelow >= 1f) Go(State.Retreat); else if (Now == State.Hidden || Now == State.Stalk) Surface(now); else if (!data.Rooted) { CreatureWorld.Alert(this, data.callRadius, lastPos); Fight(); }
        }

        private bool Meek => data.temper == Temper.Docile && !data.Rooted; private const float Cornered = 5f; private float regardUntil;
        /// <summary>달아난다. 같은 무리도 함께 뛴다.</summary>
        private void Bolt()
        {
            attacker.Cancel(); body.Release(); Go(State.Retreat); if (Pack == 0) return;
            foreach (Creature c in CreatureWorld.All) { if (c == this || c.Pack != Pack || c.data != data || c.Dead || c.Engaged || c.Now == State.Retreat) continue; c.sleepUntil = 0f; c.lastSeen = lastSeen; c.lastPos = lastPos; c.Go(State.Retreat); }
        }

        private void ShowHurt() { if (WeaponFx.I != null) WeaponFx.I.ShowNumber(hurtAt, hurt, hurtType); hurt = 0f; nextNumber = Time.time + 0.12f; }

        /// <summary>쓰러진 쪽.</summary>
        internal Vector3 Fell { get; private set; }
        private void Die(Vector3 direction)
        {
            Fell = direction;            Now = State.Dead; Health = 0f; diedAt = firstDied = Time.time; Rival = null; vanishAt = 0f; CreatureWorld.All.Remove(this); attacker.Cancel(); body.Show(true); body.LookAway(); body.Flinch(direction, 1f); body.Solid(false); body.Play(CreatureClip.Death, 0.1f, true);
            if (TryGetComponent(out StatusEffects s)) s.Clear(); if (data.flies) Mover.Plummet(data.Lie, data.deathFall);
            burst = attacker.Bursts; LayDown(); if (data.commands) LoseCommand(); Died?.Invoke(this); // 터지기는 다음 프레임에: 남의 폭발을 나눠 주는 중(Area의 목록을 도는 중)일 수 있다
        }

        /// <summary>쓰러지는 동안 먼저 누운 몸과 겹치면 옆으로 미끄러져 비켜 눕는다. 벽이나 큰 턱이 있으면 그대로 둔다.</summary>
        private void Aside(float dt)
        {
            Vector3 at = transform.position, push = Vector3.zero;
            foreach (Creature c in CreatureWorld.Corpses)
            {
                if (c == null || c == this || c.firstDied > firstDied || c.data == null) continue; Vector3 d = at - c.transform.position; if (Mathf.Abs(d.y) > 1.5f) continue; d.y = 0f; float gap = d.magnitude, need = (data.length + c.data.length) * 0.36f; if (gap >= need) continue;
                push += (gap > 0.05f ? d / gap : transform.right) * (need - gap);
            }
            if (push.sqrMagnitude < 0.0004f) return; push = Vector3.ClampMagnitude(push, 2.4f * dt); Vector3 to = at + push; if (Physics.Raycast(at + Vector3.up * 0.4f, push.normalized, data.radius + push.magnitude, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) return;
            if (!CreatureWorld.Ground(at, 0.6f, 1f, out RaycastHit was) || !CreatureWorld.Ground(to, 0.6f, 1f, out RaycastHit g)) return; to.y = at.y + g.point.y - was.point.y; transform.position = to;
        }

        /// <summary>죽은 뒤: 터질 것은 터지고, 나던 것은 떨어지고, 잠시 뒤 가라앉아 사라진다.</summary>
        private void Rot(float now, float dt)
        {
            if (burst) { burst = false; body.Show(false); attacker.BurstNow(); diedAt = now - CorpseSeconds; }
            if (Mover.Airborne) Mover.Fall(dt, data.Lie);
            if (!Mover.Airborne && !data.Rooted && now - firstDied < 1f) Aside(dt);
            Spoil(now, dt); if (!pooled && !Mover.Airborne && now - diedAt > 1.2f && now - diedAt < CorpseSeconds) { pooled = true; if (CreatureWorld.Ground(transform.position, 0.5f, 1.5f, out RaycastHit g)) Fx.BloodPool(g.point, Mathf.Clamp(data.radius * 1.3f, 0.2f, 2.5f), ((Color)data.blood).linear); }
            float t = now - diedAt - CorpseSeconds; if (t <= 0f) return; if (body.Visible) SurfaceFx.On(gameObject, body.skins).Rot(t / SinkSeconds, ((Color)data.blood).linear); transform.position += Vector3.down * (data.height * 0.2f / SinkSeconds * dt); if (t > SinkSeconds) Destroy(gameObject); // 삭으며 조금만 내려앉는다
        }
    }
}
