using RPG.Creatures;
using RPG.Growth;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>우두머리의 자리. 사람이 다가오면 나타나고, 멀리 떠나면 체력을 되찾은 채 자리로 돌아간다. 한 번 쓰러뜨린 것은 다시 나오지 않는다.</summary>
    public class Bosses : MonoBehaviour
    {
        /// <summary>이름, 구역, 구역 가운데에서 동쪽·북쪽으로(m).</summary>
        public static readonly (string id, string land, float east, float north)[] Lairs = { ("brood", "mine", 46f, 34f), ("apex", "jungle", 50f, 52f), ("gate", "gate", 62f, 4f), ("choir", "spire", -38f, -30f) };
        private const float Near = 150f, Far = 320f; private float next; private readonly Boss[] live = new Boss[Lairs.Length];

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { var go = new GameObject("Bosses"); DontDestroyOnLoad(go); go.AddComponent<Bosses>(); }
        private void OnEnable() => StoryEvents.Raised += Heard; private void OnDisable() => StoryEvents.Raised -= Heard;

        /// <summary>그 우두머리가 사는 자리.</summary>
        public static bool Find(string id, out Vector3 at)
        {
            at = default; if (CampFog.I == null) return false; foreach (var l in Lairs) if (l.id == id) foreach (CampFog.Area a in CampFog.I.areas) if (a.id == l.land)
            {
                Vector3 c = a.center + new Vector3(l.east, 0f, l.north); for (int k = 0; k < 24; k++) { Vector3 p = c + Quaternion.Euler(0f, k * 137.5f, 0f) * Vector3.forward * (k * 2.2f); if (CreatureWorld.Ground(p, 80f, 200f, out RaycastHit g) && g.normal.y > 0.86f && !CreatureLand.Deep(g.point) && !Physics.CheckSphere(g.point + Vector3.up * 4.2f, 2.6f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { at = g.point; return true; } }
                at = c; return CreatureWorld.Ground(c, 80f, 200f, out RaycastHit h) && (at = h.point) != default;
            }
            return false;
        }

        /// <summary>아직 살아 있는 것 가운데 가장 가까운 자리(목표 표시용이라 땅은 어림한다).</summary>
        public static bool Closest(Vector3 from, out Vector3 at)
        {
            at = default; float best = float.MaxValue; if (CampFog.I != null) foreach (var l in Lairs) if (!StoryEvents.Has($"boss.{l.id}.killed")) foreach (CampFog.Area a in CampFog.I.areas) if (a.id == l.land) { Vector3 p = a.center + new Vector3(l.east, 4f, l.north); float d = (p - from).sqrMagnitude; if (d < best) { best = d; at = p; } } return best < float.MaxValue;
        }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || RPG.Coop.Party.Guest) return; next = Time.time + 0.7f; if (CampFog.I == null || PlayerHealth.I == null || !StoryEvents.Has("firstday.done") || RPG.Coop.CoopBank.I == null) return;
            for (int k = 0; k < Lairs.Length; k++)
            {
                var l = Lairs[k]; if (live[k] == null && StoryEvents.Has($"boss.{l.id}.killed")) continue; Vector3 c = default; bool any = false; if (live[k] != null) { c = live[k].transform.position; any = true; } else foreach (CampFog.Area a in CampFog.I.areas) if (a.id == l.land) { c = a.center + new Vector3(l.east, 0f, l.north); any = true; } if (!any) continue;
                float near = float.MaxValue; foreach (PlayerHealth p in PlayerHealth.All) if (p != null) near = Mathf.Min(near, Vector2.Distance(new Vector2(p.transform.position.x, p.transform.position.z), new Vector2(c.x, c.z)));
                if (live[k] == null) { if (near < Near && near > 40f) live[k] = Wake(l.id); } else if (near > Far && !live[k].Body.Dead) { Destroy(live[k].gameObject); live[k] = null; }
            }
        }

        public static Boss Wake(string id)
        {
            CreatureData d = System.Array.Find(RPG.Coop.CoopBank.I.creatures, x => x != null && x.id == "boss_" + id); if (d == null || !Find(id, out Vector3 at)) return null; Creature c = CreatureWorld.Spawn(d, at, Random.Range(0f, 360f), CreatureWorld.NewPack()); return c != null ? c.GetComponent<Boss>() : null;
        }

        /// <summary>몫은 저마다 받는다.</summary>
        private static void Heard(string id, int count)
        {
            if (count > 1 || id == Boss.Killed || !id.StartsWith("boss.") || !id.EndsWith(".killed")) return; string who = id.Substring(5, id.Length - 12); CreatureData d = RPG.Coop.CoopBank.I != null ? System.Array.Find(RPG.Coop.CoopBank.I.creatures, x => x != null && x.id == "boss_" + who) : null; Boss b = d != null && d.prefab != null ? d.prefab.GetComponent<Boss>() : null; if (b == null) return;
            if (PlayerGrowth.I != null) PlayerGrowth.I.AddStock(GrowthStock.Energy, b.worth); if (PlayerGrowth.I != null) PlayerGrowth.I.AddStock(RPG.Items.PsiTank.Specimen, 6); Hud.Notice($"{d.displayName} 쓰러짐. 에너지 +{b.worth}, 생체 표본 +6", false, 8f);
        }
    }
}
