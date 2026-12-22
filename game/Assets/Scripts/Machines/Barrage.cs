using System.Collections.Generic;
using RPG.Creatures;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Machines
{
    /// <summary>
    /// 포탑과 드론이 함께 쓰는 사격. Fire 동작의 flash 신호가 여럿이면 그 박자대로 한 묶음을 쏘고, 아니면 gun.rpm대로 한 발씩 쏜다. 불은 첫 신호부터 끝 신호까지 뿜는다. Reload가 있으면 여섯 발(또는 한 묶음)마다 장전한다.
    /// </summary>
    public sealed class Barrage
    {
        public int Fired { get; private set; }
        public bool Reloading => reload || Time.time < reloadUntil;

        private readonly PartMotion motion;
        private readonly WeaponData gun;
        private readonly Transform[] muzzles;
        private readonly GameObject owner;
        private readonly float[] beats;
        private readonly float length;
        private float began, next, reloadUntil;
        private int at = -1, barrel, spent;
        private bool reload;

        public Barrage(PartMotion motion, WeaponData gun, Transform[] muzzles, GameObject owner)
        {
            this.motion = motion; this.gun = gun; this.muzzles = muzzles; this.owner = owner; length = motion.Length("Fire"); var flashes = new List<float>(); int c = motion.data.Find("Fire");
            if (c >= 0) { MotionClip clip = motion.data.clips[c]; for (int i = 0; i < clip.cues.Length; i++) if (clip.cues[i] == FxCue.Flash) flashes.Add(clip.cueAt[i]); } beats = flashes.ToArray();
        }

        /// <summary>프레임마다. trigger = 겨눔이 끝났다. lob이 0보다 크면 그 속도로 쏘아 올린다(박격포).</summary>
        public void Tick(bool trigger, Vector3 ahead, bool careful, float lob = 0f)
        {
            float now = Time.time;
            if (reload && !motion.Busy(PartMotion.Action)) { reload = false; motion.Play("Reload", PartMotion.Action, 1f, false, 0.2f, true); reloadUntil = now + motion.Length("Reload") + 0.2f; }
            if (at >= 0)
            {
                float t = now - began; bool safe = !careful || !ManAhead(ahead);
                if (gun.shot == ShotKind.Flame) { if (t >= beats[0] && t <= beats[beats.Length - 1] + 0.5f && now >= next) { next = now + gun.Interval; if (safe) Round(ahead, lob); } }
                else while (at < beats.Length && t >= beats[at]) { at++; if (safe) Round(ahead, lob); }
                if (t >= length) { at = -1; next = now + gun.Interval; Spend(beats.Length); } return;
            }
            if (!trigger || now < next || Reloading || careful && ManAhead(ahead)) return;
            if (beats.Length > 1) { began = now; at = 0; motion.Play("Fire", PartMotion.Action, 1f, motion.Has("Reload"), 0.05f, true); return; }
            next = now + gun.Interval; if (length > 0f) motion.Play("Fire", PartMotion.Action, Mathf.Max(1f, length / gun.Interval), false, 0.03f, true); Round(ahead, lob); Spend(1);
        }

        /// <summary>쏘던 묶음을 버린다(꺼지거나 부서졌을 때). 다시 켜져도 남은 탄이 한꺼번에 나가지 않는다.</summary>
        public void Abort() { at = -1; reload = false; }

        private void Spend(int n) { spent += n; if (motion.Has("Reload") && spent >= 6) { spent = 0; reload = true; } }
        private bool ManAhead(Vector3 ahead) => gun.shot != ShotKind.Launch && Physics.Raycast(muzzles[barrel].position, ahead, out RaycastHit hit, gun.range, ~0, QueryTriggerInteraction.Ignore) && CreatureWorld.IsPlayer(hit.collider);

        private void Round(Vector3 ahead, float lob)
        {
            Transform m = muzzles[barrel]; barrel = (barrel + 1) % muzzles.Length; Vector3 from = m.position; Fired++;
            switch (gun.shot)
            {
                case ShotKind.Bullet: for (int i = 0; i < gun.pellets; i++) Ballistics.I.Fire(gun, from, Quaternion.LookRotation(ahead) * Quaternion.Euler(Random.insideUnitCircle * (0.5f * (gun.spreadAim + gun.pelletSpread))) * Vector3.forward, from, owner); break;
                case ShotKind.Launch: Grenade.Launch(gun.projectile, from + ahead * Clear(from, ahead), Quaternion.LookRotation(ahead), ahead * (lob > 0f ? lob : gun.projectile.speed), owner, null); break;
                default: Pour(from, ahead); break;
            }
            if (WeaponFx.I != null) WeaponFx.I.Muzzle(m, gun); WeaponSounds.Play(SoundCue.Shot, from, gun.loudness, gun);
        }

        /// <summary>발사관 속에서 나가는 탄이 제 몸에 걸리지 않게, 총구 앞에서 제 콜라이더를 다 지난 거리.</summary>
        private float Clear(Vector3 from, Vector3 ahead)
        {
            const float Far = 4f; float past = 0.15f; int n = Physics.SphereCastNonAlloc(from + ahead * Far, 0.12f, -ahead, own, Far, ~0, QueryTriggerInteraction.Ignore); for (int i = 0; i < n; i++) if (own[i].collider.transform.IsChildOf(owner.transform)) past = Mathf.Max(past, Far - own[i].distance + 0.4f); return past;
        }
        private static readonly RaycastHit[] own = new RaycastHit[16];

        /// <summary>불과 전기: 포신 앞 원뿔 안에 있는 것을 때린다.</summary>
        private void Pour(Vector3 from, Vector3 ahead)
        {
            var near = Area.Gather(from, gun.range); Vector3 end = from + ahead * gun.range;
            for (int i = 0; i < near.Count; i++)
            {
                var v = near[i]; if (v.covered || v.body.gameObject == owner || v.body is PlayerHealth || Vector3.Angle(ahead, v.point - from) > 9f && Vector3.Angle(ahead, v.body.GetComponentInChildren<Collider>().bounds.center - from) > 9f) continue; end = v.point;
                v.target.TakeDamage(new DamageInfo { amount = gun.damage, type = gun.damageType, point = v.point, direction = ahead, source = owner }); StatusEffects.Apply(v.body, gun.status, gun.statusSeconds, gun.statusPerSecond, owner);
            }
            if (WeaponFx.I == null) return; if (gun.shot == ShotKind.Flame) WeaponFx.I.FlameJet(from, ahead, gun.range); else WeaponFx.I.Arc(from, end);
        }

        /// <summary>쏠 만한 가장 가까운 생물: 군체와, 덤비는 야생. sight = 벽과 연막에 가리면 뺀다. skip = 제 몸에 걸리지 않게 건너뛸 거리.</summary>
        public static Creature Nearest(Vector3 here, float range, bool sight, float skip, GunTurret limits = null)
        {
            Creature best = null; float near = range * range; var all = CreatureWorld.All;
            for (int i = 0; i < all.Count; i++)
            {
                Creature c = all[i]; if (c.Dead || c.Buried || c.data.faction != Faction.Hive && !c.Engaged) continue; Vector3 at = c.body.Chest;
                float d = (at - here).sqrMagnitude; if (d >= near || limits != null && !limits.Reachable(at) || sight && !Clear(here, at, c.transform, skip)) continue; near = d; best = c;
            }
            return best;
        }

        private static bool Clear(Vector3 from, Vector3 at, Transform body, float skip)
        {
            from += (at - from).normalized * skip; if (AreaZones.I != null && AreaZones.I.Blocks(from, at)) return false;
            return !Physics.Linecast(from, at, out RaycastHit hit, ~0, QueryTriggerInteraction.Ignore) || hit.collider.transform.IsChildOf(body);
        }
    }
}
