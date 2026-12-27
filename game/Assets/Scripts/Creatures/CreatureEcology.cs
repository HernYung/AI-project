using RPG.Weapons;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>생물의 살림: 배고픔과 상처, 다른 종과의 관계(사냥·도망·싸움), 시체 먹기. 표는 CreatureData의 "생태"에 있다. 땅속과 투명한 종, 붙박이는 플레이어만 노린다.</summary>
    public partial class Creature : ICreatureTarget
    {
        private const float WoundedAt = 0.35f, HuntSeconds = 25f, CorpseLimit = 90f;
        private float nextLook, giveUpAt, hurtAtTime = float.NegativeInfinity, nextBite, eatenAt = float.NegativeInfinity;
        private Creature meal;

        // ---------- 남이 노릴 때 ----------
        public Vector3 Feet => transform.position - Vector3.up * (data.centered ? data.height * 0.5f : 0f);
        public Vector3 Center => body.Chest;
        public Vector3 Eye => body.Eye;
        public Vector3 Velocity => Mover.Heading * Mover.Speed;
        public float BodyRadius => data.radius;
        public float BodyHeight => data.height;
        public GameObject Thing => gameObject;
        public void Push(Vector3 velocity) { }

        /// <summary>노리거나 달아나고 있는 다른 생물. 없으면 플레이어를 상대한다.</summary>
        public Creature Rival { get; private set; }
        public ICreatureTarget Target => Rival != null ? (ICreatureTarget)Rival : PlayerHealth.I;
        /// <summary>0 = 배부름, 1 = 굶주림.</summary>
        public float Hunger { get; private set; }
        /// <summary>시체에 남은 먹을 것(초).</summary>
        public float Meat { get; private set; }
        /// <summary>시체에 남은 사이오닉(거점 에너지). 쓰러진 뒤 빠르게 흩어진다. 추출기로 빨아들인다.</summary>
        public float Psi { get; private set; }
        public float DrawPsi(float want) { float n = Mathf.Min(want, Psi); Psi -= n; if (Psi < 0.05f) Psi = 0f; return n; }
        private float FullPsi => Mathf.Clamp(data.health * 0.03f, 1.5f, 24f) * (data.faction == Faction.Hive ? 1.5f : data.id == "wild_crystalback" ? 2f : 1f);
        public bool Wounded => Health < data.health * WoundedAt;
        /// <summary>싸우거나 사냥하거나 먹는 중.</summary>
        public bool Busy => Engaged || Rival != null || Now == State.Feed || Now == State.Retreat;
        /// <summary>검사용: 닳지 않는다.</summary>
        public bool Immortal { get; set; }
        /// <summary>검사용.</summary>
        public void Starve(float hunger) => Hunger = hunger;

        /// <summary>다치면 느려진다.</summary>
        private float Vigor => Mathf.Lerp(0.6f, 1f, Health / data.health * 2f);
        /// <summary>배부른 사냥꾼은 건드리거나 바싹 다가오지 않으면 플레이어를 내버려 둔다.</summary>
        private bool Sated => data.faction == Faction.Wild && Hunger < 0.2f && data.prey.Length > 0;
        private float Sight => data.sight * (CreatureWorld.Night ? data.nightSight : 1f) * RPG.World.Weather.Sight; // 모래폭풍과 비에는 덜 보인다

        private Bond Toward(Creature o)
        {
            Bond b = data.Toward(o.data); return b == Bond.Ignore && data.huntsWounded && o.data != data && o.data.faction == Faction.Wild && o.data.radius < 2f && o.Wounded ? Bond.Prey : b;
        }

        /// <summary>둘레를 둘러본다: 지휘체, 천적, 먹이, 적, 시체. 생각 여러 번에 한 번.</summary>
        private void LookAround(float now)
        {
            if (now < nextLook) return; float gone = Random.Range(0.5f, 0.9f); nextLook = now + gone; Hunger = Mathf.Min(1f, Hunger + gone / Mathf.Max(1f, data.hungerSeconds));
            if (!Busy && now - hurtAtTime > 10f && Health < data.health) Health = Mathf.Min(data.health, Health + data.health * 0.015f * gone); // 쉬면 아문다
            if (Rival != null) { KeepRival(now); if (data.faction == Faction.Wild || Rival != null) return; }
            bool free = data.stealth == Stealth.None && !Engaged && Now != State.Retreat; if (!free && data.faction == Faction.Wild) return;
            var all = CreatureWorld.All; Vector3 at = transform.position; float best = float.PositiveInfinity, sight = Sight; Creature pick = null, chief = null; Bond how = Bond.Ignore;
            for (int i = 0; i < all.Count; i++)
            {
                Creature o = all[i]; if (o == this || o.Buried) continue; float d = (o.transform.position - at).sqrMagnitude;
                if (o.data.commands && o.data.faction == data.faction) { if (d < 3600f) chief = o; continue; }
                if (!free || !o.body.Visible || o.data.Rooted) continue; Bond b = Toward(o); if (b == Bond.Ignore || b == Bond.Fear && o.Now == State.Feed || b == Bond.Prey && Hunger < 0.5f || b != Bond.Fear && (Now == State.Feed || o.data.flies && !data.flies && !attacker.Far)) continue;
                float reach = sight * (b == Bond.Fear ? 0.35f : 0.6f), key = b == Bond.Fear ? d * 0.1f : d; if (d > reach * reach || key >= best) continue; best = key; pick = o; how = b;
            }
            commander = chief; if (!free) return;
            if (how == Bond.Prey && data.scent > 0f && aware < 1f) { Smell(at); if (meal != null) return; } // 가까운 시체가 산 먹이보다 쉽다. 먹느라 바쁜 천적은 두려워하지 않는다
            if (pick != null && Sees(pick.Center))
            {
                Rival = pick; giveUpAt = now + HuntSeconds; lastSeen = now; lastPos = pick.transform.position; meal = null; if (how == Bond.Fear || data.fleeBelow >= 1f) { Go(State.Retreat); return; }
                CreatureWorld.Tell(this, CreatureWorld.Sign.Hunt); CreatureWorld.Alert(this, data.callRadius * 0.6f, lastPos); Fight(); return;
            }
            if (data.scent > 0f && Hunger > 0.35f && Now != State.Feed && aware < 1f) Smell(at);
        }

        private void KeepRival(float now)
        {
            if (Rival.Dead) { Creature dead = Rival; Rival = null; if (Hunger > 0.15f && data.prey.Length > 0 && dead.Meat > 0f && Now != State.Retreat) { meal = dead; Go(State.Feed); } else Go(State.Idle); return; }
            bool player = aware >= 1f && PlayerGap < (data.faction == Faction.Hive ? 40f : Mathf.Min(data.territory, 12f)) && PlayerGap < Gap * (Now == State.Retreat ? 0.6f : 1.2f); if (!player && now < giveUpAt && Gap < data.sight * 1.2f && !Rival.Buried) return;
            Rival = null; Go(State.Idle); // 플레이어가 더 급하면 다음 생각에서 알아챈다
        }

        /// <summary>가장 가까운 시체를 찾아간다.</summary>
        private void Smell(Vector3 at)
        {
            var dead = CreatureWorld.Corpses; float best = data.scent * data.scent; meal = null;
            for (int i = 0; i < dead.Count; i++) { Creature c = dead[i]; if (c == null || c.Meat <= 0f || c.data == data) continue; float d = (c.transform.position - at).sqrMagnitude; if (d < best && (c.transform.position - Home).sqrMagnitude < data.leash * data.leash * 2.3f) { best = d; meal = c; } }
            if (meal != null) Go(State.Feed);
        }

        /// <summary>먹는 동안. 플레이어가 다가오면 먹이를 지킨다.</summary>
        private void ThinkFeed(float now, float t)
        {
            if (meal == null || meal.Meat <= 0f || Hunger <= 0.02f || t > 60f) { meal = null; Go(State.Idle); return; }
            if (aware >= 1f && PlayerGap < Mathf.Max(5f, data.territory * 0.5f)) { meal = null; provokedAt = now; if (data.fleeBelow >= 1f) Go(State.Retreat); else Fight(); }
        }

        private void ActFeed(float now, float dt, bool cheap)
        {
            if (meal == null) { Stay(dt, Vector3.zero, cheap); return; }
            Vector3 to = meal.transform.position - transform.position; float near = meal.data.radius + data.radius + 0.3f, high = to.y; to.y = 0f; bool there = to.magnitude < near + (data.flies ? 1.5f : 0.4f) && (!data.flies || high > -2f);
            if (!there) { if (data.flies) Mover.Fly(dt, meal.transform.position + Vector3.up * 0.8f, data.walkSpeed, to, 0.6f, cheap); else Travel(dt, meal.transform.position, data.runSpeed * 0.7f * Vigor, cheap, near); return; }
            if (data.flies) Mover.Fly(dt, transform.position, 0f, to, 0.6f, cheap); else Stay(dt, to, cheap); Hunger = Mathf.Max(0f, Hunger - dt / 14f); meal.Bitten(dt, now);
            if (now < nextBite) return; nextBite = now + Random.Range(1f, 1.8f); body.Play(CreatureClip.Attack1); if (WeaponFx.I != null) WeaponFx.I.Puff(meal.body.Chest, Random.onUnitSphere * 0.5f + Vector3.up * 0.4f, 0.2f, 0.5f, meal.data.blood);
        }

        private void Bitten(float seconds, float now) { Meat -= seconds; eatenAt = now; }

        /// <summary>플레이어가 아닌 생물이 때렸다.</summary>
        private void Struck(Creature by, float now)
        {
            if (data.Rooted || data.stealth != Stealth.None || by.Dead || Rival != null || Engaged && PlayerGap < 25f || Now == State.Attack) return;
            Rival = by; giveUpAt = now + HuntSeconds; lastSeen = now; lastPos = by.transform.position; meal = null; sleepUntil = 0f; if (data.fleeBelow >= 1f || Toward(by) == Bond.Fear) Go(State.Retreat); else Fight();
        }

        /// <summary>시체로 남는다.</summary>
        private void LayDown() { Psi = FullPsi; Meat = Mathf.Clamp(data.radius * 40f, 5f, 80f); if (!data.Rooted && !burst) CreatureWorld.Corpses.Add(this); }

        /// <summary>먹히는 동안은 더 오래 있고, 다 먹히면 바로 가라앉는다.</summary>
        private void Spoil(float now, float dt)
        {
            Psi *= Mathf.Exp(-0.0116f * dt); // 1분이면 절반
            if (Meat == float.NegativeInfinity) return; if (now - eatenAt < 2f && Meat > 0f && now - firstDied < CorpseLimit) diedAt += dt; if (Meat <= 0f) diedAt = Mathf.Min(diedAt, now - CorpseSeconds);
            if (now - diedAt >= CorpseSeconds) { Meat = float.NegativeInfinity; CreatureWorld.Corpses.Remove(this); }
        }
    }
}
