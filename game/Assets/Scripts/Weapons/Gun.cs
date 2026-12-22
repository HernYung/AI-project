using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>들고 있는 무기 하나의 상태와 발사. 스스로 Update하지 않고 WeaponArsenal이 프레임마다 Tick을 부른다.</summary>
    public class Gun : MonoBehaviour
    {
        public WeaponData data;
        public WeaponModel model;

        private const float FlameWidth = 0.5f, ArcCone = 9f, ArcJump = 6f;
        private static readonly RaycastHit[] hits = new RaycastHit[64];
        private static readonly List<IDamageable> struck = new List<IDamageable>(16);
        private WeaponArsenal owner;
        private float bloom, nextShot, pressedAt = -1f, charge, reloadAt;
        private int burstLeft, loadedSound;
        private bool chargeSpent;

        public int Rounds { get; private set; }
        public bool Reloading { get; private set; }
        /// <summary>장전 진행 0~1. 한 발씩 채우는 무기는 한 발마다 다시 0부터.</summary>
        public float ReloadPhase => Reloading ? Mathf.Clamp01(reloadAt / StepTime) : 0f;
        public float Charge => charge;
        public int ShotsFired { get; private set; }
        private float StepTime => data.singleLoad ? data.reloadTime / data.magazine : data.reloadTime;

        public void Setup(WeaponArsenal arsenal) { owner = arsenal; Rounds = data.magazine; model.Prepare(); model.SetAmmo(Rounds, data.magazine); }

        /// <summary>지금 퍼짐(도).</summary>
        public float Spread(float aim) => Mathf.Lerp(data.spreadHip, data.spreadAim, aim) + bloom * Mathf.Lerp(1f, 0.5f, aim);

        public void Holster() { Reloading = false; burstLeft = 0; charge = 0f; model.SetReload(0f); }

        public void StartReload()
        {
            if (Reloading || Rounds >= data.magazine || owner.Ammo(data.ammo) <= 0) return;
            Reloading = true; reloadAt = 0f; loadedSound = 0; burstLeft = 0; charge = 0f; if (!data.singleLoad) WeaponSounds.Play(SoundCue.MagOut, transform.position, 0.2f, data);
        }

        public void Tick(bool held, bool pressed, Transform eye, float aim, float dt)
        {
            float now = Time.time; bloom = Mathf.MoveTowards(bloom, 0f, dt * data.spreadMax * 2.5f); if (pressed) pressedAt = now; if (!held) chargeSpent = false;
            if (Reloading && data.singleLoad && pressed && Rounds > 0) { Reloading = false; model.SetReload(0f); }
            if (Reloading) TickReload(dt);
            else if (pressed && Rounds <= 0) { WeaponSounds.Play(SoundCue.Empty, transform.position, 0.1f, data); StartReload(); }
            else TickFire(held, now, eye, aim, dt);
            if (model.pilot != null && Rounds > 0 && WeaponFx.I != null && Time.frameCount % 3 == 0) WeaponFx.I.Flame(model.pilot.position, model.pilot.forward * 0.25f, 0.035f, 0.12f);
            model.Tick(dt, held && !Reloading, charge);
        }

        private void TickFire(bool held, float now, Transform eye, float aim, float dt)
        {
            nextShot = Mathf.Max(nextShot, now - dt); // 쉬는 동안 밀린 발사가 쌓이지 않게
            switch (data.mode)
            {
                case FireMode.Semi: if (now - pressedAt < 0.12f && now >= nextShot) { pressedAt = -1f; Fire(eye, aim); nextShot = now + data.Interval; } break;
                case FireMode.Auto: case FireMode.Spray: while (held && now >= nextShot && Rounds > 0) { Fire(eye, aim); nextShot += data.Interval; } break;
                case FireMode.Burst:
                    if (burstLeft == 0 && now - pressedAt < 0.12f && now >= nextShot) { burstLeft = data.burstCount; pressedAt = -1f; }
                    while (burstLeft > 0 && now >= nextShot) { if (Rounds <= 0) { burstLeft = 0; break; } Fire(eye, aim); nextShot += --burstLeft == 0 ? data.burstPause : data.Interval; } break;
                case FireMode.Charge:
                    if (!held || chargeSpent || now < nextShot || Rounds <= 0) { charge = Mathf.MoveTowards(charge, 0f, dt * 4f); break; }
                    if (charge <= 0f) WeaponSounds.Play(SoundCue.Charge, model.muzzle.position, 0.4f, data);
                    charge += dt / data.chargeTime; if (WeaponFx.I != null) WeaponFx.I.Charging(model.muzzle.position, Mathf.Clamp01(charge));
                    if (charge >= 1f) { charge = 0f; chargeSpent = true; Fire(eye, aim); nextShot = now + data.Interval; } break;
            }
        }

        private void TickReload(float dt)
        {
            reloadAt += dt; float t = ReloadPhase; model.SetReload(t);
            if (loadedSound == 0 && t > 0.8f) { loadedSound = 1; WeaponSounds.Play(SoundCue.MagIn, transform.position, 0.2f, data); if (!data.singleLoad) model.Rack(); }
            if (t < 1f) return;
            Rounds += owner.Take(data.ammo, data.singleLoad ? 1 : data.magazine - Rounds); model.SetAmmo(Rounds, data.magazine); model.SetReload(0f); Reloading = false;
            if (data.singleLoad && Rounds < data.magazine && owner.Ammo(data.ammo) > 0) StartReload(); else WeaponSounds.Play(SoundCue.Bolt, transform.position, 0.2f, data);
        }

        // ---------- 발사 ----------
        private void Fire(Transform eye, float aim)
        {
            Rounds--; ShotsFired++; model.SetAmmo(Rounds, data.magazine); model.Shot(data.Interval); Vector3 muzzle = model.muzzle.position; float spread = Spread(aim);
            switch (data.shot)
            {
                case ShotKind.Bullet: for (int i = 0; i < data.pellets; i++) Ballistics.I.Fire(data, eye.position, Cone(eye, spread + data.pelletSpread), muzzle, owner.gameObject); break;
                case ShotKind.Launch: LaunchRound(eye, Cone(eye, spread), muzzle); break;
                case ShotKind.Flame: Spray(eye, muzzle); break;
                case ShotKind.Arc: Discharge(eye, muzzle); break;
            }
            bloom = Mathf.Min(bloom + data.spreadPerShot, data.spreadMax); owner.Kick(data); if (WeaponFx.I != null) { WeaponFx.I.Muzzle(model.muzzle, data); if (model.eject != null) WeaponFx.I.Sparks(model.eject.position, model.eject.right + Vector3.up * 0.5f, 2, 2.5f, WeaponFx.Hot); if (model.exhaust != null) WeaponFx.I.Backblast(model.exhaust.position, -model.exhaust.forward); } WeaponSounds.Play(SoundCue.Shot, muzzle, data.loudness, data);
        }

        /// <summary>눈앞에서 각(도) 안으로 흩은 방향.</summary>
        private static Vector3 Cone(Transform eye, float degrees)
        {
            Vector2 c = Random.insideUnitCircle * Mathf.Tan(degrees * 0.5f * Mathf.Deg2Rad); return (eye.forward + eye.right * c.x + eye.up * c.y).normalized;
        }

        private void LaunchRound(Transform eye, Vector3 dir, Vector3 muzzle)
        {
            Vector3 aimAt = Physics.Raycast(eye.position, dir, out RaycastHit hit, data.range, ~0, QueryTriggerInteraction.Ignore) ? hit.point : eye.position + dir * data.range;
            bool clear = !Physics.Linecast(eye.position, muzzle, ~0, QueryTriggerInteraction.Ignore) && Vector3.Distance(eye.position, aimAt) > 3f; Vector3 from = clear ? muzzle : eye.position + dir * 0.2f; if (clear) dir = (aimAt - from).normalized; // 총구가 벽 속이면 눈앞에서 나간다
            Grenade.Launch(data.projectile, from, Quaternion.LookRotation(dir), dir * data.projectile.speed, owner.gameObject, owner.Body);
        }

        private void Spray(Transform eye, Vector3 muzzle)
        {
            Vector3 dir = eye.forward; float reach = Physics.Raycast(eye.position, dir, out RaycastHit wall, data.range, ~0, QueryTriggerInteraction.Ignore) ? wall.distance + 0.2f : data.range; struck.Clear(); if (owner.TryGetComponent(out IDamageable me)) struck.Add(me); // 쏘는 사람은 빼고
            int n = Physics.SphereCastNonAlloc(eye.position, FlameWidth, dir, hits, reach, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                IDamageable target = hits[i].collider.GetComponentInParent<IDamageable>(); if (target == null || struck.Contains(target)) continue; struck.Add(target);
                Vector3 at = hits[i].distance > 0f ? hits[i].point : hits[i].collider.bounds.center; if (!Area.Sees(eye.position, at, (Component)target)) continue;
                target.TakeDamage(new DamageInfo { amount = data.damage, type = data.damageType, point = at, direction = dir, source = owner.gameObject });
                StatusEffects.Apply((Component)target, data.status, data.statusSeconds, data.statusPerSecond, owner.gameObject);
            }
            if (WeaponFx.I != null) WeaponFx.I.FlameJet(muzzle, (eye.position + dir * data.range - muzzle).normalized, data.range);
        }

        /// <summary>눈앞 원뿔에서 가장 가운데에 있는 대상을 때리고, 가까운 대상 셋으로 옮겨 간다.</summary>
        private void Discharge(Transform eye, Vector3 muzzle)
        {
            struck.Clear(); if (owner.TryGetComponent(out IDamageable me)) struck.Add(me); Component best = null; Vector3 at = default; float bestAngle = ArcCone; var near = Area.Gather(eye.position, data.range);
            for (int i = 0; i < near.Count; i++)
            {
                Vector3 mid = Middle(near[i].body); float a = Vector3.Angle(eye.forward, mid - eye.position); if (a >= bestAngle || struck.Contains(near[i].target) || !Area.Sees(eye.position, mid, near[i].body)) continue;
                bestAngle = a; best = near[i].body; at = mid;
            }
            if (best == null)
            {
                bool wall = Physics.Raycast(eye.position, eye.forward, out RaycastHit hit, data.range, ~0, QueryTriggerInteraction.Ignore);
                if (WeaponFx.I != null) WeaponFx.I.Arc(muzzle, wall ? hit.point : eye.position + eye.forward * data.range); return;
            }
            Vector3 from = muzzle; float damage = data.damage;
            for (int jump = 0; jump < 4 && best != null; jump++)
            {
                if (WeaponFx.I != null) WeaponFx.I.Arc(from, at); var target = (IDamageable)best; struck.Add(target);
                target.TakeDamage(new DamageInfo { amount = damage, type = data.damageType, point = at, direction = (at - from).normalized, source = owner.gameObject });
                StatusEffects.Apply(best, data.status, data.statusSeconds, data.statusPerSecond, owner.gameObject);
                from = at; damage *= 0.7f; best = null; float bestDistance = ArcJump; near = Area.Gather(from, ArcJump);
                for (int i = 0; i < near.Count; i++) if (!struck.Contains(near[i].target) && !near[i].covered && near[i].distance < bestDistance) { bestDistance = near[i].distance; best = near[i].body; at = Middle(best); }
            }
        }

        private static Vector3 Middle(Component body) { Collider c = body.GetComponentInChildren<Collider>(); return c != null ? c.bounds.center : body.transform.position; }
    }
}
