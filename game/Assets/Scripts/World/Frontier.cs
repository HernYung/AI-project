using RPG.Creatures;
using RPG.Growth;
using RPG.Items;
using RPG.Story;
using RPG.UI;
using RPG.Weapons;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 첫 지역을 되찾는 일. 발로 가 본 땅은 안개가 걷히고, 군체의 둥지와 첨탑이 덮은 땅은 그것을 부숴야 걷힌다(LVL-0005).
    /// 일어난 일은 모두 이야기의 공책(StoryEvents)에 적어 저장과 함께 하기가 저절로 따라온다:
    /// land.구역, hive.gone.종류.자리(하나씩), hive.nest.fallen / hive.spire.fallen(센 수).
    /// </summary>
    public class Frontier : MonoBehaviour
    {
        public const string NestFallen = "hive.nest.fallen", SpireFallen = "hive.spire.fallen", Gone = "hive.gone.";
        /// <summary>처음 가 본 땅, 둥지, 첨탑에서 얻는 에너지.</summary>
        public const int LandWorth = 15, NestWorth = 60, SpireWorth = 200;
        /// <summary>이 장면의 구역 수. 0이면 넓은 땅이 아니다.</summary>
        public static int Lands => CampFog.I != null ? CampFog.I.areas.Length : 0;
        private static Frontier i; private float next; private string warned;

        /// <summary>첨탑이 무너졌다: 군체가 물러나 절반만 다시 찬다.</summary>
        public static bool Ebbing => StoryEvents.Has(SpireFallen);

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() => i = null;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { if (i != null) return; var go = new GameObject("Frontier"); DontDestroyOnLoad(go); i = go.AddComponent<Frontier>(); }
        private void OnEnable() { StoryEvents.Raised += Heard; RPG.Core.Save.Loaded += Sweep; }
        private void OnDisable() { StoryEvents.Raised -= Heard; RPG.Core.Save.Loaded -= Sweep; }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring) return; next = Time.time + 0.5f; LostLoad.Look(); CampFog fog = CampFog.I; if (fog == null || !StoryEvents.Has("opening.done")) return;
            foreach (CampFog.Area a in fog.areas) foreach (PlayerHealth p in PlayerHealth.All)
            {
                if (p == null) continue; float dx = p.transform.position.x - a.center.x, dz = p.transform.position.z - a.center.z, near = a.radius * 0.45f; if (dx * dx + dz * dz > near * near) continue;
                if (a.id != "base" && !StoryEvents.Has("land." + a.id)) StoryEvents.Raise("land." + a.id);
                if (!a.open) { if (Held(a)) { if (warned != a.id && p == PlayerHealth.I) { warned = a.id; Hud.Notice("군체가 이 땅의 하늘을 덮고 있다. 둥지와 첨탑을 부숴야 걷힌다", true, 6f); } } else fog.Unlock(a.id, 6f); }
            }
        }

        /// <summary>그 구역에 아직 둥지나 첨탑이 서 있는가.</summary>
        private static bool Held(CampFog.Area a) { foreach (HiveStructure s in HiveStructure.Standing) { float dx = s.transform.position.x - a.center.x, dz = s.transform.position.z - a.center.z; if (dx * dx + dz * dz < 120f * 120f) return true; } return false; }

        private void Heard(string id, int count)
        {
            if (id == Marches.Broken) { Marches.Reward(); return; }
            if (id.StartsWith("land.")) { if (count > 1) return; Pay(LandWorth); string name = ""; if (CampFog.I != null) foreach (CampFog.Area a in CampFog.I.areas) if ("land." + a.id == id) name = a.displayName; Hud.Notice($"새 땅을 눈에 익혔다: {name}. 에너지 +{LandWorth}", false, 5f); return; }
            if (!id.StartsWith(Gone) || count > 1) return; bool spire = id.StartsWith(Gone + "Spire"); string sum = spire ? SpireFallen : NestFallen; int all = StoryEvents.CountOf(Gone + (spire ? "Spire" : "Nest")), was = StoryEvents.Count(sum); if (all > was) StoryEvents.Raise(sum, all - was);
            int worth = spire ? SpireWorth : NestWorth; Pay(worth); RPG.Core.Feel.Shake(spire ? 1f : 0.6f, spire ? 2.2f : 1f); Hud.Notice($"{(spire ? "첨탑이 무너졌다. 하늘이 열린다" : "둥지가 무너졌다")}. 에너지 +{worth}", false, 7f);
            if (!spire || CampFog.I == null) return; foreach (CampFog.Area a in CampFog.I.areas) if (!a.open) CampFog.I.Unlock(a.id, 14f);
        }
        private static void Pay(int n) { if (PlayerGrowth.I != null) PlayerGrowth.I.AddStock(GrowthStock.Energy, n); }

        /// <summary>구조물이 쓰러졌다(방장만 적는다). 둥지는 둘레를 부르고, 첨탑은 둘레의 군체를 얼어붙게 한다.</summary>
        internal static void Fell(HiveStructure s)
        {
            if (RPG.Coop.Party.Guest || s.work != HiveStructure.Work.Nest && s.work != HiveStructure.Work.Spire) return; Vector3 at = s.transform.position; bool spire = s.work == HiveStructure.Work.Spire;
            foreach (Creature c in CreatureWorld.All.ToArray())
            {
                if (c == null || c.Dead || c.data.faction != Faction.Hive || c.data.Rooted) continue; float d = (c.transform.position - at).magnitude; PlayerHealth p = PlayerHealth.Nearest(c.transform.position); if (d > 120f || p == null) continue;
                if (spire) StatusEffects.Apply(c, StatusKind.Stunned, 6f, 0f, null); else if (!p.Dead) c.Rally(p.transform.position);
            }
            StoryEvents.Raise(s.Key);
        }

        /// <summary>불러온 뒤: 이미 부순 것은 치운다.</summary>
        private void Sweep() { warned = null; foreach (HiveStructure s in FindObjectsByType<HiveStructure>(FindObjectsInactive.Include, FindObjectsSortMode.None)) if (StoryEvents.Has(s.Key)) Destroy(s.gameObject); }
    }
}
