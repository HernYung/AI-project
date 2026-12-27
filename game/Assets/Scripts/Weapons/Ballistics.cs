using RPG.Creatures;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>빠른 탄자. 물체를 만들지 않고 프레임마다 나아간 만큼 레이캐스트한다. 그래서 먼 과녁에는 탄속만큼 늦게 닿는다.</summary>
    public class Ballistics : MonoBehaviour
    {
        public static Ballistics I { get; private set; }

        private struct Bullet { public Vector3 at, dir, trail; public float travelled, damage; public int pierce; public WeaponData data; public GameObject source; public IDamageable last; public int zones; }
        private readonly Bullet[] live = new Bullet[256];
        private int count;

        private void Awake() => I = this;

        /// <summary>눈(from)에서 나가 맞은 곳을 정하고, 보이는 궤적은 총구(muzzle)에서 시작한다. 첫 걸음은 쏜 프레임에 바로 나아간다.</summary>
        public void Fire(WeaponData data, Vector3 from, Vector3 dir, Vector3 muzzle, GameObject source)
        {
            var b = new Bullet { at = from, dir = dir, trail = muzzle, damage = data.damage, pierce = data.pierce, data = data, source = source };
            if (Step(ref b, data.speed * Mathf.Max(Time.deltaTime, 0.016f)) && count < live.Length) live[count++] = b;
        }

        private void Update()
        {
            for (int i = count - 1; i >= 0; i--)
                if (!Step(ref live[i], live[i].data.speed * Time.deltaTime)) { live[i] = live[--count]; live[count] = default; }
        }

        /// <summary>앞으로 나아간다. 멈췄으면 false.</summary>
        private static bool Step(ref Bullet b, float distance)
        {
            distance = Mathf.Min(distance, b.data.range - b.travelled); if (distance <= 0f) return false;
            float left = distance; bool alive = b.travelled + distance < b.data.range;
            for (int guard = 0; guard < 12 && left > 0f; guard++)
            {
                if (!Area.Ray(b.at, b.dir, out RaycastHit hit, left, b.source)) { b.at += b.dir * left; b.travelled += left; break; }
                b.travelled += hit.distance; left -= hit.distance + 0.02f; IDamageable target = hit.collider.GetComponentInParent<IDamageable>(); bool stop = target == null;
                float far = Mathf.InverseLerp(b.data.range * 0.4f, b.data.range, b.travelled), amount = b.damage * Mathf.Lerp(1f, 0.5f, far); bool fresh = target != null && !ReferenceEquals(target, b.last);
                if (target is Creature beast && b.data.damageType == DamageType.Pierce && !beast.Built) // 살아 있는 몸: 부위마다 뚫는지 따진다. 힘이 남으면 팔을 지나 가슴까지 간다
                {
                    if (fresh) { if (b.last != null && b.pierce-- <= 0) { b.at = hit.point; alive = false; break; } b.zones = 0; b.last = target; StatusEffects.Apply(beast, b.data.status, b.data.statusSeconds, b.data.statusPerSecond, b.source); }
                    float rest = beast.Shot(new DamageInfo { amount = amount, type = b.data.damageType, point = hit.point, direction = b.dir, source = b.source }, hit.collider, amount * b.data.speed / 500f, (b.zones & 1 << (int)beast.ZoneAt(hit.collider)) == 0, out Creature.Zone zone);
                    b.zones |= 1 << (int)zone; b.damage *= rest; stop = rest < 0.05f;
                }
                else
                {
                if (fresh) // 한 몸의 여러 콜라이더는 한 번만
                {
                    target.TakeDamage(new DamageInfo { amount = amount, type = b.data.damageType, point = hit.point, direction = b.dir, source = b.source });
                    StatusEffects.Apply((Component)target, b.data.status, b.data.statusSeconds, b.data.statusPerSecond, b.source); b.last = target;
                }
                if (!stop) { stop = b.pierce-- <= 0; b.damage *= 0.75f; }
                }
                if (hit.rigidbody != null && !hit.rigidbody.isKinematic) hit.rigidbody.AddForceAtPosition(b.dir * (b.damage * 0.1f), hit.point, ForceMode.Impulse);
                bool wheel = hit.collider.GetComponentInParent<RPG.World.VehicleController>() is RPG.World.VehicleController car && car.Shot(hit.point, b.dir, b.damage);
                if (!wheel && !RPG.Destruction.Glass.Hit(hit, b.dir, b.damage))
                {
                    if (WeaponFx.I != null && hit.collider.GetComponentInParent<RPG.Creatures.Creature>() == null) WeaponFx.I.Impact(hit.point, hit.normal, b.damage); // 생물의 피는 Creature가 낸다
                    RPG.Audio.Impacts.Hit(hit, b.damage);
                }
                b.at = hit.point + b.dir * 0.02f;
                if (stop) { b.at = hit.point; alive = false; break; }
            }
            if (WeaponFx.I != null) WeaponFx.I.Tracer(b.trail, b.at, b.data);
            b.trail = b.at; return alive;
        }
    }
}
