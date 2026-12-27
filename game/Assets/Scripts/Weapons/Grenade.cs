using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>물리로 나는 탄 하나: 수류탄, 유탄, 로켓, 지뢰. 종류(GrenadeData)마다 풀로 돌려쓴다.</summary>
    [RequireComponent(typeof(Rigidbody))]
    public class Grenade : MonoBehaviour
    {
        private const float MineReach = 1.8f, RocketLife = 8f;
        private static readonly Dictionary<GrenadeData, Stack<Grenade>> pool = new Dictionary<GrenadeData, Stack<Grenade>>();

        [Tooltip("던지면 빠지는 안전핀(없으면 비움)")] public GameObject pin;
        private GrenadeData data;
        private Rigidbody body;
        private Collider shape, ignored;
        private GameObject source;
        private Transform stuckTo;
        private Vector3 stuckPosition;
        private Quaternion stuckRotation;
        private bool stuck, armed, spent;
        private float born, fireAt, nextLook, doneAt, nextTrail;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { pool.Clear(); Burst = null; }
        /// <summary>터졌다: 무엇이, 어디서, 누가.</summary>
        public static event System.Action<GrenadeData, Vector3, GameObject> Burst;

        public static Grenade Launch(GrenadeData data, Vector3 at, Quaternion rotation, Vector3 velocity, GameObject source, Collider ignore)
        {
            if (!pool.TryGetValue(data, out var stack)) pool[data] = stack = new Stack<Grenade>();
            Grenade g = null; while (stack.Count > 0 && g == null) g = stack.Pop(); // 장면이 바뀌어 사라진 것은 건너뛴다
            if (g == null) { g = Instantiate(data.prefab).GetComponent<Grenade>(); g.body = g.GetComponent<Rigidbody>(); g.shape = g.GetComponent<Collider>(); }
            g.Begin(data, at, rotation, velocity, source, ignore); return g;
        }

        private void Begin(GrenadeData d, Vector3 at, Quaternion rotation, Vector3 velocity, GameObject from, Collider ignore)
        {
            data = d; source = from; stuck = armed = spent = false; stuckTo = null; born = Time.time; fireAt = d.fuse == Fuse.Timer ? born + d.fuseSeconds : float.PositiveInfinity; doneAt = float.PositiveInfinity; nextTrail = 0f;
            transform.SetPositionAndRotation(at, rotation); gameObject.SetActive(true); shape.enabled = true; if (pin != null) pin.SetActive(false);
            if (ignore != ignored) { if (ignored != null) Physics.IgnoreCollision(shape, ignored, false); ignored = ignore; }
            if (ignore != null) Physics.IgnoreCollision(shape, ignore, true); // 껐다 켜면 풀리므로 매번 건다
            bool rocket = d.thrustSpeed > 0f; body.isKinematic = false; body.useGravity = !rocket; body.linearDamping = 0.05f; body.angularDamping = 1.5f; body.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
            body.position = at; body.rotation = rotation; body.linearVelocity = velocity; body.angularVelocity = rocket || d.fuse == Fuse.Impact ? Vector3.zero : Random.insideUnitSphere * 8f;
        }

        private void FixedUpdate()
        {
            if (spent || stuck) return; Vector3 v = body.linearVelocity;
            if (data.thrustSpeed > 0f) { Vector3 f = transform.forward; v = f * Mathf.MoveTowards(Vector3.Dot(v, f), data.thrustSpeed, 160f * Time.fixedDeltaTime); body.linearVelocity = v; body.angularVelocity = Vector3.zero; }
            else if (data.fuse == Fuse.Impact && v.sqrMagnitude > 1f) body.MoveRotation(Quaternion.LookRotation(v));
            if (data.fuse != Fuse.Impact) return;
            float step = v.magnitude * Time.fixedDeltaTime * 1.1f; // 빠른 탄이 얇은 과녁을 뚫고 지나가지 않게 다음 걸음을 미리 본다
            if (step > 0.01f && Area.Ray(body.position, v, out RaycastHit hit, step, source) && hit.collider != shape && hit.collider != ignored) Explode(hit.point + hit.normal * 0.05f);
        }

        private void OnCollisionEnter(Collision c)
        {
            if (spent || stuck) return; ContactPoint p = c.GetContact(0); WeaponSounds.Play(SoundCue.Bounce, p.point, 0.2f, data);
            if (data.fuse == Fuse.Impact) Explode(p.point + p.normal * 0.05f);
            else if (data.fuse == Fuse.Stick || data.fuse == Fuse.Mine && p.normal.y > 0.6f) Stick(c.collider.transform, p.point, p.normal);
            else { body.linearVelocity *= 0.45f; body.linearDamping = 1.5f; body.angularDamping = 6f; } // 한 번 튀면 던진 자리 근처에 멎는다
        }

        /// <summary>맞은 면에 바닥을 대고 붙는다. 과녁이 움직이면 따라간다.</summary>
        private void Stick(Transform to, Vector3 point, Vector3 normal)
        {
            stuck = true; body.linearVelocity = Vector3.zero; body.angularVelocity = Vector3.zero; body.isKinematic = true; shape.enabled = false;
            Vector3 side = Vector3.ProjectOnPlane(transform.forward, normal); if (side.sqrMagnitude < 0.01f) side = Vector3.ProjectOnPlane(transform.right, normal);
            transform.SetPositionAndRotation(point + normal * data.halfHeight, Quaternion.LookRotation(side, normal));
            stuckTo = to; stuckPosition = to.InverseTransformPoint(transform.position); stuckRotation = Quaternion.Inverse(to.rotation) * transform.rotation;
            if (data.fuse == Fuse.Stick) fireAt = Time.time + data.fuseSeconds;
        }

        private void Update()
        {
            float now = Time.time; WeaponFx fx = WeaponFx.I;
            if (spent) { if (now >= doneAt) Return(); return; }
            if (transform.position.y < -200f) { spent = true; Return(); return; } // 땅 밖으로 떨어졌다
            if (stuck && stuckTo != null) transform.SetPositionAndRotation(stuckTo.TransformPoint(stuckPosition), stuckTo.rotation * stuckRotation);
            if (data.thrustSpeed > 0f && now >= nextTrail && fx != null)
            {
                nextTrail = now + 0.012f; Vector3 back = transform.position - transform.forward * 0.25f; fx.Flame(back, -transform.forward * 4f, 0.28f, 0.16f); fx.Puff(back, Random.insideUnitSphere * 0.4f, 0.45f, 1.1f, WeaponFx.Dust);
                if (now - born > RocketLife) { Explode(transform.position); return; }
            }
            if (now >= fireAt) { Explode(transform.position + Vector3.up * 0.1f); return; }
            if (!stuck || now < nextLook) return;
            nextLook = now + 0.15f;
            if (data.fuse == Fuse.Stick) { if (fx != null) fx.Flash(transform.position + transform.up * data.halfHeight, 0.12f, 0.06f, WeaponFx.Red); return; }
            if (!armed) { if (now - born < data.fuseSeconds) return; armed = true; WeaponSounds.Play(SoundCue.MineArmed, transform.position, 0.2f, data); }
            if (fx != null && Mathf.Repeat(now, 1.2f) < 0.15f) fx.Flash(transform.position + transform.up * data.halfHeight, 0.10f, 0.08f, WeaponFx.Red);
            if (fireAt == float.PositiveInfinity && Stepped()) fireAt = now + 0.25f;
        }

        /// <summary>지뢰를 놓은 사람이 아닌 누군가가 밟았다.</summary>
        private bool Stepped()
        {
            var near = Area.Gather(transform.position + Vector3.up * 0.2f, MineReach); for (int i = 0; i < near.Count; i++) if (source == null || !near[i].body.transform.IsChildOf(source.transform)) return true; return false;
        }

        private void Explode(Vector3 at)
        {
            if (spent) return; spent = true; Payload p = data.payload; Burst?.Invoke(data, at, source);
            WeaponSounds.Play(p == Payload.Smoke || p == Payload.Gas ? SoundCue.Hiss : p == Payload.Fire ? SoundCue.Ignite : p == Payload.Shock ? SoundCue.Zap : SoundCue.Explosion, at, p == Payload.Smoke || p == Payload.Gas ? 0.4f : 3f, data);
            if (data.damage > 0f || data.status != StatusKind.None && data.zoneRadius <= 0f) Area.Explode(at, data.radius, data.damage, data.damageType, data.status, data.statusSeconds, data.statusPerSecond, source);
            if (data.zoneRadius > 0f && AreaZones.I != null) AreaZones.I.Add(data, at, source);
            if (WeaponFx.I != null) WeaponFx.I.Explosion(at, data.radius, p);
            if (p == Payload.Smoke || p == Payload.Gas) doneAt = Time.time + data.zoneSeconds; else Return(); // 연막과 가스는 통이 남아 있는다
        }

        private void Return()
        {
            if (!body.isKinematic) { body.linearVelocity = Vector3.zero; body.angularVelocity = Vector3.zero; }
            gameObject.SetActive(false); pool[data].Push(this);
        }
    }
}
