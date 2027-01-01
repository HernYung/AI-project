using System;
using RPG.Growth;
using RPG.Machines;
using RPG.Weapons;
using UnityEngine;

namespace RPG.Items
{
    /// <summary>
    /// 캘 수 있는 광맥. 겉에 빛이 새는 결(OreSeam)이 하나 있어, 거기를 대고 캐면 빠르고 이어 맞힐수록 더 빨라진다. 채광기·천공기가 닿으면(HeldTool.Mined) 금이 가고, 조금씩 덩어리가 튀어나오다 마지막에 깨진다. 폭발에도 깨진다.
    /// 장면의 Ore_…Vein 모형에 이 부품이 없으면 처음 캘 때 저절로 붙는다(Ore_IronVein → ore_iron).
    /// </summary>
    public class OreVein : MonoBehaviour, IDamageable, RPG.Core.ISaved, RPG.Interaction.IInteractable
    {
        public ItemData item;
        [Tooltip("모두 몇 덩이가 나오는가")] public int chunks = 6;
        [Tooltip("한 덩이를 떼는 데 드는 양. 채광기는 초당 power(20)만큼 캔다")] public float toughness = 30f;

        [Tooltip("다 캔 뒤 이만큼 날이 지나면 다시 자란다. 0이면 사라진다")] public int regrowDays;
        private int brokeDay; private float nextGrow;

        public int Left { get; private set; }
        /// <summary>바라보면 무엇인지와 캐는 방법만 알려 준다. 누르는 것은 없다.</summary>
        public string Prompt => item == null || Left <= 0 ? "" : HeldTool.InHand != null && HeldTool.InHand.kind == HeldTool.Kind.Miner ? $"{item.displayName} 광맥: 방아쇠를 누르고 있으면 캔다" : $"{item.displayName} 광맥: 채광기로 캔다";
        public bool CanInteract => false;
        public void Interact(RPG.Interaction.Interactor who) { }
        /// <summary>다음 덩이가 떨어질 때까지 0~1.</summary>
        public float Crack => done / toughness;
        /// <summary>덩이가 나올 때(맥, 튀어나온 물건)와 맥이 다 깨졌을 때.</summary>
        public static event Action<OreVein, Pickup> Chipped;
        public static event Action<OreVein> Broken;

        /// <summary>결을 이어 맞힌 덩이 수와, 그 덕에 캐는 빠르기.</summary>
        public int Streak { get; private set; }
        public static float Haste(int streak) => 1.7f + 0.3f * Mathf.Min(streak, 5);
        /// <summary>지금 채광기가 결에 닿아 있다.</summary>
        public bool OnSeam { get; private set; }
        public OreSeam Seam { get; private set; }
        /// <summary>한 번도 결을 놓치지 않고 다 캤다: 덩이 하나가 더 나온다.</summary>
        public static event Action<OreVein> Clean;
        /// <summary>이 컴퓨터의 사람이 지금 캐고 있는 광맥.</summary>
        public static OreVein Working { get; private set; }
        private int onSeamChips, taken; private float lastSeam = float.NegativeInfinity, lastHit = float.NegativeInfinity; private bool byTool;

        private const float MinePerHit = 3f; // HeldTool은 0.15초마다 부른다: 초당 20
        private Collider hull;
        private Vector3 full;
        private float done;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Chipped = null; Broken = null; Clean = null; Working = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Listen() { HeldTool.Mined -= Mine; HeldTool.Mined += Mine; }

        private static void Mine(Collider c, Vector3 at)
        {
            OreVein v = c.GetComponentInParent<OreVein>(); if (v == null) v = Dress(c.transform); if (v != null) v.Dig(at);
        }

