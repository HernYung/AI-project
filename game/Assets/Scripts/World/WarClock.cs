using RPG.Story;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 전쟁 시계: 내가 이 땅에서 보낸 날만큼 군체가 개척지를 조인다. 압력 = 지난 날 − 늦춘 날. 경계를 넘을 때마다 war.stage가 하나 오르고, 오른 것은 되돌아가지 않는다.
    /// 도착한 날의 단계가 결말을 정한다(0 평온, 1 교전 = 정사, 2 포위, 3 괴멸). 둥지·첨탑·큰 것·진군대를 치면 늦춰진다. 모두 공책(StoryEvents)에서 셈하므로 따로 저장하지 않는다.
    /// 보통 여섯 시간(7.5일)이면 아무것도 늦추지 않아도 정사에 닿게 경계를 잡았다.
    /// </summary>
    public class WarClock : MonoBehaviour
    {
        public const string Turn = "war.stage", Soon = "war.soon";
        /// <summary>단계가 오르는 압력(일).</summary>
        public static readonly float[] Edges = { 3f, 8f, 12f };
        private static readonly (string id, float days)[] relief = { (Frontier.NestFallen, 0.25f), (Frontier.SpireFallen, 1.5f), ("boss.killed", 0.5f), (Marches.Broken, 1f), ("herd.ended", 0.25f) };
        private static readonly string[] names = { "평온", "교전 중", "포위됨", "응답 없음" };
        private float next;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { var go = new GameObject("WarClock"); DontDestroyOnLoad(go); go.AddComponent<WarClock>(); }

        public static int Stage => Mathf.Min(Edges.Length, StoryEvents.Count(Turn));
        public static string State => names[Stage];
        /// <summary>늦춘 날.</summary>
        public static float Held { get { float d = 0f; foreach (var r in relief) d += r.days * StoryEvents.Count(r.id); return d; } }
        public static float Pressure { get { DayCycle t = DayCycle.I; return t == null ? 0f : t.Day - 1 + (t.Hour - t.data.startHour) / 24f - Held; } }
        /// <summary>다음 고비까지 남은 날. 더 없으면 음수.</summary>
        public static float Left => Stage >= Edges.Length ? -1f : Mathf.Max(0f, Edges[Stage] - Pressure);
        /// <summary>지도와 물음에 쓰는 한 줄. 개척단과 한 번이라도 이어진 뒤에만.</summary>
        public static string Line => !StoryEvents.Has("comms.first") ? "" : Left < 0f ? $"개척지: {State}" : $"개척지: {State}. 다음 고비까지 {Mathf.CeilToInt(Left)}일쯤";

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || RPG.Coop.Party.Guest) return; next = Time.time + 2f; if (DayCycle.I == null || Frontier.Lands == 0 || !StoryEvents.Has("opening.done") || StoryEvents.Has(Road.Reached) || Stage >= Edges.Length) return;
            float w = Pressure; int s = Stage; if (w >= Edges[s] - 1f && StoryEvents.Count(Soon) <= s) { StoryEvents.Raise(Soon, s + 1 - StoryEvents.Count(Soon)); return; } if (w >= Edges[s]) { StoryEvents.Raise(Turn); next = Time.time + 20f; } // 한꺼번에 여러 단계를 넘어도 하나씩 알린다
        }
    }
}
