using System.Collections.Generic;
using RPG.Audio;
using RPG.Effects;
using UnityEngine;

namespace RPG.Destruction
{
    /// <summary>떨어진 조각과 덩이. 덩이는 세게 부딪치면 다시 조각난다. 정한 수가 넘으면 오래된 것부터 가라앉아 사라진다.</summary>
    public class Rubble : MonoBehaviour
    {
        private const int Most = 110; private const float Life = 45f;
        private static readonly LinkedList<Rubble> all = new LinkedList<Rubble>();
        public static int Count => all.Count;
        /// <summary>오래된 것을 치우지 않고 더 놓을 수 있는 수.</summary>
        public static int Room => Most - all.Count;

        private Mesh mesh; private Rigidbody body; private List<(Mesh mesh, Vector3 at)> bits; private Material skin, core; private Color dust; private float born, sinkAt; private bool small, broken; private float nextSound;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => all.Clear();

        public static Rubble Add(Mesh mesh, Vector3 at, Quaternion turn, Material skin, Material core, float mass, Vector3 speed, bool small, List<(Mesh, Vector3)> bits = null, Color dust = default)
        {
            while (all.Count >= Most) { Rubble old = all.First.Value; all.RemoveFirst(); if (old != null) Destroy(old.gameObject); }
            var go = new GameObject(small ? "Rubble_rock" : "Fall_rock"); go.transform.SetPositionAndRotation(at, turn); go.AddComponent<MeshFilter>().sharedMesh = mesh; var r = go.AddComponent<MeshRenderer>(); r.sharedMaterials = new[] { skin, core != null ? core : skin };
            var c = go.AddComponent<MeshCollider>(); c.convex = true; c.sharedMesh = mesh; var b = go.AddComponent<Rigidbody>(); b.mass = Mathf.Clamp(mass, 2f, 4000f); b.linearVelocity = speed; b.angularVelocity = small ? Random.insideUnitSphere * 5f : Vector3.zero; b.collisionDetectionMode = small ? CollisionDetectionMode.Discrete : CollisionDetectionMode.ContinuousSpeculative; b.interpolation = RigidbodyInterpolation.Interpolate;
            var u = go.AddComponent<Rubble>(); u.mesh = mesh; u.body = b; u.bits = bits; u.skin = skin; u.core = core; u.dust = dust; u.small = small; u.born = Time.time; u.sinkAt = Time.time + Life * Random.Range(0.8f, 1.2f); if (bits != null) foreach (Rubble o in all) if (o != null && o.small) Physics.IgnoreCollision(c, o.GetComponent<Collider>()); all.AddLast(u); return u; // 덩이는 제가 떨군 잔해 위에 얹히지 않는다
        }

        private void OnDestroy() { all.Remove(this); if (mesh != null) Destroy(mesh); if (bits != null && !broken) foreach (var b in bits) Destroy(b.mesh); }

        private void OnCollisionEnter(Collision c)
        {
            float v = c.relativeVelocity.magnitude; if (v > 1.2f && Time.time > nextSound && Sound.Ready) { nextSound = Time.time + 0.4f; Sound.Play("impact/rock", transform.position, Mathf.Clamp(v * (small ? 0.05f : 0.25f), 0.08f, 1.4f), small ? Random.Range(1f, 1.35f) : 0.5f); }
            if (bits != null && v > 1.8f && Time.time > born + 0.08f) Shatter(c.GetContact(0).point);
        }

        private void Shatter(Vector3 at)
        {
            if (broken) return; broken = true; Vector3 vel = body.linearVelocity;
            foreach (var b in bits) { Vector3 p = transform.TransformPoint(b.at); float near = Mathf.Clamp01(1f - Vector3.Distance(p, at) / 2.5f); Add(b.mesh, p, transform.rotation, skin, core, 60f, vel * 0.55f + (p - at).normalized * (0.6f + near * 1.6f), true); }
            for (int i = 0; i < 7; i++) { Vector3 d = Random.insideUnitSphere; d.y = Mathf.Abs(d.y) * 0.5f; Fx.Puff(at + d * 0.6f, d * 2.2f, 0.8f, 2.6f, new Color(dust.r, dust.g, dust.b, 0.7f)); } Destroy(gameObject);
        }

        private void Update()
        {
            if (bits != null && !broken && Time.time > born + 1.1f && body.linearVelocity.sqrMagnitude < 0.3f) { Shatter(transform.position + Vector3.down * 0.5f); return; } // 어딘가 걸쳐 섰으면 제 무게로 부서진다
            if (Time.time < sinkAt) return; if (!body.isKinematic) { body.isKinematic = true; GetComponent<Collider>().enabled = false; sinkAt = Time.time; } transform.position += Vector3.down * (0.12f * Time.deltaTime); if (Time.time > sinkAt + 6f) Destroy(gameObject);
        }
    }
}