        /// <summary>채광기가 한 번(0.15초) 닿았다.</summary>
        private void Dig(Vector3 at)
        {
            if (Left <= 0 || item == null) return; float now = Time.time; Working = this; byTool = true; lastHit = now; if (Seam == null) Seam = OreSeam.Open(this, hull, at);
            OnSeam = Seam != null && Seam.Near(at); if (OnSeam) lastSeam = now; else if (now - lastSeam > 1.6f) Streak = 0; // 잠깐 벗어난 것은 봐준다
            if (Seam != null) Seam.Aim(OnSeam); RPG.Core.Feel.Hum(OnSeam ? 1f : 0.55f); RPG.Core.Feel.Rumble(OnSeam ? 0.3f : 0.12f, OnSeam ? 0.35f : 0.2f, 0.2f);
            Hit(MinePerHit * StatSheet.Player[Stat.MineSpeed] * (OnSeam ? Haste(Streak) : 1f), at); byTool = false;
        }
        private void Update() { if (Left <= 0) { if (regrowDays > 0) Grow(); return; } if (Working == this && Time.time - lastHit > 0.5f) { OnSeam = false; if (Seam != null) Seam.Aim(false); if (Time.time - lastHit > 4f) { Working = null; Streak = 0; } } if (Seam == null) return; Seam.Grow(Crack);
            // 결이 손 닿지 않는 데로 밀려났으면 보이는 자리로 옮겨 준다
            if (Working == this && Time.time - Mathf.Max(lastSeam, lookAgain) > 0.7f) { lookAgain = Time.time; if (!Seam.InSight()) Seam.Move(Seam.transform.position); }
        }
        private float lookAgain;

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

        [Serializable] private struct Kept { public int left, day; public float done; }
        public string Capture() => JsonUtility.ToJson(new Kept { left = Left, done = done, day = brokeDay });
        /// <summary>캐다 만 만큼 되살린다. 저장하지 않으면 불러올 때마다 다시 가득 찬다.</summary>
        public void Restore(string state) { var k = JsonUtility.FromJson<Kept>(state); Left = Mathf.Clamp(k.left, regrowDays > 0 ? 0 : 1, chunks); done = k.done; brokeDay = k.day; Shrink(); Stand(Left > 0); }
        /// <summary>다 캔 자리는 비어 보이고, 날이 차면 다시 솟는다(재결정).</summary>
        private void Stand(bool on) { foreach (Renderer r in GetComponentsInChildren<Renderer>(true)) r.enabled = on; foreach (Collider c in GetComponentsInChildren<Collider>(true)) c.enabled = on; }
        private void Grow() { if (Time.time < nextGrow || RPG.Coop.Party.Guest) return; nextGrow = Time.time + 5f; RPG.World.DayCycle t = RPG.World.DayCycle.I; float gap = float.MaxValue; foreach (RPG.Creatures.PlayerHealth p in RPG.Creatures.PlayerHealth.All) if (p != null) gap = Mathf.Min(gap, Vector3.Distance(p.transform.position, transform.position)); if (t == null || t.Day < brokeDay + regrowDays || gap < 60f) return; Left = chunks; done = 0f; taken = onSeamChips = Streak = 0; moved = -1; Shrink(); Stand(true); RPG.Story.StoryEvents.Raise("vein.regrown"); }
        private void Shrink() => transform.localScale = full * Mathf.Lerp(0.55f, 1f, (Left - done / toughness) / chunks); // 캘수록 줄어든다

        private void Awake() { Left = chunks; full = transform.localScale; hull = GetComponentInChildren<Collider>(); }

        public void TakeDamage(in DamageInfo hit) { if (hit.type == DamageType.Blast) Hit(hit.amount * 0.5f, hit.point); }

        public void Hit(float amount, Vector3 at)
        {
            if (Left <= 0 || item == null) return; done += amount;
            while (done >= toughness && Left > 0) { done -= toughness; Left--; taken++; if (byTool && Time.time - lastSeam < 0.4f) { Streak++; onSeamChips++; } Chip(at); }
            if (Left <= 0) Shatter(at); else { Shrink(); if (byTool && Seam != null && Crack < 0.5f && moved != Left) { moved = Left; Seam.Move(at); } }
        }

        private int moved = -1;

