using System;
using System.Collections.Generic;
using RPG.Core;
using RPG.Growth;
using RPG.Items;
using RPG.Story;
using RPG.UI;
using UnityEngine;
using Random = UnityEngine.Random;

namespace RPG.Creatures
{
    /// <summary>
    /// 공명: 사이오닉 결정을 캐면 둘레가 울고, 가득 차면 그 땅에 사는 사나운 것들이 몰려온다. 쉬면 천천히 가라앉는다. 더 캘지 물러날지를 고르게 하는 위험이다.
    /// 배 둘레의 안전 지대에서는 쌓이지 않는다(처음 배우는 자리). 오는 종은 둘레 서식지의 것이라 곳마다 다르다. 생물은 방장이 내보낸다.
    /// </summary>
    public class Resonance : MonoBehaviour
    {
        private const float PerChunk = 0.085f, Quiet = 14f, Fall = 0.012f, Rest = 150f, MaxFight = 100f;
        private const float Second = 16f; // 둘째 무리가 오기까지(초). 첫 무리를 다 잡으면 당겨진다
        public const string Call = "resonance.call", Survived = "resonance.survived", Flank = "resonance.flank";
        public static float Level { get; private set; }
        /// <summary>불려 온 것들이 아직 남아 있다.</summary>
        public static bool Swarming => swarm.Count > 0 || i != null && i.next != null;
        /// <summary>이번에 불려 온 것들(검사용).</summary>
        public static IReadOnlyList<Creature> Swarm => swarm;
        private static readonly List<Creature> swarm = new List<Creature>();
        private static Resonance i;
        private float minedAt = float.NegativeInfinity, restUntil, fightEnd, nextPush; private int said; private bool called; private CreatureData next; private bool had; private float nextAt, nextTurn; private Vector3 nextSpot;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearStatics() { Level = 0f; swarm.Clear(); i = null; }
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Make() { if (i != null) return; var go = new GameObject("Resonance"); DontDestroyOnLoad(go); i = go.AddComponent<Resonance>(); }

        private void OnEnable() { OreVein.Chipped += Chipped; StoryEvents.Raised += Heard; UnityEngine.SceneManagement.SceneManager.sceneLoaded += Fresh; }
        private void OnDisable() { OreVein.Chipped -= Chipped; StoryEvents.Raised -= Heard; UnityEngine.SceneManagement.SceneManager.sceneLoaded -= Fresh; }
        private void Fresh(UnityEngine.SceneManagement.Scene s, UnityEngine.SceneManagement.LoadSceneMode m) { Level = 0f; swarm.Clear(); said = 0; called = false; restUntil = 0f; next = null; had = false; }

        private void Chipped(OreVein v, Pickup p)
        {
            if (v.item == null || v.item.id != "ore_crystal" || OreVein.Working != v || CreatureLand.Safe(v.transform.position)) return; minedAt = Time.time; if (Swarming || Time.time < restUntil) return;
            Level = Mathf.Min(1f, Level + PerChunk * StatSheet.Player[Stat.Resonance]);
            if (said < 1 && Level >= 0.45f) { said = 1; Hud.Notice("결정이 낮게 운다. 둘레의 것들이 듣고 있다", false, 5f); RPG.Audio.Sound.Play("feel/resonance", v.transform.position, 0.5f, 0.9f); }
            else if (said < 2 && Level >= 0.78f) { said = 2; Hud.Notice("공명이 커진다. 물러나거나 맞을 채비를 한다", true, 6f); RPG.Audio.Sound.Play("feel/resonance", v.transform.position, 0.8f, 1f); }
            if (Level < 1f) return; Level = 0f; said = 0; restUntil = Time.time + Rest; RPG.Audio.Sound.Play("feel/resonance", v.transform.position, 1f, 1.15f); Feel.Shake(0.5f, 0.6f); Hud.Notice("공명이 터졌다. 몰려온다", true, 5f); called = true; StoryEvents.Raise(Call);
        }

        /// <summary>누가 공명을 터뜨렸든 방장이 결정 곁에 있는 사람에게 보낸다.</summary>
        private void Heard(string id, int count)
        {
            if (id == Flank) { Hud.Notice("옆에서 더 온다", true, 4f); if (PlayerHealth.I != null) RPG.Audio.Sound.Play("feel/resonance", PlayerHealth.I.transform.position, 0.7f, 0.8f); return; }
            if (id == Survived) { Hud.Notice("땅이 조용해졌다. 한동안은 마음 놓고 캘 수 있다", false, 6f); return; }
            if (id != Call || RPG.Coop.Party.Guest) return; PlayerHealth at = null; float near = 15f * 15f;
            if (called && PlayerHealth.I != null) at = PlayerHealth.I; else foreach (OreVein v in FindObjectsByType<OreVein>(FindObjectsSortMode.None)) if (v.item != null && v.item.id == "ore_crystal") foreach (PlayerHealth p in PlayerHealth.All) { float d = (p.transform.position - v.transform.position).sqrMagnitude; if (p != PlayerHealth.I && d < near) { near = d; at = p; } }
            called = false; if (at != null) Send(at.transform.position);
        }

