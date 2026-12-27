using RPG.Weapons;
using RPG.Effects;
using UnityEngine;

namespace RPG.Creatures
{
    /// <summary>생물이 뱉거나 쏘는 것. 물체를 만들지 않고 프레임마다 나아간 만큼 레이캐스트하고, 모양은 WeaponFx로 그린다. 처음 쏠 때 저절로 생긴다. 생물 몸은 뚫고 지나간다.</summary>
    public class CreatureShots : MonoBehaviour
    {
        private struct Shot { public Vector3 at, velocity; public float born, nextFx; public CreatureAttack attack; public GameObject source; public Creature foe; }
        public const float Gravity = 12f;
        private const float Life = 7f;
        private static CreatureShots one;
        private readonly Shot[] live = new Shot[128];
        private int count;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { one = null; Fired = null; Landing = false; }

        /// <summary>한 발 나갔다. 함께 하기가 다른 사람에게 알린다.</summary>
        public static event System.Action<CreatureAttack, Vector3, Vector3, GameObject> Fired;
        /// <summary>날아온 것이 맞는 중. 다른 사람의 몸은 이때 다치지 않는다: 맞았는지는 그 사람의 화면이 정한다.</summary>
        public static bool Landing { get; private set; }
        public static void Fire(CreatureAttack a, Vector3 from, Vector3 velocity, GameObject source, Creature foe = null)
        {
            Fired?.Invoke(a, from, velocity, source);
            if (one == null) one = new GameObject("CreatureShots").AddComponent<CreatureShots>(); if (one.count >= one.live.Length) return;
            one.live[one.count++] = new Shot { at = from, velocity = velocity, born = Time.time, attack = a, source = source, foe = foe };
            if (WeaponFx.I != null) WeaponFx.I.Flash(from, a.kind == AttackKind.Spit ? 0.5f : 0.25f, 0.07f, Tint(a.type));
        }

        /// <summary>곡사 속도: 그 시간에 꼭 to에 닿는다.</summary>
        public static Vector3 Lob(Vector3 from, Vector3 to, float speed)
        {
            float t = Mathf.Max(0.55f, Vector3.Distance(from, to) / Mathf.Max(1f, speed)); return (to - from) / t + Vector3.up * (0.5f * Gravity * t);
        }

        public static Color32 Tint(DamageType type) => type switch { DamageType.Poison => new Color32(170, 215, 70, 255), DamageType.Fire => WeaponFx.Fire, DamageType.Shock => new Color32(170, 110, 255, 255), DamageType.Blast => new Color32(110, 235, 215, 255), _ => new Color32(110, 235, 215, 255) };

        private void Update()
        {
            float dt = Time.deltaTime; for (int i = count - 1; i >= 0; i--) if (!Step(ref live[i], dt)) { live[i] = live[--count]; live[count] = default; }
        }

        private static bool Step(ref Shot s, float dt)
        {
            bool lob = s.attack.kind == AttackKind.Spit; if (lob) s.velocity.y -= Gravity * dt; float step = s.velocity.magnitude * dt; if (step <= 0f) return true;
            if (Physics.Raycast(s.at, s.velocity, out RaycastHit hit, step, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { Landing = true; try { Land(s, hit); } finally { Landing = false; } return false; }
            if (s.foe != null && !s.foe.Dead && Meets(s, step)) { Creature f = s.foe; Vector3 dir = s.velocity.normalized; if (s.attack.radius > 0f) Area.Explode(f.Center, s.attack.radius, s.attack.damage, s.attack.type, s.attack.status, s.attack.statusSeconds, s.attack.statusPerSecond, s.source); else { f.TakeDamage(new DamageInfo { amount = s.attack.damage, type = s.attack.type, point = f.Center, direction = dir, source = s.source }); StatusEffects.Apply(f, s.attack.status, s.attack.statusSeconds, s.attack.statusPerSecond, s.source); } return false; } // 생물끼리 쏜 것은 노린 몸에만 맞는다
            s.at += s.velocity * dt; float now = Time.time; bool trail = now >= s.nextFx; if (trail) s.nextFx = now + 0.03f; Fx.ShotFlight(s.at, s.velocity, s.attack.type, lob, trail);
            return now - s.born < Life;
        }

        private static bool Meets(in Shot s, float step)
        {
            Vector3 dir = s.velocity.normalized, v = s.foe.Center - s.at; float along = Mathf.Clamp(Vector3.Dot(v, dir), 0f, step), r = Mathf.Max(0.4f, s.foe.data.radius); return (v - dir * along).sqrMagnitude < r * r;
        }

        private static void Land(in Shot s, in RaycastHit hit)
        {
            CreatureAttack a = s.attack; Vector3 dir = s.velocity.normalized, at = hit.point + hit.normal * 0.1f;
            if (a.radius > 0f) Area.Explode(at, a.radius, a.damage, a.type, a.status, a.statusSeconds, a.statusPerSecond, s.source);
            else
            {
                IDamageable target = hit.collider.GetComponentInParent<IDamageable>();
                if (hit.collider.GetComponentInParent<RPG.World.VehicleController>() is RPG.World.VehicleController car) car.Shot(hit.point, dir, a.damage); else RPG.Destruction.Glass.Hit(hit, dir, a.damage);
                if (target != null) { target.TakeDamage(new DamageInfo { amount = a.damage, type = a.type, point = hit.point, direction = dir, source = s.source }); StatusEffects.Apply((Component)target, a.status, a.statusSeconds, a.statusPerSecond, s.source); }
            }
            if (a.zone != null && AreaZones.I != null) AreaZones.I.Add(a.zone, at, s.source);
            bool lob = a.kind == AttackKind.Spit; Fx.ShotLand(hit.point, hit.normal, a.type, a.radius, lob, hit.collider.attachedRigidbody != null ? hit.collider.transform : null);
        }
    }
}
