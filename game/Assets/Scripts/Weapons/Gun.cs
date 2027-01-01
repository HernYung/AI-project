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
        private int burstLeft;
        private bool chargeSpent;

        /// <summary>한 발씩 채우는 무기의 단계: 연다 → 한 발씩 → 닫는다.</summary>
        private enum Stage { Whole, Open, Load, Close }
        private Stage stage;
        private bool fromEmpty;

        public int Rounds { get; private set; }
        public bool Reloading { get; private set; }
        /// <summary>지금 하는 장전 손동작과 그 진행 0~1. 한 발씩 채우는 무기는 단계와 한 발마다 다시 0부터.</summary>
        public HandClip ReloadClip { get; private set; }
        public float ReloadPhase => Reloading ? Mathf.Clamp01(reloadAt / StepTime) : 0f;
        public float Charge => charge;
        public int ShotsFired { get; private set; }
        /// <summary>남은 탄이 있으면 reloadTime 그대로, 다 쓴 뒤에는 노리쇠를 당기느라 조금 길다.</summary>
        private float StepTime { get; set; } // 지금 단계에 걸리는 시간. Begin이 정한다
        private string Style => view != null ? view.Style : "Rifle";
        private ViewModel view;

        /// <summary>저장한 잔탄을 되돌린다.</summary>
        public void SetRounds(int n) { Holster(); Rounds = Mathf.Clamp(n, 0, data.magazine); model.SetAmmo(Rounds, data.magazine); }
        public void Setup(WeaponArsenal arsenal) { owner = arsenal; view = arsenal.View; Rounds = data.magazine; model.Prepare(); model.SetAmmo(Rounds, data.magazine); }

        /// <summary>지금 퍼짐(도).</summary>
        public float Spread(float aim) => (Mathf.Lerp(data.spreadHip, data.spreadAim, aim) + bloom * Mathf.Lerp(1f, 0.5f, aim)) * RPG.Growth.StatSheet.Player[RPG.Growth.Stat.Sway] * (1f + 0.9f * RPG.FirstPerson.BodySuit.Burden(data));

        /// <summary>장전과 충전을 그만둔다(무기를 넣거나 수류탄을 던질 때).</summary>
        public void Holster() { Reloading = false; burstLeft = 0; charge = 0f; model.RestParts(); }

        public void StartReload()
        {
            if (Reloading || Rounds >= data.magazine || owner.Ammo(data.ammo) <= 0) return;
            Reloading = true; burstLeft = 0; charge = 0f; fromEmpty = Rounds <= 0; Begin(data.singleLoad ? Stage.Open : Stage.Whole);
        }

        private void Begin(Stage s)
        {
            stage = s; reloadAt = 0f; ReloadClip = s switch { Stage.Open => HandClips.LoadOpen(Style), Stage.Load => HandClips.LoadOne(Style), Stage.Close => HandClips.LoadClose(Style, fromEmpty), _ => HandClips.Reload(Style, fromEmpty) }; float pace = RPG.Growth.StatSheet.Player[RPG.Growth.Stat.ReloadTime]; StepTime = (s == Stage.Whole ? data.reloadTime * ReloadClip.length / HandClips.Reload(Style, false).length : s == Stage.Load ? data.reloadTime / data.magazine : ReloadClip.length) * pace;
        }

        private bool seated, racked; // 이번 장전에서 끼우는 소리와 노리쇠 소리를 이미 틀었다
        /// <summary>장전 손동작의 박자에 맞춘 소리.</summary>
        public void OnBeat(string beat)
        {
            if (!Reloading) return; void Say(SoundCue cue, float loud = 0.2f) => WeaponSounds.Play(cue, transform.position, loud, data);
            switch (beat)
            {
                case "MagOut": seated = racked = false; Say(SoundCue.MagOut); break;
                case "Seat": seated = true; Say(SoundCue.MagIn); break;
                case "MagIn": if (!seated) Say(SoundCue.MagIn); seated = false; break;
                case "Slap": Say(SoundCue.Slap, 0.1f); break;
                case "Rack": racked = true; Say(SoundCue.Bolt); break;
                case "Bolt": if (!racked) Say(SoundCue.Bolt); racked = false; break;
            }
        }

        public void Tick(bool held, bool pressed, Transform eye, float aim, float dt)
        {
            float now = Time.time; bloom = Mathf.MoveTowards(bloom, 0f, dt * data.spreadMax * 2.5f); if (pressed) pressedAt = now; if (!held) chargeSpent = false;
            if (Reloading && (stage == Stage.Open || stage == Stage.Load) && pressed && Rounds > 0) Begin(Stage.Close); // 채우다 말고 쏘려면 닫는다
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
            reloadAt += dt; if (reloadAt < StepTime) return;
            if (stage == Stage.Open) { Begin(Stage.Load); return; }
            if (stage != Stage.Close) { Rounds += owner.Take(data.ammo, stage == Stage.Load ? 1 : data.magazine - Rounds); model.SetAmmo(Rounds, data.magazine); }
            if (stage == Stage.Load) { Begin(Rounds < data.magazine && owner.Ammo(data.ammo) > 0 ? Stage.Load : Stage.Close); return; }
            Reloading = false; model.RestParts();
        }

        // ---------- 발사 ----------
        private void Fire(Transform eye, float aim)
        {
            Rounds--; ShotsFired++; if (data.magazine >= 6 && Rounds < data.magazine / 5 + 1 && data.mode != FireMode.Spray) RPG.Audio.Sound.Play("feel/low", model.transform.position, 1f, Mathf.Lerp(1.45f, 1f, Rounds / (data.magazine / 5f + 1f))); /* 탄이 바닥나 갈수록 빈 탄창이 높게 울린다 */ model.SetAmmo(Rounds, data.magazine); model.Shot(data.Interval); Vector3 muzzle = model.muzzle.position; float spread = Spread(aim);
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
            Vector3 aimAt = Area.Ray(eye.position, dir, out RaycastHit hit, data.range, owner.gameObject) ? hit.point : eye.position + dir * data.range;
            bool clear = !Area.Ray(eye.position, muzzle - eye.position, out _, Vector3.Distance(eye.position, muzzle), owner.gameObject) && Vector3.Distance(eye.position, aimAt) > 3f; Vector3 from = clear ? muzzle : eye.position + dir * 0.2f; if (clear) dir = (aimAt - from).normalized; // 총구가 벽 속이면 눈앞에서 나간다
            Grenade.Launch(data.projectile, from, Quaternion.LookRotation(dir), dir * data.projectile.speed, owner.gameObject, owner.Body);
        }

        private void Spray(Transform eye, Vector3 muzzle)
        {
            Vector3 dir = eye.forward; float reach = Area.Ray(eye.position, dir, out RaycastHit wall, data.range, owner.gameObject) ? wall.distance + 0.2f : data.range; struck.Clear(); if (owner.TryGetComponent(out IDamageable me)) struck.Add(me); // 쏘는 사람은 빼고
            int n = Physics.SphereCastNonAlloc(eye.position, FlameWidth, dir, hits, reach, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                IDamageable target = hits[i].collider.GetComponentInParent<IDamageable>(); if (target == null || struck.Contains(target)) continue; struck.Add(target);
                Vector3 at = hits[i].distance > 0f ? hits[i].point : hits[i].collider.bounds.center; if (!Area.Sees(eye.position, at, (Component)target, owner.gameObject)) continue;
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
                Vector3 mid = Middle(near[i].body); float a = Vector3.Angle(eye.forward, mid - eye.position); if (a >= bestAngle || struck.Contains(near[i].target) || !Area.Sees(eye.position, mid, near[i].body, owner.gameObject)) continue;
                bestAngle = a; best = near[i].body; at = mid;
            }
            if (best == null)
            {
                bool wall = Area.Ray(eye.position, eye.forward, out RaycastHit hit, data.range, owner.gameObject);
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
