using System;
using RPG.Machines;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 캘 수 있는 광맥. 채광기·천공기가 닿으면(HeldTool.Mined) 금이 가고, 조금씩 덩어리가 튀어나오다 마지막에 깨진다. 폭발에도 깨진다.
    /// 장면의 Ore_…Vein 모형에 이 부품이 없으면 처음 캘 때 저절로 붙는다(Ore_IronVein → ore_iron).
    /// </summary>
    public class OreVein : MonoBehaviour, IDamageable, RPG.Core.ISaved, RPG.Interaction.IInteractable
    {
        public ItemData item;
        [Tooltip("모두 몇 덩이가 나오는가")] public int chunks = 6;
        [Tooltip("한 덩이를 떼는 데 드는 양. 채광기는 초당 power(20)만큼 캔다")] public float toughness = 30f;

        public int Left { get; private set; }
        /// <summary>바라보면 무엇인지와 캐는 방법만 알려 준다. 누르는 것은 없다.</summary>
        public string Prompt => item == null ? "" : HeldTool.InHand != null && HeldTool.InHand.kind == HeldTool.Kind.Miner ? $"{item.displayName} 광맥: 방아쇠를 누르고 있으면 캔다" : $"{item.displayName} 광맥: 채광기로 캔다";
        public bool CanInteract => false;
        public void Interact(RPG.Interaction.Interactor who) { }
        /// <summary>다음 덩이가 떨어질 때까지 0~1.</summary>
        public float Crack => done / toughness;
        /// <summary>덩이가 나올 때(맥, 튀어나온 물건)와 맥이 다 깨졌을 때.</summary>
        public static event Action<OreVein, Pickup> Chipped;
        public static event Action<OreVein> Broken;

        private const float MinePerHit = 3f; // HeldTool은 0.15초마다 부른다: 초당 20
        private Collider hull;
        private Vector3 full;
        private float done;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Chipped = null; Broken = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Listen() { HeldTool.Mined -= Mine; HeldTool.Mined += Mine; }

        private static void Mine(Collider c, Vector3 at)
        {
            OreVein v = c.GetComponentInParent<OreVein>(); if (v == null) v = Dress(c.transform); if (v != null) v.Hit(MinePerHit, at);
        }

        private static OreVein Dress(Transform t)
        {
            for (; t != null; t = t.parent)
            {
                if (!t.name.StartsWith("Ore_", StringComparison.Ordinal)) continue; int end = t.name.IndexOf("Vein", StringComparison.Ordinal); if (end < 0) return null;
                while (t.parent != null && t.parent.name.StartsWith(t.name.Substring(0, end + 4), StringComparison.Ordinal)) t = t.parent; // 프리팹 뿌리와 안의 모형이 같은 이름이다. 뿌리째 부서져야 한다
                ItemData ore = ItemBook.Find("ore_" + t.name.Substring(4, end - 4).ToLowerInvariant()); if (ore == null) return null; var v = t.gameObject.AddComponent<OreVein>(); v.item = ore; return v;
            }
            return null;
        }

        [Serializable] private struct Kept { public int left; public float done; }
        public string Capture() => JsonUtility.ToJson(new Kept { left = Left, done = done });
        /// <summary>캐다 만 만큼 되살린다. 저장하지 않으면 불러올 때마다 다시 가득 찬다.</summary>
        public void Restore(string state) { var k = JsonUtility.FromJson<Kept>(state); Left = Mathf.Clamp(k.left, 1, chunks); done = k.done; Shrink(); }
        private void Shrink() => transform.localScale = full * Mathf.Lerp(0.55f, 1f, (Left - done / toughness) / chunks); // 캘수록 줄어든다

        private void Awake() { Left = chunks; full = transform.localScale; hull = GetComponentInChildren<Collider>(); }

        public void TakeDamage(in DamageInfo hit) { if (hit.type == DamageType.Blast) Hit(hit.amount * 0.5f, hit.point); }

        public void Hit(float amount, Vector3 at)
        {
            if (Left <= 0 || item == null) return; done += amount;
            while (done >= toughness && Left > 0) { done -= toughness; Left--; Chip(at); }
            if (Left <= 0) Shatter(); else Shrink();
        }

        private void Chip(Vector3 at)
        {
            Vector3 mid = hull != null ? hull.bounds.center : transform.position, away = at - mid; away.y = 0f; away = away.sqrMagnitude > 0.001f ? away.normalized : transform.forward;
            Pickup p = Pickup.Spawn(item, 1, at + away * 0.25f + Vector3.up * 0.2f, away * UnityEngine.Random.Range(1.2f, 2f) + Vector3.up * UnityEngine.Random.Range(1.5f, 2.6f));
            if (WeaponFx.I != null) { WeaponFx.I.Sparks(at, away, 10, 5f, WeaponFx.Hot); WeaponFx.I.Puff(at, Vector3.up * 0.7f, 0.45f, 1.1f, WeaponFx.Dust); } WeaponSounds.Play(SoundCue.Bounce, at, 0.3f); Chipped?.Invoke(this, p);
        }

        private void Shatter()
        {
            Vector3 at = hull != null ? hull.bounds.center : transform.position; float size = hull != null ? hull.bounds.extents.magnitude : 0.5f;
            if (WeaponFx.I != null) for (int i = 0; i < 8; i++) WeaponFx.I.Puff(at + UnityEngine.Random.insideUnitSphere * size * 0.6f, UnityEngine.Random.insideUnitSphere + Vector3.up * 0.5f, size * 0.8f, 1.8f, WeaponFx.Dust);
            Broken?.Invoke(this); Destroy(gameObject);
        }
    }
}
