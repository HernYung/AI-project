using System.Collections.Generic;
using RPG.Creatures;
using RPG.Growth;
using RPG.Items;
using RPG.Player;
using RPG.Story;
using RPG.UI;
using UnityEngine;

namespace RPG.World
{
    /// <summary>
    /// 진군대: 셋째 날부터 날마다 한 무리가 첨탑과 둥지를 나와 동쪽 관문으로 간다. 막으면 개척지가 하루를 번다(WarClock).
    /// 멀리 있을 때는 지도 위의 점 하나로만 가고, 사람이 다가가면 몸이 나온다. 관문을 지나면 그날 것은 놓친 것이다. 생물은 방장이 내보낸다.
    /// </summary>
    public class Marches : MonoBehaviour
    {
        public const string Broken = "column.broken", SeenIt = "war.column.seen"; public const int Worth = 80;
        private const float Pace = 1.35f, Show = 170f, Hide = 260f, Notice = 420f;
        private static Marches i; private float next, push; private int day; private float went; private bool out_, told, scaled; private readonly List<Creature> pack = new List<Creature>(); private int alive; private static readonly Vector3[] way = new Vector3[4]; private static CreatureData[] kinds;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)] private static void ClearStatics() { i = null; kinds = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)] private static void Make() { var go = new GameObject("Marches"); DontDestroyOnLoad(go); i = go.AddComponent<Marches>(); }
        private void OnEnable() { UnityEngine.SceneManagement.SceneManager.sceneLoaded += Fresh; } private void OnDisable() => UnityEngine.SceneManagement.SceneManager.sceneLoaded -= Fresh;
        private void Fresh(UnityEngine.SceneManagement.Scene s, UnityEngine.SceneManagement.LoadSceneMode m) { day = 0; out_ = told = shown = scaled = false; far_ = null; pack.Clear(); alive = 0; }

        /// <summary>지금 오가는 무리의 자리. 없으면 null.</summary>
        public static Vector3? Now => i == null ? null : RPG.Coop.Party.Guest ? i.far_ : i.out_ ? i.At() : (Vector3?)null;
        private Vector3? far_; private bool seen;
        /// <summary>방장이 알려 온 자리. 들어온 사람의 지도와 나침반에 쓴다.</summary>
        internal static void Mirror(Vector3? at, bool told)
        {
            if (i == null) return; if (at.HasValue) { i.far_ = at; if (told && !i.seen && StoryEvents.Has(SeenIt)) Hud.Notice("군체 무리가 동쪽으로 간다", true, 5f); i.seen |= told; if (i.seen) Hud.Mark("march", at.Value + Vector3.up * 2f, "진군대"); return; }
            if (i.far_ == null) return; i.far_ = null; Hud.Unmark("march"); if (i.seen && DayCycle.I != null && !StoryEvents.Has(Broken + "." + DayCycle.I.Day)) Hud.Notice("진군대가 관문을 넘어갔다", true, 5f); i.seen = false;
        }
        internal static bool Told => i != null && i.told;
        public static IReadOnlyList<Creature> Pack => i != null ? i.pack : null;
        /// <summary>점검용: 오늘 것을 바로 내보낸다.</summary>
        public static void Send() { i.day = DayCycle.I.Day; i.Start_(0f); }

        private static bool Route()
        {
            if (CampFog.I == null) return false; Vector3 a = default, b = default, c = default; int n = 0; foreach (CampFog.Area z in CampFog.I.areas) { if (z.id == "spire") { a = z.center; n++; } if (z.id == "nest") { b = z.center; n++; } if (z.id == "gate") { c = z.center; n++; } } if (n < 3) return false;
            way[0] = a + (b - a).normalized * 45f; way[1] = b + (c - b).normalized * 40f + (way[0] - b).normalized * 25f; way[2] = c + (b - c).normalized * 20f; way[3] = c + Vector3.right * 130f; return true;
        }
        private static float Length { get { float d = 0f; for (int k = 1; k < way.Length; k++) d += Vector3.Distance(way[k - 1], way[k]); return d; } }
        private static Vector3 Along(float d) { for (int k = 1; k < way.Length; k++) { float l = Vector3.Distance(way[k - 1], way[k]); if (d <= l) return Vector3.Lerp(way[k - 1], way[k], d / l); d -= l; } return way[way.Length - 1]; }
        private Vector3 At() { if (pack.Count > 0) { Vector3 s = Vector3.zero; int n = 0; foreach (Creature c in pack) if (c != null && !c.Dead) { s += c.transform.position; n++; } if (n > 0) return s / n; } Vector3 p = Along(went); if (CreatureWorld.Ground(p, 120f, 300f, out RaycastHit g)) p = g.point; return p; }

        private void Start_(float from) { if (!Route()) return; out_ = true; told = shown = scaled = false; went = from; if (StoryEvents.Has("comms.repaired") && StoryEvents.Has("firstday.done") && !StoryEvents.Has(SeenIt)) { StoryEvents.Raise(SeenIt); Hud.Notice("군체 무리가 동쪽으로 간다", true, 5f); } /* 첫 무리는 멀어도 배가 알려 준다. 막으면 시간을 번다는 것을 모르고 지나치지 않게 */ pack.Clear(); alive = Frontier.Ebbing ? 5 : 9; }

        private void Update()
        {
            if (Time.time < next || RPG.Core.Save.Restoring || RPG.Coop.Party.Guest) return; float step = Time.time - next + 0.5f; next = Time.time + 0.5f; if (DayCycle.I == null || PlayerHealth.I == null || !StoryEvents.Has("opening.done")) return;
            if (!out_) { DayCycle t = DayCycle.I; if (t.Day < 3 || t.Day == day || t.Hour < 6f || t.Hour > 17f || StoryEvents.Has(Broken + "." + t.Day)) return; day = t.Day; Start_(0f); if (!out_) return; }
            pack.RemoveAll(c => c == null || c.Dead); Vector3 at = At(); float near = float.MaxValue; foreach (PlayerHealth p in PlayerHealth.All) if (p != null) near = Mathf.Min(near, Vector3.Distance(p.transform.position, at));
            bool live = pack.Count > 0; if (live) alive = pack.Count;
            if (shown && !live) { Done(at); return; }
            if (!told && near < Notice && StoryEvents.Has("firstday.done")) { told = true; if (!StoryEvents.Has(SeenIt)) StoryEvents.Raise(SeenIt); Hud.Notice("군체 무리가 동쪽으로 간다", true, 5f); }
            if (told) Hud.Mark("march", at + Vector3.up * 2f, "진군대"); if (!(live && pack.Exists(c => c.Engaged))) went += Pace * Mathf.Min(step, 1f); // 싸우는 동안에는 나아가지 않는다
            if (!shown && near < Show) { Appear(Along(went)); return; } if (shown && near > Hide) { float d = 0f, best = float.MaxValue; for (float s = 0f; s < Length; s += 10f) { float q = (Along(s) - at).sqrMagnitude; if (q < best) { best = q; d = s; } } went = Mathf.Max(0f, d); foreach (Creature c in pack) Destroy(c.gameObject); pack.Clear(); shown = false; return; }
            if (shown && Time.time > push) { push = Time.time + 3f; Vector3 to = Along(Mathf.Min(went + 25f, Length)); foreach (Creature c in pack) c.March(to + Quaternion.Euler(0f, c.GetInstanceID() * 47f, 0f) * Vector3.forward * 4f); }
            if (went >= Length) { Hud.Unmark("march"); foreach (Creature c in pack) if (c != null) Destroy(c.gameObject); pack.Clear(); out_ = shown = false; if (told) Hud.Notice("진군대가 관문을 넘어갔다", true, 5f); }
        }
        private bool shown;

        private void Appear(Vector3 at)
        {
            kinds ??= new[] { Kind("hive_watcher"), Kind("hive_warrior"), Kind("hive_runner") }; int id = CreatureWorld.NewPack(), n = scaled ? alive : RPG.Coop.Party.Many(alive); scaled = true; // 사람 수만큼 늘리는 것은 처음 한 번뿐. 숨었다 나올 때 다시 불어나지 않게
            for (int k = 0; k < n * 5 && pack.Count < n; k++) { Vector2 r = Random.insideUnitCircle * 9f; CreatureData d = pack.Count == 0 && alive >= 5 ? kinds[0] : pack.Count <= (alive >= 9 ? 2 : 1) ? kinds[1] : kinds[2]; if (d == null || !CreatureWorld.Ground(at + new Vector3(r.x, 0f, r.y), 120f, 300f, out RaycastHit g) || g.normal.y < 0.7f || CreatureLand.Deep(g.point)) continue; Creature c = CreatureWorld.Spawn(d, g.point, Random.Range(0f, 360f), id); if (c != null) pack.Add(c); }
            shown = pack.Count > 0;
        }
        private static CreatureData Kind(string id) { RPG.Coop.CoopBank b = RPG.Coop.CoopBank.I; if (b != null) foreach (CreatureData d in b.creatures) if (d != null && d.id == id) return d; return null; }

        private void Done(Vector3 at)
        {
            out_ = shown = false; alive = 0; Hud.Unmark("march"); StoryEvents.Raise(Broken + "." + DayCycle.I.Day); StoryEvents.Raise(Broken);
        }
        /// <summary>막은 몫은 저마다 받는다.</summary>
        internal static void Reward() { if (PlayerGrowth.I != null) { PlayerGrowth.I.AddStock(GrowthStock.Energy, Worth); PlayerGrowth.I.AddStock(PsiTank.Specimen, 2); } Hud.Notice(StoryEvents.Has(Road.Reached) ? $"진군대를 막았다. 에너지 +{Worth}" : $"진군대를 막았다. 개척지가 하루를 벌었다. 에너지 +{Worth}", false, 6f); }
    }
}
