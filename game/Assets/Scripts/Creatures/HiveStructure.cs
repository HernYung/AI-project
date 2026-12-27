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

        private static readonly List<HiveStructure> spires = new List<HiveStructure>();
        private Creature body;
        private int alive;
        private float nextAt, openAt;
        private NestMembrane film;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() => spires.Clear();

        /// <summary>이 자리의 교신이 막혔는가. 무전이 묻는다.</summary>
        public static bool Jams(Vector3 at) { foreach (HiveStructure s in spires) if ((s.transform.position - at).sqrMagnitude < s.reach * s.reach) return true; return false; }

        public int Alive => alive;

        private void Awake() { body = GetComponent<Creature>(); body.Died += Fallen; nextAt = Time.time + every * 0.5f; }
        private void Start() { if (work != Work.None) film = NestMembrane.Make(null, transform.position, body.data.radius * (work == Work.Nest ? 4f : 2.4f), work == Work.Egg ? 0.3f : 0.8f); } // 둘레 땅을 덮는 점막
        private void OnEnable() { if (work == Work.Spire) spires.Add(this); }
        private void OnDisable() => spires.Remove(this);
        private void OnDestroy() { if (film != null) film.Wither(4f); }
        private void Fallen(Creature c) { if (film != null) film.Wither(); spires.Remove(this); enabled = false; }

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
