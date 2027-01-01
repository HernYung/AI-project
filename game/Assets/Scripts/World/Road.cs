using RPG.Creatures;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>개척지까지의 길: 관문, 그 너머, 개척지의 문 앞. 문 앞에서 지금 개척지의 처지를 말하고 들어설지 묻는다. 들어서기 전에 저절로 저장한다.</summary>
    public class Road : MonoBehaviour
    {
        public const string Gate = "gate.reached", Passed = "gate.passed", Edge = "colony.edge", Reached = "colony.reached", Slot = "edge";
        private static readonly Vector2 edge = new Vector2(1836f, 950f);
        private float next; private bool asked;
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { var go = new GameObject("Road"); DontDestroyOnLoad(go); go.AddComponent<Road>(); }

        /// <summary>목표 표시가 묻는 자리.</summary>
        public static bool Find(string name, out Vector3 at)
        {
            at = default; if (CampFog.I == null) return false; if (name == Gate) { foreach (CampFog.Area a in CampFog.I.areas) if (a.id == "gate") { at = a.center + Vector3.up * 4f; return true; } return false; }
            if (name == "colony.yard") { if (Colony.I == null) return false; at = Colony.I.yard.position + Vector3.up * 2f; return true; } if (name == Passed) { if (!Find(Gate, out at)) return false; at += Vector3.right * 150f; return true; } if (name != Edge) return false; Terrain t = Terrain.activeTerrain; if (t == null) return false; at = new Vector3(edge.x, 0f, edge.y); at.y = t.SampleHeight(at) + t.transform.position.y + 3f; return true;
        }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || PlayerHealth.I == null) return; next = Time.time + 0.4f; if (!Find(Gate, out Vector3 g) || !StoryEvents.Has("firstday.done")) return; Vector3 p = PlayerHealth.I.transform.position; float dx = p.x - g.x, dz = p.z - g.z;
            if (!StoryEvents.Has(Gate) && dx * dx + dz * dz < 70f * 70f) StoryEvents.Raise(Gate); if (!StoryEvents.Has(Passed) && dx > 95f && Mathf.Abs(dz) < 420f) { if (!StoryEvents.Has(Gate)) StoryEvents.Raise(Gate); StoryEvents.Raise(Passed); }
            float off = (new Vector2(p.x, p.z) - edge).sqrMagnitude; bool at = off < 45f * 45f || Colony.I != null && (p - Colony.I.yard.position).sqrMagnitude < 50f * 50f; /* 울타리를 넘어 들어와도 묻는다 */ if (!at) { if (off > 55f * 55f) asked = false; return; } if (asked || StoryEvents.Has(Reached) || PlayerHealth.I.Dead || GameMenu.Open) return; asked = true; if (!StoryEvents.Has(Edge)) StoryEvents.Raise(Edge);
            if (RPG.Coop.Party.Guest) { Hud.Notice("방장이 떠나기를 기다린다", false, 4f); return; } GameMenu.Ask($"{WarClock.Line}\n여기부터는 개척지 땅이다. 넘어서면 개척지의 처지가 정해진다.", "개척지로 간다", Leave);
        }

        /// <summary>결말의 이름. 2부가 이것으로 시작 모습을 고른다.</summary>
        public static string Ending => WarClock.Stage switch { 0 => "prewar", 1 => "war", 2 => "siege", _ => "fallen" };
        public static void Leave()
        {
            if (RPG.Core.Save.WhyNot != null) { Hud.Notice(RPG.Core.Save.WhyNot, true); return; } RPG.Core.Save.Write(Slot, "개척지 문턱"); StoryEvents.Raise(Reached);
        }
    }
}