        /// <summary>둘레에 사는 사나운 종을 골라 무리로 보낸다. 가벼운 종이 곁에 살면 앞장선다. 큰 것은 적게 온다.</summary>
        internal static void Send(Vector3 at)
        {
            if (i == null) return; CreatureData kind = Nearby(at, null); if (kind == null) return; CreatureData swift = Nearby(at, kind); int pack = CreatureWorld.NewPack(); float turn = Random.value * 360f;
            Camera cam = Camera.main; if (cam != null) turn = cam.transform.eulerAngles.y + 180f + Random.Range(-70f, 70f); // 눈앞에서 솟지 않게 등 뒤 쪽 멀리서
            int lead = kind.health >= 1000f ? 1 : kind.health >= 400f ? 2 : kind.health >= 200f ? 3 : 5; if (swift != null) { lead = Mathf.Max(1, lead - 1); Rush(swift, swift.health <= 90f ? 4 : 3, at, turn, 30f, pack); } Rush(kind, lead, at, turn, 40f, pack); // 가볍고 빠른 것이 먼저 닿고 무거운 것이 뒤따른다
            i.next = swift != null ? swift : kind; i.nextAt = Time.time + Second; i.nextTurn = turn + (Random.value < 0.5f ? 110f : -110f); i.nextSpot = at; // 둘째 무리는 옆구리로 온다
            gaps.Clear(); idle.Clear(); i.fightEnd = Time.time + MaxFight; i.nextPush = Time.time + 5f;
        }

        private static void Rush(CreatureData kind, int n, Vector3 at, float turn, float near, int pack)
        {
            n = RPG.Coop.Party.Many(n); int sent = 0; for (int k = 0; k < n * 8 && sent < n; k++)
            {
                Vector3 spot = at + Quaternion.Euler(0f, turn + Random.Range(-28f, 28f), 0f) * Vector3.forward * Random.Range(near, near + 10f); if (k >= n * 2) turn += 35f; bool any = k >= n * 5; // 끝내 없으면 아무 데서나
                if (!CreatureWorld.Ground(spot, 40f, 90f, out RaycastHit g) || g.normal.y < 0.7f || Mathf.Abs(g.point.y - at.y) > 14f || CreatureLand.Deep(g.point) || CreatureLand.Safe(g.point) || !any && !Open(kind, g.point, at)) continue; Creature c = CreatureWorld.Spawn(kind, g.point, Quaternion.LookRotation(at - g.point).eulerAngles.y, pack); if (c == null) break; swarm.Add(c); sent++; c.Summon(at, MaxFight);
            }
        }

