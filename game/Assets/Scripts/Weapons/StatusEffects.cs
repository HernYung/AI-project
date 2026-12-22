using UnityEngine;

namespace RPG.Weapons
{
    /// <summary>지속 효과: 불탐, 중독, 마비.</summary>
    public enum StatusKind { None, Burning, Poisoned, Stunned }

    /// <summary>대상에 걸린 지속 효과. 처음 걸릴 때 저절로 붙고, 남은 효과가 없으면 멈춘다. 마비는 Has(Stunned)를 대상이 스스로 본다.</summary>
    public class StatusEffects : MonoBehaviour
    {
        private const float TickSeconds = 0.5f;
        private readonly float[] until = new float[4], perSecond = new float[4];
        private IDamageable target;
        private Collider body;
        private GameObject source;
        private float nextTick, nextFx;

        public bool Has(StatusKind kind) => Time.time < until[(int)kind];

        public static void Apply(Component on, StatusKind kind, float seconds, float perSecond, GameObject source)
        {
            if (kind == StatusKind.None || seconds <= 0f || on == null) return;
            if (!on.TryGetComponent(out StatusEffects s)) s = on.gameObject.AddComponent<StatusEffects>();
            int k = (int)kind; bool fresh = !s.Has(kind);
            s.until[k] = Mathf.Max(s.until[k], Time.time + seconds); s.perSecond[k] = fresh ? perSecond : Mathf.Max(s.perSecond[k], perSecond);
            s.source = source; if (!s.enabled) { s.enabled = true; s.nextTick = Time.time + TickSeconds; }
        }

        public void Clear() { for (int i = 0; i < until.Length; i++) until[i] = 0f; }

        private void Awake() { target = GetComponent<IDamageable>(); body = GetComponentInChildren<Collider>(); nextTick = Time.time + TickSeconds; }

        private void Update()
        {
            bool burn = Has(StatusKind.Burning), poison = Has(StatusKind.Poisoned), stun = Has(StatusKind.Stunned);
            if (!burn && !poison && !stun) { enabled = false; return; }
            if (Time.time >= nextTick)
            {
                nextTick = Time.time + TickSeconds;
                if (burn) Hurt(StatusKind.Burning, DamageType.Fire);
                if (poison) Hurt(StatusKind.Poisoned, DamageType.Poison);
            }
            if (Time.time < nextFx || body == null || WeaponFx.I == null) return;
            nextFx = Time.time + 0.06f; Bounds b = body.bounds; Vector3 at = b.center + Vector3.Scale(Random.insideUnitSphere, b.extents);
            if (burn) WeaponFx.I.Flame(at, Vector3.up * 1.2f, 0.35f, 0.45f);
            if (poison && Random.value < 0.3f) WeaponFx.I.Puff(at, Vector3.up * 0.4f, 0.35f, 1f, WeaponFx.Gas);
            if (stun) WeaponFx.I.Sparks(at, Vector3.up, 2, 2f, WeaponFx.Coil);
        }

        private void Hurt(StatusKind kind, DamageType type)
        {
            Vector3 at = body != null ? body.bounds.center : transform.position;
            target?.TakeDamage(new DamageInfo { amount = perSecond[(int)kind] * TickSeconds, type = type, point = at, direction = Vector3.up, source = source });
        }
    }
}
