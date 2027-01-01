using RPG.Weapons;
using RPG.Effects;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>생물의 공격: 고르기, 예비 동작, 맞는 순간, 쉬는 시간. Creature가 공격 상태일 때 프레임마다 Tick을 부른다. 할당하지 않는다.</summary>
    public sealed class CreatureAttacker
    {
        private const float WallPower = 5f;
        private readonly Creature self;
        private readonly CreatureData d;
        private readonly float[] ready;
        private readonly int burst = -1;
        private int index = -1, fired;
        private float clock, length, nextAny, closeAt;
        private bool struck, loosed;
        private Vector3 rush;
        private Collider wall;

        /// <summary>가까이 가야 하는 공격의 닿는 거리. 없으면 가장 먼 공격의 거리.</summary>
        public float Reach { get; }
        /// <summary>몸으로 덤비는 공격이 있는가(없으면 거리를 두고 쏘기만 한다).</summary>
        public bool Close { get; }
        /// <summary>멀리서 다치게 할 수 있는가.</summary>
        public bool Far { get; }
        public bool Bursts => burst >= 0;
        public bool Diving => index >= 0 && loosed && d.flies && d.attacks[index].kind == AttackKind.Charge;

        public CreatureAttacker(Creature c)
        {
            self = c; d = c.data; ready = new float[d.attacks.Length]; float near = float.PositiveInfinity, far = 1f;
            for (int i = 0; i < d.attacks.Length; i++)
            {
                CreatureAttack a = d.attacks[i]; if (a.kind == AttackKind.Burst) burst = i; if (a.kind == AttackKind.Shoot || a.kind == AttackKind.Spit) Far = true; if (a.kind != AttackKind.Call) far = Mathf.Max(far, a.range); if (a.Ranged) continue;
                Close = true; if (a.minRange <= 0f) near = Mathf.Min(near, a.range);
            }
            Reach = near < float.PositiveInfinity ? near : far;
        }

        /// <summary>지금 할 수 있는 공격을 하나 골라 시작한다. mayClose = 몸으로 덤벼도 되는 차례.</summary>
        public bool TryStart(float now, float gap, bool seen, bool mayClose = true)
        {
            ICreatureTarget p = self.Target; if (now < nextAny || p == null || !seen && gap > 1.5f) return false;
            Vector3 to = p.Feet - self.transform.position; to.y = 0f; float off = to.sqrMagnitude > 0.04f ? Vector3.Angle(self.Mover.Heading, to) : 0f, score = 0f; int best = -1;
            for (int i = 0; i < ready.Length; i++)
            {
                CreatureAttack a = d.attacks[i]; if (a.aim != 0f && to.sqrMagnitude > 0.04f) off = Vector3.Angle(Quaternion.Euler(0f, a.aim, 0f) * self.Mover.Heading, to); if (now < ready[i] || gap < a.minRange || gap > a.range || a.clip == CreatureClip.Emerge || !a.Ranged && !mayClose || !seen && a.kind != AttackKind.Melee) continue; if (self.Pace < 0.6f && (a.kind == AttackKind.Leap || a.kind == AttackKind.Charge)) continue; // 다리를 다치면 뛰거나 돌진하지 못한다
                if (!d.Rooted && !d.flies && off > (a.kind == AttackKind.Melee ? 55f : 25f)) continue; // 먼저 몸을 돌린다
                float s = a.weight * Random.Range(0.3f, 1f); if (s > score) { score = s; best = i; }
            }
            if (best < 0) return false; Begin(best); return true;
        }

        /// <summary>그 동작에 묶인 공격을 시작한다(튀어나오며 덮치기).</summary>
        public bool StartClip(CreatureClip clip) { for (int i = 0; i < ready.Length; i++) if (d.attacks[i].clip == clip) { Begin(i); return true; } return false; }

        internal CreatureAttack Last { get; private set; }
        private void Begin(int i)
        {
            index = i; Last = d.attacks[i]; wall = null; fired = 0; clock = closeAt = 0f; struck = loosed = false; CreatureAttack a = d.attacks[i]; float hit = d.HitTime(a); length = Mathf.Max(self.body.Play(a.clip), hit + 0.25f);
            if (a.kind == AttackKind.Shoot || a.kind == AttackKind.Spit) length = Mathf.Max(length, hit + (a.shots - 1) * a.interval + 0.3f); self.AttackBegun();
            if (a.kind == AttackKind.Shoot && d.covers && WeaponFx.I != null) { WeaponFx.I.Flash(self.body.Muzzle, 0.35f, hit, CreatureShots.Tint(a.type)); WeaponFx.I.Glow(self.body.Muzzle, 4f, 2f, hit, CreatureShots.Tint(a.type)); } // 쏘기 전에 총구가 밝아진다
        }

        /// <summary>길을 막은 벽을 가장 센 근접 공격으로 부순다.</summary>
        public bool Breach(Collider c, float now)
        {
            if (now < nextAny) return false; int best = -1; for (int i = 0; i < ready.Length; i++) if (d.attacks[i].kind == AttackKind.Melee && d.attacks[i].clip != CreatureClip.Emerge && (best < 0 || d.attacks[i].damage > d.attacks[best].damage)) best = i;
            if (best < 0) return false; Begin(best); wall = c; return true;
        }

        private void Smash(Collider c, float damage)
        {
            IDamageable t = c.GetComponentInParent<IDamageable>(); if (t == null) return; Vector3 at = c.ClosestPoint(self.body.Chest), dir = self.Mover.Heading; t.TakeDamage(new DamageInfo { amount = damage, type = DamageType.Blast, point = at, direction = dir, source = self.gameObject });
            CreaturePaths.Touch(at, 4f); if (WeaponFx.I != null) for (int i = 0; i < 6; i++) WeaponFx.I.Puff(at, Random.onUnitSphere * 1.5f - dir, 1f, 1.2f, WeaponFx.Dust);
        }

        /// <summary>하던 공격을 그만두고 쉬는 시간에 들어간다.</summary>
        public void Cancel()
        {
            if (index < 0) return; float now = Time.time; ready[index] = now + d.attacks[index].cooldown * Random.Range(0.85f, 1.2f); nextAny = now + 0.35f; index = -1;
        }
        private void End() { Cancel(); self.AttackDone(); }

        public void Tick(float dt, ICreatureTarget p)
        {
            if (index < 0) { self.AttackDone(); return; }
            CreatureAttack a = d.attacks[index]; clock += dt; float hit = d.HitTime(a); bool live = p != null && !p.Dead; Vector3 at = self.transform.position, to = live ? p.Feet - at : self.Mover.Heading; float gap = live ? self.Mover.Gap(p) : float.PositiveInfinity;
            switch (a.kind)
            {
                case AttackKind.Melee: // 때리기 전까지 한 발 다가선다
                    if (wall != null) { self.Stay(dt, self.Mover.Heading); if (!struck && clock >= hit) { struck = true; Smash(wall, a.damage * WallPower); } break; }
                    if (!struck && gap > a.range * 0.4f && gap < a.range * 1.5f && a.clip != CreatureClip.Emerge) self.Travel(dt, at + to, d.walkSpeed, false, 0.1f); else self.Stay(dt, struck ? Vector3.zero : to);
                    if (live && a.clip == CreatureClip.Emerge && gap < 1f) { Vector3 off = new Vector3(to.x, 0f, to.z); p.Push((off.sqrMagnitude > 0.01f ? off.normalized : self.Mover.Heading) * (30f * dt)); } // 솟는 동안 옆으로 밀어낸다
                    if (!struck && clock >= hit) { struck = true; if (a.radius > 0f) Slam(a); else Strike(a, a.range + 0.5f, 75f); } break;
                case AttackKind.Charge: if (d.flies) Swoop(a, dt, hit, gap, live ? p.Center : at + to); else Rush(a, dt, hit, gap, to); return;
                case AttackKind.Leap: Pounce(a, dt, hit, gap, to, live ? p.Velocity : Vector3.zero); return;
                case AttackKind.Spit: case AttackKind.Shoot: self.Stay(dt, to); while (live && fired < a.shots && clock >= hit + fired * a.interval) { fired++; Loose(a, p); } break;
                case AttackKind.Burst: self.Stay(dt, to); if (clock >= hit) { index = -1; self.Explode(); return; } break;
                case AttackKind.Call: self.Stay(dt, to); if (!struck && clock >= hit) { struck = true; Call(a, live ? p.Feet : at); } break;
            }
            if (clock >= length) End();
        }

        /// <summary>도약: 웅크렸다가 뛰고, 닿거나 내려앉는 순간 때린다.</summary>
        private void Pounce(CreatureAttack a, float dt, float hit, float gap, Vector3 to, Vector3 lead)
        {
            if (!loosed)
            {
                self.Stay(dt, to); if (clock < hit * 0.5f) return; loosed = true; lead.y = 0f; Vector3 flat = to; flat.y = 0f;
                self.Mover.Leap(self.transform.position + to + lead * 0.25f - flat.normalized * (d.radius + d.length * 0.3f), a.speed); return;
            }
            if (!struck && gap < 0.7f) struck = Strike(a, 1f, 100f); if (self.Mover.Airborne) return;
            if (closeAt <= 0f) { closeAt = clock + 0.35f; if (!struck) { struck = true; Strike(a, Mathf.Max(0.8f, a.radius), 120f); } }
            self.Stay(dt, Vector3.zero); if (clock >= closeAt) End();
        }

        /// <summary>땅 돌진: 몸을 돌려 겨눈 뒤 곧게 달린다. 벽에 박으면 휘청인다.</summary>
        private void Rush(CreatureAttack a, float dt, float hit, float gap, Vector3 to)
        {
            to.y = 0f; if (clock < hit) { self.Stay(dt, to); return; }
            if (!loosed) { loosed = true; rush = to.sqrMagnitude > 0.01f ? to.normalized : self.Mover.Heading; self.body.Release(); }
            if (!struck && gap > 2f && clock < hit + 0.6f) rush = Vector3.RotateTowards(rush, to.normalized, 0.9f * dt, 0f); self.Travel(dt, self.transform.position + rush * 10f, a.speed, false, 0.1f, true);
            if (!struck && gap < 0.6f) { struck = Strike(a, 1f, 70f); if (struck) closeAt = clock + 0.5f; }
            bool stop = self.Mover.Blocked && clock > hit + 0.4f; if (stop && d.breaks && self.Mover.Wall != null && CreaturePaths.CanBreak(self.Mover.Wall)) Smash(self.Mover.Wall, a.damage * WallPower); else if (stop) self.Stagger(1.3f);
            if (stop || struck && clock >= closeAt || clock > hit + (a.range + 6f) / Mathf.Max(1f, a.speed) + 0.4f) End();
        }

        /// <summary>급강하: 플레이어를 스치고 지나가 다시 떠오른다.</summary>
        private void Swoop(CreatureAttack a, float dt, float hit, float gap, Vector3 center)
        {
            Vector3 at = self.transform.position; if (clock < hit) { self.Stay(dt, center - at); return; }
            if (!loosed) { loosed = true; self.body.Release(); }
            if (closeAt <= 0f)
            {
                rush = center - at; if (gap < 0.7f) struck = Strike(a, 1.2f, 180f); if (!struck && rush.magnitude > 1.5f && clock < hit + 5f) { self.Travel(dt, center + rush.normalized * 10f, a.speed, false, 0f, true); return; } // 너머를 겨눠야 앞에서 느려지지 않는다
                closeAt = clock + 1.3f; rush = self.Mover.Heading;
            }
            self.Travel(dt, at + rush * 12f + Vector3.up * 7f, a.speed * 0.8f, false, 0f); if (clock >= closeAt) End();
        }

        /// <summary>닿는 거리와 각 안에 있고 사이에 벽이 없으면 때린다.</summary>
        private bool Strike(CreatureAttack a, float reach, float angle)
        {
            if (a.arc > 0f) angle = a.arc; ICreatureTarget p = self.Target; if (p == null || p.Dead) return false; float gap = self.Mover.Gap(p); if (gap > reach) return false;
            Vector3 chest = self.body.Chest, to = p.Center - chest, flat = p.Center - self.transform.position; flat.y = 0f; if (!d.Rooted && (gap > 0.3f || a.arc > 0f) && Vector3.Angle(Quaternion.Euler(0f, a.aim, 0f) * self.Mover.Heading, flat) > angle) return false;
            if (Physics.Linecast(chest, p.Center, out RaycastHit wall, CreatureWorld.Solid, QueryTriggerInteraction.Ignore) && !wall.collider.transform.IsChildOf(p.Thing.transform) && !wall.collider.transform.IsChildOf(self.transform)) return false;
            to = to.sqrMagnitude > 0.01f ? to.normalized : self.Mover.Heading; p.TakeDamage(new DamageInfo { amount = a.damage * self.Grip, type = a.type, point = p.Center - to * 0.3f, direction = to, source = self.gameObject });
            if (!p.Dead) StatusEffects.Apply((Component)p, a.status, a.statusSeconds, a.statusPerSecond, self.gameObject); if (a.push > 0f && !p.Dead) p.Push((flat.sqrMagnitude > 0.01f ? flat.normalized : self.Mover.Heading) * a.push); return true;
        }

        /// <summary>땅을 내리쳐 둘레를 다치게 한다.</summary>
        private void Slam(CreatureAttack a)
        {
            Strike(a, a.radius, 180f); Vector3 at = self.transform.position + self.Mover.Heading * (d.length * 0.4f) + Vector3.up * 0.4f;
            Fx.Slam(at, a.radius);
        }

        /// <summary>한 발. 움직이는 사람은 조금 앞을 겨눈다.</summary>
        private void Loose(CreatureAttack a, ICreatureTarget p)
        {
            bool lob = a.kind == AttackKind.Spit; Vector3 from = self.body.Muzzle, aim = lob ? p.Feet : p.Center + Vector3.up * 0.2f, lead = p.Velocity; lead.y = 0f; aim += lead * (Vector3.Distance(from, aim) / Mathf.Max(1f, a.speed) * 0.6f);
            Vector3 v = lob ? CreatureShots.Lob(from, aim, a.speed) : (aim - from).normalized * a.speed; Vector2 off = Random.insideUnitCircle * (a.spread + (1f - self.Grip) * 8f); // 팔을 다치면 겨눔이 흐트러진다
            CreatureShots.Fire(a, from, Quaternion.AngleAxis(off.x, Vector3.up) * Quaternion.AngleAxis(off.y, Vector3.Cross(Vector3.up, v).normalized) * v, self.gameObject, p as Creature);
        }

        private void Call(CreatureAttack a, Vector3 at)
        {
            CreatureWorld.Alert(self, a.radius > 0f ? a.radius : 80f, at); if (WeaponFx.I == null) return; Color32 c = CreatureShots.Tint(DamageType.Shock); WeaponFx.I.Flash(self.body.Eye, 1.6f, 0.35f, c); WeaponFx.I.Glow(self.body.Eye, 12f, 5f, 0.6f, c);
        }

        /// <summary>몸이 터진다. 남는 구역(독 구름)이 있으면 깐다.</summary>
        public void BurstNow()
        {
            CreatureAttack a = d.attacks[burst]; Vector3 at = self.body.Chest; if (!self.Puppet) Area.Explode(at, a.radius, a.damage, a.type, a.status, a.statusSeconds, a.statusPerSecond, self.gameObject); if (a.zone != null && AreaZones.I != null) AreaZones.I.Add(a.zone, at, self.gameObject);
            if (WeaponFx.I != null) WeaponFx.I.Explosion(at, a.radius, a.type == DamageType.Poison ? Payload.Gas : a.type == DamageType.Shock ? Payload.Shock : Payload.Blast);
        }
    }
}