        /// <summary>from에서 사람 곁까지 이 종이 걸어갈 수 있는가. 가까이부터는 길 지도가 돌아가게 해 준다.</summary>
        private static bool Open(CreatureData d, Vector3 from, Vector3 to)
        {
            Vector3 way = to - from; way.y = 0f; float far = way.magnitude - 14f; way.Normalize(); float y = from.y, rise = 1.5f * Mathf.Tan(Mathf.Min(d.maxSlope, 50f) * Mathf.Deg2Rad) + 0.25f, wide = Mathf.Clamp(d.radius, 0.35f, 0.9f);
            for (float t = 1.5f; t < far; t += 1.5f)
            {
                Vector3 p = from + way * t; p.y = y; if (!CreatureWorld.Ground(p, 2.5f, 6f, out RaycastHit g) || Mathf.Abs(g.point.y - y) > rise || CreatureLand.Deep(g.point) || Physics.CheckSphere(g.point + Vector3.up * (wide + 0.5f), wide, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) return false; y = g.point.y;
            }
            return true;
        }

        private static readonly Dictionary<Creature, float> gaps = new Dictionary<Creature, float>(); private static readonly Dictionary<Creature, int> idle = new Dictionary<Creature, int>();
        /// <summary>바위나 벼랑에 막혀 여섯 초 동안 가까워지지 못했고 아무 눈에도 띄지 않으면, 걸어올 수 있는 다른 길목으로 옮긴다.</summary>
        private static void Unstick(Creature c, PlayerHealth p)
        {
            Vector3 at = p.transform.position; float gap = Vector3.Distance(c.transform.position, at); bool was = gaps.TryGetValue(c, out float before); gaps[c] = gap; if (!was || gap < 8f || before - gap > 3f || c.data.flies) { idle.Remove(c); return; }
            bool Seen(Vector3 spot) { foreach (PlayerHealth q in PlayerHealth.All) if (q != null && !Physics.Linecast(q.transform.position + Vector3.up * 1.6f, spot + Vector3.up * 1.2f, CreatureWorld.Solid, QueryTriggerInteraction.Ignore)) { Camera cam = q == PlayerHealth.I ? Camera.main : null; if (cam == null || Vector3.Angle(cam.transform.forward, spot - cam.transform.position) < 60f) return true; } return false; }
            if (Seen(c.transform.position)) { idle.Remove(c); return; } idle.TryGetValue(c, out int waits); idle[c] = ++waits; if (gap < 24f && waits < 2) return; // 가까이 숨은 것은 몸을 가린 것일 수 있어 한 번 더 기다린다
            for (int k = 0; k < 24; k++)
            {
                Vector3 spot = at + Quaternion.Euler(0f, Random.value * 360f, 0f) * Vector3.forward * Random.Range(26f, 36f); if (!CreatureWorld.Ground(spot, 40f, 90f, out RaycastHit g) || g.normal.y < 0.7f || Mathf.Abs(g.point.y - at.y) > 14f || CreatureLand.Deep(g.point) || CreatureLand.Safe(g.point) || Seen(g.point) || !Open(c.data, g.point, at)) continue;
                Debug.Log($"[Resonance] {c.data.displayName}이(가) {gap:F0}m에서 막혀 다른 길로 온다"); c.transform.position = g.point; gaps.Remove(c); idle.Remove(c); return;
            }
        }

        /// <summary>with가 있으면 그와 함께 몰려올 가벼운 종(같은 무리, 300m 안)을 찾는다.</summary>
        internal static CreatureData Nearby(Vector3 at, CreatureData with)
        {
            CreatureData best = null; float least = float.MaxValue;
            foreach (CreatureHabitat h in FindObjectsByType<CreatureHabitat>(FindObjectsSortMode.None)) foreach (CreatureHabitat.Entry e in h.entries)
            {
                CreatureData d = e.data; if (d == null || d.prefab == null || d.Rooted || d.flies || d.commands || d.temper == Temper.Docile || d.attacks.Length == 0 || d.radius > 1.1f || d.stealth != Stealth.None || d.fleeBelow >= 1f) continue;
                float far = (h.transform.position - at).magnitude; if (with != null && (d == with || d.health > 130f || with.health < 200f || far > 300f || d.id.Split('_')[0] != with.id.Split('_')[0])) continue; far += Random.Range(0f, 40f); if (far < least) { least = far; best = d; }
            }
            return best;
        }

        private void Update()
        {
            float now = Time.time; if (Level > 0f && now - minedAt > Quiet) { Level = Mathf.Max(0f, Level - Fall * Time.deltaTime); if (Level < 0.3f) said = 0; }
            swarm.RemoveAll(c => c == null || c.Dead);
            if (next != null)
            {
                if (swarm.Count == 0) nextAt = Mathf.Min(nextAt, now + 3.5f); if (now < nextAt) { if (swarm.Count == 0) return; }
                else
                {
                    CreatureData kind = next; next = null; PlayerHealth near = PlayerHealth.Nearest(nextSpot); if (near == null || near.Dead || (near.transform.position - nextSpot).sqrMagnitude > 120f * 120f) { if (swarm.Count == 0) return; } // 이미 멀리 물러났으면 더 오지 않는다
                    else { StoryEvents.Raise(Flank); Rush(kind, kind.health >= 1000f ? 1 : kind.health >= 400f ? 2 : kind.health >= 200f ? 3 : 5, near.transform.position, nextTurn, 32f, CreatureWorld.NewPack()); had = true; }
                }
            }
            if (swarm.Count == 0 && !had) return;
            if (swarm.Count > 0) had = true; else { had = false; if (PlayerHealth.I != null && !PlayerHealth.I.Dead) StoryEvents.Raise(Survived); return; }
            if (now > fightEnd)
            {
                // 하나가 어디 걸려 못 오더라도, 자리를 지키고 살아 있으면 버텨 낸 것이다. 멀리 달아났으면 아니다
                foreach (Creature c in swarm) Debug.Log($"[Resonance] 시간이 다 됐다. 남은 것 {c.data.displayName} {c.transform.position}, 사람까지 {(PlayerHealth.Nearest(c.transform.position) is PlayerHealth q ? Vector3.Distance(q.transform.position, c.transform.position) : -1f):F0}m");
                PlayerHealth held = PlayerHealth.Nearest(nextSpot); bool stayed = held != null && !held.Dead && (held.transform.position - nextSpot).sqrMagnitude < 120f * 120f; swarm.Clear(); next = null; had = false; if (stayed) StoryEvents.Raise(Survived); return;
            } if (now < nextPush) return; nextPush = now + 6f; foreach (Creature c in swarm) { PlayerHealth p = PlayerHealth.Nearest(c.transform.position); if (p == null || p.Dead) continue; Unstick(c, p); c.Summon(p.transform.position, 12f); }
        }
    }
}
