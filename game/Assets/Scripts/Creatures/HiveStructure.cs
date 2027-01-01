using System;
using System.Collections.Generic;
using RPG.Effects;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>
    /// 군체 구조물의 일. 체력과 죽음은 같은 오브젝트의 Creature(붙박이)가 맡고, 포탑은 Creature만으로 돈다.
    /// 알 = 다가오면 열려 한 번 내보낸다. 둥지 = 살아 있는 동안 계속 내보낸다. 첨탑 = 서 있는 동안 둘레의 교신을 막는다. 방벽 = 막고 서 있다.
    /// </summary>
    [RequireComponent(typeof(Creature))]
    public class HiveStructure : MonoBehaviour
    {
        public enum Work { None, Egg, Nest, Spire }
        public Work work;
        [Tooltip("내보내는 종")] public CreatureData[] brood = Array.Empty<CreatureData>();
        [Tooltip("둥지: 함께 살아 있을 수 있는 수. 알: 한 번에 나오는 수")] public int most = 6;
        [Tooltip("둥지: 내보내는 사이(초)")] public float every = 9f;
        [Tooltip("알: 열리는 거리. 둥지: 일하기 시작하는 거리. 첨탑: 교신을 막는 거리")] public float reach = 60f;

        private static readonly List<HiveStructure> spires = new List<HiveStructure>(), standing = new List<HiveStructure>();
        /// <summary>살아 있는 둥지와 첨탑.</summary>
        public static IReadOnlyList<HiveStructure> Standing => standing;
        /// <summary>공책에 적는 이름. 놓인 자리로 가른다.</summary>
        public string Key { get; private set; }
        private Creature body;
        private int alive;
        private float nextAt, openAt;
        private NestMembrane film;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { spires.Clear(); standing.Clear(); }

        /// <summary>이 자리의 교신이 막혔는가. 무전이 묻는다.</summary>
        public static bool Jams(Vector3 at) { foreach (HiveStructure s in spires) if ((s.transform.position - at).sqrMagnitude < s.reach * s.reach) return true; return false; }

        public int Alive => alive;

        private void Awake() { Key = $"{RPG.World.Frontier.Gone}{work}.{Mathf.RoundToInt(transform.position.x)}.{Mathf.RoundToInt(transform.position.z)}"; body = GetComponent<Creature>(); body.Died += Fallen; nextAt = Time.time + every * 0.5f; }
        private void Start() { if (work != Work.None) film = NestMembrane.Make(null, transform.position, body.data.radius * (work == Work.Nest ? 4f : 2.4f), work == Work.Egg ? 0.3f : 0.8f); } // 둘레 땅을 덮는 점막
        private void OnEnable() { if (work == Work.Spire) spires.Add(this); if (work == Work.Spire || work == Work.Nest) standing.Add(this); }
        private void OnDisable() { spires.Remove(this); standing.Remove(this); }
        private void OnDestroy() { if (film != null) film.Wither(4f); }
        private void Fallen(Creature c) { if (film != null) film.Wither(); enabled = false; RPG.World.Frontier.Fell(this); if (work == Work.Spire || work == Work.Nest) StartCoroutine(Topple()); }

        /// <summary>무너지는 무게: 부러지는 순간 밑동에서, 윗부분이 땅에 닿는 순간 누운 자리를 따라 흙먼지가 오르고 땅이 울린다.</summary>
        private System.Collections.IEnumerator Topple()
        {
            Vector3 foot = transform.position; var parts = new List<Renderer>(); foreach (Renderer r in GetComponentsInChildren<Renderer>()) if (r is MeshRenderer || r is SkinnedMeshRenderer) parts.Add(r);
            float Top() { float y = 0f; foreach (Renderer r in parts) if (r != null && r.enabled) y = Mathf.Max(y, r.bounds.max.y - foot.y); return y; }
            bool spire = work == Work.Spire; float tall = Top(), from = Time.time; Dust(foot, foot, spire ? 5f : 3.5f, 7); RPG.Audio.Sound.Play("impact/collapse", foot + Vector3.up * tall * 0.4f, 1f, 0.9f);
            while (Time.time < from + (spire ? 3.4f : 2.6f) && (Time.time < from + 1f || Top() > tall * 0.45f)) yield return null;
            Vector3 end = foot; float far = 0f; foreach (Renderer r in parts) { if (r == null || !r.enabled) continue; Vector3 c = r.bounds.center - foot, e = r.bounds.extents * 0.7f, d = new Vector3(c.x + Mathf.Sign(c.x) * e.x, 0f, c.z + Mathf.Sign(c.z) * e.z); if (d.magnitude > far) { far = d.magnitude; end = foot + d; } } if (CreatureWorld.Ground(end, 20f, 30f, out RaycastHit g)) end = g.point;
            Dust(foot, end, spire ? 11f : 6f, spire ? 26 : 12); RPG.Audio.Sound.Play("impact/collapse", end, 1f, 0.7f); float gap = PlayerHealth.I != null ? Vector3.Distance(PlayerHealth.I.transform.position, end) : 99f; RPG.Core.Feel.Shake(Mathf.Lerp(0.9f, 0.1f, gap / 90f), 1.2f); Debug.Log($"[Hive] {work} 무너짐: {Time.time - from:F1}초, 누운 길이 {far:F0}m, 높이 {tall:F0} → {Top():F0}m");
        }
        private static void Dust(Vector3 a, Vector3 b, float size, int n)
        {
            if (RPG.Weapons.WeaponFx.I == null) return; var pale = new Color32(186, 148, 118, 165); for (int i = 0; i < n; i++) { Vector3 side = Random.insideUnitSphere; side.y = Mathf.Abs(side.y) * 0.5f; RPG.Weapons.WeaponFx.I.Puff(Vector3.Lerp(a, b, n > 1 ? i / (n - 1f) : 0f) + side * size * 0.35f + Vector3.up * size * 0.2f, side * 5f + Vector3.up * 1.6f, size * Random.Range(0.7f, 1.2f), Random.Range(3.5f, 6f), pale); }
        }

        private void Update()
        {
            if (work != Work.Egg && work != Work.Nest || Time.time < nextAt || body.Prey == null || RPG.Coop.Party.Guest) return; nextAt = Time.time + 0.25f; float gap = body.PlayerGap;
            if (work == Work.Egg)
            {
                if (openAt <= 0f) { if (gap < reach) { openAt = Time.time + 0.7f * body.body.Play(CreatureClip.Emerge, 0.1f, true); nextAt = openAt; } return; }
                for (int i = 0; i < RPG.Coop.Party.Many(most); i++) Hatch(); Fx.Spores(body.body.Chest, 1.5f); enabled = false; body.Explode(); return; // 빈 껍질은 곧 시들어 가라앉는다
            }
            nextAt = Time.time + every * Random.Range(0.8f, 1.2f); if (gap < reach && alive < RPG.Coop.Party.Many(most)) Hatch();
        }

        /// <summary>둘레로 하나 내보내고, 플레이어가 있는 쪽을 알려 준다.</summary>
        private void Hatch()
        {
            if (brood.Length == 0) return; CreatureData d = brood[Random.Range(0, brood.Length)]; float yaw = Random.Range(0f, 360f); Vector3 at = transform.position + Quaternion.Euler(0f, yaw, 0f) * Vector3.forward * (body.data.radius + d.radius + 0.4f);
            if (CreatureWorld.Ground(at, 1.5f, 6f, out RaycastHit g)) at = g.point; Creature c = CreatureWorld.Spawn(d, at, yaw); if (c == null) return; alive++; c.Died += Gone; if (!body.Prey.Dead) c.Rally(body.Prey.transform.position);
        }

        private void Gone(Creature c) { c.Died -= Gone; alive--; }
    }
}
