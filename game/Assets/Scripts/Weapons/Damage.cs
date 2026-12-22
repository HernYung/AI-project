using System.Collections.Generic;
using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>피해 종류: 관통, 폭발, 화염, 독, 전기.</summary>
    public enum DamageType { Pierce, Blast, Fire, Poison, Shock }

    public struct DamageInfo
    {
        public float amount;
        public DamageType type;
        public Vector3 point, direction;
        public GameObject source;
    }

    /// <summary>피해를 받는 대상. 콜라이더가 있는 오브젝트나 그 부모에 붙인다.</summary>
    public interface IDamageable
    {
        void TakeDamage(in DamageInfo hit);
    }

    /// <summary>둘레의 피해 대상을 찾고 폭발 피해를 나눠 준다. 결과 목록은 돌려쓰므로 받은 자리에서 바로 쓴다.</summary>
    public static class Area
    {
        public struct Victim { public IDamageable target; public Component body; public Vector3 point; public float distance; public bool covered; }

        private static readonly Collider[] overlap = new Collider[256];
        private static readonly List<Victim> found = new List<Victim>(64);

        /// <summary>반경 안의 대상. 대상마다 한 번만 담는다. covered = 사이에 벽이 있다.</summary>
        public static List<Victim> Gather(Vector3 at, float radius)
        {
            found.Clear();
            int n = Physics.OverlapSphereNonAlloc(at, radius, overlap, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                IDamageable target = overlap[i].GetComponentInParent<IDamageable>(); if (target == null) continue;
                Vector3 point = overlap[i].bounds.ClosestPoint(at); float d = Vector3.Distance(at, point); int old = -1;
                for (int k = 0; k < found.Count; k++) if (ReferenceEquals(found[k].target, target)) old = k;
                if (old >= 0 && found[old].distance <= d) continue;
                var v = new Victim { target = target, body = (Component)target, point = point, distance = d };
                if (old >= 0) found[old] = v; else found.Add(v);
            }
            for (int k = 0; k < found.Count; k++)
            {
                Victim v = found[k]; Vector3 mid = v.body.GetComponentInChildren<Collider>().bounds.center;
                v.covered = !Sees(at, v.point, v.body) && !Sees(at, mid, v.body); found[k] = v;
            }
            return found;
        }

        /// <summary>a에서 대상의 b 자리까지 다른 물체에 막히지 않는가. source = 쏜 사람(그 몸은 막지 않는다).</summary>
        public static bool Sees(Vector3 a, Vector3 b, Component target, GameObject source = null) =>
            !Ray(a, b - a, out RaycastHit hit, Vector3.Distance(a, b), source) || hit.collider.transform.IsChildOf(target.transform) || hit.rigidbody != null;

        /// <summary>쏜 사람(source)의 콜라이더를 건너뛰는 레이. 눈이 제 몸 캡슐에 붙어 있어 내려다보고 쏘면 제 몸이 먼저 맞기 때문이다. 처음 맞은 것이 제 것이면 그 너머를 다시 본다.</summary>
        public static bool Ray(Vector3 from, Vector3 dir, out RaycastHit hit, float range, GameObject source)
        {
            dir.Normalize(); float gone = 0f;
            for (int guard = 0; guard < 8 && gone < range; guard++)
            {
                if (!Physics.Raycast(from + dir * gone, dir, out hit, range - gone, ~0, QueryTriggerInteraction.Ignore)) return false;
                hit.distance += gone; if (!Owns(source, hit.collider)) return true; gone = hit.distance + 0.005f;
            }
            hit = default; return false;
        }

        /// <summary>이 콜라이더가 source의 몸인가.</summary>
        public static bool Owns(GameObject source, Collider c) => source != null && c.transform.IsChildOf(source.transform);

        /// <summary>가운데서 멀수록 약해지는 폭발. 벽 뒤는 1/4만 받는다. 움직이는 물체는 밀어낸다.</summary>
        public static void Explode(Vector3 at, float radius, float damage, DamageType type, StatusKind status, float statusSeconds, float statusPerSecond, GameObject source)
        {
            var list = Gather(at, radius);
            for (int i = 0; i < list.Count; i++)
            {
                Victim v = list[i]; float k = Mathf.Lerp(1f, 0.25f, v.distance / radius) * (v.covered ? 0.25f : 1f);
                v.target.TakeDamage(new DamageInfo { amount = damage * k, type = type, point = v.point, direction = (v.point - at).normalized, source = source });
                if (!v.covered) StatusEffects.Apply(v.body, status, statusSeconds, statusPerSecond, source);
            }
            int n = Physics.OverlapSphereNonAlloc(at, radius, overlap, ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++) { Rigidbody rb = overlap[i].attachedRigidbody; if (rb != null && !rb.isKinematic) rb.AddExplosionForce(damage * 0.03f * Mathf.Min(rb.mass, 40f), at, radius, 0.3f, ForceMode.Impulse); }
        }
    }
}