        private void Chip(Vector3 at)
        {
            Vector3 mid = hull != null ? hull.bounds.center : transform.position, away = at - mid; away.y = 0f; away = away.sqrMagnitude > 0.001f ? away.normalized : transform.forward;
            Pickup p = Pickup.Spawn(item, 1, at + away * 0.25f + Vector3.up * 0.2f, away * UnityEngine.Random.Range(1.2f, 2f) + Vector3.up * UnityEngine.Random.Range(1.5f, 2.6f));
            if (WeaponFx.I != null) { WeaponFx.I.Sparks(at, away, 10, 5f, WeaponFx.Hot); WeaponFx.I.Puff(at, Vector3.up * 0.7f, 0.45f, 1.1f, WeaponFx.Dust); } WeaponSounds.Play(SoundCue.Bounce, at, 0.28f * StatSheet.Player[Stat.MineNoise]); if (byTool) Snap(at, away, p); Chipped?.Invoke(this, p);
        }

        private static readonly int[] tune = { 0, 2, 4, 7, 9, 12 }; // 다섯 음 가락: 이어 맞힐수록 올라간다
        /// <summary>덩이가 떨어지는 순간의 손맛: 소리의 음이 오르고, 손과 눈이 툭 튀고, 덩이가 집진구로 빨려 온다.</summary>
        private void Snap(Vector3 at, Vector3 away, Pickup p)
        {
            int n = Mathf.Min(Streak, tune.Length - 1); RPG.Audio.Sound.Play("feel/chip", at, 0.7f + 0.06f * n, Mathf.Pow(2f, tune[n] / 12f)); float k = 0.6f + 0.1f * n; RPG.Core.Feel.Thump(new Vector3(-16f * k, UnityEngine.Random.Range(-7f, 7f) * k, UnityEngine.Random.Range(-9f, 9f) * k)); RPG.Core.Feel.Shake(0.22f * k, 0.5f); RPG.Core.Feel.Rumble(0.7f, 0.4f, 0.09f);
            HeldTool t = HeldTool.InHand; if (t == null) return; t.Jolt(new Vector3(0f, 0.25f, -0.9f) * k, new Vector3(-50f, UnityEngine.Random.Range(-18f, 18f), 0f) * k); if (p != null && (!t.Scripted || Suction.InScript)) Suction.Pull(p, t.tip != null ? t.tip : t.transform);
        }

        private void Shatter(Vector3 last)
        {
            Vector3 at = hull != null ? hull.bounds.center : transform.position; float size = hull != null ? hull.bounds.extents.magnitude : 0.5f;
            if (WeaponFx.I != null) for (int i = 0; i < 8; i++) WeaponFx.I.Puff(at + UnityEngine.Random.insideUnitSphere * size * 0.6f, UnityEngine.Random.insideUnitSphere + Vector3.up * 0.5f, size * 0.8f, 1.8f, WeaponFx.Dust);
            if (byTool)
            {
                RPG.Audio.Sound.Play("feel/break", at); RPG.Core.Feel.Shake(0.55f, 0.7f); RPG.Core.Feel.Thump(new Vector3(-26f, 0f, UnityEngine.Random.Range(-10f, 10f))); RPG.Core.Feel.Rumble(0.9f, 0.6f, 0.18f); WeaponSounds.Play(SoundCue.Bounce, at, 0.5f * StatSheet.Player[Stat.MineNoise]);
                if (taken >= 2 && onSeamChips >= taken - 1) { Pickup more = Pickup.Spawn(item, 1, last + Vector3.up * 0.3f, Vector3.up * 2.4f); HeldTool t = HeldTool.InHand; if (more != null && t != null && (!t.Scripted || Suction.InScript)) Suction.Pull(more, t.tip != null ? t.tip : t.transform); Clean?.Invoke(this); RPG.UI.Hud.Notice("결을 따라 깨끗하게 떼어 냈다: 한 덩이 더", false, 3f); }
            }
            if (Working == this) Working = null; Broken?.Invoke(this); if (regrowDays <= 0) { Destroy(gameObject); return; } brokeDay = RPG.World.DayCycle.I != null ? RPG.World.DayCycle.I.Day : 1; if (Seam != null) { Destroy(Seam.gameObject); Seam = null; } Stand(false);
        }
    }
}
